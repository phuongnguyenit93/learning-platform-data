# Cắt tỉa alpha-beta và tác động của thứ tự duyệt nước đi

## 1. Vì sao cắt tỉa lại quan trọng trong tìm kiếm đối kháng?

Hãy hình dung một chương trình chơi cờ đang chọn nước đi. Sau mỗi nước của chương trình, đối thủ có nhiều cách phản ứng; sau mỗi phản ứng lại có nhiều lựa chọn tiếp theo. Nếu mỗi vị trí có trung bình \(b\) nước đi hợp lệ và chương trình nhìn trước \(d\) lượt, số nhánh trong cây tìm kiếm có thể tăng theo cấp số nhân, xấp xỉ \(O(b^d)\).

Trong chương **Tìm kiếm đối kháng** của mô-đun **AI_MACHINE_LEARNING**, ta xem cách chuyển yêu cầu thực tế thành bài toán tìm kiếm hoặc suy luận trước khi quyết định dùng mô hình học máy. Mô-đun còn bao quát việc chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện, so sánh các mô hình học máy cổ điển, phân tích sai số và khả năng khái quát hóa. Ở bài này, trọng tâm là **alpha-beta pruning**: tìm cùng quyết định như minimax trong những điều kiện xác định, nhưng tránh đánh giá những nhánh đã biết không thể thay đổi lựa chọn cuối.

Cắt tỉa alpha-beta không phải thuật toán dự đoán xác suất thắng mới. Nó là **cách tính minimax hiệu quả hơn nhờ sử dụng các giới hạn đã biết về giá trị của nhánh**. Hiệu quả tiết kiệm phụ thuộc rất lớn vào **thứ tự duyệt nước đi**.

Sau bài học, bạn có thể:

1. Nêu được giả định của minimax và ý nghĩa của giá trị ở nút MAX, MIN.
2. Giải thích hai giới hạn \(\alpha\) và \(\beta\), cũng như điều kiện cắt \(\alpha\ge\beta\).
3. Tính từng bước giá trị minimax, alpha-beta và những lá bị bỏ qua trên một cây nhỏ.
4. Giải thích vì sao sắp thứ tự nước đi tốt có thể tiết kiệm rất nhiều phép đánh giá nhưng không đổi đáp án minimax.
5. Phân biệt giá trị trả về chính xác và các giá trị chỉ là giới hạn trong nhánh bị cắt.
6. Phác thảo cài đặt, kiểm tra độ đúng và chọn cách sắp nước đi phù hợp khi ngân sách tính toán có hạn.

## 2. Nhắc lại minimax: đối thủ cũng cố gắng thắng

### 2.1. Mô hình hai người chơi

Alpha-beta thường được giới thiệu trên **trò chơi hai người, lần lượt ra quyết định, thông tin hoàn hảo, không có yếu tố ngẫu nhiên và tổng bằng không**. Tức là một kết quả tốt cho người chơi MAX tương ứng với kết quả xấu cho người chơi MIN.

- **MAX** cố làm giá trị cuối cùng lớn nhất.
- **MIN** cố làm giá trị cuối cùng nhỏ nhất.
- Mỗi cạnh là một nước đi hợp lệ; trạng thái sau nước đi trở thành nút con.
- **Lá** là trạng thái kết thúc hoặc trạng thái tại giới hạn độ sâu được đánh giá bằng một hàm đã xác định.

Vì thống nhất đánh giá từ **góc nhìn MAX**, ví dụ thắng \(+100\), hòa \(0\), thua \(-100\), nên nút MIN sẽ chọn giá trị nhỏ, dù trên thực tế MIN cũng đang tìm kết quả tốt nhất cho mình. Không được tùy tiện đổi dấu hàm đánh giá tùy nút khi vẫn dùng cùng công thức MAX/MIN.

### 2.2. Công thức minimax

Gọi \(V(s)\) là giá trị minimax của trạng thái \(s\). Với trạng thái lá, \(U(s)\) là giá trị đánh giá, còn \(\mathrm{Succ}(s)\) là tập trạng thái kế tiếp:

\[
V(s)=
\begin{cases}
U(s), & s\text{ là lá};\\[3pt]
\max_{s'\in\mathrm{Succ}(s)}V(s'), & s\text{ là nút MAX};\\[3pt]
\min_{s'\in\mathrm{Succ}(s)}V(s'), & s\text{ là nút MIN}.
\end{cases}
\]

Nếu duyệt đủ cây hữu hạn và đánh giá chính xác ở các trạng thái kết thúc, minimax lựa chọn hành động tối ưu trước một đối thủ cũng chơi tối ưu, theo định nghĩa lợi ích đã thống nhất.

Khi chỉ duyệt đến độ sâu giới hạn, \(U(s)\) thường là **heuristic** ước lượng sức mạnh vị trí. Thuật toán vẫn tìm giá trị minimax đúng **cho cây bị cắt ở độ sâu đó và các giá trị lá đã cho**, nhưng không bảo đảm đánh giá đúng toàn bộ ván chơi ngoài giới hạn.

### 2.3. Ví dụ cây hai tầng

Gốc \(R\) là nút MAX có ba nước đi \(A,B,C\). Mỗi nước đưa đến một nút MIN, ở đó MIN chọn một trong ba kết quả lá:

~~~mermaid
flowchart TD
    R["R: MAX"] --> A["A: MIN"]
    R --> B["B: MIN"]
    R --> C["C: MIN"]
    A --> A1["5"]
    A --> A2["6"]
    A --> A3["8"]
    B --> B1["2"]
    B --> B2["9"]
    B --> B3["7"]
    C --> C1["6"]
    C --> C2["7"]
    C --> C3["10"]
~~~

Giá trị từng nước đi được tính **từ dưới lên**:

\[
V(A)=\min(5,6,8)=5,
\]

\[
V(B)=\min(2,9,7)=2,
\]

\[
V(C)=\min(6,7,10)=6.
\]

Tại gốc:

\[
\boxed{V(R)=\max(5,2,6)=6,\quad
\text{chọn nước }C.}
\]

Minimax thông thường đánh giá **cả 9 lá**. Alpha-beta có thể bỏ bớt lá mà vẫn biết chắc nước \(C\) là lựa chọn tốt nhất, vì không phải mọi giá trị đều cần tính để so sánh các nhánh.

## 3. Hai giới hạn alpha và beta mang ý nghĩa gì?

Trong khi duyệt từ trên xuống, ta truyền một khoảng giới hạn:

\[
\alpha\le\text{giá trị còn có thể được xem xét}\le\beta.
\]

Nói chặt hơn:

- \(\alpha\) là **mức lợi ích thấp nhất MAX đã bảo đảm được nhờ một phương án khác đã xét** trên đường đi từ gốc. Đây là một **cận dưới** đối với lựa chọn hiện có của MAX.
- \(\beta\) là **mức lợi ích cao nhất MIN sẵn sàng chấp nhận nhờ một phương án khác đã xét** trên đường đi từ gốc. Đây là một **cận trên** từ lựa chọn hiện có của MIN.

Giới hạn được truyền từ các **tổ tiên liên quan**, rồi được thắt chặt khi các nhánh con trả kết quả.

Tại gốc, khi chưa biết gì:

\[
\alpha=-\infty,\qquad\beta=+\infty.
\]

Ở nút MAX, khi đánh giá thêm một con có giá trị \(v\), cận dưới được cập nhật:

\[
\alpha\leftarrow\max(\alpha,v).
\]

Ở nút MIN, khi đánh giá thêm một con có giá trị \(v\), cận trên được cập nhật:

\[
\beta\leftarrow\min(\beta,v).
\]

Khi:

\[
\boxed{\alpha\ge\beta,}
\]

các con chưa duyệt của nút hiện tại có thể được **cắt tỉa**, vì chúng không còn khả năng thay đổi quyết định của một tổ tiên đã có phương án tốt bằng hoặc tốt hơn.

### 3.1. Vì sao cắt ở nút MIN là an toàn?

Giả sử ở gốc MAX, ta đã biết một nước đi bảo đảm giá trị ít nhất \(5\), nên \(\alpha=5\). Bây giờ xét một nước đi khác dẫn đến nút MIN. MIN vừa thấy một lựa chọn cho kết quả \(2\).

Vì MIN sẽ lấy **giá trị nhỏ nhất** của các con, kết quả cuối của nút đó **không thể lớn hơn 2**, dù các con còn lại có giá trị gì:

\[
V(\mathrm{MIN})\le2\le\alpha=5.
\]

MAX đã có một phương án đạt ít nhất 5, nên chắc chắn không chọn phương án có kết quả nhiều nhất 2. Ta có thể cắt phần còn lại.

Đây là **cắt theo alpha tại nút MIN**. Nó dựa trên giới hạn của nhánh và nguyên tắc đối thủ MIN chọn phương án bất lợi nhất cho MAX.

### 3.2. Vì sao cắt ở nút MAX cũng an toàn?

Giả sử một nút MIN ở phía trên đã có một phương án cho kết quả tối đa \(7\), nghĩa là \(\beta=7\). Khi xét một nút con MAX khác, MAX đã tìm thấy một lựa chọn có giá trị \(8\).

Giá trị thật của nút MAX đó **ít nhất 8**, vì MAX có thể chọn lựa chọn vừa thấy:

\[
V(\mathrm{MAX})\ge8\ge\beta=7.
\]

Nút MIN ở phía trên đã có thể chọn phương án mang lại không quá 7. Vì vậy MIN không cần xem xét sâu hơn một nhánh bảo đảm cho MAX ít nhất 8.

Đây là **cắt theo beta tại nút MAX**.

### 3.3. Điều cắt tỉa không khẳng định

Cắt tỉa **không có nghĩa** các nhánh bị bỏ có giá trị đúng bằng giá trị đã quan sát. Ví dụ, ở nút MIN vừa thấy lá \(2\), ta chỉ biết kết quả cuối **không vượt quá 2**; con chưa duyệt có thể là \(1\), \(0\) hoặc \(-100\).

Một hàm alpha-beta kiểu **fail-soft** có thể trả về giá trị dùng như một giới hạn sau cắt, không nhất thiết là minimax chính xác của chính nút đó. Đây không phải lỗi: tổ tiên đã biết đủ thông tin để loại nhánh. Khi cần lưu giá trị vào bảng chuyển vị (*transposition table*), phải phân biệt **giá trị chính xác** với **cận trên/cận dưới**.

## 4. Tính từng bước trên cây mẫu

Dùng lại cây:

| Nước từ gốc MAX | Các giá trị lá tại MIN | Giá trị minimax thực |
| --- | --- | ---: |
| \(A\) | \(5,6,8\) | 5 |
| \(B\) | \(2,9,7\) | 2 |
| \(C\) | \(6,7,10\) | 6 |

Giả sử gốc duyệt **A → B → C**, và mỗi nút MIN duyệt lá theo thứ tự đã ghi.

### 4.1. Xét A

Ban đầu \(\alpha=-\infty\). Duyệt A:

1. Xem lá 5: giá trị tốt nhất cho MIN tạm thời là 5.
2. Xem lá 6: MIN vẫn ưu tiên 5.
3. Xem lá 8: MIN vẫn ưu tiên 5.

Không thể cắt A vì tại gốc chưa có phương án nào khác tạo ra cận \(\alpha\) hữu ích. Kết quả \(V(A)=5\). Trở về gốc MAX, cập nhật:

\[
\alpha\leftarrow\max(-\infty,5)=5.
\]

Đã đánh giá **3 lá**.

### 4.2. Xét B

B là nút MIN, nhận \(\alpha=5\). Lá đầu tiên là 2:

\[
\beta_B\leftarrow\min(+\infty,2)=2.
\]

Vì \(\beta_B=2\le\alpha=5\), dừng duyệt B. **Hai lá 9 và 7 bị cắt**. Ta biết \(V(B)\le2\), đủ để loại B khỏi lựa chọn của MAX.

Đã đánh giá **1 lá** trong B.

### 4.3. Xét C

C là nút MIN, nhận \(\alpha=5\). Duyệt:

1. Lá 6: \(\beta_C=6>5\), chưa cắt.
2. Lá 7: \(\beta_C\) vẫn 6, chưa cắt.
3. Lá 10: \(\beta_C\) vẫn 6.

Kết quả \(V(C)=6\). Gốc MAX cập nhật \(\alpha=6\) và chọn C.

Tổng số lá được đánh giá:

\[
3\;(A)+1\;(B)+3\;(C)=\boxed{7\text{ lá}}.
\]

Minimax đầy đủ đánh giá 9 lá, alpha-beta chỉ cần 7; **nước đi tối ưu vẫn là C với giá trị 6**.

## 5. Thứ tự duyệt nước đi thay đổi chi phí như thế nào?

Bản chất alpha-beta là dùng thông tin đã có để loại nhánh. **Phương án mạnh được thấy sớm sẽ tạo giới hạn chặt hơn**, từ đó tăng khả năng cắt ở các nhánh còn lại.

### 5.1. Duyệt nước đi mạnh trước

Giả sử ta duyệt gốc theo **C → A → B**. Trong C, duyệt giá trị 6 trước, rồi 7 và 10:

- Duyệt hết C: thu \(V(C)=6\); gốc có \(\alpha=6\). Tốn 3 lá.
- Duyệt A: ngay lá đầu là 5, nút MIN có \(\beta_A=5\le6\), nên cắt 6 và 8. Tốn 1 lá.
- Duyệt B: ngay lá đầu là 2, có \(\beta_B=2\le6\), nên cắt 9 và 7. Tốn 1 lá.

Tổng:

\[
3+1+1=\boxed{5\text{ lá}}.
\]

Cùng cây, cùng hàm đánh giá, cùng giá trị minimax 6, nhưng thứ tự **C → A → B** giúp đánh giá ít hơn hai lá so với **A → B → C**.

### 5.2. Duyệt kém có thể không cắt được gì

Giả sử duyệt các nước tại gốc theo **B → A → C**, đồng thời tại mỗi MIN duyệt các lá theo thứ tự từ **lớn xuống nhỏ**:

| Nhánh | Thứ tự lá được xét | Diễn biến |
| --- | --- | --- |
| B | \(9,7,2\) | Kết quả 2; \(\alpha=2\), không cắt |
| A | \(8,6,5\) | Kết quả 5; \(\alpha=5\), không cắt |
| C | \(10,7,6\) | Kết quả 6; \(\alpha=6\), không cắt |

Tổng cộng phải đánh giá đủ:

\[
3+3+3=\boxed{9\text{ lá}}.
\]

Vì MAX nên thử nước **có giá trị lớn** trước, còn MIN nên thử nước **có giá trị nhỏ** trước, thứ tự vừa nêu là bất lợi cho việc cắt tỉa.

### 5.3. So sánh có thể kiểm chứng

| Kịch bản | Thứ tự nước tại MAX | Thứ tự lá ở MIN | Số lá đánh giá | Nước tối ưu |
| --- | --- | --- | ---: | --- |
| Minimax đầy đủ | Bất kỳ | Bất kỳ | 9 | C, giá trị 6 |
| Alpha-beta thông thường | A, B, C | Theo bảng ban đầu | 7 | C, giá trị 6 |
| Alpha-beta với thứ tự tốt | C, A, B | Lá tốt cho MIN trước | 5 | C, giá trị 6 |
| Alpha-beta với thứ tự bất lợi | B, A, C | Lá lớn trước | 9 | C, giá trị 6 |

**Kết luận quan trọng:** Thứ tự duyệt ảnh hưởng **số nút/lá phải mở rộng** và thời gian tính toán, nhưng với tìm kiếm hoàn tất cùng độ sâu, cùng hàm đánh giá và cài đặt đúng, nó **không đổi giá trị minimax**. Nếu có nhiều nước cùng tối ưu, thứ tự duyệt có thể quyết định nước nào trong số đó được trả về.

Việc chọn thứ tự nước đi tốt không đồng nghĩa đã biết chính xác giá trị mỗi nước. Trong bài toán lớn, ta dùng ước lượng rẻ, lịch sử tìm kiếm hoặc kiến thức miền để **ưu tiên** những nước có khả năng tốt; việc tính chính xác vẫn do tìm kiếm đảm nhiệm.

## 6. Cài đặt alpha-beta tổng quát

### 6.1. Giả mã

Giả sử **evaluate(s)** trả điểm nhất quán từ góc nhìn MAX, và **ordered_actions(s)** trả danh sách các nước hợp lệ theo một thứ tự có thể thay đổi.

~~~text
ALPHA_BETA(state, depth, alpha, beta, maximizing):
    if TERMINAL(state):
        return UTILITY(state)

    if depth == 0:
        return EVALUATE(state)

    actions = ORDERED_ACTIONS(state)
    # Những trạng thái không còn nước hợp lệ phải có quy tắc kết thúc
    # hoặc một cách tính utility riêng theo luật bài toán.

    if maximizing:
        value = -infinity
        for action in actions:
            child = APPLY(state, action)
            score = ALPHA_BETA(child, depth - 1,
                               alpha, beta, false)
            value = max(value, score)
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value

    else:
        value = +infinity
        for action in actions:
            child = APPLY(state, action)
            score = ALPHA_BETA(child, depth - 1,
                               alpha, beta, true)
            value = min(value, score)
            beta = min(beta, value)
            if alpha >= beta:
                break
        return value
~~~

Tại gốc, truyền \((-\infty,+\infty)\). Nếu cần trả cả nước đi, gốc lưu nước tạo ra giá trị tốt nhất. Trong mã thực tế, phải xử lý trường hợp **không còn nước hợp lệ** theo luật trò chơi (chiếu hết, hòa do bế tắc, không còn lựa chọn hợp lệ, v.v.). Nếu chỉ khởi tạo \(+\infty\) hoặc \(-\infty\) rồi trả về khi không có con, chương trình có thể tạo giá trị sai.

### 6.2. Đọc mỗi bước theo ý nghĩa của giới hạn

- **Tại MAX:** lấy cực đại các kết quả đã xem, tăng \(\alpha\); khi \(\alpha\ge\beta\), MIN tổ tiên đã có lựa chọn không tệ hơn nên bỏ phần còn lại.
- **Tại MIN:** lấy cực tiểu, giảm \(\beta\); khi \(\beta\le\alpha\), MAX tổ tiên đã có lựa chọn không tệ hơn nên bỏ phần còn lại.
- **Hai giới hạn truyền xuống:** giúp nhánh con biết giá trị nào còn có ý nghĩa với quyết định của những nút phía trên.
- **Điều kiện dừng:** cần kiểm tra trạng thái kết thúc trước giới hạn độ sâu để không nhầm kết quả ván chơi với đánh giá heuristic.

Có thể dùng so sánh \(\alpha\ge\beta\) để dừng cả khi bằng nhau: việc mở rộng thêm sẽ không tạo ra lựa chọn **tốt hơn nghiêm ngặt** cho tổ tiên. Khi trò chơi cần quy tắc phân biệt các nước hòa về điểm, chẳng hạn ưu tiên nước an toàn hoặc kết thúc nhanh, phải phản ánh điều đó một cách nhất quán trong hàm đánh giá hoặc cơ chế chọn nước.

## 7. Kiểm nghiệm thứ tự duyệt bằng một chương trình Python nhỏ

Đoạn mã dưới đây mô phỏng đúng **cây hai tầng** ở mục 2. Mỗi nhánh của gốc MAX là một nút MIN; mỗi nút MIN chứa các giá trị lá. Vì vậy mã ngắn hơn bộ giải tổng quát nhưng minh họa trực tiếp cắt tỉa và số lần gọi đánh giá.

Không cần thư viện bên ngoài.

~~~python
from math import inf

original = {
    "A": [5, 6, 8],
    "B": [2, 9, 7],
    "C": [6, 7, 10],
}

def alpha_beta_two_ply(root_order, leaf_order):
    """MAX at root, MIN at each child; all leaf values are from MAX's view."""
    alpha = -inf
    best_move = None
    visited = []

    for move in root_order:
        beta = inf  # New MIN node starts without its own upper bound.

        for leaf in leaf_order[move]:
            visited.append((move, leaf))
            beta = min(beta, leaf)
            if beta <= alpha:  # MIN cutoff
                break

        if beta > alpha:
            alpha = beta
            best_move = move

    return best_move, alpha, len(visited), visited

cases = {
    "normal": (
        ["A", "B", "C"],
        original,
    ),
    "good_order": (
        ["C", "A", "B"],
        original,
    ),
    "bad_order": (
        ["B", "A", "C"],
        {
            "A": [8, 6, 5],
            "B": [9, 7, 2],
            "C": [10, 7, 6],
        },
    ),
}

for name, (moves, leaves) in cases.items():
    best, score, count, visited = alpha_beta_two_ply(moves, leaves)
    print(name, "move:", best, "score:", score,
          "evaluated:", count, "visited:", visited)
~~~

Kết quả đếm lá dự kiến:

| Trường hợp | Nước được chọn | Giá trị | Số lá đã xem |
| --- | --- | ---: | ---: |
| normal | C | 6 | 7 |
| good_order | C | 6 | 5 |
| bad_order | C | 6 | 9 |

Trong mã, mỗi MIN nhận cận \(\alpha\) của gốc. Biến **beta** được khởi tạo riêng ở mỗi MIN và giảm khi xem lá mới. Khi nó không còn lớn hơn \(\alpha\), các lá còn lại bị bỏ qua.

Đây là ví dụ có số lượng lá cố ý nhỏ để học viên **tự đếm bằng tay**. Với cây sâu hơn, cần dùng giả mã đệ quy mục 6 và phải quản lý đầy đủ cả \(\alpha\), \(\beta\), MAX/MIN tại mỗi độ sâu.

## 8. Phân tích độ phức tạp và giới hạn thực tế

Với cây trò chơi cân đối có hệ số phân nhánh trung bình \(b\) và độ sâu \(d\):

| Cách duyệt | Số nút/lá cần xét theo cấp độ lớn |
| --- | --- |
| Minimax đầy đủ | \(O(b^d)\) |
| Alpha-beta với thứ tự rất xấu | Vẫn có thể là \(O(b^d)\) |
| Alpha-beta với thứ tự gần lý tưởng, điều kiện thuận lợi | Thường mô tả bằng \(O(b^{d/2})\) cho cây đều, khi \(d\) đủ lớn |

Mốc \(O(b^{d/2})\) là **trường hợp lý tưởng** (hiệu quả phân nhánh xấp xỉ \(\sqrt b\)), không phải bảo đảm cho mọi cây và mọi kiểu sắp xếp. Độ sâu chẵn/lẻ, loại nút, thời gian tạo nước, chi phí đánh giá và mức độ trùng trạng thái đều làm số nút thực tế khác nhau.

Nếu \(b=16\), \(d=6\), số lá của cây đầy đủ là \(16^6=16.777.216\). Con số \(16^{6/2}=4.096\) giúp hình dung mức tiết kiệm **theo bậc tăng trưởng lý tưởng**, chứ không phải khẳng định mọi cài đặt alpha-beta chỉ xét chính xác 4.096 lá.

Cắt tỉa sâu thường cho phép tìm kiếm **sâu hơn trong cùng ngân sách**, điều đặc biệt quan trọng khi cần nhìn trước nhiều nước. Tuy nhiên việc sắp thứ tự nước đi cũng có chi phí: nếu phải chạy một thuật toán đắt để xếp nước, thời gian sắp xếp có thể ăn hết lợi ích cắt tỉa. Vì vậy cần đo hiệu quả **toàn hệ thống**, không chỉ đếm số lá.

### 8.1. Tối ưu thứ tự duyệt nước đi

Các nguồn thông tin thường được dùng để ưu tiên nhánh:

1. **Nước tốt nhất từ lần tìm kiếm nông hơn:** khi tăng độ sâu, thử trước lựa chọn tốt đã tìm.
2. **Đánh giá nhanh tại một bước:** dùng heuristic rẻ để ước lượng lợi thế của nước đi.
3. **Kiến thức miền:** trong cờ, ưu tiên các nước chiếu, bắt quân hoặc chiến thuật khẩn cấp tùy ngữ cảnh; trong trò chơi khác, ưu tiên hành động buộc đối thủ phản ứng.
4. **Lịch sử cắt tỉa:** **killer moves** là các nước từng gây beta-cutoff tại cùng độ sâu tìm kiếm trong một số cài đặt; **history heuristic** ghi nhận mức hữu ích của một loại nước qua nhiều vị trí.
5. **Bảng chuyển vị:** ưu tiên nước tốt đã tìm thấy ở một trạng thái tương đương, nếu khóa trạng thái và phiên bản đánh giá hợp lệ.

Trọng tâm là thử **nước mạnh trước ở MAX và nước yếu cho MAX trước ở MIN**. Không được giả định điểm heuristic là giá trị minimax cuối cùng; nó chỉ quyết định **thứ tự tìm kiếm**.

### 8.2. Iterative deepening và dùng lại thông tin

**Iterative deepening** chạy tìm kiếm ở độ sâu 1, rồi 2, rồi 3, ... cho đến ngân sách cho phép. Kết quả của vòng nông có thể giúp sắp nước ở vòng sâu. Dù phải lặp một phần công việc, thứ tự tốt hơn và khả năng dùng bảng chuyển vị có thể đem lại lợi ích lớn.

Nếu có giới hạn thời gian, một vòng tìm kiếm chưa hoàn tất có thể để lại kết quả **chỉ là cận hoặc thiếu nhánh**. Do đó nên giữ kết quả của **vòng độ sâu gần nhất đã hoàn tất** làm lựa chọn đáng tin theo độ sâu đó. Không gọi giá trị của nhánh mới duyệt một phần là kết quả minimax đầy đủ.

## 9. Alpha-beta và hàm đánh giá của AI/ML

### 9.1. Hàm đánh giá ở độ sâu giới hạn

Trong trò chơi lớn, không thể đi hết cây đến trạng thái kết thúc. Ta dùng hàm đánh giá:

\[
E(s)=\text{ước lượng lợi thế của trạng thái }s
\text{ từ góc nhìn MAX}.
\]

Ví dụ một trò chơi đơn giản có thể dùng:

\[
E(s)=3\cdot(\text{số quân MAX}-\text{số quân MIN})
+0{,}5\cdot(\text{mức độ kiểm soát vị trí}).
\]

Các hệ số \(3\) và \(0{,}5\) ở đây **chỉ là minh họa**, không phải hằng số chung cho một trò chơi. Trong một hệ thống học máy, ta có thể xây dựng đặc trưng trạng thái, thu thập dữ liệu vị trí và kết quả, rồi huấn luyện một mô hình dự báo giá trị \(E(s)\).

Có hai vai trò cần phân biệt:

- **Ước lượng giá trị lá:** \(E(s)\) ảnh hưởng trực tiếp đến kết quả minimax của cây bị giới hạn độ sâu. Sai số đánh giá có thể làm thuật toán chọn nước không tốt trong ván thật.
- **Sắp thứ tự nước:** một heuristic rẻ chỉ quyết định xét con nào trước. Nếu tìm kiếm hoàn tất cùng độ sâu và lá vẫn được đánh giá theo cùng \(E\), thứ tự **không đổi giá trị minimax**, chỉ đổi số phép tính và có thể đổi cách chọn giữa các nước bằng điểm.

Đây là sự kết hợp giữa **tìm kiếm đối kháng** và **học máy cổ điển**: mô hình học từ dữ liệu có thể cung cấp điểm đánh giá hoặc ưu tiên nước, còn minimax/alpha-beta suy luận qua những phản ứng có thể có của đối thủ.

### 9.2. Sai số và khả năng khái quát hóa

Nếu \(E(s)\) được huấn luyện từ dữ liệu, cần kiểm tra mô hình ở **những vị trí hoặc ván chưa dùng để huấn luyện**, tránh các vị trí gần như trùng nhau lọt sang tập đánh giá. Một heuristic tốt trên tập train nhưng kém ở giai đoạn giữa/cuối ván hoặc trước một kiểu đối thủ mới có thể làm tìm kiếm lựa chọn sai.

Các chỉ số cần theo dõi tùy mục tiêu:

- Sai số dự đoán giá trị nếu có nhãn giá trị đáng tin.
- Mức thống nhất của thứ hạng nước so với đánh giá sâu hơn.
- Số nút được xét, độ sâu tìm kiếm hoàn tất và thời gian chạy.
- Kết quả thực chiến trên cùng điều kiện, chẳng hạn tỷ lệ thắng/hòa/thua trước các đối thủ kiểm thử.

Cần tách **chất lượng đánh giá** khỏi **hiệu suất cắt tỉa**. Một heuristic rất tốt để xếp thứ tự có thể tiết kiệm nhiều nút, nhưng nếu điểm lá không chính xác thì lựa chọn ngoài đời vẫn có thể kém.

## 10. Lỗi thường gặp khi lập trình alpha-beta

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cập nhật \(\alpha\) ở MIN hoặc \(\beta\) ở MAX theo công thức sai | Cắt nhánh không hợp lệ, trả sai nước | Ở MAX dùng \(\max\) để tăng \(\alpha\); ở MIN dùng \(\min\) để giảm \(\beta\). |
| Hàm đánh giá đổi góc nhìn giữa các mức mà không đổi công thức | MAX/MIN tối ưu các đại lượng khác nhau | Chốt điểm từ góc nhìn MAX trên mọi lá, hoặc dùng negamax nhất quán. |
| Quên kiểm tra trạng thái kết thúc | Có thể đánh giá tiếp ván đã kết thúc | Kiểm tra terminal trước khi xét độ sâu và sinh nước. |
| Quên xử lý trường hợp không còn hành động | Trả về \(+\infty\)/\(-\infty\) sai | Xác định kết cục theo luật trò chơi. |
| Dùng giá trị của nút bị cắt như giá trị chính xác | Bảng nhớ có thể làm hỏng các lần tìm sau | Lưu đúng cờ EXACT, LOWERBOUND hoặc UPPERBOUND theo quy tắc. |
| Đảo thứ tự nước nhưng vô tình đảo người chơi | Giá trị minimax thay đổi sai | Tách người đến lượt khỏi thuật toán sắp nước. |
| Ước lượng chi phí sắp xếp quá lớn | Giảm số lá nhưng tổng thời gian tăng | Đo cả thời gian tạo, xếp nước và đánh giá lá. |
| So sánh số lá giữa các lần với độ sâu khác nhau | Kết luận hiệu suất thiếu cơ sở | Cố định cây, độ sâu, lá và phương pháp đo. |
| Trả lời từ vòng tìm kiếm bị ngắt giữa chừng | Kết quả không có bảo đảm minimax toàn độ sâu | Giữ kết quả vòng lặp hoàn tất gần nhất. |
| Không xử lý trạng thái trùng hoặc luật lặp | Tốn tính toán hoặc đánh giá sai trạng thái | Xác định đầy đủ khóa trạng thái, lượt chơi và quy tắc hòa/lặp. |

Khi dùng **bảng chuyển vị**, khóa cần phân biệt các trạng thái ảnh hưởng nước đi hợp lệ hoặc kết cục, kể cả bên đến lượt và các quyền/trạng thái lịch sử quan trọng theo luật. Một bản ghi còn có độ sâu, loại giới hạn và giá trị tương ứng. Nếu dùng giá trị giới hạn như điểm chính xác ở ngữ cảnh khác, việc cắt tỉa có thể không còn đúng.

## 11. Cách kiểm chứng hiệu quả mà vẫn kiểm tra độ đúng

Hãy tạo một tập cây nhỏ có giá trị lá đã biết và đối chiếu:

1. **Minimax không cắt:** tính tất cả lá và ghi giá trị tốt nhất ở gốc.
2. **Alpha-beta không sắp:** tính với thứ tự đầu vào.
3. **Alpha-beta sắp tốt:** ưu tiên nước có giá trị kỳ vọng tốt tại MAX và kém tại MIN.
4. **Alpha-beta sắp xấu:** cố ý thử nước bất lợi trước để xem mức chênh lệch.
5. **Đối chiếu kết quả:** giá trị gốc của các phép tìm kiếm hoàn tất phải bằng nhau; nếu không, xem lại truyền giới hạn, luật đánh giá và hàm sinh nước.

Đo **số lá đánh giá**, **số nút mở rộng**, **số lần cắt**, **độ sâu hoàn tất** và **thời gian chạy tổng**. Các chỉ số này không hoàn toàn tương đương: một lần cắt ở gần gốc có thể tiết kiệm hàng nghìn lá, còn cắt gần đáy chỉ tiết kiệm một vài lá.

Để so sánh công bằng, dùng cùng tập trạng thái, cùng hàm đánh giá và cùng giới hạn độ sâu. Nếu có heuristic học máy dùng để sắp nước, tính cả thời gian suy luận của heuristic vào tổng chi phí. Đánh giá kết quả chơi trên nhiều ván và nhiều đối thủ nếu muốn kết luận về chất lượng quyết định thực tế.

## 12. Bài thực hành có đáp án

### Bài 1 — Tính giá trị và lá bị cắt

Gốc MAX có ba nhánh MIN:

| Nhánh | Các lá theo thứ tự được duyệt |
| --- | --- |
| X | \(4,7,6\) |
| Y | \(8,2,9\) |
| Z | \(5,6,7\) |

Hãy trả lời:

1. Tính minimax của X, Y, Z và nước tốt nhất tại gốc.
2. Duyệt theo **X → Y → Z**, áp dụng alpha-beta và đếm số lá thực sự đánh giá. Lá nào bị cắt?
3. Duyệt theo **Z → X → Y**, trong Y thử **2 trước 8 và 9**, đếm lại số lá.
4. Vì sao cả hai thứ tự đều phải cho cùng giá trị minimax ở gốc?

### Bài 2 — Giải thích điều kiện cắt ở MAX

Một nút MIN đã có một phương án con với giá trị 7, nên cận trên được giữ là \(\beta=7\). Nó đang xem xét nút con MAX, nơi một nước vừa cho giá trị 9, còn hai nước khác chưa duyệt.

Hãy nêu: (a) có cắt được không, (b) giá trị thực của nút MAX có bắt buộc bằng 9 không, (c) vì sao MIN không cần duyệt các nước còn lại?

### Bài 3 — Thứ tự tốt nhưng đánh giá chưa tốt

Một mô hình học máy được dùng để **xếp thứ tự** nước, giúp số lá đánh giá giảm 40% ở cùng độ sâu. Tuy nhiên sau khi triển khai, tỷ lệ thắng của chương trình vẫn thấp hơn một đối thủ kiểm thử. Hãy chỉ ra ít nhất hai nguyên nhân có thể và đề xuất hai phép đo riêng biệt để phân tích.

### Tự đối chiếu

**Bài 1:**

\[
V(X)=\min(4,7,6)=4,\quad
V(Y)=\min(8,2,9)=2,\quad
V(Z)=\min(5,6,7)=5.
\]

Vậy \(V(R)=5\), chọn **Z**.

- Với X → Y → Z: X xét 3 lá, tạo \(\alpha=4\). Y xét 8 (chưa cắt), sau đó xét 2 tạo \(\beta=2\le4\), nên **cắt lá 9**; Y xét 2 lá. Z xét cả 3 lá (5,6,7). Tổng **8 lá**.
- Với Z → X → Y và Y xét 2 trước: Z xét 3 lá và tạo \(\alpha=5\). X xét lá 4 rồi cắt 7,6 vì \(4\le5\). Y xét lá 2 rồi cắt 8,9. Tổng **5 lá**.
- Giá trị ở gốc luôn 5 vì phép cắt chỉ bỏ những nhánh không thể làm lựa chọn của một tổ tiên tốt hơn; các phép tìm kiếm hoàn tất cùng cây và cùng giá trị lá.

**Bài 2:** Có thể cắt hai nước còn lại ở MAX vì giá trị MAX đã **ít nhất 9** và \(9\ge\beta=7\). Giá trị thật của MAX có thể là 9 hoặc cao hơn, không nhất thiết bằng 9. MIN đã có một phương án cho giá trị không quá 7 nên sẽ không chọn nhánh cho MAX ít nhất 9.

**Bài 3:** Có thể hàm đánh giá lá dự đoán kém ở vị trí quan trọng; độ sâu quá nông, lỗi biểu diễn trạng thái hoặc luật trò chơi; hoặc cải thiện tốc độ chưa được dùng để tăng độ sâu. Hãy đo riêng (i) **số nút/thời gian/độ sâu** trên cùng cây và (ii) **chất lượng quyết định** trên ván chưa gặp, chẳng hạn kết quả trước đối thủ kiểm thử và sai số của hàm đánh giá. Giảm 40% số lá không tự động chứng minh chất lượng chơi tăng.

## 13. Ghi nhớ trọng tâm

| Nội dung | Ý chính |
| --- | --- |
| **Minimax** | MAX tối đa hóa, MIN tối thiểu hóa điểm từ cùng một góc nhìn. |
| **Alpha \(\alpha\)** | Cận dưới về phương án MAX đã có thể bảo đảm. |
| **Beta \(\beta\)** | Cận trên về phương án MIN đã có thể bảo đảm. |
| **Cắt tỉa** | Dừng duyệt các con còn lại khi \(\alpha\ge\beta\). |
| **Ở nút MAX** | Tăng \(\alpha\) theo giá trị tốt nhất đã thấy; có thể cắt theo beta. |
| **Ở nút MIN** | Giảm \(\beta\) theo giá trị tốt nhất của MIN; có thể cắt theo alpha. |
| **Thứ tự nước tốt** | Tạo giới hạn chặt sớm, thường giảm mạnh số nút phải xét. |
| **Kết quả** | Alpha-beta đúng và hoàn tất cho cùng giá trị minimax như duyệt đầy đủ, ở cùng độ sâu và cùng hàm lá. |
| **Hiệu quả** | Trường hợp xấu vẫn \(O(b^d)\); trường hợp lý tưởng có thể gần \(O(b^{d/2})\). |
| **Ứng dụng ML** | Mô hình học từ dữ liệu có thể hỗ trợ xếp nước hoặc đánh giá trạng thái, nhưng cần kiểm tra sai số và khả năng khái quát hóa. |

**Kết luận:** Alpha-beta khai thác các giới hạn đã biết để tránh tìm sâu vào nước đi mà đối thủ hoặc người chơi hiện tại sẽ không chọn. Thứ tự duyệt nước đi quyết định ta tìm ra những giới hạn hữu ích **sớm đến mức nào**. Khi mô hình trò chơi, luật kết thúc, hàm đánh giá và thuật toán được cài đặt nhất quán, cách sắp xếp tốt giúp tiết kiệm tính toán và tăng độ sâu tìm kiếm trong cùng ngân sách mà vẫn giữ đúng quyết định minimax ở độ sâu đã hoàn tất.
