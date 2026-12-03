# Logarit lặp và hàm nghịch đảo Ackermann ở mức định hướng

Trong phân tích thuật toán, một số hàm tăng chậm đến mức gần như không thay đổi trong mọi kích thước đầu vào có thể gặp trong thực tế. Hai ví dụ tiêu biểu là logarit lặp `log* n` và hàm nghịch đảo Ackermann `α(n)`. Chúng vẫn tăng khi `n` tiến tới vô hạn, nhưng tốc độ tăng chậm hơn rất nhiều so với `log n`, `log log n` và các hàm quen thuộc khác.

Những hàm này xuất hiện trong phân tích các thuật toán có cấu trúc nhiều tầng hoặc thao tác được cải thiện lặp đi lặp lại. Logarit lặp mô tả số lần cần lấy logarit để đưa một giá trị về nhỏ; hàm nghịch đảo Ackermann xuất hiện trong các cận khấu hao rất nhỏ, nổi tiếng nhất là phân tích cấu trúc tập hợp rời nhau (Disjoint Set Union, DSU hay Union-Find).

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá thời gian và bộ nhớ theo quy mô đầu vào bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất. Bài học này giới thiệu trực giác, định nghĩa và nơi sử dụng của `log* n` và `α(n)`, giúp đọc các biểu thức độ phức tạp có những hàm tăng rất chậm.

## 1. Logarit lặp là gì?

Logarit lặp, ký hiệu `log* n` (đọc là “log-star của n”), là số lần cần áp dụng logarit cơ số 2 liên tiếp cho đến khi kết quả không lớn hơn `1`.

Với `n > 1`, ta thực hiện:

\[
n,\quad \log_2 n,\quad \log_2(\log_2 n),\quad \ldots
\]

và dừng khi giá trị nhận được `≤ 1`. Đặt `log* n = 0` khi `0 < n ≤ 1`. Ví dụ:

\[
\log^* 16 = 3
\]

vì:

\[
16 \xrightarrow{\log_2} 4
\xrightarrow{\log_2} 2
\xrightarrow{\log_2} 1
\]

Có ba lần lấy logarit để đạt ngưỡng dừng.

### Định nghĩa bằng ngưỡng

Ta có thể mô tả `log* n` bằng một dãy ngưỡng:

\[
L_0 = 1, \qquad L_{k+1} = 2^{L_k}
\]

Khi đó `log* n` là số nguyên nhỏ nhất `k` sao cho `n ≤ L_k`. Một số khoảng giá trị:

| Kích thước `n` | `log* n` |
|---|---:|
| `0 < n ≤ 1` | 0 |
| `1 < n ≤ 2` | 1 |
| `2 < n ≤ 4` | 2 |
| `4 < n ≤ 16` | 3 |
| `16 < n ≤ 65.536` | 4 |
| `65.536 < n ≤ 2^65536` | 5 |

Các ngưỡng tăng cực nhanh. Chỉ cần năm lần lấy logarit đã đủ xử lý các giá trị lớn hơn rất nhiều so với kích thước dữ liệu thường gặp trong ứng dụng.

### Cách tính về mặt khái niệm

```python
from math import log2

def log_star(n):
    count = 0
    while n > 1:
        n = log2(n)
        count += 1
    return count
```

Đoạn mã minh họa trực tiếp định nghĩa cho giá trị số có thể biểu diễn trong môi trường tính toán. Với số nguyên cực lớn hoặc phép tính chính xác cao, cách cài đặt cần xử lý riêng vấn đề biểu diễn số và độ chính xác; mã minh họa không phải một triển khai số học tùy ý.

## 2. Vì sao log* tăng chậm?

Logarit đã tăng chậm hơn mọi hàm lũy thừa dương `n^c` với `c > 0`. Logarit lặp còn nhỏ hơn nhiều: mỗi lần áp dụng logarit làm giảm mạnh kích thước của đối số, rồi số lần lặp cần thiết được đếm bằng một số nguyên nhỏ.

Điểm quan trọng là `log* n` vẫn không phải hàm hằng. Với mọi số nguyên `k`, ta có thể dựng một ngưỡng `L_k` đủ lớn để `log* n` đạt ít nhất `k`. Do đó, khi `n` tiến tới vô hạn, `log* n` cũng tiến tới vô hạn, chỉ là rất chậm.

Đổi cơ số logarit từ `2` sang một cơ số cố định `b > 1` chỉ làm thay đổi `log* n` một lượng cộng bị chặn. Vì vậy, trong phân tích tiệm cận, lựa chọn cơ số cố định không làm thay đổi bản chất tốc độ tăng của hàm logarit lặp.

### Phân biệt log* n với log log n

Hai biểu thức dễ bị nhầm:

- `log log n`: lấy logarit hai lần, bất kể giá trị sau lần thứ hai còn lớn đến đâu.
- `log* n`: đếm số lần phải lấy logarit lặp lại cho đến khi giá trị không lớn hơn `1`.

Ví dụ, với một số `n` cực lớn, `log log n` vẫn có thể là một số rất lớn; trong khi `log* n` có thể chỉ bằng `5` hoặc `6`. `log* n` tăng chậm hơn `log log n` khi `n` đủ lớn.

## 3. Hàm Ackermann tăng nhanh đến mức nào?

Hàm Ackermann là một hàm đệ quy nhiều tầng, được xây dựng sao cho mỗi tầng tăng nhanh hơn tầng trước. Có nhiều quy ước định nghĩa tương đương về bản chất; ở đây dùng một dạng Ackermann-Péter hai tham số:

\[
A(0,n) = n+1
\]

\[
A(m+1,0) = A(m,1)
\]

\[
A(m+1,n+1) = A(m,A(m+1,n))
\]

Với `m,n` là các số nguyên không âm. Một vài hàng đầu tiên có dạng:

| Tầng `m` | Dạng của `A(m,n)` | Đặc điểm tăng trưởng |
|---:|---|---|
| 0 | `n + 1` | Tuyến tính |
| 1 | `n + 2` | Tuyến tính |
| 2 | `2n + 3` | Tuyến tính |
| 3 | `2^(n+3) - 3` | Hàm mũ |
| 4 | Lặp hàm mũ theo `n` | Tháp lũy thừa tăng rất nhanh |

Ở mỗi tầng cao hơn, số lần lặp của phép toán ở tầng trước tăng theo đối số. Vì thế, chỉ tăng chỉ số `m` một lượng nhỏ cũng làm giá trị của hàm tăng khổng lồ. Ta không cần tính các giá trị lớn này trong thực hành; cấu trúc phân cấp của chúng là điều quan trọng cho trực giác.

## 4. Hàm nghịch đảo Ackermann `α(n)`

Hàm nghịch đảo Ackermann được xây dựng để đo xem cần lên đến tầng Ackermann nào mới đạt một kích thước cho trước. Do bản thân hàm Ackermann tăng cực nhanh, hàm nghịch đảo của nó tăng cực chậm.

Để có một định nghĩa cụ thể trong bài này, dùng quy ước:

\[
\alpha(n) = \min\{k \geq 1 : A(k,k) \geq n\}
\]

Nghĩa là chọn chỉ số nhỏ nhất `k` sao cho giá trị trên đường chéo `A(k,k)` đạt hoặc vượt `n`. Với quy ước này, các ngưỡng đầu tiên là:

| Miền của `n` | `α(n)` |
|---|---:|
| `1 ≤ n ≤ 3` | 1 |
| `3 < n ≤ 7` | 2 |
| `7 < n ≤ 61` | 3 |
| `61 < n ≤ A(4,4)` | 4 |
| `A(4,4) < n ≤ A(5,5)` | 5 |

Giá trị `A(4,4)` đã lớn đến mức không cần viết ra trong một bài học nhập môn. Bảng cho thấy `α(n)` tăng thêm một đơn vị chỉ khi `n` vượt qua những ngưỡng cực lớn.

Các tài liệu có thể định nghĩa hàm Ackermann hoặc hàm nghịch đảo của nó bằng những quy ước khác, chẳng hạn thay đổi chỉ số, đường chéo hoặc hằng số khởi đầu. Vì vậy, các giá trị nhỏ chính xác có thể khác nhau một vài đơn vị. Trong phân tích thuật toán, các biến thể phổ biến có cùng tính chất tăng rất chậm và thường chỉ khác nhau bởi các thay đổi nhỏ không ảnh hưởng kết luận tiệm cận đang xét.

## 5. So sánh tốc độ tăng

Các hàm thường gặp có tốc độ tăng rất khác nhau:

Về thứ tự tốc độ tăng, từ chậm đến nhanh, các quan hệ tiệm cận thường dùng là:

\[
\alpha(n) = o(\log^* n), \qquad
\log^* n = o(\log\log n), \qquad
\log\log n = o(\log n)
\]

Ký hiệu `f(n) = o(g(n))` nghĩa là tỷ số `f(n)/g(n)` tiến về `0` khi `n` tiến tới vô hạn. Thứ tự này mô tả tốc độ tăng khi `n` đủ lớn, không phải so sánh giá trị tại mọi `n` nhỏ theo mọi quy ước. Đặc biệt, hàm nghịch đảo Ackermann tăng chậm hơn logarit lặp theo các định nghĩa chuẩn thường dùng.

Một điểm dễ gây hiểu nhầm là `α(n)` có thể bằng một số rất nhỏ trong toàn bộ phạm vi đầu vào thực tế. Tuy nhiên, không được thay `α(n)` bằng hằng số trong một chứng minh tiệm cận cho mọi `n`: hàm này vẫn không bị chặn khi `n` tiến tới vô hạn.

## 6. Vì sao hàm nghịch đảo Ackermann xuất hiện trong Union-Find?

Union-Find duy trì một tập hợp các phần tử được chia thành các nhóm rời nhau. Cấu trúc hỗ trợ hai thao tác chính:

- `find(x)`: tìm đại diện của nhóm chứa `x`.
- `union(x, y)`: gộp hai nhóm chứa `x` và `y` nếu chúng khác nhau.

Một cách cài đặt phổ biến biểu diễn mỗi nhóm bằng một cây có gốc là đại diện. Mảng `parent` lưu cha của mỗi phần tử. Hai kỹ thuật giúp tăng tốc đáng kể:

1. **Union by rank hoặc size:** khi gộp hai cây, gắn cây thấp hơn hoặc nhỏ hơn vào cây cao hơn hoặc lớn hơn.
2. **Path compression:** trong thao tác `find`, đưa các nút trên đường đi trỏ trực tiếp về gốc để các lần tìm sau ngắn hơn.

Ví dụ mã giả gần với Python (giả sử `parent` và `rank` đã được khởi tạo cho `n` phần tử):

```python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]

def union(x, y):
    rx = find(x)
    ry = find(y)
    if rx == ry:
        return

    if rank[rx] < rank[ry]:
        rx, ry = ry, rx

    parent[ry] = rx
    if rank[rx] == rank[ry]:
        rank[rx] += 1
```

Khi kết hợp hai kỹ thuật trên, một chuỗi gồm `m` thao tác trên `n` phần tử có tổng chi phí khấu hao thường được chặn bởi:

\[
O(n + m\,\alpha(n))
\]

Phần `O(n)` là chi phí khởi tạo cấu trúc; sau khởi tạo, chi phí khấu hao trung bình trên mỗi thao tác thuộc mức `O(α(n))` theo quy ước phân tích tương ứng. Đây là cận cho cả chuỗi thao tác, không có nghĩa mọi thao tác riêng lẻ đều tốn đúng `α(n)` bước.

## 7. Trực giác về phân tích khấu hao của Union-Find

Path compression có tác động tích lũy: một lần `find` có thể đi qua nhiều nút, nhưng sau khi nén đường đi, các lần tìm tiếp theo qua những nút đó sẽ ngắn hơn. Union by rank cũng giới hạn cách cây có thể phát triển: một nút chỉ có thể tăng hạng khi được gắn với một cây có hạng tương đương.

Trong chứng minh đầy đủ, các hạng được chia thành những tầng theo một hệ phân cấp tăng rất nhanh liên quan đến hàm Ackermann. Mỗi nút chỉ có thể bị tính phí ở một số tầng rất nhỏ trước khi cấu trúc của nó được cải thiện. Số tầng cần xét được chặn bởi hàm nghịch đảo Ackermann. Đây là lý do `α(n)` xuất hiện trong cận khấu hao.

Ở mức định hướng, không cần ghi nhớ chi tiết chứng minh phức tạp. Điều cần hiểu là:

- Chi phí của một thao tác riêng lẻ có thể lớn hơn nhiều so với chi phí khấu hao.
- Một chuỗi thao tác làm cấu trúc ngày càng phẳng nhờ path compression.
- Union by rank/size hạn chế chiều cao phát sinh trong quá trình gộp.
- Phân tích cả chuỗi thao tác cho cận rất nhỏ có chứa `α(n)`.

Nếu chỉ dùng union by rank mà không có path compression, chiều cao cây được chặn ở `O(log n)`; kết hợp cả hai kỹ thuật mới dẫn đến cận nghịch đảo Ackermann quen thuộc.

## 8. Diễn giải các cận có log* và α(n)

Khi gặp một biểu thức như:

\[
T(n) = O(n\log^* n)
\]

ta hiểu rằng chi phí tăng gần tuyến tính, nhân với số lần lấy logarit lặp cần thiết để đưa `n` về nhỏ. Không nên đọc `log* n` thành `log(log n)`.

Tương tự, biểu thức:

\[
T(n,m) = O(n + m\alpha(n))
\]

cho biết phần chi phí theo số thao tác `m` chỉ bị nhân với một hàm tăng cực chậm của số phần tử `n`. Trong thực tế, `α(n)` thường rất nhỏ, nên chi phí có vẻ gần tuyến tính theo `m`. Tuy nhiên, phát biểu tiệm cận vẫn giữ `α(n)` để mô tả đúng hành vi khi kích thước tăng không giới hạn.

Các hàm này hữu ích khi phân biệt một cận lý thuyết rất tinh với các lớp tăng trưởng lớn hơn như `log n`, `n` hoặc `n log n`. Chúng cũng nhắc ta rằng không phải mọi hàm xuất hiện trong ký pháp tiệm cận đều có thể được thay bằng một hằng số chỉ vì giá trị của chúng nhỏ trong các ví dụ thông thường.

## 9. Những lỗi thường gặp

- **Nhầm `log* n` với `log log n`:** một bên đếm số lần lặp logarit đến ngưỡng dừng, bên kia chỉ lấy logarit hai lần.
- **Cho rằng `log* n` là hằng số:** nó tăng không giới hạn, dù tăng cực chậm.
- **Coi các định nghĩa `α(n)` ở mọi tài liệu giống hệt nhau:** các quy ước Ackermann khác nhau có thể làm thay đổi giá trị nhỏ; cần đọc định nghĩa đang dùng.
- **Nói `α(n)` bằng 4 với mọi kích thước:** giá trị nhỏ trong phạm vi thực tế không biến hàm thành hằng số về mặt toán học.
- **Áp dụng cận Union-Find cho mọi cách cài đặt:** cận nghịch đảo Ackermann cần cả union by rank/size và path compression trong mô hình phân tích chuẩn.
- **Nhầm cận khấu hao với cận từng thao tác:** một số thao tác riêng lẻ có thể tốn nhiều bước; giới hạn nhỏ áp dụng cho chi phí trung bình trên cả chuỗi.

Khi đọc một kết quả có `log* n` hoặc `α(n)`, hãy xác định định nghĩa được dùng, tham số đầu vào và phạm vi của cận. `log* n` đếm số lần lấy logarit lặp; `α(n)` là một hàm nghịch đảo của hệ phân cấp Ackermann và thường xuất hiện trong phân tích khấu hao Union-Find. Cả hai tăng rất chậm nhưng vẫn là hàm không bị chặn, nên cần giữ chúng trong phát biểu tiệm cận khi chứng minh yêu cầu điều đó.
