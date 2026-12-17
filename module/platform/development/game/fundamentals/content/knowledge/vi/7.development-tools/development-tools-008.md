# Phối hợp thay đổi scene, tài nguyên và cấu hình giữa thành viên

> **Trọng tâm bài học:** phối hợp thay đổi scene, tài nguyên và cấu hình thành một gói có thể nhận và chạy lại trên máy khác, không chỉ gom các tệp mới nhất. **Nguyên tắc cốt lõi:** công cụ kết hợp dữ liệu không thay thế nghiệm thu hành vi; phải giữ đúng danh tính, nhận đủ phụ thuộc và kiểm tra lại hợp đồng của bản dựng sau tích hợp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại thay đổi theo tệp, đối tượng, thuộc tính và ảnh hưởng hành vi để chia việc hợp lý.
- Phân biệt xung đột văn bản, xung đột tham chiếu và xung đột ngữ nghĩa sau tích hợp.
- Lập gói bàn giao có mốc gốc, ý định, phụ thuộc, bằng chứng và tiêu chí nghiệm thu rõ ràng.
- Chọn sửa song song, chia scene hoặc khóa độc quyền theo khả năng kết hợp thực tế của loại tài nguyên.
- Kiểm chứng bản kết hợp bằng một mô hình chuyển trạng thái, thay vì chỉ dựa vào kết quả merge thành công.

## 1. Đơn vị phối hợp là một thay đổi hành vi có thể kiểm tra

Một tính năng nhặt vật phẩm có thể đồng thời chạm vào nhiều chuyên môn:

| Phần việc | Thay đổi nhìn thấy | Hợp đồng cần giữ |
| --- | --- | --- |
| Thiết kế màn | Di chuyển vật phẩm, điểm xuất phát hoặc đích | Người chơi vẫn có đường đi và đủ tài nguyên theo phạm vi thử |
| Mỹ thuật | Thay texture, mesh, animation hoặc pivot | Nhận diện, kích thước biểu kiến và điểm tương tác còn khớp |
| Lập trình | Đổi điều kiện nhận, thứ tự cập nhật hoặc cách phát sự kiện | Một vật phẩm không cấp thưởng hai lần, kết quả không phụ thuộc hiệu ứng |
| Âm thanh | Thay clip, bus hoặc điều kiện phát | Thông tin quan trọng không biến mất khi âm thanh bị tắt |
| Cân bằng | Đổi năng lượng, tốc độ, bán kính hoặc điểm | Mục tiêu thử còn đạt được và dữ kiện thử được ghi đúng |
| Tích hợp | Kết hợp các phần trên | Một người khác mở và chạy lại được đúng phiên bản đã nghiệm thu |

Nếu nhóm chỉ chia “Lan sửa scene, Minh sửa cấu hình” thì chưa xác định được ranh giới thật. Cấu hình năng lượng có thể phụ thuộc khoảng cách trong scene. Hai người sửa hai tệp khác nhau vẫn có thể làm hỏng cùng một vòng chơi.

Vì vậy, mỗi gói thay đổi nên trả lời bốn câu hỏi:

1. **Ý định:** hành vi hoặc cách trình bày nào cần khác đi?
2. **Phạm vi:** đối tượng, thuộc tính, tài nguyên và cấu hình nào được sửa?
3. **Phụ thuộc:** giả định nào về phần việc của người khác phải còn đúng?
4. **Bằng chứng:** bản dựng nào và ca thử nào cho thấy ý định đã đạt mà không làm mất hợp đồng cũ?

Một ảnh chụp scene không chứng minh được đường chơi hoàn tất. Một test logic không chứng minh texture đã được nhập và đóng gói. Chọn bằng chứng theo chính điều đang cam kết.

### 1.1. Tệp không đồng nghĩa với đối tượng, đối tượng không đồng nghĩa với trách nhiệm

Một scene có thể chứa hàng trăm đối tượng; một đối tượng có thể tham chiếu tài nguyên ngoài; nhiều scene có thể dùng chung một prefab hoặc resource. Phân công theo tên tệp đơn thuần dễ bỏ sót vùng ảnh hưởng.

Ví dụ, sửa material dùng chung có thể đổi hình ảnh ở nhiều màn dù chỉ một tệp được sửa. Ngược lại, đổi một override trên instance có thể chỉ tác động một vị trí. Khi giao việc, ghi rõ đang sửa **định nghĩa dùng chung** hay **biến thể cục bộ**, không chỉ ghi “đổi màu cổng”.

Không cần lập bản đồ toàn bộ dự án trước mọi chỉnh sửa. Cần biết những đường tham chiếu và điều kiện có liên quan đến thay đổi đang làm.

## 2. Nhận diện ba lớp xung đột

### 2.1. Xung đột văn bản hoặc cấu trúc lưu trữ

Hai nhánh sửa cùng vùng văn bản, hoặc công cụ không kết hợp được cấu trúc tuần tự hóa. Đây là lớp mà VCS thường nhìn thấy trực tiếp.

Đối với scene dạng văn bản, bỏ hết dấu xung đột chỉ là điều kiện cần. Người giải quyết phải hiểu đối tượng nào đang được nói tới, thuộc tính nào được hai bên thay và ID nào phải bảo toàn. Không chọn toàn bộ một phía chỉ vì bên đó mở được editor.

Với tệp nhị phân không có công cụ kết hợp phù hợp, nhóm thường chọn một phiên bản rồi tái thực hiện có chủ đích phần thay đổi còn lại. Việc này khác với nối byte hoặc sửa tay một tệp nhị phân.

### 2.2. Xung đột tham chiếu và danh tính

Các tệp có thể không xung đột dòng nào nhưng tài nguyên được scene dùng đã bị đổi danh tính, thiếu metadata, đổi đường dẫn không đồng bộ hoặc không có trong bản nhận.

Các dấu hiệu thường gặp:

- Scene có tên vật phẩm nhưng mất texture hoặc script.
- Editor trên máy tác giả vẫn dùng dữ liệu nhập cũ, còn máy khác báo thiếu.
- Đường dẫn sai chữ hoa/thường chỉ lộ ra sau xuất bản hoặc trên hệ tệp khác.
- Hai tài nguyên bị nhân bản với danh tính không như mong muốn; sửa bản này không tác động instance đang dùng bản kia.
- Máy nhận có tệp pointer của hệ lưu trữ tài nguyên lớn nhưng chưa có nội dung thực.

Cần phân biệt **nguồn tài nguyên**, **metadata phục vụ tham chiếu/nhập**, và **cache có thể tái tạo**. Chính sách lưu các loại này phải theo engine và phiên bản của dự án, không áp một mẫu ignore chung cho mọi engine.

### 2.3. Xung đột ngữ nghĩa

Mỗi thay đổi đúng khi đứng riêng nhưng tổ hợp làm hành vi sai.

Ví dụ:

- Một người kéo đích ra xa; người khác giảm số bước tối đa. Cả hai nhánh riêng đều thắng được, bản ghép thì không.
- Artist tăng thời lượng animation; programmer vẫn khóa điều khiển theo một hằng số cũ.
- Designer đổi đơn vị tốc độ từ ô/giây sang mét/giây; scene giữ tỷ lệ vật lý cũ.
- Một nhánh đổi tên action đầu vào; nhánh khác thêm hướng dẫn dùng action cũ.
- Một instance có override cũ nên không nhận thông số mới của định nghĩa chung.

Đây là lý do **merge sạch không có nghĩa tính năng đúng**. Cần thêm kiểm tra tham chiếu, hợp đồng dữ liệu và một lát hành vi đầu-cuối.

## 3. Chia quyền sửa để giảm va chạm, không khóa cả dự án

### 3.1. Chọn mức ranh giới nhỏ nhất vẫn giữ được hợp đồng

Có thể tách scene lớn thành các phần có trách nhiệm riêng, như vùng chơi, giao diện, âm thanh hoặc nhóm đối tượng tương tác. Tuy nhiên, tách ra chỉ có ích khi giao diện giữa các phần ổn định.

Một ranh giới hữu ích có thể ghi:

```text
Gói: khu giao đèn
Điểm nhận: Depot
Đầu vào: người chơi đang mang đúng một đèn
Đầu ra: sự kiện giao thành công đúng một lần
Scene con chịu trách nhiệm: bố trí và trình bày khu nhận
Lõi gameplay chịu trách nhiệm: sở hữu đèn, điểm và trạng thái ván
Không được dùng: animation kết thúc để tự cấp điểm
```

Đừng tách mọi object thành một tệp chỉ để tránh diff lớn. Điều đó có thể tạo thêm tham chiếu, override và công việc điều phối mà không giảm phụ thuộc hành vi.

### 3.2. Quyền điều phối và khóa công cụ là hai thứ khác nhau

Một thỏa thuận “Lan đang sửa scene này đến 15:00” giúp mọi người biết ai cần được trao đổi trước. Nó không tự chặn ai ghi tệp.

Một khóa độc quyền do hệ thống quản lý chỉ có ý nghĩa trong phạm vi mà hệ thống thực thi nó. Nhóm phải biết:

- Khóa tác động lên tệp, asset hay đối tượng nào.
- Người khác có thể sửa cục bộ nhưng không lưu, hay bị chặn từ đầu.
- Khi mất kết nối, hết phiên hoặc máy tắt, quyền khóa được giải phóng ra sao.
- Ai được xử lý khóa bị bỏ quên và cần giữ lại phiên bản chưa bàn giao nào trước khi can thiệp.

Không phá khóa của người khác chỉ vì không thấy họ trực tuyến. Xác minh tình trạng và bảo toàn bản làm dở trước khi chuyển quyền.

### 3.3. Bảng lựa chọn cách phối hợp

| Tình huống | Cách làm phù hợp để xem xét | Bằng chứng cần thêm |
| --- | --- | --- |
| Hai người sửa thuộc tính độc lập trong scene văn bản | Sửa song song, diff/merge theo cấu trúc nếu công cụ hỗ trợ | Mở scene, kiểm tra ID/tham chiếu và chơi thử phần liên quan |
| Hai người thay cùng vị trí hoặc cùng điều kiện thắng | Chốt một quyết định thiết kế trước khi kết hợp | Ghi lý do chọn, cập nhật tiêu chí và kiểm tra lại |
| Tệp nhị phân khó kết hợp | Quyền sửa độc quyền trong thời gian ngắn | Phiên bản gốc, bản mới và mô tả phần còn phải tái thực hiện |
| Nhiều người phụ thuộc một cấu hình chung | Chỉ định người tích hợp cấu hình hoặc gói thay đổi nguyên khối | Diff khóa/giá trị, đơn vị, mặc định và ca ảnh hưởng |
| Đổi đường dẫn tài nguyên dùng rộng | Gói di chuyển có kiểm tra tham chiếu | Tài nguyên, metadata và nơi dùng được nhận đủ trên máy khác |
| Sửa trình bày không đổi luật | Giữ API/sự kiện và kiểm tra ở biên | Tắt hiệu ứng không làm thay đổi trạng thái gameplay |

## 4. Gói bàn giao phải đủ để người nhận tái lập

### 4.1. Mẫu phiếu thay đổi

```text
Mã: LEVEL-DEPOT-06
Mốc gốc: bản tích hợp I-020
Tác giả: Lan
Ý định: tạo khoảng di chuyển dài hơn sau khi nhặt đèn
Sửa: Depot.x từ 4 thành 6; đổi đường dẫn nguồn hình của Depot
Giữ: danh tính tài nguyên Depot, tên điểm tương tác, luật nhận đèn
Phụ thuộc: cấu hình năng lượng phải đủ cho đường Player → Pickup → Depot
Không thuộc phạm vi: đổi chi phí bước hoặc điều kiện thắng
Bằng chứng cần bàn giao: trace 6 bước; kiểm tra hình qua tham chiếu cũ sau đổi nguồn
Cần rà chung: đường đi với cấu hình năng lượng mà Minh đang điều chỉnh
```

“Mốc gốc” phải dẫn đến phiên bản nguồn cụ thể trong quy trình thật, chẳng hạn commit hoặc changelist. Nhãn `I-020` ở đây chỉ là mã của bài mô phỏng; không dùng nhãn mơ hồ “bản mới nhất” trong một báo cáo cần tái lập.

### 4.2. Phân biệt dữ kiện chung và tùy chọn cá nhân

Dữ kiện chung thường gồm scene được lưu, nguồn asset, metadata cần thiết, cấu hình gameplay, phiên bản công cụ đã chọn và các phụ thuộc đã khóa theo quy trình dự án.

Tùy chọn cá nhân có thể gồm vị trí cửa sổ, đường dẫn executable riêng hoặc bố cục editor. Không nên vô tình biến những tùy chọn đó thành yêu cầu mọi người phải có cùng tên người dùng hoặc ổ đĩa.

Cấu hình dùng chung cần thể hiện:

- Khóa nào là một phần của hợp đồng; khóa nào chỉ phục vụ debug cục bộ.
- Giá trị và đơn vị, chẳng hạn `move_cost = 1` năng lượng/bước.
- Phạm vi hợp lệ và cách xử lý nếu thiếu hoặc sai kiểu.
- Thời điểm áp dụng: khi bắt đầu màn, giữa lượt hay lần chạy sau.
- Giá trị mặc định có được dùng khi thiếu dữ liệu hay phải báo lỗi.

Thay một giá trị mặc định có thể ảnh hưởng mọi scene chưa ghi override. Vì vậy, diff cấu hình nhỏ không nhất thiết là thay đổi nhỏ.

### 4.3. Một nhịp tích hợp có thể lặp lại

```mermaid
flowchart TD
    A["Chốt mốc gốc và hợp đồng hành vi"] --> B["Chia quyền sửa và phụ thuộc"]
    B --> C["Thành viên sửa và tự kiểm tra"]
    C --> D["Bàn giao diff cùng bằng chứng"]
    D --> E["Kết hợp trên bản tích hợp riêng"]
    E --> F["Kiểm tra cấu trúc và tham chiếu"]
    F --> G["Chạy lát hành vi đầu-cuối"]
    G --> H["Đối chiếu scene và bản xuất"]
    H --> I["Ghi mốc đã nghiệm thu"]
    F --> J["Giữ các phiên bản và giải quyết theo ý định"]
    G --> J
    H --> J
    J --> D
```

Trong dự án thật, cần cất hoặc chốt công việc chưa lưu trước khi thay nhánh/tích hợp để editor không ghi đè lại dữ liệu cũ. Khi công cụ ngoài thay tệp, xác nhận cách editor tải lại và lưu lại. Không bấm lưu một scene cũ còn mở chỉ vì thấy nó trên màn hình.

## 5. Ví dụ hoàn chỉnh: tích hợp màn “Một đèn về trạm”

### 5.1. Hợp đồng của nguyên mẫu

Đây là mô hình dữ liệu và chương trình kiểm tra tích hợp tự xây dựng cho bài học. Nó **không đọc định dạng scene của Unity, Godot hoặc Unreal Engine**, không thay công cụ merge của engine và không kiểm chứng texture thực trên GPU.

Màn là một bảng trống 9 × 3 ô, không có vật cản:

- Người chơi bắt đầu ở `(0, 1)`.
- Đèn ở `(2, 1)`; bước vào ô đèn thì nhận đèn.
- Trạm giao ban đầu ở `(4, 1)`; đến trạm khi đang mang đèn thì thắng.
- Mỗi bước ngang/dọc hợp lệ tốn `moveCost` năng lượng.
- Hành động sai, đi ra ngoài hoặc hành động sau kết thúc không sửa trạng thái.
- Nếu giao đèn ở bước làm năng lượng về 0 thì **vẫn thắng**. Nếu chưa giao và không còn đủ năng lượng cho bước tiếp thì thua.
- Hai asset logic là `item` và `depot`. Đường dẫn nguồn có thể đổi, nhưng danh tính được dùng để bàn giao phải được giữ nếu đó vẫn là cùng tài nguyên.

Mốc gốc có 8 năng lượng, chi phí 1/bước. Đường ngắn nhất đi qua đèn rồi tới trạm cần 4 bước.

Hai thay đổi được kiểm tra riêng:

| Nhánh | Ý định | Sửa | Kết quả riêng |
| --- | --- | --- | --- |
| Lan: bố trí/hình | Đường sau khi nhặt dài hơn, đổi hình trạm | `Depot.x: 4 → 6`; đổi đường dẫn nguồn hình trạm, giữ identity | Cần 6 bước, còn 2 năng lượng, thắng |
| Minh: cấu hình | Giới hạn ngân sách sát đường đi của mốc gốc | `initialEnergy: 8 → 4` | Cần 4 bước, còn 0 năng lượng, thắng |

Khi ghép cả hai, không thuộc tính nào bị hai bên sửa chung: trạm ở x = 6 nhưng chỉ có 4 năng lượng. Đây là **xung đột ngữ nghĩa**, dù mọi tiền điều kiện sửa thuộc tính đều có thể khớp.

Quyết định tích hợp của ví dụ: giữ vị trí mới, nâng ngân sách lên 6 để đường chơi tối thiểu lại hoàn tất. Đây là quyết định cho dữ kiện giả định của bài, không phải khuyến nghị rằng mọi game đều nên cho đúng đủ năng lượng.

### 5.2. Chương trình kiểm tra tự chứa

Người học lưu toàn bộ khối dưới thành `collaboration-lab.mjs` rồi chạy bằng Node.js có hỗ trợ ES module và `structuredClone`:

```sh
node collaboration-lab.mjs
```

Chương trình dùng một phép **so sánh rồi cập nhật** (compare-and-set, viết tắt CAS): mỗi sửa đổi mang giá trị đã biết trước đó, và việc kết hợp bị chặn nếu giá trị hiện tại đã khác theo một ý định khác. Phép này minh họa tiền điều kiện của thay đổi, không tự hiểu thiết kế và không thay thế merge ba phía của VCS.

Chương trình không cài thư viện, không kết nối mạng, không tạo kho Git và không sửa tệp dự án. Mọi mốc và bản kết hợp tồn tại trong bộ nhớ. Nó chỉ hỗ trợ sửa các thuộc tính lá đã tồn tại; thêm/xóa node, thay schema hoặc merge tệp engine thật nằm ngoài phạm vi.

```javascript
import assert from "node:assert/strict";

const clone = value => structuredClone(value);
const own = (object, key) =>
  object !== null && typeof object === "object" &&
  Object.prototype.hasOwnProperty.call(object, key);
const at = (a, b) => a.x === b.x && a.y === b.y;
const distance = (a, b) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
const primitive = value => value === null ||
  typeof value === "string" || typeof value === "boolean" ||
  (typeof value === "number" && Number.isFinite(value));

const base = {
  schema: 1,
  scene: {
    width: 9, height: 3,
    player: { x: 0, y: 1 },
    pickup: { x: 2, y: 1, texture: "item" },
    depot: { x: 4, y: 1, texture: "depot" }
  },
  assets: {
    item: { source: "art/item.png", identity: "R_ITEM" },
    depot: { source: "art/depot.png", identity: "R_DEPOT" }
  },
  config: { initialEnergy: 8, moveCost: 1, cellSize: 32 }
};

// Mô hình CAS theo thuộc tính: chỉ kết hợp nếu giá trị gốc còn khớp.
// Đây không phải thuật toán merge ba phía đầy đủ của một VCS.
function mergePatch(current, changes) {
  if (!Array.isArray(changes)) throw new TypeError("changes must be an array");
  const seen = new Set();
  const planned = [];
  const conflicts = [];
  for (const change of changes) {
    const { path, before, after } = change;
    if (!Array.isArray(path) || path.length < 1 || path.length > 4 ||
        path.some(key => typeof key !== "string" ||
          ["__proto__", "prototype", "constructor"].includes(key)) ||
        !primitive(before) || !primitive(after)) {
      throw new TypeError("unsupported patch shape");
    }
    const token = JSON.stringify(path);
    if (seen.has(token)) throw new TypeError("duplicate path in patch");
    seen.add(token);
    let owner = current;
    for (const key of path.slice(0, -1)) {
      if (!own(owner, key)) throw new TypeError("unknown path");
      owner = owner[key];
    }
    const key = path.at(-1);
    if (!own(owner, key) || !primitive(owner[key])) {
      throw new TypeError("unknown or non-leaf property");
    }
    if (Object.is(owner[key], after)) continue; // Đã hội tụ về cùng giá trị.
    if (!Object.is(owner[key], before)) {
      conflicts.push({ path: path.join("."), expected: before,
        current: owner[key], requested: after });
    } else {
      planned.push(change);
    }
  }
  if (conflicts.length) return { ok: false, conflicts };
  // Chỉ áp dụng sau khi tất cả tiền điều kiện qua; không sửa current.
  const candidate = clone(current);
  for (const { path, after } of planned) {
    let owner = candidate;
    for (const key of path.slice(0, -1)) owner = owner[key];
    owner[path.at(-1)] = after;
  }
  return { ok: true, candidate };
}

function inspect(doc) {
  const errors = [];
  const positive = value => Number.isSafeInteger(value) && value > 0;
  if (doc?.schema !== 1 || !doc.scene || !doc.config || !doc.assets) {
    return { ok: false, errors: ["SCHEMA"] };
  }
  const s = doc.scene;
  const c = doc.config;
  if (!positive(s.width) || !positive(s.height) ||
      s.width > 100 || s.height > 100 ||
      !Number.isSafeInteger(c.initialEnergy) || c.initialEnergy < 0 ||
      !positive(c.moveCost) || !positive(c.cellSize)) {
    return { ok: false, errors: ["RANGE_OR_UNIT"] };
  }
  const names = ["player", "pickup", "depot"];
  for (const name of names) {
    const point = s[name];
    if (!point || !Number.isSafeInteger(point.x) ||
        !Number.isSafeInteger(point.y) || point.x < 0 || point.y < 0 ||
        point.x >= s.width || point.y >= s.height) {
      errors.push("POSITION:" + name);
    }
  }
  if (errors.length) return { ok: false, errors };
  if (at(s.player, s.pickup) || at(s.player, s.depot) || at(s.pickup, s.depot)) {
    errors.push("DISTINCT_POINTS_REQUIRED");
  }
  const identities = new Set();
  for (const asset of Object.values(doc.assets)) {
    if (!asset || typeof asset.source !== "string" || !asset.source.trim() ||
        typeof asset.identity !== "string" || !asset.identity.trim()) {
      errors.push("ASSET_RECORD");
    } else if (identities.has(asset.identity)) {
      errors.push("DUPLICATE_IDENTITY:" + asset.identity);
    } else {
      identities.add(asset.identity);
    }
  }
  for (const name of ["pickup", "depot"]) {
    if (typeof s[name].texture !== "string" || !own(doc.assets, s[name].texture)) {
      errors.push("MISSING_REFERENCE:" + name);
    }
  }
  // Công thức này chỉ đúng với bảng trống, bước bốn hướng của bài.
  const requiredMoves = distance(s.player, s.pickup) + distance(s.pickup, s.depot);
  const requiredEnergy = requiredMoves * c.moveCost;
  if (!Number.isSafeInteger(requiredEnergy)) errors.push("ENERGY_OVERFLOW");
  else if (c.initialEnergy < requiredEnergy) errors.push("ENERGY_BUDGET");
  return { ok: errors.length === 0, errors, requiredMoves, requiredEnergy };
}

const directions = Object.freeze({ R: [1, 0], L: [-1, 0], U: [0, -1], D: [0, 1] });
function begin(doc) {
  return { x: doc.scene.player.x, y: doc.scene.player.y,
    energy: doc.config.initialEnergy, carrying: false, phase: "playing" };
}
function step(doc, state, action) {
  if (state.phase !== "playing" || !own(directions, action)) return clone(state);
  const [dx, dy] = directions[action];
  const x = state.x + dx;
  const y = state.y + dy;
  if (x < 0 || y < 0 || x >= doc.scene.width || y >= doc.scene.height ||
      state.energy < doc.config.moveCost) return clone(state);
  const next = { ...state, x, y, energy: state.energy - doc.config.moveCost };
  if (at(next, doc.scene.pickup)) next.carrying = true;
  if (next.carrying && at(next, doc.scene.depot)) next.phase = "won";
  else if (next.energy < doc.config.moveCost) next.phase = "lost";
  return next;
}
function pathBetween(a, b) {
  return [
    ...Array(Math.abs(b.x - a.x)).fill(b.x >= a.x ? "R" : "L"),
    ...Array(Math.abs(b.y - a.y)).fill(b.y >= a.y ? "D" : "U")
  ];
}
function smoke(doc) {
  const gate = inspect(doc);
  if (!gate.ok) return { ok: false, errors: gate.errors };
  const route = [...pathBetween(doc.scene.player, doc.scene.pickup),
    ...pathBetween(doc.scene.pickup, doc.scene.depot)];
  let state = begin(doc);
  const trace = [clone(state)];
  for (const action of route) {
    state = step(doc, state, action);
    trace.push(clone(state));
  }
  return { ok: state.phase === "won", state, trace };
}
function merged(doc, patch) {
  const result = mergePatch(doc, patch);
  assert.equal(result.ok, true);
  return result.candidate;
}

const layoutPatch = [
  { path: ["scene", "depot", "x"], before: 4, after: 6 },
  { path: ["assets", "depot", "source"],
    before: "art/depot.png", after: "art/depot_gold.png" }
];
const energyPatch = [
  { path: ["config", "initialEnergy"], before: 8, after: 4 }
];
const baseBefore = clone(base);
const layout = merged(base, layoutPatch);
const balance = merged(base, energyPatch);
assert.equal(smoke(base).ok, true);
assert.equal(smoke(layout).state.energy, 2);
assert.equal(smoke(balance).state.energy, 0);
assert.equal(smoke(balance).state.phase, "won");
assert.equal(layout.assets.depot.identity, "R_DEPOT");
assert.deepEqual(base, baseBefore);

// Không đụng cùng thuộc tính nên CAS qua, nhưng hành vi bị chặn.
const combined = merged(layout, energyPatch);
assert.deepEqual(inspect(combined).errors, ["ENERGY_BUDGET"]);
assert.equal(smoke(combined).ok, false);
assert.equal(inspect(combined).requiredMoves, 6);

// Hai người đổi cùng vị trí theo hai ý định khác nhau.
const layoutBeforeConflict = clone(layout);
const conflict = mergePatch(layout, [
  { path: ["config", "cellSize"], before: 32, after: 48 },
  { path: ["scene", "depot", "x"], before: 4, after: 5 }
]);
assert.equal(conflict.ok, false);
assert.equal(conflict.conflicts[0].path, "scene.depot.x");
assert.deepEqual(layout, layoutBeforeConflict); // Không áp dụng dở cellSize.

// Quyết định được hai bên chấp nhận: giữ layout mới, ngân sách mới là 6.
const approved = merged(combined, [
  { path: ["config", "initialEnergy"], before: 4, after: 6 }
]);
const result = smoke(approved);
assert.equal(result.ok, true);
assert.equal(result.state.energy, 0);
assert.equal(result.trace.length, 7); // Trạng thái đầu và sáu bước.
assert.deepEqual(step(approved, result.state, "L"), result.state);
assert.deepEqual(mergePatch(approved, layoutPatch).candidate, approved);

const missing = merged(approved, [
  { path: ["scene", "depot", "texture"], before: "depot", after: "depot_missing" }
]);
assert.ok(inspect(missing).errors.includes("MISSING_REFERENCE:depot"));
const invalidUnits = merged(approved, [
  { path: ["config", "moveCost"], before: 1, after: 0 }
]);
assert.deepEqual(inspect(invalidUnits).errors, ["RANGE_OR_UNIT"]);
assert.throws(() => mergePatch(approved, [
  { path: ["scene", "unknown", "x"], before: 0, after: 1 }
]), TypeError);

console.log("PASS: base, separate branches, semantic conflict, property conflict, resolution");
console.log(JSON.stringify({
  depot: approved.scene.depot,
  asset: approved.assets.depot,
  initialEnergy: approved.config.initialEnergy,
  trace: result.trace.map(s => `(${s.x},${s.y}) E=${s.energy} ${s.phase}`)
}, null, 2));
```

### 5.3. Đọc đúng kết quả

Dấu vết của bản đã giải quyết phải có:

| Bước | Vị trí | Năng lượng | Mang đèn | Trạng thái |
| --- | --- | --- | --- | --- |
| Đầu | `(0, 1)` | 6 | Không | Đang chơi |
| 1 | `(1, 1)` | 5 | Không | Đang chơi |
| 2 | `(2, 1)` | 4 | Có | Đang chơi |
| 3 | `(3, 1)` | 3 | Có | Đang chơi |
| 4 | `(4, 1)` | 2 | Có | Đang chơi |
| 5 | `(5, 1)` | 1 | Có | Đang chơi |
| 6 | `(6, 1)` | 0 | Có | Thắng |

Ở bước 4 không thắng nữa vì trạm đã chuyển. Ở bước 6, thắng được xét trước nhánh hết năng lượng. Nếu chương trình coi hết năng lượng là thua trước khi xét giao đèn, nó không còn thực hiện đúng hợp đồng đã ghi.

Các kiểm tra trong chương trình thể hiện những quyết định phối hợp riêng biệt:

1. **Bảo toàn mốc:** cả hai nhánh được dựng từ cùng một `base`; các hàm không sửa mốc này.
2. **Giữ danh tính:** đổi đường dẫn nguồn không mặc nhiên đổi `R_DEPOT`. Nhưng registry trong bộ nhớ không chứng minh tệp ảnh mới thực sự được bàn giao.
3. **Không áp dụng dở:** nếu một patch có một thuộc tính xung đột, toàn bộ patch đó bị từ chối; `cellSize` không lén đổi thành 48.
4. **Tách kết hợp khỏi nghiệm thu:** CAS không tìm thấy cùng thuộc tính bị sửa vẫn chưa đủ. `inspect` phát hiện ngân sách không còn đáp ứng đường đi.
5. **Ghi quyết định mới:** sửa từ 4 lên 6 dựa trên bản đã kết hợp, không giả vờ rằng một bên ngay từ đầu đã đưa ra giá trị 6.

Khi thêm vật cản, cổng hoặc chi phí theo địa hình, công thức Manhattan không còn tự chứng minh đường khả thi. Cần thay gate bằng phép kiểm tra phù hợp như chạy route chuẩn đã duyệt hoặc thuật toán tìm đường theo luật thật. Không giữ một phép đo cũ sau khi giả định của nó đã thay đổi.

### 5.4. Phiếu nghiệm thu cho bản kết hợp

```text
Mốc: I-021, mô phỏng trong bài
Nhận: thay đổi bố trí của Lan + thay đổi năng lượng của Minh
Xung đột thuộc tính: không có trong hai patch chính
Xung đột hành vi: đường 6 bước nhưng ngân sách chỉ 4
Quyết định: giữ trạm x=6; chốt initialEnergy=6
Tham chiếu: scene dùng asset key depot, identity vẫn R_DEPOT
Kiểm tra logic: thắng sau sáu bước; năng lượng 0; input sau thắng không đổi trạng thái
Chưa chứng minh: ảnh thật, import, collider, editor và bản xuất của một engine
Việc phải làm khi chuyển vào dự án thật: nhận nguồn + metadata; mở scene; chạy từ đầu;
kiểm tra trên bản xuất với cùng cấu hình và ghi mã bản dựng
```

Điểm “chưa chứng minh” không làm hồ sơ vô giá trị. Nó ngăn nhóm dùng kết quả của một harness dữ liệu để khẳng định cả chuỗi công cụ đồ họa đã đạt.

## 6. Áp dụng vào engine mà không nhầm công cụ với hợp đồng

### 6.1. Unity: scene/prefab, metadata và merge theo cấu trúc

Trong tài liệu Unity 6.0, UnityYAMLMerge hỗ trợ kết hợp scene/prefab theo cấu trúc, nhưng vẫn có trường hợp cần công cụ xử lý tiếp. Công cụ đó không quyết định thay nhóm về vị trí hợp lý của một cổng hoặc ngân sách năng lượng của màn. Dùng đúng phiên bản và cấu hình merge đã được thử trên một xung đột nhỏ trước khi dựa vào nó cho scene quan trọng.

Metadata `.meta` giữ danh tính và thiết lập nhập của asset. Nếu di chuyển hoặc đổi tên qua công cụ ngoài editor, phải giữ nó đi cùng asset. Không tạo lại metadata để làm diff “gọn” hoặc để xóa lỗi mất tham chiếu. Sau tích hợp, kiểm tra cả định nghĩa prefab và các instance/override có liên quan; mở được định nghĩa gốc chưa chứng minh mọi instance đang dùng giá trị mong muốn.

### 6.2. Godot: nguồn, thiết lập nhập và phần có thể tái tạo

Godot cung cấp các định dạng thuận tiện cho VCS, nhưng vẫn cần tổ chức quyền sửa scene và resource dùng chung. Với Godot 4.1 trở lên theo tài liệu đã đối chiếu, cache `.godot/` thuộc nhóm bỏ khỏi VCS; tệp `<asset>.import` cạnh nguồn chứa thiết lập nhập cần được bàn giao. Không nhầm tệp thiết lập này với dữ liệu đã nhập trong cache. Các quy tắc metadata khác phải kiểm tra theo đúng phiên bản của dự án.

Gom asset gần scene liên quan giúp nhận diện phạm vi thay đổi, nhưng resource dùng chung vẫn có thể tác động nhiều nơi. Khi chuyển scene/tài nguyên, kiểm tra tham chiếu qua editor, đường dẫn có đúng chữ hoa/thường và hành vi sau nhập lại, thay vì chỉ xem diff.

### 6.3. Phiên chỉnh sửa cộng tác không phải bản dựng đã nghiệm thu

Unreal Engine Multi-User Editing minh họa một kiểu cộng tác theo phiên, trong đó các loại nội dung có nhịp đồng bộ khác nhau và có cơ chế khóa tương ứng. Việc thấy thay đổi trên máy khác không có nghĩa toàn bộ dữ liệu của dự án đã được nhận hoặc một mốc bền vững đã được chốt.

Với bất kỳ công cụ cộng tác trực tiếp nào, nhóm vẫn cần thống nhất trạng thái khởi đầu, phần đã lưu, nguồn được nhận đủ và người chịu trách nhiệm đưa kết quả vào quy trình quản lý phiên bản. Không mặc định nút Undo trên máy mình có thể đảo mọi thao tác của người khác.

## 7. Giải quyết xung đột theo ý định và giữ đường quay lại

### 7.1. Khi sửa cùng thuộc tính

Trước khi chọn giá trị, đặt ba phiên bản cạnh nhau: gốc chung, phía thứ nhất và phía thứ hai. Ghi lại điều mỗi bên muốn đạt. Có thể kết quả đúng là một giá trị thứ ba được cả hai chấp nhận, không phải chọn nguyên một phía.

Ví dụ `Depot.x` đổi từ 4 thành 5 ở một nhánh và thành 6 ở nhánh khác. Không có phép trung bình nào mặc nhiên tạo thiết kế đúng. Quyết định phải dựa vào đường chơi, vùng nhìn và mục tiêu thử; sau đó cập nhật route/tiêu chí tương ứng.

Nếu không hiểu dữ liệu tuần tự hóa, bảo toàn các phiên bản và giải quyết trong editor hoặc bằng công cụ được hỗ trợ. Không xóa ngẫu nhiên ID, thứ tự con hoặc khối resource để làm parser hết lỗi.

### 7.2. Khi nhiều tệp ghép được nhưng game sai

Dùng một lát hành vi ngắn có đầu vào/đầu ra xác định để tìm lớp sai:

1. Nguồn và cấu hình nào thực sự có trong bản đang chạy?
2. Object đang dùng định nghĩa chung hay override cục bộ?
3. Tham chiếu có trỏ đúng tài nguyên đã nhận không?
4. Luật có thực hiện đúng giá trị hiện tại không?
5. Hợp đồng giữa bố trí, đơn vị và cấu hình có còn nhất quán không?
6. Phần trình bày có đang báo sai dù trạng thái luật đúng không?

Điều tra theo dấu vết giúp tránh “sửa bằng cách tăng năng lượng thật cao” khi nguyên nhân thực ra là một collider chặn đường hoặc một cấu hình cũ chưa được nhận.

### 7.3. Hoàn tác có phạm vi

Khi bản tích hợp lỗi, đầu tiên phân biệt công việc đã được chia sẻ và công việc chỉ có cục bộ. Giữ lại thay đổi chưa bàn giao của người khác, snapshot/copy cần thiết và bằng chứng tái hiện trước khi thao tác.

Với lịch sử đã chia sẻ, ưu tiên quy trình tạo thay đổi đảo có thể rà soát, thay vì viết lại lịch sử chung chỉ để che một lần tích hợp thất bại. Không dùng lệnh xóa sạch hoặc reset diện rộng như một bước mặc định của tài liệu này. Khi chưa biết trạng thái đang lưu ở đâu, dừng phần thao tác ghi và xác minh trước.

Sau khi quay về mốc cũ, phải đối chiếu **cả gói**: scene, tài nguyên, metadata, cấu hình và phụ thuộc. Chỉ trả lại scene nhưng giữ cấu hình mới có thể tạo một tổ hợp chưa từng được nghiệm thu.

## Lỗi thường gặp và cách sửa

| Cách làm | Hệ quả dễ gặp | Điều chỉnh cụ thể |
| --- | --- | --- |
| Nhận scene mà không nhận thay đổi tài nguyên liên quan | Máy tác giả đúng, máy nhận mất hình hoặc script | Rà danh sách tham chiếu và gói nguồn/metadata cùng nhau |
| “Accept ours/theirs” cho cả scene mà không đọc ý định | Mất phần việc hợp lệ của người khác | So ba phía theo đối tượng, chốt quyết định và tái thực hiện phần cần giữ |
| Merge sạch là đóng tính năng | Xung đột năng lượng–bố trí bị bỏ lọt | Chạy route chuẩn bằng cấu hình đã ghép và lưu trace |
| Mọi người đổi cấu hình toàn cục cho tiện thử | Kết quả thử không thể so sánh, scene khác bị ảnh hưởng | Tách cấu hình thử có danh tính; ghi thời điểm áp dụng và phạm vi |
| Mở scene cũ rồi bấm lưu sau khi chuyển phiên bản | Editor ghi trả dữ liệu cũ lên bản mới | Chốt công việc trước khi đổi; tải lại đúng scene và rà diff sau lưu |
| Đổi đường dẫn nhưng xem nhẹ danh tính/metadata | Tham chiếu bị tạo lại hoặc trỏ nhầm | Di chuyển theo quy trình engine; kiểm chứng trên bản nhận độc lập |
| Khóa một tệp lớn suốt cả sprint | Các phần không liên quan cũng bị chặn | Thu nhỏ phạm vi/khung giờ khóa và tạo ranh giới hợp lý |

## Bài thực hành

### Bài 1. Hai patch sạch nhưng phạm vi thay đổi

Giữ bảng trống 9 × 3 của ví dụ. Mốc gốc có Player `(0,1)`, Pickup `(2,1)`, Depot `(4,1)`, năng lượng 8, chi phí 1/bước. Nhánh A đưa Pickup đến `(2,2)` nhưng giữ Depot. Nhánh B giảm năng lượng xuống 4 nhưng giữ bố trí gốc.

Yêu cầu:

- Tính đường ngắn nhất qua Pickup rồi Depot ở từng nhánh và bản kết hợp.
- Phân loại vấn đề: thuộc tính bị sửa chung hay hợp đồng hành vi.
- Đề xuất một quyết định tích hợp giữ vị trí Pickup mới; ghi ngân sách tối thiểu và một ca thử ở đúng ngưỡng.

### Bài 2. Bàn giao tài nguyên mà máy tác giả vẫn chạy

Nhóm đổi nguồn hình trạm từ `art/depot.png` sang `art/depot_gold.png`. Tác giả chỉ bàn giao scene, máy tác giả vẫn hiển thị hình. Máy khác nhận mã nguồn rồi mở dự án báo thiếu tài nguyên.

Dữ kiện bổ sung: scene vẫn dùng cùng danh tính logic của trạm; chưa có bằng chứng tệp ảnh mới và metadata cần thiết đã được nhận ở máy thứ hai. Chưa xác định engine cụ thể.

Hãy lập quy trình xác minh không quá sáu bước, phân biệt điều đã biết với các nguyên nhân có thể. Không kết luận ngay lỗi do cache hoặc tự tạo metadata mới. Đầu ra gồm danh sách vật liệu cần nhận và phép thử cuối chứng minh gói bàn giao đủ.

### Bài 3. Patch có một trường hợp xung đột

Dùng `layout` của ví dụ: `Depot.x = 6`, `cellSize = 32`. Một patch có hai thao tác:

```javascript
[
  { path: ["config", "cellSize"], before: 32, after: 48 },
  { path: ["scene", "depot", "x"], before: 4, after: 5 }
]
```

Yêu cầu xác định kết quả trả về, giá trị thực của hai thuộc tính sau lời gọi và lý do không áp dụng riêng thao tác thứ nhất. Sau đó mô tả hồ sơ cần có nếu hai người đồng ý đổi Depot sang x = 5 nhưng chưa đồng ý đổi kích thước ô.

### Bài 4. Nhận gói kết hợp và giữ nguyên công việc chưa chia sẻ

Một màn khác có bảng trống 7 × 3, bước bốn hướng, Player `(0,1)`, Pickup `(1,1)` và Depot `(5,1)`. Mốc đã nghiệm thu `S-040` có 6 năng lượng, chi phí 1/bước; giao đèn ở bước làm năng lượng về 0 vẫn thắng. Nhánh A chuyển Depot sang `(6,1)` và đổi nguồn hình từ `depot.png` sang `depot_blue.png`, giữ danh tính `R_DEPOT`. Nhánh B giữ bố trí của `S-040`, đổi chi phí thành 2/bước và năng lượng đầu thành 10. Cả hai nhánh đều báo đã qua phép thử logic riêng.

Máy nhận ghép được các tệp nhưng chưa nhận nguồn `depot_blue.png` cùng metadata/thiết lập nhập cần thiết; chỉ có ảnh chụp từ máy A. Trên máy nhận còn một bản sửa chữ hướng dẫn chưa chia sẻ, không thuộc gói này. Nhóm muốn giữ vị trí Depot mới và chi phí 2/bước.

Đầu ra cần nộp:

1. Bảng số bước và năng lượng tối thiểu của A, B và bản kết hợp; phân loại các lỗi mà merge sạch không phát hiện.
2. Một quyết định tích hợp mới phù hợp ý định đã cho, với ngân sách chính xác, route chuẩn và hai ca hồi quy tại ngưỡng/ngay dưới ngưỡng.
3. Phiếu nhận gói ghi phần còn thiếu, bằng chứng cần có trên máy nhận và điều kiện được đánh dấu nghiệm thu. Không coi ảnh chụp hoặc kiểm thử logic là chứng cứ ảnh thật đã được nhận đủ.
4. Nếu phải quay lại `S-040` trước hạn thử, nêu những thành phần nào phải đối chiếu cùng nhau và cách bảo toàn bản sửa chữ hướng dẫn. Không đề xuất xóa sạch thư mục hoặc ghi đè công việc chưa chia sẻ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Nhánh A cần `|(2−0)| + |(2−1)| + |(4−2)| + |(1−2)| = 6` bước, trong ngân sách 8 nên thắng. Nhánh B giữ đường 4 bước, ngân sách 4 nên thắng ở bước cuối. Bản kết hợp cần 6 nhưng chỉ có 4, vì vậy gate ngân sách không đạt. Không có thuộc tính sửa chung: vị trí Pickup và cấu hình năng lượng khác nhau. Nếu giữ vị trí mới và chi phí 1, ngân sách tối thiểu là 6. Route `R,R,D,R,R,U` kết thúc ở Depot với 0 năng lượng và phải thắng; thử ngân sách 5 để xác nhận chưa đủ. Route này đi qua Pickup ở bước 3.

**Bài 2.** Một quy trình hợp lý: ghi mã bản nguồn/bản dựng ở hai máy; xem diff và tham chiếu thực của scene; kiểm tra ảnh mới và metadata/thiết lập nhập theo engine đã được đưa vào gói chưa; kiểm tra máy nhận có nội dung thật chứ không chỉ pointer; nhận phần thiếu vào bản kiểm chứng độc lập rồi nhập/mở bằng công cụ đã chốt; chạy từ scene đầu và bản xuất, kiểm tra trạm hiển thị và nhận đèn đúng. Đã biết máy nhận thiếu tài nguyên, chưa biết cache là nguyên nhân. Gói đủ phải gồm nguồn ảnh, danh tính/metadata cần thiết, scene tham chiếu và cấu hình công cụ liên quan. Không dùng “máy tác giả chạy” thay phép thử trên bản nhận.

**Bài 3.** Kết quả `ok: false`, xung đột tại `scene.depot.x`, giá trị mong đợi 4, hiện tại 6, giá trị yêu cầu 5. `current` không bị sửa: `cellSize` vẫn 32 và Depot.x vẫn 6. Áp dụng dở sẽ tạo bản chưa được tác giả bàn giao hoặc người tích hợp phê duyệt. Nếu quyết định mới chỉ đổi Depot, lập patch mới dựa trên hiện tại `6 → 5`, không mang theo thay đổi kích thước ô; ghi lý do, đường chơi/ngân sách và ca hồi quy. Không sửa `before` thành 6 chỉ để bỏ qua xung đột mà không có quyết định thiết kế.

**Bài 4.** Bảng đối chiếu trên bảng trống:

| Bản | Bước qua Pickup rồi tới Depot | Chi phí/bước | Ngân sách đầu | Năng lượng tối thiểu | Kết quả gate |
| --- | --- | --- | --- | --- | --- |
| A | `1 + 5 = 6` | 1 | 6 | 6 | Đạt logic ở đúng ngưỡng |
| B | `1 + 4 = 5` | 2 | 10 | 10 | Đạt logic ở đúng ngưỡng |
| Ghép A và B | `1 + 5 = 6` | 2 | 10 | 12 | Không đạt ngân sách |

Đây là một xung đột hành vi giữa bố trí và cấu hình, không phải hai người sửa cùng thuộc tính. Nguồn ảnh/metadata chưa có còn là thiếu gói tài nguyên/tham chiếu, độc lập với phép tính. Chưa nhận đủ không đồng nghĩa tài nguyên đã mất danh tính; giữ `R_DEPOT` và xác minh nội dung nhận thay vì tạo ID mới.

Quyết định mới giữ Depot ở x = 6, chi phí 2 và nâng năng lượng đầu lên **12**. Ghi đây là quyết định được duyệt trên bản kết hợp, không đổi âm thầm hồ sơ của B. Route `R,R,R,R,R,R` nhận đèn ở bước 1 và giao ở bước 6. Bảng năng lượng sau các bước là `10,8,6,4,2,0`; bước cuối phải thắng. Ca ngay dưới ngưỡng với 11 năng lượng bị gate ngân sách chặn. Nếu chỉ kiểm tra hàm bước độc lập, sau bước 5 còn 1 và ván đã thua; nó không được đi bước thứ sáu bằng năng lượng âm.

Phiếu nhận phải đánh dấu riêng: logic sau điều chỉnh đã được kiểm tra; ảnh mới và metadata/thiết lập nhập chưa đủ; editor/bản xuất trên máy nhận chưa nghiệm thu. Nhận nguồn thật cùng phần tham chiếu theo đúng engine/phiên bản, kiểm tra danh tính, nhập và mở scene trên bản nhận độc lập, rồi chạy route và bản xuất. Chỉ chốt mốc khi phần hình và hành vi đều có bằng chứng trong đúng cấu hình đó. Ảnh chụp từ A chỉ mô tả ý định hình ảnh, không thay các bước này.

Nếu quay lại `S-040`, đối chiếu scene, vị trí Depot, nguồn hình/metadata, cấu hình chi phí–năng lượng và phụ thuộc/công cụ của chính mốc đó. Trước khi áp dụng thay đổi đảo có phạm vi, tách và giữ bản sửa chữ hướng dẫn chưa chia sẻ bằng cách lưu riêng theo quy trình nhóm; xác nhận lại nội dung sau phục hồi. Không dùng thao tác diện rộng để đưa cả thư mục về mốc cũ. Cuối cùng chạy lại đường 5 bước với chi phí 1/ngân sách 6 và kiểm tra hình của `S-040`, đồng thời bảo đảm bản sửa chữ chưa bị mất.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thành viên sửa hai tệp khác nhau vẫn có thể gây xung đột ngữ nghĩa?
2. Giữ nguyên chuỗi `identity` trong registry đã đủ chứng minh một ảnh được nhận và hiển thị đúng chưa? Còn cần kiểm tra điều gì?
3. Khi CAS phát hiện một thuộc tính trong patch không còn khớp, vì sao mô hình không áp dụng trước những thuộc tính còn lại? CAS có phải merge ba phía của Git không?
4. Một khóa trong công cụ và thỏa thuận người phụ trách khác nhau ở đâu? Người giữ khóa mất kết nối có cho phép xóa ngay bản làm dở không?
5. Vì sao nhìn thấy một thay đổi trong phiên cộng tác trực tiếp chưa đủ để gọi đó là mốc đã nghiệm thu?
6. Sau khi thêm vật cản, công thức khoảng cách Manhattan của harness còn chứng minh được đường giao đèn khả thi không? Cần thay đổi gate thế nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Hai tệp có thể cùng tham gia một hợp đồng, như bố trí xác định số bước còn cấu hình xác định ngân sách. Không có dòng bị sửa chung chỉ nói về cấu trúc thay đổi; phải kết hợp dữ liệu rồi chạy lát hành vi để kiểm tra ý nghĩa của tổ hợp.
2. Chưa. Identity là dấu liên kết logic; phải có nguồn thật, metadata/thiết lập nhập phù hợp và nơi tham chiếu đúng. Máy nhận cần nhập/mở và kiểm tra bản xuất theo cam kết; registry trong bộ nhớ không đọc hay xác nhận byte ảnh thực.
3. Patch là một gói ý định có tiền điều kiện. Áp dụng một phần có thể tạo cấu hình trung gian chưa được bàn giao hoặc phê duyệt. Mô hình kiểm tra toàn bộ trước khi tạo candidate và không sửa `current`; đây chỉ là CAS thuộc tính, không tái hiện thuật toán merge ba phía của Git.
4. Thỏa thuận phân công giúp điều phối nhưng không tự chặn ghi. Khóa chỉ thực thi những hạn chế mà công cụ quy định; nó có thể chặn lưu nhưng vẫn cho sửa cục bộ. Mất kết nối không chứng minh bản làm dở không còn giá trị: cần xác minh chủ sở hữu, phạm vi khóa và bảo toàn phiên bản trước khi chuyển quyền.
5. Đồng bộ theo phiên có thể áp dụng khác nhau cho từng loại dữ liệu và chưa chứng minh mọi nguồn đã lưu hoặc có trong bản nhận độc lập. Mốc nghiệm thu còn cần danh tính nguồn cụ thể, gói đủ phụ thuộc và bằng chứng hành vi/bản xuất theo phạm vi cam kết.
6. Không. Manhattan trong bài là độ dài route ngắn nhất trên bảng trống bốn hướng; khi thêm vật cản, giá trị đó có thể chỉ còn là cận dưới hoặc có thể không có đường. Gate phải xét luật mới bằng route chuẩn hợp lệ hoặc phép tìm đường phù hợp, tính chi phí theo route ấy rồi chạy kiểm tra đầu-cuối.

</details>

## Checklist nghiệm thu gói phối hợp

- [ ] Phiếu thay đổi ghi được mốc nguồn cụ thể, tác giả, ý định và phần không thuộc phạm vi.
- [ ] Phạm vi sửa phân biệt định nghĩa dùng chung với instance/override và liệt kê nơi dùng liên quan.
- [ ] Quyền sửa/khóa có phạm vi, thời hạn và cách bảo toàn bản làm dở khi chuyển quyền.
- [ ] Gói nhận có scene, nguồn tài nguyên, metadata/thiết lập nhập và cấu hình liên quan; không chỉ có ảnh chụp hoặc pointer.
- [ ] Danh tính tài nguyên và tham chiếu được đối chiếu sau đổi tên/đường dẫn, kể cả chữ hoa–thường.
- [ ] Công cụ và phiên bản phụ thuộc của bản đang thử khớp hồ sơ, không bị thay bằng tùy chọn cá nhân.
- [ ] Xung đột thuộc tính được giải quyết theo ý định ba phía; không áp dụng dở một patch bị từ chối.
- [ ] Gate ngữ nghĩa dùng đúng giả định về bảng, vật cản, đơn vị và chi phí; không đồng nhất merge sạch với PASS.
- [ ] Có trace đầu-cuối cho nhặt–giao, ca thắng sát ngưỡng và hành động sau kết thúc.
- [ ] Bản nhận độc lập được kiểm tra trong editor và bản xuất theo cam kết; phần chưa thử được ghi rõ là chưa chứng minh.
- [ ] Phương án hoàn tác đối chiếu cả gói và bảo toàn công việc chưa chia sẻ trước khi ghi nhận mốc nghiệm thu.

## Ghi nhớ trước khi nhận một thay đổi chung

Một cách tự rà nhanh là đặt câu hỏi theo chuỗi: **đúng mốc chưa → nhận đủ chưa → tham chiếu đúng chưa → hợp đồng còn đúng chưa → chạy lại được chưa**.

Bảo vệ danh tính không có nghĩa không bao giờ đổi tài nguyên. Khóa quyền sửa không có nghĩa khóa sự trao đổi. Công cụ merge giúp kết hợp dữ liệu nhưng không hiểu mục tiêu trải nghiệm. Một gói nhỏ, ý định rõ và phép thử đúng phạm vi thường có giá trị hơn một lần gom hàng chục tệp rồi cố nhớ ai đã sửa gì.

## Tài liệu tham khảo

Các tài liệu sau được dùng để đối chiếu hành vi công cụ. Nhánh `stable` và tài liệu nhà cung cấp có thể cập nhật; trong dự án thật cần lưu phiên bản engine và quy trình đã kiểm chứng.

- [Git — git-merge](https://git-scm.com/docs/git-merge): tra mốc gốc, cách biểu diễn xung đột và các bước giải quyết; mô hình CAS trong bài không phải bản thực thi thuật toán của Git.
- [Unity 6.0 — Smart merge](https://docs.unity.com/en-us/engine/6000.0/manual/get-started/project-configuration/version-control/smart-merge): tra phạm vi UnityYAMLMerge và bước xử lý khi công cụ không tự kết hợp được scene/prefab.
- [Unity 6.0 — Asset metadata](https://docs.unity.com/en-us/engine/6000.0/manual/assets-and-media/import-assets/asset-metadata): tra danh tính asset, `.meta`, thiết lập nhập và việc giữ metadata khi di chuyển tài nguyên.
- [Godot Engine — Version control systems](https://docs.godotengine.org/en/stable/tutorials/best_practices/version_control_systems.html): đối chiếu các nhóm tệp cần loại khỏi VCS theo phiên bản, thay vì sao chép ignore của engine khác.
- [Godot Engine — Import process](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/import_process.html): tra khác biệt giữa nguồn, tệp thiết lập `<asset>.import` và cache trong `.godot/imported/`.
- [Godot Engine — Project organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/project_organization.html): tham khảo cách đặt tài nguyên gần scene và tránh sai chữ hoa/thường trên đường dẫn.
- [Epic Games — Multi-User Editing Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/multi-user-editing-overview-for-unreal-engine): đối chiếu nhịp đồng bộ, khóa và lịch sử thao tác trong phiên chỉnh sửa cộng tác; không coi một phiên là thay thế mọi bước quản lý phiên bản và nghiệm thu.
