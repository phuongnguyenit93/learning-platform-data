# Lượng giác cho chuyển động, ngắm bắn và quay đối tượng

> **Trọng tâm bài học:** nối hướng nhìn, chuyển động và góc quay của đối tượng game bằng những đại lượng lượng giác có thể kiểm tra. **Nguyên tắc cốt lõi:** chốt hệ trục, đơn vị góc, gốc quay và thời điểm lấy dữ liệu trước khi ghép công thức; cùng một cặp `sin`–`cos` có thể cho hình ảnh ngược ý muốn khi các hợp đồng ấy khác nhau.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Chuyển giữa góc, vector hướng và độ dời mà không trộn radian, độ, tốc độ và thời gian.
- Tính hướng từ một đối tượng tới điểm ngắm trong game bằng `atan2`, kể cả khi điểm ở bên trái hoặc thẳng đứng.
- Quay một vector quanh pivot và bù hướng mặc định của hình vẽ khi trình bày đối tượng.
- Thiết kế phép quay theo cung ngắn có giới hạn tốc độ, với chính sách rõ cho mục tiêu trùng vị trí và chênh lệch nửa vòng.
- Tạo chuyển động tròn hoặc dao động từ tham số thời gian, rồi kiểm chứng chúng bằng dữ kiện và trường hợp biên.

Bài dùng một nguyên mẫu toán học 2D tự chứa. “Ngắm” ở đây là định hướng một chỉ báo hoặc điểm phát hiệu ứng trong trò chơi giả định tới một vị trí đã biết, không phải mô phỏng thiết bị hay hệ thống ngoài đời. Ví dụ không giải bài toán đón mục tiêu chuyển động, đạn đạo, va chạm hoặc mạng. Những phần đó có hợp đồng riêng, không thể suy ra chỉ từ một góc.

## 1. Chốt một hợp đồng góc và hệ trục

### 1.1. Hợp đồng dùng xuyên suốt

Trong mọi ví dụ dưới đây:

| Thành phần | Quy ước |
| :--- | :--- |
| Không gian luật | Mặt phẳng 2D, mọi điểm của một phép tính ở cùng không gian world |
| Trục X | Dương sang phải |
| Trục Y | Dương xuống dưới |
| Góc 0 | Hướng sang phải, vector `(1, 0)` |
| Chiều tăng góc | Từ phải xuống dưới, nhìn trên màn hình là theo chiều kim đồng hồ |
| Đơn vị góc trong mã | Radian |
| Đơn vị khoảng cách | `u`, đơn vị world giả định của nguyên mẫu |
| Thời gian | Giây thời gian mô phỏng |
| Tốc độ tịnh tiến | `u/s` |
| Tốc độ quay | `rad/s` |

Công thức `x = cos(θ), y = sin(θ)` không tự nói màn hình đang tăng Y lên hay xuống. Với hệ toán học Y hướng lên, góc dương nhìn là ngược chiều kim đồng hồ. Với hệ Y hướng xuống của bài, cùng cặp số đi theo chiều kim đồng hồ. Đây là thay đổi cách diễn giải tọa độ, không phải một phiên bản khác của hàm sin.

Tài liệu [Godot — Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html) cũng trình bày hệ trục 2D có Y dương xuống dưới. Khi chuyển nguyên mẫu sang engine khác, phải đối chiếu hệ world và API quay đang dùng, không mặc định mọi hệ 2D hoặc 3D đều theo bảng này.

### 1.2. Độ, radian và vòng quay

Một vòng đầy đủ bằng `360° = 2π rad`. Vì vậy:

```text
radian = độ × π / 180
độ     = radian × 180 / π
```

Các mốc nên tự kiểm tra trước khi lập trình:

| Góc | Radian | `(cos θ, sin θ)` lý tưởng | Hướng trong hệ của bài |
| :--- | :--- | :--- | :--- |
| 0° | 0 | `(1, 0)` | Phải |
| 90° | π/2 | `(0, 1)` | Xuống |
| 180° | π | `(-1, 0)` | Trái |
| 270° hoặc −90° | 3π/2 hoặc −π/2 | `(0, -1)` | Lên |
| 360° | 2π | `(1, 0)` | Phải trở lại |

Đầu vào giao diện có thể cho nhà thiết kế nhập `90°/s`, nhưng khi lưu vào lõi dùng radian thì đổi **một lần** ở ranh giới cấu hình. Không đặt tên `rotationSpeed = 90` rồi để mỗi nơi tự đoán đó là độ hay radian.

Trong JavaScript, các hàm `Math.sin`, `Math.cos` và `Math.atan2` làm việc với radian. Nếu viết `Math.sin(90)`, bạn đang yêu cầu sin của **90 radian**, không phải sin của góc vuông. Có thể tra trực tiếp hợp đồng tại [MDN — Math.sin()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/sin).

### 1.3. Góc biểu diễn và lịch sử quay

Góc `10°`, `370°` và `−350°` cho cùng hướng. Tuy nhiên, nếu đang đếm số vòng của một bánh xe, ba giá trị đó không còn thay thế nhau về lịch sử chuyển động.

Hãy tách hai nhu cầu:

- **Hướng hiện tại:** có thể chuẩn hóa về một khoảng dài một vòng, như `[-π, π)`.
- **Số vòng hoặc quãng quay tích lũy:** giữ biến riêng, không lấy từ góc đã chuẩn hóa.

Bài chọn `[-π, π)`. Cả `+π` và `−π` được biểu diễn bằng `−π`. Khi hai hướng cách nhau đúng nửa vòng, có hai cung ngắn bằng nhau; chính sách của bài chọn chênh lệch `−π`. Đây là quyết định xác định kết quả, không phải góc trái “thật hơn” góc phải.

## 2. Đi từ góc tới hướng và chuyển động

### 2.1. Đường tròn đơn vị cho hai thành phần

Với góc `θ`, vector hướng có độ dài một là:

```text
d(θ) = (cos θ, sin θ)
```

Nếu cần độ dài `r`, nhân cả hai thành phần:

```text
v = r × d(θ)
```

`r` có nghĩa gì phụ thuộc vào đại lượng bạn đang tạo:

- `r` là khoảng cách `u`: kết quả là một độ dời.
- `r` là tốc độ `u/s`: kết quả là vector vận tốc.
- `r` là bán kính `u`: cộng kết quả vào tâm để có điểm trên đường tròn.

Ví dụ một hiệu ứng ánh sáng trong game được phát về góc `30°`, tốc độ `12 u/s`:

```text
vx = 12 × cos(π/6) ≈ 10,3923 u/s
vy = 12 × sin(π/6) = 6 u/s
```

Sau `0,25 s`, nếu vận tốc không đổi và không có vật cản:

```text
Δx ≈ 2,5981 u
Δy = 1,5 u
```

Độ dài vận tốc vẫn là `12 u/s`, không phải `12` trên từng trục. Đây là khác biệt giữa nhân một vector hướng với tốc độ và gán cùng tốc độ vào cả X, Y.

### 2.2. Đầu hướng không luôn là hướng đang di chuyển

Một nhân vật có thể nhìn sang phải nhưng trượt sang trái. Một tàu trong game có thể đổi hướng hình vẽ trước khi vận tốc đổi. Do đó, nên phân biệt:

- `heading`: hướng đối tượng đang nhìn hoặc trục dọc thân.
- `velocity`: vận tốc thực hiện tại.
- `desiredHeading`: hướng muốn quay tới.
- `inputDirection`: ý định người chơi gửi vào.

Công thức `velocity = speed × d(heading)` là **luật chuyển động cụ thể**: vật luôn đi theo đầu hướng. Nó không phải một đồng nhất thức bắt buộc cho mọi game. Nếu thiết kế có quán tính, việc tính vận tốc cần dựa trên gia tốc và trạng thái trước đó; không được xóa vận tốc ngang chỉ để hình vẽ quay đúng.

### 2.3. Dùng thời gian đúng chỗ

Khi tốc độ và hướng giữ nguyên trong một bước:

```text
positionNext = position + speed × dt × d(heading)
```

`dt` tính bằng giây. Nếu mỗi khung hình cộng `speed × d(heading)` mà không có `dt`, tốc độ theo giây sẽ phụ thuộc số lần cập nhật.

Đối với quay đều:

```text
headingNext = heading + angularSpeed × dt
```

Đơn vị kiểm tra được:

```text
(rad/s) × s = rad
(u/s)   × s = u
```

Việc dùng `dt` chưa đủ giải quyết mọi khác biệt giữa các tần số cập nhật. Nếu trong bước vật vừa quay vừa di chuyển, dùng góc đầu bước, cuối bước hay tích phân theo quỹ đạo sẽ cho các đường đi khác nhau. Nguyên mẫu của bài tách phép quay và phép tịnh tiến, mô tả chính xác từng phép; không gọi một bước lớn là tương đương hoàn toàn với nhiều bước nhỏ khi hướng thay đổi.

## 3. Đi từ điểm ngắm tới góc mà không mất góc phần tư

### 3.1. Trừ vị trí trước khi gọi lượng giác

Cho đối tượng ở `P = (px, py)` và điểm ngắm `Q = (qx, qy)` trong cùng không gian:

```text
dx = qx - px
dy = qy - py
angleToTarget = atan2(dy, dx)
```

`atan2` nhận **Y trước, X sau**. Theo hợp đồng [MDN — Math.atan2()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/atan2), hàm trả về góc tính bằng radian tương ứng với hai thành phần đã truyền vào. Cần chuẩn hóa kết quả về khoảng của game nếu muốn một biểu diễn thống nhất ở biên nửa vòng.

Ví dụ `P = (10, 20)`, `Q = (7, 24)`:

```text
d = (-3, 4)
|d| = 5
θ = atan2(4, -3) ≈ 126,8699°
d(θ) ≈ (-0,6; 0,8)
```

Góc nhìn trên màn hình hướng xuống trái. Đừng dùng `atan2(qy, qx)` trừ khi đối tượng thực sự ở gốc `(0, 0)`. Làm thế sẽ quay theo hướng từ gốc world tới mục tiêu, không theo hướng từ nhân vật tới mục tiêu.

### 3.2. Vì sao không dùng `atan(dy / dx)`?

Hai độ dời `(1, 1)` và `(-1, -1)` cùng có tỷ số `dy/dx = 1`, nhưng hướng ngược nhau. Tỷ số cũng gặp vấn đề ở `dx = 0`. `atan2` giữ hai thành phần riêng nên xử lý được góc phần tư và các hướng thẳng đứng theo hợp đồng API.

Trong gameplay thường không cần tính độ dốc bằng `tan(θ)` rồi suy góc ngược lại. Hướng gần thẳng đứng làm `tan` có độ lớn rất cao; đây là biểu diễn kém phù hợp khi điều cần biết chỉ là hướng trên mặt phẳng.

### 3.3. Điểm trùng vị trí không có hướng ngắm duy nhất

Khi `P = Q`, vector độ dời bằng không. Một hàm số có thể trả về giá trị số cho `atan2(0, 0)`, nhưng điều đó không tạo ra một hướng hình học có nghĩa cho gameplay.

Bài chọn chính sách:

1. Tính khoảng cách `r = hypot(dx, dy)`.
2. Nếu `r ≤ epsilonDistance`, giữ hướng cũ.
3. Trả thêm cờ `hasDirection = false` để lớp luật biết không có hướng mới.
4. Không kích hoạt hành vi đòi một hướng hợp lệ chỉ vì góc trả về vẫn là số.

`epsilonDistance` có đơn vị world và do thang đo của dự án quyết định. Nó khác với dung sai góc `epsilonAngle` tính bằng radian. Không dùng một số `0.001` cho mọi phép so sánh mà bỏ qua đơn vị.

### 3.4. Điểm con trỏ và góc quay phải cùng không gian

Con trỏ thường được báo theo CSS pixel hoặc tọa độ viewport, còn nhân vật nằm trong world. Trước phép trừ `Q - P`, cần đổi con trỏ qua camera đúng của cảnh. Sau đó nếu bạn muốn gán **local rotation** dưới một node cha đã xoay, lại cần đối chiếu góc local với hướng world.

Một chuỗi có thể kiểm tra:

```mermaid
flowchart TD
    I["Con trỏ trong viewport"] --> C["Đổi qua camera sang world"]
    C --> D["Trừ vị trí world của đối tượng"]
    D --> Z["Khoảng cách có vượt ngưỡng không"]
    Z -->|"Không"| K["Giữ hướng cũ và báo thiếu hướng"]
    Z -->|"Có"| A["Tính atan2 và góc mong muốn"]
    A --> R["Quay theo cung ngắn trong giới hạn"]
    R --> V["Đổi sang local và bù hướng artwork"]
    V --> O["Trình bày và kiểm tra phản hồi"]
```

Với một cha chỉ quay góc `parentAngle` và các phép biến đổi không gây thêm đổi hướng ngoài phép quay, góc local mong muốn là `worldAngle - parentAngle`. Khi hierarchy có scale âm hoặc scale không đều, nên biến đổi vector hướng bằng phép đổi không gian của engine rồi suy lại góc; phép trừ hai góc đơn giản có thể không mô tả đúng hình học sau biến đổi.

## 4. Quay một vector, bù hình vẽ và chọn cung quay

### 4.1. Quay một offset quanh pivot

Để quay vector `v = (x, y)` thêm góc `φ`:

```text
x' = x cos φ - y sin φ
y' = x sin φ + y cos φ
```

Muốn quay điểm `Q` quanh pivot `P`, thực hiện:

```text
localOffset = Q - P
rotatedOffset = rotate(localOffset, φ)
Q' = P + rotatedOffset
```

Ví dụ `P = (5, 5)`, `Q = (7, 5)`, `φ = 90°` trong hệ Y xuống. Offset `(2, 0)` thành `(0, 2)`, nên điểm mới là `(5, 7)`.

Nếu quay trực tiếp tọa độ `Q` thay vì offset `Q - P`, bạn đang quay quanh gốc world. Đây là nguyên nhân điển hình khiến một bộ phận của nhân vật “bay vòng quanh bản đồ” khi chỉ định cho nó quay tại chỗ.

Phép quay thuần bảo toàn độ dài. Có thể dùng điều đó làm kiểm tra:

```text
length(rotate(v, φ)) ≈ length(v)
rotate(rotate(v, φ), -φ) ≈ v
```

Dùng so sánh gần đúng, không đòi số dấu phẩy động trả lại đúng từng bit sau một chuỗi lượng giác.

### 4.2. Hướng mặc định của sprite là dữ liệu, không phải lỗi toán

Giả sử góc logic đo từ phải nhưng hình vẽ gốc hướng lên. Góc của hướng “trước” trong artwork là `artForward = -π/2`. Để hình quay đúng theo `heading`:

```text
visualRotation = heading - artForward
```

Khi `heading = 0`, hình cần quay `+π/2`, tức `90°` theo chiều kim đồng hồ trong hệ của bài. Khi ấy nét vẽ ban đầu hướng lên sẽ nhìn sang phải.

Nên đặt pivot và hướng mặc định ở asset hoặc cấu hình trình bày. Không cộng bù `90°` cả trong logic, node cha và animation rồi cố sửa từng nơi bằng mắt. Kiểm tra bốn hướng chính sau mỗi thay đổi quy ước.

### 4.3. Chênh lệch góc phải xét tính vòng

Từ `170°` tới `−170°`, phép trừ thẳng cho `−340°`, nhưng cung ngắn là `+20°`. Nếu nội suy số trực tiếp, đối tượng quay gần một vòng qua phía không mong muốn.

Bài định nghĩa:

```text
delta = wrapToMinusPiPi(target - current)
next = wrapToMinusPiPi(current + clamp(delta, -maxStep, +maxStep))
maxStep = maxAngularSpeed × dt
```

Với tốc độ tối đa `60°/s`, `dt = 0,25 s`:

```text
maxStep = 15°
current = 170°
target = -170°
delta = +20°
next = 185° ≡ -175°
```

Bước kế tiếp nếu mục tiêu không đổi chỉ còn `+5°`; clamp theo phần còn lại để không vượt đích rồi rung qua lại.

Với `current = 0`, `target = 180°`, bài chọn `delta = −180°`. Nếu game muốn luôn quay theo hướng cũ ở trường hợp hòa, phải lưu thêm chiều quay trước và đặc tả quyết định đó. Đừng để dấu `+0`/`−0` hoặc khác biệt biểu diễn `π` quyết định hướng quay một cách tình cờ.

### 4.4. Tốc độ giới hạn và độ mượt là hai mô hình khác nhau

`rotateTowards` với `maxAngularSpeed` giới hạn số radian đi được mỗi giây. Còn “mỗi khung tiến 10% tới góc đích” mô tả một cơ chế bám khác và phụ thuộc tần số cập nhật nếu dùng hệ số cố định theo khung.

Nếu dùng bám theo hàm mũ, có thể chọn hệ số theo thời gian `α = 1 - exp(-k × dt)`, với `k ≥ 0` có đơn vị `1/s`, rồi áp dụng trên chênh lệch góc đã wrap. Tuy nhiên, mô hình đó không mặc nhiên có tốc độ quay tối đa: tốc độ ban đầu còn phụ thuộc độ lệch. Chọn mô hình theo yêu cầu: quay như một cơ cấu có giới hạn, hay bám mềm như một hiệu ứng giao diện.

## 5. Tạo quỹ đạo tròn và dao động từ tham số thời gian

### 5.1. Chuyển động tròn

Cho tâm `C`, bán kính `R`, pha ban đầu `φ0`, tốc độ góc `ω`:

```text
φ(t) = φ0 + ωt
position(t) = C + R × (cos φ(t), sin φ(t))
```

Nếu `ω > 0`, quỹ đạo đi theo chiều kim đồng hồ trong hệ Y xuống. Nếu muốn mô tả bằng chu kỳ `T > 0` hoặc tần số `f ≥ 0`:

```text
|ω| = 2π / T
|ω| = 2πf
```

Trường hợp `f = 0` cho pha giữ nguyên; khi đó không có chu kỳ hữu hạn để thay vào công thức `2π/T`. Tốc độ tiếp tuyến trên đường tròn là `R × |ω|`. Tăng bán kính gấp đôi khi giữ cùng tốc độ góc làm tốc độ dài tăng gấp đôi. Vì vậy “đều” phải nói rõ đều theo góc hay đều theo đơn vị khoảng cách.

Nếu tâm đổi theo thời gian, công thức vẫn cho vị trí tương đối quanh tâm tại thời điểm đó, nhưng vận tốc world còn gồm vận tốc của tâm. Không lấy riêng `R|ω|` để kết luận tổng tốc độ world trong trường hợp này.

### 5.2. Dao động qua lại

Một nhãn vật phẩm nổi nhẹ quanh đường cơ sở `y0` có thể dùng:

```text
y(t) = y0 + A × sin(2πft + φ0)
```

- `A`: biên độ, đơn vị world.
- `f`: chu kỳ mỗi giây, tính bằng Hz.
- `φ0`: pha ban đầu, tính bằng radian.
- `t`: thời gian mô phỏng kể từ mốc của hiệu ứng.

Với `A = 3 u`, `f = 0,5 Hz`, `φ0 = 0`, vị trí đạt `y0 + 3` ở `t = 0,5 s`, về `y0` ở `1 s`, đạt `y0 - 3` ở `1,5 s`, và lặp lại sau `2 s`.

Giữ `y0` làm đường cơ sở. Nếu mỗi khung viết `y += A × sin(...)`, bạn đang cộng thêm độ dời lặp lại chứ không lấy mẫu cùng một dao động. Nó có thể trôi và phụ thuộc số khung. Khi vật còn di chuyển do gameplay, có thể tách một node con chỉ dao động về hình ảnh thay vì thay tọa độ va chạm của node chính.

### 5.3. Chọn đồng hồ và xử lý tạm dừng

Quỹ đạo lấy mẫu theo thời gian mô phỏng thì dừng khi game tạm dừng và tiếp tục từ pha cũ khi chơi lại. Nếu dùng thời gian thực không ngừng, vị trí có thể nhảy tới pha mới ngay khi resume.

Cả hai đều có thể đúng cho những hiệu ứng khác nhau. Điều cần làm là ghi rõ lựa chọn, đồng thời không để renderer và physics âm thầm dùng hai đồng hồ cho cùng một vị trí nguồn. Mẫu dưới đây nhận `t` như dữ liệu đầu vào; nó không tự gọi đồng hồ hệ thống.

## 6. Ví dụ hoàn chỉnh: đèn chỉ hướng và điểm sáng tuần hoàn

### 6.1. Bối cảnh và đầu ra

“Đèn bên trạm” là một phòng thử toán học. Một đèn đứng tại `(100, 150)` và hướng sang phải khi bắt đầu. Một điểm sáng ảo đi quanh tâm `(200, 150)` với bán kính `40 u`, chu kỳ `2 s`. Đèn quay về vị trí hiện tại của điểm sáng nhưng bị giới hạn `30°/s`. Một dấu trang trí khác dao động dọc với biên độ `3 u`, tần số `0,5 Hz`.

Hình đèn gốc được vẽ hướng lên, vì thế lớp trình bày cần bù `artForward = −90°`. Nguyên mẫu in bảng tọa độ/góc và tự kiểm tra. Nó chưa vẽ lên màn hình, chưa thực hiện raycast hoặc phát một đối tượng đạn nào. Mục tiêu là kiểm tra hợp đồng lượng giác trước khi đưa vào một engine.

Bộ mẫu sử dụng các mốc cách nhau `0,5 s` để dễ đọc. Mỗi mốc, nó lấy một vị trí mục tiêu mới và coi vị trí đó là đích quay cho bước hiện tại. Đây là một fixture rời rạc có chủ đích, không tuyên bố tương đương với một mô phỏng theo dõi liên tục ở tần số cao.

### 6.2. Mã chạy tự chứa

Lưu đoạn sau thành `den-ben-tram.cjs` và chạy `node den-ben-tram.cjs`. Chỉ dùng module tích hợp của Node, không cần gói ngoài.

```javascript
"use strict";
const assert = require("node:assert/strict");
const TAU = 2 * Math.PI;
const EPS_DISTANCE = 1e-8; // u; chỉ phù hợp thang đo của phòng thử

function finite(value, label) {
  if (!Number.isFinite(value)) throw new TypeError(`${label}: cần số hữu hạn`);
  return value;
}
function nonnegative(value, label) {
  finite(value, label);
  if (value < 0) throw new RangeError(`${label}: không được âm`);
  return value;
}
function point(value, label) {
  if (value === null || typeof value !== "object") {
    throw new TypeError(`${label}: cần điểm x/y`);
  }
  return { x: finite(value.x, `${label}.x`), y: finite(value.y, `${label}.y`) };
}
function rad(degrees) { return finite(degrees, "degrees") * Math.PI / 180; }
function deg(radians) { return finite(radians, "radians") * 180 / Math.PI; }

// Khoảng [-pi, pi); nửa vòng được biểu diễn bởi -pi.
function wrap(angle) {
  let result = finite(angle, "angle") % TAU;
  if (result >= Math.PI) result -= TAU;
  if (result < -Math.PI) result += TAU;
  return Object.is(result, -0) ? 0 : result;
}
function direction(angle) {
  const a = wrap(angle);
  return { x: Math.cos(a), y: Math.sin(a) };
}
function rotate(vector, angle) {
  const v = point(vector, "vector");
  const a = wrap(angle), c = Math.cos(a), s = Math.sin(a);
  return {
    x: finite(v.x * c - v.y * s, "rotated.x"),
    y: finite(v.x * s + v.y * c, "rotated.y")
  };
}
function around(pivot, position, angle) {
  const c = point(pivot, "pivot"), p = point(position, "position");
  const offset = rotate({ x: p.x - c.x, y: p.y - c.y }, angle);
  return { x: finite(c.x + offset.x, "around.x"),
           y: finite(c.y + offset.y, "around.y") };
}
function angleTo(origin, target, previous, epsilon = EPS_DISTANCE) {
  const p = point(origin, "origin"), q = point(target, "target");
  nonnegative(epsilon, "epsilonDistance");
  const dx = finite(q.x - p.x, "dx"), dy = finite(q.y - p.y, "dy");
  const distance = finite(Math.hypot(dx, dy), "distance");
  const old = wrap(previous);
  if (distance <= epsilon) {
    return { hasDirection: false, angle: old, distance };
  }
  return { hasDirection: true, angle: wrap(Math.atan2(dy, dx)), distance };
}
function turnTowards(current, target, maxRate, dt) {
  const old = wrap(current), goal = wrap(target);
  nonnegative(maxRate, "maxRate");
  nonnegative(dt, "dt");
  const delta = wrap(goal - old);
  const budget = finite(maxRate * dt, "turnBudget");
  const step = Math.max(-budget, Math.min(budget, delta));
  return wrap(old + step);
}
function advance(position, heading, speed, dt) {
  const p = point(position, "position"), d = direction(heading);
  nonnegative(speed, "speed");
  nonnegative(dt, "dt");
  const travel = finite(speed * dt, "travel");
  return { x: finite(p.x + d.x * travel, "next.x"),
           y: finite(p.y + d.y * travel, "next.y") };
}
function orbit(center, radius, omega, t, phase = 0) {
  const c = point(center, "center");
  nonnegative(radius, "radius");
  finite(omega, "omega");
  nonnegative(t, "t");
  finite(phase, "phase");
  const d = direction(finite(phase + omega * t, "orbitPhase"));
  return { x: finite(c.x + radius * d.x, "orbit.x"),
           y: finite(c.y + radius * d.y, "orbit.y") };
}
function bob(baseY, amplitude, frequency, t, phase = 0) {
  finite(baseY, "baseY");
  nonnegative(amplitude, "amplitude");
  nonnegative(frequency, "frequency");
  nonnegative(t, "t");
  finite(phase, "phase");
  const a = wrap(finite(TAU * frequency * t + phase, "bobPhase"));
  return finite(baseY + amplitude * Math.sin(a), "bob.y");
}
function stepLamp(state, target, maxRate, dt, artForward) {
  const position = point(state.position, "lamp.position");
  // Kiểm tra hợp đồng kể cả khi đích trùng vị trí.
  nonnegative(maxRate, "maxRate");
  nonnegative(dt, "dt");
  const aim = angleTo(position, target, state.heading);
  const heading = aim.hasDirection
    ? turnTowards(state.heading, aim.angle, maxRate, dt)
    : wrap(state.heading);
  return {
    position,
    heading,
    hasDirection: aim.hasDirection,
    desiredHeading: aim.angle,
    visualRotation: wrap(heading - finite(artForward, "artForward"))
  };
}
function withinCone(origin, target, heading, halfAngle) {
  nonnegative(halfAngle, "halfAngle");
  if (halfAngle > Math.PI) throw new RangeError("halfAngle: tối đa pi");
  const aim = angleTo(origin, target, heading);
  return aim.hasDirection && Math.abs(wrap(aim.angle - heading)) <= halfAngle;
}
function close(a, b, tolerance = 1e-9) {
  assert.ok(Math.abs(a - b) <= tolerance, `${a} không gần ${b}`);
}
function samePoint(actual, expected) {
  close(actual.x, expected.x); close(actual.y, expected.y);
}

// Hướng và góc phần tư.
samePoint(direction(rad(90)), { x: 0, y: 1 });
samePoint(direction(rad(-90)), { x: 0, y: -1 });
close(deg(angleTo({ x: 10, y: 20 }, { x: 7, y: 24 }, 0).angle), 126.86989764584402);
close(angleTo({ x: 1, y: 1 }, { x: 1, y: 0 }, 0).angle, -Math.PI / 2);
const missing = angleTo({ x: 2, y: 3 }, { x: 2, y: 3 }, rad(35));
assert.equal(missing.hasDirection, false); close(deg(missing.angle), 35);

// Cung ngắn, hòa nửa vòng, bước không vượt đích.
close(deg(wrap(rad(-170) - rad(170))), 20);
close(deg(turnTowards(rad(170), rad(-170), rad(60), 0.25)), -175);
close(turnTowards(0, Math.PI, rad(30), 1), rad(-30));
close(turnTowards(0, rad(5), rad(90), 1), rad(5));
close(turnTowards(rad(10), rad(70), rad(90), 0), rad(10));

// Quay quanh đúng pivot và chuyển động theo hướng cố định.
samePoint(around({ x: 5, y: 5 }, { x: 7, y: 5 }, rad(90)), { x: 5, y: 7 });
samePoint(advance({ x: 2, y: 3 }, rad(90), 12, 0.25), { x: 2, y: 6 });
const rotated = rotate({ x: 3, y: 4 }, rad(137));
close(Math.hypot(rotated.x, rotated.y), 5);
samePoint(rotate(rotated, rad(-137)), { x: 3, y: 4 });

// Quỹ đạo lấy mẫu và dao động không cộng dồn.
const center = { x: 200, y: 150 };
samePoint(orbit(center, 40, Math.PI, 0), { x: 240, y: 150 });
samePoint(orbit(center, 40, Math.PI, 0.5), { x: 200, y: 190 });
samePoint(orbit(center, 40, Math.PI, 2), { x: 240, y: 150 });
close(bob(50, 3, 0.5, 0.5), 53);
close(bob(50, 3, 0.5, 1.5), 47);
close(bob(50, 3, 0.5, 2), 50);
assert.equal(withinCone({ x: 0, y: 0 }, { x: 1, y: 0 }, 0, rad(10)), true);
assert.equal(withinCone({ x: 0, y: 0 }, { x: 0, y: 0 }, 0, rad(10)), false);
assert.throws(() => turnTowards(0, 1, -1, 0.1), RangeError);
assert.throws(() => orbit(center, 40, Infinity, 1), TypeError);
assert.throws(() => advance(center, 0, 1, -0.1), RangeError);

let lamp = { position: { x: 100, y: 150 }, heading: 0 };
const rows = [];
const expectedHeading = [0, 15, 0, -15, 0];
for (let i = 0; i <= 4; i++) {
  const t = i * 0.5;
  const target = orbit(center, 40, Math.PI, t);
  lamp = stepLamp(lamp, target, rad(30), i === 0 ? 0 : 0.5, rad(-90));
  close(deg(lamp.heading), expectedHeading[i]);
  rows.push({
    t,
    targetX: target.x.toFixed(2), targetY: target.y.toFixed(2),
    desiredDeg: deg(lamp.desiredHeading).toFixed(2),
    headingDeg: deg(lamp.heading).toFixed(2),
    spriteDeg: deg(lamp.visualRotation).toFixed(2),
    bobY: bob(50, 3, 0.5, t).toFixed(2)
  });
}
const frozen = stepLamp(lamp, lamp.position, rad(30), 0.5, rad(-90));
assert.equal(frozen.hasDirection, false); close(frozen.heading, lamp.heading);
console.table(rows);
console.log("PASS: lượng giác, góc biên, pivot và fixture đèn chỉ hướng");
```

### 6.3. Đọc bảng kết quả

Bỏ qua sai số biểu diễn nhỏ, bảng cần thể hiện:

| `t` (s) | Điểm sáng | Góc mong muốn | Góc đèn thực | Góc hình vẽ | `bobY` |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 0 | `(240, 150)` | 0° | 0° | 90° | 50 |
| 0,5 | `(200, 190)` | ≈21,80° | 15° | 105° | 53 |
| 1 | `(160, 150)` | 0° | 0° | 90° | 50 |
| 1,5 | `(200, 110)` | ≈−21,80° | −15° | 75° | 47 |
| 2 | `(240, 150)` | 0° | 0° | 90° | 50 |

Góc đèn không bằng góc mục tiêu ở hai mốc giữa vì giới hạn quay là một phần luật. “Đang nhìn về phía mục tiêu” và “đã thẳng hàng để cho phép một hành động” là hai điều kiện khác nhau. Nếu thiết kế cần kiểm tra một nón ngắm của hiệu ứng game, `withinCone` so độ lệch với **nửa góc** của nón và trả false khi không có hướng.

Ví dụ nón tổng mở `20°` có `halfAngle = 10°`. Một hướng mục tiêu lệch `12°` nằm ngoài, dù nhãn giao diện có thể đang hiện “gần đúng hướng”. Không dùng full angle `20°` cho phép so nửa góc nếu đó không phải ý định thiết kế.

### 6.4. Vì sao thiết kế theo những ranh giới này?

1. **Tách hướng mục tiêu và hướng đã quay được:** giúp giữ đúng giới hạn tốc độ, đồng thời cho phép giao diện báo đèn chưa thẳng hàng mà không sửa luật quay.
2. **Giữ vị trí đèn bất động trong `stepLamp`:** phép ngắm và phép tịnh tiến được kiểm thử riêng. Nếu cần vật di chuyển, lớp gameplay chọn thời điểm gọi `advance` và chính sách va chạm, thay vì một hàm ngắm âm thầm đổi world position.
3. **Bù artwork ở đầu ra trình bày:** mọi công thức hướng vẫn dùng góc 0 sang phải. Đổi hình vẽ không buộc viết lại `atan2` hay dữ liệu tốc độ.
4. **Nhận thời gian như dữ liệu:** có thể phát lại bảng mẫu và kiểm tra pause mà không phụ thuộc tốc độ máy hoặc giờ hệ thống.
5. **Trả cờ cho hướng thiếu:** giữ góc cũ tạo hình ảnh ổn định, nhưng cờ `hasDirection` ngăn lớp luật nhầm rằng một hướng mới đã được xác định.

### 6.5. Biên và giới hạn cần giữ khi tích hợp

- **Mục tiêu đi qua tâm đèn:** độ dời rất nhỏ làm góc nhạy với nhiễu. Dùng ngưỡng khoảng cách phù hợp, cân nhắc hai ngưỡng vào/ra nếu input thực sự rung quanh biên. Việc lọc nhiễu là chính sách bổ sung, không tự xuất hiện từ `atan2`.
- **Mục tiêu đổi từ trái trên sang trái dưới:** góc biểu diễn có thể nhảy giữa gần `−π` và gần `+π`; dùng chênh lệch wrap để hướng thực không quay dài một vòng.
- **Bước thời gian lớn:** hàm vẫn giới hạn bằng `maxRate × dt`, nhưng lấy một mục tiêu cuối bước không mô tả đầy đủ đường mục tiêu đã đi. Engine cần quyết định nhịp mô phỏng; nếu clamp hoặc chia bước thì ghi rõ phần thời gian được xử lý.
- **Chuyển động tịnh tiến:** `advance` chỉ cập nhật điểm theo một hướng cố định trong bước. Nó không tránh vật cản, không bảo đảm dừng đúng mục tiêu và không thực hiện phát hiện va chạm liên tục.
- **Giá trị quá lớn:** phép tính kiểm tra số hữu hạn, nhưng vẫn không hứa chính xác tốt với thời gian, tọa độ hoặc số vòng cực lớn. Đặt giới hạn miền dữ liệu của màn chơi và quản lý mốc thời gian theo độ chính xác cần thiết.
- **Số gần không:** `cos(π/2)` có thể là một số rất nhỏ thay vì đúng 0. Dùng dung sai khi kiểm tra; chỉ làm tròn để hiển thị, không làm tròn lặp lại trạng thái mô phỏng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa có thể kiểm chứng |
| :--- | :--- | :--- |
| Truyền độ trực tiếp vào `Math.sin`/`Math.cos` | Hướng và quỹ đạo sai ngay cả ở góc 90° | Đổi một lần bằng `degrees × π/180`; kiểm tra bốn hướng chính |
| Dùng `atan(dy/dx)` hoặc đổi nhầm thứ tự `atan2` | Mất góc phần tư, quay sai hoặc xử lý kém hướng thẳng đứng | Tính độ dời đúng không gian, gọi `atan2(dy, dx)` và thử cả bốn phía |
| Trừ screen position khỏi world position | Góc đổi bất thường khi camera pan/zoom | Đổi điểm ngắm sang world trước phép trừ; thử cùng mục tiêu với hai vị trí camera |
| Nội suy trực tiếp 170° tới −170° | Quay gần một vòng qua phía còn lại | Nội suy trên chênh lệch đã wrap và chốt chính sách hòa nửa vòng |
| Quay tọa độ tuyệt đối thay vì offset quanh pivot | Điểm phụ chạy quanh gốc world | Trừ pivot, quay vector, cộng pivot; kiểm tra giữ nguyên khoảng cách tới pivot |
| Cộng `sin` vào Y hiện tại mỗi khung | Dao động trôi và phụ thuộc nhịp cập nhật | Lấy mẫu từ `baseY` ổn định hoặc dùng offset trên node con |
| Cho sprite quay theo góc logic nhưng quên hướng asset | Toàn bộ hình lệch cố định một góc | Ghi `artForward`, bù ở lớp trình bày, kiểm tra bốn hướng sau import |
| Dùng kết quả số của `atan2(0, 0)` như hướng hợp lệ | Đối tượng giật về một hướng khi con trỏ trùng tâm | Giữ góc cũ và trả cờ thiếu hướng để luật xử lý |

Khi gỡ lỗi, vẽ hoặc in riêng `P`, `Q`, `Q-P`, `desiredHeading`, `heading` và `visualRotation`. Nếu chỉ nhìn hình cuối cùng, một lỗi đổi không gian có thể bị “sửa” bằng một offset góc rồi tái xuất hiện khi camera hoặc node cha thay đổi.

## Bài thực hành

### Bài 1. Từ góc sang độ dời và từ độ dời sang góc

Trong hệ Y xuống, một hiệu ứng game ở `P=(4, 2)` có hướng `−30°`, tốc độ `8 u/s`, giữ hướng trong `0,5 s`. Tính vector hướng, vận tốc và vị trí cuối. Sau đó tính góc từ vị trí cuối tới `Q=(4, 2)` và giải thích vì sao nó không bằng góc di chuyển ban đầu. Cho phép làm tròn kết quả cuối tới bốn chữ số thập phân.

### Bài 2. Quay theo cung ngắn và bù artwork

Một đối tượng đang ở `−175°`, điểm ngắm yêu cầu `175°`. Tốc độ quay tối đa là `40°/s`, `dt=0,1 s`. Hình vẽ gốc hướng lên, node không có cha xoay. Hãy ghi chênh lệch cung ngắn, góc sau **một bước**, số bước cùng độ dài tối thiểu để tới đích nếu đích không đổi, và góc trình bày sau bước đầu theo khoảng `[-180°, 180°)`.

### Bài 3. Quỹ đạo và dao động không phụ thuộc số lần lấy mẫu

Điểm sáng chạy tròn quanh `(10, 20)` với bán kính `5 u`, chu kỳ `4 s`, pha 0, theo chiều tăng góc của bài. Nhãn của nó dùng `baseY=8`, biên độ `2 u`, cùng chu kỳ và pha. Tính vị trí điểm sáng và Y nhãn ở các mốc `t=0, 1, 2, 3, 4 s`. Nêu cách lấy lại đúng kết quả tại `t=3` khi renderer đã bỏ qua các mốc 1 và 2. Phân biệt nhãn gắn ở node con với việc dùng Y dao động thay Y world của vật chính.

### Bài 4. Bàn giao góc từ world sang một node con

Dùng hệ trục và khoảng góc của bài. Một parent ở world `(10, 20)`, quay `+90°`, scale `(1, 1)`, không phản chiếu. Đèn con có local position `(2, 0)` và local heading ban đầu `−100°`. Camera đổi viewport sang world theo `worldX = viewportX/2 + 6`, `worldY = viewportY/2 + 18`. Artwork của đèn hướng lên ở góc `−90°`; góc trình bày cần gán là local rotation tương đối với parent, chưa bao gồm hướng nét vẽ.

Ở bước A, con trỏ là `(16, 8)` trong viewport. Giới hạn quay `20°/s`, `dt=0,25 s`. Tính: vị trí world của đèn, điểm ngắm world, world heading mong muốn, world heading đạt được, local heading và local rotation của hình vẽ. Parent và vị trí đèn không đổi trong bước.

Ở bước B tiếp ngay sau A, con trỏ chuyển tới `(8, 8)` và `dt` vẫn `0,25 s`; dùng `epsilonDistance=10⁻⁸ u` và chính sách giữ hướng khi không có độ dời. Ghi cờ hướng hợp lệ, góc logic, góc trình bày và liệu có được xác nhận hành vi cần một hướng mới hay không. Cuối cùng, nếu chỉ đổi artwork thành hướng phải `0°`, cần sửa dữ liệu nào và local rotation mới là bao nhiêu? Nộp bảng hai bước cùng ít nhất ba ca kiểm tra, không gọi công thức viewport trực tiếp là một hướng world.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Hướng là `(√3/2, -1/2) ≈ (0,8660; -0,5)`. Vận tốc `(4√3, -4) ≈ (6,9282; -4) u/s`. Độ dời trong 0,5 giây là `(2√3, -2)`, nên vị trí cuối `(4+2√3, 0) ≈ (7,4641; 0)`. Vector trở lại điểm ban đầu là `(-2√3, 2)`, có góc `150°`. Nó ngược hướng di chuyển vì điểm đích nằm lại phía sau vật, không phải vì `atan2` mất dấu của trục Y.

**Bài 2.** `target-current = 350°`, wrap được `−10°`. Mỗi bước được quay tối đa `4°`, nên sau bước đầu góc là `−179°`. Sau bước hai góc tương đương `−183°`, biểu diễn `177°`; bước ba quay `−2°` còn lại tới `175°`. Cần ba bước, bước cuối không dùng hết ngân sách. `visual = −179° − (−90°) = −89°`. Không bù góc artwork vào phép tính chênh lệch của logic.

**Bài 3.** Tốc độ góc `π/2 rad/s`. Dãy vị trí là `(15,20)`, `(10,25)`, `(5,20)`, `(10,15)`, `(15,20)`. Y nhãn lần lượt `8,10,8,6,8`. Tại `t=3`, gọi trực tiếp công thức với thời gian đó cho `(10,15)` và `6`; không cần cộng bù các lần vẽ đã thiếu. Với node con, độ lệch trang trí có thể cộng vào biến đổi trình bày của parent; collider và vị trí luật của vật chính vẫn giữ quỹ đạo của chúng. Gán Y trang trí vào vị trí nguồn có thể thay đổi luật chạm hoặc khoảng cách mà bạn không chủ ý.

**Bài 4.** Quay local offset `(2, 0)` thêm `90°` cho `(0, 2)`, rồi cộng vị trí parent, được đèn ở world `(10, 22)`. Camera biến con trỏ A thành `(14, 22)`, nên độ dời world là `(4, 0)` và góc mong muốn là `0°`. Góc ban đầu trong world là `90° − 100° = −10°`; không được lấy `−100°` như thể nó đã là world heading.

| Bước | Đèn world | Điểm ngắm world | `hasDirection` | World heading sau bước | Local heading | Local rotation hình hướng lên |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| A | `(10, 22)` | `(14, 22)` | true | `−5°` | `−95°` | `−5°` |
| B | `(10, 22)` | `(10, 22)` | false | `−5°` | `−95°` | `−5°` |

A chỉ được quay thêm `20 × 0,25 = 5°` về phía đích. Local heading sau A là `−5° − 90° = −95°`. Bù artwork sau khi đổi về local: `visualLocal = −95° − (−90°) = −5°`. Có thể đối chiếu hướng nét vẽ trong world: `90° + (−5°) + (−90°) = −5°`, đúng góc logic đã đạt.

B không xác định hướng mới vì điểm ngắm trùng tâm. Giữ hình ở góc cũ nhưng không xác nhận hành vi đòi một hướng mới hợp lệ. Khi đổi artwork sang hướng phải, chỉ đặt `artForward=0°`; world/local heading không đổi, còn local rotation trình bày thành `−95°`. Không sửa camera hoặc giới hạn quay để bù asset.

Ba ca kiểm tra tối thiểu: (1) con trỏ A cho đúng world `(14,22)` và chỉ quay `5°`, không nhảy tới đích; (2) con trỏ B cho cờ false mà không đổi góc; (3) thay artwork cho hướng nhìn world không đổi. Thử thêm `dt=0` phải giữ heading `−10°` ở đầu bước A. Công thức cộng/trừ góc parent ở đây chỉ hợp lệ theo giả định scale đơn vị, không phản chiếu của đề; đừng mở rộng nguyên xi sang hierarchy scale âm hoặc không đều.

</details>

## Câu hỏi tự kiểm tra

Trước khi ghép vào engine, hãy thử trả lời:

1. Vì sao một góc dương có thể trông là quay thuận chiều kim đồng hồ trong 2D dù bạn học đường tròn lượng giác quay ngược chiều?
2. Tại sao đổi sprite từ hướng phải sang hướng lên không nên buộc sửa cách tính vector vận tốc?
3. Khi điểm ngắm trùng tâm đối tượng, giữ góc cũ có đồng nghĩa điểm ngắm vẫn xác định một hướng hợp lệ không?
4. Một vật có bán kính quỹ đạo gấp đôi và cùng `ω` có cùng tốc độ dài không? Điều gì cần đổi nếu muốn giữ tốc độ dài?
5. Tại sao dùng `dt` vẫn chưa chứng minh một bước quay lớn cho kết quả giống nhiều bước nhỏ khi mục tiêu liên tục đổi vị trí?
6. Vì sao lưu góc đã wrap trong `[-π, π)` là đủ cho hướng hiện tại nhưng không đủ để đếm số vòng quay của bánh xe?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Màn hình đang diễn giải thành phần Y dương xuống dưới. Hàm lượng giác vẫn trả cùng cặp thành phần, nhưng ánh xạ thành phần sang hình ảnh có chiều Y ngược với hệ toán học thông thường.
2. Hướng vẽ là đặc tính của lớp trình bày. Nếu luật vẫn đo heading từ trục X dương, chỉ cập nhật `artForward`; sửa cả vận tốc sẽ biến một thay đổi asset thành một thay đổi gameplay.
3. Không. Góc cũ chỉ là trạng thái dự phòng để hình ổn định. Cờ thiếu hướng vẫn cần được luật đọc trước mọi hành vi đòi hướng mới.
4. Không. Tốc độ dài bằng `R|ω|` nên tăng gấp đôi. Muốn giữ tốc độ dài khi tăng R gấp đôi, giảm `|ω|` còn một nửa, tương ứng chu kỳ tăng gấp đôi khi chiều quay giữ nguyên.
5. `dt` đổi tốc độ thành ngân sách quay nhưng không tái tạo các vị trí mục tiêu chưa lấy mẫu. Một bước nhìn đích cuối khoảng thời gian; nhiều bước có thể nhìn các đích trung gian và đổi hướng quay. Chỉ so sánh tương đương khi đã chốt cùng mô hình mục tiêu, cách lấy mẫu và tích phân; không dùng kết quả fixture thưa làm bằng chứng theo dõi liên tục.
6. Wrap làm mất lịch sử các vòng: `10°`, `370°` và `−350°` cho cùng hướng đã chuẩn hóa. Nếu số vòng ảnh hưởng quãng đường hay đồng hồ của game, cần một biến tích lũy riêng hoặc trạng thái số vòng cộng góc trong vòng; không thể khôi phục thông tin đã bỏ từ heading hiện tại.

</details>

## Checklist nghiệm thu lượng giác trong game

- [ ] Ghi rõ X/Y, chiều dương, góc 0 và khoảng chuẩn hóa dùng cho mọi ca thử.
- [ ] Đổi độ sang radian đúng một lần tại ranh giới cấu hình, kiểm tra ít nhất bốn hướng chính.
- [ ] Tính `Q − P` từ hai điểm cùng không gian; kiểm tra camera thay đổi không làm sai world heading.
- [ ] Phân biệt heading, vận tốc và góc mong muốn; không đổi luật chuyển động khi chỉ đổi artwork.
- [ ] Có chính sách cho độ dời bằng hoặc dưới ngưỡng khoảng cách và kiểm tra cờ thiếu hướng ở nơi dùng.
- [ ] Chênh lệch qua `±π` dùng cung ngắn, đồng thời có quyết định xác định cho hòa nửa vòng.
- [ ] Giới hạn quay kiểm tra được theo `rad/s × s`, không vượt đích và giữ hướng khi `dt=0`.
- [ ] Quay quanh pivot bằng trừ–quay–cộng; kiểm tra giữ độ dài và quay ngược về vị trí ban đầu.
- [ ] Đổi world heading sang local rồi mới bù `artForward`, chỉ dùng phép trừ góc khi hierarchy thỏa giả định.
- [ ] Quỹ đạo và dao động dùng tâm/đường cơ sở ổn định cùng một đồng hồ đã chốt, có thử pause và bỏ khung vẽ.
- [ ] So sánh lượng giác bằng dung sai theo đại lượng; giữ số chưa làm tròn trong luật và ghi giới hạn miền dữ liệu.

## Ghi nhớ

Ghi nhớ ba câu hỏi mỗi khi một góc sai: **đang ở không gian nào, dùng đơn vị gì, và đang quay cái gì quanh điểm nào?** Sau đó mới kiểm tra dấu hoặc thêm offset. Một nền tảng đúng giúp cùng công thức phục vụ chuyển động, chỉ hướng, quỹ đạo và hiệu ứng mà không biến chúng thành các bản vá riêng lẻ.

## Tài liệu tham khảo

- [MDN — Math.atan2()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/atan2): tra thứ tự đối số, đơn vị kết quả, góc phần tư và các giá trị biên của JavaScript; chính sách giữ hướng khi độ dời gần 0 trong bài là lựa chọn gameplay riêng.
- [MDN — Math.sin()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/sin): tra đầu vào radian và miền kết quả của sin để đọc công thức hướng, quỹ đạo và dao động.
- [Godot Engine — Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html): đối chiếu hệ trục 2D Y xuống và cách biểu diễn vector trong phát triển game.
- [Godot Engine — Vector2](https://docs.godotengine.org/en/stable/classes/class_vector2.html): tra các phép `angle`, `from_angle` và `rotated` khi chuyển hợp đồng toán học sang API engine; luôn kiểm tra quy ước và loại không gian của dữ liệu đang dùng.
