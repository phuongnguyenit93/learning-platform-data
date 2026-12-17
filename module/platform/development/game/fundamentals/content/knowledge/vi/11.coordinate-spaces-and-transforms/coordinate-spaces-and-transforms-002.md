# Hệ tọa độ thế giới, cục bộ, camera và màn hình

> **Trọng tâm bài học:** xác định hệ quy chiếu, đơn vị và snapshot của một điểm trên đường từ đối tượng tới ảnh rồi quay lại tương tác. **Nguyên tắc cốt lõi:** chiều vẽ và chiều nhận đầu vào phải dùng cùng chuỗi biến đổi có tên miền rõ; tọa độ tính ra được chưa đủ để chứng minh đó là điểm người chơi đã nhìn thấy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Gắn một vị trí với không gian, gốc, chiều trục và đơn vị thay vì truyền một cặp số không có nghĩa.
- Mô tả đường đi của một điểm từ đối tượng qua thế giới, camera tới vùng hiển thị.
- Phân biệt phép đặt camera trong thế giới với phép nhìn dùng để biểu diễn thế giới tương đối với camera.
- Chuyển một vị trí con trỏ trở lại tọa độ cục bộ để kiểm tra tương tác trong nguyên mẫu 2D.
- Tách độ phân giải thiết kế, kích thước CSS và bộ đệm ảnh, đồng thời nêu giới hạn của việc chuyển ngược trong 3D.

## 1. Một vị trí phải trả lời “so với đâu?”

Giả sử một bảng chỉ dẫn có điểm gắn nhãn tại `(0, 1)`. Nếu đây là tọa độ cục bộ của bảng, điểm ấy thường đi theo bảng khi bảng được di chuyển hoặc quay. Nếu là tọa độ thế giới, nó chỉ một nơi của màn chơi. Nếu là tọa độ màn hình, nó có thể là một vị trí gần góc cửa sổ. Ba phát biểu dùng cùng hai con số nhưng không mô tả cùng một điểm.

Trong game, lỗi không gian thường không làm chương trình dừng. Một phép trừ vẫn cho ra số hữu hạn; nhãn vẫn xuất hiện; nhân vật vẫn di chuyển. Điều sai nằm ở ý nghĩa: mũi tên trỏ lệch khi camera quay, chuột chọn nhầm vật sau khi thay kích thước cửa sổ, hoặc giao diện bị kéo theo camera. Vì vậy, kiểm tra kiểu số chưa đủ. Cần kiểm tra cả hợp đồng của đại lượng.

Một mô tả ngắn nhưng hữu ích gồm:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ trong bài |
| --- | --- | --- |
| Không gian | Dữ kiện đang thuộc hệ quy chiếu nào? | `localPanel`, `world`, `camera`, `logicalScreen`, `client` |
| Gốc | `(0, 0)` được đặt ở đâu? | Gốc bảng, gốc màn chơi, vị trí camera hoặc góc vùng vẽ |
| Chiều trục | X/Y dương hướng nào? | World X sang phải, Y lên; màn hình Y xuống |
| Đơn vị | Một đơn vị đo cái gì? | Đơn vị thế giới, pixel logic hoặc CSS pixel |
| Thời điểm | Transform nào được dùng? | Snapshot camera và bố cục của khung hình đã chọn |
| Vai trò | Đây là điểm, độ dời hay hướng? | Điểm cần tịnh tiến; hướng không có vị trí gốc |

Tên `mousePosition` không trả lời được các câu hỏi trên. `pointerClientCss`, `pointWorld` hoặc `panelFromWorld` dài hơn một chút nhưng giảm nguy cơ dùng sai. Trong dự án có hệ kiểu mạnh, có thể dùng kiểu riêng; trong nguyên mẫu JavaScript, quy ước tên và API chuyển đổi hẹp đã tạo khác biệt đáng kể.

Không cần lưu mọi không gian vào trạng thái luật. Nhân vật có thể giữ vị trí world, vật trang trí giữ vị trí local, còn tọa độ màn hình được tính khi dựng hình. Việc thêm dữ liệu dẫn xuất chỉ để tránh một phép nhân ma trận có thể tạo ra hai nguồn sự thật không đồng bộ.

## 2. Bốn không gian chính và những không gian trung gian

### 2.1. Cục bộ: mô tả một phần trong hệ của chủ thể

Không gian cục bộ gắn với một đối tượng hoặc một nút trong cây phân cấp. Hình chữ nhật của bảng có thể được định nghĩa từ `(-1, -0.5)` tới `(1, 0.5)` quanh pivot. Bảng đặt ở đâu trong màn chơi không làm thay đổi định nghĩa hình học ấy.

Trong cây cha–con, transform lưu trên con thường chuyển từ hệ của con sang hệ của cha, không nhất thiết sang thẳng world. Tên `position` trong một engine thường phải được đọc trong ngữ cảnh đó. Một số đối tượng không có cha biến đổi, một số dùng cơ chế đặc biệt không kế thừa đầy đủ. Không suy phạm vi chỉ từ một tên thuộc tính.

Dùng local thuận tiện khi:

- Gắn nhãn, đèn hoặc điểm phát hiệu ứng lên một vật.
- Xây một mẫu dùng lại ở nhiều vị trí.
- Kiểm tra điểm nằm trong hình học gốc của đối tượng.
- Thay đổi toàn bộ cụm bằng một transform cha.

### 2.2. Thế giới: nơi các đối tượng cùng so sánh vị trí

World là một hệ quy chiếu được dự án chọn cho một thế giới hoặc một scene mô phỏng. Nó không có nghĩa là “tuyệt đối trong mọi nơi của ứng dụng”. Hai scene độc lập, hai world vật lý hoặc hai viewport có thể có quy ước và gốc khác nhau.

Nếu hai vị trí đã cùng world và cùng đơn vị, hiệu của chúng có thể dùng làm độ dời giữa hai đối tượng. Không trừ trực tiếp `localPosition` của nhân vật A với `localPosition` của bảng B khi mỗi bên có một cha khác nhau.

Camera di chuyển không nên tự sửa vị trí world của các vật chỉ để làm chúng có vẻ chuyển động trên màn hình. Đó là trách nhiệm của đường biểu diễn. Ngoại lệ như đổi gốc thế giới để kiểm soát độ chính xác cần một hợp đồng riêng, không phải thao tác kéo camera thông thường.

### 2.3. Camera: biểu diễn thế giới từ góc quan sát

Camera có thể được đặt trong world bằng một transform. Khi biểu diễn một điểm world trong hệ camera, ta dùng phép đổi ngược của transform đặt camera đó. Với camera chỉ tịnh tiến, phép đổi đơn giản là trừ vị trí camera. Khi camera quay, phải đổi cả hướng trục; phép trừ không còn đủ.

Trong bài, camera 2D có X sang phải và Y lên trong hệ riêng; zoom được giữ riêng dưới dạng số pixel logic trên mỗi đơn vị camera. Đây là quy ước của phòng thử, không phải API camera phổ quát của mọi engine.

Một vật ở phía phải camera theo world chưa chắc nằm bên phải ảnh khi camera đã quay. Câu “bên phải” phải nói rõ bên phải theo trục nào.

### 2.4. Màn hình: không nên dùng như một tên cho mọi pixel

Đường xuất ảnh có thể đi qua nhiều lớp:

1. **Vùng hiển thị logic:** kích thước mà thiết kế giao diện hoặc renderer của nguyên mẫu dùng, chẳng hạn `800 × 450`.
2. **Vùng nội dung trong phần tử:** phần ảnh game sau khi căn tỷ lệ; có thể không phủ hết cửa sổ.
3. **Tọa độ client của trình duyệt:** vị trí CSS pixel tương đối với viewport trình duyệt, phù hợp với `event.clientX/Y`.
4. **Pixel của bộ đệm ảnh:** chỉ số/độ dài theo kích thước thực tế của canvas hoặc render target.
5. **Tọa độ desktop/màn hình hệ điều hành:** một miền khác; không lấy `screenX/Y` thay cho `clientX/Y` trong phép tính với DOM.

Không phải game nào cũng dùng cả năm lớp, nhưng không được trộn chúng khi có mặt. Hướng dẫn CSSOM của MDN phân biệt các gốc client/page/screen. `getBoundingClientRect()` cung cấp hình chữ nhật theo viewport; vì thế nó cùng miền tham chiếu với client coordinates, không phải với tọa độ trang chưa trừ cuộn.

## 3. Đọc chuỗi biến đổi theo đầu vào và đầu ra

Đặt tên `BFromA` cho phép đổi tọa độ **từ A sang B**. Với vector cột, phép bên phải tác dụng trước:

```text
pointWorld = worldFromLocal × pointLocal
pointCamera = cameraFromWorld × pointWorld
pointLogical = logicalFromCamera × pointCamera
pointClient = clientFromLogical × pointLogical
```

Nếu bảng có cha:

```text
worldFromLocal = worldFromParent × parentFromLocal
```

Với camera:

```text
cameraFromWorld = inverse(worldFromCamera)
```

Đọc tên liền nhau cũng giúp phát hiện sai thứ tự: `worldFromParent × parentFromLocal` nối được tại miền `Parent`. `parentFromLocal × worldFromParent` không còn mô tả đường từ Local tới World theo quy ước này.

```mermaid
flowchart LR
    L["Điểm trong local của bảng"] --> P["Transform con sang cha"]
    P --> W["Điểm trong world"]
    W --> C["Nghịch đảo pose camera"]
    C --> V["Điểm camera và tỷ lệ vẽ"]
    V --> S["Pixel logic trong viewport"]
    S --> B["Căn tỷ lệ và dải trống"]
    B --> U["Client CSS của cửa sổ"]
    U --> R["Đổi ngược để chọn bảng"]
    R --> L
```

Sơ đồ có hai chiều sử dụng cùng hợp đồng: chiều thuận phục vụ vị trí hiển thị, chiều ngược phục vụ lựa chọn. Nó không có nghĩa renderer và xử lý input phải cùng sửa trạng thái. Phép đổi chỉ trả dữ kiện; luật quyết định một lần chọn có được phép gây tác động hay không.

### 3.1. Điểm và hướng không đi qua cùng phép tịnh tiến

Với affine 2D:

```text
x' = a*x + c*y + tx
y' = b*x + d*y + ty
```

Một **điểm** dùng cả sáu hệ số. Một **độ dời** dùng phần tuyến tính `a, b, c, d` nhưng không cộng `tx, ty`.

Ví dụ cha tịnh tiến thêm 100 đơn vị: điểm gắn trên bảng chuyển đi 100 đơn vị, nhưng vector hướng sang phải của bảng không vì thế trở nên dài 100 đơn vị hơn. Nếu muốn lấy hướng đơn vị sau một transform có scale, có thể cần chuẩn hóa lại. Pháp tuyến dưới scale không đều lại là một vấn đề khác; không áp dụng máy móc công thức của điểm hoặc vector vận tốc cho pháp tuyến.

### 3.2. Nghịch đảo chỉ tồn tại khi không gian chưa bị làm mất chiều

Đối tượng có scale X bằng 0 làm nhiều điểm local trùng vào một đường. Không có một đáp án local duy nhất cho mọi điểm world. Mã tương tác phải trả lỗi/không chọn được, không thay inverse bằng ma trận đơn vị rồi tiếp tục.

Với ma trận gần suy biến, phép đổi ngược có thể khuếch đại sai số. Ngưỡng từ chối phải gắn với miền dữ liệu và độ chính xác của dự án. Mẫu dùng ngưỡng tương đối cho phần tuyến tính và trả trạng thái rõ; đó không phải chứng minh mọi ma trận được chấp nhận đều đủ chính xác cho mọi khoảng cách game.

## 4. Từ camera tới vùng ảnh và ngược lại

### 4.1. Một phép chiếu 2D có hợp đồng đơn giản

Phòng thử chọn:

- World và camera Y hướng lên.
- Màn hình logic có gốc ở góc trên trái, Y hướng xuống.
- Camera đặt điểm gốc của mình vào giữa viewport.
- `pixelsPerUnit` dương, gộp mật độ thiết kế với zoom.

Với điểm camera `(cx, cy)`:

```text
sx = logicalWidth / 2 + pixelsPerUnit * cx
sy = logicalHeight / 2 - pixelsPerUnit * cy
```

Dấu trừ ở công thức Y là chỗ đổi quy ước trục, không phải một mẹo chữa lỗi tại đầu vào. Chiều ngược phải hoàn tác đúng dấu đó:

```text
cx = (sx - logicalWidth / 2) / pixelsPerUnit
cy = (logicalHeight / 2 - sy) / pixelsPerUnit
```

Khi zoom tăng, cùng một độ dời world chiếm nhiều pixel logic hơn. Vị trí world của đối tượng không cần thay đổi. Trong engine, zoom, size hoặc field of view có thể dùng định nghĩa khác; đối chiếu API trước khi suy ra chiều tăng/giảm.

### 4.2. Dải trống không phải một phần của thế giới

Giả sử ảnh thiết kế `800 × 450` được đặt theo kiểu **contain**, giữ tỷ lệ và căn giữa vào vùng CSS `1000 × 700`:

```text
scale = min(1000/800, 700/450) = 1.25
contentWidth = 800 * 1.25 = 1000
contentHeight = 450 * 1.25 = 562.5
barX = (1000 - 1000) / 2 = 0
barY = (700 - 562.5) / 2 = 68.75
```

Vị trí con trỏ trong dải trống trên hoặc dưới phải bị loại trước khi đổi ngược vào world. Nếu chỉ chia toàn bộ chiều cao 700 theo chiều cao logic 450, hình vẫn có thể trông đúng nhưng hit-test bị kéo dãn theo Y.

Chính sách `cover`, kéo giãn không đều hoặc một viewport con cần công thức khác. Không dùng công thức contain cho mọi thiết lập stretch.

### 4.3. CSS pixel và bộ đệm ảnh có công việc khác nhau

Nếu phần tử CSS rộng 1000 và bộ đệm canvas rộng 2000, tỷ lệ X thực tế từ CSS sang bộ đệm là `2000/1000 = 2`. Nên dùng tỷ lệ của hai kích thước thực tế khi thực hiện phép đổi. `devicePixelRatio` thường giúp chọn kích thước bộ đệm sắc nét, nhưng renderer có thể chủ động giới hạn độ phân giải hoặc làm tròn kích thước.

Một điểm tương đối với phần tử `(600, 475)` CSS sẽ tương ứng `(1200, 950)` trong bộ đệm `2000 × 1400`. Đây vẫn chưa phải tọa độ local của bảng trong world. Nó chỉ là một nhánh khác của đường xuất ảnh.

Với input, mẫu đi từ client CSS về pixel logic rồi về world; không nhân DPR trước rồi lại dùng một phép đổi đã tính theo CSS. Với renderer, nếu vẽ vào bộ đệm thì dùng biến đổi tương ứng của bộ đệm. Hai nhánh phải hội tụ về cùng hợp đồng logic.

### 4.4. Cùng thời điểm cũng quan trọng như cùng không gian

Một điểm đo bằng layout cũ nhưng đổi ngược bằng layout mới sau resize có thể sai dù công thức đúng. Tương tự, dùng camera mô phỏng hiện tại để chọn một vật đang được vẽ bằng camera nội suy trước đó tạo độ lệch khó thấy.

Cần chọn và ghi rõ chính sách:

- **Tương tác theo ảnh đang thấy:** giữ snapshot camera/layout của lần vẽ phù hợp rồi đổi ngược bằng snapshot ấy.
- **Tương tác theo trạng thái hiện tại:** lấy transform mới, chấp nhận rằng hình có thể chưa phản ánh ngay vị trí ấy.
- **Lệnh xếp hàng:** thường đổi con trỏ sang một dữ kiện có nghĩa tại lúc nhận, kèm world/viewport/session hoặc revision cần thiết; lúc thực thi luật vẫn xác minh mục tiêu.

Không có một chính sách phù hợp mọi game. Điều không nên làm là vô tình trộn nửa đầu của snapshot này với nửa sau của snapshot khác.

## 5. Ví dụ hoàn chỉnh: chọn bảng trên xe thư bằng chuỗi không gian

### 5.1. Đầu vào và phạm vi

Ta xây một phòng thử dòng lệnh, không cần engine hoặc thư viện ngoài. Nó không dựng hình thật, nhưng thực hiện đủ đường tọa độ mà một renderer và hit-test 2D cần thống nhất.

Dữ kiện giả định của bài:

| Thành phần | Giá trị |
| --- | --- |
| Pose cha “xe” trong world | Tịnh tiến `(4, 2)`, quay `90°`, scale `(1, 1)` |
| Pose bảng trong hệ cha | Tịnh tiến `(2, -1)`, quay `0°`, scale `(2, 1)` |
| Hình bảng trong local | Hình chữ nhật `[-1, 1) × [-1, 1)` |
| Điểm mẫu trên bảng | `(0.5, 0.5)` local |
| Pose camera trong world | Tịnh tiến `(2, 3)`, quay `90°` |
| Viewport logic | `800 × 450`, 40 pixel logic/đơn vị camera |
| Vùng phần tử client CSS | Trái 120, trên 80, rộng 1000, cao 700 |
| Bộ đệm ảnh | `2000 × 1400` |

Mẫu chỉ hỗ trợ hình chữ nhật CSS thẳng trục, không border, không padding và không CSS transform xoay/nghiêng trên phần tử chứa. Các con số layout được truyền như dữ liệu. Trong trình duyệt thật, chúng phải được lấy từ phần tử nội dung phù hợp và cập nhật khi bố cục đổi.

Quy tắc tương tác: điểm nằm trong vùng nội dung thì đổi về local bảng; nếu nằm trong hình chữ nhật local, kết quả là `PANEL_HIT`. Ngoài nội dung trả `OUTSIDE_CONTENT`; ngoài hình bảng trả `PANEL_MISS`; không đổi ngược được trả `UNPICKABLE_TRANSFORM`. Không cập nhật điểm hay trạng thái ván trong bộ đổi tọa độ.

### 5.2. Tính tay một điểm trước khi đọc mã

Với điểm `(0.5, 0.5)`:

1. Scale của bảng cho `(1, 0.5)`, rồi tịnh tiến trong hệ cha được `(3, -0.5)`.
2. Quay 90° quanh gốc cha cho `(0.5, 3)`, cộng vị trí cha được **`(4.5, 5)` world**.
3. Trừ vị trí camera được `(2.5, 2)`; quay ngược 90° được **`(2, -2.5)` camera**.
4. Đổi trục Y và nhân 40: **`(480, 325)` logic**.
5. Căn ảnh vào CSS: **`(720, 555)` client CSS**.
6. Tương đối với phần tử là `(600, 475)` CSS; trong bộ đệm là **`(1200, 950)`**.

Các kết quả không nên bị gom thành “tọa độ màn hình = 720,555” rồi bỏ mất gốc và đơn vị. Chúng là những tọa độ khác nhau của cùng một điểm hình học ở cùng snapshot.

### 5.3. Chương trình Node tự chứa

Lưu đoạn mã thành `coordinate-lab.mjs`, chạy `node coordinate-lab.mjs`. Mã chỉ dùng module chuẩn `node:assert/strict`, không tải tài nguyên, không truy cập dự án và không ghi tệp. Các assertion dùng dung sai khi đối chiếu kết quả hình học; ranh giới hình chữ nhật vẫn tuân theo quy tắc nửa mở đã công bố.

```javascript
import assert from 'node:assert/strict';

const TAU = Math.PI * 2;
function finite(value, label) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new TypeError(`${label} must be finite`);
  }
  return value;
}
function positive(value, label) {
  finite(value, label);
  if (value <= 0) throw new RangeError(`${label} must be positive`);
  return value;
}
function vec(x, y) {
  return Object.freeze({ x: finite(x, 'x'), y: finite(y, 'y') });
}
function matrix(a, b, c, d, tx, ty) {
  const m = [a, b, c, d, tx, ty];
  m.forEach((n, i) => finite(n, `matrix[${i}]`));
  return Object.freeze(m);
}
function trs(x, y, angle, sx = 1, sy = 1) {
  [x, y, angle, sx, sy].forEach((n, i) => finite(n, `trs[${i}]`));
  const co = Math.cos(angle), si = Math.sin(angle);
  return matrix(co * sx, si * sx, -si * sy, co * sy, x, y);
}
// compose(AFromB, BFromC) returns AFromC.
function compose(a, b) {
  return matrix(
    a[0] * b[0] + a[2] * b[1],
    a[1] * b[0] + a[3] * b[1],
    a[0] * b[2] + a[2] * b[3],
    a[1] * b[2] + a[3] * b[3],
    a[0] * b[4] + a[2] * b[5] + a[4],
    a[1] * b[4] + a[3] * b[5] + a[5]
  );
}
function point(m, p) {
  return vec(m[0] * p.x + m[2] * p.y + m[4],
             m[1] * p.x + m[3] * p.y + m[5]);
}
function displacement(m, v) {
  return vec(m[0] * v.x + m[2] * v.y,
             m[1] * v.x + m[3] * v.y);
}
function inverse(m) {
  const scale = Math.max(...m.slice(0, 4).map(Math.abs));
  if (scale === 0) return null;
  const a = m[0] / scale, b = m[1] / scale;
  const c = m[2] / scale, d = m[3] / scale;
  const det = a * d - b * c;
  // Application policy: reject singular or poorly separated axes.
  if (Math.abs(det) <= 1e-12) return null;
  const q = (1 / scale) / det;
  const ia = d * q, ib = -b * q, ic = -c * q, id = a * q;
  const values = [ia, ib, ic, id,
    -(ia * m[4] + ic * m[5]), -(ib * m[4] + id * m[5])];
  if (!values.every(Number.isFinite)) return null;
  return matrix(...values);
}
function makeFrame({ worldFromPanel, cameraX, cameraY, cameraAngle,
                     logicalWidth, logicalHeight, pixelsPerUnit,
                     left, top, cssWidth, cssHeight,
                     bufferWidth, bufferHeight }) {
  [cameraX, cameraY, cameraAngle, left, top].forEach(
    (n, i) => finite(n, `frame[${i}]`));
  for (const [name, n] of Object.entries({ logicalWidth, logicalHeight,
    pixelsPerUnit, cssWidth, cssHeight, bufferWidth, bufferHeight })) {
    positive(n, name);
  }
  if (!Array.isArray(worldFromPanel) || worldFromPanel.length !== 6) {
    throw new TypeError('worldFromPanel must have six numbers');
  }
  const model = matrix(...worldFromPanel);
  const worldFromCamera = trs(cameraX, cameraY, cameraAngle);
  const cameraFromWorld = inverse(worldFromCamera);
  if (!cameraFromWorld) throw new RangeError('invalid camera');
  const panelFromWorld = inverse(model);
  const fit = Math.min(cssWidth / logicalWidth, cssHeight / logicalHeight);
  const contentWidth = logicalWidth * fit;
  const contentHeight = logicalHeight * fit;
  positive(fit, 'fit');
  positive(contentWidth, 'contentWidth');
  positive(contentHeight, 'contentHeight');
  const barX = (cssWidth - contentWidth) / 2;
  const barY = (cssHeight - contentHeight) / 2;
  function worldToLogical(p) {
    const c = point(cameraFromWorld, p);
    return vec(logicalWidth / 2 + pixelsPerUnit * c.x,
               logicalHeight / 2 - pixelsPerUnit * c.y);
  }
  function logicalToWorld(p) {
    const c = vec((p.x - logicalWidth / 2) / pixelsPerUnit,
                  (logicalHeight / 2 - p.y) / pixelsPerUnit);
    return point(worldFromCamera, c);
  }
  function logicalToClient(p) {
    return vec(left + barX + fit * p.x, top + barY + fit * p.y);
  }
  function clientToLogical(p) {
    const x = finite(p.x, 'client.x') - left - barX;
    const y = finite(p.y, 'client.y') - top - barY;
    if (x < 0 || y < 0 || x >= contentWidth || y >= contentHeight) {
      return null;
    }
    return vec(x / fit, y / fit);
  }
  function clientToBuffer(p) {
    return vec((p.x - left) * (bufferWidth / cssWidth),
               (p.y - top) * (bufferHeight / cssHeight));
  }
  function panelToClient(p) {
    return logicalToClient(worldToLogical(point(model, p)));
  }
  function pickPanel(p) {
    const logical = clientToLogical(p);
    if (!logical) return Object.freeze({ kind: 'OUTSIDE_CONTENT' });
    if (!panelFromWorld) {
      return Object.freeze({ kind: 'UNPICKABLE_TRANSFORM' });
    }
    const world = logicalToWorld(logical);
    const local = point(panelFromWorld, world);
    const hit = local.x >= -1 && local.x < 1 &&
                local.y >= -1 && local.y < 1;
    return Object.freeze({ kind: hit ? 'PANEL_HIT' : 'PANEL_MISS',
                           logical, world, local });
  }
  return Object.freeze({ worldToLogical, logicalToWorld, logicalToClient,
    clientToLogical, clientToBuffer, panelToClient, pickPanel,
    fit, barX, barY });
}
function closeNumber(a, b, epsilon = 1e-8) {
  assert.ok(Math.abs(a - b) <= epsilon, `${a} != ${b}`);
}
function closeVec(a, b) {
  closeNumber(a.x, b.x); closeNumber(a.y, b.y);
}
const worldFromParent = trs(4, 2, TAU / 4);
const parentFromPanel = trs(2, -1, 0, 2, 1);
const worldFromPanel = compose(worldFromParent, parentFromPanel);
const settings = {
  worldFromPanel, cameraX: 2, cameraY: 3, cameraAngle: TAU / 4,
  logicalWidth: 800, logicalHeight: 450, pixelsPerUnit: 40,
  left: 120, top: 80, cssWidth: 1000, cssHeight: 700,
  bufferWidth: 2000, bufferHeight: 1400
};
const frame = makeFrame(settings);
const local = vec(0.5, 0.5);
const world = point(worldFromPanel, local);
const logical = frame.worldToLogical(world);
const client = frame.panelToClient(local);
const buffer = frame.clientToBuffer(client);
closeVec(world, vec(4.5, 5));
closeVec(logical, vec(480, 325));
closeVec(client, vec(720, 555));
closeVec(buffer, vec(1200, 950));
closeVec(frame.logicalToWorld(logical), world);
assert.equal(frame.pickPanel(client).kind, 'PANEL_HIT');
closeVec(frame.pickPanel(client).local, local);
assert.equal(frame.pickPanel(vec(121, 81)).kind, 'OUTSIDE_CONTENT');
assert.equal(frame.pickPanel(frame.logicalToClient(vec(400, 225))).kind,
             'PANEL_MISS');

// Buffer density changes pixels, not which world point was clicked.
const dense = makeFrame({ ...settings, bufferWidth: 3000, bufferHeight: 2100 });
closeVec(dense.panelToClient(local), client);
closeVec(dense.clientToBuffer(client), vec(1800, 1425));
closeVec(dense.pickPanel(client).local, local);

// Same world state, different camera snapshot.
const moved = makeFrame({ ...settings, cameraX: 3 });
closeVec(moved.worldToLogical(world), vec(480, 285));
closeVec(point(worldFromPanel, local), world);
const zoomed = makeFrame({ ...settings, pixelsPerUnit: 80 });
closeVec(zoomed.worldToLogical(world), vec(560, 425));
closeVec(zoomed.pickPanel(zoomed.panelToClient(local)).local, local);

// Translation affects points, never displacement vectors.
closeVec(displacement(trs(100, 200, 0), vec(1, 0)), vec(1, 0));
closeVec(point(trs(100, 200, 0), vec(1, 0)), vec(101, 200));
const collapsed = makeFrame({ ...settings, worldFromPanel: trs(0, 0, 0, 0, 1) });
assert.equal(collapsed.pickPanel(frame.logicalToClient(vec(400, 225))).kind,
             'UNPICKABLE_TRANSFORM');
assert.throws(() => makeFrame({ ...settings, cssWidth: 0 }), RangeError);
assert.throws(() => makeFrame({ ...settings, pixelsPerUnit: -1 }), RangeError);
assert.throws(() => frame.pickPanel(vec(NaN, 0)), TypeError);

const round = p => [Number(p.x.toFixed(6)), Number(p.y.toFixed(6))];
console.log(JSON.stringify({ local: round(local), world: round(world),
  logical: round(logical), client: round(client), buffer: round(buffer),
  result: frame.pickPanel(client).kind }, null, 2));
console.log('PASS: coordinate pipeline and boundary checks');
```

Đầu ra chính phải có:

```json
{
  "local": [0.5, 0.5],
  "world": [4.5, 5],
  "logical": [480, 325],
  "client": [720, 555],
  "buffer": [1200, 950],
  "result": "PANEL_HIT"
}
```

Tiếp theo là dòng `PASS: coordinate pipeline and boundary checks`. Chương trình thành công chỉ xác nhận mô hình số học và các ca thử nhúng. Nó không xác nhận canvas của trình duyệt, DPI hệ điều hành hoặc hệ chọn vật của một engine đã được tích hợp đúng.

### 5.4. Vì sao chọn các ranh giới này?

**Tách pose camera khỏi tỷ lệ vẽ.** Camera cho biết gốc và trục quan sát trong world; `pixelsPerUnit` chuyển đơn vị camera thành pixel logic. Nhờ vậy tăng zoom không làm world hoặc local bị đổi dữ kiện. Mẫu không dùng scale âm của camera để lật ảnh; nếu thêm chức năng đó phải mở rộng hợp đồng.

**Kiểm tra hình học ở local.** Thay vì xây một hình chữ nhật world lớn bao quanh bảng đã quay rồi chọn nhầm góc trống, ta đổi điểm về hình chữ nhật gốc của bảng. Cách này cũng xử lý scale không đều hoặc phản chiếu nếu transform nghịch đảo được. Nó không thay cho việc kiểm tra pixel trong suốt, polygon hay collider riêng nếu luật yêu cầu những hình ấy.

**Giữ frame như một snapshot không đổi.** Hàm tạo frame sao chép ma trận đầu vào vào một mảng đóng băng và đóng gói các giá trị layout. Camera mới tạo frame mới. Một phép pick không tự đọc nửa chừng các biến có thể thay đổi do resize hoặc theo đuổi nhân vật.

**Loại dải trống trước.** Dải trống không có world point tương tác của viewport này. Nó có thể nhận một thao tác UI riêng, nhưng không được tự “rơi xuyên” vào gameplay chỉ vì phép affine vẫn tính được một con số ngoài ảnh.

**Báo rõ transform không chọn được.** Phân biệt `UNPICKABLE_TRANSFORM` với `PANEL_MISS` giúp gỡ lỗi scale bằng 0 hoặc dữ kiện suy biến. Ở bản phát hành, ứng dụng có thể ẩn tương tác tương ứng; trong công cụ phát triển nên ghi dấu vết đủ để sửa nguồn lỗi.

### 5.5. Các nhánh cần thử khi ghép renderer thật

| Thay đổi | Điều phải giữ | Điều có thể thay đổi |
| --- | --- | --- |
| Đổi DPR hoặc độ phân giải render target | Cùng điểm client vẫn đổi về cùng local nếu layout/pose không đổi | Số pixel bộ đệm của điểm |
| Camera đi hoặc quay | Local/world của bảng không đổi | Vị trí bảng trên ảnh |
| Zoom | Luật khoảng cách world không tự đổi | Độ lớn biểu kiến và phép đổi input |
| Resize vùng chứa | Điểm được vẽ và phép đổi input phải dùng cùng layout | Dải trống, tỷ lệ căn ảnh |
| Bảng đổi cha | Hình local giữ nguyên; chính sách giữ world hay giữ local phải được chọn | Transform local hoặc world theo chính sách |
| Scale bằng 0 | Không giả vờ có inverse | Khả năng chọn vật bị từ chối |

Mẫu dùng miền nửa mở cho bảng, nhưng số thực ở các biên sau một chuỗi quay có thể lệch rất nhỏ. Khi cần vùng chọn “dễ bấm” hơn, hãy thêm một biên tương tác có đơn vị rõ ở local hoặc màn hình theo mục tiêu thiết kế. Không rải các epsilon khác nhau vào mọi nhánh để che lỗi quy ước.

## 6. Mở rộng sang 3D và nhiều viewport mà không làm sai câu hỏi

### 6.1. Clip space không phải camera space

Một đường thường gặp trong 3D là:

```text
pointClip = projection × view × model × pointLocalHomogeneous
pointNdc = pointClip.xyz / pointClip.w
pointViewport = viewportMap(pointNdc)
```

`model` đặt vật vào world, `view` đổi world sang camera, `projection` tạo tọa độ clip. Phép chia theo W là một bước riêng của chiếu phối cảnh; không được bỏ qua rồi coi các thành phần clip là pixel. Hướng trục, miền độ sâu NDC, chiều sâu đảo ngược và điều kiện clipping phụ thuộc API/cấu hình. Đọc hợp đồng của renderer đang dùng thay vì chép một công thức Z từ nguồn khác.

MDN có hướng dẫn model–view–projection trong ngữ cảnh WebGL. Bài này chỉ dùng nó để chỉ ra tầng còn thiếu khi chuyển từ 2D affine sang 3D, không biến phép chiếu 2D của mẫu thành renderer phối cảnh.

### 6.2. Một pixel 3D không chỉ một world point duy nhất

Khi bỏ độ sâu, nhiều điểm dọc một tia nhìn có thể đi tới cùng một pixel. Để chọn một vật 3D cần thêm điều kiện, chẳng hạn:

- Tạo tia từ camera qua pixel rồi tìm giao với collider cho phép.
- Giao tia với một mặt phẳng thao tác đã chọn.
- Dùng độ sâu đã lấy từ một nguồn có hợp đồng rõ rồi unproject.

Ngay cả khi dựng được tia, vẫn phải xét near/far, layer, vật bị che và quyền tương tác. “Chiếu ngược pixel thành vector world” chưa trả lời được vật nào người chơi được phép chọn.

### 6.3. HUD và minimap không nhất thiết đi qua camera gameplay

Một HUD cố định có thể đi từ local UI sang viewport và client, bỏ qua camera của world. Một nhãn bám đầu nhân vật lại phải lấy điểm world rồi chiếu sang viewport UI, kể cả khi cuối cùng nó được vẽ trong một lớp HUD. Gắn toàn bộ HUD làm con của camera không tự giải quyết mọi vấn đề tỷ lệ, vùng an toàn hoặc nhiều người chơi.

Minimap thường có một camera và viewport khác. Với split-screen, trước tiên xác định vùng nhận input, sau đó mới dùng đúng camera và phép đổi của vùng ấy. Tọa độ `(100, 100)` trong viewport trái và phải không chỉ cùng một tia/world point.

Khi đặt một nhãn “trên đầu” nhân vật, hãy nói rõ “trên” là một độ dời world theo trục đứng, một độ dời local gắn theo nhân vật, hay một khoảng pixel UI. Ba thiết kế có hành vi khác nhau khi nhân vật quay, camera zoom hoặc độ phân giải thay đổi.

## Lỗi thường gặp và cách sửa

Đừng bắt đầu bằng cách đổi dấu X/Y ngẫu nhiên. Ghi một điểm kiểm chứng qua từng cổng, rồi so với tính tay:

```text
local -> parent -> world -> camera -> logical -> client
```

Nếu world đúng nhưng camera sai, chưa cần sửa viewport. Nếu client đúng trên ảnh nhưng pick sai sau resize, so layout/revision của hai chiều trước khi sửa luật chọn vật.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đặt nhãn theo local của con như thể đã là world | Bỏ transform cha; nhãn lệch khi cha quay, scale hoặc di chuyển | Đổi qua đủ chuỗi cha bằng phép có tên miền rõ; đối chiếu một điểm tính tay sau khi cha quay |
| Chỉ trừ vị trí camera cho mọi tư thế | Bỏ đổi hướng trục; camera quay làm vị trí và phép chọn xoay sai | Dùng nghịch đảo pose camera đầy đủ; thử một camera lệch gốc và quay 90° |
| Chia chiều cao toàn cửa sổ cho chiều cao logic | Dải trống bị tính như ảnh game; điểm chọn bị kéo dãn theo Y | Trừ gốc phần tử và dải trống, loại điểm ngoài nội dung rồi chia fit contain |
| Nhân DPR vào client rồi đưa vào hàm đổi theo CSS | Trộn hai nhánh đơn vị; chọn đúng ở mật độ 1 nhưng lệch khi đổi màn hình | Giữ input ở CSS tới khi đổi về logic; chỉ đổi sang buffer bằng tỷ lệ kích thước thật khi cần |
| Đưa HUD cố định qua camera của world | Camera làm HUD trôi hoặc zoom ngoài ý định, dù dữ liệu gameplay không đổi | Dùng pipeline UI riêng; với nhãn bám vật thì chiếu điểm world sang UI một cách có chủ đích |
| Dùng layout mới cho sự kiện thu ở frame cũ | Mỗi nửa chuỗi có thể đúng nhưng không mô tả cùng một ảnh; resize hoặc camera đuổi tạo sai mục tiêu | Gắn viewport/frame revision vào sự kiện và dùng snapshot phù hợp; nếu snapshot hết hạn thì hủy rõ ràng thay vì đổi bằng frame mới |
| Thay inverse lỗi bằng identity | Scale 0 hoặc transform suy biến bị che; một đường hoặc điểm bị coi như hình chọn bình thường | Trả trạng thái không chọn được, giữ phân biệt với miss và sửa transform nguồn |
| Chấp nhận bài test khứ hồi là bằng chứng duy nhất | Hai chiều cùng sai thứ tự vẫn có thể đảo lẫn nhau, che lỗi quy ước | Kết hợp khứ hồi với đáp án độc lập và trường hợp camera quay, viewport lệch gốc, fit khác 1 |

Một kiểm tra khứ hồi `inverse(M) × M × p ≈ p` hữu ích nhưng chưa đủ. Nếu cả chiều thuận và ngược cùng dùng một thứ tự sai, chúng vẫn có thể khứ hồi nhau. Phải thêm điểm có đáp án độc lập, như bảng tính tay `(0.5,0.5) → (720,555)` của mẫu.

Cũng không lấy việc “trông đúng khi camera ở gốc” làm bằng chứng. Camera gốc, góc 0 và zoom 1 làm nhiều phép biến đổi sai vô tình trở thành identity. Bộ thử nên có ít nhất một camera lệch gốc, có quay, có tỷ lệ khác 1 và vùng chứa lệch khỏi góc trang.

## Bài thực hành

Các bài độc lập; dữ kiện của bài này không cộng dồn sang bài khác.

### Bài 1. Điểm trên bảng qua một camera không quay

World và camera có Y lên; màn hình logic Y xuống. Cha được tịnh tiến `(10, 2)`, không quay hoặc scale. Bảng con ở `(1, 3)` trong hệ cha, không quay, scale `(2, 1)`. Điểm local của bảng là `(0.5, -0.5)`.

Camera ở `(8, 4)`, không quay; viewport logic `600 × 400`, 50 pixel/đơn vị. Ảnh logic được đặt contain vào phần tử client có trái 40, trên 100, kích thước CSS `900 × 600`; không có border/padding/CSS transform.

Tính điểm world, camera, logic và client. Nếu chỉ đổi bộ đệm từ `900 × 600` lên `1800 × 1200`, tọa độ client có đổi không và pixel bộ đệm của điểm mới là bao nhiêu?

### Bài 2. Cùng một điểm world, hai camera

Điểm world là `(5, 4)`, viewport logic `800 × 600`, mật độ 100 pixel/đơn vị. Camera A ở `(3, 2)`, không quay. Camera B cũng ở `(3, 2)` nhưng quay `90°` ngược chiều kim đồng hồ trong hệ Y lên.

Tính điểm logic dưới hai camera. Một lập trình viên chỉ lấy world trừ vị trí camera cho cả hai trường hợp: kết quả nào sai và vì sao? Nếu đổi mật độ của B lên 150, điểm logic mới có nằm trong viewport nửa mở `[0,800) × [0,600)` không?

### Bài 3. Vị trí click trong dải trống và đổi ngược

Ảnh logic `640 × 360` căn contain vào vùng CSS `800 × 600`, có gốc client `(100, 50)`. Camera không quay, vị trí world `(10, 20)`, mật độ 20 pixel logic/đơn vị. Một nút world không có cha/quay/scale, có gốc tại `(12, 19)` và hình local `[-1,1) × [-1,1)`.

Xử lý ba điểm client `(500, 70)`, `(550, 375)` và `(575, 375)`. Với từng điểm, nêu có nằm trong vùng nội dung không, điểm logic/world/local nếu có, và có chọn nút theo quy tắc nửa mở không. Không thêm epsilon vào đề.

### Bài 4. Hai viewport và sự kiện đến sau khi đổi camera

Đây là ca mới, không dùng số liệu của ba bài trước. World có Y lên. Một bảng không quay, không scale, đặt tại world `(4,2)`, có hình local `[-1,1) × [-1,1)`. Cả hai viewport cùng nhìn world ấy; mỗi viewport logic `400 × 300`, mật độ 50 pixel logic/đơn vị và căn contain vào hình chữ nhật CSS của chính nó. Các hình chữ nhật không có border, padding hoặc CSS transform.

| Snapshot | Hình chữ nhật client CSS (trái, trên, rộng, cao) | Camera world | Góc camera |
| --- | --- | --- | --- |
| L8 | `(20,30,400,400)` | `(2,2)` | 0° |
| R12 | `(440,30,600,300)` | `(6,2)` | 90° ngược chiều kim đồng hồ |
| L9 | Giữ nguyên hình chữ nhật của L8 | `(3,2)` | 0° |

Miền nội dung và miền hình chữ nhật viewport đều nửa mở. Chọn viewport từ hình chữ nhật client trước, rồi kiểm tra dải trống trong viewport đó. Không chuyển sự kiện ở dải trống sang viewport khác hoặc cho lọt xuống gameplay.

Chính sách bài: sự kiện được gắn mã snapshot đã vẽ khi nhận thao tác; được đổi bằng đúng snapshot đó dù camera hiện đã sang L9. Snapshot không còn được giữ thì trả `STALE_FRAME`, không dùng camera mới để đoán. Giữ được snapshot không thay thế việc xác minh lại session và mục tiêu khi thực thi luật. Xét các sự kiện độc lập:

| Mã | Client CSS | Snapshot khi nhận | Khi xử lý |
| --- | --- | --- | --- |
| E1 | `(345,230)` | L8 | L8 còn giữ |
| E2 | `(740,105)` | R12 | R12 còn giữ |
| E3 | `(470,105)` | R12 | R12 còn giữ |
| E4 | `(345,230)` | L8 | L9 đang hiển thị nhưng L8 còn giữ |
| E5 | `(345,230)` | L8 | L8 đã bị loại khỏi bộ nhớ snapshot |
| E6 | `(940,105)` | R12 | R12 còn giữ |
| E7 | `(420,230)` | Không có | Điểm không nằm trong viewport nào |

Tính hai vùng nội dung client. Với mỗi sự kiện, nêu viewport, logic/world/local nếu tính được và kết quả. Riêng E4, tính cả kết quả sai nếu dùng L9. Cuối cùng, viết trình tự xử lý ngắn có cổng snapshot/session; nêu vì sao tăng riêng kích thước buffer gấp đôi không đổi kết quả của E1–E2. Không thêm epsilon hay tự sửa các góc camera.

<details>
<summary>Đáp án gợi ý bài thực hành 1–4</summary>

**Bài 1.** Scale local cho `(1,-0.5)`, cộng vị trí bảng được `(2,2.5)` trong hệ cha; cộng vị trí cha được world `(12,4.5)`. Camera nhận `(4,0.5)`. Logic là `(300+4×50, 200-0.5×50) = (500,175)`. Fit bằng 1.5, không có dải trống; client là `(40+750,100+262.5) = (790,362.5)`. Đổi bộ đệm không đổi client; điểm tương đối phần tử là `(750,262.5)` CSS, bộ đệm mới là `(1500,525)`. Điểm đã ở gần mép phải nhưng vẫn trong vùng nội dung.

**Bài 2.** Độ dời từ camera tới điểm là `(2,2)`. A cho logic `(600,100)`. B phải quay độ dời ngược 90°, thành `(2,-2)` camera; logic là `(600,500)`. Chỉ trừ camera rồi coi đó là camera coordinates của B sẽ cho sai Y và không phản ánh trục camera. Mật độ 150 cho B là `(700,600)`; điểm nằm đúng biên dưới và bị loại bởi miền nửa mở. Tăng zoom không sửa vị trí world `(5,4)`.

**Bài 3.** Fit 1.25; ảnh nội dung cao 450 CSS, nên bar trên/dưới mỗi bên 75. Vùng nội dung client từ `(100,125)` tới trước `(900,575)`.

| Client | Nội dung | Logic | World | Local nút | Kết quả |
| --- | --- | --- | --- | --- | --- |
| `(500,70)` | Không, trong dải trống trên | Không tính | Không tính | Không tính | Không pick gameplay |
| `(550,375)` | Có | `(360,200)` | `(12,19)` | `(0,0)` | Chọn nút |
| `(575,375)` | Có | `(380,200)` | `(13,19)` | `(1,0)` | Không chọn: biên phải bị loại |

Hình nút rộng hai đơn vị world, nhưng ranh giới chọn vẫn cần chính sách rõ. Không thể dùng “gần như chạm” để đổi quy tắc chỉ cho một dòng của bảng; nếu thiết kế cần dung sai thì thêm vùng tương tác rộng hơn nhất quán và kiểm tra lại.

**Bài 4.** Cả hai fit bằng 1 nhưng dải trống khác hướng. L8/L9 có ảnh cao 300 trong vùng cao 400, nên barY = 50; nội dung client là `[20,420) × [80,380)`. R12 có ảnh rộng 400 trong vùng rộng 600, nên barX = 100; nội dung là `[540,940) × [30,330)`.

| Mã | Viewport và cổng | Logic | World | Local bảng | Kết quả theo chính sách |
| --- | --- | --- | --- | --- | --- |
| E1 | L, snapshot L8 | `(325,150)` | `(4.5,2)` | `(0.5,0)` | `PANEL_HIT` |
| E2 | R, snapshot R12 | `(200,75)` | `(4.5,2)` | `(0.5,0)` | `PANEL_HIT` |
| E3 | R, dải trống bên trái | Không tính | Không tính | Không tính | `OUTSIDE_CONTENT` |
| E4 | L, dùng snapshot L8 đã lưu | `(325,150)` | `(4.5,2)` | `(0.5,0)` | `PANEL_HIT` tại ảnh đã nhận thao tác |
| E5 | L, thiếu L8 | Không tính | Không tính | Không tính | `STALE_FRAME` |
| E6 | R, đúng biên phải nội dung | Không tính | Không tính | Không tính | `OUTSIDE_CONTENT` vì 940 bị loại |
| E7 | Ngoài cả hai hình chữ nhật viewport | Không tính | Không tính | Không tính | `NO_VIEWPORT` |

Ở E2, `(200,75)` cho điểm camera `(0,1.5)`; quay thuận 90° và cộng camera `(6,2)` được `(4.5,2)`. Chính việc camera nhìn từ hướng khác giúp cùng một điểm world có hai vị trí ảnh khác nhau.

Nếu E4 bị đổi bằng L9, logic vẫn `(325,150)` nhưng world thành `(5.5,2)`, local thành `(1.5,0)`, gây `PANEL_MISS` sai đối với ảnh L8. Đây là lỗi phiên bản dữ liệu, không phải sai công thức hay thiếu epsilon.

Một trình tự hợp lệ:

1. Lúc nhận, xác định viewport từ hình chữ nhật của ảnh đã vẽ, giữ `sessionId`, `viewportId`, `frameRevision` và client CSS. Điểm không thuộc viewport trả `NO_VIEWPORT`.
2. Khi đổi, yêu cầu đúng snapshot với cả ba mã đó. Không có thì trả `STALE_FRAME`; không thay bằng snapshot “gần nhất”.
3. Loại dải trống, rồi đổi client → logic → world → local bằng cùng snapshot.
4. Kết quả hình học không tự gây tác động. Lệnh gửi kèm định danh mục tiêu và dữ kiện cần thiết; khi áp dụng, luật xác nhận session/mục tiêu còn hợp lệ và quyền tương tác hiện tại. Một kết quả của session cũ phải bị hủy, kể cả tính toán hình học là hit.
5. Khi renderer thay camera/layout, công bố snapshot mới nguyên khối; giữ hoặc loại snapshot cũ theo chính sách tuổi/bộ nhớ có giới hạn.

Tăng riêng buffer không đổi hình chữ nhật CSS, phép contain hoặc camera, nên không đổi logic/world/local. Chỉ nhánh client → pixel buffer nhân thêm 2 so với tỷ lệ buffer trước. Không nhân gấp đôi tọa độ client để “bù DPI”.

Các ca hồi quy tối thiểu là E2 cho camera quay, E3/E6 cho dải trống/biên nửa mở, E4/E5 cho snapshot cũ và E7 cho khe giữa viewport. Thêm một sự kiện có mã session đã kết thúc để xác nhận nó không được gửi vào phiên mới.

</details>

## Câu hỏi tự kiểm tra

1. Hai đối tượng có cùng `localPosition = (1,0)` nhưng cha khác nhau: có thể trừ trực tiếp hai cặp số để tìm khoảng cách giữa chúng không? Vì sao?
2. Camera tịnh tiến và camera quay tác động khác nhau thế nào tới phép world → camera? Khi nào chỉ trừ vị trí là đủ?
3. Một phép đổi và nghịch đảo của nó đều cho khứ hồi đúng: vì sao vẫn cần điểm có đáp án tính tay độc lập?
4. Giữ layout CSS nhưng đổi độ phân giải buffer có làm thay đổi vị trí world của một click không? Đại lượng nào cần đổi?
5. Một điểm client đổi được thành tọa độ local trong dải trống: vì sao vẫn không nên coi là lựa chọn gameplay hợp lệ?
6. Vì sao chiếu ngược một pixel phối cảnh thường cần thêm độ sâu hoặc một phép giao, còn pipeline affine 2D của mẫu đã có thể xác định một world point?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Không, vì hai cặp số chưa ở cùng hệ quy chiếu. Phải đổi từng điểm qua đúng chuỗi cha về cùng world và đơn vị rồi mới lấy hiệu; cùng giá trị local có thể biểu diễn hai nơi rất xa nhau.
2. Chỉ tịnh tiến, cùng quy ước trục và không có biến đổi camera khác thì phép trừ cho độ dời trong hệ camera. Khi camera quay, độ dời ấy còn phải được biểu diễn theo các trục camera bằng quay ngược; dùng world axes sẽ tạo ảnh và hit-test sai.
3. Hai hàm có thể cùng dùng một thứ tự hoặc quy ước sai nhưng vẫn đảo được nhau. Điểm tính tay độc lập kiểm tra ý nghĩa của phép đổi, còn khứ hồi chủ yếu kiểm tra sự nhất quán của cặp hàm.
4. Không nếu layout, camera và transform của ảnh dùng cho thao tác không đổi. Tỷ lệ CSS → buffer thay đổi để renderer ghi đúng pixel; input vẫn đi CSS → logic → world, không tự cộng thêm DPR vào nhánh đó.
5. Công thức affine vẫn mở rộng ra ngoài miền ảnh, nhưng vùng ấy không đại diện cho world đang được viewport này trình bày theo chính sách bài. Phải xét miền nội dung trước; nó có thể thuộc một UI riêng, không tự trở thành click xuyên nền.
6. Chiếu phối cảnh làm mất thông tin độ sâu khi nhiều điểm trên một tia cùng chiếu vào một pixel. Cần chọn độ sâu, giao mặt phẳng hoặc collider để quyết định điểm. Mẫu 2D đã chốt một mặt phẳng affine và camera nghịch đảo được, nên hai tọa độ đủ sau khi xác định đúng viewport/snapshot.

</details>

## Checklist nghiệm thu hệ tọa độ

- [ ] Mỗi điểm hoặc độ dời đầu vào có tên không gian, gốc, chiều trục và đơn vị xác định.
- [ ] Đường local → parent → world dùng đúng thứ tự và có một điểm tính tay độc lập để đối chiếu.
- [ ] World → camera dùng nghịch đảo pose đầy đủ, đã thử camera có quay và lệch gốc.
- [ ] Chiều đổi Y giữa hệ camera và pixel logic được thực hiện một lần, có chiều ngược tương ứng.
- [ ] Viewport nhận thao tác được chọn trước camera; các hình chữ nhật dùng đúng chính sách biên.
- [ ] Client → logic loại dải trống và dùng kích thước vùng nội dung, không kéo dãn theo toàn cửa sổ.
- [ ] Đổi riêng mật độ buffer không đổi điểm world được chọn khi CSS/camera không đổi.
- [ ] Transform không nghịch đảo được trả trạng thái riêng, không âm thầm thay bằng identity.
- [ ] Renderer và input dùng cùng snapshot; frame đã hết hạn có cách từ chối rõ, không đoán bằng frame mới.
- [ ] Kiểm tra hình học không ghi trạng thái luật; session, định danh và quyền tương tác được xét lại khi áp dụng.
- [ ] Phần mở rộng 3D nêu thêm nguồn độ sâu/phép giao và giới hạn near/far, layer, che khuất cần kiểm chứng.

## Ghi nhớ khi nối các không gian vào nguyên mẫu

Một pipeline tọa độ đáng tin có hai đặc điểm. Thứ nhất, mỗi phép đổi nói rõ miền vào và miền ra; bạn có thể lần đường từ local tới ảnh mà không đoán. Thứ hai, renderer và input dùng cùng quy ước và snapshot, nhưng không giành quyền sửa trạng thái luật của nhau.

Hãy bắt đầu bằng một điểm dễ tính, một camera có quay và một bố cục có dải trống. Khi chúng đi đúng hai chiều, mới mở rộng sang nhiều đối tượng, nhiều viewport hoặc ray 3D. Cách này nhanh hơn việc chỉnh độ lệch đến khi một màn hình duy nhất trông đúng, rồi sửa lại toàn bộ khi người chơi thay cửa sổ.

## Tài liệu tham khảo

- [Godot Engine — Viewport and canvas transforms](https://docs.godotengine.org/en/stable/tutorials/2d/2d_transforms.html): đối chiếu chuỗi local/canvas/viewport/window và chiều dùng affine inverse trong engine. Nhánh `stable` có thể đổi; dự án thật cần đọc đúng phiên bản đang chạy.
- [MDN — CSSOM coordinate systems](https://developer.mozilla.org/en-US/docs/Web/API/CSSOM_view_API/Coordinate_systems): phân biệt gốc client, page và screen khi nhận dữ kiện từ trình duyệt.
- [MDN — Element.getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect): tra miền tham chiếu của vị trí/kích thước phần tử và ảnh hưởng của scroll; mẫu chỉ dùng hình chữ nhật nội dung thẳng trục đã được chốt.
- [MDN — Window.devicePixelRatio](https://developer.mozilla.org/en-US/docs/Web/API/Window/devicePixelRatio): tra quan hệ CSS pixel và pixel thiết bị khi chọn độ phân giải bộ đệm, không coi DPR là tọa độ gameplay.
- [MDN — WebGL model view projection](https://developer.mozilla.org/en-US/docs/Web/API/WebGL_API/WebGL_model_view_projection): đối chiếu model, view, projection, tọa độ clip và phép chia theo W khi học tiếp renderer 3D. Phòng thử Node của bài dùng affine 2D và không mô phỏng GPU.
