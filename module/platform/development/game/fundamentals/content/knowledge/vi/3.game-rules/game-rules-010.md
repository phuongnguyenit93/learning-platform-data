# Chuyển luật chơi thành mô hình có thể lập trình và kiểm thử

> Trọng tâm của bài học là biến mô tả luật chơi thành dữ liệu, lệnh, điều kiện và kết quả có thể kiểm chứng, thay vì để mỗi callback tự diễn giải một phần luật. Nguyên tắc cốt lõi: cùng trạng thái và cùng đầu vào hợp lệ phải tạo ra kết quả theo một hợp đồng rõ ràng; hình ảnh và âm thanh trình bày kết quả đó, không quyết định lại luật.

## Mục tiêu học tập

- Tách một đoạn luật tự nhiên thành trạng thái, lệnh, điều kiện chấp nhận, thay đổi và điều kiện kết thúc.
- Viết bảng chuyển cùng các bất biến đủ cụ thể để lập trình viên và người thiết kế đối chiếu.
- Hiện thực một lõi luật nhỏ không phụ thuộc giao diện, có đường đi thắng, thua và từ chối đầu vào.
- Chuyển ví dụ luật thành kiểm tra tự động, rồi bổ sung kiểm tra tính chất trên các trạng thái đạt tới.
- Phân biệt điều đã được kiểm chứng trong mô hình với điều còn phải kiểm tra khi tích hợp vào game.

## 1. Từ câu mô tả tới hợp đồng thực thi

Câu “Người chơi lấy kiện hàng rồi mang về trạm trước khi hết lượt” đủ để hình dung một ý tưởng, nhưng chưa đủ để hai người viết cùng một chương trình. Các câu hỏi còn bỏ ngỏ gồm: đứng gần hay đứng đúng ô thì lấy được; di chuyển sai có mất lượt không; giao hàng ở lượt cuối tính thắng hay thua; hoạt ảnh giao hàng bị ngắt thì kết quả có bị mất không?

Một **mô hình luật thực thi được** xác định cách hệ thống phản ứng trong một phạm vi cụ thể. Nó có thể là bảng dữ liệu kèm bộ xử lý, hàm chuyển trạng thái, máy trạng thái hoặc một tập đối tượng. Không phải game nào cũng cần công cụ mô hình hóa riêng. Điều quan trọng là chọn biểu diễn đủ rõ để trả lời các câu hỏi trên và đủ nhỏ để kiểm tra.

Với một trò chơi rời rạc, ta có thể viết quan hệ:

```text
chuyển(trạng_thái, lệnh) → kết_quả
kết_quả = trạng_thái_sau + chấp_nhận/từ_chối + sự_kiện_kết_quả
```

Nếu mô hình có ngẫu nhiên, thời gian hoặc quyết định từ bên ngoài, những dữ kiện đó cũng phải có chỗ trong đầu vào hoặc trạng thái. Không gọi đồng hồ và bộ sinh số ngẫu nhiên tùy tiện ở nhiều nơi rồi vẫn kỳ vọng phát lại chính xác.

### 1.1. Năm phần cần lấy ra khỏi lời mô tả

| Thành phần | Câu hỏi cần trả lời | Ví dụ trong game giao kiện |
| --- | --- | --- |
| Trạng thái | Cần nhớ gì để quyết định bước tiếp theo? | Vị trí, năng lượng, lượt, vị trí sở hữu kiện, pha chơi |
| Lệnh | Người chơi đang yêu cầu làm gì? | Đi sang phải, lấy kiện, giao kiện, chờ |
| Điều kiện chấp nhận | Khi nào yêu cầu được thực hiện? | Đi không ra ngoài đường, còn năng lượng |
| Thay đổi | Điều gì được xác nhận khi chấp nhận? | Vị trí tăng một, năng lượng giảm một, lượt giảm một |
| Kết quả và bất biến | Sau đó điều gì phải đúng? | Không nhân đôi kiện; giao thành công kết thúc thắng |

“Đổi màu nút lấy kiện” không thuộc trạng thái sở hữu kiện. Đó là quyết định trình bày dựa trên trạng thái hoặc sự kiện. Nếu người chơi tắt hiệu ứng, luật vẫn phải hoạt động.

### 1.2. Chốt phạm vi trước khi tổng quát hóa

Trong bài này, mỗi lệnh hoàn tất nguyên khối, được xử lý tuần tự, trên một máy, trong một màn hữu hạn. Không có mạng, tài khoản, nhiều kiện, vật lý liên tục hoặc lưu tự động. Chúng không bị phủ nhận; chúng được để ngoài phạm vi nhằm kiểm tra được lõi luật trước.

Khi mở rộng sang nhiều người, ta cần thêm quyền quyết định, thứ tự lệnh, phiên và xử lý trùng. Khi thêm vật lý liên tục, ta cần định nghĩa bước mô phỏng, thời điểm va chạm và cách đo thời gian. Không thể giữ nguyên mọi giả định của ví dụ rồi tuyên bố đã giải quyết những vấn đề đó.

## 2. Dùng biểu diễn làm giảm khả năng mâu thuẫn

### 2.1. Chọn trạng thái có thẩm quyền và dữ liệu suy ra

Giả sử kiện hàng chỉ có ba tình trạng: ở nguồn, đang mang hoặc đã giao. Thay vì ba cờ `atSource`, `carrying`, `delivered`, dùng một giá trị:

```text
parcel ∈ {at-source, carried, delivered}
```

Ba cờ độc lập cho phép những tổ hợp vô nghĩa như vừa ở nguồn vừa đã giao. Một trường liệt kê không giải quyết mọi lỗi, nhưng loại bỏ sự mâu thuẫn ấy ngay từ biểu diễn.

Không lưu thêm `canTake`, `canDeliver`, `isGameOver` nếu chúng chỉ suy ra từ dữ kiện hiện có và không có lý do quản lý phiên bản riêng. Một cờ phụ quên cập nhật có thể khiến giao diện và lõi luật nói ngược nhau. Nếu cần tối ưu dữ liệu suy ra, phải có quy tắc cập nhật và phép kiểm tra tính nhất quán cho bộ nhớ đệm đó.

### 2.2. Bất biến không chỉ là miền số

Bất biến là điều phải đúng ở các trạng thái mà mô hình công bố, gồm sau khởi tạo và sau mỗi chuyển được chấp nhận. Trong ví dụ:

- Vị trí là số nguyên từ 0 đến 3.
- Năng lượng là số nguyên từ 0 đến 3; lượt là số nguyên từ 0 đến 5.
- Kiện chỉ có đúng một tình trạng sở hữu.
- Pha thắng tương đương với kiện đã giao, và khi đó nhân vật đứng tại trạm 3.
- Pha đang chơi phải còn ít nhất một lượt và chưa giao kiện.
- Pha thua phải hết lượt mà chưa giao kiện.

Một trạng thái hợp lệ theo các bất biến chưa chắc **đạt tới được** từ khởi tạo. Ví dụ một cấu hình tùy ý có thể thỏa miền số nhưng không thể sinh từ chuỗi lệnh nào của màn. Phân biệt hai khái niệm này giúp không nhầm “bộ kiểm tra snapshot chấp nhận” với “đã chứng minh lịch sử hợp lệ”.

### 2.3. Không dùng một enum khổng lồ cho mọi tổ hợp

Pha `playing/won/lost` mô tả vòng đời màn; vị trí và năng lượng là dữ liệu bên trong. Không cần tên trạng thái kiểu `PlayingAt2With1EnergyCarrying`. Liệt kê mọi tổ hợp như vậy làm bảng khó bảo trì.

Ngược lại, nếu một hành vi thật sự khác theo pha, chẳng hạn không nhận lệnh sau kết thúc, hãy đặt quy tắc ấy ở một ranh giới chung. Không rải điều kiện `if (!won && !lost)` vào từng nút.

## 3. Viết bảng chuyển trước khi viết nhánh mã

Một dòng bảng chuyển nên có **lệnh → điều kiện → thay đổi → sự kiện**. Dùng câu cụ thể thay cho “cập nhật đúng theo luật”. Mỗi điều kiện từ chối cần nêu có tiêu tốn tài nguyên hay không.

Trong thiết kế minh họa, lệnh bị từ chối không mất lượt, không mất năng lượng và không phát sự kiện thành công. Đây là lựa chọn thiết kế của màn, không phải quy luật bắt buộc của mọi game. Game khác có thể cho động tác hụt tốn lượt, nhưng phải ghi rõ.

| Lệnh | Điều kiện riêng | Thay đổi trước khi xét kết thúc | Sự kiện khi chấp nhận |
| --- | --- | --- | --- |
| `MOVE(delta)` | `delta` là -1 hoặc 1; đích trong 0–3; năng lượng ít nhất 1 | Đổi vị trí, trừ 1 năng lượng, trừ 1 lượt | `Moved` |
| `TAKE` | Đứng ô 1; kiện còn ở nguồn | Kiện chuyển sang đang mang; trừ 1 lượt | `ParcelTaken` |
| `DELIVER` | Đứng ô 3; đang mang kiện | Kiện chuyển thành đã giao; trừ 1 lượt | `ParcelDelivered` |
| `WAIT` | Không có điều kiện riêng | Trừ 1 lượt | `Waited` |

Điều kiện chung: chỉ xử lý lệnh khi `phase` là `playing`, và lệnh phải đúng cấu trúc được công bố. Sau thay đổi, xét **đã giao → thắng**, nếu chưa giao mới xét **hết lượt → thua**. Năng lượng bằng 0 không tự làm thua; người chơi có thể đang ở trạm và vẫn còn lệnh giao hợp lệ.

### 3.1. Thứ tự là một phần của luật

Chuỗi sau chỉ có một kết quả đúng theo đặc tả:

```text
ban đầu → đi phải → lấy → đi phải → đi phải → giao
```

Lệnh giao tiêu tốn lượt thứ năm. Trạng thái sau lệnh có `turns = 0`, nhưng kiện đã giao nên là thắng. Nếu kiểm tra hết lượt trước khi hoàn tất giao, chương trình sẽ từ chối một chiến thắng mà bản thiết kế cho phép.

Không giải quyết xung đột bằng việc đặt `if` theo thứ tự “có vẻ chạy được”. Ghi ưu tiên vào đặc tả rồi dùng một ca kiểm tra để giữ nó qua những lần sửa sau.

### 3.2. Phân biệt từ chối lệnh với hỏng trạng thái

- Lệnh `MOVE(2)` từ một thiết bị đầu vào là yêu cầu sai. Trả mã từ chối và giữ trạng thái.
- Snapshot có năng lượng `NaN` là dữ liệu trạng thái không hợp lệ. Không âm thầm coi đó là một lệnh đi thất bại rồi tiếp tục phiên.

Ví dụ dùng ngoại lệ để báo trạng thái không hợp lệ ở ranh giới lõi. Khi tích hợp, lớp nạp dữ liệu cần bắt lỗi đó, không nhận snapshot và cho người chơi phục hồi theo chính sách phù hợp. Không để ngoại lệ không xử lý làm đóng ứng dụng.

## 4. Tách lõi chuyển trạng thái khỏi tác dụng phụ

Lõi luật không nên cần sprite, thiết bị âm thanh hoặc cảnh đang mở để tính xem có giao kiện được không. Tách những trách nhiệm này giúp chạy hàng trăm chuỗi hành động mà không dựng một cửa sổ game.

```mermaid
flowchart TD
    A["Nút bấm hoặc điều khiển"] --> B["Chuẩn hóa thành lệnh"]
    B --> C["Kiểm tra trạng thái và cấu trúc lệnh"]
    C --> D["Kiểm tra điều kiện riêng"]
    D -->|"Không đạt"| E["Giữ nguyên trạng thái và trả lý do"]
    D -->|"Đạt"| F["Tạo trạng thái mới và trừ lượt"]
    F --> G["Xét thắng trước rồi xét hết lượt"]
    G --> H["Kiểm tra bất biến"]
    H --> I["Công bố trạng thái và sự kiện kết quả"]
    I --> J["Giao diện, hình ảnh và âm thanh"]
    E --> J
```

Sự kiện `ParcelDelivered` là thông báo về việc đã xảy ra, không phải yêu cầu cấp thưởng. Nhạc thắng có thể phát trễ hoặc bị tắt; kết quả thắng không phụ thuộc callback của bản nhạc. Một sự kiện trình bày được phát lại không được tự tạo thêm một lần giao.

Với game chạy theo khung hình, lớp tích hợp nhận đầu vào và gọi lõi ở nhịp đã chọn. **Một khung hình không mặc nhiên bằng một lượt.** Nếu giữ phím khiến lớp tích hợp gửi 60 lệnh trong một giây, lõi sẽ xử lý 60 ý định theo luật hiện tại. Cần chốt ở lớp đầu vào: nhấn một lần, lặp có nhịp hay hành động liên tục.

## 5. Ví dụ hoàn chỉnh: mô hình luật và kiểm thử “Chuyến thư ngắn”

### 5.1. Đặc tả đủ để tự dựng lại

Đây là màn giả định phục vụ học tập, không phải trò chơi đã được chơi thử cân bằng.

- Đường có bốn ô đánh số 0, 1, 2, 3; nhân vật bắt đầu tại 0.
- Một kiện thư chờ tại ô 1, trạm nhận ở ô 3.
- Ban đầu có 3 năng lượng và 5 lượt.
- Chỉ di chuyển trái/phải một ô mỗi lệnh, tốn 1 năng lượng và 1 lượt.
- Lấy kiện khi đứng ô 1, giao kiện khi đứng ô 3, mỗi lệnh tốn 1 lượt nhưng không tốn năng lượng.
- Chờ tốn 1 lượt, không hồi năng lượng.
- Mọi lệnh không hợp lệ đều giữ nguyên trạng thái và không phát sự kiện thành công.
- Giao thành công thắng ngay, kể cả khi đó là lượt cuối. Nếu hết lượt mà chưa giao thì thua.
- Sau thắng hoặc thua, mọi lệnh trong phiên đều bị từ chối. Chơi lại tạo một trạng thái khởi tạo mới.

Đường đi thắng tối thiểu là `MOVE(1), TAKE, MOVE(1), MOVE(1), DELIVER`. Nó dùng hết ba năng lượng và năm lượt. Việc đường đi rất hẹp là có chủ đích để dễ kiểm tra ưu tiên lượt cuối; không phải đề xuất rằng mọi game nên chỉ có một lời giải.

### 5.2. Mã có thể chạy độc lập

Lưu toàn bộ khối dưới vào `chuyen-thu.cjs` rồi chạy `node chuyen-thu.cjs` trong môi trường có Node.js và `node:assert/strict`. Không cần cài thư viện. Khối chứa lõi luật, kiểm tra ví dụ, kiểm tra đầu vào sai và phép duyệt trạng thái đạt tới của chính màn này.

```javascript
'use strict';
const assert = require('node:assert/strict');

function initialState() {
  return {
    pos: 0,
    energy: 3,
    turns: 5,
    parcel: 'at-source',
    phase: 'playing'
  };
}

function assertState(s) {
  assert.ok(s && typeof s === 'object' && !Array.isArray(s));
  assert.ok(Number.isInteger(s.pos) && s.pos >= 0 && s.pos <= 3);
  assert.ok(Number.isInteger(s.energy) && s.energy >= 0 && s.energy <= 3);
  assert.ok(Number.isInteger(s.turns) && s.turns >= 0 && s.turns <= 5);
  assert.ok(['at-source', 'carried', 'delivered'].includes(s.parcel));
  assert.ok(['playing', 'won', 'lost'].includes(s.phase));
  assert.equal(s.phase === 'won', s.parcel === 'delivered');
  if (s.phase === 'won') assert.equal(s.pos, 3);
  if (s.phase === 'playing') assert.ok(s.turns > 0);
  if (s.phase === 'lost') {
    assert.equal(s.turns, 0);
    assert.notEqual(s.parcel, 'delivered');
  }
}

function isCommand(c) {
  if (!c || typeof c !== 'object' || Array.isArray(c)) return false;
  const keys = Object.keys(c).sort().join(',');
  if (c.type === 'MOVE') {
    return keys === 'delta,type' && (c.delta === -1 || c.delta === 1);
  }
  return keys === 'type' && ['TAKE', 'DELIVER', 'WAIT'].includes(c.type);
}

function transition(state, command) {
  assertState(state);
  const reject = reason => ({
    accepted: false, reason, state, events: []
  });

  // Kiểm tra cấu trúc trước pha: lý do từ chối có thứ tự ổn định.
  if (!isCommand(command)) return reject('BAD_COMMAND');
  if (state.phase !== 'playing') return reject('GAME_OVER');

  const next = { ...state };
  const events = [];
  switch (command.type) {
    case 'MOVE': {
      const target = state.pos + command.delta;
      if (target < 0 || target > 3) return reject('OUT_OF_BOUNDS');
      if (state.energy < 1) return reject('NO_ENERGY');
      next.pos = target;
      next.energy -= 1;
      events.push({ type: 'Moved', from: state.pos, to: target });
      break;
    }
    case 'TAKE':
      if (state.pos !== 1 || state.parcel !== 'at-source') {
        return reject('CANNOT_TAKE');
      }
      next.parcel = 'carried';
      events.push({ type: 'ParcelTaken' });
      break;
    case 'DELIVER':
      if (state.pos !== 3 || state.parcel !== 'carried') {
        return reject('CANNOT_DELIVER');
      }
      next.parcel = 'delivered';
      events.push({ type: 'ParcelDelivered' });
      break;
    case 'WAIT':
      events.push({ type: 'Waited' });
      break;
    default:
      throw new Error('Nhánh lệnh chưa được hiện thực');
  }

  next.turns -= 1;
  if (next.parcel === 'delivered') {
    next.phase = 'won';
    events.push({ type: 'GameWon' });
  } else if (next.turns === 0) {
    next.phase = 'lost';
    events.push({ type: 'GameLost' });
  }
  assertState(next);
  return { accepted: true, reason: null, state: next, events };
}

const right = { type: 'MOVE', delta: 1 };
const left = { type: 'MOVE', delta: -1 };
const take = { type: 'TAKE' };
const deliver = { type: 'DELIVER' };
const wait = { type: 'WAIT' };

function applyAccepted(start, commands) {
  let state = start;
  const trace = [];
  for (const command of commands) {
    const result = transition(state, command);
    assert.equal(result.accepted, true);
    trace.push(result);
    state = result.state;
  }
  return { state, trace };
}

// R1: thắng ở lượt cuối, không bị gán thua do lượt bằng 0.
const win = applyAccepted(initialState(), [right, take, right, right, deliver]);
assert.deepEqual(win.state, {
  pos: 3, energy: 0, turns: 0, parcel: 'delivered', phase: 'won'
});
assert.deepEqual(win.trace.at(-1).events.map(e => e.type),
  ['ParcelDelivered', 'GameWon']);

// R2: lệnh sai không làm thay đổi đầu vào hoặc tiêu lượt.
const start = initialState();
for (const command of [left, take, deliver, null,
  { type: 'MOVE', delta: 2 }, { type: 'WAIT', extra: true }]) {
  const before = JSON.stringify(start);
  const result = transition(start, command);
  assert.equal(result.accepted, false);
  assert.strictEqual(result.state, start);
  assert.deepEqual(result.events, []);
  assert.equal(JSON.stringify(start), before);
}

// R3: chờ đủ năm lần thì thua; lệnh sau kết thúc bị chặn.
const loss = applyAccepted(initialState(), [wait, wait, wait, wait, wait]);
assert.equal(loss.state.phase, 'lost');
assert.deepEqual(loss.trace.at(-1).events.map(e => e.type),
  ['Waited', 'GameLost']);
for (const terminal of [win.state, loss.state]) {
  const result = transition(terminal, wait);
  assert.equal(result.reason, 'GAME_OVER');
  assert.strictEqual(result.state, terminal);
}

// R4: lấy kiện hai lần không nhân đôi và không mất lượt lần hai.
const carrying = applyAccepted(initialState(), [right, take]).state;
const duplicateTake = transition(carrying, take);
assert.equal(duplicateTake.reason, 'CANNOT_TAKE');
assert.strictEqual(duplicateTake.state, carrying);

// R5: không đủ năng lượng không được cập nhật vị trí dở dang.
const exhausted = applyAccepted(initialState(), [right, left, right]).state;
assert.equal(exhausted.energy, 0);
const noEnergy = transition(exhausted, right);
assert.equal(noEnergy.reason, 'NO_ENERGY');
assert.strictEqual(noEnergy.state, exhausted);

// R6: cùng đầu vào cho kết quả cùng dữ kiện, không sửa trạng thái trước.
const frozen = Object.freeze(initialState());
assert.deepEqual(transition(frozen, right), transition(frozen, right));
assert.deepEqual(frozen, initialState());
assert.throws(() => transition({ ...initialState(), energy: NaN }, wait));

// Duyệt trạng thái đạt tới; tập lệnh gồm cả một lệnh sai có chủ đích.
const alphabet = [left, right, take, deliver, wait,
  { type: 'MOVE', delta: 0 }];
const keyOf = s => JSON.stringify([
  s.pos, s.energy, s.turns, s.parcel, s.phase
]);
const pending = [initialState()];
const seen = new Set([keyOf(pending[0])]);
let checked = 0;
for (let index = 0; index < pending.length; index += 1) {
  const state = pending[index];
  assertState(state);
  for (const command of alphabet) {
    const before = JSON.stringify(state);
    const result = transition(state, command);
    checked += 1;
    assert.equal(JSON.stringify(state), before);
    assertState(result.state);
    assert.deepEqual(result, transition(state, command));
    if (!result.accepted) {
      assert.strictEqual(result.state, state);
      assert.deepEqual(result.events, []);
    } else {
      assert.equal(state.phase, 'playing');
      assert.equal(result.state.turns, state.turns - 1);
      assert.equal(result.state.energy,
        state.energy - (command.type === 'MOVE' ? 1 : 0));
      const terminalEvents = result.events.filter(e =>
        e.type === 'GameWon' || e.type === 'GameLost');
      assert.ok(terminalEvents.length <= 1);
      assert.equal(terminalEvents.length,
        result.state.phase === 'playing' ? 0 : 1);
      const key = keyOf(result.state);
      if (!seen.has(key)) {
        seen.add(key);
        pending.push(result.state);
      }
    }
  }
}
console.log('PASS', { reachableStates: seen.size, checkedTransitions: checked });
```

### 5.3. Đọc dấu vết thay vì chỉ nhìn chữ PASS

| Sau lệnh | Vị trí | Năng lượng | Lượt còn | Kiện | Pha |
| --- | ---: | ---: | ---: | --- | --- |
| Khởi tạo | 0 | 3 | 5 | Ở nguồn | Đang chơi |
| `MOVE(1)` | 1 | 2 | 4 | Ở nguồn | Đang chơi |
| `TAKE` | 1 | 2 | 3 | Đang mang | Đang chơi |
| `MOVE(1)` | 2 | 1 | 2 | Đang mang | Đang chơi |
| `MOVE(1)` | 3 | 0 | 1 | Đang mang | Đang chơi |
| `DELIVER` | 3 | 0 | 0 | Đã giao | Thắng |

Tại hàng áp chót, hết năng lượng không làm kết thúc màn: lệnh giao không cần năng lượng. Tại hàng cuối, không phát đồng thời `GameWon` và `GameLost`. Người kiểm thử có thể dùng bảng này làm dữ kiện mong đợi, thay vì sao chép kết quả chương trình để tự xác nhận chính nó.

### 5.4. Vì sao chọn cấu trúc này?

1. **Một trường sở hữu kiện:** mô hình không thể biểu diễn hai bản kiện chỉ bằng tổ hợp cờ. Nếu thêm nhiều kiện, mỗi kiện cần định danh và quan hệ sở hữu tương ứng, không đổi mọi kiện thành một cờ chung.
2. **Tạo bản sao trước cập nhật:** ca từ chối trả lại trạng thái cũ, nhánh chấp nhận tạo trạng thái mới. Vì dữ liệu ví dụ đều là giá trị nguyên thủy, bản sao nông đủ dùng; nếu thêm mảng, bản đồ hoặc đối tượng lồng nhau phải xử lý cả các phần có thể bị sửa.
3. **Một cổng kết thúc chung:** mọi lệnh hợp lệ trừ lượt và xét ưu tiên ở cùng vị trí, tránh chuyện `WAIT` quên kết thúc màn còn `MOVE` lại có luật riêng không được công bố.
4. **Kết quả khác tác dụng phụ:** `events` phục vụ phản hồi và kiểm tra dấu vết; nó không phát âm thanh, ghi điểm lên dịch vụ hoặc đổi cảnh trực tiếp. Lớp tích hợp chịu trách nhiệm các công việc ấy.
5. **Mã lý do ổn định:** giao diện dịch `NO_ENERGY` thành thông báo thích hợp. Không so sánh câu tiếng Việt trên màn hình để quyết định lệnh có thành công hay không.

### 5.5. Các biên đã được quyết định, không để “tùy lúc chạy”

- **Đứng tại 0 và đi trái:** từ chối trước khi trừ năng lượng hay lượt.
- **Năng lượng bằng 0 nhưng còn một lượt ở trạm:** lệnh giao vẫn hợp lệ nếu đang mang.
- **Lấy lại khi đã mang:** từ chối, không phát `ParcelTaken` lần nữa.
- **Lệnh lạ hoặc sai trường:** `BAD_COMMAND`, không cố đoán ý người chơi.
- **Vừa giao vừa hết lượt:** thắng được ưu tiên theo luật đã viết.
- **Lệnh hợp lệ tới sau kết thúc:** `GAME_OVER`; không cộng kết quả lần hai.
- **Snapshot sai miền:** báo lỗi trạng thái, không “chữa” ngầm bằng cách ép kiểu.

Kiểm tra cấu trúc lệnh trong ví dụ dành cho đối tượng dữ liệu JSON thông thường. Nó không phải bộ giải mã an toàn cho mọi đối tượng JavaScript có getter, prototype hoặc hành vi tùy biến. Lớp giao tiếp dữ liệu thực cần nhận dữ liệu thuần, giới hạn kích thước và kiểm tra schema ở ranh giới của mình.

## 6. Chuyển bảng luật thành chiến lược kiểm thử

### 6.1. Ba lớp bằng chứng bổ sung cho nhau

**Kiểm tra ví dụ** cho biết một trường hợp cụ thể có đúng không: đường đi thắng, hết lượt, đi ra biên. Ví dụ cần đầu vào và đầu ra biết trước, được suy từ luật bằng cách độc lập với code.

**Kiểm tra tính chất** đặt câu hỏi rộng hơn: lệnh bị từ chối có bao giờ làm mất lượt không; có bao giờ kiện vừa ở nguồn vừa đã giao không; một chuyển có phát hai kết quả kết thúc không? Trong mã, những kiểm tra này được áp dụng cho từng trạng thái và lệnh được duyệt.

**Kiểm tra tích hợp** xác nhận lớp bên ngoài gọi và trình bày đúng: nhấn một lần có gửi đúng một lệnh; hoạt ảnh bị hủy có làm mất kiện không; màn hình thua có hiện sau sự kiện thua không. Lõi luật PASS không thay thế những kiểm tra đó.

### 6.2. Phép duyệt trong ví dụ làm gì và không làm gì?

Phép duyệt bắt đầu từ `initialState()`, áp dụng từng lệnh trong tập `alphabet`, thêm trạng thái mới vào hàng đợi và không duyệt lại cấu hình đã gặp. Các lượt giảm trên mỗi chuyển được chấp nhận nên không gian trạng thái của ví dụ là hữu hạn. Lệnh bị từ chối không tạo trạng thái mới.

Kết quả kiểm chứng **các tính chất được viết thành assertion**, trên các trạng thái đạt tới và tập lệnh đã nêu, của chính hiện thực đang chạy. Nó chưa phải chứng minh toàn bộ game đúng, cũng không phải so sánh với một mô hình tham chiếu độc lập. Nếu code và đặc tả cùng quên một luật, phép duyệt có thể vẫn PASS.

`alphabet` chứa hai hướng di chuyển và đủ ba lệnh không tham số hợp lệ. Nó chỉ chứa một đại diện sai là `MOVE(0)`; những dạng sai khác được bổ sung ở kiểm tra ví dụ. Không được nói đã thử mọi JSON đầu vào. Không gian đầu vào tùy ý là một phạm vi khác.

Khi game có hàng triệu vị trí liên tục, không duyệt mọi số thực theo cách này. Có thể tách một mô hình rời rạc nhỏ để kiểm tra giao thức trạng thái, chọn các lớp biên, hoặc sinh chuỗi có seed để tái hiện. Phải nêu rõ giới hạn trừu tượng và quan hệ với hệ thống thật.

### 6.3. Kiểm tra có thể thất bại vì đúng lý do

Nếu sửa thứ tự thành “hết lượt trước rồi mới giao”, R1 phải thất bại. Nếu bỏ điều kiện kiện ở nguồn trong `TAKE`, R4 cần bắt được việc nhận lại. Nếu một sửa đổi không bị ca kiểm tra nào nhận ra, hãy xem thay đổi đó có thực sự đổi hợp đồng hay kiểm tra còn yếu.

Không nhất thiết giữ mọi assertion trong bản phát hành, nhưng bộ kiểm tra phát triển cần rõ tên luật và dữ kiện gây lỗi. Một báo cáo hữu ích là “R1: giao ở lượt cuối bị gán lost, đầu vào còn một lượt và đang mang tại trạm”, không chỉ “test fail”.

### 6.4. Ma trận truy vết nhỏ

| Mã luật | Quyết định | Bằng chứng chính |
| --- | --- | --- |
| L1 | Di chuyển trong 0–3, tốn một năng lượng | R2, R5, kiểm tra năng lượng khi duyệt |
| L2 | Lấy chỉ khi kiện ở nguồn tại ô 1 | R4 và trạng thái sở hữu trong phép duyệt |
| L3 | Giao tại trạm, một lần | R1, lệnh sau kết thúc và bất biến thắng |
| L4 | Lệnh chấp nhận mất một lượt; từ chối không mất | R2 và tính chất trên mọi chuyển được duyệt |
| L5 | Giao lượt cuối thắng | R1 và bảng dấu vết |
| L6 | Hết lượt chưa giao thì thua | R3 và bất biến pha thua |

Truy vết không có nghĩa mỗi luật chỉ cần một test. Nó giúp tìm khoảng trống: nếu đổi luật L4 để hành động hụt tốn lượt, cần sửa đặc tả, xử lý từ chối, tính chất và dữ kiện mong đợi, chứ không chỉ sửa một dòng trừ lượt.

## 7. Đưa mô hình vào nguyên mẫu có hình ảnh

Lớp tích hợp giữ trạng thái hiện hành. Mỗi hành động từ bộ điều khiển được chuyển thành lệnh thuần, gọi `transition`, sau đó công bố trạng thái và phản hồi:

```text
nhận một ý định
→ gọi transition bằng trạng thái hiện hành
→ nếu từ chối: hiển thị lý do, không áp dụng hiệu ứng thành công
→ nếu chấp nhận: thay trạng thái hiện hành bằng kết quả
→ dựng giao diện từ trạng thái mới
→ phát phản hồi cho các sự kiện vừa nhận
```

Đừng vừa di chuyển sprite trước để tạo cảm giác nhanh vừa coi vị trí sprite là dữ kiện luật mà không có cơ chế đối chiếu. Ở nguyên mẫu một máy, có thể xác nhận luật ngay rồi chạy hoạt ảnh tới vị trí đã chấp nhận. Nếu cần dự đoán hoặc hoạt ảnh giữa các ô, lưu riêng **vị trí trình bày** và **vị trí luật**, đồng thời định nghĩa khi nào nhận lệnh tiếp.

Chơi lại tạo `initialState()` và làm sạch trạng thái trình bày liên quan. Trong mô hình này, `RESTART` không phải lệnh của phiên cũ. Nếu thiết kế cần nút chơi lại giữa phiên, bổ sung một hợp đồng và kiểm thử riêng thay vì cho một callback lén sửa từng trường.

Với lưu game, đặt một phiên bản schema cạnh snapshot tại lớp lưu. Khi luật đổi, quyết định di trú, từ chối hay giữ phiên cũ bằng phiên bản luật. Một bản lưu tải được về mặt JSON chưa chứng minh chơi tiếp đúng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Dùng câu “nếu hợp lệ thì cập nhật” thay toàn bộ guard | Hai người triển khai hai định nghĩa hợp lệ | Viết miền dữ liệu, điều kiện riêng và thứ tự từ chối cụ thể |
| Trừ lượt trước rồi mới kiểm tra đi ra ngoài | Lệnh bị từ chối vẫn đổi tài nguyên | Kiểm tra hết điều kiện trước khi công bố chuyển; dùng ca biên đối chiếu |
| Lấy kết thúc animation làm lúc kiện đổi sở hữu | Tắt hoặc ngắt hoạt ảnh có thể đổi luật | Xác nhận sở hữu trong lõi; hoạt ảnh chỉ đọc kết quả |
| Test lấy đầu ra hiện tại của code làm đầu ra mong đợi | Lỗi hiện có được đóng dấu là đúng | Tính dữ kiện mong đợi từ bảng luật và các ví dụ đã chốt |
| Thêm cả `won`, `lost`, `gameOver` rồi cập nhật riêng | Các cờ có thể mâu thuẫn | Dùng một pha loại trừ nhau hoặc kiểm tra quan hệ giữa các trường |
| Gọi ngẫu nhiên/đồng hồ ở nhiều nhánh không lưu dấu | Không tái hiện được chuỗi gây lỗi | Chuẩn hóa nguồn thời gian/ngẫu nhiên và ghi đủ dữ kiện để phát lại |
| Có coverage cao nên bỏ kiểm tra luật cuối lượt | Nhánh được chạy nhưng ưu tiên vẫn sai | Giữ kiểm tra kết quả có ý nghĩa, nhất là trường hợp hai điều kiện cùng đúng |

## Bài thực hành

### Bài 1. Theo dấu lệnh bị từ chối

Từ trạng thái khởi tạo của “Chuyến thư ngắn”, xử lý lần lượt: `MOVE(-1)`, `MOVE(1)`, `TAKE`, `TAKE`, `WAIT`. Với mỗi lệnh, ghi chấp nhận hay từ chối, lý do nếu có, vị trí, năng lượng, lượt, kiện và pha sau xử lý. Chỉ những lệnh chấp nhận mới được trừ lượt theo luật hiện tại.

### Bài 2. Thiết kế ca bắt lỗi ưu tiên

Một người sửa mã để xét `turns === 0` trước `parcel === 'delivered'`. Hãy nêu một trạng thái trước lệnh, một lệnh và kết quả mong đợi theo đặc tả. Viết ít nhất ba assertion có thể bắt lỗi mà không phụ thuộc nội dung thông báo tiếng Việt. Cho biết trạng thái trước lệnh có thể đạt tới bằng chuỗi nào từ khởi tạo.

### Bài 3. Thay luật một cách có truy vết

Nhóm đổi màn thành **6 lượt**, các luật khác giữ nguyên. Từ trạng thái mới, chuỗi `MOVE(1), TAKE, WAIT, MOVE(1), MOVE(1), DELIVER` phải thắng. Hãy liệt kê ít nhất bốn nơi cần cập nhật trong tài liệu, bộ kiểm tra hoặc mã; lập bảng lượt sau mỗi lệnh và giải thích ca cũ vẫn phải thắng hay không. Không thêm hồi năng lượng hoặc thay chi phí để làm chuỗi chạy được.

### Bài 4. Thiết kế một lõi độc lập từ hợp đồng ngắn

Nguyên mẫu “Hai đèn” có hai đèn A và B. Khởi tạo `{a: false, b: false, turns: 2, phase: 'playing'}`. Hai lệnh chuỗi `TOGGLE_A` và `TOGGLE_B` đảo trạng thái đèn tương ứng; mỗi lệnh được chấp nhận tiêu tốn một lượt. Khi cả hai đèn cùng sáng, thắng ngay, kể cả vừa hết lượt. Nếu hết lượt mà chưa đủ hai đèn, thua. Lệnh khác hoặc lệnh tới sau kết thúc bị từ chối, không đổi trạng thái và không tiêu lượt. Không có đồng hồ, ngẫu nhiên hay lệnh khởi động lại trong phiên.

Viết một hàm chuyển thuần trả `{accepted, state}`. Chọn tối thiểu ba bất biến, viết bảng kết quả cho hai chuỗi `A, B` và `A, A` từ khởi tạo; A/B trong bảng là tên viết tắt của hai lệnh trên. Viết kiểm tra tự động cho hai chuỗi, lệnh sai, lệnh sau kết thúc và việc không sửa đầu vào. Đầu ra gồm hợp đồng dữ liệu, mã đầy đủ có thể chạy bằng Node.js và lời giải thích về thứ tự xét thắng/thua. Không dùng kết quả của chính hàm làm dữ kiện mong đợi.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Dấu vết:

| Lệnh | Kết quả | Vị trí | Năng lượng | Lượt | Kiện | Pha |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Đi trái từ 0 | Từ chối `OUT_OF_BOUNDS` | 0 | 3 | 5 | Ở nguồn | Đang chơi |
| Đi phải | Chấp nhận | 1 | 2 | 4 | Ở nguồn | Đang chơi |
| Lấy lần đầu | Chấp nhận | 1 | 2 | 3 | Đang mang | Đang chơi |
| Lấy lần hai | Từ chối `CANNOT_TAKE` | 1 | 2 | 3 | Đang mang | Đang chơi |
| Chờ | Chấp nhận | 1 | 2 | 2 | Đang mang | Đang chơi |

Hai lần từ chối không phát sự kiện thành công và không tạo ra một kiện mới. Chờ không hồi năng lượng.

**Bài 2.** Trạng thái trước lệnh là `{pos: 3, energy: 0, turns: 1, parcel: 'carried', phase: 'playing'}`, đạt tới bằng `MOVE(1), TAKE, MOVE(1), MOVE(1)`. Gửi `DELIVER`. Cần kiểm tra `accepted === true`, `state.phase === 'won'`, `state.parcel === 'delivered'`, `state.turns === 0`; đồng thời có `GameWon` và không có `GameLost`. Cách kiểm tra này đối chiếu ý nghĩa của luật, không gắn vào câu thông báo hoặc hình ảnh thắng.

Đặt đoạn kiểm tra dưới đây vào cuối khối mã “Chuyến thư ngắn” để dùng cùng hàm chuyển và thư viện `assert`:

```javascript
const beforeLast = applyAccepted(initialState(), [right, take, right, right]).state;
const lastDelivery = transition(beforeLast, deliver);
assert.equal(lastDelivery.accepted, true);
assert.equal(lastDelivery.state.phase, 'won');
assert.equal(lastDelivery.state.turns, 0);
assert.equal(lastDelivery.state.parcel, 'delivered');
assert.deepEqual(lastDelivery.events.map(e => e.type), ['ParcelDelivered', 'GameWon']);
```

**Bài 3.** Cần cập nhật khởi tạo từ 5 sang 6; miền lượt trong `assertState`; đặc tả và bảng ngân sách; ca chờ thua thành sáu lượt; dữ kiện cuối của đường đi cũ và bảng dấu vết; thêm ca mới có `WAIT`. Với chuỗi mới, lượt sau mỗi lệnh là 5, 4, 3, 2, 1, 0 và năng lượng cuối vẫn là 0. Chuỗi cũ không chờ vẫn thắng nhưng còn 1 lượt, vì giao không đòi phải dùng hết lượt. Chỉ đổi đầu vào của một ca kiểm tra mà quên luật khởi tạo và miền số sẽ tạo ra các hợp đồng không nhất quán.

| Sau lệnh của bản 6 lượt | Vị trí | Năng lượng | Lượt | Pha |
| --- | ---: | ---: | ---: | --- |
| Khởi tạo | 0 | 3 | 6 | Đang chơi |
| `MOVE(1)` | 1 | 2 | 5 | Đang chơi |
| `TAKE` | 1 | 2 | 4 | Đang chơi |
| `WAIT` | 1 | 2 | 3 | Đang chơi |
| `MOVE(1)` | 2 | 1 | 2 | Đang chơi |
| `MOVE(1)` | 3 | 0 | 1 | Đang chơi |
| `DELIVER` | 3 | 0 | 0 | Thắng |

**Bài 4.** Một hợp đồng dữ liệu đủ cho mô hình này: `a` và `b` là boolean; `turns` là số nguyên 0–2; `phase` thuộc `playing/won/lost`. Các bất biến liên trường là: đang chơi thì còn lượt và chưa có cả hai đèn sáng; thắng khi và chỉ khi cả hai đèn sáng; thua thì hết lượt mà chưa có cả hai đèn sáng. Mỗi chuyển được chấp nhận giảm đúng một lượt. Không cần lưu thêm `bothOn` vì nó suy ra từ `a && b`.

| Chuỗi | Sau lệnh | A | B | Lượt | Pha |
| --- | --- | --- | --- | ---: | --- |
| A, B | A | Sáng | Tắt | 1 | Đang chơi |
| A, B | B | Sáng | Sáng | 0 | Thắng |
| A, A | A | Sáng | Tắt | 1 | Đang chơi |
| A, A | A | Tắt | Tắt | 0 | Thua |

Khối sau tự chứa; lưu thành `hai-den.cjs` và chạy `node hai-den.cjs`. Nó nhận các trạng thái hợp lệ của mô hình, kiểm tra bất biến ở đầu và cuối hàm; lệnh không được nhận thì trả cùng trạng thái cũ. Các dữ kiện mong đợi trong assertion được tính từ bảng trên, không được sinh lại bằng một lời gọi khác tới hàm cần thử.

```javascript
'use strict';
const assert = require('node:assert/strict');
const begin = () => ({ a: false, b: false, turns: 2, phase: 'playing' });

function checkLampState(s) {
  assert.ok(s && typeof s === 'object' && !Array.isArray(s));
  assert.equal(typeof s.a, 'boolean');
  assert.equal(typeof s.b, 'boolean');
  assert.ok(Number.isInteger(s.turns) && s.turns >= 0 && s.turns <= 2);
  assert.ok(['playing', 'won', 'lost'].includes(s.phase));
  assert.equal(s.phase === 'won', s.a && s.b);
  if (s.phase === 'playing') assert.ok(s.turns > 0);
  if (s.phase === 'lost') assert.equal(s.turns, 0);
}

function switchLamp(state, command) {
  checkLampState(state);
  if (!['TOGGLE_A', 'TOGGLE_B'].includes(command) ||
      state.phase !== 'playing') {
    return { accepted: false, state };
  }
  const next = { ...state, turns: state.turns - 1 };
  if (command === 'TOGGLE_A') next.a = !state.a;
  else next.b = !state.b;
  next.phase = next.a && next.b ? 'won' : next.turns === 0 ? 'lost' : 'playing';
  checkLampState(next);
  return { accepted: true, state: next };
}

const input = Object.freeze(begin());
const first = switchLamp(input, 'TOGGLE_A');
assert.equal(first.accepted, true);
assert.deepEqual(input, begin());
assert.deepEqual(first.state, { a: true, b: false, turns: 1, phase: 'playing' });
const lampWin = switchLamp(first.state, 'TOGGLE_B');
assert.equal(lampWin.accepted, true);
assert.deepEqual(lampWin.state, { a: true, b: true, turns: 0, phase: 'won' });
const lampLoss = switchLamp(first.state, 'TOGGLE_A');
assert.equal(lampLoss.accepted, true);
assert.deepEqual(lampLoss.state, { a: false, b: false, turns: 0, phase: 'lost' });
for (const wrong of ['TOGGLE_C', null, { type: 'TOGGLE_A' }]) {
  const rejected = switchLamp(input, wrong);
  assert.equal(rejected.accepted, false);
  assert.strictEqual(rejected.state, input);
}
for (const terminal of [lampWin.state, lampLoss.state]) {
  const rejected = switchLamp(terminal, 'TOGGLE_A');
  assert.equal(rejected.accepted, false);
  assert.strictEqual(rejected.state, terminal);
}
assert.deepEqual(switchLamp(input, 'TOGGLE_A'), first);
console.log('Hai den: PASS');
```

Xét cả hai đèn sáng trước hết lượt giữ đúng chiến thắng `A, B` ở lượt cuối. Bảng còn chứng minh đảo cùng một đèn hai lần không đủ điều kiện thắng. Những kiểm tra này chưa xác nhận nút giao diện có gửi một hay nhiều lệnh khi giữ phím; đó vẫn là kiểm tra tích hợp riêng.

</details>

## Câu hỏi tự kiểm tra

1. Một snapshot thỏa mọi bất biến có chắc đã đạt tới được từ khởi tạo không? Vì sao cần tách hai nhận định?
2. Tại sao một lệnh `MOVE(2)` và một snapshot có năng lượng `NaN` không nên được xử lý như cùng một loại lỗi?
3. Vì sao điều kiện thắng và hết lượt cần có thứ tự công bố, thay vì chỉ đặt hai câu `if` độc lập?
4. Nếu lõi tự gọi đồng hồ và ngẫu nhiên mà không giữ dữ kiện, điều gì thiếu để phát lại chính xác một lỗi?
5. Phép duyệt trạng thái trong mã minh họa PASS có đủ kết luận mọi JSON đầu vào và toàn bộ game đều đúng không?
6. Lõi luật đã được kiểm tra bằng assertion. Vì sao vẫn phải thử trường hợp người chơi giữ phím hoặc tắt hoạt ảnh?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** Bất biến kiểm tra điều kiện trên cấu hình hiện tại; khả năng đạt tới còn phụ thuộc khởi tạo và lịch sử chuyển. Chấp nhận snapshot về miền dữ liệu không tự chứng minh snapshot có lịch sử hợp lệ.
2. **Lệnh sai là yêu cầu bị từ chối trên một trạng thái đáng tin, còn snapshot hỏng làm mất cơ sở để tiếp tục tính luật.** Ví dụ trả `BAD_COMMAND` cho `MOVE(2)` nhưng báo lỗi kiểm tra trạng thái với `NaN`; lớp nạp dữ liệu phải có chính sách phục hồi thay vì lặng lẽ tiếp tục phiên hỏng.
3. **Hai điều kiện có thể cùng đúng sau một hành động.** Nếu giao ở lượt cuối vừa phát thắng vừa phát thua, lớp trình bày có thể nhận hai kết quả mâu thuẫn. Đặc tả chốt thắng trước, rồi dùng nhánh loại trừ để chỉ công bố một kết thúc.
4. **Thiếu giá trị và thứ tự những đầu vào ngoài trạng thái mà kết quả đã phụ thuộc.** Phải truyền hoặc ghi đủ dữ kiện thời gian/ngẫu nhiên có liên quan; seed chỉ hữu ích khi thuật toán và thứ tự gọi tương ứng cũng được giữ ổn định. Sau đó mới có cơ sở tái hiện cùng lịch sử.
5. **Không.** Phép duyệt chỉ kiểm tra các assertion đã viết trên trạng thái đạt tới của mô hình nhỏ và tập lệnh được chọn; nó không liệt kê mọi JSON, không có mô hình tham chiếu độc lập và không kiểm tra giao diện. Phạm vi bằng chứng phải được nói rõ cùng kết quả PASS.
6. **Bộ điều khiển và phản hồi có thể phá hợp đồng tích hợp dù hàm chuyển đúng.** Giữ phím có thể phát nhiều lệnh ngoài ý định; tắt hoạt ảnh không được làm mất giao kiện. Cần kiểm tra số lệnh phát, trạng thái công bố và phản hồi trên đúng bản dựng có giao diện.

</details>

## Checklist nghiệm thu mô hình luật

- [ ] Mỗi trường trạng thái có miền dữ liệu và người chịu trách nhiệm cập nhật rõ ràng.
- [ ] Các dữ kiện suy ra không được lưu trùng khi chưa có cơ chế giữ nhất quán.
- [ ] Mỗi lệnh có cấu trúc, điều kiện chấp nhận, chi phí và sự kiện kết quả được công bố.
- [ ] Lệnh bị từ chối không thay đổi trạng thái, lượt hoặc năng lượng theo hợp đồng của màn.
- [ ] Trường hợp vừa đạt mục tiêu vừa hết lượt chỉ tạo đúng một kết quả theo ưu tiên đã chốt.
- [ ] Bất biến được kiểm tra sau khởi tạo và mọi chuyển được chấp nhận, kể cả các ca biên.
- [ ] Ít nhất một đường đi thắng và một đường đi thua có dữ kiện mong đợi suy độc lập từ luật.
- [ ] Kiểm tra có thể bắt một sửa đổi sai có chủ đích, chẳng hạn đảo ưu tiên thắng/thua.
- [ ] Báo cáo phép duyệt ghi rõ tập lệnh, phạm vi trạng thái và tính chất đã thực sự kiểm tra.
- [ ] Lõi không phụ thuộc sprite, âm thanh hoặc callback hoạt ảnh để quyết định kết quả.
- [ ] Chơi lại và tích hợp đầu vào có kiểm tra riêng; không dùng PASS của lõi để thay kết luận chơi thử.

## Ghi nhớ

Mô hình có giá trị khi làm lộ những quyết định còn mơ hồ, cho phép tái hiện một chuỗi và tạo ra bằng chứng kiểm tra có giới hạn rõ ràng. Bảng chuyển, mã và bộ kiểm tra phải nói cùng một luật. Một lõi luật chạy đúng vẫn cần kiểm tra tích hợp và chơi thử để biết người chơi có hiểu, thao tác được và cảm nhận đúng trải nghiệm mong muốn hay không.

## Tài liệu tham khảo

- [W3C — State Chart XML: State Machine Notation for Control Abstraction](https://www.w3.org/TR/scxml/): tra các khái niệm trạng thái, sự kiện, điều kiện chuyển và cấu hình hợp lệ khi cần mô hình hình thức hơn. Ví dụ trong bài không phải một bộ thực thi SCXML và không yêu cầu chuyển game sang XML.
- [Robert Nystrom — State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): nguồn của tác giả về máy trạng thái và biểu diễn hành vi; dùng để đối chiếu khi các cờ và nhánh điều kiện trở nên khó quản lý.
- [Node.js — Assertion testing](https://nodejs.org/api/assert.html): tài liệu chính thức cho các assertion so sánh dữ liệu, điều kiện và ngoại lệ dùng trong mã minh họa.
- [Node.js — Test runner](https://nodejs.org/api/test.html): bước học tiếp để tổ chức những kiểm tra riêng lẻ thành bộ test có báo cáo. Ví dụ tự chứa hiện tại chỉ dùng assertion trực tiếp, không tuyên bố đã thiết lập một pipeline kiểm thử.
