# Thiết kế các hệ thống đầu vào, mô phỏng, hiển thị và âm thanh

> **Trọng tâm bài học:** thiết kế đường đi từ ý định đầu vào tới trạng thái và phản hồi, với chủ sở hữu rõ cho từng loại dữ liệu. **Nguyên tắc cốt lõi:** chỉ mô phỏng có quyền xác nhận luật; việc dựng lại hình ảnh hoặc thiếu âm thanh không được đổi kết quả đã chốt.

Một nguyên mẫu nhỏ có thể nhận phím, đổi vị trí nhân vật và phát âm thanh trong cùng một callback. Cách viết đó nhanh ở lần thử đầu, nhưng sớm đặt ra câu hỏi: nếu âm thanh không phát được, nhân vật đã nhặt vật phẩm chưa? Nếu vẽ lại màn hình hai lần, điểm có tăng hai lần không? Nếu đổi bàn phím thành tay cầm, có phải viết lại luật di chuyển không?

Bài này xây dựng một kiến trúc tối thiểu có bốn trách nhiệm rõ: **đầu vào diễn giải ý định; mô phỏng xác nhận luật; hiển thị trình bày trạng thái; âm thanh diễn đạt sự kiện**. Kiến trúc không nhất thiết cần bốn luồng xử lý, bốn thư viện hay một bộ ECS. Điều cần kiểm soát trước hết là quyền sửa dữ liệu, thời điểm trao đổi và vòng đời của từng hệ thống.

## Mục tiêu học tập

- Phân biệt tín hiệu thiết bị, lệnh yêu cầu, trạng thái mô phỏng và sự kiện đã xác nhận.
- Thiết kế giao diện dữ liệu để thay bộ nhận đầu vào hoặc bộ trình bày mà không đổi luật chơi.
- Chỉ ra nơi sở hữu trạng thái và thứ tự xử lý một lệnh từ lúc nhận tới lúc tạo phản hồi.
- Tách nhịp mô phỏng, khung hiển thị và lịch phát âm thanh; mô tả giới hạn của từng cách điều phối.
- Kiểm chứng một nguyên mẫu vẫn cho cùng kết quả luật khi tắt âm, vẽ nhiều lần, từ chối lệnh hoặc bắt đầu lại phiên.

## 1. Chia hệ thống theo quyền quyết định

### 1.1. Bốn trách nhiệm, không phải bốn “hộp” tùy ý

| Hệ thống | Nhận gì? | Có quyền quyết định gì? | Không được tự làm gì? |
| --- | --- | --- | --- |
| Đầu vào | Phím, nút, tọa độ chạm, trục tay cầm, tiêu điểm giao diện | Ánh xạ thao tác thành ý định; giữ nút hay nhấn một lần; giới hạn hàng chờ cục bộ | Cấp vật phẩm, trừ năng lượng, tuyên bố thắng |
| Mô phỏng | Lệnh ở đúng phiên/nhịp và dữ kiện luật | Chấp nhận hoặc từ chối; tạo trạng thái kế tiếp; xác nhận sự kiện | Đọc DOM, chờ tiếng phát xong, yêu cầu người chơi có loa |
| Hiển thị | Snapshot trạng thái, sự kiện trình bày, dữ liệu camera | Bố trí HUD, chọn hình, hoạt ảnh, nội suy để nhìn rõ | Ghi vị trí đã nội suy ngược vào trạng thái luật; phát thưởng từ animation |
| Âm thanh | Sự kiện đã xác nhận và thiết lập người dùng | Chọn tiếng, âm lượng, kênh, vị trí nghe và xử lý thiếu thiết bị | Biến “đã nghe tiếng” thành bằng chứng giao dịch game thành công |

**Hệ thống** ở đây là một vai trò có giao diện và quy tắc sở hữu. Nó có thể là một nhóm hàm, một object, vài node trong engine hoặc một phần của module lớn hơn. Chia bốn tệp nhưng tất cả cùng sửa một biến toàn cục không tạo được ranh giới này.

Ngược lại, đặt các hàm trong một tệp để học chưa chắc là kiến trúc xấu. Nếu `step` không biết DOM là gì, renderer chỉ nhận dữ liệu đọc và âm thanh không sửa luật, ta đã có các điểm tách có thể kiểm tra.

### 1.2. Ai giữ nguồn sự thật?

Giả sử game có một kiện hàng và một bộ đếm năng lượng. Dữ liệu chuẩn cần nằm trong trạng thái mô phỏng:

```text
position = 2
parcelAvailable = false
carrying = true
energy = 3
phase = playing
```

Biểu tượng chiếc túi trên HUD là **cách biểu diễn** `carrying`, không phải bản lưu thứ hai được phép quyết định người chơi đang cầm hàng hay không. Một đoạn nhạc chiến thắng đang phát cũng không phải trường `phase`.

Renderer có thể giữ dữ liệu riêng như vị trí hiển thị đang làm mượt, thời gian còn lại của một hiệu ứng hoặc ID sprite. Audio có thể giữ nguồn đang phát và độ ưu tiên. Những dữ liệu đó là trạng thái trình bày. Mất chúng có thể gây hụt hiệu ứng, nhưng không được làm mất hoặc tạo thêm kiện hàng.

### 1.3. Không phải mọi trạng thái đều thuộc mô phỏng

Cần tránh cực đoan ngược lại: đưa cả âm lượng, cửa sổ tùy chọn và trạng thái phím vật lý vào snapshot thế giới.

- **Trạng thái luật:** vị trí, tài nguyên, quyền hành động, điều kiện kết thúc.
- **Trạng thái đầu vào:** các phím đang giữ, lệnh đang chờ ở máy khách.
- **Trạng thái giao diện:** bảng đang mở, phần tử đang có tiêu điểm, thông báo cục bộ.
- **Trạng thái trình bày:** chuyển động camera, hiệu ứng, nguồn âm.
- **Trạng thái điều phối:** đồng hồ khung hình, accumulator, mã phiên và đối tượng cần dọn.

Mỗi nhóm vẫn cần chủ sở hữu. Không đưa vào mô phỏng không có nghĩa là cho phép mọi hệ thống cùng sửa nó.

## 2. Nối các hệ thống bằng hợp đồng dữ liệu

### 2.1. Tín hiệu, lệnh và sự kiện khác nhau

Với thao tác nhặt hàng:

| Lớp | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Tín hiệu thiết bị | `keydown` của phím P | Một sự kiện từ môi trường; có thể là lặp phím hoặc ở cửa sổ không phù hợp |
| Lệnh | `{session: 7, type: "pickup"}` | Người chơi yêu cầu nhặt; có thể bị từ chối |
| Trạng thái kế tiếp | `carrying: true`, hàng biến mất, năng lượng giảm | Kết quả đã được luật chấp nhận và ghi nhận |
| Sự kiện | `{session: 7, version: 3, index: 0, type: "PickedUp"}` | Một điều đã xảy ra trong chuyển trạng thái ấy |
| Trình bày | Túi xuất hiện, dòng chữ thay đổi, tiếng ngắn | Các cách diễn đạt cùng kết quả |

Nếu không có hàng tại vị trí đó, mô phỏng trả `CommandRejected` cùng lý do. Không được phát sự kiện `PickedUp` chỉ vì callback P đã chạy. Người chơi phải nhận ra khác biệt giữa “nút đã được nhận” và “hành động đã thành công”.

### 2.2. Snapshot trả lời “đang là gì”, sự kiện trả lời “đã xảy ra gì”

Hiển thị lâu dài như năng lượng còn lại phải đọc snapshot. Không nên chỉ cập nhật bằng cách nghe `EnergySpent` rồi trừ một trên HUD mãi mãi: nếu giao diện mở muộn hoặc mất một thông báo, bộ đếm có thể lệch.

Phản hồi thoáng qua như một tiếng nhặt hàng hợp với sự kiện hơn. Nếu audio kiểm tra `carrying === true` trong mỗi khung, nó sẽ phát tiếng liên tục trong suốt thời gian người chơi cầm hàng.

Hai đường dữ liệu bổ sung nhau:

- Khi tạo hoặc tái tạo HUD: đọc snapshot hiện tại để dựng đúng trạng thái.
- Khi xảy ra chuyển trạng thái: dùng sự kiện để chọn phản hồi một lần.
- Khi mở lại âm thanh: phát từ các sự kiện mới; không tự phát bù tất cả tiếng đã bỏ qua khi tắt âm.

Snapshot không nhất thiết phải sao chép cả thế giới mỗi khung. Với nguyên mẫu nhỏ, object dữ liệu bất biến là lựa chọn dễ học. Dự án lớn có thể dùng view dữ liệu, buffer kép hoặc truy vấn có giới hạn; hợp đồng “không sửa dữ liệu luật từ renderer” vẫn giữ nguyên.

### 2.3. Dữ liệu định danh và thứ tự

Trong một phiên cục bộ, có thể dùng:

- `session`: phiên/màn đang có hiệu lực; đổi khi bắt đầu lại.
- `version`: tăng sau mỗi lệnh được mô phỏng xử lý, kể cả lệnh bị từ chối.
- `index`: thứ tự sự kiện trong cùng chuyển trạng thái.

Bộ ba này giúp phân biệt một sự kiện được chuyển lại với một sự kiện mới. Nó **không tự tạo giao thức mạng bảo đảm đúng một lần**. Nếu truyền qua mạng, lưu đĩa hoặc nhiều luồng, còn phải thiết kế thứ tự, mất gói, lưu dấu và quyền xác nhận. Bài này dùng giao nhận đồng bộ, có thứ tự trong một tiến trình.

```mermaid
flowchart LR
    A["Thiết bị và tiêu điểm"] --> B["Bộ ánh xạ đầu vào"]
    B --> C["Hàng chờ lệnh theo phiên"]
    C --> D["Mô phỏng kiểm tra và chuyển trạng thái"]
    D --> E["Snapshot chỉ đọc"]
    D --> F["Sự kiện đã xác nhận"]
    E --> G["HUD và hình ảnh"]
    F --> G
    F --> H["Bộ âm thanh tùy chọn"]
    I["Thiết lập người dùng"] --> H
    G --> J["Người chơi quan sát"]
    H --> J
    J --> A
```

Không có mũi tên từ âm thanh trở lại bộ đếm vật phẩm. Một tác dụng phụ có thể báo lỗi vận hành cho điều phối, nhưng không được tự diễn giải lại kết quả luật đã chốt.

## 3. Thời gian là một phần của kiến trúc

### 3.1. Lệnh nhấn một lần và trạng thái giữ phím

Một hành động “nhặt” thường cần cạnh nhấn. Nếu lấy phím đang giữ làm lệnh nhặt ở từng tick, một lần giữ có thể gửi nhiều yêu cầu. Di chuyển liên tục lại có thể phù hợp với một vector ý định được lấy mẫu mỗi tick.

Hai hợp đồng khác nhau:

```text
Nhặt:       chỉ phát một lệnh khi có cạnh nhấn hợp lệ.
Di chuyển:  đọc trục hiện tại, giới hạn độ lớn và dùng trong bước mô phỏng.
```

Không trộn chúng chỉ vì cùng đến từ bàn phím. Khi mất tiêu điểm cần xóa trạng thái giữ hoặc lệnh còn chờ theo chính sách đã chọn. Nếu không, game có thể tiếp tục nhận “đang chạy” sau khi người chơi đã nhả phím ở cửa sổ khác.

### 3.2. Một khung hiển thị không đồng nghĩa một bước luật

Trong engine, callback cập nhật hình và callback vật lý có thể có nhịp khác nhau. Godot phân biệt xử lý theo khung với xử lý vật lý có bước cố định; khi ghép vào engine phải dùng đúng vòng đời của API vật lý, không tự cập nhật cùng một vật thể ở hai nơi. [Tài liệu Godot](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html)

Trên web, `requestAnimationFrame` hẹn callback trước lần vẽ lại và thường bị tạm ngưng ở tab nền. Không được lấy số lần callback làm thời gian chơi. Cần đọc timestamp và có chính sách cho khoảng ngắt dài. [MDN: requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame)

Trong nguyên mẫu của bài:

- Vòng hiển thị chạy qua `requestAnimationFrame`.
- Bộ điều phối dùng bước 0,1 giây và nhận tối đa một lệnh rời rạc mỗi bước.
- Một khung xử lý bù nhiều nhất ba bước; phần thời gian dư vượt giới hạn được bỏ theo chính sách của phòng thử.
- Khi tạm dừng hoặc ẩn tab, hàng chờ và đồng hồ khung được xóa; không chạy bù thời gian đã rời màn hình.

Bước 0,1 giây là **tham số minh họa để thấy hàng chờ**, không phải khuyến nghị cho game hành động. Trò chơi này không tiêu hao năng lượng khi đứng yên. Nó không dùng bước đó như một hệ vật lý hay đồng hồ thi đấu.

### 3.3. Dữ liệu hiển thị có thể khác dữ liệu luật

Với chuyển động liên tục, có thể giữ hai snapshot liên tiếp và nội suy vị trí để trình bày. Kết quả nội suy không được ghi trở lại mô phỏng, nếu không tốc độ hiển thị có thể tác động đến va chạm.

Với game theo ô trong bài, vị trí thay đổi trực tiếp theo ô. Không cần thêm nội suy chỉ để kiến trúc trông phức tạp. Một renderer đơn giản đọc snapshot vẫn thể hiện được ranh giới cần học.

### 3.4. Âm thanh có vòng đời và đồng hồ riêng

Tiếng nhặt ngắn có thể phát khi nhận sự kiện; nhạc có nhịp chính xác cần lịch theo đồng hồ audio chứ không chỉ theo khung vẽ. Trên trình duyệt, việc tạo hoặc tiếp tục AudioContext gắn với thao tác chủ động của người dùng và chính sách phát tự động. Mẫu dùng nút bật âm riêng, coi âm thanh là tùy chọn và không chờ audio để cập nhật luật. [MDN: Web Audio best practices](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API/Best_practices)

Khi đổi phiên, nguồn đang phát cần dừng hoặc được phân loại rõ là nguồn toàn cục được giữ lại. Callback tải xong của phiên cũ không được tự phát vào cảnh mới. Nếu cần nhạc nền xuyên màn, chủ sở hữu của nó phải có vòng đời dài hơn cảnh, thay vì vô tình sống sót do quên dọn.

## 4. Ví dụ hoàn chỉnh: “Kiện hàng sáu hành động”

### 4.1. Luật và phạm vi

Đây là nguyên mẫu tự xây dựng để quan sát kiến trúc, không phải sản phẩm đã thử với người chơi:

- Đường có năm ô, đánh số 0–4. Người chơi bắt đầu ở ô 0.
- Kiện hàng ở ô 2; trạm giao ở ô 4.
- Có bốn lệnh: trái, phải, nhặt, giao.
- Mỗi hành động hợp lệ tiêu tốn một năng lượng; ban đầu có sáu.
- Đi ngoài đường, nhặt sai chỗ hoặc giao khi chưa đủ điều kiện không tốn năng lượng.
- Giao thành công ở hành động hợp lệ cuối cùng vẫn thắng; chỉ xét hết năng lượng nếu chưa thắng.
- Sau khi kết thúc, lệnh không thay đổi tài nguyên hoặc kết quả. Chơi lại tạo phiên mới.
- Hàng chờ chỉ chứa bốn lệnh; lệnh vượt giới hạn bị từ chối ở lớp đầu vào và được báo riêng.
- Tạm dừng hoặc chuyển tab xóa các lệnh chưa thực hiện. Âm thanh lỗi hoặc tắt không thay đổi luật.

Chuỗi thắng: **phải → phải → nhặt → phải → phải → giao**. Chuỗi phải → trái → phải → trái → phải → trái tiêu hết năng lượng và thua vì không giao hàng.

### 4.2. Một tệp HTML tự chứa

Lưu toàn bộ khối dưới thành `kien-hang.html`, mở trong trình duyệt hiện đại. Không cần tải ảnh, thư viện hay kết nối mạng. Có thể chơi bằng các nút; khi khu trò chơi có tiêu điểm, dùng mũi tên trái/phải, P để nhặt, D để giao. Phím giữ không tự gửi lặp. Âm được bật riêng bằng một nút.

Mã được đặt cùng tệp để tiện sao chép. Các phần `transition`, `createSimulation`, `createView`, `createAudio` và điều phối có thể tách thành module mà không đổi giao diện.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Kiện hàng sáu hành động</title>
<style>
  body { font: 1.05rem/1.55 system-ui,sans-serif; max-width: 48rem;
         margin: 2rem auto; padding: 0 1rem; }
  button { font: inherit; margin: .25rem; padding: .55rem .8rem; }
  #game { border: 2px solid #555; padding: 1rem; }
  #game:focus-visible { outline: 3px solid #176cbb; }
  #board { display: flex; gap: .4rem; padding: 0; list-style: none; }
  #board li { flex: 1; min-height: 5rem; border: 1px solid #777;
              padding: .4rem; white-space: pre-line; }
  #message { min-height: 3rem; }
</style>
<h1>Kiện hàng sáu hành động</h1>
<p>Đến ô 2 để nhặt, rồi đến ô 4 để giao trong 6 hành động hợp lệ.
Click khu trò chơi để dùng phím trái/phải, P và D; hoặc dùng nút.</p>
<section id="game" tabindex="0" aria-label="Khu trò chơi">
  <ol id="board" aria-label="Đường có năm ô"></ol>
  <p id="hud"></p>
  <p id="message" role="status">Chưa có hành động.</p>
  <div>
    <button data-action="left">Trái</button>
    <button data-action="right">Phải</button>
    <button data-action="pickup">Nhặt</button>
    <button data-action="deliver">Giao</button>
  </div>
</section>
<p>
  <button id="pause">Tạm dừng</button>
  <button id="restart">Chơi lại</button>
  <button id="sound">Bật âm</button>
  <button id="close">Đóng bản thử</button>
</p>
<p id="audioState">Âm đang tắt; không ảnh hưởng kết quả.</p>
<script>
"use strict";
// 1. Lõi luật: không đọc bàn phím, DOM hoặc thiết bị âm thanh.
function initialState(session) {
  return Object.freeze({session, version: 0, position: 0, energy: 6,
    parcelAvailable: true, carrying: false, phase: "playing"});
}
function transition(s, command) {
  if (!command || command.session !== s.session) {
    return {state: s, events: []}; // Lệnh không thuộc phiên này.
  }
  const n = {...s, version: s.version + 1};
  const events = [];
  const emit = (type, reason = "") => events.push(Object.freeze({
    session: s.session, version: n.version, index: events.length, type, reason
  }));
  const reject = reason => {
    emit("CommandRejected", reason);
    return {state: Object.freeze(n), events};
  };
  if (s.phase !== "playing") return reject("Phiên đã kết thúc.");
  if (command.type === "left" || command.type === "right") {
    const x = s.position + (command.type === "left" ? -1 : 1);
    if (x < 0 || x > 4) return reject("Không thể đi ra ngoài ô 0–4.");
    n.position = x;
    emit("Moved");
  } else if (command.type === "pickup") {
    if (s.position !== 2 || !s.parcelAvailable || s.carrying) {
      return reject("Cần có kiện hàng tại ô 2 để nhặt.");
    }
    n.parcelAvailable = false;
    n.carrying = true;
    emit("PickedUp");
  } else if (command.type === "deliver") {
    if (s.position !== 4 || !s.carrying) {
      return reject("Cần mang kiện hàng tới ô 4 để giao.");
    }
    n.carrying = false;
    n.phase = "won";
    emit("Delivered");
  } else {
    return reject("Loại lệnh không được hỗ trợ.");
  }
  n.energy -= 1;
  if (n.energy === 0 && n.phase === "playing") {
    n.phase = "lost";
    emit("SessionLost");
  }
  return {state: Object.freeze(n), events};
}
function createSimulation(session) {
  let state = initialState(session);
  return {
    snapshot: () => state,
    step(command) {
      const result = transition(state, command);
      state = result.state;
      return result.events;
    }
  };
}
// 2. Hiển thị: chỉ đọc snapshot, không sửa state của simulation.
function createView() {
  const hud = document.getElementById("hud");
  const message = document.getElementById("message");
  const board = document.getElementById("board");
  const cells = Array.from({length: 5}, () => {
    const li = document.createElement("li"); board.append(li); return li;
  });
  const put = (node, text) => { if (node.textContent !== text) node.textContent = text; };
  return {
    message(text) { put(message, text); },
    consume(events) {
      for (const e of events) {
        const text = {Moved: "Đã di chuyển.", PickedUp: "Đã nhặt kiện hàng.",
          Delivered: "Đã giao hàng. Bạn thắng!", SessionLost: "Hết năng lượng. Bạn thua."};
        put(message, e.type === "CommandRejected" ? e.reason : text[e.type]);
      }
    },
    draw(s, queued, paused) {
      const phases = {playing: "đang chơi", won: "thắng", lost: "thua"};
      put(hud, `Phiên ${s.session}; năng lượng ${s.energy}; ${phases[s.phase]}; ` +
        `chờ ${queued} lệnh${paused ? "; đang tạm dừng" : ""}.`);
      for (let i = 0; i < cells.length; i++) {
        const parts = [`Ô ${i}`];
        if (i === 2 && s.parcelAvailable) parts.push("Kiện hàng");
        if (i === 4) parts.push("Trạm giao");
        if (i === s.position) parts.push(s.carrying ? "Bạn + hàng" : "Bạn");
        put(cells[i], parts.join("\n"));
      }
    }
  };
}
// 3. Audio: adapter tùy chọn, không nhận quyền sửa mô phỏng.
function createAudio() {
  let context = null, enabled = false, disposed = false, ticket = 0;
  let session = 0, lastVersion = 0, lastIndex = -1;
  const voices = new Set();
  function stopAll() {
    for (const voice of voices) {
      try { voice.stop(); } catch (_) { /* Có thể đã dừng. */ }
      voice.disconnect();
    }
    voices.clear();
  }
  return {
    isEnabled: () => enabled,
    stopAll,
    setSession(id) {
      stopAll(); session = id; lastVersion = 0; lastIndex = -1;
    },
    async setEnabled(wanted) {
      const ownTicket = ++ticket;
      enabled = false; stopAll();
      if (!wanted || disposed) return false;
      try {
        if (!window.AudioContext) return false;
        if (!context) context = new window.AudioContext();
        if (context.state === "suspended") await context.resume();
        if (!disposed && ownTicket === ticket) enabled = context.state === "running";
      } catch (_) { if (ownTicket === ticket) enabled = false; }
      return enabled;
    },
    consume(events) {
      // Hợp đồng: các batch đến theo thứ tự, không có khe cần phát bù.
      for (const e of events) {
        if (e.session !== session || e.version < lastVersion ||
            (e.version === lastVersion && e.index <= lastIndex)) continue;
        lastVersion = e.version; lastIndex = e.index;
        // Tiến con trỏ cả khi tắt âm: không phát lại lịch sử khi bật.
        if (!enabled || !context || context.state !== "running") continue;
        const frequency = {Moved: 260, PickedUp: 520, Delivered: 780,
          SessionLost: 160, CommandRejected: 200}[e.type];
        if (!frequency) continue;
        try {
          const o = context.createOscillator(), g = context.createGain();
          const t = context.currentTime;
          o.frequency.value = frequency;
          g.gain.setValueAtTime(0.035, t);
          g.gain.exponentialRampToValueAtTime(0.001, t + 0.09);
          o.connect(g); g.connect(context.destination); voices.add(o);
          o.onended = () => { voices.delete(o); o.disconnect(); g.disconnect(); };
          o.start(t); o.stop(t + 0.1);
        } catch (_) {
          // Thiết bị âm thanh hỏng không được phá chuỗi cập nhật luật.
          enabled = false; stopAll();
        }
      }
    },
    dispose() {
      disposed = true; ++ticket; enabled = false; stopAll();
      if (context) void context.close().catch(() => {});
    }
  };
}
// 4. Composition root: nơi duy nhất nối các hệ thống.
const view = createView(), audio = createAudio();
const scope = new AbortController();
const listen = (target, name, fn) => target.addEventListener(name, fn, {signal: scope.signal});
const game = document.getElementById("game");
const pauseButton = document.getElementById("pause");
const soundButton = document.getElementById("sound");
const audioState = document.getElementById("audioState");
let session = 1, simulation = createSimulation(session), paused = false, running = true;
let queue = [], previous = null, accumulator = 0, frameId = null;
const STEP = 0.1, MAX_STEPS = 3, MAX_QUEUE = 4;
audio.setSession(session);
function resetClockAndInput() { queue.length = 0; previous = null; accumulator = 0; }
function requestAction(type) {
  if (!running || paused || document.hidden) return;
  if (queue.length >= MAX_QUEUE) {
    view.message("Hàng chờ đã đủ 4 lệnh; lệnh mới chưa được nhận."); return;
  }
  queue.push({session, type});
}
for (const button of document.querySelectorAll("[data-action]")) {
  listen(button, "click", () => requestAction(button.dataset.action));
}
listen(game, "keydown", e => {
  const action = {ArrowLeft: "left", ArrowRight: "right", p: "pickup", d: "deliver"}[e.key];
  if (!action || e.ctrlKey || e.metaKey || e.altKey) return;
  e.preventDefault();
  if (!e.repeat) requestAction(action);
});
listen(pauseButton, "click", () => {
  paused = !paused; resetClockAndInput(); audio.stopAll();
  pauseButton.textContent = paused ? "Tiếp tục" : "Tạm dừng";
  view.message(paused ? "Đã tạm dừng; xóa lệnh chưa thực hiện." : "Đã tiếp tục.");
});
listen(document.getElementById("restart"), "click", () => {
  simulation = createSimulation(++session); audio.setSession(session);
  resetClockAndInput(); view.message("Phiên mới; vị trí và năng lượng đã khởi tạo lại.");
});
listen(soundButton, "click", async () => {
  soundButton.disabled = true;
  const enabled = await audio.setEnabled(!audio.isEnabled());
  if (!running) return;
  soundButton.textContent = enabled ? "Tắt âm" : "Bật âm";
  audioState.textContent = enabled ? "Âm đã bật." : "Âm tắt hoặc không khả dụng; vẫn chơi được.";
  soundButton.disabled = false;
});
listen(document, "visibilitychange", () => {
  resetClockAndInput(); audio.stopAll();
  if (document.hidden) view.message("Đang ở nền; lệnh chưa thực hiện đã được xóa.");
});
listen(window, "blur", resetClockAndInput);
function frame(now) {
  if (!running) return;
  const delta = previous === null ? 0 : Math.max(0, (now - previous) / 1000);
  previous = now;
  if (!paused && !document.hidden) {
    accumulator += Math.min(delta, STEP * MAX_STEPS);
    let steps = 0;
    while (accumulator >= STEP && steps < MAX_STEPS) {
      accumulator -= STEP; steps++;
      const command = queue.shift();
      if (!command) continue;
      const events = simulation.step(command);
      view.consume(events); audio.consume(events);
      if (simulation.snapshot().phase !== "playing") queue.length = 0;
    }
  } else accumulator = 0;
  view.draw(simulation.snapshot(), queue.length, paused || document.hidden);
  frameId = requestAnimationFrame(frame);
}
listen(document.getElementById("close"), "click", () => {
  running = false; resetClockAndInput();
  if (frameId !== null) cancelAnimationFrame(frameId);
  scope.abort(); audio.dispose();
  for (const b of document.querySelectorAll("button")) b.disabled = true;
  view.draw(simulation.snapshot(), 0, true);
  view.message("Bản thử đã đóng. Tải lại trang nếu muốn mở lại.");
  audioState.textContent = "Đã dọn bộ âm thanh và các kết nối đầu vào.";
});
view.draw(simulation.snapshot(), 0, false);
frameId = requestAnimationFrame(frame);
</script>
</html>
```

### 4.3. Đọc dấu vết thay vì chỉ nghe tiếng thắng

| Lệnh | Vị trí | Đang mang hàng | Hàng còn ở ô 2 | Năng lượng | Kết quả |
| --- | ---: | --- | --- | ---: | --- |
| Khởi tạo | 0 | Không | Có | 6 | Đang chơi |
| Phải | 1 | Không | Có | 5 | `Moved` |
| Phải | 2 | Không | Có | 4 | `Moved` |
| Nhặt | 2 | Có | Không | 3 | `PickedUp` |
| Phải | 3 | Có | Không | 2 | `Moved` |
| Phải | 4 | Có | Không | 1 | `Moved` |
| Giao | 4 | Không | Không | 0 | `Delivered`, thắng |

Âm thanh không được dùng làm dữ liệu của bảng này. Có thể chạy cả chuỗi khi audio chưa từng khởi tạo. Tại bước cuối, ưu tiên thắng được quyết định trong `transition`, không phụ thuộc thứ tự video, HUD hoặc callback kết thúc âm.

`version` tăng khi một lệnh cùng phiên được xử lý, kể cả bị từ chối. Đây là tiến độ của dòng xử lý, không phải số năng lượng đã tiêu. Lệnh mang mã phiên cũ trả cùng object trạng thái và không tạo sự kiện.

### 4.4. Vì sao chọn thiết kế này?

1. **Lõi chuyển trạng thái độc lập môi trường.** Có thể kiểm tra luật bằng một danh sách lệnh trong Node, không dựng DOM hoặc giả thiết có thiết bị âm thanh.
2. **Snapshot làm nguồn cho HUD.** Vẽ 30 lần hay 300 lần không làm tiêu thêm năng lượng. HUD dựng lại vẫn biết hàng ở đâu và phiên đã kết thúc chưa.
3. **Sự kiện phát ở nơi luật đã chốt.** Cùng một `PickedUp` có thể dẫn tới chữ, hình và tiếng. Không cần mỗi adapter tự kiểm tra điều kiện nhặt lần nữa.
4. **Đầu vào nhận ý định rồi xếp lịch.** Nhấn P có thể bị hàng chờ từ chối trước khi tới mô phỏng; thông báo đó không được gọi là “luật nhặt thất bại”. Thay bộ ánh xạ bằng tay cầm vẫn dùng cùng `pickup`.
5. **Âm thanh không nằm trên đường quyết định luật.** Nút bật âm có thể chờ `resume`, nhưng vòng nhận lệnh không chờ Promise ấy. Tiếng bị bỏ qua không được phát bù khi mở âm.
6. **Vòng đời có điểm đóng rõ.** Đóng bản thử dừng lịch frame, xóa queue, tháo listener và dọn audio. Chơi lại tạo phiên mới, dừng nguồn cũ và đổi phạm vi sự kiện.

Bộ âm dùng con trỏ `(version, index)` thay vì một tập ID tăng mãi. Đổi lại, nó yêu cầu các batch có thứ tự; nếu một sự kiện mới hơn đã đi qua, sự kiện cũ đến trễ sẽ bị bỏ. Đây là hợp đồng phù hợp với đường chuyển trực tiếp của mẫu, không phải giải pháp tổng quát cho sự kiện mạng đảo thứ tự.

### 4.5. Những giới hạn cần giữ khi thử

- Giới hạn bù thời gian có nghĩa là mô phỏng phòng thử có thể chậm lại khi khung bị nghẽn. Không dùng cách bỏ thời gian này cho đồng hồ quyết định kết quả thi đấu mà chưa có chính sách riêng.
- Khối view và audio cùng được điều phối trong một callback JavaScript; mẫu không tạo xử lý song song.
- Các ô chỉ dùng chữ và trạng thái rời rạc. Mẫu không có vật lý, camera hoặc nội suy hoạt ảnh.
- Âm tổng hợp ngắn không thể hiện mixer, nhạc theo nhịp hay giới hạn nhiều nguồn của game lớn. Nếu mở rộng, cần quy tắc độ ưu tiên và ngân sách nguồn.
- Phiên mới giữ cài đặt bật âm và giữ lựa chọn tạm dừng; nó chỉ khởi tạo lại luật. Đó là lựa chọn của mẫu, không phải mặc định bắt buộc cho mọi game.
- Mất tiêu điểm xóa lệnh chờ, còn ẩn tab còn dừng tiếng hiện tại. Hai tín hiệu môi trường này không được suy ra là người chơi đã thua.

## 5. Kiểm tra ranh giới qua các thay đổi nhỏ

### 5.1. Thay thiết bị đầu vào

Thêm tay cầm không nên tạo `gamepadPickup` trong luật nếu ý nghĩa vẫn là nhặt. Adapter mới phải xử lý dead zone, cạnh nhấn, kết nối/đứt kết nối và tiêu điểm, rồi đưa cùng loại lệnh vào queue.

Nếu game cho đổi ánh xạ phím, hiển thị hướng dẫn cần đọc cấu hình đầu vào, không chứa chuỗi “P” được viết cứng ở nhiều màn. Tuy nhiên mô phỏng vẫn không cần biết phím P đang được dùng.

### 5.2. Đổi hình ảnh hoặc tắt âm

Một cách kiểm tra kiến trúc là thay view bằng bộ ghi văn bản và audio bằng đối tượng có `consume` rỗng. Cùng trạng thái đầu và danh sách lệnh phải tạo cùng snapshot cuối cùng. Nếu kết quả khác, có khả năng luật còn nằm trong code trình bày.

Không phải mọi tác dụng phụ đều phải bị nuốt lỗi. Nếu renderer ném ngoại lệ do lỗi lập trình, cần ghi nhận và dừng/phục hồi có kiểm soát. Mẫu chỉ cách ly những lỗi âm thanh tùy chọn có thể xảy ra; nó không cố che một lỗi trong `transition` rồi tiếp tục báo thắng.

### 5.3. Thay nhịp vẽ

Đối với cùng một danh sách lệnh đã được gán thứ tự vào các bước mô phỏng, thay số lần vẽ giữa các bước không đổi kết quả luật. Câu này có điều kiện quan trọng: trong game thời gian thực, thay tốc độ khung có thể làm khác thời điểm tín hiệu đầu vào được lấy mẫu. Muốn phát lại chính xác, cần lưu đầu vào **sau khi đã ánh xạ vào tick**, không chỉ lưu thời gian nhấn phím vật lý một cách mơ hồ.

### 5.4. Từ trình duyệt sang engine

| Trong mẫu | Khi chuyển sang engine | Điều vẫn cần giữ |
| --- | --- | --- |
| `requestAction` và queue | Input action, input buffer hoặc controller | Lệnh không đồng nghĩa kết quả |
| `transition` | Lõi gameplay hoặc hệ thống mô phỏng | Một nơi sở hữu thay đổi liên quan |
| `snapshot` | View dữ liệu hoặc trạng thái đã chốt | Trình bày không sửa ngược luật |
| `view.consume/draw` | HUD, animation, renderer | Tách trạng thái bền với hiệu ứng một lần |
| `audio.consume` | Sound manager/bus/source | Có thể không phát mà luật vẫn đúng |
| `session` và `scope.abort` | Scene context, token và tháo kết nối | Kết quả cũ không tác động cảnh mới |

Không cần xây lại vòng vật lý bên trong callback của engine chỉ để giống mẫu web. Trước hết đọc thứ tự callback và quyền truy cập của engine, sau đó đặt những trách nhiệm này vào vòng đời có sẵn.

## Lỗi thường gặp và cách sửa

| Cách viết hoặc biểu hiện | Hệ quả | Hướng chỉnh |
| --- | --- | --- |
| Callback bàn phím vừa sửa số dư vừa phát tiếng và đổi HUD | Đổi thiết bị phải sao chép luật; một đường nhập có thể bỏ sót điều kiện | Ánh xạ sang lệnh, để mô phỏng chấp nhận một lần |
| Animation kết thúc mới đặt `carrying = true` | Tắt, tua hoặc ngắt animation làm thay đổi kết quả nhặt | Ghi luật trước; animation thể hiện sự kiện `PickedUp` |
| Audio đọc `won` mỗi frame và phát nhạc | Cùng một kết quả bị phát nhiều lần | Phát theo sự kiện và có phạm vi phiên/con trỏ |
| HUD giữ bộ đếm riêng rồi mỗi sự kiện tự cộng/trừ | Mở lại HUD hoặc mất một thông báo làm lệch số liệu | Dựng giá trị bền từ snapshot; sự kiện chỉ thêm hiệu ứng |
| Nội suy vị trí rồi ghi vào dữ liệu va chạm | Nhịp vẽ ảnh hưởng kết quả mô phỏng | Giữ vị trí hiển thị riêng, không đưa ngược vào luật |
| Bắt đầu lại nhưng giữ lệnh P đang chờ | Một hành động của màn cũ chạy ngay ở màn mới | Xóa queue và kiểm tra mã phiên trước khi thực thi |
| Một hệ thống được tách là phải đưa sang luồng riêng | Tăng đồng bộ hóa và chi phí truyền dữ liệu trước khi có nhu cầu | Tách trách nhiệm trước; chỉ song song khi đo được lợi ích và có hợp đồng dữ liệu |

Cách sửa không chỉ là “thêm EventBus”. Một bus toàn cục không có người sở hữu, định danh, thứ tự và quy tắc tháo kết nối có thể làm đường dữ liệu khó nhìn hơn lời gọi trực tiếp.

## Bài thực hành

### Bài 1. Theo dấu một hành động bị từ chối

Khởi tạo phiên 10, thực hiện: trái, phải, nhặt, phải, nhặt. Mỗi lần gọi đều mang đúng `session: 10`. Với luật của mẫu, lập bảng vị trí, năng lượng, đang mang hàng, phiên bản và loại sự kiện sau từng lệnh. Nêu hệ thống nào có quyền quyết định rằng lần nhặt đầu bị từ chối.

### Bài 2. Thay bộ trình bày mà không đổi luật

Dùng trạng thái đầu và chuỗi thắng sáu lệnh. Thử ba cách trình bày: vẽ một lần sau mỗi lệnh, vẽ mười lần sau mỗi lệnh, không vẽ và không phát âm. Đầu ra cần có là ba snapshot cuối cùng cùng một giải thích vì sao có thể so sánh chúng. Chỉ ra loại kiểm tra này chưa chứng minh được điều gì về trải nghiệm.

### Bài 3. Phiên cũ và hàng chờ mới

Phiên 20 có hai lệnh `right` và `pickup` đang chờ, chưa thực thi. Người chơi nhấn chơi lại, tạo phiên 21. Một callback thử chuyển lệnh `{session: 20, type: "right"}` vào mô phỏng mới, sau đó gửi `{session: 21, type: "right"}`. Hãy nêu trạng thái, phiên bản và số sự kiện mong đợi sau mỗi bước. Bổ sung ba điểm dọn cần làm nếu cảnh còn có một tiếng kéo dài và listener của tay cầm.

### Bài 4. Tắt âm, phát lại và đổi phiên

Kiểm tra riêng adapter `createAudio`, không gọi lệnh nào vào mô phỏng trong bài này. Mỗi lần `setEnabled(true)` ở bảng đều hoàn tất thành công trước dòng kế tiếp; nguồn âm và hàm tạo nguồn hoạt động bình thường. Ban đầu adapter vừa `setSession(30)`, âm tắt, con trỏ `(lastVersion, lastIndex) = (0, -1)`. Các bản ghi là sự kiện đã được luật của đúng phiên xác nhận; bảng chỉ đưa lại dữ liệu đó cho audio theo thứ tự.

| Bước | Tác vụ đưa vào adapter |
| --- | --- |
| A | Nhận `(session 30, version 1, index 0, Moved)` khi âm tắt |
| B | Bật âm thành công, sau đó nhận lại sự kiện A và sự kiện `(30, 2, 0, Moved)` trong cùng batch |
| C | Nhận `(30, 3, 0, PickedUp)` |
| D | Gọi `setSession(31)`, giữ thiết lập bật âm |
| E | Nhận một sự kiện đến muộn `(30, 4, 0, Moved)` |
| F | Nhận `(31, 1, 0, Moved)` |
| G | Nhận lại F, rồi `(31, 2, 0, CommandRejected)` vì yêu cầu nhặt ở ô 1 |
| H | Tắt âm, nhận `(31, 3, 0, Moved)`, bật âm lại rồi nhận lại sự kiện đó |

Lập bảng sau A–H: phiên audio, con trỏ, số tiếng mới được khởi tạo và lý do bỏ qua nếu có. Tính tổng số tiếng trong phép thử và liệt kê loại của chúng. Nếu HUD bị hủy rồi dựng lại sau G, hãy chỉ rõ dữ liệu nào cần lấy để dựng năng lượng và vì sao không nên phát lại cả lịch sử sự kiện cho audio. Cuối cùng, nêu kết quả khi bản thử đóng trong lúc Promise `resume()` còn chờ, rồi Promise hoàn tất sau `dispose()`.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Trạng thái đầu có vị trí 0, năng lượng 6, không mang, version 0.

| Lệnh | Vị trí | Năng lượng | Mang | Version | Sự kiện |
| --- | ---: | ---: | --- | ---: | --- |
| Trái | 0 | 6 | Không | 1 | `CommandRejected` vì biên |
| Phải | 1 | 5 | Không | 2 | `Moved` |
| Nhặt | 1 | 5 | Không | 3 | `CommandRejected` vì chưa ở ô 2 |
| Phải | 2 | 4 | Không | 4 | `Moved` |
| Nhặt | 2 | 3 | Có | 5 | `PickedUp` |

Mô phỏng quyết định điều kiện nhặt, không phải phím P, HUD hoặc hệ thống âm thanh. Các lần bị từ chối vẫn có version mới để định danh sự kiện, nhưng không tiêu năng lượng.

**Bài 2.** Cả ba lần có position 4, energy 0, carrying false, parcelAvailable false, phase `won`, version 6, cùng session nếu dùng cùng mã đầu vào. `draw` chỉ đọc, không nằm trên đường ghi luật, nên số lần gọi không thay đổi snapshot. Kiểm tra đó chưa chứng minh chữ dễ đọc, âm phân biệt được, độ trễ phù hợp hay người chơi hiểu nguyên nhân thắng; các câu hỏi ấy cần thử trên đầu ra và thiết bị thực.

**Bài 3.** Sau chơi lại: session 21, version 0, position 0, energy 6, phase `playing`. Hai lệnh cũ bị xóa khỏi queue. Lệnh session 20 trả nguyên trạng thái và mảng sự kiện rỗng. Lệnh right đúng session 21 đưa tới position 1, energy 5, version 1 và một sự kiện `Moved`. Cần dừng/thu hồi nguồn âm thuộc phiên cũ, tháo kết nối listener thuộc cảnh cũ, và vô hiệu callback bất đồng bộ bằng token/vòng đời để nó không gửi dữ liệu cũ trở lại. Chỉ xóa hình nhân vật không làm ba việc này tự xảy ra.

**Bài 4.** Adapter chỉ tạo tiếng sau khi đã chấp nhận cả phạm vi phiên, thứ tự và thiết lập âm. Con trỏ vẫn tiến khi tắt âm để không phát bù lịch sử.

| Bước | Phiên audio | Con trỏ sau bước | Tiếng mới | Giải thích |
| --- | ---: | --- | ---: | --- |
| A | 30 | `(1, 0)` | 0 | Sự kiện mới được ghi nhận, nhưng âm tắt |
| B | 30 | `(2, 0)` | 1 | Bản phát lại của A bị bỏ; chỉ `Moved` version 2 tạo tiếng |
| C | 30 | `(3, 0)` | 1 | `PickedUp` mới thuộc đúng phiên |
| D | 31 | `(0, -1)` | 0 | Đổi phiên dừng nguồn cũ và đặt lại con trỏ, không tự phát gì |
| E | 31 | `(0, -1)` | 0 | Sai phiên nên bỏ trước khi đổi con trỏ |
| F | 31 | `(1, 0)` | 1 | `Moved` đầu tiên của phiên mới |
| G | 31 | `(2, 0)` | 1 | Bản phát lại F bị bỏ; `CommandRejected` version 2 là sự kiện mới |
| H | 31 | `(3, 0)` | 0 | Lúc tắt vẫn tiến con trỏ; bật lại không làm bản phát lại trở thành mới |

Tổng cộng **4 tiếng**: `Moved`, `PickedUp`, `Moved`, `CommandRejected`. Đây là số nguồn được yêu cầu khởi tạo trong adapter, không chứng minh tai người dùng thực sự nghe được. HUD mới lấy snapshot hiện tại từ mô phỏng để dựng năng lượng, vị trí và trạng thái hàng; các trường ấy không thể được suy ra chỉ từ bốn tiếng hoặc con trỏ audio. Việc tạo HUD không gọi lại `audio.consume` cho toàn bộ lịch sử, nên không sinh tiếng cũ. Một sự kiện được phát lại cho adapter hiện tại còn bị chặn bởi con trỏ; tuy nhiên adapter mới mất con trỏ cần được khởi tạo phạm vi/điểm bắt đầu đúng, không mặc nhiên coi lịch sử là dữ liệu mới.

Nếu `dispose()` chạy khi `resume()` chờ, nó đặt `disposed = true`, tăng `ticket`, tắt âm và dọn nguồn. Continuation cũ không thỏa cả điều kiện vòng đời lẫn ticket nên không được bật audio lại; callback nút còn kiểm tra `running` trước khi sửa giao diện. Kiểm thử trường hợp này phải hoàn tất Promise sau đóng rồi xác nhận không có nguồn âm hay cập nhật UI mới, thay vì chỉ nhìn việc nút đã bị vô hiệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một lệnh `pickup` không được dùng thay cho sự kiện `PickedUp`?
2. Vì sao năng lượng trên HUD nên lấy từ snapshot, còn tiếng nhặt nên đi theo sự kiện?
3. Tách bốn trách nhiệm thành bốn hệ thống có bắt buộc tạo bốn luồng chạy song song không? Điều gì mới quyết định việc song song?
4. Tại sao muốn so sánh kết quả khi đổi nhịp vẽ phải giữ cùng danh sách lệnh sau khi đã gán vào tick?
5. Bộ âm dùng `(version, index)` đã đủ để xử lý mọi sự kiện mạng bị đảo thứ tự và mất gói chưa?
6. Có nên bắt mọi lỗi renderer rồi bỏ qua như một lỗi thiết bị âm thanh tùy chọn không? Vì sao?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Lệnh chỉ biểu đạt ý định và có thể sai vị trí, hết quyền hoặc thuộc phiên cũ. `PickedUp` chỉ được phát sau khi luật chấp nhận và ghi trạng thái mang hàng; dùng lệnh thay kết quả có thể phát thưởng hoặc hiệu ứng cho hành động bị từ chối.
2. Snapshot mô tả dữ kiện đang có để HUD mở muộn vẫn dựng đúng. Tiếng là phản hồi thoáng qua của một lần chuyển trạng thái; nghe lại `carrying === true` mỗi frame sẽ phát lặp dù không có lần nhặt mới.
3. Không. Các vai trò có thể cùng nằm trong một callback và vẫn tách quyền sở hữu. Chỉ cân nhắc song song khi có công việc đo được là nút thắt, cùng thiết kế truyền dữ liệu, thứ tự và đồng bộ phù hợp; thêm luồng không tự tạo ranh giới đúng.
4. Nhịp render có thể ảnh hưởng lúc lấy mẫu thao tác vật lý, nên hai lần chạy có thể nhận đầu vào vào tick khác nhau. Khóa danh sách lệnh/tick mới cô lập được câu hỏi liệu renderer có sửa ngược luật hay không; nó không chứng minh mọi thiết bị đều cho độ trễ như nhau.
5. Chưa. Nó là con trỏ bỏ bản phát lại trong luồng có thứ tự; sự kiện cũ hơn tới muộn sẽ bị bỏ, kể cả nếu trước đó chưa từng nhận. Muốn mạng đáng tin cần chính sách riêng cho thứ tự, lưu dấu, xác nhận và phục hồi; không lấy giới hạn của mẫu làm lời hứa giao nhận tổng quát.
6. Không. Thiếu hoặc không mở được audio là trường hợp vận hành tùy chọn đã được khoanh vùng. Một exception do renderer lập trình sai có thể khiến hình ảnh không còn khớp trạng thái; cần ghi lỗi và dừng/phục hồi có kiểm soát, không che lỗi rồi báo mọi thứ vẫn đúng.

</details>

## Checklist nghiệm thu các hệ thống game

- [ ] Từng đường bàn phím, nút hoặc tay cầm chỉ gửi ý định; không tự sửa năng lượng hay điều kiện thắng.
- [ ] Mô phỏng có một chủ sở hữu và không đọc DOM, renderer hoặc thiết bị âm thanh để xét luật.
- [ ] Dựng lại HUD từ snapshot cho cùng vị trí, hàng và năng lượng như trước khi dựng lại.
- [ ] Chuỗi thắng sáu lệnh kết thúc thắng ở năng lượng 0; chuỗi không giao hết năng lượng kết thúc thua.
- [ ] Lệnh bị từ chối không tiêu năng lượng; dấu vết vẫn phân biệt được yêu cầu và kết quả.
- [ ] Thay số lần vẽ giữa cùng các tick không đổi snapshot luật cuối cùng.
- [ ] Lệnh và sự kiện của phiên cũ không tác động trạng thái hay nguồn âm của phiên mới.
- [ ] Phát lại sự kiện không tạo tiếng thứ hai; mở âm sau khi tắt không phát bù tiếng lịch sử.
- [ ] Pause hoặc ẩn tab xóa hàng chờ, đặt lại đồng hồ và không chạy bù cả khoảng rời tab khi trở lại.
- [ ] Đóng bản thử dừng lịch frame, tháo listener và vô hiệu continuation audio còn chờ.
- [ ] Nghiệm thu riêng giao diện, thiết bị đầu vào và âm thanh thực tế; không ghi kết quả mô phỏng thành bằng chứng đã thử phần cứng.

## Ghi nhớ trước khi mở rộng nguyên mẫu

Một bộ kiến trúc nhỏ tốt không cần có nhiều lớp trừu tượng. Nó cần trả lời được: **ai nhận ý định, ai được sửa luật, dữ liệu nào dùng để dựng lại hình ảnh, sự kiện nào chỉ phát một lần và ai dọn mọi thứ khi phiên kết thúc**.

Có thể bắt đầu bằng lời gọi trực tiếp với vài object trong cùng tiến trình. Khi cần thay thiết bị, thêm renderer, ghi replay hoặc chuyển một phần lên máy chủ, những ranh giới rõ này tạo ra điểm mở rộng. Chúng không tự giải quyết mạng, đa luồng hoặc hiệu năng; đó là các hợp đồng bổ sung cần thiết kế dựa trên bài toán thật.

## Tài liệu tham khảo

- [Godot Engine — Idle and Physics Processing](https://docs.godotengine.org/en/stable/tutorials/scripting/idle_and_physics_processing.html): đối chiếu xử lý theo khung và bước vật lý trước khi đặt trách nhiệm cập nhật vào callback của engine. Nhánh `stable` có thể đổi; dự án cần kiểm tra tài liệu đúng phiên bản đã chốt.
- [MDN — Window.requestAnimationFrame](https://developer.mozilla.org/en-US/docs/Web/API/Window/requestAnimationFrame): tra timestamp, cách hẹn lại khung và hành vi ở tab nền khi viết bộ điều phối web; không diễn giải callback hiển thị thành đồng hồ mô phỏng cố định.
- [MDN — Web Audio API best practices](https://developer.mozilla.org/en-US/docs/Web/API/Web_Audio_API/Best_practices): tra khởi tạo/tiếp tục audio qua thao tác chủ động, các cách tạo nguồn và quyền điều khiển âm của người dùng. Tiếng và các tham số của mẫu trong bài là thiết kế minh họa riêng.
