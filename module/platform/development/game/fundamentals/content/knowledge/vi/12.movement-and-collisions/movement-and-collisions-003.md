# Các dạng vùng va chạm và lựa chọn hình dạng đơn giản

> **Trọng tâm bài học:** Chọn circle, box, capsule hoặc tổ hợp hình để mô tả đúng phần không gian tham gia luật chơi, rồi đặc tả kích thước, tâm và hướng bằng dữ liệu kiểm tra được.
> **Nguyên tắc cốt lõi:** Hình hiển thị, hình cản, vùng cảm biến và hộp bao có trách nhiệm khác nhau; chỉ dùng mức xấp xỉ đơn giản nhất vẫn giữ đúng hành vi cần nghiệm thu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt hình ảnh, hình va chạm, vùng cảm biến và hộp bao dùng để lọc ứng viên.
- Chọn circle/sphere, box, capsule hoặc tổ hợp hình theo hành vi cần hỗ trợ.
- Đặc tả kích thước, offset, hướng và quy ước biên mà không nhầm bán kính với đường kính.
- Giải thích vì sao một hình lồi có thể lấp kín khoảng rỗng của vật thể lõm.
- Dùng một chương trình kiểm tra hình để tìm sai lệch về dữ liệu và giới hạn của phép xấp xỉ.

Vùng va chạm là phần hình học mà hệ thống dùng để trả lời câu hỏi về tiếp xúc hoặc giao nhau. Nó không nhất thiết trùng đường viền của sprite, mesh hay hiệu ứng. Với một người đưa thư đội mũ lớn, hình vẽ có thể bao gồm mũ và túi thư, trong khi phần cản đường chỉ mô tả thân người. Một vùng nhặt kiện lại có thể rộng hơn kiện nhìn thấy để thao tác dễ thực hiện. Hai lựa chọn đó phục vụ hai luật khác nhau, không phải hai mức “vẽ đúng” của cùng một hình.

Bài học tập trung vào **chọn và đặc tả hình dạng** cho nguyên mẫu game. Việc giải phương trình giao nhau cho nhiều cặp hình, xử lý xuyên vật thể và giải phản ứng vật lý là những vấn đề kế tiếp. Chọn một hình đơn giản không làm những vấn đề ấy tự biến mất, nhưng giúp giới hạn chúng đủ rõ để kiểm tra.

## 1. Một đối tượng có thể có nhiều hợp đồng hình học

### 1.1. Bốn hình không nên bị gọi chung là “hitbox”

Trong một màn giao thư, hãy đặt tên theo câu hỏi hệ thống cần trả lời:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Hình hiển thị | Người chơi nhìn thấy gì? | Sprite thân người, túi, mũ, bóng đổ |
| Hình cản hoặc tiếp xúc | Phần nào tham gia luật chặn, đẩy hoặc tiếp đất? | Capsule mô tả thân nhân vật |
| Vùng cảm biến | Ai đang ở vùng được quan tâm mà không nhất thiết bị cản? | Circle quanh bàn nhận thư |
| Hộp bao | Những cặp nào đáng kiểm tra kỹ hơn? | AABB bao trọn capsule đang nghiêng |

“Hitbox” trong trao đổi nhóm thường có nghĩa thay đổi theo dự án. Nếu một người dùng từ đó cho vùng nhận tương tác, người khác hiểu thành collider chặn di chuyển, hai bên có thể cùng cấu hình đúng theo suy nghĩ của mình nhưng tạo ra hành vi sai. Tài liệu nên ghi rõ vai trò: `body`, `pickup_sensor`, `interaction_query`, thay vì chỉ ghi “thêm hitbox”.

Hình dạng và vai trò là hai trục độc lập. Một hình tròn có thể là vật cản hoặc cảm biến. Một box cũng có thể chỉ dùng để truy vấn. Chỉ đổi circle sang box không tự biến một cảm biến thành vật cản. Trong engine, body type, collision layer/mask, chế độ trigger và khả năng hỗ trợ của backend cùng quyết định tương tác thực tế.

Tài liệu [Unity 6.0: Introduction to collision](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/colliders-overview) phân biệt hình collider với hình mesh và tách hệ vật lý 2D khỏi 3D. Khi dùng engine khác, cần đọc đúng cơ chế tương ứng; không trộn component 2D với component 3D chỉ vì ảnh nhìn trên màn hình giống nhau.

### 1.2. Bắt đầu từ hành vi, không từ nút tạo collider tự động

Trước khi chọn hình, mô tả một tình huống quan sát được:

- Người đưa thư phải đi qua cửa rộng bao nhiêu?
- Một góc nhọn trang trí có được làm nhân vật mắc lại không?
- Kiện thư được nhận khi tâm vào vùng hay khi mép hình chạm vùng?
- Vật thể có quay trong lúc di chuyển không?
- Người chơi có thể chui vào khoảng rỗng dưới một mái vòm không?
- Việc đứng sát vật thể cần chính xác tới mức nào để luật vẫn dễ hiểu?

Ví dụ “bàn nhận thư có vùng tương tác bán kính 0,8 m” chưa đủ: đó là khoảng cách từ tâm nhân vật hay là bán kính của một sensor phải giao hình thân nhân vật? Nếu thân có bán kính 0,3 m, hai chính sách này bắt đầu cho kết quả khác nhau ở gần mép. Phải ghi phép xét dự kiến trước khi cân chỉnh kích thước.

## 2. Những hình đơn giản và đánh đổi đặc trưng

### 2.1. Circle trong 2D và sphere trong 3D

Circle có tâm và bán kính. Sphere có cùng ý tưởng trong ba chiều. Với hình tròn, hướng quay quanh tâm không làm đổi hình học, nên hữu ích cho vật thể có tương tác gần như đối xứng quanh tâm: bóng, hạt, vùng chú ý hoặc đồ vật nhìn từ trên xuống.

Nếu một kiện thư dài 1,2 m và rộng 0,2 m được bao bằng circle bán kính 0,6 m, phần trống ở hai bên cạnh dài có thể rất lớn. Hình dễ tính nhưng không có nghĩa là phù hợp: người chơi có thể bị chặn trước khi mép kiện nhìn thấy tới vật cản. Ngược lại, dùng circle nhỏ nằm trong hình có thể cho phần đầu kiện đi xuyên hình ảnh khác. Cả hai đều có thể chấp nhận trong một nguyên mẫu, nhưng cần chọn theo luật và thử ở tình huống sát biên.

Trong mặt nhìn nghiêng, một thân người dài thường không phù hợp với một circle duy nhất. Trong mặt nhìn từ trên xuống, nếu chỉ muốn mô tả vùng chân trên sàn, circle lại có thể là lựa chọn hợp lý hơn việc bao trọn chiều cao của sprite. **Phép chiếu hình ảnh không quyết định vùng không gian mà luật đang mô tả.**

### 2.2. Box, AABB và OBB

Box 2D là hình chữ nhật; box 3D là khối hộp. Chúng hợp với thùng, sàn, tường, bệ và những chi tiết có mặt phẳng cần giữ rõ. Dữ liệu có thể dùng chiều rộng/chiều cao hoặc nửa kích thước. Một giá trị `0.5` có thể biểu diễn nửa chiều rộng ở API này nhưng chiều rộng đầy đủ ở API khác. Đừng truyền số chỉ dựa vào tên “size”.

- **AABB** là hộp có các cạnh song song với trục của không gian đang xét.
- **OBB** là hộp có hướng riêng; các cạnh không nhất thiết song song với trục world.

Một box được quay 45° trong world không còn là AABB world, dù nó vẫn là AABB trong local của chính nó. Có thể dựng một AABB world lớn hơn bao quanh box đó. Hộp bao này dùng cho lọc nhanh, không được gọi nhầm là chính hình va chạm của box có hướng.

Nếu box có nửa kích thước local `hx`, `hy`, quay góc `a` quanh tâm, nửa kích thước AABB world là:

```text
ex = |cos(a)| × hx + |sin(a)| × hy
ey = |sin(a)| × hx + |cos(a)| × hy
```

Đây là công thức hình học cho box 2D không có shear. Nó không yêu cầu “nới collider” khi vật quay. Ta chỉ đang đổi hộp bao dùng để lọc ứng viên, trong khi box thực vẫn giữ kích thước và góc của nó.

Box có góc rõ nên có thể thích hợp cho thùng cần xếp ngay ngắn. Nhưng chọn box cho nhân vật không tự đem lại cảm giác di chuyển tốt: tương tác ở góc, mép bậc và khe hẹp vẫn phụ thuộc controller, chính sách trượt và bộ giải va chạm.

### 2.3. Capsule

Có thể hình dung capsule 2D bằng một đoạn thẳng được làm dày theo bán kính `r`: phần giữa là chữ nhật, hai đầu là nửa đường tròn. Trong 3D, capsule là đoạn trục có hai đầu cầu và phần nối trụ. Đừng nhầm capsule với cylinder: hai đầu của cylinder phẳng, còn capsule có đầu tròn.

Trong bài, capsule local có đoạn tâm thẳng đứng từ `(0, -h)` tới `(0, h)`:

```text
radius = r
halfSegment = h
tổng chiều cao = 2 × (h + r)
tổng chiều rộng = 2 × r
```

Nếu muốn thân cao 1,8 m và rộng 0,6 m thì `r = 0,3`, `h = 0,6`. Gán `halfSegment = 0,9` sẽ tạo thân cao 2,4 m, không phải 1,8 m. Một số API dùng tổng chiều cao, một số biểu diễn bằng hai tâm đầu mút, vì vậy cần chuyển đổi có chủ đích.

Capsule là ứng viên tốt cho nhiều thân nhân vật cần lướt qua bề mặt mà không có bốn góc box. Tuy vậy, đầu tròn có thể làm khác kỳ vọng khi đứng sát mép bệ hoặc cần tiếp xúc phẳng. Độ dốc tối đa, bậc được bước lên và việc có đứng ổn định hay không không chỉ do capsule quyết định.

Tài liệu [Box2D: Collision](https://box2d.org/documentation/md_collision.html) mô tả circle, capsule, segment và polygon cùng các thao tác hình học. Các ký hiệu `halfSegment`, chính sách kích thước và chương trình trong bài là lựa chọn dạy học riêng, không phải lớp bao API Box2D.

### 2.4. Segment, ray và đường biên

Segment có độ dài hữu hạn nhưng không có độ dày theo mô hình hình học lý tưởng. Ray có gốc và hướng, thường dùng cho câu hỏi truy vấn theo một đường. Chúng có ích khi kiểm tra một hướng nhìn, cạnh địa hình hoặc điểm hỗ trợ, nhưng không thay thế cho toàn bộ thể tích thân người.

Một ray từ tâm đi về trước có thể không thấy vật cản nằm lệch sang bên trong khi vai nhân vật vẫn chạm nó. Một đường biên không có độ dày cũng cần chính sách về phía được tiếp xúc, đầu mút và chuyển động qua cạnh. Trong engine, hình ray/segment chuyên dụng có thể phục vụ một thuật toán cụ thể; không nên mặc định rằng mọi loại shape đều dùng cho mọi body và mọi phép truy vấn.

### 2.5. Hình lồi, hình lõm và tổ hợp

Một miền là **lồi** nếu đoạn nối hai điểm bất kỳ trong miền vẫn nằm trong miền. Hình chữ nhật, circle và capsule đều lồi. Một hình chữ U có khoảng trống giữa hai nhánh là lõm: đoạn nối từ nhánh trái sang nhánh phải có thể đi qua khoảng rỗng không thuộc vật thể.

Lấy convex hull của chữ U sẽ phủ luôn khoảng rỗng ấy. Đây có thể là lỗi gameplay lớn nếu người chơi phải đi vào giữa hai nhánh. Không thể sửa bằng cách tăng số đỉnh của một hull lồi duy nhất: tính lồi vẫn làm mất hốc lõm đó.

Có ba lựa chọn cơ bản:

1. Chấp nhận một xấp xỉ lồi nếu khoảng rỗng không có vai trò chơi.
2. Ghép vài shape lồi/primitive để giữ khoảng trống cần thiết.
3. Dùng hình lõm hoặc mesh va chạm đơn giản hóa cho bối cảnh mà engine hỗ trợ.

Ví dụ một cổng chữ U có thể được biểu diễn bằng hai box đứng và một box ngang. Người chơi đi qua khoảng giữa; không cần biến từng vết xước của cổng thành hình va chạm. Nhưng nếu ghép hàng trăm box nhỏ, lợi ích của sự đơn giản từng shape có thể bị lấn át bởi số lượng shape và cặp cần xét.

[Godot 4.5: Collision shapes 3D](https://docs.godotengine.org/en/4.5/tutorials/physics/collision_shapes_3d.html) trình bày primitive, convex và concave với giới hạn sử dụng theo loại body. Đặc biệt, không nên lấy collision mesh phức tạp của môi trường tĩnh rồi mặc định nó phù hợp cho vật thể động. Điều kiện cụ thể còn phụ thuộc engine và backend đã chốt.

## 3. Chọn xấp xỉ theo luật, phép biến đổi và tải thực tế

### 3.1. Chọn phần cần đúng và phần được phép bỏ qua

Một hình đơn giản là một quyết định về sai lệch cho phép:

| Nhu cầu | Ứng viên khởi đầu | Điều phải kiểm tra |
| --- | --- | --- |
| Nhân vật nhìn từ trên xuống, hướng quay không đổi diện tích chân | Circle | Cửa, góc tường và cảm giác tiếp cận đồ vật |
| Thân nhân vật nhìn nghiêng | Capsule hoặc box tùy controller | Mép bậc, trần thấp, vùng chân và thay đổi tư thế |
| Thùng chữ nhật có quay | Box có hướng | Góc quay, khe hẹp và đúng tâm xoay |
| Vùng nhận vật phẩm theo khoảng cách | Circle/sphere | Xét tâm hay giao toàn hình, chính sách sát biên |
| Cổng hoặc vật thể có khoảng rỗng quan trọng | Vài primitive/convex | Không lấp lối đi; số shape và mối nối |
| Bề mặt địa hình lớn không di chuyển | Mesh/đường biên đơn giản hóa nếu được hỗ trợ | Lỗ, cạnh, mặt sau và chi phí truy vấn |

Đây là những điểm bắt đầu để thử, không phải ánh xạ bắt buộc. Người học phải mô tả lý do đổi sang hình khác bằng một hành vi cụ thể: “box làm đầu nhân vật mắc ở mép mái trong ca C3”, thay vì “capsule luôn tốt hơn”.

### 3.2. Kích thước và offset là dữ liệu của luật

Một collider thường có transform local so với body. Tâm sprite, điểm chân và tâm collider có thể khác nhau. Nếu nhân vật đứng tại điểm chân `(x, y)`, một capsule cao 1,8 m có thể đặt tâm local ở `y = 0,9`, không phải ở chân. Khi đổi tư thế, cần biết điều gì được giữ nguyên: điểm chân, tâm, trần hay tổng chiều cao.

Làm nhân vật thấp xuống mà giữ nguyên tâm có thể khiến chân bị nâng khỏi nền. Giữ chân nhưng tăng chiều cao lúc đứng dậy có thể chèn vào trần. Do đó đổi shape theo tư thế là một giao dịch: chọn kích thước mới, giữ mốc đã thống nhất, kiểm tra không gian cần có, rồi mới áp dụng trạng thái và hình hiển thị.

Không dùng bóng đổ làm lý do dịch collider nếu bóng chỉ là trang trí. Không tự cập nhật kích thước theo từng khung sprite khi hình va chạm của luật cần ổn định. Những thay đổi như phồng áo hoặc hiệu ứng vui mừng có thể chỉ ở lớp trình bày.

### 3.3. Scale không đồng nhất có thể đổi loại hình

Một circle kéo giãn theo X và Y khác nhau trở thành ellipse về mặt hình học, không còn là circle. Capsule bị kéo giãn không đồng nhất cũng không thể giữ nguyên ý nghĩa “đoạn trục + bán kính tròn” theo cách đơn giản. Box qua một chuỗi transform cha có scale và quay có thể xuất hiện shear.

Không nên lấy world scale của sprite rồi nhân vào một trường bán kính một cách tùy tiện. Có thể chọn một trong các chính sách rõ ràng:

- Giữ scale vật lý chuẩn và sửa trực tiếp kích thước shape.
- Chỉ cho phép uniform scale đối với proxy tự viết.
- Chuyển sang một biểu diễn mà engine hỗ trợ đúng phép biến đổi cần có.
- Tách nhánh visual bị co giãn khỏi nhánh collider ổn định.

[Godot 4.5: Troubleshooting physics issues](https://docs.godotengine.org/en/4.5/tutorials/physics/troubleshooting_physics_issues.html) khuyến nghị thay kích thước shape thay vì scale body/shape, đồng thời lưu ý tài nguyên shape có thể được chia sẻ. Đây là hành vi của phiên bản được dẫn; khi chỉnh một resource dùng chung, phải kiểm tra các instance khác có bị đổi theo hay không.

### 3.4. Không suy chi phí từ số đa giác hiển thị

Chi phí vật lý phụ thuộc số body/shape, cặp tiềm năng, chuyển động, loại shape, bộ lọc và backend. Một mesh hình ảnh đẹp có thể đi cùng một box vật lý. Một sprite đơn giản cũng có thể gây nhiều công việc nếu gắn quá nhiều vùng cảm biến đang chồng nhau.

Một quy trình cân nhắc hợp lý:

```mermaid
flowchart TD
    A["Mô tả hành vi và lối đi cần giữ"] --> B["Chọn primitive đơn giản làm mốc"]
    B --> C["Chốt đơn vị, tâm, hướng và kích thước"]
    C --> D["Thử góc, khe, biên và thay đổi tư thế"]
    D --> E{"Xấp xỉ có phá luật không?"}
    E -->|Có| F["Sửa kích thước hoặc thêm ít shape có lý do"]
    F --> D
    E -->|Không| G["Đo trong cảnh đại diện với bộ lọc thật"]
    G --> H{"Trong ngân sách?"}
    H -->|Không| I["Giảm cặp, giảm shape hoặc đổi biểu diễn"]
    I --> D
    H -->|Có| J["Lưu cấu hình và ca nghiệm thu"]
```

Không có dữ liệu đo thì chỉ có thể nói “ứng viên đơn giản hơn về cấu trúc”, không kết luận “nhanh hơn 30%”. Việc tăng kích thước shape để tránh bỏ sót ở tốc độ cao cũng có thể làm đổi luật. Phát hiện xuyên vật thể cần xem cả bước thời gian và phương pháp phát hiện, không chỉ chọn một hình lớn hơn.

## 4. Ví dụ hoàn chỉnh: kiểm tra proxy trong “Sân giao thư”

### 4.1. Mục tiêu và hợp đồng

Nhóm đang thiết kế một sân 2D theo mét, X sang phải, Y lên trên. Cần chọn hình cho thân người đưa thư, bàn nhận thư và cổng chữ U trước khi ghép engine. Công cụ dưới đây đọc các shape đã khai báo, dựng AABB world, kiểm tra một số điểm và in các cặp **ứng viên**. Nó giúp phát hiện nhầm kích thước và hiểu xấp xỉ; không phải một bộ giải vật lý.

Hợp đồng của công cụ:

- Chỉ hỗ trợ `circle`, `box`, `capsule` trong 2D.
- Box dùng `hx`, `hy` là nửa kích thước. Capsule dùng `r`, `h`, tổng cao `2 × (h + r)`.
- `(x, y)` là tâm shape trong world. `angle` là radian, chiều dương ngược kim đồng hồ.
- Kích thước đã tính bằng mét; không có scale cha hoặc shear. Nếu cần chúng, adapter phải xử lý theo một hợp đồng khác.
- Mỗi shape thuộc `entity`. Nhiều shape của cổng cùng entity không tạo cặp với nhau.
- `solid` và `sensor` là vai trò khai báo. Hai mask phải cùng cho phép thì cặp mới qua bộ lọc của công cụ.
- Tiếp xúc biên được nhận trong phép kiểm tra điểm và AABB, với dung sai số học `1e-9` m cho phòng thử này.
- Không kết luận shape giao nhau chỉ từ AABB chồng; không tính lực, trượt, xuyên hoặc callback của engine.

Một cổng gồm ba box giữ nguyên khoảng rỗng. Thân capsule rộng 0,6 m, cao 1,8 m. Vùng nhận thư là circle. Hai circle đặt chéo nhau được thêm riêng để chứng minh hộp bao có thể tạo ứng viên giả.

### 4.2. Chương trình tự chứa

Lưu toàn bộ khối sau thành `shape-lab.cjs`, chạy `node shape-lab.cjs`. Chương trình không dùng package bên ngoài, không đọc file và không gửi dữ liệu qua mạng. Các phép `assert` kết thúc ngay khi một điều kiện của phòng thử sai.

```javascript
"use strict";
const assert = require("node:assert/strict");
const EPS = 1e-9;
const LIMIT = 1e6;
const LAYER = Object.freeze({ ACTOR: 1, WORLD: 2, PICKUP: 4 });

function number(value, name, min = -LIMIT, max = LIMIT) {
  if (!Number.isFinite(value) || value < min || value > max) {
    throw new RangeError(name);
  }
  return value;
}
function positive(value, name) {
  number(value, name, 0, 1e4);
  if (value === 0) throw new RangeError(name);
  return value;
}
function label(value, name) {
  if (typeof value !== "string" || !/^[a-z][a-z0-9_-]*$/.test(value)) {
    throw new TypeError(name);
  }
  return value;
}
function bits(value, name) {
  if (!Number.isInteger(value) || value < 0 || value > 65535) {
    throw new RangeError(name);
  }
  return value;
}
function shapeOf(data) {
  if (!data || typeof data !== "object") throw new TypeError("shape");
  switch (data.kind) {
    case "circle":
      return Object.freeze({ kind: "circle", r: positive(data.r, "r") });
    case "box":
      return Object.freeze({ kind: "box", hx: positive(data.hx, "hx"),
        hy: positive(data.hy, "hy") });
    case "capsule":
      return Object.freeze({ kind: "capsule", r: positive(data.r, "r"),
        h: number(data.h, "h", 0, 1e4) });
    default:
      throw new TypeError("unsupported shape");
  }
}
function createProxy(data) {
  if (!data || typeof data !== "object") throw new TypeError("proxy");
  if (!["solid", "sensor"].includes(data.role)) throw new TypeError("role");
  const layer = bits(data.layer, "layer");
  if (layer === 0 || (layer & (layer - 1)) !== 0) {
    throw new RangeError("one layer bit required");
  }
  if (typeof data.enabled !== "boolean") throw new TypeError("enabled");
  return Object.freeze({ id: label(data.id, "id"),
    entity: label(data.entity, "entity"), role: data.role, layer,
    mask: bits(data.mask, "mask"), enabled: data.enabled,
    x: number(data.x, "x"), y: number(data.y, "y"),
    angle: number(data.angle, "angle", -Math.PI * 2, Math.PI * 2),
    shape: shapeOf(data.shape) });
}
function createScene(rows) {
  if (!Array.isArray(rows)) throw new TypeError("rows");
  const proxies = rows.map(createProxy);
  const ids = new Set();
  for (const p of proxies) {
    if (ids.has(p.id)) throw new Error("duplicate id: " + p.id);
    ids.add(p.id);
  }
  return Object.freeze(proxies);
}
function worldPoint(p, local) {
  number(local.x, "local.x"); number(local.y, "local.y");
  const c = Math.cos(p.angle), s = Math.sin(p.angle);
  return { x: p.x + c * local.x - s * local.y,
    y: p.y + s * local.x + c * local.y };
}
function bounds(p) {
  const c = Math.abs(Math.cos(p.angle));
  const s = Math.abs(Math.sin(p.angle));
  const a = p.shape;
  let ex, ey;
  if (a.kind === "circle") {
    ex = a.r; ey = a.r;
  } else if (a.kind === "box") {
    ex = c * a.hx + s * a.hy;
    ey = s * a.hx + c * a.hy;
  } else {
    ex = s * a.h + a.r;
    ey = c * a.h + a.r;
  }
  return Object.freeze({ minX: p.x - ex, maxX: p.x + ex,
    minY: p.y - ey, maxY: p.y + ey });
}
function contains(p, point) {
  number(point.x, "point.x"); number(point.y, "point.y");
  const dx = point.x - p.x, dy = point.y - p.y;
  const c = Math.cos(p.angle), s = Math.sin(p.angle);
  const x = c * dx + s * dy;
  const y = -s * dx + c * dy;
  const a = p.shape;
  if (a.kind === "circle") return Math.hypot(x, y) <= a.r + EPS;
  if (a.kind === "box") {
    return Math.abs(x) <= a.hx + EPS && Math.abs(y) <= a.hy + EPS;
  }
  const nearestY = Math.max(-a.h, Math.min(a.h, y));
  return Math.hypot(x, y - nearestY) <= a.r + EPS;
}
function overlapsAABB(a, b) {
  return a.minX <= b.maxX + EPS && b.minX <= a.maxX + EPS &&
    a.minY <= b.maxY + EPS && b.minY <= a.maxY + EPS;
}
function permitted(a, b) {
  return a.enabled && b.enabled && a.entity !== b.entity &&
    (a.mask & b.layer) !== 0 && (b.mask & a.layer) !== 0;
}
function candidates(scene) {
  const result = [];
  for (let i = 0; i < scene.length; i++) {
    for (let j = i + 1; j < scene.length; j++) {
      const a = scene[i], b = scene[j];
      if (!permitted(a, b) || !overlapsAABB(bounds(a), bounds(b))) continue;
      result.push(Object.freeze({ a: a.id, b: b.id,
        purpose: a.role === "sensor" || b.role === "sensor"
          ? "sensor-candidate" : "solid-candidate" }));
    }
  }
  return Object.freeze(result);
}
function entry(id, entity, role, layer, mask, x, y, shape, angle = 0) {
  return { id, entity, role, layer, mask, enabled: true, x, y, angle, shape };
}
const actorRow = entry("courier", "courier", "solid", LAYER.ACTOR,
  LAYER.WORLD | LAYER.PICKUP, 0, 0.9,
  { kind: "capsule", r: 0.3, h: 0.6 });
const rows = [
  actorRow,
  entry("desk-zone", "desk", "sensor", LAYER.PICKUP, LAYER.ACTOR,
    0.8, 0.9, { kind: "circle", r: 0.6 }),
  entry("gate-left", "gate", "solid", LAYER.WORLD, LAYER.ACTOR,
    -1.1, 1, { kind: "box", hx: 0.1, hy: 1 }),
  entry("gate-right", "gate", "solid", LAYER.WORLD, LAYER.ACTOR,
    1.1, 1, { kind: "box", hx: 0.1, hy: 1 }),
  entry("gate-top", "gate", "solid", LAYER.WORLD, LAYER.ACTOR,
    0, 2.1, { kind: "box", hx: 1.2, hy: 0.1 }),
  entry("diag-a", "diag-a", "solid", LAYER.ACTOR, LAYER.ACTOR,
    5, 0, { kind: "circle", r: 0.5 }),
  entry("diag-b", "diag-b", "solid", LAYER.ACTOR, LAYER.ACTOR,
    5.8, 0.8, { kind: "circle", r: 0.5 })
];
const scene = createScene(rows);
const get = id => scene.find(p => p.id === id);
const actor = get("courier");
const bodyBox = bounds(actor);
assert.ok(Math.abs(bodyBox.minY - 0) < EPS);
assert.ok(Math.abs(bodyBox.maxY - 1.8) < EPS);
assert.equal(contains(actor, { x: 0, y: 0 }), true);
assert.equal(contains(actor, { x: 0.3, y: 1.8 }), false);
const gateParts = scene.filter(p => p.entity === "gate");
assert.equal(gateParts.some(p => contains(p, { x: 0, y: 1 })), false);
const pairs = candidates(scene);
assert.deepEqual(pairs, [
  { a: "courier", b: "desk-zone", purpose: "sensor-candidate" },
  { a: "diag-a", b: "diag-b", purpose: "solid-candidate" }
]);
const da = get("diag-a"), db = get("diag-b");
assert.ok(Math.hypot(da.x - db.x, da.y - db.y) > da.shape.r + db.shape.r);
const turned = createProxy({ ...actorRow, angle: Math.PI / 2 });
assert.ok(Math.abs(bounds(turned).maxX - 0.9) < EPS);
assert.ok(Math.abs(bounds(turned).maxY - 1.2) < EPS);
const saved = JSON.stringify(scene);
assert.throws(() => createScene([...rows, actorRow]), /duplicate/);
assert.throws(() => createProxy({ ...actorRow,
  shape: { kind: "capsule", r: -0.3, h: 0.6 } }), RangeError);
assert.throws(() => contains(actor, { x: NaN, y: 0 }), RangeError);
assert.equal(JSON.stringify(scene), saved);
console.log("AABB courier:", bodyBox);
console.log("Broad-phase candidates:", pairs);
console.log("Gate opening preserved: true");
console.log("Diagonal circles: AABB overlap, exact circles separate");
console.log("PASS: shape contracts and sample checks");
```

### 4.3. Đọc đầu ra mà không nâng bằng chứng quá mức

Thân có khoảng Y từ 0 tới 1,8 m, đúng điều kiện chân trên mặt sàn giả định `y = 0`. Điểm `(0, 0)` nằm trên đầu tròn dưới và được nhận theo quy ước chạm biên. Điểm `(0.3, 1.8)` thuộc góc trên bên phải của AABB nhưng nằm ngoài capsule. Hộp bao không phải chính hình thân.

Cặp `courier`–`desk-zone` được đưa sang danh sách cảm biến tiềm năng. Chương trình chưa xác nhận hai hình thật sự giao nhau bằng một thuật toán capsule–circle riêng, và chưa cấp thư hoặc điểm. Tên `sensor-candidate` được giữ nguyên để người sử dụng không nhầm danh sách này thành kết quả gameplay cuối cùng.

Hai circle đường chéo có chênh tâm `(0,8; 0,8)` m, nên khoảng cách tâm khoảng `1,131` m, lớn hơn tổng bán kính `1` m. Chúng tách nhau dù AABB chồng. Đây là một ứng viên giả hợp lệ ở tầng lọc: bước tiếp theo phải loại nó bằng phép kiểm tra hình thực. Nếu biến mọi ứng viên thành tiếp xúc, ta đang dùng box để thay thế circle mà không thông báo.

Cổng giữ được điểm trống `(0, 1)`. Dùng một box duy nhất bao từ X `-1,2` tới `1,2` và Y `0` tới `2,2` sẽ lấp điểm đó. Chương trình cho thấy một điều kiện cần của thiết kế hình; nó **không chứng minh** capsule có thể đi qua mọi đoạn đường dưới cổng. Muốn chứng minh đường đi còn phải xét toàn bộ thân, quỹ đạo và phương pháp phát hiện theo thời gian.

### 4.4. Vì sao chọn cấu trúc này?

1. **Tách `entity` và shape ID:** cổng có ba hình nhưng là một đối tượng logic. Công cụ không coi các phần của cùng cổng như cặp va chạm độc lập. Khi ghép engine, sự kiện theo shape vẫn cần ánh xạ về entity để không cấp điểm nhiều lần.
2. **Dữ liệu chuẩn hóa một lần:** kiểm tra kích thước và tạo bản sao bất biến trước khi chạy truy vấn. Cấu hình lỗi không âm thầm trở thành một hình bán kính 0 hoặc hình bị lật.
3. **Giữ vai trò trong kết quả:** cảm biến và vật cản dùng chung phép lọc hình học nhưng không bị gộp thành cùng hành động. Logic cuối cùng phải đọc rõ mục đích.
4. **Quay shape, dựng lại AABB:** không giữ một AABB cũ sau khi capsule quay. Hình thực và hộp bao có đường dữ liệu liên hệ nhưng khác trách nhiệm.
5. **Không giả làm physics engine:** phép kiểm tra điểm và lọc AABB đủ cho câu hỏi của bài; hệ phản ứng vật lý, CCD và xử lý tiếp xúc không được ngầm tuyên bố là đã có.

### 4.5. Các nhánh biên cần thử khi đưa vào nguyên mẫu

- `h = 0` biến capsule của công cụ thành circle cùng bán kính; kích thước vẫn hợp lệ.
- `r = 0`, `hx = 0` hoặc `NaN` bị từ chối. Một đoạn lý tưởng hoặc điểm cần kiểu riêng, không lén mã hóa bằng shape suy biến.
- Hai phần cùng entity bị loại khỏi cặp, nhưng shape cùng entity vẫn có thể cùng chứa một điểm truy vấn. Việc gộp kết quả về entity là trách nhiệm của người gọi.
- Shape bị tắt vẫn tồn tại trong dữ liệu để kiểm tra, nhưng không tạo cặp ứng viên. `contains()` chỉ là phép hình học, không tự xét enabled hoặc mask.
- Quay box/capsule chỉ đổi vị trí hình và AABB theo công thức. Scale, shear, animation hình và collision mesh phức tạp không được nhận vào giao diện này.
- Các mask đối xứng là chính sách của mẫu, không là mô phỏng đầy đủ mọi chế độ filter của các engine. Adapter cần chuyển theo tài liệu của engine thực tế.

## 5. Từ công cụ hình học đến cấu hình trong engine

Một quy trình ghép có thể kiểm tra lại gồm các bước sau:

1. Chốt bản engine/backend và hệ 2D hoặc 3D đang dùng.
2. Chọn body theo trách nhiệm di chuyển: tĩnh, do luật điều khiển hay do mô phỏng lực. Sau đó chọn shape, không trộn hai quyết định thành một.
3. Đặt kích thước bằng đơn vị của dự án; ghi rõ radius, total height, half extent hoặc full size theo API.
4. Hiện debug collision shapes cùng hình hiển thị. Xem cả đứng yên, quay, thay tư thế và các vùng cảm biến.
5. Thử ít nhất một lối đi bình thường, một khe hẹp, một góc và một ca chạm biên. Lưu cấu hình cùng trace hoặc ảnh debug giúp tái lập.
6. Kiểm tra layer/mask, phạm vi truy vấn và quy tắc gộp nhiều shape thành một entity. Không chỉ sửa hình khi nguyên nhân thật là filter.
7. Đo với cảnh đại diện: số body di chuyển, số cảm biến đang chồng, số phần của compound và tốc độ thay đổi. Cảnh vài vật thể đứng yên không chứng minh cấu hình chịu được tải mục tiêu.

Trong Godot, cần phân biệt node giữ hình với resource hình học được gắn vào nó. Trong Unity, cần phân biệt Collider với Rigidbody và các thiết lập body. Những tên tương tự không bảo đảm cùng quy tắc về scale, trigger hoặc những cặp body phát sự kiện.

Tài liệu [Godot 4.5: Collision shapes 2D](https://docs.godotengine.org/en/4.5/tutorials/physics/collision_shapes_2d.html) là nơi đối chiếu các nhóm shape, hình lồi/lõm và sự đơn giản hóa hình. Khi tạo polygon từ ảnh, hãy kiểm tra các chi tiết nhỏ có thật sự phải cản đường không; thao tác tự động chỉ tạo một ứng viên, không thay cho nghiệm thu luật.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Hướng sửa cụ thể |
| --- | --- | --- |
| Bao trọn mũ, bóng và vệt sáng của sprite | Người chơi bị chặn ở phần tưởng chỉ để trang trí | Vẽ riêng phần cản; thử cửa và góc theo thân có vai trò trong luật |
| Đổi `r` từ 0,3 lên 0,6 vì muốn rộng 0,6 m | Chiều rộng thực thành 1,2 m | Viết đơn vị/radius/diameter ngay ở dữ liệu và kiểm tra AABB |
| Dùng một hull lồi cho cổng có lối đi giữa | Hình ảnh có cửa nhưng hình vật lý lấp cửa | Dùng vài primitive để giữ lối đi hoặc biểu diễn lõm được hỗ trợ |
| Coi AABB chồng là hai circle đã chạm | Hệ thống nhận thư hoặc chặn từ xa ở góc hộp bao | Đặt tên kết quả là ứng viên; kiểm tra shape thực trước logic cuối |
| Gắn nhiều shape con nhưng cấp điểm theo mỗi callback | Một lần tương tác phát nhiều phần thưởng | Ánh xạ shape về entity và dùng quyền nhận một lần của luật |
| Thu nhỏ visual để chui qua khe nhưng giữ collider cũ | Hình nhìn lọt, chuyển động vẫn bị chặn | Đặc tả việc đổi tư thế; cập nhật đúng hình và mốc giữ chân nếu luật cho phép |
| Gắn collider rất chi tiết rồi kết luận phải tăng tick | Chi phí tăng nhưng lỗi kích thước/filter chưa được giải quyết | Trước hết kiểm tra hợp đồng, shape debug và số cặp; chỉ đổi tick khi có lý do đo được |

## Bài thực hành

### Bài 1. Đổi mô tả cơ thể thành capsule

Một nhân vật 2D nhìn nghiêng có thân cần cản rộng 0,8 m, cao 2 m. Dữ liệu theo đúng capsule thẳng đứng của chương trình. Chân nhân vật phải ở world Y = 0,4 m, tâm X = 3 m.

Yêu cầu:

- Tính `r`, `h` và tọa độ tâm `(x, y)`.
- Tính AABB khi góc bằng 0.
- Giải thích điều gì xảy ra nếu người nhập hiểu `h` là nửa tổng chiều cao rồi gán `h = 1`.
- Nêu một ca kiểm tra mà sprite cao 2 m nhưng chưa đủ chứng minh collider đúng.

### Bài 2. Giữ lối đi của vật thể lõm

Một cổng chữ U có bề rộng ngoài 4 m, cao ngoài 3 m; hai trụ đứng dày 0,4 m, thanh ngang trên dày 0,4 m. Gốc world nằm giữa mép dưới. Cổng không quay. Các box được khai báo bằng tâm và nửa kích thước.

Yêu cầu:

- Đề xuất ba box không lấp khoảng rỗng, cho phép phần thanh trên chạm hoặc chồng trụ.
- Xác định điểm `(0, 1.5)` thuộc phần rỗng hay phần cản.
- Tính bề rộng thông thủy giữa hai mặt trong của trụ.
- Với thân capsule rộng 0,8 m, nêu vì sao chỉ tính bề rộng cửa chưa đủ kết luận mọi tư thế đều đi qua.

### Bài 3. Không nâng ứng viên thành kết quả cuối

Hai circle A và B bán kính đều 0,5 m. Tâm A là `(0, 0)`, tâm B là `(0.9, 0.9)`. Chúng thuộc hai entity, đều enabled, cùng layer actor và mask cho phép actor. Một sensor C cũng là circle bán kính 0,5 m, tâm `(0.9, 0)`, nhưng mask của C bằng 0.

Yêu cầu:

- Tính AABB và khoảng cách tâm A–B. Kết luận riêng cho hộp bao và hình thực.
- Dự đoán A–C có vào `candidates()` không, dù hình học cho thấy có thể gần nhau.
- Giữ nguyên dữ kiện rồi tắt B: `contains(B, tâm B)` và `candidates([A, B])` có cùng kết luận không? Giải thích theo hợp đồng từng hàm.
- Chỉ ra nơi cần đặt logic “nhận thư một lần”, thay vì đặt ngay trong vòng lọc hộp bao.

### Bài 4. Đặc tả kiện thư quay và cảm biến độc lập

Một kiện thư có phần cản hình chữ nhật rộng 2 m, cao 0,5 m, tâm world ở `(2, 1)`. Dải ruy băng trang trí vươn ra ngoài nhưng không được cản đường. Dùng box với `hx = 1`, `hy = 0.25`, ID/entity đều là `parcel`, role `solid`, layer actor = 1, mask pickup = 4. Một vùng nhận độc lập có ID `receiver-zone`, entity `receiver`, role `sensor`, layer pickup = 4, mask actor = 1; hình circle bán kính 0,5 m, tâm `(2, 2.4)`. Cả hai enabled. Không có shape khác và không scale; góc box ban đầu là 0 rồi đổi thành `Math.PI / 2` mà không đổi tâm.

Sản phẩm cần nộp:

- Bảng hợp đồng cho hai shape, phân biệt kích thước hình cản với phần trang trí và ghi đơn vị/góc.
- AABB của box trước và sau khi quay, cùng AABB của sensor; danh sách `candidates()` ở mỗi tư thế theo đúng chính sách mẫu.
- Giải thích lỗi nếu vẫn dùng hộp bao trước khi quay, và giới hạn của việc tìm thấy một `sensor-candidate`.
- Ba ca nghiệm thu dạng đầu vào → kết quả mong đợi: quay đúng hộp bao; tắt sensor; chỉ thay đổi ruy băng. Với ca cuối, nêu rõ dữ liệu vật lý nào phải giữ nguyên.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** `r = 0,4`, `h = (2 - 2 × 0,4) / 2 = 0,6`. Tâm là `(3; 1,4)` vì nửa tổng chiều cao bằng 1 m và chân ở 0,4 m. AABB X là `[2,6; 3,4]`, Y là `[0,4; 2,4]`. Nếu gán `h = 1`, tổng cao thành `2 × (1 + 0,4) = 2,8` m. Khi vẫn giữ tâm `(3; 1,4)`, đáy sẽ thành Y = 0 và đỉnh Y = 2,8. Một ca hữu ích là trần ở world Y = 2,6 m: thân đúng có đỉnh Y = 2,4 nên còn khoảng trống, còn cấu hình sai có đỉnh Y = 2,8 nên vượt trần. Cần xem shape debug và tọa độ world, không chỉ đo sprite.

**Bài 2.** Một cấu hình hợp lệ:

| Phần | Tâm | Nửa kích thước |
| --- | --- | --- |
| Trụ trái | `(-1.8, 1.5)` | `(0.2, 1.5)` |
| Trụ phải | `(1.8, 1.5)` | `(0.2, 1.5)` |
| Thanh trên | `(0, 2.8)` | `(2, 0.2)` |

Điểm `(0; 1,5)` ở phần rỗng. Hai mặt trong ở X = `-1,6` và `1,6`, bề rộng thông thủy 3,2 m. Thân rộng 0,8 m có thể vừa theo so sánh ngang khi thẳng đứng, nhưng còn chiều cao, góc nghiêng, vị trí theo quỹ đạo, các vật khác và cách controller phát hiện/giải tiếp xúc. Một capsule nằm ngang có bề ngang bằng tổng chiều cao vốn có, không phải 0,8 m. Tất cả phép so sánh phải dùng shape ở đúng tư thế.

**Bài 3.** AABB A là X/Y `[-0,5; 0,5]`; B là X/Y `[0,4; 1,4]`. Hai hộp chồng một vùng nhỏ. Khoảng cách tâm là `sqrt(0,9² + 0,9²) ≈ 1,273` m, lớn hơn tổng bán kính 1 m nên circle thực tách nhau. A–C bị loại vì mask C không cho phép actor; gần nhau không bỏ qua filter. Khi B disabled, `contains(B, tâm B)` vẫn trả true vì hàm chỉ hỏi hình học; `candidates([A, B])` không có cặp vì bộ lọc xét enabled. Quyền nhận thư một lần thuộc logic sau khi phép kiểm tra phù hợp đã xác nhận đối tượng đủ điều kiện, có định danh entity và quyền nhận rõ ràng; không phát thưởng ngay khi hai AABB lọt vào danh sách.

**Bài 4.** Hợp đồng tối thiểu là:

| Shape | Dữ liệu hình học theo mét | Vai trò và bộ lọc |
| --- | --- | --- |
| `parcel` thuộc `parcel` | Box, tâm `(2, 1)`, `hx = 1`, `hy = 0.25`, góc 0 hoặc π/2 radian | Solid, layer 1, mask 4, enabled |
| `receiver-zone` thuộc `receiver` | Circle, tâm `(2, 2.4)`, `r = 0.5`; hướng không đổi hình | Sensor, layer 4, mask 1, enabled |

Khi box chưa quay, AABB là X `[1; 3]`, Y `[0,75; 1,25]`. Sau khi quay 90°, hai nửa kích thước world đổi thành 0,25 và 1 nên AABB là X `[1,75; 2,25]`, Y `[0; 2]`. Sensor luôn có AABB X `[1,5; 2,5]`, Y `[1,9; 2,9]`. Hai mask cho phép nhau và entity khác nhau. Ở góc 0 không có cặp vì khoảng Y tách; ở π/2 có đúng cặp `parcel`–`receiver-zone` với purpose `sensor-candidate`. Đây vẫn chỉ là bằng chứng qua lọc AABB, không phải phép kiểm tra box–circle hay quyền nhận thưởng.

Giữ AABB cũ sẽ loại nhầm cặp sau khi quay, tức bỏ sót một ứng viên cần kiểm tra tiếp. Ba ca nghiệm thu cụ thể:

1. Đầu vào góc π/2 → AABB box đúng các khoảng trên và danh sách có đúng một `sensor-candidate`; không phát thưởng ngay trong hàm lọc.
2. Giữ góc π/2 nhưng đặt sensor `enabled = false` → danh sách rỗng; `contains(sensor, tâm sensor)` vẫn đúng vì chỉ hỏi hình học.
3. Chỉ kéo dài ruy băng ở lớp hiển thị → tâm, góc, `hx/hy`, role, layer, mask và enabled của hai proxy không đổi; AABB và danh sách ứng viên không đổi. Nếu thay đổi theo sprite thì đã vô tình đổi luật cản đường.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chọn hình circle không đủ để kết luận một vùng chỉ cảm nhận mà không chặn chuyển động?
2. Điều gì sai khi lấy scale X = 2, Y = 1 của sprite rồi nhân bán kính circle với riêng scale X?
3. Vì sao một ray ở giữa thân không thay thế được hình va chạm của một nhân vật có bề rộng?
4. Thêm nhiều đỉnh vào một hull lồi duy nhất có khôi phục lối đi lõm của cổng chữ U không? Giải thích bằng tính lồi.
5. Kiểm tra một điểm giữa cửa không bị chiếm có chứng minh cả nhân vật đi qua cửa được không? Còn thiếu những điều kiện nào?
6. Vì sao ghép nhiều primitive chưa chắc rẻ hơn một biểu diễn khác, và cần đo gì trước khi kết luận?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

**Câu 1.** Circle chỉ xác định hình học. Vai trò sensor/solid, loại body, cấu hình trigger và bộ lọc quyết định vùng có tham gia chặn hay chỉ truy vấn theo hợp đồng của hệ thống; phải chốt cả hình lẫn vai trò.

**Câu 2.** Phép kéo giãn khác nhau theo hai trục biến circle thành ellipse, trong khi một bán kính đơn vẫn mô tả circle. Nhân riêng theo X tạo hình tròn quá lớn theo Y chứ không giữ hình đã kéo giãn; nên giữ collider ổn định, đổi kích thước theo luật hoặc dùng biểu diễn hỗ trợ đúng biến đổi.

**Câu 3.** Ray không có bề dày của thân. Nó có thể đi qua khe giữa trong khi vai hoặc mép nhân vật vướng vật cản lệch tâm; cần truy vấn toàn hình hoặc dùng controller có hợp đồng kiểm tra phù hợp.

**Câu 4.** Không. Mọi đoạn nối hai điểm thuộc hình lồi đều phải nằm trong hình, nên hull vẫn phủ khoảng giữa hai nhánh. Muốn giữ khoảng rỗng phải ghép hình phù hợp hoặc dùng biểu diễn lõm được engine hỗ trợ, không chỉ tăng độ chi tiết hull.

**Câu 5.** Không. Điểm trống chỉ chứng minh điểm đó không thuộc phần cản ở thời điểm xét. Cần xét toàn bộ kích thước và tư thế của thân, đường đi, các vật khác và cách phát hiện/giải tiếp xúc theo thời gian; một điểm không đại diện cho cả quỹ đạo của một vật có thể tích.

**Câu 6.** Mỗi primitive có thể đơn giản nhưng số shape và cặp tiềm năng có thể tăng mạnh, nhất là vùng cảm biến chồng nhau. Cần đo thời gian vật lý/truy vấn, số shape/cặp và hành vi dưới tải chuyển động đại diện trên nền tảng mục tiêu, thay vì suy từ số đa giác hình vẽ.

</details>

## Checklist nghiệm thu vùng va chạm

- [ ] Ghi riêng vai trò hình hiển thị, hình cản, sensor và hộp bao cho từng đối tượng cần thử.
- [ ] Ghi rõ mét, radian, radius/diameter và half extent/full size; đối chiếu một phép tính kích thước với dữ liệu thực.
- [ ] Kiểm tra tâm/offset và mốc giữ chân bằng tọa độ world ở tư thế chuẩn lẫn khi đổi tư thế.
- [ ] Bật hình debug và xác nhận mũ, bóng, ruy băng trang trí không vô tình làm rộng phần cản.
- [ ] Với vật có hốc/lối đi, thử điểm rỗng và toàn bộ thân trên đường đi; không dùng một hull lồi lấp khoảng rỗng cần giữ.
- [ ] Thử ít nhất hai góc của box/capsule và xác nhận AABB được dựng lại theo tư thế mới.
- [ ] Thử mask không cho phép và shape disabled; xác nhận bộ lọc loại cặp mà không đổi kết quả hình học thuần túy.
- [ ] Ánh xạ shape con về entity; kiểm tra một tương tác hợp lệ không cấp quyền nhận thư nhiều lần.
- [ ] Giữ tên kết quả ứng viên rõ ràng; có bước kiểm tra shape phù hợp trước khi kết luận tiếp xúc hoặc chạy luật cuối.
- [ ] Chạy ca chạm biên, capsule `h = 0` và dữ liệu không hợp lệ như bán kính âm/NaN; ghi rõ ca nào được nhận hoặc từ chối.
- [ ] Đo cảnh đại diện với số body/shape, cảm biến và chuyển động dự kiến; lưu cấu hình cùng ca tái lập trước khi tăng độ chi tiết.

## Ghi nhớ khi chọn hình cho nguyên mẫu

Một shape tốt không phải shape có đường viền giống hình vẽ nhất. Nó là shape giữ đúng phần không gian mà luật cần, có kích thước và quyền sở hữu rõ, đồng thời đủ đơn giản cho quy mô cảnh đang thử.

Hãy ghi thành một quyết định có thể xem lại: “Thân dùng capsule rộng 0,6 m, cao 1,8 m, giữ điểm chân; túi và mũ không cản; nhận thư dùng sensor riêng; AABB chỉ lọc ứng viên”. Khi xuất hiện lỗi, câu này giúp tách vấn đề hình học khỏi filter, thời gian, controller và phản hồi. Khi cần đổi, nhóm cũng biết phải cập nhật những ca nghiệm thu nào thay vì sửa collider theo cảm giác.

## Tài liệu tham khảo

- [Box2D: Collision](https://box2d.org/documentation/md_collision.html): nguồn chính thức về primitive, capsule, polygon lồi, hộp bao và các phép truy vấn hình học; đối chiếu quy ước dữ liệu trước khi dùng API. Mẫu Node trong bài không dùng thư viện Box2D.
- [Godot Engine 4.5: Collision shapes 2D](https://docs.godotengine.org/en/4.5/tutorials/physics/collision_shapes_2d.html): tra các nhóm hình 2D, xấp xỉ và việc đơn giản hóa hình va chạm từ nội dung đồ họa.
- [Godot Engine 4.5: Collision shapes 3D](https://docs.godotengine.org/en/4.5/tutorials/physics/collision_shapes_3d.html): tra primitive, convex, concave và những giới hạn sử dụng theo loại body. Không suy quy tắc 2D thành hỗ trợ 3D giống hệt.
- [Unity 6.0: Introduction to collision](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/colliders-overview): đối chiếu collider, body, trigger và hai hệ mô phỏng 2D/3D trước khi tích hợp.
- [Godot Engine 4.5: Troubleshooting physics issues](https://docs.godotengine.org/en/4.5/tutorials/physics/troubleshooting_physics_issues.html): tra giới hạn scale, resource dùng chung và những nguyên nhân khác ngoài hình dạng khi vật thể xuyên hoặc tiếp xúc không ổn định.
