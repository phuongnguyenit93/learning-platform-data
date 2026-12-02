# Cây, rừng và các đặc trưng tương đương

## 1. Kết nối đủ dùng và không có đường vòng

Trong một mạng liên kết, ta có thể muốn mọi đối tượng kết nối được với nhau nhưng không giữ những cạnh tạo đường vòng dư thừa. Cấu trúc toán học của một mạng như vậy là **cây**.

Nếu cho phép mạng gồm nhiều nhóm tách biệt nhưng vẫn không có chu trình trong từng nhóm, ta có **rừng**.

Cây xuất hiện trong biểu diễn cấu trúc phân cấp, cây tìm kiếm của thuật toán duyệt và các mạng kết nối tối thiểu theo số cạnh. Trong chương **Cây**, bài học này tập trung vào định nghĩa và những đặc trưng tương đương: liên thông không chu trình, đường đi duy nhất, số cạnh bằng số đỉnh trừ 1, và tính chất thêm hoặc xóa cạnh.

Những đặc trưng đó là công cụ chứng minh. Trong nền tảng toán học cho khoa học máy tính, chúng cho phép chọn điều kiện dễ kiểm tra nhất thay vì luôn phải quay về định nghĩa ban đầu.

## 2. Phạm vi và các khái niệm cần dùng

Ta xét đồ thị vô hướng đơn hữu hạn \(G=(V,E)\), không có khuyên hoặc cạnh song song. Đặt:

\[
n=|V|,\qquad m=|E|.
\]

Các thuật ngữ:

- **Đường đi đơn:** một dãy đỉnh liên tiếp có cạnh nối, trong đó không lặp đỉnh.
- **Chu trình đơn:** một đường khép kín có ít nhất ba cạnh, không lặp đỉnh ngoài đỉnh đầu cũng là đỉnh cuối.
- **Liên thông:** giữa mọi cặp đỉnh khác nhau có ít nhất một đường đi.
- **Thành phần liên thông:** một nhóm đỉnh tối đại có thể nối được với nhau bằng đường đi.

Trong bài này, đồ thị liên thông được dùng với ít nhất một đỉnh. Đồ thị rỗng không có đỉnh sẽ được xem là một rừng, không phải một cây.

Khi nói “đường đi duy nhất”, ta luôn nói đến đường đi đơn. Nếu cho phép đi qua một cạnh rồi quay lại nhiều lần, ngay cả một cây cũng có thể có nhiều cách đi giữa hai đỉnh.

## 3. Định nghĩa cây và rừng

Một **cây** là đồ thị vô hướng liên thông và không chứa chu trình:

\[
\boxed{T\text{ là cây}
\Longleftrightarrow
T\text{ liên thông và không có chu trình}.}
\]

Một **rừng** là đồ thị vô hướng không chứa chu trình, không bắt buộc liên thông:

\[
\boxed{F\text{ là rừng}\Longleftrightarrow F\text{ không có chu trình}.}
\]

Mỗi thành phần liên thông của một rừng là một cây. Ngược lại, hợp rời của các cây là một rừng.

### Các trường hợp nhỏ

- Một đỉnh không có cạnh là một cây.
- Hai đỉnh với một cạnh nối chúng là một cây.
- Hai đỉnh không có cạnh tạo một rừng gồm hai cây một đỉnh.
- Tam giác không phải cây và cũng không phải rừng vì có chu trình.
- Đồ thị không có đỉnh, không có cạnh là rừng rỗng, có 0 thành phần.

Số đỉnh bằng 1 không cần một cạnh để “tự kết nối”. Khi xét cùng một đỉnh, đường đi độ dài 0 đã đủ cho các lập luận về tính liên thông.

## 4. Ví dụ một cây và một rừng

Xét:

\[
V=\{A,B,C,D,E,F\},
\]

\[
E=\{AB,AC,BD,BE,CF\}.
\]

Trong cách viết này, \(AB\) là cạnh vô hướng \(\{A,B\}\).

```mermaid
graph TD
    A --- B
    A --- C
    B --- D
    B --- E
    C --- F
```

Mọi đỉnh đều nối được với nhau và không có chu trình, nên đây là cây. Nó có sáu đỉnh và năm cạnh.

Nếu xóa cạnh \(AC\), ta được hai thành phần:

\[
\{A,B,D,E\},\qquad\{C,F\}.
\]

Mỗi thành phần vẫn không có chu trình, nên kết quả là một rừng gồm hai cây, có sáu đỉnh và bốn cạnh.

Cách đặt \(A\) ở trên cùng chỉ là hình vẽ. Một cây vô hướng chưa có đỉnh gốc được chọn sẵn; gốc là thông tin bổ sung khi ta muốn diễn giải quan hệ cha–con.

## 5. Đặc trưng đường đi duy nhất

Với đồ thị không rỗng:

\[
\boxed{G\text{ là cây}
\Longleftrightarrow
\text{giữa mọi cặp đỉnh khác nhau có đúng một đường đi đơn}.}
\]

### Từ cây suy ra đường đi duy nhất

Tính liên thông bảo đảm có ít nhất một đường đi giữa hai đỉnh \(u,v\).

Giả sử có hai đường đi đơn khác nhau. Đi từ \(u\) dọc hai đường, chọn nơi chúng bắt đầu tách ra và nơi đầu tiên chúng gặp lại. Hai đoạn giữa hai điểm đó tạo thành một chu trình, mâu thuẫn với định nghĩa cây.

Vậy đường đi là duy nhất.

### Từ đường đi duy nhất suy ra cây

Có đường đi giữa mọi cặp đỉnh nên đồ thị liên thông. Nếu có chu trình, chọn hai đỉnh khác nhau trên chu trình. Đi theo hai chiều quanh chu trình cho hai đường đi đơn khác nhau giữa chúng, mâu thuẫn với tính duy nhất.

Do đó đồ thị không có chu trình và là cây.

### Ý nghĩa

Trong cây, không có lựa chọn tuyến đường đơn thay thế giữa hai đỉnh. Đây vừa là sự đơn giản về cấu trúc, vừa là dấu hiệu thiếu dự phòng nếu cây được dùng làm mô hình mạng liên lạc.

## 6. Cây có ít nhất hai lá khi có từ hai đỉnh

Trong cây vô hướng, gọi đỉnh bậc 1 là **lá**. Cây có \(n\ge2\) luôn có ít nhất hai lá.

### Chứng minh bằng đường đi dài nhất

Vì cây hữu hạn, tồn tại một đường đi đơn dài nhất:

\[
v_0,v_1,\ldots,v_k.
\]

Xét đầu mút \(v_0\). Nó đã kề \(v_1\). Nếu còn kề một đỉnh khác \(w\):

- Nếu \(w\) không nằm trên đường, có thể thêm \(w\) vào đầu để tạo đường dài hơn.
- Nếu \(w\) nằm trên đường và khác \(v_1\), cạnh đó cùng một đoạn đường đã có sẽ tạo chu trình.

Cả hai đều không thể, nên \(\deg(v_0)=1\). Lập luận tương tự cho \(v_k\). Hai đầu mút khác nhau là hai lá.

Cây một đỉnh có đỉnh duy nhất bậc 0, nên không thuộc phát biểu này. Với cây có gốc, thuật ngữ lá thường được định nghĩa là đỉnh không có con và có thể xử lý cây một đỉnh khác đi; cần giữ rõ quy ước đang dùng.

## 7. Số cạnh của cây

Mọi cây hữu hạn có \(n\ge1\) đỉnh đều có:

\[
\boxed{m=n-1.}
\]

### Chứng minh quy nạp theo số đỉnh

**Cơ sở.** Với \(n=1\), cây không có cạnh, nên \(m=0=n-1\).

**Bước quy nạp.** Giả sử kết quả đúng với cây \(n-1\) đỉnh. Xét cây \(n\ge2\) đỉnh. Theo tính chất vừa chứng minh, chọn một lá \(v\).

Xóa \(v\) và cạnh duy nhất nối nó với cây:

- Không thể tạo chu trình mới.
- Các đỉnh còn lại vẫn liên thông, vì một đường đi đơn giữa hai đỉnh khác không cần đi qua lá làm đỉnh trung gian.

Vậy còn một cây \(n-1\) đỉnh. Theo giả thiết quy nạp, nó có \(n-2\) cạnh. Thêm lại một cạnh đã xóa cho cây ban đầu:

\[
m=(n-2)+1=n-1.
\]

Đây là ví dụ điển hình của chứng minh quy nạp cấu trúc: bỏ một thành phần đơn giản, dùng kết quả trên cấu trúc nhỏ hơn rồi khôi phục lại.

## 8. Công thức cạnh của rừng

Cho rừng có \(n\) đỉnh và \(c\) thành phần liên thông. Nếu thành phần thứ \(i\) có \(n_i\) đỉnh, nó là một cây nên có \(n_i-1\) cạnh.

Cộng trên mọi thành phần:

\[
m=\sum_{i=1}^{c}(n_i-1)
=\sum_{i=1}^{c}n_i-c.
\]

Do đó:

\[
\boxed{m=n-c.}
\]

Ví dụ, rừng sáu đỉnh và hai thành phần có \(m=6-2=4\) cạnh.

Công thức đúng cả với rừng rỗng: \(n=m=c=0\). Đỉnh cô lập là một thành phần một đỉnh, đóng góp \(1-1=0\) cạnh.

Không được dùng \(m=n-c\) cho đồ thị tùy ý có chu trình. Chẳng hạn, một tam giác có \(n=3,c=1,m=3\), trong khi \(n-c=2\).

## 9. Hai đặc trưng theo số cạnh

Với đồ thị hữu hạn không rỗng, các điều kiện sau đều tương đương với việc là cây:

\[
\boxed{G\text{ liên thông và }m=n-1,}
\]

\[
\boxed{G\text{ không có chu trình và }m=n-1.}
\]

### Liên thông và có \(n-1\) cạnh

Một đồ thị liên thông luôn có thể bỏ dần các cạnh nằm trên chu trình mà vẫn giữ liên thông. Vì số cạnh hữu hạn, quá trình dừng ở một cây trên cùng tập đỉnh. Cây đó có \(n-1\) cạnh.

Nếu đồ thị ban đầu cũng chỉ có \(n-1\) cạnh, không thể đã bỏ cạnh nào. Vậy đồ thị ban đầu đã là cây.

Lập luận cũng cho thấy mọi đồ thị liên thông có ít nhất \(n-1\) cạnh.

### Không chu trình và có \(n-1\) cạnh

Đồ thị không chu trình là rừng. Dùng \(m=n-c\):

\[
n-1=n-c\Longrightarrow c=1.
\]

Vậy đồ thị liên thông và là cây.

### Chỉ có \(m=n-1\) thì chưa đủ

Một tam giác cộng một đỉnh cô lập có \(n=4,m=3=n-1\), nhưng không liên thông và vẫn có chu trình. Vì vậy điều kiện số cạnh phải đi kèm liên thông hoặc không chu trình.

## 10. Xóa cạnh: cây là liên thông tối thiểu

Nếu xóa một cạnh bất kỳ của cây, đồ thị sẽ không còn liên thông. Mọi cạnh của cây đều là **cạnh cầu**.

Thật vậy, nếu cạnh \(uv\) bị xóa mà \(u,v\) vẫn nối được bằng một đường khác, đường đó cộng cạnh \(uv\) tạo chu trình trong cây ban đầu, mâu thuẫn.

Sau khi xóa một cạnh, kết quả là rừng với \(n\) đỉnh và \(n-2\) cạnh. Từ \(m=n-c\), số thành phần là 2.

Ngược lại, nếu một đồ thị liên thông và xóa bất kỳ cạnh nào cũng làm mất liên thông, nó không thể có chu trình: cạnh trên chu trình có thể bị xóa mà hai đầu vẫn nối được. Do đó:

\[
\boxed{G\text{ là cây}
\Longleftrightarrow
G\text{ liên thông và mọi cạnh đều là cầu}.}
\]

Ta nói cây là **liên thông tối thiểu theo phép xóa cạnh**. “Tối thiểu” ở đây nghĩa là không thể bỏ thêm cạnh mà vẫn giữ liên thông, chưa nói gì về tổng trọng số.

Một rừng không liên thông cũng có mọi cạnh là cầu, nên không được bỏ điều kiện liên thông trong đặc trưng trên.

## 11. Thêm cạnh: cây là không chu trình tối đại

Giả sử thêm vào cây một cạnh mới \(uv\) giữa hai đỉnh trước đó không kề nhau.

Trong cây có duy nhất một đường đi đơn từ \(u\) đến \(v\). Đường này cộng cạnh mới tạo một chu trình. Chu trình đó là duy nhất, vì mọi chu trình trong đồ thị mới phải chứa cạnh mới, và phần còn lại phải là đường đi duy nhất từ \(u\) đến \(v\) trong cây.

Do đó:

\[
\boxed{\text{Thêm một cạnh mới vào cây tạo đúng một chu trình}.}
\]

Ngược lại, giả sử đồ thị không có chu trình và thêm bất kỳ cạnh còn thiếu nào cũng tạo chu trình. Nếu đồ thị có hai thành phần khác nhau, chọn một đỉnh ở mỗi thành phần rồi thêm cạnh giữa chúng. Cạnh đó chỉ nối hai thành phần, không tạo chu trình, mâu thuẫn.

Vì vậy đồ thị phải liên thông và là cây. Ta có:

\[
\boxed{G\text{ là cây}
\Longleftrightarrow
G\text{ không chu trình và thêm mọi cạnh còn thiếu đều tạo chu trình}.}
\]

Đây là tính **không chu trình tối đại theo phép thêm cạnh**, trên tập đỉnh đã cố định. Với cây một đỉnh, không có cạnh đơn nào còn thiếu để thêm; điều kiện về mọi cạnh còn thiếu đúng theo quy ước mệnh đề phổ quát trên tập rỗng.

## 12. Bảng các đặc trưng tương đương

Với đồ thị vô hướng đơn hữu hạn có \(n\ge1\), các điều kiện sau tương đương:

| Điều kiện | Góc nhìn |
|---|---|
| Liên thông và không chu trình | Định nghĩa cây |
| Giữa mọi cặp đỉnh khác nhau có đúng một đường đi đơn | Tính duy nhất của kết nối |
| Liên thông và có \(n-1\) cạnh | Kết nối với số cạnh vừa đủ |
| Không chu trình và có \(n-1\) cạnh | Rừng chỉ có một thành phần |
| Liên thông và mọi cạnh đều là cầu | Xóa cạnh nào cũng làm mất kết nối |
| Không chu trình và thêm mọi cạnh còn thiếu đều tạo chu trình | Không thể tăng cạnh mà vẫn giữ không chu trình |

Khi chứng minh một đồ thị là cây, chỉ cần xác minh trọn vẹn một điều kiện trong bảng. Không cần chứng minh lại tất cả các điều kiện nếu các tương đương đã được thiết lập.

Tuy nhiên, không được lấy một phần của điều kiện, như chỉ đếm \(n-1\) cạnh, rồi kết luận.

## 13. Cây khung và số cạnh cần bỏ để được rừng

Một **cây khung** của đồ thị liên thông là một đồ thị con có cùng tập đỉnh và là cây. Sự tồn tại đã được giải thích bằng cách xóa dần cạnh trên chu trình.

Với một đồ thị có \(c\) thành phần, chọn một cây khung trong mỗi thành phần. Hợp của chúng là một rừng khung, có:

\[
n-c
\]

cạnh. Vì vậy số cạnh phải bỏ để thu được rừng khung này là:

\[
\boxed{m-n+c.}
\]

Số này không âm và bằng 0 khi và chỉ khi đồ thị ban đầu đã là rừng.

Nó không phải số tất cả chu trình đơn của đồ thị: nhiều chu trình có thể dùng chung cạnh. Nó đếm số cạnh thừa so với một rừng khung, hay số cạnh phải bỏ khi giữ nguyên các thành phần liên thông và làm mất mọi chu trình.

### Trao đổi cạnh trong cây

Nếu thêm một cạnh vào cây, ta được đúng một chu trình. Bỏ một cạnh bất kỳ trên chu trình đó sẽ khôi phục một cây trên cùng tập đỉnh. Tính chất này là cơ sở cho nhiều lập luận về việc thay đổi cây khung mà vẫn duy trì kết nối.

## 14. Một công thức liên quan đến số lá

Với cây có \(n\ge2\), mọi đỉnh có bậc ít nhất 1. Gọi \(L\) là số lá. Từ bổ đề bắt tay:

\[
\sum_v\deg(v)=2(n-1),
\]

suy ra:

\[
\sum_v(\deg(v)-2)=-2.
\]

Đỉnh bậc 1 đóng góp \(-1\), đỉnh bậc 2 đóng góp 0. Vì vậy:

\[
-L+\sum_{\deg(v)\ge3}(\deg(v)-2)=-2,
\]

hay:

\[
\boxed{L=2+\sum_{\deg(v)\ge3}(\deg(v)-2).}
\]

Công thức cho thấy các đỉnh phân nhánh bậc lớn phải được bù bằng thêm lá. Trong cây ví dụ, chỉ \(B\) có bậc 3, nên có \(L=2+(3-2)=3\) lá: \(D,E,F\).

Đây cũng là một cách khác nhìn thấy mọi cây từ hai đỉnh trở lên có ít nhất hai lá.

## 15. Kiểm tra cây trong chương trình

Với đồ thị vô hướng đơn không rỗng, có thể dùng đặc trưng:

\[
\text{liên thông và }m=n-1.
\]

Một cách kiểm tra:

```text
if number of vertices is 0:
    return NOT_A_TREE

if number of edges is not number of vertices - 1:
    return NOT_A_TREE

run a graph traversal from one vertex
if every vertex is visited:
    return TREE
else:
    return NOT_A_TREE
```

Không cần thêm một vòng kiểm tra chu trình nếu đã xác minh đúng cả liên thông và số cạnh, vì định lý tương đương bảo đảm điều đó.

Với danh sách kề, phép duyệt tốn \(O(n+m)\) thời gian và \(O(n)\) bộ nhớ phụ. Cần đếm cạnh theo mô hình: một cạnh vô hướng thường xuất hiện trong hai danh sách kề nhưng chỉ là một cạnh.

Đỉnh cô lập vẫn phải được đưa vào tập đỉnh. Nếu bỏ sót các đỉnh ấy, phép kiểm tra có thể kết luận sai rằng toàn bộ đồ thị liên thông.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Phân biệt đúng |
|---|---|
| Không có chu trình là cây | Có thể chỉ là rừng không liên thông |
| Liên thông là cây | Có thể vẫn có chu trình |
| Có \(n-1\) cạnh là cây | Cần thêm liên thông hoặc không chu trình |
| Mọi cạnh là cầu là đủ | Còn phải có liên thông |
| Cây luôn có gốc | Cây có gốc là cấu trúc bổ sung một đỉnh được chọn |
| Mỗi đỉnh của cây có tối đa hai nhánh | Đó là một loại ràng buộc riêng; cây tổng quát không có giới hạn ấy |
| Đồ thị có hướng không chu trình luôn là cây | Một DAG có thể có nhiều đường giữa hai đỉnh và chu trình khi bỏ hướng |
| Đường đi duy nhất nghĩa là mọi cách di chuyển đều duy nhất | Phải nói đường đi đơn, không cho phép quay lại tùy ý |

Ví dụ một DAG có các cạnh \(A\to B,A\to C,B\to D,C\to D\) không có chu trình có hướng, nhưng có hai đường từ \(A\) đến \(D\). Nếu bỏ hướng, các cạnh tạo một chu trình bốn đỉnh. Vì vậy không thể đồng nhất DAG với cây vô hướng.

## 17. Bài tập tự kiểm tra

### Bài 1 — Cây hay rừng?

Một đồ thị không chu trình có chín đỉnh và sáu cạnh. Có bao nhiêu thành phần liên thông? Có phải cây không?

**Lời giải.** Vì là rừng:

\[
c=n-m=9-6=3.
\]

Nó không phải cây vì có ba thành phần.

### Bài 2 — Dùng số cạnh để kết luận

Một đồ thị vô hướng đơn liên thông có bảy đỉnh và sáu cạnh. Chứng minh nó là cây.

**Lời giải.** Có \(m=n-1\) và liên thông, nên là cây theo đặc trưng tương đương.

### Bài 3 — Tìm phản ví dụ

Cho một ví dụ đồ thị có \(n-1\) cạnh nhưng không là cây.

**Lời giải.** Tam giác cộng một đỉnh cô lập có bốn đỉnh, ba cạnh, nhưng vừa có chu trình vừa không liên thông.

### Bài 4 — Thêm và xóa cạnh

Thêm một cạnh còn thiếu vào cây rồi xóa một cạnh trên chu trình vừa tạo. Kết quả có phải cây không?

**Lời giải.** Có. Thêm cạnh tạo đúng một chu trình; xóa một cạnh trên chu trình giữ liên thông và loại bỏ chu trình duy nhất. Kết quả là cây.

### Bài 5 — Đếm lá

Một cây có ba đỉnh bậc 3, một đỉnh bậc 4, các đỉnh còn lại có bậc 1 hoặc 2. Có bao nhiêu lá?

**Lời giải.**

\[
L=2+3(3-2)+(4-2)=7.
\]

Các đặc trưng của cây diễn đạt cùng một cấu trúc từ những góc nhìn khác nhau: kết nối, chu trình, đường đi và số cạnh. Chọn đúng góc nhìn giúp một chứng minh dài trở thành một lập luận ngắn, đồng thời làm rõ điều kiện mà chương trình cần kiểm tra.