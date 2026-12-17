# Biểu diễn trạng thái trò chơi và quy tắc chuyển trạng thái

> Trạng thái phải mô tả đủ dữ kiện để xác định hành động nào được phép và điều gì xảy ra tiếp theo. Nguyên tắc cốt lõi là để một luồng luật có thẩm quyền chấp nhận sự kiện và tạo trạng thái mới; giao diện, âm thanh và hoạt ảnh phản ánh kết quả ấy, không tự quyết định lại kết quả của ván chơi.

## Mục tiêu học tập

- Phân biệt trạng thái hiện tại, sự kiện yêu cầu, quy tắc chuyển và phản hồi trình bày.
- Chọn dữ liệu cần lưu, dữ liệu có thể suy ra và dữ liệu chỉ thuộc giao diện.
- Viết bảng chuyển trạng thái có điều kiện, thứ tự xử lý và chính sách từ chối rõ ràng.
- Hiện thực một lõi luật nhỏ có thể kiểm tra mà không cần mở engine.
- Kiểm chứng thao tác tạm dừng, chơi lại và kết thúc ở đúng thời điểm biên.

## 1. Trạng thái là dữ kiện của hệ thống, không chỉ là tên một màn hình

Khi nói “game đang ở trạng thái chơi”, ta mới mô tả một phần. Hai ván đều đang chơi nhưng một ván còn sáu lượt, ván kia còn một lượt; cùng thao tác đi sang phải có thể tạo kết quả khác nhau. Một biểu diễn hữu ích thường gồm:

1. **Pha điều khiển:** đang ở menu, đang chơi, tạm dừng hay đã kết thúc.
2. **Dữ liệu của thế giới:** vị trí, vật phẩm còn lại, cửa đang mở hay đóng.
3. **Tài nguyên và tiến độ:** lượt còn lại, thời gian mô phỏng, mục tiêu đã đạt.
4. **Dữ liệu ngữ cảnh cần thiết:** màn chơi, luật áp dụng, người tham gia hoặc quyền điều khiển.

Không phải game nào cũng cần tất cả các nhóm. Hãy bắt đầu bằng câu hỏi: **Nếu chỉ có ảnh chụp dữ liệu này và hành động kế tiếp, ta có quyết định đúng luật không?** Nếu không, có thể thiếu dữ kiện; nếu có nhiều trường luôn phải cập nhật cùng nhau, có thể đang lưu trùng một sự thật.

### 1.1. Bốn khái niệm không dùng thay cho nhau

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Trạng thái | Điều gì đang đúng tại thời điểm này? | Nhân vật ở ô 2, còn 4 lượt, đã có chìa |
| Sự kiện yêu cầu | Có ý định hoặc kích thích nào vừa đến? | Người chơi yêu cầu đi phải |
| Chuyển trạng thái | Với trạng thái và sự kiện ấy, luật cho phép thay đổi gì? | Sang ô 3 và còn 3 lượt |
| Hiệu ứng trình bày | Cần giúp người chơi nhận biết kết quả nào? | Nhân vật trượt sang ô mới, bộ đếm đổi |

“Nhân vật phát sáng” có thể là phản hồi hình ảnh. “Nhân vật đang bất tử tới tick 120” lại là dữ kiện luật nếu nó quyết định có nhận sát thương không. Việc một trường thuộc nhóm nào phụ thuộc vào **vai trò trong quyết định**, không phụ thuộc tên gọi hay vị trí trong scene.

### 1.2. Tính đầy đủ là tương đối với phạm vi

Trong game lưới theo lượt, vị trí nguyên có thể đủ. Trong một nguyên mẫu vật lý liên tục, chỉ lưu vị trí mà bỏ vận tốc có thể khiến bước mô phỏng tiếp theo khác đi. Trong game có ngẫu nhiên, cùng trạng thái nhìn thấy và cùng hành động vẫn có thể cho kết quả khác nếu không kiểm soát nguồn ngẫu nhiên.

Vì vậy, trước khi khẳng định một hàm chuyển là xác định, cần nêu đủ đầu vào của nó. Có thể truyền kết quả gieo số như dữ liệu của bước xử lý hoặc quản lý trạng thái bộ sinh số theo thiết kế. Không lấy giờ máy hay gọi ngẫu nhiên sâu trong nhiều callback rồi vẫn coi bản ghi phím bấm là đủ để phát lại chính xác.

Bài này dùng trò chơi lưới nhỏ, một người, không có ngẫu nhiên và không có đồng hồ thời gian thực. Nhờ đó có thể tập trung vào cấu trúc trạng thái và quy tắc chuyển.

## 2. Chọn biểu diễn để giảm những tổ hợp vô nghĩa

### 2.1. Một trục loại trừ nhau nên có một giá trị

Biểu diễn sau cho phép những tổ hợp khó giải thích:

```text
isPlaying = true
isPaused = true
isWon = true
isLost = false
```

Nếu tất cả đều mô tả cùng một pha, nhóm sẽ phải nhớ sửa nhiều cờ mỗi khi chuyển màn hoặc kết thúc. Một biến có tập giá trị rõ ràng thường dễ bảo vệ hơn:

```text
phase ∈ {menu, playing, paused, won, lost}
```

Ở một thời điểm, `phase` chỉ nhận một giá trị. Tuy nhiên, đổi sang một chuỗi không tự giải quyết toàn bộ vấn đề. Vẫn cần kiểm tra chuỗi thuộc tập hợp, dữ liệu đi kèm có hợp lệ không và chuyển từ đâu sang đâu được phép.

Tác giả Robert Nystrom minh họa cách thay các cờ loại trừ nhau bằng một tập trạng thái hữu hạn trong chương State. Đây là công cụ để làm rõ hành vi, không phải quy định rằng mọi game phải tạo một lớp cho mỗi pha.

### 2.2. Không gộp mọi sự thật độc lập thành một enum khổng lồ

“Đang đứng” và “đang cầm đèn” có thể cùng đúng. Nếu ghép các chiều độc lập, ta dễ có hàng loạt giá trị như `standingWithLamp`, `runningWithLamp`, `standingWithoutLamp`, rồi lặp thêm cho tạm dừng, tăng tốc hoặc hiệu ứng thời tiết.

Có thể tách theo trách nhiệm:

| Chiều trạng thái | Ví dụ giá trị | Quan hệ cần bảo vệ |
| --- | --- | --- |
| Pha ván chơi | Playing, Paused, Finished | Chỉ pha Playing nhận hành động di chuyển |
| Vận động nhân vật | Grounded, Airborne | Phụ thuộc mô phỏng chuyển động |
| Trang bị | None, Lamp | Có thể cùng tồn tại với các kiểu vận động |
| Giao diện | InventoryClosed, InventoryOpen | Có mở kho thì dừng mô phỏng hay không phải được chốt |

Tách chiều không có nghĩa chúng không còn ràng buộc. Ví dụ không được bật kỹ năng khi ván đã kết thúc dù nhân vật vẫn giữ trạng thái trang bị. Cần xác định **ai kiểm tra điều kiện giao nhau** và tránh hai bộ điều khiển cùng thay một dữ kiện.

Khi nhiều pha có chung hành vi, máy trạng thái phân cấp có thể giúp gom quy tắc. Khi nhiều chiều thực sự độc lập, mô hình song song có thể thích hợp. Chỉ dùng khi làm rõ hệ thống hơn; một bảng nhỏ và một `switch` thường đủ cho nguyên mẫu đầu tiên.

### 2.3. Nguồn chuẩn, giá trị suy ra và bộ nhớ đệm

Giả sử game lưu `collectedKeys = 1`, `hasKey = true` và `doorUnlocked = true`, trong khi luật quy định tất cả đều tương đương. Một nhánh quên cập nhật một trường sẽ tạo ba “sự thật” khác nhau.

Chọn biểu diễn theo nhu cầu thật:

- Nếu chỉ có một chìa và không thể tiêu hao, `hasKey` có thể là nguồn chuẩn.
- Nếu có nhiều chìa cùng loại và mở cửa làm giảm số lượng, cần số lượng hoặc danh sách vật phẩm, không chỉ cờ.
- Nếu cửa có thể được mở bằng nhiều cách, trạng thái cửa có thể là một dữ kiện độc lập, không còn suy ra trực tiếp từ chìa.
- Nếu lưu giá trị suy ra để tăng tốc, phải có quy tắc làm mới và kiểm tra nhất quán; nó không được trở thành nguồn quyết định thứ hai không kiểm soát.

Tương tự, dòng chữ “Bạn thắng” nên được dựng từ `phase === "won"`, không dùng chính nội dung nhãn làm điều kiện thắng. Nhãn có thể được dịch sang ngôn ngữ khác mà luật chơi không thay đổi.

## 3. Đặc tả chuyển trạng thái trước khi viết callback

Một chuyển trạng thái cần trả lời ít nhất sáu điểm:

1. **Nguồn:** đang ở pha hoặc cấu hình nào?
2. **Sự kiện:** điều gì kích hoạt việc xem xét?
3. **Điều kiện bảo vệ:** sự kiện có đủ dữ kiện và được phép không?
4. **Cập nhật:** trường nào đổi, trường nào phải được giữ?
5. **Đích:** pha sau xử lý là gì?
6. **Kết quả quan sát:** phát hiệu ứng hoặc thông báo nào, hay từ chối với lý do gì?

Ví dụ “nhấn tạm dừng thì hiện menu” chưa đủ. Cần quyết định có nhận di chuyển trong cùng lượt không, tài nguyên có giữ nguyên không, âm thanh nào tiếp tục và nút tiếp tục có còn nhận đầu vào không.

### 3.1. Quy ước trạng thái không thay đổi khi từ chối

Bài này dùng quy ước:

```text
transition(state, event)
  → {state: nextState, accepted, reason, effects}
```

- Chấp nhận: tạo trạng thái mới phù hợp luật và danh sách kết quả cần trình bày.
- Từ chối: giữ nguyên đối tượng trạng thái, trả `accepted = false` và mã lý do.
- Lỗi dữ liệu nội bộ: phát lỗi để nhà phát triển phát hiện, không âm thầm “chữa” thành một ván khác.

Đây là một lựa chọn thiết kế của ví dụ. Game khác có thể ghi nhật ký lần thử sai hoặc phạt hành động không hợp lệ. Khi đó phải mô tả rõ dữ kiện nào thay đổi và vì sao, thay vì gọi nó là “bỏ qua” nhưng vẫn âm thầm trừ lượt.

### 3.2. Trật tự cập nhật có thể đổi kết quả

Trong một bước di chuyển, các việc có thể là:

```text
Kiểm tra sự kiện → kiểm tra pha → kiểm tra biên
→ tạo vị trí và tài nguyên mới → nhận vật phẩm
→ xét thắng → nếu chưa thắng thì xét thua
→ xác nhận trạng thái mới → trả hiệu ứng
```

Nếu ở lượt cuối người chơi chạm đích hợp lệ, luật của bài cho thắng. Xét “hết lượt” trước “đã đến đích” sẽ khiến cùng một bước bị coi là thua. Không có thứ tự chung đúng cho mọi game; điều cần thiết là thứ tự đã được chốt, hiện thực nhất quán và có ca thử.

### 3.3. Tự chuyển và không chuyển không giống nhau

Một hành động có thể được chấp nhận mà `phase` vẫn là `playing`: nhân vật đã đi, lượt đã giảm. Ngược lại, một yêu cầu đi khi đang tạm dừng bị từ chối, không đổi cả pha lẫn dữ liệu.

Vì vậy, không dùng phép so sánh `old.phase === next.phase` để kết luận “không có thay đổi”. Khi cần biết hành động có được áp dụng hay không, xem kết quả chấp nhận và dữ kiện của bước ấy.

## 4. Tổ chức luồng sự kiện và quyền thay đổi dữ liệu

Một đường xử lý rõ giúp tránh việc một callback hình ảnh cấp vật phẩm lần thứ hai:

```mermaid
flowchart TD
    A["Đầu vào thiết bị"] --> B["Chuẩn hóa thành sự kiện ý định"]
    B --> C["Đọc trạng thái hiện tại"]
    C --> D["Kiểm tra pha và điều kiện luật"]
    D -->|"Không hợp lệ"| E["Giữ trạng thái và trả lý do"]
    D -->|"Hợp lệ"| F["Tính trạng thái kế tiếp"]
    F --> G["Kiểm tra bất biến và chốt kết quả"]
    G --> H["Giao diện, âm thanh, hoạt ảnh đọc kết quả"]
    H --> I["Chờ sự kiện tiếp theo"]
    E --> I
```

### 4.1. Mỗi bước đọc trạng thái mới nhất

Giả sử hàng chờ có `PAUSE`, sau đó `MOVE`. Sau khi xử lý `PAUSE`, sự kiện `MOVE` phải được xét với trạng thái `paused`, không với bản sao `playing` mà callback đã giữ từ đầu khung hình.

Một lựa chọn đơn giản là chỉ cho một nơi cập nhật biến `currentState`, lần lượt theo thứ tự hàng chờ. Trong một game lớn có nhiều luồng hoặc máy khách, cần cơ chế điều phối khác; hàm chuyển thuần tự nó không giải quyết tranh chấp giữa nhiều nơi ghi.

### 4.2. Hiệu ứng kết quả không có quyền thay đổi luật lần nữa

Sau khi lõi luật xác nhận nhận chìa, hiệu ứng `KeyCollected` có thể làm biểu tượng xuất hiện và phát âm thanh. Kết thúc âm thanh không được gọi lại hàm “cấp chìa”. Nếu âm thanh bị tắt, nhân vật vẫn có chìa; nếu callback chạy lặp, luật không cấp thêm.

Danh sách hiệu ứng trong bài là dữ liệu cho tầng trình bày, không phải hệ thống giao nhận đáng tin cậy. Khi mở rộng sang dịch vụ hoặc mạng, còn phải thiết kế định danh, thứ tự, phát lại và xử lý trùng theo phạm vi. Không suy rằng một mảng hiệu ứng đã có đầy đủ bảo đảm đó.

### 4.3. Tạm dừng là một chính sách mô phỏng

Có hai câu hỏi khác nhau:

- Lõi luật có nhận hành động thay đổi ván không?
- Engine có tiếp tục chạy vật lý, xử lý đầu vào, menu và âm thanh không?

Biến `phase = "paused"` trong ví dụ chỉ xử lý câu hỏi thứ nhất. Khi tích hợp Godot, cần cấu hình pause và process mode phù hợp; tài liệu chính thức phân biệt các node được xử lý khi đang dừng hoặc không dừng. Một menu không còn nhận nút tiếp tục là vấn đề tích hợp, dù bảng chuyển trạng thái trên giấy đúng.

## 5. Ví dụ hoàn chỉnh: lõi trạng thái của “Cầu Đèn”

Đây là nguyên mẫu tự xây dựng cho bài học, không dùng engine và không đại diện một sản phẩm đã phát hành. Sản phẩm đầu ra là **bộ luật JavaScript chạy trong Node**, bảng chuyển, dấu vết phiên chơi và các kiểm tra có thể lặp lại.

### 5.1. Luật và dữ kiện đầu vào

- Đường đi gồm năm ô đánh số `0, 1, 2, 3, 4`.
- Bắt đầu tại ô `0`, có `6` lượt di chuyển.
- Chìa nằm tại ô `2`; lần đầu đến đó thì nhận chìa và giữ đến hết ván.
- Mỗi lần đi trái hoặc phải hợp lệ đổi vị trí một ô và mất một lượt.
- Ra ngoài đường hoặc sai định dạng lệnh thì bị từ chối, không mất lượt.
- Đến ô `4` khi có chìa thì thắng, kể cả lượt vừa dùng là lượt cuối.
- Nếu chưa thắng mà hết lượt thì thua.
- Trong pha tạm dừng và sau kết thúc, không nhận di chuyển.
- `RESTART` từ ván đang mở hoặc đã kết thúc tạo ván mới; `QUIT` quay về menu.
- Không có thời gian thực, vật lý liên tục, ngẫu nhiên hay dữ liệu máy chủ.

### 5.2. Bảng chuyển rút gọn

| Pha nguồn | Sự kiện và điều kiện | Dữ liệu đổi | Pha đích |
| --- | --- | --- | --- |
| menu | START | Khởi tạo vị trí, lượt và chìa | playing |
| playing | MOVE, hướng hợp lệ, không ra ngoài | Vị trí, lượt; chìa nếu vừa nhận | playing, won hoặc lost theo luật |
| playing | PAUSE | Chỉ pha | paused |
| paused | RESUME | Chỉ pha | playing |
| playing, paused, won, lost | RESTART | Đặt lại toàn bộ dữ liệu ván | playing |
| playing, paused, won, lost | QUIT | Đặt lại cấu hình menu | menu |
| Bất kỳ | Sự kiện không có chuyển hợp lệ | Không đổi | Giữ nguyên |

`RESTART` khi đang `playing` vẫn có tác dụng dù tên pha trước/sau giống nhau. Sự kiện `RoundReset` cho tầng trình bày biết cần xóa hiệu ứng còn sót của vòng cũ.

### 5.3. Mã JavaScript tự chứa

Lưu khối mã thành `trang-thai.js` rồi chạy `node trang-thai.js`. Không cần cài thư viện. Các hàm kiểm tra nằm trong cùng đoạn mã để người học có thể đổi một luật rồi quan sát ca thử nào không còn đúng.

```javascript
"use strict";

const PHASES = new Set(["menu", "playing", "paused", "won", "lost"]);
const FIELDS = ["version", "phase", "position", "movesLeft", "hasKey"];
const LAST_CELL = 4;
const MAX_MOVES = 6;

function initialState(phase = "menu") {
  if (phase !== "menu" && phase !== "playing") {
    throw new Error("Invalid initial phase");
  }
  return Object.freeze({
    version: 1,
    phase,
    position: 0,
    movesLeft: MAX_MOVES,
    hasKey: false
  });
}

function validateState(s) {
  if (!s || typeof s !== "object" || Array.isArray(s)) {
    throw new Error("State must be an object");
  }
  const keys = Object.keys(s);
  if (keys.length !== FIELDS.length || !FIELDS.every(k => keys.includes(k))) {
    throw new Error("Unexpected state fields");
  }
  if (s.version !== 1 || !PHASES.has(s.phase)) {
    throw new Error("Unsupported state version or phase");
  }
  if (!Number.isInteger(s.position) || s.position < 0 || s.position > LAST_CELL) {
    throw new Error("Position out of range");
  }
  if (!Number.isInteger(s.movesLeft) || s.movesLeft < 0 || s.movesLeft > MAX_MOVES) {
    throw new Error("Moves out of range");
  }
  if (typeof s.hasKey !== "boolean") {
    throw new Error("Invalid key flag");
  }
  if (s.position >= 2 && !s.hasKey) {
    throw new Error("Crossing cell 2 must collect the key");
  }
  const atGoal = s.position === LAST_CELL && s.hasKey;
  if (s.phase === "menu" &&
      (s.position !== 0 || s.movesLeft !== MAX_MOVES || s.hasKey)) {
    throw new Error("Menu must contain a fresh round");
  }
  if ((s.phase === "playing" || s.phase === "paused") &&
      (s.movesLeft === 0 || atGoal)) {
    throw new Error("Active round already meets a terminal condition");
  }
  if (s.phase === "won" && !atGoal) {
    throw new Error("Won without reaching the goal");
  }
  if (s.phase === "lost" && (s.movesLeft !== 0 || atGoal)) {
    throw new Error("Invalid lost state");
  }
  return s;
}

function transition(state, event) {
  validateState(state);
  const reject = reason => ({
    state, accepted: false, reason, effects: []
  });
  const commit = (candidate, effects) => {
    validateState(candidate);
    const next = Object.freeze(candidate);
    const emitted = effects.slice();
    if (state.phase !== next.phase) {
      emitted.push({
        type: "PhaseChanged", from: state.phase, to: next.phase
      });
    }
    return {state: next, accepted: true, reason: null, effects: emitted};
  };

  if (!event || typeof event !== "object" || Array.isArray(event) ||
      typeof event.type !== "string") {
    return reject("INVALID_EVENT");
  }

  switch (event.type) {
    case "START":
      if (state.phase !== "menu") return reject("NOT_IN_MENU");
      return commit(initialState("playing"), [{type: "RoundStarted"}]);

    case "PAUSE":
      if (state.phase !== "playing") return reject("NOT_PLAYING");
      return commit({...state, phase: "paused"}, []);

    case "RESUME":
      if (state.phase !== "paused") return reject("NOT_PAUSED");
      return commit({...state, phase: "playing"}, []);

    case "RESTART":
      if (state.phase === "menu") return reject("NOT_IN_ROUND");
      return commit(initialState("playing"), [{type: "RoundReset"}]);

    case "QUIT":
      if (state.phase === "menu") return reject("NOT_IN_ROUND");
      return commit(initialState("menu"), [{type: "RoundClosed"}]);

    case "MOVE": {
      if (state.phase !== "playing") return reject("NOT_PLAYING");
      if (event.direction !== -1 && event.direction !== 1) {
        return reject("INVALID_DIRECTION");
      }
      const position = state.position + event.direction;
      if (position < 0 || position > LAST_CELL) {
        return reject("OUT_OF_BOUNDS");
      }
      const movesLeft = state.movesLeft - 1;
      const hasKey = state.hasKey || position === 2;
      const phase = position === LAST_CELL && hasKey
        ? "won"
        : movesLeft === 0 ? "lost" : "playing";
      const effects = [{type: "PlayerMoved", position}];
      if (!state.hasKey && hasKey) effects.push({type: "KeyCollected"});
      if (phase === "won") effects.push({type: "RoundWon"});
      if (phase === "lost") effects.push({type: "RoundLost"});
      return commit({...state, phase, position, movesLeft, hasKey}, effects);
    }

    default:
      return reject("UNKNOWN_EVENT");
  }
}

function label(state) {
  validateState(state);
  const names = {
    menu: "Menu", playing: "Đang chơi", paused: "Tạm dừng",
    won: "Thắng", lost: "Thua"
  };
  return `${names[state.phase]} | ô ${state.position}` +
    ` | còn ${state.movesLeft} lượt | chìa ${state.hasKey ? "có" : "chưa"}`;
}

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function walk(directions) {
  let state = transition(initialState(), {type: "START"}).state;
  const effects = [];
  for (const direction of directions) {
    const result = transition(state, {type: "MOVE", direction});
    check(result.accepted, "Walk contains a rejected move");
    state = result.state;
    effects.push(...result.effects);
  }
  return {state, effects};
}

const straight = walk([1, 1, 1, 1]);
check(straight.state.phase === "won", "Straight path must win");
check(straight.state.movesLeft === 2, "Four moves spend four turns");

const lastTurn = walk([1, 1, -1, 1, 1, 1]);
check(lastTurn.state.phase === "won" && lastTurn.state.movesLeft === 0,
  "Winning on the final move has priority over losing");
check(lastTurn.effects.filter(e => e.type === "KeyCollected").length === 1,
  "Returning to the key cell must not collect it twice");

const exhausted = walk([1, -1, 1, -1, 1, -1]);
check(exhausted.state.phase === "lost", "No moves without reaching goal loses");

const fresh = transition(initialState(), {type: "START"}).state;
const outside = transition(fresh, {type: "MOVE", direction: -1});
check(!outside.accepted && outside.state === fresh,
  "Out-of-bounds move preserves the exact state");
const malformed = transition(fresh, {type: "MOVE", direction: "1"});
check(!malformed.accepted && malformed.reason === "INVALID_DIRECTION",
  "String direction is not a valid movement command");

const paused = transition(fresh, {type: "PAUSE"}).state;
const blocked = transition(paused, {type: "MOVE", direction: 1});
check(!blocked.accepted && blocked.state === paused,
  "Paused round must not move");
const resumed = transition(paused, {type: "RESUME"}).state;
check(resumed.phase === "playing" && resumed.movesLeft === MAX_MOVES,
  "Resume keeps round resources");

const afterFinish = transition(straight.state, {type: "MOVE", direction: -1});
check(!afterFinish.accepted && afterFinish.state === straight.state,
  "No movement after finish");
const reset = transition(straight.state, {type: "RESTART"});
check(reset.state.phase === "playing" && !reset.state.hasKey &&
      reset.state.position === 0 && reset.state.movesLeft === MAX_MOVES,
  "Restart must reset every field of the round");
check(reset.effects.some(e => e.type === "RoundReset"),
  "Presentation must be told to discard the previous round");

const restored = JSON.parse(JSON.stringify(lastTurn.state));
validateState(restored);
check(restored.phase === "won", "Snapshot retains the terminal phase");

console.log(label(straight.state));
console.log(label(lastTurn.state));
console.log(label(exhausted.state));
console.log("PASS: luật trạng thái và các ca biên minh họa");
```

Kết quả khi chạy đúng:

```text
Thắng | ô 4 | còn 2 lượt | chìa có
Thắng | ô 4 | còn 0 lượt | chìa có
Thua | ô 0 | còn 0 lượt | chìa chưa
PASS: luật trạng thái và các ca biên minh họa
```

### 5.4. Đọc dấu vết thay vì chỉ nhìn màn hình cuối

Với chuỗi `START, phải, phải, trái, phải, phải, phải`:

| Bước | Pha sau xử lý | Vị trí | Lượt còn | Có chìa | Điều cần kiểm chứng |
| --- | --- | ---: | ---: | --- | --- |
| START | playing | 0 | 6 | Không | Khởi tạo đồng bộ |
| Phải | playing | 1 | 5 | Không | Bước hợp lệ mất đúng một lượt |
| Phải | playing | 2 | 4 | Có | Lần đầu phát KeyCollected |
| Trái | playing | 1 | 3 | Có | Rời ô 2 không làm mất chìa |
| Phải | playing | 2 | 2 | Có | Quay lại không phát nhận chìa lần nữa |
| Phải | playing | 3 | 1 | Có | Chưa đến đích nên chưa thắng |
| Phải | won | 4 | 0 | Có | Thắng được xét trước hết lượt |

Dấu vết cho thấy **nguồn chuẩn của chìa là trạng thái**, không phải việc animation thu thập còn xuất hiện hay không. Khi render lại sau tạm dừng, đọc `hasKey`; không phát lại toàn bộ lịch sử hiệu ứng để suy chìa hiện tại.

### 5.5. Vì sao chọn cấu trúc này?

- **Một pha thay cho nhiều cờ:** loại bớt các cấu hình vừa thắng vừa thua hoặc vừa menu vừa đang chơi.
- **Bản ghi dữ liệu nhỏ:** `position`, `movesLeft`, `hasKey` đủ cho luật ví dụ; không đưa scene node, âm thanh hoặc tham chiếu DOM vào dữ liệu ván.
- **Một hàm quyết định:** tất cả sự kiện đi qua cùng điều kiện; chuột và bàn phím không có hai bản luật khác nhau.
- **Tính trạng thái rồi chốt:** không trừ lượt vào biến toàn cục trước khi kiểm tra biên, nên từ chối không để lại cập nhật một nửa.
- **Tách kết quả với trình bày:** có thể chạy kiểm tra trong Node; thêm hình ảnh hoặc tắt âm thanh không đổi kết quả.

`Object.freeze` trong ví dụ chỉ đóng băng nông. Nó đủ với các trường nguyên thủy đang có; nếu thêm mảng kho đồ hoặc đối tượng lồng nhau, cần sao chép và kiểm soát chúng tương ứng. Không suy rằng một lần `freeze` đã làm bất biến mọi dữ liệu bên trong.

## 6. Lưu, khôi phục và tái lập trạng thái

### 6.1. Snapshot không phải mọi đối tượng đang chạy

Một snapshot của ví dụ có thể là:

```json
{
  "version": 1,
  "phase": "paused",
  "position": 2,
  "movesLeft": 4,
  "hasKey": true
}
```

Nó không lưu vị trí nút trên màn hình, tham chiếu file âm thanh hay thời gian của hoạt ảnh. Khi khôi phục, dựng trình bày từ snapshot rồi chọn cách xử lý hiệu ứng còn dở theo thiết kế.

Quy trình tối thiểu:

1. Đọc dữ liệu trong vùng kiểm soát lỗi.
2. Xác minh phiên bản cấu trúc được hỗ trợ.
3. Kiểm tra kiểu, miền giá trị và các bất biến liên trường.
4. Chỉ thay trạng thái đang chạy khi toàn bộ kiểm tra đã đạt.
5. Dựng lại giao diện và cho người chơi biết đã khôi phục vào pha nào.

Một snapshot không hợp lệ không nên khiến ván đang chạy bị xóa trước khi có quyết định phục hồi. Ví dụ trong bài chỉ có bộ kiểm tra cấu trúc và một số bất biến cục bộ, **không chứng minh mọi snapshot đạt kiểm tra đều có thể đi tới từ ván mới**. Nếu cần bảo đảm lịch sử hợp lệ, phải xét thêm chuỗi chuyển, nguồn dữ liệu đáng tin và các yêu cầu của hệ thống thực tế.

### 6.2. Bản ghi sự kiện có giá trị khi đủ điều kiện tái lập

Có thể ghi `START, MOVE(+1), PAUSE, RESUME, MOVE(+1)` để phân tích lỗi. Để phát lại có ý nghĩa, cần biết:

- Trạng thái đầu hoặc snapshot tương ứng.
- Thứ tự sự kiện đã được xử lý, không chỉ thứ tự phím vật lý được bấm.
- Phiên bản luật và cấu hình.
- Dữ kiện bên ngoài ảnh hưởng kết quả, nếu có.

Một bản ghi cũ dưới luật mới chưa chắc tạo cùng trạng thái. Ví dụ đổi `MAX_MOVES` từ 6 thành 4 có thể làm ván kết thúc sớm hơn. Không gọi đó là “lỗi phát lại” trước khi đối chiếu phiên bản.

### 6.3. Bản lưu không thay thế nguồn có thẩm quyền trong game mạng

Ví dụ chạy một người trong một tiến trình. Khi có máy chủ quyết định vật phẩm và kết quả, trạng thái máy khách có thể chỉ là dự đoán hoặc bản sao. Không cho client tải một JSON có `won` rồi mặc nhiên coi đó là kết quả được máy chủ công nhận.

Mô hình hóa tốt vẫn hữu ích khi mở rộng, nhưng định danh phiên, thứ tự gói, quyền quyết định và đối soát dự đoán là những thiết kế bổ sung. Không gán những bảo đảm ấy cho ví dụ cục bộ này.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách sửa cụ thể |
| --- | --- | --- |
| Mỗi màn hình tự giữ một bản cờ thắng/thua | Menu kết quả và thế giới hiển thị hai kết luận khác nhau | Giữ một `phase` chuẩn và dựng các màn hình từ nó |
| Trừ lượt ngay khi nhận phím, rồi mới kiểm tra biên | Va mép đường vẫn mất lượt dù luật nói từ chối | Kiểm tra điều kiện trước khi tạo trạng thái mới |
| Gán lại toàn bộ ván khi bấm tiếp tục | Resume làm mất chìa hoặc phục hồi lượt | Chỉ đổi pha paused sang playing; kiểm tra các trường còn lại |
| Callback hoạt ảnh cấp vật phẩm | Tắt animation thì không nhận chìa hoặc callback lặp làm nhận hai lần | Chốt vật phẩm trong luật; animation chỉ đọc hiệu ứng kết quả |
| Xét hết lượt trước điều kiện thắng mới đạt | Đến đích ở lượt cuối bị thua | Đặc tả ưu tiên và có ca kiểm tra đúng biên |
| Dùng tên hiển thị làm trạng thái nội bộ | Dịch giao diện làm so sánh chuỗi không còn đúng | Dùng mã ổn định cho luật; nhãn là giá trị suy ra |
| Coi cùng phase nghĩa là không đổi | Không render bước di chuyển hoặc không xóa dữ liệu khi restart | Xem kết quả chấp nhận và dữ liệu thay đổi, không chỉ tên pha |
| Sao chép đối tượng nhưng dùng chung mảng con | Ván trước hoặc snapshot đổi theo ván mới | Sao chép đúng độ sâu dữ liệu cần sửa; kiểm tra không làm biến đổi đầu vào |

Những lỗi này thường không được tìm ra bằng việc chỉ chạy đường thắng ngắn nhất. Cần thử từ chối, chuyển vòng đời và thời điểm sát kết thúc.

## Bài thực hành

Các bài sau độc lập; dùng luật “Cầu Đèn” trong mục 5 trừ khi đề ghi rõ phần sửa đổi. Ghi dữ kiện và lý do, không chỉ ảnh chụp màn hình cuối.

### Bài 1. Lập bảng cho một hàng chờ sự kiện

Bắt đầu từ menu và xử lý đúng thứ tự:

```text
START → MOVE(+1) → PAUSE → MOVE(+1) → RESUME → MOVE(+1)
```

Nộp bảng sau mỗi sự kiện gồm pha, vị trí, lượt còn, chìa và có chấp nhận hay không. Giải thích vì sao không thể lấy trạng thái `playing` đầu hàng chờ để quyết định mọi lệnh còn lại.

### Bài 2. Chẩn đoán snapshot

Đánh giá ba bản ghi sau theo bộ kiểm tra và luật ví dụ:

```json
[
  {"version":1,"phase":"playing","position":2,"movesLeft":4,"hasKey":false},
  {"version":1,"phase":"won","position":4,"movesLeft":0,"hasKey":true},
  {"version":1,"phase":"paused","position":1,"movesLeft":0,"hasKey":false}
]
```

Cho biết bản nào bị từ chối và điều kiện mâu thuẫn. Với bản đạt, nêu một chuỗi di chuyển có thể tạo kết quả đó. Phân biệt “đúng cấu trúc” với “đúng mọi ràng buộc luật”.

### Bài 3. Thay đổi một luật mà không làm mơ hồ bảng chuyển

Thêm lệnh `WAIT`: chỉ được dùng trong pha playing, giữ nguyên vị trí và chìa nhưng tiêu tốn một lượt. Sau cập nhật, nếu không đạt điều kiện thắng và lượt còn bằng 0 thì chuyển lost. Bài không thêm khả năng thắng khi đang đứng yên; trong mô hình hiện tại đã đứng đích hợp lệ thì ván phải kết thúc từ bước trước.

Nộp một dòng bảng chuyển, nhánh xử lý JavaScript và ít nhất ba ca thử: chờ hợp lệ, chờ ở lượt cuối và chờ khi paused. Chỉ ra trường nào phải giữ nguyên trong từng ca.

### Bài 4. Khôi phục mà không làm mất ván đang chạy

Một ván hiện tại có trạng thái `{version: 1, phase: "playing", position: 1, movesLeft: 5, hasKey: false}`. Người chơi lần lượt yêu cầu đọc ba tệp độc lập sau; **mỗi ca đều bắt đầu lại từ trạng thái hiện tại vừa nêu**, không nối kết quả của ca trước:

| Ca | Nội dung tệp nhận được |
| --- | --- |
| A | Chuỗi `{` chưa phải JSON hoàn chỉnh |
| B | `{"version":2,"phase":"paused","position":2,"movesLeft":4,"hasKey":true}` |
| C | `{"version":1,"phase":"paused","position":2,"movesLeft":4,"hasKey":true}` |

Thiết kế hàm `tryRestore(current, text)` trả `{state, accepted, reason}`. Đầu vào được xem là chuỗi JSON, dùng lại `validateState` ở mục 5. Hàm phải giữ **đúng đối tượng `current`** nếu không phân tích hoặc xác minh được; chỉ cung cấp ứng viên mới sau khi toàn bộ kiểm tra đạt. Nộp mã hàm, bảng kết quả A–C, và quy tắc để tầng giao diện áp dụng trạng thái mà không phát lại âm thanh nhận chìa. Giải thích vì sao ca C đạt kiểm tra chưa đủ để coi tệp từ một máy khách là kết quả đáng tin của game mạng.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Kết quả lần lượt:

| Sự kiện | Chấp nhận | Pha | Vị trí | Lượt | Chìa |
| --- | --- | --- | ---: | ---: | --- |
| START | Có | playing | 0 | 6 | Không |
| MOVE(+1) | Có | playing | 1 | 5 | Không |
| PAUSE | Có | paused | 1 | 5 | Không |
| MOVE(+1) | Không | paused | 1 | 5 | Không |
| RESUME | Có | playing | 1 | 5 | Không |
| MOVE(+1) | Có | playing | 2 | 4 | Có |

Mỗi sự kiện được xét trên kết quả đã chốt của sự kiện trước. Dùng bản `playing` cũ để cho phép lệnh nằm sau PAUSE là bỏ qua chuyển trạng thái vừa xảy ra.

**Bài 2.** Bản đầu bị từ chối vì đã đến ô 2 nhưng chưa có chìa. Bản thứ hai hợp lệ với luật ví dụ: chuỗi `+1,+1,-1,+1,+1,+1` sau START đến ô 4 ở lượt cuối và thắng. Bản thứ ba mâu thuẫn vì paused là ván chưa kết thúc trong mô hình này, trong khi 0 lượt phải đã chuyển lost nếu chưa ở đích. Cả ba có trường và kiểu trông đúng; điều đó không thay thế kiểm tra quan hệ giữa các trường.

**Bài 3.** Dòng bảng là `playing + WAIT → giảm một lượt, giữ vị trí/chìa → playing nếu còn lượt, lost nếu hết`. Trong `switch`, thêm:

```javascript
case "WAIT": {
  if (state.phase !== "playing") return reject("NOT_PLAYING");
  const movesLeft = state.movesLeft - 1;
  const phase = movesLeft === 0 ? "lost" : "playing";
  const effects = [{type: "Waited"}];
  if (phase === "lost") effects.push({type: "RoundLost"});
  return commit({...state, movesLeft, phase}, effects);
}
```

Ca thường: state mới bắt đầu ở playing, ô 0, 6 lượt, chưa chìa → WAIT cho playing, ô 0, 5 lượt, chưa chìa. Ca cuối: đi `+1,-1,+1,-1,+1` từ đầu tạo playing, ô 1, 1 lượt, chưa chìa → WAIT cho lost, ô 1, 0 lượt. Ca paused: đi một bước rồi PAUSE, sau đó WAIT bị từ chối và giữ toàn bộ đối tượng. Không chỉ kiểm tra phase; phải kiểm tra vị trí và chìa không bị reset.

**Bài 4.** Một hàm đáp ứng hợp đồng của bài:

```javascript
function tryRestore(current, text) {
  validateState(current);
  let candidate;
  try {
    candidate = JSON.parse(text);
  } catch {
    return {state: current, accepted: false, reason: "INVALID_JSON"};
  }
  try {
    validateState(candidate);
  } catch {
    return {state: current, accepted: false, reason: "INVALID_SNAPSHOT"};
  }
  return {
    state: Object.freeze(candidate),
    accepted: true,
    reason: null
  };
}
```

`current` được xác minh ngoài hai vùng bắt lỗi vì trạng thái nội bộ hỏng là lỗi lập trình cần phát hiện, không phải lỗi tệp người chơi vừa mở. Hàm không sửa `current`; việc gán trạng thái đang chạy thuộc nơi gọi sau khi nhận kết quả.

| Ca | Chấp nhận | Trạng thái trả về | Lý do |
| --- | --- | --- | --- |
| A | Không | Cùng đối tượng `current`, vẫn playing, ô 1, 5 lượt, chưa chìa | `INVALID_JSON`, không phân tích được dữ liệu |
| B | Không | Cùng đối tượng `current`, vẫn playing, ô 1, 5 lượt, chưa chìa | `INVALID_SNAPSHOT`, bộ kiểm tra không hỗ trợ version 2 |
| C | Có | Đối tượng mới: paused, ô 2, 4 lượt, có chìa | Các trường, phiên bản và bất biến cục bộ đạt kiểm tra |

Tầng gọi chỉ gán `currentState = result.state` khi `accepted`; sau đó dựng nhãn, vị trí và biểu tượng chìa từ trạng thái mới. Khôi phục dữ kiện `hasKey = true` không phải một lần nhặt chìa mới, nên không tự phát `KeyCollected` hay cộng vật phẩm lần nữa. Khi từ chối, báo lý do phù hợp nhưng không xóa ván cũ. Việc bộ kiểm tra chấp nhận chỉ xác nhận một số điều kiện cấu trúc và luật cục bộ: nó không chứng minh lịch sử, nguồn tệp hay quyền xác nhận kết quả trên máy chủ. Vì vậy không dùng ca C thay cho kiểm chứng của nơi có thẩm quyền trong game mạng.

</details>

## Câu hỏi tự kiểm tra

1. Hai ván đều có `phase = "playing"` nhưng khác `movesLeft`: vì sao không thể chỉ lưu tên pha để tiếp tục đúng ván?
2. Khi nào `hasKey` và trạng thái cửa nên là hai dữ kiện độc lập, thay vì buộc suy ra cửa luôn mở nếu có chìa?
3. Một lệnh được chấp nhận nhưng pha trước/sau đều là playing có phải là lệnh không làm gì không? Cần xem thêm dữ kiện nào?
4. Vì sao callback âm thanh không nên quyết định việc nhận chìa, kể cả khi nhóm cho rằng âm thanh luôn được phát?
5. Một bản ghi đúng thứ tự phím đã đủ để tái lập game có ngẫu nhiên chưa? Cần kiểm soát những dữ kiện gì nữa?
6. Vì sao đặt `phase = "paused"` trong lõi luật chưa bảo đảm menu tiếp tục của engine hoạt động đúng?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Pha chỉ mô tả chế độ nhận hành động, không chứa đủ dữ kiện của ván.** Số lượt, vị trí và chìa quyết định cùng một lệnh có thể đi tới đâu và kết thúc thế nào; khôi phục chỉ tên pha sẽ làm mất những khác biệt ấy.
2. **Khi luật cho cửa mở bằng nhiều cách, bị khóa lại hoặc tiêu hao chìa.** Ví dụ cửa đã được công tắc mở vẫn có thể mở khi người chơi chưa có chìa. Khi hai biến không còn tương đương về luật, phải lưu dữ kiện cần thiết và nêu quan hệ hợp lệ, không ép suy ra từ một cờ.
3. **Không.** MOVE hợp lệ có thể đổi vị trí, lượt và chìa mà vẫn giữ playing; RESTART trong playing cũng đặt lại dữ liệu. Cần xem `accepted`, dữ liệu trạng thái và hiệu ứng kết quả, không chỉ so sánh tên pha.
4. **Vì vòng đời trình bày không phải nguồn quyết định luật.** Âm thanh có thể bị tắt, dừng hoặc callback được gọi lại; chốt chìa trong phép chuyển hợp lệ bảo đảm những thay đổi trình bày đó không làm mất hay nhân đôi vật phẩm.
5. **Chưa.** Cần trạng thái đầu, thứ tự sự kiện thực sự đã xử lý, phiên bản luật và dữ kiện ảnh hưởng ngẫu nhiên như đầu vào gieo số hoặc trạng thái bộ sinh số theo thiết kế. Cùng bản ghi phím nhưng khác nguồn ngẫu nhiên vẫn có thể tạo kết quả khác.
6. **Pha của lõi luật và lịch xử lý node là hai lớp khác nhau.** Lõi có thể từ chối MOVE đúng, nhưng engine vẫn phải giữ phần menu nhận đầu vào theo process mode phù hợp; nếu nút tiếp tục cũng ngừng xử lý thì RESUME không được gửi tới lõi.

</details>

## Checklist nghiệm thu trạng thái và quy tắc chuyển

- [ ] Liệt kê đủ dữ kiện để quyết định hành động kế tiếp trong phạm vi game, không chỉ tên màn hình.
- [ ] Mỗi trục loại trừ nhau có một giá trị chuẩn; các chiều độc lập không bị ghép thành các tổ hợp khó quản lý.
- [ ] Phân biệt dữ liệu nguồn, dữ liệu suy ra và dữ liệu trình bày; có chính sách giữ nhất quán cho dữ liệu đệm.
- [ ] Bảng chuyển nêu pha nguồn, sự kiện, điều kiện, dữ liệu đổi, pha đích và cách từ chối.
- [ ] Mỗi sự kiện trong hàng chờ đọc kết quả đã chốt của sự kiện trước, kể cả PAUSE đi trước MOVE.
- [ ] Hành động bị từ chối giữ trạng thái theo đúng chính sách đã công bố và không trừ tài nguyên ngầm.
- [ ] Có kiểm tra thắng ở lượt cuối, hết lượt chưa thắng và yêu cầu di chuyển sau kết thúc.
- [ ] RESTART đặt lại toàn bộ dữ kiện ván; RESUME giữ vị trí, lượt và vật phẩm.
- [ ] Hiệu ứng hình ảnh và âm thanh không cấp vật phẩm hoặc chốt kết quả lần nữa.
- [ ] Snapshot được xác minh phiên bản, kiểu, miền và quan hệ liên trường trước khi thay thế ván đang chạy.
- [ ] Bản ghi phát lại đi kèm trạng thái đầu, phiên bản luật và dữ kiện ngoài cần thiết; không coi kiểm tra cục bộ là xác nhận của máy chủ.

## Ghi nhớ trước khi tích hợp vào engine

Một mô hình hữu ích phải nối được ba thứ: dữ kiện đủ cho luật, bảng chuyển có chính sách rõ và mã hiện thực cùng chính sách. Sơ đồ đẹp không thay thế việc chốt thứ tự thắng/thua; enum không thay thế bất biến; dữ liệu JSON không tự trở thành bản lưu đáng tin.

Khi ghép với scene, giữ luồng thay đổi luật có chủ sở hữu rõ. Trình bày có thể dùng hoạt ảnh, âm thanh và nội suy riêng nhưng phải trả về được cùng một kết luận về ván. Bắt đầu kiểm tra từ một bước hợp lệ, một bước bị từ chối, tạm dừng–tiếp tục, kết thúc ở biên và chơi lại; đó là những nơi dễ lộ cập nhật một nửa hoặc dữ liệu cũ còn sót.

## Tài liệu tham khảo

- [Robert Nystrom — State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): nguồn của tác giả về máy trạng thái hữu hạn, cách thay các cờ loại trừ nhau và những hướng mở rộng khi mô hình đơn giản không còn đủ.
- [W3C — State Chart XML: State Machine Notation for Control Abstraction](https://www.w3.org/TR/scxml/): tra các khái niệm state, transition, initial, final và parallel khi cần đặc tả hình thức hơn. Bài không yêu cầu dùng XML hay khẳng định hàm JavaScript đã hiện thực đầy đủ SCXML.
- [Godot Engine — Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): tài liệu chính thức để đối chiếu phần engine xử lý pause, process mode và đầu vào khi tích hợp bộ luật với menu tạm dừng.
