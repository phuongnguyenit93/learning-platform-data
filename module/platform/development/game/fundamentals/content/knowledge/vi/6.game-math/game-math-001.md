# Hệ tọa độ, đơn vị đo và chuyển đổi giữa các không gian

> **Trọng tâm bài học:** xác định không gian, gốc, chiều trục và đơn vị của từng đại lượng trên đường từ luật chơi tới màn hình rồi trở về tương tác. **Nguyên tắc cốt lõi:** ghép đúng chiều các phép đổi và kiểm chứng bằng mốc độc lập; không sửa sai lệch bằng những hằng số cộng trừ theo cảm giác.

## Mục tiêu học tập

- Mô tả gốc, chiều trục và đơn vị của một không gian dùng trong nguyên mẫu game.
- Phân biệt vị trí, độ dời và hướng khi áp dụng tịnh tiến, quay và co giãn.
- Tính đường đi từ tọa độ cục bộ qua thế giới, camera và vùng hiển thị.
- Đổi một vị trí con trỏ về đúng không gian kiểm tra tương tác, kể cả khi có zoom, co giãn và dải trống.
- Kiểm chứng phép đổi bằng điểm mốc, phép khứ hồi và các trường hợp không thể nghịch đảo.

## 1. Một tọa độ luôn đi cùng một hợp đồng

Giả sử một nhân vật có vị trí `(3, 2)`. Chỉ từ hai số này, chưa thể biết nhân vật cách đâu bao xa: đó có thể là ô thứ ba của bản đồ, ba mét từ gốc thế giới, ba đơn vị tính từ cha hoặc ba pixel từ mép ảnh. Để mọi hệ thống diễn giải giống nhau, cần chốt tối thiểu:

| Thành phần | Câu hỏi phải trả lời | Ví dụ của bài |
| :--- | :--- | :--- |
| Không gian | Các số được biểu diễn so với cái gì? | Thế giới của màn chơi |
| Gốc | Điểm `(0, 0)` nằm ở đâu? | Một mốc thiết kế cố định trong màn |
| Trục | Tăng từng thành phần là đi hướng nào? | X sang phải, Y lên trên |
| Đơn vị | Độ dài `1` nghĩa là gì? | Một đơn vị thế giới, quy ước bằng một mét |
| Đại lượng | Đây là điểm, độ dời hay hướng? | Vị trí tâm nhân vật là một điểm |
| Phạm vi | Khoảng giá trị và độ chính xác cần dùng? | Màn nhỏ, số hữu hạn, không cần tọa độ hành tinh |

Quy ước một đơn vị bằng một mét là **quyết định của nguyên mẫu**, không phải tính chất tự nhiên của mọi engine. Trước khi dùng vật lý, nhập tài nguyên hoặc trao đổi dữ liệu, phải đối chiếu quy ước của công cụ và dự án. Mô hình dài `100` trong tệp nghệ thuật chưa chắc dài `100` mét trong game.

Một cách đặt tên giúp ngăn lỗi sớm:

```text
playerPositionWorld    : điểm trong thế giới, đơn vị thế giới
socketPositionLocal    : điểm so với đối tượng chủ
moveDeltaWorld         : độ dời trong thế giới, đơn vị thế giới
speedWorldPerSecond    : tốc độ, đơn vị thế giới / giây
pointerClientCss       : điểm trong viewport trình duyệt, CSS pixel
pointerCanvasBitmap    : điểm trên bitmap của canvas
```

Hậu tố không thay thế hệ kiểu hoặc phép kiểm tra, nhưng tốt hơn biến chung chung `position`, `mouse` hoặc `offset` được dùng qua nhiều ranh giới.

### Đổi đơn vị khác với đổi hệ tọa độ

Nếu ảnh rộng 64 pixel biểu diễn vật rộng 2 mét, tỷ lệ tài nguyên là 32 pixel/mét. Đây không phải tỷ lệ hiển thị bất biến: camera có thể phóng to vật đó trên màn hình. Tách ít nhất ba việc:

1. **Nhập tài nguyên:** từ pixel của ảnh hoặc đơn vị tệp nguồn sang kích thước thiết kế.
2. **Mô phỏng:** vị trí, vận tốc, khoảng cách theo đơn vị thế giới đã thống nhất.
3. **Hiển thị:** từ thế giới sang kích thước vùng nhìn, rồi sang pixel đầu ra.

Với `v = 3 m/s`, `dt = 0,2 s`, độ dời là `0,6 m`. Nếu một ô rộng `0,5 m`, độ dời đó bằng `1,2 ô`. Không được cộng trực tiếp `3` vào tọa độ mỗi khung hình, hoặc nhân tốc độ thế giới với tỷ lệ ảnh rồi đưa lại vào luật va chạm. Hãy kiểm tra đơn vị hai vế trước khi kiểm tra mã.

Góc và thời gian cũng có đơn vị. Trong mã JavaScript của bài, hàm lượng giác nhận radian: `radian = độ × π / 180`, nên `90° = π/2 radian`. Nếu timestamp tính bằng millisecond nhưng tốc độ theo giây, đổi `dtSeconds = dtMilliseconds / 1000` tại một ranh giới rõ ràng. Đổi đơn vị góc không tự sửa được việc hai không gian dùng chiều trục khác nhau.

## 2. Những không gian thường gặp trên đường đi của một điểm

Trong một game đơn giản, cùng một vị trí có nhiều biểu diễn hợp lệ:

| Không gian | Dùng để làm gì? | Điều không nên suy ra |
| :--- | :--- | :--- |
| Cục bộ của tài nguyên/đối tượng | Đặt điểm neo, góc hình, điểm tương tác | Không mặc định là tọa độ thế giới |
| Cục bộ của cha | Đặt con trong một nhóm chuyển động | Không bỏ qua transform của cha và tổ tiên |
| Thế giới | So sánh các vật thể trong cùng màn mô phỏng | Không mặc định trùng hệ của giao diện |
| Camera/view | Mô tả thế giới so với camera | Không phải vị trí đặt camera trong thế giới |
| Vùng nhìn logic | Thiết kế bố cục theo một độ phân giải hoặc kích thước nhìn | Không nhất thiết bằng bitmap hay cửa sổ |
| Bitmap/framebuffer | Địa chỉ mẫu ảnh đầu ra cho thao tác vẽ | Không nhất thiết một-một với CSS pixel |
| Giao diện/cửa sổ | Nhận con trỏ, đặt HUD và bảng điều khiển | Không được đưa thẳng vào luật thế giới |

Tên gọi và các lớp trung gian phụ thuộc engine. Chẳng hạn Godot phân biệt tọa độ item, cha, canvas, viewport và nơi nhúng cửa sổ; vì vậy phải đọc hợp đồng API thay vì dựa riêng vào từ “global” hay “screen”. [Godot: 2D coordinate systems and 2D transforms](https://docs.godotengine.org/en/stable/engine_details/architecture/2d_coordinate_systems.html).

```mermaid
flowchart LR
    L["Điểm cục bộ của đối tượng"] -->|"Transform đối tượng và tổ tiên"| W["Điểm thế giới"]
    W -->|"Nghịch đảo pose camera"| C["Điểm theo camera"]
    C -->|"Ánh xạ vùng nhìn"| V["Điểm vùng nhìn logic"]
    V -->|"Fit và bù dải trống"| B["Điểm bitmap"]
    B -->|"Tỷ lệ kích thước hiển thị"| D["Điểm CSS trong canvas"]
    D -->|"Cộng vị trí phần tử"| P["Điểm client của trình duyệt"]
    P -->|"Đi ngược chuỗi và kiểm tra biên"| H["Kiểm tra tương tác trong local"]
```

Sơ đồ này là đường đi của nguyên mẫu 2D trong bài, không phải sơ đồ đầy đủ cho mọi bộ dựng hình. Một HUD cố định có thể đi theo nhánh giao diện riêng, không chịu transform camera thế giới. Một minimap có thể có camera và viewport khác. Đổi một điểm sang viewport chính rồi đem dùng trong minimap vẫn sai, dù cả hai đều dùng đơn vị pixel.

### Chiều trục và quy ước 2D/3D

Bài dùng thế giới X phải, Y lên và góc dương quay ngược chiều kim đồng hồ. Vùng hiển thị logic và bitmap lại có Y xuống. Sự đổi dấu Y được thực hiện **một lần tại ranh giới hiển thị**.

Đó không phải quy ước duy nhất. Godot 2D sử dụng Y xuống; cùng công thức quay quen thuộc có thể được nhìn thành chiều quay khác trên màn hình. Không sao chép dấu góc từ một hệ Y lên sang hệ Y xuống mà không kiểm tra. [Godot: Matrices and transforms](https://docs.godotengine.org/en/stable/tutorials/math/matrices_and_transforms.html).

Trong 3D còn phải ghi trục nào là “lên”, hướng “trước”, chiều dương của phép quay và quy ước tay trái/tay phải. Không chỉ đổi dấu Z của vị trí rồi coi như đã chuyển xong toàn bộ tài nguyên: hướng, thứ tự đỉnh, mặt trước và dữ liệu liên quan cũng phải được đối chiếu. Tại một ranh giới nhập dữ liệu, hãy dùng vài mốc có tên như `origin`, `right`, `up`, `forward` để xác nhận thay vì đoán từ hình preview.

## 3. Phép đổi phải biết mình đang đổi đại lượng nào

### Điểm và độ dời không nhận cùng một phép tịnh tiến

Một **điểm** có vị trí so với gốc. Một **độ dời** mô tả chênh lệch giữa hai điểm cùng không gian.

- Điểm thế giới `(10, 4)` đi qua camera đặt ở `(8, 6)` trở thành điểm camera `(2, -2)` nếu hai bộ trục cùng hướng.
- Độ dời `(2, -2)` không bị trừ thêm vị trí camera. Camera chuyển chỗ không tự làm thay đổi độ dời giữa hai vật thể.
- Hiệu hai điểm có thể tạo độ dời; cộng một độ dời vào một điểm tạo điểm mới. Cộng hai vị trí rồi gọi kết quả là một hướng thường không có nghĩa thiết kế rõ ràng.

Với transform affine 2D được viết theo quy ước vector cột:

```text
| a c e |   | x |   | a*x + c*y + e |
| b d f | * | y | = | b*x + d*y + f |
| 0 0 1 |   | 1 |   |       1       |
```

Đối với độ dời, thành phần cuối bằng `0`, nên phần tịnh tiến `(e, f)` không tham gia. Ví dụ object quay và co giãn có thể đổi hướng hoặc độ dài của độ dời, nhưng vị trí đặt object không kéo dài một vector vận tốc.

**Một hướng đơn vị không phải một khoảng cách.** Sau co giãn không đều, vector biến đổi có thể không còn dài 1; nếu chỉ cần hướng, phải chuẩn hóa sau khi xác nhận nó không bằng không. Nếu cần vận tốc có ý nghĩa vật lý, còn phải quyết định có muốn scale của cha làm đổi độ lớn hay chỉ đổi phương. Không dùng chung một hàm chuyển điểm cho mọi trường hợp.

Pháp tuyến bề mặt là một trường hợp riêng: khi có co giãn không đều, biến đổi nó như vector thường có thể làm mất tính vuông góc với mặt. Bài này không triển khai ánh sáng hay pháp tuyến; điều cần nhớ là tên kiểu `Vector3` chưa cho biết ý nghĩa của dữ liệu.

### Thứ tự phép đổi là một phần của hợp đồng

Với quy ước trên:

```text
worldFromLocal = Translation * Rotation * Scale
pointWorld = worldFromLocal * pointLocal
```

Điểm nhận scale trước, quay sau, cuối cùng mới tịnh tiến. Dùng một điểm local `(1, 1)`:

1. Scale `(2, 1)` tạo `(2, 1)`.
2. Quay `90°` tạo `(-1, 2)` trong hệ Y lên.
3. Tịnh tiến `(10, 4)` tạo điểm world `(9, 6)`.

Nếu tịnh tiến trước rồi scale, phần dịch chuyển cũng có thể bị nhân lên. Hai chuỗi không tương đương. Thứ tự lưu hệ số của một thư viện và việc nhân vector ở bên trái/bên phải cần được đọc riêng; không nhìn mảng 16 số rồi đoán phép nào chạy trước.

Một chuỗi cha–con được viết thành:

```text
worldFromChild = worldFromParent * parentFromChild
```

Mỗi transform phải kết thúc ở đúng không gian mà transform tiếp theo nhận vào. Cách đặt tên `AFromB` nghĩa là “nhận tọa độ B, trả tọa độ A” giúp nhìn được chỗ ghép sai.

### Đường về dùng nghịch đảo, không dùng mẹo đảo dấu

Nếu `M` đưa local sang world và khả nghịch, `inverse(M)` đưa world về local. Với chuỗi `A * B`, nghịch đảo là `inverse(B) * inverse(A)`, không giữ nguyên thứ tự.

Chỉ trừ vị trí object là đủ khi phép đổi chỉ có tịnh tiến. Khi có quay, scale, skew hoặc nhiều cấp cha, phải nghịch đảo đúng phép đổi tổng hợp. Scale bằng 0 làm ít nhất một chiều bị ép mất, nên không còn nghiệm ngược duy nhất. Scale rất nhỏ hoặc các trục gần phụ thuộc nhau cũng có thể khuếch đại sai số; chương trình nên từ chối tương tác theo một chính sách rõ ràng, không tạo ra tọa độ vô hạn.

Trong mã game thực tế, ưu tiên hàm đổi không gian của engine đúng loại dữ liệu. Thư viện affine nhỏ ở phần sau chỉ nhằm làm lộ phép toán và các ranh giới, không phải khuyến nghị tự thay toàn bộ hệ transform của engine.

## 4. Từ vị trí camera tới vùng hiển thị và thao tác con trỏ

### Pose camera và view transform đi hai chiều ngược nhau

`worldFromCamera` diễn tả camera ở đâu và quay thế nào trong world. Muốn mô tả vật thể theo camera, dùng:

```text
cameraFromWorld = inverse(worldFromCamera)
```

Với camera không quay tại `(8, 6)`, điểm world `(9, 6)` là `(1, 0)` theo camera. Nếu camera quay, không chỉ trừ vị trí: phải đổi cả bộ trục. Nếu engine đã cung cấp view matrix, không nghịch đảo nó thêm lần nữa chỉ vì biến có tên “camera”.

Bài chọn vùng nhìn world rộng 8 và cao 6, ánh xạ vào vùng nhìn logic `800 × 600`. Mỗi đơn vị world tương ứng 100 đơn vị logic trong cấu hình này:

```text
logicalX = 400 + 100 * cameraX
logicalY = 300 - 100 * cameraY
```

Điểm có tọa độ camera `(0, 0)` nằm giữa vùng nhìn logic. Dấu trừ của Y chuyển thế giới Y lên sang hiển thị Y xuống. Nếu zoom tăng gấp đôi, tỷ lệ hiển thị thành 200; tốc độ, bán kính tương tác và kích thước collider trong world không tự tăng theo.

### Fit, dải trống và pixel không cùng loại

Giữ nguyên tỷ lệ `800:600` khi đưa vào bitmap `1600 × 1000`:

```text
fit = min(1600 / 800, 1000 / 600) = 5/3
activeWidth = 800 * fit = 1333,333...
activeHeight = 600 * fit = 1000
offsetX = (1600 - activeWidth) / 2 = 133,333...
offsetY = 0
```

Hai dải trống nằm bên trái và phải. Con trỏ trong dải trống không phải vị trí âm của thế giới để nhân vật đi tới; đó là thao tác ngoài vùng nội dung, cần được phân loại trước khi giải nghĩa thành lệnh game.

Bitmap canvas có thể lớn hơn kích thước CSS để tăng độ sắc nét. `devicePixelRatio` cho biết quan hệ độ phân giải pixel vật lý/CSS, nhưng không đảm bảo bitmap hiện tại được cấp phát đúng theo tỷ lệ đó; ứng dụng có thể đã giới hạn độ phân giải. Vì vậy việc đổi pointer cần dùng **kích thước bitmap thực và kích thước hiển thị thực**. [MDN: devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio).

`clientX/clientY` cùng mốc viewport với `getBoundingClientRect()`. Trong trường hợp canvas không có border, padding hoặc CSS transform, có thể tính:

```text
bitmapX = (clientX - rect.left) * canvas.width / rect.width
bitmapY = (clientY - rect.top) * canvas.height / rect.height
```

`getBoundingClientRect()` bao gồm border và padding. Nếu có chúng, phải xác định content box tương ứng hoặc bố trí trang để không có chúng. Nếu phần tử bị CSS xoay, lật hoặc skew, hình chữ nhật bao ngoài không đủ mô tả phép đổi; công thức tỷ lệ đơn giản này không còn đúng. [MDN: getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect).

Dùng các số đo của cùng lần layout, đọc lại sau resize hoặc thay đổi kích thước hiển thị. Không trộn `pageX` với `rect.left` của viewport; không nhân DPR thêm lần nữa sau khi đã dùng tỷ lệ bitmap/CSS.

## 5. Ví dụ hoàn chỉnh: chọn bảng tương tác trên một trạm xoay

### 5.1. Đầu vào và điều kiện đạt

Đây là nguyên mẫu toán học chạy bằng Node.js, không có renderer hoặc kết nối mạng. Mục tiêu là kiểm chứng chuỗi đổi tọa độ và kết quả hit-test, không mô phỏng vật lý hoặc nghiệm thu cảm giác điều khiển.

- Bảng tương tác có miền local nửa mở `0 ≤ x < 2`, `0 ≤ y < 2`.
- Model của bảng: scale `(2, 1)`, quay `90°`, tịnh tiến `(10, 4)`.
- Camera nằm tại world `(8, 6)`, không quay; vùng nhìn `8 × 6`.
- Vùng nhìn logic `800 × 600`, bitmap `1600 × 1000`, giữ tỷ lệ và căn giữa.
- Canvas hiển thị trong content box CSS rộng 960, cao 600; góc trên trái của box ở client `(100, 50)`.
- Các số đo CSS bên trên giả lập kết quả layout. Canvas không có border/padding hoặc CSS transform.
- Click hợp lệ được đổi về local rồi kiểm tra miền bảng. Vùng dải trống và ngoài canvas có mã kết quả riêng.

Điểm local `(1, 1)` phải đi qua các mốc:

| Mốc | Kết quả |
| :--- | :--- |
| World | `(9, 6)` |
| Theo camera | `(1, 0)` |
| Logic | `(500, 300)` |
| Bitmap | `(966,666..., 500)` |
| Client CSS | `(680, 350)` |
| Đổi ngược khi click client `(680, 350)` | Local `(1, 1)`, trúng bảng |

### 5.2. Mã tự chứa

Lưu toàn bộ khối sau thành `coordinate-pick.cjs`, chạy `node coordinate-pick.cjs`. Các assertion là kiểm tra nội bộ của nguyên mẫu. Chỉ dùng mô-đun `node:assert/strict` đi kèm Node.js.

```javascript
'use strict';
const assert = require('node:assert/strict');

const finite = Number.isFinite;
function point(x, y) {
  if (!finite(x) || !finite(y)) throw new TypeError('Non-finite point');
  return { x, y };
}
function matrix(a, b, c, d, e, f) {
  const m = [a, b, c, d, e, f];
  if (!m.every(finite)) throw new TypeError('Non-finite matrix');
  return m;
}
const identity = () => matrix(1, 0, 0, 1, 0, 0);
const translate = (x, y) => matrix(1, 0, 0, 1, x, y);
const scale = (x, y) => matrix(x, 0, 0, y, 0, 0);
function rotate(radians) {
  if (!finite(radians)) throw new TypeError('Non-finite angle');
  const c = Math.cos(radians), s = Math.sin(radians);
  return matrix(c, s, -s, c, 0, 0);
}
function multiply(A, B) {
  // A * B: apply B first, then A, using column vectors.
  const [a, b, c, d, e, f] = A;
  const [g, h, i, j, k, l] = B;
  return matrix(a*g + c*h, b*g + d*h,
    a*i + c*j, b*i + d*j, a*k + c*l + e, b*k + d*l + f);
}
function transformPoint(M, p) {
  point(p.x, p.y);
  const [a, b, c, d, e, f] = M;
  return point(a*p.x + c*p.y + e, b*p.x + d*p.y + f);
}
function transformDelta(M, v) {
  point(v.x, v.y);
  const [a, b, c, d] = M;
  return point(a*v.x + c*v.y, b*v.x + d*v.y);
}
function inverse(M) {
  const [a, b, c, d, e, f] = M;
  const det = a*d - b*c;
  const n = Math.max(Math.abs(a), Math.abs(b), Math.abs(c), Math.abs(d));
  // Policy for this small demo: reject singular or poorly conditioned bases.
  if (!finite(det) || n === 0 || Math.abs(det)/(n*n) < 1e-12) {
    throw new RangeError('Cannot invert this transform reliably');
  }
  return matrix(d/det, -b/det, -c/det, a/det,
    (c*f - d*e)/det, (b*e - a*f)/det);
}
function contains(p, r) {
  return p.x >= r.x && p.y >= r.y &&
    p.x < r.x + r.width && p.y < r.y + r.height;
}
function positive(x) {
  if (!finite(x) || x <= 0) throw new RangeError('Expected positive size');
  return x;
}
function makePipeline({ model, cameraPose, bitmapWidth, bitmapHeight, rect }) {
  positive(bitmapWidth); positive(bitmapHeight);
  positive(rect.width); positive(rect.height);
  point(rect.left, rect.top);
  // Copy current measurements: callers must rebuild after layout changes.
  const box = { left: rect.left, top: rect.top,
    width: rect.width, height: rect.height };
  const W = 800, H = 600;
  const fit = Math.min(bitmapWidth/W, bitmapHeight/H);
  const active = { x: (bitmapWidth - W*fit)/2,
    y: (bitmapHeight - H*fit)/2, width: W*fit, height: H*fit };
  const cameraFromWorld = inverse(cameraPose);
  const logicalFromWorld = multiply(
    multiply(translate(W/2, H/2), scale(100, -100)), cameraFromWorld);
  const bitmapFromLogical = multiply(translate(active.x, active.y), scale(fit, fit));
  const bitmapFromLocal = multiply(bitmapFromLogical,
    multiply(logicalFromWorld, model));
  const localFromBitmap = inverse(bitmapFromLocal);
  const worldFromLogical = inverse(logicalFromWorld);
  const logicalFromBitmap = inverse(bitmapFromLogical);

  function clientFromLocal(p) {
    const b = transformPoint(bitmapFromLocal, p);
    return point(box.left + b.x*box.width/bitmapWidth,
      box.top + b.y*box.height/bitmapHeight);
  }
  function pick(client) {
    point(client.x, client.y);
    const b = point((client.x - box.left)*bitmapWidth/box.width,
      (client.y - box.top)*bitmapHeight/box.height);
    if (!contains(b, { x: 0, y: 0, width: bitmapWidth, height: bitmapHeight })) {
      return { kind: 'outside-canvas' };
    }
    if (!contains(b, active)) return { kind: 'letterbox' };
    const logical = transformPoint(logicalFromBitmap, b);
    const world = transformPoint(worldFromLogical, logical);
    const local = transformPoint(localFromBitmap, b);
    const hit = contains(local, { x: 0, y: 0, width: 2, height: 2 });
    return { kind: hit ? 'hit' : 'miss', bitmap: b, logical, world, local };
  }
  return { clientFromLocal, pick, active };
}

const model = multiply(translate(10, 4), multiply(rotate(Math.PI/2), scale(2, 1)));
const cameraPose = multiply(translate(8, 6), rotate(0));
const config = { model, cameraPose, bitmapWidth: 1600, bitmapHeight: 1000,
  rect: { left: 100, top: 50, width: 960, height: 600 } };
const app = makePipeline(config);
let checks = 0;
function near(actual, expected, tolerance = 1e-8) {
  assert.ok(Math.abs(actual - expected) <= tolerance,
    `${actual} differs from ${expected}`);
  checks++;
}
function samePoint(actual, expected) {
  near(actual.x, expected.x); near(actual.y, expected.y);
}
function equal(actual, expected) { assert.deepEqual(actual, expected); checks++; }
function throws(fn) { assert.throws(fn); checks++; }

const local = point(1, 1);
samePoint(transformPoint(model, local), point(9, 6));
samePoint(transformDelta(model, point(1, 0)), point(0, 2));
samePoint(transformPoint(model, point(0, 0)), point(10, 4));
samePoint(app.clientFromLocal(local), point(680, 350));
const result = app.pick(point(680, 350));
equal(result.kind, 'hit');
samePoint(result.local, local);
samePoint(result.world, point(9, 6));
samePoint(result.logical, point(500, 300));
samePoint(result.bitmap, point(2900/3, 500));
equal(app.pick(point(110, 350)).kind, 'letterbox');
equal(app.pick(point(1060, 350)).kind, 'outside-canvas');
equal(app.pick(point(680, 650)).kind, 'outside-canvas');
equal(app.pick(app.clientFromLocal(point(-0.1, 1))).kind, 'miss');
equal(contains(point(0, 0), { x: 0, y: 0, width: 2, height: 2 }), true);
equal(contains(point(2, 1), { x: 0, y: 0, width: 2, height: 2 }), false);
throws(() => inverse(scale(0, 1)));
throws(() => inverse(matrix(1, 0, 1, 1e-14, 0, 0)));
throws(() => app.pick(point(NaN, 0)));
throws(() => makePipeline({ ...config, rect: { ...config.rect, width: 0 } }));

// Composition and round-trip tests, including reflection and different rotations.
for (const sx of [-2, 0.5, 3]) {
  for (const sy of [0.75, 2]) {
    for (const angle of [-1.2, 0, 0.7]) {
      const parent = multiply(translate(7, -3), rotate(angle));
      const child = multiply(translate(2, 1), scale(sx, sy));
      const combined = multiply(parent, child);
      for (const p of [point(0, 0), point(1, -2), point(-0.25, 3.5)]) {
        samePoint(transformPoint(combined, p),
          transformPoint(parent, transformPoint(child, p)));
        samePoint(transformPoint(inverse(combined), transformPoint(combined, p)), p);
      }
    }
  }
}
// Same logical choice under a different bitmap allocation and different layout.
const resized = makePipeline({ ...config, bitmapWidth: 800, bitmapHeight: 600,
  rect: { left: 20, top: 30, width: 400, height: 300 } });
samePoint(resized.clientFromLocal(local), point(270, 180));
samePoint(resized.pick(point(270, 180)).local, local);
equal(resized.pick(point(270, 180)).kind, 'hit');
// Inverse camera pose must also handle rotation, not just translation.
const turned = makePipeline({ ...config,
  cameraPose: multiply(translate(9, 6), rotate(Math.PI/3)) });
samePoint(turned.pick(turned.clientFromLocal(local)).local, local);
equal(turned.pick(turned.clientFromLocal(local)).kind, 'hit');
equal(transformPoint(identity(), point(2, 3)), point(2, 3));

console.log({ world: result.world, logical: result.logical,
  bitmap: result.bitmap, local: result.local, hit: result.kind });
console.log(`PASS ${checks} checks`);
```

Chương trình in vị trí world gần `(9, 6)`, logical gần `(500, 300)`, bitmap gần `(966,6667, 500)`, local gần `(1, 1)` và kết quả `hit`. Phép quay `90°` dùng lượng giác dấu phẩy động nên có thể xuất hiện số như `0,9999999999999998`; không coi đó là một mét khác với `1`.

### 5.3. Những lựa chọn thiết kế quan trọng

**Một nguồn cấu hình cho đường đi xuôi và ngược.** Hit-test dùng nghịch đảo của chính chuỗi đã tạo vị trí hiển thị. Nếu viết hai tập công thức rời, sửa zoom ở đường vẽ mà quên sửa đường nhận input sẽ tạo lỗi “hình ở đây, bấm ở chỗ khác”.

**Giữ luật trong local hoặc world đã chốt, không trong pixel ngẫu nhiên.** Miền bảng ở local không đổi khi DPI hay kích thước CSS đổi. Với nhiều đối tượng chồng lên nhau, ứng dụng còn phải có chính sách chọn đối tượng theo lớp, thứ tự hoặc hệ va chạm; nguyên mẫu chỉ có một bảng nên chưa giải quyết việc đó.

**Loại vùng không tương tác trước.** Dải trống và ngoài canvas có kết quả khác `miss`. Một miss là điểm trong vùng game nhưng ngoài bảng; cách phản hồi có thể khác việc bấm vào dải trống. Không clamp mọi điểm ngoài vào mép game vì việc đó có thể kích hoạt bảng nằm sát mép.

**Sao chép số đo và dựng lại pipeline khi cần.** Nếu canvas đã resize mà `rect` cũ vẫn được giữ, phép đổi vẫn cho ra số hữu hạn nhưng sai. Việc lưu một snapshot số đo không tự theo dõi layout; tích hợp thực phải dựng lại sau thay đổi kích thước hoặc trước lúc nhận input theo chính sách đã chọn.

**Từ chối cấu hình mất thông tin.** Scale bằng 0 và nền biến đổi gần suy biến gây lỗi có tên trước khi nhận tương tác. Ngưỡng `1e-12` của phép nghịch đảo là chính sách số học của ví dụ nhỏ, không phải epsilon dùng chung cho mọi game và mọi đơn vị. Kiểm thử khứ hồi cần dữ liệu nằm trong miền dự án thực.

Miền nửa mở của hit-test cũng là một lựa chọn. Hai ô kề nhau dùng `[min, max)` tránh cùng nhận chính một điểm biên theo số học lý tưởng. Với tọa độ đã qua nhiều phép quay, điểm đúng trên biên có thể bị làm tròn sang bên; nếu biên đó có ý nghĩa luật chơi, hãy định nghĩa dung sai/hit slop hoặc quy tắc ưu tiên ở đúng không gian. Không rắc một epsilon khác nhau vào từng nơi để che mâu thuẫn.

## 6. Khi mở rộng sang game 3D, điều gì giữ nguyên và điều gì đổi?

Ý tưởng “ghi rõ nguồn–đích rồi ghép transform” vẫn giữ nguyên. Với vector cột trong một pipeline 3D thông dụng:

```text
pointClip = projection * view * model * pointLocalHomogeneous
```

Sau đó có clipping, phép chia cho `w`, ánh xạ normalized device coordinates vào viewport và rasterization. Clip space không đồng nhất với pixel màn hình, và miền độ sâu NDC không phải quy ước giống nhau ở mọi API. [MDN: WebGL model view projection](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_model_view_projection).

Ba điều dễ áp dụng sai khi chỉ quen nguyên mẫu 2D:

1. **Một pixel không xác định duy nhất một điểm world 3D.** Nó có thể tương ứng nhiều điểm theo một tia nhìn; muốn chọn mặt đất cần thêm mặt phẳng, độ sâu hoặc phép giao với cảnh.
2. **Camera pose vẫn không phải view matrix.** Hãy xác định API trả chiều nào, không suy theo tên biến do dự án tự đặt.
3. **Phối cảnh không bảo toàn khoảng cách thế giới trên màn hình.** Vật xa trông nhỏ không có nghĩa collider hoặc tốc độ world của nó đã co lại.

Vì vậy không lấy công thức `worldX = cameraX + pixelX / zoom` của camera 2D rồi mở rộng bằng cách thêm `worldZ = 0` cho mọi đối tượng. Đó chỉ là một lựa chọn mặt phẳng với những điều kiện cụ thể, không phải phép đảo tổng quát của ảnh 3D.

Ở màn rất lớn còn có giới hạn độ chính xác số học. Nếu dự án thay gốc để giữ tọa độ gần khu vực đang chơi, phải đổi nhất quán dữ liệu cần thiết; không chỉ di chuyển hình ảnh mà để logic truy tìm, vật lý hoặc dữ liệu đồng bộ giữ nguyên gốc cũ. Nguyên mẫu của bài không triển khai cơ chế này.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Đưa `clientX/clientY` thẳng vào vị trí world | Cửa sổ dời đi hoặc cuộn trang thì điểm chọn lệch | Trừ vị trí content box trong cùng hệ client, đổi sang bitmap rồi đi ngược chuỗi camera |
| Dùng phép chuyển điểm cho vận tốc | Camera hoặc object dịch chuyển làm vận tốc nhận thêm offset | Dùng phần tuyến tính cho độ dời; ghi riêng chính sách scale và chuẩn hóa hướng |
| Đảo dấu vị trí camera mà bỏ qua góc quay | Chọn đúng khi camera thẳng nhưng lệch khi quay | Nghịch đảo pose camera đầy đủ hoặc dùng API view đúng chiều |
| Nhân DPR sau khi đã dùng `canvas.width/rect.width` | Pointer thường lệch theo hệ số 2 hoặc một tỷ lệ màn hình | Chọn một đường đổi theo kích thước thực; không bù cùng tỷ lệ hai lần |
| Chuyển world sang screen hai lần | Vị trí dịch theo camera hoặc zoom một lần thừa | Dùng tên biến có không gian và kiểm tra đầu vào của hàm vẽ |
| Dùng tâm ảnh làm pivot nhưng collider dùng góc ảnh | Hình quay quanh một điểm, vùng tương tác quay quanh điểm khác | Chốt pivot local và kiểm tra vài điểm mốc chung cho render/collider |
| Lấy khoảng cách pixel để trừ tài nguyên thế giới | Zoom làm nhân vật tốn nhiều năng lượng hơn | Tính khoảng cách bằng world và đơn vị đã công bố; camera chỉ trình bày |
| Cố nghịch đảo scale 0 rồi thay `Infinity` thành 0 | Click có thể rơi vào gốc và chọn nhầm | Từ chối cấu hình không khả nghịch, giữ nguyên trạng thái game và báo lỗi cấu hình |

Khi debug, nên in cả đường đi chứ không chỉ số cuối: `client → bitmap → logical → world → local`. Nếu mốc đầu đúng và mốc sau lệch, có thể khoanh đúng ranh giới. Vẽ ba dấu thập cho gốc, trục X và trục Y thường hữu ích hơn chỉnh một offset cho riêng một ảnh.

## Bài thực hành

### Bài 1. Một điểm đi qua hai transform

Dùng quy ước vector cột, X phải/Y lên. Cha có `worldFromParent = T(4, 3) * R(90°)`. Con có `parentFromChild = T(2, 0) * S(1, 2)`. Điểm trong local con là `(1, 1)`.

Tính lần lượt điểm trong parent và world. Sau đó giải thích vì sao tịnh tiến world bằng `(4, 3)` không được cộng vào độ dời local `(1, 0)`.

### Bài 2. Chọn điểm sau đổi kích thước

Dùng model/camera và vùng nhìn logic của nguyên mẫu. Bitmap mới là `1200 × 1200`, content box CSS mới có góc client `(20, 40)`, rộng 600, cao 600. Giữ tỷ lệ `800:600` và căn giữa.

Tính dải trống, bitmap và client của điểm local `(1, 1)`. Phân loại click client `(320, 60)` thành trúng bảng, trượt bảng, dải trống hay ngoài canvas. Nêu phần dữ liệu thế giới nào cần thay đổi chỉ vì canvas đổi kích thước.

### Bài 3. Kiểm tra đơn vị và một cấu hình không nghịch đảo được

Một ô game rộng `0,5 m`. Nhân vật có tốc độ `2 m/s`, bước mô phỏng `0,25 s`; camera đang hiển thị `80 pixel logic/m`. Một asset có chiều rộng local `4` và được scale `(0, 1)` trong model.

Tính độ dời sau một bước theo mét, số ô và pixel logic. Nếu camera zoom gấp đôi, ba đại lượng ấy thay đổi thế nào? Có thể đổi ngược điểm world về local của asset để hit-test duy nhất hay không? Hãy nêu chính sách xử lý mà không bịa tọa độ local.

### Bài 4. Tách input của minimap khỏi camera chính

Một minimap có nhánh hiển thị độc lập. Quy ước world của nó là X phải/Y lên, một đơn vị bằng một mét. Minimap dùng vùng nhìn logic `200 × 100`, bitmap `800 × 400`, không có dải trống, border, padding hay CSS transform. Ánh xạ từ world sang logic là `logicalX = 20 × worldX`, `logicalY = 100 − 20 × worldY`. Content box ban đầu ở client `(900, 20)`, rộng `400`, cao `200` CSS pixel.

Một biển tương tác có miền local nửa mở `[0, 1) × [0, 1)` và model theo vector cột `T(4, 2) × R(90°) × S(2, 1)`. Camera chính của game có thể di chuyển, nhưng không tham gia nhánh minimap.

1. Với click A `(1040, 100)` và B `(1100, 120)`, lập bảng tọa độ bitmap, logic, world, local và kết luận trúng/trượt biển.
2. Phân loại click C `(1300, 220)` theo miền canvas nửa mở; có nên clamp nó vào mép để cố lấy tọa độ world không?
3. Sau thay đổi layout, giữ bitmap và phép ánh xạ minimap nhưng content box chuyển tới `(500, 300)`, rộng `300`, cao `150`. Tính client mới của cùng điểm local `(0,5; 0,5)`. Với một click **mới nhận sau layout mới** tại vị trí A cũ, hệ thống nên làm gì?
4. Nêu thứ tự lấy số đo, chọn nhánh input và hit-test để camera chính hoặc một bản `rect` cũ không làm chọn nhầm. Không thay vị trí world của biển để bù layout.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Local `(1, 1)` qua scale thành `(1, 2)`, rồi qua tịnh tiến của con thành parent `(3, 2)`. Qua quay cha `90°` thành `(-2, 3)`, cộng vị trí cha tạo world `(2, 6)`. Độ dời local `(1, 0)` qua scale con vẫn `(1, 0)` và qua quay cha thành world `(0, 1)`; không cộng hai tịnh tiến vì độ dời không mang một gốc vị trí. Có thể kiểm lại bằng cách đổi hai điểm local `(0, 0)` và `(1, 0)` sang world rồi lấy hiệu.

**Bài 2.** Fit là `min(1200/800, 1200/600) = 1,5`. Vùng hoạt động `1200 × 900`, offset `(0, 150)`: dải trống trên và dưới đều cao 150 bitmap pixel, tức 75 CSS pixel. Điểm local `(1, 1)` vẫn là world `(9, 6)`, logic `(500, 300)`. Bitmap bằng `(750, 600)`, client bằng `(20 + 750/2, 40 + 600/2) = (395, 340)`. Click `(320, 60)` thành bitmap `(600, 40)`, nằm trong dải trên nên là `letterbox`. Không cần đổi vị trí thế giới, vận tốc hay kích thước bảng chỉ vì resize; cần đổi số đo/layout pipeline hiển thị và input.

**Bài 3.** Độ dời là `2 × 0,25 = 0,5 m = 1 ô`, được trình bày thành `40 pixel logic`. Sau zoom gấp đôi, độ dời luật vẫn `0,5 m`, vẫn `1 ô`, chỉ độ dời trên vùng nhìn logic thành `80 pixel`. Scale X bằng 0 ép mọi điểm có cùng Y nhưng X khác nhau vào cùng một vị trí theo chiều đã biến đổi; không có một nghiệm local duy nhất. Nguyên mẫu từ chối dựng pipeline tương tác bằng lỗi cấu hình, không tự dùng local `(0, 0)` hoặc xóa một thành phần. Nếu thiết kế muốn hit-test một hình đã bị ép thành đoạn, phải viết hợp đồng riêng cho hình suy biến đó, không giả vờ có nghịch đảo.

**Bài 4.** Tỷ lệ bitmap/CSS ban đầu là `2` trên cả hai trục. Bitmap/logic là `4`; việc biết DPR không cần thêm vào hai tỷ lệ thực này. Với model đã cho, một điểm local `(u, v)` thành world `(4 − v, 2 + 2u)`, nên chiều ngược là `u = (worldY − 2)/2`, `v = 4 − worldX`.

| Click | Bitmap | Logic | World | Local | Kết quả |
| :--- | :--- | :--- | :--- | :--- | :--- |
| A `(1040, 100)` | `(280, 160)` | `(70, 40)` | `(3,5; 3)` | `(0,5; 0,5)` | Trúng: cả hai thành phần local thuộc `[0, 1)` |
| B `(1100, 120)` | `(400, 200)` | `(100, 50)` | `(5; 2,5)` | `(0,25; −1)` | Trượt biển, nhưng click vẫn ở trong minimap |
| C `(1300, 220)` | `(800, 400)` | Không giải nghĩa tiếp | Không giải nghĩa tiếp | Không giải nghĩa tiếp | Ngoài minimap: chạm đúng biên phải và dưới bị loại |

Không clamp C, vì sẽ biến một thao tác ngoài vùng nội dung thành thao tác có thể kích hoạt đối tượng ở mép. Đây là từ chối input theo phạm vi, không phải lỗi phép nghịch đảo.

Điểm local `(0,5; 0,5)` vẫn ở world `(3,5; 3)`, logic `(70, 40)`, bitmap `(280, 160)`. Client mới là `(500 + 70/200 × 300; 300 + 40/100 × 150) = (605, 360)`. Click mới ở A cũ `(1040, 100)` nằm ngoài box hiện tại và bị loại; bản `rect` cũ có thể báo trúng giả dù minimap đã chuyển chỗ.

Một quy trình phù hợp là: chốt số đo layout hiện hành → xác định click thuộc vùng input nào → đổi client sang bitmap của **chính vùng đó** → kiểm tra miền → đổi logic/world → nghịch đảo model của biển → hit-test local. Nếu layout thay đổi giữa lúc đo và xử lý, lấy lại snapshot nhất quán hoặc hoãn thao tác theo chính sách đã công bố; không trộn hai snapshot. Camera chính không được nhân vào nhánh này, bởi minimap đã có phép ánh xạ world riêng. Dữ liệu luật và model biển giữ nguyên; chỉ phép trình bày và phép nhận input của minimap được dựng lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chỉ nhìn kiểu dữ liệu `{x, y}` chưa đủ để biết hai vị trí có thể đem trừ nhau không?
2. Một giao diện cố định ở góc cửa sổ có cần nhận cùng camera transform với nhân vật không? Vì sao?
3. Khi ảnh và collider lệch sau quay, tại sao đổi riêng một offset màn hình thường không phải cách sửa bền vững?
4. Phép khứ hồi `inverse(M) * (M * p)` gần bằng `p` đã đủ chứng minh code chọn đúng không gian thiết kế chưa?
5. Vì sao một pixel trong ảnh phối cảnh 3D chưa đủ để xác định duy nhất một điểm world?
6. Khi thay tỷ lệ nhập ảnh pixel/mét, tại sao không nên tự đổi tốc độ world để giữ số pixel di chuyển mỗi giây trên màn hình?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Cần biết nguồn gốc, bộ trục và đơn vị. Hai điểm ở world và local chưa thể trừ trực tiếp để lấy khoảng cách có nghĩa; cần chuyển về cùng không gian và thống nhất đơn vị trước.
2. Không nhất thiết. HUD cố định thường có nhánh giao diện riêng; áp camera thế giới sẽ làm HUD trôi hoặc zoom theo màn. Vẫn cần xử lý layout và tỷ lệ hiển thị của nhánh UI.
3. Offset màn hình chỉ khớp một cấu hình và có thể hỏng khi góc/scale đổi. Cần đối chiếu pivot, model transform, không gian đầu vào và quy tắc dựng collider để cả hai sử dụng cùng hợp đồng.
4. Chưa. Hai hàm có thể nhất quán với nhau nhưng cùng sử dụng quy ước sai. Cần thêm các điểm mốc tính tay, kiểm tra đơn vị, trục, biên và thay đổi camera/layout độc lập với phép khứ hồi.
5. Phép chiếu đã bỏ thông tin về độ sâu: nhiều điểm dọc một tia nhìn có thể xuất hiện tại cùng pixel. Cần thêm độ sâu, mặt phẳng hoặc phép giao với cảnh và một quy tắc chọn kết quả; không tự gán mọi điểm vào `worldZ = 0`.
6. Tỷ lệ nhập ảnh quyết định kích thước tài nguyên trong thế giới, còn tốc độ world là luật và số pixel hiển thị còn phụ thuộc camera. Nếu muốn giữ hành vi chuyển động, giữ tốc độ và đơn vị luật; điều chỉnh nhập tài nguyên hoặc trình bày theo mục đích riêng. Đổi tốc độ để bù một ảnh có thể làm thời gian đi tới đích và va chạm thay đổi.

</details>

## Checklist nghiệm thu hệ tọa độ

- [ ] Mỗi dữ liệu vượt ranh giới có tên không gian, đơn vị và ý nghĩa điểm/độ dời/hướng rõ ràng.
- [ ] Gốc, chiều trục và đơn vị của world, local, camera và nhánh UI được ghi nhận; không dựa riêng vào tên kiểu vector.
- [ ] Có ít nhất một điểm mốc tính tay cho thứ tự scale–quay–tịnh tiến và một chuỗi cha–con.
- [ ] Camera pose được phân biệt với view transform; đường nhận input đảo đúng chuỗi dùng để hiển thị.
- [ ] Resize, đổi DPR hoặc zoom không tự thay đổi vị trí, tốc độ hay kích thước collider theo đơn vị luật.
- [ ] Pointer và số đo layout dùng cùng mốc client; mỗi viewport có snapshot kích thước bitmap/content box hiện hành.
- [ ] Công thức tỷ lệ đơn giản chỉ dùng trong miền hỗ trợ; border, padding và CSS transform được xử lý đúng hoặc bị từ chối rõ ràng.
- [ ] Ngoài canvas, dải trống và trượt đối tượng được phân loại riêng; quy tắc nửa mở hoặc ưu tiên điểm biên được kiểm chứng.
- [ ] Transform suy biến hoặc gần suy biến bị từ chối theo chính sách, không tạo tọa độ giả hay đổi trạng thái game.
- [ ] Phép khứ hồi được kiểm tra cùng mốc độc lập, camera quay, scale không đều và thay đổi layout, không dùng nó làm bằng chứng duy nhất.
- [ ] Nhánh HUD/minimap không nhận nhầm camera chính; việc chọn điểm 3D yêu cầu dữ kiện độ sâu hoặc phép giao bổ sung.

## Ghi nhớ

Ghi nhớ ba câu hỏi trước mọi phép đổi: **Dữ liệu đang ở đâu? Muốn đưa tới đâu? Phép đổi này có áp dụng đúng cho điểm/độ dời đang cầm không?** Giữ chúng rõ ràng giúp cùng một nguyên mẫu vẫn nhận tương tác đúng khi đổi camera, tỷ lệ hiển thị hoặc cấu trúc cha–con, mà không làm thay đổi ngầm luật chơi.

## Tài liệu tham khảo

- [Godot Engine — 2D coordinate systems and 2D transforms](https://docs.godotengine.org/en/stable/engine_details/architecture/2d_coordinate_systems.html): đối chiếu các không gian item, parent, canvas và viewport; không áp tên không gian của một engine như chuẩn chung cho mọi công cụ.
- [Godot Engine — Matrices and transforms](https://docs.godotengine.org/en/stable/tutorials/math/matrices_and_transforms.html): tra quan hệ giữa cơ sở, gốc, tịnh tiến, quay và scale; chú ý quy ước Y xuống của Godot 2D khi so với ví dụ Y lên trong bài.
- [MDN — Element.getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect): tra mốc viewport và border box của số đo DOM trước khi chuyển pointer sang content của canvas.
- [MDN — Window.devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio): phân biệt CSS pixel và độ phân giải hiển thị; không coi giá trị DPR là bằng chứng kích thước bitmap đã được cấp phát theo cùng tỷ lệ.
- [MDN — WebGL model view projection](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_model_view_projection): học tiếp chuỗi model/view/projection, clip space và phép chia `w` cho cảnh 3D; mã ví dụ của bài chỉ triển khai affine 2D.
