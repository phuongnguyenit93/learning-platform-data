# BST theo chiều cao và ảnh hưởng của dữ liệu đã có thứ tự

Cây tìm kiếm nhị phân (Binary Search Tree — BST) lưu khóa theo quan hệ thứ tự: khóa nhỏ hơn nút hiện tại đi về cây con trái, khóa lớn hơn đi về cây con phải. Nhờ tính chất này, thao tác tìm kiếm, chèn và xóa chỉ cần đi theo một đường từ gốc xuống cây.

Chi phí của các thao tác đó phụ thuộc trực tiếp vào **chiều cao cây**. Nếu cây cân đối, đường đi dài nhất có độ dài logarit theo số nút. Nếu các khóa được chèn theo thứ tự tăng dần hoặc giảm dần vào một BST không tự cân bằng, mỗi nút mới có thể kéo dài cây thành một chuỗi. Khi ấy, chiều cao tăng tuyến tính và thao tác vốn thường được kỳ vọng nhanh có thể mất thời gian tuyến tính.

Bài học này dùng chiều cao \(h\) để phân tích BST, giải thích vì sao thứ tự đầu vào ảnh hưởng đến hình dạng cây, và so sánh cây thường với cách xây dựng hoặc cấu trúc tự cân bằng.

## 1. Cấu trúc và tính chất của BST

Một BST là cây nhị phân có thứ tự thỏa mãn quy tắc tại mỗi nút:

- Mọi khóa trong cây con trái nhỏ hơn khóa tại nút.
- Mọi khóa trong cây con phải lớn hơn khóa tại nút.
- Hai cây con cũng phải thỏa mãn quy tắc BST.

Để đơn giản, phần phân tích chính giả sử các khóa phân biệt. Cách xử lý khóa trùng sẽ được bàn riêng ở phần sau.

Ví dụ, cây sau là một BST:

~~~text
          8
        /   \
       3     12
      / \    / \
     1   6  10  14
        / \     /
       4   7   13
~~~

Với mỗi nút, các khóa bên trái nhỏ hơn và các khóa bên phải lớn hơn. Duyệt trung thứ tự (inorder: trái, nút, phải) sẽ thu được các khóa theo thứ tự tăng dần.

BST không bắt buộc phải cân bằng. Quy tắc thứ tự chỉ quy định vị trí tương đối của khóa; nó không quy định hai cây con phải có kích thước gần bằng nhau. Vì vậy, nhiều hình dạng cây khác nhau đều có thể là BST hợp lệ.

## 2. Chiều cao quyết định chi phí tìm kiếm, chèn và xóa

Trong bài này, chiều cao \(h\) được tính bằng **số cạnh trên đường đi dài nhất từ gốc đến một lá**. Cây rỗng có chiều cao \(-1\), cây chỉ có một nút có chiều cao 0. Với \(n\) nút, chiều cao thỏa mãn:

\[
0\le h\le n-1.
\]

Khi tìm một khóa, thuật toán bắt đầu từ gốc và ở mỗi nút chọn tối đa một trong hai cây con. Nó không duyệt cả hai nhánh. Do đó, số nút được thăm không vượt quá \(h+1\):

\[
T_{\mathrm{search}}(n)=O(h+1).
\]

Chèn cũng đi từ gốc xuống để tìm vị trí rỗng thích hợp, rồi tạo nút mới. Vì vậy:

\[
T_{\mathrm{insert}}(n)=O(h+1).
\]

Xóa trước hết phải tìm nút cần xóa. Nếu nút có hai con, thuật toán thường tìm nút kế tiếp theo thứ tự (successor) hoặc nút đứng trước (predecessor), rồi thay khóa hoặc nối lại các con trỏ. Các bước này vẫn đi dọc một số đường có độ dài không vượt quá bậc của chiều cao:

\[
T_{\mathrm{delete}}(n)=O(h+1).
\]

Có thể tóm tắt:

\[
\boxed{
T_{\mathrm{search}},
T_{\mathrm{insert}},
T_{\mathrm{delete}}
=O(h+1)
}
\]

Đây là cách viết tổng quát nhất. Muốn chuyển thành \(O(\log n)\) hay \(O(n)\), ta phải biết chiều cao cây có bậc nào.

## 3. Cây cân bằng có chiều cao logarit

Một cây nhị phân cân bằng có số nút ở các mức tăng gần theo cấp số nhân. Với cây nhị phân hoàn hảo có \(h+1\) mức, số nút là:

\[
n=1+2+4+\cdots+2^h
=2^{h+1}-1.
\]

Suy ra:

\[
h=\log_2(n+1)-1=\Theta(\log n).
\]

Một cây không nhất thiết hoàn hảo mới có chiều cao logarit; chỉ cần chiều cao được giữ trong \(O(\log n)\). Khi đó, các thao tác tìm kiếm, chèn và xóa có thời gian:

\[
T(n)=O(\log n).
\]

Ví dụ cây cân bằng ở phần trước có 10 nút và chiều cao 3. Đường đi từ gốc đến một lá dài nhất chỉ qua vài nút, dù tổng số nút lớn hơn nhiều so với độ dài đường đi.

Cần phân biệt hai khái niệm:

- **Cây nhị phân:** mỗi nút có tối đa hai con.
- **BST cân bằng:** ngoài quy tắc thứ tự BST, cấu trúc còn giữ chiều cao trong \(O(\log n)\).

Một BST có thể là cây nhị phân hợp lệ nhưng không cân bằng.

## 4. Chèn khóa tăng dần tạo thành một chuỗi

Xét một BST không tự cân bằng, chèn lần lượt các khóa:

\[
1,2,3,4,5,6.
\]

Khóa đầu tiên trở thành gốc. Mỗi khóa tiếp theo lớn hơn mọi khóa đã chèn, nên thuật toán luôn đi sang phải cho đến vị trí rỗng cuối cùng.

Cây thu được:

~~~text
1
 \
  2
   \
    3
     \
      4
       \
        5
         \
          6
~~~

Đây vẫn là BST hợp lệ, nhưng có hình dạng như một danh sách liên kết. Với \(n\) nút:

\[
h=n-1=\Theta(n).
\]

Tìm kiếm khóa lớn nhất hoặc một khóa không tồn tại nhưng lớn hơn tất cả khóa trong cây có thể phải đi qua gần như toàn bộ cây. Vì vậy, chi phí xấu nhất của tìm kiếm, chèn và xóa là:

\[
T_{\mathrm{worst}}(n)=\Theta(n).
\]

Chèn khóa theo thứ tự giảm dần tạo ra tình huống đối xứng: mỗi nút mới trở thành con trái của nút trước đó. Chiều cao vẫn là \(n-1\).

## 5. Chi phí xây dựng BST từ dãy đã có thứ tự

Ảnh hưởng của thứ tự đầu vào thể hiện rõ khi xây dựng cây bằng cách chèn từng khóa.

Giả sử chèn \(n\) khóa phân biệt theo thứ tự tăng dần. Lần chèn thứ nhất không cần so sánh với nút nào. Lần chèn thứ hai đi qua 1 nút; lần thứ ba đi qua 2 nút; lần thứ \(k\) đi qua \(k-1\) nút.

Tổng số lần so sánh có bậc:

\[
\begin{aligned}
C(n)
&=0+1+2+\cdots+(n-1)\\
&=\frac{n(n-1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

Do đó, xây dựng BST thường bằng cách chèn lần lượt một dãy đã sắp xếp có thời gian:

\[
T_{\mathrm{build}}(n)=\Theta(n^2).
\]

Cùng thuật toán chèn nhưng thứ tự đầu vào khác có thể tạo hình dạng cây khác và làm tổng thời gian xây dựng thay đổi đáng kể.

### Mã minh họa

~~~python
class Node:
    def __init__(self, key):
        self.key = key
        self.left = None
        self.right = None


def insert(root, key):
    if root is None:
        return Node(key)

    if key < root.key:
        root.left = insert(root.left, key)
    elif key > root.key:
        root.right = insert(root.right, key)

    return root


def build_bst(values):
    root = None
    for value in values:
        root = insert(root, value)
    return root
~~~

Nếu values là dãy tăng dần hoặc giảm dần, cây được tạo thành một chuỗi. Mỗi lần chèn sau có thể phải đi qua gần như toàn bộ những nút đã có.

Mã trên dùng đệ quy. Với cây lệch có chiều cao \(n-1\), độ sâu lời gọi cũng có thể là \(\Theta(n)\), dẫn đến nguy cơ vượt giới hạn ngăn xếp trong môi trường có giới hạn đệ quy thấp.

## 6. Dữ liệu ngẫu nhiên thường tạo cây thấp hơn, nhưng không bảo đảm cho mọi thứ tự

Nếu các khóa phân biệt được chèn theo một hoán vị ngẫu nhiên đồng xác suất, cây BST thu được là một cây tìm kiếm ngẫu nhiên. Trong mô hình này, chiều cao kỳ vọng và độ sâu tìm kiếm kỳ vọng có bậc:

\[
\mathbb{E}[h]=\Theta(\log n),
\qquad
\mathbb{E}[T_{\mathrm{search}}(n)]=\Theta(\log n).
\]

Đây là một kết quả kỳ vọng theo giả định thứ tự chèn ngẫu nhiên. Nó không có nghĩa mọi hoán vị đều tạo cây cân bằng. Một hoán vị tăng dần hoặc giảm dần vẫn có thể xuất hiện và tạo cây cao tuyến tính.

Cần phân biệt:

- **Thứ tự ngẫu nhiên:** một giả định xác suất về thứ tự chèn.
- **Bảo đảm xấu nhất:** giới hạn đúng với mọi thứ tự chèn hợp lệ.
- **Cây tự cân bằng:** cấu trúc chủ động duy trì chiều cao logarit, không phụ thuộc thứ tự chèn.

Nếu dữ liệu đến từ người dùng, tệp đã sắp xếp, luồng sự kiện hoặc một nguồn có thể bị kiểm soát, không nên mặc định thứ tự chèn là ngẫu nhiên.

## 7. Dữ liệu đã sắp xếp không nhất thiết làm mọi cách xây dựng BST bị lệch

Cây lệch xuất hiện khi ta **chèn tuần tự** các khóa đã sắp xếp vào BST thường. Nếu đã có một mảng tăng dần, có thể chọn phần tử giữa làm gốc, rồi đệ quy xây dựng cây từ nửa trái và nửa phải.

Ví dụ:

~~~text
Dãy: 1 2 3 4 5 6 7

              4
            /   \
           2     6
          / \   / \
         1   3 5   7
~~~

Mỗi lần chọn trung vị, số phần tử ở hai phía gần bằng nhau. Chiều cao cây là:

\[
h=\Theta(\log n).
\]

Nếu mảng đã được sắp xếp, có thể tạo mỗi nút đúng một lần và xây dựng cây trong:

\[
T_{\mathrm{build}}(n)=\Theta(n).
\]

Nếu dữ liệu ban đầu chưa có thứ tự, có thể sắp xếp trước với chi phí \(O(n\log n)\), rồi xây dựng cây cân bằng trong \(O(n)\). Tổng thời gian là \(O(n\log n)\), giả sử thao tác so sánh khóa có chi phí hằng số.

Vì vậy, nguyên nhân không nằm ở việc các khóa có giá trị tăng dần, mà nằm ở **chiến lược xây dựng cây**. Chèn lần lượt theo thứ tự vào BST thường tạo chuỗi; chọn trung vị để xây dựng hàng loạt tạo cây cân bằng.

## 8. Cây tự cân bằng kiểm soát chiều cao

Nếu cần bảo đảm thời gian xấu nhất logarit, có thể dùng cây tìm kiếm tự cân bằng, chẳng hạn:

- **AVL tree:** duy trì chênh lệch chiều cao hai cây con tại mỗi nút trong một giới hạn nhỏ.
- **Red-Black tree:** dùng màu nút và các quy tắc cấu trúc để giữ chiều cao trong \(O(\log n)\).

Sau khi chèn hoặc xóa, cây có thể thực hiện các phép quay (rotation) và cập nhật thông tin cân bằng để khôi phục bất biến. Các phép quay thay đổi liên kết giữa một số nút nhưng vẫn giữ thứ tự BST.

Với các cấu trúc này:

\[
T_{\mathrm{search}}(n)
=
T_{\mathrm{insert}}(n)
=
T_{\mathrm{delete}}(n)
=O(\log n)
\]

trong trường hợp xấu nhất.

Chi phí duy trì cân bằng là một phần của thao tác cập nhật. Nó làm cài đặt phức tạp hơn BST thường, nhưng đổi lại tránh được trường hợp cây biến thành chuỗi khi đầu vào có thứ tự bất lợi.

## 9. Tìm kiếm, chèn và xóa trên cây cân bằng và cây lệch

| Thao tác | BST cân bằng, \(h=O(\log n)\) | BST lệch, \(h=\Theta(n)\) |
|---|---:|---:|
| Tìm kiếm | \(O(\log n)\) | \(O(n)\) |
| Chèn một khóa | \(O(\log n)\) | \(O(n)\) |
| Xóa một khóa | \(O(\log n)\) | \(O(n)\) |
| Duyệt toàn bộ cây | \(\Theta(n)\) | \(\Theta(n)\) |
| Bộ nhớ lưu \(n\) nút | \(\Theta(n)\) | \(\Theta(n)\) |

Duyệt toàn bộ cây vẫn cần thăm mọi nút, nên thời gian là \(\Theta(n)\) bất kể cây cân bằng hay lệch. Cân bằng chủ yếu cải thiện các thao tác chỉ cần đi theo một đường tìm kiếm.

Bảng dùng chi phí của một thao tác trên cây có \(n\) nút và giả định phép so sánh khóa có chi phí hằng số. Nếu khóa là chuỗi dài hoặc đối tượng phức tạp, cần cộng chi phí so sánh.

## 10. Khóa trùng và chính sách xử lý

Phân tích chuỗi tăng/giảm ở trên giả sử các khóa phân biệt. Nếu dữ liệu có khóa trùng, cách cài đặt phải quy định rõ:

- Bỏ qua khóa trùng.
- Lưu số lần xuất hiện tại cùng một nút.
- Lưu danh sách các giá trị có cùng khóa.
- Quy định khóa bằng nhau luôn đi về một phía.

Nếu mọi khóa bằng nhau và thuật toán luôn đưa khóa bằng nhau sang phải, cây có thể trở thành chuỗi. Việc lưu số lần xuất hiện trong một nút thường tránh tạo thêm nút cho cùng khóa, nhưng có phù hợp hay không còn phụ thuộc yêu cầu dữ liệu.

Chính sách khóa trùng ảnh hưởng đến số nút, chiều cao và chi phí thao tác. Không nên phân tích BST chỉ từ số phần tử đầu vào nếu chưa xác định số khóa phân biệt và quy tắc xử lý khóa bằng nhau.

## 11. Bộ nhớ của BST và ảnh hưởng của chiều cao

Lưu \(n\) nút cần:

\[
S_{\mathrm{tree}}=\Theta(n)
\]

bộ nhớ, vì mỗi nút chứa khóa và các liên kết con với kích thước hằng số theo mô hình từ máy.

Nếu thao tác được viết đệ quy, ngăn xếp lời gọi phụ thuộc chiều cao:

\[
S_{\mathrm{stack}}=O(h).
\]

Do đó:

- Cây cân bằng: stack đệ quy \(O(\log n)\).
- Cây lệch: stack đệ quy \(O(n)\).

Tổng bộ nhớ vẫn có phần lưu cây \(\Theta(n)\). Một cách tìm kiếm hoặc chèn lặp có thể dùng \(O(1)\) bộ nhớ phụ ngoài cây, vì chỉ cần một số biến con trỏ. Tuy nhiên, nó không làm giảm số bước phải đi qua cây lệch.

## 12. Cách chọn và phân tích cấu trúc phù hợp

Khi dùng BST, cần đặt câu hỏi về thứ tự dữ liệu và yêu cầu bảo đảm:

1. **Đầu vào có thể đã sắp xếp không?** Nếu có, chèn tuần tự vào BST thường có nguy cơ tạo chuỗi.
2. **Thứ tự đến có thể bị kiểm soát không?** Nếu có, giả định ngẫu nhiên có thể không phù hợp.
3. **Cần bảo đảm xấu nhất hay chỉ cần hiệu năng kỳ vọng?** Hai mục tiêu có thể dẫn đến lựa chọn cấu trúc khác nhau.
4. **Có thể xây dựng hàng loạt từ dữ liệu đã sắp xếp không?** Nếu có, chọn trung vị đệ quy có thể tạo BST cân bằng.
5. **Có cần cập nhật thường xuyên không?** Nếu có, AVL hoặc Red-Black tree có thể phù hợp hơn một cây chỉ cân bằng tại thời điểm xây dựng.
6. **Có khóa trùng không?** Chọn chính sách lưu trữ để không vô tình làm cây lệch.
7. **Thao tác nào chi phối?** Tìm kiếm, chèn, xóa, duyệt toàn cây và truy vấn theo khoảng có chi phí khác nhau.

Với truy vấn theo khoảng, một BST cân bằng có thể tìm vị trí bắt đầu trong \(O(\log n)\), sau đó xuất \(k\) kết quả trong khoảng với tổng thời gian thường là \(O(\log n+k)\), tùy cách cài đặt và yêu cầu đầu ra. Với duyệt toàn bộ cây, cân bằng không thay đổi bậc \(\Theta(n)\).

## 13. Quy trình phân tích BST theo chiều cao

Khi được yêu cầu phân tích một thao tác BST, có thể làm theo các bước:

1. **Xác định số nút \(n\)** và quy tắc xử lý khóa trùng.
2. **Xác định thứ tự chèn** hoặc cách cây được xây dựng.
3. **Vẽ hình dạng cây** hoặc lập luận về chiều cao tối đa.
4. **Dùng \(h\) làm biến trung gian:** tìm kiếm, chèn và xóa có chi phí \(O(h+1)\).
5. **Thay chiều cao theo cấu trúc:** cây cân bằng có \(h=\Theta(\log n)\); cây dạng chuỗi có \(h=\Theta(n)\).
6. **Nếu phân tích xây dựng cây, cộng chi phí từng lần chèn:** không chỉ lấy chi phí của lần chèn cuối.
7. **Phân biệt kỳ vọng và xấu nhất:** chỉ dùng kết quả kỳ vọng khi giả định thứ tự ngẫu nhiên được nêu rõ.
8. **Tính bộ nhớ:** tách bộ nhớ lưu nút và stack frame nếu cài đặt đệ quy.
9. **Nêu chiến lược tránh lệch:** chọn trung vị khi xây dựng hàng loạt hoặc dùng cây tự cân bằng nếu cần bảo đảm.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| BST luôn có chiều cao \(O(\log n)\). | BST thường không có bất biến cân bằng; chiều cao có thể là \(n-1\). |
| Khóa đã sắp xếp luôn tạo BST cân bằng. | Chèn tuần tự vào BST thường tạo một chuỗi; chọn trung vị để xây dựng mới tạo cây cân bằng. |
| Chèn \(n\) khóa có thời gian \(O(n\log n)\) trong mọi trường hợp. | Chèn tuần tự vào cây lệch có tổng chi phí \(\Theta(n^2)\). |
| Dữ liệu ngẫu nhiên bảo đảm mọi cây đều cân bằng. | Thứ tự ngẫu nhiên cho kết quả kỳ vọng tốt, nhưng vẫn tồn tại thứ tự tạo cây lệch. |
| Duyệt inorder của cây lệch chậm hơn về bậc tiệm cận. | Duyệt toàn bộ cây vẫn là \(\Theta(n)\), vì phải thăm mọi nút. |
| Cây cân bằng và BST là hai khái niệm đồng nghĩa. | BST nói về thứ tự khóa; cân bằng nói về chiều cao hoặc chênh lệch cấu trúc. |
| Chỉ cần xét số nút, không cần xét thứ tự chèn. | Thứ tự chèn quyết định hình dạng của BST thường và có thể làm thay đổi chiều cao từ logarit lên tuyến tính. |

Chiều cao là cầu nối giữa hình dạng BST và chi phí thao tác. Với cây cân bằng, \(h=O(\log n)\), nên tìm kiếm, chèn và xóa có thể thực hiện trong thời gian logarit. Với BST thường được tạo bằng cách chèn dãy tăng dần hoặc giảm dần, \(h=\Theta(n)\), và tổng chi phí xây dựng có thể lên đến \(\Theta(n^2)\). Khi thứ tự dữ liệu không được bảo đảm, hãy chọn cách xây dựng cân bằng hoặc cấu trúc tự cân bằng nếu cần kiểm soát thời gian trong trường hợp xấu nhất.
