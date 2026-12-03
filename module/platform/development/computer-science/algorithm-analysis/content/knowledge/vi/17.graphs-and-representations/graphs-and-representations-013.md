# Phân biệt đồ thị thưa, đồ thị dày và việc thay E bằng V²

Khi phân tích thuật toán trên đồ thị, thời gian chạy thường được biểu diễn theo hai tham số: số đỉnh `V` và số cạnh `E`. Hai đồ thị có cùng số đỉnh vẫn có thể có số cạnh rất khác nhau, vì vậy chỉ dùng `V` có thể che khuất chi phí thực tế. Đồ thị thưa có số cạnh nhỏ so với `V²`; đồ thị dày có số cạnh cùng bậc với `V²`.

Với đồ thị đơn, số cạnh tối đa bị giới hạn bởi một hàm bậc hai theo số đỉnh. Vì thế, trong một số biểu thức cận trên, ta có thể thay `E` bằng `V²`. Nhưng phép thay này thường làm mất thông tin về độ thưa và có thể tạo ra một cận lỏng. Cần phân biệt ba phát biểu: giữ `E` để mô tả tổng quát, dùng `V²` làm cận trên cho mọi đồ thị đơn, và dùng `Θ(V²)` khi đang xét đồ thị dày.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích hiệu năng thuật toán theo kích thước đầu vào, cấu trúc dữ liệu và mô hình chi phí. Bài học này giải thích quan hệ giữa `V` và `E`, định nghĩa đồ thị thưa/dày, ảnh hưởng của biểu diễn danh sách kề và ma trận kề, đồng thời chỉ ra khi nào việc thay `E` bằng `V²` là hợp lý.

## 1. Hai tham số cơ bản của đồ thị

Một đồ thị thường được ký hiệu:

\[
G=(V,E)
\]

Trong đó:

- `V` là tập đỉnh; `|V|` hoặc `V` trong biểu thức độ phức tạp thường chỉ số lượng đỉnh.
- `E` là tập cạnh; `|E|` hoặc `E` thường chỉ số lượng cạnh.

Một thuật toán có thể cần xử lý tất cả đỉnh, tất cả cạnh hoặc cả hai. Ví dụ, duyệt BFS/DFS bằng danh sách kề thường có thời gian `O(V+E)`: mỗi đỉnh được thăm một lần và mỗi cạnh được xét một số lần hằng số.

Không nên mặc định `E=V`. Cây có `V-1` cạnh, đường đi có `V-1` cạnh, nhưng đồ thị đầy đủ có số cạnh tỷ lệ với `V²`. Quan hệ giữa hai tham số phụ thuộc cấu trúc đồ thị và giả định về loại đồ thị.

## 2. Vì sao đồ thị đơn có E = O(V²)?

Trong phân tích cơ bản, ta thường giả sử đồ thị **đơn**: không có cạnh song song và không có khuyên (cạnh nối một đỉnh với chính nó). Khi đó, mỗi cặp đỉnh chỉ có thể tạo tối đa một cạnh trong đồ thị vô hướng.

Với đồ thị vô hướng đơn có `V` đỉnh, số cạnh tối đa là:

\[
E_{max}=\binom{V}{2}=\frac{V(V-1)}{2}
\]

Do đó:

\[
0\leq E\leq\frac{V(V-1)}{2}=O(V^2)
\]

Với đồ thị có hướng đơn không có khuyên, mỗi cặp có thứ tự `(u,v)` với `u≠v` có thể là một cung, nên:

\[
E_{max}=V(V-1)=O(V^2)
\]

Nếu đồ thị có hướng cho phép khuyên, số cung tối đa là `V²`. Các biến thể có trọng số vẫn tuân theo giới hạn số cạnh nếu chúng là đồ thị đơn; trọng số thay đổi dữ liệu cạnh, không làm tăng số cặp cạnh có thể có.

Giới hạn `E=O(V²)` không đúng với mọi mô hình đồ thị. Nếu cho phép nhiều cạnh song song giữa cùng một cặp đỉnh, số cạnh có thể lớn hơn `V²` tùy theo dữ liệu. Vì vậy, trước khi thay `E` bằng `V²`, cần xác nhận giả định đồ thị đơn hoặc có một giới hạn tương đương cho số cạnh.

## 3. Đồ thị thưa và đồ thị dày

Hai thuật ngữ này mô tả mật độ cạnh so với số cạnh tối đa có thể có.

**Đồ thị thưa (sparse graph)** có số cạnh nhỏ so với `V²`. Một định nghĩa chặt thường dùng trong phân tích thuật toán là:

\[
E=O(V)
\]

Ví dụ: cây, rừng, đường đi và nhiều mạng có số liên kết trên mỗi đỉnh bị chặn bởi một hằng số. Một số tài liệu dùng khái niệm thưa rộng hơn, chẳng hạn `E=O(V\log V)` hoặc bất kỳ trường hợp nào mà `E/V²` tiến về `0`. Vì thế, khi cần độ chính xác, nên nêu điều kiện tăng trưởng thay vì chỉ ghi từ “thưa”.

**Đồ thị dày (dense graph)** có số cạnh cùng bậc với số cạnh tối đa:

\[
E=\Theta(V^2)
\]

Ví dụ điển hình là đồ thị đầy đủ, trong đó mọi cặp đỉnh khác nhau đều nối với nhau. Đồ thị dày không nhất thiết phải đầy đủ; chỉ cần số cạnh là một tỷ lệ không suy giảm về `0` của `V²` khi `V` tăng.

| Loại đồ thị | Quan hệ thường dùng | Ví dụ |
|---|---|---|
| Rất thưa | `E=O(V)` | Cây, đường đi, mạng có bậc đỉnh bị chặn |
| Thưa theo nghĩa rộng | `E=o(V²)` | Có thể gồm `E=O(V log V)` |
| Dày | `E=Θ(V²)` | Đồ thị có tỷ lệ lớn các cặp đỉnh được nối |
| Đầy đủ vô hướng | `E=V(V-1)/2` | Mọi cặp đỉnh khác nhau đều có cạnh |

Các nhóm này mô tả tốc độ tăng, không phải một ngưỡng số học cố định. Một đồ thị có một triệu cạnh có thể được xem là thưa hoặc dày tùy số đỉnh và mô hình cạnh tối đa.

## 4. Mật độ đồ thị

Với đồ thị vô hướng đơn không có khuyên, mật độ được định nghĩa:

\[
\rho=\frac{E}{\binom{V}{2}}
      =\frac{2E}{V(V-1)}
\]

Mật độ nằm trong khoảng `0` đến `1`. Đồ thị đầy đủ có `ρ=1`. Nếu `E=O(V)`, mật độ là `O(1/V)` và tiến về `0` khi `V` tăng. Nếu `E=Θ(V²)`, mật độ có bậc hằng số; trong trường hợp dày theo nghĩa mật độ bị chặn dưới bởi một hằng số dương, `ρ` không tiến về `0`.

Với đồ thị có hướng đơn không có khuyên, có thể định nghĩa:

\[
\rho=\frac{E}{V(V-1)}
\]

Không nên so sánh mật độ giữa đồ thị có hướng và vô hướng mà quên mẫu số tối đa khác nhau. Khi bài toán cho biết rõ `V` và `E`, giữ nguyên hai tham số thường dễ hiểu hơn việc chỉ gắn nhãn thưa hoặc dày.

## 5. Khi nào có thể thay E bằng V²?

Giả sử một thuật toán có thời gian:

\[
T(V,E)=O(V+E)
\]

Với đồ thị đơn, `E=O(V²)`, do đó:

\[
T(V,E)=O(V+V^2)=O(V^2)
\]

Phép thay này hợp lệ nếu mục tiêu là một cận trên chỉ theo `V`, áp dụng cho mọi đồ thị đơn. Nhưng nó không cho biết thuật toán chạy nhanh đến đâu trên đồ thị thưa.

Ba cách phát biểu cần phân biệt:

- **Cận tổng quát:** `O(V+E)` giữ lại thông tin về số cạnh thực tế.
- **Cận trên theo V:** `O(V²)` đúng với mọi đồ thị đơn vì `E=O(V²)`.
- **Kết quả trên đồ thị dày:** nếu `E=Θ(V²)` và thuật toán thực sự có chi phí `Θ(V+E)`, thời gian là `Θ(V²)`.

Không thể tự đổi `O(V+E)` thành `Θ(V²)` cho mọi đồ thị. Với đồ thị thưa, `E` có thể chỉ là `O(V)`, nên `O(V+E)=O(V)`; cận `O(V²)` vẫn đúng nhưng không chặt.

### Ví dụ so sánh

Giả sử có `V` đỉnh:

| Cấu trúc | Số cạnh | Thời gian BFS/DFS bằng danh sách kề |
|---|---:|---:|
| Cây liên thông | `V-1` | `Θ(V)` |
| Đồ thị thưa với `E=O(V)` | `O(V)` | `O(V)` |
| Đồ thị dày | `Θ(V²)` | `Θ(V²)` nếu duyệt hết các cạnh |
| Đồ thị đầy đủ | `V(V-1)/2` | `Θ(V²)` |

Nếu chỉ báo cáo `O(V²)` cho tất cả các hàng, ta mất khả năng thấy BFS/DFS có thể tuyến tính theo `V` trên cây hoặc đồ thị thưa.

## 6. Ví dụ: BFS và DFS với danh sách kề

Danh sách kề lưu các láng giềng của từng đỉnh. Tổng số phần tử trong các danh sách là `2E` với đồ thị vô hướng và `E` với đồ thị có hướng, nếu mỗi cạnh được lưu một lần theo hướng tương ứng.

Trong BFS hoặc DFS:

- Mỗi đỉnh được đánh dấu và đưa vào hàng đợi/ngăn xếp hoặc ngăn xếp đệ quy tối đa một số lần hằng số.
- Khi xử lý một đỉnh, thuật toán duyệt danh sách láng giềng của đỉnh đó.
- Tổng độ dài các danh sách kề được duyệt tỷ lệ với `E`.

Vì vậy:

\[
T_{BFS/DFS}(V,E)=O(V+E)
\]

Nếu đồ thị liên thông và thuật toán duyệt toàn bộ thành phần, nó thăm `V` đỉnh. Nếu đồ thị có nhiều thành phần, để duyệt toàn bộ đồ thị, ta cần vòng lặp ngoài khởi động BFS/DFS từ mỗi đỉnh chưa thăm; tổng thời gian vẫn là `O(V+E)`.

Với đồ thị đơn dày, `E=Θ(V²)`, nên biểu thức trở thành `O(V²)`. Với đồ thị thưa có `E=O(V)`, biểu thức là `O(V)`. Giữ `V+E` là cách phát biểu tổng quát và chặt hơn.

## 7. Biểu diễn ma trận kề và danh sách kề

Số cạnh ảnh hưởng cả thời gian thuật toán lẫn lượng bộ nhớ của biểu diễn đồ thị.

### Danh sách kề

Với mỗi đỉnh, lưu danh sách các đỉnh kề:

```text
0: 1, 3
1: 0, 2
2: 1
3: 0
```

Đặc điểm:

- Bộ nhớ là `Θ(V+E)`.
- Duyệt mọi láng giềng của `u` tốn `Θ(deg(u))`.
- Duyệt toàn bộ cạnh tốn `Θ(V+E)` nếu tính cả các danh sách rỗng.
- Kiểm tra có cạnh `u-v` có thể tốn `O(deg(u))` với danh sách thường; dùng cấu trúc băm có thể cho thời gian kỳ vọng `O(1)`.

Danh sách kề thường phù hợp với đồ thị thưa vì chỉ lưu những cạnh thực sự tồn tại.

### Ma trận kề

Ma trận kề `A` có `V` hàng và `V` cột; `A[u][v]` cho biết có cạnh từ `u` đến `v` hay không:

```text
    0  1  2  3
0   0  1  0  1
1   1  0  1  0
2   0  1  0  0
3   1  0  0  0
```

Đặc điểm:

- Bộ nhớ là `Θ(V²)` dù đồ thị có ít cạnh.
- Kiểm tra có cạnh giữa hai đỉnh xác định tốn `Θ(1)` theo truy cập mảng.
- Duyệt láng giềng của một đỉnh cần quét cả hàng, tốn `Θ(V)`.
- Duyệt toàn bộ ma trận tốn `Θ(V²)`.

Ma trận kề có thể phù hợp với đồ thị dày hoặc bài toán cần kiểm tra cạnh rất thường xuyên. Trên đồ thị thưa, nó có thể lãng phí bộ nhớ và thời gian quét các ô không có cạnh.

| Thao tác | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Bộ nhớ | `Θ(V+E)` | `Θ(V²)` |
| Duyệt láng giềng của một đỉnh | `Θ(deg(u))` | `Θ(V)` |
| Kiểm tra một cạnh | `O(deg(u))` thường gặp | `Θ(1)` |
| Duyệt toàn bộ đồ thị | `Θ(V+E)` | `Θ(V²)` |

## 8. Đồ thị thưa và dày có thể làm thay đổi lựa chọn thuật toán

Một thuật toán có thể có nhiều biến thể với chi phí khác nhau tùy `E`.

Ví dụ, với bài toán đường đi ngắn nhất một nguồn có trọng số không âm:

- Dijkstra dùng danh sách kề và heap nhị phân có cận thường viết `O((V+E) log V)`.
- Dijkstra dùng ma trận kề và cách chọn đỉnh chưa xử lý bằng quét tuyến tính có thời gian `O(V²)`.

Trên đồ thị thưa, `E=O(V)`, cách dùng danh sách kề và heap thường có cận `O(V log V)`, thấp hơn `O(V²)` khi `V` lớn. Trên đồ thị dày, `E=Θ(V²)`, cận heap nhị phân trở thành `O(V² log V)`, trong khi phiên bản ma trận có cận `O(V²)`; phiên bản ma trận có thể phù hợp hơn theo bậc trong mô hình này.

Đây là ví dụ minh họa cho việc lựa chọn cấu trúc dữ liệu theo mật độ. Kết luận cụ thể còn phụ thuộc cách cài đặt heap, loại trọng số, yêu cầu đầu ra và các hằng số thực thi.

## 9. Không phải thuật toán nào cũng cần duyệt toàn bộ cạnh

Nếu một thuật toán có thời gian `O(V+E)`, việc thay `E` bằng `V²` cho cận theo `V` là hợp lệ với đồ thị đơn. Nhưng một số thuật toán không cần đọc mọi cạnh hoặc có chi phí phụ thuộc cấu trúc khác. Trong trường hợp đó, không nên suy ra cận chặt chỉ từ số cạnh tối đa.

Ví dụ:

- Kiểm tra một cạnh trong ma trận kề có thể `O(1)` dù toàn đồ thị có `Θ(V²)` cạnh.
- Duyệt một thành phần nhỏ từ nguồn có thể chỉ xử lý `V_r` đỉnh và `E_r` cạnh đạt tới, với chi phí `O(V_r+E_r)` nếu cấu trúc lưu trữ cho phép bắt đầu trực tiếp từ nguồn.
- Một thuật toán chỉ đọc danh sách cạnh có thể có chi phí `O(E)` mà không cần quét mọi cặp đỉnh.

Khi chuyển sang cận chỉ theo `V`, phải xuất phát từ biểu thức thời gian đã chứng minh và thay cận cho `E`; không nên nhìn thấy đồ thị dày rồi mặc định mọi thuật toán đều cần `Θ(V²)` thao tác.

## 10. Đồ thị nhiều cạnh song song và giới hạn của E ≤ V²

Giới hạn `E=O(V²)` dựa trên giả định mỗi cặp đỉnh có số cạnh bị chặn, như đồ thị đơn. Với **đa đồ thị** (multigraph), nhiều cạnh song song có thể nối cùng một cặp đỉnh. Khi đó, `E` có thể lớn hơn `V²` nếu số cạnh song song không bị giới hạn.

Ví dụ, một đồ thị chỉ có hai đỉnh nhưng có một triệu cạnh song song giữa chúng có `V=2` và `E=10^6`. Vì vậy, không thể dùng `E≤V²` cho mô hình này.

Nếu bài toán cho phép đa cạnh nhưng giới hạn số cạnh song song tối đa là `k`, ta có thể có cận `E=O(kV²)` trong mô hình phù hợp. Nếu `k` là hằng số, bậc theo `V` vẫn là `O(V²)`; nếu `k` tăng theo đầu vào, phải giữ tham số đó.

Khuyên (self-loop) cũng ảnh hưởng công thức số cạnh tối đa nhưng vẫn không làm vượt bậc `V²` trong đồ thị đơn có hướng hoặc vô hướng với tối đa một khuyên trên mỗi đỉnh. Điều quan trọng là phải nêu rõ quy ước đồ thị trước khi dùng giới hạn.

## 11. Cách trình bày độ phức tạp theo loại đồ thị

Một kết quả phân tích rõ ràng có thể được trình bày theo ba tầng:

1. **Công thức theo `V` và `E`:** ví dụ `O(V+E)`. Đây thường là mô tả hữu ích nhất cho mọi đồ thị trong mô hình đã chọn.
2. **Trường hợp thưa:** thay giả định `E=O(V)` để suy ra `O(V)` nếu công thức ban đầu là `O(V+E)`.
3. **Trường hợp dày:** thay `E=Θ(V²)` để suy ra `O(V²)` hoặc `Θ(V²)` nếu đã có cả cận dưới tương ứng.

Nếu chỉ muốn một cận trên theo số đỉnh cho mọi đồ thị đơn, có thể dùng `E=O(V²)`. Hãy ghi rõ đây là cận trên tổng quát, không phải giả định mọi đồ thị đều dày.

Ví dụ báo cáo tốt:

> BFS dùng danh sách kề có thời gian `O(V+E)`. Với đồ thị thưa `E=O(V)`, thời gian là `O(V)`. Với đồ thị dày `E=Θ(V²)`, thời gian là `Θ(V²)` nếu thuật toán duyệt toàn bộ cạnh. Do đồ thị đơn có `E=O(V²)`, cận trên chỉ theo `V` cho mọi trường hợp là `O(V²)`.

## 12. Những lỗi thường gặp

- **Luôn thay `E` bằng `V²`:** cận có thể đúng nhưng quá lỏng trên đồ thị thưa.
- **Đồng nhất `E=O(V²)` với `E=Θ(V²)`:** bất đẳng thức trên chỉ là cận tối đa; chỉ đồ thị dày mới có số cạnh cùng bậc `V²`.
- **Cho rằng mọi đồ thị có `E≤V²`:** điều này cần giả định đồ thị đơn hoặc giới hạn cạnh song song.
- **Chỉ dùng `V` khi thuật toán phụ thuộc mạnh vào cạnh:** có thể che mất khác biệt giữa cây và đồ thị đầy đủ.
- **Nhầm số cạnh tối đa của đồ thị có hướng và vô hướng:** hệ số khác nhau, dù cùng bậc `V²`.
- **Cho rằng ma trận kề tiết kiệm cho đồ thị thưa:** ma trận luôn có `V²` ô.
- **Cho rằng danh sách kề kiểm tra cạnh luôn `O(1)`:** danh sách thường phải tìm trong các láng giềng; hash set có giả định riêng.
- **Kết luận thuật toán dày luôn có thời gian `Θ(V²)`:** chỉ đúng nếu cấu trúc thao tác của thuật toán thật sự buộc nó thực hiện số công việc tương ứng.
- **Bỏ qua số đỉnh cô lập:** nhiều thuật toán vẫn phải khởi tạo hoặc duyệt `V` đỉnh ngay cả khi `E` nhỏ.

Khi phân tích đồ thị, hãy giữ `V` và `E` riêng cho đến khi đã xác định giả định về mật độ. Với đồ thị đơn, `E=O(V²)` cho phép chuyển một cận theo `V,E` thành cận chỉ theo `V`, nhưng kết quả đó có thể lỏng. Đồ thị thưa thường cần biểu thức giữ `E`, còn đồ thị dày có `E=Θ(V²)` nên nhiều thuật toán duyệt cạnh đạt thời gian bậc hai. Việc chọn danh sách kề hay ma trận kề cũng nên dựa trên mật độ và những thao tác mà thuật toán thực hiện thường xuyên.
