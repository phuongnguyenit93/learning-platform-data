# Di chuyển theo trục thế giới, trục cục bộ và hướng camera

> **Trọng tâm:** Chọn đúng khung world, local hoặc camera để biến input thành vận tốc world, rồi đổi sang không gian lưu vị trí mà không làm sai tốc độ. **Nguyên tắc cốt lõi:** Hướng tham chiếu phải trực chuẩn và độc lập với scale hình ảnh; chỉ nơi có quyền di chuyển mới được áp độ dời và công bố kết quả thực tế.

## Mục tiêu học tập

- Phân biệt hệ trục dùng để diễn giải input với hệ trục dùng để lưu vị trí đối tượng.
- Tính hướng và độ dời theo world, local và camera mà không tăng tốc khi đi chéo hoặc mất biên độ analog.
- Tạo một khung di chuyển nằm trên mặt đất từ hướng nhìn camera, kể cả khi camera gần thẳng đứng.
- Chuyển độ dời world sang tọa độ của cha có quay và scale mà vẫn giữ tốc độ theo mét/giây.
- Đối chiếu vận tốc yêu cầu với chuyển động thực tế sau khi tích hợp vật lý, animation hoặc nền di động.

Một thao tác “đi tới” chỉ có nghĩa khi ta biết **tới theo hệ trục nào**. Cùng một cần đẩy lên có thể đưa nhân vật về hướng bắc của bản đồ, theo đầu xe đang quay, hoặc về phía trước của camera. Ba cách đó không phải ba công thức tốc độ khác nhau; chúng là ba cách diễn giải cùng dữ liệu đầu vào thành một hướng trong thế giới.

Bài học xây dựng một lõi di chuyển phẳng cho nguyên mẫu game. Ta đi từ hợp đồng điều khiển đến vector vận tốc, xử lý camera nghiêng và cha có co giãn, rồi chạy một chương trình Node.js có kết quả đối chiếu. Mẫu không có va chạm, trọng lực hay renderer; phần tích hợp chỉ rõ ranh giới cần thay khi đưa nó vào engine.

## 1. Chốt hợp đồng trước khi chọn một hàm di chuyển

### “Đi tới” thuộc về ai?

Xét một xe thư trên sân phẳng. Xe đang quay sang phải của bản đồ, còn camera ở bên kia sân nhìn chéo xuống. Nếu người chơi giữ nút đi tới:

| Chế độ | Hướng tham chiếu | Hành vi mong muốn |
| --- | --- | --- |
| World-relative | Các trục cố định của sân | Nút tới luôn đi theo một hướng world đã công bố |
| Local-relative | Hướng lái của xe | Nút tới đi theo đầu xe, dù camera ở đâu |
| Camera-relative | Hướng điều khiển do camera cung cấp | Nút tới đi về phía trước của camera trên mặt đất |

Không có chế độ nào luôn tốt hơn. Game chiến thuật từ trên xuống có thể cần hướng world ổn định. Xe có lái thường dùng local. Nhân vật góc nhìn thứ ba thường dùng camera-relative. Đổi chế độ giữa chừng cũng là một quyết định thiết kế: cùng phím đang giữ có đổi hướng ngay khi camera cắt cảnh không, hay chờ người chơi nhả rồi nhấn lại?

Hợp đồng tối thiểu cần ghi:

1. Đầu vào là ý định, chẳng hạn `x = phải/trái`, `y = tới/lùi`, mỗi thành phần thuộc `[-1, 1]`.
2. Độ dài đầu vào có được giữ để đi chậm bằng cần analog không?
3. Mặt phẳng di chuyển và chiều lên là gì?
4. Tốc độ được đo trong world hay trong đơn vị local của cha?
5. Camera nghiêng, lật hoặc nhìn thẳng xuống được diễn giải ra sao?
6. Ai là nơi cuối cùng được ghi vị trí: lõi luật, character controller hay rigid body?

Bài chọn một hợp đồng cụ thể, không phải một chuẩn chung cho mọi engine:

- World 3D của phòng thử dùng quy ước tay trái: `+X` sang phải, `+Y` lên trên, `+Z` là hướng tới. Phép `cross` được định nghĩa bằng thành phần trong mã; khi chuyển engine phải đối chiếu lại dấu trục.
- Sân là mặt phẳng XZ. Input `y > 0` nghĩa là tới theo khung đang được chọn, không phải tăng độ cao Y.
- Tốc độ tối đa là mét world mỗi giây. Input nhỏ hơn một đơn vị giữ nguyên biên độ.
- Hướng lái local được cung cấp như một yaw world của gameplay, độc lập với scale hình ảnh.
- Camera-relative ở đây là **đi bộ trên sân**, không phải bay theo tia nhìn; bỏ pitch và roll khỏi khung di chuyển.

Đừng sao chép dấu trục theo thói quen. Camera Godot thường nhìn theo local `-Z`; một rig khác có thể định nghĩa hướng hình ảnh bằng trục khác. Khi nối engine, chuyển từ quy ước của nó sang hợp đồng của bộ điều khiển đúng một lần ở adapter.

### Hai không gian có thể khác nhau cùng lúc

“Di chuyển theo local” không có nghĩa là bắt buộc lưu tọa độ local, và “theo world” không có nghĩa là phải bỏ quan hệ cha–con.

- **Khung điều khiển** quyết định ý nghĩa của hai số input.
- **Không gian lưu vị trí** quyết định ba thành phần của biến `position` đang được đo so với đâu.

Một xe con có thể lưu `localPosition` dưới một bệ xoay, nhưng vẫn nhận lệnh đi bắc world. Ngược lại, một vật không có cha vẫn có thể đi theo hướng mũi của chính nó. Tách hai câu hỏi này sẽ tránh kiểu sửa “đổi hàm local thành global” nhưng vô tình thay cả thiết kế điều khiển.

## 2. Chuyển ý định thành vận tốc trong world

### Chuẩn hóa có điều kiện để giữ analog

Cho input `u = (x, y)`. Ta giới hạn độ dài của nó trong đĩa đơn vị:

```text
m = sqrt(x*x + y*y)
nếu m > 1: u = u / m
nếu m <= 1: giữ u
```

Đi chéo bàn phím `(1, 1)` vì vậy không nhanh hơn đi thẳng. Nhưng cần analog `(0,3; 0,4)` vẫn có độ lớn `0,5`, không bị đẩy lên tốc độ tối đa.

`normalize()` không đồng nghĩa với `clamp_length(1)`. Chuẩn hóa mọi input khác zero làm cần mới nghiêng một chút đã chạy hết tốc độ. Vùng chết và đường đáp ứng của tay cầm nên nằm ở lớp xử lý input trước bài toán đổi hệ trục; không áp lại một deadzone khác mà không có chủ đích.

### Dùng một cặp trục world trực chuẩn

Gọi `r` là hướng phải và `f` là hướng tới, đều biểu diễn trong world. Với mặt đất phẳng, chúng phải:

```text
|r| = |f| = 1
r dot f = 0
r dot up = f dot up = 0
```

Khi đó:

```text
wishWorld = r * u.x + f * u.y
velocityWorld = wishWorld * speed
worldDelta = velocityWorld * dt
```

Vì `r` và `f` trực chuẩn, độ dài `wishWorld` bằng độ dài input đã giới hạn. Tốc độ analog được giữ mà không cần chuẩn hóa đầu ra lần nữa.

Kiểm tra đơn vị:

| Đại lượng | Đơn vị |
| --- | --- |
| Input và hướng đơn vị | Không có đơn vị |
| `speed` | m/s |
| `velocityWorld` | m/s |
| `dt` | s |
| `worldDelta` | m |
| `positionWorld` | m tính từ gốc world |

Chỉ nhân `dt` ở nơi chuyển vận tốc thành độ dời. Nếu API engine nhận vận tốc rồi tự dùng bước vật lý, không nhân trước một lần nữa. Nếu API nhận độ dời cho một bước, phải chuyển sang mét trước khi gọi. Tên tham số có chữ “move” chưa đủ cho biết nó cần đại lượng nào.

### Khung world và khung local

Với hợp đồng bài học:

```text
World: r = (1, 0, 0), f = (0, 0, 1)
```

Cho góc lái world `theta`, ta dùng:

```text
Local-forward = (sin(theta), 0, cos(theta))
Local-right   = (cos(theta), 0, -sin(theta))
```

Ở `theta = 0`, xe hướng `+Z`. Ở `theta = pi/2`, đầu xe hướng `+X`; bên phải xe hướng `-Z`. Góc tính bằng radian. “Local” trong công thức là trục lái của xe đã được diễn giải trong world, không phải một vector còn đang nằm trong tọa độ của cha.

Nếu game dùng quaternion, có thể quay hai trục đơn vị bằng quaternion định hướng rồi tạo khung từ đó. Điều quan trọng là nguồn quay phục vụ gameplay. Một model mỹ thuật có offset 90° để sửa hướng mesh không nhất thiết phải làm lệnh đi tới quay 90° theo nó.

## 3. Tạo khung camera-relative mà không cho nhân vật bay

### Chiếu hướng nhìn xuống mặt phẳng di chuyển

Cho `up` là pháp tuyến đơn vị của mặt phẳng, `c` là hướng nhìn world của camera. Phần nằm trên mặt phẳng là:

```text
flat = c - up * dot(c, up)
f = normalize(flat)
r = normalize(cross(up, f))
```

Trong bài `up = (0, 1, 0)`, nên phép chiếu chỉ bỏ thành phần Y. Nhưng vẫn cần chuẩn hóa lại `flat`: camera càng cúi, độ dài phần nằm ngang càng ngắn. Nếu dùng trực tiếp phần ấy, nhân vật sẽ chậm dần chỉ vì người chơi cúi camera.

Ví dụ `c = (0; -0,8; 0,6)`. Phần phẳng là `(0; 0; 0,6)`, hướng tới sau chuẩn hóa là `(0, 0, 1)`. Input tới đầy vẫn tạo vận tốc ngang có độ lớn `speed`, không phải `0,6 * speed`.

Ta dựng trục phải từ **cùng** hướng tới đã chọn, thay vì tự chiếu và chuẩn hóa hai trục camera độc lập. Cách này giữ cặp trục vuông góc trên mặt đất, kể cả khi camera có roll. Đổi lại, nó có chính sách rõ: roll của camera không xoay khung đi bộ. Nếu game muốn “phải” thật sự bám cạnh ngang màn hình ngay cả khi camera lộn ngược, phải thiết kế một khung khác; đừng gọi hai chính sách đó là cùng một thuật toán.

### Camera gần nhìn thẳng đứng là trường hợp suy biến

Khi `c` gần song song với `up`, `flat` gần zero. Chuẩn hóa lúc này có thể khuếch đại sai số và làm hướng đi quay đột ngột. Mẫu dùng chính sách:

1. Chuẩn hóa hướng camera để phép so sánh không phụ thuộc độ dài vector do adapter cung cấp.
2. Nếu độ dài phần chiếu lớn hơn `1e-6`, nhận hướng mới.
3. Nếu không, dùng hướng phẳng hợp lệ gần nhất.
4. Nếu chưa có lịch sử, dùng `+Z` đã công bố trong cấu hình.

Ngưỡng này là ngưỡng góc không thứ nguyên của phòng thử, không phải dung sai mét cho va chạm. Một camera rig có yaw riêng thường có giải pháp tốt hơn: dùng yaw của rig làm hướng điều khiển, còn pitch chỉ đổi góc nhìn. Với camera từ trên xuống cố định, có thể gán trước một cặp trục màn hình–sân ổn định thay vì suy từ forward thẳng đứng.

Giữ hướng cũ chỉ giải quyết vùng gần thẳng đứng. Nếu cho camera đi xuyên qua cực rồi nghiêng sang phía đối diện, hướng chiếu có thể đảo 180°. Muốn ngăn điều đó, hạn chế pitch hoặc giữ yaw điều khiển riêng. Đừng thêm `if` đổi dấu tùy hứng khiến lùi và tới thay nghĩa không thể giải thích.

```mermaid
flowchart TD
    A["Input đã xử lý vùng chết"] --> B["Giới hạn độ dài nhưng giữ analog"]
    B --> C{"Chế độ điều khiển"}
    C --> D["Cặp trục world cố định"]
    C --> E["Cặp trục lái từ quay gameplay"]
    C --> F["Chiếu hướng camera lên mặt đất"]
    F --> G{"Hướng phẳng đủ dài?"}
    G -->|Có| H["Ghi nhớ hướng camera hợp lệ"]
    G -->|Không| I["Giữ hướng phẳng trước hoặc mặc định"]
    D --> J["Tạo vận tốc world"]
    E --> J
    H --> J
    I --> J
    J --> K["Giao bộ di chuyển có thẩm quyền"]
    K --> L["Đọc chuyển động thực để trình bày"]
```

### Hướng camera phải thuộc đúng người chơi và đúng thời điểm

Trong game nhiều người trên cùng máy, một biến camera toàn cục có thể khiến hai nhân vật cùng đi theo một góc nhìn. Hãy chuyển đúng khung camera vào lệnh của từng người chơi hoặc từng viewport.

Cũng cần chốt thứ tự trong tick. Mẫu đọc một snapshot hướng camera ở đầu lời gọi; mọi phép tính của bước ấy dùng cùng snapshot. Nếu một hệ thống quay camera nửa chừng rồi một hệ thống khác đọc lại basis, trục phải và tới có thể đến từ hai thời điểm khác nhau. Với replay hoặc mô phỏng có thẩm quyền, lưu ý định đã giải trong world hoặc thông tin khung cần để tái lập; không phụ thuộc vào camera trình bày đang được nội suy ở một máy khác.

## 4. Cha có scale: giữ tốc độ world nhưng lưu đúng local

### Không cộng hai vector khác không gian

Nếu cha có transform `P`, vị trí world của con là:

```text
pWorld = P * pLocal
```

Giả sử muốn tăng vị trí world một độ dời `dWorld`. Có hai cách tương đương khi cha giữ nguyên trong bước và khả nghịch:

```text
Cách 1:
newWorld = oldWorld + dWorld
newLocal = inverse(P) * newWorld

Cách 2:
dLocal = inverse(linearPart(P)) * dWorld
newLocal = oldLocal + dLocal
```

Cách 1 đổi **điểm**, có cả tịnh tiến. Cách 2 đổi **độ dời**, không có tịnh tiến nhưng vẫn phải có nghịch đảo quay và scale. Không dùng một hàm chỉ đổi hướng rồi bỏ scale để tính `dLocal` nếu mục tiêu là giữ chính xác `dWorld`.

Ngược lại, khi đang chọn **hướng lái** không phụ thuộc scale, ta lại không muốn cho chiều dài trục scale chi phối tốc độ. Hai mục đích khác nhau:

| Công việc | Biến đổi cần có |
| --- | --- |
| Đổi hướng lái local sang world với tốc độ world riêng | Phần quay theo hợp đồng, không tịnh tiến, không scale |
| Đổi độ dời world sang tọa độ lưu ở cha | Nghịch đảo toàn bộ phần tuyến tính, có ảnh hưởng scale |
| Đổi điểm world thành điểm local | Nghịch đảo affine, gồm cả tịnh tiến |

Bài mẫu dùng cha TRS đơn giản với scale dương, yaw quanh Y và không có shear. Quan hệ phân cấp có scale không đều kết hợp nhiều phép quay có thể tạo shear trong ma trận tổng. Khi đó phải dùng nghịch đảo affine đầy đủ của ma trận tổng, không tự chia từng thành phần theo một `lossyScale` rồi coi là xong. Một hướng gameplay cũng không nên được rút ra bằng cách chuẩn hóa riêng các cột đã bị shear rồi mặc định chúng vuông góc.

### Cha di động và nền mang nhân vật là hai bài toán khác

Công thức trên nói về độ dời chủ động của con với một transform cha trong một bước. Nếu cha cũng chạy hoặc xoay, chuyển động world quan sát được còn có phần do cha mang theo. Cần chọn một thẩm quyền:

- Nhân vật là con của nền và kế thừa chuyển động qua transform.
- Hoặc character controller nhận vận tốc nền theo hợp đồng vật lý.
- Hoặc một hệ thống chuyển động tương đối tổng hợp cả hai trong cùng bước.

Không tự cộng vận tốc nền rồi vẫn để quan hệ cha–con mang nhân vật cùng khoảng nữa. Trong một engine, controller có thể đã tích hợp hành vi nền di động; kiểm tra API trước khi thêm phép cộng. Đối với rigid body, việc đặt thẳng transform cũng có thể bỏ qua bước giải va chạm hoặc tạo mâu thuẫn với mô phỏng.

## 5. Ví dụ hoàn chỉnh: ba cách lái xe trên cùng một sân

### Dữ kiện và kết quả cần có

Phòng thử “Xe thư ba hướng” không có tường, trọng lực hay chuyển động của cha. Nó kiểm tra **độ dời yêu cầu** và việc lưu tọa độ, không chứng minh một controller đã va chạm đúng trong engine.

- Cha đặt tại `(10, 0, -4)` m, quay yaw `pi/2`, scale `(2; 1; 0,5)`.
- Xe bắt đầu ở local `(0, 0, 0)`, tức world `(10, 0, -4)`.
- Hướng lái gameplay của xe là yaw world `pi/2`, tức đầu xe nhìn `+X`.
- Camera có hướng world `(-1, -1, 0)` trước chuẩn hóa, tức phần phẳng nhìn `-X`.
- Tốc độ tối đa 4 m/s. Bước mẫu dài 0,5 s.
- Mỗi chế độ chạy trên một xe mới để không cộng dồn ba phép thử.

Giữ input `(0, 1)` phải tạo:

| Chế độ | Độ dời world | Vị trí world cuối | Vị trí local cuối |
| --- | --- | --- | --- |
| World | `(0, 0, 2)` | `(10, 0, -2)` | `(-1, 0, 0)` |
| Local | `(2, 0, 0)` | `(12, 0, -4)` | `(0, 0, 4)` |
| Camera | `(-2, 0, 0)` | `(8, 0, -4)` | `(0, 0, -4)` |

Ba số local khác nhau đáng kể vì cha có scale và quay. Điều đó không làm tốc độ world khác nhau: cả ba xe đều đi được 2 m trong phép thử không va chạm.

### Chương trình tự chứa

Lưu toàn bộ khối dưới thành `three-frames.cjs`, chạy `node three-frames.cjs`. Chương trình chỉ dùng Node tiêu chuẩn; nó in bảng ba chế độ và tự dừng bằng lỗi nếu một kiểm chứng không đạt.

```javascript
'use strict';
const assert = require('node:assert/strict');
const EPS = 1e-6;
const UP = Object.freeze([0, 1, 0]);

function finite(n, name) {
  if (typeof n !== 'number' || !Number.isFinite(n)) {
    throw new TypeError(name + ' must be finite');
  }
  return n;
}
function vec(v, name) {
  if (!Array.isArray(v) || v.length !== 3) {
    throw new TypeError(name + ' must have 3 components');
  }
  return v.map((n, i) => finite(n, name + '[' + i + ']'));
}
function add(a, b) { return a.map((n, i) => n + b[i]); }
function mul(a, k) { return a.map(n => n * k); }
function dot(a, b) { return a.reduce((s, n, i) => s + n * b[i], 0); }
function cross(a, b) {
  return [a[1]*b[2]-a[2]*b[1],
          a[2]*b[0]-a[0]*b[2],
          a[0]*b[1]-a[1]*b[0]];
}
function length(v) { return Math.hypot(...v); }
function unit(v, name) {
  const n = length(v);
  if (!(n > 0) || !Number.isFinite(n)) {
    throw new RangeError(name + ' has no usable direction');
  }
  return v.map(x => x / n);
}
function yawVector(v, yaw) {
  const c = Math.cos(yaw), s = Math.sin(yaw);
  return [c*v[0]+s*v[2], v[1], -s*v[0]+c*v[2]];
}
function inputDisc(u) {
  if (!Array.isArray(u) || u.length !== 2) {
    throw new TypeError('input must have 2 components');
  }
  const a = u.map((n, i) => finite(n, 'input[' + i + ']'));
  if (a.some(n => Math.abs(n) > 1)) throw new RangeError('input range');
  const n = Math.hypot(...a);
  return n > 1 ? a.map(x => x / n) : a;
}
function parentConfig(value) {
  if (value === null || typeof value !== 'object') {
    throw new TypeError('parent required');
  }
  const t = vec(value.translation, 'translation');
  const s = vec(value.scale, 'scale');
  const yaw = finite(value.yaw, 'parent yaw');
  if (s.some(n => n < EPS || n > 1e6)) {
    throw new RangeError('parent needs positive, bounded scale');
  }
  return Object.freeze({
    translation: Object.freeze(t),
    scale: Object.freeze(s), yaw
  });
}
function toWorldPoint(p, parent) {
  const scaled = p.map((n, i) => n * parent.scale[i]);
  return vec(add(parent.translation, yawVector(scaled, parent.yaw)), 'world point');
}
function toLocalPoint(p, parent) {
  const relative = p.map((n, i) => n - parent.translation[i]);
  return vec(yawVector(relative, -parent.yaw)
    .map((n, i) => n / parent.scale[i]), 'local point');
}
function toLocalDelta(d, parent) {
  return vec(yawVector(d, -parent.yaw)
    .map((n, i) => n / parent.scale[i]), 'local delta');
}
function cameraFrame(raw, previousForward) {
  const c = unit(vec(raw, 'camera forward'), 'camera forward');
  const flat = add(c, mul(UP, -dot(c, UP)));
  const hasHeading = length(flat) > EPS;
  const forward = hasHeading ? unit(flat, 'flat forward') : [...previousForward];
  const right = unit(cross(UP, forward), 'right');
  return { right, forward, source: hasHeading ? 'projected' : 'retained' };
}

class PlanarMover {
  #parent;
  #local;
  #speed;
  #lastCamera = [0, 0, 1];
  constructor({ parent, localPosition, speed }) {
    this.#parent = parentConfig(parent);
    this.#local = vec(localPosition, 'local position');
    this.#speed = finite(speed, 'speed');
    if (speed < 0 || speed > 1e6) throw new RangeError('speed range');
    toWorldPoint(this.#local, this.#parent);
  }
  snapshot() {
    return {
      localPosition: [...this.#local],
      worldPosition: toWorldPoint(this.#local, this.#parent),
      lastCameraForward: [...this.#lastCamera]
    };
  }
  step({ mode, input, dt, facingYaw = 0, cameraForward = [0, 0, 1] }) {
    if (!['world', 'local', 'camera'].includes(mode)) {
      throw new RangeError('unknown mode');
    }
    finite(dt, 'dt');
    finite(facingYaw, 'facing yaw');
    if (dt < 0 || dt > 0.5) throw new RangeError('dt outside lab range');
    const u = inputDisc(input);
    let frame;
    if (mode === 'camera') {
      frame = cameraFrame(cameraForward, this.#lastCamera);
    } else {
      const yaw = mode === 'local' ? facingYaw : 0;
      frame = {
        right: yawVector([1, 0, 0], yaw),
        forward: yawVector([0, 0, 1], yaw), source: mode
      };
    }
    const velocity = vec(mul(add(mul(frame.right, u[0]),
      mul(frame.forward, u[1])), this.#speed), 'velocity');
    const delta = vec(mul(velocity, dt), 'delta');
    const before = toWorldPoint(this.#local, this.#parent);
    const expectedWorld = vec(add(before, delta), 'new world point');
    const nextLocal = toLocalPoint(expectedWorld, this.#parent);
    const nextWorld = toWorldPoint(nextLocal, this.#parent);
    // Compute all values before commit: a rejected request changes nothing.
    if (dt > 0) {
      this.#local = nextLocal;
      if (mode === 'camera') this.#lastCamera = [...frame.forward];
    }
    return {
      frameSource: frame.source,
      velocityWorld: velocity,
      requestedWorldDelta: delta,
      proposedWorldPosition: nextWorld,
      snapshot: this.snapshot()
    };
  }
}

function close(actual, expected, epsilon = 1e-9) {
  assert.equal(actual.length, expected.length);
  actual.forEach((n, i) => assert.ok(
    Math.abs(n - expected[i]) <= epsilon,
    JSON.stringify({ actual, expected, index: i })
  ));
}
const parent = {
  translation: [10, 0, -4], yaw: Math.PI / 2, scale: [2, 1, 0.5]
};
function fresh() {
  return new PlanarMover({ parent, localPosition: [0, 0, 0], speed: 4 });
}
const rows = [];
for (const [mode, expectedWorld, expectedLocal] of [
  ['world', [10, 0, -2], [-1, 0, 0]],
  ['local', [12, 0, -4], [0, 0, 4]],
  ['camera', [8, 0, -4], [0, 0, -4]]
]) {
  const result = fresh().step({ mode, input: [0, 1], dt: 0.5,
    facingYaw: Math.PI / 2, cameraForward: [-1, -1, 0] });
  close(result.snapshot.worldPosition, expectedWorld);
  close(result.snapshot.localPosition, expectedLocal);
  assert.ok(Math.abs(length(result.requestedWorldDelta) - 2) < 1e-9);
  rows.push({ mode, world: expectedWorld.join(', '), local: expectedLocal.join(', ') });
}
console.table(rows);

const diagonal = fresh().step({ mode: 'world', input: [1, 1], dt: 0.5 });
assert.ok(Math.abs(length(diagonal.requestedWorldDelta) - 2) < 1e-9);
const analog = fresh().step({ mode: 'world', input: [0.3, 0.4], dt: 0.5 });
close(analog.requestedWorldDelta, [0.6, 0, 0.8]);
close(analog.snapshot.localPosition, [-0.4, 0, 1.2]);

const cameraMover = fresh();
cameraMover.step({ mode: 'camera', input: [0, 1], dt: 0.5,
  cameraForward: [-1, -1, 0] });
const vertical = cameraMover.step({ mode: 'camera', input: [0, 1], dt: 0.5,
  cameraForward: [0, -1, 0] });
assert.equal(vertical.frameSource, 'retained');
close(vertical.snapshot.worldPosition, [6, 0, -4]);
const defaultHeading = fresh().step({ mode: 'camera', input: [0, 1], dt: 0.5,
  cameraForward: [0, -1, 0] });
close(defaultHeading.requestedWorldDelta, [0, 0, 2]);

const untouched = fresh();
const original = untouched.snapshot();
assert.throws(() => untouched.step({ mode: 'world', input: [2, 0], dt: 0.1 }));
assert.throws(() => untouched.step({ mode: 'camera', input: [0, 1], dt: 0.1,
  cameraForward: [0, 0, 0] }));
assert.deepEqual(untouched.snapshot(), original);
untouched.step({ mode: 'camera', input: [0, 1], dt: 0,
  cameraForward: [-1, 0, 0] });
assert.deepEqual(untouched.snapshot(), original);
const detached = untouched.snapshot();
detached.localPosition[0] = 999;
assert.deepEqual(untouched.snapshot(), original);

// Same world displacement, expressed in the parent's coordinates.
close(toLocalDelta([0.6, 0, 0.8], parentConfig(parent)), [-0.4, 0, 1.2]);
console.log('PASS: three modes, analog, diagonal, vertical camera and atomic input');
```

### Đọc dấu vết và giới hạn của mẫu

Chương trình in ba hàng world/local như bảng dự kiến rồi in `PASS`. Giá trị thực có thể có số rất nhỏ gần zero do `sin`, `cos` và tính toán số thực. Các assertion so sánh bằng dung sai `1e-9` m trong miền nhỏ của phòng thử, không so JSON của vector với các số thập phân đã làm tròn.

Bốn lựa chọn thiết kế đáng chú ý:

- **Giải ý định trong world trước:** cả ba chế độ cùng đi qua một đường tốc độ và thời gian. Sau này thêm tăng tốc hay va chạm vào đường này không cần sao chép ba bộ luật.
- **Tách quay gameplay khỏi cha có scale:** đầu xe theo `facingYaw` world; cha chỉ là không gian lưu tọa độ. Nếu đầu xe phải kế thừa yaw cha, adapter phải tính yaw world tương ứng trước khi gọi.
- **Đổi điểm cuối qua inverse:** chiều dài local có thể thay đổi, nhưng độ dời world vẫn đúng 4 m/s nhân thời gian và biên độ input.
- **Chuẩn bị trước commit:** input sai, camera zero hoặc phép đổi ra số không hữu hạn đều bị từ chối trước khi thay vị trí hoặc hướng camera đã nhớ. Snapshot trả ra là bản sao, sửa nó không sửa xe.

Có các nhánh biên cụ thể: đi chéo bị giới hạn; analog nửa mức đi nửa tốc độ; camera nhìn thẳng xuống dùng lịch sử; hướng camera zero bị coi là dữ liệu lỗi; `dt = 0` không cập nhật cả vị trí lẫn lịch sử. Việc giới hạn `dt <= 0,5` s là điều kiện đầu vào của mô hình, **không phải** giải pháp chung cho khung hình chậm. Vòng lặp thật cần có chính sách tiếp nhận thời gian, số bước và pause trước khi gọi bộ di chuyển.

Mẫu cho phép scale cha dương trong miền `[1e-6, 1e6]` và không có shear; scale zero hoặc âm bị từ chối có chủ đích. Đây là giới hạn của chương trình minh họa, không phải kết luận rằng engine không thể biểu diễn reflection hay ma trận affine tổng quát.

## 6. Đưa cùng hợp đồng vào một controller thật

### Tách vận tốc mong muốn và chuyển động đã xảy ra

Đường tích hợp nên có hình dạng:

```text
input snapshot + movement frame
          ↓
world desired velocity
          ↓
controller / physics authority
          ↓
actual displacement + contacts + updated state
          ↓
animation, camera follow, footstep and debug drawing
```

Khi có tường, `speed * dt` là quãng đường **yêu cầu**, không phải một đảm bảo về quãng đường thực tế. Đi chéo vào tường có thể tạo trượt theo mặt tường. Animation đi bộ và âm thanh bước chân nên dùng chuyển động thực phù hợp, không phát đầy đủ chỉ vì nút đang giữ.

Một kiểu adapter cho character controller mặt đất sẽ chỉ thay phần vận tốc tiếp tuyến bằng ý định mới và giữ phần thẳng đứng do trọng lực/nhảy quản lý. Với `up` đơn vị:

```text
verticalVelocity = up * dot(oldVelocity, up)
requestedVelocity = desiredPlanarVelocity + verticalVelocity
```

Đừng gán cả vector thành `desiredPlanarVelocity` mỗi tick rồi ngạc nhiên vì nhân vật ngừng rơi. Công thức cũng chưa xử lý độ dốc, bám đất, vận tốc nền hoặc trượt; chúng là phần của controller, cần có quy tắc riêng.

Với Godot `CharacterBody3D`, đọc tài liệu đúng phiên bản cho `velocity` và `move_and_slide()`: vận tốc và độ dời không phải cùng đại lượng. Với Unity, phân biệt các phép đổi điểm, vector có scale và direction không scale; chọn chúng theo mục đích ở bảng phần 4, không theo tên “local movement”. Một API chỉ quay hướng không thể thay nghịch đảo affine khi ghi tọa độ con.

### Mặt đất dốc, không trọng lực và camera đổi cảnh

Bài chọn mặt đất phẳng. Nếu dùng pháp tuyến dốc làm `up`, phải quyết định tốc độ đo dọc mặt dốc hay theo mặt phẳng world. Chiếu lên dốc rồi giữ nguyên độ dài khác với giữ tốc độ ngang rồi để controller tự nâng Y. Đừng vừa đổi cơ sở theo một normal còn nhiễu vừa dùng cơ sở ấy làm hướng camera, nếu chưa làm rõ chuyển tiếp ở mép dốc.

Với game bay, có thể dùng đủ ba trục quay của camera và một input lên/xuống. Khi đó bỏ pitch không còn đúng. Camera-relative cho bay và camera-relative cho đi bộ là hai hợp đồng khác nhau dù cùng dựa vào camera.

Khi camera cắt cảnh hoặc đổi viewport:

- Chọn khung mới ở biên tick đã công bố.
- Nếu đổi hướng ngay gây nguy hiểm hoặc trái dự đoán, hủy ý định đang giữ và chờ trung tính theo chính sách input.
- Reset hướng dự phòng khi bắt đầu một phiên mới nếu không muốn hướng từ phiên cũ rò sang.
- Giữ renderer nội suy tách khỏi hướng gameplay nếu replay hoặc mô phỏng yêu cầu nhất quán.

Mẫu `PlanarMover` không có hàm đổi cha, teleport hay reset. Bài thử tạo instance mới khi cần một ván độc lập. Trong dự án, thêm các thao tác đó bằng API có chủ sở hữu và kiểm tra lại các cache hướng, vị trí trước–sau, vận tốc và snapshot.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân | Hệ quả thực tế | Cách kiểm tra và sửa |
| --- | --- | --- | --- |
| Bấm tới làm nhân vật bay lên khi ngước camera | Hướng nhìn 3D bị dùng như hướng đi bộ | Pitch của camera điều khiển độ cao ngoài luật đi trên sân | Vẽ `cameraForward` và hướng sau phép chiếu; dựng khung phẳng trước khi tính tốc độ |
| Đi chậm hơn khi camera cúi | Dùng phần chiếu có độ dài nhỏ hơn một làm hệ số tốc độ | Cùng biên độ input nhưng quãng đường đổi theo góc nhìn | Chuẩn hóa trục tham chiếu sau phép chiếu; không chuẩn hóa lại biên độ analog |
| Đi chéo nhanh hơn | Hai trục input đầy được cộng mà không giới hạn độ dài | `(1,1)` tạo tốc độ gấp `sqrt(2)` lần đi thẳng | Giới hạn độ dài input ở một; đối chiếu quãng đường của `(1,0)` và `(1,1)` cùng thời gian trong vùng không va chạm |
| Cần analog mới nghiêng nhẹ đã chạy nhanh nhất | Mọi input khác zero bị chuẩn hóa | Mất khả năng đi chậm và khó điều khiển gần mép sân | Dùng giới hạn độ dài; thử `(0,3; 0,4)` phải có biên độ `0,5` |
| Cha scale lớn khiến xe nhanh hơn | Cộng độ dời world vào biến local, hoặc dùng trục có scale làm hướng | Sai cả hướng lẫn quãng đường world dù thông số speed không đổi | Giữ tốc độ world riêng; đổi điểm cuối bằng inverse của cha; thử cha quay và scale không đều |
| Đổi camera làm hai người cùng đổi hướng | Lấy camera toàn cục thay vì camera của người chơi | Lệnh của viewport này bị diễn giải theo viewport khác | Truyền khung vào đúng controller; thử hai viewport quay khác nhau và log ID camera cùng ID người chơi |
| Nhân vật mất trọng lực khi có input | Ghi đè toàn bộ vận tốc bằng vận tốc phẳng | Nhân vật ngừng rơi hoặc mất xung nhảy trong lúc di chuyển ngang | Xác định ai sở hữu vận tốc dọc `up`; giữ phần ấy khi cập nhật ý định ngang, kiểm tra cả bước không có input |

Để điều tra, nên vẽ ba mũi tên khác màu và có nhãn: trục tới của gameplay, trục tới camera sau phép chiếu và độ dời world thực. Hiển thị cả tên chế độ, `dt`, biên độ input và ID camera. Màu sắc một mình không đủ phân biệt. Nếu chỉ nhìn mesh đang quay, rất dễ nhầm một offset mỹ thuật với một lỗi đổi không gian.

## Bài thực hành

### Bài 1. Cùng thao tác, ba hợp đồng

Dùng một xe không có cha, bắt đầu ở world `(2, 0, 3)`. Tốc độ 6 m/s, bước 0,25 s, input `(0, 1)`. Hướng lái world là `pi/2`; hướng camera world là `(0, -3, -4)`. Áp dụng đúng hợp đồng XZ của bài.

Hãy tính hướng tới, độ dời và vị trí cuối cho ba phép thử **độc lập** world/local/camera. Sau đó cho biết đổi góc lái có ảnh hưởng tới phép thử world hoặc camera trong hợp đồng này không. Đầu ra là bảng ba hàng và một câu giải thích.

### Bài 2. Lưu local nhưng cam kết theo mét world

Dùng cha và vị trí đầu của mẫu: translation `(10,0,-4)`, yaw `pi/2`, scale `(2; 1; 0,5)`, xe local `(0,0,0)`. Cho world mode, input `(0,3;0,4)`, tốc độ 4 m/s, `dt = 0,5` s.

Tính biên độ input, vận tốc world, độ dời world, local cuối và world cuối. Một bạn cộng trực tiếp độ dời world vào local. Tính world cuối mà cách sai ấy tạo ra và chỉ ra vì sao độ dài đoạn đường không còn đúng. Không lấy trị tuyệt đối để che dấu trục bị đổi.

### Bài 3. Camera thẳng đứng và lịch sử đúng phiên

Một mover mới có hướng dự phòng `+Z`, tốc độ 2 m/s, local/world ban đầu zero dưới cha identity. Chạy tuần tự bốn lời gọi ở camera mode:

| Bước | Input | `dt` | `cameraForward` |
| --- | --- | --- | --- |
| A | `(0,1)` | `0,5` | `(0,-1,0)` |
| B | `(0,1)` | `0,5` | `(1,-1,0)` |
| C | `(0,1)` | `0` | `(0,0,-1)` |
| D | `(0,1)` | `0,5` | `(0,-1,0)` |

Lập bảng nguồn khung (`projected`/`retained`), hướng đã nhớ và vị trí sau từng bước. Tính kết quả nếu C có `dt = 0,5` thay vì zero. Cuối cùng nêu hai điều cần đặt lại nếu cùng hệ thống được dùng cho một phiên game mới, nhưng không được vô tình sửa phiên cũ đang được trình bày.

### Bài 4. Cắt camera mà không bẻ hướng phím đang giữ

Thiết kế một adapter input **bên ngoài** `PlanarMover`. Đây là ca độc lập: tạo mover mới của phiên `S2`, cha identity, vị trí zero, tốc độ 2 m/s, hướng dự phòng mặc định `+Z`; mọi bước di chuyển dùng camera mode và `dt=0,5` s. Adapter ban đầu chọn camera `A` có forward `(0,0,1)` và cờ `waitingNeutral=false`.

Áp dụng đúng các quy tắc sau:

- Mỗi mẫu input có `sessionId`, `cameraId` và hai trục. Mẫu sai phiên hoặc sai camera bị bỏ trước mọi cập nhật, kể cả khi input bằng zero.
- Sự kiện cắt sang camera khác cập nhật ID/forward và đặt `waitingNeutral=true`, nhưng không gọi `step`.
- Khi đang chờ, input khác zero bị bỏ. Một mẫu hợp lệ `(0,0)` chỉ hạ cờ, không gọi `step` và không đổi hướng camera đã nhớ.
- Khi không chờ, mẫu hợp lệ gọi `step` với forward hiện tại. Cập nhật forward trên cùng ID camera không phải cắt cảnh, không tự đặt lại cờ.

Chạy tuần tự các sự kiện:

| Sự kiện | Dữ liệu |
| --- | --- |
| 1 | Mẫu `S2/A`, input `(0,1)` |
| 2 | Cắt sang `B`, forward `(-1,0,0)` |
| 3 | Mẫu `S2/A`, input `(0,0)` |
| 4 | Mẫu `S2/B`, input `(0,1)` |
| 5 | Mẫu `S2/B`, input `(0,0)` |
| 6 | Mẫu `S2/B`, input `(0,1)` |
| 7 | Camera `B` cập nhật forward thành `(0,-1,0)` |
| 8 | Mẫu phiên cũ `S1/B`, input `(0,1)` |
| 9 | Mẫu `S2/B`, input `(0,1)` |

Đầu ra cần có: mã giả xử lý mẫu theo đúng thứ tự kiểm tra; bảng vị trí world, hướng dự phòng và cờ sau cả chín sự kiện; giải thích vì sao sự kiện 3 không được mở khóa và sự kiện 9 vẫn có hướng đi hợp lệ. Đề này dùng input zero chính xác; nếu triển khai deadzone thì xử lý nó trước adapter theo một chính sách đã công bố.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Khoảng đi đầy là `6 * 0,25 = 1,5` m. Mỗi hàng bắt đầu lại ở `(2,0,3)`.

| Chế độ | Hướng tới world | Độ dời world | Vị trí cuối |
| --- | --- | --- | --- |
| World | `(0; 0; 1)` | `(0; 0; 1,5)` | `(2; 0; 4,5)` |
| Local | `(1; 0; 0)` | `(1,5; 0; 0)` | `(3,5; 0; 3)` |
| Camera | `(0; 0; -1)` | `(0; 0; -1,5)` | `(2; 0; 1,5)` |

Các bộ tọa độ có dấu phẩy thập phân trong bảng được đọc theo các thành phần đã ngăn bằng dấu chấm phẩy khi cần. Camera có phần phẳng `(0,0,-4)`, chuẩn hóa thành `-Z`. Đổi hướng lái chỉ đổi local mode vì world và camera mode không đọc hướng lái để tạo khung. Nó vẫn có thể đổi hình ảnh nhân vật nếu một hệ thống khác phụ trách hiển thị.

**Bài 2.** Input có độ dài `sqrt(0,3²+0,4²)=0,5`, không bị chuẩn hóa lên một. Vận tốc là `(1,2;0;1,6)` m/s và độ dời là `(0,6;0;0,8)` m. Nghịch đảo quay cha đưa độ dời thành `(-0,8;0;0,6)` trước khi chia scale, cho `dLocal=(-0,4;0;1,2)`. World cuối là `(10,6;0;-3,2)`. Độ dài đoạn đi là 1 m.

Nếu cộng sai `dWorld` vào local, local cuối thành `(0,6;0;0,8)`. Sau scale và yaw cha, độ dời world thật là `(0,4;0;-1,2)`; world cuối là `(10,4;0;-5,2)`. Độ dài là `sqrt(0,4²+1,2²)=sqrt(1,6)`, khoảng 1,264911 m. Sai cả hướng lẫn độ dài, dù từng số input nhìn có vẻ hợp lệ.

**Bài 3.** Bước C vẫn tính được một khung đề xuất nhưng quy tắc `dt=0` không commit vị trí hoặc lịch sử.

| Bước | Nguồn khung | Hướng nhớ sau bước | Vị trí world sau bước |
| --- | --- | --- | --- |
| A | retained | `+Z` | `(0,0,1)` |
| B | projected | `+X` | `(1,0,1)` |
| C | projected | `+X` | `(1,0,1)` |
| D | retained | `+X` | `(2,0,1)` |

Nếu C có `dt=0,5`, nó đi thêm `-Z` một mét, vị trí thành `(1,0,0)` và hướng nhớ thành `-Z`; D tiếp tục `-Z` đến `(1,0,-1)`.

Với phiên mới, tối thiểu đặt lại trạng thái vị trí/vận tốc theo điểm xuất phát và lịch sử hướng camera theo cấu hình của phiên. Đồng thời dùng danh tính phiên hoặc instance mới để callback/snapshot cũ không được áp vào controller mới. Không chỉ sửa trực tiếp một object snapshot mà renderer phiên cũ còn giữ.

**Bài 4.** Adapter kiểm tra danh tính trước cờ chờ để một mẫu zero của camera cũ không vô tình mở khóa camera mới:

```text
onSample(sample):
    nếu sample.sessionId != activeSession: bỏ mẫu
    nếu sample.cameraId != activeCameraId: bỏ mẫu
    nếu waitingNeutral:
        nếu sample.axes == (0, 0): waitingNeutral = false
        kết thúc, không gọi mover.step
    mover.step(mode="camera", input=sample.axes,
               dt=0.5, cameraForward=activeCameraForward)
```

Các nhánh “bỏ mẫu” đều kết thúc ngay. Handler cắt cảnh chỉ cập nhật camera và đặt cờ; handler đổi forward cùng ID chỉ cập nhật forward. Mover của `S2` là instance mới, không tái dùng lịch sử camera của `S1`.

| Sự kiện | Kết quả xử lý | Vị trí world | Hướng nhớ | `waitingNeutral` |
| --- | --- | --- | --- | --- |
| 1 | Di chuyển theo `projected` | `(0,0,1)` | `+Z` | false |
| 2 | Chọn B, chưa gọi mover | `(0,0,1)` | `+Z` | true |
| 3 | Bỏ do ID camera A đã cũ | `(0,0,1)` | `+Z` | true |
| 4 | Bỏ do chưa về trung tính | `(0,0,1)` | `+Z` | true |
| 5 | Mở khóa, chưa gọi mover | `(0,0,1)` | `+Z` | false |
| 6 | Di chuyển theo `projected` | `(-1,0,1)` | `-X` | false |
| 7 | Chỉ đổi forward của B | `(-1,0,1)` | `-X` | false |
| 8 | Bỏ do phiên S1 đã cũ | `(-1,0,1)` | `-X` | false |
| 9 | Di chuyển theo `retained` | `(-2,0,1)` | `-X` | false |

Mỗi bước thật đi một mét. Ở sự kiện 3, zero không có thẩm quyền với camera B nên không đổi cờ. Ở sự kiện 9, camera thẳng đứng không cung cấp hướng phẳng mới; mover giữ `-X` đã được commit tại sự kiện 6. Chọn camera mới và đổi lịch sử fallback là hai thao tác khác nhau, không nên gộp ngầm.

</details>

## Câu hỏi tự kiểm tra

1. Một đối tượng lưu `localPosition` dưới cha quay có bắt buộc nhận điều khiển local-relative không? Phân biệt hai quyết định thiết kế.
2. Với input `(0,2;0)` và tốc độ tối đa 5 m/s, chuẩn hóa mọi input khác zero làm thay đổi điều gì? Vì sao chuẩn hóa basis lại không gây cùng lỗi đó?
3. Tại sao phải kiểm tra độ dài hình chiếu camera trước khi chuẩn hóa? Phương án giữ hướng trước có tự loại bỏ cú đảo hướng khi camera đi xuyên qua cực thẳng đứng không?
4. Cha có scale không đều: dùng phép đổi direction bỏ scale để chuyển một độ dời world sang local có đúng không? Hãy nêu phép đổi cần dùng và giả định để nó hợp lệ.
5. Một controller nhận vận tốc m/s và tự tích phân theo bước vật lý. Nếu adapter nhân vận tốc với `dt` trước khi truyền, lỗi đơn vị và kết quả theo tốc độ tick là gì? Animation nên dựa vào chuyển động nào khi có tường?
6. Vì sao `dt=0`, camera sai dữ liệu và callback của phiên cũ phải có chính sách riêng? Chỉ sao chép snapshot có đủ ngăn callback cũ điều khiển một mover mới không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

**Câu 1.** Không. Local/world của biến vị trí mô tả nơi lưu dữ liệu, còn local/world/camera của input mô tả khung diễn giải ý định. Có thể tính hướng bắc world trước, rồi dùng inverse của cha để lưu điểm cuối local; quan hệ cha–con không buộc đổi luật điều khiển.

**Câu 2.** Biên độ đúng là `0,2`, nên tốc độ đúng là 1 m/s; chuẩn hóa input lên một khiến tốc độ thành 5 m/s và mất khả năng đi chậm. Basis cần có độ dài một để nó chỉ cung cấp hướng; nhân basis với input còn nguyên biên độ mới giữ được cường độ điều khiển.

**Câu 3.** Khi camera thẳng đứng, hình chiếu bằng zero, không có hướng để chuẩn hóa; khi rất nhỏ, sai số dễ bị khuếch đại. Ngưỡng sau khi chuẩn hóa forward giúp nhận diện vùng suy biến để dùng hướng trước hoặc mặc định. Fallback chỉ xử lý vùng đó, không bảo đảm liên tục khi camera vượt qua cực rồi hình chiếu hợp lệ trở lại ở phía ngược; cần chính sách rig yaw/pitch hoặc chuyển tiếp rõ ràng nếu muốn tránh đảo.

**Câu 4.** Không. Độ dời phải bù cả quay lẫn scale; bỏ scale làm tốc độ world lệch khi ghi local. Dùng inverse phần tuyến tính của cha cho vector độ dời, hoặc đổi điểm cuối world bằng inverse affine rồi lưu local. Cha phải khả nghịch; mẫu còn giới hạn scale dương, hữu hạn và không shear, nên không được dùng nguyên mẫu cho cấu hình ngoài hợp đồng.

**Câu 5.** Nhân trước làm đại lượng truyền thành mét thay vì m/s; controller lại nhân thời gian nên độ dời thành `v * dt²`. Cùng một giây, bước nhỏ hơn làm nhân vật chậm hơn thay vì giữ tốc độ. Giao đúng vận tốc cho API ấy; animation/bước chân cần chuyển động thực sau va chạm phù hợp, không chỉ tốc độ yêu cầu khi người chơi đang đẩy vào tường.

**Câu 6.** Theo hợp đồng mẫu, `dt=0` chỉ tính đề xuất chứ không commit cả vị trí lẫn lịch sử camera; dữ liệu sai phải bị từ chối trước commit, không đầu độc fallback bằng zero/NaN. Callback cũ cần bị lọc bằng ID phiên/camera hoặc cơ chế hủy tương đương trước khi gọi mover mới. Snapshot được sao chép chỉ tránh chia sẻ tham chiếu trạng thái; nó không xác thực ai đang gửi lệnh và không thay thế kiểm tra danh tính.

</details>

## Checklist nghiệm thu

- [ ] Công bố chiều các trục và kiểm chứng adapter forward của engine bằng một lệnh đi tới, không đoán dấu từ tên API.
- [ ] Ghi rõ chế độ input của từng controller và không gian lưu vị trí; thử một vật lưu local nhưng đi theo world.
- [ ] Kiểm tra hai trục basis có độ dài một, trực giao nhau và vuông góc `up` trong sai số đã chọn.
- [ ] So sánh quãng đường đi thẳng với đi chéo trong cùng thời gian, không va chạm; cả hai phải đạt cùng tốc độ tối đa.
- [ ] Thử analog `(0,3;0,4)` và xác nhận tốc độ bằng một nửa tối đa, không chuẩn hóa mất biên độ.
- [ ] Thử camera ngang, cúi và thẳng đứng trên cả mover mới lẫn mover đã có lịch sử; hướng đi không có thành phần dọc `up`.
- [ ] Thử cha quay cùng scale không đều trong miền hợp lệ; đổi world → local → world phải khớp điểm cuối và quãng đường yêu cầu.
- [ ] Xác minh hợp đồng API chuyển động là vận tốc hay độ dời và chỉ nhân `dt` ở đúng một nơi.
- [ ] Khi nối vật lý, kiểm tra tường/nhảy và so sánh độ dời yêu cầu với thực tế; không ghi đè vận tốc dọc hoặc cho hai hệ thống cùng ghi vị trí.
- [ ] Thử `dt=0`, input vượt miền, camera zero và số không hữu hạn; mọi nhánh không hợp lệ phải giữ nguyên trạng thái.
- [ ] Thử hai viewport, cắt camera lúc giữ nút và callback phiên cũ; chỉ lệnh đúng người chơi/phiên/camera được tới mover.
- [ ] Khởi tạo instance mới hoặc API reset có kiểm soát cho ván mới; xác nhận không sửa ngược snapshot mà renderer ván cũ còn giữ.

## Ghi nhớ khi đưa vào nguyên mẫu

Không gian quyết định **ý nghĩa** của vector; đơn vị và chuẩn hóa quyết định **độ lớn** của chuyển động. Đọc hai số input, chọn một khung trực chuẩn theo thiết kế, tạo vận tốc world, rồi giao cho đúng nơi có quyền di chuyển. Nếu vị trí được lưu dưới cha, đổi không gian lưu sau khi đã chốt ý định thay vì để scale cha âm thầm thay luật tốc độ.

Khi thử, đổi riêng từng yếu tố: hướng nhân vật, camera pitch/yaw, scale cha, biên độ analog và bước thời gian. So sánh vector yêu cầu với vị trí thực rồi mới nhìn cảm giác. Một phòng thử tính đúng không thay thế thử va chạm, nền di động, camera cắt cảnh hoặc thao tác trên thiết bị thật.

## Tài liệu tham khảo

- [Godot Engine — Using 3D transforms](https://docs.godotengine.org/en/stable/tutorials/3d/using_transforms.html): đối chiếu basis, quan hệ quay local/parent, quy ước hướng và ảnh hưởng của scale. Các công thức yaw `+Z` và phòng thử trong bài là thiết kế riêng, không sao chép nguyên quy ước forward của Godot.
- [Unity 6.0 — Transform.TransformDirection](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/transformdirection): tra phép đổi direction từ local sang world không mang tịnh tiến hoặc scale; dùng để phân biệt mục đích chọn hướng với mục đích đổi độ dời.
- [Unity 6.0 — Transform.InverseTransformVector](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/transform/inversetransformvector): tra phép đổi vector world về local có ảnh hưởng scale; đối chiếu khi vận tốc/độ dời cần được lưu trong hệ của cha.
- [Godot Engine — CharacterBody3D](https://docs.godotengine.org/en/stable/classes/class_characterbody3d.html): tra `velocity`, `move_and_slide()`, nhịp physics và sự khác nhau giữa chuyển động yêu cầu với chuyển động thực tế sau xử lý nền/va chạm. Đọc đúng phiên bản engine dự án đã chốt vì nhánh `stable` có thể thay đổi.
