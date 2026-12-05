# Cây cân bằng và số lần cập nhật thông tin phụ

*Chương: Chi phí cấu trúc dữ liệu*

Cây tìm kiếm nhị phân cân bằng giữ chiều cao ở mức \(O(\log n)\), nhờ đó tìm kiếm, chèn và xóa có thể thực hiện trong thời gian logarithm. Để duy trì tính cân bằng và hỗ trợ truy vấn phong phú, mỗi nút thường lưu thêm thông tin như chiều cao cây con, hệ số cân bằng, số nút con, tổng giá trị, giá trị nhỏ nhất/lớn nhất hoặc cận lớn nhất của một khoảng.

Các trường bổ sung này được gọi là **thông tin phụ** (metadata hoặc augmentation). Chúng giúp trả lời truy vấn nhanh, nhưng phải được cập nhật khi cấu trúc cây thay đổi. Một phép chèn có thể làm thay đổi thông tin tại nút lá, các tổ tiên trên đường đi tìm kiếm và một số nút bị ảnh hưởng bởi phép quay. Vì cây cân bằng có chiều cao logarithm, số nút cần cập nhật thường cũng là \(O(\log n)\), với điều kiện mỗi lần tính lại metadata có chi phí hằng số.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Việc đếm số lần cập nhật metadata là một phần của phân tích chi phí thao tác trên cấu trúc dữ liệu.

## 1. Vì sao cây cần thông tin phụ?

Cây tìm kiếm nhị phân lưu các khóa theo thứ tự: khóa ở cây con trái nhỏ hơn khóa tại nút, còn khóa ở cây con phải lớn hơn khóa tại nút. Nếu cây có chiều cao \(h\), tìm kiếm một khóa đi qua tối đa \(h+1\) nút.

Khi cây mất cân bằng, \(h\) có thể tăng đến \(n-1\), khiến thao tác tìm kiếm suy giảm thành \(O(n)\). Cây AVL và cây đỏ-đen (red-black tree) duy trì các điều kiện cân bằng để bảo đảm:

\[
h=O(\log n).
\]

Ngoài các liên kết trái/phải và khóa, một nút có thể lưu:

- Chiều cao cây con để kiểm tra cân bằng AVL.
- Màu đỏ/đen hoặc thông tin liên quan đến bất biến của cây đỏ-đen.
- Số nút trong cây con để tìm phần tử thứ \(k\).
- Tổng, min, max hoặc một phép gộp khác trên cây con.
- Đầu mút lớn nhất của các khoảng trong cây khoảng (interval tree).
- Giá trị băm của chuỗi hoặc cấu trúc được biểu diễn bởi cây.

Metadata làm tăng bộ nhớ mỗi nút và tạo thêm công việc khi cập nhật. Đổi lại, nó có thể biến một truy vấn phải duyệt nhiều nút thành truy vấn \(O(\log n)\).

## 2. Metadata của một nút thường được tính từ đâu?

Một cách thiết kế thuận tiện là định nghĩa thông tin phụ tại nút \(v\) bằng thông tin của chính nút và hai cây con:

\[
M(v)=F\bigl(value(v),M(left(v)),M(right(v))\bigr).
\]

Quy ước metadata của cây rỗng là một giá trị cơ sở thích hợp. Khi đó, sau khi thay đổi một nút con, ta có thể tính lại metadata của nút cha bằng cách gọi hàm kết hợp \(F\).

Ví dụ, kích thước cây con:

\[
size(v)=1+size(left(v))+size(right(v)).
\]

Tổng các khóa trong cây con:

\[
sum(v)=key(v)+sum(left(v))+sum(right(v)).
\]

Giá trị lớn nhất trong cây con:

\[
max(v)=\max\{key(v),max(left(v)),max(right(v))\}.
\]

Chiều cao:

\[
height(v)=1+\max\{height(left(v)),height(right(v))\}.
\]

Nếu mỗi phép tính \(F\) chỉ dùng một số phép toán cố định, chi phí cập nhật metadata tại một nút là \(O(1)\).

### 2.1. Metadata kết hợp được

Một metadata phù hợp với cây thường có thể được tính từ metadata của hai cây con và dữ liệu tại nút cha. Tính chất này cho phép sửa một nhánh rồi cập nhật dần lên gốc.

Ví dụ:

| Metadata | Công thức tại nút | Chi phí tính lại thường gặp |
|---|---|---:|
| Số nút cây con | \(1+size(L)+size(R)\) | \(O(1)\) |
| Tổng khóa | \(key+sum(L)+sum(R)\) | \(O(1)\) |
| Min/max | min hoặc max của ba giá trị | \(O(1)\) |
| Chiều cao | \(1+\max(height(L),height(R))\) | \(O(1)\) |
| Tổng XOR | \(key\oplus xor(L)\oplus xor(R)\) | \(O(1)\) |
| Hash cây con | Kết hợp hash hai con và khóa | \(O(1)\) nếu phép kết hợp có chi phí cố định |
| Danh sách đã sắp xếp của cả cây con | Trộn hai danh sách con | Có thể \(O(size(v))\) |

Không phải mọi trường phụ đều có thể tính trong \(O(1)\). Nếu mỗi lần cập nhật phải trộn một mảng lớn hoặc quét toàn bộ cây con, chi phí tổng thể có thể vượt \(O(\log n)\), dù số nút được thăm chỉ là logarithm.

## 3. Vì sao chỉ một đường đi cần được cập nhật?

Khi chèn khóa \(x\) vào cây tìm kiếm nhị phân, thuật toán đi từ gốc xuống lá theo các phép so sánh. Nút mới được gắn vào một vị trí rỗng trên đường đi đó.

Chỉ các nút trên đường đi từ gốc đến vị trí chèn mới có cây con thay đổi. Các cây con nằm ngoài đường đi không bị thay đổi, nên metadata của chúng vẫn đúng.

Sau khi chèn, thuật toán cập nhật ngược từ nút mới lên gốc:

1. Tính lại metadata của nút cha từ hai cây con.
2. Kiểm tra điều kiện cân bằng tại nút đó.
3. Nếu cần, thực hiện phép quay hoặc tái cân bằng.
4. Cập nhật metadata của các nút bị phép quay ảnh hưởng.

Nếu chiều cao cây là \(h\), có tối đa \(h+1\) nút trên đường đi. Với cây cân bằng, \(h=O(\log n)\), nên số lần tính lại metadata trên đường đi là \(O(\log n)\).

Xóa một nút cũng có cấu trúc tương tự. Trường hợp nút có hai con thường thay khóa hoặc nội dung bằng nút kế tiếp/nút tiền nhiệm theo thứ tự, rồi xóa nút thay thế ở một đường đi. Những tổ tiên có cây con thay đổi cần được cập nhật.

## 4. Cập nhật metadata sau phép quay

Phép quay thay đổi một số liên kết cha-con nhưng giữ nguyên thứ tự duyệt giữa (in-order) của các khóa. Một phép quay trái chỉ thay đổi quan hệ giữa hai nút chính và một cây con trung gian.

Trước phép quay trái tại \(x\):

~~~text
        x
       / \
      A   y
         / \
        B   C
~~~

Sau phép quay:

~~~text
          y
         / \
        x   C
       / \
      A   B
~~~

Chỉ metadata của \(x\) và \(y\) cần được tính lại trực tiếp. Thứ tự phải là:

1. Tính lại \(x\), vì cây con mới của \(x\) là \(A\) và \(B\).
2. Tính lại \(y\), vì cây con mới của \(y\) gồm cây gốc \(x\) vừa cập nhật và \(C\).

Mã giả:

~~~text
rotate_left(x):
    y = x.right
    B = y.left

    x.right = B
    y.left = x

    pull(x)       # cập nhật nút thấp hơn trước
    pull(y)       # rồi cập nhật gốc mới
    return y
~~~

Trong đó **pull(v)** tính lại tất cả metadata của \(v\) từ khóa và metadata của hai con. Phép quay phải đối xứng với thứ tự cập nhật tương ứng.

Một phép quay đơn cần số phép tính metadata hằng số nếu mỗi trường phụ có hàm kết hợp \(O(1)\). Quay kép gồm hai phép quay đơn, nên cũng chỉ cần \(O(1)\) lần tính lại metadata tại các nút trực tiếp bị ảnh hưởng.

## 5. Đếm số lần cập nhật: đường đi cộng phép quay

Đặt:

- \(h\): chiều cao cây trước hoặc trong thao tác.
- \(r\): số phép quay đơn được thực hiện.
- \(k\): số trường metadata lưu ở mỗi nút.
- \(c\): chi phí tính lại một trường metadata.

Một cận tổng quát cho công việc cập nhật metadata là:

\[
O(khc+ krc).
\]

Nếu \(k\) là hằng số, \(c=O(1)\), và số phép quay \(r=O(h)\), thì:

\[
T_{\mathrm{metadata}}=O(h)=O(\log n).
\]

Đây là cách đếm bảo thủ: một nút có thể được tính lại nhiều hơn một lần nếu nó vừa nằm trên đường đi vừa tham gia phép quay. Số lần tính lại vẫn bị chặn bởi số nút trên đường đi cộng một lượng hằng số cho mỗi phép quay.

Số lần **ghi thực tế** có thể ít hơn số lần tính lại. Chẳng hạn, một giá trị min hoặc max có thể không đổi sau khi chèn. Một cài đặt có thể dừng lan truyền một số trường metadata khi giá trị không đổi, nhưng cận xấu nhất vẫn thường là \(O(\log n)\).

## 6. Cây AVL: cập nhật chiều cao và hệ số cân bằng

Cây AVL yêu cầu tại mỗi nút, độ chênh chiều cao giữa cây con trái và phải không vượt quá 1:

\[
|height(left(v))-height(right(v))|\le1.
\]

Thông tin phụ thường được lưu là chiều cao của mỗi cây con hoặc hệ số cân bằng:

\[
bf(v)=height(left(v))-height(right(v)).
\]

Khi chèn hoặc xóa:

- Đường đi tìm vị trí có chiều dài \(O(\log n)\).
- Chiều cao và hệ số cân bằng của các tổ tiên có thể cần cập nhật.
- Nếu xuất hiện nút mất cân bằng, thực hiện một trong các kiểu quay đơn hoặc quay kép.

### 6.1. Chèn vào AVL

Sau khi chèn một nút, độ cao thay đổi có thể truyền ngược lên các tổ tiên. Tại tổ tiên mất cân bằng đầu tiên trên đường đi từ dưới lên, một phép quay đơn hoặc kép khôi phục cân bằng. Trong thao tác chèn AVL chuẩn, chỉ cần một điểm tái cân bằng, tức tối đa hai phép quay đơn trong một phép quay kép.

Tuy nhiên, các metadata khác như kích thước cây con hoặc tổng khóa vẫn có thể cần cập nhật dọc toàn bộ đường đi từ vị trí chèn lên gốc. Vì vậy không được kết luận số lần cập nhật mọi metadata là \(O(1)\) chỉ vì số điểm tái cân bằng sau chèn là hằng số.

### 6.2. Xóa khỏi AVL

Sau khi xóa, chiều cao cây con có thể giảm và làm nhiều tổ tiên lần lượt mất cân bằng. Việc tái cân bằng có thể tiếp tục ở nhiều mức, nên số phép quay đơn trong trường hợp xấu nhất là \(O(\log n)\).

Mỗi phép quay vẫn chỉ sửa một số nút cố định. Tổng số nút bị cập nhật bởi đường đi và các phép quay vì thế vẫn là \(O(\log n)\), nếu metadata tại mỗi nút có chi phí tính lại hằng số.

## 7. Cây đỏ-đen: màu, tái tô và metadata

Cây đỏ-đen duy trì các bất biến về màu nút và số nút đen trên các đường đi từ gốc đến lá. Các bất biến này bảo đảm chiều cao \(O(\log n)\).

Thông tin cân bằng chính là màu đỏ/đen cùng cấu trúc liên kết. Sau chèn hoặc xóa, thuật toán sửa vi phạm bằng:

- Tái tô màu một số nút.
- Thực hiện phép quay trái hoặc phải.
- Tiếp tục kiểm tra các quan hệ màu ở tổ tiên khi cần.

Trong thuật toán cây đỏ-đen chuẩn:

- Chèn có thể cần \(O(\log n)\) bước tái tô, nhưng số phép quay bị chặn bởi một hằng số (thường tối đa hai phép quay đơn).
- Xóa có thể cần \(O(\log n)\) bước sửa màu; số phép quay cũng bị chặn bởi một hằng số trong thuật toán chuẩn (thường tối đa ba phép quay đơn).

Nếu cây đỏ-đen được tăng cường bằng **size**, **sum** hoặc **max**, các trường này vẫn phải được cập nhật trên đường đi bị ảnh hưởng. Vì vậy tổng công việc metadata vẫn là \(O(\log n)\), dù số phép quay là hằng số.

## 8. Ví dụ: cây thứ tự thống kê

Cây thứ tự thống kê (order-statistic tree) là cây tìm kiếm cân bằng lưu thêm kích thước cây con:

\[
size(v)=1+size(left(v))+size(right(v)).
\]

Nhờ trường **size**, ta có thể tìm phần tử đứng thứ \(k\) theo thứ tự tăng dần mà không duyệt toàn bộ cây.

Tại nút \(v\), đặt:

\[
L=size(left(v)).
\]

- Nếu \(k=L+1\), khóa tại \(v\) chính là phần tử thứ \(k\).
- Nếu \(k\le L\), tiếp tục tìm trong cây con trái với cùng \(k\).
- Nếu \(k>L+1\), tiếp tục tìm trong cây con phải với chỉ số mới \(k-L-1\).

Mỗi bước đi xuống một mức của cây. Vì chiều cao \(O(\log n)\), truy vấn chọn phần tử thứ \(k\) có thời gian \(O(\log n)\).

### 8.1. Chi phí duy trì size

Khi chèn một khóa, mọi tổ tiên trên đường đi đến vị trí chèn có kích thước cây con tăng 1. Có \(O(\log n)\) tổ tiên, nên có \(O(\log n)\) cập nhật **size**.

Khi xóa, kích thước các cây con liên quan giảm 1. Số nút cần cập nhật cũng là \(O(\log n)\).

Khi quay, kích thước của các nút trực tiếp tham gia quay được tính lại bằng hai phép cộng và một hằng số. Không cần đếm lại toàn bộ các nút trong cây con.

## 9. Ví dụ: cây khoảng lưu đầu mút lớn nhất

Một interval tree có thể lưu các khoảng \([low,high]\) tại các nút của cây tìm kiếm cân bằng. Mỗi nút giữ metadata:

\[
maxHigh(v)=\max\{
high(v),maxHigh(left(v)),maxHigh(right(v))
\}.
\]

Metadata này cho phép bỏ qua một cây con khi đầu mút lớn nhất của nó nhỏ hơn điểm hoặc khoảng đang tìm. Nhờ vậy, một số truy vấn giao nhau có thể tránh duyệt những nhánh chắc chắn không chứa lời giải.

Khi chèn hoặc xóa một khoảng, **maxHigh** có thể thay đổi tại các tổ tiên trên đường đi. Mỗi lần tính lại chỉ cần lấy max của ba giá trị, nên chi phí là \(O(1)\) mỗi nút và \(O(\log n)\) trên đường đi.

Nếu thực hiện phép quay, chỉ các nút trực tiếp tham gia quay cần được tính lại theo thứ tự từ dưới lên. Cây vẫn giữ cùng tập khoảng trong cây con được quay, nhưng cấu trúc phân cấp của các cây con thay đổi.

## 10. Nhiều trường metadata trên cùng một nút

Một nút có thể lưu đồng thời:

\[
M(v)=(size(v),sum(v),min(v),max(v),height(v)).
\]

Nếu số trường là hằng số và mỗi trường có thể tính từ khóa cùng metadata hai con trong \(O(1)\), hàm **pull(v)** vẫn có chi phí \(O(1)\).

Ví dụ:

~~~text
pull(v):
    size(v)   = 1 + size(left) + size(right)
    sum(v)    = key(v) + sum(left) + sum(right)
    min(v)    = min(key(v), min(left), min(right))
    max(v)    = max(key(v), max(left), max(right))
    height(v) = 1 + max(height(left), height(right))
~~~

Nếu có \(k\) trường độc lập, mỗi trường tính trong \(O(1)\), một lần **pull** tốn \(O(k)\). Khi \(k=O(1)\), cập nhật trên đường đi dài \(O(\log n)\) vẫn có thời gian \(O(\log n)\).

Nếu \(k\) là tham số đầu vào, phải giữ \(k\) trong biểu thức. Ví dụ, một nút lưu \(k\) bộ đếm và cập nhật tất cả sau mỗi thay đổi có thể làm một thao tác tốn \(O(k\log n)\).

## 11. Khi metadata không thể cập nhật trong thời gian hằng số

Không phải metadata nào cũng có công thức gộp rẻ. Giả sử mỗi nút lưu toàn bộ danh sách khóa đã sắp xếp trong cây con. Sau một phép quay hoặc chèn, việc tạo lại danh sách có thể cần duyệt hoặc trộn một số lượng phần tử tỷ lệ với kích thước cây con.

Khi đó, dù chỉ có \(O(\log n)\) nút trên đường đi, tổng chi phí không còn tự động là \(O(\log n)\). Nếu tại nút có cây con kích thước \(s\), chi phí cập nhật là \(O(s)\), tổng trên đường đi có thể lên đến \(O(n)\).

Một số cách giảm chi phí:

- Lưu một summary nhỏ thay vì toàn bộ dữ liệu.
- Chọn phép kết hợp có tính kết hợp và chi phí cố định.
- Dùng cấu trúc dữ liệu phụ riêng nếu cần truy vấn phức tạp.
- Dùng lazy propagation khi cập nhật theo đoạn có thể trì hoãn.
- Phân tích chi phí gộp và chi phí khấu hao nếu cập nhật có cấu trúc đặc biệt.

Điều kiện để có \(O(\log n)\) không chỉ là cây cao logarithm; thao tác tính lại metadata tại mỗi nút cũng phải đủ rẻ.

## 12. Đếm số lần ghi khác với số lần đọc

Trong một thao tác cập nhật, thuật toán có thể:

- Đọc metadata của các con để tính giá trị mới.
- Ghi metadata mới tại nút cha.
- Ghi màu hoặc hệ số cân bằng.
- Sửa con trỏ trái/phải và liên kết cha.
- Tính lại một số nút sau phép quay.

Nếu phân tích số lần cập nhật thông tin phụ, hãy đếm số trường được ghi hoặc tính lại. Nếu phân tích thời gian, hãy tính cả phép đọc, phép so sánh, phép tính và thao tác con trỏ.

Ví dụ, một đường đi có \(h+1\) nút, mỗi nút có \(k\) trường metadata. Cận đơn giản cho số lần ghi metadata là:

\[
W_{\mathrm{path}}\le k(h+1).
\]

Nếu có \(r\) phép quay đơn, mỗi phép quay tính lại hai nút, ta có thêm tối đa \(2kr\) lần ghi:

\[
W_{\mathrm{total}}=O(k(h+r)).
\]

Với \(k=O(1)\), \(h=O(\log n)\), \(r=O(\log n)\), số lần ghi là \(O(\log n)\).

Đây là cận số lần cập nhật trường. Số byte ghi thực tế còn phụ thuộc kích thước mỗi trường và cách bố trí nút trong bộ nhớ.

## 13. Chứng minh bất biến metadata

Muốn tin rằng metadata luôn đúng, cần chứng minh nó được duy trì sau mọi thao tác.

Với metadata dạng:

\[
M(v)=F(value(v),M(left(v)),M(right(v))),
\]

ta có thể chứng minh bằng quy nạp cấu trúc:

**Cơ sở:** Với cây rỗng, metadata được gán giá trị cơ sở đúng, chẳng hạn \(size(\varnothing)=0\), \(sum(\varnothing)=0\), \(height(\varnothing)=-1\) hoặc một quy ước tương đương.

**Bước quy nạp:** Giả sử metadata của hai cây con đúng. Hàm **pull(v)** áp dụng đúng công thức \(F\), nên metadata tại \(v\) đúng.

Sau một thao tác chèn/xóa, cập nhật từ dưới lên bảo đảm mỗi nút được tính từ các cây con đã đúng. Sau phép quay, thứ tự cập nhật các nút bị ảnh hưởng cũng phải đi từ nút thấp hơn đến gốc mới. Vì vậy bất biến metadata được khôi phục.

Chứng minh này phụ thuộc việc mọi đường cập nhật đều gọi **pull** ở đúng các nút. Bỏ sót một tổ tiên hoặc cập nhật sai thứ tự sau phép quay có thể khiến metadata sai dù cấu trúc tìm kiếm vẫn giữ thứ tự.

## 14. Ví dụ chi tiết: quay phải và cập nhật kích thước

Xét cây:

~~~text
          30
         /  \
       20    40
      /
    10
~~~

Metadata kích thước:

- **size(10) = 1**.
- **size(20) = 2**.
- **size(40) = 1**.
- **size(30) = 4**.

Sau khi quay phải tại 30:

~~~text
          20
         /  \
       10    30
               \
                40
~~~

Ta tính lại nút 30 trước. Trong cấu trúc sau quay, con trái của 30 là cây con trung gian \(B\), ở ví dụ này rỗng; con phải là 40. Do đó:

\[
size(30)=1+0+1=2.
\]

Tiếp theo tính lại gốc mới 20:

\[
size(20)=1+size(10)+size(30)=1+1+2=4.
\]

Chỉ hai nút trực tiếp tham gia quay được tính lại. Không cần đếm lại toàn bộ bốn nút trong cây.

## 15. So sánh chi phí cập nhật ở AVL và cây đỏ-đen

| Thành phần | AVL | Cây đỏ-đen |
|---|---|---|
| Chiều cao | \(O(\log n)\) | \(O(\log n)\) |
| Cập nhật metadata trên đường đi | \(O(\log n)\) | \(O(\log n)\) |
| Chèn: số phép quay đơn | \(O(1)\), tối đa hai | \(O(1)\), tối đa hai trong thuật toán chuẩn |
| Xóa: số phép quay đơn | Có thể \(O(\log n)\) | \(O(1)\), tối đa ba trong thuật toán chuẩn |
| Sửa màu hoặc hệ số cân bằng | Cập nhật chiều cao/balance factor trên đường đi | Có thể tái tô \(O(\log n)\) nút |
| Metadata gộp \(O(1)\) | Tổng cập nhật \(O(\log n)\) | Tổng cập nhật \(O(\log n)\) |

Số phép quay không phải toàn bộ chi phí cập nhật. Ngay cả khi chỉ có một phép quay, metadata như kích thước cây con vẫn có thể phải cập nhật trên nhiều tổ tiên.

## 16. Tối ưu cập nhật khi giá trị không thay đổi

Một số metadata có thể ngừng lan truyền sớm nếu giá trị tại nút không đổi sau khi cập nhật cây con.

Ví dụ, nếu metadata là giá trị lớn nhất và ta chèn một khóa nhỏ hơn max hiện tại vào cây con trái, giá trị max của nút cha có thể không đổi. Khi biết chắc metadata của nút cha không đổi, một số trường phụ thuộc chỉ vào max có thể không cần tính tiếp ở các tổ tiên.

Tuy nhiên:

- Metadata khác như **size** vẫn thay đổi.
- Một phép quay có thể làm thay đổi chiều cao hoặc quan hệ cây con.
- Xóa phần tử đang giữ giá trị min/max có thể làm giá trị thay đổi và lan truyền lên cao.
- Cận tốt nhất theo dữ liệu cụ thể không thay thế cận xấu nhất.

Nếu có nhiều trường metadata, có thể mỗi trường có điểm dừng lan truyền khác nhau. Một cài đặt tối ưu cần theo dõi trường nào đã ổn định, thay vì dừng toàn bộ cập nhật chỉ vì một trường không đổi.

## 17. Chi phí xây dựng cây và cập nhật từng phần tử

Nếu xây cây bằng cách chèn tuần tự \(n\) phần tử vào cây cân bằng, mỗi lần chèn có thể cần \(O(\log n)\) thời gian để tìm vị trí và cập nhật metadata. Tổng cận trên:

\[
T_{\mathrm{build}}(n)=O(n\log n).
\]

Nếu dữ liệu đã được sắp xếp và có thể xây trực tiếp cây cân bằng từ mảng bằng cách chọn phần tử giữa làm gốc đệ quy, mỗi nút chỉ được tạo và tính metadata một lần. Khi đó:

\[
T_{\mathrm{build}}(n)=O(n).
\]

Hai cách có cùng số nút cuối cùng nhưng số lần cập nhật metadata khác nhau. Cách xây trực tiếp cần biết trước thứ tự và có thể truy cập dữ liệu theo chỉ số; nó không áp dụng tự động cho luồng dữ liệu đến từng phần tử.

## 18. Phân tích tổng chi phí của một chuỗi thao tác

Giả sử thực hiện \(m\) thao tác chèn/xóa trên cây, và sau thao tác thứ \(j\), cây có \(n_j\) nút. Nếu mỗi thao tác cập nhật metadata trong \(O(\log n_j)\), tổng thời gian metadata là:

\[
T_{\mathrm{metadata}}
=O\left(\sum_{j=1}^{m}\log(n_j+1)\right).
\]

Nếu kích thước cây luôn không vượt \(N\), ta có:

\[
T_{\mathrm{metadata}}=O(m\log(N+1)).
\]

Đây là tổng cận xấu nhất theo kích thước lớn nhất. Nếu kích thước cây thay đổi mạnh, biểu thức tổng theo từng \(n_j\) mô tả chính xác hơn.

Với một chuỗi thao tác, có thể tách:

- Chi phí tìm vị trí.
- Chi phí sửa liên kết.
- Chi phí cân bằng: quay, tái tô hoặc cập nhật balance factor.
- Chi phí cập nhật metadata.
- Chi phí giải phóng nút hoặc cấp phát nút mới.

Không cộng cùng một phép tính hai lần nếu nó đã nằm trong hàm tính lại metadata hoặc thao tác quay. Nhưng cũng không được bỏ sót công việc lan truyền lên tổ tiên.

## 19. Khi nào cập nhật metadata có thể trở thành nút thắt?

Metadata có thể làm chi phí lớn trong các trường hợp:

- Một trường phụ lưu danh sách hoặc tập lớn và phải sao chép khi cây thay đổi.
- Mỗi lần tính lại phải truy vấn một cấu trúc dữ liệu phụ có chi phí \(O(\log n)\).
- Một nút lưu nhiều thống kê với số trường tăng theo kích thước đầu vào.
- Phép quay kích hoạt một phép tái tính toàn bộ cây con thay vì chỉ các nút bị ảnh hưởng.
- Nhiều luồng cập nhật cùng nút cha, tạo tranh chấp khóa hoặc cần đồng bộ.

Nếu chi phí kết hợp metadata tại một nút là \(c(n)\), cận đường đi trở thành:

\[
O(h\cdot c(n)).
\]

Với \(h=O(\log n)\), nếu \(c(n)=O(\log n)\), tổng có thể là \(O(\log^2 n)\). Nếu \(c(n)=O(size(v))\), cận có thể lên đến tuyến tính.

Vì vậy, khi thiết kế cây tăng cường, hãy đánh giá công thức metadata trước khi chọn cấu trúc cân bằng. Một truy vấn nhanh không hữu ích nếu chi phí duy trì metadata làm thao tác cập nhật quá đắt.

## 20. Quy trình phân tích số lần cập nhật thông tin phụ

Khi gặp một cây cân bằng có metadata, hãy thực hiện:

1. **Liệt kê trường phụ.** Nêu từng giá trị lưu tại nút và mục đích truy vấn.
2. **Viết công thức tính lại.** Xác định metadata phụ thuộc vào khóa và hai cây con như thế nào.
3. **Tính chi phí một lần tính lại.** Có thật sự \(O(1)\) hay phải duyệt dữ liệu?
4. **Xác định chiều cao.** Dùng bảo đảm cân bằng của AVL, đỏ-đen hoặc cấu trúc đang xét.
5. **Đếm đường đi cập nhật.** Chèn/xóa làm thay đổi các tổ tiên nào?
6. **Đếm phép quay.** Bao nhiêu nút trực tiếp bị thay đổi trong mỗi phép quay?
7. **Cập nhật theo thứ tự đúng.** Tính nút thấp hơn trước rồi đến gốc mới.
8. **Đếm trường được ghi.** Phân biệt số nút, số trường và số byte.
9. **Tách chi phí cân bằng và metadata.** Quay, tái tô và tính lại metadata là các loại công việc khác nhau.
10. **Phân tích chuỗi thao tác.** Cộng chi phí theo kích thước cây ở từng thời điểm.
11. **Kiểm tra bất biến.** Chứng minh metadata đúng trước và sau chèn, xóa, quay.
12. **Xem xét bộ nhớ.** Mỗi trường phụ làm tăng dung lượng nút và ảnh hưởng cache.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ đếm số phép quay | Bỏ qua cập nhật metadata trên đường đi | Đếm cả tổ tiên và nút quay |
| Thấy cây cân bằng nên kết luận mọi cập nhật là \(O(\log n)\) | Một lần tính lại metadata có thể tốn hơn \(O(1)\) | Phân tích chi phí tính lại |
| Nghĩ phép quay phải tính lại cả cây con | Chỉ một số nút trực tiếp đổi quan hệ cha-con | Tính lại các nút bị ảnh hưởng theo thứ tự dưới lên |
| Cập nhật gốc mới trước nút thấp hơn | Metadata của con có thể còn cũ | Tính nút thấp trước |
| Cho rằng chèn AVL chỉ có \(O(1)\) lần cập nhật metadata | Tổ tiên trên đường đi vẫn cần cập nhật size/sum | Tách số phép quay khỏi số lần cập nhật đường đi |
| Bỏ qua chi phí tái tô cây đỏ-đen | Tái tô có thể lan truyền qua \(O(\log n)\) mức | Đếm bước sửa màu riêng |
| Coi số trường phụ luôn là hằng số | Metadata có thể tăng theo tham số khác | Giữ số trường \(k\) trong biểu thức |
| Dừng lan truyền vì một trường không đổi | Trường khác vẫn có thể thay đổi | Theo dõi điểm dừng riêng cho từng metadata |
| Dùng metadata không có công thức gộp rẻ | Có thể phải quét hoặc sao chép cây con lớn | Chọn summary có chi phí kết hợp phù hợp |

## 22. Bài tập tự kiểm tra

### Bài 1

Một cây AVL có \(n\) nút và lưu kích thước cây con tại mỗi nút. Một phép chèn làm thay đổi kích thước của các tổ tiên trên đường đi. Có tối đa bao nhiêu nút cần cập nhật theo bậc tiệm cận?

**Đáp án:** \(O(\log n)\), vì chiều cao AVL là \(O(\log n)\) và chỉ các tổ tiên trên đường đi bị ảnh hưởng.

### Bài 2

Với công thức \(size(v)=1+size(left)+size(right)\), chi phí tính lại kích thước tại một nút là bao nhiêu?

**Đáp án:** \(O(1)\), vì chỉ cần hai phép đọc kích thước con, một phép cộng và một phép ghi.

### Bài 3

Sau phép quay trái, vì sao phải cập nhật nút \(x\) trước nút \(y\)?

**Đáp án:** Vì \(y\) trở thành gốc mới và cây con trái của \(y\) là nút \(x\). Metadata của \(y\) phụ thuộc metadata mới của \(x\), nên phải tính \(x\) trước.

### Bài 4

Một cây cân bằng có chiều cao \(O(\log n)\), mỗi nút lưu \(k\) trường metadata, mỗi trường tính trong \(O(1)\). Cận cập nhật metadata trên một đường đi là gì?

**Đáp án:** \(O(k\log n)\). Nếu \(k\) là hằng số, cận rút gọn thành \(O(\log n)\).

### Bài 5

Vì sao số phép quay hằng số trong thao tác chèn cây đỏ-đen không có nghĩa tổng công việc cập nhật là \(O(1)\)?

**Đáp án:** Vì thuật toán vẫn có thể đi qua và tái tô hoặc cập nhật metadata trên \(O(\log n)\) tổ tiên. Số phép quay chỉ là một thành phần của tổng chi phí.

### Bài 6

Nếu việc tính lại metadata tại một nút phải trộn hai danh sách đã sắp xếp có tổng cộng \(s\) phần tử, cận thời gian cập nhật tại nút đó có thể là bao nhiêu?

**Đáp án:** \(O(s)\). Khi đó không thể nhân đơn giản số nút trên đường đi với \(O(1)\); phải cộng chi phí theo kích thước cây con.

### Bài 7

Một chuỗi có \(m\) thao tác cập nhật trên cây, kích thước luôn không vượt \(N\). Nếu mỗi thao tác cần \(O(\log N)\) lần tính lại metadata, tổng chi phí là gì?

**Đáp án:** \(O(m\log(N+1))\).

## 23. Kết luận

Cây cân bằng giữ chiều cao \(O(\log n)\), nhưng chi phí cập nhật thông tin phụ còn phụ thuộc số trường metadata và chi phí tính lại từng trường. Khi chèn hoặc xóa, các tổ tiên trên đường đi có thể cần được cập nhật; khi quay, chỉ một số nút trực tiếp bị ảnh hưởng cần tính lại theo thứ tự từ dưới lên.

Nếu mỗi nút lưu một số hằng trường metadata và mỗi trường được tính từ khóa cùng thông tin của hai cây con trong \(O(1)\), tổng số lần cập nhật trên một thao tác vẫn là \(O(\log n)\), kể cả khi việc cân bằng cần nhiều bước trên đường đi. Số phép quay không đại diện cho toàn bộ số lần cập nhật. Hãy phân tích riêng đường đi, phép quay, tái tô, số trường được ghi và chi phí kết hợp metadata; đó là cách đánh giá đúng chi phí của cây cân bằng được tăng cường.
