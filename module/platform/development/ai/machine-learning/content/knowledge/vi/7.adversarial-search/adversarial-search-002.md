# Minimax cho trò chơi hai người tổng bằng không

Trong các bài toán tìm kiếm thông thường, tác nhân tìm một đường đi hoặc một phương án tốt nhất khi môi trường không chủ động tìm cách chống lại nó. Với **tìm kiếm đối kháng (adversarial search)**, tác nhân phải chọn hành động trong khi đối thủ cũng đang lựa chọn nhằm đạt mục tiêu ngược lại. Một nước đi trông rất có lợi có thể thất bại nếu đối thủ phản công đúng cách.

**Minimax** là nguyên lý nền tảng để tìm nước đi trong trò chơi **hai người, tổng bằng không, luân phiên hành động, có thông tin đầy đủ**. Thuật toán mô phỏng các phản ứng có thể xảy ra của đối thủ, giả định cả hai bên chọn tối ưu, rồi chọn hành động đem lại giá trị tốt nhất trong tình huống bất lợi nhất.

Bài học thuộc chương **Tìm kiếm đối kháng** của module **AI_MACHINE_LEARNING**. Nó minh họa cách chuyển một bài toán thực tế thành mô hình **tìm kiếm và suy luận**: định nghĩa trạng thái, hành động, luật chuyển, hàm giá trị, thuật toán chọn nước đi và tiêu chí kiểm chứng. Đây là một hướng giải quyết dựa trên luật trò chơi và tìm kiếm trạng thái; **không bắt buộc phải huấn luyện mô hình học máy**. Khi không thể tìm hết cây, các mô hình ML có thể hỗ trợ bằng hàm đánh giá hoặc ước lượng giá trị, nhưng đó là phần mở rộng riêng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt tìm kiếm thông thường với tìm kiếm đối kháng và giải thích ý nghĩa “tổng bằng không”.
2. Chỉ ra những giả định để sử dụng Minimax trực tiếp: hai người, lần lượt đi, biết trạng thái và luật, chuyển trạng thái xác định, trò chơi hữu hạn.
3. Biểu diễn trò chơi bằng **cây trạng thái**, với nút MAX, nút MIN, nút kết thúc và tiện ích (utility) từ góc nhìn nhất quán.
4. Tính giá trị Minimax bằng cách lan truyền điểm từ lá lên gốc và giải thích vì sao nước đi được chọn có thể không chứa điểm lá lớn nhất.
5. Viết và đọc thuật toán Minimax đệ quy, áp dụng cho cờ ca-rô 3×3.
6. Phân tích độ phức tạp, giới hạn của tìm kiếm toàn bộ cây và sự khác biệt giữa điểm kết thúc với hàm đánh giá khi giới hạn độ sâu.
7. Phát hiện lỗi thường gặp: đảo nhầm MAX/MIN, đánh giá từ góc nhìn sai, sai điều kiện kết thúc hoặc dùng giả định không phù hợp.

## 2. Bài toán: hai bên có lợi ích đối nghịch

Giả sử hai người chơi là **MAX** và **MIN**:

- MAX muốn **tối đa hóa** một đại lượng chung \(U\).
- MIN muốn **tối thiểu hóa** đúng đại lượng \(U\).
- Nếu lợi ích được biểu diễn riêng cho từng người, trò chơi tổng bằng không thỏa \(U_{\text{MAX}}(z)+U_{\text{MIN}}(z)=0\) tại mỗi trạng thái kết thúc \(z\). Vì vậy \(U_{\text{MIN}}(z)=-U_{\text{MAX}}(z)\).

Ví dụ hai bên tranh một điểm thưởng cố định: MAX nhận \(+1\) thì MIN nhận \(-1\); MAX nhận \(-1\) thì MIN nhận \(+1\); hòa thì cả hai nhận \(0\). Tỷ số bàn thắng trong một môn thể thao hoặc điểm nội bộ có thể được chuyển về hàm lợi ích phù hợp, nhưng **không nên tự cho rằng mọi tình huống nhiều bên đều tổng bằng không**.

Trong cờ ca-rô 3×3 (tic-tac-toe), có thể chọn **X = MAX**, **O = MIN** và định nghĩa tại trạng thái kết thúc:

| Kết quả cuối | \(U_{\text{MAX}}\) | \(U_{\text{MIN}}\) |
| --- | ---: | ---: |
| X thắng | +1 | −1 |
| Hòa | 0 | 0 |
| O thắng | −1 | +1 |

Điều quan trọng là **mọi giá trị trong cây đều được hiểu theo cùng góc nhìn \(U_{\text{MAX}}\)**. Vì vậy ở nút của O, dù O cố tăng lợi ích của chính mình, ta phải chọn **giá trị nhỏ nhất của \(U_{\text{MAX}}\)**.

### 2.1. Khi nào Minimax trực tiếp phù hợp?

Một bài toán có thể được mô hình hóa bằng Minimax chuẩn nếu:

1. Có đúng **hai tác nhân đối kháng** với lợi ích đối nghịch tương ứng; trọng tâm là hai người chơi trong trò chơi tổng bằng không.
2. Hai bên **luân phiên** ra quyết định, tại mỗi trạng thái chỉ một bên được chọn hành động.
3. Trạng thái hiện tại, các hành động hợp lệ và luật trò chơi được biết (**thông tin hoàn hảo**).
4. Hành động dẫn tới trạng thái kế tiếp **xác định**, không có sự kiện ngẫu nhiên chưa được mô hình hóa.
5. Có thể nhận biết trạng thái kết thúc, gán tiện ích và bảo đảm quá trình tìm kiếm kết thúc (ví dụ trò chơi hữu hạn, hoặc dùng giới hạn độ sâu).

Đây là **các giả định mô hình**, không phải tính chất mặc nhiên của mọi trò chơi. Trò chơi có xúc xắc cần xét xác suất và kỳ vọng; trò chơi ẩn bài cần suy luận trên thông tin không quan sát được; trò chơi nhiều người hay có hợp tác không thể dùng nguyên công thức hai người tổng bằng không mà không điều chỉnh.

## 3. Mô hình hóa một trò chơi thành bài toán tìm kiếm

Một trò chơi có thể được mô tả bằng các thành phần:

| Thành phần | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| Trạng thái | \(s\) | Thông tin cần thiết để xác định luật và các nước tiếp theo, gồm bàn cờ và lượt hiện tại. |
| Trạng thái khởi đầu | \(s_0\) | Tình huống xuất phát cần tìm nước đi. |
| Người sắp đi | \(\operatorname{Player}(s)\) | MAX hoặc MIN. |
| Tập nước hợp lệ | \(A(s)\) | Các hành động người đang đi có thể chọn. |
| Hàm chuyển | \(T(s,a)\) | Trạng thái sau khi chọn \(a\in A(s)\). |
| Kiểm tra kết thúc | \(\operatorname{Terminal}(s)\) | Trò chơi đã hết hay chưa. |
| Tiện ích cuối | \(U(s)\) | Điểm từ góc nhìn MAX khi \(s\) kết thúc. |
| Giá trị tối ưu | \(V(s)\) | Kết quả MAX có thể bảo đảm từ \(s\) khi cả hai chơi tối ưu. |

**Cây trò chơi (game tree)** có gốc là trạng thái cần xét, các cạnh là hành động và các nút con là trạng thái kế tiếp. Nút ở lượt MAX được gọi là nút MAX, ở lượt MIN là nút MIN; lá kết thúc mang điểm \(U(s)\). Trong trò chơi có những đường đi dẫn tới cùng một trạng thái, cấu trúc thực tế có thể là **đồ thị trạng thái**; khi liệt kê mọi chuỗi nước đi vẫn có thể hình dung như một cây, nhưng nhiều nhánh sẽ trùng trạng thái.

Đặc biệt cần phân biệt:

- **Trạng thái**: tình huống hiện tại và người đến lượt.
- **Hành động**: một lựa chọn cụ thể, ví dụ đánh X vào ô số 2.
- **Kết quả kết thúc**: thắng, thua, hòa hoặc một điểm số được quy định trước.
- **Hàm đánh giá**: ước lượng giá trị trạng thái chưa kết thúc khi không thể tìm hết cây; **không đồng nhất** với tiện ích đã biết ở lá kết thúc.

## 4. Quy tắc Minimax và công thức truy hồi

Từ một trạng thái \(s\), giả sử cả hai người chơi luôn lựa chọn tối ưu:

\[
V(s)=
\begin{cases}
U(s), & \text{nếu }s\text{ là trạng thái kết thúc};\\[4pt]
\displaystyle\max_{a\in A(s)}V(T(s,a)),
  & \text{nếu tới lượt MAX};\\[8pt]
\displaystyle\min_{a\in A(s)}V(T(s,a)),
  & \text{nếu tới lượt MIN}.
\end{cases}
\]

Ý nghĩa từng trường hợp:

- **Lá kết thúc:** không cần quyết định tiếp; trả giá trị thật của kết quả theo góc nhìn MAX.
- **Nút MAX:** giả sử các nút con đã được định giá, chọn con có \(V\) lớn nhất.
- **Nút MIN:** giả sử các nút con đã được định giá, chọn con có \(V\) nhỏ nhất vì đối thủ cố gây bất lợi lớn nhất cho MAX.

Tại gốc thuộc lượt MAX, hành động nên chọn là:

\[
a^*\in\arg\max_{a\in A(s_0)}V(T(s_0,a)).
\]

Nếu gốc đang là lượt MIN, dùng \(\arg\min\) thay vì \(\arg\max\). Khi nhiều hành động có cùng giá trị Minimax, có thể chọn theo quy tắc phụ như thứ tự hành động cố định hoặc ưu tiên thắng sớm, miễn quy tắc đó được định nghĩa rõ và không làm nhầm lẫn giá trị Minimax.

### 4.1. Vì sao gọi là “tối đa hóa trường hợp xấu nhất”?

Ở nút MAX có hai bước suy luận:

1. Với từng nước đi đầu tiên, tưởng tượng MIN được quyền chọn phản ứng bất lợi nhất cho MAX.
2. So sánh những kết quả bất lợi nhất của các nước đi và chọn nước có kết quả **cao nhất trong số đó**.

Nếu một nước đi có khả năng dẫn tới điểm \(9\), nhưng đối thủ có thể ép xuống \(2\), ta phải dùng giá trị **2** để đánh giá nước đi đó; MAX không thể tự giả định đối thủ sẽ tự chọn kết quả \(9\).

## 5. Ví dụ tính tay: cây hai tầng

Giả sử MAX ở gốc có ba hành động **A**, **B**, **C**. Sau mỗi hành động, MIN có hai cách đáp trả và trò chơi kết thúc với các điểm \(U_{\text{MAX}}\) như sau:

~~~mermaid
flowchart TD
    Root["MAX chọn nước đi"] --> A["A: MIN"]
    Root --> B["B: MIN"]
    Root --> C["C: MIN"]
    A --> A1["Lá: 3"]
    A --> A2["Lá: 5"]
    B --> B1["Lá: 2"]
    B --> B2["Lá: 9"]
    C --> C1["Lá: 4"]
    C --> C2["Lá: 6"]
~~~

Mọi điểm là tiện ích của **MAX**. Từ dưới lên:

| Nước đầu tiên của MAX | Điểm lá MIN có thể chọn | MIN chọn điểm thấp nhất | Giá trị của nước đi |
| --- | --- | ---: | ---: |
| A | 3, 5 | \(\min(3,5)\) | 3 |
| B | 2, 9 | \(\min(2,9)\) | 2 |
| C | 4, 6 | \(\min(4,6)\) | **4** |

MAX so sánh \(3,2,4\) và chọn **C**, vì \(\max(3,2,4)=4\). Nước B có lá mang điểm cao nhất toàn cây là \(9\), nhưng MIN sẽ không chọn lá đó khi có thể ép MAX nhận \(2\). Nếu MIN chơi tối ưu, nước C bảo đảm giá trị **4** trong cây này; nếu MIN mắc sai lầm, MAX có thể nhận \(6\), nhưng không nên dựa vào sai lầm của đối thủ để xây dựng chính sách.

### 5.1. Một tầng sâu hơn: MAX → MIN → MAX

Giả sử ở mỗi nút MIN tiếp theo còn hai nút MAX, mỗi nút MAX có hai lá:

| Nước ở gốc | Nút MAX con thứ nhất | Giá trị MAX 1 | Nút MAX con thứ hai | Giá trị MAX 2 | MIN chọn |
| --- | --- | ---: | --- | ---: | ---: |
| A | \(\max(3,5)\) | 5 | \(\max(2,9)\) | 9 | \(\min(5,9)=5\) |
| B | \(\max(0,4)\) | 4 | \(\max(7,1)\) | 7 | \(\min(4,7)=4\) |

Vì thế gốc MAX chọn **A**, giá trị \(\max(5,4)=5\). Ở tầng thứ ba phải **tính MAX trước**, sau đó MIN và cuối cùng MAX ở gốc. Đây là nguyên tắc **lan truyền ngược từ lá lên gốc**, không phải chọn trực tiếp chiếc lá có điểm cao nhất.

## 6. Thuật toán Minimax đệ quy

Phiên bản giả mã đơn giản:

~~~text
MINIMAX(state):
    nếu TERMINAL(state):
        trả về UTILITY_FOR_MAX(state)

    nếu PLAYER(state) == MAX:
        best = -vô_cùng
        với mỗi action trong ACTIONS(state):
            child = RESULT(state, action)
            best = max(best, MINIMAX(child))
        trả về best

    nếu PLAYER(state) == MIN:
        best = +vô_cùng
        với mỗi action trong ACTIONS(state):
            child = RESULT(state, action)
            best = min(best, MINIMAX(child))
        trả về best
~~~

Để **chọn hành động**, ở gốc tính giá trị của từng con bằng thuật toán trên rồi lấy hành động có giá trị lớn nhất nếu tới lượt MAX, hoặc nhỏ nhất nếu tới lượt MIN. Việc lưu và trả hành động tốt nhất là thao tác thêm vào phần tính giá trị.

### 6.1. Điều kiện để đệ quy đúng

- Hàm kiểm tra **kết thúc** phải được gọi trước khi sinh nước đi. Nếu không, các vị trí thắng nhưng vẫn còn ô trống có thể bị mở rộng sai.
- Hàm tiện ích phải đo **cùng một hướng** cho mọi lá (ở đây là điểm của MAX).
- Mỗi bước cần chuyển đúng **lượt người chơi** theo luật; nếu có luật “được đi thêm” hoặc “bỏ lượt”, không được đảo lượt máy móc.
- Tập hành động phải đầy đủ và hợp lệ; mỗi trạng thái chưa kết thúc cần có ít nhất một hành động hoặc một quy tắc xử lý trường hợp không còn nước.
- Tìm kiếm toàn bộ phải **kết thúc**: cây hữu hạn, có cơ chế xử lý chu kỳ/hòa lặp, hoặc có giới hạn độ sâu.

Một phép chứng minh ngắn theo quy nạp độ cao cây:

1. Ở lá kết thúc, \(V=U\) đúng theo định nghĩa.
2. Giả sử giá trị Minimax của mọi con đã đúng. Nếu đến lượt MAX, hành động tối ưu phải chọn con có giá trị lớn nhất; nếu đến lượt MIN, hành động tối ưu phải chọn con có giá trị nhỏ nhất.
3. Vì thế quy tắc truy hồi cho giá trị đúng của nút cha. Áp dụng dần đến gốc, thuật toán tìm được kết quả tối ưu dưới những giả định đã nêu.

Tính đúng đắn này dựa vào **luật và tiện ích được mô hình hóa chính xác**. Nếu hàm điểm hay luật chuyển sai, Minimax có thể tính toán đúng trên một mô hình sai của thế giới thực.

## 7. Cài đặt Python cho cờ ca-rô 3×3

Ta xây dựng một ví dụ nhỏ **tự chứa**, dùng thư viện chuẩn của Python. Giả định:

- X đi trước, X là MAX, O là MIN.
- Hai bên đi luân phiên, mỗi lượt đặt một ký hiệu vào ô trống.
- X hoặc O thắng khi có ba ký hiệu liên tiếp trên một hàng, cột hoặc đường chéo.
- Nếu cả bàn đầy và không ai thắng thì hòa.
- Điểm cuối từ góc nhìn X: thắng \(+1\), hòa \(0\), thua \(-1\).
- Bàn cờ đầu vào hợp lệ và được biểu diễn bằng tuple có chín phần tử; dấu chấm **.** là ô trống.

Mã dùng **bộ nhớ đệm (memoization)** để không tính lại giá trị của cùng một trạng thái. Đây là tối ưu tốc độ; nó **không thay đổi quy tắc Minimax**.

~~~python
from functools import cache


EMPTY = "."
WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # hàng
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # cột
    (0, 4, 8), (2, 4, 6),             # đường chéo
)


def terminal_utility(board: tuple[str, ...]) -> int | None:
    """Trả 1 nếu X thắng, -1 nếu O thắng, 0 nếu hòa, None nếu chưa xong."""
    for a, b, c in WIN_LINES:
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return 1 if board[a] == "X" else -1

    if EMPTY not in board:
        return 0

    return None


@cache
def minimax(board: tuple[str, ...], turn: str) -> int:
    """Giá trị tối ưu của trạng thái từ góc nhìn X (MAX)."""
    result = terminal_utility(board)
    if result is not None:
        return result

    next_turn = "O" if turn == "X" else "X"
    values = []
    for index, mark in enumerate(board):
        if mark == EMPTY:
            child = board[:index] + (turn,) + board[index + 1:]
            values.append(minimax(child, next_turn))

    if turn == "X":
        return max(values)
    return min(values)


def choose_move(
    board: tuple[str, ...], turn: str
) -> tuple[int, int]:
    """Trả vị trí đánh (0..8) và điểm Minimax từ góc nhìn X."""
    if len(board) != 9 or any(mark not in ("X", "O", EMPTY) for mark in board):
        raise ValueError("Bàn cờ phải có 9 ô thuộc X, O hoặc dấu chấm")
    x_count, o_count = board.count("X"), board.count("O")
    if not (
        (turn == "X" and x_count == o_count)
        or (turn == "O" and x_count == o_count + 1)
    ):
        raise ValueError("Lượt chơi không khớp số quân trên bàn")
    if terminal_utility(board) is not None:
        raise ValueError("Trò chơi đã kết thúc")

    best_index = -1
    best_score = -2 if turn == "X" else 2
    next_turn = "O" if turn == "X" else "X"

    for index, mark in enumerate(board):
        if mark != EMPTY:
            continue
        child = board[:index] + (turn,) + board[index + 1:]
        score = minimax(child, next_turn)

        if (
            best_index == -1
            or (turn == "X" and score > best_score)
            or (turn == "O" and score < best_score)
        ):
            best_index, best_score = index, score

    return best_index, best_score


board = (
    "X", "X", ".",
    "O", "O", ".",
    ".", ".", ".",
)

move, value = choose_move(board, "X")
print(f"Vị trí nên đánh: {move}; điểm Minimax của X: {value}")
assert (move, value) == (2, 1)
~~~

Trong ví dụ, bàn cờ trước lượt của X là:

~~~text
Chỉ số ô             Bàn cờ
0 | 1 | 2            X | X | .
---------            ---------
3 | 4 | 5            O | O | .
---------            ---------
6 | 7 | 8            . | . | .
~~~

X có thể đánh vào ô **2** để hoàn thành hàng trên cùng và thắng ngay, nhận \(U_{\text{MAX}}=1\). Hàm chọn nước sẽ trả về vị trí **2** cùng giá trị **1**.

### 7.1. Điểm cần đọc kỹ trong code

1. **Giá trị luôn thuộc góc nhìn X.** Khi O đến lượt, hàm lấy min của các trạng thái con. Không đổi dấu một cách ngẫu nhiên khi chuyển từ X sang O.
2. **Kiểm tra kết thúc trước khi mở rộng.** Một bên đã thắng thì không tạo thêm nước đi dù bàn cờ còn ô trống.
3. **Bàn cờ là tuple không thay đổi.** Mỗi nước đi tạo tuple mới nên tránh lỗi quên hoàn tác nước đã đi khi quay lui.
4. **Bộ nhớ đệm dùng cả bàn cờ và lượt đi** làm khóa; một trạng thái trùng được tính lại tối đa một lần trong phạm vi cache còn hiệu lực.
5. **Nếu nhiều nước cùng điểm**, code giữ vị trí có chỉ số nhỏ nhất do duyệt tăng dần và chỉ cập nhật khi giá trị tốt hơn hẳn. Vì chỉ dùng \(+1,0,-1\), code chưa ưu tiên thắng nhanh hơn hoặc thua muộn hơn.
6. **Hàm choose_move kiểm tra một phần tính hợp lệ** của dữ liệu đầu vào. Nó chưa chứng minh một trạng thái có thể thực sự đạt tới từ luật chơi (ví dụ trường hợp bên thắng đã tiếp tục được đánh); hệ thống thực tế phải kiểm soát đầy đủ quá trình tạo trạng thái.

### 7.2. Những phép đối chiếu thủ công

Để kiểm tra ý nghĩa thuật toán, thử các trạng thái:

| Tình huống | Giá trị kỳ vọng | Lý do |
| --- | --- | --- |
| Bàn kết thúc với X có ba ô liên tiếp | \(+1\) | X thắng, hàm tiện ích không cần mở rộng. |
| Bàn kết thúc với O có ba ô liên tiếp | \(-1\) | O thắng, bất lợi cho X. |
| Bàn đầy, không ai có ba ô liên tiếp | \(0\) | Hòa. |
| Bàn trống, hai bên đều chơi tối ưu | \(0\) | Cờ ca-rô 3×3 có kết quả hòa khi cả hai chơi tối ưu. |
| Bàn ví dụ, X đến lượt | Nước đi 2, giá trị \(+1\) | X thắng ngay ở hàng trên. |

Đây là các **điều kiện mong đợi về logic**, không phải bảng log đã chạy trên máy. Khi dùng bài làm bài thực hành, người học có thể đưa những trường hợp này thành kiểm thử với trạng thái hợp lệ.

## 8. Độ phức tạp và khả năng mở rộng

Đặt:

- \(b\): số nước đi hợp lệ trung bình mỗi lượt (hệ số phân nhánh).
- \(d\): số lượt tìm kiếm từ gốc đến lá xa nhất trong trường hợp đang xét.

Không dùng bộ nhớ đệm và không cắt tỉa, số nút phải xét tối đa có dạng:

\[
1+b+b^2+\cdots+b^d
=\frac{b^{d+1}-1}{b-1}
=O(b^d)\qquad(b>1).
\]

Vì vậy Minimax toàn phần có **chi phí thời gian tăng theo cấp số nhân** với độ sâu. Nếu dùng tìm kiếm theo chiều sâu và chỉ lưu đường đi hiện tại, bộ nhớ cho các khung đệ quy thường tỷ lệ \(O(d)\), chưa tính kích thước từng trạng thái và danh sách hành động. Cài đặt tạo bản sao trạng thái ở từng tầng có thể cần khoảng \(O(d\,|s|)\) cho các trạng thái đang giữ; nếu lưu nguyên cây trò chơi có thể tốn \(O(b^d)\).

Bộ nhớ đệm như trong code giúp tránh tính lại những trạng thái giống nhau. Khi đó thời gian phụ thuộc số **trạng thái phân biệt có thể tới được** và số cạnh thực sự được duyệt, thay vì chỉ số lượng đường đi; bù lại cần thêm bộ nhớ lưu cache. Không nên nhầm việc thêm cache với bảo đảm độ phức tạp luôn nhỏ trong mọi trò chơi: nhiều trò chơi có không gian trạng thái cực lớn hoặc ít trạng thái lặp.

### 8.1. Vì sao có thể giải hết trò chơi nhỏ nhưng khó giải trò chơi lớn?

- Ở cờ ca-rô 3×3, tối đa chín ô được đi; số trạng thái và độ sâu tương đối nhỏ.
- Ở những trò chơi bàn cờ lớn, số lựa chọn mỗi nước và số lượt trước khi kết thúc có thể rất lớn. Duyệt mọi kết quả tới lá là không thực tế.
- Nếu chỉ có vài giây để quyết định, phải dùng **tìm kiếm giới hạn độ sâu**, cắt tỉa, sắp xếp nước đi, bộ nhớ tra cứu hoặc các chiến lược tìm kiếm phù hợp khác.

Điểm số một mô hình ML cổ điển hoặc mô hình học sâu có thể được dùng để **ước lượng chất lượng trạng thái chưa kết thúc**, nhưng Minimax vẫn cần một quy tắc nhất quán để chuyển từ ước lượng đó sang quyết định. Việc dùng ML không loại bỏ nhu cầu kiểm tra sai số và khả năng khái quát hóa của hàm đánh giá.

## 9. Minimax giới hạn độ sâu và hàm đánh giá

Với trò chơi lớn, thường không thể đi từ trạng thái hiện tại tới mọi kết thúc. Một cách đơn giản là đặt giới hạn \(d_{\max}\) cho số tầng được xét:

~~~text
VALUE(state, depth_left):
    nếu TERMINAL(state):
        trả về UTILITY_FOR_MAX(state)

    nếu depth_left == 0:
        trả về EVALUATE_FOR_MAX(state)

    nếu PLAYER(state) == MAX:
        trả về max(
            VALUE(RESULT(state, action), depth_left - 1)
            với mọi action hợp lệ
        )

    ngược lại:
        trả về min(
            VALUE(RESULT(state, action), depth_left - 1)
            với mọi action hợp lệ
        )
~~~

Ở đây:

- **UTILITY_FOR_MAX** là kết quả thật khi trò chơi đã kết thúc.
- **EVALUATE_FOR_MAX** là hàm heuristic ước lượng giá trị khi vẫn còn khả năng đi tiếp.
- **depth_left** là số tầng còn được phép mở rộng; giảm đúng một sau mỗi hành động.

Hàm đánh giá phải dùng **một góc nhìn cố định**: điểm cao có lợi cho MAX; điểm thấp có lợi cho MIN. Trong cờ ca-rô 3×3, ví dụ một heuristic có thể thưởng các đường còn mở cho X và phạt các đường còn mở cho O; nên kiểm tra kỹ các trạng thái thắng tức thì, chặn thắng và hai mối đe dọa cùng lúc. Đối với trò chơi lớn hơn, có thể cân nhắc vị trí, vật lực, quyền kiểm soát hoặc đặc trưng do chuyên gia thiết kế.

### 9.1. Ví dụ đơn giản về horizon effect

Giả sử trong một nhánh, MIN sẽ có nước thắng sau hai lượt nữa. Nếu MAX chỉ nhìn sâu một lượt, trạng thái ngay trước đòn thắng có thể được heuristic đánh giá “tốt” và được chọn. Kết quả thực tế sau đó lại là thất bại. Đây là một dạng **hiệu ứng chân trời (horizon effect)**: nguy cơ quan trọng nằm ngay sau độ sâu cắt.

Có thể giảm rủi ro bằng tìm kiếm sâu hơn, mở rộng có chọn lọc ở các thế trận bất ổn, thiết kế heuristic kiểm tra mối đe dọa chiến thuật hoặc tìm kiếm lặp độ sâu. Tuy nhiên, heuristic không bảo đảm kết quả tối ưu như Minimax đã duyệt hết cây với tiện ích cuối chính xác.

### 9.2. Hàm heuristic và thang điểm

Không trộn thang điểm tùy tiện. Nếu điểm kết thúc là \(+1,0,-1\) nhưng heuristic cho trạng thái chưa kết thúc giá trị \(+20\), thuật toán có thể ưu tiên một trạng thái “hứa hẹn” hơn cả một trạng thái thực sự thắng, tùy cách cắt độ sâu. Một cách thực hành là đặt điểm kết thúc có giá trị ưu tiên tuyệt đối, ví dụ \(+1000\) cho thắng, \(-1000\) cho thua, còn heuristic trong khoảng nhỏ hơn. Nếu muốn ưu tiên **thắng nhanh** hoặc **thua chậm**, có thể điều chỉnh điểm kết thúc theo số lượt còn lại với một quy tắc nhất quán, rồi kiểm tra rằng điều chỉnh này không đảo ngược ưu tiên thắng/hòa/thua.

## 10. Tối ưu hóa tìm kiếm: các hướng mở rộng

Minimax là đường chuẩn để hiểu lựa chọn tối ưu khi đối thủ chơi hợp lý. Một số cải tiến phổ biến:

| Phương án | Cơ chế | Điều cần lưu ý |
| --- | --- | --- |
| **Alpha–beta pruning** | Dừng duyệt những nhánh đã được chứng minh không thể cải thiện quyết định của tổ tiên. | Với cây hữu hạn, tiện ích chính xác và triển khai đúng, giữ nguyên kết quả Minimax; hiệu quả phụ thuộc thứ tự xét nước. |
| **Move ordering** | Xét những nước có vẻ tốt trước để alpha–beta cắt được nhiều hơn. | Thứ tự nước ảnh hưởng tốc độ và cách phá hòa; không được dùng để loại nhánh tùy ý nếu cần bảo đảm tối ưu. |
| **Memoization / transposition table** | Lưu giá trị những trạng thái đã xét, dùng lại khi nhiều đường đi dẫn tới cùng trạng thái. | Cần khóa trạng thái và thông tin lượt đi đúng; với cắt độ sâu cần quản lý cả độ sâu và loại giá trị được lưu. |
| **Iterative deepening** | Tìm ở độ sâu 1, rồi 2, 3... trong giới hạn thời gian. | Kết quả của lần hoàn tất cuối được dùng khi dừng; cần quản lý ngân sách thời gian. |
| **Hàm đánh giá học được** | Dùng mô hình dự đoán giá trị các trạng thái chưa kết thúc. | Cần dữ liệu, mục tiêu huấn luyện và đánh giá ngoài mẫu; dự đoán sai có thể gây chọn nước sai. |

Trong alpha–beta, \(\alpha\) thể hiện cận dưới tốt nhất hiện có của MAX trên đường tìm kiếm, còn \(\beta\) là cận trên tốt nhất của MIN. Khi đạt \(\alpha\ge\beta\), phần nhánh còn lại không thể thay đổi kết quả tối ưu ở tổ tiên liên quan nên có thể cắt. Với thứ tự nước hoàn hảo, số nút trong trường hợp tốt nhất của alpha–beta thường được mô tả xấp xỉ \(O(b^{d/2})\); trường hợp xấu vẫn là \(O(b^d)\). Cắt tỉa **không làm cho một heuristic kém chính xác trở thành tiện ích thật**.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “MAX lấy chiếc lá có điểm lớn nhất toàn cây.” | Đối thủ MIN có quyền chọn phản ứng khác. | Tính min ở nút MIN rồi mới max ở nút MAX. |
| “MIN chọn điểm âm từ góc nhìn chính MIN.” | Giá trị trong cây đang quy ước theo MAX; đổi góc nhìn giữa chừng gây đảo dấu. | Giữ \(U_{\text{MAX}}\) xuyên suốt và dùng min tại lượt MIN. |
| “Hai người chơi đều muốn tối đa hóa điểm được ghi trong lá.” | Trò chơi tổng bằng không khiến mục tiêu hai bên đối nghịch. | Mỗi nút theo đúng chủ thể sắp đi: MAX lấy max, MIN lấy min. |
| “Nếu game có điểm cộng trừ thì chắc là tổng bằng không.” | Hai bên có thể cùng có lợi hoặc cùng chịu tổn thất; lợi ích không nhất thiết đối nhau. | Xác định hàm lợi ích riêng và kiểm tra điều kiện tổng bằng không. |
| “Cứ đệ quy là sẽ dừng.” | Trò chơi có chu kỳ hoặc không chốt hòa có thể lặp vô hạn. | Kiểm tra kết thúc, lặp trạng thái, giới hạn độ sâu và luật hòa. |
| “Điểm heuristic là kết quả cuối chắc chắn.” | Heuristic ước lượng từ trạng thái chưa kết thúc; có sai số. | Phân biệt đánh giá cắt sâu với tiện ích kết thúc, đo chất lượng heuristic. |
| “Đã có cache thì không cần tính độ phức tạp.” | Không gian trạng thái phân biệt và bộ nhớ cache vẫn có thể rất lớn. | Đo số nút/đỉnh và bộ nhớ theo trò chơi cụ thể. |
| “Minimax phù hợp nguyên dạng với trò chơi tung xúc xắc.” | Chuyển trạng thái có yếu tố ngẫu nhiên chưa được tính kỳ vọng. | Mô hình hóa nút cơ hội và dùng cách tiếp cận phù hợp như expectiminimax. |
| “O chọn min nên phải đổi dấu điểm lá sau mỗi lượt.” | Đổi dấu thêm vào công thức max/min sẽ làm sai hàm mục tiêu đã cố định. | Chỉ dùng một quy ước tiện ích; nếu dùng Negamax thì phải chuyển đổi toàn bộ công thức một cách nhất quán. |

## 12. Liên hệ với xây dựng hệ thống AI/ML thực tế

Minimax cho thấy **chọn phương pháp sau khi mô hình hóa bài toán** là điều quan trọng. Nếu luật, hành động và điểm thưởng có thể xác định chính xác, một thuật toán tìm kiếm có thể giải quyết bài toán mà không cần tập dữ liệu huấn luyện. Nếu bài toán quá lớn để tìm hết cây, việc xây dựng đặc trưng, ước lượng giá trị bằng ML và phân tích sai số trở nên hữu ích — nhưng chỉ khi có dữ liệu và cách kiểm chứng phù hợp.

Trong một hệ thống quyết định có đối thủ, cần ghi rõ:

1. **Đối thủ là ai?** Họ có thực sự lựa chọn để chống lại ta hay chỉ là môi trường không chắc chắn?
2. **Trạng thái gồm những thông tin nào?** Ta có nhìn thấy tất cả không, có thông tin ẩn hoặc sự kiện ngẫu nhiên không?
3. **Mỗi hành động có hậu quả gì?** Luật chuyển có xác định và có thể kiểm thử không?
4. **Tiện ích được xác định thế nào?** Có bảo toàn quan hệ tổng bằng không không, hay nhiều mục tiêu có thể cùng tăng/giảm?
5. **Ngân sách tính toán bao nhiêu?** Có thể tìm hết trò chơi, dùng alpha–beta hay phải cắt độ sâu?
6. **Kiểm chứng ra sao?** Có thể so nước đi với cây nhỏ biết lời giải, kiểm tra tính hợp lệ, kiểm tra hiệu năng và đánh giá trước nhiều đối thủ có trình độ khác nhau không?

Minimax tìm chính sách **tối ưu trong tình huống đối thủ tối ưu theo mô hình**. Điều đó không bảo đảm tối ưu cho mọi mục tiêu ngoài mô hình, và không tự giải quyết bài toán bảo mật, công bằng hoặc tác động xã hội. Đối với trường hợp có người thật bị ảnh hưởng, cần thiết kế hàm mục tiêu và điều kiện vận hành phù hợp trước khi tự động hóa.

## 13. Bài tập tự kiểm tra

**Bài 1 — Tính Minimax trên cây ngắn.** MAX chọn A hoặc B. Nếu chọn A, MIN có thể chọn lá điểm \(2, 7, 4\). Nếu chọn B, MIN có thể chọn lá điểm \(3, 5\). Hãy tính giá trị tại từng nút MIN, giá trị gốc và nước đi tốt nhất.

**Bài 2 — Thêm một tầng.** MAX gốc chọn A hoặc B. Nếu A, MIN chọn giữa hai nút MAX có các lá lần lượt \((6,1)\) và \((5,3)\). Nếu B, MIN chọn giữa hai nút MAX có các lá lần lượt \((4,2)\) và \((0,8)\). Hãy lan truyền giá trị từ dưới lên.

**Bài 3 — Tìm lỗi logic.** Một lập trình viên định nghĩa \(+1\) nếu X thắng, \(-1\) nếu O thắng, nhưng cả lượt X và O đều lấy max trên các nút con. Lỗi nằm ở đâu? Nếu O tối ưu, O phải làm gì?

**Bài 4 — Tìm nước thắng trong code.** Với bàn cờ:

~~~text
X | X | .
---------
O | O | .
---------
. | . | .
~~~

Đến lượt X. Theo quy ước chỉ số 0–8 và điểm từ góc nhìn X, hàm chọn nước phải trả gì? Nếu thay X bằng O đến lượt mà không sửa số quân hoặc bàn cờ, vì sao trạng thái đó không còn hợp lệ?

**Bài 5 — Chi phí tìm kiếm.** Giả sử một cây có hệ số phân nhánh cố định \(b=3\), độ sâu \(d=4\), không cắt tỉa và mọi nhánh đều đi đủ bốn tầng. Có bao nhiêu nút trong cây đầy đủ (kể cả gốc)? Điều gì xảy ra với số nút nếu độ sâu tăng lên 8?

**Bài 6 — Chọn mô hình phù hợp.** Ba trò chơi có đặc điểm: (a) hai người luân phiên, thấy toàn bộ bàn cờ, kết quả xác định; (b) hai người thấy toàn bộ bàn cờ nhưng sau mỗi nước tung xúc xắc; (c) hai người giữ bài bí mật. Bài nào phù hợp trực tiếp với Minimax chuẩn? Những trường hợp còn lại cần bổ sung yếu tố gì?

### Gợi ý đáp án và tự đối chiếu

1. **Bài 1:** \(V(A)=\min(2,7,4)=2\), \(V(B)=\min(3,5)=3\), \(V(\text{gốc})=\max(2,3)=3\). MAX chọn **B**.
2. **Bài 2:** Nhánh A: \(\min(\max(6,1),\max(5,3))=\min(6,5)=5\). Nhánh B: \(\min(\max(4,2),\max(0,8))=\min(4,8)=4\). MAX chọn **A** với giá trị **5**.
3. **Bài 3:** O là MIN nên phải chọn con có giá trị **nhỏ nhất theo điểm X**, vì điều đó làm lợi ích của O lớn nhất trong trò chơi tổng bằng không. Lấy max ở cả hai lượt biến thuật toán thành giả định đối thủ hợp tác.
4. **Bài 4:** Chọn **ô 2**, nhận điểm **+1** vì X thắng hàng đầu. Nếu O đến lượt trong khi bàn có hai X và hai O và X luôn đi trước, vi phạm quy tắc luân phiên; O chỉ đến lượt khi số quân X nhiều hơn số quân O đúng một.
5. **Bài 5:** Số nút là \(1+3+9+27+81=121\). Với độ sâu 8, số nút \(1+3+9+27+81+243+729+2187+6561=9841\). Tăng độ sâu bốn tầng làm lượng nút tăng từ 121 lên 9841 trong ví dụ cây đầy đủ.
6. **Bài 6:** (a) phù hợp với Minimax chuẩn nếu trò chơi hữu hạn và lợi ích hai người tổng bằng không. (b) cần mô hình hóa **nút cơ hội và xác suất** (ví dụ expectiminimax). (c) cần mô hình hóa **thông tin ẩn/niềm tin hoặc tập thông tin**, không áp dụng trực tiếp cây trạng thái biết rõ của Minimax chuẩn.

## 14. Ghi nhớ

- **MAX muốn tăng, MIN muốn giảm cùng một giá trị \(U_{\text{MAX}}\)**. Nếu tổng bằng không, lợi ích của MIN chính là đối của lợi ích MAX.
- **Lá mang tiện ích kết thúc, nút MAX lấy max, nút MIN lấy min**; tính từ dưới lên để có giá trị tại gốc.
- **Minimax chọn nước có kết quả bảo đảm tốt nhất khi đối thủ chơi tối ưu**, không chọn theo chiếc lá hấp dẫn nhất hoặc giả định đối thủ mắc lỗi.
- Với trò chơi hữu hạn, luân phiên, thông tin hoàn hảo và chuyển trạng thái xác định, Minimax duyệt hết cây cho nước đi tối ưu theo tiện ích được định nghĩa.
- **Chi phí tìm kiếm tăng rất nhanh theo độ sâu**; có thể dùng bộ nhớ đệm, alpha–beta, giới hạn độ sâu và hàm đánh giá, nhưng cần hiểu điều kiện bảo đảm và sai số khi thay tiện ích kết thúc bằng heuristic.
- Trong module AI_MACHINE_LEARNING, Minimax là ví dụ rõ ràng về **giải bài toán bằng tìm kiếm và suy luận**. Chỉ dùng học máy khi có lý do như xấp xỉ giá trị ở không gian trạng thái quá lớn, đồng thời phải kiểm chứng chất lượng và khả năng khái quát hóa.
