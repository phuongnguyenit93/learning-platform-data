# Xử lý trạng thái lặp và lưu kết quả bằng transposition table

## Vì sao trạng thái lặp quan trọng trong tìm kiếm đối kháng?

Trong module **AI_MACHINE_LEARNING**, việc chuyển một bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy đòi hỏi xác định trạng thái, hành động, mục tiêu, hàm giá trị và cách đánh giá kết quả. Ở **tìm kiếm đối kháng** (*adversarial search*), một tác nhân lựa chọn nước đi trong khi đối thủ cũng lựa chọn các nước đi nhằm tối ưu mục tiêu của mình. Các thuật toán như **minimax** và **alpha-beta pruning** tìm phương án bằng cách duyệt các diễn biến có thể xảy ra.

Vấn đề là nhiều **chuỗi nước đi khác nhau có thể dẫn tới cùng một trạng thái**. Nếu thuật toán coi mỗi nhánh là một bài toán hoàn toàn mới, nó sẽ giải lại cùng một trạng thái nhiều lần. **Transposition table (TT)** là bộ nhớ tra cứu kết quả của những trạng thái đã phân tích, giúp tránh lặp phép tìm kiếm và đôi khi tạo thêm cơ hội cắt tỉa.

Ví dụ trong trò chơi cờ có nhiều quân, việc di chuyển quân A rồi quân B đôi khi đưa tới cùng bố cục và cùng lượt chơi như di chuyển quân B rồi quân A. Hai lịch sử nước đi khác nhau nhưng phần tương lai cần phân tích có thể giống nhau. Kết quả của lần tính trước có thể được tái sử dụng **nếu các thông tin quyết định diễn biến và giá trị tương lai thật sự tương đương**.

**Mục tiêu học tập**

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **transposition** (nhiều đường dẫn tới một trạng thái) với **repetition** (trạng thái lặp lại trên cùng một đường diễn biến).
2. Giải thích tại sao cây tìm kiếm đối kháng thường chứa các phép tính trùng lặp và cách TT biến việc xử lý thành tra cứu các trạng thái duy nhất.
3. Thiết kế **khóa trạng thái**, độ sâu, giá trị lưu và loại cận để tái sử dụng an toàn trong minimax/alpha-beta.
4. Hiểu ý nghĩa **EXACT**, **LOWERBOUND**, **UPPERBOUND** và các điều kiện sử dụng trong cửa sổ alpha-beta.
5. Cài đặt một TT đơn giản bằng Python, đánh giá số nút được xử lý và nhận diện các lỗi về băm, độ sâu, luật hòa, giới hạn bộ nhớ.

## 1. Từ cây trò chơi đến đồ thị trạng thái

### 1.1. Cây tìm kiếm và các nút trùng nhau

Trong mô hình hai người chơi, tuần tự, đối kháng tổng bằng không và có thông tin đầy đủ:

- **Trạng thái** (*state*) chứa thông tin cần để xác định nước đi hợp lệ và kết quả của ván.
- **Người đến lượt** xác định ai được chọn hành động tiếp theo.
- **Hành động** (*action/move*) chuyển từ trạng thái này sang trạng thái khác.
- **Giá trị tiện ích** (*utility*) của một trạng thái kết thúc biểu diễn kết quả cho một phía.
- **Hàm đánh giá** (*evaluation*) xấp xỉ giá trị của trạng thái chưa kết thúc khi giới hạn tìm kiếm.

Một **cây tìm kiếm** lưu mỗi lịch sử nước đi thành một nhánh riêng. Tuy nhiên, không gian trạng thái thực tế thường có cấu trúc giống **đồ thị**, vì các nhánh có thể hội tụ.

```mermaid
flowchart TD
    S["S (MAX)"] --> A["A (MIN)"]
    S --> B["B (MIN)"]
    A --> C1["C (MAX)"]
    A --> D["D (MAX)"]
    B --> C2["C (MAX)"]
    B --> E["E (MAX)"]
    C1 --> X["X: 6"]
    C1 --> Y["Y: 8"]
    C2 --> X2["X: 6"]
    C2 --> Y2["Y: 8"]
    D --> Z["Z: 4"]
    E --> W["W: 7"]
    classDef repeated fill:#f7e2b6,color:#252525,stroke:#bc842a
    class C1,C2 repeated
```

Hai nút ghi **C (MAX)** là cùng một trạng thái, cùng người đến lượt, cùng độ sâu cần xét. Nếu không có bộ nhớ, minimax phân tích con của C một lần dưới A và thêm một lần dưới B. Nếu có TT, khi đến C lần thứ hai, thuật toán có thể sử dụng kết quả đã lưu.

Khi **gộp** hai lần xuất hiện của C thành một đỉnh, cấu trúc là một đồ thị có hướng không chu trình (*DAG*) trong ví dụ này. Trong trò chơi thực tế, đồ thị còn có thể có **chu trình** khi một bên đi qua lại; loại chu trình này cần xét riêng với quy tắc hòa và trạng thái trên đường đi hiện tại.

### 1.2. Transposition khác repetition như thế nào?

| Khái niệm | Bản chất | Ví dụ | Cần xử lý |
|---|---|---|---|
| **Transposition** | Hai **lịch sử khác nhau** dẫn tới cùng cấu hình có tương lai tương đương | Đi quân A rồi B, hoặc B rồi A, cùng tới thế cờ C với cùng lượt chơi | Tái sử dụng phân tích C qua TT |
| **Repetition / cycle** | Một trạng thái xuất hiện lại trong **cùng một nhánh** | Đi A → B → A → B trong trò chơi cho phép | Phát hiện vòng lặp/luật hòa, tránh đệ quy vô hạn |
| **Vị trí nhìn giống nhau** | Bố cục tương tự nhưng quy tắc tương lai **khác** | Bàn cờ giống nhau nhưng khác lượt, quyền nhập thành hoặc điều kiện hòa | **Không** coi là cùng khóa nếu những khác biệt ảnh hưởng kết quả |

TT xử lý việc tính trùng giữa các nhánh; bộ phát hiện lặp trên **đường đi đang xét** (*path/history detection*) xử lý chu trình hoặc điều kiện hòa. Hai cơ chế có thể phối hợp, nhưng không thay thế nhau.

> Quy tắc an toàn: chỉ tái sử dụng kết quả khi hai lời gọi tìm kiếm thực sự giải **cùng một bài toán con** dưới cùng quy tắc và cách đánh giá.

## 2. Minimax và alpha-beta cần lưu điều gì?

### 2.1. Giá trị minimax của một trạng thái

Với giá trị đo từ góc nhìn người chơi MAX, trò chơi hữu hạn, hai người thay phiên và không có yếu tố ngẫu nhiên:

\[
V(s)=
\begin{cases}
U(s), & \text{nếu }s\text{ kết thúc},\\
\max_{s'\in Succ(s)}V(s'), & \text{nếu đến lượt MAX},\\
\min_{s'\in Succ(s)}V(s'), & \text{nếu đến lượt MIN}.
\end{cases}
\]

Khi không thể tìm tới trạng thái kết thúc vì ngân sách thời gian, ta thường dừng ở một **độ sâu còn lại** \(d\) và dùng hàm đánh giá \(E(s)\):

\[
V_0(s)=E(s),\quad
V_d(s)=
\begin{cases}
U(s),&s\text{ kết thúc},\\
\max_{s'}V_{d-1}(s'),&\text{MAX và }d>0,\\
\min_{s'}V_{d-1}(s'),&\text{MIN và }d>0.
\end{cases}
\]

Điểm cần nhớ: **giá trị của trạng thái ở độ sâu 2 có thể khác giá trị ở độ sâu 4** vì biên đánh giá và các nước phản đòn khác nhau. Do đó, muốn cache chính xác một kết quả của **minimax giới hạn độ sâu**, phải xác định rõ độ sâu \(d\) và phiên bản hàm đánh giá/luật dừng đi kèm.

### 2.2. Alpha-beta: kết quả chính xác và các cận

Alpha-beta không thay đổi mục tiêu minimax nhưng bỏ qua các nhánh không thể ảnh hưởng lựa chọn theo cửa sổ \((\alpha,\beta)\):

- \(\alpha\) là cận dưới tốt nhất đã biết cho giá trị MAX có thể bảo đảm trong ngữ cảnh gọi.
- \(\beta\) là cận trên tốt nhất đã biết trong ngữ cảnh gọi.
- Khi \(\alpha\ge\beta\), các nhánh còn lại có thể bị **cắt tỉa**.

Một lần gọi tìm kiếm với **cửa sổ hẹp** có thể không biết đúng giá trị minimax. Nó chỉ biết giá trị **ít nhất** hoặc **nhiều nhất** là bao nhiêu. Vì vậy, TT cho alpha-beta không được tự động đánh dấu mọi con số trả về là kết quả **chính xác**.

Ví dụ ở một nút MAX, các con có giá trị thật lần lượt **11, 15, 8**. Nếu cửa sổ có \(\beta=9\), gặp con đầu tiên giá 11 đã đủ để cắt tỉa. Kết quả 11 chứng minh **giá trị nút ít nhất bằng 11**, nhưng **không chứng minh giá trị chính xác bằng 11**: giá trị thực là 15.

Tương tự, nút MIN cắt tỉa khi biết một phương án giá 4 với \(\alpha=5\) chỉ chứng minh giá trị **không vượt 4**.

## 3. Thiết kế cấu trúc của transposition table

### 3.1. Một mục TT cần có những trường nào?

| Trường | Công dụng | Ví dụ |
|---|---|---|
| **Key / state signature** | Xác định trạng thái có tương lai tương đương | Bàn cờ, bên đến lượt, các quyền chơi và ngữ cảnh luật cần thiết |
| **Depth** | Cho biết kết quả được phân tích với bao nhiêu bước còn lại | \(d=5\) |
| **Value** | Điểm tìm kiếm đã tính | \(+3.5\), hoặc điểm thắng/thua |
| **Flag** | Diễn giải điểm là chính xác hay cận | `EXACT`, `LOWERBOUND`, `UPPERBOUND` |
| **Best move** (tùy chọn) | Gợi ý nước đi tốt từ lần tìm trước | `move=A→B` |
| **Generation / age** (tùy chọn) | Phục vụ thay thế mục cũ trong bảng có kích thước cố định | Lượt tìm kiếm 17 |

Trong bản minh họa dễ kiểm chứng, ta dùng khóa \((\text{state},\text{player},d)\) để lưu **đúng giá trị minimax giới hạn độ sâu**. Một số engine dùng khóa trạng thái và lưu `depth` bên trong mục TT; khi truy vấn, thường yêu cầu độ sâu phân tích đã lưu **đủ lớn** theo chính sách tìm kiếm. Việc sử dụng điểm từ độ sâu **lớn hơn** không đồng nghĩa nó là giá trị toán học của một bài toán **độ sâu chính xác nhỏ hơn**; cách chọn chính sách phải nhất quán với mục tiêu và cách dừng tìm kiếm.

### 3.2. Khóa trạng thái phải đủ thông tin

Không nên chỉ băm hình ảnh bàn cờ hoặc danh sách quân rồi cho rằng đó là toàn bộ trạng thái. Tùy luật chơi, khóa có thể cần chứa:

1. **Bố cục đầy đủ:** vị trí quân, tài nguyên, điểm số hoặc trạng thái bản đồ.
2. **Bên đến lượt:** cùng bố cục nhưng khác người được đi thường có giá trị khác nhau.
3. **Quyền và pha luật chơi:** quyền nhập thành, bắt tốt qua đường, lượt đặt quân, thẻ/hành động còn sử dụng, số bước còn lại, v.v.
4. **Thông tin lịch sử có ảnh hưởng kết quả:** bộ đếm hòa theo số nước, quyền thực hiện hành động phụ thuộc lịch sử, hoặc các trạng thái đã lặp trong đường đi khi luật hòa dựa trên số lần lặp.
5. **Quy tắc và cách đánh giá:** phiên bản luật, góc nhìn điểm số và dữ liệu mô hình đánh giá nếu thay đổi giữa các lần tìm.

Một khóa có thể được xem là hàm:

\[
K(s,d,\text{context}) =
\left(\text{position},\text{side to move},\text{rule-relevant state},
d,\text{evaluation context}\right).
\]

**Ngữ cảnh lịch sử đặc biệt quan trọng.** Trong trò chơi có luật hòa do lặp vị trí hoặc do bộ đếm nước đi, hai bàn cờ trông giống nhau có thể cho **giá trị khác nhau** vì một bên đã gần tới điều kiện hòa. Chỉ băm bàn cờ và lượt đi, rồi cache giá trị cho mọi lịch sử, có thể trả kết quả sai. Có hai cách tiếp cận:

- Mở rộng khóa để chứa **đủ trạng thái lịch sử ảnh hưởng luật**; hoặc
- Xử lý các kết quả phụ thuộc đường đi bằng cơ chế kiểm tra lặp riêng và **không lưu/tái sử dụng như điểm chính xác toàn cục** nếu không chứng minh chúng độc lập với đường đi.

Trong trò chơi thông tin không đầy đủ hoặc có yếu tố ngẫu nhiên, các trạng thái thông tin, phân phối xác suất và quy tắc chuyển phải được mô hình hóa tương ứng; TT cho minimax tất định không thể áp dụng nguyên xi.

### 3.3. Băm nhanh với Zobrist hashing

Với bàn cờ lớn, so sánh toàn bộ trạng thái ở mỗi lần tra cứu có thể tốn kém. **Zobrist hashing** tạo một dấu vân tay từ các số nguyên giả ngẫu nhiên gán cho đặc trưng trạng thái.

Ví dụ, với quân cờ \(p\) tại ô \(q\), một bảng số \(Z[p,q]\) được tạo từ trước. Hash trạng thái là phép XOR của các đặc trưng đang có, kèm các giá trị riêng cho **bên đến lượt** và các quyền luật:

\[
H(s)=\bigoplus_{\text{đặc trưng }(p,q)\text{ hiện diện}} Z[p,q]
\ \oplus\ Z_{\text{side}}\ \oplus\ Z_{\text{rights}}\ \oplus\ \cdots
\]

Khi thay đổi một quân hoặc một quyền chơi, có thể cập nhật hash bằng một số phép XOR mà không tính lại từ đầu. Điều này hữu ích cho tìm kiếm rất sâu.

**Hash không phải bằng chứng hai trạng thái bằng nhau.** Với 64 bit hoặc 128 bit, xác suất đụng độ có thể nhỏ nhưng không bằng 0. Tùy yêu cầu tính đúng đắn, cần lưu chữ ký kiểm tra, so sánh trạng thái đầy đủ khi cần hoặc có chính sách chấp nhận rủi ro va chạm được nêu rõ. Các thành phần luật bị bỏ sót khỏi hash tạo **lỗi hệ thống**, không phải va chạm ngẫu nhiên.

Trong Python, để học nguyên lý, dùng tuple bất biến của **toàn trạng thái** làm khóa dictionary thường đơn giản và an toàn hơn tự thiết kế Zobrist. Không nên giả định giá trị `hash()` mặc định luôn ổn định giữa các tiến trình để ghi TT xuống đĩa.

## 4. Ba loại kết quả trong TT: EXACT, LOWERBOUND, UPPERBOUND

Một mục TT lưu kết quả theo **cửa sổ alpha-beta đã dùng** ở lần phân tích. Ký hiệu giá trị minimax thật của bài toán con đang xét là \(V(s,d)\).

| Cờ lưu | Ý nghĩa đúng | Khi có thể lưu |
|---|---|---|
| **EXACT** | `value = V(s,d)` | Tìm được giá trị trong cửa sổ mà không bị thất bại về một phía |
| **LOWERBOUND** | `value ≤ V(s,d)` | **Fail-high**: giá trị đủ cao để cắt phía beta |
| **UPPERBOUND** | `value ≥ V(s,d)` | **Fail-low**: giá trị chưa vượt qua alpha |

Với cửa sổ ban đầu của **lần tìm thực sự diễn ra**, gọi là \((\alpha_0,\beta_0)\), cách phân loại thường dùng trong alpha-beta kiểu *fail-soft* là:

```text
if value <= alpha_0:  flag = UPPERBOUND
elif value >= beta_0: flag = LOWERBOUND
else:                 flag = EXACT
```

Kết quả chính xác **khác** kết quả chỉ đủ để cắt nhánh. Trong ví dụ nút MAX có giá trị tối ưu 15 nhưng cắt ở con đầu tiên 11 với beta 9, mục lưu hợp lệ là **LOWERBOUND 11**. Đánh dấu **EXACT 11** sẽ làm lần tìm sau trả kết quả thấp sai.

### 4.1. Tra cứu TT trong cửa sổ alpha-beta

Giả sử mục tương ứng với đúng trạng thái, độ sâu và ngữ cảnh tìm kiếm:

- Nếu là `EXACT`: có thể trả ngay `value`, vì đã biết giá trị đúng của bài toán con.
- Nếu là `LOWERBOUND`: cập nhật \(\alpha\gets\max(\alpha,\text{value})\). Cận dưới mạnh hơn có thể làm cửa sổ thu hẹp.
- Nếu là `UPPERBOUND`: cập nhật \(\beta\gets\min(\beta,\text{value})\). Cận trên mạnh hơn có thể làm cửa sổ thu hẹp.
- Nếu sau cập nhật \(\alpha\ge\beta\): có thể **cắt ngay** và trả về một giá trị mang tính cận theo giao thức *fail-soft*; không được diễn giải nó là `EXACT` nếu mục nguồn chỉ là cận.
- Nếu vẫn còn khoảng tìm kiếm hợp lệ, tiếp tục mở rộng nút với **cửa sổ đã thu hẹp**.

**Lưu ý về cách đặt cờ:** nếu tra cứu cận TT đã làm thay đổi \(\alpha\) hoặc \(\beta\), khi tìm tiếp cần phân loại giá trị mới so với **cửa sổ thực tế được dùng để duyệt các con**. Một số engine có quy ước *fail-hard/fail-soft* và cách cập nhật khác nhau; phải chứng minh các giá trị lưu vẫn là cận hợp lệ. Mã ở mục 6 minh họa cách làm nhất quán trong một biến thể đơn giản.

### 4.2. Tại sao không thể chỉ lưu một điểm và “đã thăm”?

| Cách lưu sai | Tình huống sai | Hậu quả |
|---|---|---|
| `visited[state] = True` ngay khi gặp | Lần đầu trạng thái mới được xem ở độ sâu nhỏ hoặc cửa sổ hẹp | Lần sau bỏ qua bài toán con chưa được giải đúng |
| Lưu điểm sau beta-cutoff là `EXACT` | MAX mới biết \(V\ge11\), nhưng thực tế \(V=15\) | Trả sai giá trị khi cửa sổ khác |
| Không phân biệt người đến lượt | Cùng bố cục nhưng lượt MAX/MIN khác nhau | Trộn hai bài toán có giá trị khác |
| Dùng giá trị từ độ sâu 2 cho yêu cầu độ sâu 6 | Điểm từ đánh giá sớm không thấy phản đòn ở bước 4–6 | Trả kết quả không đủ độ sâu |
| Bỏ thông tin lịch sử có ảnh hưởng luật | Luật hòa phụ thuộc số lần lặp vị trí | Dùng nhầm kết quả giữa hai lịch sử |

TT giống **memoization có kiểm soát điều kiện**, không phải tập “đã gặp” đơn giản.

## 5. Minh họa tính tay trên đồ thị có trạng thái hội tụ

Xét sơ đồ ở mục 1 với giá trị ở các lá từ góc nhìn MAX:

```text
                         S [MAX]
                    /              \
               A [MIN]            B [MIN]
              /       \          /       \
         C [MAX]    D [MAX]  C [MAX]    E [MAX]
         /    \         |      /    \       |
        X      Y        Z     X      Y      W
        6      8        4     6      8      7
```

Ở mức sâu 3 (tính từ S), tất cả các lá trên đều là trạng thái kết thúc:

\[
\begin{aligned}
V(C)&=\max(6,8)=8, & V(D)&=4, &V(E)&=7,\\
V(A)&=\min(8,4)=4, & V(B)&=\min(8,7)=7,\\
V(S)&=\max(4,7)=\boxed{7}.
\end{aligned}
\]

Giả sử thứ tự duyệt tại A là **C trước, D sau**; tại B là **C trước, E sau**:

1. Vào A, tìm kiếm C với cửa sổ chưa bị giới hạn. Tính `max(6,8)=8` và lưu **TT[C, MAX, depth=1] = EXACT 8**.
2. Sau đó tính D = 4, suy ra A = `min(8,4)=4`. Trở lại S, giá trị tốt nhất đã có là 4.
3. Vào B, gặp lại **C cùng lượt MAX và cùng độ sâu 1**; tra TT trả ngay **8** mà không phải xét lại X và Y.
4. Tính E = 7, suy ra B = 7; S chọn nhánh B với giá trị 7.

Kết quả của phiên bản **có TT** và **không TT** đều là 7; TT chỉ giúp tránh giải lại C. Với ví dụ nhỏ, tiết kiệm được đúng hai lượt đánh giá lá X và Y trong cách duyệt này. Trên cây trò chơi lớn có nhiều transposition, lượng tính toán tiết kiệm có thể lớn hơn nhiều.

**Thử đổi thứ tự:** nếu A xét D trước thì sau D = 4, tại C thuật toán có thể bị cắt với cửa sổ beta = 4 khi mới thấy X = 6. Mục C lúc này chỉ biết **C ≥ 6**, chưa biết C = 8. Nếu lưu một TT entry cho C, cờ phù hợp là **LOWERBOUND**, không phải EXACT. Cửa sổ ở lần gọi B có thể khác nên không được trả 6 như giá trị cuối cùng của C.

### 5.1. TT có “đổi” giá trị minimax không?

Với các khóa, độ sâu, hàm giá trị, cách đặt cờ và xử lý lặp **đúng**, TT chỉ **tái sử dụng thông tin đã được chứng minh**. Giá trị minimax và lựa chọn tối ưu theo cùng quy tắc phá hòa phải tương đương với việc tìm kiếm không dùng TT.

Nếu sử dụng TT làm **gợi ý sắp thứ tự nước đi**, thứ tự nhánh thay đổi có thể thay đổi số lần cắt tỉa của alpha-beta rất đáng kể, nhưng không được tự làm thay đổi **giá trị tối ưu**. Khi nhiều nước đi đồng hạng, thứ tự duyệt có thể làm khác nước đi được chọn dù cùng giá trị.

## 6. Cài đặt Python: alpha-beta với TT và ba loại cận

Đoạn mã sau dùng đồ thị nhỏ ở mục 5 để minh họa **tìm kiếm độ sâu chính xác**, không có luật hòa do chu trình và toàn bộ lá có tiện ích xác định. Trong bản này, khóa TT gồm **tên nút, người đến lượt và độ sâu còn lại**, vì vậy hai lời gọi chỉ tái sử dụng khi thật sự cùng bài toán con. Mỗi TT entry lưu `(value, flag)`.

Mã cho phép so sánh với phiên bản **không dùng TT**, dùng cùng thuật toán alpha-beta và thứ tự nhánh. Hàm `evaluate` ở biên độ sâu trả 0 với nút không kết thúc, chỉ để định nghĩa đầy đủ API; ở ví dụ này tìm sâu 3 nên mọi nhánh đều tới lá đã biết.

```python
from math import inf

EXACT = "EXACT"
LOWERBOUND = "LOWERBOUND"
UPPERBOUND = "UPPERBOUND"

children = {
    "S": ("A", "B"),
    "A": ("C", "D"),
    "B": ("C", "E"),  # C cũng xuất hiện dưới A: transposition
    "C": ("X", "Y"),
    "D": ("Z",),
    "E": ("W",),
    "X": (),
    "Y": (),
    "Z": (),
    "W": (),
}
terminal_utility = {"X": 6, "Y": 8, "Z": 4, "W": 7}


def evaluate(node):
    """Ước lượng tại biên tìm kiếm, nhìn từ góc độ MAX."""
    return 0  # Không được dùng ở ví dụ tìm sâu 3


def alphabeta(node, depth, alpha, beta, maximizing, tt, stats):
    stats["calls"] += 1

    # Điểm kết thúc có ý nghĩa độc lập với độ sâu tìm kiếm.
    if node in terminal_utility:
        return terminal_utility[node]
    if depth == 0:
        return evaluate(node)

    # Chiều sâu là một phần khóa: bảo toàn ngữ nghĩa V_depth(node).
    key = (node, maximizing, depth)
    if tt is not None:
        entry = tt.get(key)
        if entry is not None:
            stats["hits"] += 1
            value, flag = entry
            if flag == EXACT:
                return value
            if flag == LOWERBOUND:
                alpha = max(alpha, value)
            elif flag == UPPERBOUND:
                beta = min(beta, value)
            else:
                raise ValueError(f"Unknown TT flag: {flag}")
            if alpha >= beta:
                stats["tt_cutoffs"] += 1
                return value  # Giá trị vẫn mang tính cận nếu flag là cận.

    # Ghi nhận cửa sổ THỰC SỰ dùng để tìm các con.
    search_alpha, search_beta = alpha, beta
    best = -inf if maximizing else inf

    for child in children[node]:
        score = alphabeta(
            child, depth - 1, alpha, beta, not maximizing, tt, stats
        )
        if maximizing:
            best = max(best, score)
            alpha = max(alpha, best)
        else:
            best = min(best, score)
            beta = min(beta, best)

        if alpha >= beta:
            break

    if tt is not None:
        if best <= search_alpha:
            flag = UPPERBOUND
        elif best >= search_beta:
            flag = LOWERBOUND
        else:
            flag = EXACT
        tt[key] = (best, flag)

    return best


def solve(use_tt):
    tt = {} if use_tt else None
    stats = {"calls": 0, "hits": 0, "tt_cutoffs": 0}
    score = alphabeta(
        "S", depth=3, alpha=-inf, beta=inf,
        maximizing=True, tt=tt, stats=stats
    )
    return score, stats, tt


plain_score, plain_stats, _ = solve(use_tt=False)
cached_score, cached_stats, table = solve(use_tt=True)

assert plain_score == cached_score == 7
assert cached_stats["hits"] > 0
assert table[("C", True, 1)] == (8, EXACT)

print("Không TT:", plain_score, plain_stats)
print("Có TT:", cached_score, cached_stats)
print("Mục C:", table[("C", True, 1)])
```

Với thứ tự nhánh ở đây, điểm ở gốc đều bằng **7**; TT cho C có giá trị **EXACT 8**, lần gặp lại C được tính là một lần tra cứu trúng. Các thống kê `calls` tính **lời gọi** đệ quy, bao gồm cả lời gọi được trả ngay qua TT, vì vậy cần hiểu rõ cách đo nếu muốn so sánh với số nút mở rộng thực tế.

### 6.1. Vì sao mã vừa có cận vừa có giá trị chính xác?

- Nếu lần tra cứu trúng `EXACT`, mã trả điểm đã biết.
- Nếu trúng `LOWERBOUND` hoặc `UPPERBOUND`, mã **thu hẹp** khoảng alpha-beta rồi chỉ cắt khi đã đủ điều kiện.
- Nếu phải tìm tiếp, mã nhớ `search_alpha` và `search_beta` **sau khi** thu hẹp cửa sổ để đặt cờ cho kết quả mới theo chính cửa sổ đã sử dụng.
- Với nút MAX, một lần cắt vì kết quả đủ cao là **fail-high** (cho cận dưới); với nút MIN, một lần cắt vì kết quả đủ thấp là **fail-low** (cho cận trên).
- Nếu tìm xong với điểm nằm **trong** cửa sổ, có thể lưu `EXACT`.

Đoạn mã dùng **cây/đồ thị hữu hạn không có chu trình**, mỗi nút MAX/MIN có ít nhất một nước đi nếu chưa kết thúc và điểm luôn theo góc nhìn **MAX cố định**. Nó chưa xử lý cờ hòa phụ thuộc lịch sử, luật chơi phức tạp, giới hạn thời gian, điểm thắng/thua phụ thuộc số nước tới đích hoặc thay đổi hàm đánh giá giữa các lần gọi; các vấn đề này phải được bổ sung trước khi dùng cho engine trò chơi thực tế.

### 6.2. Khi tìm kiếm theo `negamax` thì sao?

Trong trò chơi hai người tổng bằng không, **negamax** thường dùng điểm số từ góc nhìn **người đến lượt** và quan hệ:

\[
N(s,d,\alpha,\beta)
=\max_{s'\in Succ(s)}\bigl[-N(s',d-1,-\beta,-\alpha)\bigr].
\]

Khi chuyển từ MAX/MIN cố định sang negamax:

- Xác định nhất quán **góc nhìn của điểm** ở mọi mức.
- Nếu khóa đã bao gồm đầy đủ người đến lượt, có thể lưu điểm theo góc nhìn người đến lượt đó.
- Không lấy một điểm từ góc nhìn MAX cố định rồi đổi dấu tùy ý khi đọc TT mà không chứng minh biểu diễn nhất quán.
- Cách diễn giải cận và cửa sổ vẫn phải gắn với quy ước dấu của hàm đang dùng.

## 7. Chu trình và trạng thái lặp: trường hợp dễ làm sai TT

### 7.1. Không phải mọi lần gặp lại đều là transposition tái sử dụng được

Xét trò chơi có các trạng thái A → B → A, hai bên lần lượt di chuyển. Nếu không kiểm tra lặp và không có điều kiện kết thúc, tìm kiếm đệ quy không giới hạn có thể quay mãi. Một TT thông thường không tự ngăn được điều này nếu chỉ ghi kết quả **sau khi hoàn tất** việc phân tích nút, vì lần gọi A thứ hai xuất hiện khi lần phân tích A đầu vẫn đang chờ.

Để xử lý, có thể dùng:

1. **Giới hạn độ sâu** và xử lý trường hợp kết thúc/đánh giá ở biên đúng quy tắc.
2. Tập hoặc bộ đếm những trạng thái trên **đường tìm kiếm hiện tại**, khi luật chơi định nghĩa chu trình hoặc lặp là hòa.
3. Một mô hình đồ thị trò chơi với thuật toán giải chu trình rõ ràng nếu mục tiêu là phân loại thắng/thua/hòa trên đồ thị vô hạn hoặc hữu hạn có chu trình.

Đánh dấu một trạng thái “đã từng gặp ở bất kỳ nhánh nào” rồi xem ngay là hòa là **sai**: transposition từ hai nhánh khác nhau không có nghĩa có chu trình trên đường hiện tại.

### 7.2. Giá trị phụ thuộc lịch sử: vì sao cache có thể sai?

Giả sử luật quy định một vị trí xuất hiện đủ số lần nhất định là hòa. Lần đầu tìm tới thế cờ P, đó có thể là một vị trí vẫn còn cơ hội thắng. Trong một đường khác, P xuất hiện sau hai lần lặp và nước tới có thể kích hoạt hòa. Nếu TT chỉ dùng **bố cục P** làm khóa, nó trộn “P chưa gần hòa” và “P gần hòa” thành một trạng thái giả.

Hãy xem **đường đi hiện tại và bộ đếm lặp** là một phần của ngữ cảnh đánh giá khi chúng ảnh hưởng điều kiện kết thúc. Trong một số engine, logic phát hiện lặp có thể không lưu điểm hòa phụ thuộc đường đi vào TT toàn cục; nếu lưu, phải đảm bảo khóa/ngữ nghĩa bao quát đủ thông tin luật.

### 7.3. Khi nào có thể canonical hóa trạng thái?

Hai thế cờ có thể tương đương qua **đối xứng** (quay/lật bàn cờ) nếu luật, giá trị và các hành động tương ứng cũng đối xứng. Một cách giảm TT là chuyển mọi trạng thái sang một **dạng chuẩn** (*canonical state*) rồi dùng dạng đó làm khóa.

Điều kiện để làm an toàn:

- Biến đổi giữ nguyên quan hệ nước đi hợp lệ và giá trị, hoặc có quy tắc đổi dấu/đổi góc nhìn được kiểm chứng.
- Các quyền chơi/hướng đi đặc biệt và lịch sử liên quan cũng được biến đổi đúng.
- Nếu lưu **best move**, phải chuyển nước đi về hệ tọa độ ban đầu khi lấy ra.

Ví dụ, xoay bàn cờ có thể không bảo toàn luật nếu một loại quân chỉ được phép đi về phía trước. “Hai ảnh trông đối xứng” không đủ để kết luận có thể gộp khóa.

## 8. Thiết kế TT trong engine có tài nguyên giới hạn

### 8.1. Chính sách thay thế và mức ưu tiên

TT thật thường không thể lưu vô hạn. Có thể dùng một bảng hash có kích thước cố định hoặc bộ nhớ cache giới hạn. Khi hai mục tranh cùng ô hoặc bộ nhớ đầy, các chính sách thường gặp:

| Chính sách | Mục tiêu | Hạn chế |
|---|---|---|
| **Always replace** | Đơn giản, ghi kết quả mới nhất | Có thể đẩy mất phân tích sâu có giá trị |
| **Depth preferred** | Ưu tiên mục có độ sâu tìm kiếm lớn | Mục sâu cũ có thể ít hữu ích cho vị trí hiện tại |
| **Generation / aging** | Ưu tiên mục từ lượt tìm kiếm gần đây | Cần quản lý thế hệ và tránh xóa nhầm mục đang hữu ích |
| **Bucket / multiple slots** | Cho mỗi hash một nhóm vị trí dự trữ | Tốn thêm bộ nhớ và logic chọn mục |

Không nên chỉ đo **tỷ lệ TT hit**. Mục trúng nhưng có độ sâu quá nhỏ hoặc cận quá yếu có thể hầu như không giúp cắt tỉa. Nên đo đồng thời **usable hits**, số lần cắt nhờ TT, số nút mở rộng, thời gian tra cứu, thời gian tìm kiếm và mức sử dụng bộ nhớ.

### 8.2. TT giúp sắp thứ tự nước đi

Nhiều lần tìm kiếm dùng **iterative deepening**: tìm sâu 1, 2, 3, ... và sử dụng kết quả trước để ưu tiên nước đi ở lượt sau. Nếu một TT entry có `best_move`, thuật toán có thể thử nước đi ấy trước.

Với alpha-beta, nước đi tốt được xét sớm thường khiến các cận alpha/beta khép lại sớm hơn và giảm lượng duyệt. Gợi ý nước đi từ TT **không đòi hỏi điểm TT đủ độ sâu để làm giá trị chính xác**: thông tin đó có thể chỉ hữu ích để **xếp thứ tự**, miễn là nước đi vẫn hợp lệ trong trạng thái hiện tại.

Điều này khác hẳn việc dùng điểm từ TT để trả lời bài toán con. Dùng như **gợi ý thứ tự** có rủi ro thấp hơn dùng như **bằng chứng giá trị**.

### 8.3. Tránh chi phí tính toán và đánh giá sai hiệu năng

TT cần bộ nhớ, phép băm, tra cứu, cập nhật và đôi khi kiểm tra va chạm. Một bảng quá lớn có thể làm giảm hiệu quả cache CPU; một bảng quá nhỏ có thể liên tục ghi đè các mục hữu ích. Với bài toán chỉ vài trạng thái hoặc hầu như không có transposition, chi phí quản lý TT có thể lớn hơn lợi ích.

Khi đánh giá một hệ thống:

- Chạy cùng bộ trạng thái đầu, cùng giới hạn độ sâu/thời gian, cùng hàm đánh giá và cùng chính sách chọn nước đi.
- Đo **số nút thật được mở rộng** và **thời gian thực tế**, không chỉ số lần gọi hàm.
- Ghi tỷ lệ hit và tỷ lệ hit **có thể tái sử dụng về mặt ngữ nghĩa** (đủ độ sâu/cờ/cửa sổ).
- So sánh kết quả chọn nước đi hoặc giá trị minimax với bản không TT trên những trò chơi nhỏ giải được đầy đủ.
- Nếu dùng iterative deepening, đo cả tổng thời gian từ mức sâu 1 đến mức sâu cuối; TT có thể giúp giữa các lần lặp.
- Thử các trường hợp giới hạn: chu trình, trạng thái hòa phụ thuộc lịch sử, nhiều vị trí bằng điểm, bảng gần đầy, va chạm hash và thay đổi thứ tự nhánh.

## 9. Lỗi triển khai thường gặp và cách khắc phục

| Lỗi | Dấu hiệu | Cách khắc phục |
|---|---|---|
| Khóa không chứa người đến lượt | Điểm giữa hai lượt bị trộn, nước đi sai | Bao gồm người đến lượt hoặc dùng biểu diễn trạng thái đủ thông tin |
| Lưu mọi điểm sau alpha-beta như `EXACT` | Kết quả thay đổi bất thường theo cửa sổ duyệt | Dùng `EXACT/LOWERBOUND/UPPERBOUND` đúng điều kiện |
| Không kiểm tra độ sâu | Dùng giá trị biên nông cho tìm sâu, bỏ phản đòn | Khóa theo độ sâu hoặc kiểm tra chính sách `entry.depth` phù hợp |
| Dùng hash không đầy đủ | Hai vị trí khác luật bị coi như nhau | Băm cả quyền chơi/điều kiện luật/pha trò chơi |
| Không kiểm tra rủi ro va chạm | Kết quả hiếm khi sai khó tái hiện | Dùng dấu xác minh hoặc so sánh trạng thái đầy đủ khi yêu cầu |
| Đánh dấu “đã thăm” toàn cục để xét hòa | Transposition bình thường bị xử lý như chu trình | Theo dõi đường đi hiện tại và luật hòa độc lập |
| Cache điểm hòa phụ thuộc đường đi | Một nhánh có hòa, nhánh khác có thể thắng nhưng bị trả hòa | Chỉ cache khi trạng thái/ngữ cảnh đủ điều kiện hoặc không lưu điểm đó |
| Lưu best move mà không kiểm tra tính hợp lệ | Sau khi đổi trạng thái/góc quay, nước đi không còn hợp lệ | Biến đổi tọa độ và xác minh move hợp lệ |
| Đổi hàm đánh giá nhưng giữ TT cũ | Điểm từ hai mô hình đánh giá không thống nhất | Đổi thế hệ TT/xóa kết quả hoặc đưa phiên bản đánh giá vào khóa |
| Xem sâu hơn luôn là kết quả của bài toán độ sâu nông | Điểm `V_6` bị coi bằng `V_2` | Thống nhất ngữ nghĩa độ sâu và chính sách tái sử dụng |

## 10. Bài tập tự luyện và tự đối chiếu

**Bài 1 — Tìm transposition.** Một trò chơi tạo hai nhánh \(S\to A\to C\) và \(S\to B\to C\). Giả sử ở cả hai nhánh, C có cùng bố cục, bên đến lượt, quyền chơi và độ sâu cần xét. C có nên dùng lại kết quả TT không? Điều gì thay đổi nếu ở nhánh thứ hai lượt chơi khác?

**Bài 2 — Dùng cận đúng cách.** Một TT entry có `LOWERBOUND = 8`. Lần tìm hiện tại dùng cửa sổ \((\alpha,\beta)=(3,7)\). Có thể cắt ngay không? Nếu cắt, có được tuyên bố giá trị chính xác bằng 8 không?

**Bài 3 — Phát hiện lỗi lưu EXACT.** Nút MAX có ba con lần lượt mang giá trị \(6, 12, 9\). Khi tìm với cửa sổ beta = 10 và alpha = 2, thuật toán thấy con 6 rồi con 12 và cắt. Nếu lưu điểm 12 vào TT, cờ nào đúng? Có cần xét con cuối để chứng minh giá trị minimax chính xác không?

**Bài 4 — Giới hạn độ sâu.** Trạng thái P được đánh giá ở độ sâu còn lại 2 và 4, cho kết quả lần lượt 5 và −3 vì một phản đòn xuất hiện ở bước thứ ba. Hãy giải thích vì sao TT chỉ keyed theo P có thể sai khi mục tiêu là giá trị minimax chính xác tại từng độ sâu.

**Bài 5 — Nhận diện repetition.** Trong một trò chơi có luật hòa khi cùng vị trí được lặp đủ số lần, trạng thái Q xuất hiện ở hai lịch sử: lịch sử một mới gặp Q lần đầu, lịch sử hai đã gặp Q nhiều lần. Có thể dùng TT keyed chỉ bằng quân cờ và bên đến lượt không? Đề xuất cách phòng lỗi.

**Bài 6 — Tính minimax trên DAG.** Với đồ thị mục 5, hãy tính \(V(C),V(A),V(B),V(S)\). Nếu duyệt A trước B, C có thể được tính lại mấy lần khi không dùng TT và với TT đúng điều kiện? Điểm ở S có thay đổi không?

**Bài 7 — Tổ chức bộ nhớ.** Một engine dùng iterative deepening, bộ nhớ TT bị giới hạn. Bạn sẽ ưu tiên giữ mục sâu cũ hay mục nông mới? Hãy đề xuất một chính sách kết hợp độ sâu và tuổi của mục, cùng hai chỉ số để đánh giá chính sách này.

**Bài 8 — Dự đoán từ mô hình học máy.** Điểm đánh giá lá trong tìm kiếm lấy từ mô hình học máy mới được huấn luyện lại. Kết quả TT từ phiên bản mô hình cũ có còn chắc chắn tái sử dụng được không? Vì sao?

<details>
<summary>Gợi ý đáp án — mở sau khi tự giải</summary>

1. Có thể tái sử dụng nếu hai lời gọi thật sự cùng trạng thái/ngữ cảnh và độ sâu, cờ TT phù hợp với cửa sổ. Khác người đến lượt thường làm bài toán con khác nên không dùng cùng mục.
2. Cập nhật \(\alpha=\max(3,8)=8\); khi đó \(\alpha\ge\beta=7\), có thể cắt. Chỉ biết \(V\ge8\), không biết \(V=8\).
3. Lưu **LOWERBOUND 12** vì giá trị thật của nút MAX ít nhất 12. Trong bộ dữ kiện bài tập, giá trị thật là \(\max(6,12,9)=12\), nhưng thuật toán **đã cắt** chưa biết con cuối nên không thể đánh dấu EXACT dựa vào riêng kết quả đã duyệt.
4. Giá trị độ sâu 2 là 5, độ sâu 4 là −3; chỉ keyed theo P sẽ không phân biệt được hai nhiệm vụ đánh giá. Để bảo toàn giá trị minimax với **độ sâu chính xác**, dùng khóa \((P,d)\) hoặc chính sách phân biệt độ sâu tương ứng.
5. Không đủ an toàn vì luật hòa phụ thuộc lịch sử. Cần kiểm tra lặp trên đường đi và đưa thông tin luật liên quan vào trạng thái/khóa, hoặc tránh cache điểm phụ thuộc lịch sử như điểm toàn cục.
6. \(V(C)=8\), \(V(A)=4\), \(V(B)=7\), \(V(S)=7\). Không TT, C được phân tích ở hai nhánh; TT đúng giúp chỉ phân tích con của C một lần trong thứ tự minh họa. Điểm tối ưu ở S vẫn là 7.
7. Có thể ưu tiên giữ mục sâu trong cùng thế hệ, nhưng cho mục nông ở thế hệ mới thay mục quá cũ; dùng điểm ưu tiên kết hợp `depth` và `generation`. Đo tỷ lệ hit sử dụng được, số nút mở rộng và thời gian tìm kiếm để kiểm chứng.
8. Không được mặc nhiên dùng lại điểm đã lưu: hàm đánh giá lá thay đổi có thể làm giá trị minimax giới hạn độ sâu thay đổi. Cần xóa các mục điểm cũ hoặc đánh dấu phiên bản đánh giá trong khóa/ngữ cảnh; chỉ sử dụng gợi ý nước đi cũ khi vẫn hợp lệ và chấp nhận thay đổi thứ tự duyệt.

</details>

## 11. Checklist khi đưa transposition table vào một hệ thống

Trước khi coi TT là một tối ưu hiệu năng an toàn, hãy tự hỏi:

1. **Trạng thái đã đầy đủ chưa?** Nó có chứa người đến lượt, quyền hành động và thông tin luật ảnh hưởng giá trị không?
2. **Độ sâu lưu có cùng ý nghĩa với độ sâu yêu cầu không?** Điểm đánh giá và quy tắc dừng có thống nhất không?
3. **Giá trị lưu có thật sự là EXACT không?** Nếu chỉ là cận, nó được dùng đúng để thu hẹp cửa sổ chưa?
4. **Cơ chế xử lý vòng lặp riêng có đúng không?** Kết quả hòa phụ thuộc lịch sử có bị cache như điểm toàn cục không?
5. **Hash và va chạm được quản lý thế nào?** Khi cần bảo đảm chặt, có thể xác minh trạng thái thực không?
6. **Khi bảng đầy, mục nào bị thay?** Có đo tác động của độ sâu và tuổi mục tới hiệu năng không?
7. **Kết quả được đối chiếu với bản không TT chưa?** Các ván nhỏ, trường hợp biên và các cửa sổ alpha-beta khác nhau có cho kết quả hợp lệ không?

Transposition table là kỹ thuật **ghi nhớ lời giải của bài toán con** để tránh tính lại trạng thái trong tìm kiếm đối kháng. Hiệu quả của nó phụ thuộc không chỉ vào tốc độ băm mà trước hết vào **định nghĩa đúng trạng thái**, **ngữ nghĩa độ sâu**, **loại cận của alpha-beta** và **cách xử lý lịch sử lặp**. Khi các điều kiện này được bảo đảm, TT có thể giảm đáng kể công sức tìm kiếm mà vẫn giữ giá trị minimax; khi chúng bị bỏ qua, nó có thể làm hệ thống trả lời sai rất khó phát hiện.
