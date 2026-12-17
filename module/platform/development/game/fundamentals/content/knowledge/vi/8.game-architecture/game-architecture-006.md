# Truyền sự kiện giữa các hệ thống với phụ thuộc rõ ràng

> Sự kiện giúp một hệ thống công bố điều đã xảy ra mà không gọi tên mọi hệ thống phản ứng với nó. Nguyên tắc cốt lõi là làm rõ ai quyết định luật, ai được phát, ai được nghe và sự kiện được xử lý vào thời điểm nào; đổi một lời gọi trực tiếp thành một tên chuỗi chưa tự tạo ra kiến trúc ít phụ thuộc.

## Mục tiêu học tập

- Phân biệt lệnh, sự kiện kết quả, truy vấn và yêu cầu tác dụng phụ trong một tương tác game.
- Vẽ riêng chiều phụ thuộc mã nguồn và chiều dữ liệu chạy qua các hệ thống.
- Đặc tả dữ liệu, thứ tự, thời điểm giao nhận và vòng đời của một sự kiện.
- Tổ chức điểm nối hệ thống để luật chơi không cần tìm HUD, bộ âm thanh hoặc đối tượng toàn cục.
- Kiểm tra trường hợp observer lỗi, tháo kết nối, hàng chờ đầy và sự kiện thuộc phiên cũ.

## 1. Một thông điệp không tự xóa quan hệ phụ thuộc

Xét hành vi nhặt một kiện thư trong game nhỏ. Một cách triển khai ban đầu là cho đối tượng kiện thư gọi liên tiếp:

```text
player.addParcel()
score.addPoints(10)
hud.refresh()
audio.playPickup()
quest.advance()
```

Vấn đề không chỉ là số dòng. Đối tượng này cần biết nơi giữ trạng thái người chơi, bộ điểm, HUD, âm thanh và nhiệm vụ. Khi đổi màn, một trong các đối tượng có thể chưa sẵn sàng hoặc đã đóng. Khi âm thanh ném lỗi, các lời gọi phía sau có thể không chạy. Khi nhiệm vụ và bộ điểm cùng tự hiểu ý nghĩa của lần nhặt, hai nơi có thể đưa ra kết luận khác nhau.

Thay tất cả bằng `GlobalBus.emit("pickup", player)` có thể bỏ bớt tên class, nhưng vẫn còn các câu hỏi:

- `pickup` là yêu cầu nhặt hay bằng chứng đã nhặt thành công?
- Hệ thống nào thực sự xóa kiện và cấp quyền mang kiện?
- Listener được gọi ngay hay đợi cuối bước mô phỏng?
- Nếu listener giữ tham chiếu `player`, sau đó người chơi đổi phiên thì nó đọc trạng thái nào?
- Nếu không có listener, hành vi nhặt có còn đúng không?
- Ai tháo các kết nối của HUD cũ?

Một hệ thống dùng sự kiện vẫn phụ thuộc vào **hợp đồng dữ liệu**, **lịch xử lý**, **vòng đời**, đôi khi cả **sự có mặt của một dịch vụ**. Mục tiêu không phải xóa mọi phụ thuộc, mà là giới hạn chúng ở những quan hệ có thể nhìn thấy, kiểm tra và thay thế.

Trong bài này, phần luật có thẩm quyền xác nhận việc nhặt, giao kiện và điểm số. HUD, âm thanh và nhật ký chỉ phản ứng sau khi kết quả đã được xác nhận. Tắt các observer ấy không được đổi kết quả của một chuỗi lệnh hợp lệ.

### 1.1. Chọn cách giao tiếp theo câu hỏi

| Nhu cầu | Cơ chế phù hợp trong ví dụ | Ai chịu trách nhiệm trả lời? |
| --- | --- | --- |
| Người chơi muốn nhặt kiện | Lệnh `pick` gửi tới ứng dụng của phiên | Lõi luật chấp nhận hoặc từ chối |
| Cần biết điểm hiện tại khi HUD vừa mở | Truy vấn snapshot | Chủ sở hữu trạng thái |
| Kiện đã được giao và điểm đã đổi | Sự kiện `ParcelDelivered` | Nhà phát cam kết đó là kết quả đã xảy ra |
| Cần lưu bản game và báo thành công/thất bại | Lời gọi hoặc tác vụ có kết quả rõ ràng | Dịch vụ lưu và bên chờ kết quả |
| Có thể phát thêm một âm khi nhặt | Observer của `ParcelPicked` | Adapter âm thanh, không quyết định luật |

Lệnh có thể không thành công. Sự kiện kết quả không nên có nghĩa “mong rằng ai đó sẽ thực hiện”. Nếu hệ thống cần một câu trả lời để tiếp tục, giấu yêu cầu đó dưới dạng broadcast thường làm trách nhiệm khó theo dõi hơn.

`PlaySoundRequested` cũng có thể là một thông điệp hợp lệ giữa tầng trình bày và tầng âm thanh. Nhưng đó là yêu cầu thực hiện một tác dụng phụ, không phải sự kiện nghiệp vụ của lõi luật. Hãy đặt tên và tài liệu theo đúng loại hợp đồng, không ép mọi thông điệp thành một loại.

### 1.2. Khi lời gọi trực tiếp tốt hơn

Dùng lời gọi trực tiếp hoặc interface được truyền vào khi:

- Bên gọi cần kết quả ngay để quyết định một chuyển trạng thái.
- Chỉ có một chủ sở hữu chịu trách nhiệm cho thao tác đó.
- Thứ tự là một phần không thể tách của luật.
- Việc thiếu dịch vụ phải được phát hiện lúc khởi tạo, không phải lặng lẽ bỏ qua.

Ví dụ tính chi phí di chuyển là một hàm của luật, không cần phát `CalculateMovementCostRequested` rồi hy vọng một listener ghi đáp án vào biến chung. Tương tự, điều kiện hoàn thành nhiệm vụ bắt buộc phải rõ nơi đánh giá; không để nó phụ thuộc vào việc HUD có được dựng hay không.

## 2. Tách chiều phụ thuộc khỏi chiều thông báo

Một sơ đồ dữ liệu có thể đi từ input tới luật rồi tới HUD. Điều đó không bắt buộc file chứa luật phải import HUD.

Ta chọn bốn ranh giới cho nguyên mẫu:

| Thành phần | Được biết | Không được tự tìm |
| --- | --- | --- |
| Lõi luật | Trạng thái, lệnh và dữ liệu cấu hình | Bus toàn cục, node HUD, thiết bị âm thanh |
| Ứng dụng của phiên | Lõi luật và cổng đưa kết quả vào hàng chờ | Chi tiết vẽ chữ hoặc phát âm |
| Observer | Hợp đồng sự kiện và trạng thái trình bày của chính nó | Quyền sửa điểm, kiện hoặc kết quả ván |
| Điểm nối hệ thống | Các thành phần cụ thể và vòng đời phiên | Không tự viết lại luật trong callback |

**Điểm nối hệ thống** là nơi tạo và nối các đối tượng cụ thể. Nó có thể là một hàm dựng phiên, một scene cha hoặc lớp khởi tạo màn chơi. Đây là nơi hợp lý để biết “phiên này có HUD này và adapter âm thanh này”. Lõi luật không cần biết sự có mặt của chúng.

```mermaid
flowchart LR
    I["Input: ý định người chơi"] --> A["Ứng dụng của phiên"]
    A --> D["Lõi luật: quyết định trạng thái mới"]
    D --> R["Kết quả và mô tả sự kiện"]
    R --> A
    A --> Q["Hàng chờ cục bộ của phiên"]
    Q --> H["HUD: chiếu trạng thái"]
    Q --> S["Âm thanh: hiệu ứng tùy chọn"]
    Q --> L["Nhật ký: dấu vết có phạm vi"]
    C["Điểm nối: tạo, nối, tháo"] -.-> A
    C -.-> Q
    C -.-> H
    C -.-> S
    C -.-> L
```

Mũi tên liền mô tả đường dữ liệu ở lúc chạy. Các đường nét đứt biểu diễn trách nhiệm cấu hình. Trong mã nguồn, lõi luật chỉ phụ thuộc kiểu dữ liệu của chính nó; observer phụ thuộc hợp đồng sự kiện; điểm nối được phép phụ thuộc mọi thành phần cần lắp.

### 2.1. Tiêm đúng khả năng, không đưa cả thế giới

Nếu một module chỉ cần đăng ký nghe, hãy truyền cho nó một hàm `subscribe`, không truyền cả container dịch vụ có thể lấy mọi hệ thống. Nếu input chỉ cần gửi lệnh, hãy truyền `dispatch`, không truyền đối tượng mô phỏng có thể sửa trực tiếp mọi field.

Cách này giúp nhìn chữ ký hàm để biết module có thể làm gì:

```text
createInput(dispatch)
createHud(initialSnapshot, subscribe)
createSoundAdapter(subscribe, playSound)
createRun(sessionId, eventWriter)
```

Điều đó chưa phải một hệ thống phân quyền an toàn trước mã không đáng tin. Nó là kỷ luật kiến trúc trong cùng chương trình. Người viết vẫn phải kiểm tra đường tham chiếu bị rò rỉ, callback đóng trên biến nào và nơi nào đang giữ quyền sửa dữ liệu.

### 2.2. Sự kiện toàn cục có thể che vòng phụ thuộc

Giả sử A nghe B để sửa trạng thái, B lại nghe C và C nghe A. Không module nào import nhau, nhưng luồng hành vi vẫn tạo vòng. Khi một sự kiện kích hoạt chính nó qua nhiều tên trung gian, hàng chờ chỉ trì hoãn vòng lặp chứ không loại bỏ nó.

Với thông báo cấp màn, ưu tiên bus có phạm vi màn hoặc phiên. Với dữ liệu cấp ứng dụng, dùng hợp đồng và vòng đời riêng. Không đưa mọi thứ từ thay đổi kích thước cửa sổ tới cấp thưởng vào cùng một bus mà không có quy ước nhà phát, nhà nghe và ranh giới tin cậy.

Tài liệu của tác giả *Game Programming Patterns* chỉ ra rằng hàng chờ trung tâm vẫn có đặc tính của trạng thái toàn cục; đồng thời dữ kiện của thế giới có thể thay đổi trong lúc thông điệp đang chờ. Vì vậy bài này dùng hàng chờ theo phiên và bản sao dữ liệu nhỏ, không gửi đối tượng gameplay đang sống. [Nguồn tác giả về Event Queue](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown)

## 3. Hợp đồng sự kiện phải bao gồm cả thời gian

Một định nghĩa chỉ có tên `ParcelDelivered` chưa đủ cho người viết âm thanh hoặc kiểm thử. Họ cần biết thời điểm dữ liệu đúng, cách nhận diện phiên, và liệu cùng một sự kiện có thể được đưa lại vào adapter hay không.

### 3.1. Dữ liệu kết quả, không phải con trỏ tới trạng thái đang đổi

Ví dụ một sự kiện của nguyên mẫu:

```json
{
  "type": "ParcelDelivered",
  "version": 1,
  "session": "run-A",
  "revision": 5,
  "index": 0,
  "id": "run-A:5:0",
  "after": {
    "phase": "won",
    "pos": 3,
    "parcel": "delivered",
    "score": 10
  }
}
```

- `type` xác định ý nghĩa, không phải tên hàm cần gọi.
- `version` xác định schema mà các bên đã thống nhất.
- `session` tách vòng đời của một ván khỏi ván sau.
- `revision` tăng theo một chuyển trạng thái được chấp nhận trong ví dụ.
- `index` giữ thứ tự các sự kiện do cùng một chuyển trạng thái tạo ra.
- `after` là bản sao của trạng thái nhỏ sau chuyển; nó không phải tham chiếu tới đối tượng người chơi.

Một hệ thống lớn không nhất thiết gửi toàn bộ snapshot trong mọi sự kiện. Có thể chỉ gửi `parcelId`, điểm cộng, điểm sau giao và vị trí xảy ra. Lựa chọn phụ thuộc những gì listener cần biết ở **thời điểm sự kiện xảy ra**, cùng chi phí sao chép và yêu cầu bảo mật. Không gửi bí mật của người chơi khác chỉ để thuận tiện cho một hiệu ứng.

Trong ví dụ nhỏ, bốn field của `after` đủ để HUD cập nhật mà không truy vấn ngược vào lõi trong callback. Với snapshot nhiều tầng, chỉ `Object.freeze()` lớp ngoài là chưa đủ; cần sao chép và bảo vệ những cấu trúc con được chia sẻ. Mã mẫu chỉ chứa các giá trị nguyên thủy và đóng băng cả `after`.

### 3.2. Thời điểm phát và thời điểm gọi listener khác nhau

Ta chọn một chính sách cụ thể, không coi đây là mặc định của mọi thư viện:

1. Input gửi lệnh trong pha nhận lệnh.
2. Lõi tính kết quả mà chưa sửa trạng thái hiện tại.
3. Ứng dụng chuẩn bị batch sự kiện và kiểm tra hàng chờ có thể nhận trọn batch.
4. Nếu hàng chờ đầy, từ chối thao tác với lý do `event-queue-full`; không cập nhật một phần.
5. Nếu nhận được, ứng dụng chốt trạng thái mới. Thao tác enqueue không gọi bất kỳ listener nào.
6. Điểm nối gọi `flush()` ở pha thông báo.
7. Observer chỉ đọc dữ liệu kết quả và làm việc thuộc trách nhiệm của nó.

Ở giữa bước 3 và 5 không có `await` hoặc callback. Đây là một quy ước nguyên khối trong chương trình JavaScript một luồng của bài, **không phải giao dịch bền vững trước khi tiến trình bị tắt**, cũng không phải hàng chờ đa luồng.

Có những lựa chọn khác: dành dung lượng trước, giữ outbox trong trạng thái ứng dụng, coalescing thông báo UI, hoặc dùng snapshot cuối khung thay cho một số thông báo. Chọn theo mức quan trọng của từng loại dữ liệu. Không được âm thầm bỏ một nửa batch rồi vẫn tuyên bố thao tác thành công.

### 3.3. Thứ tự nào là bảo đảm, thứ tự nào không nên dựa vào?

| Quan hệ | Chính sách trong bài |
| --- | --- |
| Hai lệnh được chấp nhận liên tiếp | Revision tăng theo thứ tự xử lý lệnh |
| Giao kiện và hoàn tất ván từ cùng một lệnh | `ParcelDelivered` trước `RunCompleted` |
| Listener của cùng một sự kiện | Thứ tự đăng ký, nhưng luật không dựa vào thứ tự này |
| Listener bị tháo trước lượt gọi | Không gọi entry đã ngừng hoạt động |
| Listener mới thêm trong khi đang xử lý một sự kiện | Không nhận chính sự kiện đang xử lý; có thể nhận sự kiện tiếp theo |
| Sự kiện được enqueue trong khi flush | Đợi lượt flush sau |
| Gọi flush lồng | Trả thông tin bỏ qua, không chạy vòng lặp lồng |
| Listener muốn gửi lệnh ngay trong flush | Ứng dụng từ chối; input phải được xử lý ở pha lệnh tiếp theo |

Nếu hai callback cùng cần sửa một điều kiện luật theo thứ tự, không giải quyết bằng cách “đăng ký callback quan trọng trước”. Đưa quyết định đó trở lại một hệ thống có thẩm quyền với thứ tự cập nhật được viết rõ.

Lưu ý: tên gọi “event” không hàm ý bất đồng bộ. Chẳng hạn `EventEmitter.emit()` của Node.js gọi listener đồng bộ theo thứ tự đăng ký. Muốn dùng hàng chờ hoặc ranh giới khung hình, ta phải tự chọn và kiểm tra chính sách đó; mã phía dưới không phải một bản thay thế tương thích hoàn toàn với `EventEmitter`. [Tài liệu Node.js về Events](https://nodejs.org/api/events.html)

### 3.4. Mất kết nối, lỗi và phát lại cần một hợp đồng riêng

Một âm không phát được không được làm điểm quay về giá trị trước. Nhưng nếu việc ghi sổ phần thưởng bền vững thất bại, không thể cứ gọi đó là lỗi observer không quan trọng. Hãy phân loại:

- **Bất biến bắt buộc của luật:** thực hiện trong thao tác có thẩm quyền hoặc quy trình có kết quả được chờ rõ ràng.
- **Hiệu ứng tùy chọn:** có thể báo lỗi và tiếp tục các observer khác; không sửa ngược kết quả luật.
- **Tác vụ cần bảo đảm sau khi khởi động lại:** cần lưu trạng thái công việc và chính sách thử lại; hàng chờ trong bộ nhớ của bài không cung cấp việc đó.

ID sự kiện giúp một adapter tránh phát âm hai lần khi cùng thông điệp được đưa lại vào nó. ID đó không tự bảo đảm “đúng một lần” trên mạng, không thay ledger cấp thưởng và không xác minh thông điệp có nguồn đáng tin. Khóa cấp thưởng nghiệp vụ thường phải gắn với quyền nhận cụ thể, không chỉ một lần gửi thông điệp.

## 4. Ví dụ hoàn chỉnh: một kiện thư, nhiều hệ thống quan sát

### 4.1. Luật và phạm vi nguyên mẫu

Màn “Kiện thư về bến” có bốn vị trí trên một hàng: `0, 1, 2, 3`.

- Người chơi bắt đầu ở `0`; kiện thư nằm ở `1`; bến nhận ở `3`.
- `move` với `dx = -1` hoặc `1` đi một ô nếu không ra ngoài hàng.
- `pick` chỉ thành công tại ô `1` khi kiện vẫn ở trên sân.
- `deliver` chỉ thành công tại ô `3` khi đang mang kiện.
- Giao thành công cộng 10 điểm, kiện chuyển sang `delivered`, ván chuyển sang `won`.
- Một lệnh sai không đổi trạng thái, revision hoặc hàng chờ.
- Sau thắng, mọi lệnh gameplay bị từ chối. Muốn chơi lại phải tạo phiên mới.

Hai hệ thống tùy chọn nghe cùng một kết quả:

1. HUD giữ một bản chiếu nhỏ của trạng thái, không tự cộng 10 từ callback.
2. Âm thanh giả lập ghi một tên cue; cố tình ném lỗi ở cue giao kiện để chứng minh lỗi trình bày không đổi điểm.

Nhật ký lưu ID và loại sự kiện để kiểm tra. Đây là chương trình dòng lệnh dùng JavaScript, không phải tích hợp âm thanh hoặc renderer thật. Dữ kiện và giới hạn hàng chờ là thiết kế dạy học của nguyên mẫu.

### 4.2. Mã chạy độc lập

Lưu nguyên khối sau thành `event-session.cjs` rồi chạy `node event-session.cjs` trong môi trường Node có hỗ trợ private fields. Chương trình chỉ dùng module kiểm tra tích hợp, không cần package ngoài hoặc kết nối mạng.

```javascript
'use strict';
const assert = require('node:assert/strict');

const TYPES = new Set([
  'ActorMoved', 'ParcelPicked', 'ParcelDelivered', 'RunCompleted'
]);

function freezeState(s) {
  return Object.freeze({
    phase: s.phase, pos: s.pos, parcel: s.parcel, score: s.score
  });
}

function initialState() {
  return freezeState({ phase: 'playing', pos: 0, parcel: 'ground', score: 0 });
}

function transition(state, command) {
  const reject = reason => ({ accepted: false, reason });
  if (!command || typeof command !== 'object' || Array.isArray(command)) {
    return reject('bad-command');
  }
  if (state.phase !== 'playing') return reject('run-finished');
  let next;
  let types;
  if (command.type === 'move') {
    if (command.dx !== -1 && command.dx !== 1) return reject('bad-direction');
    const pos = state.pos + command.dx;
    if (pos < 0 || pos > 3) return reject('outside');
    next = freezeState({ ...state, pos });
    types = ['ActorMoved'];
  } else if (command.type === 'pick') {
    if (state.pos !== 1) return reject('not-at-parcel');
    if (state.parcel !== 'ground') return reject('parcel-not-on-ground');
    next = freezeState({ ...state, parcel: 'carried' });
    types = ['ParcelPicked'];
  } else if (command.type === 'deliver') {
    if (state.pos !== 3) return reject('not-at-depot');
    if (state.parcel !== 'carried') return reject('no-parcel');
    next = freezeState({
      ...state, parcel: 'delivered', score: state.score + 10, phase: 'won'
    });
    types = ['ParcelDelivered', 'RunCompleted'];
  } else {
    return reject('unknown-command');
  }
  return { accepted: true, next, types };
}

function copyEvent(e) {
  if (!e || !TYPES.has(e.type) || e.version !== 1 ||
      typeof e.session !== 'string' || e.session.length === 0 ||
      !Number.isSafeInteger(e.revision) || e.revision < 1 ||
      !Number.isSafeInteger(e.index) || e.index < 0 ||
      e.id !== `${e.session}:${e.revision}:${e.index}`) {
    throw new TypeError('invalid-event-envelope');
  }
  const s = e.after;
  if (!s || !['playing', 'won'].includes(s.phase) ||
      !Number.isInteger(s.pos) || s.pos < 0 || s.pos > 3 ||
      !['ground', 'carried', 'delivered'].includes(s.parcel) ||
      !Number.isSafeInteger(s.score) || s.score < 0) {
    throw new TypeError('invalid-event-snapshot');
  }
  return Object.freeze({
    type: e.type, version: 1, session: e.session,
    revision: e.revision, index: e.index, id: e.id,
    after: freezeState(s)
  });
}

class EventQueue {
  #session;
  #capacity;
  #queue = [];
  #listeners = new Set();
  #closed = false;
  #flushing = false;
  constructor(session, capacity = 8) {
    if (typeof session !== 'string' || !session.trim()) {
      throw new TypeError('invalid-session');
    }
    if (!Number.isSafeInteger(capacity) || capacity < 1) {
      throw new TypeError('invalid-capacity');
    }
    this.#session = session;
    this.#capacity = capacity;
  }
  get flushing() { return this.#flushing; }
  get pending() { return this.#queue.length; }
  subscribe(type, label, handler) {
    if (this.#closed) throw new Error('queue-closed');
    if (!TYPES.has(type) || typeof label !== 'string' || !label.trim() ||
        typeof handler !== 'function') throw new TypeError('bad-subscription');
    const entry = { type, label, handler, active: true };
    this.#listeners.add(entry);
    return () => {
      entry.active = false;
      this.#listeners.delete(entry);
    };
  }
  enqueueBatch(events) {
    if (this.#closed) return false;
    if (!Array.isArray(events)) throw new TypeError('batch-must-be-array');
    const copies = events.map(copyEvent);
    if (copies.some(e => e.session !== this.#session)) {
      throw new Error('wrong-event-session');
    }
    if (this.#queue.length + copies.length > this.#capacity) return false;
    this.#queue.push(...copies);
    return true;
  }
  flush() {
    if (this.#closed) return { processed: 0, errors: [], skipped: 'closed' };
    if (this.#flushing) {
      return { processed: 0, errors: [], skipped: 'reentrant' };
    }
    const batch = this.#queue;
    this.#queue = [];
    const errors = [];
    let processed = 0;
    this.#flushing = true;
    try {
      for (const event of batch) {
        if (this.#closed) break;
        const routes = [...this.#listeners];
        for (const entry of routes) {
          if (this.#closed) break;
          if (!entry.active || entry.type !== event.type) continue;
          try {
            entry.handler(event);
          } catch (error) {
            errors.push({
              eventId: event.id, subscriber: entry.label,
              message: error instanceof Error ? error.message : String(error)
            });
          }
        }
        processed += 1;
      }
    } finally {
      this.#flushing = false;
    }
    return { processed, errors, skipped: null };
  }
  close() {
    this.#closed = true;
    this.#queue = [];
    for (const entry of this.#listeners) entry.active = false;
    this.#listeners.clear();
  }
}

function createRun(session, writer) {
  let state = initialState();
  let revision = 0;
  let closed = false;
  return Object.freeze({
    snapshot() { return Object.freeze({ session, revision, ...state }); },
    dispatch(packet) {
      if (closed) return { accepted: false, reason: 'run-closed' };
      if (!packet || packet.session !== session) {
        return { accepted: false, reason: 'wrong-command-session' };
      }
      if (writer.flushing) {
        return { accepted: false, reason: 'dispatch-during-flush' };
      }
      const result = transition(state, packet.command);
      if (!result.accepted) return result;
      const nextRevision = revision + 1;
      const events = result.types.map((type, index) => ({
        type, version: 1, session, revision: nextRevision, index,
        id: `${session}:${nextRevision}:${index}`, after: result.next
      }));
      // enqueueBatch chỉ sao chép/kiểm tra; không gọi mã của observer.
      if (!writer.enqueueBatch(events)) {
        return { accepted: false, reason: 'event-queue-full' };
      }
      state = result.next;
      revision = nextRevision;
      return { accepted: true, revision, eventCount: events.length };
    },
    close() { closed = true; }
  });
}

function attachHud(session, initial, subscribe) {
  let view = { ...initial };
  const stops = [...TYPES].map(type => subscribe(type, 'hud', event => {
    if (event.session !== session || event.revision < view.revision) return;
    view = { session, revision: event.revision, ...event.after };
  }));
  return {
    snapshot: () => ({ ...view }),
    dispose() { for (const stop of stops) stop(); }
  };
}

function attachSound(session, subscribe, play) {
  const seen = new Set();
  const stops = ['ParcelPicked', 'ParcelDelivered'].map(type =>
    subscribe(type, 'sound', event => {
      if (event.session !== session || seen.has(event.id)) return;
      // Chính sách: thử cue một lần, kể cả khi thiết bị báo lỗi.
      seen.add(event.id);
      play(event.type === 'ParcelPicked' ? 'pickup' : 'delivery');
    })
  );
  return {
    dispose() {
      for (const stop of stops) stop();
      seen.clear();
    }
  };
}

function createSession(session, { capacity = 8, play = () => {} } = {}) {
  const queue = new EventQueue(session, capacity);
  const run = createRun(session, {
    get flushing() { return queue.flushing; },
    enqueueBatch: events => queue.enqueueBatch(events)
  });
  const subscribe = queue.subscribe.bind(queue);
  const hud = attachHud(session, run.snapshot(), subscribe);
  const sound = attachSound(session, subscribe, play);
  const journal = [];
  const stops = [...TYPES].map(type => subscribe(type, 'journal', event => {
    journal.push({ id: event.id, type: event.type });
  }));
  let closed = false;
  return Object.freeze({
    dispatch: run.dispatch,
    snapshot: run.snapshot,
    hud: hud.snapshot,
    flush: () => queue.flush(),
    journal: () => journal.map(row => ({ ...row })),
    pending: () => queue.pending,
    close() {
      if (closed) return;
      closed = true;
      run.close();
      hud.dispose();
      sound.dispose();
      for (const stop of stops) stop();
      queue.close();
    }
  });
}

function runDemo() {
  const cues = [];
  const game = createSession('run-A', {
    play(cue) {
      if (cue === 'delivery') throw new Error('speaker-offline');
      cues.push(cue);
    }
  });
  const send = command => game.dispatch({ session: 'run-A', command });
  assert.equal(send({ type: 'pick' }).reason, 'not-at-parcel');
  const steps = [
    { type: 'move', dx: 1 }, { type: 'pick' },
    { type: 'move', dx: 1 }, { type: 'move', dx: 1 },
    { type: 'deliver' }
  ];
  const deliveryReports = [];
  for (const command of steps) {
    assert.equal(send(command).accepted, true);
    deliveryReports.push(game.flush());
  }
  assert.equal(game.snapshot().score, 10);
  assert.equal(game.snapshot().phase, 'won');
  assert.equal(game.hud().score, 10);
  assert.deepEqual(cues, ['pickup']);
  assert.equal(deliveryReports.flatMap(r => r.errors).length, 1);
  assert.equal(game.journal().length, 6);
  assert.equal(send({ type: 'deliver' }).reason, 'run-finished');
  console.log(JSON.stringify({
    state: game.snapshot(), hud: game.hud(), cues,
    events: game.journal().map(e => e.type),
    errors: deliveryReports.flatMap(r => r.errors)
  }, null, 2));
  game.close();
  assert.equal(send({ type: 'move', dx: -1 }).reason, 'run-closed');
  assert.equal(game.flush().skipped, 'closed');
  console.log('PASS: luật và trình bày có trách nhiệm tách biệt.');
}

runDemo();
```

### 4.3. Đọc kết quả theo trách nhiệm

Chuỗi được chấp nhận có năm lệnh. Lệnh sai đầu tiên không tăng revision:

| Bước | Kết quả luật | Revision | Sự kiện được đưa vào hàng chờ |
| --- | --- | ---: | --- |
| Nhặt ở ô 0 | Từ chối | 0 | Không có |
| Đi tới 1 | Vị trí 1 | 1 | `ActorMoved` |
| Nhặt | Mang kiện | 2 | `ParcelPicked` |
| Đi tới 2 | Vị trí 2 | 3 | `ActorMoved` |
| Đi tới 3 | Vị trí 3 | 4 | `ActorMoved` |
| Giao | 10 điểm, thắng | 5 | `ParcelDelivered`, `RunCompleted` |
| Giao lần nữa | Từ chối vì đã kết thúc | 5 | Không có |

Hai sự kiện cuối có ID `run-A:5:0` và `run-A:5:1`. Cả hai cùng chứa snapshot sau giao với 10 điểm. Đây không phải hai lần cộng điểm. Điểm được chốt đúng một lần trong `transition()`; HUD chỉ nhận lại một trạng thái xác nhận.

Lỗi `speaker-offline` được báo kèm ID sự kiện và nhãn `sound`. Nhật ký vẫn có đủ sáu hàng, HUD vẫn hiển thị 10, và ván vẫn thắng. Nếu thay adapter âm thanh bằng hàm rỗng, kết quả gameplay phải giống hệt. Mẫu đã chọn không thử lại âm; đó là chính sách rõ ràng, không phải bảo đảm mọi hiệu ứng đều sẽ phát.

### 4.4. Vì sao chọn những ranh giới này?

**Lõi không phát trực tiếp vào bus.** Nó trả về mô tả sự kiện cùng trạng thái mới. Ta có thể thử luật bằng một lời gọi hàm, không cần dựng HUD hoặc cài một singleton. Lõi cũng không biết callback nào sẽ nhận kết quả.

**Ứng dụng sở hữu việc chốt và đưa batch vào hàng chờ.** Đây là nơi nối một chuyển trạng thái với revision và ID. Nếu lệnh bị từ chối hoặc hàng chờ không nhận được trọn batch, trạng thái hiện tại không đổi. Enqueue trước khi gán trạng thái an toàn trong phạm vi ví dụ vì nó không gọi listener hoặc nhường quyền thực thi; thay triển khai writer bằng một cổng có callback/`await` sẽ phá giả định này và cần thiết kế lại.

**Bus được tạo theo phiên.** Một phiên mới phải có ID mới trong phạm vi mà hệ thống cần phân biệt. Việc gọi `createSession('run-A')` thêm lần nữa không tự tạo một danh tính mới; bên tạo phiên chịu trách nhiệm cấp ID không trùng với phiên còn có công việc chờ.

**Observer nhận dữ liệu, không nhận thực thể sống.** HUD không giữ quyền sửa lõi; âm thanh không đọc vị trí người chơi ở một thời điểm muộn để đoán sự kiện cũ xảy ra đâu. Mô hình này thuận lợi khi chuyển việc phát âm sang một adapter có tác vụ kéo dài, miễn adapter đó giữ đúng phạm vi phiên và tự xử lý lỗi bất đồng bộ.

**Các lỗi trình bày được cô lập nhưng không bị giấu.** `flush()` trả danh sách lỗi thay vì nuốt mọi exception. Trong game thật, điểm nối cần đưa lỗi tới nơi chẩn đoán phù hợp, có giới hạn tần suất và không ghi vô hạn dữ liệu cá nhân. Không được dùng cơ chế “bắt rồi bỏ qua” này để che lỗi của phần cấp điểm bắt buộc.

### 4.5. Các giới hạn có chủ đích

- `copyEvent()` kiểm tra cấu trúc cơ bản, không chứng minh sự kiện đúng về nghiệp vụ. Chỉ ứng dụng được giữ cổng writer trong cấu hình mẫu. Đây không phải bộ xác thực thông điệp từ client hoặc mạng.
- Callback của bus phải đồng bộ và ngắn. Nó không chờ Promise, không quản lý job chạy nền và không biến một tác vụ nặng thành không chặn. Adapter cần I/O phải tự bắt lỗi và kiểm tra phiên trước khi hoàn tất.
- `seen` của âm thanh và `journal` tồn tại trong bộ nhớ cho phiên nhỏ. Một phiên dài cần giới hạn lưu, cửa sổ chống trùng hoặc chiến lược dọn phù hợp; không giữ mọi sự kiện suốt nhiều giờ mà không đo.
- Mẫu không hỗ trợ lưu bền, phân phối mạng, nhiều luồng, đồng bộ máy chủ hoặc giao dịch với cơ sở dữ liệu. Không suy ra bảo đảm mạng từ việc thử lại cùng ID ở một adapter.
- `close()` hủy thông báo chưa giao. Các phần đang chờ hoàn thành bắt buộc phải kết thúc bằng một quy trình riêng trước khi đóng, không đưa chúng vào bus hiệu ứng rồi kỳ vọng queue bảo toàn chúng.
- Hàm `dispatch()` là cổng tin cậy trong tiến trình. Nếu gắn mạng vào sau này, phải xác thực người gửi, quyền tác động, schema lệnh và giới hạn tài nguyên ở một ranh giới bổ sung.

## 5. Vòng đời đăng ký là một phần của kiến trúc

Một đăng ký là một tài nguyên. Nó giữ callback, callback có thể giữ HUD, HUD có thể giữ texture hoặc toàn bộ scene. Không nhìn thấy HUD trên màn hình chưa chắc đồng nghĩa callback đã được tháo.

### 5.1. Chọn nơi nối và nơi tháo

| Phạm vi | Khi nối | Khi tháo |
| --- | --- | --- |
| HUD của một ván | Sau khi có snapshot ban đầu và phiên rõ ràng | Khi HUD hoặc ván đóng |
| Hiệu ứng của một thực thể tạm | Khi thực thể được kích hoạt | Khi thu hồi hoặc đổi thế hệ |
| Telemetry của phiên | Khi bắt đầu thu với phạm vi cho phép | Khi phiên kết thúc hoặc ngừng thu |
| Dịch vụ ứng dụng | Khi ứng dụng khởi tạo | Theo vòng đời ứng dụng, không theo mọi lần đổi màn |

Trong mẫu, mỗi `subscribe()` trả một hàm tháo riêng. `dispose()` của HUD chỉ tháo các đăng ký mà nó sở hữu. Nó không xóa listener của âm thanh hoặc nhật ký. Hàm tháo được gọi nhiều lần vẫn an toàn.

Tạo lại UI cần hai việc riêng: **khôi phục trạng thái hiện tại** và **nghe thay đổi tiếp theo**. Một bus không lưu lịch sử không thể tự cung cấp trạng thái trước khi listener tồn tại. Với chương trình một luồng không có điểm nhường ở giữa, điểm nối có thể lấy snapshot và đăng ký trong cùng thao tác thiết lập. Trong hệ thống có cập nhật song song, cần giao thức snapshot/cursor hoặc một ranh giới tạm dừng để không hụt thay đổi giữa hai bước.

### 5.2. Hủy nhận không tự hủy tác vụ đã bắt đầu

Nếu listener đã mở một âm thanh hoặc gửi một tác vụ tải dữ liệu, tháo listener chỉ ngăn các lần gọi sau. Nó không quay ngược tác dụng phụ đã xảy ra. Adapter có thể cần thêm:

- Handle để dừng âm hoặc hủy tác vụ.
- Mã phiên/thế hệ để không áp kết quả muộn lên đối tượng mới.
- Cờ `disposed` được kiểm tra trước khi cập nhật giao diện.
- Đường dọn tài nguyên của chính adapter, kể cả khi kết quả đến sau hủy.

Đừng truyền `this` của node đã hủy vào một tác vụ dài rồi coi `unsubscribe` là đã xử lý xong toàn bộ vòng đời.

### 5.3. Đưa ý tưởng sang engine

Trong Godot, có thể dùng signal cho thông báo giữa các node và để scene cha nối các thành phần. Tài liệu chính thức hướng dẫn kết nối signal và nhấn mạnh tổ chức scene với các phụ thuộc bên ngoài có thể nhìn thấy. Điều cần giữ từ bài là ranh giới và vòng đời, không phải bê nguyên `EventQueue` JavaScript vào engine. [Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html), [Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html)

Nếu dùng event/delegate, signal hoặc message của engine khác, hãy tra phiên bản dự án về thời điểm callback, tham chiếu đối tượng và cách tháo kết nối. Đừng mặc định callback được hoãn tới khung sau chỉ vì API có tên “event”. Cũng đừng đổi mọi mối quan hệ cha–con ổn định thành broadcast; một lời gọi tới thành phần được truyền rõ có thể dễ hiểu và dễ thử hơn.

## 6. Kiểm tra phụ thuộc bằng các phép thay đổi có chủ đích

Chỉ thấy dòng chữ thắng là chưa chứng minh các hệ thống được tách đúng. Thử thay đổi môi trường và xem hợp đồng nào còn giữ được.

| Phép thử | Kết quả cần quan sát | Nếu sai, kiểm tra nơi nào? |
| --- | --- | --- |
| Không gắn adapter âm thanh | Cùng trạng thái và điểm sau chuỗi lệnh | Luật có đang đợi hoặc gọi âm thanh? |
| Âm thanh ném lỗi khi giao | HUD và nhật ký vẫn nhận batch; lỗi được báo | Ranh giới exception của observer |
| Giao kiện liên tiếp hai lần | Một lần đổi điểm, lần sau bị từ chối | Nguồn thẩm quyền của việc cấp điểm |
| Tạo HUD sau vài lệnh | Snapshot ban đầu đúng, không chờ sự kiện cũ | Giao thức khởi tạo projection |
| Đóng phiên trước flush | Không phát hiệu ứng tới view đã đóng | Vòng đời queue và listener |
| Gửi lệnh mang session cũ | Không đổi trạng thái phiên mới | Cổng nhận lệnh và danh tính phiên |
| Queue chỉ chứa được một phần batch giao | Từ chối toàn bộ thao tác, không thắng một phần | Enqueue batch và chốt trạng thái |
| Listener tháo listener khác | Entry bị tháo không được gọi tiếp | Chính sách snapshot và cờ active |
| Callback gọi `flush()` | Không có vòng gọi lồng | Reentrancy guard |
| Observer cần bắt buộc sửa luật mới thắng | Cấu hình đang sai trách nhiệm | Đưa quyết định về lõi hoặc hệ thống điều phối luật |

Từ các phép thử này, ghi rõ bằng chứng mình có. Chạy chương trình Node chứng minh hành vi của mô hình dòng lệnh; nó không chứng minh một scene engine đã tháo signal đúng, file âm thanh đã import hay trình đọc màn hình nhận thông báo tốt. Những ranh giới tích hợp ấy cần phép thử trên môi trường thật.

## Lỗi thường gặp và cách sửa

**Đổi lời gọi sang bus là hết phụ thuộc.** Bên phát và bên nghe vẫn phụ thuộc tên, schema, thứ tự và vòng đời. Sửa bằng một hợp đồng nhỏ có nhà phát xác định, điểm nối rõ và phép thử không cần dựng cả game.

**HUD nghe `Picked` rồi tự cộng điểm.** Nếu giao diện tháo ra, trò chơi mất điểm; nếu nối hai lần, điểm tăng đôi. Sửa bằng việc tính điểm ở nguồn có thẩm quyền; HUD chỉ hiển thị điểm đã xác nhận.

**Sự kiện chứa node để listener muốn gì cũng đọc.** Queue chậm làm listener thấy trạng thái mới hơn hoặc node đã hết hiệu lực. Sửa bằng dữ kiện nhỏ cần thiết ở thời điểm xảy ra, hoặc handle có thế hệ nếu bắt buộc tra cứu đối tượng còn sống.

**Một listener lỗi thì bỏ toàn bộ phần còn lại mà không báo.** Hiệu ứng tùy chọn có thể cản cập nhật UI. Sửa bằng chính sách lỗi được viết rõ; báo đủ nơi lỗi, không dùng cô lập lỗi để che vi phạm luật.

**Đăng ký ở mọi lần mở màn nhưng không lưu hàm tháo.** Callback tích lũy và giữ view cũ. Sửa bằng quyền sở hữu đăng ký theo phạm vi, kiểm tra số lần nhận khi mở/đóng lặp lại.

**Lắng nghe lại là lấy lại được lịch sử.** Bus hiệu ứng không phải kho trạng thái. Sửa bằng snapshot khi gắn view; nếu cần replay bền vững, thiết kế kho sự kiện hoặc trạng thái riêng với cursor và phiên bản.

## Bài thực hành

### Bài 1. Theo dấu batch và nguồn điểm

Dùng đúng nguyên mẫu, capacity mặc định là 8. Tạo phiên `practice-A`, chưa gọi `flush()`. Gửi lần lượt:

1. Đi phải.
2. Nhặt.
3. Đi phải.
4. Đi phải.
5. Giao.

Giả sử âm thanh ở cue giao ném `speaker-offline` như mẫu. Lập bảng vị trí, kiện, điểm, revision và độ dài queue sau mỗi lệnh. Sau một lần flush, liệt kê thứ tự sáu sự kiện, số lỗi, điểm HUD và số điểm của lõi. Giải thích vì sao lỗi âm thanh không phải lý do chạy lại lệnh giao.

### Bài 2. Queue đầy trước một batch hai sự kiện

Tạo phiên `practice-B` với capacity bằng 1 và âm thanh không ném lỗi. Gửi đi phải, flush; gửi nhặt, flush; gửi đi phải, flush; gửi đi phải, flush. Lúc này vị trí là 3, đang mang kiện, điểm 0, revision 4 và queue rỗng.

Gửi `deliver`, không đổi cấu hình queue. Nêu response, snapshot, queue và các hiệu ứng phải quan sát được. Chọn một cách thay đổi kiến trúc hoặc cấu hình để màn chơi vẫn hoàn tất được. Không đề xuất bỏ riêng `RunCompleted` mà không sửa hợp đồng.

### Bài 3. Nghe lại sau khi đổi HUD và đổi phiên

Một UI của `run-X` được đóng sau khi sự kiện nhặt đã enqueue nhưng chưa flush. Nhóm muốn mở UI mới trong cùng phiên để hiển thị trạng thái đang mang kiện. Sau đó cả ván kết thúc và ứng dụng mở `run-Y` bắt đầu từ ô 0.

Viết trình tự xử lý cho hai loại thay đổi: thay HUD trong cùng phiên, và thay toàn bộ phiên. Nêu dữ liệu dùng để khởi tạo HUD mới, nơi giữ các hàm tháo, xử lý queue đang chờ, và kết quả phải có khi một lệnh cũ mang `session: 'run-X'` được gửi nhầm tới `run-Y`.

### Bài 4. Kiểm tra lịch giao khi listener thay đổi

Dùng riêng lớp `EventQueue`, không chạy các lệnh của ba bài trước. Tạo queue cho phiên `practice-C`, capacity 8. Chuẩn bị ba sự kiện `ActorMoved` hợp lệ, cùng `version: 1`, `index: 0`, `session: 'practice-C'`; revision lần lượt là 1, 2, 3 và ID theo quy tắc của bài. Snapshot `after` tương ứng có vị trí 1, 2, 3; các field còn lại đều là `phase: 'playing'`, `parcel: 'ground'`, `score: 0`.

Đăng ký A, B, C theo thứ tự đó cho `ActorMoved`. Mỗi listener ghi nhãn và revision vào một danh sách quan sát, ví dụ `C:2`. Riêng A, **chỉ khi nhận revision 1**, thực hiện thêm theo thứ tự:

1. Gọi hàm tháo của B.
2. Đăng ký D, cũng ghi nhãn và revision khi được gọi.
3. Enqueue sự kiện revision 3.
4. Gọi `flush()` lồng và lưu field `skipped` trả về.
5. Ném `new Error('hud-offline')`.

Ban đầu chỉ enqueue một batch gồm revision 1 và 2, rồi gọi `flush()` hai lần từ bên ngoài. Lập bảng danh sách quan sát, `processed`, số lỗi và `pending` sau mỗi lần. Nêu D có được nhận revision 1 không, lỗi A có cản C không và vì sao revision 3 không chạy trong lượt đầu. Sau đó enqueue một sự kiện revision 4 hợp lệ ở vị trí 0, gọi `close()` trước flush và nêu kết quả. Cuối cùng, đề xuất đường đi nếu D cần yêu cầu một thay đổi gameplay thay vì chỉ cập nhật trình bày.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sau đi phải: `(pos=1, ground, score=0, revision=1, queue=1)`. Sau nhặt: `(1, carried, 0, 2, 2)`. Sau hai lệnh đi tiếp là `(2, carried, 0, 3, 3)` rồi `(3, carried, 0, 4, 4)`. Sau giao là `(3, delivered, 10, 5, 6)` vì lệnh cuối tạo hai sự kiện. Trước flush, HUD vẫn ở snapshot khởi tạo; lõi đã thắng và có 10 điểm.

Thứ tự khi flush: `ActorMoved`, `ParcelPicked`, `ActorMoved`, `ActorMoved`, `ParcelDelivered`, `RunCompleted`. Có một lỗi của `sound`; các listener còn lại vẫn chạy, HUD cuối cùng là 10 và lõi vẫn là 10. Chạy lại lệnh giao không sửa được thiết bị âm thanh và bị lõi từ chối vì đã thắng. Nếu chính sách muốn thử lại cue, đó là công việc của adapter với điều kiện chống phát trùng và vòng đời riêng, không phải một lần cấp điểm mới.

**Bài 2.** `deliver` tạo batch hai sự kiện nhưng capacity chỉ là 1. Response có `accepted: false`, `reason: 'event-queue-full'`. Snapshot vẫn ở `(pos=3, parcel='carried', score=0, phase='playing', revision=4)`, queue vẫn rỗng, không có âm giao hoặc thông báo hoàn tất mới. Flush lặp lại không giải quyết được vì một batch duy nhất đã vượt capacity.

Cách đơn giản cho nguyên mẫu là đặt capacity ít nhất bằng batch lớn nhất, đồng thời flush đúng nhịp để không đầy do tích lũy. Cách khác là đổi sang outbox hoặc một chính sách chuyển trạng thái/thông báo khác có bảo đảm được kiểm tra lại. Nếu bỏ một sự kiện bắt buộc thì phải đổi hợp đồng và các observer liên quan một cách có chủ đích; không gọi một lần enqueue nửa batch là thành công.

**Bài 3.** Khi chỉ thay HUD, tháo đúng các đăng ký của HUD cũ; không đóng queue của cả phiên. Lấy snapshot hiện tại của run-X rồi nối HUD mới ở một ranh giới không có cập nhật xen giữa. Snapshot đã cho biết đang mang kiện. Nếu HUD mới nhận tiếp sự kiện nhặt trong queue, việc chiếu cùng revision/snapshot vẫn phải an toàn, không cộng thêm tài nguyên. Adapter âm thanh không nhất thiết bị tháo nếu nó vẫn thuộc phiên đang sống.

Khi thay toàn bộ ván, chặn input cũ, đóng ứng dụng và observer của run-X, dọn queue theo hợp đồng đã chọn rồi tạo run-Y với ID mới. HUD run-Y lấy snapshot khởi tạo riêng. Lệnh mang session run-X gửi tới run-Y bị từ chối với `wrong-command-session`, không đổi vị trí, điểm hoặc revision. Nếu có tác vụ âm thanh đang chạy từ run-X, adapter phải dừng hoặc kiểm tra vòng đời riêng; chỉ tháo listener không hủy ngược tác dụng phụ đã bắt đầu.

**Bài 4.** A ghi nhãn của nó trước khi đổi đăng ký hoặc ném lỗi. B bị đánh dấu không hoạt động trước khi đến lượt, nên không được gọi ở cả hai sự kiện ban đầu. Danh sách route được chụp **riêng cho từng sự kiện**, không phải chụp một lần cho cả flush: D chưa có trong route của revision 1 nhưng đã có khi xử lý revision 2.

| Lượt ngoài | Nhãn mới theo đúng thứ tự | `processed` | Lỗi mới | `pending` sau lượt |
| --- | --- | ---: | --- | ---: |
| Flush 1 | `A:1`, `C:1`, `A:2`, `C:2`, `D:2` | 2 | Một lỗi `hud-offline` của A ở `practice-C:1:0` | 1 |
| Flush 2 | `A:3`, `C:3`, `D:3` | 1 | Không | 0 |
| Enqueue revision 4, đóng rồi flush | Không có nhãn mới | 0 | Không; `skipped: 'closed'` | 0 |

Flush lồng trả `skipped: 'reentrant'`, `processed: 0`, danh sách lỗi rỗng. Lần gọi đó không lấy mất sự kiện revision 3. Khi flush ngoài bắt đầu, nó đã tách batch 1–2 khỏi queue; revision 3 được thêm vào queue mới và đợi lượt sau. A chỉ thực hiện các thao tác đặc biệt ở revision 1, nên không tự nhân đăng ký D hoặc tạo thêm sự kiện ở revision 2–3.

Exception của A được ghi vào báo cáo rồi tiếp tục C trong cùng sự kiện; sự kiện đã xác nhận không bị biến thành một lần chuyển luật mới. Khi đóng queue, batch chưa giao bị loại theo hợp đồng, không phát lại sau đó. Nếu D muốn đổi gameplay, nó ghi một **ý định/lệnh cho pha nhận lệnh tiếp theo** qua cổng do điểm nối cung cấp; không sửa `after`, không tự cộng điểm và không gọi `dispatch()` của ứng dụng ngay trong flush. Cần kiểm tra lại phiên cùng điều kiện luật khi lệnh ấy thật sự được xử lý, vì sự kiện dùng để hình thành ý định có thể không còn là trạng thái hiện tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đổi `hud.refresh()` thành `GlobalBus.emit('pickup', player)` vẫn có thể giữ lại phụ thuộc khó thấy?
2. Khi cần biết liệu lưu game đã thành công để cho phép rời màn, vì sao broadcast một sự kiện kết quả giả định không phù hợp?
3. Trong mẫu, vì sao enqueue trước khi gán trạng thái vẫn có thể dùng được, và thay writer bằng một hàm có `await` sẽ làm mất giả định nào?
4. Vì sao HUD mới cần snapshot dù nó đã đăng ký nghe mọi loại sự kiện của phiên?
5. `seen` trong adapter âm thanh bảo vệ điều gì và không bảo vệ điều gì khi cùng quyền nhận thưởng bị gửi lại?
6. Khi callback khởi động một tác vụ tải rồi UI bị tháo, vì sao chỉ gọi hàm unsubscribe chưa đủ?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Bên phát và bên nghe vẫn phụ thuộc tên, schema, thời điểm và vòng đời; tham chiếu `player` còn có thể cho listener đọc hoặc sửa dữ liệu đang đổi. Cần xác định nhà phát có thẩm quyền, dữ kiện kết quả cần gửi và nơi nối các bên, thay vì chỉ giấu tên HUD sau một bus toàn cục.
2. Luồng rời màn cần một kết quả của thao tác bắt buộc, gồm cả thất bại và chính sách thử lại. Dùng lời gọi/tác vụ có kết quả hoặc một quy trình trạng thái rõ; chỉ phát `GameSaved` sau khi nơi có trách nhiệm đã xác nhận lưu thành công. Không coi việc không có listener là lưu thành công.
3. Writer của mẫu chỉ sao chép, kiểm tra và enqueue trọn batch trong cùng lượt JavaScript; nó không gọi observer hoặc nhường thực thi, nên không có mã ngoài xen vào giữa enqueue và chốt state. `await`, callback bất ngờ hoặc cập nhật song song làm ranh giới ấy không còn nguyên khối; cần thiết kế giao thức reserve/commit/outbox phù hợp, không chỉ giữ nguyên hai dòng cũ.
4. Listener chỉ được thông báo về các lần giao tới nó, không tự biết những chuyển trạng thái đã xảy ra trước khi nó tồn tại. Snapshot cho biết dữ kiện hiện tại ngay khi dựng UI. Khi tiếp nhận sự kiện đang chờ, projection phải xử lý revision/snapshot an toàn, không coi mỗi callback là một lần cấp tài nguyên mới.
5. Nó ngăn cùng một ID sự kiện thử cue thêm lần nữa trong vòng đời adapter; mẫu thêm ID vào `seen` trước khi phát và không thử lại cue đã lỗi. Nó không phải ledger quyền nhận thưởng, không lưu bền qua restart và không chứng minh thông điệp đến từ nguồn đáng tin. Luật cấp thưởng vẫn cần chủ sở hữu và khóa nghiệp vụ riêng.
6. Unsubscribe ngăn callback mới từ kết nối ấy, nhưng công việc đã bắt đầu vẫn có thể hoàn tất sau đó. Adapter cần giữ handle hủy/dọn của chính tác vụ và kiểm tra `disposed`, mã phiên hoặc thế hệ trước khi áp kết quả; phải thu hồi cả tài nguyên đến muộn thay vì gắn nó vào UI mới.

</details>

## Checklist nghiệm thu sự kiện và phụ thuộc

- [ ] Phân loại từng thông điệp là lệnh, kết quả hay truy vấn; tên và bên chịu trách nhiệm trả lời khớp loại đó.
- [ ] Chạy lõi luật mà không dựng HUD/âm thanh và nhận cùng trạng thái, điểm cùng kết quả ván.
- [ ] Điểm nối truyền đúng khả năng cần dùng; observer không giữ cổng sửa trực tiếp luật.
- [ ] Sự kiện ghi rõ schema, phiên, revision và dữ kiện tại thời điểm xảy ra; không gửi node đang sống để tra lại tùy ý.
- [ ] Gửi batch vượt capacity và xác nhận không đổi một phần state, revision hoặc queue.
- [ ] Kiểm tra thứ tự sự kiện cùng batch, listener thêm/tháo và sự kiện enqueue trong flush theo hợp đồng đã chọn.
- [ ] Gọi flush lồng hoặc dispatch trong pha thông báo và xác nhận không tạo chuyển trạng thái lồng ngoài ý muốn.
- [ ] Cho observer trình bày ném lỗi; các observer khác vẫn nhận đúng, lỗi có ID/nhãn, điểm không bị cấp lại.
- [ ] Thay HUD bằng snapshot cùng phiên; sự kiện cũ không làm UI lùi revision hoặc tự cộng thêm tài nguyên.
- [ ] Đóng và tạo phiên mới nhiều lần; kết nối cũ, queue cũ và completion muộn không cập nhật view mới.
- [ ] Ghi rõ giới hạn lưu của nhật ký/chống trùng và tách bằng chứng Node khỏi kiểm tra scene, thiết bị hoặc lưu bền thực tế.

## Ghi nhớ khi nối thêm một hệ thống

Trước khi thêm một sự kiện mới, hãy thử trả lời bằng một câu cho từng mục:

- Điều gì đã xảy ra, và hệ thống nào có thẩm quyền xác nhận?
- Người nghe cần dữ kiện của thời điểm xảy ra hay snapshot mới nhất?
- Đây có thật là thông báo, hay là yêu cầu cần một kết quả trả về?
- Ai tạo kết nối, giữ quyền phát và tháo đăng ký?
- Có được bỏ qua hoặc thử lại tác dụng phụ này không?
- Phần luật có còn đúng khi toàn bộ observer trình bày bị tắt không?

Một kiến trúc tốt không được đo bằng số lượng sự kiện hay số dòng sơ đồ. Nó được thể hiện ở việc thêm một nhật ký, thay HUD hoặc tắt âm thanh không buộc lõi luật phải học tên các hệ thống ấy, trong khi trách nhiệm quyết định kết quả của trò chơi vẫn rõ ràng.

## Tài liệu tham khảo

- [Robert Nystrom — Event Queue, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/event-queue.markdown): nguồn của tác giả về hàng chờ, thời gian sống dữ liệu, thông điệp chờ và rủi ro của bus trung tâm. Chính sách batch, lỗi và phiên trong bài là thiết kế riêng của nguyên mẫu.
- [Node.js — Events](https://nodejs.org/api/events.html): tra tính đồng bộ, thứ tự listener, đăng ký và tháo listener của `EventEmitter`; không áp nguyên hành vi đó cho bus tùy biến hoặc signal của engine.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): ví dụ chính thức về nối signal giữa node và tách nơi phát khỏi hành vi phản ứng.
- [Godot Engine — Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html): tra cách tổ chức scene có trách nhiệm riêng và làm rõ các phụ thuộc bên ngoài. Nhánh `stable` có thể cập nhật; dự án thật cần đối chiếu tài liệu với phiên bản engine đã chốt.
