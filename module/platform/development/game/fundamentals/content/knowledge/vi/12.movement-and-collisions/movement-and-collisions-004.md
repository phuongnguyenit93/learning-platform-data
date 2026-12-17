# Phát hiện giao nhau giữa điểm, hộp, đường tròn và hình cầu

> **Trọng tâm bài học:** Tính đúng phép giao giữa điểm, AABB và miền tròn đặc trong một snapshot, kể cả khi hai hình chỉ chạm biên. **Nguyên tắc cốt lõi:** Chốt cùng số chiều, đơn vị, hệ tọa độ và quy ước biên trước khi áp dụng công thức; một kết quả boolean không thay thế phép chứa, phép quét chuyển động hay quyết định luật chơi.

## Mục tiêu học tập

- Biểu diễn điểm, AABB, đĩa tròn và khối cầu trong cùng hệ tọa độ, đơn vị và thời điểm.
- Suy ra phép thử điểm–hộp, hộp–hộp và điểm–hình tròn từ các khoảng trên trục hoặc bình phương khoảng cách.
- Dùng điểm gần nhất trên hộp để kiểm tra hình tròn–hộp mà không chấp nhận nhầm vùng ở góc.
- Phân biệt tiếp xúc biên, giao miền, chứa hoàn toàn và giao nhau giữa hai bề mặt.
- Viết một bộ truy vấn không sửa trạng thái, kèm ca biên và giới hạn tích hợp vào game.

Một vùng nhặt vật phẩm, ô đặt kiện hàng và vùng tương tác ba chiều có thể có hình dạng khác nhau, nhưng đều cần trả lời một câu hỏi nhỏ: **tại thời điểm đang xét, hai miền hình học có ít nhất một điểm chung hay không?** Trả lời đúng câu hỏi ấy là nền để luật chơi quyết định nhặt, chọn, báo chạm hoặc từ chối vị trí. Nó chưa phải thuật toán đẩy vật ra khỏi nhau hay mô phỏng một cú va chạm.

Bài học xây dựng các phép thử cho điểm, hộp song song trục, đĩa tròn 2D và khối cầu 3D. Ta dùng hình học đơn giản để đọc được từng điều kiện, kiểm chứng được trường hợp chạm biên và biết khi nào cần chuyển sang phép thử khác.

## 1. Chốt câu hỏi hình học trước khi chọn công thức

### Miền có phần bên trong hay chỉ là đường bao?

Trong ngôn ngữ đời thường, “đường tròn” có thể chỉ đường bao có bán kính cố định. Trong phép thử collider của bài này, ta sử dụng **đĩa tròn đặc**: mọi điểm có khoảng cách tới tâm không lớn hơn bán kính. Tương tự, “hình cầu” ở đây là **khối cầu đặc**, gồm cả phần trong và bề mặt.

Sự khác nhau quyết định kết quả. Hai đĩa đồng tâm, bán kính lần lượt 1 m và 3 m, giao nhau vì đĩa nhỏ nằm trong đĩa lớn. Hai đường tròn chỉ lấy đường bao của chúng thì không có điểm chung. Hàm kiểm tra collider đặc không được dùng thay cho câu hỏi giao giữa hai đường bao.

Nếu thực sự cần giao giữa hai đường tròn theo nghĩa đường bao, với khoảng cách tâm `d`, điều kiện là `|rA - rB| <= d <= rA + rB`, đồng thời cần diễn giải riêng trường hợp đồng tâm và bằng bán kính. Đó là một hợp đồng khác với phép thử miền đặc `d <= rA + rB` được lập trình bên dưới.

### Bốn lựa chọn của phòng thử

| Thành phần hợp đồng | Lựa chọn trong bài | Hệ quả khi đọc kết quả |
| --- | --- | --- |
| Không gian | Hai chiều hoặc ba chiều; một cặp phải cùng số chiều | Không tự bỏ thành phần Z của một điểm 3D để so với collider 2D |
| Đơn vị | Mét trong dữ liệu mẫu | Bán kính, tọa độ và kích thước phải được đổi về mét trước truy vấn |
| Thời điểm | Một snapshot tại một tick đã xác định | Không ghép tâm ở tick mới với biên hộp ở tick cũ |
| Biên | Miền đóng, chạm biên tính là giao | Dùng `<=`/`>=`; tiếp xúc một góc vẫn có thể trả `true` |

Các phép thử không dựa vào hướng Y lên hay xuống. Chúng chỉ yêu cầu `min[i] <= max[i]` trên từng trục. Khi làm việc với tọa độ màn hình, cần đổi tọa độ con trỏ và collider sang cùng không gian trước, không đổi dấu Y tùy tiện trong hàm giao nhau.

### Boolean giao nhau không trả lời mọi câu hỏi

- `intersects(A, B)` cho biết có điểm chung theo hợp đồng.
- “B nằm hoàn toàn trong A” là một phép chứa, không phải chỉ cần giao.
- “A đang xuyên vào B bao xa?” cần khoảng xuyên hoặc thông tin tiếp xúc.
- “Nên đẩy theo hướng nào?” cần chính sách xử lý, có thể cần pháp tuyến và vận tốc.
- “A đã đi xuyên B giữa hai tick chưa?” cần xét đường chuyển động hoặc phép quét liên tục.

Ví dụ một kiện hàng chỉ chạm một góc của vùng nhận vẫn có giao miền theo quy ước đóng. Luật “đặt vừa toàn bộ kiện vào bệ” không được dùng kết quả đó để chấp nhận. Phải kiểm tra toàn bộ hộp của kiện nằm trong bệ hoặc kiểm tra một miền đặt được thiết kế riêng.

## 2. Biểu diễn và các phép thử cơ bản

### Điểm và hộp song song trục

Điểm `P` được lưu bằng một bộ tọa độ. Hộp song song trục, gọi tắt AABB, được lưu bằng hai bộ tọa độ `min` và `max`. Trong 2D, đó là hình chữ nhật không quay so với hệ đang xét; trong 3D, đó là hộp chữ nhật không quay so với hệ ấy.

Với hộp `B = [0, 2] × [1, 4]`, ta có:

- Góc nhỏ nhất: `(0, 1)`.
- Góc lớn nhất: `(2, 4)`.
- Tâm: `(1, 2.5)`.
- Kích thước: `(2, 3)`, không phải half-extents.

Nếu một API lưu tâm và nửa kích thước `h`, cách đổi là `min = center - h`, `max = center + h`. Không đưa kích thước đầy đủ vào chỗ half-extents, vì collider sẽ rộng gấp đôi trên mỗi trục.

Hộp suy biến có thể có `minX == maxX`. Theo mô hình miền đóng, nó còn là một đoạn, mặt phẳng hữu hạn hoặc một điểm. Phòng thử chấp nhận trường hợp ấy. Nó **không dùng hộp rỗng có min lớn hơn max** làm giá trị sentinel. Hộp không hợp lệ bị từ chối ngay lúc tạo.

### Điểm–AABB: đúng trên mọi trục

Điểm `P` thuộc AABB `B` khi và chỉ khi:

`B.min[i] <= P[i] <= B.max[i]` với mọi trục `i`.

Trong 2D phải thỏa cả X và Y; trong 3D phải thỏa thêm Z. Dùng phép **AND**, không phải OR. Chỉ một trục tách nhau là đủ kết luận không giao.

Với `B = [0, 2] × [1, 4]`:

| Điểm | Kiểm tra | Kết luận miền đóng |
| --- | --- | --- |
| `(1, 3)` | Nằm giữa hai biên trên cả hai trục | Có giao |
| `(2, 4)` | Bằng biên lớn nhất trên cả hai trục | Có giao tại góc |
| `(2.1, 3)` | X vượt `maxX` dù Y hợp lệ | Không giao |
| `(1, 0)` | Y nhỏ hơn `minY` dù X hợp lệ | Không giao |

Một số API chọn miền nửa mở để chia lưới, chẳng hạn nhận cạnh nhỏ nhất và loại cạnh lớn nhất. Cách đó hữu ích để một điểm biên chỉ thuộc một ô. Nó không “sai”, nhưng khác hợp đồng đóng. Tài liệu Godot `AABB.has_point()` nêu quy ước loại một số mặt, còn `AABB.intersects()` loại tiếp xúc biên; `Rect2.intersects()` có tham số `include_borders`. Vì vậy cần kiểm tra API cụ thể thay vì suy rằng tên “contains” hay “intersects” luôn có cùng nghĩa. [Godot AABB](https://docs.godotengine.org/en/stable/classes/class_aabb.html), [Godot Rect2](https://docs.godotengine.org/en/stable/classes/class_rect2.html).

### AABB–AABB: kiểm tra khoảng chồng trên từng trục

Hai khoảng đóng `[aMin, aMax]` và `[bMin, bMax]` giao nhau khi:

`aMin <= bMax && aMax >= bMin`.

Do đó, hai AABB giao nếu điều kiện này đúng trên **mọi trục**. Có thể lập trình theo chiều ngược lại: gặp bất kỳ trục nào có `aMax < bMin` hoặc `bMax < aMin` thì trả `false`; nếu không gặp trục tách nào thì trả `true`.

Ví dụ `A = [0, 2] × [0, 2]`, `B = [2, 4] × [1, 3]`:

- X giao tại đúng `x = 2`.
- Y giao trên đoạn `[1, 2]`.
- Hai hộp có điểm chung nên phép thử đóng trả `true`.
- Diện tích phần giao bằng 0. Vì thế `true` không có nghĩa hai vật đã xuyên nhau một vùng có diện tích dương.

Nếu yêu cầu là phần giao có diện tích hoặc thể tích dương, cần đặt một phép thử riêng với điều kiện chồng **nghiêm ngặt** và xử lý các hộp suy biến. Không thay toàn bộ `<=` bằng `<` rồi cho rằng chính sách mới đã đầy đủ cho mọi loại hình.

### Điểm–đĩa tròn hoặc điểm–khối cầu

Với tâm `C`, bán kính không âm `r`, tính:

`d² = Σ(P[i] - C[i])²`.

Điểm nằm trong hoặc trên miền khi `d² <= r²`. Trong 2D có hai số hạng, trong 3D có ba số hạng. Không cần lấy căn bậc hai chỉ để so sánh hai độ dài không âm.

Ví dụ `C = (0, 0)`, `r = 5`, `P = (3, 4)`:

`d² = 3² + 4² = 25`, `r² = 25` nên điểm nằm trên biên và được nhận.

Sai lầm dễ bỏ qua là so `d² <= r`. Vế trái có đơn vị mét vuông, vế phải là mét. Với `r = 1`, lỗi có thể bị che vì `1² == 1`; hãy kiểm tra thêm bán kính khác 1.

### Hai đĩa tròn hoặc hai khối cầu

Hai miền đặc có điểm chung khi khoảng cách giữa tâm không lớn hơn tổng hai bán kính:

`distanceSquared(CA, CB) <= (rA + rB)²`.

Điều kiện vẫn đúng nếu một miền nằm hoàn toàn trong miền kia. Nếu hai tâm bằng nhau, không cần tính vector hướng chuẩn hóa để trả lời boolean. Bán kính 0 là một điểm; bán kính âm là dữ liệu không hợp lệ của chương trình này.

Trong 3D, không được bỏ khoảng cách theo độ cao chỉ vì hình ảnh trông chồng lên nhau trên màn hình. Hai khối cầu tâm `(0, 0, 0)` và `(0, 0, 3)`, mỗi bán kính 1, không giao dù có thể cùng một vị trí chiếu 2D.

## 3. Đĩa tròn–hộp và khối cầu–hộp bằng điểm gần nhất

### Tại sao chỉ so tâm và bán kính theo từng trục chưa đủ?

Xét hộp `B = [0, 2] × [0, 2]`, đĩa tâm `C = (3, 3)`, bán kính 1.

Nếu chỉ mở rộng mỗi cạnh hộp thêm 1 rồi kiểm tra tâm trong `[−1, 3] × [−1, 3]`, ta sẽ nhận tâm `(3, 3)`. Nhưng khoảng cách từ tâm tới góc `(2, 2)` là `sqrt(2)`, lớn hơn 1. Đĩa không chạm hộp.

Hộp được nới theo trục có các góc vuông lớn hơn vùng tiếp cận Euclid thật. Nó có thể dùng làm **bộ lọc ứng viên bảo thủ**, nhưng chưa phải phép thử chính xác đĩa–hộp.

### Kẹp từng tọa độ để tìm điểm gần nhất

Điểm gần nhất `Q` trên hộp tới tâm `C` được tính độc lập theo từng trục:

`Q[i] = clamp(C[i], B.min[i], B.max[i])`.

Sau đó kiểm tra `distanceSquared(C, Q) <= r²`.

- Nếu tâm nằm ngoài cạnh phải nhưng còn trong khoảng Y, `Q` nằm trên cạnh phải.
- Nếu tâm vượt cả X và Y, `Q` là góc gần nhất.
- Nếu tâm nằm trong hộp, `Q == C`, khoảng cách bằng 0 và hai miền giao.
- Trong 3D, cùng phép kẹp chọn được điểm trên mặt, cạnh hoặc góc gần nhất.

Lý do phép kẹp hoạt động: bình phương khoảng cách tới điểm `Q` là tổng các phần theo trục. Mỗi tọa độ bị ràng buộc trong một khoảng độc lập; chọn tọa độ gần nhất trong từng khoảng sẽ tối thiểu hóa từng phần, rồi tối thiểu hóa cả tổng.

| Hộp `[0,2] × [0,2]` | Tâm, bán kính | Điểm gần nhất | `d²` so với `r²` | Kết quả |
| --- | --- | --- | --- | --- |
| Chạm giữa cạnh | `(3,1)`, `r=1` | `(2,1)` | `1 <= 1` | Giao |
| Cách góc quá xa | `(3,3)`, `r=1` | `(2,2)` | `2 > 1` | Không giao |
| Chạm góc theo tam giác 3–4–5 | `(5,6)`, `r=5` | `(2,2)` | `25 <= 25` | Giao |
| Tâm ở trong | `(1,1)`, `r=0.2` | `(1,1)` | `0 <= 0.04` | Giao |

Đừng dùng `Q - C` làm pháp tuyến rồi chuẩn hóa vô điều kiện. Khi tâm ở trong hộp, vector ấy bằng 0. Việc xác định hướng thoát ra cần chọn mặt, khoảng xuyên và chính sách riêng; boolean trong bài không cung cấp lời giải va chạm ấy.

### Một luồng truy vấn có thể giải thích

```mermaid
flowchart TD
    A["Nhận hai hình từ cùng snapshot"] --> B["Xác minh số chiều, dữ liệu và đơn vị"]
    B --> C["Chọn cặp điểm, hộp hoặc miền tròn"]
    C --> D["Điểm và hộp hoặc hai hộp: kiểm tra các khoảng"]
    C --> J["Điểm và miền tròn: so khoảng cách tâm với bán kính"]
    C --> K["Hai điểm: so bằng nhau trên mọi tọa độ"]
    C --> E["Hai miền tròn: so khoảng cách tâm với tổng bán kính"]
    C --> F["Miền tròn và hộp: kẹp tâm vào hộp"]
    F --> G["So bình phương khoảng cách với bán kính bình phương"]
    D --> H["Trả boolean theo quy ước chạm biên"]
    J --> H
    K --> H
    E --> H
    G --> H
    H --> I["Luật chơi tự quyết định hệ quả, không sửa trong truy vấn"]
```

## 4. Ví dụ hoàn chỉnh: bàn thử hình học của trạm giao kiện

### Phạm vi và đầu ra

Ta tạo một phòng thử dòng lệnh, không cần thư viện engine. Nó nhận hình học 2D/3D đã ở cùng không gian, chạy từng phép thử, kiểm tra tính đối xứng và in bảng kết quả. Các con số của trạm giao kiện là dữ liệu tự xây để học, không phải cấu hình collider mặc định của engine nào.

Hợp đồng của mã:

1. `point([x,y])` hoặc `point([x,y,z])` tạo điểm.
2. `box(min,max)` tạo AABB, không tự đổi chỗ đầu mút sai.
3. `ball(center,r)` tạo đĩa tròn khi có hai tọa độ, khối cầu khi có ba tọa độ.
4. Mọi miền đều đóng, kể cả bán kính hoặc kích thước bằng 0.
5. Tọa độ và bán kính hữu hạn, giá trị tuyệt đối không quá `1_000_000` m. Đây là giới hạn của phòng thử nhằm giữ các phép bình phương trong miền tính an toàn, không phải một ngưỡng chính xác phổ quát.
6. Không có dung sai ngầm và không tự ép chuỗi thành số. Dữ liệu sai gây ngoại lệ, không biến thành kết quả “không giao”.
7. Hình được sao chép, đóng băng và đăng ký lúc tạo. Truy vấn chỉ nhận hình tạo bởi ba hàm này, không nhận object giả mạo hay object mutable từ bên ngoài.

Lưu nguyên khối dưới đây thành `intersection-lab.cjs`, chạy bằng Node.js hiện đại: `node intersection-lab.cjs`. Phòng thử bao gồm phần tạo dữ liệu, bộ chọn phép thử, các ca nghiệm thu và minh họa giới hạn lấy mẫu; không cần thêm tệp.

```javascript
"use strict";
const assert = require("node:assert/strict");

const LIMIT = 1_000_000;
const constructed = new WeakSet();

function finiteNumber(value, name, nonnegative = false) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new TypeError(`${name}: finite number required`);
  }
  if (Math.abs(value) > LIMIT || (nonnegative && value < 0)) {
    throw new RangeError(`${name}: outside lab range`);
  }
  return value;
}

function vector(values, name) {
  if (!Array.isArray(values) || ![2, 3].includes(values.length)) {
    throw new TypeError(`${name}: dimension must be 2 or 3`);
  }
  const copy = Array.from(values, (v, i) => finiteNumber(v, `${name}[${i}]`));
  return Object.freeze(copy);
}

function register(record) {
  const result = Object.freeze(record);
  constructed.add(result);
  return result;
}

function point(values) {
  const p = vector(values, "point");
  return register({ kind: "point", dim: p.length, p });
}

function box(minValues, maxValues) {
  const min = vector(minValues, "min");
  const max = vector(maxValues, "max");
  if (min.length !== max.length) {
    throw new TypeError("box: dimension mismatch");
  }
  if (min.some((v, i) => v > max[i])) {
    throw new RangeError("box: min must not exceed max");
  }
  return register({ kind: "box", dim: min.length, min, max });
}

function ball(centerValues, radius) {
  const center = vector(centerValues, "center");
  const r = finiteNumber(radius, "radius", true);
  return register({ kind: "ball", dim: center.length, center, r });
}

function requireShape(shape) {
  if (!constructed.has(shape)) {
    throw new TypeError("shape: use point, box or ball constructor");
  }
}

function distanceSquared(a, b) {
  let sum = 0;
  for (let i = 0; i < a.length; i += 1) {
    const delta = a[i] - b[i];
    sum += delta * delta;
  }
  return sum;
}

function pointBox(p, b) {
  return p.every((v, i) => b.min[i] <= v && v <= b.max[i]);
}

function pointBall(p, b) {
  return distanceSquared(p, b.center) <= b.r * b.r;
}

function boxBox(a, b) {
  for (let i = 0; i < a.dim; i += 1) {
    if (a.max[i] < b.min[i] || b.max[i] < a.min[i]) return false;
  }
  return true;
}

function ballBall(a, b) {
  const reach = a.r + b.r;
  return distanceSquared(a.center, b.center) <= reach * reach;
}

function ballBox(a, b) {
  const nearest = a.center.map((v, i) =>
    Math.min(b.max[i], Math.max(b.min[i], v))
  );
  return distanceSquared(a.center, nearest) <= a.r * a.r;
}

function intersects(a, b) {
  requireShape(a);
  requireShape(b);
  if (a.dim !== b.dim) throw new TypeError("query: dimension mismatch");

  if (a.kind === "point") {
    if (b.kind === "point") return a.p.every((v, i) => v === b.p[i]);
    return b.kind === "box" ? pointBox(a.p, b) : pointBall(a.p, b);
  }
  if (b.kind === "point") return intersects(b, a);
  if (a.kind === "box" && b.kind === "box") return boxBox(a, b);
  if (a.kind === "ball" && b.kind === "ball") return ballBall(a, b);
  return a.kind === "ball" ? ballBox(a, b) : ballBox(b, a);
}

const b2 = box([0, 0], [2, 2]);
const b3 = box([0, 0, 0], [2, 2, 2]);
const checks = [
  ["point inside box", point([1, 1]), b2, true],
  ["point at max corner", point([2, 2]), b2, true],
  ["point just outside", point([2.000001, 1]), b2, false],
  ["same point", point([1, 2]), point([1, 2]), true],
  ["different points", point([1, 2]), point([1, 2.1]), false],
  ["point on circle", point([3, 4]), ball([0, 0], 5), true],
  ["point outside circle", point([3, 4.1]), ball([0, 0], 5), false],
  ["boxes touch edge", b2, box([2, 1], [4, 3]), true],
  ["boxes separate on x", b2, box([2.01, 1], [4, 3]), false],
  ["contained box", b2, box([0.5, 0.5], [1, 1]), true],
  ["circles touch", ball([0, 0], 1), ball([3, 0], 2), true],
  ["concentric solids", ball([0, 0], 1), ball([0, 0], 3), true],
  ["circle touches face", ball([3, 1], 1), b2, true],
  ["circle misses corner", ball([3, 3], 1), b2, false],
  ["circle touches corner", ball([5, 6], 5), b2, true],
  ["zero radius inside", ball([1, 1], 0), b2, true],
  ["zero-width box", point([1, 1]), box([1, 0], [1, 2]), true],
  ["sphere touches face", ball([1, 1, 3], 1), b3, true],
  ["sphere misses corner", ball([3, 3, 3], 1), b3, false],
  ["spheres touch", ball([0, 0, 0], 2), ball([0, 3, 4], 3), true],
  ["3D boxes separate z", b3, box([0, 0, 3], [2, 2, 4]), false],
  ["point sphere on flat box", ball([1, 1, 0], 0),
    box([0, 0, 0], [2, 2, 0]), true],
];

const before = JSON.stringify(checks);
let assertions = 0;
const rows = checks.map(([name, a, b, expected]) => {
  const actual = intersects(a, b);
  assert.equal(actual, expected, name);
  assert.equal(intersects(b, a), expected, `${name}: symmetry`);
  assertions += 2;
  return { name, actual, expected };
});
assert.equal(JSON.stringify(checks), before, "queries must not mutate shapes");
assertions += 1;

const source = [1, 1];
const frozenPoint = point(source);
source[0] = 99;
assert.equal(intersects(frozenPoint, b2), true, "constructor copies input");
assert.throws(() => { frozenPoint.p[0] = 99; }, TypeError);
assert.throws(() => box([2, 0], [1, 1]), RangeError);
assert.throws(() => ball([0, 0], -1), RangeError);
assert.throws(() => point([NaN, 0]), TypeError);
assert.throws(() => point([Infinity, 0]), TypeError);
assert.throws(() => point(["1", 0]), TypeError);
assert.throws(() => point([LIMIT + 1, 0]), RangeError);
assert.throws(() => intersects(point([0, 0]), point([0, 0, 0])), TypeError);
assert.throws(() => intersects({ kind: "point", p: [0, 0] }, b2), TypeError);
assertions += 10;

const start = point([-1, 1]);
const end = point([3, 1]);
assert.equal(intersects(start, b2), false);
assert.equal(intersects(end, b2), false);
assertions += 2;

console.table(rows);
console.log(`PASS ${assertions} assertions; closed-set snapshot queries.`);
console.log("A path from (-1,1) to (3,1) crosses the box, even though both samples miss.");
```

### Kết quả và cách đọc

Chương trình in 22 dòng kiểm tra và `PASS 57 assertions`. Mỗi cặp được thử cả `A,B` lẫn `B,A`; các kiểm tra còn lại bảo vệ bất biến, sao chép đầu vào và từ chối dữ liệu sai.

Một số kết quả quan trọng:

| Dòng | Kết quả | Điều được kiểm chứng |
| --- | --- | --- |
| `point at max corner` | `true` | Bộ truy vấn dùng miền đóng chứ không dùng ô lưới nửa mở |
| `circle misses corner` | `false` | Không nhầm hộp mở rộng theo trục với khoảng cách Euclid |
| `concentric solids` | `true` | Kiểm tra miền đặc, không kiểm tra riêng đường bao |
| `sphere misses corner` | `false` | Có xét đủ ba thành phần khoảng cách |
| `zero radius inside` | `true` | Bán kính 0 được định nghĩa nhất quán như một điểm |
| Cặp khác số chiều | Ném `TypeError` | Không âm thầm coi dữ liệu khác miền là “không giao” |

Dòng cuối chỉ minh họa giới hạn snapshot. Đoạn từ `(-1,1)` tới `(3,1)` đi xuyên qua hộp `[0,2] × [0,2]`. Hai phép thử điểm ở đầu và cuối đều không giao. Chương trình không tuyên bố đã phát hiện chuyển động liên tục của đoạn đó.

### Những quyết định thiết kế cần giữ

**Thứ nhất, bộ truy vấn là hàm đọc.** Không tăng điểm, xóa vật hay phát âm trong `intersects`. Một hệ thống khác có thể dùng nó cho highlight, thu thập hoặc chặn thao tác mà không bị tác dụng phụ ngầm. Nếu nhiều hệ thống cùng hỏi ở một tick, kết quả hình học vẫn như nhau.

**Thứ hai, constructor là ranh giới dữ liệu.** `NaN` làm nhiều so sánh trả `false`; nếu không kiểm tra đầu vào, lỗi tải cấu hình có thể biểu hiện như “vật phẩm không nhặt được”. Phòng thử dừng bằng ngoại lệ thay vì giấu nguyên nhân. Trong game, adapter có thể ghi lỗi và bỏ đối tượng không hợp lệ theo chính sách, nhưng phải phân biệt lỗi với kết quả hình học hợp lệ.

**Thứ ba, một kernel dùng được cho cả 2D lẫn 3D mà không đánh tráo đại lượng.** Số chiều được lưu và kiểm tra. Công thức điểm gần nhất và tổng bình phương được dùng theo đúng chiều, còn tên hiển thị có thể là circle hoặc sphere.

**Thứ tư, không ngầm làm tròn kết quả.** Mã mẫu dùng so sánh trực tiếp trên các số đang được lưu, không hứa trả lời hình học thực chính xác tuyệt đối sát mọi biên. Các giá trị mẫu chạm biên chủ yếu chọn từ số nguyên hoặc cấu hình dễ kiểm tra. Nếu engine dùng float32, phải nghiệm thu lại cùng dữ kiện trên kiểu số và đường cập nhật thực của nó.

**Thứ năm, trạng thái suy biến được định nghĩa thay vì bỏ qua.** Điểm, hộp phẳng và bán kính 0 có ý nghĩa tập hợp rõ. Một game có thể cấm collider như vậy; khi đó phải từ chối từ lúc tạo. Không để một phần mã coi nó là rỗng, phần khác coi nó là còn tương tác.

## 5. Tích hợp vào mô phỏng mà không làm sai câu hỏi

### Cùng snapshot, cùng không gian

Một đường dữ liệu nên rõ như sau:

1. Mô phỏng chốt transform của các đối tượng ở tick hiện tại.
2. Adapter tạo hình world-space từ transform và cấu hình collider.
3. Hệ truy vấn chạy với cùng snapshot ấy.
4. Luật lọc theo layer, quyền tương tác, trạng thái còn sống và điều kiện nhiệm vụ.
5. Luật ghi hệ quả một lần theo danh tính tương tác.
6. Renderer biểu diễn snapshot và sự kiện đã xác nhận.

Phép giao hình học không tự xét layer, người sở hữu, vùng đang tải hay quyền nhận vật phẩm. `true` chỉ là một điều kiện trong luật. Nếu vật đã được thu thập ở tick trước, việc hình vẫn chồng lên vị trí cũ không được cấp thưởng lần nữa.

Một cách tổ chức đơn giản là giữ `collectedItemIds` hoặc trạng thái `available/collected` ở nơi quyết định luật. Kiểm tra hình học nhiều lần vẫn an toàn vì nó không thay đổi các trạng thái này. Không dùng màu nút, thời điểm hoạt ảnh kết thúc hay việc âm thanh đã phát để chứng minh giao dịch được chốt.

### Hộp quay và scale không đều

AABB luôn song song với các trục của **hệ mà nó đang được lưu**. Hộp local của một vật quay thường không còn là hộp song song trục trong world.

- Có thể biến đổi tất cả 4 góc trong 2D hoặc 8 góc trong 3D rồi lấy min/max world để dựng một AABB bao ngoài mới.
- AABB bao ngoài có thể giao dù các hình thật chưa giao. Đây là ứng viên cho bước thử chính xác hơn, không phải bằng chứng cuối cho mọi loại tương tác.
- Chỉ biến đổi hai góc `min` và `max` là không đủ khi có quay hoặc shear; có thể bỏ mất cực trị ở các góc khác.
- Với một điểm và hộp quay có biến đổi nghịch đảo hợp lệ, có thể đổi điểm về local rồi thử với hộp local.
- Không áp cách “đổi tâm về local, giữ nguyên bán kính” cho mọi phép scale. Scale không đều biến circle/sphere thành ellipse/ellipsoid, nên phép thử bán kính cũ sẽ trả lời một hình khác.

Nếu thiết kế cần va chạm với hộp quay chính xác, hãy chọn OBB/SAT hoặc truy vấn collider của engine phù hợp. Không sửa công thức AABB bằng vài phép `sin/cos` rời rạc rồi tiếp tục gọi nó là hộp song song trục.

### Snapshot không phải quét chuyển động

Một bước mô phỏng dài có thể đưa một vật từ phía này sang phía kia của vùng mỏng mà không có snapshot nào nằm trong vùng. Tăng tần suất mô phỏng có thể giảm rủi ro nhưng không phải chứng minh không bỏ sót.

Với chuyển động nhanh cần xem xét tùy bài toán:

- Đoạn đường của điểm với vùng cần đi qua.
- Quét circle/sphere/capsule thay vì chỉ thử hình ở vị trí cuối.
- Continuous collision detection của engine cùng chính sách và giới hạn phù hợp.

Bài này chỉ xây dựng phép thử tĩnh. Không dùng boolean ở vị trí cuối để tuyên bố một vật đã “không va vào gì” trên cả quãng đường.

### Tolerance cần có ý nghĩa và đơn vị

Một hằng số cộng vào mọi phép so sánh có thể làm phép thử dễ đậu nhưng sai nghĩa:

- `distanceSquared <= r*r + 0.01` tăng diện tích ngưỡng, không tăng bán kính đúng 1 cm.
- Nếu muốn một vùng nhặt rộng hơn `s` mét, thiết kế bán kính mới `r + s`, sau đó so với `(r + s)²`.
- Nếu muốn chống nhấp nháy khi ra/vào vùng, có thể dùng ngưỡng vào/ra khác nhau có chủ đích; đó là stateful hysteresis ở lớp tương tác, không phải dấu so sánh tùy tiện trong kernel.
- Nếu muốn sai số số học của một phép tính, chọn độ chính xác, miền dữ liệu và ca thử thích hợp; không đồng nhất sai số số học với khoảng cách dễ thao tác của người chơi.

Hai đối tượng đã nhận là giao ở một hình ảnh nhưng bị từ chối ở tick sau có thể do snapshot lệch, phép nội suy renderer hoặc dung sai không nhất quán. Cần ghi cả tâm, bán kính, min/max, tick và hệ tọa độ trước khi thay hằng số.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao kết quả lệch | Cách kiểm chứng và sửa |
| --- | --- | --- |
| Dùng OR giữa các trục hộp | Chỉ cần gần trên một trục đã bị nhận | Chọn hai hộp trùng X nhưng tách Y, xác nhận phải `false`; dùng AND hoặc thoát sớm khi có trục tách |
| So khoảng cách bình phương với bán kính chưa bình phương | Hai vế khác đơn vị, lỗi bị che ở `r=1` | Dùng ca bán kính 5 và tam giác 3–4–5; so `d²` với `r²` |
| Circle–box chỉ kiểm tra tâm với hộp nới rộng | Vùng góc nới vuông lớn hơn vùng tiếp cận thật | Dùng tâm `(3,3)`, `r=1`, hộp `[0,2]²`; tính điểm gần nhất rồi so khoảng cách |
| Hai hình chứa nhau bị coi là không giao | Đang dùng điều kiện giao bề mặt cho collider đặc | Thử hai ball đồng tâm, bán kính 1 và 3; chốt rõ miền đặc hay đường bao |
| Coi kết quả giao là một pháp tuyến hoặc lực đẩy | Boolean không chứa hướng thoát hay độ xuyên | Giữ truy vấn boolean; yêu cầu dữ liệu tiếp xúc từ thuật toán/engine khác nếu cần response |
| Dữ liệu lỗi được trả thành `false` | `NaN`, chiều sai hoặc min/max đảo làm hỏng điều kiện mà không báo nguồn | Kiểm tra dữ liệu tại ranh giới và tách lỗi khỏi kết quả truy vấn hợp lệ |

Các ca nhỏ không thay thế playtest. Chúng bảo vệ nghĩa toán học đã chọn để khi cảm giác nhặt vật còn khó, nhóm có thể điều chỉnh hình tương tác hoặc cách hiển thị dựa trên luật ổn định thay vì sửa lỗi hình học bằng cảm giác.

## Bài thực hành

### Bài 1. Chạm cạnh, chứa và chỉ chạm góc

Trong cùng hệ 2D, hộp `B` có `min=(0,0)`, `max=(4,2)`. Dùng miền đóng, đơn vị mét. Không thêm tolerance.

- Kiểm tra điểm `P1=(4,1)` và `P2=(4.01,1)` với B.
- Kiểm tra đĩa `C1`, tâm `(5,3)`, bán kính 1, với B.
- Kiểm tra đĩa `C2`, tâm `(5,3)`, bán kính 1.5, với B.
- Kiểm tra hộp `K`, min `(4,2)`, max `(6,3)`, với B.

Nộp bảng gồm loại cặp, đại lượng trung gian và kết quả. Giải thích vì sao `K` giao B không đồng nghĩa nó được đặt hoàn toàn trong B.

### Bài 2. Đưa phép đo sang ba chiều

Một vùng nhận có AABB `min=(0,0,0)`, `max=(2,2,2)`.

- Khối cầu S có tâm `(3,3,2)`, bán kính 1.4. Tính điểm gần nhất, `d²`, `r²` và kết luận.
- Dời tâm của S tới `(3,2,2)`, giữ bán kính. Tính lại.
- Một khối cầu T có tâm `(0,0,5)`, bán kính 2. Một khối cầu U có tâm `(0,0,0)`, bán kính 3. Kiểm tra giao miền đặc và cho biết dạng tiếp xúc.
- Đề xuất một cặp cầu có cùng vị trí chiếu XY nhưng không giao.

Nộp số trung gian đủ để người khác kiểm tra mà không cần ảnh renderer.

### Bài 3. Phân biệt phép thử snapshot với hợp đồng gameplay

Một token được mô phỏng như điểm. Ở tick 10 nó tại `(-1,1)`, ở tick 11 tại `(3,1)`. Vùng nhặt đóng là hộp `[0,2] × [0,2]`. Luật yêu cầu ghi nhận token nếu đường chuyển động của nó trong tick đi qua vùng, nhưng chỉ ghi nhận một lần cho mỗi token.

- Hai phép thử điểm–hộp tại snapshot đầu/cuối trả gì?
- Vì sao không được dùng hai giá trị ấy để kết luận không có lần đi qua?
- Nêu loại truy vấn cần bổ sung, không cần triển khai.
- Giả sử một phép quét đã xác nhận token `T7` đi qua ở tick 11 và báo lại cùng kết quả ở tick 12. Thiết kế trạng thái nhỏ nhất để chỉ tăng điểm một lần. Cho biết kernel `intersects` có nên trực tiếp tăng điểm không.

### Bài 4. Thiết kế adapter đơn vị và vùng nhặt mở rộng

Một nguyên mẫu 2D lưu hình tương tác local theo pixel, nhưng kernel chỉ nhận mét. Dữ kiện độc lập cho bài này:

- Hộp world `B` có `min=(0,0)`, `max=(2,2)` m, miền đóng.
- Đĩa local có tâm `(50,50)` px, bán kính `25` px; `100 px = 1 m` trước scale.
- Transform chỉ có scale đều `2` và tịnh tiến world `(2,0)` m, không quay; hai hệ có cùng chiều trục Y. Đổi đơn vị rồi scale, sau đó cộng tịnh tiến vào tâm.
- Thiết kế mới thêm độ với tới `s=0.5` m vào bán kính **world**, sau transform. Đây là luật tương tác, không phải dung sai số học.

Nộp công thức và hình world trước/sau khi thêm độ với tới; tính điểm gần nhất, `d²`, bình phương ngưỡng và kết quả với B. Viết hàm `spriteBall2D(centerPx, radiusPx, reachM=0)` dùng các constructor của phòng thử; hàm phải từ chối bán kính pixel âm và tọa độ `NaN`, không âm thầm trả `false`. Kèm sáu assertion: tâm world, bán kính gốc, kết quả gốc, kết quả mở rộng và hai đầu vào lỗi. Giải thích vì sao cộng `0.5` vào `r²` không thực hiện đúng yêu cầu.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.**

| Cặp | Đại lượng kiểm tra | Kết quả |
| --- | --- | --- |
| P1–B | `0 <= 4 <= 4`, `0 <= 1 <= 2` | `true`, điểm trên cạnh phải được nhận |
| P2–B | `4.01 > 4` | `false`, một trục tách là đủ |
| C1–B | Điểm gần nhất `(4,2)`; `d²=1²+1²=2`; `r²=1` | `false` |
| C2–B | Cùng điểm gần nhất và `d²=2`; `r²=2.25` | `true` |
| K–B | X giao tại 4, Y giao tại 2 | `true`, giao chỉ tại `(4,2)` |

K còn chứa các điểm có X lớn hơn 4 và Y lớn hơn 2, nên không nằm hoàn toàn trong B. Với câu hỏi đặt vừa K vào B, phải kiểm tra từng biên min/max của K so với B; kết quả phép chứa là `false`.

**Bài 2.**

- S ban đầu: `Q=(2,2,2)`, `d²=1+1+0=2`, `r²=1.96`. Vì `2 > 1.96`, không giao.
- Sau khi dời tâm: `Q=(2,2,2)`, `d²=1`, `r²=1.96`. Có giao. Việc tâm có Y bằng mặt trên không làm bỏ phép đo X.
- T–U: khoảng cách tâm là 5, tổng bán kính là 5; bình phương hai bên đều 25. Hai miền đặc tiếp xúc ngoài tại một điểm trên trục Z, không có thể tích giao dương.
- Ví dụ khác: hai cầu tâm `(0,0,0)` và `(0,0,3)`, cùng bán kính 1. XY trùng nhưng `d²=9 > (1+1)²=4`, nên không giao.

**Bài 3.** Cả hai snapshot trả `false`: X ở đầu nhỏ hơn 0, X ở cuối lớn hơn 2. Tuy nhiên, đường đoạn nối hai vị trí có Y bằng 1 và đi qua X từ 0 tới 2, nên có phần nằm trong vùng. Cần bổ sung giao đoạn–hộp hoặc phép quét phù hợp cho token có kích thước. Không chỉ tăng collider rồi cho rằng đã chứng minh đường đi đúng.

Lớp luật có thể giữ một tập `countedTokenIds`. Khi nhận kết quả quét đã xác minh cho `T7`, kiểm tra ID chưa nằm trong tập; nếu chưa thì thêm ID và tăng điểm trong cùng một bước quyết định. Tick 12 thấy `T7` đã được ghi nên không tăng lại. Nếu hệ có nhiều phiên, danh tính hoặc phạm vi tập phải phân biệt phiên để kết quả cũ không cập nhật phiên mới. Kernel boolean chỉ đọc hình học, không tự tăng điểm, vì kết quả hình học không thay thế quyền chốt luật.

**Bài 4.** Tâm world là `(2,0) + 2 × (50,50)/100 = (3,1)` m. Bán kính gốc là `2 × 25/100 = 0.5` m; tịnh tiến không đổi bán kính. Điểm gần nhất trên B là `Q=(2,1)`, nên `d²=1` m². Ban đầu `r²=0.25` m², do đó không giao. Sau khi thêm độ với tới, `r'=0.5+0.5=1` m, `r'²=1` m²: hai miền vừa chạm cạnh, kết quả là `true`.

Có thể nối đoạn sau vào cuối chương trình phòng thử; nó dùng lại `vector`, `finiteNumber`, `ball`, `box`, `intersects` và `assert` đã định nghĩa, không cần engine hay tệp khác:

```javascript
function spriteBall2D(centerPx, radiusPx, reachM = 0) {
  const local = vector(centerPx, "centerPx");
  if (local.length !== 2) throw new TypeError("sprite: 2D required");
  const radius = finiteNumber(radiusPx, "radiusPx", true);
  const reach = finiteNumber(reachM, "reachM", true);
  const worldCenter = [2 + 2 * local[0] / 100, 2 * local[1] / 100];
  return ball(worldCenter, 2 * radius / 100 + reach);
}

const adapterBox = box([0, 0], [2, 2]);
const originalPickup = spriteBall2D([50, 50], 25);
const expandedPickup = spriteBall2D([50, 50], 25, 0.5);
assert.deepEqual(originalPickup.center, [3, 1]);
assert.equal(originalPickup.r, 0.5);
assert.equal(intersects(originalPickup, adapterBox), false);
assert.equal(intersects(expandedPickup, adapterBox), true);
assert.throws(() => spriteBall2D([50, 50], -25), RangeError);
assert.throws(() => spriteBall2D([NaN, 50], 25), TypeError);
console.log("PASS 6 adapter assertions.");
```

Cách `r²+0.5` vừa trộn m² với m, vừa cho ngưỡng `0.75` trong bộ số này, nên vẫn loại `d²=1`. Phải cộng khoảng cách vào bán kính rồi mới bình phương. Adapter chỉ chuyển dữ liệu và tạo hình bất biến; luật điểm thưởng vẫn ở ngoài. Các giá trị pixel cũng chịu giới hạn đầu vào của phòng thử qua `vector`/`finiteNumber`; đây là hợp đồng của adapter mẫu, không phải giới hạn pixel chung của engine.

</details>

## Câu hỏi tự kiểm tra

1. Hai hộp chỉ chạm tại một góc trả `true` theo hợp đồng bài này. Có thể suy ra phần giao có diện tích hoặc thể tích dương không? Vì sao?
2. Vì sao điều kiện `d <= rA+rB` đúng cho hai đĩa đặc nhưng không đủ để kết luận hai đường bao tròn có giao điểm?
3. Khi tâm một ball nằm trong hộp, phép kẹp trả điểm nào? Vì sao không thể luôn chuẩn hóa vector từ tâm tới điểm ấy để tìm hướng đẩy?
4. Có thể chỉ biến đổi hai góc `min` và `max` của AABB local để lấy AABB world sau khi quay không? Cần làm gì và kết quả đó có chứng minh hai hình thật giao không?
5. Vì sao dùng `intersects` nhiều lần trong cùng tick không nên tự phát âm thanh hoặc cộng điểm? Nơi nào phải quyết định hệ quả?
6. Nếu thư viện engine loại cạnh lớn nhất trong phép chứa điểm, cần sửa toàn bộ luật sang miền nửa mở hay có lựa chọn khác? Nêu cách kiểm chứng adapter mà không dựa vào tên API.

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không.** Miền đóng chỉ yêu cầu ít nhất một điểm chung. Chạm một góc có diện tích/thể tích giao bằng 0; yêu cầu giao có độ đo dương cần một phép thử khác với hợp đồng rõ ràng.
2. Điều kiện ấy nhận cả trường hợp một đĩa nằm hẳn trong đĩa kia. Với đường bao cần thêm `d >= |rA-rB|`; hai đường tròn đồng tâm khác bán kính không gặp nhau dù hai miền đặc có giao. Trường hợp đồng tâm có bán kính chung dương có vô số điểm chung; nếu cả hai bán kính bằng 0 thì chỉ có một điểm chung. API trả điểm giao cần diễn giải riêng các trường hợp ấy.
3. Điểm gần nhất chính là tâm, nên vector chênh lệch bằng 0 và không có hướng chuẩn hóa xác định. Hướng đẩy cần thông tin mặt/độ xuyên và chính sách xử lý tiếp xúc, không thể rút ra từ boolean.
4. **Không.** Phải biến đổi đủ 4 góc trong 2D hoặc 8 góc trong 3D rồi lấy cực trị; hai góc cũ có thể không còn là cực trị sau quay. AABB world là hộp bao bảo thủ, nên `true` chỉ tạo ứng viên nếu hình thật là hộp quay; bước chính xác vẫn cần hình và thuật toán phù hợp.
5. Nhiều hệ thống có thể đọc cùng một cặp hình mà không có tương tác mới. Tác dụng phụ trong kernel sẽ nhân đôi phần thưởng/âm thanh. Lớp luật kiểm tra điều kiện gameplay, trạng thái đã xử lý và danh tính tương tác rồi chốt một hệ quả; renderer/âm thanh chỉ biểu diễn sự kiện đã chốt.
6. Không buộc đổi luật chỉ để giống API. Có thể viết adapter giữ hợp đồng đóng hoặc chủ động đổi hợp đồng toàn hệ thống nếu đó là yêu cầu thiết kế. Viết test tại cạnh nhỏ nhất, cạnh lớn nhất, góc, điểm ngay ngoài và hình suy biến; đối chiếu tài liệu đúng phiên bản rồi kiểm tra kết quả thực, không bù tùy tiện bằng một epsilon.

</details>

## Checklist nghiệm thu bộ truy vấn giao nhau

- [ ] Ghi rõ truy vấn dùng miền đặc, biên đóng và cho phép bán kính/kích thước bằng 0; test riêng nếu engine có chính sách khác.
- [ ] Xác minh mỗi cặp cùng số chiều, cùng đơn vị mét, cùng hệ tọa độ và cùng tick trước khi gọi kernel.
- [ ] Chặn `NaN`, vô cực, chuỗi số, bán kính âm và `min > max`; không che lỗi đầu vào bằng kết quả `false`.
- [ ] Chạy ca hai hộp trùng X nhưng tách Y và ca 3D chỉ tách Z để bắt lỗi bỏ trục hoặc dùng OR.
- [ ] Chạy ca chạm cạnh/góc, chứa hoàn toàn và hai miền tròn đồng tâm; xác nhận kết quả đúng hợp đồng thay vì suy từ ảnh.
- [ ] Kiểm tra ball–hộp bằng điểm gần nhất, gồm tâm trong hộp và tâm ngoài góc; không dùng hộp nới rộng làm kết luận chính xác.
- [ ] Kiểm tra hai chiều `A,B`/`B,A` và so dữ liệu trước/sau để chứng minh đối xứng, không sửa hình khi truy vấn.
- [ ] Chạy nguyên chương trình Node, xác nhận `PASS 57 assertions`; khi làm Bài 4, chạy thêm đủ sáu assertion của adapter.
- [ ] Với transform quay hoặc scale không đều, xác định đúng hình world; không chỉ đổi hai góc hay giữ nguyên bán kính một ellipse.
- [ ] Đặt độ với tới ở đơn vị độ dài trước khi bình phương và tách nó khỏi dung sai số học hoặc ngưỡng ra/vào có trạng thái.
- [ ] Tách quyết định nhặt/đặt vừa/tăng điểm khỏi boolean; kiểm tra ID đã xử lý để một tương tác không chốt hai lần.
- [ ] Ghi giới hạn snapshot và có ca đường đi xuyên vùng nhưng hai đầu đều ở ngoài; không tuyên bố hỗ trợ sweep/CCD khi chưa triển khai và nghiệm thu.

## Ghi nhớ trước khi nối vào nguyên mẫu

Phép thử giao nhau đáng tin bắt đầu từ nghĩa của dữ liệu: miền đặc hay bề mặt, hộp song song trục nào, mốc thời gian nào và có nhận tiếp xúc biên không. Các công thức cơ bản chỉ có vài dòng, nhưng một giả định sai về đơn vị hoặc transform có thể làm mọi dòng ấy trả lời sai bài toán.

Điểm–hộp là kiểm tra khoảng; hình tròn/cầu dùng khoảng cách tâm; hình tròn/cầu–hộp dùng điểm gần nhất. Tách ba cơ chế ấy thành hàm đọc dễ thử. Khi câu hỏi đổi sang va chạm liên tục, hộp quay chính xác, lực đẩy hoặc toàn bộ vật phải nằm trong vùng, hãy chọn đúng hợp đồng mới thay vì gán thêm ý nghĩa cho một giá trị boolean.

## Tài liệu tham khảo

- [Three.js — Box3](https://threejs.org/docs/pages/Box3.html): tài liệu chính thức về hộp AABB, `containsPoint`, `clampPoint`, phép giao và khác biệt với phép chứa. Dùng để đối chiếu giao diện khi thay kernel mẫu bằng thư viện; không suy ra mọi engine đều dùng cùng quy ước biên.
- [Three.js — Sphere](https://threejs.org/docs/pages/Sphere.html): đối chiếu tâm, bán kính và các truy vấn với điểm/hộp/cầu. Mẫu trong bài chủ động cấm bán kính âm thay vì dùng trạng thái cầu rỗng của thư viện.
- [Godot Engine — AABB](https://docs.godotengine.org/en/stable/classes/class_aabb.html): đối chiếu dữ liệu position/size, yêu cầu kích thước và quy ước biên của từng phương thức. Các quy ước đóng của kernel tự xây là hợp đồng riêng, không phải bản sao hành vi API Godot.
- [Godot Engine — Rect2](https://docs.godotengine.org/en/stable/classes/class_rect2.html): tra hộp hai chiều và `intersects(..., include_borders)` khi thiết kế test cho trường hợp chỉ chạm cạnh. Nhánh `stable` có thể thay đổi, nên dự án thực phải chốt phiên bản engine và tài liệu đã nghiệm thu.

Các công thức, dữ kiện trạm giao kiện và chương trình Node là ví dụ tự xây dựng cho bài này. Chúng chưa được tích hợp vào engine, collider vật lý hay renderer thật.
