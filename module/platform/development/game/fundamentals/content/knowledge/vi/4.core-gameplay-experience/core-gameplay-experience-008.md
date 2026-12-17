# Xây dựng hướng dẫn tương tác và quá trình học luật chơi

> **Trọng tâm bài học:** giúp người chơi nối được ý định, thao tác và hệ quả của luật trong một tình huống có thể thử lại. **Nguyên tắc cốt lõi:** chốt tiến độ từ kết quả được luật xác nhận và ghi đúng mức trợ giúp; bấm đúng nút theo mũi tên chưa đủ để kết luận người chơi biết khi nào hoặc vì sao nên dùng hành động ấy.

## Mục tiêu học tập

- Chuyển một luật chơi thành mục tiêu học có hành vi và bằng chứng quan sát được.
- Sắp xếp những bước giới thiệu theo quan hệ tiền đề, rồi giảm trợ giúp khi người chơi thực hành.
- Phân biệt trạng thái của trò chơi, tiến độ hướng dẫn và bằng chứng về việc học.
- Thiết kế bộ điều phối hướng dẫn dựa trên kết quả hành động được luật chấp nhận, không dựa trên số lần nhấn phím.
- Lập phép thử để phát hiện người chơi chỉ làm theo gợi ý mà chưa vận dụng được luật ở tình huống mới.

## 1. Dạy một khả năng, không chỉ giới thiệu một nút

Một màn hình liệt kê phím điều khiển trả lời câu hỏi “có những thao tác nào?”. Hướng dẫn tương tác còn phải trả lời “khi nào thao tác đó có ích?”, “điều gì cho biết nó đã thành công?” và “khi không thành công thì cần đổi điều gì?”.

Ví dụ, trong một game trồng cây, `Tương tác` có thể nhặt hạt trên đất, gieo hạt vào luống hoặc tưới cây đã gieo. Người chơi bấm được nút chưa chắc đã phân biệt được ba điều kiện. Nếu họ đứng ngoài luống và liên tục nhấn, vấn đề có thể là cách thể hiện khoảng cách, cách hiểu trạng thái hoặc ánh xạ đầu vào, chứ không nhất thiết là chưa nhớ phím.

| Lớp cần học | Câu hỏi của người chơi | Bằng chứng nên tìm |
| --- | --- | --- |
| Mục tiêu | Tôi đang muốn làm gì? | Mô tả được kết quả cần đạt bằng lời của mình |
| Điều kiện | Tôi cần đứng đâu, có gì, đang ở trạng thái nào? | Chọn được tình huống mà hành động có hiệu lực |
| Thao tác | Tôi làm điều đó bằng cách nào trên thiết bị này? | Phát được ý định điều khiển đúng |
| Hệ quả | Khi nào biết rằng luật đã nhận hành động? | Nhận ra thay đổi của thế giới hoặc phản hồi bị từ chối |
| Quyết định | Trong nhiều việc có thể làm, vì sao chọn việc này? | Vận dụng vào một tình huống có lựa chọn, không chỉ lặp lại vị trí cũ |

Không cần kiểm tra cả năm lớp trong một màn hướng dẫn ngắn. Cần biết màn đó đang dạy lớp nào, để không tuyên bố nhiều hơn bằng chứng đã thu được.

Một mục tiêu học tốt cho nguyên mẫu là:

> Khi có một hạt và một luống trống, người chơi tự đưa nhân vật tới luống rồi gieo hạt, nhận ra hạt đã chuyển từ túi sang luống và giải thích được vì sao thao tác ở ô trống không gieo được.

Mục tiêu yếu hơn là “người chơi hiểu cách gieo hạt”. Câu này không giúp người thiết kế chọn tình huống thử hoặc người lập trình xác định sự kiện hoàn thành.

### Tách mục tiêu của game khỏi mục tiêu học

- **Mục tiêu của game:** làm cây mọc để mở khu vườn tiếp theo.
- **Mục tiêu của hướng dẫn:** nhận ra chuỗi điều kiện nhặt → gieo → tưới.
- **Sự kiện hệ thống:** `PlantGrown` đã được lõi luật phát ra.
- **Kết luận từ một lần quan sát:** người tham gia đã hoàn tất chuỗi trong điều kiện trợ giúp cụ thể.

Sự kiện cuối không tự chứng minh người chơi nhớ luật sau một tuần, hiểu mọi biến thể hoặc đang thích game. Đây là những câu hỏi khác, cần phép thử khác.

## 2. Chia quá trình học thành những bước có tiền đề

### 2.1. Bắt đầu từ đồ thị phụ thuộc của hành động

Để tưới đúng cây, người chơi phải nhận biết cây đã được gieo. Để gieo, phải có hạt và biết luống là đối tượng hợp lệ. Để tới hạt hoặc luống, phải điều khiển được nhân vật. Một chuỗi giới thiệu hợp lý xuất phát từ các điều kiện này, không phải từ thứ tự các nút trên tay cầm.

Với ví dụ khu vườn:

1. **Di chuyển:** tới ô có hạt; chưa đồng thời yêu cầu quản lý nước hoặc né chướng ngại.
2. **Nhặt:** nhận ra thay đổi từ hạt trên đất thành hạt trong túi.
3. **Gieo:** dùng lại ý định `Tương tác` trong bối cảnh luống trống.
4. **Tưới:** nhận biết trạng thái đã gieo và chi phí một đơn vị nước.
5. **Tự vận dụng:** đổi vị trí hạt và luống, chỉ giao mục tiêu tổng thể.

Không phải game nào cũng cần năm bước này. Nếu nhân vật tự nhặt hạt khi đi qua, không nên xây một bài học bắt nhấn nút nhặt không tồn tại trong luật thật.

### 2.2. Tăng một loại khó có chủ đích

Khi lần đầu dạy điều kiện gieo, có thể giữ môi trường an toàn, đường đi ngắn và luống dễ phân biệt. Sau đó thay vị trí để xem người chơi có vận dụng được điều kiện hay chỉ nhớ chuỗi “phải, bấm, phải, phải, bấm”.

| Yếu tố thay đổi | Có thể kiểm tra | Điều chưa kiểm tra được chỉ bằng thay đổi này |
| --- | --- | --- |
| Đổi vị trí hạt và luống | Có tìm và sử dụng lại đúng đối tượng không | Khả năng chọn chiến lược với nhiều loại cây |
| Thêm một ô trang trí không tương tác | Có phân biệt đối tượng có hiệu lực không | Khả năng đọc mọi phong cách mỹ thuật |
| Giảm gợi ý thao tác | Có tự gọi lại hành động không | Khả năng ghi nhớ dài hạn |
| Thêm lựa chọn dùng nước cho hai cây | Có hiểu giới hạn tài nguyên và đánh đổi không | Cân bằng kinh tế của toàn bộ game |

Nếu đồng thời đổi camera, phím điều khiển, vật phẩm và mục tiêu, một lần thất bại rất khó giải thích. Điều đó không cấm bài tổng hợp; chỉ nên có lý do khi cần tổng hợp thay vì chẩn đoán từng lớp.

### 2.3. Từ có chỉ dẫn sang vận dụng không có chỉ dẫn từng bước

Một nhịp có thể dùng cho nguyên mẫu:

- **Đặt vấn đề:** nói người chơi đang muốn đạt điều gì.
- **Cho thử:** cung cấp một tình huống có đủ tiền đề, để người chơi thực hiện.
- **Xác nhận:** phản hồi đúng thay đổi và lý do khi không được chấp nhận.
- **Giảm trợ giúp:** bỏ mũi tên chỉ chính xác vị trí, nhưng giữ thông tin thiết yếu của thế giới.
- **Thử lại trong bối cảnh mới:** đổi một điều kiện có ý nghĩa; không chỉ đổi màu nền.
- **Cho xem lại:** mở lại lời giải thích hoặc khu luyện tập khi người chơi cần.

“Giảm trợ giúp” không có nghĩa là giấu mục tiêu, bỏ chữ dễ đọc hoặc tước cài đặt hỗ trợ tiếp cận. Thông tin nền tảng vẫn phải có; chỉ giảm phần đang đưa ra đáp án cho quyết định muốn quan sát.

Game Accessibility Guidelines khuyến nghị gắn việc học với thực hành trong bối cảnh chơi, đồng thời có hỗ trợ theo tình huống và không dồn nhiều khái niệm vào một lúc. Đây là định hướng thiết kế, không phải công thức bảo đảm một chuỗi hướng dẫn cụ thể sẽ hiệu quả với mọi người chơi.

```mermaid
flowchart TD
    A["Chọn khả năng cần học"] --> B["Xác định tiền đề và bằng chứng"]
    B --> C["Tạo tình huống an toàn để thử"]
    C --> D["Người chơi chọn hành động"]
    D --> E["Lõi luật xác nhận hoặc từ chối"]
    E --> F["Phản hồi hệ quả và tiến độ"]
    F --> G{"Có bằng chứng cho bước hiện tại?"}
    G -->|"Chưa"| H["Cho thử lại hoặc mở thêm trợ giúp"]
    H --> D
    G -->|"Có"| I["Giảm gợi ý và đổi bối cảnh"]
    I --> J["Quan sát vận dụng độc lập"]
    J --> K["Ghi kết quả trong phạm vi phép thử"]
```

## 3. Gợi ý đúng lúc mà không thay người chơi quyết định

### 3.1. Tách mục tiêu, chỉ dẫn thao tác và lời giải

Ba loại thông tin thường bị gộp vào một cửa sổ:

- **Mục tiêu:** “Làm một cây mọc trong luống.”
- **Gợi ý thao tác:** “Dùng hành động Tương tác khi đứng tại đối tượng.”
- **Lời giải cụ thể:** “Đi sang trái một ô, nhặt hạt, đi sang trái hai ô rồi tương tác hai lần.”

Loại thứ ba có thể hữu ích khi người chơi chủ động xin chỉ dẫn sâu hơn. Nhưng nếu luôn hiển thị ngay, một lần hoàn tất không còn là bằng chứng tự xác định chuỗi hành động.

Có thể thiết kế trợ giúp nhiều mức:

| Mức | Nội dung ví dụ | Khi dùng |
| --- | --- | --- |
| Nhắc mục tiêu | “Luống cần một cây đã mọc.” | Xem lại mục tiêu hiện tại |
| Nhắc quan hệ luật | “Hạt phải được gieo trước khi dùng nước.” | Chưa nhận ra tiền đề |
| Gợi ý theo trạng thái | “Bạn đang mang hạt; tìm luống trống.” | Đã hiểu thao tác nhưng mất dấu bước kế |
| Chỉ cách thực hiện | “Tới ô luống rồi dùng Tương tác.” | Người chơi yêu cầu trợ giúp cụ thể |

Đừng gọi mọi trợ giúp là một cờ `hint=true` nếu phép thử cần phân biệt mức hỗ trợ. Nguyên mẫu ở phần sau chỉ có một mức trợ giúp theo trạng thái; bài học ghi rõ giới hạn này thay vì giả vờ đã đo được các mức khác nhau.

### 3.2. Không nhầm yên lặng với bế tắc

Một người đứng yên có thể đang đọc, suy nghĩ, dùng thiết bị hỗ trợ, tạm rời màn hình hoặc đang thực sự mắc kẹt. Vì vậy không nên áp một thời gian ngắn rồi tự hoàn thành hành động hoặc dồn thêm cửa sổ.

Một lựa chọn an toàn cho bản thử là nút “Xem gợi ý” luôn có thể tìm thấy. Nếu bổ sung nhắc tự động, cần quy định:

- Đếm thời gian nào: thời gian chơi chủ động hay thời gian ứng dụng mở?
- Có tạm dừng khi mở menu, chuyển cửa sổ hoặc đang đọc lời thoại không?
- Chỉ mời mở trợ giúp hay tự lộ lời giải?
- Người chơi có thể tắt hoặc hoãn lời nhắc không?
- Có chặn tầm nhìn hoặc giành tiêu điểm khỏi thao tác đang làm không?

Không cần triển khai bộ đếm này nếu nguyên mẫu chưa dùng nó. Một nút trợ giúp rõ ràng có thể đủ cho câu hỏi nghiên cứu ban đầu.

### 3.3. Hiển thị hành động theo ánh xạ hiện tại

Nội dung hướng dẫn nên lưu ý định như `interact`, không chôn phím `E` trong mọi câu. Lớp giao diện tra nhãn tương ứng với thiết bị và ánh xạ mà người chơi đang dùng. Khi đổi thiết bị hoặc gán lại phím, nhãn cập nhật nhưng điều kiện học vẫn gắn với hành động của game.

Không đồng nhất `button_pressed` với `SeedPicked`. Một lần nhấn hợp lệ về mặt đầu vào vẫn có thể bị luật từ chối vì nhân vật không ở ô có hạt. Ngược lại, một thiết bị khác có thể tạo cùng ý định mà không có phím E nào được nhấn.

## 4. Ba trạng thái phải tách rời khi lập trình hướng dẫn

### 4.1. Trạng thái thế giới

Đây là dữ liệu xác định điều gì có thể xảy ra: vị trí nhân vật, hạt còn trên đất không, người chơi đang mang gì, luống đã gieo chưa và còn nước không. Lõi game bảo vệ tính nhất quán của dữ liệu này.

### 4.2. Tiến độ hướng dẫn

Đây là bước đang được giới thiệu: di chuyển, nhặt, gieo, tưới, xem lại hoặc vận dụng. Bộ điều phối hướng dẫn theo dõi sự kiện được lõi luật phát ra rồi chọn nội dung phù hợp. Nó không được tự tăng nước, gieo cây hoặc cấp tiến độ game chỉ vì cửa sổ hướng dẫn đã đóng.

### 4.3. Bằng chứng và trạng thái hỗ trợ

Đây là dấu vết để diễn giải lần thử: sự kiện nào đã hoàn tất bước, ở lượt thử nào, người chơi có mở trợ giúp trong phần vận dụng không. `completed` không nên được đặt tên thành `mastered` nếu hệ thống mới kiểm tra một biến thể đơn giản.

| Tình huống | Thế giới | Hướng dẫn | Diễn giải bằng chứng |
| --- | --- | --- | --- |
| Nhấn Tương tác ở ô trống | Không đổi | Không nhảy bước | Có yêu cầu bị từ chối; chưa có nhặt thành công |
| Nhặt hạt đúng vị trí | Hạt vào túi | Có thể sang bước gieo | Đã thực hiện được trong điều kiện hiện tại |
| Đóng bảng giải thích | Không đổi | Chỉ đóng phần trình bày | Không tạo bằng chứng gieo hoặc tưới |
| Mở trợ giúp khi vận dụng | Không đổi | Giữ mục tiêu hiện tại | Ghi nhận lần vận dụng có trợ giúp |
| Bỏ qua hướng dẫn | Không cấp vật phẩm | Ghi trạng thái bỏ qua | Không tính là đã hoàn tất phép thử |

### Sự kiện cần đúng phiên và xử lý một lần

Khi người chơi bắt đầu lại hoặc sang một khu luyện mới, callback từ phiên cũ không được đóng bước của phiên mới. Một sự kiện nên có nhận diện phiên và lượt chơi trong phiên đó; nếu cơ chế phân phối có thể phát lại, bộ theo dõi cần bỏ qua sự kiện đã nhận.

Trong một engine, có thể nối tín hiệu như `seed_picked` từ lõi luật tới bộ điều phối. Godot cung cấp signals để một đối tượng phản ứng với sự kiện của đối tượng khác, giúp giảm ràng buộc trực tiếp. Cơ chế kết nối không tự bảo đảm sự kiện đúng nghĩa; nhóm vẫn phải quyết định ai được phát nó và lúc nào.

## 5. Ví dụ hoàn chỉnh: khu luyện “Gieo một hạt”

Đây là nguyên mẫu tự xây dựng, không phải kết quả thử trên người chơi. Chương trình chạy trong terminal bằng Node.js, dùng thế giới một hàng năm ô để tập trung vào logic học và phản hồi. Nó không có đồ họa, âm thanh, hệ thống lưu hoặc tiến độ chiến dịch.

### 5.1. Luật và mục đích phép thử

- Bản có hướng dẫn bắt đầu ở ô 0; hạt ở ô 1; luống ở ô 3.
- Nhân vật đi mỗi lần một ô trong miền 0–4.
- Ở ô có hạt, `Tương tác` đưa hạt vào túi.
- Ở luống trống, `Tương tác` gieo hạt đang mang.
- Ở luống đã gieo, `Tương tác` dùng một đơn vị nước để cây mọc.
- Nước ban đầu bằng 1; hành động bị từ chối không tiêu nước và không làm tiến độ hướng dẫn tăng.
- Sau lần có hướng dẫn, người chơi tự chọn bắt đầu phần vận dụng. Bản mới bắt đầu ở ô 4; hạt ở ô 3; luống ở ô 1.
- Phần vận dụng chỉ hiện mục tiêu tổng thể. Mở trợ giúp là hợp lệ, nhưng kết quả phải ghi là có trợ giúp.
- Không có giới hạn thời gian; người chơi có thể xem lại, bắt đầu lại hoặc bỏ qua khu luyện.

Cấu hình thứ hai đổi hướng và vị trí để không chấp nhận việc ghi nhớ chuỗi phím đi sang phải như khả năng vận dụng. Đây vẫn chỉ là một phép thử gần với tình huống đã học, không phải đánh giá toàn bộ năng lực chơi game.

### 5.2. Bảng tiến độ

| Bước | Thông tin mặc định | Bằng chứng sang bước |
| --- | --- | --- |
| `MOVE` | Mời tới ô hạt | `Moved` tới ô hạt |
| `PICK` | Giới thiệu Tương tác với vật phẩm | `SeedPicked` |
| `PLANT` | Nhắc mang hạt tới luống | `SeedPlanted` |
| `WATER` | Nêu luống đã gieo và chi phí nước | `PlantGrown` |
| `REVIEW` | Tổng kết quan hệ nhặt–gieo–tưới | Người chơi chọn bắt đầu phần vận dụng |
| `TRANSFER` | Chỉ giao mục tiêu làm cây mọc | `PlantGrown` trong thế giới mới |
| `COMPLETE` | Kết quả và mức trợ giúp | Không gắn thêm nhãn thành thạo |
| `SKIPPED` | Đã bỏ qua khu luyện | Không cấp bằng chứng hoàn tất |

### 5.3. Chương trình tự chứa

Lưu nội dung sau thành `gieo-mot-hat.mjs`. Chạy `node gieo-mot-hat.mjs` để tương tác, hoặc `node gieo-mot-hat.mjs --demo` để xem một lượt mẫu có kiểm tra. Mã dùng các module có sẵn của Node, không cần cài gói phụ thuộc.

```javascript
import assert from 'node:assert/strict';
import { createInterface } from 'node:readline/promises';
import { stdin, stdout } from 'node:process';

const STEPS = new Set([
  'MOVE', 'PICK', 'PLANT', 'WATER', 'REVIEW',
  'TRANSFER', 'COMPLETE', 'SKIPPED'
]);

function makeWorld(transfer = false) {
  return {
    pos: transfer ? 4 : 0,
    seedAt: transfer ? 3 : 1,
    bedAt: transfer ? 1 : 3,
    seedOnGround: true,
    carrying: false,
    planted: false,
    grown: false,
    water: 1,
    revision: 0
  };
}

function checkWorld(w) {
  assert(Number.isInteger(w.pos) && w.pos >= 0 && w.pos <= 4);
  assert(Number.isInteger(w.revision) && w.revision >= 0);
  assert(Number.isInteger(w.water) && w.water >= 0 && w.water <= 1);
  const seedLocations = Number(w.seedOnGround) +
    Number(w.carrying) + Number(w.planted);
  assert.equal(seedLocations, 1, 'Hạt có đúng một nơi tồn tại');
  assert(!w.grown || (w.planted && w.water === 0));
}

// Lõi luật không biết bước hướng dẫn, giao diện hay phím vật lý.
function reduceWorld(w, intent) {
  checkWorld(w);
  const reject = reason => ({ world: w, events: [], reason });
  if (!intent || typeof intent !== 'object') {
    return reject('Ý định không hợp lệ.');
  }
  let next = { ...w };
  let event;
  if (intent.type === 'move') {
    if (intent.delta !== -1 && intent.delta !== 1) {
      return reject('Mỗi lần chỉ đi sang ô liền kề.');
    }
    const to = w.pos + intent.delta;
    if (to < 0 || to > 4) return reject('Đã tới biên khu luyện.');
    next.pos = to;
    event = { type: 'Moved', from: w.pos, to };
  } else if (intent.type === 'interact') {
    if (w.pos === w.seedAt && w.seedOnGround) {
      next.seedOnGround = false;
      next.carrying = true;
      event = { type: 'SeedPicked' };
    } else if (w.pos === w.bedAt && !w.planted && w.carrying) {
      next.carrying = false;
      next.planted = true;
      event = { type: 'SeedPlanted' };
    } else if (w.pos === w.bedAt && w.planted &&
               !w.grown && w.water > 0) {
      next.water -= 1;
      next.grown = true;
      event = { type: 'PlantGrown' };
    } else if (w.pos === w.bedAt && w.grown) {
      return reject('Cây đã mọc; không dùng thêm nước.');
    } else if (w.pos === w.bedAt) {
      return reject('Luống chưa có hạt.');
    } else {
      return reject('Không có đối tượng phù hợp tại ô này.');
    }
  } else {
    return reject('Ý định chưa được hỗ trợ.');
  }
  next.revision = w.revision + 1;
  checkWorld(next);
  return { world: next, events: [event], reason: null };
}

let sessionSerial = 0;

class LearningSession {
  constructor() {
    this.sessionId = ++sessionSerial;
    this.world = makeWorld();
    this.run = 1;
    this.step = 'MOVE';
    this.seen = new Set();
    this.evidence = [];
    this.journal = [];
    this.transferAssisted = false;
    this.result = null;
  }

  observe(event) {
    // Chỉ nhận sự kiện do lõi của phiên này tạo, không nhận từ input thô.
    if (event.sessionId !== this.sessionId || event.run !== this.run ||
        this.seen.has(event.id)) return;
    this.seen.add(event.id);
    let target = null;
    if (this.step === 'MOVE' && event.type === 'Moved' &&
        event.to === this.world.seedAt) target = 'PICK';
    if (this.step === 'PICK' && event.type === 'SeedPicked') target = 'PLANT';
    if (this.step === 'PLANT' && event.type === 'SeedPlanted') target = 'WATER';
    if (this.step === 'WATER' && event.type === 'PlantGrown') target = 'REVIEW';
    if (this.step === 'TRANSFER' && event.type === 'PlantGrown') {
      target = 'COMPLETE';
      this.result = this.transferAssisted
        ? 'Hoàn tất phần vận dụng, có mở trợ giúp.'
        : 'Hoàn tất phần vận dụng, không mở trợ giúp.';
    }
    if (target) {
      this.evidence.push({
        step: this.step, eventId: event.id, run: this.run,
        sessionId: this.sessionId
      });
      this.step = target;
    }
    assert(STEPS.has(this.step));
  }

  perform(intent) {
    if (['REVIEW', 'COMPLETE', 'SKIPPED'].includes(this.step)) {
      return { accepted: false, message: 'Khu hiện tại đã khép lại.' };
    }
    const answer = reduceWorld(this.world, intent);
    this.world = answer.world;
    this.journal.push({
      kind: 'intent', run: this.run, intent,
      accepted: answer.events.length > 0, reason: answer.reason
    });
    if (answer.reason) return { accepted: false, message: answer.reason };
    for (const e of answer.events) {
      const event = {
        ...e, sessionId: this.sessionId, run: this.run,
        id: `${this.sessionId}:${this.run}:${this.world.revision}:${e.type}`
      };
      this.journal.push({ kind: 'event', ...event });
      this.observe(event);
    }
    return { accepted: true, message: answer.events[0].type };
  }

  beginTransfer() {
    if (this.step !== 'REVIEW') {
      return 'Chưa tới bước chuyển sang khu vận dụng.';
    }
    this.run += 1;
    this.world = makeWorld(true);
    this.step = 'TRANSFER';
    this.transferAssisted = false;
    this.seen.clear();
    this.journal.push({ kind: 'transfer_started', run: this.run });
    return 'Khu mới đã sẵn sàng. Hãy tự làm một cây mọc.';
  }

  help() {
    if (this.step === 'TRANSFER') this.transferAssisted = true;
    this.journal.push({ kind: 'help_opened', run: this.run, step: this.step });
    const w = this.world;
    if (w.grown) return 'Hạt đã được gieo và dùng một nước để mọc.';
    if (w.seedOnGround) {
      return `Tới ô ${w.seedAt}, dùng Tương tác để nhặt hạt.`;
    }
    if (w.carrying) {
      return `Bạn đang mang hạt. Tới luống ô ${w.bedAt} rồi dùng Tương tác.`;
    }
    return `Luống ô ${w.bedAt} đã gieo. Tương tác tại đó dùng một nước để tưới.`;
  }

  skip() {
    if (this.step === 'COMPLETE' || this.step === 'SKIPPED') return;
    this.journal.push({ kind: 'skipped', run: this.run, step: this.step });
    this.step = 'SKIPPED';
    this.result = 'Đã bỏ qua khu luyện; không ghi nhận hoàn tất vận dụng.';
  }

  objective() {
    const w = this.world;
    const text = {
      MOVE: `Đi tới hạt ở ô ${w.seedAt}.`,
      PICK: `Nhặt hạt ở ô ${w.seedAt} bằng Tương tác.`,
      PLANT: `Mang hạt tới luống ô ${w.bedAt} và gieo bằng Tương tác.`,
      WATER: `Tưới luống ô ${w.bedAt} bằng Tương tác; chi phí một nước.`,
      REVIEW: 'Đã nhặt, gieo rồi tưới. Chọn t để tự vận dụng ở khu mới.',
      TRANSFER: 'Tự làm một cây mọc trong luống. Có thể chọn h để mở trợ giúp.',
      COMPLETE: this.result,
      SKIPPED: this.result
    };
    return text[this.step];
  }

  view() {
    const w = this.world;
    const cells = Array.from({ length: 5 }, (_, x) => {
      const tags = [];
      if (x === w.pos) tags.push('Bạn');
      if (x === w.seedAt && w.seedOnGround) tags.push('Hạt');
      if (x === w.bedAt) {
        tags.push(w.grown ? 'Cây mọc' : w.planted ? 'Đã gieo' : 'Luống');
      }
      return `${x}[${tags.join(',') || 'Trống'}]`;
    });
    return `${cells.join(' ')}\nTúi: ${w.carrying ? '1 hạt' : 'trống'}; ` +
      `nước: ${w.water}\n${this.objective()}`;
  }
}

function finishCurrentWorld(s, direction) {
  // Chỉ dùng trong lượt mẫu, không phải cơ chế tự chơi của hướng dẫn.
  for (const intent of [
    { type: 'move', delta: direction }, { type: 'interact' },
    { type: 'move', delta: direction }, { type: 'move', delta: direction },
    { type: 'interact' }, { type: 'interact' }
  ]) {
    const r = s.perform(intent);
    assert(r.accepted, r.message);
  }
}

function demo() {
  const s = new LearningSession();
  const before = JSON.stringify(s.world);
  assert.equal(s.perform({ type: 'interact' }).accepted, false);
  assert.equal(JSON.stringify(s.world), before);
  assert.equal(s.step, 'MOVE');
  finishCurrentWorld(s, 1);
  assert.equal(s.step, 'REVIEW');
  assert.equal(s.evidence.length, 4);
  console.log(s.view());
  s.beginTransfer();
  finishCurrentWorld(s, -1);
  assert.equal(s.step, 'COMPLETE');
  assert.equal(s.transferAssisted, false);
  assert.equal(s.evidence.length, 5);
  console.log(s.view());
  console.log('Kiểm tra lượt mẫu: PASS');
}

async function play() {
  const io = createInterface({ input: stdin, output: stdout });
  let session = new LearningSession();
  console.log('a: trái | d: phải | e: Tương tác | h: trợ giúp');
  console.log('t: sang phần vận dụng | r: luyện lại từ đầu | s: bỏ qua | q: thoát');
  try {
    while (true) {
      console.log('\n' + session.view());
      const key = (await io.question('Chọn lệnh: ')).trim().toLowerCase();
      if (key === 'q') break;
      if (key === 'r') {
        session = new LearningSession();
        console.log('Đã bắt đầu một lượt luyện mới.');
      } else if (key === 'h') {
        console.log(session.help());
      } else if (key === 't') {
        console.log(session.beginTransfer());
      } else if (key === 's') {
        session.skip();
        console.log(session.result ?? 'Khu luyện đã kết thúc.');
      } else if (key === 'a' || key === 'd') {
        console.log(session.perform({ type: 'move', delta: key === 'a' ? -1 : 1 }).message);
      } else if (key === 'e') {
        console.log(session.perform({ type: 'interact' }).message);
      } else {
        console.log('Lệnh không hợp lệ; trạng thái không đổi.');
      }
    }
  } finally {
    io.close();
  }
}

if (process.argv.includes('--demo')) demo();
else if (!process.argv.includes('--library')) await play();
```

Cờ `--library` chỉ để nạp định nghĩa mà không mở giao diện khi kiểm tra tự động. Nó không mở khóa hoặc đánh dấu hoàn tất bước nào.

### 5.4. Đọc dấu vết lượt mẫu

| Thao tác | Kết quả thế giới | Bước hướng dẫn sau xử lý |
| --- | --- | --- |
| `e` tại ô 0 | Bị từ chối, không đổi hạt hoặc nước | `MOVE` |
| `d` tới ô 1 | Vị trí thành 1 | `PICK` |
| `e` | Hạt vào túi | `PLANT` |
| `d`, `d` tới ô 3 | Chỉ đổi vị trí | `PLANT` |
| `e` | Hạt rời túi, luống đã gieo | `WATER` |
| `e` | Nước từ 1 xuống 0, cây mọc | `REVIEW` |
| `t` | Tạo thế giới mới, vị trí 4 | `TRANSFER` |
| `a`, `e`, `a`, `a`, `e`, `e` | Nhặt hạt ô 3, gieo và tưới luống ô 1 | `COMPLETE` |

Bản mới không hiện câu “sang trái tới ô 3 rồi nhấn e”, nhưng vẫn hiển thị hạt, luống, túi và nước. Không hướng dẫn từng bước khác với không cung cấp thông tin để ra quyết định.

### 5.5. Vì sao chia chương trình như vậy?

1. **Lõi luật độc lập với bài học.** `reduceWorld` có thể được dùng trong một màn không hướng dẫn. Việc ẩn lời nhắc không làm luật nhặt, gieo hoặc tưới thay đổi.
2. **Chốt bước bằng sự kiện thành công.** `perform` tạo sự kiện sau cập nhật hợp lệ. Nhấn `e` ở ô trống chỉ ghi yêu cầu bị từ chối, không sinh `SeedPicked` giả.
3. **Tách đổi khu khỏi thao tác cuối.** Cây mọc đưa tới `REVIEW`; người chơi tự chọn `t`. Không tự dịch chuyển ngay khi họ còn đang đọc phản hồi thành công.
4. **Ghi mức hỗ trợ trong phần vận dụng.** `transferAssisted` không làm phần thử thất bại; nó làm kết luận trung thực hơn. Không mở trợ giúp cũng không chứng minh người chơi chưa nhận hỗ trợ ngoài chương trình.
5. **Không biến bỏ qua thành thành thạo.** `SKIPPED` có kết quả riêng. Trong sản phẩm thật, cho bỏ qua khu luyện và cho chơi lại không nên buộc sửa tiến độ chiến dịch.

### 5.6. Những biên cần kiểm tra

- Ở biên trái, đi trái bị từ chối và không qua bước di chuyển.
- Sau khi đã nhặt, tương tác lại tại vị trí hạt cũ không tạo hạt thứ hai.
- Tưới là hành động sau khi gieo; không có nhánh tự gieo và tưới chỉ bằng một sự kiện giao diện.
- Khi ở `REVIEW`, input di chuyển không làm thế giới cũ chạy ngầm rồi ảnh hưởng khu mới.
- Một sự kiện đã xử lý không tạo bản ghi hoàn tất bước thứ hai nếu được phát lại.
- Sự kiện có `run` cũ không hoàn tất nhiệm vụ trong phần vận dụng; `sessionId` khác còn chặn sự kiện từ một lượt luyện đã khởi động lại.
- Mở trợ giúp nhiều lần không cấp thêm nước hoặc thay kết quả thế giới.
- Sau `COMPLETE` hoặc `SKIPPED`, hành động game bị chặn trong khu luyện này; `r` tạo lượt mới. Đây là chính sách của nguyên mẫu, không phải quy tắc bắt buộc cho mọi game.

`observe` là điểm nhận sự kiện nội bộ, không phải cổng nhận lời khẳng định hoàn thành từ máy khách qua mạng. Trong game nhiều người, dữ kiện có thẩm quyền phải đến từ hệ thống chịu trách nhiệm luật. Thêm trường `run` không tự biến một thông điệp không đáng tin thành bằng chứng hợp lệ.

## 6. Kiểm tra người chơi học gì, thay vì chỉ đếm hoàn tất

### 6.1. Kết quả nào trả lời câu hỏi nào?

| Dấu vết hoặc quan sát | Có thể nói | Không nên suy ra ngay |
| --- | --- | --- |
| Hoàn tất bốn bước có gợi ý | Hoàn tất chuỗi có trợ giúp trong bản dựng đã thử | Đã nhớ toàn bộ luật |
| Sang phần mới và hoàn tất không mở h | Không cần trợ giúp trong chương trình ở biến thể này | Không từng nhận lời nhắc từ người quan sát |
| Nhiều lần tương tác ở ô trống | Có lỗi chọn ngữ cảnh hoặc điều khiển cần xem lại | Chắc chắn chưa đọc hướng dẫn |
| Không dùng trợ giúp rồi thoát | Chưa hoàn tất lần thử | Đã hiểu nên không cần luyện |
| Hoàn tất chậm | Tốn thời gian trong điều kiện đã quan sát | Hướng dẫn kém hoặc người chơi thiếu khả năng |

Một phiên thử nhỏ có thể gồm:

1. Nói rõ đây là thử nguyên mẫu, không phải kiểm tra năng lực cá nhân.
2. Giao mục tiêu chung, tránh đọc lại đúng đường đi trước khi người tham gia thử.
3. Ghi các lần người quan sát đã nói thêm; đừng gộp vào nhóm không hỗ trợ chỉ vì người chơi không nhấn h.
4. Sau phần có gợi ý, hỏi ngắn “Khi đứng ở luống trống, điều gì cần có trước khi Tương tác có tác dụng?”.
5. Cho thử biến thể vị trí mới, ghi chuỗi lệnh và việc mở trợ giúp.
6. Hỏi họ dự đoán điều gì xảy ra nếu tưới trước khi gieo; không chỉ hỏi “có dễ hiểu không?”.

Không bắt người chơi vừa suy nghĩ thành lời vừa thực hiện nhiệm vụ phản xạ nếu điều đó làm thay đổi chính khả năng muốn quan sát. Chọn cách hỏi trong hoặc sau phiên phù hợp với câu hỏi thử.

### 6.2. Dữ liệu đủ để chẩn đoán nhưng không quá mức

Nguyên mẫu lưu nhật ký trong bộ nhớ, không gửi ra ngoài. Để đối chiếu một lỗi tiến độ, thường cần biết:

- Phiên bản nội dung hướng dẫn và cấu hình đang thử.
- Bước hiện tại, mã lượt, hành động yêu cầu, kết quả nhận hoặc từ chối.
- Sự kiện đã chốt bước và mức trợ giúp trong lần vận dụng.
- Lời nhắc từ người quan sát, nếu đang làm thử nghiệm có người hướng dẫn.

Không cần thu tên thật hoặc toàn bộ thao tác ngoài game để trả lời những câu hỏi này. Nếu sản phẩm gửi dữ liệu về máy chủ, phải thiết kế quyền thu thập, thời hạn lưu và cách xử lý phù hợp; nguyên mẫu ở đây không triển khai thu thập đó.

### 6.3. Một ví dụ diễn giải có giới hạn

Giả sử một vòng thử minh họa có sáu người hoàn tất phần có gợi ý. Ở phần vận dụng, ba người tự hoàn tất, hai người mở trợ giúp rồi hoàn tất, một người thoát. Nếu hai người trong nhóm “không mở h” còn được người quan sát chỉ vị trí luống, không thể báo ba người đã vận dụng độc lập.

Cách báo trung thực hơn là tách các nhóm theo đúng dữ kiện hỗ trợ đã ghi. Nếu thiếu ghi chép, đánh dấu không xác định thay vì đoán. Tỷ lệ hoàn tất còn cần ghi mẫu số và điều kiện; không loại người thoát chỉ để tỷ lệ trông tốt hơn.

Các con số này là ví dụ dạy cách đọc dữ liệu, không phải kết quả nghiên cứu thực tế hoặc ngưỡng chất lượng phổ quát.

## Lỗi thường gặp và cách sửa

| Cách làm | Điều có thể sai | Cách điều chỉnh |
| --- | --- | --- |
| Qua bước khi một phím được nhấn | Hành động bị luật từ chối nhưng hướng dẫn vẫn tiến | Nghe sự kiện kết quả từ lõi và đối chiếu đúng ngữ cảnh |
| Khóa mọi hành động ngoài một nút sáng | Người chơi học cách làm theo đèn, chưa học điều kiện | Cho thực hành an toàn với lựa chọn, rồi đổi bối cảnh |
| Giấu mục tiêu khi muốn giảm trợ giúp | Thất bại do không biết phải làm gì, không phải thiếu hiểu luật | Giữ mục tiêu rõ; chỉ giảm phần chỉ lời giải |
| Thêm một hộp thoại dài trước khi được chơi | Tăng lượng phải nhớ trước khi có ngữ cảnh | Chia theo tiền đề và đặt thông tin gần lúc dùng |
| Tự hoàn tất sau vài giây đứng yên | Bỏ qua quyền tự thử và khiến dữ liệu hoàn tất sai nghĩa | Mời mở trợ giúp; tách trợ giúp tự động khỏi thành công độc lập |
| Bỏ qua được tính như hoàn tất | Gắn nhãn hiểu luật khi chưa có bằng chứng | Lưu `skipped` riêng và cho xem lại |
| Tutorial dùng luật khác màn chính | Người chơi thực hiện được trong bài nhưng sai ở game thật | Dùng lại lõi luật, công khai những khác biệt cố ý của khu luyện |

Ở bản đồ họa, cần kiểm tra thêm việc lời nhắc che đối tượng, màu là tín hiệu duy nhất, chữ biến mất khi chưa đọc xong hoặc focus nhảy sang nút mới. Những lỗi này có thể cản việc học dù máy trạng thái không có lỗi.

Bản lưu XAG 109 trên Microsoft Learn nêu việc cho xem lại mục tiêu và tiếp cận lại hướng dẫn; cũng phân biệt hướng dẫn cơ chế với một màn hình tĩnh chỉ liệt kê điều khiển. Khi dùng cho yêu cầu sản phẩm, cần tra bản hướng dẫn Xbox hiện hành thay vì coi trang lưu trữ là chuẩn mới nhất.

## Bài thực hành

### Bài 1. Chọn bằng chứng đúng

Một nguyên mẫu có ba sự kiện: `InteractPressed`, `SeedPicked` và `HintClosed`. Nhân vật đang ở ô 0, hạt ở ô 1. Người chơi nhấn Tương tác hai lần rồi đóng trợ giúp, sau đó đi tới ô 1 và nhặt hạt.

Hãy lập bảng chỉ ra sự kiện nào có thể đóng bước nhặt, vì sao hai sự kiện còn lại không đủ và cần ghi điều gì nếu người quan sát đã chỉ vị trí hạt. Không thay đổi luật nhặt chỉ để lượt thử dễ hoàn tất.

### Bài 2. Đối chiếu phần vận dụng

Dùng chính luật khu luyện. Bản vận dụng bắt đầu ở ô 4, hạt ở ô 3, luống ở ô 1, nước bằng 1. Chuỗi lệnh là `e, a, e, a, a, e, h, e`.

Ghi vị trí, túi hạt, luống, nước và bước sau từng lệnh. Nêu kết quả có nên gọi là “tự vận dụng không trợ giúp” không. Chỉ dùng dữ kiện của chuỗi; chưa kết luận về khả năng ghi nhớ ngày hôm sau.

### Bài 3. Thiết kế một bài học mới

Game có hai ô A/B và một bình nước. Người chơi chọn một ô rồi Tương tác để tưới; mỗi ô được tưới tối đa một lần. Sau khi tưới một ô, bình hết nước. Mục tiêu học là nhận ra chi phí cơ hội: chọn ô A thì không còn nước cho B trong lượt đó.

Thiết kế một bước giới thiệu có trợ giúp và một tình huống vận dụng, với:

- Dữ kiện bắt đầu và mục tiêu rõ ràng.
- Điều kiện luật và phản hồi khi yêu cầu không hợp lệ.
- Sự kiện có thể ghi bằng chứng hoàn tất.
- Cách phân biệt hiểu đánh đổi với chỉ bấm ô được làm sáng.
- Một trường hợp cần cho luyện lại mà không làm thay đổi dữ liệu của màn chơi chính.

### Bài 4. Khôi phục lượt và xử lý bằng chứng đến muộn

Một khu luyện giả định dạy chuỗi kích hoạt trạm A rồi trạm B. Bộ theo dõi chỉ nhận sự kiện thành công từ lõi game đã được xác minh; nó không tự kích hoạt trạm. Khởi đầu phiên `S8`, lượt `2`, bước `WAIT_A`, chưa có bằng chứng hoặc trợ giúp. Khi nhận `StationActivated(A)` đúng phiên/lượt và chưa xử lý, nó ghi một bằng chứng rồi sang `WAIT_B`; sự kiện B tương ứng đưa sang `COMPLETE`. Sự kiện trùng không tạo bằng chứng mới. Lệnh mở trợ giúp chỉ gắn cờ hỗ trợ, không hoàn tất trạm. Luyện lại tạo phiên mới với bước `WAIT_A`, bằng chứng rỗng và cờ hỗ trợ tắt, không sửa tiến độ chiến dịch.

Xử lý theo thứ tự các bản ghi sau:

| # | Bản ghi |
| --- | --- |
| 1 | `B-old`: trạm B, phiên S8, lượt 1 |
| 2 | `A2`: trạm A, phiên S8, lượt 2 |
| 3 | Phát lại đúng bản ghi `A2` |
| 4 | `B-other`: trạm B, phiên S7, lượt 2 |
| 5 | Người chơi mở trợ giúp của phiên S8/lượt 2 |
| 6 | `B2`: trạm B, phiên S8, lượt 2 |
| 7 | Phát lại đúng bản ghi `B2` |
| 8 | Người chơi chọn luyện lại: tạo phiên S9/lượt 1 |
| 9 | Callback `A2` của phiên S8/lượt 2 đến muộn |

Nộp bảng bước, số bằng chứng và cờ hỗ trợ sau từng dòng; ghi nhãn kết quả sau dòng 6 và trạng thái cuối. Nêu hai điều kiện bắt buộc trước khi một callback được phép tạo bằng chứng. Không dùng thời gian đến hoặc việc cửa sổ đã đóng thay cho nhận diện phiên và kết quả có thẩm quyền.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Bảng phân loại bằng chứng:

| Sự kiện | Có đóng bước nhặt không? | Vì sao? |
| --- | --- | --- |
| `InteractPressed` tại ô 0, hai lần | Không | Chỉ phát ý định; nhân vật không ở ô có hạt, lõi luật từ chối |
| `HintClosed` | Không | Đóng trình bày không chuyển hạt từ đất vào túi |
| `SeedPicked` sau khi tới ô 1 | Có, nếu đúng phiên/lượt và chưa xử lý | Lõi luật đã kiểm tra vị trí, hạt còn trên đất và xác nhận nhặt thành công |

Nếu người quan sát chỉ vị trí, ghi một lần trợ giúp ngoài chương trình cùng bước được hỗ trợ; không gọi đây là chuỗi độc lập chỉ vì không có sự kiện `help_opened`. Việc cuối cùng nhặt đúng vẫn là bằng chứng thực hiện được, nhưng thuộc điều kiện có trợ giúp đã biết.

**Bài 2.** Trạng thái ban đầu là vị trí 4, túi trống, luống trống, nước 1, bước `TRANSFER`.

| Lệnh | Vị trí | Túi | Luống | Nước | Bước |
| --- | --- | --- | --- | --- | --- |
| `e` | 4 | Trống | Trống | 1 | `TRANSFER`, bị từ chối |
| `a` | 3 | Trống | Trống | 1 | `TRANSFER` |
| `e` | 3 | Một hạt | Trống | 1 | `TRANSFER` |
| `a` | 2 | Một hạt | Trống | 1 | `TRANSFER` |
| `a` | 1 | Một hạt | Trống | 1 | `TRANSFER` |
| `e` | 1 | Trống | Đã gieo | 1 | `TRANSFER` |
| `h` | 1 | Trống | Đã gieo | 1 | `TRANSFER`, trợ giúp đã mở |
| `e` | 1 | Trống | Cây mọc | 0 | `COMPLETE`, có trợ giúp |

Nhấn e đầu chuỗi không làm mất nước. Mở h không tưới cây, nhưng làm lần hoàn tất sau đó thuộc nhóm có trợ giúp trong chương trình. Không nên đổi nhãn đó chỉ vì người chơi có thể nói rằng họ đã biết đáp án trước khi mở h; muốn phân biệt lý do mở cần dữ liệu bổ sung.

**Bài 3.** Một phương án: trong bước đầu, công khai bình có một nước, cho chọn A hoặc B và hiển thị bình về 0 sau `PlotWatered`. Sau đó thử tưới ô còn lại để nhận thông báo hết nước, không phát thêm `PlotWatered`. Bước vận dụng cho hai ô mang phần thưởng khác nhau và giao mục tiêu cụ thể, chẳng hạn cần tưới ô cho một hạt giống thay vì ô cho một điểm trang trí. Yêu cầu người chơi dự đoán hệ quả trước khi chọn, rồi đối chiếu sau hành động. Hoàn tất phép thử cần ghi cả lựa chọn và điều kiện mục tiêu, không chỉ sự kiện bất kỳ ô nào được tưới. Cho mở lại một bản sao khu luyện với bình một nước; không cộng hoặc trừ nước của chiến dịch. Phần thưởng và mục tiêu là dữ kiện thiết kế mới, phải ghi rõ trong đặc tả chứ không tự suy rằng mọi người ưu tiên cùng một thứ.

**Bài 4.** Bảng dưới chỉ mô tả tiến độ hướng dẫn. Sự kiện được dùng làm bằng chứng không được áp dụng lại như một lệnh kích hoạt trạm trong thế giới.

| Dòng | Bước sau xử lý | Bằng chứng hiện tại | Có trợ giúp? | Lý do |
| --- | --- | --- | --- | --- |
| 1 | `WAIT_A` | 0 | Không | Lượt 1 đã cũ; bỏ qua dù cùng phiên S8 |
| 2 | `WAIT_B` | 1 | Không | A được xác nhận trong đúng phiên/lượt và chưa ghi nhận |
| 3 | `WAIT_B` | 1 | Không | Cùng mã A2, không tạo bằng chứng thứ hai |
| 4 | `WAIT_B` | 1 | Không | S7 khác phiên hiện hành S8 |
| 5 | `WAIT_B` | 1 | Có | Mở trợ giúp không phải kết quả kích hoạt B |
| 6 | `COMPLETE` | 2 | Có | B2 đúng ngữ cảnh và đúng bước chờ B |
| 7 | `COMPLETE` | 2 | Có | Phát lại không tạo một lần hoàn tất mới |
| 8 | `WAIT_A` | 0 | Không | Bắt đầu S9/lượt 1 độc lập, không cấp tiến độ chiến dịch |
| 9 | `WAIT_A` | 0 | Không | A2 thuộc phiên/lượt cũ; không được làm S9 nhảy bước |

Sau dòng 6 chỉ có thể báo “hoàn tất chuỗi trong lượt S8/2, có mở trợ giúp”. Cuối dòng 9 là lượt luyện mới chưa có bằng chứng, không được gán “đã học lại” từ callback cũ. Nếu lưu lịch sử kết quả, giữ nhãn có hỗ trợ của S8/2 thay vì sửa nó khi S9 khởi động.

Hai điều kiện bắt buộc: **(1)** sự kiện phải là kết quả thành công do đúng lõi luật cung cấp, trong phiên/lượt hiện hành; **(2)** nó chưa được xử lý và phù hợp điều kiện hoàn tất của bước đang chờ. Kiểm tra ngữ cảnh trước, rồi chống trùng và xét bước; chỉ thêm mã vào tập đã thấy không biến input thô thành bằng chứng học. Với callback cũ, ưu tiên bỏ qua chứ không suy đoán theo thời gian nhận.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một bước nghe `InteractPressed` dễ cho kết quả sai hơn bước nghe `SeedPicked` từ lõi luật?
2. Khi bỏ mũi tên chỉ đường, những thông tin nào vẫn cần giữ để việc vận dụng có thể được đánh giá công bằng?
3. Vì sao mã lượt và tập sự kiện đã xử lý giải quyết hai vấn đề khác nhau?
4. Một người hoàn tất phần vận dụng mà không nhấn h có đủ bằng chứng để gắn cờ “thành thạo” không?
5. Vì sao đứng yên một lúc không đủ làm điều kiện tự hoàn thành hành động hoặc tự lộ lời giải?
6. Vì sao nên dùng lại lõi luật của màn chơi chính cho khu luyện, và cần làm gì nếu khu luyện cố ý thay một giới hạn?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Input cho biết yêu cầu được phát; `SeedPicked` cho biết điều kiện đã được kiểm tra và hành động thành công. Khi đứng sai chỗ, hai điều này khác nhau. Nếu nguồn sự kiện không đáng tin, đổi tên sự kiện cũng chưa đủ; cần đúng chủ thể chịu trách nhiệm luật.
2. Cần giữ mục tiêu, cách nhận biết đối tượng, trạng thái liên quan và phương tiện điều khiển có thể tiếp cận. Chỉ bỏ phần đang chỉ trực tiếp chuỗi lời giải muốn kiểm tra, không tạo một bài đo khả năng đoán ý người thiết kế.
3. Mã lượt ngăn sự kiện cũ tác động lượt mới. Tập đã xử lý ngăn cùng sự kiện hợp lệ trong một lượt được tính hai lần. Một mã duy nhất không tự bảo vệ cả hai nếu không được kiểm tra theo đúng ngữ cảnh.
4. Chưa. Đây là bằng chứng hoàn tất một biến thể không dùng trợ giúp trong chương trình; vẫn cần biết trợ giúp ngoài chương trình, điều kiện thử và mục tiêu đánh giá. Khả năng ghi nhớ hoặc chuyển sang cơ chế xa hơn chưa được thử.
5. Người chơi có thể đang đọc, suy nghĩ, điều khiển qua thiết bị hỗ trợ hoặc tạm rời máy. Tự giải thay làm mất quyền thử và khiến dấu vết hoàn tất sai nghĩa; nên cho họ chủ động mở trợ giúp hoặc thiết kế lời mời có thể hoãn, tách biệt với kết quả của luật.
6. Dùng cùng lõi giúp điều kiện và hệ quả được học tiếp tục đúng khi rời khu luyện, tránh “làm được trong tutorial nhưng sai ở màn chính”. Nếu cố ý miễn chi phí hoặc bỏ giới hạn thời gian, công khai điểm khác và thêm bước vận dụng với luật thật; không suy rằng thành công dưới luật đã nới chứng minh thành công ở điều kiện thật.

</details>

## Checklist nghiệm thu hướng dẫn tương tác

- [ ] Mỗi bước có một mục tiêu học quan sát được, không chỉ tên một phím cần nhấn.
- [ ] Các tiền đề như có hạt, đúng vị trí và trạng thái luống được nêu trước khi yêu cầu hành động.
- [ ] Nhãn điều khiển lấy từ ánh xạ hiện hành; điều kiện học gắn với ý định game, không với phím vật lý cố định.
- [ ] Yêu cầu bị luật từ chối không đổi tài nguyên, không phát sự kiện thành công và không tăng tiến độ.
- [ ] Mỗi bước chỉ hoàn tất từ kết quả có thẩm quyền trong đúng phiên/lượt; thử lại callback cũ và bản ghi trùng.
- [ ] Khi giảm gợi ý lời giải, mục tiêu và trạng thái thế giới cần thiết vẫn có thể xem lại.
- [ ] Mở trợ giúp không thực hiện thay hành động; mức hỗ trợ trong và ngoài chương trình được ghi đúng khi diễn giải.
- [ ] Trạng thái xem lại chặn thao tác game cũ; người chơi tự chọn khi bắt đầu phần vận dụng.
- [ ] Bỏ qua và luyện lại có kết quả riêng, không cấp vật phẩm hoặc sửa tiến độ chiến dịch ngoài phạm vi khu luyện.
- [ ] Phần vận dụng thay ít nhất một điều kiện có ý nghĩa và không dùng một lần hoàn tất để gắn nhãn thành thạo.
- [ ] Bản dựng và điều kiện thử được ghi; kết luận phân biệt hoàn tất có hỗ trợ, không hỗ trợ, bỏ qua và chưa xác định.

## Ghi nhớ

Một hướng dẫn tốt không phải nơi game đọc hết luật cho người chơi nghe. Nó là một chuỗi cơ hội thử có phản hồi đáng tin, mức hỗ trợ phù hợp và cách ghi nhận không vượt quá điều đã quan sát. Khi triển khai, hãy giữ luật, tiến độ hướng dẫn và bằng chứng học tách nhau để cả trải nghiệm lẫn kết luận đều có thể được kiểm tra.

## Tài liệu tham khảo

- [Game Accessibility Guidelines — Include interactive tutorials](https://gameaccessibilityguidelines.com/include-interactive-tutorials/): tham khảo cách kết hợp chỉ dẫn với thực hành trong bối cảnh chơi; không phải nguồn của luật hoặc số liệu nguyên mẫu trong bài.
- [Game Accessibility Guidelines — Include contextual in-game help / guidance / tips](https://gameaccessibilityguidelines.com/include-contextual-in-game-helpguidancetips/): tham khảo việc giới thiệu khái niệm theo tình huống và cho lặp lại khu thực hành.
- [Microsoft — XAG 109: Objective clarity, bản lưu trên Microsoft Learn](https://learn.microsoft.com/en-us/xbox/accessibility/xbox-accessibility-guidelines/109): tra hướng dẫn về mục tiêu có thể xem lại, tutorial tương tác và khả năng tiếp cận lại phần hướng dẫn. Trang tự ghi là bản lưu trữ, không tiếp tục cập nhật; khi áp dụng yêu cầu nền tảng cần tra tài liệu Xbox hiện hành.
- [Godot Engine — Using signals](https://docs.godotengine.org/en/stable/getting_started/step_by_step/signals.html): tham khảo cơ chế phát và nhận sự kiện giữa các đối tượng khi nối lõi game, giao diện và bộ điều phối hướng dẫn. Nguyên mẫu trong bài là JavaScript độc lập, không phải mã Godot.
