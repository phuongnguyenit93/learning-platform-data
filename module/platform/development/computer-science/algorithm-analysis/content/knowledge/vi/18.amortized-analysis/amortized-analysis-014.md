# Khấu hao cho cây splay và cấu trúc cập nhật lười ở mức định hướng

Cây splay và các cấu trúc cập nhật lười đều khai thác ý tưởng trì hoãn hoặc phân bổ công việc qua một chuỗi thao tác. Cây splay tự điều chỉnh hình dạng sau mỗi lần truy cập: nút vừa được truy cập được đưa lên gốc bằng các phép quay. Một lần truy cập riêng lẻ có thể đi qua cây rất sâu, nhưng các phép quay làm thay đổi cấu trúc để những truy cập sau có thể rẻ hơn. Phương pháp thế năng chứng minh rằng chi phí khấu hao của một lần splay là \(O(\log n)\), dù chi phí thực tế riêng lẻ có thể là \(O(n)\).

Cấu trúc cập nhật lười (lazy update) giữ lại một phần công việc dưới dạng nhãn, cờ hoặc phép biến đổi đang chờ. Thay vì cập nhật ngay mọi phần tử chịu ảnh hưởng, cấu trúc ghi nhận thay đổi ở một nút hoặc một vùng và chỉ truyền thay đổi xuống khi cần. Cách làm này có thể giảm công việc lặp lại, nhưng bản thân từ “lười” không bảo đảm một cận khấu hao cụ thể. Cần xác định trạng thái đang giữ công việc nào, khi nào công việc được thực hiện và liệu một đơn vị công việc có thể bị thực hiện lặp lại hay không.

Bài học này thuộc chương **Phân tích khấu hao** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào hàm thế năng của cây splay, các phép quay zig, zig-zig và zig-zag, định lý truy cập ở mức định hướng, cùng cách suy nghĩ về công việc trì hoãn trong các cấu trúc cập nhật lười.

## 1. Vì sao cần phân tích khấu hao?

Phân tích trường hợp xấu nhất của một thao tác có thể quá bi quan khi cấu trúc dữ liệu thay đổi theo thao tác. Một lần truy cập có thể đắt, nhưng nó cũng có thể làm trạng thái thuận lợi hơn cho các lần truy cập tiếp theo.

Phân tích khấu hao xem xét tổng chi phí của một chuỗi:

\[
\sigma_1,\sigma_2,\ldots,\sigma_m.
\]

Gọi \(c_i\) là chi phí thực tế của thao tác thứ \(i\). Ta tìm một đại lượng trạng thái, thường là thế năng \(\Phi(D)\), để định nghĩa:

\[
\widehat{c_i}
=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Khi cộng cả chuỗi:

\[
\sum_{i=1}^{m}c_i
=\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-\Phi(D_m).
\]

Nếu thế năng có cận dưới \(L\), ta được:

\[
\sum_{i=1}^{m}c_i
\leq
\sum_{i=1}^{m}\widehat{c_i}
+\Phi(D_0)-L.
\]

Vì vậy, một thao tác thực tế đắt vẫn có thể có chi phí khấu hao nhỏ nếu nó làm giảm đủ nhiều thế năng đã tích lũy trước đó. Cây splay là một ví dụ quan trọng của cách phân tích này.

## 2. Cây tìm kiếm nhị phân và vấn đề cây lệch

Cây tìm kiếm nhị phân (BST) lưu các khóa theo quy tắc:

- Mọi khóa trong cây con trái nhỏ hơn khóa tại nút.
- Mọi khóa trong cây con phải lớn hơn khóa tại nút.

Với cây có chiều cao \(h\), một thao tác tìm kiếm, chèn hoặc xóa cơ bản thường cần \(O(h)\) thời gian.

Nếu cây cân bằng:

\[
h=O(\log n).
\]

Nhưng nếu các khóa được chèn theo thứ tự tăng dần mà không cân bằng, cây có thể thành một đường:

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
~~~

Khi đó:

\[
h=\Theta(n),
\]

và một lần tìm kiếm có thể tốn \(\Theta(n)\).

Cây AVL và cây đỏ-đen duy trì điều kiện cân bằng bằng các quy tắc cập nhật. Cây splay chọn cách khác: không giữ cây cân bằng sau mọi thao tác, mà đưa nút vừa truy cập lên gốc bằng các phép quay. Bảo đảm của cây splay được phát biểu theo chi phí khấu hao của chuỗi thao tác.

## 3. Cây splay là gì?

Cây splay là một BST tự điều chỉnh. Sau khi truy cập một nút \(x\), thuật toán thực hiện một chuỗi phép quay để đưa \(x\) lên gốc. Quá trình này gọi là **splaying**.

Các thao tác tìm kiếm, chèn và xóa thường được xây dựng quanh thao tác splay:

- Tìm kiếm: tìm khóa hoặc nút cuối cùng trên đường tìm, rồi splay nút đó lên gốc.
- Chèn: chèn theo quy tắc BST rồi splay nút mới lên gốc.
- Xóa: splay nút cần xóa lên gốc, loại bỏ gốc và ghép hai cây con theo một quy tắc phù hợp.

Sau một thao tác, cây vẫn thỏa tính chất BST. Cấu trúc có thể rất lệch ở một thời điểm, nhưng các lần truy cập làm thay đổi hình dạng cây.

Điểm cần phân biệt:

- Một lần splay có thể cần \(O(n)\) phép quay trong trường hợp xấu nhất.
- Cây splay không bảo đảm mọi thao tác riêng lẻ có thời gian \(O(\log n)\).
- Với cách phân tích chuẩn, các thao tác có chi phí khấu hao \(O(\log n)\) mỗi thao tác.

## 4. Ba kiểu bước splay

Giả sử \(x\) là nút cần đưa lên gốc, \(p\) là cha của \(x\), và \(g\) là ông của \(x\). Các phép quay được chia thành ba trường hợp.

### 4.1. Zig

Trường hợp zig xảy ra khi \(p\) là gốc. Chỉ cần một phép quay quanh \(p\):

- Nếu \(x\) là con trái, quay phải tại \(p\).
- Nếu \(x\) là con phải, quay trái tại \(p\).

~~~text
    p                 x
   / \               / \
  x   C     ->      A   p
 / \                   / \
A   B                 B   C
~~~

Sau phép quay, \(x\) trở thành gốc.

### 4.2. Zig-zig

Trường hợp zig-zig xảy ra khi \(x\) và \(p\) nằm cùng phía so với \(g\):

- Cả hai đều là con trái, hoặc
- Cả hai đều là con phải.

Ví dụ cả hai là con trái: quay tại \(g\), sau đó quay tại \(p\). Nút \(x\) đi lên hai mức.

~~~text
        g                 x
       / \               / \
      p   D     ->      A   p
     / \                   / \
    x   C                 B   g
   / \                       / \
  A   B                     C   D
~~~

Trường hợp đối xứng dùng hai phép quay trái.

### 4.3. Zig-zag

Trường hợp zig-zag xảy ra khi \(x\) và \(p\) nằm ở hai phía khác nhau:

- \(x\) là con phải của \(p\), còn \(p\) là con trái của \(g\), hoặc
- \(x\) là con trái của \(p\), còn \(p\) là con phải của \(g\).

Thực hiện một phép quay tại \(p\), rồi một phép quay tại \(g\). Nút \(x\) đi lên hai mức.

~~~text
      g                 x
     / \               / \
    p   D     ->      p   g
   / \               / \ / \
  A   x             A  B C  D
     / \
    B   C
~~~

Các hình chỉ mô tả cấu trúc cục bộ; những cây con \(A,B,C,D\) giữ nguyên thứ tự BST.

## 5. Vì sao zig-zig và zig-zag quan trọng?

Nếu chỉ quay một lần tại cha của \(x\) lặp đi lặp lại, nút có thể đi lên nhưng cấu trúc các cây con không được tổ chức theo cách thuận lợi nhất cho phân tích thế năng.

Splay xử lý hai mức cùng lúc:

- Zig-zig quay từ trên xuống theo hai bước, giúp đưa một nhánh dài lên gốc và tái cấu trúc cả cha lẫn ông.
- Zig-zag quay nút \(x\) qua hai quan hệ cha-con khác hướng, đưa \(x\) lên hai mức.

Việc đưa nút lên gốc không chỉ rút ngắn đường đi của nút đó. Các phép quay còn thay đổi kích thước cây con của những nút liên quan. Hàm thế năng dựa trên kích thước cây con sẽ ghi nhận sự thay đổi này.

## 6. Hàm thế năng của cây splay

Giả sử cây hiện có \(n\) nút. Với mỗi nút \(v\), ký hiệu:

\[
size(v)=\text{số nút trong cây con có gốc }v,
\]

bao gồm chính \(v\).

Định nghĩa hạng của nút:

\[
r(v)=\log_2 size(v).
\]

Thế năng của toàn cây:

\[
\boxed{
\Phi(T)=\sum_{v\in T}r(v)
=\sum_{v\in T}\log_2 size(v).
}
\]

Vì \(size(v)\geq1\), ta có:

\[
r(v)\geq0
\quad\Longrightarrow\quad
\Phi(T)\geq0.
\]

Do đó thế năng có cận dưới bằng 0.

Hàm này phản ánh mức độ tập trung nút trong các cây con. Khi một nút trở thành gốc của cây con lớn hơn, hạng của nó tăng. Các phép quay có thể làm hạng một số nút tăng hoặc giảm; tổng thay đổi thế năng sẽ bù trừ cho chi phí quay.

## 7. Cận trên của thế năng ban đầu

Với cây có \(n\) nút:

\[
1\leq size(v)\leq n.
\]

Do đó:

\[
0\leq r(v)\leq\log_2 n.
\]

Cộng trên \(n\) nút:

\[
0\leq\Phi(T)\leq n\log_2 n.
\]

Đây là cận tổng quát, không cần cây ban đầu cân bằng.

Nếu chuỗi thao tác bắt đầu từ cây rỗng, thế năng ban đầu bằng 0. Nếu cây đã có \(n\) nút, thế năng ban đầu có thể dương và phải được giữ trong tổng dạng triệt tiêu:

\[
\sum c_i
=\sum\widehat{c_i}+\Phi(T_0)-\Phi(T_m).
\]

Do \(\Phi(T_m)\geq0\):

\[
\sum c_i
\leq\sum\widehat{c_i}+\Phi(T_0).
\]

Với cận thô \(\Phi(T_0)\leq n\log n\), ta có thể cộng thêm \(O(n\log n)\) vào cận chuỗi nếu trạng thái đầu đã được cung cấp.

## 8. Chi phí khấu hao của một phép splay

Gọi:

- \(t\) là số phép quay thực hiện khi splay nút \(x\).
- \(r(v)\) và \(r'(v)\) lần lượt là hạng trước và sau phép splay.
- \(r(root)\) là hạng của gốc trước khi splay.

Trong mô hình đếm mỗi phép quay một đơn vị, chi phí thực tế của một lần splay là số phép quay, cộng tối đa một hằng số cho bước cuối.

**Bổ đề truy cập (access lemma)** của cây splay cho biết chi phí khấu hao của việc splay \(x\) lên gốc được chặn bởi:

\[
\boxed{
\widehat{c}_{splay}(x)
\leq 3\bigl(r(root)-r(x)\bigr)+1.
}
\]

Các hạng ở vế phải được tính trên cây trước khi splay. Vì \(size(root)=n\), nên \(r(root)=\log_2 n\), còn \(r(x)\geq0\). Suy ra:

\[
\widehat{c}_{splay}(x)=O(\log n).
\]

Bổ đề này là kết quả trung tâm của phân tích cây splay. Nó không nói rằng số phép quay thực tế luôn \(O(\log n)\); nó nói chi phí thực tế cộng độ thay đổi thế năng bị chặn bởi một đại lượng logarit.

## 9. Trực giác chứng minh bổ đề truy cập

Phần chứng minh đầy đủ dùng các bất đẳng thức logarit cho từng trường hợp quay. Có thể hiểu cấu trúc lập luận như sau:

1. Mỗi bước splay có chi phí thực tế hằng số hoặc hai phép quay.
2. Phép quay thay đổi kích thước cây con của các nút liên quan.
3. Hạng là logarit của kích thước cây con, nên thay đổi hạng chuyển thành logarit của tỷ lệ kích thước.
4. Trong bước zig-zig và zig-zag, hai mức được xử lý cùng nhau; tổng thay đổi hạng của các nút liên quan đủ lớn để bù phần lớn chi phí quay.
5. Khi cộng các bước, hạng trung gian triệt tiêu theo chuỗi biến đổi; phần còn lại được chặn bằng chênh lệch giữa hạng gốc và hạng nút được splay.

Một bất đẳng thức thường dùng là:

\[
\log a+\log b
=\log(ab)
\]

và tính chất:

\[
\log a+\log b
\leq 2\log\left(\frac{a+b}{2}\right)
\]

cho \(a,b>0\), theo tính lõm của logarit. Những bất đẳng thức này cho phép so sánh tổng hạng trước và sau các phép quay.

Điểm mấu chốt không phải là mỗi phép quay đều làm thế năng giảm. Một số hạng có thể tăng. Bổ đề chặn tổng chi phí khấu hao của cả chuỗi quay, không đòi hỏi từng phép quay riêng lẻ làm thế năng giảm.

## 10. Hệ quả cho chuỗi truy cập

Giả sử có \(m\) lần truy cập trên cây splay chứa tối đa \(n\) nút. Mỗi lần truy cập được thực hiện bằng tìm nút rồi splay nút tìm được, hoặc splay nút cuối cùng trên đường tìm nếu khóa vắng mặt.

Từ bổ đề truy cập, mỗi lần có chi phí khấu hao \(O(\log n)\). Do đó:

\[
\sum_{i=1}^{m}\widehat{c_i}=O(m\log n).
\]

Với thế năng cuối không âm:

\[
\sum_{i=1}^{m}c_i
\leq O(m\log n)+\Phi(T_0).
\]

Nếu cây ban đầu có \(n\) nút tùy ý, dùng cận \(\Phi(T_0)=O(n\log n)\):

\[
\boxed{
T_{\mathrm{sequence}}=O((m+n)\log n).
}
\]

Nếu cây ban đầu có thế năng \(O(m\log n)\) hoặc được tạo trong một giai đoạn đã tính vào chuỗi, có thể trình bày cận phù hợp với trạng thái bắt đầu đó. Luôn phải nêu rõ giả thiết về cây ban đầu.

## 11. Trường hợp xấu nhất của một lần truy cập

Một cây splay vẫn có thể có chiều cao \(n-1\). Nếu truy cập nút ở cuối đường dài, thuật toán phải đi qua \(\Theta(n)\) nút trước khi splay.

Vì vậy:

\[
T_{\mathrm{worst\ one\ access}}(n)=O(n).
\]

Sau đó, các phép quay có thể làm cấu trúc thuận lợi hơn cho các thao tác tiếp theo. Bảo đảm khấu hao chỉ xuất hiện khi xét chuỗi thao tác:

\[
T_{\mathrm{amortized\ per\ access}}(n)=O(\log n).
\]

Không được thay cận xấu nhất riêng lẻ bằng cận khấu hao trong một hệ thống có yêu cầu giới hạn độ trễ cho từng truy vấn. Nếu mỗi truy vấn phải có thời gian chặn cứng, cây AVL, cây đỏ-đen hoặc một cấu trúc có bảo đảm chiều cao có thể phù hợp hơn.

## 12. Ví dụ một chuỗi truy cập có tính lặp lại

Giả sử cây chứa các khóa \(1,\ldots,7\) và ban đầu bị lệch. Một truy cập đến khóa ở sâu có thể tốn nhiều bước, nhưng sau khi splay, khóa đó trở thành gốc.

Nếu chương trình tiếp tục truy cập cùng khóa:

- Lần đầu có thể tốn nhiều bước.
- Các lần sau tìm thấy ngay tại gốc, với chi phí nhỏ.

Nếu chương trình thường xuyên truy cập một nhóm khóa, các nút đó có xu hướng được đưa lên gần gốc sau những lần sử dụng. Đây là trực giác về tính thích nghi của cây splay.

Tuy nhiên, không nên kết luận một chuỗi bất kỳ luôn có truy cập hằng số. Bảo đảm tổng quát chuẩn vẫn là \(O(\log n)\) khấu hao mỗi lần. Những định lý mạnh hơn về tần suất truy cập hoặc tính locality cần giả thiết và chứng minh riêng.

## 13. Cây splay và các thao tác chèn, xóa

Tìm kiếm là thao tác dễ hình dung nhất, nhưng chèn và xóa cũng có thể được phân tích bằng cách quy về splay cộng một số thao tác cấu trúc.

### 13.1. Chèn

Một cách chèn:

1. Tìm vị trí theo quy tắc BST.
2. Nếu khóa đã có, splay nút đó.
3. Nếu khóa chưa có, tạo nút tại vị trí lá thích hợp.
4. Splay nút mới lên gốc.

Chi phí tìm đường và splay được phân tích bằng bổ đề truy cập; thao tác tạo nút tốn \(O(1)\) trong mô hình RAM.

### 13.2. Xóa

Một cách xóa nút có khóa \(x\):

1. Tìm \(x\) và splay nó lên gốc.
2. Tách hai cây con trái và phải của gốc.
3. Nếu một cây con rỗng, cây còn lại trở thành cây mới.
4. Nếu cả hai không rỗng, đưa nút lớn nhất của cây trái lên gốc của cây trái rồi nối cây phải vào con phải của nó.

Các thao tác tách và ghép cần giữ tính chất BST. Cách cài đặt chuẩn có thể đạt \(O(\log n)\) khấu hao cho cập nhật, nhưng phải tính cả bước tìm, splay và ghép cây.

Không nên chỉ tính số phép quay mà bỏ qua việc tìm vị trí, cấp phát nút hoặc nối cây con.

## 14. Vì sao cây splay không lưu chiều cao cân bằng?

Cây splay không cần duy trì một điều kiện cân bằng cục bộ như AVL hoặc đỏ-đen. Nó không lưu chiều cao hoặc màu để sửa cây theo một bất biến cân bằng cố định.

Thay vào đó:

- Tính chất BST bảo đảm tìm kiếm đúng.
- Các phép splay điều chỉnh đường truy cập.
- Hàm thế năng trên kích thước cây con dùng để phân tích tổng chi phí.

Điều này làm cây splay đơn giản về thông tin phụ nhưng khiến thời gian của từng thao tác biến động lớn hơn. Phân tích khấu hao là phần không thể tách rời khi đánh giá cấu trúc này.

## 15. Cập nhật lười là gì?

Cập nhật lười là kỹ thuật ghi nhận một thay đổi ở dạng trì hoãn, thay vì lập tức áp dụng nó lên mọi phần tử chịu ảnh hưởng.

Một cấu trúc có thể lưu:

- Một cờ cho biết nút hoặc vùng đang có thay đổi chưa truyền xuống.
- Một giá trị cộng thêm cần áp dụng cho các phần tử con.
- Một phép gán hoặc phép biến đổi cần được kết hợp với các cập nhật trước.
- Một dấu hiệu xóa lười, cho biết phần tử không còn hợp lệ nhưng chưa được dọn vật lý.

Khi một thao tác sau cần nhìn thấy dữ liệu ở mức chi tiết hơn, cấu trúc sẽ đẩy hoặc thực hiện các thay đổi đang chờ. Thao tác cập nhật ban đầu có thể rẻ hơn vì nó chỉ ghi nhận thông tin ở một số vị trí đại diện.

Kỹ thuật này thường được gọi là lazy propagation trong cây đoạn, lazy deletion trong hàng đợi hoặc heap, và deferred maintenance trong một số cấu trúc khác.

## 16. Cập nhật lười trong cây đoạn

Cây đoạn (segment tree) lưu thông tin tổng hợp của các đoạn con. Với mảng \(A[0..n-1]\), mỗi nút biểu diễn một đoạn \([l,r]\) và lưu một giá trị tổng:

\[
sum(v)=\sum_{i=l}^{r}A[i].
\]

Giả sử cần hỗ trợ:

- Cộng \(d\) vào mọi phần tử trong đoạn truy vấn \([L,R]\).
- Trả về tổng các phần tử trong đoạn \([L,R]\).

Nếu cập nhật từng phần tử trực tiếp, một lần cập nhật có thể tốn \(O(n)\). Lazy propagation cho phép ghi nhận thay đổi ở một nút biểu diễn đoạn được phủ hoàn toàn.

## 17. Trạng thái và bất biến của lazy segment tree

Mỗi nút lưu:

- \(sum(v)\): tổng hiện tại của đoạn mà nút biểu diễn, bao gồm các cập nhật đã được ghi nhận tại nút.
- \(lazy(v)\): lượng cộng đang chờ được truyền xuống các con.

Với nút biểu diễn đoạn có độ dài \(len\), nếu cộng \(d\) cho toàn đoạn:

\[
sum(v)\leftarrow sum(v)+d\cdot len,
\]

\[
lazy(v)\leftarrow lazy(v)+d.
\]

Bất biến quan trọng:

> Giá trị tổng tại nút luôn phản ánh mọi cập nhật đã áp dụng lên toàn đoạn của nút. Nhãn lazy ghi lại phần cập nhật đã tính vào nút nhưng chưa truyền xuống các nút con.

Do đó, khi một truy vấn phủ hoàn toàn đoạn của nút, có thể trả về \(sum(v)\) mà không cần đi xuống. Khi một cập nhật phủ hoàn toàn, có thể cập nhật \(sum(v)\) và nhãn lazy rồi dừng ở nút đó.

## 18. Hàm push và pull

### 18.1. Push

Khi cần đi xuống các con của nút \(v\), ta phải truyền nhãn lazy đang chờ:

~~~text
PUSH(v):
    if lazy(v) != 0:
        d = lazy(v)
        sum(left(v))  += d * length(left(v))
        sum(right(v)) += d * length(right(v))

        lazy(left(v))  += d
        lazy(right(v)) += d
        lazy(v) = 0
~~~

Sau push, hai con đã nhận phần cập nhật trước đó; nút cha không còn nhãn cần truyền.

### 18.2. Pull

Sau khi xử lý các con, cập nhật lại giá trị tổng của nút cha:

~~~text
PULL(v):
    sum(v) = sum(left(v)) + sum(right(v))
~~~

Push bảo đảm dữ liệu con nhất quán trước khi đi sâu. Pull bảo đảm nút cha phản ánh kết quả mới sau khi các con được cập nhật.

Nếu phép cập nhật là gán giá trị, nhân, hoặc một phép biến đổi khác, quy tắc kết hợp nhãn lazy phải được thiết kế theo đúng thứ tự hàm. Không phải mọi phép cập nhật đều có thể cộng nhãn một cách giao hoán.

## 19. Mã giả cập nhật đoạn với lazy propagation

~~~text
UPDATE(v, l, r, L, R, d):
    if [l, r] is disjoint from [L, R]:
        return

    if [l, r] is fully covered by [L, R]:
        sum(v) += d * (r - l + 1)
        lazy(v) += d
        return

    PUSH(v)
    mid = floor((l + r) / 2)
    UPDATE(left(v), l, mid, L, R, d)
    UPDATE(right(v), mid + 1, r, L, R, d)
    PULL(v)
~~~

Truy vấn tổng có cấu trúc tương tự:

~~~text
QUERY(v, l, r, L, R):
    if [l, r] is disjoint from [L, R]:
        return 0

    if [l, r] is fully covered by [L, R]:
        return sum(v)

    PUSH(v)
    mid = floor((l + r) / 2)
    a = QUERY(left(v), l, mid, L, R)
    b = QUERY(right(v), mid + 1, r, L, R)
    return a + b
~~~

Với cây đoạn nhị phân cân bằng, một đoạn liên tiếp có thể được phân rã thành \(O(\log n)\) đoạn nút chuẩn. Đường đi đến các biên cũng có chiều cao \(O(\log n)\). Vì vậy cập nhật và truy vấn đoạn thường có thời gian \(O(\log n)\) trong mô hình RAM.

Đây là cận xấu nhất theo cấu trúc cây của mỗi thao tác, không nhất thiết cần viện dẫn phân tích khấu hao để chứng minh. Lazy propagation giúp tránh cập nhật từng phần tử; nó không tự động biến mọi thao tác thành hằng số khấu hao.

## 20. Cập nhật lười và thế năng

Có thể dùng tư duy thế năng để phân tích một cấu trúc có công việc trì hoãn, nhưng cần định nghĩa chính xác đại lượng được tích lũy.

Một lựa chọn khái niệm là:

\[
\Phi(D)=\text{ước lượng công việc còn đang chờ trong trạng thái }D.
\]

Khi một thao tác ghi nhận thay đổi nhưng chưa thực hiện toàn bộ công việc, thế năng có thể tăng. Khi thao tác sau truyền hoặc thực hiện các thay đổi đó, thế năng giảm.

Nếu chi phí thực tế của thao tác thứ \(i\) là \(c_i\), chi phí khấu hao vẫn là:

\[
\widehat{c_i}=c_i+\Phi(D_i)-\Phi(D_{i-1}).
\]

Muốn dùng công thức này để chứng minh một cận, phải chứng minh:

1. Hàm thế năng phụ thuộc trạng thái hiện tại, không phụ thuộc tương lai.
2. Hàm có cận dưới trên mọi trạng thái hợp lệ.
3. Số lượng công việc được thêm vào thế năng được tính đúng.
4. Khi công việc được thực hiện, thế năng giảm tương ứng.
5. Một đơn vị công việc không bị tính là đã trả nhiều lần nếu nó vẫn còn tồn tại.

Nếu không xác định được các điều kiện này, cách nói “công việc được trì hoãn nên đã được tính khấu hao” chỉ là trực giác, chưa phải chứng minh.

## 21. Ví dụ hạch toán công việc trì hoãn: xóa lười

Giả sử một cấu trúc lưu các mục trong một tập hợp hoặc heap và hỗ trợ đánh dấu một mục là đã xóa. Thay vì tìm và loại mục đó khỏi mọi vị trí ngay lập tức, ta đánh dấu nó là không còn hợp lệ.

Khi một thao tác lấy phần tử đầu tiên cần kết quả hợp lệ, cấu trúc loại bỏ liên tiếp các mục đã đánh dấu nằm ở đầu.

Nếu mỗi mục:

- Được tạo tối đa một lần.
- Được đánh dấu xóa tối đa một lần.
- Được loại vật lý tối đa một lần.

thì tổng số lần dọn vật lý trên toàn chuỗi không vượt số mục từng được tạo. Một lần truy vấn dọn dẹp có thể phải bỏ qua nhiều mục và tốn tuyến tính, nhưng tổng công việc dọn dẹp được chặn tuyến tính theo số mục đã tạo.

Có thể định nghĩa thế năng:

\[
\Phi(D)=\text{số mục đã đánh dấu xóa nhưng chưa loại vật lý}.
\]

Một thao tác đánh dấu xóa làm thế năng tăng 1 và có chi phí thực tế \(O(1)\). Một lần dọn một mục làm thế năng giảm 1 và tốn \(O(1)\). Vì mỗi mục chỉ bị dọn một lần, tổng số lần dọn bị chặn bởi số lần đánh dấu cộng số mục đã đánh dấu từ ban đầu.

Nếu hệ thống cho phép bỏ đánh dấu, tạo bản sao hoặc đánh dấu lại cùng mục nhiều lần, điều kiện “mỗi mục chỉ bị dọn một lần” không còn tự động đúng. Khi đó phải điều chỉnh mô hình trạng thái và chứng minh lại.

Ví dụ này minh họa cách hạch toán việc dọn dẹp trì hoãn. Nó không có nghĩa mọi cấu trúc lazy deletion đều có cùng cận; quy tắc vòng đời của mục dữ liệu là một phần của chứng minh.

## 22. Cập nhật lười không đồng nghĩa với chi phí khấu hao

Ba ý tưởng cần phân biệt:

- **Lazy update:** trì hoãn một số thay đổi để tránh xử lý ngay mọi phần tử.
- **Phân tích khấu hao:** chứng minh tổng chi phí của một chuỗi thao tác bằng cách phân bổ chi phí giữa các thao tác.
- **Thế năng:** một kỹ thuật để xây dựng cận khấu hao thông qua thay đổi của hàm trạng thái.

Một cấu trúc lazy có thể có cận xấu nhất \(O(\log n)\) cho mỗi thao tác, như cây đoạn chuẩn. Khi đó phân tích độ sâu cây và số nút được thăm đã đủ.

Một cấu trúc khác có thể cho phép một thao tác dọn dẹp tốn \(O(n)\), nhưng mỗi mục chỉ được dọn một lần. Khi đó phân tích khấu hao giúp chứng minh tổng chi phí tuyến tính.

Không nên gắn nhãn “amortized” cho một cấu trúc chỉ vì nó có nhãn lazy. Cần chỉ ra chuỗi thao tác, đại lượng trạng thái, cận dưới và số lần mỗi đơn vị công việc có thể được thực hiện.

## 23. Cập nhật lười với nhiều loại phép biến đổi

Trong cây đoạn, nhãn lazy có thể biểu diễn nhiều loại phép cập nhật:

- Cộng một hằng số vào đoạn.
- Gán mọi phần tử trong đoạn bằng một giá trị.
- Nhân mọi phần tử với một hệ số.
- Kết hợp nhiều phép biến đổi theo thứ tự.

Ví dụ, nếu một nút đang có phép cộng \(a\), rồi nhận thêm phép cộng \(b\), nhãn mới là \(a+b\). Nhưng nếu nhãn là phép gán giá trị \(x\), rồi nhận phép cộng \(b\), phép biến đổi tổng hợp là gán \(x+b\). Nếu thứ tự ngược lại, cộng trước rồi gán \(x\), kết quả cuối là gán \(x\).

Vì vậy, lazy tag nên được hiểu là một hàm hoặc phép biến đổi có thể hợp thành:

\[
tag_{\mathrm{new}}=tag_{\mathrm{incoming}}\circ tag_{\mathrm{old}}
\]

theo đúng thứ tự áp dụng của cấu trúc. Thứ tự hợp thành phải nhất quán; đổi thứ tự hai phép biến đổi không giao hoán có thể làm sai kết quả.

Phân tích thời gian cần tính chi phí hợp thành nhãn. Nếu mỗi phép hợp thành là \(O(1)\), cận \(O(\log n)\) của cây đoạn vẫn giữ. Nếu nhãn là đối tượng lớn hoặc phép hợp thành tốn \(C\), cần nhân chi phí trên các nút được thăm với \(C\).

## 24. So sánh cây splay và cây đoạn lazy

| Thuộc tính | Cây splay | Cây đoạn lazy |
|---|---|---|
| Mục tiêu | BST tự điều chỉnh theo truy cập | Cập nhật/truy vấn trên đoạn |
| Cách thay đổi trạng thái | Phép quay đưa nút lên gốc | Lưu nhãn trì hoãn ở nút |
| Chi phí một thao tác | Có thể \(O(n)\) | Thường \(O(\log n)\) với cây cân bằng |
| Công cụ phân tích | Thế năng tổng hạng cây con | Đếm số nút được thăm; đôi khi thêm thế năng cho công việc trì hoãn |
| Vai trò của thế năng | Cốt lõi để chứng minh cận khấu hao chuẩn | Tùy cấu trúc; không phải lúc nào cũng cần |
| Bảo đảm chính | \(O(\log n)\) khấu hao cho truy cập | \(O(\log n)\) thời gian mỗi truy vấn/cập nhật đoạn chuẩn |

Hai cấu trúc đều thay đổi trạng thái để tiết kiệm công việc, nhưng cơ chế và cách chứng minh khác nhau. Không nên chuyển nguyên hàm thế năng của cây splay sang cây đoạn hoặc ngược lại.

## 25. Chọn mô hình chi phí phù hợp

Đối với cây splay, có thể đếm:

- Số phép so sánh khi tìm nút.
- Số phép quay.
- Số lần cập nhật con trỏ cha/con.
- Chi phí tìm kiếm thất bại đến nút cuối cùng.

Đối với cấu trúc lazy, có thể đếm:

- Số nút được thăm.
- Số nhãn được tạo, hợp thành hoặc đẩy xuống.
- Số phần tử được cập nhật thực tế.
- Số mục bị dọn vật lý.
- Số lần đọc/ghi khối nếu dữ liệu nằm ngoài RAM.

Một kết luận \(O(\log n)\) chỉ có ý nghĩa nếu mô hình chi phí đã tính cả các thao tác quan trọng. Ví dụ, nếu một lazy tag có kích thước \(O(n)\) và việc sao chép tag tốn \(O(n)\), không thể coi mỗi lần push tag là \(O(1)\).

## 26. Trường hợp dữ liệu lớn và chi phí bộ nhớ

Cây splay lưu một nút cho mỗi khóa, cùng các liên kết cha, trái và phải. Bộ nhớ cấu trúc là \(O(n)\). Các phép quay thay đổi liên kết tại chỗ và không cần tạo cây con mới.

Cây đoạn chuẩn thường dùng \(O(n)\) nút hoặc một mảng có kích thước \(O(n)\), cùng các trường tổng và lazy. Mỗi nút lưu thêm nhãn có thể làm tăng hằng số bộ nhớ nhưng không đổi bậc nếu nhãn có kích thước \(O(1)\).

Nếu nhãn lazy chứa một danh sách phép biến đổi dài hoặc dữ liệu phụ thuộc kích thước đoạn, bộ nhớ và chi phí hợp thành phải được tính riêng. Không được mặc định mọi lazy tag là một số nguyên hằng kích thước.

Khi cấu trúc vượt RAM, các phép quay và truy cập cây có thể tạo I/O ngẫu nhiên. Cây splay không tự động có cận I/O tốt chỉ vì cận khấu hao RAM là \(O(\log n)\). Tương tự, lazy propagation giảm số lần cập nhật phần tử nhưng các lần truy cập nút vẫn có thể gây cache miss hoặc I/O.

## 27. Đo thực nghiệm

Để đánh giá cây splay, nên ghi:

- Chiều cao cây trước và sau các đợt truy cập.
- Số phép quay thực tế của từng lần truy cập.
- Tổng số phép quay trên chuỗi.
- Giá trị thế năng \(\Phi(T)\) trước và sau thao tác.
- Chi phí khấu hao của từng thao tác.
- Phân bố tần suất khóa được truy cập.

Thử các chuỗi:

- Truy cập lặp lại một khóa.
- Truy cập một nhóm khóa nhỏ.
- Truy cập tuần tự tăng hoặc giảm.
- Truy cập ngẫu nhiên.
- Truy cập các nút sâu trong cây ban đầu bị lệch.

Đối với cấu trúc lazy, ghi số nút được thăm, số lần push tag, số tag được hợp thành, số mục dọn vật lý và thời gian cập nhật/truy vấn. So sánh phiên bản cập nhật ngay với phiên bản trì hoãn trên cùng dữ liệu.

Phép đo có thể cho thấy lợi ích của tính cục bộ hoặc chi phí phát sinh khi phải đẩy nhiều nhãn. Nhưng đo thực nghiệm không thay thế chứng minh: một chuỗi thử nghiệm không bảo đảm mọi chuỗi hợp lệ đều có cùng tổng chi phí.

## 28. Quy trình phân tích cây splay

Khi cần chứng minh cận cho cây splay:

1. Xác định số nút \(n\) và thao tác cụ thể: tìm, chèn hay xóa.
2. Định nghĩa \(size(v)\) là kích thước cây con tại \(v\).
3. Đặt \(r(v)=\log_2 size(v)\).
4. Chọn thế năng \(\Phi(T)=\sum_v r(v)\).
5. Chứng minh \(0\leq\Phi(T)\leq n\log_2 n\).
6. Mô tả đúng các trường hợp zig, zig-zig và zig-zag.
7. Dùng access lemma để chặn chi phí khấu hao của một lần splay.
8. Cộng chi phí khấu hao trên \(m\) lần truy cập.
9. Giữ số hạng \(\Phi(T_0)\) khi cây ban đầu không rỗng hoặc không có thế năng 0.
10. Phân biệt cận khấu hao với cận xấu nhất của một lần truy cập.
11. Nếu phân tích chèn/xóa, cộng chi phí tìm, splay và ghép/tách cây.
12. Báo cáo bộ nhớ và chi phí truy cập dữ liệu riêng.

## 29. Quy trình phân tích cấu trúc cập nhật lười

Với một cấu trúc lazy:

1. Xác định thay đổi nào được trì hoãn và lưu ở đâu.
2. Viết bất biến mô tả dữ liệu đã cập nhật và dữ liệu còn chờ.
3. Xác định khi nào phải push, hợp thành hoặc dọn nhãn.
4. Đếm số nút hoặc phần tử được xử lý trong một thao tác.
5. Kiểm tra liệu mỗi đơn vị công việc trì hoãn có thể được thực hiện nhiều lần hay không.
6. Nếu cần phân tích khấu hao, định nghĩa thế năng theo lượng công việc còn chờ.
7. Chứng minh thế năng có cận dưới.
8. Tính độ thay đổi thế năng khi tạo, hợp thành và xử lý nhãn.
9. Cộng chi phí khấu hao và giữ thế năng ban đầu.
10. Nếu cấu trúc đã có cận xấu nhất theo chiều cao cây, ưu tiên chứng minh trực tiếp cận đó thay vì thêm một thế năng không cần thiết.
11. Tính riêng chi phí hợp thành nhãn, sao chép, bộ nhớ và I/O.
12. Đo các chuỗi có nhiều cập nhật chồng lấp và truy vấn buộc phải đẩy nhãn.

## 30. Những lỗi thường gặp

- **Nói cây splay luôn cân bằng:** cây có thể lệch; bảo đảm chuẩn là khấu hao trên chuỗi.
- **Gọi thời gian xấu nhất của một lần splay là \(O(\log n)\):** một lần truy cập có thể tốn \(O(n)\).
- **Dùng thế năng chỉ là chiều cao cây:** chứng minh chuẩn dùng tổng logarit kích thước cây con, không phải chỉ chiều cao.
- **Bỏ qua thế năng ban đầu:** nếu cây ban đầu đã có nút, \(\Phi(T_0)\) có thể dương.
- **Nhầm một phép quay với một thao tác truy cập:** một lần splay có thể gồm nhiều phép quay.
- **Không phân biệt zig-zig và zig-zag:** thứ tự quay và các nút tham gia khác nhau.
- **Coi mọi lazy update đều có chi phí khấu hao hằng số:** cần xác định số nhãn, số nút và số lần công việc được thực hiện.
- **Cho rằng trì hoãn nghĩa là loại bỏ công việc:** công việc chỉ được chuyển sang thời điểm sau, trừ khi các cập nhật có thể được hợp nhất để bỏ bớt việc.
- **Đếm thiếu chi phí push:** truyền nhãn xuống con và cập nhật tổng vẫn là công việc thực tế.
- **Hợp thành lazy tag sai thứ tự:** các phép gán, cộng và nhân có thể không giao hoán.
- **Dùng thế năng không có cận dưới:** tổng dạng triệt tiêu không cho cận trên nếu thế năng cuối có thể giảm không giới hạn.
- **Nhầm cận RAM với cận I/O:** truy cập cây ngẫu nhiên có thể gây cache miss hoặc đọc khối.
- **Coi kết quả đo là chứng minh:** thực nghiệm chỉ bao phủ các chuỗi đã chạy.

## 31. Tự kiểm tra

**Câu 1.** Cây splay thay đổi cấu trúc thế nào sau khi truy cập một nút?

**Đáp án:** Nó thực hiện các phép quay zig, zig-zig hoặc zig-zag để đưa nút vừa truy cập lên gốc.

**Câu 2.** Vì sao một lần truy cập cây splay có thể tốn \(O(n)\)?

**Đáp án:** Cây có thể đang lệch với chiều cao tuyến tính; đường tìm kiếm đến nút cần truy cập có thể đi qua \(\Theta(n)\) nút.

**Câu 3.** Hàm thế năng chuẩn thường dùng cho cây splay là gì?

**Đáp án:** \(\Phi(T)=\sum_v\log_2 size(v)\), trong đó \(size(v)\) là số nút trong cây con gốc \(v\).

**Câu 4.** Bổ đề truy cập của cây splay bảo đảm điều gì ở mức khái quát?

**Đáp án:** Chi phí khấu hao của việc splay một nút được chặn bởi một hằng số nhân với chênh lệch hạng giữa gốc và nút, cộng một hằng số; do đó là \(O(\log n)\).

**Câu 5.** Thế năng ban đầu có thể bỏ qua trong phân tích cây splay không?

**Đáp án:** Chỉ khi trạng thái ban đầu có thế năng bằng 0 hoặc số hạng đó đã được tính ở nơi khác. Với cây có sẵn, cần giữ \(\Phi(T_0)\).

**Câu 6.** Lazy propagation làm gì trong cây đoạn?

**Đáp án:** Nó ghi nhận cập nhật ở nút biểu diễn toàn đoạn và chỉ truyền nhãn xuống con khi thao tác sau cần đi sâu hơn.

**Câu 7.** Lazy update có tự động đồng nghĩa với phân tích khấu hao không?

**Đáp án:** Không. Lazy update là kỹ thuật triển khai; phân tích khấu hao cần một cận cho tổng chi phí của chuỗi và một lập luận về công việc được trì hoãn.

**Câu 8.** Khi nào có thể dùng thế năng là số mục đã đánh dấu xóa nhưng chưa loại vật lý?

**Đáp án:** Khi mỗi mục được đánh dấu và dọn theo quy tắc có thể kiểm soát, chẳng hạn mỗi mục chỉ được loại vật lý một lần; khi đó số mục chờ là đại lượng trạng thái có cận dưới 0.

## Kết luận

Cây splay đưa nút vừa truy cập lên gốc bằng các phép quay zig, zig-zig và zig-zag. Hàm thế năng chuẩn là tổng logarit kích thước cây con; bổ đề truy cập cho cận \(O(\log n)\) khấu hao mỗi lần splay, dù một thao tác riêng lẻ vẫn có thể tốn \(O(n)\). Cấu trúc cập nhật lười ghi nhận thay đổi để truyền hoặc thực hiện sau, giúp tránh xử lý ngay mọi phần tử. Tuy nhiên, lazy update không tự động tạo ra cận khấu hao: cần xác định bất biến, công việc còn chờ, chi phí push/hợp thành và số lần mỗi đơn vị công việc có thể được thực hiện. Khi phân tích, phải giữ thế năng ban đầu, chứng minh cận dưới, phân biệt cận khấu hao với cận xấu nhất và tính riêng bộ nhớ cùng chi phí I/O.
