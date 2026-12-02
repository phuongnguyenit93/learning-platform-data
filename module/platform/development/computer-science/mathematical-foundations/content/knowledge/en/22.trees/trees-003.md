# Tính duy nhất của đường đi trong cây

## 1. Một tuyến kết nối đơn giữa hai đỉnh

Trong đồ thị tổng quát, hai đỉnh có thể được nối bởi nhiều tuyến khác nhau. Trong một cây, tình huống đơn giản hơn:

> Giữa hai đỉnh bất kỳ có đúng một đường đi đơn.

Tính chất này giải thích nhiều hành vi của cây: mỗi cạnh đều quan trọng đối với kết nối, quan hệ cha–con được xác định rõ sau khi chọn gốc, và việc tìm một tuyến giữa hai đỉnh không cần lựa chọn giữa nhiều đường đi đơn.

Trong chương **Cây**, bài học này chứng minh tính duy nhất từ định nghĩa liên thông và không chu trình, đồng thời chứng minh chiều ngược lại. Đây là một ví dụ về việc kết nối định nghĩa đồ thị với suy luận logic, chứng minh phản chứng và phân tích thuật toán trong nền tảng toán học cho khoa học máy tính.

Ta xét các cây vô hướng đơn hữu hạn. Một cây là đồ thị không rỗng, liên thông và không chứa chu trình.

## 2. Cần nói rõ loại đường đang xét

Cho một dãy đỉnh:

\[
v_0,v_1,\ldots,v_k
\]

sao cho mỗi cặp đỉnh liên tiếp có cạnh nối.

Trong bài này dùng các quy ước:

- **Bước đi** (*walk*): có thể lặp đỉnh và lặp cạnh.
- **Vệt đi** (*trail*): không lặp cạnh, nhưng có thể lặp đỉnh.
- **Đường đi đơn** (*simple path*): không lặp đỉnh.

Độ dài của dãy là số cạnh \(k\), không phải số đỉnh \(k+1\).

Khi nói ngắn gọn “đường đi trong cây” ở các phát biểu về tính duy nhất, ta hiểu là đường đi đơn.

### Vì sao không nói mọi bước đi đều duy nhất?

Ngay cả cây chỉ có một cạnh \(A-B\), từ \(A\) đến \(B\) có các bước đi:

\[
A,B,
\]

\[
A,B,A,B,
\]

\[
A,B,A,B,A,B,
\]

và còn nhiều bước đi khác. Chỉ bước đi đầu tiên là đường đi đơn.

Bước đi khép kín \(A,B,A\) không phải một chu trình đơn của đồ thị vô hướng đơn, vì nó dùng cùng cạnh hai lần. Sự tồn tại của bước đi quay lại như vậy không mâu thuẫn với việc cây không chứa chu trình.

## 3. Phát biểu định lý

Cho cây \(T=(V,E)\). Với mọi hai đỉnh khác nhau \(u,v\in V\):

\[
\boxed{\text{Có đúng một đường đi đơn từ }u\text{ đến }v.}
\]

Một phát biểu “đúng một” gồm hai phần:

1. **Tồn tại:** có ít nhất một đường đi.
2. **Duy nhất:** không thể có hai đường đi khác nhau.

Hai phần đến từ hai điều kiện khác nhau trong định nghĩa cây:

- Liên thông cho sự tồn tại.
- Không chu trình cho sự duy nhất.

Với cùng một đỉnh \(u=v\), ta dùng đường đi độ dài 0 chỉ gồm đỉnh đó. Cây một đỉnh vì vậy vẫn phù hợp với cách diễn giải chung.

## 4. Chứng minh: liên thông cho tồn tại

Vì cây liên thông, giữa hai đỉnh \(u,v\) có một cách đi theo các cạnh.

Nếu cách đi đang xét lặp một đỉnh, có thể xóa đoạn nằm giữa hai lần xuất hiện của đỉnh đó. Việc xóa giữ nguyên điểm đầu và điểm cuối, đồng thời giảm số cạnh đã đi.

Lặp lại hữu hạn lần sẽ thu được một đường đi không lặp đỉnh. Vì vậy giữa \(u,v\) có ít nhất một đường đi đơn.

Trong định nghĩa liên thông thường dùng trực tiếp đường đi đơn, bước rút gọn này đã được bao hàm. Nó cũng cho thấy vì sao cách diễn đạt bằng “nối được qua một bước đi” dẫn đến cùng tính chất liên thông.

## 5. Chứng minh: hai đường khác nhau sẽ tạo chu trình

Giả sử có hai đường đi đơn khác nhau \(P,Q\) từ \(u\) đến \(v\).

Đi từ \(u\), hai đường có thể cùng đi qua một đoạn đầu. Vì chúng khác nhau, có một đỉnh chung \(a\) nơi hai tuyến bắt đầu tách ra. Đi theo một nhánh cho đến khi gặp lại đường kia; chọn lần gặp đầu tiên sau khi tách, gọi là \(b\).

Ta có hai đoạn đường khác nhau từ \(a\) đến \(b\), với phần bên trong không chung đỉnh. Ghép một đoạn với chiều ngược của đoạn kia tạo thành một chu trình đơn.

Nhưng cây không có chu trình. Mâu thuẫn chứng tỏ không thể tồn tại hai đường đi đơn khác nhau.

Kết hợp với sự tồn tại:

\[
\boxed{\text{Giữa hai đỉnh của cây có đúng một đường đi đơn}.}
\]

Lập luận thực chất cho thấy: trong một đồ thị không chu trình, giữa hai đỉnh có **nhiều nhất** một đường đi đơn. Tính liên thông mới nâng “nhiều nhất một” thành “đúng một”.

## 6. Chiều ngược lại: tính duy nhất đặc trưng cho cây

Giả sử đồ thị vô hướng đơn không rỗng có đúng một đường đi đơn giữa mọi cặp đỉnh khác nhau.

- Có đường đi giữa mọi cặp đỉnh, nên đồ thị liên thông.
- Nếu có chu trình, chọn hai đỉnh khác nhau trên chu trình. Đi theo hai chiều quanh chu trình sẽ cho hai đường đi đơn khác nhau giữa chúng, trái giả thiết.

Vì vậy đồ thị không chứa chu trình và là cây.

Ta có đặc trưng tương đương:

\[
\boxed{
G\text{ là cây}
\Longleftrightarrow
\text{mọi cặp đỉnh khác nhau được nối bởi đúng một đường đi đơn}.
}
\]

Đối với rừng, phát biểu tương ứng là:

\[
\boxed{G\text{ là rừng}
\Longleftrightarrow
\text{mỗi cặp đỉnh khác nhau có nhiều nhất một đường đi đơn}.}
\]

Hai đỉnh trong cùng thành phần của rừng có đúng một đường đi; hai đỉnh khác thành phần không có đường đi nào.

## 7. Ví dụ đọc đường đi duy nhất

Xét cây:

\[
V=\{A,B,C,D,E,F,G\},
\]

\[
E=\{AB,AC,BD,BE,CF,FG\}.
\]

```mermaid
graph TD
    A --- B
    A --- C
    B --- D
    B --- E
    C --- F
    F --- G
```

Một số đường đi:

| Hai đỉnh | Đường đi đơn duy nhất | Độ dài |
|---|---|---:|
| \(D,E\) | \(D-B-E\) | 2 |
| \(D,G\) | \(D-B-A-C-F-G\) | 5 |
| \(B,F\) | \(B-A-C-F\) | 3 |
| \(A,G\) | \(A-C-F-G\) | 3 |

Không thể đi từ \(D\) đến \(G\) qua \(E\) bằng một đường đi đơn: nếu rẽ từ \(B\) sang \(E\), muốn tiếp tục đến \(G\) phải quay lại \(B\), làm lặp đỉnh.

Việc hình vẽ đặt các nhánh ở vị trí nào không ảnh hưởng các đường đi này. Chúng được xác định bởi tập cạnh.

## 8. Xóa một cạnh: mọi đường qua hai phía đều bị chặn

Lấy cạnh \(e=\{u,v\}\) của cây. Đường đi đơn từ \(u\) đến \(v\) chính là cạnh đó. Nếu xóa \(e\), không thể còn một đường khác giữa \(u,v\), vì đường ấy đã tồn tại trong cây ban đầu và phá tính duy nhất.

Do đó mọi cạnh của cây là cạnh cầu.

Thực tế, xóa một cạnh chia cây thành đúng hai thành phần:

- Những đỉnh nối được với \(u\) sau khi xóa cạnh.
- Những đỉnh nối được với \(v\) sau khi xóa cạnh.

Mỗi đỉnh ban đầu thuộc một trong hai nhóm, vì đường đi từ đỉnh đó đến một đầu cạnh sẽ nằm về một phía của cạnh bị cắt. Hai nhóm không thể nối với nhau sau khi xóa cạnh.

Nếu \(x\) ở nhóm thứ nhất và \(y\) ở nhóm thứ hai, đường đi duy nhất từ \(x\) đến \(y\) trong cây ban đầu bắt buộc sử dụng \(e\).

### Ý nghĩa với mô hình mạng

Một cây có kết nối nhưng không có tuyến đơn dự phòng. Mất một liên kết làm tách mạng thành hai phần. Nếu bài toán cần khả năng tiếp tục liên lạc sau khi một liên kết hỏng, phải có thêm cấu trúc ngoài một cây thuần túy.

## 9. Thêm một cạnh tạo đúng một chu trình

Giả sử \(u,v\) chưa kề nhau trong cây. Thêm cạnh mới \(uv\).

Trong cây đã có đường đi đơn duy nhất \(P(u,v)\). Đường đó cộng cạnh mới tạo một chu trình.

Không thể có một chu trình khác:

- Mọi chu trình mới phải dùng cạnh \(uv\), vì trước đó cây không có chu trình.
- Bỏ cạnh \(uv\) khỏi một chu trình như vậy sẽ để lại một đường đi đơn từ \(u\) đến \(v\) trong cây cũ.
- Đường đó chỉ có thể là \(P(u,v)\), do tính duy nhất.

Vậy:

\[
\boxed{T+uv\text{ có đúng một chu trình}.}
\]

Nếu bỏ một cạnh trên chu trình vừa tạo, ta lại thu được một cây. Đây là một cách thay đổi liên kết mà vẫn giữ kết nối và số cạnh của cây.

## 10. Chọn gốc: cha của mỗi đỉnh được xác định duy nhất

Chọn một đỉnh \(r\) làm gốc. Với mỗi đỉnh \(v\ne r\), đường đi duy nhất từ \(r\) đến \(v\) có một đỉnh đứng ngay trước \(v\). Gọi đỉnh ấy là \(parent(v)\).

Tính duy nhất của đường đi bảo đảm \(parent(v)\) được xác định rõ, không có hai lựa chọn cha khác nhau.

**Độ sâu** của \(v\) là số cạnh từ gốc đến \(v\):

\[
\boxed{depth(v)=d(r,v).}
\]

Với cây ví dụ và gốc \(A\):

| Đỉnh | Cha | Độ sâu |
|---|---|---:|
| \(A\) | Không có | 0 |
| \(B\) | \(A\) | 1 |
| \(C\) | \(A\) | 1 |
| \(D\) | \(B\) | 2 |
| \(E\) | \(B\) | 2 |
| \(F\) | \(C\) | 2 |
| \(G\) | \(F\) | 3 |

Đổi gốc có thể đổi quan hệ cha–con và độ sâu, nhưng không đổi đường đi vô hướng duy nhất giữa hai đỉnh.

## 11. Hai đường từ gốc có chung một đoạn đầu

Xét đường đi từ gốc \(r\) đến \(u\) và từ \(r\) đến \(v\). Chúng không thể tách ra rồi gặp lại ở một đỉnh sau đó: hai đoạn từ nơi tách đến nơi gặp lại sẽ tạo hai đường khác nhau và một chu trình.

Vì vậy phần chung của hai đường là một đoạn bắt đầu từ gốc. Gọi đỉnh cuối đoạn chung là \(w\). Đây là **tổ tiên chung gần nhất** của \(u,v\), thường ký hiệu:

\[
w=\operatorname{LCA}(u,v).
\]

Đường đi duy nhất giữa \(u,v\) đi từ \(u\) ngược lên \(w\), rồi đi từ \(w\) xuống \(v\). Do đó:

\[
\boxed{d(u,v)=depth(u)+depth(v)-2depth(w).}
\]

Ví dụ:

- \(\operatorname{LCA}(D,E)=B\), nên \(d(D,E)=2+2-2\cdot1=2\).
- \(\operatorname{LCA}(E,G)=A\), nên \(d(E,G)=2+3-2\cdot0=5\).

Công thức này không đòi hỏi hai đỉnh ở cùng độ sâu. Nếu một đỉnh là tổ tiên của đỉnh kia, tổ tiên chung gần nhất chính là đỉnh đó.

## 12. Nối hai đường đi chưa chắc được một đường đi đơn

Biết đường duy nhất từ \(u\) đến \(v\) và từ \(v\) đến \(w\), ta có thể nối chúng thành một bước đi từ \(u\) đến \(w\). Nhưng kết quả có thể lặp đỉnh.

Trong ví dụ:

\[
P(D,E)=D-B-E,
\]

\[
P(E,G)=E-B-A-C-F-G.
\]

Nối lại được:

\[
D-B-E-B-A-C-F-G,
\]

lặp \(B\), nên không phải đường đi đơn. Sau khi bỏ đoạn đi vòng \(B-E-B\), còn:

\[
D-B-A-C-F-G.
\]

Với khoảng cách tính theo số cạnh:

\[
d(u,w)\le d(u,v)+d(v,w).
\]

Trong cây, dấu bằng xảy ra khi và chỉ khi \(v\) nằm trên đường đi duy nhất từ \(u\) đến \(w\). Nếu \(v\) nằm trên một nhánh rẽ, đi qua \(v\) buộc phải quay lại, làm tổng độ dài lớn hơn.

Ở ví dụ, \(d(D,G)=5\), còn \(d(D,E)+d(E,G)=2+5=7\).

## 13. Quan hệ với đường đi ngắn nhất

Trong cây không trọng số, đường đi đơn duy nhất tự động là đường đi ngắn nhất giữa hai đỉnh.

Mọi bước đi có lặp đỉnh có thể được rút gọn bằng cách bỏ các đoạn khép kín. Mỗi lần bỏ làm giảm số cạnh, và cuối cùng thu được đường đi đơn duy nhất. Vì vậy không thể có một bước đi ngắn hơn đường đó.

Hệ quả thuật toán: sau khi đã biết đầu vào là cây, một phép duyệt theo chiều sâu tìm được đường đơn giữa hai đỉnh cũng đã tìm được đường ngắn nhất theo số cạnh. Trong đồ thị tổng quát, một đường tìm được bằng duyệt sâu không nhất thiết là đường ngắn nhất.

### Khi cạnh có trọng số

Đường đi đơn vẫn duy nhất, nên tổng trọng số trên đường ấy được xác định rõ. Nếu mọi trọng số không âm, bỏ các đoạn đi vòng không làm tăng tổng chi phí, nên đường đơn là một phương án có chi phí nhỏ nhất trong các bước đi.

Nếu có cạnh trọng số 0, có thể chèn một đoạn đi rồi quay lại qua cạnh đó mà không tăng chi phí; khi ấy bước đi tối ưu chưa chắc duy nhất, dù đường đi đơn vẫn duy nhất.

Nếu cho phép trọng số âm và cho phép lặp cạnh trong bước đi, bài toán có thể không có chi phí nhỏ nhất. Một cạnh vô hướng trọng số âm có thể bị đi qua rồi quay lại nhiều lần, làm chi phí giảm không giới hạn.

Vì vậy cần nói rõ đang tối ưu trên các đường đi đơn hay trên mọi bước đi, và có giả thiết nào về dấu trọng số.

## 14. Tìm và khôi phục đường đi trong chương trình

Một cách đơn giản là duyệt từ \(s\), lưu cha của mỗi đỉnh khi gặp lần đầu:

```text
mark every vertex unvisited
parent of every vertex = NONE
mark s visited
put s into a queue or stack

while the queue or stack is not empty:
    take a vertex u
    if u == t:
        stop the search
    for each neighbor v of u:
        if v is unvisited:
            mark v visited
            parent[v] = u
            insert v

path = empty list
current = t
while current is not NONE:
    append current to path
    current = parent[current]
reverse path
```

Giả sử \(s,t\) đều thuộc cây, phép duyệt chắc chắn gặp \(t\). Khi khôi phục từ \(t\), chuỗi cha quay về \(s\), rồi đảo ngược cho đường từ \(s\) đến \(t\).

Đánh dấu ngay khi đưa đỉnh vào cấu trúc chờ giúp mỗi đỉnh chỉ được thêm một lần. Có thể dùng hàng đợi hoặc ngăn xếp: trong cây, đường đơn cuối cùng đều giống nhau vì không có đường đơn thay thế.

Với cây \(n\) đỉnh có \(n-1\) cạnh, phép duyệt dùng \(O(n)\) thời gian và \(O(n)\) bộ nhớ phụ trong trường hợp xấu nhất. Việc xuất đường dài \(k\) cạnh cần \(O(k+1)\) phần tử kết quả.

Nếu áp dụng quy trình này cho đồ thị chưa được xác minh là cây, nó chỉ tìm một đường theo phép duyệt. Sự tồn tại của đường được tìm không tự chứng minh rằng không còn đường khác.

## 15. Một số hệ quả và giới hạn cần nhớ

| Phát biểu | Kết luận |
|---|---|
| Đồ thị liên thông và không chu trình | Mỗi cặp đỉnh có đúng một đường đi đơn |
| Đồ thị không chu trình nhưng không liên thông | Mỗi cặp có nhiều nhất một đường đi đơn |
| Có hai đường đi đơn khác nhau giữa một cặp đỉnh | Đồ thị chứa chu trình |
| Có đúng một đường giữa một cặp đỉnh cụ thể | Chưa đủ kết luận toàn bộ đồ thị là cây |
| Tìm được một đường bằng thuật toán | Chưa đủ chứng minh đường ấy duy nhất nếu chưa biết đầu vào là cây |
| Có nhiều bước đi do đi rồi quay lại | Không mâu thuẫn với tính duy nhất của đường đi đơn |

Ví dụ, một đồ thị có thể chứa tam giác ở một phần và một nhánh treo ở phần khác. Cặp đỉnh nằm trên nhánh có thể có đường đi đơn duy nhất, nhưng toàn bộ đồ thị vẫn có chu trình. Đặc trưng của cây yêu cầu điều kiện đúng với **mọi cặp đỉnh**, không chỉ một cặp đã chọn.

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt đường và bước đi

Trong cây \(A-B-C\), dãy \(A-B-C-B-C\) có phải đường đi đơn từ \(A\) đến \(C\) không?

**Lời giải.** Không. Nó lặp \(B,C\) và lặp cạnh \(BC\). Đây là một bước đi. Đường đi đơn duy nhất là \(A-B-C\).

### Bài 2 — Hai đường và chu trình

Trong một đồ thị có hai đường đi đơn \(A-B-D\) và \(A-C-D\), với bốn đỉnh khác nhau. Đồ thị có thể là cây không?

**Lời giải.** Không. Hai đường tạo chu trình \(A-B-D-C-A\), trái điều kiện không chu trình của cây.

### Bài 3 — Rừng

Một rừng có hai thành phần liên thông. Hai đỉnh ở hai thành phần khác nhau có bao nhiêu đường đi đơn nối chúng?

**Lời giải.** Không có đường nào. Hai đỉnh trong cùng một thành phần mới có đúng một đường đi đơn.

### Bài 4 — Khoảng cách qua tổ tiên chung

Trong cây có gốc, \(depth(u)=5\), \(depth(v)=4\), và tổ tiên chung gần nhất của chúng có độ sâu 2. Tính khoảng cách theo số cạnh.

**Lời giải.**

\[
d(u,v)=5+4-2\cdot2=5.
\]

### Bài 5 — Cạnh bắt buộc đi qua

Xóa cạnh \(e\) của cây làm hai nhóm đỉnh \(L,R\) tách rời. Với \(u\in L,v\in R\), đường đi trong cây ban đầu có bắt buộc chứa \(e\) không?

**Lời giải.** Có. Nếu có đường không dùng \(e\), đường ấy vẫn tồn tại sau khi xóa cạnh và nối hai nhóm, mâu thuẫn với việc chúng là hai thành phần khác nhau.

Tính duy nhất của đường đi là hệ quả đồng thời của liên thông và không chu trình. Khi áp dụng nó, cần giữ rõ phạm vi “đường đi đơn”, lượng từ “mọi cặp đỉnh” và các giả thiết về trọng số nếu bài toán còn liên quan đến tối ưu chi phí.