# Mở cơ sở dữ liệu và nâng phiên bản với onupgradeneeded

> **Trọng tâm bài học:** Mở kết nối và nâng schema là hai công việc liên quan nhưng có điểm hoàn tất khác nhau. **Nguyên tắc cốt lõi:** Chỉ công bố kết nối ở thành công của yêu cầu mở, giữ migration trong giao dịch nâng phiên bản và trả quyền sở hữu kết nối đúng lúc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lời gọi `open()`, yêu cầu mở, kết nối và giao dịch nâng phiên bản.
2. Dự đoán đường đi khi tạo mới, mở cùng phiên bản, nâng phiên bản và yêu cầu phiên bản thấp hơn.
3. Viết các bước migration cộng thêm theo `oldVersion` để người dùng có thể bỏ qua một phiên bản ứng dụng.
4. Tách đang bị chặn, lỗi migration, lỗi hoàn tất và mở thành công thành những trạng thái trung thực.
5. Thiết kế nơi sở hữu kết nối, phản hồi `versionchange` và đóng kết nối đến muộn khi giao diện đã bỏ kết quả.
6. Kiểm tra các bất biến bằng fixture nhỏ, đồng thời nêu rõ những gì mô hình RAM chưa chứng minh về IndexedDB thật.

## 1. Tình huống: thêm một cách tìm bài học mà không phá bản cũ

Một giao diện danh mục đang dùng schema phiên bản 1. Store `lessons` giữ bài học giả định theo `id` và có index `byTopic`. Bản ứng dụng mới muốn thêm index `byLevel`, không đổi khóa chính và không xóa store cũ.

Có ít nhất bốn người học có thể mở bản ứng dụng đó:

- Người chưa từng mở: cần đi từ không có database đến schema mới.
- Người đã có phiên bản 1: cần giữ các bản ghi và bổ sung index.
- Người đã có phiên bản 2: chỉ cần mở kết nối, không chạy lại migration.
- Người còn giữ giao diện cũ: có thể đang giữ kết nối khiến nâng phiên bản phải chờ.

Một lệnh “tạo store nếu chưa có” chưa đủ mô tả sản phẩm cần làm. Ta còn phải trả lời:

- Ai biết database đang ở phiên bản nào?
- Khi một bước nâng thất bại, giao diện có được dùng schema nửa cũ nửa mới không?
- Nếu người học đổi màn hình trong lúc mở, ai đóng kết nối nhận được sau đó?
- Khi trạng thái là chờ, nút nào giúp người dùng hiểu và xử lý mà không xóa dữ liệu?

Bài này xây một phòng thí nghiệm có lịch bước do người học điều khiển. Tất cả schema, bản ghi, hàng đợi và kết nối trong demo đều là object JavaScript trong RAM. Không có lời gọi IndexedDB native, mạng, storage của website, quyền truy cập hay tệp người dùng.

Mục tiêu không phải viết một IndexedDB thay thế. Mục tiêu là làm lộ ra những quyết định của lớp mở database để ta có thể kiểm tra chúng trước khi gắn vào nền tảng.

### 1.1. Đầu ra cụ thể cần quan sát

Với ca nâng từ 1 lên 2:

- Trước commit của fixture, snapshot công bố vẫn ở phiên bản 1.
- Sau commit, snapshot có thêm `byLevel` và giữ đúng bản ghi mẫu.
- Chỉ sau sự kiện thành công của yêu cầu mở, controller mới có kết quả `open`.
- Khi bỏ quyền sử dụng, kết nối đang sở hữu được đóng đúng một lần.

Với ca lỗi migration:

- Kết quả cuối là lỗi, không phải “mở được một phần”.
- Snapshot công bố vẫn nguyên phiên bản 1.
- Không có kết nối dùng được để đưa cho view.
- Mã giữ chẩn đoán lỗi migration thay vì thay tất cả bằng một thông báo thành công mặc định.

Đây là tiêu chí của bài, không phải phép đo độ bền đĩa hay xác nhận hỗ trợ của mọi trình duyệt.

## 2. Một bản đồ nhỏ của API thật

Các điểm đối chiếu nền tảng cần giữ:

- `IDBFactory.open()` trả `IDBOpenDBRequest`, không trả database hay Promise.
- Phiên bản lớn hơn kích hoạt `upgradeneeded` và giao dịch `versionchange`; cùng phiên bản không nâng; thấp hơn dẫn đến `VersionError`.
- `oldVersion` là mốc cũ. Trong handler nâng, lấy kết nối qua `request.result` và giao dịch qua `request.transaction`.
- Chỉ giao dịch nâng mới được thay tập store/index. Abort hoàn tác thay đổi schema và phiên bản.
- `blocked` là đang chờ kết nối khác, không phải thành công hay lỗi cuối.
- `success` của yêu cầu mở đến sau khi nâng thành công. `versionchange` trên kết nối cũ là tín hiệu nhường quyền để nâng.

Nguồn chuẩn cho bản đồ này là [Indexed Database API 3.0](https://w3c.github.io/IndexedDB/#opening-a-database-connection).

### 2.1. Đọc bốn danh từ như bốn trách nhiệm

| Khái niệm | Cách nhìn trong thiết kế bài | Không được suy diễn |
| --- | --- | --- |
| Factory | Cổng bắt đầu một lần mở | Không phải vùng dữ liệu của một tính năng |
| Open request | Công việc đang chờ kết quả | Chưa có quyền đưa database cho mọi view |
| Connection | Tài nguyên có chủ sở hữu và thời điểm đóng | Không phải biến toàn cục sống mãi |
| Upgrade transaction | Phạm vi thử thay đổi schema | Không phải vùng chờ công việc tùy ý |

Một lỗi tên biến nhỏ có thể tạo nhầm lẫn lớn. `const db = factory.open(...)` khiến những dòng sau nhìn như đang làm việc với connection. Đặt là `request`, và chỉ gán `db` bên trong nhánh thành công, làm rõ một ranh giới quan trọng ngay trong mã.

Tương tự, `request.transaction` không phải nơi lấy một giao dịch thông thường sau khi đã mở xong. Trong bài, nó chỉ được dùng ngay ở handler nâng. Các thao tác dữ liệu sau khi mở cần một thiết kế giao dịch riêng, không giữ đối tượng nâng để tái sử dụng.

### 2.2. Phiên bản schema không phải phiên bản gói ứng dụng

Chọn phiên bản 2 trong ví dụ nghĩa là “cần tập schema mà bài gọi là 2”. Nó không có nghĩa:

- Ứng dụng đang ở bản phát hành `2.0.0`.
- Bản ghi đang có trường dữ liệu `version: 2`.
- Mọi người dùng đều đã đi qua một lần mở ở phiên bản 1.
- Có thể lấy ngày tháng hiện tại làm số nâng mỗi lần tải trang.

Giữ số phiên bản trong cấu hình phát hành ổn định. Tăng nó khi hợp đồng schema thực sự thay đổi và đã có đường nâng được kiểm tra. Việc chỉnh một màu nút không phải lý do để giữ những tab cũ chờ một đợt nâng database.

### 2.3. Bỏ đối số phiên bản không có nghĩa “dùng bản mới nhất của mã”

Trong API thật, bỏ phiên bản sẽ mở phiên bản hiện có; nếu chưa có database thì tạo ở phiên bản 1. Lớp ứng dụng cần schema cụ thể nên không dùng cách bỏ qua mốc một cách vô thức. Hãy xem [hợp đồng của IDBFactory](https://w3c.github.io/IndexedDB/#idbfactory).

Fixture bên dưới cố ý yêu cầu một trong hai số nguyên `1` hoặc `2`. Đây là giới hạn lab, không phải toàn bộ miền giá trị của tiêu chuẩn. Nó giúp ma trận thử giữ nhỏ và tránh nhầm một bộ mô phỏng có hai bước với thư viện mở database tổng quát.

## 3. Thiết kế migration theo đường người dùng thực sự có thể đi

Schema của bài:

| Mốc | Store | Key path | Index |
| --- | --- | --- | --- |
| Chưa có | Không có | Không có | Không có |
| 1 | lessons | id | byTopic → topic |
| 2 | lessons | id | Giữ byTopic, thêm byLevel → level |

Các bước chỉ cộng thêm. Không xóa, đổi tên hay dựng lại store. Bản ghi mẫu được seed trực tiếp vào RAM của fixture, không phải dữ liệu lấy từ người dùng.

Điểm quan trọng nhất là người dùng có thể đi thẳng từ `0` đến `2`. Vì vậy, ta không chọn duy nhất một nhánh bằng `else if`. Ta chạy mọi bước còn thiếu, theo thứ tự mốc.

```js
function addSchema(db, tx, oldVersion, targetVersion) {
  if (oldVersion < 1 && targetVersion >= 1) {
    const store = db.createObjectStore("lessons", { keyPath: "id" });
    store.createIndex("byTopic", "topic", { unique: false });
  }
  if (oldVersion < 2 && targetVersion >= 2) {
    const store = tx.objectStore("lessons");
    store.createIndex("byLevel", "level", { unique: false });
  }
}
```

Hàm này nhận đúng tài nguyên đã được nơi gọi cung cấp. Nó không mở một database thứ hai, không tự bắt đầu giao dịch khác, không chờ người dùng và không đọc mạng.

Tên `byLevel` là tên index; `level` là đường lấy giá trị trong bản ghi. Nhầm hai tên này có thể không lộ ra ở một thử nghiệm chỉ kiểm tra “không có exception”. Trong fixture, ta kiểm tra cả tên lẫn key path và tùy chọn index.

Trong IndexedDB thật, việc thêm index còn liên quan các bản ghi đã có và ràng buộc của index. Model chỉ lưu metadata index; nó không tạo bảng index hoặc kiểm dữ liệu bằng thuật toán native. Vì vậy, test giữ một hàng mẫu không chứng minh đã kiểm mọi nhánh lỗi xây index. Bài chọn index không unique và dữ liệu thường, không tạo trường hợp khai thác hay gây tải.

### 3.1. Đừng biến kiểm tra tồn tại thành cách che sai lệch

Thêm `if (!names.contains(...))` vào mọi dòng có vẻ làm migration an toàn khi chạy lại. Nhưng trước hết cần hỏi vì sao nó chạy lại:

- Đang mở cùng phiên bản thì đường nâng không nên được gọi.
- Đi đúng từ mốc cũ lên mốc mới thì cấu trúc đầu vào phải đúng hợp đồng.
- Nếu mốc là 1 mà store bắt buộc không tồn tại, im lặng tạo lại có thể giấu sai lệch dữ liệu cần được phân loại.

Bài chọn đầu vào có hợp đồng rõ: fixture mốc 1 có `lessons` và `byTopic`. Model báo lỗi nếu không lấy được store bắt buộc, nhưng không thực hiện một vòng kiểm toàn bộ schema cũ hoặc index native. Trong sản phẩm thật, xử lý schema lệch cần một kế hoạch xác minh và phục hồi riêng, không nên được thêm như một nhánh “cho chạy qua” trong ví dụ mở database.

### 3.2. Không giữ giao dịch nâng để đợi công việc ngoài nó

Chuẩn bị cấu hình tĩnh trước khi gọi mở. Trong handler nâng, chỉ thực hiện phần việc thuộc giao dịch. Việc chờ một cuộc gọi mạng, một hộp xác nhận hay một timer khiến thời điểm giao dịch còn nhận công việc không còn là điều mã của ta kiểm soát.

Không dùng câu rút gọn “mọi `await` đều sai” làm mô hình nền tảng. Vấn đề là vòng đời giao dịch và nguồn công việc đang chờ. Lab chọn migration đồng bộ, không có Promise trả về, để hợp đồng đơn giản và kiểm tra được. Nó không kiểm chứng các chi tiết lập lịch microtask của IndexedDB native.

Tham khảo [vòng đời giao dịch](https://w3c.github.io/IndexedDB/#transaction-lifecycle) nếu bạn phải thiết kế migration dữ liệu phức tạp hơn. Bài này không mở rộng sang chuyển đổi nhiều bản ghi, cursor hay các thao tác phá schema.

## 4. Sản phẩm mẫu: mở, chờ, nâng và bỏ kết quả trong RAM

### 4.1. Tám ca cố định

| Ca | Ban đầu → yêu cầu | Điều cố ý tạo |
| --- | --- | --- |
| fresh1 | 0 → 1 | Tạo store và một index |
| fresh2 | 0 → 2 | Chạy liên tiếp hai bước |
| upgrade | 1 → 2 | Thêm một index, giữ hàng mẫu |
| same | 2 → 2 | Không gọi migration |
| lower | 2 → 1 | Lỗi phiên bản |
| blocked | 1 → 2 | Chờ thao tác nhường kết nối mô phỏng |
| migration | 1 → 2 | Lỗi sau khi đã sửa bản nháp |
| commit | 1 → 2 | Lỗi hoàn tất do fixture phát cố định |

Không tăng kích thước dữ liệu để gây lỗi. Ca `commit` không làm đầy dung lượng; nó chỉ chọn một nhánh lỗi trong model. Ca `blocked` cũng không mở tab hay giữ tài nguyên của trang khác.

### 4.2. Ba quyết định thiết kế

1. **Bản nháp tách snapshot công bố.** Mỗi lượt nâng có một bản sao schema riêng. Chỉ bước commit thành công mới thay snapshot. Nhờ đó, bài kiểm tra được “không công bố nửa bản” mà không cần đọc đĩa.
2. **Kết quả Promise luôn là một outcome.** `done` của lớp bài viết luôn fulfill với `open`, `error` hoặc `ignored`. Lỗi nền tảng không bị mất; nó nằm trong outcome. Đây là thiết kế adapter của bài, không phải kiểu trả về native.
3. **Bỏ kết quả không giả làm hủy request.** `dispose()` rút quyền sử dụng của view. Request RAM vẫn có thể tiến đến commit; nếu thành công muộn, adapter đóng kết nối thay vì đưa nó cho view cũ. Bản thân việc bỏ kết quả không hứa hoàn tác một schema đã commit.

Quyết định thứ ba dễ bị bỏ qua nhất. Một Promise đã trả `ignored` chỉ xác nhận view không còn nhận tài nguyên. Nó không phải biên lai rollback. Thử ca nâng, bấm Bỏ kết quả rồi tiếp tục Bước kế sẽ nhìn thấy sự khác biệt đó.

Sơ đồ dưới đây mô tả quyết định của adapter và fixture. Các nút commit, chờ và dispose là mốc quan sát của bài, không phải một lịch task native.

```mermaid
flowchart TD
  A["Bắt đầu một ca mới"] --> B["Factory nhận yêu cầu mở"]
  B --> C{"So phiên bản"}
  C -->|Thấp hơn| D["Outcome lỗi, giữ snapshot"]
  C -->|Cùng mốc| E["Chuẩn bị connection"]
  C -->|Lớn hơn| F{"Có kết nối cũ giả?"}
  F -->|Có| G["Cảnh báo blocked, vẫn pending"]
  G --> H["Người học cho nhường"]
  H --> I["Chạy migration trên draft"]
  F -->|Không| I
  I --> J{"Migration và commit đạt?"}
  J -->|Không| D
  J -->|Có| K["Công bố snapshot mới"]
  K --> E
  E --> L["Request success"]
  L --> M{"View còn nhận kết quả?"}
  M -->|Có| N["Outcome open và sở hữu connection"]
  M -->|Không| O["Đóng connection muộn"]
  N --> P["Dispose hoặc versionchange: đóng"]
```

### 4.3. Cách chạy và đọc kết quả

Lưu nguyên khối HTML sau thành trang học tập riêng. Trang không cần package, máy chủ hay kết nối tài khoản. Nút Bước kế chỉ lấy một callback từ mảng RAM, không điều khiển event loop của trình duyệt thật.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lab mở database trong RAM</title>
<style>
body { font: 1rem/1.6 system-ui; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; }
label, button, select { font: inherit; }
button, select { margin: .3rem; padding: .4rem .6rem; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #eee; color: #151515; }
:focus-visible { outline: 3px solid #1654a0; outline-offset: 3px; }
</style>
<h1>Mở và nâng schema: chỉ mô phỏng trong RAM</h1>
<p>Không đọc hoặc ghi IndexedDB thật. Bản ghi và lịch sự kiện đều là fixture nhỏ.</p>
<label for="case">Ca kiểm tra</label>
<select id="case">
<option value="fresh1">Mới: 0 → 1</option>
<option value="fresh2">Mới: 0 → 2</option>
<option value="upgrade">Nâng: 1 → 2</option>
<option value="same">Cùng mốc: 2 → 2</option>
<option value="lower">Mốc thấp hơn: 2 → 1</option>
<option value="blocked">Chờ nhường kết nối</option>
<option value="migration">Lỗi migration</option>
<option value="commit">Lỗi commit mô phỏng</option>
</select>
<div>
<button id="start" type="button">Bắt đầu ca mới</button>
<button id="step" type="button" disabled>Bước kế</button>
<button id="release" type="button" disabled>Nhường kết nối cũ giả</button>
<button id="dispose" type="button" disabled>Bỏ quyền nhận kết quả</button>
</div>
<p id="status" role="status" aria-live="polite">Chưa bắt đầu.</p>
<pre id="output"></pre>
<script>
"use strict";
globalThis.upgradeLesson = (() => {
  const NAME = "lesson-open-lab";
  const copy = value => JSON.parse(JSON.stringify(value));
  function problem(name, message) {
    const error = new Error(message);
    error.name = name;
    return error;
  }
  function seed(version) {
    const data = { version, stores: {} };
    if (version >= 1) {
      data.stores.lessons = {
        keyPath: "id",
        indexes: { byTopic: { keyPath: "topic", unique: false } },
        rows: [{ id: "b1", title: "Bài mẫu", topic: "dom", level: "intro" }]
      };
    }
    if (version >= 2) {
      data.stores.lessons.indexes.byLevel = { keyPath: "level", unique: false };
    }
    return data;
  }
  const CASES = Object.freeze({
    fresh1: { initial: 0, target: 1 },
    fresh2: { initial: 0, target: 2 },
    upgrade: { initial: 1, target: 2 },
    same: { initial: 2, target: 2 },
    lower: { initial: 2, target: 1 },
    blocked: { initial: 1, target: 2, blocked: true },
    migration: { initial: 1, target: 2, migrationError: true },
    commit: { initial: 1, target: 2, commitError: true }
  });
  function createWorld(caseName) {
    if (!Object.hasOwn(CASES, caseName)) throw new TypeError("Ca không có trong lab");
    const config = { ...CASES[caseName] };
    let stored = seed(config.initial);
    let used = false;
    let waiting = false;
    let continueOpen = null;
    let ticks = 0;
    const tasks = [];
    const log = [];
    const metrics = { calls: 0, upgrades: 0, commits: 0, errors: 0, closes: 0 };
    const schedule = task => {
      if (tasks.length >= 4) throw new Error("Vượt lịch hữu hạn của lab");
      tasks.push(task);
    };
    const names = object => ({ contains: name => Object.hasOwn(object, name) });
    let lastConnection = null;
    function connection(draft, transactionState) {
      let closed = false;
      const guard = () => {
        if (!transactionState.active || transactionState.aborted) {
          throw problem("TransactionInactiveError", "Không ở bước nâng đang hoạt động");
        }
      };
      function storeHandle(name) {
        guard();
        if (!Object.hasOwn(draft.stores, name)) {
          throw problem("NotFoundError", "Thiếu store bắt buộc");
        }
        const store = draft.stores[name];
        return {
          createIndex(indexName, keyPath, options = {}) {
            guard();
            if (Object.hasOwn(store.indexes, indexName)) {
              throw problem("ConstraintError", "Tên index đã tồn tại");
            }
            store.indexes[indexName] = { keyPath, unique: options.unique === true };
            log.push("draft:index:" + indexName);
          }
        };
      }
      const db = {
        name: NAME,
        get version() { return draft.version; },
        get objectStoreNames() { return names(draft.stores); },
        get closed() { return closed; },
        close() {
          if (closed) return;
          closed = true;
          metrics.closes++;
          log.push("connection:close");
        },
        createObjectStore(name, options) {
          guard();
          if (Object.hasOwn(draft.stores, name)) {
            throw problem("ConstraintError", "Tên store đã tồn tại");
          }
          draft.stores[name] = { keyPath: options.keyPath, indexes: {}, rows: [] };
          log.push("draft:store:" + name);
          return storeHandle(name);
        },
        onversionchange: null
      };
      return { db, storeHandle };
    }
    const factory = {
      open(name, target) {
        metrics.calls++;
        if (used) throw new Error("Mỗi world chỉ nhận một lần mở");
        if (name !== NAME || ![1, 2].includes(target)) {
          throw new TypeError("Lab chỉ nhận tên cố định và phiên bản 1 hoặc 2");
        }
        used = true;
        const request = {
          result: undefined, transaction: null, error: null,
          onupgradeneeded: null, onblocked: null, onsuccess: null, onerror: null
        };
        function fail(error) {
          request.transaction = null;
          request.result = undefined;
          request.error = error;
          metrics.errors++;
          log.push("request:error:" + error.name);
          if (request.onerror) request.onerror({ target: request });
        }
        function succeed(db) {
          lastConnection = db;
          request.result = db;
          log.push("request:success");
          if (request.onsuccess) request.onsuccess({ target: request });
        }
        function begin() {
          const old = stored.version;
          if (target === old) {
            const wrapper = connection(copy(stored), { active: false, aborted: false });
            schedule(() => succeed(wrapper.db));
            return;
          }
          const draft = copy(stored);
          draft.version = target;
          const state = { active: true, aborted: false };
          const wrapper = connection(draft, state);
          const tx = {
            mode: "versionchange",
            objectStore: wrapper.storeHandle,
            abort() {
              if (!state.active) throw problem("InvalidStateError", "Bước nâng đã kết thúc");
              state.aborted = true;
            }
          };
          request.result = wrapper.db;
          request.transaction = tx;
          metrics.upgrades++;
          log.push("request:upgradeneeded:" + old + "->" + target);
          try {
            if (request.onupgradeneeded) {
              request.onupgradeneeded({ target: request, oldVersion: old, newVersion: target });
            }
          } catch (error) {
            state.aborted = true;
            log.push("handler:throw:" + error.name);
          }
          state.active = false;
          schedule(() => {
            if (state.aborted) {
              fail(problem("AbortError", "Giao dịch nâng đã abort"));
              return;
            }
            if (config.commitError) {
              fail(problem("UnknownError", "Lỗi commit cố định của fixture"));
              return;
            }
            stored = copy(draft);
            metrics.commits++;
            log.push("transaction:complete");
            request.transaction = null;
            schedule(() => succeed(wrapper.db));
          });
        }
        schedule(() => {
          log.push("request:decide");
          if (target < stored.version) {
            fail(problem("VersionError", "Yêu cầu phiên bản thấp hơn snapshot"));
          } else if (target > stored.version && config.blocked) {
            waiting = true;
            continueOpen = begin;
            log.push("old-connection:versionchange");
            log.push("request:blocked");
            if (request.onblocked) {
              request.onblocked({
                target: request, oldVersion: stored.version, newVersion: target
              });
            }
          } else {
            begin();
          }
        });
        return request;
      }
    };
    return {
      factory, config, log,
      step() {
        if (!tasks.length) return false;
        if (++ticks > 12) throw new Error("Vượt số bước của fixture");
        tasks.shift()();
        return true;
      },
      release() {
        if (!waiting) return false;
        waiting = false;
        log.push("old-connection:closed-by-learner");
        const resume = continueOpen;
        continueOpen = null;
        schedule(resume);
        return true;
      },
      versionchange() {
        if (!lastConnection || lastConnection.closed || !lastConnection.onversionchange) return false;
        lastConnection.onversionchange({ oldVersion: stored.version, newVersion: 3 });
        return true;
      },
      snapshot() {
        return {
          stored: copy(stored), waiting, queued: tasks.length,
          metrics: { ...metrics }, log: [...log]
        };
      }
    };
  }
  function migrate(db, tx, oldVersion, targetVersion, forceError = false) {
    if (oldVersion < 1 && targetVersion >= 1) {
      const store = db.createObjectStore("lessons", { keyPath: "id" });
      store.createIndex("byTopic", "topic", { unique: false });
    }
    if (oldVersion < 2 && targetVersion >= 2) {
      tx.objectStore("lessons").createIndex("byLevel", "level", { unique: false });
    }
    if (forceError) throw new Error("Migration dừng tại cổng kiểm tra mẫu");
  }
  function openOwned(factory, target, upgrade, notify = () => {}) {
    let state = "pending";
    let disposed = false;
    let owned = null;
    let originalError = null;
    let abortError = null;
    let resolveDone;
    const done = new Promise(resolve => { resolveDone = resolve; });
    function finish(value) {
      if (state !== "pending") return;
      state = value.kind;
      resolveDone(value);
    }
    let request;
    try {
      request = factory.open(NAME, target);
    } catch (error) {
      finish({ kind: "error", name: error.name, message: error.message, platformName: null });
      return { done, status: () => state, dispose() { disposed = true; } };
    }
    request.onblocked = event => {
      if (!disposed) notify({ kind: "blocked", old: event.oldVersion, target: event.newVersion });
    };
    request.onupgradeneeded = event => {
      try {
        const returned = upgrade(
          request.result, request.transaction, event.oldVersion, event.newVersion
        );
        if (returned && typeof returned.then === "function") {
          Promise.resolve(returned).catch(() => {});
          throw new TypeError("Hợp đồng lab yêu cầu migration đồng bộ");
        }
      } catch (error) {
        originalError = error;
        try { request.transaction.abort(); }
        catch (failure) { abortError = failure; }
      }
    };
    request.onerror = () => {
      const error = originalError || request.error || new Error("Không có chẩn đoán");
      finish({
        kind: "error", name: error.name, message: error.message,
        platformName: request.error ? request.error.name : null,
        abortName: abortError ? abortError.name : null
      });
    };
    request.onsuccess = () => {
      const db = request.result;
      db.onversionchange = () => {
        db.close();
        if (!disposed) notify({ kind: "closed-for-upgrade" });
      };
      if (disposed) {
        db.close();
        return;
      }
      owned = db;
      finish({ kind: "open", db });
    };
    return {
      done,
      status: () => state,
      dispose() {
        if (disposed) return;
        disposed = true;
        if (owned) {
          owned.close();
          owned = null;
        }
        finish({ kind: "ignored" });
      }
    };
  }
  function startCase(caseName, notify) {
    const world = createWorld(caseName);
    const handle = openOwned(
      world.factory, world.config.target,
      (db, tx, old, target) => migrate(db, tx, old, target, world.config.migrationError),
      notify
    );
    return { world, handle };
  }
  function drain(world) {
    for (let i = 0; i < 12; i++) {
      if (!world.step()) return;
    }
    throw new Error("Không kết thúc trong lịch lab");
  }
  async function runPublished() {
    let count = 0;
    function check(value, label) {
      if (!value) throw new Error("FAIL: " + label);
      count++;
    }
    for (const key of Object.keys(CASES)) {
      const events = [];
      const { world, handle } = startCase(key, event => events.push(event.kind));
      const cfg = world.config;
      const before = world.snapshot().stored;
      check(before.version === cfg.initial, key + ": ban đầu");
      check(handle.status() === "pending", key + ": chưa có kết quả đồng bộ");
      drain(world);
      if (cfg.blocked) {
        check(handle.status() === "pending", "blocked không chốt");
        check(events.join() === "blocked", "có cảnh báo blocked");
        check(world.snapshot().stored.version === 1, "chờ không đổi snapshot");
        check(world.release(), "nhường lần đầu");
        check(!world.release(), "không nhường lần hai");
        drain(world);
      }
      const result = await handle.done;
      const expectedError = key === "lower" || key === "migration" || key === "commit";
      check(result.kind === (expectedError ? "error" : "open"), key + ": outcome");
      const after = world.snapshot();
      check(after.queued === 0, key + ": hết lịch");
      check(after.stored.version === (expectedError ? cfg.initial : cfg.target), key + ": mốc");
      if (expectedError) {
        check(JSON.stringify(after.stored) === JSON.stringify(before), key + ": giữ bản cũ");
      } else {
        const store = after.stored.stores.lessons;
        check(store.keyPath === "id", key + ": khóa");
        check(store.indexes.byTopic.keyPath === "topic", key + ": index chủ đề");
        check(Object.hasOwn(store.indexes, "byLevel") === (cfg.target === 2), key + ": index mốc2");
        check(store.rows.length === (cfg.initial === 0 ? 0 : 1), key + ": bảo toàn hàng");
      }
      handle.dispose();
      handle.dispose();
      check(world.snapshot().metrics.closes === (expectedError ? 0 : 1), key + ": đóng một lần");
    }
    const late = startCase("upgrade");
    late.handle.dispose();
    check((await late.handle.done).kind === "ignored", "bỏ quyền không chờ");
    drain(late.world);
    check(late.world.snapshot().stored.version === 2, "bỏ kết quả không rollback");
    check(late.world.snapshot().metrics.closes === 1, "đóng kết nối muộn");
    const version = startCase("same");
    drain(version.world);
    await version.handle.done;
    check(version.world.versionchange(), "phát versionchange giả");
    check(version.world.snapshot().metrics.closes === 1, "nhường kết nối đang mở");
    version.handle.dispose();
    check(version.world.snapshot().metrics.closes === 1, "dispose sau nhường idempotent");
    return { assertions: count, cases: Object.keys(CASES).length, result: "PASS" };
  }
  function mount(doc) {
    const el = id => doc.getElementById(id);
    const mode = el("case"), output = el("output"), status = el("status");
    const start = el("start"), step = el("step"), release = el("release"), dispose = el("dispose");
    let current = null;
    let generation = 0;
    let label = "Chưa bắt đầu.";
    const render = () => {
      status.textContent = label;
      const snapshot = current ? current.world.snapshot() : null;
      output.textContent = snapshot ? JSON.stringify(snapshot, null, 2) : "";
      step.disabled = !snapshot || snapshot.queued === 0;
      release.disabled = !snapshot || !snapshot.waiting;
      dispose.disabled = !current || current.disposed;
    };
    const onStart = () => {
      if (current) current.handle.dispose();
      const token = ++generation;
      const active = startCase(mode.value, event => {
        if (token !== generation) return;
        if (event.kind === "blocked") label = "Đang chờ kết nối cũ giả nhường quyền.";
        if (event.kind === "closed-for-upgrade") label = "Đã đóng để nhường lần nâng sau.";
        render();
      });
      current = { ...active, disposed: false };
      label = "Đang mở mô phỏng; chưa được công bố thành công.";
      render();
      active.handle.done.then(result => {
        if (token !== generation) return;
        if (result.kind === "open") label = "Mở thành công trong model RAM.";
        if (result.kind === "ignored") label = "View đã bỏ quyền; request vẫn có thể tiến tiếp.";
        if (result.kind === "error") label = "Không mở được: " + result.name + ": " + result.message;
        render();
      });
    };
    const onStep = () => { if (current) current.world.step(); render(); };
    const onRelease = () => { if (current) current.world.release(); render(); };
    const onDispose = () => {
      if (!current) return;
      current.disposed = true;
      current.handle.dispose();
      label = "Đã bỏ quyền nhận; tiếp tục bước để xem cleanup muộn.";
      render();
    };
    start.addEventListener("click", onStart);
    step.addEventListener("click", onStep);
    release.addEventListener("click", onRelease);
    dispose.addEventListener("click", onDispose);
    render();
    return () => {
      generation++;
      if (current) current.handle.dispose();
      current = null;
      start.removeEventListener("click", onStart);
      step.removeEventListener("click", onStep);
      release.removeEventListener("click", onRelease);
      dispose.removeEventListener("click", onDispose);
    };
  }
  return { CASES, createWorld, migrate, openOwned, startCase, drain, runPublished, mount };
})();
</script>
<script>
"use strict";
const required = ["Promise"];
if (required.some(name => typeof globalThis[name] !== "function") ||
    typeof Object.hasOwn !== "function") {
  document.getElementById("status").textContent = "Môi trường thiếu API JavaScript cho lab.";
  for (const id of ["start", "step", "release", "dispose"]) {
    document.getElementById(id).disabled = true;
  }
} else {
  upgradeLesson.mount(document);
}
</script>
</html>
```

### 4.4. Đi một vòng có chủ đích

Chọn `upgrade` và bắt đầu:

1. Snapshot hiển thị mốc 1, một hàng, một index.
2. Bước đầu quyết định và gọi handler nâng. Log có `draft:index:byLevel`, nhưng snapshot công bố vẫn ở mốc 1.
3. Bước kế commit bản nháp. Snapshot lên mốc 2; nhãn giao diện vẫn chưa báo mở thành công.
4. Bước tiếp phát thành công của request. Promise adapter có thể cập nhật nhãn sau microtask.
5. Bỏ quyền nhận đóng kết nối. Bấm lại không tăng số lần đóng.

Đừng đếm số lần bấm làm tiêu chuẩn cho trình duyệt thật. Trong model, một callback quyết định có thể gộp vài thao tác nội bộ để dễ quan sát. Trong native, thời gian, các task được xếp và sự phối hợp connection do triển khai nền tảng điều khiển.

Với ca `same`, không có log `request:upgradeneeded` và số `upgrades` là 0. Với `fresh2`, cả `draft:store:lessons`, `draft:index:byTopic` và `draft:index:byLevel` xuất hiện trước commit. Đó là hai phép kiểm tra khác nhau: không nâng thừa và không bỏ sót đường tạo mới.

## 5. Đọc sâu adapter mở database

### 5.1. Vì sao không resolve trong onupgradeneeded?

Handler nâng là nơi chuẩn bị thay đổi, không phải nơi giao tài nguyên dùng được cho view. Trong ca `commit`, handler hoàn thành bình thường và bản nháp có đủ hai index. Bước sau cố ý thất bại.

Nếu adapter trả thành công ngay ở handler nâng, view đã nhìn thấy một lời hứa không còn khớp kết quả cuối. Chỉ đổi một dòng “resolve tại upgrade” là đủ khiến model không giữ bất biến này; không cần tạo lỗi đĩa thật để thấy vấn đề thiết kế.

Một phép thử tối thiểu quan sát cả hai lớp:

```js
async function observeCommitBoundary() {
  const { world, handle } = upgradeLesson.startCase("upgrade");
  world.step(); // Chạy handler nâng trên bản nháp.
  console.assert(world.snapshot().stored.version === 1);
  console.assert(handle.status() === "pending");
  world.step(); // Commit của model, chưa phát request success.
  console.assert(world.snapshot().stored.version === 2);
  console.assert(handle.status() === "pending");
  world.step();
  const result = await handle.done;
  console.assert(result.kind === "open");
  handle.dispose();
}
```

Ở đây `transaction:complete` là nhãn riêng do fixture ghi, không phải một đối tượng `IDBTransaction` native đang dispatch sự kiện. Model không mô phỏng từng detail của bubbling hay cờ hủy sự kiện. Ta dùng nó để phân biệt điểm đổi snapshot và điểm giao connection.

### 5.2. Vì sao giữ lỗi gốc và lỗi nền tảng riêng?

Ca `migration` tạo một lỗi nghiệp vụ của lab sau khi đã thêm index vào draft. Adapter giữ nó trong `originalError`, yêu cầu abort, sau đó chờ kết quả lỗi của request để chốt.

Outcome có thể chứa:

- `name` và `message` của lỗi giúp sửa migration.
- `platformName` mô tả kết cục của request.
- `abortName` nếu yêu cầu abort bản thân nó không còn thực hiện được.

Ba dữ kiện phục vụ ba câu hỏi khác nhau. Không thay lỗi gốc bằng một lỗi cleanup mà làm mất nguyên nhân đầu tiên. Cũng không che lỗi cleanup: nếu code đã đi ra ngoài vòng đời dự kiến, đó là bằng chứng cần xem.

Với native, exception và các sự kiện lỗi còn có quy tắc riêng. Adapter này không phải một wrapper bắt được mọi lỗi của mọi migration. Nó xử lý callback đồng bộ mà bài kiểm soát. Nếu callback tự khởi tạo công việc bất đồng bộ rồi bỏ quên, không có adapter nào tự biết toàn bộ công việc đó để chờ và rollback thay cho tác giả.

### 5.3. Vì sao chặn Promise trả về?

Migration trong bài có hợp đồng đồng bộ. Guard phát hiện thenable là hàng rào bắt một nhầm lẫn thường gặp khi đổi hàm thành `async`. Nó không biến Promise thành giao dịch, cũng không hủy được mã đã chạy.

```js
async function rejectAsyncContractInModel() {
  const world = upgradeLesson.createWorld("upgrade");
  const handle = upgradeLesson.openOwned(
    world.factory, 2,
    () => Promise.resolve("không phải công việc nâng của lab")
  );
  upgradeLesson.drain(world);
  const result = await handle.done;
  console.assert(result.kind === "error");
  console.assert(result.name === "TypeError");
  console.assert(world.snapshot().stored.version === 1);
}
```

Promise ở ví dụ chỉ resolve một chuỗi cố định, không chứa công việc bên ngoài. Không dùng đoạn này để thử các nguồn bất đồng bộ thật trong handler. Bài học là tránh thiết kế sai từ đầu, không tìm một khoảng thời gian mà giao dịch “có vẻ vẫn còn mở”.

### 5.4. Vì sao finish chỉ chốt từ pending?

Một lần mở có một kết quả adapter. `finish()` từ chối thay kết quả sau khi đã chốt. Khi view đã nhận `ignored`, success muộn chỉ đóng connection và không đổi nó thành `open`.

Điều đó không có nghĩa trạng thái công việc nền đã dừng. Trong ca bỏ kết quả, snapshot vẫn có thể đổi sang mốc 2. Bởi vậy, không dùng `handle.status()` làm nơi đọc phiên bản database. Đó là trạng thái của quyền nhận kết quả adapter, không phải trạng thái toàn bộ thế giới.

Sau khi đã mở, `dispose()` đóng connection nhưng không viết lại kết quả lịch sử `done` thành một outcome khác. Promise không phát nhiều bản cập nhật. View cần thông báo trạng thái sau mở qua kênh riêng; demo dùng `notify` cho lần nhường `versionchange`.

## 6. Đang bị chặn không phải đang hỏng

Trong ca `blocked`, bước quyết định phát cảnh báo rồi tạm hết lịch. `handle.done` vẫn chờ. Snapshot vẫn nguyên. Nút nhường kết nối cũ giả tạo cơ hội tiếp tục.

Bài chọn không có timeout tự đóng kết quả và không có vòng retry tự động. Đó là lựa chọn để người học nhìn rõ cơ chế chờ:

- Một cảnh báo không tự trở thành lỗi chỉ vì nó chưa có kết quả ngay.
- Chạy lại mở liên tục không làm kết nối cũ của một bên khác biến mất.
- Xóa database để “sửa blocked” không phải hành vi được bài này cho phép.
- Chỉ người sở hữu kết nối cũ có trách nhiệm ngừng tạo công việc mới và đóng nó theo hợp đồng của ứng dụng.

Với API thật, xem [thuật toán mở kết nối](https://w3c.github.io/IndexedDB/#opening-a-database-connection) và [đóng kết nối](https://w3c.github.io/IndexedDB/#closing-connection). Nhãn chờ của sản phẩm nên giúp người dùng nhận ra cần kết thúc phiên giao diện cũ, không hứa rằng mọi tab hay thiết bị đều có thể bị điều khiển từ trang hiện tại.

### 6.1. onversionchange đặt ở nơi sở hữu connection

Demo gắn handler ngay khi nhận success, trước khi giao connection cho view. Nó đóng connection và báo nhãn “đã nhường”.

Đây là một chính sách tối giản cho lab không có giao dịch dữ liệu đang chạy. Trong sản phẩm có bản nháp UI và công việc ghi, việc “ngừng nhận việc mới” cần được thiết kế cùng lớp dữ liệu. Gọi `close()` không có nghĩa hủy mọi thao tác đang thực hiện hay xóa nội dung chưa lưu khỏi màn hình.

Bài không cài đặt một giao thức phối hợp tab. Hãy phân biệt:

- Kết nối của view hiện tại.
- Thông báo về một lần nâng khác.
- Nội dung RAM người dùng đang chỉnh.
- Giao dịch đã bắt đầu.
- Quyết định khởi tạo thêm giao dịch.

Một nhãn “đang tải” chung cho cả năm thứ khiến người dùng khó biết liệu có thể tiếp tục chỉnh hay phải tải lại. Trước khi thêm mã phối hợp, viết rõ trạng thái nào còn cho phép thao tác nào.

### 6.2. Không giả hủy IDBOpenDBRequest bằng một tên hàm

Native open request không có một `abort()` tổng quát giống controller mạng. Demo đặt tên `dispose` vì nó bỏ quyền nhận, không đặt tên `cancelOpen`.

Nếu đang ở giao dịch nâng, ứng dụng có thể có lý do abort chính giao dịch đó. Đây là một hành vi khác với việc ngừng quan tâm đến kết quả mở. Lab cố ý không gắn hai ý định làm một:

- Ca `migration` abort vì một bước nâng không đạt hợp đồng.
- Nút Bỏ quyền nhận chỉ xử lý sở hữu của view.
- Một commit đã xảy ra không bị rút lại bởi việc view không còn tồn tại.

Một UI cẩn thận sẽ không viết “Đã hoàn tác database” chỉ vì người dùng bấm quay lại. Nó có thể viết “Màn hình không còn sử dụng kết nối này” khi đó là điều đã thực sự làm.

## 7. Ma trận quan sát và phép kiểm thử công bố

Mỗi ca khởi tạo world mới. Không cộng bản ghi hay trạng thái giữa các ca.

| Ca | Kết quả adapter | Phiên bản cuối | Tín hiệu chính |
| --- | --- | --- | --- |
| fresh1 | open | 1 | Có byTopic, chưa có byLevel |
| fresh2 | open | 2 | Hai bước cộng thêm cùng lần nâng |
| upgrade | open | 2 | Hàng mẫu vẫn một, thêm byLevel |
| same | open | 2 | Số upgrades bằng 0 |
| lower | error | 2 | platformName là VersionError |
| blocked | pending rồi open | 1 trong lúc chờ, rồi 2 | Cảnh báo không settle done |
| migration | error | 1 | Giữ lỗi migration và kết cục abort |
| commit | error | 1 | Không giao connection từ draft |

Chạy bộ kiểm tra từ chính core trong trang riêng:

```js
upgradeLesson.runPublished().then(
  result => console.log(result),
  error => console.error(error)
);
```

Không chạy đoạn kiểm tra trên trang đang có dữ liệu quan trọng. Dù core của bài không gọi kho thật, thói quen đưa ví dụ vào một môi trường học tập riêng giúp tránh nhầm phiên bản mã khi tự sửa.

Bộ kiểm tra không dùng thời gian chờ may rủi. `drain()` chỉ lấy tối đa một số bước nhỏ từ world. Nếu lịch không kết thúc như hợp đồng, nó báo lỗi thay vì chờ vô hạn.

### 7.1. Hai kiểu pass rất khác nhau

**Pass logic của bài** có thể chứng minh:

- Outcome chốt đúng nhánh cho fixture đã xác định.
- Snapshot không bị thay bởi draft bị abort.
- Đường tạo mới chạy đủ hai bước.
- Kết nối muộn bị đóng.
- Giao diện cũ không nhận kết quả của một lần bắt đầu mới.

**Pass nền tảng** còn cần những môi trường và phép thử khác:

- Mở/đóng IndexedDB thật và kiểm tra sự kiện native.
- Phối hợp nhiều browsing context thực.
- Chu kỳ giao dịch và task/microtask thực.
- Lỗi quota, I/O, cài đặt quyền riêng tư và thu hồi dữ liệu.
- Giao diện, bàn phím, công cụ hỗ trợ và trình bày trong trình duyệt.

Bài chỉ tuyên bố lớp thứ nhất khi chạy kiểm thử Node và DOM shim. Chạy đúng model không chứng minh một bản polyfill, trình duyệt hay driver lưu trữ nào tuân thủ tiêu chuẩn.

### 7.2. Bằng chứng khi soạn bài

Mã đã được kiểm tra bằng **Node v24.24.0** trên fixture đã lưu trong nội dung bài:

- Bộ công bố: **82 assertions**, tám ca chính và các nhánh sở hữu bổ sung, PASS.
- Kiểm tra logic độc lập: **80 assertions**, gồm các cổng phiên bản, biên commit, lỗi đồng bộ, lỗi migration, bỏ quyền ở bốn thời điểm và snapshot tách biệt, PASS.
- DOM/event shim: **24 assertions** cho nút, nhãn, blocked, lỗi, kết quả cũ và gỡ listener, PASS.
- Chín khối JavaScript riêng cùng hai script trong HTML được kiểm cú pháp; năm lời giải và hai thí nghiệm bổ sung chạy PASS.
- Bẫy đọc API kho native và primitive mạng ghi nhận **0 lần truy cập**.

Kết quả này thuộc bản mã và dữ liệu hữu hạn của bài. Chưa kiểm thử trình duyệt thật, IndexedDB native, tab thật, quota, I/O, CSS rendering, bàn phím hoặc công cụ hỗ trợ. Cấu trúc HTML có nhãn và vùng thông báo không tự chứng minh trải nghiệm tiếp cận đã đạt.

### 7.3. Dữ liệu sao chép có mục đích hẹp

Hàm `copy` dùng JSON vì fixture chỉ có object, array, chuỗi, boolean và số nhỏ. Nó không mô phỏng thuật toán structured clone của IndexedDB. Không mở rộng từ đây thành kết luận Date, Map, Blob hay object có getter sẽ đi qua cùng cách sao chép.

Những chỗ giống tên API cũng có giới hạn: `objectStoreNames` chỉ có phương thức `contains` mà bài cần; lỗi là `Error` gắn tên chứ không phải `DOMException`; cờ active chỉ cho thao tác schema trong callback của model. Nó không tái hiện đầy đủ active/inactive/committing, khả năng gọi abort ở các trạng thái native, getter result/error, bubbling hay tính chất của các đối tượng IDB. Không dùng factory này làm polyfill hoặc kiểm tương thích.

Nếu thay dữ liệu bài, kiểm lại hợp đồng trước. Một test “giữ bản cũ” dùng JSON chỉ có nghĩa với những kiểu mà fixture đã lựa chọn. Nó không phải bộ so sánh tổng quát cho dữ liệu IndexedDB.

### 7.4. Lỗi commit không đo độ bền

`commitError` phát một lỗi cố định trước khi snapshot công bố đổi. Nó cho ta kiểm tra phản ứng của controller. Nó không giả lập:

- Cache của hệ điều hành.
- Chính sách flush.
- Mất điện.
- Quota thực.
- Kết quả đồng bộ thiết bị.
- Khôi phục dữ liệu sau khi người dùng xóa.

Một kết nối mở thành công cũng không phải bản sao lưu. Khi bài tập dùng “bảo toàn”, phạm vi là trạng thái fixture trước/sau một nhánh, không phải cam kết dữ liệu sống mãi.

### 7.5. Kiểm chứng độc lập ở vòng rà soát

Vòng rà soát chạy lại mã trích từ chính Markdown bằng **Node v24.24.0**, không thay factory RAM bằng IndexedDB thật:

- Bộ công bố **82 assertions** chạy lại PASS.
- **130 assertions độc lập** PASS: tám kết quả chính, snapshot trước/sau commit, bảo toàn hàng, bỏ quyền tại bốn mốc, blocked sau khi bỏ quyền, kết nối muộn, versionchange, thenable sai hợp đồng, lỗi mở đồng bộ và giữ riêng lỗi abort.
- **30 assertions DOM/event shim** PASS: nhãn chờ/mở/lỗi, nút nhường, draft chưa công bố, đóng muộn, kết quả cũ không ghi lên lượt mới, gỡ listener và cổng thiếu API.
- **11 đơn vị JavaScript/script** kiểm cú pháp PASS; cả **năm lời giải và hai thí nghiệm** thực thi PASS. Bẫy IndexedDB, Web Storage và primitive mạng ghi nhận **0 lần truy cập**.

Các phép kiểm này bổ sung bằng chứng cho adapter và fixture đã lưu, không xác nhận lịch sự kiện native, việc đóng kết nối có giao dịch đang chạy, quota hay độ bền dữ liệu. Đối chiếu đặc tả W3C xác nhận riêng thứ tự chờ kết nối cũ, nâng phiên bản, hoàn tất yêu cầu mở và phạm vi hoàn tác; đó không phải một phép chạy trình duyệt. CSS, bàn phím và công cụ hỗ trợ vẫn chưa được thử.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa trong hợp đồng bài |
| --- | --- | --- |
| Gọi phương thức database trên kết quả open | Nhầm request với connection | Đặt tên request; chỉ giao db ở success |
| Tạo mới lên 2 nhưng thiếu byLevel | Dùng else-if nên chỉ chạy bước đầu | Chạy độc lập mọi mốc còn thiếu |
| Báo mở thành công trước ca commit lỗi | Resolve ngay trong upgradeneeded | Chờ kết quả cuối của open request |
| Mở cùng mốc lại tạo index trùng | Gọi migration ngoài đường nâng | Để đường mở quyết định có cần nâng |
| Chờ vô hạn nhưng nhãn ghi lỗi | Đồng nhất blocked với error | Dùng trạng thái chờ và hành động nhường rõ |
| Đổi màn hình rồi tăng số connection | Không xử lý success đến muộn | Giữ handler đủ lâu để đóng tài nguyên muộn |
| Nút quay lại hứa hoàn tác schema | Nhầm bỏ quyền nhận với rollback | Mô tả đúng ý định; kiểm snapshot sau commit |
| Chỉ giữ AbortError, không biết sửa đâu | Lỗi migration bị chẩn đoán cuối che | Giữ nguyên nhân đầu và kết cục request riêng |
| Dùng transaction nâng sau mở | Không theo vòng đời tài nguyên | Không giữ tx cho công việc tương lai |
| Mỗi lượt tải lại tăng schema | Dùng thời gian/chạy đếm làm version | Dùng mốc ổn định theo thay đổi schema |
| Thử lỗi bằng cách làm đầy kho | Nhầm tạo fault với kiểm phản ứng | Tiêm nhánh lỗi cố định trong fixture |
| Coi RAM fixture là IndexedDB native | Mô hình bị diễn giải quá bằng chứng | Ghi rõ giới hạn cạnh mỗi kết luận kiểm thử |

Khi một test thất bại, sửa theo điều nó quan sát. Nếu thử nghiệm chỉ báo số index sai, hãy xem đường migration và key path. Không kết luận ngay “trình duyệt có bug” khi còn đang chạy object RAM do chính bài định nghĩa.

## Bài thực hành

Mỗi bài dưới đây độc lập và chỉ dùng fixture nhỏ. Làm phần đề trước, rồi mở lời giải. Không thay factory bằng kho native, không thêm mạng hoặc tệp thật.

### Bài 1. Phân biệt draft, commit và open

**Đề:** dùng ca `upgrade`, lấy snapshot sau từng bước và ghi ba cặp `stored.version / handle.status()`. Chứng minh có một thời điểm schema đã commit nhưng adapter vẫn chưa báo open.

**Điều kiện đạt:** không dùng timer; đóng connection sau khi quan sát kết quả; giải thích vì sao label chưa đổi ngay sau lần bấm success không đủ để kết luận request hỏng.

<details>
<summary>Mở lời giải Bài 1</summary>

```js
async function exercise1() {
  const { world, handle } = upgradeLesson.startCase("upgrade");
  const observed = [];
  for (let i = 0; i < 3; i++) {
    world.step();
    observed.push([world.snapshot().stored.version, handle.status()]);
  }
  if (JSON.stringify(observed) !== JSON.stringify([
    [1, "pending"], [2, "pending"], [2, "open"]
  ])) throw new Error("Sai biên quan sát");
  if ((await handle.done).kind !== "open") throw new Error("Thiếu kết quả cuối");
  handle.dispose();
  return observed;
}
```

`handle.status()` đổi ngay trong callback success của model. Phần `done.then` cập nhật view được chạy theo Promise, nên phép đo nhãn DOM cần chờ callback tương ứng. Không lấy độ trễ hiển thị làm bằng chứng về commit.

</details>

### Bài 2. Bắt lỗi bỏ sót đường tạo mới

**Đề:** viết test cho `fresh1`, `fresh2` và `upgrade`. Kiểm cả tên và key path của index `byLevel`, đồng thời không yêu cầu ca `fresh1` có index này.

**Điều kiện đạt:** world mới cho mỗi ca; giữ số hàng ban đầu tương ứng; không chỉ đếm “có success”.

<details>
<summary>Mở lời giải Bài 2</summary>

```js
async function exercise2() {
  const answers = [];
  for (const key of ["fresh1", "fresh2", "upgrade"]) {
    const { world, handle } = upgradeLesson.startCase(key);
    upgradeLesson.drain(world);
    const result = await handle.done;
    if (result.kind !== "open") throw new Error("Không mở được ca " + key);
    const s = world.snapshot().stored.stores.lessons;
    const expected = key !== "fresh1";
    if (Object.hasOwn(s.indexes, "byLevel") !== expected) throw new Error("Sai tập index");
    if (expected && s.indexes.byLevel.keyPath !== "level") throw new Error("Sai key path");
    if (s.indexes.byTopic.keyPath !== "topic") throw new Error("Mất index cũ");
    if (s.rows.length !== (key === "upgrade" ? 1 : 0)) throw new Error("Sai số hàng");
    answers.push([key, Object.keys(s.indexes)]);
    handle.dispose();
  }
  return answers;
}
```

Test này sẽ bắt một sửa đổi dùng `else if` giữa hai bước trong `migrate`: ca tạo mới lên 2 chỉ chạy bước tạo store, dù ca nâng từ 1 lên 2 có thể vẫn qua.

</details>

### Bài 3. Không che lỗi migration

**Đề:** đối chiếu ca `migration` với `commit`. Chứng minh cả hai giữ snapshot cũ nhưng nguyên nhân chẩn đoán không giống nhau.

**Điều kiện đạt:** so cả cấu trúc trước/sau; không chỉ so version; không gọi cleanup bằng cách xóa world.

<details>
<summary>Mở lời giải Bài 3</summary>

```js
async function exercise3() {
  const results = [];
  for (const key of ["migration", "commit"]) {
    const { world, handle } = upgradeLesson.startCase(key);
    const before = JSON.stringify(world.snapshot().stored);
    upgradeLesson.drain(world);
    const result = await handle.done;
    if (result.kind !== "error") throw new Error("Đáng ra phải lỗi");
    if (JSON.stringify(world.snapshot().stored) !== before) throw new Error("Mất bản cũ");
    if (key === "migration") {
      if (result.name !== "Error" || result.platformName !== "AbortError") {
        throw new Error("Mất nguyên nhân hoặc kết cục abort");
      }
    } else if (result.platformName !== "UnknownError") {
      throw new Error("Sai lỗi commit mô phỏng");
    }
    results.push({ key, name: result.name, platformName: result.platformName });
    handle.dispose();
  }
  return results;
}
```

Cùng một kết quả bảo toàn không đủ để chọn cùng thông điệp sửa lỗi. Một nhánh cần xem code migration; nhánh kia là fault đã được fixture lựa chọn.

</details>

### Bài 4. Bỏ quyền không hoàn tác

**Đề:** bắt đầu ca `upgrade`, bỏ quyền nhận trước bước đầu rồi cho world chạy hết. Viết ba assertion cho outcome, version cuối và số connection được đóng.

**Điều kiện đạt:** giải thích vì sao version cuối có thể là 2 mà UI vẫn phải giữ outcome `ignored`.

<details>
<summary>Mở lời giải Bài 4</summary>

```js
async function exercise4() {
  const { world, handle } = upgradeLesson.startCase("upgrade");
  handle.dispose();
  const result = await handle.done;
  if (result.kind !== "ignored") throw new Error("Không rút quyền nhận");
  upgradeLesson.drain(world);
  const snapshot = world.snapshot();
  if (snapshot.stored.version !== 2) throw new Error("Fixture vẫn phải tiến được");
  if (snapshot.metrics.closes !== 1) throw new Error("Rò kết nối muộn");
  if (handle.status() !== "ignored") throw new Error("Không được đổi kết quả cũ");
  return snapshot;
}
```

Schema thuộc vòng đời database; quyền nhận kết quả thuộc view. `ignored` không cam kết world không thay đổi. Giữ hai câu hỏi tách biệt giúp tránh viết một nút hủy với lời hứa vượt quyền thực sự.

</details>

### Bài 5. blocked không tự settle

**Đề:** quan sát ca `blocked` đến lúc hết lịch ban đầu. Không chờ `done` ở điểm đó. Sau khi kiểm trạng thái chờ, nhường kết nối giả rồi hoàn tất.

**Điều kiện đạt:** chỉ một cảnh báo blocked, snapshot lúc chờ nguyên mốc 1, không phát thêm lần mở và cuối cùng đóng connection đang dùng.

<details>
<summary>Mở lời giải Bài 5</summary>

```js
async function exercise5() {
  const notices = [];
  const { world, handle } = upgradeLesson.startCase(
    "blocked", event => notices.push(event.kind)
  );
  upgradeLesson.drain(world);
  if (handle.status() !== "pending") throw new Error("blocked không phải kết quả cuối");
  if (world.snapshot().stored.version !== 1) throw new Error("Đổi schema quá sớm");
  if (notices.join() !== "blocked") throw new Error("Sai cảnh báo");
  if (!world.release()) throw new Error("Không nhường được fixture");
  upgradeLesson.drain(world);
  if ((await handle.done).kind !== "open") throw new Error("Không tiếp tục được");
  if (world.snapshot().metrics.calls !== 1) throw new Error("Không cần mở lặp");
  handle.dispose();
  return notices;
}
```

Chờ một Promise chưa có điều kiện hoàn tất trước khi phát hành động nhường sẽ khiến chính test bị treo. Điều khiển thứ tự tác động và kiểm trạng thái trước, rồi mới chờ kết quả cuối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một callback `upgradeneeded` chạy hết chưa đủ để view báo mở thành công?
2. Vì sao đường tạo mới lên 2 phải chạy cả bước 1 và bước 2, trong khi mở lại mốc 2 không chạy bước nào?
3. Có thể dùng `request.transaction` như một giao dịch ghi bình thường sau open success không?
4. Vì sao không giải quyết blocked bằng vòng gọi open liên tục?
5. `dispose()` trong lab đã chứng minh điều gì, và không chứng minh điều gì về schema?
6. Kết quả kiểm thử model có xác nhận vòng đời IndexedDB native, quota và phối hợp tab thật không?

<details>
<summary>Mở đáp án và giải thích</summary>

1. Nó mới chuẩn bị thay đổi. Ca commit lỗi cho thấy draft đúng hình dạng vẫn có thể không được công bố. Adapter chờ kết quả cuối của yêu cầu mở.
2. Người dùng có thể chưa từng đi qua mốc trung gian. Các bước cộng thêm áp dụng theo mốc cũ; cùng phiên bản không có đường nâng để chạy lại chúng.
3. Không. Đó là tài nguyên của lần nâng và có vòng đời riêng. Công việc dữ liệu sau mở cần một giao dịch phù hợp mới, không tái sử dụng tx đã xong.
4. Sự chờ nằm ở quyền sở hữu kết nối cũ. Thêm yêu cầu mở không tự buộc chủ khác nhường, còn làm trạng thái khó hiểu hơn.
5. Nó chứng minh view rút quyền nhận và connection đến muộn được đóng. Nó không phải phép hủy request tổng quát hay biên lai rollback schema.
6. Không. Nó kiểm hợp đồng code và fixture. Native task scheduling, sự kiện, I/O và trải nghiệm thực cần bằng chứng khác; không được đổi tên test Node thành browser test.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt request, connection và upgrade transaction trong tên biến và luồng điều khiển.
- [ ] Có mốc schema ổn định, không tăng phiên bản theo mỗi lần tải trang.
- [ ] Kiểm đường tạo mới thẳng lên mới nhất, đường nâng từng mốc và đường mở cùng mốc.
- [ ] Mỗi bước migration có bất biến đầu vào và đầu ra, không tự che sai lệch bằng tạo lại dữ liệu.
- [ ] Không báo thành công ở handler nâng trước kết quả cuối của request.
- [ ] Lỗi migration không bị chẩn đoán cleanup hoặc lỗi kết thúc che mất.
- [ ] blocked có nhãn chờ riêng và không gây vòng mở lại tự động.
- [ ] Connection có một nơi sở hữu, biết đóng khi nhường phiên bản hoặc view rời đi.
- [ ] Kết nối đến muộn sau khi bỏ quyền nhận vẫn được đóng.
- [ ] Nhãn hủy không hứa rollback những thay đổi đã commit.
- [ ] Fixture và test không chạm kho thật, dữ liệu riêng, mạng hay tạo áp lực dung lượng.
- [ ] Ghi rõ test RAM/Node/shim và những khả năng native còn chưa được kiểm chứng.

## 8. Tổng kết

Thiết kế mở database tốt không chỉ có đoạn tạo store. Nó có đường từ ý định dùng schema đến một connection được sở hữu rõ, có chỗ chờ, chỗ thất bại và chỗ hoàn tất không bị trộn lẫn.

Trong model của bài, bản nháp giúp nhìn thấy rollback, lịch bước giúp nhìn thấy chờ, còn `dispose` giúp nhìn thấy ranh giới giữa view và công việc mở. Khi chuyển sang một triển khai native, mang theo các bất biến đó và thay bằng chứng kiểm thử, không mang theo giả định rằng world RAM đã mô phỏng toàn bộ nền tảng.

## Tài liệu tham khảo

Các liên kết chính thức được đối chiếu ngày **17-12-2026**. Mã fixture, tên ca, lịch bước và chính sách adapter là thiết kế minh họa riêng. Bản nháp tiêu chuẩn có thể thay đổi; không dùng danh sách nguồn làm tuyên bố mọi trình duyệt đã được thử.

- [Indexed Database API 3.0: IDBFactory](https://w3c.github.io/IndexedDB/#idbfactory): đối chiếu kiểu kết quả và hợp đồng mở.
- [Indexed Database API 3.0: mở kết nối](https://w3c.github.io/IndexedDB/#opening-a-database-connection): đối chiếu phiên bản và các đường sự kiện.
- [Indexed Database API 3.0: upgrade transaction](https://w3c.github.io/IndexedDB/#upgrade-transaction): đối chiếu phạm vi thay đổi schema.
- [Indexed Database API 3.0: abort upgrade](https://w3c.github.io/IndexedDB/#abort-an-upgrade-transaction): đối chiếu bảo toàn khi nâng thất bại.
- [Indexed Database API 3.0: vòng đời transaction](https://w3c.github.io/IndexedDB/#transaction-lifecycle): phân biệt trạng thái giao dịch với Promise của ứng dụng.
- [ECMAScript: Promise objects](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise-objects): đọc cơ chế kết quả một lần của adapter, không thay cho hợp đồng IndexedDB.
