# Đối chiếu đối tượng, thành phần và sự kiện qua GameObject của Unity, Actor của Unreal Engine và Node của Godot

> **Trọng tâm bài học:** đối chiếu đối tượng, thành phần và sự kiện bằng trách nhiệm gameplay, danh tính instance và vòng đời, không bằng một bảng đổi tên lớp. **Nguyên tắc cốt lõi:** giữ một nguồn quyết định luật và chốt kết quả trước thông báo; engine đích được phép có cấu trúc khác miễn là cùng hợp đồng hành vi và quyền sở hữu vẫn được bảo vệ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt thực thể gameplay với đối tượng, thành phần, tài nguyên và mẫu được engine cung cấp.
- Ánh xạ trách nhiệm của một tương tác qua Unity, Unreal Engine và Godot mà không giả định tương đương một-một.
- Đặt quyền cập nhật trạng thái và hợp đồng sự kiện trước khi nối hình ảnh, âm thanh hoặc giao diện.
- Kiểm tra một phép chuyển mô hình bằng trạng thái, dấu vết và vòng đời kết nối thay vì chỉ so cây đối tượng.
- Giải thích vì sao tắt xử lý, ẩn hình, rời cây và hủy đối tượng có thể tạo ra các kết quả khác nhau.

Các ví dụ dùng cách gọi trong Unity 6.0, Unreal Engine 5.6 và Godot 4.5. Đây là các mốc tài liệu để đối chiếu, không phải khẳng định phiên bản mới nhất hay khuyến nghị phải chuyển phiên bản dự án. Tên menu và chi tiết tích hợp có thể khác ở bản khác; nên ghi rõ engine, ngôn ngữ và cách chạy khi làm phòng thử của riêng mình.

Bài tập trung vào một phiên chơi cục bộ, không có mạng hoặc lưu tiến trình. Ví dụ cố ý dùng lệnh gọi thử thay vì va chạm, animation và input: nếu chưa thống nhất được ý nghĩa của một lần nhặt, thêm ba hệ vật lý khác nhau chỉ làm khó nhận ra nguyên nhân sai.

## 1. Giữ câu hỏi thiết kế trước khi đổi tên công cụ

Giả sử một vật phẩm có hình ngôi sao, giá trị 10 điểm và được nhặt khi người chơi tương tác. Cụm “đối tượng ngôi sao” có thể đang chỉ những thứ khác nhau:

| Câu hỏi | Khái niệm cần làm rõ |
| --- | --- |
| Cái gì xuất hiện ở một vị trí trong màn? | Instance trong thế giới hoặc trong cây cảnh |
| Ai quyết định vật phẩm còn được nhặt không? | Nguồn trạng thái của luật |
| Ai nhận thao tác hoặc vùng chạm? | Adapter input/va chạm |
| Ai vẽ ngôi sao? | Thành phần hoặc node hiển thị |
| Dữ liệu 10 điểm được khai báo ở đâu? | Cấu hình hoặc định nghĩa vật phẩm |
| Ai cộng điểm? | Một nơi có thẩm quyền của phiên |
| Ai nghe để chạy hiệu ứng? | Các bên quan sát kết quả |
| Cái gì được tái sử dụng để tạo nhiều bản? | Prefab, Blueprint Class, PackedScene hoặc dạng mẫu khác |

Một người có thể gọi tất cả các dòng trên là “object”. Khi dịch sang engine khác, một từ rộng như vậy không đủ bảo vệ hành vi.

**Thực thể gameplay** là ranh giới do thiết kế của dự án chọn. Nó có thể được hiện thực bởi một GameObject có nhiều component, một Actor có subcomponent, hoặc một cây Node. Ngược lại, không phải mọi đối tượng engine đều là một thực thể có danh tính gameplay riêng: camera phụ, bộ phát âm và node bố cục giao diện có thể chỉ là phần trình bày.

Cũng cần tách **định nghĩa** khỏi **instance**. Hai chiếc đèn cùng dùng một mẫu không có nghĩa hai chiếc đèn phải dùng chung biến `đã_nhặt`. Dùng chung mesh, texture hoặc cấu hình bất biến có thể đúng; dùng chung dữ liệu tiến trình mà không chủ đích thì có thể khiến nhặt chiếc thứ nhất làm chiếc thứ hai biến mất.

Một cách chuẩn bị phép đối chiếu là ghi bốn câu:

1. Luật này giữ dữ liệu gì và dữ liệu sống bao lâu?
2. Ai được gửi yêu cầu, ai được chấp nhận yêu cầu?
3. Kết quả đã chốt được truyền cho những ai?
4. Khi một bên bị ẩn, tắt, tháo hoặc hủy, điều gì còn phải đúng?

Những câu trả lời đó có thể giữ ổn định dù cây đối tượng thay đổi đáng kể.

## 2. Ba mô hình đối tượng có điểm gặp và có ranh giới riêng

### 2.1. Unity: GameObject và các Component

Trong mô hình GameObject của Unity, một GameObject tập hợp các Component. `Transform` biểu diễn quan hệ không gian; các component khác bổ sung khả năng. Script kế thừa `MonoBehaviour` cũng là component, không phải một GameObject mới. Một GameObject có thể có nhiều script component cùng tham gia một tính năng.

Ví dụ của dự án có thể tách thành:

```text
Collectible_A (GameObject)
  Transform
  MeshFilter + MeshRenderer
  Collider
  CollectibleInput (MonoBehaviour)

Session (GameObject)
  Transform
  ScoreLedger (MonoBehaviour)

ScorePanel (GameObject)
  RectTransform
  ScoreView (MonoBehaviour)
  thành phần UI phù hợp với hệ UI được chọn
```

`CollectibleInput` gửi một yêu cầu tới `ScoreLedger`. Mesh không tự quyết định điểm; Collider không phải bằng chứng rằng yêu cầu đã được chấp nhận. Có thể tháo hẳn Renderer mà phép kiểm tra luật vẫn cho cùng kết quả.

Tạo một component script thường không dùng `new` như với lớp C# thông thường: instance gắn với GameObject được tạo qua cơ chế của engine. Trong khi đó, lớp dữ liệu C# thuần có thể được tạo độc lập và đặt phía sau component adapter.

Một child GameObject và một component trên cùng GameObject đều có thể góp vào tính năng, nhưng không cùng vai trò. Child có GameObject/Transform và vòng đời riêng; một component cần được hiểu theo GameObject sở hữu nó. Có thể đối chiếu ranh giới này trong [GameObjects](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/game-objects) và [MonoBehaviour](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour) của Unity 6.0.

### 2.2. Unreal Engine: Actor, ActorComponent và SceneComponent

`Actor` là một ranh giới thường dùng cho thứ được đặt hoặc spawn trong một World/Level. Actor có thể chứa component và logic của lớp Actor. Blueprint Class kế thừa Actor là một cách tác giả hóa lớp đó; instance đặt trong level không phải chính asset lớp.

Các nhánh component cần phân biệt:

| Loại | Ý nghĩa khi chọn cấu trúc |
| --- | --- |
| `ActorComponent` | Khả năng gắn với Actor; không tự có transform |
| `SceneComponent` | Một loại component có transform, có thể tham gia cây gắn kết không gian |
| `PrimitiveComponent` | Nhánh SceneComponent phục vụ biểu diễn hình học và những khả năng như collision/overlap tùy loại |

Khi Actor có root SceneComponent, dữ liệu transform dùng cho Actor đến từ root đó. Vì vậy, không nên suy rằng mỗi ActorComponent là một child GameObject có tọa độ riêng.

Một sơ đồ riêng cho dự án có thể là:

```text
BP_Collectible (Actor)
  Root (SceneComponent)
    ItemMesh (StaticMeshComponent)
    InteractionVolume (BoxComponent)
  CollectibleInput (ActorComponent)

BP_Session (Actor)
  Root (SceneComponent)
  ScoreLedger (ActorComponent)
```

`ScoreLedger` không cần một chỗ đứng trong không gian. Phân loại trên đối chiếu [Components của Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6). Mesh và volume có thể được đặt tương đối qua cây SceneComponent. Ranh giới Actor, ownership và attachment là các quan hệ cần đọc riêng, không dùng chung một từ “cha” để đoán hành vi.

### 2.3. Godot: Node, cây Node và Scene được instance

Godot tổ chức scene bằng cây Node. Node có thể đảm nhiệm logic, âm thanh, UI hoặc không gian tùy lớp; không phải Node nào cũng có vị trí 2D/3D. `Node2D`, `Node3D` và các lớp chuyên biệt mới mang những hợp đồng không gian tương ứng.

Một cây ví dụ:

```text
Session (Node)
  ScoreLedger (Node có script)
  World (Node2D)
    Collectible_A (Area2D)
      Sprite2D
      CollisionShape2D
  UI (CanvasLayer)
    ScoreView (Control có script)
```

Một scene đã lưu có thể là cả level, nhưng cũng có thể chỉ là một vật phẩm hoặc một bảng UI có root và các node con. `PackedScene` là tài nguyên để tạo instance của cây, không phải một node đang hoạt động. Script gắn lên node mở rộng lớp của node đó; không nên mô tả nó như một đống `MonoBehaviour` độc lập có thể gắn đồng thời lên cùng node.

Có thể tạo các node con mang script để ghép khả năng. Tuy nhiên, đây là lựa chọn cấu trúc của dự án, không biến mọi node con thành “component Unity” với cùng tất cả quy tắc. [Nodes and Scenes của Godot 4.5](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/nodes_and_scenes.html) là mốc để tra cấu trúc gốc.

### 2.4. Bảng đối chiếu theo vai trò, không theo dấu bằng

| Nhu cầu của tính năng | Unity, một lựa chọn | Unreal, một lựa chọn | Godot, một lựa chọn |
| --- | --- | --- | --- |
| Ranh giới vật phẩm trong màn | GameObject gốc | Actor | Root của scene instance |
| Một khả năng logic có thể ghép | MonoBehaviour component hoặc lớp thuần phía sau | ActorComponent hoặc lớp dữ liệu phía sau | Node/script riêng hoặc lớp dữ liệu phía sau |
| Nhánh hiển thị có transform | Child GameObject và Renderer | SceneComponent/PrimitiveComponent phù hợp | Node2D/Node3D và node hiển thị |
| Mẫu tạo nhiều vật phẩm | Prefab | Blueprint Class hoặc cấu hình spawn phù hợp | PackedScene |
| Dữ liệu định nghĩa dùng chung | Asset dữ liệu, chẳng hạn ScriptableObject theo thiết kế | Data Asset hoặc dữ liệu tương ứng | Resource |
| Kết quả cho nhiều người nghe | C# event hoặc UnityEvent | Delegate/Event Dispatcher | Signal |

Các cột là những ứng viên để thiết kế, không phải danh sách bắt buộc dùng mọi cơ chế. Chẳng hạn một bộ luật rất nhỏ có thể nằm trong lớp thuần thay vì tạo thêm một node hoặc component chỉ để bọc một con số.

## 3. Phân biệt callback của engine, lệnh và sự kiện của gameplay

### 3.1. Cùng từ “event” nhưng không cùng hợp đồng

Ba nhóm thường bị trộn:

- **Callback của engine:** engine báo một mốc hay tình huống, ví dụ khởi tạo, cập nhật hoặc overlap.
- **Lệnh/yêu cầu:** một bên đề nghị thay đổi, ví dụ `TryCollect("A")`.
- **Sự kiện gameplay đã xác nhận:** luật thông báo kết quả, ví dụ `Collected(A, 10, 10, 1)`.

Callback overlap có thể là đầu vào cho lệnh. Nó không tự mang nghĩa “đã trao điểm”. Khi hai collider trên nhân vật cùng tạo đầu vào, vẫn chỉ có một quyền nhận vật phẩm nếu đó là luật đã chọn.

Sự kiện cũng không thay thế giá trị trả về. Caller cần biết lệnh có được chấp nhận có thể nhận `bool`; UI, âm thanh và thống kê có thể nghe thông báo kết quả. Không nên bắt caller phải chờ UI phát tiếng để biết lệnh thành công.

### 3.2. Các cơ chế thông báo gần nhau ở ý định, khác ở cách quản lý

| Engine | Cách minh họa trong bài | Điều cần ghi rõ |
| --- | --- | --- |
| Unity | C# `event` với `+=`/`-=` | Kết nối ở runtime; giữ handler để tháo; việc tắt component không tự làm biến C# event quên subscriber |
| Unity | UnityEvent | Có thể cấu hình callback qua Inspector; không phải cùng kiểu lưu và cấu hình với C# event |
| Unreal Blueprint | Event Dispatcher với Bind/Unbind/Call | Target là instance phát cụ thể; phải nối đúng chữ ký và đúng instance, không chỉ cùng tên lớp |
| Godot | Signal với `connect`/`disconnect`/`emit` | Kết nối một Callable; chọn có trì hoãn hay không theo hợp đồng; bài dùng kết nối thường, không deferred |

Trong phòng thử của bài, thông báo chạy trực tiếp khi lệnh được chấp nhận. Không thêm mạng, hàng đợi hoặc async vào đường đó. Một dispatcher, signal hay C# event trong ví dụ không tự gửi kết quả qua máy khác; quyền thực thi và giao thức mạng là một bài toán khác.

Với handler có khả năng lỗi hoặc gọi ngược vào nguồn phát, cần thiết kế riêng chính sách cô lập lỗi và tái nhập. Các adapter ngắn dưới đây dùng handler không ném lỗi và chỉ cập nhật bản hiển thị. Các API cần tra riêng là [UnityEvent](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/unity-events), [Event Dispatcher](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6) và [Signal](https://docs.godotengine.org/en/4.5/classes/class_signal.html). Không dùng kết quả demo này để kết luận rằng mọi callback tùy ý đều an toàn.

### 3.3. Đọc snapshot khi bắt đầu nghe

Một sự kiện mới không mặc nhiên phát lại lịch sử cho subscriber đến muộn. Nếu bảng điểm vừa mở ở lúc tổng điểm đã là 25, nó phải lấy snapshot hiện tại, thay vì chờ một lần nhặt tiếp theo có thể không bao giờ xảy ra.

Quy ước của ví dụ:

1. Nối handler một lần.
2. Đọc `Total` và `Revision` để render trạng thái hiện tại.
3. Mỗi thông báo sau đó mang **tổng điểm đã chốt**, không chỉ số điểm cộng.
4. Khi thôi quan sát, tháo đúng handler.
5. Mở lại thì đọc snapshot lại, không cộng bù bằng suy đoán.

Thao tác 1–2 được thực hiện liền nhau trên luồng game, không có `await` trong demo. Nếu dự án có nhiều luồng hoặc sự kiện trì hoãn, phải thêm cơ chế nhất quán phù hợp thay vì coi trình tự này là giao dịch nguyên khối cho mọi môi trường.

## 4. Vòng đời là một phần của phép ánh xạ

Mỗi engine có các callback và quy tắc riêng. Chúng giúp chọn nơi gắn kết, không tạo ra một bảng dịch hoàn hảo.

| Tình huống cần xử lý | Unity | Unreal | Godot |
| --- | --- | --- | --- |
| Chuẩn bị tham chiếu/cấu trúc | Có thể dùng `Awake`; tránh đoán thứ tự giữa các instance | Dùng cấu trúc Actor/component và mốc khởi tạo phù hợp | `_enter_tree`/`_ready` có ý nghĩa khác nhau |
| Bắt đầu quan sát | `OnEnable` là lựa chọn khi cần nghe theo trạng thái enabled | Hàm bật quan sát của dự án; có thể gọi ở `BeginPlay` sau khi có tham chiếu | Hàm bật quan sát; có thể gọi khi thiết lập scene xong |
| Dừng quan sát | `OnDisable` tháo kết nối đã đăng ký | Hàm dừng quan sát và dọn ở `EndPlay` phù hợp | Hàm dừng và dọn ở `_exit_tree` phù hợp |
| Không cần cập nhật mỗi nhịp | Không viết `Update` cho tính năng chỉ phản ứng sự kiện | Không bật Tick chỉ để kiểm tra điểm không đổi | Không viết `_process` chỉ để polling một tổng điểm |

Trong cây Godot, thứ tự vào cây và thứ tự ready không giống nhau: cha vào trước con, còn ready đi từ con lên cha trong một nhánh được thêm. Điều đó không đồng nghĩa mọi scene động hoặc mọi re-entry sẽ có cùng cách chuẩn bị như lúc khởi đầu. Trong Unity cũng không nên dựa vào thứ tự tùy ý giữa hai component khác instance để một bên kịp tạo dữ liệu cho bên kia.

Cách tránh phụ thuộc mong manh là **wiring rõ ràng**: tạo hoặc chọn nguồn, truyền tham chiếu vào observer, rồi mới bắt đầu phép thử. Ví dụ Godot bên dưới dùng đúng cách đó.

Các hành động sau cũng không được coi là đồng nghĩa:

- Ẩn mesh/sprite: chỉ bỏ phần nhìn; luật có thể vẫn nhận lệnh.
- Tắt xử lý mỗi frame: chưa chắc cắt tất cả signal, callback hay khả năng gọi hàm.
- Tắt component/GameObject theo engine: có thể gọi callback riêng, không phải một lệnh nghiệp vụ “trả lại điểm”.
- Tháo node khỏi cây: chưa nhất thiết giải phóng instance ngay.
- Hủy object: không nên dùng như sổ ghi nhận quyền đã trao.

Biến “đã nhận” trong nguồn luật phải được cập nhật **trước khi** phát kết quả hoặc yêu cầu xóa hình. Khoảng thời gian đối tượng còn tồn tại chờ dọn không được mở thêm quyền nhận lần thứ hai.

## 5. Ví dụ hoàn chỉnh: hai huy hiệu và một bảng điểm

### 5.1. Hợp đồng chung để đối chiếu

Phòng thử “Hai huy hiệu” không dùng vật lý. Một phiên có hai ID hợp lệ, phân biệt hoa thường: `A` trị giá 10 và `B` trị giá 15. Caller chỉ gửi ID; không được gửi số điểm muốn nhận.

| Quy tắc | Kết quả phải bảo vệ |
| --- | --- |
| Mỗi ID được nhận một lần trong instance nguồn luật | Gọi lại A không tăng điểm hoặc revision |
| ID không có trong cấu hình bị từ chối | `X` và `a` không được nhận |
| Một lệnh chấp nhận cập nhật claim, total, revision trước thông báo | Handler đọc lại nguồn thấy đúng snapshot |
| Mỗi lệnh chấp nhận phát một thông báo | Gọi trùng không làm nhấp nháy UI như một lần nhận mới |
| Observer không cộng vào nguồn | Tháo bảng điểm không ngăn việc nhận B |
| Bật observer đọc snapshot | Nếu bỏ lỡ B lúc ẩn, mở lại hiển thị 25 |
| Hai instance nguồn độc lập | Nhận A ở phiên thứ nhất không làm phiên thứ hai mất A |

`Revision` là số thay đổi đã chấp nhận: bắt đầu 0, tăng một khi nhận một huy hiệu. Nó không phải frame, thời gian hay ID giao dịch mạng. Trong bài chỉ có tối đa hai lần chấp nhận nên không có vấn đề tràn bộ đếm.

```mermaid
flowchart LR
    I["Lệnh nhận ID"] --> V["Kiểm tra ID và claim"]
    V -->|"Không hợp lệ hoặc đã nhận"| N["Trả false, không đổi gì"]
    V -->|"Hợp lệ"| C["Ghi claim"]
    C --> T["Chốt tổng và revision"]
    T --> E["Phát kết quả đã xác nhận"]
    E --> U["Observer render tổng mới"]
    T --> S["Snapshot cho observer đến muộn"]
    E --> R["Trả true cho caller"]
```

### 5.2. Bản tham chiếu chạy bằng Node.js

Đoạn sau là chương trình tự chứa, không mô phỏng toàn bộ engine. Nó khóa ý nghĩa của một lần nhận và vòng đời quan sát để có một mẫu số chung. Lưu thành `collect-contract.mjs`, chạy `node collect-contract.mjs`; không cần package ngoài.

```javascript
import assert from "node:assert/strict";

class Ledger {
  #claimed = new Set();
  #listeners = new Set();
  #total = 0;
  #revision = 0;

  snapshot() {
    return Object.freeze({ total: this.#total, revision: this.#revision });
  }

  connect(handler) {
    if (typeof handler !== "function") throw new TypeError("handler");
    this.#listeners.add(handler);
    return () => this.#listeners.delete(handler);
  }

  tryCollect(id) {
    const delta = id === "A" ? 10 : id === "B" ? 15 : 0;
    if (delta === 0 || this.#claimed.has(id)) return false;
    this.#claimed.add(id);
    this.#total += delta;
    this.#revision += 1;
    const event = Object.freeze({ id, delta, ...this.snapshot() });
    for (const handler of [...this.#listeners]) handler(event);
    return true;
  }
}

class View {
  shown = null;
  eventCount = 0;
  #source;
  #stop = null;

  constructor(source) { this.#source = source; }

  show() {
    if (this.#stop !== null) return;
    this.#stop = this.#source.connect(event => {
      this.eventCount += 1;
      this.shown = { total: event.total, revision: event.revision };
    });
    this.shown = this.#source.snapshot();
  }

  hide() {
    this.#stop?.();
    this.#stop = null;
  }
}

const source = new Ledger();
const view = new View(source);
const trace = [];
source.connect(event => {
  assert.deepEqual(source.snapshot(), {
    total: event.total, revision: event.revision
  });
  trace.push(`${event.id}:${event.total}@${event.revision}`);
});

view.show();
view.show(); // Chính sách của View: bật hai lần không nối hai lần.
assert.deepEqual(view.shown, { total: 0, revision: 0 });
assert.equal(source.tryCollect("A"), true);
assert.equal(source.tryCollect("A"), false);
assert.equal(source.tryCollect("X"), false);
assert.equal(source.tryCollect("a"), false);
assert.equal(view.eventCount, 1);
assert.deepEqual(view.shown, { total: 10, revision: 1 });
view.hide();
assert.equal(source.tryCollect("B"), true);
assert.deepEqual(view.shown, { total: 10, revision: 1 });
view.show();
assert.deepEqual(view.shown, { total: 25, revision: 2 });
assert.equal(view.eventCount, 1); // Đọc snapshot không giả làm sự kiện mới.
assert.equal(source.tryCollect("B"), false);
const other = new Ledger();
assert.deepEqual(other.snapshot(), { total: 0, revision: 0 });
assert.equal(other.tryCollect("A"), true);
assert.deepEqual(source.snapshot(), { total: 25, revision: 2 });
view.hide();
console.log(trace.join(" | "));
console.log("PASS: contract and observer lifetime");
```

Kết quả mong đợi:

```text
A:10@1 | B:25@2
PASS: contract and observer lifetime
```

Sao chép mảng listener trước khi gọi là chính sách của **chương trình tham chiếu** này. Không được suy rằng C# event, Unreal Dispatcher và mọi kiểu Godot signal đều có tất cả quy tắc thêm/tháo trong lúc phát giống hệt chương trình trên. Phép nghiệm thu chung chỉ dùng handler không thay cấu trúc listener trong lúc đang được gọi.

### 5.3. Unity: nguồn luật là một MonoBehaviour, observer là component khác

Trong scene mới, tạo hai GameObject rỗng `Session` và `Panel`. Các file C# dưới đây đặt trong thư mục mã của dự án; tên file khớp tên lớp. Gắn `ScoreLedger` vào Session; gắn `ScoreView` và `CollectLab` vào Panel. Kéo component ScoreLedger vào trường `source` của cả hai script trên Panel; kéo ScoreView vào trường `view` của CollectLab. Không cần mesh, camera hoặc hệ input để đọc kết quả Console.

`ScoreLedger.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class ScoreLedger : MonoBehaviour
{
    private readonly HashSet<string> claimed =
        new HashSet<string>(StringComparer.Ordinal);

    public int Total { get; private set; }
    public int Revision { get; private set; }
    public event Action<string, int, int, int> Collected;

    public bool TryCollect(string id)
    {
        if (!isActiveAndEnabled) return false;
        int delta = id == "A" ? 10 : id == "B" ? 15 : 0;
        if (delta == 0 || !claimed.Add(id)) return false;
        Total += delta;
        Revision += 1;
        Collected?.Invoke(id, delta, Total, Revision);
        return true;
    }
}
```

Nguồn luật trong phòng thử phải luôn active/enabled. Kiểm tra `isActiveAndEnabled` là chính sách của adapter Unity này, không phải quy tắc rằng mọi hàm trên component disabled đều bị engine chặn. C# vẫn có thể gọi một phương thức theo tham chiếu; vì vậy chính hàm kiểm tra trạng thái nếu dự án muốn từ chối lúc disabled.

`ScoreView.cs`:

```csharp
using UnityEngine;

public sealed class ScoreView : MonoBehaviour
{
    [SerializeField] private ScoreLedger source;
    public int ShownTotal { get; private set; }
    public int ShownRevision { get; private set; }
    public int EventCount { get; private set; }

    private void OnEnable()
    {
        if (source == null)
        {
            Debug.LogError("Assign source before enabling ScoreView.", this);
            enabled = false;
            return;
        }
        source.Collected += HandleCollected;
        Render(source.Total, source.Revision);
    }

    private void OnDisable()
    {
        if (source != null) source.Collected -= HandleCollected;
    }

    private void HandleCollected(string id, int delta, int total, int revision)
    {
        EventCount += 1;
        Render(total, revision);
    }

    private void Render(int total, int revision)
    {
        ShownTotal = total;
        ShownRevision = revision;
        Debug.Log($"View {total}@{revision}", this);
    }
}
```

`CollectLab.cs`:

```csharp
using UnityEngine;

public sealed class CollectLab : MonoBehaviour
{
    [SerializeField] private ScoreLedger source;
    [SerializeField] private ScoreView view;

    private void Start()
    {
        if (source == null || view == null || !view.isActiveAndEnabled)
        {
            Debug.LogError("Assign source/view and enable both before Play.");
            return;
        }
        Debug.Assert(source.Total == 0 && source.Revision == 0);
        Debug.Assert(view.ShownTotal == 0 && view.EventCount == 0);
        bool accepted = source.TryCollect("A");
        Debug.Assert(accepted);
        accepted = source.TryCollect("A");
        Debug.Assert(!accepted);
        accepted = source.TryCollect("X");
        Debug.Assert(!accepted);
        accepted = source.TryCollect("a");
        Debug.Assert(!accepted);
        Debug.Assert(view.ShownTotal == 10 && view.EventCount == 1);
        view.enabled = false;
        accepted = source.TryCollect("B");
        Debug.Assert(accepted);
        Debug.Assert(view.ShownTotal == 10 && view.EventCount == 1);
        view.enabled = true;
        Debug.Assert(view.ShownTotal == 25 && view.ShownRevision == 2);
        Debug.Assert(view.EventCount == 1);
        accepted = source.TryCollect("B");
        Debug.Assert(!accepted);
        Debug.Log("Lab finished: inspect Console for assertion failures.");
    }
}
```

Mỗi lần Play dùng một scene mới khởi tạo cho phép thử. Các lệnh được thực thi ngoài `Debug.Assert` để không mất tác dụng phụ khi cấu hình build bỏ assertion; đọc kết quả kiểm tra trong Editor với assertion hoạt động. Đoạn này không cung cấp nút reset hoặc cơ chế giữ static state. Không tự tắt cả Panel ở giữa `Start`, vì CollectLab cũng nằm trên Panel và sẽ khiến phép thử đổi thêm một biến không cần thiết; chỉ tắt component ScoreView.

Ở bản có UI thật, thay `Render` bằng gán text hoặc binding phù hợp. Không đưa phép `Total += delta` vào Render. Khi cần đổi `source` lúc runtime, thêm hàm đổi nguồn thực hiện tháo nguồn cũ, gán nguồn mới, nối lại và lấy snapshot; không chỉ đổi field rồi mong `OnDisable` biết nguồn cũ là ai.

### 5.4. Unreal Blueprint: Actor chứa ActorComponent, dispatcher truyền snapshot

Đây là công thức graph cho một phòng thử Blueprint, không phải cú pháp để dán vào trình biên dịch C++. Không cần mesh hay vùng overlap. Nó cố ý dùng ActorComponent để thấy rõ rằng nguồn điểm không có nhu cầu transform.

**Tạo nguồn:**

1. Tạo Blueprint Class có parent **Actor Component**, tên `BP_ScoreLedger`.
2. Tạo biến `Total` và `Revision` kiểu Integer, mặc định 0; `Claimed` là Set của String, mặc định rỗng. Chỉ các hàm của component được sửa ba biến này trong bài.
3. Tạo Event Dispatcher `Collected` có input theo thứ tự: `Id` String, `Delta` Integer, `NewTotal` Integer, `NewRevision` Integer.
4. Tạo hàm `TryCollect` có input `Id` String, output `Accepted` Boolean. Đây là hàm có execution pin, **không đánh dấu Pure**.
5. Trong hàm, chọn `Delta`: so sánh Id với `A` bằng **Equal Exactly (String)**, đúng thì 10; không đúng thì so với `B` theo cùng cách, đúng thì 15; còn lại trả false. Không dùng Name cho ID của bài vì hợp đồng đang phân biệt hoa thường.
6. Nếu `Claimed Contains Id`, trả false. Nếu chưa có: Add Id vào Set → Set Total = Total + Delta → Set Revision = Revision + 1 → Call Collected với các giá trị đã chốt → Return true.
7. Tạo hàm Pure `GetSnapshot`, trả `Total` và `Revision`. Hàm này không sửa hoặc phát gì.

Chuỗi execution của nhánh chấp nhận phải được nối đầy đủ. Chỉ kéo dây dữ liệu từ `Total + Delta` vào pin dispatcher mà quên node Set Total không làm biến nguồn thay đổi.

**Tạo nơi quan sát và điều khiển phép thử:**

1. Tạo Blueprint Class parent Actor tên `BP_CollectLab`. Giữ DefaultSceneRoot và thêm component `BP_ScoreLedger` tên `Ledger`. Đặt một instance BP_CollectLab vào một level trống có thể Play.
2. Tạo `ShownTotal`, `ShownRevision`, `EventCount` là Integer; `Viewing` Boolean mặc định false.
3. Tạo hàm `HandleCollected` với bốn input khớp dispatcher. Nội dung: tăng EventCount một; gán ShownTotal = NewTotal; ShownRevision = NewRevision; Print String theo dạng `View total@revision`. Hàm không sửa Ledger.
4. Tạo hàm `ShowView`: nếu Viewing true thì return; nếu false, dùng **Bind Event to Collected** với Target = Ledger và delegate được tạo bởi **Create Event**, chọn object Self, function HandleCollected. Đặt Viewing true. Gọi GetSnapshot của Ledger rồi gán hai biến Shown từ snapshot.
5. Tạo hàm `HideView`: nếu Viewing false thì return; dùng **Unbind Event from Collected** với cùng Target Ledger và cùng Self/HandleCollected; đặt Viewing false. Không dùng Unbind All chỉ để tháo observer của mình.
6. Tại Event EndPlay của BP_CollectLab, gọi HideView để kết thúc quyền quan sát của bài.

Trong Event BeginPlay của BP_CollectLab, chạy lần lượt:

| Thứ tự graph | Việc gọi | Điều cần in/đối chiếu ngay sau đó |
| --- | --- | --- |
| 1 | ShowView | ShownTotal=0, ShownRevision=0, EventCount=0 |
| 2 | ShowView lần nữa | Vẫn không tạo subscriber thứ hai |
| 3 | Ledger.TryCollect A | Accepted=true; total=10; revision=1; eventCount=1 |
| 4 | Ledger.TryCollect A, X và a | Cả ba false; tổng, revision và eventCount không đổi |
| 5 | HideView rồi TryCollect B | Accepted=true; nguồn=25@2; Shown vẫn=10@1 |
| 6 | ShowView | Shown=25@2; EventCount vẫn 1 |
| 7 | TryCollect B | false; không có event mới |

Để phát hiện sai, sau mỗi hàng dùng Branch kiểm tra điều kiện đã ghi; nhánh false Print String `FAIL` kèm số hàng. Nhánh true cuối cùng Print String `PASS: 7 rows`. Không thay phép kiểm tra bằng chỉ nhìn mesh đã ẩn.

Actor ở đây giữ sự có mặt của phòng thử trong level. ActorComponent Ledger giữ luật; DefaultSceneRoot chỉ giải quyết cấu trúc không gian của Actor. Nếu đổi sang một Actor nguồn riêng, phải truyền **tham chiếu instance nguồn** và giữ cùng hợp đồng, không tìm ngẫu nhiên Actor đầu tiên của lớp sau mỗi lần nhận.

Event Dispatcher có thể gọi nhiều bên nghe, nhưng không thay thế việc truyền tham chiếu, quyền sửa dữ liệu hoặc một RPC mạng. Blueprint Interface cũng là một lựa chọn giao tiếp khác; không cần thêm interface chỉ vì dispatcher có nhiều listener.

### 5.5. Godot: cây Node và signal có nguồn cụ thể

Tạo dự án Godot 4.5 mới. Trong scene chính, dùng một Node gốc tên `CollectLab`, gắn `collect_lab.gd`. Lưu scene và đặt làm Main Scene. Hai script còn lại được lưu đúng đường dẫn trong preload; chúng không cần được đặt thủ công lên cây vì script lab tạo instance.

`res://score_ledger.gd`:

```gdscript
extends Node

signal collected(id: String, delta: int, total: int, revision: int)

var _claimed: Dictionary = {}
var _total: int = 0
var _revision: int = 0

func snapshot() -> Dictionary:
    return {"total": _total, "revision": _revision}

func try_collect(id: String) -> bool:
    var delta: int = 10 if id == "A" else 15 if id == "B" else 0
    if delta == 0 or _claimed.has(id):
        return false
    _claimed[id] = true
    _total += delta
    _revision += 1
    collected.emit(id, delta, _total, _revision)
    return true
```

`res://score_view.gd`:

```gdscript
extends Node

const LedgerScript = preload("res://score_ledger.gd")
var source: LedgerScript
var shown_total: int = 0
var shown_revision: int = 0
var event_count: int = 0
var _viewing: bool = false

func configure(new_source: LedgerScript) -> void:
    stop_viewing()
    source = new_source

func start_viewing() -> void:
    if _viewing:
        return
    assert(is_instance_valid(source))
    source.collected.connect(_on_collected)
    _viewing = true
    var state: Dictionary = source.snapshot()
    _render(state["total"], state["revision"])

func stop_viewing() -> void:
    if _viewing and is_instance_valid(source):
        if source.collected.is_connected(_on_collected):
            source.collected.disconnect(_on_collected)
    _viewing = false

func _on_collected(_id: String, _delta: int, total: int, revision: int) -> void:
    event_count += 1
    _render(total, revision)

func _render(total: int, revision: int) -> void:
    shown_total = total
    shown_revision = revision
    print("View %d@%d" % [total, revision])

func _exit_tree() -> void:
    stop_viewing()
```

`LedgerScript` là hằng chứa script được preload và được dùng làm kiểu, không cần đăng ký `class_name` toàn cục. `configure` vì thế yêu cầu đúng lớp nguồn có signal `collected`, thay vì một Node bất kỳ rồi truy cập thành viên không có trong kiểu đã khai báo.

`res://collect_lab.gd`:

```gdscript
extends Node

const LedgerScript = preload("res://score_ledger.gd")
const ViewScript = preload("res://score_view.gd")

func _ready() -> void:
    var ledger: LedgerScript = LedgerScript.new()
    ledger.name = "Ledger"
    add_child(ledger)
    var view: ViewScript = ViewScript.new()
    view.name = "View"
    add_child(view)
    view.configure(ledger)
    view.start_viewing()
    view.start_viewing()
    assert(view.shown_total == 0 and view.event_count == 0)
    var accepted: bool = ledger.try_collect("A")
    assert(accepted)
    accepted = ledger.try_collect("A")
    assert(not accepted)
    accepted = ledger.try_collect("X")
    assert(not accepted)
    accepted = ledger.try_collect("a")
    assert(not accepted)
    assert(view.shown_total == 10 and view.event_count == 1)
    view.stop_viewing()
    accepted = ledger.try_collect("B")
    assert(accepted)
    assert(view.shown_total == 10 and view.shown_revision == 1)
    view.start_viewing()
    assert(view.shown_total == 25 and view.shown_revision == 2)
    assert(view.event_count == 1)
    accepted = ledger.try_collect("B")
    assert(not accepted)
    var other: LedgerScript = LedgerScript.new()
    other.name = "OtherLedger"
    add_child(other)
    assert(other.snapshot() == {"total": 0, "revision": 0})
    accepted = other.try_collect("A")
    assert(accepted)
    assert(ledger.snapshot() == {"total": 25, "revision": 2})
    print("PASS: contract and observer lifetime")
```

Chạy scene trong editor và xem Output/Debugger. Các assertion là kiểm tra trong bản debug. Lời gọi có tác dụng phụ đã được đặt ngoài assertion để vẫn thực thi khi tắt kiểm tra; nhưng muốn nghiệm thu phải chạy bản debug và không có lỗi assertion. Dòng PASS không thay việc xem Debugger.

Tắt `_process` trên View không phải hàm `stop_viewing`; chính phép disconnect mới kết thúc quan sát trong hợp đồng này. Trong sản phẩm, một bảng UI có thể gọi start/stop theo việc mở/đóng. Không cần xóa Ledger khi bảng đóng, vì thời gian sống của điểm theo phiên dài hơn thời gian bảng xuất hiện.

### 5.6. Phân tích những lựa chọn được giữ nguyên

**Nguồn luật khác hình thức, cùng quyền quyết định.** Unity gắn MonoBehaviour lên Session; Unreal ghép ActorComponent vào Actor phòng thử; Godot tạo một Node. Cả ba giữ claim và tổng điểm ở một nơi, không đặt vào mesh hoặc widget.

**Tổng trong sự kiện là snapshot đã chốt.** UI dùng phép gán tổng, không cộng delta vào một bản sao không rõ đã bỏ lỡ sự kiện nào. Delta vẫn hữu ích để làm hiệu ứng `+10`, nhưng không thay nguồn tổng.

**Không giả định event tự lưu lịch sử.** Khi mở lại observer, lấy snapshot giải quyết khoảng thời gian bỏ lỡ B. Không phát lại một sự kiện giả để ép UI cập nhật, vì bên nghe âm thanh có thể phát tiếng nhận lần thứ hai.

**Danh tính quyền khác danh tính engine.** ID A là quyền nhận trong phiên, không phải địa chỉ bộ nhớ, InstanceID hay NodePath. Khi đổi hình hoặc reparent, quyền đã ghi vẫn còn nếu Ledger của phiên còn sống.

**Dọn kết nối theo chủ sở hữu.** Observer gỡ đúng phần nó đăng ký. Tháo tất cả listener có thể làm mất âm thanh hoặc observer khác; giữ mãi listener có thể làm bảng đã đóng tiếp tục bị cập nhật.

Nhánh ngoại lệ quan trọng nhất là nhận B trong lúc observer không nghe: lệnh vẫn thành công, tổng nguồn là 25, Shown cũ vẫn 10 và trở về 25 khi mở lại. Đó là dấu hiệu quyền sở hữu được tách đúng, không phải một lỗi cần chữa bằng cách giữ UI mở vĩnh viễn.

## 6. Chuyển một tính năng mà không sao chép kiến trúc mù quáng

Một quy trình làm việc nhỏ cho nhóm:

1. **Chốt điều không được đổi.** Đầu vào, điều kiện từ chối, kết quả và quyền sống của dữ liệu phải được ghi trước.
2. **Chọn ranh giới engine đích.** Một vật phẩm có cần Actor riêng không, một Node logic có cần transform không, có cần component riêng để tái sử dụng không?
3. **Giữ adapter mỏng.** Callback input/overlap chuyển thành lệnh; handler UI chuyển snapshot thành cách trình bày.
4. **Nối tham chiếu rõ.** Inspector, component reference, scene wiring hoặc nơi tạo instance phải chỉ được đúng nguồn.
5. **Chạy cùng dấu vết.** A, A, X, a, dừng nghe, B, mở lại, B phải cho cùng các quyết định.
6. **Đổi một đặc tính vòng đời.** Tắt observer, tạo nguồn thứ hai, hủy vật phẩm hiển thị sau chấp nhận. Quan sát dữ liệu nào được giữ.
7. **Chỉ sau đó ghép hệ input/vật lý thật.** Lúc ấy mới kiểm tra collider, layer, callback và tốc độ cập nhật theo engine.

Đừng bắt ba scene phải có đúng cùng số node/component. Nếu một engine dùng một lớp chuyên biệt có sẵn, ép nó thành cây giống engine khác có thể tạo dư lớp và làm mất lợi ích của công cụ.

Cũng không kết luận engine tốt hơn chỉ vì một phép thử dùng ít dòng mã hơn. Trong bài, công việc chuẩn bị tham chiếu, graph và scene là một phần của triển khai; đếm riêng dòng script sẽ bỏ qua phần đó. Đối chiếu đúng hơn là mức rõ của quyền sở hữu, chi phí sửa luật và bằng chứng hành vi.

Các ví dụ không đo GC, hiệu năng rendering, build size, replication hoặc khả năng hỗ trợ nền tảng. Không suy ra các kết luận đó từ phép thử nhận hai ID.

## Lỗi thường gặp và cách sửa

| Cách nghĩ hoặc biểu hiện | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| “ActorComponent nào cũng có vị trí như Transform” | Thêm hàm đọc tọa độ không có hợp đồng đúng | Phân biệt ActorComponent với SceneComponent; xác định root và điểm gắn |
| “Mỗi Node là một GameObject có thể gắn nhiều MonoBehaviour” | Chuyển cấu trúc script sai hoặc gom quá nhiều vào một node | Chọn lớp node/script và node con theo trách nhiệm; đừng dịch cơ học |
| “Gọi overlap tức là đã được điểm” | Hai đầu vào trao thưởng hai lần | Gửi TryCollect, để Ledger kiểm tra quyền và chốt trước event |
| “Tắt update là đã tháo mọi kết nối” | Observer không còn nhìn thấy nhưng vẫn nhận callback | Ghi hàm dừng quan sát và tháo đúng handler |
| “Event mới sẽ cập nhật hết dữ liệu cũ” | Bảng mở muộn hiển thị 0 mãi | Nối và lấy snapshot theo hợp đồng luồng của dự án |
| “Dữ liệu trong mẫu phải thay đổi chung giữa các bản” | Instance khác bị nhận nhầm claim | Tách định nghĩa dùng chung khỏi trạng thái riêng theo phiên |
| “Xóa hình vật phẩm là sổ ghi nhận một lần” | Cửa sổ trước khi dọn cho phép gọi trùng | Ghi claim trong nguồn luật rồi mới thông báo/dọn hình |
| “Cùng tên lớp là cùng instance nguồn” | Một bảng nghe phiên khác hoặc Actor khác | Lưu/tiêm đúng reference, kiểm tra danh tính khi wiring |

## Bài thực hành

### Bài 1. Ánh xạ một cổng cần hai huy hiệu

Cổng G chỉ mở sau khi Ledger của phiên có cả A và B. Cổng có mesh/sprite, một âm thanh mở và một biến trạng thái `opened`. Người chơi có thể đóng bảng điểm mà vẫn nhận vật phẩm.

Hãy lập bảng ba engine nêu: nơi giữ hai claim, nơi giữ `opened`, nơi hiển thị, cơ chế nhận kết quả và nơi tháo kết nối. Chỉ rõ phần nào là dữ liệu phiên, phần nào là tài nguyên dùng chung. Nếu cổng được tạo sau khi A và B đã nhận, hãy mô tả cách xác định trạng thái ban đầu mà không phát lại âm thanh mở như một lần nhận mới.

### Bài 2. Đọc dấu vết bảng điểm

Dùng hợp đồng A=10, B=15. Có hai observer P và Q nghe cùng Ledger. Chạy:

1. P bắt đầu nghe, Q chưa nghe.
2. Nhận A.
3. P dừng nghe; Q bắt đầu nghe.
4. Nhận A lần nữa rồi nhận B.
5. P bắt đầu nghe lại.

Điền bảng gồm tổng/revision nguồn, Shown của P/Q và số sự kiện mỗi observer đã nhận sau từng bước. Đọc snapshot không tính là một sự kiện. Với observer chưa từng mở, Shown là “chưa có”, không mặc định là bằng tổng nguồn.

### Bài 3. Phát hiện quyền sửa đặt sai

Một nhóm có cấu trúc sau: trigger gọi `ScoreView.Add(10)`; ScoreView tăng tổng của mình và phát `ItemCollected`; vật phẩm tự hủy khi nghe event. Khi bảng bị đóng, trigger không tìm được ScoreView nên vật phẩm không được nhận. Khi nhân vật có hai collider, bảng tăng 20.

Viết lại đường yêu cầu–quyết định–thông báo bằng bốn vai trò, không dùng tên engine trước. Sau đó chọn một engine và mô tả ranh giới cụ thể. Đưa ra ít nhất ba phép thử chứng minh bản sửa không phụ thuộc việc bảng đang mở hay số callback trùng.

### Bài 4. Đổi nguồn mà không làm mất observer khác

Hai Ledger độc lập P và Q đều bắt đầu ở `0@0`, dùng cùng luật A=10, B=15. Hai bảng R và S ban đầu cùng quan sát P; mỗi bảng có bộ đếm sự kiện riêng bằng 0. `Shown` lưu cặp total/revision, và đọc snapshot không tăng bộ đếm. Các bước diễn ra tuần tự trên luồng game; không có callback trì hoãn trong bài này.

1. P nhận A.
2. R đổi nguồn sang Q khi vẫn đang mở: dừng nghe P, gán Q, bắt đầu nghe Q và lấy snapshot; bộ đếm sự kiện của R không bị đặt lại.
3. P nhận B.
4. Q nhận B.
5. R đóng; Q nhận A.
6. R mở lại, vẫn dùng Q.
7. Q nhận A lần nữa.

Nộp bảng từ trạng thái đầu đến hết bước 7 gồm snapshot P/Q, Shown và số sự kiện R/S; ghi kết quả Accepted của từng lệnh nhận. Chọn một engine để mô tả nơi lưu reference nguồn, thao tác đổi nguồn và nơi dọn kết nối. Nêu hai phép thử bắt được lỗi chỉ gán reference mới hoặc dùng thao tác tháo tất cả listener. Không được dùng việc hai nguồn cuối cùng cùng `25@2` làm bằng chứng rằng R nghe đúng nguồn.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Claim vẫn ở Ledger của phiên. Cổng có trạng thái luật `opened` và một adapter trình bày; có thể đặt trạng thái trong thành phần/node điều khiển cổng với quyền ghi duy nhất, hoặc trong bộ luật phiên nếu cổng phải tồn tại qua thay scene. Unity có thể dùng MonoBehaviour `Gate`; Unreal dùng Actor cổng với component điều khiển; Godot dùng scene cổng có root và script. Mesh/texture/audio là định nghĩa tài nguyên, không chứa claim riêng.

Cổng đến muộn đọc snapshot đủ thông tin để tính đã mở hay chưa. Nếu snapshot chỉ có tổng 25, việc suy ra cả A/B chỉ đúng với cấu hình đặc biệt của bài, không phải hợp đồng mở rộng tốt. Thêm truy vấn `has_claim(A/B)` hoặc snapshot tập ID/biến mở cổng được luật phiên xác nhận. Khởi tạo hình ở trạng thái mở là đồng bộ trạng thái; chỉ phát âm mở khi có một chuyển `closed → opened` mới trong thời gian observer hoạt động theo chính sách đã chọn. Khi đóng/hủy observer cổng, tháo đúng kết nối của cổng, không tháo bảng điểm.

**Bài 2.** Kết quả theo bước:

| Bước | Nguồn | P Shown / số event | Q Shown / số event |
| --- | --- | --- | --- |
| 1 | 0@0 | 0@0 / 0 | Chưa có / 0 |
| 2 | 10@1 | 10@1 / 1 | Chưa có / 0 |
| 3 | 10@1 | 10@1 / 1 | 10@1 / 0 |
| 4 | 25@2 | 10@1 / 1 | 25@2 / 1 |
| 5 | 25@2 | 25@2 / 1 | 25@2 / 1 |

A trùng không tạo revision hoặc event. Q biết 10 khi mở nhờ snapshot nhưng chưa từng nhận event A. P mở lại biết 25 bằng snapshot, không cần cộng bù 15 và không được tăng eventCount.

**Bài 3.** Bốn vai trò là adapter nhận input, nguồn luật giữ claim/điểm, adapter hiển thị và adapter vòng đời hình vật phẩm. Input gửi ID cho Ledger; Ledger kiểm tra ID/claim, chốt dữ liệu rồi phát kết quả. UI gán tổng; vật phẩm ẩn hoặc dọn sau kết quả nhưng không quyết định trao điểm.

Ví dụ chọn Unity: Collider callback nằm trên component input; ScoreLedger ở Session; ScoreView chỉ subscribe khi bật; component vật phẩm theo dõi claim phù hợp hoặc nhận xác nhận trực tiếp từ caller. Ba phép thử tối thiểu: tắt ScoreView vẫn nhận A đúng 10; gọi A hai lần vẫn một revision; gọi X không đổi dữ liệu. Thêm phép bật lại bảng phải lấy 10 từ snapshot và kiểm tra nguồn thứ hai vẫn 0. Đặc tả mới tránh phụ thuộc hiển thị vì chỉ nguồn luật được trao điểm.

**Bài 4.** Dấu vết đúng là:

| Mốc | Snapshot P | Snapshot Q | R: Shown / số event | S: Shown / số event | Accepted |
| --- | --- | --- | --- | --- | --- |
| Đầu | 0@0 | 0@0 | 0@0 / 0 | 0@0 / 0 | Chưa gửi lệnh |
| 1: P nhận A | 10@1 | 0@0 | 10@1 / 1 | 10@1 / 1 | true |
| 2: R đổi sang Q | 10@1 | 0@0 | 0@0 / 1 | 10@1 / 1 | Không phải lệnh nhận |
| 3: P nhận B | 25@2 | 0@0 | 0@0 / 1 | 25@2 / 2 | true |
| 4: Q nhận B | 25@2 | 15@1 | 15@1 / 2 | 25@2 / 2 | true |
| 5: R đóng, Q nhận A | 25@2 | 25@2 | 15@1 / 2 | 25@2 / 2 | true |
| 6: R mở lại | 25@2 | 25@2 | 25@2 / 2 | 25@2 / 2 | Không phải lệnh nhận |
| 7: Q nhận lại A | 25@2 | 25@2 | 25@2 / 2 | 25@2 / 2 | false |

Ví dụ chọn Godot: bảng R giữ reference Ledger cụ thể; hàm đổi nguồn gọi `stop_viewing()` **khi reference còn trỏ P**, gán Q rồi gọi `start_viewing()` nếu trước đó bảng đang mở. Hàm cấu hình của mẫu đã thực hiện phần dừng/gán, còn caller phải quyết định bắt đầu lại; không tự giả định `configure` đã bật quan sát. Khi bảng rời cây, `_exit_tree` tháo đúng Callable của R khỏi nguồn mà R đang nghe. P và Q có trạng thái riêng; không tìm nguồn theo tên node hoặc theo tổng điểm.

Hai ca hồi quy tối thiểu: sau đổi nguồn, P nhận B thì R phải còn `0@0`, trong khi S phải lên `25@2`; Q nhận B phải đưa R lên `15@1` đúng một sự kiện. Ca thứ nhất đồng thời phát hiện R còn nối P và việc tháo tất cả listener làm S bị mất cập nhật. Ca đóng/mở ở bước 5–6 kiểm tra snapshot khôi phục giá trị hiện tại mà không giả một sự kiện mới. Tổng/revision giống nhau ở cuối không thay thế việc đối chiếu nguồn và dấu vết trung gian.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một ActorComponent logic không nên được mặc định là một vật thể có tọa độ riêng?
2. Vì sao gọi cùng callback hai lần không nhất thiết phải tạo hai kết quả gameplay?
3. Nếu observer dừng nghe, ai tiếp tục giữ tổng điểm và claim?
4. Hai instance từ cùng mẫu nên chia sẻ những dữ liệu nào và không nên vô tình chia sẻ những dữ liệu nào?
5. Vì sao một bảng mở muộn cần snapshot dù nguồn đã phát đầy đủ sự kiện từ đầu phiên? Snapshot có được tính như một sự kiện nhận vật phẩm mới không?
6. Cùng tên dispatcher hoặc signal ở hai instance có đủ để chúng là cùng nguồn không? Và chọn dispatcher có tự tạo giao thức nhiều người qua mạng không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. ActorComponent là ranh giới khả năng; nó không tự có transform. Khi cần gắn kết không gian, phải chọn SceneComponent hoặc một đối tượng có hợp đồng transform phù hợp. Thêm root cho Actor không tự biến mọi component logic thành một vật thể không gian riêng.
2. Callback chỉ là đầu vào. Nguồn luật kiểm tra ID và claim trước khi chốt, nên hai lần yêu cầu cùng A chỉ có một lần được nhận; điều này vẫn đúng khi có hai collider hoặc một caller gửi lại.
3. Nguồn luật của phiên tiếp tục giữ dữ liệu và chấp nhận lệnh theo hợp đồng. Observer chỉ mất cập nhật hiển thị trong thời gian không nghe; nó không lấy đi quyền nhặt vật phẩm hoặc xóa lịch sử claim.
4. Mesh, texture và cấu hình bất biến có thể dùng chung theo thiết kế. Claim, tổng điểm, revision hoặc trạng thái mở của từng phiên phải thuộc đúng instance/phạm vi đã chọn; dùng chung mẫu không phải là đồng ý dùng chung tiến trình.
5. Thông báo thường chỉ đến các subscriber đang nghe, không là kho lịch sử tự phát lại. Snapshot cho biết trạng thái hiện tại để gán lại hình/UI; không tính là lần nhận mới và không nên tự phát tiếng thưởng. Hai loại bằng chứng cần tách để tránh hiệu ứng và đếm sự kiện trùng.
6. Tên mô tả loại thông báo, còn reference nguồn xác định instance phát; hai nguồn có thể cùng tên và cùng total/revision mà độc lập. Dispatcher/signal của phòng thử là kết nối cục bộ, không tự truyền qua máy khác; mạng cần quyền thực thi, tuần tự hóa và giao thức riêng ngoài phạm vi bài.

</details>

## Checklist nghiệm thu phép đối chiếu engine

- [ ] Ghi engine/phiên bản/ngôn ngữ của mỗi bản đối chiếu và cách chạy phòng thử.
- [ ] Phân biệt nguồn mẫu, instance đang hoạt động và dữ liệu của phiên trong bảng thiết kế.
- [ ] Chọn rõ nơi giữ claim, tổng và revision; renderer/widget không có quyền cộng điểm.
- [ ] Kiểm tra ID hoa thường và ID không cấu hình trước khi thay đổi bất kỳ dữ liệu nguồn nào.
- [ ] Gọi A hai lần chỉ tạo một lần chấp nhận, một revision và một sự kiện.
- [ ] Chứng minh handler đọc snapshot đã thấy dữ liệu mới trước khi render hoặc chạy hiệu ứng.
- [ ] Dừng observer mà vẫn nhận B được; mở lại gán snapshot mà không tăng eventCount.
- [ ] Bật observer hai lần không tạo hai kết nối, và dọn đúng handler của chính observer ấy.
- [ ] Đổi nguồn bằng tháo nguồn cũ trước khi gán nguồn mới; observer khác vẫn nhận cập nhật.
- [ ] Tạo nguồn thứ hai từ cùng lớp/mẫu và xác nhận trạng thái không bị dùng chung ngoài chủ đích.
- [ ] Ghi rõ kiểm tra nào đã chạy ở Node và kiểm tra nào còn cần engine/editor thực; không suy hiệu năng hoặc mạng từ demo cục bộ.

## Ghi nhớ

Câu trả lời phải nối về trách nhiệm, danh tính và vòng đời, không chỉ kể tên API. Khi vướng tên gọi, quay lại hợp đồng nhỏ: **yêu cầu nào được nhận, ai được sửa, kết quả nào đã chốt và ai chỉ quan sát**.

Việc ánh xạ thành công không làm ba engine trở nên giống nhau. Nó giúp giữ nguyên điều người chơi được hứa trong khi dùng đúng cấu trúc của từng công cụ.

## Tài liệu tham khảo

- [Unity 6.0 — Introduction to GameObjects](https://docs.unity.com/en-us/engine/6000.0/manual/working-with-gameobjects/game-objects): đối chiếu GameObject và vai trò chứa component; không dùng bảng đối chiếu của bài như định nghĩa một-một giữa các engine.
- [Unity 6.0 — MonoBehaviour](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour): tra lớp component script và các callback khi chuyển mã mẫu sang dự án.
- [Unity 6.0 — Configure custom events in the Editor](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/unity-events): phân biệt UnityEvent có thể cấu hình qua Inspector với C# event dùng trong phòng thử.
- [Unity 6.0 — Event function execution order](https://docs.unity.com/en-us/engine/6000.0/manual/scripting/managing-update-order/execution-order): tra mốc vòng đời; không đoán thứ tự giữa các instance để truyền dữ liệu.
- [Epic Games — Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/actors-in-unreal-engine?application_version=5.6): đối chiếu Actor và transform qua root component; chọn bản tài liệu tương ứng dự án.
- [Epic Games — Components, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): tra ActorComponent, SceneComponent và PrimitiveComponent khi chọn ranh giới logic/không gian.
- [Epic Games — Event Dispatchers, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/event-dispatchers-in-unreal-engine?application_version=5.6): tra tạo chữ ký, Bind/Unbind/Call và Target của dispatcher Blueprint.
- [Epic Games — Blueprint Communications, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/blueprint-communications-in-unreal-engine?application_version=5.6): đối chiếu truyền tham chiếu instance với các cơ chế giao tiếp khác.
- [Godot 4.5 — Nodes and Scenes](https://docs.godotengine.org/en/4.5/getting_started/step_by_step/nodes_and_scenes.html): tra cấu trúc cây, scene gốc và việc tạo nhiều instance.
- [Godot 4.5 — Node](https://docs.godotengine.org/en/4.5/classes/class_node.html): tra vào/rời cây, ready và vòng đời node khi chọn nơi thiết lập/dọn kết nối.
- [Godot 4.5 — Signal](https://docs.godotengine.org/en/4.5/classes/class_signal.html): tra kết nối Callable, phát và tháo signal; đối chiếu flags nếu thay kết nối thường bằng deferred.

- [Godot 4.5 — Static typing in GDScript](https://docs.godotengine.org/en/4.5/tutorials/scripting/gdscript/static_typing.html): tra cách dùng hằng script preload làm kiểu cho nguồn signal mà không cần tên lớp toàn cục.
- [Unity 6.0 — Debug.Assert](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/debug/assert): tra điều kiện biên dịch assertion; giữ thao tác gameplay bên ngoài lời gọi kiểm tra.
