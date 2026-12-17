# Tạm dừng, thay đổi tốc độ thời gian và bước mô phỏng thủ công

> **Trọng tâm bài học:** điều khiển tạm dừng, hệ số thời gian và bước debug bằng các quyền cùng sổ thời gian có thể đối soát. **Nguyên tắc cốt lõi:** chỉ pipeline luật được cấp tick; giữ nguyên ý nghĩa của phần dư, đầu vào và chủ sở hữu pause khi chuyển giữa các chế độ.

## Mục tiêu học tập

- Phân biệt tạm dừng mô phỏng, hệ số thời gian bằng không, mất tiêu điểm và dừng toàn bộ ứng dụng.
- Gán thời gian thực, thời gian mô phỏng và thời gian giao diện cho đúng loại công việc.
- Thiết kế quyền tạm dừng lồng nhau mà việc đóng một menu không vô tình tiếp tục trò chơi.
- Chuyển hệ số thời gian thành số bước cố định, đồng thời đối soát phần dư và phần thời gian bị bỏ.
- Cho phép một bước mô phỏng thủ công mà không chạy hai lần, tiêu thụ nhầm phần dư hoặc vượt qua một lý do dừng khác.

Tạm dừng không đơn giản là ngừng vẽ, còn làm chậm thời gian không đơn giản là giảm tốc độ của một nhân vật. Một trò chơi có đầu vào, mô phỏng, giao diện, âm thanh, công việc đang chờ và có thể cả máy chủ. Mỗi phần cần biết mình đi theo đồng hồ nào, ai được phép làm nó tiến lên và điều gì xảy ra với thời gian tích lũy trước khi dừng.

Trong bài này, ta xây một phòng thử vòng lặp có thể chạy bằng Node.js. Mô phỏng giữ bước cố định; bộ điều phối quyết định khi nào cấp một bước. Cùng một hàm cập nhật được sử dụng cho chạy tự động và nút bước thủ công. Đây là mô hình tự xây dựng để kiểm chứng hợp đồng thời gian của một game nhỏ, không phải bộ thay thế vòng vật lý của engine.

## 1. “Dừng” là một hợp đồng về phạm vi

### Không vẽ thêm không có nghĩa thế giới đã dừng

Giả sử renderer không cập nhật trong năm giây, nhưng timer luật vẫn trừ thời gian và callback vẫn nhận thưởng. Khi màn hình hiện lại, người chơi thấy một trạng thái khác hẳn ảnh trước đó. Đó là dừng trình bày, không phải tạm dừng mô phỏng.

Chiều ngược lại cũng quan trọng: thế giới có thể đứng yên trong khi menu vẫn nhận bàn phím, vẽ con trỏ, đọc mô tả và xử lý nút tiếp tục. Nếu toàn bộ đầu vào bị tắt cùng mô phỏng, người chơi có thể không thoát được menu tạm dừng.

| Khái niệm | Điều chủ yếu bị chặn | Những phần có thể tiếp tục |
| --- | --- | --- |
| Tạm dừng gameplay | Cấp bước cho thế giới được chọn | Menu, truy cập trợ năng, giao diện gỡ lỗi, lưu yêu cầu |
| Hệ số thời gian bằng 0 | Sinh thêm thời gian trên đồng hồ chịu scale | Đồng hồ thực, callback, giao diện không chịu scale |
| Mất tiêu điểm hoặc tab bị ẩn | Tùy chính sách sản phẩm và nền tảng | Hệ điều hành, máy chủ, tác vụ I/O có thể vẫn chạy |
| Dừng ở breakpoint | Luồng hoặc tiến trình được debugger giữ lại | Tiến trình khác và thời gian bên ngoài vẫn trôi |
| Kết thúc phiên hoặc đóng ứng dụng | Quyền hoạt động của phiên kết thúc | Không nên coi là trạng thái có thể tiếp tục như pause |

Một game offline có thể dừng toàn bộ luật khi mở menu. Một game nhiều người có máy chủ tiếp tục mô phỏng thường chỉ dừng tương tác cục bộ, mở menu hoặc đổi trạng thái tham gia. Không thể đặt `timeScale = 0` trên một máy khách rồi kết luận mọi người đã dừng cùng nhau. Quyết định tạm dừng tập thể cần là một phần của giao thức phiên, không phải tác dụng phụ của màn hình tùy chọn.

### Phân loại hệ thống trước khi chọn API

Với nguyên mẫu chơi đơn, một bảng phạm vi có thể là:

| Công việc | Khi menu pause | Khi slow motion | Khi bước debug |
| --- | --- | --- | --- |
| Di chuyển và va chạm gameplay | Không tiến | Đi theo thời gian mô phỏng | Tiến đúng một bước |
| Đếm ngược theo luật | Không tiến | Chậm cùng thế giới | Trừ đúng một bước |
| Con trỏ/menu | Tiếp tục | Không nhất thiết làm chậm | Không cần thêm một tick luật |
| Hiệu ứng thuần trình bày | Theo chính sách riêng | Có thể đi theo scale hoặc không | Không được tự xác nhận thưởng |
| Hoàn tất tải tài nguyên | Có thể nhận kết quả | Không nhân tốc độ mạng với scale | Phải kiểm tra phiên còn hiệu lực |
| Đồng hồ hết hạn trên máy chủ | Theo thời gian máy chủ | Không bị khách làm chậm | Không bị nút debug thay đổi |

Những lựa chọn ở bảng là đặc tả của sản phẩm mẫu, không phải quy tắc bắt buộc cho mọi engine. Quan trọng là giữ nhất quán: timer thuộc luật không thể dùng thời gian mô phỏng ở một nhánh nhưng thời gian thực ở nhánh khác mà không có chủ đích.

## 2. Chốt các đồng hồ và thời điểm đổi chế độ

### Ba loại thời gian thường cần tách

- **Thời gian quan sát từ bên ngoài:** khoảng đo giữa hai mốc của đồng hồ đơn điệu. Không dùng chỉnh giờ hệ thống để điều khiển bước vật lý.
- **Thời gian mô phỏng:** tổng các bước đã thật sự thực thi. Nếu bước cố định là `h`, sau `N` bước thì thời gian này là `N × h`.
- **Thời gian giao diện không chịu scale:** hữu ích cho một menu không bị slow motion. Vẫn cần chính sách cho một khoảng ngắt dài; không bắt hoạt ảnh menu nhảy qua hàng giờ chỉ vì đồng hồ này đo được hàng giờ.

“Không chịu scale” không đồng nghĩa “phải tiếp tục mọi lúc”. Một đồng hồ UI có thể không nhân scale nhưng vẫn dừng khi ứng dụng vào nền. Tên gọi phải đi kèm hành vi, không thay thế hành vi.

Với một đoạn đang chạy có hệ số `s` không đổi:

```text
thời gian được nhận = min(khoảng quan sát, giới hạn của khung)
thời gian mô phỏng được yêu cầu = thời gian được nhận × s
```

Đại lượng ở dòng thứ hai là **nhu cầu mô phỏng**, chưa chắc đã bằng phần mô phỏng thực thi. Bộ điều phối có thể chỉ chạy được một số tick giới hạn rồi giữ hoặc bỏ phần còn lại. Cần ghi rõ chính sách đó.

### Đổi hệ số tại một ranh giới đã biết

Giả sử khung trước ở mốc 0 ms, người chơi đổi từ `1×` sang `0,5×` ở 12 ms, khung tiếp theo ở 20 ms. Nếu lấy toàn bộ 20 ms nhân `0,5`, ta đã áp dụng lựa chọn mới ngược về quá khứ. Nếu lấy toàn bộ nhân `1`, lựa chọn có hiệu lực muộn tám mili giây.

Có hai hợp đồng hợp lệ, nhưng phải chọn một:

1. **Có hiệu lực tại lần gọi điều khiển:** trước khi đổi hệ số, chốt khoảng từ mốc cũ tới thời điểm điều khiển bằng chế độ cũ; sau đó cập nhật chế độ cho các khoảng tiếp theo.
2. **Có hiệu lực tại biên tick hoặc frame kế tiếp:** ghi yêu cầu vào hàng chờ, công bố biên hiệu lực và áp dụng một lần ở đó.

Phòng thử dưới đây dùng các lời gọi tuần tự như một dấu vết thử. Mỗi `frame(wallUs)` được hiểu là toàn bộ khoảng ấy diễn ra với các quyền pause và scale đang có khi gọi. Adapter của ứng dụng thật phải chốt khoảng cũ trước khi gọi `setScale` hoặc đổi pause; không đưa một khoảng cắt qua nhiều chế độ vào một lời gọi rồi mong bộ điều phối tự đoán.

### Giữ bước cố định hay đổi bước theo scale?

Ta chọn giữ `h = 20 ms` trên **đồng hồ mô phỏng**. Nếu không quá tải:

| Scale | Tick thực thi trong một giây thực | Mỗi tick mô phỏng | Tổng thời gian mô phỏng |
| --- | ---: | ---: | ---: |
| `0,5×` | Khoảng 25 | 20 ms | 0,5 giây |
| `1×` | Khoảng 50 | 20 ms | 1 giây |
| `2×` | Khoảng 100 | 20 ms | 2 giây |

Đây là tần suất dài hạn; từng khung có thể chạy 0, 1 hoặc nhiều tick. Làm chậm theo cách này không thay một bước thành `10 ms`, cũng không sửa vận tốc gốc của đối tượng. Khi tăng tốc, chi phí mô phỏng trên mỗi giây thực có thể tăng. Nếu chạm giới hạn bù tick, kết quả không còn bảo đảm chạy đúng `2×`.

Một thiết kế khác là đổi kích thước bước để giữ số lần gọi gần ổn định theo thời gian thực. Cách đó thay đổi sai số tích phân, cảm giác va chạm và độ chính xác timer. Không đổi cả scale của đầu vào thời gian lẫn kích thước bước bằng cùng một công thức nếu chưa đối chiếu đơn vị, vì rất dễ nhân hệ số hai lần.

## 3. Quyền tạm dừng, đầu vào và bước thủ công

### Một biến boolean không mô tả được nhiều người đang giữ pause

Chuỗi sau có lỗi thường gặp:

```text
menu mở        -> paused = true
mất tiêu điểm  -> paused = true
menu đóng      -> paused = false
```

Dòng cuối bỏ qua việc ứng dụng vẫn mất tiêu điểm. Dùng một bộ đếm có thể tốt hơn, nhưng dễ sai nếu một chủ sở hữu tăng hai lần, giảm hai lần hoặc quên giảm.

Trong mẫu, mỗi lần yêu cầu pause trả về một **handle riêng**. Chỉ handle đã cấp mới giải phóng được quyền đó, và giải phóng lần hai không có tác dụng. Thế giới còn dừng khi còn ít nhất một handle. Handle của một instance không điều khiển instance khác.

Quyền debug cũng là một handle. Nút bước thủ công chỉ được chấp nhận khi handle debug hợp lệ là **quyền pause duy nhất**. Nếu người chơi vẫn ở menu hoặc ứng dụng mất tiêu điểm, việc nhấn bước không được vô tình vượt qua lý do ấy.

### Đầu vào tồn đọng cần một chính sách

Trong bài:

- Đầu vào giữ hướng được xóa khi nhận pause hoặc chuyển scale về 0.
- Yêu cầu nhặt đang chờ cũng được xóa tại những ranh giới đó.
- Khi không nhận đầu vào gameplay, lời gọi nhấn hướng/nhặt bị từ chối; thao tác thả vẫn có thể xóa trạng thái giữ.
- Khi tiếp tục, người chơi cần tạo đầu vào mới. Ta không tự “nhấn lại” từ phím được giữ trước pause.
- Lệnh debug chứa dữ kiện của **một bước**. Nó không biến thành trạng thái giữ cho lần chạy tự động tiếp theo.

Một game có thể chọn lưu lại một lệnh đang chờ trước pause. Khi đó phải mô tả rõ lệnh còn hợp lệ ở phiên nào, có thể bị người chơi hủy không và được thực thi ở tick nào. Không nên giữ ngầm cả bộ hàng chờ rồi thực hiện một loạt hành động ngay khi đóng menu.

### Một bước thủ công là một lần chạy pipeline luật

Nếu `h = 20 ms`, nút bước debug thực hiện một tick 20 ms, dù scale đang là 0, 0,5 hay 2. Nó không lấy `delta` gần nhất của renderer và không tạm bỏ pause trong một frame.

Lý do cần tách khỏi “tiếp tục trong chốc lát”:

- Một frame có thể không đủ tích lũy để tạo tick nào.
- Một frame có thể tạo nhiều tick.
- Trong khoảng mở pause, input hoặc coroutine khác có thể chạy ngoài dự kiến.
- Nếu chỉ gọi riêng vật lý, logic trước/sau vật lý và phát sự kiện có thể không cùng tiến.

Bộ điều phối nên gọi cùng đường cập nhật có thứ tự như tự động, với một lệnh đã chốt, rồi trả về snapshot và các sự kiện mới. Renderer đọc snapshot sau bước đó. Không dùng nội suy để che mất việc thế giới vừa tiến một tick khi người gỡ lỗi đang muốn nhìn đúng trạng thái.

```mermaid
flowchart TD
    A["Khoảng thời gian bên ngoài"] --> B["Chốt theo chế độ hiện hành"]
    B --> C{"Có quyền pause hoặc scale bằng 0?"}
    C -->|"Có"| D["Ghi thời gian không cấp cho mô phỏng"]
    C -->|"Không"| E["Giới hạn khung và nhân scale"]
    E --> F["Cộng bộ tích lũy và phần dư"]
    F --> G["Cấp tick cố định trong ngân sách"]
    H["Yêu cầu bước debug"] --> I{"Đúng handle và không có pause khác?"}
    I -->|"Có"| J["Cấp chính xác một tick, không rút phần dư"]
    G --> K["Cập nhật luật và xác nhận sự kiện"]
    J --> K
    K --> L["Snapshot mới cho trình bày"]
    D --> L
    I -->|"Không"| M["Từ chối, giữ nguyên thế giới"]
```

## 4. Ví dụ hoàn chỉnh: bàn thử “Kiện hàng ba ô”

### Hợp đồng của nguyên mẫu

Nhân vật đi trên một đoạn ba ô. Mỗi tick có cờ `right` thì tiến một ô, không vượt quá ô 3. Nếu yêu cầu nhặt trong tick đưa nhân vật tới ô 3 hoặc khi đã đứng ở đó, kiện được lấy và điểm tăng đúng một lần. Nhặt sớm không nhận điểm. Đây là nhịp di chuyển rời rạc phục vụ đọc dấu vết, không phải gợi ý tốc độ cho một nhân vật vật lý.

Các quyết định thời gian:

1. Bước mô phỏng cố định `H_US = 20.000 µs`, tương đương 20 ms.
2. Scale là số nguyên phần nghìn: `500` nghĩa là `0,5×`, `1000` là `1×`; chỉ nhận từ 0 tới 4000.
3. Không nhận thời gian mới vào mô phỏng trong lúc pause hoặc scale bằng 0. Phần tích lũy và phần dư scale đã có được giữ nguyên.
4. Mỗi `frame` nhận tối đa 100 ms thời gian thực để sinh nhu cầu mô phỏng, và chạy tối đa bốn tick tự động. Sau đó bỏ các tick nguyên còn dư, giữ phần nhỏ hơn một tick. Hai loại mất thời gian được ghi riêng.
5. Bước debug không lấy thời gian từ bộ tích lũy và không tạo thời gian thực. Nó tăng thời gian mô phỏng đúng một tick.
6. Không có callback bên ngoài được gọi trong lúc cập nhật luật. Mỗi lời gọi trả về snapshot và sự kiện riêng để lớp trình bày xử lý sau.

Ta dùng microsecond nguyên và phần dư của phép chia cho 1000 để phép thử có kết quả số học dễ kiểm tra. Đây không phải tuyên bố mọi engine hoặc CPU sẽ mô phỏng số thực xác định chỉ nhờ đổi đơn vị.

Đặt hai giới hạn phòng thử: tổng thời gian nhận không vượt `10^12 µs`, tổng tick không vượt một triệu. Mục đích là giữ toàn bộ số nguyên trong miền an toàn và làm đường lỗi có thể thử được, không phải giới hạn thời lượng của game thật.

### Mã nguồn tự chứa

Lưu khối sau thành `pause-lab.mjs` rồi chạy `node pause-lab.mjs`. Không cần package bổ sung. Chương trình chỉ mô phỏng và in dấu vết, không tạo kết nối mạng hay sửa dự án engine.

```javascript
import assert from "node:assert/strict";

const H_US = 20_000;
const MAX_FRAME_US = 100_000;
const MAX_AUTO_TICKS = 4;
const WALL_BUDGET_US = 1_000_000_000_000;
const TICK_BUDGET = 1_000_000;

function integer(value, min, max, name) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new RangeError(name);
  }
  return value;
}

function boolean(value, name) {
  if (typeof value !== "boolean") throw new TypeError(name);
  return value;
}

function advanceWorld(state, command) {
  const x = Math.min(3, state.x + (command.right ? 1 : 0));
  const gained = command.collect && x === 3 && !state.parcelTaken;
  return {
    state: {
      tick: state.tick + 1,
      x,
      parcelTaken: state.parcelTaken || gained,
      score: state.score + (gained ? 1 : 0)
    },
    gained
  };
}

class PauseLab {
  #session;
  #world = { tick: 0, x: 0, parcelTaken: false, score: 0 };
  #pauses = new Map();
  #scale = 1000;
  #heldRight = false;
  #collectPending = false;
  #accumulatorUs = 0;
  #scaleRemainder = 0;
  #wallUs = 0;
  #acceptedWallUs = 0;
  #inactiveWallUs = 0;
  #clampedWallUs = 0;
  #generatedUs = 0;
  #droppedUs = 0;
  #autoTicks = 0;
  #manualTicks = 0;

  constructor(session = "lab-1") {
    if (typeof session !== "string" || !session.trim()) {
      throw new TypeError("session");
    }
    this.#session = session;
  }

  #clearInput() {
    this.#heldRight = false;
    this.#collectPending = false;
  }

  #canReceive() {
    return this.#pauses.size === 0 && this.#scale > 0;
  }

  setRight(down) {
    boolean(down, "right");
    if (!down) {
      this.#heldRight = false;
      return true;
    }
    if (!this.#canReceive()) return false;
    this.#heldRight = true;
    return true;
  }

  requestCollect() {
    if (!this.#canReceive()) return false;
    this.#collectPending = true;
    return true;
  }

  setScale(perMille) {
    integer(perMille, 0, 4000, "scale");
    this.#scale = perMille;
    if (perMille === 0) this.#clearInput();
  }

  acquirePause(reason) {
    if (!["menu", "focus", "debug"].includes(reason)) {
      throw new TypeError("pause reason");
    }
    const handle = Object.freeze({});
    this.#pauses.set(handle, reason);
    this.#clearInput();
    return handle;
  }

  releasePause(handle) {
    return this.#pauses.delete(handle);
  }

  #tick(command, mode, events) {
    const result = advanceWorld(this.#world, command);
    this.#world = result.state;
    if (mode === "auto") this.#autoTicks += 1;
    else this.#manualTicks += 1;
    if (result.gained) {
      events.push(Object.freeze({
        type: "ParcelCollected",
        id: `${this.#session}:${this.#world.tick}:parcel-1`,
        tick: this.#world.tick,
        score: this.#world.score
      }));
    }
  }

  frame(wallUs) {
    integer(wallUs, 0, WALL_BUDGET_US, "wallUs");
    if (this.#wallUs + wallUs > WALL_BUDGET_US) {
      throw new RangeError("wall budget");
    }
    const active = this.#canReceive();
    const accepted = active ? Math.min(wallUs, MAX_FRAME_US) : 0;
    const numerator = accepted * this.#scale + this.#scaleRemainder;
    const generated = active ? Math.floor(numerator / 1000) : 0;
    const available = this.#accumulatorUs + generated;
    const ticks = active
      ? Math.min(MAX_AUTO_TICKS, Math.floor(available / H_US))
      : 0;
    if (this.#world.tick + ticks > TICK_BUDGET) {
      throw new RangeError("tick budget");
    }

    this.#wallUs += wallUs;
    const events = [];
    if (!active) {
      this.#inactiveWallUs += wallUs;
      return this.#packet(events);
    }
    this.#acceptedWallUs += accepted;
    this.#clampedWallUs += wallUs - accepted;
    this.#generatedUs += generated;
    this.#scaleRemainder = numerator % 1000;
    this.#accumulatorUs = available;
    for (let i = 0; i < ticks; i += 1) {
      const command = {
        right: this.#heldRight,
        collect: this.#collectPending
      };
      this.#collectPending = false;
      this.#tick(command, "auto", events);
      this.#accumulatorUs -= H_US;
    }
    const drop = Math.floor(this.#accumulatorUs / H_US) * H_US;
    this.#accumulatorUs -= drop;
    this.#droppedUs += drop;
    return this.#packet(events);
  }

  step(handle, command = { right: false, collect: false }) {
    if (this.#pauses.size !== 1 || this.#pauses.get(handle) !== "debug") {
      throw new Error("step requires the sole debug pause handle");
    }
    if (command === null || typeof command !== "object") {
      throw new TypeError("step command");
    }
    const input = {
      right: boolean(command.right, "debug right"),
      collect: boolean(command.collect, "debug collect")
    };
    if (this.#world.tick >= TICK_BUDGET) {
      throw new RangeError("tick budget");
    }
    const events = [];
    this.#tick(input, "manual", events);
    return this.#packet(events);
  }

  snapshot() {
    return this.#packet([]);
  }

  #packet(events) {
    return Object.freeze({
      state: Object.freeze({ ...this.#world }),
      control: Object.freeze({
        scalePerMille: this.#scale,
        pauseReasons: Object.freeze([...this.#pauses.values()].sort()),
        heldRight: this.#heldRight,
        collectPending: this.#collectPending
      }),
      time: Object.freeze({
        wallUs: this.#wallUs,
        simUs: this.#world.tick * H_US,
        acceptedWallUs: this.#acceptedWallUs,
        inactiveWallUs: this.#inactiveWallUs,
        clampedWallUs: this.#clampedWallUs,
        generatedUs: this.#generatedUs,
        droppedUs: this.#droppedUs,
        accumulatorUs: this.#accumulatorUs,
        scaleRemainder: this.#scaleRemainder,
        autoTicks: this.#autoTicks,
        manualTicks: this.#manualTicks
      }),
      events: Object.freeze([...events])
    });
  }
}

const lab = new PauseLab("trace-1");
const rows = [];
function record(label, packet = lab.snapshot()) {
  rows.push({
    label,
    tick: packet.state.tick,
    x: packet.state.x,
    score: packet.state.score,
    accumulatorUs: packet.time.accumulatorUs,
    simUs: packet.time.simUs,
    wallUs: packet.time.wallUs,
    droppedUs: packet.time.droppedUs,
    events: packet.events.length
  });
  return packet;
}

lab.setRight(true);
record("A: 15 ms at 1x", lab.frame(15_000));
const menu = lab.acquirePause("menu");
const focus = lab.acquirePause("focus");
record("B: paused for 1 s", lab.frame(1_000_000));
assert.equal(lab.setRight(true), false);
assert.equal(lab.releasePause(menu), true);
assert.equal(lab.releasePause(menu), false);
assert.equal(lab.snapshot().control.pauseReasons.length, 1);
assert.throws(() => lab.step(focus), /sole debug/);
lab.releasePause(focus);
lab.setScale(500);
lab.setRight(true);
record("C: 10 ms at 0.5x", lab.frame(10_000));
const debug = lab.acquirePause("debug");
record("D: debug wait 40 ms", lab.frame(40_000));
record("E: one manual move", lab.step(debug, {
  right: true, collect: false
}));
const reward = record("F: move and collect", lab.step(debug, {
  right: true, collect: true
}));
assert.equal(reward.events.length, 1);
assert.equal(lab.snapshot().control.heldRight, false);
lab.releasePause(debug);
lab.setScale(2000);
record("G: 50 ms at 2x", lab.frame(50_000));
lab.setScale(0);
const frozen = record("H: 40 ms at 0x", lab.frame(40_000));
assert.throws(() => lab.step(debug), /sole debug/);
assert.deepEqual(frozen.state, {
  tick: 7, x: 3, parcelTaken: true, score: 1
});
assert.equal(frozen.time.manualTicks, 2);
assert.equal(frozen.time.autoTicks, 5);
assert.equal(frozen.time.generatedUs, 120_000);
assert.equal(frozen.time.droppedUs, 20_000);
assert.equal(frozen.time.inactiveWallUs, 1_080_000);
assert.equal(frozen.time.wallUs, 1_155_000);
assert.equal(frozen.time.simUs, 140_000);
assert.equal(frozen.time.clampedWallUs, 0);
assert.equal(frozen.time.generatedUs,
  frozen.time.autoTicks * H_US + frozen.time.droppedUs
  + frozen.time.accumulatorUs);
assert.equal(frozen.time.wallUs,
  frozen.time.acceptedWallUs + frozen.time.inactiveWallUs
  + frozen.time.clampedWallUs);
console.table(rows);
console.log("PASS: pause, scale, manual step and ledgers");
```

### Đọc dấu vết thay vì chỉ nhìn chữ PASS

| Mốc | Tick | Ô | Điểm | Tích lũy | Thời gian mô phỏng | Thời gian quan sát | Thời gian mô phỏng bị bỏ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 0 | 0 | 0 | 15 ms | 0 ms | 15 ms | 0 ms |
| B | 0 | 0 | 0 | 15 ms | 0 ms | 1.015 ms | 0 ms |
| C | 1 | 1 | 0 | 0 ms | 20 ms | 1.025 ms | 0 ms |
| D | 1 | 1 | 0 | 0 ms | 20 ms | 1.065 ms | 0 ms |
| E | 2 | 2 | 0 | 0 ms | 40 ms | 1.065 ms | 0 ms |
| F | 3 | 3 | 1 | 0 ms | 60 ms | 1.065 ms | 0 ms |
| G | 7 | 3 | 1 | 0 ms | 140 ms | 1.115 ms | 20 ms |
| H | 7 | 3 | 1 | 0 ms | 140 ms | 1.155 ms | 20 ms |

Trong bảng dùng dấu chấm ngăn nhóm nghìn, ví dụ `1.015 ms` là một nghìn không trăm mười lăm mili giây. Mã giữ mọi thời lượng bằng microsecond để không phụ thuộc định dạng hiển thị.

- **A → B:** một giây pause không trở thành nợ phải mô phỏng khi tiếp tục. Phần 15 ms trước pause vẫn còn vì hợp đồng chọn bảo toàn phần dư.
- **B → C:** chỉ 10 ms mới được nhân `0,5`, tạo 5 ms; cộng với 15 ms cũ vừa đủ một tick 20 ms. Không nhân lại phần cũ.
- **D → E → F:** mỗi lời gọi debug tạo một tick, nhưng không tăng thời gian quan sát, không rút bộ tích lũy và không khôi phục đầu vào giữ đã xóa.
- **F → G:** 50 ms ở `2×` yêu cầu 100 ms mô phỏng. Ngân sách chỉ cho bốn tick, tức 80 ms; 20 ms còn lại được ghi là đã bỏ. Đó là mất thời gian có chủ đích, không phải mô phỏng 100 ms bằng bốn tick.
- **G → H:** scale bằng 0 không cấp thêm tick. Handle debug đã giải phóng không còn quyền tạo bước.

### Hai sổ thời gian không được cộng lẫn

Sổ khoảng thời gian quan sát:

```text
wallUs = acceptedWallUs + inactiveWallUs + clampedWallUs
```

Sổ nhu cầu mô phỏng tự động:

```text
generatedUs = autoTicks × H_US + droppedUs + accumulatorUs
simUs = (autoTicks + manualTicks) × H_US
```

`scaleRemainder` là phần dưới một microsecond mô phỏng được giữ theo mẫu số 1000. Nếu cần đối chiếu tới cấp ấy, giữ từng tích `accepted × scale` hoặc dùng tổng tử số; không giả vờ số nguyên `generatedUs` đã chứa phần lẻ. Ví dụ nhận `1 µs` với scale 500 hai lần sẽ tạo `0 µs` rồi `1 µs`, không mất cả hai phần nửa.

`clampedWallUs` nằm trên đơn vị thời gian thực; `droppedUs` nằm trên đơn vị thời gian mô phỏng. Không cộng chúng thành một cột rồi ghi chung là “thời gian lag”. Khi scale khác 1, phép cộng ấy còn sai cả ý nghĩa đơn vị.

### Vì sao chọn các thiết kế này?

1. **Giữ bước cố định:** cùng một tick có cùng độ dài trong chạy thường, slow motion và debug. Ta thay lịch cấp bước thay vì âm thầm đổi luật cập nhật.
2. **Handle thay boolean:** mỗi chủ sở hữu giải phóng đúng quyền mình đã nhận. Menu đóng không giải phóng quyền mất tiêu điểm; handle đã giải phóng không thể được dùng để bước debug.
3. **Tách đầu vào debug:** một bước có dữ kiện riêng và không thay đổi `heldRight`. Điều này tránh việc nhấn bước một lần rồi nhân vật tiếp tục chạy sau khi bỏ pause.
4. **Ghi phần thời gian bị bỏ:** giới hạn bù tick giúp cuộc gọi bị chặn không kéo dài không giới hạn, nhưng không biến mất chi phí về thời gian game. Sổ ghi làm lựa chọn ấy nhìn thấy được.
5. **Luật xác nhận sự kiện:** nhặt kiện tăng điểm ở lõi; renderer không được tăng điểm khi phát xong hoạt ảnh. Gọi tiếp các tick sau đó không nhận cùng kiện lần nữa.

### Các nhánh biên phải đọc được

- Pause khi tích lũy chưa đủ tick không làm mất phần đó; thay đổi chính sách sang xóa phần dư phải được ghi như một loại bỏ có chủ đích khác.
- `frame(0)` không thực thi bước đang pause. Khi chạy bình thường, phần tích lũy đã được giữ dưới một tick nên cũng không tự tạo một bước từ hư không.
- Scale âm, phân số ngoài định dạng phần nghìn, `NaN` và thời gian âm bị từ chối trước khi thay đổi các bộ đếm.
- Một debug handle và một focus handle cùng tồn tại thì không thể bước thủ công. Muốn điều tra khi mất tiêu điểm, cần một chế độ debugger được đặc tả riêng, không lén bỏ qua kiểm tra.
- Một triệu tick là cổng bảo vệ của phòng thử. Khi chạm cổng, lời gọi tạo thêm tick thất bại trước khi ghi thời gian của frame, không trả snapshot trông như cập nhật một nửa.
- Phần sự kiện nằm trong packet của đúng lời gọi. `snapshot()` sau đó không tự phát lại lịch sử thưởng; hệ thống tiêu thụ vẫn cần chính sách idempotent nếu chính nó lưu và phát lại packet.

## 5. Ghép vào engine mà không trộn quyền điều khiển

### Không để engine và bộ debug cùng tự chạy vật lý

Mô hình ở trên sở hữu toàn bộ hàm `advanceWorld`; engine thật có thể sở hữu lịch vật lý, animation và thứ tự callback. Khi dùng mô phỏng vật lý thủ công, phải xác định đường tự động nào đã tắt, logic trước/sau vật lý được gọi ở đâu và ai phát sự kiện kết thúc bước. Nếu đường tự động vẫn hoạt động, mỗi lần nhấn bước có thể cộng thêm một lần ngoài tick engine bình thường.

Theo [tài liệu Unity 6.0 về `Physics.Simulate`](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/simulate), gọi mô phỏng vật lý không tự thay thế mọi callback game. Vì thế một nút debug cần điều phối cả hợp đồng bước của dự án, không chỉ gọi hàm vật lý rồi coi là xong. Mẫu Node minh họa việc cùng dùng một pipeline, chưa xác minh một cấu hình Unity native cụ thể.

Trong [tài liệu Unity 6.0 về `Time.timeScale`](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale), hệ số thời gian ảnh hưởng lịch `FixedUpdate` và các coroutine chờ theo thời gian game; điều chỉnh `fixedDeltaTime` hay không là lựa chọn theo mục tiêu. Không chuyển nguyên công thức hệ số của phòng thử sang engine rồi nhân thêm lần nữa vào `deltaTime` vốn đã chịu scale.

Với [Godot: Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html), trạng thái pause của cây và `process_mode` quyết định phạm vi xử lý của node, trong khi signal vẫn có thể chạy hàm được kết nối. Một menu cần tiếp tục nhận thao tác không nên kế thừa vô tình chế độ dừng của gameplay. Đồng thời, callback hoặc signal còn chạy vẫn phải kiểm tra quyền sửa luật của phiên.

### Đồng hồ bên ngoài phải có biên hiệu lực

Một adapter khái niệm có thể giữ `lastUs` và thực hiện:

```text
advanceTo(nowUs):
    kiểm tra nowUs không lùi
    nếu chưa có mốc: lưu mốc, chưa cấp khoảng mô phỏng
    nếu đã có mốc: gọi frame(nowUs - lastUs), rồi lưu mốc mới

khi đổi scale ở nowUs:
    advanceTo(nowUs) bằng chế độ cũ
    setScale(scaleMới)

khi bắt đầu pause ở nowUs:
    advanceTo(nowUs) bằng chế độ cũ
    giữ lại handle từ acquirePause(lýDo)

khi kết thúc pause ở nowUs:
    advanceTo(nowUs) khi handle vẫn còn hiệu lực
    releasePause(đúngHandle)
```

Nếu không thể gọi `advanceTo` trong handler, dùng hàng chờ có timestamp và chia khoảng theo các biên. Với hệ thống đa luồng, biên này cần một nơi áp dụng có thẩm quyền; không để hai thread cùng sửa accumulator.

[MDN về `requestAnimationFrame`](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame) lưu ý callback có thể ngừng ở tab nền. Do đó sự vắng mặt của frame không phải tín hiệu đã dừng thế giới đúng cách. Khi nhận sự kiện tab ẩn, có thể giữ handle focus và chốt mốc; lúc hiện lại, chốt khoảng trong lúc quyền focus vẫn còn hoặc đặt mốc mới theo chính sách đã chọn. Không biến toàn bộ thời gian đi khỏi tab thành một delta gameplay khổng lồ.

Nếu khôi phục bằng cách đặt mốc mới và bỏ qua khoảng ẩn, ghi rõ đó là **bỏ khoảng ngoài phạm vi quan sát**, không đưa số ấy vào sổ `wallUs` như thể đã xử lý. Sổ của phòng thử chỉ bao gồm khoảng thật sự truyền cho `frame`.

### Nội suy và hiển thị trong chế độ debug

Khi đang chạy, renderer có thể nội suy hai snapshot theo phần dư để chuyển động nhìn mượt. Khi pause và bước từng tick, nên có lựa chọn hiển thị snapshot hiện tại trực tiếp. Nếu vẫn hiển thị giữa hai trạng thái cũ, người gỡ lỗi có thể tưởng một bước chưa xảy ra hoặc chỉ xảy ra một phần.

Không sửa vị trí nguồn của vật lý bằng tọa độ nội suy để “đưa hình về đúng chỗ”. Nội suy là lựa chọn trình bày. Nếu chọn reset cặp snapshot sau bước debug, cập nhật cache của renderer, không phát một bước luật thứ hai.

Âm thanh cũng cần hợp đồng riêng. Bước debug có thể cho phép nghe tín hiệu của một lần nhặt, hoặc mặc định không phát để tránh ồn khi phân tích. Dù chọn gì, không để âm thanh phát xong mới cộng điểm, và không kéo dài thời gian luật chỉ vì âm thanh đang phát.

## Lỗi thường gặp và cách sửa

**Giảm vận tốc nhưng giữ nguyên mọi timer.** Hình ảnh giống slow motion nhưng thời hạn nhiệm vụ vẫn chạy bình thường. Cách sửa là gán đồng hồ cho từng timer và thử cùng một hành vi ở nhiều scale. Một số thời hạn cần không chịu scale, nhưng phải ghi rõ lý do.

**Đóng menu rồi đặt pause về false vô điều kiện.** Việc mất tiêu điểm hoặc một hộp thoại khác vẫn còn nhưng trò chơi đã chạy. Giữ quyền riêng theo chủ sở hữu và thử cả hai thứ tự đóng.

**Nhấn bước bằng cách bỏ pause một frame.** Kết quả phụ thuộc số tick phát sinh ở frame ấy. Gọi đường cập nhật mô phỏng đúng một tick và xác nhận số tick tăng đúng một.

**Vừa cấp một tick debug vừa trừ accumulator.** Thời gian tích lũy trước pause bị tiêu hai lần hoặc biến mất. Chọn rõ bước thủ công dùng thời gian mới hay tiêu nợ; mẫu dùng thời gian mới và có cột đếm riêng.

**Tiếp tục với đầu vào giữ từ trước pause.** Người chơi đang đóng menu nhưng nhân vật tự chạy. Xóa trạng thái giữ theo chính sách, xử lý thao tác thả, và yêu cầu input mới khi gameplay hoạt động lại.

**Áp dụng scale mới cho cả khoảng cũ.** Thay đổi ở giữa khoảng được tính sai thời gian. Chốt ở biên điều khiển hoặc ghi timestamp của yêu cầu rồi chia khoảng.

**Không ghi phần bị clamp hoặc bỏ vì quá tải.** Báo cáo “chạy 2×” trong khi thực tế chỉ cấp một phần tick yêu cầu. Đối soát thời gian nhận, thời gian sinh ra, thời gian thực thi, phần dư và phần bỏ riêng biệt.

**Cho callback tải hoặc UI sửa luật dù đã pause.** Một flag ở vòng chính không chặn mọi đường thay đổi. Quyền mutation của lõi và danh tính phiên phải được kiểm tra tại ranh giới nhận kết quả, không chỉ ở renderer.

## Bài thực hành

### Bài 1. Dư thời gian qua pause và bước debug

Tạo một `PauseLab` mới, giữ scale 1000. Thực hiện tuần tự:

1. `setRight(true)`, rồi `frame(12_000)`.
2. Giữ handle pause `debug`, rồi `frame(500_000)`.
3. Gọi `step` với handle đó và `{right: true, collect: false}`.
4. Giải phóng handle. Không gửi lại lệnh giữ hướng. Gọi `frame(8_000)`.

Hãy lập bảng `tick`, `x`, `accumulatorUs`, `simUs`, `autoTicks`, `manualTicks` sau từng bước. Giải thích tại sao bước cuối có tick nhưng nhân vật không đi thêm. Nêu tổng thời gian quan sát và phần không cấp cho mô phỏng.

### Bài 2. Hai loại giới hạn thời gian ở tốc độ cao

Tạo lab mới, gọi `setScale(2000)` rồi `frame(150_000)`. Không có input di chuyển. Hãy tính:

- Thời gian thực được nhận và bị clamp.
- Thời gian mô phỏng được sinh.
- Số tick thực thi, thời gian mô phỏng thực thi, phần bỏ và phần dư.
- Hai phương trình đối soát của mẫu.

Sau đó gọi thêm `frame(10_000)` ở cùng scale. Tính lại tổng tick, `simUs`, `generatedUs` và `droppedUs`. Không dùng thời gian từng bị bỏ để bù vào lời gọi sau.

### Bài 3. Nhiều quyền pause và lệnh debug có phạm vi

Tạo lab mới. Nhận handle `debug`, nhận tiếp handle `menu` và đặt scale 0. Xét các thao tác:

1. `step(debug, {right: true, collect: false})` khi cả hai handle còn tồn tại.
2. Giải phóng menu, rồi gọi lại `step` với cùng dữ kiện.
3. Gọi `frame(100_000)` trong lúc debug vẫn giữ pause.
4. Giải phóng debug hai lần; sau đó gọi `step` với handle cũ.

Nêu thao tác nào bị từ chối, trạng thái thế giới cuối cùng và giá trị `manualTicks`, `autoTicks`, `inactiveWallUs`. Sau khi giải phóng mọi handle, scale vẫn bằng 0; cần làm gì để tự động mô phỏng tiếp? Giải thích vì sao “không có pause handle” chưa đủ để nói thế giới đang chạy.

### Bài 4. Phần dưới một microsecond qua nhiều chế độ

Dùng một lab mới, không dùng lại trạng thái của ba bài trên. Mọi số truyền cho `frame` sau đây có đơn vị **microsecond**; số 1 là 1 µs, không phải 1 ms. Giữ nguyên bước 20.000 µs và các chính sách của lớp `PauseLab`:

1. Đặt scale 500 rồi gọi `frame(1)`.
2. Nhận handle `debug`; gọi `step(debug, {right: true, collect: false})`.
3. Nhận thêm handle `focus`, gọi `frame(1_000_000)`, rồi thử lại một bước debug. Bắt lỗi để dấu vết tiếp tục.
4. Giải phóng focus; gọi một bước debug đi phải nhưng không nhặt. Sau đó giải phóng debug.
5. Đặt scale 1500; gửi `setRight(true)` và `requestCollect()`, rồi gọi `frame(13_333)`.
6. Gọi tiếp `frame(1)`, không gửi thêm yêu cầu nhặt.
7. Đặt scale 0, gọi `frame(20_000)`, rồi thử bước bằng handle debug đã giải phóng. Bắt lỗi.

Nộp bảng sau mỗi bước gồm tick, ô, điểm, `accumulatorUs`, `scaleRemainder`, auto/manual. Chỉ ra packet nào chứa `ParcelCollected`. Tính hai sổ thời gian cuối cùng và giải thích vì sao phần dư từ scale 500 được giữ qua pause rồi kết hợp với phần thời gian mới ở scale 1500, chứ không bị nhân lại. Cuối cùng liệt kê bốn ca hồi quy bảo vệ quyền bước, phép cấp điểm và việc bảo toàn phần lẻ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Lệnh giữ hướng được xóa khi nhận handle debug. Một bước thủ công nhận `right: true` riêng nhưng không khôi phục trạng thái giữ.

| Sau bước | Tick | x | Tích lũy µs | simUs | Auto | Manual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 12.000 | 0 | 0 | 0 |
| 2 | 0 | 0 | 12.000 | 0 | 0 | 0 |
| 3 | 1 | 1 | 12.000 | 20.000 | 0 | 1 |
| 4 | 2 | 1 | 0 | 40.000 | 1 | 1 |

Bước cuối nhận thêm 8.000 µs, đủ với 12.000 µs cũ để cấp tick tự động. Input đã xóa nên x giữ ở 1. Tổng thời gian quan sát là 520.000 µs; `inactiveWallUs = 500.000`, `acceptedWallUs = 20.000`, clamp bằng 0. Thời gian sinh tự động chỉ 20.000 µs; 20.000 µs còn lại trong `simUs` đến từ bước thủ công.

**Bài 2.** Lần đầu nhận 100.000 µs thực và clamp 50.000 µs. Scale 2 tạo 200.000 µs nhu cầu mô phỏng. Bốn tick chạy 80.000 µs; 120.000 µs bị bỏ, dư bằng 0. Thế giới có tick 4 và `simUs = 80.000`.

```text
150.000 = 100.000 + 0 + 50.000
200.000 = 4 × 20.000 + 120.000 + 0
```

Lần sau 10.000 µs ở scale 2 tạo 20.000 µs, cấp một tick. Tổng tick 5, `simUs = 100.000`, `generatedUs = 220.000`, `droppedUs = 120.000`. Phần bỏ không phải khoản nợ nên không được dùng lại.

**Bài 3.** Lần bước đầu bị từ chối vì debug không phải quyền pause duy nhất; không có cập nhật một phần. Khi menu được giải phóng, bước debug hợp lệ dù scale bằng 0: tick 1, x 1, chưa nhặt, điểm 0. `frame(100_000)` chỉ ghi thời gian không cấp cho mô phỏng. Giải phóng debug lần đầu trả `true`, lần sau `false`; bước bằng handle đã hết hiệu lực bị từ chối.

Cuối cùng `manualTicks = 1`, `autoTicks = 0`, `inactiveWallUs = 100.000`, `simUs = 20.000`. Cần đặt scale dương để lần frame tiếp theo có thể sinh thời gian tự động. Pause là một điều kiện chặn; scale bằng 0 là một điều kiện khác. Hai điều kiện được kiểm tra độc lập.


**Bài 4.** `scaleRemainder` lưu tử số còn lại của phép chia cho 1000, không phải microsecond nguyên. Giá trị 500 biểu diễn nửa microsecond mô phỏng đã sinh nhưng chưa đủ để ghi vào `generatedUs`. Bước thủ công không sử dụng tử số này.

| Sau bước | Tick | x | Điểm | Tích lũy µs | Phần dư / 1000 | Auto | Manual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 | 0 | 0 | 0 | 500 | 0 | 0 |
| 2 | 1 | 1 | 0 | 0 | 500 | 0 | 1 |
| 3, kể cả bước bị từ chối | 1 | 1 | 0 | 0 | 500 | 0 | 1 |
| 4 | 2 | 2 | 0 | 0 | 500 | 0 | 2 |
| 5 | 3 | 3 | 1 | 0 | 0 | 1 | 2 |
| 6 | 3 | 3 | 1 | 1 | 500 | 1 | 2 |
| 7, kể cả handle cũ | 3 | 3 | 1 | 1 | 500 | 1 | 2 |

Ở bước 5, tử số là `13.333 × 1500 + 500 = 20.000.000`; chia 1000 sinh đúng 20.000 µs, đủ một tick. Khoản 500 từ bước 1 đã là phần **thời gian mô phỏng**, nên chỉ cộng vào tử số, không nhân thêm 1500. Tick đó đi từ ô 2 tới ô 3 và nhặt kiện: chỉ packet của `frame(13_333)` có một sự kiện. Các bước debug trước đó chưa tới ô 3, bước 6 chưa đủ tick, còn bước 7 bị chặn. `snapshot()` không phát lại sự kiện cũ.

Cuối cùng `generatedUs = 20.001`, `accumulatorUs = 1`, `scaleRemainder = 500`; một nửa microsecond còn lại chưa nằm trong `generatedUs`. Hai sổ trên đơn vị microsecond nguyên là:

`wallUs = 1.033.335 = 13.335 accepted + 1.020.000 inactive + 0 clamped`.

`generatedUs = 20.001 = 1 × 20.000 auto + 0 dropped + 1 accumulator`.

`simUs = (1 auto + 2 manual) × 20.000 = 60.000`. Không thể lấy `wallUs × scale hiện tại` để thay thế một trong hai sổ: các khoảng đã dùng scale khác nhau và có khoảng bị pause.

Bốn ca hồi quy cụ thể:

- Lưu snapshot trước lần `step` có hai handle; lỗi phải để toàn bộ snapshot bằng trước đó, kể cả sổ thời gian.
- Sau giải phóng debug, dùng lại handle phải lỗi và không tạo tick dù scale đã là 0.
- Sau packet nhận kiện, gọi các tick đi/nhặt tiếp trong cùng phiên; điểm vẫn 1, không phát `ParcelCollected` lần hai.
- Hai nửa microsecond ở hai lời gọi có thể cộng thành một microsecond; chèn pause hoặc bước debug giữa chúng không làm mất hoặc nhân phần lẻ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao dừng renderer hoặc đặt scale 0 chưa đủ chứng minh toàn bộ ứng dụng đã pause?
2. Vì sao mẫu giữ bước mô phỏng 20 ms khi chạy 0,5×, thay vì tự thay nó thành 10 ms?
3. Có thể cộng `clampedWallUs` và `droppedUs` rồi gọi tổng ấy là thời gian thực bị mất không? Vì sao?
4. Vì sao giải phóng handle menu không được giải phóng luôn quyền mất tiêu điểm, và handle debug cần điều kiện riêng?
5. Khi hệ số đổi giữa hai mốc thời gian, adapter cần làm gì để không áp dụng lựa chọn mới ngược về quá khứ?
6. Vì sao gọi `Physics.Simulate` hoặc đợi hoạt ảnh kết thúc không thể tự thay thế một pipeline bước debug đầy đủ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Renderer chỉ trình bày; timer, I/O và máy chủ có thể vẫn tiến. Scale 0 chỉ chặn những đồng hồ thực sự dùng scale; cần bảng phạm vi và kiểm soát quyền sửa luật ở mọi ranh giới liên quan.
2. Mẫu thay lịch cấp tick để cùng một bước giữ nguyên nghĩa đối với luật, timer và sai số của phép cập nhật. Đổi cả kích thước bước là một chính sách khác cần đánh giá riêng, không tự suy ra từ slow motion.
3. Không. Clamp đếm khoảng thực không nhận; drop đếm nhu cầu trên đồng hồ mô phỏng không thực thi. Khi scale khác 1, chúng không có cùng ý nghĩa; phải giữ hai sổ và quy tắc chuyển đổi rõ ràng.
4. Mỗi handle là quyền của một chủ sở hữu; đóng menu không có bằng chứng focus đã trở lại. Mẫu chỉ cho bước khi debug là handle pause duy nhất, để không vượt qua menu hoặc trạng thái mất tiêu điểm còn hiệu lực.
5. Chốt khoảng tới mốc đổi bằng chế độ cũ rồi áp chế độ mới, hoặc công bố biên tick/frame kế tiếp và xử lý tại đó. Một khoảng cắt qua hai chế độ không thể nhân chung với một hệ số mà vẫn giữ đúng hợp đồng hiệu lực tức thì.
6. Một lời gọi vật lý không tự gọi toàn bộ logic trước/sau và không tự điều phối input, sự kiện hay snapshot. Hoạt ảnh thuộc trình bày cũng không có quyền quyết định thưởng. Debug phải gọi đường luật có thứ tự và cấp đúng một tick; phần trình bày chỉ phản ánh kết quả.

</details>

## Checklist nghiệm thu điều khiển thời gian

- [ ] Có bảng xác định gameplay, UI, âm thanh, I/O và máy chủ dùng đồng hồ/phạm vi nào.
- [ ] Biên đổi scale và nhận/giải phóng pause chốt khoảng cũ đúng một lần.
- [ ] Mỗi chủ sở hữu giữ handle riêng; thử hai thứ tự đóng menu và focus đều không tiếp tục sớm.
- [ ] Handle đã giải phóng hoặc thuộc lab khác không tạo được bước debug.
- [ ] Một lần bước hợp lệ tăng đúng một tick 20 ms, không tăng wall time hoặc rút accumulator.
- [ ] Input giữ và yêu cầu nhặt tồn đọng bị xóa ở đúng biên đã công bố; tiếp tục cần input mới.
- [ ] Có phép thử scale 0, scale phân số và scale cao qua cùng một pipeline luật.
- [ ] Hai sổ wall/mô phỏng cân bằng, phần lẻ scale được giữ, clamp và drop được ghi ở hai đơn vị riêng.
- [ ] Một khoảng nền dài không biến thành loạt tick không giới hạn khi nhận lại tiêu điểm.
- [ ] Nhặt kiện cấp điểm một lần; renderer, âm thanh và phát lại packet không cấp lại quyền thưởng.
- [ ] Snapshot debug hiển thị trạng thái thật sau tick; các trường hợp chỉ thử bằng Node được phân biệt với xác minh engine native.

## Ghi nhớ trước khi thêm một chế độ thời gian

Một chế độ mới phải trả lời được bốn câu hỏi: phạm vi nào tiến, đồng hồ nào cung cấp thời gian, ai đang giữ quyền dừng và dữ kiện nào được phép áp dụng ở tick kế tiếp. Slow motion thay lịch thời gian, không thay thẩm quyền luật; bước debug phải đi cùng pipeline có thể kiểm chứng; tiếp tục không phải lời cho phép chạy bù mọi thứ đã trôi trong thế giới bên ngoài.

Khi kiểm thử, đừng chỉ quan sát nhân vật có đứng lại. Hãy đọc số tick, snapshot, sự kiện, input tồn đọng và sổ thời gian. Một trò chơi chỉ thực sự có pause đáng tin khi người phát triển giải thích được cả trạng thái đứng yên lẫn bước đầu tiên sau khi nó tiếp tục.

## Tài liệu tham khảo

- [Godot Engine — Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): đối chiếu phạm vi pause của cây, `process_mode` và signal; đọc đúng bản engine dự án dùng. Các quy tắc handle và bước debug của mẫu là thiết kế riêng của bài.
- [Unity 6.0 — Time.timeScale](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/time/timescale): tra scale, lịch cập nhật cố định và các công việc chờ thời gian game; không giả định mọi hệ thống tự chịu cùng một đồng hồ.
- [Unity 6.0 — Physics.Simulate](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/physics/simulate): tra giới hạn và trách nhiệm khi chủ động cấp bước vật lý, đặc biệt khác biệt với pipeline gameplay và callback.
- [MDN — Window.requestAnimationFrame()](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra timestamp, vòng đăng ký callback và hành vi tab nền để thiết kế biên lấy thời gian khi ứng dụng mất rồi nhận lại tiêu điểm.
