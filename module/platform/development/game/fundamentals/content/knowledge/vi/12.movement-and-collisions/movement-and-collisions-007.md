# Phân lớp va chạm và lọc đối tượng cần kiểm tra

> **Trọng tâm bài học:** Thiết kế lớp, mặt nạ và ma trận để chọn đúng đối tượng cho từng đường tiếp xúc vật lý, cảm biến và truy vấn. **Nguyên tắc cốt lõi:** Bộ lọc chỉ cho phép một ứng viên được xét tiếp; hình học phải xác nhận giao nhau và luật chơi phải xác thực hành động trước khi thay đổi trạng thái.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lớp của đối tượng, mặt nạ lựa chọn, ma trận tương tác, cảm biến và bộ lọc truy vấn.
- Chuyển một số luật chơi bằng lời thành bảng tương tác rõ ràng, không tạo lớp theo từng đối tượng.
- Dùng bitmask để biểu diễn tập loại đối tượng và kiểm tra thành viên đúng cách.
- Tách lọc va chạm vật lý, phát hiện vùng và truy vấn tức thời thành những đường xử lý riêng.
- Xử lý thay đổi bộ lọc khi các đối tượng vẫn đang chồng lấn, đồng thời không phát thưởng lặp.
- Kiểm thử cả trường hợp phải tìm thấy và phải bỏ qua, thay vì chỉ nhìn nhân vật có đi được hay không.

Trong một màn chơi giao kiện hàng, nhân vật phải đứng trên sàn, đẩy được thùng, nhặt được kiện hàng và kích hoạt vùng giao nhận. Bụi trang trí không được chặn đường; vùng giao nhận không được hất nhân vật đi. Nếu mọi vật thể đều kiểm tra mọi vật thể rồi mới loại bằng một chuỗi `if`, nguyên mẫu có thể chạy được nhưng rất khó biết một tương tác biến mất vì hình học, cấu hình hay luật chơi.

Phân lớp va chạm giải quyết câu hỏi **“những loại đối tượng nào có lý do tương tác?”** trước khi đi vào chi tiết hình dạng và phản ứng. Nó không thay thế phép kiểm tra giao nhau, bộ giải vật lý, hay điều kiện nhận thưởng. Một bộ lọc tốt vừa diễn đạt ý đồ thiết kế, vừa giảm những công việc không cần thiết, vừa giúp tìm lỗi có hệ thống.

Bài dùng mặt phẳng 2D và hình tròn để làm rõ các quyết định. Nguyên tắc vẫn áp dụng cho 3D, nhưng không thay thế tài liệu về kiểu body, collider và API của engine đang sử dụng. Bạn cần biết tọa độ, khoảng cách, vòng lặp cập nhật và hàm cơ bản; chưa cần tự viết bộ giải vật lý.

## 1. Ba quyết định khác nhau thường bị gọi chung là “va chạm”

Xét nhân vật đang đứng trong vùng giao nhận và sát một thùng hàng:

1. **Có xét cặp này không?** Nhân vật và thùng thuộc các loại có thể tiếp xúc vật lý; nhân vật và bụi trang trí thì không.
2. **Hình dạng có thực sự giao nhau không?** Hai đối tượng cùng loại hợp lệ nhưng ở hai đầu bản đồ vẫn không va chạm.
3. **Nếu giao nhau, làm gì?** Thùng có thể bị đẩy; vùng giao nhận chỉ phát hiện; kiện hàng chỉ được cộng điểm nếu còn hợp lệ.

Một điều kiện đúng ở bước trước không bảo đảm bước sau đúng. “Mặt nạ có chứa lớp kiện hàng” không có nghĩa là kiện hàng ở gần. “Đang chồng lấn vùng” không có nghĩa nhiệm vụ đã hoàn thành.

| Khái niệm | Câu hỏi chính | Ví dụ trong màn giao kiện |
|---|---|---|
| Lớp, loại hoặc category | Tôi là loại gì trong hệ thống tương tác này? | `PLAYER`, `CRATE`, `PARCEL` |
| Mặt nạ, mask | Tôi muốn xét tập loại nào? | Vùng giao nhận chỉ quan tâm `PLAYER` |
| Ma trận cặp | Hai loại có được xét tiếp xúc vật lý không? | `PLAYER–CRATE`: có; `PLAYER–DECOR`: không |
| Kiểu đáp ứng | Có chặn, chỉ ghi nhận hay bỏ qua? | Thùng chặn; vùng chỉ ghi nhận |
| Bộ lọc truy vấn | Lần tìm kiếm này muốn trả lại đối tượng nào? | Tìm kiện hàng gần nhân vật, bỏ qua collider của chính mình |
| Luật nghiệp vụ của game | Tương tác này có được phép và còn hiệu lực không? | Kiện chưa được nhặt, nhân vật đang hoạt động |

Tên gọi khác nhau giữa các engine. Có engine cho đối tượng thuộc nhiều lớp vật lý, có hệ thống gán một layer cho mỗi GameObject, có engine dùng object channel và trace channel. Không nên suy rằng một công thức bitmask sẽ mô tả mọi loại tương tác trong mọi engine.

### Một đường xử lý để suy nghĩ

```mermaid
flowchart TD
    A[Đối tượng hoặc vùng truy vấn] --> B[Thu hẹp ứng viên theo không gian]
    B --> C[Lọc lớp, trạng thái và ngoại lệ]
    C --> D[Kiểm tra hình dạng chi tiết]
    D --> E{Loại tương tác}
    E --> F[Tiếp xúc vật lý và bộ giải]
    E --> G[Ghi nhận chồng lấn cảm biến]
    E --> H[Trả kết quả truy vấn]
    G --> I[Kiểm tra luật chơi]
    H --> I
    I --> J[Thay đổi trạng thái game hợp lệ]
```

Đây là sơ đồ trách nhiệm, **không phải lời khẳng định thứ tự nội bộ cố định** của engine. Một engine có thể kết hợp bộ lọc vào cấu trúc broad phase, trì hoãn thay đổi đến bước vật lý kế tiếp, hoặc có những đường truy vấn khác nhau. Điều cần giữ là: chỉ làm công việc đắt khi có lý do, và không dùng một kết quả hình học làm toàn bộ quyết định gameplay.

## 2. Thiết kế lớp từ hành vi, không từ tên đối tượng

Hãy ghi các câu tương tác trước khi mở bảng layer trong editor:

- Nhân vật và thùng cần tiếp xúc với thế giới rắn.
- Nhân vật có thể đẩy thùng.
- Kiện hàng cần được phát hiện để nhặt, nhưng trong nguyên mẫu này không chặn nhân vật.
- Cảm biến phát hiện đối tượng quan tâm, không tham gia đẩy vật thể.
- Trang trí thuần hình ảnh không cần collider. Nếu vẫn có collider phục vụ một công cụ riêng, đường vật lý của màn chơi phải bỏ qua nó.

Từ đó chọn sáu loại:

| Tên | Ý nghĩa ổn định | Không dùng để biểu diễn |
|---|---|---|
| `WORLD` | Hình học rắn của màn chơi | Mọi thứ đứng yên bất kể chức năng |
| `PLAYER` | Hình va chạm chính của nhân vật | Từng mã người chơi riêng |
| `CRATE` | Thùng có thể tiếp xúc vật lý | Mỗi màu sơn của thùng |
| `PARCEL` | Kiện có thể được nhặt trong nguyên mẫu | Trạng thái đã nhặt hay chưa |
| `SENSOR` | Hình dùng để phát hiện, không chặn | Tất cả đối tượng có callback |
| `DECOR` | Đối tượng không tương tác trong đường kiểm tra này | Cách sửa nhanh cho mọi lỗi cấu hình |

Không tạo `PLAYER_001`, `PLAYER_002` chỉ để hai nhân vật không tự xét những collider của mình. Mã thực thể, nhóm đội, quyền sở hữu và ngoại lệ cặp thường phù hợp hơn cho các dữ kiện thay đổi theo từng cá thể. Ngược lại, nếu hai loại vật thể có cách tương tác khác nhau trên toàn hệ thống, một lớp hoặc profile riêng có thể là lựa chọn tốt.

### 2.1. Ma trận tiếp xúc vật lý mẫu

Trong mô hình của bài, ma trận sau chỉ quyết định cặp **body–body có được xét hình học tiếp xúc** hay không:

| Với | WORLD | PLAYER | CRATE | PARCEL | SENSOR | DECOR |
|---|---:|---:|---:|---:|---:|---:|
| WORLD | – | Có | Có | Không | Không | Không |
| PLAYER | Có | Không | Có | Không | Không | Không |
| CRATE | Có | Có | Không | Không | Không | Không |
| PARCEL | Không | Không | Không | Không | Không | Không |
| SENSOR | Không | Không | Không | Không | Không | Không |
| DECOR | Không | Không | Không | Không | Không | Không |

Dấu “–” ở `WORLD–WORLD` nghĩa là nguyên mẫu không cần xét cặp này; code coi là không. `CRATE–CRATE` cũng đang tắt để giảm số luật trong ví dụ, **không phải khuyến nghị cho mọi trò chơi đẩy thùng**. Nếu muốn các thùng chặn nhau, phải bổ sung cặp ấy và kiểm thử hành vi xếp, đẩy, kẹt.

Ma trận đối xứng vì ở đây quan hệ tiếp xúc vật lý là quan hệ của cả cặp: `PLAYER–CRATE` và `CRATE–PLAYER` là cùng một quy tắc. Cảm biến và truy vấn không dùng bảng này. Một kiện hàng không tham gia tiếp xúc vật lý vẫn có thể xuất hiện trong truy vấn nhặt đồ.

### 2.2. Một bảng cảm biến riêng

| Cảm biến | Thực thể sở hữu | Mask mục tiêu | Ý định |
|---|---|---|---|
| Vùng giao nhận | `delivery_zone` | `PLAYER` | Biết nhân vật nào ở trong vùng |
| Vùng nhặt của nhân vật | `player` | `PARCEL` | Phát hiện kiện gần nhân vật |

Đây là quan hệ có hướng: “vùng giao nhận thấy nhân vật” không đòi “nhân vật thấy vùng giao nhận”. Trong mô hình này, cảm biến cũng không phát hiện cảm biến khác. Nếu game cần sensor–sensor, hãy thêm thành quy tắc có chủ đích, đừng vô tình bật bằng một mask quá rộng.

## 3. Bitmask: một số nguyên đại diện cho một tập loại

Một bit có thể biểu diễn một loại. Sáu loại tương ứng sáu vị trí bit:

| Loại | Biểu thức | Thập phân | Nhị phân sáu bit |
|---|---|---:|---|
| WORLD | `1 << 0` | 1 | `000001` |
| PLAYER | `1 << 1` | 2 | `000010` |
| CRATE | `1 << 2` | 4 | `000100` |
| PARCEL | `1 << 3` | 8 | `001000` |
| SENSOR | `1 << 4` | 16 | `010000` |
| DECOR | `1 << 5` | 32 | `100000` |

Gộp các loại bằng OR bit (`|`), không bằng OR logic (`||`):

```js
const pickMask = CRATE | PARCEL; // 4 | 8 = 12 = 001100
const hasParcel = (pickMask & PARCEL) !== 0; // true
const hasPlayer = (pickMask & PLAYER) !== 0; // false
```

`&` giữ những bit cùng bật ở cả hai số. Với một mục tiêu chỉ có một bit lớp, `(mask & targetLayer) !== 0` nghĩa là mask chứa loại mục tiêu ấy. Nếu hệ thống cho mục tiêu thuộc nhiều lớp, công thức trên có nghĩa **ít nhất một lớp chung**; nó không có nghĩa mask chứa tất cả các lớp của mục tiêu. Muốn yêu cầu đủ một tập bit, điều kiện là `(mask & requiredBits) === requiredBits`, với ý nghĩa riêng cho trường hợp `requiredBits = 0`.

Ba lỗi dễ bỏ sót:

- **Số thứ tự layer không phải giá trị mask.** Vị trí bit 3 có giá trị `1 << 3 = 8`, không phải 3. Một editor có thể đánh số lớp từ 1 trong khi phép dịch bit bắt đầu từ 0.
- **Mask 0 là tập rỗng.** Nên có cách biểu diễn “không nhận gì” rõ ràng; đừng tự đổi 0 thành “tất cả” bằng `mask || ALL`.
- **Mỗi ngôn ngữ có quy tắc số nguyên riêng.** Các toán tử bitwise thông thường trên JavaScript Number làm việc với số nguyên có dấu 32 bit. Ví dụ chỉ dùng sáu bit thấp, không dịch theo chỉ số tùy ý hay tự nhận là hỗ trợ số lớp vô hạn. Khi cần nhiều bit hơn, chọn kiểu dữ liệu khác và kiểm tra API engine chấp nhận gì.

Trong code sắp tới, một collider chỉ có **một** lớp để giữ ví dụ gọn. Mask được phép có nhiều lớp. Đây là lựa chọn của mô hình học tập, không phải giới hạn chung của va chạm.

## 4. Bốn bộ lọc phải được cấu hình riêng

### 4.1. Lọc cặp vật lý

Đầu vào là hai collider. Câu hỏi là cặp đó có thể tạo tiếp xúc để bộ giải xem xét hay không. Các điều kiện thường gồm: được bật, đúng kiểu đối tượng, không bị loại theo cặp, và được chính sách lớp cho phép. Lọc không tự tính pháp tuyến, độ xuyên hay lực đẩy.

Một số hệ thống hoặc thư viện dùng phép kết hợp category/mask của cả hai phía; hệ thống khác có thêm quy tắc nhóm, override hay response. **Không chép một công thức AND hai chiều từ ví dụ trên mạng rồi coi đó là ngữ nghĩa mặc định của engine.** Bài này tránh sự nhập nhằng bằng một ma trận vật lý đối xứng được định nghĩa công khai.

### 4.2. Lọc cảm biến

Đầu vào là một cảm biến và một mục tiêu. Kết quả là “được phép phát hiện”, rồi mới kiểm tra chồng lấn. Không có phản lực ở đây. Tuy vậy, chỉ đổi một collider thành trigger chưa chắc đã đủ: engine còn có thể yêu cầu kiểu body, thiết lập theo dõi, bật sự kiện hoặc điều kiện khác.

### 4.3. Lọc truy vấn tức thời

Đầu vào là một yêu cầu như “tìm các kiện trong bán kính này”. Mask thuộc về **lần gọi truy vấn**, không nhất thiết là mask của collider nhân vật. Những tùy chọn quan trọng gồm:

- Loại mục tiêu nào được trả về?
- Có lấy cảm biến/trigger không?
- Bỏ qua collider nào hoặc toàn bộ thực thể nào?
- Trả tất cả, một kết quả bất kỳ hay kết quả gần nhất?
- Nếu có giới hạn bộ đệm, làm sao nhận ra kết quả bị đầy hoặc thiếu?

Một truy vấn chồng lấn hình tròn không chứng minh có đường đi, tầm nhìn hay không có tường che. Nếu muốn “kiện gần nhất nhìn thấy được”, hãy tách tìm ứng viên trong phạm vi và kiểm tra vật cản theo API ray/shape cast phù hợp. Không dùng mask để giả lập sự che khuất hình học.

### 4.4. Kiểm tra luật chơi

Sau khi có ứng viên, game vẫn cần kiểm tra đối tượng còn tồn tại, còn hoạt động, chưa được xử lý và có thỏa điều kiện tương tác không. Trong nhiều người chơi, kết quả phía máy khách chỉ là gợi ý; phía có thẩm quyền phải xác thực lại theo trạng thái được tin cậy. Layer không phải cơ chế phân quyền hay chống gian lận.

## 5. Ví dụ hoàn chỉnh: sân giao kiện bằng JavaScript

Đoạn mã dưới đây chạy bằng Node.js, dùng thư viện kiểm thử có sẵn `node:assert/strict`, không cần gói ngoài. Sao chép toàn bộ khối vào một tệp, chẳng hạn `collision-filter-demo.cjs`, rồi chạy `node collision-filter-demo.cjs`.

Đây là **mô phỏng bộ lọc và kiểm tra chồng lấn**, không phải engine vật lý: không tích phân vận tốc, không giải xuyên, không xử lý liên tục cho vật thể nhanh. Tọa độ và bán kính dùng cùng một đơn vị quy ước. Tiếp xúc đúng biên được tính là chồng lấn bằng `<=`; game thực tế cần chọn dung sai phù hợp.

Thiết kế có chủ đích:

- `id` định danh collider; `entityId` định danh thực thể sở hữu. Hai collider của cùng thực thể bị loại khỏi những tương tác tự thân trong mô hình.
- `allowedPairs` dành riêng cho body–body; `targetMask` dành riêng cho cảm biến.
- `queryCircle` có mask riêng và tùy chọn lấy cảm biến riêng.
- Mỗi snapshot có `revision`. Khi thay hình học hoặc chính sách liên quan, tạo revision mới; kết quả truy vấn cũ không được dùng để cộng điểm.
- Snapshot được sao chép và đóng băng ở các mảng/đối tượng mà ví dụ sử dụng. Hai tập nhớ sự kiện và tập đã phát thưởng được quản lý riêng.

```js
"use strict";
const assert = require("node:assert/strict");

const L = Object.freeze({
  WORLD: 1 << 0,
  PLAYER: 1 << 1,
  CRATE: 1 << 2,
  PARCEL: 1 << 3,
  SENSOR: 1 << 4,
  DECOR: 1 << 5,
});
const ALL = Object.values(L).reduce((a, b) => a | b, 0);
const layers = new Set(Object.values(L));
const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

function validLayer(value) {
  assert(layers.has(value), "layer must be one declared category bit");
}
function validMask(value) {
  assert(Number.isInteger(value) && value >= 0 && value <= ALL,
    "mask must use only the six declared low bits");
}
function pairKey(a, b) {
  return a < b ? `${a}:${b}` : `${b}:${a}`;
}
function distanceSquared(a, b) {
  return (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
}
function touches(a, b) {
  return distanceSquared(a, b) <= (a.r + b.r) ** 2;
}
function validCircle(o) {
  assert([o.x, o.y, o.r].every(Number.isFinite),
    "circle values must be finite");
  assert(o.r >= 0, "radius must be nonnegative");
}
function snapshot(objects, allowedPairs, revision) {
  assert(Number.isSafeInteger(revision) && revision >= 0);
  const ids = new Set();
  const copies = objects.map(o => {
    assert(/^[A-Za-z0-9_-]+$/.test(o.id), "invalid collider id");
    assert(/^[A-Za-z0-9_-]+$/.test(o.entityId), "invalid entity id");
    assert(!ids.has(o.id), "duplicate collider id");
    ids.add(o.id);
    validLayer(o.layer);
    validCircle(o);
    assert(typeof o.enabled === "boolean");
    assert(o.kind === "body" || o.kind === "sensor");
    if (o.kind === "sensor") validMask(o.targetMask);
    return Object.freeze({ ...o });
  });
  const keys = allowedPairs.map(([a, b]) => {
    validLayer(a);
    validLayer(b);
    return pairKey(a, b);
  });
  return Object.freeze({
    objects: Object.freeze(copies),
    pairKeys: Object.freeze([...new Set(keys)].sort(compare)),
    revision,
  });
}
function canContact(s, a, b) {
  return a.enabled && b.enabled &&
    a.kind === "body" && b.kind === "body" &&
    a.entityId !== b.entityId &&
    s.pairKeys.includes(pairKey(a.layer, b.layer));
}
function physicalOverlaps(s) {
  const result = new Set();
  for (let i = 0; i < s.objects.length; i++) {
    for (let j = i + 1; j < s.objects.length; j++) {
      const a = s.objects[i], b = s.objects[j];
      if (!canContact(s, a, b) || !touches(a, b)) continue;
      result.add([a.id, b.id].sort(compare).join("|"));
    }
  }
  return result;
}
function sensorOverlaps(s) {
  const result = new Set();
  for (const sensor of s.objects) {
    if (!sensor.enabled || sensor.kind !== "sensor") continue;
    for (const target of s.objects) {
      if (!target.enabled || target.kind !== "body") continue;
      if (sensor.entityId === target.entityId) continue;
      if ((sensor.targetMask & target.layer) === 0) continue;
      if (touches(sensor, target)) {
        result.add(`${sensor.id}->${target.id}`);
      }
    }
  }
  return result;
}
function changes(previous, current) {
  return {
    enter: [...current].filter(k => !previous.has(k)).sort(compare),
    stay: [...current].filter(k => previous.has(k)).sort(compare),
    exit: [...previous].filter(k => !current.has(k)).sort(compare),
  };
}
function step(s, previous = { contacts: new Set(), senses: new Set() }) {
  const contacts = physicalOverlaps(s);
  const senses = sensorOverlaps(s);
  return {
    revision: s.revision,
    events: {
      contacts: changes(previous.contacts, contacts),
      senses: changes(previous.senses, senses),
    },
    memory: { contacts, senses },
  };
}
function queryCircle(s, options) {
  const {
    x, y, r, mask,
    excludeEntityId = null,
    includeSensors = false,
  } = options;
  validCircle({ x, y, r });
  validMask(mask);
  assert(typeof includeSensors === "boolean");
  const area = { x, y, r };
  const hits = s.objects.filter(o =>
    o.enabled &&
    o.entityId !== excludeEntityId &&
    (includeSensors || o.kind !== "sensor") &&
    (mask & o.layer) !== 0 && touches(area, o)
  );
  hits.sort((a, b) =>
    distanceSquared(area, a) - distanceSquared(area, b) ||
    compare(a.id, b.id)
  );
  return Object.freeze({
    revision: s.revision,
    ids: Object.freeze(hits.map(o => o.id)),
  });
}
function collectFirst(s, query, actorEntityId, awardedEntities) {
  assert.equal(query.revision, s.revision, "stale query");
  const actor = s.objects.find(o =>
    o.entityId === actorEntityId && o.enabled &&
    o.kind === "body" && o.layer === L.PLAYER
  );
  if (!actor) return 0;
  const reach = { x: actor.x, y: actor.y, r: 0.8 };
  for (const id of query.ids) {
    const item = s.objects.find(o => o.id === id);
    if (!item || !item.enabled || item.kind !== "body") continue;
    if (item.layer !== L.PARCEL || awardedEntities.has(item.entityId)) continue;
    if (!touches(reach, item)) continue;
    awardedEntities.add(item.entityId);
    return 10;
  }
  return 0;
}

const objects = [
  { id: "wall", entityId: "wall", layer: L.WORLD,
    kind: "body", enabled: true, x: 4, y: 0, r: 0.75 },
  { id: "p_body", entityId: "player", layer: L.PLAYER,
    kind: "body", enabled: true, x: 0, y: 0, r: 0.5 },
  { id: "box", entityId: "box", layer: L.CRATE,
    kind: "body", enabled: true, x: 0.8, y: 0, r: 0.5 },
  { id: "parcel", entityId: "parcel", layer: L.PARCEL,
    kind: "body", enabled: true, x: 0.3, y: 0, r: 0.2 },
  { id: "decor", entityId: "decor", layer: L.DECOR,
    kind: "body", enabled: true, x: 0.1, y: 0, r: 0.1 },
  { id: "zone", entityId: "delivery_zone", layer: L.SENSOR,
    kind: "sensor", enabled: true, x: 0, y: 0, r: 2,
    targetMask: L.PLAYER },
  { id: "p_probe", entityId: "player", layer: L.SENSOR,
    kind: "sensor", enabled: true, x: 0, y: 0, r: 0.8,
    targetMask: L.PARCEL },
];
const pairs = [
  [L.WORLD, L.PLAYER],
  [L.WORLD, L.CRATE],
  [L.PLAYER, L.CRATE],
];
const s1 = snapshot(objects, pairs, 1);
const t1 = step(s1);
assert.deepEqual(t1.events.contacts.enter, ["box|p_body"]);
assert.deepEqual(t1.events.senses.enter,
  ["p_probe->parcel", "zone->p_body"]);

const pick = queryCircle(s1, {
  x: 0, y: 0, r: 0.5, mask: L.CRATE | L.PARCEL,
  excludeEntityId: "player",
});
assert.deepEqual(pick.ids, ["parcel", "box"]);
assert.deepEqual(queryCircle(s1, {
  x: 0, y: 0, r: 0.5, mask: 0,
}).ids, []);
assert.deepEqual(queryCircle(s1, {
  x: 0, y: 0, r: 0.5, mask: L.PLAYER | L.SENSOR,
  excludeEntityId: "player",
}).ids, []);
assert.deepEqual(queryCircle(s1, {
  x: 0, y: 0, r: 0.5, mask: L.PLAYER | L.SENSOR,
  excludeEntityId: "player", includeSensors: true,
}).ids, ["zone"]);
assert.throws(() => queryCircle(s1, {
  x: 0, y: 0, r: 1, mask: 64,
}));

const awarded = new Set();
let score = collectFirst(s1, pick, "player", awarded);
score += collectFirst(s1, pick, "player", awarded);
assert.equal(score, 10); // same parcel cannot award twice
const unchanged = step(s1, t1.memory);
assert.deepEqual(unchanged.events.contacts.stay, ["box|p_body"]);
assert.deepEqual(unchanged.events.senses.enter, []);

// Apply all changes at one simulation boundary; positions do not move.
const changedObjects = objects.map(o => {
  if (o.id === "parcel") return { ...o, enabled: false };
  if (o.id === "zone") return { ...o, targetMask: 0 };
  return o;
});
const s2 = snapshot(changedObjects,
  [[L.WORLD, L.PLAYER], [L.WORLD, L.CRATE]], 2);
const t2 = step(s2, t1.memory);
assert.deepEqual(t2.events.contacts.exit, ["box|p_body"]);
assert.deepEqual(t2.events.senses.exit,
  ["p_probe->parcel", "zone->p_body"]);
assert.equal(t2.memory.contacts.size, 0);
assert.equal(t2.memory.senses.size, 0);
assert.deepEqual(queryCircle(s2, {
  x: 0, y: 0, r: 0.5, mask: L.PARCEL,
}).ids, []);
assert.throws(() => collectFirst(s2, pick, "player", awarded), /stale query/);

console.log("tick 1 contacts:", t1.events.contacts.enter.join(", "));
console.log("tick 1 sensors:", t1.events.senses.enter.join(", "));
console.log("pick query:", pick.ids.join(", "));
console.log("score:", score);
console.log("tick 2 contact exits:", t2.events.contacts.exit.join(", "));
console.log("tick 2 sensor exits:", t2.events.senses.exit.join(", "));
console.log("All assertions passed.");
```

Kết quả mong đợi:

```text
tick 1 contacts: box|p_body
tick 1 sensors: p_probe->parcel, zone->p_body
pick query: parcel, box
score: 10
tick 2 contact exits: box|p_body
tick 2 sensor exits: p_probe->parcel, zone->p_body
All assertions passed.
```

### 5.1. Vì sao thùng tiếp xúc mà kiện hàng không tiếp xúc?

Nhân vật có tâm `(0, 0)`, bán kính `0.5`; thùng có tâm `(0.8, 0)`, bán kính `0.5`. Bình phương khoảng cách là `0.64`, nhỏ hơn bình phương tổng bán kính `1`. Cặp lớp `PLAYER–CRATE` được cho phép, nên cặp xuất hiện trong tập tiếp xúc.

Kiện có tâm `(0.3, 0)`, bán kính `0.2`; nó cũng chồng lấn nhân vật vì `0.09 <= 0.49`. Nhưng ma trận không cho phép `PLAYER–PARCEL`, nên không có tiếp xúc vật lý. Cảm biến `p_probe` và truy vấn nhặt vẫn tìm được kiện. Ba kết quả này nhất quán vì chúng phục vụ ba câu hỏi khác nhau.

### 5.2. Vì sao truy vấn trả cả thùng nhưng chỉ cộng điểm cho kiện?

Mask truy vấn là `CRATE | PARCEL` để minh họa một tập ứng viên rộng hơn hành động cuối cùng. `queryCircle` chỉ biết bộ lọc, hình học và cách sắp xếp. `collectFirst` kiểm tra lại loại kiện, trạng thái bật, thực thể người chơi hợp lệ, tầm với quy ước và việc đã phát thưởng hay chưa. Thùng có thể là ứng viên hợp lệ của truy vấn nhưng không hợp lệ cho hành động nhặt kiện.

Trong một game chỉ cần nhặt kiện, nên dùng mask hẹp `PARCEL` ngay từ đầu. Tuy vậy, vẫn không bỏ kiểm tra gameplay: callback trễ, dữ liệu đã thay đổi hoặc nhiều yêu cầu trong một tick có thể làm một kết quả cũ không còn hợp lệ.

### 5.3. “Gần nhất” ở đây có nghĩa gì?

Ví dụ sắp theo bình phương khoảng cách từ tâm truy vấn đến **tâm collider**, rồi theo `id` để phá hòa. Vì kiện ở `0.3`, thùng ở `0.8`, danh sách là `parcel, box`. Đây không phải khoảng cách tới bề mặt gần nhất. Với hai collider có bán kính rất khác nhau, hai tiêu chí có thể cho thứ tự khác nhau. Hãy đặt tên và kiểm thử đúng tiêu chí game cần.

Truy vấn cũng trả **tất cả** kết quả phù hợp trong mô hình, không có bộ đệm giới hạn. Khi chuyển sang API engine có giới hạn số hit, cần xử lý giới hạn đó; không được mặc định “mảng đầu tiên đã là toàn bộ các đối tượng gần nhất”.

### 5.4. Hai kiểu định danh tránh lỗi tự va chạm và thưởng lặp

`p_body` và `p_probe` là hai collider khác nhau nhưng cùng `entityId = player`. Loại theo mã collider đơn lẻ có thể vẫn để một collider khác của chính nhân vật xuất hiện trong truy vấn. Vì thế ví dụ dùng `excludeEntityId` cho yêu cầu “bỏ qua bản thân”.

Tập `awardedEntities` lưu mã thực thể kiện, không lưu mã collider. Nếu một kiện có hai collider và cả hai đều được trả lại, vẫn chỉ cộng điểm một lần. Đây là quy tắc idempotent: xử lý lại cùng tương tác hợp lệ không làm nhân đôi tác dụng. Trong game có tái sử dụng đối tượng hoặc tái sinh kiện, phải chọn định danh vòng đời phù hợp, chẳng hạn mã thực thể kèm số thế hệ; không giữ một ID cũ mãi rồi vô tình cấm nhặt kiện mới.

## 6. Thay đổi bộ lọc khi đang chồng lấn

Một lỗi thường gặp là bật trạng thái “đi xuyên thùng” khi nhân vật đang tì vào thùng. Nếu chỉ sửa mask trong một callback nhưng vẫn giữ danh sách “đang tiếp xúc”, UI hoặc gameplay có thể tin rằng hai bên còn chạm nhau. Ngược lại, nếu tắt một vùng mà trông chờ chắc chắn engine sẽ gửi đúng một sự kiện `exit`, logic có thể bị treo khi vật thể bị hủy, tắt hoặc chuyển scene.

Mô hình trong bài chọn quy ước sau:

1. Thu các yêu cầu thay đổi trong tick hiện tại.
2. Tại một ranh giới mô phỏng rõ ràng, tạo snapshot mới, tăng revision.
3. Tính tập quan hệ hợp lệ mới.
4. So với tập trước: mới có là `enter`, giữ nguyên là `stay`, không còn là `exit`.
5. Xử lý sự kiện bằng thao tác có thể chống lặp; dọn các tham chiếu đã hết hiệu lực.

Ở tick 2, không tọa độ nào thay đổi. Tuy nhiên:

- Xóa cặp `PLAYER–CRATE` làm tập tiếp xúc không còn `box|p_body`.
- Đổi mask của `zone` thành 0 làm vùng không còn thấy nhân vật.
- Tắt kiện làm cảm biến nhặt không còn thấy kiện và truy vấn mới không trả nó.

Do đó vẫn có các `exit` về **quan hệ hợp lệ**, không nhất thiết là “hai hình đã rời nhau”. Nếu cần phân biệt, sự kiện của hệ thống gameplay có thể thêm lý do như `disabled`, `filter_changed`, `destroyed`, `separated`.

Quy ước diff tập ở ví dụ là thứ chúng ta tự định nghĩa, **không phải cam kết về callback của mọi engine**. Khi dùng engine, cần kiểm tra điều gì xảy ra khi đổi layer, mask, trạng thái collider, hủy đối tượng, teleport và dỡ scene. Nên có đường dọn trạng thái rõ ràng khi đối tượng kết thúc vòng đời, không chỉ dọn từ callback tách hình.

### 6.1. Revision giải quyết gì và chưa giải quyết gì?

Kết quả `pick` được lấy ở revision 1. Sau khi kiện bị tắt ở revision 2, dùng lại kết quả ấy gây lỗi `stale query`. Cách này giúp phát hiện dùng nhầm dữ liệu qua ranh giới trạng thái trong mô hình đồng bộ đơn giản.

Nó không tự xử lý đồng thời, không đồng bộ mạng và không thay thế giao dịch nhận thưởng. Trong hệ thống thực tế:

- Quy ước rõ thay đổi nào làm tăng revision liên quan.
- Đừng sửa vật thể ở giữa truy vấn mà vẫn gắn cùng revision.
- Với xử lý bất đồng bộ, kiểm tra trạng thái hiện tại khi áp dụng kết quả hoặc hủy tác vụ lỗi thời.
- Nếu hai yêu cầu nhặt đến cùng lúc, phía có thẩm quyền cần thao tác “chưa nhặt → đã nhặt” nguyên tử trước khi trả thưởng.

Đối với nguyên mẫu một người chơi, một hàng đợi thay đổi tại tick boundary và tập đã xử lý thường dễ hiểu hơn nhiều callback sửa chéo nhau.

## 7. Hiệu năng: loại ít việc thừa, nhưng phải đo đúng

Nếu có `n` collider và xét mọi cặp không trùng, số cặp là `n(n - 1) / 2`. Với 1.000 collider, có 499.500 cặp tiềm năng. Ma trận lớp có thể loại rất nhiều cặp không liên quan, nhưng **không biến vòng lặp mọi cặp thành thuật toán tốt cho mọi quy mô**.

Code mẫu vẫn duyệt mọi cặp nên có chi phí vòng lặp bậc hai. Lợi ích ở đây là tránh gọi `touches` với cặp bị loại và biểu diễn chính sách rõ ràng. Một engine thực dùng cấu trúc không gian để thu hẹp ứng viên; hiệu quả của lớp còn tùy cách broad phase, chuyển động, mật độ và backend hoạt động.

Một cách đo hữu ích cho nguyên mẫu:

| Chỉ số | Cho biết điều gì | Cách đọc sai cần tránh |
|---|---|---|
| Số collider đang bật theo loại | Nguồn ứng viên | Đồng nhất số node hiển thị với số collider |
| Số cặp hoặc ứng viên broad phase | Áp lực từ không gian | Cho rằng mọi ứng viên đều tạo tiếp xúc |
| Số cặp qua bộ lọc | Bộ lọc có hẹp đúng không | Giảm về 0 rồi coi là tối ưu dù hỏng gameplay |
| Số phép kiểm tra hình học chi tiết | Công việc còn lại | Chỉ đo thời gian hàm mask rất nhỏ |
| Số sự kiện được xử lý | Gánh nặng logic game | Gộp thời gian vật lý và cập nhật UI thành một lỗi |
| Thời gian bước vật lý và truy vấn | Chi phí cuối cùng | Kết luận từ một frame đơn lẻ |

Đo trong cùng scene, cùng quỹ đạo di chuyển, cùng số đối tượng và cùng cấu hình. Đối chiếu cả hành vi trước/sau tối ưu. Một mask quá hẹp có thể làm profiler đẹp hơn chỉ vì game không còn kiểm tra điều đáng lẽ phải kiểm tra.

Không tạo collider cho hạt bụi chỉ để rồi phải lọc bỏ, nếu chúng không phục vụ bất kỳ tương tác nào. Không chạy truy vấn tầm gần từng frame cho mọi vật thể nếu hành vi chỉ cần cập nhật theo tick hoặc theo một sự kiện có tần suất thấp hơn. Tối ưu bắt đầu từ nhu cầu của game, không chỉ từ phép toán bit.

## 8. Đưa mô hình vào engine mà không đổi nhầm ý nghĩa

### Godot

Trong `CollisionObject2D`, `collision_layer` biểu diễn các lớp đối tượng thuộc về, còn `collision_mask` chọn các lớp nó quét. Đối với truy vấn trực tiếp, kiểm tra các tham số của đúng lớp query, bao gồm mask và danh sách loại trừ; đừng mặc định nó tự kế thừa toàn bộ cấu hình của nhân vật. Số thứ tự lớp trên API hỗ trợ bật/tắt từng lớp cần được phân biệt với giá trị bitmask. Xem [CollisionObject2D](https://docs.godotengine.org/en/stable/classes/class_collisionobject2d.html) và [giới thiệu vật lý của Godot](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html).

Khi chuyển ví dụ, body chính và vùng cảm biến nên là những thành phần được cấu hình đúng vai trò. Đọc tài liệu về body/area đang chọn, không suy công thức kết hợp hai phía chỉ từ tên “mask”.

### Unity

Layer Collision Matrix quyết định các layer có thể tiếp xúc trong hệ thống vật lý liên quan. Cấu hình Physics 3D và Physics 2D là hai đường riêng, nên sửa một bảng không có nghĩa bảng kia cũng đổi. Layer của GameObject và LayerMask nhiều bit dùng trong truy vấn là hai khái niệm cần phân biệt; cài đặt include/exclude hoặc các override ở thành phần còn có thể ảnh hưởng kết quả. Xem [Layer-based collision detection](https://docs.unity.com/en-us/engine/6000.6/manual/physics-section/physics-overview/collision-section/collision-detection/layer-based-collision) và [Physics 2D settings](https://docs.unity3d.com/6000.0/Documentation/Manual/class-Physics2DSettings.html).

Khi một prefab có nhiều GameObject con mang collider, kiểm tra layer của chính những GameObject đó, không chỉ layer của object gốc. Với truy vấn, đọc đúng overload về trigger, mask và kiểu kết quả trả về.

### Unreal Engine

Unreal phân biệt object type với trace channel và có response như Ignore, Overlap, Block. Một profile gom nhiều thiết lập liên quan; cấu hình trace không đồng nghĩa cấu hình tiếp xúc vật lý. Vì vậy, không ánh xạ máy móc “mask cảm biến” của ví dụ thành “block mọi kênh”. Xem [Collision Response Reference](https://dev.epicgames.com/documentation/unreal-engine/collision-response-reference-in-unreal-engine) và [Traces overview](https://dev.epicgames.com/documentation/unreal-engine/traces-in-unreal-engine---overview).

Khi chuyển nguyên mẫu giữa engine hoặc backend, hãy lập bảng ánh xạ **ý định** trước: ai chặn ai, ai phát hiện ai, truy vấn nào thấy loại gì, ngoại lệ nào áp dụng. Sau đó mới ánh xạ sang thuộc tính và API cụ thể của phiên bản dự án. Các liên kết tài liệu có thể trỏ đến phiên bản mới hơn dự án; dùng bộ chọn phiên bản trên trang trước khi sao chép API.

## 9. Quy trình tìm lỗi: hỏi “bị loại ở cổng nào?”

Giả sử vùng giao nhận không nhận nhân vật. Đừng bật “tất cả layer” ngay rồi để nguyên. Ghi một dấu vết ngắn theo thứ tự:

1. **Đối tượng có tồn tại và được bật không?** Kiểm tra lifecycle, scene, trạng thái collider và phiên bản dữ liệu đang đọc.
2. **Đúng collider không?** Hình hiển thị, collider chính và sensor có thể là các thành phần khác nhau.
3. **Lớp thực tế là gì?** In tên lớp cùng giá trị số; đừng chỉ in con số `2` mà không biết đó là chỉ số hay bit.
4. **Đường kiểm tra nào?** Tiếp xúc vật lý, chồng lấn cảm biến hay truy vấn tức thời?
5. **Bộ lọc có cho phép không?** Kiểm tra mask, ma trận, response, loại đối tượng, ngoại lệ tự thân và danh sách ignore.
6. **Hình học có giao nhau không?** Vẽ collider hoặc vùng query tại đúng tick, đúng hệ tọa độ.
7. **Sự kiện hay kết quả có tới logic game không?** Callback có được đăng ký và đối tượng nhận còn hoạt động không?
8. **Luật game có từ chối hợp lệ không?** Kiện đã nhặt, người chơi không hoạt động, dữ liệu lỗi thời hoặc nhiệm vụ chưa sẵn sàng?

Log hữu ích có thể là:

```text
tick=120 revision=7 path=sensor sensor=delivery_zone target=p_body
sensor_mask=PLAYER target_layer=PLAYER enabled=true same_entity=false
filter=PASS geometry=PASS gameplay=REJECT reason=delivery_not_ready
```

Log này chỉ ra hệ vật lý đã làm đúng, luật giao nhận đang từ chối. Nếu chỉ in “không nhận”, bạn rất dễ sửa nhầm mask.

## Lỗi thường gặp và cách sửa

Dùng dấu vết từng cổng ở trên để xác nhận nguyên nhân, rồi sửa đúng đường tương tác thay vì bật tất cả lớp. Mỗi ca dưới đây cần có test tái hiện và kết quả mong đợi rõ ràng.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể | Cách kiểm chứng nhỏ |
|---|---|---|---|
| Nhìn thấy vật nhưng query không trả, rồi sửa bừa ma trận vật lý | Mask, tùy chọn lấy sensor, trạng thái hoặc hình query không khớp; chỉnh nhầm đường không khắc phục kết quả | In lớp thực tế và mask của chính lần query; sửa mask, `includeSensors` hoặc kích thước query theo yêu cầu | Chạy một query với một mục tiêu đã biết và vẽ vùng ở đúng tick |
| Sensor đẩy nhân vật | Collider đang có vai trò body hoặc response Block; vùng phát hiện thành vật cản | Đổi thành sensor/trigger hoặc response Overlap phù hợp engine; vẫn cấu hình mask và điều kiện phát sự kiện riêng | Nhân vật đi xuyên vùng nhưng vẫn có sự kiện phát hiện đúng loại |
| Nhân vật bắt gặp collider của mình | Chỉ loại một collider, không loại thực thể; collider con còn lọt vào kết quả | Loại theo `entityId` trong mô hình hoặc danh sách collider thuộc chủ sở hữu trong API engine | Cho cùng nhân vật hai collider; cả hai đều bị query tự thân bỏ qua |
| Nhặt một kiện được hai lần | Dùng callback làm quyền nhận thưởng duy nhất; nhiều collider hoặc nhiều yêu cầu tạo tác dụng lặp | Kiểm tra rồi đánh dấu thực thể đã nhận trước khi cộng điểm; dùng định danh vòng đời nếu tái sinh | Gọi hành động hai lần trước khi xóa hình; tổng điểm kiện vẫn là 10 |
| Thay mask rồi UI vẫn hiện “đang ở vùng” | Cache overlap chưa được dọn dù quan hệ hợp lệ đã mất | Áp thay đổi ở tick boundary, tính diff tập mới hoặc chủ động dọn trạng thái theo hợp đồng engine | Tắt mask vùng trong lúc đứng yên; quan hệ biến mất và UI được xóa |
| Tắt tiếp xúc vật lý rồi cho rằng query cũng phải bỏ qua vật | Cấu hình query và mô phỏng khác nhau; kết quả truy vấn vẫn có thể hợp lệ | Xác định vật cần ngừng chặn hay ngừng được tìm thấy; cập nhật riêng ma trận, query mask hoặc trạng thái bật đúng ý định | Kiểm tra từng đường với cùng vật thể, ghi rõ đường nào phải còn thấy |
| Đổi scene rồi còn tham chiếu cũ | Chỉ dọn từ exit hình học; hủy hoặc dỡ scene không bảo đảm callback theo giả định | Dọn bộ nhớ quan hệ khi kết thúc vòng đời và từ chối kết quả query có revision lỗi thời | Thêm test hủy, dỡ scene và áp lại query cũ; không còn UI hay thưởng dựa trên tham chiếu cũ |
| Bật một lớp mới làm nhiều vật đổi hành vi | Default response hoặc profile quá rộng tự nhận loại mới | Bổ sung hàng/cột vào bảng ý định, cấu hình rõ response và kiểm tra cả cặp được phép lẫn bị cấm | So sánh bảng tương tác trước/sau thêm loại; chỉ những cặp đã phê duyệt được đổi |

## Bài thực hành

### Bài 1: Tính mặt nạ, không đoán theo tên

Dùng đúng sáu bit trong bài. Một truy vấn cần nhận `WORLD`, `CRATE`, `PARCEL`, không nhận các loại khác.

1. Viết biểu thức mask và giá trị thập phân.
2. Tính kết quả của `mask & PLAYER` và `mask & PARCEL`.
3. Nếu lập trình viên truyền số `3` vì muốn chọn “lớp số 3”, truy vấn sẽ chọn những loại nào trong cách mã hóa này?
4. Vì sao `mask || ALL` làm sai trường hợp người thiết kế cố ý chọn tập rỗng?

### Bài 2: Phân loại cặp trước khi kiểm tra hình học

Tạo bốn đối tượng trong một snapshot mới, tất cả được bật và khác `entityId`:

- A: body `PLAYER`, tâm `(0, 0)`, bán kính `0.5`.
- B: body `CRATE`, tâm `(1, 0)`, bán kính `0.5`.
- C: body `PARCEL`, tâm `(0.2, 0)`, bán kính `0.1`.
- S: sensor `SENSOR`, tâm `(0, 0)`, bán kính `1`, `targetMask = PARCEL`.

Dùng ma trận vật lý của bài. Hãy liệt kê tập tiếp xúc vật lý và tập cảm biến. Nêu rõ trường hợp đúng biên có được tính không. Sau đó đổi `S.targetMask` thành `PLAYER | CRATE` và giữ nguyên mọi tọa độ: tập nào đổi, tập nào không?

### Bài 3: Hai collider, một kiện

Dùng độc lập dữ liệu ban đầu `objects` và `pairs` của sản phẩm mẫu, thêm body `id = parcel_shell`, `entityId = parcel`, `layer = PARCEL`, `enabled = true`, tâm `(0.35, 0)`, bán kính `0.1`. Tạo snapshot revision 3; truy vấn tâm `(0, 0)`, bán kính `0.5`, mask gồm `CRATE` và `PARCEL`, loại thực thể `player`. Bắt đầu bằng tập nhận thưởng rỗng và không đổi hàm `collectFirst`.

- Liệt kê chính xác danh sách ID query theo thứ tự của hàm.
- Gọi `collectFirst` ba lần trên cùng snapshot và query; ghi điểm mỗi lần và tổng điểm. Tổng cho thực thể kiện phải là 10.
- Giải thích tại sao tập đã nhận thưởng phải dùng `entityId`, và sẽ cần gì nếu thực thể đó được tái sinh như một kiện hoàn toàn mới.

### Bài 4: Đổi chính sách trong khi đứng yên

Dùng độc lập snapshot ban đầu `s1` và bộ nhớ `t1.memory`, tạo snapshot revision 2 chỉ đổi `zone.targetMask = 0`, giữ nguyên các cặp vật lý và mọi đối tượng khác. Hãy dự đoán `enter/stay/exit` cho hai tập. Sau đó dùng kết quả query của snapshot cũ trên snapshot mới: ví dụ sẽ làm gì, và vì sao chọn quy tắc chặt này dù kiện chưa di chuyển?

### Tự đối chiếu sau khi làm

<details>
<summary>Mở gợi ý và kết quả</summary>

**Bài 1:** `WORLD | CRATE | PARCEL = 1 | 4 | 8 = 13`, nhị phân `001101`. `13 & 2 = 0`, `13 & 8 = 8`. Giá trị `3 = 000011` chọn `WORLD` và `PLAYER`, không chọn `CRATE`. Biểu thức `0 || ALL` trả `ALL` vì 0 là falsy, làm tập rỗng thành tập tất cả.

**Bài 2:** Tiếp xúc vật lý chỉ có `A–B`. Khoảng cách A–B đúng bằng tổng bán kính nên được tính. A–C giao nhau về hình học nhưng không qua ma trận; B–C cũng không được ma trận cho phép. Sensor ban đầu có `S→C`. Sau đổi mask, sensor có `S→A` và `S→B`: B cách S một đơn vị, tổng bán kính là `1.5`. Tập tiếp xúc vật lý vẫn chỉ có `A–B` vì mask sensor không sửa ma trận.

**Bài 3:** Query trả `["parcel", "parcel_shell", "box"]`, vì khoảng cách tâm lần lượt là `0.3`, `0.35`, `0.8` và cả ba hình đều chạm vùng query. Ba lần gọi cho điểm `10, 0, 0`, tổng 10. Query hoạt động ở cấp collider nên cả hai ID của kiện xuất hiện. Lần xử lý đầu thêm một `entityId` kiện vào `awardedEntities`; các lần sau bỏ qua mọi collider cùng thực thể đó. Nếu kiện mới tái dùng ID cũ, cần quy ước vòng đời, chẳng hạn ID mới hoặc generation mới, rồi dọn dữ liệu theo quy ước ấy.

**Bài 4:** Tiếp xúc `box|p_body` chuyển sang `stay`; không có contact enter hoặc exit. Cảm biến `zone->p_body` là exit, `p_probe->parcel` là stay, không có sensor enter. `collectFirst` từ chối query cũ vì revision khác. Quy tắc này có thể bảo thủ nhưng dễ kiểm chứng: mọi kết quả gắn snapshot đều phải được dùng cùng snapshot hoặc truy vấn lại. Một hệ thống lớn hơn có thể dùng revision theo miền dữ liệu để tránh vô hiệu hóa quá rộng, nhưng phải chứng minh miền phụ thuộc là đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ma trận tiếp xúc trong mô hình là đối xứng, nhưng quan hệ sensor phát hiện mục tiêu lại có hướng?
2. Một mục tiêu thuộc nhiều lớp có chung một bit với mask. Điều kiện giao bit khác 0 chứng minh được gì và chưa chứng minh được gì?
3. Vì sao đổi mask khi đứng yên vẫn có thể tạo sự kiện exit trong mô hình, dù không có hình nào tách ra?
4. Truy vấn chồng lấn trả lại kiện hàng ở phía sau tường. Đây có nhất thiết là lỗi bộ lọc không, và muốn kiểm tra nhìn thấy cần thêm bước nào?
5. Vì sao giảm mạnh số phép kiểm tra hình học chưa đủ để kết luận vòng lặp mọi cặp đã mở rộng tốt khi tăng số collider?
6. Vì sao cùng một revision không thể được dùng như bằng chứng rằng yêu cầu nhặt từ máy khách đã được cấp quyền trong game nhiều người?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra</summary>

**Câu 1:** Tiếp xúc body–body là quyết định của cả cặp nên đảo hai đầu không đổi luật. Sensor dùng mask của bên quan sát để chọn mục tiêu; việc vùng thấy nhân vật không đòi nhân vật cũng phải có cảm biến thấy vùng.

**Câu 2:** Nó chứng minh có ít nhất một lớp chung, không chứng minh mask chứa toàn bộ lớp của mục tiêu. Nếu thiết kế cần đủ một tập bit, dùng so sánh giao bit bằng chính tập bit yêu cầu và định nghĩa riêng ý nghĩa tập rỗng; vẫn phải kiểm tra hình học sau bộ lọc.

**Câu 3:** Exit ở đây là hiệu giữa tập quan hệ hợp lệ cũ và mới. Đổi mask có thể xóa một quan hệ mà không đổi tọa độ; do đó exit không đồng nghĩa hai hình vừa rời nhau. Hợp đồng callback của engine cần được kiểm tra riêng.

**Câu 4:** Không nhất thiết: truy vấn chồng lấn chỉ xét bộ lọc và vùng hình học, không chứng minh không bị che khuất. Sau khi lấy ứng viên, thực hiện ray/shape cast kiểm tra vật cản theo quy tắc nhìn thấy trước khi cho phép hành động.

**Câu 5:** Hai vòng lặp vẫn thăm số cặp tỷ lệ với bình phương số collider dù nhiều cặp bị loại trước phép tính hình học. Cần đo cả số ứng viên, số cặp qua lọc và thời gian bước; cấu trúc không gian mới giúp giảm ứng viên khi phù hợp phân bố scene, không chỉ đổi mask.

**Câu 6:** Revision trong ví dụ chỉ phát hiện sử dụng kết quả khác snapshot, không cung cấp thẩm quyền hay chống giả mạo. Phía có thẩm quyền vẫn phải kiểm tra danh tính người yêu cầu, trạng thái hiện tại, tầm tương tác và chuyển trạng thái chưa nhặt sang đã nhặt chống lặp trước khi thưởng.

</details>

## Checklist nghiệm thu

- [ ] Viết bảng ý định phân biệt rõ ai chặn ai, ai phát hiện ai và mỗi truy vấn muốn tìm loại nào.
- [ ] Kiểm tra giá trị lớp là một bit hợp lệ trong mô hình; mask chỉ chứa các bit đã khai báo và giữ đúng ý nghĩa mask 0.
- [ ] Kiểm thử ít nhất một cặp body được phép và một cặp bị loại dù chúng thực sự chồng lấn.
- [ ] Kiểm thử sensor chỉ ghi nhận mục tiêu đúng mask, không tạo phản lực, và không vô tình phát hiện collider của chính chủ sở hữu.
- [ ] Kiểm thử query với tùy chọn lấy/bỏ sensor, loại thực thể bản thân và tiêu chí sắp xếp kết quả đã công bố.
- [ ] Xác nhận trường hợp hai đường tròn tiếp xúc đúng biên tuân theo quy ước nhỏ hơn hoặc bằng của ví dụ.
- [ ] Đổi mask hoặc tắt collider khi đang chồng lấn; kiểm tra enter/stay/exit và UI không giữ quan hệ lỗi thời.
- [ ] Gọi nhận thưởng lặp và thử kiện nhiều collider; mỗi thực thể của cùng vòng đời chỉ nhận một lần.
- [ ] Dùng query khác revision và dữ liệu hình học không hữu hạn trong test; xác nhận bị từ chối thay vì âm thầm trả kết quả sai.
- [ ] Đo số cặp, số phép kiểm tra hình học và thời gian trong cùng scene trước/sau tối ưu; đồng thời kiểm tra tương tác cần thiết không mất.
- [ ] Khi chuyển sang engine, xác nhận đúng hệ vật lý 2D/3D, body/trigger, profile và phiên bản API thay vì sao chép trực tiếp công thức của mô hình.

## 10. Ghi nhớ khi thiết kế nguyên mẫu tiếp theo

Bắt đầu bằng những câu tương tác, không bằng một mask có tất cả bit bật. Giữ rõ ba đường: **tiếp xúc vật lý, phát hiện cảm biến và truy vấn**. Lớp nói đối tượng thuộc nhóm nào; mask nói lần kiểm tra muốn chọn nhóm nào; phản ứng nói điều gì xảy ra khi hình học thỏa điều kiện; luật game quyết định thay đổi trạng thái nào được phép.

Một bộ lọc đáng tin cậy phải kiểm thử được cả “có thấy” và “phải bỏ qua”, có cách xử lý thay đổi trong lúc chồng lấn, có định danh đúng cấp collider/thực thể và không phụ thuộc vào việc callback chỉ đến một lần. Tối ưu chỉ có giá trị khi những tương tác cần thiết của game vẫn được giữ nguyên.

## Tài liệu tham khảo

- [Godot: Physics introduction](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html): tổng quan đối tượng vật lý và cách dùng lớp/mặt nạ trong Godot.
- [Godot: CollisionObject2D](https://docs.godotengine.org/en/stable/classes/class_collisionobject2d.html): tham chiếu thuộc tính và API lớp/mặt nạ cho đối tượng 2D.
- [Unity: Layer-based collision detection](https://docs.unity.com/en-us/engine/6000.6/manual/physics-section/physics-overview/collision-section/collision-detection/layer-based-collision): ma trận tương tác theo layer của hệ vật lý.
- [Unity: Physics 2D settings](https://docs.unity3d.com/6000.0/Documentation/Manual/class-Physics2DSettings.html): cấu hình riêng của vật lý 2D, gồm Layer Collision Matrix.
- [Unreal Engine: Collision Response Reference](https://dev.epicgames.com/documentation/unreal-engine/collision-response-reference-in-unreal-engine): kiểu đối tượng, profile và response.
- [Unreal Engine: Traces overview](https://dev.epicgames.com/documentation/unreal-engine/traces-in-unreal-engine---overview): phân biệt trace theo channel và theo object type.
