# Độ dài, chuẩn hóa, khoảng cách và phép chiếu vector

> Trọng tâm của bài học là chọn đúng đại lượng hình học cho một quyết định trong game: độ lớn của chuyển động, hướng độc lập với tốc độ, tầm tương tác hay phần chuyển động dọc một trục. Nguyên tắc cốt lõi: xác định không gian và đơn vị trước khi tính, đồng thời đặt chính sách rõ cho vector không, đoạn suy biến và điểm nằm ngoài đoạn.

## Mục tiêu học tập

- Tính độ dài và khoảng cách Euclid, phân biệt kết quả có đơn vị độ dài với bình phương khoảng cách.
- Chuẩn hóa một vector khác không mà không đánh mất ý nghĩa của dữ liệu đầu vào.
- Phân biệt hình chiếu vô hướng, vector chiếu và phần dư vuông góc.
- Tìm điểm gần nhất trên đường thẳng, tia và đoạn thẳng bằng cùng một tham số nhưng khác miền giới hạn.
- Viết các phép kiểm tra cho tầm tương tác, tốc độ đường chéo, trường hợp trùng điểm và hình học sát biên.

Trong bài, các ví dụ dùng một mặt phẳng thế giới trực chuẩn với hai trục vuông góc, cùng tỷ lệ đơn vị. Nếu không nói khác, vị trí tính bằng mét và thời gian bằng giây. Một kiểu dữ liệu hai số có thể chứa điểm, độ dời hoặc hướng; kiểu lưu trữ giống nhau không khiến các ý nghĩa ấy hoán đổi được.

## 1. Độ dài là một số, không phải một vector mới

Với vector độ dời `v = (x, y)`, độ dài Euclid là:

\[
\|v\|=\sqrt{x^2+y^2}.
\]

Trong ba chiều, thêm `z²` dưới căn. Kết quả không có hướng và không âm. Nếu `v` là độ dời tính bằng mét, `||v||` có đơn vị mét. Nếu `v` là vận tốc tính bằng mét/giây, độ dài của nó là tốc độ, có đơn vị mét/giây.

Ví dụ `v = (3, 4)` m có độ dài `5` m. Thay thành `(-3, 4)` không đổi độ dài, nhưng hướng thay đổi. Hai vector cùng độ dài không nhất thiết bằng nhau; chúng chỉ có cùng độ lớn.

### Độ dài bình phương

Đặt:

\[
\|v\|^2=x^2+y^2.
\]

Đối với `(3,4)`, kết quả là `25`, không phải `5`. Đây là đại lượng khác về đơn vị: nếu thành phần tính bằng mét, kết quả tính bằng m².

Khi chỉ cần so sánh hai độ dài không âm, có thể so sánh bình phương của chúng. Chẳng hạn:

```text
Độ dời tới vật phẩm: (3, 4) m
Bán kính tương tác: 5 m

So sánh có căn:       sqrt(3² + 4²) <= 5
So sánh bình phương:       3² + 4²  <= 5²
```

Cả hai cùng đúng nếu hợp đồng cho phép chạm biên. Viết `25 <= 5` là so sánh sai đại lượng. Không bình phương một bán kính âm rồi coi nó hợp lệ; đầu vào phải được kiểm tra trước.

Đường tính không có căn thường hữu ích khi lọc nhiều đối tượng, nhưng cần đo hiệu năng trên đường chạy thực tế thay vì khẳng định mọi phép `sqrt` đều gây nghẽn. Bình phương cũng có thể tràn số hoặc làm số rất nhỏ bị mất. Với JavaScript, `Math.hypot(x, y)` là lựa chọn thuận tiện để tính độ dài; vẫn cần chặn `NaN`, vô cực và các kết quả nằm ngoài phạm vi số của ứng dụng.

### Hợp đồng không gian đi trước công thức

Khoảng cách Euclid trên tọa độ thế giới khác khoảng cách trên màn hình. Hai vật cách nhau 2 m có thể cách nhau nhiều điểm ảnh hơn sau khi camera phóng to. Nếu ảnh bị kéo giãn không đều theo hai trục, đo trực tiếp trên ảnh không còn cho cùng khoảng cách vật lý.

Với game 3D, việc bỏ trục cao độ là một lựa chọn luật chơi. Khoảng cách trên mặt đất `sqrt(dx² + dz²)` khác khoảng cách không gian `sqrt(dx² + dy² + dz²)`. Hai tầng nhà có cùng vị trí XZ không đồng nghĩa người chơi đang ở ngay cạnh vật phẩm trên tầng khác.

## 2. Chuẩn hóa: giữ hướng, thay độ lớn

Với `v` khác vector không:

\[
\hat v = \frac{v}{\|v\|}.
\]

Khi chia các thành phần cho cùng một số dương, hướng được giữ và độ dài kết quả xấp xỉ `1` trong số dấu phẩy động. Với `v = (3,4)`, hướng đơn vị là `(0,6; 0,8)`, viết bằng dấu chấm trong mã: `(0.6, 0.8)`.

Đây không phải thao tác giới hạn từng thành phần về `[-1,1]`. Vector `(1,1)` đã có mọi thành phần trong khoảng ấy nhưng độ dài là `sqrt(2)`, lớn hơn `1`.

### Tách hướng khỏi tốc độ

Muốn một nhân vật có tốc độ `s`, có thể dựng:

\[
\text{velocity}=s\hat v,\qquad
\Delta p=\text{velocity}\Delta t.
\]

Nếu người chơi giữ phải và lên, đầu vào bàn phím thường là `(1,1)`. Với tốc độ 4 m/s:

| Cách dùng đầu vào | Vận tốc | Tốc độ thực |
| --- | --- | --- |
| Nhân trực tiếp với 4 | `(4,4)` m/s | `sqrt(32)`, khoảng 5,657 m/s |
| Chuẩn hóa rồi nhân 4 | `(2,828;2,828)` m/s | 4 m/s |

Sửa chênh lệch đường chéo không có nghĩa chuẩn hóa mọi vector trong hệ thống. Một xung lực mạnh gấp đôi, độ dời tới đích và mức nghiêng cần analog đều chứa thông tin độ lớn có giá trị.

### Chuẩn hóa khác giới hạn độ dài

Với đầu vào analog `(0.3,0.4)`, độ dài là `0.5`. Nếu mọi đầu vào khác không đều được chuẩn hóa, người chơi nghiêng nửa cần cũng chạy hết tốc độ. Nếu thiết kế cần giữ mức nghiêng, dùng giới hạn độ dài:

\[
\operatorname{limit}(v,1)=
\begin{cases}
v,&\|v\|\le1,\\
v/\|v\|,&\|v\|>1.
\end{cases}
\]

Khi đó `(0.3,0.4)` được giữ nguyên, `(1,1)` được rút xuống đường tròn đơn vị. Vùng chết của cần là bước xử lý đầu vào riêng: chọn ngưỡng, cách tái ánh xạ độ lớn và kiểm tra cảm giác trên thiết bị; không dùng một `epsilon` hình học thay luôn cho thiết kế vùng chết.

### Vector không không có hướng duy nhất

Không thể xác định hướng của `(0,0)` bằng phép chia cho độ dài. Có nhiều chính sách hợp lệ, tùy nơi dùng:

- Nhân vật không nhận đầu vào: vận tốc bằng không.
- Mục tiêu trùng vị trí: coi là đã đến nơi, không cần hướng mới.
- Hướng nhìn cần được giữ: dùng hướng hợp lệ cuối cùng, nhưng phải lưu nó như trạng thái có chủ đích.
- Trục cần chiếu bị mất: báo cấu hình suy biến thay vì tự chọn một hướng.

Không tự thay vector không bằng `(1,0)` ở mọi nơi. Cách đó có thể khiến một đối tượng đứng yên bất ngờ hướng sang phải hoặc làm kiểm tra hình học trông như đã thành công.

Với vector rất nhỏ, còn có vấn đề dữ liệu nhiễu. Bài này dùng ngưỡng độ dài `epsilon` do bên gọi chọn; hàm chuẩn hóa trả `null` khi không có hướng đáng dùng. Giá trị `null` không phải vector không và không được tiếp tục nhân như một vector hợp lệ.

## 3. Khoảng cách bắt đầu từ hiệu của hai vị trí

Cho hai điểm `A` và `B` trong cùng hệ tọa độ:

\[
d(A,B)=\|B-A\|.
\]

Phải trừ hai điểm trước khi lấy độ dài. Nếu `A=(10,10)` và `B=(13,14)`, khoảng cách là `5`, không phải độ dài của `B` tính từ gốc.

Các tính chất kiểm tra có ích:

- `d(A,B) >= 0`.
- `d(A,B)` bằng `d(B,A)` trong sai số cho phép.
- `d(A,A) = 0`.
- Tịnh tiến đồng thời hai điểm bằng cùng vector không làm đổi khoảng cách.

Tính chất cuối đặc biệt hữu ích: dịch cả căn phòng sang vị trí khác không được tự thay đổi tầm nhặt vật phẩm.

### Chọn đúng khoảng cách cho luật

Khoảng cách Euclid là đường thẳng trong không gian đang xét. Nó không phải chiều dài đường đi hợp lệ qua tường, cầu thang hay địa hình. Điều kiện `distance <= radius` chỉ là một điều kiện tầm hình học; có thể còn phải kiểm tra cùng tầng, đường nhìn, trạng thái đối tượng và quyền tương tác.

Trong game đi theo ô vuông, số bước có thể là khoảng cách Manhattan `|dx|+|dy|` nếu chỉ đi bốn hướng và mỗi bước cùng chi phí. Không thay nó bằng Euclid chỉ vì thư viện có hàm `distance`. Nếu được đi chéo hoặc có ô tốn thêm chi phí, cần quy ước đường đi tương ứng.

### Ngưỡng có bao gồm biên không?

“Trong phạm vi 1,5 m” cần được viết thành `<= 1.5` hay `< 1.5`. Nếu cần hỗ trợ sai số, phải nêu rõ đó là dung sai tính toán hay độ nới của gameplay.

Ví dụ, với khoảng cách bình phương:

```text
d² <= r²                  : hình tròn đóng theo công thức
 d <= r + tolerance       : chấp nhận thêm một vành độ dày tolerance
 d² <= (r + tolerance)²    : cùng chính sách nới theo độ dài
```

Không viết `d² <= r² + 0.01` rồi gọi `0.01` là “1 cm”. Số cộng vào `r²` có đơn vị m²; vành độ dài tương ứng phụ thuộc `r`.

Nếu UI bật khi ở trong tầm và tắt khi ra ngoài, nhiễu sát biên có thể làm nhấp nháy. Có thể thiết kế hai ngưỡng vào/ra khác nhau, chẳng hạn vào ở 1,5 m và ra ở 1,6 m. Đây là trạng thái hysteresis có chủ đích, không phải thay đổi ngẫu nhiên phép so sánh mỗi khung hình.

## 4. Phép chiếu: phần nào của vector nằm dọc một hướng?

Giả sử `v` là vận tốc của xe và `b` là một trục của đường ray. Ta muốn phân biệt phần vận tốc chạy dọc ray với phần chạy lệch ray. Bài này cần phép nhân vô hướng tối thiểu:

\[
a\cdot b=a_xb_x+a_yb_y.
\]

Tích vô hướng còn dùng để phân tích góc và hướng nhìn; ở đây chỉ dùng nó để tính thành phần dọc một trục. Không cần tính góc bằng `acos` để thực hiện phép chiếu.

### Hình chiếu vô hướng lên hướng đơn vị

Nếu `n` là hướng đơn vị, số:

\[
s=v\cdot n
\]

là thành phần có dấu dọc `n`. Khi `v` là độ dời tính bằng mét, `s` tính bằng mét. Nếu `s` âm, thành phần ấy ngược hướng `n`, không có nghĩa “độ dài âm”. Độ dài của vector chiếu sẽ là `|s|`.

Ví dụ `v=(3,4)` và `n=(1,0)`: `s=3`. Với `n=(-1,0)`, `s=-3`. Đổi hướng quy ước của trục làm đổi dấu số đo dọc trục.

### Vector chiếu và phần dư

Với hướng đơn vị `n`:

\[
v_{\parallel}=(v\cdot n)n,\qquad
v_{\perp}=v-v_{\parallel}.
\]

Hai kết quả đều là vector. Chúng thỏa `v_parallel + v_perp = v`, và trong mô hình Euclid `v_perp` vuông góc với trục. Với `v=(3,4)`, chiếu lên trục X cho `(3,0)` và phần dư `(0,4)`.

Nếu đầu vào là vector `b` khác không nhưng chưa có độ dài 1:

\[
\operatorname{proj}_b(v)=\frac{v\cdot b}{b\cdot b}b.
\]

Ví dụ `b=(2,0)`: `v·b=6`, `b·b=4`, hệ số là `1.5`, vector chiếu vẫn là `(3,0)`. Viết `(v·b)b` khi `b` chưa đơn vị sẽ cho `(12,0)`, sai độ lớn.

Hệ số `1.5` ở trên không phải khoảng cách 1,5 m. Nó cho biết vector chiếu bằng `1.5` lần vector `b`. Khi dùng hướng đơn vị, số đo dọc trục và hệ số trùng về trị số nhưng không nên gộp hai khái niệm trong API.

### Đổi dấu và độ dài của trục

Về hình học, chiếu lên `b`, `2b` hoặc `-b` cho cùng vector chiếu. Đường thẳng mà chúng sinh ra là một đường. Chỉ số đo có dấu dọc hướng đơn vị đổi dấu khi đảo hướng.

Đây là một kiểm tra mạnh để bắt lỗi thiếu mẫu số: thay trục `(2,0)` bằng `(20,0)` không được làm hình chiếu dài gấp 100 lần.

### Chiếu lên trục khác chiếu lên mặt phẳng

Trong 3D, nếu `n` là pháp tuyến đơn vị của mặt phẳng, phần nằm trong mặt phẳng là:

\[
v_{\text{plane}}=v-(v\cdot n)n.
\]

Đó là lấy phần dư sau khi chiếu lên pháp tuyến, không phải vector chiếu lên pháp tuyến. Nếu muốn loại vận tốc theo phương đứng, pháp tuyến `(0,1,0)` cho phần còn lại `(v_x,0,v_z)`. Không áp công thức này cho mọi mặt dốc mà quên kiểm tra không gian và quy ước pháp tuyến.

Phép chiếu hình học cũng không tự giải quyết va chạm: nó không kiểm tra độ xuyên, ma sát, thứ tự tiếp xúc hoặc bảo toàn năng lượng. Một lời gọi `slide` trong engine có thể có hợp đồng riêng khác với hàm chiếu lên trục.

## 5. Từ chiếu vector tới điểm gần nhất trên một đoạn

Một đường thẳng có gốc `A` và hướng `AB=B-A` được viết:

\[
Q(t)=A+t(B-A).
\]

Với điểm cần xét `P`, ta lấy vector `AP=P-A`, rồi tìm hệ số:

\[
t_{\text{line}}=\frac{(P-A)\cdot(B-A)}{(B-A)\cdot(B-A)}.
\]

Đây là phép chiếu của **độ dời tương đối với A**, không phải chiếu vị trí tuyệt đối `P` như một vector đặt tại gốc thế giới.

| Đối tượng cần tìm điểm gần nhất | Miền tham số | Cách xử lý |
| --- | --- | --- |
| Đường thẳng vô hạn qua A, B | Mọi số thực | Giữ nguyên `t_line` |
| Tia xuất phát A theo hướng B | `t >= 0` | Lấy `max(0, t_line)` |
| Đoạn A tới B | `0 <= t <= 1` | Kẹp `t_line` vào `[0,1]` |

Sau khi chọn đúng `t`, tính `Q` rồi khoảng cách `||P-Q||`.

### Ví dụ điểm nằm quá đầu đoạn

Cho `A=(1,1)`, `B=(5,1)`, `P=(7,4)`:

- `AB=(4,0)`, `AP=(6,3)`.
- `AP·AB=24`, `AB·AB=16`, vì vậy `t_line=1.5`.
- Trên đường thẳng: `Q_line=(7,1)`, khoảng cách là `3`.
- Trên đoạn: `t=1`, `Q_segment=B=(5,1)`, khoảng cách là `sqrt(13)`, khoảng `3.606`.

Nếu chỉ lấy khoảng cách tới đường vô hạn, game có thể cho tương tác với “phần ray kéo dài” vốn không tồn tại trong màn chơi.

### Đoạn suy biến

Nếu `A=B`, không tồn tại hướng `AB` để chia. Nhưng bài toán điểm gần nhất trên đoạn vẫn có lời giải: đoạn chỉ là điểm A. Vì vậy chính sách của mẫu là trả A, khoảng cách `d(P,A)`, kèm cờ `degenerate=true`.

Với đoạn ngắn hơn ngưỡng có nghĩa của ứng dụng, mẫu cũng coi nó là một điểm. Cờ này phải được giữ để dữ liệu cấu hình hỏng không âm thầm biến thành một đoạn hợp lệ. Nếu trò chơi không cho phép đoạn suy biến, lớp nạp dữ liệu có thể từ chối nó trước khi vào mô phỏng.

### Diễn giải một sơ đồ kiểm tra tầm

```mermaid
flowchart TD
    A["P, A, B cùng không gian và đơn vị"] --> B["Kiểm tra dữ liệu hữu hạn"]
    B --> C["Tính AB và độ dài đoạn"]
    C --> D{"Đoạn có hướng đáng dùng?"}
    D -- "Không" --> E["Chọn Q bằng A và báo suy biến"]
    D -- "Có" --> F["Chiếu AP để có t chưa kẹp"]
    F --> G["Kẹp t vào miền của đoạn"]
    G --> H["Tính điểm gần nhất Q"]
    E --> I["Đo khoảng cách P tới Q"]
    H --> I
    I --> J["So ngưỡng theo luật và trả lý do"]
```

Không đảo thứ tự “chọn miền tham số” và “kết luận khoảng cách tới đoạn”. Một hình vẽ có điểm vuông góc đẹp không bảo đảm điểm ấy nằm trên đoạn.

## 6. Ví dụ hoàn chỉnh: công cụ đo vùng giao đèn

### 6.1. Bối cảnh và hợp đồng

Nguyên mẫu 2D “Giao đèn ven ray” cần một công cụ kiểm tra hình học cho đội thiết kế. Đây là ví dụ tự xây dựng; không phải bộ điều khiển vật lý hoặc một game phát hành.

Dữ kiện thế giới:

- Ray là đoạn `A=(0,0)` tới `B=(8,0)` m.
- Người giao bắt đầu tại `P=(2,3)` m.
- Hành lang quanh ray cho phép khoảng cách tối đa `0.5` m, bao gồm biên.
- Trạm nhận đặt tại B, bán kính tương tác `1.5` m, bao gồm biên.
- Người giao có thể di chuyển thẳng tới một điểm mục tiêu với tốc độ `2` m/s; không vượt quá mục tiêu.
- Được giao đèn khi **đồng thời** ở trong hành lang và trong bán kính trạm. Công cụ chỉ trả điều kiện hình học, chưa quản lý kho hoặc cấp thưởng.
- Tọa độ, vận tốc và kết quả trung gian của mẫu phải hữu hạn; mẫu dùng các số nhỏ theo mét. Đây không phải thư viện số học bảo đảm cho mọi giá trị hữu hạn gần giới hạn của JavaScript.

Khi dùng cho game có tường, kết quả `canDeliver=true` chưa đủ để bỏ qua đường nhìn hay quy tắc tiếp cận. Bài này cố ý tách công cụ đo khỏi những luật chưa được mô phỏng.

### 6.2. Mã Node.js tự chứa

Lưu nguyên khối dưới đây thành `vector-lab.mjs`, chạy `node vector-lab.mjs`. Mã dùng module chuẩn `node:assert/strict`, không cần cài gói. Các hàm tạo kết quả mới, không sửa vector đầu vào.

```javascript
import assert from "node:assert/strict";

const EPS_LENGTH = 1e-9;

function finiteNumber(n, label) {
  if (typeof n !== "number" || !Number.isFinite(n)) {
    throw new TypeError(`${label} must be a finite number`);
  }
  return n;
}

function nonNegative(n, label) {
  finiteNumber(n, label);
  if (n < 0) throw new RangeError(`${label} must be non-negative`);
  return n;
}

function vec(x, y) {
  return { x: finiteNumber(x, "x"), y: finiteNumber(y, "y") };
}

function checkVec(v) {
  if (!v || typeof v !== "object") throw new TypeError("vector required");
  finiteNumber(v.x, "vector.x");
  finiteNumber(v.y, "vector.y");
  return v;
}

function copy(v) {
  checkVec(v);
  return vec(v.x, v.y);
}

function add(a, b) {
  checkVec(a); checkVec(b);
  return vec(a.x + b.x, a.y + b.y);
}

function sub(a, b) {
  checkVec(a); checkVec(b);
  return vec(a.x - b.x, a.y - b.y);
}

function scale(v, k) {
  checkVec(v); finiteNumber(k, "scale");
  return vec(v.x * k, v.y * k);
}

function dot(a, b) {
  checkVec(a); checkVec(b);
  return finiteNumber(a.x * b.x + a.y * b.y, "dot result");
}

function length(v) {
  checkVec(v);
  return finiteNumber(Math.hypot(v.x, v.y), "length result");
}

function distance(a, b) {
  return length(sub(b, a));
}

function unitOrNull(v, epsilon = EPS_LENGTH) {
  nonNegative(epsilon, "epsilon");
  const len = length(v);
  if (len <= epsilon) return null;
  // Divide each component directly: do not first calculate 1 / len.
  return vec(v.x / len, v.y / len);
}

function limitLength(v, maxLength) {
  nonNegative(maxLength, "maxLength");
  const len = length(v);
  if (len <= maxLength) return copy(v);
  if (maxLength === 0) return vec(0, 0);
  return vec((v.x / len) * maxLength, (v.y / len) * maxLength);
}

function projectOn(v, axis, epsilon = EPS_LENGTH) {
  checkVec(v);
  const n = unitOrNull(axis, epsilon);
  if (n === null) return { ok: false, reason: "degenerate-axis" };
  const signedLength = dot(v, n);
  const parallel = scale(n, signedLength);
  return {
    ok: true,
    signedLength,
    parallel,
    perpendicular: sub(v, parallel)
  };
}

function closestOnSegment(p, a, b, epsilon = EPS_LENGTH) {
  checkVec(p); checkVec(a); checkVec(b);
  nonNegative(epsilon, "epsilon");
  const ab = sub(b, a);
  const len = length(ab);
  if (len <= epsilon) {
    return {
      point: copy(a), t: 0, rawT: null,
      distance: distance(p, a), degenerate: true
    };
  }
  const n = vec(ab.x / len, ab.y / len);
  // signedLength / len equals dot(AP, AB) / dot(AB, AB).
  const rawT = finiteNumber(dot(sub(p, a), n) / len, "rawT");
  const t = Math.max(0, Math.min(1, rawT));
  const point = t === 0 ? copy(a)
    : t === 1 ? copy(b)
    : add(a, scale(ab, t));
  return { point, t, rawT, distance: distance(p, point), degenerate: false };
}

function withinRadius(p, center, radius) {
  nonNegative(radius, "radius");
  // Inclusive boundary, no extra gameplay tolerance in this helper.
  return distance(p, center) <= radius;
}

function moveToward(p, target, speed, dt) {
  checkVec(p); checkVec(target);
  nonNegative(speed, "speed"); nonNegative(dt, "dt");
  const budget = finiteNumber(speed * dt, "movement budget");
  const delta = sub(target, p);
  const d = length(delta);
  if (d === 0) return copy(target);
  if (budget === 0) return copy(p);
  if (budget >= d) return copy(target);
  // d is not zero, and the scale is strictly between zero and one.
  return add(p, scale(delta, budget / d));
}

const A = vec(0, 0);
const B = vec(8, 0);
const CORRIDOR_RADIUS = 0.5;
const STATION_RADIUS = 1.5;

function inspect(p) {
  const rail = closestOnSegment(p, A, B);
  const stationDistance = distance(p, B);
  const inCorridor = !rail.degenerate && rail.distance <= CORRIDOR_RADIUS;
  const nearStation = withinRadius(p, B, STATION_RADIUS);
  return {
    position: copy(p), nearest: rail.point, progress: rail.t,
    railDistance: rail.distance, stationDistance,
    inCorridor, nearStation, canDeliver: inCorridor && nearStation
  };
}

function near(actual, expected, epsilon = 1e-10) {
  assert.ok(Math.abs(actual - expected) <= epsilon,
    `${actual} is not near ${expected}`);
}

function nearVec(actual, expected) {
  near(actual.x, expected.x); near(actual.y, expected.y);
}

// Fundamental operations and a non-unit projection axis.
near(length(vec(3, 4)), 5);
nearVec(unitOrNull(vec(3, 4)), vec(0.6, 0.8));
assert.equal(unitOrNull(vec(0, 0)), null);
assert.equal(unitOrNull(vec(1e-12, 0)), null);
nearVec(limitLength(vec(0.3, 0.4), 1), vec(0.3, 0.4));
near(length(limitLength(vec(1, 1), 1)), 1);
const projection = projectOn(vec(3, 4), vec(2, 0));
assert.equal(projection.ok, true);
near(projection.signedLength, 3);
nearVec(projection.parallel, vec(3, 0));
nearVec(projection.perpendicular, vec(0, 4));
near(dot(projection.perpendicular, vec(2, 0)), 0);
nearVec(projectOn(vec(3, 4), vec(-20, 0)).parallel, vec(3, 0));
assert.deepEqual(projectOn(vec(3, 4), vec(0, 0)),
  { ok: false, reason: "degenerate-axis" });

// Outside the segment and a degenerate segment.
const outside = closestOnSegment(vec(7, 4), vec(1, 1), vec(5, 1));
near(outside.rawT, 1.5);
near(outside.t, 1);
nearVec(outside.point, vec(5, 1));
near(outside.distance, Math.sqrt(13));
const collapsed = closestOnSegment(vec(4, 6), vec(1, 2), vec(1, 2));
assert.equal(collapsed.degenerate, true);
assert.equal(collapsed.rawT, null);
nearVec(collapsed.point, vec(1, 2));
near(collapsed.distance, 5);

// End-to-end path: approach rail, then approach station.
const start = vec(2, 3);
let p = moveToward(start, closestOnSegment(start, A, B).point, 2, 1);
nearVec(p, vec(2, 1));
assert.equal(inspect(p).canDeliver, false);
p = moveToward(p, closestOnSegment(p, A, B).point, 2, 1);
nearVec(p, vec(2, 0));
p = moveToward(p, B, 2, 2);
nearVec(p, vec(6, 0));
assert.equal(inspect(p).nearStation, false);
p = moveToward(p, B, 2, 0.25);
nearVec(p, vec(6.5, 0));
assert.equal(inspect(p).canDeliver, true);
near(inspect(p).stationDistance, 1.5);
nearVec(start, vec(2, 3)); // no mutation of input
nearVec(moveToward(p, B, 2, 100), B); // no overshoot
nearVec(moveToward(p, p, 2, 1), p); // coincident target
nearVec(moveToward(p, B, 0, 100), p); // zero speed
assert.equal(inspect(vec(8, 1)).nearStation, true);
assert.equal(inspect(vec(8, 1)).canDeliver, false); // corridor also matters
assert.equal(inspect(vec(8, 0.5)).canDeliver, true);
assert.equal(inspect(vec(8, 0.5001)).canDeliver, false);
assert.throws(() => withinRadius(A, B, -1), RangeError);
assert.throws(() => moveToward(A, B, 2, -1), RangeError);
assert.throws(() => length({ x: NaN, y: 0 }), TypeError);
assert.throws(() => projectOn(A, B, -1), RangeError);

console.log(JSON.stringify(inspect(p), null, 2));
console.log("PASS: vector lab");
```

Kết quả cuối có vị trí `(6.5,0)`, điểm gần nhất trên ray cũng là `(6.5,0)`, tiến độ `0.8125`, khoảng cách tới ray bằng `0`, khoảng cách tới trạm bằng `1.5` và `canDeliver=true`. Mã kiểm tra các kết quả số không nguyên bằng dung sai thay vì đòi mọi phép chia cho kết quả nhị phân chính xác.

### 6.3. Vì sao chọn các ranh giới này?

**Tách dữ liệu khỏi thao tác.** Các phép toán trả vector mới nên việc tính độ dời hay điểm chiếu không vô tình kéo đối tượng đầu vào tới chỗ khác. Khi chuyển sang thư viện có hàm sửa trực tiếp `this`, cần kiểm tra lại quyền sở hữu và dùng bản sao khi cần.

**Phân biệt không có hướng với hướng bằng không.** `unitOrNull` trả `null`; `projectOn` có nhánh `ok=false`. Bên gọi phải quyết định sửa dữ liệu hay bỏ thao tác. Ngược lại, đoạn suy biến vẫn cho khoảng cách tới một điểm, nên `closestOnSegment` có kết quả hình học kèm cờ.

**Dùng hướng đơn vị để tính tham số.** `rawT = dot(AP,n)/len` tương đương công thức chia cho `AB·AB` nhưng không cần tính bình phương độ dài đoạn. Cách tổ chức này không loại bỏ mọi vấn đề số học: tích vô hướng, hiệu tọa độ hay kết quả có thể vượt phạm vi số. Những kết quả không hữu hạn được từ chối, không cho lọt thành trạng thái game.

**Chặn vượt đích ở lớp chuyển động.** Khi ngân sách đi lớn hơn khoảng cách còn lại, mẫu trả đúng điểm đích. Chỉ lấy `direction * speed * dt` có thể vượt đích, sau đó quay ngược ở khung kế tiếp. Không dùng bán kính tương tác để che lỗi dao động ấy.

**Tách hai điều kiện giao đèn.** Một người ở `(8,1)` cách trạm 1 m nhưng cách đoạn ray 1 m, nên không được giao. Một người ở `(8,0.5)` nằm đúng biên hành lang, được chấp nhận theo hợp đồng. Hai phép kiểm tra không được gộp thành “đủ gần một thứ nào đó”.

### 6.4. Phạm vi kiểm chứng của sản phẩm

Khi chạy khối mã, ta xác minh được tính toán hình học và luồng ví dụ. Chưa có renderer, kiểm tra vật lý hoặc dữ liệu người chơi thật. Chương trình không mô phỏng tường, kích thước cơ thể, va chạm, mạng hay phần thưởng. Đây là giới hạn cố ý để người học có một lõi nhỏ có thể kiểm tra độc lập.

Một bước di chuyển dài vẫn có thể đi xuyên một vùng tròn nếu chỉ kiểm tra điểm đầu và cuối. Muốn hỏi “đường di chuyển trong bước có đi qua vùng tròn không?”, có thể đo khoảng cách từ tâm vùng tới **đoạn quỹ đạo của chính bước ấy**. Ví dụ từ `(-1,0)` tới `(1,0)` đi qua vùng bán kính `0.25` quanh gốc, dù cả hai đầu đều ở ngoài. Phép kiểm tra đoạn này chỉ đúng cho quỹ đạo thẳng của mẫu và một vùng đứng yên; không thay cho hệ va chạm liên tục tổng quát.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vấn đề thực tế | Cách sửa |
| --- | --- | --- |
| Dùng `length(target)` để đo tầm tương tác | Đang đo từ gốc thế giới, nên dịch cả màn làm thay đổi kết quả | Tính `target - player` trong cùng không gian trước |
| Chuẩn hóa đầu vào analog 0,1 thành hướng đơn vị | Mất mức nghiêng, nhân vật chạy tối đa ngay khi chạm cần | Giữ độ lớn trong vùng hợp lệ; chỉ giới hạn khi vượt trần |
| Chuẩn hóa vector trùng điểm mà không có nhánh | Chia cho không hoặc sinh hướng tự bịa | Quy định trạng thái đã đến, đứng yên hoặc dùng hướng lưu trước |
| Viết `(v·b)b` với trục chưa đơn vị | Thành phần chiếu phụ thuộc chiều dài biểu diễn trục | Chia cho `b·b` hoặc chuẩn hóa trục đã kiểm tra |
| Chiếu `P` lên `B-A` | Lấy sai gốc cho đường không đi qua gốc thế giới | Chiếu `P-A`, sau đó cộng lại A |
| Dùng khoảng cách tới đường cho một đoạn ray | Chấp nhận người chơi ở phần kéo dài ngoài ray | Kẹp tham số trước khi tính điểm gần nhất trên đoạn |
| So `distanceSquared` với bán kính | Sai đơn vị, tầm nhặt thay đổi khó giải thích | So với bán kính bình phương đã kiểm tra không âm |
| Gọi mọi số nhỏ là cùng một epsilon | Ngưỡng độ dài bị dùng cho t, tốc độ và bình phương độ dài | Đặt tên theo đại lượng, ghi đơn vị và mục đích |

Trường hợp “gần bằng” cần được kiểm tra với quy mô dữ liệu cụ thể. Một ngưỡng phù hợp cho bản đồ nhỏ tính bằng mét có thể vô nghĩa nếu chuyển sang milimét hoặc tọa độ rất lớn. Không sửa bằng cách tăng epsilon cho tới khi lỗi biến mất mà không biết quyết định nào đã được nới.

## Bài thực hành

### Bài 1. Hướng và mức nghiêng

Tốc độ cực đại là 6 m/s. Ba đầu vào đã qua xử lý vùng chết là `U=(1,1)`, `V=(0.3,0.4)` và `W=(0,0)`.

1. Tính độ dài từng đầu vào.
2. Nếu mỗi đầu vào khác không đều được chuẩn hóa rồi nhân 6, tính vận tốc và tốc độ của U, V.
3. Nếu dùng `limitLength(input,1)` rồi nhân 6, tính lại vận tốc và tốc độ.
4. Nêu cách xử lý W mà không tạo ra một hướng mới.

### Bài 2. Trạm gần đường hay gần đoạn?

Cho đoạn ray `A=(2,1)`, `B=(6,3)` m và người chơi `P=(7,6)` m. Vùng hành lang có bán kính 3 m, bao gồm biên.

Tính `AP`, `AB`, `t_line`, điểm chiếu trên đường thẳng, điểm gần nhất trên đoạn và hai khoảng cách tương ứng. Kết luận người chơi có trong hành lang quanh **đoạn** không. Sau đó dịch cả ba điểm bằng `(100,-50)` và giải thích đại lượng nào phải được giữ nguyên.

### Bài 3. Tách chuyển động dọc ray và tiếp cận biên

Một xe có vận tốc `v=(4,3)` m/s. Hướng ray được lưu bằng `b=(2,1)` và không được bảo đảm đơn vị.

1. Tính hướng đơn vị của ray, số đo vận tốc có dấu dọc ray, vector vận tốc dọc ray và phần dư.
2. Kiểm tra phần dư vuông góc với b và tổng hai phần bằng v.
3. Đổi trục thành `(-6,-3)`. Đại lượng nào đổi dấu, đại lượng nào giữ nguyên?
4. Trong mẫu giao đèn, xét `P=(8,0.5)`, rồi `P=(8,0.5001)` m. Nêu kết quả hai điều kiện và lý do không thêm một epsilon vô danh vào phép kiểm tra.

### Bài 4. Thu thập khi quỹ đạo đi qua vùng tròn

Một robot giao cảm biến trong mặt phẳng tính bằng mét. Vật phẩm cố định có mã `K1`, tâm `C=(2,2)` và bán kính thu thập `r=0.25` m, tính cả biên. Trong mỗi bước, chuyển động được giả định là đoạn thẳng từ S tới E; chưa có tường hoặc vật cản. Quy tắc của nguyên mẫu là cho thu thập nếu bất kỳ điểm nào trên đoạn bước nằm trong vùng tròn. Một vật phẩm chỉ cấp một lần cho mỗi phiên, dù cùng bước được đọc lại hoặc bước kế tiếp vẫn ở trong vùng.

| Ca độc lập | S | E |
| --- | --- | --- |
| A — đi xuyên qua | `(0,2)` | `(4,2)` |
| B — tiếp tuyến | `(0,2.25)` | `(4,2.25)` |
| C — ở ngoài sát biên | `(0,2.251)` | `(4,2.251)` |
| D — không di chuyển, ở tâm | `(2,2)` | `(2,2)` |

1. Với từng ca, trả điểm Q gần C nhất trên đoạn SE, tham số t sau kẹp, khoảng cách `d(C,Q)`, cờ suy biến và kết luận thu thập. Với ca D, chính sách là xét khoảng cách tới điểm S; không loại trường hợp đứng yên chỉ vì đoạn không có hướng.
2. Đối chiếu ca A với cách chỉ kiểm tra S và E. Giải thích vì sao hai đầu ngoài vùng không đủ kết luận toàn bước không đi qua vùng.
3. Viết giả mã tách hàm truy vấn hình học không tác dụng phụ khỏi bước cấp vật phẩm dùng tập mã đã thu thập. Chạy A hai lần trong cùng phiên rồi đọc lại D: số lần cấp K1 phải là một. Khi bắt đầu phiên mới, khởi tạo một tập mã mới.
4. Liệt kê ca thử cho bán kính âm và tọa độ `NaN`. Không cấp vật phẩm nếu truy vấn bị từ chối; không đổi bán kính âm thành trị tuyệt đối để làm dữ liệu “hợp lệ”.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Độ dài của U là `sqrt(2)`, V là `0.5`, W là 0. Chuẩn hóa U rồi nhân 6 cho vận tốc `(3sqrt(2),3sqrt(2))`, xấp xỉ `(4.243,4.243)` m/s, tốc độ 6. Chuẩn hóa V cho `(0.6,0.8)`, vận tốc `(3.6,4.8)` m/s, tốc độ cũng 6. Với giới hạn độ dài, U vẫn cho cùng kết quả nhưng V giữ `(0.3,0.4)`, vận tốc `(1.8,2.4)` m/s, tốc độ 3. W cho vận tốc `(0,0)` theo luật đứng yên; không gọi kết quả `null` của hàm tìm hướng là một hướng hợp lệ.

**Bài 2.** `AP=(5,5)`, `AB=(4,2)`. Tích vô hướng là `30`, độ dài bình phương AB là `20`, nên `t_line=1.5`. Điểm trên đường là `(8,4)`, độ dời từ đó tới P là `(-1,2)`, khoảng cách `sqrt(5)`, khoảng `2.236`. Trên đoạn, t được kẹp thành 1 nên điểm gần nhất là B `(6,3)`, khoảng cách `sqrt(10)`, khoảng `3.162`. Người chơi ở ngoài hành lang bán kính 3 dù phép kiểm tra đường vô hạn sẽ trả ở trong. Khi tịnh tiến đồng thời, AP và AB không đổi; t và cả hai khoảng cách không đổi, còn các điểm chiếu được tịnh tiến cùng vector.

**Bài 3.** Hướng đơn vị `n=(2/sqrt(5),1/sqrt(5))`. Số đo có dấu dọc ray là `(8+3)/sqrt(5)=11/sqrt(5)`, khoảng `4.919` m/s. Vector dọc ray bằng `(11/5)(2,1)=(4.4,2.2)` m/s; phần dư `(-0.4,0.8)` m/s. Phần dư chấm b bằng `-0.8+0.8=0`, tổng hai phần là `(4,3)`. Đảo hướng và đổi độ dài b không đổi vector chiếu hoặc phần dư, nhưng số đo dọc hướng đơn vị đổi dấu. Trong mẫu, cả hai điểm cách trạm lần lượt `0.5` và `0.5001` m nên đều trong bán kính trạm 1,5. Điểm đầu ở đúng biên hành lang 0,5 nên được giao, điểm sau ở ngoài nên không. Muốn nới ngưỡng phải thay hợp đồng rõ ràng, không nới tình cờ khi phép thử không vừa ý.

**Bài 4.** Dùng `closestOnSegment(C,S,E)`, tức chiếu tâm vật phẩm lên quỹ đạo bước. Không chiếu S lên đường khác hoặc chỉ đo từ gốc thế giới.

| Ca | Q | t | d(C,Q) | Suy biến | Được chạm vùng? |
| --- | --- | --- | --- | --- | --- |
| A | `(2,2)` | `0.5` | `0` m | Không | Có |
| B | `(2,2.25)` | `0.5` | `0.25` m | Không | Có, theo biên đóng |
| C | `(2,2.251)` | `0.5` | `0.251` m | Không | Không |
| D | `(2,2)` | `0` (quy ước) | `0` m | Có | Có, theo chính sách xét điểm |

Ở A, cả S và E cách C 2 m, đều ngoài bán kính 0,25 m nhưng Q nằm ngay tâm. Đoạn chuyển động chứa điểm chạm vùng; phép kiểm tra điểm đầu/cuối bỏ sót điều đó. Ở B không thêm epsilon: khoảng cách đúng bằng bán kính đã được chấp nhận theo luật. Ở C phải từ chối theo dữ kiện; không nới ngưỡng chỉ vì hình vẽ khó phân biệt 1 mm.

Một cách chia trách nhiệm:

```text
queryHit(C, r, S, E):
    kiểm tra r hữu hạn, không âm và các tọa độ hợp lệ
    result = closestOnSegment(C, S, E)
    trả {hit: result.distance <= r, result}

tryCollect(itemId, C, r, S, E, collectedIds):
    result = queryHit(C, r, S, E)
    nếu không result.hit hoặc collectedIds chứa itemId: trả không cấp
    ghi itemId vào collectedIds và cấp đúng một lần trong cùng bước luật
    trả đã cấp
```

Truy vấn nhiều lần vẫn có thể trả `hit=true`, nhưng **không** phải là nhiều quyền cấp. A lần đầu thêm K1 và cấp một lần; A phát lại và D trong cùng phiên không cấp nữa vì K1 đã có trong tập. Phiên mới có tập rỗng nên được phép cấp lại khi luật yêu cầu. Tập này phải thuộc trạng thái luật, không thuộc nút hoặc hoạt ảnh. Trong mô hình đồng bộ của bài, kiểm tra mã và ghi mã/cấp là một bước luật; ứng dụng có xử lý đồng thời cần cơ chế nhất quán tương ứng, không suy ra rằng một `Set` tự giải quyết phân tán.

Ca thử tối thiểu: A phải trúng dù hai đầu ngoài; B trúng tại biên; C trượt; D trúng như điểm; đọc A hai lần chỉ cấp một lần; phiên mới có thể cấp lại; bán kính âm hoặc tọa độ NaN bị từ chối và không đổi tập mã. Hình học này chỉ bao quỹ đạo thẳng và vùng tròn đứng yên đã nêu, không phải hệ va chạm liên tục cho mọi hình dạng hoặc vùng đang chuyển động.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai vector có cùng độ dài vẫn có thể tạo hai hành động khác nhau trong game?
2. Khi nào chuẩn hóa đầu vào làm mất thông tin mà `limitLength` cần giữ?
3. Vì sao `v·n` có thể âm, trong khi độ dài vector chiếu không âm?
4. Với vector trục b khác không, thay b bằng `10b` và `-b` ảnh hưởng thế nào tới vector chiếu và số đo dọc hướng đơn vị?
5. Tại sao một cặp điểm trùng nhau làm bài toán chuẩn hóa hướng không xác định nhưng bài toán khoảng cách vẫn có lời giải?
6. Nếu camera phóng to hai lần, có nên tự nhân đôi bán kính tương tác 1,5 m của luật không? Muốn giữ vùng nhấn có kích thước điểm ảnh cố định thì cần phân biệt điều gì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Độ dài chỉ giữ độ lớn, bỏ hướng. Hai vận tốc `(3,4)` và `(-3,4)` có cùng tốc độ 5 nhưng đi về hai phía khác nhau; hành động phụ thuộc cả vector và hệ tọa độ.
2. Khi độ lớn biểu diễn mức nghiêng analog, độ mạnh hoặc quãng còn lại. Chuẩn hóa mọi vector khác không đưa độ lớn về 1, còn giới hạn độ dài chỉ rút vector vượt trần; đầu vào nửa cần có thể giữ mức nửa tốc độ.
3. Với n đơn vị, dấu biểu thị thành phần cùng hay ngược hướng n, không phải độ dài âm. Vector chiếu là `(v·n)n`; độ dài của nó là `|v·n|` nên không âm.
4. Vector chiếu giữ nguyên vì đường con được sinh ra không đổi. Nhân b với 10 không đổi hướng đơn vị và số đo có dấu; thay bằng -b đảo hướng đơn vị, nên số đo có dấu đổi dấu nhưng nhân lại với hướng đảo vẫn cho cùng vector chiếu.
5. Hiệu hai điểm bằng vector không nên không có hướng duy nhất để chuẩn hóa. Khoảng cách là độ dài vector không, bằng 0; đoạn suy biến có thể trả chính điểm đó kèm cờ để bên gọi áp chính sách phù hợp.
6. Không: camera đổi biểu diễn, không tự đổi luật tầm theo mét. Một vùng nhấn cố định theo điểm ảnh là mục tiêu giao diện khác; phải chuyển đổi qua camera và chọn rõ không gian kiểm tra, không dùng chung tùy tiện một số cho cả điểm ảnh và mét.

</details>

## Checklist nghiệm thu phép đo và phép chiếu vector

- [ ] Mỗi điểm và vector đầu vào có không gian, đơn vị và vai trò được ghi rõ.
- [ ] Độ dài và bình phương độ dài được so với ngưỡng có đúng đơn vị.
- [ ] Đầu vào không hữu hạn và bán kính/tốc độ/thời gian âm bị xử lý theo hợp đồng.
- [ ] Chuẩn hóa vector không hoặc quá nhỏ có kết quả phân biệt với một hướng hợp lệ.
- [ ] Đầu vào analog dưới trần giữ độ lớn thay vì bị chuẩn hóa ngoài ý muốn.
- [ ] Phép chiếu dùng hướng đơn vị hoặc mẫu số đầy đủ, và phần dư vuông góc trong dung sai kiểm thử.
- [ ] Điểm gần nhất được tính sau khi chọn đúng miền đường, tia hoặc đoạn.
- [ ] Đoạn suy biến có cờ và chính sách rõ; không phát sinh phép chia cho không.
- [ ] Ca đúng biên, ở ngoài sát biên và tịnh tiến toàn cảnh giữ đúng kết luận đã đặc tả.
- [ ] Di chuyển không vượt mục tiêu; kiểm tra quỹ đạo khi luật cần phát hiện vùng bị đi xuyên qua.
- [ ] Truy vấn hình học không sửa trạng thái đầu vào hoặc tự cấp thưởng; quyền thu thập được bảo vệ riêng.

## Ghi nhớ trước khi ghép vào gameplay

Độ dài trả một số; chuẩn hóa trả hướng; khoảng cách lấy từ hiệu vị trí; phép chiếu giữ phần dọc một không gian con. Một công thức dùng đúng kiểu dữ liệu vẫn có thể sai nếu nhầm điểm với độ dời, mét với điểm ảnh hoặc đường vô hạn với đoạn hữu hạn.

Khi đưa một phép tính vào game, hãy để đầu ra trả đủ dữ kiện để giải thích quyết định: khoảng cách, ngưỡng, tham số trước/sau kẹp và cờ suy biến khi cần. Nhờ vậy, “không ở trong tầm” có thể được lần ngược thành một phép kiểm tra cụ thể thay vì chỉ quan sát một nút không sáng.

## Tài liệu tham khảo

- [Godot Engine — Vector math](https://docs.godotengine.org/en/stable/tutorials/math/vector_math.html): phần giới thiệu chính thức về biểu diễn vector, các phép toán cơ bản và cách liên hệ với chuyển động. Dùng để đối chiếu quy ước trước khi chuyển ví dụ sang engine.
- [Godot Engine — Vector2](https://docs.godotengine.org/en/stable/classes/class_vector2.html): tra hợp đồng các phương thức `normalized`, `limit_length`, `distance_to`, `distance_squared_to` và `project`. Đặc biệt đọc quy tắc đầu vào không hoặc không hữu hạn; không mặc định mọi thư viện xử lý suy biến như mẫu của bài.
- [MDN — Math.hypot()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/hypot): tra hàm tính độ dài dùng trong JavaScript và hành vi số học; không coi một lời gọi `hypot` là đủ để xác nhận toàn bộ dữ liệu vector hợp lệ.
