# Mở, đặt tên và liệt kê cache với CacheStorage

> **Trọng tâm bài học:** Quản lý tên cache bằng một hợp đồng rõ ràng, phân biệt kiểm tra tồn tại, mở để sử dụng và đọc danh sách tại một thời điểm. **Nguyên tắc cốt lõi:** Một cái tên thuộc phạm vi nhìn thấy không tự trở thành tài sản được phép sửa, và một thao tác mở thành công không chứng minh nội dung ngoại tuyến đã sẵn sàng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `CacheStorage` với một `Cache`, tên cache với khóa request bên trong cache.
2. Chọn `has()`, `open()` hoặc `keys()` theo ý định và dự đoán được tác dụng phụ của lựa chọn đó.
3. Thiết kế tên ổn định, có namespace và phiên bản có ý nghĩa, không sinh tên mới theo từng lượt hiển thị.
4. Tách danh sách quan sát được, tên được ứng dụng sở hữu và tên đang được chọn để thao tác.
5. Xử lý cổng truy cập vắng, lỗi quyền, lỗi mở và kết quả về muộn mà không nói sai trạng thái.
6. Viết kiểm thử có giới hạn cho lớp điều phối, đồng thời chỉ rõ phần nào chưa được kiểm chứng bằng trình duyệt thật.

## 1. Một danh mục cache cũng cần thiết kế

Giả sử một ứng dụng học tập có phần khung giao diện và một nhóm nội dung công khai có thể dùng ngoại tuyến. Nhóm phát triển muốn một màn hình chẩn đoán nhỏ: xem các vùng đã đặt tên, kiểm tra một tên đã biết, hoặc mở một vùng đã được duyệt trong thiết kế. Màn hình không cần tải tài nguyên, xem dữ liệu cá nhân hay dọn toàn bộ vùng lưu trữ.

Một cách làm dễ gây nhầm là gọi `open()` chỉ để xem tên có tồn tại hay không. Mã chạy qua, nhận một object và giao diện hiện “đã có dữ liệu”. Nhưng thao tác vừa gọi có thể chính là thao tác tạo cache mới rỗng. Kết quả trên màn hình đã đánh đồng ba câu hỏi:

- Trước thao tác có một tên tương ứng không?
- Sau thao tác đã nhận được một object đại diện cache chưa?
- Những request/response cần thiết đã được ghi và có thể phục vụ chưa?

Bài này tập trung vào hai câu hỏi đầu. Nó không triển khai tải tài nguyên hay xác nhận bộ nội dung offline. Toàn bộ sản phẩm mẫu chỉ giữ **tên, số nhận diện nội bộ và facade rỗng trong RAM**. Không có đường gọi Cache API native, service worker, mạng, cookie, cơ sở dữ liệu hay tệp của người dùng.

Đầu ra cần đạt không phải một danh sách thật trên thiết bị. Đó là khả năng giải thích từng chuyển trạng thái của một lớp quản lý tên, nhận biết quyền sở hữu và viết assertion cho điều giao diện được phép khẳng định.

### 1.1. Hợp đồng sản phẩm trước tên phương thức

Màn hình học tập dùng ba lệnh:

| Lệnh trong UI | Câu hỏi nghiệp vụ | Điều UI không được suy ra |
| --- | --- | --- |
| Liệt kê tên | Cổng vừa trả những tên nào trong lần quan sát này? | Đây là danh sách trực tiếp, đầy đủ mãi về sau |
| Kiểm tra tên | Tên tổng hợp đã chọn có được cổng xác nhận hiện diện không? | Có nội dung đúng phiên bản hoặc đủ offline |
| Mở tên sở hữu | Đã nhận được facade từ thao tác mở tên được cho phép chưa? | Chính lượt này đã tạo mới, hoặc dữ liệu đã được ghi |

Từ “cổng” chỉ một dependency được tiêm vào. Trong bài, cổng luôn là object mô phỏng do `makeWorld()` tạo. Có cổng giúp kiểm thử logic mà không cần động vào trạng thái của một website thực.

### 1.2. Một ví dụ đặt tên cụ thể

Nhóm chọn danh mục cố định:

- `bp-lab:shell:v1`: bộ khung phiên bản minh họa 1.
- `bp-lab:lessons:v1`: nhóm nội dung công khai phiên bản minh họa 1.
- `bp-lab:shell:v2`: bộ khung phiên bản minh họa 2.

Hai tên bổ sung chỉ tồn tại để thử quy tắc sở hữu:

- `other-lab:shell:v1`: tên của thành phần khác trong thế giới mô phỏng.
- `bp-lab:experimental:v9`: có prefix nhìn giống nhưng chưa nằm trong danh mục được phép mở.

Đây là token học tập, không phải tên lấy từ trình duyệt. Không đặt email, ID tài khoản, lịch sử trang, token hay thông tin người dùng vào tên. Tên cũng là dữ liệu mà màn hình chẩn đoán có thể vô tình làm lộ nếu thiết kế thiếu cân nhắc.

## 2. Bản đồ API thật: chỉ đối chiếu, không gọi trong demo

### 2.1. Hai cấp object, hai nghĩa của `keys`

`CacheStorage` là cấp quản lý các cache có tên. Một object `Cache` là cấp chứa các cặp request/response. Vì vậy, `CacheStorage.keys()` trả danh sách tên cache, còn `Cache.keys()` liên quan các request trong một cache. Hai phương thức cùng tên nhưng không cùng đơn vị kết quả. Tài liệu [CacheStorage của MDN](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage) giúp đối chiếu ranh giới hai cấp này.

Trong bài, `registry.port` là cổng ở cấp tên. Nó không cung cấp `match()`, `put()` hoặc danh sách request. `handle` do mock trả về chỉ là facade không có dữ liệu tài nguyên. Cách thu hẹp đó làm một assertion như `registry.inspect().length === 1` chỉ có nghĩa một **tên** đã có trong registry RAM.

### 2.2. Bảng hợp đồng quan trọng

| Phương thức ở cấp CacheStorage | Giá trị hoàn tất | Hệ quả cần nhớ |
| --- | --- | --- |
| `has(cacheName)` | Boolean | Kiểm tra tên; không dùng như thao tác tạo |
| `open(cacheName)` | Object `Cache` | Mở cache đã có hoặc tạo cache mới nếu chưa có |
| `keys()` | Danh sách tên | Thứ tự tên tương ứng thứ tự các entry được thêm vào name-to-cache map |

Các hợp đồng này được đối chiếu với [Service Workers: CacheStorage](https://w3c.github.io/ServiceWorker/#cachestorage). Việc gọi `open()` không tự tải tài nguyên. Các thao tác trả Promise nên phải quan sát kết quả hoàn tất, không diễn giải chính object Promise như Boolean hay cache đã sẵn sàng.

Ở mock, mọi tác vụ được đưa vào một hàng đợi do người học bấm từng bước. Đây là lịch riêng của bài, không phải thuật toán I/O, tác vụ hay tranh chấp của engine.

### 2.3. Mở không phải kiểm tra không tác dụng phụ

Nếu ý định chỉ là biết có tên hay chưa, dùng câu hỏi kiểm tra. Theo [tài liệu `has()`](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/has), kết quả là Boolean được Promise hoàn tất. Nếu ý định là cần một cache để tiếp tục công việc, `open()` thích hợp hơn; tên chưa có có thể được tạo khi mở, như [tài liệu `open()`](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/open) mô tả.

Không nhất thiết phải gọi `has()` trước mọi `open()`. Hai bước đó không hợp thành một transaction giữ nguyên điều kiện giữa chúng. Trong thiết kế bài này, kiểm tra và mở là hai nút độc lập vì chúng trả lời hai câu hỏi học tập độc lập. Kết quả mở được ghi là `OPENED_IN_MOCK`, không phải `CREATED_BY_THIS_ACTION`.

Cũng không dùng `a === b` giữa hai object nhận từ hai lần mở để quyết định chúng có cùng cache nền hay không. Danh tính wrapper JavaScript không phải thiết kế định danh cache. Mock cố ý tạo facade mới ở mỗi lần mở, trong khi lab có số record riêng để kiểm tra quan hệ bên trong.

### 2.4. Danh sách không phải một subscription

Theo [tài liệu `keys()`](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/keys), kết quả là mảng tên. Một mảng đã nhận không tự biến thành cửa sổ quan sát mọi thay đổi về sau. Nếu UI cần cập nhật sau một thao tác, phải có chính sách đọc lại hay làm mới phù hợp.

Bài giữ hai dấu hiệu riêng: `listedAt` cho biết lượt đã nhận snapshot, còn `listStatus` cho biết snapshot đang ở trạng thái nào trong hợp đồng UI. Mở một tên không tự sửa mảng snapshot cũ. Làm như vậy vừa giữ đúng thời điểm quan sát, vừa tránh giả vờ rằng app biết mọi thay đổi từ các chủ thể khác.

### 2.5. Nơi truy cập và điều kiện môi trường

CacheStorage được khai báo cho các ngữ cảnh Window và Worker trong secure context. Một trang không cần đăng ký service worker chỉ để lý giải ba phương thức đang học; service worker là cơ chế khác với object quản lý cache. Tuy nhiên, khả năng truy cập và trạng thái lưu trữ thực vẫn phụ thuộc môi trường và chính sách trình duyệt. Tham khảo [thuộc tính `Window.caches`](https://developer.mozilla.org/en-US/docs/Web/API/Window/caches) khi triển khai thực tế.

Không biến câu này thành hướng dẫn dán mã vào một trang tài khoản đang dùng. Demo dưới đây hoàn toàn không đọc thuộc tính native đó. Nhánh “không có cổng” được tạo bằng `null`; nhánh “bị chặn” được tạo bằng một lỗi cố định. Chúng chỉ kiểm chứng cách lớp điều phối phản hồi khi dependency thất bại.

## 3. Đặt tên và nhận quyền sở hữu

### 3.1. Namespace là quy ước phối hợp, không phải quyền truy cập

Tên `bp-lab:shell:v1` dễ đọc hơn `cache1`, nhưng dấu hai chấm không tạo một vùng bảo mật mới. Trong sản phẩm, ranh giới nền tảng đến từ mô hình lưu trữ/ngữ cảnh, còn prefix là quy ước nhóm tự tổ chức. [Storage Standard](https://storage.spec.whatwg.org/#model) mô tả cách các endpoint và storage key nằm trong hạ tầng lưu trữ; không nên dùng một chuỗi do app đặt để thay thế các ranh giới đó.

Trong lab, quyền mở được quyết định bằng một tập tên chính xác. `bp-lab:experimental:v9` vẫn bị từ chối dù cùng prefix. Một biểu thức `startsWith("bp-lab:")` có thể hữu ích để gom nhóm hiển thị, nhưng không được tự trở thành bằng chứng mọi tên đó đã được duyệt cho thao tác thay đổi.

### 3.2. Tách ba tập hợp

Có ba tập không nên nhập làm một:

1. **Danh mục fixture:** năm tên tổng hợp mà bài biết cách hiển thị và kiểm thử.
2. **Tập sở hữu:** ba tên được phép đưa vào lệnh mở của app mẫu.
3. **Snapshot quan sát:** các tên cổng trả về trong một lần liệt kê cụ thể.

Một tên có thể ở danh mục nhưng không sở hữu. Một tên sở hữu có thể chưa được tạo. Một tên đã thấy có thể không xuất hiện trong snapshot khác. UI chỉ cho mở ba tên sở hữu, không cần phát minh quy trình xóa hoặc tự nhận quyền với phần còn lại.

### 3.3. Phiên bản nên biểu đạt một quyết định

Trong ví dụ này `v1` và `v2` là hai nhãn thiết kế. Không so chuỗi tên để suy ra cache nào “tốt hơn”, không lấy phần tử cuối mảng `keys()` làm bản mới nhất. Thứ tự thêm không phải thứ tự ngữ nghĩa phiên bản.

Một nhóm có thể đưa tên đang dùng vào cấu hình phát hành cố định. Điều cần giải thích là khi nào cấu hình đó đổi và ai chịu trách nhiệm. Việc đặt tên khác với migration, xác nhận tài nguyên hay chiến lược thu hồi. Mở một tên `v2` không tự hoàn tất các việc còn lại.

### 3.4. Không sinh tên theo mỗi lần mở

Nếu mỗi lượt hiển thị ghép một timestamp mới vào tên, thao tác mở lặp có thể liên tục tạo những vùng mới. Bài không dùng thuật toán đó. Người học chỉ chọn token có sẵn, registry tối đa năm tên và tối đa 16 yêu cầu trong một world. Giới hạn này làm các ca có thể đọc hết và tự đối chiếu, không nhằm mô phỏng quota native.

Mock từ chối tên ngoài danh mục ngay tại cổng. Đây là **chính sách hẹp của lab**, không phải phát biểu rằng CacheStorage native chỉ chấp nhận các chuỗi như vậy. Tham số native là DOMString theo [Web IDL](https://webidl.spec.whatwg.org/#idl-DOMString); app có quyền kiểm tra chặt hơn để tránh chuyển đổi dữ liệu ngoài ý định.

## 4. Sản phẩm mẫu: phòng thí nghiệm danh mục trong RAM

### 4.1. Chạy và quan sát

Lưu toàn bộ HTML dưới đây thành một tài liệu thử nghiệm riêng nếu muốn xem giao diện. Không có thư viện ngoài. Nút **Thực hiện** chỉ xếp một công việc vào scheduler RAM. Nút **Bước cổng** giải quyết một công việc. Nút **Làm mới view** bỏ quyền công bố kết quả của lượt cũ nhưng không hủy công việc đã xếp.

Với ca **Rỗng**:

1. Chọn “Liệt kê tên”, thực hiện rồi bấm một bước: snapshot là mảng rỗng.
2. Chọn “Kiểm tra tên” với `bp-lab:shell:v1`, thực hiện rồi bước: `PRESENT = false`; registry vẫn rỗng.
3. Chọn “Mở tên sở hữu”, thực hiện rồi bước: nhận `OPENED_IN_MOCK`; registry có một tên nhưng snapshot cũ vẫn rỗng và được đánh dấu cần đọc lại.
4. Liệt kê lại: snapshot có đúng một tên.

Không có nút xóa và không có API ghi request/response. Đầu ra không tuyên bố ứng dụng đã hỗ trợ offline.

### 4.2. Ba quyết định thiết kế cần giữ

- **Phạm vi danh mục là hữu hạn:** tên, seed và lỗi đều có sẵn. Người học không nhập tên của tài nguyên thật, không cần dò danh sách native để làm bài.
- **Mở và quan sát tách riêng:** `openedName`, `probe` và snapshot có bằng chứng khác nhau. Nhánh liệt kê thất bại không biến mảng cũ thành mảng rỗng mới.
- **Quyền công bố có token riêng:** làm mới view chỉ tăng generation. Một open cũ vẫn có thể thay đổi registry, nhưng không được ghi kết quả lên view mới. Điều này là bảo vệ UI, không phải rollback hay hủy I/O.

```mermaid
flowchart TD
  A[Chọn lệnh và tên cố định] --> B{View đã có lệnh pending?}
  B -- Có --> C[Từ chối BUSY]
  B -- Không --> D{Lệnh có hợp lệ?}
  D -- Không --> E[Không gọi cổng]
  D -- Có --> F{Open thuộc tập sở hữu?}
  F -- Không --> E
  F -- Có hoặc lệnh đọc --> G[Lấy cổng bên trong try]
  G --> H{Cổng dùng được?}
  H -- Không --> I[Thông báo lỗi có phạm vi]
  H -- Có --> J[Xếp một job RAM]
  J --> K[Bấm Bước cổng]
  K --> L{Token vẫn sở hữu view?}
  L -- Không --> M[Bỏ kết quả UI, không hoàn tác job]
  L -- Có --> N{Kết quả hợp lệ?}
  N -- Không --> I
  N -- Có --> O[Công bố theo loại lệnh]
  O --> P[Trả trạng thái không busy]
  I --> P
```

### 4.3. HTML hoàn chỉnh

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cache names lab chỉ dùng RAM</title>
<style>
  body { font: 1rem/1.55 system-ui,sans-serif; margin: 1rem auto;
    max-width: 58rem; padding: 0 1rem; color: #18202b; background: #f7fafc; }
  h1 { line-height: 1.2; }
  section { background: white; border: 1px solid #a9b8c8;
    border-radius: .5rem; padding: 1rem; margin: 1rem 0; }
  label { display: block; margin: .6rem 0; }
  select,button { font: inherit; padding: .35rem; max-width: 100%; }
  button { margin: .25rem .35rem .25rem 0; }
  button:focus-visible,select:focus-visible { outline: 3px solid #604acc; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; }
  .banner { border-left: .4rem solid #4169a0; padding-left: .7rem; }
</style>
<h1>Phòng thí nghiệm tên cache</h1>
<p class="banner">Chỉ mô phỏng trong RAM. Không đọc cache trình duyệt,
  không tải tài nguyên và không có thao tác xóa.</p>
<section aria-labelledby="controls">
  <h2 id="controls">Điều khiển</h2>
  <label>Ca mô phỏng
    <select id="fixture">
      <option value="empty">Rỗng</option>
      <option value="existing">Đã có và có tên ngoài sở hữu</option>
      <option value="order">Thứ tự không phải phiên bản</option>
      <option value="unavailable">Không có cổng</option>
      <option value="blocked">Provider bị chặn</option>
      <option value="keysFail">Liệt kê thất bại</option>
      <option value="openFail">Mở thất bại do lỗi quota giả</option>
      <option value="badList">Cổng trả danh sách sai hình dạng</option>
    </select>
  </label>
  <button id="load" type="button">Nạp fixture mới</button>
  <label>Lệnh
    <select id="action">
      <option value="keys">Liệt kê tên</option>
      <option value="has">Kiểm tra tên</option>
      <option value="open">Mở tên sở hữu</option>
    </select>
  </label>
  <label>Tên tổng hợp
    <select id="name"></select>
  </label>
  <button id="run" type="button">Thực hiện</button>
  <button id="step" type="button">Bước cổng</button>
  <button id="reset" type="button">Làm mới view</button>
  <p id="notice" role="status" aria-live="polite"></p>
</section>
<section aria-labelledby="snapshot-title">
  <h2 id="snapshot-title">Snapshot tên đã liệt kê</h2>
  <p id="snapshot-note"></p>
  <ul id="names"></ul>
</section>
<section aria-labelledby="state-title">
  <h2 id="state-title">Bằng chứng của lượt hiện tại</h2>
  <pre id="state"></pre>
  <h3>Registry RAM để tự đối chiếu</h3>
  <pre id="registry"></pre>
</section>
<script>
"use strict";
(() => {
  const NAMES = Object.freeze([
    "bp-lab:shell:v1",
    "bp-lab:lessons:v1",
    "bp-lab:shell:v2",
    "other-lab:shell:v1",
    "bp-lab:experimental:v9"
  ]);
  const OWNED = new Set(NAMES.slice(0, 3));
  const KINDS = Object.freeze([
    "empty", "existing", "order", "unavailable", "blocked",
    "keysFail", "openFail", "badList"
  ]);
  function fault(name) {
    const error = new Error("Lỗi cố định của fixture");
    error.name = name;
    return error;
  }
  function knownName(name) {
    if (typeof name !== "string" || !NAMES.includes(name)) {
      throw fault("LabNameError");
    }
    return name;
  }
  function classify(name) {
    return OWNED.has(name) ? "owned" : "not-owned";
  }
  function makeScheduler() {
    const jobs = [];
    let total = 0;
    return Object.freeze({
      enqueue(work) {
        if (total >= 16 || jobs.length >= 4) {
          return Promise.reject(fault("LabLimitError"));
        }
        total += 1;
        return new Promise((resolve, reject) => {
          jobs.push(() => {
            try { resolve(work()); }
            catch (error) { reject(error); }
          });
        });
      },
      async step() {
        const job = jobs.shift();
        if (!job) return false;
        job();
        await Promise.resolve();
        await Promise.resolve();
        return true;
      },
      inspect() { return { pending: jobs.length, total }; }
    });
  }
  function makeRegistry(scheduler, seed, mode) {
    const records = new Map();
    const handles = new WeakMap();
    const calls = { open: 0, has: 0, keys: 0 };
    let serial = 0;
    for (const name of seed) {
      knownName(name);
      records.set(name, { id: ++serial });
    }
    function issue(action, name) {
      calls[action] += 1;
      return scheduler.enqueue(() => {
        if (mode === "keysFail" && action === "keys") {
          throw fault("LabReadError");
        }
        if (mode === "openFail" && action === "open") {
          throw fault("QuotaExceededError");
        }
        if (action === "keys") {
          return mode === "badList" ? [17] : [...records.keys()];
        }
        if (action === "has") return records.has(name);
        if (!records.has(name)) records.set(name, { id: ++serial });
        const facade = Object.freeze({});
        handles.set(facade, records.get(name).id);
        return facade;
      });
    }
    const port = Object.freeze({
      open(name) { return issue("open", knownName(name)); },
      has(name) { return issue("has", knownName(name)); },
      keys() { return issue("keys"); }
    });
    return Object.freeze({
      port,
      inspect() {
        return [...records].map(([name, value]) => ({
          name, id: value.id, entryCount: 0
        }));
      },
      stats() { return { ...calls }; },
      handleId(handle) { return handles.get(handle); }
    });
  }
  function makeWorld(kind = "empty") {
    if (!KINDS.includes(kind)) throw fault("LabFixtureError");
    const scheduler = makeScheduler();
    const seed = kind === "order"
      ? [NAMES[2], NAMES[0], NAMES[3], NAMES[1]]
      : kind === "existing" ? [NAMES[0], NAMES[3], NAMES[4]]
      : [];
    const registry = makeRegistry(scheduler, seed, kind);
    let providerCalls = 0;
    function provide() {
      providerCalls += 1;
      if (kind === "unavailable") return null;
      if (kind === "blocked") throw fault("SecurityError");
      return registry.port;
    }
    return Object.freeze({
      kind, scheduler, registry, provide,
      providerCalls() { return providerCalls; }
    });
  }
  function blank(code = "READY") {
    return {
      phase: "idle", code, busy: false, action: null, name: null,
      names: null, listStatus: "unread", listedAt: null,
      openedName: null, probe: null, observerErrors: 0
    };
  }
  function cloneState(state) {
    return {
      ...state,
      names: state.names === null ? null : state.names.map(x => ({ ...x })),
      probe: state.probe === null ? null : { ...state.probe }
    };
  }
  function errorCode(error) {
    if (error && error.name === "LabUnavailableError") return "UNAVAILABLE";
    if (error && error.name === "SecurityError") return "BLOCKED";
    if (error && error.name === "QuotaExceededError") return "QUOTA";
    if (error && error.name === "LabShapeError") return "BAD_RESULT";
    if (error && error.name === "LabLimitError") return "LIMIT";
    return "FAILED";
  }
  function makeController(provide, onChange = () => {}) {
    let state = blank();
    let generation = 0;
    let active = null;
    let disposed = false;
    function emit() {
      try { onChange(cloneState(state)); }
      catch (_) { state.observerErrors += 1; }
    }
    function current(ticket) {
      return !disposed && ticket === generation;
    }
    function ignored() { return { accepted: false, code: "IGNORED" }; }
    function invalid(code, action, name) {
      state = { ...state, phase: "error", code, action,
        name: typeof name === "string" && NAMES.includes(name) ? name : null };
      emit();
      return { accepted: false, code };
    }
    async function run(action, name = NAMES[0]) {
      if (disposed) return { accepted: false, code: "DISPOSED" };
      if (active !== null) return { accepted: false, code: "BUSY" };
      if (!["open", "has", "keys"].includes(action)) {
        return invalid("BAD_ACTION", null, null);
      }
      if (action !== "keys" && !NAMES.includes(name)) {
        return invalid("BAD_NAME", action, null);
      }
      if (action === "open" && !OWNED.has(name)) {
        return invalid("NOT_OWNED", action, name);
      }
      const ticket = ++generation;
      active = ticket;
      state = { ...state, phase: "pending", code: "PENDING", busy: true,
        action, name: action === "keys" ? null : name };
      if (action === "keys" && state.names !== null) state.listStatus = "unverified";
      if (action === "open") state.openedName = null;
      if (action === "has") state.probe = null;
      emit();
      try {
        const port = provide();
        if (!port || !["open", "has", "keys"].every(k => typeof port[k] === "function")) {
          throw fault("LabUnavailableError");
        }
        const value = action === "keys" ? await port.keys() : await port[action](name);
        if (!current(ticket)) return ignored();
        if (action === "keys") {
          if (!Array.isArray(value) || value.length > NAMES.length ||
              value.some(x => typeof x !== "string" || !NAMES.includes(x)) ||
              new Set(value).size !== value.length) {
            throw fault("LabShapeError");
          }
          state.names = value.map(x => ({ name: x, ownership: classify(x) }));
          state.listedAt = ticket;
          state.listStatus = "snapshot";
          state.code = "LISTED_IN_MOCK";
        } else if (action === "has") {
          if (typeof value !== "boolean") throw fault("LabShapeError");
          state.probe = { name, present: value };
          state.code = "CHECKED_IN_MOCK";
        } else {
          if (value === null || typeof value !== "object") throw fault("LabShapeError");
          state.openedName = name;
          if (state.names !== null) state.listStatus = "possibly-stale";
          state.code = "OPENED_IN_MOCK";
        }
        state.phase = "done";
        return { accepted: true, code: state.code };
      } catch (error) {
        if (!current(ticket)) return ignored();
        state.phase = "error";
        state.code = errorCode(error);
        return { accepted: true, code: state.code };
      } finally {
        if (current(ticket)) {
          active = null;
          state.busy = false;
          emit();
        }
      }
    }
    function resetView() {
      if (disposed) return;
      generation += 1;
      active = null;
      state = blank("VIEW_RESET");
      emit();
    }
    function dispose() {
      disposed = true;
      generation += 1;
      active = null;
    }
    emit();
    return Object.freeze({
      run, resetView, dispose,
      inspect() { return cloneState(state); }
    });
  }
  globalThis.cacheNamesLesson = Object.freeze({
    NAMES, KINDS, classify, makeWorld, makeController
  });
})();
</script>
<script>
"use strict";
(() => {
  const api = globalThis.cacheNamesLesson;
  function mount(doc) {
    const ids = ["fixture", "action", "name", "load", "run", "step", "reset",
      "notice", "snapshot-note", "names", "state", "registry"];
    const el = Object.fromEntries(ids.map(id => [id, doc.getElementById(id)]));
    if (Object.values(el).some(value => !value) || !api) return null;
    for (const name of api.NAMES) {
      const option = doc.createElement("option");
      option.value = name;
      option.textContent = `${name} (${api.classify(name)})`;
      el.name.append(option);
    }
    el.name.value = api.NAMES[0];
    let world = null;
    let controller = null;
    let dead = false;
    function draw(state) {
      if (dead) return;
      el.state.textContent = JSON.stringify(state, null, 2);
      const snapshot = state.names;
      const list = [];
      if (snapshot !== null) {
        for (const row of snapshot) {
          const li = doc.createElement("li");
          li.textContent = `${row.name} / ${row.ownership}`;
          list.push(li);
        }
      }
      el.names.replaceChildren(...list);
      el["snapshot-note"].textContent = snapshot === null
        ? "Chưa có snapshot liệt kê; không đồng nghĩa registry rỗng."
        : `Snapshot lượt ${state.listedAt}: ${snapshot.length} tên; trạng thái ${state.listStatus}.`;
      el.notice.textContent = `${state.code}. Kết quả chỉ thuộc fixture RAM.`;
      el.run.disabled = state.busy;
      el.step.disabled = !world || world.scheduler.inspect().pending === 0;
      el.load.disabled = state.busy || Boolean(world && world.scheduler.inspect().pending);
      el.registry.textContent = world ? JSON.stringify({
        kind: world.kind,
        records: world.registry.inspect(),
        calls: world.registry.stats(),
        scheduler: world.scheduler.inspect()
      }, null, 2) : "Chưa nạp";
    }
    function refresh() { if (controller) draw(controller.inspect()); }
    function load() {
      if (world && (world.scheduler.inspect().pending || controller.inspect().busy)) return;
      if (controller) controller.dispose();
      world = api.makeWorld(el.fixture.value);
      controller = api.makeController(world.provide, draw);
      refresh();
    }
    function run() {
      if (!controller) return;
      const pending = controller.run(el.action.value, el.name.value);
      refresh();
      pending.then(refresh, refresh);
    }
    async function step() {
      if (!world) return;
      await world.scheduler.step();
      refresh();
    }
    function reset() { if (controller) controller.resetView(); refresh(); }
    el.load.addEventListener("click", load);
    el.run.addEventListener("click", run);
    el.step.addEventListener("click", step);
    el.reset.addEventListener("click", reset);
    load();
    return Object.freeze({
      inspect() { return controller.inspect(); },
      world() { return world; },
      dispose() {
        dead = true;
        controller.dispose();
        el.load.removeEventListener("click", load);
        el.run.removeEventListener("click", run);
        el.step.removeEventListener("click", step);
        el.reset.removeEventListener("click", reset);
      }
    });
  }
  globalThis.cacheNamesUI = Object.freeze({ mount });
  if (typeof document !== "undefined") globalThis.cacheNamesMounted = mount(document);
})();
</script>
</html>
```

## 5. Đọc sâu theo bằng chứng và quyền sở hữu

### 5.1. Điều mock làm và cố ý không làm

Registry dùng một `Map` để giữ tên theo thứ tự thêm. Mỗi record chỉ có `id`; `entryCount: 0` là nhãn chẩn đoán cố định để nhắc rằng bài không lưu tài nguyên. `WeakMap` nối facade với ID nội bộ, chỉ dành cho kiểm thử lab. Object trả về từ `open()` không có thuộc tính `name`, `id` hay `entryCount` để app tùy ý dựa vào.

`inspect()`, `stats()` và `handleId()` không phải phương thức CacheStorage. Chúng là cửa quan sát được dựng riêng để có thể chứng minh một lệnh kiểm tra không tạo tên, hoặc hai facade khác nhau vẫn trỏ một record. Không mang những phương thức đó sang mã nền tảng thật rồi kỳ vọng chúng tồn tại.

Mock cũng không mô phỏng origin, storage key, quota byte, process crash, eviction, quyền hoặc tranh chấp native. Ca `openFail` chỉ phát một lỗi có tên `QuotaExceededError` trước khi thêm record; nó không đo và không làm đầy bất kỳ hạn mức nào. Giới hạn 16 yêu cầu và năm record là chính sách giảng dạy, không phải số liệu nền tảng.

### 5.2. Vì sao `has` không được đổi thành `open`

Hãy nhìn `issue()`. Nhánh `has` trả `records.has(name)` trước khi đi đến đoạn tạo record. Nhánh `open` mới có lệnh thêm tên khi thiếu. Chỉ một vị trí điều khiển khác đã thay đổi hậu điều kiện của thao tác.

Trong kiểm thử, cần kiểm cả kết quả lẫn dữ liệu: sau `has` trả false, số record vẫn bằng không. Nếu chỉ assert kết quả là Boolean, một mock viết sai vừa tạo record vừa trả false vẫn có thể lọt. Đây là ví dụ vì sao điều không được xảy ra cũng cần assertion.

Ở UI, nhãn `CHECKED_IN_MOCK` đi cùng `probe` có `name` và `present`. Một thông báo lỗi không đi cùng `present: false`; false là kết quả hợp lệ của một lần kiểm tra, không phải giá trị mặc định dùng cho mọi thất bại.

### 5.3. Không có “đã tạo mới” trong kết quả mở

Lớp điều phối không biết thao tác mở đã tái dùng hay tạo mới. Mock có thể biết điều đó bên trong `records`, nhưng cổng ứng dụng cố ý không trả cờ `created`. Vì vậy, trạng thái chỉ ghi `openedName` sau khi facade đã được trả về.

Không lấy một snapshot cũ thiếu tên rồi ghép với open thành công để suy ra chính lượt này tạo nó. Giữa hai quan sát có thể có các tác nhân khác trong thiết kế thực. Trong lab, không cần giả lập mọi tranh chấp để đặt giới hạn hợp lý cho câu chữ: chỉ báo điều giao thức thực sự trả.

Tương tự, `openedName` không chứng minh cache có tài nguyên. Nếu chức năng cần chứng minh offline, đó là hợp đồng khác, cần kiểm nội dung và phản hồi mong đợi, không chỉ một tên có mặt.

### 5.4. Danh sách cũ vẫn hữu ích nếu được gắn nhãn

`names === null` nghĩa chưa có snapshot thành công. `names.length === 0` nghĩa đã có một snapshot thành công với không tên nào. Hai trạng thái phải hiển thị khác nhau.

Sau khi mở, snapshot cũ được giữ lại và `listStatus` chuyển `possibly-stale`. Khi bắt đầu liệt kê lại, snapshot cũ nếu có được đánh dấu `unverified`; chỉ khi kết quả mới đạt kiểm tra hình dạng mới thay mảng và mốc `listedAt`. Nếu liệt kê thất bại, dữ liệu cũ không bị biến thành một bằng chứng rỗng mới.

Người đọc có thể chọn thiết kế ẩn snapshot cũ thay vì giữ nó, nhưng phải nói rõ chính sách. Điều không nên làm là vừa giữ dữ liệu vừa bỏ mọi dấu hiệu về thời điểm và tình trạng xác minh.

### 5.5. “Làm mới view” không hủy một lần mở

Đây là ca quan trọng nhất về bất đồng bộ:

1. World rỗng, gọi mở tên sở hữu. Một job pending nằm trong scheduler.
2. Bấm “Làm mới view”. Controller tăng `generation`, bỏ `active`, tạo state mới.
3. Bấm “Bước cổng”. Registry thực thi job cũ và thêm record.
4. Promise mở hoàn tất, nhưng token cũ không còn quyền công bố. `run()` trả `IGNORED`; view vẫn `VIEW_RESET`.
5. Liệt kê mới rồi bước: tên vừa được mở xuất hiện trong snapshot mới.

Kết quả cũ bị bỏ ở tầng UI, còn tác dụng của job vẫn tồn tại trong registry RAM. Mã không giả vờ có `AbortSignal` hay phương thức cancel cho `open()`. Không dùng generation token như bằng chứng dữ liệu đã được hoàn tác.

Vì view mới có thể đang sở hữu một lệnh khác, `finally` của lượt cũ cũng kiểm token trước khi đổi `busy`. Nếu bỏ điều kiện đó, một Promise cũ có thể mở khóa nút Thực hiện trong khi lệnh mới còn pending. Kiểm đúng nhánh success nhưng quên `finally` vẫn là một lỗi quyền sở hữu.

### 5.6. Snapshot được copy khỏi controller

`inspect()` và đối số của observer đều qua `cloneState()`. Một người nhận sửa `snapshot.names[0].ownership` không được phép sửa state bên trong. `probe` cũng được copy vì nó là object lồng.

Ở đây DTO chỉ có chuỗi, Boolean, số và mảng row nhỏ. Không có lý do đưa facade Cache vào view model hoặc serialize nó bằng JSON. View chỉ cần tên đã chọn và mã kết quả. Giảm dữ liệu đi qua biên làm hợp đồng dễ kiểm tra hơn.

Observer vẽ UI cũng không được làm thay đổi kết cục thao tác. `emit()` bắt lỗi observer riêng và tăng `observerErrors`; nó không biến một lần mở đã hoàn tất thành lỗi cổng. Trong ứng dụng thật cần một cơ chế báo lỗi giao diện phù hợp, nhưng không nên chồng lỗi quan sát lên lỗi nghiệp vụ mà không phân biệt.

## 6. Ma trận chạy tay và kiểm thử công bố

### 6.1. Tám fixture, mỗi fixture trả lời một câu hỏi

| Fixture | Thử nghiệm có ý nghĩa | Điều cần thấy |
| --- | --- | --- |
| `empty` | has, open, keys lần lượt | has không tạo; open nhận facade; list phải được đọc riêng |
| `existing` | keys rồi mở tên đã có | Có ba tên seed; chỉ một tên trong đó được sở hữu; mở lại không thêm tên |
| `order` | keys | Tên `shell:v2` đứng trước `shell:v1` theo seed, không tự sắp phiên bản |
| `unavailable` | bất kỳ lệnh hợp lệ | UNAVAILABLE, không job cổng |
| `blocked` | bất kỳ lệnh hợp lệ | BLOCKED từ provider trong try, không đoán trình duyệt ở chế độ nào |
| `keysFail` | keys | FAILED, không coi là danh sách rỗng thành công |
| `openFail` | open | QUOTA giả, không thêm record, không lặp để dò hạn mức |
| `badList` | keys | BAD_RESULT vì fixture vi phạm hợp đồng row, không vẽ số như tên |

Tên ngoài sở hữu có thể được kiểm tra trong RAM vì nó thuộc danh mục tổng hợp biết trước. Lệnh mở tên đó bị chặn trước khi gọi provider. Bài không cung cấp textbox nhận tên tùy ý hay chức năng khám phá ngữ cảnh khác.

### 6.2. Bộ kiểm thử có thể chạy lại

Mở console của **chính bản sao lab riêng** sau khi nạp HTML rồi chạy khối sau. Tất cả world do kiểm thử tạo đều mới, không chia sẻ state với giao diện. Không cần adapter native. `check()` ném lỗi nếu điều kiện sai; không chỉ in một nhãn PASS vô điều kiện.

```js
async function runCacheNamesChecks() {
  const L = globalThis.cacheNamesLesson;
  let count = 0;
  const check = (value, label) => {
    count += 1;
    if (!value) throw new Error(`FAIL ${count}: ${label}`);
  };
  const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const settle = async (w, promise) => {
    const stepped = await w.scheduler.step();
    check(stepped, "Có một job được giải quyết");
    return promise;
  };
  const [shell, lessons, shell2, foreign, unknown] = L.NAMES;
  const w = L.makeWorld("empty");
  const c = L.makeController(w.provide);
  check(c.inspect().names === null, "Chưa quan sát không phải mảng rỗng");
  let p = c.run("has", shell);
  check(c.inspect().busy, "Lệnh kiểm tra pending");
  check(w.registry.inspect().length === 0, "Trước step vẫn rỗng");
  await settle(w, p);
  check(c.inspect().probe.present === false, "Tên chưa có");
  check(w.registry.inspect().length === 0, "has không tạo record");
  p = c.run("keys");
  await settle(w, p);
  check(eq(c.inspect().names, []), "Snapshot rỗng đã xác nhận");
  const firstList = c.inspect().listedAt;
  p = c.run("open", shell);
  check(c.inspect().openedName === null, "Chưa nhận facade khi pending");
  await settle(w, p);
  check(c.inspect().code === "OPENED_IN_MOCK", "Chỉ báo mở");
  check(w.registry.inspect().length === 1, "Một tên sau open");
  check(eq(c.inspect().names, []), "Không tự sửa snapshot trước");
  check(c.inspect().listStatus === "possibly-stale", "Đánh dấu cần đọc lại");
  p = c.run("keys");
  await settle(w, p);
  check(c.inspect().names[0].name === shell, "List mới thấy tên");
  check(c.inspect().listedAt > firstList, "Có mốc quan sát mới");
  const copy = c.inspect();
  copy.names[0].ownership = "changed";
  check(c.inspect().names[0].ownership === "owned", "Row được copy");
  const before = w.providerCalls();
  check((await c.run("open", foreign)).code === "NOT_OWNED", "Chặn foreign");
  check((await c.run("open", unknown)).code === "NOT_OWNED", "Prefix chưa đủ");
  check(w.providerCalls() === before, "Không gọi provider cho tên không sở hữu");
  check((await c.run("open", "not-in-fixture")).code === "BAD_NAME", "Tên ngoài catalog");
  check((await c.run("other")).code === "BAD_ACTION", "Lệnh ngoài hợp đồng");
  const aPromise = w.registry.port.open(shell);
  const a = await settle(w, aPromise);
  const bPromise = w.registry.port.open(shell);
  const b = await settle(w, bPromise);
  check(a !== b, "Facade mới, không dùng === làm định danh nền");
  check(w.registry.handleId(a) === w.registry.handleId(b), "Cùng record của lab");
  check(w.registry.inspect().length === 1, "Mở lặp không thêm tên");
  check(Object.keys(a).length === 0, "Không giả Cache có name/id public");
  const order = L.makeWorld("order");
  const ordered = order.registry.port.keys();
  const names = await settle(order, ordered);
  check(eq(names, [shell2, shell, foreign, lessons]), "Giữ thứ tự thêm");
  names.reverse();
  check(order.registry.inspect()[0].name === shell2, "Đổi mảng không đổi registry");
  const existing = L.makeWorld("existing");
  const ce = L.makeController(existing.provide);
  await settle(existing, ce.run("keys"));
  check(ce.inspect().names.filter(r => r.ownership === "owned").length === 1,
    "Không tự nhận sở hữu mọi tên nhìn thấy");
  for (const [kind, action, code] of [
    ["unavailable", "keys", "UNAVAILABLE"],
    ["blocked", "keys", "BLOCKED"],
    ["keysFail", "keys", "FAILED"],
    ["openFail", "open", "QUOTA"],
    ["badList", "keys", "BAD_RESULT"]
  ]) {
    const f = L.makeWorld(kind);
    const ctl = L.makeController(f.provide);
    const result = ctl.run(action, shell);
    if (f.scheduler.inspect().pending) await f.scheduler.step();
    await result;
    check(ctl.inspect().code === code, `Phân loại ${kind}`);
    check(!ctl.inspect().busy, `Trả busy ${kind}`);
    check(ctl.inspect().names === null, `Không bịa snapshot ${kind}`);
    check(f.registry.inspect().length === 0, `Không thêm record ${kind}`);
  }
  const late = L.makeWorld("empty");
  const cl = L.makeController(late.provide);
  const old = cl.run("open", shell);
  cl.resetView();
  const next = cl.run("has", lessons);
  await late.scheduler.step();
  check((await old).code === "IGNORED", "Bỏ kết quả cũ");
  check(cl.inspect().busy, "finally cũ không mở khóa lượt mới");
  check(late.registry.inspect().length === 1, "Reset view không hoàn tác open");
  await late.scheduler.step();
  await next;
  check(cl.inspect().probe.name === lessons, "Lượt mới giữ đúng tên");
  check(cl.inspect().probe.present === false, "Đọc đúng kết quả mới");
  const pending = cl.run("keys");
  const calls = late.providerCalls();
  check((await cl.run("has", shell)).code === "BUSY", "Single-flight trong view");
  check(late.providerCalls() === calls, "BUSY không tạo job phụ");
  await settle(late, pending);
  cl.dispose();
  check((await cl.run("keys")).code === "DISPOSED", "View tháo không nhận lệnh");
  const observed = L.makeWorld("empty");
  const co = L.makeController(observed.provide, () => { throw new Error("view"); });
  await settle(observed, co.run("open", shell));
  check(co.inspect().code === "OPENED_IN_MOCK", "Observer không đổi kết cục cổng");
  check(co.inspect().observerErrors > 0, "Lỗi observer có dấu hiệu riêng");
  return { assertions: count, result: "PASS", nativeAccesses: "NOT_USED" };
}
runCacheNamesChecks().then(console.log, console.error);
```

Bộ kiểm thử công bố chạm đến cả nhánh không tác dụng phụ và quyền công bố kết quả. Nó không xác minh implementation của trình duyệt. Các nhãn lỗi, lịch FIFO và facade ở đây thuộc code do bài dựng, không phải kết luận về độ bền lưu trữ hay quota của một thiết bị.

### 6.3. Điều kiện PASS cần được diễn giải theo tầng

Có thể chia bằng chứng thành ba lớp:

- **Syntax:** script và lời giải được parser chấp nhận. Chưa chứng minh kết quả nghiệp vụ.
- **Logic với fixture:** các assertion về tên, trạng thái, số record, token và lỗi chạy qua trên dữ liệu tổng hợp. Chưa chứng minh API native.
- **Giao diện với DOM shim:** event handler cập nhật text, trạng thái nút và hàng hiển thị theo hợp đồng. Chưa chứng minh bố cục, bàn phím hay trình đọc màn hình.

Tự bấm một ca trong trình duyệt, nếu đã làm, cũng chỉ là bằng chứng cho ca đó và môi trường đó. Không lấy một lần mở HTML làm chứng cứ mọi phiên bản browser, chính sách lưu trữ, Worker hoặc điều kiện nhiều tab đều đúng.

### 6.4. Bằng chứng thực thi của bản bài học này

Mã được trích từ đúng Markdown đã lưu và kiểm trên **Node v24.24.0**. Bộ kiểm thử công bố hoàn tất **66 assertion PASS**; thêm **80 assertion logic/biên PASS** kiểm giới hạn hàng đợi, số yêu cầu, hình dạng kết quả sai, copy snapshot, provider thiếu, lỗi đến muộn và dispose không rollback. Cả năm lời giải được thực thi và qua các tự kiểm tra của chúng.

Một DOM/event shim có kiểm soát chạy thêm **37 assertion PASS** về nút, danh sách, thông báo, lượt cũ/lượt mới, thay fixture và gỡ listener. Hai script HTML và sáu khối JavaScript được parser chấp nhận. Các bẫy truy cập dependency xác nhận **0 lần gọi mạng hoặc kho native** trong các lượt kiểm đó.

**Chưa kiểm thử:** CacheStorage/Cache native, secure-context exposure thật, quota, I/O, persistence, eviction, nhiều tab/Worker, chính sách phân vùng, CSS/rendering, thao tác bàn phím và công nghệ hỗ trợ. Đối chiếu tài liệu chuẩn không đổi các mục chưa kiểm này thành PASS. Con số assertion mô tả fixture hữu hạn, không phải chứng nhận mức bao phủ mọi đầu vào.

### 6.5. Kiểm chứng độc lập ở Phase 2

Lượt rà soát độc lập trích lại mã từ Markdown, chạy bộ công bố **66 assertion PASS** và thêm **178 assertion lõi/biên PASS** trên Node v24.24.0. Các ca bổ sung kiểm đủ tám fixture, thao tác kiểm tra không tạo tên, mở lặp không nhân bản, kết quả sai hình dạng, lỗi provider, snapshot còn lại sau lần đọc lỗi, giới hạn hữu hạn và các kết quả cũ về sau reset hoặc dispose. Cả năm lời giải được chạy lại; tổng cộng hai script HTML và sáu khối JavaScript biên dịch thành công.

Một DOM/event shim riêng chạy **72 assertion PASS**: trạng thái nút pending/settled, phân biệt chưa đọc với rỗng, thứ tự tên, nhãn sở hữu, bỏ kết quả cũ nhưng giữ tác dụng job, lỗi từng fixture và tháo listener. Bẫy dependency ghi nhận **0 lần truy cập cache/kho native hoặc mạng**. Đối chiếu [hợp đồng CacheStorage trong W3C](https://w3c.github.io/ServiceWorker/#cachestorage) xác nhận ý nghĩa has/open/keys và thứ tự tên; [mô hình WHATWG Storage](https://storage.spec.whatwg.org/#model) không biến prefix ứng dụng thành ranh giới cách ly. Đó là đối chiếu tài liệu, không phải chạy API thật. Toàn bộ giới hạn native ở mục 6.4 vẫn là **chưa kiểm thử**, kể cả exposure, I/O, quota, nhiều tab/Worker, rendering, bàn phím và AT.

## 7. Những nhánh cần chú ý khi đưa ý tưởng về ứng dụng

### 7.1. Provider phải được gọi trong biên xử lý lỗi

Trong `run()`, `provide()` nằm trong `try`. Điều này khác việc đọc dependency sớm ở top-level rồi chỉ bọc lời gọi `open()` sau đó. Nếu bản thân bước lấy cổng thất bại, giao diện vẫn có nhánh kết quả có thể quan sát.

Đầu vào không có đủ ba phương thức bị xem là `UNAVAILABLE` trong hợp đồng adapter của bài. App chọn kiểm toàn bộ interface nhỏ trước khi làm việc để các nút có cùng một mức sẵn sàng. Đây là lựa chọn kiến trúc, không phải một yêu cầu rằng mọi thư viện phải kiểm tất cả phương thức ngay từ đầu.

Không dùng `UNAVAILABLE` hoặc `BLOCKED` để suy ra người dùng bật chế độ riêng tư, hệ điều hành gì hoặc tài khoản nào. Những thông báo cần thiết cho sản phẩm chỉ là: thao tác hiện tại chưa được xác nhận và chức năng chính cần có đường tiếp tục phù hợp.

### 7.2. Có lỗi không có nghĩa là rỗng

Một danh sách rỗng thành công là dữ kiện. Một lần liệt kê thất bại là thiếu dữ kiện mới. Khi quy đổi cả hai thành `[]`, lớp phía trên không còn cách phân biệt “không thấy tên nào trong snapshot” với “không đọc được”.

Tương tự, `has` false không thay cho lỗi kiểm tra. Bài dùng `probe: null` khi chưa nhận kết quả. Nếu thêm nhánh lỗi has trong bài tập, hãy chứng minh `probe` không bị đặt false để làm UI trông có vẻ đơn giản hơn.

### 7.3. Không tự sort rồi quên bản gốc

Nếu cần bảng chẩn đoán theo thứ tự chữ cái, hãy tạo bản sao phục vụ hiển thị. Đừng sort trực tiếp một mảng rồi tiếp tục dùng nó để giải thích thứ tự API vừa trả. Và đừng cho rằng một kiểu sort chữ cái giải đúng bài toán version của mọi quy ước tên.

Trong lab, UI giữ nguyên thứ tự snapshot. Sự đơn giản đó giúp fixture `order` có expected order rõ ràng. Nếu mở rộng view, cần ghi rõ người đọc đang nhìn thứ tự API hay thứ tự trình bày do app chọn.

### 7.4. Tên nhìn thấy không là danh sách để dọn tự động

Danh mục chẩn đoán thường dẫn đến ý tưởng “xóa mọi tên không phải hiện tại”. Bài không làm điều đó. Trong một phạm vi lưu trữ có thể có nhiều thành phần cùng tồn tại; một tên không khớp cấu hình hiện tại chưa chứng minh nó được phép bị xóa.

Chỉ việc liệt kê cũng nên có mục đích: ở bài này là quan sát năm token giả định. Không gửi danh sách cache thật qua mạng, không biến nó thành dấu vết nhận diện hay chức năng dò các ngữ cảnh khác. Đặt giới hạn sản phẩm ngay từ dependency và UI tốt hơn dựa vào một lời nhắc cuối cùng sau khi đã thu thập quá nhiều dữ liệu.

### 7.5. Không giữ facade trong state có thể serialize

`Cache` native là một interface nền tảng, không phải DTO để copy bằng JSON. Ngay trong lab, facade cũng không có thuộc tính hữu ích để serialize. View model chỉ cần biểu đạt tên và kết quả quan sát; đối tượng cổng và quyền sử dụng nằm bên trong lớp điều phối.

Nếu sau này một hàm cần tiếp tục làm việc với cache đã mở, hãy thiết kế đường trả/nhận đối tượng có chủ sở hữu rõ. Không lấy tên từ một thuộc tính tự tưởng tượng trên object. Cũng không gắn thêm metadata vào facade rồi xem đó là hành vi tiêu chuẩn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc lựa chọn sai | Nguyên nhân và hậu quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Bấm “kiểm tra” rồi số tên tăng | Dùng open cho ý định chỉ quan sát | Kiểm has false và registry vẫn rỗng trong cùng test |
| Có Promise nên điều kiện if luôn vào nhánh có | Nhầm object Promise với Boolean hoàn tất | Chờ kết quả của cổng; UI pending riêng |
| Open xong hiện “đủ nội dung offline” | Nhầm tên/facade với tập request/response | Chỉ hiện OPENED_IN_MOCK trong bài này |
| Open lần hai bị coi là lỗi vì object khác | Dùng === của wrapper làm identity cache | Chọn tên từ cấu hình; test facade khác nhưng record lab giống |
| Một tên cùng prefix được phép mở | Trộn grouping với ownership | Tập tên chính xác chặn experimental:v9 trước provider |
| Mảng rỗng được hiện khi provider ném lỗi | Dùng fallback che mất nguồn bằng chứng | names null hoặc snapshot cũ gắn nhãn chưa xác minh |
| CacheStorage.keys được đọc như URL tài nguyên | Nhầm cấp danh mục với cấp một Cache | Đặt tên biến snapshotNames và không có response trong lab |
| Lấy phần tử cuối làm version mới nhất | Nhầm thứ tự thêm với thứ tự nghiệp vụ | Fixture order có v2 trước v1, cấu hình current riêng |
| Lượt cũ thay nhãn của view mới | Thiếu generation guard khi await kết thúc | Kiểm token cả nhánh thành công, lỗi và finally |
| Làm mới view được gọi là hủy mở | Nhầm bỏ quyền UI với hủy tác dụng cổng | Sau old job, record vẫn có nhưng result UI là IGNORED |
| Đổi snapshot ở bên ngoài làm hỏng state | Trả tham chiếu row nội bộ | cloneState copy mảng và object con; mutation test không đổi state |
| Lỗi renderer bị báo là lỗi lưu trữ | Observer nằm cùng đường lỗi mà không phân tầng | Giữ observerErrors riêng, code mở vẫn OPENED_IN_MOCK |

## Bài thực hành

Mỗi bài dùng world RAM mới và những tên cố định của bài. Không thay provider bằng `caches` native, không thêm tài nguyên mạng, dữ liệu tài khoản hoặc chức năng xóa. Làm phần đề trước, mở phần đối chiếu sau.

### Bài 1. Ba bước, ba bằng chứng

Viết `inspectWithoutCreating()` chạy kiểm tra tên `bp-lab:lessons:v1`, sau đó liệt kê trong world rỗng. Trả `{ present, names, records }`. Kết quả mong đợi là false, mảng rỗng và số record bằng 0. Phải giải quyết job trước khi chờ Promise tương ứng; không thêm timer hay loop vô hạn.

<details>
<summary>Mở lời giải và cách tự kiểm tra Bài 1</summary>

```js
async function inspectWithoutCreating() {
  const L = globalThis.cacheNamesLesson;
  const w = L.makeWorld("empty");
  const c = L.makeController(w.provide);
  const first = c.run("has", L.NAMES[1]);
  await w.scheduler.step();
  await first;
  const present = c.inspect().probe.present;
  const second = c.run("keys");
  await w.scheduler.step();
  await second;
  const result = { present, names: c.inspect().names, records: w.registry.inspect().length };
  if (result.present !== false || result.names.length !== 0 || result.records !== 0) {
    throw new Error("Kiểm tra đã làm thay đổi danh mục hoặc suy sai kết quả");
  }
  return result;
}
```

Câu trả lời không chỉ kiểm `present`. Assertion về số record mới bắt được lỗi dùng thao tác mở dưới nhãn kiểm tra. `names: []` ở đây là kết quả thành công của một lượt liệt kê, không phải giá trị mặc định cho lỗi.

</details>

### Bài 2. Prefix không cấp quyền

Viết `ownershipReport()` cho fixture `existing`: liệt kê snapshot, đếm owned và not-owned, rồi thử mở `bp-lab:experimental:v9`. Chứng minh cổng không nhận thêm yêu cầu mở. Không lọc bỏ các tên ngoài sở hữu rồi tuyên bố đó là toàn bộ snapshot ban đầu.

<details>
<summary>Mở lời giải và cách tự kiểm tra Bài 2</summary>

```js
async function ownershipReport() {
  const L = globalThis.cacheNamesLesson;
  const w = L.makeWorld("existing");
  const c = L.makeController(w.provide);
  const listing = c.run("keys");
  await w.scheduler.step();
  await listing;
  const rows = c.inspect().names;
  const before = w.registry.stats().open;
  const rejected = await c.run("open", L.NAMES[4]);
  const result = {
    owned: rows.filter(r => r.ownership === "owned").length,
    notOwned: rows.filter(r => r.ownership === "not-owned").length,
    code: rejected.code,
    openDelta: w.registry.stats().open - before
  };
  if (result.owned !== 1 || result.notOwned !== 2 ||
      result.code !== "NOT_OWNED" || result.openDelta !== 0) {
    throw new Error("Sai ranh giới quyền sở hữu");
  }
  return result;
}
```

Tên experimental thuộc catalog nhưng không thuộc tập sở hữu. Việc nó giống prefix chỉ là quan hệ chuỗi, không phải quyết định quản trị. Đề không yêu cầu xóa tên đó hay mở nó để xem nội dung.

</details>

### Bài 3. Bỏ kết quả cũ không phải rollback

Viết `resetIsNotRollback()` mở shell v1 trong world rỗng, làm mới view trước khi job chạy, sau đó giải quyết job. Chứng minh kết quả cũ là IGNORED, view còn VIEW_RESET nhưng registry có một tên. Cuối cùng liệt kê mới và thấy tên đó.

<details>
<summary>Mở lời giải và cách tự kiểm tra Bài 3</summary>

```js
async function resetIsNotRollback() {
  const L = globalThis.cacheNamesLesson;
  const w = L.makeWorld("empty");
  const c = L.makeController(w.provide);
  const old = c.run("open", L.NAMES[0]);
  c.resetView();
  await w.scheduler.step();
  const oldResult = await old;
  if (oldResult.code !== "IGNORED" || c.inspect().code !== "VIEW_RESET" ||
      w.registry.inspect().length !== 1) {
    throw new Error("Reset view bị nhầm với hủy hoặc hoàn tác cổng");
  }
  const listing = c.run("keys");
  await w.scheduler.step();
  await listing;
  if (c.inspect().names[0].name !== L.NAMES[0]) throw new Error("List lại sai");
  return { old: oldResult.code, current: c.inspect().code, names: c.inspect().names };
}
```

Điểm đọc lại cuối bài chứng minh sự khác biệt giữa UI đã bỏ quan sát và trạng thái registry sau khi tác vụ cũ vẫn hoàn tất. Không có lời hứa một API có khả năng hủy native nào được sử dụng.

</details>

### Bài 4. Danh sách trình bày khác thứ tự quan sát

Viết `twoOrders()` từ fixture `order`, trả cả thứ tự API-shaped vừa trả và một bản sao sort để trình bày. Chứng minh việc sort không đổi mảng gốc, cũng không tự chọn version hiện tại. Trong bài tập chỉ so chuỗi cố định của fixture, không cần dùng locale của máy làm một tiêu chí đúng/sai.

<details>
<summary>Mở lời giải và cách tự kiểm tra Bài 4</summary>

```js
async function twoOrders() {
  const L = globalThis.cacheNamesLesson;
  const w = L.makeWorld("order");
  const pending = w.registry.port.keys();
  await w.scheduler.step();
  const observed = await pending;
  const before = JSON.stringify(observed);
  const display = [...observed].sort((a, b) => a < b ? -1 : a > b ? 1 : 0);
  const expected = [L.NAMES[2], L.NAMES[0], L.NAMES[3], L.NAMES[1]];
  if (JSON.stringify(observed) !== JSON.stringify(expected) ||
      JSON.stringify(observed) !== before || display === observed) {
    throw new Error("Trộn thứ tự quan sát với bản sao trình bày");
  }
  return { observed, display, currentByPolicy: L.NAMES[2] };
}
```

`currentByPolicy` là tên cấu hình được chỉ định, không suy từ phần tử đầu/cuối của `observed` hoặc `display`. Muốn đổi cấu hình phải có quyết định phát hành riêng, không có thuật toán sort nào tự trao quyết định đó.

</details>

### Bài 5. Lỗi đọc không được thành “không có”

Tạo một provider trả đúng interface nhỏ, nhưng `has()` trả Promise reject với lỗi cố định. Kiểm tra controller không đặt `probe.present = false`, không báo CHECKED_IN_MOCK và không còn busy. Không gọi API thật để gây lỗi.

<details>
<summary>Mở lời giải và cách tự kiểm tra Bài 5</summary>

```js
async function rejectedHasIsUnknown() {
  const L = globalThis.cacheNamesLesson;
  let calls = 0;
  const port = {
    open() { throw new Error("Không được gọi trong bài tập này"); },
    keys() { throw new Error("Không được gọi trong bài tập này"); },
    has() { calls += 1; return Promise.reject(new Error("fixture")); }
  };
  const c = L.makeController(() => port);
  const result = await c.run("has", L.NAMES[0]);
  const state = c.inspect();
  if (calls !== 1 || result.code !== "FAILED" || state.probe !== null || state.busy) {
    throw new Error("Lỗi kiểm tra bị chuyển thành dữ kiện không tồn tại");
  }
  return { code: result.code, probe: state.probe, busy: state.busy };
}
```

`probe: null` giữ nguyên ý nghĩa “chưa có kết quả được xác nhận”. `FAILED` không nhất thiết xác định lỗi nền tảng cụ thể; nó chỉ phản ánh lớp điều phối chưa có ánh xạ chi tiết hơn trong hợp đồng này.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `has(name)` phù hợp hơn `open(name)` khi nút chỉ hứa kiểm tra tồn tại?
2. Sau open hoàn tất, điều gì còn thiếu để tuyên bố ứng dụng dùng offline được?
3. Một tên có cùng prefix và xuất hiện trong keys có tự trở thành tên được phép sửa không?
4. Tại sao mở một tên rồi giữ nguyên snapshot cũ có thể là thiết kế đúng, nếu UI ghi rõ trạng thái?
5. Vì sao `finally` cũng phải kiểm generation khi làm mới view trong lúc lệnh cũ pending?
6. Một lần kiểm thử Node/DOM shim đã chứng minh được điều gì và chưa chứng minh điều gì ở CacheStorage thật?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Ý định kiểm tra không được tự tạo vùng mới. Kết quả Boolean và assertion không tăng record cùng chứng minh hợp đồng trong lab; open có thể mở-hoặc-tạo nên trả lời câu hỏi khác.
2. Còn phải có hợp đồng tài nguyên, xác nhận ghi và đường phục vụ phản hồi phù hợp. Bài chỉ có tên/facade rỗng, không có request/response nên không đưa kết luận offline.
3. Không. Prefix phục vụ tổ chức và snapshot phục vụ quan sát. Quyền thao tác do tập sở hữu/chính sách sản phẩm xác định riêng; token experimental trong lab minh họa đúng điểm này.
4. Snapshot thuộc một lần đọc. Không tự chèn tên vào mảng cũ tránh bịa thời điểm quan sát mới; nhãn possibly-stale và thao tác liệt kê lại cho người đọc biết giới hạn.
5. Nhánh finally cũ có thể xóa busy của một lượt mới nếu không kiểm token, dù code success đã bỏ đúng kết quả cũ. Quyền chốt trạng thái phải áp dụng cho mọi đường kết thúc.
6. Nó chứng minh logic của fixture và cách handler cập nhật mô hình DOM giả dưới lịch xác định. Nó chưa chứng minh API native, quota, persistence, nhiều tab, phân vùng, bố cục, thao tác bàn phím hay AT.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ ra được tên cache khác khóa request trong một cache.
- [ ] Nhãn nút kiểm tra không gọi thao tác tạo dưới dạng một tác dụng phụ ẩn.
- [ ] Không dùng Promise như Boolean hoặc facade đã sẵn sàng.
- [ ] Tên ổn định, không chứa thông tin cá nhân, secret hay ID theo dõi.
- [ ] Tập sở hữu được quyết định riêng, không chỉ từ prefix hay việc nhìn thấy tên.
- [ ] Cấu hình version hiện tại không suy từ thứ tự keys hoặc sort chuỗi.
- [ ] Phân biệt names null với snapshot rỗng thành công.
- [ ] Snapshot cũ được gắn nhãn khi chưa được xác minh lại.
- [ ] Kết quả mở không được dùng để hứa tài nguyên đã đủ offline.
- [ ] Success, error và finally đều tôn trọng quyền công bố của lượt hiện tại.
- [ ] Không coi reset view là hủy hoặc rollback tác vụ đã gửi.
- [ ] Ghi rõ bằng chứng mock/Node/DOM shim và những kiểm chứng native chưa làm.

## Tổng kết

Một lớp quản lý tên cache nhỏ cần trả lời ba câu hỏi riêng: định quan sát hay mở để dùng, tên nào thuộc trách nhiệm của app, và kết quả nào còn quyền cập nhật view. Nếu ba câu hỏi này bị nhập làm một, một lần mở cache rỗng có thể biến thành thông báo offline sai, một snapshot cũ có thể bị hiểu là trạng thái trực tiếp, hoặc một prefix có thể bị dùng như quyền sửa dữ liệu.

Bài mẫu cố ý không giải quyết tải tài nguyên, cache matching, service worker lifecycle hoặc xóa cache. Mọi quan sát thuộc một registry RAM hữu hạn. Giá trị có thể mang sang thiết kế thật là hợp đồng, cách đặt tên, ranh giới dependency và cách kiểm chứng những lời UI được phép nói.

## Tài liệu tham khảo

Các nguồn chính thức được đối chiếu ngày **17/12/2026**. Living Standard và Editor’s Draft có thể thay đổi; bài không dùng nguồn để thay cho thử nghiệm trên một phiên bản browser cụ thể. Mã, danh mục tên, scheduler, chính sách ownership và fixture là thiết kế học tập riêng.

1. [W3C Service Workers: CacheStorage](https://w3c.github.io/ServiceWorker/#cachestorage), cùng các mục has/open/keys: hợp đồng cấp danh mục và name-to-cache map.
2. [MDN CacheStorage.open()](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/open): đối chiếu ý nghĩa mở-hoặc-tạo và giá trị Promise hoàn tất.
3. [MDN CacheStorage.has()](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/has): đối chiếu kiểm tra sự hiện diện theo tên.
4. [MDN CacheStorage.keys()](https://developer.mozilla.org/en-US/docs/Web/API/CacheStorage/keys): đối chiếu danh sách tên và thứ tự thêm.
5. [MDN Window.caches](https://developer.mozilla.org/en-US/docs/Web/API/Window/caches): vị trí truy cập và điều kiện ngữ cảnh của API thực; demo không truy cập thuộc tính này.
6. [WHATWG Storage Standard: model](https://storage.spec.whatwg.org/#model): ranh giới hạ tầng lưu trữ khác quy ước prefix của app.
7. [WHATWG Web IDL: DOMString](https://webidl.spec.whatwg.org/#idl-DOMString): kiểu tham số nền tảng khác allowlist hẹp của fixture.
