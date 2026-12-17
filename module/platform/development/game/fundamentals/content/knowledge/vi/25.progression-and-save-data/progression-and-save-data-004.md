# Thiết kế định dạng lưu và phiên bản lược đồ

> **Trọng tâm bài học:** Thiết kế hợp đồng lưu có phiên bản, đơn vị, ID và bất biến rõ ràng để bộ đọc không nhầm dữ liệu parse được với tiến trình có thể dùng. **Nguyên tắc cốt lõi:** Chỉ tạo DTO mới sau các cổng cú pháp, tương thích và ngữ nghĩa; nhánh không được hỗ trợ hoặc bị từ chối phải giữ nguyên nguồn và trạng thái đang chơi.

## Mục tiêu học tập

1. Phân biệt JSON hợp cú pháp, đúng hình dạng và hợp lệ về ý nghĩa trò chơi bằng các ca kiểm tra riêng.
2. Thiết kế phong bì gồm định danh định dạng, phiên bản lược đồ, phiên bản nội dung và payload tiến trình.
3. Chọn đơn vị, miền số, ID và chính sách thiếu/thừa trường để hai bộ đọc không diễn giải khác nhau.
4. Viết bộ định tuyến trả kết quả rõ ràng: sẵn sàng, cần chuyển đổi, chưa hỗ trợ hoặc không hợp lệ.
5. Chuẩn hóa DTO đã kiểm tra để tạo đầu ra ổn định mà không gọi nhầm là canonical phổ quát.
6. Lập ma trận tương thích và ca hồi quy trước khi thay đổi cấu trúc lưu.

Ghi được JSON chưa đồng nghĩa đã có **định dạng lưu**. Định dạng chỉ hình thành khi bộ ghi và bộ đọc đồng ý về tên trường, kiểu dữ liệu, đơn vị, ý nghĩa, giới hạn, phiên bản và cách xử lý điều không hiểu. Đổi tọa độ từ mét sang milimét mà không đổi hợp đồng có thể nguy hiểm hơn lỗi cú pháp: tệp vẫn đọc được, nhưng nhân vật xuất hiện sai chỗ.

Bài này xây dựng hợp đồng lưu cho trò chơi giả định **Nhà kính nhỏ**. Người chơi điều khiển robot làm vườn, mang hạt giống, pin nước và chìa khóa ảo. Mọi dữ kiện và kiểm thử là mô hình giảng dạy, không phải dữ liệu người chơi thật. Chương trình không mở hoặc sửa tệp lưu nào.

Trọng tâm là **biểu diễn và diễn giải dữ liệu**. Lịch lưu tự động, chuyển đổi phiên bản hoàn chỉnh, ghi tệp chống gián đoạn và dựng lại scene là các tầng tiếp theo. Chúng cần một schema tốt, nhưng không thể được chứng minh bằng việc parse JSON thành công.

## 1. Bối cảnh và kiến thức đầu vào

Bạn cần biết object, array, JSON, hàm thuần và snapshot. Ví dụ dùng JavaScript chạy trên Node.js có TextEncoder, Object.hasOwn và WeakSet. Không cần engine, thư viện JSON Schema hay kết nối mạng để chạy ví dụ.

**DTO** ở đây là object dữ liệu được thiết kế để đi qua ranh giới lưu/tải, không phải node, component hay vật thể đang hoạt động trong engine.

## 2. Hợp đồng lưu khác ảnh chụp toàn bộ bộ nhớ

### 2.1. Chọn sự thật cần giữ, không chọn mọi thứ đang tồn tại

Robot runtime có thể tham chiếu camera, bộ phát âm thanh, collider, animation và bảng tra vật phẩm. Những tham chiếu ấy hữu ích trong phiên hiện tại nhưng không có nghĩa sau khi khởi động lại.

DTO của bài chứa ID màn, ID hồ sơ giả định, tọa độ có đơn vị, năng lượng, số lượng vật phẩm, cửa đã mở, checkpoint và số tick tiến trình. Nó không chứa con trỏ, callback input, coroutine, texture hay text HUD đã dịch.

Không phải dữ liệu nào có thể suy ra cũng nên lưu. Nếu dòng “Năng lượng: 80” được tạo từ giá trị energy, lưu cả hai làm tăng khả năng chúng mâu thuẫn. Nhưng cũng không được xóa trường chỉ vì bạn đoán nó suy ra được. Chỉ tái dựng khi hợp đồng định nghĩa rõ đó là dữ liệu dẫn xuất và có thuật toán xác định.

Tách ba bước:

| Bước | Câu hỏi | Điều không được suy ra |
|---|---|---|
| Chụp snapshot | Trạng thái được lấy tại ranh giới cập nhật nào? | Chưa chứng minh đã xuống thiết bị |
| Mã hóa | Snapshot được biểu diễn thành chuỗi/byte ra sao? | Chưa chứng minh ghi bền |
| Tải và chấp nhận | Byte có nghĩa gì, build này có dùng được không? | Chưa chứng minh scene dựng đúng |

Bài thực hiện cổng mã hóa và chấp nhận của một mô hình. **READY** nghĩa là có DTO chuẩn hóa phù hợp hợp đồng đang hỗ trợ, không phải đã vào màn hay đã lưu bền.

### 2.2. Định dạng không phải lựa chọn khóa vào engine

JSON thuận tiện để đọc fixture và kiểm tra diff. Tuy vậy, bạn vẫn phải chủ động biểu diễn vector, ID và liên kết giữa đối tượng. Tài liệu Godot minh họa việc chọn dữ liệu cần giữ, chuyển sang biểu diễn phù hợp và cân nhắc binary khi trạng thái phức tạp hơn. Đây là điểm tích hợp, không phải schema có thể chép nguyên cho mọi game. [Godot 4.5: Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html)

| Lựa chọn | Điểm phù hợp | Chi phí phải tính |
|---|---|---|
| JSON có schema riêng | Prototype, fixture, dữ liệu vừa phải, dễ đọc | Kích thước, parse, ánh xạ kiểu cần kiểm soát |
| Binary có hợp đồng rõ | Dữ liệu lớn hoặc kiểu biểu diễn đặc thù | Khó kiểm tra thủ công; vẫn cần version và giới hạn |
| Header và payload nhiều phần | Cần phân biệt nhận diện, nén, checksum | Tăng số tầng lỗi và ngân sách sau giải nén |
| Serialize object engine trực tiếp | Một số snapshot nội bộ có phạm vi hẹp | Dễ gắn với tên lớp, scene, tài nguyên và version engine |

Binary không tự an toàn hơn; JSON không tự tương thích hơn. Độ bền đến từ hợp đồng, kiểm tra và cách ghi.

### 2.3. Quy ước byte phải được viết xuống

Định dạng của bài dùng UTF-8, không thêm BOM khi ghi, đúng một object gốc, không comment hay dấu phẩy cuối. Không cho phép hai thành viên cùng tên trong một object, kể cả khi tên dùng escape khác nhau. ID máy đọc là ASCII; tên tiếng Việt nằm trong dữ liệu hiển thị khác.

Whitespace hợp lệ được chấp nhận nhưng vẫn tính vào ngân sách byte. Reader thật phải chặn kích thước trong lúc đọc, không đọc vô hạn rồi mới đo.

RFC 8259 mô tả cú pháp JSON và các lưu ý tương tác giữa bộ đọc. Bài chọn một tập con chặt hơn, không đồng nhất mọi JSON hợp cú pháp với save hợp lệ. [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259)

## 3. Phong bì, payload và các loại phiên bản

### 3.1. Ví dụ đầy đủ của Nhà kính nhỏ

Đây là document có thể đưa vào bộ đọc ở mục 7. Thứ tự vật phẩm trong văn bản không mang nghĩa vị trí ô túi. Nó là bảng số lượng theo ID; bộ chuẩn hóa được phép sắp xếp theo ID.

```json
{
  "format": "garden-save",
  "schemaVersion": 2,
  "contentVersion": "greenhouse-3",
  "saveId": "save-a",
  "revision": 7,
  "payload": {
    "profileId": "profile-a",
    "levelId": "garden-a",
    "elapsedTicks": 3600,
    "player": { "xMm": 2500, "yMm": 1000, "energy": 80 },
    "inventory": [
      { "itemId": "water-cell", "count": 3 },
      { "itemId": "seed-carrot", "count": 8 },
      { "itemId": "key-blue", "count": 1 }
    ],
    "openedDoors": ["gate-east"],
    "checkpointId": "cp-east"
  }
}
```

saveId cố định để kiểm thử, không phải thuật toán sinh ID duy nhất. profileId chỉ là định danh dữ liệu hư cấu, không chứng minh ai sở hữu tệp.

### 3.2. Không gom mọi ý nghĩa vào một version

| Giá trị | Ý nghĩa và thời điểm đổi | Ví dụ |
|---|---|---|
| format | Họ hợp đồng bộ đọc nhận diện | Không nhận nhầm file cấu hình thành tiến trình |
| schemaVersion | Cấu trúc, kiểu, đơn vị hay nghĩa trường | Tọa độ đổi sang biểu diễn không tương thích |
| contentVersion | Catalog/luật tham chiếu thuộc hợp đồng nội dung nào | ID chìa hoặc checkpoint được thay thế |
| revision | Snapshot của cùng save tiến thêm theo quy tắc writer | Snapshot 7 rồi 8, không phải schema 7 rồi 8 |

Version build và engine có thể nằm trong metadata chẩn đoán của định dạng khác. Đổi patch build không mặc nhiên buộc schema tăng. Ngược lại, giữ nguyên engine không đảm bảo save hiểu đúng nếu game đổi đơn vị.

revision không phải timestamp hay giao thức giải quyết xung đột đầy đủ. Hai writer đều tạo revision 8 vẫn có thể mang nội dung khác nhau. Mẫu chỉ giới hạn miền revision; không triển khai nhiều writer hay cloud.

### 3.3. Tương thích là ma trận năng lực

| Đầu vào | Kết quả của mẫu | Dùng payload ngay? |
|---|---|---|
| Đúng format, schema 2, content hỗ trợ, mọi kiểm tra đạt | READY | Chuyển sang tầng dựng runtime, chưa phát hành scene |
| Đúng format, schema 1 | NEEDS_MIGRATION | Không; mới định tuyến, chưa kiểm tra schema 1 |
| Đúng format, schema khác ngoài 1/2 | UNSUPPORTED_SCHEMA | Không |
| Schema 2, header đạt, content khác greenhouse-3 | UNSUPPORTED_CONTENT | Không |
| Cú pháp, kiểu, giới hạn hoặc quan hệ sai | INVALID cùng mã/đường dẫn | Không |

NEEDS_MIGRATION **không có nghĩa save cũ đã tốt**. Nó chỉ định tuyến sang bộ đọc/chuyển đổi cũ. Bộ chuyển đổi thật phải kiểm tra schema đầu vào, chuyển dữ liệu có chủ đích rồi kiểm tra schema đầu ra. Không sửa con số 1 thành 2 để giả làm chuyển đổi.

Với schema 3, build hiện tại không biết đầy đủ payload. “Chưa hỗ trợ” trung thực hơn “tệp hỏng”. Cả hai đều không là lý do tự ghi đè lên nguồn.

Mẫu ưu tiên quyết định schema trước content. Vì vậy một envelope schema 3 còn thiếu dữ liệu khác vẫn có thể được trả về UNSUPPORTED_SCHEMA, không phải một kết luận rằng nó hợp lệ. Tương tự, UNSUPPORTED_CONTENT chỉ xác nhận đã đến cổng tương thích nội dung; chưa xác minh payload.

## 4. Schema bắt đầu từ các bất biến cụ thể

### 4.1. Kiểu không đủ nói ý nghĩa

xMm và elapsedTicks đều nguyên nhưng khác đơn vị, miền và cách dùng. energy là số 80; chuỗi "80" là lỗi, không tự ép kiểu.

| Trường/nhóm | Quy tắc |
|---|---|
| format | Chính xác garden-save |
| schemaVersion | Số nguyên; version 2 có reader đầy đủ |
| contentVersion, saveId, profileId, levelId | ID ASCII theo biểu thức trong code |
| revision, elapsedTicks | Số nguyên an toàn, từ 0 tới 1.000.000.000 |
| xMm, yMm | Milimét nguyên trong hình chữ nhật của màn |
| energy | Số nguyên từ 0 tới 100 |
| inventory | Tối đa 8 dòng, không lặp itemId |
| Số lượng | Hạt cà rốt 1–99; pin nước 1–20; chìa xanh đúng 1 khi có |
| openedDoors | ID cửa đã biết, không lặp |
| checkpointId | null hoặc checkpoint thuộc màn |
| Quan hệ nội dung | Cửa đông mở cần chìa vĩnh viễn; checkpoint đông cần cửa đông mở |

Catalog có một màn, ba loại vật phẩm. Giới hạn 8 dòng là trần schema; số loại thực sự có thể chứa ở catalog nhỏ này còn thấp hơn. Không suy ra ví dụ hỗ trợ tám loại vật phẩm.

Màn là hình chữ nhật 20.000 × 12.000 mm; tọa độ ở đúng biên được chấp nhận. Nó không chứng minh collider thật của robot nằm trọn trong màn hoặc đường đi tới vị trí đó tồn tại.

### 4.2. Miền số phục vụ khả năng trao đổi

Mẫu dùng số nguyên nhỏ và Number.isSafeInteger thay vì để số rất lớn bị làm tròn rồi kiểm tra. Một counter thật sự lớn có thể được định nghĩa thành chuỗi thập phân với hợp đồng riêng. Điều đó khác với tùy tiện nhận cả số lẫn chuỗi.

I-JSON hữu ích khi cân nhắc ràng buộc để giảm khác biệt giữa hệ thống. Mẫu không tuyên bố triển khai toàn bộ I-JSON. [RFC 7493](https://www.rfc-editor.org/rfc/rfc7493)

Không lưu giờ máy rồi gọi đó là giờ máy chủ tin cậy. Không dùng giây thực làm tick nếu thiếu quy tắc. Với giả định 60 tick/giây để tính tay, một phút là 3.600 tick. Trong game có pause hoặc time scale, một phút ngoài đời chưa chắc tương ứng 3.600 tick.

Quy tắc của mẫu xét **giá trị số sau parse**, không bắt buộc một cách viết lexical duy nhất. Số 1000 và dạng mũ biểu diễn chính xác cùng giá trị có thể đi tới cùng DTO. Mẫu cũng không phân biệt dấu của số 0 khi mã hóa.

### 4.3. Thiếu, null, rỗng và không biết khác nhau

- checkpointId bằng null: chưa chọn checkpoint, nghĩa rõ.
- Thiếu checkpointId: không đúng schema 2.
- checkpointId là chuỗi rỗng: không là ID hợp lệ, không đồng nghĩa null.
- inventory là array rỗng: có thể hợp lệ, nhưng vẫn phải đạt quan hệ chìa/cửa.
- Thiếu inventory: vi phạm schema.
- ID vật phẩm lạ trong content đang hỗ trợ: không được âm thầm bỏ.

Một default mới có thể cần migration để phân biệt “trường chưa tồn tại trong save cũ” với “người chơi chọn 0”. Chữa mọi lỗi bằng default có thể tạo save hợp kiểu nhưng đã mất tiến trình.

### 4.4. JSON Schema giúp máy đọc hợp đồng, không thay luật game

Đây là **schema phong bì**, cố ý chưa mô tả chi tiết payload. Nó không đủ để kiểm tra toàn bộ ví dụ. Không cần tạo file hay tải schema qua mạng để chạy bài.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://example.invalid/garden-save/envelope-v2",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "format", "schemaVersion", "contentVersion",
    "saveId", "revision", "payload"
  ],
  "properties": {
    "format": { "const": "garden-save" },
    "schemaVersion": { "const": 2 },
    "contentVersion": {
      "type": "string",
      "pattern": "^[a-z][a-z0-9-]{0,31}$"
    },
    "saveId": {
      "type": "string",
      "pattern": "^[a-z][a-z0-9-]{0,31}$"
    },
    "revision": {
      "type": "integer",
      "minimum": 0,
      "maximum": 1000000000
    },
    "payload": { "type": "object" }
  }
}
```

$schema khai báo dialect JSON Schema, không phải phiên bản save. $id ở đây là ID minh họa, không là nơi người học phải truy cập. Validator thật nên dùng các schema đã biết, không cho dữ liệu save tự chọn định nghĩa tùy ý. [JSON Schema 2020-12: Core](https://json-schema.org/draft/2020-12/json-schema-core)

required kiểm tra sự hiện diện; properties một mình không biến trường thành bắt buộc. additionalProperties ở ví dụ hạn chế trường ngoài envelope. default không là lệnh bắt buộc validator tự điền dữ liệu. Code ứng dụng vẫn kiểm tra ID trùng và quan hệ chìa–cửa–checkpoint. [JSON Schema 2020-12: Validation](https://json-schema.org/draft/2020-12/json-schema-validation)

Nếu dùng thư viện có tùy chọn ép kiểu, xóa trường lạ hoặc điền mặc định, phải ghi rõ và kiểm thử. Mẫu không làm ba việc đó. Nó chỉ tạo bản sao chuẩn hóa sau khi các điều kiện cần đạt.

## 5. Các cổng từ văn bản tới DTO

```mermaid
flowchart TD
    A["Văn bản được giới hạn ngay khi đọc"] --> B["Giới hạn byte và độ sâu"]
    B --> C["Parse cú pháp JSON"]
    C --> D["Kiểm tra tên thành viên trùng"]
    D --> E["Nhận diện format và schemaVersion"]
    E --> F["Schema cũ: nhánh migration riêng"]
    E --> G["Schema mới: giữ nguồn, chưa hỗ trợ"]
    E --> H["Schema 2: envelope và content"]
    H --> I["Kiểu, miền số và ID"]
    I --> J["Quan hệ chìa, cửa và checkpoint"]
    J --> K["Tạo DTO mới, sắp tập dữ liệu, đóng băng"]
    K --> L["READY cho tầng dựng runtime"]
    B --> M["INVALID, không thay trạng thái đang chơi"]
    C --> M
    D --> M
    I --> M
    J --> M
```

Không đổi chuỗi thành số, không clamp năng lượng 150 thành 100, không cộng dòng túi trùng, không bỏ vật phẩm lạ, không chọn checkpoint mặc định rồi ghi đè lên nguồn. Những thao tác ấy có thể là chính sách sửa hoặc migration riêng, nhưng không được giấu trong đường load thông thường.

Bộ đọc trả mã ổn định như INTEGER_RANGE cùng đường dẫn $.payload.player.energy. UI dịch mã cho người dùng; log phát triển giữ đường dẫn. Không cần đưa toàn bộ payload riêng tư vào log.

Nếu lỗi do lập trình viên, không bắt hết rồi báo “save bị hỏng”. Mẫu chỉ chuyển SaveError thành INVALID; lỗi lập trình khác vẫn được ném ra để phát hiện.

## 6. Ví dụ hoàn chỉnh: bộ đọc Nhà kính nhỏ

### 6.1. Đầu vào, kết quả và lý do thiết kế

Đầu vào ở mục 3 dùng schema 2 và catalog greenhouse-3. Kết quả mong đợi:

- READY với document mới, không chia sẻ array với object đầu vào.
- Thứ tự túi là key-blue, seed-carrot, water-cell.
- Checkpoint cp-east được giữ vì cửa đông đã mở, chìa xanh vĩnh viễn còn trong túi.
- DTO đóng băng sâu; tầng sau không sửa trực tiếp nó.
- Chuỗi đẹp và chuỗi gọn khác byte nhưng đều round-trip về cùng nội dung chuẩn hóa.

Bốn quyết định quan trọng:

1. **Tách content khỏi schema:** đúng cấu trúc chưa chắc build biết ID.
2. **Từ chối itemId trùng thay vì cộng:** không che giấu writer ghi hai lần hay quy tắc giao dịch thiếu.
3. **Đơn vị mm nguyên và ID ổn định:** không lưu tham chiếu runtime hay đoán đơn vị.
4. **Chuẩn hóa sau validation:** không “làm sạch” âm thầm một đầu vào có vấn đề.

Nhánh cũ chỉ định tuyến; nhánh mới không dùng reader schema 2; content không biết không bị gọi là hỏng; checkpoint đông thiếu cửa mở bị từ chối. Đây là các quyết định có thể kiểm thử độc lập.

### 6.2. Ngân sách và giới hạn thật

Mẫu giới hạn 65.536 byte UTF-8, sâu 16 container và 512 giá trị trong lượt duyệt. Đây là chính sách minh họa, không là chứng nhận parser đủ cho mọi sản phẩm.

Hàm nhận sẵn chuỗi không ngăn caller đã đọc dữ liệu quá lớn trước đó. Reader thật cần chặn khi đọc. Nếu nén, phải có trần sau giải nén. Trần byte không tự bảo đảm thời gian thực; cần profiling trên target.

Hàm depthGuard chạy trước JSON.parse, bỏ qua ngoặc trong chuỗi. JSON.parse vẫn quyết định cú pháp. Sau đó uniqueNames duyệt văn bản đã hợp cú pháp để phát hiện tên khóa trùng sau giải escape; nó không được quảng cáo là parser độc lập hay thay JSON.parse.

Writer encodeReady chỉ nhận đúng kết quả READY được bộ đọc tạo, nhờ một WeakSet nội bộ. Đây là hàng rào API trong mô hình, không là chống sửa save hoặc xác thực danh tính.

## 7. Chương trình JavaScript tự chứa

Sao chép toàn bộ khối sau vào Node.js rồi chạy. Không import fs, không sửa file, không dùng engine. Các input sai chỉ là object và chuỗi nhỏ trong bộ thử.

```javascript
"use strict";

const LIMITS = Object.freeze({
  bytes: 65536, depth: 16, nodes: 512,
  revision: 1000000000, ticks: 1000000000, slots: 8
});
const CONTENT = "greenhouse-3";
const readyResults = new WeakSet();
const ITEMS = Object.freeze({
  "seed-carrot": 99, "water-cell": 20, "key-blue": 1
});
const LEVELS = Object.freeze({
  "garden-a": Object.freeze({
    widthMm: 20000, heightMm: 12000,
    checkpoints: Object.freeze(["cp-west", "cp-east"])
  })
});
class SaveError extends Error {
  constructor(code, path) { super(code); this.code = code; this.path = path; }
}
function requireThat(ok, code, path) {
  if (!ok) throw new SaveError(code, path);
}
function objectAt(x, path) {
  requireThat(x !== null && typeof x === "object" && !Array.isArray(x),
    "OBJECT_REQUIRED", path);
}
function exactKeys(x, keys, path) {
  objectAt(x, path);
  const actual = Object.keys(x);
  requireThat(actual.length === keys.length &&
    keys.every(k => Object.hasOwn(x, k)), "FIELDS_MISMATCH", path);
}
function integerAt(x, lo, hi, path) {
  requireThat(Number.isSafeInteger(x) && x >= lo && x <= hi,
    "INTEGER_RANGE", path);
}
function idAt(x, path) {
  requireThat(typeof x === "string" &&
    /^[a-z][a-z0-9-]{0,31}$/.test(x), "ID_FORMAT", path);
}
function asciiCompare(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

// Cheap lexical depth guard BEFORE JSON.parse. It ignores braces in strings.
// JSON.parse remains responsible for complete syntax validation.
function depthGuard(text) {
  let depth = 0, inString = false, escaped = false;
  for (const ch of text) {
    if (inString) {
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === '"') inString = false;
    } else if (ch === '"') inString = true;
    else if (ch === "{" || ch === "[") {
      requireThat(++depth <= LIMITS.depth, "DEPTH_LIMIT", "$");
    } else if (ch === "}" || ch === "]") depth--;
  }
}

// Run only AFTER JSON.parse succeeded. This walker checks decoded key names;
// it does not replace JSON.parse or implement a general-purpose JSON parser.
function uniqueNames(text) {
  let i = 0, nodes = 0;
  function ws() { while (/\s/.test(text[i] ?? "") && i < text.length) i++; }
  function stringToken() {
    const start = i++;
    while (i < text.length) {
      if (text[i] === "\\") i += 2;
      else if (text[i++] === '"') break;
    }
    return JSON.parse(text.slice(start, i));
  }
  function value() {
    ws();
    requireThat(++nodes <= LIMITS.nodes, "NODE_LIMIT", "$");
    if (text[i] === '"') { stringToken(); return; }
    if (text[i] === "{") {
      i++; ws();
      const names = new Set();
      if (text[i] === "}") { i++; return; }
      while (true) {
        ws();
        const key = stringToken();
        requireThat(!names.has(key), "DUPLICATE_KEY", "$");
        names.add(key); ws(); i++; // colon: syntax already validated
        value(); ws();
        if (text[i++] === "}") return;
      }
    }
    if (text[i] === "[") {
      i++; ws();
      if (text[i] === "]") { i++; return; }
      while (true) {
        value(); ws();
        if (text[i++] === "]") return;
      }
    }
    while (i < text.length && !/[\s,\]}]/.test(text[i])) i++;
  }
  value(); ws();
  requireThat(i === text.length, "SCANNER_MISMATCH", "$");
}
function deepFreeze(x) {
  if (x && typeof x === "object") {
    for (const v of Object.values(x)) deepFreeze(v);
    Object.freeze(x);
  }
  return x;
}
function normalizeV2(e) {
  exactKeys(e, ["format", "schemaVersion", "contentVersion",
    "saveId", "revision", "payload"], "$");
  idAt(e.contentVersion, "$.contentVersion");
  idAt(e.saveId, "$.saveId");
  integerAt(e.revision, 0, LIMITS.revision, "$.revision");
  if (e.contentVersion !== CONTENT) {
    return Object.freeze({ status: "UNSUPPORTED_CONTENT",
      contentVersion: e.contentVersion });
  }
  const p = e.payload;
  exactKeys(p, ["profileId", "levelId", "elapsedTicks", "player",
    "inventory", "openedDoors", "checkpointId"], "$.payload");
  idAt(p.profileId, "$.payload.profileId");
  idAt(p.levelId, "$.payload.levelId");
  requireThat(Object.hasOwn(LEVELS, p.levelId), "UNKNOWN_LEVEL",
    "$.payload.levelId");
  const level = LEVELS[p.levelId];
  integerAt(p.elapsedTicks, 0, LIMITS.ticks, "$.payload.elapsedTicks");
  exactKeys(p.player, ["xMm", "yMm", "energy"], "$.payload.player");
  integerAt(p.player.xMm, 0, level.widthMm, "$.payload.player.xMm");
  integerAt(p.player.yMm, 0, level.heightMm, "$.payload.player.yMm");
  integerAt(p.player.energy, 0, 100, "$.payload.player.energy");

  requireThat(Array.isArray(p.inventory) &&
    p.inventory.length <= LIMITS.slots, "INVENTORY_SIZE", "$.payload.inventory");
  const seenItems = new Set();
  const inventory = p.inventory.map((row, n) => {
    const path = "$.payload.inventory[" + n + "]";
    exactKeys(row, ["itemId", "count"], path);
    idAt(row.itemId, path + ".itemId");
    requireThat(Object.hasOwn(ITEMS, row.itemId), "UNKNOWN_ITEM", path + ".itemId");
    integerAt(row.count, 1, ITEMS[row.itemId], path + ".count");
    requireThat(!seenItems.has(row.itemId), "DUPLICATE_ITEM", path + ".itemId");
    seenItems.add(row.itemId);
    return { itemId: row.itemId, count: row.count };
  }).sort((a, b) => asciiCompare(a.itemId, b.itemId));

  requireThat(Array.isArray(p.openedDoors) && p.openedDoors.length <= 1,
    "DOOR_LIST", "$.payload.openedDoors");
  const doors = new Set();
  for (const door of p.openedDoors) {
    requireThat(door === "gate-east" && !doors.has(door),
      "DOOR_ID_OR_DUPLICATE", "$.payload.openedDoors");
    doors.add(door);
  }
  requireThat(p.checkpointId === null ||
    level.checkpoints.includes(p.checkpointId),
    "CHECKPOINT_ID", "$.payload.checkpointId");
  // In this toy content version, keys are permanent, never consumed.
  requireThat(!doors.has("gate-east") || seenItems.has("key-blue"),
    "OPEN_GATE_REQUIRES_KEY", "$.payload.openedDoors");
  requireThat(p.checkpointId !== "cp-east" || doors.has("gate-east"),
    "CHECKPOINT_REQUIRES_GATE", "$.payload.checkpointId");

  const document = deepFreeze({
    format: "garden-save",
    schemaVersion: 2,
    contentVersion: CONTENT,
    saveId: e.saveId,
    revision: e.revision,
    payload: {
      profileId: p.profileId, levelId: p.levelId,
      elapsedTicks: p.elapsedTicks,
      player: { xMm: p.player.xMm, yMm: p.player.yMm, energy: p.player.energy },
      inventory,
      openedDoors: [...doors].sort(asciiCompare),
      checkpointId: p.checkpointId
    }
  });
  const result = Object.freeze({ status: "READY", document });
  readyResults.add(result);
  return result;
}
function openSave(text) {
  try {
    requireThat(typeof text === "string", "TEXT_REQUIRED", "$");
    // The caller must already cap raw input while reading it.
    requireThat(new TextEncoder().encode(text).byteLength <= LIMITS.bytes,
      "BYTE_LIMIT", "$");
    depthGuard(text);
    let e;
    try { e = JSON.parse(text); }
    catch { return Object.freeze({ status: "INVALID", code: "JSON_SYNTAX", path: "$" }); }
    uniqueNames(text);
    objectAt(e, "$");
    requireThat(e.format === "garden-save", "FORMAT_ID", "$.format");
    integerAt(e.schemaVersion, 1, 1000000, "$.schemaVersion");
    if (e.schemaVersion === 1) {
      // Routing only: this is NOT validation or conversion of a v1 save.
      return Object.freeze({ status: "NEEDS_MIGRATION", schemaVersion: 1 });
    }
    if (e.schemaVersion !== 2) {
      return Object.freeze({ status: "UNSUPPORTED_SCHEMA",
        schemaVersion: e.schemaVersion });
    }
    return normalizeV2(e);
  } catch (e) {
    if (!(e instanceof SaveError)) throw e; // programming error is not "bad save"
    return Object.freeze({ status: "INVALID", code: e.code, path: e.path });
  }
}
// Accept only the inert READY result returned by openSave in this example.
// Never JSON.stringify arbitrary live engine objects.
function encodeReady(ready, pretty = false) {
  requireThat(ready !== null && typeof ready === "object" && readyResults.has(ready),
    "READY_REQUIRED", "$");
  return JSON.stringify(ready.document, null, pretty ? 2 : 0);
}
function fixture() {
  return {
    format: "garden-save", schemaVersion: 2, contentVersion: CONTENT,
    saveId: "save-a", revision: 7,
    payload: {
      profileId: "profile-a", levelId: "garden-a", elapsedTicks: 3600,
      player: { xMm: 2500, yMm: 1000, energy: 80 },
      inventory: [{ itemId: "water-cell", count: 3 },
        { itemId: "seed-carrot", count: 8 }, { itemId: "key-blue", count: 1 }],
      openedDoors: ["gate-east"], checkpointId: "cp-east"
    }
  };
}
let checks = 0;
function check(ok, label) {
  checks++;
  if (!ok) throw Error("FAIL: " + label);
}
function parseObject(x) { return openSave(JSON.stringify(x)); }
function expectMutation(change, code) {
  const x = fixture(); change(x);
  const r = parseObject(x);
  check(r.status === "INVALID" && r.code === code, code);
}
const good = parseObject(fixture());
check(good.status === "READY", "ready");
check(good.document.payload.inventory[0].itemId === "key-blue", "sort inventory");
check(Object.isFrozen(good.document.payload.inventory[0]), "deep freeze");
check(openSave(encodeReady(good, true)).status === "READY", "pretty round-trip");
check(encodeReady(good).length < encodeReady(good, true).length, "pretty differs");
let forgedRejected = false;
try { encodeReady(Object.freeze({status:"READY",document:Object.freeze({})})); }
catch (e) { forgedRejected = e instanceof SaveError && e.code === "READY_REQUIRED"; }
check(forgedRejected, "writer accepts only admitted results");
check(openSave("{").code === "JSON_SYNTAX", "truncated text");
check(openSave("[]").code === "OBJECT_REQUIRED", "array root");
check(openSave(null).code === "TEXT_REQUIRED", "input type");
check(openSave(JSON.stringify({format:"garden-save",schemaVersion:1})).status ===
  "NEEDS_MIGRATION", "old dispatch is not old validation");
check(openSave(JSON.stringify({format:"garden-save",schemaVersion:3})).status ===
  "UNSUPPORTED_SCHEMA", "new schema refusal");
const content = fixture(); content.contentVersion = "greenhouse-4";
check(parseObject(content).status === "UNSUPPORTED_CONTENT", "content separate");
expectMutation(x => x.extra = true, "FIELDS_MISMATCH");
expectMutation(x => delete x.revision, "FIELDS_MISMATCH");
expectMutation(x => x.revision = "7", "INTEGER_RANGE");
expectMutation(x => x.revision = Number.MAX_SAFE_INTEGER, "INTEGER_RANGE");
expectMutation(x => x.payload.player.energy = 101, "INTEGER_RANGE");
expectMutation(x => x.payload.player.xMm = -1, "INTEGER_RANGE");
expectMutation(x => x.payload.player.yMm = 12001, "INTEGER_RANGE");
expectMutation(x => x.payload.player.energy = NaN, "INTEGER_RANGE");
expectMutation(x => x.payload.elapsedTicks = 1.5, "INTEGER_RANGE");
expectMutation(x => x.payload.profileId = "", "ID_FORMAT");
expectMutation(x => x.payload.levelId = "garden-z", "UNKNOWN_LEVEL");
expectMutation(x => x.payload.inventory.push({itemId:"key-blue",count:1}), "DUPLICATE_ITEM");
expectMutation(x => x.payload.inventory[0].count = 0, "INTEGER_RANGE");
expectMutation(x => x.payload.inventory[0].count = 21, "INTEGER_RANGE");
expectMutation(x => x.payload.inventory[0].itemId = "retired-item", "UNKNOWN_ITEM");
expectMutation(x => x.payload.inventory = Array(9).fill({itemId:"water-cell",count:1}),
  "INVENTORY_SIZE");
expectMutation(x => x.payload.checkpointId = "cp-missing", "CHECKPOINT_ID");
expectMutation(x => x.payload.inventory = x.payload.inventory.filter(
  r => r.itemId !== "key-blue"), "OPEN_GATE_REQUIRES_KEY");
expectMutation(x => x.payload.openedDoors = [], "CHECKPOINT_REQUIRES_GATE");
expectMutation(x => x.payload.openedDoors = ["gate-east","gate-east"], "DOOR_LIST");
const raw = JSON.stringify(fixture());
const duplicate = raw.replace('"revision":7', '"revision":7,"revision":8');
check(openSave(duplicate).code === "DUPLICATE_KEY", "duplicate raw key");
const escapedDuplicate = raw.replace('"revision":7',
  '"revision":7,"revis\\u0069on":8');
check(openSave(escapedDuplicate).code === "DUPLICATE_KEY", "decoded duplicate key");
check(openSave("[".repeat(17) + "0" + "]".repeat(17)).code === "DEPTH_LIMIT",
  "depth before parse");
check(openSave("[" + Array(513).fill("0").join(",") + "]").code === "NODE_LIMIT",
  "node budget");
check(openSave(raw + " ".repeat(LIMITS.bytes - new TextEncoder().encode(raw).length))
  .status === "READY", "inclusive byte limit");
check(openSave(raw + " ".repeat(LIMITS.bytes + 1)).code === "BYTE_LIMIT",
  "byte over limit");

for (let n = 0; n < 256; n++) {
  const x = fixture();
  x.revision = n; x.payload.elapsedTicks = n * 17;
  x.payload.player.energy = n % 101;
  x.payload.player.xMm = n * 73 % 20001;
  if (n % 2) x.payload.inventory.reverse();
  const r = parseObject(x);
  check(r.status === "READY", "generated valid " + n);
  const encoded = encodeReady(r);
  const again = openSave(encoded);
  check(again.status === "READY", "generated reparse " + n);
  check(encodeReady(again) === encoded, "stable normalized output " + n);
  check(x.payload.inventory !== r.document.payload.inventory, "detached data " + n);
}
const reordered = fixture();
reordered.payload.inventory.reverse();
check(encodeReady(parseObject(reordered)) === encodeReady(good), "unordered inventory equality");
const live = { score: 17, level: "untouched" };
const before = JSON.stringify(live);
openSave("{");
parseObject(fixture());
check(JSON.stringify(live) === before, "no live mutation");
console.log(JSON.stringify({
  status: good.status,
  schemaVersion: good.document.schemaVersion,
  inventoryIds: good.document.payload.inventory.map(r => r.itemId),
  legacy: openSave('{"format":"garden-save","schemaVersion":1}').status,
  future: openSave('{"format":"garden-save","schemaVersion":3}').status,
  checks
}, null, 2));
```

Đầu ra của chương trình:

```json
{
  "status": "READY",
  "schemaVersion": 2,
  "inventoryIds": [
    "key-blue",
    "seed-carrot",
    "water-cell"
  ],
  "legacy": "NEEDS_MIGRATION",
  "future": "UNSUPPORTED_SCHEMA",
  "checks": 1064
}
```

### 7.1. Bộ thử đã chứng minh gì?

Bộ thử tạo 256 document có revision, tick, năng lượng và tọa độ khác nhau; mỗi document phải được nhận, được mã hóa, được đọc lại và tạo đầu ra chuẩn hóa giống nhau. Các ca riêng kiểm tra thiếu/thừa trường, sai kiểu, ID lạ, lượng vật phẩm vượt trần, tên khóa trùng, byte/depth/node limit, quan hệ chìa–cửa–checkpoint và writer không nhận object READY giả mạo đơn giản.

Các ca ngân sách dùng những chuỗi nhỏ và có giới hạn ngay trong chương trình. Không áp dụng fault injection vào file thật. Việc chạy thành công không chứng minh parser không có mọi loại lỗi, không kiểm tra tất cả Unicode hay runtime khác, và không là benchmark CPU/RAM trên nền tảng game.

Một lỗi được cài trong fixture không biến chương trình thành công cụ sửa dữ liệu của sản phẩm khác. Nó chỉ là dữ kiện để kiểm tra reader của chính bài.

### 7.2. Tại sao không gộp thẳng vào runtime?

normalizeV2 dựng object mới với các field được cho phép, rồi đóng băng sâu. Không dùng một thao tác merge tổng quát để chép payload vào object sống. Điều này giúp ranh giới dữ liệu dễ kiểm tra hơn:

- Bản DTO không chia sẻ array túi với object do caller tạo fixture.
- Tầng dựng scene phải diễn giải ID qua catalog.
- Một nhánh thất bại không tác động state đang chơi.
- Đọc để kiểm tra không đồng nghĩa phát thưởng, mở UI hay ghi file.

WeakSet của writer giữ danh tính các kết quả READY trong lượt chạy. Một kết quả được JSON stringify rồi parse lại không còn là cùng object có nhãn nội bộ ấy. Nếu muốn mã hóa nó, cần đi qua openSave để được kiểm tra lại. Đây là lựa chọn API mẫu, không phải định dạng đòi WeakSet phải được lưu.

### 7.3. Các giới hạn quan trọng phải giữ nguyên khi đưa vào engine

1. **Chỉ có một content version và một màn.** Game thật cần registry theo version và chính sách nội dung bị xóa.
2. **Schema 1 chỉ được định tuyến.** Chương trình không thực hiện hay xác minh migration.
3. **Quan hệ chìa vĩnh viễn là luật riêng.** Nếu chìa được tiêu thụ khi mở cửa, cổng OPEN_GATE_REQUIRES_KEY không còn đúng; không sửa nó tùy tiện trong reader của cùng hợp đồng.
4. **Tọa độ trong hình chữ nhật không bằng vị trí chơi được.** Cần kiểm tra placement/collider, checkpoint và đường hồi phục ở tầng khác.
5. **Header hợp lệ không chứng minh save mới nhất.** revision không được so với một kho authoritative nào ở đây.
6. **Reader nhận JavaScript string, không nhận raw byte.** UTF-8 decoding nghiêm ngặt và giới hạn raw I/O vẫn thuộc adapter.
7. **Không có kiểm tra danh tính hoặc chống sửa dữ liệu.** ID và checksum không thay hệ thống quyền truy cập.
8. **Không có ghi bền.** Không có lệnh ghi đĩa, thay tệp nguyên tử, backup hay báo thành công storage.

Cổng shape cũng không bảo vệ bạn khỏi tất cả lỗi ở caller. encodeReady không được truyền một object runtime bất kỳ; openSave được thiết kế nhận chuỗi. Chỉ duy trì cổng đó mới giữ được giả định rằng validator đang xem dữ liệu JSON thuần chứ không phải object có getter, phương thức hoặc liên kết tới engine.

## 8. Văn bản dễ đọc, đầu ra ổn định và canonical là ba việc khác nhau

### 8.1. Whitespace và thứ tự member không phải tiến trình

Hai văn bản khác cách thụt lề có thể cho cùng một document. Thứ tự field trong object đầu vào không được dùng làm nghĩa gameplay. Nhưng thứ tự phần tử array **có thể** mang nghĩa.

Trong schema của bài:

- inventory là bảng số lượng theo ID, không phải danh sách ô; sắp theo itemId không mất nghĩa.
- openedDoors là tập cửa mở; sắp theo ID không mất nghĩa.
- Nếu sau này có hotbar gồm các ô 1, 2, 3, thứ tự là nghĩa; không được sắp alphabet.
- Một danh sách lệnh đã xảy ra theo thời gian cũng không được sắp lại chỉ để diff đẹp.

Chuẩn hóa luôn cần hiểu schema. Một hàm đệ quy sắp **mọi array** không là cách tạo canonical an toàn cho dữ liệu game.

### 8.2. Hai lớp so sánh cần được đặt tên

| So sánh | Có ích khi nào? | Cần nhớ |
|---|---|---|
| Byte/string bằng nhau | Kiểm tra writer ổn định trong môi trường đã khóa | Pretty-print khác cũng làm kết quả khác |
| DTO sau chuẩn hóa bằng nhau | Test round-trip, bỏ nhiễu thứ tự tập dữ liệu | Đúng nếu phép chuẩn hóa không mất nghĩa |
| Bằng nhau về gameplay | Các trạng thái được thiết kế là tương đương | Có thể phải bỏ dữ liệu chẩn đoán, nhưng không tùy ý bỏ tiến trình |
| Hash của byte hoặc canonical đã định nghĩa | Tra cứu artifact, phát hiện thay đổi | Cần biết chính xác hash cái gì và version quy tắc |

encodeReady tạo output ổn định trong mô hình: field được dựng theo thứ tự cố định, các tập dữ liệu được sắp với phép so sánh ASCII và số nằm trong miền nhỏ. Nó **không** là triển khai JSON Canonicalization Scheme.

JCS có quy tắc chuẩn hóa biểu diễn cụ thể cho JSON, bao gồm sắp property và serialize primitive. Không được gắn tên JCS cho hàm “sort key rồi stringify” chưa đáp ứng chuẩn; cũng không mặc nhiên thêm Unicode normalization rồi cho rằng vẫn giữ đúng dữ liệu. Nếu cần tương tác đa ngôn ngữ hoặc ký dữ liệu, phải dùng triển khai phù hợp cùng bộ vector kiểm chứng. [RFC 8785: JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785)

### 8.3. Checksum, hash và chữ ký không thay validation

Một checksum khớp có thể cho thấy byte chưa thay đổi theo phép kiểm đã chọn. Payload vẫn có thể dùng schema mới, chứa ID cũ hoặc vi phạm quan hệ game.

Một digest tính lại được bởi bất kỳ ai không tự chứng minh tệp do hệ thống tin cậy tạo. Mẫu không xây bảo mật save. Khi sản phẩm cần quyền sở hữu hoặc tiến trình online authoritative, đó là hợp đồng khác; không suy ra quyền từ profileId do đầu vào cung cấp.

Tránh vòng tròn “hash toàn tệp có chứa chính hash của tệp”. Một thiết kế có hash phải quy định trường nào được bao phủ, encoding, độ dài, thuật toán và version. Trong bài không cần thêm hash để chứng minh round-trip.

## 9. Thay schema mà không tự phá tương thích

### 9.1. Thay đổi nhỏ trên code có thể lớn trên dữ liệu

Hãy phân loại trước khi sửa:

| Đề xuất | Điều phải quyết định | Sai lầm dễ mắc |
|---|---|---|
| Đổi xMm sang xMeters | Schema/đơn vị mới, phép chuyển, miền và làm tròn | Giữ tên và đọc giá trị cũ như mét |
| Tăng trần seed-carrot từ 99 lên 199 | Reader cũ phản ứng ra sao, content/schema nào chi phối | Nghĩ tăng trần chỉ có thể là tương thích |
| Đổi key-blue thành blue-key | Ánh xạ ID và ý nghĩa cửa đã mở | Bỏ vật phẩm ID cũ |
| Thêm trường bắt buộc | Giá trị lấy từ đâu cho save thiếu | Chỉ đặt default không có căn cứ |
| Thêm field tùy chọn | Chính sách trường lạ của reader cũ | Quên mẫu đang từ chối mọi field ngoài schema |
| Thay engine nhưng hợp đồng không đổi | Reader/serializer trên bản mới có giữ nghĩa không | Tăng version save theo mọi build |
| Thay chỉ nội dung text HUD | Có ảnh hưởng DTO không? | Lưu chuỗi đã dịch thay stable ID |

Không có quy tắc “thêm field luôn tương thích”. Với reader strict như mẫu, field mới cùng schema sẽ bị FIELDS_MISMATCH. Muốn tương lai cho phép extension, phải thiết kế vùng extension và cách bỏ qua/bảo tồn từ đầu, không tự mở rộng reader cũ trên giấy.

Ngược lại, “chỉ đổi một số” vẫn có thể không tương thích. Tăng số lượng tối đa làm writer mới tạo dữ liệu reader cũ phải từ chối; việc đọc ngược và đọc xuôi là hai hướng khác nhau.

### 9.2. Dùng ma trận writer × reader

Ví dụ kế hoạch release, không phải hành vi đã triển khai trong code:

| Writer | Reader cũ chỉ hỗ trợ 2 | Reader mới hỗ trợ 2 và 3 |
|---|---|---|
| Ghi schema 2 đúng hợp đồng | Tải theo các cổng version 2 | Đọc 2 hoặc chuyển sang nội bộ mới đã xác minh |
| Ghi schema 3 | Từ chối tương thích, giữ nguyên nguồn | Chạy reader/migration 3 tương ứng |
| Ghi content greenhouse-4 | Cần chính sách content, không chỉ schema | Chỉ nhận nếu catalog và luật hỗ trợ |
| Snapshot đang viết dở | Không được coi là hợp lệ chỉ vì có header | Cần container/storage và validation đầy đủ |

Một build phát hành mới nên có fixture của save cũ thực sự được hỗ trợ. Nếu không có fixture, tuyên bố “tương thích ngược” chưa có nền tảng kiểm chứng.

Đối với phiên bản mới hơn chưa hiểu, không cho chương trình cũ mở rồi ghi lại bằng schema cũ. Hành vi ấy có thể làm mất field mà nó không biết. Có thể cho xem metadata an toàn, nhưng nút “tiếp tục” và nút “lưu” cần dựa trên năng lực thật.

### 9.3. Chuyển đổi là công việc có đầu vào/đầu ra riêng

Quy trình migration hợp lý:

1. Xác định đúng schema nguồn và kiểm tra theo schema ấy.
2. Chụp/giữ nguyên nguồn theo chính sách lưu trữ, không sửa trực tiếp.
3. Chuyển các trường có ánh xạ đã định nghĩa; báo mơ hồ hoặc mất thông tin.
4. Kiểm tra toàn bộ đầu ra theo schema đích và catalog đúng version.
5. Chỉ chuyển sang kế hoạch ghi/publish nếu mọi điều kiện đạt.

Ví dụ đổi giây float sang tick nguyên cần định nghĩa rounding, nguồn tick rate và sai số chấp nhận. Không chỉ nhân đại với 60 vì một game khác thường chạy 60 Hz.

Bài này chỉ trả NEEDS_MIGRATION. Không có bước nào ở trên được giả vờ đã thực hiện.

## 10. Tích hợp vào game mà không làm rò trách nhiệm

### 10.1. Một cổng, hai bên

**Phía ghi:**

- Simulation sở hữu state và chọn ranh giới snapshot.
- Builder tạo DTO có field cho phép, không lấy toàn bộ object graph.
- Validator kiểm tra DTO theo hợp đồng.
- Encoder tạo bytes theo quy tắc.
- Storage adapter chịu trách nhiệm lưu, acknowledgement và recovery.

**Phía đọc:**

- Storage reader lấy dữ liệu trong giới hạn đã cấu hình.
- Decoder xử lý encoding và trạng thái I/O.
- Dispatcher chọn hợp đồng cần dùng.
- Validator tạo DTO mới, chưa tác động gameplay.
- Restore planner tra tài nguyên và kiểm tra khả năng dựng.
- Tầng publish áp dụng thay thế có kiểm soát hoặc giữ world cũ.

Mẫu đặt dispatcher, validator và encoder trong một chương trình cho dễ chạy. Điều này không buộc dự án thật phải đặt tất cả trong một lớp.

### 10.2. Không đưa format lưu lên giao diện theo cách gây hiểu nhầm

UI không nên chỉ có hai kết quả “tải được” và “save hỏng”. Ít nhất cần phân biệt:

- Không có save.
- Đang đọc.
- Dữ liệu không hợp lệ.
- Phiên bản chưa hỗ trợ.
- Thiếu nội dung phù hợp.
- Cần chuyển đổi.
- Có ứng viên đã kiểm tra, đang chuẩn bị world.
- World mới đã được xác nhận hoạt động.

Không gọi openSave trong một property getter được HUD đọc mỗi frame. Kết quả là artifact của một thao tác load, không phải thứ cần parse liên tục.

Không log toàn bộ túi, tên hồ sơ hay dữ liệu riêng tư để tìm một lỗi field. Mã, đường dẫn schema và metadata chẩn đoán tối thiểu thường là khởi đầu tốt hơn. ID giả định trong bài không là dữ liệu nhạy cảm thật.

### 10.3. Bộ test thực cần thêm gì ngoài ví dụ?

Ví dụ đã kiểm tra logic bằng Node.js. Với bản game thật, cần kiểm tra ít nhất:

- Encoding byte thực và lỗi decode theo thư viện target.
- Serializer/validator đúng version và cấu hình.
- Round-trip giữa các build được tuyên bố tương thích.
- Tài nguyên được resolve theo ID và content version.
- Dựng scene với vị trí/collider và checkpoint thực.
- Snapshot chụp ở ranh giới simulation đã định nghĩa.
- Storage acknowledgement, gián đoạn và recovery theo nền tảng.
- UI khi người chơi chọn tệp cũ, quá mới hoặc không hợp lệ.

Các lớp này không được đánh dấu đạt chỉ vì 1.064 assertions của mô hình đã chạy thành công.

## 11. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân cần xét | Cách sửa có thể kiểm chứng |
|---|---|---|
| JSON parse được nhưng energy là chuỗi | Parser chỉ kiểm tra cú pháp | Test sai kiểu và từ chối ép kiểu |
| Vị trí dịch xa sau update | Đơn vị đổi nhưng schema/reader không đổi | Đặt đơn vị vào hợp đồng, tạo fixture chuyển đổi có số cụ thể |
| Mở checkpoint nhưng thiếu chìa cần thiết | Quan hệ liên trường chưa được kiểm | Kiểm tra relation với catalog; xác nhận luật chìa có tiêu thụ hay không |
| Vật phẩm tự biến mất sau load | Reader bỏ ID không biết | Trả incompatibility/validation issue, không xóa im lặng |
| Save mới bị gọi là hỏng | Không có nhánh unsupported | Tách nhãn tương thích khỏi corruption |
| Thêm field nhưng reader cũ từ chối | Chính sách strict bị quên | Kiểm tra ma trận hai chiều trước release |
| Thấy field mặc định nên nghĩ validator sẽ điền | Nhầm annotation với mutation bắt buộc | Test đầu vào thiếu field bằng cấu hình thư viện thật |
| Hai dòng cùng ID tạo lượng bất ngờ | Không định nghĩa tính duy nhất theo ID | Test duplicate item, không dựa unique toàn object |
| Hai byte khác nhau nhưng tiến trình giống | Nhầm byte equality với semantic equality | So sánh DTO chuẩn hóa theo schema, không sắp array có nghĩa |
| Digest khớp nên bỏ qua validation | Nhầm tính toàn vẹn byte với hợp lệ/người tạo | Giữ cổng schema/content/semantic độc lập |
| Load lỗi nhưng world cũ đã thay nửa chừng | Deserialize trực tiếp lên object sống | Staging trước, publish sau; test lỗi ở mỗi cổng |
| ID hồ sơ đúng nên nhận mọi quyền | Nhầm định danh với xác thực | Không suy quyền từ dữ liệu đầu vào; mẫu không triển khai auth |
| Chạy fixture đạt nhưng game vẫn lỗi | Thiếu integration/physics/storage tests | Giữ báo cáo từng tầng, không gộp evidence |

Một vấn đề đặc biệt dễ bỏ sót là tên member trùng ngay trong văn bản. Nếu parse thành object rồi mới nhìn Object.keys, thông tin một tên từng xuất hiện hai lần có thể đã mất. Mẫu kiểm tra văn bản sau parse để bắt trường hợp này. Nó không dùng array inventory làm chỗ thay thế cho kiểm tra duplicate member; đó là hai loại trùng khác nhau.

## 12. Bài thực hành

Mỗi bài dưới đây độc lập. Nếu dùng code, bắt đầu từ một fixture mới trừ khi đề ghi rõ. Các kết quả cần có mã hoặc lý do, không chỉ câu “không hợp lệ”.

### Bài 1. Phân loại đúng trạng thái

Cho bộ đọc ở mục 7. Xét bảy ca:

A. Chuỗi chỉ chứa một dấu mở ngoặc nhọn.  
B. Object chỉ có format garden-save và schemaVersion bằng 1.  
C. Object chỉ có format garden-save và schemaVersion bằng 3.  
D. Fixture đầy đủ nhưng contentVersion bằng greenhouse-4.  
E. Fixture đầy đủ nhưng energy là chuỗi "80".  
F. Fixture đầy đủ, bỏ chìa key-blue nhưng vẫn giữ cửa đông mở.  
G. Fixture đầy đủ không đổi.

Với từng ca, ghi status, mã lỗi nếu có và liệu kết quả có chứng minh payload dùng được hay chưa.

### Bài 2. Đơn vị và giới hạn

Giả định riêng cho bài tập: 60 tick/giây mô phỏng và không pause. Robot ở x = 2,5 m, y = 1 m, energy = 0; đã trải qua đúng một phút mô phỏng.

1. Ghi ba giá trị xMm, yMm, elapsedTicks.
2. energy bằng 0 có bị reader từ chối không?
3. revision bằng 1.000.000.000 có hợp lệ không? Cộng thêm 1 thì sao?
4. Vì sao không thể từ kết quả đó kết luận robot đang ở vị trí không va chạm trong engine?

Giữ inventory/cửa/checkpoint như fixture để quan hệ còn hợp lệ.

### Bài 3. Dòng túi và lỗi dữ liệu

Bắt đầu từ fixture mới cho từng nhánh:

1. Thêm dòng seed-carrot có count = 4 trong khi dòng seed-carrot = 8 vẫn còn.
2. Đổi count của water-cell thành 0.
3. Đổi itemId của water-cell thành seed-new.
4. Chỉ đảo thứ tự ba dòng hợp lệ.

Dự đoán mã/kết quả. Đề xuất quy tắc cho writer nếu người chơi thực sự không có pin nước. Có nên cộng hai dòng hạt thành 12 trong reader thông thường không?

### Bài 4. Thiết kế đường nâng cấp

Bạn đề xuất ba thay đổi độc lập:

A. Đổi đơn vị tọa độ từ mm nguyên sang m thập phân.  
B. Đổi ID key-blue thành blue-key và giữ ý nghĩa chìa vĩnh viễn.  
C. Chỉ thay câu hướng dẫn trên HUD từ tiếng Anh sang tiếng Việt; DTO không đổi.

Với từng thay đổi, nêu hợp đồng nào bị ảnh hưởng, fixture hồi quy nào cần có và hành vi của reader cũ. Không viết migration đầy đủ, không giả định chỉ tăng build là đủ.

### Bài 5. So sánh nào mới đúng?

Mỗi nhánh B và C so với văn bản JSON gọn của fixture gốc mới; nhánh A so hai văn bản được nêu. Không áp dụng nhánh này sau nhánh khác. Tạo các chuỗi/document độc lập từ fixture:

A. JSON pretty và JSON gọn của cùng một READY.  
B. Envelope đảo thứ tự các field và inventory đảo thứ tự.  
C. elapsedTicks tăng 1, mọi thứ khác giữ nguyên.

Với từng cặp, quyết định byte equality và normalized equality. Giải thích vì sao không được áp dụng cách sắp inventory của bài cho hotbar có thứ tự.

Đầu ra cần có ba dòng kết luận và một quy tắc so sánh cho test round-trip.

### Bài 6. Tách chấp nhận khỏi thay world

Một game đang có world cũ W. Người chơi yêu cầu tải chuỗi T. Viết pseudocode cho prepareReplacement(W, T) sao cho:

- INVALID, NEEDS_MIGRATION và UNSUPPORTED không thay W.
- READY chỉ tạo ứng viên DTO, chưa gọi dựng scene hoặc ghi file.
- Kết quả giữ được tham chiếu W để tầng điều phối quyết định tiếp.
- Không phát thưởng hoặc tăng revision chỉ vì đọc được file.

Test ít nhất một ca syntax sai, một ca schema 3 và một fixture hợp lệ. Ghi rõ điều chưa được chứng minh khi trả ứng viên.

<details>
<summary>Đáp án và diễn giải cho sáu bài tập</summary>

### Đối chiếu bài 1

| Ca | Kết quả | Ý nghĩa |
|---|---|---|
| A | INVALID / JSON_SYNTAX | Không có document để xét |
| B | NEEDS_MIGRATION | Chỉ nhận diện nhánh; không xác minh payload schema 1 |
| C | UNSUPPORTED_SCHEMA | Build không biết schema 3; không kết luận file hỏng |
| D | UNSUPPORTED_CONTENT | Header schema 2 đạt, chưa xác minh payload theo content mới |
| E | INVALID / INTEGER_RANGE | Không ép "80" thành 80 |
| F | INVALID / OPEN_GATE_REQUIRES_KEY | Luật của content này dùng chìa vĩnh viễn |
| G | READY | Có DTO chuẩn hóa phù hợp mô hình, chưa có scene |

B và C cho thấy thứ tự cổng có ý nghĩa: hai object rất ngắn ấy đủ cho định tuyến, không đủ cho khẳng định save hợp lệ.

### Đối chiếu bài 2

xMm = 2.500, yMm = 1.000, elapsedTicks = 3.600. energy = 0 nằm trong miền 0–100, không bị reader từ chối chỉ vì bằng 0.

revision = 1.000.000.000 nằm trên biên bao gồm, hợp lệ; 1.000.000.001 bị INTEGER_RANGE. Giới hạn này là chính sách ví dụ, không phải giới hạn JSON chung.

Reader chỉ biết hình chữ nhật tọa độ. Nó không có collider, vật cản, trạng thái animation hay phép tra đường đi của engine, nên không thể chứng nhận vị trí không va chạm.

### Đối chiếu bài 3

1. DUPLICATE_ITEM dù tổng 12 nhỏ hơn 99: schema cấm hai dòng cùng ID.
2. INTEGER_RANGE vì dòng tồn tại phải có count ít nhất 1.
3. UNKNOWN_ITEM vì content được hỗ trợ không biết seed-new.
4. READY; encoder chuẩn hóa về cùng thứ tự ID.

Nếu không có pin nước, writer bỏ dòng ấy. Reader không tự gộp 8 và 4: hai dòng có thể đến từ lỗi lặp giao dịch hoặc lỗi export. Nếu sản phẩm muốn nhập một dạng cũ cho phép trùng, hãy định nghĩa migration riêng với kiểm tra tổng, overflow và nguồn dữ liệu.

### Đối chiếu bài 4

A thay đơn vị/biểu diễn, vì vậy cần hợp đồng schema và chuyển đổi rõ. Fixture tối thiểu chứa 2.500 mm, kết quả đích 2,5 m; thêm 0, biên màn và giá trị không chia hết 1.000 để xét độ chính xác. Reader schema 2 không được đọc payload mới như cũ.

B tác động catalog/content và liên kết chìa–cửa. Cần fixture giữ lượng chìa, trạng thái cửa và checkpoint sau ánh xạ, đồng thời test ID không có ánh xạ. Mẫu từ chối content khác greenhouse-3; nếu chỉ đổi ID trong content cũ, UNKNOWN_ITEM là tín hiệu lỗi hợp đồng.

C không thay DTO nên thường không cần schema mới chỉ vì đổi text. Vẫn cần test hiển thị thực và bản địa hóa, nhưng đó không là bằng chứng file format đã thay.

### Đối chiếu bài 5

A khác byte; normalized equality đúng.  
B khác byte ở văn bản đầu vào; normalized equality vẫn đúng vì schema coi inventory là bảng theo ID và không dùng thứ tự member object làm nghĩa tiến trình.  
C khác dữ kiện tiến trình nên normalized equality sai; byte do encoder tạo cũng khác.

Test round-trip nên kiểm tra encodeReady(openSave(encodeReady(r))) bằng encodeReady(r) trong môi trường/ruleset đã khóa. Không sắp hotbar vì vị trí ô là nghĩa dữ liệu. Đây là normalization theo schema, không phải JCS.

### Đối chiếu bài 6

Pseudocode tối thiểu, dùng các hàm của bài:

```javascript
function prepareReplacement(current, text) {
  const result = openSave(text);
  if (result.status !== "READY") {
    return { status: result.status, original: current };
  }
  return {
    status: "CANDIDATE",
    original: current,
    candidate: result.document
  };
}
```

Cả cú pháp sai và schema 3 chỉ trả kết quả chẩn đoán giữ W. Fixture hợp lệ trả CANDIDATE và DTO, cũng không sửa W.

Ứng viên không chứng minh tài nguyên có thể dựng, scene khớp, collider hợp lệ, file mới nhất, người dùng có quyền hay byte đã lưu bền. Tầng restore/publish và storage phải kiểm tra trách nhiệm riêng.

</details>

## 13. Câu hỏi tự kiểm tra

1. Nếu JSON parse được nhưng schemaVersion là chuỗi "2", bạn sẽ chấp nhận ở cổng nào hay từ chối với lý do gì?
2. Tại sao đổi mm sang m có thể bắt buộc schema mới dù tên field vẫn giữ?
3. Nếu trường lạ được bỏ qua rồi save được ghi lại bằng reader cũ, dữ liệu nào có nguy cơ mất?
4. Hai item có cùng itemId nhưng count khác có vượt qua unique toàn object không? Quy tắc theo ID phải nằm đâu?
5. Vì sao READY không đồng nghĩa “save mới nhất”?
6. Tại sao checksum không chứng minh chìa/cửa/checkpoint nhất quán?
7. Cần thay điều gì trong validator nếu content chuyển từ chìa vĩnh viễn sang chìa tiêu thụ?
8. Một trần 65.536 byte bên trong hàm nhận string còn thiếu trách nhiệm gì của reader I/O?

Hãy trả lời bằng cổng kiểm tra, hợp đồng và ca thử. Nếu câu trả lời chỉ là “thêm try/catch”, thiết kế vẫn thiếu quyết định về ý nghĩa dữ liệu.

<details>
<summary>Đáp án gợi ý cho tám câu hỏi tự kiểm tra</summary>

1. **Từ chối tại cổng phiên bản với INTEGER_RANGE.** openSave gọi integerAt trước khi chọn reader; chuỗi "2" không phải số nguyên an toàn dù JSON hợp cú pháp. Không ép kiểu rồi tiếp tục vì như vậy reader đã nhận một hợp đồng khác.

2. **Đơn vị là nghĩa của dữ liệu, không chỉ tên field.** Nếu đọc 2500 mm thành 2500 m, giá trị vẫn có thể hợp kiểu nhưng vị trí sai. Phải thay hợp đồng và có phép chuyển cùng fixture kiểm tra biên, độ chính xác và rounding.

3. **Trường người đọc không hiểu có thể bị xóa vĩnh viễn khi ghi lại.** Một extension hay ID mới có nghĩa cho build mới nhưng bị reader cũ bỏ qua sẽ không còn trong đầu ra của nó. Mẫu chọn từ chối trường thừa; thiết kế cho phép bỏ qua phải công bố chính sách bảo tồn riêng.

4. **Có thể vượt kiểm tra duy nhất theo toàn object.** Hai object cùng itemId nhưng count khác không bằng nhau như toàn object. Quy tắc duy nhất phải xét itemId tại cổng ngữ nghĩa inventory, như seenItems trong normalizeV2; một migration hợp lệ nếu có là luồng riêng.

5. **READY chỉ mô tả sự chấp nhận của reader này.** Không có đối chiếu revision với kho authoritative hoặc writer cạnh tranh, nên một save cũ vẫn có thể READY. Chọn snapshot mới nhất và giải quyết xung đột cần chính sách ngoài parser/schema.

6. **Checksum kiểm một quan hệ byte, không diễn giải luật game.** Dữ liệu có thể được ghi với checksum khớp nhưng chứa cửa mở thiếu chìa hoặc checkpoint thiếu cửa. Các bất biến liên trường vẫn phải chạy; checksum không chứng minh nguồn tin cậy.

7. **Phải thay hợp đồng nội dung và điều kiện lịch sử cửa.** Với chìa tiêu thụ, cửa mở không còn buộc chìa vẫn nằm trong túi; cần bằng chứng tiến trình/cửa bền theo luật mới. Không đơn giản bỏ guard trong reader cũ rồi nhận mọi trạng thái; phải kiểm catalog/version và fixture chuyển đổi.

8. **Adapter còn phải giới hạn raw read và decode.** Hàm nhận string đã không kiểm soát lượng byte caller đọc, lỗi UTF-8 hay đỉnh bộ nhớ trước đó. Nếu nén cần trần sau giải nén; depth/node/byte của mô hình không thay profiling, I/O và kiểm tra runtime target.

</details>

## 14. Checklist trước khi xuất bản

Trước khi đưa vào dự án, đối chiếu các điểm sau:

- [ ] Có tài liệu về format, đơn vị, miền số và ID.
- [ ] Phân biệt schema/content/build/revision.
- [ ] Nhánh cũ và mới hơn có hành vi giữ nguồn rõ ràng.
- [ ] Field thiếu, null, rỗng, thừa đều có chính sách kiểm thử.
- [ ] Quan hệ liên trường được test, không chỉ kiểu.
- [ ] Bản DTO mới không merge trực tiếp lên world đang chạy.
- [ ] Writer chỉ mã hóa dữ liệu đã được thừa nhận.
- [ ] Test round-trip nói rõ so byte hay so ý nghĩa chuẩn hóa.
- [ ] Có giới hạn raw read, decode, parse và payload tương ứng.
- [ ] Báo cáo phân biệt mô hình, engine integration và storage durability.
- [ ] Hai tên member giống nhau sau giải escape bị từ chối trước khi định tuyến schema; bộ thử có cả hai cách viết.
- [ ] Tệp schema/content mới hơn được giữ nguyên, không được reader cũ tự ghi đè như một lần nâng cấp thành công.

Một hợp đồng lưu tốt giúp trò chơi nói trung thực ba câu: **tôi hiểu dữ liệu này**, **tôi chưa hỗ trợ dữ liệu này**, hoặc **dữ liệu vi phạm quy tắc đã công bố**. Không được thay ba câu ấy bằng một dấu “parse thành công”.

## 15. Tài liệu tham khảo

Các nguồn được mở và đối chiếu khi biên soạn. Schema Nhà kính nhỏ, số liệu, thuật toán, code và bài tập là mô hình tự xây dựng, không phải bản triển khai hay khuyến nghị mặc định của các nguồn.

1. [RFC 8259 — The JavaScript Object Notation Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259): cú pháp JSON, tên member và encoding. Dùng để phân biệt cú pháp với hợp đồng ứng dụng.
2. [RFC 7493 — The I-JSON Message Format](https://www.rfc-editor.org/rfc/rfc7493): ràng buộc để tăng khả năng trao đổi và dự đoán cách xử lý dữ liệu. Mẫu không tuyên bố đầy đủ I-JSON.
3. [RFC 8785 — JSON Canonicalization Scheme](https://www.rfc-editor.org/rfc/rfc8785): chuẩn biểu diễn canonical riêng; không đồng nhất với normalizeV2 của bài.
4. [JSON Schema 2020-12 — Core](https://json-schema.org/draft/2020-12/json-schema-core): dialect và các khái niệm schema. Khóa đúng dialect/thư viện khi tích hợp.
5. [JSON Schema 2020-12 — Validation](https://json-schema.org/draft/2020-12/json-schema-validation): keyword validation và annotation. Schema envelope minh họa không thay mọi luật payload.
6. [Godot 4.5 — Saving games](https://docs.godotengine.org/en/4.5/tutorials/io/saving_games.html): chọn trạng thái persistent và ánh xạ dữ liệu lưu; không coi ví dụ hướng dẫn là hệ save versioned hoàn chỉnh.

Mã của bài không chạy Godot, không xác minh thư viện JSON Schema cụ thể, không render Mermaid và không thử persistence trên thiết bị. Khi đưa vào một build thật, cần bổ sung bằng chứng đúng tầng thay vì nâng kết quả mô hình thành cam kết rộng hơn.
