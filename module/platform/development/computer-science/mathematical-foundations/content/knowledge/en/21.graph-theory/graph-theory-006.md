# Đẳng cấu đồ thị và các tính chất được bảo toàn

## 1. Khi hai cách đặt tên mô tả cùng một cấu trúc

Hai đồ thị có thể được vẽ khác nhau và dùng tên đỉnh khác nhau nhưng vẫn có cùng cách nối các đỉnh. Ta muốn phân biệt thông tin thuộc về cấu trúc với thông tin chỉ thuộc cách trình bày.

Ví dụ:

\[
G:\quad A-B-C-D
\]

và:

\[
H:\quad1-3-4-2
\]

đều là một chuỗi bốn đỉnh, dù tên và thứ tự số không giống nhau. Phép đổi tên:

\[
A\mapsto1,\quad B\mapsto3,\quad C\mapsto4,\quad D\mapsto2
\]

biến các cạnh của đồ thị thứ nhất thành đúng các cạnh của đồ thị thứ hai.

Khái niệm **đẳng cấu đồ thị** diễn đạt chính xác việc hai đồ thị có cùng cấu trúc sau một phép đổi tên đỉnh. Trong chương **Lý thuyết đồ thị**, chủ đề này liên kết song ánh, quan hệ tương đương và chứng minh bằng các tính chất được bảo toàn. Nó cũng giúp hiểu vì sao hình vẽ, thứ tự lưu trữ hoặc mã định danh không phải lúc nào cũng là bản chất của dữ liệu quan hệ.

## 2. Định nghĩa đẳng cấu cho đồ thị vô hướng đơn

Xét hai đồ thị vô hướng đơn hữu hạn:

\[
G=(V_G,E_G),\qquad H=(V_H,E_H).
\]

Một **đẳng cấu** từ \(G\) đến \(H\) là một song ánh:

\[
f:V_G\longrightarrow V_H
\]

thỏa mãn với mọi cặp đỉnh khác nhau \(u,v\in V_G\):

\[
\boxed{\{u,v\}\in E_G
\quad\Longleftrightarrow\quad
\{f(u),f(v)\}\in E_H.}
\]

Nếu có một ánh xạ như vậy, viết:

\[
\boxed{G\cong H.}
\]

Định nghĩa có hai yêu cầu độc lập:

1. **Song ánh trên đỉnh:** mỗi đỉnh nguồn có đúng một ảnh, các ảnh không trùng nhau và phủ hết tập đỉnh đích.
2. **Bảo toàn quan hệ cạnh theo cả hai chiều:** hai đỉnh kề nhau khi và chỉ khi hai ảnh của chúng kề nhau.

Điều kiện “khi và chỉ khi” cũng bảo toàn các cặp **không kề nhau**. Đẳng cấu không được làm mất cạnh hoặc tạo thêm cạnh giữa những đỉnh đã ghép tương ứng.

## 3. Bằng nhau và đẳng cấu là hai phát biểu khác nhau

Hai đồ thị bằng nhau khi chúng có đúng cùng tập đỉnh và cùng tập cạnh. Trong khi đó, hai đồ thị đẳng cấu được phép dùng tập tên đỉnh khác nhau.

Ví dụ:

\[
V_G=\{A,B\},\quad E_G=\{\{A,B\}\},
\]

\[
V_H=\{1,2\},\quad E_H=\{\{1,2\}\}.
\]

Ta có \(G\cong H\), nhưng không có \(G=H\) theo nghĩa bằng nhau của hai cặp tập hợp.

Tương tự, thay đổi vị trí vẽ của các đỉnh không làm thay đổi đồ thị có nhãn. Đổi tên đỉnh có thể tạo một đồ thị khác về tập hợp nhưng đẳng cấu về cấu trúc.

Trong ứng dụng, cần xác định những tên hay thuộc tính nào được phép thay đổi. Nếu mã tài khoản hoặc loại công việc là thông tin bắt buộc phải giữ nguyên, không thể bỏ qua chúng chỉ vì đang dùng khái niệm đẳng cấu của đồ thị không nhãn.

## 4. Chứng minh hai đồ thị đẳng cấu bằng ánh xạ cụ thể

Xét:

\[
V_G=\{A,B,C,D\},\quad
E_G=\{\{A,B\},\{B,C\},\{C,D\}\},
\]

\[
V_H=\{1,2,3,4\},\quad
E_H=\{\{1,3\},\{3,4\},\{4,2\}\}.
\]

Đề xuất ánh xạ:

| Đỉnh của \(G\) | Ảnh trong \(H\) |
|---|---|
| \(A\) | 1 |
| \(B\) | 3 |
| \(C\) | 4 |
| \(D\) | 2 |

### Bước 1: kiểm tra song ánh

Bốn ảnh là \(1,3,4,2\), đôi một khác nhau và bao phủ \(V_H\). Do đó \(f\) là song ánh.

### Bước 2: kiểm tra cạnh

Các cạnh biến đổi như sau:

\[
\{A,B\}\mapsto\{1,3\},
\]

\[
\{B,C\}\mapsto\{3,4\},
\]

\[
\{C,D\}\mapsto\{4,2\}.
\]

Tập các ảnh cạnh đúng bằng \(E_H\). Kết hợp với tính song ánh trên đỉnh, điều này cho thấy mọi cặp kề và không kề được bảo toàn. Vậy \(f\) là đẳng cấu và \(G\cong H\).

Chỉ vẽ hai hình trông giống nhau chưa phải một chứng minh đầy đủ. Bảng ánh xạ và việc đối chiếu cạnh giúp lập luận trở nên rõ ràng, có thể kiểm tra được.

## 5. Vì sao phải bảo toàn cả cạnh lẫn không cạnh?

Xét một đường ba đỉnh:

\[
E_G=\{\{A,B\},\{B,C\}\}
\]

và một tam giác:

\[
E_H=\{\{1,2\},\{2,3\},\{1,3\}\}.
\]

Ánh xạ \(A\mapsto1,B\mapsto2,C\mapsto3\) là song ánh và đưa mọi cạnh của \(G\) thành cạnh của \(H\). Nhưng \(A,C\) không kề nhau, còn 1 và 3 lại kề nhau.

Vì vậy ánh xạ không phải đẳng cấu. Đồ thị đích có thêm cạnh mà phép đổi tên không thể giải thích.

Đẳng cấu đòi hỏi cấu trúc cạnh tương ứng chính xác, không chỉ đòi hỏi “các cạnh nguồn vẫn là cạnh”.

## 6. Bất biến đồ thị là gì?

Một tính chất hoặc đại lượng là **bất biến đối với đẳng cấu** nếu hai đồ thị đẳng cấu luôn có cùng giá trị hay cùng tính chất đó.

Ví dụ, nếu \(G\cong H\), hai đồ thị phải có cùng số đỉnh. Do đó số đỉnh là một bất biến.

Cách sử dụng quan trọng là mệnh đề phản đảo:

\[
G\cong H\Longrightarrow I(G)=I(H)
\]

suy ra:

\[
\boxed{I(G)\ne I(H)\Longrightarrow G\not\cong H.}
\]

Một bất biến khác nhau đủ để chứng minh không đẳng cấu. Nhưng hai giá trị bất biến bằng nhau nói chung chưa đủ để chứng minh đẳng cấu.

### Các bất biến thường dùng

| Bất biến | Vì sao được bảo toàn |
|---|---|
| Số đỉnh | Có song ánh trên các đỉnh |
| Số cạnh | Ánh xạ tạo song ánh trên các cạnh |
| Dãy bậc đã sắp xếp | Các láng giềng tương ứng một-một |
| Số đỉnh cô lập, số đỉnh từng bậc | Là thông tin suy ra từ dãy bậc |
| Số thành phần liên thông và kích thước từng thành phần | Các chuỗi cạnh nối đỉnh được chuyển qua ánh xạ |
| Số tam giác | Bộ ba tạo tam giác tương ứng một-một |
| Có phải đồ thị hai phía hay không | Một cách chia hai phía được chuyển qua ánh xạ |
| Số chu trình đơn của từng độ dài | Chu trình được chuyển thành chu trình cùng độ dài |

Các tính chất như vị trí trái–phải trên hình, màu trang trí không thuộc mô hình hoặc thứ tự đỉnh trong mảng lưu trữ không phải thông tin cấu trúc cần được giữ trong đẳng cấu thông thường.

## 7. Chứng minh bảo toàn bậc bằng tập láng giềng

Giả sử \(f\) là đẳng cấu từ \(G\) đến \(H\). Với một đỉnh \(v\in V_G\), ta có:

\[
\boxed{f(N_G(v))=N_H(f(v)).}
\]

Thật vậy:

- Nếu \(u\in N_G(v)\), thì \(\{u,v\}\in E_G\), nên \(\{f(u),f(v)\}\in E_H\).
- Ngược lại, nếu \(w\in N_H(f(v))\), vì \(f\) toàn ánh nên \(w=f(u)\) với một \(u\). Điều kiện bảo toàn cạnh theo chiều ngược cho \(u\in N_G(v)\).

Vì \(f\) đơn ánh, phép hạn chế của nó trên tập láng giềng là song ánh. Do đó:

\[
\boxed{\deg_G(v)=\deg_H(f(v)).}
\]

Khi tìm đẳng cấu, một đỉnh bậc 3 chỉ có thể được ghép với đỉnh bậc 3. Nếu trong mỗi đồ thị có duy nhất một đỉnh bậc 3, hai đỉnh đó buộc phải tương ứng với nhau.

Tuy nhiên, chọn các ảnh có cùng bậc mới chỉ là điều kiện cần; vẫn phải kiểm tra quan hệ giữa những đỉnh đã chọn.

## 8. Cùng dãy bậc vẫn có thể không đẳng cấu

### Ví dụ 1: một vòng sáu đỉnh và hai tam giác rời nhau

Đồ thị \(G\) là chu trình sáu đỉnh. Đồ thị \(H\) gồm hai tam giác không nối với nhau.

Cả hai đều có:

- Sáu đỉnh.
- Sáu cạnh.
- Dãy bậc \((2,2,2,2,2,2)\).

Nhưng \(G\) liên thông, còn \(H\) có hai thành phần liên thông. Do đó:

\[
G\not\cong H.
\]

Đây là phản ví dụ cho phát biểu “cùng dãy bậc thì đẳng cấu”.

### Ví dụ 2: cùng liên thông, cùng bậc, vẫn khác cấu trúc

Xét đồ thị hai phía đầy đủ \(K_{3,3}\): có hai tập đỉnh, mỗi tập ba đỉnh, và mọi cạnh nối một đỉnh phía này với một đỉnh phía kia. Đồ thị có sáu đỉnh, chín cạnh và mọi đỉnh bậc 3. Nó không có tam giác, vì mỗi cạnh chuyển từ một phía sang phía còn lại.

Xét tiếp đồ thị lăng trụ tam giác: hai tam giác \(abc\) và \(xyz\), thêm các cạnh \(ax,by,cz\). Đồ thị này cũng có sáu đỉnh, chín cạnh, mọi đỉnh bậc 3 và liên thông. Nhưng nó có tam giác.

Vậy hai đồ thị không đẳng cấu. Số đỉnh, số cạnh, dãy bậc và tính liên thông đều trùng nhau nhưng chưa đủ để kết luận.

Một danh sách ngắn các bất biến thường giúp loại ứng viên, chứ không tự thay thế được chứng minh bằng ánh xạ.

## 9. Đường đi, liên thông và khoảng cách được bảo toàn

Nếu:

\[
v_0,v_1,\ldots,v_k
\]

là một đường đi trong \(G\), các cặp liên tiếp đều là cạnh và các đỉnh không lặp. Vì \(f\) bảo toàn cạnh và đơn ánh:

\[
f(v_0),f(v_1),\ldots,f(v_k)
\]

là một đường đi cùng độ dài trong \(H\).

Do đó hai đỉnh nối được với nhau trong \(G\) khi và chỉ khi hai ảnh nối được với nhau trong \(H\). Các thành phần liên thông tương ứng một-một và giữ nguyên kích thước.

Với các đỉnh có thể nối được, khoảng cách là độ dài đường đi ngắn nhất. Mọi đường đi được chuyển thành đường đi cùng độ dài, nên:

\[
d_H(f(u),f(v))\le d_G(u,v).
\]

Áp dụng lập luận tương tự cho \(f^{-1}\) cho bất đẳng thức ngược. Vì vậy:

\[
\boxed{d_H(f(u),f(v))=d_G(u,v).}
\]

Ở đây độ dài là số cạnh của đường đi trong đồ thị không trọng số. Nếu khoảng cách được tính bằng trọng số, cần dùng đẳng cấu bảo toàn các trọng số tương ứng.

## 10. Đẳng cấu là một quan hệ tương đương

Quan hệ \(\cong\) có ba tính chất:

### Phản xạ

Ánh xạ đồng nhất trên tập đỉnh bảo toàn mọi cạnh, nên:

\[
G\cong G.
\]

### Đối xứng

Nếu \(f:G\to H\) là đẳng cấu, hàm ngược \(f^{-1}:H\to G\) cũng bảo toàn quan hệ cạnh. Vì vậy:

\[
G\cong H\Longrightarrow H\cong G.
\]

### Bắc cầu

Nếu \(f:G\to H\) và \(g:H\to K\) là các đẳng cấu, hợp thành \(g\circ f\) là song ánh bảo toàn cạnh. Do đó:

\[
G\cong H,\ H\cong K\Longrightarrow G\cong K.
\]

Vì vậy đẳng cấu chia các đồ thị thành những lớp tương đương. Khi nói đến một dạng cấu trúc “không xét tên đỉnh”, ta đang nói đến một lớp đẳng cấu.

## 11. Ma trận kề và phép đổi thứ tự đỉnh

Ma trận kề phụ thuộc vào thứ tự dùng để liệt kê các đỉnh. Hai đồ thị đẳng cấu không nhất thiết có ma trận kề giống hệt nhau trong hai thứ tự bất kỳ.

Nếu đánh số đỉnh \(G\) là \(v_1,\ldots,v_n\) và đỉnh \(H\) là \(w_1,\ldots,w_n\), một đẳng cấu xác định hoán vị \(\sigma\) sao cho:

\[
f(v_i)=w_{\sigma(i)}.
\]

Khi đó các ma trận kề \(A,B\) thỏa:

\[
\boxed{A_{ij}=B_{\sigma(i),\sigma(j)}\quad\text{với mọi }i,j.}
\]

Nói cách khác, cần hoán vị **đồng thời hàng và cột theo cùng một cách**. Chỉ đổi hàng hoặc đổi hàng và cột theo hai hoán vị không tương ứng thường không biểu diễn một phép đổi tên đỉnh.

Điều kiện này là phiên bản ma trận của việc bảo toàn cả cạnh lẫn không cạnh.

## 12. Cách tìm một đẳng cấu trong trường hợp nhỏ

Một quy trình thực tế là:

1. So sánh số đỉnh và số cạnh.
2. So sánh dãy bậc, số thành phần liên thông và các bất biến dễ tính khác.
3. Ghép trước những đỉnh có đặc điểm duy nhất, chẳng hạn bậc xuất hiện đúng một lần.
4. Với mỗi đỉnh còn lại, chỉ xét các đỉnh đích có đặc điểm phù hợp.
5. Mỗi lần thêm một cặp tương ứng, kiểm tra quan hệ kề và không kề với mọi đỉnh đã ghép.
6. Nếu ghép được toàn bộ đỉnh, kiểm tra lại ánh xạ và kết luận.

Có thể làm mạnh hơn bước lọc bằng cách so sánh dãy bậc của các láng giềng. Một đỉnh có láng giềng mang các bậc \(1,2,3\) không thể tương ứng với một đỉnh có các láng giềng mang bậc \(2,2,2\).

Các phép lọc bảo toàn tính đúng vì đẳng cấu phải giữ những đặc điểm ấy. Tuy nhiên, chúng không bảo đảm luôn xác định duy nhất ảnh của mỗi đỉnh.

### Tìm kiếm quay lui ở mức ý tưởng

```text
search(partial mapping f):
    if every source vertex has an image:
        return f

    choose an unmapped source vertex u
    for each unused target vertex v with compatible degree:
        if adjacency and non-adjacency match
           between u and all already mapped vertices:
            extend f with u -> v
            search the extended mapping
            undo the extension if it fails

    report failure for this branch
```

Nếu hai đồ thị có \(n\) đỉnh, cách thử mọi song ánh có thể xét \(n!\) hoán vị. Với ma trận kề, kiểm tra trực tiếp một song ánh dùng \(O(n^2)\) phép đối chiếu, cho cách làm thô có giới hạn \(O(n!n^2)\).

Đây là mô tả của phương pháp vét cạn đơn giản, không phải khẳng định mọi thuật toán kiểm tra đẳng cấu đều cần thời gian như vậy. Các bất biến và việc loại sớm nhánh sai có thể giảm đáng kể công việc trên nhiều đầu vào.

## 13. Tự đẳng cấu: đối xứng bên trong một đồ thị

Một **tự đẳng cấu** là đẳng cấu từ đồ thị \(G\) đến chính nó:

\[
f:V_G\to V_G.
\]

Ánh xạ đồng nhất luôn là tự đẳng cấu. Một tự đẳng cấu khác đồng nhất thể hiện một đối xứng của cấu trúc.

Với đường bốn đỉnh \(A-B-C-D\), phép đảo:

\[
A\leftrightarrow D,\qquad B\leftrightarrow C
\]

là tự đẳng cấu. Nó đổi hai đầu đường và đổi hai đỉnh giữa, nhưng giữ nguyên quan hệ cạnh.

Đường này có đúng hai tự đẳng cấu: đồng nhất và đảo chiều. Thật vậy, ảnh của một đầu đường phải là một trong hai đầu đường; khi chọn ảnh đó, các đỉnh tiếp theo bị xác định bởi thứ tự kề trên đường.

Không phải mọi hoán vị đỉnh đều là tự đẳng cấu. Ví dụ, chỉ đổi \(A\) và \(B\) trong đường trên sẽ làm thay đổi quan hệ kề với \(C\).

## 14. Mở rộng khi đồ thị có thêm thông tin

### Đồ thị có hướng

Đẳng cấu phải giữ chiều:

\[
(u,v)\in E_G
\quad\Longleftrightarrow\quad
(f(u),f(v))\in E_H.
\]

Do đó bậc vào và bậc ra của từng đỉnh tương ứng phải được bảo toàn. Một đỉnh có hai cạnh đi ra không thể được ghép tùy ý với một đỉnh chỉ có hai cạnh đi vào.

Đảo toàn bộ mũi tên không tự động tạo đồ thị đẳng cấu với đồ thị ban đầu.

### Đồ thị có trọng số hoặc nhãn loại

Nếu trọng số là một phần của cấu trúc cần so sánh, các cạnh tương ứng phải có cùng trọng số. Nếu đỉnh mang loại, chẳng hạn “người dùng” và “tài liệu”, ánh xạ phải giữ loại khi mô hình yêu cầu điều đó.

Hai đồ thị có thể đẳng cấu sau khi bỏ trọng số nhưng không đẳng cấu theo nghĩa bảo toàn trọng số.

### Khuyên và cạnh song song

Đẳng cấu phải giữ các khuyên và số lượng cạnh giữa từng cặp đỉnh. Chỉ kiểm tra “có ít nhất một cạnh hay không” sẽ làm mất thông tin về bội cạnh.

Phải nêu rõ loại cấu trúc nào được giữ lại trước khi so sánh. Định nghĩa cho đồ thị vô hướng đơn ở đầu bài là trường hợp cơ bản, không tự bao quát mọi thuộc tính dữ liệu bổ sung.

## 15. Những lỗi suy luận thường gặp

| Lỗi | Cách sửa |
|---|---|
| Hai hình vẽ trông khác nhau nên không đẳng cấu | So sánh quan hệ cạnh, không so sánh vị trí hình học |
| Cùng số đỉnh và cạnh nên đẳng cấu | Đây mới là các điều kiện cần |
| Cùng dãy bậc nên đẳng cấu | Dùng phản ví dụ hoặc tiếp tục kiểm tra cấu trúc |
| Ghép đỉnh theo bậc rồi dừng | Kiểm tra toàn bộ cạnh và không cạnh |
| Đưa mọi cạnh nguồn sang cạnh đích là đủ | Cần bảo toàn theo cả hai chiều và có song ánh |
| Tìm được một ánh xạ sai rồi kết luận không đẳng cấu | Có thể tồn tại ánh xạ khác; cần bất biến khác nhau hoặc loại hết ứng viên |
| Bỏ hướng, trọng số hoặc loại đỉnh mà không nói rõ | Công bố chính xác những thông tin được phép bỏ qua |

## 16. Bài tập tự kiểm tra

### Bài 1 — Viết ánh xạ

Cho \(G\) có cạnh \(AB,BC,CA\), và \(H\) có cạnh \(12,23,31\). Tìm một đẳng cấu.

**Lời giải.** Chọn \(A\mapsto1,B\mapsto2,C\mapsto3\). Đây là song ánh và biến ba cạnh của tam giác nguồn thành đúng ba cạnh đích.

### Bài 2 — Bác bỏ bằng dãy bậc

Một đồ thị bốn đỉnh có dãy bậc \((3,1,1,1)\), một đồ thị khác có dãy bậc \((2,2,1,1)\). Chúng có thể đẳng cấu không?

**Lời giải.** Không. Dãy bậc là bất biến và hai dãy khác nhau, dù cả hai đồ thị đều có ba cạnh.

### Bài 3 — Cùng bậc chưa đủ

Vì sao chu trình sáu đỉnh không đẳng cấu với hai tam giác rời nhau?

**Lời giải.** Cả hai đều có sáu đỉnh bậc 2, nhưng một đồ thị có một thành phần liên thông, đồ thị kia có hai thành phần. Số thành phần được bảo toàn bởi đẳng cấu.

### Bài 4 — Cạnh có hướng

Đồ thị thứ nhất có hai cạnh \(A\to B,A\to C\); đồ thị thứ hai có hai cạnh \(Y\to X,Z\to X\). Có đẳng cấu có hướng không?

**Lời giải.** Không. Đồ thị thứ nhất có một đỉnh bậc ra 2, còn đồ thị thứ hai không có đỉnh bậc ra 2. Bỏ hướng thì cả hai là cùng dạng đường ba đỉnh, nhưng đó là một bài toán so sánh khác.

### Bài 5 — Quan hệ tương đương

Nếu đã có đẳng cấu \(f:G\to H\) và \(g:H\to K\), hãy nêu đẳng cấu từ \(G\) đến \(K\).

**Lời giải.** Dùng hợp thành \(g\circ f\). Hợp thành hai song ánh là song ánh, và việc bảo toàn cạnh đi qua hai bước nên vẫn đúng.

Để chứng minh hai đồ thị đẳng cấu, một ánh xạ đúng là bằng chứng cụ thể. Để chứng minh không đẳng cấu, chỉ cần một tính chất cấu trúc được bảo toàn nhưng có giá trị khác nhau. Giữ rõ hai hướng lập luận này giúp tránh dùng các điều kiện cần như thể chúng đã là điều kiện đủ.