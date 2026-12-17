# Điều phối cập nhật vật lý, hoạt ảnh và logic trò chơi

> **Trọng tâm bài học:** điều phối vật lý, hoạt ảnh và logic theo quan hệ đọc–ghi để chuyển động, tương tác và kết quả cùng tuân theo một bộ luật. **Nguyên tắc cốt lõi:** chốt kết quả từ dữ liệu đã được giải quyết ở đúng pha; hoạt ảnh và số lần dựng hình không được tự cấp lại quyền thay đổi vị trí, thời hạn hay phần thưởng.

## Mục tiêu học tập

- Phân biệt nhịp lấy đầu vào, tick mô phỏng, cập nhật hoạt ảnh và dựng hình.
- Chia logic trò chơi thành phần trước vật lý và phần giải quyết hệ quả sau vật lý.
- Xác định nguồn có thẩm quyền đối với vị trí, điều kiện tương tác và kết quả phiên.
- Thiết kế hợp đồng giữa sự kiện gameplay, hoạt ảnh và hiệu ứng không phụ thuộc số lần dựng hình.
- Lập dấu vết cập nhật để kiểm tra hai lịch khung hình có giữ cùng kết quả mô phỏng hay không.

Một nhân vật có thể nhận lệnh đi sang phải, bị cổng chặn, phát hoạt ảnh bước chân và làm đồng hồ nhiệm vụ hết hạn trong cùng một khoảng thời gian. Nếu mỗi callback tự sửa vị trí, kết quả và phần thưởng, game có thể chạy đúng ở một tốc độ khung hình nhưng sai khi máy vẽ nhanh hơn, khung hình bị chậm hoặc hoạt ảnh bị bỏ qua.

Điều phối cập nhật là xác định **ai đọc dữ liệu nào, ai được ghi, tại thời điểm nào và ai phải chờ kết quả của ai**. Không có một thứ tự mang tên “logic → vật lý → hoạt ảnh” đúng cho mọi game. Một số logic chuẩn bị đầu vào cho vật lý; một số khác chỉ được quyết định sau khi vật lý đã trả kết quả. Hoạt ảnh cũng có thể chỉ trình bày, hoặc cung cấp chuyển động cần được luật và vật lý chấp nhận.

## 1. Bắt đầu từ quan hệ dữ liệu, không từ tên callback

### 1.1. Một ví dụ cần được chốt thành luật

Xét nguyên mẫu xe đưa thư chạy trên đường thẳng. Xe nhặt kiện khi chạm điểm nhận, chờ cổng mở và giao kiện trước hạn. Ta cần trả lời:

- Tín hiệu mở cổng ở tick hiện tại có tác dụng trước hay sau lần di chuyển của tick ấy?
- Nếu tới đích đúng tick cuối, giao thành công hay hết hạn trước?
- “Đang chạy” nghĩa là người chơi giữ phím, hay xe thật sự thay đổi vị trí?
- Hiệu ứng giao thư bị tắt có được làm mất điểm không?
- Trong một khung hình chạy ba tick vật lý, một lần nhấn giao có bị thực hiện ba lần không?

Đây là các quyết định thiết kế, không phải chi tiết có thể giao ngẫu nhiên cho thứ tự đăng ký callback. Khi hai thứ tự tạo ra hai kết quả, phải công bố thứ tự phù hợp với luật rồi kiểm thử nó.

### 1.2. Một sơ đồ phụ thuộc tối thiểu

```mermaid
flowchart TD
    A["Thu đầu vào và gắn ý định"] --> B["Logic trước vật lý: trạng thái và điều khiển"]
    B --> C["Chuẩn bị vận tốc hoặc yêu cầu chuyển động"]
    C --> D["Bước vật lý hoặc bộ điều khiển va chạm"]
    D --> E["Đọc vị trí và tiếp xúc đã giải quyết"]
    E --> F["Logic sau vật lý: nhặt, giao, thắng hoặc thua"]
    F --> G["Chốt snapshot và sự kiện có danh tính"]
    G --> H["Chọn pose và nội suy phần hiển thị"]
    G --> I["Âm thanh, HUD và hiệu ứng tùy chọn"]
    H --> J["Camera và dựng hình"]
    I --> J
```

Sơ đồ này mô tả nguyên mẫu trong bài, không khẳng định mọi engine thực thi một bước vật lý hoàn chỉnh ngay trong một callback người dùng. Nếu engine sở hữu solver và luồng callback, ta phải đặt từng công đoạn vào điểm mở rộng được tài liệu của engine bảo đảm.

### 1.3. Ma trận đọc–ghi làm rõ lỗi nhiều chủ sở hữu

| Công đoạn | Đọc | Được ghi | Không nên tự quyết định |
| --- | --- | --- | --- |
| Adapter đầu vào | Thiết bị, ánh xạ phím, trạng thái tiêu điểm | Ý định hoặc lệnh có phạm vi phiên/tick | Điểm, va chạm, kết quả ván |
| Logic trước vật lý | Ý định đã chốt, trạng thái nhân vật, timer luật | Trạng thái điều khiển, yêu cầu vận tốc/lực | Kết luận đã tới đích từ vị trí dự đoán chưa được giải quyết |
| Vật lý/controller | Trạng thái thân, collider, yêu cầu chuyển động | Vị trí và vận tốc được chấp nhận, kết quả tiếp xúc | Tự cấp mọi phần thưởng nghiệp vụ |
| Logic sau vật lý | Kết quả chuyển động và tiếp xúc, quy tắc | Vật phẩm đã nhặt, điểm, kết quả, sự kiện | Suy kết quả từ frame hoạt ảnh |
| Trình bày | Snapshot đã chốt, sự kiện, thời gian hiển thị | Pose, tham số blend, camera, âm thanh | Vị trí mô phỏng và điểm |

Một thuộc tính có thể có nhiều người đọc nhưng chỉ nên có một đường ghi có thẩm quyền tại một pha. “Cả Animator và controller cùng ghi transform” là một xung đột thẩm quyền, không chỉ là rung hình cần lọc.

## 2. Phân chia logic trước và sau vật lý

### 2.1. Trước vật lý: chuẩn bị điều sẽ được thử

Các công việc thường phù hợp trước bước vật lý gồm:

- Chốt trạng thái giữ hướng và lấy các cạnh nhấn dành cho tick.
- Kiểm tra nhân vật có được nhận hành động trong trạng thái hiện tại không.
- Chuyển ý định thành lực, vận tốc mong muốn hoặc yêu cầu của character controller.
- Cập nhật các cửa sổ thuộc luật như thời điểm một cơ chế tương tác bắt đầu có hiệu lực.
- Áp dụng thay đổi môi trường được thiết kế có hiệu lực ngay ở tick này, chẳng hạn mở cổng.

Một yêu cầu di chuyển không chứng minh chuyển động đã xảy ra. Vị trí sau dự đoán có thể bị tường, mặt dốc hoặc thân khác làm thay đổi. Nếu chọn hoạt ảnh bước chân chỉ từ đầu vào, người chơi có thể thấy chân bước nhanh trong khi xe hoặc nhân vật đang đứng sát vật cản. Có game muốn hoạt ảnh đẩy tường; khi đó cần một trạng thái riêng, không gọi nó là vận tốc thực.

Với physics body động, điều khiển bằng lực hoặc vận tốc phải tuân theo API và chế độ mô phỏng đã chọn. Với controller động học, lời gọi di chuyển có thể thực hiện truy vấn và trả kết quả ngay. Hai đường này không có cùng hợp đồng thời gian; không áp một mẹo của controller cho mọi loại body.

### 2.2. Sau vật lý: giải quyết điều đã được chấp nhận

Các quyết định cần vị trí hoặc tiếp xúc mới gồm:

- Xe thật sự đi được bao xa trong tick.
- Nhân vật còn chạm đất hay đã bước khỏi mép.
- Vùng nhận kiện có được chạm hoặc đi xuyên qua trong bước ấy.
- Vật phẩm đã được một tác nhân khác nhận trước chưa.
- Một lần tới đích có đủ điều kiện kết thúc phiên không.

Nếu engine phát nhiều callback tiếp xúc cho một cặp vật thể hoặc nhiều collider của một đối tượng, phải chuẩn hóa chúng thành cùng danh tính gameplay trước khi cấp thưởng. Callback là bằng chứng đầu vào của luật, không nhất thiết là một giao dịch độc lập.

Không phải engine nào cũng cho một hàm “sau toàn bộ vật lý” đơn giản trong mã người dùng. Có thể cần gom thông báo trong tick, rồi giải quyết ở một pha được chỉ rõ; có thể dùng kết quả của API di chuyển động học ngay sau lời gọi. Khi chưa có bảo đảm về thứ tự, không tự suy từ lần chạy quan sát được.

### 2.3. Một thứ tự có thể làm thay đổi kết quả hợp lệ

Trong ví dụ, cổng mở đầu tick 4. Xe ở `x = 1,5` trước tick này, mỗi bước muốn đi thêm `0,5` m. Nếu mở cổng trước kiểm tra va chạm, xe tới `x = 2` trong tick 4. Nếu mở sau bước ấy, xe bị chặn một tick. Cả hai đều lập trình được; nhưng phải chọn một rồi giữ nhất quán.

Tương tự, nguyên mẫu quy định **kiểm tra giao thành công trước kiểm tra hết hạn**. Đến đích ở tick cuối là thắng. Nếu cần luật “chỉ nhận trước hạn, không nhận đúng hạn”, phải đổi đặc tả và test cùng nhau. Không vá bằng cách cộng trừ một epsilon tùy ý vào tick nguyên.

## 3. Hoạt ảnh dùng đồng hồ nào và có quyền gì?

### 3.1. Phân biệt trạng thái gameplay và trạng thái hình ảnh

| Dữ kiện | Chủ sở hữu phù hợp | Ví dụ |
| --- | --- | --- |
| Có kiện hay không | Lõi luật | `carrying = true` sau lần nhặt được chấp nhận |
| Vị trí có va chạm | Controller/physics theo hợp đồng | Vị trí dừng trước cổng |
| Clip đang hiển thị | Trình bày hoặc bộ điều phối hoạt ảnh | Đi thường, đi có kiện, bị chặn |
| Tiến độ một clip trang trí | Đồng hồ trình bày | Pha lắc bánh xe hoặc chớp biểu tượng |
| Cửa sổ tương tác có ảnh hưởng luật | Đồng hồ mô phỏng hoặc một nguồn thời gian được luật chọn | Cho nhận kiện từ tick 10 đến hết tick 12 |
| Độ trễ UI không thuộc ván | Đồng hồ UI riêng | Bảng cài đặt mờ vào khi ván đang pause |

Không cần ép mọi clip chạy cùng tần suất với vật lý. Cần ép **những dữ kiện có quan hệ nhân quả với luật** dùng một hợp đồng nhất quán. Một clip thay đổi tốc độ vì tùy chọn hiệu ứng không được làm xe giao thêm thư.

### 3.2. Clip không hoàn tất không có nghĩa hành động chưa xảy ra

Nếu nhặt kiện đã được luật xác nhận, sự kiện `ParcelPicked` có thể yêu cầu trình bày phát âm, đổi sprite và hiện thông báo. Khi người chơi chuyển cảnh hoặc tắt âm thanh, phần trình bày có thể dừng. Kiện vẫn đã được nhận.

Ngược lại, nếu thiết kế yêu cầu thao tác giao diễn ra trong một khoảng chờ có thể hủy, trạng thái mô phỏng phải biểu diễn khoảng chờ ấy: mã hành động, tick bắt đầu, tick hoàn tất, điều kiện hủy. Clip minh họa cùng tiến trình; callback kết thúc clip có thể gửi một tín hiệu cần kiểm chứng, không tự bỏ qua các điều kiện của hành động.

Một sự kiện hoạt ảnh có thể đến muộn, bị lặp, không xảy ra do clip bị ngắt, hoặc thay đổi khi artist sửa thời lượng. Vì vậy không dùng duy nhất `animation_finished` để suy ra mọi giao dịch nghiệp vụ. Nếu nguồn thời gian chủ đích thật sự là clip, cần bảo đảm đường hủy, blend, phát lại và danh tính lần phát đều được đặc tả và kiểm tra.

### 3.3. Root motion là ngoại lệ cần hợp đồng, không phải cấm tuyệt đối

Một hướng thiết kế hợp lệ là lấy độ dời mong muốn từ animation rồi đưa nó qua controller/physics. Khi ấy phải biết:

1. Clip được đánh giá ở nhịp nào và cung cấp delta cho khoảng thời gian nào.
2. Ai tiêu thụ delta đúng một lần.
3. Kết quả sau va chạm có thể nhỏ hơn chuyển động mong muốn ra sao.
4. Pose, IK hoặc cách đặt chân sẽ phản ứng thế nào với kết quả thật.
5. Khi teleport, đổi parent hoặc ngắt clip, delta cũ bị vô hiệu hóa thế nào.

Không vừa để animation tự ghi vị trí cuối vừa dùng controller ghi đè trong cùng khoảng. Nếu cần hai nguồn, chúng phải được kết hợp ở một điểm có thẩm quyền, không tranh quyền qua thứ tự script.

### 3.4. Nội suy là một cách đọc, không phải một lần mô phỏng nữa

Giữ snapshot trước và sau tick, rồi dựng một vị trí trung gian để vẽ. Tọa độ trung gian không được ghi ngược vào body hoặc dùng thay cho trạng thái chuẩn khi xét nhận kiện. Nội suy giữa hai snapshot thường thêm một phần độ trễ trình bày; đổi lại chuyển động nhìn đều hơn khi số khung lớn hơn số tick.

Khi teleport hoặc chuyển phiên, phải đặt lại lịch sử nội suy. Nếu không, hình có thể lướt từ vị trí cũ tới điểm mới qua tường dù luật đã chuyển ngay. Khi kết thúc ván, nguyên mẫu trong bài vẽ snapshot hiện tại để không trì hoãn kết quả cuối; đây là chính sách trình bày được công bố, không một quy tắc bắt buộc cho mọi trò chơi.

## 4. Những điểm phải khóa khi ghép vào engine

### 4.1. Tần suất không tự bảo đảm thứ tự

Hai hàm cùng chạy ở nhịp cố định vẫn có thể đọc–ghi sai thứ tự. Nếu hệ thống A cần kết quả của B, dùng bộ điều phối rõ, điểm mở rộng của engine hoặc thứ tự xử lý có tài liệu. Không dựa vào tên file, vị trí trong hierarchy, thứ tự tạo hoặc kết quả thử một lần.

Trong Unity, cần đối chiếu vòng đời, chế độ animation và chế độ mô phỏng vật lý của phiên bản đang dùng. `FixedUpdate` không phải một cam kết rằng từng lời gọi của ta đã bao quanh trọn một bước solver. Tránh gọi mô phỏng vật lý thủ công trong khi vẫn giữ engine tự mô phỏng cùng thế giới.

Trong Godot, xử lý theo khung và xử lý vật lý là hai nhịp khác nhau. Animation có chế độ cập nhật gắn với vật lý, theo process hoặc thủ công. Chọn chế độ dựa trên thuộc tính đang được điều khiển, không chỉ dựa trên việc clip có trông mượt hay không. Bài này không thay thế tài liệu chi tiết về lịch xử lý của từng engine.

### 4.2. Cạnh nhấn và trạng thái giữ có cách tiêu thụ khác nhau

Giữ phải có thể cung cấp cùng ý định di chuyển cho nhiều tick. Một lần bấm tương tác thường phải thành một lệnh có số thứ tự, được tiêu thụ một lần. Nếu lưu chung `pressed = true` rồi để ba tick cùng đọc, một khung hình chậm có thể tạo ba lần giao.

Một adapter đơn giản có thể chốt cạnh nhấn vào queue và giữ trạng thái trục riêng. Khi mất tiêu điểm hoặc pause, xóa trạng thái giữ theo chính sách. Nếu yêu cầu replay chính xác, lưu ý định đã được gán cho tick; chỉ lưu thời điểm khung hình thấy phím là chưa đủ để tái lập mọi trường hợp.

### 4.3. Thay đổi cấu trúc và hiệu ứng nên qua ranh giới commit

Không xóa ngay mọi đối tượng được nhặt trong lúc một bộ sưu tập khác vẫn đang duyệt chúng. Có thể đánh dấu nhận trong lõi, hoàn tất vòng giải quyết rồi thu hồi ở điểm an toàn. Các observer HUD/âm thanh nhận sự kiện sau khi trạng thái đã chốt, và lỗi của observer không được hoàn tác ngẫu nhiên luật đã được xác nhận.

Nếu một observer được phép gọi lồng vòng cập nhật, số thứ tự và dữ liệu trung gian có thể bị hỏng. Ví dụ dưới đây từ chối lời gọi lồng, đồng thời giữ sự kiện có ID để observer không phát cùng hiệu ứng hai lần khi nhận lại cùng batch.

## 5. Ví dụ hoàn chỉnh: xe thư qua cổng mở theo tick

### 5.1. Hợp đồng của phòng thử

Đây là mô hình giảng dạy một chiều, không phải một engine vật lý. Một “bước vật lý” chỉ tính quãng đường mong muốn, giới hạn đường và trả lại vị trí cũ khi bước ấy vượt cổng đang đóng. Nó không mô phỏng động lực học, gia tốc, nhiều thân hay CCD tổng quát.

- Đường dài 4 m, xe bắt đầu ở `x = 0`.
- Tick mô phỏng dài `100.000 µs`, tức `0,1 s`; tốc độ mong muốn là `5 m/s`.
- Đầu vào là trục `-1`, `0` hoặc `1`. Bài thử giữ phải từ trước tick đầu.
- Điểm nhận kiện ở `x = 1`; chỉ nhặt được một lần trong phiên.
- Cổng ở `x = 2` mở đầu tick 4 theo cấu hình mặc định.
- Điểm giao ở `x ≥ 3`; cần đang mang kiện.
- Hạn là cuối tick 6. Giao thành công ở tick 6 được xét trước hết hạn.
- Sau kết thúc, vị trí, kiện và điểm không đổi; bộ đếm tick của scheduler vẫn tiến để quan sát lịch cập nhật.
- Mỗi khung nhận tối đa `250.000 µs` cho mô phỏng. Phần vượt bị loại công khai, không được coi là thời gian đã chơi.
- Khi pause, thời gian khung không đi vào bộ tích lũy; trạng thái giữ được xóa và lịch sử nội suy được đặt về snapshot hiện tại.

Bước 100 ms được chọn để người học dễ đọc dấu vết, không phải một đề xuất tần suất vật lý cho sản phẩm thật. Với bộ tích lũy luôn nhỏ hơn một tick sau xử lý và ngưỡng khung 250 ms, một lần `advance()` chạy tối đa ba tick. Sản phẩm thật cần chọn h và chính sách quá tải theo yêu cầu riêng.

### 5.2. Mã Node.js tự chứa

Lưu khối sau thành `schedule-demo.mjs` và chạy `node schedule-demo.mjs`. Mã không phụ thuộc thư viện ngoài. Chỉ vị trí snapshot được dùng để chọn hình vẽ; lớp trình bày không có quyền sửa trạng thái mô phỏng.

```javascript
import assert from "node:assert/strict";

const STEP_US = 100_000;
const MAX_FRAME_US = 250_000;
const H = STEP_US / 1_000_000;
const SPEED = 5;
const GATE_X = 2;
const PICKUP_X = 1;
const DELIVERY_X = 3;

function initialState() {
  return Object.freeze({
    tick: 0, x: 0, gateOpen: false,
    picked: false, carrying: false, score: 0, phase: "playing"
  });
}

function snapshot(state, pose) {
  return Object.freeze({ ...state, pose });
}

function simulateTick(state, axis, rules) {
  const next = { ...state, tick: state.tick + 1 };
  const events = [];
  const emit = (type) => events.push(Object.freeze({
    id: `${rules.runId}/${next.tick}/${events.length}`,
    tick: next.tick, type
  }));

  // A tick counter can continue, but ended gameplay is sealed.
  if (state.phase !== "playing") {
    return Object.freeze({
      state: Object.freeze(next),
      events: Object.freeze(events),
      pose: state.phase === "won" ? "celebrate" : "tired"
    });
  }

  // Phase 1: pre-physics gameplay changes for this tick.
  if (!next.gateOpen && next.tick >= rules.unlockAt) {
    next.gateOpen = true;
    emit("GateOpened");
  }
  const requestedDx = axis * SPEED * H;

  // Phase 2: tiny kinematic controller, not a general solver.
  const beforeX = next.x;
  let acceptedX = Math.min(4, Math.max(0, beforeX + requestedDx));
  const blocked = !next.gateOpen && beforeX < GATE_X &&
    acceptedX >= GATE_X;
  if (blocked) {
    acceptedX = beforeX;
    emit("GateBlocked");
  }
  next.x = acceptedX;
  const actualDx = next.x - beforeX;

  // Phase 3: resolve consequences from accepted movement.
  const touchesPickup = Math.min(beforeX, next.x) <= PICKUP_X &&
    Math.max(beforeX, next.x) >= PICKUP_X;
  if (!next.picked && touchesPickup) {
    next.picked = true;
    next.carrying = true;
    emit("ParcelPicked");
  }
  if (next.carrying && next.x >= DELIVERY_X) {
    next.carrying = false;
    next.score += 1;
    next.phase = "won";
    emit("ParcelDelivered");
  } else if (next.tick >= rules.deadline) {
    next.phase = "lost";
    emit("DeadlineReached");
  }

  // Phase 4: choose presentation intent from the committed outcome.
  const pose = next.phase === "won" ? "celebrate" :
    next.phase === "lost" ? "tired" :
    blocked ? "blocked" :
    actualDx !== 0 ? (next.carrying ? "walk-loaded" : "walk") : "idle";
  return Object.freeze({
    state: Object.freeze(next), events: Object.freeze(events), pose
  });
}

class Presenter {
  #seen = new Set();
  #events = [];
  #errors = [];
  #effect;
  #clip = "idle";
  #clipTime = 0;

  constructor(effect = () => {}) {
    if (typeof effect !== "function") throw new TypeError("effect");
    this.#effect = effect;
  }

  consume(events) {
    for (const event of events) {
      if (this.#seen.has(event.id)) continue;
      this.#seen.add(event.id);
      this.#events.push(event);
      try {
        this.#effect(event);
      } catch (error) {
        this.#errors.push(Object.freeze({ id: event.id, error }));
      }
    }
  }

  draw(previous, current, alpha, displayDt) {
    if (current.pose !== this.#clip) {
      this.#clip = current.pose;
      this.#clipTime = 0;
    }
    this.#clipTime += displayDt;
    // Final result is shown immediately. Interpolation is read-only.
    const x = current.phase === "playing" ?
      previous.x + (current.x - previous.x) * alpha : current.x;
    return Object.freeze({
      x, clip: this.#clip, clipTime: this.#clipTime,
      tick: current.tick, phase: current.phase, alpha
    });
  }

  get events() { return Object.freeze([...this.#events]); }
  get errors() { return Object.freeze([...this.#errors]); }
}

class Loop {
  #state = initialState();
  #previous = snapshot(this.#state, "idle");
  #current = this.#previous;
  #accUs = 0;
  #axis = 0;
  #paused = false;
  #advancing = false;
  #rules;
  #presenter;

  constructor({ runId, unlockAt = 4, deadline = 6, presenter = new Presenter() }) {
    if (typeof runId !== "string" || runId.length === 0) {
      throw new TypeError("runId");
    }
    for (const value of [unlockAt, deadline]) {
      if (!Number.isSafeInteger(value) || value < 1) {
        throw new RangeError("positive integer tick required");
      }
    }
    if (!(presenter instanceof Presenter)) throw new TypeError("presenter");
    this.#rules = Object.freeze({ runId, unlockAt, deadline });
    this.#presenter = presenter;
  }

  setAxis(axis) {
    if (this.#advancing) throw new Error("cannot set input during advance");
    if (![-1, 0, 1].includes(axis)) throw new RangeError("axis");
    if (this.#paused) return false;
    this.#axis = axis;
    return true;
  }

  setPaused(paused) {
    if (this.#advancing) throw new Error("cannot pause during advance");
    if (typeof paused !== "boolean") throw new TypeError("paused");
    this.#paused = paused;
    if (paused) this.#axis = 0;
    this.#previous = this.#current;
  }

  advance(frameUs) {
    if (!Number.isSafeInteger(frameUs) || frameUs < 0) {
      throw new RangeError("nonnegative integer microseconds required");
    }
    if (this.#advancing) throw new Error("reentrant advance");
    this.#advancing = true;
    try {
      if (this.#paused) {
        return Object.freeze({
          steps: 0, acceptedUs: 0, excludedUs: frameUs,
          view: this.#presenter.draw(this.#current, this.#current, 0, 0)
        });
      }
      const acceptedUs = Math.min(frameUs, MAX_FRAME_US);
      this.#accUs += acceptedUs;
      let steps = 0;
      while (this.#accUs >= STEP_US) {
        const result = simulateTick(this.#state, this.#axis, this.#rules);
        this.#state = result.state;
        this.#previous = this.#current;
        this.#current = snapshot(this.#state, result.pose);
        this.#accUs -= STEP_US;
        steps += 1;
        // Gameplay is committed before optional observer work.
        this.#presenter.consume(result.events);
      }
      const alpha = this.#accUs / STEP_US;
      return Object.freeze({
        steps, acceptedUs, excludedUs: frameUs - acceptedUs,
        view: this.#presenter.draw(
          this.#previous, this.#current, alpha, acceptedUs / 1_000_000
        )
      });
    } finally {
      this.#advancing = false;
    }
  }

  get state() { return this.#state; }
  get remainderUs() { return this.#accUs; }
}

// Exactly totalUs integer microseconds, split into count render frames.
function frames(count, totalUs = 1_000_000) {
  return Array.from({ length: count }, (_, i) =>
    Math.floor((i + 1) * totalUs / count) - Math.floor(i * totalUs / count));
}

function run(renderFrames, unlockAt = 4) {
  const presenter = new Presenter();
  const loop = new Loop({ runId: "mail-01", unlockAt, presenter });
  loop.setAxis(1);
  for (const us of renderFrames) loop.advance(us);
  return { loop, presenter };
}

const at60 = run(frames(60));
const at120 = run(frames(120));
assert.deepEqual(at60.loop.state, at120.loop.state);
assert.equal(at60.loop.state.tick, 10);
assert.equal(at60.loop.state.x, 3);
assert.equal(at60.loop.state.phase, "won");
assert.equal(at60.loop.state.score, 1);
assert.deepEqual(at60.presenter.events.map(e => [e.tick, e.type]), [
  [2, "ParcelPicked"], [4, "GateOpened"], [6, "ParcelDelivered"]
]);

const later = run(frames(60), 5);
assert.equal(later.loop.state.phase, "lost");
assert.equal(later.loop.state.x, 2.5);
assert.equal(later.loop.state.score, 0);
assert.equal(later.presenter.events.filter(e => e.type === "GateBlocked").length, 1);

const pausePresenter = new Presenter();
const paused = new Loop({ runId: "mail-pause", presenter: pausePresenter });
paused.setAxis(1);
paused.advance(200_000);
paused.setPaused(true);
const beforePause = paused.state;
assert.equal(paused.advance(900_000).steps, 0);
assert.deepEqual(paused.state, beforePause);
paused.setPaused(false);
paused.advance(100_000);
assert.equal(paused.state.x, 1); // Held direction was cleared.

let effectAttempts = 0;
const failingPresenter = new Presenter(() => {
  effectAttempts += 1;
  throw new Error("optional sound unavailable");
});
const withFailure = new Loop({ runId: "mail-effects", presenter: failingPresenter });
withFailure.setAxis(1);
for (const us of frames(60)) withFailure.advance(us);
assert.equal(withFailure.state.score, 1);
const recorded = failingPresenter.events;
failingPresenter.consume(recorded);
assert.equal(effectAttempts, recorded.length);
assert.equal(failingPresenter.errors.length, recorded.length);

const hitch = new Loop({ runId: "mail-hitch" });
hitch.setAxis(1);
const hitchResult = hitch.advance(300_000);
assert.equal(hitchResult.acceptedUs, 250_000);
assert.equal(hitchResult.excludedUs, 50_000);
assert.equal(hitchResult.steps, 2);
assert.equal(hitch.remainderUs, 50_000);
assert.equal(hitch.state.x, 1);

assert.throws(() => hitch.advance(Number.NaN), RangeError);
assert.throws(() => hitch.setAxis(2), RangeError);
console.log("PASS: schedule, ordering, pause, effects and frame limit");
console.log(at60.presenter.events.map(e => `${e.tick}:${e.type}`).join(" | "));
```

### 5.3. Đọc dấu vết theo pha

Với cấu hình mặc định và giữ phải liên tục, phần gameplay quan trọng là:

| Tick | Cổng đầu bước | Vị trí sau controller | Kết quả sau vật lý | Pose được chọn |
| --- | --- | --- | --- | --- |
| 1 | Đóng | 0,5 | Chưa có kiện | `walk` |
| 2 | Đóng | 1,0 | Nhặt kiện một lần | `walk-loaded` |
| 3 | Đóng | 1,5 | Đang mang kiện | `walk-loaded` |
| 4 | Mở ngay pha trước vật lý | 2,0 | Đi qua vị trí cổng | `walk-loaded` |
| 5 | Mở | 2,5 | Chưa đủ điều kiện giao | `walk-loaded` |
| 6 | Mở | 3,0 | Giao trước kiểm tra hết hạn, cộng 1 điểm | `celebrate` |
| 7–10 | Mở | 3,0 | Kết quả đã chốt, không nhận thưởng thêm | `celebrate` |

Hai lịch có 60 và 120 lần dựng trong một giây vẫn chạy 10 tick với cùng ý định. Các sự kiện gameplay giống nhau. Tiến độ clip của hai renderer không được dùng làm tiêu chí so sánh kết quả gameplay: số lần đổi clip và thời điểm một khung nhìn thấy pose mới có thể khác nhau.

Thử thay `unlockAt` thành 5. Tick 4 xe bị chặn tại 1,5; tick 5 tới 2; tick 6 tới 2,5 và hết hạn. Đây là tác động của thời điểm cổng mở theo luật. Không nên “sửa” bằng việc nhân tốc độ theo FPS để bù một thứ tự sai.

### 5.4. Những lựa chọn cần thấy rõ trong mã

- **Vị trí do controller ghi một lần mỗi tick.** Renderer chỉ nhận hai snapshot đã đóng băng; việc vẽ thêm không đẩy xe đi thêm.
- **Logic kết quả đọc vị trí đã được giải quyết.** Không giao thư chỉ vì đầu vào mong muốn đưa xe qua đích.
- **Sự kiện có danh tính và được phát sau commit.** Observer nhận lại cùng sự kiện không thử phát âm lần nữa; lỗi âm thanh không xóa điểm.
- **Pose dựa vào kết quả chuyển động.** Bị cổng chặn là `blocked`, không giả rằng giữ phải luôn có nghĩa đang đi.
- **Mỗi loại thời gian có hợp đồng.** Luật dùng tick nguyên; nội suy dùng phần dư; clip dùng thời gian trình bày được chấp nhận. Pause không trừ hạn trong mô phỏng.

Mỗi phiên mới phải có `runId` riêng nếu dùng lại cùng presenter; nếu không, ID của phiên mới có thể trùng ID đã thấy. Phòng thử giữ log và tập ID trong bộ nhớ để kiểm tra; sản phẩm lâu dài cần giới hạn lưu trữ và thu hồi chúng theo vòng đời, không xóa tùy tiện khi sự kiện còn có thể được gửi lại.

Việc đánh dấu sự kiện trước khi thử hiệu ứng là chính sách “thử tối đa một lần” cho hiệu ứng tùy chọn. Nó không bảo đảm âm thanh đã phát thành công và không phải cơ chế giao dịch mạng. Nếu muốn thử lại một đầu ra thiết yếu, cần một hàng đợi/lời xác nhận riêng thay vì phát lại mọi observer vô điều kiện.

## 6. Kiểm chứng điều phối trước khi tối ưu

### 6.1. Kiểm tra các bất biến đúng tầng

| Điều cần bảo vệ | Cách kiểm tra |
| --- | --- |
| Số lần dựng không đổi phần thưởng | Chạy cùng tick/input qua nhiều lịch dựng, so trạng thái và sự kiện |
| Cổng có hiệu lực đúng tick | Kiểm tra ngay trước, đúng và sau tick mở |
| Đến đích đúng hạn có kết quả duy nhất | Kiểm tra tick cuối với cả có kiện và không có kiện |
| Hiệu ứng không là nguồn cấp thưởng | Tắt observer, cho observer lỗi, phát lại batch |
| Pause không để phím bị giữ ngầm | Giữ hướng, pause, resume nhưng không nhấn lại |
| Dựng hình không sửa mô phỏng | Gọi dựng nhiều lần giữa hai tick rồi so snapshot |
| Lệnh nhấn được nhận đúng số lần | Cho một khung chạy nhiều tick, kiểm tra một ID lệnh chỉ tiêu thụ một lần |

Nguyên mẫu chưa có queue lệnh cạnh nhấn vì hành vi chỉ dùng trạng thái giữ trục. Khi thêm thao tác nhận/giao bằng nút, phải bổ sung queue và test của chính cơ chế đó; không lấy test giữ hướng làm bằng chứng đã xử lý mọi loại input.

### 6.2. Đọc số đo trong đúng phạm vi

Một lời gọi khung mất 20 ms có thể do nhiều tick bắt kịp, solver nặng, đánh giá skeleton, callback hoặc dựng hình. Đặt nhãn cho từng pha, đếm tick và số observer trước khi kết luận “vật lý chậm”. Đo trên bản dựng/thiết bị đại diện, không biến kết quả phòng thử số học thành benchmark của engine.

Tương tự, fixed timestep không tự tạo tính quyết định tuyệt đối giữa các hệ điều hành hoặc solver khác nhau. Nó giúp giữ cùng độ dài bước; nguồn ngẫu nhiên, thứ tự xử lý, số thực, input theo tick và thư viện vật lý vẫn cần kiểm soát nếu yêu cầu replay/đồng bộ đòi hỏi điều đó.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Xe chỉ xuyên cổng khi tắt một lớp animation. | Animation và controller cùng ghi transform; thay đổi phần nhìn làm mất phép kiểm tra vật cản. | Chọn controller là nơi chốt vị trí; nếu dùng root motion, truyền delta mong muốn qua controller đúng một lần mỗi tick. |
| Điểm phụ thuộc vào clip có bị ngắt hay không. | Callback kết thúc clip đang cấp thưởng; bỏ clip làm mất điểm, phát lại có thể cấp trùng. | Lõi luật xác nhận kết quả bằng mã hành động/phiên; clip đọc sự kiện sau commit, callback cũ không có quyền cấp thêm. |
| Bật camera thứ hai làm game chạy nhanh hơn. | Di chuyển nằm trong callback dựng được gọi theo camera hoặc lượt vẽ. | Đưa chuyển động vào tick mô phỏng; mỗi camera chỉ đọc snapshot của cùng tick. So trạng thái khi vẽ một và hai lần. |
| Máy chậm tạo nhiều giao dịch từ một lần bấm. | Cờ cạnh nhấn tồn tại qua nhiều tick bắt kịp trong một khung. | Tách trục giữ khỏi queue lệnh cạnh nhấn; gắn sequence theo phiên và tiêu thụ/ghi kết quả một lần. |
| Đổi 60 FPS sang 120 FPS làm thay thời hạn nhiệm vụ. | Hạn đếm theo frame hiển thị hoặc trừ delta hai lần ở hai hệ thống. | Đặt thời hạn trên tick/đồng hồ luật có chủ sở hữu; chạy cùng input theo tick qua hai lịch render để so kết quả. |
| Tắt âm thanh làm trạng thái không kết thúc. | Luật đang chờ một hiệu ứng tùy chọn thay vì điều kiện nghiệp vụ. | Chốt kết thúc từ trạng thái; cô lập lỗi observer, hiển thị kết quả dù thiết bị âm thanh không dùng được. |
| Cổng nhìn đã mở nhưng nhân vật bị chặn thêm một tick. | Tín hiệu mở cổng được áp sau khi controller đọc collider, trái hợp đồng mở đầu tick. | Ghi thứ tự trước vật lý → controller → giải quyết hệ quả; test vị trí ngay cuối tick mở cổng, không chỉ kiểm tra màu cổng. |
| Hình xe lướt qua tường sau teleport hoặc chuyển scene. | Renderer còn nội suy giữa snapshot thuộc hai vị trí/phiên khác nhau. | Đặt snapshot trước và hiện tại về điểm mới, hủy dữ liệu trình bày cũ; không ghi vị trí nội suy trở lại body để chữa hình. |

Mỗi dấu hiệu cần được truy tới thuộc tính bị ghi sai tầng hoặc pha. Sửa bằng cách làm rõ nguồn có thẩm quyền trước, rồi mới thêm lọc hình, epsilon hoặc tăng tần suất.

## Bài thực hành

### Bài 1. Đặt thứ tự cổng và hạn

Dùng đúng xe trong ví dụ, giữ phải, tick 100 ms, tốc độ 5 m/s, kiện ở 1 m, đích 3 m và hạn 6 tick. So sánh hai cấu hình cổng mở đầu tick 4 và đầu tick 5.

Lập bảng tick 1–6 gồm cổng, vị trí sau vật lý, trạng thái mang kiện, điểm và kết quả. Nêu một test hồi quy sẽ thất bại nếu lập trình viên chuyển mở cổng xuống sau controller mà không đổi đặc tả.

### Bài 2. Ba tick trong một khung

Một nhân vật có `interactPressed = true` do một lần bấm. Trong khung tiếp theo, scheduler cần chạy ba tick vật lý. Người viết đặt `if (interactPressed) spawnSignal()` ở mỗi tick rồi chỉ xóa cờ cuối khung.

Hãy chỉ ra số lần tạo tín hiệu sai, thiết kế lệnh `{sessionId, sequence, targetTick}` để chỉ tiêu thụ một lần và mô tả cách đối chiếu khi nhận lại cùng lệnh. Tách chính sách cho thao tác giữ hướng khỏi chính sách cho cạnh nhấn.

### Bài 3. Hoạt ảnh và thế giới không cùng nhịp

Một mô phỏng có hai snapshot: trước tick xe ở 1 m, sau tick xe ở 1,5 m. Phần dư là 25.000 µs với h = 100.000 µs. Renderer dùng nội suy tuyến tính giữa hai snapshot. Luật nhặt kiện xét trên vị trí sau controller; hiệu ứng đèn báo nhặt được phát từ một sự kiện có ID.

Tính tọa độ đang vẽ. Nếu renderer vẽ hai lần trước tick tiếp theo, luật có được xét lại để nhặt kiện không? Nếu clip đèn báo bị tắt, điều gì phải giữ nguyên? Nêu việc cần làm với lịch sử nội suy khi chuyển xe ngay tới một scene mới ở 0 m.

### Bài 4. Delta từ hoạt ảnh phải qua controller

Một robot giao hộp có phiên `R7`, tick 100 ms và trạng thái đầu `x = 0`, chưa có hộp, điểm 0. Clip root motion cung cấp **đúng một delta cho mỗi tick mô phỏng**, lần lượt `+0,3; +0,4; +0,2; +0,4` m ở tick 1–4. Hộp ở 0,3 m; điểm giao ở `x ≥ 0,9` m. Chỉ nhặt một lần; giao có hộp cộng 1 điểm và chốt thắng. Hạn cuối tick 4, giao được xét trước hết hạn.

Cổng tại 0,6 m đóng tới hết tick 2, mở ở đầu tick 3. Controller từ chối **toàn bộ bước** nếu đường đi chạm/vượt cổng đang đóng; không kẹp xe tới mặt cổng. Giữa tick 2 và 3, bảng cài đặt pause game trong 500 ms: đồng hồ UI vẫn chạy, nhưng mô phỏng và việc trích root delta không chạy. Sau resume mới tiêu thụ delta của tick 3. Pose được chọn từ kết quả: đang đi có hộp là `carry`, bị từ chối là `blocked`, thắng là `celebrate`.

Lập bảng tick 1–4 gồm delta yêu cầu, cổng trước controller, x được chấp nhận, hộp, điểm, kết quả và pose. Ghi tác động của 500 ms pause lên tick/hạn/root delta. Tiếp đó, observer nhận lại sự kiện giao với cùng ID `R7/4/0` hai lần, rồi callback hoàn tất clip của R7 đến khi phiên mới R8 đã bắt đầu: thiết kế ba bất biến và bốn ca hồi quy để điểm, vị trí và việc phát hiệu ứng không bị sai. Đây là đặc tả logic theo số thập phân chính xác; khi hiện thực số thực, phải dùng chính sách ngưỡng phù hợp đơn vị, không sửa tick bằng epsilon.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Hai cấu hình có cùng ba tick đầu. Mỗi ô ghi `cổng; x; mang kiện; điểm; kết quả`, đều là trạng thái cuối tick; cổng thay đổi trong pha đầu của tick đã ghi.

| Tick | Mở đầu tick 4 | Mở đầu tick 5 |
| --- | --- | --- |
| 1 | Đóng; 0,5; không; 0; đang chơi | Đóng; 0,5; không; 0; đang chơi |
| 2 | Đóng; 1,0; có; 0; đang chơi | Đóng; 1,0; có; 0; đang chơi |
| 3 | Đóng; 1,5; có; 0; đang chơi | Đóng; 1,5; có; 0; đang chơi |
| 4 | Mở; 2,0; có; 0; đang chơi | Đóng; 1,5; có; 0; đang chơi |
| 5 | Mở; 2,5; có; 0; đang chơi | Mở; 2,0; có; 0; đang chơi |
| 6 | Mở; 3,0; không; 1; thắng | Mở; 2,5; có; 0; thua |

Xe nhận kiện tick 2. Cấu hình mở tick 4 giao thành công tick 6 vì xét giao trước hạn; cấu hình mở tick 5 bị giữ lại một bước nên hết hạn khi còn mang kiện. Test cần chốt cuối tick 4 của cấu hình mặc định: cổng mở, x bằng 2 và chưa kết thúc. Chuyển mở cổng xuống sau controller làm x còn 1,5 và phải bị test bắt, dù cổng nhìn thấy đã mở.

**Bài 2.** Cờ dùng ba lần sẽ tạo ba tín hiệu từ một cạnh nhấn. Adapter gắn một `sequence` duy nhất trong phiên và chọn tick tiêu thụ theo chính sách input. Ở tick ấy, handler kiểm tra phiên và sequence chưa dùng, kiểm tra điều kiện hành động, rồi ghi kết quả cho sequence cùng thay đổi gameplay. Các lần nhận lại tra cùng kết quả, không tạo mới. Không dùng targetTick đơn lẻ làm ID vì một tick có thể có nhiều lệnh hợp lệ. Trạng thái giữ hướng vẫn được lấy cho mỗi tick; không cần đổi nó thành một lệnh “đi đúng một bước” trừ khi thiết kế muốn thế. Nếu lệnh trễ quá tick đích, phải có chính sách từ chối/đổi tick hoặc cơ chế khác đã chọn, không lặng lẽ thực hiện lại nhiều lần.

**Bài 3.** `alpha = 25.000 / 100.000 = 0,25`, nên x đang vẽ bằng `1 + (1,5 − 1) × 0,25 = 1,125 m`. Vẽ hai lần chỉ đổi phần trình bày; không chạy lại phép nhặt từ nội suy. Sự kiện nhặt và trạng thái kiện vẫn giữ dù clip tắt, vì luật đã chốt từ controller. Khi chuyển scene tức thời, đặt cả snapshot trước và hiện tại của view về điểm mới, bỏ lịch sử trình bày của phiên/scene cũ và chặn callback cũ. Nếu thiết kế có chuyển cảnh mượt chủ đích, đó là một hiệu ứng riêng chứ không là tiếp tục nội suy body qua hai thế giới.

**Bài 4.** Dấu vết đúng phải dùng delta của clip như **yêu cầu**, không phải phép ghi transform cuối cùng:

| Tick | Delta yêu cầu | Cổng trước controller | x sau controller | Hộp đang mang | Điểm | Kết quả | Pose |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | +0,3 m | Đóng | 0,3 m | Có | 0 | Đang chơi | `carry` |
| 2 | +0,4 m | Đóng | 0,3 m | Có | 0 | Đang chơi | `blocked` |
| 3 | +0,2 m | Mở | 0,5 m | Có | 0 | Đang chơi | `carry` |
| 4 | +0,4 m | Mở | 0,9 m | Không | 1 | Thắng | `celebrate` |

Tick 2 muốn tới 0,7 m nhưng controller bác cả bước chạm cổng, nên không dồn 0,4 m bị từ chối sang tick 3. Trong 500 ms pause, tick vẫn là 2, hạn còn mốc 4 và chỉ số delta chưa tiến; UI có thể đổi, nhưng không sinh thêm bước mô phỏng hay mốc cấp thưởng. Resume tiêu thụ đúng delta +0,2 của tick 3.

Ba bất biến: (1) vị trí mô phỏng chỉ được controller chốt một lần cho mỗi tick; (2) cặp phiên/quyền giao chỉ tạo một lần cộng điểm, clip không là chủ sở hữu điểm; (3) observer chỉ thử hiệu ứng một lần cho một ID còn hợp lệ và không nhận completion của phiên cũ như kết quả phiên mới. Với chính sách hiệu ứng tùy chọn của bài, việc đánh dấu ID trước lần thử cũng ngăn lặp khi lần phát đầu lỗi; không được báo là âm thanh chắc chắn đã phát.

Bốn ca hồi quy cần có:

| Ca | Thao tác | Điều phải giữ |
| --- | --- | --- |
| Cổng đóng | Chạy tick 2 với delta +0,4 | x vẫn 0,3; điểm 0; pose blocked dù clip đã đề nghị bước dài |
| Pause ở giữa | Giữ pause 500 ms rồi resume | Không dùng trước delta tick 3; kết quả cuối vẫn như bảng, không hết hạn trong pause |
| Giao và phát lại | Chốt tick 4 rồi gửi lại ID `R7/4/0` hai lần | Điểm vẫn 1; observer đã thấy ID không thử thêm hiệu ứng; không chạy lại controller |
| Phiên cũ | Bắt đầu R8 rồi nhận callback clip của R7 | R8 giữ nguyên trạng thái ban đầu; bỏ callback do sai phiên, không suy ra R8 đã giao |

</details>

## Câu hỏi tự kiểm tra

1. Vì sao gọi cả hai script ở cùng nhịp fixed chưa bảo đảm logic đọc được vị trí sau vật lý của đúng tick?
2. Tại sao hoạt ảnh đi bộ nên xét chuyển động được chấp nhận hoặc trạng thái đẩy, thay vì chỉ xét người chơi giữ phải?
3. Khi nào root motion có thể tham gia luật chuyển động mà không tranh quyền ghi transform với controller?
4. Vì sao callback kết thúc clip không đủ làm nguồn cấp thưởng duy nhất cho hành động có thể bị hủy hoặc đổi scene?
5. Một observer nhận lại ID cũ sau khi lần phát âm trước đã lỗi: chính sách “thử tối đa một lần” bảo đảm gì và không bảo đảm gì?
6. Vì sao một phòng thử fixed timestep cho cùng kết quả ở hai lịch render chưa chứng minh mô phỏng quyết định giống hệt trên mọi nền tảng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Tần suất chỉ nói số lần/độ dài bước; không chỉ ra thứ tự đọc–ghi hoặc mốc solver đã commit. Cần điểm điều phối/đồng bộ được engine bảo đảm hoặc dùng trực tiếp kết quả controller theo hợp đồng, rồi kiểm tra dấu vết tick.
2. Giữ phải biểu diễn ý định, không chứng minh đã di chuyển. Vật cản có thể bác bước; pose dựa trên độ dời thật tránh chân trượt, còn hành vi đẩy tường cần được đặc tả thành pose riêng nếu muốn có.
3. Khi delta của clip được gắn với khoảng mô phỏng, tiêu thụ đúng một lần và đưa qua controller/physics để giải quyết va chạm. Chỉ kết quả được chấp nhận mới cập nhật vị trí; clip không đồng thời ghi thêm transform cuối.
4. Clip có thể bị ngắt, đổi tốc độ, không được đánh giá hoặc gửi tín hiệu cũ/lặp. Luật phải giữ danh tính hành động, điều kiện hoàn tất/hủy và phiên; callback chỉ là tín hiệu cần kiểm chứng nếu thiết kế dùng nó.
5. Nó ngăn observer thử lại cùng ID, kể cả khi lần thử trước ném lỗi, nên phát lại batch không nhân số lần thử. Nó không bảo đảm nghe được âm thanh; đầu ra bắt buộc cần cơ chế xác nhận/thử lại riêng có danh tính, không tái cấp thưởng để thử âm.
6. Fixed step chỉ cố định khoảng mô phỏng trong phép thử. Thứ tự xử lý, input gán tick, nguồn ngẫu nhiên, số thực và solver/thư viện còn có thể khác; phải kiểm soát thêm đúng những yếu tố yêu cầu replay hoặc mạng đòi hỏi.

</details>

## Checklist nghiệm thu điều phối cập nhật

- [ ] Ghi rõ mỗi dữ kiện dùng đồng hồ input, mô phỏng, trình bày hay UI; không trừ cùng hạn ở hai nơi.
- [ ] Có một đường ghi vị trí có thẩm quyền và bảng quyền đọc–ghi cho từng pha.
- [ ] Kiểm tra cổng/trạng thái môi trường có hiệu lực đúng trước hoặc sau controller như đặc tả.
- [ ] Xét tương tác trên vị trí/tiếp xúc đã được giải quyết, không trên vị trí dự đoán hoặc nội suy.
- [ ] Chốt ưu tiên thắng–hết hạn tại cùng tick và có ca kiểm tra ngay biên.
- [ ] Tách trục giữ khỏi cạnh nhấn; một khung có nhiều tick không tiêu thụ một ID lệnh nhiều lần.
- [ ] Nếu dùng root motion, ghi rõ nhịp trích delta, điểm tiêu thụ và cách vô hiệu hóa delta cũ khi đổi scene.
- [ ] Snapshot dựng chỉ đọc; teleport/đổi phiên đặt lại lịch sử để không nối hình qua hai thế giới.
- [ ] Tắt clip, tắt âm, cho observer lỗi hoặc phát lại ID không đổi phần thưởng đã commit.
- [ ] Pause/resume xóa input giữ theo chính sách, không chạy luật bằng thời gian pause và không giữ completion sai phiên.
- [ ] So cùng input theo tick qua ít nhất hai lịch render, lưu cả trạng thái lẫn sự kiện và ghi rõ chưa kiểm chứng điều gì ở engine thật.

## Ghi nhớ trước khi nối thêm một hệ thống

Điều phối không phải gom mọi thứ vào một hàm khổng lồ. Đó là giữ một đường nhân quả có thể đọc được: ý định được chốt, chuyển động được thử, kết quả được giải quyết, trạng thái được commit rồi mới có phản hồi. Hệ thống có thể ở nhiều module hoặc nhiều luồng, nhưng phải có điểm đồng bộ và quyền đọc–ghi rõ ràng.

Hãy hỏi bốn câu trước mỗi callback mới: nó đọc trạng thái của tick nào; nó được ghi thuộc tính nào; ai cần kết quả của nó; và nếu nó chạy không lần nào hoặc nhiều lần trong một khung, luật có còn đúng không? Trả lời được các câu ấy thường có giá trị hơn việc tăng ưu tiên script để chữa một lần rung hình.

## Tài liệu tham khảo

- [Unity 6.0 — Event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order): tra vòng callback, các pha animation và điểm mở rộng Player loop. Dùng để xác định vị trí tích hợp, không dùng sơ đồ rút gọn như bằng chứng mọi callback người dùng bao quanh solver.
- [Godot Engine — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): đối chiếu xử lý theo khung, xử lý vật lý và vai trò delta trước khi gắn công việc vào callback. Tài liệu nhánh `stable` có thể đổi; dự án thật cần chốt phiên bản engine/tài liệu.
- [Godot Engine — AnimationMixer](https://docs.godotengine.org/en/stable/classes/class_animationmixer.html): tra chế độ cập nhật animation theo physics, idle hoặc thủ công, cùng callback/phương thức liên quan. Các pha và luật xe thư trong bài là thiết kế mô phỏng riêng, không phải mã triển khai AnimationMixer.
