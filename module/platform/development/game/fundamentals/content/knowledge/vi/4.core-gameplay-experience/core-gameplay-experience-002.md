# Phân biệt cơ chế, hành vi phát sinh và trải nghiệm tạo ra

> **Trọng tâm bài học:** phân biệt điều hệ thống quy định, mẫu diễn biến khi chơi và trải nghiệm của người tham gia, rồi nối chúng bằng bằng chứng đúng loại. **Nguyên tắc cốt lõi:** luật chạy đúng hoặc một chiến lược mô phỏng thắng không tự chứng minh người chơi hiểu luật, tìm được chiến lược ấy hay cảm thấy như nhóm dự kiến.

## Mục tiêu học tập

- Phân loại một mô tả thành cơ chế, hành vi quan sát được hoặc trải nghiệm dự kiến, đồng thời chỉ ra căn cứ của cách phân loại.
- Viết một chuỗi giải thích từ thay đổi luật đến khả năng thay đổi cách chơi mà không khẳng định chắc chắn cảm xúc của người chơi.
- Phân biệt phản hồi trình bày với bằng chứng về trải nghiệm, nhất là khi thay đổi hình ảnh, âm thanh hoặc camera.
- Ghi lại dấu vết đủ để nhận diện một hành vi phát sinh thay vì chỉ nêu nhãn như “chơi chiến thuật”.
- Dùng nguyên mẫu nhỏ để so sánh hai cấu hình cơ chế và lập câu hỏi chơi thử cho trải nghiệm muốn kiểm chứng.

Một bản game có thể thực thi đúng mọi luật đã đặc tả nhưng vẫn không tạo ra trải nghiệm mà nhóm mong muốn. Ngược lại, người chơi có thể tìm thấy một cách chơi thú vị mà không ai trong nhóm từng viết thành một tính năng riêng. Muốn giải thích hai tình huống này, cần tách **cái hệ thống quy định**, **cái xảy ra khi chơi** và **cách người tham gia cảm nhận điều xảy ra**.

Bài học sử dụng ba góc nhìn thường được gọi là Mechanics, Dynamics và Aesthetics trong khung MDA. Đây là công cụ phân tích, không phải ba thư mục mã nguồn hay ba công đoạn chỉ làm một lần. Mọi sơ đồ, luật, số liệu và nguyên mẫu “Đường gửi hạt” dưới đây là ví dụ tự xây dựng để luyện phân biệt các góc nhìn, không phải dữ liệu nghiên cứu người chơi đã được thu thập.

## 1. Ba góc nhìn trả lời ba loại câu hỏi

Khung MDA do Robin Hunicke, Marc LeBlanc và Robert Zubek trình bày giúp nối việc thiết kế hệ thống với hoạt động khi chơi và trải nghiệm của người tham gia. Trong bài này, **cơ chế** chỉ những quy tắc, dữ liệu và cách vận hành được thiết kế; **hành vi phát sinh** chỉ các mẫu diễn biến khi cơ chế gặp hành động và bối cảnh thực tế; **trải nghiệm** chỉ phẩm chất mà người chơi cảm nhận, không chỉ vẻ đẹp của hình ảnh. Xem [bài báo gốc của các tác giả](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/) để đối chiếu thuật ngữ.

| Góc nhìn | Câu hỏi làm việc | Ví dụ trong một game vận chuyển | Bằng chứng phù hợp |
| --- | --- | --- | --- |
| Cơ chế — Mechanics | Hệ thống cho phép, cấm, tính toán và trình bày điều gì? | Đi một ô tốn một năng lượng; nghỉ chỉ được ở trạm; giới hạn 12 hành động hợp lệ | Đặc tả luật, cấu hình, mã xử lý, ca kiểm tra |
| Hành vi phát sinh — Dynamics | Khi chơi, các quy tắc đó kết hợp với hành động ra sao? | Người chơi quay lại trạm cũ để giữ dự trữ, hoặc đợi đồng đội trước khi rời nơi tiếp tế | Dấu vết theo thời gian, chuỗi hành động, quan sát nhiều tình huống |
| Trải nghiệm — Aesthetics | Người tham gia thấy việc đó như thế nào? | Cảm giác chủ động lập kế hoạch; hoặc thấy bị buộc làm lại một đường quen thuộc | Lời giải thích của người chơi, quan sát có ngữ cảnh, phản hồi sau tình huống |

Ba cột có liên quan nhưng không thay thế nhau. Bảng log xác nhận người chơi đã quay lại trạm; nó không tự xác nhận họ thích việc quay lại. Một người nói “tôi thấy có chiến thuật” cũng chưa chỉ ra luật cụ thể nào tạo ra cảm nhận đó. Muốn biết nên sửa gì, cần nối lời nói với tình huống và trạng thái của đúng phiên.

### 1.1. Cơ chế không chỉ là một động từ

“Nhảy”, “xây”, “ghép” hay “đổi vật phẩm” mới là tên gọi ngắn. Một cơ chế đủ để phân tích cần có ngữ cảnh: nhảy khi đang đứng hay cả trên không, mất bao nhiêu tài nguyên, có thể hủy không, tiếp đất được ghi nhận lúc nào, thông tin nào người chơi được thấy?

Hai trò chơi cùng có hành động nhảy có thể tạo hành vi khác nhau nếu một trò cho đổi hướng giữa không trung còn trò kia khóa quỹ đạo. Động từ không đổi nhưng khả năng sửa sai đã đổi. Dự đoán “người chơi sẽ cam kết sớm hơn” là giả thuyết về hành vi; “người chơi sẽ thấy căng thẳng hơn” còn là giả thuyết về trải nghiệm.

Ngoài luật nghiệp vụ, nhịp cập nhật, cửa sổ nhận đầu vào, cách camera giới hạn tầm nhìn và cách phát phản hồi cũng có thể là các quyết định thiết kế có tác động tới cách chơi. Không nên gom tất cả phần hiển thị thành một lớp “chỉ trang trí” trước khi xem nó thay đổi thông tin hay khả năng hành động ra sao.

### 1.2. Hành vi phát sinh không nhất thiết là điều bất ngờ

Nhóm có thể dự đoán trước rằng người chơi sẽ tiết kiệm năng lượng trước đoạn dài. Khi mẫu tiết kiệm xuất hiện trong phiên, đó vẫn là hành vi phát sinh từ tương tác giữa luật và người tham gia. “Phát sinh” không buộc phải có nghĩa là “không lập trình viên nào biết trước”.

Cần phân biệt ba điều:

- **Chính sách được viết thẳng:** đối thủ máy luôn lùi lại khi còn một điểm năng lượng. Đây là một thuật toán hành vi đã được quy định.
- **Mẫu diễn biến trong phiên:** nhiều người dành lượt đầu kiểm tra đối thủ rồi mới tiến. Đây là điều cần quan sát hoặc mô phỏng, không chỉ tìm trong một hàm.
- **Một sự kiện đơn lẻ:** người chơi lùi một bước. Chưa đủ dữ kiện để kết luận họ đang dùng chiến thuật bảo toàn năng lượng; có thể họ bấm nhầm.

Một hành vi phức tạp có thể bắt nguồn từ vài luật đơn giản. Ngược lại, một tính năng phức tạp có thể ít được dùng. Số dòng mã và độ phong phú của cách chơi không có quan hệ một-một.

### 1.3. Trải nghiệm không đồng nghĩa với mỹ thuật

Trong ngữ cảnh MDA, Aesthetics không chỉ là phong cách hình ảnh. Người chơi có thể cảm thấy mình đang khám phá, hợp tác, giải được một vấn đề, thể hiện bản thân hoặc vượt qua thử thách. Cùng một mỹ thuật tối giản vẫn có thể phục vụ những trải nghiệm rất khác nhau.

Một tiếng chuông vang khi nhận hạt là **sự kiện phản hồi đã thiết kế**. Việc người chơi dùng tiếng chuông để biết mình không cần nhìn bộ đếm là **cách hành xử quan sát được**. Cảm giác yên tâm rằng hệ thống đã ghi nhận hành động là **trải nghiệm cần kiểm chứng**. Chỉ nói “thêm chuông tạo cảm giác thỏa mãn” đã bỏ qua hai mắt xích cần bằng chứng.

Cảm nhận còn tùy kinh nghiệm, khả năng tiếp cận, thiết bị và mục đích của người chơi. Một đoạn giới hạn thời gian có thể hấp dẫn người muốn thử phản xạ, nhưng cản trở người muốn quan sát cảnh hoặc cần nhiều thời gian đọc. Không thể dùng một tính từ duy nhất thay cho mô tả đối tượng và bối cảnh.

## 2. Nối ba góc nhìn bằng giả thuyết có thể kiểm tra

Khi thiết kế, nhóm thường đi từ trải nghiệm muốn tạo ra tới các điều kiện có thể triển khai. Khi phân tích một bản dựng, có thể đi từ cơ chế đang tồn tại qua diễn biến thực tế tới lời người chơi giải thích. Cả hai chiều đều hữu ích nếu không biến các mũi tên thành lời hứa chắc chắn.

```mermaid
flowchart LR
    A["Trải nghiệm muốn kiểm chứng"] --> B["Giả thuyết về cách chơi"]
    B --> C["Luật và thông tin có thể triển khai"]
    C --> D["Bản dựng và trạng thái ban đầu"]
    D --> E["Người chơi chọn và hành động"]
    E --> F["Dấu vết diễn biến thực tế"]
    F --> G["Quan sát và giải thích của người chơi"]
    G --> H["Giữ hoặc sửa giả thuyết"]
    H --> B
```

Ví dụ, nhóm muốn người chơi **thấy mình lập kế hoạch được**, không chỉ phản ứng theo may rủi:

1. Giả thuyết hành vi: trước khi rời trạm, người chơi sẽ so sánh quãng đường với số năng lượng đang có.
2. Cơ chế dự kiến: hiển thị chi phí mỗi bước, các trạm nghỉ và số năng lượng còn lại; không thay đổi chi phí bí mật giữa đường.
3. Dấu vết cần ghi: vị trí, năng lượng, hành động nghỉ, các lần kiểm tra bản đồ và lời người chơi giải thích lựa chọn.
4. Câu hỏi trải nghiệm: “Lúc rời trạm, bạn nghĩ mình đã có đủ thông tin để quyết định chưa? Bạn dựa vào đâu?”
5. Điều làm giả thuyết yếu đi: người chơi nghỉ theo thói quen mà không hiểu chi phí; hoặc hiểu luật nhưng thấy chỉ có một đường bắt buộc, không có gì đáng cân nhắc.

Không nên đổi ngay thành “hiển thị thanh năng lượng sẽ làm người chơi thích game”. Thanh hiển thị chỉ là một phần của cơ chế thông tin. Nó có thể bị bỏ qua, khó đọc hoặc cho thấy rằng thực ra chẳng có lựa chọn đáng kể nào.

### 2.1. Giữ đúng mức độ chắc chắn của câu

| Câu viết vội | Vấn đề | Cách ghi có thể dùng để làm việc |
| --- | --- | --- |
| Trừ năng lượng tạo căng thẳng | Nhảy từ luật tới cảm xúc | Dự kiến giới hạn năng lượng khiến người chơi kiểm tra đường trước khi đi; cần hỏi họ có thấy áp lực chủ động hay bị phạt bất ngờ |
| Người chơi sợ mất vật phẩm nên quay về | Gán động cơ khi chỉ có đường đi | Log cho thấy quay về ở hai hạt; sau phiên hỏi vì sao không đi tiếp |
| Tăng thưởng làm game vui hơn | Không xác định ai, tình huống nào, vui theo nghĩa gì | Thử xem thưởng mới có làm người chơi chọn nhánh phụ không; hỏi họ thấy đáng cân nhắc hay chỉ bắt buộc làm thêm |
| Bản ít nút không có chiều sâu | Dùng số thao tác thay cho số quyết định | Liệt kê các hoàn cảnh khiến cùng một thao tác đem lại đánh đổi khác nhau |

Một giả thuyết tốt cho phép kết quả không đúng dự đoán. Nếu cứ bất kỳ hành vi nào cũng được diễn giải là “người chơi đã có trải nghiệm mong muốn”, nhóm không còn cách học từ phiên thử.

### 2.2. Một thay đổi có thể tác động nhiều mắt xích

Giảm kích thước bản đồ không chỉ giảm thời gian chạy. Nó có thể làm bớt cơ hội lạc đường, giảm nhu cầu giao tiếp, khiến việc dự trữ ít quan trọng và làm một số kỹ năng không còn đất sử dụng. Tăng thông tin camera cũng có thể giảm bất định đồng thời làm người mới bớt quá tải, tùy cách trình bày.

Bởi vậy, khi nói “chỉ thay đổi một thông số”, cần hiểu rằng **đầu vào thay đổi nhỏ không có nghĩa tác động thiết kế nhỏ**. Phải ghi lại thay đổi nào và theo dõi chuỗi ảnh hưởng hợp lý, thay vì chỉ so sánh điểm số cuối cùng.

## 3. Đọc đúng bằng chứng của từng lớp

### 3.1. Kiểm tra mã trả lời việc hệ thống làm gì

Ca kiểm tra có thể xác nhận di chuyển hợp lệ trừ đúng một năng lượng, nghỉ phục hồi không vượt trần và thắng ở hành động cuối được ưu tiên trước điều kiện hết lượt. Nó giúp đảm bảo cơ chế đang được thử đúng như đặc tả.

Nhưng ca kiểm tra không xác nhận người chơi đã đọc đúng bản đồ, nhận ra trạm hay thấy một quyết định có ý nghĩa. Một chiến lược mô phỏng thắng chỉ chứng minh rằng chuỗi lệnh ấy hợp lệ và đạt mục tiêu dưới giả định của mô hình. Nó không chứng minh người mới sẽ tự nghĩ ra chuỗi lệnh đó.

### 3.2. Dấu vết trả lời diễn biến, không tự trả lời động cơ

Một bảng log hữu ích cho nguyên mẫu nhỏ có thể gồm:

| Trường | Mục đích |
| --- | --- |
| Mã bản dựng và cấu hình | Tránh ghép kết quả của hai bộ luật khác nhau |
| Trạng thái trước hành động | Xác định lựa chọn nào thực sự khả thi |
| Hành động được yêu cầu | Phân biệt ý định đầu vào với kết quả được chấp nhận |
| Hành động có hợp lệ không và lý do | Không biến bấm nhầm hoặc lệnh bị từ chối thành chiến thuật |
| Trạng thái sau hành động | Dựng lại chuỗi diễn biến |
| Thông tin người chơi đã được thấy | Tránh kết luận họ bỏ qua điều mà giao diện chưa hề cho biết |
| Ghi chú quan sát | Gắn câu hỏi phỏng vấn với một tình huống cụ thể |

Đếm lượt nghỉ là một chỉ báo về cách dùng trạm, không phải phép đo trực tiếp “độ sâu chiến thuật”. Ba lần nghỉ có thể đến từ lập kế hoạch, từ thao tác lặp, từ hiểu nhầm nút hoặc từ thử công cụ của người kiểm tra.

### 3.3. Phản hồi người chơi cần được đặt cạnh diễn biến

Một câu hỏi sau phiên như “Bạn có thích không?” quá rộng cho việc quyết định sửa trạm nghỉ. Hữu ích hơn là nhắc một thời điểm: “Ở vị trí 2 bạn quay về 0 thay vì tới 3. Bạn đang cân nhắc điều gì?” Sau đó hỏi họ đã biết những thông tin nào lúc đó.

Không nên vừa chỉ đường vừa dùng phiên ấy làm bằng chứng người chơi tự khám phá được đường. Nếu phải hỗ trợ, vẫn ghi nhận hỗ trợ và xem đây là bằng chứng về trải nghiệm **có hỗ trợ**, không lẫn với lượt tự chơi.

Theo hướng thực hành của [Unity Learn về playtesting](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/playtesting), việc thử nên được tổ chức quanh câu hỏi thiết kế cụ thể. Phần bài này áp dụng nguyên tắc đó bằng các dấu vết và câu hỏi riêng của “Đường gửi hạt”; chưa có người thử thật nào được báo cáo.

## 4. Ví dụ hoàn chỉnh: nguyên mẫu “Đường gửi hạt”

### 4.1. Câu hỏi và đặc tả

Ta muốn có một hệ thống đủ nhỏ để nhìn thấy ba lớp mà không bị hiệu ứng hình ảnh che lấp.

**Trải nghiệm dự kiến:** người chơi nhận biết được giới hạn di chuyển và thấy việc lựa chọn lúc nghỉ có thể giải thích bằng luật. Đây mới là mục tiêu cần kiểm chứng, không phải kết quả đã có.

**Câu hỏi hành vi:** liệu người chơi có dùng trạm giữa đường để đi tiếp, hay quay về trạm đầu dù việc đó tốn thêm lượt?

Luật của bản A:

- Đường gồm các vị trí nguyên từ 0 tới 6; bắt đầu ở 0.
- Có hai hạt tại vị trí 2 và 4. Đi qua vị trí có hạt sẽ tự nhận hạt nếu chưa nhận. Quay lại không sinh thêm hạt.
- Năng lượng tối đa và ban đầu đều là 5. Mỗi bước sang ô kề tốn 1 năng lượng.
- Trạm nghỉ đặt ở 0 và 3. Nghỉ chỉ hợp lệ tại trạm khi năng lượng chưa đầy; nghỉ phục hồi về mức tối đa.
- Mỗi lần đi hoặc nghỉ hợp lệ tăng bộ đếm thêm 1. Lệnh không hợp lệ không trừ năng lượng và không tăng bộ đếm.
- Đến 6 với cả hai hạt thì thắng. Mỗi phiên có tối đa 12 hành động hợp lệ; thắng ở chính hành động thứ 12 vẫn được tính là thắng.
- Nếu sau một hành động năng lượng bằng 0 ở nơi không có trạm, phiên thua vì không còn hành động hợp lệ để tiếp tục. Nếu ở trạm, vẫn được nghỉ.
- Sau khi thắng hoặc thua, mọi lệnh tiếp theo bị từ chối; bắt đầu lại phải tạo phiên mới.

Bản B giữ nguyên mọi điều trên, chỉ đổi năng lượng tối đa và ban đầu thành **7**. Nó cho phép đi thẳng từ 0 tới 6 mà không nghỉ. Ta dự đoán việc tính vị trí nghỉ có thể giảm quan trọng; chưa được kết luận trải nghiệm vì thế tốt hơn hay kém hơn.

### 4.2. Bản JavaScript tự chứa

Đoạn dưới chỉ dùng JavaScript chuẩn. Lưu thành `duong-gui-hat.mjs` và chạy bằng `node duong-gui-hat.mjs`. Nó là mô hình luật và trình chạy chuỗi lệnh, chưa có hình ảnh, âm thanh, nhập liệu trực tiếp hay dữ liệu người thử. Các hàm không phụ thuộc engine để người học nhìn rõ điều được tính toán.

```javascript
const TRACK_END = 6;
const TURN_LIMIT = 12;
const STATIONS = new Set([0, 3]);
const SEED_POSITIONS = new Set([2, 4]);

function newGame(maxEnergy = 5) {
  if (!Number.isInteger(maxEnergy) || maxEnergy < 1 || maxEnergy > 10) {
    throw new Error("maxEnergy phải là số nguyên từ 1 đến 10");
  }
  return {
    maxEnergy,
    x: 0,
    energy: maxEnergy,
    turns: 0,
    seeds: [],
    phase: "playing",
    reason: null
  };
}

// Chỉ nhận state do newGame/step tạo; không phải bộ đọc bản lưu bên ngoài.
function step(state, action) {
  const reject = reason => ({
    state,
    accepted: false,
    events: [{ type: "Rejected", reason }]
  });

  if (state.phase !== "playing") return reject("SESSION_ENDED");
  if (!action || typeof action !== "object") return reject("BAD_ACTION");

  let nextX = state.x;
  let nextEnergy = state.energy;

  if (action.type === "move") {
    if (action.dx !== 1 && action.dx !== -1) return reject("BAD_DIRECTION");
    nextX += action.dx;
    if (nextX < 0 || nextX > TRACK_END) return reject("OUT_OF_TRACK");
    if (state.energy < 1) return reject("NO_ENERGY");
    nextEnergy -= 1;
  } else if (action.type === "rest") {
    if (!STATIONS.has(state.x)) return reject("NOT_AT_STATION");
    if (state.energy === state.maxEnergy) return reject("ALREADY_FULL");
    nextEnergy = state.maxEnergy;
  } else {
    return reject("UNKNOWN_ACTION");
  }

  const next = {
    ...state,
    x: nextX,
    energy: nextEnergy,
    turns: state.turns + 1,
    seeds: [...state.seeds]
  };
  const events = [{ type: "ActionAccepted", action: { ...action } }];

  if (SEED_POSITIONS.has(next.x) && !next.seeds.includes(next.x)) {
    next.seeds.push(next.x);
    events.push({ type: "SeedCollected", x: next.x });
  }

  if (next.x === TRACK_END && next.seeds.length === SEED_POSITIONS.size) {
    next.phase = "won";
    next.reason = "DELIVERY_COMPLETED";
  } else if (next.turns >= TURN_LIMIT) {
    next.phase = "lost";
    next.reason = "TURN_LIMIT";
  } else if (next.energy === 0 && !STATIONS.has(next.x)) {
    next.phase = "lost";
    next.reason = "STRANDED";
  }

  if (next.phase !== "playing") {
    events.push({ type: "SessionEnded", phase: next.phase, reason: next.reason });
  }
  return { state: next, accepted: true, events };
}

const move = dx => ({ type: "move", dx });
const rest = () => ({ type: "rest" });

function play(maxEnergy, actions) {
  let state = newGame(maxEnergy);
  const trace = [];
  for (const action of actions) {
    const before = state;
    const result = step(state, action);
    state = result.state;
    trace.push({
      action: action.type === "move" ? `move ${action.dx}` : action.type,
      accepted: result.accepted,
      from: before.x,
      to: state.x,
      energy: state.energy,
      turns: state.turns,
      seeds: state.seeds.join(","),
      phase: state.phase
    });
  }
  return { state, trace };
}

function check(condition, label) {
  if (!condition) throw new Error(`FAIL: ${label}`);
}

const direct = Array.from({ length: 6 }, () => move(1));
const middleRest = [move(1), move(1), move(1), rest(), move(1), move(1), move(1)];
const returnFirst = [
  move(1), move(1), move(-1), move(-1), rest(),
  move(1), move(1), move(1), rest(), move(1), move(1), move(1)
];

const aDirect = play(5, direct);
const aMiddle = play(5, middleRest);
const aReturn = play(5, returnFirst);
const bDirect = play(7, direct);

check(aDirect.state.phase === "lost" && aDirect.state.turns === 5,
      "Bản A đi thẳng bị kẹt ở 5; lệnh sau kết thúc không tính thêm lượt");
check(aMiddle.state.phase === "won" && aMiddle.state.turns === 7,
      "Bản A nghỉ giữa đường rồi thắng sau 7 hành động");
check(aReturn.state.phase === "won" && aReturn.state.turns === 12,
      "Thắng ở giới hạn 12 được ưu tiên trước hết lượt");
check(aReturn.state.seeds.length === 2,
      "Đi lại qua ô 2 không nhận thêm hạt");
check(bDirect.state.phase === "won" && bDirect.state.turns === 6,
      "Bản B đi thẳng thắng sau 6 hành động");

const initial = newGame();
check(step(initial, rest()).state === initial, "Nghỉ khi đầy không đổi state");
check(step(initial, move(-1)).state === initial, "Ra ngoài đường không đổi state");
check(step(initial, move(2)).accepted === false, "Không cho nhảy hai ô");
check(step(initial, null).accepted === false, "Từ chối đầu vào thiếu");
check(initial.x === 0 && initial.turns === 0, "Không sửa state đầu vào");
check(step(aMiddle.state, move(-1)).state === aMiddle.state,
      "Không tiếp tục sau thắng");

const loopActions = Array.from({ length: 4 }, () => [move(1), move(-1), rest()]).flat();
const loop = play(5, loopActions);
check(loop.state.phase === "lost" && loop.state.reason === "TURN_LIMIT",
      "Lặp về trạm không kéo dài phiên vô hạn");

console.table(aMiddle.trace);
console.table([
  { build: "A", policy: "Đi thẳng", ...aDirect.state },
  { build: "A", policy: "Nghỉ giữa", ...aMiddle.state },
  { build: "A", policy: "Quay về đầu", ...aReturn.state },
  { build: "B", policy: "Đi thẳng", ...bDirect.state }
]);
console.log("PASS: Các kiểm tra luật của nguyên mẫu");
```

### 4.3. Đọc kết quả mà không thêm kết luận về cảm xúc

Dấu vết của chiến lược nghỉ giữa đường trong bản A:

| Hành động hợp lệ | Thao tác | Vị trí sau | Năng lượng | Hạt đã có | Trạng thái |
| --- | --- | ---: | ---: | --- | --- |
| 1 | Đi tới | 1 | 4 | Chưa có | Đang chơi |
| 2 | Đi tới | 2 | 3 | 2 | Đang chơi |
| 3 | Đi tới | 3 | 2 | 2 | Đang chơi |
| 4 | Nghỉ | 3 | 5 | 2 | Đang chơi |
| 5 | Đi tới | 4 | 4 | 2, 4 | Đang chơi |
| 6 | Đi tới | 5 | 3 | 2, 4 | Đang chơi |
| 7 | Đi tới | 6 | 2 | 2, 4 | Thắng |

Từ bảng này có thể xác nhận một chuỗi hành động hợp lệ. Khi một người thật chọn chuỗi ấy, cần hỏi thêm họ có nhìn thấy trạm 3, hiểu chi phí hay chỉ thử nút nghỉ mỗi khi nút sáng. Khi chương trình tự gửi chuỗi ấy, ta chỉ có bằng chứng về **chính sách mô phỏng**, chưa có hành vi của người chơi thực.

Trong bản A, đi thẳng bị kẹt ở vị trí 5 sau năm hành động. Lệnh thứ sáu của danh sách bị từ chối do phiên đã thua nên không làm tăng lượt. Đây là kết quả từ luật kết thúc đã công bố, không phải dấu hiệu chương trình thiếu vòng lặp. Với một bản game trực quan cho người chơi mới, nhóm còn phải kiểm chứng việc thông báo nguy cơ hết năng lượng có đủ sớm hay không.

So sánh bốn lần chạy:

| Cấu hình và chính sách | Kết quả xác định trong mô hình | Điều chưa được chứng minh |
| --- | --- | --- |
| A, đi thẳng | Thua ở 5, hết năng lượng ngoài trạm | Người chơi có thấy luật này hợp lý không |
| A, nghỉ ở 3 | Thắng sau 7 hành động | Người mới có tự nhận ra cần nghỉ không |
| A, quay về 0 sau hạt đầu rồi nghỉ ở 3 | Thắng ở hành động 12; hạt không nhân đôi | Quay về do thận trọng, hiểu nhầm hay tò mò |
| B, đi thẳng | Thắng sau 6 hành động | Bản B dễ chịu hơn, tẻ nhạt hơn hay phù hợp mục tiêu khác |

### 4.4. Vì sao tổ chức ví dụ như vậy?

**Tách luật khỏi chuỗi lệnh.** Hàm `step` quyết định hợp lệ và chuyển trạng thái; `play` chỉ đưa lệnh vào và ghi dấu vết. Nhờ vậy có thể đổi chính sách mô phỏng mà không vô tình đổi luật. Chỉ dùng một đoạn chạy thắng rồi gọi đó là “cơ chế tạo trải nghiệm” sẽ làm lẫn phần người thiết kế quy định với phần người chơi lựa chọn.

**Giữ hạt theo danh tính vị trí.** Tập hạt đã nhận ngăn việc đi qua ô 2 nhiều lần trở thành nguồn hạt vô hạn. Đây là cơ chế bảo toàn dữ liệu, không phải lời khẳng định rằng mọi game đều nên cấm vật phẩm tái sinh. Nếu muốn tài nguyên tái sinh, cần đặc tả lại thời điểm và điều kiện đó.

**Ưu tiên thắng trước giới hạn lượt.** Một hành động có thể vừa giao đủ hạt vừa chạm lượt 12. Chốt ưu tiên làm kết quả nhất quán và cho phép kiểm tra. Nếu sau này đổi ưu tiên, phải coi đó là thay đổi luật, không mô tả như sửa một dòng “không ảnh hưởng gameplay”.

**Chỉ đổi dung lượng khi so A và B.** Đường đi, trạm, chi phí và giới hạn lượt được giữ nguyên để nhận diện một khác biệt rõ. Điều này hỗ trợ lập luận nhân quả trong mô hình luật. Trong thử người thật, còn có hiệu ứng học từ bản chơi trước, thứ tự giới thiệu và cách hỗ trợ; không thể bỏ qua các yếu tố ấy chỉ vì mã chỉ đổi một số.

**Không ghi “người chơi vui” vào kết quả tự động.** Mô hình tính được năng lượng, lượt và kết thúc. Trải nghiệm được nối bằng giả thuyết và quy trình quan sát riêng. Nếu cần hiển thị tiếng chuông hoặc hoạt ảnh sau `SeedCollected`, các thành phần ấy nhận sự kiện kết quả, không tự cộng thêm hạt lần nữa. [Tài liệu signals của Godot](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html) cho một cơ chế chính thức để tổ chức việc các đối tượng phản ứng với sự kiện, nhưng bản thân signals không bảo đảm chất lượng trải nghiệm.

### 4.5. Từ nguyên mẫu luật tới một phiên chơi thử

Một gói thử nhỏ cho bản A có thể gồm bản đồ toàn tuyến, ký hiệu trạm, giải thích chi phí 1 năng lượng/bước và hai nút đi, một nút nghỉ. Không cần bổ sung 3D, mua vật phẩm hay mạng nhiều người chỉ để kiểm chứng câu hỏi hiện tại.

Trước thử, ghi rõ người thử có được biết hết luật hay chỉ được hướng dẫn thao tác. Nếu mục tiêu là kiểm tra **quyết định dưới thông tin đầy đủ**, cần cho thấy cả trạm 3 và chi phí. Nếu mục tiêu là kiểm tra **khả năng tự khám phá luật**, đó là câu hỏi khác; ghi thêm thông báo nào xuất hiện và lần đầu họ giải thích được luật khi nào.

Các trường hợp cần quan sát:

- Người chơi đến 3 nhưng đi tiếp: họ không nhận ra trạm, không hiểu chi phí, hay cố tình kiểm tra giới hạn?
- Người chơi quay về 0: họ có tin rằng hạt có thể mất không? Nếu có, thông tin nào đã tạo suy đoán ấy?
- Người chơi nghỉ ở mọi trạm dù năng lượng đủ: họ đang lập kế hoạch, thử nút hay tránh rủi ro vì chưa biết luật?
- Sau khi thua, người chơi có thể giải thích một phương án tiếp theo khác đi không? Việc họ chọn chơi lại có thể xuất phát từ muốn thử giả thuyết hoặc chỉ vì người hướng dẫn vừa yêu cầu.

Kết thúc mỗi phiên, nối một quan sát với câu hỏi trung tính. Không hỏi “Bạn có thấy đoạn này thú vị vì phải tính toán không?” vì câu hỏi đã gợi sẵn nguyên nhân và lời khen. Có thể hỏi “Lúc ở vị trí 3 bạn dự tính gì cho đoạn còn lại?” rồi cho người chơi chỉ lại dấu vết.

## Lỗi thường gặp và cách sửa

| Nhầm lẫn | Hệ quả trong công việc | Cách gỡ |
| --- | --- | --- |
| Gọi mọi thứ trong game là cơ chế | Không thấy phần nào là luật và phần nào là cách dùng luật | Viết lại dưới dạng điều kiện hệ thống hoặc dấu vết hành động; ghi rõ góc nhìn |
| Dịch trải nghiệm thành “đồ họa đẹp” | Đội chỉ nâng tài nguyên hình ảnh khi vấn đề nằm ở lựa chọn hoặc phản hồi | Mô tả người chơi muốn cảm thấy/đạt được điều gì, rồi quan sát tình huống cụ thể |
| Coi một thao tác là chiến thuật | Dễ gán động cơ sai và sửa sai tính năng | Kiểm tra chuỗi trước/sau, thông tin có sẵn và lời người chơi giải thích |
| Hễ thắng nhiều hơn là trải nghiệm tốt hơn | Đánh đồng kết quả luật với phẩm chất mong muốn | Tách tỷ lệ thắng khỏi câu hỏi về chủ động, hiểu luật, áp lực hoặc khám phá |
| Thêm tính năng để “tạo chiều sâu” | Tăng số nút và chi phí học nhưng không thêm đánh đổi | Chỉ ra hoàn cảnh mới trong đó một lựa chọn có lợi và một lựa chọn khác phải bị từ bỏ |
| Quy mọi hành vi ngoài dự kiến thành lỗi | Loại bỏ cả cách chơi có ích hoặc bỏ qua mâu thuẫn giữa mục tiêu và luật | Kiểm tra có vi phạm hợp đồng luật không; nếu không, đánh giá hành vi theo mục tiêu thiết kế |
| Dùng số liệu mô phỏng như dữ liệu người chơi | Báo cáo khẳng định cảm xúc hoặc khả năng khám phá mà chưa thử | Ghi rõ “chính sách mô phỏng”, giữ kết luận trong phạm vi mô hình |

Không phải mọi hành vi phát sinh đều đáng giữ. Nếu một chiến lược làm phần lớn quyết định khác không còn giá trị, nhóm có thể muốn điều chỉnh. Nhưng cần chỉ rõ tiêu chí: chiến lược ấy vi phạm luật, làm lệch mục tiêu trải nghiệm hay chỉ khác dự định ban đầu? Ba câu hỏi dẫn tới ba loại xử lý khác nhau.

## Bài thực hành

### Bài 1. Phân loại và nối lại chuỗi

Trong một game chăm vườn giả định, có sáu ghi chú:

1. Mỗi hạt cần hai lần tưới; nước có trần 4.
2. Nhóm dự kiến người chơi thấy mình chăm sóc có kế hoạch thay vì chạy theo thông báo.
3. Người chơi P tưới luân phiên hai chậu rồi mới ra giếng.
4. Sau phiên, P nói việc phải ra giếng liên tục làm họ mất mạch sắp xếp.
5. Khi chậu đủ nước, một biểu tượng giọt nước được thay bằng hình chiếc lá.
6. Trong ba phiên của cùng một người, người ấy luôn tưới chậu gần giếng trước.

Phân loại từng ghi chú, chỉ ra đâu là mục tiêu và đâu là bằng chứng. Sau đó viết một giả thuyết có thể kiểm tra về việc tăng trần nước từ 4 lên 6. Không được kết luận thay đổi chắc chắn làm P thích hơn.

### Bài 2. Đọc dấu vết “Đường gửi hạt”

Bắt đầu phiên bản A mới, gửi lần lượt: đi tới, đi tới, đi lùi, đi lùi, nghỉ, đi tới, đi tới, đi tới, nghỉ, đi tới, đi tới, đi tới.

Lập bảng vị trí, năng lượng, số lượt và hạt sau mỗi hành động. Nêu kết quả cuối, giải thích vì sao đi qua vị trí 2 hai lần không tạo hạt thứ ba. Viết hai cách giải thích khác nhau cho hành vi quay về 0 và một câu hỏi giúp phân biệt chúng khi thử người thật.

### Bài 3. Chọn bằng chứng trước khi đổi phản hồi

Nhóm có bản A đầy đủ luật và một bản A-âm-thanh: luật, bản đồ, nút bấm đều giữ nguyên, nhưng nhận hạt sẽ phát tiếng chuông. Nhóm muốn kiểm tra liệu người chơi có bớt phải nhìn bộ đếm hạt mà vẫn nhận biết đúng việc thu thập hay không.

Hãy nêu: một biến cố hệ thống cần ghi, một hành vi cần quan sát, một câu hỏi trung tính sau phiên và một trường hợp mà tiếng chuông không phải tín hiệu đủ dùng. Phân loại từng phần; giải thích vì sao không thể dùng “file âm thanh đã phát” làm bằng chứng người chơi yên tâm.

### Bài 4. Đánh giá một báo cáo so sánh hai bản dựng

Game giải đố giả định “Hai bàn đạp” có hai nhân vật do một người điều khiển luân phiên. Cửa mở khi mỗi nhân vật đứng trên một bàn đạp khác nhau; người chơi hoàn tất khi đưa cả hai qua cửa. Cửa vẫn mở sau lần kích hoạt đầu tiên. Bản A chỉ có biểu tượng bàn đạp; bản B thêm nhãn “Đặt mỗi người lên một bàn đạp”, không đổi luật, vị trí, điều khiển hay điều kiện hoàn tất.

Nhóm cho cùng tám người mới chơi A trước rồi B sau. Ở A có 5/8 người hoàn tất; ở B có 7/8 người hoàn tất. Trong bảy người hoàn tất B, ba người nói “tôi làm theo nhãn nhưng chưa giải thích được vì sao cửa mở”. Không ghi nhận mức trợ giúp của người hướng dẫn. Báo cáo dự thảo kết luận: “B làm game vui hơn và dạy luật tốt hơn cho mọi người”. Đây là dữ liệu giả định phục vụ bài tập.

Nộp một bản sửa báo cáo gồm:

1. Một thay đổi cơ chế/thông tin, một quan sát hành vi và một câu hỏi trải nghiệm, phân loại rõ từng phần.
2. Chênh lệch tỷ lệ hoàn tất tính bằng điểm phần trăm và giới hạn suy luận của con số đó.
3. Câu kết luận thay cho dự thảo, không bỏ qua ba người chưa giải thích được luật hoặc dữ kiện trợ giúp còn thiếu.
4. Một kế hoạch thử tiếp có ghi thứ tự bản dựng, mức hỗ trợ, hai dữ kiện cần thu và một câu hỏi trung tính; chỉ ra kế hoạch có thể kiểm tra điều gì nhưng chưa bảo đảm chứng minh điều gì.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Ghi chú 1 là quy tắc cơ chế; ghi chú 2 là trải nghiệm dự kiến, chưa có người thử xác nhận. Ghi chú 3 là một chuỗi hành vi của P, còn ghi chú 6 cho thấy mẫu lặp trong phạm vi một người qua ba phiên; chưa đủ đại diện cho mọi người chơi. Ghi chú 4 là phản hồi trải nghiệm có tình huống và chủ thể. Ghi chú 5 là quy tắc phản hồi trình bày, không phải cảm xúc tự động có được.

Một giả thuyết phù hợp: “Với cùng số chậu, vị trí giếng và hướng dẫn, trần 6 có thể khiến P gom nhiều việc trước khi ra giếng hơn trần 4; quan sát số lần ra giếng và hỏi P cách họ quyết định thứ tự tưới.” Đây là dự đoán hành vi nối với câu hỏi trải nghiệm. Vẫn có khả năng tăng trần làm việc lên kế hoạch ít quan trọng hoặc không giải quyết nguyên nhân mất mạch.

**Bài 2.** Mỗi dòng sau là trạng thái sau một hành động được chấp nhận; không có lệnh bị từ chối trong chuỗi này.

| Lượt | Hành động | Vị trí | Năng lượng | Hạt đã nhận | Trạng thái |
| ---: | --- | ---: | ---: | --- | --- |
| 1 | Đi tới | 1 | 4 | Chưa có | Đang chơi |
| 2 | Đi tới | 2 | 3 | 2 | Đang chơi |
| 3 | Đi lùi | 1 | 2 | 2 | Đang chơi |
| 4 | Đi lùi | 0 | 1 | 2 | Đang chơi |
| 5 | Nghỉ | 0 | 5 | 2 | Đang chơi |
| 6 | Đi tới | 1 | 4 | 2 | Đang chơi |
| 7 | Đi tới | 2 | 3 | 2 | Đang chơi |
| 8 | Đi tới | 3 | 2 | 2 | Đang chơi |
| 9 | Nghỉ | 3 | 5 | 2 | Đang chơi |
| 10 | Đi tới | 4 | 4 | 2, 4 | Đang chơi |
| 11 | Đi tới | 5 | 3 | 2, 4 | Đang chơi |
| 12 | Đi tới | 6 | 2 | 2, 4 | Thắng |

Nhận hạt 2 ở hành động thứ 2; đi qua lại tại hành động thứ 7 không thêm hạt vì danh tính vị trí đã nằm trong tập đã nhận. Nhận hạt 4 ở hành động thứ 10. Cuối phiên có hai hạt và thắng ở lượt 12 vì điều kiện giao hàng được xét trước hết lượt.

Hai giải thích khả dĩ: người chơi chưa thấy trạm 3 và muốn bổ sung năng lượng ở nơi đã biết; hoặc họ biết trạm 3 nhưng đang thử xem quay lại ô 2 có nhận thêm hạt hay không. Câu hỏi: “Bạn đang muốn kiểm tra hoặc bảo đảm điều gì khi chọn quay về 0 ở lúc đã có hạt đầu?” Không chọn sẵn đáp án thay cho người chơi.

**Bài 3.** Ghi biến cố `SeedCollected` với mã hạt và thời điểm là bằng chứng hệ thống đã nhận hạt. Ghi xem người chơi có chuyển ánh nhìn tới bộ đếm sau biến cố và có hành động tiếp phù hợp hay không là bằng chứng hành vi; việc đo ánh nhìn thực tế cần phương pháp quan sát hoặc thiết bị phù hợp, không suy ra chỉ từ log lệnh. Câu hỏi: “Sau khi đi qua ô đó, bạn dựa vào thông tin nào để biết hạt đã được ghi nhận?” giúp nối thông tin với cách hiểu.

Người tắt âm, không nghe rõ hoặc đang ở môi trường ồn không thể dựa chắc vào tiếng chuông; cần tín hiệu hình ảnh/chữ phù hợp. Phát file thành công không chứng minh tai người chơi nghe được, họ hiểu đúng tín hiệu hay họ tin số dư đã cập nhật. Âm thanh là đầu ra được thiết kế, còn nhận biết và yên tâm thuộc những câu hỏi phải kiểm chứng riêng.

**Bài 4.** Một bản sửa đủ dùng có thể viết:

- **Cơ chế/thông tin:** B bổ sung nhãn hướng dẫn; quy tắc hai bàn đạp và cửa giữ mở không đổi. Nhãn là đầu ra do nhóm thiết kế, không phải bằng chứng người đọc đã hiểu.
- **Hành vi:** 5/8 lượt A và 7/8 lượt B hoàn tất; ba người hoàn tất B chưa giải thích được điều kiện mở cửa qua lời báo cáo. Hai dữ kiện đầu là kết quả hành vi trong phiên, dữ kiện sau nối kết quả với cách người thử tự mô tả hiểu biết. Chưa được biến ba câu trả lời thành kết luận rằng những người ấy chắc chắn không có bất kỳ hiểu biết nào.
- **Câu hỏi trải nghiệm:** “Bạn có thể kể lại lúc cửa mở, khi đó bạn nghĩ điều gì vừa xảy ra và cảm thấy thế nào?” Cho phép người thử kể cả điều không rõ hoặc cảm xúc hỗn hợp; không gợi sẵn nguyên nhân hay lời khen.

Chênh lệch là \((7/8-5/8)\times100=25\) **điểm phần trăm**, tức 62,5% so với 87,5%; không phải bằng chứng B làm mọi người vui hơn. Vì cùng người đều chơi A trước, kết quả B có thể chịu tác động của việc đã học ở A. Chưa ghi trợ giúp nên không tách được ảnh hưởng của nhãn với hướng dẫn trực tiếp. Nhóm nhỏ này cũng không đại diện cho mọi đối tượng.

Câu kết luận phù hợp: “Trong tám lượt B sau A, số người hoàn tất cao hơn hai người so với lượt A; tuy vậy ba người hoàn tất B nói chưa giải thích được vì sao cửa mở. Chưa đủ bằng chứng quy chênh lệch cho nhãn, kết luận dạy luật tốt hơn hoặc kết luận về niềm vui; cần thử tiếp có kiểm soát thứ tự và trợ giúp”.

Kế hoạch tiếp: tuyển một nhóm mới tương đồng về kinh nghiệm, phân bốn người thử A→B và bốn người thử B→A, tạo phiên mới cho từng bản và giữ cùng hướng dẫn thao tác không tiết lộ lời giải. Nếu phải trợ giúp, ghi nội dung và thời điểm; không gộp lượt có trợ giúp vào kết quả tự hoàn tất mà không đánh dấu. Ghi (1) chuỗi đổi nhân vật, đặt bàn đạp, mở cửa và thời điểm hoàn tất theo mã bản dựng, (2) lời người thử giải thích điều kiện mở cửa ngay sau phiên. Hỏi “Bạn nghĩ điều gì vừa khiến cửa mở, và bạn đã nhận ra điều đó lúc nào?”. Đối chiếu cả kết quả lẫn lời giải thích theo thứ tự, không chỉ tổng số thắng.

Cách này giúp thăm dò vai trò nhãn và hiệu ứng học; đảo thứ tự không tự xóa hết việc mang kiến thức từ bản đầu sang bản sau. Muốn kiểm tra khả năng khám phá ở lần tiếp xúc đầu, phân tích riêng các lượt đầu hoặc dùng nhóm mới chỉ thử một bản. Kể cả hoàn tất và giải thích đúng nhiều hơn, cảm nhận vui hay chủ động vẫn cần bằng chứng riêng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “có nút nghỉ” khác với “người chơi nghỉ trước đoạn dài”?
2. Có thể gọi một hành vi đã được nhóm dự đoán trước là hành vi phát sinh không? Cần bằng chứng gì?
3. Khi camera mới cho thấy trạm từ xa, thay đổi có nhất thiết chỉ thuộc mỹ thuật không?
4. Vì sao cùng kết quả thắng ở lượt 7 không chứng minh hai người có cùng trải nghiệm?
5. Khi tăng trần năng lượng làm chính sách đi thẳng thắng trong mô phỏng, kết quả đó chứng minh được điều gì và chưa chứng minh được điều gì về người chơi mới?
6. Vì sao không thể phân loại một thay đổi là “chỉ trải nghiệm” hoặc “chỉ trang trí” bằng cách nhìn tên tệp hình ảnh, âm thanh hay camera?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Nút nghỉ là một khả năng và cách nhận đầu vào do hệ thống cung cấp; nghỉ trước đoạn dài là cách sử dụng khả năng trong tình huống cụ thể. Cần biết luật cho phép nghỉ ở đâu và nhìn dấu vết để xác nhận người chơi đã chọn gì.
2. Có. Dự đoán của nhóm không biến diễn biến thực tế thành một quy tắc được viết thẳng. Cần ghi chuỗi hành động cùng trạng thái và bối cảnh; không chỉ trỏ tới bản thiết kế có câu “người chơi sẽ tiết kiệm”.
3. Không. Camera làm thay đổi thông tin khả dụng, có thể khiến người chơi lập kế hoạch khác. Hình thức trình bày và tác động tới cách chơi cần được phân tích riêng; phân loại dựa vào vai trò của thay đổi, không chỉ tên tài nguyên.
4. Một người có thể hiểu đường đi ngay, người kia thắng nhờ hướng dẫn hoặc bấm thử. Cùng trạng thái cuối không cho biết họ đã hiểu gì, cân nhắc gì và cảm nhận ra sao; cần xem dấu vết, hỗ trợ trong phiên và lời giải thích.
5. Nó chứng minh chuỗi lệnh đi thẳng khả thi và đạt điều kiện thắng trong cấu hình cùng giả định mô phỏng. Nó chưa cho biết người mới tự chọn chuỗi đó, đọc đúng thông tin hay thấy lập kế hoạch có ý nghĩa; cần quan sát lượt chơi thật và hỏi theo tình huống.
6. Tên tệp cho biết loại tài nguyên, không mô tả vai trò thiết kế. Camera có thể lộ trạm sớm hơn, âm thanh có thể truyền kết quả nhận hạt; mỗi thay đổi tác động thông tin, hành vi và cảm nhận theo cách phải kiểm chứng, không chỉ vì nó được lưu ngoài mã luật.

</details>

## Checklist nghiệm thu phân tích MDA

- [ ] Mỗi khẳng định được gắn rõ với luật thiết kế, diễn biến quan sát hoặc trải nghiệm dự kiến/được báo cáo.
- [ ] Luật mẫu ghi đủ trạng thái ban đầu, chi phí, nơi nghỉ và điều kiện kết thúc để lặp lại phép thử.
- [ ] Dấu vết có mã bản dựng và cấu hình, không ghép kết quả A với B như cùng một bộ luật.
- [ ] Lệnh bị từ chối được phân biệt với hành động được chấp nhận; không gọi mọi lần bấm là chiến thuật.
- [ ] Số hạt giữ theo danh tính; lượt đi lại không bị tính thành phần thưởng mới ngoài đặc tả.
- [ ] Ca thắng ở lượt 12 và lệnh sau kết thúc được kiểm tra theo đúng ưu tiên đã công bố.
- [ ] Sự kiện phát chuông hoặc đổi biểu tượng không được dùng thay cho chứng cứ người chơi nhận biết hay yên tâm.
- [ ] Báo cáo tách chính sách mô phỏng khỏi lượt người thật và đánh dấu mọi trợ giúp trong phiên.
- [ ] So sánh bản dựng nêu thông số đổi, thông số giữ nguyên cùng giới hạn về thứ tự chơi và học hỏi.
- [ ] Câu hỏi sau phiên gắn một tình huống cụ thể, không gợi sẵn động cơ hay lời khen.
- [ ] Kết luận giữ đúng đối tượng và phạm vi dữ liệu; mắt xích thiếu bằng chứng vẫn được ghi là giả thuyết.

## Ghi nhớ

Cách ghi nhớ ngắn: **luật cho phép điều gì — phiên chơi diễn ra thế nào — người tham gia trải nghiệm điều đó ra sao**. Viết được cả ba chưa đủ; giữa chúng cần có giả thuyết rõ ràng và bằng chứng đúng loại. Khi một mắt xích chưa có dữ liệu, giữ nó ở trạng thái dự kiến thay vì biến thành kết luận.

## Tài liệu tham khảo

- [Robin Hunicke, Marc LeBlanc và Robert Zubek — MDA: A Formal Approach to Game Design and Game Research](https://aaai.org/papers/ws04-04-001-mda-a-formal-approach-to-game-design-and-game-research/): nguồn nghiên cứu gốc để tra ba thuật ngữ Mechanics, Dynamics, Aesthetics và quan hệ giữa thiết kế hệ thống với trải nghiệm. Luật và hồ sơ “Đường gửi hạt” là ví dụ riêng của bài này.
- [Unity Learn — Playtesting](https://learn.unity.com/course/design-and-publish-your-original-game-unity-usc-games-unlocked/unit/playtesting): tài liệu chính thức để học tiếp việc đặt câu hỏi, thu thông tin thiết kế và xem xét thay đổi sau phiên thử; không thay thế dữ liệu người chơi của chính dự án.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): tài liệu chính thức về thông báo sự kiện và cách đối tượng phản ứng với thay đổi; dùng để nối sự kiện luật với phản hồi mà không coi phát phản hồi là bằng chứng về cảm xúc.
