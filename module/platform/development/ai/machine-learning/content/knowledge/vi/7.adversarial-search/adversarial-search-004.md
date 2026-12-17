# Thiết kế hàm lượng giá khi không thể tìm đến trạng thái kết thúc

Trong nhiều trò chơi đối kháng, số nước đi hợp lệ ở mỗi lượt lớn và ván chơi có thể kéo dài hàng chục hoặc hàng trăm lượt. Thuật toán Minimax có thể tìm lựa chọn tối ưu nếu duyệt đến mọi trạng thái kết thúc của cây trò chơi, nhưng chi phí thời gian và bộ nhớ thường vượt quá tài nguyên thực tế. Khi phải **cắt tìm kiếm ở một độ sâu giới hạn**, hệ thống cần ước lượng mức độ có lợi của những trạng thái chưa kết thúc. Công cụ làm việc đó là **hàm lượng giá** (*evaluation function*, hay *heuristic evaluation*).

Trong chương **Tìm kiếm đối kháng** của module **AI_MACHINE_LEARNING**, hàm lượng giá kết nối kiến thức tìm kiếm, suy luận và học máy: ta cần xác định mục tiêu, xây dựng đặc trưng của trạng thái, kết hợp các đặc trưng thành điểm số, rồi so sánh quyết định trên nhiều tình huống để phân tích sai số và khả năng khái quát hóa. Một hàm lượng giá hợp lý không phải chỉ cho ra một con số; nó phải phản ánh lợi thế của người chơi trong bối cảnh luật chơi, tính toán được với chi phí chấp nhận được và được kiểm nghiệm trên các trạng thái chưa dùng để thiết kế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao tìm kiếm đối kháng phải dùng giới hạn độ sâu và hàm lượng giá.
2. Phân biệt **giá trị trạng thái kết thúc** với **ước lượng ở trạng thái chưa kết thúc**.
3. Xác định góc nhìn người chơi, chiều tốt/xấu của điểm số, tính đối xứng, thang điểm và các đặc trưng cần đưa vào hàm lượng giá.
4. Tính tay giá trị của lá cắt độ sâu trong Minimax và hiểu cách giá trị lan truyền qua lượt MAX/MIN.
5. Cài đặt hàm lượng giá đơn giản cho cờ ca-rô 3×3 (*tic-tac-toe*) và kết hợp với Minimax có cắt tỉa alpha–beta.
6. Nhận ra *horizon effect*, nguy cơ cộng trùng đặc trưng và cách kiểm chứng chất lượng ra quyết định dưới cùng ngân sách tìm kiếm.

## 1. Vì sao cần lượng giá ở độ sâu giới hạn?

### 1.1. Từ bài toán thực tế đến cây trò chơi

Xét trò chơi hai người luân phiên đi, không có yếu tố ngẫu nhiên, biết đầy đủ trạng thái và có mục tiêu đối kháng. Ta mô hình hóa:

| Thành phần | Ý nghĩa |
| --- | --- |
| Trạng thái \(s\) | Thông tin đủ để biết bàn chơi, người đến lượt và các nước hợp lệ. |
| \(A(s)\) | Tập nước đi hợp lệ tại trạng thái \(s\). |
| \(T(s,a)\) | Trạng thái sau khi người đến lượt đi nước \(a\). |
| Kiểm tra kết thúc | Xác định thắng, thua, hòa hoặc một kết cục theo luật chơi. |
| \(U(s)\) | **Giá trị thật** của trạng thái kết thúc theo góc nhìn đã chọn. |
| \(H(s)\) | **Giá trị ước lượng** của trạng thái chưa kết thúc khi buộc phải dừng tìm kiếm. |

Giả sử hệ số phân nhánh trung bình là \(b\) và tìm sâu \(d\) *ply* (mỗi ply là một nước đi của **một** người chơi). Cây đầy đủ có khoảng

\[
1+b+b^2+\cdots+b^d
\]

nút; khi \(b>1\), số nút tăng theo bậc \(O(b^d)\). Ví dụ, \(b=10\), \(d=6\) cho khoảng **1.111.111** nút trong cây đều 10 nhánh tính từ độ sâu 0 đến 6, trước khi tính chi phí sinh nước, phát hiện kết thúc và lượng giá. Số nút thực tế còn phụ thuộc luật chơi, trùng trạng thái và cắt tỉa; công thức chỉ minh họa mức tăng rất nhanh.

Khi có giới hạn thời gian, một chương trình thường:

1. Tìm theo Minimax hoặc Alpha–Beta đến độ sâu tối đa \(d\).
2. Nếu gặp trạng thái **kết thúc** trước giới hạn, dùng \(U(s)\).
3. Nếu đạt \(d=0\) nhưng ván **chưa kết thúc**, dùng \(H(s)\).
4. Truyền các giá trị ngược lên cây bằng quy tắc MAX/MIN để chọn nước đi.

Điểm số \(H(s)\) là một dự đoán về triển vọng tương lai, **không phải kết quả thắng/thua đã được chứng minh**.

### 1.2. Sự khác nhau giữa utility và evaluation

| Loại giá trị | Khi sử dụng | Ví dụ theo góc nhìn X |
| --- | --- | --- |
| \(U(s)\), *terminal utility* | Trạng thái đã kết thúc theo luật. | X thắng: \(+1000\); O thắng: \(-1000\); hòa: \(0\). |
| \(H(s)\), *heuristic evaluation* | Trạng thái chưa kết thúc ở giới hạn tìm kiếm. | X có nhiều thế mở hoặc sắp thắng: dương; O có lợi thế: âm. |

Giá trị \(+1000\) ở đây là **quy ước của ví dụ**, không phải độ xác suất thắng 1000% hay giá trị chung cho mọi trò chơi. Nếu có các yếu tố như ưu tiên thắng sớm, ta có thể dùng \(+1000+\text{depth\_left}\) khi X vừa thắng và \(-1000-\text{depth\_left}\) khi O vừa thắng; cần bảo đảm mọi trạng thái kết thúc vẫn được ưu tiên phù hợp so với điểm heuristic.

Một lỗi phổ biến là gặp trạng thái đã thắng nhưng vẫn gọi hàm lượng giá thông thường. Nếu heuristics chấm thế cờ thắng ít điểm hơn một thế cờ “trông đẹp”, thuật toán sẽ bỏ qua chiến thắng chắc chắn. Vì thế, **kiểm tra kết thúc phải thực hiện trước kiểm tra giới hạn độ sâu**.

## 2. Hàm lượng giá cần trả lời câu hỏi gì?

Một hàm lượng giá hữu dụng nên trả lời: **“Nếu phải dừng tính toán tại trạng thái này, phe đang được đánh giá có lợi thế hay bất lợi bao nhiêu?”** Để trả lời nhất quán, cần làm rõ các yếu tố sau.

### 2.1. Chọn một góc nhìn cố định

Với trò chơi đối kháng tổng bằng không và giá trị đặt theo người chơi X:

- \(H(s)>0\): trạng thái có lợi cho **X**.
- \(H(s)<0\): trạng thái có lợi cho **O**.
- \(H(s)\approx0\): không thấy lợi thế rõ rệt theo những đặc trưng đang đo.

Trong Minimax, X là người **MAX** và O là người **MIN**. Không được tùy ý đổi điểm số sang góc nhìn “người đang đến lượt” mà không đổi tương ứng công thức đệ quy. Nếu dùng cách biểu diễn *Negamax* (điểm từ góc nhìn người đến lượt), công thức và việc đổi dấu phải được thiết kế nhất quán.

Nếu một luật chơi đối xứng giữa X và O, hàm lượng giá thường nên có tính chất:

\[
H(\operatorname{swapPlayers}(s))=-H(s)
\]

với điều kiện phép hoán đổi đổi cả quân cờ và thông tin người đến lượt khi cần. Đây là phép kiểm thử hữu ích để phát hiện hàm vô tình ưu ái một bên.

### 2.2. Chọn đặc trưng phản ánh khả năng thắng

Một mô hình lượng giá đơn giản thường có dạng tổng có trọng số:

\[
\boxed{H(s)=\sum_{i=1}^{k}w_i\,\phi_i(s)}
\]

trong đó \(\phi_i(s)\) là đặc trưng đo được ở trạng thái \(s\), \(w_i\) là mức ảnh hưởng của đặc trưng đó. Có thể thêm hằng số nếu có cơ sở, nhưng cần bảo toàn ý nghĩa góc nhìn và tính đối xứng khi luật chơi đối xứng.

Các nhóm đặc trưng thường gặp:

| Nhóm đặc trưng | Ví dụ | Cần cẩn trọng |
| --- | --- | --- |
| **Ưu thế vật chất/tài nguyên** | Số quân còn lại, số quân có giá trị, năng lượng, lượt hành động khả dụng. | Giá trị một quân có thể khác tùy vị trí hoặc giai đoạn ván. |
| **Khả năng tạo thắng lợi** | Đường thắng còn mở, số quân liên tiếp, cơ hội hoàn thành mục tiêu. | Một mối đe dọa có thể bị chặn ngay ở lượt sau. |
| **Đe dọa chiến thuật** | Đang có nước thắng ngay; đối thủ có nước thắng ngay; nhiều đe dọa đồng thời. | Thứ tự lượt và khả năng đối thủ phản đòn rất quan trọng. |
| **Kiểm soát vị trí** | Ô trung tâm, đường đi chiến lược, khu vực an toàn. | Giá trị ô thay đổi theo luật chơi và trạng thái xung quanh. |
| **Tính cơ động** (*mobility*) | Số nước hợp lệ hoặc số nước an toàn mà mỗi bên có thể thực hiện. | Nhiều nước hợp lệ không nhất thiết đồng nghĩa nhiều nước tốt. |
| **An toàn/rủi ro** | Mức nguy hiểm của quân chủ chốt, vị trí dễ bị tấn công. | Đừng cộng lặp rủi ro nếu đã tính qua đặc trưng khác. |
| **Giai đoạn trò chơi** | Đầu, giữa, cuối ván; số ô trống hoặc tài nguyên còn lại. | Một bộ trọng số cố định có thể không phù hợp mọi giai đoạn. |

Không cần đưa tất cả các nhóm vào một trò chơi cụ thể. Ví dụ, ở cờ 3×3, “số ô trống” gần như chỉ phụ thuộc số lượt đã đi, khó phản ánh trực tiếp việc **X hay O đang hơn thế**. Trong cờ có nhiều loại quân, vị trí và an toàn quân chủ lực có thể quan trọng hơn.

### 2.3. Quy ước thang điểm và giữ tính nhất quán

Khi dùng \(H(s)\) như tổng nhiều đặc trưng, cần biết **đơn vị và miền giá trị**:

- Nếu đếm số quân có thể từ 0 đến 20, còn độ an toàn chỉ từ 0 đến 1, trọng số phải được chọn theo mục tiêu; không thể cộng trực tiếp rồi mặc định hai đại lượng quan trọng ngang nhau.
- Với các đặc trưng có miền giá trị rất khác, có thể chuẩn hóa theo cận, miền quan sát hoặc đơn vị ý nghĩa trước khi gán trọng số. Tham số chuẩn hóa học từ dữ liệu cần được xác định trên **tập phát triển**, tránh dùng tập đánh giá cuối để điều chỉnh.
- Phải tránh trường hợp “một nửa nước thắng chắc chắn” có điểm thấp hơn thế cờ heuristic hấp dẫn nhưng chưa thắng. Một cách trong trò chơi hữu hạn là chọn giá trị terminal có độ lớn lớn hơn **cận tuyệt đối** của mọi điểm heuristic có thể có.
- Nếu dùng giới hạn cho \(H(s)\), hãy kiểm tra clipping có làm mất khả năng phân biệt các trạng thái tốt/xấu rõ ràng hay không.

**Không nên diễn giải điểm \(+8\) là gấp đôi khả năng thắng so với \(+4\)**. Nó chỉ là điểm xếp hạng nội bộ, trừ khi được hiệu chuẩn theo một đại lượng có ý nghĩa thống kê và đánh giá rõ ràng.

## 3. Từ lá lượng giá đến quyết định Minimax

### 3.1. Công thức tìm kiếm có giới hạn độ sâu

Xét hàm \(V(s,d)\) là giá trị tìm kiếm từ trạng thái \(s\) với tối đa \(d\) ply còn lại:

\[
V(s,d)=
\begin{cases}
U(s), & \text{nếu }s\text{ đã kết thúc},\\[2pt]
H(s), & \text{nếu }d=0\text{ và }s\text{ chưa kết thúc},\\[2pt]
\max\limits_{a\in A(s)}V(T(s,a),d-1), & \text{nếu X đến lượt},\\[2pt]
\min\limits_{a\in A(s)}V(T(s,a),d-1), & \text{nếu O đến lượt}.
\end{cases}
\]

Với công thức này, \(U,H\) đều được tính theo **góc nhìn cố định của X**. MAX kỳ vọng đối thủ chọn nước bất lợi nhất cho mình; MIN cũng hành động tối ưu theo mục tiêu đối kháng.

Trong trò chơi tổng bằng không, xác định, thông tin hoàn hảo, Minimax dựa trên giả định cả hai người chọn tối ưu theo cùng luật và giá trị. Khi cắt độ sâu bằng \(H\), kết quả chỉ **tối ưu đối với cây đã cắt và những giá trị lượng giá đang sử dụng**, chưa chứng minh tối ưu đối với toàn bộ ván.

### 3.2. Ví dụ tính tay: chọn nước theo phản ứng đối thủ

Giả sử X có hai nước ứng viên A và B. Mỗi nước dẫn tới lượt O, rồi cây bị cắt ở các trạng thái chưa kết thúc. Các điểm số bên dưới là **điểm heuristic giả định theo góc nhìn X**:

```text
                       X (MAX)
                     /         \
                    A           B
                  O (MIN)     O (MIN)
                  /    \       /    \
                +6     -4    +1     +3
```

- Nếu X chọn A, O sẽ chọn nhánh có điểm \(-4\); giá trị được truyền lên là \(\min(6,-4)=-4\).
- Nếu X chọn B, O sẽ chọn nhánh có điểm \(+1\); giá trị được truyền lên là \(\min(1,3)=1\).
- X chọn \(\max(-4,1)=1\), tức **B**.

Nhìn riêng lá có điểm \(+6\) sẽ khiến ta đánh giá cao A, nhưng đối thủ không có nghĩa vụ chọn nhánh có lợi cho X. **Điểm lượng giá chỉ có ý nghĩa trong cấu trúc lượt đi và khả năng đáp trả**.

### 3.3. Alpha–Beta có thay đổi hàm lượng giá không?

Cắt tỉa **alpha–beta** duy trì hai ngưỡng:

- \(\alpha\): giá trị tốt nhất MAX đã biết có thể bảo đảm trên đường xét.
- \(\beta\): giá trị tốt nhất MIN đã biết có thể bảo đảm trên đường xét.

Khi \(\alpha\ge\beta\), có thể bỏ qua những nhánh không ảnh hưởng tới quyết định cuối cùng. Với **cùng cây, cùng độ sâu và cùng hàm lượng giá**, alpha–beta cho kết quả Minimax tương đương nhưng có thể xem ít nút hơn. Thứ tự nước đi tốt thường giúp cắt tỉa nhiều hơn, từ đó cho phép tìm sâu hơn trong cùng ngân sách.

Điều quan trọng là: **alpha–beta không làm \(H(s)\) chính xác hơn**. Nó chỉ giảm công việc cần làm để tìm kết quả của Minimax ở độ sâu đang xét.

## 4. Ví dụ thiết kế hàm lượng giá cho cờ 3×3

### 4.1. Xác định luật và cách chấm

Trò chơi cờ 3×3 có 9 ô. Hai người X và O lần lượt đặt quân vào ô trống; người có ba quân của mình trên một hàng, cột hoặc đường chéo thắng. Nếu hết ô mà không ai thắng thì hòa.

Ví dụ bàn cờ:

```text
X | . | X
---------
. | O | .
---------
. | . | .
```

Dấu `.` là ô trống. Có **8 đường** có thể tạo ba quân liên tiếp: 3 hàng, 3 cột và 2 đường chéo.

Ta gọi một đường là **mở cho X** khi có ít nhất một X và **không có O** trên đường đó. Tương tự, đường mở cho O có ít nhất một O và không có X. Đường có cả hai ký hiệu bị chặn đối với cả hai bên.

Thiết kế trọng số ban đầu:

| Tình trạng một đường chưa hoàn thành | Điểm đóng góp |
| --- | ---: |
| 1 X, 2 ô trống | \(+1\) |
| 2 X, 1 ô trống | \(+10\) |
| 1 O, 2 ô trống | \(-1\) |
| 2 O, 1 ô trống | \(-10\) |
| Có cả X và O, hoặc 3 ô trống | \(0\) |

Khi có đường đủ ba quân, trạng thái **kết thúc** và được đánh giá bằng \(U\), không dựa vào các trọng số trên. Ý tưởng dùng mức \(10\) thay vì \(2\) cho hai quân cùng đường thể hiện rằng cơ hội thắng chỉ còn một nước thường đáng chú ý hơn một đường mới có một quân; đây là **giả định để học**, chưa qua tối ưu thực nghiệm.

Với trạng thái chưa kết thúc:

\[
H(s)=\sum_{\ell\in L}\operatorname{score}(\ell),
\]

trong đó \(L\) là tập tám đường thắng. Mỗi đường chưa kết thúc có điểm tuyệt đối không quá \(10\), nên:

\[
-80\le H(s)\le80.
\]

Chọn \(U(\text{X thắng})=+1000\), \(U(\text{O thắng})=-1000\), \(U(\text{hòa})=0\) bảo đảm mọi thắng/thua kết thúc được phân biệt rõ ràng với điểm heuristic chưa kết thúc.

### 4.2. Tính tay một trạng thái

Với bàn cờ ở trên, các đường chưa hoàn thành đóng góp:

| Đường | Nội dung | Điểm |
| --- | --- | ---: |
| Hàng trên | X . X | \(+10\) |
| Hàng giữa | . O . | \(-1\) |
| Hàng dưới | . . . | \(0\) |
| Cột trái | X . . | \(+1\) |
| Cột giữa | . O . | \(-1\) |
| Cột phải | X . . | \(+1\) |
| Chéo chính | X O . | \(0\) |
| Chéo phụ | X O . | \(0\) |

Vậy \(H(s)=10-1+0+1-1+1+0+0=\boxed{10}\). Điểm dương nghiêng về X nhưng chưa có người thắng. Ở trạng thái này **O là người đến lượt** và có thể chặn ô giữa hàng trên; một hàm chỉ cộng điểm các đường không tự mô hình hóa được toàn bộ thứ tự các nước phản công. Đó là lý do cần kết hợp hàm lượng giá với tìm kiếm đối kháng thay vì chỉ nhìn \(H(s)\) rồi chọn nước.

### 4.3. Mức giới hạn của ví dụ

Hàm này cố ý đơn giản để dễ giải thích. Nó chưa phân biệt:

- Đường hai quân có thể thắng ngay ở lượt tiếp theo hay đối thủ kịp chặn.
- Một nước tạo **hai mối đe dọa độc lập**, khiến đối thủ không thể chặn hết.
- Ô trung tâm/góc giúp tạo nhiều đường chiến thắng trong những tình huống cụ thể.
- Các trạng thái có điểm \(H\) bằng nhau nhưng số đường đi đến chiến thắng rất khác nhau.

Vì các đường có thể giao nhau, việc cộng từng đường còn có thể **đếm nhiều lần cùng một ưu thế**. Không nên kết luận trọng số cộng tuyến tính luôn đủ để phản ánh chiến thuật; đó là mô hình ban đầu để kiểm chứng và cải thiện.

## 5. Cài đặt Minimax giới hạn độ sâu và Alpha–Beta

Mã Python bên dưới dùng **thư viện chuẩn**, không tải dữ liệu. Bàn cờ được biểu diễn bằng chuỗi 9 ký tự theo thứ tự từ trái sang phải, trên xuống dưới; `X`, `O` là quân, `.` là ô trống. Hàm nhận **trạng thái hợp lệ, có thể đạt được theo luật**; nó không nhằm xác thực mọi chuỗi đầu vào bất kỳ.

Hàm `evaluate` chỉ tính thế cờ **chưa kết thúc**. Đệ quy luôn kiểm tra kết thúc trước khi đạt giới hạn độ sâu, nên không bao giờ lấy điểm \(+10\) thay cho một chiến thắng thật.

```python
from math import inf

LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),  # Ba hàng
    (0, 3, 6), (1, 4, 7), (2, 5, 8),  # Ba cột
    (0, 4, 8), (2, 4, 6),             # Hai đường chéo
)
WEIGHTS = {1: 1, 2: 10}


def outcome(board):
    """'X', 'O', 'draw' nếu kết thúc; None nếu còn đang chơi."""
    for i, j, k in LINES:
        if board[i] != "." and board[i] == board[j] == board[k]:
            return board[i]
    if "." not in board:
        return "draw"
    return None


def evaluate(board):
    """Điểm lượng giá cho trạng thái CHƯA kết thúc, góc nhìn X."""
    assert outcome(board) is None
    score = 0
    for line in LINES:
        symbols = [board[index] for index in line]
        x_count = symbols.count("X")
        o_count = symbols.count("O")
        if x_count > 0 and o_count > 0:
            continue  # Đường đã bị hai bên chặn.
        if x_count > 0:
            score += WEIGHTS[x_count]
        elif o_count > 0:
            score -= WEIGHTS[o_count]
    return score


def play(board, move, player):
    assert board[move] == "."
    return board[:move] + player + board[move + 1:]


def minimax(board, turn, depth_left, alpha=-inf, beta=inf):
    result = outcome(board)
    if result is not None:
        if result == "X":
            return 1000 + depth_left  # Thắng sớm tốt hơn cho X.
        if result == "O":
            return -1000 - depth_left # Thắng sớm tốt hơn cho O.
        return 0                      # Hòa.

    if depth_left == 0:
        return evaluate(board)

    if turn == "X":                   # MAX
        best = -inf
        for move, cell in enumerate(board):
            if cell != ".":
                continue
            child = play(board, move, "X")
            value = minimax(child, "O", depth_left - 1, alpha, beta)
            best = max(best, value)
            alpha = max(alpha, best)
            if alpha >= beta:
                break
        return best

    # O là MIN: giảm lợi thế của X.
    best = inf
    for move, cell in enumerate(board):
        if cell != ".":
            continue
        child = play(board, move, "O")
        value = minimax(child, "X", depth_left - 1, alpha, beta)
        best = min(best, value)
        beta = min(beta, best)
        if alpha >= beta:
            break
    return best


def choose_move(board, turn, depth_limit):
    if outcome(board) is not None:
        raise ValueError("Ván đã kết thúc")
    if depth_limit < 1:
        raise ValueError("depth_limit phải >= 1 để chọn một nước")
    if turn not in ("X", "O"):
        raise ValueError("Lượt phải là X hoặc O")

    best_move = None
    best_score = -inf if turn == "X" else inf
    alpha, beta = -inf, inf
    next_turn = "O" if turn == "X" else "X"

    for move, cell in enumerate(board):
        if cell != ".":
            continue
        child = play(board, move, turn)
        score = minimax(child, next_turn, depth_limit - 1, alpha, beta)
        better = score > best_score if turn == "X" else score < best_score
        if better:
            best_move, best_score = move, score
        if turn == "X":
            alpha = max(alpha, best_score)
        else:
            beta = min(beta, best_score)

    return best_move, best_score


# Tình huống 1: X thắng ngay bằng đường chéo chính.
board_1 = "XO..X.O.."  # XO. / .X. / O..
move_1, score_1 = choose_move(board_1, turn="X", depth_limit=3)
print("X chọn ô:", move_1, "điểm:", score_1)
assert move_1 == 8           # Chỉ số 8 = ô góc dưới bên phải.

# Tình huống 2: O phải chặn hàng trên của X.
board_2 = "XX.O....."  # XX. / O.. / ...
move_2, score_2 = choose_move(board_2, turn="O", depth_limit=2)
print("O chọn ô:", move_2, "điểm:", score_2)
assert move_2 == 2           # Chặn đường thắng ngay X X .

# Chấm điểm một trạng thái chưa kết thúc theo bảng đặc trưng.
board_3 = "X.X.O...."  # X.X / .O. / ...
print("Điểm heuristic:", evaluate(board_3))
assert evaluate(board_3) == 10
```

**Cách đọc mã:**

1. `outcome` xác định người thắng/hòa độc lập với số ply còn lại.
2. `evaluate` cộng điểm đường mở, luôn từ góc nhìn **X**; không đổi dấu theo người đến lượt.
3. `minimax` gọi `outcome` **trước** khi kiểm tra `depth_left == 0`.
4. X lấy giá trị lớn nhất, O lấy giá trị nhỏ nhất; alpha–beta loại bỏ các nhánh không thể thay đổi lựa chọn theo giới hạn đang xét.
5. `choose_move` trả chỉ số ô từ **0 đến 8** cùng điểm tìm kiếm; điểm đó là giá trị Minimax ở độ sâu đang dùng, không phải xác suất thắng.
6. Các `assert` minh họa tình huống thắng ngay, bắt buộc phòng thủ và kiểm tra phép cộng đặc trưng. Những tình huống đó không thay thế phép đánh giá với nhiều đối thủ và nhiều thế cờ.

Đối với bàn cờ lớn, cách giữ cả chuỗi trạng thái và chạy lại tất cả đường thắng ở mỗi lá có thể tốn chi phí. Có thể tối ưu biểu diễn trạng thái, cập nhật đặc trưng theo nước mới đi, sắp xếp nước đi, dùng bảng chuyển vị (*transposition table*) và tìm sâu dần, nhưng các cải tiến đó cần được đo trên đúng dữ liệu và giới hạn tài nguyên.

## 6. Horizon effect: đối thủ chuẩn bị thắng ngay sau điểm cắt

### 6.1. Hiệu ứng chân trời là gì?

*Horizon effect* xảy ra khi một hậu quả quan trọng nằm **ngay sau giới hạn tìm kiếm**. Ví dụ, ở độ sâu \(d=2\), nước X nhìn có lợi thế \(H=+15\) nhưng O có một chuỗi ép buộc dẫn tới thắng ở độ sâu \(d=3\). Nếu chưa thể thấy chuỗi đó và lượng giá không biểu diễn đúng hiểm họa, Minimax giới hạn sẽ xếp hạng sai.

Các biểu hiện thường gặp:

- Mô hình trì hoãn một thiệt hại chắc chắn sang sau giới hạn tìm kiếm rồi tưởng đã tránh được thiệt hại.
- Một nước hy sinh quân trước mắt có vẻ xấu, nhưng mang lại thắng lợi chiến thuật sâu hơn.
- Hàm lượng giá chú trọng nhiều cơ hội tấn công nhưng bỏ qua nước phòng thủ bắt buộc ngay lượt tới.
- Chỉ thêm một ply có thể đổi hẳn nước được chọn, cho thấy quyết định đang nhạy với độ sâu.

Horizon effect không được giải quyết hoàn toàn bằng việc tăng một trọng số tùy ý. Cách xử lý thường phải kết hợp **tìm sâu hơn**, **đặc trưng chiến thuật** và **điểm dừng phù hợp**.

### 6.2. Những biện pháp giảm rủi ro

| Cách làm | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| **Đặc trưng đe dọa tức thời** | Phát hiện nước thắng ngay, nước buộc phải chặn, hai đe dọa đồng thời. | Luật phát hiện chiến thuật phải đúng với trò chơi cụ thể. |
| **Mở rộng có chọn lọc** (*selective extension*) | Khi chạm vị trí nguy hiểm, tìm thêm vài ply theo các nước chiến thuật quan trọng. | Dễ tăng số nút; phải giới hạn rõ ràng để tránh mở rộng vô hạn. |
| **Quiescence search** | Chỉ dừng chấm điểm khi vị trí tương đối “yên”, không còn biến động chiến thuật quan trọng trong phạm vi đang xét. | Cần định nghĩa nước “ồn ào” theo trò chơi; có thể không giải quyết mọi đe dọa. |
| **Iterative deepening** | Tìm với độ sâu 1, 2, 3, … trong ngân sách rồi dùng kết quả lần sâu nhất đã hoàn tất. | Tốn công lặp lại nhưng hỗ trợ quản lý thời gian và sắp xếp nước. |
| **Move ordering + Alpha–Beta** | Xem các nước hứa hẹn trước để cắt nhánh sớm. | Không bảo đảm heuristic chính xác; hiệu quả phụ thuộc thứ tự. |
| **Đánh giá độ nhạy theo độ sâu** | So sánh nước chọn và giá trị tại các độ sâu khác nhau. | Tăng chi phí đánh giá nhưng giúp phát hiện trường hợp quyết định thiếu ổn định. |

Quiescence search trong cờ vua thường tiếp tục theo nước ăn quân hoặc nước chiếu quan trọng; trong cờ ba ô liên tiếp, có thể mở rộng quanh các nước thắng hoặc nước bắt buộc chặn. Không nên sao chép danh sách nước “ồn ào” từ một trò chơi sang trò chơi khác mà chưa kiểm tra luật.

## 7. Cải tiến hàm lượng giá theo quy trình có thể kiểm chứng

### 7.1. Bắt đầu từ baseline đơn giản

Hãy so sánh một số mức độ lượng giá:

1. **Baseline 0:** đặt \(H(s)=0\) cho mọi trạng thái chưa kết thúc; thuật toán chỉ phân biệt kết quả đã thấy trong phạm vi tìm kiếm.
2. **Baseline 1:** đếm đường mở hoặc lợi thế vật chất bằng trọng số đơn giản như ví dụ.
3. **Phiên bản cải tiến:** thêm đe dọa bắt buộc, kiểm soát vị trí hoặc tương tác giữa đặc trưng nếu phân tích sai số cho thấy cần.

Mọi phiên bản phải được so sánh **với cùng độ sâu, cùng ngân sách thời gian, cùng luật và cùng tập vị trí kiểm tra**, rồi mới có thể quy cải thiện cho thiết kế hàm lượng giá.

### 7.2. Thiết kế đặc trưng theo lỗi thực tế

Nếu mô hình thường bỏ lỡ nước chặn, hãy lập danh sách các thế cờ mà đối thủ có thể thắng trong **một nước** và kiểm tra:

- Đặc trưng nào cho biết đó là đe dọa phải xử lý?
- Tại trạng thái đang xét, ai là người đi tiếp?
- Độ sâu có đủ để Minimax tự nhìn thấy nước thắng/thua trước khi phải gọi \(H\) không?
- Có tình huống chỉ chặn một đường vẫn thua vì đối thủ tạo nhiều đe dọa không?

Một ý tưởng cải tiến là xây đặc trưng **số nước thắng ngay của X và của O**, có xét đúng người đang đến lượt. Nhưng nếu trạng thái có hai đe dọa chỉ một trong số đó còn hợp lệ theo luật hoặc bị phản đòn, chỉ đếm số lượng chưa đủ. Tốt hơn là phát triển đặc trưng từ những thất bại cụ thể, rồi kiểm tra lại với các trạng thái khác.

### 7.3. Trọng số cố định hay phụ thuộc giai đoạn?

Một tổng tuyến tính không nhất thiết có trọng số chung tốt từ đầu đến cuối ván. Có thể dùng:

\[
H(s)=\sum_i w_i(\operatorname{phase}(s))\,\phi_i(s),
\]

trong đó \(\operatorname{phase}(s)\) là giai đoạn tính từ thông tin **có sẵn trong trạng thái**. Ví dụ, trong trò chơi quản lý quân/tài nguyên, giai đoạn cuối có thể đề cao khả năng tiến đến kết thúc; giai đoạn đầu đề cao phát triển vị trí hoặc tính cơ động.

Tuy nhiên, tăng số đặc trưng và trọng số kéo theo rủi ro **khớp quá mức** với một vài thế cờ, đối thủ hoặc chiến lược khai cuộc. Luôn so với baseline trước khi mở rộng.

### 7.4. Học trọng số từ dữ liệu

Hàm lượng giá cũng có thể được **học**: tạo \(\phi(s)\), rồi khớp mô hình hồi quy, phân loại hoặc mô hình xếp hạng theo mục tiêu phù hợp. Nguồn nhãn có thể gồm kết quả ván chơi, đánh giá của bộ tìm kiếm sâu hơn hoặc dữ liệu chuyên gia.

Ví dụ dạng tuyến tính:

\[
H_\theta(s)=\theta^\mathsf{T}\phi(s).
\]

Nếu dùng kết quả ván \(y\in\{-1,0,+1\}\) làm nhãn, cần nhớ kết quả thực tế còn phụ thuộc **nước đi sau trạng thái đó** và sức mạnh đối thủ. Nó không tự động là “giá trị Minimax thật” của trạng thái. Một bài toán giám sát khác có thể ước lượng xác suất thắng/hòa/thua, nhưng khi dùng điểm làm input Minimax, vẫn cần chọn phép chuyển đổi điểm sao cho phù hợp mục tiêu và thang điểm terminal.

Để kiểm tra khả năng khái quát hóa, cần tách tập trạng thái hoặc ván chơi cho **huấn luyện, lựa chọn và đánh giá cuối**. Tránh để các trạng thái gần như trùng nhau từ cùng một ván lọt vào cả train và test nếu điều đó không phản ánh nhiệm vụ ứng dụng. Với trò chơi có nhiều khai cuộc/đối thủ, nên đánh giá trên các khai cuộc và kiểu đối thủ chưa dùng để tinh chỉnh.

## 8. Đánh giá chất lượng hàm lượng giá

### 8.1. Kiểm thử tính đúng và tính nhất quán

Một số kiểm thử mang tính quy tắc:

| Kiểm thử | Điều cần quan sát |
| --- | --- |
| **Kết thúc ưu tiên heuristic** | Bất kỳ thắng/thua thật nào cũng được xử lý bằng utility tương ứng; không đánh giá nhầm bằng trọng số thế cờ. |
| **Hoán đổi X/O** | Trong luật đối xứng, hoán đổi toàn bộ quân và lượt khiến điểm đổi dấu khi so đúng các trạng thái tương ứng. |
| **Đối xứng bàn cờ** | Xoay/lật bàn khi luật đối xứng phải giữ điểm tương ứng; nếu không, cần chỉ rõ vì sao đặc trưng phá đối xứng. |
| **Tính hữu hạn** | \(H(s)\) trả số hữu hạn, không tự sinh NaN/∞ khi thiếu tài nguyên hoặc không có nước đi. |
| **Thang điểm** | Điểm heuristic không lấn át giá trị terminal ngoài ý muốn. |
| **Cắt độ sâu** | Độ sâu bằng 0 gọi \(H(s)\) với trạng thái chưa kết thúc; trạng thái kết thúc được phát hiện trước. |
| **Quản lý lượt đi** | MAX/MIN và các giá trị theo góc nhìn cố định không bị đổi dấu sai. |

Kiểm thử đối xứng không có nghĩa mọi trạng thái phải có giá trị ngược dấu nếu chỉ đổi ký hiệu quân mà giữ nguyên điều kiện lượt đi một cách vô lý. Chỉ so sánh các **trạng thái hợp lệ đã biến đổi theo đúng luật**.

### 8.2. Đo chất lượng quyết định trên vị trí độc lập

Chỉ số trung gian như sai số so với điểm lượng giá sâu hơn có ích, nhưng điều quan trọng cuối cùng là **nước đi được chọn có tốt không**. Một quy trình đánh giá:

1. Chuẩn bị tập vị trí có nhiều loại chiến thuật, giai đoạn, mức khó, cả tình huống thường gặp và ít gặp.
2. Chọn một baseline, đặt cùng giới hạn độ sâu, thời gian và điều kiện phần cứng.
3. Nếu có bộ tìm kiếm sâu đáng tin hơn hoặc lời giải đã được xác minh, đo tỷ lệ chọn đúng nước tối ưu (nếu xác định được) và chênh lệch giá trị do chọn sai.
4. Cho các phiên bản đấu với nhiều đối thủ, đổi bên X/O, đổi thứ tự khai cuộc; đo tỷ lệ thắng, hòa, thua và chênh lệch theo phân khúc.
5. Ghi số nút mở rộng, số lần gọi \(H\), thời gian mỗi nước, bộ nhớ đỉnh và tỷ lệ vượt ngân sách.
6. Phân tích các trường hợp thua hoặc đánh giá sai rõ nhất, hình thành giả thuyết cải tiến và kiểm tra trên tập phát triển; giữ tập đánh giá cuối độc lập.

### 8.3. Tránh ngộ nhận từ kết quả

- **Tăng tỷ lệ thắng trước một đối thủ yếu** chưa đủ chứng minh thuật toán tốt trước đối thủ mạnh hoặc phong cách khác.
- **Một điểm số heuristic tương quan cao với kết quả ván** không bảo đảm nước đi đầu tiên được Minimax chọn là tốt nhất; thứ tự MAX/MIN và chiến thuật cục bộ vẫn quan trọng.
- **Điểm số chính xác hơn nhưng tính chậm hơn nhiều** có thể khiến tìm kiếm được ít ply hơn và làm nước đi thực tế kém hơn trong ngân sách cố định.
- **Giảm số nút nhờ alpha–beta** không đồng nghĩa lượng giá đã cải thiện; phải phân biệt hiệu quả cắt tỉa với chất lượng đặc trưng.
- **Thắng ở sâu \(d\)** theo một đối thủ không tối ưu không chứng minh ván có chiến lược thắng bắt buộc; cần bằng chứng tìm kiếm đầy đủ hoặc phân tích thích hợp.

Khi báo cáo thử nghiệm, nên nêu rõ cấu hình và giới hạn tài nguyên; một cải thiện nhỏ trên vài ván có thể do thứ tự nước, may rủi chọn khai cuộc hoặc cách chọn đối thủ. Với trò chơi ngẫu nhiên, phải xử lý nguồn ngẫu nhiên và thước đo kết quả theo giả định cụ thể.

## 9. Khi nào Minimax + hàm lượng giá không còn là mô hình phù hợp?

Những định nghĩa trên phù hợp nhất với **hai người, đối kháng tổng bằng không, hành động xác định, thông tin hoàn hảo và luân phiên lượt**. Trong thực tế có nhiều biến thể:

| Bối cảnh | Điều cần thay đổi |
| --- | --- |
| **Có yếu tố may rủi** (xúc xắc, rút lá bài) | Cần mô hình hóa xác suất ở các nút ngẫu nhiên, chẳng hạn *expectiminimax*. |
| **Không biết đầy đủ trạng thái đối thủ** | Cần xử lý tập thông tin/belief state, chiến lược theo quan sát và thông tin ẩn. |
| **Nhiều hơn hai người chơi** | Cần xét lợi ích nhiều bên, chẳng hạn vector utility trong các biến thể thích hợp, thay vì MAX/MIN một chiều. |
| **Không phải tổng bằng không** | Hàm lợi ích của mỗi bên có thể không đối nhau; không được tự coi lợi ích bên này là âm của bên kia. |
| **Hành động xảy ra đồng thời** | Phải xét chiến lược đồng thời và cân bằng hoặc mô hình trò chơi phù hợp. |

Những bối cảnh này không làm hàm lượng giá trở nên vô ích; chúng thay đổi ý nghĩa của giá trị, cách dự đoán đáp ứng đối thủ và thuật toán dùng điểm đánh giá.

## 10. Bài tập tự luyện

**Bài 1 — Lan truyền điểm Minimax.** X là MAX, có hai nước A và B, sau đó O là MIN. Tại độ sâu cắt, A dẫn đến hai lá \(+7,-2\); B dẫn đến \(+3,+5\). Tính điểm Minimax của A, B và nước X nên chọn.

**Bài 2 — Tính điểm lượng giá.** Cho bàn cờ 3×3:

```text
X | . | X
. | O | .
. | . | .
```

Với bảng trọng số đường mở ở phần 4, hãy tính điểm của cả tám đường, cộng lại và cho biết đây có phải trạng thái kết thúc không.

**Bài 3 — Giới hạn độ sâu.** Cùng một thế cờ, tìm kiếm sâu 2 ply chọn A, nhưng sâu 4 ply chọn B. Nêu ít nhất hai nguyên nhân có thể xảy ra và cách kiểm tra liệu A có bị horizon effect không.

**Bài 4 — Góc nhìn người chơi.** Một chương trình định nghĩa \(H(s)=+10\) khi O có hai quân trên một đường mở, nhưng vẫn cho X là MAX và O là MIN. Tại sao dấu của đặc trưng này sai? Có những cách nào để nhất quán giữa hàm điểm và thuật toán?

**Bài 5 — Kiểm tra chiến thắng.** Vì sao phải đánh giá trạng thái kết thúc trước khi gọi hàm heuristic ở độ sâu 0? Nêu một tình huống mà làm ngược lại có thể khiến chương trình bỏ qua nước thắng ngay.

**Bài 6 — Thiết kế thực nghiệm.** Bạn thêm đặc trưng nhận diện nước thắng ngay. Chương trình chơi tốt hơn với đối thủ ngẫu nhiên nhưng chạy chậm hơn. Hãy đề xuất một phép đánh giá đủ để quyết định có giữ đặc trưng mới hay không.

### Đáp án và gợi ý đối chiếu

1. A có giá trị \(\min(7,-2)=-2\); B có giá trị \(\min(3,5)=3\). X chọn B vì \(\max(-2,3)=3\).
2. Hàng trên \(+10\); hàng giữa \(-1\); hàng dưới \(0\); cột trái \(+1\); cột giữa \(-1\); cột phải \(+1\); hai đường chéo đều \(0\). Tổng **+10**. Chưa có ba quân liên tiếp, nên trạng thái **chưa kết thúc**.
3. Có thể A dẫn tới đe dọa ở ply 3–4 mà độ sâu 2 không thấy; hoặc \(H(s)\) đánh giá quá cao một đặc trưng khi chưa xét đủ phản ứng đối thủ. Nên tìm sâu hơn ở các biến thể, xem chuỗi nước phản công và các lá cắt để xác định nguyên nhân.
4. Nếu điểm dương là lợi thế của X, hai O trên đường mở là lợi thế của O nên phải có điểm **âm**. Có thể giữ góc nhìn X cố định và sửa dấu, hoặc thiết kế Negamax đúng quy tắc đổi dấu theo lượt; không trộn hai quy ước.
5. Độ sâu 0 có thể trùng trạng thái X vừa thắng. Nếu chỉ tính đường mở, đường đã có ba X có thể không được nhận \(+1000\), khiến chương trình so sánh sai với thế chưa thắng có nhiều đường mở; kiểm tra terminal trước để giữ ưu tiên.
6. So sánh hai phiên bản với cùng ngân sách thời gian mỗi nước, nhiều đối thủ có sức mạnh khác nhau, đổi bên, khai cuộc đa dạng và tập ván chưa dùng để chỉnh trọng số. Đo thắng–hòa–thua, lỗi bỏ sót nước thắng/chặn, độ sâu tìm được, thời gian và số nút; giữ đặc trưng khi lợi ích bền vững và đáng chi phí.

## Ghi nhớ

- **Giới hạn tìm kiếm tạo ra nhu cầu lượng giá:** \(H(s)\) xếp hạng trạng thái chưa kết thúc, còn \(U(s)\) xác định giá trị của trạng thái đã kết thúc.
- **Hàm điểm phải nhất quán với góc nhìn MAX/MIN**, chiều tốt/xấu và quy tắc thắng–thua; điểm heuristic không đồng nghĩa xác suất thắng.
- **Chọn đặc trưng theo luật và chiến thuật của trò chơi**: lợi thế vật chất, đường thắng, đe dọa, vị trí, an toàn và giai đoạn. Trọng số cần được giải thích và kiểm chứng.
- **Minimax/Alpha–Beta và hàm lượng giá giải quyết hai phần khác nhau**: tìm kiếm xét phản ứng đối thủ; lượng giá cung cấp ước lượng ở các lá cắt. Cắt tỉa không tự sửa sai số của \(H\).
- **Horizon effect, độ sâu và ngân sách tính toán** quyết định chất lượng thực tế. Hãy đánh giá trên các vị trí, đối thủ, khai cuộc và giới hạn tài nguyên đại diện; phân tích sai số trước khi tăng độ phức tạp của hàm lượng giá.
