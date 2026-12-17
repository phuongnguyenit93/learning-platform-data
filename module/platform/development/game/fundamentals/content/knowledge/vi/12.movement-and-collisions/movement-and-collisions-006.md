# Sử dụng raycast và quét hình khối để kiểm tra tương tác

> **Trọng tâm bài học:** Chọn raycast, quét hình khối hoặc overlap theo đúng câu hỏi của luật chơi, rồi đọc kết quả cùng kích thước, bộ lọc và thời điểm truy vấn. **Nguyên tắc cốt lõi:** một hit chỉ là dữ liệu hình học trên một trạng thái cảnh; nó không tự cho phép di chuyển hay tương tác, nên hành động phải được xác nhận lại trên trạng thái hiện hành.

## Mục tiêu học tập

- Phân biệt raycast, sweep và overlap qua câu hỏi chọn vật, kiểm tra đường đi và kiểm tra vị trí xuất phát.
- Thiết lập truy vấn hữu hạn với cùng hệ tọa độ, đúng half-extents, mask, self-filter và chính sách trigger.
- Tính `fraction`, khoảng cách tới chạm và tâm dừng có `skin` cho hộp AABB tịnh tiến.
- Xử lý riêng chuyển dời bằng 0, xuất phát chồng lấn và kết quả all-hit chưa được sắp xếp.
- Kiểm chứng quy trình chọn ứng viên rồi xác nhận tầm với, vật cản và trạng thái nút trước khi áp dụng hành động.

Một con trỏ đang nằm trên nút bấm không có nghĩa nhân vật có thể với tới nút. Một tia đi qua khe hẹp không có nghĩa cả chiếc xe đẩy đi lọt. Hai nhầm lẫn này có cùng nguyên nhân: dùng một phép kiểm tra hình học để trả lời câu hỏi khác với câu hỏi nó được thiết kế để giải quyết.

Bài này xây dựng cách dùng **raycast** để chọn vật thể, **shape sweep** để kiểm tra khoảng di chuyển của một hình có kích thước và **overlap** để phát hiện chồng lấn tại chỗ. Bối cảnh xuyên suốt là trò chơi giải đố hư cấu: một xe đẩy tự động đi giữa các khối cản và nhân vật bấm nút mở tấm ngăn. Không có mô phỏng tác động ngoài đời thực.

## Ba câu hỏi hình học khác nhau

| Câu hỏi của luật chơi | Truy vấn phù hợp | Dữ liệu cần quan tâm |
| --- | --- | --- |
| Con trỏ đang chọn collider nào đầu tiên? | Raycast hữu hạn | Collider gần nhất, vị trí gặp, khoảng cách |
| Xe có bề rộng này tiến thêm được bao xa? | Quét hộp, cầu hoặc capsule | Kích thước hình, chuyển dời, phần chuyển dời cho phép |
| Vị trí xuất hiện xe hiện đã bị chiếm chưa? | Overlap | Tập collider đang chồng lấn |
| Có vật cản giữa nhân vật và nút không? | Raycast đoạn nối hai điểm | Vật gặp đầu tiên có phải nút dự định không? |
| Vùng cảm biến hiện chứa những vật nào? | Overlap với bộ lọc cảm biến | Danh sách vật theo thực thể, không chỉ theo collider |

Raycast là một đoạn không có độ dày. Quét hình khối là cho **một hình có kích thước** tịnh tiến dọc một đoạn rồi tìm lần chạm đầu. Overlap kiểm tra hình ở một tư thế hiện tại, không kiểm tra cả đường đi. Không nên thay sweep bằng overlap ở cuối bước: xe có thể xuyên qua một khối mỏng rồi kết thúc ở phía bên kia, nơi overlap không còn phát hiện gì.

Cả ba đều là **truy vấn**. Chúng đọc một trạng thái của thế giới vật lý, không tự di chuyển xe, không đẩy xe ra khỏi chỗ kẹt và không tự bấm nút. Di chuyển, phản hồi va chạm và thay đổi luật chơi là các bước riêng. Một sweep trên cảnh hiện tại cũng không đảm bảo đường sẽ trống ở tương lai nếu khối cản còn chuyển động.

## Hợp đồng truy vấn: ghi rõ trước khi gọi API

Một ray hữu hạn có thể viết dưới hai dạng tương đương:

- `P(t) = O + t × Δ`, với `0 ≤ t ≤ 1`, `Δ` là toàn bộ chuyển dời.
- `P(s) = O + s × D`, với `0 ≤ s ≤ L`, `D` có độ dài bằng 1 và `L` là chiều dài.

Khi `|Δ| > 0`, ta có `L = |Δ|`, `D = Δ / L` và `s = t × L`. Không lấy `t = 0,4` rồi hiểu thành `0,4 mét`. Nếu đoạn dài 5 đơn vị thì đó là khoảng cách 2 đơn vị. Khi `Δ = 0`, không chuẩn hóa nó; chuyển sang kiểm tra tại chỗ hoặc trả kết quả không chuyển động theo hợp đồng đã chọn.

Ví dụ `O = (1, 2)`, `D = (1, 0)`, `L = 3`: điểm cuối là `(4, 2)`, không phải `(3, 0)`. API nhận hai đầu mút khác với API nhận gốc, hướng và chiều dài. Đọc chữ ký hàm thay vì suy đoán từ tên.

Với sweep, bổ sung hình dạng, kích thước và tư thế ban đầu. Hộp rộng 1, cao 2 có **half-extents** `(0,5; 1)`, không phải `(1; 2)`. Nếu dùng sphere/capsule, bán kính và chiều cao cũng phải được chuyển về cùng đơn vị và hệ tọa độ với cảnh.

Một cấu trúc truy vấn đủ rõ thường gồm:

```text
Query
  origin: gốc hoặc tâm hình trong tọa độ thế giới
  delta: chuyển dời thế giới của toàn bộ đoạn
  shape: điểm / hộp / cầu / capsule
  shapeSize: half-extents hoặc bán kính tương ứng
  orientation: hướng hình tại đầu đoạn, nếu loại hình cần
  mask: những lớp collider được phép tham gia
  exclude: bản thân và các collider không được kiểm tra
  triggerPolicy: có xét vùng cảm biến hay không
  resultMode: gần nhất / bất kỳ / tất cả
  snapshot: bước vật lý hoặc phiên bản cảnh được đọc
```

Không trộn tọa độ màn hình, tọa độ local của nút và tọa độ thế giới của nhân vật. Với picking 3D, camera chuyển một vị trí màn hình thành gốc và hướng ray; camera phối cảnh và trực giao không tạo ray theo cùng một cách. Godot có các hàm chiếu ray từ camera và lưu ý việc truy cập physics space phải thực hiện ở thời điểm phù hợp, chẳng hạn `_physics_process()`. Xem [hướng dẫn ray-casting Godot 4.5](https://docs.godotengine.org/en/4.5/tutorials/physics/ray-casting.html).

## Bộ lọc là một phần của luật chơi

Giả sử các lớp là `BLOCKER = 1`, `INTERACTABLE = 2`, `DECORATION = 4`. Đây là các bit, không phải số thứ tự tùy ý. Mặt nạ `BLOCKER | INTERACTABLE` bằng 3 và xét cả hai lớp.

**Đừng chỉ raycast lớp INTERACTABLE rồi kết luận nút dùng được.** Nếu một tấm ngăn đứng trước nút mà bị loại khỏi truy vấn, phép kiểm tra sẽ nhìn xuyên tấm ngăn. Để chọn vật tương tác không xuyên vật cản, cho cả vật cản và vật tương tác tham gia, lấy hit gần nhất rồi mới kiểm tra hit ấy có hành động hay không.

Các quyết định khác cũng cần tường minh:

- **Bản thân:** loại toàn bộ collider thuộc nhân vật hoặc xe. Đẩy gốc ray ra một chút không phải cách thay thế đáng tin cậy cho self-filter; khi đổi kích thước nhân vật, lỗi có thể xuất hiện lại.
- **Trigger/vùng cảm biến:** quyết định từng loại truy vấn có cần thấy chúng không. Một vùng phát âm thanh thường không nên chặn việc bấm nút. Một vùng được thiết kế là vật tương tác lại có thể cần được xét.
- **Collider bị vô hiệu hóa hoặc thực thể đã biến mất:** bỏ qua theo trạng thái hiện tại, không theo dữ liệu lúc tạo giao diện.
- **Nhiều collider cho một thực thể:** phát hiện theo collider nhưng chuyển kết quả về chủ sở hữu. Khi thu thập nhiều kết quả, khử trùng lặp theo thực thể trước khi áp dụng một hành động một lần.
- **Mọi hit hay hit gần nhất:** “bất kỳ hit” chỉ trả lời có vật gì đó hay không. Muốn biết vật đầu tiên phải dùng hợp đồng gần nhất hoặc tự chọn phần tử có khoảng cách nhỏ nhất.

Không giả định danh sách all-hit đã được sắp xếp. Tài liệu [Unity 6.0 Physics.RaycastAll](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/raycastall) nêu thứ tự kết quả không được đảm bảo. Khi tự sắp xếp, dùng khoảng cách tăng dần và một khóa phụ ổn định nếu thật sự bằng nhau. Quy tắc khóa phụ giúp kết quả lặp lại trong mô hình của bạn; nó không biến các engine hay các máy thành một mô phỏng số thực đồng nhất.

## Đọc hit và xử lý điểm xuất phát

Một hit có thể chứa các loại dữ liệu khác nhau. Luôn phân biệt:

| Trường | Ý nghĩa cần xác nhận | Lỗi thường gặp |
| --- | --- | --- |
| `fraction` | Phần của toàn bộ chuyển dời, thường trong `[0,1]` | Coi là khoảng cách thế giới |
| `distance` | Quãng đường theo hợp đồng API | Cộng thêm bán kính dù API đã tính cho sweep |
| `point` | Điểm tiếp xúc hoặc điểm ray gặp bề mặt | Dùng nó làm tâm xe |
| `normal` | Hướng pháp tuyến theo định nghĩa của loại query | Dùng như vector phản hồi hoàn chỉnh trong mọi trường hợp |
| `collider/entity` | Hình đã gặp và đối tượng sở hữu hình | Gọi hành động hai lần vì đối tượng có hai collider |

Trong chương trình phía dưới, trường trả về là **`centerAtHit`**, tức tâm hộp quét tại lần chạm, không phải điểm tiếp xúc trên khối cản. Với ray xem như một điểm, hai khái niệm trùng nhau; với hộp thì không.

### Bắt đầu trong vật cản không phải một hit thông thường

Hãy tách ba tình huống:

1. Bắt đầu ngoài và đi tới lần chạm đầu: có thể dùng hit để giới hạn chuyển dời.
2. Bắt đầu đã chồng lấn: cần chọn chính sách phục hồi, từ chối vị trí hoặc báo lỗi bố trí cảnh.
3. Bắt đầu chạm đúng biên: cần quy định có cho chuyển động tách ra/tiếp tuyến hay không.

Không suy ra “không có hit” đồng nghĩa vị trí xuất phát hợp lệ. Ví dụ, Godot `cast_motion()` bỏ qua hình đã chồng lấn lúc đầu; tài liệu hướng dẫn dùng phép kiểm tra va chạm tại chỗ để xác định chúng. Các hàm overlap không tự xét thuộc tính chuyển dời. Xem [PhysicsDirectSpaceState3D của Godot 4.5](https://docs.godotengine.org/en/4.5/classes/class_physicsdirectspacestate3d.html).

Trong ví dụ tự cài đặt, ta chủ động dùng chính sách **bảo thủ**: cả chồng lấn lẫn chạm biên ban đầu đều trả `initial-overlap`, kể cả khi định đi ra xa. Đây là lựa chọn để bài toán rõ ràng, không phải quy tắc chung của các engine. Một bộ điều khiển sản phẩm cần thêm bước phục hồi và phân loại tiếp xúc để đi dọc tường mượt. Đừng “sửa” tình huống kẹt bằng cách xóa tùy tiện mọi hit có `t = 0`.

Một lớp đệm `skin` có đơn vị chiều dài giúp dừng cách lần chạm một khoảng nhỏ:

```text
allowedDistance = max(0, hitDistance - skin)
allowedFraction = allowedDistance / length(delta)
newCenter = origin + delta * allowedFraction
```

Chỉ chia khi chiều dài khác 0. Lớp đệm không phải dung sai số học và không chữa được xuất phát chồng lấn. Chọn `skin` phù hợp tỉ lệ thế giới; một hằng số lớn có thể khiến xe không lọt khe mà về hình học vẫn đủ rộng.

## Từ tia đến quét hộp bằng mở rộng khối cản

Ta dùng thế giới 2D gồm các hình chữ nhật song song hai trục, gọi là **AABB**. Xe cũng là AABB, chỉ tịnh tiến và không quay trong một lần quét.

Nếu khối cản có miền `[minX,maxX] × [minY,maxY]`, xe có half-extents `(hx,hy)`, hãy mở rộng khối cản thành:

```text
[minX - hx, maxX + hx] × [minY - hy, maxY + hy]
```

Sau đó raycast **tâm xe** vào khối cản đã mở rộng. Đây là phép biến đổi không gian cấu hình: biến bài toán hình có kích thước thành bài toán điểm. Với AABB tịnh tiến đối với AABB đứng yên, cách này cho thời điểm chạm chính xác trong số học lý tưởng. Hình không được quay trong đoạn kiểm tra. Nó không phải lời khẳng định rằng mở rộng AABB là phép quét cầu chính xác: góc của vùng mở rộng cho cầu có hình dạng khác, và AABB bao ngoài chỉ là xấp xỉ bảo thủ.

Để raycast đoạn với AABB, phương pháp **slab** tính khoảng tham số đoạn nằm trong mỗi dải theo trục, rồi lấy giao các khoảng. Với mỗi trục có chuyển dời khác 0, tính hai giá trị `(min - origin) / delta` và `(max - origin) / delta`, lấy nhỏ làm thời điểm vào, lớn làm thời điểm ra. Giao rỗng thì không gặp. Nếu chuyển dời trên trục bằng 0 và gốc nằm ngoài dải, cũng không gặp; không chia cho 0.

Ví dụ xe ở `(0,0)`, định đi `Δ=(6,0)`. Thanh cản nằm ở `x=[2,5;3,5]`, `y=[0,4;1,2]`. Ray ở `y=0` không chạm thanh cản. Xe có half-extents `(0,25;0,5)` lại chạm vì thanh mở rộng có `y=[-0,1;1,7]`. Biên trái mới là `2,25`, nên:

- Phần chuyển dời tới chạm: `t = 2,25 / 6 = 0,375`.
- Tâm xe tại chạm: `(2,25;0)`.
- Nếu `skin=0,05`, tâm dừng ở `(2,20;0)`.
- Mặt phải xe lúc dừng là `2,45`, còn mặt trái thanh cản là `2,50`: khe đúng `0,05` theo hướng di chuyển này.

```text
 y
 ^                     thanh cản
 |                  +------------+
 |                  |            |
 |    +---+         +------------+  y = 0,4
 |    |xe |  --------- ray y=0 ----------------> nút
 |    +---+
 +------------------------------------------------> x
      tâm 0          x=2,5

 Tâm xe vẫn ở y=0 nhưng nửa chiều cao 0,5 vươn tới thanh cản.
 Hình vẽ minh họa quan hệ, không theo đúng tỉ lệ.
```

## Một vòng tương tác không dùng kết quả cũ để hành động

Picking cho giao diện và xác nhận hành động có thể chạy ở các thời điểm khác nhau. Giữa lúc nút được tô sáng và lúc người chơi bấm, tấm ngăn có thể đã đóng. Hãy coi lựa chọn từ giao diện là **ứng viên**, không phải quyền thực hiện hành động.

```mermaid
flowchart TD
    A["Đọc đầu vào và trạng thái hiện tại"] --> B["Tạo đoạn picking từ camera"]
    B --> C["Lọc bản thân và quy định trigger"]
    C --> D["Truy vấn cả vật cản và vật tương tác"]
    D --> E{"Vật đầu tiên có hành động?"}
    E -->|Không| F["Xóa gợi ý tương tác"]
    E -->|Có| G["Hiện ứng viên trên giao diện"]
    G --> H{"Có lệnh sử dụng?"}
    H -->|Không| A
    H -->|Có| I["Đọc lại cảnh và kiểm tra ứng viên còn hợp lệ"]
    I --> J["Kiểm tra tầm với và đoạn nhân vật tới điểm dùng"]
    J --> K{"Mọi điều kiện còn đúng?"}
    K -->|Không| F
    K -->|Có| L["Áp dụng thay đổi trạng thái đúng một lần"]
```

Nếu camera nhìn qua vai, camera có thể thấy nút dù giữa bàn tay/điểm tương tác của nhân vật và nút có một khối cản. Vì vậy cần tách **đoạn chọn từ camera** và **đoạn xác nhận từ nhân vật**. Tầm với cũng phải được đo từ một gốc đã xác định, không vô tình đo từ camera. Điểm tương tác nên là một anchor do người thiết kế đặt, không mặc định lấy tâm mesh lớn.

Trong trò chơi nhiều người, máy khách có thể hiển thị ứng viên, nhưng nơi có thẩm quyền thay đổi trạng thái phải kiểm tra lại trên dữ liệu hợp lệ của nó. Một mã collider hoặc hit do máy khách gửi không đủ chứng minh nhân vật đang trong tầm. Bài này chỉ chạy cục bộ; nguyên tắc tách dự đoán giao diện khỏi xác nhận luật chơi vẫn giữ nguyên.

## Ví dụ hoàn chỉnh: chọn nút và kiểm tra đường xe

Ví dụ dưới đây dùng JavaScript chạy bằng Node.js có hỗ trợ ES modules. Chép toàn bộ khối vào `query-demo.mjs`, chạy `node query-demo.mjs`. Chương trình không cần gói ngoài, hình ảnh hay engine. `node:assert/strict` dùng cho các phép kiểm chứng tự động. Thế giới là dữ liệu tĩnh bất biến; mỗi cảnh có `revision` để bản ghi kết quả chỉ rõ nó thuộc cảnh nào.

Đây là mô hình học thuật có chủ ý: AABB không quay, khối cản đứng yên trong một truy vấn, số hữu hạn và kích thước vừa phải. Mỗi nút trong ví dụ chỉ có một collider. Mọi va chạm chạm biên ban đầu bị từ chối bảo thủ. Chương trình không chứa bộ giải trượt tường, phục hồi xuyên lấn hay mô phỏng lực.

```javascript
import assert from 'node:assert/strict';

const BLOCKER = 1;
const INTERACTABLE = 2;
const BOTH = BLOCKER | INTERACTABLE;
const ZERO = [0, 0];

function vector(v, name) {
  if (!Array.isArray(v) || v.length !== 2 || !v.every(Number.isFinite)) {
    throw new TypeError(`${name} must be a finite 2D vector`);
  }
}

function collider(id, min, max, options = {}) {
  vector(min, 'min');
  vector(max, 'max');
  if (min.some((n, i) => n > max[i])) throw new RangeError('invalid AABB');
  const c = {
    id, owner: options.owner ?? id, layer: options.layer ?? BLOCKER,
    enabled: options.enabled ?? true, trigger: options.trigger ?? false,
    action: options.action ?? null,
    min: Object.freeze([...min]), max: Object.freeze([...max])
  };
  if (typeof id !== 'string' || !id || typeof c.owner !== 'string' ||
      !Number.isInteger(c.layer) || c.layer <= 0 || c.layer > 0x7fffffff) {
    throw new TypeError('invalid collider metadata');
  }
  return Object.freeze(c);
}

function scene(revision, colliders) {
  if (!Number.isInteger(revision) || revision < 0) throw new RangeError('revision');
  if (new Set(colliders.map(c => c.id)).size !== colliders.length) {
    throw new Error('duplicate collider id');
  }
  return Object.freeze({ revision, colliders: Object.freeze([...colliders]) });
}

const byId = (a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
const inside = (p, lo, hi) => p.every((n, i) => lo[i] <= n && n <= hi[i]);

// Return entry into a closed AABB. The caller handles initial overlap first.
function segmentAabb(origin, delta, lo, hi) {
  let enter = -Infinity;
  let exit = Infinity;
  let normal = null;
  for (let axis = 0; axis < 2; axis++) {
    if (delta[axis] === 0) {
      if (origin[axis] < lo[axis] || origin[axis] > hi[axis]) return null;
      continue;
    }
    const a = (lo[axis] - origin[axis]) / delta[axis];
    const b = (hi[axis] - origin[axis]) / delta[axis];
    const near = Math.min(a, b);
    const far = Math.max(a, b);
    if (near > enter) {
      enter = near;
      normal = [0, 0];
      normal[axis] = delta[axis] > 0 ? -1 : 1;
    }
    exit = Math.min(exit, far);
    if (enter > exit) return null;
  }
  if (enter < 0 || enter > 1 || exit < 0) return null;
  return { fraction: enter, normal };
}

function cast(world, {
  origin, delta, half = ZERO, mask = BOTH,
  excludeOwners = [], includeTriggers = false
}) {
  vector(origin, 'origin'); vector(delta, 'delta'); vector(half, 'half');
  if (half.some(n => n < 0)) throw new RangeError('negative half-extents');
  if (!Number.isInteger(mask) || mask < 0 || mask > 0x7fffffff) {
    throw new RangeError('invalid mask');
  }
  const excluded = new Set(excludeOwners);
  const candidates = world.colliders.filter(c =>
    c.enabled && (c.layer & mask) !== 0 &&
    !excluded.has(c.owner) && (includeTriggers || !c.trigger)
  ).map(c => ({
    c,
    lo: c.min.map((n, i) => n - half[i]),
    hi: c.max.map((n, i) => n + half[i])
  }));
  const overlaps = candidates.filter(v => inside(origin, v.lo, v.hi))
    .map(v => v.c).sort(byId);
  if (overlaps.length) {
    return { kind: 'initial-overlap', colliders: overlaps, revision: world.revision };
  }
  const length = Math.hypot(...delta);
  if (!Number.isFinite(length)) throw new RangeError('delta too large');
  if (length === 0) return { kind: 'clear', revision: world.revision };
  const hits = [];
  for (const v of candidates) {
    const entry = segmentAabb(origin, delta, v.lo, v.hi);
    if (entry !== null) hits.push({ ...entry, collider: v.c });
  }
  hits.sort((a, b) => a.fraction - b.fraction || byId(a.collider, b.collider));
  if (!hits.length) return { kind: 'clear', revision: world.revision };
  const hit = hits[0];
  return {
    kind: 'hit', ...hit, distance: hit.fraction * length,
    centerAtHit: origin.map((n, i) => n + hit.fraction * delta[i]),
    revision: world.revision
  };
}

function moveCart(world, origin, delta, half, skin) {
  if (!Number.isFinite(skin) || skin < 0) throw new RangeError('invalid skin');
  const result = cast(world, {
    origin, delta, half, mask: BLOCKER, excludeOwners: ['cart']
  });
  if (result.kind === 'initial-overlap') return { moved: false, center: [...origin] };
  const length = Math.hypot(...delta);
  const fraction = result.kind === 'hit'
    ? Math.max(0, result.fraction - skin / length) : 1;
  return {
    moved: length > 0 && fraction > 0,
    center: origin.map((n, i) => n + fraction * delta[i])
  };
}

function pick(world, cameraRay) {
  const result = cast(world, {
    ...cameraRay, half: ZERO, mask: BOTH, excludeOwners: ['cart']
  });
  return result.kind === 'hit' && result.collider.action !== null
    ? result.collider.id : null;
}

// UI's selectedId is only a candidate. Re-query the current world on use.
function activate(world, state, selectedId, cameraRay, actorOrigin, reach) {
  vector(actorOrigin, 'actorOrigin');
  if (!Number.isFinite(reach) || reach < 0) throw new RangeError('invalid reach');
  if (selectedId === null || pick(world, cameraRay) !== selectedId) return 'blocked';
  const target = world.colliders.find(c => c.id === selectedId);
  if (!target || target.action !== 'open-panel') return 'unavailable';
  // For this small demo only: the center is the authored interaction anchor.
  const anchor = target.min.map((n, i) => (n + target.max[i]) / 2);
  const delta = anchor.map((n, i) => n - actorOrigin[i]);
  if (Math.hypot(...delta) > reach) return 'out-of-reach';
  const check = cast(world, {
    origin: actorOrigin, delta, mask: BOTH, excludeOwners: ['cart']
  });
  if (check.kind !== 'hit' || check.collider.id !== selectedId) return 'blocked';
  state.panelOpen = true;
  return 'opened';
}

const self = collider('cart-body', [-0.25, -0.5], [0.25, 0.5], { owner: 'cart' });
const rail = collider('rail', [2.5, 0.4], [3.5, 1.2]);
const button = collider('button', [5, -0.2], [5.4, 0.2], {
  layer: INTERACTABLE, action: 'open-panel'
});
const sensor = collider('sound-zone', [1, -1], [1.2, 1], { trigger: true });
const world1 = scene(1, [self, rail, button, sensor]);
const ray = { origin: [0, 0], delta: [6, 0] };
const boxQuery = { ...ray, half: [0.25, 0.5], mask: BLOCKER, excludeOwners: ['cart'] };
const selectedId = pick(world1, ray);
const sweep = cast(world1, boxQuery);
const motion = moveCart(world1, ray.origin, ray.delta, boxQuery.half, 0.05);

assert.equal(selectedId, 'button');
assert.equal(sweep.kind, 'hit');
assert.equal(sweep.collider.id, 'rail');
assert.equal(sweep.fraction, 0.375);
assert.deepEqual(sweep.normal, [-1, 0]);
assert.deepEqual(sweep.centerAtHit, [2.25, 0]);
assert.ok(Math.abs(motion.center[0] - 2.2) < 1e-12);

// These are independent demonstrations with separate gameplay states.
const state1 = { panelOpen: false };
assert.equal(activate(world1, state1, selectedId, ray, [0, 0], 6), 'opened');
assert.equal(state1.panelOpen, true);
const wall = collider('closed-panel', [3.8, -1], [3.9, 1]);
const world2 = scene(2, [...world1.colliders, wall]);
const state2 = { panelOpen: false };
assert.equal(activate(world2, state2, selectedId, ray, [0, 0], 6), 'blocked');
assert.equal(state2.panelOpen, false);
assert.equal(activate(world1, { panelOpen: false }, selectedId, ray, [0, 0], 4),
  'out-of-reach');

// Boundary and filter checks.
assert.equal(cast(world1, { ...boxQuery, delta: [0, 0] }).kind, 'clear');
assert.equal(cast(world1, { ...boxQuery, origin: [3, 0.6] }).kind, 'initial-overlap');
assert.equal(cast(world1, { ...boxQuery, origin: [2.25, 0] }).kind, 'initial-overlap');
assert.equal(cast(world1, { ...ray }).kind, 'initial-overlap'); // self not excluded
assert.equal(cast(world1, { ...boxQuery, includeTriggers: true }).collider.id,
  'sound-zone');
assert.equal(cast(world2, {
  ...ray, mask: INTERACTABLE, excludeOwners: ['cart']
}).collider.id, 'button'); // Deliberately wrong policy: sees through the wall.
assert.equal(cast(world2, {
  ...ray, mask: BOTH, excludeOwners: ['cart']
}).collider.id, 'closed-panel');
assert.throws(() => cast(world1, { ...boxQuery, half: [-1, 0.5] }), RangeError);
const empty = scene(3, []);
assert.deepEqual(moveCart(empty, [0, 0], [0, 0], [0.25, 0.5], 0.05).center, [0, 0]);
const tied = scene(4, [
  collider('b', [1, -1], [2, 1]), collider('a', [1, -1], [2, 1])
]);
assert.equal(cast(tied, ray).collider.id, 'a');
assert.equal(cast(tied, { origin: [3, 0], delta: [-3, 0] }).normal[0], 1);
assert.equal(cast(tied, { origin: [0, 2], delta: [3, 0] }).kind, 'clear');

console.log('pick:', selectedId);
console.log('sweep:', sweep.collider.id, 'fraction:', sweep.fraction);
console.log('cart center:', motion.center.map(n => n.toFixed(2)).join(', '));
console.log('fresh use:', state1.panelOpen, 'stale candidate:', state2.panelOpen);
console.log('All assertions passed.');
```

Kết quả dự kiến:

```text
pick: button
sweep: rail fraction: 0.375
cart center: 2.20, 0.00
fresh use: true stale candidate: false
All assertions passed.
```

Có ba luồng dữ liệu cần đọc riêng:

1. `pick()` dùng đoạn có bề dày bằng 0 và xét cả vật cản lẫn nút. Thanh `rail` nằm lệch khỏi tia nên không chặn chọn nút; vùng âm thanh bị bỏ qua.
2. `moveCart()` dùng cùng đoạn nhưng tăng half-extents, chỉ xét vật cản. Nó tự tính tâm mới sau khi đọc kết quả sweep. Hàm `cast()` không thay đổi vị trí hay cảnh.
3. `activate()` không tin mã nút lưu từ giao diện. Nó chọn lại trên cảnh được truyền vào, đo tầm với và kiểm tra đoạn từ nhân vật tới anchor. Vì vậy `selectedId` từ cảnh 1 không mở được tấm ngăn trong cảnh 2 khi vật cản mới xuất hiện. Hai biến `state1` và `state2` minh họa hai ca độc lập, không phải hoàn tác trạng thái một lượt chơi.

Ba quyết định thiết kế giữ cho ví dụ dễ kiểm chứng:

- **Cảnh bất biến và `revision` rõ ràng:** không sửa danh sách collider giữa một query, nhờ đó có thể gắn mỗi kết quả với đúng đầu vào và so sánh hai ca cảnh khác nhau. `revision` phục vụ chẩn đoán, không thay thế lần kiểm tra lại khi sử dụng.
- **Một hàm hình học, nhiều hợp đồng luật chơi:** `cast()` chỉ đọc cảnh, còn `moveCart()` và `activate()` quyết định tác dụng. Nhờ vậy cùng thuật toán slab có thể kiểm thử độc lập với trạng thái mở tấm ngăn, trong khi mask của di chuyển và picking vẫn khác nhau có chủ ý.
- **Phân biệt dữ liệu không hợp lệ với điều kiện bị từ chối:** half-extents âm gây lỗi đầu vào; xuất phát chồng lấn trả một loại kết quả riêng; nút ngoài tầm trả `out-of-reach`. Nhờ có nguyên nhân tách biệt, công cụ sửa cảnh và giao diện không phải đoán từ một giá trị `false` chung.

Nhánh ngoại lệ đầu-cuối đã có trong chương trình: chọn nút ở `world1`, thêm tấm ngăn vào `world2`, rồi dùng lại ứng viên cũ. Lần xác nhận hiện hành bị chặn và giữ `state2.panelOpen = false`; không được dùng kết quả picking cũ để bỏ qua tấm ngăn mới.

Khi ray chạm đúng góc của AABB, hai trục có thể cho cùng thời điểm vào. Mã chọn trục xét trước làm normal để kết quả có quy tắc xác định. Một normal này không đại diện đầy đủ cho tập tiếp xúc ở góc. Đừng lấy ví dụ làm bộ giải trượt tổng quát. Phép so sánh song song dùng `delta[axis] === 0` theo mô hình số của bài; khi đưa vào sản phẩm, cần chính sách độ chính xác và giới hạn tọa độ phù hợp, chứ không rải một epsilon tùy ý vào mọi phép so sánh.

## Ánh xạ sang engine mà không đánh mất hợp đồng

Thuật toán minh họa giúp hiểu dữ liệu; trong engine nên tận dụng hệ vật lý đã có cấu trúc tăng tốc và các hình va chạm phù hợp.

| Nhu cầu | Godot 4.5, ví dụ API 3D | Unity 6.0, ví dụ API 3D |
| --- | --- | --- |
| Đoạn chọn vật | `intersect_ray()` với tham số ray | `Physics.Raycast` |
| Tập vật tại một tư thế | `intersect_shape()` hoặc hàm kiểm tra tiếp xúc thích hợp | Các hàm `OverlapBox`, `OverlapSphere` tương ứng hình |
| Khoảng chuyển dời trước va chạm | `cast_motion()` với shape và motion | `Physics.BoxCast`, `SphereCast`, `CapsuleCast` theo hình |
| Ngoại lệ và nhóm hình | Tham số exclude, collision mask | Layer mask, chính sách trigger và lọc chủ sở hữu phù hợp |

Tên tương tự không có nghĩa cấu trúc kết quả tương tự. Godot `cast_motion()` trả hai tỉ lệ an toàn/không an toàn, không phải tự động trả đối tượng hit đầy đủ; không va chạm trả `[1,1]`. Muốn thêm dữ liệu tiếp xúc phải dùng API phù hợp và giữ cùng tư thế/bộ lọc theo quy trình của engine. Không thể thay tên `fraction` trong ví dụ rồi coi toàn bộ mã đã được chuyển sang Godot. Xem [mô tả các phương thức truy vấn Godot](https://docs.godotengine.org/en/4.5/classes/class_physicsdirectspacestate3d.html).

Unity `SphereCast` có lưu ý riêng về chồng lấn lúc bắt đầu và bán kính bằng 0; không dùng bán kính 0 như cách thay thế Raycast. Tài liệu cũng lưu ý normal của SphereCast không luôn là normal bề mặt như người dùng mong đợi. Khi dùng normal để căn chỉnh hoặc trượt, cần kiểm tra định nghĩa của kết quả, không mặc định mọi shape cast giống raycast. Xem [Unity 6.0 Physics.SphereCast](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/spherecast).

Các tên API trong bảng là điểm định hướng cho phiên bản nêu rõ, không phải một đoạn tích hợp có thể chép vào dự án. Khi tích hợp, cần đối chiếu thêm đúng kiểu hình, không gian tọa độ, đối tượng nhận truy vấn và thời điểm cập nhật của engine đang dùng. Đặc biệt, đừng đổi transform rồi giả định hệ vật lý chắc chắn đã cập nhật snapshot trước truy vấn nếu chưa kiểm tra lịch đồng bộ của dự án.

## Quan sát và chi phí trong bản chơi thử

Để gỡ lỗi, vẽ đúng thứ đã truy vấn: gốc, điểm cuối, hình ở đầu và ở tâm chạm, mask, collider bị loại, `revision` hoặc số bước vật lý. Vẽ một đường giữa hai điểm không thể cho thấy bề rộng một hộp quét. Dùng màu khác nhau cho “rỗng”, “hit” và “xuất phát chồng lấn”, đồng thời ghi ID của collider và thực thể sở hữu.

Một nhật ký hữu ích có dạng `tick, queryType, origin, delta, size, mask, hitId, fraction, reason`. Lý do “blocked by closed-panel” dễ kiểm chứng hơn “không tương tác được”. Nếu giao diện sáng nhưng lệnh sử dụng bị từ chối, so sánh hai truy vấn ở cùng gốc/anchor và thời điểm, thay vì tăng chiều dài ray một cách mù quáng.

Trong bản thử nhỏ, mã trên kiểm tra mọi collider nên chi phí mỗi query là tuyến tính theo số collider, cộng chi phí sắp xếp các hit. Đó là lựa chọn dễ đọc, không phải triển khai hiệu năng cao. Khi chỉ cần hit gần nhất, có thể giữ hit tốt nhất trong vòng lặp thay vì sắp xếp toàn bộ. Với cảnh lớn, dùng broad phase/cấu trúc tăng tốc của engine để giảm số ứng viên, rồi mới xét chính xác; không viết vòng quét mọi collider cho từng nhân vật mỗi khung hình nếu chưa đo.

Cũng không nên kiểm tra tương tác tối đa hàng nghìn đơn vị khi tầm với chỉ vài đơn vị, hoặc dùng all-hit trong trường hợp nearest-hit đã đủ. Có thể cập nhật gợi ý giao diện ít thường xuyên hơn, nhưng **lệnh thực hiện hành động vẫn phải xác nhận bằng dữ liệu hiện hành**. Một buffer all-hit bị giới hạn có thể bị đầy; kiểm tra hợp đồng API để không nhầm kết quả bị cắt thành danh sách hoàn chỉnh. Đo số query, số ứng viên và thời gian trên nền tảng đích trước khi tối ưu hóa.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ray tâm đi qua nên cho cả xe tiến hết đoạn. | Ray không có bề rộng; mép xe vẫn có thể gặp khối cản. | Quét đúng hình xe và half-extents, rồi giới hạn chuyển dời theo kết quả sweep. Giữ ray cho câu hỏi chọn vật theo đường ngắm. |
| Chỉ overlap ở điểm cuối để kiểm tra cả đường đi. | Một khối cản mỏng ở giữa bị bỏ qua nếu điểm cuối đã ở phía bên kia. | Dùng sweep cho chuyển dời; dùng overlap riêng để xét xuất phát hoặc vị trí đặt xe. |
| Mask picking chỉ gồm `INTERACTABLE`. | Tấm ngăn bị loại khỏi truy vấn, khiến nút sau nó vẫn có vẻ dùng được. | Xét cả `BLOCKER` và `INTERACTABLE`, lấy hit đầu rồi mới kiểm tra hành động. |
| Đẩy gốc ray ra trước thay vì loại bản thân, hoặc để vùng âm thanh chặn chọn. | Query trả collider của chính nhân vật hay trigger không liên quan. | Loại theo chủ sở hữu của toàn bộ collider bản thân và đặt `includeTriggers` rõ ràng cho từng loại query. |
| Dùng `fraction` như số mét, hoặc đặt tâm xe tại điểm tiếp xúc. | Hai trường có đơn vị và ý nghĩa khác nhau; xe có thể dừng sai vị trí hoặc xuyên nửa hình vào khối. | Tính `distance = fraction × length(delta)`; tính tâm từ gốc và chuyển dời, hoặc dùng trường tâm được API định nghĩa riêng. |
| Chuẩn hóa chuyển dời bằng 0 hoặc bỏ hết hit `t=0`. | Có thể chia cho 0; xóa hit ban đầu che mất chồng lấn và lỗi bố trí cảnh. | Xử lý độ dài 0 trước phép chia; phân nhánh kiểm tra ban đầu và phục hồi/từ chối theo chính sách của bộ điều khiển. |
| Lấy phần tử đầu của all-hit và gọi hành động với từng collider. | Thứ tự có thể không bảo đảm; một thực thể nhiều collider có thể bị kích hoạt lặp. | Tìm hit nhỏ nhất theo khoảng cách; nếu cần danh sách thực thể, sắp xếp rồi khử trùng lặp theo owner trước khi áp dụng tác dụng một lần. |
| Nút đã sáng từ khung trước nên mở ngay khi nhận lệnh. | Nút có thể bị tắt, ở ngoài tầm hoặc bị vật mới che trong trạng thái hiện tại. | Xem ID giao diện là ứng viên; kiểm tra lại tính hợp lệ, tầm với và đoạn từ nhân vật tới anchor trên cảnh hiện hành. |

## Bài thực hành

Bốn bài dưới đây là bốn ca độc lập, không cộng dồn với nhau hoặc với cảnh của chương trình. Ghi rõ phép truy vấn, bộ lọc và lý do cho kết quả thay vì chỉ nêu tên hàm.

### 1. Khe mà tâm đi qua được

Cho `O=(0,0)`, `Δ=(8,0)`, xe có half-extents `(0,4;0,6)`. Khối cản có `x=[3;4]`, `y=[0,5;1,5]`. Bỏ qua trigger và bản thân. Tính kết quả ray tâm, thời điểm chạm của hộp quét và tâm dừng khi `skin=0,1`. Không cộng dồn ca này với cảnh trong chương trình.

<details>
<summary>Đáp án gợi ý bài 1</summary>

Ray ở `y=0` không gặp khối. Mở rộng khối theo half-extents được `x=[2,6;4,4]`, `y=[-0,1;2,1]`. Tâm xe gặp biên trái ở `x=2,6`, nên `t=2,6/8=0,325`. Dừng trước chạm `0,1` đơn vị cho tâm `(2,5;0)`. Phải dùng kích thước hộp; ray không thay thế được sweep.

</details>

### 2. Nút ở sau tấm ngăn

Một ray lần lượt đi qua collider bản thân ở khoảng cách 0, vùng phát âm thanh ở khoảng cách 1, tấm ngăn ở khoảng cách 2 và nút ở khoảng cách 3. Bản thân và tấm ngăn thuộc `BLOCKER`, nút thuộc `INTERACTABLE`; vùng âm thanh là trigger. Muốn chọn nút mà không tương tác xuyên tấm ngăn, bạn thiết lập query thế nào? Nếu all-hit trả nút trước trong mảng thì sao?

<details>
<summary>Đáp án gợi ý bài 2</summary>

Loại mọi collider của chủ sở hữu bản thân, bỏ trigger âm thanh theo chính sách này, giữ mask gồm cả `BLOCKER | INTERACTABLE`. Vật gần nhất hợp lệ là tấm ngăn, nên không có ứng viên hành động. Nếu dùng all-hit, sắp theo khoảng cách hoặc tự lấy phần tử nhỏ nhất; thứ tự trong mảng không quyết định vật đầu tiên. Chỉ xét lớp nút là lỗi luật chơi vì nó loại luôn tấm ngăn.

</details>

### 3. Gợi ý vẫn sáng sau khi cảnh thay đổi

Giao diện lưu ID nút ở bước 100. Đến bước 101, nhân vật đã lùi khỏi tầm hoặc một tấm ngăn mới đóng. Người chơi bấm sử dụng. Bạn cần kiểm tra những gì trước khi đổi trạng thái tấm ngăn? Nếu xe đồng thời xuất phát trong khối cản thì sweep không-hit có đủ cho phép di chuyển không?

<details>
<summary>Đáp án gợi ý bài 3</summary>

Đọc trạng thái hiện tại của nhân vật và nút; kiểm tra nút còn tồn tại, được bật, có hành động phù hợp, trong tầm từ đúng gốc và không bị che theo bộ lọc hiện hành. Nếu có camera lệch vai, xác nhận riêng đoạn từ gốc tương tác của nhân vật tới anchor. Chỉ sau đó mới đổi trạng thái một lần theo lệnh được chấp nhận. ID cũ chỉ là ứng viên. Xuất phát chồng lấn là nhánh riêng: overlap/kiểm tra tiếp xúc trước và áp dụng chính sách phục hồi hoặc từ chối, không dựa vào việc sweep không báo hit.

</details>

### 4. Tổng hợp danh sách ứng viên theo thực thể

Một công cụ kiểm tra màn giải đố cần liệt kê các nút nằm trên đoạn ray **trước vật cản đầu tiên**, theo thứ tự gần đến xa. Đây là danh sách chẩn đoán; một lệnh dùng chỉ tác động vào nút gần nhất một lần sau khi xác nhận lại. Chính sách của công cụ là loại owner `cart`, bỏ trigger và xét cả vật cản lẫn nút. Dữ liệu all-hit đầy đủ dưới đây cố ý chưa được sắp xếp; khoảng cách đều tính từ cùng gốc, theo đơn vị thế giới:

| Collider | Owner | Khoảng cách | Lớp | Trigger |
| --- | --- | ---: | --- | --- |
| `button-b-face` | `button-b` | 4 | `INTERACTABLE` | Không |
| `button-a-rim` | `button-a` | 2,1 | `INTERACTABLE` | Không |
| `cart-body` | `cart` | 0 | `BLOCKER` | Không |
| `rail` | `rail` | 3 | `BLOCKER` | Không |
| `sound-zone` | `sound-zone` | 1 | `BLOCKER` | Có |
| `button-a-face` | `button-a` | 2 | `INTERACTABLE` | Không |

Đầu ra cần nộp: chuỗi collider sau lọc và sắp xếp; danh sách owner nút hợp lệ trước vật cản; số lần tối đa một lệnh dùng được tác động tới `button-a`. Nêu thêm chính sách nếu API báo buffer kết quả đã đầy và có khả năng bị cắt. Không coi dữ liệu bị cắt là danh sách đầy đủ.

<details>
<summary>Đáp án gợi ý bài 4</summary>

1. Dùng mask gồm `BLOCKER | INTERACTABLE`, loại owner `cart`, bỏ trigger âm thanh theo chính sách này. Sắp xếp khoảng cách tăng dần cho chuỗi: `button-a-face (2) → button-a-rim (2,1) → rail (3) → button-b-face (4)`.
2. Duyệt đến trước `rail`, khử trùng lặp theo owner, được danh sách `[button-a]`. Hai collider đầu cùng thuộc một nút; `button-b` không được liệt kê vì ở sau vật cản.
3. Một lệnh được chấp nhận chỉ áp dụng tác dụng tới `button-a` **một lần**, sau kiểm tra hiện hành, chứ không hai lần theo hai collider.
4. Khi kết quả có thể bị cắt, đánh dấu chưa đầy đủ; tăng buffer và truy vấn lại trên trạng thái phù hợp, hoặc trả trạng thái chưa thể kết luận. Không quyết định vật gần nhất hay thực hiện hành động từ mảng đó vì vật cản gần hơn có thể chưa được trả về. Nếu API có truy vấn nearest-hit riêng, dùng hợp đồng đó cho quyết định chọn vật và giữ all-hit cho công cụ liệt kê.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao overlap ở điểm cuối không thể chứng minh cả chuyển dời không gặp vật cản?
2. Khi `fraction = 0,25`, bạn còn cần dữ liệu nào để tính khoảng cách tới chạm? Vì sao không thể coi nó là 0,25 đơn vị thế giới?
3. `skin` có thay thế được kiểm tra xuất phát chồng lấn hoặc self-filter không? Giải thích vai trò riêng của chúng.
4. Vì sao đoạn ray từ camera chọn được nút vẫn chưa đủ để chấp nhận lệnh sử dụng của nhân vật?
5. Phép mở rộng AABB trong bài chính xác dưới những giả định nào? Vì sao không áp dụng nguyên xi khi hộp quay trong lúc di chuyển?
6. Một trường `normal` của shape cast có luôn là normal bề mặt và đủ để xây bộ giải trượt không? Cần kiểm tra điều gì trước khi sử dụng?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. **Overlap chỉ kiểm tra một tư thế.** Xe có thể đi xuyên khối mỏng rồi kết thúc ở một chỗ trống; sweep mới kiểm tra hình trên toàn đoạn chuyển dời. Vẫn cần kiểm tra riêng vị trí xuất phát theo hợp đồng engine.
2. Cần **độ dài toàn bộ chuyển dời** theo đúng hợp đồng, rồi tính `distance = fraction × length(delta)`. `fraction` không có đơn vị; cùng 0,25 trên đoạn dài 4 và dài 8 lần lượt là khoảng cách 1 và 2.
3. **Không.** `skin` lùi điểm dừng trước một lần chạm hợp lệ theo đơn vị chiều dài; overlap ban đầu phát hiện tư thế đã không hợp lệ; self-filter loại collider của chính đối tượng. Tăng `skin` không loại bản thân hay giải xuyên lấn.
4. Camera có gốc khác nhân vật, có thể nhìn qua vai hoặc qua một khoảng hở khác. Cần xác nhận nút còn hợp lệ, đo tầm với từ gốc tương tác của nhân vật và kiểm tra đoạn nhân vật tới anchor trên trạng thái hiện hành trước tác dụng.
5. Giả định **xe AABB chỉ tịnh tiến, không quay**, khối cản là AABB đứng yên trong query và tính toán theo mô hình hình học của bài. Khi quay, miền hình chiếm theo thời gian thay đổi; chỉ mở rộng cố định theo half-extents ban đầu không còn mô tả đúng toàn bộ đường quét.
6. **Không được mặc định.** Đọc định nghĩa API cho loại hình và kiểu tiếp xúc, kiểm tra góc, chạm biên ban đầu và nhiều tiếp xúc đồng thời. Một normal được chọn ở góc trong ví dụ không đại diện cả tập tiếp xúc; Unity SphereCast còn có lưu ý normal trả về không luôn là normal bề mặt.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi rõ từng query trả lời câu hỏi chọn vật, quét chuyển dời hay kiểm tra tại chỗ, không dùng chúng thay thế tùy tiện.
- [ ] Kiểm tra gốc, delta, anchor và kích thước đều cùng hệ tọa độ thế giới và cùng đơn vị.
- [ ] Phân biệt kích thước đầy đủ với half-extents, và vẽ cả hình quét khi gỡ lỗi.
- [ ] Mask chọn vật giữ cả vật cản lẫn vật tương tác; kiểm thử một nút nằm sau tấm ngăn.
- [ ] Loại toàn bộ collider thuộc bản thân và quy định trigger rõ ràng cho picking, sweep và cảm biến.
- [ ] Có ca kiểm thử chuyển dời bằng 0, xuất phát chồng lấn và chạm đúng biên ban đầu; không chia cho 0.
- [ ] Tính tâm dừng từ đúng dữ liệu hit và lùi `skin` theo đơn vị chiều dài, không lấy điểm tiếp xúc làm tâm hộp.
- [ ] Không dựa vào thứ tự all-hit chưa bảo đảm; khử trùng owner và xử lý trường hợp buffer bị cắt.
- [ ] Xác nhận lại ứng viên, tầm với và vật cản khi dùng; cảnh thay đổi phải có thể làm lệnh bị từ chối mà không đổi trạng thái.
- [ ] Chạy chương trình mẫu đến thông báo mọi assertion đạt; khi tích hợp, kiểm tra thêm hợp đồng và lịch cập nhật vật lý của đúng engine/phiên bản.

## Chốt lại

Raycast trả lời câu hỏi về một đoạn không có bề dày; sweep trả lời câu hỏi về cả kích thước hình trên một chuyển dời; overlap trả lời câu hỏi về vị trí hiện tại. Chất lượng tương tác không chỉ nằm ở công thức hình học mà còn ở mask, self-filter, trigger, hệ tọa độ, dữ liệu hit và thời điểm xác nhận. Hãy giữ truy vấn tách khỏi tác dụng của luật chơi, và luôn kiểm tra lại ứng viên trên trạng thái có thẩm quyền trước khi hành động.

## Tài liệu tham khảo

- [Godot 4.5: Ray-casting](https://docs.godotengine.org/en/4.5/tutorials/physics/ray-casting.html): tra cách tạo ray từ camera, dùng tọa độ thế giới, loại collider và truy cập physics space đúng thời điểm.
- [Godot 4.5: PhysicsDirectSpaceState3D](https://docs.godotengine.org/en/4.5/classes/class_physicsdirectspacestate3d.html): tra hợp đồng `cast_motion()`, các tỉ lệ an toàn/không an toàn, chồng lấn ban đầu và các query tại chỗ.
- [Unity 6.0: Physics.RaycastAll](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/raycastall): tra tham số mask/trigger và lưu ý thứ tự all-hit không được bảo đảm.
- [Unity 6.0: Physics.SphereCast](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/spherecast): tra ý nghĩa hình quét, giới hạn khi bắt đầu chồng lấn, bán kính bằng 0 và cách diễn giải normal.
