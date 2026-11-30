# R-tree và nhóm các hộp bao có thể chồng lấn

**R-tree** là cấu trúc dữ liệu dùng để lập chỉ mục các đối tượng có phạm vi hình học, chẳng hạn hình chữ nhật, vùng địa lý, bản đồ, ảnh, vùng nhớ hoặc hộp bao của vật thể 3D. Thay vì sắp xếp đối tượng theo một khóa vô hướng, R-tree nhóm các đối tượng gần nhau vào những nút và lưu **hộp bao tối thiểu** (*minimum bounding rectangle — MBR*) cho mỗi nhóm.

Một truy vấn vùng chỉ cần đi vào những nhánh có MBR giao với vùng truy vấn. Các nhánh có MBR không giao được loại bỏ ngay. Tuy nhiên, MBR của các nhóm khác nhau có thể chồng lấn; khi đó một truy vấn có thể phải đi vào nhiều nhánh. Chất lượng cách nhóm vì thế ảnh hưởng trực tiếp tới số nút phải đọc.

Bài học trình bày R-tree động, cách chọn nhóm khi chèn, cách tách nút khi đầy, truy vấn vùng và tác động của các MBR chồng lấn. Ta cũng sẽ phân biệt việc hai hộp bao giao nhau với việc hai hình học thực sự giao nhau, vì đây là nguồn tạo ra nhiều kết quả ứng viên dư thừa.

Sau bài học, bạn có thể:

1. Giải thích MBR và cấu trúc phân cấp của R-tree.
2. Hiểu vì sao các MBR ở cùng một mức có thể chồng lấn.
3. Chọn cây con để chèn dựa trên mức tăng diện tích bao.
4. Mô tả cách split một nút đầy và duy trì MBR của tổ tiên.
5. Thực hiện truy vấn giao nhau bằng cách cắt tỉa các nhánh không liên quan.
6. Phân biệt kết quả MBR với kiểm tra hình học chính xác.
7. Phân tích ảnh hưởng của overlap, fanout và heuristic tới hiệu năng.
8. Nhận biết khi nào nên dùng R-tree, R*-tree hoặc cấu trúc không gian khác.

## 1. Từ đối tượng không gian tới hộp bao

Một đối tượng không gian có thể là điểm, đường, đa giác hoặc hình học nhiều chiều. R-tree thường không lưu toàn bộ hình học phức tạp trong mọi nút. Thay vào đó, nó lưu một hộp chữ nhật trục song song bao phủ đối tượng.

Trong không gian 2D, MBR được biểu diễn:

\[
B=[x_{\min},y_{\min},x_{\max},y_{\max}].
\]

Hộp phải thỏa:

\[
x_{\min}\le x_{\max},\qquad y_{\min}\le y_{\max}.
\]

Ví dụ một đa giác có nhiều cạnh có thể được bao bởi hình chữ nhật có cạnh song song với trục x và y:

~~~text
       y
       ^
  10   |       +----------------+
       |       |   đa giác      |
       |       |    /\          |
       |       |   /  \___      |
   4   |       |  /       \     |
       |       +----------------+
       +----------------------------> x
~~~

MBR thường rẻ để lưu, so sánh và kết hợp. Nó có thể chứa nhiều vùng trống không thuộc đối tượng gốc; vì vậy nó là bộ lọc không gian nhanh, không nhất thiết là mô tả chính xác hình học.

### MBR của một nhóm

Nếu một nút chứa nhiều hộp bao B1, B2, ..., Bm, MBR của nút là hộp nhỏ nhất chứa tất cả các hộp đó.

Trong 2D:

\[
x_{\min}=\min_i x_{\min}^{(i)},\quad
y_{\min}=\min_i y_{\min}^{(i)}
\]

\[
x_{\max}=\max_i x_{\max}^{(i)},\quad
y_{\max}=\max_i y_{\max}^{(i)}.
\]

Nút cha lưu MBR của từng nút con. Nhờ vậy, truy vấn có thể loại bỏ cả một nhóm đối tượng mà không cần đọc từng đối tượng bên trong.

## 2. Cấu trúc phân cấp của R-tree

R-tree là cây nhiều nhánh. Mỗi nút có tối đa M mục; MBR trong mỗi mục bao phủ một đối tượng hoặc một nút con.

- **Nút lá:** mỗi mục lưu MBR của một đối tượng và ID hoặc con trỏ tới đối tượng đó.
- **Nút trong:** mỗi mục lưu MBR của một nút con và con trỏ tới nút con.
- **Gốc:** điểm bắt đầu truy vấn; có quy tắc occupancy riêng khi cây chỉ có một nút.
- **Các lá:** mọi nút lá nằm ở cùng một độ sâu, nên cây được cân bằng theo số mức.

Ví dụ:

~~~text
                         ROOT
                    /             \
                MBR A             MBR B
               /     \           /     \
            Leaf 1  Leaf 2     Leaf 3  Leaf 4
             / \     / \        / \     / \
           obj obj obj obj    obj obj  obj obj
~~~

Trong hình, MBR A bao phủ toàn bộ Leaf 1 và Leaf 2; MBR B bao phủ Leaf 3 và Leaf 4. Mỗi leaf lại chứa MBR của các đối tượng dữ liệu.

### Giới hạn số mục trong một nút

Gọi:

- M: số mục tối đa trong một nút.
- m: số mục tối thiểu trong một nút không phải gốc.

Thông thường:

\[
2\le m\le \left\lfloor\frac{M+1}{2}\right\rfloor.
\]

Mỗi nút không phải gốc phải có từ m đến M mục. Gốc có thể có ít hơn m mục; nếu gốc chỉ có một con thì thường được rút gọn xuống nút con đó. Quy tắc occupancy giúp cây không tạo ra các nút quá thưa sau nhiều lần cập nhật.

### R-tree không phải BST

BST có tối đa hai cây con và thường sắp xếp theo một khóa. R-tree có thể có nhiều mục trong mỗi nút; mỗi mục đại diện cho một vùng không gian. Thứ tự các mục không tạo ra một thứ tự toàn phần giống khóa số, mà dựa trên heuristic nhóm các vùng gần nhau và hạn chế overlap.

## 3. Hai hộp bao có giao nhau không?

Với hai hình chữ nhật đóng trong 2D:

\[
A=[a_x^-,a_y^-,a_x^+,a_y^+]
\]

\[
B=[b_x^-,b_y^-,b_x^+,b_y^+],
\]

chúng giao nhau nếu các khoảng chiếu trên cả hai trục đều giao:

\[
a_x^-\le b_x^+,\quad b_x^-\le a_x^+
\]

và:

\[
a_y^-\le b_y^+,\quad b_y^-\le a_y^+.
\]

Tương đương, chúng không giao nhau nếu có ít nhất một trục mà hộp A nằm hoàn toàn trước hoặc sau hộp B.

~~~text
Hai hộp giao nhau:

      +-------------+
      |      A      |
      |    +--------|----+
      +----|--------+    |
           |      B      |
           +-------------+

Hai hộp không giao:

      +------+        +------+
      |  A   |        |  B   |
      +------+        +------+
~~~

Trong bài này, tiếp xúc ở biên hoặc góc được tính là giao nhau. Nếu ứng dụng dùng hình học nửa mở, cần đổi các phép so sánh tương ứng và dùng nhất quán trong cả index lẫn truy vấn.

### Mở rộng lên d chiều

Một hộp trong d chiều có cặp cận thấp/cao cho mỗi trục. Hai hộp giao nhau khi các khoảng trên **mọi** trục đều giao. Chi phí kiểm tra hai MBR là O(d), với d là số chiều.

## 4. Vì sao MBR của các nhóm có thể chồng lấn?

R-tree không bắt buộc MBR của các nút anh em phải rời nhau. Các đối tượng thuộc hai nhóm khác nhau có thể nằm gần nhau hoặc đan xen trong không gian. Khi tạo MBR cho từng nhóm, hai hộp bao có thể phủ lên cùng một vùng.

Ví dụ:

~~~text
             MBR của nhóm A
        +----------------------+
        |   +------------------|------+
        |   | vùng overlap     |      |
        +---|------------------+      |
            |      MBR nhóm B         |
            +------------------------+
~~~

Một truy vấn nằm trong vùng overlap có thể giao cả MBR A và MBR B. R-tree phải đi vào cả hai nhánh vì chưa thể biết nhánh nào chứa đối tượng phù hợp.

### Overlap gây tốn kém như thế nào?

- Một truy vấn có thể mở rộng sang nhiều nút anh em.
- Cùng một truy vấn có thể đọc nhiều nhánh dù kết quả cuối chỉ có ít đối tượng.
- MBR lớn hoặc nhiều vùng trống làm tăng false positives.
- Overlap ở tầng gần gốc có tác động lớn vì nó nhân số nhánh phải duyệt ở các tầng dưới.

Vì vậy, mục tiêu thiết kế không chỉ là giữ cây thấp. Cần nhóm đối tượng sao cho các MBR gọn, diện tích nhỏ và ít chồng lấn.

### Overlap giữa MBR không có nghĩa đối tượng thật giao nhau

Hai đa giác có thể nằm trong hai MBR giao nhau nhưng bản thân hai đa giác lại tách rời. R-tree dùng MBR để lọc ứng viên; ứng dụng thường phải kiểm tra hình học chính xác sau đó.

## 5. Chèn đối tượng: chọn cây con

Khi chèn một đối tượng mới có MBR B, R-tree phải chọn một nhánh từ gốc xuống một nút lá.

Heuristic cơ bản chọn mục có MBR cần **tăng diện tích ít nhất** để bao thêm B.

Với MBR hiện tại R:

\[
enlargement(R,B)=area(MBR(R\cup B))-area(R).
\]

Trong 2D:

\[
area(R)=(x_{\max}-x_{\min})(y_{\max}-y_{\min}).
\]

Các bước:

1. Bắt đầu ở gốc.
2. Với mỗi mục con, tính mức tăng diện tích nếu MBR của nó bao thêm B.
3. Chọn mục có enlargement nhỏ nhất.
4. Nếu hòa, chọn MBR hiện tại có diện tích nhỏ hơn; có thể dùng số mục của nút con làm tiêu chí phụ.
5. Lặp lại tới nút lá.
6. Chèn mục dữ liệu vào lá.

### Ví dụ

Một nút trong có hai nhóm:

- Nhóm A có diện tích 20; thêm B làm diện tích thành 27, enlargement = 7.
- Nhóm C có diện tích 35; thêm B làm diện tích thành 38, enlargement = 3.

Chọn nhóm C vì mức tăng chỉ là 3, dù MBR hiện tại của C lớn hơn. Mục tiêu là giảm phần diện tích phải mở rộng do lần chèn này.

### Vì sao không luôn chọn MBR nhỏ nhất?

MBR nhỏ hiện tại chưa chắc cần mở rộng ít nhất để bao B. Enlargement đo chi phí thay đổi do đối tượng mới, còn area là tiêu chí phá hòa hoặc tiêu chí phụ. Hai đại lượng trả lời hai câu hỏi khác nhau.

## 6. Nút đầy và thao tác split

Nếu nút có M mục và chèn thêm một mục, nó có M+1 mục, vượt giới hạn. R-tree phải chia các mục thành hai nhóm để tạo hai nút hợp lệ.

Mục tiêu split thường là:

- Mỗi nhóm có ít nhất m mục.
- Mỗi nhóm có không quá M mục.
- MBR của mỗi nhóm nhỏ.
- Diện tích giao nhau giữa hai MBR nhỏ.
- Tổng chu vi hoặc margin nhỏ nếu heuristic xét tiêu chí này.

Sau split:

1. Nút cũ giữ một nhóm.
2. Tạo nút anh em mới chứa nhóm còn lại.
3. Cập nhật MBR của hai nút trong mục ở cha.
4. Nếu cha bị đầy, tiếp tục split lên trên.
5. Nếu gốc bị split, tạo gốc mới chứa hai nút vừa tách.

Chiều cao cây chỉ tăng khi gốc bị split.

### Minh họa

~~~text
Trước split:

             [ A B C D E ]

Sau split:

              Parent
              /    \
          [A B C] [D E]
~~~

Hình chỉ minh họa việc phân nhóm; split thực tế chọn nhóm dựa trên vị trí và kích thước MBR, không nhất thiết chia theo thứ tự danh sách.

## 7. Quadratic split: chọn hai seed

Quadratic split là một heuristic kinh điển để chọn hai mục khởi đầu cho hai nhóm. Ý tưởng là tìm cặp MBR nếu bị gộp chung sẽ tạo ra nhiều vùng trống nhất.

Với hai hộp A và B:

\[
waste(A,B)=area(MBR(A\cup B))-area(A)-area(B).
\]

Chọn cặp có waste lớn nhất làm hai seed. Hai seed mở đầu hai nhóm khác nhau.

Sau đó lặp:

1. Với mỗi mục còn lại, tính enlargement nếu đưa vào nhóm 1 và nhóm 2.
2. Chọn mục có độ chênh tuyệt đối giữa hai enlargement lớn nhất.
3. Gán mục đó vào nhóm làm enlargement nhỏ hơn.
4. Nếu hòa, ưu tiên nhóm có diện tích nhỏ hơn; nếu vẫn hòa, ưu tiên nhóm ít mục hơn.
5. Nếu một nhóm còn đúng số mục tối thiểu khi gán hết các mục còn lại, bắt buộc đưa toàn bộ mục còn lại vào nhóm đó.

### Ví dụ trực giác

Giả sử một mục X:

- Làm MBR nhóm A tăng thêm 2 đơn vị diện tích.
- Làm MBR nhóm B tăng thêm 30 đơn vị diện tích.

Đưa X vào nhóm A sẽ ít làm hộp bao phình ra hơn. Mục có chênh lệch lớn như X được xét sớm vì quyết định của nó có ảnh hưởng rõ ràng.

### Chi phí và giới hạn

Quadratic split cần xem xét các cặp seed, nên chi phí chọn seed là O(M²). Việc phân phối các mục còn lại cũng tốn thời gian theo số mục trong nút. M thường là hằng số nhỏ do kích thước page, nhưng split heuristic vẫn ảnh hưởng thời gian ghi.

Quadratic split thường tạo nhóm tốt hơn cách chia đơn giản, nhưng không bảo đảm overlap toàn cục nhỏ nhất.

## 8. Linear split và R*-tree

R-tree có nhiều biến thể split và tiêu chí nhóm.

### Linear split

Linear split chọn seed bằng cách tìm các mục tách biệt theo một trục, thường dựa trên khoảng cách chuẩn hóa giữa các biên. Nó nhanh và dễ triển khai, nhưng chất lượng nhóm có thể kém hơn khi dữ liệu phân bố phức tạp.

### Quadratic split

Quadratic split tìm cặp seed có dead space lớn nhất nếu gộp. Nó xét nhiều cặp hơn và thường tốn CPU hơn linear split.

### R*-tree

R*-tree cải thiện chất lượng bằng cách xem xét nhiều tiêu chí:

- **Margin:** tổng độ dài biên của MBR.
- **Overlap:** diện tích giao giữa các MBR anh em.
- **Area:** diện tích của MBR.

Khi chọn cây con gần lá, R*-tree có thể ưu tiên mức tăng overlap trước, vì overlap làm truy vấn phải đi vào nhiều nhánh. Khi split, thuật toán đánh giá các cách phân phối theo margin, overlap và area.

R*-tree còn có chiến lược **forced reinsertion**: trong một số lần overflow ở tầng không phải gốc, loại một số mục xa tâm nút ra khỏi nút rồi chèn lại từ gốc. Việc này có thể cải thiện cách nhóm toàn cục mà không phải split ngay.

R*-tree thường giảm số nút truy vấn phải thăm, đổi lại chèn và split có thể tốn nhiều công việc hơn. Không có heuristic nào tối ưu cho mọi phân bố dữ liệu.

## 9. Truy vấn vùng (range query)

Cho vùng truy vấn Q. Bắt đầu từ gốc:

1. Kiểm tra MBR của từng mục.
2. Nếu MBR không giao Q, bỏ qua mục đó.
3. Nếu mục là nút con và MBR giao Q, đi xuống nút con.
4. Nếu mục là dữ liệu ở lá và MBR giao Q, đưa đối tượng vào danh sách ứng viên.
5. Nếu cần hình học chính xác, kiểm tra lại từng ứng viên bằng geometry predicate.

Mã giả:

~~~text
search(node, Q):
    results = []
    for entry in node.entries:
        if not intersects(entry.mbr, Q):
            continue

        if node is leaf:
            results.append(entry.object_id)
        else:
            results.extend(search(entry.child, Q))

    return results
~~~

### Ví dụ

Một truy vấn Q chỉ nằm trong vùng bên trái:

~~~text
             ROOT
           /      \
       MBR A      MBR B
        / \        / \
       ... ...   ... ...

Q giao MBR A nhưng không giao MBR B
=> chỉ duyệt nhánh A
~~~

Nếu Q giao cả MBR A và MBR B, phải duyệt cả hai. Đây là lý do overlap giữa các MBR anh em quan trọng.

### Point query

Truy vấn điểm p có thể được biểu diễn bằng hộp suy biến:

\[
Q=[x,y,x,y].
\]

Ta duyệt các MBR chứa điểm đó. Nếu đối tượng gốc là đa giác, sau bước MBR vẫn cần kiểm tra điểm có thực sự nằm trong đa giác hay không.

## 10. MBR filter và kiểm tra hình học chính xác

R-tree thường thực hiện hai giai đoạn:

1. **Filter:** dùng MBR để nhanh chóng loại các đối tượng chắc chắn không liên quan.
2. **Refine:** kiểm tra hình học thật trên những ứng viên còn lại.

Ví dụ, hai đường cong có thể có MBR giao nhau nhưng đường cong thực tế không chạm nhau. Truy vấn MBR trả về ứng viên; phép kiểm tra chính xác mới xác định quan hệ hình học.

### False positive

Một đối tượng là false positive nếu MBR của nó giao Q nhưng hình học thật không giao Q.

False positive không làm mất kết quả đúng, nhưng làm tăng số lần kiểm tra refine.

### False negative

Nếu MBR thực sự bao phủ toàn bộ đối tượng và phép kiểm tra giao MBR đúng, bước filter không được bỏ sót đối tượng thật giao Q. False negative thường chỉ xuất hiện khi MBR được tính sai, dùng hệ tọa độ không nhất quán hoặc áp dụng sai quy tắc đầu mút.

### Đo chất lượng chỉ mục

Một số đại lượng thực tế:

- Số nút được thăm cho mỗi truy vấn.
- Số MBR được kiểm tra.
- Số ứng viên ở lá.
- Số kết quả hình học chính xác.
- Tỷ lệ false positive.
- Số page đọc từ đĩa hoặc cache miss.

Chỉ nhìn chiều cao cây không đủ đánh giá chất lượng R-tree.

## 11. Xóa và cập nhật đối tượng

Xóa một đối tượng thường gồm:

1. Tìm mục dữ liệu bằng ID hoặc MBR.
2. Xóa mục khỏi nút lá.
3. Nếu nút không phải gốc có ít hơn m mục, loại nút đó khỏi cha.
4. Thu thập các mục còn lại của nút bị loại để chèn lại từ gốc.
5. Cập nhật MBR của các tổ tiên còn lại.
6. Nếu gốc chỉ còn một nút con, có thể thay gốc bằng nút con đó.

Quy trình loại các nút thiếu mục và chèn lại các mục được gọi là **condense tree**.

### Cập nhật hình học

Nếu hình học thay đổi vị trí hoặc kích thước, MBR cũ không còn chính xác. Cách đơn giản và an toàn là xóa mục cũ rồi chèn MBR mới. Một số hệ thống có thể tối ưu cập nhật tại chỗ nếu MBR mới vẫn nằm trong MBR cũ, nhưng phải bảo đảm mọi bất biến của cây.

### Vì sao không chỉ sửa MBR ở lá?

MBR của các nút cha là hợp của MBR con. Nếu một đối tượng mở rộng ra ngoài hộp cha hiện tại, tất cả tổ tiên cần được mở rộng. Nếu đối tượng co lại hoặc bị xóa, MBR cha có thể cần tính lại để thu nhỏ; nếu chỉ giữ hộp cũ, truy vấn vẫn đúng nhưng false positive tăng.

## 12. Chi phí thời gian và bộ nhớ

Gọi:

- n là số đối tượng.
- M là số mục tối đa mỗi nút.
- m là số mục tối thiểu mỗi nút không phải gốc.
- h là chiều cao cây.
- v là số nút thực sự được thăm trong một truy vấn.
- k là số ứng viên hoặc kết quả được trả về.

Do cây cân bằng và mỗi nút không phải gốc có ít nhất m mục, chiều cao có bậc:

\[
h=O(\log_m n).
\]

### Chi phí điển hình

| Thao tác | Chi phí |
| --- | --- |
| Tìm vùng / point query | Phụ thuộc số nút giao truy vấn; thường gần O(log n + k) trên dữ liệu phân bố tốt |
| Chèn | Đi theo một đường xuống và có thể split trên đường lên; thường gần O(log n) với M cố định |
| Xóa | Tìm mục, condense tree và có thể chèn lại; thường gần O(log n) cho đường tìm cộng chi phí xử lý mục bị loại |
| Duyệt mọi đối tượng | O(n) |
| Bộ nhớ | O(n) mục dữ liệu và mục nút con |

Các cận “thường” ở trên phụ thuộc phân bố dữ liệu và chất lượng nhóm, không phải bảo đảm worst-case cho truy vấn không gian.

### Worst-case của truy vấn

Nếu MBR của nhiều nút chồng lấn rộng, một truy vấn nhỏ vẫn có thể giao với rất nhiều MBR. Khi đó cây phải duyệt nhiều nhánh, thậm chí gần như toàn bộ cây:

\[
T_{\text{query}}=O(n)
\]

trong worst-case, chưa kể chi phí kiểm tra hình học chính xác.

R-tree bảo đảm cây có chiều cao cân bằng, nhưng không bảo đảm các MBR anh em không chồng lấn. Vì thế nó không có worst-case logarithmic cho mọi truy vấn vùng.

### Fanout M ảnh hưởng ra sao?

- M lớn: ít tầng hơn, nhưng mỗi nút có nhiều MBR cần kiểm tra và split có thể tốn hơn.
- M nhỏ: nhiều tầng hơn và nhiều lần truy cập nút, nhưng mỗi nút ít mục.
- M thường được chọn theo kích thước page/cache và kích thước một mục (MBR + pointer/ID).

Trong cơ sở dữ liệu, một nút thường được thiết kế để vừa một page đĩa hoặc một khối bộ nhớ có kích thước phù hợp.

## 13. Cài đặt Python minh họa: R-tree 2D

Ví dụ dưới đây triển khai một R-tree nhỏ cho hình chữ nhật 2D:

- Nút có tối đa M mục.
- Chọn cây con bằng mức tăng diện tích nhỏ nhất.
- Khi overflow, dùng quadratic split.
- Hỗ trợ insert và range search trên MBR.
- Mỗi mục lá trả về object ID.

Đây là bản học tập để thấy cơ chế nhóm và overlap; nó chưa triển khai xóa, condense tree, R*-reinsertion, lưu đĩa hay tối ưu page layout.

~~~python
from dataclasses import dataclass, field
from math import ceil


Box = tuple[float, float, float, float]


def area(box: Box) -> float:
    xmin, ymin, xmax, ymax = box
    return max(0.0, xmax - xmin) * max(0.0, ymax - ymin)


def union(a: Box, b: Box) -> Box:
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[2], b[2]),
        max(a[3], b[3]),
    )


def intersects(a: Box, b: Box) -> bool:
    # Hộp đóng: tiếp xúc cạnh/góc cũng được tính là giao.
    return (
        a[0] <= b[2] and b[0] <= a[2]
        and a[1] <= b[3] and b[1] <= a[3]
    )


def enlargement(current: Box, added: Box) -> float:
    return area(union(current, added)) - area(current)


@dataclass
class Entry:
    box: Box
    child: object


@dataclass
class Node:
    leaf: bool
    entries: list[Entry] = field(default_factory=list)


class RTree:
    def __init__(self, max_entries=4, min_fill=0.4):
        if max_entries < 3:
            raise ValueError("max_entries phải >= 3")
        if not 0 < min_fill <= 0.5:
            raise ValueError("min_fill phải nằm trong (0, 0.5]")

        self.max_entries = max_entries
        self.min_entries = max(2, ceil(max_entries * min_fill))
        if 2 * self.min_entries > max_entries + 1:
            raise ValueError("min_fill làm split không thể chia hợp lệ")

        self.root = Node(leaf=True)
        self.size = 0

    @staticmethod
    def _mbr(entries):
        if not entries:
            raise ValueError("không thể tính MBR của nhóm rỗng")
        result = entries[0].box
        for entry in entries[1:]:
            result = union(result, entry.box)
        return result

    @staticmethod
    def _validate_box(box):
        xmin, ymin, xmax, ymax = box
        if xmin > xmax or ymin > ymax:
            raise ValueError("tọa độ min phải <= tọa độ max")

    def _choose_child(self, node, box):
        # Chọn ít enlargement nhất; phá hòa bằng area rồi số mục.
        return min(
            range(len(node.entries)),
            key=lambda i: (
                enlargement(node.entries[i].box, box),
                area(node.entries[i].box),
                len(node.entries[i].child.entries),
            ),
        )

    def _quadratic_split(self, node):
        entries = list(node.entries)
        best_pair = None
        best_waste = float("-inf")

        for i in range(len(entries)):
            for j in range(i + 1, len(entries)):
                waste = (
                    area(union(entries[i].box, entries[j].box))
                    - area(entries[i].box)
                    - area(entries[j].box)
                )
                if waste > best_waste:
                    best_waste = waste
                    best_pair = (i, j)

        i, j = best_pair
        group_a = [entries[i]]
        group_b = [entries[j]]
        remaining = [
            entry for index, entry in enumerate(entries)
            if index not in (i, j)
        ]

        while remaining:
            if len(group_a) + len(remaining) == self.min_entries:
                group_a.extend(remaining)
                break
            if len(group_b) + len(remaining) == self.min_entries:
                group_b.extend(remaining)
                break

            box_a = self._mbr(group_a)
            box_b = self._mbr(group_b)

            # Chọn mục có chênh lệch enlargement lớn nhất.
            selected_index = max(
                range(len(remaining)),
                key=lambda index: abs(
                    enlargement(box_a, remaining[index].box)
                    - enlargement(box_b, remaining[index].box)
                ),
            )
            entry = remaining.pop(selected_index)
            grow_a = enlargement(box_a, entry.box)
            grow_b = enlargement(box_b, entry.box)

            if grow_a < grow_b:
                group_a.append(entry)
            elif grow_b < grow_a:
                group_b.append(entry)
            elif area(box_a) < area(box_b):
                group_a.append(entry)
            elif area(box_b) < area(box_a):
                group_b.append(entry)
            elif len(group_a) <= len(group_b):
                group_a.append(entry)
            else:
                group_b.append(entry)

        node.entries = group_a
        sibling = Node(leaf=node.leaf, entries=group_b)
        return sibling

    def _insert(self, node, box, object_id):
        if node.leaf:
            node.entries.append(Entry(box, object_id))
        else:
            index = self._choose_child(node, box)
            child = node.entries[index].child
            sibling = self._insert(child, box, object_id)

            node.entries[index].box = self._mbr(child.entries)
            if sibling is not None:
                node.entries.append(
                    Entry(self._mbr(sibling.entries), sibling)
                )

        if len(node.entries) > self.max_entries:
            return self._quadratic_split(node)
        return None

    def insert(self, box, object_id):
        self._validate_box(box)
        sibling = self._insert(self.root, box, object_id)
        if sibling is not None:
            old_root = self.root
            self.root = Node(
                leaf=False,
                entries=[
                    Entry(self._mbr(old_root.entries), old_root),
                    Entry(self._mbr(sibling.entries), sibling),
                ],
            )
        self.size += 1

    def search(self, query_box):
        self._validate_box(query_box)
        results = []

        def visit(node):
            for entry in node.entries:
                if not intersects(entry.box, query_box):
                    continue
                if node.leaf:
                    results.append(entry.child)
                else:
                    visit(entry.child)

        visit(self.root)
        return results


index = RTree(max_entries=4, min_fill=0.4)
index.insert((0, 0, 2, 2), "A")
index.insert((1, 1, 4, 4), "B")
index.insert((8, 8, 10, 10), "C")
index.insert((9, 0, 11, 2), "D")
index.insert((3, 3, 5, 5), "E")
index.insert((20, 20, 22, 22), "F")

assert set(index.search((1.5, 1.5, 3.5, 3.5))) == {"A", "B", "E"}
assert set(index.search((19, 19, 21, 21))) == {"F"}
assert index.size == 6
~~~

### Đọc các phần quan trọng

- union() tạo MBR nhỏ nhất bao phủ hai hộp.
- enlargement() đo diện tích phải tăng nếu thêm một hộp vào nhóm.
- _choose_child() chọn nhánh có mức tăng nhỏ nhất.
- _quadratic_split() chọn hai seed có dead space lớn, rồi phân phối các mục còn lại.
- _insert() đi xuống một nhánh, cập nhật MBR của cha và truyền sibling lên khi split.
- search() chỉ đi vào những mục có MBR giao query.

Mã dùng min_fill để xác định occupancy tối thiểu và kiểm tra điều kiện chia được M+1 mục thành hai nhóm. Ví dụ này dùng M=4 để minh họa; hệ thống thực tế thường chọn M dựa trên kích thước page và kích thước mỗi mục.

## 14. Lỗi thường gặp và cách cải thiện

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ các MBR anh em luôn rời nhau | Bỏ sót nhánh cần truy vấn hoặc đánh giá thấp chi phí | Cho phép và kiểm tra mọi nhánh có MBR giao query |
| Nhầm MBR giao nhau với hình học thật giao nhau | Trả về kết quả sai ở tầng ứng dụng | Dùng MBR để lọc, sau đó refine bằng hình học thật |
| Chỉ tối thiểu area mà bỏ qua overlap | Range query có thể phải thăm nhiều nhánh | Đánh giá overlap, margin và area; cân nhắc R*-tree |
| Split không bảo đảm min occupancy | Nút quá thưa, cây kém hiệu quả hoặc sai invariant | Ép nhóm đạt m mục trước khi phân phối tự do |
| Chèn nhưng không cập nhật MBR tổ tiên | Query có thể bỏ sót đối tượng mới | Cập nhật MBR từ lá lên gốc |
| Split nút nhưng không cập nhật cha | Cấu trúc cây và MBR không khớp | Thêm mục cho sibling và xử lý split lan truyền |
| Xóa nhưng không condense cây | Nút thiếu mục và MBR cũ tồn tại lâu | Loại nút underflow, chèn lại mục và rút gọn gốc |
| Dùng tọa độ hoặc đơn vị không thống nhất | MBR và query không so sánh được | Chuẩn hóa hệ tọa độ, đơn vị và quy tắc biên |
| Chỉ đo chiều cao cây | Không thấy chi phí do overlap | Đo số nút thăm, ứng viên và false positive |
| Dùng R-tree cho số chiều rất cao mà không đo | MBR overlap nhiều, pruning yếu | Đánh giá dimensionality; cân nhắc index chuyên biệt |

### Một số hướng cải thiện

- **Bulk loading:** nếu dữ liệu ban đầu đã có sẵn, sắp xếp và nhóm theo không gian rồi xây cây theo từng tầng có thể tạo cấu trúc tốt hơn chèn từng đối tượng.
- **STR (Sort-Tile-Recursive):** chia dữ liệu thành các lát theo một hoặc nhiều trục rồi đóng gói vào các nút có occupancy tốt; thường dùng khi xây R-tree tĩnh.
- **R*-tree:** tối ưu overlap và margin tốt hơn một số heuristic cơ bản, đổi lại chi phí ghi cao hơn.
- **Theo dõi workload:** dùng tập truy vấn đại diện để đo số nút thăm và false positive trước khi thay heuristic.

## 15. Bài tập tự kiểm tra

### Bài 1 — MBR

Ba hộp có tọa độ x lần lượt [1,3], [2,6], [5,8] và y lần lượt [0,2], [1,4], [3,7]. MBR bao cả ba hộp là gì?

**Đáp án:** [1,0,8,7], vì lấy min của các cận dưới và max của các cận trên theo từng trục.

### Bài 2 — Kiểm tra giao nhau

Hai hộp đóng A=[0,0,4,4] và B=[4,2,7,5] có giao nhau không?

**Đáp án:** Có, chúng tiếp xúc tại đoạn biên x=4, y thuộc [2,4].

### Bài 3 — Chọn cây con

Nhóm A cần tăng diện tích 8 để chứa hộp mới; nhóm B cần tăng 3. Theo heuristic enlargement cơ bản, chọn nhóm nào?

**Đáp án:** Nhóm B vì mức tăng diện tích nhỏ hơn.

### Bài 4 — Mục tiêu split

Một nút có M=5 mục tối đa và vừa nhận thêm mục thứ sáu. Tại sao cần split?

**Đáp án:** Nút có 6 mục, vượt capacity 5. Phải chia thành hai nút và bảo đảm mỗi nút đạt min occupancy.

### Bài 5 — Quadratic seeds

Trong quadratic split, vì sao chọn cặp seed có waste lớn nhất?

**Đáp án:** Nếu gộp cặp đó vào một nhóm, MBR chung tạo nhiều vùng trống; tách chúng làm hai seed giúp tránh nhóm có hộp bao phình lớn.

### Bài 6 — Overlap ở nút trong

Truy vấn Q giao MBR của hai nút con A và B. R-tree có thể bỏ qua một trong hai nhánh không?

**Đáp án:** Không thể loại nhánh chỉ dựa trên MBR; phải duyệt cả hai vì mỗi nhánh có thể chứa đối tượng phù hợp.

### Bài 7 — False positive

MBR của một đa giác giao truy vấn nhưng đa giác thật không giao. Đây là loại kết quả nào?

**Đáp án:** False positive ở bước filter. Cần refine bằng phép kiểm tra hình học chính xác.

### Bài 8 — Chiều cao

Nếu mỗi nút có tối thiểu m mục và có n đối tượng, chiều cao R-tree tăng theo bậc nào?

**Đáp án:** O(log_m n), do cây cân bằng và mỗi nút không phải gốc có occupancy tối thiểu m.

### Bài 9 — Worst-case

Vì sao truy vấn vùng trên R-tree vẫn có thể tốn O(n)?

**Đáp án:** Nhiều MBR anh em có thể chồng lấn với query, buộc thuật toán thăm gần như mọi nhánh dù cây có chiều cao logarit.

### Bài 10 — Xóa

Khi xóa làm một nút không phải gốc còn ít hơn m mục, thao tác condense tree làm gì?

**Đáp án:** Loại nút underfull khỏi cha, thu thập các mục còn lại để chèn lại từ gốc, cập nhật MBR và có thể rút gọn gốc.

### Bài 11 — R-tree và R*-tree

R*-tree thường tối ưu thêm những tiêu chí nào ngoài mức tăng diện tích?

**Đáp án:** Overlap, margin và area; một số thao tác còn dùng forced reinsertion để cải thiện nhóm.

### Bài 12 — Chọn cấu trúc

Một bản đồ có hàng triệu đa giác, cần truy vấn vùng thường xuyên và dữ liệu thay đổi theo thời gian. Vì sao R-tree là lựa chọn hợp lý, và bước nào còn cần sau khi truy vấn?

**Đáp án:** R-tree nhóm các MBR để cắt tỉa vùng không liên quan và hỗ trợ cập nhật động. Sau khi lấy ứng viên có MBR giao query, cần kiểm tra giao nhau chính xác trên hình học gốc để loại false positive.

---

**Ghi nhớ:** R-tree nhóm đối tượng không gian bằng MBR và tổ chức các nhóm thành cây nhiều nhánh cân bằng. Khi chèn, chọn nhánh có mức tăng diện tích nhỏ; khi nút đầy, split thành hai nhóm và cập nhật MBR lên cha. Truy vấn chỉ đi vào các nhánh có MBR giao vùng tìm kiếm, nhưng MBR anh em có thể chồng lấn nên một truy vấn phải duyệt nhiều nhánh; worst-case vẫn có thể O(n). MBR là bộ lọc ứng viên, không thay thế phép kiểm tra hình học chính xác. Chất lượng nhóm, overlap, margin, fanout và workload quyết định hiệu năng thực tế.
