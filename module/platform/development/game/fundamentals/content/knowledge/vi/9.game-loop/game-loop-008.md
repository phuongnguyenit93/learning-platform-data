# Thiết kế timer, cooldown và sự kiện theo thời gian

> **Trọng tâm bài học:** thiết kế timer, cooldown và sự kiện lặp bằng đồng hồ, mốc đến hạn và danh tính công việc có thể kiểm chứng. **Nguyên tắc cốt lõi:** chỉ áp dụng kết quả khi đúng thời điểm, đúng phạm vi còn hiệu lực và đúng quyền nghiệp vụ; callback đến hạn không tự tạo ra quyền thay đổi trạng thái.

## Mục tiêu học tập

- Phân biệt timer một lần, cooldown, thời hạn hiệu lực và sự kiện lặp.
- Chọn đồng hồ, đơn vị và quy tắc biên cho từng yêu cầu thời gian.
- Tính thời điểm sẵn sàng và thời gian còn lại từ một nguồn trạng thái chuẩn.
- Đặc tả thứ tự xử lý, sự kiện đến muộn, bỏ nhịp, hủy và đóng phiên.
- Viết phép thử dùng thời gian giả lập để kiểm chứng đúng hạn, quá hạn và pause.

Thời gian trong game không chỉ là con số đang giảm trên màn hình. Nó quyết định khi nào người chơi được hành động, một hiệu ứng còn hiệu lực hay không, và sự kiện nào được áp dụng trước khi nhiều điều kiện cùng đến hạn. Một timer phát tín hiệu đúng cú pháp vẫn có thể tạo luật sai nếu dùng nhầm đồng hồ, chạy lại sau khi phiên đã kết thúc hoặc cấp phần thưởng hai lần.

Bài này xây dựng các hợp đồng thời gian cho nguyên mẫu game, rồi hiện thực một mô hình dòng lệnh có thể kiểm tra bằng tick giả lập. Không cần chờ thời gian thật để chạy ví dụ. Các con số là dữ liệu học tập, không phải thông số cân bằng đã thử với người chơi.

## 1. Đặt câu hỏi về luật trước khi chọn API

Các yêu cầu sau nghe gần giống nhau nhưng không có cùng cách thực thi:

| Yêu cầu | Dữ kiện chuẩn | Điều được phép xảy ra |
| --- | --- | --- |
| Sau hai tick, kiện hàng đến trạm | Công việc có `dueTick` và danh tính kiện | Xác nhận đến nơi một lần nếu kiện còn đang vận chuyển |
| Gửi xong phải chờ ba tick mới gửi tiếp | Mốc `readyAt` | Lệnh mới được xét khi `now >= readyAt` |
| Khiên có hiệu lực bốn giây mô phỏng | Mốc `expiresAt` hoặc khoảng hiệu lực | Luật kiểm tra hiệu lực tại thời điểm xử lý hành động |
| Mỗi bốn tick cấp thêm một đơn vị vật tư | Mốc đến hạn tiếp theo, chu kỳ và chính sách trễ | Cấp theo quy tắc lặp đã chọn, không tự suy từ số callback |
| Sau vài giây giao diện tự ẩn một thông báo | Thời hạn của lớp trình bày | Chỉ đổi giao diện, không quyết định lại trạng thái nghiệp vụ |

**Cooldown là một điều kiện của luật**, không nhất thiết cần một timer mở khóa. Lưu `readyAt` thường đủ để trả lời có được dùng kỹ năng hay không. Timer có ích khi hệ thống thực sự cần chủ động làm việc lúc đến hạn, chẳng hạn tạo đối tượng hoặc phát một sự kiện hoàn tất.

Tách ba lớp:

1. **Thời điểm danh nghĩa:** theo luật, một việc đến hạn ở tick nào.
2. **Thời điểm được quan sát/xử lý:** vòng mô phỏng thực sự kiểm tra nó lúc nào.
3. **Thời điểm trình bày:** người chơi nhìn hoặc nghe thấy kết quả lúc nào.

Ba thời điểm này có thể khác nhau. Không sửa `dueTick` thành thời điểm phát âm thanh để che việc xử lý trễ; cần giữ thông tin trễ nếu nó ảnh hưởng cách giải thích hoặc kiểm thử.

## 2. Chọn đồng hồ và đơn vị dùng chung

### 2.1. Không phải mọi khoảng chờ đều thuộc cùng một dòng thời gian

| Đồng hồ | Khi pause gameplay | Ví dụ phù hợp | Điều không được suy ra |
| --- | --- | --- | --- |
| Tick mô phỏng | Dừng nếu mô phỏng dừng | Cooldown, thời gian di chuyển theo luật | Không tự tính thời gian người chơi đóng ứng dụng |
| Thời gian game có hệ số | Đi theo chính sách pause và time scale | Hiệu ứng chạy chậm, tốc độ sản xuất trong game | Một giây game không luôn là một giây thực |
| Đồng hồ đơn điệu cục bộ | Có thể vẫn tăng | Đo thời lượng thao tác, timeout giao diện cục bộ | Không phải mốc lịch dùng chung giữa hai máy |
| Thời gian lịch có thẩm quyền | Tùy dịch vụ, thường vẫn trôi | Thời hạn sự kiện trực tuyến, ngày hết quyền | Đồng hồ máy khách không tự trở thành bằng chứng cấp quyền |

Trong nguyên mẫu bên dưới, `now` là **tick mô phỏng nguyên không âm**. Giả sử một tick tương ứng 100 ms game để dễ đọc; chương trình không dùng bộ đếm mili giây của hệ điều hành. Pause nghĩa là không tiến tick. Một bước giả lập được yêu cầu bởi kiểm thử không bị phụ thuộc vào tốc độ CPU.

Đối với UI, nếu cooldown còn `r` tick và mỗi tick dài `h` giây, thời gian hiển thị là `r * h`. Có thể làm tròn để dễ đọc, nhưng điều kiện sẵn sàng phải dùng dữ liệu chuẩn, không đọc ngược chuỗi chữ “0,0 giây” từ nhãn.

### 2.2. Chốt cách lượng tử hóa

Muốn bảo đảm một thời lượng `d` không ngắn hơn yêu cầu khi lượng tử hóa theo tick `h`, có thể chọn:

```text
durationTicks = ceil(d / h)
dueTick = startTick + durationTicks
```

Đây là một chính sách, không phải công thức buộc dùng trong mọi game. Nó khiến thời lượng được biểu diễn dài hơn hoặc bằng `d`, với phần chênh do lượng tử hóa nhỏ hơn một tick trong số học lý tưởng. Khi nhận giây dạng số thực, phải kiểm soát cả sai số đổi đơn vị ở biên. Nếu cấu hình đã có thể viết bằng tick nguyên, không cần đổi qua lại nhiều lần.

Đừng ghi `cooldown = 3` rồi để nơi hiểu là giây, nơi hiểu là frame. Tên trường, tài liệu cấu hình và giao diện phải chỉ rõ đơn vị. Khi chuyển từ 50 sang 100 tick/giây, giữ nguyên giá trị ba tick sẽ đổi thời lượng thực của luật.

### 2.3. API nền tảng không thay cho hợp đồng gameplay

`setTimeout` là cơ chế đánh thức callback của môi trường JavaScript; nó không phải cam kết chạy đúng một thời điểm mô phỏng. Node ghi rõ callback có thể không được gọi chính xác tại khoảng chờ yêu cầu. Vì vậy mẫu dùng lịch dữ liệu do vòng game chủ động rút, không để callback hệ điều hành trực tiếp tăng điểm. [Tài liệu Node.js về timer](https://nodejs.org/api/timers.html#scheduling-timers)

Trong trình duyệt, tab nền và công việc đang chặn luồng có thể làm callback trễ. Khi quay lại tab, cần chọn tiếp tục gameplay, tạm dừng hay đối soát với nguồn có thẩm quyền; không mặc định mọi timeout trễ đều được quyền phát tác dụng gameplay ngay. [MDN về `setTimeout`](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout)

## 3. Cooldown và thời hạn: lưu mốc thay vì nuôi nhiều cờ

Với lần dùng được chấp nhận ở `t`, cooldown `C`:

```text
readyAt = t + C
canUse(now) = now >= readyAt
remainingTicks(now) = max(0, readyAt - now)
```

Nếu dùng ở tick 10 với cooldown 3, mốc sẵn sàng là 13. Tick 12 chưa dùng được, tick 13 dùng được. Một lệnh bị từ chối ở tick 12 **không tự đẩy mốc thành 15**, trừ khi đó là chủ đích được ghi trong luật.

Ba quyết định thường bị giấu trong mã:

- **Bắt đầu cooldown khi nào?** Khi nhận ý định, khi hành động được xác nhận, khi animation kết thúc hay khi công việc hoàn tất. Các lựa chọn tạo nhịp khác nhau.
- **Hủy có hoàn lại không?** Tài nguyên, số lần dùng và cooldown là ba chính sách riêng. Hoàn vật tư không tự đồng nghĩa xóa cooldown.
- **Giữ nút có tự dùng lại không?** Một mốc sẵn sàng chỉ xác định quyền, không tự sinh lệnh. Bài này yêu cầu một lệnh `SEND` mới; không tự gửi khi cooldown hết.

Với hiệu lực trên khoảng nửa mở `[start, expiresAt)`, vật phẩm còn tác dụng nếu `start <= now && now < expiresAt`. Đúng tại `expiresAt`, tác dụng đã hết. Nếu thiết kế muốn ưu tiên khác tại biên, phải đổi cả quy tắc xử lý lẫn ca thử, không chỉ sửa dòng hiển thị đếm ngược.

Đừng đồng thời lưu `isReady`, `remaining`, `readyAt` và để ba nơi tự cập nhật. Chọn một nguồn chuẩn và suy ra phần còn lại. Timer “cooldown-finished” có thể được dùng để phát âm báo, nhưng luật `canUse` vẫn đối chiếu mốc; âm báo bị tắt không được làm kỹ năng khóa vĩnh viễn.

## 4. Lịch sự kiện cần chính sách về thứ tự và bỏ nhịp

### 4.1. Thứ tự trong cùng tick là một phần của luật

Giả sử vật tư được cấp tại tick 4 và lệnh gửi được xét ở tick 4. Bài này chọn:

1. Tiến đồng hồ mô phỏng tới tick mới.
2. Rút và áp dụng các sự kiện đến hạn.
3. Xét tối đa một lệnh người chơi của tick ấy.
4. Xuất snapshot và các sự kiện kết quả cho trình bày.

Vì vậy vật tư mới được dùng ngay trong cùng tick. Ngược lại, nếu kiện đến nơi ở đầu tick 3, lệnh hủy tại pha lệnh của tick 3 đã quá muộn. Không giải thích kết quả ấy bằng “callback nào nhanh hơn”; đây là thứ tự đã chọn.

```mermaid
flowchart TD
    A["Nhận một bước mô phỏng"] --> B{"Phiên còn mở và không pause?"}
    B -->|"Không"| C["Giữ tick và trạng thái"]
    B -->|"Có"| D["Tiến now một tick"]
    D --> E["Chọn job có due nhỏ hơn hoặc bằng now"]
    E --> F["Sắp theo due rồi id"]
    F --> G["Áp dụng kết quả timer có danh tính hợp lệ"]
    G --> H["Xét lệnh và cooldown theo mốc"]
    H --> I["Xuất snapshot và sự kiện trình bày"]
```

Các job cùng `due` trong mẫu được xử lý theo ID tăng dần, tức thứ tự lập lịch trong cùng hàng đợi. Đó không phải cách làm mọi phép tương tác “công bằng” tự động. Nếu hai người tranh tài nguyên trong cùng tick, có thể cần pha thu thập ý định rồi phân xử riêng thay vì dùng thứ tự lập lịch làm luật ưu tiên.

### 4.2. Timer lặp có nhiều nghĩa hợp lệ

Với lần danh nghĩa trước ở `due`, chu kỳ `P`, xử lý trễ ở `now`:

| Chính sách | Mốc kế tiếp | Hệ quả |
| --- | --- | --- |
| Chờ thêm sau khi xử lý | `now + P` | Đơn giản, nhưng nhịp trôi theo các lần trễ |
| Giữ pha, bù từng nhịp | `due + P`, rồi tiếp tục rút phần quá hạn | Bảo toàn số lần, có nguy cơ bùng công việc |
| Giữ pha, bỏ các nhịp đã lỡ | Mốc đầu tiên trên lưới chu kỳ lớn hơn `now` | Không dồn tác dụng, nhưng số lần áp dụng giảm |
| Gộp thành số lượng | Một sự kiện mang số nhịp thiếu | Phù hợp một số phép cộng; không tương đương mọi quá trình |

Mẫu chọn **giữ pha và bỏ nhịp đã lỡ** cho cấp vật tư:

```text
skipped = floor((now - due) / P)
nextDue = due + (skipped + 1) * P
```

Ví dụ job đến hạn ở 2, chu kỳ 2, nhưng được xử lý ở 7: áp dụng một lần, báo `skipped = 2` cho các mốc 4 và 6, lập tiếp ở 8. Mốc 2 được xử lý muộn, không tính là một nhịp bị bỏ.

Không dùng chính sách này cho mọi thứ. Bỏ một lần gây sát thương và bỏ một lần nhấp nháy không có cùng ý nghĩa. Gộp bốn lần sản xuất thành `+4` cũng có thể sai nếu từng lần chịu trần kho, có chi phí, kích hoạt nhiệm vụ hoặc xen kẽ giao dịch khác.

### 4.3. Giới hạn công việc nhưng không giấu nợ

Một giới hạn như “tối đa 32 sự kiện/lần rút” bảo vệ một phần khối lượng công việc. Các job chưa được chọn vẫn quá hạn trong hàng đợi, không biến mất. Cần ghi `deferred` hoặc độ trễ để phát hiện hệ thống không theo kịp.

Trong gameplay của mẫu, số job nhỏ và mỗi tick chỉ cần rất ít sự kiện, nên giới hạn không bị chạm. Thử riêng hàng đợi với nhiều job để quan sát cách dồn nợ. Đây không phải phép bảo đảm thời gian CPU: callback tốn một giây vẫn tốn một giây dù chỉ có một job. Mẫu trả về dữ liệu sự kiện, không chạy callback do bên ngoài đưa vào trong lúc đang sửa hàng đợi.

## 5. Ví dụ hoàn chỉnh: lịch vận chuyển của “Trạm gói hạt”

### 5.1. Luật và đầu ra cần có

Một trạm bắt đầu với hai đơn vị vật tư; sức chứa là ba. Người chơi có thể gửi một kiện bằng một vật tư. Mỗi lần gửi được xác nhận:

- Bắt đầu cooldown ba tick, tính từ tick gửi.
- Lập một sự kiện kiện đến nơi sau hai tick.
- Khi kiện đến nơi và vẫn đang vận chuyển, cộng một điểm đúng một lần.

Cứ mỗi bốn tick, trạm được thêm một vật tư, không vượt sức chứa. Hủy kiện chỉ có hiệu lực **trước pha timer của tick đến nơi**; không hoàn vật tư và không xóa cooldown. Pause dừng tick, không tích thời gian bù. Đóng phiên bỏ mọi kiện chưa đến, không cấp điểm từ công việc bị bỏ.

Hàng đợi có giới hạn số job. Mỗi job giữ dữ liệu vô hướng, không giữ tham chiếu tới node đã hủy. Handle hủy có dấu sở hữu riêng của hàng đợi; handle phiên cũ không được hủy nhầm job có cùng số ID trong phiên mới.

Đây là mô hình luật chạy bằng Node, không có renderer, kết nối mạng hoặc tiến trình tải thực. Đoạn `demo` gọi từng bước giả lập để có thể tái lập chính xác. Lưu toàn bộ khối sau thành `timed-station.mjs` rồi chạy `node timed-station.mjs`. Không cài package ngoài.

```javascript
import assert from "node:assert/strict";

function integer(value, min, name) {
  if (!Number.isSafeInteger(value) || value < min) {
    throw new RangeError(`${name} must be a safe integer >= ${min}`);
  }
  return value;
}

function addSafe(a, b) {
  return integer(a + b, 0, "sum");
}

class TickQueue {
  #now = 0;
  #next = 1;
  #owner = Symbol("queue");
  #jobs = new Map();
  #closed = false;
  #capacity;

  constructor(capacity = 64) {
    this.#capacity = integer(capacity, 1, "capacity");
  }

  get now() { return this.#now; }
  get size() { return this.#jobs.size; }
  get full() { return this.size >= this.#capacity; }

  after(kind, delay, { every = 0, key = 0 } = {}) {
    if (this.#closed) throw new Error("queue closed");
    if (typeof kind !== "string" || !kind) throw new TypeError("kind");
    integer(delay, 1, "delay");
    integer(every, 0, "every");
    integer(key, 0, "key");
    const due = addSafe(this.#now, delay);
    const nextId = addSafe(this.#next, 1);
    if (this.full) throw new Error("queue full");
    const id = this.#next;
    const handle = Object.freeze({ owner: this.#owner, id });
    this.#jobs.set(id, Object.freeze({ id, kind, key, due, every }));
    this.#next = nextId;
    return handle;
  }

  cancel(handle) {
    return handle?.owner === this.#owner && this.#jobs.delete(handle.id);
  }

  drainAt(now, budget = 32) {
    if (this.#closed) throw new Error("queue closed");
    integer(now, 1, "now");
    integer(budget, 1, "budget");
    if (now <= this.#now) throw new RangeError("time must advance");
    const chosen = [...this.#jobs.values()]
      .filter(job => job.due <= now)
      .sort((a, b) => a.due - b.due || a.id - b.id)
      .slice(0, budget);

    // Tính cả mốc lặp trước khi thay đổi bất kỳ job nào.
    const plan = chosen.map(job => {
      const skipped = job.every ? Math.floor((now - job.due) / job.every) : 0;
      const nextDue = job.every
        ? addSafe(job.due, (skipped + 1) * job.every)
        : null;
      return { job, skipped, nextDue };
    });

    this.#now = now;
    const events = plan.map(({ job, skipped, nextDue }) => {
      if (nextDue === null) this.#jobs.delete(job.id);
      else this.#jobs.set(job.id, Object.freeze({ ...job, due: nextDue }));
      return Object.freeze({ ...job, observed: now, skipped });
    });
    const deferred = [...this.#jobs.values()].filter(j => j.due <= now).length;
    return Object.freeze({ events: Object.freeze(events), deferred });
  }

  close() {
    if (this.#closed) return;
    this.#closed = true;
    this.#jobs.clear();
  }
}

class Station {
  #queue;
  #tick = 0;
  #stock = 2;
  #score = 0;
  #readyAt = 0;
  #parcelId = 1;
  #flying = new Map();
  #paused = false;
  #closed = false;

  constructor(capacity = 64) {
    integer(capacity, 2, "station capacity");
    this.#queue = new TickQueue(capacity);
    this.#queue.after("supply", 4, { every: 4 });
  }

  snapshot() {
    return Object.freeze({
      tick: this.#tick,
      stock: this.#stock,
      score: this.#score,
      readyAt: this.#readyAt,
      cooldown: Math.max(0, this.#readyAt - this.#tick),
      flying: Object.freeze([...this.#flying.keys()]),
      paused: this.#paused,
      closed: this.#closed,
      timers: this.#queue.size
    });
  }

  setPaused(value) {
    if (typeof value !== "boolean") throw new TypeError("paused");
    if (!this.#closed) this.#paused = value;
  }

  step(action = { type: "WAIT" }) {
    if (!action || !["WAIT", "SEND", "CANCEL"].includes(action.type)) {
      throw new TypeError("action");
    }
    if (action.type === "CANCEL") integer(action.id, 1, "parcel id");
    if (this.#closed || this.#paused) {
      return { processed: false, events: [], snapshot: this.snapshot() };
    }

    const now = addSafe(this.#tick, 1);
    const due = this.#queue.drainAt(now);
    this.#tick = now;
    const events = [];
    const emit = (type, fields = {}) => {
      events.push(Object.freeze({ tick: now, type, ...fields }));
    };

    for (const job of due.events) {
      if (job.kind === "supply") {
        const old = this.#stock;
        this.#stock = Math.min(3, this.#stock + 1);
        emit("Supplied", { added: this.#stock - old, scheduled: job.due });
      } else if (job.kind === "delivered") {
        const parcel = this.#flying.get(job.key);
        if (parcel?.timer.id !== job.id) continue;
        this.#flying.delete(job.key);
        this.#score += 1;
        emit("Delivered", { id: job.key, scheduled: job.due });
      }
    }
    assert.equal(due.deferred, 0, "station scheduler overloaded");

    if (action.type === "SEND") {
      if (now < this.#readyAt) emit("Rejected", { reason: "cooldown" });
      else if (this.#stock === 0) emit("Rejected", { reason: "no-stock" });
      else if (this.#queue.full) emit("Rejected", { reason: "queue-full" });
      else {
        const readyAt = addSafe(now, 3);
        const id = this.#parcelId;
        const nextParcel = addSafe(id, 1);
        const timer = this.#queue.after("delivered", 2, { key: id });
        this.#stock -= 1;
        this.#readyAt = readyAt;
        this.#parcelId = nextParcel;
        this.#flying.set(id, { timer });
        emit("Sent", { id, arrivesAt: addSafe(now, 2), readyAt });
      }
    } else if (action.type === "CANCEL") {
      const parcel = this.#flying.get(action.id);
      if (!parcel) emit("Rejected", { reason: "not-in-flight" });
      else {
        assert.equal(this.#queue.cancel(parcel.timer), true);
        this.#flying.delete(action.id);
        emit("Cancelled", { id: action.id });
      }
    }
    return Object.freeze({
      processed: true,
      events: Object.freeze(events),
      snapshot: this.snapshot()
    });
  }

  close() {
    if (this.#closed) return;
    this.#closed = true;
    this.#queue.close();
    this.#flying.clear();
  }
}

// Một kịch bản có cả cooldown, pause, lặp và hủy.
const game = new Station();
const trace = [];
function play(action) {
  const result = game.step(action);
  trace.push({
    tick: result.snapshot.tick,
    events: result.events.map(e => e.type).join(", ") || "-",
    stock: result.snapshot.stock,
    score: result.snapshot.score,
    cooldown: result.snapshot.cooldown
  });
  return result;
}

play({ type: "SEND" });                         // tick 1
assert.equal(play({ type: "SEND" }).events[0].reason, "cooldown");
game.setPaused(true);
assert.equal(play({ type: "SEND" }).processed, false); // vẫn tick 2
game.setPaused(false);
assert.equal(play().snapshot.score, 1);         // tick 3: kiện 1 đến
play({ type: "SEND" });                         // tick 4: cấp rồi gửi
play({ type: "CANCEL", id: 2 });                // tick 5: còn kịp
assert.equal(play().snapshot.score, 1);         // tick 6: không cộng kiện 2
play({ type: "SEND" });                         // tick 7: đúng hạn cooldown
play();                                        // tick 8: cấp vật tư
assert.equal(play().snapshot.score, 2);         // tick 9: kiện 3 đến
game.close();
assert.equal(game.step({ type: "SEND" }).processed, false);
assert.equal(game.snapshot().timers, 0);

// Đến đúng tick 3 mới hủy thì đã quá muộn theo thứ tự timer -> lệnh.
const lateCancel = new Station();
lateCancel.step({ type: "SEND" });
lateCancel.step();
const late = lateCancel.step({ type: "CANCEL", id: 1 });
assert.deepEqual(late.events.map(e => e.type), ["Delivered", "Rejected"]);
assert.equal(late.snapshot.score, 1);

// Thử độc lập lịch trễ, bỏ nhịp và giới hạn rút.
const queue = new TickQueue();
queue.after("A", 1);
queue.after("B", 1);
const pulse = queue.after("Pulse", 2, { every: 2 });
const first = queue.drainAt(5, 2);
assert.deepEqual(first.events.map(e => e.kind), ["A", "B"]);
assert.equal(first.deferred, 1);
const second = queue.drainAt(6);
assert.equal(second.events[0].due, 2);
assert.equal(second.events[0].skipped, 2);
assert.equal(queue.drainAt(7).events.length, 0);
assert.equal(queue.drainAt(8).events[0].due, 8);
assert.equal(queue.cancel(pulse), true);
assert.equal(queue.cancel(pulse), false);
assert.equal(new TickQueue().cancel(pulse), false);
queue.close();
assert.throws(() => queue.after("old", 1));

console.table(trace);
console.log("PASS: timer, cooldown, pause, cancellation and late policy");
```

### 5.2. Dấu vết cần giải thích được

| Tick | Sự kiện chính | Vật tư sau bước | Điểm | Mốc gửi tiếp |
| --- | --- | ---: | ---: | ---: |
| 1 | Gửi kiện 1, hẹn đến 3 | 1 | 0 | 4 |
| 2 | Gửi bị từ chối do cooldown | 1 | 0 | 4 |
| 2, đang pause | Lệnh bị bỏ qua; không tiến tick | 1 | 0 | 4 |
| 3 | Kiện 1 đến | 1 | 1 | 4 |
| 4 | Cấp vật tư, rồi gửi kiện 2 | 1 | 1 | 7 |
| 5 | Hủy kiện 2, không hoàn phí | 1 | 1 | 7 |
| 6 | Không có kiện 2 đến | 1 | 1 | 7 |
| 7 | Gửi kiện 3 | 0 | 1 | 10 |
| 8 | Cấp vật tư | 1 | 1 | 10 |
| 9 | Kiện 3 đến | 1 | 2 | 10 |

Tại tick 4, vật tư trước pha timer là 1, được cấp thành 2 rồi gửi giảm còn 1. Cooldown còn lại ở tick 9 là một tick, dù phiên sắp bị đóng. Đóng phiên không cần làm đẹp mọi trường thành 0; nó phải bảo đảm không còn công việc có thể thay đổi luật.

### 5.3. Vì sao chia như vậy?

1. **Cooldown không có cờ mở khóa.** `readyAt` được suy thành thời gian còn lại; một timer trình bày bị mất không làm luật sai.
2. **Hàng đợi chỉ xuất dữ liệu.** Không gọi callback tùy ý trong lúc sửa `Map`; không có callback lồng thêm job cùng tick làm vòng rút chạy vô hạn. `after` luôn yêu cầu ít nhất một tick chờ.
3. **Job và kiện có danh tính riêng.** Sự kiện đến nơi phải khớp timer đang gắn với kiện. Một ID không còn nằm trong `#flying` không được cấp điểm.
4. **Thứ tự được nhìn thấy trong trace.** Cấp vật tư và đến nơi được áp dụng trước lệnh, nên ca biên không phụ thuộc thứ tự đăng ký callback của engine.
5. **Mốc lặp giữ pha.** Sự kiện bị trễ không biến thành một chuỗi cấp dồn không giới hạn; hàng đợi báo số nhịp bỏ và số job đang nợ.
6. **Không dùng thời gian thật trong kiểm thử.** Có thể kiểm tra tick 1, 2, 3 ngay lập tức và lặp lại cùng kết quả.

Một nhánh biên quan trọng là hủy ở đúng tick đến nơi. Mẫu không cố tìm và xóa lại sự kiện đã áp dụng để chiều theo lệnh hủy muộn. Nó trả lý do `not-in-flight`. Nếu cần “hủy thắng tại cùng tick”, phải đổi thứ tự pha và các ca hồi quy tương ứng.

## 6. Tích hợp vào vòng lặp, engine và vòng đời

### 6.1. Một nơi cấp thời gian cho một hàng đợi

Vòng mô phỏng gọi `Station.step` đúng một lần cho mỗi tick được chấp nhận. Renderer có thể chạy nhiều hoặc ít lần hơn; nó chỉ đọc `snapshot.cooldown`. Không gọi `step` từ cả callback vật lý lẫn callback vẽ, vì khi đó thời gian gameplay bị tiến hai lần.

Nếu một frame phải bù nhiều tick, lệnh cạnh nhấn cần được phân phối theo chính sách input. Không nhân bản cùng một sự kiện nhấn thành một lệnh mới cho mọi tick bù, trừ khi game thiết kế tự lặp như vậy. Một nút đang giữ, một lần nhấn và một yêu cầu đã xác nhận là ba dữ kiện khác nhau.

Đối với `TickQueue`, API cho phép nhảy `drainAt` để kiểm tra sự kiện trễ. `Station` thì cố ý chỉ tiến từng tick. Đừng thay `step` bằng cách gán tick 1 thành 100 rồi mong mọi luật trung gian tự được mô phỏng. Chính sách scheduler không mô phỏng thay vật lý, tương tác và điều kiện nhiệm vụ của 99 tick bị bỏ.

### 6.2. Không trộn nguồn thời gian khi chuyển sang engine

Trong Godot 4.4, `Timer` có lựa chọn pha xử lý, một lần/lặp, pause và ảnh hưởng time scale. Khi dùng một node Timer, cần kiểm tra cả cấu hình đó lẫn scope của node; không chỉ nối signal rồi coi yêu cầu đã xong. [Godot 4.4 — Timer](https://docs.godotengine.org/en/4.4/classes/class_timer.html)

Trong Unity 6.0, `WaitForSeconds` dùng thời gian đã scale và tiếp tục ở một frame phù hợp sau khi khoảng chờ đã qua, không phải một bộ thực thi tại từng mốc tuyệt đối chính xác. Khi coroutine chỉ đóng vai trò nhắc trình bày, không để nó trở thành nguồn duy nhất của quyền dùng kỹ năng. [Unity 6.0 — WaitForSeconds](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/waitforseconds)

Mô hình tick của bài không tuyên bố thay thế các công cụ sẵn có. Với một thông báo UI đơn giản, timer của engine có thể đủ. Chỉ thêm scheduler riêng khi hợp đồng về thứ tự, tái lập hoặc khối lượng công việc thật sự đòi hỏi.

### 6.3. Hủy việc đang chờ khác với thu hồi kết quả đã ra

Hủy handle chỉ loại công việc chưa được rút khỏi lịch. Nếu kết quả đã nằm trong một batch gửi sang hệ thống khác, phải còn hàng rào ở nơi áp dụng: phiên hiện tại, thế hệ đối tượng, trạng thái nghiệp vụ và ID kết quả.

Mẫu giữ toàn bộ pha timer trong một bước đồng bộ nên không có khoảng chờ giữa rút và áp dụng cho bên ngoài chèn lệnh. Khi tách sang worker, mạng hoặc hệ thống bất đồng bộ, cần gửi kèm danh tính phiên và kiểm tra lại lúc nhận. Dừng một coroutine không xóa mọi callback hoặc yêu cầu I/O do nó đã khởi động.

Đóng scene cần thu hồi timer thuộc scene ấy. Timer thuộc phiên có thể được phép sống qua việc chuyển scene nhưng không qua lần chơi lại. Không dùng một lịch toàn cục giữ closure trỏ tới nhân vật cũ chỉ vì tiện gọi.

### 6.4. Lưu và khôi phục thời hạn theo đúng ý nghĩa

- Cooldown chỉ chạy khi game mở: có thể lưu số tick còn lại cùng cấu hình/tần số tick và khôi phục vào đồng hồ phiên mới.
- Sự kiện phải tiếp tục qua thời gian ngoại tuyến: cần định nghĩa mốc lịch và nguồn thời gian đủ thẩm quyền, cùng cách xử lý người dùng đổi giờ.
- Job lặp: lưu cả pha hoặc mốc kế tiếp, không chỉ chu kỳ, nếu cần giữ nhịp.
- Không lưu một closure như “việc cần chạy sau”; lưu loại công việc, danh tính đích và dữ liệu đủ kiểm tra.

Mẫu không cung cấp save/load hoặc giao thức mạng. Các lựa chọn trên là câu hỏi thiết kế cần được giải trước khi thêm chúng, không phải chứng cứ rằng ví dụ đã xử lý quyền ngoại tuyến.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Mỗi frame trừ 1 khỏi cooldown được ghi là giây | Máy có FPS cao hồi nhanh hơn | Dùng cùng đơn vị với đồng hồ, hoặc mốc tick nguyên rõ ràng |
| Chỉ nhận hết hạn khi `remaining === 0` | Bước thời gian vượt qua 0 làm timer không nổ | Đối chiếu mốc `now >= due`, hoặc phát hiện đi qua ngưỡng đúng một lần |
| Lệnh đang cooldown cũng đặt lại mốc | Spam nút khiến khóa kéo dài ngoài dự kiến | Chỉ checkpoint cooldown sau khi hành động được luật chấp nhận |
| Lặp bằng `next = now + P` nhưng gọi là giữ nhịp gốc | Mỗi lần trễ đẩy cả lịch tương lai | Chọn fixed-delay hoặc giữ pha một cách có chủ đích, lưu đúng mốc |
| Khi trở lại sau pause chạy mọi timer thực đã chờ | Vật tư/điểm được dồn ngoài luật pause | Chọn miền thời gian và chính sách bù, bỏ hoặc đối soát trước |
| Hủy hình ảnh là đủ hủy giao dịch | Callback vẫn cấp điểm cho đối tượng không còn dùng | Hủy job và kiểm tra ID/trạng thái ở nơi áp dụng kết quả |
| Hiển thị còn 0 giây rồi cho nút tự sửa `isReady` | UI và mô phỏng có hai nguồn sự thật | Chỉ gửi ý định; quyền hành động do mốc chuẩn quyết định |
| Dùng `while` bù nhịp mà không có ngân sách | Frame chậm kéo theo nhiều việc hơn, tiếp tục chậm | Đặt giới hạn, ghi phần nợ, chọn chính sách gameplay trước khi bỏ nhịp |

## Bài thực hành

### Bài 1. Đối soát cooldown và biên hủy

Dùng đúng mã `Station`, bắt đầu phiên mới. Thực hiện lần lượt: `SEND`, `WAIT`, `CANCEL id=1`, `SEND`, `WAIT`, `WAIT`, `SEND`. Không pause và không đóng phiên. Lập bảng tick 1–7 gồm sự kiện, vật tư, điểm, danh sách kiện đang vận chuyển và `readyAt`. Giải thích vì sao lệnh hủy ở tick 3 và lệnh gửi ở tick 4 có kết quả khác nhau dù đều đúng một mốc đến hạn.

### Bài 2. Bỏ nhịp không phải cộng dồn

Tạo một `TickQueue`. Lập `Pulse` sau hai tick, lặp mỗi ba tick. Không rút ở các tick trung gian; gọi lần lượt `drainAt(11)`, `drainAt(13)`, `drainAt(14)`. Mỗi lần có budget mặc định. Viết các trường `due`, `observed`, `skipped` của sự kiện được phát và mốc kế tiếp sau lần xử lý. Nếu đổi chính sách thành bù từng nhịp, cần có những sự kiện danh nghĩa nào ở lần rút đầu? Không sửa mã trước khi tính kết quả.

### Bài 3. Chọn đồng hồ và dữ liệu lưu

Một game đơn có ba yêu cầu độc lập:

1. Kỹ năng chờ năm giây game; pause và chạy chậm phải tác động tới nó.
2. Hộp “đã lưu” ẩn sau hai giây thực khi menu vẫn mở, nhưng không cấp hoặc đổi vật phẩm.
3. Một sự kiện trực tuyến đóng nhận lượt vào một mốc lịch do máy chủ công bố, kể cả người chơi thoát game.

Đề xuất đồng hồ, trường dữ liệu chuẩn, điều kiện hết hạn, chủ sở hữu và hành vi khi đóng scene cho từng yêu cầu. Nêu một ca thử giúp phát hiện việc chọn nhầm đồng hồ. Không dùng dữ liệu của yêu cầu này để suy quyền của yêu cầu khác.

### Bài 4. Batch đã rút, scope đã đóng và ID được dùng lại

Một ứng dụng chuyển từ scene A sang B, mỗi scene sở hữu một `TickQueue` capacity 4. Tick mỗi scene bắt đầu từ 0. Envelope gửi tới nơi áp dụng mang thêm `scope` do ứng dụng cấp, không dùng lại khi kết quả cũ còn có thể đến.

1. A có `scope=10`. Theo đúng thứ tự, lập `delivered` cho kiện 71 sau hai tick và giữ handle `hA`; lập `delivered` cho kiện 72 sau hai tick; rồi lập `Pulse` sau một tick, lặp mỗi hai tick.
2. Gọi `drainAt(3, 2)` của A. Gói batch vào `{ scope: 10, events }` nhưng chưa áp dụng gameplay.
3. Đóng A. B mới có `scope=11`, điểm 0 và tập kiện đang vận chuyển chỉ gồm 71. Trong B, lập `delivered` cho kiện 71 sau hai tick, giữ `hB`.
4. Gọi `queueB.cancel(hA)`, rồi `queueB.drainAt(2)`, gói batch mới với scope 11.
5. Nơi nhận lần lượt nhận batch A, batch B, rồi đúng batch B thêm một lần. Chỉ delivery của scope hiện tại, chưa áp dụng và còn khớp kiện đang vận chuyển mới cộng một điểm. Pulse không cộng điểm.

Lập bảng `id/kind/key/due/observed/skipped` của hai batch; ghi số job còn lại và `deferred` sau lần rút A, kết quả hủy bằng `hA`, điểm sau từng lần nhận. Viết mã hoặc giả mã bảo vệ scope và tính một lần. Nêu ít nhất bốn ca hồi quy về nợ lịch, đóng scope, ID trùng hoặc phát lại. Không ghép hai đồng hồ cục bộ thành một timeline.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Tại tick 3, timer được xử lý trước lệnh nên kiện 1 đã đến và không còn trong `#flying`.

| Tick | Sự kiện | Vật tư | Điểm | Đang vận chuyển | `readyAt` |
| --- | --- | ---: | ---: | --- | ---: |
| 1 | `Sent(1)` | 1 | 0 | `[1]` | 4 |
| 2 | Không có | 1 | 0 | `[1]` | 4 |
| 3 | `Delivered(1)`, rồi từ chối hủy | 1 | 1 | `[]` | 4 |
| 4 | `Supplied`, `Sent(2)` | 1 | 1 | `[2]` | 7 |
| 5 | Không có | 1 | 1 | `[2]` | 7 |
| 6 | `Delivered(2)` | 1 | 2 | `[]` | 7 |
| 7 | `Sent(3)` | 0 | 2 | `[3]` | 10 |

Hủy tại tick 3 không lấy lại một kết quả đã chốt ở pha timer. Gửi tại tick 4 được phép vì `now >= readyAt`; vật tư đã được cấp trước khi xét lệnh. Hai kết quả đến từ hai hợp đồng khác nhau, không mâu thuẫn.

**Bài 2.** Các mốc danh nghĩa là 2, 5, 8, 11, 14. Ở lần đầu, `due=2`, `observed=11`, `skipped=3`: các mốc 5, 8 và 11 bị bỏ theo chính sách chỉ áp dụng một lần cho job đang quá hạn; mốc tiếp là 14. Lần rút tại 13 không có sự kiện, mốc vẫn 14. Tại 14 phát `due=14`, `observed=14`, `skipped=0`, mốc tiếp là 17. Chính sách bù từng nhịp sẽ cần bốn lần danh nghĩa 2, 5, 8, 11 trong lần rút đầu; ngân sách bù và thứ tự với các luật khác vẫn phải được chốt.

Lưu ý mốc đúng bằng `now` cũng là một nhịp đã lỡ nếu nó không phải job danh nghĩa đang được áp dụng trong lần xử lý gộp muộn ấy. Mẫu không tuyên bố “cấp vật tư cho mốc mới nhất”: nó báo lần đang được xử lý có `due=2` và công khai ba lần bị bỏ.

**Bài 3.** Một phương án nhất quán:

| Yêu cầu | Đồng hồ và dữ liệu | Hết hạn | Sở hữu và đóng scene | Ca thử phân biệt |
| --- | --- | --- | --- | --- |
| Kỹ năng | Thời gian game hoặc tick quy đổi; `readyAt` | `gameNow >= readyAt` | Thuộc nhân vật/phiên; chuyển scene có thể giữ nếu luật yêu cầu | Dùng rồi pause lâu: khi resume thời gian còn lại không tự giảm; chạy chậm làm thời gian thực để hồi dài hơn |
| “Đã lưu” | Đồng hồ đơn điệu không scale; mốc ẩn cục bộ | `uiNow >= hideAt` | Thuộc UI; hủy lịch khi UI bị hủy | Pause gameplay vẫn ẩn được; callback muộn sau đóng không sửa UI mới |
| Sự kiện trực tuyến | Mốc lịch và quyết định của máy chủ | Theo chính sách server tại mốc chốt | Thuộc dịch vụ/phiên trực tuyến, không thuộc scene cục bộ | Đổi giờ máy khách không kéo dài quyền; reconnect phải hỏi trạng thái có thẩm quyền |

Không lưu giá trị đồng hồ đơn điệu của máy cũ như một timestamp lịch dùng chung. Không dùng nhãn “còn một giây” của UI để cho phép máy khách gửi một lượt mà server đã đóng nhận.

**Bài 4.** ID trong A lần lượt là 1, 2, 3, nhưng lịch rút theo `due` rồi `id` nên Pulse đến hạn trước hai kiện.

| Batch | `id` | `kind` | `key` | `due` | `observed` | `skipped` |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| A, scope 10 | 3 | `Pulse` | 0 | 1 | 3 | 1 |
| A, scope 10 | 1 | `delivered` | 71 | 2 | 3 | 0 |
| B, scope 11 | 1 | `delivered` | 71 | 2 | 2 | 0 |

Sau lần rút A, Pulse được hẹn lại ở 5, còn kiện 72 có ID 2 vẫn quá hạn ở 2. Vì vậy `size=2` nhưng `deferred=1`; không tính Pulse chưa đến hạn vào nợ. Đóng A xóa hai job còn trong lịch, không xóa mảng batch đã gửi ra. B được dùng lại ID 1, nhưng `queueB.cancel(hA)` trả `false` vì dấu sở hữu khác. Số ID bằng nhau không chứng minh hai handle có cùng quyền.

| Lần nhận | Quyết định | Điểm B | Kiện B còn vận chuyển |
| --- | --- | ---: | --- |
| Batch A | Bỏ cả envelope có scope 10 hết hiệu lực | 0 | `{71}` |
| Batch B lần đầu | Nhận delivery, ghi dấu và bỏ kiện 71 | 1 | `{}` |
| Batch B lần hai | Bỏ vì đã áp dụng; kiện cũng không còn | 1 | `{}` |

Một hàm áp dụng đồng bộ cho envelope nội bộ đã kiểm tra hình dạng có thể là:

```javascript
function applyEnvelope(current, envelope) {
  if (envelope.scope !== current.scope) return 0;
  let accepted = 0;
  for (const event of envelope.events) {
    if (event.kind !== "delivered") continue;
    const eventKey = envelope.scope + ":" + event.id;
    if (current.applied.has(eventKey)) continue;
    if (!current.inFlight.has(event.key)) continue;
    current.inFlight.delete(event.key);
    current.applied.add(eventKey);
    current.score += 1;
    accepted += 1;
  }
  return accepted;
}
```

Ở đây `current` của B chứa `scope: 11`, `score: 0`, `inFlight: new Set([71])` và `applied: new Set()`. Không có `await` hay callback bên ngoài giữa kiểm tra và thay đổi dữ liệu. Với lưu bền, nhiều luồng hoặc server, các thao tác đó phải có cơ chế nguyên khối tương ứng; vòng lặp trên không tự cung cấp giao dịch mạng.

Khóa `(scope, id)` chỉ dùng cho delivery **một lần** của bài. Không dùng nguyên khóa ấy cho mọi kỳ của job lặp, vì Pulse giữ cùng ID qua các kỳ hợp lệ. Danh tính một lần phát cần thêm `due` hoặc số thứ tự kỳ theo hợp đồng; không dùng thời điểm callback đến để tạo quyền mới.

Ca hồi quy tối thiểu:

- Rút batch A rồi đóng A: hàng đợi rỗng, nhưng nơi nhận vẫn phải chặn delivery cũ đã nằm trong batch.
- A và B cùng timer ID 1, kiện 71: handle A không hủy được B và envelope A không hoàn tất kiện B.
- Gửi lại batch B nhiều lần: chỉ có một điểm, không dựa vào việc nút đã tắt.
- Budget 2 của A: kiện 72 còn nợ; Pulse giữ pha ở 5, `deferred` không bằng tổng số job.
- Delivery scope B nhưng đích không còn vận chuyển: không cấp điểm hoặc tạo lại kiện chỉ vì ID sự kiện hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cooldown có thể không cần timer báo “đã sẵn sàng”?
2. UI làm tròn thời gian còn lại thành 0 nhưng mốc chuẩn chưa đến: có nên cho dùng hành động không? Vì sao?
3. Fixed-delay và lặp giữ pha khác nhau ở dữ kiện nào khi xử lý trễ?
4. Vì sao giới hạn số sự kiện mỗi lần rút không tương đương giới hạn thời gian CPU?
5. Hủy lịch có đủ ngăn kết quả đã rút hoặc đã gửi đi không? Cần thêm điều kiện gì tại nơi áp dụng?
6. Vì sao khóa khử trùng `(scope, jobId)` có thể làm mất lần phát hợp lệ của job lặp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Luật lưu `readyAt` rồi kiểm tra `now >= readyAt` khi nhận lệnh; trạng thái sẵn sàng suy từ mốc. Timer chỉ cần nếu còn việc phải chủ động thực hiện lúc hết hạn; tắt âm báo hoặc hủy animation không được thay quyền dùng kỹ năng.
2. Không, nếu luật vẫn quy định chưa đến hạn. Nhãn đã làm tròn là phép trình bày mất độ chính xác; để UI quyết định tạo hai nguồn sự thật. Có thể đổi cách làm tròn hoặc hiện “sắp sẵn sàng”, không âm thầm đổi điều kiện chuẩn.
3. Fixed-delay đặt lần sau từ `now` đã xử lý, giữ pha đặt trên lưới bắt nguồn từ `due` và chu kỳ. Các lần trễ làm fixed-delay trôi; giữ pha còn phải công bố cách bù, bỏ hoặc gộp những mốc đã lỡ.
4. Các sự kiện có chi phí khác nhau. Budget 32 chỉ chặn số job được chọn, không bảo đảm một số mili giây CPU; phải đo chi phí, giữ công việc hữu hạn và chọn cách xử lý nợ/chia nhỏ phù hợp.
5. Không. Hủy lấy việc còn trong lịch ra, không thu hồi envelope đã tồn tại. Nơi nhận kiểm tra scope/phiên, danh tính đích và điều kiện nghiệp vụ; gửi lại còn cần dấu đã áp dụng hoặc trạng thái ngăn cấp trùng.
6. Job một lần chỉ có một kết quả cho ID trong scope, nhưng job lặp giữ ID qua nhiều kỳ. Khóa ấy bỏ nhầm cả các kỳ sau; thêm mốc danh nghĩa hoặc số kỳ theo chính sách, không lấy thời điểm callback đến làm danh tính quyền.

</details>

## Checklist nghiệm thu timer và cooldown

- [ ] Mỗi trường thời gian ghi rõ đồng hồ, đơn vị và phạm vi sở hữu.
- [ ] Cooldown có một nguồn chuẩn; UI không mở quyền từ giá trị làm tròn.
- [ ] Kiểm tra ngay trước, đúng và ngay sau hạn theo quy tắc biên công bố.
- [ ] Timer–lệnh cùng tick tạo đúng kết quả khi gửi/hủy sát hạn.
- [ ] Lệnh bị từ chối không đổi chi phí hoặc đẩy cooldown ngoài chủ đích.
- [ ] Pause, time scale và trở lại ứng dụng không dùng nhầm đồng hồ hoặc tự bù thời gian.
- [ ] Job lặp công bố chính sách giữ pha/bỏ/bù/gộp và báo số nhịp bỏ.
- [ ] Budget rút giữ được job chưa xử lý và báo đúng nợ, không xóa âm thầm.
- [ ] Handle cũ không hủy job mới; nơi áp dụng chặn kết quả cũ/trùng.
- [ ] Đóng scope xóa việc thuộc nó; thử cả batch đã rút và gọi đóng lặp.
- [ ] Phép thử dùng thời gian giả lập; kết luận không vượt sang engine/I/O chưa kiểm chứng.

## Ghi nhớ khi thiết kế một hành vi theo thời gian

Một hợp đồng thời gian đủ rõ nên trả lời được: đồng hồ nào, đơn vị nào, bắt đầu khi nào, biên bằng nhau xử lý ra sao, ai được áp dụng kết quả, thứ tự trong tick, khi trễ có bù không và khi đóng scope còn việc gì sống tiếp.

Với cooldown, ưu tiên mốc chuẩn rồi suy ra khả năng sử dụng và thời gian hiển thị. Với timer, giữ danh tính công việc và kiểm tra lại điều kiện nghiệp vụ. Với sự kiện lặp, đừng để một vòng `while` hoặc API mặc định âm thầm chọn thay ý nghĩa của những nhịp bị lỡ.

## Tài liệu tham khảo

- [Node.js — Timers](https://nodejs.org/api/timers.html): tra lịch callback, giới hạn về thời điểm thực thi và handle hủy; mô hình tick trong bài là mã riêng, không phải hành vi được cam kết bởi `setTimeout`.
- [MDN — Window.setTimeout()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout): tra callback trễ, tab nền và việc đặt lịch không đồng nghĩa chạy ngay; dùng khi tích hợp nguyên mẫu vào trình duyệt.
- [Godot Engine 4.4 — Timer](https://docs.godotengine.org/en/4.4/classes/class_timer.html): đối chiếu one-shot/lặp, pha xử lý, pause, time scale và vòng đời node trong phiên bản đã chỉ rõ.
- [Unity 6.0 — WaitForSeconds](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/waitforseconds): đối chiếu thời gian đã scale và thời điểm coroutine tiếp tục; không dùng nó như lời hứa thực thi ở một tick danh nghĩa chính xác.
