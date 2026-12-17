# Phân biệt va chạm vật lý, trigger và truy vấn không gian

> **Trọng tâm bài học:** Phân biệt vật cản cần phản ứng chuyển động, trigger theo dõi quan hệ chồng lấp và query chỉ trả lời câu hỏi hình học. **Nguyên tắc cốt lõi:** Chọn cơ chế từ hệ quả được phép, rồi tách bằng chứng hình học khỏi quyền thay đổi điểm, nhiệm vụ hoặc trạng thái trò chơi.

## Mục tiêu học tập

- Phân biệt phát hiện hình học, phản ứng chuyển động, sự kiện trigger và kết quả truy vấn.
- Chọn collider vật cản, vùng cảm biến hoặc phép query theo yêu cầu hành vi cụ thể.
- Mô tả bộ lọc, thời điểm đọc, quy ước biên và quyền ghi trạng thái của mỗi tương tác.
- Kiểm tra rằng query không tự gây phản ứng vật lý hay cấp phần thưởng.
- Xử lý ở trong vùng lâu, đi vào lại, kết quả bị che và đóng phiên mà không phát sinh tác dụng phụ lặp.

Một nhân vật dừng lại trước tường, đi xuyên qua vùng nhận nhiệm vụ và nhìn thấy biểu tượng “có thể tương tác” đều liên quan đến hình học. Tuy nhiên, ba hành vi này không cần cùng một cơ chế. Nếu dùng callback chạm để xử lý mọi thứ, trò chơi dễ xuất hiện vật phẩm cản đường, vùng phát hiện đẩy nhân vật hoặc truy vấn ngắm chọn làm thay đổi điểm số.

Bài học đặt trọng tâm vào **hợp đồng giữa phép phát hiện và hệ quả**. Ta cần biết cái gì được phép cản chuyển động, cái gì chỉ theo dõi quan hệ chồng lấp, và cái gì là câu hỏi tức thời mà một hệ thống chủ động đặt ra. Các ví dụ dùng game nguyên mẫu 2D; những khái niệm tương ứng vẫn hữu ích trong 3D nhưng không đồng nghĩa có thể trộn API vật lý 2D với 3D.

## 1. Cùng một hình dạng, ba hợp đồng khác nhau

### 1.1. Phát hiện và phản ứng không phải một việc

**Phát hiện va chạm** trả lời câu hỏi hình học: hai dạng có giao nhau không, ở đâu, theo hướng nào, hoặc khi nào chúng sẽ chạm trong một chuyển động. **Phản ứng va chạm** quyết định điều gì thay đổi sau phát hiện đó.

Trong một mô phỏng rigid body, bộ giải có thể tính xung lực, vận tốc và ma sát từ các tiếp xúc. Với một bộ điều khiển động học, mã điều khiển có thể cắt ngắn độ dời, trượt theo bề mặt hoặc từ chối bước đi. Vì vậy, “có va chạm vật lý” không đồng nghĩa “luôn có hai vật bật ra bằng lực”.

Ví dụ, xe giao thư có thể đi với vận tốc do người chơi chọn nhưng không được xuyên tường. Bộ điều khiển cần thông tin cản đường rồi áp dụng chính sách dừng/trượt. Dùng một `RigidBody` động hoàn toàn hay một controller động học là quyết định về mô hình chuyển động; cả hai vẫn cần hợp đồng tương tác với vật cản.

### 1.2. Trigger là vùng phát hiện có vòng đời quan hệ

**Trigger**, hay vùng cảm biến, phát hiện đối tượng đi vào, ở trong hoặc đi ra mà bản thân vùng ấy không được dùng như một vật đặc cản đường. Vùng nhận nhiệm vụ có thể phát hiện xe đã vào bến, nhưng không nên đẩy xe ra khỏi bến.

Trigger thường duy trì một quan hệ qua nhiều bước mô phỏng:

```text
chưa chồng lấp → bắt đầu chồng lấp → vẫn chồng lấp → kết thúc chồng lấp
```

Một số engine còn cho vùng ảnh hưởng trọng lực, lực cản hoặc âm thanh. Đó là tính năng bổ sung được bật có chủ đích; không nên kết luận mọi trigger đều hoàn toàn vô tác dụng với mô phỏng. Điều cần bảo vệ ở đây là **không tự coi vùng phát hiện như bề mặt rắn**.

Tên callback không đủ mô tả nghiệp vụ. `entered` chỉ là bằng chứng rằng quan hệ hình học đã bắt đầu theo mô hình engine, không phải bằng chứng người chơi đủ điều kiện nhận thưởng. Luật còn có thể kiểm tra nhiệm vụ, tài khoản, trạng thái phiên và quyền đã sử dụng.

### 1.3. Query là một câu hỏi chủ động

**Truy vấn không gian** là lời gọi có đầu vào và kết quả rõ ràng, chẳng hạn:

- Điểm con trỏ nằm trên những vùng chọn nào?
- Trong hộp phía trước xe có những kiện hàng nào?
- Đoạn từ mắt nhân vật tới bảng tương tác gặp vật nào trước?
- Nếu dịch một hình theo độ dời này, tỷ lệ chuyển động an toàn là bao nhiêu?

Query có thể dùng chính cơ sở dữ liệu hình học của hệ vật lý, nhưng việc gọi nó không tự tạo xung lực, không tự sửa vị trí và không tự duy trì cặp vào/ra. Mã gọi có thể **dùng kết quả** để quyết định một thay đổi sau đó; phải phân biệt tác dụng ấy với bản thân phép query.

| Cơ chế | Ai khởi phát? | Đầu ra thường gặp | Có tự cản chuyển động? | Có lưu quan hệ qua thời gian? |
| --- | --- | --- | --- | --- |
| Tương tác vật cản trong bước mô phỏng | Controller hoặc hệ mô phỏng | Tiếp xúc, độ dời cho phép, vận tốc sau giải | Theo cấu hình và chính sách chuyển động | Engine có thể duy trì contact; không mặc định bằng nghiệp vụ |
| Trigger/vùng cảm biến | Hệ theo dõi chồng lấp qua các bước | Vào/ra, tập đang ở trong | Không như vật đặc của chính vùng | Thường có theo dõi quan hệ chồng lấp |
| Query | Mã gọi chủ động | Boolean, danh sách, hit gần nhất, tỷ lệ quét | Không chỉ vì đã gọi query | Không, trừ khi mã gọi tự lưu và so sánh |

**Hình dạng không quyết định cơ chế.** Một hình hộp có thể làm tường, vùng kiểm tra hoặc hình dùng tạm cho truy vấn. Cùng một vật thể trong game còn có thể có nhiều hình với vai trò khác nhau: thân xe đặc và vùng tương tác lớn hơn thân xe.

## 2. Chọn cơ chế từ hành vi cần bảo vệ

### 2.1. Viết câu hỏi và hệ quả riêng nhau

Với mỗi tính năng, điền đủ bốn dòng:

1. **Điều kiện hình học:** điều gì được xem là chạm hoặc trong tầm?
2. **Thời điểm:** kiểm tra trong bước nào, dựa trên snapshot nào?
3. **Hệ quả được phép:** cản chuyển động, phát sự kiện hay chỉ trả dữ liệu?
4. **Chủ sở hữu:** controller, hệ nhiệm vụ hay mã tương tác nào xác nhận thay đổi?

Một số lựa chọn thường gặp:

| Nhu cầu nguyên mẫu | Lựa chọn ban đầu phù hợp | Điều còn phải quyết định |
| --- | --- | --- |
| Tường ngăn xe đi qua | Collider đặc + controller/solver phù hợp | Có trượt không; có vật chuyển động không |
| Bến phát hiện xe tới | Trigger | Chạm biên có tính vào không; chỉ cấp quyền một lần hay mỗi lượt |
| Nút “tương tác” chọn bảng gần nhất | Query có bộ lọc và quy tắc chọn | Khoảng cách, che khuất, ưu tiên khi đồng khoảng cách |
| Chuông phát khi xe đi vào vùng | Trigger + sự kiện đã xác nhận | Đóng/tải lại vùng có được phát lại không |
| Kiểm tra đủ chỗ đặt thùng | Overlap query theo hình thùng | Bỏ qua chính thùng; xử lý sát biên; độ cao hợp lệ |
| Kiểm tra đường di chuyển một vật nhanh | Shape cast hoặc giải pháp liên tục thích hợp | Hình, độ dời, vật đã giao nhau từ đầu, chính sách khi hit |

Không thay shape cast bằng raycast chỉ vì ray đơn giản hơn. Ray là đường không có thể tích; thân xe có bề rộng. Tâm xe đi qua khe không chứng minh cả xe đi qua được. Tương tự, một overlap tại vị trí cuối chỉ cho biết trạng thái cuối; nó không tự chứng minh không có vật mỏng bị đi xuyên giữa hai mẫu.

### 2.2. Một vật có thể được nhìn qua nhiều vai trò

Giả sử một trạm nhận hàng có ba phần:

- Hàng rào bằng vật cản đặc.
- Vùng bến rộng cho biết xe đã tới gần.
- Điểm tương tác trước quầy, chỉ được chọn nếu đường nhìn không bị hàng rào chặn.

Không nên dùng cùng một collider lớn cho cả ba. Nếu collider bến là vật đặc, xe bị chặn trước khi vào bến. Nếu hàng rào thành trigger, xe xuyên qua. Nếu chỉ kiểm tra trong tầm mà bỏ đường nhìn, người chơi gửi hàng qua hàng rào.

Tách hình theo **trách nhiệm** còn giúp chỉnh cảm giác chơi: nới vùng nhận hàng không làm tường dày hơn. Tuy vậy, nhiều hình con cần được quy về cùng thực thể. Một thân xe gồm hai collider không có nghĩa người chơi vừa tới bến hai lần.

### 2.3. Sự kiện hình học không thay thế luật trò chơi

Luồng mong muốn:

```mermaid
flowchart TD
    A["Lệnh hoặc bước mô phỏng"] --> B["Áp bộ lọc và kiểm tra hình học"]
    B --> C["Controller xác nhận vị trí sau vật cản"]
    C --> D["So sánh tập vùng đang chồng lấp"]
    D --> E["Tạo bằng chứng vào hoặc ra"]
    E --> F["Luật kiểm quyền và tính hợp lệ"]
    F --> G["Ghi điểm hoặc tiến độ một lần"]
    G --> H["Giao diện và âm thanh đọc kết quả"]
    C --> I["Query đọc snapshot và trả ứng viên"]
    I --> F
```

Nhánh query có thể cung cấp bằng chứng khác cho cùng luật, nhưng không được âm thầm cấp thêm một lần thưởng bên cạnh nhánh trigger. Nếu cả hai đều tìm thấy cùng kiện hàng, chúng phải quy về cùng khóa quyền nghiệp vụ.

## 3. Bộ lọc, thời gian và danh tính là một phần của hợp đồng

### 3.1. Đừng để mask mang nghĩa mơ hồ

Một cấu hình lọc thường cần mô tả:

- Đối tượng thuộc nhóm/layer nào?
- Bộ điều khiển hoặc vùng muốn kiểm tra nhóm nào?
- Query có tính trigger hay không?
- Có bỏ qua chính người gọi và các hình con của nó không?
- Kết quả là tất cả, một phần giới hạn hay hit gần nhất?

Cách kết hợp layer/mask và loại body khác nhau giữa engine. Không suy từ nguyên tắc “A nhìn B” của một query thành quy tắc tương tác vật lý hai chiều cho mọi công cụ.

Ví dụ, query “có vật cản trước mặt?” chỉ lọc nhóm vật đặc. Query “có bảng tương tác trước mặt?” có thể cần cả bảng và vật cản để biết bảng có bị che. Chỉ lọc bảng rồi lấy kết quả đầu tiên trả lời câu hỏi **có bảng trên đường này**, chưa trả lời **có thể tiếp cận bảng mà không qua tường**.

### 3.2. Có kết quả nhưng chưa chắc là kết quả đúng thời điểm

Các dữ kiện sau không được trộn tùy tiện:

- Transform hiển thị được nội suy của frame hiện tại.
- Transform mô phỏng tại tick đã chốt.
- Danh sách overlap do hệ vật lý cập nhật ở bước gần nhất.
- Kết quả query vừa chạy với tham số lấy từ một snapshot khác.

Một engine có thể cập nhật danh sách trigger theo bước vật lý thay vì ngay khi ta sửa transform. Việc đọc danh sách sau lệnh di chuyển trong cùng callback không mặc định có nghĩa đã thấy trạng thái mới. Cần đối chiếu tài liệu phiên bản và vị trí query hợp lệ của engine.

Trong nguyên mẫu tự viết ở phần sau, thứ tự được chốt rõ: **xác nhận vị trí → cập nhật tập cảm biến → áp luật thưởng → công bố snapshot**. Query đọc hình học bất biến và vị trí đã công bố nếu người gọi dùng vị trí ấy. Đây là chính sách của chương trình mẫu, không phải lời cam kết về mọi engine.

### 3.3. Vào/ra là quan hệ; nhận thưởng là quyền

Ba tập dữ liệu nên tách:

| Dữ liệu | Ý nghĩa | Khi ra khỏi vùng có xóa không? |
| --- | --- | --- |
| `inside` | Những vùng hiện đang chồng lấp với thân xe | Có, khi đã xác nhận ra |
| `awarded` | Những quyền đã cấp trong phiên | Không chỉ vì ra vùng |
| `events` của bước | Bằng chứng mới của đúng bước | Không dùng như kho quyền lâu dài |

Ở trong vùng qua mười tick không phải mười lần đi vào. Đi ra rồi vào lại là một lần vào mới, nhưng chưa chắc một quyền thưởng mới. Đóng scene có thể cần hủy hiệu ứng “đang ở bến” mà không giả lập một chuyến rời bến để cấp thưởng chia tay.

Nếu engine phát ở mức cặp collider, hãy duy trì tập cặp hợp lệ rồi suy ra tập thực thể. Chỉ phát “thực thể vào” khi số cặp của thực thể chuyển từ 0 sang dương; phát “thực thể ra” khi trở lại 0. Không dùng một bộ đếm tăng/giảm mù khi callback có thể trùng hoặc thứ tự vòng đời thay đổi.

### 3.4. Chốt nghĩa của biên và của kết quả rỗng

Các trường hợp cần quy ước riêng:

- Chỉ tiếp xúc một cạnh hay một góc có tính overlap không?
- Điểm bắt đầu ray nằm trong collider có được trả về không?
- Ray có độ dài 0 được coi là query điểm hay đầu vào sai?
- Kết quả bị giới hạn tối đa có cần sắp xếp trước không?
- Hai hit cùng khoảng cách chọn bằng tiêu chí ổn định nào?
- Vật đã bị hủy sau query nhưng trước lệnh tương tác có còn hợp lệ không?

Kết quả rỗng chỉ có nghĩa không tìm thấy ứng viên theo **đúng phạm vi, bộ lọc và snapshot đó**. Nó không chứng minh cảnh không có collider, cũng không chứng minh cả đường di chuyển tương lai an toàn.

## 4. Ví dụ hoàn chỉnh: xe thư, tường và hai vùng nhận

### 4.1. Bối cảnh và giới hạn mô hình

Ta xây một phòng thử dòng lệnh tên **“Bến thư hai nhánh”**:

- Thế giới là hình chữ nhật từ `(0, 0)` tới `(8, 4)` mét; X sang phải, Y lên trên.
- Xe là hộp vuông nửa cạnh `0,25 m`, bắt đầu ở tâm `(1, 1)`.
- Một tường đặc `wall` chiếm `[3, 0]–[3,5, 2,5]`.
- Vùng `checkpoint` chiếm `[1,5, 0]–[2,5, 1,5]`, lần đầu vào được 10 điểm.
- Vùng kiện hàng `parcel` chiếm `[5, 0]–[5,5, 1,5]`, lần đầu vào được 25 điểm.
- Hai vùng không cản chuyển động. Ra rồi vào lại có thể phát `entered` mới nhưng không cấp lại quyền trong cùng phiên.
- Query hộp hoặc ray chỉ trả dữ kiện, không đổi điểm và không tự di chuyển xe.

Chương trình là **mô hình động học AABB giới hạn**, không phải bộ giải rigid body. Mỗi lệnh chỉ đi theo một trục. Nó quét khoảng chuyển động của hộp theo trục ấy, cắt tại tường hoặc biên thế giới, rồi kiểm tra vùng tại **vị trí cuối**. Không có ma sát, khối lượng, lực, xoay collider, vật cản chuyển động hoặc đảm bảo bắt trigger bị lướt qua giữa hai mẫu.

Một lệnh dài có thể xuyên qua toàn bộ vùng trigger rồi kết thúc ở ngoài; mẫu sẽ không phát entered cho vùng ấy. Đây là giới hạn được giữ cố ý để phân biệt “query quét đường” và “theo dõi overlap ở các trạng thái mẫu”, không phải đặc tính mà game thật nên bỏ qua. Khi tính năng cần ghi nhận đi qua, phải thêm một phép quét phù hợp và khóa nghiệp vụ chung, hoặc chọn hệ phát hiện liên tục có bảo đảm phù hợp.

### 4.2. Mã Node tự chứa

Lưu nội dung dưới đây thành `ben-thu.cjs` trong một thư mục thực hành riêng và chạy bằng Node.js. Ví dụ không cần thư viện bên ngoài. Tất cả phép query dùng hình học cố định của phòng; actor không nằm trong tập query nên không có tự-hit trong mẫu này.

```javascript
'use strict';
const assert = require('node:assert/strict');

const L = Object.freeze({ SOLID: 1, SENSOR: 2, ITEM: 4 });
const ALL = L.SOLID | L.SENSOR | L.ITEM;
const HALF = 0.25;
const LIMIT = Object.freeze({ minX: 0, minY: 0, maxX: 8, maxY: 4 });
const OBJECTS = Object.freeze([
  Object.freeze({ id: 'wall', role: 'solid', layer: L.SOLID,
    box: Object.freeze({ minX: 3, minY: 0, maxX: 3.5, maxY: 2.5 }) }),
  Object.freeze({ id: 'checkpoint', role: 'sensor', layer: L.SENSOR,
    box: Object.freeze({ minX: 1.5, minY: 0, maxX: 2.5, maxY: 1.5 }) }),
  Object.freeze({ id: 'parcel', role: 'sensor', layer: L.ITEM,
    box: Object.freeze({ minX: 5, minY: 0, maxX: 5.5, maxY: 1.5 }) })
]);

function finite(...xs) {
  if (!xs.every(Number.isFinite)) throw new TypeError('finite numbers required');
}
function mask(value) {
  if (!Number.isInteger(value) || value < 0 || value > ALL) {
    throw new TypeError('invalid layer mask');
  }
  return value;
}
function boxAt(x, y) {
  return { minX: x - HALF, minY: y - HALF,
    maxX: x + HALF, maxY: y + HALF };
}
function validBox(b) {
  if (!b || typeof b !== 'object') throw new TypeError('box required');
  const r = { minX: b.minX, minY: b.minY, maxX: b.maxX, maxY: b.maxY };
  finite(r.minX, r.minY, r.maxX, r.maxY);
  if (r.minX > r.maxX || r.minY > r.maxY) throw new RangeError('reversed box');
  return r;
}
// Trigger uses positive-area overlap: edge-only contact is not inside.
function overlaps(a, b) {
  return a.minX < b.maxX && a.maxX > b.minX &&
    a.minY < b.maxY && a.maxY > b.minY;
}
// Box query includes boundary contact; this is a separate documented contract.
function touches(a, b) {
  return a.minX <= b.maxX && a.maxX >= b.minX &&
    a.minY <= b.maxY && a.maxY >= b.minY;
}
function queryBox(b, layerMask) {
  const q = validBox(b), m = mask(layerMask);
  return OBJECTS.filter(o => (o.layer & m) !== 0 && touches(q, o.box))
    .map(o => o.id).sort();
}
// Slab query on a finite segment. Starting inside returns fraction 0.
function rayFraction(from, to, b) {
  let near = 0, far = 1;
  for (const axis of ['x', 'y']) {
    const min = axis === 'x' ? b.minX : b.minY;
    const max = axis === 'x' ? b.maxX : b.maxY;
    const start = from[axis], delta = to[axis] - start;
    if (delta === 0) {
      if (start < min || start > max) return null;
      continue;
    }
    let a = (min - start) / delta, z = (max - start) / delta;
    if (a > z) [a, z] = [z, a];
    near = Math.max(near, a);
    far = Math.min(far, z);
    if (near > far) return null;
  }
  return near;
}
function queryRay(from, to, layerMask) {
  if (!from || !to) throw new TypeError('segment endpoints required');
  finite(from.x, from.y, to.x, to.y);
  const m = mask(layerMask);
  if (from.x === to.x && from.y === to.y) throw new RangeError('zero segment');
  const hits = [];
  for (const o of OBJECTS) {
    if ((o.layer & m) === 0) continue;
    const fraction = rayFraction(from, to, o.box);
    if (fraction === null) continue;
    hits.push({ id: o.id, fraction,
      point: { x: from.x + (to.x - from.x) * fraction,
        y: from.y + (to.y - from.y) * fraction } });
  }
  hits.sort((a, b) => a.fraction - b.fraction || a.id.localeCompare(b.id));
  return hits[0] ?? null;
}

function makeRoom() {
  let x = 1, y = 1, tick = 0, score = 0, closed = false;
  let inside = new Set();
  const awarded = new Set();
  function live() { if (closed) throw new Error('room closed'); }
  function snapshot() {
    return Object.freeze({ tick, score, closed,
      position: Object.freeze({ x, y }),
      inside: Object.freeze([...inside].sort()),
      awarded: Object.freeze([...awarded].sort()) });
  }
  function step(dx, dy) {
    live();
    finite(dx, dy);
    if ((dx !== 0 && dy !== 0) || Math.abs(dx) > 8 || Math.abs(dy) > 8) {
      throw new RangeError('one axis per command; displacement at most 8 m');
    }
    let nx = x, ny = y;
    const contacts = [];
    if (dx !== 0 || dy !== 0) {
      const horizontal = dx !== 0;
      const start = horizontal ? x : y;
      const delta = horizontal ? dx : dy;
      const min = horizontal ? LIMIT.minX : LIMIT.minY;
      const max = horizontal ? LIMIT.maxX : LIMIT.maxY;
      let target = Math.max(min + HALF, Math.min(max - HALF, start + delta));
      for (const o of OBJECTS) {
        if (o.role !== 'solid') continue;
        const b = o.box;
        const cross = horizontal ?
          y - HALF < b.maxY && y + HALF > b.minY :
          x - HALF < b.maxX && x + HALF > b.minX;
        if (!cross) continue;
        const low = horizontal ? b.minX : b.minY;
        const high = horizontal ? b.maxX : b.maxY;
        if (delta > 0 && start + HALF <= low && target + HALF > low) {
          target = Math.min(target, low - HALF);
        } else if (delta < 0 && start - HALF >= high && target - HALF < high) {
          target = Math.max(target, high + HALF);
        }
      }
      if (horizontal) nx = target; else ny = target;
      // Report contacts that constrained this requested displacement.
      if (target !== start + delta) {
        for (const o of OBJECTS) {
          if (o.role !== 'solid') continue;
          const b = o.box;
          const cross = horizontal ?
            y - HALF < b.maxY && y + HALF > b.minY :
            x - HALF < b.maxX && x + HALF > b.minX;
          const low = horizontal ? b.minX : b.minY;
          const high = horizontal ? b.maxX : b.maxY;
          if (cross && (target + HALF === low || target - HALF === high)) {
            contacts.push(o.id);
          }
        }
        if (target === min + HALF || target === max - HALF) contacts.push('bounds');
      }
    }
    const next = new Set(OBJECTS.filter(o =>
      o.role === 'sensor' && overlaps(boxAt(nx, ny), o.box)).map(o => o.id));
    const events = [];
    for (const id of [...inside].sort()) {
      if (!next.has(id)) events.push({ type: 'exited', id });
    }
    for (const id of [...next].sort()) {
      if (!inside.has(id)) events.push({ type: 'entered', id });
    }
    // Gameplay owns the one-time award, not the overlap algorithm or a query.
    for (const e of [...events]) {
      if (e.type !== 'entered' || awarded.has(e.id)) continue;
      awarded.add(e.id);
      const points = e.id === 'checkpoint' ? 10 : 25;
      score += points;
      events.push({ type: 'award', id: e.id, points });
    }
    x = nx; y = ny; inside = next; tick += 1;
    return { state: snapshot(), contacts: [...new Set(contacts)].sort(), events };
  }
  return Object.freeze({
    snapshot, step,
    queryBox: (b, m) => { live(); return queryBox(b, m); },
    queryRay: (a, b, m) => { live(); return queryRay(a, b, m); },
    close: () => {
      if (closed) return [];
      const canceled = [...inside].sort().map(id => ({ type: 'overlap_canceled', id }));
      closed = true; inside = new Set();
      return canceled;
    }
  });
}

const room = makeRoom();
const beforeQuery = room.snapshot();
assert.deepEqual(room.queryBox({ minX: 1.5, minY: 0.5,
  maxX: 2, maxY: 1.5 }, L.SENSOR), ['checkpoint']);
assert.deepEqual(room.snapshot(), beforeQuery);

let r = room.step(1, 0);
assert.equal(r.state.score, 10);
assert.deepEqual(r.events.map(e => e.type), ['entered', 'award']);
assert.equal(room.step(0, 0).events.length, 0);
r = room.step(2, 0);
assert.equal(r.state.position.x, 2.75);
assert.deepEqual(r.contacts, ['wall']);
assert.deepEqual(r.events, [{ type: 'exited', id: 'checkpoint' }]);

const from = room.snapshot().position;
const blocked = room.queryRay(from, { x: 6, y: 1 }, L.SOLID | L.ITEM);
assert.equal(blocked.id, 'wall');
assert.equal(blocked.point.x, 3);
const itemOnly = room.queryRay(from, { x: 6, y: 1 }, L.ITEM);
assert.equal(itemOnly.id, 'parcel');
assert.equal(room.snapshot().score, 10);

room.step(0, 2);  // go above the wall
room.step(2, 0);
room.step(0, -2);
r = room.step(0.5, 0);
assert.equal(r.state.position.x, 5.25);
assert.equal(r.state.score, 35);
room.step(0.5, 0);  // leave the parcel region
r = room.step(-0.5, 0);  // enter again, but the right is already spent
assert.deepEqual(r.events, [{ type: 'entered', id: 'parcel' }]);
assert.equal(r.state.score, 35);
const stable = room.snapshot();
assert.throws(() => room.step(1, 1), RangeError);
assert.deepEqual(room.snapshot(), stable);
assert.deepEqual(room.close(), [{ type: 'overlap_canceled', id: 'parcel' }]);
assert.deepEqual(room.close(), []);
assert.throws(() => room.step(0, 0), /closed/);
console.log('PASS: solid blocks, sensors report, queries only answer; score = 35');
```

### 4.3. Dấu vết nghiệm thu

Dấu vết dưới đây tính **tâm** xe. Các số thập phân có dấu chấm trong mã; bảng dùng dấu phẩy theo cách viết thông thường.

| Mốc | Tâm xe sau xử lý | Kết quả hình học | Điểm |
| --- | --- | --- | ---: |
| Khởi tạo | `(1; 1)` | Chưa trong vùng | 0 |
| Đi phải 1 m | `(2; 1)` | Vào checkpoint | 10 |
| Chờ một bước | `(2; 1)` | Vẫn trong; không có entered mới | 10 |
| Yêu cầu đi phải 2 m | `(2,75; 1)` | Thân xe dừng sát tường; ra checkpoint | 10 |
| Query ray tới `(6; 1)`, có tường trong mask | Không đổi | Hit tường tại X = 3 | 10 |
| Query cùng ray nhưng chỉ lọc ITEM | Không đổi | Tìm được parcel phía sau tường | 10 |
| Đi lên 2 m | `(2,75; 3)` | Có thể đi vòng phía trên | 10 |
| Đi phải 2 m | `(4,75; 3)` | Qua phía trên tường | 10 |
| Đi xuống 2 m | `(4,75; 1)` | Xe chỉ chạm cạnh parcel; chưa ở trong | 10 |
| Đi phải 0,5 m | `(5,25; 1)` | Vào parcel; nhận quyền đầu tiên | 35 |
| Đi phải 0,5 m rồi trái 0,5 m | `(5,25; 1)` | Ra rồi vào lại; không thưởng lại | 35 |
| Đóng phòng | Giữ tâm; đánh dấu closed | Hủy theo dõi vùng, không phát exit nghiệp vụ | 35 |

Tại tâm `(2,75; 1)`, mép phải xe ở X = 3. Ray bắt đầu từ **tâm**, nên điểm hit tường cách tâm `0,25 m`. Điều đó không mâu thuẫn với xe đang tiếp xúc tường. Hình dạng và điểm xuất phát của query khác hình dạng được controller bảo vệ.

### 4.4. Vì sao các quyết định thiết kế này quan trọng?

1. **Chỉ vật đặc được đưa vào bước cản chuyển động.** Hai vùng cảm biến vẫn tồn tại trong cùng danh sách, nhưng bộ điều khiển không dùng chúng để cắt độ dời.
2. **Query không gọi `step`.** Dữ kiện cảnh được đọc để trả kết quả, không cập nhật `tick`, `inside`, `awarded` hoặc `score`. Ta kiểm tra điều này bằng snapshot trước/sau.
3. **Quyền thưởng tách khỏi tập chồng lấp.** Ra vùng xóa quan hệ trong `inside`, không xóa lịch sử trong `awarded`. Đây là lý do vào lại không cộng thêm 25 điểm.
4. **Sát tường khác với trong trigger.** Controller cho phép thân xe tiếp xúc nhưng không xuyên tường. Trigger dùng overlap có diện tích dương. Query hộp lại tính cả tiếp xúc biên; không giả vờ ba câu hỏi có cùng quy ước.
5. **Query gần nhất có bộ lọc che khuất.** Bỏ SOLID khỏi mask làm thay đổi câu hỏi, không làm tường biến mất. Mã gameplay muốn tương tác không được chỉ tin kết quả ITEM-only.
6. **Đóng phòng là kết thúc vòng đời.** Hiệu ứng “đang ở vùng” được hủy bằng lý do riêng; không bịa một hành động rời bến. `close` lặp không tạo sự kiện lần hai.

### 4.5. Những điều ví dụ chưa bảo đảm

- `contacts` chỉ là báo cáo một ràng buộc trong **lệnh hiện tại**, không phải tập manifold hay callback enter/stay/exit của tiếp xúc vật lý.
- Thứ tự giải một trục/lệnh là giới hạn của phòng thử, không phải giải pháp controller tổng quát cho các góc, dốc và nền chuyển động.
- Query ray không mang bán kính và không được dùng thay phép quét toàn thân xe.
- Tập cảm biến lấy ở cuối bước có thể bỏ lỡ đi xuyên nhanh. Điểm thưởng đi qua liên tục cần hợp đồng khác.
- Mẫu giữ collider của parcel sau khi đã nhận quyền để minh họa hình học khác nghiệp vụ. Game thật có thể tắt/hủy hình ấy; khi làm vậy cần dọn quan hệ và hiệu ứng có chủ đích.
- Thế giới tĩnh và không có frame renderer. Không suy kết quả Node thành bằng chứng đã chạy các adapter của Unity, Godot hoặc hệ vật lý thực.

## 5. Đưa hợp đồng vào engine mà không chỉ đổi tên API

### 5.1. Dựng một cặp kiểm chứng cho mỗi vai trò

Trong scene thực hành, nên thấy được hình debug của ít nhất ba đối tượng riêng:

- Tường: body/collider đặc đúng loại của hệ vật lý đã chọn.
- Bến: vùng cảm biến, có filter nhận thân xe; không làm bề mặt đặc.
- Hình query tạm: đường/khối được vẽ để kiểm tra tham số, không nhất thiết là collider được đăng ký lâu dài.

Trong Godot 2D, nhóm body, `Area2D` và direct space query là các điểm bắt đầu phù hợp để tra tài liệu. Trong Unity, phải phân biệt API/cấu hình vật lý 3D với 2D; điều kiện phát trigger và cách ghép body/collider cần đối chiếu đúng hệ. Không gán `Is Trigger` rồi mặc định mọi cặp hình đều sẽ phát callback.

Không cần tự dựng lại engine hình học của bài vào dự án sản phẩm. Dùng mô hình nhỏ để biết cần đặt câu hỏi gì với engine: ai chặn, ai theo dõi, query lọc gì, thời điểm đọc nào được hỗ trợ.

### 5.2. Giữ đường thay đổi trạng thái duy nhất

Callback hoặc query nên tạo dữ kiện định danh: `actorId`, `regionId`, `tick/session`, loại bằng chứng và đối tượng vẫn hợp lệ. Hệ luật kiểm tra rồi mới ghi thưởng, mở cửa hoặc đổi nhiệm vụ. UI/âm thanh nhận sự kiện đã chốt; không tăng điểm lại khi animation chạy xong.

Nếu nhiều collider của cùng người chơi cùng chồng vùng, quy về thực thể trước khi tạo quyền. Nếu mã tương tác cầm một kết quả query cũ sang tick sau, kiểm tra lại điều kiện tại thời điểm thực thi; query là bằng chứng một snapshot, không phải quyền sử dụng mãi mãi.

### 5.3. Kiểm thử theo chuỗi thay vì một ảnh chụp

Tối thiểu cần các dấu vết:

- Đứng trong vùng nhiều bước; không cộng thưởng mỗi bước nếu luật là một lần.
- Ra rồi vào lại; sự kiện vào được tạo mới nhưng quyền không bị reset ngoài ý muốn.
- Hai hình con cùng đi vào; số lần thưởng dựa trên thực thể/quyền.
- Đóng hoặc hủy đối tượng khi đang trong vùng; hiệu ứng được dọn dù không nhận exit thông thường.
- Query có và không có vật cản trong mask; kết quả khác nhau đúng câu hỏi.
- Query trước/sau tick hoặc transform thay đổi; biết đang đọc snapshot nào.
- Đi nhanh qua vùng mỏng; ghi nhận giới hạn của phát hiện rời rạc thay vì kết luận “trigger ngẫu nhiên bị lỗi”.

Không lấy số callback làm số sự kiện nghiệp vụ. Ghi thêm ID thực thể, ID quyền, tick và lý do từ chối giúp phân biệt lỗi filter, lỗi timing và lỗi cấp thưởng.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Vì sao gây lỗi | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Đặt vùng nhận nhiệm vụ thành vật cản đặc | Người chơi bị chặn trước khi vào đúng vùng mong muốn | Tách collider cản và vùng cảm biến; thử đi xuyên vùng nhưng vẫn bị tường chặn |
| Cộng điểm trong mọi callback đang chồng lấp | Thời gian ở trong vùng hoặc số collider làm tăng phần thưởng | Tách `inside` và quyền đã cấp; thử đứng yên, ra/vào lại và thân nhiều collider |
| Query chỉ lọc vật tương tác rồi coi kết quả là thấy được | Vật cản bị loại khỏi câu hỏi nên có thể chọn qua tường | Query cả blocker và target, hoặc kiểm tra che khuất riêng có quy tắc rõ |
| Dùng ray ở tâm thay cho phép quét hình xe | Ray lọt qua khe mà thân xe không lọt | Quét hình đại diện cho thể tích và kiểm tra cả trạng thái giao nhau ban đầu |
| Đổi transform rồi đọc overlap như thể cập nhật ngay | Danh sách có thể thuộc bước vật lý trước | Chọn điểm đồng bộ được engine hỗ trợ; ghi tick/snapshot trong dấu vết |
| Trông chờ exit để luôn thực hiện cleanup | Hủy scene, disable hoặc đổi cấu hình có thể đi theo đường vòng đời khác | Có cleanup idempotent theo owner/scope, không phụ thuộc duy nhất một callback |
| Chỉ thử đi chậm từ ngoài vào | Không bộc lộ đi xuyên nhanh, bắt đầu trong vùng hoặc sát biên | Thêm ma trận vận tốc/độ dày, khởi tạo bên trong và biên chính xác |

## Bài thực hành

Các bài sau dùng quy ước hình học của phòng thử, không dùng quy tắc mặc định của một engine.

### Bài 1. Tường, vùng và query tại một vị trí

Xe ở tâm `(2,75; 1)`, nửa cạnh `0,25`. Tường và parcel giữ tọa độ của ví dụ. Chạy hai ray từ tâm xe tới `(6; 1)`:

- Q1 lọc `SOLID | ITEM`.
- Q2 chỉ lọc `ITEM`.

Xác định ID, điểm hit và khoảng cách từ tâm cho mỗi query. Có được dùng Q2 để xác nhận gửi kiện qua tường không? Sau cả hai query, điểm, vị trí và `tick` có thay đổi không? Giải thích bằng ranh giới giữa câu hỏi hình học và luật tương tác.

### Bài 2. Đếm entered và quyền thưởng

Tạo phòng mới rồi chạy đúng chuỗi sau, theo thứ tự:

```text
(1, 0), (0, 0), (-1, 0), (1, 0), (0, 0), close(), close()
```

Mỗi cặp là một lệnh `step(dx, dy)`. Lập bảng sau mỗi dòng gồm tâm xe, `inside`, sự kiện mới, điểm, số quyền trong `awarded` và trạng thái closed. Không coi close là một bước di chuyển. Cho biết số sự kiện `entered` và số sự kiện `award` cho checkpoint.

### Bài 3. Vùng mỏng và quan sát ở cuối bước

Tạo phòng mới, xe bắt đầu ở `(1; 1)`. Chạy `step(1.75, 0)`. Trong quá trình đi, thân xe qua vùng checkpoint nhưng vị trí cuối là `(2,75; 1)`.

1. Theo code hiện tại, có entered/award cho checkpoint không? Điểm cuối là bao nhiêu?
2. Vì sao kết quả này không chứng minh vùng checkpoint đã là vật cản?
3. Nếu luật mới yêu cầu thưởng khi **thân xe có đi qua vùng** dù cuối bước ở ngoài, cần bổ sung loại bằng chứng hình học nào?
4. Khi vừa quét đường vừa so sánh overlap cuối bước, phải dùng khóa nào để không thưởng hai lần? Không được đề xuất chỉ gọi thêm callback vào UI.

### Bài 4. Một thực thể có hai collider và callback trùng

Trong phiên `S`, người chơi `A` có hai collider `c1`, `c2`; cả hai được cảm biến `depot` nhận diện là cùng thực thể A. Ban đầu chưa có cặp chồng lấp và chưa có quyền thưởng. Luật là thưởng 10 điểm tối đa một lần cho khóa `(S, A, depot)`. Dữ liệu đến theo thứ tự:

1. `enter(c1, depot)`.
2. `enter(c2, depot)`.
3. `exit(c1, depot)`.
4. Lặp lại `enter(c2, depot)` do cùng thông báo bị chuyển hai lần.
5. `exit(c2, depot)`.
6. `enter(c1, depot)`.
7. Đóng phiên khi c1 còn trong vùng.
8. Gọi đóng phiên lần nữa.

Thiết kế quy tắc xử lý bằng **tập cặp collider hợp lệ**, không dùng bộ đếm tăng/giảm mù. Đầu ra cần có: bảng sau từng dòng gồm tập cặp, sự kiện cấp thực thể, điểm; quy tắc cho callback trùng và đóng phiên; ba tiêu chí nghiệm thu đủ phân biệt lỗi đếm collider, lỗi thưởng lại và lỗi cleanup lặp. Đóng phiên là hủy theo dõi, không phải `exit` do người chơi đi ra.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Q1 gặp `wall` tại `(3; 1)`, cách tâm `0,25 m`. Tỷ lệ dọc đoạn là `0,25 / 3,25 = 1/13`. Q2 gặp `parcel` tại `(5; 1)`, cách tâm `2,25 m`; tỷ lệ là `2,25 / 3,25 = 9/13`. Q2 đã loại tường nên không chứng minh đường tương tác thông. Hai lời gọi query không đổi vị trí, điểm hoặc tick; chúng chỉ trả kết quả của bộ lọc. Hệ tương tác cần xét blocker gần nhất hoặc chạy phép kiểm tra tầm nhìn hợp lệ trước khi chốt gửi kiện.

**Bài 2.** Một bảng đúng:

| Dòng | Tâm | Inside sau dòng | Sự kiện mới | Điểm | Số quyền | Closed |
| --- | --- | --- | --- | ---: | ---: | --- |
| Bắt đầu | `(1; 1)` | Rỗng | Không | 0 | 0 | Không |
| Đi phải 1 | `(2; 1)` | checkpoint | entered, award 10 | 10 | 1 | Không |
| Chờ | `(2; 1)` | checkpoint | Không | 10 | 1 | Không |
| Đi trái 1 | `(1; 1)` | Rỗng | exited checkpoint | 10 | 1 | Không |
| Đi phải 1 | `(2; 1)` | checkpoint | entered checkpoint | 10 | 1 | Không |
| Chờ | `(2; 1)` | checkpoint | Không | 10 | 1 | Không |
| Close lần 1 | `(2; 1)` | Rỗng | overlap_canceled checkpoint | 10 | 1 | Có |
| Close lần 2 | `(2; 1)` | Rỗng | Không | 10 | 1 | Có |

Có hai entered nhưng một award. Quyền checkpoint đã nằm trong `awarded` sau lần đầu; ra khỏi vùng chỉ cập nhật `inside`. Hai close không tăng tick của mô phỏng và không phát exited nghiệp vụ.

**Bài 3.** Xe kết thúc ở `(2,75; 1)`, mép trái thân xe ở X = `2,5`, chỉ tiếp xúc cạnh phải checkpoint tại X = `2,5`. Trigger dùng overlap có diện tích dương nên tập cuối rỗng: không entered, không award, điểm 0. Xe không bị checkpoint cản; controller chỉ xét `role: solid`. Giới hạn nằm ở cách lấy mẫu vùng tại cuối bước.

Yêu cầu mới cần kiểm tra phần quét của **thân xe** trên đoạn chuyển động đã được controller chấp nhận, không chỉ ray tại tâm và không chỉ vị trí đích mong muốn trước khi bị tường cắt. Nếu hit vùng, tạo bằng chứng `passed` có định danh. Cả bằng chứng quét và entered cuối bước phải đi qua cùng quyền `(sessionId, actorId, checkpointId)` hoặc ID tương đương theo luật. Khi luật chỉ thưởng một lần/phiên, kho quyền chặn lần cấp thứ hai. Nếu sản phẩm cho thưởng theo vòng đua, khóa cần thêm ID vòng đã được hệ luật xác nhận; không xóa quyền chỉ vì một exit hình học.

**Bài 4.** Lưu tập `P` chứa các cặp `(colliderId, depot)`, tập quyền `awarded` và cờ `closed`. Với enter/exit, lấy số cặp của A trước cập nhật, thêm/xóa bằng phép toán tập hợp rồi lấy số cặp sau cập nhật. Chỉ phát `entity_entered` khi số cặp chuyển từ 0 sang dương; chỉ phát `entity_exited` khi chuyển từ dương về 0. Callback đã có hoặc cặp cần xóa không tồn tại không đổi tập nên không tạo chuyển tiếp giả. Khi có entity_entered, chỉ cấp 10 điểm nếu khóa quyền chưa tồn tại, rồi lưu khóa trước khi công bố kết quả.

| Dòng | Tập cặp P sau xử lý | Sự kiện cấp thực thể / vòng đời | Điểm |
| --- | --- | --- | ---: |
| 1 | c1–depot | entity_entered A; award 10 | 10 |
| 2 | c1–depot, c2–depot | Không, A đã ở trong | 10 |
| 3 | c2–depot | Không, A vẫn còn một cặp | 10 |
| 4 | c2–depot | Không, thêm phần tử đã có không đổi tập | 10 |
| 5 | Rỗng | entity_exited A | 10 |
| 6 | c1–depot | entity_entered A; không award lại | 10 |
| 7 | Rỗng | overlap_canceled A; closed = true | 10 |
| 8 | Rỗng | Không, đóng phiên đã hoàn tất | 10 |

Đóng lần đầu dọn hiệu ứng thuộc phiên, xóa tập P, giữ kết quả quyền cho tới khi lưu/kết thúc phiên xong và đánh dấu closed; không phát entity_exited nghiệp vụ. Đóng lần hai không làm gì. Callback đến sau khi closed bị bỏ qua hoặc từ chối theo hợp đồng đã chọn, tuyệt đối không dựng lại vùng thuộc phiên cũ.

Ba tiêu chí nghiệm thu: (1) sau dòng 3 chưa phát entity_exited vì c2 còn chồng lấp, và dòng 4 không tăng số cặp; (2) hết dòng 6 có hai entity_entered nhưng đúng một award, tổng 10 điểm; (3) hai lần đóng chỉ có một overlap_canceled và tập cặp luôn rỗng sau đóng. Mỗi tiêu chí bảo vệ một loại lỗi khác nhau, không chỉ kiểm tra điểm cuối.

</details>

## Câu hỏi tự kiểm tra

1. Cùng một hình hộp có thể làm tường, trigger và hình query không? Dữ kiện nào quyết định vai trò thay vì hình dạng?
2. Tại sao một query trả về parcel không đủ chứng minh người chơi được tương tác với parcel?
3. Một collider đang tiếp xúc tường nhưng không thuộc tập trigger có nhất thiết là lỗi hình học không?
4. Đọc danh sách overlap ngay sau khi đổi transform có luôn cho trạng thái mới không? Cần kiểm chứng điều gì?
5. Một kết quả query rỗng chứng minh được điều gì, và không chứng minh được điều gì về đường đi tương lai?
6. Vì sao đóng scene cần cleanup riêng thay vì chỉ đợi callback exit của cảm biến?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Có.** Hợp đồng về bộ lọc, thời điểm kiểm tra, hệ quả và chủ sở hữu thay đổi trạng thái quyết định vai trò. Hộp dùng tạm cho query không tự thành vật cản hoặc vùng theo dõi chỉ vì có cùng kích thước với collider đã đăng ký.
2. Query chỉ xác nhận một ứng viên trong bộ lọc và snapshot cụ thể. Cần kiểm tra che khuất, tầm, đối tượng còn hợp lệ và quyền nghiệp vụ tại lúc thực thi; mask chỉ có ITEM có thể cố ý bỏ tường khỏi câu hỏi.
3. **Không.** Mẫu cho phép tiếp xúc biên với vật đặc nhưng trigger đòi giao nhau có diện tích dương. Hai kết quả nhất quán nếu đúng hai hợp đồng đã công bố; phải so sánh hình và quy ước biên trước khi kết luận lỗi.
4. **Không luôn.** Engine có thể chỉ cập nhật quan hệ overlap trong bước vật lý. Phải xác định điểm đồng bộ được hỗ trợ, snapshot/tick mà danh sách đại diện và dữ liệu transform dùng cho query; không mặc định trạng thái hiển thị bằng trạng thái mô phỏng.
5. Nó chỉ cho biết không có ứng viên phù hợp với hình, mask, thời điểm và giới hạn của lần gọi ấy. Nó không chứng minh cảnh không có vật, vùng ngoài phạm vi không có vật, hoặc thân xe không xuyên vật mỏng trên đoạn di chuyển tiếp theo.
6. Hủy scene, tắt collider hoặc kết thúc owner có thể không đi qua đúng chuỗi đi ra vật lý mà gameplay mong đợi. Cleanup theo vòng đời và có tính idempotent bảo đảm dọn hiệu ứng đúng một lần, không bịa một exit để kích hoạt nghiệp vụ khác.

</details>

## Checklist trước khi xuất bản

- [ ] Gán rõ từng hình là vật cản, cảm biến hay đầu vào query; thử cảm biến không cắt độ dời của xe.
- [ ] Kiểm tra thân xe dừng đúng tại tường ở cả hai chiều được hỗ trợ, không chỉ kiểm tra ray ở tâm.
- [ ] Công bố layer/mask, đối tượng tự bỏ qua và cách xét blocker trước target cho từng query tương tác.
- [ ] Ghi rõ snapshot/tick và điểm đồng bộ dùng để đọc vị trí, overlap và kết quả query trong engine đã chọn.
- [ ] Kiểm tra trước/sau query rằng vị trí, tick, điểm và quyền thưởng không tự thay đổi.
- [ ] Thử ở trong vùng nhiều bước và ra/vào lại; số entered có thể tăng nhưng quyền một lần không được cấp lại.
- [ ] Thử hai collider cùng một thực thể và callback trùng; chỉ chuyển trạng thái cấp thực thể khi tập cặp đổi từ rỗng sang có phần tử hoặc ngược lại.
- [ ] Thử đúng tiếp xúc cạnh, khởi tạo trong vùng, ray bắt đầu trong hình và đoạn ray độ dài 0 theo quy ước đã chọn.
- [ ] Thử đi nhanh qua vùng mỏng; nếu phải nhận biết đi qua, quét thân xe trên độ dời đã được chấp nhận và dùng chung khóa quyền với trigger.
- [ ] Đóng/hủy phiên khi còn trong vùng rồi đóng lại; dọn hiệu ứng đúng một lần và không phát phần thưởng hoặc exit nghiệp vụ giả.

## 6. Ghi nhớ khi chọn một cơ chế hình học

- Vật cản cần hợp đồng phản ứng chuyển động; hình học chỉ cung cấp căn cứ.
- Trigger theo dõi quan hệ, không tự chứng minh đủ điều kiện nghiệp vụ.
- Query trả lời câu hỏi có bộ lọc ở một thời điểm; không tự cản, thưởng hoặc theo dõi entered/exit.
- Một thực thể có thể cần nhiều hình cho nhiều trách nhiệm, nhưng không vì thế có nhiều quyền thưởng.
- Quy ước sát biên, quét liên tục, giới hạn kết quả và vòng đời phải được viết ra trước khi dùng kết quả để thay đổi trạng thái.
- Hãy kiểm tra cả những hành vi **không được xảy ra**: query không đổi điểm, cảm biến không cản xe, vào lại không cấp lại quyền, đóng phiên không để lại hiệu ứng thuộc phiên cũ.

## Tài liệu tham khảo

- [Godot Engine — Physics introduction](https://docs.godotengine.org/en/stable/tutorials/physics/physics_introduction.html): đối chiếu phân biệt phát hiện/phản ứng, các loại collision object và cấu hình layer/mask. Mô hình AABB trong bài là mã dạy học riêng, không mô phỏng lại mọi hành vi vật lý Godot.
- [Godot Engine — Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html): tra vùng, tín hiệu body/shape, monitoring và thời điểm danh sách chồng lấp được cập nhật; kiểm tra đúng phiên bản engine khi tích hợp.
- [Godot Engine — PhysicsDirectSpaceState2D](https://docs.godotengine.org/en/stable/classes/class_physicsdirectspacestate2d.html): tra query điểm, ray, hình và cast motion; chú ý loại kết quả, giới hạn và trường hợp hình đã giao nhau lúc đầu.
- [Unity 6.0 — Introduction to collision](https://docs.unity.com/en-us/engine/6000.0/manual/physics-section/physics-overview/collision-section/colliders-overview): đối chiếu collider đặc/trigger và phân tách vật lý 2D–3D. Điều kiện tương tác phụ thuộc cấu hình body/collider; không lấy ví dụ Node làm bằng chứng adapter Unity đã chạy.
