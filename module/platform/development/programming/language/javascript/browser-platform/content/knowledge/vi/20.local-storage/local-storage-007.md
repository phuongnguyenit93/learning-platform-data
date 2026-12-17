# Ước lượng dung lượng bằng StorageManager và xử lý vượt hạn mức

> **Trọng tâm bài học:** Dùng số đo để đưa lời khuyên, còn dùng kết quả thao tác để xác nhận việc lưu. **Nguyên tắc cốt lõi:** Không biến một phép ước lượng thành lời hứa cấp chỗ, không tự xóa dữ liệu để che lỗi và không lặp ghi để dò giới hạn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt một ảnh chụp ước lượng, kích thước payload và kết quả ghi đã được xác nhận.
2. Thiết kế lớp đọc `estimate()` có nhánh không hỗ trợ, thiếu dữ kiện, dữ kiện không dùng được và Promise thất bại.
3. Đặt giới hạn nhỏ cho dữ liệu đầu vào, phân loại lỗi ghi và giữ bản ghi cũ khi fixture từ chối ghi.
4. Hiển thị trạng thái chưa biết thay vì tự thay dữ kiện thiếu bằng số không hoặc chia cho không.
5. Thiết kế dọn dẹp theo bản xem trước, phạm vi sở hữu và xác nhận riêng của người dùng.
6. Viết kiểm thử hữu hạn cho tình huống số đo có vẻ tốt nhưng thao tác vẫn thất bại, không dùng dữ liệu thật hay làm đầy kho.

## 1. Một con số dễ tạo ra lời hứa sai

Một trang học tập cho phép chọn giao diện sáng hoặc tối. Tác vụ nhỏ đến mức ta dễ viết: đo dung lượng, thấy còn nhiều, bấm lưu rồi hiện “đã lưu”. Sai sót nằm ở bước cuối: nếu chương trình chưa quan sát kết quả ghi, phép đo không thay được bằng chứng ấy.

Trong bài, sản phẩm là một **phòng thí nghiệm dung lượng thuần RAM**. Nó có sẵn các tình huống, một bản ghi tùy chọn rất nhỏ và một mục minh họa có thể dọn. Không có tài liệu cá nhân, tải xuống, yêu cầu mạng, kho trình duyệt hoặc phép đo thiết bị. Các số byte dung lượng là dữ kiện được soạn sẵn. Mục tiêu là học cách ra quyết định đúng khi thông tin không đủ, không phải học cách thu thập thông tin máy người dùng.

Kịch bản quan trọng nhất chỉ có ba thao tác:

1. Chọn ca **Số đo đẹp, ghi bị từ chối**, rồi bấm đo.
2. Quan sát thông báo còn khoảng dung lượng mô phỏng khá lớn.
3. Bấm lưu một lần: fixture phát lỗi hạn mức; giao diện phải nói chưa lưu và giữ bản cũ.

Nếu ba bước ấy khiến UI tự dọn, tự lặp hoặc vẫn báo đã lưu, thiết kế chưa đạt mục tiêu. Người học không cần một tệp lớn để chứng minh lỗi này.

### 1.1. Phạm vi và điều kiện cần

Bạn cần biết Promise, `async`/`await`, object, `Map`, JSON và xử lý DOM căn bản. Demo cần JavaScript với `TextEncoder`. Toàn bộ dữ liệu nghiệp vụ nằm trong closure; tải lại trang sẽ tạo fixture mới. Không cắm adapter thật vào bản demo để mở rộng kết luận của các test.

Bài không đưa quy trình xin lưu trữ bền vững, kiểm tra trình duyệt cụ thể, benchmark hoặc cơ chế chọn nạn nhân khi thiếu chỗ. Đặc biệt, không có vòng lặp tăng dữ liệu đến khi lỗi, không ghi thử để tìm hạn mức, không suy ra dung lượng đĩa, không lưu số đo để nhận diện người dùng.

## 2. Hợp đồng của API và hợp đồng của ứng dụng

Theo [WHATWG Storage, phần API và usage/quota](https://storage.spec.whatwg.org/#api), `StorageManager.estimate()` trả Promise chứa các lượng byte ước lượng `usage` và `quota`; giao diện thuộc secure context. Đây không phải phép đặt trước chỗ lưu. `persist()` là thao tác khác, không phải cách biến một lần ghi thất bại thành thành công. Trong bài, không gọi các API này trên thiết bị.

Tài liệu API chính thức của [MDN về estimate()](https://developer.mozilla.org/en-US/docs/Web/API/StorageManager/estimate) lưu ý số trả về không chính xác tuyệt đối. Cách triển khai và chính sách lưu trữ khác nhau; không dùng một giá trị tổng hợp làm báo giá chính xác cho từng bản ghi hoặc từng hệ lưu trữ.

Phần còn lại của bài là **chính sách do ứng dụng mẫu tự chọn**. Bảng dưới không phải quy định bắt buộc của trình duyệt:

| Câu hỏi của ứng dụng | Dữ kiện trong fixture | Quyết định của bài |
| --- | --- | --- |
| Có hiển thị một tỷ lệ không? | Hai số hữu hạn, nguyên an toàn, không âm, usage không vượt quota | Hiển thị khi quota dương; nếu không thì nói chưa biết |
| Số đo nhỏ còn nghĩa gì? | Phần chênh dưới ngưỡng minh họa 128 byte | Cảnh báo, không tự xóa và không tự thử ghi |
| Có cho lưu tùy chọn không? | Người học chọn một trong hai enum | Cho một lần ghi nhỏ; kết quả ghi mới quyết định nhãn thành công |
| Được dọn gì? | Đúng một mục tùy chọn do fixture sở hữu | Xem trước, xác nhận, so lại phiên bản rồi mới bỏ mục đó |
| Sau khi dọn có ghi lại không? | Chưa có hành động lưu mới của người học | Không; kết thúc thao tác dọn rồi chờ |

### 2.1. Đừng gộp ba phép đo

Trong thiết kế mẫu, ta giữ riêng:

- **Kích thước payload**: số byte UTF-8 của chuỗi JSON vừa tạo.
- **Ảnh chụp dung lượng**: hai số cố định do manager mô phỏng trả về.
- **Kết quả ghi**: `ok` hoặc mã lỗi từ writer mô phỏng.

`TextEncoder` mã hóa chuỗi thành byte UTF-8 theo [WHATWG Encoding](https://encoding.spec.whatwg.org/#interface-textencoder). Bài chỉ dùng độ dài mảng byte ấy để giới hạn **payload của mình**. Nó không đo index, metadata, bản sao, cơ chế nén hay cách tính hạn mức của một kho thật. Vì vậy `payloadBytes` không được đổi tên thành `diskBytes`.

Ví dụ, chuỗi `"á"` có độ dài JavaScript bằng một code unit nhưng mã hóa UTF-8 dài hai byte. Dù đo payload đúng, vẫn không thể suy ra toàn bộ chi phí lưu. Quy tắc 200 byte trong demo là hàng rào cục bộ cho đầu vào, không phải công thức tính chỗ khả dụng.

### 2.2. Không biết khác với số không

`{}` không đồng nghĩa `{usage: 0, quota: 0}`. Giá trị chuỗi `"1024"` không phải số đã được xác minh. `quota: 0` không phải mẫu số thích hợp để tính tỷ lệ. Nếu phần đo không dùng được, ứng dụng có thể vẫn cho tính năng tùy chọn tiếp tục với thông báo trung thực; nó không cần bịa một số thay thế.

Trong code, `unknown` dành cho thành viên bị thiếu, `invalid` dành cho dữ kiện trái hợp đồng nhỏ của demo, `unsupported` dành cho provider không có phương thức, còn `failed` dành cho việc truy cập hoặc gọi provider thất bại. Những mã này là từ vựng nội bộ. Chúng không khẳng định đã tìm được nguyên nhân vật lý trên thiết bị.

## 3. Xử lý lỗi theo nơi xảy ra

### 3.1. Lỗi đo và lỗi lưu không thay thế nhau

Nếu đo thất bại, giao diện nói chưa lấy được số đo. Nếu lưu thất bại, giao diện nói chưa lưu. Không gộp mọi exception thành “hết dung lượng”. Theo [HTML Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface), `setItem()` có đường ném `QuotaExceededError` khi không thể đặt giá trị; không nên suy diễn riêng từ nhãn ấy ra số byte đĩa còn lại.

Demo phân loại một object lỗi bằng thuộc tính `name` trong một khối `try`. Không dựa vào nội dung `message`, không giả định mọi lỗi cùng realm, cũng không đòi object phải là `DOMException`. Đây là lựa chọn đơn giản để kiểm thử adapter, không phải bộ phân tích tất cả lỗi mọi kho.

[Web IDL định nghĩa QuotaExceededError](https://webidl.spec.whatwg.org/#quotaexceedederror) và các thông tin liên quan của lỗi nền tảng. Demo chỉ cần tên lỗi; không phụ thuộc vào việc một runtime có cung cấp thêm trường quota/requested hay không. Với IndexedDB, phải quan sát kết quả transaction thích hợp chứ không chỉ một request thành công; xem [vòng đời transaction trong IndexedDB](https://w3c.github.io/IndexedDB/#transaction-lifecycle). Bài không giả lập một transaction IndexedDB thật.

### 3.2. Giữ trải nghiệm mà không nói sai

Một lỗi lưu tùy chọn không nhất thiết làm cả trang ngừng hoạt động. Người học vẫn có thể chọn enum và đọc thông báo. Tuy nhiên, “đang dùng giao diện tối” và “đã lưu giao diện tối” là hai sự kiện khác nhau. Trong mô hình dưới đây, trường `savedRaw` chỉ thay sau khi writer hoàn tất thành công.

Ta cũng giữ nguyên bản cũ trong mọi lỗi ghi được cài sẵn. Đó là hợp đồng **của writer mock**: phát lỗi trước khi thay `Map`. Không lấy kết quả kiểm thử này để khẳng định mọi thao tác nhiều bước ở mọi hệ thống đều nguyên tử. Adapter thật phải định nghĩa điểm commit, cách quan sát abort và cách phục hồi riêng.

## 4. Thiết kế phòng thí nghiệm

Mỗi fixture có ba bản ghi rất nhỏ:

| Khóa giả định | Vai trò | Được phép dọn? |
| --- | --- | --- |
| `quota-lab:preferences` | Tùy chọn giao diện, phiên bản 1 | Không qua nút dọn |
| `quota-lab:optional` | Mục minh họa có thể tạo lại | Có, sau xem trước và xác nhận |
| `outside:record` | Đánh dấu phạm vi không thuộc tác vụ | Không bao giờ |

Khóa `outside:record` cũng là dữ liệu do bài tự tạo, không phải kho của ứng dụng khác. Nó được giữ trong cùng `Map` để test bắt được hành vi xóa rộng. Không có phương thức `clear()` hay API liệt kê kho trình duyệt.

```mermaid
flowchart TD
  A[Người học chọn fixture] --> B[Tạo ba bản ghi RAM mới]
  B --> C{Thao tác chủ động}
  C -->|Đo| D[Gọi manager mô phỏng]
  D --> E[Chuẩn hóa hoặc ghi chưa biết]
  C -->|Lưu| F[Kiểm tra enum và giới hạn payload]
  F --> G[Gọi writer đúng một lần]
  G --> H{Kết quả ghi?}
  H -->|Thành công| I[Cập nhật savedRaw]
  H -->|Lỗi| J[Giữ bản cũ và báo mã lỗi]
  C -->|Xem trước dọn| K[Lập kế hoạch đúng khóa tùy chọn]
  K --> L[Người học xác nhận]
  L --> M[So lại key và revision]
  M --> N[Chỉ bỏ mục đã khớp hoặc báo kế hoạch cũ]
  N --> O[Dừng, không tự ghi lại]
  E --> C
  I --> C
  J --> C
  O --> C
```

### 4.1. Ba quyết định thiết kế

1. **Số đo không làm cổng thành công.** Ca số đo đẹp vẫn có thể phát lỗi ghi. UI chỉ gọi `SAVED` ở nhánh writer thành công. Ca chênh thấp vẫn cho người học thử đúng một bản ghi nhỏ để thấy cảnh báo khác với kết quả.
2. **Mỗi lệnh có một chủ sở hữu.** Cờ `busy` được đặt trước `await` đầu tiên. Các lệnh còn lại nhận `BUSY`, không đợi rồi tự chạy lại. Nút chọn fixture cũng bị khóa trong UI khi lệnh đang chờ, nên kết quả cũ không đổ lên mô hình mới.
3. **Dọn là một hành động riêng.** Kế hoạch có key/revision/nhãn, không chỉ số byte muốn lấy lại. Khi nội dung thay đổi sau xem trước, mock trả `STALE_PLAN`. Sau dọn, người học tự quyết định có đo hay lưu tiếp, không có retry ẩn.

Việc so revision và bỏ mục diễn ra liền nhau trong một thao tác đồng bộ của mock. Với hệ lưu trữ bất đồng bộ hoặc nhiều người ghi, cần một hợp đồng transaction/đồng bộ phù hợp; so hai lần ở JavaScript đơn thuần không tự tạo khóa xuyên tab.

## 5. Ví dụ hoàn chỉnh: chỉ dùng RAM

Lưu toàn bộ khối HTML sau thành một trang thử riêng. Không dán vào console của trang có tài khoản hoặc dữ liệu thật. Demo không gọi `navigator.storage`, `localStorage`, `sessionStorage`, IndexedDB, Cache API, mạng hay hệ thống tệp. Phần `getManager()` chỉ trả về object được fixture tạo.

Các bước quan sát:

1. Ca bình thường: bấm đo, lưu tối, xem JSON của đúng bản ghi tùy chọn.
2. Ca số đo đẹp nhưng từ chối: bấm đo rồi lưu; bản cũ còn nguyên, phase là `QUOTA`.
3. Ca thiếu dữ kiện: bấm đo thấy `unknown`, không phải 0%; vẫn có thể lưu một enum.
4. Ca dọn lỗi: xem trước, tích xác nhận, dọn; ba bản ghi phải còn nguyên.
5. Bấm kiểm tra: mỗi lần tạo các fixture mới hữu hạn, không thay fixture đang xem.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Phòng thí nghiệm dung lượng RAM</title>
<style>
  body { font: 1rem/1.55 system-ui, sans-serif; max-width: 58rem;
    margin: 2rem auto; padding: 0 1rem; color: #183043; background: #fafcff; }
  label { display: block; margin-block: .7rem; }
  button, select { font: inherit; padding: .45rem .6rem; margin: .2rem; }
  button:focus-visible, select:focus-visible, input:focus-visible {
    outline: 3px solid #6f3bbd; outline-offset: 3px; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem;
    background: #eaf1f5; border: 1px solid #9cb2c2; }
  .notice { border-left: .3rem solid #825300; padding-left: 1rem; }
</style>
</head>
<body>
<h1>Dung lượng: mô phỏng, không đo thiết bị</h1>
<p class="notice">Chỉ có dữ liệu giả trong RAM. Không có lưu trữ bền vững,
  yêu cầu mạng, tệp người dùng hoặc phép thử làm đầy dung lượng.</p>
<label for="case">Tình huống</label>
<select id="case">
  <option value="normal">Bình thường</option>
  <option value="low">Chênh dung lượng mô phỏng thấp</option>
  <option value="stale">Số đo đẹp, ghi bị từ chối</option>
  <option value="missing">Thiếu dữ kiện đo</option>
  <option value="invalid">Dữ kiện đo trái hợp đồng</option>
  <option value="estimate-fails">Đo thất bại</option>
  <option value="unsupported">Không có manager</option>
  <option value="access-fails">Provider bị từ chối</option>
  <option value="write-fails">Lỗi ghi khác</option>
  <option value="cleanup-fails">Dọn bị từ chối</option>
</select>
<label for="theme">Tùy chọn giả định</label>
<select id="theme"><option value="light">Sáng</option>
  <option value="dark">Tối</option></select>
<div>
  <button type="button" id="measure">Đo mô phỏng</button>
  <button type="button" id="save">Lưu một bản ghi RAM</button>
  <button type="button" id="preview">Xem trước mục sẽ dọn</button>
</div>
<label><input type="checkbox" id="consent">Tôi đồng ý bỏ đúng mục minh họa
  đang được xem trước, không bỏ tùy chọn và không bỏ mục ngoài phạm vi.</label>
<button type="button" id="clean">Dọn mục đã xem trước</button>
<button type="button" id="reset">Tạo lại fixture RAM</button>
<p id="message" role="status" aria-live="polite"></p>
<pre id="view" aria-label="Trạng thái mô phỏng"></pre>
<button type="button" id="test">Chạy kiểm tra hữu hạn</button>
<p id="test-result" role="status" aria-live="polite">Chưa chạy kiểm tra.</p>
<script>
"use strict";
(() => {
  const PREF = "quota-lab:preferences";
  const OPTIONAL = "quota-lab:optional";
  const OUTSIDE = "outside:record";
  const CASES = Object.freeze(["normal", "low", "stale", "missing", "invalid",
    "estimate-fails", "unsupported", "access-fails", "write-fails", "cleanup-fails"]);
  const byteLength = raw => new TextEncoder().encode(raw).byteLength;
  const copy = value => JSON.parse(JSON.stringify(value));
  function namedError(name) {
    const error = new Error("Lỗi do fixture tạo");
    error.name = name;
    return error;
  }
  function errorName(error) {
    try { return typeof error?.name === "string" ? error.name : "UnknownError"; }
    catch { return "UnknownError"; }
  }
  function writeCode(error) {
    const name = errorName(error);
    if (name === "QuotaExceededError") return "QUOTA";
    if (name === "SecurityError" || name === "NotAllowedError") return "DENIED";
    return "WRITE_ERROR";
  }
  function normalizeEstimate(raw) {
    if (!raw || typeof raw !== "object") return { kind: "invalid" };
    const usage = raw.usage;
    const quota = raw.quota;
    if (usage === undefined || quota === undefined) return { kind: "unknown" };
    const valid = number => Number.isSafeInteger(number) && number >= 0;
    if (!valid(usage) || !valid(quota) || usage > quota) return { kind: "invalid" };
    return { kind: "known", usage, quota, remaining: quota - usage,
      ratio: quota === 0 ? null : usage / quota };
  }
  async function readEstimate(provider) {
    try {
      const manager = provider();
      if (!manager || typeof manager.estimate !== "function") {
        return { kind: "unsupported" };
      }
      return normalizeEstimate(await manager.estimate());
    } catch (error) {
      return { kind: "failed", errorName: errorName(error) };
    }
  }
  function createFixture(caseId = "normal") {
    if (!CASES.includes(caseId)) throw new TypeError("Fixture không hợp lệ");
    const counters = { estimates: 0, writes: 0, removes: 0 };
    const initial = JSON.stringify({ version: 1, theme: "light" });
    const records = new Map([
      [PREF, { raw: initial, revision: 1, optional: false }],
      [OPTIONAL, { raw: "MINH HOA CO THE TAO LAI", revision: 1, optional: true }],
      [OUTSIDE, { raw: "GIU NGUYEN", revision: 1, optional: false }]
    ]);
    const manager = {
      async estimate() {
        counters.estimates++;
        if (caseId === "estimate-fails") throw namedError("TypeError");
        if (caseId === "missing") return {};
        if (caseId === "invalid") return { usage: 200, quota: 100 };
        if (caseId === "low") return { usage: 980, quota: 1024 };
        return { usage: 160, quota: 1024 };
      }
    };
    let optionalChanged = false;
    return {
      caseId,
      counters,
      getManager() {
        if (caseId === "unsupported") return undefined;
        if (caseId === "access-fails") throw namedError("SecurityError");
        return manager;
      },
      store: {
        inspect() {
          return [...records].map(([key, value]) => ({ key, ...value }));
        },
        readPreference() { return records.get(PREF).raw; },
        async writePreference(raw) {
          counters.writes++;
          if (typeof raw !== "string" || byteLength(raw) > 200) {
            throw new RangeError("Payload vượt giới hạn nhỏ của bài");
          }
          if (caseId === "stale") throw namedError("QuotaExceededError");
          if (caseId === "write-fails") throw namedError("UnknownError");
          const previous = records.get(PREF);
          records.set(PREF, { raw, revision: previous.revision + 1, optional: false });
        },
        preview() {
          const item = records.get(OPTIONAL);
          if (!item) return null;
          return { key: OPTIONAL, revision: item.revision,
            label: "Mục minh họa có thể tạo lại", payloadBytes: byteLength(item.raw) };
        },
        async removeOptional(plan) {
          counters.removes++;
          const current = records.get(OPTIONAL);
          if (!plan || plan.key !== OPTIONAL || !current || !current.optional ||
              plan.revision !== current.revision) return { ok: false, code: "STALE_PLAN" };
          if (caseId === "cleanup-fails") throw namedError("NotAllowedError");
          records.delete(OPTIONAL);
          return { ok: true, code: "CLEANED" };
        },
        // Chỉ phục vụ test một thay đổi giữa xem trước và xác nhận; tối đa một lần.
        changeOptionalOnce() {
          if (optionalChanged || !records.has(OPTIONAL)) return;
          optionalChanged = true;
          const item = records.get(OPTIONAL);
          records.set(OPTIONAL, { ...item, revision: item.revision + 1 });
        }
      }
    };
  }
  function createController(fixture, { clock = () => 0 } = {}) {
    const state = { caseId: fixture.caseId, busy: false, phase: "READY",
      message: "Sẵn sàng với ba bản ghi giả.", estimate: { kind: "not-read" },
      measuredAt: null, estimateStale: false, plan: null,
      savedRaw: fixture.store.readPreference(), payloadBytes: null };
    const getState = () => copy({ ...state, records: fixture.store.inspect() });
    async function run(phase, task) {
      if (state.busy) return { ok: false, code: "BUSY" };
      state.busy = true;
      state.phase = phase;
      try { return await task(); }
      catch {
        state.phase = "INTERNAL_ERROR";
        state.message = "Lỗi ngoài hợp đồng fixture; chưa xác nhận kết quả mới.";
        return { ok: false, code: "INTERNAL_ERROR" };
      } finally { state.busy = false; }
    }
    return {
      getState,
      measure() {
        return run("MEASURING", async () => {
          state.estimate = await readEstimate(() => fixture.getManager());
          const tick = clock();
          state.measuredAt = Number.isSafeInteger(tick) && tick >= 0 ? tick : null;
          state.estimateStale = false;
          state.phase = "MEASURED";
          const info = state.estimate;
          state.message = info.kind !== "known"
            ? "Chưa có số đo dùng được: " + info.kind + ". Không coi là 0 byte."
            : "Số đo mô phỏng: còn khoảng " + info.remaining + " byte" +
              (info.remaining < 128 ? "; chênh thấp, không tự dọn." : "; không đặt chỗ.");
          return { ok: info.kind === "known", code: "MEASURED" };
        });
      },
      save(theme) {
        return run("SAVING", async () => {
          if (theme !== "light" && theme !== "dark") {
            state.phase = "INVALID_INPUT";
            state.message = "Chỉ nhận enum light hoặc dark; chưa gọi writer.";
            return { ok: false, code: "INVALID_INPUT" };
          }
          const raw = JSON.stringify({ version: 1, theme });
          state.payloadBytes = byteLength(raw);
          try {
            await fixture.store.writePreference(raw);
          } catch (error) {
            const code = writeCode(error);
            state.phase = code;
            state.message = "Chưa lưu: " + code + ". Bản ghi cũ trong fixture còn nguyên.";
            return { ok: false, code };
          }
          state.savedRaw = raw;
          state.plan = null;
          state.estimateStale = true;
          state.phase = "SAVED";
          state.message = "Đã lưu đúng một bản ghi RAM; không chứng minh lưu bền vững.";
          return { ok: true, code: "SAVED" };
        });
      },
      previewCleanup() {
        if (state.busy) return { ok: false, code: "BUSY" };
        state.plan = fixture.store.preview();
        state.phase = state.plan ? "PLAN_READY" : "NOTHING_TO_CLEAN";
        state.message = state.plan
          ? "Xem đúng mục, rồi xác nhận nếu muốn bỏ. Chưa có dữ liệu bị xóa."
          : "Không còn mục minh họa tùy chọn; không mở rộng phạm vi dọn.";
        return { ok: Boolean(state.plan), code: state.phase };
      },
      cleanup(approved) {
        return run("CLEANING", async () => {
          if (approved !== true) {
            state.phase = "CONSENT_REQUIRED";
            state.message = "Chưa xác nhận; không dọn mục nào.";
            return { ok: false, code: "CONSENT_REQUIRED" };
          }
          if (!state.plan) {
            state.phase = "NO_PLAN";
            state.message = "Cần xem trước đúng mục trước khi xác nhận.";
            return { ok: false, code: "NO_PLAN" };
          }
          let result;
          try { result = await fixture.store.removeOptional({ ...state.plan }); }
          catch {
            state.phase = "CLEANUP_ERROR";
            state.message = "Dọn chưa thành công; không đổi thành lệnh xóa rộng hơn.";
            return { ok: false, code: "CLEANUP_ERROR" };
          }
          state.plan = null;
          state.phase = result.code;
          if (result.ok) {
            state.estimateStale = true;
            state.message = "Đã bỏ đúng mục RAM được chọn; không tự ghi lại hay tự đo lại.";
          } else {
            state.message = "Kế hoạch không còn khớp; xem trước lại, không dọn mục thay thế.";
          }
          return result;
        });
      }
    };
  }
  async function runChecks() {
    let count = 0;
    const check = (condition, label) => {
      if (!condition) throw new Error(label);
      count++;
    };
    for (const [raw, kind] of [
      [{}, "unknown"], [{ usage: 0 }, "unknown"], [null, "invalid"],
      [{ usage: -1, quota: 2 }, "invalid"], [{ usage: 3, quota: 2 }, "invalid"],
      [{ usage: 1, quota: "2" }, "invalid"], [{ usage: NaN, quota: 2 }, "invalid"],
      [{ usage: 0, quota: 0 }, "known"]
    ]) check(normalizeEstimate(raw).kind === kind, "Chuẩn hóa " + kind);
    check(normalizeEstimate({ usage: 0, quota: 0 }).ratio === null, "Không chia 0");
    check(normalizeEstimate({ usage: 160, quota: 1024 }).remaining === 864, "Chênh 864");
    const normal = createFixture();
    const controller = createController(normal, { clock: () => 7 });
    await controller.measure();
    check(controller.getState().measuredAt === 7, "Clock tiêm vào");
    check(normal.counters.writes === 0, "Đo không ghi");
    const old = normal.store.readPreference();
    check((await controller.save("dark")).ok, "Lưu enum");
    check(controller.getState().phase === "SAVED", "Chỉ chốt sau ghi");
    check(normal.store.readPreference() !== old, "Bản mới khác bản cũ");
    check(controller.getState().estimateStale, "Đánh dấu số đo cũ");
    check(normal.counters.writes === 1, "Một lệnh một lần ghi");
    check(!(await controller.save("khac")).ok, "Từ chối enum lạ");
    check(normal.counters.writes === 1, "Enum lạ không gọi writer");
    check(byteLength("á") === 2, "Byte khác length");
    for (const id of ["stale", "write-fails"]) {
      const f = createFixture(id);
      const c = createController(f);
      const before = f.store.readPreference();
      await c.measure();
      const outcome = await c.save("dark");
      check(!outcome.ok, id + " phải thất bại");
      check(f.store.readPreference() === before, id + " giữ bản cũ");
      check(c.getState().savedRaw === before, id + " không nhận saved giả");
      check(f.counters.writes === 1, id + " không retry");
      check(f.counters.removes === 0, id + " không tự dọn");
    }
    for (const [id, kind] of [["missing", "unknown"], ["invalid", "invalid"],
      ["estimate-fails", "failed"], ["unsupported", "unsupported"],
      ["access-fails", "failed"]]) {
      const f = createFixture(id);
      const c = createController(f);
      await c.measure();
      check(c.getState().estimate.kind === kind, id + " đúng nhánh đo");
      check((await c.save("dark")).ok, id + " không bịa cổng ghi");
    }
    const low = createFixture("low");
    const lc = createController(low);
    await lc.measure();
    check(lc.getState().estimate.remaining === 44, "Chênh thấp cố định");
    check(low.counters.removes === 0 && low.counters.writes === 0, "Cảnh báo không mutation");
    const clean = createFixture();
    const cc = createController(clean);
    const original = clean.store.inspect();
    check((await cc.cleanup(true)).code === "NO_PLAN", "Không dọn khi chưa xem");
    check(clean.counters.removes === 0, "Chưa có plan không gọi remover");
    cc.previewCleanup();
    check(clean.store.inspect().length === 3, "Xem trước không xóa");
    check((await cc.cleanup(false)).code === "CONSENT_REQUIRED", "Không đồng ý không dọn");
    check(clean.counters.removes === 0, "Không gọi remover khi thiếu đồng ý");
    check((await cc.cleanup(true)).ok, "Dọn đúng mục");
    check(clean.store.inspect().length === 2, "Chỉ mất một mục");
    check(clean.store.inspect().every(item => item.key !== OPTIONAL), "Mất optional");
    check(clean.store.readPreference() === original[0].raw, "Giữ preference");
    check(clean.store.inspect().find(item => item.key === OUTSIDE).raw === original[2].raw,
      "Giữ mục ngoài phạm vi");
    check(clean.counters.writes === 0 && clean.counters.estimates === 0, "Dọn không retry/đo");
    const changed = createFixture();
    const sc = createController(changed);
    sc.previewCleanup();
    changed.store.changeOptionalOnce();
    check((await sc.cleanup(true)).code === "STALE_PLAN", "Không xóa revision mới");
    check(changed.store.inspect().length === 3, "Plan cũ không xóa");
    const failed = createFixture("cleanup-fails");
    const fc = createController(failed);
    fc.previewCleanup();
    check((await fc.cleanup(true)).code === "CLEANUP_ERROR", "Dọn lỗi riêng");
    check(failed.store.inspect().length === 3, "Dọn lỗi giữ ba mục");
    const lock = createFixture();
    const bc = createController(lock);
    const pending = bc.measure();
    check((await bc.save("dark")).code === "BUSY", "Không chồng lệnh");
    await pending;
    check(!bc.getState().busy && lock.counters.writes === 0, "Trả busy không ghi ẩn");
    check(writeCode({ name: "QuotaExceededError" }) === "QUOTA", "Không đòi instanceof");
    check(writeCode({ name: "SecurityError" }) === "DENIED", "Phân loại từ chối");
    return { ok: true, assertions: count };
  }
  globalThis.QuotaLesson = Object.freeze({ CASES, PREF, OPTIONAL, OUTSIDE,
    byteLength, normalizeEstimate, readEstimate, writeCode,
    createFixture, createController, runChecks });
})();
</script>
<script>
"use strict";
(() => {
  const byId = id => document.getElementById(id);
  const controls = ["case", "theme", "measure", "save", "preview", "consent", "clean", "reset"];
  if (!globalThis.QuotaLesson || typeof TextEncoder !== "function") {
    byId("message").textContent = "Thiếu API cần cho fixture; chưa chạy mô phỏng.";
    for (const id of [...controls, "test"]) byId(id).disabled = true;
    return;
  }
  const L = globalThis.QuotaLesson;
  let controller = L.createController(L.createFixture());
  function render() {
    const state = controller.getState();
    byId("message").textContent = state.message;
    byId("view").textContent = JSON.stringify(state, null, 2);
    for (const id of controls) byId(id).disabled = state.busy;
    byId("clean").disabled = state.busy || !state.plan;
  }
  async function perform(action) {
    const result = action();
    render();
    try { await result; }
    catch { byId("message").textContent = "Lỗi UI ngoài hợp đồng mô phỏng."; }
    finally { render(); }
  }
  function replaceFixture() {
    if (controller.getState().busy) return;
    controller = L.createController(L.createFixture(byId("case").value));
    byId("consent").checked = false;
    render();
  }
  byId("case").addEventListener("change", replaceFixture);
  byId("reset").addEventListener("click", replaceFixture);
  byId("measure").addEventListener("click", () => perform(() => controller.measure()));
  byId("save").addEventListener("click", () => perform(() => controller.save(byId("theme").value)));
  byId("preview").addEventListener("click", () => {
    byId("consent").checked = false;
    controller.previewCleanup();
    render();
  });
  byId("clean").addEventListener("click", () => {
    const approved = byId("consent").checked;
    byId("consent").checked = false;
    perform(() => controller.cleanup(approved));
  });
  byId("test").addEventListener("click", async () => {
    byId("test").disabled = true;
    try {
      const result = await L.runChecks();
      byId("test-result").textContent = "PASS: " + result.assertions +
        " assertions trong fixture mới; không phải kiểm thử trình duyệt native.";
    } catch (error) {
      byId("test-result").textContent = "FAIL: " + String(error.message);
    } finally { byId("test").disabled = false; }
  });
  render();
})();
</script>
</body>
</html>
```

## 6. Đọc sâu luồng điều khiển

### 6.1. Tại sao provider được gọi bên trong try?

`readEstimate()` nhận hàm trả manager thay vì một Promise đã tạo ở ngoài. Nhờ đó cùng một biên xử lý được cả lỗi truy cập provider và lỗi gọi phương thức. Hàm dùng `manager.estimate()` để giữ receiver của phương thức. Một adapter tách method ra rồi gọi như hàm độc lập có thể thay đổi ngữ nghĩa `this`.

Có bốn ca không cho số dùng được, nhưng không ca nào ghi dữ liệu:

| Ca | Provider/phương thức | Kết quả nội bộ | Số lần writer bị gọi khi chỉ đo |
| --- | --- | --- | --- |
| Không manager | Trả undefined | `unsupported` | 0 |
| Truy cập lỗi | Ném SecurityError giả | `failed` | 0 |
| Phương thức lỗi | Promise reject TypeError giả | `failed` | 0 |
| Thiếu thành viên | Resolve object rỗng | `unknown` | 0 |

`errorName` phục vụ phân loại nội bộ, không dùng để ghép thông tin riêng vào log. Demo không giữ stack, URL, origin hoặc đặc trưng thiết bị. Các exception trong bảng được bài tạo theo lịch cố định; đừng đọc chúng như kết quả kiểm tra chính sách của một trình duyệt.

### 6.2. Giới hạn số trong normalizeEstimate

Trong `normalizeEstimate()`, điều kiện nguyên an toàn là chính sách bảo thủ của demo khi tính chênh bằng JavaScript `Number`. Nếu không đảm bảo độ chính xác theo hợp đồng ấy, nó từ chối diễn giải thay vì làm tròn rồi hứa còn chỗ.

Nhánh zero/zero vẫn là dữ kiện đủ nhưng `ratio` là null. Tỷ lệ chưa biết không ngăn hiển thị hai số gốc. UI JSON được dùng để quan sát rõ các trường, không ép mọi thông tin vào một thanh progress. Nếu thêm thanh dung lượng, cần một nhánh văn bản riêng cho null, không ghi thuộc tính phần trăm bằng `NaN`.

Số liệu giả bình thường là 160/1024, nên chênh 864. Ca chênh thấp là 980/1024, nên chênh 44. Đó là phép tính trong mô hình. Kích thước ba bản ghi RAM không được cộng để tái tạo các số này: chúng đại diện cho **hai kênh dữ kiện khác nhau** cố ý tách biệt.

### 6.3. Cờ busy là cổng lệnh, không phải hàng đợi

`run()` đặt `busy` ngay trước khi gọi task. Vì vậy sau khi `measure()` trả Promise đang chờ, một lời gọi `save()` đồng thời nhận `BUSY` mà không gọi writer. Nó không được xếp hàng để chạy khi đo xong. Người học phải chủ động bấm lại nếu muốn làm tác vụ tiếp theo.

Cổng này chỉ bảo vệ một controller. Nó không khóa các document khác và không tuyên bố giải quyết ghi đồng thời xuyên tab. Khi áp dụng ý tưởng sang ứng dụng khác, trước hết hãy xác định phạm vi điều phối thực sự cần, thay vì đổi tên cờ thành “globalLock”.

UI cũng khóa select tình huống trong lúc chạy. Hàm `replaceFixture()` kiểm tra controller hiện tại để không thay closure khi kết quả cũ chưa về. Đây là hai lớp cùng phục vụ tính nhất quán: UI giúp người dùng tránh thao tác không phù hợp; controller vẫn kiểm tra dù gọi trực tiếp bằng code.

### 6.4. Khi nào savedRaw đổi?

Trong nhánh save, raw được tạo từ hai giá trị enum cho phép. Writer chỉ có một phương thức ghi đúng khóa preference. Tại `await`, controller chưa tuyên bố đã lưu. Chỉ sau khi Promise fulfill, nó mới cập nhật `savedRaw` và đặt phase `SAVED`.

Nếu quota giả được phát, hàm trả kết quả thất bại, `savedRaw` vẫn là chuỗi cũ. Không có vòng `while`, gọi đệ quy, tăng payload hay chuyển kho dự phòng một cách âm thầm. Người học nhìn thấy kết quả và tự chọn bước tiếp theo.

`estimateStale` là một nhãn quản lý ảnh chụp: sau ghi hoặc dọn thành công, số đo trước không còn là quan sát mới nhất trong vòng thao tác này. Nhãn false sau đo chỉ có nghĩa chưa có mutation được controller ghi nhận sau mốc đó; nó **không chứng nhận** thế giới ngoài controller đã đứng yên. Từ “mới đo” cũng không nên đổi thành “được bảo đảm”.

### 6.5. Tại sao không tự retry sau dọn?

Một lần dọn hoàn tất không thể thay người dùng quyết định tác vụ nào nên chạy tiếp. Trong fixture, ta cố ý không thay kết quả quota chỉ vì đã bỏ optional; ca stale tiếp tục từ chối ghi. Như vậy người học không vô tình học quy luật sai “xóa một mục thì lần sau chắc thành công”.

Nút dọn chỉ làm đúng mục được xem trước, rồi dừng. Người học có thể đo lại để quan sát một lời gọi khác hoặc lưu lại một lần, nhưng đó là một lệnh mới. Counter giúp kiểm chứng không có lệnh ẩn giữa hai lần bấm.

## 7. Dọn dẹp là một hợp đồng với người dùng

### 7.1. Kế hoạch phải chỉ ra đối tượng, không chỉ mục tiêu byte

Một thông báo “cần giải phóng 100 byte” không chỉ ra được phép bỏ gì. Trong phòng thí nghiệm, kế hoạch chứa key cố định, revision, nhãn dễ hiểu và số byte payload minh họa. Giao diện chưa xóa gì ở bước xem trước.

Kế hoạch không phải giấy phép cho mọi dữ liệu cùng prefix. Remover chỉ chấp nhận đúng `OPTIONAL`; `PREF` và `OUTSIDE` không đi qua nhánh delete. Quyền sở hữu được kiểm trong nơi thực hiện thao tác, không chỉ ở chỗ dựng danh sách trên UI.

Nếu người học chưa tích đồng ý, `cleanup(false)` trả `CONSENT_REQUIRED` và counter removes vẫn bằng 0. Nếu chưa có plan mà truyền true, kết quả là `NO_PLAN`, cũng không gọi remover. Hai điều kiện này cần test riêng, vì một checkbox không mô tả đầy đủ đối tượng mà người dùng đã nhìn thấy.

### 7.2. Đừng dùng xác nhận cũ cho nội dung mới

`changeOptionalOnce()` chỉ là công cụ kiểm thử một thay đổi revision, không được UI gọi. Ta xem trước version 1, cho fixture chuyển version 2, rồi xác nhận plan cũ. Remover trả `STALE_PLAN`, giữ cả ba bản ghi.

Trong mô hình này, kết quả stale làm controller bỏ plan để người học xem trước lại. Nó không tự cập nhật revision rồi tiếp tục xóa, vì như vậy đối tượng vừa được xác nhận đã thay đổi. Đây là bài học về sự gắn kết giữa quyết định của người dùng và snapshot được trình bày.

Không mang nguyên phép kiểm revision này sang nhiều kho rồi gọi là transaction. Sự bảo vệ ở đây có hiệu lực vì `Map` riêng và việc so/xóa trong mock không có điểm nhường điều khiển ở giữa. Adapter thật cần đảm bảo tương ứng hoặc báo rõ phần không đảm bảo.

### 7.3. Lỗi dọn không mở rộng phạm vi

Ca cleanup-fails phát lỗi trước `delete`. Controller nói dọn chưa thành công; nó không gọi xóa hết, không chọn mục khác và không tự lưu lại. `savedRaw`, preference và mục ngoài phạm vi đều còn nguyên.

Điểm quan trọng không phải mọi hệ thống có cùng API lỗi dọn. Điểm quan trọng là **sự thất bại của một thao tác hẹp không cấp phép một thao tác rộng hơn**. Giữ thông báo ở mức đã kiểm chứng sẽ giúp người dùng quyết định có thử lại hay rời tác vụ.

## 8. Ma trận quan sát và bằng chứng

Các ca dưới dùng fixture độc lập. Không cộng dữ liệu hoặc số lần gọi của hai ca với nhau:

| Tình huống | Sau Đo | Sau một Lưu dark | Điều không được xảy ra |
| --- | --- | --- | --- |
| normal | known, chênh 864 | SAVED | Không tự dọn |
| low | known, chênh 44 | SAVED theo writer mock | Không cấm bằng suy đoán quota |
| stale | known, chênh 864 | QUOTA, bản cũ nguyên | Không báo thành công theo số đo |
| missing | unknown | SAVED | Không thay số thiếu bằng zero |
| invalid | invalid | SAVED | Không hiển thị tỷ lệ âm |
| estimate-fails | failed | SAVED | Không đồng nhất đo lỗi và ghi lỗi |
| unsupported | unsupported | SAVED | Không yêu cầu manager để lưu mock |
| access-fails | failed | SAVED | Không tuyên bố kho thật bị chặn |
| write-fails | known | WRITE_ERROR | Không nhãn mọi lỗi là hết chỗ |
| cleanup-fails | known | SAVED | Dọn riêng thất bại, không xóa rộng |

### 8.1. Chạy logic độc lập

Nút kiểm tra gọi `QuotaLesson.runChecks()` trên các fixture mới, không tác động fixture đang xem. Phần lõi ở script đầu không cần DOM; có thể dùng nguyên script ấy trong một môi trường JavaScript có `TextEncoder` để quan sát kết quả:

```js
const result = await QuotaLesson.runChecks();
console.log(result.ok, result.assertions);
```

Kết quả PASS chỉ chứng minh các assertion cụ thể trong mô hình. Nó không đo latency, số byte đĩa, quota engine, độ bền, phân vùng hoặc hành vi eviction. Bài không có thao tác native nào để kiểm chứng những điều đó.

### 8.2. Các kiểm tra cần nhìn vào mutation

Không đủ nếu test chỉ so thông báo `QUOTA`. Cần xác nhận chuỗi cũ còn nguyên, số lần ghi là 1 và số lần dọn là 0. Tương tự, khi dọn thành công, hãy kiểm số mục giảm đúng một, preference không đổi và marker ngoài phạm vi không đổi.

Ba nhóm assertion bắt ba loại lỗi khác nhau:

1. **Trạng thái**: phase và `savedRaw` phải phản ánh kết quả.
2. **Tác động**: bản ghi nào thực sự thay, bản ghi nào được giữ.
3. **Quyền chủ động**: có phát sinh retry, dọn hay đo ngoài lệnh không.

Một mutation thử hữu ích là thay `state.savedRaw = raw` lên trước `await writer`. Các kiểm tra stale sẽ bắt trạng thái đã lưu giả. Một mutation khác là cho remover xóa preference thay optional; nhóm bảo toàn phạm vi phải thất bại. Chỉ thực hiện các thay đổi học tập ấy trên bản sao fixture thuần RAM, không trên kho hay tài liệu thật.

### 8.3. Ranh giới kiểm chứng khi soạn

Trên Node v24.24.0, 61 assertion công bố trong `runChecks()` và 127 kiểm tra logic bổ sung đã PASS; tám đơn vị JavaScript/script parse được. Cả năm lời giải thực thi với dữ liệu nhỏ. DOM shim có kiểm soát cho wiring UI có 25 assertion PASS, gồm nhánh thiếu TextEncoder và các bẫy phát hiện truy cập API native. Số lần gọi mạng hoặc storage native bằng 0. Không có phép dò hạn mức. Đây là bằng chứng trên fixture/runtime đã dùng, không chứng minh bố cục, bàn phím, screen reader hay trải nghiệm trình duyệt thật đã chạy qua.

Khi triển khai một sản phẩm thực, kiểm thử adapter là công việc riêng trong môi trường thử được phép và dữ liệu nhỏ đã xác định. Không lấy thao tác làm đầy kho hay thu thập quota nhiều lần làm lối tắt kiểm thử. Không ghi kết quả máy người dùng vào telemetry để tạo dấu vết nhận diện.

### 8.4. Kiểm chứng độc lập ở Phase 2

Đối chiếu lại [Storage Standard](https://storage.spec.whatwg.org/#usage-and-quota), [HTML Web Storage](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface) và [Web IDL](https://webidl.spec.whatwg.org/#quotaexceedederror) giúp giữ riêng ba mức: ước lượng do nền tảng cung cấp, lỗi thao tác và chính sách phản hồi của ứng dụng. Nhánh nhận số nguyên an toàn, ngưỡng 128 byte và mã nội bộ vẫn là lựa chọn của fixture, không được trình bày như ràng buộc bổ sung của chuẩn.

Kiểm thử độc lập trên Node v24.24.0 chạy lại **61 assertion công bố**, thêm **137 assertion logic/biên** và **21 assertion trong năm lời giải** đều PASS. Phần bổ sung kiểm receiver của phương thức, provider/getter/Promise bị lỗi, dữ kiện thiếu hoặc không dùng được, snapshot không sửa ngược kho, quyền xác nhận đúng kiểu, revision cũ và cổng single-flight không phát lệnh chờ. **35 assertion DOM/event-shim** kiểm wiring, nhánh lỗi quota, bỏ tích xác nhận, dọn đúng mục, khóa chọn fixture khi đang chờ và thiếu API. Cả tám đơn vị JavaScript/script parse được; cả tám fenced blocks gốc được giữ nguyên byte. Bẫy truy cập native hoặc mạng không bị gọi. Đây vẫn chỉ là kiểm thử mô hình và shim, không phải kết quả chạy trình duyệt, StorageManager, quota, độ bền, render, bàn phím hoặc AT thật.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao sai trong hợp đồng bài này | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Thấy chênh lớn là đặt SAVED | Đo và ghi là hai nguồn bằng chứng khác nhau | Chỉ chốt sau Promise writer fulfill; chạy ca stale |
| Thay usage thiếu bằng 0 | Trộn thiếu thông tin với giá trị bằng không | Giữ nhánh unknown và không tính tỷ lệ |
| Chia cho quota bằng 0 | Tạo tỷ lệ không dùng được | Dùng ratio null và nhánh văn bản |
| Ép chuỗi quota thành Number | Che sai hợp đồng đầu vào | Kiểm kiểu/số nguyên an toàn trước phép tính |
| Đếm string.length là chi phí kho | Nhầm code unit, payload byte và chi phí hệ lưu trữ | Ghi rõ byte UTF-8 chỉ là giới hạn payload |
| Lỗi nào cũng báo hết dung lượng | Gán nguyên nhân mạnh hơn dữ kiện | Phân loại QUOTA/DENIED/WRITE_ERROR và tách lỗi đo |
| Lỗi ghi là dọn ngay | Không có đồng ý và đối tượng đã trình bày | Dựng plan riêng rồi chờ xác nhận |
| Chỉ kiểm prefix trước khi xóa | Prefix không đủ chứng minh đúng đối tượng/revision | Kiểm đúng key, cờ optional và revision ở remover |
| Dọn xong tự retry | Tác vụ mới không được người dùng chọn | Kết thúc CLEANED; counter writes không tăng |
| Giữ checkbox đồng ý qua plan mới | Người dùng có thể chưa thấy mục mới | UI bỏ tích khi xem trước và sau lệnh dọn |
| Cờ busy được đặt sau await | Hai lệnh có thể cùng vào critical section | Đặt trước await; test BUSY không ghi ẩn |
| PASS trên mock là chứng minh storage thật | Mock chỉ hiện thực chính sách do bài đặt | Nêu riêng NOT_TESTED cho native/persistence/quota |

## Bài thực hành

Chỉ dùng fixture của bài. Mỗi bài độc lập; không tăng kích thước dữ liệu, không kết nối native storage, không thêm mạng hoặc tự xóa dữ liệu thật. Làm đề trước, rồi mở đáp án để đối chiếu.

### Bài 1. Dữ kiện có đủ để chia không?

Viết `describeEstimate(raw)` trả ba trường `kind`, `remaining`, `percent`. Với số không dùng được, hai trường số phải là null; với `{usage: 0, quota: 0}`, remaining bằng 0 còn percent là null. Dùng đúng `normalizeEstimate()`, không thêm ép kiểu. Kiểm tra object rỗng, zero/zero và 160/1024.

### Bài 2. Số đo đẹp, lưu thất bại

Tạo fixture stale, đo rồi lưu dark đúng một lần. Viết assertion cho bốn dữ kiện: kết quả là QUOTA, savedRaw không đổi, writes bằng 1 và removes bằng 0. Không sửa fixture để tạo lỗi bằng dữ liệu lớn.

### Bài 3. Một kế hoạch đã cũ

Tạo fixture normal, xem trước, gọi `changeOptionalOnce()` một lần rồi cleanup với true. Xác nhận STALE_PLAN và đủ ba bản ghi. Sau đó xem trước lại và dọn một lần nữa; xác nhận chỉ còn preference cùng marker ngoài phạm vi. Giải thích vì sao bước xem trước mới không được bỏ qua.

### Bài 4. Tóm tắt mà không hứa quá

Viết `makeSummary(state)` trả chuỗi ngắn. Chỉ khi `state.phase === "SAVED"` mới nói đã lưu RAM. Với QUOTA phải nói chưa lưu; với estimate unknown phải nói chưa biết dung lượng, không dùng 0 byte. Hàm không được gọi writer, remover hoặc manager.

### Bài 5. Khóa một lệnh đang chờ

Không dùng timer. Tạo một Promise gate thủ công cho phương thức estimate của một fixture được bọc. Bắt đầu measure, gọi save trong lúc gate chưa mở, rồi mở gate. Kiểm tra BUSY, không có ghi sau khi đo xong và busy đã false. Gate chỉ trả dữ kiện nhỏ cố định; không thay bằng request mạng.

<details>
<summary>Mở đáp án và cách tự kiểm cho Bài 1–5</summary>

#### Đáp án Bài 1

```js
function describeEstimate(raw) {
  const info = QuotaLesson.normalizeEstimate(raw);
  return {
    kind: info.kind,
    remaining: info.kind === "known" ? info.remaining : null,
    percent: info.kind === "known" && info.ratio !== null
      ? info.ratio * 100 : null
  };
}
console.assert(describeEstimate({}).percent === null);
console.assert(describeEstimate({ usage: 0, quota: 0 }).remaining === 0);
console.assert(describeEstimate({ usage: 0, quota: 0 }).percent === null);
console.assert(describeEstimate({ usage: 160, quota: 1024 }).percent === 15.625);
```

Mẫu số hợp lệ và dữ kiện đầy đủ là hai phép kiểm riêng. Làm tròn để hiển thị là bước sau; không làm tròn trước rồi dùng số hiển thị để quyết định ghi.

#### Đáp án Bài 2

```js
const f2 = QuotaLesson.createFixture("stale");
const c2 = QuotaLesson.createController(f2);
const before2 = c2.getState().savedRaw;
await c2.measure();
const result2 = await c2.save("dark");
console.assert(result2.code === "QUOTA");
console.assert(c2.getState().savedRaw === before2);
console.assert(f2.counters.writes === 1);
console.assert(f2.counters.removes === 0);
```

Chỉ so text không bắt được retry ẩn. Counter cùng dữ liệu cũ làm bằng chứng đầy đủ hơn trong phạm vi mô hình này.

#### Đáp án Bài 3

```js
const f3 = QuotaLesson.createFixture();
const c3 = QuotaLesson.createController(f3);
c3.previewCleanup();
f3.store.changeOptionalOnce();
console.assert((await c3.cleanup(true)).code === "STALE_PLAN");
console.assert(f3.store.inspect().length === 3);
c3.previewCleanup();
console.assert((await c3.cleanup(true)).ok);
const keys3 = f3.store.inspect().map(item => item.key);
console.assert(keys3.length === 2);
console.assert(keys3.includes(QuotaLesson.PREF));
console.assert(keys3.includes(QuotaLesson.OUTSIDE));
```

Version mới là đối tượng mới theo hợp đồng xác nhận. Bước xem trước mới cho người dùng quyết định trên đúng snapshot thay vì được chương trình tự đồng ý hộ.

#### Đáp án Bài 4

```js
function makeSummary(state) {
  if (state.phase === "SAVED") return "Đã lưu đúng bản ghi RAM.";
  if (state.phase === "QUOTA") return "Chưa lưu; fixture từ chối vì hạn mức.";
  if (state.estimate.kind === "unknown") return "Chưa biết dung lượng; chưa có xác nhận lưu mới.";
  return "Xem trạng thái thao tác; số đo không phải kết quả lưu.";
}
console.assert(makeSummary({ phase: "QUOTA", estimate: { kind: "known" } }).startsWith("Chưa lưu"));
console.assert(!makeSummary({ phase: "MEASURED", estimate: { kind: "unknown" } }).includes("0 byte"));
console.assert(makeSummary({ phase: "SAVED", estimate: { kind: "known" } }).includes("RAM"));
```

Thứ tự nhánh thể hiện ưu tiên bằng chứng. Một số đo unknown không được che kết quả ghi thành công vừa quan sát; ngược lại known không được che QUOTA.

#### Đáp án Bài 5

```js
let release5;
const gate5 = new Promise(resolve => { release5 = resolve; });
const f5 = QuotaLesson.createFixture();
const wrapped5 = { ...f5, getManager: () => ({ estimate: () => gate5 }) };
const c5 = QuotaLesson.createController(wrapped5);
const pending5 = c5.measure();
console.assert(c5.getState().busy);
console.assert((await c5.save("dark")).code === "BUSY");
release5({ usage: 160, quota: 1024 });
await pending5;
console.assert(!c5.getState().busy);
console.assert(f5.counters.writes === 0);
```

Cổng lệnh phải từ chối ngay, không giữ một tác vụ chờ chạy tiếp. Bài test hoàn tất do chính ta mở gate, không phụ thuộc thời gian máy hoặc tốc độ mạng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chênh 864 trong ca stale không mâu thuẫn với kết quả QUOTA?
2. Vì sao object rỗng không được hiển thị là 0% đã dùng?
3. `payloadBytes` có thể dùng để tuyên bố lượng byte đĩa sẽ giảm sau dọn không?
4. Sau cleanup thành công, tại sao writes vẫn phải bằng 0 nếu trước đó chưa có save?
5. Vì sao phải kiểm key/revision trong remover dù UI đã dựng plan?
6. Cờ busy và PASS trên Node/shim chứng minh được những gì, không chứng minh được những gì?

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Hai kết quả đến từ hai hợp đồng khác nhau. Dữ kiện đo mô phỏng không đặt chỗ; writer được thiết kế từ chối trước commit. UI phải phản ánh kết quả lệnh, không sửa lệnh theo mong đợi từ số đo.
2. Thiếu usage/quota nghĩa chưa đủ dữ kiện để tính. Thay bằng zero là bịa một quan sát; zero/zero cũng cần nhánh không tính tỷ lệ.
3. Không. Nó chỉ là byte UTF-8 của payload thuộc fixture, không mô tả metadata, cách đếm hoặc ảnh hưởng trên thiết bị. Ngay cả phép dọn trong bài cũng chỉ bỏ một mục RAM.
4. Dọn và ghi là hai lệnh riêng. Một lần ghi phát sinh sẽ là retry ẩn, trái với quyền chủ động của người dùng và điều kiện test.
5. Controller có thể bị gọi trực tiếp, kế hoạch có thể cũ. Nơi thực hiện thay đổi cần giữ ranh giới sở hữu, không chỉ tin nhãn trên UI. Mock còn bảo đảm so/xóa liền nhau trong Map riêng; adapter khác cần bảo đảm tương ứng riêng.
6. Busy bảo vệ một controller khỏi lệnh chồng, không khóa xuyên tab. PASS chứng minh assertion trên fixture/runtime đã chạy; không chứng minh quota native, durability, eviction, render, thao tác bàn phím hay AT.

</details>

## Checklist trước khi xuất bản

- [ ] Gọi các trường là số đo/ước lượng, không gọi là vùng đã được đặt trước.
- [ ] Tách nhánh không có API, dữ kiện thiếu, dữ kiện không dùng được và lỗi gọi.
- [ ] Không thay thông tin thiếu bằng zero; không chia cho quota zero.
- [ ] Giới hạn payload nhỏ trước khi viết; không thử làm đầy hay dò hạn mức.
- [ ] Chỉ xác nhận đã lưu sau đúng điểm hoàn tất của adapter.
- [ ] Kiểm bản cũ và phạm vi tác động trong ca lỗi, không chỉ so thông báo.
- [ ] Không tự dọn hoặc retry khi lỗi; mỗi lệnh có chủ sở hữu rõ.
- [ ] Kế hoạch dọn chỉ ra đúng dữ liệu thuộc tính năng và có bước xác nhận mới.
- [ ] Kiểm revision/phạm vi tại nơi thay đổi; không coi prefix là giấy phép xóa.
- [ ] Không lưu số đo hoặc kết quả lỗi làm đặc trưng theo dõi người dùng.
- [ ] Phân biệt bảo đảm Map mock với transaction và commit của adapter thật.
- [ ] Ghi rõ native storage/quota/persistence/browser/keyboard/AT chưa được kiểm thử.

## Tổng kết

Một thiết kế lưu trữ tốt không cần biết mọi chi tiết của máy người dùng để cư xử đúng. Nó cần biết mình đang dựa vào loại bằng chứng nào, kết thúc thao tác ở đâu và được phép thay đổi dữ liệu gì.

Trong phòng thí nghiệm, số đo tốt vẫn có thể đi cùng lỗi ghi, thông tin thiếu vẫn có thể đi cùng một lệnh nhỏ thành công, và dọn thành công không tự cấp phép ghi lại. Những kết quả tưởng trái ngược ấy chính là lý do phải tách ước lượng, lệnh, commit và xác nhận người dùng thành những phần rõ ràng.

## Tài liệu tham khảo

Nguồn được đối chiếu ngày 17-12-2026. Mô hình, dữ kiện số và chính sách trong demo do bài tự đặt; không phải số liệu dung lượng thực tế hay bản sao triển khai trình duyệt.

1. [WHATWG Storage: API](https://storage.spec.whatwg.org/#api), hợp đồng StorageManager và StorageEstimate.
2. [WHATWG Storage: Usage and quota](https://storage.spec.whatwg.org/#usage-and-quota), ý nghĩa các ước lượng; cùng tài liệu với mục trên.
3. [MDN: StorageManager.estimate()](https://developer.mozilla.org/en-US/docs/Web/API/StorageManager/estimate), tài liệu tham chiếu API và dữ kiện trả về.
4. [WHATWG HTML: Storage interface](https://html.spec.whatwg.org/multipage/webstorage.html#the-storage-interface), hành vi thao tác Web Storage và lỗi.
5. [WHATWG Web IDL: QuotaExceededError](https://webidl.spec.whatwg.org/#quotaexceedederror), định nghĩa lỗi nền tảng.
6. [WHATWG Encoding: TextEncoder](https://encoding.spec.whatwg.org/#interface-textencoder), phép mã hóa dùng để giới hạn payload minh họa.
7. [W3C IndexedDB: Transaction lifecycle](https://w3c.github.io/IndexedDB/#transaction-lifecycle), đọc thêm về điểm hoàn tất khi chọn adapter transaction.
