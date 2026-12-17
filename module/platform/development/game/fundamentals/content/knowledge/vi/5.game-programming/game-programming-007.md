# Quản lý tài nguyên, tham chiếu và lỗi đối tượng đã hủy

> **Trọng tâm bài học:** quản lý quyền sử dụng tài nguyên cùng danh tính của đối tượng, phiên và yêu cầu đang được phép nhận kết quả. **Nguyên tắc cốt lõi:** làm mất hiệu lực trước khi dọn dẹp, rồi chuyển hoặc trả mọi quyền được cấp; còn biến tham chiếu và đã gửi lệnh hủy đều chưa chứng minh thao tác tiếp theo an toàn.

## Mục tiêu học tập

- Phân biệt khả năng truy cập một biến với tính hợp lệ của đối tượng trong vòng đời game.
- Chỉ định nơi sở hữu, nơi mượn và điều kiện giải phóng cho tài nguyên riêng hoặc dùng chung.
- Thiết kế thao tác hủy lặp lại an toàn, ngăn nhận việc mới trước khi dọn tài nguyên.
- Chặn kết quả bất đồng bộ cũ bằng danh tính đối tượng, phiên và mã yêu cầu phù hợp.
- Lập dấu vết kiểm chứng việc trả tài nguyên, tháo đăng ký và xử lý đối tượng đã bị thu hồi.

Một bảng giao diện vẫn còn biến trỏ tới nhân vật cũ, một yêu cầu tải hình hoàn tất sau khi đổi màn, hay một texture dùng chung bị giải phóng khi chỉ một sprite biến mất: cả ba đều là vấn đề vòng đời, nhưng không có cùng cách sửa. Thêm một lần kiểm tra `null` có thể che triệu chứng mà vẫn để lại tài nguyên, đăng ký sự kiện hoặc kết quả gửi nhầm cho đối tượng mới.

Bài học này xây dựng một hợp đồng rõ ràng giữa **đối tượng sử dụng**, **nơi sở hữu tài nguyên** và **công việc có thể hoàn tất muộn**. Ví dụ dùng JavaScript chạy bằng Node để nhìn thấy từng lần giữ và trả quyền sử dụng. Nó mô phỏng tài nguyên, không cấp phát texture GPU hay thực hiện tải mạng thật.

## 1. “Còn tham chiếu” không đồng nghĩa với “còn được phép dùng”

Cần trả lời riêng bốn câu hỏi:

| Câu hỏi | Ví dụ | Điều câu trả lời chưa chứng minh |
| :--- | :--- | :--- |
| Biến có chứa một giá trị không? | Biến `target` chứa một object JavaScript. | Object đó vẫn thuộc màn chơi hiện tại. |
| Đối tượng còn tồn tại ở tầng engine không? | Một node chưa bị giải phóng. | Nó chưa bị đánh dấu chờ hủy hoặc ngừng tương tác. |
| Đối tượng còn là đúng thực thể được yêu cầu không? | Slot 3 đang có một NPC. | Đó là NPC đã khởi tạo yêu cầu trước đó, không phải NPC mới dùng lại slot. |
| Thao tác này còn được chấp nhận không? | Bảng giao diện còn sống. | Kết quả tải hình phiên bản cũ vẫn là kết quả mà bảng đang chờ. |

**Lỗi tham chiếu rỗng** là truy cập khi không có đích. **Tham chiếu đã mất hiệu lực** là giữ một cách định vị đích không còn được phép dùng. Trong ngôn ngữ có quản lý bộ nhớ tự động, object bao ngoài có thể còn sống nhưng tài nguyên engine bên dưới đã hủy. Trong một mô hình dữ liệu thuần, bản ghi vẫn có thể đọc được nhưng đã bị loại khỏi thế giới game. Hai trường hợp sau không nhất thiết gây lỗi bộ nhớ ngay; chúng có thể âm thầm làm sai hành vi.

Ví dụ, hoạt ảnh nhặt vật phẩm đã bắt đầu, sau đó màn chơi đóng. Callback cuối hoạt ảnh vẫn giữ `player`. Nếu nó cộng điểm vào object đó, chương trình có thể không ném ngoại lệ nhưng đã cập nhật phiên không còn hoạt động. Cách sửa không chỉ là tránh crash: phải chốt phần thưởng trong luồng luật có thẩm quyền, còn callback trình bày chỉ hoàn tất hiệu ứng của đúng phiên.

### 1.1. Tham chiếu mạnh, yếu và tay cầm

- **Tham chiếu mạnh** giữ đối tượng trong cơ chế quản lý bộ nhớ tương ứng. Nó không tự kéo dài mọi tài nguyên native, không chứng minh quyền dùng sau khi đối tượng ngừng hoạt động.
- **Tham chiếu yếu** cho phép tra cứu mà không cố giữ đối tượng sống. Kết quả tra cứu có thể không còn; nó vẫn không thay thế kiểm tra trạng thái nghiệp vụ hoặc phiên.
- **Tay cầm, hay handle**, là dữ kiện định danh để hỏi một nơi quản lý: “đích này còn hợp lệ không?”. Handle có thể chứa slot và thế hệ, thay vì trao toàn bộ object cho mọi hệ thống.
- **Bản chụp dữ liệu** phục vụ đọc, ghi log hoặc giao diện tại một thời điểm. Không nên dùng bản chụp như một quyền cập nhật object gốc.

Không có một loại tham chiếu tốt cho mọi tình huống. Một component đồng bộ trong cùng vòng cập nhật có thể dùng tham chiếu trực tiếp với hợp đồng rõ. Kết quả tải muộn, menu tồn tại qua đổi màn hoặc thông điệp ghi hàng chờ nên mang danh tính có thể kiểm tra lại.

## 2. Ghi quyền sở hữu trước khi viết hàm dọn dẹp

Một tài nguyên có thể là texture, clip âm thanh, buffer, kết nối, timer, listener hoặc dữ liệu đã tải. Mỗi loại có API khác nhau, nhưng đều cần một câu trả lời cho **ai có trách nhiệm kết thúc quyền sử dụng**.

| Tài nguyên | Chủ sở hữu gợi ý trong một nguyên mẫu | Bên sử dụng | Khi nào trả hoặc hủy? |
| :--- | :--- | :--- | :--- |
| Hình render tạm của một camera | Component camera | Bộ dựng hình | Camera kết thúc hoặc thay kích thước theo hợp đồng. |
| Atlas dùng chung cho nhiều sprite | Kho tài nguyên cấp ứng dụng | Mỗi sprite giữ một quyền dùng | Sprite trả quyền của nó; kho xét khi không còn người dùng. |
| Đăng ký sự kiện của HUD | Phạm vi vòng đời HUD | Bộ phát sự kiện giữ callback | HUD ngừng nhận thông tin hoặc bị đóng. |
| Timer tạo bởi một đối tượng | Đối tượng hoặc một bộ lập lịch được chỉ định | Callback của timer | Hủy timer khi nhiệm vụ hoặc đối tượng kết thúc. |
| Kết quả tải chưa nhận | Yêu cầu tải đang giữ quyền | Đối tượng đích có thể nhận sau | Chuyển quyền cho đích hợp lệ, hoặc trả ngay nếu kết quả đã cũ. |

Hai quy tắc giúp tránh nhiều lỗi:

1. **Người mượn không tùy ý hủy tài nguyên dùng chung.** Sprite A biến mất không có nghĩa texture mà sprite B đang dùng được hủy.
2. **Kết quả đến muộn vẫn phải có người trả tài nguyên.** Bỏ qua callback không đủ nếu callback mang theo một buffer, lease hoặc kết quả đã cấp phát cần giải phóng.

### 2.1. Quyền dùng riêng thay cho một bộ đếm ai cũng sửa được

Một `lease` là quyền sử dụng có thao tác `release()`. Mỗi lần lấy quyền tạo một lease riêng; trả lease lần đầu giảm số người dùng, trả lại chính lease ấy lần nữa không làm giảm thêm. Người dùng không truy cập trực tiếp biến đếm chung.

Đây là **mô hình do ứng dụng thiết kế**, không phải lời khẳng định mọi engine có cùng API. Nếu thư viện đã cung cấp handle tải kèm API trả, hãy dùng đúng cơ chế của thư viện. Không thêm bộ đếm riêng rồi giải phóng native object bất chấp trạng thái của bộ quản lý có sẵn.

Việc trả quyền cũng khác với **loại khỏi cache**. Một kho có thể giữ tài nguyên chưa ai dùng trong giới hạn bộ nhớ để tải lại nhanh. Khi đó số lease bằng 0 chỉ cho biết không có người dùng được ghi nhận, chưa chắc tài nguyên đã rời bộ nhớ. Chính sách cache, hạn mức và phép đo phải được công bố riêng.

### 2.2. Tài nguyên chia sẻ không đồng nghĩa với trạng thái chỉnh sửa dùng chung

Hai nhân vật có thể dùng cùng ảnh gốc nhưng cần màu, tiến độ hoạt ảnh hoặc thông số vật liệu riêng. Nếu sửa trực tiếp đối tượng tài nguyên dùng chung, nhân vật khác có thể đổi theo. Trước khi chỉnh, xác định đó là dữ liệu nguồn bất biến, cấu hình chia sẻ có chủ đích, hay một instance cần sao chép theo cơ chế engine.

Đừng sao chép tất cả tài nguyên để tránh suy nghĩ về sở hữu: điều đó có thể nhân bộ nhớ và chi phí tải. Hãy tách tài nguyên nguồn khỏi tham số của từng đối tượng rồi chỉ tạo bản riêng khi API hoặc thiết kế cần.

## 3. Hủy là một giao thức, không chỉ là một dòng lệnh

Một vòng đời đơn giản có thể dùng ba giai đoạn:

1. **Đang hoạt động:** nhận lệnh, cập nhật và có thể khởi tạo công việc.
2. **Đang kết thúc:** đã mất quyền nhận việc mới; việc dọn dẹp có thể đang chờ điểm an toàn.
3. **Đã thu hồi:** không còn xuất hiện như một đích hợp lệ; tài nguyên theo hợp đồng đã trả.

```mermaid
flowchart TD
    A["Đối tượng đang hoạt động"] --> B["Nhận yêu cầu kết thúc"]
    B --> C["Thu hồi quyền nhận việc mới"]
    C --> D["Làm mất hiệu lực các mã yêu cầu"]
    D --> E["Hủy việc chờ và tháo đăng ký"]
    E --> F["Trả quyền dùng tài nguyên"]
    F --> G["Thu hồi bản ghi ở điểm an toàn"]
    G -.-> H["Kết quả cũ đến sau"]
    H --> I["Tra lại phiên, thế hệ và yêu cầu"]
    I --> J["Không giao cho đích cũ hoặc đích mới"]
    J --> K["Trả tài nguyên đi kèm kết quả"]
```

Trong mô hình của bài, đối tượng mất hiệu lực ngay khi kết thúc bắt đầu. Nếu engine chỉ xóa vật lý cuối frame, lớp luật vẫn có thể đánh dấu không hoạt động trước. Nhờ đó hai callback trong cùng frame không cùng thực hiện một hành động cuối.

### 3.1. Thao tác lặp lại an toàn

Một đối tượng có thể nhận hủy từ nhiều nguồn: đổi màn, timeout, nút đóng và quản lý cha. Hàm kết thúc nên có một kết quả rõ cho lần đầu và các lần sau. **Lặp lại an toàn** không phải “bắt rồi bỏ qua mọi exception”. Nó có nghĩa là thiết kế sao cho dọn dẹp hai lần không trả nhầm lease, không tháo một listener khác và không phát thưởng lần nữa.

Đặt mất hiệu lực trước rồi mới gọi các API bên ngoài. Nếu một API dọn dẹp đồng bộ kích hoạt callback quay vào hệ thống, callback phải thấy trạng thái đang kết thúc, không nhìn thấy một đối tượng còn nhận việc như thường.

Nếu bước dọn dẹp có thể lỗi, ghi đủ lỗi và tiếp tục thử dọn các mục độc lập theo hợp đồng. Không báo mọi thứ đã giải phóng chỉ vì hàm kết thúc đã được gọi. Ví dụ phía dưới dùng bộ quản lý giả lập có `release()` và `off()` không ném lỗi trong điều kiện hợp lệ; tích hợp native cần chính sách báo lỗi riêng.

### 3.2. Ra khỏi cảnh, tắt hoạt động và bị hủy không nhất thiết giống nhau

Đưa đối tượng về pool thường là **kết thúc một lần sử dụng**, không phải hủy vùng lưu trữ. Lần lấy lại phải có thế hệ hoặc mã lần dùng mới, reset trạng thái và khởi tạo lại các đăng ký cần thiết. Callback từ lần sử dụng trước không được áp dụng cho lần sau chỉ vì địa chỉ hoặc object bao ngoài giống nhau.

Tương tự, một menu bị ẩn có thể vẫn chủ động nhận dữ liệu; một menu đã đóng thì không. Chọn thời điểm tháo listener theo ý nghĩa vòng đời, không đoán từ tên hàm như `hide`, `disable` hay `remove`.

## 4. Kết quả bất đồng bộ cần vượt qua nhiều hàng rào

Giả sử nhân vật A yêu cầu ảnh rồi bị xóa. Slot của A được tái sử dụng cho B. Sau đó ảnh của A đến. Chỉ kiểm tra “slot có đối tượng” sẽ giao nhầm cho B.

Một hợp đồng có thể dùng:

| Dữ kiện | Chặn điều gì? |
| :--- | :--- |
| Mã phạm vi hoặc phiên | Kết quả của màn cũ áp dụng vào màn mới. |
| Slot và thế hệ | Slot tái sử dụng nhưng mang thực thể khác. |
| Mã yêu cầu của thực thể | Yêu cầu mới hơn trên chính đối tượng còn sống đã thay thế yêu cầu cũ. |
| Trạng thái hoạt động | Đối tượng đang chờ thu hồi vẫn còn bản ghi nhưng không nhận kết quả. |

**Hủy yêu cầu** và **từ chối kết quả cũ** có vai trò khác nhau. Hủy nhằm giảm công việc hoặc dừng thao tác được API hỗ trợ. Kiểm tra lại danh tính ở lúc giao kết quả bảo vệ tính đúng đắn, kể cả khi việc hủy đến muộn, không được hỗ trợ hoặc callback đã được xếp hàng.

Trong JavaScript trên Web, `AbortController` chỉ tác động tới thao tác có nhận và tuân theo signal, không tự ngăn mọi Promise hay mọi callback của ứng dụng. Vì vậy không nên viết “gọi abort xong thì không cần kiểm tra nữa”.

### 4.1. Khoảng gián đoạn làm một kiểm tra cũ hết giá trị

Kiểm tra đích trước `await` không chứng minh đích còn hợp lệ sau `await`. Hãy lấy danh tính lúc gửi, rồi tra lại sau khi công việc hoàn tất. Nếu xử lý nhiều luồng, việc tra và áp dụng kết quả còn cần đồng bộ hóa phù hợp; ví dụ đơn luồng dưới đây không phải một giải pháp khóa cho hệ thống đa luồng.

Không truyền đối tượng mutable gốc ra ngoài rồi mong mọi người đều nhớ kiểm tra. Một API trả snapshot và một API cập nhật nhận handle giúp thu hẹp nơi phải bảo vệ vòng đời. Điều này cũng tạo được log: kết quả bị bỏ vì màn đóng, thế hệ sai hay đã có yêu cầu mới, thay vì mọi trường hợp đều thành “null reference”.

## 5. Ví dụ hoàn chỉnh: các biển chỉ dẫn dùng chung atlas

### 5.1. Bài toán và tiêu chí

Một màn chơi có nhiều biển chỉ dẫn. Mỗi biển nhận các nhịp cập nhật từ một bộ phát chung và có thể yêu cầu đổi atlas. Bộ tải giả lập cho phép người kiểm thử quyết định thứ tự hoàn tất.

Quy ước riêng của nguyên mẫu:

- Atlas `vang` và `xanh` được quản lý chung ở cấp ứng dụng. Một atlas có thể phục vụ nhiều biển cùng lúc.
- Mỗi biển đang giữ atlas có đúng một lease cho atlas đó. Chỉ trả lease của chính nó.
- Trong lúc chờ ảnh mới, biển giữ ảnh cũ. Tải thất bại không xóa ảnh cũ.
- Mỗi yêu cầu mới thay thế yêu cầu đang chờ của cùng biển.
- Hủy biển làm handle mất hiệu lực ngay, tháo listener và trả ảnh hiện tại.
- Slot có thể dùng lại nhưng thế hệ tăng. Mỗi màn có một phạm vi handle riêng.
- Bộ tải cố ý có thể giao kết quả sau khi đã nhận `cancel()`. Đây là điều kiện thử, không phải mô phỏng một API tải mạng cụ thể.

### 5.2. Mã tự chứa

Lưu thành `bien-chi-dan.mjs` và chạy `node bien-chi-dan.mjs` bằng Node hỗ trợ class private fields. Không có package, dữ liệu ngoài, mạng hay hình ảnh cần tải. `AssetBank` chỉ mô phỏng một tài nguyên native bằng dữ liệu và bộ đếm; renderer thực nằm ngoài phạm vi này.

```javascript
class AssetBank {
  #allowed;
  #entries = new Map();
  #serial = 0;
  #created = 0;
  #disposed = 0;

  constructor(keys) { this.#allowed = new Set(keys); }

  acquire(key) {
    if (!this.#allowed.has(key)) throw new Error("unknown asset: " + key);
    let entry = this.#entries.get(key);
    if (!entry) {
      entry = { key, id: ++this.#serial, refs: 0, disposed: false };
      this.#entries.set(key, entry);
      this.#created++;
    }
    entry.refs++;
    let released = false;
    return Object.freeze({
      key,
      id: entry.id,
      label() {
        if (released || entry.disposed) throw new Error("released lease");
        return key + "#" + entry.id;
      },
      release: () => {
        if (released) return false;
        released = true;
        if (this.#entries.get(key) !== entry || entry.refs <= 0) {
          throw new Error("asset accounting is inconsistent");
        }
        entry.refs--;
        if (entry.refs === 0) {
          entry.disposed = true;
          this.#entries.delete(key);
          this.#disposed++;
        }
        return true;
      }
    });
  }

  stats() {
    return {
      created: this.#created,
      disposed: this.#disposed,
      live: [...this.#entries.values()].map(e => ({
        key: e.key, id: e.id, refs: e.refs
      }))
    };
  }
}

class ControlledLoader {
  #bank;
  #next = 0;
  #jobs = new Map();
  constructor(bank) { this.#bank = bank; }

  request(key) {
    let resolve, reject;
    const promise = new Promise((ok, fail) => { resolve = ok; reject = fail; });
    const job = { id: ++this.#next, key, resolve, reject, cancelled: false };
    this.#jobs.set(job.id, job);
    return Object.freeze({
      id: job.id,
      promise,
      cancel: () => {
        if (!this.#jobs.has(job.id) || job.cancelled) return false;
        job.cancelled = true;
        return true;
      }
    });
  }

  complete(id) {
    const job = this.#jobs.get(id);
    if (!job) return false;
    this.#jobs.delete(id);
    try {
      // Deliberately deliver even when cancellation was requested.
      job.resolve(this.#bank.acquire(job.key));
    } catch (error) {
      job.reject(error);
    }
    return true;
  }

  fail(id) {
    const job = this.#jobs.get(id);
    if (!job) return false;
    this.#jobs.delete(id);
    job.reject(new Error("simulated load failure"));
    return true;
  }

  get pendingCount() { return this.#jobs.size; }
}

class PulseBus {
  #listeners = new Set();
  subscribe(fn) {
    this.#listeners.add(fn);
    let removed = false;
    return () => {
      if (removed) return false;
      removed = true;
      return this.#listeners.delete(fn);
    };
  }
  emit() {
    for (const fn of [...this.#listeners]) {
      if (this.#listeners.has(fn)) fn();
    }
  }
  get size() { return this.#listeners.size; }
}

class SignScene {
  #scope = Symbol("sign-scene");
  #closed = false;
  #rows = [];
  #generations = [];
  #free = [];
  #loader;
  #bus;
  constructor(loader, bus) { this.#loader = loader; this.#bus = bus; }

  #lookup(h) {
    if (this.#closed || !h || h.scope !== this.#scope ||
        !Number.isSafeInteger(h.slot) || h.slot < 0) return null;
    const row = this.#rows[h.slot];
    return row && row.alive && row.generation === h.generation ? row : null;
  }

  spawn(name) {
    if (this.#closed) return null;
    const slot = this.#free.length ? this.#free.pop() : this.#rows.length;
    const generation = (this.#generations[slot] ?? 0) + 1;
    if (!Number.isSafeInteger(generation)) throw new Error("generation exhausted");
    this.#generations[slot] = generation;
    const h = Object.freeze({ scope: this.#scope, slot, generation });
    const row = { slot, generation, alive: true, name, pulses: 0,
                  ticket: 0, pending: null, skin: null, off: null };
    this.#rows[slot] = row;
    row.off = this.#bus.subscribe(() => {
      const current = this.#lookup(h);
      if (current) current.pulses++;
    });
    return h;
  }

  snapshot(h) {
    const row = this.#lookup(h);
    return row ? Object.freeze({
      name: row.name, pulses: row.pulses,
      skin: row.skin ? row.skin.label() : null,
      assetId: row.skin ? row.skin.id : null,
      pendingId: row.pending ? row.pending.id : null
    }) : null;
  }

  setSkin(h, key) {
    const row = this.#lookup(h);
    if (!row) return null;
    row.pending?.cancel();
    const ticket = ++row.ticket;
    const request = this.#loader.request(key);
    row.pending = request;
    const isCurrent = current => current && current.ticket === ticket &&
                                           current.pending?.id === request.id;
    const done = request.promise.then(lease => {
      const current = this.#lookup(h);
      if (!isCurrent(current)) {
        lease.release();
        return { applied: false, reason: "stale" };
      }
      current.pending = null;
      const previous = current.skin;
      current.skin = lease;
      previous?.release();
      return { applied: true, reason: "ok" };
    }, error => {
      const current = this.#lookup(h);
      if (!isCurrent(current)) return { applied: false, reason: "stale" };
      current.pending = null;
      return { applied: false, reason: "load-failed", message: error.message };
    });
    return Object.freeze({ id: request.id, done });
  }

  #retire(row) {
    row.alive = false;
    row.ticket++;
    this.#rows[row.slot] = null;
    this.#free.push(row.slot);
    const pending = row.pending;
    row.pending = null;
    pending?.cancel();
    const off = row.off;
    row.off = null;
    off?.();
    const skin = row.skin;
    row.skin = null;
    skin?.release();
  }

  destroy(h) {
    const row = this.#lookup(h);
    if (!row) return false;
    this.#retire(row);
    return true;
  }

  close() {
    if (this.#closed) return false;
    this.#closed = true;
    for (const row of [...this.#rows]) if (row) this.#retire(row);
    return true;
  }
}

function check(condition, message) {
  if (!condition) throw new Error("FAIL: " + message);
}

async function demo() {
  const bank = new AssetBank(["vang", "xanh"]);
  const loader = new ControlledLoader(bank);
  const bus = new PulseBus();
  const scene = new SignScene(loader, bus);
  const a = scene.spawn("Biển A"), b = scene.spawn("Biển B");
  const firstA = scene.setSkin(a, "vang"), firstB = scene.setSkin(b, "vang");
  loader.complete(firstA.id);
  loader.complete(firstB.id);
  check((await firstA.done).applied && (await firstB.done).applied, "initial load");
  check(scene.snapshot(a).assetId === scene.snapshot(b).assetId, "shared asset");
  check(bank.stats().live[0].refs === 2, "two leases");
  bus.emit();
  check(scene.snapshot(a).pulses === 1 && scene.snapshot(b).pulses === 1, "pulse");

  const late = scene.setSkin(a, "xanh");
  check(scene.destroy(a) && !scene.destroy(a), "destroy once");
  const c = scene.spawn("Biển C");
  check(c.slot === a.slot && c.generation !== a.generation, "slot reuse");
  loader.complete(late.id);
  check((await late.done).reason === "stale", "old object result");
  check(scene.snapshot(a) === null && scene.snapshot(c).skin === null, "no wrong target");
  check(bank.stats().live.length === 1 && bank.stats().live[0].refs === 1,
        "B still owns the yellow atlas");

  const old = scene.setSkin(c, "vang"), latest = scene.setSkin(c, "xanh");
  loader.complete(latest.id);
  check((await latest.done).applied, "latest request applies");
  const kept = scene.snapshot(c).skin;
  loader.complete(old.id);
  check((await old.done).reason === "stale" && scene.snapshot(c).skin === kept,
        "old request cannot replace latest");

  const failed = scene.setSkin(c, "missing");
  loader.complete(failed.id);
  check((await failed.done).reason === "load-failed", "failed acquisition");
  check(scene.snapshot(c).skin === kept, "failure keeps existing skin");
  check(scene.destroy(b), "retire B");
  const afterClose = scene.setSkin(c, "vang");
  check(scene.close() && !scene.close(), "close once");
  check(bus.size === 0 && bank.stats().live.length === 0, "synchronous cleanup");
  check(scene.setSkin(c, "xanh") === null, "closed scene accepts no work");

  const nextScene = new SignScene(loader, bus);
  const d = nextScene.spawn("Biển D");
  check(nextScene.snapshot(c) === null, "foreign scene handle");
  loader.complete(afterClose.id);
  check((await afterClose.done).reason === "stale", "old scene result");
  check(nextScene.snapshot(d).skin === null, "new scene unchanged");
  nextScene.close();
  check(loader.pendingCount === 0 && bus.size === 0, "no pending jobs or listeners");
  check(bank.stats().created === 4 && bank.stats().disposed === 4 &&
        bank.stats().live.length === 0, "all simulated assets returned");
  console.log("PASS", bank.stats());
}

demo().catch(error => { console.error(error); process.exitCode = 1; });
```

Kết quả kết thúc là `PASS`, với `created: 4`, `disposed: 4` và `live: []`. Bốn lần cấp phát không phải lỗi: atlas vàng ban đầu, atlas xanh giao muộn rồi bị trả, atlas xanh mới của C, và atlas vàng giao sau khi màn đóng. Bộ quản lý không giữ cache khi số lease bằng 0, nên cùng khóa có thể được cấp phát lại với một `assetId` mới.

### 5.3. Đọc dấu vết sở hữu

| Mốc | Ai đang giữ tài nguyên? | Việc cần xảy ra |
| :--- | :--- | :--- |
| A và B tải vàng xong | A một lease, B một lease, cùng tài nguyên | Tổng số quyền là 2. |
| A bị hủy | B vẫn giữ vàng | Chỉ lease của A được trả; listener của A bị tháo. |
| Xanh của A đến sau khi slot dùng cho C | Kết quả tải tạm giữ xanh | Handle A không hợp lệ; xanh được trả, C không bị sửa. |
| C nhận yêu cầu mới trước yêu cầu cũ | C giữ xanh mới | Kết quả vàng cũ bị trả; kiểm tra thế hệ thôi chưa đủ ở đây. |
| Tải khóa thiếu cho C | C vẫn giữ xanh | Báo tải thất bại, không xóa tài nguyên đang dùng. |
| Đóng màn | Không biển nào giữ lease | Listener và lease hiện tại đều được dọn. |
| Kết quả vàng cuối đến muộn | Kết quả tạm giữ vàng | Màn cũ không nhận; tài nguyên được trả ngay. |

Năm quyết định thiết kế đáng chú ý:

1. **Kho atlas sống lâu hơn màn.** Nó có thể nhận lại tài nguyên của một công việc cũ mà không cần dựng lại đối tượng màn đã hủy.
2. **`#lookup` là cổng của quyền thao tác.** Mã ngoài chỉ nhận handle và snapshot, không được giữ row nội bộ để đi tắt kiểm tra.
3. **Mỗi yêu cầu có cả handle và ticket.** Thế hệ bảo vệ khi đổi thực thể; ticket bảo vệ khi cùng thực thể đổi ý.
4. **Đưa tài nguyên mới vào trước khi trả cái cũ.** Nếu hai lần tải dùng cùng atlas, không tạo khoảng trống quyền dùng giữa quá trình thay thế. Không trả tài nguyên cũ khi việc tải mới thất bại.
5. **Tách dọn đồng bộ và kết quả muộn.** `close()` dọn những gì màn đang sở hữu. Khi bộ tải còn công việc, handler của kết quả phải nhận và trả lease mới đến; đóng màn không có nghĩa hàng chờ đã tự biến mất.

### 5.4. Giới hạn của mô hình

Bộ tải có điều khiển không tự kết thúc công việc. Bài thử luôn gọi `complete()` hoặc `fail()` cho từng công việc còn chờ. Hệ thống thật phải có đường thành công, thất bại, timeout hoặc hủy được xác nhận; nếu một công việc treo mãi, handler và dữ liệu nó giữ cũng có thể tồn tại lâu. Ghi lại công việc đang chờ để phân biệt tài nguyên chưa được giao với lease đang dùng.

Bộ đếm ở đây chứng minh hợp đồng trong mô hình, không đo RAM, VRAM hoặc thời điểm thu gom bộ nhớ. Không gọi đây là phép thử hiệu năng engine. Tương tự, handle dùng `Symbol` chỉ có ý nghĩa trong một tiến trình; không đưa trực tiếp handle này vào save, mạng hoặc JSON. Muốn lưu định danh lâu dài cần schema và ánh xạ có chủ đích khi khôi phục.

## 6. Đưa hợp đồng vào engine và vào công việc thực tế

### 6.1. Dùng kiểm tra của engine, nhưng giữ kiểm tra của ứng dụng

Trong Godot, biến chứa một `Object` có thể còn giá trị dù instance đã bị giải phóng; tài liệu hướng tới `is_instance_valid()` để kiểm tra instance. Việc còn hợp lệ ở engine vẫn chưa nói đối tượng thuộc phiên hiện tại hoặc đang chờ yêu cầu nào. Nếu node đã `queue_free()`, nó chưa bị xóa ngay; có thể cần kiểm tra cờ chờ xóa và trạng thái hoạt động của ứng dụng. `remove_child()` chỉ tách khỏi cây, không phải giải phóng node.

Godot cũng phân biệt các object thường với `RefCounted`; `Resource` nằm trong nhánh đếm tham chiếu. Không áp dụng một lệnh hủy thủ công cho mọi loại chỉ vì chúng đều có biến trỏ tới. Vòng tham chiếu giữa các instance `RefCounted` có thể giữ số đếm không về 0; đây là lý do phải xem lại đồ thị sở hữu hoặc dùng tham chiếu yếu ở cạnh phù hợp, không phải lý do giải phóng tùy tiện một tài nguyên đang được dùng. Đọc đúng kiểu và cơ chế quản lý thay vì suy từ tên file tài nguyên.

Với `UnityEngine.Object`, toán tử so sánh `== null` có ngữ nghĩa xét cả đối tượng native, khác kiểm tra thuần tham chiếu C#. Vì vậy không thay máy móc bằng `ReferenceEquals` khi mục đích là kiểm tra đích engine. `Destroy` cũng không nên được hiểu như một lần xóa đồng bộ tức thì ở mọi vị trí mã. Ngoài kiểm tra engine, vẫn cần chính sách không nhận lệnh mới sau yêu cầu kết thúc và nhận diện callback cũ.

Các ghi chú này là điểm tra cứu API, không phải mã chuyển thẳng nguyên mẫu sang Godot hoặc Unity. Thời điểm dọn listener, tài nguyên tải và đối tượng con cần tuân theo engine, thư viện tải và phiên bản của dự án.

### 6.2. Dọn cả đường giữ tham chiếu gián tiếp

Chỉ gán `target = null` ở một nơi không xóa được tham chiếu trong danh sách chọn, cache mục tiêu, closure hoặc listener. Lập bảng các đường đi:

- Ai đăng ký callback vào một dịch vụ sống lâu hơn đối tượng?
- Timer hoặc công việc nào còn đóng kín dữ liệu của đối tượng?
- Bản ghi UI nào chưa nhận thông báo đối tượng đã rời thế giới?
- Bộ quản lý tài nguyên nào đang chờ một lần trả quyền?
- Phần nào chỉ cần ID hoặc snapshot nhưng đang giữ cả scene?

Trên Web, khi tháo listener bằng `removeEventListener`, phải giữ đúng loại sự kiện, cùng đối tượng hàm đã đăng ký và cùng giá trị `capture`; tạo một lambda mới trông giống hệt không tạo cùng danh tính callback. Có thể dùng phạm vi hủy dựa trên signal khi API hỗ trợ, nhưng vẫn phải kiểm tra vòng đời của dữ liệu mà một callback đã được gọi đang xử lý.

### 6.3. Tìm nguyên nhân bằng một chuỗi tái hiện ngắn

Khi gặp lỗi “đối tượng đã hủy”, ghi **ID thực thể, thế hệ, phiên, mã yêu cầu, trạng thái vòng đời, người sở hữu lease**. Sau đó rút gọn chuỗi:

1. Tạo đối tượng và bắt đầu một công việc chờ.
2. Làm mất hiệu lực hoặc đổi màn trước lúc hoàn tất.
3. Cố ý cho công việc cũ hoàn tất sau đó.
4. Xác nhận không cập nhật sai và tài nguyên mới đến có đường trả.
5. Lặp lại với cùng đối tượng nhưng hai yêu cầu hoàn tất đảo thứ tự.
6. Lặp với slot hoặc object trong pool được dùng lại.

Với dấu hiệu rò rỉ, đo sau một chu kỳ tải–đóng đã ổn định và sau khi các công việc cần kết thúc đã được xử lý. So sánh số đối tượng, đăng ký và quyền dùng theo chu kỳ, không kết luận từ một ảnh chụp bộ nhớ duy nhất. Cache chủ đích có thể tăng rồi ổn định; việc tăng đều không giới hạn qua cùng một hành trình mới là dấu hiệu cần điều tra tiếp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao gây vấn đề? | Hướng sửa |
| :--- | :--- | :--- |
| Hủy một sprite rồi giải phóng luôn texture chung | Sprite khác vẫn có quyền dùng texture. | Trả lease của sprite; chủ sở hữu chung quyết định việc giải phóng. |
| Thấy biến không rỗng nên dùng sau `await` | Đích có thể đã rời phiên hoặc bị thay thế. | Tra lại handle và yêu cầu ở điểm giao kết quả. |
| Gọi cancel rồi bỏ handler kết quả | API có thể vẫn giao dữ liệu cần trả hoặc đã xếp callback. | Giữ đường nhận kết quả muộn và trả quyền nếu không áp dụng. |
| Dùng slot làm toàn bộ danh tính | Slot được tái sử dụng cho thực thể khác. | Thêm thế hệ và phạm vi, hoặc dùng ID không tái sử dụng theo hợp đồng. |
| Chỉ kiểm tra thế hệ khi hai yêu cầu đổi ảnh trên cùng biển | Cả hai cùng thế hệ nên kết quả cũ vẫn ghi đè. | So mã yêu cầu hiện hành trước khi thay tài nguyên. |
| Bắt mọi exception rồi tiếp tục như đã dọn xong | Che lỗi trả nhầm quyền hoặc tài nguyên chưa giải phóng. | Phân biệt kết quả cũ dự kiến với vi phạm hợp đồng; báo và kiểm chứng dọn dẹp. |
| Xóa đối tượng khỏi danh sách nhưng quên listener | Dịch vụ sống lâu tiếp tục giữ callback và có thể giữ cả scene. | Lưu hàm tháo đăng ký và gọi theo vòng đời sử dụng. |

## Bài thực hành

### Bài 1. Lập sổ quyền sử dụng

Bắt đầu với kho rỗng. X và Y lần lượt lấy mỗi bên một lease cho `atlas-A`. X trả lease hai lần. Z lấy một lease cùng khóa. Y trả lease, sau đó Z trả lease. Không có cache và không có công việc chờ.

Lập bảng số người dùng sau từng bước; tính số tài nguyên đã tạo và đã hủy cuối chuỗi. Giải thích vì sao trả lần hai không được làm số đếm giảm.

### Bài 2. Đảo thứ tự kết quả

Một biển còn sống với handle `{slot: 2, generation: 4}` trong cùng màn. Nó gửi R10 tải vàng rồi R11 tải xanh. R11 hoàn tất trước, sau đó R10 hoàn tất. Bộ tải giao một lease riêng cho mỗi kết quả và hiện không có ai khác dùng hai atlas.

Ghi kết quả nào được áp dụng, kết quả nào phải trả, tài nguyên nào còn quyền dùng cuối cùng. Nếu chỉ dùng thế hệ mà bỏ ticket yêu cầu, lỗi nào sẽ xảy ra?

### Bài 3. Đóng màn khi còn công việc

Màn M có hai biển giữ hai lease của cùng atlas T và hai listener. Biển đầu đang có một yêu cầu tải atlas U; yêu cầu chưa sở hữu lease U trước lúc hoàn tất. M đóng, rồi bộ tải vẫn hoàn tất yêu cầu U. Kho không giữ cache và không có đối tượng khác.

Tách dấu vết thành thời điểm `close()` kết thúc đồng bộ và thời điểm handler kết quả U kết thúc. Ở mỗi thời điểm nêu số listener, lease T, lease U và công việc chờ. Chỉ ra ai phải trả U.

### Bài 4. Kiểm chứng một bảng chọn khi đổi yêu cầu và đổi phiên

Dùng quy ước lease, không cache và bộ tải giao muộn của sản phẩm mẫu, nhưng xét một bảng chọn trang phục riêng. Kho ban đầu rỗng, cho phép ba atlas `a`, `b`, `c`. Phiên M có hai ô X, Y; mỗi ô có một listener và một lease của cùng atlas `a`, các tải ban đầu đã xong.

Thực hiện lần lượt; sau mỗi lần hoàn tất tải phải chờ handler của kết quả chạy xong rồi mới đi bước tiếp:

1. X gửi R1 tải `b` rồi R2 tải `c`. R1 nhận hủy nhưng chưa hoàn tất.
2. R2 hoàn tất thành công, sau đó R1 vẫn hoàn tất thành công.
3. Hủy Y, rồi X gửi R3 tải `a`.
4. Đóng M và tạo phiên N rỗng. N tạo ô Z nhưng không tải atlas; dù slot và số thế hệ trùng với X, phạm vi phiên khác nhau.
5. R3 vẫn hoàn tất thành công. Phát một nhịp sự kiện rồi đóng N.

Nộp: (a) bảng sau từng mốc có atlas và số lease còn sống, listener, công việc chờ, tổng tài nguyên đã tạo/đã hủy; (b) lý do chấp nhận hoặc trả mỗi kết quả R1–R3; (c) ít nhất bốn assertion hồi quy, gồm Z không bị nhận ảnh của M. Coi việc tạo X/Y và hoàn tất hai tải ban đầu là một mốc; số công việc chờ tính cả công việc đã nhận hủy nhưng chưa kết thúc.


<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Sổ đối soát sau từng bước:

| Bước | Lease còn sống | Đã tạo | Đã hủy |
| :--- | ---: | ---: | ---: |
| Bắt đầu | 0 | 0 | 0 |
| X lấy quyền | 1 | 1 | 0 |
| Y lấy quyền | 2 | 1 | 0 |
| X trả lần đầu | 1 | 1 | 0 |
| X trả cùng lease lần hai | 1 | 1 | 0 |
| Z lấy quyền | 2 | 1 | 0 |
| Y trả | 1 | 1 | 0 |
| Z trả | 0 | 1 | 1 |

Chỉ một tài nguyên được tạo: trước khi Z lấy, Y vẫn giữ nên tài nguyên chưa bị hủy. Lần trả của Z làm bộ đếm về 0 và hủy tài nguyên đó. Trả lại cùng lease X lần hai phải không đổi trạng thái; nếu giảm thêm sẽ làm kho tưởng tài nguyên hết người dùng dù Y vẫn giữ.

**Bài 2.** R11 là yêu cầu hiện hành nên nhận lease xanh; biển giữ xanh. R10 có cùng handle nhưng đã cũ theo ticket, vì vậy lease vàng được trả ngay và atlas vàng không còn người dùng. Cuối cùng chỉ lease xanh còn sống. Nếu chỉ kiểm tra thế hệ 4, R10 vẫn qua kiểm tra rồi thay xanh bằng vàng, trái với lựa chọn mới nhất của người chơi.

**Bài 3.** Ngay sau `close()`, listener là 0, lease T là 0, lease U là 0, còn 1 công việc chờ. T đã được trả hết; chưa có U để trả tại thời điểm ấy. Khi loader hoàn tất, nó cấp lease U cho đường xử lý kết quả; handler tra lại thấy màn không hợp lệ và trả lease này. Sau handler: listener 0, T 0, U 0, công việc chờ 0. Tại khoảnh khắc giữa cấp phát U và trả U có một quyền tạm do kết quả giữ. Không đưa trách nhiệm này cho biển mới hoặc cho một destructor của biển cũ mà loader không còn gọi tới.


**Bài 4.** Vì kho không cache, chỉ có atlas còn ít nhất một lease mới được giữ sống. Một công việc đang chờ chưa sở hữu lease kết quả. Bảng dưới ghi trạng thái **sau handler** đối với các mốc hoàn tất tải:

| Mốc | Atlas còn sống và số lease | Listener | Công việc chờ | Đã tạo | Đã hủy |
| :--- | :--- | ---: | ---: | ---: | ---: |
| X/Y đã nhận `a` | `a: 2` | 2 | 0 | 1 | 0 |
| X gửi R1 rồi R2 | `a: 2` | 2 | 2 | 1 | 0 |
| R2 đã được áp dụng | `a: 1, c: 1` | 2 | 1 | 2 | 0 |
| R1 đến muộn đã được trả | `a: 1, c: 1` | 2 | 0 | 3 | 1 |
| Hủy Y | `c: 1` | 1 | 0 | 3 | 2 |
| X gửi R3 | `c: 1` | 1 | 1 | 3 | 2 |
| Đóng M, tạo Z trong N | Không có | 1 | 1 | 3 | 3 |
| Handler R3 kết thúc | Không có | 1 | 0 | 4 | 4 |
| Phát nhịp rồi đóng N | Không có | 0 | 0 | 4 | 4 |

R2 là yêu cầu hiện hành của X: nhận `c` trước rồi trả lease `a` của X, không làm mất quyền `a` của Y. R1 đã bị thay thế nên lease `b` được cấp rồi trả ngay; hủy không miễn trách nhiệm tiếp nhận kết quả muộn. R3 đến sau khi M đóng nên không được giao cho X, cũng không được giao cho Z của N; phạm vi khác nhau chặn kết quả ngay cả khi slot và thế hệ trùng số.

Các assertion cần có: sau R1, X vẫn dùng `c` và không còn `b` sống; sau hủy Y, `a` đã hết lease nhưng `c` vẫn sống; sau R3, snapshot của X không còn hợp lệ và Z vẫn không có ảnh; cuối cùng listener và công việc chờ đều 0, `created === disposed === 4`. Nhịp phát trước khi đóng N chỉ tăng bộ đếm của Z một lần; M không còn listener. Các kiểm tra này bao trùm cả trả quyền, không cập nhật sai đích và không để đăng ký cũ tiếp tục tồn tại.

</details>

## Câu hỏi tự kiểm tra

1. Một biến JavaScript còn chứa object có chứng minh nhân vật vẫn thuộc màn đang hoạt động không? Cần kiểm tra điều gì ngoài biến?
2. Một atlas có hai lease. Vì sao một sprite không được gọi hủy tài nguyên gốc khi sprite đó biến mất?
3. Kiểm tra handle trước `await` có thể mất giá trị ở đâu? Vì sao cần cả thế hệ và mã yêu cầu?
4. Nếu một API xác nhận đã nhận `cancel()`, có thể bỏ handler của Promise ngay không? Nêu điều phải đọc trong hợp đồng API.
5. `RefCounted`, cache và garbage collector có cùng ý nghĩa “không còn dùng thì đã giải phóng” không?
6. Tại sao `removeEventListener("click", () => onClick())` không chắc tháo được đăng ký đã tạo bằng một lambda trông giống hệt? Giá trị lựa chọn nào cần khớp?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Không. Object bao ngoài có thể còn trong bộ nhớ nhưng đã bị loại khỏi thế giới, chờ thu hồi hoặc thuộc phiên trước. Tra lại trạng thái hoạt động, phạm vi phiên và danh tính theo nơi quản lý có thẩm quyền; nếu dùng engine còn phải theo quy tắc kiểm tra instance của engine.
2. Sprite chỉ được trả lease của chính mình. Sprite còn lại vẫn có quyền dùng atlas; hủy gốc sẽ làm hợp đồng sở hữu chung sai dù cả hai biến tham chiếu chưa rỗng. Kho chỉ thu hồi theo số quyền và chính sách cache đã công bố.
3. Khoảng gián đoạn cho phép đổi màn, thu hồi rồi dùng lại slot hoặc khởi tạo yêu cầu mới. Thế hệ phân biệt hai lần dùng slot, mã yêu cầu phân biệt hai ý định trên cùng đối tượng còn sống; tại điểm nhận kết quả phải tra lại cả hai cùng phạm vi và trạng thái hoạt động.
4. Không suy ra chỉ từ việc lệnh hủy được tiếp nhận. Cần biết API có bảo đảm không giao kết quả nữa hay không, Promise kết thúc thế nào và ai giải phóng dữ liệu đã cấp. Nếu vẫn có thể giao muộn, handler phải trả lease của kết quả bị từ chối.
5. Không. Đếm tham chiếu quản lý quyền theo cơ chế kiểu dữ liệu nhưng có thể bị vòng tham chiếu giữ sống; cache có thể chủ động giữ tài nguyên khi hết người dùng; garbage collector thu hồi theo cơ chế của runtime, không phải bằng chứng tài nguyên native đã được trả. Phải kiểm tra từng hợp đồng và đo sau chu kỳ ổn định.
6. Hai lần tạo lambda sinh hai đối tượng hàm khác nhau nên không khớp danh tính listener. Lưu và dùng lại đúng callback, loại sự kiện và giá trị `capture`. Các tùy chọn khác không thay thế yêu cầu khớp capture; nếu API hỗ trợ signal hủy, vẫn phải quản lý callback đã được giao chạy.

</details>

## Checklist nghiệm thu vòng đời và tài nguyên

- [ ] Mỗi tài nguyên có một nơi quyết định cấp phát/thu hồi, các bên mượn không tự hủy tài nguyên gốc.
- [ ] Mỗi lease hoặc handle tải có đúng một đường trả quyền; gọi lại cùng thao tác không giảm số đếm thêm.
- [ ] Đối tượng ngừng nhận lệnh mới trước khi gọi các API dọn dẹp có thể kích hoạt callback.
- [ ] Kết quả tải tra lại phạm vi, thế hệ và yêu cầu hiện hành ngay trước khi áp dụng.
- [ ] Công việc đã nhận hủy nhưng còn có thể giao kết quả vẫn có handler trả dữ liệu muộn.
- [ ] Tải mới thất bại không vô tình xóa tài nguyên cũ còn hợp lệ của đối tượng.
- [ ] Hủy một người dùng không làm mất tài nguyên mà người dùng khác vẫn giữ lease.
- [ ] Listener, timer và callback sống lâu được tháo hoặc vô hiệu hóa đúng mốc kết thúc sử dụng.
- [ ] Có ca thử dùng lại slot, đổi yêu cầu trên cùng đối tượng và đổi phiên trong lúc tải.
- [ ] Sau khi các công việc chờ kết thúc, log đối soát được số quyền còn sống, đăng ký và tài nguyên đã trả.
- [ ] Báo cáo phân biệt cache chủ đích, bộ nhớ runtime và tài nguyên engine; không coi bộ đếm mô phỏng là phép đo RAM/VRAM.

## Ghi nhớ khi thiết kế một đường tải hoặc hủy mới

Hãy mô tả đầy đủ câu: **ai lấy quyền, ai đang giữ quyền, lúc nào quyền được chuyển, điều gì làm quyền dùng đích mất hiệu lực, và ai trả kết quả đến muộn**. Nếu chưa trả lời được, một kiểm tra `null` không đủ làm hợp đồng rõ hơn.

Bộ nhớ tự động, đếm tham chiếu, hủy trì hoãn, pooling và cache giải quyết các phần khác nhau. Lỗi có thể biến mất ở một cách chạy rồi tái xuất hiện khi callback đổi thứ tự. Kiểm thử vòng đời nên chủ động đưa kết quả về muộn, dùng lại slot, thay yêu cầu trên cùng đối tượng và đóng màn khi còn việc, thay vì chỉ thử đường tải thành công bình thường.

## Tài liệu tham khảo

- [Godot Engine — Object](https://docs.godotengine.org/en/stable/classes/class_object.html): tra sự khác biệt giữa biến chứa tham chiếu và instance engine còn hợp lệ, cùng vai trò của `is_instance_valid()`.
- [Godot Engine — Node](https://docs.godotengine.org/en/stable/classes/class_node.html): tra `queue_free()`, trạng thái chờ hủy và sự khác biệt với tách node bằng `remove_child()`.
- [Godot Engine — RefCounted](https://docs.godotengine.org/en/stable/classes/class_refcounted.html): đối chiếu nhánh object quản lý bằng đếm tham chiếu, không áp dụng cùng một cách giải phóng cho mọi kiểu.
- [Unity 6000.0 — Object equality](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/object/op-equality): tra ngữ nghĩa so sánh `UnityEngine.Object` với `null`, khác kiểm tra tham chiếu thuần C#.
- [Unity 6000.0 — Object.Destroy](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/object/destroy): đối chiếu vòng đời hủy của engine trước khi gắn hợp đồng ngừng nhận việc của ứng dụng.
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController): tra cơ chế phát signal hủy cho thao tác có hỗ trợ; không xem hủy là thay thế việc kiểm tra kết quả cũ.
- [MDN — EventTarget.removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener): tra điều kiện tháo đúng listener khi quản lý đăng ký theo vòng đời.
