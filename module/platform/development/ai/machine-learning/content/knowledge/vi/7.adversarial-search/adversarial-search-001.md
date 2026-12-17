# Mô hình hóa trò chơi với trạng thái, lượt đi và giá trị kết quả

Khi tìm đường trong một mê cung, môi trường thường được giả định không cố ý thay đổi để cản trở người tìm đường. Nhưng trong trò chơi cờ, **đối thủ có thể chọn nước đi khiến kế hoạch của ta thất bại**. Một nước đi trông có lợi ở hiện tại có thể dẫn đến thất bại sau vài lượt. Đó là lý do tìm kiếm đối kháng (*adversarial search*) cần mô hình hóa **ai được đi ở mỗi trạng thái**, các phản ứng hợp lệ của đối thủ và giá trị của các kết quả cuối cùng.

Trong chương **Tìm kiếm đối kháng** thuộc mô-đun **AI_MACHINE_LEARNING**, nội dung này mở rộng việc chuyển bài toán thực tế thành bài toán tìm kiếm. Cùng với suy luận và học máy, đây là một cách biểu diễn bài toán để hệ thống AI đưa ra quyết định. Việc định nghĩa trạng thái, luật chuyển và hàm giá trị rõ ràng cũng là nền tảng để sau này tạo đặc trưng, đánh giá các chiến lược học từ dữ liệu, so sánh phương pháp và phân tích sai số hoặc khả năng khái quát hóa.

Bài học tập trung vào **trò chơi hai người, luân phiên lượt, thông tin hoàn hảo, không có yếu tố ngẫu nhiên**, với lợi ích đối lập (*zero-sum*). Đây là các giả định của ví dụ; không phải mọi trò chơi hoặc tương tác nhiều tác nhân đều thỏa chúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tìm kiếm đường đi thông thường với tìm kiếm khi có **đối thủ chủ động lựa chọn**.
2. Biểu diễn một trò chơi bằng trạng thái ban đầu, người tới lượt, hành động hợp lệ, hàm chuyển trạng thái, điều kiện kết thúc và hàm giá trị kết quả.
3. Xác định **MAX** và **MIN** theo một góc nhìn cố định, tránh đổi dấu giá trị sai khi đến lượt đối thủ.
4. Mô hình hóa cờ ca-rô 3×3 (*Tic-Tac-Toe*) và kiểm tra các trạng thái, nước đi hợp lệ, thắng, hòa và thua.
5. Tính giá trị của một cây trò chơi nhỏ bằng nguyên lý **minimax**, rồi liên hệ tới đoạn mã Python minh họa.
6. Nhận diện giả định về thông tin, ngẫu nhiên và chu trình khiến mô hình cần được mở rộng.

## 1. Vì sao tìm kiếm đối kháng khác tìm đường?

Giả sử một robot tìm đường từ điểm A tới điểm B trong đồ thị tĩnh. Robot có quyền chọn từng cạnh; các cạnh không chủ động thay đổi theo kế hoạch của nó. Bài toán thường là **tìm một chuỗi hành động** đến đích với chi phí thấp nhất.

Ngược lại, khi chơi cờ:

- Người chơi X chọn một nước đi.
- Người chơi O **nhìn thấy nước đi đó** rồi chọn một nước đáp trả.
- X phải cân nhắc **mọi phản ứng hợp lệ của O**, đặc biệt là phản ứng khiến X gặp bất lợi nhất.
- Chuỗi nước đi dẫn đến thắng, hòa hoặc thua; cùng một lựa chọn ban đầu có thể dẫn đến nhiều kết quả tùy phản ứng của đối thủ.

Vì vậy, đầu ra có ý nghĩa thường là **một chiến lược/chính sách**: khi gặp trạng thái nào thì chọn hành động nào. Trong lúc chơi, bộ chọn nước đi có thể tính lại nước tốt nhất từ trạng thái hiện tại. Một đường đi cố định tới đích không đủ nếu sau đó đối thủ có thể rẽ sang nhánh khác.

| Khía cạnh | Tìm đường trong môi trường tĩnh | Tìm kiếm đối kháng |
| --- | --- | --- |
| Ai quyết định chuyển trạng thái? | Một tác nhân chọn hành động | Hai người thay phiên chọn hành động |
| Điều gì gây ra nhánh tìm kiếm? | Các bước đi có thể chọn | Nước đi của ta **và** phản ứng của đối thủ |
| Mục tiêu | Tới đích, giảm chi phí | Tối ưu kết quả khi đối thủ cũng ra quyết định |
| Đánh giá | Tổng độ dài, thời gian hoặc chi phí | Giá trị thắng–hòa–thua hoặc lợi ích kết quả |
| Giả định quan trọng | Cấu trúc đường đi, chi phí và ràng buộc | Luật chơi, thứ tự lượt, thông tin và mục tiêu của từng bên |

Trong trò chơi tổng bằng không, nếu X thắng thì O thua; **hai bên dùng cùng một kết quả nhưng đánh giá trái chiều**. Đó là cơ sở của mô hình MAX–MIN.

## 2. Các thành phần cốt lõi trong mô hình trò chơi

Một trò chơi luân phiên, xác định, thông tin hoàn hảo có thể biểu diễn bằng bộ:

\[
\mathcal{G}=(S,s_0,\operatorname{player},A,T,\operatorname{terminal},U).
\]

Trong đó:

| Thành phần | Ý nghĩa | Câu hỏi cần trả lời |
| --- | --- | --- |
| \(S\): tập trạng thái | Các cấu hình hợp lệ của toàn bộ trò chơi | Trạng thái phải lưu những thông tin nào để xác định nước đi tiếp theo? |
| \(s_0\): trạng thái bắt đầu | Cấu hình khi trò chơi mới bắt đầu | Bàn cờ, quân cờ và lượt đầu như thế nào? |
| \(\operatorname{player}(s)\) | Người có quyền hành động ở \(s\) | X hay O được đi tiếp? |
| \(A(s)\): nước đi hợp lệ | Tập hành động được luật cho phép | Được đặt quân ở những ô nào? |
| \(T(s,a)\): hàm chuyển | Trạng thái mới sau khi thực hiện nước \(a\) | Bàn cờ và lượt đi thay đổi thế nào? |
| \(\operatorname{terminal}(s)\) | Kiểm tra kết thúc | Đã thắng, thua hay hòa chưa? |
| \(U(s)\): giá trị kết quả | Lợi ích của kết quả cuối cùng | Kết quả thắng, hòa, thua đáng giá bao nhiêu với từng bên? |

### 2.1. Trạng thái phải đủ để quyết định tương lai

Một trạng thái không chỉ là hình ảnh bàn cờ. Nó phải chứa **mọi thông tin cần thiết để xác định những nước có thể đi và kết quả tương lai**. Với cờ ca-rô 3×3 đơn giản, ta dùng:

\[
s=(\text{board},\text{to\_move}),
\]

trong đó `board` là chín ô và `to_move` là người được đi tiếp nếu trò chơi chưa kết thúc. Việc lưu `to_move` rõ ràng giúp kiểm tra nước đi và hàm chọn MAX/MIN dễ hiểu. Trong một trạng thái sinh ra đúng theo luật, lượt đi cũng có thể suy từ số quân X và O, nhưng không nên dựa vào đếm quân khi luật trò chơi cho phép bỏ lượt hoặc có các điều kiện bổ sung.

Với các trò chơi phức tạp hơn, trạng thái có thể cần cả: bên đang đến lượt, số lượt đã đi, tài nguyên còn lại, quyền đi đặc biệt, lịch sử cần cho quy tắc lặp trạng thái hoặc đồng hồ. **Hai bàn cờ giống hình ảnh nhưng khác quyền đi đặc biệt có thể là hai trạng thái khác nhau**.

### 2.2. Nước đi hợp lệ khác với nước đi có lợi

Hàm \(A(s)\) chỉ kiểm tra **luật**: chẳng hạn đặt X vào ô trống khi tới lượt X. Nó **không** quyết định nước nào tốt nhất. Việc lựa chọn nước có lợi là trách nhiệm của thuật toán tìm kiếm sau khi đã có mô hình luật đúng.

Trong một trạng thái đã kết thúc, tập nước đi phải rỗng:

\[
\operatorname{terminal}(s)=\text{True}\ \Rightarrow\ A(s)=\varnothing.
\]

Đặt thêm quân sau khi một bên đã thắng sẽ tạo các nhánh trò chơi **không tồn tại theo luật** và có thể làm giá trị kết quả sai.

### 2.3. Hàm chuyển phải giữ bất biến

Nếu \(a\in A(s)\), hàm \(T(s,a)\) phải tạo trạng thái mới phù hợp luật. Với trò chơi luân phiên X/O:

- Chỉ **một ô trống** được thay bằng quân của người đang tới lượt.
- Những ô còn lại **giữ nguyên**.
- Lượt tiếp theo chuyển sang người kia.
- Trạng thái cũ không bị sửa tại chỗ nếu dùng cấu trúc bất biến.
- Không tạo nước đi tiếp từ một trạng thái đã kết thúc.

Biểu diễn trạng thái bằng tuple giúp dùng làm khóa của từ điển, tập `visited` hoặc bộ nhớ đệm kết quả.

## 3. Giá trị kết quả và góc nhìn của hai người chơi

Trong trò chơi hai người tổng bằng không, ta chọn **góc nhìn cố định của X**. X là **MAX**, muốn giá trị càng lớn càng tốt; O là **MIN**, muốn giá trị của X càng nhỏ càng tốt. Ví dụ:

| Kết quả | \(U_X(s)\) | \(U_O(s)\) |
| --- | ---: | ---: |
| X thắng | \(+1\) | \(-1\) |
| Hòa | \(0\) | \(0\) |
| O thắng | \(-1\) | \(+1\) |

Trong mô hình này:

\[
U_O(s)=-U_X(s).
\]

Khi viết minimax từ góc nhìn X, **không đổi dấu của \(U_X\) mỗi lần chuyển lượt**. Thay vào đó, dùng **max** tại nút X và **min** tại nút O. Một cách cài đặt khác là *negamax*, có đổi dấu theo quy ước riêng, nhưng không được trộn hai cách một cách tùy tiện.

Giá trị \(+1,0,-1\) là **thứ tự ưu tiên kết quả**, chưa phản ánh thời gian thắng hoặc mức chấp nhận rủi ro. Khi muốn “thắng càng sớm càng tốt”, ta có thể bổ sung ưu tiên theo độ sâu hoặc thiết kế hàm lợi ích khác, nhưng phải xác định rõ để không làm đảo trật tự ưu tiên thắng–hòa–thua.

### 3.1. Giá trị trạng thái cuối khác với hàm ước lượng

- **Giá trị kết quả** `U(s)` cho trạng thái **đã kết thúc** là điều được xác định từ luật thắng/hòa/thua.
- **Hàm đánh giá (evaluation function)** `E(s)` có thể ước lượng tình thế ở một trạng thái **chưa kết thúc**, khi ta không có tài nguyên để tìm đến hết ván.
- Giá trị minimax `V(s)` là kết quả suy ngược các giá trị từ những nhánh có thể xảy ra theo lựa chọn của hai bên.

Không nên gọi một trạng thái “thắng chắc” chỉ vì hàm đánh giá heuristic cho điểm cao. Chỉ kết luận thắng chắc khi luật kết thúc hoặc việc tìm kiếm/giải trò chơi cung cấp bằng chứng tương ứng.

## 4. Ví dụ đầy đủ: mô hình hóa Tic-Tac-Toe

Ta xét cờ ca-rô **3×3** gồm hai người X và O:

- X đi trước, sau đó luân phiên X–O.
- Mỗi lượt đặt một quân vào một ô trống.
- Ai có **ba quân liên tiếp** trên một hàng, cột hoặc đường chéo thì thắng ngay.
- Nếu cả chín ô đều đầy và không ai thắng thì hòa.
- Không được đánh tiếp khi có người thắng hoặc bàn cờ đầy.

Để dễ biểu diễn, đánh số các ô từ 0 đến 8:

~~~text
 0 | 1 | 2
---+---+---
 3 | 4 | 5
---+---+---
 6 | 7 | 8
~~~

Sử dụng `.` làm ô trống. Trạng thái minh họa:

~~~text
 X | X | .
---+---+---
 O | O | .
---+---+---
 . | . | .
Đến lượt: X
~~~

Viết gọn:

~~~text
board = ("X", "X", ".", "O", "O", ".", ".", ".", ".")
to_move = "X"
~~~

Tại đây X và O đều đã đi **hai quân**, nên đến lượt X là hợp lệ. Các hành động có thể chọn là các chỉ số `[2, 5, 6, 7, 8]`. Nếu X chọn ô **2**, hàng đầu thành `X X X`, ván kết thúc ngay và `U_X=+1`. Nếu X chọn ô khác, O có thể tận dụng ô **5** để tạo hàng `O O O` khi nước đó còn hợp lệ; bởi vậy phải xét **cả lượt của đối thủ**, không chỉ đếm số ô trống.

### 4.1. Các bước chuyển trạng thái

Trạng thái trước:

\[
s=(\texttt{XX.OO....},X).
\]

Hành động đặt quân X ở ô 2:

\[
a=2,\quad T(s,2)=(\texttt{XXXOO....},O).
\]

Trạng thái mới đã kết thúc vì X tạo ba ô đầu trên cùng một hàng. Trường `to_move="O"` chỉ là lượt được chuyển theo quy tắc luân phiên, **không cho phép O thực hiện nước đi mới**: `terminal` là đúng, vì vậy `A(s')` rỗng.

### 4.2. Cài đặt các thành phần của trò chơi

Đoạn mã Python sau **tự chứa**, chạy với Python 3.9 trở lên và chỉ sử dụng thư viện chuẩn. Mô hình dùng tuple bất biến để không sửa nhầm trạng thái cũ khi phân nhánh.

~~~python
from dataclasses import dataclass
from functools import lru_cache

EMPTY = "."
LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # Ba hàng
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # Ba cột
    (0, 4, 8), (2, 4, 6),             # Hai đường chéo
)


@dataclass(frozen=True)
class GameState:
    board: tuple[str, ...]
    to_move: str


def initial_state():
    return GameState((EMPTY,) * 9, "X")


def winner(board):
    for a, b, c in LINES:
        if board[a] != EMPTY and board[a] == board[b] == board[c]:
            return board[a]
    return None


def terminal(state):
    return winner(state.board) is not None or EMPTY not in state.board


def legal_actions(state):
    if terminal(state):
        return ()
    return tuple(i for i, cell in enumerate(state.board) if cell == EMPTY)


def next_state(state, move):
    if move not in legal_actions(state):
        raise ValueError(f"Nước đi không hợp lệ: {move}")

    board = list(state.board)
    board[move] = state.to_move
    next_player = "O" if state.to_move == "X" else "X"
    return GameState(tuple(board), next_player)


def utility_x(state):
    if not terminal(state):
        raise ValueError("Chỉ tính utility cho trạng thái kết thúc")

    who = winner(state.board)
    if who == "X":
        return 1
    if who == "O":
        return -1
    return 0  # Bàn đầy, không có người thắng


def print_board(state):
    for row in range(3):
        print(" ".join(state.board[row * 3:(row + 1) * 3]))


position = GameState(
    ("X", "X", ".", "O", "O", ".", ".", ".", "."),
    "X",
)

print_board(position)
print("Nước đi hợp lệ:", legal_actions(position))
after = next_state(position, 2)
print("X thắng:", winner(after.board) == "X")
print("Đã kết thúc:", terminal(after))
print("Giá trị của X:", utility_x(after))
print("Có thể đánh tiếp:", legal_actions(after))

# Kết quả:
# X X .
# O O .
# . . .
# Nước đi hợp lệ: (2, 5, 6, 7, 8)
# X thắng: True
# Đã kết thúc: True
# Giá trị của X: 1
# Có thể đánh tiếp: ()
~~~

Mô hình giả định trạng thái được tạo ra bằng `initial_state` và `next_state` hoặc từ một bàn cờ **đã xác minh hợp lệ**. Nếu ứng dụng nhận trạng thái từ bên ngoài, phải kiểm tra thêm **độ dài bàn cờ, ký hiệu, số quân, lượt đi và khả năng hai người cùng thắng** trước khi gọi các hàm này. Hàm `winner` đơn giản chỉ trả người thắng đầu tiên theo thứ tự các đường thắng; một bàn cờ mà X và O đồng thời có đường thắng phải được phát hiện là **dữ liệu đầu vào không hợp lệ**, không được âm thầm chấp nhận.

### 4.3. Những bất biến quan trọng

Với luật X đi trước và không được bỏ lượt:

1. Số quân X phải **bằng** số quân O, hoặc **nhiều hơn đúng một**.
2. Khi số quân bằng nhau, đến lượt X; khi X nhiều hơn một, đến lượt O.
3. Nếu X đã thắng, X phải nhiều hơn O đúng một quân.
4. Nếu O đã thắng, số quân hai bên phải bằng nhau.
5. Không thể vừa X thắng vừa O thắng trong một ván hợp lệ.
6. Sau khi có người thắng, không có thêm nước đi nào.

Các quy tắc này là **điều kiện cần** để phát hiện nhiều lỗi nhập liệu. Một ứng dụng nghiêm ngặt có thể xác nhận khả năng đạt được trạng thái từ đầu bằng cách tái hiện ván hoặc kiểm tra tính đạt tới.

## 5. Giá trị của một cây trò chơi bằng minimax

Ta gọi X là MAX và O là MIN. Trong trò chơi xác định, tổng bằng không, thông tin hoàn hảo, với giả định **cả hai bên lựa chọn tối ưu**, giá trị của trạng thái được định nghĩa:

\[
V(s)=
\begin{cases}
U_X(s), & \text{nếu } \operatorname{terminal}(s),\\[3pt]
\displaystyle\max_{a\in A(s)}V(T(s,a)), & \text{nếu X đến lượt},\\[6pt]
\displaystyle\min_{a\in A(s)}V(T(s,a)), & \text{nếu O đến lượt}.
\end{cases}
\]

Đây là nguyên lý **minimax**: X chọn nhánh có giá trị cao nhất sau khi đã tính đến việc O chọn nhánh thấp nhất cho X.

### 5.1. Ví dụ cây hai lượt

Giả sử X có thể chọn A hoặc B. Sau đó, O được quyền chọn giữa hai phản ứng tương ứng. Số ở lá là **giá trị lợi ích của X** (ví dụ minh họa toán học; không phải điểm thắng–hòa–thua của Tic-Tac-Toe).

~~~mermaid
flowchart TD
    R["X / MAX"] --> A["O / MIN: sau A"]
    R --> B["O / MIN: sau B"]
    A --> A1["3"]
    A --> A2["5"]
    B --> B1["2"]
    B --> B2["9"]
~~~

Tính từ các lá lên:

| Lựa chọn của X | Các giá trị O có thể buộc X nhận | Giá trị tại nút MIN | Xét từ góc nhìn X |
| --- | --- | ---: | --- |
| A | 3 hoặc 5 | \(\min(3,5)=3\) | X bảo đảm ít nhất 3 nếu O chọn bất lợi nhất |
| B | 2 hoặc 9 | \(\min(2,9)=2\) | O có thể ép X nhận 2 |

Tại gốc, X chọn:

\[
\max(\min(3,5),\min(2,9))=\max(3,2)=3.
\]

Vì vậy, X chọn **A**, dù nhánh B có lá **9** cao hơn. Chỉ nhìn phần thưởng tốt nhất có thể đạt sẽ bỏ qua phản ứng của đối thủ. Tất nhiên, đây là kết quả **với cây, giá trị và giả định O tối ưu đã cho**; không dự đoán được chắc chắn một đối thủ thực sự sẽ chơi nước nào nếu họ không chọn tối ưu.

### 5.2. Giá trị trạng thái và nước nên đi

Minimax có hai dạng đầu ra liên quan nhưng khác nhau:

- **Giá trị** `V(s)`: nếu từ trạng thái hiện tại cả hai bên chơi tối ưu, kết quả tốt nhất X có thể bảo đảm theo hàm lợi ích là gì?
- **Nước đi** `a^*`: một hành động hợp lệ đạt giá trị đó ở lượt hiện tại.

Với X tới lượt, chọn hành động có giá trị lớn nhất; với O tới lượt, chọn hành động có giá trị **nhỏ nhất theo góc nhìn X**. Nếu nhiều nước đi cùng điểm, cần quy tắc phân xử hòa điểm (*tie-breaking*) để kết quả ổn định hoặc theo tiêu chí phụ đã thỏa thuận.

## 6. Minh họa minimax trực tiếp trên mô hình Tic-Tac-Toe

Ta có thể dùng lại `GameState`, `terminal`, `utility_x`, `legal_actions` và `next_state` ở mục 4 để triển khai minimax. Hàm dưới đây tính từ **góc nhìn cố định của X**, kể cả lúc O đi.

~~~python
@lru_cache(maxsize=None)
def minimax_value(state):
    if terminal(state):
        return utility_x(state)

    values = [
        minimax_value(next_state(state, move))
        for move in legal_actions(state)
    ]
    if state.to_move == "X":
        return max(values)
    return min(values)


def choose_move(state):
    if terminal(state):
        return None, utility_x(state)

    candidates = [
        (move, minimax_value(next_state(state, move)))
        for move in legal_actions(state)
    ]
    if state.to_move == "X":
        best_value = max(value for _, value in candidates)
    else:
        best_value = min(value for _, value in candidates)

    # Khi bằng điểm, giữ nước hợp lệ đầu tiên (chỉ số nhỏ nhất).
    best_move = next(
        move for move, value in candidates
        if value == best_value
    )
    return best_move, best_value


chosen_move, value_for_x = choose_move(position)
print("X nên đi ô:", chosen_move)
print("Giá trị cho X:", value_for_x)
print("Trạng thái sau nước đi:")
print_board(next_state(position, chosen_move))

# X nên đi ô: 2
# Giá trị cho X: 1
# Trạng thái sau nước đi:
# X X X
# O O .
# . . .
~~~

Vì X có thể thắng ngay khi đặt ở ô 2, minimax chọn nước đó và giá trị của X là `+1`. Đoạn mã không huấn luyện mô hình; nó **suy ra quyết định từ luật trò chơi đã mô hình hóa**.

### 6.1. Vai trò của bộ nhớ đệm

`@lru_cache(maxsize=None)` lưu kết quả tính cho cùng một trạng thái. Nhờ `GameState` bất biến và có thể băm (hashable), các nhánh khác nhau dẫn đến **cùng bàn cờ và cùng lượt** có thể dùng lại giá trị cũ. Đây là dạng ghi nhớ trạng thái (*memoization*), hữu ích khi cây tìm kiếm có nhiều nhánh trùng nhau.

Nếu bỏ bộ nhớ đệm, mỗi nhánh vẫn đúng về mặt nguyên lý nhưng có thể tính lại nhiều lần. Ngược lại, bộ nhớ đệm không giải quyết được mọi vấn đề: trò chơi lớn có thể có quá nhiều trạng thái, và trò chơi có chu trình cần quy tắc kết thúc hoặc xử lý lặp một cách tường minh.

### 6.2. Giới hạn độ sâu

Với hệ số phân nhánh trung bình \(b\) và độ sâu xét \(d\), duyệt toàn bộ cây trò chơi có thể cần khoảng:

\[
O(b^d)
\]

nút trong trường hợp tổng quát. Tic-Tac-Toe có ít ô nên có thể tìm đến cuối ván. Cờ vua hoặc nhiều trò chơi thực tế có không gian trạng thái lớn hơn nhiều; thường cần giới hạn độ sâu, hàm đánh giá trạng thái chưa kết thúc, thứ tự xét nước đi và các tối ưu như **alpha–beta pruning**.

Khi **dừng ở độ sâu giới hạn**, giá trị heuristic `E(s)` chỉ là ước lượng; không được xem là giá trị kết thúc chính xác `U(s)`. Việc lựa chọn đặc trưng cho `E(s)` có thể dựa vào quy tắc chuyên gia hoặc mô hình học từ dữ liệu, nhưng quy ước dấu điểm và người chơi vẫn phải nhất quán.

## 7. Xác minh trạng thái, lượt đi và hàm kết quả

Mô hình sai thường do nhầm lượt, cho phép đánh sau khi đã thắng hoặc tính điểm theo sai góc nhìn. Một số ca kiểm tra nhỏ giúp phát hiện lỗi:

| Ca | Đầu vào | Kết quả kỳ vọng |
| --- | --- | --- |
| Bắt đầu | Bàn cờ trống, X đến lượt | 9 nước đi hợp lệ |
| Một nước đầu | X đặt ô 4 | Đến lượt O, ô 4 không còn trống |
| Thắng hàng | X chiếm 0,1,2 | Kết thúc, \(U_X=+1\), không còn nước đi |
| Thắng cột | O chiếm 2,5,8 trong một ván hợp lệ | Kết thúc, \(U_X=-1\) |
| Hòa | Bàn đầy, không có ba quân liên tiếp | Kết thúc, \(U_X=0\) |
| Nước không hợp lệ | Đặt quân vào ô đã có người chiếm | Báo lỗi, không thay đổi trạng thái |
| Sai lượt | Hai quân X nhưng không có O | Phải từ chối trạng thái được nhập ngoài |
| Hai người cùng thắng | X có hàng thắng và O có hàng thắng | Phải từ chối trạng thái đầu vào |

Ví dụ kiểm tra các hàm đã cài đặt, không cần thư viện kiểm thử bổ sung:

~~~python
start = initial_state()
assert start.to_move == "X"
assert len(legal_actions(start)) == 9

first = next_state(start, 4)
assert start.board[4] == EMPTY    # Trạng thái cũ không đổi
assert first.board[4] == "X"
assert first.to_move == "O"
assert 4 not in legal_actions(first)

won = next_state(position, 2)
assert winner(won.board) == "X"
assert terminal(won)
assert utility_x(won) == 1
assert legal_actions(won) == ()
assert choose_move(position) == (2, 1)

try:
    next_state(first, 4)  # Ô này đã có quân X
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối nước đi vào ô đã có quân")
~~~

Các kiểm tra trên xác nhận những tình huống quan trọng của bộ mã minh họa, nhưng **không thay thế bước kiểm tra đầy đủ tính hợp lệ của trạng thái nhập từ bên ngoài**. Khi triển khai thật, nên kiểm tra cả trường hợp kết thúc, dữ liệu sai định dạng và trạng thái không thể xuất hiện trong một ván hợp pháp.

### 7.1. Đừng nhầm cây trò chơi với đồ thị trạng thái

Cùng một trạng thái bàn cờ có thể được đạt tới bằng **những thứ tự nước đi khác nhau**. Nếu giữ toàn bộ lịch sử đi trong mỗi nhánh, ta đang duyệt một **cây các chuỗi hành động**. Nếu chỉ lưu thông tin cần thiết cho tương lai và gộp các trạng thái tương đương, ta có một **đồ thị trạng thái**.

Điều kiện để gộp đúng là hai trạng thái phải có **cùng những lựa chọn, kết quả chuyển và quyền lợi về sau**. Nếu luật phụ thuộc số lần lặp bàn cờ, thời gian còn lại hoặc lịch sử nước đi, chỉ gộp theo hình ảnh bàn cờ có thể sai. Khi đó, cần mở rộng biểu diễn trạng thái.

## 8. Giả định nào khiến bài toán phức tạp hơn?

Mô hình X/O vừa triển khai hợp lý vì **hai người, tổng bằng không, không có ngẫu nhiên, hoàn toàn quan sát được và luân phiên lượt**. Những dạng trò chơi khác đòi hỏi mô hình khác:

| Biến thể | Yếu tố bổ sung | Vì sao mô hình đơn giản chưa đủ? |
| --- | --- | --- |
| Trò chơi có xúc xắc | Kết quả ngẫu nhiên và xác suất | Có thêm **nút ngẫu nhiên**; thường cần giá trị kỳ vọng như expectiminimax |
| Bài với quân/bài úp | Thông tin ẩn, quan sát của từng người | Không thể coi người chơi biết toàn bộ trạng thái thật; có thể cần tập niềm tin (*belief state*) hoặc tập thông tin |
| Nhiều hơn hai người | Ích lợi của nhiều người | Một giá trị \(U_X\) và phép max/min xen kẽ không mô tả hết mục tiêu của tất cả |
| Hai bên có thể cùng được lợi | Lợi ích không tổng bằng không | Phải biểu diễn riêng \(U_i\) cho từng người, không mặc định \(U_O=-U_X\) |
| Hai người đi đồng thời | Quyết định không được nhìn thấy trước | Không có thứ tự X nhìn rồi O đáp lại như cây luân phiên |
| Có chu trình hoặc kéo dài vô hạn | Lặp trạng thái, quy tắc hòa và giới hạn lượt | Cần quy định thời điểm kết thúc, xử lý lặp, hoặc giá trị cho những ván không dừng |

Ví dụ, trong thương lượng kinh doanh, hai bên đôi khi có thể cùng hưởng lợi từ một thỏa thuận; mặc định đây là trò chơi **tổng bằng không** sẽ làm sai mục tiêu. Trong trò chơi có lá bài ẩn, việc đặt mọi lá bài của đối thủ vào trạng thái mà người chơi biết được sẽ vô tình trao cho tác nhân **thông tin không có trong thực tế**.

Ngoài ra, giả định “đối thủ luôn chơi tối ưu” là một **mô hình chiến lược**, không phải kết luận rằng đối thủ ngoài đời sẽ luôn làm như vậy. Một tác nhân có thể cần kết hợp tìm kiếm đối kháng với suy luận, ước lượng hành vi từ dữ liệu hoặc học máy, tùy phạm vi thông tin và yêu cầu thực tế.

## 9. Bài tập tự luyện

Các bài dưới đây có đủ dữ kiện độc lập. Hãy tự giải trước khi xem phần đáp án.

### Bài 1 — Trạng thái và nước đi

Cho bàn cờ:

~~~text
 X | O | X
---+---+---
 O | X | .
---+---+---
 . | . | O
~~~

Vẫn dùng vị trí 0–8 và luật cờ ở mục 4.

a. Đã có bao nhiêu quân X và O? Đến lượt ai?

b. Những ô nào đang trống, tức là những nước đi hợp lệ?

c. Có nước nào khiến người tới lượt thắng ngay không? Nếu có, đó là ô nào, đường thắng nào và \(U_X\) bằng bao nhiêu?

### Bài 2 — Truyền giá trị từ lá lên gốc

X là MAX và sắp chọn A hoặc B. Sau mỗi lựa chọn, O là MIN được chọn một trong hai kết quả:

| Lựa chọn của X | Hai giá trị có thể xảy ra do O chọn |
| --- | --- |
| A | \(+1\) và \(-1\) |
| B | \(0\) và \(0\) |

a. Tính giá trị minimax của A và B.

b. Nếu O tối ưu theo lợi ích đối lập với X, X nên chọn A hay B? Giải thích.

c. Tại sao nhìn riêng lá có giá trị \(+1\) không đủ để kết luận A là nước tốt hơn?

### Bài 3 — Kiểm tra một trạng thái kết thúc

Cho bàn cờ:

~~~text
 X | X | X
---+---+---
 O | O | .
---+---+---
 . | . | .
~~~

a. Đây có phải trạng thái kết thúc không? Giá trị của X là bao nhiêu?

b. Còn bao nhiêu nước đi hợp lệ?

c. Nếu lưu `to_move="O"` sau nước thắng của X, O có thể đánh tiếp không? Vì sao?

### Bài 4 — Xác định giả định

Một trò chơi có hai người, mỗi người giữ ba quân bài **úp**, tới lượt thì chọn một lá bài, sau đó tung xúc xắc để quyết định hiệu ứng. Hãy cho biết **ít nhất hai giả định** của mô hình Tic-Tac-Toe ở bài này không còn đúng và cần bổ sung thông tin gì khi biểu diễn trò chơi.

### Bài 5 — Lỗi cài đặt và tối ưu

Một bạn học lập trình:

~~~python
def wrong_value(state):
    if terminal(state):
        return utility_x(state)
    return max(
        wrong_value(next_state(state, move))
        for move in legal_actions(state)
    )
~~~

a. Vì sao hàm trên không đúng cho trò chơi X/O tổng bằng không?

b. Ở các nút O, phải dùng phép toán nào? Vì sao?

c. Nêu một cách giảm số lần tính lại trạng thái và một giới hạn khiến tìm kiếm toàn bộ vẫn khó áp dụng cho trò chơi lớn.

### Gợi ý tự đối chiếu

**Bài 1.** a. Có **3 quân X và 3 quân O**, nên X đến lượt. b. Các ô trống là **5, 6, 7**. c. X đi ô **6** sẽ tạo đường chéo **2–4–6** gồm ba quân X, thắng ngay; \(U_X=+1\).

**Bài 2.** a. \(V(A)=\min(+1,-1)=-1\), \(V(B)=\min(0,0)=0\). b. X chọn **B**, bảo đảm hòa thay vì có thể thua. c. Khi chọn A, O có thể chọn nhánh \(-1\); phải tính cả phản ứng của O.

**Bài 3.** a. Đây là trạng thái **X thắng**, nên kết thúc và \(U_X=+1\). b. Có **0 nước hợp lệ**, dù còn ô trống. c. **Không**; `terminal` được kiểm tra trước khi sinh hành động, nên trường `to_move` không trao thêm lượt ở trạng thái đã kết thúc.

**Bài 4.** Thứ nhất, có **thông tin ẩn**: người chơi không biết bài úp của đối phương; cần mô tả quan sát hoặc tập thông tin. Thứ hai, có **kết quả ngẫu nhiên từ xúc xắc**: cần mô hình xác suất và bước chuyển ngẫu nhiên. Chưa đủ dữ kiện để khẳng định đây có phải trò chơi tổng bằng không hay không.

**Bài 5.** a. Hàm luôn chọn `max` ở mọi nút nên giả định O cũng cố tăng lợi ích cho X. b. Ở nút O dùng **`min`**, vì O có mục tiêu đối lập và muốn giảm \(U_X\). c. Có thể dùng **memoization** hoặc bảng lưu trạng thái đã tính; với trò chơi có hệ số phân nhánh lớn và độ sâu cao, số nút có thể tăng theo \(O(b^d)\), nên vẫn cần tối ưu hoặc tìm kiếm giới hạn.

## Tổng kết

Trước khi tìm nước đi tối ưu, hãy **mô hình hóa đúng trò chơi**: trạng thái phải mang đủ thông tin cho tương lai; người đến lượt và tập hành động phải tuân luật; hàm chuyển không tạo trạng thái bất hợp lệ; điều kiện kết thúc ngăn đánh tiếp; và hàm giá trị phải rõ **đang đứng ở góc nhìn của ai**. Với hai người luân phiên, tổng bằng không và thông tin hoàn hảo, **minimax** diễn đạt sự lựa chọn của MAX và phản ứng bất lợi nhất từ MIN. Các ví dụ Tic-Tac-Toe cho thấy một kết quả đúng phụ thuộc trước hết vào cách ta biểu diễn **trạng thái, lượt đi và giá trị thắng–hòa–thua**, rồi mới đến kỹ thuật tăng tốc tìm kiếm.
