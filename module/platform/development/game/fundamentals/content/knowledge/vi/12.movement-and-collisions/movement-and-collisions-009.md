# Thiết kế phản ứng va chạm nhất quán với luật chơi

> **Trọng tâm bài học:** Thiết kế đường đi từ dữ kiện tiếp xúc đến phản ứng chuyển động, điểm số và trạng thái lượt để mọi kết quả đều khớp bảng luật đã công bố. **Nguyên tắc cốt lõi:** Tách phát hiện, giải chuyển động, quyết định luật và trình diễn; dùng danh tính đúng phạm vi, ưu tiên rõ ràng và một nơi chốt trạng thái thay vì để thứ tự callback quyết định kết quả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt phát hiện tiếp xúc, giải quyết chuyển động, quyết định luật chơi và trình diễn.
- Viết bảng phản ứng theo loại đối tượng, trạng thái và chiều chuyển động.
- Tính phản ứng trượt hoặc nảy đơn giản với pháp tuyến đã quy ước rõ.
- Ngăn việc cộng điểm lặp và giải quyết các sự kiện đồng thời theo chính sách minh bạch.
- Xây dựng một bộ xử lý luật có kiểm thử độc lập với engine vật lý.

## 1. Bối cảnh và phạm vi

Một xe giao hàng chạm tường, miếng đệm đàn hồi và vùng nhận hàng đều là những tình huống có thể được bộ dò va chạm phát hiện. Nhưng chúng không được phép tạo ra cùng một phản ứng: tường chặn xe, đệm làm xe nảy, còn vùng nhận hàng chỉ kiểm tra điều kiện hoàn thành. Nếu viết mọi thứ trực tiếp trong từng callback va chạm, xe có thể được cộng điểm hai lần, vừa hoàn thành vừa thất bại, hoặc nảy lần nữa khi đang rời bề mặt.

Bài học thuộc nền tảng phát triển trò chơi, tập trung vào việc biến dữ kiện tiếp xúc thành thay đổi chuyển động, trạng thái luật chơi và phản hồi nghe nhìn có thể dự đoán. Mục tiêu không phải làm mọi va chạm giống đời thật, mà là khiến kết quả đúng với quy ước đã công bố cho người chơi.

**Kiến thức cần có:** vector hai chiều, tích vô hướng, vòng lặp cập nhật, biến trạng thái, tập hợp và hàm. Ví dụ dùng JavaScript chạy bằng Node.js, không cần thư viện ngoài.

## 2. Bốn lớp trách nhiệm không nên trộn lẫn

| Lớp | Câu hỏi cần trả lời | Dữ liệu hoặc kết quả |
|---|---|---|
| Phát hiện | Hai hình có tiếp xúc hoặc đi qua nhau không? | Cặp collider, pháp tuyến, điểm chạm, độ xuyên, thời điểm chạm nếu có |
| Giải quyết chuyển động | Sau tiếp xúc, vị trí và vận tốc hợp lệ là gì? | Dừng, trượt, nảy, hiệu chỉnh vị trí |
| Luật chơi | Tiếp xúc này có ý nghĩa gì trong trạng thái hiện tại? | Nhặt vật phẩm, mở cổng, hoàn thành, thất bại |
| Trình diễn | Người chơi cần thấy và nghe gì? | Âm thanh, hạt, rung, đổi hoạt ảnh, thông báo |

Một vùng nhận hàng có thể phát hiện chồng lấp nhưng không tạo lực chặn. Một bức tường có thể chặn xe nhưng không cộng điểm. Một âm thanh phát không thành công không được làm thay đổi kết quả giao hàng.

Cách tách này cũng giúp kiểm thử: có thể đưa dữ kiện tiếp xúc giả lập vào bộ luật để kiểm tra điểm số mà không dựng cảnh đồ họa. Ngược lại, bài kiểm thử di chuyển có thể kiểm tra xe không xuyên tường mà không cần hệ thống nhiệm vụ.

Trong Godot, tài liệu phân biệt thao tác chuyển động có dữ liệu va chạm để tự xử lý với thao tác tự hỗ trợ trượt. Đây là ví dụ cụ thể cho việc chọn ai chịu trách nhiệm giải quyết chuyển động: mã điều khiển hay cơ chế được engine cung cấp. Không áp dụng một lần nảy thủ công lên vận tốc đã được engine nảy rồi. [Tài liệu CharacterBody2D của Godot](https://docs.godotengine.org/en/stable/tutorials/physics/using_character_body_2d.html)

### 2.1. Hợp đồng tiếp xúc của trò chơi

Không chuyển nguyên con trỏ của engine đến mọi hệ thống. Một lớp chuyển đổi có thể tạo bản ghi nhỏ như sau:

```text
session, tick, bodyId, otherEntityId, otherGeneration,
role, phase, normal, relativeApproachSpeed
```

- `session`: lượt chơi hoặc phiên mô phỏng; đổi khi khởi động lại.
- `tick`: bước mô phỏng, không phải số khung hình hiển thị.
- `otherGeneration`: thế hệ đối tượng, tránh nhầm một ID được tái sử dụng.
- `role`: vai trò như tường, đệm, vật phẩm hay vùng đích; không suy từ tên sprite.
- `phase`: bắt đầu, duy trì hoặc kết thúc tiếp xúc, nếu nguồn cung cấp loại dữ liệu đó.
- `normal`: pháp tuyến theo quy ước của bộ điều khiển, không mặc nhiên giống quy ước engine.

Một thực thể có nhiều collider có thể tạo nhiều báo cáo. Luật “nhặt một kiện hàng” thường cần gộp theo **thực thể kiện hàng**, không theo số điểm chạm hay số collider. Ngược lại, bộ giải vật lý có thể cần giữ nhiều điểm chạm để xử lý hình học đúng. Hai lớp không nhất thiết dùng cùng một khóa gộp.

## 3. Biến ý đồ thiết kế thành bảng luật

Xét nguyên mẫu xe giao hàng nhìn từ trên xuống. Quy ước minh họa:

1. Tường khiến xe trượt dọc mặt tường, không nảy.
2. Đệm đàn hồi phản xạ phần vận tốc hướng vào bề mặt với hệ số nảy `e = 0,8`.
3. Mỗi thẻ hàng chỉ được nhặt một lần trong một lượt, được 10 điểm.
4. Vùng nhận hàng hoàn thành lượt khi xe đã có ít nhất một thẻ, cộng thêm 100 điểm.
5. Vùng ngoài sân làm thất bại. Nếu nó xuất hiện cùng bước với thẻ và vùng nhận hàng, thất bại thắng ưu tiên, không cộng điểm mới trong bước đó.
6. Nếu chỉ thẻ và vùng nhận hàng cùng xuất hiện, cho phép nhặt rồi giao ngay trong bước đó.
7. Lượt đã hoàn thành hoặc thất bại không nhận thêm điểm hay đầu vào di chuyển.

Đây là **chính sách của nguyên mẫu**, không phải quy luật vật lý phổ quát. Một trò chơi khác có thể ưu tiên về đích. Điều quan trọng là chính sách được viết ra, thực hiện tại một nơi và kiểm thử được.

| Tiếp xúc | Khi đang chơi | Khi đã kết thúc | Quy tắc chống lặp |
|---|---|---|---|
| Tường | Bỏ phần vận tốc hướng vào tường | Không xử lý chuyển động | Chỉ phản ứng khi còn tiến vào mặt |
| Đệm | Nảy theo pháp tuyến | Không nảy | Không phản xạ vận tốc đang rời mặt |
| Thẻ hàng | +10 nếu chưa thu thập ID này | Không cộng | Tập ID đã thu thập trong lượt |
| Vùng nhận hàng | Có thẻ: hoàn thành; chưa có: báo khóa khi mới vào | Không cộng thưởng nữa | Chuyển trạng thái kết thúc đúng một lần |
| Ngoài sân | Thất bại, vận tốc bằng không | Giữ kết quả cũ | Một trạng thái kết thúc duy nhất |

Nếu một điều kiện chưa có trong bảng, hãy coi đó là câu hỏi thiết kế cần giải quyết trước khi thêm callback. Ví dụ: xe đứng một nửa trong đích có hợp lệ không? Đích cần chồng lấp bất kỳ hay toàn bộ thân xe nằm bên trong? Những điều này thuộc điều kiện phát hiện/đủ điều kiện, không thể sửa chỉ bằng hiệu ứng đẹp hơn.

## 4. Từ pháp tuyến đến trượt và nảy

### 4.1. Chọn chiều pháp tuyến trước khi viết công thức

Trong phần này, pháp tuyến đơn vị `n` hướng **từ mặt vật cản về phía xe**. Gọi vận tốc xe là `v`, vận tốc bề mặt tại điểm chạm là `v_s`. Vận tốc tương đối:

\[
u = v - v_s,\qquad u_n = u\cdot n.
\]

- `u_n < 0`: xe đang tiến vào bề mặt.
- `u_n = 0`: không có thành phần chuyển động tương đối theo pháp tuyến.
- `u_n > 0`: xe đang rời bề mặt, không nên phản xạ lại chỉ vì còn chồng lấp một chút.

Ví dụ xe chạy sang phải với `v = (6, 2)`, chạm tường ở bên phải. Pháp tuyến của tường về phía xe là `n = (-1, 0)`. Khi tường đứng yên, `u_n = -6`, xác nhận xe đang tiến vào tường. Nếu dùng ngược pháp tuyến mà giữ nguyên điều kiện dấu, thuật toán sẽ bỏ qua va chạm thật và có thể chặn xe lúc nó đang đi ra.

### 4.2. Công thức phản ứng đơn giản

Với một bề mặt được coi là không bị xe làm thay đổi chuyển động, đặt:

\[
u' = u - (1+e)\min(u\cdot n, 0)n,\qquad v' = u' + v_s.
\]

Trong mô hình này:

- `e = 0`: triệt thành phần đang hướng vào mặt, giữ thành phần tiếp tuyến, tạo trượt không ma sát.
- `e = 1`: đảo thành phần pháp tuyến, giữ độ lớn của nó.
- `0 < e < 1`: nảy yếu hơn theo phương pháp tuyến.

Với ví dụ trên:

| Phản ứng | Vận tốc sau |
|---|---|
| Trượt, `e = 0` | `(0, 2)` |
| Nảy, `e = 0,8` | `(-4,8, 2)` |
| Đã rời tường với `v = (-3, 2)` | Giữ `(-3, 2)` |

Dấu phẩy thập phân trong bảng là cách viết tiếng Việt; mã nguồn dùng dấu chấm như `-4.8`.

Đừng nhân công thức phản xạ với `delta` thêm lần nữa: nó biến đổi **vận tốc**, không phải quãng đường. `delta` xuất hiện khi tích phân chuyển động, chẳng hạn `x_mới = x_cũ + v * delta`, hoặc trong bước giải chuyển động mà engine yêu cầu.

### 4.3. Những điều công thức không giải quyết

- Nó không tự đẩy hai hình đang xuyên nhau ra ngoài.
- Nó không tìm thời điểm va chạm giữa hai vị trí lấy mẫu, nên không chữa được việc xuyên tường do tốc độ cao.
- Nó không mô phỏng đầy đủ hai vật có khối lượng hữu hạn cùng thay đổi vận tốc, chuyển động quay và nhiều ràng buộc tiếp xúc.
- Giữ nguyên thành phần tiếp tuyến không có nghĩa là đã mô phỏng ma sát.
- Với mặt đang quay, `v_s` phải là vận tốc của **điểm chạm**, không chỉ vận tốc tịnh tiến của tâm vật.

Khi cần động lực học tổng quát, dùng bộ giải của engine và cấu hình vật liệu, khối lượng, ma sát, hệ số nảy tương ứng. Box2D có mô hình vật liệu tiếp xúc và cơ chế nảy riêng; tài liệu cũng nêu việc xử lý nảy ở tốc độ nhỏ nhằm giảm rung. Vì vậy không nên mặc nhiên xem một công thức phản xạ độc lập là bản sao bộ giải engine. [Box2D: Simulation, phần vật liệu và restitution](https://box2d.org/documentation/md_simulation.html)

### 4.4. Hiệu chỉnh vị trí và chuyển động còn lại

Trong một bộ điều khiển tự viết, thứ tự khái quát là tìm va chạm sớm nhất, đưa xe đến sát điểm chạm hợp lệ, đổi vận tốc hoặc phần dịch chuyển còn lại, rồi tiếp tục với số vòng lặp có giới hạn. Không chỉ đổi vận tốc sau khi đã để xe xuyên sâu vào tường.

Khi dùng bộ giải động lực học của engine, hãy để nó chịu trách nhiệm chống xuyên và giải ràng buộc. Việc tự cộng một vector đẩy ra trong mọi callback có thể đánh nhau với bộ giải, gây rung hoặc hất xe lên. Khi dịch chuyển tức thời hoặc đặt lại lượt, cần chính sách riêng cho chồng lấp ban đầu và dữ kiện tiếp xúc cũ.

## 5. Thời điểm và số lần phản ứng

### 5.1. Bắt đầu, duy trì, kết thúc không đồng nghĩa

| Tình huống | Thường phù hợp |
|---|---|
| Xe vừa đi vào trạm | Phát một thông báo hoặc mở giao diện |
| Xe còn đứng trong vùng sạc | Tích lũy năng lượng theo thời gian mô phỏng |
| Xe rời trạm | Đóng trạng thái “đang ở trạm” |
| Xe nhặt một vật phẩm duy nhất | Đánh dấu vật phẩm đã nhận, dù có báo cáo lại |
| Xe tiếp xúc tường qua nhiều bước | Duy trì ràng buộc chuyển động, không phát âm va đập mỗi bước |

Một callback “đang tiếp xúc” gọi 60 lần mỗi giây không có nghĩa là 60 lần nhặt vật phẩm. Nếu là tác dụng theo thời gian, lượng thay đổi phải gắn với thời gian mô phỏng, chẳng hạn `năng_lượng += tốc_độ_nạp * dt`, chứ không phải một lượng tùy ý mỗi callback.

Không giả định mọi engine đều cung cấp đúng ba callback tên `begin/stay/end`. Bộ luật có thể suy ra việc mới vào bằng hiệu hai tập tiếp xúc hiện tại và trước đó. Cần xác định tập này là ảnh chụp đầy đủ hay chỉ là danh sách thay đổi. Một danh sách chỉ chứa sự kiện bắt đầu **không** được dùng như ảnh chụp đầy đủ để suy ra kết thúc.

Trong Godot, `Area2D` là vùng phát hiện đối tượng đi vào, đi ra và chồng lấp. Nó phù hợp làm nguồn dữ kiện cho vùng nhận hàng; quyết định cộng điểm vẫn thuộc mã luật chơi. [Tài liệu Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html)

### 5.2. Ba phạm vi chống lặp khác nhau

1. **Trong cùng một bước:** nhiều báo cáo cùng thực thể phải được gộp trước khi xử lý.
2. **Trong một lần ở trong vùng:** thông báo “trạm chưa mở” chỉ phát khi mới vào; ra rồi vào lại có thể phát lại.
3. **Trong cả lượt:** thẻ đã nhặt không được cộng điểm khi xe quay lại, kể cả khi đã rời vùng trước đó.

Không dùng một biến `hasCollided` toàn cục cho cả ba việc. Nó sẽ vô tình khóa mọi tương tác sau va chạm đầu tiên. Cũng không dùng thời gian chờ 0,2 giây để thay thế danh tính vật phẩm: xe vẫn có thể nhận lại thẻ sau khi thời gian chờ hết.

## 6. Xử lý đồng thời bằng một đường đi rõ ràng

Một thứ tự tổ chức có thể là:

```mermaid
flowchart TD
    A["Hoàn tất bước phát hiện hoặc mô phỏng"] --> B["Sao chép dữ kiện hợp lệ"]
    B --> C["Chuẩn hóa ID, vai trò, pháp tuyến và gộp báo cáo"]
    C --> D["Tính phản ứng chuyển động theo quyền sở hữu bộ giải"]
    D --> E["Áp dụng ưu tiên và điều kiện luật chơi"]
    E --> F["Chốt trạng thái mới đúng một lần"]
    F --> G["Phát sự kiện trình diễn từ kết quả đã chốt"]
```

Nếu engine đã mô phỏng và giải tiếp xúc, bước D là đọc kết quả vận tốc/vị trí của engine, không phải chạy lại toàn bộ phép phản xạ. Nếu là bộ điều khiển tự viết, bước D có thể do mã điều khiển đảm nhiệm.

Các điểm cần chốt trong thiết kế:

- **Ưu tiên:** ngoài sân thắng vùng nhận hàng trong cùng bước, theo bảng luật của nguyên mẫu.
- **Điều kiện dùng trạng thái nào:** thẻ nhặt trong bước hiện tại được phép dùng ngay cho vùng nhận hàng.
- **Quyền kết thúc:** chỉ một nơi đổi `running` thành `won` hoặc `lost`.
- **Tính nguyên tử:** dữ kiện lỗi bị từ chối trước khi sửa trạng thái đang dùng.
- **Tác dụng phụ:** không xóa đối tượng đang được duyệt ngay trong callback nếu API không cho phép; đưa yêu cầu vào hàng đợi phù hợp với engine.

Sắp xếp ID giúp bộ xử lý luật có đầu ra ổn định khi đầu vào chỉ khác thứ tự. Nó **không** chứng minh cả engine vật lý có kết quả giống hệt trên mọi máy. Nhiều mặt chạm đồng thời còn cần bộ giải nhiều ràng buộc hoặc chính sách rõ ràng về thứ tự; một phép nảy từng mặt tùy tiện có thể tạo kết quả khác nhau ở góc.

## 7. Ví dụ hoàn chỉnh: bộ luật xe giao hàng

Ví dụ dưới đây cố tình tách khỏi engine để tập trung vào hợp đồng phản ứng. Lưu thành `collision-rules.js`, chạy `node collision-rules.js` trên Node.js 18 trở lên.

**Đầu vào của mỗi bước là một ảnh chụp đầy đủ** các tiếp xúc hiện có của xe, không phải danh sách callback thô. Bộ chuyển đổi trước đó đã xác định hình học, lọc lớp va chạm và gộp collider thành thực thể. ID dùng ký tự ASCII, bao gồm thế hệ nếu đối tượng có thể được tái sử dụng. Mỗi ID chỉ có một vai trò trong một bước.

**Giới hạn chủ động:** ví dụ chỉ chấp nhận tối đa một mặt rắn trong một bước. Nhiều vùng cảm biến vẫn được phép. Nó không phải bộ dò hình học, bộ giải vị trí hay bộ giải góc nhiều mặt. Nếu có hai mặt rắn, chương trình báo lỗi thay vì âm thầm tạo một phản ứng phụ thuộc thứ tự.

```javascript
"use strict";
const assert = require("node:assert/strict");

const TYPES = new Set(["wall", "bumper", "token", "dock", "void"]);
const solid = c => c.type === "wall" || c.type === "bumper";
const compareId = (a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0;

function makeState(session, velocity = [0, 0]) {
  return {
    session, tick: -1, mode: "running", score: 0,
    velocity: [...velocity], collected: new Set(), active: new Set()
  };
}

// n hướng từ bề mặt về phía xe, phải là vector đơn vị.
// Đây là phản ứng với bề mặt có chuyển động cho trước.
function respond(v, n, e, surface = [0, 0]) {
  if (![...v, ...n, e, ...surface].every(Number.isFinite) ||
      Math.abs(Math.hypot(...n) - 1) > 1e-6 || e < 0 || e > 1) {
    throw new Error("invalid response parameters");
  }
  const u = [v[0] - surface[0], v[1] - surface[1]];
  const vn = u[0] * n[0] + u[1] * n[1];
  const correction = (1 + e) * Math.min(vn, 0);
  return [v[0] - correction * n[0], v[1] - correction * n[1]];
}

function normalizeContacts(raw) {
  if (!Array.isArray(raw)) throw new Error("contacts must be an array");
  const byId = new Map();
  for (const item of raw) {
    if (!item || typeof item.id !== "string" ||
        !/^[A-Za-z0-9:_-]+$/.test(item.id) || !TYPES.has(item.type)) {
      throw new Error("invalid contact identity");
    }
    const c = { id: item.id, type: item.type };
    if (solid(c)) {
      if (!Array.isArray(item.n) || item.n.length !== 2 ||
          !item.n.every(Number.isFinite) ||
          Math.abs(Math.hypot(...item.n) - 1) > 1e-6) {
        throw new Error("invalid contact normal");
      }
      c.n = [...item.n];
    }
    const previous = byId.get(c.id);
    if (previous && JSON.stringify(previous) !== JSON.stringify(c)) {
      throw new Error("conflicting contact with same id");
    }
    byId.set(c.id, c); // Báo cáo trùng hợp lệ chỉ còn một bản.
  }
  const contacts = [...byId.values()].sort(compareId);
  if (contacts.filter(solid).length > 1) {
    throw new Error("toy controller supports only one solid contact");
  }
  return contacts;
}

function step(state, batch) {
  // Bản tin cũ sau reset không tác động lượt mới.
  if (batch.session !== state.session) return { state, events: [] };
  if (!Number.isInteger(batch.tick) || batch.tick <= state.tick) {
    throw new Error("tick must advance exactly once per submitted batch");
  }
  if (state.mode !== "running") {
    return { state: { ...state, tick: batch.tick }, events: [] };
  }

  // Hoàn tất xác minh trước khi tạo bất kỳ thay đổi được chốt nào.
  const contacts = normalizeContacts(batch.contacts);
  const next = {
    ...state, tick: batch.tick, velocity: [...state.velocity],
    collected: new Set(state.collected),
    active: new Set(contacts.map(c => c.id))
  };
  const events = [];

  // Luật ưu tiên: ngoài sân hủy mọi phần thưởng mới của bước này.
  if (contacts.some(c => c.type === "void")) {
    next.mode = "lost";
    next.velocity = [0, 0];
    return { state: next, events: [{ type: "lost" }] };
  }

  // Giai đoạn phản ứng chuyển động của bộ điều khiển đồ chơi.
  const face = contacts.find(solid);
  let impact = null;
  if (face) {
    const before = next.velocity;
    const approach = -(before[0] * face.n[0] + before[1] * face.n[1]);
    next.velocity = respond(before, face.n, face.type === "bumper" ? 0.8 : 0);
    if (approach > 0.5) {
      impact = { type: "impact", id: face.id, speed: approach };
    }
  }

  // Nhặt thẻ trước, để giao ngay cùng bước là một luật chủ đích.
  for (const c of contacts) {
    if (c.type === "token" && !next.collected.has(c.id)) {
      next.collected.add(c.id);
      next.score += 10;
      events.push({ type: "collected", id: c.id });
    }
  }
  const docks = contacts.filter(c => c.type === "dock");
  if (docks.length && next.collected.size > 0) {
    next.mode = "won";
    next.score += 100;
    next.velocity = [0, 0];
    events.push({ type: "won", id: docks[0].id });
  } else {
    for (const dock of docks) {
      if (!state.active.has(dock.id)) {
        events.push({ type: "dock-locked", id: dock.id });
      }
    }
  }
  // Ở đây lượt kết thúc không phát thêm âm va đập.
  if (next.mode === "running" && impact) events.push(impact);
  return { state: next, events };
}

// Tự kiểm tra: không cần engine hay hình ảnh.
let checks = 0;
function check(name, fn) {
  fn(); checks += 1; console.log("PASS:", name);
}
function near(actual, expected) {
  actual.forEach((x, i) => assert.ok(Math.abs(x - expected[i]) < 1e-9));
}
const wall = { id: "wall:1", type: "wall", n: [-1, 0] };
const bumper = { id: "pad:1", type: "bumper", n: [-1, 0] };
const token = { id: "token:1", type: "token" };
const dock = { id: "dock:1", type: "dock" };
const outside = { id: "outside:1", type: "void" };
const batch = (tick, contacts, session = 1) => ({ session, tick, contacts });

check("slide keeps tangential speed", () => {
  near(respond([6, 2], [-1, 0], 0), [0, 2]);
});
check("bounce and separating motion", () => {
  near(respond([6, 2], [-1, 0], 0.8), [-4.8, 2]);
  near(respond([-3, 2], [-1, 0], 0.8), [-3, 2]);
});
check("moving surface uses relative velocity", () => {
  near(respond([6, 2], [-1, 0], 0.8, [1, 0]), [-3, 2]);
});
check("duplicate reports cannot cause double response", () => {
  const r = step(makeState(1, [6, 2]), batch(1, [bumper, bumper]));
  near(r.state.velocity, [-4.8, 2]);
  assert.equal(r.events.filter(e => e.type === "impact").length, 1);
  const r2 = step(r.state, batch(2, [bumper]));
  near(r2.state.velocity, [-4.8, 2]);
  assert.equal(r2.events.length, 0);
});
check("token cannot score on stay or re-entry", () => {
  let s = step(makeState(1), batch(1, [token, token])).state;
  s = step(s, batch(2, [token])).state;
  s = step(s, batch(3, [])).state;
  s = step(s, batch(4, [token])).state;
  assert.equal(s.score, 10);
});
check("locked feedback occurs only on entry", () => {
  const r = step(makeState(1), batch(1, [dock]));
  assert.equal(r.events[0].type, "dock-locked");
  assert.equal(step(r.state, batch(2, [dock])).events.length, 0);
});
check("token and dock order does not change outcome", () => {
  const a = step(makeState(1), batch(1, [dock, token]));
  const b = step(makeState(1), batch(1, [token, dock]));
  assert.equal(a.state.mode, "won");
  assert.equal(a.state.score, 110);
  assert.deepEqual(a.events, b.events);
  assert.equal(b.state.score, a.state.score);
});
check("outside overrides delivery and collection", () => {
  const r = step(makeState(1, [6, 2]), batch(1, [token, dock, outside]));
  assert.equal(r.state.mode, "lost");
  assert.equal(r.state.score, 0);
  assert.equal(r.state.collected.size, 0);
  near(r.state.velocity, [0, 0]);
  assert.deepEqual(r.events, [{ type: "lost" }]);
});
check("finished round cannot gain more points", () => {
  const won = step(makeState(1), batch(1, [token, dock])).state;
  const r = step(won, batch(2, [{ id: "token:2", type: "token" }]));
  assert.equal(r.state.score, 110);
  assert.equal(r.events.length, 0);
});
check("old session ignored and duplicate tick rejected", () => {
  const s = step(makeState(2), batch(1, [], 2)).state;
  assert.equal(step(s, batch(99, [token], 1)).state, s);
  assert.throws(() => step(s, batch(1, [token], 2)), /tick/);
});
check("invalid geometry cannot partially modify state", () => {
  const s = makeState(1, [6, 2]);
  assert.throws(() => step(s, batch(1, [token, wall, bumper])), /one solid/);
  assert.equal(s.score, 0);
  assert.equal(s.collected.size, 0);
  near(s.velocity, [6, 2]);
  assert.throws(() => respond([6, 2], [-2, 0], 0), /invalid/);
});
console.log(`ALL ${checks} CHECKS PASSED`);
```

### 7.1. Đọc kết quả thay vì chỉ nhìn xe chạy

Kết quả cuối chương trình là `ALL 11 CHECKS PASSED`. Mỗi kiểm tra nhằm bảo vệ một điều khoản trong bảng luật, không chỉ kiểm tra chương trình có chạy hay không.

Ví dụ cùng bước xuất hiện thẻ và đích: dù mảng đầu vào là `[dock, token]` hay `[token, dock]`, kết quả đều là `won`, 110 điểm. Nếu có thêm ngoài sân, kết quả là `lost`, 0 điểm mới và không có thẻ mới được ghi nhận. Điểm đã có từ các bước trước vẫn được giữ, vì luật chỉ hủy phần thưởng **mới trong bước**, không xóa lịch sử.

Hàm không trực tiếp phát âm thanh. Mảng `events` là đầu ra để lớp trình diễn sử dụng sau khi chốt trạng thái. Trong ứng dụng có phát lại, hãy gắn khóa như `(session, tick, eventIndex)` để lớp trình diễn không phát lại cùng âm thanh khi nhận kết quả trùng. Bộ ví dụ từ chối việc nộp lại cùng `tick` trong một lượt, nhưng đường truyền thực tế có thể cần cơ chế xác nhận và lưu kết quả riêng.

### 7.2. Vì sao sản phẩm mẫu chọn thiết kế này?

1. **Xác minh trước, chốt sau:** `normalizeContacts` chạy trước khi tạo trạng thái kế tiếp. Nếu cùng ID có hai vai trò hoặc có hai mặt rắn ngoài khả năng mô hình, hàm ném lỗi mà không cộng dở điểm hay sửa `Set` của trạng thái gốc. Đây là nhánh ngoại lệ có kiểm thử, không phải trường hợp bị âm thầm bỏ qua.
2. **Tách phạm vi danh tính:** `active` là ảnh chụp của bước hiện tại để nhận biết mới vào đích, còn `collected` tồn tại suốt lượt để ngăn nhận lại thẻ. Reset tạo `session` mới và làm rỗng cả hai tập; đối tượng sinh lại cần thế hệ mới trong ID. Một thời gian chờ chung không thay thế được ba phạm vi này.
3. **Ưu tiên thành các giai đoạn:** kiểm tra ngoài sân trước mọi phần thưởng, nhặt thẻ trước kiểm tra đích, rồi chặn tương tác khi lượt đã kết thúc. Vì thế chính sách thắng/thua không phụ thuộc thứ tự callback hay thứ tự mảng đầu vào.
4. **Trình diễn sau trạng thái:** hàm trả `events` thay vì gọi âm thanh trong bộ luật. Âm thanh hỏng hoặc bị người chơi tắt không ngăn việc cộng điểm; ngược lại, lớp trình diễn chỉ cần phát những sự kiện đã được bộ luật chấp thuận.

### 7.3. Các giới hạn không được bỏ qua khi tích hợp

- `tick` phải tăng, nhưng ví dụ không bắt buộc tăng đúng một đơn vị; nó không tự chạy bù các bước bị thiếu.
- `makeState` được gọi bằng dữ liệu cấu hình nội bộ hợp lệ. Nếu nhận trạng thái hoặc vận tốc từ mạng, cần xác minh thêm ở ranh giới đó.
- Ảnh chụp rỗng nghĩa là không còn tiếp xúc. Mất một gói dữ liệu không được tự động coi là ảnh chụp rỗng.
- Bản ghi sự kiện phải được sao chép trong thời hạn API cho phép. Không giữ tham chiếu dữ liệu tạm của engine sang bước sau.
- Phép tính bằng số thực có sai số. Kiểm tra số gần bằng nhau bằng ngưỡng phù hợp đơn vị, không dùng chuỗi số in ra làm tiêu chuẩn vật lý.
- Việc sắp ID chỉ ổn định thứ tự bộ luật này; tính đồng bộ đa người chơi còn liên quan nguồn trạng thái có thẩm quyền, đầu vào theo bước và chính sách hiệu chỉnh.

## 8. Tích hợp với engine và thiết kế phản hồi

### 8.1. Chọn một chủ sở hữu cho phản ứng chuyển động

| Kiểu đối tượng | Cách tiếp cận thường phù hợp | Điều cần tránh |
|---|---|---|
| Xe do mã điều khiển chính xác | Bộ điều khiển nhân vật/kinematic với trượt hoặc nảy do bạn chọn | Ghi đè vận tốc sau giải mà không biết thành phần engine đã sửa |
| Hòm hàng có khối lượng và quay | Vật thể động, vật liệu và bộ giải engine | Đặt transform liên tục để ép kết quả, làm bộ giải mất tính nhất quán |
| Vùng nhận hàng | Sensor/trigger, kiểm tra trạng thái | Vô tình tạo mặt rắn chặn xe trước khi vào vùng |
| Đệm tăng tốc kiểu arcade | Quy tắc vận tốc hoặc xung lực được thiết kế rõ | Kết hợp cả hệ số nảy và boost mà không tính tổng kết quả |

Kiểm tra tài liệu chính xác của engine đang dùng: callback có diễn ra trong lúc giải hay sau bước không, có được xóa body ngay không, pháp tuyến hướng về phía nào, sự kiện có thể bị chia thành nhiều cặp shape không. Không sao chép nguyên giả định API từ engine này sang engine khác.

### 8.2. Phản hồi phải giải thích được luật

Nếu tường không nảy nhưng đệm nảy, hãy phân biệt hình ảnh và âm thanh của hai loại mặt. Nếu vùng nhận hàng khóa vì thiếu thẻ, phản hồi nên nói điều kiện còn thiếu thay vì chỉ phát một tiếng báo chung chung.

Âm va đập nên dựa vào mức độ va chạm như tốc độ tiến vào mặt hoặc thông tin xung lực phù hợp API, có ngưỡng và ngân sách âm thanh. Không phát âm cho tiếp xúc đứng yên chỉ vì còn báo cáo chạm. Ngưỡng `0.5` trong mã là đơn vị vận tốc giả định của nguyên mẫu, không phải giá trị dùng chung cho mọi trò chơi.

Đối với tay cầm, rung là phần trình diễn. Tắt rung hoặc giảm hiệu ứng vì tùy chọn trợ năng không được làm thay đổi hệ số nảy, điểm số hay khả năng hoàn thành.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Xe nảy về phía tường | Pháp tuyến ngược hoặc chưa chuẩn hóa khiến kiểm tra dấu và độ lớn phản ứng sai | Vẽ `n` để kiểm tra chiều từ mặt về xe; chuyển chiều tại adapter và xác minh vector đơn vị. Với `v=(6,2)`, `n=(-1,0)`, `e=0.8` phải ra `(-4.8,2)` |
| Xe đổi chiều liên tục hoặc tăng tốc khi sát đệm | Phản xạ cả lúc đi ra hoặc cộng boost mỗi báo cáo, tạo năng lượng và dao động ngoài luật | Dùng thành phần vận tốc tương đối tiến vào: chỉ phản ứng khi `u·n<0`; gộp báo cáo cùng thực thể và không áp dụng nảy thủ công nếu engine đã nảy |
| Cùng một thẻ cho nhiều điểm | Dùng callback/collider làm đơn vị phần thưởng khiến duy trì hoặc tái vào nhận lại điểm | Gộp theo ID thực thể có thế hệ; chỉ cộng khi ID chưa nằm trong `collected`, lưu tập này suốt lượt và xóa khi reset |
| Ở trong đích phát âm khóa liên tục | Không phân biệt mới vào với duy trì nên thông báo lặp mỗi bước | Tính mới vào bằng ID hiện tại không nằm trong `active` trước đó; chỉ phát `dock-locked` ở lần vào. Chỉ dùng cách này khi có ảnh chụp tiếp xúc đầy đủ |
| Vừa hiện thắng vừa hiện thua | Hai callback tự kết thúc lượt nên kết quả phụ thuộc thứ tự và có thể thưởng sai | Gom sự kiện theo bước, xét ngoài sân trước nhặt thẻ/đích rồi chốt `mode` tại một nơi; thêm kiểm thử đảo thứ tự mảng vẫn chỉ ra `lost` |
| Chỉ xuyên tường khi tốc độ cao | Dò rời rạc bỏ qua bề mặt giữa hai mẫu; sửa vận tốc sau đó không khôi phục vị trí hợp lệ | Dùng truy vấn quét hoặc CCD phù hợp engine, di chuyển tới thời điểm chạm hợp lệ; kiểm thử tốc độ cực đại, collider mỏng và bước mô phỏng đã chọn |
| Rung mạnh khi chạm vật thể động | Hiệu chỉnh transform thủ công tranh chấp với bộ giải khiến hai cơ chế liên tục sửa lẫn nhau | Bỏ thao tác đẩy vị trí trong callback của body động; giao giải tiếp xúc cho engine. Nếu dùng bộ điều khiển tự viết, quản lý cả vị trí lẫn phần chuyển động còn lại ở cùng một nơi |
| Reset xong lại nhận điểm cũ | Sự kiện không gắn lượt/thế hệ nên bản tin trễ hoặc ID tái sử dụng bị nhận nhầm | Tạo `session` mới khi reset, từ chối bản tin khác session trước khi xử lý; thêm thế hệ vào ID khi sinh lại vật phẩm và kiểm thử bản tin lượt cũ không sửa trạng thái |

Một bản ghi hữu ích cho lỗi luật chơi gồm: `session`, `tick`, trạng thái trước, các ID/vai trò được chấp nhận, pháp tuyến cần thiết, quy tắc ưu tiên được chọn và trạng thái sau. Hạn chế in mọi điểm chạm qua mọi khung hình trong bản phát hành; lượng log quá lớn có thể che mất nguyên nhân và ảnh hưởng hiệu năng.

## Bài thực hành

### Bài 1: Tính phản ứng của một mặt đứng yên

Xe có `v = (4, -3)`, pháp tuyến đơn vị `n = (0, 1)`, bề mặt đứng yên. Tính kết quả với `e = 0` và `e = 0,5`. Sau đó cho biết vì sao `v = (4, 2)` không được phản xạ với cùng pháp tuyến.

<details>
<summary>Đáp án Bài 1 và giải thích</summary>

`v·n = -3`, nên xe đang đi vào bề mặt. Với `e = 0`, loại thành phần theo pháp tuyến đang hướng vào mặt: kết quả `(4, 0)`. Với `e = 0,5`, thành phần pháp tuyến sau nảy là `1,5`, kết quả `(4, 1.5)` trong ký pháp mã nguồn. Thành phần ngang giữ nguyên vì mô hình không có ma sát.

Với `(4, 2)`, tích vô hướng bằng `2 > 0`: xe đang đi ra. Phản xạ tiếp sẽ kéo nó quay lại mặt. Công thức dùng `min(v·n, 0)` nên giữ vận tốc này.

</details>

### Bài 2: Sự kiện đồng thời và trạng thái lịch sử

Xe đang chạy, đã có 20 điểm từ hai thẻ cũ. Trong cùng một bước, xe chạm một thẻ mới, vùng nhận hàng và ngoài sân. Theo chính sách bài học, kết quả trạng thái, điểm và thẻ mới là gì? Nếu bỏ ngoài sân khỏi bước đó thì kết quả đổi ra sao?

<details>
<summary>Đáp án Bài 2 và giải thích</summary>

Có ngoài sân: trạng thái `lost`, vận tốc bằng không, vẫn 20 điểm, thẻ mới không được thêm. Ưu tiên ngoài sân ngăn phần thưởng mới, không xóa điểm từ bước trước.

Không có ngoài sân: nhận thẻ mới thêm 10 điểm, sau đó hoàn thành thêm 100 điểm, tổng 130 điểm, trạng thái `won`. Điều kiện có thẻ được đánh giá sau giai đoạn nhận thẻ của bước hiện tại. Các sự kiện trình diễn phản ánh kết quả đã chốt, không tự tính lại điểm.

</details>

### Bài 3: Thêm vùng sạc mà không làm hỏng luật nhận thẻ

Thiết kế vùng `charger` nạp 12 đơn vị năng lượng mỗi giây, tối đa 100. Xe vào một vùng sạc trong 2,5 giây mô phỏng, năng lượng đầu là 80. Cần lưu gì để không nạp gấp đôi khi vùng sạc có hai collider? Tính kết quả cuối. Nêu chính sách nếu hai vùng sạc chồng lấp.

<details>
<summary>Đáp án Bài 3: một phương án thiết kế</summary>

Dùng ID thực thể vùng sạc để gộp báo cáo collider trong mỗi bước. Khi xe còn trong vùng, cập nhật theo thời gian mô phỏng: `energy = min(100, energy + 12 * dt)`. Không đánh dấu vùng sạc “đã dùng vĩnh viễn” như thẻ hàng, vì đây là tác dụng duy trì.

Lượng nạp lý thuyết là `12 × 2,5 = 30`; từ 80 tăng đến giới hạn 100, không phải 110. Một chính sách rõ ràng cho hai vùng chồng lấp là lấy tốc độ lớn nhất trong các vùng, không cộng dồn. Chính sách cộng dồn cũng có thể hợp lệ nếu được chủ động thiết kế, giới hạn và truyền đạt. Cần thêm kiểm thử đổi `dt`, nhiều collider cùng ID, hai vùng khác ID, rời vùng và lượt đã kết thúc. Với trò chơi có đồng hồ hết hạn trong chính bước đó, phải quy định có chia bước tại thời điểm hết hạn hay không.

</details>

### Bài 4: Thiết kế nghiệm thu qua reset, tái vào và tái sử dụng ID

Bắt đầu bằng `makeState(7)`, điểm 0, chưa thu thập thẻ. Mỗi hàng dưới là một ảnh chụp đầy đủ độc lập theo bước; sau mỗi lần xử lý hợp lệ, dùng trạng thái trả về cho hàng kế tiếp. Các đối tượng `dock:A` có loại `dock`, các ID bắt đầu `token:` có loại `token`. Bản lặp cùng ID trong một hàng là hai báo cáo giống hệt từ hai collider. Thẻ `g2` và `g3` là những thực thể mới sinh hợp lệ, không phải bản báo sai của thẻ `g1`.

| Lần nộp | Session | Tick | Danh sách tiếp xúc |
|---|---|---|---|
| 1 | 7 | 1 | `[dock:A]` |
| 2 | 7 | 2 | `[dock:A, dock:A]` |
| 3 | 7 | 3 | `[]` |
| 4 | 7 | 4 | `[dock:A]` |
| Reset trước lần 5 | Tạo `makeState(8)` | `-1` | Trạng thái lượt mới thay thế hoàn toàn lượt 7 |
| 5 | 7 | 5 | `[token:5:g1]` |
| 6 | 8 | 1 | `[token:5:g1, token:5:g1]` |
| 7 | 8 | 2 | `[token:5:g1, token:5:g2]` |
| 8 | 8 | 3 | `[dock:A]` |
| 9 | 8 | 4 | `[token:5:g3]` |

**Đầu ra cần nộp:** bảng `mode`, điểm, `state.tick` và danh sách loại sự kiện sau mỗi lần 1–9; chỉ rõ ID thẻ được chấp nhận ở lần 6–7. Viết ba tiêu chí nghiệm thu phân biệt chống lặp trong bước, trong lần ở vùng và trong cả lượt. Giải thích vì sao lần 5 không được làm hỏng việc nhận tick 1 của lượt mới.

<details>
<summary>Đáp án Bài 4 và tiêu chí nghiệm thu</summary>

| Lần nộp | Mode | Điểm | Tick lưu | Sự kiện |
|---|---|---|---|---|
| 1 | `running` | 0 | 1 | `dock-locked` cho `dock:A` |
| 2 | `running` | 0 | 2 | Không có |
| 3 | `running` | 0 | 3 | Không có |
| 4 | `running` | 0 | 4 | `dock-locked` cho `dock:A` |
| 5 | `running` | 0 | -1 | Không có; bỏ qua bản tin lượt 7 |
| 6 | `running` | 10 | 1 | Một `collected` cho `token:5:g1` |
| 7 | `running` | 20 | 2 | Một `collected` cho `token:5:g2` |
| 8 | `won` | 120 | 3 | Một `won` cho `dock:A` |
| 9 | `won` | 120 | 4 | Không có; không nhận `token:5:g3` |

Ba tiêu chí nghiệm thu: (1) bản lặp trong lần 6 chỉ cho một thẻ và 10 điểm vì gộp theo thực thể; (2) lần 2 không lặp thông báo, nhưng ra ở lần 3 rồi vào lại ở lần 4 phải báo khóa lần nữa vì `active` có phạm vi lần ở vùng; (3) `g1` ở lần 7 không được nhận lại, còn `g2` được nhận vì là thực thể thế hệ mới, nên `collected` theo lượt không được dùng ID slot đơn thuần.

Ở lần 5, kiểm tra session diễn ra trước kiểm tra hoặc cập nhật tick, nên trạng thái mới vẫn có `tick=-1`; tick 1 của session 8 còn hợp lệ. Tại lần 9, lượt đã kết thúc giữ điểm và không tạo sự kiện dù vẫn ghi tick mới. Điều này tách rõ tiến trình nhận bước với quyền thay đổi kết quả lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một trigger báo chồng lấp đúng vẫn có thể dẫn đến luật thắng/thua sai?
2. Phản ứng trượt có đồng nghĩa với việc hai hình hết xuyên nhau không? Giải thích trách nhiệm còn thiếu.
3. Khi mặt tiếp xúc đang di chuyển, vì sao phải xét `u=v-v_s` thay vì chỉ xét `v·n`?
4. Tại sao danh sách chỉ có sự kiện bắt đầu không đủ để suy ra việc xe đã rời vùng?
5. Sắp xếp ID trước khi xử lý có bảo đảm toàn bộ mô phỏng vật lý đồng nhất trên mọi máy không?
6. Nếu âm thanh bị tắt, bộ luật có nên bỏ qua việc nhặt thẻ không? Lớp nào quyết định phát sự kiện và lớp nào quyết định có phát âm?

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Trigger chỉ cung cấp dữ kiện hình học, không biết ưu tiên luật hay trạng thái lượt. Nếu nhiều callback tự đổi kết quả, cùng một bước vẫn có thể vừa thắng vừa thua; bộ luật phải gom dữ kiện rồi quyết định một lần theo chính sách đã công bố.
2. Không. Phép trượt chỉ bỏ thành phần vận tốc hướng vào mặt; độ xuyên và vị trí hợp lệ cần bộ giải vị trí hoặc chuyển động quét của bộ điều khiển. Đổi vận tốc sau khi đã xuyên sâu không tự đưa xe về mặt tiếp xúc.
3. Điều kiện tiến vào/rời ra phụ thuộc chuyển động tương đối với mặt. Xe có thể đứng yên trong thế giới nhưng vẫn bị một mặt đang tiến tới va vào; dùng `v` đơn lẻ bỏ qua điều đó. Sau khi xử lý trong hệ tương đối phải cộng lại `v_s` để trả về vận tốc thế giới.
4. Không xuất hiện sự kiện bắt đầu mới không có nghĩa là tiếp xúc đã kết thúc. Cần ảnh chụp đầy đủ hoặc các sự kiện kết thúc để duy trì tập tiếp xúc; mất dữ liệu cũng không được coi là ảnh chụp rỗng.
5. Không. Nó chỉ ổn định thứ tự xử lý của bộ luật trong phạm vi hợp đồng đầu vào. Bộ giải nhiều ràng buộc, sai số số thực, bước mô phỏng và nguồn trạng thái vẫn có thể khác; đa người chơi cần chính sách đồng bộ riêng.
6. Không bỏ nhặt thẻ. Bộ luật chốt việc nhận thẻ và tạo `collected`; lớp trình diễn đọc sự kiện rồi áp dụng tùy chọn âm thanh/trợ năng. Tách hai lớp giúp việc tắt hoặc lỗi âm thanh không thay đổi điểm và điều kiện hoàn thành.

</details>

## Checklist trước khi xuất bản

- [ ] Viết bảng phản ứng cho từng vai trò, gồm hành vi khi `running` và sau khi lượt kết thúc.
- [ ] Xác nhận chiều pháp tuyến bằng một ca tiến vào và một ca rời mặt; từ chối pháp tuyến không đơn vị ở ranh giới dữ liệu.
- [ ] Kiểm tra trượt giữ thành phần tiếp tuyến, nảy đúng hệ số và mặt chuyển động dùng vận tốc tương đối.
- [ ] Chỉ định đúng một chủ sở hữu phản ứng chuyển động; không phản xạ hoặc đẩy vị trí lần nữa sau bộ giải engine.
- [ ] Phân biệt ảnh chụp tiếp xúc đầy đủ với danh sách thay đổi, không suy ra rời vùng từ một gói bị mất.
- [ ] Gộp collider theo thực thể, dùng thế hệ khi tái sử dụng ID và kiểm thử báo cáo trùng không nhận thêm điểm.
- [ ] Kiểm thử thẻ + đích và thẻ + đích + ngoài sân với thứ tự đầu vào đảo ngược vẫn đúng chính sách ưu tiên.
- [ ] Kiểm thử ra rồi vào lại vùng khóa, tiếp xúc duy trì, reset và bản tin session cũ theo đúng phạm vi chống lặp.
- [ ] Chứng minh dữ kiện lỗi không sửa dở trạng thái và trường hợp nhiều mặt rắn được giải hoặc bị từ chối rõ ràng.
- [ ] Chạy lại toàn bộ kiểm thử JavaScript, xác nhận 11 dòng `PASS` và dòng `ALL 11 CHECKS PASSED`.
- [ ] Kiểm tra lớp trình diễn chỉ dùng kết quả đã chốt; tắt âm/rung không thay đổi điểm hoặc trạng thái lượt.

## 9. Tóm tắt

Phản ứng va chạm đáng tin cậy bắt đầu từ hợp đồng dữ liệu và luật rõ ràng. Dữ kiện tiếp xúc không tự quyết định điểm số; phép phản xạ vận tốc không tự chống xuyên; callback không mặc nhiên đại diện cho một hành động duy nhất của người chơi.

Hãy xác định ai giải chuyển động, chuẩn hóa pháp tuyến, phân biệt lúc mới chạm với lúc còn chạm, dùng ID đúng phạm vi để chống lặp và chỉ chốt kết quả lượt tại một nơi. Khi có nhiều điều kiện cùng bước, bảng ưu tiên phải quyết định kết quả thay cho thứ tự callback. Cuối cùng, phát hình ảnh và âm thanh từ trạng thái đã chốt để điều người chơi cảm nhận khớp với điều trò chơi thực sự ghi nhận.

## Tài liệu tham khảo

- [Godot: Using CharacterBody2D/3D](https://docs.godotengine.org/en/stable/tutorials/physics/using_character_body_2d.html): lựa chọn cách di chuyển và xử lý phản ứng của bộ điều khiển nhân vật.
- [Box2D: Simulation](https://box2d.org/documentation/md_simulation.html): bước mô phỏng, vật liệu tiếp xúc, sự kiện tiếp xúc và các giới hạn cần chú ý khi tích hợp bộ giải.
- [Godot: Area2D](https://docs.godotengine.org/en/stable/classes/class_area2d.html): vùng phát hiện đi vào, đi ra và chồng lấp, hữu ích cho các tương tác không chặn chuyển động.

Các trang trên là tài liệu chính thức, đã đối chiếu khi biên soạn. API và tên tùy chọn cụ thể cần được kiểm tra theo phiên bản engine của dự án; ví dụ JavaScript trong bài là mô hình giáo dục độc lập, không gọi các API đó.
