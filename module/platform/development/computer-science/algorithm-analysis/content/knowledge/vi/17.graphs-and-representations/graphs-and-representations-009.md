# Bellman–Ford và số lượt quét cạnh

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô tả thuật toán Bellman–Ford và thao tác nới lỏng cạnh (relaxation).
- Giải thích vì sao tối đa \(V-1\) lượt quét cạnh đủ để tìm đường đi ngắn nhất từ một nguồn khi không có chu trình âm đi tới được.
- Phân biệt một lượt quét cạnh, một lần thử nới lỏng và một lần cập nhật khoảng cách thành công.
- Đếm số cạnh được xét trong trường hợp chạy đủ lượt, dừng sớm và kiểm tra chu trình âm.
- Giải thích vì sao thứ tự liệt kê cạnh có thể ảnh hưởng số lượt thực tế của phiên bản cập nhật tại chỗ.
- Phân biệt Bellman–Ford cập nhật tại chỗ với biến thể dùng hai mảng khoảng cách.
- Phát hiện chu trình âm có thể đi tới từ nguồn và hiểu giới hạn của kết quả khoảng cách.
- Phân tích thời gian \(O(VE)\), bộ nhớ \(O(V)\) và chi phí biểu diễn đồ thị.
- Chọn Bellman–Ford hoặc thuật toán khác dựa trên dấu trọng số cạnh và yêu cầu bài toán.

## 1. Bài toán đường đi ngắn nhất có cạnh âm

Cho đồ thị có hướng \(G=(V,E)\), mỗi cạnh \((u,v)\) có trọng số \(w(u,v)\), và một đỉnh nguồn \(s\). Mục tiêu là tìm khoảng cách nhỏ nhất từ \(s\) đến từng đỉnh có thể đi tới.

Khác với thuật toán Dijkstra, Bellman–Ford cho phép cạnh có trọng số âm. Đây là điểm quan trọng khi mô hình hóa:

- Mức thay đổi chi phí có thể âm, chẳng hạn khoản hoàn lại hoặc phần thưởng.
- Chênh lệch nhiệt độ, lợi nhuận hoặc số dư có thể mang dấu âm.
- Một cạnh có thể biểu diễn lợi ích hoặc mức giảm chi phí.
- Mạng trạng thái có các chuyển tiếp làm giảm giá trị tích lũy.

Cạnh âm không tự động làm bài toán vô nghĩa. Vấn đề xuất hiện khi có một chu trình âm có thể đi tới từ nguồn. Khi đó, ta có thể đi quanh chu trình nhiều lần để làm tổng trọng số giảm mãi, nên không tồn tại khoảng cách nhỏ nhất hữu hạn đến các đỉnh nằm trên hoặc đi tới được từ chu trình đó.

Bellman–Ford vừa tính đường đi ngắn nhất khi kết quả hữu hạn, vừa có thể phát hiện chu trình âm có thể đi tới từ nguồn.

## 2. Nới lỏng cạnh là thao tác cốt lõi

Gọi \(dist[v]\) là khoảng cách tốt nhất hiện biết từ nguồn \(s\) đến đỉnh \(v\). Với một cạnh có hướng \(u\to v\), trọng số \(w(u,v)\), nếu đã biết đường đi đến \(u\), ta có thể tạo một đường đi đến \(v\) bằng cách nối thêm cạnh đó.

Ứng viên mới có độ dài:

\[
candidate=dist[u]+w(u,v).
\]

Nếu ứng viên nhỏ hơn khoảng cách hiện tại, cập nhật:

\[
dist[v]\leftarrow dist[u]+w(u,v).
\]

Thao tác này gọi là **nới lỏng cạnh** (relaxation).

~~~text
relax(u, v, w):
    if dist[u] != INF:
        candidate = dist[u] + w
        if candidate < dist[v]:
            dist[v] = candidate
            parent[v] = u
            return true
    return false
~~~

Điều kiện \(dist[u]\ne INF\) rất quan trọng. Nếu \(u\) chưa thể đi tới từ nguồn, không được cộng trọng số cạnh vào giá trị vô cực hoặc một giá trị sentinel theo cách có thể gây tràn số.

Mảng parent lưu đỉnh đứng trước trên đường đi tốt nhất hiện biết. Khi một lần nới lỏng thành công, parent của \(v\) được cập nhật thành \(u\).

## 3. Khởi tạo và thuật toán Bellman–Ford

Ban đầu, chỉ nguồn có khoảng cách bằng 0:

\[
dist[s]=0.
\]

Mọi đỉnh khác chưa được biết là có thể đi tới:

\[
dist[v]=\infty,\qquad v\ne s.
\]

Sau đó, thuật toán quét toàn bộ danh sách cạnh nhiều lượt. Mỗi lượt thử nới lỏng từng cạnh một lần.

~~~text
bellmanFord(V, edges, source):
    for each vertex v:
        dist[v] = INF
        parent[v] = NONE

    dist[source] = 0

    for pass = 1 to |V| - 1:
        changed = false

        for each edge (u, v, w) in edges:
            if dist[u] != INF:
                candidate = dist[u] + w
                if candidate < dist[v]:
                    dist[v] = candidate
                    parent[v] = u
                    changed = true

        if changed == false:
            return dist, parent

    for each edge (u, v, w) in edges:
        if dist[u] != INF and dist[u] + w < dist[v]:
            report reachable negative cycle

    return dist, parent
~~~

Thuật toán có ba phần:

1. Khởi tạo khoảng cách và thông tin truy vết.
2. Lặp tối đa \(V-1\) lượt, mỗi lượt quét toàn bộ \(E\) cạnh.
3. Nếu đủ \(V-1\) lượt mà vẫn có cập nhật, quét thêm một lượt để kiểm tra chu trình âm.

Một cài đặt có thể bỏ phần kiểm tra chu trình âm nếu bài toán bảo đảm không có chu trình âm hoặc không cần phát hiện chúng. Khi cần phát hiện, lượt kiểm tra thêm phải được tính vào số lần quét cạnh.

## 4. Vì sao giới hạn là \(V-1\) lượt?

Một đường đi đơn là đường đi không lặp lại đỉnh. Trong đồ thị có \(V\) đỉnh, một đường đi đơn có nhiều nhất \(V-1\) cạnh.

Nếu không có chu trình âm đi tới được từ nguồn, một đường đi ngắn nhất có thể chọn là đường đi đơn:

- Nếu một đường đi lặp lại một đỉnh, phần giữa hai lần xuất hiện là một chu trình.
- Nếu chu trình có trọng số dương, bỏ chu trình sẽ làm đường đi ngắn hơn.
- Nếu chu trình có trọng số bằng 0, bỏ chu trình không làm tăng độ dài.
- Chu trình âm đi tới được sẽ khiến khoảng cách không có cận dưới hữu hạn; trường hợp này được thuật toán phát hiện riêng.

Vì vậy, khi bài toán có khoảng cách ngắn nhất hữu hạn, luôn tồn tại một đường đi ngắn nhất dùng không quá \(V-1\) cạnh.

Mỗi lượt quét của Bellman–Ford bảo đảm các đường đi có thêm ít nhất một cạnh được xem xét. Do đó, \(V-1\) lượt đủ để lan truyền thông tin về mọi đường đi đơn có thể là đường đi ngắn nhất.

## 5. Bất biến sau mỗi lượt quét

Để hiểu giới hạn lượt, xét một phát biểu dễ kiểm tra:

**Sau \(k\) lượt quét đầy đủ, khoảng cách của mỗi đỉnh không lớn hơn độ dài của bất kỳ đường đi nào từ nguồn đến đỉnh đó có tối đa \(k\) cạnh.**

Ở đây, “không lớn hơn” là theo nghĩa thuật toán đã tìm được một đường đi có độ dài không vượt quá độ dài đường đi đang xét.

### Cơ sở quy nạp

Trước lượt đầu tiên, \(dist[s]=0\), nên đường đi rỗng từ \(s\) đến chính nó đã được biểu diễn. Mọi đỉnh khác chưa có đường đi với 0 cạnh, nên giá trị vô cực là phù hợp.

### Bước quy nạp

Giả sử sau \(k-1\) lượt, thuật toán đã có cận phù hợp cho mọi đường đi tối đa \(k-1\) cạnh.

Xét một đường đi có \(k\) cạnh:

\[
s=v_0\to v_1\to\cdots\to v_{k-1}\to v_k.
\]

Theo giả thiết quy nạp, trước lượt thứ \(k\), khoảng cách của \(v_{k-1}\) đã không lớn hơn độ dài đoạn đầu gồm \(k-1\) cạnh. Khi lượt thứ \(k\) quét cạnh \((v_{k-1},v_k)\), phép nới lỏng sẽ xem xét đường đi mở rộng thêm cạnh cuối. Vì vậy, sau lượt đó, khoảng cách của \(v_k\) không lớn hơn độ dài đường đi đang xét.

Với cách cập nhật tại chỗ, nếu cạnh được quét theo thứ tự thuận lợi, thông tin có thể lan qua nhiều cạnh trong cùng một lượt. Điều này chỉ giúp thuật toán nhanh hơn; lập luận trên vẫn bảo đảm ít nhất một cạnh bổ sung được xử lý sau mỗi lượt.

Khi \(k=V-1\), mọi đường đi đơn đã được xét. Nếu không có chu trình âm đi tới được từ nguồn, các khoảng cách ngắn nhất hữu hạn đã được tìm thấy.

## 6. Một lượt quét cạnh thực hiện những gì?

Một lượt quét đầy đủ là một lần duyệt qua danh sách cạnh:

~~~text
for each edge (u, v, w) in edges:
    try to relax edge (u, v, w)
~~~

Nếu đồ thị có \(E\) cạnh có hướng, một lượt quét xét \(E\) cạnh.

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Số lượng tối đa trong một lượt |
|---|---|---:|
| Cạnh được quét | Cạnh được đọc và xét trong danh sách | \(E\) |
| Lần thử nới lỏng | Kiểm tra điều kiện để cập nhật khoảng cách | Không quá \(E\) |
| Cập nhật thành công | Khoảng cách đích thực sự giảm | Không quá \(E\) |

Một cạnh vẫn được tính là đã quét ngay cả khi \(dist[u]=\infty\) và thuật toán bỏ qua phép cộng. Vì vậy, số cạnh quét thường dễ đếm hơn số lần cập nhật thành công.

Nếu một lượt quét đi qua toàn bộ danh sách cạnh, chi phí vòng lặp là \(O(E)\), cộng chi phí hằng số cho mỗi lần xét cạnh trong mô hình trọng số và phép cộng có kích thước cố định.

## 7. Đếm số lượt quét trong trường hợp chạy đủ

Nếu thuật toán chạy đủ \(V-1\) lượt để tìm khoảng cách và sau đó quét thêm một lượt để kiểm tra chu trình âm, số lượt quét đầy đủ là:

\[
(V-1)+1=V.
\]

Mỗi lượt xét \(E\) cạnh, do đó tổng số lượt xét cạnh là:

\[
S=VE.
\]

Nếu không cần kiểm tra chu trình âm, số cạnh được quét tối đa trong phần tìm đường đi là:

\[
S=(V-1)E.
\]

Hai công thức khác nhau ở lượt kiểm tra bổ sung. Khi báo cáo độ phức tạp, cần nói rõ có tính bước phát hiện chu trình âm hay không.

Vì:

\[
VE=O(VE),
\]

thời gian worst-case của Bellman–Ford là:

\[
\boxed{O(VE)}.
\]

## 8. Ví dụ đếm cạnh trong từng lượt

Xét đồ thị có:

- \(V=5\) đỉnh.
- \(E=7\) cạnh có hướng.
- Nguồn là \(s\).

Nếu chạy đủ 4 lượt tìm đường đi, mỗi lượt quét 7 cạnh:

| Lượt | Số cạnh được xét | Tổng tích lũy |
|---:|---:|---:|
| 1 | 7 | 7 |
| 2 | 7 | 14 |
| 3 | 7 | 21 |
| 4 | 7 | 28 |
| Kiểm tra chu trình âm | 7 | 35 |

Tổng cộng có 5 lượt quét, tức:

\[
5\cdot7=35=VE.
\]

Nếu không cần phát hiện chu trình âm, chỉ tính 28 lần xét cạnh trong 4 lượt tìm đường đi.

Đây là số lần quét trong kịch bản chạy đủ. Một đầu vào cụ thể có thể dừng sớm và sử dụng ít lượt hơn.

## 9. Dừng sớm khi không còn cập nhật

Sau một lượt quét, nếu không cạnh nào làm giảm khoảng cách, thuật toán có thể dừng:

~~~text
for pass = 1 to V - 1:
    changed = false

    for each edge (u, v, w):
        if relax(u, v, w):
            changed = true

    if not changed:
        break
~~~

Nếu không có cập nhật trong một lượt đầy đủ, mọi cạnh đều thỏa điều kiện:

\[
dist[v]\leq dist[u]+w(u,v)
\]

đối với các cạnh có nguồn \(u\) đi tới được.

Điều này có nghĩa không còn cạnh nào có thể cải thiện khoảng cách hiện tại. Vì lượt vừa chạy đã xét mọi cạnh có đầu nguồn đi tới được, nó cũng xác nhận không có chu trình âm đi tới được từ nguồn. Do đó, nếu dừng vì không có cập nhật, có thể bỏ lượt kiểm tra chu trình âm riêng. Nếu thuật toán chạy đủ \(V-1\) lượt mà vẫn có cập nhật, cần quét thêm một lượt để phát hiện chu trình âm.

Gọi \(p\) là số lượt thực tế của vòng lặp relaxation, tính cả lượt cuối cùng không có cập nhật nếu thuật toán dừng bằng cờ changed. Nói chung:

\[
0\leq p\leq V-1
\]

Nếu \(V\geq2\), vòng lặp bắt đầu và \(p\geq1\). Trường hợp \(V=1\), không có lượt relaxation nào.

Trong một cài đặt luôn chạy bước kiểm tra chu trình âm riêng sau \(p\) lượt relaxation, nếu bước này quét hết danh sách cạnh, tổng số cạnh được quét là:

\[
S=E(p+1).
\]

Nếu bước kiểm tra dừng ngay khi tìm thấy cạnh còn nới lỏng được, số cạnh thực tế có thể nhỏ hơn \(E(p+1)\), nhưng không vượt quá cận này.

Nếu dừng sớm ngay sau một lượt không có cập nhật và dùng lượt đó làm bằng chứng không có chu trình âm đi tới được, có thể bỏ lượt kiểm tra riêng; khi ấy tổng số cạnh quét là \(Ep\).

Nếu không thực hiện bước kiểm tra riêng:

\[
S=Ep.
\]

Dừng sớm cải thiện thời gian trên một số đầu vào, nhưng worst-case vẫn có thể cần \(V-1\) lượt.

## 10. Thứ tự cạnh ảnh hưởng số lượt thực tế

Trong cài đặt cập nhật tại chỗ, mỗi lần nới lỏng thành công cập nhật ngay mảng dist. Những cạnh được quét sau đó trong cùng lượt có thể sử dụng khoảng cách vừa cập nhật.

Vì vậy, thứ tự cạnh có thể làm thay đổi số lượt cần thiết để đạt kết quả cuối cùng.

### Thứ tự thuận lợi

Xét đường đi:

\[
v_0\to v_1\to v_2\to v_3.
\]

Nếu danh sách cạnh được sắp theo:

\[
(v_0,v_1), (v_1,v_2), (v_2,v_3),
\]

và nguồn là \(v_0\), một lượt có thể:

1. Cập nhật \(dist[v_1]\).
2. Dùng giá trị mới để cập nhật \(dist[v_2]\).
3. Dùng giá trị mới để cập nhật \(dist[v_3]\).

Cả đường đi có ba cạnh có thể được lan truyền trong một lượt.

### Thứ tự bất lợi

Nếu danh sách cạnh được sắp theo chiều ngược:

\[
(v_2,v_3), (v_1,v_2), (v_0,v_1),
\]

thì trong lượt đầu, hai cạnh đầu chưa thể sử dụng khoảng cách hữu hạn ở đầu nguồn của chúng. Chỉ cạnh cuối cùng cập nhật được \(v_1\).

Ở lượt tiếp theo, \(v_1\to v_2\) mới có thể cập nhật \(v_2\), rồi các lượt sau tiếp tục lan truyền thêm một cạnh.

Với thứ tự này, đường đi dài có thể cần gần \(V-1\) lượt.

Điều quan trọng:

- Thứ tự cạnh có thể cải thiện số lượt thực tế.
- Không được dùng thứ tự thuận lợi của một ví dụ để kết luận worst-case tốt hơn.
- Cận worst-case \(V-1\) lượt vẫn đúng cho mọi thứ tự cạnh.

## 11. Bảng theo dõi một ví dụ về thứ tự cạnh

Xét đường đi có 4 đỉnh và trọng số cạnh đều bằng 1:

\[
v_0\to v_1\to v_2\to v_3.
\]

Nguồn là \(v_0\), các khoảng cách ban đầu là:

\[
[0,\infty,\infty,\infty].
\]

**Quét thuận:** cạnh được xét từ trái sang phải.

| Thời điểm | Khoảng cách |
|---|---|
| Ban đầu | \([0,\infty,\infty,\infty]\) |
| Sau \(v_0\to v_1\) | \([0,1,\infty,\infty]\) |
| Sau \(v_1\to v_2\) | \([0,1,2,\infty]\) |
| Sau \(v_2\to v_3\) | \([0,1,2,3]\) |

Một lượt đã truyền khoảng cách đến cả ba đỉnh còn lại.

**Quét ngược:** cạnh được xét từ phải sang trái.

| Lượt | Trạng thái sau lượt |
|---:|---|
| Ban đầu | \([0,\infty,\infty,\infty]\) |
| 1 | \([0,1,\infty,\infty]\) |
| 2 | \([0,1,2,\infty]\) |
| 3 | \([0,1,2,3]\) |

Đây là lý do số lượt thực tế không chỉ phụ thuộc \(V\) và \(E\), mà còn phụ thuộc thứ tự quét và cấu trúc đường đi.

## 12. Biến thể cập nhật tại chỗ và biến thể hai mảng

Có hai cách tổ chức cập nhật khoảng cách.

### Cập nhật tại chỗ

Trong mỗi lượt, thuật toán sửa trực tiếp mảng dist. Một cạnh được quét sau có thể sử dụng giá trị vừa được cạnh trước cập nhật.

Ưu điểm:

- Cài đặt đơn giản.
- Có thể lan truyền qua nhiều cạnh trong một lượt.
- Dễ dùng cờ changed để dừng sớm.

Hạn chế:

- Số đỉnh được cải thiện trong một lượt phụ thuộc thứ tự cạnh.
- Khó diễn giải một lượt như chính xác một số cạnh tối đa của đường đi nếu không nêu rõ bất biến.

### Dùng hai mảng

Có thể định nghĩa \(D_k(v)\) là độ dài đường đi ngắn nhất từ nguồn đến \(v\) dùng tối đa \(k\) cạnh. Công thức quy hoạch động là:

\[
D_k(v)=
\min\left(
D_{k-1}(v),
\min_{(u,v)\in E}\left[D_{k-1}(u)+w(u,v)\right]
\right).
\]

Mỗi lượt dùng mảng cũ để tính mảng mới:

~~~text
next = copy(dist)

for each edge (u, v, w):
    if dist[u] != INF:
        next[v] = min(next[v], dist[u] + w)

dist = next
~~~

Ở đây, mọi cập nhật trong một lượt đều dựa trên giá trị từ lượt trước. Vì vậy, một lượt mới chỉ cho phép thêm tối đa một cạnh vào đường đi được xét.

Hai cách có cùng cận thời gian \(O(VE)\), nhưng cách diễn giải lượt quét khác nhau. Khi trình bày Bellman–Ford, cần nói rõ đang dùng phiên bản nào.

## 13. Kiểm tra chu trình âm

Sau tối đa \(V-1\) lượt relaxation, nếu vẫn tồn tại cạnh \((u,v,w)\) thỏa:

\[
dist[u]\ne\infty
\quad\text{và}\quad
dist[u]+w<dist[v],
\]

thì có chu trình âm đi tới được từ nguồn.

Lý do là nếu không có chu trình âm đi tới được, các khoảng cách ngắn nhất hữu hạn đã có thể biểu diễn bằng đường đi đơn, tối đa \(V-1\) cạnh. Khi đó, mọi cạnh phải thỏa bất đẳng thức tam giác của khoảng cách ngắn nhất. Một cạnh còn nới lỏng được cho thấy khoảng cách vẫn có thể giảm bằng một đường đi dài hơn, điều chỉ có thể xảy ra nếu có chu trình âm trên vùng đi tới được.

Bước phát hiện chỉ cần quét cạnh, không cần chạy thêm \(V-1\) lượt:

~~~text
for each edge (u, v, w):
    if dist[u] != INF and dist[u] + w < dist[v]:
        negativeCycle = true
        break
~~~

Trong trường hợp xấu nhất, bước này xét thêm \(E\) cạnh.

### Chỉ phát hiện chu trình âm đi tới được từ nguồn

Điều kiện \(dist[u]\ne\infty\) có ý nghĩa quyết định. Nếu một thành phần đồ thị chứa chu trình âm nhưng không có đường đi từ nguồn đến thành phần đó, chu trình không ảnh hưởng đến bài toán đường đi từ nguồn và không nên được báo là chu trình âm có thể đi tới từ nguồn.

Nếu cần phát hiện chu trình âm ở bất kỳ đâu trong đồ thị, có thể:

- Thêm một siêu nguồn nối đến mọi đỉnh bằng cạnh trọng số 0 rồi chạy Bellman–Ford.
- Hoặc khởi tạo mọi khoảng cách bằng 0 và thực hiện các lượt relaxation.

Khi đó, mọi thành phần đều được xem là đi tới được từ nguồn giả.

## 14. Chu trình âm ảnh hưởng kết quả như thế nào?

Giả sử có chu trình:

\[
a\to b\to c\to a
\]

với tổng trọng số âm. Nếu nguồn có đường đi đến \(a\), ta có thể:

1. Đi từ nguồn đến chu trình.
2. Đi quanh chu trình một lần để giảm tổng trọng số.
3. Đi quanh thêm nhiều lần để tiếp tục giảm.
4. Sau đó đi đến các đỉnh có thể đi tới từ chu trình.

Với các đỉnh chịu ảnh hưởng, không tồn tại khoảng cách ngắn nhất hữu hạn. Giá trị có thể giảm không giới hạn.

Một chu trình âm không đi tới được từ nguồn không làm thay đổi khoảng cách từ nguồn đến các đỉnh khác.

Khi phát hiện chu trình âm, không nên trình bày mọi giá trị dist như thể đó là kết quả đường đi ngắn nhất hợp lệ. Những đỉnh nằm trên hoặc đi tới được từ chu trình âm có thể có khoảng cách không xác định theo nghĩa bài toán. Nếu cần phân loại chính xác các đỉnh bị ảnh hưởng, có thể đánh dấu các đỉnh được cải thiện bởi lượt kiểm tra rồi duyệt tiếp theo chiều cạnh để lan truyền dấu ảnh hưởng.

## 15. Ví dụ có cạnh âm nhưng không có chu trình âm

Xét đồ thị có các cạnh:

| Cạnh | Trọng số |
|---|---:|
| \(s\to a\) | 4 |
| \(s\to b\) | 5 |
| \(a\to b\) | -2 |
| \(a\to c\) | 6 |
| \(b\to c\) | 3 |

Các đường đi đáng chú ý:

- Đến \(a\): \(s\to a\), chi phí 4.
- Đến \(b\): trực tiếp từ \(s\) tốn 5, qua \(a\) tốn \(4-2=2\).
- Đến \(c\): qua \(s\to a\to b\to c\) tốn \(4-2+3=5\).

Kết quả:

| Đỉnh | Khoảng cách ngắn nhất | Đường đi |
|---|---:|---|
| \(s\) | 0 | \(s\) |
| \(a\) | 4 | \(s\to a\) |
| \(b\) | 2 | \(s\to a\to b\) |
| \(c\) | 5 | \(s\to a\to b\to c\) |

Cạnh âm \(a\to b\) không tạo chu trình âm. Bellman–Ford xử lý được đồ thị này, trong khi Dijkstra không có bảo đảm đúng tổng quát khi cạnh âm được phép.

## 16. Ví dụ có chu trình âm đi tới được

Xét các cạnh:

| Cạnh | Trọng số |
|---|---:|
| \(s\to a\) | 2 |
| \(a\to b\) | -4 |
| \(b\to a\) | 1 |
| \(b\to c\) | 3 |

Chu trình \(a\to b\to a\) có tổng trọng số:

\[
-4+1=-3.
\]

Nguồn \(s\) đi tới được \(a\), nên chu trình âm này có thể đi tới từ nguồn.

Mỗi lần đi quanh chu trình, tổng chi phí giảm thêm 3. Do đó, không có khoảng cách nhỏ nhất hữu hạn đến \(a\), \(b\), và \(c\) vì \(c\) đi tới được từ chu trình.

Sau \(V-1\) lượt, bước kiểm tra thêm vẫn tìm được cạnh có thể nới lỏng và báo chu trình âm.

## 17. Số lượt quét và số lần cập nhật không giống nhau

Một lượt quét luôn có thể đọc \(E\) cạnh, nhưng số cập nhật thành công có thể nhỏ hơn nhiều.

Ví dụ:

- Một cạnh có đầu nguồn chưa tới được: được quét nhưng không thử cộng khoảng cách.
- Một cạnh có ứng viên lớn hơn hoặc bằng khoảng cách hiện tại: được quét và kiểm tra nhưng không cập nhật.
- Một cạnh có ứng viên nhỏ hơn: được quét và cập nhật.

Vì thế, có ba chỉ số hiệu năng khác nhau:

1. **Edge scans:** số lần đọc/xét cạnh.
2. **Relaxation attempts:** số lần thực hiện điều kiện nới lỏng trên cạnh có đầu nguồn hữu hạn.
3. **Successful relaxations:** số lần khoảng cách thực sự giảm.

Độ phức tạp worst-case \(O(VE)\) dựa trên số lượt quét và số cạnh được xét, không phải giả định mọi cạnh đều cập nhật thành công.

Khi đo thực nghiệm, nên ghi riêng các chỉ số này. Một đồ thị có nhiều cạnh không tới được từ nguồn có thể vẫn tốn \(O(VE)\) lượt quét trong cài đặt duyệt danh sách cạnh đầy đủ, dù số phép cộng và cập nhật thực tế thấp hơn.

## 18. Đếm số cạnh khi dùng danh sách kề hoặc ma trận kề

Bellman–Ford thường được cài đặt với danh sách cạnh:

- Danh sách cạnh lưu mỗi cạnh một lần.
- Mỗi lượt duyệt đúng \(E\) phần tử.
- Chi phí mỗi lượt là \(O(E)\).

Nếu dùng danh sách kề, có thể lặp qua mọi đỉnh rồi qua các cạnh đi ra. Tổng số cạnh được duyệt trong một lượt vẫn là \(E\), nên độ phức tạp vẫn \(O(E)\) mỗi lượt.

Nếu dùng ma trận kề kích thước \(V\times V\), một lượt có thể phải kiểm tra \(V^2\) ô, kể cả ô không có cạnh. Khi đó:

\[
T=O(V\cdot V^2)=O(V^3).
\]

Trong đồ thị dày, \(E=\Theta(V^2)\), nên \(O(VE)=O(V^3)\) cũng tương đương về bậc. Trong đồ thị thưa, ma trận kề có thể làm tăng công việc vì vẫn quét nhiều ô không có cạnh.

Khi đếm số lượt quét, phải xác định đơn vị được quét là cạnh thực hay ô ma trận.

## 19. Đồ thị vô hướng và cách biểu diễn cạnh

Bellman–Ford thường được mô tả trên đồ thị có hướng. Một cạnh vô hướng \(\{u,v\}\) thường được biểu diễn thành hai cung:

\[
u\to v,\qquad v\to u
\]

có cùng trọng số.

Do đó, nếu đồ thị vô hướng có \(M\) cạnh, danh sách cung có thể có \(E=2M\) phần tử. Mỗi lượt quét xét hai hướng của mỗi cạnh.

Một lưu ý quan trọng: nếu một cạnh vô hướng có trọng số âm, biểu diễn hai hướng tạo chu trình:

\[
u\to v\to u
\]

có tổng trọng số \(2w<0\). Vì vậy, chỉ cần đi tới được một cạnh vô hướng âm là đã có chu trình âm theo mô hình đường đi cho phép quay lại cạnh đó.

Không nên dùng trực tiếp công thức đếm cạnh có hướng cho đồ thị vô hướng mà quên hệ số hai trong số cung được lưu.

## 20. Độ phức tạp thời gian

Gọi \(V\) là số đỉnh và \(E\) là số cạnh có hướng.

| Thành phần | Số lượt | Chi phí mỗi lượt | Tổng |
|---|---:|---:|---:|
| Khởi tạo dist và parent | 1 | \(O(V)\) | \(O(V)\) |
| Relaxation | Tối đa \(V-1\) | \(O(E)\) | \(O(VE)\) |
| Kiểm tra chu trình âm | 1 | \(O(E)\) | \(O(E)\) |
| Truy vết một đường đi | Sau khi tính | Tối đa \(O(V)\) | \(O(V)\) |

Tổng thời gian worst-case:

\[
O(V)+O((V-1)E)+O(E)+O(V)=O(VE)
\]

với đồ thị có ít nhất một cạnh và các đại lượng thông thường.

Nếu đồ thị thưa, \(E=O(V)\), thời gian là \(O(V^2)\).

Nếu đồ thị dày, \(E=\Theta(V^2)\), thời gian là \(O(V^3)\).

Nếu vòng relaxation dừng sớm sau \(p\) lượt, thời gian thực tế của phần chính là \(O(pE)\), cộng bước kiểm tra chu trình âm nếu có. Tuy nhiên, không được thay cận worst-case \(O(VE)\) bằng \(O(pE)\) nếu \(p\) không được giới hạn tốt hơn trong mọi đầu vào.

## 21. Độ phức tạp bộ nhớ

Nếu lưu danh sách cạnh, bộ nhớ đồ thị là \(O(V+E)\). Các mảng thuật toán cần:

- \(O(V)\) cho dist.
- \(O(V)\) cho parent.
- Một số biến điều khiển có bộ nhớ \(O(1)\).

Vì vậy, bộ nhớ phụ của phần thuật toán ngoài cấu trúc đồ thị là:

\[
O(V).
\]

Tổng bộ nhớ nếu tính cả danh sách cạnh là:

\[
O(V+E).
\]

Nếu dùng hai mảng khoảng cách cho biến thể đồng bộ, cần thêm một mảng \(O(V)\), nên bậc bộ nhớ vẫn là \(O(V)\).

Nếu lưu thêm danh sách các đỉnh bị ảnh hưởng bởi chu trình âm hoặc hàng đợi để lan truyền đánh dấu, bộ nhớ phụ vẫn không vượt \(O(V)\) ngoài cấu trúc đồ thị.

## 22. Truy vết đường đi bằng parent

Khi một cạnh \(u\to v\) làm giảm dist[v], cập nhật:

\[
parent[v]=u.
\]

Sau khi thuật toán kết thúc và không có chu trình âm ảnh hưởng đến đích, có thể truy ngược từ đích về nguồn:

~~~text
reconstructPath(target):
    path = empty list
    current = target

    while current != NONE:
        append current to path
        current = parent[current]

    reverse(path)
    return path
~~~

Nếu target không tới được từ nguồn, dist[target] vẫn là vô cực và không có đường đi hợp lệ để truy vết.

Với đồ thị không có chu trình âm đi tới được, parent thường biểu diễn một cây đường đi ngắn nhất. Khi cập nhật chỉ dùng điều kiện nhỏ hơn nghiêm ngặt, tránh cập nhật parent chỉ vì hai đường đi có cùng trọng số; điều này cũng giúp hạn chế một số vòng lặp parent không cần thiết do các cạnh trọng số 0.

Nếu có chu trình âm, parent có thể chứa chu trình. Không nên dùng thủ tục truy vết thông thường mà không giới hạn số bước hoặc kiểm tra chu trình.

## 23. Tràn số và giá trị vô cực

Cài đặt thực tế thường dùng một giá trị lớn để biểu diễn vô cực. Cần bảo đảm phép cộng không tràn:

\[
dist[u]+w(u,v).
\]

Các biện pháp:

- Chỉ cộng khi \(dist[u]\ne INF\).
- Dùng kiểu số đủ rộng cho tổng trọng số đường đi.
- Chọn INF cách xa giới hạn kiểu dữ liệu và kiểm tra trước phép cộng.
- Tránh dùng một số sentinel mà phép cộng với trọng số âm hoặc dương có thể tràn.
- Với trọng số số thực, quy định cách xử lý NaN, vô cực và sai số so sánh.

Nếu trọng số là số nguyên 64-bit nhưng đường đi có thể cộng nhiều cạnh, tổng có thể vượt miền biểu diễn dù từng trọng số riêng lẻ hợp lệ. Phân tích thuật toán cần nêu giả định về miền trọng số hoặc dùng số học có kiểm tra.

## 24. Bellman–Ford so với Dijkstra

| Tiêu chí | Bellman–Ford | Dijkstra |
|---|---|---|
| Cạnh âm | Hỗ trợ | Không bảo đảm đúng tổng quát |
| Phát hiện chu trình âm đi tới được | Có | Không |
| Cách chính | Quét toàn bộ cạnh nhiều lượt | Chọn đỉnh có khoảng cách tạm thời nhỏ nhất |
| Thời gian thường gặp | \(O(VE)\) | \(O((V+E)\log V)\) với heap nhị phân và danh sách kề |
| Phù hợp | Có cạnh âm hoặc cần phát hiện chu trình âm | Trọng số không âm và cần hiệu năng tốt hơn |

Nếu mọi trọng số không âm, Dijkstra thường là lựa chọn hiệu quả hơn. Nếu có trọng số âm, Bellman–Ford là phương án phổ biến khi cần đường đi ngắn nhất từ một nguồn.

Không nên chọn Dijkstra chỉ vì đồ thị có ít cạnh. Điều kiện dấu trọng số quan trọng hơn số lượng cạnh đối với tính đúng đắn.

## 25. Tối ưu và biến thể cần hiểu đúng

Một số cài đặt có thể cải thiện hiệu năng thực tế:

- Dừng sớm khi một lượt không có cập nhật.
- Sắp xếp cạnh theo thứ tự có lợi cho việc lan truyền, nếu chi phí sắp xếp và tính ổn định của thứ tự được cân nhắc.
- Chỉ quét các cạnh thuộc vùng đã tới được nếu cấu trúc dữ liệu cho phép.
- Dùng hàng đợi để đưa các đỉnh vừa được cải thiện vào danh sách xử lý trong biến thể kiểu SPFA.

Các tối ưu này không tự động cải thiện cận worst-case của Bellman–Ford. Đặc biệt, biến thể SPFA có thể nhanh trên một số đồ thị nhưng vẫn có trường hợp worst-case rất xấu; không được gán cho nó một bảo đảm worst-case tốt hơn chỉ từ kết quả thực nghiệm.

Khi báo cáo số lượt quét, phải chỉ rõ biến thể nào được dùng và có đếm lượt kiểm tra chu trình âm hay không.

## 26. Đo thực nghiệm số lượt quét cạnh

Để đánh giá Bellman–Ford, có thể đo:

- Số đỉnh \(V\).
- Số cạnh \(E\).
- Số lượt relaxation thực tế \(p\).
- Số cạnh được quét \(pE\).
- Số cạnh có đầu nguồn hữu hạn.
- Số lần nới lỏng thành công.
- Có hay không lượt kiểm tra chu trình âm.
- Thời gian khởi tạo, relaxation và kiểm tra riêng biệt.

Nên thử nhiều cấu trúc:

1. Đường đi dài với thứ tự cạnh thuận lợi.
2. Đường đi dài với thứ tự cạnh bất lợi.
3. Đồ thị thưa.
4. Đồ thị dày.
5. Đồ thị có nhiều đỉnh không tới được từ nguồn.
6. Đồ thị có cạnh âm nhưng không có chu trình âm.
7. Đồ thị có chu trình âm đi tới được từ nguồn.
8. Đồ thị có chu trình âm nhưng không tới được từ nguồn.

Nếu chỉ đo một thứ tự cạnh, kết quả có thể gây hiểu nhầm. Hãy xáo trộn hoặc chủ động thay đổi thứ tự cạnh để quan sát ảnh hưởng của việc cập nhật tại chỗ.

Thời gian đo không thay thế chứng minh \(V-1\) lượt. Nó giúp quan sát số lượt thực tế, chi phí cấp phát, cache và tác động của biểu diễn đồ thị.

## 27. Những lỗi thường gặp

- **Chỉ quét một lượt.** Một lượt không đủ cho đường đi có nhiều cạnh nếu thứ tự cạnh bất lợi.
- **Chạy \(V\) lượt relaxation mà không giải thích.** Giới hạn tìm đường đi là \(V-1\); lượt tiếp theo dùng để phát hiện chu trình âm.
- **Quên lượt kiểm tra chu trình âm.** Nếu cần phát hiện, phải quét thêm tối đa \(E\) cạnh.
- **Nhầm số cạnh được quét với số cập nhật thành công.** Một cạnh có thể được xét mà không làm thay đổi dist.
- **Bỏ qua cạnh có đầu nguồn vô cực.** Có thể gây sai do sentinel hoặc tràn số.
- **Cho rằng thứ tự cạnh không ảnh hưởng thời gian thực tế.** Cập nhật tại chỗ có thể lan truyền nhiều cạnh trong một lượt nếu thứ tự thuận lợi.
- **Cho rằng thứ tự cạnh thay đổi cận worst-case.** Giới hạn \(V-1\) lượt vẫn đúng.
- **Báo chu trình âm không tới được từ nguồn.** Phải kiểm tra dist[u] hữu hạn trong lượt phát hiện.
- **Dùng Dijkstra với cạnh âm.** Thuật toán không bảo đảm đúng tổng quát.
- **Không xử lý cạnh vô hướng âm.** Hai hướng của cạnh tạo chu trình âm độ dài hai.
- **Không phân biệt danh sách cạnh và ma trận kề.** Một lượt quét ma trận có thể xét \(V^2\) ô.
- **Không bảo vệ phép cộng khỏi tràn số.** Khoảng cách có thể vượt miền kiểu dữ liệu.
- **Truy vết parent khi có chu trình âm.** Mảng parent có thể chứa chu trình.
- **Coi dừng sớm là cận worst-case mới.** Dừng sớm cải thiện một số đầu vào nhưng worst-case vẫn \(O(VE)\).

## 28. Quy trình phân tích số lượt quét cạnh

Khi đọc hoặc thiết kế một cài đặt Bellman–Ford, hãy làm theo trình tự:

1. Xác định \(V\), \(E\) và cách biểu diễn cạnh.
2. Xác định đồ thị có hướng hay vô hướng; với đồ thị vô hướng, đếm số cung thực tế được lưu.
3. Xác định cách cập nhật: tại chỗ hay dùng hai mảng.
4. Xác định số lượt relaxation tối đa: \(V-1\).
5. Xác định có cờ changed để dừng sớm hay không.
6. Xác định có lượt quét riêng để phát hiện chu trình âm hay không.
7. Tính số cạnh quét: \(E\) nhân số lượt đầy đủ.
8. Tách số cạnh được quét, số lần thử relaxation và số lần cập nhật thành công.
9. Xem thứ tự cạnh để giải thích số lượt thực tế, nhưng giữ cận worst-case tổng quát.
10. Tính thêm chi phí khởi tạo, bộ nhớ, truy vết và kiểm tra tràn số.
11. Đối chiếu với Dijkstra nếu mọi trọng số không âm.
12. Khi đo thực nghiệm, thử thứ tự cạnh thuận lợi và bất lợi cùng nhiều kiểu đồ thị.

Một báo cáo tốt cần ghi rõ số lượt relaxation, số lượt kiểm tra chu trình âm và tổng số cạnh được xét, thay vì chỉ ghi một con số thời gian.

## 29. Tự kiểm tra

### Câu 1

Vì sao Bellman–Ford cần tối đa \(V-1\) lượt quét cạnh để tìm đường đi ngắn nhất khi không có chu trình âm đi tới được?

**Đáp án:** Khi không có chu trình âm đi tới được, tồn tại đường đi ngắn nhất đơn, có tối đa \(V-1\) cạnh. Mỗi lượt bảo đảm xem xét thêm ít nhất một cạnh của các đường đi, nên \(V-1\) lượt đủ.

### Câu 2

Một đồ thị có \(V=8\), \(E=12\). Nếu chạy đủ \(V-1\) lượt và thêm một lượt kiểm tra chu trình âm, tối đa có bao nhiêu lần xét cạnh?

**Đáp án:** Có \(8-1+1=8\) lượt quét, mỗi lượt 12 cạnh. Tổng là \(8\cdot12=96\) lần xét cạnh.

### Câu 3

Vì sao thứ tự cạnh có thể làm một đường đi dài được lan truyền trong một lượt?

**Đáp án:** Phiên bản cập nhật tại chỗ ghi ngay dist mới. Nếu cạnh tiếp theo dùng đỉnh vừa được cập nhật, thông tin có thể đi qua nhiều cạnh trong cùng lượt.

### Câu 4

Nếu một lượt relaxation không có cập nhật, có thể dừng sớm không?

**Đáp án:** Có. Lượt quét đầy đủ không có cập nhật đã xét mọi cạnh có đầu nguồn đi tới được và xác nhận không còn cạnh nào nới lỏng được. Lượt này đồng thời loại trừ chu trình âm đi tới được từ nguồn, nên có thể trả kết quả ngay mà không quét kiểm tra riêng lần nữa.

### Câu 5

Bellman–Ford có báo một chu trình âm nằm trong thành phần không thể đi tới từ nguồn không?

**Đáp án:** Không, nếu dùng điều kiện dist[u] hữu hạn khi kiểm tra cạnh. Muốn phát hiện chu trình âm ở mọi thành phần, cần thêm siêu nguồn nối tới mọi đỉnh hoặc khởi tạo khoảng cách mọi đỉnh bằng 0.

## Kết luận

Bellman–Ford tìm đường đi ngắn nhất từ một nguồn bằng cách nới lỏng cạnh qua tối đa \(V-1\) lượt quét. Giới hạn này xuất phát từ việc đường đi ngắn nhất hữu hạn có thể chọn là đường đi đơn, chứa không quá \(V-1\) cạnh. Mỗi lượt xét \(E\) cạnh, nên phần relaxation có worst-case \(O(VE)\). Nếu cần phát hiện chu trình âm, thuật toán quét thêm một lượt \(E\) cạnh; tổng vẫn là \(O(VE)\). Với phiên bản cập nhật tại chỗ, thứ tự cạnh có thể giúp lan truyền qua nhiều cạnh trong một lượt và giảm số lượt thực tế, nhưng không thay đổi cận worst-case. Khi phân tích, hãy tách số lượt, số cạnh quét, số lần cập nhật và lượt phát hiện chu trình âm để mô tả đúng chi phí thuật toán.
