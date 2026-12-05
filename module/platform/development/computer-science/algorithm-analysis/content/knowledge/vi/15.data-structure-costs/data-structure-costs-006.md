# BST theo chiều cao và ảnh hưởng của dữ liệu đã có thứ tự

Cây tìm kiếm nhị phân (Binary Search Tree, BST) lưu các khóa theo quan hệ thứ tự: khóa ở cây con trái nhỏ hơn khóa tại nút, còn khóa ở cây con phải lớn hơn khóa tại nút, theo quy ước không cho phép khóa trùng trong mô hình cơ bản. Nhờ tính chất này, thao tác tìm kiếm chỉ cần đi theo một đường từ gốc xuống một nút hoặc vị trí rỗng. Chi phí của đường đi phụ thuộc trực tiếp vào chiều cao cây.

Một BST không tự cân bằng có thể rất hiệu quả nếu hình dạng cây tương đối cân đối, nhưng có thể suy biến thành một danh sách liên kết nếu dữ liệu được chèn theo thứ tự tăng dần hoặc giảm dần. Khi đó, tìm kiếm, chèn và xóa có thể tăng từ \(O(\log n)\) lên \(O(n)\), còn việc xây cây bằng cách chèn tuần tự có thể tốn \(O(n^2)\). Vì vậy, phân tích BST phải xét cả số nút lẫn thứ tự dữ liệu đi vào cấu trúc.

Bài học này thuộc chương **Chi phí cấu trúc dữ liệu** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào mối quan hệ giữa chiều cao BST, thứ tự chèn, chi phí các thao tác và những cách kiểm soát cây lệch.

## 1. Tính chất thứ tự của BST

Trong BST chứa các khóa phân biệt, với mọi nút \(x\):

- Mọi khóa trong cây con trái của \(x\) nhỏ hơn khóa tại \(x\).
- Mọi khóa trong cây con phải của \(x\) lớn hơn khóa tại \(x\).
- Hai cây con trái và phải cũng phải thỏa mãn tính chất BST.

Ví dụ, chèn các khóa \(8,3,10,1,6,14,4,7,13\) theo thứ tự đó tạo ra cây:

~~~text
          8
        /   \
       3     10
      / \      \
     1   6      14
        / \     /
       4   7   13
~~~

Để tìm khóa \(7\), ta so sánh với \(8\), đi trái; so sánh với \(3\), đi phải; so sánh với \(6\), đi phải; rồi gặp \(7\). Mỗi phép so sánh quyết định tối đa một hướng đi, nên số phép so sánh tỉ lệ với độ dài đường tìm kiếm.

BST không bắt buộc hai cây con có chiều cao gần nhau. Điều kiện BST chỉ quy định thứ tự khóa, không tự bảo đảm cân bằng hình dạng.

## 2. Chiều cao của cây và ký hiệu phân tích

Gọi \(n\) là số nút trong cây. Ta định nghĩa chiều cao \(h\) là số cạnh trên đường dài nhất từ gốc đến một lá. Theo quy ước này:

- Cây rỗng có chiều cao \(-1\).
- Cây chỉ có một nút có chiều cao \(0\).
- Cây dạng đường gồm \(n\) nút có chiều cao \(n-1\).

Một số tài liệu đếm số nút trên đường thay vì số cạnh; khi đó các giá trị tăng thêm 1. Sự khác nhau này không làm thay đổi các lớp tiệm cận.

Với BST:

- Tìm kiếm đi qua tối đa \(h+1\) nút.
- Chèn mới đi theo một đường từ gốc đến vị trí rỗng, cũng cần \(O(h+1)\) thời gian.
- Xóa một nút cần tìm nút đó và có thể tìm thêm nút kế tiếp hoặc tiền nhiệm, nên thời gian vẫn \(O(h+1)\).
- Duyệt toàn bộ cây thăm \(n\) nút, nên cần \(\Theta(n)\) thời gian bất kể cây cân bằng hay lệch.

Do đó, với các thao tác đi theo một đường:

\[
T_{\mathrm{search}}(n),\
T_{\mathrm{insert}}(n),\
T_{\mathrm{delete}}(n)=O(h+1).
\]

Muốn đổi cận theo chiều cao thành cận theo số nút, ta phải biết hình dạng cây hoặc có bảo đảm cân bằng.

## 3. Chiều cao nhỏ nhất và lớn nhất có thể có

Một cây nhị phân có chiều cao \(h\) chứa tối đa:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nút. Vì vậy, nếu cây có \(n\) nút:

\[
n\leq2^{h+1}-1
\quad\Longrightarrow\quad
h\geq\log_2(n+1)-1.
\]

Chiều cao của mọi cây nhị phân có \(n\) nút do đó ít nhất là \(\Omega(\log n)\). Cây gần hoàn hảo đạt chiều cao \(\Theta(\log n)\).

Ở phía ngược lại, một cây có thể chỉ có một nút ở mỗi mức. Khi đó:

\[
h=n-1=\Theta(n).
\]

Vì vậy, với BST không có cơ chế cân bằng, chiều cao có thể nằm trong khoảng:

\[
\Omega(\log n)\leq h\leq O(n),
\]

và cả hai đầu mút đều có thể xảy ra.

## 4. Thứ tự chèn quyết định hình dạng cây

BST thông thường được xây bằng cách chèn từng khóa:

1. Nếu cây rỗng, khóa mới trở thành gốc.
2. Nếu khóa nhỏ hơn nút hiện tại, tiếp tục ở cây con trái.
3. Nếu khóa lớn hơn nút hiện tại, tiếp tục ở cây con phải.
4. Khi gặp vị trí rỗng, tạo nút mới tại đó.

Vị trí của mỗi khóa phụ thuộc các khóa đã được chèn trước đó. Vì vậy, cùng một tập khóa có thể tạo ra những cây có chiều cao rất khác nhau tùy thứ tự chèn.

Ví dụ, tập khóa \(\{10,20,30,40,50,60,70\}\):

- Chèn theo thứ tự tăng dần tạo một nhánh phải.
- Chèn theo thứ tự giảm dần tạo một nhánh trái.
- Chèn khóa gần trung vị trước, sau đó xen kẽ các trung vị của hai nửa, có thể tạo cây cân bằng.

Tập khóa không đổi, nhưng chi phí tìm kiếm và cập nhật thay đổi mạnh do hình dạng cây khác nhau.

## 5. Ví dụ 1: chèn khóa tăng dần

Xét dãy:

\[
10,20,30,40,50.
\]

Chèn \(10\) tạo gốc. Mỗi khóa sau lớn hơn tất cả khóa đã có, nên luôn được đặt ở cây con phải của nút lớn nhất:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

Với \(n\) khóa phân biệt được chèn tăng dần, cây có dạng:

~~~text
k1
  \
   k2
     \
      k3
        \
         ...
           \
            kn
~~~

Chiều cao:

\[
h=n-1=\Theta(n).
\]

Tìm khóa lớn nhất cần đi qua gần như toàn bộ cây. Tìm một khóa ở vị trí bất kỳ cũng có thể cần số phép so sánh tuyến tính theo vị trí của nó.

### 5.1. Chi phí xây cây

Lần chèn thứ nhất không cần so sánh với nút nào. Lần chèn thứ hai đi qua 1 nút. Lần chèn thứ ba đi qua 2 nút. Tổng số phép so sánh có dạng:

\[
0+1+2+\cdots+(n-1).
\]

Suy ra:

\[
\sum_{i=0}^{n-1}i
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Vì thế, xây BST không cân bằng bằng cách chèn dãy tăng dần có thời gian \(\Theta(n^2)\) trong mô hình so sánh khóa.

### 5.2. Chi phí tìm kiếm

Sau khi xây xong, tìm khóa \(x\) có thể đi qua tối đa \(n\) nút:

\[
T_{\mathrm{search}}(n)=\Theta(n)
\]

trong trường hợp xấu nhất. BST lúc này hoạt động gần như danh sách liên kết, nhưng vẫn phải trả chi phí quản lý nút và con trỏ.

## 6. Ví dụ 2: chèn khóa giảm dần

Xét dãy:

\[
50,40,30,20,10.
\]

Mỗi khóa mới nhỏ hơn mọi khóa đã chèn nên luôn được đặt ở cây con trái:

~~~text
        50
       /
      40
     /
    30
   /
  20
 /
10
~~~

Chiều cao vẫn là \(n-1\), tổng chi phí xây cây vẫn là \(\Theta(n^2)\), và tìm kiếm xấu nhất vẫn là \(\Theta(n)\).

Việc cây lệch trái hay lệch phải không quan trọng đối với lớp tiệm cận. Điều quan trọng là mỗi nút chỉ có một con và đường tìm kiếm có thể dài tuyến tính.

## 7. Ví dụ 3: cùng tập khóa nhưng chèn theo thứ tự khác

Xét tập khóa:

\[
\{10,20,30,40,50,60,70\}.
\]

Nếu chèn theo thứ tự:

\[
40,20,60,10,30,50,70,
\]

ta thu được:

~~~text
          40
        /    \
      20      60
     /  \    /  \
   10   30  50   70
~~~

Cây có chiều cao \(2=\Theta(\log 7)\), trong khi cây chèn tăng dần có chiều cao \(6\). Tìm kiếm trong cây này cần tối đa 3 phép so sánh, thay vì tối đa 7 ở cây dạng đường.

Với \(n\) khóa, nếu luôn chọn trung vị làm gốc của mỗi đoạn đã sắp xếp rồi đệ quy xây hai nửa, chiều cao là \(\Theta(\log n)\).

## 8. Phân tích chi phí tìm kiếm theo chiều cao

Tìm kiếm BST bắt đầu từ gốc và tại mỗi nút:

- Trả về nếu khóa cần tìm bằng khóa hiện tại.
- Đi trái nếu khóa cần tìm nhỏ hơn.
- Đi phải nếu khóa cần tìm lớn hơn.
- Báo không tìm thấy nếu gặp con trỏ rỗng.

Mỗi bước đi xuống một mức, nên số phép so sánh tối đa tỉ lệ với chiều cao:

\[
T_{\mathrm{search}}(n)=O(h+1).
\]

Nếu tìm kiếm thành công, độ sâu của nút chứa khóa quyết định số bước. Nếu tìm kiếm thất bại, đường đi đến vị trí rỗng quyết định số bước.

Với cây cân bằng:

\[
h=\Theta(\log n)
\quad\Longrightarrow\quad
T_{\mathrm{search}}(n)=O(\log n).
\]

Với cây suy biến:

\[
h=\Theta(n)
\quad\Longrightarrow\quad
T_{\mathrm{search}}(n)=O(n).
\]

Đây là cận xấu nhất theo cấu trúc cây. Nếu khóa thường được tìm nằm gần gốc, thời gian trung bình trên một tập truy vấn cụ thể có thể nhỏ hơn; nhưng không thể dùng điều đó thay cho bảo đảm xấu nhất.

## 9. Phân tích chi phí chèn

Chèn một khóa mới phải tìm vị trí rỗng thích hợp. Quá trình đi theo một đường tìm kiếm:

\[
T_{\mathrm{insert}}(n)=O(h+1).
\]

Sau khi tìm được vị trí, tạo nút mới thường tốn \(O(1)\) thời gian. Phần chi phí tìm vị trí chi phối tổng thời gian.

Nếu cây đã lệch thành đường, chèn một khóa có thể phải so sánh với gần tất cả \(n\) nút hiện có. Nếu chèn lần lượt một dãy tăng dần, tổng thời gian của cả quá trình là:

\[
\Theta(1)+\Theta(2)+\cdots+\Theta(n)
=\Theta(n^2).
\]

Nếu cây được giữ cân bằng sau mỗi lần chèn, chiều cao được giới hạn \(O(\log n)\), nên \(n\) lần chèn có tổng thời gian \(O(n\log n)\), ngoài chi phí sửa cân bằng vốn thường là hằng số hoặc \(O(1)\) phép quay mỗi lần cập nhật tùy cấu trúc.

## 10. Phân tích chi phí xóa

Xóa một khóa trong BST có ba trường hợp:

1. **Nút lá:** bỏ nút khỏi cha.
2. **Nút có một con:** nối cha trực tiếp với con duy nhất.
3. **Nút có hai con:** thay khóa hoặc nội dung nút bằng nút kế tiếp theo thứ tự (nhỏ nhất ở cây con phải) hoặc nút tiền nhiệm (lớn nhất ở cây con trái), rồi xóa nút thay thế ở vị trí cũ.

Tìm nút cần xóa mất \(O(h+1)\). Tìm nút kế tiếp hoặc tiền nhiệm cũng đi xuống một đường trong cây, tối đa \(O(h+1)\). Các thao tác nối con và cập nhật con trỏ sau đó thường tốn \(O(1)\).

Do đó:

\[
T_{\mathrm{delete}}(n)=O(h+1).
\]

Trong BST suy biến, xóa vẫn có thể tốn \(\Theta(n)\). Việc xóa nút không tự động làm cây cân bằng; một chuỗi cập nhật tiếp theo vẫn có thể giữ hoặc tạo hình dạng lệch.

## 11. Duyệt cây không phụ thuộc cân bằng theo cùng cách

Các phép duyệt trung thứ tự (inorder), tiền thứ tự (preorder) hoặc hậu thứ tự (postorder) thăm mỗi nút đúng một lần:

\[
T_{\mathrm{traversal}}(n)=\Theta(n).
\]

Với BST, duyệt inorder xuất các khóa theo thứ tự không giảm (nếu quy tắc xử lý khóa trùng được xác định nhất quán). Cây cân bằng hay lệch không làm thay đổi số nút cần thăm.

Tuy nhiên, bộ nhớ ngăn xếp của duyệt đệ quy phụ thuộc chiều cao:

\[
S_{\mathrm{stack}}(n)=O(h+1).
\]

Vì vậy, duyệt toàn bộ cây vẫn tuyến tính về thời gian, nhưng có thể dùng stack \(O(\log n)\) ở cây cân bằng hoặc \(O(n)\) ở cây suy biến. Duyệt lặp bằng stack tường minh cũng có thể cần bộ nhớ đến \(O(h)\).

## 12. Chi phí trung bình và thứ tự ngẫu nhiên

Trường hợp chèn tăng dần cho thấy cận xấu nhất của BST thường là tuyến tính. Nhưng nếu các khóa phân biệt được chèn theo một hoán vị ngẫu nhiên độc lập với giá trị khóa, hình dạng cây thường cân đối hơn về mặt kỳ vọng.

Với BST được tạo bằng thứ tự chèn ngẫu nhiên:

- Độ sâu kỳ vọng của một nút khóa điển hình là \(O(\log n)\).
- Chiều cao kỳ vọng của cây là \(O(\log n)\).
- Thời gian tìm kiếm hoặc chèn kỳ vọng thường là \(O(\log n)\) trong mô hình ngẫu nhiên thích hợp.
- Cận xấu nhất vẫn là \(O(n)\), vì vẫn có thể xuất hiện một hoán vị tạo cây lệch.

Cần phân biệt hai phát biểu:

- **Kỳ vọng:** trung bình theo phân phối ngẫu nhiên đã giả định.
- **Bảo đảm xấu nhất:** đúng với mọi thứ tự chèn hợp lệ.

Một hệ thống có thể nhận dữ liệu theo thứ tự có cấu trúc, chẳng hạn thời gian tăng dần, mã tăng dần hoặc kết quả đã sắp xếp. Không thể giả định thứ tự đầu vào là ngẫu nhiên nếu ứng dụng không bảo đảm điều đó.

## 13. Ví dụ về thứ tự ngẫu nhiên và tổng chi phí

Trong một BST ngẫu nhiên với các khóa phân biệt, khóa có thứ hạng \(i\) có xác suất xuất hiện ở gốc phụ thuộc vào vị trí của nó trong hoán vị. Khi gốc được chọn, các khóa nhỏ hơn và lớn hơn được phân chia vào hai cây con.

Phân tích kỳ vọng có thể lập theo truy hồi trên kích thước hai cây con. Trực giác là mỗi lần chia ngẫu nhiên thường tạo ra hai phần có kích thước không quá lệch trong nhiều trường hợp, nên độ sâu kỳ vọng tăng theo logarit.

Tuy nhiên, một lần chia có thể rất lệch, và một chuỗi chia lệch có xác suất nhỏ vẫn có thể tạo độ sâu tuyến tính. Vì vậy, kết luận kỳ vọng không xóa bỏ trường hợp xấu nhất.

Khi báo cáo độ phức tạp, nên ghi rõ:

| Mô hình | Chi phí tìm kiếm |
|---|---:|
| BST bất kỳ, trường hợp xấu nhất | \(O(n)\) |
| BST có chiều cao \(h\) đã biết | \(O(h+1)\) |
| BST xây từ thứ tự chèn ngẫu nhiên, kỳ vọng | \(O(\log n)\) |
| BST tự cân bằng có bảo đảm chiều cao | \(O(\log n)\) trong trường hợp xấu nhất |

## 14. Vì sao dữ liệu đã sắp xếp gây suy biến?

Giả sử khóa được chèn theo thứ tự tăng dần:

\[
k_1<k_2<\cdots<k_n.
\]

Khi chèn \(k_i\), mọi khóa đã có đều nhỏ hơn \(k_i\). Bắt đầu từ gốc, thuật toán luôn đi phải cho đến nút lớn nhất hiện tại rồi gắn \(k_i\) làm con phải.

Do đó, nút mới luôn trở thành phần tử cuối của một đường phải. Sau \(n\) lần chèn, cây có \(n\) nút và chiều cao \(n-1\).

Với thứ tự giảm dần, lập luận đối xứng: mỗi khóa mới đi trái ở mọi bước và cây trở thành một đường trái.

Điều này không phải lỗi của phép so sánh BST. Thuật toán chèn đang tuân thủ chính xác quy tắc thứ tự. Vấn đề là cấu trúc BST cơ bản không có thao tác tự cân bằng sau khi chèn.

## 15. Các chiến lược hạn chế cây lệch

Có nhiều cách giảm nguy cơ BST suy biến.

### 15.1. Xây cây từ dữ liệu đã sắp xếp bằng cách chọn trung vị

Nếu toàn bộ khóa đã có và được sắp xếp, có thể chọn phần tử giữa làm gốc, sau đó đệ quy xây hai nửa:

~~~text
build_balanced(A, left, right):
    if left > right:
        return null

    mid = floor((left + right) / 2)
    node = new Node(A[mid])
    node.left = build_balanced(A, left, mid - 1)
    node.right = build_balanced(A, mid + 1, right)
    return node
~~~

Mỗi phần tử được dùng để tạo đúng một nút, nên thời gian xây cây là \(\Theta(n)\) nếu đầu vào đã được sắp xếp. Cây có chiều cao \(\Theta(\log n)\), còn ngăn xếp xây cây là \(O(\log n)\) do mỗi lần đệ quy chia đoạn gần một nửa.

Nếu đầu vào chưa sắp xếp, cần sắp xếp trước, thường tốn \(O(n\log n)\) với thuật toán so sánh hiệu quả. Khi đó tổng thời gian là \(O(n\log n)\).

### 15.2. Chèn theo thứ tự trung vị

Nếu chỉ có thao tác chèn BST thông thường, có thể sắp thứ tự chèn theo trung vị trước, rồi lần lượt chèn trung vị của các đoạn con. Cách này tạo cây tương đối cân bằng với một số giả định về khóa và quy tắc trùng lặp.

Tuy nhiên, chèn từng phần tử vào BST thông thường vẫn phải tìm vị trí. Với chiều cao được giữ gần logarit trong thứ tự đã chọn, tổng chi phí thường là \(O(n\log n)\), lớn hơn xây trực tiếp từ mảng đã sắp xếp trong \(O(n)\).

### 15.3. Cây tìm kiếm nhị phân tự cân bằng

AVL tree và Red-Black tree duy trì các điều kiện cân bằng sau thao tác chèn và xóa. Chúng có thể thực hiện phép quay cục bộ để điều chỉnh hình dạng cây.

- AVL tree kiểm soát chặt chẽ chênh lệch chiều cao giữa hai cây con.
- Red-Black tree dùng các thuộc tính màu và quan hệ cấu trúc để giới hạn chiều cao theo \(O(\log n)\).

Nhờ bảo đảm chiều cao, tìm kiếm, chèn và xóa đều có cận \(O(\log n)\) trong trường hợp xấu nhất.

### 15.4. Cấu trúc ngẫu nhiên

Treap kết hợp khóa BST với ưu tiên ngẫu nhiên theo heap. Với ưu tiên được chọn phù hợp và độc lập, chiều cao kỳ vọng là \(O(\log n)\). Các cấu trúc ngẫu nhiên hữu ích khi muốn tránh phụ thuộc quá nhiều vào thứ tự đầu vào, nhưng bảo đảm kỳ vọng cần được phân biệt với bảo đảm xấu nhất.

## 16. So sánh BST thường và BST tự cân bằng

| Thuộc tính | BST không tự cân bằng | BST tự cân bằng |
|---|---|---|
| Điều kiện thứ tự khóa | Có | Có |
| Bảo đảm chiều cao \(O(\log n)\) | Không | Có |
| Tìm kiếm xấu nhất | \(O(n)\) | \(O(\log n)\) |
| Chèn xấu nhất | \(O(n)\) | \(O(\log n)\) |
| Xóa xấu nhất | \(O(n)\) | \(O(\log n)\) |
| Cập nhật cấu trúc | Nối nút đơn giản | Có thể cần phép quay hoặc đổi liên kết |
| Chi phí quản lý | Thường nhỏ hơn | Có thêm thông tin cân bằng và thao tác sửa cây |

BST thường có ưu điểm đơn giản và có thể nhanh trong dữ liệu nhỏ hoặc thứ tự đầu vào thuận lợi. Cây tự cân bằng thêm chi phí quản lý để giữ giới hạn chiều cao, nhờ đó tránh suy biến khi thứ tự đầu vào bất lợi.

## 17. Khóa trùng và ảnh hưởng đến chiều cao

Mô hình cơ bản ở trên giả sử các khóa phân biệt. Trong ứng dụng thực tế, khóa trùng có thể xuất hiện. Cần chọn quy tắc rõ ràng:

- Từ chối khóa trùng.
- Lưu số lần xuất hiện trong cùng một nút.
- Lưu danh sách giá trị có cùng khóa tại một nút.
- Luôn đưa khóa bằng nhau về một phía cố định.

Nếu mọi khóa trùng được đưa về cùng một phía, một dãy khóa giống hệt nhau có thể tạo thành đường dài \(\Theta(n)\). Lưu số lần xuất hiện tại cùng một nút giúp tránh tăng chiều cao chỉ vì có nhiều bản ghi mang cùng khóa.

Quy tắc khóa trùng cũng ảnh hưởng tính đúng đắn của tìm kiếm, duyệt inorder, chèn và xóa. Không được áp dụng lập luận cây cân bằng cho dữ liệu có khóa trùng nếu chưa nêu cách biểu diễn chúng.

## 18. Chi phí bộ nhớ theo chiều cao

Mỗi nút BST thường lưu khóa và hai con trỏ trái, phải. Nếu có thêm con trỏ cha, bộ nhớ mỗi nút vẫn là \(O(1)\). Do đó, lưu toàn bộ cây cần:

\[
S_{\mathrm{tree}}(n)=\Theta(n).
\]

Chiều cao ảnh hưởng chủ yếu đến bộ nhớ phụ của các thao tác đệ quy:

- Tìm kiếm đệ quy: stack \(O(h)\).
- Chèn đệ quy: stack \(O(h)\).
- Xóa đệ quy: stack \(O(h)\).
- Duyệt đệ quy: stack \(O(h)\).

Với cây cân bằng, stack là \(O(\log n)\). Với cây suy biến, stack có thể là \(O(n)\), dẫn đến nguy cơ tràn ngăn xếp khi \(n\) lớn.

Phiên bản lặp có thể loại bỏ ngăn xếp lời gọi đệ quy, nhưng nếu cần quay lại nút cha, thuật toán có thể phải giữ con trỏ cha hoặc một stack tường minh. Cần tính bộ nhớ của cơ chế thay thế, không chỉ nhìn việc bỏ đệ quy.

## 19. Truy vấn theo khoảng và ảnh hưởng của cây lệch

BST có thể hỗ trợ truy vấn các khóa trong khoảng \([L,R]\) bằng cách duyệt có cắt tỉa:

- Bỏ cây con trái nếu khóa hiện tại nhỏ hơn \(L\) và mọi khóa trái còn nhỏ hơn nữa.
- Bỏ cây con phải nếu khóa hiện tại lớn hơn \(R\) và mọi khóa phải còn lớn hơn nữa.
- Ghi nhận nút nếu khóa nằm trong khoảng.

Nếu có \(k\) khóa đầu ra, một cận thường dùng cho cây cân bằng là \(O(\log n+k)\) trong cách truy vấn có cắt tỉa phù hợp. Với cây không cân bằng, chi phí có thể phụ thuộc chiều cao:

\[
O(h+k)
\]

trong nhiều mô hình truy vấn, nhưng đường đi thực tế và số nút bị thăm còn phụ thuộc vị trí khoảng truy vấn. Cây lệch có thể khiến việc tìm điểm bắt đầu hoặc đi qua nhánh dài tốn \(O(n)\).

Nếu phải xuất \(k\) khóa, riêng đầu ra cần \(\Omega(k)\) thời gian. Cấu trúc dữ liệu không thể loại bỏ cận dưới do kích thước kết quả.

## 20. So sánh với mảng đã sắp xếp

Nếu dữ liệu ít cập nhật và chủ yếu cần tìm kiếm, mảng đã sắp xếp cho phép tìm nhị phân trong \(O(\log n)\) thời gian. Nhưng chèn hoặc xóa ở giữa mảng thường cần dịch chuyển \(O(n)\) phần tử.

BST cân bằng cung cấp tìm kiếm, chèn và xóa \(O(\log n)\) trong trường hợp xấu nhất, đổi lại cần lưu con trỏ và quản lý cấu trúc nút.

BST thường không cân bằng không bảo đảm ưu thế này: khi cây lệch, tìm kiếm cũng có thể là \(O(n)\), trong khi vẫn phải chịu chi phí bộ nhớ con trỏ của cây.

| Cấu trúc | Tìm kiếm | Chèn | Xóa |
|---|---:|---:|---:|
| Mảng chưa sắp xếp | \(O(n)\) | \(O(1)\) ở cuối nếu còn chỗ | \(O(n)\) nếu cần giữ thứ tự |
| Mảng đã sắp xếp | \(O(\log n)\) | \(O(n)\) | \(O(n)\) |
| BST thường | \(O(h)\), xấu nhất \(O(n)\) | \(O(h)\), xấu nhất \(O(n)\) | \(O(h)\), xấu nhất \(O(n)\) |
| BST tự cân bằng | \(O(\log n)\) | \(O(\log n)\) | \(O(\log n)\) |

Lựa chọn cấu trúc nên dựa trên tỉ lệ tìm kiếm/cập nhật, yêu cầu cận xấu nhất, chi phí bộ nhớ và đặc điểm thứ tự dữ liệu.

## 21. Đo thực nghiệm chiều cao và chi phí thao tác

Để kiểm tra ảnh hưởng của thứ tự đầu vào, có thể tạo nhiều bộ dữ liệu chứa cùng một tập khóa:

1. Thứ tự tăng dần.
2. Thứ tự giảm dần.
3. Thứ tự ngẫu nhiên.
4. Thứ tự gần tăng dần hoặc có các cụm đã sắp xếp.
5. Thứ tự trung vị trước rồi đến các đoạn con.

Với mỗi trường hợp, đo:

- Chiều cao cuối cùng của cây.
- Tổng số phép so sánh khi xây cây.
- Thời gian chèn toàn bộ khóa.
- Số phép so sánh cho tìm kiếm thành công và thất bại.
- Thời gian xóa các khóa được chọn.
- Bộ nhớ nút và độ sâu stack tối đa.

Nên dùng cùng tập khóa để tách ảnh hưởng của thứ tự khỏi ảnh hưởng của giá trị khóa. Chạy nhiều hoán vị ngẫu nhiên để quan sát phân phối, không chỉ một lần chạy.

Đo thực nghiệm chịu ảnh hưởng của bộ cấp phát, cache, cách cài đặt con trỏ và phần cứng. Số đo giúp kiểm tra xu hướng, còn chứng minh \(O(n)\), \(O(\log n)\) hoặc \(\Theta(n^2)\) phải dựa trên cấu trúc và mô hình đầu vào.

## 22. Quy trình phân tích một BST

Khi đánh giá BST trong một bài toán, hãy thực hiện:

1. **Xác định quy tắc khóa:** khóa có phân biệt không, khóa trùng được xử lý thế nào?
2. **Xác định cách xây cây:** chèn tuần tự, xây từ mảng đã sắp xếp, hay dùng cây tự cân bằng?
3. **Xác định mô hình đầu vào:** thứ tự bất kỳ, tăng dần, giảm dần, gần có thứ tự hay ngẫu nhiên?
4. **Tính hoặc chặn chiều cao:** dùng \(h\) làm tham số trung gian.
5. **Phân tích từng thao tác:** tìm, chèn và xóa thường đi theo một đường nên có chi phí \(O(h+1)\).
6. **Cộng chi phí xây cây:** nếu chèn tuần tự, cộng chi phí của từng lần chèn; không chỉ lấy chi phí của một thao tác.
7. **Tính bộ nhớ:** tách bộ nhớ \(O(n)\) của các nút với stack \(O(h)\) của thao tác đệ quy.
8. **Phân biệt kỳ vọng và xấu nhất:** thứ tự ngẫu nhiên có thể cho kỳ vọng logarit nhưng không tạo bảo đảm xấu nhất cho BST thường.
9. **Xem xét cấu trúc thay thế:** nếu cần cận \(O(\log n)\) với mọi đầu vào, dùng AVL, Red-Black hoặc cấu trúc tự cân bằng phù hợp.
10. **Đo trên dữ liệu đại diện:** so sánh chiều cao, phép so sánh, thời gian và bộ nhớ.

## 23. Những lỗi thường gặp

- **Cho rằng BST luôn có chiều cao \(\log n\):** BST cơ bản không tự cân bằng; chiều cao có thể là \(n-1\).
- **Chỉ xét số khóa mà bỏ thứ tự chèn:** cùng một tập khóa có thể tạo cây cân bằng hoặc suy biến.
- **Dùng cận kỳ vọng như bảo đảm xấu nhất:** thứ tự ngẫu nhiên có thể cho hiệu năng tốt trung bình nhưng vẫn có trường hợp tuyến tính.
- **Chỉ phân tích một thao tác rồi quên tổng chi phí xây cây:** chèn dãy tăng dần tạo tổng \(0+1+\cdots+(n-1)=\Theta(n^2)\).
- **Nhầm thời gian duyệt với thời gian tìm kiếm:** duyệt toàn bộ cây luôn thăm \(n\) nút, còn tìm kiếm phụ thuộc chiều cao.
- **Bỏ qua stack đệ quy:** cây lệch có thể gây độ sâu gọi tuyến tính và tràn stack.
- **Giả định khóa trùng tự được xử lý:** cần nêu quy tắc biểu diễn và ảnh hưởng của nó đến chiều cao.
- **Coi chèn trung vị và xây trực tiếp là cùng chi phí:** xây từ mảng đã sắp xếp có thể là \(O(n)\), còn chèn từng khóa vào BST thường có thể là \(O(n\log n)\) ngay cả khi thứ tự chèn được chọn tốt.
- **Không tính chi phí cân bằng:** cây AVL hoặc Red-Black cần thêm thao tác cập nhật cấu trúc để giữ bảo đảm chiều cao.

## 24. Tự kiểm tra

**Câu 1.** Vì sao chi phí tìm kiếm trong BST phụ thuộc chiều cao?

**Đáp án:** Mỗi phép so sánh chỉ chọn một cây con, nên thuật toán đi theo một đường từ gốc xuống. Số nút trên đường dài nhất bị chặn bởi \(h+1\).

**Câu 2.** Chèn \(n\) khóa phân biệt theo thứ tự tăng dần vào BST thường tạo cây có chiều cao bao nhiêu?

**Đáp án:** \(n-1\) cạnh theo quy ước chiều cao đếm cạnh, vì mỗi khóa mới trở thành con phải của nút lớn nhất hiện tại.

**Câu 3.** Tổng thời gian xây BST bằng cách chèn dãy tăng dần là bao nhiêu?

**Đáp án:** \(\Theta(n^2)\), vì các lần chèn lần lượt cần khoảng 0, 1, 2, ..., \(n-1\) phép so sánh.

**Câu 4.** Cùng một tập khóa có thể tạo cây khác nhau không?

**Đáp án:** Có. Thứ tự chèn quyết định vị trí từng khóa và do đó quyết định hình dạng, chiều cao và chi phí thao tác.

**Câu 5.** Nếu xây BST từ mảng đã sắp xếp bằng cách chọn trung vị làm gốc đệ quy, thời gian xây cây là bao nhiêu?

**Đáp án:** \(\Theta(n)\), vì mỗi phần tử tạo đúng một nút và được xử lý một lần.

**Câu 6.** BST tự cân bằng khác BST thường ở bảo đảm nào?

**Đáp án:** AVL và Red-Black duy trì chiều cao \(O(\log n)\) trong trường hợp xấu nhất, nhờ đó tìm kiếm, chèn và xóa có cận logarit.

**Câu 7.** Duyệt inorder có thời gian phụ thuộc chiều cao hay số nút?

**Đáp án:** Thời gian là \(\Theta(n)\), vì phải thăm mọi nút. Bộ nhớ stack của bản đệ quy lại phụ thuộc chiều cao \(O(h)\).

**Câu 8.** Vì sao không được dùng kết quả kỳ vọng \(O(\log n)\) của thứ tự chèn ngẫu nhiên làm bảo đảm cho mọi đầu vào?

**Đáp án:** Kỳ vọng chỉ đúng theo phân phối ngẫu nhiên đã giả định. Một thứ tự chèn cụ thể như tăng dần vẫn có thể tạo cây lệch với chiều cao \(\Theta(n)\).

## Kết luận

Chi phí thao tác trên BST phụ thuộc trực tiếp vào chiều cao \(h\): tìm kiếm, chèn và xóa có chi phí \(O(h+1)\), còn duyệt toàn bộ cây cần \(\Theta(n)\) thời gian. BST thường không bảo đảm chiều cao logarit. Khi chèn khóa tăng dần hoặc giảm dần, cây có thể suy biến thành một đường, khiến chiều cao \(\Theta(n)\), thao tác tìm kiếm tuyến tính và tổng chi phí xây cây \(\Theta(n^2)\). Thứ tự chèn thuận lợi hoặc ngẫu nhiên có thể tạo cây thấp hơn, nhưng chỉ cấu trúc tự cân bằng mới bảo đảm \(O(\log n)\) cho mọi đầu vào. Khi phân tích cần tách số nút, chiều cao, tổng chi phí xây dựng, chi phí từng thao tác và bộ nhớ stack để đánh giá đúng ảnh hưởng của dữ liệu đã có thứ tự.
