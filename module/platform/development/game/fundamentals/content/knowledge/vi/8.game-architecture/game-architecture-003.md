# Khái quát mô hình thực thể, thành phần và hệ thống

> **Trọng tâm bài học:** ECS giúp mô tả một đối tượng game bằng danh tính và các tập dữ liệu mà những hệ thống chuyên trách xử lý. **Nguyên tắc cốt lõi:** chọn đối tượng theo dữ liệu cần cho hành vi, rồi công bố rõ quyền ghi và thời điểm thay đổi cấu trúc; đổi tên một class thành “component” chưa tự tạo ra kiến trúc ECS.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thực thể, thành phần, hệ thống, truy vấn và world bằng một tính năng nhặt vật phẩm.
- Thiết kế tập thành phần đủ cho hành vi mà không phụ thuộc vào một cây lớp nhân vật.
- Xác định các tập đọc/ghi và thứ tự thực thi của những hệ thống có quan hệ dữ liệu.
- Giải thích vì sao tạo, hủy hoặc thêm/bớt thành phần cần có thời điểm áp dụng rõ ràng.
- Chạy một mô hình ECS nhỏ, kiểm tra truy vấn, cấp điểm một lần và dữ liệu xuất cho trình bày.

## 1. Ba khái niệm cùng mô tả một thế giới

Một game nhỏ có người đưa thư, kiện hàng, bảng chỉ đường và thiết bị bay trang trí. Nếu tổ chức mọi hành vi quanh class `GameObject`, rất dễ đặt di chuyển, nhặt đồ, hiển thị và âm thanh vào cùng một đối tượng. Cách đó không nhất thiết sai. ECS đưa ra một cách phân ranh giới khác: giữ danh tính riêng, nhóm dữ liệu theo nhu cầu xử lý và để hệ thống chạy trên những đối tượng có đủ dữ liệu.

| Khái niệm | Câu hỏi chính | Ví dụ của bài |
| --- | --- | --- |
| Entity, thực thể | “Đây là đối tượng nào trong world?” | Mã của người đưa thư hoặc một kiện hàng |
| Component, thành phần dữ liệu | “Ta biết những dữ kiện nào về đối tượng này?” | `Position {x}`, `Velocity {vx}`, `Parcel {points}` |
| System, hệ thống | “Phép xử lý nào tác động lên các dữ kiện đó?” | Di chuyển mọi thực thể có `Position` và `Velocity` |
| Query, truy vấn | “Những thực thể nào có đủ điều kiện dữ liệu?” | Giao của tập `Position`, `Collector` và `Score` |
| World | “Những danh tính, dữ liệu và quy tắc tồn tại trong phạm vi nào?” | Một phiên thử giao thư độc lập |

**Entity không phải một túi phương thức.** Ở mô hình tối giản, nó có thể chỉ là một mã để tra dữ liệu. Tọa độ hay điểm không được suy ra từ giá trị của mã. Một mã cũ cũng không được tự coi là hợp lệ chỉ vì biến vẫn giữ chuỗi ký tự đó.

**Component không nhất thiết là một đối tượng hiển thị.** `Position` chỉ là vị trí; nó không bắt buộc có sprite hoặc mesh. Một thực thể có thể tồn tại trong mô phỏng mà không được vẽ, và một thực thể trang trí có thể được vẽ nhưng không tham gia luật nhặt hàng.

**System không phải một thực thể đặc biệt biết mọi thứ.** Hệ thống di chuyển chỉ cần vị trí, vận tốc và bước thời gian. Nó không nên hỏi loại nhân vật là người chơi hay thiết bị bay nếu công thức áp dụng như nhau.

Các ECS thực tế có nhiều biến thể API và lưu trữ. Bài này dùng một mô hình JavaScript tự xây dựng để thấy hợp đồng, không tái hiện đầy đủ Flecs, Unity Entities hoặc Bevy. Không lấy cú pháp mẫu làm API của các thư viện ấy.

### Phân biệt với component trong engine

Một `MonoBehaviour` của Unity hay một thành phần gắn vào Actor có thể chứa cả dữ liệu và callback hành vi riêng. Một scene tree cũng có thể biểu diễn quan hệ cha–con và vòng đời. Những công cụ đó hỗ trợ tổ hợp đối tượng, nhưng không đồng nghĩa toàn bộ dự án đã dùng ECS theo cách tách dữ liệu và xử lý theo truy vấn.

Ngược lại, không cần loại bỏ class để dùng ECS. `World`, bộ lập lịch hoặc adapter hiển thị vẫn có thể là class. Điều cần xem là **dữ liệu gameplay được sở hữu ở đâu và hệ thống chọn đối tượng bằng cách nào**, không phải số lượng từ khóa `class` trong mã.

## 2. Thiết kế thành phần theo dữ liệu cần xử lý

Giả sử luật của nguyên mẫu là: người đưa thư tự đi dọc một ray, đến gần kiện thì nhận điểm và kiện biến mất. Bảng chỉ đường chỉ hiển thị. Một thiết bị bay di chuyển nhưng không có quyền nhặt.

| Thực thể | Thành phần được gắn |
| --- | --- |
| Người đưa thư | `Position`, `Velocity`, `Collector`, `Score`, `Renderable` |
| Kiện thứ nhất | `Position`, `Parcel`, `Renderable` |
| Kiện thứ hai | `Position`, `Parcel`, `Renderable` |
| Thiết bị bay | `Position`, `Velocity`, `Renderable` |
| Bảng chỉ đường | `Position`, `Renderable` |

Ta không cần tạo một lớp `FlyingNonCollectingMovingRenderableObject`. Quyền tham gia được thể hiện trực tiếp qua tập thành phần.

Một phân rã có ích làm rõ đơn vị, miền giá trị và người có quyền đổi dữ liệu:

| Thành phần | Dữ liệu | Hợp đồng của nguyên mẫu |
| --- | --- | --- |
| `Position` | `x` | Đơn vị mét giả định trên ray đóng `[0, 6]` |
| `Velocity` | `vx` | Mét/giây, trị tuyệt đối không quá 20 |
| `Collector` | `radius` | Bán kính nhặt trong `[0, 6]` |
| `Score` | `total` | Số nguyên an toàn, không âm |
| `Parcel` | `points` | Số nguyên an toàn, dương |
| `Renderable` | `label` | Nhãn hiển thị không rỗng |

Không phải thuộc tính nào cũng phải là một component riêng. Tách `PositionX`, `PositionY`, `PositionZ` chỉ vì có ba số có thể làm truy vấn rối mà không mang lại lợi ích. Ngược lại, đặt `position`, `velocity`, `score`, `audio`, `quest` vào một `Everything` khiến mọi hệ thống phụ thuộc một cấu trúc quá rộng.

Hãy thử hỏi: hai nhóm dữ liệu có cùng cách truy cập, cùng vòng đời và cùng quyền cập nhật không? Nếu thường xuyên được xử lý độc lập, ranh giới riêng có thể hữu ích. Nếu luôn phải nhất quán như một cặp, gộp thành một cấu trúc có hợp đồng rõ có thể dễ bảo vệ hơn.

### Tag, resource và sự kiện

Ba khái niệm gần ECS thường xuất hiện nhưng không thay thế nhau:

- **Tag** biểu thị sự hiện diện của một tính chất, không nhất thiết có payload, chẳng hạn `Frozen`. Truy vấn có thể loại thực thể đang mang tag này. Ví dụ chạy được bên dưới không triển khai tag để giữ phạm vi nhỏ.
- **Resource hoặc singleton theo world** giữ dữ liệu dùng chung như cấu hình ray hay đồng hồ mô phỏng. Không nên sao chép một cấu hình bất biến vào hàng nghìn thực thể nếu chỉ có một nguồn chuẩn. Thuật ngữ và API cụ thể tùy ECS.
- **Sự kiện** ghi một điều đã xảy ra, như `ParcelCollected`. Nó không phải cách tra vị trí hiện tại. Một HUD cần snapshot hiện tại; âm thanh có thể cần sự kiện vừa phát sinh. Nếu chỉ lưu sự kiện mà không có chính sách lịch sử/phát lại, nó không tự trở thành cơ sở dữ liệu trạng thái.

Trong bài, giới hạn ray là hằng cấu hình của mô phỏng; `events` là kết quả của đúng một lần `step`. Không có hàng đợi sự kiện vô hạn và không có giả định rằng renderer phải phát âm thanh mỗi lần nhìn thấy điểm số.

## 3. Truy vấn chọn theo hợp đồng, không chọn theo tên loại

Có thể hình dung mỗi component store là một bảng từ mã thực thể sang dữ liệu. Truy vấn `Position AND Velocity` lấy các mã nằm trong cả hai bảng và còn sống trong world.

| Truy vấn | Người đưa thư | Kiện hàng | Thiết bị bay | Bảng |
| --- | :-: | :-: | :-: | :-: |
| `Position + Velocity` | Có | Không | Có | Không |
| `Position + Parcel` | Không | Có | Không | Không |
| `Position + Collector + Score` | Có | Không | Không | Không |
| `Position + Renderable` | Có | Có | Có | Có |

Một thực thể không có `Velocity` không phải “dữ liệu lỗi” đối với cả world. Nó chỉ không thuộc truy vấn di chuyển. Nhưng nếu đặc tả của một người đưa thư bắt buộc có `Score` mà bước tạo quên gắn, hệ thống nhặt có thể bỏ qua nó một cách hoàn toàn hợp lệ về truy vấn nhưng sai ý định gameplay. Vì vậy cần cả kiểm tra cấu hình mẫu lẫn kiểm tra logic hệ thống.

**Thiếu component khác với giá trị bằng không.** Vận tốc bằng 0 vẫn có thể là một phần tử của truy vấn; nó đang đứng yên trong mô hình chuyển động. Bỏ `Velocity` có thể diễn đạt rằng thực thể không còn tham gia hệ thống đó. Hai cách có chi phí và ý nghĩa khác nhau.

### Tập đọc/ghi và thứ tự hệ thống

| Hệ thống | Đọc | Ghi | Điều kiện/thứ tự |
| --- | --- | --- | --- |
| Movement | `Velocity`, `Position`, `dt` | Giá trị `Position` | Chạy trước kiểm tra nhặt |
| Collection detection | `Position`, `Collector`, `Score`, `Parcel` | Hàng lệnh thu nhận | Dùng vị trí sau di chuyển |
| Commit collection | Danh tính và dữ liệu còn hợp lệ | `Score`, hủy thực thể kiện | Áp dụng sau vòng phát hiện |
| Presentation extraction | `Position`, `Renderable`, `Score` | Bản sao snapshot | Chạy sau commit |

Thứ tự là một phần của luật. Nếu kiểm tra nhặt trước di chuyển, kiện ở x=2 có thể được nhận chậm một bước. Nếu snapshot được lấy trước commit, màn hình có thể còn vẽ kiện dù điểm đã được dùng ở hệ thống khác.

Sơ đồ của nguyên mẫu:

```mermaid
flowchart TD
    A["Kiểm tra dt và bắt đầu bước"] --> B["Query Position + Velocity"]
    B --> C["Cập nhật vị trí trên ray"]
    C --> D["Query người nhặt và kiện"]
    D --> E["Xếp lệnh thu nhận và giữ chỗ kiện"]
    E --> F["Áp dụng lệnh tại ranh giới cấu trúc"]
    F --> G["Cộng điểm và hủy kiện còn hợp lệ"]
    G --> H["Tạo snapshot và sự kiện của bước"]
    H --> I["Adapter hiển thị hoặc âm thanh đọc kết quả"]
```

Hai hệ thống chỉ đọc dữ liệu có thể có cơ hội chạy song song trong một framework phù hợp. Nhưng “được viết thành hai hàm” chưa chứng minh chúng chạy song song an toàn. Cần xem quyền truy cập, phụ thuộc, tác dụng phụ ngoài world và khả năng của scheduler. Ví dụ của bài cố ý chạy tuần tự.

## 4. Thay đổi cấu trúc và danh tính cần có thời điểm

**Thay đổi giá trị** như `Position.x = 2` khác **thay đổi cấu trúc** như thêm `Velocity`, gỡ `Collector`, tạo hoặc hủy một thực thể. Cách phân loại chi tiết có thể khác ở từng thư viện, nhưng ranh giới này giúp đặt câu hỏi đúng: một truy vấn đang duyệt có còn hợp lệ sau thao tác vừa rồi không?

Xóa một kiện ngay trong vòng lặp có thể làm thay đổi tập đang duyệt. Trong triển khai dựa trên archetype, thêm/bớt component còn có thể chuyển dữ liệu giữa nhóm lưu trữ. Không nên giữ một tham chiếu vào dữ liệu rồi giả định nó luôn trỏ tới cùng một vị trí sau mọi thay đổi.

Một cách tổ chức thường gặp là **ghi lệnh trong lúc xử lý, áp dụng ở điểm đã định**. Lệnh là ý định thay đổi, chưa phải bằng chứng thay đổi đã hoàn tất. Hệ thống phía sau chỉ được dựa vào component mới sau ranh giới mà scheduler quy định. Khi dùng thư viện thật, phải đọc chính xác hợp đồng command buffer của phiên bản đó; không suy từ mẫu JavaScript sang Bevy hay Unity Entities.

Trong nguyên mẫu:

1. Hệ thống phát hiện ghi `{collector, parcel}` vào queue.
2. Một `Set` tạm giữ các kiện đã được chọn trong bước để tránh hai người cùng nhận.
3. Commit kiểm tra lại thực thể, component, khoảng cách và khả năng cộng điểm.
4. Chỉ khi hợp lệ mới cập nhật điểm, hủy kiện và tạo sự kiện xác nhận.

Đây là chính sách thu nhận cụ thể của bài, không phải scheduler ECS tổng quát. Nếu game cho phép hai người chia thưởng, cần một luật khác chứ không sửa ngẫu nhiên thứ tự vòng lặp.

### Phạm vi của mã thực thể

Mã thực thể trong ví dụ có tiền tố world và bộ đếm tăng, không tái sử dụng trong vòng đời world. Nó ngăn một chuỗi cũ vô tình trỏ tới thực thể mới trong mô hình nhỏ này. ECS có tái sử dụng slot thường cần cơ chế thế hệ/version để phân biệt danh tính cũ và mới.

Không dùng mã runtime này làm mã người dùng, ID mạng hoặc khóa lưu game lâu dài. Những vai trò đó cần hợp đồng ánh xạ riêng. Hai tiến trình khác nhau vẫn có thể tạo ra các chuỗi giống nhau; ví dụ không tuyên bố định danh toàn cầu.

## 5. Ví dụ hoàn chỉnh: ray giao thư bằng ECS nhỏ

### Luật và phạm vi

Đây là tình huống tự xây dựng để học kiến trúc, không phải benchmark hoặc kết quả thử người chơi.

- Ray từ x=0 đến x=6; vị trí được chặn vào hai đầu ray.
- Người đưa thư bắt đầu x=0, đi sang phải 1 mét/giây, bán kính nhặt 0,05 m.
- Hai kiện đứng ở x=2 và x=4, lần lượt cho 3 và 5 điểm.
- Thiết bị bay bắt đầu x=5, vận tốc -1 m/giây, không có `Collector`.
- Bảng đứng ở x=6, không có `Velocity`.
- Mỗi bước dùng `dt` hữu hạn trong `[0, 1]`; `dt=0` không di chuyển nhưng vẫn kiểm tra nhặt tại chỗ.
- Chỉ kiểm tra khoảng cách tại **cuối bước**, không phát hiện vật đi xuyên vùng giữa hai đầu bước. Tốc độ cao hoặc `dt` lớn trong một game thật cần một phép kiểm tra quét phù hợp.
- Một thực thể mang cả vai người nhặt và kiện không được tự nhặt chính nó. Thiết kế đối tượng của nguyên mẫu không dùng tổ hợp đó, nhưng phép kiểm tra vẫn giữ hàng rào danh tính.
- Hai người cùng với tới một kiện: người được tạo trước trong world nhận trước. Đây là quy tắc giải quyết tranh chấp được công bố cho bài, không phải khẳng định công bằng cho game nhiều người.

Lưu toàn bộ đoạn sau thành `ecs-ray.mjs` ở thư mục thực hành riêng và chạy `node ecs-ray.mjs`. Bài chỉ dùng thư viện tích hợp của Node và không cần cài package. Phần hướng dẫn này không yêu cầu sửa cấu hình dự án học liệu.

```javascript
import assert from "node:assert/strict";

const MIN_X = 0;
const MAX_X = 6;
const TYPES = ["Position", "Velocity", "Collector", "Score", "Parcel", "Renderable"];
const plain = x => x !== null && typeof x === "object" &&
  Object.getPrototypeOf(x) === Object.prototype;
const exact = (x, keys) => plain(x) &&
  Object.keys(x).length === keys.length && keys.every(k => Object.hasOwn(x, k));
const finite = x => typeof x === "number" && Number.isFinite(x);

function valid(type, x) {
  switch (type) {
    case "Position":
      return exact(x, ["x"]) && finite(x.x) && x.x >= MIN_X && x.x <= MAX_X;
    case "Velocity":
      return exact(x, ["vx"]) && finite(x.vx) && Math.abs(x.vx) <= 20;
    case "Collector":
      return exact(x, ["radius"]) && finite(x.radius) &&
        x.radius >= 0 && x.radius <= MAX_X;
    case "Score":
      return exact(x, ["total"]) && Number.isSafeInteger(x.total) && x.total >= 0;
    case "Parcel":
      return exact(x, ["points"]) && Number.isSafeInteger(x.points) && x.points > 0;
    case "Renderable":
      return exact(x, ["label"]) && typeof x.label === "string" &&
        x.label.trim().length > 0;
    default:
      return false;
  }
}

class World {
  static serial = 0;
  #prefix = `w${++World.serial}`;
  #next = 1;
  #alive = new Set();
  #stores = new Map(TYPES.map(t => [t, new Map()]));
  #updating = false;
  #commands = [];

  #store(type) {
    const store = this.#stores.get(type);
    if (!store) throw new TypeError(`Unknown component: ${type}`);
    return store;
  }

  create(components) {
    if (this.#updating) throw new Error("Creation is outside-step only in this demo");
    if (!plain(components)) throw new TypeError("Expected a component record");
    const entries = Object.entries(components);
    for (const [type, data] of entries) {
      this.#store(type);
      if (!valid(type, data)) throw new TypeError(`Invalid ${type}`);
    }
    const id = `${this.#prefix}:e${this.#next++}`;
    this.#alive.add(id);
    for (const [type, data] of entries) this.#store(type).set(id, structuredClone(data));
    return id;
  }

  alive(id) { return this.#alive.has(id); }
  has(id, type) { return this.alive(id) && this.#store(type).has(id); }

  read(id, type) {
    const data = this.#store(type).get(id);
    return this.alive(id) && data !== undefined ? structuredClone(data) : undefined;
  }

  write(id, type, data) {
    const store = this.#store(type);
    if (!this.alive(id) || !store.has(id)) return false;
    if (!valid(type, data)) throw new TypeError(`Invalid ${type}`);
    store.set(id, structuredClone(data));
    return true;
  }

  query(...types) {
    const stores = types.map(t => this.#store(t));
    return [...this.#alive].filter(id => stores.every(s => s.has(id)));
  }

  destroy(id) {
    if (this.#updating) throw new Error("Use a deferred domain command during step");
    return this.#destroyNow(id);
  }

  #destroyNow(id) {
    if (!this.#alive.delete(id)) return false;
    for (const store of this.#stores.values()) store.delete(id);
    return true;
  }

  deferCollect(collector, parcel) {
    if (!this.#updating) throw new Error("Collect commands belong to a step");
    this.#commands.push({collector, parcel});
  }

  #flushCollections() {
    const events = [];
    for (const {collector, parcel} of this.#commands) {
      if (collector === parcel) continue;
      if (!this.has(collector, "Position") || !this.has(collector, "Collector") ||
          !this.has(collector, "Score") || !this.has(parcel, "Position") ||
          !this.has(parcel, "Parcel")) continue;
      const p = this.read(collector, "Position");
      const c = this.read(collector, "Collector");
      const target = this.read(parcel, "Position");
      if (Math.abs(p.x - target.x) > c.radius) continue;
      const reward = this.read(parcel, "Parcel").points;
      const total = this.read(collector, "Score").total + reward;
      if (!Number.isSafeInteger(total)) {
        events.push(Object.freeze({type: "CollectionRejected", collector, parcel,
          reason: "SCORE_OVERFLOW"}));
        continue;
      }
      this.write(collector, "Score", {total});
      this.#destroyNow(parcel);
      events.push(Object.freeze({type: "ParcelCollected", collector, parcel,
        points: reward, total}));
    }
    return events;
  }

  step(dt) {
    if (this.#updating) throw new Error("Nested step is forbidden");
    if (!finite(dt) || dt < 0 || dt > 1) throw new RangeError("dt must be in [0, 1]");
    this.#updating = true;
    this.#commands = [];
    try {
      movementSystem(this, dt);
      collectionSystem(this);
      const events = this.#flushCollections();
      return {events, snapshot: presentationSystem(this)};
    } finally {
      this.#commands = [];
      this.#updating = false;
    }
  }
}

function movementSystem(world, dt) {
  for (const id of world.query("Position", "Velocity")) {
    const p = world.read(id, "Position");
    const v = world.read(id, "Velocity");
    world.write(id, "Position", {x: Math.max(MIN_X, Math.min(MAX_X, p.x + v.vx * dt))});
  }
}

function collectionSystem(world) {
  const parcels = world.query("Position", "Parcel");
  const claimed = new Set();
  for (const id of world.query("Position", "Collector", "Score")) {
    const p = world.read(id, "Position");
    const c = world.read(id, "Collector");
    for (const item of parcels) {
      if (item === id || claimed.has(item)) continue;
      const target = world.read(item, "Position");
      if (Math.abs(p.x - target.x) <= c.radius) {
        claimed.add(item);
        world.deferCollect(id, item);
      }
    }
  }
}

function presentationSystem(world) {
  return world.query("Position", "Renderable").map(id => ({
    id,
    label: world.read(id, "Renderable").label,
    x: world.read(id, "Position").x,
    score: world.read(id, "Score")?.total ?? null
  }));
}

function makeDemo() {
  const world = new World();
  const courier = world.create({Position: {x: 0}, Velocity: {vx: 1},
    Collector: {radius: 0.05}, Score: {total: 0}, Renderable: {label: "Người đưa thư"}});
  const first = world.create({Position: {x: 2}, Parcel: {points: 3},
    Renderable: {label: "Kiện 3 điểm"}});
  const second = world.create({Position: {x: 4}, Parcel: {points: 5},
    Renderable: {label: "Kiện 5 điểm"}});
  const drone = world.create({Position: {x: 5}, Velocity: {vx: -1},
    Renderable: {label: "Thiết bị bay"}});
  const sign = world.create({Position: {x: 6}, Renderable: {label: "Bảng"}});
  return {world, courier, first, second, drone, sign};
}

const demo = makeDemo();
const {world, courier, first, second, drone, sign} = demo;
assert.equal(world.query("Position", "Velocity").length, 2);
assert.equal(world.query("Position", "Parcel").length, 2);
assert.equal(world.query("Position", "Collector", "Score").length, 1);
let oldSnapshot;
for (let tick = 1; tick <= 4; tick++) {
  const result = world.step(1);
  const p = world.read(courier, "Position");
  const s = world.read(courier, "Score");
  console.log(JSON.stringify({tick, x: p.x, score: s.total,
    parcels: world.query("Parcel").length, events: result.events.map(e => e.type)}));
  if (tick === 1) oldSnapshot = result.snapshot;
}
assert.equal(world.read(courier, "Score").total, 8);
assert.equal(world.alive(first), false);
assert.equal(world.read(first, "Parcel"), undefined);
assert.equal(world.alive(second), false);
assert.equal(world.read(drone, "Position").x, 1);
assert.equal(world.read(sign, "Position").x, 6);
assert.equal(oldSnapshot.find(x => x.id === courier).x, 1);
const final = world.step(0);
assert.equal(final.events.length, 0);
assert.equal(world.read(courier, "Score").total, 8);
const copy = world.read(courier, "Score");
copy.total = 999;
assert.equal(world.read(courier, "Score").total, 8);
assert.throws(() => world.step(Number.NaN), RangeError);
assert.equal(world.read(courier, "Position").x, 4);
assert.equal(world.destroy(first), false);
console.log("PASS: truy vấn, vòng đời, snapshot và cấp điểm một lần");
```

Bốn dòng dữ liệu chính phải là:

```text
{"tick":1,"x":1,"score":0,"parcels":2,"events":[]}
{"tick":2,"x":2,"score":3,"parcels":1,"events":["ParcelCollected"]}
{"tick":3,"x":3,"score":3,"parcels":1,"events":[]}
{"tick":4,"x":4,"score":8,"parcels":0,"events":["ParcelCollected"]}
```

Các assertion là kiểm tra tự động của chính mô hình JavaScript. Chúng không chứng minh sprite, âm thanh, vật lý engine hoặc mạng nhiều người đã hoạt động. Mẫu không có renderer đồ họa; `snapshot` là giao diện dữ liệu mà một renderer có thể sử dụng.

### Đọc thiết kế qua đường đi của một kiện

**Thứ nhất, danh tính không quyết định hành vi.** Kiện chỉ tham gia thu nhận vì có `Position` và `Parcel`. Thiết bị bay vẫn được di chuyển vì có `Velocity`, dù không có class chung với người đưa thư.

**Thứ hai, quyền ghi được giữ hẹp.** Movement chỉ viết `Position`. Collection detection không tự tăng điểm hoặc xóa store; nó đề xuất một lệnh. Điểm chỉ đổi tại commit khi kiện còn hợp lệ. Nếu một UI thử ghi thẳng điểm, đó là vi phạm ranh giới ứng dụng chứ không phải tính năng của truy vấn.

**Thứ ba, một bước có điểm quan sát rõ.** Snapshot được tạo sau commit. Kiện vừa thu nhận không còn trong tập vẽ của snapshot mới. Snapshot cũ vẫn là ảnh chụp dữ liệu cũ, không phải tham chiếu sống tới các map.

**Thứ tư, dữ liệu đầu vào có hợp đồng.** Tạo một `Position {x: NaN}` bị từ chối trước khi thêm thực thể. `write` không được âm thầm thêm một component còn thiếu. Mẫu cố ý chưa cung cấp API thêm/bớt component runtime; cần một command buffer tương ứng nếu muốn mở rộng.

**Thứ năm, tranh chấp và tràn điểm được nói rõ.** Giữ chỗ kiện chọn người trước theo thứ tự tạo. Nếu phép cộng vượt miền số nguyên an toàn, commit giữ nguyên kiện/điểm và phát `CollectionRejected`. Trong chính sách hiện tại, người sau không được thử lại kiện đó trong cùng bước; bước kế tiếp có thể xét lại. Game thật có thể chọn chuyển quyền cho người sau, nhưng phải thay chính sách một cách có chủ đích.

### Giới hạn chủ động của mô hình

- Mỗi store là một `Map`, không có archetype/chunk, SIMD, job hay đa luồng.
- `read` trả bản sao, thuận tiện để thấy quyền ghi nhưng có chi phí cấp phát. Không dùng kết quả này để kết luận hiệu năng ECS.
- Truy vấn quét danh sách thực thể còn sống; không có cache kết quả.
- Mã chỉ cố định ba bước hệ thống, không phải hệ plugin cho phép chạy mã bất kỳ.
- `finally` mở lại world sau lỗi nhưng không hoàn tác cả bước đã chạy. Không gọi đó là transaction có rollback. Với hệ thống mở rộng có thể ném lỗi giữa bước, cần quyết định chính sách khôi phục hoặc bỏ world lỗi.
- Kiểm tra nhặt cuối bước có thể bỏ lỡ kiện khi đi nhanh. ECS không tự giải bài toán va chạm liên tục.
- Không có tạo/hủy đám đối tượng GPU hoặc tải asset. Hủy dữ liệu ECS trong mẫu không phải bằng chứng tài nguyên ngoài world đã được giải phóng.

## 6. Lưu trữ, hiệu năng và lý do không nên chuyển tất cả sang ECS

ECS là mô hình tổ chức; một cấu trúc lưu trữ cụ thể là lựa chọn triển khai. Có thể dùng kho theo loại thành phần, sparse set hoặc nhóm theo tập thành phần. Trong một ECS dựa trên **archetype**, thực thể có cùng tập loại component có thể được nhóm lại, giúp lặp qua những trường cần thiết theo lô. Đây không phải cách `Map` trong ví dụ đang hoạt động.

Đừng suy từ “dữ liệu tách khỏi hành vi” ra “chắc chắn nhanh hơn”. Tốc độ còn phụ thuộc số phần tử, kiểu truy cập, cache, chi phí truy vấn, tần suất thay đổi cấu trúc, cấp phát, nền tảng và công cụ. Một benchmark cần cùng hành vi, cùng dữ liệu và cùng điều kiện đo. Bài này không đưa ra con số so sánh hiệu năng.

Tương tự, chia component rất nhỏ chưa tự làm hệ thống dễ bảo trì. Nếu một hành vi phải nối qua mười hệ thống với nhiều cờ ngầm, đội ngũ có thể mất khả năng truy vết. Hãy giữ sơ đồ quyền ghi, truy vấn và ranh giới áp dụng lệnh đủ đơn giản để giải thích một kết quả.

Một hướng áp dụng từng phần có thể là:

1. Giữ UI/menu và vòng đời scene theo công cụ hiện có.
2. Chọn một nhóm đối tượng có nhiều biến thể dữ liệu nhưng hành vi xử lý lặp lại.
3. Viết hợp đồng dữ liệu và các phép kiểm tra trước.
4. Tạo adapter từ nguồn authoring vào world; ghi rõ danh tính nào dùng để ánh xạ.
5. Đo hoặc đánh giá chi phí bảo trì trên một lát cắt thực, không đổi cả dự án bằng niềm tin.

Nếu nguyên mẫu chỉ có vài đối tượng và nhóm đang quen scene/component truyền thống, chưa có lý do phải tự viết ECS framework. Lợi ích của bài học vẫn có thể dùng ngay: tách quyền ghi, làm rõ dữ liệu hệ thống cần và kiểm tra thứ tự cập nhật.

## Lỗi thường gặp và cách sửa

| Cách hiểu hoặc cách làm sai | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Entity là một class chứa lại mọi callback cũ | Ranh giới cũ được giữ nguyên dưới tên mới | Viết truy vấn và dữ liệu hệ thống cần trước khi quyết định kiểu đối tượng |
| Có component gắn vào scene nghĩa là đã dùng ECS | Lựa chọn API theo phép ánh xạ không đúng | Đối chiếu cách dữ liệu được lưu và hành vi được chọn/xử lý trong công cụ thực tế |
| `Position` thiếu đồng nghĩa x=0 | Đối tượng không phù hợp bị xử lý như có dữ liệu | Phân biệt sự hiện diện với giá trị; xác minh cấu hình mẫu bắt buộc |
| Hủy thực thể giữa lúc hệ thống khác còn giữ tham chiếu | Truy vấn/tham chiếu có thể hết hiệu lực hoặc đọc đối tượng cũ | Công bố điểm áp dụng thay đổi cấu trúc, kiểm tra danh tính sau hàng đợi |
| Hệ thống nhặt và UI cùng tăng điểm | Có thể cấp hai lần hoặc phụ thuộc nhịp vẽ | Một nơi có quyền quyết định; UI đọc snapshot/sự kiện xác nhận |
| Không cần thứ tự vì các hệ thống đều độc lập | Một hệ thống đọc dữ liệu trước khi hệ thống khác cập nhật | Ghi tập đọc/ghi và quan hệ trước–sau theo luật |
| ECS luôn nhanh và tự song song | Dành công sức tối ưu sai chỗ, che chi phí cấu trúc | Đo trong triển khai thật; không áp kết luận từ sơ đồ hoặc ví dụ `Map` |
| Giữ ID trong save rồi dùng lại ở world mới | Có thể trỏ sai hoặc không tồn tại | Tách ID bền vững khỏi mã runtime và có bước ánh xạ khi nạp |

## Bài thực hành

### Bài 1. Đọc chữ ký thành phần

World có bốn thực thể:

| Mã | Component |
| --- | --- |
| A | `Position`, `Velocity`, `Renderable` |
| B | `Position`, `Collector`, `Score` |
| C | `Position`, `Parcel`, `Renderable` |
| D | `Position`, `Velocity`, `Collector`, `Score`, `Renderable` |

Liệt kê kết quả của ba truy vấn: `Position + Velocity`, `Position + Collector + Score`, `Position + Renderable`. Sau đó B được gắn `Velocity` ở một ranh giới cấu trúc hợp lệ của thư viện đang dùng. Nêu truy vấn nào đổi và truy vấn nào không đổi. Không suy từ việc B không có hình ảnh rằng nó không có dữ liệu vị trí.

### Bài 2. Hai người đến cùng một kiện

Dùng mã chạy được của bài để tạo world mới. Tạo người A trước rồi B; cả hai có `Position {x:2}`, `Collector {radius:0}` và `Score {total:0}`. Tạo kiện tại x=2 với 7 điểm. Cả hai người không có `Velocity` và không cần `Renderable`.

Chạy `step(0)`. Ghi số điểm của A/B, số kiện, số sự kiện nhận thành công và lý do không cấp hai lần. Chạy thêm `step(0)`, đối chiếu lại. Cuối cùng nêu một thay đổi luật nếu muốn người tạo sau cũng có cơ hội công bằng qua nhiều ván; không chỉnh ngẫu nhiên `Score` trong renderer.

### Bài 3. Tách lỗi mô hình khỏi lỗi truy vấn

Một người đưa thư có `Position {x:0}`, `Velocity {vx:4}`, `Collector {radius:0.05}`, `Score {total:0}`. Một kiện 5 điểm ở x=2. Chạy đúng một bước `step(1)`.

Tính vị trí cuối và điểm; giải thích vì sao query vẫn có thể đúng dù kiện không được nhặt. Đề xuất cách thay phép kiểm tra hình học nếu luật yêu cầu “đi qua vùng nhặt cũng được nhận”. Nêu dữ liệu bổ sung và điều kiện để không cấp hai lần, không cần triển khai một engine vật lý.

### Bài 4. Đối soát commit và snapshot khi tràn điểm

Tạo một world mới bằng mã mẫu. Gọi `M = Number.MAX_SAFE_INTEGER`. Tạo A trước B; cả hai ở x=3, bán kính nhặt 0, có `Renderable` lần lượt mang nhãn `"A"` và `"B"`. A có `Score {total:M-2}`, B có `Score {total:10}`. Sau đó tạo kiện P ở x=3, có 3 điểm và nhãn hiển thị `"P"`. Cả ba đều không có `Velocity`.

1. Chạy `step(0)`, giữ lại toàn bộ kết quả dưới tên `firstResult`. Ghi điểm A/B, sự tồn tại của P, loại/lý do sự kiện và giải thích vì sao B không nhận thay A trong cùng bước.
2. Giữa hai bước, gọi `write(A, "Score", {total:M-3})`, rồi chạy `step(0)` lần nữa. Ghi lại các cột trên và các nhãn trong snapshot mới. So với snapshot cũ của `firstResult`: nó phải giữ những giá trị nào?
3. Sửa trường `score` của dòng A trong snapshot cũ thành 0, rồi gọi `write(P, "Parcel", {points:3})` và chạy bước thứ ba với `dt=0`. Nêu giá trị trả về của `write`, số sự kiện thành công mới, điểm A và lý do không thể dùng thao tác đó để phục hồi kiện. Đề xuất ít nhất bốn assertion kiểm tra các ranh giới này. Chỉ thay dữ liệu như đề chỉ định, không đổi luật giữ chỗ hoặc cho renderer quyền sửa world.

<details>
<summary>Đáp án gợi ý cho Bài thực hành 1–4</summary>

**Bài 1.** Truy vấn di chuyển trả A và D; truy vấn người nhặt trả B và D; truy vấn vẽ trả A, C và D. Sau khi B nhận `Velocity`, truy vấn di chuyển có thêm B. Hai truy vấn còn lại giữ nguyên vì chữ ký thành phần mà chúng yêu cầu không đổi. Nếu dùng truy vấn cache trong một thư viện, việc cập nhật kết quả theo thay đổi cấu trúc là trách nhiệm có hợp đồng cụ thể của thư viện; không giả định một mảng snapshot cũ tự thay đổi.

**Bài 2.** A có 7, B có 0; không còn kiện và có một `ParcelCollected`. Hệ thống phát hiện giữ chỗ kiện khi A được xét trước; commit chỉ ghi khi kiện còn sống. Bước thứ hai không có kiện để xét nên không có sự kiện và điểm không tăng. Ví dụ chính sách khác: luân phiên người ưu tiên theo số ván, hoặc chia thưởng theo luật hợp tác. Cần kiểm tra ảnh hưởng trải nghiệm và công bố tie-break, không tự gọi ưu tiên theo thứ tự tạo là công bằng cho mọi người.

Có thể kiểm tra kết quả bằng đoạn bổ sung sau phần định nghĩa `World`:

```javascript
const tie = new World();
const a = tie.create({Position: {x: 2}, Collector: {radius: 0}, Score: {total: 0}});
const b = tie.create({Position: {x: 2}, Collector: {radius: 0}, Score: {total: 0}});
tie.create({Position: {x: 2}, Parcel: {points: 7}});
const collected = tie.step(0);
assert.equal(tie.read(a, "Score").total, 7);
assert.equal(tie.read(b, "Score").total, 0);
assert.equal(tie.query("Parcel").length, 0);
assert.equal(collected.events.filter(e => e.type === "ParcelCollected").length, 1);
assert.equal(tie.step(0).events.length, 0);
```

**Bài 3.** Cuối bước người ở x=4 và vẫn 0 điểm. Tập truy vấn đã chứa đúng người/kiện, nhưng khoảng cách cuối bước là 2 m, lớn hơn 0,05 m. Đây là giới hạn lấy mẫu của phép kiểm tra, không phải hệ quả tất yếu của ECS. Có thể lưu vị trí trước bước, kiểm tra khoảng cách gần nhất từ kiện đến đoạn chuyển động `[x_trước, x_sau]` rồi so bán kính. Nếu có nhiều người cùng đi qua cần quy tắc giải quyết tranh chấp theo thời điểm/ưu tiên được chọn; sau khi đã nhận vẫn phải giữ điều kiện kiện còn hợp lệ và cấp một lần tại commit.


**Bài 4.** Trong JavaScript, M là 9.007.199.254.740.991. Lượt đầu thử cộng 3 vào M−2 nên kết quả là M+1, ngoài miền số nguyên an toàn. Đây là **lệnh bị từ chối tại commit**, không phải sự kiện nhận thành công. Phát hiện đã giữ chỗ P cho A trước khi commit; chính sách của mẫu không xét lại B trong cùng bước.

| Điểm quan sát | Điểm A | Điểm B | P còn sống? | Sự kiện của bước | Nhãn trong snapshot mới |
| --- | ---: | ---: | :-: | --- | --- |
| Sau bước 1 | M−2 | 10 | Có | Một `CollectionRejected`, lý do `SCORE_OVERFLOW` | A, B, P |
| Sau `write` giữa bước và bước 2 | M | 10 | Không | Một `ParcelCollected`, `points=3`, `total=M` | A, B |
| Sau sửa snapshot cũ, `write(P)` và bước 3 | M | 10 | Không | Không có sự kiện mới | A, B |

Phép `write(A)` giữa bước trả `true` và đặt A thành M−3 trước khi chạy bước 2; đó là thiết lập ca kiểm tra, không phải nhiệm vụ của renderer. Snapshot của bước 1 vẫn chứa A với điểm M−2 và dòng P. Khi người thử sửa snapshot cũ, chỉ bản sao dữ liệu ấy đổi; `read(A, "Score").total` vẫn là M. Ghi vào P trả `false` vì danh tính đó không còn sống: `write` không tạo thực thể và không thêm component. Muốn sinh một kiện mới phải đi qua đường tạo được phép với danh tính mới; không tái dùng sự kiện cũ để cấp điểm.

Có thể bổ sung đoạn sau phần định nghĩa `World` để kiểm tra đáp án, không thay các hàm hệ thống:

```javascript
const audit = new World();
const M = Number.MAX_SAFE_INTEGER;
const lead = audit.create({Position: {x: 3}, Collector: {radius: 0},
  Score: {total: M - 2}, Renderable: {label: "A"}});
const next = audit.create({Position: {x: 3}, Collector: {radius: 0},
  Score: {total: 10}, Renderable: {label: "B"}});
const prize = audit.create({Position: {x: 3}, Parcel: {points: 3},
  Renderable: {label: "P"}});
const firstResult = audit.step(0);
assert.equal(firstResult.events.length, 1);
assert.equal(firstResult.events[0].type, "CollectionRejected");
assert.equal(firstResult.events[0].reason, "SCORE_OVERFLOW");
assert.equal(audit.read(lead, "Score").total, M - 2);
assert.equal(audit.read(next, "Score").total, 10);
assert.equal(audit.alive(prize), true);
assert.equal(audit.write(lead, "Score", {total: M - 3}), true);
const secondResult = audit.step(0);
assert.equal(secondResult.events.length, 1);
assert.equal(secondResult.events[0].type, "ParcelCollected");
assert.equal(audit.read(lead, "Score").total, M);
assert.equal(audit.read(next, "Score").total, 10);
assert.equal(audit.alive(prize), false);
assert.deepEqual(secondResult.snapshot.map(row => row.label), ["A", "B"]);
const previousRow = firstResult.snapshot.find(row => row.id === lead);
assert.equal(previousRow.score, M - 2);
assert.equal(firstResult.snapshot.some(row => row.id === prize), true);
previousRow.score = 0;
assert.equal(audit.read(lead, "Score").total, M);
assert.equal(audit.write(prize, "Parcel", {points: 3}), false);
assert.equal(audit.read(prize, "Parcel"), undefined);
assert.equal(audit.step(0).events.length, 0);
assert.equal(audit.read(lead, "Score").total, M);
```

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai thực thể có cùng `Position` vẫn có thể tham gia các hệ thống khác nhau?
2. Khi nào component bằng 0 khác với việc gỡ component?
3. Vì sao một command buffer chưa được áp dụng không phải bằng chứng thực thể đã bị hủy?
4. Vì sao tách thành nhiều hệ thống không tự chứng minh chương trình nhanh hơn hoặc chạy song song an toàn?
5. Vì sao ID runtime còn nằm trong một biến hoặc save file chưa đủ để xác nhận thực thể tương ứng còn hợp lệ?
6. Nếu một UI sửa dữ liệu do `read` hoặc snapshot trả về, world của mẫu có đổi không? Có thể từ đó kết luận mọi API ECS đều trả bản sao không?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra 1–6</summary>

1. Mỗi truy vấn xét cả tập dữ liệu cần thiết; hệ thống di chuyển còn yêu cầu `Velocity`, còn hệ thống nhặt yêu cầu `Collector` và `Score`. Một trường vị trí chung không quyết định toàn bộ hành vi.
2. Giá trị 0 vẫn thỏa sự hiện diện trong truy vấn. Gỡ component đổi chữ ký dữ liệu và có thể đổi tập tham gia; lựa chọn nào đúng phụ thuộc nghĩa gameplay và chi phí triển khai.
3. Nó mới ghi ý định. Trước điểm áp dụng, dữ liệu có thể vẫn tồn tại; đến commit còn phải xử lý các lệnh đến cùng, thực thể đã hủy trước hoặc điều kiện không còn đúng.
4. Cần xem truy cập đọc/ghi, phụ thuộc, dữ liệu ngoài world và cách lưu trữ. Lập lịch và hiệu năng phải được kiểm chứng trong điều kiện thực, không suy từ số lượng hàm.
5. Biến chỉ giữ một giá trị; thực thể có thể đã bị hủy, thuộc world cũ hoặc chưa được ánh xạ khi nạp. Mẫu dùng tiền tố world và mã không tái sử dụng trong cùng world; thư viện dùng slot có thể cần thế hệ/version. Save cần ID bền vững cùng bước ánh xạ, không sao chép giả định runtime.
6. Không trong mẫu này: `read` và snapshot tạo bản sao nên sửa chúng không ghi vào store. Đây là hợp đồng riêng của ví dụ, không phải bảo đảm chung của ECS. Thư viện thật có thể cấp tham chiếu có quyền ghi và thời hạn cụ thể; phải đọc API, làm rõ chủ sở hữu và không giữ tham chiếu qua thay đổi cấu trúc ngoài hợp đồng.

</details>

## Checklist nghiệm thu mô hình ECS

- [ ] Mỗi component trong nguyên mẫu có ý nghĩa, đơn vị và miền dữ liệu hợp lệ được ghi rõ.
- [ ] Truy vấn di chuyển, thu nhận và trình bày đã được đối chiếu với chữ ký thực thể mong muốn.
- [ ] Có ca thử phân biệt thiếu `Velocity` với `Velocity {vx:0}`; không dùng giá trị mặc định để che thiếu dữ liệu.
- [ ] Chủ thể được ghi `Position`, `Score` và quyền hủy kiện đã được chỉ rõ; UI không tự cấp điểm.
- [ ] Thứ tự movement → detection → commit → snapshot được giữ trong mã và kiểm tra bằng dấu vết.
- [ ] Tạo/hủy hoặc thêm/bớt component chỉ diễn ra tại ranh giới được API cho phép; lệnh chưa commit không bị báo như kết quả.
- [ ] Ca hai người cùng với tới một kiện kiểm chứng chỉ một lần cấp thưởng và nêu rõ luật ưu tiên.
- [ ] Ca tràn điểm kiểm chứng cả điểm, kiện và loại sự kiện; không đổi một phần khi từ chối lần thu nhận đó.
- [ ] Ca ID đã hủy và snapshot cũ xác nhận không hồi sinh kiện hoặc sửa ngầm dữ liệu world.
- [ ] Giới hạn kiểm tra cuối bước được ghi rõ; nếu luật yêu cầu quét đường đi thì có ca xuyên vùng để nghiệm thu phép kiểm tra mới.
- [ ] Không gắn kết luận hiệu năng, song song hay giải phóng tài nguyên engine vào kết quả chạy mô hình `Map` này.

## Ghi nhớ

Khi đọc một thiết kế ECS, hãy lần theo bốn câu hỏi: **danh tính thuộc world nào, dữ liệu nào khiến thực thể được chọn, hệ thống nào được ghi, và kết quả có hiệu lực từ thời điểm nào?** Bốn câu hỏi này hữu ích cả khi quyết định cuối cùng là tiếp tục dùng scene/component truyền thống.

## Tài liệu tham khảo

- [Flecs v4.2 — Quickstart](https://www.flecs.dev/flecs/Quickstart.html): tài liệu chính thức để đối chiếu các khái niệm world, entity, component và system; mã JavaScript của bài là mô hình riêng, không phải binding Flecs.
- [Flecs v4.2 — Queries](https://www.flecs.dev/flecs/Queries.html): tra điều kiện truy vấn, chữ ký thành phần và các đánh đổi giữa truy vấn cache/không cache. Không suy cơ chế lưu trữ của Flecs sang `Map` trong bài.
- [Unity Entities 1.4 — Archetypes concepts](https://docs.unity3d.com/Packages/com.unity.entities@1.4/manual/concepts-archetypes.html): tra cách nhóm thực thể theo tập loại thành phần trong một ECS dựa trên archetype; đây là chi tiết triển khai cần phân biệt với định nghĩa khái quát ECS.
- [Bevy ECS 0.19.0 — Commands](https://docs.rs/bevy_ecs/0.19.0/bevy_ecs/system/struct.Commands.html): đối chiếu lệnh thay đổi world được hoãn và thời điểm áp dụng. Dùng đúng tài liệu phiên bản thực tế khi lập lịch hệ thống; mẫu của bài chỉ có hàng lệnh thu nhận chuyên biệt.
