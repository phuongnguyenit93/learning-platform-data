# Phân tách luật chơi khỏi giao diện và hiệu ứng trình bày

> Luật chơi quyết định điều gì thực sự xảy ra; giao diện giúp người chơi nhận biết và tác động vào hệ thống ấy. Nguyên tắc cốt lõi là xác nhận thay đổi trạng thái ở một nơi có thẩm quyền, rồi mới dùng hình ảnh, âm thanh và hoạt ảnh để diễn đạt kết quả, không để kết quả phụ thuộc vào việc hiệu ứng có chạy xong hay không.

## Mục tiêu học tập

- Phân biệt dữ liệu luật chơi, trạng thái trình bày và trạng thái điều phối ứng dụng trong cùng một tương tác.
- Thiết kế đường đi từ ý định đầu vào tới kết quả đã xác nhận mà không để UI tự cộng điểm, trừ tài nguyên hoặc quyết định thắng thua.
- Chọn dữ liệu trạng thái và sự kiện phù hợp cho việc dựng lại giao diện, phát hiệu ứng và xử lý kết quả đến muộn.
- Tạo một nguyên mẫu có thể thay giao diện hoặc tắt hiệu ứng mà vẫn cho cùng kết quả luật với cùng chuỗi lệnh.
- Kiểm tra các ranh giới bằng tình huống lỗi trình bày, phát lại sự kiện và đổi phiên chơi.

## 1. Tách theo quyền quyết định, không chỉ theo tên tệp

Một nút “Nhặt” có thể đang làm quá nhiều việc: kiểm tra nhân vật đứng gần vật phẩm, thêm vật phẩm vào túi, tăng điểm, ẩn sprite, phát âm thanh, chờ hoạt ảnh rồi mở cổng. Đổi hình ảnh hoặc tắt âm thanh lúc đó có nguy cơ đổi cả luật. Chia đoạn mã thành ba tệp `UI`, `Game` và `Effects` chưa giải quyết được vấn đề nếu cả ba vẫn sửa chung một biến điểm.

Điều cần tách là **thẩm quyền**: nơi nào được chấp nhận một hành động và tạo ra sự thật mới của phiên chơi? Trong một game cục bộ nhỏ, đó có thể là một hàm chuyển trạng thái hoặc đối tượng mô phỏng. Trong game nhiều người, một phần thẩm quyền có thể ở máy chủ. Dù chọn mô hình nào, một con số đang hiển thị trên HUD không nên trở thành cơ sở độc lập để phát thưởng.

### 1.1. Ba nhóm trạng thái thường bị trộn lẫn

| Nhóm | Ví dụ | Ai nên sở hữu? | Có phải dữ liệu để tiếp tục luật chơi? |
| --- | --- | --- | --- |
| Trạng thái luật | Năng lượng còn lại, vị trí hợp lệ, vật phẩm đã nhận, pha thắng/thua | Lõi luật hoặc hệ thống mô phỏng có thẩm quyền | Có |
| Trạng thái trình bày | Thanh năng lượng đang chạy tới giá trị nào, khung hoạt ảnh, độ mờ bảng thông báo | View hoặc bộ trình bày | Thường không |
| Trạng thái điều phối | Màn nào đang được gắn, phiên nào còn hiệu lực, có đang đóng ứng dụng không | Controller hoặc lớp ứng dụng | Cần cho vòng đời ứng dụng, không tự thay luật thắng/thua |

Ví dụ, năng lượng thật đổi từ 4 xuống 3 ngay khi một bước đi hợp lệ được chấp nhận. HUD có thể mất 150 ms để làm thanh năng lượng chạy xuống. Trong 150 ms ấy, luật phải đọc 3, không đọc độ dài đang vẽ của thanh. Ngược lại, nếu chính thiết kế yêu cầu một hành động tiêu tốn 150 ms trước khi hoàn tất, thời điểm hoàn tất ấy phải được biểu diễn trong mô phỏng, không được suy ra từ thời lượng tùy chỉnh của thanh HUD.

Một dữ kiện có thể thay vai trò khi thiết kế thay đổi. Nếu “đang chọn một ô” chỉ là con trỏ hover, nó thuộc UI. Nếu chế độ chơi cho phép người chơi khóa ô để đối thủ không chọn được nữa, lựa chọn đã khóa là luật chơi. Không có danh sách tên biến nào thay thế được việc hỏi: **đổi dữ kiện này có làm thay đổi hành động hợp lệ hoặc kết quả của phiên không?**

### 1.2. Bốn câu hỏi để kiểm tra một ranh giới

1. Có thể tính kết quả của hành động mà không cần nút, sprite, loa hoặc camera không?
2. Tắt hiệu ứng hoặc đổi thời lượng hoạt ảnh có làm thay đổi phần thưởng không?
3. Giao diện mới có dựng lại được tình trạng hiện tại chỉ từ dữ liệu được công bố không?
4. Khi callback cũ chạy sau lúc chơi lại, nó có còn quyền sửa phiên mới không?

Nếu câu trả lời lần lượt là “không, có, không, có”, vấn đề không chỉ nằm ở việc tổ chức thư mục. Nhóm đang để nhiều nơi cùng quyết định trạng thái.

## 2. Hợp đồng giữa ý định, luật và kết quả

Một kiến trúc nhỏ có thể dùng ba loại dữ liệu, mỗi loại trả lời một câu hỏi khác nhau.

| Loại | Câu hỏi | Ví dụ | Điều chưa được khẳng định |
| --- | --- | --- | --- |
| Lệnh hoặc ý định | Người chơi muốn làm gì? | `MOVE` sang phải trong phiên `run-1` | Chưa chắc được phép di chuyển |
| Trạng thái công bố | Sau khi xử lý, hệ thống hiện đang thế nào? | Vị trí 1, năng lượng 3, đã có một tem | Không nói mọi hiệu ứng nào đã phát |
| Sự kiện kết quả | Điều gì đã được xác nhận trong lần chuyển này? | `StampCollected`, `RunEnded` | Không phải lời yêu cầu view cấp thưởng |

Đặt tên `AddScore` rồi phát từ nút UI vẫn là để UI yêu cầu trực tiếp một thay đổi nhạy cảm. Tốt hơn là dùng hành động trong ngôn ngữ trò chơi, chẳng hạn `INTERACT_WITH_POSTBOX`. Lõi kiểm tra vị trí, điều kiện và quyền nhận; sau đó tự tính điểm, cập nhật túi và phát thông tin kết quả nếu cần.

### 2.1. Đường xử lý tối thiểu

```mermaid
flowchart LR
    A["Phím hoặc nút UI"] --> B["Adapter tạo ý định"]
    B --> C["Controller kiểm tra phiên và vòng đời"]
    C --> D["Lõi kiểm tra và chuyển trạng thái"]
    D --> E["Chốt trạng thái có thẩm quyền"]
    E --> F["Snapshot hoặc mô hình đọc"]
    F --> G["HUD và đối tượng hiển thị"]
    E --> H["Sự kiện kết quả có định danh"]
    H --> I["Âm thanh và hoạt ảnh tùy chọn"]
    D --> J["Lý do từ chối hành động"]
    J --> G
```

Mũi tên quan trọng là **chốt trạng thái trước khi thông báo cho người quan sát**. Một view có thể lỗi, đã bị tháo hoặc không còn tồn tại. Không vì thế mà nửa lần nhặt được tính còn nửa kia không được tính. Các tác dụng phụ như âm thanh không được chen vào giữa việc trừ chi phí và ghi nhận vật phẩm.

Lệnh và sự kiện có thể là object nhỏ trong cùng tiến trình; không bắt buộc phải dùng message broker, hệ thống sự kiện toàn cục hoặc hàng chờ bất đồng bộ. Lời gọi hàm trực tiếp với tham số rõ ràng thường đủ cho một nguyên mẫu. Hàng chờ chỉ nên thêm khi có yêu cầu về thời điểm, gom nhóm, ưu tiên hoặc cách ly thời gian xử lý. Tài liệu [Event Queue của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown) thảo luận chính sự tách rời thời điểm gửi và thời điểm xử lý; không nên biến mọi giao tiếp nội bộ thành một bus chung chỉ để gọi là “tách lớp”.

### 2.2. Không biến việc từ chối thành một phiên bản luật thứ hai

UI có thể làm mờ nút không dùng được để giảm thao tác thừa. Tuy vậy, lời gọi tới lõi vẫn phải được kiểm tra. Cùng một hành động có thể tới từ bàn phím, gamepad, thử nghiệm tự động hoặc một callback còn sót; trạng thái có thể đổi giữa lúc UI vẽ nút và lúc lệnh được xử lý.

Để tránh hai bộ điều kiện lệch nhau, lõi có thể công bố một hàm hỏi quyền hoặc mô hình đọc chứa `canMoveLeft`, `canMoveRight`. View dùng kết quả ấy để hiển thị, còn hàm thực thi vẫn xác nhận lại. Không để UI tự viết một công thức năng lượng rồi coi đó là bằng chứng duy nhất.

Mã lý do nên ổn định, còn câu chữ thuộc trình bày. `OUTSIDE_BOARD` có thể được dịch thành “Không thể ra ngoài đường” trong HUD và một biểu tượng ở bản dùng gamepad. Việc đổi câu không đòi sửa quy tắc biên của bản đồ.

## 3. Dựng trạng thái bằng snapshot, diễn đạt thay đổi bằng sự kiện

Hai đầu ra này bổ sung cho nhau nhưng không thay thế nhau.

### 3.1. Vì sao HUD cần dữ liệu hiện tại?

Giả sử một HUD mới được mở khi người chơi đã nhặt hai vật phẩm. Nếu nó chỉ nghe sự kiện `ItemCollected` kể từ lúc mở, nó sẽ bắt đầu ở 0. Phát lại toàn bộ lịch sử để “sửa” HUD lại có nguy cơ phát lại tiếng nhặt và hoạt ảnh cũ.

Một view mới nên dựng giá trị bền vững từ snapshot hoặc mô hình đọc hiện tại: điểm, năng lượng, tiến độ, pha chơi. Cách vẽ có thể là chữ, thanh, biểu tượng hoặc thế giới 3D. Trình bày không cần biết toàn bộ lịch sử để biểu đạt trạng thái đang có.

Sự kiện lại có ích cho những việc ngắn hạn: làm lóe vị trí vừa nhặt, phát tiếng xác nhận, rung nhẹ hoặc mở bảng kết thúc lần đầu. Sự kiện chứa dữ kiện tại thời điểm kết quả xảy ra, ví dụ vị trí và tổng vật phẩm mới. Đọc lại vị trí “hiện tại” sau vài khung để phát hiệu ứng cho một sự kiện cũ có thể đặt hiệu ứng nhầm chỗ.

### 3.2. Ba điều kiện khi phát hiệu ứng trễ

- **Đúng phiên:** sự kiện thuộc phiên chơi hoặc cảnh còn hiệu lực. Khi chơi lại, hủy tác vụ cũ hoặc khiến nó tự bỏ qua.
- **Không lặp ngoài ý muốn:** có định danh để bộ phát biết sự kiện ấy đã được nhận trong phiên. Đây là chống lặp hiệu ứng, không tự tạo cơ chế chống lặp giao dịch gameplay.
- **Không giành thẩm quyền:** hoàn tất hoặc thất bại của hiệu ứng không tự sửa điểm, năng lượng hoặc điều kiện thắng.

Có thể bỏ qua âm thanh cũ khi tiếp tục sau một khoảng gián đoạn. Không thể vì bỏ âm thanh mà bỏ luôn vật phẩm đã được xác nhận. Nếu một thông báo rất quan trọng bị mất, view có thể dựng trạng thái cuối như “Đã hoàn tất” từ snapshot, còn tiếng chiến thắng chỉ là kênh bổ sung.

### 3.3. Chống lặp phải được đặt đúng tầng

Một sự kiện `run-1:4:1` được giao lại hai lần cho loa không nên phát thành hai tiếng chồng nhau nếu thiết kế chỉ muốn một. Nhưng gửi cùng lệnh “đi phải” hai lần có thể là hai lần bấm hợp lệ. Không được dùng ID sự kiện ở tầng trình bày để kết luận lõi đã chống lặp yêu cầu.

Với yêu cầu có thể được gửi lại qua mạng hoặc lưu bền, lớp có thẩm quyền cần một hợp đồng riêng cho mã yêu cầu, thứ tự, quyền nhận và phát lại kết quả. Ví dụ trong bài chỉ có lệnh cục bộ theo thứ tự; mỗi lần gọi hợp lệ là một hành động mới. Bộ `seen` của hiệu ứng chỉ tránh việc diễn lại cùng kết quả đã chốt.

## 4. Ví dụ hoàn chỉnh: “Tuyến tem bốn bước”

Đây là nguyên mẫu luật theo lượt và các adapter chữ, dùng để kiểm chứng ranh giới kiến trúc. Nó không mô phỏng vật lý, không có renderer hoặc phần cứng âm thanh. Các “hiệu ứng” là dòng ghi được trì hoãn trong bộ nhớ để ta chủ động thử phát muộn, tắt và đổi phiên.

### 4.1. Hợp đồng màn chơi

- Đường gồm năm ô `0, 1, 2, 3, 4`; người chơi bắt đầu tại ô 0.
- Hai tem nằm tại ô 1 và ô 3. Bước vào ô còn tem sẽ nhận tem ngay; mỗi tem chỉ nhận một lần.
- Mỗi bước trái hoặc phải hợp lệ đi một ô và tốn một năng lượng. Mặc định có 4 năng lượng.
- Ra khỏi đường, sai kiểu lệnh hoặc sai phiên: từ chối, không mất năng lượng, không đổi revision.
- Đến ô 4 với đủ hai tem thì thắng. Kiểm tra thắng trước kiểm tra hết năng lượng, nên đến đúng ở bước cuối vẫn thắng.
- Nếu một bước hợp lệ làm năng lượng về 0 mà chưa thắng, phiên kết thúc thua.
- Sau thắng hoặc thua, lệnh di chuyển bị từ chối. Chơi lại tạo mã phiên mới và trạng thái ban đầu mới.
- Đổi cách viết HUD, tắt hiệu ứng, lỗi view và flush hiệu ứng muộn không thay đổi luật trên.

Chuỗi `phải, phải, phải, phải` thắng với năng lượng 0. Chuỗi `phải, trái, phải, trái` thua tại ô 0. Khi đi lại qua ô 1, số tem vẫn chỉ là 1 nếu chưa tới ô 3.

### 4.2. Mã tự chứa

Lưu toàn bộ khối sau thành `tuyen-tem.mjs` và chạy `node tuyen-tem.mjs`. Chương trình kiểm tra các đường cơ bản rồi in dấu vết. Muốn tự chơi bằng dòng lệnh, dùng `node tuyen-tem.mjs --play`; nhập `l`, `r`, `n` hoặc `q`. Đây là hướng dẫn cho người học tạo nguyên mẫu riêng, không yêu cầu tạo thêm tệp trong kho nội dung bài học.

```javascript
import assert from "node:assert/strict";

const END = 4;
const STAMPS = Object.freeze([1, 3]);

function freezeState(s) {
  return Object.freeze({ ...s, remaining: Object.freeze([...s.remaining]) });
}

function begin(sessionId, energy = 4) {
  if (typeof sessionId !== "string" || sessionId.length === 0) {
    throw new TypeError("sessionId must be a nonempty string");
  }
  if (!Number.isSafeInteger(energy) || energy < 1 || energy > 20) {
    throw new RangeError("energy must be an integer from 1 to 20");
  }
  return freezeState({ sessionId, revision: 0, x: 0, energy,
    remaining: STAMPS, phase: "playing" });
}

function moveReason(s, command) {
  if (!command || typeof command !== "object" || Array.isArray(command)
      || command.type !== "MOVE" || ![-1, 1].includes(command.dir)) {
    return "BAD_COMMAND";
  }
  if (command.sessionId !== s.sessionId) return "OLD_SESSION";
  if (s.phase !== "playing") return "RUN_FINISHED";
  const x = s.x + command.dir;
  if (x < 0 || x > END) return "OUTSIDE_BOARD";
  return null;
}

function transition(s, command) {
  const reason = moveReason(s, command);
  if (reason) {
    return Object.freeze({ accepted: false, reason, state: s,
      events: Object.freeze([]) });
  }
  const x = s.x + command.dir;
  const energy = s.energy - 1;
  const took = s.remaining.includes(x);
  const remaining = s.remaining.filter(cell => cell !== x);
  const phase = x === END && remaining.length === 0 ? "won"
    : energy === 0 ? "lost" : "playing";
  const next = freezeState({ ...s, revision: s.revision + 1,
    x, energy, remaining, phase });
  const payloads = [{ type: "PlayerMoved", from: s.x, to: x }];
  if (took) payloads.push({ type: "StampCollected", cell: x,
    total: STAMPS.length - remaining.length });
  if (phase !== "playing") payloads.push({ type: "RunEnded", phase,
    reason: phase === "won" ? "DELIVERED" : "ENERGY_EMPTY" });
  const events = payloads.map((data, index) => Object.freeze({ ...data,
    sessionId: next.sessionId, revision: next.revision,
    id: `${next.sessionId}:${next.revision}:${index}` }));
  return Object.freeze({ accepted: true, reason: null, state: next,
    events: Object.freeze(events) });
}

function viewModel(s) {
  return Object.freeze({ sessionId: s.sessionId, revision: s.revision,
    x: s.x, energy: s.energy, stamps: STAMPS.length - s.remaining.length,
    phase: s.phase,
    canLeft: moveReason(s, { type: "MOVE", dir: -1,
      sessionId: s.sessionId }) === null,
    canRight: moveReason(s, { type: "MOVE", dir: 1,
      sessionId: s.sessionId }) === null });
}

const reasonText = Object.freeze({ BAD_COMMAND: "Lệnh không hợp lệ",
  OLD_SESSION: "Lệnh thuộc phiên cũ", RUN_FINISHED: "Phiên đã kết thúc",
  OUTSIDE_BOARD: "Không thể ra ngoài đường", APP_CLOSED: "Ứng dụng đã đóng",
  BUSY: "Đang công bố kết quả" });

function textView(write, compact = false) {
  return { render(vm, reason = null) {
    const line = compact
      ? `${vm.sessionId}#${vm.revision}|${vm.x}|${vm.energy}|${vm.stamps}|${vm.phase}`
      : `Ô ${vm.x}/4 · Năng lượng ${vm.energy} · Tem ${vm.stamps}/2 · ${vm.phase}`;
    write(line + (reason ? ` · ${reasonText[reason] ?? reason}` : ""));
  } };
}

function createEffects(write) {
  let activeSession = null;
  let enabled = true;
  let pending = [];
  const seen = new Set();
  return {
    switchSession(sessionId) {
      activeSession = sessionId;
      pending = [];
      seen.clear();
    },
    setEnabled(value) {
      enabled = Boolean(value);
      if (!enabled) pending = [];
    },
    consume(events) {
      for (const event of events) {
        if (event.sessionId !== activeSession || seen.has(event.id)) continue;
        seen.add(event.id);
        if (!enabled) continue;
        if (event.type === "StampCollected") {
          pending.push({ sessionId: event.sessionId,
            text: `Hiệu ứng tem tại ô ${event.cell}` });
        } else if (event.type === "RunEnded") {
          pending.push({ sessionId: event.sessionId,
            text: `Hiệu ứng kết thúc: ${event.phase}` });
        }
      }
    },
    flush() {
      const jobs = pending;
      pending = [];
      let delivered = 0;
      let failed = 0;
      for (const job of jobs) {
        if (!enabled || job.sessionId !== activeSession) continue;
        try { write(job.text); delivered++; }
        catch { failed++; }
      }
      return { delivered, failed };
    }
  };
}

function createApp({ view = null, effects = createEffects(() => {}) } = {}) {
  let serial = 1;
  let state = begin(`run-${serial}`);
  let closed = false;
  let busy = false;
  const issues = [];
  effects.switchSession(state.sessionId);
  function render(reason = null) {
    try { view?.render(viewModel(state), reason); }
    catch (error) { issues.push(`view: ${String(error?.message ?? error)}`); }
  }
  function reject(reason) {
    return { accepted: false, reason, state, events: [] };
  }
  render();
  return {
    snapshot: () => state,
    issues: () => [...issues],
    send(command) {
      if (closed) return reject("APP_CLOSED");
      if (busy) return reject("BUSY");
      busy = true;
      try {
        const result = transition(state, command);
        state = result.state;
        render(result.reason);
        if (result.accepted) {
          try { effects.consume(result.events); }
          catch (error) { issues.push(`effects: ${String(error?.message ?? error)}`); }
        }
        return result;
      } finally { busy = false; }
    },
    restart() {
      if (closed || busy) return false;
      busy = true;
      try {
        state = begin(`run-${++serial}`);
        effects.switchSession(state.sessionId);
        render();
        return true;
      } finally { busy = false; }
    },
    setView(nextView) {
      if (closed || busy) return false;
      busy = true;
      try { view = nextView; render(); return true; }
      finally { busy = false; }
    },
    close() {
      if (closed || busy) return false;
      closed = true;
      effects.switchSession(null);
      view = null;
      return true;
    }
  };
}

function move(app, dir) {
  return app.send({ type: "MOVE", dir,
    sessionId: app.snapshot().sessionId });
}

function runChecks() {
  const s0 = begin("check");
  assert.equal(Object.isFrozen(s0), true);
  assert.equal(Object.isFrozen(s0.remaining), true);
  const rejected = transition(s0, { type: "MOVE", dir: -1, sessionId: "check" });
  assert.equal(rejected.reason, "OUTSIDE_BOARD");
  assert.equal(rejected.state, s0);
  assert.deepEqual(rejected.events, []);
  assert.equal(transition(s0, null).reason, "BAD_COMMAND");
  assert.equal(transition(s0, { type: "MOVE", dir: 1,
    sessionId: "old" }).reason, "OLD_SESSION");

  const app = createApp();
  for (let i = 0; i < 4; i++) assert.equal(move(app, 1).accepted, true);
  assert.equal(app.snapshot().phase, "won");
  assert.equal(app.snapshot().energy, 0);
  assert.equal(move(app, -1).reason, "RUN_FINISHED");
  assert.equal(s0.remaining.length, 2);
  app.restart();
  for (const dir of [1, -1, 1, -1]) move(app, dir);
  assert.equal(app.snapshot().phase, "lost");
  assert.equal(viewModel(app.snapshot()).stamps, 1);

  const writes = [];
  const fx = createEffects(text => writes.push(text));
  const layered = createApp({ effects: fx });
  const first = move(layered, 1);
  fx.consume(first.events);
  assert.equal(fx.flush().delivered, 1);
  assert.equal(writes.length, 1);
  const oldCommand = { type: "MOVE", dir: 1,
    sessionId: layered.snapshot().sessionId };
  move(layered, 1);
  move(layered, 1);
  const oldEvents = first.events;
  layered.restart();
  assert.equal(fx.flush().delivered, 0);
  fx.consume(oldEvents);
  assert.equal(fx.flush().delivered, 0);
  assert.equal(layered.send(oldCommand).reason, "OLD_SESSION");

  const quietFx = createEffects(() => { throw new Error("must not play"); });
  quietFx.setEnabled(false);
  const quiet = createApp({ effects: quietFx });
  const broken = createApp({ view: { render() { throw new Error("view offline"); } } });
  for (const dir of [1, 1, 1, 1]) { move(quiet, dir); move(broken, dir); }
  assert.deepEqual(quiet.snapshot(), broken.snapshot());
  assert.equal(quietFx.flush().failed, 0);
  assert.equal(broken.issues().length, 5);
  const changedView = [];
  const before = broken.snapshot();
  broken.setView(textView(text => changedView.push(text), true));
  assert.equal(broken.snapshot(), before);
  assert.equal(changedView.length, 1);
  assert.match(changedView[0], /\|won$/);
  broken.close();
  assert.equal(move(broken, -1).reason, "APP_CLOSED");
  console.log("CHECKS PASS");
}

runChecks();
const demoFx = createEffects(text => console.log(`FX: ${text}`));
const demo = createApp({ view: textView(console.log), effects: demoFx });
for (const dir of [1, 1, 1, 1]) move(demo, dir);
console.log("Luật đã kết thúc trước khi flush:", demo.snapshot().phase);
demoFx.flush();

if (process.argv.includes("--play")) {
  const { createInterface } = await import("node:readline");
  const fx = createEffects(text => console.log(`FX: ${text}`));
  const app = createApp({ view: textView(console.log), effects: fx });
  const input = createInterface({ input: process.stdin, output: process.stdout });
  console.log("l: trái, r: phải, n: chơi lại, q: thoát");
  for await (const line of input) {
    const action = line.trim().toLowerCase();
    if (action === "q") { app.close(); break; }
    if (action === "n") app.restart();
    else if (action === "l" || action === "r") move(app, action === "l" ? -1 : 1);
    else console.log("Nhập l, r, n hoặc q.");
    fx.flush();
  }
  input.close();
  app.close();
}
```

### 4.3. Đọc dấu vết trước khi nhìn hiệu ứng

Sau dòng `CHECKS PASS`, bốn bước phải đi qua các snapshot sau:

| Revision | Vị trí | Năng lượng | Số tem | Pha | Sự kiện đáng chú ý |
| --- | ---: | ---: | ---: | --- | --- |
| 0 | 0 | 4 | 0 | `playing` | Chưa có |
| 1 | 1 | 3 | 1 | `playing` | Nhận tem ở 1 |
| 2 | 2 | 2 | 1 | `playing` | Chỉ di chuyển |
| 3 | 3 | 1 | 2 | `playing` | Nhận tem ở 3 |
| 4 | 4 | 0 | 2 | `won` | Kết thúc thắng |

Dòng “Luật đã kết thúc trước khi flush: won” xuất hiện trước ba dòng `FX`. Đây không phải một lỗi đồng bộ trong mẫu. Nó là phép kiểm chứng rằng **đầu ra trình bày chưa được tiêu thụ không ngăn luật hoàn tất**. Khi dùng âm thanh thật, có thể phát gần như ngay sau commit, nhưng thẩm quyền vẫn không chuyển sang loa.

Các kiểm tra dùng cùng API điều phối với phần tự chơi. Chúng không chỉ gọi một hàm cộng điểm riêng mà bỏ qua đường từ chối. Tuy nhiên, đây vẫn là nguyên mẫu dòng lệnh; kết quả này không chứng minh việc gắn nút trong một engine hay khả năng tiếp cận của GUI thực đã đúng.

### 4.4. Vì sao chọn những ranh giới này?

1. **`transition` không nhận view hoặc bộ phát hiệu ứng.** Hàm chỉ phụ thuộc trạng thái và lệnh. Ta có thể kiểm tra bước cuối thắng trước hết năng lượng mà không tạo scene, tải ảnh hoặc chờ thiết bị âm thanh.
2. **Controller chốt `state` trước khi gọi view.** Nếu hàm `render` ném lỗi, trạng thái vẫn là kết quả nguyên vẹn. Mẫu ghi nhận lỗi để điều tra, không quay ngược một lượt chỉ vì HUD hỏng. Trong sản phẩm thật, vẫn cần khôi phục hoặc báo lỗi view thay vì im lặng bỏ qua mãi.
3. **View mới đọc snapshot.** `setView` vẽ trạng thái thắng hiện có mà không gửi lại bốn lệnh di chuyển. Nó không cần nghe lại tiếng nhặt từ đầu để tìm số tem đúng.
4. **Hiệu ứng nhận sự kiện có dữ kiện tại thời điểm phát sinh.** Vị trí lóe tem là `event.cell`, không phải vị trí người chơi khi bộ phát cuối cùng được chạy. Hàng chờ trình bày bị xóa khi đổi phiên.
5. **Dữ liệu trả ra không mở quyền sửa trực tiếp.** Trạng thái và mảng con được đóng băng rõ ràng. Đây là biện pháp phát hiện sửa nhầm trong ví dụ JavaScript, không phải cơ chế bảo mật chống mã thù địch. Không phải mọi object hoặc tài nguyên engine đều có thể đóng băng theo cách này.

[Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze) chỉ tác động trực tiếp lên object được đưa vào. Mẫu chủ động tạo và freeze mảng `remaining` để không để sót phần lồng cần bảo vệ; không dùng một hàm deep-freeze mù quáng lên toàn bộ scene hoặc API engine.

### 4.5. Những tình huống biên mà bản mẫu xử lý

| Tình huống | Quyết định luật hoặc điều phối | Kết quả trình bày |
| --- | --- | --- |
| Đi trái tại ô 0 | Từ chối, giữ nguyên trạng thái và revision | Có thể báo lý do, không phát nhận tem |
| Đi qua ô 1 lần hai | Di chuyển hợp lệ nhưng không nhận lại tem | Không có thêm sự kiện tem tại ô ấy |
| Đến ô 4 ở năng lượng 0 với đủ tem | Thắng theo ưu tiên đã viết | Snapshot thắng, hiệu ứng kết thúc tùy chọn |
| Tắt hiệu ứng | Không thay đổi `transition` hoặc số lượt | Bỏ đầu ra ngắn hạn, không tích âm thanh để phát bù |
| View lỗi | Ghi lỗi sau commit, không đổi kết quả | Có thể thay view và dựng lại từ snapshot |
| Sự kiện cũ được đưa lại | Không gọi lõi lần nữa | Bỏ theo ID hoặc phiên |
| Chơi lại khi còn hiệu ứng chờ | Tạo phiên mới, khởi tạo trạng thái mới | Xóa hàng chờ cũ; không lóe tem của lần chơi trước |
| Callback của view gọi lại lệnh ngay trong lúc công bố | Controller từ chối `BUSY` | Không tạo cập nhật lồng khó theo dõi |
| Đóng ứng dụng | Không cho nhận thêm lệnh; không tự tuyên bố thua | Hủy đầu ra đang chờ của controller đó |

Mẫu không có mạng, save/load, chống gian lận hoặc hoàn tác giao dịch bền vững. `sessionId` và bộ `seen` chỉ có hiệu lực trong vòng đời tiến trình của mẫu. Khi lưu rồi tải lại, cần chốt thêm ý nghĩa ID, lịch sử đã tiêu thụ và hành vi phát lại; không nên suy ra rằng ví dụ đã giải quyết các yêu cầu ấy.

## 5. Khi hoạt ảnh thật sự liên quan tới luật

“Tách khỏi trình bày” không có nghĩa mọi hành động đều phải có hiệu lực tức thì. Một trò chơi có thể quy định nhân vật phải đứng yên 0,4 giây để gieo hạt, hoặc nút bấm chỉ có tác dụng trong một cửa sổ thời gian. Khi đó, thời gian và các pha là một phần của luật.

Cách đặc tả nên là:

- Lệnh bắt đầu được chấp nhận khi đủ điều kiện.
- Mô phỏng ghi pha `planting`, mã hành động và thời điểm hoặc tick hoàn tất.
- Mỗi bước mô phỏng xác nhận hủy hoặc hoàn tất theo điều kiện đã chốt.
- View chọn hoạt ảnh tương ứng với pha; thay skin hoặc giảm chuyển động vẫn phải diễn đạt được pha ấy.
- Callback animation có thể là một dữ kiện đầu vào đã được ràng buộc, nhưng không tự được quyền cấp vật phẩm vô điều kiện.

Nếu dùng animation event để đánh dấu một mốc cần cho mô phỏng, phải xác định rõ chủ sở hữu thời gian, callback có thể thiếu/trùng không, phiên nào còn hiệu lực và điều gì xảy ra khi animation bị ngắt. Không có câu trả lời chung “cấm mọi animation event”. Vấn đề là biến một callback tùy điều kiện trình diễn thành nguồn quyết định duy nhất mà không có hợp đồng.

Ví dụ, một đoạn hội thoại điện ảnh có thể chủ động khóa điều khiển tới khi người chơi chọn bỏ qua hoặc tới mốc của chuỗi. Controller quản lý khóa đó. Nếu việc bỏ qua phải đưa nhân vật tới một vị trí và cấp một nhiệm vụ, kết quả hoàn tất chuỗi phải được xử lý một lần ở lớp có thẩm quyền, dù đường đi là xem hết hay bỏ qua. Không viết hai callback cùng cộng tài nguyên rồi hy vọng chỉ một cái chạy.

Tương tự, **pause** cần một quyết định ở lớp điều phối hoặc mô phỏng tùy game. Dừng animation không tự chứng minh timer luật đã dừng. Cho phép âm thanh menu tiếp tục trong khi mô phỏng dừng cũng không vi phạm tách lớp; chỉ cần các đồng hồ được phân biệt và lựa chọn ấy được viết rõ.

## 6. Đưa ranh giới vào engine mà không dựng thêm một engine riêng

Một hàm luật thuần là cách minh họa hữu ích, không phải yêu cầu mọi game đều sao chép toàn bộ vật lý, va chạm hoặc scene graph ra ngoài engine. Ta có thể giữ phần tích hợp với engine nhưng vẫn làm rõ trách nhiệm.

### 6.1. Ba điểm nối thực dụng

| Điểm nối | Cách thực hiện | Điều cần tránh |
| --- | --- | --- |
| Input vào luật | Callback nút hoặc input action tạo yêu cầu trong ngôn ngữ game | Nút vừa tăng điểm vừa gọi một hàm “cập nhật UI” |
| Luật ra view | Công bố snapshot/mô hình đọc; cập nhật các đối tượng quan sát | View đọc ngược chữ trên label để quyết định số vật phẩm |
| Luật ra hiệu ứng | Sau commit, chuyển dữ kiện đã xác nhận tới adapter trình bày | Chờ âm thanh hoặc tween hoàn tất mới ghi nhận thắng |

Trong Godot, một scene điều phối có thể nối signal input của UI với một đối tượng luật và nối kết quả tới HUD. Tài liệu [scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html) và [signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html) của Godot giúp đối chiếu cách quản lý quan hệ và giảm phụ thuộc trực tiếp giữa scene. Tuy nhiên, dùng signal không tự khiến mã đúng: một signal mang tên `reward_ready` mà mọi listener đều có quyền cộng thưởng vẫn có nhiều chủ sở hữu trạng thái.

Một `MonoBehaviour`, `Actor` hay `Node` có thể đóng vai adapter hoặc controller, nhưng tên kiểu không quyết định vai trò. Đừng kết luận “nằm ngoài script UI thì đã là domain” nếu nó vẫn phải tìm một label cụ thể để đọc số điểm. Cũng không nhất thiết phải tạo một class cho từng hàng trong bảng trách nhiệm; một nguyên mẫu nhỏ có thể dùng vài hàm trong một tệp với phụ thuộc được giữ một chiều.

### 6.2. Dữ liệu quan sát từ vật lý không tự là kết quả luật

Một callback va chạm cho biết một quan hệ hình học do engine quan sát, không tự chứng minh người chơi có quyền nhận vật phẩm. Adapter có thể chuyển nó thành yêu cầu tương tác hoặc dữ kiện tiếp xúc; hệ thống có thẩm quyền kiểm tra vật phẩm còn tồn tại, đúng loại đối tượng, đang trong pha cho phép và chưa nhận trước đó.

Nếu mỗi sprite tự biến mất rồi mới báo “đã nhặt”, việc thay sprite bằng hiệu ứng tan dần có thể cho phép hai đối tượng cùng nhận một vật phẩm. Ghi nhận quyền trước, xóa vật phẩm khỏi mô hình hợp lệ, rồi để sprite diễn đạt việc biến mất. Có thể giữ một “bóng trình bày” trong vài khung dù vật phẩm không còn tương tác được.

Không nên ép mọi cập nhật vật lý qua một hàm thuần nếu việc đó chỉ tạo hai bản sao tọa độ cạnh tranh. Hãy chọn nơi sở hữu trạng thái cụ thể, chỉ rõ lúc đọc và lúc ghi, rồi tạo một ranh giới có thể gọi riêng để kiểm thử phần quyết định gameplay liên quan.

### 6.3. Chi phí và giới hạn

Tách lớp có chi phí: cần định nghĩa dữ liệu, đồng bộ view, quản lý listener, nhận diện phiên và truy vết lỗi. Tạo một bus toàn cục, hàng chục interface hoặc bản sao mọi object chỉ cho một nguyên mẫu một màn có thể làm khó sửa hơn.

Dấu hiệu một ranh giới đang có ích là một thay đổi cụ thể trở nên rẻ và an toàn hơn: thay HUD không sửa tính điểm; chạy test luật không mở editor; thêm chế độ giảm hiệu ứng không thay điều kiện thắng; lỗi âm thanh không làm mất phần thưởng. Nếu một abstraction không phục vụ yêu cầu hoặc phép thử nào, giữ giải pháp trực tiếp hơn.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả thường thấy | Hướng sửa |
| --- | --- | --- |
| Lấy số trong label làm điểm thật | Đổi định dạng “1.000” hoặc dịch ngôn ngữ làm hỏng phép tính | Giữ số trong mô hình, định dạng chỉ khi render |
| Cộng tem khi hoạt ảnh nhặt kết thúc | Tắt hoạt ảnh làm mất tem; callback trùng cộng hai lần | Ghi nhận ở chuyển trạng thái; hoạt ảnh nhận sự kiện kết quả |
| Dùng trạng thái nút enabled làm điều kiện duy nhất | Lệnh từ đường input khác bỏ qua giới hạn | Hỏi quyền để vẽ và kiểm tra lại ở thực thi |
| HUD chỉ tăng theo event từ lúc mở | HUD mới mở mất tiến độ trước đó | Dựng trạng thái từ snapshot, dùng event cho thay đổi ngắn hạn |
| Chờ mọi hiệu ứng xong mới báo thắng | Audio lỗi hoặc view bị đóng làm phiên không kết thúc | Chốt pha kết thúc trước; view thể hiện pha ấy |
| Dùng mọi callback trễ mà không kiểm tra vòng đời | Hiệu ứng phiên cũ xuất hiện trong lần chơi mới | Gắn ID/phiên và hủy hoặc bỏ callback không còn hiệu lực |
| Đưa nội suy trình bày trở lại trạng thái luật | Đổi FPS hoặc cách làm mượt đổi vị trí hợp lệ | Giữ trạng thái mô phỏng riêng; nội suy chỉ để vẽ |

Bảng trên là các lỗi ranh giới của chủ đề này, không phải danh sách công việc phải đưa hết vào một framework mới. Khi sửa một nguyên mẫu có sẵn, nên chọn một đường tương tác nhỏ: ghi trạng thái trước/sau, xác định ai đang sửa nó, chuyển quyền về một nơi, rồi kiểm tra lại trước khi mở rộng.

## Bài thực hành

### Bài 1. Chứng minh việc thay view không thay luật

Dùng đúng luật “Tuyến tem bốn bước”. Tạo hai app mới có cùng phiên ban đầu `run-1`: app A dùng view chữ thường, app B dùng view gọn. Gửi lần lượt `trái, phải, phải, trái, phải, phải` cho cả hai; flush hiệu ứng chỉ ở app B sau lệnh cuối.

Nộp bảng vị trí, năng lượng, số tem và pha sau từng yêu cầu. Phân biệt yêu cầu bị từ chối với bước hợp lệ. Chỉ ra dữ liệu nào phải giống nhau và dữ liệu nào có thể khác nhau giữa hai cách trình bày.

### Bài 2. Callback nhặt cũ không được tạo thưởng mới

Một bản sửa sai đang có chuỗi sau:

1. Phiên `run-1` đi từ ô 0 tới ô 1; adapter lưu một callback hoạt ảnh `finishPickup`.
2. Người chơi nhấn chơi lại, bắt đầu `run-2` tại ô 0 với 4 năng lượng và chưa tem nào.
3. `finishPickup` của `run-1` chạy; đoạn mã cũ bên trong tăng `currentGame.stampCount`.

Hãy viết lại hợp đồng của callback bằng lời hoặc giả mã, chỉ rõ dữ kiện nào đã được chốt ở bước 1, trạng thái của `run-2` sau bước 3, và ít nhất ba phép kiểm tra để bắt lỗi này. Không chỉ thêm điều kiện “nếu node còn tồn tại”; cùng một node controller có thể phục vụ cả hai phiên.

### Bài 3. Thời lượng trình bày hay thời lượng luật?

Một game gieo hạt có quy tắc mới: nhân vật cần đứng tại luống trong 3 tick mô phỏng để gieo. Tick bắt đầu là 10; ba bước tiến triển được xử lý ở tick 11, 12, 13. Nếu rời luống trước xử lý tick 13 thì hủy, không nhận cây; nếu vẫn ở đó tới xử lý tick 13 thì cây được tạo đúng một lần. Hoạt ảnh có hai bản dài 0,2 giây và 1 giây; có chế độ giảm chuyển động không phát hoạt ảnh.

Thiết kế dữ liệu tối thiểu cho hành động gieo, cách controller/view phối hợp và bảng kết quả cho ba ca: đứng tới tick 13, rời ở tick 12, nhận hai callback kết thúc hoạt ảnh sau tick 13. Nêu vì sao đổi hoạt ảnh không được thay thời điểm luật tạo cây.

### Bài 4. HUD mở muộn, snapshot đảo thứ tự và âm thanh bị tắt

Một game giao kiện độc lập dùng snapshot có `sessionId`, `revision`, `score`; điểm do luật đã chốt, không do HUD cộng. Với cùng phiên, HUD chỉ nhận snapshot có revision lớn hơn revision đã nhận; cùng revision là không đổi, revision nhỏ hơn bị bỏ. Sự kiện `Delivered` chứa ID, phiên và điểm thưởng để phát tiếng ngắn, không dùng dựng tổng điểm. Khi âm thanh tắt, bộ phát vẫn ghi ID đã tiêu thụ rồi bỏ tiếng, không phát bù. Mỗi phiên có bộ ID riêng và restart xóa công việc trình bày cũ.

HUD đang hiển thị `A/r10/7 điểm`. Thực hiện các bước sau theo đúng thứ tự:

| Bước | Dữ kiện đã xác nhận hoặc thao tác trình bày |
| --- | --- |
| 1 | Tháo HUD và tắt âm thanh; phiên A vẫn tiếp tục |
| 2 | Luật chốt `A/r11/10 điểm`; phát `A:11:0, Delivered, +3`; bộ âm thanh nhận sự kiện |
| 3 | Luật chốt `A/r12/14 điểm`; phát `A:12:0, Delivered, +4`; bộ âm thanh nhận sự kiện |
| 4 | Gắn HUD mới từ snapshot hiện tại `A/r12/14`, rồi bật âm thanh |
| 5 | Adapter đưa lại `A:11:0`; sau đó một snapshot `A/r11/10` đến muộn |
| 6 | Luật chốt `A/r13/14` do di chuyển không có thưởng; công bố snapshot, không có `Delivered` |
| 7 | Restart tạo `B/r0/0`; callback trình bày cũ của `A:12:0` chạy |
| 8 | Luật chốt `B/r1/2`; công bố snapshot và giao sự kiện `B:1:0, Delivered, +2` hai lần |

Nộp bảng cho mỗi bước: tổng điểm có thẩm quyền, HUD đang gắn hiển thị gì, số tiếng thưởng mới phát. Thiết kế ba quy tắc nhận snapshot/sự kiện đủ để không lùi HUD, không phát bù và không cấp điểm từ callback. Nêu ít nhất bốn ca hồi quy. Không cộng tổng điểm snapshot với trường `+3/+4/+2` của sự kiện.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bảng trạng thái chung cho hai app:

| Yêu cầu | Được chấp nhận? | Ô | Năng lượng | Tem | Pha |
| --- | --- | ---: | ---: | ---: | --- |
| Trái | Không, ngoài đường | 0 | 4 | 0 | `playing` |
| Phải | Có | 1 | 3 | 1 | `playing` |
| Phải | Có | 2 | 2 | 1 | `playing` |
| Trái | Có | 1 | 1 | 1 | `playing` |
| Phải | Có | 2 | 0 | 1 | `lost` |
| Phải | Không, đã kết thúc | 2 | 0 | 1 | `lost` |

Snapshot và revision phải giống: revision cuối là 4, không phải 6. Hai view có thể khác câu chữ, cách phân cách và lịch sử dòng in; app B có thể phát một hiệu ứng tem và một hiệu ứng thua cuối lượt. Không được có sự kiện tem thứ hai khi quay lại ô 1. Thời điểm flush không xuất hiện trong phép tính năng lượng hay kết thúc.

**Bài 2.** Ở bước 1, luật đã ghi nhận tem trong `run-1` trước khi tạo callback trình bày. Callback chỉ được diễn đạt sự kiện với `sessionId=run-1`; nó không tăng `stampCount` của bất kỳ phiên nào. Khi callback chạy, bộ trình bày so phiên còn hiệu lực hoặc đã bị hủy thì bỏ qua. `run-2` vẫn ở ô 0, năng lượng 4, tem 0 và revision 0. Ba kiểm tra tối thiểu: callback sau restart không đổi snapshot; callback hai lần không nhân hiệu ứng ngoài ý muốn; tắt/hủy callback không xóa tem đã có ở `run-1`. Có thể thêm ca cùng node được dùng lại để chứng minh kiểm tra sự tồn tại object là chưa đủ.

**Bài 3.** Hành động cần có mã hành động, mã phiên, pha `planting`, luống đích, tick bắt đầu và tick hoàn tất 13; mô phỏng giữ quyền xác nhận điều kiện còn đứng ở luống. Đứng tới khi xử lý tick 13 tạo một cây và kết thúc hành động. Rời ở tick 12 tạo trạng thái hủy, không có cây ở tick 13. Hai callback hoạt ảnh sau tick 13 chỉ có thể hoàn tất/dọn trình bày, không tạo cây thêm. View có thể hiển thị tiến độ từ tick mô phỏng hoặc một biểu đạt tương đương; bản giảm chuyển động vẫn phải truyền được tình trạng đang gieo và kết quả. Nếu dùng danh tính của hành động để đối chiếu callback thì cả phiên và hành động phải còn khớp, không chỉ cùng loại hoạt ảnh.

| Ca | Trạng thái hành động sau xử lý | Cây được tạo | Vai trò callback hoạt ảnh |
| --- | --- | ---: | --- |
| Đứng tại luống khi xử lý tick 13 | Hoàn tất, ghi mã hành động đã kết thúc | 1 | Chỉ dọn/diễn đạt kết quả |
| Rời ở tick 12, rồi xử lý tick 13 | Đã hủy, không cho hoàn tất lại | 0 | Không được chuyển hủy thành hoàn tất |
| Đã hoàn tất tick 13, nhận hai callback sau đó | Vẫn hoàn tất | Vẫn 1 | Cả hai không cấp cây thêm; hiệu ứng theo chính sách chống lặp |

**Bài 4.** Điểm thật chỉ thay đổi tại các bước luật công bố; bước tháo/gắn HUD và xử lý lại dữ kiện không phát sinh phần thưởng:

| Bước | Điểm thật và revision hiện tại | HUD đang gắn | Tiếng thưởng mới |
| --- | --- | --- | ---: |
| 1 | `A/r10/7` | Không có HUD | 0 |
| 2 | `A/r11/10` | Không có HUD | 0, ID `A:11:0` đã tiêu thụ khi tắt tiếng |
| 3 | `A/r12/14` | Không có HUD | 0, ID `A:12:0` đã tiêu thụ khi tắt tiếng |
| 4 | `A/r12/14` | 14 điểm từ snapshot r12 | 0, gắn HUD không phát lại lịch sử |
| 5 | `A/r12/14` | Vẫn 14, bỏ snapshot r11 | 0, bỏ ID trùng |
| 6 | `A/r13/14` | 14 điểm, revision thành 13 | 0, không suy ra thưởng từ mọi revision |
| 7 | `B/r0/0` | 0 điểm, phiên B | 0, bỏ callback thuộc A |
| 8 | `B/r1/2` | 2 điểm từ snapshot r1 | 1, lần giao lại cùng ID bị bỏ |

Ba quy tắc: (1) xác minh phiên rồi mới so revision để cập nhật mô hình đọc; revision 0 của B hợp lệ sau restart, không bị revision 13 của A chặn; (2) âm thanh chỉ nhận sự kiện đúng phiên/chưa thấy ID và ghi ID trước khi quyết định phát hay bỏ do tắt tiếng; (3) hàm render/âm thanh không có API cấp thưởng, mọi dữ kiện `+n` chỉ mô tả một kết quả đã chốt. Việc bỏ snapshot r11 chỉ là bỏ bản chiếu lỗi thời; không xóa sự thật r11 từng xảy ra.

Bốn ca hồi quy tối thiểu: gắn HUD sau hai lần giao nhận đúng 14 không cần lịch sử; r11 đến sau r12 không hạ xuống 10; bật tiếng sau thời gian tắt không phát bù và gửi trùng không phát hai tiếng; restart nhận B/r0 và callback A không sửa/phát ở B. Thêm ca r13 không thưởng để bắt lỗi “mỗi revision là một tiếng”; thêm ca tắt âm thanh vĩnh viễn vẫn có cùng tổng điểm luật. Các quy tắc nhận snapshot trên là hợp đồng của bài tập này, không phải tính năng save/load hoặc giao thức mạng đã có trong nguyên mẫu CLI.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có tệp `UI` và tệp `Game` riêng vẫn chưa chứng minh luật được tách khỏi trình bày?
2. Snapshot và sự kiện kết quả đáp ứng hai nhu cầu gì khi HUD bị đóng rồi mở lại?
3. Một lệnh `MOVE` bị từ chối có được giảm năng lượng hoặc tăng revision không? Vì sao UI làm mờ nút vẫn chưa đủ?
4. Vì sao giữ tập ID sự kiện đã phát ở loa không chứng minh lớp luật chống được yêu cầu gửi lại qua mạng?
5. Nếu thiết kế yêu cầu gieo hạt mất ba tick, có phải tách luật khỏi hiệu ứng đồng nghĩa với tạo cây ngay khi bấm nút không?
6. Khi view ném lỗi sau commit, nên đảo ngược trạng thái lượt vừa chốt hay giữ kết quả và xử lý lỗi view? Điều gì cần ghi lại?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Tệp chỉ là vị trí mã. Nếu UI vẫn đọc label để quyết định điểm hoặc nhiều tệp cùng sửa số dư, thẩm quyền chưa tách; cần lần theo nơi kiểm tra điều kiện và commit trạng thái.
2. Snapshot dựng lại điểm, năng lượng và pha hiện tại; sự kiện diễn đạt điều vừa xảy ra như lóe tem. Dùng riêng event từ lúc mở sẽ thiếu lịch sử, còn phát lại lịch sử để dựng HUD có thể tạo hiệu ứng cũ không mong muốn.
3. Không trong hợp đồng mẫu: từ chối giữ nguyên tham chiếu trạng thái, revision và không có sự kiện kết quả. Lõi phải kiểm tra lại vì input có đường khác và trạng thái có thể đổi sau khi UI hiển thị quyền.
4. Tập ID chỉ ngăn diễn lại cùng sự kiện đã chốt trong vòng đời bộ phát. Một yêu cầu gameplay được xử lý hai lần có thể đã tạo hai sự kiện khác ID; muốn chống gửi lại cần hợp đồng mã yêu cầu và quyền nhận ở nơi có thẩm quyền.
5. Không. Ba tick là thời lượng luật, phải lưu pha, danh tính hành động và điều kiện hoàn tất/hủy trong mô phỏng. View có thể dùng animation dài/ngắn hoặc không animation mà cây vẫn được tạo đúng tick luật.
6. Trong hợp đồng mẫu, giữ trạng thái đã commit và ghi lỗi để thay hoặc phục hồi view từ snapshot. Ghi phiên/revision, thao tác và lỗi trình bày để phân biệt kết quả luật đã có với việc người chơi chưa thấy; không âm thầm bỏ lỗi mãi hoặc cấp thưởng lần nữa khi phục hồi.

</details>

## Checklist nghiệm thu ranh giới luật và trình bày

- [ ] Chỉ rõ một nơi có quyền kiểm tra và chốt mỗi dữ kiện luật như điểm hoặc năng lượng.
- [ ] Nút/phím tạo ý định, không sửa số dư hoặc tự xác nhận thắng.
- [ ] Đường thực thi xác nhận lại quyền và giữ nguyên trạng thái khi lệnh bị từ chối.
- [ ] Snapshot đủ dựng HUD hiện tại khi view gắn muộn mà không phát lại toàn bộ hiệu ứng.
- [ ] Sự kiện chứa đúng dữ kiện lúc phát sinh, ID và phiên cần thiết cho vòng đời trình bày.
- [ ] Thay view, tắt hiệu ứng và thay lịch flush không đổi snapshot của cùng chuỗi lệnh.
- [ ] Hiệu ứng trùng/cũ bị bỏ đúng chính sách; bộ chống trùng hiệu ứng không được gọi là chống trùng giao dịch.
- [ ] Lỗi render hoặc âm thanh không chặn commit, có dấu vết và đường phục hồi cụ thể.
- [ ] Mốc thời gian tác động tới luật nằm trong mô phỏng, không chỉ ở tệp animation.
- [ ] Restart/close hủy hoặc làm vô hiệu callback và công việc trình bày của phiên cũ.
- [ ] Chạy lại ca thắng sát hạn, thua, lệnh ngoài biên, view lỗi và đổi phiên; ghi rõ phần engine/GUI chưa kiểm chứng.

## Ghi nhớ khi tạo một tương tác mới

Lần theo một hành động từ thiết bị tới kết quả, rồi hỏi nơi nào có quyền từ chối và nơi nào đã thực sự sửa dữ liệu. Đầu ra bền vững nên dựng lại được từ trạng thái; đầu ra ngắn hạn nên mô tả kết quả đã chốt và biết giới hạn vòng đời của nó.

Phép kiểm tra mạnh nhất không phải “đã có lớp UI riêng chưa”, mà là **cùng trạng thái và cùng chuỗi lệnh có còn cho cùng kết quả khi view thay đổi, hiệu ứng bị tắt hoặc callback đến muộn không**. Nếu luật chủ động phụ thuộc một mốc thời gian hoặc điều kiện diễn tiến, hãy đưa mốc ấy vào hợp đồng mô phỏng thay vì để nó ẩn trong một tệp animation.

## Tài liệu tham khảo

- [Robert Nystrom — Event Queue, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown): nguồn của tác giả về tách thời điểm gửi và xử lý, cùng những đánh đổi khi dùng hàng chờ cho các hệ thống game. Mẫu luật và các chính sách phiên trong bài này là thiết kế minh họa riêng.
- [Godot Engine — Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html): tra quan hệ giữa scene, điểm điều phối và cách cung cấp phụ thuộc thay vì buộc scene con biết toàn bộ môi trường.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): tra cơ chế kết nối phản ứng giữa các node; dùng để hiện thực adapter, không coi signal là sự bảo đảm tự động về quyền sửa luật.
- [MDN — Object.freeze()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): tra đóng băng object, mảng và giới hạn nông của phép đóng băng; đối chiếu cách bảo vệ dữ liệu trong ví dụ JavaScript trước khi áp dụng vào cấu trúc phức tạp.
