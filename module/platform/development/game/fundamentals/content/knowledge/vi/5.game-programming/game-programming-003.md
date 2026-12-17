# Tổ chức hàm, module và ranh giới trách nhiệm

> Trọng tâm của tổ chức mã game là xác định ai được quyết định luật, ai giữ trạng thái và ai chỉ trình bày kết quả. Nguyên tắc cốt lõi: chia theo trách nhiệm và chiều phụ thuộc, không chỉ chuyển một hàm dài thành nhiều tệp vẫn cùng sửa một biến toàn cục.

## Mục tiêu học tập

- Phân rã một tương tác của game thành đầu vào, quyết định luật, cập nhật phiên và trình bày.
- Viết hợp đồng hàm thể hiện dữ liệu vào, dữ liệu ra, tác dụng phụ và trường hợp bị từ chối.
- Thiết kế API module nhỏ với một nơi sở hữu trạng thái có thẩm quyền.
- Vẽ và kiểm tra chiều phụ thuộc để phát hiện vòng nhập hoặc sự phụ thuộc ngược từ luật vào giao diện.
- Kiểm thử cùng một lõi luật qua phiên điều khiển khác nhau mà không cần dựng cảnh hay phát âm thanh.

## 1. Một tính năng có nhiều việc, nhưng không phải mọi việc đều là luật

Giả sử người chơi nhấn nút giao kiện. Trong một bản đầu tiên, callback có thể làm tất cả việc sau:

1. Đọc phím hoặc nút giao diện.
2. Kiểm tra nhân vật đang ở trạm hay chưa.
3. Trừ lượt và bỏ kiện khỏi tay.
4. Quyết định thắng hoặc thua.
5. Cập nhật nhãn số lượt.
6. Phát âm thanh và bắt đầu hoạt ảnh.
7. Ghi một dòng vào nhật ký.

Viết cùng một chỗ có thể đủ cho một thử nghiệm rất ngắn. Vấn đề xuất hiện khi thêm gamepad, bản CLI để kiểm thử, hoặc thay hoạt ảnh. Nếu quy tắc thắng nằm trong callback của nút, đầu vào mới phải chép lại quy tắc. Nếu phần thưởng chỉ được cấp khi âm thanh kết thúc, một chi tiết trình bày đã có quyền quyết định kết quả ván chơi.

Một cách phân rã dùng được cho bài này:

| Trách nhiệm | Câu hỏi mà nó trả lời | Không nên tự quyết định |
| --- | --- | --- |
| Chuyển đổi đầu vào | Người chơi vừa yêu cầu hành động nào? | Hành động có hợp lệ theo trạng thái không |
| Lõi luật | Từ trạng thái và lệnh này, kết quả nào được phép xảy ra? | Màu nhãn, tên node hoặc thiết bị âm thanh |
| Chủ sở hữu phiên | Trạng thái hiện tại là gì, lệnh kế tiếp áp vào bản nào? | Cách ánh xạ phím hoặc câu thông báo tiếng Việt |
| Trình bày | Kết quả đã xác nhận cần được diễn đạt ra sao? | Trừ lượt, cấp thưởng hoặc đổi trạng thái thắng |
| Điểm ghép ứng dụng | Những phần trên được nối và khởi động thế nào? | Chép lại điều kiện hợp lệ của từng hành động |

Đây là cách chia cho một nguyên mẫu nhỏ, không phải yêu cầu mọi game phải có đúng năm lớp. Trong engine, một phần có thể là script, một phần là resource hoặc component. Điều cần giữ là quyền quyết định và hợp đồng, không phải tên thư mục.

### 1.1. Phân biệt hàm, module và đối tượng trong thế giới game

- **Hàm** biểu diễn một phép biến đổi hoặc một thao tác có hợp đồng cụ thể, chẳng hạn `reduce(state, command)`.
- **Module** gom các chi tiết phối hợp để thực hiện một trách nhiệm, đồng thời công bố một tập API mà nơi khác được phép dùng.
- **Đối tượng trong game** là thực thể của mô hình hoặc cảnh, chẳng hạn nhân vật, kiện hàng hoặc camera. Một đối tượng không mặc nhiên phải sở hữu mọi mã liên quan đến nó.

“Player” có thể xuất hiện trong luật di chuyển, hiệu ứng, lưu tiến trình và giao diện. Gom tất cả vào một lớp `Player` chỉ vì cùng nhắc đến người chơi sẽ tạo một điểm thay đổi quá lớn. Ngược lại, chia từng phép cộng thành một module riêng khiến việc đọc một hành động phải nhảy qua quá nhiều tệp.

Một ranh giới tốt giữ các chi tiết **cần cùng thay đổi** ở gần nhau và che các chi tiết mà phần còn lại không cần biết. Kích thước là tín hiệu để xem lại, không phải thước đo duy nhất.

## 2. Thiết kế hàm bằng hợp đồng trước khi chia tệp

Tên hàm nên cho biết điều nó thực hiện, nhưng tên không thay thế hợp đồng. Với một hàm quan trọng, hãy ghi rõ:

| Thành phần hợp đồng | Ví dụ trong game giao kiện |
| --- | --- |
| Đầu vào | Trạng thái hợp lệ và lệnh miền nghiệp vụ, không phải sự kiện bàn phím |
| Đầu ra | Kết quả chấp nhận hoặc từ chối, trạng thái sau xử lý và sự kiện đã xảy ra |
| Quyền thay đổi | Không sửa đối tượng đầu vào; trả trạng thái mới khi có hành động hợp lệ |
| Điều kiện biên | Ra ngoài đường, không có kiện, hết lượt, ván đã kết thúc |
| Tác dụng phụ | Không đọc đồng hồ, ghi tệp, vẽ giao diện hoặc phát âm thanh |
| Chính sách lỗi | Lệnh không hợp lệ là kết quả từ chối; trạng thái nội bộ hỏng là lỗi lập trình |

### 2.1. Tách tính toán khỏi thao tác với môi trường

Một hàm thuần trong phạm vi bài này chỉ quyết định từ dữ liệu được truyền vào và không thay đổi những gì nằm ngoài nó. Ví dụ:

```text
trạng thái + lệnh -> kết quả
```

Không phải mọi hàm trong game đều cần thuần. Đọc thiết bị, vẽ khung hình và lưu tệp đều có tác dụng phụ cần thiết. Lợi ích của việc tách là có thể kiểm tra quyết định của luật mà không phụ thuộc những tác dụng phụ ấy đang hoạt động hay không.

Nếu kết quả cần thời gian hoặc ngẫu nhiên, đưa giá trị cần dùng vào lệnh hoặc một phụ thuộc rõ ràng. Đừng để một hàm trông như phép tính lại âm thầm đọc `Date.now()` hay sinh số ngẫu nhiên bên trong. Với mô phỏng có tính tái lập, phải xác định cả nguồn, thứ tự tiêu thụ và cách ghi nhận dữ liệu này; chỉ truyền một hàm `random` chưa tự giải quyết toàn bộ vấn đề.

### 2.2. Không chia hàm theo số dòng một cách máy móc

Một hàm `checkAndSpendTurnsAndRenderAndSave()` chứa nhiều lý do thay đổi. Có thể tách phần quyết định ra khỏi phần trình bày và lưu trữ. Nhưng tách nó thành `step1()`, `step2()` và `step3()` rồi cho cả ba cùng đọc biến toàn cục không làm ranh giới rõ hơn.

Dấu hiệu nên tách:

- Một phần cần được kiểm thử bằng dữ liệu mà phần còn lại bắt buộc dựng engine.
- Hai nhóm thay đổi vì những quyết định khác nhau, chẳng hạn thay luật chi phí và thay cách đọc gamepad.
- Tên hàm cần nối nhiều hành động không cùng một hợp đồng bằng chữ “và”.
- Muốn hiểu hàm phải biết hàng loạt trạng thái toàn cục mà chữ ký không thể hiện.

Dấu hiệu có thể giữ chung:

- Các bước thực hiện một phép chuyển trạng thái nguyên vẹn và luôn cần cùng kiểm tra bất biến.
- Một helper chỉ làm rõ biểu thức ở một nơi, không phải API dùng chung thật sự.
- Tách ra làm lộ thêm cấu trúc nội bộ hoặc tạo nhiều tham số chỉ để nối lại những dữ liệu vốn thuộc cùng một khái niệm.

## 3. Module là ranh giới API, không chỉ là tên tệp

Trong ví dụ ECMAScript của bài, `export` xác định tên được công bố, còn `import` thể hiện phần mã phụ thuộc vào module khác. Một tệp `.mjs` được Node.js nhận là ES module; đường nhập tương đối trong ví dụ ghi đầy đủ phần mở rộng. Có thể tra cú pháp trong [MDN về JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules) và cách Node xử lý module trong [tài liệu ECMAScript modules](https://nodejs.org/api/esm.html).

Đặt mã trong module không tự làm dữ liệu bất biến. Nếu xuất một đối tượng có thể sửa, nơi nhập vẫn có thể sửa thuộc tính của đối tượng đó. `const` bảo vệ việc gán lại liên kết, không bảo vệ mọi thuộc tính lồng bên trong. Vì vậy API cần nói rõ dữ liệu trả về là bản sao, bản chỉ đọc hay chính đối tượng đang được sở hữu.

### 3.1. Một nơi ghi, nhiều nơi đọc

Với nguyên mẫu đơn luồng của bài:

- `session.mjs` giữ tham chiếu đến trạng thái hiện hành trong một closure.
- Chỉ `dispatch()` thay tham chiếu ấy, sau khi lõi luật trả kết quả.
- `snapshot()` trả một đối tượng phẳng đã đóng băng.
- Trình bày chỉ đọc dữ liệu; không được trừ lượt rồi gọi nó là “cập nhật nhãn”.

Đây không phải cơ chế phân quyền mạng hoặc bảo vệ dữ liệu trước mã độc. Nó là hợp đồng tổ chức mã trong một tiến trình. Khi đưa vào game trực tuyến, phải quyết định máy nào có thẩm quyền và các yêu cầu được xác minh ra sao; không thể coi closure ở máy khách là nguồn sự thật của máy chủ.

### 3.2. API nhỏ làm chi tiết nội bộ dễ thay đổi hơn

Lõi luật công bố `createInitialState()` và `reduce()`. Nó không cần xuất hàm kiểm tra `assertState()`, vị trí trạm hoặc mọi helper tạo sự kiện. Nếu những thứ đó được xuất chỉ để nơi khác tiện gọi, phần còn lại có thể bắt đầu phụ thuộc vào một quyết định nội bộ.

Cũng không nên giấu những dữ kiện mà hợp đồng thực sự cần. Nếu giao diện phải thể hiện hành động đang khả dụng, hãy thiết kế một query hợp lệ từ cùng luật. Đừng chép điều kiện rải rác vào từng nút, và cũng đừng bắt giao diện đọc cấu trúc private của reducer để tự suy ra.

Trong ví dụ, giao diện văn bản vẫn cho biết tập lệnh cố định. Khi một lệnh bị từ chối, nó diễn đạt mã lý do do lõi luật trả về. Bài chưa triển khai menu chỉ hiển thị hành động hợp lệ.

## 4. Chiều phụ thuộc và luồng dữ liệu là hai hình khác nhau

Ở thời điểm chạy, dữ liệu đi từ người chơi tới luật rồi tới đầu ra. Ở thời điểm tổ chức mã, mũi tên import lại cho biết module nào cần biết API của module nào. Một renderer nhận kết quả luật không có nghĩa lõi luật phải import renderer.

```mermaid
flowchart TD
    M["main.mjs: chọn môi trường"] --> A["app.mjs: nối các phần"]
    A --> I["input.mjs: phím thành lệnh"]
    A --> S["session.mjs: giữ trạng thái hiện hành"]
    A --> V["view.mjs: dữ liệu thành văn bản"]
    S --> R["rules.mjs: quyết định chuyển trạng thái"]
    T["test.mjs: kiểm chứng hợp đồng"] --> R
    T --> S
    T --> A
```

Mũi tên trong sơ đồ này là **phụ thuộc mã**. `view.mjs` không nhập `session.mjs` để lấy trạng thái toàn cục. `app.mjs` truyền dữ liệu cần hiển thị vào view. `rules.mjs` không có đường phụ thuộc ngược tới app, terminal hoặc engine.

### 4.1. Khi hai module muốn gọi lẫn nhau

Ví dụ luật muốn phát âm thanh, trong khi hệ âm thanh muốn đọc trạng thái luật để chọn hiệu ứng. Nếu nối cả hai chiều, cần xem lại loại thông tin đang đi qua:

- Luật có thể trả sự kiện `ParcelDelivered` thay vì gọi `playDeliverySound()`.
- Điểm ghép ứng dụng chuyển sự kiện ấy cho phần trình bày.
- Phần âm thanh có thể giữ trạng thái phát riêng, nhưng không được vì callback đã chạy mà cấp thêm một kiện.

Có thể dùng tín hiệu hoặc observer khi thực sự có nhiều nơi cần phản ứng. [Signals trong Godot](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html) là một cơ chế cụ thể để bên phát và bên nhận không cần nắm trực tiếp nhau. Tuy nhiên sự kiện không tự loại bỏ phụ thuộc: tên, dữ liệu, thời điểm phát và vòng đời đăng ký vẫn là hợp đồng phải quản lý.

Ví dụ dưới đây trả một mảng sự kiện đồng bộ thay vì dựng event bus. Không có nhiều người nghe hay nhu cầu phân phối bất đồng bộ nên thêm bus toàn cục sẽ làm khó truy vết hơn là giúp ích.

### 4.2. Không cần abstraction cho mọi thứ

`createGame({ draw, notify })` nhận hai hàm đầu ra. Đây là một điểm thay thế có mục đích: dùng terminal thật trong bản chạy mẫu và mảng bộ nhớ trong kiểm thử. Bài không tạo `IDrawFactoryManager` hay một service locator chứa toàn bộ hệ thống.

Một điểm ghép gọn có thể biết nhiều thành phần để nối chúng. Điều đáng tránh là mọi thành phần đều có quyền lấy mọi thứ từ điểm ghép. Với game lớn, cấu trúc theo tính năng cũng có thể hợp lý: giữ luật, dữ liệu và kiểm thử của một tính năng gần nhau, rồi tiếp tục tách adapter theo nhu cầu thực.

## 5. Ví dụ hoàn chỉnh: các module của “Giao gói đèn”

Đây là nguyên mẫu luật theo lượt với đầu ra terminal. Nó không mô phỏng vật lý, hoạt ảnh, lưu đĩa hoặc chơi mạng. Các con số là giả định dạy học riêng.

### 5.1. Luật và ranh giới cần giữ

Đường đi gồm bốn vị trí `0`, `1`, `2`, `3`. Người chơi bắt đầu ở `0`, có **5 lượt**. Kiện đèn chờ ở `1`, trạm nhận ở `3`.

- Đi sang ô kề hợp lệ mất 1 lượt.
- Nhặt kiện tại `1` khi kiện còn chờ mất 1 lượt.
- Giao kiện tại `3` khi đang mang kiện mất 1 lượt và thắng.
- Đi ra ngoài, nhặt sai chỗ, giao sai điều kiện hoặc lệnh sai không mất lượt.
- Sau một hành động hợp lệ, xét giao thành công trước khi xét hết lượt. Vì vậy giao đúng ở lượt cuối vẫn thắng.
- Không giao được mà lượt còn lại bằng 0 thì thua.
- Sau thắng hoặc thua, mọi lệnh bị từ chối; tạo phiên mới để chơi lại.

Chuỗi thắng tối thiểu: phải → nhặt → phải → phải → giao. Nó dùng đúng năm lượt, đủ để kiểm tra ưu tiên thắng sát hạn.

Cấu trúc tệp mà người học có thể tạo trong một thư mục thử riêng:

```text
giao-goi-den/
  rules.mjs
  session.mjs
  input.mjs
  view.mjs
  app.mjs
  main.mjs
  test.mjs
```

Sao chép từng khối theo đúng tên tệp bên dưới. Chạy bằng Node.js hỗ trợ ES modules, không cần cài gói phụ thuộc:

```sh
node main.mjs
node test.mjs
```

### 5.2. `rules.mjs`: luật không biết terminal tồn tại

Đối tượng trạng thái chỉ chứa dữ liệu phẳng, nên `Object.freeze()` ở đây đủ để ngăn sửa các trường được trả về. Nếu sau này thêm mảng hay object lồng, phải xét lại chính sách bản sao và đóng băng; không được suy rằng freeze một lớp đã bảo vệ toàn bộ cấu trúc.

```js
// rules.mjs
const TYPES = new Set(["MOVE", "PICK", "DELIVER"]);
const PHASES = new Set(["playing", "won", "lost"]);
const PARCELS = new Set(["waiting", "carried", "delivered"]);

function assertState(s) {
  if (!s || !Number.isInteger(s.position) ||
      s.position < 0 || s.position > 3 ||
      !Number.isInteger(s.turns) || s.turns < 0 || s.turns > 5 ||
      !PARCELS.has(s.parcel) || !PHASES.has(s.phase)) {
    throw new Error("Invalid internal state");
  }
  const won = s.parcel === "delivered";
  if ((s.phase === "won") !== won ||
      (won && s.position !== 3) ||
      (s.phase === "playing" && s.turns === 0) ||
      (s.phase === "lost" && s.turns !== 0)) {
    throw new Error("Broken state invariant");
  }
}

function result(state, accepted, reason, events = []) {
  return Object.freeze({
    state, accepted, reason,
    events: Object.freeze(events.map(e => Object.freeze(e)))
  });
}

export function createInitialState() {
  return Object.freeze({
    position: 0, turns: 5, parcel: "waiting", phase: "playing"
  });
}

export function reduce(state, command) {
  assertState(state);
  if (state.phase !== "playing") {
    return result(state, false, "GAME_ENDED");
  }
  if (!command || typeof command !== "object" ||
      !TYPES.has(command.type)) {
    return result(state, false, "BAD_COMMAND");
  }

  let position = state.position;
  let parcel = state.parcel;
  let event;

  if (command.type === "MOVE") {
    if (command.direction !== -1 && command.direction !== 1) {
      return result(state, false, "BAD_COMMAND");
    }
    const destination = position + command.direction;
    if (destination < 0 || destination > 3) {
      return result(state, false, "OUTSIDE");
    }
    position = destination;
    event = { kind: "Moved", to: position };
  } else if (command.type === "PICK") {
    if (parcel !== "waiting") {
      return result(state, false, "NO_PARCEL_TO_PICK");
    }
    if (position !== 1) {
      return result(state, false, "NOT_AT_PARCEL");
    }
    parcel = "carried";
    event = { kind: "ParcelPicked" };
  } else {
    if (parcel !== "carried") {
      return result(state, false, "NOT_CARRYING");
    }
    if (position !== 3) {
      return result(state, false, "NOT_AT_DEPOT");
    }
    parcel = "delivered";
    event = { kind: "ParcelDelivered" };
  }

  const turns = state.turns - 1;
  const phase = parcel === "delivered"
    ? "won"
    : turns === 0 ? "lost" : "playing";
  const next = Object.freeze({ position, turns, parcel, phase });
  assertState(next);
  const events = [event];
  if (phase !== "playing") events.push({ kind: "GameEnded", phase });
  return result(next, true, "OK", events);
}
```

`reduce()` trả cùng đối tượng trạng thái khi từ chối và đối tượng mới khi chấp nhận. Trong phạm vi API này, nơi gọi phải truyền trạng thái hợp lệ được tạo bởi lõi, không được tự dựng một object có dữ liệu bổ sung rồi chờ reducer giữ nguyên mọi trường ấy.

`assertState()` không chứng minh trạng thái có thể đạt tới từ màn ban đầu. Nó bảo vệ các điều kiện cấu trúc và quan hệ quan trọng mà ví dụ cần. Khi thêm chức năng khôi phục dữ liệu, cần một hợp đồng nạp riêng thay vì đưa thẳng JSON bất kỳ vào đây.

### 5.3. `session.mjs`: sở hữu tham chiếu hiện hành

```js
// session.mjs
import { createInitialState, reduce } from "./rules.mjs";

export function createSession() {
  let current = createInitialState();
  return Object.freeze({
    snapshot() {
      return current;
    },
    dispatch(command) {
      const outcome = reduce(current, command);
      current = outcome.state;
      return outcome;
    }
  });
}
```

Hai lần `createSession()` tạo hai phiên độc lập. Không có biến `current` xuất ở cấp module để tất cả màn chơi vô tình dùng chung. Phiên không biết chuỗi `"d"` là phím nào và không gọi `console.log()`.

### 5.4. `input.mjs`: phím chỉ tạo yêu cầu

```js
// input.mjs
const KEYS = Object.freeze({
  a: Object.freeze({ type: "MOVE", direction: -1 }),
  d: Object.freeze({ type: "MOVE", direction: 1 }),
  e: Object.freeze({ type: "PICK" }),
  f: Object.freeze({ type: "DELIVER" })
});

export function decodeKey(raw) {
  if (typeof raw !== "string") return null;
  const key = raw.trim().toLowerCase();
  return Object.hasOwn(KEYS, key) ? KEYS[key] : null;
}
```

Adapter chỉ kiểm tra cú pháp mà nó chịu trách nhiệm. Nó không kiểm tra đang ở trạm hay còn lượt. Nếu gắn gamepad, có thể tạo adapter khác sinh cùng lệnh `{ type: "DELIVER" }`, không phải chép nhánh giao kiện.

### 5.5. `view.mjs`: diễn đạt kết quả, không tạo kết quả

```js
// view.mjs
const PARCEL_LABEL = Object.freeze({
  waiting: "đang chờ", carried: "đang mang", delivered: "đã giao"
});
const PHASE_LABEL = Object.freeze({
  playing: "đang chơi", won: "thắng", lost: "thua"
});
const REASONS = Object.freeze({
  GAME_ENDED: "Ván đã kết thúc; tạo phiên mới để chơi lại.",
  BAD_COMMAND: "Lệnh không đúng hợp đồng.",
  OUTSIDE: "Không thể đi ra ngoài đường 0–3.",
  NO_PARCEL_TO_PICK: "Không còn kiện đang chờ để nhặt.",
  NOT_AT_PARCEL: "Kiện đang chờ ở vị trí 1.",
  NOT_CARRYING: "Bạn chưa mang kiện để giao.",
  NOT_AT_DEPOT: "Cần tới trạm ở vị trí 3 để giao."
});

export function describeState(state) {
  return `Vị trí=${state.position}; lượt=${state.turns}; ` +
    `kiện=${PARCEL_LABEL[state.parcel]}; ván=${PHASE_LABEL[state.phase]}`;
}

export function describeOutcome(outcome) {
  if (!outcome.accepted) return REASONS[outcome.reason];
  return outcome.events.map(event => {
    switch (event.kind) {
      case "Moved": return `Đã tới vị trí ${event.to}.`;
      case "ParcelPicked": return "Đã nhặt kiện.";
      case "ParcelDelivered": return "Đã giao kiện.";
      case "GameEnded": return `Kết quả: ${PHASE_LABEL[event.phase]}.`;
      default: return "Có thay đổi chưa được mô tả.";
    }
  }).join(" ");
}
```

Nhãn và câu chữ có thể đổi mà không phải đổi luật. Bảng `REASONS` diễn đạt lý do do reducer quyết định; nó không tự tính lại điều kiện giao. Khi mở rộng tập sự kiện hoặc mã lý do, phải cập nhật hợp đồng trình bày và kiểm thử tương ứng, không coi một chuỗi dự phòng là bằng chứng mọi sự kiện mới đã được hỗ trợ đầy đủ.

### 5.6. `app.mjs`: điểm phối hợp và chính sách lỗi đầu ra

```js
// app.mjs
import { createSession } from "./session.mjs";
import { decodeKey } from "./input.mjs";
import { describeState, describeOutcome } from "./view.mjs";

export function createGame({ draw, notify }) {
  if (typeof draw !== "function" || typeof notify !== "function") {
    throw new TypeError("draw and notify must be functions");
  }
  const session = createSession();
  let handling = false;

  function output(call, value, label, errors) {
    try {
      call(value);
    } catch (error) {
      errors.push(`${label}: ${String(error)}`);
    }
  }

  return Object.freeze({
    snapshot: () => session.snapshot(),
    start() {
      const errors = [];
      output(draw, describeState(session.snapshot()), "draw", errors);
      return Object.freeze(errors);
    },
    handleKey(raw) {
      if (handling) throw new Error("Reentrant input is not allowed");
      handling = true;
      try {
        const errors = [];
        const command = decodeKey(raw);
        if (command === null) {
          output(notify, "Phím hợp lệ: a, d, e, f.", "notify", errors);
          return Object.freeze({
            accepted: false, reason: "UNKNOWN_INPUT",
            state: session.snapshot(), errors: Object.freeze(errors)
          });
        }
        const outcome = session.dispatch(command);
        output(draw, describeState(outcome.state), "draw", errors);
        output(notify, describeOutcome(outcome), "notify", errors);
        return Object.freeze({
          accepted: outcome.accepted, reason: outcome.reason,
          state: outcome.state, errors: Object.freeze(errors)
        });
      } finally {
        handling = false;
      }
    }
  });
}
```

Chính sách của nguyên mẫu là **luật chốt trước, trình bày phản ánh sau**. Nếu callback `notify` ném lỗi, lượt đã chấp nhận không được hoàn tác. App trả danh sách lỗi để điểm gọi biết đầu ra có vấn đề. Trong game thật có thể bổ sung log hoặc thử trình bày lại; không được gọi lại lệnh giao kiện chỉ để phát lại âm thanh.

Lớp bọc này chỉ bắt lỗi đồng bộ. Nếu đầu ra trả Promise bị reject sau đó, đoạn `try/catch` trên không theo dõi Promise ấy. Hợp đồng trong bài yêu cầu hai callback đồng bộ. Thêm đầu ra bất đồng bộ là thay đổi API cần được thiết kế, không phải điều đã được ví dụ bảo đảm.

Cờ `handling` chặn việc callback đầu ra gọi lồng `handleKey()` trong cùng lượt. Nó không phải hàng đợi hay khóa đa luồng. `start()` chỉ vẽ trạng thái, không gửi lệnh; người tích hợp vẫn phải tránh đặt logic gameplay trong callback vẽ.

### 5.7. `main.mjs`: nơi chọn cách chạy

```js
// main.mjs
import { createGame } from "./app.mjs";

const game = createGame({
  draw: text => console.log(`[TRẠNG THÁI] ${text}`),
  notify: text => console.log(`[PHẢN HỒI] ${text}`)
});

game.start();
for (const key of ["d", "e", "d", "d", "f", "f"]) {
  console.log(`> ${key}`);
  const result = game.handleKey(key);
  if (result.errors.length > 0) console.error(result.errors);
}
```

Đây là kịch bản chạy tự động, không phải vòng đọc bàn phím tương tác. Có thể nối một vòng nhập terminal hoặc sự kiện UI vào `handleKey()` sau khi kiểm tra hợp đồng của môi trường đó.

Đường đi của năm lệnh đầu:

| Sau lệnh | Vị trí | Lượt còn lại | Kiện | Ván |
| --- | ---: | ---: | --- | --- |
| Bắt đầu | 0 | 5 | `waiting` | `playing` |
| `d` | 1 | 4 | `waiting` | `playing` |
| `e` | 1 | 3 | `carried` | `playing` |
| `d` | 2 | 2 | `carried` | `playing` |
| `d` | 3 | 1 | `carried` | `playing` |
| `f` | 3 | 0 | `delivered` | `won` |

Lệnh `f` thứ hai trả `GAME_ENDED`, không trừ thêm lượt và không tạo sự kiện giao mới. Bảng này xác định kết quả mong đợi, không phụ thuộc câu thông báo có viết hoa hay không.

### 5.8. `test.mjs`: kiểm tra từ các ranh giới đã công bố

```js
// test.mjs
import assert from "node:assert/strict";
import { createInitialState, reduce } from "./rules.mjs";
import { createSession } from "./session.mjs";
import { createGame } from "./app.mjs";
import { decodeKey } from "./input.mjs";

const start = createInitialState();
const outside = reduce(start, { type: "MOVE", direction: -1 });
assert.equal(outside.accepted, false);
assert.equal(outside.reason, "OUTSIDE");
assert.equal(outside.state, start);
assert.deepEqual(outside.events, []);

const first = reduce(start, { type: "MOVE", direction: 1 });
assert.equal(first.state.position, 1);
assert.equal(first.state.turns, 4);
assert.equal(start.position, 0);
assert.equal(start.turns, 5);
assert.throws(() => { first.state.turns = 99; }, TypeError);
assert.throws(() => reduce({ ...start, turns: -1 }, {}));

assert.deepEqual(decodeKey(" D "), { type: "MOVE", direction: 1 });
assert.equal(decodeKey("toString"), null);
assert.equal(decodeKey(null), null);

const left = createSession();
const right = createSession();
left.dispatch({ type: "MOVE", direction: 1 });
assert.equal(left.snapshot().position, 1);
assert.equal(right.snapshot().position, 0);

const frames = [];
const notices = [];
const game = createGame({
  draw: text => frames.push(text),
  notify: text => notices.push(text)
});
assert.deepEqual(game.start(), []);
assert.equal(frames.length, 1);
const beforeUnknown = game.snapshot();
assert.equal(game.handleKey("?").reason, "UNKNOWN_INPUT");
assert.equal(game.snapshot(), beforeUnknown);
for (const key of ["d", "e", "d", "d", "f"]) {
  assert.equal(game.handleKey(key).accepted, true);
}
assert.deepEqual(game.snapshot(), {
  position: 3, turns: 0, parcel: "delivered", phase: "won"
});
assert.match(notices.at(-1), /Đã giao kiện/);
const won = game.snapshot();
assert.equal(game.handleKey("f").reason, "GAME_ENDED");
assert.equal(game.snapshot(), won);

const lose = createGame({ draw() {}, notify() {} });
for (const key of ["d", "a", "d", "a", "d"]) lose.handleKey(key);
assert.equal(lose.snapshot().phase, "lost");
assert.equal(lose.snapshot().turns, 0);
assert.equal(lose.handleKey("e").reason, "GAME_ENDED");

const brokenOutput = createGame({
  draw() {},
  notify() { throw new Error("output unavailable"); }
});
const committed = brokenOutput.handleKey("d");
assert.equal(committed.accepted, true);
assert.equal(committed.state.position, 1);
assert.equal(committed.state.turns, 4);
assert.equal(committed.errors.length, 1);
assert.equal(brokenOutput.snapshot(), committed.state);

let nested;
const reentrant = createGame({
  draw() {},
  notify() { nested = reentrant.handleKey("d"); }
});
const outer = reentrant.handleKey("d");
assert.equal(nested, undefined);
assert.equal(outer.errors.length, 1);
assert.equal(reentrant.snapshot().position, 1);
assert.equal(reentrant.snapshot().turns, 4);

console.log("PASS: contracts, ownership, boundaries and output failures");
```

Bộ kiểm tra không cần nhập helper private của `rules.mjs`. Nó quan sát API mà nơi tích hợp cũng sử dụng. Lỗi đầu ra và lời gọi lồng được đưa vào kiểm thử vì đó là ranh giới cần một chính sách rõ ràng, không phải vì mọi game phải dùng chính cách bắt lỗi này.

### 5.9. Vì sao chọn các ranh giới này?

1. **Đầu vào không chứa luật giao kiện.** Đổi từ phím `f` sang gamepad không làm thay điều kiện thắng. Cùng lệnh miền nghiệp vụ đi qua cùng reducer.
2. **Một nơi giữ trạng thái hiện hành.** Mỗi session có closure riêng; callback trình bày không nhận quyền ghi trạng thái. Hai bản chơi thử không dùng chung lượt.
3. **Reducer tạo sự kiện sau khi quyết định.** `ParcelDelivered` chứng minh lệnh đã được chấp nhận. Nó không phải yêu cầu “hãy thử giao”, và phát lại thông báo không cấp lại kiện.
4. **Chi tiết môi trường được nối ở ngoài.** Lõi không phụ thuộc terminal; kiểm thử thay đầu ra bằng mảng hoặc callback lỗi mà không dựng engine.
5. **Lỗi không cùng loại được xử lý khác nhau.** Ra ngoài đường là một kết quả dự kiến; số lượt âm trong trạng thái nội bộ là vi phạm bất biến; lỗi đầu ra được ghi nhận nhưng không đảo ngược quyết định đã chốt.

### 5.10. Trường hợp biên cho thấy ranh giới có giá trị

| Tình huống | Phần chịu trách nhiệm | Kết quả cần quan sát |
| --- | --- | --- |
| Chuỗi phím lạ | Input/app | Không tạo lệnh miền, không mất lượt |
| Phím hợp lệ nhưng đi ra ngoài | Rules | `OUTSIDE`, trạng thái không đổi |
| Giao thành công khi còn 1 lượt | Rules | `won` với 0 lượt, không bị ghi đè thành `lost` |
| Hiển thị thông báo bị lỗi | App/adapter đầu ra | Trạng thái đã chốt được giữ; lỗi đầu ra được báo cho nơi gọi |
| UI muốn sửa lượt trong snapshot | API trạng thái | Không sửa được đối tượng phẳng đã đóng băng |
| Hai lần tạo session | Session | Trạng thái độc lập, không chia sẻ biến current |
| Callback đầu ra gọi lồng lệnh | App | Chặn lời gọi lồng, không xử lý thêm hành động |

Bài chưa kiểm tra tích hợp scene, layout, âm thanh thật hay độ đáp ứng phần cứng. Kết quả chạy lõi Node chỉ chứng minh những hợp đồng đã được kiểm tra trong môi trường đó.

## 6. Mở rộng từng trách nhiệm mà không làm mất nguồn sự thật

### 6.1. Thêm giao diện có hình ảnh

Renderer có thể nhận snapshot hoặc view model rồi vẽ vị trí nhân vật. Hoạt ảnh đi từ ô 0 tới 1 không cần trở thành nơi gán `position = 1`. Nếu luật đã chốt vị trí mà hoạt ảnh bị ngắt, renderer phải có cách dựng lại hình từ snapshot mới nhất.

Nếu một hành động chỉ được chấp nhận sau khi hoạt ảnh kết thúc, đó là **quyết định luật mới**. Cần mô hình hóa trạng thái như `moving` hoặc khóa hành động trong lõi, không lén phụ thuộc vào một callback vốn có thể không chạy khi đổi cảnh.

### 6.2. Thêm lưu tiến trình

Không để `reduce()` tự gọi lưu đĩa sau mỗi bước. Điểm phối hợp có thể lấy snapshot đã chốt rồi giao cho adapter lưu. Tuy nhiên cần trả lời trước:

- Snapshot nào được lưu và định dạng có phiên bản nào?
- Nếu ghi thất bại thì ván có tiếp tục không, giao diện nói gì?
- Có được khôi phục một ván đã thắng như thể chưa giao không?
- Ai kiểm tra dữ liệu nạp trước khi tạo session?

Ví dụ hiện tại không cung cấp API khôi phục. Không thể tự gán một JSON vào biến private rồi coi mọi bất biến đã được bảo đảm.

### 6.3. Thêm nhiều hệ thống và component

Khi nhân vật có di chuyển, va chạm, âm thanh và hiển thị phức tạp, có thể cần tách các phần theo component. Điều này không xóa nhu cầu xác định ai sở hữu dữ liệu dùng chung và thứ tự hệ thống cập nhật. Nguồn của tác giả [Game Programming Patterns: Component](https://github.com/munificent/game-programming-patterns/blob/master/book/component.markdown) hữu ích để xem cách tổ chức hành vi và các đánh đổi của việc phân rã.

Không cần chuyển một game nhỏ sang ECS chỉ vì muốn gọi cấu trúc là “sạch”. Hãy chứng minh lợi ích bằng một thay đổi cụ thể: thêm adapter mà không sửa luật, kiểm thử quy tắc không cần scene, hoặc tách hai nhóm thay đổi không liên quan.

### 6.4. Nhận diện `utils` và `manager` đang che giấu trách nhiệm

Tên `GameManager` hoặc `utils` không tự là sai. Nhưng nếu một module xử lý input, giữ inventory, phát âm thanh, điều khiển camera và lưu tệp, tên tổng quát có thể đang che nhiều hợp đồng khác nhau.

Thử viết một câu “module này sở hữu…” và “module này không được…”. Nếu không thể viết mà phải liệt kê mọi hệ thống trong game, hãy xem lại ranh giới. Ngược lại, đừng tách một helper riêng chỉ để tăng số tệp; API công bố càng nhiều thì phần cần duy trì càng rộng.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Chuyển mã sang nhiều tệp nhưng tất cả vẫn sửa `window.gameState` | Không rõ chủ sở hữu, thứ tự callback làm kết quả thay đổi | Chọn một API cập nhật và tìm mọi nơi ghi để thu về API đó |
| Để nút “Giao” tự kiểm tra và trừ lượt | Adapter gamepad phải chép luật, hai đường đi có thể khác nhau | Chỉ tạo lệnh; kiểm thử cả hai adapter đưa tới cùng kết quả reducer |
| Xuất trạng thái mutable rồi dặn UI đừng sửa | Hợp đồng chỉ tồn tại trong lời nhắc, lỗi khó truy vết | Chọn bản sao hoặc snapshot chỉ đọc; kiểm tra không sửa được dữ liệu có thẩm quyền |
| Cho luật import âm thanh để “tiện phát ngay” | Kiểm thử luật cần môi trường đầu ra, lỗi âm thanh ảnh hưởng gameplay | Trả sự kiện đã xác nhận rồi xử lý đầu ra ở ngoài |
| Tách mọi phép tính thành module dùng chung | API phình, chi tiết vốn đi cùng nhau bị tản ra | Giữ helper private và chỉ công bố khái niệm có người dùng thực |
| Bắt mọi lỗi rồi tiếp tục như lệnh đã thành công | Trạng thái hỏng bị che, người gọi không biết bước nào thất bại | Phân biệt từ chối dự kiến, vi phạm bất biến và lỗi đầu ra |
| Dùng event bus để mọi hệ thống tự tìm nhau | Dòng điều khiển và vòng đời đăng ký trở nên khó quan sát | Bắt đầu bằng lời gọi hoặc kết quả trả rõ ràng; thêm cơ chế phân phối khi có nhu cầu |

## Bài thực hành

### Bài 1. Phân loại trách nhiệm của tính năng hồi năng lượng

Một nguyên mẫu có số năng lượng từ 0 tới 6. Uống bình cộng 2 nhưng không vượt 6, tiêu thụ đúng một bình nếu người chơi còn bình và năng lượng chưa đầy. Đội đang có ba đoạn mã:

- Callback phím H kiểm tra số bình, cộng năng lượng và phát hiệu ứng.
- Nút cảm ứng “Hồi” cũng tự cộng năng lượng nhưng quên chặn khi đã đầy.
- HUD đọc năng lượng để hiển thị thanh.

Hãy đề xuất một lệnh miền, đầu vào/đầu ra của hàm luật và nơi có quyền giảm số bình. Liệt kê ba ca kiểm thử với số liệu cụ thể. Không cần triển khai renderer.

### Bài 2. Đọc dấu vết của các module hiện tại

Tạo session mới và gửi lần lượt `a`, `e`, `d`, `e`, `f`, `d`, `a`, `d`. Dùng `decodeKey()` rồi `dispatch()` cho mỗi phím. Điền trạng thái sau từng phím, mã lý do và danh sách sự kiện. Sau đó tạo session thứ hai và cho biết nó có bị ảnh hưởng không.

### Bài 3. Thay đầu ra mà không sửa luật

Dùng API `createGame()` hiện tại, nối `draw` vào một mảng `screens` và nối `notify` vào mảng `messages`. Chạy chuỗi thắng `d`, `e`, `d`, `d`, `f`. Yêu cầu:

- `snapshot()` cuối cùng phải đúng bảng trạng thái thắng.
- `messages` có đúng 5 thông báo của 5 lệnh; thông báo cuối có giao thành công và thắng.
- Khi tạo game thứ hai với `notify` luôn ném lỗi đồng bộ, lệnh `d` vẫn được chấp nhận, vị trí thành 1 và chỉ có một lượt bị tiêu.

Chỉ ra vì sao không được gửi lại `d` như một cách thử lại thông báo.

### Bài 4. Thiết kế hai adapter và đường thử lại đầu ra

Một nguyên mẫu mở rương có trạng thái ban đầu `{ key: 1, chest: "closed", coins: 0 }`. Lệnh `OPEN_CHEST` hợp lệ khi rương còn đóng và có một chìa. Nó tiêu một chìa, mở rương và cộng đúng 5 xu trong cùng một quyết định. Mở lại trả `ALREADY_OPEN`, không đổi trạng thái; không có chìa trả `NO_KEY`. Phím O và nút cảm ứng cùng yêu cầu lệnh này.

Nhóm muốn âm thanh tùy chọn: khi gọi phát âm thanh bị lỗi đồng bộ, vẫn giữ kết quả mở rương, lưu thông báo cần trình bày để có thể thử lại. Thử lại chỉ gọi adapter âm thanh với dữ liệu đã lưu, không gửi lại lệnh luật. Callback phát âm thanh không được sửa trạng thái gameplay; xử lý Promise hoặc lưu bền qua lần tắt ứng dụng nằm ngoài bài này.

Hãy nộp:

- Bảng tối đa năm module với API, dữ liệu được sở hữu và một việc không được làm; chỉ rõ chiều phụ thuộc.
- Bảng kết quả cho chuỗi: phím O mở rương nhưng âm thanh lỗi → thử lại âm thanh thành công → chạm nút mở lần nữa. Ghi trạng thái, số lần chấp nhận `OPEN_CHEST` và số lần gọi adapter âm thanh.
- Ít nhất bốn kiểm thử, gồm trường hợp không có chìa và hai phiên độc lập. Nêu khác biệt giữa việc thử lại đầu ra với việc gửi thêm một lệnh gameplay.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Lệnh miền có thể là `{ type: "USE_ENERGY_POTION" }`. Hàm luật nhận trạng thái gồm năng lượng và số bình, trả trạng thái cùng sự kiện hoặc lý do từ chối. Chủ sở hữu phiên chốt trạng thái do luật trả; phím H và nút cảm ứng đều chỉ tạo cùng lệnh. HUD đọc số năng lượng đã xác nhận. Ba ca: năng lượng 3/bình 1 → năng lượng 5/bình 0; năng lượng 5/bình 1 → năng lượng 6/bình 0; năng lượng 6/bình 1 → bị từ chối, vẫn 6/1. Cần kiểm tra thêm không có bình để tránh API chấp nhận từ một trạng thái khác điều kiện.

**Bài 2.** Bảng đúng theo chính sách của ví dụ:

| Phím | Vị trí | Lượt | Kiện | Ván | Lý do | Sự kiện |
| --- | ---: | ---: | --- | --- | --- | --- |
| `a` | 0 | 5 | `waiting` | `playing` | `OUTSIDE` | Rỗng |
| `e` | 0 | 5 | `waiting` | `playing` | `NOT_AT_PARCEL` | Rỗng |
| `d` | 1 | 4 | `waiting` | `playing` | `OK` | `Moved(to=1)` |
| `e` | 1 | 3 | `carried` | `playing` | `OK` | `ParcelPicked` |
| `f` | 1 | 3 | `carried` | `playing` | `NOT_AT_DEPOT` | Rỗng |
| `d` | 2 | 2 | `carried` | `playing` | `OK` | `Moved(to=2)` |
| `a` | 1 | 1 | `carried` | `playing` | `OK` | `Moved(to=1)` |
| `d` | 2 | 0 | `carried` | `lost` | `OK` | `Moved(to=2)`, `GameEnded(lost)` |

Session thứ hai vẫn ở 0/5/`waiting`/`playing` vì biến `current` thuộc mỗi lần gọi `createSession()`, không nằm ở phạm vi dùng chung của module.

**Bài 3.** Mỗi lệnh đã biết đi qua `dispatch()` một lần; sau đó app vẽ và tạo một thông báo. Có thể kiểm tra bằng `assert.equal(messages.length, 5)` và đối chiếu `snapshot()` theo bảng thắng, không chỉ tìm chữ “thắng” trong output. Khi `notify` lỗi, `errors` có một phần tử nhưng `accepted` vẫn đúng và trạng thái là 1/4/`waiting`/`playing`. Gửi lại `d` là gửi thêm hành động gameplay, nên có thể đi tới 2 và mất thêm lượt. Thử lại thông báo cần lưu hoặc tái tạo dữ liệu trình bày, không chạy lại lệnh.


**Bài 4.** Một thiết kế nhỏ giữ luật tách khỏi thiết bị và việc thử lại:

| Module | API và quyền sở hữu | Không được làm |
| --- | --- | --- |
| `rules` | `open(state) -> { accepted, reason, state, events }`; kiểm tra rương trước rồi kiểm tra chìa; tạo trạng thái mới và `ChestOpened` khi thành công | Không phát âm thanh, đọc phím hoặc giữ biến phiên toàn cục |
| `session` | `dispatch(command)`, `snapshot()`; mỗi phiên sở hữu tham chiếu trạng thái hiện hành | Không biết phím O hay tên tệp âm thanh |
| `input` | `fromKey("o")` và `fromTap("open")` trả cùng lệnh `OPEN_CHEST` | Không tự trừ chìa hoặc kiểm tra rương |
| `audio` | `play(cue)`; sở hữu thiết bị phát, có thể báo lỗi đồng bộ | Không cộng xu hoặc phát sinh lệnh mở rương |
| `app` | `handle(command)`, `retryAudio()`; nối session với audio và giữ một cue đang chờ của chính phiên | Không chép lại luật hợp lệ hoặc gọi dispatch từ retry |

Chiều phụ thuộc là `app -> input/session/audio` và `session -> rules`; luật không nhập app hay audio. Sau dispatch thành công, app lấy cue từ sự kiện đã xác nhận. Nếu phát lỗi, giữ cue để retry; khi thành công thì xóa cue chờ. Lệnh `ALREADY_OPEN` không phát lại cue thành công. Nếu muốn có âm báo từ chối, phải đặc tả riêng và sửa bảng đếm tương ứng.

| Bước | Trạng thái của phiên A | Lệnh mở được chấp nhận (lũy kế) | Lần gọi audio (lũy kế) | Cue chờ |
| --- | --- | ---: | ---: | --- |
| Bắt đầu | chìa 1, rương đóng, xu 0 | 0 | 0 | Không |
| Phím O, audio ném lỗi | chìa 0, rương mở, xu 5 | 1 | 1 | Có |
| Retry audio thành công | chìa 0, rương mở, xu 5 | 1 | 2 | Không |
| Chạm mở lần nữa | chìa 0, rương mở, xu 5; `ALREADY_OPEN` | 1 | 2 | Không |

Bốn nhóm kiểm thử tối thiểu: (1) cả hai adapter từ hai phiên mới riêng biệt đều tạo lệnh và kết quả mở 0/mở/5 giống nhau; (2) trạng thái 0/đóng/0 trả `NO_KEY`, không phát cue; (3) chuỗi lỗi–retry–mở lại cho đúng ba dòng bảng, xu vẫn 5, không hoàn tác sau lỗi audio; (4) A đã mở nhưng B vẫn 1/đóng/0, cue chờ A không xuất hiện trong B. Có thể thêm retry khi không còn cue phải không làm gì. Số lần thử phát tăng không đồng nghĩa số giao dịch luật tăng; gọi lại dispatch không phải cơ chế thử lại đầu ra, dù ví dụ này có luật chặn mở rương lặp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chia một callback thành năm tệp nhưng cùng sửa một biến toàn cục chưa tạo ra năm ranh giới trách nhiệm?
2. `const`, `export` và `Object.freeze()` có cùng bảo đảm một snapshot lồng sâu không thể bị sửa không? Giới hạn của từng thứ là gì?
3. Vì sao một mũi tên dữ liệu từ luật đến màn hình không buộc `rules.mjs` phải import module hiển thị?
4. Trong ví dụ, ra ngoài đường, trạng thái có lượt âm và callback thông báo ném lỗi khác nhau thế nào về chính sách xử lý?
5. Nếu thay callback `notify` đồng bộ bằng một hàm trả Promise, vì sao không thể coi `try/catch` đang có là đã xử lý xong lỗi đầu ra?
6. Một event bus hoặc một hệ component có tự xác định được chủ sở hữu trạng thái và thứ tự cập nhật không? Khi nào việc thêm chúng có lý do rõ ràng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Các tệp vẫn phụ thuộc quyền ghi dùng chung và thứ tự gọi, nên không có hợp đồng ngăn một phần thay quyết định của phần khác. Ranh giới cần xác định đầu vào/đầu ra và nơi duy nhất được chốt trạng thái, không chỉ đếm tệp.
2. `const` ngăn gán lại binding nhưng không ngăn sửa thuộc tính; `export` công bố tên cho module khác chứ không làm dữ liệu bất biến; `Object.freeze()` chỉ đóng băng chính đối tượng được truyền. Snapshot phẳng của bài dùng freeze một lớp được, còn object con cần chính sách sao chép/đóng băng thích hợp.
3. Luật có thể trả dữ liệu cho nơi phối hợp; app gọi view với dữ liệu ấy. Luồng kết quả lúc chạy khác với chiều import tĩnh, nên luật không cần biết màn hình tồn tại và vẫn kiểm thử riêng được.
4. Ra ngoài là từ chối dự kiến: cùng trạng thái, không mất lượt. Lượt âm là dữ liệu nội bộ vi phạm hợp đồng nên phát lỗi thay vì giả vờ xử lý thành công. Lỗi thông báo xảy ra sau chốt luật được app ghi nhận, không hoàn tác hành động và không tự chạy lại hành động.
5. Promise có thể reject sau khi callback đã trả về, ngoài phạm vi bắt ngoại lệ đồng bộ hiện tại. Muốn hỗ trợ cần hợp đồng mới về thời điểm hoàn tất, ghi nhận lỗi, chờ hay không chờ và retry; chỉ thêm `async` không tự quyết định những điều đó.
6. Không. Cả hai chỉ là cơ chế tổ chức/phân phối; vẫn phải quy định ai ghi dữ liệu, sự kiện có nghĩa gì và vòng đời kết nối. Thêm khi nhiều bên thực sự cần phản ứng độc lập hoặc các hành vi cần phân rã có thay đổi riêng, không chỉ để có tên kiến trúc mới.

</details>

## Checklist nghiệm thu ranh giới module

- [ ] Mỗi module có thể mô tả một trách nhiệm và một tập API mà nơi khác thực sự dùng.
- [ ] Input tạo lệnh miền, không chép điều kiện thắng, trừ lượt hoặc cấp phần thưởng.
- [ ] Có một nơi sở hữu tham chiếu trạng thái hiện hành của từng phiên.
- [ ] Lõi luật không nhập renderer, âm thanh, terminal, đồng hồ hoặc kho lưu trữ ngoài hợp đồng.
- [ ] Snapshot công bố có chính sách bản sao/bất biến đúng cả dữ liệu lồng nếu có.
- [ ] Lệnh bị từ chối không đổi trạng thái, không mất lượt và không sinh sự kiện thành công.
- [ ] Đã kiểm tra thành công ở lượt cuối và hành động gửi sau khi ván kết thúc.
- [ ] Hai phiên độc lập không dùng chung trạng thái hoặc hàng chờ đầu ra vô tình.
- [ ] Lỗi đầu ra và lời gọi lồng có kết quả quan sát được; không chạy lại luật để thử phát hiệu ứng.
- [ ] Các API đồng bộ/bất đồng bộ được ghi rõ; kiểm thử không tuyên bố bao phủ Promise khi chưa hỗ trợ.
- [ ] Mã mẫu chạy qua API công bố và sơ đồ import khớp với đường phụ thuộc thực tế.

## Ghi nhớ trước khi mở rộng nguyên mẫu

- Một tên tệp mới chưa tạo ra một ranh giới mới nếu quyền ghi và phụ thuộc vẫn như cũ.
- Hợp đồng phải nói rõ ai giữ dữ liệu hiện hành, ai được yêu cầu thay đổi và ai chỉ nhận kết quả.
- Có thể bắt đầu bằng hàm thuần, một closure sở hữu phiên và adapter nhỏ; không cần bộ khung kiến trúc lớn.
- Kết quả kiểm thử luật không thay cho kiểm tra tích hợp engine hoặc trải nghiệm người chơi. Nó tạo nền để những phép kiểm tra ấy không bị lẫn với lỗi quyết định cơ bản.

## Tài liệu tham khảo

- [MDN — JavaScript modules](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Modules): tra phạm vi module, cú pháp import/export và các khác biệt với script; dùng để đọc cơ chế ngôn ngữ trong ví dụ, không phải một quy định kiến trúc game.
- [Node.js — Modules: ECMAScript modules](https://nodejs.org/api/esm.html): tra cách bật ESM, phần mở rộng `.mjs` và đường import tương đối để chạy các tệp minh họa.
- [Node.js — Assert](https://nodejs.org/api/assert.html): tra các phép kiểm tra strict, đối chiếu sâu và kỳ vọng ngoại lệ dùng trong `test.mjs`.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): tham khảo một cơ chế kết nối bên phát sự kiện với bên phản ứng trong engine; ví dụ của bài cố ý không cần event bus.
- [Robert Nystrom — Component, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/component.markdown): nguồn của tác giả về phân rã hành vi đối tượng game; đọc thêm khi cân nhắc tách trách nhiệm thành component và các chi phí phối hợp đi kèm.
