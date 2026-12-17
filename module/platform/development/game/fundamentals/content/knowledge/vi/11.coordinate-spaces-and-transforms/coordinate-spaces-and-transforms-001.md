# Quản lý vị trí, hướng quay và tỷ lệ đối tượng

> **Trọng tâm bài học:** quản lý vị trí, hướng quay và tỷ lệ như một trạng thái có đơn vị, hệ quy chiếu và chủ sở hữu rõ ràng. **Nguyên tắc cốt lõi:** kiểm tra toàn bộ transform trước khi commit; hình ảnh và hiệu ứng đọc kết quả đã xác nhận, không tự sửa ngược luật di chuyển.

Một xe giao đèn đã đi tới đúng tọa độ nhưng đầu xe quay ngược; đổi kích thước hình vẽ lại làm xe chạy nhanh gấp đôi; kết thúc hiệu ứng nhún thì nhân vật nhỏ dần qua mỗi lần nhặt đồ. Cả ba lỗi đều có thể bắt đầu từ việc coi transform là vài con số để bất kỳ hệ thống nào cũng được sửa.

Bài này xây dựng cách quản lý **vị trí, hướng quay và tỷ lệ** như một trạng thái có ý nghĩa, đơn vị, chủ sở hữu và điều kiện cập nhật. Ta dùng một đối tượng 2D để có thể tính và kiểm thử đầy đủ bằng JavaScript. Các nguyên tắc về hợp đồng dữ liệu và quyền ghi vẫn hữu ích cho game 3D, nhưng một góc 2D không thay thế quaternion hay mô hình vật lý 3D.

## Mục tiêu học tập

- Mô tả vị trí, hướng quay và tỷ lệ bằng đơn vị, hệ trục và điểm gốc cụ thể.
- Phân biệt đặt giá trị tuyệt đối với cập nhật theo độ dời, tốc độ hoặc hệ số.
- Dự đoán kết quả khi co giãn, quay rồi tịnh tiến một điểm trên mô hình 2D.
- Tổ chức một nơi cập nhật transform, tách trạng thái có thẩm quyền khỏi hiệu ứng trình bày.
- Viết và kiểm tra một bộ quản lý transform có dữ liệu hợp lệ, snapshot độc lập và cập nhật nguyên khối.

## 1. Transform cần trả lời ba câu hỏi có ngữ cảnh

Transform cho biết đối tượng được đặt như thế nào trong một không gian. Nó chưa tự trả lời đối tượng là người chơi, một tấm biển hay một collider; các hệ thống khác gán ý nghĩa sử dụng cho nó.

| Đại lượng | Câu hỏi | Ví dụ trong bài | Không được ngầm coi là |
| --- | --- | --- | --- |
| Vị trí `position` | Gốc đối tượng đang ở đâu? | `(2, 1)` mét trong thế giới | Góc trên trái của hình, trừ khi đã chọn đúng gốc đó |
| Hướng quay `rotation` | Các trục của đối tượng hướng thế nào? | `π/2` radian, đầu xe hướng lên | Hướng vận tốc hiện tại |
| Tỷ lệ `scale` | Một đơn vị của mô hình được kéo thành bao nhiêu đơn vị? | `(2, 0.5)` không có đơn vị | Kích thước cuối cùng là `2 × 0.5` mét cho mọi tài nguyên |

Trước khi nhập số vào editor hay gọi API, cần ghi được một hợp đồng ngắn:

```text
Không gian gốc của xe: world, chưa có đối tượng cha.
Đơn vị chiều dài: mét; thời gian: giây.
X dương sang phải; Y dương lên trên.
Góc 0: trục X dương; góc dương quay ngược chiều kim đồng hồ.
Đơn vị góc bên trong: radian.
Gốc mô hình: tâm hình chữ nhật thân xe.
Kích thước mô hình khi scale=(1,1): rộng 1 m, cao 0,5 m.
```

Hệ trục này là quy ước của phòng thử, không phải lời khẳng định mọi engine dùng Y hướng lên. Nếu adapter vẽ lên canvas với Y hướng xuống, adapter phải đổi tọa độ tại ranh giới hiển thị; không sửa lại luật di chuyển chỉ để hình trông đúng.

Trong engine, một số thuộc tính có tên gần nhau nhưng không cùng không gian. Chẳng hạn tài liệu chính thức [Godot Node2D](https://docs.godotengine.org/en/stable/classes/class_node2d.html) phân biệt `position` với `global_position`, và cung cấp cả thuộc tính góc radian lẫn tiện ích theo độ. Vì vậy, thấy hai vector bằng nhau lúc đối tượng chưa có cha không chứng minh chúng sẽ bằng nhau sau khi gắn vào một cấu trúc khác.

### Vị trí đặt gốc không quyết định toàn bộ vùng chiếm chỗ

Một hình rộng 1 m, cao 0,5 m, gốc ở tâm và không quay chiếm khoảng:

```text
X từ position.x - 0,5 đến position.x + 0,5
Y từ position.y - 0,25 đến position.y + 0,25
```

Đặt tâm xe tại `x=8` không có nghĩa toàn bộ thân xe nằm trong khu vực kết thúc ở `x=8`. Nếu scale X bằng 2 thì bề rộng là 2 m; nửa thân xe dài 1 m tính từ tâm. Đây là lý do cần phân biệt **điểm đặt**, **kích thước mô hình**, **tỷ lệ** và **hình học sau biến đổi**.

Điểm neo của giao diện, pivot của sprite và tâm vật lý cũng không mặc nhiên là cùng một điểm. Với nguyên mẫu nhỏ, có thể chọn chúng trùng nhau để giảm phức tạp. Khi chúng khác nhau, phải biểu diễn độ lệch một cách rõ ràng.

## 2. Đặt giá trị và áp dụng thay đổi là hai thao tác khác nhau

### 2.1. Vị trí tuyệt đối và độ dời

`position = (4, 2)` có nghĩa đặt gốc tới một địa điểm. `position += (1, 0)` có nghĩa dịch thêm một đoạn từ địa điểm hiện có. Hai câu này chỉ cho cùng kết quả trong những điều kiện ban đầu cụ thể.

Giả sử xe đang ở `(2, 1)`:

| Yêu cầu | Kết quả |
| --- | --- |
| Đặt vị trí bằng `(1, 0)` | Xe ở `(1, 0)` |
| Cộng độ dời `(1, 0)` | Xe ở `(3, 1)` |
| Đi theo vận tốc `(1, 0)` m/s trong 0,25 s | Xe ở `(2,25; 1)` |

Không cộng một vận tốc trực tiếp vào vị trí rồi hy vọng tốc độ sẽ giống nhau ở mọi tần suất cập nhật. Phép tính có đơn vị đúng là:

```text
độ dời [m] = vận tốc [m/s] × khoảng thời gian được mô phỏng [s]
```

Nếu dùng bộ điều khiển vật lý, cũng không tự nhân `delta` thêm một lần khi API đã nhận vận tốc và tự tích phân. Cần đọc hợp đồng của API đang dùng thay vì áp một công thức cho mọi phương thức.

### 2.2. Góc đặt và lượng quay

Đặt `rotation = π/2` đưa đối tượng về một hướng cụ thể. Cộng `rotation += π/2` quay thêm một phần tư vòng từ hướng hiện tại. Quay với tốc độ `π rad/s` trong `0,25 s` tạo thêm `π/4 rad`, tức 45°.

Hướng đang nhìn và hướng đang đi có thể độc lập. Một xe có thể lùi mà đầu xe không đổi hướng; một nhân vật có thể nhìn về bàn tương tác trong khi bước ngang. Nếu thiết kế cần hai hướng, hãy lưu hoặc suy ra chúng theo hai trách nhiệm riêng, đừng để hàm di chuyển luôn ghi đè hướng nhìn.

Hai góc 0° và 360° mô tả cùng hướng 2D, nhưng hai lịch quay không nhất thiết giống nhau. Một hoạt ảnh bánh xe quay ba vòng cần lưu tiến độ quay hoặc số vòng, không chỉ lưu hướng cuối trong khoảng một vòng. Mẫu của bài **chỉ quản lý hướng hiện tại**, nên chuẩn hóa góc về `[-π, π)`. Không dùng trạng thái này để đo quãng quay tích lũy.

Khi đổi sang hướng đích, phải chọn một chính sách quay. Ví dụ từ 170° tới -170° có thể quay 20° qua biên, không phải bắt buộc quay -340°. Nếu hai hướng cách nhau đúng nửa vòng, cần chốt chiều ưu tiên hoặc bảo toàn hướng quay trước đó. Chính sách này thuộc bộ điều khiển, không tự xuất hiện khi hai số được lưu trong transform.

### 2.3. Tỷ lệ tuyệt đối và hệ số nhân

Với hình gốc rộng 1 m, `scale.x=2` cho bề rộng 2 m. Với hình gốc rộng 3 m, cùng tỷ lệ đó cho bề rộng 6 m. Tỷ lệ bằng 1 giữ kích thước của mô hình đã chọn, không chuẩn hóa mọi tài nguyên về một kích thước chung.

Phải phân biệt:

```text
Đặt scale = (1,2; 1,2): muốn trạng thái cuối là phóng 1,2 lần.
Nhân scale với 1,2: muốn phóng thêm 1,2 lần từ trạng thái hiện có.
```

Nếu mỗi lần mở túi đều nhân 1,2 rồi khi đóng chỉ đặt về `(1,1)`, đối tượng vốn được tác giả đặt scale `(2,2)` sẽ bị mất kích thước gốc. Cách bền vững là giữ `baseScale` và tính trạng thái trình bày từ mốc đó, hoặc lưu và khôi phục đúng transform trước phiên hiệu ứng có chủ sở hữu.

Hiệu ứng nhún theo thời gian nên được đánh giá từ tham số thời gian, không liên tục nhân vào kết quả khung trước:

```text
pulse(t) = 1 + 0,05 × sin(2πt)
visualScale(t) = baseVisualScale × pulse(t)
```

Ở đây `t` đo bằng giây và chu kỳ là một giây. Khi kết thúc hiệu ứng, bỏ lớp hệ số nhún sẽ trở lại đúng mốc. Nếu hai hiệu ứng cùng hoạt động, cần chọn cách kết hợp hoặc ưu tiên, thay vì để cả hai sửa cùng một vector mỗi khung.

## 3. Hướng, tỷ lệ và điểm trên mô hình liên hệ thế nào?

Trong phòng thử, một điểm `(u,v)` được viết trong mô hình thân xe. Ta áp dụng **co giãn trước, quay sau, tịnh tiến cuối**:

```text
sx = u × scale.x
sy = v × scale.y

world.x = position.x + cos(rotation) × sx - sin(rotation) × sy
world.y = position.y + sin(rotation) × sx + cos(rotation) × sy
```

Ví dụ:

```text
Điểm trên mô hình: (0,5; 0)
Scale: (2; 1)
Rotation: 90°
Position: (3; 2)

Sau co giãn: (1; 0)
Sau quay:    (0; 1)
Sau đặt:    (3; 3)
```

Tọa độ `(0,5;0)` có thể là tâm cạnh trước của thân xe, không phải một vị trí trong thế giới. Cộng thẳng nó vào `(3;2)` sẽ bỏ qua cả hướng lẫn tỷ lệ. Ngược lại, lấy vị trí thế giới rồi áp thêm transform của chính xe sẽ biến đổi hai lần.

### Thứ tự không thể đổi tùy ý

Với tỷ lệ không đều, co giãn rồi quay thường khác quay rồi co giãn. Một thanh ngang phóng X gấp đôi rồi quay 90° trở thành thanh dọc dài gấp đôi. Nếu quay trước rồi chỉ phóng X trong hệ cố định, chiều được kéo sẽ khác.

Tài liệu [Godot Transform2D](https://docs.godotengine.org/en/stable/classes/class_transform2d.html) mô tả cả gốc và hai trục cơ sở của biến đổi, không chỉ ba ô nhập số. Điều này quan trọng khi kết hợp nhiều biến đổi: góc quay và scale hiển thị có thể là cách phân rã một biến đổi tổng quát, không phải một bản ghi độc lập luôn tách được theo trực giác.

Ở bài này ta giới hạn đối tượng vào một transform 2D không có skew và chưa có cha. Khi sau này kết hợp cha có scale không đều với con quay khác hướng, biến đổi tổng có thể có shear. Không kết luận rằng cứ cộng vị trí, cộng góc và nhân từng thành phần scale là đủ cho mọi cây phân cấp.

### Độ dài một hướng điều khiển không nên vô tình nhận scale hình vẽ

Giả sử đầu xe là trục local +X. Hướng đơn vị của đầu xe trong thế giới là:

```text
forward = (cos(rotation), sin(rotation))
```

Với yêu cầu xe luôn đi 2 m/s, vận tốc tiến là `forward × 2`. Không cần nhân thêm `scale.x`. Nếu dùng một vector cơ sở đã mang scale mà không chuẩn hóa, đổi kích thước xe có thể làm đổi tốc độ.

Có những thiết kế cố ý gắn kích thước với tốc độ hoặc tầm tương tác. Khi đó phải có tham số luật rõ ràng, chẳng hạn `speedForSize`, và kiểm thử hệ quả ấy. Không để mối quan hệ xuất hiện tình cờ do chọn nhầm phép đổi vector.

## 4. Ai được sửa transform và khi nào?

Một đối tượng có thể đồng thời chịu tác động của điều khiển, vật lý, animation, lưu/khôi phục và hiệu ứng. Vấn đề không nằm ở số hệ thống đọc nó, mà ở việc các hệ thống có đang tranh quyền ghi cùng một dữ kiện hay không.

```mermaid
flowchart TD
    A["Ý định điều khiển hoặc lệnh đặt lại"] --> B["Chủ sở hữu transform"]
    B --> C["Kiểm tra kiểu dữ liệu, đơn vị và miền hợp lệ"]
    C --> D["Tạo toàn bộ trạng thái ứng viên"]
    D --> E["Kiểm tra vùng chiếm chỗ và bất biến"]
    E -->|"Đạt"| F["Commit một trạng thái và revision"]
    E -->|"Không đạt"| G["Giữ nguyên trạng thái, trả lý do"]
    F --> H["Snapshot chỉ đọc cho renderer và hệ thống quan sát"]
    H --> I["Hiệu ứng riêng ở lớp hình ảnh"]
```

### Một chủ sở hữu cho mỗi nguồn sự thật

| Đối tượng | Nơi nên chốt transform có thẩm quyền | Những nơi chỉ nên yêu cầu hoặc đọc |
| --- | --- | --- |
| Xe mô phỏng tự viết, không vật lý engine | Lõi mô phỏng của xe | Input gửi ý định; renderer đọc snapshot |
| Vật thể động do engine vật lý quản lý | Đường cập nhật do cơ chế vật lý hỗ trợ | Hệ gameplay đặt lực/vận tốc/lệnh di chuyển theo API đã chọn |
| Hình trang trí con có hiệu ứng | Hệ trình bày sở hữu transform hình ảnh con | Không dùng độ nhún của hình làm số dư hoặc kết quả va chạm |
| Đối tượng điều khiển từ mạng | Đường áp dụng trạng thái được xác nhận theo thiết kế mạng | Input cục bộ không tùy ý sửa cùng transform mà không có mô hình dự đoán rõ |

Đây là cách phân công cần thiết kế cho dự án, không phải danh sách API bắt buộc. Đặc biệt, không lấy bộ điều khiển tự viết của bài để ghi vị trí của rigid body động ở bất kỳ callback nào. Mẫu không có phản ứng va chạm, trọng lực hay giải tiếp xúc.

### Cập nhật nguyên khối

Nếu một lệnh yêu cầu đồng thời đặt vị trí, góc và tỷ lệ, cần kiểm tra **toàn bộ ứng viên trước khi thay đổi**. Trình tự nguy hiểm là đặt vị trí xong, kiểm tra scale thấy lỗi rồi trả về. Lúc đó người gọi nghĩ lệnh thất bại nhưng đối tượng đã bị dịch chuyển.

Một hợp đồng tốt có thể quy định:

- Dữ liệu sai kiểu, số không hữu hạn hoặc tham số ngoài miền API: từ chối trước khi commit.
- Dữ liệu hợp lệ nhưng toàn bộ thân xe không nằm trong khu vực cho phép: trả kết quả bị từ chối, giữ nguyên revision.
- Ứng viên hợp lệ và thực sự khác trạng thái cũ: commit một lần và tăng revision.
- Snapshot trao ra không chứa tham chiếu mutable tới trạng thái nội bộ.

`revision` là số phiên bản trạng thái trong phòng thử, không phải số khung hình. Renderer có thể đọc lại nhiều lần mà không làm nó tăng. Nếu cần phát lại lịch sử, phải lưu thêm lệnh và thời gian, không suy ra lịch sử chỉ từ revision cuối.

### Đặt lại và dịch chuyển tức thời cần được gọi đúng tên

Đặt lại về điểm xuất phát không phải là vận tốc cực lớn trong một khung. Teleport có thể cần cập nhật thêm trạng thái vật lý, cặp snapshot nội suy, vùng kích hoạt hoặc dữ liệu mạng. Mẫu chỉ quản lý hình học nên `reset()` phục hồi transform ban đầu; nó không tuyên bố đã xử lý các hệ thống đó.

Trong một game có nội suy, nếu snapshot cũ vẫn ở đầu bản đồ còn snapshot mới đã ở điểm reset, renderer có thể tạo ra một chuyển động xuyên bản đồ không mong muốn. Cần đánh dấu sự kiện thay đổi tức thời hoặc khởi tạo lại cả hai mốc trình bày theo chính sách của hệ thống.

## 5. Ví dụ hoàn chỉnh: quản lý thân xe trong “Sân giao đèn”

### 5.1. Đề bài và sản phẩm

Ta cần một mô hình có thể chạy trong Node.js, nhận lệnh di chuyển và quay, cho phép đổi tỷ lệ thân xe, đồng thời không để phần hình học của nó vượt khỏi sân.

Quy tắc của ví dụ:

- Sân là hình chữ nhật thế giới `-8 ≤ x ≤ 8`, `-5 ≤ y ≤ 5` mét.
- Mô hình thân xe có bốn góc `(±0,5; ±0,25)` mét khi scale bằng 1.
- Scale theo mỗi trục phải nằm trong `[0,25; 4]`. Mẫu này không cho phản chiếu hoặc scale bằng 0.
- Input di chuyển là vector local trong `[-1,1]²`; độ dài vượt 1 được giới hạn còn 1 để không đi chéo nhanh hơn.
- Tốc độ tối đa là 2 m/s và không đổi khi thay scale.
- Input `turn` nằm trong `[-1,1]`, tốc độ quay tối đa `π rad/s`.
- Trong một bước: quay trước, sau đó đổi độ dời local sang world bằng hướng mới. Đây là quy tắc của mẫu, không phải cách tích phân duy nhất.
- `dt` hợp lệ từ 0 tới 0,25 giây. Bước dài hơn bị từ chối, không tự chia hoặc âm thầm bỏ thời gian.
- Nếu một góc thân xe vượt sân, **cả bước** bị từ chối. Mẫu không trượt dọc tường và không tìm vị trí tiếp xúc.

Đầu ra là transform đã xác nhận, revision, bốn góc thế giới và lý do nếu ứng viên không được chấp nhận. Các mốc, kích thước và giới hạn trên là dữ liệu tự đặt để dạy học.

### 5.2. Mã chạy được

Lưu toàn bộ khối sau thành `transform-yard.cjs` trên máy thực hành và chạy `node transform-yard.cjs`. Chỉ cần Node.js có `node:assert/strict`, không cần tải thư viện. Mã không ghi tệp, truy cập mạng hoặc mở cửa sổ.

```javascript
"use strict";
const assert = require("node:assert/strict");

const TAU = 2 * Math.PI;
const EPS = 1e-9; // Chỉ dùng cho kiểm tra biên và đối chiếu số học.
const BOUNDS = Object.freeze({ minX: -8, maxX: 8, minY: -5, maxY: 5 });
const MODEL = Object.freeze([
  Object.freeze({ x: -0.5, y: -0.25 }),
  Object.freeze({ x: 0.5, y: -0.25 }),
  Object.freeze({ x: 0.5, y: 0.25 }),
  Object.freeze({ x: -0.5, y: 0.25 })
]);

function keys(value, names, label) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError(`${label}: cần một object`);
  }
  const got = Object.keys(value).sort();
  const want = [...names].sort();
  if (got.length !== want.length || got.some((key, i) => key !== want[i])) {
    throw new TypeError(`${label}: cần đúng các field ${want.join(", ")}`);
  }
}

function finite(value, label) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new TypeError(`${label}: cần số hữu hạn`);
  }
  return value;
}

function bounded(value, min, max, label) {
  finite(value, label);
  if (value < min || value > max) throw new RangeError(`${label}: ngoài miền`);
  return value;
}

function wrapAngle(radians) {
  bounded(radians, -1e6, 1e6, "rotation");
  const r = ((radians + Math.PI) % TAU + TAU) % TAU - Math.PI;
  return Object.is(r, -0) ? 0 : r;
}

function copyPose(pose) {
  return {
    position: { ...pose.position },
    rotation: pose.rotation,
    scale: { ...pose.scale }
  };
}

function readPose(value) {
  keys(value, ["position", "rotation", "scale"], "pose");
  keys(value.position, ["x", "y"], "position");
  keys(value.scale, ["x", "y"], "scale");
  return {
    position: {
      x: bounded(value.position.x, -1000, 1000, "position.x"),
      y: bounded(value.position.y, -1000, 1000, "position.y")
    },
    rotation: wrapAngle(value.rotation),
    scale: {
      x: bounded(value.scale.x, 0.25, 4, "scale.x"),
      y: bounded(value.scale.y, 0.25, 4, "scale.y")
    }
  };
}

function worldPoint(pose, modelPoint) {
  const x = modelPoint.x * pose.scale.x;
  const y = modelPoint.y * pose.scale.y;
  const c = Math.cos(pose.rotation);
  const s = Math.sin(pose.rotation);
  return {
    x: pose.position.x + c * x - s * y,
    y: pose.position.y + s * x + c * y
  };
}

function corners(pose) {
  return MODEL.map(point => worldPoint(pose, point));
}

function fits(pose) {
  return corners(pose).every(point =>
    point.x >= BOUNDS.minX - EPS && point.x <= BOUNDS.maxX + EPS &&
    point.y >= BOUNDS.minY - EPS && point.y <= BOUNDS.maxY + EPS
  );
}

function samePose(a, b) {
  return a.position.x === b.position.x && a.position.y === b.position.y &&
    a.rotation === b.rotation && a.scale.x === b.scale.x && a.scale.y === b.scale.y;
}

function freezeSnapshot(pose, revision) {
  const result = copyPose(pose);
  Object.freeze(result.position);
  Object.freeze(result.scale);
  return Object.freeze({ revision, pose: Object.freeze(result) });
}

class TransformBody {
  #pose;
  #initial;
  #revision = 0;

  constructor(initial) {
    const candidate = readPose(initial);
    if (!fits(candidate)) throw new RangeError("Transform ban đầu vượt sân");
    this.#pose = candidate;
    this.#initial = copyPose(candidate);
  }

  snapshot() {
    return freezeSnapshot(this.#pose, this.#revision);
  }

  geometry() {
    return Object.freeze(corners(this.#pose).map(Object.freeze));
  }

  #commit(raw) {
    const candidate = readPose(raw);
    if (!fits(candidate)) {
      return Object.freeze({ ok: false, reason: "OUTSIDE_BOUNDS", snapshot: this.snapshot() });
    }
    if (samePose(candidate, this.#pose)) {
      return Object.freeze({ ok: true, changed: false, snapshot: this.snapshot() });
    }
    if (this.#revision === Number.MAX_SAFE_INTEGER) {
      throw new RangeError("Revision đã hết miền số nguyên an toàn");
    }
    this.#pose = candidate;
    this.#revision += 1;
    return Object.freeze({ ok: true, changed: true, snapshot: this.snapshot() });
  }

  setTransform(next) {
    return this.#commit(next);
  }

  setScale(x, y) {
    return this.#commit({ ...copyPose(this.#pose), scale: { x, y } });
  }

  advance(dt, input) {
    bounded(dt, 0, 0.25, "dt");
    keys(input, ["moveX", "moveY", "turn"], "input");
    const x = bounded(input.moveX, -1, 1, "moveX");
    const y = bounded(input.moveY, -1, 1, "moveY");
    const turn = bounded(input.turn, -1, 1, "turn");
    const divisor = Math.max(1, Math.hypot(x, y));
    const localX = x / divisor;
    const localY = y / divisor;
    const rotation = wrapAngle(this.#pose.rotation + turn * Math.PI * dt);
    const c = Math.cos(rotation);
    const s = Math.sin(rotation);
    const distance = 2 * dt;
    const next = copyPose(this.#pose);
    next.rotation = rotation;
    next.position.x += (c * localX - s * localY) * distance;
    next.position.y += (s * localX + c * localY) * distance;
    return this.#commit(next);
  }

  reset() {
    return this.#commit(this.#initial);
  }
}

function near(actual, expected) {
  assert.ok(Math.abs(actual - expected) <= EPS, `${actual} khác ${expected}`);
}

function show(label, body) {
  const { revision, pose } = body.snapshot();
  console.log(label, JSON.stringify({
    revision,
    x: Number(pose.position.x.toFixed(3)),
    y: Number(pose.position.y.toFixed(3)),
    degrees: Number((pose.rotation * 180 / Math.PI).toFixed(3)),
    scale: pose.scale
  }));
}

const input = (moveX, moveY, turn) => ({ moveX, moveY, turn });
const initial = {
  position: { x: 0, y: 0 },
  rotation: 0,
  scale: { x: 1.5, y: 1 }
};
const body = new TransformBody(initial);
initial.position.x = 999; // Không được thay đổi trạng thái đã nhận.
near(body.snapshot().pose.position.x, 0);
show("Bắt đầu", body);

assert.equal(body.advance(0.25, input(1, 0, 0)).ok, true);
show("Tiến 0,25 s", body);
assert.equal(body.advance(0.25, input(0, 0, 1)).ok, true);
show("Quay tại chỗ", body);
assert.equal(body.advance(0.25, input(1, 0, 1)).ok, true);
show("Quay rồi tiến", body);
near(body.snapshot().pose.position.x, 0.5);
near(body.snapshot().pose.position.y, 0.5);
near(body.snapshot().pose.rotation, Math.PI / 2);

assert.equal(body.setScale(2, 0.5).ok, true);
const beforeMove = body.snapshot();
body.advance(0.25, input(1, 0, 0));
const afterMove = body.snapshot();
near(Math.hypot(
  afterMove.pose.position.x - beforeMove.pose.position.x,
  afterMove.pose.position.y - beforeMove.pose.position.y
), 0.5); // Scale mới không làm đổi tốc độ.

const beforeReject = body.snapshot();
const rejected = body.setTransform({
  position: { x: 7.9, y: 0 }, rotation: 0, scale: { x: 1, y: 1 }
});
assert.equal(rejected.ok, false);
assert.equal(rejected.reason, "OUTSIDE_BOUNDS");
assert.deepEqual(body.snapshot(), beforeReject);
assert.throws(() => body.setScale(0, 1), RangeError);
assert.throws(() => body.advance(0.5, input(1, 0, 0)), RangeError);
assert.throws(() => body.advance(0.1, input(NaN, 0, 0)), TypeError);
assert.deepEqual(body.snapshot(), beforeReject);

const saved = body.snapshot();
assert.throws(() => { saved.pose.position.x = 20; }, TypeError);
assert.deepEqual(body.snapshot(), saved);
body.reset();
near(body.snapshot().pose.position.x, 0);
near(body.snapshot().pose.position.y, 0);
near(body.snapshot().pose.scale.x, 1.5);
near(body.snapshot().pose.scale.y, 1);
show("Reset về mốc", body);
console.log("PASS: transform, vùng chiếm chỗ và cập nhật nguyên khối");
```

### 5.3. Dấu vết cần quan sát

Ba bước đầu có thể đối chiếu không cần renderer:

| Mốc | Vị trí | Góc | Scale | Revision |
| --- | --- | --- | --- | --- |
| Khởi tạo | `(0;0)` | 0° | `(1,5;1)` | 0 |
| Tiến 0,25 s | `(0,5;0)` | 0° | `(1,5;1)` | 1 |
| Quay tại chỗ 0,25 s | `(0,5;0)` | 45° | `(1,5;1)` | 2 |
| Quay rồi tiến 0,25 s | `(0,5;0,5)` | 90° | `(1,5;1)` | 3 |

Sau đổi scale và thêm một bước tiến, reset đưa pose về `(0;0)`, góc 0 và scale `(1,5;1)`. Revision không trở về 0: reset cũng là một thay đổi được commit, nên mẫu kết thúc tại revision 6. Điều này giúp phân biệt **phục hồi dữ liệu pose** với **tua lại lịch sử phiên bản**.

Khi thử đặt tâm ở `x=7,9` với scale `(1,1)` và góc 0, góc phải của thân ở `x=8,4`, vượt sân. Lệnh bị từ chối dù tâm vẫn ở trong sân. Kiểm thử so sánh toàn bộ snapshot để bắt cả lỗi thay vị trí một phần hoặc tăng revision khi thất bại.

### 5.4. Vì sao chọn thiết kế này?

1. **Lưu pose theo một hợp đồng thống nhất.** Radian dùng bên trong; độ chỉ xuất hiện khi báo cáo. Người dùng API không phải đoán một con số góc mang đơn vị gì.
2. **Giới hạn biên theo hình học đã biến đổi.** Kiểm tra bốn góc đủ cho hình chữ nhật lồi nằm trong một sân hình chữ nhật lồi của mẫu. Không suy rộng phép kiểm tra này thành phát hiện mọi va chạm giữa hình bất kỳ.
3. **Tốc độ độc lập với scale.** Độ dời dùng vector chỉ quay, không dùng tọa độ đỉnh đã co giãn. Đổi kích thước là thay đổi hình học có chủ đích, không tự thay tham số động học.
4. **Commit sau khi kiểm tra.** Vị trí, góc và scale được nhận cùng nhau; thất bại không để lại một transform nửa mới nửa cũ.
5. **Snapshot không trao quyền sửa.** Người quan sát nhận bản sao đóng băng; thay đổi object đầu vào hoặc giữ một snapshot cũ không thể điều khiển trạng thái nội bộ.

### 5.5. Các biên và giới hạn cần biết

- `dt=0` với trạng thái không đổi là một lệnh hợp lệ nhưng không tăng revision. Đầu vào sai vẫn bị báo lỗi dù `dt=0`; mẫu không giấu lỗi cấu hình trong khung tạm dừng.
- Scale 0 làm biến đổi suy biến, scale âm tạo phản chiếu; mẫu chủ động không hỗ trợ cả hai. Không kết luận engine nói chung cấm scale âm. Nếu muốn lật sprite, có thể dùng chức năng lật hình hoặc một transform hình ảnh riêng theo hợp đồng của engine.
- Khi gần góc sân, một bước vừa quay vừa đi có thể bị từ chối toàn bộ vì một góc thân vượt biên. Nếu muốn “đi không được nhưng vẫn quay”, phải tách hai giao dịch hoặc thiết kế bộ giải khác rồi kiểm thử lại.
- Mẫu chỉ kiểm tra hình tại trạng thái cuối bước. Nó không kiểm tra quỹ đạo quét giữa hai pose và không phát hiện một vật cản bên trong sân. Không dùng nó như bộ vật lý liên tục.
- Miền vị trí ±1000, góc đầu vào ±1.000.000 rad và EPS đều là giới hạn của phòng thử. Trong dự án thật cần chọn theo kích thước thế giới và yêu cầu độ chính xác.
- Mẫu chưa có parent, shear, animation engine hoặc rigid body. Nó cung cấp hợp đồng để nối những hệ đó về sau, không thay thế chúng.

## 6. Đưa cách quản lý này vào game 2D và 3D

### Mô hình gốc và hình ảnh con

Một cách bố trí thường hữu ích cho nhân vật là tách điểm đặt gameplay khỏi hình trang trí:

```text
ActorRoot       : vị trí và hướng được mô phỏng xác nhận
  Visual       : offset hình vẽ, bù hướng tài nguyên, nhún hoặc lật hình
  Marker       : vị trí gắn nhãn hoặc điểm xuất phát hiệu ứng
```

Đây là sơ đồ trách nhiệm, không phải yêu cầu mọi engine phải có đúng các node này. Nếu hình ảnh gốc nhìn theo +Y nhưng luật quy định forward +X, adapter có thể bù một góc cố định ở `Visual`. Không cần thay nghĩa forward của toàn bộ lõi luật để sửa một tài nguyên.

Khi hiệu ứng chỉ nhằm nhấn mạnh nhận đèn, có thể thay scale của `Visual` nhưng giữ kích thước tương tác ở `ActorRoot`. Người chơi vẫn cần được trình bày đủ rõ rằng collider không thay đổi. Ngược lại, một cơ chế thật sự làm nhân vật lớn lên phải cập nhật hình học gameplay và các điều kiện liên quan, chứ không chỉ phóng sprite.

### Scale không đều, âm hoặc gần 0

| Trường hợp | Điều cần quyết định |
| --- | --- |
| Scale đều `(k,k,k)` | Kích thước, khoảng cách gắn kèm và các thành phần nào cần đổi theo? |
| Scale không đều | Hình/collider/normal hoặc con quay khác hướng có còn đáp ứng hợp đồng? |
| Scale âm | Chỉ lật hình hay thay đổi cả hướng cơ sở, winding hoặc nội dung con? |
| Scale bằng hoặc gần 0 | Có còn cần phép nghịch đảo, chọn bằng chuột, tính normal hoặc vật lý không? |

Không sửa hướng nhìn bằng cách lấy dấu scale tùy tiện. Với biến đổi tổng quát, các cách phân rã góc và scale có thể khác nhau nhưng cùng tạo một ma trận. Hãy dùng forward do mô hình điều khiển quy định hoặc API đã chọn, rồi kiểm tra với tài nguyên thật.

### Trong 3D

Một vị trí thường cần ba thành phần. Một scale cũng có thể theo ba trục. Hướng quay là tư thế trong không gian, không thể chỉ thay góc 2D bằng ba phép cộng ngẫu nhiên mà bỏ qua thứ tự và local/world.

Tài liệu [Unity 6.0 về Transform](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/gameobject-fundamentals/class-transform) giới thiệu ba nhóm thuộc tính và quan hệ cha; khi viết adapter cần chọn rõ thuộc tính tương đối hay thế giới. Inspector hiển thị thuận tiện cho người chỉnh sửa không đồng nghĩa đó là biểu diễn tốt nhất cho mọi thuật toán quay.

Để quản lý nhất quán:

- Chốt một biểu diễn tư thế có thẩm quyền; chuyển sang Euler để trình bày hoặc nhập liệu khi cần.
- Không để hai script thay hai cách biểu diễn khác nhau trong cùng nhịp mà không có thứ tự sở hữu.
- Giữ góc quay tích lũy riêng nếu cần biểu diễn bánh xe quay nhiều vòng.
- Xác định đổi parent sẽ giữ pose local hay pose world; hai lựa chọn tạo kết quả khác nhau.
- Kiểm tra reset, đổi scale, animation và các đối tượng con ở tư thế không phải đồng nhất, thay vì chỉ thử tại gốc với góc 0.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao xảy ra hoặc gây hại | Cách sửa cụ thể |
| --- | --- | --- |
| Xe phóng to thì chạy nhanh hơn | Độ dời lấy từ vector cơ sở có mang scale | Dùng hướng quay đã chuẩn hóa cho vận tốc; kiểm tra cùng lệnh ở scale 0,5 và 2 |
| Mở/đóng hiệu ứng nhiều lần làm nhân vật nhỏ dần | Mỗi hiệu ứng nhân thêm vào kết quả hiện có hoặc trả về scale `(1,1)` sai mốc | Giữ base scale hoặc ownership của lớp hiệu ứng; tính từ thời gian tuyệt đối |
| Đặt xoay 90 nhưng đối tượng quay nhiều vòng | Nhầm độ với radian | Đặt tên `rotationRadians`, dùng hàm đổi ở ranh giới nhập/xuất |
| Lệnh báo lỗi nhưng xe đã dịch chuyển | Cập nhật từng field trước khi kiểm tra toàn bộ | Tạo ứng viên, kiểm tra hết rồi commit một lần; so sánh cả revision khi test thất bại |
| Tâm ở trong sân nhưng nửa thân vượt ngoài | Chỉ kiểm tra `position` | Kiểm tra hình học sau scale và rotation, hoặc dùng bộ collider phù hợp |
| Hình vừa quay đúng lại bị giật về | Input, animation và vật lý cùng ghi transform | Chốt chủ sở hữu, đặt ý định qua API của chủ sở hữu, tách hình trình bày nếu cần |
| Reset tạo vệt chạy xuyên màn | Cặp snapshot nội suy vẫn nối từ pose cũ tới pose mới | Đánh dấu teleport/reset và khởi tạo lại mốc trình bày theo chính sách |

Không khắc phục bằng cách thêm một dòng gán cuối khung để “ép cho đúng”. Dòng đó chỉ che thứ tự ghi; lỗi có thể trở lại khi đổi callback, FPS hoặc cấu trúc cha–con.

## Bài thực hành

### Bài 1. Đối chiếu một điểm trên mô hình

Một xe có `position=(4;-1)`, góc 90°, `scale=(2;0,5)`. Điểm gắn nhãn trên mô hình là `(0,5;0,5)` mét. Dùng đúng quy ước X phải, Y lên và thứ tự co giãn → quay → tịnh tiến của bài.

Hãy tính tọa độ sau từng bước và tọa độ world cuối. Nêu vì sao cộng trực tiếp `(0,5;0,5)` vào vị trí xe không cho cùng kết quả. Đầu ra là bảng ba bước và một câu giải thích.

### Bài 2. Thay đổi và nguyên khối

Tạo `TransformBody` ở `position=(0;0)`, góc 0, scale `(1;1)`. Thực hiện lần lượt:

1. `advance(0.25, { moveX: 1, moveY: 0, turn: 0 })`.
2. `setScale(2, 1)`.
3. `advance(0.25, { moveX: 1, moveY: 1, turn: 0 })`.
4. Đặt toàn bộ pose bằng `position=(7,4;0)`, góc 0, scale `(2;1)`.
5. Gọi `setScale(0, 1)` trong một khối bắt lỗi.

Lập bảng kết quả vị trí, scale, revision và trạng thái chấp nhận/bị từ chối/báo lỗi. Tính độ dài bước chéo. Chỉ ra những dòng cần kiểm tra “snapshot không đổi” và lý do.

### Bài 3. Tách hiệu ứng khỏi luật di chuyển

Một thân xe logic có base scale `(1,5;0,75)`, tốc độ 2 m/s. Hình ảnh con sử dụng `pulse(t)=1+0,1sin(2πt)` với t tính bằng giây, nhưng collider và tốc độ không chịu pulse. Đội ngũ đang nhân trực tiếp pulse vào scale hiện tại ở mỗi khung.

Hãy viết giả mã thay thế dùng base scale, tính visual scale tại `t=0`, `0,25`, `0,5` và `0,75` giây. Tính quãng đường sau 0,5 giây đi thẳng nếu không bị chặn. Đề xuất ba phép kiểm tra cho chơi lại hiệu ứng, thay base scale và hủy hiệu ứng giữa chừng. Đầu ra cần phân biệt rõ dữ liệu logic và dữ liệu hiển thị.

### Bài 4. Biên hình học và snapshot đến muộn sau đặt lại

Dùng đúng `TransformBody` của mẫu, tạo một instance mới với `position=(6,75;0)`, góc 0, scale `(2;1)`; renderer ban đầu giữ snapshot revision 0. Mọi bản tin sau đây đều thuộc **cùng instance**, không có parent. Renderer chỉ nhận snapshot có revision lớn hơn bản nó đang giữ; một reset được ứng dụng đánh dấu là dịch chuyển tức thời.

Thực hiện theo thứ tự; sau mỗi lệnh thành công, gửi snapshot mới tới renderer ngay:

1. `advance(0.25, { moveX: 1, moveY: 0, turn: 0 })`.
2. `setScale(1, 1)`; lưu thêm một bản snapshot revision mới để gửi trễ.
3. Lặp lệnh tiến ở bước 1.
4. Lặp lệnh tiến ở bước 1 thêm lần nữa.
5. `setTransform({ position: { x: 1, y: 1 }, rotation: Math.PI / 2, scale: { x: 1, y: 1 } })`.
6. Bản snapshot đã lưu ở bước 2 mới tới renderer.
7. `reset()`, kèm cờ dịch chuyển tức thời của ứng dụng.
8. `reset()` lần nữa, không có lệnh khác xen vào.

Lập bảng chấp nhận/từ chối/không đổi, pose và revision mô phỏng, revision renderer sau từng bước. Tính tọa độ world của điểm mô hình `(0,5;0,25)` tại bước 5 và sau bước 7. Viết giả mã tiếp nhận snapshot để loại bản đến muộn và tránh nội suy xuyên sân khi reset. Nêu vì sao revision không được dùng để so sánh giữa hai instance được tạo riêng. Cuối cùng, đề xuất bốn ca hồi quy cho hợp đồng này.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sau scale, điểm thành `(1;0,25)`. Quay 90° ngược chiều kim đồng hồ cho `(-0,25;1)`. Cộng vị trí xe thành `(3,75;0)`. Cộng trực tiếp điểm mô hình chỉ cho `(4,5;-0,5)`, bỏ qua việc trục mô hình đã đổi độ dài và đổi hướng.

| Bước | Tọa độ |
| --- | --- |
| Co giãn | `(1;0,25)` |
| Quay quanh gốc mô hình | `(-0,25;1)` |
| Tịnh tiến vào thế giới | `(3,75;0)` |

**Bài 2.** Gọi `a=0,5/√2`, xấp xỉ `0,353553`. Bước 3 dùng vector đã giới hạn độ dài nên thêm `(a;a)`, không thêm `(0,5;0,5)`.

| Dòng | Kết quả | Vị trí | Scale | Revision |
| --- | --- | --- | --- | --- |
| Khởi tạo | Hợp lệ | `(0;0)` | `(1;1)` | 0 |
| 1 | Chấp nhận | `(0,5;0)` | `(1;1)` | 1 |
| 2 | Chấp nhận | `(0,5;0)` | `(2;1)` | 2 |
| 3 | Chấp nhận | `(0,5+a;a)` | `(2;1)` | 3 |
| 4 | `OUTSIDE_BOUNDS` | Không đổi từ dòng 3 | `(2;1)` | 3 |
| 5 | Ném `RangeError` | Không đổi từ dòng 3 | `(2;1)` | 3 |

Độ dài bước chéo là `√(a²+a²)=0,5 m`, đúng tốc độ 2 m/s trong 0,25 s. Ở dòng 4, nửa bề rộng là 1 m nên mép phải ứng viên ở `8,4 m`. Dòng 4 phải giữ nguyên cả pose lẫn revision; dòng 5 cũng vậy vì tham số sai không được commit một phần.

**Bài 3.** Giả mã của renderer có thể là:

```text
base = baseVisualScale của cấu hình đang có hiệu lực
nếu hiệu ứng còn hoạt động:
    factor = 1 + 0,1 × sin(2π × elapsedSeconds)
ngược lại:
    factor = 1
visual.scale = base × factor
không ghi visual.scale ngược về transform logic
```

| t | Factor | Visual scale |
| --- | --- | --- |
| 0 | 1 | `(1,5;0,75)` |
| 0,25 | 1,1 | `(1,65;0,825)` |
| 0,5 | 1 | `(1,5;0,75)` |
| 0,75 | 0,9 | `(1,35;0,675)` |

Quãng đường logic là `2×0,5=1 m`. Pulse không thay đổi tốc độ hay collider. Ba kiểm tra hữu ích: chạy nhiều phiên pulse vẫn trở lại đúng base; đổi base thành `(2;1)` rồi bắt đầu phiên mới phải nhún quanh mốc mới; hủy ở t=0,25 phải bỏ lớp pulse về đúng base theo chính sách ngay lập tức, không nhân tiếp hoặc reset về `(1;1)`. Nếu có nhiều hiệu ứng, phải thử cả trường hợp một hiệu ứng kết thúc trong khi hiệu ứng khác vẫn còn.

**Bài 4.** Thân ban đầu chiếm X từ 5,75 tới 7,75 m nên hợp lệ. Bước tiến 0,5 m đầu tiên sẽ đưa mép phải tới 8,25 m nên phải bị từ chối **cả bước**. Thu nhỏ trước rồi đi là một chuỗi lệnh khác, không phải tự động xử lý thay người gọi.

| Bước | Kết quả | Vị trí | Góc | Scale | Revision mô phỏng | Revision renderer |
| --- | --- | --- | --- | --- | --- | --- |
| Khởi tạo | Hợp lệ | `(6,75;0)` | 0° | `(2;1)` | 0 | 0 |
| 1 | `OUTSIDE_BOUNDS` | `(6,75;0)` | 0° | `(2;1)` | 0 | 0 |
| 2 | Chấp nhận | `(6,75;0)` | 0° | `(1;1)` | 1 | 1 |
| 3 | Chấp nhận | `(7,25;0)` | 0° | `(1;1)` | 2 | 2 |
| 4 | `OUTSIDE_BOUNDS` | `(7,25;0)` | 0° | `(1;1)` | 2 | 2 |
| 5 | Chấp nhận | `(1;1)` | 90° | `(1;1)` | 3 | 3 |
| 6 | Renderer bỏ bản cũ | `(1;1)` | 90° | `(1;1)` | 3 | 3 |
| 7 | Chấp nhận reset | `(6,75;0)` | 0° | `(2;1)` | 4 | 4 |
| 8 | Hợp lệ, `changed=false` | `(6,75;0)` | 0° | `(2;1)` | 4 | 4 |

Tại bước 5, điểm mô hình không đổi sau scale, quay thành `(-0,25;0,5)`, rồi tịnh tiến thành `(0,75;1,5)`. Sau reset, scale tạo điểm `(1;0,25)`, không quay, cộng vị trí ban đầu thành `(7,75;0,25)`. Khôi phục đúng scale ban đầu không phải đặt scale về `(1;1)`.

Một ranh giới nhận snapshot có thể được đặc tả như sau; cờ discontinuity thuộc bản tin của ứng dụng, không phải thuộc tính mặc nhiên có sẵn trong `TransformBody`:

```text
receive(instanceId, snapshot, discontinuity):
    nếu instanceId khác activeInstanceId: bỏ bản tin
    nếu snapshot.revision <= current.revision: bỏ bản tin
    nếu discontinuity:
        previous = snapshot
        current = snapshot
    ngược lại:
        previous = current
        current = snapshot
    renderer chỉ đọc previous/current
    không ghi pose nội suy ngược vào TransformBody
```

Renderer nhận revision 1 tại bước 6 sau khi đã giữ revision 3, nên bỏ nó. Khi reset được nhận, đặt cả hai mốc về revision 4 sẽ không vẽ trung gian từ `(1;1)` sang `(6,75;0)`. Đây là chính sách trình bày cho bài tập; lõi hiện tại không tự gửi bản tin, cờ hoặc thực hiện nội suy.

Revision chỉ có thứ tự trong đời một instance. Hai `TransformBody` đều có thể bắt đầu ở revision 0; tạo lại đối tượng cần một định danh instance mới và khởi tạo lại bộ nhận, không chọn snapshot bằng revision lớn nhất của mọi đối tượng.

Bốn ca hồi quy: (1) bước 1/4 thất bại giữ nguyên cả pose và revision; (2) nhận lại revision bằng hoặc nhỏ hơn hiện tại không tua lùi hình; (3) reset khôi phục đúng scale ban đầu và bỏ cầu nội suy; (4) bản tin của instance cũ bị loại dù revision của nó lớn hơn instance mới. Với bước 8, kiểm tra thêm không phát một sự kiện “đã đổi transform” chỉ vì `ok=true`: cần xét `changed`.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `scale=(1;1)` không có nghĩa mọi sprite đều rộng 1 m và cao 1 m?
2. Lưu hướng trong `[-π;π)` có đủ để phát lại bánh xe đã quay ba vòng không? Thiếu dữ kiện gì?
3. Khi nhân vật cần chạy 2 m/s độc lập với kích thước hình vẽ, có thể lấy thẳng một trục cơ sở đang mang scale làm vận tốc không? Vì sao?
4. Vì sao kiểm tra tâm trong sân chưa đủ ngay cả khi đối tượng không có collider của engine?
5. Dữ liệu sai, ứng viên hợp lệ nhưng vượt sân và lệnh hợp lệ không làm đổi pose khác nhau thế nào về kết quả và revision?
6. Reset pose và reset lịch sử phiên bản khác nhau thế nào? Vì sao snapshot đóng băng vẫn có thể quá cũ để renderer sử dụng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Scale là hệ số không đơn vị áp lên kích thước mô hình đã chọn. Mô hình rộng 3 m vẫn rộng 3 m khi scale X bằng 1; cần biết kích thước và gốc tài nguyên trước khi tính vùng chiếm chỗ.
2. Không. Khoảng chuẩn hóa chỉ giữ hướng cuối; 0 vòng và 3 vòng có thể cho cùng góc. Cần lưu góc tích lũy, số vòng hoặc lịch chuyển động riêng để phát lại chủ đích nhiều vòng.
3. Không nên dùng trực tiếp nếu độ dài trục thay đổi theo scale. Hướng chỉ quay như `(cos θ;sin θ)` có độ dài 1 trong hợp đồng 2D của bài, rồi nhân tốc độ 2 m/s; nếu dùng phép đổi tổng quát phải chọn đúng quy tắc bỏ scale và xử lý suy biến.
4. Tâm chỉ là điểm đặt gốc; phần hình học còn kéo dài quanh nó và đổi theo scale/góc. Với hình chữ nhật của mẫu, phải kiểm tra bốn góc world sau biến đổi; công thức đó không tự kiểm tra vật cản hoặc quỹ đạo quét.
5. Mẫu ném lỗi khi sai hợp đồng API; trả `ok=false`/`OUTSIDE_BOUNDS` khi dữ liệu đúng miền nhưng hình vượt sân; trả `ok=true, changed=false` cho pose không đổi. Cả ba không commit trạng thái mới nên revision không tăng; `ok=true` riêng lẻ chưa chứng minh có thay đổi.
6. `reset()` của mẫu commit pose khởi tạo như một thay đổi mới nên revision tiếp tục tăng nếu pose đang khác, không quay về 0. Đóng băng chỉ ngăn sửa dữ liệu; nó không chứng minh dữ liệu còn mới hoặc thuộc đúng instance, nên renderer vẫn cần kiểm tra định danh, revision và dấu dịch chuyển tức thời.

</details>

## Checklist nghiệm thu transform

- [ ] Ghi rõ không gian, gốc, chiều trục, đơn vị chiều dài và đơn vị góc của pose.
- [ ] Phân biệt đặt tuyệt đối, cộng độ dời và tích phân vận tốc bằng một ca số cụ thể.
- [ ] Kiểm tra thứ tự co giãn → quay → tịnh tiến bằng điểm không nằm tại gốc mô hình.
- [ ] Xác nhận đổi scale không vô tình đổi tốc độ hoặc hướng điều khiển đã quy định.
- [ ] Chỉ rõ một chủ sở hữu commit transform có thẩm quyền; hiệu ứng không ghi ngược về lõi.
- [ ] Từ chối số không hữu hạn, sai field và scale ngoài miền mà không sửa trạng thái một phần.
- [ ] Kiểm tra toàn bộ vùng chiếm chỗ sau quay/scale, không chỉ vị trí tâm.
- [ ] So sánh cả pose lẫn revision trước/sau một ứng viên bị chặn và một lệnh không đổi.
- [ ] Thử snapshot không sửa được trạng thái nội bộ và không nhận bản cũ/khác instance.
- [ ] Reset về đúng pose gốc, đồng thời chốt lại mốc nội suy theo chính sách teleport.
- [ ] Ghi rõ giới hạn chưa có parent/shear, kiểm tra quét và vật lý engine; không báo đã kiểm tra renderer khi mới chạy lõi.

## Ghi nhớ khi bàn giao một transform

Một transform đáng tin cần kèm nhiều hơn ba vector hoặc vài ô Inspector. Người nhận phải biết vị trí thuộc không gian nào, góc đo bằng gì, hình được đặt quanh gốc nào, scale có đổi luật không và hệ thống nào được phép commit.

Ở nguyên mẫu, hãy giữ một đường cập nhật dễ gọi và dễ đối chiếu. Kiểm tra tại vị trí khác gốc, góc khác 0 và scale khác 1; thử cả dữ liệu sai và lệnh hợp lệ nhưng bị chặn. Chỉ sau khi hợp đồng rõ mới mở rộng sang phân cấp, vật lý và nội suy.

## Tài liệu tham khảo

- [Godot Engine — Node2D](https://docs.godotengine.org/en/stable/classes/class_node2d.html): tra các thuộc tính vị trí/góc/scale tương đối và toàn cục, radian/độ và các phép di chuyển của node 2D; cần đối chiếu đúng bản engine khi viết adapter.
- [Godot Engine — Transform2D](https://docs.godotengine.org/en/stable/classes/class_transform2d.html): tra origin, basis, scale, rotation và skew để hiểu vì sao biến đổi hình học tổng quát không chỉ là cộng ba nhóm số.
- [Unity 6.0 — Transforms](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/gameobject-fundamentals/class-transform): đối chiếu vị trí, hướng quay, tỷ lệ và quan hệ cha trong editor trước khi chuyển hợp đồng sang GameObject.
- [MDN — Math.atan2()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/atan2): tra thứ tự đối số `(y,x)`, radian và cách lấy góc từ độ dời khi bổ sung hành vi nhìn về một điểm; mẫu vẫn cần chính sách riêng nếu điểm đích trùng vị trí.
