# Floyd–Warshall và ba chiều lặp theo số đỉnh

Floyd–Warshall là thuật toán quy hoạch động tìm đường đi ngắn nhất giữa mọi cặp đỉnh trong một đồ thị có trọng số. Thuật toán biểu diễn khoảng cách bằng ma trận `dist` và lần lượt cho phép từng đỉnh trở thành đỉnh trung gian trên đường đi. Ba vòng lặp lồng nhau duyệt đỉnh trung gian `k`, đỉnh đầu `i` và đỉnh cuối `j`; mỗi tổ hợp cập nhật một giá trị bằng phép lấy nhỏ hơn giữa đường đi đã biết và đường đi qua `k`.

Với `V` đỉnh, thuật toán có thời gian `Θ(V³)` và bộ nhớ `Θ(V²)`. Thứ tự ba chiều lặp là phần quan trọng của chứng minh đúng: vòng ngoài cùng phải duyệt đỉnh trung gian. Bài học này xây dựng công thức quy hoạch động, giải thích invariant sau mỗi vòng `k`, phân tích số phép cập nhật và chỉ ra cách xử lý cạnh âm, giá trị vô cực, truy vết đường đi và chu trình âm.

## 1. Bài toán đường đi ngắn nhất mọi cặp

Cho đồ thị có hướng hoặc vô hướng:

\[
G=(V,E),
\]

trong đó mỗi cạnh `(u,v)` có trọng số `w(u,v)`. Ta cần tìm khoảng cách ngắn nhất từ mọi đỉnh `i` đến mọi đỉnh `j`.

Khác với bài toán đường đi ngắn nhất từ một nguồn, Floyd–Warshall tính đồng thời cho tất cả cặp đỉnh. Kết quả được lưu trong ma trận:

\[
dist[i][j]=\text{độ dài đường đi ngắn nhất từ }i\text{ đến }j.
\]

Nếu không có đường đi từ `i` đến `j`, ta dùng ký hiệu `INF` để biểu diễn khoảng cách vô cực.

Thuật toán áp dụng cho đồ thị có trọng số âm, miễn là đồ thị không có chu trình âm có thể tham gia vào một đường đi cần xét. Nếu có chu trình âm, khoảng cách ngắn nhất của một số cặp không có giá trị hữu hạn vì ta có thể đi vòng qua chu trình đó nhiều lần để giảm tổng trọng số không giới hạn.

## 2. Khởi tạo ma trận khoảng cách

Trước khi chạy quy hoạch động, khởi tạo ma trận `dist` kích thước `V×V`:

1. Đặt `dist[i][j]=INF` cho mọi cặp khác nhau chưa có cạnh trực tiếp.
2. Đặt `dist[i][i]=0` vì đường đi từ một đỉnh đến chính nó có độ dài bằng `0` khi chưa xét chu trình âm.
3. Với mỗi cạnh có hướng `(u,v,w)`, đặt `dist[u][v]=min(dist[u][v],w)`.
4. Với đồ thị vô hướng, mỗi cạnh `{u,v,w}` được ghi theo cả hai chiều: `dist[u][v]` và `dist[v][u]`.

Nếu có nhiều cạnh song song cùng hướng, chỉ cần giữ trọng số nhỏ nhất trong ma trận khoảng cách trực tiếp:

\[
dist[u][v]=\min\{w_1,w_2,\ldots,w_r\}.
\]

Giữ giá trị nhỏ nhất bảo đảm ma trận khởi tạo biểu diễn đúng đường đi trực tiếp tốt nhất giữa hai đỉnh.

## 3. Ý tưởng quy hoạch động: cho phép thêm đỉnh trung gian

Đánh số các đỉnh từ `1` đến `V`. Xét tập đỉnh trung gian được phép sử dụng:

\[
S_k=\{1,2,\ldots,k\}.
\]

Định nghĩa:

\[
D^{(k)}[i][j]
=\text{độ dài ngắn nhất từ }i\text{ đến }j
\]

trong các đường đi mà mọi đỉnh *nằm bên trong đường đi* đều thuộc `S_k`. Hai đầu mút `i` và `j` không bị giới hạn bởi `S_k`.

Khi `k=0`, chưa cho phép bất kỳ đỉnh trung gian nào. Đường đi hợp lệ chỉ có thể là cạnh trực tiếp hoặc đường đi rỗng từ một đỉnh đến chính nó:

\[
D^{(0)}[i][j]=
\begin{cases}
0, & i=j,\\
w(i,j), & (i,j)\in E,\\
INF, & \text{không có cạnh trực tiếp từ }i\text{ đến }j.
\end{cases}
\]

Sau đó, ở bước `k`, ta quyết định đường đi ngắn nhất từ `i` đến `j` có nên đi qua đỉnh `k` hay không.

## 4. Công thức chuyển trạng thái

Khi cho phép đỉnh `k` làm trung gian, có hai khả năng:

- **Không đi qua `k`:** Khoảng cách giữ nguyên là `D^(k-1)[i][j]`.
- **Đi qua `k`:** Đường đi được chia thành đoạn từ `i` đến `k` và đoạn từ `k` đến `j`. Các đỉnh trung gian của hai đoạn chỉ thuộc `S_(k-1)`.

Do đó:

\[
\boxed{
D^{(k)}[i][j]
=\min\left(
D^{(k-1)}[i][j],
D^{(k-1)}[i][k]+D^{(k-1)}[k][j]
\right)
}
\]

Trong cài đặt tại chỗ, ta dùng một ma trận `dist` và cập nhật:

\[
\boxed{
dist[i][j]=\min(dist[i][j],dist[i][k]+dist[k][j])
}
\]

Sau khi xử lý xong mọi cặp `(i,j)` với một giá trị `k`, các đường đi được phép dùng thêm đỉnh `k` làm trung gian. Khi vòng ngoài kết thúc ở `k=V`, mọi đỉnh đều có thể làm trung gian, nên `dist[i][j]` là khoảng cách ngắn nhất giữa mọi cặp đỉnh nếu không có chu trình âm.

## 5. Ba chiều lặp và vai trò của từng biến

Mã giả chuẩn:

```text
FLOYD-WARSHALL(dist, V):
    for k = 1 to V:
        for i = 1 to V:
            for j = 1 to V:
                if dist[i][k] != INF and dist[k][j] != INF:
                    dist[i][j] = min(
                        dist[i][j],
                        dist[i][k] + dist[k][j]
                    )

    return dist
```

Ý nghĩa ba vòng lặp:

- `k`: chọn đỉnh trung gian đang được bổ sung vào tập cho phép.
- `i`: chọn đỉnh xuất phát.
- `j`: chọn đỉnh đích.

Ở một pha cố định `k`, thuật toán xét tất cả `V²` cặp có thứ tự `(i,j)`. Mỗi cặp được kiểm tra xem đường đi `i→k→j` có ngắn hơn đường đi hiện tại hay không.

**Vòng `k` phải nằm ngoài cùng.** Sau khi hoàn thành toàn bộ cặp `(i,j)` cho `k`, pha kế tiếp mới được dùng kết quả đã xét các đỉnh `1,...,k` để cho phép thêm đỉnh `k+1`. Nếu chuyển `k` vào vòng trong cùng, các cập nhật không còn tuân theo thứ tự của quy hoạch động và có thể bỏ lỡ một đường đi cần nhiều đỉnh trung gian.

Ví dụ, nếu xử lý cặp `(1,4)` trước khi đã hoàn tất các đường đi từ `2` đến `4` và từ `1` đến `2`, cập nhật qua các đỉnh trung gian có thể chưa nhìn thấy những đoạn đường cần thiết. Thứ tự pha `k` bảo đảm mọi trạng thái của pha trước đã hoàn tất trước khi pha sau sử dụng chúng.

## 6. Invariant và chứng minh đúng

Invariant (*bất biến*) của vòng ngoài là:

> Sau khi hoàn thành pha `k`, `dist[i][j]` là độ dài ngắn nhất của đường đi từ `i` đến `j` mà mọi đỉnh trung gian đều thuộc `{1,...,k}`.

Ta chứng minh bằng quy nạp theo `k`.

### 6.1. Cơ sở quy nạp

Trước pha đầu tiên, `k=0`. Chỉ có thể dùng cạnh trực tiếp hoặc đường đi rỗng từ một đỉnh đến chính nó. Cách khởi tạo ma trận biểu diễn đúng các trường hợp này, nên invariant đúng với `k=0`.

### 6.2. Bước quy nạp

Giả sử invariant đúng sau pha `k-1`. Xét một đường đi ngắn nhất từ `i` đến `j` mà các đỉnh trung gian thuộc `{1,...,k}`.

- Nếu đường đi không dùng `k` làm đỉnh trung gian, nó đã thuộc tập đường đi hợp lệ ở pha `k-1`; giá trị tốt nhất là `dist[i][j]` hiện tại.
- Nếu đường đi dùng `k`, ta có thể tách nó tại `k` thành đoạn `i→k` và đoạn `k→j`. Vì không có chu trình âm, có thể chọn đường đi ngắn nhất không cần lặp một chu trình làm giảm vô hạn; hai đoạn có các đỉnh trung gian thuộc `{1,...,k-1}`. Theo giả thiết quy nạp, hai khoảng cách này đã được tính đúng.

Thuật toán lấy giá trị nhỏ hơn giữa hai khả năng, nên sau pha `k`, invariant vẫn đúng.

### 6.3. Kết thúc

Sau pha `V`, tập đỉnh trung gian cho phép là toàn bộ `V`. Vì thế mọi đường đi hợp lệ đều được xét và `dist[i][j]` là khoảng cách ngắn nhất giữa mọi cặp đỉnh, với điều kiện không có chu trình âm ảnh hưởng đến cặp đang xét.

## 7. Vì sao thời gian là `Θ(V³)`?

Với mỗi giá trị `k`:

- Vòng `i` chạy `V` lần.
- Với mỗi `i`, vòng `j` chạy `V` lần.
- Mỗi tổ hợp `(k,i,j)` thực hiện một số phép so sánh, kiểm tra và cộng có chi phí `Θ(1)` trong mô hình RAM.

Tổng số lần cập nhật ứng viên là:

\[
\sum_{k=1}^{V}\sum_{i=1}^{V}\sum_{j=1}^{V}1
=V\cdot V\cdot V
=V^3.
\]

Do đó:

\[
\boxed{T(V)=\Theta(V^3)}.
\]

Đây là số phép xét bộ ba chỉ số, không phải số cạnh `E`. Floyd–Warshall vẫn xét mọi cặp `(i,j)` ở mọi pha `k`, kể cả khi đồ thị thưa và có ít cạnh.

Nếu tính cả khởi tạo ma trận, ta cần `Θ(V²)` thời gian để điền `INF` và đường chéo, cộng `O(E)` để ghi cạnh. Tổng vẫn là `Θ(V³)` khi `V` đủ lớn và đồ thị có `E≤V²`.

## 8. Vì sao bộ nhớ là `Θ(V²)`?

Thuật toán lưu ma trận khoảng cách có `V×V` ô:

\[
S(V)=\Theta(V^2).
\]

Phiên bản cập nhật tại chỗ không cần lưu riêng `D^(0),D^(1),...,D^(V)`; nó tái sử dụng ma trận `dist` qua từng pha. Nếu muốn truy vết đường đi, có thể bổ sung ma trận `next` hoặc `parent`, cũng có `V²` ô. Tổng bộ nhớ vẫn là `Θ(V²)` vì chỉ thêm một số ma trận kích thước cố định.

Một phiên bản lưu toàn bộ ma trận cho mọi `k` sẽ cần `Θ(V³)` bộ nhớ, nhưng không cần thiết cho cài đặt chuẩn.

## 9. Ví dụ chạy từng pha

Xét đồ thị có hướng gồm bốn đỉnh và các cạnh:

```text
1 -> 2, weight 5
1 -> 3, weight 10
2 -> 3, weight 3
2 -> 4, weight 9
3 -> 4, weight 1
```

Ma trận ban đầu:

\[
dist^{(0)}=
\begin{bmatrix}
0&5&10&INF\\
INF&0&3&9\\
INF&INF&0&1\\
INF&INF&INF&0
\end{bmatrix}
\]

### 9.1. Pha `k=1`

Thử đi qua đỉnh `1`. Không có đường đi mới nào ngắn hơn được tạo ra, nên ma trận không đổi.

### 9.2. Pha `k=2`

Xét đường đi từ `1` đến `3` qua `2`:

\[
dist[1][2]+dist[2][3]=5+3=8.
\]

Vì `8<10`, cập nhật `dist[1][3]=8`. Đường đi từ `1` đến `4` qua `2` có độ dài `5+9=14`, tốt hơn `INF`, nên cập nhật `dist[1][4]=14`.

### 9.3. Pha `k=3`

Xét đường đi từ `1` đến `4` qua `3`:

\[
dist[1][3]+dist[3][4]=8+1=9.
\]

Vì `9<14`, cập nhật `dist[1][4]=9`. Tương tự, đường đi từ `2` đến `4` qua `3` có độ dài `3+1=4`, tốt hơn `9`, nên `dist[2][4]=4`.

### 9.4. Pha `k=4` và kết quả

Không có cập nhật tốt hơn. Ma trận khoảng cách cuối cùng:

\[
dist=
\begin{bmatrix}
0&5&8&9\\
INF&0&3&4\\
INF&INF&0&1\\
INF&INF&INF&0
\end{bmatrix}
\]

Đường đi ngắn nhất từ `1` đến `4` là `1→2→3→4`, có tổng trọng số `5+3+1=9`.

## 10. Xử lý `INF` an toàn

Trong chương trình, `INF` thường được biểu diễn bằng một số nguyên lớn. Không nên luôn tính `INF + dist[k][j]`, vì phép cộng có thể tràn số hoặc làm giá trị vô cực biến thành một số âm nhỏ.

Hãy kiểm tra cả hai đoạn đường đều tồn tại trước khi cộng:

```text
if dist[i][k] != INF and dist[k][j] != INF:
    candidate = dist[i][k] + dist[k][j]
    if candidate < dist[i][j]:
        dist[i][j] = candidate
```

Giá trị `INF` phải đủ lớn so với tổng trọng số đường đi hữu hạn tối đa có thể xuất hiện, nhưng vẫn đủ nhỏ để cộng hai khoảng cách hữu hạn không gây tràn kiểu số. Nếu trọng số và số đỉnh lớn, dùng kiểu số rộng hơn hoặc kiểm tra tràn trước phép cộng.

Với trọng số âm, kiểu lưu khoảng cách phải là kiểu số có dấu. Không được dùng kiểu unsigned nếu cần biểu diễn giá trị âm.

## 11. Truy vết đường đi bằng ma trận `next`

Ma trận `dist` chỉ cho biết độ dài ngắn nhất. Nếu cần khôi phục chuỗi đỉnh, có thể duy trì thêm `next[i][j]`: đỉnh kế tiếp sau `i` trên đường đi ngắn nhất hiện biết từ `i` đến `j`.

Khởi tạo:

- Nếu có cạnh trực tiếp `i→j`, đặt `next[i][j]=j`.
- Nếu không có đường đi trực tiếp, đặt `next[i][j]=NIL`.
- Với `i=j`, có thể đặt `next[i][i]=i` hoặc dùng quy ước riêng cho đường đi rỗng.

Khi tìm được đường đi tốt hơn qua `k`, cập nhật:

```text
if dist[i][k] != INF and dist[k][j] != INF:
    candidate = dist[i][k] + dist[k][j]
    if candidate < dist[i][j]:
        dist[i][j] = candidate
        next[i][j] = next[i][k]
```

Để dựng đường đi từ `i` đến `j`:

```text
PATH(i, j):
    if next[i][j] == NIL:
        return no path

    path = [i]
    while i != j:
        i = next[i][j]
        append i to path
    return path
```

Việc khôi phục một đường đi có `r` cạnh tốn `O(r)` thời gian. Ma trận `next` dùng thêm `Θ(V²)` bộ nhớ, nên tổng bộ nhớ vẫn là `Θ(V²)`. Nếu có chu trình âm ảnh hưởng đến cặp đang xét, không thể khôi phục một đường đi ngắn nhất hữu hạn cho cặp đó.

## 12. Cạnh âm và chu trình âm

Floyd–Warshall xử lý được cạnh có trọng số âm. Khác với Dijkstra, thuật toán không yêu cầu mọi trọng số cạnh không âm. Tuy nhiên, điều kiện quan trọng là không có chu trình âm làm cho khoảng cách cần tính không bị chặn dưới.

Sau khi hoàn thành các pha, nếu tồn tại đỉnh `v` sao cho:

\[
dist[v][v]<0,
\]

thì đồ thị có chu trình âm đi qua hoặc liên quan đến `v`.

Đối với một cặp `(i,j)`, nếu có thể đi từ `i` đến một đỉnh `v` thuộc chu trình âm và từ `v` đi tiếp đến `j`, thì không tồn tại khoảng cách ngắn nhất hữu hạn cho cặp đó. Ta có thể phát hiện các cặp bị ảnh hưởng bằng điều kiện:

\[
dist[v][v]<0,\quad dist[i][v]<INF,\quad dist[v][j]<INF.
\]

Khi cả ba điều kiện đúng, đường đi từ `i` đến `j` có thể đi qua chu trình âm tùy ý nhiều lần để giảm tổng trọng số. Một ứng dụng có thể đánh dấu kết quả cặp đó là `-INF` hoặc “không có cận dưới hữu hạn”, theo quy ước đầu ra.

Không nên kết luận mọi cặp đỉnh đều bị ảnh hưởng chỉ vì đồ thị có một chu trình âm. Chỉ các cặp có thể đi tới chu trình âm và đi tiếp từ chu trình đó tới đích mới bị ảnh hưởng.

## 13. Các lưu ý khi cài đặt

- **Thứ tự vòng lặp:** Đặt `k` ở vòng ngoài cùng để giữ invariant theo tập đỉnh trung gian.
- **Đánh số đỉnh:** Nếu dùng mảng từ `0` đến `V-1`, điều chỉnh miền vòng lặp nhất quán.
- **Đồ thị vô hướng:** Ghi mỗi cạnh theo cả hai chiều.
- **Cạnh song song:** Lưu trọng số nhỏ nhất cho cặp có hướng tương ứng.
- **Đường đi rỗng:** Đặt đường chéo `dist[i][i]=0`.
- **Cạnh tự nối âm:** Giữ giá trị âm thay vì ghi đè bằng `0`, để phát hiện chu trình âm.
- **Vô cực:** Kiểm tra hai đoạn tồn tại trước khi cộng và tránh tràn số.
- **Trọng số âm:** Dùng kiểu số có dấu.
- **Truy vết:** Cập nhật `next` cùng lúc với `dist` khi tìm được đường đi tốt hơn.
- **Chu trình âm:** Kiểm tra đường chéo sau khi chạy và xác định các cặp bị ảnh hưởng.

## 14. So sánh với các thuật toán đường đi ngắn khác

Floyd–Warshall là lựa chọn tự nhiên khi cần khoảng cách giữa mọi cặp đỉnh và số đỉnh không quá lớn. Một số phương pháp khác phù hợp với mô hình đầu vào khác:

| Thuật toán | Bài toán | Điều kiện trọng số | Thời gian điển hình |
|---|---|---|---|
| BFS | Một nguồn hoặc nhiều nguồn trong đồ thị không trọng số | Mọi cạnh có chi phí bằng nhau | `O(V+E)` cho một nguồn |
| Dijkstra | Một nguồn | Không có cạnh âm | `O((V+E)log V)` với heap phù hợp |
| Bellman–Ford | Một nguồn | Cho phép cạnh âm, phát hiện chu trình âm có thể đạt tới | `O(VE)` |
| Floyd–Warshall | Mọi cặp | Cho phép cạnh âm nếu không có chu trình âm ảnh hưởng | `Θ(V³)` |

Nếu chỉ cần khoảng cách từ một nguồn hoặc đồ thị rất thưa, chạy thuật toán một nguồn nhiều lần có thể tiết kiệm hơn. Floyd–Warshall có ưu điểm là mã ngắn, ma trận truy cập trực tiếp và xử lý mọi cặp trong một quy trình thống nhất; đổi lại thời gian khối lập phương và bộ nhớ ma trận bình phương khiến nó ít phù hợp với đồ thị rất lớn.

## 15. Quy trình phân tích độ phức tạp

Khi phân tích Floyd–Warshall, hãy thực hiện:

1. Xác định `V` là số đỉnh và `E` là số cạnh.
2. Đếm chi phí tạo ma trận và đưa cạnh vào ma trận: `Θ(V²+E)`.
3. Xác định số pha của vòng ngoài: `V`.
4. Với mỗi pha, đếm `V` lựa chọn đỉnh xuất phát và `V` lựa chọn đỉnh đích.
5. Xác nhận mỗi bộ ba `(k,i,j)` thực hiện số thao tác hằng số.
6. Suy ra tổng số cập nhật ứng viên là `V³` và thời gian `Θ(V³)`.
7. Đếm `V²` ô của ma trận khoảng cách và mọi ma trận phụ cố định để suy ra bộ nhớ `Θ(V²)`.
8. Nêu giả định về kiểu số, `INF`, trọng số âm và chu trình âm.
9. Nếu cần truy vết đường đi, tính thêm `Θ(V²)` bộ nhớ và `O(r)` thời gian để dựng đường đi có `r` cạnh.

## 16. Những lỗi thường gặp

- **Đổi thứ tự vòng lặp tùy ý:** Đưa `k` vào vòng trong có thể làm mất bảo đảm các pha quy hoạch động được xử lý đúng thứ tự.
- **Kết luận `O(V²)` vì chỉ có ma trận:** Bộ nhớ là `Θ(V²)`, nhưng thời gian có ba vòng lặp nên là `Θ(V³)`.
- **Nhầm số cạnh với số đỉnh:** Số lần cập nhật của Floyd–Warshall phụ thuộc `V³`, không phải `E³`.
- **Cộng với `INF`:** Có thể gây tràn số hoặc tạo khoảng cách giả.
- **Không đặt đường chéo bằng 0:** Làm sai các đường đi rỗng và có thể ảnh hưởng kết quả.
- **Không xử lý cạnh song song:** Cần giữ cạnh trực tiếp có trọng số nhỏ nhất.
- **Cho rằng không xử lý được cạnh âm:** Floyd–Warshall cho phép cạnh âm; vấn đề cần kiểm tra là chu trình âm.
- **Coi mọi đồ thị có chu trình âm đều làm mọi cặp vô hạn âm:** Chỉ các cặp có thể đi qua chu trình âm trên hành trình từ nguồn tới đích mới bị ảnh hưởng.
- **Bỏ qua chi phí khởi tạo:** Khởi tạo `V²` ô là một phần của thời gian và bộ nhớ.
- **Lưu mọi lớp `D^(k)` không cần thiết:** Cài đặt tại chỗ chỉ cần một ma trận khoảng cách.
- **Truy vết bằng cách chỉ nhìn khoảng cách:** Muốn khôi phục đường đi cần lưu thông tin `next` hoặc `parent` trong quá trình cập nhật.

## 17. Kết luận

Floyd–Warshall giải bài toán đường đi ngắn nhất mọi cặp bằng quy hoạch động trên tập đỉnh trung gian được phép. Trạng thái `D^(k)[i][j]` mô tả đường đi ngắn nhất từ `i` đến `j` chỉ dùng các đỉnh `1,...,k` làm trung gian; chuyển trạng thái lấy nhỏ hơn giữa đường đi không qua `k` và đường đi qua `k`.

Ba vòng lặp `k-i-j` thực hiện `V³` lần xét bộ ba chỉ số, nên thời gian là `Θ(V³)`. Ma trận khoảng cách và ma trận truy vết tùy chọn đều có kích thước `V×V`, nên bộ nhớ là `Θ(V²)`. Để cài đặt đúng, cần giữ `k` ở vòng ngoài cùng, khởi tạo đường chéo và cạnh trực tiếp chính xác, kiểm tra `INF` trước phép cộng, đồng thời phát hiện chu trình âm sau khi hoàn tất.
