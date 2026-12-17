# Xử lý tương tác, va chạm và tài nguyên dùng chung

> **Trọng tâm bài học:** Thiết kế một nơi phân xử ý định của nhiều người chơi để vị trí, tương tác và tài nguyên chung chỉ có một kết quả đã xác nhận trong mỗi tick. **Nguyên tắc cốt lõi:** Thu intent riêng, kiểm tra lại ràng buộc theo đúng pha, rồi công bố đồng bộ sổ dùng chung; callback vật lý, UI hoặc hoạt ảnh không được tự chi lại tài nguyên.

## Mục tiêu học tập

1. Phân biệt đầu vào, ứng viên tương tác, yêu cầu hành động và sự kiện đã xác nhận.
2. Thiết kế luật khi hai người cùng muốn chiếm một ô, dùng một vật hoặc tiêu tài nguyên chung.
3. Giải thích khác nhau giữa hình va chạm, vùng phát hiện và cơ chế đặt chỗ.
4. Viết phép chuyển nước giữ đúng giới hạn bồn, sức chứa luống và sổ của từng người.
5. Kiểm tra tính không phụ thuộc thứ tự callback, loại bỏ yêu cầu cũ và phát lại chuỗi tick.
6. Nêu giới hạn mô hình ô trước khi tích hợp motor, vật lý, hoạt ảnh và UI trong engine.

Hai người cùng nhấn “tưới cây” không phải là hai trò chơi đơn chạy cạnh nhau. Họ đề nghị thay đổi **cùng một thế giới**: một ô trống, một luống còn thiếu nước, một bồn nước chung. Nếu mỗi nhân vật tự quyết định trong callback riêng, cả hai có thể đi vào cùng chỗ hoặc dùng một đơn vị nước hai lần.

Bài này xây dựng mô hình hợp tác cục bộ trong khu vườn ảo. P1 và P2 cùng dùng một bồn để tưới ba luống. Mọi đối tượng, va chạm và tài nguyên đều là dữ liệu trò chơi. Không có thiết bị ngoài đời, tài khoản thật hay dịch vụ mạng.

Ý tưởng xuyên suốt: **thu nhận ý định riêng, giải quyết ràng buộc chung, công bố một kết quả có thẩm quyền**. Hình ảnh chỉ thể hiện kết quả đó. Trong ví dụ, đổi thứ tự hai callback đầu vào không được đổi kết quả của cùng một tick.

## 1. Bối cảnh và kiến thức đầu vào

Bạn nên biết tọa độ 2D, vòng lặp cập nhật, mảng/đối tượng, hàm thuần và assertion. Mã chạy bằng Node.js 18 trở lên, không cần package, engine, tay cầm hoặc mạng.

Các thuật ngữ có phạm vi cụ thể:

- **Nguyên tử trong mô hình:** hàm đồng bộ công bố toàn bộ state hợp lệ mới, hoặc không công bố. Không phải giao dịch cơ sở dữ liệu hay bảo đảm chịu mất điện.
- **Xác định trong mô hình:** cùng state đầu, cùng batch theo tick và cùng luật cho cùng kết quả. Không suy ra solver vật lý sẽ giống nhau trên mọi nền tảng.
- **Dùng chung:** một nguồn dữ liệu có thẩm quyền; không có nghĩa mọi yêu cầu đều được chấp nhận.

## 2. Một thế giới chung cần một nơi giải quyết cuối cùng

### 2.1. Tách bốn lớp thường bị gộp

| Lớp | Ví dụ | Điều chưa được chứng minh |
|---|---|---|
| Đầu vào | Nút của thiết bị gán cho P1 vừa được nhấn | P1 ở gần luống |
| Quan sát | Vùng phát hiện thấy C | C còn cần nước khi thực hiện |
| Yêu cầu | P1 đề nghị tưới C ở tick 12 | Bồn còn đủ sau các yêu cầu cùng tick |
| Sự thật đã công bố | P1 chuyển được 1 đơn vị vào C | Hiệu ứng hình ảnh/âm thanh đã chạy |

Gợi ý “Nhấn để tưới” là thông tin hỗ trợ quyết định, không phải giấy phép giữ nước. Giữa lúc vẽ gợi ý và xử lý nút nhấn, P2 có thể tưới đầy luống. Điều kiện phải được kiểm tra lại tại nơi quyết định kết quả.

Chồng lấn cũng không phải lệnh trừ nước. Một nhân vật có nhiều shape có thể tạo nhiều tín hiệu. Vùng phát hiện có thể thấy cả P1 và P2. Callback nên tạo ứng viên hoặc ý định có định danh, không tự thực hiện tác dụng phụ khó đảo ngược.

### 2.2. Một chủ thể sở hữu mỗi trường

Bộ mô phỏng sở hữu vị trí đã chấp nhận, nước bồn/luống, đóng góp thành công, tick và các dấu nhận dạng. Nhân vật chỉ gửi yêu cầu. Widget đọc `tank`, không tự giảm theo nút nhấn. Hoạt ảnh đọc `watered`, không phát một lần tưới nữa ở frame tiếp xúc.

Hãy hỏi: “Có bao nhiêu nơi ghi `tank`?” Nếu có script P1, script P2, UI và callback hoạt ảnh, ranh giới chưa đủ rõ. Tắt âm thanh hoặc hạt nước không được thay đổi tài nguyên.

### 2.3. Một luồng vẫn có lỗi đọc–kiểm tra–ghi

P1 đọc bồn còn 1 và chuẩn bị tưới. P2 cũng đọc còn 1 và chuẩn bị tưới. Nếu cả hai áp dụng quyết định riêng dựa trên ảnh cũ, bồn có thể âm hoặc đóng góp bị ghi gấp đôi. Lỗi không đòi CPU thực thi đồng thời.

Đưa ý định vào cùng một pha giải quyết làm rõ điều gì được xét trước và số dư nào được phép chi. “Chạy cục bộ” loại bỏ một số vấn đề mạng, không tự loại bỏ xung đột gameplay.

## 3. Hợp đồng tick: ý định, phân xử, công bố

### 3.1. Chính sách thời gian

Mô hình dùng tick nguyên. `step` xử lý một tick thế giới, không phải một frame vẽ. Mỗi slot có tối đa một hành động:

- `wait`: chủ động không làm gì.
- `move`: đi một ô theo bốn hướng.
- `water`: đề nghị tưới một luống.

Không vừa đi vừa tưới cùng tick. Đây là luật minh họa, không phải hạn chế bắt buộc. Nếu cho phép hai việc, phải quyết định tương tác dùng vị trí đầu tick, cuối tick hay vị trí motor xác nhận.

Thứ tự của bài:

1. Kiểm tra state và hình dạng toàn batch.
2. Kiểm tra vòng chơi, ngữ cảnh, tick, binding và seq của từng slot.
3. Tính di chuyển từ cùng snapshot đầu tick.
4. Đặt chỗ các ô đích hợp lệ.
5. Công bố các vị trí được chấp nhận.
6. Giải quyết tưới trên sổ nước chung.
7. Kiểm tra bất biến rồi trả state mới và sự kiện.

Không gọi script vẽ, âm thanh hoặc callback tùy ý giữa các bước công bố sổ.

### 3.2. Luật phân xử không phải thứ tự callback

Tick chẵn ưu tiên P1 rồi P2; tick lẻ ưu tiên P2 rồi P1. Batch `[P1,P2]` hay `[P2,P1]` đều theo luật này.

Luân phiên dễ kiểm tra nhưng **không bảo đảm công bằng tuyệt đối**. Nếu tranh chấp quan trọng luôn rơi tick chẵn, P1 vẫn có lợi. Có thể chọn luân phiên theo lần tranh chấp, hàng chờ, hạn mức hoặc cho người chơi không cản thân thể nhau.

Đừng gọi luật “công bằng” chỉ vì có phép modulo. Cần kiểm tra cơ hội, nhịp tác vụ và người chơi có hiểu lý do phải chờ không.

### 3.3. Luồng xử lý

```mermaid
flowchart TD
    I["Đầu vào đã ánh xạ theo slot"] --> Q["Batch tối đa một hành động mỗi slot"]
    Q --> V["Kiểm tra hình dạng và giới hạn"]
    V -->|Sai| X["Từ chối batch, không công bố state mới"]
    V -->|Đúng| S["Kiểm tra vòng, ngữ cảnh, tick, binding, seq"]
    S --> R["Proposal từ snapshot đầu tick"]
    R --> C["Lọc ô tĩnh và ô đã có người"]
    C --> P["Đặt chỗ ô đích theo ưu tiên"]
    P --> M["Công bố vị trí mô phỏng"]
    M --> W["Kiểm tra luống, khoảng cách và nước hiện còn"]
    W --> T["Chuyển lượng nước thực sự chấp nhận"]
    T --> A["Kiểm tra bất biến"]
    A --> O["Snapshot mới và sự kiện đã xác nhận"]
    O --> U["UI, hoạt ảnh và âm thanh chỉ đọc"]
```

Đây là hợp đồng do bài xây dựng, không phải thứ tự callback mặc định của Godot hoặc Unity.

## 4. Va chạm thân thể, phát hiện tương tác và đặt chỗ

### 4.1. Ba câu hỏi khác nhau

**Va chạm thân thể:** có thể đứng hoặc đi qua đây không? Thân nhân vật, tường và solver/motor quyết định chuyển động thực.

**Vùng tương tác:** những vật nào đáng xem xét? Vùng có thể lớn hơn thân; nhân vật không cần chui vào hình luống để tưới.

**Đặt chỗ:** ai được dùng phần năng lực hữu hạn trong khoảng thời gian nào? Đây là luật gameplay, không tự xuất hiện khi collider chạm nhau.

Một luống có thể được hai vùng cảm nhận thấy nhưng chỉ có một chỗ làm. Ngược lại, hai thân không va nhau vẫn chia sẻ bồn nước hữu hạn.

### 4.2. Hình học của bài

Bản đồ 5×3, x tăng sang phải, y tăng xuống. Tọa độ nguyên chỉ ô, không phải pixel hay mét. A tại (0,0), C tại (2,0), B tại (4,0); tường tại (2,2). Không đứng vào luống hoặc tường. P1 bắt đầu (1,1), P2 (3,1). Hai người không cùng ô. Tầm tưới là khoảng cách Manhattan đúng bằng 1.

```text
y=0   A   .   C   .   B
y=1   .  P1   .  P2   .
y=2   .   .   #   .   .
       0   1   2   3   4   x
```

15 ô trừ ba luống và một tường còn 11 ô mở. Đây không phải các vị trí liên tục của capsule trong engine.

### 4.3. Chính sách bảo thủ: ô có người đầu tick chưa được vào

P1 rời ô A đồng thời P2 muốn vào A: P2 chờ tick sau. Hai người muốn đổi chỗ: cả hai đứng lại. Luật này tránh giải chuỗi phụ thuộc/vòng hoán vị và va chạm chéo.

Đổi lại:

- Không đi sát đuôi vào ô vừa được nhường cùng tick.
- Không đổi chỗ tức thời trong hành lang.
- Có thể cần ô đệm để đổi thứ tự.
- Không có lực đẩy hoặc luật tự chọn ai phải lùi.

Với hợp tác nhanh, người chơi có thể thấy bị cản. Hãy đổi chính sách có chủ ý thay vì lách bất biến bằng cách ghi vị trí trong callback đến sau.

### 4.4. Cùng muốn một ô trống

Hai proposal hợp lệ với ảnh đầu tick. Người ưu tiên trước giữ ô đích; người còn lại nhận `DESTINATION_CLAIMED`. Reservation chỉ sống trong một `step`, không phải sở hữu lâu dài.

Đừng kéo nó qua hoạt ảnh 500 ms mà thiếu thời hạn/hủy. Ví dụ không có thao tác dài, xếp hàng qua tick hay cơ chế thu hồi chỗ khi người chơi rời phiên.

### 4.5. Không đánh đồng ô đích với va chạm liên tục

Kiểm tra đích không chứng minh toàn đoạn chuyển động hợp lệ. Mô hình đi một ô bốn hướng, không xử lý thân có bán kính, hướng chéo, nhiều ô/tick, vật xoay, nền động, trượt hay đẩy rigid body.

Trong trò chơi liên tục, motor/solver có thẩm quyền xác nhận vị trí thực. Quy tắc tương tác dùng vị trí đúng pha đó. Nếu muốn kết quả không phụ thuộc thứ tự các motor, phải thiết kế bộ giải và kiểm thử tương ứng; bảng reservation không tự tạo bảo đảm này.

## 5. Nước dùng chung là một phép chuyển có sổ sách

### 5.1. Dữ kiện và bất biến

Bồn ban đầu có 5 đơn vị gameplay. Mỗi luống chứa tối đa 3. Một yêu cầu tưới tối đa 2, nhưng có thể chỉ chuyển 1 nếu luống hoặc bồn không đủ.

Dùng số nguyên để tránh câu hỏi làm tròn trong ví dụ. Nếu cần lượng lẻ, định nghĩa đơn vị nhỏ hoặc lượng tử hóa; không so số thực bằng `===` rồi coi là đã bảo toàn.

Gọi T là nước bồn, Wj là nước luống j và Di là đóng góp của người i:

`T + Σ Wj = 5`

`Σ Di = Σ Wj`

Đồng thời T không âm, mỗi Wj nằm trong [0,3]. Đóng góp tăng theo lượng đã chuyển, không theo số nút nhấn hoặc số animation.

### 5.2. Chuyển lượng thực tế

Sau khi kiểm tra định danh, khoảng cách và điều kiện:

`q = min(2, 3 − Wj, T)`

Khi q dương, cùng một công bố chứa cả bốn thay đổi: bồn giảm q, luống tăng q, tổng đã tưới tăng q, đóng góp người đó tăng q. Khi mục tiêu cũ, ngoài tầm, đầy hoặc bồn rỗng, không thay tài nguyên.

Yêu cầu mới thất bại nghiệp vụ vẫn tiêu seq vì đã được xử lý. Nó khác yêu cầu sai ngữ cảnh chưa đủ điều kiện tiếp nhận.

### 5.3. Cùng một luống

Đầu tick lẻ C rỗng, bồn 5, cả hai kề C. P2 trước nên chuyển 2; C còn thiếu 1. P1 kiểm tra lại sổ chung và chuyển 1. Kết quả C=3, bồn=2, đóng góp P1/P2=1/2.

Đây là partial transfer. Nếu muốn all-or-nothing, khi không đủ 2 thì từ chối cả lần tưới. Cả hai luật có thể hợp lệ nhưng mã, bài tập và UI phải thống nhất.

### 5.4. Dùng chung không nhất thiết là giành giật

| Chính sách | Được gì | Cần xử lý thêm |
|---|---|---|
| Bồn chung, tuần tự | Dễ phân công | Người ưu tiên tốt có thể dùng nhiều |
| Hạn mức riêng và bồn chung | Ai cũng có phần thao tác | Phần giữ riêng có thể nằm không |
| Hành động cần cả hai | Phối hợp có ý nghĩa | Chờ người, hủy, ngắt thiết bị |
| Gộp đóng góp cùng tick | Cả hai được ghi nhận | Chia phần lẻ và giới hạn tổng |
| Tập không tiêu nước | Học luật ít tốn kém | Thể hiện rõ chế độ tập |

Bài chỉ cài bồn chung với chuyển một phần, không khẳng định phù hợp mọi trò chơi.

## 6. Ví dụ hoàn chỉnh: hai người và năm đơn vị nước

### 6.1. Hợp đồng đầu vào/đầu ra

Đầu vào: state đúng schema, batch tối đa hai lệnh. Đầu ra:

- `state`: trạng thái mới dành cho chủ mô phỏng.
- `events`: sự thật của đúng tick vừa xử lý.
- `results`: kết quả cho slot đã gửi lệnh.

State và batch đầu vào không bị sửa. `step` không ghi file, gọi mạng hoặc UI.

**Hai ca đầu-cuối độc lập để nghiệm thu mã ở mục 6.4:** ca tranh ô bắt đầu bằng `makeState()` ở tick 0, P1 đề nghị phải và P2 đề nghị trái; ca tưới bắt đầu mới bằng `positioned(0,1,4,1)`, bồn 5, ba luống rỗng, rồi mỗi tick cả hai đề nghị tưới A/B. Sản phẩm nộp là toàn bộ chương trình Node tự chứa cùng JSON thực thi, không phải một callback tưới rời rạc.

Kết quả đạt: ca đầu P1 ở (2,1), P2 ở (3,1), P2 nhận `DESTINATION_CLAIMED` dù batch bị đảo; sau hai tick tưới bồn bằng 0, A/B/C bằng 2/3/0 và đóng góp P1/P2 bằng 2/3. Đầu ra tổng còn phải ghi đúng `openCells=11`, `pairCases=14080`, `checks=85116`. Nhánh biên bồn cạn trả `TANK_EMPTY` không phát sự kiện tưới; batch trùng slot ném lỗi trước khi công bố, nên caller còn nguyên. JSON, diễn giải và giới hạn tập kiểm tra được đối chiếu ở mục 7.

| Dấu trong lệnh | Ý nghĩa |
|---|---|
| `slot` | P1/P2, không phải ID phần cứng |
| `epoch` | Vòng chơi, đổi khi bắt đầu vòng mới |
| `context` | Đời ngữ cảnh đầu vào, đổi khi pause/resume |
| `tick` | Tick thu nhận yêu cầu |
| `binding` | Thế hệ gán thiết bị adapter chụp lại |
| `seq` | Số kế tiếp của slot |
| `target/generation` | Luống và đời đối tượng |
| `kind` | wait, move hoặc water |

Binding là dấu được adapter tin cậy truyền vào, không phải bằng chứng xác thực thiết bị hoặc con người. Phải đóng dấu lúc xếp input, không gắn thế hệ mới cho input cũ khi lấy khỏi queue.

### 6.2. Sáu quyết định thiết kế

**Chuẩn hóa trước mô phỏng.** Hai lệnh cùng slot là lỗi batch, không chọn tùy tiện lệnh đầu/cuối. Sai hình dạng từ chối toàn tick trước công bố.

**Một snapshot cho di chuyển.** Ô đầu tick không thay theo thứ tự script.

**Một sổ cập nhật cho tài nguyên.** Tính lại số dư và sức chứa trước mỗi chuyển, không chi snapshot hai lần.

**Tách lỗi hợp đồng và thất bại gameplay.** NaN hoặc state hỏng là exception; ngoài tầm, luống đầy và bồn hết là kết quả bình thường có thể giải thích.

**Không log vô hạn.** State có counter hiện tại, không lưu mọi event. Replay dùng log lệnh bên ngoài từ state đầu. Events chỉ của một tick.

**Pause không làm bù.** Pause tăng context, không tăng tick và không phát gameplay. Adapter vẫn phải trung hòa rồi nhấn lại; dấu context không tự nhận ra trạng thái vật lý đang giữ.

### 6.3. Ngoại lệ phải đọc được

- Sai vòng/binding: bỏ lệnh riêng, không mất nước.
- Lệnh mới ngoài tầm: không tưới nhưng tiêu seq.
- Batch trùng P1: từ chối cả batch, không công bố nửa kết quả.
- Luống khác generation: không chuyển dù UI còn gợi ý cũ.
- State sai sổ: dừng thay vì tự “bù” tài nguyên.
- Counter hết miền: cần chuyển vòng/ngữ cảnh có chủ ý trước khi hết, không tự wrap.
- Exception ở hàm kiểm tra: caller giữ state cũ. Không có bảo đảm rollback cho tác dụng phụ engine chưa được mô hình hóa.

### 6.4. Mã chạy độc lập

Lưu khối sau thành file thử nghiệm và chạy bằng Node.js 18+. Chương trình không tự mở/sửa file hoặc truy cập mạng. `command` là helper tạo fixture tin cậy, không phải lớp bảo mật cho object/proxy JavaScript tùy ý.

```javascript
"use strict";

const LIMIT = 1_000_000;
const IDS = ["P1", "P2"];
const PLOTS = [
  { id: "A", x: 0, y: 0, cap: 3 },
  { id: "B", x: 4, y: 0, cap: 3 },
  { id: "C", x: 2, y: 0, cap: 3 }
];
const WIDTH = 5, HEIGHT = 3, INITIAL_WATER = 5, POUR = 2;
const WALLS = new Set(["2,2"]);
const copy = x => structuredClone(x);
const key = (x, y) => x + "," + y;
const integer = (x, min = 0) =>
  Number.isSafeInteger(x) && x >= min && x <= LIMIT;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
function need(ok, message) {
  if (!ok) throw new Error(message);
}
function keysAre(o, names) {
  return o !== null && typeof o === "object" && !Array.isArray(o) &&
    same(Object.keys(o).sort(), [...names].sort());
}
function openCell(x, y) {
  return integer(x) && integer(y) && x < WIDTH && y < HEIGHT &&
    !WALLS.has(key(x, y)) &&
    !PLOTS.some(p => p.x === x && p.y === y);
}
function makeState() {
  return {
    schema: "local-garden-v1", epoch: 1, context: 1, tick: 0,
    paused: false, tank: INITIAL_WATER, watered: 0,
    players: [
      { id: "P1", x: 1, y: 1, binding: 1, lastSeq: 0, delivered: 0 },
      { id: "P2", x: 3, y: 1, binding: 1, lastSeq: 0, delivered: 0 }
    ],
    plots: PLOTS.map(p => ({ id: p.id, generation: 1, water: 0 }))
  };
}
function validate(s) {
  need(keysAre(s, ["schema", "epoch", "context", "tick", "paused",
    "tank", "watered", "players", "plots"]), "STATE_SHAPE");
  need(s.schema === "local-garden-v1" &&
    integer(s.epoch, 1) && integer(s.context, 1) &&
    integer(s.tick) && typeof s.paused === "boolean", "STATE_CLOCK");
  need(integer(s.tank) && integer(s.watered), "STATE_RESOURCE");
  need(Array.isArray(s.players) && s.players.length === 2, "STATE_PLAYERS");
  for (let i = 0; i < 2; i++) {
    const p = s.players[i];
    need(keysAre(p, ["id", "x", "y", "binding", "lastSeq", "delivered"]) &&
      p.id === IDS[i] && openCell(p.x, p.y) &&
      integer(p.binding, 1) && integer(p.lastSeq) &&
      integer(p.delivered), "STATE_PLAYER");
  }
  need(key(s.players[0].x, s.players[0].y) !==
    key(s.players[1].x, s.players[1].y), "STATE_OVERLAP");
  need(Array.isArray(s.plots) && s.plots.length === PLOTS.length,
    "STATE_PLOTS");
  for (let i = 0; i < PLOTS.length; i++) {
    const p = s.plots[i];
    need(keysAre(p, ["id", "generation", "water"]) &&
      p.id === PLOTS[i].id && integer(p.generation, 1) &&
      integer(p.water) && p.water <= PLOTS[i].cap, "STATE_PLOT");
  }
  need(s.plots.reduce((n, p) => n + p.water, 0) === s.watered,
    "PLOT_LEDGER");
  need(s.players.reduce((n, p) => n + p.delivered, 0) === s.watered,
    "PLAYER_LEDGER");
  need(s.tank + s.watered === INITIAL_WATER, "WATER_CONSERVATION");
}
function validateBatch(batch) {
  need(Array.isArray(batch) && batch.length <= IDS.length, "BATCH_BOUND");
  const used = new Set();
  for (const c of batch) {
    const common = ["slot", "epoch", "context", "tick", "binding", "seq", "kind"];
    need(c && ["wait", "move", "water"].includes(c.kind), "COMMAND_KIND");
    const extra = c.kind === "move" ? ["dx", "dy"] :
      c.kind === "water" ? ["target", "generation"] : [];
    need(keysAre(c, [...common, ...extra]), "COMMAND_SHAPE");
    need(IDS.includes(c.slot) && !used.has(c.slot), "DUPLICATE_OR_UNKNOWN_SLOT");
    used.add(c.slot);
    need(integer(c.epoch, 1) && integer(c.context, 1) &&
      integer(c.tick) && integer(c.binding, 1) && integer(c.seq, 1),
      "COMMAND_STAMP");
    if (c.kind === "move") {
      need(Number.isInteger(c.dx) && Number.isInteger(c.dy) &&
        Math.abs(c.dx) + Math.abs(c.dy) === 1, "MOVE_VECTOR");
    }
    if (c.kind === "water") {
      need(typeof c.target === "string" && c.target.length > 0 &&
        c.target.length <= 32 && integer(c.generation, 1), "WATER_TARGET");
    }
  }
}
function command(s, slot, kind, data = {}) {
  validate(s);
  const p = s.players.find(p => p.id === slot);
  need(p, "UNKNOWN_SLOT");
  return {
    slot, epoch: s.epoch, context: s.context, tick: s.tick,
    binding: p.binding, seq: p.lastSeq + 1, kind, ...data
  };
}
function setPaused(s, value) {
  validate(s);
  need(typeof value === "boolean", "PAUSE_VALUE");
  if (s.paused === value) return copy(s);
  need(s.context < LIMIT, "CONTEXT_EXHAUSTED");
  const n = copy(s);
  n.paused = value;
  n.context++;
  validate(n);
  return n;
}
function nextRound(s) {
  validate(s);
  need(s.epoch < LIMIT, "EPOCH_EXHAUSTED");
  const n = makeState();
  n.epoch = s.epoch + 1;
  return n;
}
function step(s, batch) {
  validate(s);
  validateBatch(batch); // No caller data or live state has changed yet.
  const order = s.tick % 2 === 0 ? ["P1", "P2"] : ["P2", "P1"];
  if (s.paused) return {
    state: copy(s), events: [],
    results: order.filter(id => batch.some(c => c.slot === id))
      .map(slot => ({ slot, code: "PAUSED" }))
  };
  need(s.tick < LIMIT, "TICK_EXHAUSTED");
  const n = copy(s), accepted = new Map(), results = [], events = [];
  const bySlot = new Map(batch.map(c => [c.slot, c]));
  const result = (slot, code, amount) => {
    const r = { slot, code };
    if (amount !== undefined) r.amount = amount;
    results.push(r);
  };
  const emit = (c, kind, fields) => events.push({
    id: [s.epoch, s.tick, c.slot, c.seq, kind].join(":"),
    kind, slot: c.slot, ...fields
  });
  for (const id of order) {
    const c = bySlot.get(id);
    if (!c) continue; // Absence is not a held input.
    const p = s.players.find(p => p.id === id);
    let invalid = "";
    if (c.epoch !== s.epoch) invalid = "STALE_ROUND";
    else if (c.context !== s.context) invalid = "STALE_CONTEXT";
    else if (c.tick !== s.tick) invalid = "WRONG_TICK";
    else if (c.binding !== p.binding) invalid = "STALE_BINDING";
    else if (c.seq !== p.lastSeq + 1) invalid = "SEQUENCE_MISMATCH";
    if (invalid) { result(id, invalid); continue; }
    accepted.set(id, c);
    n.players.find(p => p.id === id).lastSeq = c.seq;
  }

  const occupied = new Set(s.players.map(p => key(p.x, p.y)));
  const reservations = new Set(), moves = new Map();
  for (const id of order) {
    const c = accepted.get(id);
    if (!c || c.kind !== "move") continue;
    const p = s.players.find(p => p.id === id);
    const to = { x: p.x + c.dx, y: p.y + c.dy };
    if (!openCell(to.x, to.y)) { result(id, "BLOCKED_CELL"); continue; }
    const k = key(to.x, to.y);
    if (occupied.has(k)) { result(id, "OCCUPIED_AT_START"); continue; }
    if (reservations.has(k)) { result(id, "DESTINATION_CLAIMED"); continue; }
    reservations.add(k);
    moves.set(id, to);
  }
  for (const id of order) {
    const to = moves.get(id);
    if (!to) continue;
    const p = n.players.find(p => p.id === id);
    p.x = to.x; p.y = to.y;
    result(id, "MOVED");
    emit(accepted.get(id), "moved", to);
  }

  for (const id of order) {
    const c = accepted.get(id);
    if (!c) continue;
    if (c.kind === "wait") { result(id, "WAITED"); continue; }
    if (c.kind !== "water") continue;
    const index = PLOTS.findIndex(p => p.id === c.target);
    if (index < 0) { result(id, "NO_PLOT"); continue; }
    const meta = PLOTS[index], plot = n.plots[index];
    if (c.generation !== plot.generation) {
      result(id, "STALE_PLOT"); continue;
    }
    const player = n.players.find(p => p.id === id);
    const distance = Math.abs(player.x - meta.x) + Math.abs(player.y - meta.y);
    if (distance !== 1) { result(id, "OUT_OF_RANGE"); continue; }
    const remaining = meta.cap - plot.water;
    if (remaining === 0) { result(id, "PLOT_FULL"); continue; }
    if (n.tank === 0) { result(id, "TANK_EMPTY"); continue; }
    const amount = Math.min(POUR, remaining, n.tank);
    // A synchronous model transaction: all checks precede these writes.
    n.tank -= amount;
    plot.water += amount;
    n.watered += amount;
    player.delivered += amount;
    result(id, "WATERED", amount);
    emit(c, "watered", { target: plot.id, amount });
  }
  n.tick++;
  validate(n);
  return { state: n, events, results };
}

// Test helpers: run with Node.js 18+; no libraries, files, engine or network.
let checks = 0;
function check(ok, label = "") {
  checks++;
  if (!ok) throw new Error("TEST " + checks + " " + label);
}
function equal(a, b, label = "") { check(same(a, b), label); }
function throws(fn, label) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  check(failed, label);
}
function positioned(x1, y1, x2, y2) {
  const s = makeState();
  s.players[0].x = x1; s.players[0].y = y1;
  s.players[1].x = x2; s.players[1].y = y2;
  validate(s);
  return s;
}
function codeFor(r, id) { return r.results.find(x => x.slot === id)?.code; }
function move(s, id, dx, dy) { return command(s, id, "move", { dx, dy }); }
function water(s, id, target) {
  return command(s, id, "water", { target, generation: 1 });
}
function options(s, id) {
  return [
    command(s, id, "wait"),
    move(s, id, -1, 0), move(s, id, 1, 0),
    move(s, id, 0, -1), move(s, id, 0, 1),
    ...PLOTS.map(p => water(s, id, p.id))
  ];
}
const start = makeState(), startText = JSON.stringify(start);
const firstBatch = [move(start, "P1", 1, 0), move(start, "P2", -1, 0)];
const first = step(start, firstBatch);
equal(start, JSON.parse(startText), "input unchanged");
equal(first.state.players.map(p => [p.x, p.y]), [[2, 1], [3, 1]]);
equal(codeFor(first, "P2"), "DESTINATION_CLAIMED");
equal(first, step(start, [...firstBatch].reverse()), "callback order irrelevant");

const odd = makeState(); odd.tick = 1;
const oddResult = step(odd, [move(odd, "P1", 1, 0), move(odd, "P2", -1, 0)]);
equal(codeFor(oddResult, "P2"), "MOVED", "rotating initiative");

const swap = positioned(1, 1, 2, 1);
const swapResult = step(swap, [move(swap, "P1", 1, 0), move(swap, "P2", -1, 0)]);
equal(swapResult.state.players.map(p => p.x), [1, 2], "no swap");
const follow = step(swap, [move(swap, "P1", -1, 0), move(swap, "P2", -1, 0)]);
equal(follow.state.players.map(p => p.x), [0, 2], "no follow into vacated cell");

const near = positioned(0, 1, 4, 1);
const water1 = step(near, [water(near, "P1", "A"), water(near, "P2", "B")]);
equal([water1.state.tank, water1.state.watered], [1, 4]);
const water2 = step(water1.state,
  [water(water1.state, "P1", "A"), water(water1.state, "P2", "B")]);
equal(water2.state.plots.map(p => p.water), [2, 3, 0]);
equal(water2.state.players.map(p => p.delivered), [2, 3]);
equal(water2.events.map(e => e.amount), [1], "partial transfer only");
equal(codeFor(water2, "P1"), "TANK_EMPTY");
const dry = step(water2.state,
  [water(water2.state, "P1", "A"), water(water2.state, "P2", "B")]);
equal(dry.events.length, 0);
equal([codeFor(dry, "P1"), codeFor(dry, "P2")], ["TANK_EMPTY", "PLOT_FULL"]);

const samePlot = positioned(1, 0, 2, 1);
samePlot.tick = 1;
const shared = step(samePlot,
  [water(samePlot, "P1", "C"), water(samePlot, "P2", "C")]);
equal([shared.state.tank, shared.state.plots[2].water], [2, 3]);
equal(shared.state.players.map(p => p.delivered), [1, 2]);
equal(shared.events.map(e => [e.slot, e.amount]), [["P2", 2], ["P1", 1]]);
const fullAgain = step(shared.state,
  [water(shared.state, "P1", "C"), water(shared.state, "P2", "C")]);
equal(fullAgain.state.tank, 2);
equal(fullAgain.events, []);

const beforeOld = JSON.stringify(water2.state);
const old = step(water2.state, [water(near, "P1", "A")]);
equal(codeFor(old, "P1"), "WRONG_TICK");
equal(old.state.tank, 0);
equal(JSON.stringify(water2.state), beforeOld);
const badBinding = water(near, "P1", "A"); badBinding.binding = 2;
equal(codeFor(step(near, [badBinding]), "P1"), "STALE_BINDING");
const gap = water(near, "P1", "A"); gap.seq = 2;
equal(codeFor(step(near, [gap]), "P1"), "SEQUENCE_MISMATCH");
const badPlot = water(near, "P1", "A"); badPlot.generation = 2;
const badPlotResult = step(near, [badPlot]);
equal(codeFor(badPlotResult, "P1"), "STALE_PLOT");
equal(badPlotResult.state.players[0].lastSeq, 1, "business rejection consumes seq");
const distant = step(start, [water(start, "P1", "B")]);
equal(codeFor(distant, "P1"), "OUT_OF_RANGE");
const nonexistent = water(near, "P1", "missing");
equal(codeFor(step(near, [nonexistent]), "P1"), "NO_PLOT");

const paused = setPaused(near, true);
equal(step(paused, [water(paused, "P1", "A")]).state, paused);
const resumed = setPaused(paused, false);
equal(codeFor(step(resumed, [water(near, "P1", "A")]), "P1"), "STALE_CONTEXT");
const reset = nextRound(near);
equal(codeFor(step(reset, [water(near, "P1", "A")]), "P1"), "STALE_ROUND");
throws(() => step(near, [water(near, "P1", "A"), water(near, "P1", "A")]),
  "duplicate slot rejected atomically");
const nan = move(near, "P1", 1, 0); nan.dx = NaN;
throws(() => step(near, [nan]), "NaN rejected");
const overlap = copy(near); overlap.players[1] = { ...overlap.players[1], x: 0, y: 1 };
throws(() => validate(overlap), "overlapping state rejected");
const corrupt = copy(near); corrupt.tank = 4;
throws(() => validate(corrupt), "corrupt ledger rejected");
equal(near, positioned(0, 1, 4, 1), "failures leave caller unchanged");

// All 8x8 well-formed command pairs from each distinct open-cell placement,
// with both initiative parities. This is a finite sample, not all future games.
const cells = [];
for (let y = 0; y < HEIGHT; y++)
  for (let x = 0; x < WIDTH; x++)
    if (openCell(x, y)) cells.push([x, y]);
let pairCases = 0;
for (const a of cells) for (const b of cells) {
  if (same(a, b)) continue;
  for (let parity = 0; parity < 2; parity++) {
    const s = positioned(...a, ...b); s.tick = parity;
    const aa = options(s, "P1"), bb = options(s, "P2");
    for (const ca of aa) for (const cb of bb) {
      const before = JSON.stringify(s);
      const r = step(s, [ca, cb]);
      equal(r, step(s, [cb, ca]), "order invariant");
      equal(JSON.stringify(s), before, "pure step");
      equal(r.state.tank + r.state.watered, INITIAL_WATER);
      check(r.state.players[0].x !== r.state.players[1].x ||
        r.state.players[0].y !== r.state.players[1].y, "no body overlap");
      check(r.events.length <= 2 && r.results.length <= 2, "bounded output");
      check(new Set(r.events.map(e => e.id)).size === r.events.length);
      pairCases++;
    }
  }
}

// Longer deterministic replay, reversed delivery order per tick.
let left = makeState(), right = makeState(), rng = 12345;
for (let i = 0; i < 600; i++) {
  rng = (Math.imul(rng, 1664525) + 1013904223) >>> 0;
  const ia = rng % 8;
  rng = (Math.imul(rng, 1664525) + 1013904223) >>> 0;
  const ib = rng % 8;
  const ca = options(left, "P1")[ia], cb = options(left, "P2")[ib];
  const l = step(left, [ca, cb]), r = step(right, [cb, ca]);
  equal(l, r, "long replay");
  left = l.state; right = r.state;
}

console.log(JSON.stringify({
  example: {
    contest: first.results,
    afterTwoWaterTicks: {
      tank: water2.state.tank,
      plots: water2.state.plots.map(p => [p.id, p.water]),
      delivered: water2.state.players.map(p => [p.id, p.delivered])
    }
  },
  openCells: cells.length, pairCases, checks
}, null, 2));
```

## 7. Đọc kết quả và phạm vi kiểm tra

### 7.1. Hai tình huống chính

Phần `example` có giá trị:

```json
{
  "contest": [
    { "slot": "P2", "code": "DESTINATION_CLAIMED" },
    { "slot": "P1", "code": "MOVED" }
  ],
  "afterTwoWaterTicks": {
    "tank": 0,
    "plots": [["A", 2], ["B", 3], ["C", 0]],
    "delivered": [["P1", 2], ["P2", 3]]
  }
}
```

Trong tranh ô, P1 đến (2,1), P2 ở (3,1). `results` chứa từ chối trước di chuyển vì mã tính reservation trước rồi mới công bố vị trí. **Thứ tự mảng kết quả không phải thứ hạng thắng.** Tìm theo slot và code, không lấy phần tử đầu làm người thắng.

Tình huống tưới dùng fixture khác: P1 ở (0,1) kề A, P2 ở (4,1) kề B. Hai tick:

| Tick | Ưu tiên | P1 chuyển | P2 chuyển | Bồn sau tick | A/B/C |
|---|---|---:|---:|---:|---|
| 0 | P1 rồi P2 | 2 vào A | 2 vào B | 1 | 2/2/0 |
| 1 | P2 rồi P1 | 0 | 1 vào B | 0 | 2/3/0 |

P2 không được ghi 2 ở tick 1: B chỉ thiếu 1, bồn chỉ còn 1. C chưa nhận nước vì không có yêu cầu hợp lệ tưới C. Đây là chuỗi để kiểm tra bảo toàn, không phải lời giải tối ưu của đội.

### 7.2. Các số test nói gì?

Chương trình in `openCells=11`, `pairCases=14080` và `checks=85116`.

Số 14.080 là `11 × 10 × 2 × 8 × 8`: vị trí P1, vị trí P2 khác P1, hai parity, tám lựa chọn mỗi người. Tám lựa chọn gồm chờ, bốn hướng và ba luống. Mỗi ca so batch đảo thứ tự, state đầu bất biến, tổng nước, không chồng thân và đầu ra hữu hạn.

Ngoài ra có regression riêng cho chuyển một phần, cùng luống, bồn hết, stale input, sai generation, pause/context, trùng slot, state hỏng và 600 tick replay.

Không được suy rộng:

- Tổ hợp một tick bắt đầu từ luống rỗng/bồn ban đầu, không quét mọi phân bố nước.
- 600 tick là một chuỗi giả ngẫu nhiên cố định, không phải mọi chuỗi.
- Không đo CPU, độ trễ thiết bị hoặc cảm giác va chạm.
- Không cài solver liên tục, hàng chờ OS hoặc phản hồi tay cầm.
- Không chứng minh người thật thấy ưu tiên công bằng.

Câu đúng là “mô hình qua tập kiểm tra mô tả”, không phải “multiplayer đã hết lỗi”.

### 7.3. Hai cách dùng snapshot đều có lý do

Di chuyển đọc vị trí đầu tick để thực hiện luật cấm swap/theo đuôi. Tưới đọc số dư đang được cập nhật để không chi trùng. Nếu chỉ nói “mọi thứ luôn đọc snapshot cũ”, hai người có thể chi cùng nước. Nếu chỉ nói “mọi thứ đọc state mới nhất”, thứ tự script có thể âm thầm trở thành luật di chuyển.

Hãy chọn snapshot theo ràng buộc, không chọn một khẩu hiệu cho toàn hệ thống.

### 7.4. Tính thuần và quyền truy cập không giống nhau

`step` sao chép state đầu và không sửa caller. Nhưng state **mới** trả về vẫn là object ghi được, dành cho chủ mô phỏng. Nếu truyền chính object đó cho UI rồi UI sửa `tank`, tính thuần của lần gọi trước không cứu được bất biến lần sau.

Adapter nên đưa một bản sao hoặc giao diện chỉ đọc cho consumer. Không để node hoạt ảnh ghi thẳng vào snapshot sống. Với hàm callback tùy ý, phải cô lập lỗi hoặc chuyển chúng sang pha sau công bố; đừng cho ngoại lệ consumer cắt giữa bốn phép ghi của giao dịch.

## 8. Tích hợp vào engine mà không đổi chủ quyền ngầm

### 8.1. Chọn kiến trúc trước

**Game ô do mô hình làm chủ.** `step` quyết định ô; engine đặt hoặc nội suy về ô đã chấp nhận. Collider giúp kiểm tra nội dung/adapter, không tự chọn một ô khác. Nếu solver không cho đến vị trí mô hình đã chấp nhận, đó là sai khác cần xử lý, không âm thầm giữ hai vị trí thật.

**Game liên tục do motor/vật lý làm chủ.** Thu intent, chạy motor tại pha phù hợp, lấy vị trí xác nhận rồi xử lý tương tác theo hợp đồng. Mã ô trong bài là bài học về phân xử và sở hữu, không thay solver.

Trong cả hai, chỉ một nơi quyết định “đã chuyển bao nhiêu nước”. Hình nhân vật nội suy chưa tới nơi không được kéo dài tầm tưới so với tọa độ mô phỏng.

### 8.2. Điểm tích hợp Godot

Có thể dùng một node điều phối để thu intent rồi gọi các pha. `CharacterBody2D` cung cấp cơ chế chuyển động có va chạm cho thân điều khiển bằng mã; không để motor quyết định rồi một script khác ghi vị trí đè lên cùng bước. [Using CharacterBody2D/3D](https://docs.godotengine.org/en/4.5/tutorials/physics/using_character_body_2d.html)

`Area2D` thích hợp làm vùng phát hiện ứng viên. Tín hiệu hoặc truy vấn overlap không thay kiểm tra gameplay trước tiêu nước; cần đối chiếu thời điểm dữ liệu overlap cập nhật với pha đã chọn, nhất là sau khi di chuyển/đổi shape. [Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html)

Đặt tên layer/mask theo vai trò như `world_solid`, `player_body`, `interaction_sensor`, `plot_target`. Bộ lọc cặp hình học không thay sổ nước hay chủ sở hữu tương tác. [Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html)

Phân biệt callback theo frame vẽ và nhịp vật lý. Không tưới thêm mỗi frame chỉ vì đọc nút đang giữ. Nếu muốn tưới liên tục, định nghĩa tốc độ và tích lũy theo nhịp mô phỏng riêng. [Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html)

### 8.3. Điểm tích hợp Unity

`PlayerInput` nối thiết bị, action và phản hồi của người chơi cục bộ. Nó giúp nhận dạng ai gửi intent, không tự quyết định ai thắng khi cả hai dùng một bồn. Mapping thuộc adapter; slot/thế hệ được chụp khi đưa input vào queue. [Player Input, Input System 1.14](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInput.html)

Đặt pha điều phối rõ thay vì dựa vào thứ tự “đang thấy” giữa hai component. Đối chiếu vòng đời và cập nhật vật lý theo phiên bản engine; luật gameplay không dựa trên script P1 thường được gọi trước. [Unity event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order)

Đây là điểm tích hợp, không phải project Unity hoặc scene Godot đã chạy. Ví dụ Node không chứng minh callback thiết bị, vật lý, camera hay scene lifecycle thực.

### 8.4. Bài kiểm tra adapter

1. Nút P2 không tạo intent dưới slot P1.
2. Đổi menu/pause không đưa input cũ trở lại.
3. Vùng tương tác trỏ đúng mục tiêu/generation sau đổi scene.
4. Vị trí xác nhận đúng pha trước kiểm tra tầm.
5. Nhiều collider phụ không tạo nhiều tác dụng cho một ý định.
6. UI nhận dữ liệu chỉ đọc/bản sao.
7. Consumer bỏ event hiệu ứng phát lặp theo ID/cursor phù hợp.
8. Consumer lỗi không làm công bố sổ bị dang dở.
9. Mất thiết bị không để hành động giữ vô hạn.
10. Nội suy hình không ghi ngược vị trí hoặc tài nguyên.

Có field `binding` trong DTO không có nghĩa đã kiểm thử tháo/cắm tay cầm. Cần thử thiết bị và thứ tự callback thực riêng.

## 9. Thao tác dài: reservation cần vòng đời riêng

Ví dụ tưới ngay trong tick. Nếu có hoạt ảnh chuẩn bị, giữ vòi hoặc cùng nâng vật, thêm state có tên thay vì kéo dài biến cục bộ:

`REQUESTED → RESERVED → COMMITTED → FINISHED`

Định nghĩa rõ các đường thoát:

- Hủy trước commit: trả phần giữ đúng một lần.
- Rời tầm trước commit: hủy hay tiếp tục theo luật.
- Mất thiết bị: giải phóng hay giữ trong khoảng ngắn đã định.
- Mục tiêu đổi đời: ticket cũ bị từ chối.
- Hiệu ứng hỏng sau commit: gameplay giữ nguyên; phần trình bày có thể dừng.
- Callback tới sau hủy: bỏ bằng đời thao tác, không “làm nốt cho đẹp”.

Nếu trừ phần giữ khỏi available, sổ mở rộng:

`available + reserved + delivered = initial`

Reserve chuyển available sang reserved. Commit chuyển reserved sang delivered. Cancel chuyển reserved về available. Không trừ lần nữa ở frame tiếp xúc và không hoàn lại hai lần khi cả mất thiết bị lẫn thoát scene cùng báo hủy.

Ví dụ: 5/0/0 ban đầu. P1 reserve 2 rồi P2 reserve 2: 1/4/0. P1 hủy: 3/2/0. P2 commit: 3/0/2. Callback hủy P2 tới muộn phải giữ 3/0/2, không tạo 5/0/2.

Đây là phần mở rộng thiết kế, **chưa có trong mã chính**. Mã không có escrow, timeout dài hoặc bảo đảm tiến triển hàng chờ. Muốn thêm phải có ticket state, giới hạn ticket sống và test mọi đường kết thúc.

Ngay cả reservation hợp lệ cũng không bảo đảm motor có thể thực hiện. Có thể chuẩn bị gameplay trên bản sao nhưng phải chờ adapter xác nhận điều kiện engine trước điểm commit đã chọn. Nếu engine từ chối, hủy reservation theo luật; không vừa giữ tiền/tài nguyên ở mô hình vừa trả ở UI.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân / hệ quả | Cách sửa và điều kiện kiểm chứng |
|---|---|---|
| Hai người cùng ô | Tự công bố vị trí riêng làm mất bất biến không chồng thân | Thu proposal từ một snapshot, đặt chỗ rồi công bố; assertion hai vị trí khác nhau |
| Callback đầu luôn thắng | Thứ tự script thành luật ngầm nên đổi batch có thể đổi kết quả | Chuẩn hóa bằng ưu tiên tick; so toàn bộ state/events/results khi đảo batch |
| Không vào ô vừa được nhường | Có thể đúng luật bảo thủ chứ không phải solver lỗi; người theo đuôi phải chờ | Giữ và giải thích chờ một tick, hoặc đổi chính sách có test chuỗi phụ thuộc |
| Đổi chỗ xuyên nhau | Chỉ xét đích bỏ qua đường đi nên hai thân có thể cắt nhau | Mô hình này cấm swap; motor liên tục cần kiểm cạnh/đoạn và kích thước thân riêng |
| Bồn âm | Hai người chi ảnh số dư cũ nên một đơn vị bị tiêu hai lần | Tính q từ sổ hiện còn trước từng chuyển; kiểm tank không âm và tổng bằng 5 |
| Luống vượt cap | Ghi lượng yêu cầu thay lượng nhận thực làm mất giới hạn chứa | Dùng q=min(2,3−water,tank), cập nhật cả sổ bằng cùng q và kiểm water≤3 |
| Đóng góp lớn hơn nước nhận | Đếm nhấn/animation thay commit nên công bị ghi ảo | Chỉ cộng delivered trong commit chuyển nước; kiểm tổng delivered bằng tổng nước luống |
| Một nhấn tưới nhiều lần | Nhiều shape hoặc đọc held mỗi frame tạo nhiều intent cho một hành động | Tách edge/hold; mỗi slot tối đa một lệnh/tick; thử nhiều tín hiệu cùng một nhấn |
| Gợi ý sáng nhưng bị từ chối | UI đã cũ không phản ánh luống/bồn tại pha commit | Giữ kiểm tra commit; hiện lý do từ results và refresh giá trị từ snapshot |
| Resume tự tưới | Input cũ được tái dùng nên người chơi không chủ động phát hành động mới | Đổi context, xóa queue cũ và chờ neutral-to-press; test lệnh trước pause bị bỏ |
| Cây mới nhận lệnh cũ | Tái dùng ID thiếu generation khiến intent áp sai đời đối tượng | Đóng dấu đời mục tiêu tại lúc nhận ý định, kiểm lại và trả STALE_PLOT |
| Replay khác dù seed giống | Thiếu state đầu/batch/phiên bản khiến chuỗi có thẩm quyền khác nhau | Lưu đúng đầu vào theo tick và luật; so cả state/events/results, không chỉ seed |
| HUD mở lại đếm hai lần | Cộng mọi event nhận lại biến thông báo thành nguồn tài nguyên | Giá trị từ snapshot, toast dedup riêng bằng ID/cursor; reopen không tăng delivered |
| Tắt hiệu ứng làm mất nước | Consumer nắm commit nên thiếu hoặc lỗi trình bày cắt giao dịch | Công bố state trước rồi phát thông báo; consumer lỗi không được sửa sổ |
| Test ô pass, engine kẹt | Mô hình bỏ qua kích thước thân/solver nên một đích ô không chứng minh đường thực | Test scene và motor/collider riêng; nếu adapter từ chối phải xử lý sai khác trước commit đã chọn |
| Luân phiên vẫn thiên lệch | Tranh chấp lệch parity làm một slot luôn hưởng ưu tiên quan trọng | Đo cơ hội theo tác vụ, cân nhắc luân phiên theo tranh chấp hoặc hạn mức; không suy công bằng từ modulo |

Trace hữu ích gồm vòng, tick, slot, seq, context/binding, vị trí trước/sau, mục tiêu/generation, lý do từ chối và lượng trước/sau. Không cần thu thông tin cá nhân hay log thô thiết bị ngoài phạm vi gỡ lỗi.

### Đọc mã từ chối theo thứ tự kiểm tra

Một yêu cầu có thể đồng thời ngoài tầm và nhắm luống đầy. Mã trả nguyên nhân đầu tiên theo hợp đồng, không phải danh sách mọi lỗi. Trong mã, `STALE_PLOT` trước khoảng cách, `PLOT_FULL` trước `TANK_EMPTY`. UI nên mô tả trạng thái hiện hành có ích, không suy luận một nguyên nhân duy nhất vĩnh viễn từ lần từ chối trước.

Phân biệt lỗi batch với lỗi gameplay khi đo: batch hỏng là vấn đề adapter/hợp đồng; bồn hết là kết quả có thể dự kiến. Gộp cả hai vào “tỷ lệ người chơi thất bại” sẽ làm mất thông tin cần sửa.

### Giới hạn bộ nhớ và miền số

Batch tối đa hai lệnh, events và results tối đa hai phần tử mỗi tick. State không chứa mảng log tăng vô hạn. Các counter bị chặn ở một triệu, không wrap; đây là miền dạy học được kiểm tra, không phải thời lượng khuyến nghị cho game thương mại.

Muốn mở rộng số người phải xem lại giới hạn batch, thứ tự ưu tiên, kích thước state, chi phí tìm cặp, mật độ hành lang và UI. Thay hằng 2 thành 4 không đủ để các giả định hai người còn đúng.

## Bài thực hành

Các bài độc lập. Khi đề nói “state mới”, dùng `makeState()` hoặc `positioned(...)`, không lấy state đã chuyển tick từ bài trước. Không đổi `INITIAL_WATER` nếu chưa đổi bất biến tương ứng.

### Bài 1 — Một ô trống, hai callback

Từ `makeState()` tại tick 0, P1 đi (1,0), P2 đi (-1,0).

1. Ghi vị trí cuối và kết quả mỗi slot.
2. Đảo thứ tự batch: state/events/results có đổi không?
3. Tạo state mới, đặt tick=1, tạo lại lệnh theo state đó: ai đi được?
4. Vì sao không lấy phần tử đầu `results` làm người thắng?

### Bài 2 — Swap và đi sát đuôi

Từ `positioned(1,1,2,1)` tại tick 0:

- Ca A: P1 đi phải, P2 đi trái.
- Ca B độc lập: P1 đi trái, P2 đi trái.

Ghi vị trí và mã từ chối. Nêu tình huống hợp tác mà luật bất tiện. Nếu cho swap, liệt kê ít nhất ba điều phải xác định: đường chuyển, kích thước thân, vòng phụ thuộc, nội suy hoặc solver.

### Bài 3 — Hai luống, một bồn

Từ `positioned(0,1,4,1)`, bồn 5, luống rỗng. Mỗi tick P1 tưới A, P2 tưới B; tạo lệnh mới từ state sau lần trước.

Tính sau tick 0, 1, 2: bồn, A/B/C, đóng góp, event thực và lý do không chuyển. Viết assertion cho hai phương trình bảo toàn. Không chia đều 2,5 vì đó không phải luật.

### Bài 4 — Cùng C và sai đời đối tượng

Từ `positioned(1,0,2,1)`, đặt tick=1 rồi tạo hai lệnh tưới C generation=1.

Tính state, thứ tự event/lượng sau một tick. Tưới C thêm tick nữa, bồn có đổi không?

Trong ca độc lập từ state đầu, đổi riêng generation lệnh P1 thành 2; P2 vẫn 1. Ghi kết quả P1, C, bồn, đóng góp và lastSeq P1. Giải thích vì sao tiêu seq dù không tưới.

### Bài 5 — Input cũ và batch không hợp lệ

Từ `s=positioned(0,1,4,1)`, tạo `c=water(s,"P1","A")`. Bốn ca độc lập:

1. `r=setPaused(setPaused(s,true),false)` rồi gửi c.
2. `r=nextRound(s)` rồi gửi c.
3. Bản sao c có binding=2 trong khi state binding=1.
4. Batch `[c,c]`.

Ghi mã hoặc exception, bồn có mất không, state caller có bị sửa không. Nêu việc adapter còn phải làm ngoài tăng context.

### Bài 6 — Reservation dài và ranh giới bằng chứng

Bài thiết kế, không chạy trực tiếp `step`. Ban đầu available/reserved/delivered=5/0/0. Chuỗi:

1. P1 reserve 2.
2. P2 reserve 2.
3. P1 hủy.
4. P2 commit.
5. Callback hủy cũ P2 tới.
6. P1 yêu cầu reserve 4.

Luật: reserve đủ/không-đủ; mỗi ticket commit/cancel một lần; callback đời cũ bị bỏ; không vay nước tương lai. Ghi sổ sau từng bước.

Đề xuất sáu test tích hợp, phân biệt test mô hình và test engine/thiết bị/người chơi. Không kết luận hardware an toàn, engine deterministic hay mọi người thấy công bằng từ sổ nước.

<details>
<summary>Đáp án và hướng tự đối chiếu</summary>

**Bài 1.** Tick 0 P1 đến (2,1), P2 ở (3,1); mã P1 `MOVED`, P2 `DESTINATION_CLAIMED`. Đảo batch giữ nguyên toàn kết quả. State mới tick 1: P2 đến (2,1), P1 ở (1,1). Mảng kết quả theo pha kiểm tra/công bố; tìm slot/code, không dùng vị trí mảng làm xếp hạng.

**Bài 2.** Ca A cả hai đứng nguyên, đều `OCCUPIED_AT_START`. Ca B P1 đến (0,1), P2 ở (2,1) với `OCCUPIED_AT_START`. Ô (1,1) chưa được dùng cùng tick. Hành lang không ô đệm là bất tiện. Cho swap phải xác định hoán đổi tức thời hay thân đi qua đoạn có thể cắt; collider, chuỗi phụ thuộc và trình bày phải thống nhất. Chỉ bỏ điều kiện occupied không đủ.

**Bài 3.**

| Sau tick | Bồn | A/B/C | Đóng góp P1/P2 | Event chuyển |
|---|---:|---|---|---|
| 0 | 1 | 2/2/0 | 2/2 | P1→A:2, P2→B:2 |
| 1 | 0 | 2/3/0 | 2/3 | P2→B:1 |
| 2 | 0 | 2/3/0 | 2/3 | Không |

Tick 1 P1 `TANK_EMPTY`. Tick 2 P1 `TANK_EMPTY`, P2 `PLOT_FULL` do kiểm đầy trước hết bồn. Bảo toàn: `0+2+3+0=5` và `2+3=2+3+0`. Hai yêu cầu envelope đúng ở tick 2 vẫn tiêu seq.

**Bài 4.** P2 trước chuyển 2, P1 chuyển 1: bồn=2, C=3, A/B=0, đóng góp P1/P2=1/2; events `[[P2,2],[P1,1]]`. Tick sau cả hai `PLOT_FULL`, bồn 2, không event. Ca generation P1 sai: P1 `STALE_PLOT`, lastSeq P1=1; P2 chuyển 2, C=2, bồn=3, đóng góp 0/2. Đó là ý định mới đã xử lý; lần thử mới dùng seq kế tiếp.

**Bài 5.** Mã lần lượt `STALE_CONTEXT`, `STALE_ROUND`, `STALE_BINDING`. Không mất nước. Ca 4 ném `DUPLICATE_OR_UNKNOWN_SLOT` trước xử lý tick, không trả state mới. Caller không bị sửa. Adapter còn phải xóa ý định cũ, chờ neutral-to-press khi phù hợp và đóng dấu lúc xếp queue, không cập nhật tem cho input cũ.

**Bài 6.**

| Bước | Available | Reserved | Delivered | Kết quả |
|---|---:|---:|---:|---|
| Ban đầu | 5 | 0 | 0 | Tổng 5 |
| P1 reserve 2 | 3 | 2 | 0 | Ticket P1 sống |
| P2 reserve 2 | 1 | 4 | 0 | Hai ticket sống |
| P1 hủy | 3 | 2 | 0 | P1 đóng |
| P2 commit | 3 | 0 | 2 | P2 đóng |
| Hủy P2 muộn | 3 | 0 | 2 | Bỏ |
| P1 reserve 4 | 3 | 0 | 2 | Từ chối, không thay |

Sáu ca nghiệm thu cụ thể cho thiết kế này:

| Ca | Kết quả cần thấy | Tầng bằng chứng |
|---|---|---|
| Reserve 4 khi available=3 | Từ chối, ba số vẫn 3/0/2 | Mô hình sổ |
| Hủy ticket P1 đã hủy | Không hoàn lần hai; tổng vẫn 5 | Mô hình vòng đời |
| Commit hoặc hủy lại ticket P2 đã commit | Không chuyển/hoàn thêm; delivered vẫn 2 | Mô hình vòng đời |
| Target đổi generation trước commit | Không giao nước cho đời mới; phần giữ xử lý theo luật hủy | Mô hình với fixture generation, rồi adapter scene |
| Motor không đến vị trí hoặc mất thiết bị trước commit | Không commit theo hình nội suy; hủy/giữ đúng chính sách đã công bố | Tích hợp engine/thiết bị thực, chưa chạy ở đây |
| Consumer hiệu ứng ném lỗi sau commit | Sổ vẫn 3/0/2; lỗi trình bày được cô lập | Adapter, kiểm tiếp trong scene thực |

Test mô hình: hủy hai lần, commit hai lần, hủy sau commit, sai target generation, scene mới, thiếu nước và callback ngược thứ tự. Test engine: motor không đến vị trí, collider thay trong khi giữ, scene thoát, callback animation bị hủy và mất thiết bị. Quan sát người chơi riêng để biết họ có hiểu lý do chờ; sổ bảo toàn không đo được điều đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao vùng thấy luống chưa đủ để trừ nước?
2. Reservation trong mã là gì, không phải gì?
3. Vì sao dùng snapshot đầu cho di chuyển nhưng số dư cập nhật cho tưới?
4. Ngoài tầm tiêu seq không? Sai context thì sao?
5. Partial transfer khác all-or-nothing khi nào?
6. Cùng seed và số frame đủ để replay không?
7. Luân phiên parity chứng minh công bằng không?
8. Hàm thuần rồi, vì sao UI vẫn cần state chỉ đọc/bản sao?

<details>
<summary>Giải thích tám câu tự kiểm tra</summary>

1. Chỉ có ứng viên theo pha quan sát. Luống có thể đầy, đổi generation hoặc ngoài tầm tại commit.
2. Set reservation giữ ô đích trong một tick; không giữ nước qua animation, không phải mutex hoặc sở hữu bền.
3. Snapshot chung thực hiện luật cấm swap/theo đuôi; số dư cập nhật ngăn chi trùng. Hai ràng buộc khác nhau.
4. Ngoài tầm là ý định mới được xử lý nên tiêu seq. Sai context chưa đủ điều kiện tiếp nhận nên không tiêu.
5. Khi luống hoặc bồn chỉ đủ 1 còn yêu cầu 2: partial chuyển 1; đủ/không-đủ từ chối theo luật riêng.
6. Không. Cần state đầu, phiên bản luật, intent theo tick và các dữ kiện có thẩm quyền. Frame vẽ không thay tick.
7. Không. Tranh chấp có thể lệch parity; cơ hội/tác vụ/khả năng hiểu luật vẫn cần đánh giá.
8. State mới trả về còn ghi được. Consumer giữ tham chiếu có thể phá sổ giữa các tick dù hàm trước không sửa input.

</details>

## Checklist nghiệm thu

- [ ] Chỉ một nơi công bố vị trí và tài nguyên; tắt trình bày không đổi state.
- [ ] Thân, sensor và reservation có hợp đồng riêng; reservation ô chỉ sống trong một step.
- [ ] Batch tối đa một hành động/slot/tick; dữ liệu sai hình dạng và counter hết miền không được công bố dở.
- [ ] Đảo thứ tự batch giữ nguyên toàn bộ state/events/results trên ca tranh ô và tưới.
- [ ] Ca cùng ô, swap, theo đuôi và tường cho đúng mã đã định, không chồng hai người.
- [ ] Tầm tương tác dùng vị trí mô phỏng đúng pha và Manhattan=1, không dùng hình nội suy.
- [ ] Sau mọi commit, tank+Σwater=5, Σdelivered=Σwater và từng luống trong [0,3].
- [ ] Yêu cầu thất bại không phát event watered; partial transfer ghi cùng q ở mọi trường.
- [ ] Lệnh sai vòng/context/tick/binding/generation bị chặn đúng thứ tự, seq được tiêu theo hợp đồng.
- [ ] HUD đọc snapshot, thông báo lặp không tự tăng tài nguyên, consumer không sửa state sống.
- [ ] Ghi rõ chưa cài solver liên tục, escrow dài, hàng chờ OS hoặc thiết bị thực.
- [ ] Phân tách kết quả assertion số học khỏi test motor/collider/thiết bị và quan sát người chơi.

## Tài liệu tham khảo

Các trang đã được mở đối chiếu khi biên soạn. Chọn đúng phiên bản engine/package; tài liệu trực tuyến có thể đổi. Bản đồ 5×3, luật ưu tiên, sổ nước, mã, số liệu và bài tập là mô hình tự xây dựng, không phải thuật toán được engine bảo đảm.

1. [Godot 4.5 — Using CharacterBody2D/3D](https://docs.godotengine.org/en/4.5/tutorials/physics/using_character_body_2d.html): thân điều khiển bằng mã và điểm tích hợp chuyển động có va chạm.
2. [Godot 4.5 — Area2D](https://docs.godotengine.org/en/4.5/classes/class_area2d.html): vùng phát hiện, truy vấn và tín hiệu overlap.
3. [Godot 4.5 — Physics introduction](https://docs.godotengine.org/en/4.5/tutorials/physics/physics_introduction.html): vai trò body/sensor, collision layer và mask.
4. [Godot 4.5 — Idle and Physics Processing](https://docs.godotengine.org/en/4.5/tutorials/scripting/idle_and_physics_processing.html): phân biệt frame trình bày và nhịp vật lý.
5. [Unity Input System 1.14 — Player Input](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.14/manual/PlayerInput.html): ánh xạ thiết bị/action/người chơi, không thay luật tài nguyên chung.
6. [Unity 6.0 — Event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order): vòng đời và các pha cập nhật để chọn điểm điều phối.
