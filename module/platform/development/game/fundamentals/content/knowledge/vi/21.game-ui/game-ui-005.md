# Đồng bộ giao diện với trạng thái gameplay bằng sự kiện

> **Trọng tâm bài học:** Đồng bộ HUD từ trạng thái gameplay đã được xác nhận, đồng thời tách thông báo một lần khỏi phép dựng lại giao diện. **Nguyên tắc cốt lõi:** Gameplay là chủ sở hữu duy nhất của điểm và tài nguyên; UI phải kiểm tra danh tính, thứ tự và vòng đời trước khi chiếu giá trị tuyệt đối, không dùng text hoặc toast để quyết định kết quả.

## Mục tiêu học tập

- Phân biệt yêu cầu của người chơi, sự kiện đã xác nhận, ảnh chụp trạng thái và thông báo trình bày.
- Chọn chủ sở hữu duy nhất cho điểm, tài nguyên và trạng thái hành động; UI chỉ tạo mô hình đọc.
- Thiết kế bàn giao snapshot–subscription không bỏ sót thay đổi lúc mở màn hình.
- Dùng epoch, revision, sequence và binding token để nhận diện dữ liệu cũ, khoảng trống và callback hết hạn.
- Chiếu giá trị tuyệt đối lên HUD, đồng thời khử lặp thông báo và giới hạn bộ nhớ.
- Kiểm tra mở lại, đổi actor, đổi scene, mất bản tin và listener hỏng bằng dữ kiện tái hiện được.

## 1. Bối cảnh và phạm vi

Trong một trò chơi nhà kính, robot chuẩn bị tưới cây, cây nhận nước rồi robot trở lại tư thế sẵn sàng. HUD cho biết điểm, nước còn lại và giai đoạn hành động. Nếu điểm tăng ngay khi người chơi nhấn nút nhưng hành động bị hủy, giao diện đã kể một chuyện chưa xảy ra. Nếu mở lại HUD làm điểm tăng thêm, giao diện đang tự tạo kết quả gameplay.

Bài này thiết kế hợp đồng giữa dữ liệu đã được gameplay chấp nhận và những gì UI được phép trình bày. Event giúp giảm phụ thuộc trực tiếp, nhưng bản thân tín hiệu không bảo đảm dữ liệu đúng phiên, đúng thứ tự, không lặp hoặc được phát sau commit.

Kiến thức đầu vào: đối tượng, callback, tập hợp, cập nhật trò chơi theo tick và vòng đời màn hình. Mã chính chạy bằng Node.js, không cần thư viện ngoài. Nguyên tắc có thể chuyển sang Godot signals, sự kiện C# hoặc store riêng, nhưng tên API khác nhau không bảo đảm cùng cách vận hành.

## 2. Bốn loại dữ liệu không nên dùng thay cho nhau

### 2.1. Command là lời đề nghị

Một yêu cầu tưới có thể bị từ chối vì robot đang hồi phục, nước đã hết hoặc cây không còn hợp lệ. UI có thể nói “đang chờ” nếu thật sự có yêu cầu đang chờ; không được tự kết luận thành công.

Luồng nên rõ: input tạo command → gameplay kiểm tra → commit state mới → công bố kết quả đã xác nhận → presenter định dạng → renderer hiển thị. Một nút không cần broadcast quyền sửa dữ liệu tới mọi widget. Nó gửi yêu cầu tới service có quyền quyết định.

### 2.2. State trả lời “hiện tại là gì?”

| Field | Ý nghĩa | Miền hợp lệ trong bài |
|---|---|---|
| `score` | Điểm đã xác nhận | Số nguyên an toàn, không âm |
| `water` | Lượng nước hiện có | Số nguyên từ 0 đến 100 |
| `phase` | Giai đoạn hiện tại | `idle`, `preparing`, `recovering` |

Ba field phải thuộc cùng revision. Không ghép điểm mới với nước cũ vì hai callback đến riêng. Một lần tưới tiêu hao nước và cộng điểm phải cung cấp bộ dữ liệu sau cùng, không phải các mảnh có thể bị vẽ xen kẽ.

State dùng để dựng lại HUD khi mở màn hình, đổi ngôn ngữ hoặc tạo lại widget. Nó không phụ thuộc vào việc widget đã quan sát mọi thay đổi trước đó.

### 2.3. Event là sự việc có danh tính và vị trí trong luồng

Trong bài, mỗi commit phát một envelope chứa **state đầy đủ sau commit**, kèm notice tùy chọn. UI không phải phát lại toàn bộ lịch sử để tính điểm.

Đừng đặt tên “đã thay đổi” rồi để listener tự đoán actor, phiên và dữ liệu nào cần đọc. Một signal không payload vẫn có thể hữu ích nếu hợp đồng yêu cầu đọc snapshot nhất quán ngay sau đó, nhưng đó là thiết kế khác với việc payload chính là snapshot bất biến.

### 2.4. Notice là cách kể, không phải phép cộng

Thông báo “Đã ghi 1 điểm; cây đã nhận nước” là phản hồi một lần. Nó có thể bị tắt, gộp hoặc bỏ khỏi queue khi quá tải. Điểm thật vẫn phải đúng.

Cách sai là nhận event rồi cộng 1 lên text nhãn. Callback lặp làm điểm tăng hai lần; widget mở muộn lại thiếu lịch sử. Cách của bài là gán “Điểm: 1” từ `state.score = 1`, còn notice ID quyết định có xếp thông báo hay không.

Người tắt toast hoặc âm báo không được mất đường đọc trạng thái bền quan trọng. Ngược lại, không phát lại cùng announcement cho công nghệ hỗ trợ chỉ vì renderer vẽ nhãn nhiều lần.

## 3. Luồng đọc một chiều và điểm commit

```mermaid
flowchart TD
    A["Input tạo yêu cầu tưới"] --> B["Gameplay kiểm tra"]
    B --> C{"Hợp lệ?"}
    C -- "Không" --> D["Từ chối; không cộng điểm"]
    C -- "Có" --> E["Commit điểm, nước và phase cùng revision"]
    E --> F["Tạo envelope bất biến sau commit"]
    F --> G["Kiểm tra binding và danh tính"]
    G --> H{"Schema và thứ tự đúng?"}
    H -- "Đúng" --> I["Thay state bằng giá trị tuyệt đối"]
    I --> J["Đánh dấu dirty; chờ flush"]
    J --> K["Renderer ghi nhãn và trạng thái nút"]
    I --> L["Ledger kiểm tra notice ID"]
    L --> M["Queue thông báo hữu hạn"]
    H -- "Có gap" --> N["Giữ dữ liệu cuối; đánh dấu cũ"]
    N --> O["Xin baseline; không ăn mừng lại"]
    O --> I
```

Không có mũi tên từ hiệu ứng nhãn quay về để tiêu hao nước. Command do UI tạo ra đi qua đường kiểm tra gameplay riêng.

### 3.1. Ghi xong trước, báo sau

Giả sử điểm 0, nước 3, phase chuẩn bị. Hoàn tất tưới tạo điểm 1, nước 2, phase hồi phục. Chỉ công bố envelope sau khi ba field và revision đã thay đổi cùng nhau.

Phát event trước rồi mới sửa store khiến listener đọc store thấy dữ liệu cũ. Phát từng field riêng khiến UI hiện bộ giá trị chưa từng tồn tại. “Cùng tick” chưa đủ nếu listener có thể chạy giữa các phép ghi.

Widget lỗi không được đảo ngược giao dịch đã commit. Mẫu bắt lỗi từng observer, giữ chẩn đoán có trần và loại listener hỏng, để observer khác tiếp tục nhận. Sản phẩm thật cần báo lỗi và khởi tạo lại presenter; nuốt exception không phải sửa widget. Caller cũng không được retry cả giao dịch chỉ vì observer lỗi.

### 3.2. Chặn command tái nhập

Mẫu cấm command mới ngay trong publication. Nếu cần, xếp nó sang lượt gameplay có thứ tự rõ. Đây là chính sách được chọn, không phải tính chất tự nhiên của observer.

DOM `dispatchEvent()` gọi listener đồng bộ; không nên nghĩ event thủ công luôn chạy frame sau. Với deferred call, job hoặc bus khác, phải kiểm tra đúng hợp đồng của API đó. [MDN: dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent).

## 4. Danh tính, sequence và ảnh chụp trạng thái

### 4.1. Hợp đồng envelope

| Field | Quy tắc của mô hình | Không được suy ra |
|---|---|---|
| `schema` | Luôn là số 1 | Tự đoán schema mới |
| `epoch` | Danh tính lần chạy được coordinator chọn | So chuỗi lớn/nhỏ để đổi phiên |
| `playerId` | Actor được HUD quan sát | Danh tính widget |
| `seq` | Commit liên tiếp từ 0 trong một actor/epoch | Thời gian thực hay thứ tự toàn game |
| `revision` | Bằng seq ở ví dụ một commit–một bản tin | Mọi hệ thống đều gộp hai khái niệm |
| `state` | State đầy đủ sau commit | Delta để cộng lên text cũ |
| `notice` | Null hoặc thông báo có ID | Quyền sửa gameplay |

Baseline khi bind có `notice = null`: “đây là hiện tại”, không phải “toàn bộ lịch sử vừa xảy ra”.

Ở hệ thống lớn hơn, tick, sequence vận chuyển và revision entity thường khác nhau. Một tick có thể có nhiều commit; một packet có thể gói nhiều entity. Khi đó, tách từng trường và quy tắc thay vì giữ điều kiện `revision === seq` của bài.

### 4.2. Epoch là ranh giới

Tải lại màn có thể tạo epoch mới và sequence về 0. Chỉ so revision sẽ chặn phiên mới. Ngược lại, tự đổi epoch theo packet lạ sẽ cho callback scene cũ kéo giao diện về quá khứ.

Coordinator phải bind store hiện tại một cách có chủ đích. Baseline xác định actor/epoch dự kiến; live event không được đổi danh tính đó. ID epoch phải không bị tái sử dụng trong khoảng callback cũ có thể sống. Chuỗi “garden-1” là fixture, không phải bộ sinh ID cho sản phẩm.

Chuyển người được quan sát, tạo lại scene và load save cần policy riêng. Cùng playerId không có nghĩa là cùng đời actor, cùng phiên hoặc cùng binding UI.

### 4.3. Snapshot phải ổn định sau khi phát

Không phát tham chiếu tới object còn bị sửa. Mẫu kiểm tra schema, sao chép primitive đã biết rồi freeze envelope, state và notice. Cấu trúc nhỏ, cố định nên không cần clone tổng quát.

Nếu DTO phức tạp hơn, chọn rõ kiểu được phép. `structuredClone()` sao chép sâu theo thuật toán riêng, không biến mọi scene node hay object chưa kiểm tra thành message hợp lệ. Không đưa widget/component sống vào payload gameplay. [MDN: structuredClone](https://developer.mozilla.org/en-US/docs/Web/API/Window/structuredClone).

Miền số của bài là số nguyên an toàn. Từ chối số âm, số lẻ, NaN, tài nguyên quá 100 và field lạ. Sequence tới giới hạn phải chuyển epoch có chủ đích, không reset trong cùng epoch. Sản phẩm đa ngôn ngữ nên truyền message key với tham số được định kiểu, thay vì câu notice đã format như fixture.

## 5. Bàn giao snapshot–subscription không có khe hở

### 5.1. Đổi thứ tự hai lời gọi chưa tạo tính nguyên tử

Đọc snapshot rồi subscribe có thể bỏ event chen giữa. Subscribe rồi đọc cũng có thể để snapshot cũ đè một event mới đến trước. Chỉ đổi thứ tự không tự giải quyết được handoff.

Mẫu dùng `open(listener)`: trong cùng owner turn đồng bộ, không tái nhập, nó lấy baseline và đăng ký listener, rồi caller cài baseline trước lượt gameplay tiếp theo. Không có command chen giữa. Đó là điều kiện làm ví dụ an toàn.

Không gán bảo đảm này cho source chạy thread khác, socket hoặc promise. Với async source cần giao thức riêng, chẳng hạn:

1. Đăng ký với binding token.
2. Source chọn watermark W và snapshot tại W.
3. Buffer hữu hạn các live event trong khi chờ.
4. Cài W, bỏ event không mới hơn W, phát dãy liên tiếp sau W.
5. Buffer tràn, epoch đổi hoặc không thể nối dãy: hủy handoff và xin baseline mới.
6. Callback handoff đã hủy không được thay màn hình hiện tại.

Giao thức async đó không được cài trong code đồng bộ phía dưới. Không đổi `open` thành async mà giữ nguyên kết luận kiểm thử.

### 5.2. Baseline phục hồi state, không phục hồi mọi lời chúc mừng

Đang ở 20 mà nhận 22 thiếu 21, mẫu đánh dấu stale rồi xin snapshot. Baseline mới sửa điểm/nước; không đoán notice 21 hoặc ăn mừng mọi điểm tích lũy.

Thông báo bắt buộc phải được đọc cần dữ liệu bền có trạng thái đã đọc hoặc log có cursor/ack thích hợp. Queue toast cho phép drop không phù hợp với nghĩa vụ đó.

### 5.3. Hủy subscription và vô hiệu hóa callback cũ là hai việc

Giấu widget mà giữ listener gây cập nhật ngầm, giữ reference cũ và thông báo lặp. Mẫu trả `release()` idempotent; bind mới luôn release cũ.

Nhưng callback có thể đã nằm trong queue trước lúc hủy. Mỗi binding vì vậy có token tăng lên; closure kiểm tra token trước khi tiếp nhận. Nó loại callback đời trước ngay cả khi actor/epoch vẫn giống nhau.

API thật có quy tắc gỡ listener riêng. Với DOM cần đúng function reference và các điều kiện matching, hoặc dùng AbortSignal để gắn vòng đời. [MDN: removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener).

## 6. Máy trạng thái của presenter

| Trạng thái | Nghĩa | Tương tác phụ thuộc state |
|---|---|---|
| `closed` | Chưa bind actor; không giữ số actor cũ trên màn hình | Không gửi từ HUD này |
| `ready` | Baseline hoặc dãy liên tiếp hợp lệ | Có thể đề nghị nếu state cho phép; gameplay vẫn kiểm tra |
| `stale` | Có gap; giữ số cuối kèm báo cũ | Mẫu tắt nút phụ thuộc dữ liệu mới |
| `fault` | Payload/schema hoặc baseline vi phạm | Resync từ nguồn hiện tại hoặc bind lại |

Với live envelope đã kiểm tra toàn bộ:

- Khác actor/epoch: bỏ qua, không tự chuyển phiên.
- Cùng cursor hiện tại nhưng state khác: fault, không nhận nội dung mâu thuẫn.
- Sequence cũ hơn hoặc bằng cursor: không áp dụng lần nữa.
- Đã stale/fault: chờ baseline thay vì nối mù dữ liệu live.
- Đúng cursor + 1: thay state tuyệt đối.
- Nhảy qua sequence: stale, giữ state/cursor cũ và không phát notice gói nhảy.

Bài chọn phát hiện gap dù payload là state đầy đủ. Một kênh chỉ cần giá trị mới nhất có thể chấp nhận snapshot đầy đủ revision lớn hơn, nhưng phải thừa nhận notice trung gian mất và không dùng quy tắc ấy cho delta. Chính sách phải khớp nghĩa kênh.

Bất biến: dữ liệu bị từ chối không sửa state/cursor đã nhận. Status có thể đổi và nút bị tắt, nhưng không nhận nửa payload. Mẫu chỉ lưu state hiện tại để phát hiện cùng revision hiện tại khác nội dung, không giữ hash của mọi revision rất cũ. Producer vẫn phải bảo đảm một revision chỉ có một nội dung; đây không phải cơ chế chống bên gửi độc hại.

## 7. Projection bền và notice một lần đi hai đường

### 7.1. Projection có thể tính lại

Presenter tạo nhãn điểm/nước/phase và `canWater`. Nút bật khi status ready, phase idle và nước > 0. Nếu stale, giữ số cuối cùng kèm dấu cũ nhưng nút tắt theo policy mẫu.

Nút bật không phải khóa bảo đảm hành động thành công: state có thể thay đổi trước lúc command được xử lý. Gameplay luôn kiểm tra lại. Không đọc text nhãn để lấy điểm: text có thể được dịch/format; dữ liệu miền vẫn là số.

### 7.2. Dirty flag không có nghĩa bỏ mọi event trừ cái cuối

Nhiều commit có thể tới trong một frame. Presenter nhận từng commit để kiểm sequence/notice; renderer chỉ cần vẽ state cuối. Mẫu dùng dirty flag và `flush()`.

Nếu 40 hành động hoàn tất trước flush, điểm 40 chỉ cần một cập nhật view. Nhưng notice cần policy riêng: không được coi một xác nhận quan trọng giống một frame repaint. `writes` trong code chỉ đếm lần flush state dirty, không đo CPU, canvas rebuild hoặc GPU. `flush` vẫn tạo DTO, chưa phải renderer tối ưu đầy đủ.

### 7.3. Dedup hữu hạn không phải exactly-once

Cursor chặn cùng packet. Ledger tối đa 32 notice ID chặn notice lặp ở commit mới hơn; queue tối đa 8 bỏ cái cũ nhất khi đầy và đếm drop. Đây là giới hạn học tập, không phải thông số khuyến nghị chung.

- Queue tràn không làm score sai.
- Bind/resync baseline không tạo notice.
- Producer phải dùng ID ổn định, không tái sử dụng cho hành động khác trong epoch.
- Ledger hữu hạn không bảo vệ ID sai được dùng lại sau khi bị loại.
- RAM ledger không sống qua process restart.
- Nhận vào queue không chứng minh người chơi đã nhìn/nghe.
- Close/resync bỏ notice chờ theo policy mẫu; không ngầm giữ “món nợ ăn mừng”.

Nếu cần xác nhận quan trọng bền, xây ack/retry/lưu trữ ở tầng phù hợp, không tăng queue vô hạn.

## 8. Sản phẩm mẫu: HUD nhà kính đồng bộ đầu-cuối

Actor `helper`, epoch `garden-1`, bắt đầu score 0, water 3, idle; dung lượng bình 100. Mỗi complete hợp lệ cộng 1 điểm, trừ 1 nước, chuyển recovering. Prepare chỉ đổi phase. Complete khi không preparing không có hiệu lực.

| Mốc kịch bản | Gameplay | Cursor | HUD |
|---|---|---|---|
| Ban đầu | Idle, 0 điểm, 3 nước | 0 | Điểm 0, có thể đề nghị tưới |
| Tick 2 | Prepare | 1 | Điểm 0, chuẩn bị |
| Tick 3 | Prepare lặp | Vẫn 1 | Không notice |
| Tick 4 | Complete được xác nhận | 2 | Điểm 1, nước 2, một notice |
| Tick 5 | Recover | 3 | Điểm 1, sẵn sàng |
| Tick 6–7 | Không đổi state | Vẫn 3 | Không notice mới |
| Mở lại HUD | Baseline 3 | 3 | Điểm 1 ngay, không ăn mừng lại |

Tick là nhãn kịch bản, không phải giây. Notice đầu là `garden-1:helper:1`; số cuối là thứ tự hành động hoàn tất, không phải seq commit. Không tách ID để suy cursor.

Sản phẩm hoàn chỉnh là cặp `GardenStore`–`HudProjector` cùng bộ kiểm tra chạy được ở mục 9. Khi chạy đúng fixture, đầu ra có cursor 3, “Điểm: 1”, nút tưới sẵn sàng và không có toast khi mở lại; bài kiểm tra burst riêng cho điểm 40, giữ 8 thông báo và đếm 32 thông báo bị bỏ. Hai kịch bản độc lập, không cộng các con số lại. Mẫu được chấp nhận khi cả state, cursor, trạng thái nút và số notice đều đúng, không chỉ khi text điểm trông hợp lý.

Các lựa chọn cần giải thích được:

1. **State tuyệt đối:** mở HUD muộn vẫn đúng, không cần lịch sử delta.
2. **Commit nhóm field:** không có điểm mới đi cùng nước cũ.
3. **No-op không tạo revision:** prepare lặp không được hiểu là hành động mới; log command từ chối có thể đi kênh debug khác.
4. **Resync ngoài listener:** giữ publication đơn giản, không mở handoff hoặc command tái nhập.
5. **Coordinator làm chủ binding:** live packet không tự đổi actor.
6. **Queue hữu hạn:** biết chính xác notice bị bỏ, còn trạng thái quan trọng vẫn đọc từ snapshot.

Nhánh sai bắt buộc thử: khoảng trống sequence, packet sai schema, cùng revision khác state, baseline lùi, epoch lạ, callback đã release, listener ném lỗi và burst notice quá trần. Trong mỗi nhánh, ghi cả state/cursor sau cùng lẫn status, đừng chỉ kiểm tra có exception hay không.

## 9. Ví dụ tự chứa chạy bằng Node.js

Chương trình kiểm tra giao thức DTO trong một process JavaScript đồng bộ. Nó không có engine, DOM, socket, lưu đĩa hoặc kết xuất. `manualSource` cố tình cho đổi thứ tự để tái hiện lỗi. Chép block vào tệp JavaScript thử nghiệm của bạn, dùng Node.js hỗ trợ private fields và `Object.hasOwn`.

Validator nhận plain DTO do bộ giải mã tin cậy tạo ra, không phải hàng rào bảo mật cho object có proxy/getter độc hại. Nguồn thật cần validation/authentication và owner-thread handoff tương ứng.

```javascript
"use strict";
const assert = require("node:assert/strict");
let checks = 0;
function ok(value, message) { checks++; assert.ok(value, message); }
function eq(actual, expected, message) {
  checks++; assert.deepEqual(actual, expected, message);
}
function throws(fn) { checks++; assert.throws(fn); }
const plain = x => x !== null && typeof x === "object" &&
  Object.getPrototypeOf(x) === Object.prototype;
const id = x => typeof x === "string" &&
  /^[a-zA-Z0-9:_-]{1,96}$/.test(x);
const natural = x => Number.isSafeInteger(x) && x >= 0;
const phaseNames = Object.freeze({
  idle: "Sẵn sàng", preparing: "Đang chuẩn bị", recovering: "Đang hồi phục"
});
function validState(s) {
  return plain(s) && natural(s.score) && natural(s.water) &&
    s.water <= 100 && Object.hasOwn(phaseNames, s.phase) &&
    Object.keys(s).sort().join(",") === "phase,score,water";
}
function validNotice(n) {
  return n === null || (plain(n) && id(n.id) &&
    n.kind === "score-confirmed" && typeof n.text === "string" &&
    n.text.length > 0 && n.text.length <= 160 &&
    Object.keys(n).sort().join(",") === "id,kind,text");
}
function validEnvelope(e) {
  return plain(e) && e.schema === 1 && id(e.epoch) && id(e.playerId) &&
    natural(e.seq) && e.revision === e.seq &&
    validState(e.state) && validNotice(e.notice) &&
    Object.keys(e).sort().join(",") ===
      "epoch,notice,playerId,revision,schema,seq,state";
}
function freezeState(s) {
  return Object.freeze({ score: s.score, water: s.water, phase: s.phase });
}
function envelope(epoch, playerId, seq, state, notice = null) {
  const e = { schema: 1, epoch, playerId, seq, revision: seq,
    state: { ...state }, notice: notice === null ? null : { ...notice } };
  if (!validEnvelope(e)) throw Error("invalid-envelope");
  e.state = freezeState(e.state);
  if (e.notice) Object.freeze(e.notice);
  return Object.freeze(e);
}
const stateKey = s => JSON.stringify([s.score, s.water, s.phase]);

class GardenStore {
  #epoch; #playerId; #seq = 0; #action = 0; #state;
  #listeners = new Set(); #publishing = false; #errors = [];
  constructor(epoch = "garden-1", playerId = "helper", water = 3) {
    if (!id(epoch) || !id(playerId) ||
        !Number.isSafeInteger(water) || water < 0 || water > 100)
      throw Error("invalid-store");
    this.#epoch = epoch; this.#playerId = playerId;
    this.#state = freezeState({ score: 0, water, phase: "idle" });
  }
  read() {
    return envelope(this.#epoch, this.#playerId, this.#seq, this.#state);
  }
  open(listener) {
    if (this.#publishing || typeof listener !== "function" ||
        this.#listeners.size >= 64) throw Error("cannot-open");
    // Synchronous, non-reentrant registration + baseline in one owner turn.
    const snapshot = this.read();
    this.#listeners.add(listener);
    let closed = false;
    return {
      snapshot,
      release: () => {
        if (!closed) this.#listeners.delete(listener);
        closed = true;
      }
    };
  }
  #writable() {
    if (this.#publishing) throw Error("reentrant-command");
    if (this.#seq === Number.MAX_SAFE_INTEGER)
      throw Error("epoch-rotation-required");
  }
  #commit(next, notice = null) {
    const e = envelope(this.#epoch, this.#playerId, this.#seq + 1,
      next, notice);
    // The accepted state exists BEFORE any observer is called.
    this.#state = e.state; this.#seq = e.seq;
    this.#publishing = true;
    try {
      for (const listener of [...this.#listeners]) {
        if (!this.#listeners.has(listener)) continue;
        try { listener(e); }
        catch (error) {
          this.#listeners.delete(listener);
          this.#errors.push(String(error.message || error));
          if (this.#errors.length > 16) this.#errors.shift();
        }
      }
    } finally { this.#publishing = false; }
    return e;
  }
  prepare() {
    this.#writable();
    if (this.#state.phase !== "idle" || this.#state.water === 0) return null;
    return this.#commit({ ...this.#state, phase: "preparing" });
  }
  complete() {
    this.#writable();
    if (this.#state.phase !== "preparing") return null;
    const action = this.#action + 1;
    const next = { score: this.#state.score + 1,
      water: this.#state.water - 1, phase: "recovering" };
    const notice = { id: this.#epoch + ":" + this.#playerId + ":" + action,
      kind: "score-confirmed",
      text: "Đã ghi 1 điểm; cây đã nhận nước." };
    // Both counters and phase are one logical commit.
    const e = this.#commit(next, notice);
    this.#action = action;
    return e;
  }
  recover() {
    this.#writable();
    if (this.#state.phase !== "recovering") return null;
    return this.#commit({ ...this.#state, phase: "idle" });
  }
  diagnostics() {
    return { listeners: this.#listeners.size, observerErrors: [...this.#errors] };
  }
}

class NoticeLedger {
  #seen = new Set(); #fifo = [];
  offer(key) {
    if (this.#seen.has(key)) return false;
    this.#seen.add(key); this.#fifo.push(key);
    if (this.#fifo.length > 32) this.#seen.delete(this.#fifo.shift());
    return true;
  }
  clear() { this.#seen.clear(); this.#fifo = []; }
  get size() { return this.#seen.size; }
}

class HudProjector {
  #source = null; #release = null; #token = 0; #expected = null;
  #last = -1; #state = null; #status = "closed"; #reason = "closed";
  #dirty = true; #ledger = new NoticeLedger(); #toasts = [];
  #dropped = 0; #writes = 0;
  #fail(reason, status = "fault") {
    this.#status = status; this.#reason = reason;
    this.#toasts = []; this.#dirty = true;
  }
  #baseline(s) {
    if (!validEnvelope(s) || s.notice !== null)
      throw Error("invalid-baseline");
    if (s.epoch !== this.#expected.epoch ||
        s.playerId !== this.#expected.playerId ||
        s.seq < this.#last) throw Error("baseline-conflict");
    this.#last = s.seq; this.#state = freezeState(s.state);
    this.#status = "ready"; this.#reason = "baseline";
    this.#toasts = []; this.#dirty = true;
    // A baseline is current state, never a command to replay old celebrations.
  }
  bind(source) {
    const previous = this.#expected;
    this.close();
    const token = this.#token;
    let channel;
    try {
      channel = source.open(e => {
        if (token === this.#token) this.receive(e);
      });
      const s = channel.snapshot;
      if (!validEnvelope(s) || s.notice !== null)
        throw Error("invalid-baseline");
      this.#expected = { epoch: s.epoch, playerId: s.playerId };
      if (!previous || previous.epoch !== s.epoch ||
          previous.playerId !== s.playerId) this.#ledger.clear();
      this.#source = source; this.#release = channel.release;
      this.#baseline(s);
      return "bound";
    } catch (error) {
      if (channel && typeof channel.release === "function") channel.release();
      this.#source = null; this.#release = null;
      this.#fail("bind-failed");
      throw error;
    }
  }
  close() {
    this.#token++;
    if (this.#release) this.#release();
    this.#release = null; this.#source = null;
    this.#last = -1; this.#state = null;
    this.#status = "closed"; this.#reason = "closed";
    this.#toasts = []; this.#dirty = true;
  }
  receive(e) {
    if (!this.#source) return "closed";
    if (!validEnvelope(e)) {
      this.#fail("invalid-envelope"); return "invalid";
    }
    if (e.epoch !== this.#expected.epoch ||
        e.playerId !== this.#expected.playerId) return "foreign";
    if (e.seq === this.#last && stateKey(e.state) !== stateKey(this.#state)) {
      this.#fail("conflicting-revision"); return "conflict";
    }
    if (e.seq <= this.#last) return "old";
    if (this.#status !== "ready") return "needs-resync";
    if (e.seq !== this.#last + 1) {
      this.#fail("sequence-gap", "stale"); return "gap";
    }
    this.#state = freezeState(e.state); this.#last = e.seq;
    this.#dirty = true; this.#reason = "live";
    if (e.notice && this.#ledger.offer(e.notice.id)) {
      this.#toasts.push(Object.freeze({ ...e.notice }));
      if (this.#toasts.length > 8) {
        this.#toasts.shift(); this.#dropped++;
      }
    }
    return "applied";
  }
  resync() {
    if (!this.#source) return "closed";
    try { this.#baseline(this.#source.read()); return "resynced"; }
    catch (error) { this.#fail("resync-failed"); return "failed"; }
  }
  flush() {
    // This is a DTO for a renderer, not actual DOM/engine rendering.
    if (this.#dirty) { this.#writes++; this.#dirty = false; }
    const view = this.#state === null ? null : Object.freeze({
      scoreText: "Điểm: " + this.#state.score,
      waterText: "Nước: " + this.#state.water + "/100",
      phaseText: phaseNames[this.#state.phase],
      canWater: this.#status === "ready" &&
        this.#state.phase === "idle" && this.#state.water > 0
    });
    const notifications = Object.freeze(this.#toasts.splice(0));
    return Object.freeze({ status: this.#status, reason: this.#reason,
      seq: this.#last, view, notifications,
      droppedNotices: this.#dropped });
  }
  diagnostics() {
    return { seq: this.#last, status: this.#status,
      writes: this.#writes, ledgerSize: this.#ledger.size,
      queuedNotices: this.#toasts.length, droppedNotices: this.#dropped };
  }
}

// ---- Greenhouse fixture: model ticks are labels, not wall-clock time. ----
const garden = new GardenStore();
const hud = new HudProjector();
hud.bind(garden);
eq(hud.flush().view.scoreText, "Điểm: 0");
const tick2 = garden.prepare();
eq(hud.flush().view.phaseText, "Đang chuẩn bị");
eq(garden.prepare(), null); // Tick 3: no second commit.
eq(hud.flush().view.scoreText, "Điểm: 0");
const tick4 = garden.complete();
eq(tick4.notice.id, "garden-1:helper:1");
let shown = hud.flush();
eq([shown.view.scoreText, shown.view.waterText, shown.notifications.length],
  ["Điểm: 1", "Nước: 2/100", 1]);
eq(hud.receive(tick4), "old");
eq(hud.flush().notifications.length, 0);
garden.recover(); // Tick 5; ticks 6-7 have no state change.
const ready = hud.flush();
eq([ready.view.scoreText, ready.view.canWater], ["Điểm: 1", true]);
hud.close(); hud.bind(garden);
const reopened = hud.flush();
eq([reopened.view.scoreText, reopened.notifications.length], ["Điểm: 1", 0]);
const baseline = garden.read();
throws(() => { baseline.state.score = 999; });
eq(garden.read().state.score, 1);
eq(garden.diagnostics().listeners, 1);

// Build a small source whose queued deliveries can be reordered for testing.
function manualSource(initial) {
  let latest = initial, callback = null, captured = null;
  return {
    open(fn) {
      callback = fn; captured = fn;
      return { snapshot: latest, release() { callback = null; } };
    },
    read() { return latest; },
    setLatest(e) {
      latest = envelope(e.epoch, e.playerId, e.seq, e.state);
    },
    emit(e) { if (callback) callback(e); },
    late(e) { if (captured) captured(e); }
  };
}
const model = new GardenStore("gap", "helper", 10);
const s0 = model.read(), s1 = model.prepare(), s2 = model.complete();
const s3 = model.recover();
const bus = manualSource(s0), gapHud = new HudProjector();
gapHud.bind(bus); gapHud.flush();
bus.setLatest(s3); bus.emit(s2); // Missing s1.
let gapView = gapHud.flush();
eq([gapView.status, gapView.seq, gapView.view.scoreText,
    gapView.view.canWater, gapView.notifications.length],
  ["stale", 0, "Điểm: 0", false, 0]);
eq(gapHud.receive(s1), "needs-resync");
eq(gapHud.resync(), "resynced");
eq([gapHud.flush().seq, gapHud.flush().notifications.length], [3, 0]);
eq(gapHud.receive(s2), "old");
const foreign = envelope("another-epoch", "helper", 4,
  { score: 99, water: 4, phase: "idle" });
eq(gapHud.receive(foreign), "foreign");
eq(gapHud.flush().view.scoreText, "Điểm: 1");
const malformed = { ...s3, seq: 4, revision: 4,
  state: { score: -1, water: 3, phase: "idle" } };
eq(gapHud.receive(malformed), "invalid");
eq(gapHud.flush().view.scoreText, "Điểm: 1");
eq(gapHud.resync(), "resynced");
const conflict = envelope("gap", "helper", 3,
  { score: 999, water: 9, phase: "idle" });
eq(gapHud.receive(conflict), "conflict");
eq(gapHud.flush().view.scoreText, "Điểm: 1");
eq(gapHud.resync(), "resynced");

// Old queued callbacks cannot cross a bind boundary, even with same identity.
const oldBus = manualSource(s0), currentBus = manualSource(s0);
const bound = new HudProjector();
bound.bind(oldBus); bound.bind(currentBus); bound.flush();
oldBus.late(s1);
eq(bound.flush().seq, 0);
currentBus.emit(s1);
eq(bound.flush().seq, 1);

// New authoritative epoch may start at zero; random packets cannot switch it.
const newRun = new GardenStore("garden-2", "helper", 3);
hud.bind(newRun);
eq([hud.flush().seq, hud.flush().view.scoreText], [0, "Điểm: 0"]);
eq(hud.receive(tick4), "foreign");

// A consumer failure does not undo an already accepted gameplay transaction.
const isolated = new GardenStore("isolation", "helper", 3);
let observed = 0;
isolated.open(() => { throw Error("broken-widget"); });
isolated.open(() => { observed++; });
isolated.open(() => { isolated.complete(); }); // Reentrant command rejected.
isolated.prepare();
eq([isolated.read().state.phase, observed,
  isolated.diagnostics().observerErrors.length], ["preparing", 1, 2]);
isolated.complete();
eq([isolated.read().state.score, observed,
  isolated.diagnostics().listeners], [1, 2, 1]);

// Coalesce persistent view writes, but keep bounded one-shot notifications.
const flood = new GardenStore("flood", "helper", 100);
const floodHud = new HudProjector(); floodHud.bind(flood); floodHud.flush();
for (let n = 0; n < 40; n++) {
  flood.prepare(); flood.complete(); flood.recover();
}
eq(floodHud.diagnostics().writes, 1);
eq(floodHud.diagnostics().queuedNotices, 8);
eq(floodHud.diagnostics().ledgerSize, 32);
const floodView = floodHud.flush();
eq([floodView.view.scoreText, floodView.notifications.length,
    floodView.droppedNotices, floodHud.diagnostics().writes],
  ["Điểm: 40", 8, 32, 2]);
eq(floodHud.flush().notifications.length, 0);

// The same notice ID at a NEW accepted seq affects state but not two toasts.
const noticeBase = envelope("notice", "helper", 0,
  { score: 0, water: 3, phase: "idle" });
const noticeSource = manualSource(noticeBase);
const noticeHud = new HudProjector(); noticeHud.bind(noticeSource);
const n = { id: "notice:helper:1", kind: "score-confirmed", text: "Đã xác nhận." };
noticeSource.emit(envelope("notice", "helper", 1,
  { score: 1, water: 2, phase: "idle" }, n));
eq(noticeHud.flush().notifications.length, 1);
noticeSource.emit(envelope("notice", "helper", 2,
  { score: 2, water: 1, phase: "idle" }, n));
const sameNotice = noticeHud.flush();
eq([sameNotice.view.scoreText, sameNotice.notifications.length], ["Điểm: 2", 0]);

// Repeat independent runs and duplicate every accepted event.
for (let run = 0; run < 8; run++) {
  const store = new GardenStore("run-" + run, "helper", 100);
  const ui = new HudProjector(); ui.bind(store); ui.flush();
  for (let action = 1; action <= 100; action++) {
    const prep = store.prepare();
    ok(prep !== null);
    eq(ui.flush().view.scoreText, "Điểm: " + (action - 1));
    const done = store.complete();
    eq(ui.flush().notifications.length, 1);
    eq(ui.receive(done), "old");
    eq(ui.flush().notifications.length, 0);
    store.recover();
    const frame = ui.flush();
    eq(frame.view.scoreText, "Điểm: " + action);
    eq(frame.view.canWater, action < 100);
    eq(frame.seq, action * 3);
  }
  eq(store.prepare(), null);
  for (let cycle = 0; cycle < 10; cycle++) {
    ui.close(); ui.bind(store);
    eq(ui.flush().view.scoreText, "Điểm: 100");
    eq(ui.flush().notifications.length, 0);
    eq(store.diagnostics().listeners, 1);
  }
  ui.close();
  eq(store.diagnostics().listeners, 0);
}

// Reject malformed values before mutating state/cursor.
const invalidBase = envelope("bad", "helper", 0,
  { score: 0, water: 3, phase: "idle" });
for (const mutate of [
  e => { e.schema = 2; },
  e => { e.seq = 0.5; e.revision = 0.5; },
  e => { e.revision = 2; },
  e => { e.state.score = NaN; },
  e => { e.state.water = 101; },
  e => { e.state.phase = "unknown"; },
  e => { e.state.extra = 1; },
  e => { e.notice = { id: "x", text: "x", kind: "unknown" }; },
  e => { e.epoch = ""; }
]) {
  const source = manualSource(invalidBase);
  const ui = new HudProjector(); ui.bind(source); ui.flush();
  const e = { ...invalidBase, seq: 1, revision: 1,
    state: { score: 1, water: 2, phase: "idle" }, notice: null };
  mutate(e);
  eq(ui.receive(e), "invalid");
  const frame = ui.flush();
  eq([frame.seq, frame.view.scoreText, frame.view.canWater],
    [0, "Điểm: 0", false]);
  eq(ui.resync(), "resynced");
}
console.log(JSON.stringify({
  checks,
  greenhouse: { seq: ready.seq, score: ready.view.scoreText,
    canWater: ready.view.canWater, reopenedToasts: reopened.notifications.length },
  flood: { score: floodView.view.scoreText, retainedToasts: 8,
    droppedToasts: floodView.droppedNotices },
  verdict: "PASS"
}, null, 2));
```

Kết quả tham chiếu của đúng block trên:

```json
{
  "checks": 6722,
  "greenhouse": {
    "seq": 3,
    "score": "Điểm: 1",
    "canWater": true,
    "reopenedToasts": 0
  },
  "flood": {
    "score": "Điểm: 40",
    "retainedToasts": 8,
    "droppedToasts": 32
  },
  "verdict": "PASS"
}
```

“Checks” đếm số lần gọi assertion, không phải số scenario độc lập, benchmark hay chứng nhận engine. Không dùng số check lớn để bỏ qua điều kiện đầu vào và giới hạn mô hình.

## 10. Đọc chương trình theo các ranh giới trách nhiệm

### 10.1. Store bảo vệ giao dịch, không điều khiển widget

`GardenStore` có state riêng. Các hàm prepare/complete/recover là mô hình hành động tối thiểu. Nó không biết Label nào đang hiện hoặc người chơi đã xem notice chưa.

Complete chỉ hợp lệ khi preparing. Gọi complete lặp ngay khi recovering trả null nên không cộng điểm hai lần. Đây là bảo vệ bằng state machine nhỏ, **không phải bộ xử lý command có action ID bền**. Nếu complete cũ đến sau lúc hành động mới đã preparing, cần action generation/ID ở gameplay. Ví dụ chưa triển khai giao thức đó; ledger UI không thay thế được.

Commit tạo envelope hợp lệ trước, nhận state rồi mới gọi observer. Lỗi listener không biến giao dịch thành chưa xảy ra. Dữ liệu đọc từ store ngay trong listener là state đã chấp nhận, không phải trạng thái trước đó.

### 10.2. Baseline và live event có ngữ nghĩa khác nhau

`#baseline` không nhận notice, không đổi actor/epoch dự kiến và không cho cursor lùi trong cùng binding. Nó xóa thông báo đang chờ, chiếu state hiện tại, đưa presenter về ready.

Bind đóng binding trước rồi đặt cursor -1, vì vậy có thể cài baseline cho lần mở lại hoặc epoch mới. Resync giữ binding hiện tại, nên baseline lùi là lỗi. Cùng là đọc snapshot nhưng hai mục đích có điều kiện khác nhau.

`bind` giữ ledger khi danh tính actor/epoch không đổi và xóa khi đổi danh tính. Baseline vốn đã im lặng nên mở lại không cần phát notice cũ ngay cả khi ledger không còn lịch sử. Không coi việc ledger tồn tại là nguyên nhân duy nhất ngăn mở lại ăn mừng.

### 10.3. Dữ liệu miền khác dedup trình bày

Test cùng notice ID ở sequence mới làm score đổi nhưng không thêm toast. Điều đó cố tình cho thấy không được bỏ cả commit mới chỉ vì phần kể chuyện trùng.

Nếu producer ghi score hai lần, UI chặn thông báo không làm gameplay đúng. Sửa action identity/transaction ở nguồn. UI tự gửi một command trừ điểm để “sửa” có thể làm mất điểm hợp lệ và khiến trò chơi phụ thuộc HUD có mở hay không.

### 10.4. Status đồng bộ phải tới renderer

`flush()` trả status cùng view. Adapter thật phải diễn đạt stale/fault, không chỉ vẽ số cuối trông như đang mới. `canWater` cũng phụ thuộc ready.

DTO không tự tạo dấu stale, trạng thái disabled, layout, focus hay kênh đọc không thị giác. Các assertion chứng minh logic trả về, chưa chứng minh widget engine đã bật/tắt đúng hoặc người chơi hiểu thông báo.

## 11. Chuyển thiết kế sang engine và API thật

### 11.1. Signals của Godot

Một service miền phát sau commit; presenter nghe và đọc dữ liệu giá trị ổn định. Tránh để từng Label tìm Player bằng đường dẫn scene rồi tự ghép nhiều nguồn dữ liệu.

Godot 4.5 mô tả `Signal.connect()`, `disconnect()` và `is_connected()`. Adapter cần giữ đúng Callable và vòng đời đăng ký; signal không thay thế baseline cho listener mở muộn. [Godot 4.5: Signal](https://docs.godotengine.org/en/4.5/classes/class_signal.html).

Nếu dùng deferred calls hoặc tác vụ ngoài node, vẫn cần generation/token để loại phần việc cũ. Singleton, queue hoặc tác vụ async có thể giữ payload đúng cú pháp nhưng sai đời màn hình. Bài không có mã GDScript; cần chuyển DTO và kiểm thử handoff đúng theo owner thread của dự án.

### 11.2. Store và observer thư viện

Một thư viện có thể cho đọc state và đăng ký nhận thay đổi mà không gửi event ban đầu hoặc không hứa từng delta. Redux, chẳng hạn, tách `getState()`, `dispatch()`, `subscribe()`. Bài dùng nguyên tắc phân tách đọc/ghi nhưng không triển khai Redux và không gán emitter mẫu cho API đó. [Redux: Store](https://redux.js.org/api/store).

Viết test adapter cho thời điểm callback được gọi, subscribe trùng, unsubscribe trong callback, dữ liệu có bị sửa tiếp không và cách xử lý lỗi listener. Tên “store”, “signal”, “event” chưa trả lời những câu này.

### 11.3. Tạm dừng, giấu màn hình và chặn input

Ba việc khác nhau:

- Dừng mô phỏng không nhất thiết dừng UI hoặc callback tải tài nguyên.
- Giấu HUD có thể unsubscribe hoặc chỉ ngừng render; mỗi cách có nghĩa notice/chi phí khác.
- Menu giành input không có nghĩa state gameplay ngừng thay đổi.

Nếu unsubscribe lúc ẩn, mở lại phải bind baseline. Mặc định không phát lại các notice quá khứ. Nếu vẫn nghe khi ẩn, queue phải có trần, thời hạn và policy gộp; không chào người chơi bằng hàng trăm toast cũ.

### 11.4. Async và mạng không phải phần nối thêm miễn phí

Adapter mạng cần kiểm schema sau decode, actor/epoch đã được chọn, watermark, khoảng trống và điều kiện resync. Snapshot async có thể đến sau live event; ghép theo cursor thay vì thứ tự callback tình cờ.

**Event-driven UI không đồng nghĩa event sourcing.** Event sourcing lấy lịch sử event lưu bền làm nguồn dựng state, kèm chi phí lưu trữ, schema và projection. HUD nhận state sau commit không tự biến cả game thành kiến trúc đó. Chỉ áp dụng khi lợi ích phù hợp, không vì đã có event bus. [Microsoft: Event Sourcing pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing).

Mẫu không có xác thực nguồn, phân quyền, retry command bền hoặc crash recovery. Bộ lọc sequence trên HUD không thay thế các cơ chế gameplay/network có quyền quyết định.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách sửa/thử cụ thể |
|---|---|---|
| Điểm tăng lúc chuẩn bị rồi sai khi hủy | Command hoặc animation start bị coi là success | Đọc confirmed state; prepare mà không complete phải giữ điểm |
| Packet lặp làm điểm tăng hai lần | Cộng delta vào text nhãn | Gán giá trị tuyệt đối; phát lại cùng envelope |
| HUD mở lại hiện 0 tới lần đổi tiếp | Chỉ subscribe, không baseline | Mở HUD sau khi có điểm và kiểm tra ngay |
| Snapshot đến muộn làm số lùi | Handoff async thiếu watermark | Buffer hữu hạn và cài snapshot đúng cursor |
| Điểm mới đi cùng nước cũ | Publish từng field | Commit nhóm field và vẽ cùng revision |
| Đổi scene rồi HUD hiện dữ liệu cũ | Callback đã xếp hàng vượt qua unsubscribe | Kiểm token; gọi callback cũ sau bind mới |
| Phiên cũ seq cao chặn phiên mới seq 0 | So revision không có epoch | Coordinator bind phiên mới; không so giữa epoch |
| Packet lạ tự đổi actor đang xem | Live event được xem là lệnh bind | Chỉ coordinator thay actor/epoch |
| Widget lỗi làm caller retry complete | Gộp observer failure với commit failure | Cô lập observer, kiểm state đã commit, khôi phục widget riêng |
| Một click tạo commit đệ quy | Listener gửi command tái nhập | Chặn hoặc xếp sang lượt gameplay rõ |
| Toast lặp dù điểm đúng | Producer đổi ID cho cùng hành động | Cấp ID ổn định, kiểm cursor và ledger |
| Không toast sau resync | Nhầm baseline là phát lại lịch sử | Ghi policy; notice bắt buộc cần kênh bền riêng |
| Queue ẩn tăng vô hạn | Giữ mọi sự kiện trình bày | Trần/gộp/ưu tiên và đếm drop; state vẫn phục hồi được |
| Đọc màn hình lặp “Điểm 1” mỗi frame | Announcement bị gắn vào repaint | Tách update state và thông báo ngữ nghĩa |
| Dirty test đẹp nhưng engine vẫn chậm | Chỉ đo DTO, chưa đo layout thật | Profile target, kiểm invalidation/rebuild thật |
| Payload cũ tự đổi | Chia sẻ object đang bị sửa | Tạo bản giá trị ổn định; thử sửa nguồn sau emit |
| Resync xong nút vẫn khóa | Adapter có cờ fault riêng không được reset | Một state machine đồng bộ, test trạng thái nút thật |
| Số đúng nhưng người chơi không biết dữ liệu cũ | Chỉ log stale cho dev | Thiết kế dấu báo ngắn và đường khôi phục trên UI |

Khi debug, ghi expected identity, token binding, cursor cuối nhận và lý do từ chối. Tìm ranh giới đầu tiên sai, thay vì thêm điều kiện vào từng Label để che nguồn phát không nhất quán. Log chẩn đoán cũng cần trần và không đưa dữ liệu cá nhân không cần thiết vào event UI.

## 13. Bài thực hành

Tạo source/presenter mới cho từng bài; không mang state, subscription hoặc ledger từ bài trước. Trả lời cả state, cursor, status, số notice và lý do, không chỉ ảnh một con số.

### Bài 1 — Ý định và kết quả

Tạo `GardenStore("ex1", "helper", 2)`, bind HUD, flush baseline. Lần lượt prepare, prepare lần nữa, complete, complete lần nữa, recover; flush sau mỗi lời gọi.

Lập bảng phase/score/water/seq. Đếm tổng notice. Giải thích hai no-op. Nếu complete cũ có thể đến lúc một hành động mới đang preparing, cần bổ sung hợp đồng nào ở gameplay?

### Bài 2 — Lặp và khoảng trống

Các envelope cùng epoch `ex2`, actor `helper`:

- S0: seq 0, score 0, water 5, idle, notice null.
- S1: seq 1, score 0, water 5, preparing, notice null.
- S2: seq 2, score 1, water 4, recovering; notice ID `ex2:helper:1`, kind `score-confirmed`, text “Đã xác nhận.”.
- S3: seq 3, score 1, water 4, idle, notice null.

Bind manual source ở S0, flush. Đặt latest S3 để read phục vụ khôi phục, nhưng chỉ emit S2; emit S1; resync; emit S2 lần nữa. Flush sau mỗi bước. Ghi status/cursor/score/canWater/notice. Vì sao S1 tới muộn không tự chữa gap theo mẫu? Không thay receiver thành một buffer khác rồi cho rằng vẫn là cùng test.

### Bài 3 — Callback đời trước

A và B có baseline seq 0, epoch `ex3`, water 3, idle. A quan sát actor `left`, score 8; B quan sát `right`, score 2. Bind A rồi B và flush. Gọi callback A đã capture trước release với event seq 1 của A, score 9, water 3, phase idle và notice null.

Điểm/cursor/notice cuối là gì? Danh tính và token bảo vệ khác nhau ra sao? Viết thêm assertion với hai manual source đều có baseline epoch `ex3`, actor `right`, seq 0, score 2, water 3, idle và notice null, nhưng khác binding; gọi callback cũ với seq 1, score 9, các field khác giữ nguyên. Chứng minh chỉ kiểm playerId là chưa đủ.

### Bài 4 — Dedup không sửa luật điểm

Baseline epoch `ex4`, actor helper, seq 0, score 0, water 3, idle. Emit seq 1 với score 1, water 2, idle và notice ID `ex4:helper:7`, rồi flush. Emit seq 2 với score 2, water 1, idle và cùng notice ID; flush tiếp. Cả hai notice có kind `score-confirmed` và text “Đã xác nhận.”; giữ nguyên schema 1 và revision bằng seq như hợp đồng envelope.

Tính hai giá trị điểm và tổng toast. Tại sao HUD không tự đưa score về 1? Nếu producer ghi trùng giao dịch ở seq 2, sửa ở đâu? Có nên để UI gửi command trừ điểm “bù lại” không?

### Bài 5 — Burst trước flush

Tạo store epoch ex5, actor helper, water 100, bind HUD và flush baseline. Chạy 12 vòng prepare–complete–recover, không flush giữa vòng. Flush một lần rồi flush tiếp khi không có thay đổi.

Tính seq/score/water, số notice giữ/bỏ, ledger size và dirty writes. Nêu cách xử lý khác nếu một notice là thông tin bắt buộc được đọc, không được phép drop.

### Bài 6 — Sai schema và baseline lùi

Manual source bind baseline epoch ex6, actor helper, seq 3, score 5, water 7, idle. Làm tuần tự:

1. Emit seq 4 nhưng revision 5, state score 6, water 6, idle, notice null; flush.
2. Đặt latest thành baseline seq 2, score 4, water 8, idle; resync rồi flush.
3. Đặt latest thành baseline seq 4, score 6, water 6, idle; resync rồi flush.

Xác định status/cursor/score/canWater ở ba lần flush. Viết assertion cho cả state và cursor sau lỗi. Nếu muốn reset thật về điểm 0, nêu policy epoch/bind hoặc commit hợp lệ, không làm giả sequence.

<details>
<summary>Tự đối chiếu sau khi đã hoàn thành bài tập</summary>

**Bài 1.** Baseline idle/0/2/0. Prepare đầu preparing/0/2/1; prepare lặp giữ nguyên. Complete đầu recovering/1/1/2 và một notice; complete lặp giữ nguyên, không notice. Recover idle/1/1/3. Tổng notice 1. Hai no-op không tạo commit. Complete mẫu chưa có action ID đầu vào, nên complete cũ trễ qua một lượt preparing mới là giới hạn thực sự. Cần action ID/generation và kiểm tra tại gameplay, không vá bằng text UI.

**Bài 2.** Baseline ready/0/0/true. S2 nhảy gap: stale/0/0/false, notice 0. S1 khi stale: vẫn như vậy, trả needs-resync. Resync S3: ready/3/1/true, notice 0 vì baseline không phát lịch sử. S2 sau đó old: giữ nguyên, notice 0. Có thể xây adapter giữ buffer rồi sắp lại, nhưng đó là hợp đồng khác phải kiểm thử riêng.

**Bài 3.** Sau bind B vẫn “Điểm: 2”, cursor 0, không toast. Expected identity loại event actor left nếu nó vào receiver trực tiếp. Token closure loại callback binding trước kể cả danh tính giống nhau. Test dùng hai manual source cùng baseline, bind first rồi second, gọi first.late với event seq 1; sau đó assert cursor vẫn 0. Chỉ dùng khác playerId chưa chứng minh token.

**Bài 4.** Flush đầu điểm 1/một toast; flush sau điểm 2/không toast mới. State mới được chiếu tuyệt đối, ledger chỉ xử lý notice. Ghi trùng phải sửa ở transaction/action identity nguồn. HUD trừ điểm có thể làm mất điểm hợp lệ, tạo feedback loop và phụ thuộc HUD có mở; không làm vậy.

**Bài 5.** Seq 36, score 12, water 88, idle. Queue 8, drop 4, ledger 12 ID. Writes sau baseline là 1; trước flush burst vẫn 1; flush burst lên 2 và trả 8 notice. Flush tiếp vẫn writes 2, notice 0. Thông tin bắt buộc cần dữ liệu bền/đã đọc hoặc kênh ack thích hợp, không queue toast cho phép bỏ.

**Bài 6.** Seq 4/revision 5 vi phạm schema: fault/3/5/false. Baseline seq 2 lùi: resync failed, vẫn fault/3/5/false. Baseline 4 hợp lệ: ready/4/6/true, không notice. So cả cursor và score sau lỗi. Reset có thể là commit state mới tại revision tiếp theo nếu luật cùng phiên cho phép, hoặc bind epoch mới cho lần chạy mới. Không hạ sequence cùng binding.

</details>

## 14. Câu hỏi tự kiểm tra

1. Tại sao cộng 1 vào text vẫn sai dù signal chỉ được emit từ một nơi?
2. Baseline và event live đều có state thì khác nhau ở nghĩa notice thế nào?
3. Vì sao “subscribe rồi đọc” chưa đủ cho async source?
4. Actor ID, epoch và binding token giải quyết ba nhầm lẫn nào?
5. Tại sao bài chọn gap detection dù payload state đầy đủ? Khi nào có thể chọn chính sách khác?
6. Notice trùng vì sao không được làm mất state commit mới?
7. Dirty write, notice admission và người chơi thật sự nhận thông báo khác nhau ra sao?
8. Nối mạng, đổi engine thread hoặc thêm trình đọc màn hình cần kiểm tra thêm những gì?

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Một nguồn phát không bảo đảm chỉ nhận một lần.** Callback có thể được đăng ký trùng, giao lại hoặc bỏ lỡ khi HUD đóng; cộng vào text làm UI giữ một bản tính điểm riêng. Chiếu giá trị số từ state đã xác nhận cho phép dựng lại mà không cần lịch sử.
2. **Baseline mô tả hiện tại, event live mô tả một commit mới trong binding.** Baseline đặt state/cursor nhưng không có notice; live event liên tiếp có thể thêm thông báo chưa thấy. Đọc lại hiện tại không có nghĩa mọi thành công quá khứ vừa xảy ra lần nữa.
3. **Đăng ký trước không làm hai thao tác thành nguyên tử.** Snapshot async cũ vẫn có thể về sau event mới. Cần watermark và buffer hữu hạn để nối dãy sau snapshot, kèm hủy bằng token; code đồng bộ của bài không tự giải quyết giao thức async ấy.
4. **Ba danh tính phân biệt ba ranh giới.** Actor ID chọn đối tượng đang xem, epoch phân biệt lần chạy có thể đưa seq về 0, token phân biệt đời binding ngay cả khi actor/epoch trùng nhau. Callback đã release vì vậy không được làm thay đổi HUD vừa mở lại.
5. **Gap được báo vì kênh còn có nghĩa thứ tự và notice, không chỉ giá trị cuối.** Giữ cursor cũ và yêu cầu baseline giúp lộ mất bản tin. Kênh latest-state-only có thể nhận snapshot đầy đủ mới hơn nếu chấp nhận bỏ notice trung gian; không áp dụng cách đó cho delta hay lời hứa nhận mọi sự kiện.
6. **Notice và state có hai chức năng riêng.** Một commit seq mới với notice ID cũ vẫn có thể mang state hợp lệ phải chiếu, nhưng không thêm toast lần hai. Nếu giao dịch bị ghi trùng thật, sửa nguồn gameplay; HUD không được tự trừ điểm để che lỗi.
7. **Ba mốc kiểm chứng khác nhau.** Dirty write đếm lần cập nhật mô hình đọc khi flush; notice admission là thêm vào queue RAM hữu hạn; nhìn/nghe/đọc hiểu là kết quả ở renderer và con người. Assertion DTO không chứng minh hiệu năng engine, khả năng tiếp cận hay người chơi đã nhận thông tin.
8. **Kiểm hợp đồng tại adapter và trên target thật.** Với mạng, thử decode/schema, nguồn được phép, gap/watermark và epoch; với engine thread, thử handoff và callback sau hủy; với công nghệ hỗ trợ, thử một announcement cho một notice hợp lệ, không lặp theo repaint, focus/font/ngôn ngữ và đường đọc state khi tắt toast. Các kiểm tra này bổ sung, không thay thế xác thực gameplay hoặc thử người dùng.

</details>

Tự thử: giấu HUD rồi cho nguồn thay đổi, mở lại; sửa payload đã phát; làm listener ném lỗi; đổi epoch giữ playerId; baseline lùi; nhiều commit một flush. Chỉ thử đường thành công sẽ bỏ qua phần lớn lý do cần giao thức này.

Khi tích hợp, bổ sung test font/ngôn ngữ/tỷ lệ chữ, nút disabled đúng các input path, focus còn hợp lý lúc rebind và stale có thông báo dễ hiểu. DTO đúng chưa chứng minh giao diện dễ dùng hoặc đáp ứng hướng dẫn tiếp cận.

## 15. Checklist nghiệm thu

- [ ] Chạy fixture prepare–complete–recover: điểm giữ 0 khi chuẩn bị, thành 1 chỉ sau complete và không đổi ở recover.
- [ ] Mỗi envelope hợp lệ chứa state sau commit cùng revision; thử listener đọc store ngay trong callback phải thấy bộ dữ liệu đã nhận.
- [ ] Bind baseline sau khi đã có điểm: HUD hiện đúng ngay, không phát notice lịch sử; close/bind lặp không tăng số listener.
- [ ] Gọi callback đã release sau khi bind lại cùng actor/epoch: cursor và state mới không đổi.
- [ ] Giao lại cùng envelope: điểm và tổng toast không tăng; dùng notice ID cũ ở seq mới vẫn nhận state nhưng không toast lặp.
- [ ] Thử thiếu một seq: HUD giữ state/cursor cuối, chuyển stale, tắt nút phụ thuộc và chỉ khôi phục sau baseline hợp lệ.
- [ ] Từ chối schema sai, cùng revision khác state và baseline lùi mà không nhận một phần payload; kiểm cả cursor lẫn điểm sau lỗi.
- [ ] Packet actor/epoch lạ không tự đổi binding; coordinator đổi epoch có chủ đích phải nhận được baseline seq 0.
- [ ] Burst 12 hành động trước flush cho seq 36, điểm 12, nước 88, queue 8, drop 4 và chỉ một dirty write mới.
- [ ] Listener hỏng hoặc command tái nhập không làm rollback commit, retry giao dịch hay ngăn observer hợp lệ nhận; chẩn đoán vẫn có trần.
- [ ] Adapter thật diễn đạt ready/stale/fault, trạng thái disabled và notice bằng kênh phù hợp; thử font, focus và announcement, không coi DTO là bằng chứng UI đạt chuẩn.
- [ ] Ghi rõ nguồn đồng bộ, trần ledger/queue và giới hạn không exactly-once; giao thức async, thông báo bắt buộc và command identity bền có kiểm thử riêng trước khi dùng.

## 16. Giới hạn cần giữ lại

- Nguồn đồng bộ một owner turn; chưa có network buffer, serialization thật hoặc async handshake.
- Một actor/epoch có commit liên tiếp; revision bằng sequence chỉ là phạm vi mẫu.
- Command complete chưa được xác thực bằng action ID bền.
- Ledger và queue RAM hữu hạn, không exactly-once qua restart hoặc chứng minh đã nhìn/nghe.
- Resync sửa mô hình đọc, không sửa producer ghi sai điểm.
- Validator cho plain DTO; không authentication, authorization hay object độc hại.
- Chưa có renderer, engine adapter, kiểm focus/font, công nghệ hỗ trợ hoặc thử người dùng.
- Assertion chạy đúng chỉ chứng minh các trường hợp đã viết, không mọi lịch trình/nền tảng.

Điểm đích: giải thích được **con số đến từ state nào, notice đến từ event nào, HUD đang xem phiên nào và dữ liệu thiếu thì làm gì**. Sau đó mới thêm hiệu ứng mà không biến phần trình bày thành nguồn sự thật thứ hai.

## 17. Tài liệu tham khảo

Nguồn được đối chiếu khi soạn bài, hỗ trợ API/khái niệm chứ không xác nhận schema nhà kính, trần 32/8 hay số check. Chọn phiên bản tài liệu phù hợp dự án.

1. [Godot 4.5: Signal](https://docs.godotengine.org/en/4.5/classes/class_signal.html) — Connect/disconnect và kiểm tra kết nối; không thay cho baseline.
2. [MDN: EventTarget.dispatchEvent](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent) — Thời điểm listener đồng bộ và vấn đề tái nhập.
3. [MDN: EventTarget.removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener) — Callback identity và AbortSignal theo vòng đời.
4. [MDN: Window.structuredClone](https://developer.mozilla.org/en-US/docs/Web/API/Window/structuredClone) — Phạm vi clone dữ liệu khi lựa chọn DTO.
5. [Redux: Store](https://redux.js.org/api/store) — Đọc state, dispatch và subscription theo hợp đồng thư viện.
6. [Microsoft: Event Sourcing pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/event-sourcing) — Phân biệt UI nhận event với lưu lịch sử event làm nguồn dữ liệu.
