# Phân biệt đối tượng theo kế thừa và theo thành phần

> **Trọng tâm bài học:** phân biệt quan hệ kiểu với việc lắp các khả năng vào một đối tượng, để thay đổi di chuyển, thu thập hoặc trình bày không kéo theo cả cây nhân vật. **Nguyên tắc cốt lõi:** chọn kế thừa khi cần giữ một hợp đồng thay thế ổn định; chọn thành phần khi cần phối hợp các trách nhiệm có quyền sở hữu và thứ tự tương tác rõ ràng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt quan hệ chuyên biệt hóa bằng kế thừa với quan hệ sở hữu và ủy quyền bằng thành phần.
- Kiểm tra một lớp con có giữ hợp đồng mà nơi gọi kỳ vọng ở lớp cha hay không.
- Nhận diện các chiều biến thể độc lập đang bị ép vào cùng một cây lớp.
- Thiết kế quyền sở hữu dữ liệu, thứ tự gọi và giao diện giữa các thành phần của một đối tượng.
- Chọn và kiểm chứng một cách kết hợp kế thừa với thành phần cho nguyên mẫu game nhỏ.

## 1. Hai quan hệ trả lời hai câu hỏi khác nhau

### Kế thừa: đối tượng này có thể thay cho một loại nào?

Một lớp con nhận quan hệ với lớp cha và có thể tái sử dụng hoặc chuyên biệt hóa cách thực hiện hành vi. Trong C#, một lớp có một lớp cha trực tiếp; trong JavaScript, cú pháp `extends` cũng tạo quan hệ lớp cha–lớp con. Đây là cơ chế ngôn ngữ. Quyết định rằng một kiểu game nên nằm dưới kiểu khác là quyết định thiết kế, không tự được chứng minh bởi việc chương trình biên dịch.

Giả sử một màn chơi có nhiều cách tính điểm. Bộ kết thúc màn chỉ cần hỏi một đối tượng tính điểm: “Với kết quả này, được bao nhiêu điểm?”. Một hợp đồng nhỏ có thể quy định:

- Đầu vào là số kiện hợp lệ đã giao và số giây còn lại, đều không âm.
- Đầu ra là số nguyên không âm.
- Gọi hàm không thay đổi kết quả màn chơi và không cấp vật phẩm.
- Gọi lại với cùng đầu vào cho cùng kết quả.

Hai lớp con có thể thực hiện cách tính khác nhau mà vẫn giữ hợp đồng này. Nơi gọi không phải biết lớp nào đang được dùng. Đó là giá trị của đa hình, không chỉ là việc bớt chép vài dòng mã.

Ngược lại, một `DecorativeCart` bị đặt dưới `MovableCart` nhưng luôn ném lỗi khi gọi `move()` có thể khiến nơi gọi phải kiểm tra tên lớp trước mỗi bước. Cây kiểu nói rằng nó có khả năng di chuyển, nhưng hành vi lại phủ nhận điều đó. Hãy sửa hợp đồng hoặc quan hệ kiểu, thay vì rải ngoại lệ khắp vòng cập nhật.

“Lớp con vẫn có phương thức cùng tên” chưa đủ. Cần xét những gì người dùng API được phép dựa vào: đầu vào hợp lệ, điều kiện sau lời gọi, dữ liệu nào được thay đổi và tác dụng phụ nào có thể xuất hiện. Nếu lớp con tự thêm điều kiện “chỉ được gọi sau khi mở cửa sổ âm thanh”, nó có thể phá nơi gọi vốn không biết điều kiện đó.

### Thành phần: đối tượng sở hữu những khả năng nào?

Một đối tượng được cấu tạo từ các phần nhỏ, mỗi phần chịu một nhóm trách nhiệm. Đối tượng điều phối hoặc các hệ thống liên quan ủy quyền công việc cho những phần đó. Quan hệ thường là “có một” hoặc “dùng một”, không phải “là một”.

Ví dụ một xe giao thư có bộ di chuyển, bộ thu thập và bộ trình bày. Một xe chạy hai ô không cần là lớp con của xe vừa chạy một ô vừa thu thập. Nó có thể dùng cùng bộ thu thập với cấu hình di chuyển khác. Một biển tĩnh cũng có thể dùng cách trình bày tương tự mà không cần được gắn vào cây `MovableCart`.

Ở đây **thành phần là ranh giới trách nhiệm**, không nhất thiết là một nút trong editor. Một thành phần có thể là một object thuần, một lớp nhỏ, một node con, một script gắn vào đối tượng hoặc một cơ chế do engine cung cấp. Chỉ tách một tệp dài thành ba tệp rồi cho chúng sửa chung mọi biến không tạo ra ranh giới hữu ích.

### Không phải hai phe loại trừ nhau

Cùng một chương trình có thể dùng cả hai:

- Kế thừa từ lớp nền mà engine yêu cầu để tham gia vòng đời.
- Cấu tạo một đối tượng gameplay bằng nhiều thành phần.
- Dùng một giao diện nhỏ để thay bộ di chuyển mà không đổi đối tượng chủ.
- Dùng kế thừa nông bên trong một họ thành phần có hợp đồng ổn định.

Một `MotorComponent` được viết bằng class vẫn là thành phần khi nó được một đối tượng khác sở hữu và sử dụng. Dùng từ khóa `class` không đồng nghĩa với thiết kế mọi đối tượng bằng cây kế thừa. Tương tự, chuyển toàn bộ hàm sang function không tự khiến thiết kế ít phụ thuộc hơn.

## 2. Khi một cây lớp đang gánh quá nhiều chiều biến thể

Xét bốn yêu cầu cho nguyên mẫu giao thư:

| Chiều thay đổi | Các lựa chọn đang có | Có buộc những chiều khác đổi không? |
| --- | --- | --- |
| Cách di chuyển | Mỗi lệnh một ô, mỗi lệnh hai ô | Không; xe nào cũng có thể thu thập |
| Nhiệm vụ | Chỉ di chuyển, thu kiện tại điểm dừng | Không; không quyết định màu hoặc điều khiển |
| Trình bày | Dòng chữ, hình ảnh về sau | Không được quyết định việc cộng điểm |
| Nguồn điều khiển | Lệnh người chơi, kịch bản kiểm thử | Không nên thay đổi cách xác nhận kiện |

Nếu mỗi lần kết hợp đều tạo thêm lớp, tên lớp sẽ bắt đầu chứa nhiều khả năng: `FastCollectingPlayerCart`, `FastCollectingScriptedCart`, `SlowCollectingPlayerCart`. Vấn đề không nằm ở số ký tự. Khi sửa một quy tắc thu thập, nhóm phải tìm các nhánh đang sao chép quy tắc ấy; khi thêm cách di chuyển, nhóm phải xem lại nhiều tổ hợp.

Với ba khả năng nhị phân, có thể có tối đa tám tổ hợp cấu hình. Không có nghĩa cứ ba khả năng là bắt buộc tạo tám lớp, cũng không có nghĩa mọi tổ hợp đều có ý nghĩa. Con số chỉ nhắc rằng số tổ hợp tiềm năng tăng nhanh khi các chiều thay đổi độc lập. Hãy kiểm tra tổ hợp cần hỗ trợ thực tế, thay vì dựng toàn bộ một thư viện kiểu dự phòng.

Một cách tách phù hợp hơn có thể là:

- **Danh tính xe**: mã thực thể, vòng đời và điểm vào nhận lệnh.
- **Di chuyển**: quy tắc nhận hướng, vị trí và giới hạn đường.
- **Thu thập**: kiện còn trên tuyến, kiện đã nhận và điểm của phiên.
- **Trình bày**: chuyển snapshot hoặc sự kiện đã xác nhận thành đầu ra.

Các phần không độc lập hoàn toàn. Thu thập cần biết vị trí sau di chuyển. Điểm cần dựa vào kiện thật sự được nhận. “Giảm phụ thuộc” ở đây là làm rõ một chiều đọc dữ liệu và một thứ tự, không phải cấm mọi thành phần giao tiếp.

### Những dấu hiệu đáng điều tra

1. Lớp cha có nhiều cờ `canMove`, `canCollect`, `hasSound`; phần lớn phương thức chỉ kiểm tra cờ rồi bỏ qua.
2. Một thay đổi hành vi phải được chép qua nhiều lớp không có quan hệ chuyên biệt hóa thật sự.
3. Lớp con vô hiệu hóa phần lớn API của lớp cha hoặc yêu cầu nơi gọi biết tên kiểu cụ thể.
4. Cây lớp phản ánh danh mục trong tài liệu thiết kế nhưng không giúp bảo vệ hợp đồng mã.
5. Hai đối tượng khác họ cần cùng một khả năng và nhóm phải chọn một lớp cha giả tạo chỉ để dùng lại khả năng đó.

Đây là tín hiệu để xem lại, không phải phán quyết “kế thừa luôn sai”. Với hai loại ổn định và một hợp đồng nhỏ, cây nông có thể dễ hiểu hơn một hệ lắp ghép tổng quát.

## 3. Tách thành phần cần kèm hợp đồng dữ liệu và thời gian

### Ai được ghi dữ liệu nào?

Đặt tên rõ nguồn có thẩm quyền trước khi nối các object:

| Dữ liệu | Nơi được thay đổi trong ví dụ | Nơi chỉ đọc |
| --- | --- | --- |
| Vị trí trên tuyến | Bộ di chuyển | Bộ thu thập và đầu ra |
| Kiện còn lại, kiện đã nhận | Bộ thu thập | Đối tượng chủ và đầu ra |
| Điểm | Bộ thu thập theo giá trị kiện xác nhận | Đầu ra |
| Lịch sử thông báo | Bộ trình bày | Kiểm thử |
| Phiên còn hoạt động không | Đối tượng chủ | Nơi gửi lệnh |

Không giữ cả `cart.score`, `collector.score`, `hud.score` như ba nguồn có quyền quyết định. HUD có thể giữ bản hiển thị cuối để vẽ nhanh, nhưng phải biết đó là bản sao và biết cách thay bằng snapshot chuẩn khi cần. Mã âm thanh không được tăng điểm sau khi âm thanh phát xong.

### Ai gọi trước, ai gọi sau?

Nếu bộ thu thập chạy trước di chuyển, kiện ở ô đích có thể chỉ được nhận vào lệnh tiếp theo. Nếu nó chạy sau, kiện được nhận trong chính lệnh đến nơi. Cả hai đều có thể là một thiết kế, nhưng không thể để thứ tự thêm component trong editor vô tình quyết định luật này.

Trong bài, một lệnh hợp lệ đi qua chuỗi cố định:

```mermaid
flowchart LR
    A["Lệnh của người chơi hoặc bộ kiểm thử"] --> B["Đối tượng xe kiểm tra vòng đời và dữ liệu"]
    B --> C["Bộ di chuyển dự tính ô đích"]
    C --> D["Chốt vị trí hợp lệ"]
    D --> E["Bộ thu thập xét ô vừa chốt"]
    E --> F["Snapshot và danh sách sự kiện kết quả"]
    F --> G["Bộ trình bày xuất thông báo"]
    G --> H["Người chơi nhận phản hồi"]
```

Sơ đồ cho thấy luồng gọi của một lệnh, không phải một engine đa luồng. Việc các hộp tách nhau không chứng minh chúng an toàn khi chạy song song. Muốn song song phải xem lại dữ liệu đọc/ghi, điểm đồng bộ và thứ tự công bố kết quả.

### Tham chiếu trực tiếp hay sự kiện?

Dùng tham chiếu có kiểu hoặc giao diện hẹp khi có một phụ thuộc bắt buộc, gần và rõ: bộ thu thập cần một snapshot vị trí. Dùng sự kiện kết quả khi nhiều nơi có thể phản ứng mà không quyết định lại kết quả: âm thanh, chữ nổi và thống kê cùng nhận “đã nhận kiện”.

Không cần một event bus toàn cục chỉ để nối hai thành phần trong một object. Một lời gọi rõ ràng thường dễ lần theo hơn. Nếu dùng sự kiện, phải quy định phát đồng bộ hay xếp hàng, ai tháo kết nối và sự kiện của phiên cũ được loại bằng cách nào.

Trong sản phẩm mẫu, mỗi lần gọi trả về một mảng sự kiện chỉ của lệnh đó. Bộ trình bày nhận bản kết quả sau khi luật đã chốt. Không có listener nền hoặc callback đến trễ, nên ví dụ chưa cần giải quyết thuê bao hay bất đồng bộ. Khi thêm chúng, đó là hợp đồng mới cần kiểm tra chứ không phải lợi ích tự có của composition.

## 4. Chọn theo độ ổn định của quan hệ, không theo khẩu hiệu

| Tình huống | Hướng khởi đầu hợp lý | Cần kiểm chứng |
| --- | --- | --- |
| Một họ kiểu nhỏ có cùng hợp đồng, khác một cách thực hiện | Giao diện hoặc lớp nền nông với đa hình | Mỗi biến thể giữ đầu vào và kết quả mà nơi gọi dựa vào |
| Các khả năng thay đổi độc lập và cần kết hợp lại | Thành phần có API hẹp, lắp ở một nơi | Cấu hình hợp lệ, phụ thuộc và quyền ghi dữ liệu |
| Chỉ khác tốc độ, màu hoặc điểm thưởng | Cùng mã với cấu hình riêng | Dữ liệu được kiểm tra, không chia sẻ nhầm trạng thái phiên |
| Một đoạn tính toán thuần dùng ở nhiều nơi | Hàm hoặc module dùng chung | Đơn vị, đầu vào, tác dụng phụ; không nhất thiết tạo component |
| Cần tham gia vòng đời của engine | Dùng đúng lớp nền/cơ chế của engine | Ghép phần luật vào mà không vi phạm vòng đời |
| Hàng chục nghìn đối tượng có xử lý giống nhau | Đo trước, rồi cân nhắc cách bố trí dữ liệu/hệ thống | Frame time, bộ nhớ, chi phí truy cập; không suy từ sơ đồ lớp |

### Chi phí của kế thừa

Nơi gọi có thể gọn vì dựa vào một hợp đồng chung. Nhưng sửa lớp nền có thể ảnh hưởng nhiều lớp con; trạng thái `protected` rộng khiến quan hệ phụ thuộc khó nhìn thấy. Khi lớp con phải gọi `super.update()` ở đúng vị trí để bảo toàn luật, hãy biến yêu cầu đó thành một hợp đồng và kiểm thử, hoặc chuyển phần điều phối về một nơi không bị ghi đè tùy tiện.

### Chi phí của thành phần

Nhóm phải viết phần lắp ráp và xác nhận các mảnh khớp nhau. Một component dùng tên chuỗi để tìm năm component khác vào mỗi khung hình có thể chỉ là một lớp lớn bị cắt thành nhiều nơi. Cấu hình sai có thể trở thành lỗi lúc chạy thay vì lỗi biên dịch, tùy ngôn ngữ và công cụ.

Dữ liệu phiên chia sẻ nhầm, thứ tự cập nhật không rõ và listener không được tháo vẫn là lỗi kiến trúc. Đổi từ `extends` sang một danh sách component không tự sửa những lỗi ấy. Ví dụ dưới đây dùng một bộ dựng nhỏ có tên tham số rõ ràng, không tạo trình cắm component tùy ý trong lúc chơi.

### Thành phần đối tượng chưa phải ECS

Một object sở hữu các object con và gọi chúng là một dạng thiết kế theo thành phần. ECS thường nói tới việc phân biệt danh tính thực thể, dữ liệu thành phần và các hệ thống xử lý theo tập dữ liệu; từng framework có chi tiết khác nhau. Không gọi ví dụ này là ECS chỉ vì có ba lớp nhỏ.

Tương tự, việc có nhiều component không tự cho biết chúng nằm liên tiếp trong bộ nhớ hoặc được cập nhật theo batch. Bài này tập trung vào **ranh giới hành vi của một đối tượng**. Quyết định bố trí dữ liệu cho hiệu năng cần bằng chứng riêng.

## 5. Ví dụ hoàn chỉnh: hai cấu hình xe trên cùng một hợp đồng

### 5.1. Luật và phạm vi nguyên mẫu

Ta xây một phòng thử dòng lệnh cho xe giao thư. Mỗi xe có một tuyến độc lập gồm các ô nguyên từ `0` tới `4`; bắt đầu ở `0`. Hai kiện ban đầu là `A` tại ô `1`, trị giá `2` điểm, và `B` tại ô `3`, trị giá `3` điểm. Hai xe không tranh cùng kiện của một thế giới chung: mỗi xe được tạo với bản trạng thái thu thập riêng để so sánh cách lắp ráp.

Một lệnh có dạng `{ dx: -1 }`, `{ dx: 0 }` hoặc `{ dx: 1 }`:

- `dx` là hướng, không phải số ô tùy ý. `0` là đứng chờ.
- Xe thường đi một ô mỗi lệnh; xe bước dài đi hai ô.
- Nếu ô đích ngoài `0..4`, toàn bộ lệnh bị từ chối: không di chuyển, không thu kiện.
- Thu kiện tại **ô dừng**, sau khi di chuyển được chấp nhận. Không xét các ô bị bước qua.
- Chờ ở ô đang có kiện cũng được xét thu, nhưng một kiện chỉ cấp điểm một lần.
- Lệnh sai cấu trúc, lệnh sau khi xe bị đóng hoặc lệnh ra biên không đổi trạng thái luật.
- Thông báo trình bày hỏng không được khiến điểm đã xác nhận bị cấp thêm khi thử gửi lại đầu ra.

Quy tắc bước qua không thu là lựa chọn có chủ đích để làm khác biệt hai cấu hình quan sát được. Nó không phải thuật toán va chạm liên tục và không đại diện cho mọi game di chuyển.

### 5.2. Các mảnh và trách nhiệm

- `LineMotor` giữ vị trí, kiểm tra đích và chốt vị trí; `stride` là cấu hình, không cần lớp `FastCart`.
- `ParcelCollection` giữ bản sao danh sách kiện, tập đã nhận và điểm; không có quyền đổi vị trí.
- `TextDisplay` giữ các dòng đầu ra; không có quyền sửa hai phần luật.
- `Cart` giữ vòng đời, điều phối thứ tự và cung cấp snapshot. Nó không chứa một bản sao thứ hai của vị trí hay điểm.
- `buildCart()` là điểm lắp ráp. Mỗi lần gọi tạo component mới, chỉ tái sử dụng dữ liệu định nghĩa bất biến.

Không thiết kế API thêm/bớt component giữa một lệnh. Nếu nguyên mẫu sau này cần mất khả năng thu thập lúc chơi, hãy thêm một trạng thái khả năng có hợp đồng rõ, hoặc thay cấu hình tại một ranh giới an toàn; đừng sửa cấu trúc đối tượng ngay trong vòng duyệt mà chưa định nghĩa hậu quả.

### 5.3. Chương trình tự chứa

Lưu khối sau thành `cart-composition.mjs`, chạy bằng `node cart-composition.mjs` với Node.js có hỗ trợ class private fields. Chương trình chỉ dùng thư viện chuẩn, không tải package và không tạo kết nối mạng.

```javascript
import assert from "node:assert/strict";

function integerIn(value, min, max, name) {
  if (!Number.isSafeInteger(value) || value < min || value > max) {
    throw new TypeError(`${name} must be an integer in ${min}..${max}`);
  }
  return value;
}

class LineMotor {
  #x = 0;
  #stride;

  constructor(stride) {
    this.#stride = integerIn(stride, 1, 2, "stride");
  }

  get x() { return this.#x; }

  plan(dx) {
    const next = this.#x + dx * this.#stride;
    if (next < 0 || next > 4) {
      return Object.freeze({ ok: false, reason: "OUT_OF_BOUNDS" });
    }
    return Object.freeze({ ok: true, next });
  }

  commit(next) {
    this.#x = integerIn(next, 0, 4, "next");
  }
}

class ParcelCollection {
  #remaining;
  #collected = [];
  #score = 0;

  constructor(definitions) {
    if (!Array.isArray(definitions)) throw new TypeError("parcels must be an array");
    this.#remaining = new Map();
    for (const d of definitions) {
      if (d === null || typeof d !== "object" ||
          typeof d.id !== "string" || d.id.length === 0 ||
          this.#remaining.has(d.id)) {
        throw new TypeError("parcel id must be nonempty and unique");
      }
      const parcel = Object.freeze({
        id: d.id,
        x: integerIn(d.x, 0, 4, "parcel x"),
        points: integerIn(d.points, 1, 100, "parcel points")
      });
      this.#remaining.set(parcel.id, parcel);
    }
    if (this.#remaining.size > 20) throw new TypeError("too many parcels");
  }

  collectAt(x) {
    const events = [];
    for (const [id, parcel] of this.#remaining) {
      if (parcel.x !== x) continue;
      this.#remaining.delete(id);
      this.#collected.push(id);
      this.#score += parcel.points;
      events.push(Object.freeze({ type: "COLLECTED", id, points: parcel.points }));
    }
    return events;
  }

  snapshot() {
    return Object.freeze({
      score: this.#score,
      collected: Object.freeze([...this.#collected]),
      remaining: Object.freeze([...this.#remaining.keys()])
    });
  }
}

class TextDisplay {
  #lines = [];
  #closed = false;

  show(frame) {
    if (this.#closed) throw new Error("display already closed");
    const ids = frame.events.filter(e => e.type === "COLLECTED").map(e => e.id);
    this.#lines.push(`${frame.id}: x=${frame.x}, score=${frame.score}, got=${ids.join(",") || "-"}`);
  }

  get lines() { return Object.freeze([...this.#lines]); }
  close() { this.#closed = true; }
}

// One runtime component instance belongs to only one Cart for its lifetime.
const adopted = new WeakSet();

class Cart {
  #id;
  #motor;
  #collection;
  #display;
  #active = true;

  constructor(id, { motor, collection, display }) {
    if (typeof id !== "string" || id.length === 0) throw new TypeError("bad cart id");
    if (!(motor instanceof LineMotor) || !(collection instanceof ParcelCollection) ||
        !(display instanceof TextDisplay)) throw new TypeError("bad component set");
    const parts = [motor, collection, display];
    if (parts.some(part => adopted.has(part))) throw new Error("component already owned");
    for (const part of parts) adopted.add(part);
    this.#id = id;
    this.#motor = motor;
    this.#collection = collection;
    this.#display = display;
  }

  snapshot() {
    return Object.freeze({
      id: this.#id,
      active: this.#active,
      x: this.#motor.x,
      ...this.#collection.snapshot()
    });
  }

  act(command) {
    if (!this.#active) return Object.freeze({ ok: false, reason: "DISPOSED" });
    if (command === null || typeof command !== "object" || Array.isArray(command) ||
        Object.keys(command).length !== 1 || !Object.hasOwn(command, "dx") ||
        !Number.isInteger(command.dx) || ![-1, 0, 1].includes(command.dx)) {
      return Object.freeze({ ok: false, reason: "INVALID_COMMAND" });
    }
    const plan = this.#motor.plan(command.dx);
    if (!plan.ok) return plan;

    const before = this.#motor.x;
    this.#motor.commit(plan.next);
    const events = [];
    if (before !== plan.next) {
      events.push(Object.freeze({ type: "MOVED", from: before, to: plan.next }));
    }
    events.push(...this.#collection.collectAt(plan.next));
    const frame = Object.freeze({ ...this.snapshot(), events: Object.freeze(events) });
    let presentationError = null;
    try { this.#display.show(frame); }
    catch (error) { presentationError = String(error.message); }
    return Object.freeze({ ok: true, frame, presentationError });
  }

  dispose() {
    if (!this.#active) return false;
    this.#active = false;
    this.#display.close();
    return true;
  }
}

const parcels = Object.freeze([
  Object.freeze({ id: "A", x: 1, points: 2 }),
  Object.freeze({ id: "B", x: 3, points: 3 })
]);

function buildCart(id, stride) {
  const display = new TextDisplay();
  const cart = new Cart(id, {
    motor: new LineMotor(stride),
    collection: new ParcelCollection(parcels),
    display
  });
  return Object.freeze({ cart, display });
}

const normal = buildCart("normal", 1);
const longStep = buildCart("long-step", 2);
const dxs = [1, 0, 1, 1, 0, 1, 1];
const normalResults = dxs.map(dx => normal.cart.act({ dx }));
const longResults = dxs.map(dx => longStep.cart.act({ dx }));

assert.equal(normal.cart.snapshot().x, 4);
assert.equal(normal.cart.snapshot().score, 5);
assert.deepEqual(normal.cart.snapshot().collected, ["A", "B"]);
assert.equal(longStep.cart.snapshot().x, 4);
assert.equal(longStep.cart.snapshot().score, 0);
assert.deepEqual(longStep.cart.snapshot().remaining, ["A", "B"]);
assert.equal(normalResults.filter(r => !r.ok).length, 1);
assert.equal(longResults.filter(r => !r.ok).length, 3);

const saved = normal.cart.snapshot();
assert.equal(normal.cart.act({ dx: 2 }).reason, "INVALID_COMMAND");
assert.deepEqual(normal.cart.snapshot(), saved);
assert.throws(() => saved.collected.push("FAKE"), TypeError);
assert.equal(normal.cart.dispose(), true);
assert.equal(normal.cart.dispose(), false);
const closed = normal.cart.snapshot();
assert.equal(normal.cart.act({ dx: -1 }).reason, "DISPOSED");
assert.deepEqual(normal.cart.snapshot(), closed);

console.log(normal.display.lines.join("\n"));
console.log("long-step:", JSON.stringify(longStep.cart.snapshot()));
console.log("PASS composition sample");
```

Đây là mô hình trong bộ nhớ. Bộ hiển thị chỉ giữ dòng chữ, không mở cửa sổ hoặc phát âm thanh. `instanceof` tại điểm lắp ráp là ràng buộc có chủ đích của mẫu nhỏ: chỉ nhận ba họ component được hỗ trợ. Nó không phải lời khuyên phải dùng kiểm tra kiểu cụ thể trong mọi game. Khi cần plugin thực sự, có thể thay bằng giao diện được kiểm tra bằng công cụ kiểu và bộ nghiệm thu.

### 5.4. Đọc dấu vết thay vì chỉ nhìn chữ PASS

| Lệnh | Xe thường: vị trí, điểm | Xe bước dài: vị trí, điểm | Điều được kiểm chứng |
| --- | --- | --- | --- |
| `+1` | `1`, `2` | `2`, `0` | Cùng bộ thu thập, khác ô dừng |
| `0` | `1`, `2` | `2`, `0` | Chờ không cấp lại kiện A |
| `+1` | `2`, `2` | `4`, `0` | Không thu các ô bị bước qua |
| `+1` | `3`, `5` | Bị từ chối, giữ `4`, `0` | Hai cấu hình có miền bước khác nhau |
| `0` | `3`, `5` | `4`, `0` | Kiện B không cấp lại |
| `+1` | `4`, `5` | Bị từ chối, giữ `4`, `0` | Kiểm tra biên thuộc bộ di chuyển |
| `+1` | Bị từ chối, giữ `4`, `5` | Bị từ chối, giữ `4`, `0` | Từ chối không gọi thu thập/trình bày |

Hai xe dùng chung **định nghĩa** kiện nhưng không dùng chung `Map`, điểm hoặc danh sách đã nhận. Việc xe thường lấy A không xóa A khỏi tuyến riêng của xe bước dài. Nếu game yêu cầu hai xe tranh kiện trên cùng bản đồ, phải chuyển quyền sở hữu kiện sang một đối tượng thế giới chung và thiết kế việc xác nhận nhận kiện tại đó. Không xóa chữ “riêng” khỏi mô tả rồi coi chương trình hiện tại đã đúng cho nhiều người.

### 5.5. Vì sao chọn cách lắp ráp này?

1. **Độ dài bước là dữ liệu của cùng một hợp đồng di chuyển.** Hai stride không cần hai lớp xe; đây là số ô mỗi lệnh, không phải vận tốc theo giây. Nếu có cơ chế khác hẳn, như đi theo đường định sẵn, mới xem liệu cùng giao diện `plan/commit` còn phù hợp.
2. **Một nguồn cho mỗi dữ kiện.** Xe không chép vị trí hoặc điểm vào trường riêng; snapshot tổng hợp từ hai phần có quyền giữ dữ liệu. Đầu ra không được ghi ngược vào luật.
3. **Thứ tự được viết tại một điểm.** `Cart.act` chốt di chuyển rồi thu thập. Đổi thứ tự sẽ đổi kết quả, nên nó được kiểm tra bằng dấu vết chứ không phụ thuộc việc component được kéo vào editor trước hay sau.
4. **Tách lỗi luật khỏi lỗi phản hồi.** Nếu `show()` thất bại, lệnh đã có kết quả và `presentationError` mô tả vấn đề đầu ra. Không gọi lại `act()` để thử vẽ lại, vì như vậy là gửi một hành động mới. Một adapter thật có thể lưu `frame` để trình bày lại.
5. **Vòng đời nhỏ và rõ.** Sau `dispose()`, xe không nhận lệnh. Component đã được nhận vào một xe không được gắn sang xe khác; đóng một xe không phải trả state của nó về “mới”. Muốn chơi lại thì tạo instance mới qua bộ dựng.

Mẫu không cung cấp rollback cho một lỗi lập trình bất ngờ ném ra giữa `motor.commit()` và `collectAt()`. Các thành phần luật ở đây được kiểm tra đầu vào từ trước và không gọi I/O, nên đường chạy hợp lệ không dự kiến ném lỗi. Với giao dịch nhiều nguồn có thể thất bại, cần một thiết kế chuyển trạng thái khác, chẳng hạn tính toàn bộ state kế tiếp rồi công bố một lần. Đừng lấy `try/catch` quanh đầu ra làm bằng chứng toàn bộ lệnh có tính giao dịch.

### 5.6. Nếu giữ cách kế thừa thì điều gì vẫn hợp lý?

Ta có thể dùng một lớp `CartBase` chỉ giữ danh tính và vòng đời, rồi các lớp con chọn cách lắp component trong constructor. Cách này có ích khi engine hoặc công cụ cần một loại đã đăng ký. Điều cần tránh là đặt toàn bộ logic thu thập vào `CartBase`, rồi cho lớp con tắt nó bằng cờ không liên quan.

Một phép thử dễ dùng: bỏ tên lớp ra khỏi màn hình. Với hai đối tượng đều được quảng cáo có hợp đồng `act`, bộ kiểm thử có gửi cùng đầu vào hợp lệ và giải thích được đầu ra theo cấu hình không? Nếu phải biết tên lớp để né một lỗi vốn không có trong hợp đồng, quan hệ kiểu hoặc hợp đồng đang thiếu chính xác.

## 6. Đưa ranh giới vào engine mà không ánh xạ máy móc

Trong Unity, GameObject gắn nhiều component và có Transform xác định biến đổi không gian. Điều đó không buộc mọi khái niệm luật nhỏ phải thành một `MonoBehaviour`. Có thể giữ hàm luật thuần hoặc object dữ liệu do một script adapter sử dụng; vị trí authoritative trong physics phải được chọn theo hệ đang dùng, tránh vừa tự gán transform vừa để một hệ khác ghi đè mà không có chính sách.

Trong Unreal Engine, Actor có các component; `UActorComponent`, `USceneComponent` và `UPrimitiveComponent` có vai trò khác nhau. Không gắn vị trí không gian cho mọi component như thể chúng đều là Scene Component. Khi đưa một khả năng vào tick hoặc gỡ nó ra, phải theo vòng đăng ký và vòng đời của engine, không chỉ thêm/xóa một phần tử trong mảng riêng.

Trong Godot, node con, object thuần hoặc Resource có thể phục vụ những vai trò khác nhau. Không phải mọi dữ kiện cần một Node. Điều cần hỏi là có cần tham gia cây scene, vòng xử lý, transform hay serialization không. Cây node cha–con cũng không tự là cây kế thừa: một node chứa node con là quan hệ cấu trúc instance, còn script kế thừa một kiểu là quan hệ kiểu.

Các mô tả trên là điểm định hướng để đọc tài liệu của đúng engine và phiên bản dự án. Chương trình JavaScript không chứng minh các callback native hoặc bản xuất của ba engine đã được nghiệm thu. Khi chuyển sang engine, hãy giữ lại bảng dấu vết và thêm các ca vòng đời thực: tắt đối tượng, đổi scene, tái sử dụng instance và đóng ứng dụng.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chia thành `PlayerData`, `PlayerLogic`, `PlayerManager` nhưng cả ba vẫn ghi điểm | Tách theo danh từ thay vì quyền thay đổi; một sự kiện có thể bị tính nhiều lần hoặc bị ghi đè | Chỉ định một nơi chốt điểm từ kiện đã xác nhận; hai nơi còn lại nhận snapshot hoặc sự kiện, không tự cấp điểm |
| Cho hai đối tượng kế thừa một lớp chỉ để dùng lại hàm khoảng cách | Khả năng dùng chung phép tính không chứng minh quan hệ thay thế; lớp cha kéo theo API và vòng đời không cần thiết | Chuyển phép tính thuần sang module; chỉ đặt lớp con khi nơi gọi có thể dựa vào toàn bộ hợp đồng liên quan |
| Đổi cây lớp thành “túi component”, thiếu vị trí nhưng chỉ phát hiện khi thu kiện | Phụ thuộc bắt buộc bị ẩn; cấu hình lỗi xuất hiện muộn giữa phiên | Kiểm tra đủ component và hợp đồng ngay tại bộ dựng trước khi nhận quyền sở hữu hoặc cho đối tượng hoạt động |
| Mỗi component tự tìm và sửa mọi component khác | Phụ thuộc chỉ bị phân tán; khó biết thứ tự nào quyết định vị trí và điểm | Thu hẹp port đọc/ghi; đặt chuỗi dự tính → chốt vị trí → thu thập → trình bày tại một điểm điều phối có kiểm thử |
| Chia sẻ cùng instance bộ thu thập giữa hai tuyến độc lập | Tiết kiệm nhầm trạng thái phiên; xe thứ nhất nhận kiện làm xe thứ hai mất kiện hoặc cùng cộng điểm vào một nguồn | Chỉ chia sẻ định nghĩa bất biến; tạo `ParcelCollection` mới cho mỗi tuyến. Nếu thật sự tranh kiện chung, thiết kế một kho thế giới chung và quyền xác nhận riêng |
| Khẳng định composition chắc chắn nhanh hơn vì ít nhánh kế thừa | Tra cứu gián tiếp và bố trí object cũng có chi phí; số lớp không đủ dự đoán frame time | Đo đường nóng với cảnh và runtime đại diện; chọn mức phân rã đáp ứng ranh giới trước, tối ưu theo bằng chứng sau |
| Gắn hoặc tháo component ngay trong lúc một lệnh đang duyệt chúng | Không rõ lệnh hiện tại nhìn thấy phiên bản cấu trúc nào; có thể gọi thành phần đã đóng | Cố định cấu trúc sau dựng như mẫu, hoặc hoãn thay đổi đến ranh giới đã định nghĩa và kiểm thử việc thêm, tháo, đóng cùng lúc |

## Bài thực hành

### Bài 1. Chọn quan hệ và nêu hợp đồng

Một game có bốn đối tượng: xe thường thu thư, xe bước dài thu thư, biển tĩnh phát thông báo và xe chạy kịch bản không thu thư. Nhóm đề xuất cho tất cả kế thừa `CollectingPlayerCart`, rồi tắt từng khả năng bằng cờ.

Hãy lập bảng cho bốn đối tượng với các cột: danh tính/vòng đời, di chuyển, thu thập, điều khiển và trình bày. Chỉ ra ít nhất hai hành vi mà tên lớp cha đề xuất hứa nhưng một số đối tượng không có. Đề xuất một điểm lắp ráp và một hợp đồng mà nơi gọi có thể dùng chung mà không cần hỏi tên lớp.

### Bài 2. Đọc chính xác hai tuyến độc lập

Dùng đúng luật của sản phẩm mẫu, tạo hai xe mới: xe `N` stride `1`, xe `L` stride `2`. Cả hai lần lượt nhận `+1, +1, -1, +1, 0`. Mỗi tuyến có A tại `1` trị giá `2`, B tại `3` trị giá `3`.

Viết bảng vị trí, điểm và danh sách kiện còn lại sau mỗi lệnh. Nêu vì sao N không nhận thêm điểm khi quay lại ô `1`. Sau đó cho biết tại sao không thể dùng hai bản kết quả này để kết luận một hệ thống tranh kiện chung giữa hai người đã đúng.

### Bài 3. Tách sự cố trình bày khỏi hành động mới

Giả sử ở một adapter thật, `show(frame)` báo lỗi ở lệnh đầu tiên xe thường đến ô `1`. Các phần luật giữ nguyên như mẫu; adapter có thể được sửa hoặc thay ngoài một lệnh, nhưng không có API thay component trực tiếp trong phiên này.

Hãy ghi snapshot luật ngay sau lệnh đó, `ok`, `presentationError` và sự kiện cần được giữ để trình bày lại. Đánh giá cách “gọi lại `act({dx: 1})` để thử phát thông báo” bằng vị trí và điểm sau lời gọi thứ hai. Đề xuất đầu vào cho một thao tác trình bày lại không gửi thêm lệnh di chuyển.

### Bài 4. Kiểm tra quyền sở hữu tại điểm lắp ráp

Trong một lần chạy mới, dùng đúng các class và định nghĩa A/B của sản phẩm mẫu. Tạo các object theo thứ tự dưới đây; các bước cố ý gây lỗi được bọc `try/catch` để vẫn thực hiện bước tiếp theo:

1. Tạo `m = new LineMotor(1)`, `ca = new ParcelCollection(parcels)`, `da = new TextDisplay()`, rồi lắp xe `A` bằng ba instance đó.
2. Tạo mới `cb` và `db` thuộc hai class tương ứng. Thử lắp xe `B` với `motor: m`, `collection: cb`, `display: db`.
3. Lắp xe `C` với một `LineMotor(2)` mới và chính `cb`, `db` ở bước 2.
4. Gửi cho A một lệnh `{dx:1}`, rồi gửi cho C một lệnh `{dx:1}`.
5. Gọi `A.dispose()` hai lần. Sau đó thử lắp `D` với `motor: m` và hai instance collection/display hoàn toàn mới.
6. Gửi `{dx:0}` cho A sau khi đóng.

Lập bảng kết quả từng bước: thành công hay lỗi, vị trí/điểm của A và C khi đã có, và instance nào đã có chủ sở hữu. Giải thích vì sao lỗi dựng B không làm `cb`, `db` bị nhận nhầm, nhưng đóng A cũng không làm `m` trở thành component mới. Nêu cách tạo một phiên chơi lại an toàn, cùng một dữ liệu được phép chia sẻ và một dữ liệu không được chia sẻ giữa hai tuyến.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Một phương án phân rã:

| Đối tượng | Vòng đời | Di chuyển | Thu thập | Nguồn lệnh | Trình bày |
| --- | --- | --- | --- | --- | --- |
| Xe thường thu thư | Instance của xe | Stride 1 | Có | Người chơi | Xe và điểm |
| Xe bước dài thu thư | Instance của xe | Stride 2 | Có | Người chơi | Xe và điểm |
| Biển tĩnh | Instance của biển | Không | Không | Sự kiện hiển thị riêng | Thông báo |
| Xe kịch bản không thu | Instance của xe | Theo hợp đồng được chốt | Không | Kịch bản | Xe |

Lớp cha `CollectingPlayerCart` ngụ ý cả thu thập và điều khiển người chơi, trong khi biển không có hai khả năng đó và xe kịch bản không dùng nguồn lệnh người chơi. Bộ dựng từng archetype có thể lắp các mảnh phù hợp; không buộc biển nhận hợp đồng di chuyển của xe. Hợp đồng chung rất nhỏ có thể là `dispose()` không cấp phần thưởng và gọi lặp không phá trạng thái. Hợp đồng nhận lệnh di chuyển chỉ áp cho những thực thể thực sự hỗ trợ nó, không phải mọi đối tượng trong scene.

**Bài 2.** Kết quả N:

| Lệnh | Vị trí | Điểm | Còn lại |
| --- | --- | --- | --- |
| `+1` | 1 | 2 | B |
| `+1` | 2 | 2 | B |
| `-1` | 1 | 2 | B |
| `+1` | 2 | 2 | B |
| `0` | 2 | 2 | B |

Kết quả L:

| Lệnh | Vị trí | Điểm | Còn lại |
| --- | --- | --- | --- |
| `+1` | 2 | 0 | A, B |
| `+1` | 4 | 0 | A, B |
| `-1` | 2 | 0 | A, B |
| `+1` | 4 | 0 | A, B |
| `0` | 4 | 0 | A, B |

A đã bị xóa khỏi `remaining` của N ở lệnh đầu, nên quay lại không có lần xác nhận mới. L chỉ dừng ở ô chẵn. Hai `ParcelCollection` riêng không đối soát quyền nhận chung; muốn kiểm tra tranh chấp cần một kho kiện có thẩm quyền chung, thứ tự xử lý và điều kiện chỉ một xe được chấp nhận.

**Bài 3.** Snapshot là `x=1`, điểm `2`, đã nhận `[A]`, còn `[B]`, `active=true`. Lệnh đã được chấp nhận nên `ok=true`; `presentationError` chứa thông báo lỗi của adapter. Frame giữ `MOVED 0→1` và `COLLECTED A, points=2`. Gọi `act({dx:1})` lần nữa là lệnh mới: xe đến `2`, điểm vẫn `2`; nó không phải cách phát lại thông báo ở ô `1`. Một hàm trình bày lại cần nhận chính frame đã xác nhận hoặc mã frame kèm kho snapshot, không nhận `dx` và không được gọi luật thu thập. Nếu adapter phát lại nhiều lần, đó là chính sách chống lặp hiển thị riêng, không được thay đổi điểm nguồn.

**Bài 4.** Kết quả theo thứ tự đã cho:

| Bước | Kết quả | Trạng thái A | Trạng thái C | Giải thích quyền sở hữu |
| --- | --- | --- | --- | --- |
| 1 | Dựng A thành công | `x=0`, điểm `0`, còn A/B, hoạt động | Chưa có | `m`, `ca`, `da` được nhận vào A |
| 2 | B ném `component already owned`, không có xe B | Không đổi | Chưa có | Phát hiện `m` đã có chủ trước vòng `adopted.add`; `cb`, `db` vẫn chưa được nhận |
| 3 | Dựng C thành công | Không đổi | `x=0`, điểm `0`, còn A/B, hoạt động | Motor mới, `cb`, `db` được nhận vào C; không dùng chung state với A |
| 4 | Hai lệnh đều có `ok=true` | `x=1`, điểm `2`, đã nhận A, còn B | `x=2`, điểm `0`, còn A/B | A dừng tại kiện A; C đi qua ô 1 nhưng luật chỉ thu ở ô dừng |
| 5 | Đóng A trả `true`, rồi `false`; dựng D ném `component already owned` | `x=1`, điểm `2`, không hoạt động | Không đổi, vẫn hoạt động | Chính sách của mẫu là một owner trong toàn đời component; `dispose()` không xóa dấu đã nhận của `m` |
| 6 | A trả `ok=false`, `reason=DISPOSED` | Không đổi cả vị trí, điểm và danh sách kiện | Không đổi | Cổng vòng đời chặn lệnh trước khi gọi motor, thu thập hoặc hiển thị |

Constructor kiểm tra **toàn bộ** tập component trước khi thêm bất kỳ phần nào vào `adopted`. Vì vậy việc B thất bại không nhận dở `cb`/`db`; C dùng được chúng. Ngược lại, `adopted` giữ một chính sách quyền sở hữu theo vòng đời chứ không mô tả “đang chạy” hay “bộ nhớ đã giải phóng”, nên không được xóa dấu đó chỉ để ép dựng D.

Chơi lại bằng bộ dựng tạo motor, collection và display mới; có thể chia sẻ mảng định nghĩa kiện bất biến nhưng không chia sẻ điểm, `Map` kiện còn lại hoặc tập kiện đã nhận của phiên cũ. Nếu muốn hỗ trợ chuyển owner hoặc pooling thật, phải thiết kế thêm giao thức thu hồi/reset và kiểm tra nó; chương trình hiện tại không cung cấp giao thức ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao việc một lớp con có đủ tên phương thức của lớp cha chưa chứng minh nó thay thế được lớp cha?
2. `LineMotor` được khai báo bằng `class`; điều gì khiến nó là một thành phần trong kiến trúc của mẫu thay vì chứng cứ xe được thiết kế bằng cây kế thừa?
3. Nếu xe chỉ khác stride từ 1 sang 2 nhưng giữ cùng hợp đồng lệnh và biên, khi nào dữ liệu cấu hình đơn giản hơn tạo một lớp xe mới?
4. Vì sao một object chứa ba component chưa đủ để gọi nó là ECS hoặc khẳng định dữ liệu đã được xử lý theo batch?
5. Nếu chỉ đổi thứ tự thêm component trong editor mà kiện bị nhận muộn một lệnh, thiết kế còn thiếu hợp đồng nào và nên đặt nó ở đâu?
6. Sau khi `show(frame)` lỗi, vì sao không hoàn tác điểm hoặc gửi lại `act()` để sửa thông báo? Thao tác nào nên được thử lại?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nơi gọi còn dựa vào miền đầu vào, kết quả, quyền thay đổi state và tác dụng phụ. Lớp con tự thêm tiền điều kiện hoặc từ chối một hành vi vốn được hứa có thể phá nơi gọi dù chữ ký phương thức giống nhau; cần kiểm tra hợp đồng hành vi, không chỉ cú pháp.
2. Xe sở hữu một instance motor và ủy quyền kiểm tra/chốt vị trí qua API của nó. Đó là quan hệ lắp ráp “có một”; `class` chỉ là cơ chế viết object. Kế thừa sẽ là một quan hệ kiểu khác, chẳng hạn `SpecialMotor extends LineMotor`, và vẫn có thể được dùng bên trong composition.
3. Khi khác biệt chỉ là một giá trị hợp lệ mà thuật toán đã hỗ trợ, bộ dựng có thể truyền stride và chạy cùng bộ kiểm thử hợp đồng. Tạo lớp chỉ đổi hằng số làm tăng số kiểu mà không thêm khả năng thay thế có ích. Nếu cách di chuyển khác bản chất hoặc không còn giữ `plan/commit`, phải xem lại API, không nhét mọi khác biệt vào một con số.
4. Mẫu chỉ chia trách nhiệm trong từng object và gọi chúng theo thứ tự. ECS còn đòi hỏi quyết định về danh tính, dữ liệu thành phần và hệ thống xử lý tập thực thể; còn batch hoặc bố trí bộ nhớ phải được chứng minh bởi cách lưu/cập nhật thực tế, không suy từ tên component.
5. Thiếu hợp đồng thời gian của một hành động: vị trí được chốt khi nào, bộ thu thập nhìn state trước hay sau. Đặt thứ tự ở điểm điều phối như `Cart.act`, giữ một nguồn vị trí và kiểm tra dấu vết đến ô kiện trong cùng lệnh; đừng để thứ tự thao tác editor trở thành luật ngầm.
6. Luật đã xác nhận di chuyển và nhận kiện; lỗi chỉ thuộc đầu ra. Hoàn tác điểm sẽ để thông báo quyết định luật, còn `act()` là một hành động mới có thể đưa xe tới ô khác. Chỉ thử trình bày lại frame đã xác nhận qua adapter đã sửa, với chính sách chống phát lặp của đầu ra nếu cần, không gọi lại phép chuyển luật.

</details>

## Checklist nghiệm thu quan hệ kiểu và thành phần

- [ ] Mỗi quan hệ kế thừa được giải thích bằng hợp đồng nơi gọi có thể dựa vào, không chỉ bằng một hàm cần dùng lại.
- [ ] Các lớp con giữ miền đầu vào, kết quả và tác dụng phụ đã hứa hoặc công bố rõ cấu hình làm thay đổi kết quả.
- [ ] Stride, màu hoặc giá trị kiện được xem xét như cấu hình trước khi tạo thêm lớp chỉ đổi dữ liệu.
- [ ] Mỗi trường vị trí, điểm và tập kiện có đúng một nguồn có quyền ghi; đầu ra không tự cấp điểm.
- [ ] Bộ dựng từ chối tập component sai kiểu hoặc đã có owner trước khi làm đối tượng hoạt động.
- [ ] Đường đi một lệnh ghi rõ kiểm tra → chốt di chuyển → thu thập → tạo frame → trình bày.
- [ ] Kiểm tra biên và lệnh sai cho thấy không đổi state luật hoặc gọi thu thập ngoài ý muốn.
- [ ] Hai tuyến độc lập chia sẻ được định nghĩa bất biến nhưng không chia sẻ collection, điểm hoặc danh sách đã nhận.
- [ ] Đã kiểm tra chờ/quay lại không cấp lại kiện, đồng thời không tự coi hai tuyến riêng là thế giới tranh kiện chung.
- [ ] Đóng đối tượng gọi lặp an toàn, chặn lệnh tiếp theo; phiên chơi lại được tạo bằng state/component mới theo hợp đồng của mẫu.
- [ ] Lỗi hiển thị và phát lại frame không gửi lại lệnh luật; bằng chứng Node được tách khỏi nghiệm thu engine native hoặc đo hiệu năng.

## Ghi nhớ khi chọn một ranh giới mới

Kế thừa có giá trị khi nơi gọi được dựa vào một hợp đồng loại ổn định. Thành phần có giá trị khi các khả năng cần kết hợp và thay đổi độc lập, với quyền sở hữu cùng thứ tự tương tác rõ ràng. Hai cách có thể phối hợp trong cùng một đối tượng; không cách nào thay cho việc viết luật và kiểm tra hành vi.

Trước khi mở thêm một lớp hoặc component, hãy trả lời: sự khác biệt này là kiểu, cấu hình, trạng thái tạm thời hay một khả năng độc lập? Ai giữ dữ liệu chuẩn? Điều gì xảy ra khi tắt, hủy hoặc đổi phiên? Một bảng dấu vết của vài lệnh thường làm lộ câu trả lời tốt hơn một sơ đồ lớp lớn chỉ có tên.

## Tài liệu tham khảo

- [Microsoft Learn — Inheritance in C#](https://learn.microsoft.com/en-us/dotnet/csharp/fundamentals/object-oriented/inheritance): tra cơ chế lớp cha, lớp con, chuyên biệt hóa và giới hạn kế thừa lớp của C#; các quyết định kiến trúc trong bài là phân tích riêng của nguyên mẫu.
- [Robert Nystrom — Component, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/component.markdown): nguồn của tác giả về tách các miền trách nhiệm của một thực thể; dùng để đọc tiếp các đánh đổi về giao tiếp và lắp ráp thành phần.
- [Unity 6.0 — Introduction to components](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/unity-components/components): đối chiếu vai trò component và Transform trên GameObject; không phải chuẩn bắt buộc cho mô hình object thuần của bài.
- [Epic Games — Components in Unreal Engine](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine): phân biệt Actor Component, Scene Component, Primitive Component và các bước đăng ký/vòng đời khi ghép vào engine.
- [Godot Engine — When and how to avoid using nodes for everything](https://docs.godotengine.org/en/stable/tutorials/best_practices/node_alternatives.html): tham khảo lựa chọn Object, RefCounted hoặc Resource khi không cần mọi khả năng của một Node. Với tài liệu nhánh `stable`, cần đối chiếu đúng bản engine dự án sử dụng.
- [MDN — extends](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Classes/extends): tra cú pháp và cơ chế kế thừa class trong JavaScript khi mở rộng mẫu; không dùng cú pháp này làm tiêu chí duy nhất để phân loại một kiến trúc.
