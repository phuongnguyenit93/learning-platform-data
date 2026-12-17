# Thiết kế điểm neo, điểm xoay và vùng giới hạn

> **Trọng tâm:** Thiết kế điểm neo, điểm xoay và vùng giới hạn thành ba hợp đồng độc lập, rồi kiểm chứng chúng trong cùng một hệ tọa độ. **Nguyên tắc cốt lõi:** Muốn giữ hình khi đổi mốc hoặc giới hạn khi quay, hãy tính toàn bộ hình học đã scale và quay trước khi bù vị trí hay commit trạng thái.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt điểm neo theo bố cục, điểm gắn trong thế giới và điểm xoay của hình.
- Tính vị trí một góc của đối tượng khi có kích thước, pivot, co giãn và góc quay.
- Giữ nguyên hình nhìn thấy khi đổi pivot hoặc đổi điểm neo bằng cách bù đúng độ dời.
- Thiết kế phép giới hạn cho toàn bộ hình, thay vì chỉ chặn tọa độ của một điểm đại diện.
- Kiểm tra thao tác kéo, thay đổi kích thước khung và trường hợp hình không thể vừa vùng cho phép.

Một bảng nhiệm vụ có thể nằm đúng góc màn hình ở độ phân giải này nhưng trôi ở độ phân giải khác. Một cánh cửa có thể quay đúng góc nhưng quay quanh tâm thay vì bản lề. Một thẻ kéo thả có thể có tâm nằm trong khung mà một góc vẫn vượt ra ngoài. Cả ba lỗi đều liên quan đến vị trí, nhưng chúng không được giải quyết bằng cùng một phép gán tọa độ.

Bài học này thiết kế **quan hệ neo**, **điểm xoay** và **hình học cần được giữ trong giới hạn** như ba hợp đồng riêng. Ví dụ xuyên suốt là một thẻ nhiệm vụ trong bảng thao tác của game. Các kích thước và giới hạn của ví dụ là dữ kiện dạy học tự xây dựng; chương trình chạy bằng Node, không đòi hỏi cài engine hoặc thay đổi dự án đang dùng.

## 1. Đặt tên cho điểm trước khi đặt tọa độ

### Neo là một quan hệ, không chỉ một dấu chấm

Một điểm neo cho biết đối tượng được bố trí **so với điều gì**. Trong UI, câu hỏi có thể là: “Góc phải dưới của thẻ cách góc phải dưới vùng nội dung bao nhiêu đơn vị?”. Trong thế giới game, câu hỏi có thể là: “Đèn được gắn vào đầu cột nào?”. Hai quan hệ đều có thể dùng một transform cha, nhưng không cùng cơ chế bố cục.

| Khái niệm | Vai trò | Ví dụ | Điều không được suy ra |
| --- | --- | --- | --- |
| Neo bố cục | Chọn mốc trong khung cha để tính vị trí hoặc kích thước | Thẻ bám góc phải dưới HUD | Không tự làm thẻ vừa màn hình |
| Điểm gắn | Xác định một vị trí/hướng trong mô hình hoặc hệ phân cấp | Đèn con gắn vào cột | Không nhất thiết là UI anchor chuẩn hóa |
| Điểm xoay, hay pivot | Mốc mà các điểm của hình được đặt tương đối trước phép quay/co giãn | Bản lề cửa, đáy nhân vật, tâm thẻ | Không nhất thiết trùng tâm khối lượng hay collider |
| Điểm nắm khi kéo | Điểm người dùng đã chọn trên đối tượng | Ngón tay đặt gần góc trái thẻ | Không nên bị thay bằng pivot khi bắt đầu kéo |
| Vùng giới hạn | Miền mà một đại lượng phải thỏa | Toàn thẻ phải nằm trong vùng an toàn | Không giống việc cắt phần vẽ ngoài khung |

Đổi anchor có thể làm thay đổi cách đối tượng phản ứng khi cha đổi kích thước, ngay cả khi ta bù để hình **chưa di chuyển ở thời điểm hiện tại**. Đổi pivot có thể giữ nguyên hình hiện tại nhưng làm thay đổi quỹ đạo của lần quay tiếp theo. Vì thế, thao tác chỉnh metadata không đồng nghĩa với thao tác không có hậu quả.

### Chọn pivot từ ý nghĩa chuyển động

- **Cửa có bản lề:** pivot ở bản lề; hình cánh cửa có thể là node con dịch sang một bên.
- **Nhân vật đứng trên mặt đất:** điểm đặt chân là mốc dễ giữ ổn định khi đổi animation; collider và điểm nhận input vẫn có thể có gốc khác.
- **Bánh xe:** pivot ở tâm trục, không ở tâm của một ảnh có lề trong suốt lệch.
- **Thẻ UI mở từ một nút:** có thể quay/phóng từ phía nút; tâm hit-test không vì vậy phải biến thành một điểm.
- **Thanh tiến độ:** đổi chiều dài hoặc cắt phần tô theo một đầu cố định thường rõ hơn co toàn node có cả chữ.

Một cách tổ chức hữu ích là giữ **gốc gameplay ổn định**, thêm một node pivot trình bày rồi đặt hình con dưới node ấy. Không cần sửa toàn bộ vị trí, collider và điểm gắn mỗi lần họa sĩ đổi phần lề của sprite. Đây là lựa chọn thiết kế của dự án, không phải yêu cầu phải thêm wrapper cho mọi đối tượng.

## 2. Viết hợp đồng bố cục và phép quay

### Quy ước của bài

Ta dùng hệ 2D có X tăng sang phải, Y tăng lên trên, góc dương ngược chiều kim đồng hồ, đơn vị là **đơn vị bố cục**. Một đơn vị chưa được coi là một pixel vật lý. Adapter sang Canvas/UI engine phải đổi chiều Y, tỉ lệ hiển thị hoặc mật độ pixel ở đúng ranh giới, không sửa công thức từng chỗ cho “trông đúng”.

Khung cha là hình chữ nhật:

`parent = (x, y, width, height)`

Thẻ có:

- kích thước chưa scale `size = (w, h)`;
- neo chuẩn hóa `anchor = (ax, ay)` trong khung cha;
- pivot chuẩn hóa `pivot = (px, py)` trong hình chưa scale;
- độ lệch `offset = (ox, oy)` từ neo của cha tới pivot của thẻ;
- góc `θ` và scale `(sx, sy)`.

Trong mẫu, anchor và pivot nằm trong `[0, 1]`. Engine có thể cho phép giá trị khác; đó không phải lý do để tự mở rộng miền hợp lệ của định dạng mẫu. Ta chỉ xét **một neo cố định và kích thước thẻ cố định**, chưa mô phỏng cặp anchor kéo giãn, layout container hoặc nội dung tự xuống dòng.

### Từ hợp đồng tới một điểm hình học

Với điểm nội dung `q = (qx, qy)` tính từ góc trái dưới của hình chưa quay:

```text
A = (parent.x + ax × parent.width,
     parent.y + ay × parent.height)
P = (px × w, py × h)
T = A + offset
q_parent = T + R(θ) × S × (q - P)
```

`T` là vị trí pivot trong hệ của khung chứa. `P` là tọa độ pivot trong hình nguồn. `A` là neo từ khung cha. Cả ba có thể cùng mang hai con số nhưng không có cùng ý nghĩa.

Thứ tự là **trừ pivot → scale → quay → tịnh tiến tới T**. Tịnh tiến điểm trước rồi quay toàn kết quả sẽ làm đối tượng quay quanh một gốc khác. Khi `q = P`, phần quay/scale bằng không và kết quả luôn là `T`: đây là một kiểm tra đơn giản để phát hiện sai thứ tự.

Ta lấy bốn góc nguồn `(0,0)`, `(w,0)`, `(w,h)`, `(0,h)` để biết toàn hình đang ở đâu. Không dùng riêng `T` để thay thế diện tích của thẻ.

### Neo một phía khác neo kéo giãn

Đặt thẻ rộng 120, cao 60, pivot ở phải dưới và neo ở phải dưới không có nghĩa nó tự giãn khi cha rộng thêm. Offset giữ nguyên; thẻ đi theo mốc phải dưới, kích thước vẫn là 120 × 60.

Với layout kéo giãn, hai mép có thể theo hai neo khác nhau. Trong mô hình không quay đơn giản:

```text
left  = parent.x + anchorLeft  × parent.width + offsetLeft
right = parent.x + anchorRight × parent.width + offsetRight
width = right - left
```

Khi đó width là **kết quả bố cục**. Không nên vừa để container tính width, vừa có script mỗi frame áp một width khác mà không xác định ai sở hữu quyết định. Quy tắc này cũng áp dụng cho chiều cao và nội dung văn bản.

Trong [Unity uGUI](https://docs.unity3d.com/Packages/com.unity.ugui@2.0/manual/UIBasicLayout.html), Rect Transform tách anchor và pivot; [Godot Control](https://docs.godotengine.org/en/4.5/classes/class_control.html) dùng anchors/offsets để bố cục và có pivot cho phép quay/co giãn. Tên thuộc tính và cách mã hóa vị trí không giống hệt công thức của mẫu. Khi chuyển sang engine, cần đối chiếu đúng API và phiên bản, không gán trực tiếp một `offset` tự định nghĩa vào thuộc tính cùng tên.

## 3. Đổi điểm neo hoặc điểm xoay mà không làm hình nhảy

### Hai ý định chỉnh pivot phải là hai thao tác riêng

**Ý định A: giữ vị trí pivot trong cha.** Đổi `P`, giữ `T`; các điểm của hình đổi chỗ quanh pivot mới. Cách này phù hợp khi người thiết kế muốn đáy ảnh nằm ở một vị trí gốc đã chốt rồi thay phần hình quanh gốc đó.

**Ý định B: giữ nguyên tất cả điểm nhìn thấy ở tư thế hiện tại.** Đổi `P` thành `P'`, đồng thời bù:

```text
T' = T + R × S × (P' - P)
```

Thay vào công thức biến đổi:

```text
T' + R × S × (q - P')
= T + R × S × (P' - P) + R × S × (q - P')
= T + R × S × (q - P)
```

Như vậy mọi `q` giữ nguyên vị trí, không chỉ tâm của AABB. Với neo cha không đổi, cộng chính độ bù đó vào offset. Không cộng trực tiếp chênh lệch pivot chuẩn hóa, cũng không bỏ qua scale và góc quay.

Sau thao tác B, lần quay tiếp theo vẫn xoay quanh **pivot mới**. “Giữ hình” chỉ là hợp đồng tại thời điểm chỉnh pivot, không phải cam kết quỹ đạo cũ tiếp tục giống nhau.

### Đổi anchor nhưng giữ hình hiện tại

Nếu giữ pivot nội dung, kích thước, góc và scale, chỉ cần giữ `T`. Gọi mốc neo cũ/mới là `A`, `A'`:

```text
offset' = offset + A - A'
```

Thao tác giữ hình hiện tại nhưng thay đổi cách phản ứng với **lần resize cha sau đó**. Một thẻ chuyển từ neo phải sang neo giữa sẽ không tiếp tục bám cùng khoảng cách tới mép phải khi cha rộng thêm.

### Đổi kích thước không phải scale

- Đổi `w`, `h` có thể đổi cách text xuống dòng, vùng layout và tọa độ pivot tính theo kích thước.
- Đổi `sx`, `sy` biến đổi cả hình đã có, kể cả phần chữ nếu nó nằm trong cùng phép biến đổi.
- Với pivot chuẩn hóa ở giữa, tăng `w` khi giữ `T` làm hình nở hai phía trong hệ chưa quay.
- Với pivot ở một mép, tăng `w` khi giữ `T` làm hình mở về phía đối diện.

Nếu muốn giữ một góc cụ thể trong quá trình resize, hãy nêu góc đó như một ràng buộc rồi giải offset mới. Đừng đoán rằng thay size luôn giữ cùng góc trên trái trong mọi hệ thống UI.

## 4. Giới hạn toàn hình, không chỉ giới hạn một điểm

### Từ hình tới khoảng pivot hợp lệ

Gọi bốn góc **tương đối với pivot, đã scale và quay** là `rᵢ`. Lấy:

```text
minRx = min(rᵢ.x)        maxRx = max(rᵢ.x)
minRy = min(rᵢ.y)        maxRy = max(rᵢ.y)
```

Vùng cho phép có mép `L, R, B, U`. Điều kiện toàn hình ở trong vùng là:

```text
L - minRx ≤ T.x ≤ R - maxRx
B - minRy ≤ T.y ≤ U - maxRy
```

Hai khoảng này là khoảng hợp lệ cho **pivot**, không phải mép hình. Nếu khoảng không rỗng, có thể clamp vị trí pivot mong muốn vào đó. Vì quay và scale đã nằm trong `rᵢ`, phương pháp xử lý được pivot lệch tâm và scale âm của hình chữ nhật.

Ví dụ không quay, thẻ rộng 120 và pivot ở giữa có `minRx=-60`, `maxRx=60`. Giữ hình trong `[20,780]` đòi hỏi pivot X trong `[80,720]`. Clamp tâm vào `[20,780]` là sai dù tâm chưa bao giờ ra khỏi vùng.

### Không thể vừa phải có chính sách rõ ràng

Nếu chiều rộng footprint là 800 mà vùng chỉ rộng 760, không tồn tại một phép tịnh tiến làm nó vừa. Có thể chọn:

- từ chối thao tác thay size/rotation và giữ trạng thái cũ;
- thu nhỏ theo một tỉ lệ tối thiểu được thiết kế trước;
- cho phép cuộn hoặc phần ngoài bị cắt;
- đổi bố cục sang một dạng khác;
- cho tràn có chủ đích, nhưng dùng tiêu chí khác cho phần tương tác quan trọng.

Mẫu chọn **từ chối nguyên khối** khi không vừa. Không thực hiện `clamp(value, min, max)` với `min > max`, không liên tục đổi qua hai phía, không tự scale nhỏ đến mức chữ không đọc được.

Khi parent và vùng an toàn cùng resize, phải tính **trạng thái ứng viên hoàn chỉnh** rồi mới commit. Nếu vùng mới không chứa nổi thẻ, cả frame và shape cũ vẫn giữ nguyên trong mẫu. UI thật có thể chọn màn hình thay thế; việc từ chối dữ liệu không tự tạo ra một bố cục khả dụng.

### Bounds, clipping và hit-test là ba hợp đồng khác

| Câu hỏi | Phép kiểm tra thích hợp | Không đủ để kết luận |
| --- | --- | --- |
| Toàn hình chữ nhật đã quay có nằm trong vùng chữ nhật trục cố định? | So bốn góc hoặc AABB của bốn góc với vùng | Chỉ kiểm tra pivot |
| Một điểm có nằm trong hình chữ nhật đã quay? | Đổi ngược điểm về local, so với hình nguồn | Chỉ so với AABB bao ngoài |
| Phần ngoài khung có được vẽ không? | Chính sách clip của renderer/UI | Clip không tự đổi vị trí hoặc luật |
| Người chơi có chạm collider không? | Hình tương tác và hệ thống vật lý đã chốt | Bounds ảnh không tự là collider |
| Có vượt qua vật cản giữa hai khung? | Kiểm tra đường đi/va chạm liên tục phù hợp | Hai vị trí đầu–cuối hợp lệ chưa đủ |

AABB là hộp bao thẳng theo các trục của **một hệ tọa độ xác định**. Khi vùng ngoài cũng quay, có thể đưa các góc thẻ vào local của vùng rồi kiểm tra ở đó. Không so AABB world của thẻ với các giá trị local của vùng. Với vùng lõm hoặc hình học không phải chữ nhật, phương pháp đơn giản trong bài không phải bộ giải va chạm tổng quát.

### Điểm nắm khi kéo

Khi bắt đầu kéo, lưu vị trí local `qGrab` dưới con trỏ. Trong lúc kéo, với con trỏ `C` đã đổi về hệ khung chứa, pivot mong muốn là:

```text
T_desired = C - R × S × (qGrab - P)
```

Nếu đặt pivot thẳng vào `C`, thẻ sẽ nhảy ngay khi điểm nắm không trùng pivot. Sau clamp tại mép, có thể không còn giữ được điểm nắm dưới con trỏ; đó là hệ quả dự kiến của ràng buộc. Giao diện có thể phản hồi trạng thái bị chặn. Không âm thầm sửa `qGrab` mỗi frame, vì khi người dùng kéo ngược sẽ xuất hiện một kiểu trượt khó giải thích.

```mermaid
flowchart TD
    A["Ý định kéo, đổi pivot hoặc resize"] --> B["Đổi input về hệ khung chứa"]
    B --> C["Tạo hình học ứng viên chưa commit"]
    C --> D["Tính neo, pivot và bốn góc"]
    D --> E["Giải khoảng pivot hợp lệ"]
    E --> F{"Footprint có thể vừa vùng?"}
    F -- "Không" --> G["Từ chối và giữ toàn bộ trạng thái cũ"]
    F -- "Có" --> H["Clamp pivot theo chính sách"]
    H --> I["Commit hình học và tăng revision"]
    I --> J["Renderer đọc snapshot để vẽ"]
    J --> K["Hiển thị bounds, pivot và kết quả bị chặn"]
```

## 5. Ví dụ hoàn chỉnh: thẻ nhiệm vụ trong vùng an toàn

### Hợp đồng và dữ kiện

Bảng có kích thước 800 × 450, gốc `(0,0)`. Vùng an toàn lùi vào 20 đơn vị mỗi mép, tức `[20,780] × [20,430]`. Thẻ nguồn rộng 120, cao 60, neo và pivot cùng ở phải trên theo quy ước Y tăng lên, offset `(-20,-20)`, góc 0, scale `(1,1)`. Vì vậy pivot ban đầu là `(780,430)` và hình chiếm `[660,780] × [370,430]`.

Ta thực hiện:

1. Quay thẻ 90°; giữ gần vị trí pivot mong muốn nhất nhưng toàn hình phải ở trong vùng.
2. Đổi pivot sang tâm **giữ nguyên hình**.
3. Resize bảng xuống 640 × 360, vẫn giữ inset 20.
4. Kéo từ điểm nội dung `(30,20)` tới con trỏ `(630,350)`.
5. Thử tăng chiều rộng nguồn lên 1000; ứng viên không vừa nên phải bị từ chối.
6. Kiểm tra AABB không được dùng thay cho hit-test hình đã quay.

Chương trình không vẽ UI, không mô phỏng vật lý và không truy cập mạng. Nó xuất các mốc hình học để adapter engine sau này có dữ liệu kiểm chứng. Lưu nguyên nội dung khối sau vào `anchor-pivot-bounds.mjs`, chạy `node anchor-pivot-bounds.mjs` trên Node 20 trở lên (mẫu dùng ES module, private field và `structuredClone`). Các tệp nêu trong hướng dẫn chạy là tệp người học có thể tự tạo, không phải thành phần được thêm vào dự án bởi bài viết.

```javascript
import assert from 'node:assert/strict';

// Đơn vị bố cục, X phải, Y lên, radian ngược kim đồng hồ.
const EPS = 1e-8;
const clone = value => structuredClone(value);
function freeze(value) {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    Object.values(value).forEach(freeze);
    Object.freeze(value);
  }
  return value;
}
function number(value, name) {
  if (!Number.isFinite(value) || Math.abs(value) > 1e6) {
    throw new TypeError(`Invalid ${name}`);
  }
  return value;
}
function pair(value, name) {
  if (!Array.isArray(value) || value.length !== 2) {
    throw new TypeError(`Invalid ${name}`);
  }
  value.forEach((v, i) => number(v, `${name}[${i}]`));
}
function normalized(value, name) {
  pair(value, name);
  if (value.some(v => v < 0 || v > 1)) {
    throw new RangeError(`Invalid normalized ${name}`);
  }
}
function rect(value, name) {
  if (!value || typeof value !== 'object') throw new TypeError(name);
  for (const k of ['x', 'y', 'w', 'h']) number(value[k], `${name}.${k}`);
  if (value.w <= 0 || value.h <= 0) throw new RangeError(name);
}
function validate(shape, parent, safe) {
  rect(parent, 'parent'); rect(safe, 'safe');
  if (safe.x < parent.x || safe.y < parent.y ||
      safe.x + safe.w > parent.x + parent.w ||
      safe.y + safe.h > parent.y + parent.h) {
    throw new RangeError('Safe region must be inside parent');
  }
  normalized(shape.anchor, 'anchor'); normalized(shape.pivot, 'pivot');
  pair(shape.size, 'size'); pair(shape.scale, 'scale');
  pair(shape.offset, 'offset'); number(shape.angle, 'angle');
  if (shape.size.some(v => v <= 0) ||
      shape.scale.some(v => Math.abs(v) < 1e-6 || Math.abs(v) > 1e3)) {
    throw new RangeError('Invalid size or scale');
  }
}
const add = (a, b) => [a[0] + b[0], a[1] + b[1]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1]];
function rotate(v, angle) {
  const c = Math.cos(angle), s = Math.sin(angle);
  return [c * v[0] - s * v[1], s * v[0] + c * v[1]];
}
function anchorPoint(shape, parent) {
  return [parent.x + shape.anchor[0] * parent.w,
          parent.y + shape.anchor[1] * parent.h];
}
function relativePoint(shape, q) {
  const p = shape.pivot.map((v, i) => v * shape.size[i]);
  return rotate(q.map((v, i) => (v - p[i]) * shape.scale[i]), shape.angle);
}
function sourceCorners(shape) {
  const [w, h] = shape.size;
  return [[0, 0], [w, 0], [w, h], [0, h]];
}
function aabb(points) {
  return {
    min: [Math.min(...points.map(p => p[0])), Math.min(...points.map(p => p[1]))],
    max: [Math.max(...points.map(p => p[0])), Math.max(...points.map(p => p[1]))]
  };
}
function resolve(shapeInput, parentInput, safeInput) {
  const shape = clone(shapeInput), parent = clone(parentInput), safe = clone(safeInput);
  validate(shape, parent, safe);
  const relative = sourceCorners(shape).map(q => relativePoint(shape, q));
  const box = aabb(relative);
  if (box.max[0] - box.min[0] > safe.w + EPS ||
      box.max[1] - box.min[1] > safe.h + EPS) {
    return { ok: false, reason: 'TOO_LARGE' };
  }
  const low = [safe.x - box.min[0], safe.y - box.min[1]];
  const high = [safe.x + safe.w - box.max[0], safe.y + safe.h - box.max[1]];
  const origin = anchorPoint(shape, parent);
  const requested = add(origin, shape.offset);
  const t = requested.map((v, i) => low[i] <= high[i]
    ? Math.min(high[i], Math.max(low[i], v))
    : (low[i] + high[i]) / 2); // Chỉ có thể lệch nhau trong EPS.
  shape.offset = sub(t, origin);
  const corners = relative.map(r => add(t, r));
  return {
    ok: true, parent, safe, shape, t, corners, box: aabb(corners),
    clamped: t.some((v, i) => Math.abs(v - requested[i]) > EPS)
  };
}
function localToParent(snapshot, q) {
  return add(snapshot.t, relativePoint(snapshot.shape, q));
}
function parentToLocal(snapshot, point) {
  const s = snapshot.shape;
  const unrotated = rotate(sub(point, snapshot.t), -s.angle);
  return unrotated.map((v, i) => v / s.scale[i] + s.pivot[i] * s.size[i]);
}
function contains(snapshot, point) {
  pair(point, 'point');
  const q = parentToLocal(snapshot, point);
  return q.every((v, i) => v >= -EPS && v <= snapshot.shape.size[i] + EPS);
}
class Card {
  #state;
  constructor(shape, parent, safe) {
    const r = resolve(shape, parent, safe);
    if (!r.ok) throw new RangeError(r.reason);
    this.#state = freeze({ ...r, revision: 0 });
  }
  snapshot() { return this.#state; }
  #try(shape, parent = this.#state.parent, safe = this.#state.safe) {
    const r = resolve(shape, parent, safe);
    if (!r.ok) return freeze(r); // Không sửa state khi không vừa.
    this.#state = freeze({ ...r, revision: this.#state.revision + 1 });
    return freeze({ ok: true, clamped: r.clamped, revision: this.#state.revision });
  }
  setAngle(angle) { return this.#try({ ...this.#state.shape, angle }); }
  setSize(size) { return this.#try({ ...this.#state.shape, size }); }
  resize(parent, safe) { return this.#try(this.#state.shape, parent, safe); }
  pivotPreserving(next) {
    normalized(next, 'pivot');
    const s = this.#state.shape;
    const d = rotate(next.map((v, i) =>
      (v - s.pivot[i]) * s.size[i] * s.scale[i]), s.angle);
    return this.#try({ ...s, pivot: next, offset: add(s.offset, d) });
  }
  anchorPreserving(next) {
    normalized(next, 'anchor');
    const { shape: s, parent } = this.#state;
    const before = anchorPoint(s, parent);
    const after = anchorPoint({ ...s, anchor: next }, parent);
    return this.#try({ ...s, anchor: next, offset: add(s.offset, sub(before, after)) });
  }
  drag(grabLocal, pointerInParent) {
    pair(grabLocal, 'grab'); pair(pointerInParent, 'pointer');
    const { shape: s, parent } = this.#state;
    if (grabLocal.some((v, i) => v < 0 || v > s.size[i])) {
      throw new RangeError('Grab must be in source rectangle');
    }
    const desired = sub(pointerInParent, relativePoint(s, grabLocal));
    return this.#try({ ...s, offset: sub(desired, anchorPoint(s, parent)) });
  }
}
function near(actual, expected, eps = EPS) {
  assert.ok(Math.abs(actual - expected) <= eps, `${actual} != ${expected}`);
}
function nearPair(actual, expected) {
  actual.forEach((v, i) => near(v, expected[i]));
}
function nearCorners(actual, expected) {
  actual.forEach((p, i) => nearPair(p, expected[i]));
}
const parent = { x: 0, y: 0, w: 800, h: 450 };
const safe = { x: 20, y: 20, w: 760, h: 410 };
const card = new Card({
  size: [120, 60], anchor: [1, 1], pivot: [1, 1],
  offset: [-20, -20], angle: 0, scale: [1, 1]
}, parent, safe);
nearPair(card.snapshot().t, [780, 430]);
nearPair(card.snapshot().box.min, [660, 370]);
nearPair(card.snapshot().box.max, [780, 430]);
console.log('initial', card.snapshot().t);

assert.equal(card.setAngle(Math.PI / 2).clamped, true);
nearPair(card.snapshot().t, [720, 430]);
nearPair(card.snapshot().box.min, [720, 310]);
nearPair(card.snapshot().box.max, [780, 430]);
const beforePivot = card.snapshot();
assert.equal(card.pivotPreserving([0.5, 0.5]).ok, true);
nearCorners(card.snapshot().corners, beforePivot.corners);
nearPair(card.snapshot().t, [750, 370]);
nearPair(card.snapshot().shape.offset, [-50, -80]);

assert.equal(card.resize(
  { x: 0, y: 0, w: 640, h: 360 },
  { x: 20, y: 20, w: 600, h: 320 }
).ok, true);
nearPair(card.snapshot().t, [590, 280]);
nearPair(card.snapshot().box.min, [560, 220]);
nearPair(card.snapshot().box.max, [620, 340]);
const grab = [30, 20];
nearPair(localToParent(card.snapshot(), grab), [600, 250]);
assert.equal(card.drag(grab, [630, 350]).clamped, true);
nearPair(card.snapshot().t, [590, 280]);
console.log('after drag', card.snapshot().t);

const beforeTooLarge = card.snapshot();
assert.deepEqual(card.setSize([1000, 60]), { ok: false, reason: 'TOO_LARGE' });
assert.equal(card.snapshot(), beforeTooLarge);
assert.throws(() => card.setAngle(Number.NaN), TypeError);
assert.equal(card.snapshot(), beforeTooLarge);
const beforeAnchor = card.snapshot();
assert.equal(card.anchorPreserving([0.5, 0.5]).ok, true);
nearCorners(card.snapshot().corners, beforeAnchor.corners);

const rotated = new Card({
  size: [100, 40], anchor: [0.5, 0.5], pivot: [0.5, 0.5],
  offset: [0, 0], angle: Math.PI / 4, scale: [1, 1]
}, parent, safe).snapshot();
const inBox = [448, 177];
assert.ok(inBox.every((v, i) => v >= rotated.box.min[i] && v <= rotated.box.max[i]));
assert.equal(contains(rotated, inBox), false);
assert.equal(contains(rotated, localToParent(rotated, [25, 10])), true);
console.log('PASS: anchors, pivot, full bounds, drag, resize and hit-test');
```

### Đọc đúng kết quả mẫu

Các lệnh assertion kiểm tra dữ kiện sau, không phụ thuộc cách renderer thể hiện:

| Mốc | Pivot trong khung | AABB của hình | Ý nghĩa |
| --- | --- | --- | --- |
| Ban đầu | `(780,430)` | `(660,370)` tới `(780,430)` | Hai mép trên/phải sát vùng an toàn |
| Quay 90° | `(720,430)` | `(720,310)` tới `(780,430)` | Pivot phải dịch trái vì hình vươn sang phải sau quay |
| Đổi pivot về tâm | `(750,370)` | Không đổi | Điểm xoay đổi nhưng tất cả góc giữ nguyên |
| Bảng 640 × 360 | `(590,280)` | `(560,220)` tới `(620,340)` | Neo phải trên đi theo kích thước cha |
| Kéo bị chặn | `(590,280)` | Không đổi | Điểm nắm không thể tới con trỏ mà vẫn thỏa bounds |
| Đổi size thành 1000 × 60 | Không đổi | Không đổi | Từ chối, không tăng revision hoặc sửa frame |

Ở mốc cuối, thẻ đang quay 90°, nên chiều rộng nguồn 1000 trở thành độ vươn theo Y khoảng 1000. Đừng kết luận “vùng rộng 600 nên width 1000 chắc chắn sai” mà bỏ qua góc: lý do tổng quát là **footprint ứng viên không thể vừa vùng**. Một hình dài có thể vừa vùng rộng nhưng thấp ở một góc và không vừa ở góc khác.

Các dòng `console.log` in ra pivot ban đầu, pivot sau kéo và dòng PASS. Assertion dùng dung sai số học cho phép quay; không có tuyên bố chương trình đã kiểm chứng chữ dễ đọc, con trỏ nhìn mượt hoặc vùng an toàn thật của một thiết bị.

### Vì sao chọn các ranh giới này?

1. **Hình học nguồn tách khỏi vị trí pivot:** thay anchor hoặc pivot không cần sửa danh sách điểm của một texture. Các góc được suy ra từ đúng size của bản thể hiện tại.
2. **Tính toàn bộ footprint trước commit:** bounds phụ thuộc cả size, scale và góc; giữ một bản ứng viên tránh đổi góc xong mới phát hiện không đủ chỗ rồi để state dở dang.
3. **Bù pivot trong không gian đã scale/quay:** giữ được mọi điểm nguồn, thay vì chỉ giữ tâm hộp bao. Cùng công thức đúng với scale âm hợp lệ.
4. **Hit-test dùng biến đổi ngược:** AABB dùng cho containment với khung trục cố định; phép chọn điểm kiểm tra đúng hình chữ nhật nghiêng.
5. **Snapshot bất biến và revision:** renderer có thể vẽ từ dữ liệu ổn định; một ứng viên bị từ chối giữ nguyên cả snapshot. Adapter có thể bỏ kết quả vẽ cũ theo revision nếu có công việc bất đồng bộ.

`EPS=1e-8` là dung sai tính toán trong phạm vi số của mẫu, **không phải** khoảng chừa cho tay người dùng. Chương trình giới hạn số nhập và độ lớn scale để tránh miền số suy biến trong ví dụ. Trong dự án thật, phải chọn đơn vị, phạm vi và dung sai theo dữ liệu của chính dự án. Vùng tương tác rộng hơn để hỗ trợ thao tác cần một tham số riêng, không tăng EPS đến mức hình thực sự vượt biên.

### Ca biên đã được thiết kế để quan sát

- Khi size hoặc góc mới không vừa, giữ toàn bộ trạng thái cũ và trả `TOO_LARGE`; không áp một phần.
- Khi dữ liệu sai như `NaN` hoặc scale gần 0, báo lỗi trước commit. Scale gần 0 bị loại vì mẫu còn cần phép đổi ngược để hit-test.
- Khi khung thu nhỏ, phép resolve tính lại vị trí neo và clamp; nếu không thể vừa, frame cũ cũng giữ nguyên.
- Khi scale âm, bốn góc vẫn được biến đổi và lấy min/max; không giả định góc nguồn trái dưới luôn là điểm min.
- Khi khoảng hợp lệ chỉ lệch nhau trong EPS do số học, dùng trung điểm; sai lệch containment cũng được hiểu trong đúng dung sai ấy.
- Khi người dùng kéo vượt biên, kết quả có `clamped=true`. Giao diện có thể báo bị chặn thay vì tạo thêm một đường sửa tọa độ sau khi render.

## 6. Đưa thiết kế vào engine và quy trình làm nội dung

### Bố cục UI và transform gameplay nên có chủ sở hữu riêng

Trong UI dùng layout container, container thường có quyền sắp xếp vị trí hoặc kích thước con. Nếu một animation cần rung/phóng nhẹ, có thể đặt phần hiển thị dưới một node con, thay vì tranh ghi cùng thuộc tính với layout. Cần kiểm tra cả vùng nhận input; dịch riêng phần vẽ mà không hiểu cách hit-test đi theo có thể làm người dùng chạm vào nơi không thấy nút.

Với vật thể gameplay, điểm gắn như chỗ cầm đèn thuộc mô hình và có transform riêng. Camera chiếu điểm ấy sang màn hình để đặt nhãn UI là một đường biến đổi khác với “neo nhãn vào góc màn hình”. Khi mục tiêu ra ngoài camera, có thể chuyển nhãn thành chỉ báo sát mép; phải đổi điểm thế giới sang không gian UI và giải giới hạn ở đó. Không clamp tọa độ world theo chiều rộng màn hình.

### Chọn đúng hình cần giữ trong vùng

Trước khi lập trình, chốt câu: **“Toàn bộ phần nào phải ở trong miền nào?”**

- Một nhân vật không ra ngoài sàn: hình va chạm hoặc vùng chân là dữ kiện chính, không nhất thiết gồm bóng đổ và hạt sáng.
- Một nhãn nhiệm vụ cần đọc được: bố cục chữ thật sau khi xuống dòng, biểu tượng và khoảng chừa mới là footprint; size ảnh thiết kế cũ có thể thiếu.
- Một camera giữ góc nhìn trong bản đồ: phải xét nửa kích thước vùng nhìn, không chỉ vị trí camera; nếu bản đồ nhỏ hơn viewport, cần chính sách khác như viền nền hoặc thay mức zoom.
- Một hộp popup giữ trong vùng an toàn: quyết định có tính bóng/viền không; điểm neo mũi chỉ có thể theo mục tiêu trong khi thân hộp được dịch để vừa.
- Một đối tượng 3D phải ở trong vùng giới hạn: dùng góc của hộp nguồn đã biến đổi hoặc hình phù hợp trong cùng không gian; các giả định hình chữ nhật 2D không tự trở thành bộ giải 3D.

Clipping có thể là lựa chọn đúng cho danh sách cuộn, nhưng không nên dùng để che một lỗi khiến nút “Đóng” không còn thấy hoặc không chạm được. Giới hạn gameplay cũng không thể được thực thi bằng renderer cắt hình: trạng thái vẫn có thể đi ra ngoài.

### Quy trình bàn giao có thể kiểm chứng

1. Ghi trên asset vị trí gốc nội dung, đơn vị, trục và mục đích pivot. Không chỉ ghi “pivot chuẩn”.
2. Lưu các mốc gắn có tên ổn định như `feet`, `hinge` hoặc `label_tip` thay vì để script phụ thuộc vào khoảng trống ngẫu nhiên trong ảnh.
3. Chốt ai tính size sau dịch/localization, ai cập nhật anchor và ai áp giới hạn.
4. Trong chế độ debug, vẽ phân biệt pivot, anchor cha, hình nguồn sau biến đổi, AABB và vùng an toàn bằng cả nhãn/hình dạng, không chỉ màu.
5. Thử tối thiểu khung rộng, khung cao, kích thước nhỏ nhất, văn bản dài và một phiên thay tỉ lệ khi đối tượng đang quay/kéo.
6. So cả hình nhìn thấy và hit-test sau mỗi thay đổi. Chỉ có ảnh chụp “trông vừa” chưa kiểm chứng điểm nắm, clipping hoặc thao tác bàn phím.

Dữ liệu layout nên được tính khi đầu vào liên quan thay đổi, hoặc trong một lượt bố cục có quyền ghi rõ ràng. Nếu engine cập nhật layout trễ trong frame, đọc bounds trước lượt ấy có thể lấy kích thước cũ. Hãy dùng mốc layout/refresh đúng tài liệu thay vì thêm một độ trễ đoán trước tùy ý.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Gọi anchor, pivot và vị trí node bằng chung một tên `origin` | Người sửa asset đổi pivot nhưng script hiểu thành điểm gắn | Ghi tên theo không gian và vai trò, như `anchorInParent`, `pivotInSource` |
| Clamp pivot vào mép màn hình | Một phần thẻ đã ra ngoài dù vị trí vẫn hợp lệ | Tính khoảng pivot từ min/max của toàn footprint |
| Chỉ tính bounds lúc góc bằng 0 | Quay hoặc scale làm hình vượt biên | Tính lại footprint từ trạng thái ứng viên hiện tại |
| Dùng AABB để chọn mọi hình nghiêng | Chạm vùng trống vẫn chọn được | Đổi điểm về local hoặc dùng hình hit-test đã đặc tả |
| Đổi pivot rồi bù bằng chênh lệch chuẩn hóa | Thẻ nhảy sai khoảng cách và sai hướng khi đã quay | Nhân size, scale và quay độ dời trước khi bù |
| Để script và layout container cùng sửa vị trí | Giật qua lại hoặc giá trị bị ghi đè sau frame | Chọn một chủ sở hữu layout; tách transform hiệu ứng nếu cần |
| Vùng nhỏ hơn đối tượng vẫn cố clamp | Kết quả đổi phía bất thường hoặc che nội dung quan trọng | Trả một trạng thái không thể bố trí và dùng chính sách fallback |
| Dùng cắt hình như luật “không được ra ngoài” | Trạng thái/hit-test vẫn ngoài vùng dù phần vẽ bị che | Giải giới hạn trong lớp dữ liệu có thẩm quyền |

## Bài thực hành

Các tình huống dưới đây độc lập; không nối chúng thành một chuỗi trạng thái trừ khi đề ghi rõ. Mọi tọa độ dùng X phải, Y lên, đơn vị bố cục và góc dương ngược chiều kim đồng hồ như bài.

### Bài 1. Neo theo khung hay theo hình?

Khung cha có gốc `(100,50)`, size `600 × 300`. Thẻ có size `100 × 40`, anchor `(1,0)`, pivot `(1,0)`, offset `(-15,20)`, không quay, scale `(1,1)`.

- Tính vị trí neo, pivot và AABB.
- Giữ toàn bộ thuộc tính thẻ, đổi khung cha thành `800 × 300` cùng gốc. Tính lại ba kết quả.
- Ở khung 600 × 300 ban đầu, đổi anchor sang `(0.5,0)` nhưng muốn giữ nguyên hình hiện tại. Tính offset mới. Nếu sau đó cha rộng thành 800, giải thích thẻ còn giữ khoảng cách cũ tới mép phải không.

Đầu ra: một bảng ba trạng thái và một câu phân biệt “giữ hình hiện tại” với “giữ cùng quan hệ sau resize”.

### Bài 2. Pivot lệch và giới hạn hình quay

Vùng an toàn là `[10,190] × [10,110]`. Hình nguồn rộng 80, cao 20, pivot chuẩn hóa `(0,0)`, scale `(1,1)`, quay `π/2`. Pivot mong muốn `(185,90)`.

- Liệt kê bốn góc tương đối sau quay.
- Tính khoảng pivot hợp lệ theo mỗi trục.
- Clamp pivot mong muốn rồi tính AABB sau cùng.
- Giữ nguyên hình sau clamp, đổi pivot về tâm `(0.5,0.5)`. Tính vị trí pivot mới và độ bù cần cộng vào offset.

Đầu ra: số liệu cụ thể và một phép đối chiếu cho góc nguồn `(0,0)` trước/sau đổi pivot. Không chỉ trả lời “dịch sang trái”.

### Bài 3. Điểm nắm và trường hợp không thể vừa

Khung cha là `[0,300] × [0,200]`, vùng an toàn lùi vào 10 mỗi mép. Thẻ size `100 × 40`, không quay, scale `(1,1)`, pivot ở giữa. Người dùng bắt đầu nắm tại điểm nội dung `(20,30)`. Trong lúc kéo, con trỏ trong hệ khung tới `(290,180)`.

- Tính pivot mong muốn và pivot sau clamp.
- Tính vị trí thực của điểm nắm sau clamp; nêu chênh lệch với con trỏ.
- Từ trạng thái hợp lệ ấy, người dùng yêu cầu đổi size thành `400 × 40` với chính sách của mẫu. Kết quả và revision phải thay đổi ra sao?
- Đề xuất một phản hồi giao diện không tạo thêm đường sửa dữ liệu ngoài lớp `Card`.

Đầu ra: bảng tính cùng hai ca assertion kiểm tra được hành vi bị chặn và từ chối nguyên khối.

### Bài 4. Hình phản chiếu, vùng vừa khít và commit nguyên khối

Một thẻ mới, độc lập với ba bài trước, dùng đúng lớp `Card` của mẫu. Khung cha có gốc `(0,0)`, size `400 × 240`, vùng an toàn lùi 10 mỗi mép. Thẻ có size `80 × 40`, anchor `(1,0)`, pivot `(0,0)`, offset `(-30,30)`, scale `(-1,1)`, góc 0; snapshot khởi tạo mang revision 0.

Thực hiện tuần tự trên thẻ ấy:

1. Đổi pivot sang tâm bằng `pivotPreserving([0.5,0.5])`.
2. Đổi góc thành `π/2` bằng `setAngle`.
3. Kéo điểm nguồn `(80,40)` tới con trỏ `(20,20)` trong hệ cha.
4. Resize cha thành `60 × 100`, vẫn lùi vùng an toàn 10 mỗi mép.
5. Yêu cầu resize tiếp thành `50 × 100`, cùng quy tắc inset; ghi lại snapshot trước khi thử.
6. Sau kết quả bước 5, đổi anchor sang `(0.5,0.5)` bằng `anchorPreserving`.

Đầu ra: bảng gồm trạng thái khởi tạo và sáu kết quả, ghi `ok`, pivot trong cha, offset, AABB, revision và kích thước cha thực sự được giữ. Giải thích vì sao scale âm không cho phép bỏ bớt góc khi tính min/max; nêu hai kiểm tra cho bước vùng vừa khít và bước bị từ chối. Dùng dung sai số học của mẫu, không tự thu nhỏ hình để làm bước 5 thành công.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Với size cha 600 × 300, neo là `(100+600,50)=(700,50)`. Pivot ở `(685,70)`. Hình chiếm X từ 585 tới 685, Y từ 70 tới 110, vì pivot ở góc phải dưới. Khi cha rộng 800 và giữ anchor/offset, neo thành `(900,50)`, pivot `(885,70)`, AABB `(785,70)` tới `(885,110)`: thẻ vẫn cách mép phải 15.

Ở khung cũ, neo giữa đáy là `(400,50)`. Muốn pivot vẫn `(685,70)`, offset mới là `(285,20)`. Khi dùng anchor mới ấy và cha rộng 800, neo là `(500,50)`, pivot `(785,70)`, AABB `(685,70)` tới `(785,110)`. Khoảng tới mép phải mới 900 là 115, không còn 15.

| Cấu hình | Neo | Pivot | AABB |
| --- | --- | --- | --- |
| Cha 600, neo phải | `(700,50)` | `(685,70)` | `(585,70)` tới `(685,110)` |
| Cha 800, vẫn neo phải | `(900,50)` | `(885,70)` | `(785,70)` tới `(885,110)` |
| Cha 800, dùng neo giữa đã bù ở khung cũ | `(500,50)` | `(785,70)` | `(685,70)` tới `(785,110)` |

Bù anchor giữ hình ở thời điểm chỉnh; nó không bảo toàn quan hệ cũ với mép cha trong tương lai. Đây chính là lý do đổi anchor phải là một quyết định bố cục, không chỉ cách làm Inspector trông gọn.

**Bài 2.** Bốn góc nguồn sau quay, tương đối pivot: `(0,0)`, `(0,80)`, `(-20,80)`, `(-20,0)`, bỏ qua sai số lượng giác rất nhỏ. Do đó X tương đối trong `[-20,0]`, Y trong `[0,80]`.

Pivot X hợp lệ là `[10-(-20),190-0]=[30,190]`; pivot Y hợp lệ là `[10-0,110-80]=[10,30]`. Pivot mong muốn `(185,90)` được clamp thành `(185,30)`. AABB là `(165,30)` tới `(185,110)`.

Pivot nguồn đổi từ `(0,0)` sang `(40,10)`. Quay độ dời đó 90° được `(-10,40)`, nên pivot mới phải là `(175,70)`. Cộng `(-10,40)` vào offset nếu anchor không đổi. Góc nguồn `(0,0)` trước chỉnh ở `(185,30)`; sau chỉnh, vector từ pivot mới tới góc ấy là `R(-40,-10)=(10,-40)`, cộng `(175,70)` vẫn thành `(185,30)`.

**Bài 3.** Pivot nguồn là `(50,20)`, vector từ pivot tới điểm nắm là `(-30,10)`. Pivot mong muốn: `(290,180)-(-30,10)=(320,170)`. Footprint có nửa size `(50,20)`, nên pivot hợp lệ X trong `[60,240]`, Y trong `[30,170]`. Kết quả clamp là `(240,170)`.

Điểm nắm thực nằm ở `(240,170)+(-30,10)=(210,180)`, cách con trỏ `(-80,0)`. Không có mâu thuẫn: giữ toàn hình trong vùng được ưu tiên hơn giữ điểm nắm ngay dưới con trỏ khi kéo vượt giới hạn.

Đổi width thành 400 làm footprint rộng 400, trong khi vùng rộng 280. Trả `TOO_LARGE`, giữ nguyên size cũ, offset, frame, snapshot và revision. Hai nhóm assertion phù hợp:

1. Sau kéo: `clamped=true`, pivot xấp xỉ `(240,170)`, góc phải không vượt 290 và điểm nắm ở `(210,180)`.
2. Chụp snapshot `s`; gọi `setSize([400,40])`; kết quả thất bại và `snapshot() === s`, không chỉ so một tọa độ.

Giao diện có thể hiện đường biên, một nhãn “Đã tới mép” hoặc trạng thái không áp được size. Phản hồi ấy đọc kết quả trả về; không tự dịch thêm hình mỗi frame để đuổi theo con trỏ.

**Bài 4.** Ban đầu neo là `(400,0)` nên pivot bằng `(370,30)`. Scale X âm đưa các góc tương đối theo X vào `[-80,0]`; hình trải sang trái pivot chứ không sang phải. Khi đổi pivot về tâm, độ dời nguồn `(40,20)` phải qua scale thành `(-40,20)`, nên pivot mới là `(330,50)` mà hình không đổi.

| Mốc | Kết quả thao tác | Pivot trong cha | Offset | AABB | Revision | Size cha được giữ |
| --- | --- | --- | --- | --- | --- | --- |
| Khởi tạo | Hợp lệ | `(370,30)` | `(-30,30)` | `(290,30)` tới `(370,70)` | 0 | 400 × 240 |
| 1. Pivot về tâm | `ok=true` | `(330,50)` | `(-70,50)` | Không đổi | 1 | 400 × 240 |
| 2. Quay 90° | `ok=true` | `(330,50)` | `(-70,50)` | `(310,10)` tới `(350,90)` | 2 | 400 × 240 |
| 3. Kéo | `ok=true` | `(40,60)` | `(-360,60)` | `(20,20)` tới `(60,100)` | 3 | 400 × 240 |
| 4. Vùng vừa khít | `ok=true` | `(30,50)` | `(-30,50)` | `(10,10)` tới `(50,90)` | 4 | 60 × 100 |
| 5. Vùng quá hẹp | `ok=false, TOO_LARGE` | `(30,50)` | `(-30,50)` | Không đổi | 4 | 60 × 100 |
| 6. Neo về tâm | `ok=true` | `(30,50)` | `(0,0)` | Không đổi | 5 | 60 × 100 |

Ở bước 2, footprint đã quay rộng 40, cao 80. Điểm nắm bước 3 có vector tương đối `R((-1,1) × (40,20))=(-20,-40)`, nên pivot mong muốn là `(20,20)-(-20,-40)=(40,60)`; không cần clamp và điểm nắm tới đúng con trỏ.

Ở bước 4, vùng an toàn là `[10,50] × [10,90]`, đúng bằng footprint 40 × 80. Mỗi khoảng pivot chỉ còn một giá trị: X=30, Y=50; đây là nghiệm hợp lệ, không phải lỗi do hai cận bằng nhau. Bước 5 chỉ còn chiều rộng an toàn 30, nhỏ hơn footprint 40, nên lớp từ chối **cả** parent mới, safe mới và trạng thái hình. Bước 6 vì thế dùng cha 60 × 100: neo đổi từ `(60,0)` sang `(30,50)`, offset bù thành `(0,0)` để giữ pivot và mọi góc.

Hai kiểm tra cần có: (a) sau bước 4, `ok=true`, AABB trùng bốn biên vùng trong EPS và revision=4; (b) lưu `s=card.snapshot()` trước bước 5, kiểm tra kết quả đúng `{ok:false,reason:'TOO_LARGE'}` và `card.snapshot() === s`. Không chỉ kiểm tra ảnh trông chưa di chuyển: parent, safe và revision cũng phải giữ nguyên. Scale âm đổi thứ tự các góc theo từng trục, nên luôn lấy min/max từ đủ bốn góc đã biến đổi, không dùng tên “góc trái dưới nguồn” để đoán min.

</details>

## Câu hỏi tự kiểm tra

1. Một pivot nằm trong vùng an toàn có đủ để kết luận toàn thẻ ở trong vùng không? Khi nào cách kiểm tra ấy sai?
2. Đổi pivot và bù đúng để giữ nguyên mọi góc hiện tại có giữ nguyên quỹ đạo của lần quay tiếp theo không? Vì sao?
3. Vì sao đổi anchor kèm bù offset có thể không làm hình nhảy ngay, nhưng lại đổi vị trí tương đối sau lần resize cha tiếp theo?
4. Khi nào AABB phù hợp để giải giới hạn, và vì sao không nên dùng chính AABB ấy làm phép chọn chính xác một thẻ nghiêng?
5. Vùng an toàn vừa bằng footprint khác với vùng nhỏ hơn footprint thế nào? Vì sao không nên gọi clamp như thường khi cận dưới lớn hơn cận trên rõ rệt?
6. Vì sao không sửa lệch hình bằng một script sau render khi container và lớp dữ liệu đều đã ghi vị trí? Có thể tách hiệu ứng rung/phóng ở đâu?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. **Không đủ.** Pivot là một điểm, còn hình có diện tích trải quanh điểm ấy theo size, pivot nguồn, scale và góc. Một pivot sát biên vẫn có thể đưa góc hình ra ngoài; phải kiểm tra toàn footprint hoặc giải khoảng pivot từ min/max của bốn góc đã biến đổi.
2. **Không.** Độ bù chỉ làm phép ánh xạ mọi điểm tại tư thế đang xét giống nhau. Khi đổi góc ở lần sau, các điểm quay quanh pivot mới, nên quỹ đạo thường khác; giữ tư thế hiện tại và giữ chuyển động tương lai là hai yêu cầu riêng.
3. Offset được bù theo chênh lệch hai neo **ở kích thước cha hiện tại** để giữ `T`. Khi cha đổi size, mỗi anchor chuẩn hóa dịch theo một lượng khác; offset cố định không bù tiếp cho quan hệ neo cũ. Nếu muốn giữ khoảng cách tới mép phải, phải chọn quan hệ neo phù hợp thay vì chỉ giữ ảnh ở một mốc.
4. Với hình chữ nhật đã biến đổi cần nằm hoàn toàn trong một vùng chữ nhật cùng hệ trục, min/max của AABB thể hiện đúng điều kiện không vượt từng mép. Nhưng AABB của thẻ nghiêng chứa cả góc trống ngoài thẻ; chọn chính xác cần đổi điểm bằng phép nghịch đảo về hình nguồn hoặc dùng hình hit-test đã định nghĩa.
5. Vừa bằng cho một nghiệm pivot duy nhất trên trục đó và vẫn hợp lệ. Nhỏ hơn quá dung sai nghĩa là không có nghiệm tịnh tiến nào: clamp với hai cận đảo không thể tạo chỗ trống, nên phải từ chối nguyên khối hoặc dùng fallback đã được chốt, không âm thầm co chữ/hình.
6. Ba nơi tranh ghi tạo trạng thái không nhất quán, giật hoặc vùng chọn lệch phần vẽ. Chọn một nơi có thẩm quyền giải layout/giới hạn và commit; nếu cần hiệu ứng trình bày, đặt ở transform con riêng, đồng thời kiểm tra lại phần hiển thị, bounds và hit-test có theo đúng hợp đồng hay không.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ trục X/Y, chiều góc dương, đơn vị bố cục và phép đổi input sang hệ khung chứa.
- [ ] Phân biệt được anchor trong cha, pivot trong hình nguồn, điểm nắm và offset; không dùng chung một biến `origin` mơ hồ.
- [ ] Kiểm tra `q=P` luôn biến đổi thành `T` và thứ tự phép biến đổi là trừ pivot, scale, quay rồi tịnh tiến.
- [ ] So bốn góc trước/sau `pivotPreserving` và `anchorPreserving` bằng dung sai đã chọn, kể cả khi có góc quay hoặc scale âm.
- [ ] Tính min/max từ đủ bốn góc của trạng thái ứng viên mỗi khi size, scale hoặc góc thay đổi.
- [ ] Kiểm tra cả ba trường hợp footprint nhỏ hơn, vừa bằng và lớn hơn vùng an toàn; không clamp với khoảng không có nghiệm.
- [ ] Sau thao tác bị từ chối hoặc dữ liệu không hợp lệ, xác nhận snapshot, parent, safe và revision đều không đổi.
- [ ] Với kéo vượt biên, đối chiếu điểm nắm thực, pivot sau clamp và cờ `clamped`, không ép hình đuổi theo con trỏ ngoài giới hạn.
- [ ] Thử điểm nằm trong AABB nhưng ngoài hình nghiêng; hit-test phải dùng đúng hình sau đổi ngược, không dùng clipping để thay luật giới hạn.
- [ ] Xác nhận chỉ một nơi sở hữu layout/commit; renderer đọc snapshot, hiệu ứng con không âm thầm ghi đè hình học có thẩm quyền.
- [ ] Thử resize khung rộng/cao/nhỏ nhất và nội dung dài trên adapter thật; kiểm tra cả hình nhìn thấy, vùng chọn và phản hồi khi không bố trí được.

## Ghi nhớ khi nối vào một tương tác thật

Điểm neo nói đối tượng gắn tương đối với khung hoặc mốc nào. Pivot nói các điểm của hình được quay và scale quanh đâu. Bounds nói đại lượng hình học nào phải nằm trong miền nào. Đặt ba vai trò vào cùng một biến sẽ làm phép sửa này phá một hành vi khác.

Một thiết kế tối thiểu đáng tin cần có không gian và đơn vị rõ, hình học ứng viên đầy đủ, một chủ sở hữu commit và một chính sách khi không có lời giải. Khi đổi pivot hoặc anchor, nêu rõ muốn giữ vị trí nào **ngay lúc này** và quan hệ nào phải giữ **sau thay đổi tiếp theo**. Khi kéo, giữ điểm nắm cho tới khi giới hạn có chủ đích chặn nó. Khi kiểm tra, đối chiếu cả hình nhìn thấy, vùng chọn và trạng thái, không chỉ nhìn dấu gốc trong editor.

## Tài liệu tham khảo

- [Unity uGUI 2.0 — Basic Layout](https://docs.unity3d.com/Packages/com.unity.ugui@2.0/manual/UIBasicLayout.html): đối chiếu Rect Transform, anchor, pivot và sự khác nhau giữa resize với scale; không coi công thức `Card` là cách mã hóa trực tiếp mọi thuộc tính uGUI.
- [Godot 4.5 — Size and anchors](https://docs.godotengine.org/en/4.5/tutorials/ui/size_and_anchors.html): tra anchors/offsets của các mép và hành vi khi cha thay kích thước; hữu ích khi phân biệt neo một phía với kéo giãn.
- [Godot 4.5 — Control](https://docs.godotengine.org/en/4.5/classes/class_control.html): tra `pivot_offset`, `position`, `size`, scale và quan hệ với layout/container của đúng loại node. Không đồng nhất origin của Control với pivot tùy chọn trong mô hình tự xây.
- [Unity 6000.0 — Bounds](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/bounds): đối chiếu khái niệm hộp bao theo trục và các phép kiểm tra của `Bounds`; kiểm tra không gian của bounds trước khi dùng nó cho một giới hạn gameplay hoặc UI.
