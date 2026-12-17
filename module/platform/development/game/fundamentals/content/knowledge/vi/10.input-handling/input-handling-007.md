# Xử lý bộ đệm đầu vào và khoảng dung sai thao tác

> **Trọng tâm bài học:** tách ý định được giữ trong bộ đệm khỏi quyền hỗ trợ còn hiệu lực để nhận thao tác gần đúng thời điểm mà không tạo hành động lặp. **Nguyên tắc cốt lõi:** mọi ý định phải giữ tick gốc, thời hạn và danh tính; chỉ một quyết định có thẩm quyền được tiêu thụ đồng thời ý định cùng quyền hành động.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt việc giữ lại một ý định vừa nhập với việc kéo dài điều kiện cho phép thực hiện hành động.
- Đặc tả thời điểm bắt đầu, hết hạn, thay thế, tiêu thụ và hủy một lệnh đệm bằng cùng một đồng hồ.
- Kết hợp jump buffer với coyote time mà không biến một lần nhấn thành hai lần nhảy.
- Xây dựng một bộ quyết định nhỏ, độc lập với thiết bị và renderer, rồi đối chiếu các dấu vết tại biên thời gian.
- Chọn cửa sổ hỗ trợ dựa trên loại hành động, nhịp mô phỏng và quan sát người chơi thay vì coi một giá trị mặc định là chuẩn chung.

## 1. Hai cách hỗ trợ cho hai kiểu lệch thời điểm

Trong một game đi cảnh, người chơi có thể nhìn nhân vật gần chạm đất rồi nhấn nhảy. Nếu luật chỉ hỏi nút có vừa nhấn đúng tại tick đang đứng trên đất hay không, thao tác đó có thể bị bỏ qua. Người chơi thấy mình đã chủ động nhấn gần đúng lúc nhưng không thấy kết quả tương ứng.

Một tình huống khác xuất hiện khi nhân vật vừa bước khỏi mép sàn. Hình ảnh, nhịp quan sát và thời điểm xác nhận tiếp xúc không nhất thiết trùng hoàn toàn trong cảm nhận của người chơi. Nhấn nhảy ngay sau khi mất tiếp xúc có thể bị từ chối dù người chơi vẫn coi đó là một cú nhảy từ mép.

Hai hỗ trợ thường dùng giải quyết hai phía khác nhau của vấn đề:

| Cơ chế | Giữ lại điều gì? | Tình huống điển hình | Điều không được tự suy ra |
| --- | --- | --- | --- |
| Bộ đệm đầu vào, input buffer | Ý định vừa được nhập nhưng chưa thực hiện được | Nhấn nhảy trước khi chạm đất | Không có nghĩa mọi lệnh cũ đều sẽ được chạy |
| Coyote time | Quyền nhảy từ một lần tiếp xúc sàn vừa kết thúc | Nhấn hơi muộn sau khi rời mép | Không phải một lần nhảy thêm trên không |
| Cửa sổ nối động tác | Quyền chuyển sang hành động kế tiếp tại một giai đoạn xác định | Nhấn đòn tiếp trong phần cuối động tác trước | Không phải bỏ toàn bộ khóa hồi phục |
| Dung sai điều kiện khác | Một miền chấp nhận đã được thiết kế | Giới hạn góc, phạm vi hoặc nhịp bấm | Không mặc nhiên dùng cùng đơn vị với dung sai thời gian |

Trong bài này, **bộ đệm giữ ý định**, còn **cửa sổ dung sai giữ một điều kiện hợp lệ trong thời gian ngắn**. Cả hai vẫn nằm dưới luật trò chơi. Nếu nhân vật đã chết, quyền điều khiển đã chuyển sang menu hoặc màn chơi đã bị hủy, một ý định cũ không được quyền buộc thế giới thực hiện hành động.

### Nhận đầu vào không đồng nghĩa với chấp nhận hành động

Có ít nhất ba mốc cần phân biệt:

1. Thiết bị hoặc hệ thống ánh xạ phát hiện một cạnh nhấn.
2. Lõi điều khiển nhận và có thể lưu ý định đó.
3. Luật chấp nhận ý định, áp dụng hệ quả và công bố kết quả.

Âm thanh xác nhận cú nhảy, thay đổi vận tốc và tiêu hao tài nguyên phải gắn với mốc thứ ba. Có thể hiển thị một tín hiệu cho biết đã nhận thao tác, nhưng không nên dùng cùng một phản hồi để nói rằng hành động chắc chắn đã xảy ra.

Bộ đệm của gameplay cũng khác hàng đợi sự kiện của nền tảng. Hàng đợi nền tảng vận chuyển sự kiện; bộ đệm gameplay quyết định **sự kiện nào còn có ý nghĩa đối với luật hiện tại**. Gọi một hàm xả sự kiện của engine không tự tạo jump buffer, không tự đặt thời hạn và không bảo vệ khỏi tiêu thụ hai lần.

## 2. Viết hợp đồng thời gian trước khi viết bộ đếm

Một mô tả “cho nhấn sớm một chút” còn thiếu dữ kiện để lập trình và kiểm tra. Hãy chốt các câu hỏi sau cho từng hành động.

| Câu hỏi | Quyết định cần ghi rõ |
| --- | --- |
| Lưu loại đầu vào nào? | Cạnh nhấn logic `Jump`, không phải mọi lần OS lặp phím |
| Đồng hồ nào? | Tick mô phỏng đang hoạt động, thời gian game hay thời gian đơn điệu không bị scale |
| Đặt mốc lúc nào? | Lúc ý định được ghi nhận, không phải lúc lệnh bị lấy ra lần cuối |
| Cửa sổ dài bao nhiêu? | Một số tick hoặc một khoảng thời gian có đơn vị |
| Biên có bao gồm hay không? | Ví dụ `now < expiresAt`, bằng thời hạn là hết hiệu lực |
| Lưu bao nhiêu ý định? | Một ô mới nhất, FIFO có giới hạn hoặc một cấu trúc riêng |
| Khi chưa thực hiện được thì sao? | Chờ trong thời hạn, bị thay thế hoặc bị hủy theo luật |
| Khi thực hiện được thì sao? | Tiêu thụ đúng một lần cùng với quyền hành động |
| Khi đổi ngữ cảnh thì sao? | Hủy lệnh, giữ hay chuyển tiếp có điều kiện |
| Dữ kiện chẩn đoán nào được giữ? | Mã phiên, mã cạnh nhấn, tick gốc, hạn và lý do bị bỏ |

### Quy ước cửa sổ trong bài

Nguyên mẫu dùng tick nguyên, mỗi tick dài `1/60` giây mô phỏng. Đây là lựa chọn minh họa, không phải tần suất hay mức dung sai bắt buộc cho game khác.

- `B` là số tick của bộ đệm.
- Cạnh nhấn được ghi tại tick `P` có hiệu lực trong khoảng **`[P, P + B)`**.
- `C` là số tick dung sai sau khi rời sàn.
- Nếu tick đầu tiên xác nhận không còn sàn là `L`, quyền coyote có hiệu lực trong khoảng **`[L, L + C)`**.
- Tại `P + B` hoặc `L + C`, cửa sổ tương ứng đã hết.

Với `B = 3`, ý định tại tick 10 được xét ở các tick 10, 11 và 12; tại tick 13 nó hết hạn. Khoảng này tương đương 50 ms theo đồng hồ mô phỏng 60 Hz. Với `C = 2` và rời sàn ở tick 20, các tick 20 và 21 còn được xét quyền coyote; tick 22 không còn quyền đó.

Cửa sổ coyote ở đây bắt đầu từ **tick đầu tiên báo không có sàn**, không từ tick cuối cùng báo có sàn. Cách lấy mốc khác có thể hợp lệ, nhưng bảng biên và phép chuyển số giây sang tick phải thay đổi tương ứng. Đừng chép một bộ đếm mà không chép cả định nghĩa của mốc.

`B = 0` nghĩa là không giữ ý định để xét, kể cả ngay tick tiếp nhận trong nguyên mẫu này. Nếu muốn “không đệm nhưng vẫn nhận cạnh hiện tại”, hãy thiết kế một đường xử lý trực tiếp riêng hoặc quy ước `B = 1` là chỉ xét tick gốc. Không để tên tham số che mất khác biệt này.

### Tick mô phỏng và thời gian thực không thể dùng thay nhau

Nếu mô phỏng bị tạm dừng, tick không tiến. Nếu chỉ để lệnh đệm tồn tại theo đồng hồ này, người chơi có thể mở menu rất lâu rồi đóng lại và vô tình thực hiện lệnh trước đó. Vì vậy, nguyên mẫu chọn chính sách **hủy bộ đệm khi rời ngữ cảnh gameplay**, không chỉ đóng băng bộ đếm.

Trong chế độ chạy chậm, một cửa sổ ba tick game có thể dài hơn trong thời gian thực. Điều đó có thể đúng với thiết kế đang giúp người chơi phản ứng theo thế giới chạy chậm. Nếu yêu cầu là dung sai theo thời gian thực, cần một đồng hồ khác và một quy tắc chuyển đổi được kiểm tra. Không so `timestamp` mili giây của thiết bị với bộ đếm giây trong game.

Lưu lại tick ghi nhận ban đầu. Một cạnh nhấn đến bộ giải quyết muộn ba tick không được tự biến thành một cạnh mới chỉ vì hôm nay mới xử lý nó. Trong hệ thống phát lại, còn phải ghi chính sách gán sự kiện vào tick để có thể tái hiện quyết định.

## 3. Bộ đệm và quyền nhảy là hai nguồn lực riêng

Một cách suy nghĩ hữu ích là coi mỗi lần nhảy cần đồng thời có:

- **Một ý định còn hạn:** một cạnh nhấn chưa được tiêu thụ.
- **Một quyền hỗ trợ còn hiệu lực:** đang có sàn hoặc vừa rời sàn trong cửa sổ coyote.
- **Những điều kiện khác:** nhân vật còn được hành động, không bị khóa bởi luật đang áp dụng.

Khi nhảy được chấp nhận, cả ý định và quyền hỗ trợ đều bị tiêu thụ trong cùng một quyết định. Đây là điều ngăn một cạnh nhấn chạy lại ở tick kế tiếp hoặc một cú nhảy chủ động tự sinh ra quyền coyote thứ hai.

```mermaid
flowchart TD
    A["Cạnh nhấn có phiên, mã và tick gốc"] --> B["Kiểm tra danh tính và ghi vào ô đệm"]
    B --> C["Bỏ ý định đã hết hạn"]
    D["Ảnh chụp tiếp xúc sàn"] --> E["Cấp hoặc cập nhật quyền hỗ trợ"]
    E --> F["Quyền sàn hoặc coyote còn hiệu lực?"]
    C --> G["Có ý định còn hạn?"]
    F --> H["Các điều kiện hành động khác cho phép?"]
    G --> H
    H -->|"Có"| I["Tiêu thụ ý định và quyền, phát JumpAccepted"]
    H -->|"Không"| J["Chờ trong hạn hoặc bỏ theo lý do"]
    I --> K["Bộ điều khiển áp dụng xung nhảy"]
    K --> L["Mô phỏng và phản hồi kết quả"]
```

### Không cấp lại quyền chỉ vì cờ sàn chưa kịp đổi

Sau khi bộ điều khiển phát lệnh nhảy, ảnh chụp tiếp xúc có thể vẫn là `onFloor = true` theo thứ tự cập nhật đã chọn. Nếu cứ mỗi tick có sàn lại đặt `canJump = true`, lần nhấn khác ngay sau đó có thể trở thành cú nhảy thứ hai trước khi mô phỏng ghi nhận rời sàn.

Nguyên mẫu áp dụng quy tắc:

- Lần đầu quan sát có sàn hoặc chuyển từ không có sàn sang có sàn tạo một quyền hỗ trợ mới.
- Đứng liên tục trên cùng đoạn tiếp xúc không cấp lại quyền đã tiêu thụ.
- Chuyển từ có sàn sang không có sàn chỉ mở coyote nếu quyền đó chưa bị dùng.
- Sau khi nhảy chủ động, mất tiếp xúc không mở thêm coyote.
- Sau khi thực sự không có sàn rồi đáp xuống lại, lần tiếp xúc mới có thể cấp quyền mới.

Quy tắc trên giả định `onFloor` là dữ kiện tiếp xúc có thẩm quyền và ổn định theo hợp đồng của bộ điều khiển. Một cảm biến chập chờn `true → false → true` giả có thể trông giống một lần đáp đất mới. Hãy sửa hợp đồng cảm biến hoặc bổ sung điều kiện xác nhận tiếp đất ở lớp vật lý; tăng thời hạn của bộ đệm không giải quyết được dữ liệu tiếp xúc sai.

### Chọn một ô mới nhất hay hàng đợi nhiều lệnh

Đối với nhảy đơn trong ví dụ này, một ô giữ cạnh nhấn mới nhất thường dễ giải thích và kiểm tra hơn một FIFO dài. Cạnh mới thay thế cạnh cũ; giữ nút không tự thêm cạnh. Trong một game dùng chuỗi đòn, bạn có thể cần nhiều ký hiệu theo thứ tự, nhưng cần thêm giới hạn dung lượng, điều kiện từng động tác, ưu tiên và chính sách tràn.

Không đem FIFO của chuỗi động tác áp nguyên sang tương tác “mở cửa gần nhất”. Nếu lệnh tương tác giữ tham chiếu tới cánh cửa cũ sau khi người chơi đổi phòng, việc “thực hiện đủ lệnh còn thiếu” có thể tác động vào sai mục tiêu. Khi lưu ý định có mục tiêu, cần ghi rõ mục tiêu được chốt lúc nhập hay được chọn lại lúc thực hiện.

## 4. Ví dụ hoàn chỉnh: bộ quyết định nhảy ở “Bậc thềm sáng”

### Phạm vi và dữ kiện

Ta xây một lõi quyết định có thể chạy bằng Node.js. Nó không dựng đồ họa, không mô phỏng trọng lực và không tự phát hiện va chạm. Mục tiêu là kiểm tra đúng ý định, cửa sổ và quyền nhảy trước khi nối vào một bộ điều khiển có vật lý.

Hợp đồng đầu vào của `step`:

- Gọi đúng một lần cho mỗi tick, bắt đầu từ tick 0 và tăng từng đơn vị.
- `onFloor` là ảnh chụp hỗ trợ mà bộ điều khiển đã chọn dùng tại đầu bước quyết định.
- `canJump` là điều kiện khóa khác của luật, mặc định `true`.
- `press` là `null` hoặc cạnh nhấn logic có `{ session, seq, atTick }`.
- `seq` tăng theo thứ tự ghi nhận trong một phiên; mã cũ hoặc gửi lại không tạo thêm ý định.
- `atTick` là tick gốc đã gán cho cạnh, không được ở tương lai. Cạnh mới hơn phải có tick gốc không lùi so với cạnh đã nhận trước.
- Nếu có nhiều cạnh trước cùng một bước, adapter chỉ chuyển cạnh mới nhất theo chính sách một ô của bài. Những lần bị gộp cần được ghi ở dấu vết nếu muốn chẩn đoán mức nhấn liên tiếp.

Đầu ra `JUMP` có nghĩa lõi đã tiêu thụ ý định và quyền hỗ trợ. Bộ điều khiển phải áp dụng hệ quả trong cùng pipeline, không gọi lại quyết định để hỏi lần thứ hai. Nguyên mẫu không có giai đoạn xung nhảy thất bại sau khi chấp nhận. Nếu game có lỗi áp dụng hoặc nhiều chủ thể tranh quyền, cần cơ chế commit/rollback ở lớp sở hữu luật, không phục hồi cạnh nhấn bằng một callback âm thanh.

Lưu toàn bộ khối dưới thành `jump-buffer.mjs`, dùng Node.js hỗ trợ ES module rồi chạy:

```bash
node jump-buffer.mjs
```

```javascript
import assert from "node:assert/strict";

function integerIn(value, min, max, label) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new RangeError(label);
  }
}

class JumpGate {
  #session;
  #bufferTicks;
  #coyoteTicks;
  #state;

  constructor({ session, bufferTicks = 3, coyoteTicks = 2 }) {
    if (typeof session !== "string" || session.length === 0) {
      throw new TypeError("session");
    }
    integerIn(bufferTicks, 0, 1000, "bufferTicks");
    integerIn(coyoteTicks, 0, 1000, "coyoteTicks");
    this.#session = session;
    this.#bufferTicks = bufferTicks;
    this.#coyoteTicks = coyoteTicks;
    this.#state = {
      nextTick: 0,
      lastSeq: 0,
      lastCaptureTick: -1,
      buffer: null,
      observedSupport: false,
      wasOnFloor: false,
      supportAvailable: false,
      coyoteUntil: null,
      jumps: 0
    };
  }

  snapshot() {
    const s = this.#state;
    return Object.freeze({
      ...s,
      buffer: s.buffer ? Object.freeze({ ...s.buffer }) : null
    });
  }

  cancelPending() {
    // Dùng khi đổi ngữ cảnh/mất focus. Không mở lại mã cạnh cũ.
    this.#state = {
      ...this.#state,
      buffer: null,
      observedSupport: false,
      wasOnFloor: false,
      supportAvailable: false,
      coyoteUntil: null
    };
  }

  step({ tick, onFloor, canJump = true, press = null }) {
    const old = this.#state;
    const maxTick = Number.MAX_SAFE_INTEGER - 1001;
    integerIn(tick, 0, maxTick, "tick");
    if (tick !== old.nextTick) throw new RangeError("tick must be consecutive");
    if (typeof onFloor !== "boolean" || typeof canJump !== "boolean") {
      throw new TypeError("onFloor/canJump");
    }
    if (press !== null) {
      if (typeof press !== "object" || typeof press.session !== "string") {
        throw new TypeError("press");
      }
      integerIn(press.seq, 1, Number.MAX_SAFE_INTEGER, "press.seq");
      integerIn(press.atTick, 0, tick, "press.atTick");
      if (press.session === this.#session && press.seq > old.lastSeq &&
          press.atTick < old.lastCaptureTick) {
        throw new RangeError("capture tick moved backwards");
      }
    }

    // Từ đây chỉ làm trên bản nháp. Dữ kiện sai ở trên không đổi state.
    const s = {
      ...old,
      buffer: old.buffer ? { ...old.buffer } : null
    };
    const notes = [];

    if (press !== null) {
      if (press.session !== this.#session) {
        notes.push("STALE_SESSION");
      } else if (press.seq <= s.lastSeq) {
        notes.push("OLD_OR_DUPLICATE_EDGE");
      } else {
        if (s.buffer !== null) notes.push("REPLACED_EDGE");
        s.lastSeq = press.seq;
        s.lastCaptureTick = press.atTick;
        s.buffer = {
          seq: press.seq,
          atTick: press.atTick,
          expiresAt: press.atTick + this.#bufferTicks
        };
      }
    }

    if (s.buffer !== null && tick >= s.buffer.expiresAt) {
      notes.push("BUFFER_EXPIRED");
      s.buffer = null;
    }

    if (onFloor) {
      if (!s.observedSupport || !s.wasOnFloor) {
        s.supportAvailable = true;
      }
      s.coyoteUntil = null;
    } else {
      if (s.observedSupport && s.wasOnFloor && s.supportAvailable) {
        s.coyoteUntil = tick + this.#coyoteTicks;
      }
      if (s.coyoteUntil !== null && tick >= s.coyoteUntil) {
        s.supportAvailable = false;
        s.coyoteUntil = null;
        notes.push("COYOTE_EXPIRED");
      }
    }
    s.observedSupport = true;
    s.wasOnFloor = onFloor;

    const supportedNow = s.supportAvailable &&
      (onFloor || (s.coyoteUntil !== null && tick < s.coyoteUntil));
    let jumpSeq = null;
    if (canJump && supportedNow && s.buffer !== null) {
      jumpSeq = s.buffer.seq;
      s.buffer = null;
      s.supportAvailable = false;
      s.coyoteUntil = null;
      s.jumps += 1;
    }

    s.nextTick = tick + 1;
    this.#state = s;
    return Object.freeze({
      tick,
      outcome: jumpSeq !== null ? "JUMP" : s.buffer !== null ? "WAIT" : "IDLE",
      jumpSeq,
      bufferSeq: s.buffer?.seq ?? null,
      expiresAt: s.buffer?.expiresAt ?? null,
      coyoteUntil: s.coyoteUntil,
      notes: Object.freeze(notes)
    });
  }
}

const edge = (seq, atTick, session = "play-A") => ({ session, seq, atTick });
function makeGate(config = {}) {
  return new JumpGate({ session: "play-A", ...config });
}
function run(name, frames, config = {}) {
  const gate = makeGate(config);
  const rows = frames.map((frame, tick) => gate.step({ tick, ...frame }));
  console.log(name);
  console.table(rows.map(row => ({ ...row, notes: row.notes.join(",") })));
  return { gate, rows };
}

const early = run("Nhấn sớm, tiêu thụ một lần", [
  { onFloor: false },
  { onFloor: false, press: edge(1, 1) },
  { onFloor: false },
  { onFloor: true },
  { onFloor: true, press: edge(2, 4) },
  { onFloor: false },
  { onFloor: false },
  { onFloor: true },
  { onFloor: true, press: edge(3, 8) }
]);
assert.deepEqual(early.rows.filter(r => r.outcome === "JUMP").map(r => r.tick), [3, 8]);
assert.ok(early.rows[7].notes.includes("BUFFER_EXPIRED"));

const coyote = run("Nhấn trong coyote", [
  { onFloor: true },
  { onFloor: false },
  { onFloor: false, press: edge(1, 2) },
  { onFloor: false, press: edge(2, 3) }
]);
assert.equal(coyote.rows[2].outcome, "JUMP");
assert.equal(coyote.rows[3].outcome, "WAIT");

const exact = run("Bằng hạn là hết hạn", [
  { onFloor: false, press: edge(1, 0) },
  { onFloor: false },
  { onFloor: false },
  { onFloor: true }
]);
assert.equal(exact.gate.snapshot().jumps, 0);
assert.ok(exact.rows[3].notes.includes("BUFFER_EXPIRED"));

const lateGrace = makeGate();
lateGrace.step({ tick: 0, onFloor: true });
lateGrace.step({ tick: 1, onFloor: false });
lateGrace.step({ tick: 2, onFloor: false });
assert.equal(lateGrace.step({ tick: 3, onFloor: false, press: edge(1, 3) }).outcome, "WAIT");

const repeated = makeGate();
assert.equal(repeated.step({ tick: 0, onFloor: true, press: edge(1, 0) }).outcome, "JUMP");
assert.equal(repeated.step({ tick: 1, onFloor: true, press: edge(2, 1) }).outcome, "WAIT");
assert.equal(repeated.step({ tick: 2, onFloor: false }).outcome, "WAIT");
assert.equal(repeated.step({ tick: 3, onFloor: false }).outcome, "WAIT");
assert.equal(repeated.step({ tick: 4, onFloor: true, press: edge(2, 1) }).outcome, "IDLE");
assert.equal(repeated.step({ tick: 5, onFloor: true, press: edge(3, 5) }).outcome, "JUMP");

const blocked = makeGate();
blocked.step({ tick: 0, onFloor: true, canJump: false, press: edge(1, 0) });
blocked.step({ tick: 1, onFloor: true, canJump: false });
assert.equal(blocked.step({ tick: 2, onFloor: true }).outcome, "JUMP");
blocked.cancelPending();
const before = blocked.snapshot();
assert.throws(() => blocked.step({ tick: 4, onFloor: true }), /consecutive/);
assert.deepEqual(blocked.snapshot(), before);
assert.equal(blocked.step({ tick: 3, onFloor: true, press: edge(99, 3, "old-session") }).outcome, "IDLE");
assert.equal(blocked.step({ tick: 4, onFloor: true, press: edge(1, 0) }).outcome, "IDLE");
assert.equal(blocked.step({ tick: 5, onFloor: true, press: edge(2, 5) }).outcome, "JUMP");
console.log("PASS: trace, deadline, identity, support and atomic validation");
```

### Đọc dấu vết thay vì chỉ nhìn chữ PASS

Trong kịch bản đầu, `B = 3` và `C = 2`:

| Tick | Sàn | Cạnh mới | Diễn biến cần kiểm tra |
| ---: | :---: | --- | --- |
| 0 | Không | Không | Bắt đầu giữa không trung không tự có coyote |
| 1 | Không | `seq=1`, gốc 1 | Giữ đến trước tick 4 |
| 2 | Không | Không | Tiếp tục chờ, không thay mốc gốc |
| 3 | Có | Không | Tiếp xúc mới tạo quyền; thực hiện `seq=1` đúng một lần |
| 4 | Có | `seq=2`, gốc 4 | Cờ sàn chưa đổi nhưng quyền cũ đã dùng, nên không nhảy lại |
| 5 | Không | Không | Rời sàn sau nhảy không cấp thêm coyote |
| 6 | Không | Không | `seq=2` vẫn còn hạn nhưng không có quyền hỗ trợ |
| 7 | Có | Không | Lần đáp mới tạo quyền; `seq=2` đã hết hạn ở tick 7 nên không chạy |
| 8 | Có | `seq=3`, gốc 8 | Cạnh mới cùng quyền đáp đất đang có tạo một cú nhảy |

Trong kịch bản coyote, rời sàn ở tick 1 mở hạn 3. Cạnh nhập tick 2 được thực hiện khi đang trên không vì `2 < 3`. Cạnh khác ở tick 3 không nhảy ngay: quyền hỗ trợ đã bị cú nhảy trước tiêu thụ. Nó có thể chờ một lần đáp đất trong hạn của chính nó, nhưng không phải vé nhảy lần hai giữa không trung.

Trong kịch bản bằng hạn, ý định gốc tick 0 hết ở tick 3. Lần đáp đất tại tick 3 không hồi sinh nó. Nếu muốn nhận cả biên này, cần đổi hợp đồng có chủ đích và sửa cả bộ kiểm tra, không chỉ thay `<` thành `<=` ở một chỗ.

### Vì sao chọn cấu trúc này?

1. **Tách ý định khỏi hỗ trợ:** không dùng một biến `canJumpRecently` để gộp cả việc vừa nhấn và vừa đứng trên đất. Khi lỗi xuất hiện, có thể biết thiếu ý định, thiếu quyền hay bị khóa bởi luật khác.
2. **Lưu thời hạn tuyệt đối:** hạn dựa trên tick gốc nên không bị làm mới mỗi lần lấy mẫu. Không cần trừ bộ đếm ở nhiều callback hoặc đoán callback nào chạy trước.
3. **Tiêu thụ nguyên khối:** sau `JUMP`, ô đệm và quyền hỗ trợ đều mất. Renderer phát lại một snapshot không có đường sửa hai trạng thái này.
4. **Có danh tính phiên và cạnh:** cạnh của màn cũ hoặc bản gửi lại không làm mới thời hạn. `lastSeq` không bị đặt về 0 khi chỉ hủy lệnh chờ.
5. **Không cấp lại từ một cờ sàn ổn định:** mô hình chịu được tình huống cờ sàn vẫn `true` ngay sau quyết định nhảy. Nó chỉ tái cấp sau một chuyển tiếp tiếp xúc mới.

Chương trình là mô hình kiểm chứng quyết định. Nó không chứng minh cảm giác chơi đã tốt, không phát hiện được cảm biến sàn sai và không thay thế thử va chạm với trần, sườn dốc hoặc sàn di động trong engine thật.

## 5. Nối vào game mà không tạo hai đường ra lệnh

### Chọn một pipeline rõ thứ tự

Một pipeline trước bước vật lý có thể là:

1. Adapter thu cạnh nhấn logic, lọc lặp phím và chốt phiên/ngữ cảnh.
2. Đầu tick, lấy ảnh chụp tiếp xúc đã được bộ điều khiển xác nhận ở bước trước.
3. Giải quyết bộ đệm và quyền hỗ trợ.
4. Nếu chấp nhận nhảy, đặt vận tốc/xung theo quy tắc của bộ điều khiển.
5. Chạy chuyển động và xử lý va chạm.
6. Lưu tiếp xúc mới cho bước sau; công bố sự kiện để hình/âm phản ứng.

Theo thứ tự này, một lần đáp đất được phát hiện ở bước 5 sẽ được dùng tại bước 2 của tick kế tiếp. Đó là một độ trễ tối đa một tick của pipeline, không phải lỗi tự động được sửa bằng cách tăng buffer. Nếu muốn tiêu thụ lệnh ngay sau khi phát hiện đáp đất trong cùng tick, cần đường post-physics có quyền rõ ràng và cờ ngăn xét nhảy hai lần. Không gọi nguyên `step` lần thứ hai với cùng tick.

Tài liệu `CharacterBody2D` của Godot xác định `is_on_floor()` dựa trên lần `move_and_slide()` gần nhất. Vì vậy phải biết mình hỏi trước hay sau lời gọi đó. Một đoạn mẫu không ghi thứ tự này dễ có vẻ đúng nhưng khác hành vi khi đưa vào controller khác.

### Adapter phải phân biệt cạnh, giữ và hủy

- Với nút nhảy, thu cạnh bắt đầu của hành động đã ánh xạ. Giữ nút có thể điều khiển độ cao ở một hệ thống khác, nhưng không tự nạp lại lệnh nhảy mỗi tick.
- Loại bỏ auto-repeat của bàn phím khỏi đường tạo cạnh gameplay. Hai thiết bị cùng giữ một hành động cần quy tắc gộp nguồn trước khi quyết định có một cạnh logic mới hay không.
- `just_pressed` ở engine có phạm vi frame/tick, không phải một ô nhớ do gameplay sở hữu cho đến khi đáp đất.
- Khi menu đã tiêu thụ sự kiện, không để một truy vấn trạng thái toàn cục khác lại tạo ý định nhảy bên dưới menu.
- Mất focus, đổi scene, điều khiển bị chuyển sang nhân vật khác hoặc chết thường cần hủy lệnh chờ. Sau khi trở lại, chọn có yêu cầu tất cả nguồn về trung tính trước khi nhận cạnh mới hay không. Nguyên mẫu giao việc “về trung tính” cho adapter, không giả lập nó bằng cách đặt `seq` lại từ đầu.

Với Unity Input System, một interaction như tap hoặc hold có thể quyết định lúc nào hành động vào pha performed/canceled. Đó là ngữ nghĩa nhận dạng thao tác, không tự động đồng nghĩa với hàng đợi jump buffer. Hãy quyết định sự kiện nào tạo ý định, interaction nào chỉ cung cấp trạng thái giữ và việc hủy ảnh hưởng ra sao đến ý định đã ghi.

### Giữ hay hủy lệnh khi một điều kiện khác chưa đúng?

Ví dụ cho `canJump=false` khi một trạng thái khóa tạm thời chưa kết thúc. Lõi giữ ý định đến hạn và thực hiện nếu khóa mở kịp. Nhưng game khác có thể muốn nhấn trong trạng thái choáng bị bỏ ngay, hoặc chỉ nhận đệm ở phần cuối hồi phục. Cần thêm điều kiện **được phép ghi đệm**, khác với điều kiện **được phép thực hiện**.

Một hợp đồng đầy đủ có thể tách:

- `mayRecordIntent`: có được nhận ý định trong ngữ cảnh này không?
- `mayExecuteNow`: các điều kiện hành động hiện tại đã đủ chưa?
- `mustCancelPending`: biến cố nào làm ý định cũ mất ý nghĩa?

Nếu cho nhân vật chết vẫn lưu nhảy rồi giữ qua hồi sinh, một cú nhảy ngay khi hồi sinh là kết quả của chính sách đó, không phải bằng chứng cần tăng độ trễ điều khiển. Hãy sửa quy tắc vòng đời trước.

### Hỗ trợ không nên che mất quyền làm chủ

Một cửa sổ quá dài có thể làm nhân vật nhảy sau khi người chơi đã đổi ý hoặc khiến họ nhấn nhiều lần để bù phản hồi thiếu rõ. Cửa sổ quá ngắn có thể không giải quyết được lệch thời điểm đang quan sát. Đánh giá trên thiết bị đích, với nhịp mô phỏng và pipeline đã chốt.

Trong dấu vết chơi thử, có thể ghi `pressTick`, `executeTick`, `landTick`, lý do bỏ và phiên bản cấu hình. Đừng gọi mọi lần thực hiện sau hai tick là “độ trễ input”: hai tick chờ đáp đất có nghĩa khác hai tick bị bỏ quên trong hàng đợi. Có thể so sánh tỷ lệ ý định gần đáp đất được thực hiện, lần nhảy ngoài mong muốn và lời người chơi giải thích điều vừa xảy ra. Một tỷ lệ cao không tự chứng minh cấu hình tốt hơn nếu nó tăng các hành động ngoài ý muốn.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Lưu `isPressed=true` mỗi tick như một lệnh mới | Giữ nút có thể nhảy liên tục hoặc làm mới hạn vô hạn | Tạo cạnh logic có mã, tách trạng thái giữ khỏi ô ý định |
| Chỉ xóa buffer sau khi hoạt ảnh nhảy kết thúc | Hai tick có thể cùng chấp nhận một ý định | Tiêu thụ ý định trong giao dịch quyết định nhảy |
| Vừa nhảy vừa giữ nguyên coyote | Nhấn tiếp ngay sau nhảy có thể thành nhảy đôi ngoài thiết kế | Tiêu thụ quyền hỗ trợ khi thực hiện nhảy, không mở lại khi cú nhảy đó rời sàn |
| Mỗi tick có sàn đều cấp lại quyền | Cờ tiếp xúc trễ có thể cấp hai lần trước khi rời sàn | Cấp theo chu kỳ tiếp xúc, đối chiếu thứ tự cập nhật |
| Đặt `expiresAt=now+B` mỗi lần đọc lại lệnh | Lệnh cũ sống lâu hơn cam kết | Lưu mốc gốc và tính hạn một lần cho mỗi cạnh mới |
| Trộn mili giây thiết bị với giây hoặc tick mô phỏng | Thời hạn lớn/nhỏ sai và khó tái lập | Chốt đồng hồ, đơn vị và điểm chuyển đổi ở ranh giới |
| Giữ lệnh qua menu/đổi nhân vật không có quyết định rõ | Hành động xảy ra ở ngữ cảnh mới ngoài mong muốn | Hủy theo scope và xử lý về trung tính ở adapter |
| Chỉ thử ca nhảy giữa sân | Không phát hiện lỗi đúng hạn, mép sàn hoặc landing cùng tick | Dùng bảng ca biên và dấu vết có tick, mã ý định, quyền |

## Bài thực hành

Mỗi bài dưới đây là một tình huống độc lập. Dùng quy ước `[start, expiresAt)` và thứ tự xử lý của nguyên mẫu; không cộng trạng thái giữa các bài.

### Bài 1. Nhấn sớm đúng ở biên nào?

Một bộ đệm có `B=4`. Nhân vật bắt đầu giữa không trung, không có quyền coyote và không bị khóa. Cạnh `seq=1` được ghi tại tick 10. Trong hai lần chạy riêng:

- Lần A: tiếp xúc đất đầu tiên ở tick 13.
- Lần B: tiếp xúc đất đầu tiên ở tick 14.

Hãy lập bảng tick gốc, thời hạn, điều kiện tại lần tiếp đất và kết quả. Nếu adapter chỉ chuyển cạnh đến bộ quyết định tại tick 12 nhưng vẫn giữ `atTick=10`, kết quả hai lần chạy có đổi không? Vì sao?

### Bài 2. Tránh biến coyote thành nhảy đôi

Dùng `B=3`, `C=2`. Xét trace sau trong một phiên mới:

| Tick | `onFloor` | Cạnh |
| ---: | :---: | --- |
| 0 | Có | Không |
| 1 | Không | Không |
| 2 | Không | `seq=1`, gốc 2 |
| 3 | Không | `seq=2`, gốc 3 |
| 4 | Không | Không |
| 5 | Không | Không |
| 6 | Có | Không |
| 7 | Có | `seq=3`, gốc 7 |

Không có khóa khác. Hãy xác định các tick nhảy, trạng thái ô đệm và lý do không có cú nhảy ở tick 3 hoặc tick 6. Nêu một ca kiểm tra bổ sung phát hiện lỗi giữ lại quyền hỗ trợ sau cú nhảy chủ động từ sàn.

### Bài 3. Chuyển ngữ cảnh không được làm mới ý định cũ

Trong một phiên, `B=3`, `C=2`. Ở tick 0 nhân vật đang trên không và nhận `seq=7`, `atTick=0`. Sau tick 0, menu mở và adapter gọi `cancelPending()`; các tick mô phỏng dừng trong khi menu mở. Adapter chặn gameplay cho đến khi người chơi thả hết nguồn nhảy. Khi trở lại:

- Tick 1: `onFloor=true`, callback cũ chuyển lại `seq=7`, `atTick=0`.
- Tick 2: `onFloor=true`, người chơi nhấn mới `seq=8`, `atTick=2`.

Hãy ghi kết quả từng tick và các dữ kiện không nên reset khi chỉ hủy lệnh chờ. Thêm một ca kiểm tra cho callback thuộc phiên trước.

### Bài 4. Thay lệnh khi bị khóa nhưng không tự sinh quyền nhảy

Trong một phiên mới dùng đúng lớp `JumpGate`, đặt `B=4`, `C=2`. Bảng sau là dữ kiện đã được bộ điều khiển xác nhận; `canJump` chỉ khóa thực hiện, không khóa việc ghi ý định. Mọi cạnh thuộc `play-A` và được giao đúng tick nêu ở bảng.

| Tick | `onFloor` | `canJump` | Cạnh nhận ở tick này |
| ---: | :---: | :---: | --- |
| 0 | Không | Có | `seq=1, atTick=0` |
| 1 | Không | Có | `seq=2, atTick=1` |
| 2 | Có | Không | Không |
| 3 | Không | Không | Không |
| 4 | Không | Có | Không |
| 5 | Không | Có | `seq=3, atTick=5` |
| 6 | Không | Có | Gửi lại `seq=3, atTick=5` |
| 7 | Có | Không | Không |
| 8 | Có | Có | Không |
| 9 | Có | Có | `seq=4, atTick=9` |
| 10 | Không | Có | Không |
| 11 | Có | Có | Không |

Lập bảng `outcome`, mã cạnh được tiêu thụ và mã/hạn còn trong ô đệm sau từng tick; nêu riêng thời hạn coyote được mở ở tick 3. Giải thích vì sao tick 4 có thể nhảy, tick 5 không được nhảy lần hai và tick 9 không được cấp lại quyền từ cờ sàn vẫn đúng. Viết bốn assertion hồi quy để bắt lần lượt lỗi mất lệnh khi bị khóa, làm mới hạn từ callback trùng, giữ coyote sau nhảy và cấp lại quyền mỗi tick có sàn.

Nhánh biên độc lập: một gate mới có `B=4`, đứng trên đất liên tục, không bị khóa. Nó nhận cạnh đầu tiên `seq=1, atTick=12` tại tick 16; các tick 0–15 không có cạnh. Hãy xác định kết quả tick 16 và tác động của việc thay `atTick=12` thành 16 tại adapter.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Thời hạn là `10+4=14`. Lần A tại tick 13 còn hợp lệ vì `13<14`, nên lần tiếp đất có thể tiêu thụ ý định và nhảy. Lần B bằng hạn 14 nên ô đệm bị xóa trước khi dùng quyền đất mới, không nhảy. Khi đến bộ quyết định ở tick 12, cạnh vẫn mang hạn 14; kết quả không đổi. Đặt lại tick gốc thành 12 sẽ làm sai hợp đồng và có thể tạo nhảy ở tick 14 dù lệnh gốc đã hết hạn.

| Lần | Gốc | Hạn | Đáp đất | Còn hạn? | Kết quả |
| --- | ---: | ---: | ---: | :---: | --- |
| A | 10 | 14 | 13 | Có | Nhảy một lần |
| B | 10 | 14 | 14 | Không | Không nhảy |

**Bài 2.** Rời sàn ở tick 1 mở coyote đến trước tick 3. Tick 2 nhận ý định 1 và nhảy; cả ý định lẫn quyền hỗ trợ bị tiêu thụ. Tick 3 nhận ý định 2, có hạn 6 nhưng không còn quyền hỗ trợ, nên chờ. Tick 4 và 5 vẫn không có sàn; chỉ giữ ý định đến trước hạn. Tick 6 tiếp đất là một chu kỳ hỗ trợ mới, nhưng ý định 2 đã hết hạn tại tick này nên không chạy. Tick 7 nhận ý định 3 mới, có quyền từ lần đáp đất nên nhảy. Các tick nhảy là 2 và 7. Tick 3 không nhảy vì quyền hỗ trợ đã bị tiêu thụ; tại tick 6 ý định đã hết hạn dù có quyền đáp đất mới. Ca bổ sung: tick 0 có sàn và cạnh 1 nên nhảy; tick 1 không có sàn và nhận cạnh 2. Bộ giải quyết đúng không nhảy ở tick 1. Một bản sai giữ quyền sau cú nhảy từ sàn có thể mở coyote ở tick 1 rồi nhận cạnh 2, thành cú nhảy trên không ngoài thiết kế. Kiểm tra cần xác nhận quyền bị xóa ngay khi nhảy, chứ không chỉ chờ một timer tự hết.

**Bài 3.** Tick 0 giữ `seq=7`, hạn 3, chưa nhảy. `cancelPending()` xóa ô đệm và trạng thái hỗ trợ chờ; không xóa `lastSeq=7` hoặc mốc ghi nhận đã dùng để chống lệnh cũ. Tick 1 thấy đất có thể cấp một quyền hỗ trợ mới, nhưng `seq=7` bị nhận diện cũ/trùng nên không tạo ý định; kết quả `IDLE`. Tick 2 nhận `seq=8` mới, còn hạn và có quyền hỗ trợ nên `JUMP`. Ca bổ sung: một `press` có `session="old-session"` với mã lớn hơn mã hiện tại vẫn phải bị bỏ vì sai phiên; nó không được nâng high-water mark của phiên hiện tại hoặc làm mới hạn. Thử tiếp một cạnh hợp lệ của phiên hiện tại để chắc rằng callback cũ không khóa mất đầu vào thật.

**Bài 4.** Cạnh 2 thay cạnh 1 ở tick 1, nên ô một lệnh mang hạn 5. Tiếp đất tick 2 tạo quyền hỗ trợ nhưng khóa giữ việc thực hiện lại; rời sàn tick 3 mở coyote tới trước tick 5. Khi khóa mở ở tick 4, cả `4<5` của ý định và coyote cùng đúng, nên chỉ cạnh 2 được tiêu thụ. Lệnh mới không tạo quyền hỗ trợ mới.

| Tick | `outcome` | `jumpSeq` | Ô đệm sau tick: mã / hạn | Giải thích chính |
| ---: | --- | ---: | --- | --- |
| 0 | `WAIT` | — | 1 / 4 | Bắt đầu trên không, chưa có quyền hỗ trợ |
| 1 | `WAIT` | — | 2 / 5 | Cạnh mới thay cạnh 1 |
| 2 | `WAIT` | — | 2 / 5 | Có quyền đất nhưng đang khóa |
| 3 | `WAIT` | — | 2 / 5 | Mở coyote tới trước tick 5, vẫn khóa |
| 4 | `JUMP` | 2 | Trống | Ý định và coyote đều còn hạn |
| 5 | `WAIT` | — | 3 / 9 | Quyền cũ đã dùng; vẫn trên không không sinh coyote |
| 6 | `WAIT` | — | 3 / 9 | Callback trùng không đổi hạn |
| 7 | `WAIT` | — | 3 / 9 | Đáp mới cấp quyền, nhưng bị khóa |
| 8 | `JUMP` | 3 | Trống | Khóa mở trước hạn 9 |
| 9 | `WAIT` | — | 4 / 13 | Cờ sàn còn đúng nhưng quyền đã tiêu thụ |
| 10 | `WAIT` | — | 4 / 13 | Rời sàn sau cú nhảy không mở coyote mới |
| 11 | `JUMP` | 4 | Trống | Đáp mới và ý định còn hạn |

Bốn assertion cần giữ là: (1) sau tick 2 ô đệm vẫn là cạnh 2/hạn 5 và tick 4 nhảy bằng cạnh 2; (2) sau tick 6 hạn vẫn là 9, không thành 10; (3) tick 5 có `WAIT` và `coyoteUntil=null` sau khi quyền đã dùng; (4) tick 9 có `WAIT` dù sàn còn đúng, chỉ tick 11 mới nhảy bằng cạnh 4. Chúng kiểm tra bốn cơ chế khác nhau, không chỉ đếm tổng số cú nhảy cuối trace.

Trong nhánh biên, hạn là `12+4=16`, nên tick 16 nhận cạnh rồi xóa vì hết hạn: kết quả `IDLE`, không nhảy. Gate vẫn ghi nhận high-water mark của cạnh đã nhận, ngăn callback ấy quay lại với một thời hạn mới. Nếu adapter viết lại tick gốc thành 16 thì hạn trở thành 20 và có thể nhảy ngay trên đất; đó là thay đổi lịch sử đầu vào, không phải xử lý trễ đúng hợp đồng.

</details>

## Câu hỏi tự kiểm tra

1. Jump buffer và coyote time lưu hai loại thông tin khác nhau như thế nào?
2. Vì sao `is_action_just_pressed()` đúng trong một frame không tự bảo đảm lệnh còn dùng được khi tiếp đất ở tick sau?
3. Khi ý định hết hạn đúng tại tick tiếp đất, thứ tự và quy ước biên trong bài cho kết quả gì?
4. Vì sao sau khi nhảy không được cấp lại quyền mỗi tick có `onFloor=true`? Trường hợp nào mới cấp được quyền mới?
5. Thời hạn theo tick mô phỏng có ý nghĩa gì khi pause hoặc slow motion, và vì sao chỉ dừng bộ đếm có thể chưa đủ?
6. Hai thiết bị cùng giữ hành động nhảy có nên tự tạo hai cạnh mới không? Bộ giải quyết cần nhận dữ liệu gì để không phụ thuộc thiết bị?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Buffer lưu ý định, coyote giữ quyền hỗ trợ vừa mất.** Một ý định còn hạn nhưng không có quyền hỗ trợ vẫn phải chờ; một quyền hỗ trợ còn hạn nhưng không có ý định không tự gây nhảy. Tách chúng giúp tiêu thụ cả hai đúng một lần.
2. **Truy vấn cạnh có cửa sổ của hệ thống input, không có nghĩa lưu cho gameplay.** Nếu cần chờ tiếp đất, adapter phải chuyển cạnh có danh tính/tick gốc vào ô đệm do gameplay sở hữu; renderer hoặc truy vấn lại frame cũ không được làm mới nó.
3. **Không nhảy bằng ý định đó.** Mẫu dùng khoảng nửa mở `[P,P+B)` và xóa khi `tick>=expiresAt`; quyền hỗ trợ mới do tiếp đất không hồi sinh một cạnh hết hạn. Nhận cả biên là một chính sách khác và phải đổi test tương ứng.
4. **Cờ tiếp xúc có thể cập nhật chậm hơn quyết định.** Cấp lại ngay biến một lần tiếp đất thành nhiều quyền nhảy. Sau khi quyền bị dùng, phải quan sát một lần rời sàn thật rồi tiếp đất mới; cảm biến chập chờn cần được xử lý ở lớp tiếp xúc, không chữa bằng tăng buffer.
5. **Tick đứng lại khi pause và có thể trôi chậm hơn thời gian thực khi slow motion.** Điều này có thể đúng với thiết kế, nhưng một lệnh trước menu có thể còn hạn rất lâu; vì thế rời ngữ cảnh phải có chính sách hủy và adapter chờ trung tính. Muốn dung sai thời gian thực thì phải dùng đồng hồ/đổi đơn vị riêng được kiểm chứng.
6. **Không mặc định.** Lớp ánh xạ phải quy định lúc nào tổng hợp các nguồn chuyển từ không giữ sang giữ, rồi phát một cạnh logic phù hợp. Bộ giải quyết nhận hành động đã ánh xạ cùng mã phiên, mã cạnh và tick gốc, không cần biết cạnh đến từ bàn phím hay tay cầm.

</details>

## Checklist nghiệm thu bộ đệm và dung sai thao tác

- [ ] Ghi rõ đồng hồ, đơn vị, tick gốc và biên nửa mở của cả buffer lẫn coyote.
- [ ] Dùng cạnh logic, không nạp lại ý định chỉ vì nút còn đang giữ hoặc OS repeat.
- [ ] Xác định dung lượng một ô và quy tắc thay thế khi cạnh mới đến.
- [ ] Callback trùng, cũ hoặc sai phiên không làm mới thời hạn hay chặn cạnh hợp lệ tiếp theo.
- [ ] Xóa ý định hết hạn trước khi xét quyền tiếp đất ở cùng tick.
- [ ] Khi chấp nhận nhảy, tiêu thụ đồng thời ý định và quyền hỗ trợ đúng một lần.
- [ ] Cờ sàn ổn định sau nhảy không tự cấp lại quyền; lần rời sàn sau nhảy không mở thêm coyote.
- [ ] Khóa thực hiện và quyền ghi ý định được quy định riêng, có test khóa mở trước/sau hạn.
- [ ] Menu, mất focus, đổi nhân vật và đổi phiên có chính sách hủy/chờ trung tính đã kiểm tra.
- [ ] Dữ liệu tick hoặc cạnh không hợp lệ không để lại cập nhật trạng thái một phần.
- [ ] Có trace cho nhấn sớm, đúng hạn, coyote, tiếp xúc trễ và phép thử trên controller/thiết bị mục tiêu trước khi kết luận cảm giác chơi.

## Ghi nhớ khi cân chỉnh một cửa sổ hỗ trợ

Bộ đệm tốt không phải là hàng đợi dài nhất. Nó giữ một ý định trong miền mà người chơi và thiết kế vẫn coi là cùng một hành động. Coyote time tốt cũng không phải một cách thêm nhảy đôi giấu tên; nó kéo dài một quyền hỗ trợ vừa có, với điểm kết thúc rõ ràng.

Ba dữ kiện nên đọc được trong một trace là **ý định nào**, **còn hạn theo đồng hồ nào**, và **quyền nào được tiêu thụ**. Khi ba thứ này có chủ sở hữu rõ, các tình huống nhấn sớm, nhấn muộn, callback trùng, menu và tiếp xúc trễ trở thành những ca có thể kiểm tra thay vì những lần chỉnh hằng số theo cảm giác.

## Tài liệu tham khảo

- [Godot Engine — Input](https://docs.godotengine.org/en/stable/classes/class_input.html): đối chiếu trạng thái giữ, cạnh `is_action_just_pressed()` và phạm vi frame/physics tick; không nhầm các truy vấn này với bộ đệm gameplay có thời hạn.
- [Godot Engine — CharacterBody2D](https://docs.godotengine.org/en/stable/classes/class_characterbody2d.html): tra quan hệ giữa `is_on_floor()` và lần `move_and_slide()` gần nhất khi quyết định thứ tự tiếp xúc–nhảy trong controller.
- [Godot Engine — Using InputEvent](https://docs.godotengine.org/en/stable/tutorials/inputs/inputevent.html): tham khảo đường truyền sự kiện, ánh xạ hành động và điểm để GUI chặn trước gameplay; các cửa sổ và mã `JumpGate` là thiết kế minh họa riêng của bài.
- [Unity Input System 1.11 — Interactions](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/Interactions.html): phân biệt nhận dạng press/tap/hold và các pha xử lý với việc lưu ý định chờ điều kiện gameplay; đối chiếu đúng bản package trong dự án trước khi tích hợp.
