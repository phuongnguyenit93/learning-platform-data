# Thiết kế mã dựa trên dữ liệu và tham số cấu hình

> Thiết kế dựa trên dữ liệu tách những lựa chọn thường thay đổi khỏi thuật toán thực thi chúng. Nguyên tắc cốt lõi là dữ liệu chỉ được điều khiển những khả năng mà mã đã định nghĩa, sau khi được kiểm tra và chốt vào đúng vòng đời của phiên chơi.

## Mục tiêu học tập

- Phân biệt thuật toán, cấu hình thiết kế và trạng thái đang thay đổi của một ván chơi.
- Chọn tham số có ý nghĩa, ghi đơn vị, miền giá trị và quan hệ giữa các trường.
- Thiết kế đường nạp cấu hình có kiểm tra cú pháp, cấu trúc và ràng buộc nghiệp vụ.
- Dùng cùng một lõi luật để chạy nhiều hồ sơ thiết kế mà không nhân bản nhánh mã.
- Giải thích khi nào áp dụng một bản cấu hình mới và cách tái lập lỗi theo bản đã dùng.

## 1. Dữ liệu thay đổi lựa chọn, mã giữ hợp đồng

Một nguyên mẫu giao hàng có thể bắt đầu bằng đoạn mã gắn trực tiếp các con số:

```javascript
const startingEnergy = 4;
const movementCost = 1;
const recoveryPerRest = 2;
```

Các hằng số không có gì sai. Với một bài thử nhỏ và một phương án, chúng có thể là lựa chọn dễ đọc nhất. Vấn đề xuất hiện khi nhóm muốn thử ba mức tiêu hao, hai bố trí màn và nhiều nhóm người chơi nhưng mỗi thay đổi phải tìm một số ở nhiều chỗ, sửa mã rồi đoán bản dựng đang dùng bộ nào.

Cách tổ chức dựa trên dữ liệu chuyển các lựa chọn thành một **hợp đồng cấu hình**:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Thuật toán | Hệ thống thực hiện phép chuyển nào? | Chỉ trừ năng lượng sau khi bước di chuyển được chấp nhận |
| Cấu hình | Phép chuyển dùng những giá trị nào? | Chi phí mỗi bước là 1 hoặc 2 đơn vị năng lượng |
| Trạng thái phiên | Điều gì đang đúng trong ván này? | Người chơi ở ô `(2, 1)`, còn 2 năng lượng |
| Trình bày | Kết quả được người chơi nhận ra thế nào? | Thanh năng lượng giảm, thông báo vị trí mới |
| Dữ liệu quan sát | Điều gì đã xảy ra trong phép thử? | Số lần nghỉ, số lệnh bị từ chối, phiên bản cấu hình |

Không đặt năng lượng hiện tại vào đối tượng cấu hình dùng chung rồi giảm nó khi một người chơi di chuyển. Đó là trạng thái của riêng phiên, không phải định nghĩa mức thiết kế. Cũng không đặt câu lệnh tùy ý vào JSON rồi thực thi để tránh viết thuật toán. Khi ấy ranh giới dữ liệu và chương trình đã biến mất.

Thiết kế dựa trên dữ liệu không đồng nghĩa với:

- **Mọi thứ đều phải đưa ra tệp:** công thức bảo toàn số dư vẫn thuộc mã nếu người biên tập không cần thay đổi nó.
- **Không còn lập trình:** thêm một loại hành động hoàn toàn mới vẫn có thể cần thêm mã, kiểm thử và cách trình bày.
- **Kiến trúc ECS hoặc data-oriented design:** các cách tổ chức đó có mục tiêu riêng; một chương trình nhỏ dùng hàm thuần vẫn có thể đọc cấu hình.
- **Một tệp JSON tự tạo ra game:** bộ nạp và hệ thực thi phải biết ý nghĩa từng trường.

Ví dụ về mẫu Type Object có thể xem ở [chương của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/type-object.markdown): nó minh họa việc chia sẻ định nghĩa giữa nhiều đối tượng thay vì tạo lớp con cho từng biến thể. Bài này dùng phạm vi hẹp hơn: hồ sơ tham số cho cùng một lõi luật, không xây một ngôn ngữ mô tả hành vi tổng quát.

## 2. Chọn tham số theo quyết định thiết kế

### 2.1. Một trường cần nhiều hơn một cái tên

Tên `speed: 5` chưa đủ rõ. Nó có thể là 5 mét/giây, 5 ô/lượt hoặc 5 điểm ảnh/khung. Các cách hiểu dẫn đến mã cập nhật và phép thử khác nhau.

Một phiếu tham số hữu ích gồm:

| Mục | Ví dụ của nguyên mẫu |
| --- | --- |
| Tên | `moveCost` |
| Ý nghĩa | Năng lượng bị trừ cho một bước hợp lệ sang ô kề |
| Đơn vị | Điểm năng lượng/bước, số nguyên |
| Miền | Từ 1 đến `maxEnergy` |
| Thời điểm đọc | Khi bắt đầu phiên; không đổi giữa một lệnh |
| Quan hệ | Phải có cách phục hồi dương để tiếp tục khi cạn năng lượng |
| Cách kiểm tra | Đi một bước hợp lệ, bước ngoài bảng, bước thiếu năng lượng |
| Chủ đích | Thay đổi nhịp phải nghỉ, không tự khẳng định mức nào “vui hơn” |

Các ngưỡng cụ thể trong bài là lựa chọn cho ví dụ dạy học, không phải mức chuẩn để cân bằng mọi game.

### 2.2. Phân biệt giá trị thiết kế với giá trị suy ra

Nếu `maxEnergy` là trần và `energy` là số dư hiện tại, không cần lưu thêm `energyPercent` trong cùng nguồn dữ liệu. Tính tỷ lệ khi trình bày. Nếu ghi cả ba, một thay đổi có thể cập nhật số dư mà bỏ quên phần trăm.

Tương tự, khoảng cách từ điểm xuất phát tới đích trên bảng chữ nhật không vật cản được tính từ tọa độ. Không ghi thêm `requiredMoves` rồi dùng nó như một con số độc lập, trừ khi trường đó có ý nghĩa thiết kế khác và được kiểm tra quan hệ.

Phân biệt ba loại trường:

1. **Đầu vào tác giả quyết định:** kích thước bảng, vị trí, mức tiêu hao.
2. **Dữ liệu biên dịch từ đầu vào:** đường dẫn tài nguyên đã giải, bảng tra theo ID, số bước ngắn nhất.
3. **Dữ liệu đang chơi:** vị trí hiện tại, số dư, kết quả phiên.

Nhờ vậy, thay đổi một đầu vào không để lại nhiều bản sao cùng diễn đạt một sự thật.

### 2.3. Tham số ít nhưng độc lập thường dễ thử hơn

Cho phép đổi chi phí di chuyển và lượng phục hồi có thể giúp khảo sát nhịp chơi. Thêm tiếp mười hệ số không có câu hỏi thử cụ thể dễ tạo ma trận quá lớn. Với ba lựa chọn cho mỗi tham số, bốn tham số đã có `3^4 = 81` tổ hợp; tám tham số có `3^8 = 6.561` tổ hợp.

Không cần thử hết mọi tổ hợp để học được điều gì, nhưng phải chốt nhóm tham số đang so sánh và giữ những phần khác ổn định. Một hồ sơ là tập thay đổi có tên và lý do, không chỉ một đống số.

## 3. Đường nạp cấu hình là một ranh giới

Đọc được JSON không có nghĩa là dữ liệu dùng được. Có ít nhất bốn cửa kiểm tra:

1. **Cú pháp:** dấu ngoặc, dấu phẩy, chuỗi và số có hợp lệ không?
2. **Cấu trúc:** trường bắt buộc có mặt, kiểu dữ liệu đúng, tên bị gõ sai được nhận ra không?
3. **Quan hệ miền:** điểm đầu nằm trong bảng, năng lượng khởi đầu không vượt trần, ID không trùng.
4. **Khả năng phục vụ phép thử:** đường đi có thể hoàn tất, màn có đọc được, các giá trị có tạo trải nghiệm mong muốn không?

Cửa thứ tư không được giải quyết hoàn toàn bằng bộ kiểm tra schema. Cấu hình có thể hợp lệ về dữ liệu nhưng tạo một màn không thể thắng hoặc một nhịp không thú vị.

```mermaid
flowchart TD
    A["Nguồn cấu hình có revision"] --> B["Đọc và phân tích cú pháp"]
    B --> C["Kiểm tra trường và kiểu"]
    C --> D["Kiểm tra quan hệ miền và ID"]
    D --> E["Tạo bản cấu hình bất biến"]
    E --> F["Chốt hồ sơ vào phiên mới"]
    F --> G["Lõi luật xử lý hành động"]
    G --> H["Quan sát với revision và profile"]
    B --> X["Từ chối và báo vị trí lỗi"]
    C --> X
    D --> X
    H --> A
```

`JSON.parse` chỉ làm bước phân tích cú pháp và tạo giá trị JavaScript, không biết `startEnergy` cần nhỏ hơn `maxEnergy`. Đây là lý do phải có bước kiểm tra riêng sau khi đọc, theo [tài liệu JSON.parse của MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse).

Với JSON Schema, khai báo `properties` không tự làm mọi trường thành bắt buộc và không tự chặn trường ngoài danh sách. Cần chọn chính sách rõ ràng cho `required` và `additionalProperties`; xem [tham chiếu object của JSON Schema](https://json-schema.org/understanding-json-schema/reference/object). Mã ví dụ bên dưới kiểm tra trực tiếp để không cần cài thư viện, không phải một bộ thực thi JSON Schema.

### Chính sách lỗi cũng thuộc thiết kế

Trong công cụ biên tập, báo `profiles[1].moveCost: phải từ 1 đến 6` có ích hơn “cấu hình lỗi”. Khi phát hành, nhóm có thể chọn một bản dự phòng đã kiểm tra nếu tải bản mới thất bại, nhưng phải ghi nhận thực tế bản nào được áp dụng. Không âm thầm đổi một chuỗi sai kiểu thành số hoặc thay tất cả trường thiếu bằng 0.

Giới hạn kích thước tệp và số phần tử còn giúp tránh nạp nhầm một tập dữ liệu quá lớn cho nguyên mẫu. Bộ nạp ví dụ giới hạn chuỗi đầu vào ở 20.000 ký tự, bảng tối đa 20 × 20 và số hồ sơ tối đa 10. Những giới hạn này chỉ phục vụ chương trình nhỏ bên dưới.

## 4. Chốt cấu hình theo vòng đời

### 4.1. Định nghĩa dùng chung, trạng thái dùng riêng

Hai phiên có thể đọc cùng hồ sơ `steady`, nhưng mỗi phiên cần vị trí, năng lượng và cờ giao hàng riêng. Mã tạo trạng thái ban đầu từ cấu hình; nó không dùng chính cấu hình làm bảng trạng thái.

Một quy tắc thuận tiện cho nguyên mẫu:

- Bản cấu hình được kiểm tra một lần khi nạp.
- Nội dung đã chấp nhận không bị sửa trong phiên.
- Khi bắt đầu ván, lưu `schemaVersion`, `revision`, `profileId` cùng kết quả thử.
- Khi cần đổi thông số, tạo một bản cấu hình mới và bắt đầu phiên mới.

Số phiên bản schema biểu thị cấu trúc mà mã hiểu. `revision` biểu thị lần biên tập dữ liệu theo cấu trúc đó. Đổi `moveCost` từ 1 sang 2 không nhất thiết đổi schema; đổi ý nghĩa từ “năng lượng/bước” sang “năng lượng/giây” là thay hợp đồng, không nên giấu dưới một giá trị mới.

### 4.2. Không đổi nền dưới chân một phép chuyển

Giả sử kiểm tra “đủ năng lượng” bằng `moveCost = 2`, rồi một callback tải lại cấu hình làm bước trừ dùng `moveCost = 4`. Lệnh đã qua điều kiện nhưng cập nhật sai hợp đồng. Cần để toàn bộ lệnh dùng một bản dữ liệu nhất quán.

Ở ví dụ, không có hot reload. Nếu sản phẩm cần tính năng này, phải xác định ranh giới áp dụng: phiên mới, màn mới, vòng chơi tiếp theo hoặc chuyển đổi trạng thái có kiểm soát. Khi hạ `maxEnergy`, cần quyết định số dư đang vượt trần được cắt, giữ tạm hay chặn đổi. Khi xóa ID mà save đang tham chiếu, cần migration hoặc thông báo không tương thích, không lấy phần tử đầu tiên thay thế.

### 4.3. Các công cụ engine không loại bỏ vấn đề quyền sở hữu

Godot có Resource để lưu dữ liệu và hỗ trợ biên tập; tài nguyên được chia sẻ giữa các chỗ sử dụng theo cơ chế nạp của engine. Vì vậy, vẫn phải phân biệt định nghĩa dùng chung với dữ liệu từng phiên, thay vì sửa trực tiếp một định nghĩa để cập nhật số dư của riêng người chơi. [Tài liệu Resources của Godot](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html) giải thích vai trò và cách nạp của Resource.

Trong JavaScript, `Object.freeze` chỉ đóng băng trực tiếp đối tượng được gọi. Mã bên dưới đóng băng đệ quy cây JSON đã kiểm tra. Cách đó phù hợp với cây dữ liệu đơn giản không có vòng tham chiếu trong ví dụ, không phải giải pháp tổng quát cho mọi `Map`, `Set`, đối tượng engine hoặc tài nguyên hệ thống. Xem [Object.freeze trên MDN](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze).

## 5. Ví dụ hoàn chỉnh: một lõi luật, hai hồ sơ năng lượng

### 5.1. Mục tiêu và phạm vi

Nguyên mẫu **“Giao hạt qua vườn”** có bảng chữ nhật trống, một người chơi mang một gói hạt từ điểm đầu tới đích. Chương trình chạy bằng dòng lệnh để thể hiện kết quả dữ liệu, không có đồ họa hoặc đầu vào thời gian thực.

Luật cố định trong mã:

- Mỗi lệnh di chuyển đi đúng một ô sang trái, phải, lên hoặc xuống.
- Ra ngoài bảng hoặc thiếu năng lượng thì từ chối, không đổi trạng thái.
- Nghỉ tại bất cứ ô nào phục hồi năng lượng tới trần; nghỉ khi đã đầy bị từ chối.
- Đến đích chưa tự giao hàng. Lệnh `deliver` hợp lệ tại đích trao điểm một lần rồi kết thúc.
- Sau kết thúc, mọi lệnh bị từ chối; muốn chơi lại phải tạo phiên mới.

Cấu hình quyết định kích thước, tọa độ và các lượng năng lượng/điểm. Hai hồ sơ có cùng vị trí đích và phần thưởng, nhưng nhịp phải nghỉ khác nhau. Vì có thể nghỉ ở bất cứ ô nào, không có thời gian hay chi phí nghỉ, chương trình này **không chứng minh hồ sơ `tight` khó hơn hoặc cân bằng hơn**. Nó chỉ cho thấy cùng thuật toán tạo hành vi khác do tham số.

### 5.2. Tệp dữ liệu `game-config.json`

Lưu đúng nội dung sau dưới dạng UTF-8. Tọa độ dùng ô lưới, gốc `(0, 0)` ở góc trên trái; `y` tăng xuống dưới. Tên và ngưỡng đều là dữ liệu giả định của bài.

```json
{
  "schemaVersion": 1,
  "revision": "garden-r1",
  "board": {
    "width": 5,
    "height": 3,
    "start": [0, 1],
    "goal": [4, 1]
  },
  "profiles": [
    {
      "id": "steady",
      "startEnergy": 4,
      "maxEnergy": 6,
      "moveCost": 1,
      "restGain": 2,
      "deliveryReward": 10
    },
    {
      "id": "tight",
      "startEnergy": 3,
      "maxEnergy": 6,
      "moveCost": 2,
      "restGain": 3,
      "deliveryReward": 10
    }
  ]
}
```

Tệp này không chứa vị trí hiện tại hay các câu lệnh JavaScript. `id` là khóa tra cứu ổn định trong dữ liệu, không phải vị trí phần tử. Thứ tự hai hồ sơ có thể đổi mà ý nghĩa của ID không đổi.

### 5.3. Tệp chương trình `data-game.mjs`

Dùng Node.js hỗ trợ ES modules và các module chuẩn dưới đây. Chương trình chỉ đọc tệp cấu hình được chỉ định, không tải mạng hay ghi save. Khối này là toàn bộ chương trình; không cần package bổ sung.

```javascript
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

function fail(path, message) {
  throw new Error(`${path}: ${message}`);
}

function exactObject(value, keys, path) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    fail(path, "phải là object");
  }
  const own = Object.keys(value);
  for (const key of keys) {
    if (!Object.hasOwn(value, key)) fail(`${path}.${key}`, "thiếu trường");
  }
  for (const key of own) {
    if (!keys.includes(key)) fail(`${path}.${key}`, "trường không được hỗ trợ");
  }
}

function integer(value, min, max, path) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    fail(path, `phải là số nguyên từ ${min} đến ${max}`);
  }
}

function identifier(value, path) {
  if (typeof value !== "string" || !/^[a-z0-9][a-z0-9._-]{0,63}$/.test(value)) {
    fail(path, "phải là ID ASCII thường, dài 1–64 ký tự");
  }
}

function point(value, board, path) {
  if (!Array.isArray(value) || value.length !== 2) {
    fail(path, "phải có đúng hai tọa độ [x, y]");
  }
  integer(value[0], 0, board.width - 1, `${path}[0]`);
  integer(value[1], 0, board.height - 1, `${path}[1]`);
}

function deepFreeze(value) {
  if (value && typeof value === "object") {
    for (const child of Object.values(value)) deepFreeze(child);
    Object.freeze(value);
  }
  return value;
}

function loadConfig(text) {
  if (typeof text !== "string" || text.length > 20000) {
    fail("config", "đầu vào phải là chuỗi không quá 20000 ký tự");
  }
  let c;
  try {
    c = JSON.parse(text);
  } catch {
    fail("config", "JSON sai cú pháp");
  }
  exactObject(c, ["schemaVersion", "revision", "board", "profiles"], "config");
  if (c.schemaVersion !== 1) fail("schemaVersion", "chỉ hỗ trợ phiên bản 1");
  identifier(c.revision, "revision");
  exactObject(c.board, ["width", "height", "start", "goal"], "board");
  integer(c.board.width, 1, 20, "board.width");
  integer(c.board.height, 1, 20, "board.height");
  point(c.board.start, c.board, "board.start");
  point(c.board.goal, c.board, "board.goal");
  if (c.board.start.every((v, i) => v === c.board.goal[i])) {
    fail("board.goal", "ví dụ yêu cầu đích khác điểm đầu");
  }
  if (!Array.isArray(c.profiles) || c.profiles.length < 1 || c.profiles.length > 10) {
    fail("profiles", "phải có 1–10 hồ sơ");
  }
  const ids = new Set();
  c.profiles.forEach((p, i) => {
    const path = `profiles[${i}]`;
    exactObject(p, ["id", "startEnergy", "maxEnergy", "moveCost",
      "restGain", "deliveryReward"], path);
    identifier(p.id, `${path}.id`);
    if (ids.has(p.id)) fail(`${path}.id`, "ID bị trùng");
    ids.add(p.id);
    integer(p.maxEnergy, 1, 100, `${path}.maxEnergy`);
    integer(p.startEnergy, 0, p.maxEnergy, `${path}.startEnergy`);
    integer(p.moveCost, 1, p.maxEnergy, `${path}.moveCost`);
    integer(p.restGain, 1, 100, `${path}.restGain`);
    integer(p.deliveryReward, 0, 1000, `${path}.deliveryReward`);
  });
  return deepFreeze(c);
}

const DIRECTIONS = Object.freeze({
  left: Object.freeze([-1, 0]), right: Object.freeze([1, 0]),
  up: Object.freeze([0, -1]), down: Object.freeze([0, 1])
});

function createGame(config, profileId) {
  // Chỉ gọi bằng kết quả của loadConfig trong module này.
  const profile = config.profiles.find(p => p.id === profileId);
  if (!profile) fail("profileId", `không có hồ sơ ${profileId}`);
  const board = config.board;
  let state = deepFreeze({
    position: [...board.start], energy: profile.startEnergy,
    delivered: false, phase: "playing", score: 0
  });
  const snapshot = () => ({ ...state, position: [...state.position] });
  const tag = Object.freeze({
    schemaVersion: config.schemaVersion,
    revision: config.revision, profileId: profile.id
  });

  function dispatch(command) {
    const reject = reason => ({
      accepted: false, reason, events: [], state: snapshot()
    });
    if (state.phase !== "playing") return reject("finished");
    if (typeof command !== "string") return reject("invalid-command");
    let next;
    let event;
    if (Object.hasOwn(DIRECTIONS, command)) {
      const [dx, dy] = DIRECTIONS[command];
      const x = state.position[0] + dx;
      const y = state.position[1] + dy;
      if (x < 0 || x >= board.width || y < 0 || y >= board.height) {
        return reject("outside-board");
      }
      if (state.energy < profile.moveCost) return reject("not-enough-energy");
      next = { ...state, position: [x, y], energy: state.energy - profile.moveCost };
      event = { kind: "moved", position: [x, y], cost: profile.moveCost };
    } else if (command === "rest") {
      const energy = Math.min(profile.maxEnergy, state.energy + profile.restGain);
      if (energy === state.energy) return reject("energy-full");
      next = { ...state, energy };
      event = { kind: "rested", gained: energy - state.energy };
    } else if (command === "deliver") {
      if (!state.position.every((v, i) => v === board.goal[i])) {
        return reject("not-at-goal");
      }
      next = { ...state, delivered: true, phase: "won",
        score: state.score + profile.deliveryReward };
      event = { kind: "delivered", reward: profile.deliveryReward };
    } else {
      return reject("unknown-command");
    }
    // Commit duy nhất, sau mọi điều kiện. Dữ liệu trả ra không sở hữu state nội bộ.
    state = deepFreeze(next);
    return { accepted: true, reason: "ok", events: [event], state: snapshot() };
  }
  return Object.freeze({ snapshot, dispatch, tag });
}

function runRoute(config, profileId) {
  const p = config.profiles.find(x => x.id === profileId);
  const game = createGame(config, profileId);
  const [sx, sy] = config.board.start;
  const [gx, gy] = config.board.goal;
  const route = [
    ...Array(Math.abs(gx - sx)).fill(gx > sx ? "right" : "left"),
    ...Array(Math.abs(gy - sy)).fill(gy > sy ? "down" : "up")
  ];
  let rests = 0;
  for (const command of route) {
    while (game.snapshot().energy < p.moveCost) {
      assert.equal(game.dispatch("rest").accepted, true);
      rests += 1;
    }
    assert.equal(game.dispatch(command).accepted, true);
  }
  assert.equal(game.dispatch("deliver").accepted, true);
  const won = game.snapshot();
  assert.equal(won.phase, "won");
  assert.equal(won.score, p.deliveryReward);
  assert.equal(game.dispatch("deliver").reason, "finished");
  assert.deepEqual(game.snapshot(), won);
  return { ...game.tag, moves: route.length, rests, state: won };
}

function selfTest(config) {
  const id = config.profiles[0].id;
  const a = createGame(config, id);
  const b = createGame(config, id);
  const before = b.snapshot();
  const external = a.snapshot();
  external.position[0] = -99;
  assert.deepEqual(a.snapshot(), before);
  a.dispatch("rest");
  assert.deepEqual(b.snapshot(), before);
  assert.equal(a.dispatch("teleport").reason, "unknown-command");
  let missingId = "missing-profile";
  while (config.profiles.some(p => p.id === missingId)) missingId += "-x";
  assert.throws(() => createGame(config, missingId));
  const bad = JSON.parse(JSON.stringify(config));
  bad.profiles[0].moveCost = bad.profiles[0].maxEnergy + 1;
  assert.throws(() => loadConfig(JSON.stringify(bad)), /moveCost/);
  const typo = JSON.parse(JSON.stringify(config));
  typo.profiles[0].restGian = 2;
  assert.throws(() => loadConfig(JSON.stringify(typo)), /restGian/);
  assert.throws(() => loadConfig('{"schemaVersion":'), /cú pháp/);
  assert(Object.isFrozen(config.profiles[0]));
  assert(Object.isFrozen(config.board.start));
}

try {
  const file = process.argv[2] ?? "game-config.json";
  const config = loadConfig(readFileSync(file === "-" ? 0 : file, "utf8"));
  selfTest(config);
  for (const profile of config.profiles) {
    console.log(JSON.stringify(runRoute(config, profile.id)));
  }
  console.log("PASS: kiểm tra cấu hình, phiên độc lập và giao hàng một lần");
} catch (error) {
  console.error(`Không khởi chạy: ${error.message}`);
  process.exitCode = 1;
}
```

Chạy trong thư mục chứa hai tệp:

```sh
node data-game.mjs game-config.json
```

Đối số `-` đọc cấu hình từ đầu vào chuẩn thay vì mở một đường dẫn. Trên shell hỗ trợ chuyển hướng, có thể dùng `node data-game.mjs - < game-config.json`.

### 5.4. Kết quả của đúng cấu hình mẫu

Hai dòng JSON đầu có những giá trị chính sau:

| Hồ sơ | Số bước | Số lần nghỉ | Năng lượng cuối | Điểm | Kết quả |
| --- | ---: | ---: | ---: | ---: | --- |
| `steady` | 4 | 0 | 0 | 10 | `won` |
| `tight` | 4 | 2 | 1 | 10 | `won` |

Dấu vết hồ sơ `tight`:

| Hành động | Vị trí sau xử lý | Năng lượng | Lý do |
| --- | --- | ---: | --- |
| Bắt đầu | `(0, 1)` | 3 | Dùng `startEnergy` |
| Phải | `(1, 1)` | 1 | Trừ `moveCost = 2` |
| Nghỉ | `(1, 1)` | 4 | Cộng `restGain = 3` |
| Phải | `(2, 1)` | 2 | Đủ đúng một bước nữa |
| Phải | `(3, 1)` | 0 | Hết năng lượng không tự kết thúc ván |
| Nghỉ | `(3, 1)` | 3 | Phục hồi để đi tiếp |
| Phải | `(4, 1)` | 1 | Đã tới đích |
| Giao | `(4, 1)` | 1 | Cộng 10 điểm và chốt `won` |

Bộ điều khiển tự động trong `runRoute` chỉ là tác nhân thử: nó biết đường thẳng trên một bảng không vật cản và chủ động nghỉ khi cần. Không suy kết quả này thành khả năng hiểu của người chơi thật hoặc tính đúng của một thuật toán tìm đường cho bản đồ phức tạp.

### 5.5. Các lựa chọn thiết kế đáng chú ý

**Một lõi thực thi, không có nhánh theo tên hồ sơ.** Không tồn tại `if (profileId === "tight")`. Tên chỉ tìm hồ sơ; `dispatch` đọc các trường cùng nghĩa. Đổi thứ tự mảng không đổi luật.

**Kiểm tra trước khi nhận cấu hình.** `moveCost` bị giới hạn bởi `maxEnergy`, vì nếu chi phí lớn hơn mọi số dư có thể đạt thì tác nhân cứ nghỉ mãi mà không đi được. `restGain` phải dương để vòng phục hồi tiến triển. Hai điều kiện này, bảng trống và tuyến di chuyển hữu hạn giúp `runRoute` kết thúc với cấu hình được chấp nhận. Nếu bổ sung vật cản, lập luận đó không còn đủ.

**Không ép kiểu.** `"2"` không được coi là số 2. Một lỗi định dạng được báo ngay thay vì làm phép cộng nối chuỗi hoặc khiến phép thử khác với dữ liệu người biên tập tưởng đã dùng.

**Snapshot không cấp quyền sửa trạng thái.** `snapshot()` trả bản sao tọa độ; sửa mảng trả về không kéo vị trí nội bộ ra ngoài bảng. Cấu hình được đóng băng, còn trạng thái mới được tạo tại commit.

**Nguồn cấu hình được ghi cùng kết quả.** Dòng kết quả có schema, revision và profile. Tuy nhiên tên revision là nhãn do tác giả cung cấp, không tự chứng minh nội dung tệp không đổi. Trong quy trình lớn hơn nên lưu tệp đã dùng hoặc hash nội dung cùng bản dựng; không chỉnh giá trị nhưng giữ nhãn cũ rồi mong tái lập chính xác.

### 5.6. Nhánh lỗi và giới hạn của bộ nạp

- Đổi `board.goal` thành `[5, 1]` trong bảng rộng 5: từ chối vì chỉ số `x` hợp lệ là 0–4.
- Đổi `moveCost` thành 7 khi `maxEnergy = 6`: từ chối trước khi tạo phiên.
- Đổi schema thành 2: báo chưa hỗ trợ, không đọc theo phỏng đoán của schema 1.
- Thêm `restGian`: báo tên ngoài hợp đồng; tránh một lỗi đánh máy bị bỏ qua.
- Giao hàng hai lần: lần sau trả `finished`, không cộng điểm lại.
- Nghỉ từ 5 năng lượng với trần 6 và mức hồi 3: chỉ nhận 1, không thành 8.

Bộ nạp không xử lý kế thừa cấu hình, override, migration, mod, nội dung tải từ xa hoặc xác thực chữ ký. JSON có khóa trùng trong cùng object cũng không được phát hiện riêng bởi ví dụ này; `JSON.parse` không thay thế công cụ soạn dữ liệu có chính sách chống khóa trùng. Đây là giới hạn cần biết, không phải lý do âm thầm chấp nhận nguồn dữ liệu bất kỳ.

Giới hạn 20.000 ký tự được kiểm tra sau `readFileSync`; nó giới hạn đầu vào parser nhưng không tránh việc đọc toàn bộ tệp lớn vào bộ nhớ. Nếu nguồn có thể rất lớn hoặc không đáng tin, kiểm tra kích thước trước khi đọc hoặc dùng đường đọc có giới hạn phù hợp. Với nguyên mẫu đóng gói hai tệp, phạm vi đọc đã được người chạy chủ động chọn.

## 6. Đưa cấu hình vào một dự án lớn hơn

### 6.1. Đừng để override trở thành thuật toán ngầm

Có thể cần lớp mặc định, hồ sơ nền tảng, mức thử thách và thay đổi theo phiên. Khi đó phải ghi rõ thứ tự ưu tiên. Hai quy tắc “mảng được thay toàn bộ” và “mảng được ghép thêm” tạo kết quả rất khác. Một object lồng nhau có thể cần hợp nhất theo ID chứ không theo vị trí.

Trước khi thêm override, hãy trả lời:

- Trường nào được phép ghi đè và trường nào do mã quyết định?
- `null`, thiếu trường và giá trị 0 khác nhau thế nào?
- Mảng được thay, nối hay ghép theo ID?
- Kiểm tra diễn ra trên từng lớp hay cả bản cuối? Thường bản cuối vẫn phải đạt mọi ràng buộc.
- Khi báo lỗi, có chỉ ra nguồn tạo ra giá trị cuối không?

Nếu các câu hỏi đó chưa có câu trả lời, hai cấu hình hoàn chỉnh có thể dễ rà hơn một cây kế thừa phức tạp.

### 6.2. Định danh và tham chiếu

Một màn tham chiếu `profileId` không có trong bảng cần bị từ chối, không tự chọn hồ sơ số 0. Nếu có danh sách tài nguyên, kiểm tra cả ID trùng, đường dẫn không hợp lệ và loại tài nguyên mong đợi. Kiểm tra cấu trúc rồi giải tham chiếu thành đối tượng đã xác minh, thay vì tra chuỗi tùy ý trong mọi khung hình.

Nếu cần biến thể hành vi như `movementMode: "grid"`, dùng tập giá trị hữu hạn mà mã hỗ trợ. Chọn `"grid"` không có nghĩa dữ liệu được phép chỉ định tên hàm toàn cục hay đoạn mã để gọi. Thêm mode mới là thay đổi hợp đồng cần có kiểm thử tương ứng.

### 6.3. Tái lập và tương thích

Một bản ghi lỗi hữu ích có: bản dựng, phiên bản schema, revision hoặc hash dữ liệu, ID màn, ID hồ sơ, chuỗi lệnh và trạng thái trước/sau. Nếu có ngẫu nhiên, bổ sung chính sách sinh ngẫu nhiên và thông tin cần để tái lập; một seed đơn lẻ không bảo đảm tái lập giữa các thuật toán hoặc phiên bản khác nhau.

Save game cũng cần biết dữ liệu nó tham chiếu. Khi `maxEnergy` giảm hoặc một ID bị xóa, đừng sửa save trực tiếp trong lúc đang đọc mà không có chính sách. Có thể giữ bundle cũ cho phiên cũ, migration sang hợp đồng mới hoặc từ chối có hướng dẫn. Mỗi cách có chi phí và ảnh hưởng người chơi khác nhau.

### 6.4. Đo hiệu quả thật của cách tổ chức

Mục tiêu không phải tăng số tệp cấu hình. Hãy xem người biên tập có đổi một giả thuyết mà không tìm sửa nhiều nơi hay không, một lỗi nhập liệu có bị chặn trước khi chơi hay không, và một kết quả có mở lại được với đúng dữ liệu hay không.

Một lớp dữ liệu quá linh hoạt nhưng khó giải thích có thể chậm hơn hằng số rõ ràng. Bắt đầu bằng tham số cần thử ngay, bổ sung công cụ biên tập khi nhu cầu lặp lại đã xuất hiện.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đưa `currentEnergy` vào hồ sơ dùng chung rồi giảm nó | Một phiên làm thay đổi mức khởi đầu hoặc số dư của phiên khác | Tạo trạng thái riêng từ định nghĩa đã chốt |
| Tin rằng JSON hợp lệ là game chạy được | Giá trị vượt trần hoặc ID thiếu chỉ lộ khi đang chơi | Kiểm tra kiểu, quan hệ và tham chiếu trước khởi tạo |
| Đổi ý nghĩa đơn vị nhưng giữ cùng schema | Bản cũ đọc con số theo hợp đồng khác | Đổi hợp đồng rõ ràng và có kế hoạch tương thích |
| Im lặng sửa lỗi nhập thành mặc định | Thử nghiệm chạy một bộ số khác với bộ nhóm tưởng dùng | Báo lỗi có đường dẫn; ghi rõ nếu dùng bản dự phòng |
| Dùng tên hồ sơ để mở nhiều nhánh thuật toán | Đổi tên dữ liệu làm đổi hành vi, biến thể ngày càng khó đối chiếu | Đọc các tham số chung nghĩa; mode mới phải là API có hợp đồng |
| Cập nhật cấu hình giữa bước kiểm tra và commit | Lệnh được kiểm tra bằng một giá nhưng bị trừ bằng giá khác | Chốt cùng bản cấu hình cho cả phép chuyển |
| Lưu cả dữ liệu nguồn và mọi giá trị suy ra | Những bản sao lệch nhau sau khi chỉnh sửa | Xác định nguồn chuẩn và tính phần suy ra từ đó |

## Bài thực hành

### Bài 1. Một hồ sơ mới, không thêm nhánh mã

Giữ nguyên bảng mẫu. Thêm hồ sơ `patient` có năng lượng đầu 2, trần 5, chi phí bước 2, hồi mỗi lần nghỉ 2 và thưởng giao 12. Cho tác nhân đi từ `(0, 1)` tới `(4, 1)` bằng bốn bước phải, chỉ nghỉ khi không đủ năng lượng cho bước tiếp theo.

Nộp JSON của hồ sơ, bảng hành động/số dư, số lần nghỉ và điểm cuối. Không thêm `if` theo ID. Giải thích vì sao cùng số bước không có nghĩa cùng nhịp hành động.

### Bài 2. Chặn sai ở đúng cửa

Xét từng thay đổi độc lập trên bản cấu hình gốc:

1. `startEnergy` của `steady` thành chuỗi `"4"`.
2. `maxEnergy` thành 3, giữ `startEnergy = 4`.
3. Đổi ID của `tight` thành `steady`.
4. `goal` thành `[4, 3]`, giữ chiều cao 3.
5. `restGain` thành 0.

Với mỗi ca, ghi đường dẫn lỗi và lý do phải từ chối trước khi chơi. Nêu ca nào parser JSON vẫn đọc được, rồi phân biệt nó với việc dữ liệu đạt hợp đồng.

### Bài 3. Cấu hình mới và phiên đang chạy

Phiên A dùng `garden-r1`, hồ sơ `steady`, đang ở `(1, 1)` với năng lượng 3. Nhóm tạo `garden-r2` với `moveCost = 2`, giữ các trường còn lại. Chính sách là phiên đang chạy giữ bản cũ; phiên mới dùng bản mới.

Nộp bảng cho một bước phải tiếp theo của A và một bước phải đầu tiên của phiên B mới. Bảng cần revision, năng lượng trước/sau, vị trí sau và nguồn cấu hình. Chỉ ra một cách tổ chức khiến A bị đổi giá ngoài ý muốn, rồi đề xuất cách chốt dữ liệu để tránh nó.

### Bài 4. Kiểm tra sau khi ghép một lớp điều chỉnh

Bài này thiết kế quy tắc ghép ở bước chuẩn bị dữ liệu, **không giả định bộ nạp mẫu đã hỗ trợ override**. Bundle gốc có `schemaVersion = 1`, `revision = "trial-r1"`, bảng rộng 4, cao 1, điểm đầu `[0, 0]`, đích `[3, 0]`. Nó chỉ có hồ sơ `courier`: năng lượng đầu 5, trần 6, chi phí bước 2, hồi 3 và thưởng giao 15.

Quy ước của công cụ chuẩn bị: lớp điều chỉnh chỉ thay các trường số được nêu của đúng ID; các trường khác giữ nguyên. Không ép kiểu, không tự cắt số dư. Sau khi ghép, xuất một bundle hoàn chỉnh để kiểm tra bằng cùng hợp đồng của `loadConfig`.

- Phương án P0 đặt `maxEnergy = 4` và `restGain = 2`.
- Phương án P1 có cùng hai thay đổi ấy và đặt thêm `startEnergy = 3`; bundle kết quả mang revision `trial-mobile-r2`.

Nộp: (a) giải thích P0 bị chặn ở trường nào, dù từng giá trị của lớp điều chỉnh đều là số nguyên dương; (b) JSON hoàn chỉnh của P1; (c) bảng xử lý P1 cho chuỗi `rest, right, right, right, rest, right, deliver, deliver`. Mỗi dòng phải có chấp nhận/từ chối, vị trí, năng lượng, điểm và phase. Cuối cùng, nêu hai điều cần ghi cùng dấu vết để một người khác tái lập đúng lần thử này.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Hồ sơ:

```json
{
  "id": "patient",
  "startEnergy": 2,
  "maxEnergy": 5,
  "moveCost": 2,
  "restGain": 2,
  "deliveryReward": 12
}
```

| Bước | Hành động | Vị trí | Năng lượng | Điểm | Phase |
| ---: | --- | --- | ---: | ---: | --- |
| 0 | Khởi tạo | `(0, 1)` | 2 | 0 | `playing` |
| 1 | Phải | `(1, 1)` | 0 | 0 | `playing` |
| 2 | Nghỉ | `(1, 1)` | 2 | 0 | `playing` |
| 3 | Phải | `(2, 1)` | 0 | 0 | `playing` |
| 4 | Nghỉ | `(2, 1)` | 2 | 0 | `playing` |
| 5 | Phải | `(3, 1)` | 0 | 0 | `playing` |
| 6 | Nghỉ | `(3, 1)` | 2 | 0 | `playing` |
| 7 | Phải | `(4, 1)` | 0 | 0 | `playing` |
| 8 | Giao | `(4, 1)` | 0 | 12 | `won` |

Có bốn bước và ba lần nghỉ. Tên hồ sơ không tham gia thuật toán; chi phí và mức hồi làm xuất hiện các hành động nghỉ xen giữa. Vì vậy, bốn bước không đồng nghĩa cùng số hành động hay cùng nhịp quyết định.

**Bài 2.** Cả năm biến thể vẫn là JSON có cú pháp hợp lệ. Bộ kiểm tra miền mới từ chối:

| Ca | Vị trí | Lý do |
| --- | --- | --- |
| 1 | `profiles[0].startEnergy` | Chuỗi không phải số nguyên; không ép kiểu |
| 2 | `profiles[0].startEnergy` | 4 vượt trần mới là 3 |
| 3 | `profiles[1].id` | ID trùng hồ sơ đã đọc |
| 4 | `board.goal[1]` | Chỉ số y tối đa là 2 |
| 5 | `profiles[0].restGain` | Không tiến triển khi nghỉ; yêu cầu tối thiểu 1 |

Đây là khác biệt giữa dữ liệu phân tích được và dữ liệu đáp ứng ý nghĩa mà mã cần.

**Bài 3.** Hai phiên dùng hai bundle đã kiểm tra, không cùng tra biến cấu hình mới nhất:

| Phiên | Revision và nguồn cấu hình | Vị trí trước → sau | Năng lượng trước → sau | Chi phí bước |
| --- | --- | --- | --- | ---: |
| A đang chạy | `garden-r1`, bản bất biến được chốt khi tạo A | `(1, 1) → (2, 1)` | `3 → 2` | 1 |
| B mới | `garden-r2`, bản mới được chốt khi tạo B | `(0, 1) → (1, 1)` | `4 → 2` | 2 |

Hai số dư cuối cùng tình cờ bằng nhau nhưng đến từ đầu vào và chi phí khác nhau. Đổi thông số không làm A chạy lại từ điểm đầu và cũng không sửa snapshot mà A đang giữ.

Nếu `dispatch` của mọi phiên luôn đọc một biến toàn cục `currentConfig`, việc gán bản r2 vào biến này làm A đổi chi phí giữa chừng. Giữ tham chiếu tới một bản đã kiểm tra và bất biến trong closure của phiên, còn bộ quản lý chỉ dùng bản r2 để tạo B. Khi ghi nhận kết quả, lưu revision theo từng phiên chứ không lấy revision “mới nhất” ở thời điểm xuất báo cáo.

**Bài 4.** P0 giữ `startEnergy = 5` từ bundle gốc nhưng hạ trần xuống 4. Vì vậy bản cuối vi phạm `profiles[0].startEnergy <= profiles[0].maxEnergy`. Tính dương của từng giá trị riêng không chứng minh quan hệ giữa chúng đúng. Tự cắt 5 thành 4 sẽ biến phép thử thành một bộ số chưa được người biên tập quyết định.

Bundle P1 hoàn chỉnh để đưa cho bộ nạp là:

```json
{
  "schemaVersion": 1,
  "revision": "trial-mobile-r2",
  "board": {
    "width": 4,
    "height": 1,
    "start": [0, 0],
    "goal": [3, 0]
  },
  "profiles": [
    {
      "id": "courier",
      "startEnergy": 3,
      "maxEnergy": 4,
      "moveCost": 2,
      "restGain": 2,
      "deliveryReward": 15
    }
  ]
}
```

| Bước | Lệnh | Kết quả/lý do | Vị trí | Năng lượng | Điểm | Phase |
| ---: | --- | --- | --- | ---: | ---: | --- |
| 0 | Khởi tạo | Sẵn sàng | `(0, 0)` | 3 | 0 | `playing` |
| 1 | `rest` | Chấp nhận, chỉ hồi 1 do trần | `(0, 0)` | 4 | 0 | `playing` |
| 2 | `right` | Chấp nhận | `(1, 0)` | 2 | 0 | `playing` |
| 3 | `right` | Chấp nhận | `(2, 0)` | 0 | 0 | `playing` |
| 4 | `right` | Từ chối: `not-enough-energy` | `(2, 0)` | 0 | 0 | `playing` |
| 5 | `rest` | Chấp nhận | `(2, 0)` | 2 | 0 | `playing` |
| 6 | `right` | Chấp nhận | `(3, 0)` | 0 | 0 | `playing` |
| 7 | `deliver` | Chấp nhận, giao một lần | `(3, 0)` | 0 | 15 | `won` |
| 8 | `deliver` | Từ chối: `finished` | `(3, 0)` | 0 | 15 | `won` |

Nên ghi (1) bản dựng/mã thực thi và (2) bundle cuối đã dùng hoặc hash của nó, cùng `schemaVersion`, revision, profile và chuỗi lệnh. Chỉ lưu tệp override hay tên revision chưa đủ: phải biết nó đã được ghép trên bundle nền nào và revision có thực sự trỏ tới cùng nội dung không. Công cụ ghép tạo ra dữ liệu hoàn chỉnh; vòng chơi vẫn chỉ dùng cấu hình đã kiểm tra và bất biến.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `currentEnergy` không nên nằm trong cùng một object cấu hình được hai phiên dùng chung?
2. Một object đã qua `JSON.parse` nhưng thiếu `maxEnergy` có chắc dùng được không? Bước phân tích cú pháp và bước kiểm tra hợp đồng trả lời hai câu hỏi nào?
3. Tại sao chỉ đóng băng object gốc chưa đủ bảo vệ `board.start[0]`? Khi nào cách `deepFreeze` trong bài phù hợp?
4. Đổi thứ tự `profiles` có được làm một màn dùng ID `tight` chuyển sang hồ sơ khác không? Nếu xóa ID đó thì nên phản ứng thế nào?
5. Hai cấu hình cùng hợp lệ theo schema có tự chứng minh một hồ sơ vui hơn hồ sơ còn lại không? Cần thêm loại bằng chứng nào?
6. Vì sao một bản ghi chỉ có revision `garden-r1` vẫn có thể không tái lập được lỗi? Những nguồn thay đổi nào khác cần được cố định?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. `currentEnergy` thay đổi theo hành động của một ván, còn cấu hình mô tả mức thiết kế dùng để khởi tạo. Dùng chung object có thể khiến A tiêu năng lượng của B hoặc thay mức bắt đầu của phiên sau. Mỗi phiên phải có trạng thái riêng, dù cùng tham chiếu một định nghĩa bất biến.
2. Chưa. Parser xác nhận văn bản có cú pháp JSON và tạo ra giá trị; nó không biết bộ luật yêu cầu trường nào, kiểu nào hay quan hệ nào. Bộ nạp phải chặn trường bắt buộc bị thiếu trước khi tạo phiên, thay vì để phép tính dùng `undefined` hoặc tự đoán mặc định.
3. `Object.freeze` chỉ khóa các thuộc tính trực tiếp của object được gọi; object và mảng con có vòng đời riêng. Trong cây JSON thuần đã kiểm tra của bài, đi đệ quy xuống các con rồi đóng băng chúng bảo vệ tọa độ. Không suy cách này thành bộ quản lý bất biến cho mọi `Map`, `Set`, đồ thị có chu trình hoặc đối tượng engine.
4. Không. ID là khóa có ý nghĩa ổn định, còn chỉ số mảng là cách lưu trữ; tra theo ID thì đổi thứ tự không đổi hồ sơ được chọn. ID đã bị xóa phải gây lỗi tham chiếu hoặc đi qua chính sách tương thích được xác định trước, không âm thầm chọn phần tử đầu tiên.
5. Không. Schema và kiểm tra miền bảo vệ hợp đồng dữ liệu, không đo niềm vui hoặc mức hiểu luật. Cần phiên chơi thử với mục tiêu trải nghiệm, điều kiện và cách ghi nhận rõ; kết hợp hành vi quan sát được với phản hồi người chơi, không dùng riêng số lần nghỉ của tác nhân tự động để kết luận.
6. Revision chỉ là nhãn; tệp có thể đã bị sửa nhưng giữ nhãn cũ. Cần giữ bundle cuối hoặc hash có bản nội dung tương ứng, phiên bản mã/bản dựng, profile, trạng thái khởi đầu và chuỗi lệnh. Nếu có ngẫu nhiên hoặc yếu tố thời gian, cố định thêm thuật toán, nguồn ngẫu nhiên và cách xử lý thời gian liên quan; một seed riêng lẻ không bảo đảm tái lập giữa các phiên bản.

</details>

## Checklist nghiệm thu cấu hình và dữ liệu

- [ ] Mỗi tham số có ý nghĩa, đơn vị, miền giá trị và câu hỏi thử cụ thể.
- [ ] Cấu hình thiết kế, trạng thái phiên và dữ liệu suy ra đã được tách nguồn chuẩn.
- [ ] Bộ nạp chặn sai cú pháp, thiếu trường, sai kiểu và tên trường không được hỗ trợ với đường dẫn lỗi.
- [ ] Quan hệ như `startEnergy <= maxEnergy`, `moveCost <= maxEnergy` và tọa độ trong bảng được kiểm tra trước khởi tạo.
- [ ] ID trùng hoặc tham chiếu tới ID không tồn tại bị chặn; đổi thứ tự mảng không đổi lựa chọn theo ID.
- [ ] Mọi lớp điều chỉnh đã có quy tắc ưu tiên và bản kết quả cuối vẫn phải qua kiểm tra, không âm thầm ép kiểu/cắt số dư.
- [ ] Phiên đang chạy giữ cùng bản cấu hình cho kiểm tra và commit; thời điểm áp dụng bản mới được ghi rõ.
- [ ] Sửa snapshot trả ra không sửa trạng thái nội bộ hoặc định nghĩa dùng chung; hai phiên giữ số dư độc lập.
- [ ] Đã thử chạm trần, thiếu năng lượng, lệnh ngoài bảng, giao lặp và lệnh sau kết thúc bằng dữ kiện xác định.
- [ ] Kết quả thử lưu đủ mã/bản dựng, schema, bundle hoặc hash, revision, profile và chuỗi hành động để đối chiếu.
- [ ] Kết luận về độ khó/niềm vui tách khỏi tính hợp lệ dữ liệu; giới hạn của parser, bộ nạp và phép thử đã được nêu rõ.

## Ghi nhớ trước khi mở rộng

Dữ liệu cấu hình là một API giữa người biên tập và mã thực thi. API đó cần tên trường rõ, đơn vị, miền, quan hệ và thời điểm áp dụng. Lõi luật không được bỏ kiểm tra hành động chỉ vì thông số đã được kiểm tra: một cấu hình hợp lệ vẫn có thể nhận lệnh ngoài bảng hoặc lệnh gửi sau kết thúc.

Khi mở rộng, ưu tiên ba khả năng: giữ các phiên độc lập, giải thích được bản dữ liệu mà từng phiên đang dùng, và dựng lại được đúng điều kiện của một lỗi.

Một thiết kế tốt không cần cho phép thay mọi thứ. Nó cho phép thay đúng những quyết định nhóm cần thử, trong khi giữ các hợp đồng quan trọng dễ quan sát và kiểm chứng.

## Tài liệu tham khảo

- [Robert Nystrom — Type Object, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/type-object.markdown): đọc cách tách định nghĩa được chia sẻ khỏi các đối tượng riêng và các đánh đổi khi thêm biến thể bằng dữ liệu.
- [Godot Engine — Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html): tra cách dùng tài nguyên dữ liệu, biên tập và chia sẻ định nghĩa trong engine.
- [JSON Schema — object](https://json-schema.org/understanding-json-schema/reference/object): tra thuộc tính, trường bắt buộc và chính sách trường ngoài hợp đồng khi thiết kế schema.
- [MDN — JSON.parse](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/parse): tra bước phân tích JSON và phân biệt nó với kiểm tra nghĩa dữ liệu.
- [MDN — Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): tra giới hạn đóng băng nông; ví dụ của bài chỉ xử lý cây JSON thuần.
- [Node.js — Command-line API](https://nodejs.org/api/cli.html): tra cách chạy tệp chương trình và đối số dòng lệnh. Ví dụ không phụ thuộc các cờ thử nghiệm của Node.
