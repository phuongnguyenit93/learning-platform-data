# Thiết kế tải, khởi tạo, tạm dừng và dọn dẹp scene

> Vòng đời scene là hợp đồng về thời điểm một thế giới được phép nhận hành động, ai giữ các tài nguyên của nó và khi nào các kết quả đến muộn phải bị loại bỏ. Nguyên tắc cốt lõi là chuẩn bị đủ trước khi chuyển quyền hoạt động, rồi chặn quyền sử dụng trước khi dọn tài nguyên; tên scene hoặc hình ảnh đã xuất hiện chưa chứng minh phiên mới đã sẵn sàng.

## Mục tiêu học tập

- Phân biệt nạp tài nguyên, tạo đối tượng, khởi tạo dữ liệu, kích hoạt và hiển thị một scene.
- Thiết kế đường chuyển scene có cổng nghiệm thu, quyền sở hữu và kết quả thất bại rõ ràng.
- Tách tạm dừng mô phỏng khỏi dừng giao diện, tác vụ tải và các đồng hồ khác nhau.
- Ngăn completion cũ, input tồn đọng và callback của scene đã đóng tác động vào scene hiện tại.
- Lập kế hoạch dọn dẹp lặp lại an toàn, theo thứ tự phụ thuộc, có bằng chứng tài nguyên còn tồn tại.

## 1. Một scene có nhiều mốc sẵn sàng

Trong bài này, **scene** là một tập đối tượng được quản lý như một đơn vị vòng đời: màn chơi, sảnh, khu hướng dẫn hoặc một lớp giao diện. Nó không bắt buộc tương ứng một tệp duy nhất. Một màn chơi có thể lắp từ nhiều tệp scene/prefab; ngược lại, một tệp chứa cả vật thể gameplay lẫn giao diện nhưng hai nhóm cần chính sách pause khác nhau.

Hãy xét nút “Đi tới khu vườn”. Sau khi nhấn, hệ thống có thể còn phải đọc dữ liệu, giải mã ảnh, tạo đối tượng, nối tham chiếu, đặt vị trí xuất hiện, dựng giao diện và chọn camera. Nếu cho nhân vật nhận input ngay khi ảnh nền có mặt, người chơi có thể di chuyển trước khi collider hoặc dữ kiện nhiệm vụ được khởi tạo.

| Mốc | Câu hỏi phải trả lời | Điều chưa thể suy ra |
| --- | --- | --- |
| Đã yêu cầu | Ai muốn chuyển tới đâu, bằng dữ liệu nào? | Chưa biết tài nguyên có tồn tại hay tải được |
| Đã nạp | Đã có dữ liệu/tài nguyên cần thiết trong phạm vi quản lý? | Chưa chắc đã có instance hoạt động |
| Đã tạo | Các instance đã được dựng? | Chưa chắc tham chiếu chéo, dữ kiện phiên và dịch vụ hợp lệ |
| Đã khởi tạo | Các bất biến đầu phiên đã đúng, hook cần thiết đã nối? | Chưa chắc được quyền chạy gameplay |
| Đã kích hoạt | Scene đã được chỉ định làm chủ mô phỏng/nhận lệnh? | Chưa chắc đã có một khung hình được trình bày |
| Đã hiện khung đầu | Renderer đã trình bày theo cơ chế của nền tảng? | Chưa chứng minh người chơi hiểu mục tiêu hoặc mọi đường đi đều đúng |
| Đã ngừng hoạt động | Không nhận thêm quyền thay đổi gameplay? | Tài nguyên và công việc nền có thể chưa được thu hồi hết |
| Đã dọn | Các tài nguyên thuộc phạm vi này đã được trả theo hợp đồng? | Cache hoặc tài nguyên chia sẻ cấp ứng dụng không nhất thiết biến mất |

Vì vậy, ghi log `scene_loaded=true` rồi coi tất cả các mốc đều đạt sẽ làm việc chẩn đoán sai lớp. Hãy dùng những sự kiện cụ thể như `AssetsReady`, `SceneInitialized`, `SceneCommitted`, `FirstFrameObserved`, `SceneCleanupCompleted` nếu dự án thật cần phân biệt chúng. Không cần thêm mọi nhãn vào một nguyên mẫu nhỏ nếu không có quyết định nào dùng đến.

### Phân biệt ba loại trạng thái

- **Trạng thái nội dung:** scene có dữ liệu, đối tượng và dịch vụ cần thiết hay chưa.
- **Trạng thái điều phối:** yêu cầu nào đang được chấp nhận, scene nào đang là hiện tại, có đang chuyển tiếp không.
- **Trạng thái ván chơi:** vị trí, điểm, vật phẩm và điều kiện thắng/thua của phiên.

Một lỗi tải scene không nên tự đặt ván cũ thành “thua”. Một menu pause được mở không nên tự đổi dữ liệu thế giới thành một bản lưu. Tách các ý nghĩa này giúp xác định đúng dữ kiện phải giữ khi thử lại.

## 2. Chốt chủ sở hữu và đường chuyển trước khi viết callback

### 2.1. Chọn ranh giới tồn tại

Một cách chia vừa đủ cho nguyên mẫu:

| Phạm vi | Ví dụ dữ liệu/tài nguyên | Ai đóng? |
| --- | --- | --- |
| Ứng dụng | Thiết lập âm lượng, cửa sổ, bộ điều phối scene, cache dùng chung | Điểm kết thúc ứng dụng hoặc chủ sở hữu ứng dụng |
| Phiên chơi | Seed, người tham gia, tiến độ chưa chốt của phiên | Bộ điều phối phiên khi kết thúc/rời phiên |
| Scene | Instance màn chơi, camera của màn, đăng ký sự kiện, lease tài nguyên | Chủ sở hữu scene khi thay/rời scene |
| Tác vụ tải | Mã yêu cầu, kết quả tạm, quyền hủy, dữ liệu đang giải mã | Chủ sở hữu yêu cầu, kể cả khi kết quả đã lỗi thời |
| Lớp giao diện tạm | Menu cài đặt, bảng xác nhận, quyền giữ pause | Chủ sở hữu lớp giao diện khi đóng nó |

**Lease tài nguyên** ở đây là một quyền sử dụng có thao tác trả lại. Nếu hai scene cùng dùng một atlas, đóng scene A chỉ trả quyền của A; A không được tự hủy atlas mà B còn dùng. Ngược lại, một con trỏ tới atlas không mặc nhiên cấp quyền giữ nó sống mãi. Hợp đồng của bộ nạp cần nói rõ ai giữ tham chiếu và thao tác release có ý nghĩa gì.

Dữ liệu lưu bền vững cũng cần một chủ sở hữu riêng. Scene chỉ nên gửi đề nghị lưu với dữ liệu hợp lệ qua API đã chốt. Không dùng destructor của scene như nơi duy nhất ghi tiến độ: ứng dụng có thể bị kết thúc khi destructor chưa chạy, hoặc scene đã bị dọn sau một lần thử tải thất bại.

### 2.2. Một giao dịch chuyển scene đơn giản

Với máy đủ bộ nhớ cho thời gian chồng lấp ngắn, có thể giữ scene cũ ở trạng thái không nhận gameplay trong lúc chuẩn bị scene mới:

```mermaid
flowchart TD
    A["Nhận yêu cầu chuyển scene"] --> B["Cấp mã yêu cầu và chặn gameplay cũ"]
    B --> C["Nạp tài nguyên vào phạm vi tạm"]
    C --> D{"Yêu cầu còn hiện hành?"}
    D -->|"Không"| X["Trả kết quả và tài nguyên đến muộn"]
    D -->|"Có"| E["Tạo và khởi tạo instance mới"]
    E --> F{"Bất biến đầu phiên đạt?"}
    F -->|"Không"| Y["Dọn phạm vi tạm và giữ scene cũ"]
    F -->|"Có"| G["Chuyển quyền hiện tại tại một điểm commit"]
    G --> H["Vô hiệu hóa rồi dọn scene cũ"]
    H --> I["Chạy scene mới nếu không còn quyền giữ pause"]
    C -->|"Lỗi tải"| Y
```

Điểm **commit** là nơi công bố scene hiện tại mới. Trước điểm đó, thất bại có thể quay về scene cũ còn nguyên dữ liệu. Sau điểm đó, cleanup scene cũ gặp lỗi không có nghĩa được tự đảo con trỏ về một scene đã dọn một phần. Hãy giữ scene mới, ghi lỗi dọn dẹp và xử lý theo chính sách tài nguyên.

Giữ hai scene tạm thời tốn bộ nhớ. Nếu thiết bị không đủ, chọn một scene chuyển tiếp tối thiểu, lưu dữ kiện cần khôi phục rồi dọn scene cũ trước. Khi đó, thất bại sau khi dọn không thể “resume scene cũ” bằng cách gán lại con trỏ; phải dựng lại từ dữ liệu đã giữ hoặc đưa người chơi về một màn an toàn. Đây là hai chiến lược khác nhau, không phải một cơ chế rollback miễn phí.

### 2.3. Cổng khởi tạo là dữ kiện quan sát được

Trước commit, một scene gameplay nhỏ có thể yêu cầu:

1. Định danh màn và phiên khớp yêu cầu đang được chấp nhận.
2. Dữ liệu cấu hình hợp lệ, vị trí spawn nằm trong miền cho phép.
3. Tham chiếu tới HUD, bộ nhận input và đối tượng bắt buộc đã được nối đúng instance.
4. Các đăng ký có hàm tháo bỏ và đã được gắn vào phạm vi dọn dẹp.
5. Chưa có timer gameplay hoặc đầu vào người chơi làm thay đổi trạng thái trước commit.

Tách **prepare** có thể chờ khỏi **commit** ngắn, có kiểm soát. Đừng đưa tác vụ đọc mạng hoặc import nặng vào đoạn chuyển quyền rồi coi nó là tức thời. Nếu hàm khởi tạo có thể ném lỗi sau khi cấp tài nguyên thứ ba, các tài nguyên thứ nhất và thứ hai cũng phải nằm trong danh sách thu hồi.

## 3. Tạm dừng cần có phạm vi và đồng hồ

### 3.1. Không dùng một số 0 cho mọi công việc

Đặt tốc độ thời gian gameplay về 0 chưa chắc dừng input, âm thanh, callback tải, cập nhật UI hay thông điệp mạng. Hành vi cụ thể phụ thuộc engine và API. Một bộ điều phối tốt phải nêu chính sách của từng lớp:

| Loại công việc | Khi mở menu pause của game chơi đơn | Khi đang chuyển scene |
| --- | --- | --- |
| Mô phỏng và đồng hồ gameplay | Không tiến thêm bước | Scene cũ không tiến, scene mới chưa được chạy |
| Input điều khiển nhân vật | Từ chối/không thu vào queue gameplay | Từ chối; không chuyển lệnh cũ sang scene mới |
| Điều hướng menu và nút hủy tải | Vẫn hoạt động | Vẫn hoạt động nếu thiết kế cho phép |
| Giao diện tiến trình tải | Theo thời gian thực hoặc theo dữ kiện tiến độ | Vẫn cập nhật |
| Nhạc và âm cảnh | Theo thiết kế: dừng, giảm âm hoặc tiếp tục | Không được phát chồng ngoài chủ đích |
| Tác vụ tải nền | Thường tiếp tục | Tiếp tục, nhưng kết quả phải qua kiểm tra quyền |
| Kết nối phiên nhiều người | Không tự dừng máy chủ/đồng hồ chung | Tuân hợp đồng phiên, không suy từ pause cục bộ |

Đây là chính sách mẫu của bài, không phải mặc định của mọi engine. Với game nhiều người, mở menu trên một máy thường chỉ chặn điều khiển cục bộ; muốn dừng mô phỏng chung cần thỏa thuận riêng. Chờ mạng không được dùng như một đồng hồ pause thay thế.

### 3.2. Nhiều lý do giữ pause cần nhiều quyền độc lập

Giả sử người chơi mở menu, rồi menu mở bảng xác nhận thoát. Nếu mỗi lớp chỉ gọi `paused = true/false`, đóng bảng xác nhận có thể bật lại gameplay trong khi menu còn mở.

Thay vào đó, mỗi lớp giữ một **pause handle** riêng. Gameplay chỉ được chạy khi không còn handle nào và không đang chuyển scene. Đóng một lớp chỉ trả đúng handle của nó. Hàm trả handle nên lặp lại an toàn và không được áp dụng nhầm sang một bộ điều phối đã đóng.

Bộ đếm pause thuần cũng dùng được nếu mọi đường tăng/giảm được quản lý chặt, nhưng rất dễ giảm hai lần khi callback đóng lặp. Handle có danh tính giúp chẩn đoán ai còn giữ pause. Không nên cho một scene gọi “xóa hết pause” để tự mở khóa quyền của lớp khác.

### 3.3. Không tích cả thời gian nghỉ vào bước đầu sau resume

Khi ứng dụng mất tiêu điểm hoặc bị hệ điều hành đình chỉ, lần lấy thời gian sau có thể cách xa lần trước. Nếu đưa toàn bộ khoảng cách đó vào một bước vật lý, nhân vật có thể xuyên vật thể hoặc timer kết thúc ngay.

Chính sách thông thường cho một nguyên mẫu chơi đơn là đặt lại mốc lấy thời gian khi resume, bỏ input giữ tồn đọng nếu cần, rồi tiếp tục bằng các bước hợp lệ. Nếu trò chơi cố ý có tiến triển ngoại tuyến, tính phần đó bằng quy tắc riêng dựa trên mốc thời gian được xác minh; không giả vờ mô phỏng hàng giờ chỉ bằng một `delta` rất lớn.

## 4. Hủy, thay yêu cầu và dọn dẹp là ba hợp đồng khác nhau

### 4.1. “Không muốn kết quả nữa” khác với “công việc đã kết thúc”

Người chơi yêu cầu A, sau đó B. Nếu A trả về sau B, completion A không được thay scene B. Kiểm tra tên màn không đủ: hai lần yêu cầu cùng tên vẫn có thể thuộc hai phiên khác nhau. Dùng một mã yêu cầu hoặc đối tượng ticket mới cho mỗi lượt được chấp nhận.

Tại mỗi ranh giới chờ, kiểm tra:

- Bộ điều phối còn mở không?
- Ticket này còn là yêu cầu được phép commit không?
- Tài nguyên trả về có khớp hợp đồng của yêu cầu không?

Nếu không còn quyền, **vẫn phải trả tài nguyên vừa nhận được**. Chỉ viết `if (stale) return` sau khi tải có thể làm rò lease.

Nếu API có cơ chế hủy, hãy dùng nó để giảm công việc thừa. Tuy nhiên, việc gọi hủy không thay thế kiểm tra ticket: việc hủy có thể đến sau khi công việc hoàn tất hoặc chỉ mang tính hợp tác. Giới hạn số tác vụ đang tồn tại để một chuỗi bấm nút không sinh vô hạn công việc nền. Một yêu cầu bị từ chối vì quá tải không nên âm thầm thay yêu cầu hợp lệ trước đó.

### 4.2. Dọn theo chiều ngược của quan hệ phụ thuộc

Một thứ tự hữu ích cho scene có input và tài nguyên hình ảnh:

1. Đánh dấu phạm vi không còn được nhận gameplay hoặc commit kết quả.
2. Ngừng tạo thêm tác vụ; vô hiệu hóa ticket, bộ phát sinh lệnh và timer thuộc scene.
3. Tháo input, observer và callback có vòng đời scene.
4. Dừng hiệu ứng/âm thanh đang dùng tài nguyên của scene theo chính sách.
5. Gỡ instance khỏi cây hiển thị hoặc bộ cập nhật tại ranh giới engine cho phép.
6. Trả lease tài nguyên do scene giữ; giữ nguyên quyền của scene/dịch vụ khác.
7. Đọc lại số tài nguyên, đăng ký và tác vụ còn tồn tại trong đúng phạm vi.

Không gọi một lần dọn dẹp là thành công chỉ vì hàm đã được gọi. Nếu thao tác giải phóng thất bại, cần ghi nhận tài nguyên hoặc quyền nào chưa thu hồi được. Các cleanup khác vẫn nên được thử, thay vì để lỗi đầu tiên ngăn mọi thao tác sau.

Đánh dấu “đã đóng” trước khi gọi cleanup giúp lần gọi lồng hoặc gọi lại không phát sinh thêm gameplay. Nó không tự biến mọi tác vụ giải phóng thành thành công. Phân biệt **đã chặn sử dụng**, **đã thử thu hồi** và **đã xác minh thu hồi**.

## 5. Ví dụ hoàn chỉnh: chuyển giữa ba khu giao kiện

### 5.1. Đặc tả và giới hạn

Ví dụ dưới đây là mô hình dòng lệnh tự chứa, không giả lập việc engine thật đã tải ảnh hay dựng khung hình. Ba khu `camp`, `garden`, `bridge` dùng cùng luật nhỏ để tập trung vào vòng đời:

- Mỗi instance bắt đầu ở ô 0, điểm 0; có các ô từ 0 tới 2.
- `right`/`left` đổi một ô nếu còn trong miền. `collect` tại ô 2 nhận đúng một kiện và kết thúc màn với điểm 1.
- `tick(dt)` chỉ cộng thời gian gameplay khi có scene hiện tại, không chuyển tiếp, không có handle pause và màn chưa kết thúc.
- Khi chuyển, scene cũ bị chặn gameplay nhưng còn dữ liệu. Scene mới chỉ thay nó sau khi khởi tạo thành công.
- Nạp hoặc khởi tạo thất bại giữ scene cũ. Yêu cầu bị thay hoặc bị hủy không được commit, nhưng tài nguyên đến muộn vẫn được trả.
- Có tối đa hai tác vụ tải chưa kết thúc. Tác vụ thứ ba trả `busy` và không thay yêu cầu mới nhất.
- `close()` chặn dùng ngay, dọn scene hiện tại; các tài nguyên của tác vụ chưa kết thúc được trả khi chúng thật sự đến. Đóng logic không đồng nghĩa tất cả I/O nền đã kết thúc.
- Mỗi lần tải thành công trong mô hình có một lease riêng; số lease sống và instance sống là bằng chứng kiểm tra. Cache chia sẻ không được mô phỏng.

Bộ nạp có điều khiển cho phép chủ động hoàn tất request theo thứ tự tùy ý. Vì vậy phép thử không phụ thuộc tốc độ đĩa hay bộ định thời thật. Mã này dùng Node.js có hỗ trợ private fields; lưu thành `scene-lifecycle.cjs`, chạy `node scene-lifecycle.cjs`.

### 5.2. Mã nguồn đầy đủ

```javascript
"use strict";
const assert = require("node:assert/strict");

class Scope {
  #items = [];
  #closed = false;
  defer(cleanup) {
    if (this.#closed) throw new Error("scope already closed");
    if (typeof cleanup !== "function") throw new TypeError("cleanup required");
    this.#items.push(cleanup);
  }
  dispose() {
    if (this.#closed) return [];
    this.#closed = true;
    const errors = [];
    while (this.#items.length) {
      try { this.#items.pop()(); }
      catch (error) { errors.push(String(error?.message ?? error)); }
    }
    return errors;
  }
}

class ControlledLoader {
  #pending = new Map();
  #live = new Set();
  released = [];
  load(name, id) {
    if (this.#pending.has(id)) throw new Error("duplicate request id");
    return new Promise((resolve, reject) => {
      this.#pending.set(id, { name, resolve, reject });
    });
  }
  complete(id, { loadError = false, initError = false } = {}) {
    const job = this.#pending.get(id);
    if (!job) throw new Error("unknown request");
    this.#pending.delete(id);
    if (loadError) {
      job.reject(new Error("asset load failed"));
      return;
    }
    this.#live.add(id);
    let freed = false;
    job.resolve(Object.freeze({
      id, name: job.name, initError,
      release: () => {
        if (freed) return false;
        freed = true;
        this.#live.delete(id);
        this.released.push(id);
        return true;
      }
    }));
  }
  read() {
    return {
      pending: [...this.#pending.keys()].sort((a, b) => a - b),
      assets: [...this.#live].sort((a, b) => a - b)
    };
  }
}

function mountRoom(lease, scope, liveInstances) {
  // Giả lập cấp instance; mỗi cấp phát có cleanup được đăng ký ngay.
  if (liveInstances.has(lease.id)) throw new Error("duplicate instance");
  liveInstances.add(lease.id);
  scope.defer(() => liveInstances.delete(lease.id));
  let dead = false;
  scope.defer(() => { dead = true; });
  if (lease.initError) throw new Error("scene initialization failed");

  let x = 0, score = 0, elapsed = 0;
  return Object.freeze({
    command(action) {
      if (dead || score === 1) return false;
      if (action === "right" && x < 2) { x += 1; return true; }
      if (action === "left" && x > 0) { x -= 1; return true; }
      if (action === "collect" && x === 2) { score = 1; return true; }
      return false;
    },
    tick(dt) {
      if (dead || score === 1) return false;
      elapsed += dt;
      return true;
    },
    read() { return Object.freeze({ x, score, elapsed }); }
  });
}

class SceneDirector {
  #load;
  #mount;
  #current = null;
  #pending = null;
  #jobs = new Set();
  #pauses = new Map();
  #closed = false;
  #next = 1;
  #errors = [];
  #allowed = new Set(["camp", "garden", "bridge"]);
  constructor(load, mount) { this.#load = load; this.#mount = mount; }
  #latest(ticket) { return !this.#closed && this.#pending === ticket; }
  #capture(errors) {
    this.#errors.push(...errors);
    if (this.#errors.length > 20) this.#errors.splice(0, this.#errors.length - 20);
  }
  #canRun() {
    return !this.#closed && this.#current !== null &&
      this.#pending === null && this.#pauses.size === 0;
  }
  async switchTo(name) {
    if (this.#closed) return { status: "closed" };
    if (!this.#allowed.has(name)) return { status: "invalid" };
    if (this.#jobs.size >= 2) return { status: "busy" };
    const ticket = Object.freeze({ id: this.#next++, name });
    this.#pending = ticket; // Chỉ yêu cầu được chấp nhận mới thay quyền commit.
    this.#jobs.add(ticket);
    let scope = new Scope();
    try {
      const lease = await this.#load(name, ticket.id);
      scope.defer(() => lease.release()); // Kể cả kết quả vừa trở thành cũ.
      if (lease.name !== name) throw new Error("wrong asset for request");
      if (!this.#latest(ticket)) return { status: "cancelled", id: ticket.id };
      const scene = this.#mount(lease, scope);
      if (!this.#latest(ticket)) return { status: "cancelled", id: ticket.id };
      const old = this.#current;
      this.#current = { id: ticket.id, name, scene, scope };
      this.#pending = null;
      scope = null; // Quyền sở hữu được chuyển sang #current tại commit.
      if (old) this.#capture(old.scope.dispose());
      return { status: "committed", id: ticket.id };
    } catch (error) {
      if (!this.#latest(ticket)) return { status: "cancelled", id: ticket.id };
      return { status: "failed", id: ticket.id,
        error: String(error?.message ?? error) };
    } finally {
      if (this.#pending === ticket) this.#pending = null;
      this.#jobs.delete(ticket);
      if (scope) this.#capture(scope.dispose());
    }
  }
  cancelPending() {
    if (this.#closed || this.#pending === null) return false;
    this.#pending = null;
    return true; // Vô hiệu hóa quyền, KHÔNG tuyên bố I/O đã dừng.
  }
  holdPause(reason) {
    if (this.#closed) throw new Error("director closed");
    if (typeof reason !== "string" || !reason.trim()) throw new Error("reason required");
    const key = Symbol(reason);
    this.#pauses.set(key, reason);
    let returned = false;
    return () => {
      if (returned) return false;
      returned = true;
      return this.#pauses.delete(key);
    };
  }
  command(action) {
    return this.#canRun() ? this.#current.scene.command(action) : false;
  }
  tick(dt) {
    if (!Number.isFinite(dt) || dt < 0) throw new RangeError("invalid dt");
    return this.#canRun() ? this.#current.scene.tick(dt) : false;
  }
  read() {
    const phase = this.#closed ? "closed" : this.#pending ? "loading" :
      !this.#current ? "empty" : this.#pauses.size ? "paused" : "active";
    return Object.freeze({
      phase, pendingId: this.#pending?.id ?? null,
      outstanding: this.#jobs.size, pauseCount: this.#pauses.size,
      current: this.#current ? Object.freeze({
        id: this.#current.id, name: this.#current.name,
        ...this.#current.scene.read()
      }) : null,
      cleanupErrors: Object.freeze([...this.#errors])
    });
  }
  close() {
    if (this.#closed) return false;
    this.#closed = true;
    this.#pending = null;
    this.#pauses.clear();
    const old = this.#current;
    this.#current = null;
    if (old) this.#capture(old.scope.dispose());
    return true;
  }
}

async function demo() {
  const loader = new ControlledLoader();
  const instances = new Set();
  const director = new SceneDirector(
    (name, id) => loader.load(name, id),
    (lease, scope) => mountRoom(lease, scope, instances)
  );
  const start = director.switchTo("camp");
  assert.equal(director.read().phase, "loading");
  const campId = director.read().pendingId;
  loader.complete(campId);
  assert.equal((await start).status, "committed");
  assert.equal(director.command("right"), true);
  director.tick(0.25);
  assert.equal(director.read().current.x, 1);

  const releaseMenu = director.holdPause("menu");
  const releaseConfirm = director.holdPause("confirm");
  assert.equal(director.command("right"), false);
  assert.equal(director.tick(5), false);
  assert.equal(releaseMenu(), true);
  assert.equal(releaseMenu(), false);
  assert.equal(director.read().phase, "paused");
  releaseConfirm();
  assert.equal(director.read().current.elapsed, 0.25);

  const a = director.switchTo("garden");
  const aId = director.read().pendingId;
  const b = director.switchTo("bridge");
  const bId = director.read().pendingId;
  assert.equal((await director.switchTo("garden")).status, "busy");
  assert.equal(director.read().pendingId, bId);
  assert.equal(director.command("right"), false);
  loader.complete(bId);
  assert.equal((await b).status, "committed");
  assert.equal(director.read().current.name, "bridge");
  assert.equal(instances.has(campId), false);
  loader.complete(aId); // A hoàn tất SAU B, không được thay B.
  assert.equal((await a).status, "cancelled");
  assert.deepEqual(loader.read().assets, [bId]);
  assert.deepEqual([...instances], [bId]);

  const initFail = director.switchTo("garden");
  const badId = director.read().pendingId;
  loader.complete(badId, { initError: true });
  assert.equal((await initFail).status, "failed");
  assert.equal(director.read().current.id, bId);
  assert.deepEqual([...instances], [bId]);
  assert.deepEqual(loader.read().assets, [bId]);

  const loadFail = director.switchTo("garden");
  loader.complete(director.read().pendingId, { loadError: true });
  assert.equal((await loadFail).status, "failed");
  assert.equal(director.read().phase, "active");
  const cancel = director.switchTo("garden");
  const cancelId = director.read().pendingId;
  assert.equal(director.cancelPending(), true);
  assert.equal(director.read().phase, "active");
  loader.complete(cancelId);
  assert.equal((await cancel).status, "cancelled");
  assert.deepEqual(loader.read().assets, [bId]);

  const oldPause = director.holdPause("settings");
  const last = director.switchTo("garden");
  const lastId = director.read().pendingId;
  assert.equal(director.close(), true);
  assert.equal(director.close(), false);
  assert.equal(director.read().outstanding, 1); // Tải vẫn còn tồn tại.
  assert.equal(oldPause(), false);
  assert.equal(director.command("right"), false);
  loader.complete(lastId);
  assert.equal((await last).status, "cancelled");
  assert.equal(director.read().outstanding, 0);
  assert.deepEqual(loader.read().assets, []);
  assert.equal(instances.size, 0);
  assert.equal((await director.switchTo("camp")).status, "closed");

  const order = [];
  const scope = new Scope();
  scope.defer(() => order.push("asset"));
  scope.defer(() => { order.push("listener"); throw new Error("cleanup failed"); });
  scope.defer(() => order.push("stop producer"));
  assert.equal(scope.dispose().length, 1);
  assert.deepEqual(order, ["stop producer", "listener", "asset"]);
  assert.deepEqual(scope.dispose(), []);
  assert.throws(() => scope.defer(() => {}), /closed/);
  console.log("PASS: load, commit, pause, stale result, failure, close, cleanup");
}

module.exports = { Scope, ControlledLoader, mountRoom, SceneDirector, demo };
if (require.main === module) {
  demo().catch(error => { console.error(error); process.exitCode = 1; });
}
```

### 5.3. Đọc dấu vết thay vì chỉ nhìn dòng PASS

Các ID trong một lượt chạy demo tăng theo yêu cầu được chấp nhận, không theo tên scene:

| Thời điểm | Scene hiện tại | Yêu cầu có quyền commit | Kết quả cần thấy |
| --- | --- | --- | --- |
| Tải `camp`, ID 1 | Chưa có | 1 | Gameplay bị chặn cho tới khi 1 khởi tạo xong |
| `camp` hoạt động | `camp`, ID 1 | Không có | Đi sang ô 1, thời gian gameplay 0,25 giây |
| Giữ `menu` và `confirm` | `camp`, ID 1 | Không có | Trả một handle vẫn chưa resume; nghỉ 5 giây không cộng vào gameplay |
| Yêu cầu `garden`, ID 2, rồi `bridge`, ID 3 | `camp`, ID 1, bị chặn | 3 | Yêu cầu thứ ba bị `busy`, không thay ID 3 |
| Hoàn tất 3 trước 2 | `bridge`, ID 3 | Không có | ID 1 được dọn, ID 2 còn outstanding nhưng không được kích hoạt |
| Hoàn tất 2 | `bridge`, ID 3 | Không có | Lease của 2 được trả, instance của 2 không được tạo |
| ID 4 lỗi khởi tạo | `bridge`, ID 3 | Không có | Cả instance tạm và lease của 4 được thu hồi |
| ID 5 lỗi tải | `bridge`, ID 3 | Không có | Không có lease mới, scene cũ trở về quyền hoạt động |
| Hủy ID 6 rồi nhận kết quả 6 | `bridge`, ID 3 | Không có | Kết quả bị loại, lease 6 vẫn được trả |
| Đóng trong khi tải ID 7 | Không có | Không có | ID 3 được dọn ngay; ID 7 chưa xong nên outstanding vẫn là 1 |
| Nhận kết quả 7 sau đóng | Không có | Không có | Lease 7 được trả; assets, instances và outstanding đều về 0 |

Đoạn kiểm tra `Scope` cuối demo cố ý có một cleanup ném lỗi. Nó chứng minh các cleanup khác vẫn được thử và lỗi được thu thập, không chứng minh một tài nguyên thật bên trong cleanup đã được thu hồi. Với tài nguyên engine, ghi thêm ID/hạng mục lỗi và xác minh hậu điều kiện phù hợp.

### 5.4. Vì sao thiết kế như vậy?

1. **Scene cũ được giữ tới commit:** thử tải lỗi không làm mất vị trí cũ. Đổi lại, phải tính ngân sách bộ nhớ cho phần chồng lấp; không chọn cách này vô điều kiện trên thiết bị ít bộ nhớ.
2. **Quyền commit gắn với ticket:** ID 2 vẫn có thể hoàn tất nhưng không còn quyền thay ID 3. Giữ dữ liệu và quyền sử dụng tách nhau cũng xử lý hai yêu cầu cùng tên.
3. **Scope đăng ký cleanup ngay sau cấp phát:** khởi tạo lỗi giữa chừng vẫn có đường trả tài nguyên đã nhận. Dọn lặp không làm giảm bộ đếm hoặc release cùng quyền hai lần.
4. **Pause được suy từ các quyền độc lập:** menu, xác nhận và chuyển scene không ghi đè cờ của nhau. Người đóng menu chỉ trả quyền mình giữ.
5. **Input đi qua director:** không giữ tham chiếu ngoài tới `scene.command`. Trong mô hình này lệnh gửi lúc chuyển bị từ chối, không được để dành cho scene tiếp theo.
6. **Giới hạn outstanding tính tới khi tác vụ thật sự settle:** hủy quyền commit không làm bộ điều phối giả vờ đã giảm tải. Khi cả hai tác vụ chưa kết thúc, yêu cầu mới phải chờ thay vì tạo thêm vô hạn.

Mô hình vẫn có giới hạn rõ ràng. Nó không triển khai hủy I/O thật, timeout, thanh tiến độ, tải từng phần, streaming world, lưu tiến độ bền vững hoặc trình dựng hình. Nếu loader không bao giờ settle, permit vẫn bị giữ; dự án thật cần hợp đồng timeout/hủy và cách chốt kết thúc tài nguyên của loader. Không tự xóa permit sớm rồi bỏ mặc tác vụ nền có thể còn cấp phát. Sau khi thêm API hủy, vẫn giữ kiểm tra ticket và thu hồi kết quả đến muộn.

## 6. Ghép hợp đồng vào engine mà không suy từ tên callback

### Godot

Tài liệu `SceneTree` mô tả quản lý scene và trạng thái pause của cây. Cần đối chiếu thứ tự đổi scene và thời điểm scene mới sẵn sàng ở đúng phiên bản đang dùng; đừng coi giá trị trả về khi yêu cầu chuyển là ảnh chụp “mọi node đã sẵn sàng”. Khi cần giữ một lớp chuyển tiếp hoặc coordinator sống qua scene, đặt quyền sở hữu của nó ở phạm vi phù hợp, tránh để cả bản cũ và bản mới cùng tự điều phối. [SceneTree](https://docs.godotengine.org/en/stable/classes/class_scenetree.html)

Với tải nền bằng `ResourceLoader`, tách yêu cầu nạp, kiểm tra trạng thái và nhận kết quả. Nhận tài nguyên khi chưa sẵn sàng có thể chặn luồng gọi; việc dùng một API có chữ “threaded” không tự bảo đảm toàn bộ đường chuyển không block. Khâu tạo/thêm đối tượng vào cây phải theo hợp đồng luồng của API engine. [Background loading](https://docs.godotengine.org/en/stable/tutorials/io/background_loading.html)

Chọn process mode cho các node gameplay và UI theo ma trận pause đã thiết kế. Đặc biệt, ngừng xử lý frame không có nghĩa mọi signal đều bị vô hiệu hóa; callback vẫn cần kiểm tra phiên và quyền nếu có thể đến sau khi pause/rời scene. [Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html)

### Unity

Tách lựa chọn nạp thay thế hoặc cộng thêm scene khỏi quyết định scene nào được phép nhận gameplay. Với một scene được nạp cộng thêm, có mặt trong tập scene đã nạp không đồng nghĩa nó được quyền điều phối nhân vật, UI hoặc âm thanh hiện tại. Thiết kế nghiệm thu riêng cho adapter dùng `LoadSceneAsync`, gắn với phiên bản và chế độ nạp của dự án. [Unity 6.0: LoadSceneAsync](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/scenemanagement/scenemanager/loadsceneasync)

Khi gỡ scene, đọc rõ phần nào của đối tượng và tài nguyên được thu hồi bởi API và phần nào còn do cache/tham chiếu khác giữ. Không lấy việc một scene không còn trong danh sách làm bằng chứng mọi asset liên quan đã giải phóng. [Unity 6.0: UnloadSceneAsync](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/scenemanagement/scenemanager/unloadsceneasync)

Ví dụ Node của bài kiểm chứng hợp đồng điều phối, không thực thi các API trên. Để nghiệm thu tích hợp thật, cần ít nhất một lượt chuyển qua lại, lỗi tải có chủ đích, pause/UI, thay scene nhanh và thoát giữa chừng trên đúng bản chạy. Ghi rõ phần nào đã quan sát, không đổi tên một thử nghiệm mô phỏng thành kiểm chứng engine.

## Lỗi thường gặp và cách sửa

| Cách làm hoặc biểu hiện | Hệ quả | Cách sửa ở đúng ranh giới |
| --- | --- | --- |
| Nhận được asset rồi lập tức bật input nhân vật | Tham chiếu, spawn hoặc collider có thể chưa sẵn sàng | Tách khởi tạo khỏi commit; chỉ mở cổng gameplay sau bất biến đầu phiên |
| Completion cũ chỉ kiểm tra tên scene | Hai lượt cùng tên có thể ghi đè trạng thái của nhau | So ticket/phiên cụ thể, không so riêng chuỗi tên |
| Kết quả stale thì `return` mà không release | Rò lease hoặc cache giữ tài nguyên ngoài chủ đích | Nhận quyền tài nguyên vào scope trước khi kiểm tra stale |
| Đóng bảng xác nhận gọi `paused=false` | Nhân vật chạy khi menu còn mở | Mỗi lớp giữ/trả đúng pause handle của mình |
| Chỉ đặt time scale bằng 0 rồi bỏ qua callback | Signal, mạng hoặc completion nền vẫn có thể tới | Chốt quyền thay đổi dữ liệu theo phiên và cổng hoạt động, không chỉ theo delta |
| Xóa scene cũ trước, nhưng hứa “tải lỗi sẽ resume” | Không còn đối tượng/dữ liệu hợp lệ để quay lại | Giữ cũ tới commit hoặc thiết kế khôi phục thật từ snapshot/màn an toàn |
| Cleanup ném lỗi thì dừng cả chuỗi | Các quyền tiếp theo còn sống, khó tìm nguồn rò | Thử cleanup độc lập, thu lỗi và xác minh tài nguyên còn tồn tại |
| Tính thời gian nghỉ thành một bước ngay khi resume | Nhảy trạng thái, hết hạn bất ngờ hoặc xuyên hình học | Reset mốc thời gian; dùng chính sách ngoại tuyến riêng nếu có |

Các phép thử cần quan sát cả **điều không xảy ra**: không tăng điểm ở scene cũ, không sinh instance từ kết quả hết quyền, không release lease đang được chủ sở hữu khác giữ và không resume khi còn lý do pause.

## Bài thực hành

### Bài 1. Đối chiếu hai completion ngược thứ tự

Một director đang có `camp` ID 10, vị trí 1, điểm 0. Không có pause handle. Chấp nhận yêu cầu `garden` ID 11, sau đó `bridge` ID 12; giới hạn outstanding là hai. Kết quả 12 đến trước, khởi tạo thành công, rồi kết quả 11 mới đến. Hai lease này độc lập.

Lập bảng sau mỗi bước: scene hiện tại, có được nhận `right` không, outstanding, ID lease phải trả. Nêu liệu ID 11 có được tạo instance hay không. Không giả định gọi hủy đã dừng I/O.

### Bài 2. Quyền pause và khôi phục sau lỗi

`garden` ID 20 đang ở ô 1, thời gian gameplay 2 giây. Menu giữ handle M, bảng xác nhận giữ C. Có yêu cầu chuyển `bridge` ID 21. Trong lúc tải, C được trả rồi M được trả; sau đó tài nguyên 21 tới nhưng khởi tạo lỗi sau khi đã tạo instance tạm. Giả sử không có cleanup nào lỗi.

Viết dấu vết cổng hoạt động, vị trí/thời gian của ID 20 và tài nguyên cần dọn. Trả lời có cộng thời gian người chơi chờ vào bước gameplay tiếp theo không, và vì sao.

### Bài 3. Thiết kế đường đóng ứng dụng

Ứng dụng có một lease cache cấp ứng dụng A, scene hiện tại S giữ một lease riêng tới cùng tài nguyên, scene còn hai observer và một hiệu ứng đang dùng nó. Tác vụ tải T của scene kế tiếp chưa hoàn tất. API hủy của T chỉ mang tính hợp tác; T có thể trả thêm lease B sau khi ứng dụng đã đóng logic.

Viết thứ tự thu hồi có chủ sở hữu, điều kiện để callback T không được gắn scene, và hai số liệu/log để phân biệt “đã chặn sử dụng” với “đã thu hồi xong”. Không yêu cầu hủy tài nguyên chia sẻ ngay khi scene S biến mất.

### Bài 4. Hủy quyền không trả sớm suất tải

Dùng nguyên hợp đồng của chương trình mẫu, mỗi ca bắt đầu bằng một director mới. Đã tải và commit thành công `bridge` ID 1, cho nó đi tới ô 1 rồi chạy `tick(2)`; outstanding bằng 0. Sau đó thực hiện đúng thứ tự sau, không gửi thêm lệnh di chuyển:

1. Giữ pause handle M cho menu.
2. Yêu cầu `camp` ID 2, rồi gọi `cancelPending()` trước khi loader trả kết quả.
3. Yêu cầu `garden` ID 3; ngay sau đó thử yêu cầu thêm `camp` khi cả 2 và 3 chưa kết thúc.
4. Trả handle M.
5. Loader trả thành công lease 2; chờ Promise của 2 settle.
6. Yêu cầu `bridge` lần nữa. Yêu cầu được chấp nhận tiếp theo mang ID 4, thay quyền commit của 3.
7. Loader của 3 báo lỗi tải; chờ Promise 3 settle.
8. Loader của 4 trả lease nhưng `initError=true`; chờ Promise 4 settle.
9. Gọi `tick(0.5)`, rồi đóng director.

Lập bảng `phase`, `pendingId`, outstanding, cổng gameplay và lease/instance còn sống sau từng mốc. Cho biết kết quả của từng Promise; vì sao yêu cầu bị `busy` không lấy ID 4; vì sao lỗi tải 3 không được xóa yêu cầu 4. Nêu ba assertion kiểm tra riêng giới hạn công việc, rollback khởi tạo và số dư tài nguyên cuối cùng. Giả sử cleanup đều thành công; không coi `cancelPending()` là hủy I/O thật.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1:**

| Sau bước | Scene hiện tại | Nhận `right`? | Outstanding | Trả lease |
| --- | --- | --- | --- | --- |
| Trước yêu cầu | `camp` 10 | Có, theo luật ô | 0 | Chưa có |
| Chấp nhận 11 | `camp` 10 | Không, đang chuyển | 1 | Chưa có |
| Chấp nhận 12 | `camp` 10 | Không | 2 | Chưa có |
| 12 khởi tạo và commit | `bridge` 12 | Có, nếu không thêm pause | 1 | Lease của 10, khi dọn scene cũ |
| 11 tới | `bridge` 12 | Có | 0 | Lease 11 ngay trong scope tạm |

Không tạo instance 11 vì ticket của nó đã mất quyền trước mốc tạo. Tác vụ 11 vẫn được tính outstanding cho tới khi thật sự settle; đó là lý do nhận kết quả và trả tài nguyên vẫn là công việc bắt buộc.

**Bài 2:** Khi M và C đều giữ, ID 20 bị chặn. Trả C vẫn còn M. Trả M không mở gameplay vì yêu cầu 21 còn pending. Khởi tạo 21 lỗi phải dọn instance tạm trước rồi trả lease của 21; scene hiện tại vẫn là ID 20 ở ô 1, thời gian 2 giây. Khi pending được xóa và không còn pause handle, ID 20 mới chạy tiếp. Không cộng cả thời gian chờ vào `dt` đầu tiên: đồng hồ gameplay đã dừng theo hợp đồng, trong khi UI/loading có đồng hồ khác. Dự án cần lấy lại mốc thời gian khi resume.

**Bài 3:** Chủ ứng dụng đóng cổng scene, vô hiệu hóa ticket T, ngừng phát sinh công việc và yêu cầu hủy T. Chủ scene S tháo hai observer, dừng hiệu ứng, gỡ instance rồi trả lease của S. Cache ứng dụng trả quyền A theo vòng đời ứng dụng, không để scene tự trả thay. Khi T trả lease B, callback nhận ra coordinator đã đóng hoặc ticket không còn hiện hành, không tạo/gắn instance và trả B. Nếu API yêu cầu main thread để giải phóng, việc trả phải được đưa tới bộ điều phối thu hồi còn sống đúng phạm vi.

Có thể ghi `closed=true`/`canAcceptGameplay=false` ngay khi chặn quyền, và ghi số outstanding cùng số lease/đăng ký còn sống để chốt kết thúc tài nguyên. Chỉ báo thu hồi xong khi các hậu điều kiện đạt; log “đã gọi cancel” chưa đủ. Nếu một cleanup lỗi, ghi tài nguyên chưa trả và không tuyên bố mọi tài nguyên đã biến mất.

**Bài 4:** Quyền điều phối được tính độc lập với công việc còn tồn tại. Bảng dưới đọc trạng thái sau khi mỗi thao tác đồng bộ hoặc Promise vừa nêu đã hoàn tất; cổng là quyền nhận gameplay, không phải một lệnh thực sự được gửi để thăm dò.

| Sau mốc | `phase` | `pendingId` | Outstanding | Cổng gameplay | Lease / instance sống |
| --- | --- | --- | --- | --- | --- |
| Chuẩn bị ID 1 | `active` | `null` | 0 | Mở | Lease 1 / instance 1 |
| Giữ M | `paused` | `null` | 0 | Đóng | 1 / 1 |
| Yêu cầu 2 | `loading` | 2 | 1 | Đóng | 1 / 1 |
| Hủy quyền 2 | `paused` | `null` | 1 | Đóng | 1 / 1 |
| Yêu cầu 3 | `loading` | 3 | 2 | Đóng | 1 / 1 |
| Yêu cầu thêm bị từ chối | `loading` | 3 | 2 | Đóng | 1 / 1 |
| Trả M | `loading` | 3 | 2 | Đóng | 1 / 1 |
| Lease 2 tới, Promise 2 settle | `loading` | 3 | 1 | Đóng | 1 / 1; lease 2 đã trả, không tạo instance 2 |
| Yêu cầu 4 | `loading` | 4 | 2 | Đóng | 1 / 1 |
| Lỗi tải 3 settle | `loading` | 4 | 1 | Đóng | 1 / 1; lỗi tải không cấp lease 3 |
| Khởi tạo 4 lỗi, Promise 4 settle | `active` | `null` | 0 | Mở | 1 / 1; instance tạm 4 và lease 4 đã được dọn |
| `tick(0.5)` | `active` | `null` | 0 | Mở | 1 / 1; ô vẫn 1, elapsed = 2,5 giây |
| `close()` | `closed` | `null` | 0 | Đóng | Không còn lease hoặc instance |

Promise 2 trả `cancelled`; Promise yêu cầu thêm trả `busy`; Promise 3 trả `cancelled` vì nó đã mất quyền, kể cả kết quả đến là lỗi; Promise 4 trả `failed` vì lỗi thuộc yêu cầu mới nhất. `busy` được kiểm tra trước khi tăng bộ đếm ID nên không tạo ticket mới. Trong `finally`, chỉ ticket bằng `#pending` mới được xóa pending; nếu 3 xóa vô điều kiện thì nó sẽ mở gameplay cũ trong khi 4 còn khởi tạo.

Ba kiểm tra cần có: (a) sau hủy 2 và nhận 3, outstanding vẫn là 2 và lần thử thêm không đổi pending 3; (b) sau 4 thất bại, `current.id===1`, vị trí 1, elapsed vẫn 2, assets/instances chỉ chứa 1; (c) sau đóng, outstanding bằng 0 và cả hai tập tài nguyên rỗng. Lease 2 và 4 mỗi cái được trả đúng một lần; sau đóng lease 1 cũng chỉ được trả một lần. Không cộng thời gian chờ vào elapsed vì không có tick gameplay hợp lệ trong khoảng chuyển.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao đã nạp tài nguyên chưa đủ để mở input và đồng hồ gameplay?
2. Một yêu cầu đã bị hủy quyền commit nhưng chưa settle có còn chiếm suất outstanding không? Hậu quả nếu trả suất ngay là gì?
3. Nếu hai yêu cầu cùng tên scene, kiểm tra tên có bảo vệ được kết quả mới hơn không?
4. Khi một cleanup ném lỗi, có thể báo “đã đóng” và “đã thu hồi xong” cùng lúc không? Cần bằng chứng gì?
5. Vì sao trả pause handle của bảng xác nhận chưa chắc làm gameplay chạy tiếp, ngay cả khi menu cũng vừa đóng?
6. Nếu thiết bị không đủ bộ nhớ giữ scene cũ trong lúc tải mới, hợp đồng phục hồi sau lỗi cần thay đổi thế nào?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nạp chỉ cấp dữ liệu hoặc lease; instance có thể chưa được dựng, tham chiếu chưa nối và bất biến spawn chưa đạt. Chỉ mở gameplay sau khởi tạo và commit của đúng yêu cầu, không từ một tín hiệu tải chung.
2. Có. Suất theo công việc thực sự còn tồn tại, không theo mong muốn dùng kết quả. Trả sớm cho phép chuỗi bấm chuyển/hủy tạo vô hạn tải nền dù bộ đếm trông nhỏ, làm vỡ ngân sách CPU, I/O hoặc bộ nhớ.
3. Không. Hai lần cùng tên có thể thuộc hai ticket hoặc phiên khác nhau. So danh tính yêu cầu hiện hành và trạng thái mở của coordinator tại các ranh giới chờ; kết quả cũ vẫn phải trả lease dù không được tạo instance.
4. Có thể đánh dấu đóng logic để chặn mọi sử dụng mới, nhưng không được suy ra tài nguyên đã thu hồi. Thu lỗi theo ID, tiếp tục thử các cleanup khác rồi kiểm tra lease, instance, listener và outstanding trong phạm vi; một lần gọi release thất bại không phải bằng chứng tài nguyên đã biến mất.
5. Có thể vẫn đang chuyển scene hoặc một chủ sở hữu khác còn giữ pause. Điều kiện chạy là có scene hiện tại, không pending, không còn handle và coordinator chưa đóng; mỗi lớp chỉ trả quyền của chính nó.
6. Phải giữ dữ liệu đủ khôi phục hoặc có màn chuyển tiếp/an toàn trước khi dọn scene cũ. Khi đối tượng cũ đã bị dọn, không hứa resume bằng cách trả lại con trỏ; cần dựng lại từ snapshot hợp lệ hoặc chuyển tới đích phục hồi đã thiết kế và kiểm tra.

</details>

## Checklist nghiệm thu vòng đời scene

- [ ] Phân biệt được mốc nạp, khởi tạo, commit, khung đầu và thu hồi bằng dữ kiện/log cụ thể.
- [ ] Chỉ scene đã commit mới được nhận gameplay; input trong lúc chuyển không rơi sang scene mới.
- [ ] Ticket và quyền phiên được kiểm tra sau mỗi lần chờ và trước khi công bố scene hiện tại.
- [ ] Kết quả cũ thành công trả lease đúng một lần; kết quả cũ thất bại không xóa pending mới.
- [ ] Giới hạn tải đếm mọi công việc chưa settle; yêu cầu busy không thay ticket đang được chấp nhận.
- [ ] Khởi tạo lỗi thu hồi instance tạm và lease theo thứ tự ngược mà vẫn bảo toàn scene cũ nếu chiến lược cho phép.
- [ ] Menu, bảng xác nhận và lý do pause khác giữ/trả handle độc lập, không giảm lặp hoặc xóa quyền của nhau.
- [ ] Gameplay không tích lũy thời gian chờ; lấy lại mốc thời gian khi resume và xác định chính sách cho UI/loading.
- [ ] Close chặn quyền ngay, chịu được gọi lại, tiếp tục nhận và trả kết quả tải đến muộn.
- [ ] Cleanup lỗi vẫn cho các cleanup còn lại được thử; báo rõ tài nguyên chưa xác minh thu hồi thay vì chỉ báo đã gọi hàm.
- [ ] Ca chạy engine thật được ghi riêng với mô phỏng Node, gồm đổi scene nhanh, lỗi tải, pause/UI và thoát giữa chừng trên bản đã chốt.

## Ghi nhớ khi mở rộng một đường chuyển scene

Một đường vòng đời đáng tin có thể giải thích được năm câu hỏi:

1. Scene nào đang có quyền thay đổi gameplay?
2. Ticket và dữ kiện nào chứng minh một kết quả tải còn hợp lệ?
3. Có những lý do pause nào, ai giữ và ai được trả chúng?
4. Mỗi đối tượng, đăng ký và lease sẽ được dọn bởi ai, kể cả khi khởi tạo dở dang?
5. Bằng chứng nào phân biệt dừng sử dụng với thu hồi xong?

Bắt đầu bằng ít trạng thái và ít chủ sở hữu, nhưng giữ ranh giới rõ. Khi thêm chuyển cảnh có hoạt ảnh, streaming, tải mạng hoặc game nhiều người, mở rộng hợp đồng đang có thay vì nhét mọi trường hợp vào một callback “scene ready”.

## Tài liệu tham khảo

- [Godot Engine: SceneTree](https://docs.godotengine.org/en/stable/classes/class_scenetree.html): tra quản lý scene, đổi scene, pause và các mốc sẵn sàng của cây theo phiên bản.
- [Godot Engine: Background loading](https://docs.godotengine.org/en/stable/tutorials/io/background_loading.html): tra đường yêu cầu, kiểm tra trạng thái và nhận tài nguyên được nạp nền; lưu ý điểm có thể block.
- [Godot Engine: Pausing games and process mode](https://docs.godotengine.org/en/stable/tutorials/scripting/pausing_games.html): đối chiếu xử lý gameplay, UI, signal và physics khi pause.
- [Unity 6.0: SceneManager.LoadSceneAsync](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/scenemanagement/scenemanager/loadsceneasync): tra chế độ nạp và hợp đồng tác vụ scene khi viết adapter Unity.
- [Unity 6.0: SceneManager.UnloadSceneAsync](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/scenemanagement/scenemanager/unloadsceneasync): đối chiếu gỡ đối tượng scene với vòng đời asset và tham chiếu còn giữ.

Các trang Godot dùng nhánh `stable`, có thể thay đổi theo thời gian. Khi triển khai thật, chốt phiên bản engine, tài liệu và thiết bị thử. Quy trình điều phối, luật ba khu và số liệu trong bài là thiết kế riêng để học, không phải benchmark hoặc mặc định cam kết của các engine.
