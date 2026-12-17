# Quản lý bộ sưu tập thực thể và vòng đời đối tượng

> Quản lý thực thể không chỉ là thêm và xóa phần tử: cần xác định ai sở hữu đối tượng, khi nào nó được phép hành động và lúc nào các tài nguyên liên quan được thu hồi. Nguyên tắc cốt lõi là tách quyết định ngừng tham gia khỏi thay đổi cấu trúc bộ sưu tập, đồng thời không dùng vị trí lưu trữ như danh tính của một thực thể.

## Mục tiêu học tập

- Chọn mảng, tập hợp hoặc bảng tra theo thao tác mà hệ thống game thực sự cần.
- Phân biệt danh tính, chỉ số lưu trữ, trạng thái hoạt động và quyền sở hữu của một đối tượng.
- Thiết kế thời điểm thêm, ngừng hoạt động và loại bỏ thực thể mà không bỏ sót hoặc cập nhật hai lần.
- Xử lý yêu cầu xóa trùng, hủy trước khi kích hoạt và tham chiếu thuộc một thế giới khác.
- Kiểm chứng việc thu hồi đăng ký sự kiện, tài nguyên riêng và đối tượng chờ tạo khi kết thúc một màn.

Một nguyên mẫu nhỏ có thể chỉ có nhân vật, vài vật phẩm và hiệu ứng. Tuy vậy, lỗi vòng đời đã xuất hiện ngay khi một vật phẩm tự biến mất trong lúc hệ thống đang duyệt danh sách, hoặc khi callback của màn cũ vẫn giữ đối tượng sau khi người chơi chọn chơi lại. Bài này xây một bộ quản lý tối giản, độc lập engine, để làm rõ các hợp đồng đó. Đây không phải yêu cầu thay thế cơ chế scene hay entity sẵn có trong engine.

## 1. Bộ sưu tập cần trả lời câu hỏi nào?

### Một đối tượng có thể xuất hiện trong nhiều tập nhưng chỉ có một nơi quyết định vòng đời

Giả sử màn chơi có ba thực thể:

| Danh tính | Vai trò | Các nơi có thể biết đến nó |
| --- | --- | --- |
| `E101` | Người giao hàng | Bộ quản lý thực thể, hệ điều khiển, camera |
| `E102` | Kiện hàng | Bộ quản lý thực thể, tập vật phẩm nhặt được, chỉ mục không gian |
| `E103` | Tia sáng thông báo | Bộ quản lý thực thể, bộ dựng hình |

Những tập ở cột cuối không nhất thiết đều **sở hữu** đối tượng. Camera có thể theo dõi `E101`, nhưng không vì thế mà được tự giải phóng nhân vật khi đổi góc nhìn. Chỉ mục không gian cần bỏ `E102` khi nó ngừng tham gia va chạm; nó không được tự quyết định cấp thưởng hay kết thúc vòng đời nghiệp vụ của kiện hàng.

Một thiết kế dễ kiểm soát cho nguyên mẫu là:

- **World hoặc scene gameplay** sở hữu danh sách thực thể và chốt trạng thái vòng đời.
- **Các hệ thống** mượn danh tính để tìm hoặc yêu cầu tác động, không giữ quyền xóa vật lý tùy ý.
- **Đối tượng trình bày** thể hiện trạng thái hoặc sự kiện đã được xác nhận.
- **Bộ quản lý tài nguyên dùng chung** sở hữu tài nguyên có thể được nhiều thực thể sử dụng.

Quyền sở hữu ở đây là trách nhiệm kiến trúc: nơi nào phải bảo đảm đối tượng được thu hồi đúng một lần và không còn hoạt động sau khi màn kết thúc. Nó không đồng nghĩa với một trường tên `owner` trong mọi engine. Đặc biệt, không suy ra ý nghĩa quản lý bộ nhớ từ một thuộc tính có cùng tên trong API khác.

### Chọn cấu trúc theo thao tác, không theo thói quen

| Cấu trúc | Hợp khi cần | Điều phải chú ý |
| --- | --- | --- |
| Mảng/danh sách tuần tự | Duyệt nhiều phần tử liên tục; lưu thứ tự xác định | Xóa giữa mảng có thể dịch phần tử; chỉ số không bền vững |
| `Map` hoặc bảng băm theo ID | Tìm, cập nhật và loại bỏ theo danh tính | Không tự cung cấp quy tắc vòng đời hoặc thứ tự gameplay |
| `Set` | Biểu diễn thành viên duy nhất; gom yêu cầu xóa trùng | Không thay thế kho dữ liệu đầy đủ; phải làm rõ tập đang chứa ID hay đối tượng |
| Mảng đặc kết hợp bảng ID → vị trí | Duyệt liên tục nhưng vẫn tra theo ID | Phải cập nhật bảng vị trí khi di chuyển phần tử; đổi chỗ để xóa có thể đổi thứ tự |
| Chỉ mục không gian | Tìm ứng viên gần nhau | Là dữ liệu dẫn xuất; phải loại thực thể không còn hợp lệ và giữ đồng bộ với nguồn chuẩn |

Trong JavaScript, `Map` lưu cặp khóa–giá trị và có thứ tự duyệt theo lần thêm khóa. Đó là đặc điểm của cấu trúc, không phải bảo đảm rằng thứ tự ấy phù hợp với luật chơi. [MDN — Map](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map).

Với quy mô nhỏ, một `Map` nguồn chuẩn và một danh sách yêu cầu thay đổi thường đủ dễ đọc. Không cần duy trì đồng thời năm tập đối tượng chỉ để có vẻ giống một engine lớn. Mỗi tập dẫn xuất thêm vào đều cần trả lời được: được cập nhật ở đâu, khi nào và khôi phục thế nào nếu lệch nguồn chuẩn?

### Một lỗi xóa khi duyệt rất nhỏ nhưng dễ lan rộng

Với mảng `[A, B, C]`, vòng `for` đang ở chỉ số 0 và xóa `A` bằng `splice(0, 1)`. Mảng trở thành `[B, C]`; sau đó chỉ số tăng lên 1, trỏ tới `C`. `B` bị bỏ qua. Đây là lỗi do thuật toán duyệt kết hợp với cách xóa, không phải vì mọi kiểu xóa trong mọi ngôn ngữ đều bị cấm.

Có nhiều cách hợp lệ: duyệt ngược, bù chỉ số, dùng phép lọc tạo mảng mới, dùng cơ chế iterator phù hợp, hoặc hoãn thay đổi cấu trúc. Lựa chọn phải khớp hợp đồng của hệ thống. Bài này chọn **ghi nhận ý định trong bước mô phỏng, thay đổi cấu trúc tại ranh giới đã định** vì dễ giải thích thêm các trường hợp một thực thể sinh hoặc loại bỏ thực thể khác.

## 2. Danh tính bền vững không phải vị trí trong bộ nhớ

### Chỉ số là chỗ đang đứng, không phải tên của người đang đứng đó

Nếu mục tiêu của camera là `entities[2]`, việc xóa phần tử đầu mảng có thể làm camera quay sang thực thể khác. Lưu trực tiếp tham chiếu đối tượng tránh được lỗi dịch chỉ số, nhưng chưa trả lời được đối tượng ấy có còn thuộc màn hiện tại, đang chờ thu hồi hay đã được đưa về pool hay không.

Hãy tách ba câu hỏi:

1. **Đang nói tới thực thể nào?** Dùng một ID hoặc handle ổn định trong phạm vi đã chọn.
2. **Dữ liệu hiện được lưu ở đâu?** Là chi tiết của kho quản lý, có thể thay đổi.
3. **Thực thể có còn được phép tham gia thao tác này không?** Kiểm tra trạng thái qua nơi có thẩm quyền.

`Handle` trong bài là một thẻ nhận diện nhỏ. Người giữ thẻ phải nhờ `World` xác minh; không dùng thẻ như một đối tượng có thể tiếp tục gọi phương thức sau khi đã rời thế giới.

### Tái sử dụng ID tạo thêm một loại tham chiếu cũ

Ví dụ một kho dùng slot 12:

| Thời điểm | Nội dung slot 12 | Tham chiếu cũ chỉ giữ `12` sẽ gặp gì? |
| --- | --- | --- |
| Bước 1 | Kiện hàng A | Đúng A |
| Bước 2 | A đã bị thu hồi | Không còn đối tượng |
| Bước 3 | Kiện hàng B dùng lại slot | Có thể nhầm B là A |

Một cách giải quyết là handle gồm `(slot, generation)`. Mỗi lần tái sử dụng slot, thế hệ thay đổi; cả hai thành phần phải khớp trước khi lấy dữ liệu. Khi dùng bộ đếm hữu hạn, vẫn phải có chính sách cho việc tràn hoặc quay vòng, không coi phép tăng generation là lời giải vô hạn.

Nguyên mẫu ở dưới chọn phương án đơn giản hơn: ID tăng dần, không tái sử dụng trong cùng `World`, và thẻ chứa dấu nhận diện riêng của `World`. Bộ đếm chỉ cấp phát khi còn nằm trong miền số nguyên an toàn. Một thế giới mới có dấu riêng dù ID của nó cũng bắt đầu từ 1.

Thẻ này **chỉ dùng trong tiến trình hiện tại**. Nó không phải ID lưu game, ID mạng hay khóa dữ liệu lâu dài. Khi lưu hoặc đồng bộ, cần định dạng danh tính và ánh xạ riêng. Không tuần tự hóa `Symbol` hay địa chỉ bộ nhớ rồi kỳ vọng phục hồi cùng đối tượng ở lần chạy khác.

### Kiểm tra hợp lệ ở thời điểm sử dụng

Một callback giữ handle tới kiện hàng có thể chạy sau khi kiện hàng đã được thu hồi. Kiểm tra lúc tạo callback chưa đủ. Khi callback chạy, nó cần hỏi lại thế giới hoặc một phiên bản tác vụ còn hợp lệ.

Một quy tắc hữu ích là: **được tìm thấy không đồng nghĩa được phép hành động**. Một thực thể `retiring` có thể còn nằm trong kho để chờ dọn tài nguyên, nhưng không còn là mục tiêu hợp lệ của luật. Hệ thống gameplay nên tra qua API thể hiện rõ điều kiện đó, thay vì truy cập thẳng vào mọi record có trong bảng.

## 3. Vòng đời là hợp đồng thời gian

### Bốn trạng thái đủ dùng cho ví dụ này

| Trạng thái | Đã có record? | Có được cập nhật? | Ý nghĩa |
| --- | --- | --- | --- |
| `pending` | Có | Không | Đã nhận yêu cầu tạo; chờ lần kích hoạt kế tiếp |
| `active` | Có | Có, nếu tới lượt và chưa bị loại | Đang tham gia mô phỏng |
| `retiring` | Có | Không nhận lượt cập nhật mới | Đã chấp nhận yêu cầu kết thúc; chờ dọn và gỡ |
| Không còn record | Không | Không | Đã gỡ khỏi World; handle không còn phân giải được |

“Ẩn”, “tạm ngừng” và “đã bị tiêu diệt theo luật” là những khái niệm khác nhau. Một nhân vật đứng ngoài camera vẫn có thể chạy mô phỏng. Một đối tượng được tạm ngừng để mở menu chưa chắc cần thu hồi. Một nhân vật đã thua có thể ngừng tham gia va chạm nhưng phần hoạt ảnh kết thúc còn được trình bày bởi một đối tượng riêng.

```mermaid
flowchart TD
    A["Yêu cầu tạo và cấp handle"] --> B["Pending: chưa được cập nhật"]
    B --> C{"Đã có yêu cầu thu hồi?"}
    C -->|Có| F["Retiring: từ chối lượt mới"]
    C -->|Không| D["Kích hoạt ở đầu tick"]
    D --> E["Active: xử lý lượt cập nhật"]
    E -->|Giữ lại| E
    E -->|Yêu cầu kết thúc| F
    F --> G["Ranh giới: gỡ record, dọn tài nguyên"]
    G --> H["Handle không còn phân giải"]
```

### Chốt quy tắc trước khi viết `update`

Ví dụ của bài dùng các quyết định sau:

1. Thực thể được yêu cầu tạo trước tick sẽ trở thành `active` ở đầu tick đó.
2. Thực thể được tạo trong một callback cập nhật phải chờ tick kế tiếp. Nó không chen vào danh sách đang duyệt.
3. `retire(handle)` làm thực thể ngừng nhận **lượt cập nhật mới ngay lập tức**. Thay đổi cấu trúc và cleanup được hoãn tới ranh giới.
4. Nếu A yêu cầu thu hồi B trước lượt của B, B bị bỏ qua ở tick này. Nếu B đã cập nhật rồi, không “hoàn tác” lượt của B.
5. Hàm đang chạy không tự bị ngắt bởi `retire`. Khi tự thu hồi, callback phải `return` nếu không muốn tiếp tục tính phần còn lại.
6. Gọi thu hồi lại cùng một đối tượng không tạo thêm lần cleanup.
7. Khi kết thúc World, cả thực thể `pending` lẫn `active` đều phải được dọn. Không chỉ dọn những gì đã xuất hiện trên màn hình.

Đây là hợp đồng **được chọn cho nguyên mẫu**, không phải quy tắc mặc định của mọi engine. Nó cũng cho thấy thứ tự cập nhật có thể ảnh hưởng luật. Nếu thiết kế yêu cầu hai hành động xảy ra đồng thời, cần bước thu nhận ý định rồi giải quyết chung; việc dùng hàng đợi thu hồi không tự biến vòng cập nhật tuần tự thành đồng thời.

## 4. Sản phẩm mẫu: kho thực thể cho màn “Giao hạt”

### Bối cảnh và kết quả cần quan sát

Màn có một người điều phối A và một kiện B. Ở tick đầu, A quyết định thay kiện B bằng một hạt sáng mới, rồi kết thúc vai trò của mình. Một yêu cầu tạo khác đã bị hủy trước tick. Ta cần chứng minh:

- Yêu cầu bị hủy chưa từng được cập nhật nhưng vẫn dọn phần tài nguyên đã nhận quản lý.
- B không được cập nhật sau khi A đã yêu cầu thu hồi nó.
- Hạt mới không được cập nhật ngay trong tick sinh ra nó.
- Cleanup của từng record chỉ chạy một lần, kể cả có yêu cầu trùng.
- Handle cũ và handle từ World khác không tác động nhầm thực thể mới.

Đây là mô hình quản lý vòng đời có thể chạy bằng Node.js, chưa có renderer, vật lý, âm thanh hay hệ lưu game. Callback `dispose` trong ví dụ ghi dấu vết; khi tích hợp thật, nó là nơi thu hồi những tài nguyên riêng mà hợp đồng giao cho record đó.

### Mã JavaScript tự chứa

Lưu đoạn dưới thành `entity-world.cjs` và chạy `node entity-world.cjs`. Mã dùng `Map`, `Set`, private fields và `AggregateError`; không cài thư viện ngoài. Các hằng và dấu vết đều là dữ liệu tự xây dựng cho bài học.

`update` và `dispose` trong hợp đồng này là callback đồng bộ, không trả `Promise`. Việc tải tài nguyên hoặc chờ mạng cần được thực hiện ngoài lượt cập nhật; khi có kết quả, kiểm tra lại phiên/handle rồi đưa yêu cầu vào bước thích hợp. Không đổi callback thành `async` mà vẫn kỳ vọng `tick` chờ nó hoặc thu được lỗi xảy ra sau `await`.

```javascript
"use strict";
const assert = require("node:assert/strict");

class World {
  #tag = Symbol("world");
  #nextId = 1;
  #records = new Map();
  #births = [];
  #deaths = new Set();
  #phase = "idle";
  #closed = false;

  #writable() {
    if (this.#closed) throw new Error("World đã đóng");
    if (this.#phase === "cleanup") {
      throw new Error("Cleanup không được phát lệnh vòng đời");
    }
  }

  #lookup(handle) {
    if (handle?.world !== this.#tag) return undefined;
    const record = this.#records.get(handle.id);
    return record?.handle === handle ? record : undefined;
  }

  spawn({ label, update, dispose = () => {} }) {
    this.#writable();
    if (typeof label !== "string" || label.length === 0 ||
        typeof update !== "function" || typeof dispose !== "function") {
      throw new TypeError("Đặc tả thực thể không hợp lệ");
    }
    if (!Number.isSafeInteger(this.#nextId)) {
      throw new RangeError("Hết miền ID an toàn");
    }
    const id = this.#nextId++;
    const handle = Object.freeze({ world: this.#tag, id });
    this.#records.set(id, {
      handle, label, update, dispose, state: "pending"
    });
    this.#births.push(id);
    return handle;
  }

  state(handle) {
    return this.#lookup(handle)?.state ?? null;
  }

  isActive(handle) {
    return this.state(handle) === "active";
  }

  retire(handle) {
    this.#writable();
    const record = this.#lookup(handle);
    if (!record || record.state === "retiring") return false;
    record.state = "retiring";
    this.#deaths.add(handle.id);
    return true;
  }

  #removeRetired(errors) {
    const ids = [...this.#deaths];
    this.#deaths.clear();
    const previousPhase = this.#phase;
    this.#phase = "cleanup";
    try {
      for (const id of ids) {
        const record = this.#records.get(id);
        if (!record || record.state !== "retiring") continue;
        this.#records.delete(id);
        try {
          record.dispose();
        } catch (cause) {
          errors.push(new Error(`Cleanup lỗi: ${record.label}`, { cause }));
        }
      }
      this.#births = this.#births.filter(id => this.#records.has(id));
    } finally {
      this.#phase = previousPhase;
    }
  }

  tick(dt) {
    this.#writable();
    if (this.#phase !== "idle") throw new Error("Tick lồng nhau");
    if (!Number.isFinite(dt) || dt < 0) {
      throw new RangeError("dt phải hữu hạn và không âm");
    }
    const errors = [];
    this.#removeRetired(errors);
    const births = this.#births;
    this.#births = [];
    for (const id of births) {
      const record = this.#records.get(id);
      if (record?.state === "pending") record.state = "active";
    }

    const turn = [...this.#records.keys()];
    this.#phase = "updating";
    try {
      for (const id of turn) {
        const record = this.#records.get(id);
        if (record?.state !== "active") continue;
        const context = Object.freeze({
          dt,
          self: record.handle,
          spawn: spec => this.spawn(spec),
          retire: handle => this.retire(handle),
          isActive: handle => this.isActive(handle)
        });
        try {
          record.update(context);
        } catch (cause) {
          errors.push(new Error(`Update lỗi: ${record.label}`, { cause }));
          this.retire(record.handle);
        }
      }
    } finally {
      this.#phase = "idle";
      this.#removeRetired(errors);
    }
    if (errors.length) throw new AggregateError(errors, "Tick có lỗi");
  }

  stats() {
    const counts = { pending: 0, active: 0, retiring: 0 };
    for (const record of this.#records.values()) counts[record.state]++;
    return counts;
  }

  close() {
    if (this.#closed) return false;
    this.#writable();
    if (this.#phase !== "idle") {
      throw new Error("Chỉ đóng World ở ranh giới ngoài tick");
    }
    for (const [id, record] of this.#records) {
      record.state = "retiring";
      this.#deaths.add(id);
    }
    const errors = [];
    this.#removeRetired(errors);
    this.#births = [];
    this.#closed = true;
    if (errors.length) throw new AggregateError(errors, "Đóng World có lỗi");
    return true;
  }
}

const trace = [];
const cleanupCount = new Map();
const cleanup = name => () => {
  cleanupCount.set(name, (cleanupCount.get(name) ?? 0) + 1);
  trace.push(`${name}:dispose`);
};

const world = new World();
let parcel;
let seed;
world.spawn({
  label: "A",
  update(ctx) {
    trace.push("A:update");
    seed = ctx.spawn({
      label: "seed",
      update(inner) {
        trace.push("seed:update");
        inner.retire(inner.self);
        return;
      },
      dispose: cleanup("seed")
    });
    assert.equal(ctx.retire(parcel), true);
    assert.equal(ctx.retire(parcel), false);
    ctx.retire(ctx.self);
    return;
  },
  dispose: cleanup("A")
});
parcel = world.spawn({
  label: "B",
  update() { trace.push("B:update"); },
  dispose: cleanup("B")
});
const cancelled = world.spawn({
  label: "cancelled",
  update() { throw new Error("Không được chạy"); },
  dispose: cleanup("cancelled")
});
assert.equal(world.retire(cancelled), true);

world.tick(1);
assert.deepEqual(trace, [
  "cancelled:dispose", "A:update", "B:dispose", "A:dispose"
]);
assert.equal(world.state(parcel), null);
assert.equal(world.state(seed), "pending");
assert.equal(world.isActive(seed), false);
assert.deepEqual(world.stats(), { pending: 1, active: 0, retiring: 0 });

world.tick(1);
assert.deepEqual(trace.slice(-2), ["seed:update", "seed:dispose"]);
for (const name of ["A", "B", "seed", "cancelled"]) {
  assert.equal(cleanupCount.get(name), 1);
}
assert.equal(world.retire(parcel), false);

const other = new World();
const foreign = other.spawn({ label: "foreign", update() {} });
assert.equal(world.retire(foreign), false);
assert.equal(other.state(foreign), "pending");

let pendingCleaned = 0;
const pending = world.spawn({
  label: "close-before-activation",
  update() { throw new Error("Không được cập nhật"); },
  dispose() { pendingCleaned++; }
});
assert.equal(world.close(), true);
assert.equal(world.close(), false);
assert.equal(world.state(pending), null);
assert.equal(pendingCleaned, 1);
assert.throws(() => world.tick(1), /World đã đóng/);
assert.throws(() => world.spawn({ label: "late", update() {} }));
other.close();

console.log(trace.join(" | "));
console.log("PASS: vòng đời, hoãn tạo, thu hồi và danh tính");
```

Đầu ra dấu vết chính:

```text
cancelled:dispose | A:update | B:dispose | A:dispose | seed:update | seed:dispose
PASS: vòng đời, hoãn tạo, thu hồi và danh tính
```

### Đọc dấu vết theo từng ranh giới

| Mốc | Đối tượng bị hủy trước tick | A | B | Hạt mới |
| --- | --- | --- | --- | --- |
| Trước tick 1 | `retiring` | `pending` | `pending` | Chưa tồn tại |
| Đầu tick 1 | Dọn và gỡ | Kích hoạt | Kích hoạt | Chưa tồn tại |
| Sau lượt A | Không còn | `retiring` | `retiring` | `pending` |
| Đến lượt B | Không còn | Chờ dọn | Bị bỏ qua | Không có trong lượt hiện tại |
| Cuối tick 1 | Không còn | Dọn và gỡ | Dọn và gỡ | Vẫn `pending` |
| Tick 2 | Không còn | Không còn | Không còn | Kích hoạt, cập nhật, tự thu hồi, dọn |

Chỉ nhìn `Map.size` ngay sau khi gọi `retire` có thể gây hiểu nhầm: record còn đó để chờ cleanup. API `isActive` mới trả lời câu hỏi tham gia mô phỏng. Ngược lại, gọi `isActive` với một handle mới tạo trả về `false` không có nghĩa yêu cầu tạo thất bại; nó còn chờ kích hoạt.

### Vì sao chọn thiết kế này?

1. **Nguồn chuẩn nằm trong một `Map`.** Những callback không được nhận map để tự xóa hoặc gán trạng thái vòng đời. Kho kiểm tra cùng một hợp đồng ở mọi lệnh.
2. **Mỗi tick chụp danh sách ID một lần.** Thực thể sinh trong lượt không làm danh sách duyệt dài thêm, cũng không gây chuỗi sinh vô hạn trong chính tick ấy. Bản chụp là nông: trạng thái vẫn được kiểm tra lại trước từng lượt.
3. **Thu hồi logic trước, thu hồi cấu trúc sau.** Đối tượng bị đánh dấu sẽ không nhận lượt mới, nhưng việc gỡ phần tử không làm xô danh sách đang duyệt.
4. **Handle không tái dùng và gắn với World.** Không dùng chỉ số hiện tại; không nhận một handle có cùng số ID nhưng thuộc thế giới khác. So sánh chính đối tượng handle cũng ngăn một object tự dựng được coi như thẻ đã cấp.
5. **Cleanup có ranh giới và lỗi phải được báo.** Record được gỡ trước khi chạy disposer; lỗi của một disposer không chặn việc dọn những record còn lại. Kết thúc tick hoặc đóng World vẫn báo `AggregateError`, không âm thầm coi cleanup thành công.

`Object.freeze` của context và handle không biến toàn bộ game thành bất biến. Callback vẫn có thể giữ trạng thái riêng trong closure. Thiết kế này chỉ giới hạn đường thay đổi **cấu trúc và trạng thái vòng đời**, không phải một vùng cách ly bảo mật đối với mã không đáng tin.

### Những biên đã chốt và những giới hạn chưa giải quyết

- **Tự thu hồi:** callback đang chạy phải chủ động `return`. Một lệnh xóa không thể hủy ngược các câu lệnh JavaScript đã chạy trước đó.
- **Callback cập nhật ném lỗi:** record lỗi được đưa vào diện thu hồi; các lượt còn lại vẫn được thử, sau đó tick báo lỗi tổng hợp. Những lệnh đã phát trước khi lỗi vẫn có hiệu lực; đây không phải giao dịch có rollback.
- **Cleanup ném lỗi:** kho không giữ record lỗi để tự thử dọn lại. Lỗi được báo cho tầng điều phối; việc thử lại một tài nguyên cụ thể cần hợp đồng riêng, vì lặp lại thao tác bên ngoài có thể không an toàn.
- **Cleanup phát lệnh spawn hoặc retire:** bị từ chối. Nếu muốn tạo hiệu ứng cuối, hãy phát ý định trong giai đoạn gameplay trước khi retire, hoặc để hệ sự kiện tạo đối tượng vào tick sau. Không để callback dọn bộ nhớ tạo lại vô hạn thứ đang dọn.
- **Đóng World trong một lượt update:** bị từ chối. Hệ điều phối đặt cờ đổi màn rồi gọi `close()` sau khi tick kết thúc.
- **`dt = 0`:** hợp lệ và vẫn có một lượt cập nhật; thời gian không tiến nhưng logic callback vẫn chạy. Không dùng `tick(0)` như một thao tác chỉ đọc.
- **Nhiều luồng:** chưa có hỗ trợ. `Map`, hàng đợi và phase ở đây được điều phối trên một luồng; thêm worker thread cần cơ chế trao đổi và quyền ghi rõ ràng.

Các giới hạn này là phần của sản phẩm mẫu, không phải lỗi cần che giấu. Khi cần semantics khác, hãy đổi hợp đồng và bộ kiểm tra cùng nhau.

## 5. Thu hồi đối tượng chưa đồng nghĩa thu hồi mọi tài nguyên

### Bộ nhớ được quản lý vẫn có thể giữ đối tượng quá lâu

Giả sử một thực thể đăng ký hàm nghe trên bus tồn tại suốt ứng dụng. Hàm nghe đóng trên trạng thái thực thể. Nếu chỉ gỡ thực thể khỏi `World`, bus còn giữ hàm và trạng thái ấy. Tương tự, timer, tác vụ bất đồng bộ hoặc tập debug có thể kéo dài vòng đời ngoài dự định.

Vì vậy, mỗi nơi đăng ký cần có đường thu hồi tương ứng:

| Đã nhận quản lý | Khi ngừng tham gia | Khi kết thúc vòng đời |
| --- | --- | --- |
| Đăng ký nhận input gameplay | Không nhận thao tác mới | Gỡ đăng ký đã tạo |
| Timer hoặc tác vụ trễ | Không áp kết quả vào thực thể đã retiring | Hủy khi API hỗ trợ; vẫn kiểm tra handle/token lúc callback tới |
| Chỉ mục va chạm | Không được coi là đối tượng va chạm hợp lệ | Gỡ dữ liệu dẫn xuất khỏi chỉ mục |
| Đối tượng âm thanh riêng | Dừng hoặc chuyển sang quy tắc trình bày đã chọn | Thu hồi instance riêng |
| Texture dùng chung | Không tự hủy chỉ vì một sprite biến mất | Trả quyền sử dụng theo cơ chế của bộ quản lý tài nguyên |
| UI đang chọn đối tượng | Hiển thị không còn hợp lệ hoặc bỏ chọn | Gỡ liên kết tới handle cũ |

Không phải thao tác nào cũng nên nằm trong một hàm tên `destroy`. Hành vi luật như “cấp điểm khi giao kiện” cần được xác nhận khi sự kiện nghiệp vụ xảy ra. Cleanup còn có thể chạy do đổi màn, lỗi cập nhật hoặc hủy trước khi kích hoạt; đặt cấp điểm ở đó sẽ khiến các lý do khác cũng phát thưởng.

### Quyền sở hữu tài nguyên phải được chuyển giao rõ

Trong mã mẫu, `spawn` nhận một disposer. Nếu `spawn` thành công, World có trách nhiệm gọi nó khi record được thu hồi, kể cả record chưa từng active. Nếu khâu chuẩn bị tài nguyên ở phía gọi thất bại trước `spawn`, phía gọi vẫn chịu trách nhiệm thu dọn phần đã cấp phát. Không có record thì World không thể biết cần dọn gì.

Ở dự án lớn hơn, có thể dùng một “túi cleanup” chứa các hàm hoàn trả tài nguyên. Khi thu hồi, gọi các hàm theo thứ tự đã định và báo mọi lỗi. Điều cần giữ là hợp đồng mỗi đăng ký được hoàn trả, không phải tên của mẫu thiết kế.

### Đối tượng hiệu ứng có thể cần vòng đời riêng

Một kiện hàng biến mất khỏi luật ngay khi nhặt, nhưng âm thanh hoặc vệt sáng có thể cần tồn tại thêm. Có hai lựa chọn nhất quán:

- Một hệ trình bày nhận sự kiện `ParcelCollected`, sao chép dữ liệu cần thiết và tạo hiệu ứng với thời hạn riêng.
- Giữ đối tượng trình bày tách khỏi record gameplay, vô hiệu hóa tương tác, rồi thu hồi nó khi phần trình bày kết thúc hoặc khi màn đóng.

Không buộc hiệu ứng tiếp tục gọi đối tượng gameplay đã bị gỡ để hỏi vị trí mỗi khung hình. Sao chép vị trí cuối hoặc dùng một handle được kiểm tra. Khi người dùng bỏ qua hoạt ảnh hoặc đổi màn, kết quả luật không được phụ thuộc vào việc callback hiệu ứng có kịp chạy hay không.

## 6. Khi nào dùng pool, và khi nào chưa nên dùng?

Pool giữ một số instance để tái sử dụng thay vì liên tục cấp phát rồi giải phóng. Nó có thể hữu ích khi việc tạo/hủy nhiều đối tượng ngắn hạn thực sự gây chi phí đáng kể. Nó cũng tạo thêm trạng thái và trách nhiệm reset. Không thêm pool chỉ vì game có nhiều sprite.

Phân biệt hai vòng đời:

| Vòng đời | Ví dụ |
| --- | --- |
| Instance lưu trữ | Một object trong pool được cấp phát một lần và giữ lại |
| Lần sử dụng gameplay | Lần số 7 object ấy đại diện cho một hạt sáng cụ thể |

Hết một lần sử dụng không có nghĩa instance bị giải phóng. Nhưng từ phía gameplay, danh tính của lần cũ phải hết hiệu lực. Nếu callback trễ của lần số 6 giữ thẳng object đang dùng cho lần số 7, chỉ kiểm tra `object.active` có thể vẫn trả đúng và tác động nhầm lần mới. Cần token/generation của lần sử dụng hoặc một lớp handle tương đương.

Một hợp đồng reset nên xét:

- Vị trí, vận tốc, đồng hồ sống, cờ đã phát sự kiện và mục tiêu cũ.
- Đăng ký input/sự kiện và tác vụ trễ từ lần dùng trước.
- Tài nguyên trình bày như trạng thái animation, âm thanh, vệt hiệu ứng.
- Collider, nhóm va chạm và thông tin trong các chỉ mục dẫn xuất.
- Danh tính hoặc generation của lần dùng mới.
- Giới hạn sức chứa và phương án khi pool hết chỗ: từ chối, mở rộng có giới hạn, hoặc thay thế theo quy tắc đã định.

Không mặc định pool rỗng thì cứ ghi đè đối tượng cũ nhất; với vật phẩm luật, hành vi đó có thể xóa vật phẩm người chơi đang cần. Một chính sách chấp nhận được cho bụi trang trí chưa chắc chấp nhận được cho thực thể có ảnh hưởng kết quả.

Hãy đo tần suất tạo/hủy, thời gian cấp phát, bộ nhớ và các lần giật trên thiết bị mục tiêu. Nếu chi phí chính nằm ở rendering hoặc truy vấn va chạm, đổi sang pool có thể không giải quyết được nút thắt. Mã mẫu cố ý không dùng pool để giữ bài toán danh tính và ranh giới cập nhật dễ quan sát.

## 7. Ghép hợp đồng vào engine và kiểm tra nó

### Không giả định API xóa nào cũng có cùng thời điểm

Godot phân biệt gỡ node khỏi cha với giải phóng node: `remove_child` không tự xóa node, còn `queue_free` lên lịch xóa ở cuối frame và bao gồm các node con. Node đã xếp hàng xóa chưa biến mất ngay. Khi dùng Godot, cần tra đúng thời điểm và kiểm tra trạng thái thay vì coi mọi tham chiếu còn tồn tại đều được tiếp tục gameplay. [Godot — Node](https://docs.godotengine.org/en/stable/classes/class_node.html#class-node-method-queue-free).

Unity cũng có thời điểm hủy riêng: tài liệu `Destroy` phân biệt hủy component với hủy GameObject và nêu việc hủy thực tế diễn ra sau vòng Update hiện tại. Do đó, “đã gọi hàm hủy” không phải một cách diễn đạt đủ chính xác cho hợp đồng tham gia luật. [Unity — Object.Destroy](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/object/destroy).

Khi chuyển nguyên mẫu sang engine:

1. Chọn nơi làm nguồn chuẩn cho trạng thái gameplay. Không để cả registry tự viết lẫn scene graph cùng có quyền xóa độc lập mà không thông báo nhau.
2. Ánh xạ “ngừng tham gia” sang input, collider, update và truy vấn mục tiêu theo nhu cầu thực tế; không chỉ tắt hình ảnh.
3. Ánh xạ cleanup và gỡ record vào callback hoặc hàng đợi của đúng phiên bản engine.
4. Quy định parent đóng thì child nào được hủy, child nào được chuyển quyền sở hữu. Không giữ con mồ côi ngoài ý muốn.
5. Chạy thử trong engine vì thứ tự callback, tài nguyên native và thành phần trình bày không được mô hình Node của bài kiểm chứng.

Hành vi của nguyên mẫu là hợp đồng dạy học, không phải bản mô phỏng chính xác vòng lặp Godot hay Unity. Đặc biệt, không suy ra rằng việc dọn ở cuối `World.tick` trùng hoàn toàn với mọi callback cuối frame của engine.

### Những ca cần có trong bộ kiểm tra

| Ca | Đầu vào | Điều cần xác nhận |
| --- | --- | --- |
| Hai đối tượng đều tự kết thúc | Cả hai nằm trong cùng lượt duyệt | Không bỏ sót phần tử kế tiếp |
| A loại B trước lượt B | A được cập nhật trước | B không nhận lượt mới; cleanup B đúng một lần |
| A loại B sau lượt B | B được cập nhật trước | Không cập nhật lại hoặc hoàn tác ngầm B |
| Sinh trong callback | A gọi spawn C | C chỉ active ở tick tiếp theo |
| Hủy khi chưa active | Spawn C rồi retire C | Không gọi update C; vẫn hoàn trả tài nguyên thuộc C |
| Yêu cầu xóa trùng | Nhiều nơi cùng retire B | Chỉ lần đầu đổi trạng thái; cleanup không lặp |
| Callback trễ | Dùng handle sau khi record bị gỡ | Không phân giải được, không tác động thực thể khác |
| Đổi màn | Có active và pending | Cả hai được dọn; callback cũ không tìm thấy target trong World mới |
| Cleanup lỗi | Một disposer ném lỗi | Các record khác vẫn được dọn; lỗi được đưa tới tầng điều phối |

Quan sát số lượng thực thể ở một frame chưa đủ chứng minh không rò rỉ. Hãy lặp vào/ra màn và kiểm tra cả số callback, timer, đăng ký sự kiện, đối tượng mồ côi và tài nguyên riêng. Kỳ vọng phải gắn với vòng đời: một tài nguyên dùng chung cố ý giữ ở cache không được tính giống một đăng ký của nhân vật đã rời màn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Lưu chỉ số mảng làm mục tiêu của camera hoặc callback. | Xóa hay đổi chỗ phần tử làm chỉ số trỏ sang đối tượng khác; thao tác có thể áp nhầm thực thể. | Lưu handle ổn định và nhờ kho xác minh mỗi lần dùng; nếu tái sử dụng slot, kiểm tra cả generation. |
| Xóa phần tử bằng `splice` rồi tiếp tục tăng chỉ số trong cùng vòng duyệt tiến. | Phần tử kế tiếp dịch vào vị trí vừa xóa và không được cập nhật. | Chọn thuật toán duyệt tương thích hoặc ghi yêu cầu thu hồi để gỡ ở ranh giới; kiểm tra ca hai phần tử liên tiếp cùng hết hạn. |
| Chỉ tắt hình ảnh nhưng vẫn coi record là mục tiêu gameplay. | Đối tượng vô hình còn nhận input, va chạm hoặc cấp điểm; trạng thái luật không khớp trình bày. | Chốt trạng thái ngừng tham gia trong nguồn chuẩn rồi loại nó khỏi mọi truy vấn luật liên quan; vòng đời hiệu ứng có thể tách riêng. |
| Sau `retire(self)` vẫn thực hiện các lệnh gameplay còn lại. | Thu hồi logic không ngắt hàm JavaScript đang chạy, nên callback vẫn có thể sinh thêm vật phẩm hoặc thay đổi trạng thái. | Chủ động `return` ở điểm kết thúc; thử một callback tự thu hồi để bảo đảm phần sau không chạy ngoài ý định. |
| Tăng điểm hoặc cấp vật phẩm trong `dispose`. | Cleanup còn chạy khi đổi màn, lỗi update hoặc hủy trước kích hoạt, nên những đường ấy cũng phát thưởng sai. | Xác nhận phần thưởng trong luật của hành động thành công; disposer chỉ hoàn trả tài nguyên theo quyền sở hữu. |
| Cho rằng gỡ record sẽ tự ngắt mọi listener, timer và tác vụ trễ. | Nơi đăng ký ngoài World còn giữ closure hoặc gửi callback; có thể giữ bộ nhớ và áp kết quả sau khi màn đã đổi. | Lưu đường hủy/gỡ đăng ký và thực hiện cleanup; callback vẫn xác minh phiên, handle và token tại lúc nhận kết quả. |
| Dùng pool để che một lần giật mà chưa đo, hoặc chỉ reset cờ `active`. | Nút thắt có thể ở rendering; trạng thái, đăng ký và callback của lần dùng cũ còn tác động lần dùng mới. | Đo trên thiết bị mục tiêu trước; nếu cần pool, định nghĩa reset đầy đủ, token từng lần dùng và chính sách hết sức chứa. |

## Bài thực hành

Các bài dưới dùng đúng semantics của `World` trong sản phẩm mẫu. Chúng là ca độc lập, không nối dữ liệu của bài trước sang bài sau.

### Bài 1. Dự đoán việc duyệt

Một World mới nhận A rồi B. A khi cập nhật ghi `A:update`, gọi `retire(B)` rồi `retire(self)`; B nếu được cập nhật ghi `B:update`. Cleanup mỗi thực thể ghi `tên:dispose`. Không có thực thể khác.

Hãy ghi thứ tự dấu vết của tick đầu, trạng thái từng handle sau tick và số lần cleanup. Sau đó đổi thứ tự đăng ký thành B rồi A. Nêu điều thay đổi và vì sao cơ chế hoãn gỡ không tự làm hai trường hợp đồng thời.

### Bài 2. Hủy trước kích hoạt và sinh trong tick

World nhận P. Ở lượt đầu, P tạo Q, lập tức gọi `retire(Q)`, sau đó tạo R và tự retire. Mỗi cleanup chỉ ghi tên; R khi cập nhật ghi một lần rồi tự retire.

Hãy lập bảng `pending/active/retiring/không còn` cho P, Q, R ở cuối tick 1 và cuối tick 2. Chỉ ra Q có bao giờ nhận update không, R nhận update ở tick nào, và cleanup Q xảy ra lúc nào.

### Bài 3. Callback cũ qua lần chơi mới

World W1 đã tạo handle H1 có số ID là 1. Sau khi W1 đóng, World W2 tạo handle H2 cũng có số ID là 1. Một callback trễ vẫn giữ H1.

Yêu cầu:

- Giải thích kết quả `W2.state(H1)` và vì sao chỉ so sánh số ID sẽ sai.
- Đề xuất cách callback xác minh mục tiêu trước khi áp kết quả.
- Nếu một pool tái dùng cùng instance trong cùng World, xác định thành phần bổ sung cần có để phân biệt lần dùng cũ với lần dùng mới.
- Nêu một trường hợp vẫn cần hủy tác vụ dù đã có kiểm tra handle.

### Bài 4. Đóng màn khi cleanup có lỗi

Dùng một World mới. Đăng ký L trước: mỗi update ghi `L:update` và giữ nó hoạt động; disposer ghi `L:dispose` rồi ném `Error("audio")`. Chạy đúng một `tick(0.1)`. Sau đó đăng ký M: update ghi `M:update`, disposer ghi `M:dispose`; chưa chạy tick nào tiếp. Giữ hai handle, rồi gọi `close()` trong `try/catch`.

Nộp:

1. Dấu vết từ đầu tới sau lời gọi `close()`, trạng thái cuối của hai handle và ba số đếm trong `stats()`.
2. Loại lỗi được bắt, số lỗi con và nguyên nhân của lỗi con; kết quả gọi lại `close()`, rồi gọi `tick(0.1)`.
3. Giải thích vì sao không được chạy lại toàn bộ disposer để “sửa” lần đóng này. Nếu âm thanh riêng chưa thu hồi hết, đề xuất một cách bàn giao lỗi với hợp đồng thử lại cụ thể mà không phát lại việc cấp thưởng hoặc hủy texture đang dùng chung.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Khi A đăng ký trước, dấu vết là `A:update`, `B:dispose`, `A:dispose`. Không có `B:update`; cả hai handle trả `null` sau tick và mỗi cleanup một lần. Thứ tự hai cleanup theo thứ tự các yêu cầu thu hồi: B trước A. Khi B đăng ký trước, dấu vết là `B:update`, `A:update`, `B:dispose`, `A:dispose`. Không có thao tác hoàn tác. Muốn giải quyết đồng thời phải thu nhận ý định trước và có bước phân xử riêng, không chỉ đổi thời điểm xóa phần tử.

**Bài 2.** Kết quả tại các ranh giới:

| Ranh giới | P | Q | R |
| --- | --- | --- | --- |
| Cuối tick 1 | Không còn | Không còn | `pending` |
| Đầu tick 2, sau kích hoạt | Không còn | Không còn | `active` |
| Cuối tick 2 | Không còn | Không còn | Không còn |

P đã nhận một update; Q không nhận update vì được đánh `retiring` ngay sau spawn và bị dọn ở cuối tick 1. Theo thứ tự yêu cầu thu hồi, cleanup Q chạy trước cleanup P. R chưa có trong danh sách lượt tick 1; đầu tick 2 R active, nhận update rồi tự retire. Mỗi record có một lần cleanup. Q được dọn dù chưa active vì World đã nhận trách nhiệm sở hữu disposer khi spawn thành công.

**Bài 3.** `W2.state(H1)` là `null`: dấu World không khớp. Số ID 1 chỉ có nghĩa trong phạm vi đã cấp nó. Callback phải hỏi World/phiên hiện tại bằng handle nguyên gốc, xác nhận trạng thái cho phép rồi mới gửi yêu cầu tác động; không tự tra theo ID trần. Với pool, thêm generation/token của lần sử dụng và kiểm tra nó mỗi khi dùng callback. Hủy tác vụ vẫn hữu ích để ngừng chi phí CPU, mạng hoặc tài nguyên đang chạy, giảm callback dư và giải phóng phần đăng ký liên quan; kiểm tra handle chỉ bảo vệ việc áp kết quả, không tự dừng công việc phía sau.

**Bài 4.** Dấu vết là `L:update`, `L:dispose`, `M:dispose`. M chưa từng cập nhật vì nó vẫn pending lúc đóng. Hai handle đều trả `null`; `stats()` là `{ pending: 0, active: 0, retiring: 0 }`. Record L được gỡ trước disposer; lỗi của L được gom lại, không ngăn M được dọn.

`close()` ném `AggregateError` có một phần tử trong `errors`; phần tử đó là lỗi thông báo `Cleanup lỗi: L` với `cause.message` bằng `audio`. World vẫn được đánh dấu đóng trước khi ném lỗi tổng hợp. Lần `close()` tiếp theo trả `false`; `tick(0.1)` ném lỗi `World đã đóng`. Ngoại lệ báo phần thu hồi có vấn đề, không có nghĩa dữ liệu gameplay được khôi phục.

Không chạy lại toàn bộ disposer: M đã được thu hồi và tác dụng bên ngoài của L có thể đã xảy ra một phần. Tầng điều phối lưu thông tin lỗi cùng mã tài nguyên âm thanh riêng, rồi gọi một thao tác dừng/hoàn trả được thiết kế lặp an toàn hoặc yêu cầu xác minh trạng thái trước khi thử lại. Không dùng handle đã mất để phát lại gameplay; không cấp thưởng trong đường này. Với texture dùng chung, chỉ hoàn trả quyền sử dụng theo bộ quản lý tài nguyên, không hủy toàn bộ texture theo lỗi của một thực thể.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một record còn trong `Map` chưa chắc là mục tiêu hợp lệ để gameplay tác động?
2. Bản chụp danh sách ID đầu tick giải quyết việc gì, và vì sao nó không làm các lượt cập nhật trở thành đồng thời?
3. Trong mô hình này, gọi `retire(self)` có tự dừng các câu lệnh còn lại của callback không? Tại sao?
4. Cùng số ID, handle từ World khác và handle thuộc generation cũ của pool khác nhau thế nào về cách kiểm tra?
5. Nếu chỉ gỡ thực thể khỏi World, vì sao bộ thu gom rác chưa chắc thu hồi được phần trạng thái mà listener đã giữ?
6. Khi một disposer ném lỗi trong `close()`, điều gì phải phân biệt giữa “World đã đóng” và “mọi tài nguyên bên ngoài đã được thu hồi thành công”?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Record có thể đang `pending` hoặc `retiring`; nó tồn tại để chờ kích hoạt hay dọn tài nguyên, không nhất thiết được nhận hành động. Truy vấn phải kiểm tra trạng thái phù hợp với thao tác, như `isActive` cho lượt mô phỏng.
2. Bản chụp giữ tập ID dự kiến cho tick, nên đối tượng mới sinh không kéo dài danh sách đang duyệt. Kho vẫn kiểm tra trạng thái trước từng lượt; A có thể loại B trước lượt B, còn lượt đã chạy không được hoàn tác. Xử lý đồng thời cần bước thu nhận và phân xử ý định riêng.
3. Không. Đây là thay đổi trạng thái record chứ không phải cơ chế hủy luồng thực thi. Callback cần `return` ở điểm đã hết vai trò; nếu không, những câu lệnh phía sau vẫn chạy theo JavaScript.
4. Dấu World xác định phạm vi cấp ID, còn generation/token phân biệt các lần dùng lại cùng slot hoặc instance trong phạm vi đó. Cả hai bảo vệ khỏi việc nhắm vào thực thể mới bằng thông tin cũ; số ID trần không đủ khi phạm vi hoặc lần dùng thay đổi.
5. Một bus còn sống có thể giữ listener, listener giữ closure và closure giữ trạng thái. Gỡ một đường tham chiếu trong World không xóa đường giữ từ bus. Phải gỡ đăng ký và dừng tác vụ theo quyền sở hữu, đồng thời kiểm tra callback muộn.
6. Đóng World chặn cập nhật và gỡ record theo hợp đồng; disposer có thể báo lỗi sau khi đã làm một phần việc bên ngoài. Cần báo lỗi để điều phối xử lý tài nguyên riêng, không khôi phục gameplay hay âm thầm chạy lại mọi cleanup. Trong mẫu, các record khác vẫn được dọn và World vẫn đóng.

</details>

## Checklist nghiệm thu bộ sưu tập và vòng đời

- [ ] Ghi rõ nguồn chuẩn quyết định vòng đời và xác định các tập nào chỉ là góc nhìn dẫn xuất.
- [ ] Chọn cấu trúc lưu theo thao tác cần có, không dùng chỉ số đang thay đổi như danh tính lâu dài.
- [ ] Xác định miền cấp ID, quy tắc không tái dùng hoặc generation và hành vi khi hết miền an toàn.
- [ ] Kiểm tra trạng thái tại mỗi lần sử dụng handle, kể cả callback đến sau khi đổi màn.
- [ ] Chốt chính xác thời điểm pending thành active, ngừng tham gia và gỡ record; ca sinh trong tick có kết quả dự đoán được.
- [ ] Kiểm tra ca A loại B trước và sau lượt B, tự thu hồi, hủy trước active và thu hồi trùng.
- [ ] Callback tự kết thúc có điểm `return` rõ; kiểm tra không tiếp tục phát lệnh ngoài ý định.
- [ ] Mỗi tài nguyên riêng, listener và timer có bên sở hữu cùng đường hoàn trả; tài nguyên dùng chung không bị hủy nhầm.
- [ ] Đóng màn dọn cả active lẫn pending; lỗi một disposer không cản thu hồi các record khác và được báo ra ngoài.
- [ ] Nếu dùng pool, reset mọi trạng thái/đăng ký, cấp token cho lần mới và kiểm tra callback từ lần cũ.
- [ ] Chạy ca thử trên đúng engine và phiên bản mục tiêu; không dùng kết quả Node để chứng minh thứ tự callback hoặc thu hồi tài nguyên native.

## Ghi nhớ khi đưa vào nguyên mẫu

- Dùng một nguồn chuẩn để quyết định thực thể tồn tại và được phép hành động; các bộ sưu tập phụ là góc nhìn cần giữ đồng bộ.
- Không lưu chỉ số mảng như danh tính dài hạn. Nếu tái dùng slot hoặc instance, phải phân biệt các lần sử dụng.
- Công khai thời điểm kích hoạt, ngừng tham gia, gỡ khỏi kho và cleanup. Bốn việc ấy không nhất thiết xảy ra cùng lúc.
- Hoãn thay đổi cấu trúc không thay thế quy tắc thứ tự gameplay; callback đã chạy không được hoàn tác ngầm.
- Dọn đối tượng bao gồm cả đường nhận input, sự kiện, timer và tài nguyên riêng. Không hủy tài nguyên dùng chung theo vòng đời của một người dùng đơn lẻ.
- Đóng màn phải xét cả những gì đang active và những yêu cầu tạo còn pending. Một record chưa xuất hiện vẫn có thể đã nhận tài nguyên.

Một kho tốt không phải kho có nhiều lớp nhất. Nó là kho cho phép người đọc dự đoán đúng điều gì xảy ra khi thực thể sinh ra, kết thúc, tạo thêm thực thể khác hoặc nhận callback muộn, rồi chứng minh được dự đoán đó bằng ca kiểm tra.

## Tài liệu tham khảo

- [MDN — Map](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Map): tra khóa, giá trị, thứ tự duyệt và thao tác của `Map`; không dùng hành vi cấu trúc thay cho quy tắc cập nhật gameplay.
- [Godot Engine — Node](https://docs.godotengine.org/en/stable/classes/class_node.html): tra `queue_free`, `remove_child`, scene tree và thời điểm giải phóng khi ánh xạ hợp đồng vào Godot.
- [Unity — Object.Destroy, phiên bản 6000.0](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/object/destroy): đối chiếu đối tượng bị hủy và thời điểm hủy của Unity; không coi hàm hủy là bước áp kết quả nghiệp vụ.
- [Node.js — Assert](https://nodejs.org/api/assert.html): tra các assertion khi mở rộng bộ kiểm tra cho mô hình JavaScript. Các quy tắc của lớp `World` là thiết kế riêng của bài, không phải API có sẵn của Node.js.
