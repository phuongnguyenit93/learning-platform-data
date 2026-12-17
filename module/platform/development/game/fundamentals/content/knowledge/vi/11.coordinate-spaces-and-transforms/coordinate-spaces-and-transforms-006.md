# Chuyển đổi tọa độ chuột hoặc chạm thành vị trí trong thế giới

> **Trọng tâm bài học:** Chuyển một điểm chuột hoặc chạm thành vị trí thế giới bằng chuỗi đổi có ghi rõ vùng ảnh, đơn vị, camera và thời điểm. **Nguyên tắc cốt lõi:** Dùng dữ kiện cùng một phiên bản hiển thị để tìm ứng viên hình học, rồi để luật chơi quyết định có chấp nhận ứng viên đó hay không.

## Mục tiêu học tập

- Xác định không gian và đơn vị của tọa độ sự kiện, vùng hiển thị, camera và kết quả thế giới.
- Tính đúng phép đổi từ điểm CSS trong cửa sổ tới điểm thế giới 2D khi camera dịch, quay hoặc zoom.
- Giải thích vì sao một điểm trên ảnh phối cảnh thường tạo một tia, không tạo ngay một điểm 3D duy nhất.
- Chọn chính sách cho dải trống, lớp giao diện, nhiều pointer, sự kiện hủy và thay đổi bố cục giữa một thao tác.
- Kiểm tra phép đổi bằng điểm mốc, phép đổi khứ hồi và các trường hợp biên trước khi đưa kết quả vào luật chơi.

Một lần chạm cho hệ thống biết **một vị trí trên bề mặt nhận đầu vào**. Nó chưa tự nói người chơi đã chọn ô đất nào, đặt mốc ở độ cao nào hay chạm vào vật thể nào trong cảnh. Muốn đưa vị trí đó vào luật chơi, ta cần biết vùng ảnh đang hiển thị, camera đã dùng để dựng ảnh và bề mặt được phép tương tác.

Bài này sử dụng một game giao kiện giả định để theo dấu dữ liệu từ tọa độ chuột/cảm ứng tới ô trên bản đồ. Phần đầu giải quyết đầy đủ phép đổi 2D với camera dịch, quay, phóng to và vùng ảnh có dải trống; phần sau mở rộng sang tia 3D và giao với mặt phẳng. Các số liệu, chính sách tương tác và mã minh họa là thiết kế riêng của bài học, không phải hành vi mặc định của một engine.

## 1. Viết hợp đồng cho từng cặp số

### 1.1. Tọa độ đầu vào không phải tọa độ đối tượng

Giả sử một canvas nằm cách mép trái cửa sổ 100 CSS pixel. Người chơi nhấn tại `clientX = 300`. Điều có thể kết luận ngay là điểm nhấn cách cạnh trái của canvas 200 CSS pixel, **nếu** cạnh đó đúng là cạnh vùng nội dung dùng để nhận đầu vào. Chưa có lý do để gán `player.x = 300` hay `player.x = 200`.

Cần phân biệt ít nhất các không gian sau:

| Không gian | Ví dụ đơn vị và gốc | Dùng để làm gì? |
| --- | --- | --- |
| Cửa sổ trình duyệt | CSS pixel; gốc ở góc trái trên của viewport trình duyệt | Đọc `clientX`, `clientY` |
| Hộp chứa ảnh game | CSS pixel; gốc ở cạnh hộp | Xác định điểm có nằm trong vùng tương tác không |
| Vùng ảnh thật bên trong hộp | CSS pixel, có thể chừa dải trống | Loại bỏ phần letterbox/pillarbox |
| Viewport logic | Pixel logic do game chọn, chẳng hạn 800 × 450 | Thống nhất camera và dữ liệu giao diện game |
| Camera 2D | Mét hoặc đơn vị thế giới; gốc theo tâm camera | Đổi vị trí tương đối camera thành vị trí thế giới |
| Thế giới | Hệ trục và đơn vị của mô phỏng | Chọn ô, tính đường, xét tầm tương tác |
| Cục bộ của đối tượng | Tương đối với đối tượng hoặc cha | Kiểm tra hình học của một vật thể cụ thể |

Trong trình duyệt, `clientX/clientY` và `getBoundingClientRect()` cùng dùng vị trí tương đối với viewport. Kết hợp hai nguồn này tránh tự cộng thêm độ cuộn trang một lần nữa. Ngược lại, dùng `pageX` với `rect.left` mà không đổi gốc sẽ trộn hai hệ quy chiếu. Kích thước do `getBoundingClientRect()` trả về còn bao gồm border và padding; vì vậy một ứng dụng có chúng phải lấy đúng hộp nội dung hoặc trừ chúng có chủ đích. Phòng thử trong bài đặt điều kiện đơn giản hơn: **hộp nhận đầu vào không có border/padding và không bị CSS rotate/skew**. [MDN: clientX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/clientX), [MDN: getBoundingClientRect](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect).

### 1.2. Một tọa độ cần cả phiên bản

Cặp `(400, 225)` trong viewport logic có thể trỏ vào tâm ảnh, nhưng tâm đó không phải một điểm thế giới cố định. Khi camera đổi từ `(10, 5)` sang `(20, 5)`, tâm ảnh cũng đổi vị trí thế giới tương ứng.

Một bản ghi đầu vào hữu ích thường cần thêm:

- Mã scene hoặc phiên chơi để không đưa thao tác cũ sang thế giới mới.
- Mã pointer để ghép đúng lần nhấn với lần thả.
- Phiên bản bố cục/camera được dùng để diễn giải vị trí.
- Loại thao tác: bắt đầu, di chuyển, kết thúc hay hủy.
- Thời điểm hoặc tick đích nếu game xếp hàng đầu vào.

Không phải game nào cũng phải gửi toàn bộ dữ kiện trên qua mạng. Mục đích là biết **ai chịu trách nhiệm chuyển nghĩa** và dữ kiện nào được giữ tại ranh giới đó. Bộ chuyển đổi vị trí trả lời câu hỏi hình học. Bộ luật vẫn phải xét vị trí có hợp lệ, người chơi có quyền chọn và hành động có còn phù hợp với trạng thái hiện tại không.

### 1.3. Chọn ý nghĩa thao tác trước khi đổi số

Có ít nhất ba chính sách hợp lý nhưng khác nhau:

1. **Chọn thứ được thấy lúc nhấn:** dùng camera và ảnh chụp lúc nhấn; phù hợp thao tác chọn một đối tượng nhìn thấy.
2. **Kéo trên thế giới đang chuyển động:** cập nhật phép đổi ở mỗi bước theo camera hiện tại; phải định nghĩa điểm bám để vật không giật.
3. **Chọn vị trí lúc thả:** điểm thả quyết định đích; dùng camera tại thời điểm thả hoặc hủy nếu ảnh đã thay đổi, tùy luật tương tác.

Phòng thử chọn chính sách thứ ba với một điều kiện bảo thủ: **nếu bố cục hoặc camera thay đổi từ lúc nhấn tới lúc thả, hủy thao tác đó và yêu cầu chọn lại**. Cách này không đúng hơn mọi phương án khác; nó giúp người học thấy rõ dữ liệu phiên bản và tránh trộn camera cũ với hình mới. Trong game di chuyển camera liên tục, cần chọn một chính sách ít gây hủy hơn, rồi kiểm tra nó bằng tình huống thật.

## 2. Đổi một điểm trên ảnh thành điểm thế giới 2D

### 2.1. Tách hộp chứa khỏi vùng ảnh

Viewport logic của game rộng `Lw`, cao `Lh`. Hộp CSS rộng `Bw`, cao `Bh`. Nếu giữ tỷ lệ kiểu `contain`, hệ số hiển thị đồng nhất là:

`fit = min(Bw / Lw, Bh / Lh)`.

Vùng ảnh thật có kích thước:

`Aw = Lw × fit`, `Ah = Lh × fit`.

Nếu căn giữa, độ lệch của vùng ảnh trong hộp là:

`padX = (Bw - Aw) / 2`, `padY = (Bh - Ah) / 2`.

Với sự kiện tại `(clientX, clientY)` và hộp có góc trái trên `(left, top)`:

`imageX = clientX - left - padX`,

`imageY = clientY - top - padY`.

Kiểm tra điểm nằm trong vùng ảnh **trước** khi chia để đổi sang logic. Không ép một điểm trong dải đen vào cạnh gần nhất bằng `clamp` nếu hành động là chọn ô: việc đó biến một lần nhấn ngoài game thành một hành động trong game.

Phòng thử sử dụng miền nửa mở `[0, Aw) × [0, Ah)`. Cạnh trái/trên được nhận; cạnh phải/dưới bị loại. Quy ước này khớp với cách chia ô bằng `floor`, tránh một điểm đúng cạnh phải thành cột thứ `columns` không tồn tại.

### 2.2. Về viewport logic rồi đảo trục Y đúng một lần

Trong vùng ảnh hợp lệ:

`logicX = imageX / fit`, `logicY = imageY / fit`.

Giả sử viewport logic có gốc trái trên, X sang phải và Y xuống dưới. Thế giới 2D trong bài có X sang phải và Y lên trên. Camera có:

- Tâm `C = (cx, cy)` trong thế giới.
- Góc `theta` tính bằng radian, dương ngược chiều kim đồng hồ.
- Mật độ cơ sở `pixelsPerUnit` pixel logic trên một đơn vị thế giới.
- Hệ số phóng to `zoom > 0`; zoom tăng nghĩa là một vật thể xuất hiện lớn hơn.

Tọa độ thế giới tương đối trong các trục của camera là:

`dx = (logicX - Lw / 2) / (pixelsPerUnit × zoom)`,

`dy = (Lh / 2 - logicY) / (pixelsPerUnit × zoom)`.

Ta đã đảo Y ở biểu thức của `dy`. Không đảo tiếp trong một hàm phụ mà không ghi rõ hợp đồng. Một hệ khác dùng Y xuống dưới vẫn có thể đúng, nhưng toàn bộ ma trận và dấu quay phải cùng tuân theo quy ước ấy.

### 2.3. Khôi phục góc quay camera

Vì `(dx, dy)` đang ở các trục camera, đổi về thế giới bằng phép quay thuận rồi cộng tâm:

`worldX = cx + cos(theta) × dx - sin(theta) × dy`,

`worldY = cy + sin(theta) × dx + cos(theta) × dy`.

Đây là phép đảo của đường dựng hình trong mô hình camera đã chọn. Không nên nhớ máy móc rằng “screen-to-world luôn quay góc dương”: dấu ở đây xuất phát từ **định nghĩa camera và phép forward cụ thể**. Kiểm tra bằng một điểm lệch phải và một camera quay 90° sẽ phát hiện sai dấu nhanh hơn nhìn mã lượng giác.

Ví dụ camera tại `(10, 5)`, quay 90°, zoom 2, mật độ 50 pixel logic/đơn vị. Điểm logic `(500, 225)` lệch phải tâm 100 pixel:

- `dx = 100 / (50 × 2) = 1`, `dy = 0`.
- Quay `(1, 0)` theo 90° thành `(0, 1)`.
- Điểm thế giới là `(10, 6)`, không phải `(11, 5)`.

### 2.4. DPR không thay thế phép đổi hình học

Một canvas có thể hiển thị 800 × 450 CSS pixel nhưng lưu ảnh trong buffer 1600 × 900. Khi đó độ phân giải buffer tăng, còn kích thước giao diện và đơn vị `clientX/clientY` vẫn là CSS pixel.

Nếu phép đổi đầu vào đã đi qua hộp CSS và viewport logic, không nhân thêm `devicePixelRatio` vào điểm đầu vào. DPR thuộc cấu hình raster hóa, trừ khi API kế tiếp **thật sự yêu cầu tọa độ pixel buffer**. Khi cần chuyển sang buffer, dùng tỷ lệ `bufferWidth / cssWidth` và `bufferHeight / cssHeight` của chính bề mặt đang dùng; đừng mặc định mọi canvas đều có buffer đúng bằng DPR nhân CSS.

Đặc biệt, camera có render scale thấp hơn, texture offscreen hoặc split-screen có thể tạo thêm một phép đổi. Tên “screen position” trong hai API không đủ để chứng minh chúng có cùng đơn vị.

```mermaid
flowchart TD
    A["Sự kiện chuột hoặc pointer cảm ứng"] --> B["Xác nhận quyền nhận và pointerId"]
    B --> C["Kiểm tra scene cùng phiên bản view"]
    C --> D["Trừ vị trí hộp CSS và dải trống"]
    D --> E["Loại điểm ngoài vùng ảnh"]
    E --> F["Đổi sang viewport logic"]
    F --> G["Đảo Y và bỏ zoom/mật độ"]
    G --> H["Quay theo camera rồi cộng tâm"]
    H --> I["Điểm thế giới hoặc ô ứng viên"]
    I --> J["Luật kiểm tra lại rồi chấp nhận hành động"]
```

## 3. Trong 3D, cần thêm một câu hỏi về bề mặt

### 3.1. Vì sao một cặp số không xác định duy nhất ba tọa độ?

Một điểm trên ảnh camera phối cảnh có thể nhìn xuyên qua nhiều điểm trên cùng một đường trong thế giới. Từ tọa độ ảnh, ta dựng được **tia nhìn** với gốc `O` và hướng `D`, sau đó cần thêm quy tắc để chọn một điểm:

- Giao tia với mặt phẳng đất cố định để đặt mốc.
- Raycast vào hình học va chạm của một nhóm bề mặt có thể chọn.
- Đọc độ sâu của ảnh đã dựng rồi khôi phục điểm theo cùng camera.
- Giao với mặt phẳng kéo được đặt tại lúc bắt đầu thao tác.

Không có bề mặt hay độ sâu thì không có một “world position đúng duy nhất”. Tùy chọn độ sâu bằng số `10` trong một API cũng chưa đủ: đó là khoảng cách dọc trục camera, chiều dài tia hay tọa độ depth buffer? Phải đọc hợp đồng của đúng API.

### 3.2. Từ viewport logic tới tia phối cảnh lý tưởng

Với tọa độ logic `(u, v)` trong viewport `W × H`, đổi sang tọa độ chuẩn hóa:

`nx = 2u / W - 1`, `ny = 1 - 2v / H`.

Giả sử camera không lệch tâm, dùng góc nhìn dọc `fovY` và tỷ lệ `aspect = W / H`. Tạo một cơ sở trực chuẩn từ vị trí camera và điểm nhìn:

- `F` là hướng từ camera tới điểm nhìn, đã chuẩn hóa.
- `R = normalize(cross(F, upHint))`.
- `U = cross(R, F)`.

Tia phối cảnh lý tưởng có hướng:

`D = normalize(F + nx × tan(fovY/2) × aspect × R + ny × tan(fovY/2) × U)`.

Gốc tia là mắt camera trong mô hình này. Các công thức này phục vụ phòng thử pinhole đơn giản, không bao quát projection lệch tâm, camera stereo, distortion hay viewport bị biến đổi phi tuyến. Trong engine, thường nên gọi API dựng tia của camera với tọa độ đúng viewport thay vì tự viết lại toàn bộ pipeline.

Camera trực giao lại có các tia gần như song song: vị trí bắt đầu thay đổi theo điểm ảnh, hướng không đổi theo kiểu phối cảnh. Vì vậy đừng ghép một hàm lấy gốc tia của projection này với hàm lấy hướng của projection khác. Tài liệu `Camera3D` của Godot có riêng các phương thức lấy gốc/hướng tia và phương thức chiếu với độ sâu; chúng không phải những tên khác nhau của cùng một phép toán. [Godot: Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html).

### 3.3. Giao tia với mặt phẳng và các kết quả không có giao điểm

Mặt phẳng đi qua điểm `P` có pháp tuyến `N`. Tia:

`Q(t) = O + tD`, với `t >= 0`.

Tìm:

`t = dot(P - O, N) / dot(D, N)`.

Các trường hợp phải xử lý có chủ đích:

- `dot(D, N)` gần 0: tia song song hoặc gần song song; không chia rồi nhận một vị trí cực xa.
- `t < 0`: mặt phẳng nằm ở phía sau theo hướng tia, không phải một lần chạm phía trước.
- `t` vượt giới hạn tương tác: tia có giao nhưng quá xa cho hành động đang làm.
- Pháp tuyến rỗng, camera trùng điểm nhìn hoặc up gần song song forward: đầu vào hình học không hợp lệ.
- Điểm giao nằm ngoài polygon hoặc vùng đi được: cần thêm kiểm tra bề mặt hữu hạn; giao với mặt phẳng vô hạn chưa chứng minh có nền đất ở đó.

Khi `D` được chuẩn hóa, `t` là khoảng cách dọc tia. Nó **không tự bằng** khoảng cách dọc trục nhìn, cũng không tự bằng depth buffer. Một giới hạn khoảng cách chọn trong gameplay có thể khác clipping plane dùng khi dựng hình.

### 3.4. Raycast trả về ứng viên, không cấp quyền hành động

Nếu muốn chọn vật gần nhất trên tia, phải xác định layer/mask, phạm vi, trigger, thứ tự ưu tiên và chính sách khi UI phủ lên. Với game đặt vật thể trên đất, một trigger trang trí có thể nằm trước nền đất nhưng không nên trở thành bề mặt đặt.

Sau raycast, luật còn có thể từ chối vì khoảng cách nhân vật, vật cản, ô đã có người dùng, năng lượng không đủ hoặc quyền của người chơi. Đừng cho callback input tự tạo vật thể chỉ vì raycast có hit. Một lệnh như `RequestPlaceMarker(surfaceId, localPoint, sceneGeneration)` giữ được ý định tốt hơn việc âm thầm sửa toàn cục `marker.position` trong hàm đọc chuột.

## 4. Ví dụ hoàn chỉnh: chọn ô giao kiện qua một camera đang quay

### 4.1. Đặc tả và giới hạn

Nguyên mẫu dùng bản đồ 10 cột × 6 hàng, mỗi ô 1 đơn vị thế giới, góc trái dưới ở `(5, 2)`. Camera tâm `(10, 5)`, quay 90°, zoom 2; viewport logic 800 × 450. Hộp CSS ở `(100, 50)` rộng 1000, cao 700, giữ tỷ lệ `contain`.

Các điều kiện tương tác:

1. Cả chuột và cảm ứng đều cung cấp `clientX/clientY`; loại thiết bị không đổi công thức hình học.
2. Với chuột, chỉ nút chính bắt đầu thao tác chọn. Với cảm ứng hoặc bút, lần bắt đầu hợp lệ đầu tiên giữ quyền xử lý.
3. Chỉ một pointer được sở hữu cùng lúc. Pointer khác không kết thúc thao tác của người đang giữ quyền.
4. Chỉ chọn khi nhấn và thả trên cùng view revision, đúng scene, độ dịch chuyển không quá 10 CSS pixel.
5. Nhấn do UI nhận, nhấn ngoài vùng ảnh, `pointercancel` và mất quyền bắt pointer không tạo lệnh chọn.
6. Điểm thả được đổi qua camera của thao tác. Kết quả ngoài bản đồ không được ép vào một ô.
7. Một thao tác hoàn tất chỉ tạo một mã lệnh; thả lặp lại không tạo lệnh thứ hai.
8. Bộ luật kiểm lại scene, miền ô và mã lệnh. Hai sự kiện nhận cùng mã không tạo hai lần thay đổi trạng thái.

Vùng ảnh trong hộp rộng 1000, cao 562,5 CSS pixel. Dải trống dọc mỗi phía cao 68,75. Tâm ảnh ở `(600, 400)` trong cửa sổ. Điểm `(725, 400)` thành logic `(500, 225)`, rồi thành thế giới `(10, 6)`, nên chọn ô cột 5/hàng 4 tính từ 0.

Đây là chương trình dòng lệnh để kiểm tra hợp đồng hình học và vòng đời. Nó không nhận phần cứng thật, không dựng Canvas và không tuyên bố raycast vật lý đã chạy. Lưu toàn bộ khối dưới vào `pick-world.cjs`, chạy bằng `node pick-world.cjs`. Không cần thư viện ngoài Node.js.

### 4.2. Mã nguồn tự chứa

```javascript
'use strict';
const assert = require('node:assert/strict');

const finite = (...xs) => xs.every(Number.isFinite);
const near = (a, b, eps = 1e-9) => Math.abs(a - b) <= eps;
const v2 = (x, y) => ({ x, y });
const add2 = (a, b) => v2(a.x + b.x, a.y + b.y);
const sub2 = (a, b) => v2(a.x - b.x, a.y - b.y);
const rotate2 = (p, a) => v2(
  Math.cos(a) * p.x - Math.sin(a) * p.y,
  Math.sin(a) * p.x + Math.cos(a) * p.y
);

function makeFrame({ scene, revision, rect, logic, camera }) {
  if (typeof scene !== 'string' || !scene ||
      !Number.isSafeInteger(revision) || revision < 0 ||
      !rect || !logic || !camera ||
      !finite(rect.left, rect.top, rect.width, rect.height,
              logic.width, logic.height, camera.x, camera.y,
              camera.angle, camera.zoom, camera.pixelsPerUnit) ||
      rect.width <= 0 || rect.height <= 0 ||
      logic.width <= 0 || logic.height <= 0 ||
      camera.zoom <= 0 || camera.pixelsPerUnit <= 0) {
    throw new TypeError('invalid frame');
  }
  const fit = Math.min(rect.width / logic.width,
                       rect.height / logic.height);
  const width = logic.width * fit;
  const height = logic.height * fit;
  const active = {
    left: rect.left + (rect.width - width) / 2,
    top: rect.top + (rect.height - height) / 2,
    width, height, fit
  };
  const scale = camera.zoom * camera.pixelsPerUnit;
  if (!finite(fit, width, height, active.left, active.top, scale) ||
      fit <= 0 || width <= 0 || height <= 0 || scale <= 0) {
    throw new RangeError('unrepresentable frame');
  }
  return Object.freeze({
    scene, revision,
    rect: Object.freeze({ ...rect }),
    logic: Object.freeze({ ...logic }),
    camera: Object.freeze({ ...camera }),
    active: Object.freeze(active), scale
  });
}

function clientToLogic(frame, point) {
  if (!point || !finite(point.x, point.y)) return null;
  const a = frame.active;
  if (point.x < a.left || point.y < a.top ||
      point.x >= a.left + a.width || point.y >= a.top + a.height) return null;
  const x = point.x - a.left;
  const y = point.y - a.top;
  const result = v2(x / a.fit, y / a.fit);
  return finite(result.x, result.y) ? result : null;
}

function clientToWorld(frame, point) {
  const p = clientToLogic(frame, point);
  if (!p) return null;
  const local = v2(
    (p.x - frame.logic.width / 2) / frame.scale,
    (frame.logic.height / 2 - p.y) / frame.scale
  );
  const world = add2(frame.camera, rotate2(local, frame.camera.angle));
  return finite(world.x, world.y) ? world : null;
}

// Forward dùng để kiểm chứng; không dùng kết quả này làm lời giải oracle duy nhất.
function worldToClient(frame, point) {
  if (!point || !finite(point.x, point.y)) return null;
  const local = rotate2(sub2(point, frame.camera), -frame.camera.angle);
  const x = frame.logic.width / 2 + local.x * frame.scale;
  const y = frame.logic.height / 2 - local.y * frame.scale;
  const result = v2(frame.active.left + x * frame.active.fit,
                    frame.active.top + y * frame.active.fit);
  return finite(result.x, result.y) ? result : null;
}

const grid = Object.freeze({ x: 5, y: 2, columns: 10, rows: 6, size: 1 });
function worldToCell(p) {
  if (!p || !finite(p.x, p.y)) return null;
  const col = Math.floor((p.x - grid.x) / grid.size);
  const row = Math.floor((p.y - grid.y) / grid.size);
  return col >= 0 && row >= 0 && col < grid.columns && row < grid.rows
    ? Object.freeze({ col, row }) : null;
}

class TapPicker {
  #pending = null;
  #sequence = 0;
  #closed = false;
  down(event, frame, claimedByUI = false) {
    if (this.#closed) return 'closed';
    if (this.#pending) return 'busy';
    if (!event || !Number.isSafeInteger(event.id) || event.id < 0 ||
        !['mouse', 'touch', 'pen'].includes(event.kind) ||
        (event.kind === 'mouse' && event.button !== 0)) return 'ignored';
    if (claimedByUI) return 'ui';
    const start = v2(event.x, event.y);
    if (!clientToWorld(frame, start)) return 'outside-image';
    this.#pending = { id: event.id, start, frame };
    return 'owned';
  }
  cancel(id) {
    if (this.#pending && this.#pending.id === id) {
      this.#pending = null;
      return true;
    }
    return false;
  }
  up(event, currentFrame) {
    if (this.#closed) return { reason: 'closed' };
    if (!event || !this.#pending || event.id !== this.#pending.id) {
      return { reason: 'not-owner' };
    }
    const old = this.#pending;
    this.#pending = null; // Kết thúc quyền ngay cả khi thao tác bị từ chối.
    if (old.frame.scene !== currentFrame.scene ||
        old.frame.revision !== currentFrame.revision) {
      return { reason: 'view-changed' };
    }
    if (!finite(event.x, event.y) ||
        Math.hypot(event.x - old.start.x, event.y - old.start.y) > 10) {
      return { reason: 'not-a-tap' };
    }
    const world = clientToWorld(old.frame, v2(event.x, event.y));
    if (!world) return { reason: 'outside-image' };
    const cell = worldToCell(world);
    if (!cell) return { reason: 'outside-grid' };
    if (!Number.isSafeInteger(this.#sequence + 1)) {
      return { reason: 'sequence-exhausted' };
    }
    this.#sequence += 1;
    const command = Object.freeze({
      type: 'select-cell', scene: old.frame.scene,
      id: this.#sequence, viewRevision: old.frame.revision,
      cell, world: Object.freeze(world)
    });
    return { reason: 'command', command };
  }
  close() { this.#pending = null; this.#closed = true; }
}

function makeBoard(scene) {
  const seen = new Set();
  let selected = null;
  let changes = 0;
  return {
    accept(command) {
      if (!command || command.type !== 'select-cell' ||
          command.scene !== scene ||
          !Number.isSafeInteger(command.id) || command.id <= 0 ||
          !command.cell || !Number.isInteger(command.cell.col) ||
          !Number.isInteger(command.cell.row) ||
          command.cell.col < 0 || command.cell.col >= grid.columns ||
          command.cell.row < 0 || command.cell.row >= grid.rows) return 'invalid';
      if (seen.has(command.id)) return 'duplicate';
      seen.add(command.id);
      selected = Object.freeze({ ...command.cell });
      changes += 1;
      return 'selected';
    },
    snapshot() { return Object.freeze({ selected, changes }); }
  };
}

const dot3 = (a, b) => a.x*b.x + a.y*b.y + a.z*b.z;
const sub3 = (a, b) => ({x:a.x-b.x, y:a.y-b.y, z:a.z-b.z});
const cross3 = (a, b) => ({
  x:a.y*b.z-a.z*b.y, y:a.z*b.x-a.x*b.z, z:a.x*b.y-a.y*b.x
});
function unit3(a) {
  if (!a || !finite(a.x, a.y, a.z)) return null;
  const length = Math.hypot(a.x, a.y, a.z);
  if (!Number.isFinite(length) || length <= 1e-12) return null;
  return {x:a.x/length, y:a.y/length, z:a.z/length};
}
function perspectiveRay(frame, client, eye, target, upHint, fovY) {
  const p = clientToLogic(frame, client);
  if (!p || !eye || !target || !finite(eye.x, eye.y, eye.z,
      target.x, target.y, target.z, fovY) || fovY <= 0 || fovY >= Math.PI) return null;
  const forward = unit3(sub3(target, eye));
  const upInput = unit3(upHint);
  if (!forward || !upInput) return null;
  const right = unit3(cross3(forward, upInput));
  if (!right) return null;
  const up = cross3(right, forward);
  const nx = 2*p.x/frame.logic.width - 1;
  const ny = 1 - 2*p.y/frame.logic.height;
  const h = Math.tan(fovY/2);
  const w = h * frame.logic.width/frame.logic.height;
  const direction = unit3({
    x:forward.x + nx*w*right.x + ny*h*up.x,
    y:forward.y + nx*w*right.y + ny*h*up.y,
    z:forward.z + nx*w*right.z + ny*h*up.z
  });
  return direction ? {origin:{...eye}, direction} : null;
}
function intersectPlane(ray, planePoint, normal, maxDistance = 100) {
  if (!ray || !planePoint || !finite(planePoint.x, planePoint.y,
      planePoint.z, maxDistance) || maxDistance <= 0) return null;
  const n = unit3(normal);
  const d = unit3(ray.direction);
  const o = ray.origin;
  if (!n || !d || !o || !finite(o.x, o.y, o.z)) return null;
  const denominator = dot3(d, n);
  if (Math.abs(denominator) <= 1e-10) return null;
  const t = dot3(sub3(planePoint, o), n) / denominator;
  if (!Number.isFinite(t) || t < 0 || t > maxDistance) return null;
  const point = {x:o.x+t*d.x, y:o.y+t*d.y, z:o.z+t*d.z};
  return finite(point.x, point.y, point.z) ? {point, distance:t} : null;
}

const settings = {
  scene: 'parcel-A', revision: 1,
  rect: {left:100, top:50, width:1000, height:700},
  logic: {width:800, height:450},
  camera: {x:10, y:5, angle:Math.PI/2, zoom:2, pixelsPerUnit:50}
};
const frame = makeFrame(settings);
const picker = new TapPicker();
const board = makeBoard('parcel-A');
const pointer = {id:7, kind:'touch', x:725, y:400};
assert.equal(picker.down(pointer, frame), 'owned');
assert.equal(picker.up({...pointer,id:8}, frame).reason, 'not-owner');
const result = picker.up(pointer, frame);
assert.equal(result.reason, 'command');
assert(near(result.command.world.x, 10));
assert(near(result.command.world.y, 6));
assert.deepEqual(result.command.cell, {col:5, row:4});
assert.equal(board.accept(result.command), 'selected');
assert.equal(board.accept(result.command), 'duplicate');
assert.equal(picker.up(pointer, frame).reason, 'not-owner');
assert.equal(board.snapshot().changes, 1);
assert.equal(clientToWorld(frame, v2(600, 70)), null); // Dải trống.
assert.equal(clientToWorld(frame,
  v2(frame.active.left + frame.active.width, 400)), null);

assert.equal(picker.down({id:1, kind:'mouse', button:0, x:600,y:400}, frame), 'owned');
const movedFrame = makeFrame({...settings, revision:2,
  camera:{...settings.camera, x:11}});
assert.equal(picker.up({id:1,x:600,y:400}, movedFrame).reason, 'view-changed');
assert.equal(picker.down(pointer, frame, true), 'ui');
assert.equal(picker.down(pointer, frame), 'owned');
assert.equal(picker.cancel(7), true);
assert.equal(picker.up(pointer, frame).reason, 'not-owner');
picker.close();
assert.equal(picker.down(pointer, frame), 'closed');

const original = v2(10.75, 4.5);
const css = worldToClient(frame, original);
const back = clientToWorld(frame, css);
assert(near(back.x, original.x) && near(back.y, original.y));
const eye = {x:0,y:5,z:5};
const target = {x:0,y:0,z:0};
const ray = perspectiveRay(frame, v2(600,400), eye, target,
  {x:0,y:1,z:0}, Math.PI/3);
const hit = intersectPlane(ray, {x:0,y:0,z:0}, {x:0,y:1,z:0}, 100);
assert(hit && near(hit.point.x,0) && near(hit.point.y,0) && near(hit.point.z,0));
assert(near(hit.distance, Math.sqrt(50)));
assert.equal(intersectPlane({origin:{x:0,y:1,z:0},direction:{x:1,y:0,z:0}},
  {x:0,y:0,z:0}, {x:0,y:1,z:0}), null);
assert.equal(intersectPlane({origin:{x:0,y:1,z:0},direction:{x:0,y:1,z:0}},
  {x:0,y:0,z:0}, {x:0,y:1,z:0}), null);
console.log('2D: world=(10,6), cell=(5,4), changes=1');
console.log('3D: ground=(0,0,0), distance=sqrt(50)');
console.log('PASS: sample, lifecycle, image bounds and ray/plane checks');
```

Chương trình in ba dòng cuối sau khi các kiểm tra đi qua. Một lỗi `assert` là dấu hiệu cần đối chiếu dữ kiện hoặc mã được sao chép, không phải lý do bỏ kiểm tra để demo chạy tiếp.

### 4.3. Dấu vết của lần chọn chính

| Bước | Giá trị | Vì sao cần giữ? |
| --- | --- | --- |
| Sự kiện thả | `(725, 400)` CSS pixel trong cửa sổ | Không dùng tọa độ desktop hoặc pixel buffer |
| Hộp game | trái 100, trên 50, rộng 1000, cao 700 | Xác định nơi đặt ảnh trong cửa sổ |
| Vùng ảnh thật | trái 100, trên 118,75, rộng 1000, cao 562,5 | Loại dải trống trên/dưới |
| Vị trí trong ảnh | `(625, 281,25)` CSS pixel | Đây mới là tọa độ cần chia `fit` |
| Viewport logic | `(500, 225)` | `fit = 1,25` |
| Tương đối camera | `(1, 0)` đơn vị thế giới | Đã trừ tâm, đảo Y, chia mật độ và zoom |
| Quay/cộng tâm | `(10, 6)` | Camera quay 90° |
| Ô ứng viên | cột 5, hàng 4 | Tính từ gốc bản đồ `(5, 2)` |
| Bộ luật nhận | một lần thay đổi lựa chọn | Mã lệnh đã được ghi nhận |

Điểm ảnh đúng và lệnh hợp lệ là hai kết luận khác nhau. `worldToCell` không kiểm tra đường đi, quyền người chơi hoặc ô có bị khóa. Bản đồ mẫu chưa có các luật đó. Nếu bổ sung chúng, đặt tại nơi nhận lệnh thay vì nhét dần vào hàm `clientToWorld`.

### 4.4. Các quyết định thiết kế đáng chú ý

**Một nguồn thông tin về view.** `makeFrame` tạo các bản sao đã đóng băng của rect, camera và viewport. Nếu lớp khác sửa object `settings.camera`, frame cũ không đổi. Tuy nhiên, revision vẫn là trách nhiệm của bên công bố view: mỗi thay đổi có ý nghĩa hình học phải tạo revision mới. Đóng băng object không tự phát hiện một camera ngoài hệ thống đã di chuyển.

**Không coi thả khác pointer là kết thúc.** Trong thao tác hai ngón, ngón thứ hai có thể nhấc trước. `up` với ID khác trả `not-owner` và không xóa thao tác của ID 7. Đây là chính sách một pointer; một editor có đa chạm/pinch cần nhiều trạng thái hoặc một bộ nhận dạng cử chỉ riêng, không chỉ xóa điều kiện này.

**Không clamp ngoài ảnh hoặc ngoài bản đồ.** Chọn đích ở ngoài không giống kéo một thanh trượt tới biên. Hàm trả `null` để bên gọi biểu đạt “không có đích”, thay vì đoán một vị trí vẫn trông hợp lý nhưng sai ý định.

**Hủy khi ảnh đã đổi.** View revision mới khiến thao tác cũ không phát lệnh. Trường hợp resize giữa nhấn và thả có cùng cách xử lý với đổi camera. Với input xếp hàng dài, cần ghi nhận thời điểm/frame token tại điểm tiếp nhận; không tới lúc xử lý mới hỏi camera hiện tại rồi giả vờ đó là ảnh người chơi đã thấy.

**Kết quả 3D tách khỏi phép đổi 2D.** `perspectiveRay` dùng vùng ảnh/logic của frame, nhưng lấy camera 3D từ `eye/target/upHint/fovY` riêng. Nó cố ý không dùng camera 2D trong frame. Hai ví dụ chia sẻ bước chuẩn hóa bề mặt nhận, không trộn hai mô hình camera vào cùng một công thức.

### 4.5. Giới hạn của nguyên mẫu

- Các giá trị hình học phải nằm trong miền có thể biểu diễn phù hợp với `Number`. Đây không phải thư viện hình học bền vững cho thế giới có tọa độ cực lớn; cần đặt giới hạn dữ liệu của game.
- Các hàm lấy frame từ đối tượng do `makeFrame` tạo; chúng không nhận cấu hình tùy ý từ một máy khách không tin cậy.
- `makeBoard` là một bộ nhận lệnh nhỏ cho một nguồn picker. Nếu có nhiều người chơi, ID phải có namespace như `(playerId, gestureSequence)`; không dùng một số đếm trùng nhau của các picker khác nhau.
- Tập `seen` phục vụ ván ngắn trong demo. Một hệ thống lâu dài cần chính sách giữ/dọn theo phiên hoặc cửa sổ sequence, không xóa tùy tiện rồi cho lệnh cũ tác động trở lại.
- Ngưỡng 10 CSS pixel là giả định học tập. Kích thước ngón tay, thiết bị, hỗ trợ truy cập và loại thao tác có thể đòi ngưỡng khác.
- Kết quả giao mặt phẳng không xét collider, vật che, vùng đi được hoặc các lớp chọn. Không mô tả nó là raycast vật lý.

## 5. Nối phép đổi với input và renderer thực tế

### 5.1. Một đường sự kiện, không hai lần phát lệnh

Pointer Events biểu diễn chung chuột, bút và tiếp xúc cảm ứng; `pointerId` giúp theo dõi tiếp xúc. Chính sách nhiều pointer, capture, cancel và gesture vẫn thuộc ứng dụng. Đăng ký đồng thời cả `touchend` và `click` rồi phát lệnh từ cả hai mà không có cơ chế phối hợp có thể làm một hành động cảm ứng bị nhận hai lần. [MDN: PointerEvent](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent).

Một adapter trình duyệt có thể thực hiện các bước sau, không thay thế lõi hình học:

1. Xác định sự kiện có thuộc viewport game và có bị giao diện nhận hay không.
2. Đọc hoặc lấy snapshot view phù hợp tại thời điểm bắt đầu.
3. Gọi `down`; chỉ nếu kết quả là `owned` mới thực hiện cơ chế capture phù hợp.
4. Theo dõi đúng ID, không lấy ngón đầu tiên trong một danh sách rồi mặc định đó là chủ hiện tại.
5. Khi `pointerup`, lấy kết quả một lần, giải phóng capture và đưa lệnh vào hàng đợi mô phỏng.
6. Khi `pointercancel`, mất capture, đổi scene hoặc đóng giao diện, hủy quyền tương ứng. Không giả một lần “thả chọn” để tận dụng mã có sẵn.

`touch-action` và capture cần được chọn theo sản phẩm: game toàn màn hình có thể muốn giữ thao tác kéo, còn bài hướng dẫn nhúng trong trang phải cân nhắc cuộn, zoom và khả năng tiếp cận. Đừng tắt mọi thao tác trình duyệt trên toàn trang chỉ để một viewport nhỏ nhận được chạm.

### 5.2. Border, CSS transform và ảnh hiển thị không đơn giản

Nếu canvas có border hoặc padding, phép trừ `rect.left/top` đi vào border-box, không tự vào content-box. Có thể bọc phần trang trí ở bên ngoài và giữ canvas không border/padding để giảm một nguồn nhầm lẫn. Nếu không, phải lấy đúng kích thước/độ lệch nội dung và kiểm tra phần border không được chọn.

`getBoundingClientRect` cho hình chữ nhật bao. Khi phần tử bị xoay hoặc skew bởi CSS, tọa độ trong chữ nhật bao không thể chia tỷ lệ đơn giản để khôi phục hình tứ giác đã biến đổi. Cần đảo phép CSS transform đầy đủ hoặc bỏ cấu hình đó khỏi miền hỗ trợ. Tương tự, nếu `object-fit: cover` cắt ảnh, bước xử lý không còn là `contain` có dải trống; phải đưa vùng crop vào phép forward và inverse.

Một giá trị tính đúng ở cửa sổ bình thường vẫn có thể sai khi zoom trình duyệt, di chuyển sang màn hình có mật độ khác, mở bàn phím ảo hoặc thay safe area. Thay vì thêm từng hằng số bù, theo dõi lại hợp đồng kích thước và revision sau thay đổi bố cục.

### 5.3. Không để ảnh nội suy và mô phỏng chọn hai vật khác nhau một cách âm thầm

Ở một game fixed tick, renderer có thể đang vẽ đối tượng tại trạng thái nội suy giữa hai snapshot. Camera cũng có thể được làm mượt. Câu hỏi cần chốt là “người chơi chọn theo ảnh nào?”.

- Chọn vật nhìn thấy: có thể dùng transform trình bày để tạo ứng viên, sau đó mô phỏng xác nhận danh tính và quyền tương tác.
- Chọn điểm trên bản đồ tĩnh: dùng camera/view đã hiển thị và tọa độ nền tĩnh.
- Điều khiển chuyển động liên tục: có thể đưa ý định hoặc ray vào tick kế tiếp, nhưng phải ghi rõ độ trễ và quy tắc cập nhật.

Không cập nhật `physics.position` bằng vị trí nội suy chỉ để hình và lựa chọn trùng nhau. Việc đó phá ranh giới giữa trạng thái luật và trạng thái trình bày. Với vật đang di chuyển nhanh, cần thử có chủ đích trường hợp ảnh chọn và collider hiện tại lệch nhau để quyết định xử lý, không coi nó chỉ là lỗi số học.

### 5.4. Kiểm chứng theo lớp

| Lớp | Cách kiểm tra | Chưa chứng minh được điều gì? |
| --- | --- | --- |
| Số học | Điểm mốc tính tay; forward/inverse khứ hồi; dữ liệu sai | Chưa chứng minh adapter đọc đúng rect của trình duyệt |
| Adapter | DOM giả lập cho resize, cancel, pointer khác và UI | Chưa chứng minh thiết bị/hệ điều hành phát đúng chuỗi đã giả lập |
| Tích hợp renderer | Vẽ dấu ở điểm được đổi và đặt vật mốc đã biết | Chưa chứng minh raycast/lớp vật lý đúng |
| Thiết bị | Chuột, cảm ứng, thay hướng, mật độ và viewport khác | Chưa thay thế kiểm tra luật, quyền người chơi hoặc mạng |
| Mô phỏng | Lệnh cũ, scene khác, ô khóa, đầu vào gửi lại | Chưa chứng minh thao tác tạo cảm giác tốt với người chơi |

Một phép đổi khứ hồi có thể PASS ngay cả khi forward và inverse cùng mắc một sai quy ước. Vì thế phải có cả điểm mốc độc lập. Trong demo, `(725, 400) → (10, 6)` được tính bằng từng bước trong bảng trước khi dùng mã, không chỉ suy từ output của chính hai hàm.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Biểu hiện hoặc hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Gán `clientX/clientY` làm vị trí thế giới | Chỉ đúng khi canvas và camera tình cờ nằm ở cấu hình mặc định | Viết đầy đủ chuỗi hộp–viewport–camera; thử camera không ở gốc và quay 90° |
| Nhân DPR vào tọa độ đã được đổi từ CSS sang logic | Điểm chọn lệch theo màn hình hoặc mức zoom | Ghi đơn vị mỗi biến; thay mật độ buffer mà giữ vị trí CSS phải giữ cùng điểm thế giới |
| Quên dải trống hoặc ép nó vào biên | Nhấn vùng đen vẫn chọn ô sát cạnh | Kiểm tra active rect trước phép đổi, trả kết quả không có đích |
| Dùng camera mới để giải thích điểm của ảnh cũ | Resize hoặc camera pan giữa nhấn–thả làm chọn nhầm | Chốt frame token và chính sách thay view; demo hủy khi revision đổi |
| Dùng độ sâu tùy ý như điểm 3D “đúng” | Mốc nổi trước camera hoặc nằm trên sai tầng | Dựng tia, chọn mặt phẳng/collider/depth có ý nghĩa và kiểm tra giới hạn |
| Ghép thả của pointer B với nhấn của pointer A | Nhấc một ngón khác làm xác nhận ngoài ý muốn | Lưu chủ sở hữu theo ID; chỉ ID đó được kết thúc hoặc hủy thao tác |
| Hủy được gọi như thả bình thường | Cuộn trang hoặc mất focus vẫn tạo lệnh chọn | Tách `cancel` khỏi `up`, xóa thao tác mà không phát lệnh |
| Raycast hit là lập tức thay đổi thế giới | Chọn qua UI, đặt vào ô khóa hoặc phát lệnh cũ vào scene mới | Đưa ứng viên vào bộ luật, kiểm tra scene/quyền/miền dữ liệu trước khi commit |

## Bài thực hành

### Bài 1. Chọn trong một hộp có dải trống

Một game dùng viewport logic 800 × 400. Hộp không border/padding, nằm ở `(left = 40, top = 100)`, kích thước CSS 1000 × 700, giữ tỷ lệ `contain`. Camera 2D tâm `(3, -2)`, góc 0, mật độ 40 pixel logic/đơn vị, zoom 2. Trục thế giới Y lên trên.

Tính vùng ảnh thật, tọa độ logic và điểm thế giới của hai điểm:

- A có `client = (665, 450)`.
- B có `client = (540, 150)`.

Giữ nguyên toàn bộ hình học CSS nhưng tăng buffer từ 1000 × 700 lên 2000 × 1400. Điểm thế giới của A có đổi không? Đầu ra gồm bảng từng bước và lý do B được nhận hoặc bị loại.

### Bài 2. Một điểm ảnh, hai bề mặt 3D

Camera phối cảnh có mắt `O = (0, 4, 4)`, nhìn thẳng tới `(0, 0, 0)`. Người chơi chọn đúng tâm vùng ảnh; `D` phải được chuẩn hóa. Lấy tối đa 10 đơn vị dọc tia.

1. Tìm giao với mặt đất `y = 0`.
2. Tìm giao với mặt bàn nằm ngang `y = 2`.
3. Giải thích vì sao hai kết quả cùng nằm dưới một điểm ảnh.
4. Xét tia mới có gốc `(0, 1, 0)`, hướng `(1, 0, 0)` và mặt đất `y = 0`. Hệ thống phải trả gì?

Đầu ra gồm hướng tia, `t`, điểm giao và chính sách khi không có giao. Không tự lựa mặt bàn hay mặt đất nếu đề chưa đặt quy tắc ưu tiên tương tác.

### Bài 3. Đối soát quyền pointer và view revision

Sử dụng `TapPicker` và `frame` của chương trình, tạo picker/board mới. Các sự kiện không có chữ “UI” đều được phép bắt đầu từ viewport game:

| Bước | Sự kiện |
| --- | --- |
| 1 | Touch ID 11 nhấn `(600, 400)`, view revision 1 |
| 2 | Touch ID 12 nhấn `(725, 400)`, view revision 1 |
| 3 | Touch ID 12 thả `(725, 400)`, view revision 1 |
| 4 | Camera đổi, công bố revision 2 |
| 5 | Touch ID 11 thả `(600, 400)`, view revision 2 |
| 6 | Mouse ID 1, nút chính nhấn `(725, 400)`, view revision 2, UI đã nhận |
| 7 | Touch ID 20 nhấn `(600, 400)`, view revision 2 |
| 8 | `pointercancel` cho ID 20 |
| 9 | Touch ID 20 thả `(600, 400)`, view revision 2 |
| 10 | Touch ID 21 nhấn `(600, 400)`, view revision 2 |
| 11 | Touch ID 21 thả `(600, 400)`, view revision 2 |
| 12 | Bộ nhận nhận lại cùng lệnh của bước 11 lần thứ hai |

Revision 2 ở bài này **chỉ thay revision**, không thay các giá trị hình học. Hãy ghi kết quả từng lời gọi, pointer nào đang sở hữu, mã lệnh được tạo và tổng số thay đổi trên board. Nêu hai cách triển khai sai có thể khiến kết quả khác dự kiến.

### Bài 4. Tách giao hình học khỏi quyền chọn bề mặt

Một camera phối cảnh có mắt `O = (0, 6, 8)`, nhìn tới gốc thế giới. Chọn đúng tâm ảnh, nên hướng tia chuẩn hóa là `D = (0; -0,6; -0,8)`. Có ba mặt phẳng ngang đủ rộng để chứa mọi điểm giao trong bài:

| Bề mặt | Độ cao | Chính sách |
| --- | --- | --- |
| Hiệu ứng trang trí | `y = 4,8` | Không chặn, không được chọn; loại khỏi tập truy vấn |
| Mặt bàn | `y = 3` | Collider đặc, được chọn nhưng có thể đang khóa |
| Sàn | `y = 0` | Collider đặc, được chọn |

Sau khi loại hiệu ứng, lấy hit gần nhất trong khoảng `0 ≤ t ≤ maxDistance`. **Bàn đang khóa vẫn chặn tia**: luật có thể từ chối chọn bàn nhưng không được xuyên qua để chọn sàn. UI đã nhận thì không tạo tia. Bộ nhận đang ở scene `S7`, bắt đầu với số thay đổi bằng 0; kiểm tra scene, ID đã chấp nhận, rồi quyền chọn. Chỉ ghi ID vào tập chống lặp sau khi chấp nhận; khóa chống lặp là cặp `(scene, requestId)`. Đây là hợp đồng mới cho bài tập, không phải khả năng đã có của `makeBoard` 2D.

Xử lý lần lượt bảy yêu cầu dưới đây. Mỗi hàng ghi rõ trạng thái khóa tại lúc xử lý; hình học và scene hiện hành `S7` không đổi:

| Hàng | Yêu cầu | Giới hạn | Trạng thái / điều kiện |
| --- | --- | --- | --- |
| 1 | `R1, S7` | 6 | Bàn khóa |
| 2 | `R2, S7` | 6 | Bàn mở khóa |
| 3 | Gửi lại `R2, S7` | 6 | Bàn vẫn mở khóa |
| 4 | `R3, S6` | 6 | Lệnh cũ từ scene khác |
| 5 | `R4, S7` | 4 | Bàn mở khóa |
| 6 | `R5, S7` | 12 | Bàn khóa |
| 7 | `R6, S7` | 6 | Bàn mở khóa, UI đã nhận |

Đầu ra gồm: bảng `t` và điểm giao của ba bề mặt trước khi lọc; bảng ứng viên/kết quả/tổng thay đổi cho bảy hàng; giả mã tách truy vấn khỏi commit; ít nhất ba ca kiểm thử ngăn chọn xuyên bàn, nhận lệnh trùng hoặc nhận lệnh sai scene. Không tính một lần từ chối là một thay đổi thế giới.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** `fit = min(1000/800, 700/400) = 1,25`. Ảnh rộng 1000, cao 500; không có dải ngang, dải trên/dưới mỗi phía 100. Vùng ảnh bắt đầu tại `(40, 200)`.

| Điểm | Trong ảnh CSS | Logic | Tương đối camera | Thế giới |
| --- | --- | --- | --- | --- |
| A | `(625, 250)` | `(500, 200)` | `((500-400)/80, (200-200)/80) = (1,25, 0)` | `(4,25, -2)` |
| B | `(500, -50)` | Không đổi tiếp | Ngoài ảnh ở phía trên | Không có đích |

Buffer tăng mật độ không đổi A vì sự kiện và hình học hiển thị CSS không đổi. Nếu thêm nhân 2 vào `client` sau bước CSS, ta tạo sai lệch chứ không sửa độ nét.

**Bài 2.** Hướng tâm là `D = (0, -1/√2, -1/√2)`.

- Với `y = 0`, `t = 4√2`, điểm `(0, 0, 0)`, trong giới hạn 10.
- Với `y = 2`, `t = 2√2`, điểm `(0, 2, 2)`, cũng trong giới hạn.
- Phép chiếu mất thông tin về độ sâu: hai điểm trên cùng tia tạo cùng hướng nhìn. Nếu chọn bề mặt gần nhất trong tập collider hợp lệ và cả hai có mặt tại đó, bàn là ứng viên gần hơn; nhưng đó là một **quy tắc chọn bề mặt bổ sung**, không phải kết quả tự có của cặp tọa độ ảnh.
- Tia song song mặt đất có mẫu số bằng 0. Trả không có giao/không có đích, không chia để tạo Infinity và không tự chọn `(0, 0, 0)`.

**Bài 3.** Quyền sở hữu không đổi khi một ID khác gửi sự kiện.

| Bước | Kết quả | Chủ sau bước | Lệnh mới | Số thay đổi board |
| --- | --- | --- | --- | --- |
| 1 | `owned` | 11 | Không | 0 |
| 2 | `busy` | 11 | Không | 0 |
| 3 | `not-owner` | 11 | Không | 0 |
| 4 | Công bố frame revision 2 | 11 đang giữ frame 1 | Không | 0 |
| 5 | `view-changed` | Không | Không | 0 |
| 6 | `ui` | Không | Không | 0 |
| 7 | `owned` | 20 | Không | 0 |
| 8 | `true` từ `cancel(20)` | Không | Không | 0 |
| 9 | `not-owner` | Không | Không | 0 |
| 10 | `owned` | 21 | Không | 0 |
| 11 | `command`, rồi board nhận `selected` | Không | ID 1, world `(10,5)`, cell `(5,3)` | 1 |
| 12 | `duplicate` | Không | Không | 1 |

Số sequence chỉ tăng khi phát một lệnh hợp lệ, vì vậy lần chọn thành công đầu tiên vẫn là ID 1. Một lỗi là xóa pointer đang giữ khi nhận `up` của ID khác, làm ID 11 không còn được kết thúc đúng. Lỗi thứ hai là diễn giải `pointercancel` thành `up`, khiến bước 8 phát lệnh ngoài ý muốn. Lỗi thứ ba có thể là bỏ kiểm tra revision hoặc cộng điểm lần nữa khi nhận lại ID 1.

**Bài 4.** Vì `D.y = -0,6`, với mặt phẳng `y = h` ta có `t = (h - 6)/(-0,6)`. Hướng đã chuẩn hóa nên `t` cũng là khoảng cách:

| Bề mặt | `t` | Điểm giao | Ý nghĩa |
| --- | --- | --- | --- |
| Trang trí | 2 | `(0; 4,8; 6,4)` | Gần nhất về hình học nhưng không tham gia truy vấn |
| Bàn | 5 | `(0; 3; 4)` | Hit đặc gần nhất sau lọc |
| Sàn | 10 | `(0; 0; 0)` | Xa hơn và bị bàn chặn trong hợp đồng này |

Dấu chấm phẩy trong bảng ngăn cách các thành phần; dấu phẩy trong số là phần thập phân.

| Hàng | Ứng viên hình học | Kết quả | Tổng thay đổi |
| --- | --- | --- | --- |
| 1 | Bàn tại `t = 5` | Từ chối vì khóa; không lưu `R1` | 0 |
| 2 | Bàn tại `t = 5` | Chấp nhận; lưu `(S7, R2)` | 1 |
| 3 | Bàn vẫn là ứng viên nếu truy vấn lại | Bộ nhận trả trùng ID; không commit lại | 1 |
| 4 | Có thể đã tính ra bàn ở bên gửi | Bộ nhận từ chối scene `S6`; không xét tiếp quyền | 1 |
| 5 | Không có hit trong 4 đơn vị | Không tạo lệnh; không tự kéo dài tia | 1 |
| 6 | Bàn tại `t = 5` | Từ chối vì khóa; không rơi xuống sàn tại `t = 10` | 1 |
| 7 | Không truy vấn | UI giữ thao tác; không tạo lệnh | 1 |

Một giả mã đáp ứng đúng ranh giới là:

```text
chonTuAnh(event, view, maxDistance):
    neu UI_da_nhan(event): tra KHONG_CO_LENH
    ray = dungTia(event, view)
    hit = hitGanNhat(ray, maxDistance, tapColliderDacDuocChon)
    neu khong_co(hit): tra KHONG_CO_LENH
    tra lenh(event.scene, event.requestId, hit.objectId, hit.point)

nhanLenh(cmd):
    neu cmd.scene != sceneHienHanh: tra SAI_SCENE
    neu acceptedIds.has(key(cmd.scene, cmd.requestId)): tra TRUNG
    neu doiTuongDangKhoa(cmd.objectId): tra BI_KHOA
    apDungLuaChon(cmd.objectId, cmd.point)
    ghiDaChapNhan(cmd.scene, cmd.requestId)
    tra DA_CHAP_NHAN
```

Hàm `key` mã hóa cặp scene/ID không nhập nhằng. Kiểm tra và commit/chống lặp cần cùng một ranh giới nguyên tử nếu nhiều tác vụ có thể xử lý đồng thời. Bộ nhận thực tế còn phải kiểm tra miền dữ liệu, danh tính và đối tượng còn tồn tại; giả mã chỉ tập trung vào hợp đồng đề đã cho.

Ba kiểm thử tối thiểu là: giới hạn 12 với bàn khóa vẫn trả từ chối và không chọn sàn; gửi `R2` hai lần chỉ tăng bộ đếm một lần; `S6` gửi tới `S7` không đổi thế giới và không chiếm ID của scene hiện hành. Bổ sung ca giới hạn 4 không có lệnh và ca UI nhận không gọi truy vấn để bảo vệ hai cổng loại bỏ sớm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ghép `pageX` với `rect.left` có thể chỉ sai sau khi cuộn trang, dù kiểm tra lúc đầu trông đúng?
2. Buffer kết xuất nét gấp đôi có bắt buộc nhân đôi tọa độ chuột CSS trước khi đổi sang thế giới không? Cần kiểm tra những đơn vị nào?
3. Hai hàm forward/inverse đổi khứ hồi chính xác đã đủ chứng minh phép chọn khớp hình đang thấy chưa? Nêu một bằng chứng độc lập còn thiếu.
4. Khi camera 2D quay, tại sao không thể chỉ trừ vị trí camera rồi bỏ qua góc quay? Phép đổi ngược phải khôi phục những thành phần nào?
5. Tia chọn của camera phối cảnh và trực giao khác nhau ở gốc/hướng như thế nào trong mô hình lý tưởng? Vì sao không nên thay tất cả tia bằng một hướng nhìn chung?
6. Nếu hai frame có cùng kích thước và camera nhưng khác scene hoặc revision, vì sao demo vẫn có thể hủy thao tác đang giữ? Khi nào có thể chọn một chính sách khác?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `pageX` dùng gốc trang, còn `rect.left` dùng gốc viewport; khi cuộn, hai gốc lệch nhau. Dùng `clientX - rect.left` hoặc đổi cả hai về cùng gốc, không cộng độ cuộn tùy tiện.
2. Không, nếu sự kiện và vùng ảnh đều tính bằng CSS pixel. Theo dõi lần lượt CSS pixel, pixel logic và đơn vị thế giới; buffer vật lý phục vụ kết xuất, chỉ tham gia khi hợp đồng renderer yêu cầu chuyển riêng sang tọa độ buffer.
3. Chưa đủ: hai hàm có thể cùng dùng sai dấu Y, gốc hoặc camera và vẫn triệt tiêu nhau. Cần điểm mốc biết trước được tính độc lập, rồi kiểm tra dấu chọn trên ảnh thực, chẳng hạn một landmark lệch tâm khi camera quay.
4. Ảnh đo độ lệch theo các trục của camera chứ không theo trục thế giới cố định. Với quy ước của bài, từ điểm ảnh phải bỏ bố cục và tỷ lệ, đưa về tâm, đảo Y, bỏ mật độ/zoom, rồi quay độ lệch theo góc camera và cộng tâm camera; phép forward làm các bước nghịch đảo theo thứ tự ngược.
5. Trong mô hình phối cảnh lỗ kim, các tia cùng xuất phát từ mắt nhưng đổi hướng theo điểm ảnh. Với trực giao, các tia song song nhưng gốc dịch theo điểm ảnh trên mặt phẳng chiếu. Một hướng nhìn chung chỉ đủ mô tả các tia trực giao khi vẫn giữ đúng từng gốc, không thể dùng cho toàn bộ ảnh phối cảnh.
6. Kích thước bằng nhau không chứng minh dữ liệu thuộc cùng thế giới hay cùng ảnh chụp tương tác. Token scene/revision là hợp đồng nhận dạng, nên demo hủy có chủ đích thay vì đoán rằng thay đổi không đáng kể. Game có thể chốt ảnh lúc nhấn hoặc cập nhật điểm bám khi kéo, nhưng phải định nghĩa và kiểm thử chính sách ấy, không âm thầm trộn frame.

</details>

## Checklist nghiệm thu phép chọn tọa độ

- [ ] Ghi rõ gốc, trục và đơn vị ở từng chặng: client CSS, vùng ảnh, viewport logic, camera và thế giới.
- [ ] Đối chiếu hộp nhận thật với border/padding; nếu có CSS rotate/skew hoặc crop, dùng phép đảo thích hợp thay vì áp dụng nguyên demo.
- [ ] Kiểm thử tâm ảnh và các cạnh theo miền nửa mở; nhấn dải trống trả không có đích, không bị ép thành ô biên.
- [ ] Thay mật độ buffer trong khi giữ nguyên hình học CSS và xác nhận cùng điểm CSS vẫn cho cùng điểm thế giới.
- [ ] Đối chiếu điểm mốc tính tay khi camera dịch, zoom và quay 90°; không chỉ dựa vào phép đổi khứ hồi.
- [ ] Thử thay scene/revision giữa nhấn–thả và xác nhận đúng chính sách đã công bố, không dùng nhầm snapshot.
- [ ] Cho pointer khác thả trước chủ sở hữu; xác nhận không chiếm quyền và không phát lệnh thay chủ.
- [ ] Thử UI nhận, cancel, mất focus và đóng scene; xác nhận thao tác bị hủy không commit lựa chọn.
- [ ] Với 3D, kiểm tra tia suy biến, gần song song, giao phía sau và ngoài khoảng cách; tất cả trả không có đích thay vì số vô hạn.
- [ ] Kiểm tra lớp collider, vật cản gần nhất và luật quyền chọn riêng; hit bị khóa không tự cho phép chọn xuyên nếu hợp đồng cấm.
- [ ] Gửi lại cùng lệnh, gửi lệnh scene cũ, rồi thử trên thiết bị đích; ghi riêng bằng chứng kiểm tra số học, adapter, renderer và luật.

## Ghi nhớ trước khi đưa phép chọn vào game

Một phép screen-to-world đáng tin không bắt đầu từ việc tìm “hàm đổi tọa độ” có tên quen thuộc. Nó bắt đầu từ hợp đồng về **bề mặt đầu vào, vùng ảnh, đơn vị, camera, thời điểm và bề mặt đích**.

Trong 2D, đường ngược thường là bỏ bố cục hiển thị, bỏ tâm/zoom rồi khôi phục phép quay và vị trí camera. Trong 3D, kết quả trung gian thường là tia; cần chọn bề mặt hoặc độ sâu trước khi có điểm. Trong cả hai trường hợp, kết quả hình học chỉ là đầu vào cho luật tương tác, không thay thế kiểm tra quyền và trạng thái.

Để kiểm tra một bản tích hợp, hãy đặt các điểm mốc có tọa độ biết trước, đổi camera/zoom/bố cục, thử dải trống và nhiều pointer, rồi đối chiếu dấu vết thay vì chỉ nhìn dấu chọn “có vẻ ở gần”. Một cơ chế chọn ổn định trên bản dựng cụ thể là bằng chứng có ích cho nguyên mẫu; trải nghiệm của chuột, ngón tay và các công nghệ hỗ trợ vẫn cần được thử trên thiết bị đích.

## Tài liệu tham khảo

- [MDN — MouseEvent.clientX](https://developer.mozilla.org/en-US/docs/Web/API/MouseEvent/clientX): tra gốc tọa độ tương đối viewport, phân biệt với tọa độ trang; dùng cùng hợp đồng cho thuộc tính Y tương ứng.
- [MDN — Element.getBoundingClientRect()](https://developer.mozilla.org/en-US/docs/Web/API/Element/getBoundingClientRect): tra hộp bao, vị trí tương đối viewport và ảnh hưởng của border/padding khi lấy vùng nhận.
- [MDN — PointerEvent](https://developer.mozilla.org/en-US/docs/Web/API/PointerEvent): tra dữ liệu pointer chung cho chuột/bút/cảm ứng, danh tính tiếp xúc và các loại sự kiện; kiểm tra khả năng hỗ trợ phần API sử dụng trên thiết bị đích.
- [Godot Engine — Camera3D](https://docs.godotengine.org/en/stable/classes/class_camera3d.html): tra gốc/hướng tia, chiếu theo độ sâu và unproject; không suy mọi phương thức đều trả cùng loại điểm. Nhánh `stable` có thể thay đổi, nên đối chiếu đúng phiên bản engine của dự án khi tích hợp.
