# Monte Carlo Tree Search và cân bằng khám phá với khai thác

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Monte Carlo Tree Search (MCTS)** giải quyết bài toán tìm kiếm quyết định tuần tự bằng cách xây dựng cây **từng phần** và ước lượng chất lượng hành động thông qua các lần mô phỏng.
2. Mô tả và thực hiện bốn pha **selection → expansion → simulation (rollout) → backpropagation**, bao gồm cách cập nhật thống kê khi hai người chơi có mục tiêu đối kháng.
3. Tính giá trị **UCT** (Upper Confidence bounds applied to Trees), phân biệt thành phần **khai thác** với **khám phá**, và giải thích tác động của hệ số khám phá.
4. Cài đặt MCTS tối giản bằng Python cho trò chơi hai người, luân phiên, tổng bằng không; chọn nước đi dưới một ngân sách mô phỏng hữu hạn.
5. Nhận diện sự khác biệt với minimax/alpha-beta, các giới hạn của rollout và cách đánh giá chất lượng lời giải dưới ngân sách thời gian, bộ nhớ.

Bài nằm trong chương **Tìm kiếm đối kháng** của module **AI_MACHINE_LEARNING**. Module hướng tới chuyển bài toán thực tế thành tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, lựa chọn đặc trưng, huấn luyện và so sánh mô hình cũng như phân tích khả năng khái quát hóa. MCTS thuộc nhánh **lập kế hoạch/tìm kiếm**: có thể dùng trực tiếp với mô hình quy tắc của trò chơi mà **không cần huấn luyện từ dữ liệu**. Trong những hệ thống phức tạp, một mô hình học máy vẫn có thể cung cấp heuristic, chính sách gợi ý hoặc ước lượng giá trị để hỗ trợ MCTS.

## 1. Bài toán đối kháng cần giải quyết

Xét trò chơi hai người luân phiên chọn hành động: người chơi MAX muốn tối đa hóa kết quả của mình, người chơi MIN muốn giảm kết quả của MAX. Trong trò chơi **tổng bằng không**, lợi ích của hai người chơi trái dấu:

\[
u_{\mathrm{MAX}}(z)=-u_{\mathrm{MIN}}(z),
\]

với \(z\) là trạng thái kết thúc. Ví dụ có thể quy ước thắng \(+1\), hòa \(0\), thua \(-1\) từ góc nhìn của một người chơi cụ thể.

Để mô hình hóa trò chơi bằng thuật toán tìm kiếm, cần xác định:

| Thành phần | Ký hiệu | Câu hỏi thực tế |
|---|---|---|
| Trạng thái | \(s\) | Tất cả thông tin nào quyết định nước đi hợp lệ và kết quả tiếp theo? |
| Người đến lượt | \(p(s)\) | Ai đang phải quyết định ở trạng thái này? |
| Hành động hợp lệ | \(A(s)\) | Những nước nào được phép thực hiện? |
| Quy tắc chuyển | \(T(s,a)\) | Chọn \(a\) dẫn đến trạng thái nào? |
| Điều kiện kết thúc | \(\operatorname{terminal}(s)\) | Trò chơi có kết thúc chưa? |
| Kết quả cuối | \(u(s,z)\) hoặc \(u_p(z)\) | Thắng, thua, hòa được chấm thế nào theo từng góc nhìn? |

**Giả định của bài:** phần lớn ví dụ xét trò chơi **hai người, hữu hạn, luân phiên, thông tin đầy đủ, không có yếu tố ngẫu nhiên và tổng bằng không**. Với trò chơi có xúc xắc, nhiều người chơi, thông tin ẩn hoặc quyền đi không luân phiên, thuật toán vẫn có các biến thể nhưng phải điều chỉnh luật mô phỏng, tập thông tin và cách cập nhật giá trị.

### Vì sao cần tìm kiếm xấp xỉ?

Nếu mỗi trạng thái có khoảng \(b\) hành động và trò chơi cần \(d\) lượt, cây đầy đủ có thể có \(O(b^d)\) nút lá. Minimax duyệt đầy đủ cây trong độ sâu cho phép có thể quá đắt với \(b,d\) lớn.

MCTS dùng **ngân sách mô phỏng** để khám phá tập con những nhánh được ưu tiên. Thuật toán duy trì một cây đã thăm và liên tục chọn một nhánh, thử thêm trạng thái mới, mô phỏng kết quả, rồi dùng kết quả ấy để điều chỉnh việc chọn nhánh trong những vòng sau.

## 2. Trực giác: khai thác và khám phá

Giả sử từ trạng thái hiện tại có ba hành động:

- **A:** đã được mô phỏng nhiều lần và thường dẫn đến thắng.
- **B:** đã được mô phỏng vài lần, kết quả khá tốt nhưng còn nhiều bất định.
- **C:** hầu như chưa được thử.

Nếu luôn chọn A theo tỉ lệ thắng hiện tại, ta **khai thác (exploitation)** kiến thức đã có nhưng có thể bỏ qua B/C tốt hơn. Nếu chỉ ưu tiên những hành động ít được thử, ta **khám phá (exploration)** nhưng lãng phí ngân sách ở các hành động đã tỏ ra yếu. MCTS cần phối hợp cả hai.

Các thống kê cơ bản thường gắn với một nút/nhánh:

- \(N(s)\): số lần nút \(s\) đã được thăm qua các mô phỏng.
- \(N(s,a)\): số lần hành động \(a\) được chọn từ nút \(s\).
- \(W(s,a)\): tổng phần thưởng ghi nhận cho hành động \(a\), theo một **góc nhìn nhất quán**.
- \(Q(s,a)=W(s,a)/N(s,a)\) khi \(N(s,a)>0\): phần thưởng trung bình đã quan sát.

Trong **cây tìm kiếm** không có gộp các trạng thái trùng, mỗi con tương ứng với một hành động từ cha nên có thể lưu \(N,W\) ở **nút con** thay cho \((s,a)\). Với đồ thị có nhiều đường đi đến cùng một trạng thái, thống kê theo cạnh và theo nút có thể khác nhau; không được tùy tiện dùng chung số đếm.

> **Khai thác** trả lời “hành động nào hiện được ước lượng tốt nhất?”. **Khám phá** trả lời “hành động nào còn quá ít bằng chứng để kết luận?”. Một quy tắc cân bằng hai câu hỏi này giúp sử dụng ngân sách tìm kiếm có chủ đích.

## 3. Bốn pha của Monte Carlo Tree Search

~~~mermaid
flowchart TD
    A["Gốc: trạng thái cần chọn nước"] --> B["1. Selection: đi qua cây đã biết"]
    B --> C["2. Expansion: thêm một nút mới"]
    C --> D["3. Simulation: rollout đến kết thúc hoặc giới hạn"]
    D --> E["4. Backpropagation: cập nhật số lượt thăm và kết quả"]
    E --> F{"Còn ngân sách?"}
    F -->|"Có"| B
    F -->|"Không"| G["Chọn hành động ở gốc"]
~~~

### Pha 1 — Selection (lựa chọn)

Từ gốc, lặp lại quy tắc chọn con có ưu tiên cao theo một hàm cân bằng giữa \(Q\) và mức thiếu quan sát, chẳng hạn **UCT**. Tiếp tục đi xuống khi nút hiện tại đã được mở rộng đầy đủ và chưa phải trạng thái kết thúc. Một nút có hành động chưa tạo con thường là điểm dừng để mở rộng.

### Pha 2 — Expansion (mở rộng)

Từ nút được chọn, lấy **một hành động hợp lệ chưa được mở rộng** và thêm nút con vào cây. Một lần MCTS cơ bản thường thêm một nút; một số biến thể tạo nhiều nút hoặc trì hoãn mở rộng.

Nếu đã là trạng thái kết thúc thì không cần mở rộng. Nếu không còn hành động hợp lệ mà trò chơi chưa báo kết thúc, cần kiểm tra định nghĩa quy tắc/trạng thái: có thể có lượt bỏ qua (*pass*) hoặc luật đặc biệt.

### Pha 3 — Simulation / rollout (mô phỏng)

Từ trạng thái mới, chọn các hành động tiếp theo cho đến khi trò chơi kết thúc, rồi thu kết quả thắng/hòa/thua. Một rollout có thể:

- Chọn hành động **ngẫu nhiên hợp lệ**, dễ thực hiện nhưng có thể yếu.
- Dùng **quy tắc đơn giản** để tránh nước đi rõ ràng là sai.
- Dùng chính sách/heuristic đã học hoặc mô hình dự đoán giá trị trong một biến thể nâng cao.

Nếu trò chơi quá dài, có thể dừng rollout ở giới hạn và dùng hàm **ước lượng trạng thái**. Khi ấy phần thưởng không còn là kết quả cuối chính xác, và sai lệch của hàm đánh giá sẽ ảnh hưởng MCTS.

### Pha 4 — Backpropagation (lan truyền ngược)

Đem kết quả của rollout cập nhật dọc đường từ nút lá trở về gốc: tăng số lượt thăm, cộng phần thưởng. Đặc biệt trong tìm kiếm đối kháng, **phần thưởng phải dùng đúng góc nhìn của người chơi**.

Có hai quy ước phổ biến:

1. **Góc nhìn cố định từ gốc:** mọi nút lưu phần thưởng của người chơi gốc; khi lựa chọn ở lượt đối thủ, phải đổi quy tắc ưu tiên để phản ánh đối thủ tối ưu hóa lợi ích của họ.
2. **Góc nhìn người sắp đi ở từng nút:** mỗi nút lưu lợi ích của người chơi đến lượt tại nút; trong trò chơi hai người tổng bằng không, khi đánh giá một nút con từ góc nhìn của cha phải **đổi dấu** giá trị của con.

Cả hai cách đúng nếu nhất quán. Trộn “cộng thưởng theo người gốc” với “luôn chọn \(Q\) cao nhất ở mọi nút” có thể biến đối thủ thành người vô tình giúp ta thắng. Ví dụ Python trong bài dùng **quy ước thứ hai**.

## 4. UCT: công thức cân bằng khám phá và khai thác

Một biến thể phổ biến của quy tắc lựa chọn là **UCT**, dựa trên tinh thần UCB1 của bài toán multi-armed bandit.

Với nút cha \(s\), hành động/con \(a\) đã được thử ít nhất một lần:

\[
\boxed{\operatorname{UCT}(s,a)=
Q(s,a)+c\sqrt{\frac{\ln N(s)}{N(s,a)}}.}
\]

Trong đó:

- \(Q(s,a)\) là phần thưởng trung bình **từ góc nhìn người quyết định tại \(s\)**.
- \(N(s)\) là tổng lượt thăm của nút cha, \(N(s,a)\) là số lần nhánh được chọn.
- \(c>0\) là hệ số kiểm soát mức khuyến khích khám phá.
- Căn thức là **phần thưởng khám phá**: nhánh ít được thử sẽ nhận mức ưu tiên cộng thêm lớn hơn.

Ở mỗi nút, thuật toán chọn **giá trị UCT lớn nhất**. Logarit \(\ln\) là log tự nhiên. Hệ số \(c\) và cách chuẩn hóa \(Q\) phụ thuộc vào thang thưởng; không có một giá trị \(c\) phù hợp cho mọi trò chơi.

Nếu \(N(s,a)=0\), công thức chưa xác định; cách thông dụng là **ưu tiên thử hành động chưa được thăm ít nhất một lần** trước khi áp dụng UCT cho các con có \(N>0\).

### Ý nghĩa của hệ số khám phá

| Thiết lập | Xu hướng | Rủi ro |
|---|---|---|
| \(c\) nhỏ hoặc gần 0 | Ưu tiên nhánh đang có \(Q\) cao | Chốt quá sớm ở một ước lượng may mắn |
| \(c\) vừa phải | Cân bằng điểm hiện tại và số lần thử | Phụ thuộc phân phối phần thưởng, ngân sách và trò chơi |
| \(c\) quá lớn | Ưu tiên khám phá các nhánh ít thăm | Dùng nhiều lần mô phỏng cho nước đã có dấu hiệu yếu |

Với phần thưởng đã chuẩn hóa trong khoảng \([0,1]\), một số tài liệu dùng hệ số tương ứng với cách viết UCB1 cụ thể. Nhưng hệ số \(\sqrt{2}\) hay một con số khác **không phải tham số tối ưu cố định** của mọi phiên bản MCTS. Khi dùng phần thưởng \([-1,1]\), thang của \(Q\) đã khác; nên hiệu chỉnh \(c\) theo phép thử đại diện và ngân sách.

### Ví dụ tính tay một vòng selection

Tại một nút cha đã được thăm \(N=100\) lần, có hai hành động với thống kê tính từ góc nhìn người đang đi:

| Hành động | Số lần thử \(n\) | \(Q\) hiện tại | Mức đã quan sát |
|---|---:|---:|---|
| A | 40 | 0,80 | Được thử nhiều, phần thưởng cao |
| B | 10 | 0,50 | Được thử ít, phần thưởng trung bình |

Chọn \(c=1{,}4\) và sử dụng log tự nhiên:

\[
\begin{aligned}
\operatorname{UCT}(A)
&=0{,}80+1{,}4\sqrt{\frac{\ln100}{40}}
\approx 0{,}80+0{,}4750=1{,}2750,\\
\operatorname{UCT}(B)
&=0{,}50+1{,}4\sqrt{\frac{\ln100}{10}}
\approx 0{,}50+0{,}9501=1{,}4501.
\end{aligned}
\]

**Kết luận:** dù \(Q(B)<Q(A)\), UCT ưu tiên **B** vì chưa được thăm đủ nhiều. Số lần thử A và B không cần cộng đúng 100: lượt thăm của nút cha có thể gồm các nhánh khác. Điểm UCT **không phải xác suất thắng** và có thể lớn hơn 1; nó chỉ dùng để **so sánh ưu tiên** trong pha selection.

Sau nhiều lần khám phá B, \(N(s,B)\) tăng, phần thưởng khám phá giảm và ước lượng \(Q(B)\) được cập nhật. Nếu B thực sự không tốt, ưu tiên sẽ dần chuyển sang các lựa chọn khác; nếu B tốt, thuật toán thu được bằng chứng mới để khai thác.

## 5. Cập nhật thắng, hòa, thua đúng góc nhìn hai người chơi

Giả sử phần thưởng kết thúc dùng thang \(\{-1,0,+1\}\), trong đó \(\operatorname{reward}(p,z)\) là kết quả cho **người chơi \(p\)**:

\[
\operatorname{reward}(p,z)=
\begin{cases}
+1,&p\text{ thắng},\\
0,&\text{hòa},\\
-1,&p\text{ thua}.
\end{cases}
\]

Với quy ước **mỗi nút lưu phần thưởng cho người sẽ đi tại nút đó**, sau rollout kết thúc tại \(z\):

\[
N(v)\leftarrow N(v)+1,\qquad
W(v)\leftarrow W(v)+\operatorname{reward}(p(v),z).
\]

Mỗi nút trên đường từ lá về gốc nhận phần thưởng **theo chính người chơi của nút**. Trong trò chơi hai người tổng bằng không, nếu con \(v'\) đến lượt đối phương thì:

\[
Q_{\text{góc nhìn cha}}(v')=-\frac{W(v')}{N(v')}.
\]

Do vậy, điểm ưu tiên của con \(v'\) từ góc nhìn của cha có thể viết:

\[
\operatorname{UCT}_{\mathrm{parent}}(v')=
-\frac{W(v')}{N(v')}
+c\sqrt{\frac{\ln N(\operatorname{parent}(v'))}{N(v')}}.
\]

Nếu thống kê lưu trực tiếp trên **cạnh** theo góc nhìn người đi tại cha thì không cần đổi dấu theo biểu thức trên, vì \(Q(s,a)\) đã có đúng góc nhìn. Điều quan trọng là nêu rõ quy ước từ đầu.

**Minh họa:** ở nút con có 10 lượt mô phỏng, trong đó người đến lượt tại nút con thắng 7 và thua 3, giá trị trung bình của con là \((7-3)/10=0{,}4\). Từ góc nhìn của người chơi ở nút cha (đối thủ của người chơi ở con), cùng nhánh ấy có giá trị \(-0{,}4\), không phải \(+0{,}4\).

Trong trò chơi có **hòa**, cần quy ước rõ điểm hòa; nhiều hệ thống có thể chọn 0, hoặc chuẩn hóa thắng/hòa/thua thành 1/0,5/0 nhưng phải chuyển đổi nhất quán. Với trò chơi không tổng bằng không hoặc có nhiều hơn hai người chơi, đổi dấu đơn giản **không còn đủ**: phải lưu hoặc suy ra phần thưởng của từng người chơi.

## 6. Ví dụ nhỏ: trò lấy 1 hoặc 2 viên sỏi

Ta dùng trò chơi xác định hoàn toàn để quan sát MCTS:

1. Ban đầu có **7 viên sỏi**, hai người chơi luân phiên.
2. Mỗi lượt **bắt buộc** lấy 1 hoặc 2 viên, không vượt số viên còn lại.
3. Người lấy **viên cuối cùng thắng**; không có hòa.
4. Không có yếu tố ngẫu nhiên trong luật chơi. Sự ngẫu nhiên của MCTS đến từ **cách chọn rollout**.

Trạng thái đủ thông tin là \((n,p)\): còn \(n\) viên và đến lượt người chơi \(p\), với \(p\in\{+1,-1\}\). Hành động là \(\{1,2\}\cap\{a:a\le n\}\); thực hiện hành động \(a\) chuyển sang \((n-a,-p)\).

Các trạng thái **còn bội số của 3 viên** là thế thua cho người đang đến lượt khi cả hai chơi tối ưu:

- Với \(n=0\), người đang đến lượt đã thua (đối thủ vừa lấy viên cuối).
- Nếu đối thủ phải chơi từ \(n=3k\), họ lấy 1 hoặc 2 thì ta lấy lần lượt 2 hoặc 1 để trả lại một bội số của 3.
- Ở các trạng thái \(n=3k+1\) hoặc \(3k+2\), người đang đi có thể lấy 1 hoặc 2 để đẩy đối thủ về bội số của 3.

Từ **7 viên**, nước đi tối ưu là **lấy 1** để đối thủ còn 6 viên. Lấy 2 để đối thủ còn 5 viên là bất lợi nếu đối thủ chơi tối ưu.

~~~mermaid
flowchart TD
    S["7 viên / người 1 đến lượt"] -->|"Lấy 1"| A["6 viên / người 2 đến lượt<br/>thế thua nếu chơi tối ưu"]
    S -->|"Lấy 2"| B["5 viên / người 2 đến lượt<br/>thế thắng nếu chơi tối ưu"]
    A -->|"Lấy 1"| A1["5 viên / người 1 đến lượt"]
    A -->|"Lấy 2"| A2["4 viên / người 1 đến lượt"]
    B -->|"Lấy 2"| B1["3 viên / người 1 đến lượt<br/>thế thua nếu chơi tối ưu"]
~~~

MCTS **không được cung cấp trước** quy tắc bội số của 3 trong ví dụ mã bên dưới. Thuật toán chỉ biết luật sinh nước đi, điều kiện kết thúc và kết quả thắng/thua. Khi có nhiều rollout, nó dùng kinh nghiệm mô phỏng để ưu tiên hành động; kết quả của một lần chạy với ngân sách hữu hạn vẫn có thể khác nước tối ưu.

## 7. Python: cài đặt MCTS/UCT có thể chạy độc lập

Đoạn mã dưới đây dùng **thư viện chuẩn Python 3.10+**, không cần framework học máy. Nó minh họa đầy đủ bốn pha, lưu mỗi nút một đường đi riêng và không gộp trạng thái trùng. Mỗi nút lưu \`value_sum\` từ **góc nhìn người đến lượt tại chính nút đó**.

~~~python
from __future__ import annotations

from dataclasses import dataclass, field
import math
import random


def legal_moves(stones: int) -> list[int]:
    return [move for move in (1, 2) if move <= stones]


@dataclass
class Node:
    stones: int
    to_play: int                # +1 hoặc -1
    parent: Node | None = None
    action_from_parent: int | None = None
    children: list[Node] = field(default_factory=list)
    untried_moves: list[int] = field(default_factory=list)
    visits: int = 0
    value_sum: float = 0.0      # điểm từ góc nhìn self.to_play

    def __post_init__(self) -> None:
        self.untried_moves = legal_moves(self.stones)


def choose_child_uct(parent: Node, exploration: float) -> Node:
    # Chỉ gọi sau khi mỗi con đã được thăm >= 1 lần.
    # Con lưu Q cho to_play của con, nên cha phải đổi dấu.
    def uct(child: Node) -> tuple[float, int]:
        mean_for_parent = -child.value_sum / child.visits
        bonus = exploration * math.sqrt(
            math.log(parent.visits) / child.visits
        )
        return (mean_for_parent + bonus, -child.action_from_parent)

    return max(parent.children, key=uct)


def rollout(stones: int, to_play: int, rng: random.Random) -> int:
    """Trả về người thắng (+1 hoặc -1) khi mô phỏng ngẫu nhiên."""
    while stones > 0:
        move = rng.choice(legal_moves(stones))
        stones -= move
        to_play = -to_play
    # Khi stones==0, người đến lượt hiện tại đã thua.
    return -to_play


def mcts_take_stones(
    stones: int,
    simulations: int = 3000,
    exploration: float = math.sqrt(2.0),
    seed: int = 42,
) -> tuple[int, list[dict]]:
    if stones <= 0:
        raise ValueError("Trò chơi phải bắt đầu với ít nhất một viên.")
    if simulations < 1 or exploration < 0:
        raise ValueError("simulations >= 1 và exploration >= 0.")

    rng = random.Random(seed)
    root = Node(stones=stones, to_play=+1)

    for _ in range(simulations):
        node = root

        # 1. Selection: đi qua các nút đã mở rộng đầy đủ.
        while (
            node.stones > 0
            and not node.untried_moves
            and node.children
        ):
            node = choose_child_uct(node, exploration)

        # 2. Expansion: thêm một con nếu còn hành động chưa thử.
        if node.stones > 0 and node.untried_moves:
            move = rng.choice(node.untried_moves)
            node.untried_moves.remove(move)
            child = Node(
                stones=node.stones - move,
                to_play=-node.to_play,
                parent=node,
                action_from_parent=move,
            )
            node.children.append(child)
            node = child

        # 3. Simulation: chơi ngẫu nhiên đến khi hết sỏi.
        winner = rollout(node.stones, node.to_play, rng)

        # 4. Backpropagation: mỗi nút nhận thưởng theo người
        # đến lượt tại chính nút đó, không theo người gốc.
        while node is not None:
            node.visits += 1
            node.value_sum += 1.0 if winner == node.to_play else -1.0
            node = node.parent

    # Quy ước phổ biến: chọn hành động có nhiều lượt thăm nhất.
    # Với ngân sách rất nhỏ, chưa chắc đã thử hết hành động.
    best_child = max(
        root.children,
        key=lambda child: (child.visits, -child.action_from_parent),
    )
    summary = []
    for child in sorted(root.children, key=lambda c: c.action_from_parent):
        q_for_root = -child.value_sum / child.visits
        summary.append({
            "lay_soi": child.action_from_parent,
            "so_lan_tham": child.visits,
            "gia_tri_cho_nguoi_goc": round(q_for_root, 4),
        })
    return best_child.action_from_parent, summary


if __name__ == "__main__":
    for budget in (20, 200, 3000):
        action, stats = mcts_take_stones(
            stones=7, simulations=budget, seed=42
        )
        print(f"budget={budget}, chon_lay={action}, stats={stats}")
    print("Loi giai toi uu theo ly thuyet: lay 1 vien.")
~~~

### Đọc chương trình

- \`Node\` lưu số sỏi, người đến lượt, cha, các con, hành động chưa thử, \(N\) và \(W\).
- **Selection** chọn con bằng UCT; người đến lượt ở con là đối thủ của người đến lượt ở cha, nên điểm khai thác dùng **\`-child.value_sum / child.visits\`**.
- **Expansion** tạo đúng một con mới; con được rollout ngay trong cùng vòng mô phỏng.
- **Simulation** chọn ngẫu nhiên hành động hợp lệ đến hết sỏi. Hàm trả về **mã người thắng**, không phải tỉ lệ thắng.
- **Backpropagation** duyệt lại các nút đã đi qua, tăng \`visits\` và cộng \(+1/-1\) theo người đến lượt **tại mỗi nút**.
- **Quyết định ở gốc** lấy con có **số lượt thăm nhiều nhất**. Đây là chính sách trả hành động khác với hàm UCT dùng **trong khi** thăm dò.
- Seed giúp một môi trường và hiện thực cố định có thể tái lập chuỗi lựa chọn ngẫu nhiên, nhưng không phải cam kết tất cả phiên bản Python hoặc thay đổi mã sẽ cho kết quả giống hệt.

Với nhiều mô phỏng, thuật toán thường học cách ưu tiên **lấy 1 viên** từ trạng thái 7 viên. Các con số số lượt thăm và điểm bình quân không được nêu cố định vì phụ thuộc seed, ngân sách, quy tắc rollout, cách xử lý hòa và hệ số \(c\). Chương trình trên chỉ in thống kê quan sát của một thí nghiệm cụ thể.

**Cách đọc \(Q\):** vì reward là \(\pm1\) và không có hòa, \(Q_{\mathrm{root}}\) là *trung bình kết quả mô phỏng*, còn \((Q_{\mathrm{root}}+1)/2\) là tần suất thắng mẫu của người gốc trong các rollout đi qua nhánh. Nó **không nhất thiết là xác suất thắng đã hiệu chỉnh** trước đối thủ chơi tối ưu, do chính quá trình chọn nhánh và chính sách rollout tạo thiên lệch mẫu.

## 8. Chọn hành động cuối: lượt thăm hay giá trị trung bình?

**Trong khi tìm kiếm**, UCT dùng \(Q+\text{bonus}\) để tiếp tục thử những nhánh ít thông tin. **Khi hết ngân sách**, thường chọn một quy tắc quyết định ở gốc, chẳng hạn:

1. **Robust child:** hành động có \(N(s,a)\) lớn nhất (được dùng trong ví dụ).
2. **Max value child:** hành động có \(Q(s,a)\) cao nhất, với quy định tối thiểu số lượt thăm để tránh chọn nhánh được thử một lần và thắng may mắn.
3. **Kết hợp thống kê và tiêu chí an toàn:** chọn từ các hành động đủ lượt thăm, hợp lệ và không vi phạm ràng buộc nghiệp vụ.

Ví dụ: A được thử 100 lần, \(Q=0{,}40\); B chỉ thử 1 lần, \(Q=+1{,}00\). Chọn đơn thuần max \(Q\) sẽ ưu tiên B dù bằng chứng rất ít. Chọn max visits ưu tiên A; cả hai là heuristic quyết định, không phải bằng chứng tối ưu trong mọi trường hợp.

Nếu biến thể có mạng chính sách tạo phân phối xác suất để chọn nước đi, còn có thể biến tần suất thăm thành phân phối lấy mẫu với **temperature**. Đây là chính sách ra quyết định bổ sung, cần tách khỏi quy tắc UCT khi lựa chọn nhánh nội bộ.

## 9. MCTS so với minimax, alpha-beta và rollout ngẫu nhiên

| Tiêu chí | Minimax | Alpha-beta pruning | MCTS/UCT |
|---|---|---|---|
| Cách duyệt | Tìm kiếm cây đến giới hạn độ sâu; xét max/min | Như minimax, cắt nhánh không thể đổi kết quả tìm kiếm dưới điều kiện áp dụng | Xây cây từng phần, hướng khám phá bằng thống kê mô phỏng |
| Thông tin cần | Luật trò chơi, hàm đánh giá lá hoặc kết quả cuối | Như minimax, thứ tự nước đi tốt giúp cắt nhiều | Luật sinh nước và kết quả rollout hoặc ước lượng giá trị |
| Ưu điểm | Giá trị đối kháng minh bạch khi duyệt đủ | Có thể giảm mạnh số nút phải duyệt mà vẫn giữ kết quả minimax ở cùng giới hạn tìm kiếm | Có thể cải thiện quyết định dần theo số lần mô phỏng, tập trung vào nhánh hứa hẹn |
| Hạn chế | Bùng nổ theo độ sâu, phụ thuộc hàm đánh giá tại cutoff | Phụ thuộc thứ tự nước đi, vẫn đắt khi cây lớn | Đánh giá nhiễu, rollout có thể yếu, không bảo đảm tối ưu sau ngân sách hữu hạn |
| Bộ nhớ | Phụ thuộc biến thể duyệt đệ quy/frontier | Tương tự duyệt sâu thông thường | Tăng theo số nút đã lưu trong cây, có thể rất lớn nếu nhiều mô phỏng |

Trong trò chơi hữu hạn, thông tin đầy đủ và tổng bằng không, **minimax đầy đủ** cho hành động tối ưu theo luật đã định; alpha-beta đúng giữ giá trị minimax bằng cách loại những nhánh đã chứng minh không ảnh hưởng kết quả. MCTS không cắt dựa trên chứng minh tương tự: nó dùng *ngân sách và ước lượng* để phân phối công tìm kiếm.

Một hệ thống thực tế có thể kết hợp cả hai: MCTS khám phá rộng ở tầng đầu, sau đó giải chính xác những trạng thái cờ cuối đơn giản; hoặc dùng bảng tra cứu/heuristic đã học để tăng chất lượng rollout. Hiệu quả phải được đánh giá trên cùng tập trạng thái và ngân sách.

### UCT có bảo đảm tìm tối ưu không?

Cần phân biệt:

- **Tính đúng của mô hình trò chơi:** luật đi, trạng thái kết thúc và phần thưởng được cài đặt chính xác hay không.
- **Tính hội tụ về lý thuyết:** với các giả định phù hợp về trò chơi hữu hạn, lấy mẫu/phần thưởng và quy tắc khám phá, các biến thể UCT có kết quả hội tụ khi số mô phỏng tiến tới vô hạn.
- **Chất lượng thực tế:** với vài trăm hoặc vài nghìn mô phỏng, thuật toán hoàn toàn có thể chọn nước sai, nhất là khi chiến thắng chỉ bộc lộ qua chuỗi quyết định dài hoặc rollout không đại diện cho đối thủ mạnh.

Không nên suy từ kết quả hội tụ lý thuyết ra khẳng định “MCTS luôn tìm nước tối ưu” trong một thời gian hữu hạn. Cũng không nên suy từ một lần mô phỏng thắng rằng nhánh đó có giá trị minimax tốt.

## 10. Kiểm soát ngân sách và đánh đổi tài nguyên

MCTS thường cho phép giới hạn bằng **số simulation**, thời gian hoặc số nút:

| Tham số | Thay đổi điều gì? | Cần đo gì? |
|---|---|---|
| Số mô phỏng \(M\) | Mức bằng chứng thu được và mức mở rộng cây | Tỷ lệ thắng, tỉ lệ chọn đúng ở trạng thái kiểm chuẩn, độ trễ |
| Hệ số khám phá \(c\) | Tần suất thử nhánh chưa biết so với nhánh đang tốt | Chất lượng với cùng số mô phỏng, độ dao động theo seed |
| Chính sách rollout | Phân phối kết quả quan sát ở lá | Sức mạnh khi đấu đối thủ chuẩn, độ dài/chi phí rollout |
| Giới hạn rollout | Thời gian mỗi lần mô phỏng | Độ lệch của hàm đánh giá khi dừng sớm |
| Chính sách expansion | Số nút và loại trạng thái được mở | RAM, số nút, hiệu quả tìm kiếm |
| Cách tái sử dụng cây | Tiết kiệm việc tìm lại khi bước sang trạng thái kế tiếp | Độ nhất quán giữa phiên bản trò chơi, khả năng cập nhật trạng thái |

Mỗi vòng mô phỏng tốn chi phí của ba phần chính: **đi xuống cây**, **rollout** và **cập nhật đường về gốc**. Nếu chiều sâu cây đã lưu là \(h\), độ dài rollout còn lại là \(\ell\), và thao tác chọn hành động tốn chi phí đáng kể, một ước lượng cho \(M\) mô phỏng là:

\[
T\approx O\bigl(M\,[h\cdot C_{\mathrm{select}}+
\ell\cdot C_{\mathrm{step}}+h]\bigr).
\]

Đây là mô hình chi phí để lập ngân sách, không phải cận chặt cho mọi biến thể. Với selection duyệt toàn bộ \(b\) con, \(C_{\mathrm{select}}\) có thể tỷ lệ với \(b\); dùng cấu trúc dữ liệu khác hay mạng đánh giá theo batch sẽ thay đổi chi phí.

Với phiên bản mỗi simulation thêm **tối đa một nút**, số nút mới không vượt quá \(M\). Vì cây giữ các nút đã khám phá, bộ nhớ thường tỷ lệ với **số nút được lưu**, cùng số hành động/chỉ số thống kê trên nút, chứ không đơn giản chỉ theo độ sâu của một rollout. Có thể giới hạn cây, tái sử dụng hoặc cắt bỏ nhánh không còn liên quan sau nước đi thật.

**Ví dụ đo thực nghiệm:** thử \(M\in\{20,100,500,2000,5000\}\) và một vài giá trị \(c\) trên cùng bộ trạng thái. Với mỗi cặp tham số, chạy nhiều seed và ghi median/p95 độ trễ, số nút, tỉ lệ chọn hành động chuẩn nếu có lời giải tối ưu, hoặc tỉ lệ thắng khi đấu với đối thủ cố định. Chọn cấu hình trên đường đánh đổi chất lượng–tài nguyên, thay vì chỉ nhìn một ván.

## 11. Các hạn chế và lỗi thường gặp

### A. Sai góc nhìn khi đến lượt đối thủ

Đây là lỗi nghiêm trọng: cập nhật mọi nút bằng điểm của người gốc nhưng tại **mọi nút** lại chọn \(\max Q\), khiến đối thủ trong cây cũng cố làm người gốc thắng. Cách sửa là dùng góc nhìn cố định **kèm** quy tắc chọn phù hợp với người đi, hoặc dùng góc nhìn cục bộ và **đổi dấu tại cạnh đối kháng** như mã ở phần 7.

### B. Rollout ngẫu nhiên đánh giá sai chiều sâu chiến thuật

Một nước đòi hỏi nhiều bước chính xác mới thắng có thể ít thắng dưới rollout ngẫu nhiên, dù về lý thuyết là nước tốt nhất. Có thể dùng rollout theo quy tắc miền hoặc mạng giá trị để giảm nhiễu; phải kiểm tra chính sách đó có tạo ra thiên lệch mới hay không.

### C. Bỏ qua hành động chưa được thử

Khi \(N=0\), không được tính UCT bằng cách chia cho 0. Một triển khai nên ưu tiên mở rộng hết các hành động hợp lệ chưa thăm, hoặc định nghĩa quy tắc ưu tiên vô hạn cho chúng. Nếu có quá nhiều hành động, cần chiến lược như **progressive widening** để không buộc phải mở tất cả trước khi đi sâu.

### D. Đồng nhất Q với xác suất thắng thực

Tần suất thắng trong rollout là thống kê có điều kiện theo **chính sách selection và simulation**. Khi đối thủ đổi chiến lược hoặc cấu trúc rollout thay đổi, giá trị \(Q\) có thể không phản ánh xác suất thắng thực tế. So sánh với đối thủ chuẩn/giải chính xác ở các trạng thái nhỏ giúp phát hiện sai lệch.

### E. Không phân biệt trạng thái trùng và đường đi khác nhau

Một đồ thị có thể có nhiều đường đi dẫn đến cùng trạng thái. Cây MCTS cơ bản giữ các đường như những nút riêng, làm tốn bộ nhớ và số simulation. Dùng bảng chuyển vị (*transposition table*) có thể tiết kiệm nhưng phải xử lý đúng thống kê dùng chung, số lần thăm và cách cập nhật khi trạng thái có nhiều cha.

### F. Dừng mô phỏng quá sớm hoặc thưởng tùy tiện

Nếu rollout chưa đến kết thúc và mô hình đánh giá trả một điểm ước lượng, cần ghi rõ độ sâu cutoff và cách chuẩn hóa reward. Thay đổi thang thưởng mà giữ nguyên \(c\) có thể làm cân bằng exploration/exploitation thay đổi đáng kể.

### G. Lẫn thông tin ẩn với trạng thái nhìn thấy

Với trò chơi thông tin không đầy đủ, một người chơi không được dùng dữ liệu lá bài bí mật của đối thủ mà chỉ có hệ thống mô phỏng biết. MCTS thông thường trên trạng thái đầy đủ có thể gây **rò rỉ thông tin trong lập kế hoạch**. Những bài toán này cần mô hình belief/information set và biến thể như ISMCTS, cùng quy tắc lấy mẫu thông tin ẩn hợp lệ.

### H. Không đo chi phí và chất lượng ngoài ví dụ

Chỉ xem một nước MCTS thắng trên một trạng thái dễ là chưa đủ. Nên đánh giá nhiều trạng thái, nhiều ngân sách, nhiều seed, đối thủ khác nhau, tỷ lệ thắng/hòa/thua, thời gian p95, số nút và bộ nhớ. Nếu dùng một chính sách học máy để đánh giá lá, cần quản lý riêng tính tổng quát hóa của chính sách ấy.

## 12. MCTS có thể kết hợp học máy như thế nào?

Trong những bài toán có nhiều hành động hoặc rollout dài, một mô hình học máy có thể hỗ trợ MCTS:

1. **Policy prior \(P(a\mid s)\):** đề xuất các hành động triển vọng, giúp tập trung khám phá.
2. **Value estimate \(V(s)\):** ước lượng kết quả từ trạng thái không kết thúc, giảm số bước rollout đến cuối.
3. **Mô hình chuyển trạng thái được học:** nếu luật chuyển không biết hoàn toàn, dùng model-based planning, nhưng sai lệch mô hình sẽ tích lũy qua nhiều bước.
4. **Dữ liệu tự chơi:** kết quả tìm kiếm có thể dùng làm mục tiêu huấn luyện một policy/value model mới; đây là quy trình lặp phức tạp hơn so với MCTS thuần túy.

Một biến thể có prior thường dùng dạng **PUCT** với phần thưởng khám phá phụ thuộc \(P(a\mid s)\), ví dụ theo họ công thức:

\[
\operatorname{PUCT}(s,a)=Q(s,a)
+c_{\mathrm{puct}}\,P(a\mid s)
\frac{\sqrt{\sum_b N(s,b)}}{1+N(s,a)}.
\]

Đây là **một biến thể minh họa**, có nhiều chi tiết khác nhau giữa các hệ thống; PUCT không đồng nhất với công thức UCT ở phần 4. Nếu policy prior sai hoặc phân phối huấn luyện khác thực tế, việc chỉ ưu tiên prior mạnh có thể khiến tìm kiếm thiếu khám phá.

Với module AI_MACHINE_LEARNING, ranh giới cần nhớ là:

- **Tìm kiếm** quyết định *hành động nào nên chọn trong một trạng thái cụ thể* dưới ngân sách hiện có.
- **Học máy** ước lượng *quy tắc/giá trị* từ dữ liệu để tái sử dụng trên nhiều trạng thái.
- **Đánh giá** cần tách chất lượng của model học được, chất lượng chiến lược tìm kiếm và tác động khi kết hợp hai thành phần.

MCTS có thể mạnh mà không có mạng nơ-ron, và có mạng nơ-ron cũng không tự bảo đảm quyết định tối ưu.

## 13. Bài tập tự kiểm tra

Thực hiện trước khi xem gợi ý đối chiếu.

### Bài 1 — Tính điểm UCT

Tại nút cha có \(N=64\) lượt thăm, hai con có thống kê \(Q_A=0{,}70,\ N_A=32\) và \(Q_B=0{,}55,\ N_B=8\). Dùng \(c=1\), log tự nhiên và thưởng có cùng thang đo. Tính UCT của A, B và cho biết nhánh nào được chọn.

### Bài 2 — Đổi góc nhìn

Một nút con lưu kết quả của **người đến lượt ở con**: 6 thắng, 2 thua, không hòa. Tính \(Q\) của con theo thang \(-1/+1\). Khi nút cha thuộc lượt đối thủ của người ở con, cha phải đọc giá trị đó là bao nhiêu?

### Bài 3 — Phân biệt thuật toán

Cho trò chơi có hệ số phân nhánh rất lớn nhưng có thể mô phỏng luật nhanh. Giải thích vì sao MCTS có thể là lựa chọn tốt trong ngân sách hữu hạn, và nêu **một tình huống** mà minimax/alpha-beta được ưu tiên.

### Bài 4 — Thiết kế thí nghiệm

Bạn cần xây công cụ gợi ý nước đi trong trò chơi quy tắc do nhóm thiết kế. Hãy đề xuất ít nhất:

- Hai mức **ngân sách simulation** và hai giá trị hệ số khám phá.
- Hai tiêu chí chất lượng hành động.
- Hai chỉ số tài nguyên/vận hành.
- Cách kiểm soát tính công bằng giữa các cấu hình khi chạy thử.

### Bài 5 — Phân tích lỗi đối kháng

Một tác giả ghi \`value_sum\` theo góc nhìn của người chơi gốc ở **tất cả** các nút và chọn con có UCT lớn nhất ở **mọi** lượt, kể cả lượt đối thủ. Thiết kế ấy sai ở đâu? Nêu hai cách sửa nhất quán.

### Gợi ý đối chiếu

1. \(\ln64\approx4{,}1589\). \(UCT(A)=0{,}70+\sqrt{4{,}1589/32}\approx1{,}0605\); \(UCT(B)=0{,}55+\sqrt{4{,}1589/8}\approx1{,}2710\). Chọn **B** vì bonus khám phá lớn hơn.
2. \(Q_{\text{con}}=(6-2)/8=0{,}5\). Theo góc nhìn người đi ở cha, giá trị tương ứng là **\(-0{,}5\)** khi trò chơi tổng bằng không.
3. MCTS giới hạn lượng công bằng số mô phỏng và tập trung nhánh hứa hẹn; minimax/alpha-beta thường phù hợp hơn khi trò chơi đủ nhỏ để giải chính xác hoặc hàm đánh giá và thứ tự nước đi giúp cắt nhánh hiệu quả, cần bảo đảm giá trị minimax ở độ sâu quy định.
4. Ví dụ \(M=200,2000\); \(c=0{,}5,1{,}5\); chất lượng là tỉ lệ thắng đối thủ chuẩn và tỉ lệ chọn nước tối ưu trên tập bài toán nhỏ đã giải; tài nguyên là p95 latency và số nút cây. Dùng cùng tập trạng thái, cùng đối thủ, nhiều seed và cấu hình phần cứng.
5. Đối thủ đang chọn nhánh có lợi cho người chơi gốc thay vì có lợi cho chính họ. Sửa bằng (a) giữ reward cố định theo người gốc nhưng ở lượt đối thủ **chọn giá trị bất lợi cho người gốc** với quy tắc exploration được thiết kế nhất quán, hoặc (b) lưu điểm theo **người đến lượt ở mỗi nút**, và đổi dấu \(Q\) của con khi cha là đối thủ như mã minh họa.

## 14. Checklist trước khi áp dụng MCTS

| Nội dung | Câu cần xác nhận |
|---|---|
| Luật và mục tiêu | Trạng thái, hành động hợp lệ, kết thúc, thắng/thua/hòa đã chính xác chưa? |
| Góc nhìn phần thưởng | \(N,W,Q\) lưu theo nút, theo cạnh, theo người gốc hay theo người đến lượt? |
| Quy tắc selection | UCT/PUCT dùng thang thưởng nào? Cách xử lý \(N=0\), hòa điểm và hệ số \(c\)? |
| Chính sách rollout | Ngẫu nhiên, có heuristic hay hàm giá trị? Có giới hạn độ sâu và thiên lệch nào? |
| Quy tắc dừng | Số mô phỏng, thời gian hoặc số nút? Nếu hết ngân sách trước khi mở đủ hành động thì sao? |
| Cách chọn nước cuối | Max visits hay max value? Cần ngưỡng tin cậy tối thiểu không? |
| Tài nguyên | Đã đo số nút, RAM, CPU và p95 latency theo ngân sách chưa? |
| Chất lượng | Đã thử nhiều trạng thái/seed, đối thủ chuẩn và bộ tình huống chiến thuật khó chưa? |
| Điều kiện áp dụng | Có ngẫu nhiên, thông tin ẩn hoặc hơn hai người chơi khiến phải dùng biến thể không? |

**Ghi nhớ:** Monte Carlo Tree Search dùng **mô phỏng lặp lại** để phân bổ công tìm kiếm vào những hành động có triển vọng mà vẫn dành ngân sách cho các nhánh chưa đủ thông tin. **UCT** cân bằng giữa phần thưởng trung bình và độ thiếu quan sát. Để dùng MCTS đúng trong tìm kiếm đối kháng, phải duy trì **góc nhìn phần thưởng nhất quán ở mỗi lượt**, biết giới hạn của rollout và đánh giá kết quả dưới cùng ngân sách; thuật toán không tự bảo đảm nước đi tối ưu sau một số mô phỏng hữu hạn.
