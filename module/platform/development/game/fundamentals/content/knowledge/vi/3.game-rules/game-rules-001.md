# Xác định mục tiêu, điều kiện thắng, thua và kết thúc

> **Trọng tâm bài học:** xác định điều người chơi cần đạt và chuyển nó thành điều kiện thắng, thua hoặc kết thúc có thể kiểm chứng trên trạng thái của đúng phiên. **Nguyên tắc cốt lõi:** chốt tối đa một kết quả theo thứ tự xử lý đã công bố; đạt mốc tiến độ chưa chắc đã thắng, còn kết thúc phiên chưa chắc là thua.

## Mục tiêu học tập

- Chuyển mô tả trải nghiệm thành mục tiêu có hành động và dấu hiệu tiến bộ rõ ràng.
- Phân biệt mục tiêu, điều kiện thắng, điều kiện thua và các lý do kết thúc khác.
- Viết điều kiện kết thúc bằng dữ liệu trạng thái thay vì dựa vào hoạt ảnh hoặc giao diện.
- Chốt thứ tự xử lý khi nhiều điều kiện có thể đúng trong cùng một bước mô phỏng.
- Thiết kế các ca kiểm chứng cho lượt cuối, hành động không hợp lệ và sự kiện đến sau kết thúc.

## 1. Bắt đầu bằng đơn vị đang được đánh giá

Trước khi viết câu “người chơi thắng khi…”, cần xác định **thắng cái gì**. Một game có thể có chiến dịch, màn chơi, vòng đấu, nhiệm vụ phụ và từng lần thử trong cùng một màn. Mỗi cấp có một vòng đời riêng.

Ví dụ, trong game khám phá:

- Nhặt đủ ba bản đồ là hoàn tất một mục tiêu phụ.
- Mở được cổng là đạt điều kiện chuyển khu vực.
- Đến được trạm cuối là hoàn thành màn.
- Hoàn thành toàn bộ tuyến khám phá mới là kết thúc chiến dịch.

Nếu mọi mốc đều gọi cùng hàm `gameOver()`, nhóm phát triển dễ kết thúc màn ngay khi nhặt vật đầu tiên, hoặc trao phần thưởng chiến dịch cho một nhiệm vụ phụ. Hãy đặt tên theo phạm vi: `ObjectiveCompleted`, `LevelFinished`, `RunEnded`, `CampaignCompleted`.

Một bản đặc tả tối thiểu nên ghi:

| Câu hỏi | Ví dụ câu trả lời đủ rõ |
| --- | --- |
| Đang đánh giá đơn vị nào? | Một lần thử màn “Trạm Đèn” từ khi bắt đầu đến khi có kết quả |
| Ai được đánh giá? | Một người chơi, không có đội hoặc đối thủ |
| Dữ liệu ban đầu là gì? | Vị trí 0, hai viên pin ở ô 1 và 3, ngân sách sáu bước |
| Dấu hiệu tiến bộ là gì? | Pin đã thu, khoảng cách tới trạm, số bước còn lại |
| Sự kiện nào chốt kết quả? | Giao đủ pin, hết bước trước khi giao, hoặc chủ động bỏ lượt |
| Kết thúc phạm vi này có kết thúc toàn bộ game không? | Không; người chơi có thể mở một lần thử mới |

Trong bài này, **lần thử** hay **lượt chơi** là một phiên từ trạng thái khởi tạo đến kết quả cuối của chính phiên đó. Không dùng “lượt” để chỉ đồng thời một hành động và cả phiên; ngân sách hành động sẽ gọi là **số bước**.

## 2. Mục tiêu không chỉ là một phép so sánh số

### 2.1. Mục tiêu hướng hành vi

Một mục tiêu tốt trả lời ba câu hỏi:

1. Người chơi cần tạo ra thay đổi gì trong thế giới hoặc hệ thống?
2. Họ có thể tác động bằng những hành động nào?
3. Họ nhận biết tiến bộ hoặc hoàn tất bằng cách nào?

“Game phải vui” là ý định trải nghiệm của đội ngũ, không phải mục tiêu trực tiếp để người chơi hành động. “Đạt 100 điểm” là một ngưỡng có thể kiểm tra, nhưng vẫn thiếu ý nghĩa nếu người chơi không biết hành động nào tạo điểm, điểm dùng để làm gì và có cần giữ được nó tới cuối phiên hay không.

Một cách viết rõ hơn:

> Thu hai viên pin trên đường và mang chúng đến trạm. Mỗi bước di chuyển hợp lệ tiêu tốn một đơn vị ngân sách; màn chỉ hoàn tất khi đủ pin đã được giao tại trạm.

Câu này có hành động, dữ liệu, nơi xác nhận và ràng buộc. Nó vẫn chưa thay cho toàn bộ luật, nhưng đã tạo nền để lập điều kiện thắng.

### 2.2. Mục tiêu chính, phụ và tự đặt

- **Mục tiêu chính** quyết định điều người chơi cần đạt trong đơn vị đang xét, chẳng hạn giao đủ pin.
- **Mục tiêu phụ** tạo lựa chọn hoặc đánh đổi, chẳng hạn tìm một lối đi ít bước hơn. Không tự biến mục tiêu phụ thành điều kiện bắt buộc.
- **Mục tiêu tự đặt** xuất hiện khi người chơi chọn cách chơi của mình, như trang trí một khu vườn cân đối. Hệ thống có thể phản hồi tiến bộ mà không cần tuyên bố thắng.

Một trò chơi sáng tạo hoặc khám phá có thể không có kết quả thắng/thua toàn cục. Điều này không làm nó thiếu mục đích. Khi ấy, cần xác định những hành động có ý nghĩa, cách lưu tiến trình và cách kết thúc phiên sử dụng mà không gán sai “thất bại”.

### 2.3. Phân biệt tiến độ và kết quả

Có thể dùng ba lớp dữ liệu:

| Lớp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Tiến độ | Đang tiến gần mục tiêu đến đâu | Đã thu 2/2 pin |
| Điều kiện hoàn tất | Toàn bộ yêu cầu của mục tiêu đã đạt chưa | Có 2 pin **và** đang ở trạm |
| Kết quả phiên | Quyết định cuối sau khi áp dụng thứ tự xử lý | `WIN`, lý do `delivery_complete` |

Nếu hiển thị “Đã đủ pin” ở giữa đường, hãy tránh dùng cùng hình thức với “Hoàn thành màn”. Người chơi phải biết còn hành động giao hàng. Một bộ đếm đúng về số học nhưng gây hiểu nhầm về ý nghĩa vẫn là thiết kế phản hồi chưa đạt.

## 3. Định nghĩa rõ thắng, thua và những cách kết thúc khác

### 3.1. Điều kiện thắng

Điều kiện thắng là một mệnh đề xác định từ trạng thái hợp lệ của phiên. Ví dụ:

```text
WIN(state) = state.position == station
             AND state.remainingBatteries == 0
```

Cần ghi rõ các phép nối:

- **AND:** phải giữ được tất cả yêu cầu, như đủ tài nguyên **và** đến đích.
- **OR:** một trong các phương án là đủ, như đạt điểm mục tiêu **hoặc** hoàn tất nhiệm vụ đặc biệt.
- **Thứ tự:** A phải xảy ra trước B, như kích hoạt máy phát rồi mới mở cổng.
- **Duy trì:** giữ một vùng liên tục trong khoảng thời gian quy định, không chỉ chạm vào một lần.

Không thay một yêu cầu duy trì bằng tổng thời gian rời rạc nếu luật không cho phép. Cũng không coi cờ `hasOpenedGate` của lần thử trước là bằng chứng hoàn tất trong phiên mới.

### 3.2. Điều kiện thua

Điều kiện thua xác nhận rằng phiên kết thúc với thất bại theo luật đã công bố. Ví dụ:

```text
LOSS(state) = state.stepsLeft == 0 AND NOT WIN(state)
```

Một lỗi thao tác chưa chắc là thua. Bước đi ra ngoài bản đồ có thể bị từ chối và không mất ngân sách. Một trạng thái chưa biết cũng chưa chắc là thua: khi đang chờ máy chủ xác nhận, giao diện cần biểu thị chờ thay vì tự gán kết quả.

Cần phân biệt **khó hoàn thành** với **đã có điều kiện thua**. Người chơi có thể tự nhận ra mình không đủ bước để đi tới trạm trước khi bộ đếm về 0. Nếu thiết kế chưa có luật “không còn khả năng hoàn thành thì kết thúc sớm”, hệ thống không nên âm thầm thêm luật ấy. Có thể cảnh báo hoặc cho bỏ lượt; kết thúc sớm cần một quyết định thiết kế riêng và bằng chứng rằng phép đánh giá khả thi là đúng.

### 3.3. Kết thúc không bắt buộc đồng nghĩa với thua

| Loại kết thúc | Cần chốt điều gì? | Điều không được suy ra tự động |
| --- | --- | --- |
| Thắng | Mục tiêu và kết quả của đúng phiên đã được xác nhận | Mọi nhiệm vụ phụ đều hoàn tất |
| Thua | Một điều kiện thất bại đã có hiệu lực | Người chơi đã hiểu vì sao thua |
| Hòa | Quy tắc hòa cụ thể được thỏa | Cứ không có người thắng thì là hòa |
| Chủ động bỏ lượt | Người chơi xác nhận bỏ phiên đang chạy | Luôn phải tính như một trận thua cạnh tranh |
| Hủy phiên | Phiên không được tiếp tục theo quy ước sản phẩm | Phải cấp thưởng hoặc ghi thành tích |
| Lỗi cần khôi phục | Dữ liệu hoặc kết nối chưa đủ để chốt kết quả | Có thể tùy ý gán thắng/thua cho nhanh |

Ví dụ một màn đơn có thể ghi `ABANDONED` khi người chơi chọn “Bỏ lượt”. Một trò chơi thi đấu có thể quy định đầu hàng là thua. Hai cách đều có thể phù hợp, nhưng cần ghi rõ chứ không dùng chung một mặc định cho mọi chế độ.

Dừng ứng dụng, tạm dừng mô phỏng và kết thúc phiên cũng khác nhau. Đóng cửa sổ có thể lưu một lượt chưa xong để tiếp tục; nút “Bỏ lượt” có thể chốt không thể tiếp tục. Hành vi của nút phải khớp với tên gọi và lời xác nhận.

## 4. Chọn thời điểm đánh giá và thứ tự ưu tiên

### 4.1. Kiểm tra một ảnh chụp trạng thái nhất quán

Trong một bước xử lý, nên có trình tự rõ:

1. Kiểm tra phiên còn được nhận hành động không.
2. Xác thực hành động có hợp lệ trong trạng thái hiện tại không.
3. Áp dụng di chuyển, chi phí và các thay đổi liên quan.
4. Cập nhật tiến độ mục tiêu từ kết quả vừa áp dụng.
5. Đánh giá các điều kiện kết thúc trên cùng trạng thái sau cập nhật.
6. Chốt tối đa một kết quả; sau đó phát phản hồi.

Nếu kiểm tra hết bước trước khi nhặt vật phẩm ở đích, một bước hoàn tất hợp lệ có thể bị gán thua. Nếu âm thanh nhặt pin tự tăng tiến độ sau khi logic kết thúc đã chạy, hình ảnh và kết quả sẽ lệch nhau.

Không có một thứ tự ưu tiên đúng cho mọi game. Điều bắt buộc là nhóm chọn thứ tự, thể hiện nó trong luật và kiểm chứng đúng thứ tự đó.

### 4.2. Viết bảng quyết định cho tình huống đồng thời

Giả sử thiết kế cho phép thắng ở bước hợp lệ cuối cùng:

| Phiên trước bước | Hành động | Trạng thái sau cập nhật | Quyết định |
| --- | --- | --- | --- |
| Đang chạy | Di chuyển hợp lệ | Đủ pin tại trạm, còn 1 bước | Thắng |
| Đang chạy | Di chuyển hợp lệ | Đủ pin tại trạm, còn 0 bước | Thắng; ưu tiên hoàn tất trên bước cuối |
| Đang chạy | Di chuyển hợp lệ | Chưa đủ điều kiện giao, còn 0 bước | Thua do hết bước |
| Đang chạy | Ra ngoài bản đồ | Không đổi trạng thái | Từ chối, không tính là một bước |
| Đang chạy | Xác nhận bỏ lượt | Không áp dụng thêm bước di chuyển | Kết thúc loại `ABANDONED` |
| Đã kết thúc | Bất kỳ đầu vào chơi tiếp nào | Không đổi trạng thái phiên | Từ chối, không phát kết quả lần nữa |

Cụm từ “đúng lúc hết giờ” cũng cần một quy ước tương đương nếu thêm đồng hồ. Phải chốt đồng hồ tính thời gian mô phỏng hay thời gian thực; dừng khi pause hay không; đánh giá hành động tại thời điểm nào; biên bằng hạn còn hợp lệ hay đã hết hạn. Đếm bằng số khung hình mà không đổi về thời gian sẽ khiến thời lượng phụ thuộc tốc độ vẽ.

Ví dụ một biến thể có hạn tại tick 600 có thể nhận hành động được xác nhận ở tick nhỏ hơn 600, rồi chốt hết giờ ở tick 600. Đây là **một lựa chọn thiết kế**, không phải chuẩn chung. Nếu chọn cho phép ở tick 600, phép so sánh và ca kiểm thử phải đổi tương ứng. Đừng quyết định bằng callback nào tình cờ chạy trước.

### 4.3. Tách kết quả logic khỏi phần trình bày kết quả

Có thể coi phiên có hai trạng thái logic lớn: `running` và `ended`. Trong `ended`, dữ liệu `outcome` ghi loại kết quả và lý do. Hiệu ứng chiến thắng, bảng điểm, âm nhạc và nút chơi lại là cách trình bày sau quyết định.

```mermaid
flowchart TD
    A["Nhận hành động"] --> B{"Phiên còn đang chạy?"}
    B -->|Không| C["Từ chối đầu vào, giữ kết quả"]
    B -->|Có| D{"Hành động hợp lệ?"}
    D -->|Không| E["Phản hồi từ chối, không tiêu hao bước"]
    D -->|Có| F["Cập nhật vị trí, chi phí và tiến độ"]
    F --> G{"Đủ pin tại trạm?"}
    G -->|Có| H["Chốt thắng một lần"]
    G -->|Không| I{"Đã hết bước?"}
    I -->|Có| J["Chốt thua một lần"]
    I -->|Không| K["Giữ phiên đang chạy"]
    H --> L["Giao diện trình bày kết quả"]
    J --> L
```

Sơ đồ mô tả đường di chuyển; lệnh bỏ lượt là một nhánh kết thúc riêng trước cập nhật di chuyển. Phần ví dụ sau triển khai cả hai nhánh. Bản thân sơ đồ không yêu cầu dùng một engine cụ thể hay thay thế mô hình chi tiết của toàn game.

## 5. Ví dụ hoàn chỉnh: lõi luật cho màn “Trạm Đèn”

### 5.1. Bối cảnh và đặc tả

Đây là nguyên mẫu học tập tự xây dựng, không có đồ họa hoặc mạng. Người chơi mang hai viên pin tới trạm bằng cách đi trên một hàng gồm năm ô:

```text
Vị trí:       0       1       2       3       4
Ban đầu:   Người    Pin       .      Pin    Trạm
```

Luật của một lần thử:

- Bắt đầu ở ô 0; pin ở ô 1 và 3; mặc định có sáu bước.
- `left` hoặc `right` di chuyển đúng một ô nếu còn trong miền 0–4.
- Một lần di chuyển hợp lệ tiêu tốn một bước; đến ô có pin thì tự thu pin một lần.
- Đi ra ngoài miền, đầu vào không nhận biết và đầu vào sau kết thúc đều không tiêu hao bước.
- Thắng khi ở ô 4 và không còn pin trên đường. Thu đủ pin ở ô 3 **chưa** thắng.
- Nếu bước vừa thực hiện đưa số bước về 0, vẫn xét thắng trước; không thắng thì thua do hết bước.
- `quit` chỉ có hiệu lực khi còn đang chạy; chốt `ABANDONED`, không chốt `LOSS`.
- Một lần thử đã kết thúc không được sửa tiếp. Chơi lại tạo một trạng thái mới với mã phiên mới.

Không có thao tác thả pin, kẻ địch, vật lý, thời gian thực hoặc lưu máy chủ trong ví dụ. Việc đi qua ô trạm nhưng chưa đủ pin không chốt thua; phiên có thể tiếp tục nếu còn bước. Trên bố trí đơn giản này, đường đi thẳng tới trạm đã đi qua cả hai viên pin; điều kiện đủ pin vẫn được ghi tường minh để không lẫn tiến độ và nơi xác nhận.

### 5.2. JavaScript tự chứa

Lưu đoạn dưới thành một tệp `.js` và chạy bằng Node.js, hoặc dán vào bảng điều khiển JavaScript phù hợp. Đoạn mã không phụ thuộc DOM, package hay engine. Hàm `step` nhận ảnh chụp trạng thái và một hành động; trả trạng thái mới cùng danh sách sự kiện để phần hiển thị sử dụng. Những đối tượng trạng thái do ví dụ tạo ra được đóng băng để tránh bên ngoài sửa nhầm.

```javascript
"use strict";

function sealState(s) {
  return Object.freeze({
    ...s,
    remainingCells: Object.freeze([...s.remainingCells]),
    outcome: s.outcome ? Object.freeze({ ...s.outcome }) : null
  });
}

function createGame(runId, maxSteps = 6) {
  if (typeof runId !== "string" || runId.trim() === "") {
    throw new TypeError("runId must be a non-empty string");
  }
  if (!Number.isSafeInteger(maxSteps) || maxSteps < 1) {
    throw new RangeError("maxSteps must be a positive safe integer");
  }
  return sealState({
    runId,
    phase: "running",
    x: 0,
    stepsLeft: maxSteps,
    remainingCells: [1, 3],
    outcome: null
  });
}

function step(s, action) {
  const reject = reason => ({
    state: s, events: [], accepted: false, reason
  });

  // Kết quả của một phiên là bất biến sau lần chốt đầu tiên.
  if (s.phase !== "running") return reject("run_ended");

  const events = [];
  function finish(base, kind, reason) {
    const outcome = { kind, reason };
    const state = sealState({ ...base, phase: "ended", outcome });
    events.push({ type: "RunEnded", runId: s.runId, outcome });
    return { state, events, accepted: true, reason };
  }

  if (action === "quit") {
    return finish(s, "ABANDONED", "player_quit");
  }
  if (action !== "left" && action !== "right") {
    return reject("unknown_action");
  }

  const nextX = s.x + (action === "right" ? 1 : -1);
  if (nextX < 0 || nextX > 4) return reject("outside_board");

  const picked = s.remainingCells.includes(nextX);
  const next = {
    ...s,
    x: nextX,
    stepsLeft: s.stepsLeft - 1,
    remainingCells: s.remainingCells.filter(x => x !== nextX)
  };
  events.push({ type: "PlayerMoved", from: s.x, to: nextX });
  if (picked) events.push({ type: "BatteryPicked", at: nextX });

  // Cả hai điều kiện đọc cùng trạng thái SAU di chuyển và thu pin.
  const delivered = next.x === 4 && next.remainingCells.length === 0;
  if (delivered) return finish(next, "WIN", "delivery_complete");
  if (next.stepsLeft === 0) {
    return finish(next, "LOSS", "steps_exhausted");
  }
  return {
    state: sealState(next), events, accepted: true, reason: "move_applied"
  };
}

function play(runId, maxSteps, actions) {
  let state = createGame(runId, maxSteps);
  const events = [];
  for (const action of actions) {
    const result = step(state, action);
    state = result.state;
    events.push(...result.events);
  }
  return { state, events };
}

function check(condition, message) {
  if (!condition) throw new Error(message);
}

const right4 = ["right", "right", "right", "right"];

// Đủ pin ở ô 3 nhưng chưa giao tới trạm.
const progress = play("progress", 6, right4.slice(0, 3));
check(progress.state.remainingCells.length === 0, "two batteries picked");
check(progress.state.x === 3, "still before station");
check(progress.state.phase === "running", "collection is not delivery");

// Hoàn tất đúng bước cuối vẫn thắng theo luật đã chọn.
const finalStep = play("last-step", 4, right4);
check(finalStep.state.stepsLeft === 0, "last step consumed");
check(finalStep.state.outcome.kind === "WIN", "win has priority here");

// Thu đủ pin không cứu được lần thử hết bước trước trạm.
const exhausted = play("exhausted", 3, right4);
check(exhausted.state.x === 3, "fourth command rejected after ending");
check(exhausted.state.outcome.kind === "LOSS", "delivery not completed");

// Biên trái bị từ chối, không biến thành một bước đã tiêu hao.
const start = createGame("boundary", 6);
const outside = step(start, "left");
check(!outside.accepted, "outside movement rejected");
check(outside.state === start, "rejection keeps original snapshot");
check(outside.state.stepsLeft === 6, "rejection costs no step");

// Bỏ lượt và thua là hai loại kết quả khác nhau trong màn này.
const abandoned = play("abandoned", 6, ["right", "quit", "right"]);
check(abandoned.state.outcome.kind === "ABANDONED", "not a loss");
check(abandoned.state.x === 1, "movement after quit ignored");

// Không phát lại RunEnded khi đầu vào đến muộn.
const afterEnd = step(finalStep.state, "right");
check(afterEnd.state === finalStep.state, "result stays immutable");
check(afterEnd.events.length === 0, "no second terminal event");
check(finalStep.events.filter(e => e.type === "RunEnded").length === 1,
      "one terminal event in accepted sequence");

// Chơi lại tạo phiên mới, không làm sống lại kết quả cũ.
const replay = createGame("replay", 6);
check(replay.phase === "running" && replay.outcome === null, "new run");
check(finalStep.state.outcome.kind === "WIN", "old run unchanged");

console.log("PASS: progress, last-step win, loss, boundary, quit and replay");
```

Kết quả kiểm chứng mong đợi là một dòng bắt đầu bằng `PASS`. Đây là phép kiểm tra lõi luật, không chứng minh người chơi đã hiểu giao diện hay game có hiệu năng đạt yêu cầu.

### 5.3. Đọc dấu vết thay vì chỉ nhìn dòng kết quả

Với `maxSteps = 4` và bốn hành động `right`:

| Sau hành động | Vị trí | Pin còn trên đường | Bước còn | Pha | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo | 0 | 1, 3 | 4 | `running` | Chưa có |
| `right` thứ nhất | 1 | 3 | 3 | `running` | Chưa có |
| `right` thứ hai | 2 | 3 | 2 | `running` | Chưa có |
| `right` thứ ba | 3 | Không còn | 1 | `running` | Chưa có: cần đến trạm |
| `right` thứ tư | 4 | Không còn | 0 | `ended` | `WIN`, `delivery_complete` |

Với ngân sách ba bước, phiên kết thúc ở ô 3. Lệnh thứ tư trong danh sách đầu vào được hàm `play` gửi tới `step`, nhưng bị từ chối vì phiên đã kết thúc; nó không làm người chơi đi tiếp tới ô 4. Điều này quan trọng vì hàng đợi đầu vào hoặc một callback cũ có thể vẫn tồn tại sau thời điểm chốt.

### 5.4. Vì sao tổ chức như vậy?

1. **Một trạng thái kết thúc, một dữ liệu kết quả.** Không có hai cờ độc lập `won = true` và `lost = true` cùng bật. `phase` trả lời còn được chơi không; `outcome` trả lời kết quả đã chốt là gì.
2. **Tiến độ có một nguồn dữ liệu.** Danh sách pin còn lại quyết định đã thu đủ chưa. Không đồng thời giữ một bộ đếm có thể tăng lặp khi đi qua ô cũ.
3. **Chọn thứ tự ưu tiên ngay trong điểm chốt.** Cùng biến `next` được xét giao hàng trước hết bước. Người đọc có thể đối chiếu trực tiếp với bảng quyết định.
4. **Phản hồi là đầu ra, không là nguyên nhân cấp kết quả.** `BatteryPicked` dùng cho hình ảnh hoặc âm thanh; kết quả được tính trước khi một hiệu ứng bất kỳ hoàn thành.
5. **Lượt mới không kế thừa cờ kết thúc cũ.** `createGame` khởi tạo toàn bộ dữ liệu phiên. Trong sản phẩm thật, nơi tạo mã phiên phải bảo đảm mã đủ phân biệt; hàm này chỉ kiểm tra chuỗi không rỗng, không tự bảo đảm mã duy nhất trên toàn hệ thống.

Mẫu trả trạng thái mới cũng có giới hạn: nếu hai nơi cùng giữ một ảnh chụp cũ rồi cùng gọi `step`, chúng có thể cùng tạo một sự kiện kết thúc cho hai nhánh trạng thái khác nhau. Trong nguyên mẫu này, hàm `play` là nơi duy nhất giữ trạng thái hiện hành. Khi tích hợp engine hoặc mạng, cần tiếp tục giữ một nơi có thẩm quyền áp dụng hành động tuần tự; `Object.freeze` không tự giải quyết cạnh tranh cập nhật hoặc gửi lặp qua mạng.

## 6. Kiểm tra tính đầy đủ trước khi thêm hiệu ứng

### 6.1. Viết các bất biến đơn giản

Trong ví dụ, những điều sau phải luôn đúng với trạng thái do lõi luật tạo ra:

- Vị trí là một số nguyên trong miền 0–4.
- Số bước không âm.
- Mỗi viên pin chỉ được thu một lần; pin đã thu không tự xuất hiện lại khi đi ngược.
- `running` đi kèm `outcome = null`; `ended` đi kèm một kết quả cụ thể.
- Sau kết thúc, đầu vào chơi tiếp không đổi dữ liệu của chính phiên đó.
- Mỗi chuỗi áp dụng tuần tự hợp lệ chỉ phát tối đa một `RunEnded`.

Các bất biến bổ sung cho điều kiện thắng chứ không thay thế nó. Một trạng thái có thể hoàn toàn hợp lệ nhưng vẫn chưa đạt mục tiêu.

### 6.2. Các ca biên cần đặt câu hỏi

| Ca cần thử | Câu hỏi thiết kế phải trả lời |
| --- | --- |
| Thắng đúng bước cuối | Xét hoàn tất trước hay sau thất bại? |
| Đạt một phần mục tiêu rồi hết bước | Dữ liệu nào chứng minh chưa đủ? |
| Cùng sự kiện va chạm được báo hai lần | Có phát hai kết quả hoặc tăng tiến độ hai lần không? |
| Bỏ lượt trong lúc hiệu ứng kết quả đang chạy | Phiên đã kết thúc thì nút này còn tác dụng gì? |
| Chơi lại rồi callback phiên cũ quay về | Có nhận diện đúng phiên và từ chối callback cũ không? |
| Tạm dừng tại sát hạn | Đồng hồ nào tiếp tục, đồng hồ nào dừng? |
| Đồng thời đạt mục tiêu và nhận sát thương cuối | Luật ưu tiên có được người chơi hiểu và mã hóa giống nhau không? |

Không cần nhét tất cả biến thể vào nguyên mẫu đầu tiên. Cần biết điều nào đã có luật, điều nào bị loại khỏi phạm vi và điều nào chưa được quyết định. Một câu “mọi trường hợp còn lại thì game over” thường che mất cả ba loại.

### 6.3. Dữ liệu để giải thích kết quả

Một thông báo hữu ích nên nối nguyên nhân với hành động tiếp theo:

- “Đã giao đủ hai pin tại trạm. Hoàn thành sau bốn bước.”
- “Hết bước ở ô 3. Bạn đã thu đủ pin nhưng chưa đến trạm.”
- “Bạn đã bỏ lần thử này. Bắt đầu lượt mới sẽ đặt lại vị trí và pin.”

Đừng chỉ đổi màu màn hình rồi kỳ vọng người chơi suy ra lý do. Dùng chữ và thông tin trạng thái để giúp họ hiểu vì sao hệ thống chốt kết quả. Nếu ghi nhận số bước, điểm hoặc phần thưởng, lấy dữ liệu từ kết quả đã được xác nhận, không từ một nhãn giao diện còn sót lại.

## 7. Mở rộng sang nhiều người mà không đổi nghĩa của kết quả

Ở chế độ hợp tác, mục tiêu có thể thuộc cả đội nhưng dữ liệu cá nhân vẫn khác nhau. “Đội hoàn tất màn” không mặc nhiên nghĩa là mọi người đều đã tới đích nếu luật chỉ cần một thành viên kích hoạt trạm. Hãy chốt phạm vi mục tiêu, vai trò người vắng mặt và điều kiện ai được tính tham gia.

Ở chế độ đối kháng, kết quả thường phải tách thành:

- Kết quả phiên chung: đã hoàn tất hay bị hủy; lý do kết thúc.
- Kết quả từng người hoặc từng đội: thắng, thua, hòa, không được xếp hạng theo luật.

Một sự kiện hết giờ có thể dẫn tới người thắng theo điểm, một trận hòa hoặc một vòng phụ. Nó không tự có nghĩa “tất cả đều thua”. Một người mất kết nối có thể đang trong thời gian cho phép nối lại; chưa đủ dữ liệu để phía máy khách tự tuyên bố kết quả cuối.

Nguyên tắc giữ nguyên là: **một nơi có thẩm quyền áp dụng luật và chốt kết quả của phiên**. Trong bản đơn cục bộ, đó có thể là bộ điều phối màn. Trong bản trực tuyến có máy chủ làm trọng tài, máy khách nhận kết quả từ máy chủ và hiển thị, không lấy thời điểm hoạt ảnh trên từng thiết bị làm mốc quyết định ai thắng. Bài này chưa triển khai giao thức mạng hay cơ chế phục hồi; chỉ xác định ranh giới trách nhiệm cần giữ khi mở rộng.

## Lỗi thường gặp và cách sửa

| Cách làm | Vấn đề thực tế | Hướng điều chỉnh |
| --- | --- | --- |
| Ghi “thu đủ hai pin là xong”, nhưng giao diện yêu cầu về trạm | Mục tiêu, mã và thông báo mô tả ba luật khác nhau | Chốt một mệnh đề có cả số pin lẫn vị trí xác nhận |
| Dùng `if (win) finishWin(); if (lose) finishLoss();` để cả hai nhánh tự phát kết quả | Bước cuối có thể mở hai màn hoặc ghi hai thống kê | Một bộ giải quyết kết quả với thứ tự ưu tiên tường minh |
| Chỉ tắt nút khi kết thúc | Callback, phím tắt hoặc đầu vào hàng đợi vẫn sửa trạng thái | Chặn ngay tại điểm áp dụng hành động, không chỉ ở giao diện |
| Đợi hoạt ảnh nhặt xong mới quyết định đủ vật phẩm | Độ dài hiệu ứng hoặc pause làm đổi luật thắng | Ghi tiến độ trong logic; hiệu ứng nhận sự kiện đã xác nhận |
| Mọi cách thoát màn đều tính là thua | Người chơi có thể bị ghi thất bại dù phiên chưa bắt đầu hoặc cần khôi phục | Phân biệt kết quả cạnh tranh, bỏ lượt và hủy/lỗi theo chế độ |
| Chơi lại bằng cách chỉ đặt lại vị trí | Pin, kết quả hoặc cờ tạm của phiên cũ bị mang sang | Khởi tạo đầy đủ trạng thái phiên mới và phân biệt mã phiên |

## Bài thực hành

### Bài 1. Viết mệnh đề thay vì nhãn chung chung

Một màn có mục tiêu “đưa hai robot tới cổng”. Robot A và B bắt đầu ở hai khu khác nhau. Tại thời điểm chốt, cả hai phải còn hiện diện ở cổng; chỉ từng chạm cổng trước đó không đủ. Có một chìa khóa, chỉ cần một robot đang ở cổng mang nó. Một lần thử có ngân sách 12 hành động hợp lệ cho cả hai robot. Luật cho phép hoàn tất ở hành động cuối; người chơi bỏ lượt thì ghi `ABANDONED`.

Hãy nêu:

- Dữ liệu tối thiểu để kiểm tra hoàn tất và hết ngân sách.
- Mệnh đề thắng, mệnh đề thua do hết hành động và cách xử lý bỏ lượt.
- Kết quả khi A đã tới cổng với chìa khóa, B chưa tới, ngân sách còn 0.
- Kết quả khi B đến cổng ở hành động cuối và A vẫn ở đó với chìa khóa.

### Bài 2. Đọc chuỗi hành động có đi ngược

Dùng đúng luật “Trạm Đèn”, ngân sách sáu bước. Chuỗi hành động là:

```text
right, right, left, right, right, right, left
```

Lập bảng vị trí, pin còn lại, bước còn, pha và kết quả sau mỗi hành động. Đếm số sự kiện `BatteryPicked` và `RunEnded`. Giải thích vì sao đi qua ô 1 lần nữa không tạo thêm pin và vì sao lệnh cuối có thể bị từ chối.

### Bài 3. Chốt quy tắc sát hạn

Một biến thể phòng giải đố hợp tác dùng thời gian mô phỏng theo tick. Hạn là đầu tick 600; nếu mục tiêu chưa hoàn tất khi bước vào tick này thì chốt `LOSS` với lý do `deadline_reached`. Tạm dừng sẽ dừng tick mô phỏng. Hành động hợp lệ phải được bộ điều phối xác nhận ở tick nhỏ hơn 600; nhận thông điệp ở máy khách không phải là xác nhận. Có hai ca độc lập:

- Ca A: hành động mở cổng được xác nhận ở tick 599; thông báo hiển thị đến máy khách ở tick 602.
- Ca B: thông điệp được máy khách gửi ở tick 599 nhưng chỉ được bộ điều phối xác nhận ở tick 600; trước đó mục tiêu chưa hoàn tất.

Hãy viết kết quả của từng ca và lý do. Nêu hai dấu vết nên lưu để giải thích tranh chấp; không gộp dữ kiện hai ca thành một phiên.

### Bài 4. Thiết kế điều kiện duy trì và bảng nghiệm thu

Phòng “Hai công tắc” yêu cầu cả hai công tắc được giữ đồng thời trong **ba tick mô phỏng liên tiếp**. Bộ điều phối gửi đúng một ảnh chụp hợp lệ cho mỗi tick 1, 2, 3, 4. Ban đầu `lastTick = 0`, `streak = 0`, pha đang chạy, chưa có kết quả. Ảnh chụp có `bothHeld = true` thì tăng chuỗi liên tiếp một đơn vị; nếu false thì đặt chuỗi về 0. Sau cập nhật, đạt chuỗi 3 thì thắng; nếu chưa thắng và vừa xử lý tick 4 thì thua. Lệnh bỏ lượt khi còn chạy tạo `ABANDONED`. Không có tạm dừng hoặc mạng trong bài này.

Chỉ nhận tick bằng `lastTick + 1` trong miền 1–4. Tick trùng, tick nhảy cóc và mọi đầu vào sau khi đã kết thúc bị từ chối, không đổi trạng thái hay phát kết quả lần nữa.

Ba ca độc lập có `bothHeld` ở tick 1–4 như sau:

| Ca | Tick 1 | Tick 2 | Tick 3 | Tick 4 |
| --- | --- | --- | --- | --- |
| A | true | true | false | true |
| B | false | true | true | true |
| C | true | true | true | true |

Nộp: (1) bảng chuỗi liên tiếp và kết quả sau từng tick của cả ba ca; (2) trình tự kiểm tra để không cộng dồn thời gian rời rạc, không xử lý tick trùng và vẫn thắng đúng tick hạn; (3) kết quả của ba phép thử độc lập: gửi lặp tick 2 sau khi đã xử lý tick 2 của ca A, gửi thẳng tick 3 từ trạng thái khởi tạo, và gửi tick 4 sau khi ca C đã thắng. Mỗi ca bắt đầu từ trạng thái mới, không dùng kết quả ca trước.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Cần trạng thái vị trí hoặc cờ ở cổng của từng robot, người đang giữ chìa khóa hoặc trạng thái chìa ở cổng, ngân sách chung và pha/kết quả phiên. Một mô hình đã chốt có thể dùng `A_at_gate AND B_at_gate AND key_at_gate` cho thắng. Sau khi áp dụng hành động và cập nhật vị trí/chìa, xét thắng trước; nếu không thắng và `actionsLeft == 0` thì thua. Lệnh bỏ lượt hợp lệ khi còn chạy tạo `ABANDONED`. A tới cùng chìa nhưng B chưa tới và hết ngân sách là thua vì thiếu B. B tới ở hành động cuối với A và chìa vẫn ở cổng là thắng. Điều kiện cùng hiện diện ở thời điểm chốt lấy trực tiếp từ đề; không dùng cờ “đã từng chạm cổng” vì cờ ấy có thể đúng khi một robot đã rời đi.

**Bài 2.** Dấu vết của đúng một lần thử:

| Hành động | Vị trí | Pin còn trên đường | Bước còn | Pha | Kết quả |
| --- | --- | --- | --- | --- | --- |
| Khởi tạo | 0 | 1, 3 | 6 | running | Chưa có |
| 1. right | 1 | 3 | 5 | running | Chưa có |
| 2. right | 2 | 3 | 4 | running | Chưa có |
| 3. left | 1 | 3 | 3 | running | Chưa có |
| 4. right | 2 | 3 | 2 | running | Chưa có |
| 5. right | 3 | Không còn | 1 | running | Chưa có |
| 6. right | 4 | Không còn | 0 | ended | WIN |
| 7. left | 4 | Không còn | 0 | ended | WIN, không đổi |

Pin ở ô 1 đã được xóa khỏi danh sách sau hành động 1 nên hành động 3 không thu lại. Hành động 6 giao đủ pin tại trạm và thắng dù còn 0 bước vì luật xét hoàn tất trước hết ngân sách. Hành động 7 bị chặn ngay tại đầu hàm, không phát sự kiện. Tổng là hai sự kiện `BatteryPicked` và một `RunEnded`.

**Bài 3.** Ca A thắng vì việc hoàn tất được xác nhận trước hạn; hiển thị muộn không làm đổi kết quả logic. Ca B không được dùng hành động đó để hoàn tất vì thời điểm xác nhận không nhỏ hơn 600; theo quy ước, chốt LOSS với lý do `deadline_reached` khi bước vào tick 600. Nên lưu mã phiên cùng thời điểm bộ điều phối xác nhận hành động và thời điểm/chứng cứ chốt kết quả. Thời điểm gửi/nhận có ích chẩn đoán độ trễ, nhưng không thay mốc có thẩm quyền đã chọn. Nếu muốn dùng quy tắc nhận theo thời điểm gửi, phải thiết kế lại việc xác minh thời gian và ca biên, không âm thầm áp dụng riêng cho Ca B.

**Bài 4.** `streak` đo đoạn liên tục đang kéo dài, không đo tổng số tick có cả hai người giữ công tắc:

| Ca | Sau tick 1 | Sau tick 2 | Sau tick 3 | Sau tick 4 |
| --- | --- | --- | --- | --- |
| A | 1, đang chạy | 2, đang chạy | 0, đang chạy | 1, LOSS |
| B | 0, đang chạy | 1, đang chạy | 2, đang chạy | 3, WIN |
| C | 1, đang chạy | 2, đang chạy | 3, WIN | Bị từ chối; vẫn 3, WIN |

Một trình tự đủ rõ là: kiểm tra pha đang chạy → nếu là bỏ lượt thì chốt ABANDONED → kiểm tra tick nguyên trong miền 1–4 và bằng `lastTick + 1`, dữ kiện `bothHeld` phải là boolean → cập nhật `lastTick` → tăng `streak` nếu cùng giữ, nếu không thì đặt 0 → xét `streak >= 3` để chốt WIN → nếu chưa thắng và tick bằng 4 thì chốt LOSS → còn lại giữ pha đang chạy. Chỉ nhánh chuyển sang kết thúc phát một sự kiện kết quả; từ chối thì trả lại trạng thái cũ.

- Tick 2 lặp ở ca A bị từ chối: sau lần đầu, `lastTick = 2` và `streak = 2`; không tăng thành 3 và không thắng sớm.
- Gửi tick 3 ngay từ ban đầu bị từ chối: tick được mong đợi là 1, nên trạng thái vẫn `lastTick = 0`, `streak = 0`, đang chạy.
- Tick 4 sau chiến thắng ca C bị từ chối ngay ở kiểm tra pha. Kết quả WIN không đổi và không có sự kiện kết quả thứ hai.

Ca A cho thấy tổng ba tick true không đủ khi bị ngắt ở tick 3. Ca B kiểm tra ưu tiên thắng trước hết hạn; ca C kiểm tra khóa kết quả sau khi hoàn tất sớm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “đã thu đủ vật phẩm” có thể là tiến độ đúng nhưng chưa phải điều kiện thắng?
2. Một phiên đã kết thúc nhưng không có người thắng có nhất thiết là thua hoặc hòa không? Nêu cách phân biệt.
3. Vì sao hai phép kiểm tra thắng và thua cần đọc cùng một ảnh chụp trạng thái sau cập nhật?
4. Nếu giao diện đã vô hiệu hóa nút nhưng lệnh cũ vẫn nằm trong hàng đợi, phải bảo vệ kết quả ở đâu? Vì sao?
5. `Object.freeze` có bảo đảm hai nơi cùng xử lý một ảnh chụp cũ chỉ tạo đúng một kết quả trên toàn hệ thống không?
6. Trong điều kiện giữ vùng ba tick liên tiếp, vì sao tổng số tick ở trong vùng không thể thay cho độ dài chuỗi đang duy trì?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Luật có thể yêu cầu thêm vị trí xác nhận, thứ tự hoặc điều kiện duy trì. Ở “Trạm Đèn”, đủ pin tại ô 3 mới là tiến độ; điều kiện thắng cần đủ pin và có mặt ở ô 4.
2. Không. Bỏ lượt, hủy phiên hoặc lỗi chờ khôi phục không tự trở thành kết quả cạnh tranh. Cần đọc loại kết thúc và quy ước của chế độ: một chế độ có thể coi đầu hàng là thua, nhưng không áp dụng mặc định ấy cho mọi lần thoát màn.
3. Nếu một nhánh đọc trước khi trừ bước còn nhánh khác đọc sau khi thu vật phẩm, hai nhánh đang xét những thời điểm khác nhau. Dùng cùng trạng thái sau cập nhật rồi áp dụng ưu tiên đã chọn giúp chốt một kết quả nhất quán, kể cả khi hoàn tất ở bước cuối.
4. Chặn tại nơi có thẩm quyền áp dụng hành động, trước mọi phép cập nhật. Vô hiệu hóa nút chỉ chặn một đường vào giao diện; callback, phím tắt và lệnh đã xếp hàng vẫn có thể gọi logic.
5. Không. Nó ngăn sửa trực tiếp đối tượng đã đóng băng, nhưng hai bên vẫn có thể tạo hai trạng thái mới từ cùng dữ liệu cũ. Cần một nơi giữ trạng thái hiện hành và tuần tự hóa việc áp dụng hành động; giải pháp gửi lặp hoặc cạnh tranh cập nhật phải được thiết kế riêng khi mở rộng.
6. Tổng số tick vẫn tăng qua các đoạn bị ngắt, trong khi điều kiện liên tiếp phải đặt chuỗi về 0 khi rời vùng. Ca A của Bài 4 có ba tick true nhưng chuỗi cuối chỉ dài một tick, nên không đạt mục tiêu.

</details>

## Checklist nghiệm thu luật kết thúc

- [ ] Ghi rõ kết quả thuộc một lần thử, màn, nhiệm vụ hay toàn chiến dịch.
- [ ] Phân biệt dữ liệu tiến độ với toàn bộ mệnh đề thắng, gồm nơi xác nhận nếu có.
- [ ] Chốt loại kết thúc và lý do riêng cho thắng, thua, bỏ lượt hoặc hủy theo chế độ.
- [ ] Đánh giá thắng và thua trên cùng trạng thái sau cập nhật hợp lệ.
- [ ] Nêu rõ ưu tiên khi đạt mục tiêu cùng lúc hết ngân sách hoặc đến hạn.
- [ ] Từ chối đầu vào không hợp lệ mà không âm thầm tiêu hao tài nguyên.
- [ ] Khóa cập nhật tại lõi luật sau khi đã chốt, kể cả với lệnh hàng đợi hoặc callback muộn.
- [ ] Giữ tiến độ một nguồn để đi lại qua vật phẩm đã thu không tăng lần nữa.
- [ ] Khởi tạo đầy đủ trạng thái và phân biệt phiên mới khi chơi lại.
- [ ] Có ca nghiệm thu cho đường thắng, đường thua, bước cuối, lặp đầu vào và thông báo lý do cho người chơi.

## Ghi nhớ

Một đặc tả kết thúc có thể triển khai được phải chỉ rõ **đơn vị được đánh giá, người được đánh giá, dữ kiện, thời điểm xét và ưu tiên khi nhiều điều kiện cùng xuất hiện**. Mục tiêu cần dẫn hành động; tiến độ cần giúp người chơi nhận ra mình còn thiếu gì; kết quả cuối cần được chốt một lần trên trạng thái nhất quán.

Trước khi thêm bảng điểm hoặc hiệu ứng thắng, hãy tự hỏi: “Người chơi đạt mục tiêu ở bước cuối thì mã có chốt đúng không? Một đầu vào đến sau đó có thể thay đổi kết quả không?” Hai câu hỏi này thường phát hiện khoảng trống luật sớm hơn việc chỉ chơi một đường thắng thuận lợi.

## Tài liệu tham khảo

- [Robert Nystrom — State, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/state.markdown): nguồn của tác giả để tra mô hình trạng thái hữu hạn và cách giới hạn chuyển trạng thái; dùng làm nền cho việc tách pha đang chơi và đã kết thúc.
- [Godot Engine — The main game scene](https://docs.godotengine.org/en/stable/getting_started/first_2d_game/05.the_main_game_scene.html): ví dụ chính thức tổ chức `game_over`, dừng bộ đếm và khởi tạo lần chơi mới. Luật thắng/thua “Trạm Đèn” là quy ước tự xây dựng của bài, không phải luật do Godot quy định.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): cơ chế thông báo sự kiện giữa các thành phần; dùng để tham khảo cách cho giao diện, âm thanh phản ứng với thay đổi đã được logic xác nhận.
