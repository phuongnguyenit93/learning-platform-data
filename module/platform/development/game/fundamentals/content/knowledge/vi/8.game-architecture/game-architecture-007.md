# Quản lý dịch vụ dùng chung và phạm vi vòng đời

> **Trọng tâm bài học:** xác định ai dùng chung một dịch vụ, instance nào còn hiệu lực và ai chịu trách nhiệm kết thúc từng quyền sử dụng. **Nguyên tắc cốt lõi:** phạm vi sống của dữ liệu và công việc phải bám theo ứng dụng, phiên hoặc scene đã tạo chúng; còn giữ tham chiếu không có nghĩa còn quyền áp dụng kết quả.

Một trò chơi thường cần dùng âm thanh, cấu hình, lưu tiến trình hoặc tra cứu tài nguyên ở nhiều nơi. Nếu mỗi đối tượng tự tạo một bản, trạng thái có thể không khớp và tài nguyên bị lặp. Nếu tất cả đều được đặt trong một đối tượng toàn cục sống tới khi thoát ứng dụng, phiên chơi cũ, listener và tham chiếu scene rất dễ bị giữ lại.

Bài học này xem **dịch vụ dùng chung** như một năng lực có hợp đồng và chủ sở hữu, không như lời gọi để biến mọi thứ thành singleton. Mục tiêu là biết *ai dùng chung bản nào, bản đó có hiệu lực trong bao lâu, và ai chịu trách nhiệm kết thúc nó*. Các ví dụ thuộc nguyên mẫu game nhỏ; không dùng quy tắc vòng đời của một framework như đáp án mặc định cho mọi engine.

## Mục tiêu học tập

- Phân loại một dịch vụ theo ứng dụng, tài khoản, phiên chơi, scene hoặc một thao tác cụ thể.
- Phân biệt nơi truy cập dịch vụ với phạm vi chia sẻ và quyền kết thúc dịch vụ đó.
- Thiết kế điểm lắp ráp truyền các phụ thuộc cần thiết mà không để dịch vụ dài hạn giữ scene ngắn hạn.
- Xử lý listener và kết quả đến muộn khi đổi scene, chơi lại hoặc thoát ứng dụng.
- Kiểm chứng quyền sở hữu bằng dấu vết tạo–dùng–đóng và các ca thử nhiều lần liên tiếp.

## 1. “Dùng chung” phải đi cùng câu hỏi “chung trong phạm vi nào?”

Dịch vụ là một đối tượng hoặc module cung cấp một năng lực cho bên khác: phát một âm báo, ghi một bản lưu, tạo số giả ngẫu nhiên hoặc cấp một tài nguyên đã nạp. Không phải mọi dữ liệu được nhiều người đọc đều cần được bọc thành dịch vụ. Một cấu hình bất biến có thể chỉ là một giá trị được truyền vào lúc tạo.

Ba thuộc tính sau độc lập với nhau:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Hợp đồng chức năng | Bên dùng được phép yêu cầu việc gì? | Yêu cầu phát âm báo đã xác nhận |
| Phạm vi chia sẻ | Những bên nào nhìn cùng một instance? | Hai scene trong cùng lần chạy dùng cùng thiết lập âm lượng |
| Vòng đời và quyền sở hữu | Khi nào instance hết hiệu lực, ai đóng? | Điểm lắp ráp ứng dụng đóng audio sau khi dừng scene |

Hai scene gọi cùng tên `Audio` chưa chứng minh chúng đang dùng cùng instance. Ngược lại, hai dịch vụ khác instance vẫn có thể dùng chung một backend hoặc cache do một chủ sở hữu khác quản lý. Vì vậy, tên class và đường truy cập không thay thế được hồ sơ vòng đời.

### Một ví dụ phân biệt cụ thể

Trong game giao thư:

- Thiết lập tắt âm có thể giữ qua nhiều phiên chơi.
- Điểm của một phiên được giữ khi đổi scene trong phiên đó, nhưng trở về 0 khi bắt đầu phiên mới.
- HUD của scene chỉ được nhận thông báo khi scene đó còn hoạt động.
- Một tác vụ nạp bản đồ thuộc lần mở scene cụ thể. Đổi sang scene khác cùng tên không biến kết quả cũ thành kết quả hợp lệ.
- Một buffer tạm dùng để tính đường đi có thể được thu hồi ngay sau phép tính, không cần chờ đóng scene.

Nếu gom cả năm vào `GlobalManager`, một lỗi “điểm cũ hiện lại sau chơi lại” rất khó được chẩn đoán từ tên đối tượng. Nếu ghi rõ phạm vi, đó là vi phạm hợp đồng của phiên chơi.

### Bảng dịch vụ là tài liệu thiết kế tối thiểu

Trước khi tạo một registry hay container, thử ghi bảng sau:

| Năng lực/dữ liệu | Ai tạo và sở hữu? | Ai được dùng? | Khi hết hiệu lực | Việc phải làm khi đóng |
| --- | --- | --- | --- | --- |
| Tùy chọn âm thanh | Ứng dụng | Menu và scene | Thoát ứng dụng hoặc thay cấu hình backend có kiểm soát | Đóng backend sau bên sử dụng |
| Sổ điểm của phiên | Phiên chơi | Các scene của đúng phiên | Chơi lại, thoát phiên hoặc đổi người chơi theo thiết kế | Không nhận thêm lệnh; tháo observer |
| HUD hiển thị điểm | Scene | Scene hiện tại | Rời scene | Hủy đăng ký và ngừng vẽ |
| Tải tài nguyên cho scene | Một lần mở scene | Scene mang đúng danh tính đó | Scene bị thay hoặc đóng | Yêu cầu hủy nếu có; không áp dụng completion cũ |
| Bản lưu hồ sơ | Tài khoản hoặc profile | Phiên đã chọn đúng profile | Đăng xuất/đổi profile | Hoàn tất hoặc hủy công việc theo chính sách đã công bố |

Bảng không áp đặt một kiến trúc mạng hoặc cơ sở dữ liệu. Nó giúp thấy câu hỏi còn thiếu. Chẳng hạn, nếu nhiều người chơi cục bộ chọn các profile khác nhau, một dịch vụ “profile hiện tại” toàn cục có thể không đáp ứng được yêu cầu đó.

## 2. Chọn scope theo sự kiện nghiệp vụ, không theo độ tiện gọi

**Scope** là một phạm vi sở hữu và sử dụng có điểm bắt đầu–kết thúc rõ ràng. Scope không nhất thiết trùng với một node, class hoặc cấp thư mục.

Một mô hình phù hợp cho nguyên mẫu một người chơi là:

```mermaid
flowchart TD
    A["Ứng dụng: tùy chọn và backend âm thanh"] --> B["Phiên 1: sổ điểm và sự kiện phiên"]
    B --> C["Scene A: HUD và đăng ký âm báo"]
    B --> D["Scene B: HUD và đăng ký âm báo"]
    A --> E["Phiên 2: sổ điểm mới"]
    E --> F["Scene C: HUD và tác vụ riêng"]
    C --> G["Completion thuộc đúng lần mở Scene A"]
    F --> H["Completion thuộc đúng lần mở Scene C"]
```

Mũi tên trong sơ đồ là **sở hữu**, không phải lời gọi tới bất kỳ dịch vụ nào ở phía dưới. Phiên 1 và phiên 2 là hai thế hệ khác nhau; sơ đồ không yêu cầu chúng cùng hoạt động. Trong ví dụ mã, chỉ có một phiên và một scene hoạt động tại một thời điểm.

### Điểm kết thúc phải được định nghĩa trước

“Đóng phiên” có thể mang nghĩa khác nhau giữa các game:

- Game chơi một màn: kết quả màn đã được ghi nhận và người chơi về menu.
- Game có nhiều scene trong một lượt: đổi scene không kết thúc phiên.
- Chế độ hợp tác: một client rời phòng không nhất thiết kết thúc phiên của tất cả người chơi.
- Chế độ xem lại: hết mô phỏng trực tiếp nhưng bộ đọc replay có thể tiếp tục tồn tại trong scope khác.

Không nên dùng `OnDestroy`, `_exit_tree` hay một callback “mất kết nối” làm định nghĩa nghiệp vụ duy nhất. Hãy xác định scope kết thúc vì lý do gì, rồi ánh xạ sự kiện đó vào engine.

### Phụ thuộc dài–ngắn phải được xem riêng với quyền sở hữu

Một scene có thể giữ tham chiếu tới audio sống cùng ứng dụng, vì audio còn hiệu lực trong suốt thời gian scene dùng nó. Nhưng audio không nên giữ trực tiếp HUD của scene để hỏi vị trí phát hoặc cập nhật điểm vào một thời điểm bất kỳ.

Tình huống nguy hiểm là:

```text
audio sống cùng ứng dụng
    -> trường currentHud
        -> HUD thuộc scene cũ
            -> dữ liệu của phiên cũ
```

Một service dài hạn đã “bắt giữ” phụ thuộc ngắn hạn. Kể cả không crash, ứng dụng vẫn có thể cập nhật sai phiên hoặc giữ cả đồ thị đối tượng không còn cần thiết.

Trong .NET, tài liệu [Service lifetimes](https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection/service-lifetimes) mô tả transient, scoped và singleton, đồng thời cảnh báo việc lấy scoped service trực tiếp vào singleton. Khi chuyển tư duy đó sang game, phải tự định nghĩa scope ứng dụng, phiên và scene; một scope không tự trở thành “mỗi frame” hay “mỗi scene” chỉ vì ta dùng DI.

Có một ngoại lệ quan trọng: bộ điều phối sống lâu **được sở hữu** các scope con đang hoạt động. Điểm lắp ráp ứng dụng cần biết scope phiên hiện tại để đóng nó. Đây là quyền quản lý vòng đời rõ ràng, không phải việc gameplay dài hạn tùy tiện lấy dịch vụ con và lưu vô thời hạn. Khi scope con đóng, quan hệ sở hữu phải được gỡ hoặc chuyển trạng thái đã đóng.

## 3. Chọn cách cung cấp dịch vụ mà không che mất phụ thuộc

### Truyền tường minh tại điểm lắp ráp

Một điểm lắp ráp, thường được gọi là *composition root*, tạo các instance và nối chúng lại:

```javascript
const audio = createAudioBackend();
const session = createSession({ audio });
const scene = createScene({ scoreReader: session.readScore, audio });
```

Đoạn này chỉ minh họa đường truyền phụ thuộc, không phải chương trình hoàn chỉnh. Ưu điểm là người đọc chữ ký tạo scene biết scene cần gì. Khi kiểm thử, có thể truyền audio ghi nhận lời gọi thay cho thiết bị thật.

Không cần truyền “toàn bộ ứng dụng” chỉ để scene phát một âm báo. Một giao diện nhỏ như `playConfirmedCue(id)` có thể phù hợp hơn một đối tượng chứa cả tài khoản, mạng, lưu trữ và điều hướng.

### Registry và service locator

Registry tập trung có thể hữu ích ở ranh giới plugin, công cụ debug hoặc nơi engine khó hỗ trợ truyền phụ thuộc. Nhưng lời gọi như `Services.get("anything")` bên trong mọi hàm sẽ làm các yêu cầu của đối tượng bị ẩn.

Nếu dùng locator:

1. Giới hạn nơi được resolve, ưu tiên lúc tạo hệ thống thay vì trong mỗi thao tác gameplay.
2. Khai báo lỗi khi thiếu dịch vụ bắt buộc; không âm thầm thay bằng một implementation làm mất nghiệp vụ.
3. Quy định scope resolve và đối tượng nào được giữ kết quả.
4. Không đổi provider giữa chừng khi còn lệnh hoặc callback đang dựa vào instance cũ.
5. Không coi registry là chủ sở hữu tự động. Đăng ký một object chưa nói ai phải đóng object đó.

Chương [Service Locator của Robert Nystrom](https://github.com/munificent/game-programming-patterns/blob/master/book/service-locator.markdown) phân tích cách tách bên gọi khỏi implementation và nhấn mạnh dùng truy cập toàn cục một cách tiết chế. Trong bài này, truyền tường minh được chọn để dấu vết vòng đời dễ kiểm tra; không có yêu cầu phải viết một container DI tổng quát.

### Singleton lifetime khác singleton pattern

“Trong scope ứng dụng chỉ có một instance audio” là quyết định chia sẻ. Nó không bắt buộc class audio phải tự giữ một biến static duy nhất của toàn bộ tiến trình.

Một test có thể tạo hai ứng dụng độc lập, mỗi ứng dụng một audio riêng. Điều này hữu ích cho thử nghiệm cách ly hoặc nhiều cửa sổ. Nếu class tự dùng `Audio.Instance` toàn cục, hai test rất dễ can thiệp nhau, dù mỗi test đều “chỉ tạo một ứng dụng”.

### Bên mượn không tự đóng dịch vụ dùng chung

Nếu HUD nhận audio từ bên ngoài, HUD không tự gọi `audio.close()` khi nó bị hủy. HUD chỉ đóng những tài nguyên nó sở hữu: listener của chính nó, voice riêng được cấp bằng lease, timer hoặc tác vụ gắn với HUD.

Quy tắc là **đóng quyền sử dụng mình sở hữu, không đóng cả năng lực mọi người đang mượn**. Một dịch vụ có thể trả về lease với `release()`; trả lease không có nghĩa phá backend. Tài liệu [Dependency injection guidelines](https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection/guidelines) là một nguồn tham khảo về phân định chủ sở hữu cleanup với bên lấy dịch vụ. Ví dụ JavaScript dưới đây tự quản lý quyền đó, không dùng container của .NET.

## 4. Vòng đời còn bao gồm listener, công việc đang chờ và dữ liệu cũ

Một object đã ra khỏi cây scene vẫn có thể được callback giữ lại. Thu gom rác chỉ quyết định khi nào bộ nhớ không còn tham chiếu được giải phóng; nó không tự xác nhận callback có quyền ghi điểm.

### Giao thức đóng cần ít nhất ba trạng thái

```text
OPEN -> CLOSING -> CLOSED
```

- **OPEN:** nhận yêu cầu và đăng ký tài nguyên mới.
- **CLOSING:** ngừng nhận việc mới, đánh dấu vô hiệu trước khi gọi cleanup, thu hồi các quyền đã cấp.
- **CLOSED:** mọi lệnh sử dụng tiếp bị từ chối hoặc bỏ qua theo hợp đồng, đóng lần nữa không lặp tác dụng.

Đánh dấu vô hiệu trước giúp tránh lỗi tái nhập: cleanup hoặc observer gọi ngược lại đối tượng trong lúc nó đang bị đóng. Đây là một giao thức có thể kiểm tra; không chỉ là một biến `isDisposed` được đặt ở dòng cuối.

### Tắt tiếp nhận trước, thu hồi bên dùng trước backend

Với cấu trúc phụ thuộc đơn giản:

```text
app tạo audio -> phiên tạo bus -> scene đăng ký listener
```

Thứ tự đóng thường cần là:

```text
scene ngừng nhận completion
-> tháo listener scene
-> đóng bus phiên
-> đóng backend audio
```

Không dùng nguyên tắc “đảo thứ tự” như bùa hộ mệnh. Nó chỉ đúng nếu thứ tự tạo/đăng ký phản ánh đồ thị phụ thuộc. Một tác vụ cleanup bất đồng bộ có thể cần được chờ trước khi đóng backend; ví dụ dưới đây chỉ có cleanup đồng bộ. Trong hệ thống thật, hãy phân biệt `close()` với một `closeAsync()` trả về Promise và chốt cổng “đã đóng” sau khi quy trình cần thiết hoàn tất.

### Hủy yêu cầu là tối ưu, kiểm tra quyền áp dụng là bắt buộc

Một yêu cầu nạp dữ liệu có thể không hỗ trợ hủy hoặc đã hoàn tất ngay khi bên gọi bấm thoát. Vì vậy:

1. Ghi nhận scope/thế hệ phát sinh yêu cầu.
2. Yêu cầu hủy nếu API hỗ trợ.
3. Khi kết quả tới, kiểm tra lại quyền áp dụng.
4. Nếu hết quyền, không sửa scene hay phiên; nếu kết quả mang tài nguyên cần release, trả nó đúng chủ sở hữu.
5. Với lỗi, cũng không hiện hộp thoại lên scene khác chỉ vì lỗi thuộc yêu cầu cũ.

Ví dụ của bài dùng Promise điều khiển bằng tay thay cho I/O để kiểm chứng thứ tự. Nó không tạo request mạng hoặc tài nguyên GPU. Mỗi instance scene có scope riêng, nên scene B cùng nhãn với scene A vẫn không làm completion của A sống lại.

### Listener cũng là tài nguyên có chủ sở hữu

Một đăng ký thường giữ closure, mà closure có thể giữ HUD, scene và phiên. Hãy lưu hàm hủy đăng ký vào scope của bên nhận, và tháo nó khi bên nhận kết thúc.

Nếu dịch vụ dài hạn phát sự kiện, không có gì sai khi scene ngắn hạn đăng ký trong thời gian còn sống. Lỗi nằm ở việc không quy định quyền đăng ký và thời điểm gỡ, hoặc để chính dịch vụ dài hạn coi listener cũ là dependency vĩnh viễn.

## 5. Ví dụ hoàn chỉnh: hai scene chia sẻ điểm, hai phiên không chia sẻ điểm

### Hợp đồng của nguyên mẫu

Nguyên mẫu “Gói thư qua trạm” chỉ mô phỏng ranh giới dịch vụ, không vẽ game. Quy tắc:

- Ứng dụng sở hữu một audio giả lập và tùy chọn tắt âm.
- Ứng dụng chỉ có một phiên đang mở. Mở phiên mới đóng phiên cũ.
- Phiên sở hữu điểm, sổ mã nhận điểm và bus thông báo.
- Phiên chỉ có một scene đang mở. Mở scene mới đóng scene cũ nhưng giữ điểm.
- Scene có hai đăng ký: cập nhật HUD và phát âm báo. HUD khởi tạo từ snapshot của phiên.
- Nhận điểm cần mã khác rỗng và số nguyên an toàn từ 1 đến 100.
- Cùng mã và cùng số điểm trong một phiên là gửi lại; không cộng thêm. Cùng mã nhưng khác số điểm là xung đột; không chọn âm thầm một giá trị mới.
- Sau khi chờ Promise, scene chỉ chuyển yêu cầu vào phiên nếu cả hai còn mở.
- Tắt âm chỉ ảnh hưởng trình bày, không chặn điểm.
- Khi đóng scope, mọi cleanup còn lại đều được thử. Lỗi cleanup được gom và báo sau; không bỏ sót các mục đăng ký trước đó.

Sổ mã ở đây nằm trong RAM và chỉ có hiệu lực trong một phiên. Nó không cung cấp bảo đảm chống cấp trùng trên nhiều máy chủ hoặc sau khi tiến trình bị khởi động lại.

### Cách chạy

Lưu **toàn bộ** khối dưới thành `scope-demo.mjs`, rồi chạy `node scope-demo.mjs` bằng Node.js có hỗ trợ ES module và top-level `await`. Không cần package ngoài, thiết bị âm thanh, engine hoặc mạng. Các Promise điều khiển bằng tay giúp test “đến muộn” có kết quả xác định.

```javascript
import assert from "node:assert/strict";

class Scope {
  #phase = "open";
  #items = new Map();
  constructor(name, log) { this.name = name; this.log = log; }
  get alive() { return this.#phase === "open"; }
  get ownedCount() { return this.#items.size; }
  ensure() {
    if (!this.alive) throw new Error("CLOSED:" + this.name);
  }
  own(label, cleanup) {
    this.ensure();
    if (typeof cleanup !== "function") throw new TypeError("cleanup");
    const key = Symbol(label);
    let released = false;
    const release = () => {
      if (released) return false;
      released = true;
      this.#items.delete(key);
      this.log.push("release:" + this.name + "/" + label);
      cleanup();
      return true;
    };
    this.#items.set(key, release);
    return release;
  }
  close() {
    if (!this.alive) return false;
    this.#phase = "closing";
    this.log.push("close:" + this.name);
    const errors = [];
    for (const release of [...this.#items.values()].reverse()) {
      try { release(); } catch (error) { errors.push(error); }
    }
    this.#phase = "closed";
    this.log.push("closed:" + this.name);
    if (errors.length) throw new AggregateError(errors, this.name);
    return true;
  }
}

function makeBus(log) {
  const listeners = new Set();
  return {
    on(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    emit(event) {
      for (const fn of [...listeners]) {
        if (!listeners.has(fn)) continue;
        try { fn(event); }
        catch { log.push("observer-error"); }
      }
    },
    clear() { listeners.clear(); },
    get count() { return listeners.size; }
  };
}

function makeAudio(log) {
  let open = true;
  let muted = false;
  let played = 0;
  return {
    setMuted(value) {
      if (!open) throw new Error("AUDIO_CLOSED");
      if (typeof value !== "boolean") throw new TypeError("muted");
      muted = value;
    },
    play(id) {
      if (!open) throw new Error("AUDIO_CLOSED");
      if (!muted) { played++; log.push("sound:" + id); }
    },
    snapshot() { return { open, muted, played }; },
    close() { open = false; log.push("audio-closed"); }
  };
}

function validRequest(id, points) {
  return typeof id === "string" && id.length > 0 &&
    Number.isSafeInteger(points) && points > 0 && points <= 100;
}

function makeSession(sessionId, audio, log) {
  const life = new Scope("session:" + sessionId, log);
  const bus = makeBus(log);
  life.own("events", () => bus.clear());
  let score = 0;
  const receipts = new Map();
  let active = null;
  let sceneSerial = 0;

  function award(id, points) {
    if (!life.alive) return { kind: "ignored-session" };
    if (!validRequest(id, points)) return { kind: "invalid" };
    if (receipts.has(id)) {
      return { kind: receipts.get(id) === points ? "duplicate" : "conflict" };
    }
    if (!Number.isSafeInteger(score + points)) return { kind: "invalid" };
    score += points;
    receipts.set(id, points);
    const event = Object.freeze({ sessionId, id, points, total: score });
    bus.emit(event);
    return { kind: "awarded", total: score };
  }

  function openScene(label) {
    life.ensure();
    if (typeof label !== "string" || !label) throw new TypeError("scene");
    if (active) active.close();
    const serial = ++sceneSerial;
    const scene = new Scope("scene:" + sessionId + "/" + serial, log);
    let hud = score;
    scene.own("hud", bus.on(event => { hud = event.total; }));
    scene.own("sound", bus.on(event => { audio.play(event.id); }));
    let record;
    const close = life.own("scene:" + serial, () => {
      if (active === record) active = null;
      scene.close();
    });
    const api = Object.freeze({
      label,
      close,
      inspect: () => ({ open: scene.alive, hud }),
      async deliver(id, points, barrier = Promise.resolve()) {
        const completion = Promise.resolve(barrier);
        if (!scene.alive || !life.alive) {
          completion.catch(() => {});
          return { kind: "ignored-scene" };
        }
        if (!validRequest(id, points)) {
          completion.catch(() => {});
          return { kind: "invalid" };
        }
        try { await completion; }
        catch {
          return { kind: scene.alive && life.alive ? "load-failed" : "ignored-scene" };
        }
        if (!scene.alive || !life.alive) return { kind: "ignored-scene" };
        return award(id, points);
      }
    });
    record = { api, close };
    active = record;
    return api;
  }

  return {
    api: {
      id: sessionId,
      openScene,
      inspect: () => ({
        open: life.alive, score, listeners: bus.count,
        sceneLabel: active?.api.label ?? null,
        owned: life.ownedCount
      })
    },
    close: () => life.close()
  };
}

function createApp(log = []) {
  const life = new Scope("app", log);
  const audio = makeAudio(log);
  life.own("audio", () => audio.close());
  let active = null;
  let sessionSerial = 0;
  return Object.freeze({
    setMuted(value) { life.ensure(); audio.setMuted(value); },
    startSession() {
      life.ensure();
      if (active) active.close();
      const id = ++sessionSerial;
      const session = makeSession(id, audio, log);
      let record;
      const close = life.own("session:" + id, () => {
        if (active === record) active = null;
        session.close();
      });
      const api = Object.freeze({ ...session.api, close });
      record = { api, close };
      active = record;
      return api;
    },
    inspect: () => ({
      open: life.alive, owned: life.ownedCount,
      audio: audio.snapshot(), sessionId: active?.api.id ?? null
    }),
    close: () => life.close()
  });
}

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

const log = [];
const app = createApp(log);
const first = app.startSession();
const roomA = first.openScene("A");
assert.deepEqual(await roomA.deliver("R1", 10), { kind: "awarded", total: 10 });
assert.equal(first.inspect().listeners, 2);

const late = deferred();
const pending = roomA.deliver("R2", 20, late.promise);
const roomB = first.openScene("B");
assert.equal(roomA.inspect().open, false);
assert.equal(roomB.inspect().hud, 10);
assert.equal(first.inspect().listeners, 2);
late.resolve();
assert.equal((await pending).kind, "ignored-scene");
assert.equal(first.inspect().score, 10);
assert.equal((await roomB.deliver("R1", 10)).kind, "duplicate");
assert.equal((await roomB.deliver("R1", 11)).kind, "conflict");

app.setMuted(true);
assert.equal((await roomB.deliver("R2", 20)).kind, "awarded");
assert.equal(first.inspect().score, 30);
assert.equal(roomB.inspect().hud, 30);
assert.equal(app.inspect().audio.played, 1);

const afterSession = deferred();
const oldRequest = roomB.deliver("R3", 30, afterSession.promise);
const second = app.startSession();
const roomC = second.openScene("C");
afterSession.resolve();
assert.equal((await oldRequest).kind, "ignored-scene");
assert.equal(first.inspect().open, false);
assert.equal(first.inspect().listeners, 0);
assert.equal(second.inspect().score, 0);
assert.equal(app.inspect().audio.muted, true);
assert.equal((await roomC.deliver("R1", 5)).kind, "awarded");
assert.equal(second.inspect().score, 5);
assert.equal(app.inspect().audio.played, 1);

app.setMuted(false);
const failed = deferred();
const failedRequest = roomC.deliver("R2", 7, failed.promise);
failed.reject(new Error("simulated load"));
assert.equal((await failedRequest).kind, "load-failed");
assert.equal(second.inspect().score, 5);
assert.equal((await roomC.deliver("R2", 7)).kind, "awarded");
assert.equal(second.inspect().score, 12);
assert.equal(app.inspect().audio.played, 2);

const afterApp = deferred();
const lastRequest = roomC.deliver("R3", 2, afterApp.promise);
app.close();
afterApp.resolve();
assert.equal((await lastRequest).kind, "ignored-scene");
assert.equal(second.inspect().listeners, 0);
assert.deepEqual(app.inspect(), {
  open: false, owned: 0,
  audio: { open: false, muted: false, played: 2 }, sessionId: null
});
assert.equal(app.close(), false);
assert.throws(() => app.startSession(), /CLOSED:app/);
assert.throws(() => first.openScene("D"), /CLOSED:session/);

const audioEnd = log.indexOf("audio-closed");
assert(audioEnd > log.lastIndexOf("closed:session:2"));
assert(log.indexOf("release:scene:2/1/sound") < audioEnd);

const isolated = createApp([]);
const isolatedScene = isolated.startSession().openScene("alone");
assert.equal((await isolatedScene.deliver("R1", 1)).kind, "awarded");
assert.equal(isolated.inspect().audio.played, 1);
isolated.close();

const cleanupLog = [];
const scope = new Scope("test", cleanupLog);
const order = [];
scope.own("first", () => order.push("first"));
scope.own("bad", () => { order.push("bad"); throw new Error("cleanup"); });
scope.own("last", () => order.push("last"));
assert.throws(() => scope.close(), AggregateError);
assert.deepEqual(order, ["last", "bad", "first"]);
assert.equal(scope.alive, false);
assert.equal(scope.ownedCount, 0);
assert.equal(scope.close(), false);
console.log("PASS: app/session/scene scopes, stale completions and cleanup");
console.log("Final score=12; sounds=2; listeners=0; app closed");
```

Kết quả cuối mong đợi:

```text
PASS: app/session/scene scopes, stale completions and cleanup
Final score=12; sounds=2; listeners=0; app closed
```

Các dòng `assert` là cổng kiểm tra. Nếu một điều kiện không khớp, chương trình phải thất bại thay vì vẫn in `PASS`. Âm thanh chỉ được đếm và ghi log; kết quả này không xác nhận driver âm thanh hoặc tích hợp scene của một engine.

### Đọc dấu vết theo ranh giới

| Mốc | Phiên/scene còn quyền nhận | Điểm của phiên đang xem | Âm đã phát trong app | Điều cần thấy |
| --- | --- | ---: | ---: | --- |
| A nhận R1 = 10 | Phiên 1/A | 10 | 1 | Hai listener của A hoạt động |
| Đổi sang B, R2 cũ của A tới | Phiên 1/B | 10 | 1 | R2 cũ bị bỏ; B đọc được snapshot 10 |
| B gửi lại R1 = 10 | Phiên 1/B | 10 | 1 | Không có sự kiện thưởng mới |
| Tắt âm, B nhận R2 = 20 | Phiên 1/B | 30 | 1 | HUD đổi dù không có âm |
| Mở phiên 2/C | Phiên 2/C | 0 | 1 | Tắt âm vẫn giữ; sổ điểm là bản mới |
| C nhận R1 = 5 | Phiên 2/C | 5 | 1 | Mã R1 thuộc scope phiên 2, không bị sổ phiên 1 chặn |
| Lần nạp R2 lỗi rồi thử lại thành công | Phiên 2/C | 12 | 2 | Lỗi không ghi mã thưởng; thử lại hợp lệ được nhận |
| Đóng app, R3 cũ tới | Không còn scope mở | 12 là snapshot chẩn đoán của phiên 2 | 2 | Không phát âm, không cộng điểm, listener về 0 |

Giá trị 12 sau khi đóng là dữ liệu chẩn đoán còn đọc được trong đối tượng mà test đang giữ, không phải một phiên còn nhận lệnh. Sự khác biệt giữa **còn tham chiếu trong RAM** và **còn quyền sử dụng** là chủ đích của ví dụ.

### Năm quyết định thiết kế đáng chú ý

**1. App không làm sổ điểm.** App tạo và đóng phiên, nhưng không tự sửa điểm. Nó giữ một quan hệ sở hữu chủ động với phiên hiện hành. Khi phiên đóng, mục sở hữu đó được gỡ bằng hàm `close` trả từ `own`.

**2. Scene không được đưa thẳng vào audio.** Audio không biết HUD hoặc session. Scene đăng ký một observer sống ngắn để gọi `audio.play`; việc gỡ observer nằm trong scope scene. Nếu backend được thay bằng một đối tượng giả lập khác có cùng hợp đồng, luật nhận điểm không phải thay.

**3. Các đăng ký cũ không tích lũy trong cha.** Hàm release xóa chính nó khỏi Map của scope trước khi chạy cleanup. Đổi scene nhiều lần không để hàng nghìn disposer của scene đã đóng nằm chờ tới cuối phiên. Giữ cả danh sách closure cũ tới cuối app có thể vẫn giữ các object liên quan, dù mỗi disposer sau này là idempotent.

**4. Luật được chốt trước trình bày.** Phiên ghi điểm và mã đã nhận trước khi phát sự kiện. `makeBus` cô lập lỗi observer để một lỗi âm thanh không khiến bên gọi hiểu rằng nghiệp vụ chưa xảy ra rồi thử lại như mới. Đây là chính sách của ví dụ, không phải lý do bỏ qua lỗi: `observer-error` phải có dấu vết để debug.

**5. Tắt quyền trước khi giải phóng.** Khi scope đóng, `alive` trở thành false trước lượt cleanup đầu tiên. Completion đang chờ giữ scope gốc, không hỏi “scene hiện tại” từ app rồi ghi vào scene mới. Các scene được tạo lại cùng nhãn vẫn là instance và scope khác.

### Những giới hạn không nên che đi

- Ví dụ chạy trên một luồng JavaScript; nó không làm cho dịch vụ tự nhiên an toàn khi nhiều thread gọi đồng thời.
- Không có rollback dữ liệu đã ghi vào hệ thống bên ngoài. Đóng scope không thu hồi một giao dịch đã commit.
- `Scope.close()` thử mọi cleanup đồng bộ và báo `AggregateError`. Nó đánh dấu một cleanup đã được gọi trước khi thực thi, nên **không tự retry cleanup lỗi**. Tài nguyên thật cần giao thức sửa lỗi riêng nếu cleanup có thể thất bại.
- Số receipt trong một phiên tăng theo số lần nhận hợp lệ. Game dài hạn cần chính sách lưu trữ/dung lượng, không xóa tùy tiện khi vẫn cần chống gửi lại.
- Listener có thể bị tháo trong lượt phát. Bus kiểm tra nó còn trong Set trước khi gọi. Thay đổi semantics này trong dự án thật phải đi cùng test thứ tự và tái nhập.
- Promise đã được bên gọi tạo trước khi lệnh bị từ chối sớm vẫn được gắn xử lý rejection để không để lỗi đến muộn thành rejection không được xử lý. Việc này không hủy I/O đã khởi động; mẫu chỉ bỏ kết quả không còn quyền áp dụng.
- Mẫu không có persistence, auth hay mạng. Mã yêu cầu trong test là dữ kiện nội bộ đáng tin trong nguyên mẫu, không là quyền cấp thưởng cho client thật.

## 6. Đưa thiết kế vào engine và dự án có nhiều chế độ chơi

### Ánh xạ vai trò trước, callback sau

| Vai trò trong ví dụ | Vị trí có thể dùng trong engine | Hợp đồng vẫn phải giữ |
| --- | --- | --- |
| Điểm lắp ráp app | Entry scene, bootstrap hoặc hệ thống ứng dụng | Chỉ tạo một graph mong muốn cho một app instance |
| Scope phiên | Đối tượng quản lý trận/lượt chơi do bootstrap sở hữu | Chơi lại tạo thế hệ mới, không chỉ đổi HUD |
| Scope scene | Root/presenter của scene hoặc một lớp điều phối riêng | Tháo đăng ký và vô hiệu completion khi rời |
| Audio dùng chung | Backend ứng dụng hoặc một lớp bọc API engine | Không sở hữu ngược HUD; bên mượn không đóng cả backend |
| Snapshot chẩn đoán | Dữ liệu thuần được copy từ trạng thái | Không dùng snapshot như quyền ghi ngược vào mô phỏng |

Trong Godot, [Autoload](https://docs.godotengine.org/en/stable/tutorials/scripting/singletons_autoload.html) giúp một node tồn tại ngoài các scene được thay đổi. Tính chất đó có thể phù hợp cho bootstrap hoặc tùy chọn xuyên scene, nhưng không tự chia dữ liệu thành từng phiên. Tài liệu cũng phân biệt Autoload với singleton pattern bảo đảm chỉ một instance; không nên suy ra vòng đời nghiệp vụ chỉ từ cách truy cập tên toàn cục.

Nếu dùng một Autoload để sở hữu phiên hiện tại, vẫn cần quy trình tạo–đóng phiên con và không đặt sổ điểm của phiên cũ ở nơi sống vô hạn. Cũng không chuyển nguyên `close()` của mô hình sang lệnh hủy node Autoload. Quy trình dọn node phải theo tài liệu và callback của đúng engine.

Ở engine khác, tên hệ thống tồn tại qua level, world hoặc map có thể khác nhau. Trước khi gắn dịch vụ vào đó, kiểm tra:

1. Có một instance cho ứng dụng, world, người chơi cục bộ hay màn chơi?
2. Khi đổi map, object nào thật sự sống tiếp?
3. Chế độ chạy nhiều world trong editor có chia sẻ static không?
4. Callback kết thúc có chạy khi dừng đột ngột, reload script hoặc lỗi import không?
5. Dịch vụ có đang giữ asset/scene của thế hệ đã đóng không?

Đây là câu hỏi kiểm chứng cụ thể, không phải giả định engine nào cũng có các scope tương đương nhau.

### Cấu hình, reset và restart là ba thao tác khác nhau

- **Đổi cấu hình:** có thể chỉ thay âm lượng, không tạo lại session.
- **Reset dữ liệu:** đặt lại một phần dữ liệu đang sở hữu; phải quy định observer, receipt và tác vụ đang chờ xử lý thế nào.
- **Restart scope:** đóng thế hệ cũ và tạo graph mới.

Trong demo, `startSession()` là restart scope. Nó không làm `score = 0` trong một singleton đang giữ cùng bus và cùng callback. Nếu một game cho phép thử lại màn nhưng giữ tiến độ chiến dịch, cần tách scope màn/lượt khỏi scope chiến dịch thay vì dùng một nút reset chung.

### Chế độ headless hoặc không có thiết bị đầu ra

Đừng dùng một audio không tồn tại làm lý do để luật không thể kiểm thử. Có thể đưa vào implementation ghi log hoặc không phát âm, với tên và chính sách rõ ràng. Nhưng một dịch vụ nghiệp vụ bắt buộc như sổ điểm không nên bị thay bằng “null service” rồi để người dùng tưởng điểm đã được lưu.

Sự khác biệt nằm ở hợp đồng: bỏ một hiệu ứng âm tùy chọn có thể là chế độ hỗ trợ, còn làm mất cập nhật trạng thái đã xác nhận là lỗi chức năng.

### Khi startup thất bại giữa chừng

Nếu tạo backend A thành công rồi tạo B thất bại, A vẫn cần được đóng. Một điểm lắp ráp thật thường dùng cấu trúc `try/finally` hoặc scope tạm: đăng ký cleanup ngay sau mỗi lần acquire thành công, chỉ công bố graph khi đã sẵn sàng.

Nếu khởi tạo có Promise, không công bố dịch vụ “đã sẵn sàng” trước khi cổng readiness đạt. Phải xử lý cả tình huống app đóng trong lúc khởi tạo: kết quả tới sau cần được release, không tự đăng ký vào scope đã đóng. Đây là phần mở rộng cần thiết cho engine thật, không phải tính năng mà demo đồng bộ đã kiểm chứng.

## Lỗi thường gặp và cách sửa

### Chẩn đoán bằng đồ thị sở hữu và dấu vết vòng đời

Khi xuất hiện lỗi sau đổi màn hoặc chơi lại, không chỉ tìm một câu lệnh truy cập null. Hãy ghi tối thiểu:

```text
appInstance, sessionGeneration, sceneGeneration,
requestId, serviceInstanceId, ownerScope,
createdAt, closeRequestedAt, cleanupFinishedAt, completionDecision
```

Không nhất thiết dùng timestamp thực cho mọi test. Một bộ đếm thứ tự cũng đủ chứng minh “callback tới sau khi quyền đã bị thu hồi”. Không ghi token đăng nhập, nội dung nhạy cảm hay dữ liệu người chơi ngoài mục đích debug cần thiết.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Rời màn rồi HUD cũ vẫn đổi | Bus phiên còn giữ listener của scene cũ, nên closure giữ HUD và nhận sự kiện ngoài vòng đời | Scope bên nhận phải giữ hàm unsubscribe; đóng scene tháo listener và test số listener trở về mức nền |
| Chơi lại vẫn nhận completion cũ | Callback chỉ so tên scene hoặc hỏi scene hiện tại, nên kết quả của thế hệ cũ có thể ghi vào phiên mới | Giữ scope/ticket gốc; kiểm tra quyền lại ngay trước khi ghi và bỏ kết quả không còn đúng thế hệ |
| Vừa mở scene là điểm về 0 | State của cả phiên bị đặt vào scene, nên thay scene cũng thay sổ điểm ngoài ý định | Đặt sổ điểm ở scope phiên; HUD mới khởi tạo bằng snapshot rồi mới nghe thay đổi |
| Thoát menu làm mất âm ở mọi nơi | Bên mượn tự đóng backend dùng chung, làm những bên còn sống mất năng lực đầu ra | Chỉ release listener/voice/lease của mình; để chủ app đóng backend sau các bên dùng |
| Hai cửa sổ hoặc hai test can thiệp | Static/locator chia sẻ trạng thái ngoài app instance, khiến reset ở bên này tác động bên kia | Lắp graph riêng cho từng app, truyền dịch vụ cần thiết và kiểm tra hai app với cùng mã yêu cầu |
| Đổi scene liên tục làm bộ nhớ tăng | Disposer đã chạy vẫn nằm trong danh sách cha, giữ closure và dữ liệu của các scene cũ | Gỡ mục sở hữu ngay khi release; theo dõi cả listener và ownedCount sau hàng trăm lần đổi scene |
| Cleanup đầu tiên lỗi làm bỏ sót phần còn lại | Vòng thu hồi fail-fast dừng trước các tài nguyên khác, để chúng còn mở mà scope đang bị đóng | Tắt quyền trước; thử mọi cleanup, gom lỗi rồi báo; thiết kế riêng cách khắc phục tài nguyên chưa thu hồi |
| Lỗi âm thanh khiến bên gọi thử cấp điểm lại | Luật và observer bị coi là một giao dịch, nên lỗi trình bày bị hiểu là nghiệp vụ chưa commit | Chốt điểm/receipt trước; cô lập observer và ghi log; gửi lại cùng mã phải theo kết quả đã commit |

Một quy trình điều tra có thể lặp lại:

1. Bắt đầu từ một app sạch và ghi danh tính scope.
2. Mở scene A, phát sinh đúng một tác vụ chưa hoàn tất.
3. Đổi scene hoặc restart phiên theo một bước rõ ràng.
4. Hoàn tất tác vụ cũ rồi đọc **cả state lẫn đầu ra**.
5. Kiểm tra số listener và mục sở hữu, không chỉ ảnh chụp màn hình.
6. Chạy lại chuỗi nhiều lần để phân biệt rò vòng đời với allocation tạm.

Không lấy “đã qua một lần đổi scene” làm bằng chứng rằng mọi cách đóng đều đúng. Đường thoát bình thường, lỗi tải, đóng app và chuyển profile có thể có các điểm kết thúc khác nhau.

## Bài thực hành

### Bài 1. Gán phạm vi cho một game đi qua hai khu

Game có menu, khu rừng và khu phố. Một lượt đi từ rừng sang phố giữ số thư đã giao. Chơi lại lượt đặt số thư về 0. Tắt âm phải được giữ qua hai lượt nhưng không bắt buộc lưu qua lần thoát ứng dụng.

Hãy lập bảng cho bốn mục: tùy chọn tắt âm, sổ thư đã giao, HUD của khu rừng và tác vụ nạp chỉ dẫn của khu rừng. Với mỗi mục, ghi chủ sở hữu, điểm đóng và điều phải xảy ra khi sang phố.

### Bài 2. Đọc dấu vết completion và gửi lại

Bắt đầu app mới, âm đang bật. Phiên S1 có scene A:

1. A nhận R1, 8 điểm.
2. A bắt đầu chờ R2, 5 điểm.
3. Chuyển sang B.
4. R2 của A hoàn tất.
5. B gửi R1, 8 điểm.
6. B gửi R1, 9 điểm.
7. B gửi R2, 5 điểm bằng yêu cầu mới đã sẵn sàng.

Theo hợp đồng demo, ghi kết quả từng bước, điểm cuối, HUD của B, số âm và số listener của S1. Không gọi tất cả trường hợp bị bỏ qua là “lỗi nạp”.

### Bài 3. Thứ tự thu hồi và cleanup lỗi

Một scope đăng ký theo thứ tự: kết nối đầu ra, subscription HUD, timer. Khi đóng, timer ném lỗi sau khi ghi log; subscription có thể tháo bình thường; kết nối đầu ra cũng có thể đóng bình thường.

Hãy nêu thứ tự thực thi, trạng thái sau close, kết quả của close lần hai và điều còn cần xử lý ngoài cơ chế gom lỗi. Giải thích vì sao chỉ đặt cờ closed sau cleanup cuối cùng là nguy hiểm nếu timer gọi ngược vào scope.

### Bài 4. Nạp asset theo thế hệ và thu hồi lease

Đây là tình huống độc lập với chương trình điểm. App có một backend âm thanh dùng chung còn mở. Khi mở một scene, bộ điều phối tạo một scope mới ở trạng thái **đang chuẩn bị**; scene chỉ được công bố **ready** sau khi có atlas và gắn đủ hai listener. Loader không hủy được, mỗi lần hoàn tất chỉ gọi một lần và trả một lease riêng; mỗi lease có thao tác release an toàn khi gọi lại. Hủy scene không đóng backend audio.

Thực hiện lần lượt:

1. Mở scene nhãn `Rừng`, thế hệ V1, bắt đầu tải L1; chưa có listener.
2. Trước khi L1 xong, rời V1 và mở lại cùng nhãn `Rừng`, thế hệ V2, bắt đầu L2.
3. L2 thành công, trả lease Q2; đăng ký HUD rồi audio đều thành công, sau đó công bố V2 ready.
4. L1 thành công muộn, trả lease Q1.
5. Rời V2; sau đó gọi đóng V2 thêm một lần.

Hãy lập bảng cho từng mốc: scene nào ready, số listener còn sống, số lần thực sự release Q1/Q2 và backend audio còn mở không. Viết giả mã tiếp nhận kết quả và dọn tài nguyên sao cho không rò Q1, không công bố V1 và không đóng audio dùng chung. Xét thêm một nhánh **thay thế bước 3**: Q2 đã nhận và listener HUD đã gắn, nhưng đăng ký audio ném lỗi trước khi công bố ready. Đưa ra ít nhất bốn ca nghiệm thu để bảo vệ hai đường này. Không cần triển khai loader hoặc engine thật.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Mục | Chủ sở hữu | Điểm đóng | Khi sang phố |
| --- | --- | --- | --- |
| Tắt âm | App instance | Thoát app | Giữ giá trị |
| Sổ thư | Lượt/phiên | Chơi lại hoặc kết thúc lượt theo luật | Giữ số thư |
| HUD rừng | Scene rừng | Rời rừng | Tháo listener và không vẽ tiếp |
| Tải chỉ dẫn rừng | Lần mở scene rừng | Scene rừng đóng | Hủy nếu có; kết quả muộn không được áp dụng |

Khu phố cần HUD mới đọc snapshot của sổ thư, không mượn HUD rừng còn giữ trong biến toàn cục. Nếu tác vụ tải trả về asset có lease, kết quả bị bỏ vẫn cần trả lease theo hợp đồng của loader; demo Promise không có asset chưa kiểm tra phần đó.

**Bài 2.**

| Bước | Kết quả cần nhận | Điểm S1 | Số âm đã phát |
| --- | --- | ---: | ---: |
| 1 | awarded | 8 | 1 |
| 2 | Chưa chốt, đang đợi | 8 | 1 |
| 3 | A đóng, B khởi tạo HUD = 8 | 8 | 1 |
| 4 | ignored-scene | 8 | 1 |
| 5 | duplicate | 8 | 1 |
| 6 | conflict | 8 | 1 |
| 7 | awarded | 13 | 2 |

HUD B cuối là 13. S1 có 2 listener của B, không phải 4 listener cộng dồn của A và B. R2 cũ chưa đi qua `award`, nên nó chưa chiếm receipt trong phiên; lần sẵn sàng của B có thể nhận R2. Nếu yêu cầu cũ đã commit trước khi scene đóng, phải theo receipt của commit đó, không dùng quy tắc “hủy scene = chưa từng có giao dịch”.

**Bài 3.** Thứ tự là timer → subscription HUD → kết nối đầu ra, theo thứ tự ngược đăng ký của scope mẫu. Lỗi timer được lưu; các cleanup còn lại vẫn được thử. Cuối lượt, scope không nhận việc mới, danh sách sở hữu rỗng và close ném `AggregateError`. Close lần hai trả false và không gọi lại timer.

Điều này không chứng minh timer đã thu hồi tài nguyên thành công. Người sở hữu cần log/cảnh báo và một chính sách sửa lỗi thích hợp nếu tài nguyên thật còn mở; không tự retry thao tác không biết có an toàn hay không. Đánh dấu `CLOSING` trước vòng thu hồi chặn việc timer đăng ký thêm hoặc phát sinh công việc mới vào graph đang tan rã.


**Bài 4.** Trên đường thành công:

| Mốc sau xử lý | Scene ready | Listener sống | Số release Q1 | Số release Q2 | Audio app |
| --- | --- | ---: | ---: | ---: | --- |
| 1 | Không | 0 | 0 | 0 | Mở |
| 2 | Không; V1 đã hết quyền | 0 | 0 | 0 | Mở |
| 3 | Chỉ V2 | 2 | 0 | 0 | Mở |
| 4 | Chỉ V2 | 2 | 1 | 0 | Mở |
| 5, lần đóng đầu | Không | 0 | 1 | 1 | Mở |
| 5, đóng lại | Không | 0 | 1 | 1 | Mở |

Ở mốc 2, Q1 chưa tồn tại nên chưa thể release; phải giữ handler xử lý kết quả đến muộn. Cùng nhãn `Rừng` không trao lại quyền cho V1. Q2 thuộc V2, không thuộc V1 và cũng không thuộc audio backend. Hai lần tải có thể dùng chung dữ liệu atlas bên dưới nhưng hai lease vẫn là hai quyền cần trả riêng.

Một giả mã hợp lệ, trong môi trường một luồng và không chèn `await` trong đoạn lắp ráp, là:

```text
khi mở scene:
    tạo scope V ở trạng thái chuẩn bị, ready = false
    lưu V là thế hệ hiện hành của bộ điều phối
    gắn handler thành công và thất bại cho lần tải thuộc V

khi tải thuộc V thành công với lease Q:
    nếu V đã hết quyền hoặc không còn là thế hệ hiện hành:
        release Q; không công bố scene; kết thúc handler
    đăng ký release Q vào scope V ngay khi nhận quyền sở hữu
    thử:
        gắn HUD; đăng ký unsubscribe HUD ngay khi gắn thành công
        gắn audio observer; đăng ký unsubscribe ngay khi gắn thành công
        công bố V ready
    nếu một bước lắp ráp lỗi:
        giữ ready = false; thu hồi quyền công bố của V
        đóng scope V, thử mọi cleanup đã đăng ký
        ghi lỗi lắp ráp và lỗi cleanup, nếu có

khi rời V:
    bỏ công bố ready và tắt quyền nhận kết quả trước khi cleanup
    đóng scope V: audio observer -> HUD -> lease
    không đóng audio backend của app
```

Giả mã giả định thao tác ghi một cleanup vào scope không thất bại sau khi đã cấp quyền. Nếu API thực tế cho phép lỗi ở khoảng đó, mã khởi tạo phải giữ một chốt chuyển quyền và tự release Q khi đăng ký sở hữu thất bại. Nếu lắp ráp có thêm `await` hoặc callback tái nhập, kiểm tra thế hệ lại trước công bố; không suy ra tính nguyên khối từ thứ tự các dòng mã.

Với nhánh lỗi thay bước 3, chưa có scene nào ready. Q2 đã thuộc scope V2 nên đóng V2 tháo listener HUD rồi release Q2 một lần; không có listener audio để tháo. Khi L1 tới sau đó, Q1 cũng được release một lần. Audio app vẫn mở. Ghi lỗi setup không đồng nghĩa đã có scene sẵn sàng, và một lần retry phải dùng một scope/thế hệ khởi tạo mới.

Các ca nghiệm thu: (a) tải V1 đến sau khi V2 ready: Q1 được trả và V2 giữ nguyên; (b) lỗi đăng ký audio sau HUD: HUD được tháo, Q2 được trả, ready luôn false; (c) rời scene trước mọi kết quả rồi loader thành công: không thêm listener, lease tới sau vẫn được trả; (d) đóng hai lần: không tăng số release hoặc unsubscribe; (e) loader reject sau khi scene đóng: có handler lỗi nhưng không hiện lỗi lên scene mới; (f) hai lần mở cùng nhãn: chỉ thế hệ hiện hành được công bố. Chỉ khi chính app đóng mới xét thu hồi backend dùng chung sau các scope con.

</details>

## Câu hỏi tự kiểm tra

1. Một dịch vụ chỉ có một instance trong mỗi app có bắt buộc phải dùng biến static toàn tiến trình không? Vì sao?
2. Tại sao một scope phiên không tự tương đương với scope DI của web request hoặc với một node trong engine?
3. Khi audio sống cùng app còn HUD sống cùng scene, bên nào giữ unsubscribe và vì sao quan hệ đăng ký vẫn có thể làm rò HUD?
4. Vì sao yêu cầu hủy tác vụ không thay thế được kiểm tra scope ngay trước khi áp dụng completion?
5. Hai scene cùng nhãn và một mã nhận điểm giống nhau ở hai phiên mới có được xem là cùng danh tính không? Phải dùng những ranh giới nào?
6. Nếu cleanup ném lỗi nhưng scope đã đóng và danh sách sở hữu rỗng, có thể kết luận tài nguyên bên ngoài đã thu hồi thành công không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Không. Điểm lắp ráp có thể tạo đúng một instance cho mỗi app và truyền nó cho các bên dùng. Static toàn tiến trình làm phạm vi rộng hơn app, khiến hai cửa sổ hoặc test độc lập dễ chia sẻ nhầm state.
2. Scope phải bám vào sự kiện bắt đầu/kết thúc và quyền sở hữu nghiệp vụ. Một phiên có thể đi qua nhiều scene hoặc không có request web; tên lifetime của framework chỉ cung cấp cơ chế để hiện thực scope đã chọn, không tự định nghĩa nó.
3. Bên nhận ngắn hạn, tức scope scene/HUD, phải giữ và gọi unsubscribe khi đóng. Bus sống lâu có thể giữ closure trỏ về HUD; bỏ HUD khỏi cây scene không tự tháo closure đó hoặc tắt quyền nhận thông báo.
4. Hủy có thể không được hỗ trợ, tới quá muộn hoặc chỉ ngừng chờ mà không ngừng công việc bên dưới. Completion phải kiểm tra đúng scope/thế hệ trước khi ghi; tài nguyên trả về muộn vẫn cần release theo hợp đồng của nó.
5. Không. Nhãn chỉ là tên hiển thị; mỗi lần mở có scene generation riêng. Receipt thuộc đúng phiên: cùng mã trong một phiên đi theo chính sách duplicate/conflict, còn phiên mới có sổ riêng; callback cũ không được nhảy sang phiên mới chỉ vì tên hoặc mã trùng.
6. Không. Scope chỉ chứng minh nó đã tắt quyền và đã thử các cleanup theo chính sách, không chứng minh thao tác thất bại đã hoàn tất ở backend. Cần log, đối soát và chính sách khắc phục riêng; retry mù có thể tạo tác dụng lặp.

</details>

## Checklist nghiệm thu dịch vụ và vòng đời

- [ ] Ghi rõ ai dùng chung instance nào ở app, phiên và scene; không chỉ ghi tên `Manager`.
- [ ] Điểm và receipt của phiên giữ qua đổi scene nhưng được thay khi bắt đầu phiên mới.
- [ ] HUD mới đọc snapshot đúng phiên trước khi nghe sự kiện; HUD cũ không còn thay đổi.
- [ ] Mỗi listener, timer và lease có một chủ sở hữu cleanup xác định.
- [ ] Đóng scope tắt quyền nhận trước cleanup, và đóng lần hai không lặp tác dụng.
- [ ] Scope đã release được gỡ khỏi danh sách sở hữu cha; đổi scene nhiều lần không tích lũy disposer.
- [ ] Completion thành công và thất bại đến muộn đều được gắn handler và không tác động scene/thế hệ kế tiếp.
- [ ] Kết quả nạp trả tài nguyên sau khi hết quyền vẫn release đúng lease, không công bố scene cũ.
- [ ] Bên mượn không đóng backend dùng chung; thứ tự đóng con trước backend đã được kiểm tra.
- [ ] Cleanup lỗi không ngăn các cleanup còn lại; giới hạn và cách chẩn đoán lỗi được ghi rõ.
- [ ] Hai app độc lập có state riêng; mã mẫu, dấu vết gửi lại và ca đóng giữa chừng cho kết quả khớp đặc tả.

## Ghi nhớ

Trước khi thêm một dịch vụ dùng chung, xác định ba điều: nó thật sự được chia sẻ giữa ai; bên nào sở hữu cleanup và lease riêng; danh tính nào ngăn callback của một scope đã đóng cập nhật scope kế tiếp. Một câu trả lời tốt dùng hợp đồng dữ liệu và dấu vết kiểm tra, không chỉ dùng tên `Manager`, `Singleton` hoặc `Global`.

Điểm cần nhớ nhất: **truy cập được không có nghĩa là còn quyền sử dụng**. Quản lý dịch vụ dùng chung thành công khi nhiều bên có thể dùng đúng một năng lực, nhưng dữ liệu, đăng ký và kết quả cũ không vượt qua ranh giới mà luật vòng đời đã định.

## Tài liệu tham khảo

- [Microsoft Learn — Service lifetimes](https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection/service-lifetimes): tra các lifetime DI và rủi ro phụ thuộc ngắn hạn bị giữ bởi dịch vụ dài hạn; scope app/phiên/scene trong bài là thiết kế riêng, không là tên scope mặc định của .NET.
- [Microsoft Learn — Dependency injection guidelines](https://learn.microsoft.com/en-us/dotnet/core/extensions/dependency-injection/guidelines): tra quyền sở hữu cleanup và các lưu ý khi dùng dịch vụ dùng chung hoặc container.
- [Godot Engine — Singletons (Autoload)](https://docs.godotengine.org/en/stable/tutorials/scripting/singletons_autoload.html): đối chiếu khả năng tồn tại xuyên scene và giới hạn khi suy từ Autoload sang singleton; khi triển khai cần kiểm tra đúng phiên bản engine, không hủy Autoload tùy tiện.
- [Robert Nystrom — Service Locator, Game Programming Patterns](https://github.com/munificent/game-programming-patterns/blob/master/book/service-locator.markdown): nguồn của tác giả về truy cập dịch vụ và đánh đổi so với việc truyền phụ thuộc trực tiếp.

