# Điểm khớp, cạnh cầu và tính bền vững của kết nối

Một mạng có thể đang liên thông nhưng vẫn rất dễ bị chia cắt. Hai cụm máy chủ có nhiều kết nối nội bộ vẫn phụ thuộc hoàn toàn vào một đường truyền duy nhất giữa chúng. Ngược lại, thêm nhiều đường truyền vào cùng một thiết bị trung gian có thể loại bỏ cạnh yếu nhưng vẫn giữ nguyên một thiết bị có khả năng làm tê liệt toàn mạng khi hỏng.

Trong chương **Đường đi và mạng**, bài học này dùng đồ thị để phân biệt hai loại điểm yếu đó: **điểm khớp** mô hình hóa đỉnh dễ gây chia cắt, còn **cạnh cầu** mô hình hóa cạnh dễ gây chia cắt. Qua định nghĩa, chứng minh và thuật toán duyệt sâu, ta kết nối lập luận toán học với phân tích tính đúng đắn và chi phí của thuật toán.

## 1. Mô hình và giả thiết

Xét đồ thị vô hướng hữu hạn \(G=(V,E)\). Trừ khi nêu khác, đồ thị không có khuyên và không có cạnh song song.

- Đỉnh có thể biểu diễn bộ định tuyến, trạm điện, thành phố hoặc một thành phần phần mềm.
- Cạnh biểu diễn một kết nối hai chiều.
- Một đường đi tồn tại giữa hai đỉnh nghĩa là có thể truyền qua các cạnh để đi từ đỉnh này đến đỉnh kia.
- Thành phần liên thông là một tập đỉnh liên thông cực đại.

Ký hiệu \(c(G)\) là số thành phần liên thông của \(G\). Với đồ thị rỗng, quy ước \(c(G)=0\).

Có hai phép xóa khác nhau:

| Phép toán | Những gì bị xóa | Những gì còn lại |
|---|---|---|
| \(G-e\), với \(e\in E\) | Chỉ cạnh \(e\) | Tất cả các đỉnh và các cạnh khác |
| \(G-v\), với \(v\in V\) | Đỉnh \(v\) và mọi cạnh kề với \(v\) | Các đỉnh khác cùng các cạnh không kề \(v\) |

Phép xóa mô hình hóa một sự cố. Đây là mô hình cấu trúc: nó trả lời mạng còn đường đi hay không, chưa xét băng thông, độ trễ hoặc xác suất sự cố.

## 2. Cạnh cầu: một kết nối không có đường thay thế

Cạnh \(e\) là **cạnh cầu** nếu xóa nó làm tăng số thành phần liên thông:

\[
 c(G-e)>c(G).
\]

Nếu \(G\) liên thông thì xóa một cạnh cầu làm đồ thị thành đúng hai thành phần. Định nghĩa bằng số thành phần vẫn dùng được khi đồ thị ban đầu đã không liên thông.

### 2.1. Đặc trưng bằng đường đi và chu trình

Với cạnh \(e=\{u,v\}\), ba phát biểu sau tương đương:

1. \(e\) là cạnh cầu.
2. Trong \(G-e\), không còn đường đi từ \(u\) đến \(v\).
3. \(e\) không thuộc bất kỳ chu trình nào.

**Chứng minh.** Nếu còn một đường đi từ \(u\) đến \(v\) sau khi xóa \(e\), mọi lần dùng \(e\) trong một đường đi cũ có thể được thay bằng đường đi đó. Phép thay thế có thể tạo ra một hành trình lặp đỉnh; bỏ các đoạn lặp sẽ thu được đường đi. Vì vậy, xóa \(e\) không làm mất khả năng liên thông nào giữa các đỉnh còn lại.

Mặt khác, nếu không còn đường đi giữa hai đầu mút thì thành phần chứa chúng bị tách ra, nên \(e\) là cầu. Cuối cùng, một đường đi thay thế từ \(u\) đến \(v\), ghép với cạnh \(e\), tạo thành chu trình; ngược lại, phần còn lại của một chu trình chứa \(e\) chính là đường thay thế. \(\square\)

Đặc trưng này cho một cách nhận biết trực quan: **cạnh nằm trên chu trình có đường vòng; cạnh cầu thì không**.

### 2.2. Ví dụ nhỏ

- Trong một cây có ít nhất hai đỉnh, mọi cạnh đều là cạnh cầu. Giữa hai đỉnh bất kỳ của cây chỉ có một đường đi đơn.
- Trong chu trình \(C_n\), với \(n\ge 3\), không cạnh nào là cầu. Xóa một cạnh chỉ biến chu trình thành một đường đi.
- Cạnh nối đỉnh bậc một với mạng là cầu. Xóa nó làm đỉnh đó bị cô lập.
- Một cạnh có trọng số lớn, lưu lượng lớn hoặc nằm trên đường ngắn nhất chưa chắc là cầu. Cầu được quyết định bởi sự tồn tại của đường thay thế.

## 3. Điểm khớp: một đỉnh có thể chia cắt mạng

Đỉnh \(v\) là **điểm khớp**, còn gọi là đỉnh cắt, nếu:

\[
 c(G-v)>c(G).
\]

Điều cần xét là sự liên thông **giữa các đỉnh còn sống**. Việc chính đỉnh bị hỏng không còn truy cập được là hệ quả hiển nhiên của phép xóa, chưa đủ để kết luận nó là điểm khớp.

### 3.1. Các trường hợp cần phân biệt

- Trong đường đi \(A-B-C\), \(B\) là điểm khớp. Xóa \(B\) tách \(A\) và \(C\).
- Trong cây có ít nhất hai đỉnh, một đỉnh là điểm khớp khi và chỉ khi bậc của nó ít nhất là hai.
- Đỉnh lá không là điểm khớp: xóa lá không chia phần còn lại của thành phần đang chứa nó.
- Đỉnh cô lập không là điểm khớp: xóa nó làm số thành phần giảm một.
- Trong đồ thị chỉ có cạnh \(A-B\), cạnh này là cầu nhưng cả hai đầu mút đều không là điểm khớp.

Vì thế, mệnh đề “hai đầu mút của mọi cạnh cầu đều là điểm khớp” là sai. Với một cạnh cầu \(\{u,v\}\), đầu mút \(u\) là điểm khớp nếu phía chứa \(u\) sau khi xóa cạnh còn có ít nhất một đỉnh khác. Trong đồ thị đơn, điều đó tương đương với \(\deg(u)\ge 2\).

### 3.2. Không có cầu vẫn có thể có điểm khớp

Xét hai tam giác dùng chung đúng một đỉnh \(X\):

```text
A ----- B
 \     /
   \ X
   /   \
 C ----- D
```

Các cạnh là \(AB,AX,BX,CD,CX,DX\). Mỗi cạnh nằm trên một tam giác nên không có cầu. Tuy nhiên, xóa \(X\) tách \(\{A,B\}\) khỏi \(\{C,D\}\), nên \(X\) là điểm khớp.

Ví dụ này cho thấy dự phòng đường truyền không tự động tạo ra dự phòng thiết bị.

## 4. Một mạng minh họa xuyên suốt

Xét đồ thị có các cạnh:

\[
E=\{AB,BC,CA,CD,DE,EF,FD,EG\}.
\]

```mermaid
flowchart LR
    A --- B
    B --- C
    C --- A
    C --- D
    D --- E
    E --- F
    F --- D
    E --- G
```

Đồ thị gồm tam giác \(A,B,C\), tam giác \(D,E,F\), cạnh nối \(C-D\) và nhánh \(E-G\).

| Đối tượng bị xóa | Các thành phần sau khi xóa | Kết luận |
|---|---|---|
| Cạnh \(C-D\) | \(\{A,B,C\}\), \(\{D,E,F,G\}\) | Cạnh cầu |
| Cạnh \(E-G\) | \(\{A,B,C,D,E,F\}\), \(\{G\}\) | Cạnh cầu |
| Cạnh \(A-B\) | Tất cả đỉnh vẫn liên thông | Không là cầu |
| Đỉnh \(C\) | \(\{A,B\}\), \(\{D,E,F,G\}\) | Điểm khớp |
| Đỉnh \(D\) | \(\{A,B,C\}\), \(\{E,F,G\}\) | Điểm khớp |
| Đỉnh \(E\) | \(\{A,B,C,D,F\}\), \(\{G\}\) | Điểm khớp |
| Đỉnh \(G\) | \(\{A,B,C,D,E,F\}\) | Không là điểm khớp |

Kết quả cần tìm là:

\[
\text{Cầu}=\{CD,EG\},\qquad
\text{Điểm khớp}=\{C,D,E\}.
\]

## 5. Từ thử xóa đến thuật toán tuyến tính

### 5.1. Cách trực tiếp

Ta có thể đếm \(c(G)\) bằng DFS hoặc BFS, sau đó lần lượt:

1. Xóa thử từng cạnh, đếm lại thành phần và so sánh với \(c(G)\).
2. Xóa thử từng đỉnh cùng các cạnh kề, đếm lại và so sánh.

Với biểu diễn danh sách kề, một lần duyệt tốn \(O(|V|+|E|)\). Tổng chi phí tìm cầu theo cách này là \(O(|E|(|V|+|E|))\); tìm điểm khớp là \(O(|V|(|V|+|E|))\).

Cách này dễ hiểu nhưng lặp lại phần lớn công việc. Một DFS duy nhất trên mỗi thành phần liên thông có thể xác định đồng thời tất cả cầu và điểm khớp bằng hai đại lượng: thời điểm khám phá và giá trị `low`.

### 5.2. Cây DFS và cạnh ngược

DFS tạo ra một rừng cây nếu đồ thị không liên thông:

- **Cạnh cây** là cạnh dùng để khám phá một đỉnh chưa thăm.
- **Cạnh ngược** nối một đỉnh với tổ tiên đã thăm trong cây DFS, ngoài chính cạnh cây đi tới cha.

Trong DFS của đồ thị vô hướng, một cạnh không thuộc cây nối hai đỉnh có quan hệ tổ tiên–hậu duệ. Nếu tồn tại một cạnh nối hai nhánh DFS khác nhau thì nhánh được duyệt trước đã khám phá đỉnh ở nhánh kia; chúng sẽ không trở thành hai nhánh riêng. Tính chất này là cơ sở để suy luận về các cây con.

Đặt `tin[u]` là số thứ tự khi DFS lần đầu vào đỉnh \(u\).

Đặt `low[u]` là thời điểm khám phá nhỏ nhất đạt được bằng cách bắt đầu ở \(u\), đi xuống qua không hoặc nhiều cạnh cây trong cây con của \(u\), rồi dùng nhiều nhất một cạnh ngược đi tới tổ tiên. Cho phép không dùng cạnh ngược, nên luôn có:

\[
\operatorname{low}[u]\le \operatorname{tin}[u].
\]

Cách tính:

- Khởi tạo `low[u] = tin[u]`.
- Với cạnh ngược từ \(u\) đến đỉnh đã thăm \(w\), cập nhật bằng `tin[w]`.
- Sau khi duyệt xong một đỉnh con \(v\), cập nhật bằng `low[v]`.

Về mặt công thức:

\[
\operatorname{low}[u]=\min\left(
\operatorname{tin}[u],
\{\operatorname{tin}[w] : (u,w)\text{ là cạnh ngược tới tổ tiên}\},
\{\operatorname{low}[v] : v\text{ là con DFS của }u\}
\right).
\]

`low` mô tả khả năng đi vòng khỏi một cây con theo cấu trúc DFS. Nó không phải khoảng cách, tổng trọng số hay thời điểm nhỏ nhất của mọi đỉnh có thể tới bằng một đường đi tùy ý.

## 6. Điều kiện nhận biết và lý do đúng

### 6.1. Điều kiện cạnh cầu

Với cạnh cây \((u,v)\), trong đó \(u\) là cha của \(v\):

\[
(u,v)\text{ là cầu}
\iff
\operatorname{low}[v]>\operatorname{tin}[u].
\]

Nếu `low[v] > tin[u]`, không đỉnh nào trong cây con của \(v\) có cạnh ngược đến \(u\) hoặc tổ tiên của \(u\). Khi bỏ cạnh cây \((u,v)\), cây con này không còn đường nối với phần bên ngoài, nên cạnh đó là cầu.

Nếu `low[v] <= tin[u]`, tồn tại một cạnh ngược từ cây con của \(v\) tới \(u\) hoặc tổ tiên của \(u\). Cạnh ngược cùng đường trong cây tạo một đường vòng qua \((u,v)\); cạnh đó không là cầu.

Chỉ cần kiểm tra cạnh cây: mọi cạnh không thuộc cây đã nằm trên chu trình gồm nó và đường cây nối hai đầu mút, nên không thể là cầu.

### 6.2. Điều kiện điểm khớp cho đỉnh không phải gốc

Với đỉnh \(u\) không phải gốc của cây DFS:

\[
u\text{ là điểm khớp}
\iff
\exists\text{ con DFS }v\text{ của }u:
\operatorname{low}[v]\ge\operatorname{tin}[u].
\]

Nếu điều kiện đúng, cây con của \(v\) không có cạnh ngược đến tổ tiên thực sự của \(u\). Mọi đường từ cây con này ra phía cha của \(u\) đều phải đi qua \(u\). Xóa \(u\) sẽ tách hai phía đó.

Nếu điều kiện sai với mọi con, mỗi cây con đều có đường ngược lên một tổ tiên của \(u\). Sau khi xóa \(u\), các cây con vẫn nối được với phần phía cha, nên thành phần đó không bị chia cắt.

**Vì sao dùng `>=`, còn cầu dùng `>`?** Trường hợp `low[v] == tin[u]` có đường từ cây con quay lại chính \(u\). Đường này đủ thay thế cạnh \((u,v)\) khi cạnh bị xóa, nhưng mất tác dụng khi chính đỉnh \(u\) bị xóa.

### 6.3. Gốc DFS là trường hợp riêng

Gốc \(r\) của một cây DFS là điểm khớp khi và chỉ khi nó có **ít nhất hai con trực tiếp trong cây DFS**.

- Không có con hoặc có đúng một con: sau khi bỏ gốc, các đỉnh còn lại trong thành phần nằm trong nhiều nhất một cây con liên thông.
- Có từ hai con: các cây con đó không có cạnh nối nhau; nếu có, DFS đã khám phá chúng trong cùng một nhánh. Bỏ gốc sẽ tách chúng.

Số con DFS khác bậc của đỉnh. Một gốc nối với nhiều đỉnh trong cùng chu trình có thể chỉ có một con DFS.

## 7. Giả mã tìm cả cầu và điểm khớp

Mỗi cạnh vô hướng có một mã duy nhất `edgeId`; danh sách kề lưu hai mục tương ứng với hai đầu mút của cùng cạnh. Dùng mã cạnh giúp bỏ qua đúng cạnh dẫn về cha.

```text
time = 0
for mỗi đỉnh u:
    tin[u] = -1
    isArticulation[u] = false
bridges = danh sách rỗng

procedure dfs(u, parentEdge):
    tin[u] = time
    low[u] = time
    time = time + 1
    childCount = 0

    for mỗi (v, edgeId) trong adj[u]:
        if edgeId == parentEdge:
            continue

        if tin[v] != -1:
            low[u] = min(low[u], tin[v])
        else:
            childCount = childCount + 1
            dfs(v, edgeId)
            low[u] = min(low[u], low[v])

            if low[v] > tin[u]:
                thêm edgeId vào bridges

            if parentEdge != NONE and low[v] >= tin[u]:
                isArticulation[u] = true

    if parentEdge == NONE and childCount >= 2:
        isArticulation[u] = true

for mỗi đỉnh u:
    if tin[u] == -1:
        dfs(u, NONE)
```

Trong nhánh gặp một đỉnh đã thăm, đỉnh đó đôi khi là hậu duệ đã hoàn tất của \(u\), do cạnh vô hướng được lưu hai chiều. Khi đó `tin[v] > tin[u]`, nên phép lấy `min` không làm giảm `low[u]` và không ảnh hưởng kết quả.

Các điểm cần giữ khi chuyển giả mã thành chương trình:

- Chỉ kết luận cho cạnh cây sau khi lời gọi DFS của đỉnh con hoàn tất.
- Nhánh cạnh ngược dùng `tin[v]`; nhánh đỉnh con đã duyệt xong dùng `low[v]`.
- Vòng ngoài phải bắt đầu DFS từ mọi đỉnh chưa thăm, để bao phủ đồ thị không liên thông.
- Ghi điểm khớp bằng cờ hoặc tập hợp, vì một đỉnh có thể thỏa điều kiện qua nhiều đỉnh con.
- Với đồ thị lớn, độ sâu đệ quy có thể tới \(|V|\). Bản dùng ngăn xếp tường minh phải lưu cả trạng thái quay lui để cập nhật `low` sau khi xử lý con.

Mỗi đỉnh được khám phá một lần và mỗi mục danh sách kề được xét một lần, nên:

\[
T(|V|,|E|)=O(|V|+|E|).
\]

Các mảng và ngăn xếp DFS dùng \(O(|V|)\) bộ nhớ phụ, ngoài đồ thị và kết quả. Danh sách kề của đồ thị dùng \(O(|V|+|E|)\) bộ nhớ.

### 7.1. Lần theo ví dụ

Dùng thứ tự khám phá \(A,B,C,D,E,F,G\), với các cạnh cây:

\[
AB,BC,CD,DE,EF,EG.
\]

Các cạnh ngược đáng chú ý là \(C-A\) và \(F-D\).

| Đỉnh | Cha DFS | `tin` | `low` sau khi hoàn tất |
|---|---|---:|---:|
| A | Không có | 1 | 1 |
| B | A | 2 | 1 |
| C | B | 3 | 1 |
| D | C | 4 | 4 |
| E | D | 5 | 4 |
| F | E | 6 | 4 |
| G | E | 7 | 7 |

Ta bắt đầu thời gian từ 1 trong bảng cho dễ đọc; giả mã bắt đầu từ 0 và cho cùng các quan hệ so sánh.

- `low[D] = 4 > tin[C] = 3`: \(CD\) là cầu, đồng thời \(C\) là điểm khớp.
- `low[E] = 4 == tin[D] = 4`: \(DE\) không là cầu, nhưng \(D\) là điểm khớp.
- `low[G] = 7 > tin[E] = 5`: \(EG\) là cầu và \(E\) là điểm khớp.
- Gốc \(A\) chỉ có một con DFS là \(B\), dù bậc của \(A\) bằng hai; \(A\) không là điểm khớp.

## 8. Mức bền vững cao hơn một sự cố

Không có cầu hoặc điểm khớp chỉ là bước đầu để đánh giá khả năng chịu lỗi.

### 8.1. Chịu lỗi cạnh

Một đồ thị liên thông là **2-liên thông cạnh** nếu xóa bất kỳ một cạnh nào vẫn liên thông. Điều này tương đương với không có cạnh cầu.

Tổng quát, độ liên thông cạnh \(\lambda(G)\) là số cạnh ít nhất cần xóa để làm một đồ thị liên thông có ít nhất hai đỉnh mất liên thông. Nếu \(\lambda(G)=k\), mọi tập ít hơn \(k\) cạnh hỏng đều không chia cắt mạng, và có ít nhất một tập đúng \(k\) cạnh chia cắt được mạng.

Cạnh cầu tương ứng với một lát cắt có đúng một cạnh, nên mạng có cầu thì \(\lambda(G)=1\).

### 8.2. Chịu lỗi đỉnh

Một đồ thị có ít nhất ba đỉnh là **2-liên thông đỉnh** nếu nó liên thông và xóa bất kỳ một đỉnh nào vẫn liên thông. Trong phạm vi đó, điều này tương đương với không có điểm khớp.

Ngưỡng ít nhất ba đỉnh giúp tránh coi mạng chỉ có hai đỉnh và một cạnh là một cấu trúc có dự phòng đỉnh hữu ích. Trong mạng đó không có điểm khớp theo định nghĩa đếm thành phần, nhưng cũng không có hai đường độc lập giữa hai đỉnh.

Độ liên thông đỉnh \(\kappa(G)\) mở rộng ý tưởng đến số đỉnh cần xóa. Với đồ thị liên thông không đầy đủ, đó là số đỉnh ít nhất cần xóa để phần còn lại mất liên thông; với đồ thị đầy đủ \(K_n\), dùng quy ước \(\kappa(K_n)=n-1\).

### 8.3. Các đường độc lập và dự phòng

Hai đường từ \(s\) đến \(t\) là:

- **Không chung cạnh** nếu không dùng cùng cạnh nào.
- **Không chung đỉnh trong** nếu không dùng chung đỉnh nào ngoài \(s,t\).

Xét hai đường \(s-a-x-b-t\) và \(s-c-x-d-t\). Chúng không chung cạnh nhưng cùng đi qua đỉnh trung gian \(x\). Sự cố một cạnh trên một đường vẫn có thể được khắc phục bằng đường kia; sự cố \(x\) ảnh hưởng cả hai đường.

Trong đồ thị vô hướng hữu hạn, định lý Menger cho biết số đường \(s-t\) không chung cạnh lớn nhất bằng số cạnh ít nhất cần xóa để tách \(s\) khỏi \(t\). Với hai đỉnh \(s,t\) không kề nhau, số đường không chung đỉnh trong lớn nhất bằng số đỉnh khác \(s,t\) ít nhất cần xóa để tách chúng.

Đây là cơ sở toán học của thiết kế dự phòng: số tuyến độc lập phản ánh số sự cố độc lập phải phối hợp mới có thể chia cắt hai đầu mút. Tuy nhiên, các đường độc lập trên mô hình vẫn có thể phụ thuộc cùng một nguồn điện hoặc một tuyến cáp vật lý nếu mô hình bỏ sót những yếu tố đó.

## 9. Dùng kết quả để cải thiện một mạng

### 9.1. Bổ sung đường vòng qua cầu

Trong mạng ví dụ, thêm cạnh \(B-F\) tạo đường vòng qua \(C-D\). Cạnh \(C-D\) khi đó thuộc chu trình \(B-C-D-F-B\), nên không còn là cầu.

Nhưng cạnh \(E-G\) vẫn là cầu. Thêm một đường vòng ở khu vực này không tự sửa mọi điểm yếu ở khu vực khác.

Nếu tiếp tục thêm cạnh \(G-A\), mạng có chu trình đi qua tất cả các đỉnh:

\[
A-B-C-D-F-E-G-A.
\]

Chu trình này bảo đảm xóa một cạnh bất kỳ vẫn còn kết nối giữa mọi đỉnh. Xóa một đỉnh bất kỳ cũng để lại một đường đi qua mọi đỉnh còn lại. Vì các cạnh khác chỉ bổ sung kết nối, mạng mới không có cầu và không có điểm khớp.

### 9.2. Đánh giá mức ảnh hưởng

Liệt kê điểm yếu cần đi kèm câu hỏi: nó chia mạng như thế nào?

- Xóa cầu \(C-D\) trong ví dụ tách mạng thành hai nhóm có kích thước 3 và 4.
- Xóa cầu \(E-G\) tách thành hai nhóm có kích thước 6 và 1.

Cả hai đều là cầu, nhưng mức ảnh hưởng có thể khác. Nếu mỗi cặp đỉnh có cùng nhu cầu giao tiếp, một cầu tách thành hai phía có \(a\) và \(b\) đỉnh sẽ làm mất liên lạc giữa \(a\cdot b\) cặp đỉnh không thứ tự. Hai cầu trên lần lượt ảnh hưởng \(3\cdot4=12\) và \(6\cdot1=6\) cặp.

Nếu \(G\) là máy chủ điều khiển quan trọng, việc cô lập chỉ một đỉnh vẫn có thể nghiêm trọng hơn chia tách một nhóm lớn. Quyết định thực tế còn phụ thuộc vai trò các đỉnh, chi phí nâng cấp và loại sự cố cần chịu được.

### 9.3. Rút gọn cấu trúc để nhìn các điểm yếu

Xóa tất cả cầu rồi gom mỗi thành phần còn lại thành một đỉnh. Giữ mỗi cầu làm cạnh nối các đỉnh đã gom, ta thu được một **rừng**; nếu đồ thị ban đầu liên thông thì đó là một cây.

Lý do: nếu các cạnh cầu sau khi gom tạo thành một chu trình, mỗi cạnh trên chu trình sẽ có đường đi thay thế qua các khối còn lại, trái với định nghĩa cầu.

Cấu trúc này cho thấy các vùng kết nối bền hơn được nối với nhau qua những đường truyền phụ thuộc duy nhất. Phân rã theo điểm khớp cũng giúp nhận diện các khối liên thông qua những thiết bị trung gian dễ gây chia cắt, nhưng cần giữ điểm khớp như phần nối chung giữa nhiều khối.

## 10. Phạm vi áp dụng và lỗi thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “Đỉnh có bậc lớn chắc chắn là điểm khớp.” | Bậc lớn không đủ. Trong đồ thị đầy đủ, xóa một đỉnh vẫn để lại các đỉnh khác liên thông. |
| “Không có cầu thì chịu được mọi sự cố.” | Chỉ bảo đảm một sự cố cạnh không chia cắt một đồ thị đang liên thông. Vẫn có thể có điểm khớp hoặc lát cắt gồm nhiều cạnh. |
| “Không có điểm khớp thì mạng chắc chắn liên thông.” | Một hợp rời của hai chu trình không có điểm khớp nhưng không liên thông. Phải kiểm tra điều kiện ban đầu. |
| “Điểm khớp luôn phải kề một cầu.” | Hai tam giác chung một đỉnh cho phản ví dụ: có điểm khớp nhưng không có cầu. |
| “Dùng cùng điều kiện cho cầu và điểm khớp.” | Cầu dùng `low[child] > tin[parent]`; điểm khớp không phải gốc dùng `>=`. |
| “Gốc có ít nhất hai hàng xóm là điểm khớp.” | Phải đếm con trực tiếp trong cây DFS, không đếm bậc. |
| “Bỏ qua mọi cạnh tới đỉnh cha luôn đúng.” | Với cạnh song song, phải bỏ qua đúng mã cạnh cha. Cạnh song song thứ hai là đường thay thế. |

Đối với đa đồ thị, hai cạnh song song nối cùng hai đỉnh khiến không cạnh nào trong hai cạnh đó là cầu. Giả mã dùng `edgeId` xử lý được tình huống này. Khuyên không tạo kết nối giữa các đỉnh khác nhau và không là cầu.

Với đồ thị có hướng, phải xác định rõ đang xét liên thông yếu hay liên thông mạnh. Công thức `low` trong bài dành cho đồ thị vô hướng; không áp dụng trực tiếp để tìm cầu mạnh hoặc điểm khớp mạnh trong mạng có hướng.

Một mạng không có điểm yếu cấu trúc vẫn có thể hoạt động kém sau sự cố vì đường vòng quá dài, thiếu công suất hoặc nhiều cạnh phụ thuộc chung một hạ tầng. Mô hình đồ thị nên thể hiện đúng loại phụ thuộc cần đánh giá.

## 11. Bài tập tự kiểm tra

### Bài 1: Phân loại trên cây

Cho đồ thị có các cạnh \(AB,BC,BD,DE\). Tìm cầu và điểm khớp.

**Gợi ý đối chiếu:** Đây là một cây, nên cả bốn cạnh đều là cầu. Các đỉnh có bậc ít nhất hai là \(B,D\); đó là hai điểm khớp.

### Bài 2: Một nhánh bên ngoài chu trình

Cho chu trình \(P-Q-R-S-P\), thêm cạnh \(R-T\).

1. Cạnh nào là cầu?
2. Đỉnh nào là điểm khớp?
3. Nếu thêm cạnh \(T-P\), kết quả thay đổi thế nào?

**Gợi ý đối chiếu:** Ban đầu chỉ \(RT\) là cầu và chỉ \(R\) là điểm khớp. Sau khi thêm \(TP\), chu trình \(P-Q-R-T-P\) loại bỏ sự phụ thuộc vào cạnh \(RT\); các đường vòng cũng bảo đảm không còn điểm khớp trong đồ thị này.

### Bài 3: Giải thích dấu bằng

Giả sử \(u\) không phải gốc và có con DFS \(v\) với `low[v] == tin[u]`. Vì sao cạnh \((u,v)\) không là cầu, nhưng \(u\) là điểm khớp?

**Gợi ý đối chiếu:** Có đường vòng từ cây con của \(v\) về chính \(u\), đủ để tránh cạnh \((u,v)\). Không có đường từ cây con đó về tổ tiên thực sự của \(u\), nên khi xóa \(u\), cây con bị tách khỏi phía cha.

### Bài 4: Một quyết định thiết kế

Một mạng không có cầu nhưng có điểm khớp \(X\). Có thể chỉ thêm các cạnh bên trong từng vùng đang nối qua \(X\) để loại bỏ điểm khớp đó không?

**Gợi ý đối chiếu:** Không. Nếu sau khi xóa \(X\), các vùng vẫn không có cạnh hoặc đường nối nhau, chúng vẫn bị tách. Cần bổ sung kết nối giữa các vùng sao cho đường mới không phụ thuộc \(X\), hoặc thay đổi kiến trúc thiết bị.

## 12. Những điều cần nắm vững

Cầu và điểm khớp đều được định nghĩa bằng việc số thành phần liên thông tăng sau một phép xóa, nhưng chúng mô hình hóa hai loại sự cố khác nhau. Chu trình giải thích đường thay thế cho cạnh; các tuyến tránh đỉnh trung gian giải thích dự phòng cho thiết bị.

Một rừng DFS cùng `tin` và `low` đủ để tìm đồng thời hai loại điểm yếu trong \(O(|V|+|E|)\). Điều kiện cầu dùng dấu `>`, điều kiện điểm khớp không phải gốc dùng `>=`, còn gốc cần xét riêng số con DFS. Những điều kiện này xuất phát từ khả năng một cây con nối ra phía tổ tiên mà không phụ thuộc cạnh hoặc đỉnh đang xét.

Khi áp dụng, cần kiểm tra cả sự liên thông ban đầu, dạng đồ thị và những phụ thuộc thực tế đã được mô hình hóa. Kết quả cấu trúc là cơ sở để chọn vị trí tạo đường vòng, phân tích mức ảnh hưởng và thiết kế mức dự phòng phù hợp.