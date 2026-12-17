# Vector vị trí, hướng, vận tốc và gia tốc

> **Trọng tâm bài học:** phân biệt vị trí, hướng, vận tốc và gia tốc bằng vai trò, đơn vị và cách thay đổi theo thời gian. **Nguyên tắc cốt lõi:** giữ đúng không gian và thời điểm của từng đại lượng, rồi chọn công thức cập nhật theo giả định đã công bố; các biến cùng có hai thành phần số không vì thế mà được dùng thay cho nhau.

## Mục tiêu học tập

- Phân biệt điểm, vector vị trí, độ dời, hướng, vận tốc và gia tốc bằng ý nghĩa và đơn vị.
- Tính hướng từ hai vị trí mà không nhầm gốc tọa độ hoặc chiều phép trừ.
- Giải thích vì sao gia tốc bằng không không đồng nghĩa với nhân vật đứng yên.
- Cập nhật chuyển động khi gia tốc không đổi trong một khoảng thời gian và nhận diện giả định của công thức.
- Kiểm tra chuyển động theo hai trục, đầu vào đường chéo và thời điểm đổi hướng bằng số liệu cụ thể.

Một nhân vật có thể đang ở bên phải màn hình nhưng di chuyển sang trái; người chơi có thể đang giữ phím phải trong khi nhân vật vẫn trôi sang trái. Hai tình huống này không mâu thuẫn: **vị trí, hướng đầu vào, vận tốc và gia tốc trả lời những câu hỏi khác nhau**. Nếu dùng chung một biến `direction` cho tất cả, việc điều chỉnh cảm giác điều khiển, giải thích quán tính và kiểm tra chuyển động sẽ nhanh chóng trở nên khó khăn.

Bài học dùng một mặt phẳng 2D với trục X dương sang phải, Y dương hướng lên. Khoảng cách đo bằng mét và thời gian đo bằng giây. Các số liệu, luật và nguyên mẫu “Xe giao đèn” là ví dụ dạy học tự xây dựng. Đây là mô hình động học không có va chạm, không phải mô phỏng vật lý đầy đủ hoặc thông số cân bằng đã được thử với người chơi.

## 1. Chốt ý nghĩa trước khi chọn kiểu `Vector2`

Một kiểu dữ liệu chứa hai số chỉ nói được hình dạng dữ liệu. Nó chưa nói được đó là vị trí, vận tốc hay đầu vào cần analog. Hai biến cùng kiểu vẫn có thể không được cộng trực tiếp.

| Đại lượng | Ký hiệu | Câu hỏi được trả lời | Đơn vị trong bài |
| --- | --- | --- | --- |
| Vị trí | `p` | Vật ở đâu so với một gốc tọa độ? | m |
| Độ dời | `Δp` | Vị trí sau lệch vị trí trước bao nhiêu và theo chiều nào? | m |
| Hướng đơn vị | `d` | Theo hướng nào, chưa chỉ tốc độ hoặc khoảng cách? | Không có đơn vị chiều dài |
| Vận tốc | `v` | Vị trí đang thay đổi như thế nào theo thời gian? | m/s |
| Gia tốc | `a` | Vận tốc đang thay đổi như thế nào theo thời gian? | m/s² |
| Đầu vào điều khiển | `u` | Người chơi đang yêu cầu gì trong hợp đồng điều khiển? | Tùy hợp đồng; ở ví dụ là không thứ nguyên |

Ví dụ `p = (8, 2)` m và `v = (-3, 0)` m/s có nghĩa vật ở bên phải gốc tọa độ nhưng đang đi sang trái với tốc độ 3 m/s. Dấu của vị trí không quyết định dấu của vận tốc.

Quy ước hệ trục phải đi cùng dữ liệu. Nếu renderer 2D có Y dương đi xuống, không đổi dấu gia tốc chỉ vì công thức toán trong bài dùng Y hướng lên. Hãy quyết định chuyển hệ trục ở đâu và giữ nó nhất quán. Tương tự, vị trí local của một vật trong cảnh và vị trí world của một mục tiêu không được trừ trực tiếp trước khi đưa về cùng không gian.

**Kiểm tra đơn vị là một công cụ tìm lỗi:**

- `p + v` là cộng mét với mét/giây, chưa có nghĩa như một vị trí mới.
- `p + v * dt` có đơn vị mét, hợp lệ để biểu diễn một vị trí.
- `v + a * dt` có đơn vị mét/giây, hợp lệ để biểu diễn một vận tốc.
- `p + a * dt` vẫn sai đơn vị dù chương trình không báo lỗi kiểu dữ liệu.

Các thành phần X và Y phải dùng cùng quy ước. Một vector `(5, 3)` không được hiểu thành “X theo mét, Y theo pixel” rồi đưa vào công thức độ dài.

## 2. Vị trí và độ dời: cùng đơn vị nhưng khác vai trò

### 2.1. Vector vị trí phụ thuộc gốc tọa độ

Cho hai điểm `A = (2, 1)` m và `B = (5, 5)` m. Vector từ gốc O đến A là vector vị trí của A. Đổi gốc tọa độ có thể đổi các con số vị trí, dù vật không di chuyển trong thế giới.

Vector từ A đến B là:

\[
\Delta p = p_B - p_A = (5-2,\;5-1) = (3,4)\;\text{m}
\]

Độ dời này không yêu cầu vật thật sự đi theo đoạn thẳng nối A với B. Nó chỉ so sánh điểm đầu và điểm cuối. Nếu vật đi vòng, tổng chiều dài đường đi lớn hơn độ dài độ dời; nếu quay về điểm xuất phát, độ dời bằng không dù vật đã di chuyển.

Ví dụ đi 3 m sang phải rồi 3 m sang trái:

- Quãng đường đã đi: 6 m.
- Độ dời: `(0, 0)` m.
- Vận tốc trung bình trên toàn hành trình: bằng không nếu tổng thời gian khác không.
- Tốc độ trung bình: không bằng không vì quãng đường đã đi là 6 m.

### 2.2. Những phép toán nào có ý nghĩa?

| Phép toán | Ý nghĩa |
| --- | --- |
| `điểm B - điểm A` | Vector độ dời từ A tới B |
| `điểm A + độ dời` | Điểm đến sau khi dịch A |
| `độ dời 1 + độ dời 2` | Tổng hai dịch chuyển liên tiếp trong cùng hệ trục |
| `(A + B) / 2` | Trung điểm, khi A và B cùng hệ tọa độ |
| `A + B` rồi dùng ngay như một điểm đích | Thường không đúng ý định; kết quả phụ thuộc gốc tọa độ |

Việc một API dùng `Vector2` cho cả điểm và vector không xóa đi các quy tắc này. Trong mã, tên `worldPosition`, `targetOffset` và `velocityMetersPerSecond` thường giúp người đọc kiểm tra ý nghĩa nhanh hơn tên `vec1`, `vec2`, `move`.

## 3. Hướng không phải khoảng cách và không nhất thiết là hướng đang chuyển động

### 3.1. Tách hướng khỏi độ lớn

Từ A đến B ở ví dụ trên, độ dời là `(3,4)` m. Độ dài của nó là:

\[
\|\Delta p\| = \sqrt{3^2+4^2}=5\;\text{m}
\]

Hướng đơn vị tương ứng:

\[
d = \frac{\Delta p}{\|\Delta p\|} = (0{,}6,0{,}8)
\]

Vector `d` có độ dài 1. Muốn một độ dời dài 2 m theo hướng đó, dùng `d * 2`. Muốn vận tốc có tốc độ 2 m/s theo hướng đó, dùng `d * 2 m/s`. Cùng hai thành phần số nhưng các phép nhân tạo đại lượng có ý nghĩa khác nhau.

Một số tài liệu hoặc API gọi mọi vector chỉ chiều là “direction” dù nó chưa được chuẩn hóa. Vì vậy, khi một hàm nhận `direction`, hãy đọc hợp đồng: nó yêu cầu hướng đơn vị, độ dời tới mục tiêu hay giá trị đầu vào analog?

### 3.2. Vector không không có hướng đơn vị

Nếu A và B trùng nhau thì `B - A = (0,0)`. Không được chia cho độ dài bằng không. Tình huống này cần một quyết định có ý nghĩa gameplay:

- Hàm hỏi hướng tới mục tiêu có thể trả `null` để báo không còn hướng cần đi.
- Một bộ điều khiển có thể giữ hướng nhìn cuối cùng dù vận tốc bằng không.
- Đầu vào không nhấn phím có thể tạo gia tốc bằng không.

Ba quyết định trên không thay thế nhau. Trả `(1,0)` mặc định trong mọi tình huống sẽ làm vật tự quay hoặc tăng tốc sang phải khi đã tới đích.

Với số thực, có thể coi vector có độ dài dưới một ngưỡng nhỏ là không đủ để xác định hướng. Ngưỡng đó phải phù hợp đơn vị và quy mô. Trong ví dụ mã, ngưỡng `1e-9` m/s chỉ dùng để trình bày hướng của vận tốc trong một thế giới nhỏ; nó không phải giá trị deadzone tiêu chuẩn cho mọi tay cầm.

### 3.3. Giữ thông tin độ mạnh của cần analog

Hai phím phải và lên cùng được nhấn có thể tạo `u = (1,1)`, độ dài khoảng 1,414. Nếu nhân thẳng với gia tốc tối đa, người chơi tăng tốc đường chéo mạnh hơn tăng tốc theo một trục.

Một chính sách điều khiển thường dùng là **giới hạn độ dài đầu vào không vượt quá 1**:

- `(1,0)` giữ nguyên.
- `(1,1)` đổi thành `(1/√2,1/√2)`.
- `(0.2,0)` giữ nguyên 0,2, không đổi thành `(1,0)`.
- `(0,0)` giữ nguyên và không cần tính hướng.

Chuẩn hóa mọi đầu vào khác không sẽ xóa độ mạnh analog: một cú đẩy nhẹ cũng trở thành lực điều khiển tối đa. Ngược lại, giữ nguyên đường chéo của bàn phím mà không có chủ đích là thay đổi độ lớn, không chỉ thay đổi hướng.

## 4. Vận tốc trả lời “vị trí thay đổi ra sao”

### 4.1. Vận tốc trung bình và vận tốc tức thời

Trong khoảng thời gian từ `t₀` đến `t₁`, với `Δt = t₁ - t₀ > 0`:

\[
v_{tb}=\frac{p(t_1)-p(t_0)}{\Delta t}
\]

Nếu vật đi từ `(2,1)` m tới `(5,5)` m trong 2 s thì vận tốc trung bình là `(1.5,2)` m/s. Độ lớn của vector này là 2,5 m/s. Không thể từ đó kết luận vận tốc tại mọi thời điểm đều là `(1.5,2)`: vật có thể đã tăng tốc, đổi hướng hoặc tạm dừng.

Vận tốc tức thời được mô tả bằng đạo hàm `v = dp/dt`. Trong game, biến `velocity` thường là trạng thái mà mô hình dùng để cập nhật ở bước tiếp theo. Còn lấy chênh lệch hai ảnh chụp vị trí chia cho thời gian chỉ cho một ước lượng trung bình trên khoảng đó. Nếu vật bị teleport, phép chia có thể cho con số rất lớn mà không đại diện cho vận tốc mô phỏng cần giữ sau teleport.

### 4.2. Tốc độ là độ lớn của vận tốc

Với `v = (3,4)` m/s:

- Tốc độ: `|v| = 5` m/s.
- Hướng chuyển động: `(0.6,0.8)`.
- Sau 0,2 s, nếu vận tốc giữ nguyên, độ dời là `(0.6,0.8)` m.

Đừng chuẩn hóa `v` rồi ghi lại vào `velocity` chỉ để hỏi hướng. Làm vậy biến tốc độ 5 thành 1. Hãy tính một giá trị mới cho hướng, giữ nguyên vận tốc nguồn.

Hướng nhìn, hướng đầu vào và hướng chuyển động cũng có thể khác nhau. Trong game trượt trên băng, người chơi giữ phải trong khi vận tốc vẫn sang trái; gia tốc sang phải làm giảm tốc độ trôi trái trước, rồi mới đổi chiều. Đó là kết quả hợp lý của mô hình quán tính, không tự động là lỗi input.

## 5. Gia tốc thay đổi vận tốc, không phải một vị trí đích

Gia tốc trung bình trên một khoảng thời gian:

\[
a_{tb}=\frac{v(t_1)-v(t_0)}{\Delta t}
\]

Gia tốc tức thời là `a = dv/dt`. Với `a = (4,0)` m/s² không đổi, mỗi giây vận tốc X tăng thêm 4 m/s. Sau 0,25 s, thay đổi vận tốc là `(1,0)` m/s.

### 5.1. Đọc dấu và chiều trong một chiều

| Vận tốc X | Gia tốc X | Diễn biến ban đầu |
| --- | --- | --- |
| Dương | Dương | Tốc độ sang phải tăng |
| Dương | Âm | Tốc độ sang phải giảm; nếu giữ đủ lâu thì chuyển sang trái |
| Âm | Dương | Tốc độ sang trái giảm; nếu giữ đủ lâu thì chuyển sang phải |
| Âm | Âm | Tốc độ sang trái tăng |
| Khác không | Bằng không | Giữ vận tốc, nếu mô hình không có lực hoặc ràng buộc khác |
| Bằng không | Khác không | Bắt đầu thay đổi vận tốc theo gia tốc |

“Gia tốc âm” chỉ nói thành phần theo trục âm. Nó không luôn có nghĩa “chậm dần”. Cần xét vận tốc đang theo chiều nào. Trong 2D/3D, một phần gia tốc có thể làm đổi hướng chuyển động, phần khác làm đổi tốc độ; không thể kết luận từ dấu của riêng `a.x`.

Ví dụ ban đầu `v = (3,0)` m/s, gia tốc `(0,4)` m/s² giữ trong 0,5 s thì vận tốc cuối là `(3,2)` m/s. Hướng đã đổi và tốc độ cuối là `√13` m/s. Gia tốc lúc đầu vuông góc vận tốc không có nghĩa toàn bộ khoảng sau đó giữ tốc độ: ở ví dụ này gia tốc giữ theo trục Y của thế giới, không liên tục quay để giữ vuông góc với vận tốc mới.

### 5.2. Buông điều khiển không mặc nhiên là phanh

Nếu bản đồ điều khiển là `a = u * aMax`, buông phím cho `u = 0`, do đó gia tốc điều khiển bằng không. Trong thế giới không ma sát, vật tiếp tục trôi. Muốn buông phím làm vật chậm lại, phải thêm một luật khác, chẳng hạn lực cản hoặc gia tốc hãm. Luật đó cần thông số, giới hạn khi đi qua vận tốc không và cách cập nhật theo thời gian rõ ràng.

Cũng cần phân biệt **chọn vận tốc trực tiếp** và **điều khiển gia tốc**:

- `v = input * maxSpeed`: đầu vào đặt vận tốc theo một luật gần như tức thời.
- `a = input * maxAcceleration`, rồi cập nhật `v`: đầu vào thay đổi vận tốc theo thời gian.

Cả hai có thể phù hợp cho game khác nhau. Ghép chúng tùy tiện trong cùng một update thường khiến luật gia tốc không còn tác dụng vì dòng gán vận tốc phía sau đã ghi đè nó.

## 6. Từ công thức liên tục đến một bước mô phỏng

### 6.1. Trường hợp gia tốc không đổi trong bước

Cho vị trí đầu bước `p₀`, vận tốc đầu bước `v₀`, gia tốc `a` giữ nguyên trong khoảng `dt`:

\[
v_1=v_0+a\,dt
\]

\[
p_1=p_0+v_0\,dt+\tfrac12 a\,dt^2
\]

Công thức áp dụng cho từng thành phần. Ví dụ `p₀=(1,2)` m, `v₀=(2,-1)` m/s, `a=(0,4)` m/s², `dt=0.5` s:

- `v₁ = (2,1)` m/s.
- `p₁ = (1,2) + (1,-0.5) + (0,0.5) = (2,2)` m.

Ở bước tính vị trí này phải dùng `v₀`, không thay bằng `v₁` rồi vẫn cộng thêm `0.5*a*dt²`. Nếu gia tốc phụ thuộc vị trí, vận tốc hoặc thay đổi ngay giữa bước, điều kiện “không đổi trong bước” không còn đúng trên toàn khoảng. Khi biết chính xác thời điểm đổi, có thể chia bước tại thời điểm đó; với hệ động lực tổng quát cần chọn phương pháp tích phân phù hợp.

### 6.2. Thứ tự Euler tạo ra các mô hình xấp xỉ khác nhau

Hai mẫu thường gặp:

```text
Euler tường minh:
    p_mới = p_cũ + v_cũ * dt
    v_mới = v_cũ + a * dt

Euler bán ẩn:
    v_mới = v_cũ + a * dt
    p_mới = p_cũ + v_mới * dt
```

Cả hai khác công thức chính xác cho gia tốc không đổi ở trên. Với `p₀=0`, `v₀=0`, `a=4`, chạy 10 bước `dt=0.1` s:

| Cách cập nhật | Vị trí sau 1 s | Vận tốc sau 1 s |
| --- | --- | --- |
| Công thức gia tốc không đổi | 2 m | 4 m/s |
| Euler tường minh | 1,8 m | 4 m/s |
| Euler bán ẩn | 2,2 m | 4 m/s |

Đây không phải lý do sửa kết quả bằng một hằng số cộng thêm. Trước hết phải nhận diện mình đang dùng phương pháp nào và mức sai số có chấp nhận được không. Một phương pháp phù hợp cho một bài thử không tự động là lựa chọn tốt nhất cho mọi hệ va chạm, lò xo hoặc ràng buộc.

### 6.3. Một đường đi dữ liệu rõ ràng

```mermaid
flowchart LR
    U["Đầu vào đã ánh xạ"] --> C["Giới hạn độ lớn và chốt hệ trục"]
    C --> A["Tính gia tốc cho khoảng mô phỏng"]
    S["Vị trí và vận tốc đầu bước"] --> I["Tích phân theo dt tính bằng giây"]
    A --> I
    I --> N["Vị trí và vận tốc cuối bước"]
    N --> L["Luật vùng, va chạm hoặc điều kiện tương tác"]
    L --> V["Hình ảnh và phản hồi đọc kết quả"]
    N --> S
```

Sơ đồ phân tách việc tính chuyển động và cách trình bày. Nếu engine đã sở hữu mô phỏng vật lý, bước tích phân có thể thuộc engine thay vì đoạn mã gameplay của bạn. Không đồng thời tự đổi vị trí rồi lại yêu cầu rigid body tích phân cùng vận tốc cho cùng một khoảng thời gian.

## 7. Ví dụ hoàn chỉnh: phòng thử động học “Xe giao đèn”

### 7.1. Mục đích và hợp đồng

Ta cần một bài thử dòng lệnh để phân biệt tăng tốc, thả trôi và phanh. Xe ở mặt phẳng trống, không có va chạm, trọng lực, ma sát, giới hạn tốc độ hoặc đích tự hút. Đầu vào `(x,y)` có mỗi thành phần trong `[-1,1]`; độ dài vượt 1 bị giới hạn. Gia tốc tối đa do đầu vào tạo ra là 4 m/s².

Mô phỏng lấy bước cố định `h=0.05` s. Trong từng bước, gia tốc từ đầu vào được coi là hằng số. Công thức ở mục 6.1 được dùng, không trộn với Euler. Hàm bước từ chối `dt<0`, `dt>0.1`, số không hữu hạn và dữ liệu sai hình dạng; `dt=0` là bước hợp lệ không thay đổi trạng thái. Ngưỡng `0.1` s là hợp đồng của bài thử, không phải chuẩn cố định cho mọi game.

Kịch bản chính:

1. Bắt đầu tại `(0,0)`, vận tốc `(0,0)`.
2. Giữ phải 20 tick: tăng tốc trong 1 s.
3. Buông điều khiển 10 tick: trôi trong 0,5 s.
4. Giữ trái 20 tick: phanh trong 1 s, vừa đủ về vận tốc không theo kịch bản này.
5. Chạy một bài thử độc lập giữ chéo phải/lên để kiểm tra độ lớn gia tốc.

### 7.2. Mã tự chứa

Lưu đúng khối mã sau thành `xe-giao-den.cjs` và chạy `node xe-giao-den.cjs`. Mã dùng thư viện chuẩn Node.js, không cần cài gói. Đây là mã cho người học lưu và chạy, không yêu cầu thêm tệp vào kho nội dung của module.

```javascript
"use strict";
const assert = require("node:assert/strict");

const STEP_SECONDS = 0.05;
const MAX_STEP_SECONDS = 0.1;
const MAX_ACCELERATION = 4; // m/s²
const DIRECTION_EPSILON = 1e-9;

function finite(value, name) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new TypeError(`${name} phải là số hữu hạn`);
  }
  return value;
}

function vector(x, y) {
  return { x: finite(x, "x"), y: finite(y, "y") };
}

function checkVector(value, name) {
  if (value === null || typeof value !== "object") {
    throw new TypeError(`${name} phải có x và y`);
  }
  finite(value.x, `${name}.x`);
  finite(value.y, `${name}.y`);
}

function add(a, b) {
  return vector(a.x + b.x, a.y + b.y);
}

function scale(a, factor) {
  return vector(a.x * factor, a.y * factor);
}

function magnitude(a) {
  return finite(Math.hypot(a.x, a.y), "độ lớn");
}

function directionOrNull(a) {
  checkVector(a, "vector cần tìm hướng");
  const size = magnitude(a);
  return size <= DIRECTION_EPSILON ? null : scale(a, 1 / size);
}

function accelerationFromInput(input) {
  checkVector(input, "đầu vào");
  if (Math.abs(input.x) > 1 || Math.abs(input.y) > 1) {
    throw new RangeError("Mỗi thành phần đầu vào phải trong [-1, 1]");
  }
  const size = magnitude(input);
  // Chỉ giới hạn đường chéo; không làm mất cường độ analog nhỏ.
  const limited = size > 1 ? scale(input, 1 / size) : vector(input.x, input.y);
  return scale(limited, MAX_ACCELERATION);
}

function initialState() {
  return { position: vector(0, 0), velocity: vector(0, 0), time: 0 };
}

function integrate(state, acceleration, dt) {
  if (state === null || typeof state !== "object") {
    throw new TypeError("Thiếu trạng thái");
  }
  checkVector(state.position, "vị trí");
  checkVector(state.velocity, "vận tốc");
  checkVector(acceleration, "gia tốc");
  finite(state.time, "thời gian");
  finite(dt, "dt");
  if (state.time < 0 || dt < 0 || dt > MAX_STEP_SECONDS) {
    throw new RangeError("Thời gian âm hoặc bước quá lớn");
  }
  const oldVelocity = state.velocity;
  const displacement = add(
    scale(oldVelocity, dt),
    scale(acceleration, 0.5 * dt * dt)
  );
  return {
    position: add(state.position, displacement),
    velocity: add(oldVelocity, scale(acceleration, dt)),
    time: finite(state.time + dt, "thời gian mới")
  };
}

function advanceTicks(state, input, ticks) {
  if (!Number.isInteger(ticks) || ticks < 0 || ticks > 200) {
    throw new RangeError("Số tick phải là số nguyên trong [0, 200]");
  }
  const acceleration = accelerationFromInput(input);
  let result = state;
  for (let i = 0; i < ticks; i += 1) {
    result = integrate(result, acceleration, STEP_SECONDS);
  }
  return result;
}

function close(actual, expected, name) {
  assert.ok(Math.abs(actual - expected) <= 1e-9,
    `${name}: nhận ${actual}, cần ${expected}`);
}

function row(label, state) {
  const round = x => Number(x.toFixed(6));
  return {
    phase: label,
    t: round(state.time),
    px: round(state.position.x),
    py: round(state.position.y),
    vx: round(state.velocity.x),
    vy: round(state.velocity.y),
    speed: round(magnitude(state.velocity))
  };
}

const start = initialState();
const accelerated = advanceTicks(start, vector(1, 0), 20);
const coasting = advanceTicks(accelerated, vector(0, 0), 10);
const stopped = advanceTicks(coasting, vector(-1, 0), 20);

close(accelerated.position.x, 2, "vị trí sau tăng tốc");
close(accelerated.velocity.x, 4, "vận tốc sau tăng tốc");
close(coasting.position.x, 4, "vị trí sau thả trôi");
close(coasting.velocity.x, 4, "buông điều khiển không tự dừng");
close(stopped.position.x, 6, "vị trí sau phanh");
close(stopped.velocity.x, 0, "vận tốc sau phanh");
assert.equal(directionOrNull(stopped.velocity), null);
assert.deepEqual(start, initialState(), "Không sửa trạng thái nguồn");

const diagonal = advanceTicks(initialState(), vector(1, 1), 20);
close(magnitude(diagonal.velocity), 4, "tốc độ sau tăng tốc chéo");
close(magnitude(diagonal.position), 2, "độ dời khi tăng tốc chéo");
close(magnitude(accelerationFromInput(vector(0.25, 0))), 1, "giữ độ mạnh analog");

const reversed = advanceTicks(stopped, vector(-1, 0), 5);
close(reversed.velocity.x, -1, "giữ phanh tiếp sẽ đi ngược");
close(reversed.position.x, 5.875, "vị trí sau khi đi ngược");
assert.deepEqual(integrate(start, vector(4, 0), 0), start);
assert.throws(() => integrate(start, vector(4, 0), -0.1), RangeError);
assert.throws(() => integrate(start, vector(4, 0), 0.5), RangeError);
assert.throws(() => accelerationFromInput(vector(2, 0)), RangeError);
assert.throws(() => accelerationFromInput({ x: NaN, y: 0 }), TypeError);

console.table([
  row("bắt đầu", start),
  row("sau tăng tốc", accelerated),
  row("sau thả trôi", coasting),
  row("sau phanh", stopped),
  row("chéo, thử độc lập", diagonal)
]);
console.log("PASS: vị trí, hướng, vận tốc, gia tốc và ca biên");
```

### 7.3. Kết quả cần đọc được

Bỏ qua khác biệt rất nhỏ do số thực và cách kẻ bảng của terminal:

| Mốc | t (s) | Vị trí (m) | Vận tốc (m/s) | Tốc độ (m/s) |
| --- | --- | --- | --- | --- |
| Bắt đầu | 0 | `(0,0)` | `(0,0)` | 0 |
| Sau tăng tốc | 1 | `(2,0)` | `(4,0)` | 4 |
| Sau thả trôi | 1,5 | `(4,0)` | `(4,0)` | 4 |
| Sau phanh | 2,5 | `(6,0)` | `(0,0)` | Gần 0 trong sai số số thực |
| Chéo, thử độc lập | 1 | X và Y đều khoảng 1,414214 | X và Y đều khoảng 2,828427 | 4 |

Ở đoạn phanh, `a=(-4,0)` m/s² nhưng vận tốc vẫn dương trước lúc dừng. Không có mâu thuẫn: xe đang giảm chuyển động sang phải. Giữ cùng đầu vào thêm 0,25 s tạo vận tốc `(-1,0)` m/s, nghĩa là xe bắt đầu đi sang trái. Mã kiểm tra trường hợp này để phân biệt một gia tốc có hướng cố định với một luật “phanh về không rồi giữ lại”.

### 7.4. Vì sao chọn cách thiết kế này?

1. **Tách đầu vào và gia tốc:** `accelerationFromInput` làm rõ ý nghĩa của analog, còn `integrate` không cần biết bàn phím hay tay cầm. Vì vậy lỗi đường chéo có thể được kiểm tra độc lập với lỗi cập nhật vị trí.
2. **Giữ vị trí và vận tốc là hai trạng thái riêng:** buông điều khiển chỉ đổi gia tốc, không xóa lịch sử chuyển động. Ta giải thích được quán tính và chuyển chiều mà không dựa vào một biến hướng chung.
3. **Chọn công thức theo giả định rõ:** mỗi đoạn đầu vào cho gia tốc hằng; công thức vị trí dùng vận tốc đầu bước. Đây là cách đối chiếu toán học thuận lợi cho bài học, không phải một lời khuyên bỏ hệ vật lý của engine.
4. **Không tự thêm lực cản hoặc trần tốc độ:** nếu có các luật đó, phải nêu thời điểm áp dụng và ảnh hưởng tới đường đi. Nguyên mẫu chỉ giải một câu hỏi nhỏ, không giả vờ là bộ điều khiển hoàn chỉnh.
5. **Trả về trạng thái mới và kiểm tra số hữu hạn:** đầu vào không hợp lệ bị từ chối trước khi có kết quả. Việc không sửa trạng thái nguồn giúp ghi dấu vết và chạy lại cùng kịch bản để đối chiếu.

Trường hợp biên không được bỏ qua là trạng thái đã dừng. Hướng vận tốc lúc này không tồn tại; không dùng kết quả chuẩn hóa để xoay hình ảnh. Nếu hình xe cần tiếp tục nhìn sang phải, renderer nên giữ một `facing` riêng theo chính sách thiết kế, không lấy hướng mặc định từ vector không.

## 8. Ghép vào vòng lặp và engine mà không đổi nghĩa các đại lượng

### 8.1. Đổi thời gian về giây ở ranh giới

Timestamp trình duyệt thường được tính bằng mili giây; biến `dt` của mô hình này là giây. Chênh lệch 16 ms phải thành `0.016` s trước khi nhân với m/s hoặc m/s². Tên `elapsedMs`, `stepSeconds` là một cách làm lộ ranh giới chuyển đổi.

Một callback vẽ không phải một giây hoặc một tick cố định. Nếu mỗi callback đều `position += velocity` thì tốc độ sẽ phụ thuộc số lần gọi. Nếu đưa `velocity*dt` cho một API vốn đã nhân `dt` bên trong, vật lại chậm đi do bị nhân thời gian hai lần. Phải đọc hợp đồng của chính API được gọi, không suy từ tên hàm.

Đối với nguyên mẫu ở mục 7, `advanceTicks` chỉ tiến mô phỏng bằng số tick xác định. Nó không đọc đồng hồ thật và không có renderer. Một adapter game thật phải tự quyết định cách gom thời gian vào các tick, lấy input cho tick nào, xử lý pause và khoảng gián đoạn. Không gọi `integrate` với 3 s chỉ vì ứng dụng vừa quay lại từ nền: hàm cố ý từ chối bước quá lớn. Việc tạm dừng, mô phỏng bù hay bỏ thời gian nền là quyết định về thời gian game, không phải mẹo chuẩn hóa vector.

### 8.2. Đổi đơn vị khi trình bày, không sửa dữ liệu thế giới

Nếu một mét tương ứng 50 pixel và điểm gốc màn hình là `(100,300)` pixel, trong khi thế giới dùng Y hướng lên:

```text
screenX = 100 + worldX * 50
screenY = 300 - worldY * 50
```

Vị trí world `(2,1)` m được vẽ tại `(200,250)` pixel. Vận tốc `(3,0)` m/s tương ứng chuyển động ngang 150 pixel/s trong renderer này. Không cần đổi tốc độ mô phỏng khi thay màn hình hoặc scale camera; đổi phép ánh xạ trình bày.

Khi camera còn xoay hoặc có nhiều lớp transform, phép ánh xạ phức tạp hơn, nhưng nguyên tắc vẫn vậy: **điểm và vector cần mang đúng không gian, đơn vị và thời điểm**. Đừng trừ world target cho local position rồi chuẩn hóa và cho rằng đã sửa được sự khác biệt hệ tọa độ.

### 8.3. Từ động học sang vật lý có chủ sở hữu rõ ràng

Trong mô hình bài học, gia tốc là lệnh điều khiển trực tiếp, không tính từ khối lượng và lực. Nếu dùng vật thể vật lý, có thể cần cung cấp lực hoặc vận tốc qua API engine thay vì tự tích phân. Khối lượng, ma sát, trọng lực và va chạm sẽ ảnh hưởng kết quả theo cơ chế của engine.

Cần xác định một nơi duy nhất chịu trách nhiệm về vị trí cuối cùng của tick. Nếu gameplay, hoạt ảnh và physics cùng viết transform, việc so sánh `Δp/dt` với `velocity` sẽ khó có ý nghĩa vì đang đo tổng của nhiều nguồn thay đổi. Trước khi “sửa công thức”, hãy tìm tất cả nguồn được phép đổi vị trí và vận tốc.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc suy luận sai | Hệ quả | Cách sửa theo hợp đồng |
| --- | --- | --- |
| Dùng `target` như một hướng rồi nhân tốc độ | Đổi gốc tọa độ làm hướng đi sai | Tính `target - position` trong cùng không gian trước |
| Chuẩn hóa `velocity` ngay trong trạng thái | Mất tốc độ; mọi vector khác không gần như cùng tốc độ 1 | Tính hướng vào biến mới, không ghi đè vận tốc |
| Nhân input `(1,1)` thẳng với gia tốc tối đa dù muốn giới hạn tròn | Tăng tốc chéo mạnh hơn theo trục | Giới hạn độ dài đầu vào không vượt 1 |
| Chuẩn hóa mọi input khác không | Mất mức analog, input rất nhỏ cũng thành tối đa | Chỉ giới hạn đầu vào dài hơn 1; xử lý deadzone riêng nếu cần |
| Buông phím là gán `a=0`, nhưng mong vật dừng ngay | Vật tiếp tục trôi trong mô hình không lực cản | Chọn rõ điều khiển vận tốc tức thời hay thêm luật phanh |
| `a.x<0` luôn được gọi là giảm tốc | Diễn giải sai khi vật đang chạy sang trái | So sánh hướng vận tốc và gia tốc, không xét dấu riêng lẻ |
| Dùng `v_mới` trong công thức có thêm `0.5*a*dt²` | Cộng thừa ảnh hưởng gia tốc | Giữ `v_cũ` cho công thức gia tốc hằng, hoặc chọn hẳn phương pháp khác |
| Chạy update mỗi lần vẽ mà không dùng thời gian | Tốc độ khác nhau trên thiết bị có nhịp vẽ khác | Tách thời gian mô phỏng và kiểm tra đơn vị mỗi lần nhân |

Lỗi “nhân vật đang nhìn phải nhưng chạy trái” không nên được sửa bằng cách ép vận tốc dương ngay lập tức. Trước hết kiểm tra `facing`, `input`, `velocity` và `acceleration` có thực sự được yêu cầu luôn cùng hướng không. Sự khác nhau có thể là điều tạo nên cảm giác trượt hoặc quán tính mong muốn.

## Bài thực hành

### Bài 1. Hai vị trí, hai đại lượng trung bình

Trong hệ tọa độ world của bài, xe bắt đầu ở A `(2,1)` m, đi tới C `(5,1)` m trong 1 s rồi tới B `(5,5)` m trong 2 s tiếp theo. Giả sử mỗi chặng là một đoạn thẳng đi đều.

1. Tính độ dời A→B, tổng quãng đường và hướng đơn vị từ A tới B.
2. Tính vận tốc trung bình và tốc độ trung bình trên cả hành trình.
3. Nêu một lý do không thể dùng hướng A→B làm hướng chuyển động của xe trong mọi thời điểm trên hành trình.

### Bài 2. Phanh chưa chắc đã dừng

Một xe ở `p₀=(10,2)` m, `v₀=(-4,0)` m/s. Gia tốc giữ nguyên là `a=(2,0)` m/s², không có lực cản hoặc giới hạn khác.

1. Tính vị trí và vận tốc tại `t=1` s và `t=2` s bằng công thức gia tốc hằng.
2. Nếu tiếp tục giữ cùng gia tốc tới `t=3` s thì xe đi theo chiều nào? Vị trí bao nhiêu?
3. Vẽ ba mũi tên vận tốc tương ứng và giải thích vì sao “gia tốc dương” không đồng nghĩa với “tăng tốc độ” trong suốt ba giây.

### Bài 3. Chọn đúng luật điều khiển

Dùng đúng mã “Xe giao đèn”, cùng trạng thái bắt đầu `(0,0)`, vận tốc không, gia tốc tối đa 4 m/s². Mỗi trường hợp dưới đây là một lần chạy độc lập:

- A: input `(1,0)` giữ 10 tick.
- B: input `(1,1)` giữ 10 tick.
- C: input `(0.25,0)` giữ 10 tick.
- D: input `(0,0)` giữ 10 tick, nhưng vận tốc ban đầu được đổi thành `(2,0)` m/s.

Tính `p`, `v` và tốc độ cuối cho từng trường hợp. Với B, ghi rõ độ lớn gia tốc sau giới hạn. Sau đó nêu hai sai lệch số liệu có thể dùng để phát hiện: bỏ giới hạn đường chéo và chuẩn hóa cả đầu vào analog nhỏ.

### Bài 4. Bàn giao chuyển động từ mô phỏng sang renderer

Một xe có trạng thái đầu `p=(1,-2)` m, `v=(2,1)` m/s, `time=0`. Dùng đúng mô hình gia tốc của bài: bước 0,05 s, gia tốc tối đa 4 m/s² và không có lực cản. Chạy nối tiếp hai pha:

- Pha A: giữ input `(0,0.5)` trong 10 tick.
- Pha B: từ kết quả A, giữ input `(-0.5,0)` trong 20 tick.

Renderer có gốc world vẽ tại `(100,300)` pixel, tỷ lệ 50 pixel/m, X màn hình sang phải và Y màn hình hướng xuống.

1. Lập bảng sau từng pha gồm `time`, gia tốc, vị trí world, vận tốc world và tốc độ. Không chuẩn hóa vận tốc trong trạng thái.
2. Tính vị trí pixel và vận tốc pixel/giây ở cuối B. Giải thích vì sao phép đổi vận tốc không được cộng gốc `(100,300)`.
3. Sau B, giả sử game quyết định mô phỏng đủ thêm 0,25 s với input không. Một adapter gọi trực tiếp `integrate(state, vector(0,0), 0.25)` có được hợp đồng chấp nhận không? Đề xuất số bước hợp lệ, tính trạng thái cuối và nêu hậu quả nếu chỉ kẹp `dt` xuống 0,1 s rồi bỏ phần còn lại.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Độ dời `(3,4)` m, độ dài 5 m, hướng đơn vị `(0.6,0.8)`. Quãng đường là `3+4=7` m. Tổng thời gian 3 s nên vận tốc trung bình là `(1,4/3)` m/s, có độ lớn `5/3` m/s. Tốc độ trung bình là `7/3` m/s. Ở chặng đầu xe đi theo `(1,0)`, ở chặng sau theo `(0,1)`; hướng nối điểm đầu và cuối không phải hướng của từng chặng. Sự khác nhau giữa độ lớn vận tốc trung bình và tốc độ trung bình xuất hiện vì đường đi gấp khúc.

**Bài 2.** Theo trục X, `v(t)=-4+2t`, `p(t)=10-4t+t²`; Y giữ bằng 2.

| t | Vị trí | Vận tốc | Tốc độ |
| --- | --- | --- | --- |
| 1 s | `(7,2)` m | `(-2,0)` m/s | 2 m/s |
| 2 s | `(6,2)` m | `(0,0)` m/s | 0 |
| 3 s | `(7,2)` m | `(2,0)` m/s | 2 m/s |

Mũi tên vận tốc lần lượt sang trái, không có hướng ở thời điểm dừng, rồi sang phải. Gia tốc sang phải hãm vận tốc trái trong hai giây đầu; sau đó nó tăng tốc độ đi phải. Muốn luật phanh không đổi chiều, cần thêm điều kiện ngừng gia tốc hãm khi vừa đạt vận tốc không, thay vì tiếp tục cùng một vector gia tốc.

**Bài 3.** Mười tick tương ứng 0,5 s. Với khởi đầu đứng yên, `v=a*0.5` và `Δp=0.5*a*0.5²=a*0.125`.

| Ca | Gia tốc | Vị trí cuối | Vận tốc cuối | Tốc độ cuối |
| --- | --- | --- | --- | --- |
| A | `(4,0)` m/s² | `(0.5,0)` m | `(2,0)` m/s | 2 m/s |
| B | `(2√2,2√2)` m/s², độ lớn 4 | `(√2/4,√2/4)` m | `(√2,√2)` m/s | 2 m/s |
| C | `(1,0)` m/s² | `(0.125,0)` m | `(0.5,0)` m/s | 0,5 m/s |
| D | `(0,0)` | `(1,0)` m | `(2,0)` m/s | 2 m/s |

Nếu bỏ giới hạn đường chéo, B có tốc độ cuối `2√2` m/s thay vì 2. Nếu chuẩn hóa mọi đầu vào khác không, C có kết quả như A, làm mất ý nghĩa đẩy cần một phần tư. D cho thấy không có gia tốc không đồng nghĩa với không có độ dời.

**Bài 4.** Hai input có độ lớn 0,5 nên giữ nguyên cường độ, tạo gia tốc tương ứng `(0,2)` và `(-2,0)` m/s². Mỗi pha dùng vận tốc đầu pha trong công thức vị trí.

| Mốc | time (s) | Gia tốc trong pha (m/s²) | Vị trí world (m) | Vận tốc world (m/s) | Tốc độ (m/s) |
| --- | --- | --- | --- | --- | --- |
| Bắt đầu | 0 | Chưa áp dụng | `(1,-2)` | `(2,1)` | `√5` |
| Sau A | 0,5 | `(0,2)` | `(2,-1.25)` | `(2,2)` | `2√2` |
| Sau B | 1,5 | `(-2,0)` | `(3,0.75)` | `(0,2)` | 2 |

Sau A: `Δp=(2,1)*0.5 + (0,2)*0.125 = (1,0.75)` m. Sau B: `Δp=(2,2)*1 + (-2,0)*0.5 = (1,2)` m. Gia tốc hãm thành phần X về không nhưng không xóa thành phần Y.

Ở cuối B, vị trí màn hình là `(100+3*50, 300-0.75*50)=(250,262.5)` pixel. Vận tốc màn hình là `(0*50,-2*50)=(0,-100)` pixel/s. Gốc màn hình chỉ tịnh tiến vị trí; đạo hàm của gốc cố định bằng không nên không được cộng vào vận tốc. Đổi tỷ lệ chỉ ở renderer không được làm vận tốc world thành 100 m/s.

Lời gọi với `dt=0.25` bị từ chối vì vượt 0,1 s. Có thể dùng 5 tick 0,05 s với input `(0,0)` để mô phỏng đủ thời gian mà game đã chọn. Kết quả là `time=1.75`, `p=(3,1.25)` m và `v=(0,2)` m/s, do thả trôi vẫn giữ vận tốc. Vị trí pixel mới là `(250,237.5)`. Nếu chỉ mô phỏng 0,1 s rồi bỏ 0,15 s, kết quả là `time=1.6`, `p=(3,0.95)`; xe thiếu 0,3 m dịch chuyển Y so với yêu cầu mô phỏng đủ. Giới hạn kích thước một bước không tự cấp quyền thay đổi tổng thời gian game. Nếu game chủ đích tạm dừng hoặc bỏ thời gian nền thì đó là một chính sách khác, cần ghi riêng.

</details>

## Câu hỏi tự kiểm tra

1. Khi vị trí X dương nhưng vận tốc X âm, có cần đổi dấu vị trí ngay không? Vì sao?
2. Tại một thời điểm xe đứng yên, có thể có gia tốc khác không không? Hãy nêu trạng thái ở đầu một lần tăng tốc.
3. Vì sao so sánh `Vector2` bằng hai con số vẫn chưa đủ để biết hai đại lượng có thể cộng với nhau?
4. Trong cùng một hệ tọa độ và đơn vị, vận tốc trung bình bằng không có chứng minh vật không di chuyển trong cả khoảng thời gian không?
5. Vì sao một vector vận tốc bằng không không đủ để quyết định hướng nhìn của hình xe? Có nên tự thay nó bằng `(1,0)` trong trạng thái vận tốc không?
6. Nếu một callback vẽ chạy nhanh gấp đôi nhưng bước mô phỏng và tổng thời gian mô phỏng giữ nguyên, có cần nhân đôi vận tốc world để giữ đúng chuyển động không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Vị trí được đo từ gốc, còn vận tốc mô tả chiều biến đổi của vị trí. Vật có thể ở X dương và tiến dần về gốc; chỉ thay vị trí theo phép cập nhật, không ép dấu để trùng vận tốc.
2. **Có.** Chẳng hạn `v=(0,0)` tại đầu bước và `a=(4,0)` m/s². Vận tốc tức thời lúc đầu bằng không nhưng sẽ thay đổi ngay sau đó; đứng yên tại một thời điểm không đồng nghĩa gia tốc bằng không.
3. **Còn phải kiểm tra vai trò, đơn vị, không gian và thời điểm.** Hai vị trí có thể trừ để tạo độ dời; vị trí world không cộng trực tiếp với vận tốc m/s, cũng không trừ vị trí local khi chưa chuyển hệ. Kiểu lưu trữ không chứng minh phép toán có nghĩa.
4. **Không.** Nó chỉ cho biết vị trí đầu và cuối bằng nhau khi khoảng thời gian khác không. Vật có thể đi rồi quay lại, tạo quãng đường và tốc độ trung bình dương nhưng độ dời bằng không.
5. **Vector không không có hướng đơn vị.** Renderer có thể giữ `facing` cuối cùng theo luật hình ảnh, nhưng không được biến vận tốc không thành `(1,0)` m/s chỉ để lấy hướng; làm vậy tự tạo chuyển động mà mô hình không yêu cầu.
6. **Không.** Nhịp vẽ khác nhịp mô phỏng. Renderer đọc hoặc nội suy kết quả; tăng số lần trình bày không tự thay đổi các giá trị m/s. Cần kiểm tra adapter có mô phỏng thừa tick hay nhân `dt` hai lần nếu tốc độ quan sát thay đổi.

</details>

Câu trả lời nên nhắc được gốc tọa độ, vai trò đại lượng, đơn vị và thời điểm. Nếu một phép tính chỉ “đúng vì chạy được”, hãy viết lại hợp đồng của các biến trước khi chỉnh tham số cảm giác.

## Checklist nghiệm thu chuyển động vector

- [ ] Mỗi vị trí và vector được ghi rõ world/local, chiều trục và đơn vị.
- [ ] Hướng tới mục tiêu được tính bằng hai vị trí trong cùng không gian, đúng chiều phép trừ.
- [ ] Hỏi hướng của vận tốc không sửa mất độ lớn vận tốc nguồn.
- [ ] Vector không được xử lý mà không chia cho không hoặc tự tạo vận tốc mặc định.
- [ ] Đầu vào đường chéo bị giới hạn theo chính sách đã chọn; đầu vào analog nhỏ vẫn giữ cường độ.
- [ ] Mỗi phép nhân với thời gian có `dt` tính bằng giây và cho ra đơn vị đúng.
- [ ] Công thức tích phân dùng đúng vận tốc đầu/cuối theo phương pháp, không trộn các công thức.
- [ ] Ca thả trôi, vừa dừng và đổi chiều có trạng thái mong đợi cụ thể để đối chiếu.
- [ ] Đầu vào không hữu hạn, thời gian âm và bước quá lớn bị từ chối mà không sửa trạng thái nguồn.
- [ ] Đổi pixel hoặc tỷ lệ camera chỉ đổi trình bày, không ghi ngược lên dữ liệu world.
- [ ] Nơi sở hữu chuyển động và chính sách pause/chia bước được xác định trước khi ghép với physics hoặc renderer.

## Ghi nhớ

Vị trí cho biết **ở đâu**, hướng cho biết **theo chiều nào**, vận tốc cho biết **vị trí đổi như thế nào theo thời gian**, gia tốc cho biết **vận tốc đổi như thế nào theo thời gian**. Chúng có thể cùng biểu diễn bằng một kiểu vector nhưng không cùng vai trò hoặc đơn vị.

Một mô hình chuyển động dễ kiểm tra giữ được ba điều: quy ước không gian rõ, công thức phù hợp giả định thời gian và một nơi sở hữu thay đổi trạng thái. Khi ba điều này đã rõ, việc điều chỉnh điều khiển, vật lý và phản hồi mới có căn cứ để giải thích và so sánh.

## Tài liệu tham khảo

- [Godot Engine — Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html): đối chiếu cách biểu diễn, cộng/trừ, nhân vô hướng và chuẩn hóa trong game 2D/3D; chú ý quy ước Y của engine khi so với hệ trục của bài.
- [Godot Engine — Physics introduction](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html): đọc sự khác nhau giữa loại vật thể và vòng physics để xác định engine hay gameplay chịu trách nhiệm cập nhật chuyển động. Nguyên mẫu trong bài không gọi hệ physics này.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra timestamp, đơn vị và quan hệ với lịch vẽ khi viết adapter hiển thị; không coi một callback vẽ là một khoảng thời gian cố định.
