# Xử lý error, abort và xác nhận transaction hoàn tất

> **Trọng tâm bài học:** Một request thất bại, một transaction bị hủy và một màn hình chưa vẽ được kết quả là ba sự kiện khác nhau. **Nguyên tắc cốt lõi:** Ghi lại thông tin lỗi ở nơi còn đủ ngữ cảnh, nhưng chỉ chốt kết quả của cả lượt từ điểm kết thúc transaction; không biến một log lỗi hoặc một request thành công thành lời hứa đã lưu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ngoại lệ đồng bộ khi gọi API, `error` của request và `abort` của transaction.
2. Giải thích vì sao nhận `error` ở transaction chưa đồng nghĩa transaction đã bị hủy.
3. Tách việc ngăn hành vi mặc định bằng `preventDefault()` khỏi việc chặn lan truyền bằng `stopPropagation()`.
4. Thiết kế một kết quả đầu-cuối chỉ được chốt một lần, kể cả khi có nhiều thông báo lỗi.
5. Giữ nguyên lỗi quan sát đầu tiên mà không đồng nhất nó với `transaction.error` hoặc đè lên bằng `AbortError` của request chưa chạy.
6. Kiểm chứng rollback, nhánh tiếp tục có chủ đích và lỗi khi commit bằng fixture nhỏ, đồng thời nêu đúng giới hạn của bằng chứng mô phỏng.

## 1. Bài toán: thông báo đỏ nào thực sự kết thúc lượt lưu?

Một giao diện học tập cho phép lưu ba thẻ tổng hợp trong một lượt. Sau request thứ nhất, giao diện có khóa kết quả và một sự kiện `success`. Request thứ hai có thể gặp một khóa đã tồn tại. Request thứ ba đã được xếp hàng nhưng chưa có kết quả. Câu hỏi của người dùng không phải “có bao nhiêu event vừa chạy?” mà là “những thay đổi của lượt này đã được chấp nhận hay chưa?”.

Nếu UI báo thành công từ request đầu, nó có thể hứa sai khi transaction sau đó bị hủy. Nếu UI báo thất bại của cả lượt ngay ở mọi `error`, nó lại có thể hứa sai trong trường hợp ứng dụng đã có chính sách hợp lệ để bỏ qua một lỗi dự kiến. Nếu UI coi mọi `AbortError` là nguyên nhân ban đầu, thông tin lỗi hữu ích có thể bị thay bằng hậu quả của việc hủy.

Bài này xây dựng một phòng thí nghiệm cho các quyết định ấy. Mọi thẻ, request, transaction và sự kiện trong demo đều do mã JavaScript tạo **trong RAM**. Không gọi `indexedDB`, không mở cơ sở dữ liệu, không đọc dữ liệu website, không chạy mạng và không thử gây lỗi đĩa hoặc dung lượng thật. Nút “Bước kế” là một bộ điều khiển fixture, không phải công cụ điều khiển event loop của trình duyệt.

Đầu ra cần quan sát có bốn phần riêng:

- **Dữ liệu đã chốt trong mô hình:** chỉ thay đổi ở nhánh commit thành công của lab.
- **Kết quả từng request:** giữ lại để giải thích chuyện đã xảy ra, không làm biên nhận commit.
- **Thông tin quan sát đầu tiên:** bối cảnh chẩn đoán do ứng dụng chọn giữ.
- **Kết quả cả lượt:** một object cuối cùng từ `complete` hoặc `abort` của transaction mô phỏng.

Trong một ứng dụng thật, còn có vòng đời kết nối, phân vùng, quyền truy cập, lịch tác vụ, quota, độ bền và các ngữ cảnh khác. Chúng không được chứng minh bằng việc fixture dưới đây chạy qua. Phạm vi hẹp là ưu điểm của thí nghiệm: người học có thể dự đoán mọi bước trước khi bấm, không cần đánh đổi dữ liệu thật.

## 2. Ba tầng lỗi và hai tầng thành công

### 2.1. Ngoại lệ ngay trong lời gọi

Có những lỗi xảy ra trước khi một request hữu ích được đưa vào transaction. Việc gọi API sai trạng thái, sai mode hoặc đưa dữ liệu không phù hợp có thể ném ngoại lệ đồng bộ. `try/catch` bao quanh lời gọi là nơi bắt nhóm này. Nhưng `try/catch` đó không tự bao quanh công việc bất đồng bộ của các request đã được tạo trước đó.

Vì vậy, nếu một thao tác chuẩn bị trong lượt thất bại sau khi đã xếp một request, cách xử lý phải trả lời thêm một câu: phần đã xếp hàng có còn được phép tiếp tục không? Demo chọn chính sách all-or-nothing ở tầng ứng dụng: ghi lại lỗi setup, yêu cầu abort, rồi chờ điểm kết thúc của transaction. Không báo “đã rollback xong” ngay từ khối `catch`.

### 2.2. Request báo error

Một request thường có trạng thái đang chờ rồi đến trạng thái đã có kết quả. Với IndexedDB thật, cần đọc `request.result` hoặc `request.error` đúng thời điểm; đọc quá sớm có thể ném `InvalidStateError`. Khi request thất bại, event `error` mang target là request ấy. Thông tin lỗi cụ thể nằm ở request, không phải một object lỗi tùy ý được truyền làm đối số callback.

Một request lỗi không tự biến thành request thành công khi gọi `preventDefault()`. Nó vẫn lỗi. Điều có thể thay đổi là quyết định mặc định tiếp theo đối với transaction, trong điều kiện mà thuật toán nền tảng cho phép. Ứng dụng chỉ nên tiếp tục khi đã xác định được lỗi dự kiến, hậu quả đối với bất biến của lượt và kết quả được phép công bố.

### 2.3. Transaction kết thúc bằng abort

`abort` là điểm kết thúc thất bại của transaction. Những thay đổi thuộc transaction không được xem là kết quả đã commit. Request đang chờ có thể nhận `AbortError` trong quá trình hủy. Đó thường là hậu quả của việc transaction đã bị hủy, không phải bằng chứng rằng mỗi request có một nguyên nhân hỏng độc lập.

`transaction.error` và lỗi quan sát đầu tiên không nhất thiết giống nhau. Chẳng hạn, hủy chủ động có thể không có một `DOMException` nguyên nhân trong `transaction.error`. Một exception thoát khỏi handler của request lại có thể khiến transaction mang `AbortError`, trong khi request trước đó có lỗi ràng buộc riêng. Cần giữ riêng các lớp thông tin thay vì ép tất cả vào một chuỗi “lỗi cuối cùng”.

### 2.4. Request success chưa phải transaction complete

Một request ghi thành công cho biết request đó đã được xử lý thành công trong ngữ cảnh của transaction. Cả lượt vẫn có thể bị hủy sau đó. Ngay cả khi mọi request đã trả kết quả tốt, bước commit còn có thể thất bại. Đối với lời hứa lưu cả lượt, ứng dụng đợi `complete` của transaction, không chỉ đợi tất cả request báo `success`.

Sau `complete`, lỗi vẽ UI không làm dữ liệu của transaction quay lại. Bài học thực tế là tách “đã commit” khỏi “đã thông báo được cho người dùng”. Không chạy lại lệnh ghi một cách mù quáng chỉ vì renderer vừa ném lỗi. Bản thật cần một chiến lược hiển thị/phục hồi phù hợp; fixture dùng một observer ném lỗi sau commit để làm ranh giới này nhìn thấy được.

Các phân biệt nền tảng ở trên được đối chiếu với [giao diện transaction](https://w3c.github.io/IndexedDB/#transaction-api), [giao diện request](https://w3c.github.io/IndexedDB/#request-api) và [thuật toán phát error](https://w3c.github.io/IndexedDB/#fire-an-error-event). Mô hình và chính sách ứng dụng trong phần sau là thiết kế riêng của bài, không phải bản chép thuật toán triển khai.

## 3. Error event: lan truyền không phải quyết định mặc định

### 3.1. Một event, nhiều nơi quan sát

Trong đường đi thường gặp của request thuộc transaction, event lỗi có thể được quan sát tại request, transaction và connection. Ở listener được gọi tại transaction, `event.currentTarget` là transaction nhưng `event.target` vẫn có thể là request. Nếu logger cứ đọc `event.currentTarget.error` rồi gán đó là lỗi request, nó có thể mất thông tin hoặc diễn giải sai trạng thái.

Demo mô phỏng đường nổi bọt request → transaction → connection. Nó chỉ có listener ở pha thông thường, không có capture, shadow tree hay mọi chi tiết của DOM dispatch. Tên `MiniNode` được chọn để tránh làm người học tưởng đó là `EventTarget` hoàn chỉnh. Đường đi ấy đủ để kiểm hai mệnh đề độc lập: ancestor có nhìn thấy event không, và hành vi mặc định có bị ngăn không.

### 3.2. preventDefault chỉ dành cho lỗi được phép tiếp tục

Ca “Bỏ qua khóa trùng đã dự kiến” trong bài có một hợp đồng hẹp: request thứ hai là `add` vào khóa `a` đã tồn tại; việc bỏ qua nó không được đổi bản ghi `a`; request cuối vẫn có thể thêm `c`. App ghi cảnh báo, ngăn hành vi mặc định của đúng error event đó rồi chờ terminal event.

Hợp đồng này **không** có nghĩa mọi lỗi đều nên bị bỏ qua. Nếu lỗi xảy ra ở request khác, loại khác hoặc trạng thái khác, demo không gọi `preventDefault()`. Nếu ứng dụng phải lưu đủ cả ba thay đổi, một lần bỏ qua cũng có thể vi phạm yêu cầu, dù transaction sau cùng có `complete`. “Commit thành công” và “đủ điều kiện nghiệp vụ” là hai câu hỏi có thể cần một lớp kết quả riêng.

### 3.3. stopPropagation không cứu transaction

Ca “Chỉ chặn lan truyền” dừng event ở request. Transaction logger không nhận error event ấy. Tuy nhiên, cờ hủy hành vi mặc định vẫn chưa được đặt, nên transaction mô phỏng đi vào abort. Sự im lặng ở logger không phải bằng chứng thành công.

Ngược lại, gọi `preventDefault()` không buộc event ngừng nổi bọt. Logger ở transaction có thể vẫn thấy một error event đã được xử lý theo chính sách của app. Vì vậy, handler `transaction.onerror` dùng để quan sát phải tránh tự ý gọi reject cho cả lượt chỉ từ việc nó được gọi.

### 3.4. Handler ném exception là một lỗi khác

Một listener có thể vừa ngăn mặc định rồi lại ném lỗi. Cần phân biệt “đã quyết định bỏ qua lỗi ràng buộc” với “mã xử lý lỗi chạy được đến hết”. Ca ném lỗi trong bài làm `firstObserved` giữ `ConstraintError` của request, trong khi transaction kết thúc với `AbortError` mô phỏng. Hai dữ kiện không mâu thuẫn.

Trong lab, dispatcher bắt exception để điều khiển kịch bản và ghi `engineNotes`; hành vi đó là một phần của fixture. Không dùng dispatcher nhỏ này làm polyfill. Với IndexedDB thật, đọc thuật toán phát event và các điều kiện state, bao gồm khác biệt khi transaction đã ở pha committing. Bài không gọi `commit()` tường minh và không suy quy tắc của đường auto-commit sang mọi đường khác.

## 4. Hợp đồng của phòng thí nghiệm

### 4.1. Dữ liệu và lịch bước hữu hạn

Mỗi lần chạy bắt đầu với đúng một thẻ `{ id: "a", title: "Gốc" }`. Lượt bình thường xếp ba thao tác: đổi tiêu đề `a`, thêm `b`, rồi thêm `c`. Không có input văn bản tùy ý. Chỉ có ba id, tiêu đề tối đa 40 code unit, tối đa bốn request và tối đa 12 bước trong một lượt. Giới hạn này giúp bài tập tái lập được, không phải giới hạn nền tảng IndexedDB.

`working` là bản làm việc của transaction mô phỏng; `committed` là dữ liệu đã chốt của lab. Khi abort bắt đầu, bản làm việc được trả về baseline; pending request được phát lỗi theo lịch bước, rồi mới có event abort cuối. Khi commit thành công, lab thay `committed` bằng một bản sao của `working`, sau đó phát complete.

Trạng thái `running → aborting → finished` là **trạng thái của lab**. Nó không thay cho các trạng thái active, inactive, committing, finished trong đặc tả. Đặc biệt, nút bước không có nghĩa một transaction native sẽ chờ người dùng bấm. Nếu cần hiểu quyền tạo request theo task/event thực, phải kiểm riêng vòng đời native.

### 4.2. Hình dạng kết quả

`done` là Promise luôn fulfill bằng một outcome có phân loại. Nó không reject trong thiết kế này. Nhờ vậy, ví dụ không tạo một Promise rejection chưa được quan sát khi người học chỉ bấm từng bước. Hợp đồng có thể khác trong thư viện thật; điều quan trọng là caller biết phải xét `outcome.ok`, không lấy việc Promise fulfill làm kết luận thành công lưu.

- `ok: true`: terminal event là complete; `code` là `COMMITTED_IN_LAB` hoặc `COMMITTED_WITH_SKIP_IN_LAB`.
- `ok: false`: terminal event là abort; `code` là `ABORTED_IN_LAB`.
- `txError`: lỗi của transaction mô phỏng, có thể null ở hủy chủ động.
- `firstObserved`: thông tin chẩn đoán đầu tiên do app giữ, không gắn nhãn nguyên nhân vật lý chắc chắn.
- `requests`: các kết quả request thành công đã quan sát, dù sau đó cả lượt có thể rollback.
- `warnings`: các lỗi được chấp nhận bỏ qua theo hợp đồng hẹp của fixture.
- `committed`: snapshot đầu ra của lab, không phải biên nhận dữ liệu đã xuống thiết bị.

Kết quả cuối chỉ được gán một lần. Handler lỗi ở transaction chỉ ghi trace. Handler request không tự báo lưu cả lượt. UI đọc snapshot, không giữ reference vào dữ liệu nội bộ để sửa ngoài luồng.

### 4.3. Sơ đồ quyết định

```mermaid
flowchart TD
  A[Tạo observer terminal trước] --> B[Xếp request hữu hạn]
  B --> C{Setup ném lỗi?}
  C -- Có --> D[Ghi bối cảnh và yêu cầu abort]
  C -- Không --> E[Xử lý từng request]
  E --> F{Request thành công?}
  F -- Có --> G[Ghi kết quả tạm của request]
  F -- Không --> H[Giữ thông tin quan sát đầu tiên]
  H --> I{Đúng lỗi được phép bỏ qua?}
  I -- Có --> J[preventDefault và ghi warning]
  I -- Không --> K[Không ngăn mặc định]
  J --> L{Handler có ném exception?}
  L -- Có --> D
  L -- Không --> E
  K --> D
  G --> M{Còn request?}
  M -- Có --> E
  M -- Không --> N{Commit thành công?}
  N -- Không --> D
  N -- Có --> O[complete chốt outcome một lần]
  D --> P[Pending request nhận AbortError mô phỏng]
  P --> Q[abort chốt outcome một lần]
  O --> R[Gỡ listener của app]
  Q --> R
```

## 5. Ví dụ hoàn chỉnh: quan sát kết quả cả lượt, không chạy DB thật

### 5.1. Cách chạy và quan sát

Lưu toàn bộ khối HTML sau vào một tài liệu học tập riêng. Nếu mở bằng trình duyệt hiện đại, bạn có thể chọn một fixture rồi bấm **Tạo lượt**, **Bước kế** hoặc **Chạy hết fixture**. Demo không cần server, package, nguồn tài nguyên ngoài hay kết nối mạng. Nó cũng không kiểm tra xem trình duyệt có IndexedDB hay không, vì không dùng IndexedDB.

Bắt đầu bằng ca bình thường. Bấm một bước, quan sát `requests` có `r1`, nhưng `outcome` vẫn null và `committed` vẫn mang tiêu đề Gốc. Sau bước commit, outcome mới xuất hiện. Chuyển sang lỗi mặc định: request `r1` vẫn từng thành công, nhưng dữ liệu cuối phải quay về baseline. Chuyển sang ca bỏ qua: cuối cùng có a đã đổi và c được thêm, không có b; outcome thành công kèm warning.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>IndexedDB outcome lab chỉ trong RAM</title>
<style>
  body { font: 1rem/1.6 system-ui; max-width: 72rem; margin: 2rem auto; padding: 0 1rem; }
  button, select { font: inherit; margin: .25rem; padding: .4rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: 1rem; background: #f1f4f7; color: #17212b; }
  .notice { border-left: .3rem solid #265c95; padding: .6rem 1rem; }
</style>
<h1>Kết quả request và kết quả cả lượt</h1>
<p class="notice">Mô phỏng RAM. Không mở IndexedDB, cookie, storage hay mạng.</p>
<label>Fixture <select id="scenario"></select></label>
<button id="start" type="button">Tạo lượt</button>
<button id="next" type="button">Bước kế</button>
<button id="all" type="button">Chạy hết fixture</button>
<button id="cancel" type="button">Yêu cầu dừng lượt</button>
<p id="status" role="status" aria-live="polite"></p>
<h2>Snapshot có thể đối chiếu</h2>
<pre id="view"></pre>
<script>
"use strict";
(() => {
  const copy = value => JSON.parse(JSON.stringify(value));
  const fault = (name, message) => Object.freeze({ name, message });
  const describe = value => value == null ? null : {
    name: String(value.name || "Error"),
    message: String(value.message || "Lỗi không có thông điệp")
  };
  const choices = Object.freeze({
    success: "Ba request tốt, chờ complete",
    "default-error": "Khóa trùng: giữ mặc định abort",
    "skip-duplicate": "Khóa trùng dự kiến: bỏ qua request",
    "stop-only": "Chỉ stopPropagation, không preventDefault",
    "throw-handler": "Handler đã preventDefault rồi ném lỗi",
    "abort-now": "Dừng chủ động trước request đầu",
    "abort-after-first": "Dừng sau request đầu thành công",
    "setup-error": "Setup lỗi sau khi đã xếp một request",
    "commit-error": "Request đều tốt nhưng commit lỗi giả",
    "complete-listener-error": "Observer ném lỗi sau complete"
  });
  function miniNode(parent, label) {
    const listeners = new Map();
    return {
      parent, label,
      addEventListener(type, fn) {
        if (!listeners.has(type)) listeners.set(type, new Set());
        listeners.get(type).add(fn);
      },
      removeEventListener(type, fn) { listeners.get(type)?.delete(fn); },
      listeners(type) { return [...(listeners.get(type) || [])]; }
    };
  }
  function dispatch(target, type, { bubbles = false, cancelable = false } = {}) {
    let stopped = false;
    const thrown = [];
    const event = {
      type, target, currentTarget: null, bubbles, cancelable,
      defaultPrevented: false,
      preventDefault() { if (cancelable) this.defaultPrevented = true; },
      stopPropagation() { stopped = true; }
    };
    for (let at = target; at; at = at.parent) {
      event.currentTarget = at;
      for (const fn of at.listeners(type)) {
        try { fn.call(at, event); }
        catch (error) { thrown.push(describe(error)); }
      }
      if (!bubbles || stopped) break;
    }
    event.currentTarget = null;
    return { defaultPrevented: event.defaultPrevented, thrown };
  }
  function makeLab({ commitFails = false } = {}) {
    const db = miniNode(null, "db");
    const tx = miniNode(db, "tx");
    const initial = [{ id: "a", title: "Gốc" }];
    let committed = copy(initial);
    let working = copy(initial);
    let state = "running";
    let stepping = false;
    let requestCount = 0;
    let steps = 0;
    let txError = null;
    const queue = [];
    const trace = [];
    const engineNotes = [];
    const record = text => { if (trace.length < 40) trace.push(text); };
    const noteThrows = (phase, result) => {
      for (const error of result.thrown) engineNotes.push({ phase, error });
    };
    Object.defineProperty(tx, "error", { get: () => txError });
    function abort(reason = null) {
      if (state !== "running") return false;
      txError = reason == null ? null : describe(reason);
      state = "aborting";
      working = copy(committed);
      record("lab: bắt đầu rollback; chưa phát abort cuối");
      return true;
    }
    function enqueue(mode, value) {
      if (state !== "running") throw fault("InvalidStateLab", "Lượt không nhận request mới");
      if (requestCount >= 4) throw fault("LimitLab", "Tối đa bốn request");
      if (!["put", "add"].includes(mode) || value == null ||
          !["a", "b", "c"].includes(value.id) ||
          typeof value.title !== "string" || value.title.length > 40) {
        throw fault("DataErrorLab", "DTO ngoài hợp đồng nhỏ của lab");
      }
      const dto = { id: value.id, title: value.title };
      const req = miniNode(tx, "r" + (++requestCount));
      let readyState = "pending", result, error = null;
      Object.defineProperties(req, {
        readyState: { get: () => readyState },
        result: { get() {
          if (readyState !== "done") throw fault("InvalidStateError", "Request còn pending");
          return result;
        } },
        error: { get() {
          if (readyState !== "done") throw fault("InvalidStateError", "Request còn pending");
          return error;
        } }
      });
      queue.push({ req, mode, dto, finish(ok, valueOrError) {
        readyState = "done";
        result = ok ? valueOrError : undefined;
        error = ok ? null : valueOrError;
      } });
      return req;
    }
    function fireRequestError(task, error) {
      task.finish(false, error);
      record(task.req.label + ": error " + error.name);
      const result = dispatch(task.req, "error", { bubbles: true, cancelable: true });
      noteThrows("request.error", result);
      // Khi đã aborting, các error này chỉ là quá trình hoàn tất hủy.
      if (state !== "running") return;
      if (result.thrown.length) {
        abort(fault("AbortError", "Handler request ném lỗi trong lab"));
      } else if (!result.defaultPrevented) {
        abort(error);
      }
    }
    function step() {
      if (stepping) throw fault("ReentryLab", "Không bước lồng trong callback");
      if (state === "finished") return false;
      if (++steps > 12) throw fault("LimitLab", "Fixture vượt mười hai bước");
      stepping = true;
      try {
        const task = queue.shift();
        if (task) {
          if (state === "aborting") {
            fireRequestError(task, fault("AbortError", "Request chưa chạy bị hủy"));
            return true;
          }
          const index = working.findIndex(row => row.id === task.dto.id);
          if (task.mode === "add" && index >= 0) {
            fireRequestError(task, fault("ConstraintError", "Khóa đã có trong fixture"));
            return true;
          }
          const row = copy(task.dto);
          if (index >= 0) working[index] = row;
          else working.push(row);
          task.finish(true, row.id);
          record(task.req.label + ": success " + row.id + " (chưa phải commit)");
          const result = dispatch(task.req, "success");
          noteThrows("request.success", result);
          if (state === "running" && result.thrown.length) {
            abort(fault("AbortError", "Handler success ném lỗi trong lab"));
          }
          return true;
        }
        if (state === "aborting") {
          state = "finished";
          record("tx: abort cuối");
          noteThrows("transaction.abort", dispatch(tx, "abort", { bubbles: true }));
          return true;
        }
        if (commitFails) {
          abort(fault("UnknownError", "Lỗi commit cố định của fixture"));
          return true;
        }
        committed = copy(working);
        state = "finished";
        record("tx: complete sau commit trong RAM");
        noteThrows("transaction.complete", dispatch(tx, "complete"));
        return true;
      } finally { stepping = false; }
    }
    return {
      tx, enqueue, abort, step, record,
      view() {
        return copy({ state, steps, pending: queue.length, txError,
          committed, working, trace, engineNotes });
      }
    };
  }
  function createRun(kind = "success") {
    if (!Object.hasOwn(choices, kind)) throw new TypeError("Fixture không được hỗ trợ");
    const lab = makeLab({ commitFails: kind === "commit-error" });
    const subscriptions = [];
    const requests = [];
    const warnings = [];
    let firstObserved = null;
    let outcome = null;
    let settlements = 0;
    let terminalEvents = 0;
    let resolveDone;
    const done = new Promise(resolve => { resolveDone = resolve; });
    function listen(node, type, fn) {
      node.addEventListener(type, fn);
      subscriptions.push(() => node.removeEventListener(type, fn));
    }
    function remember(source, label, error) {
      if (firstObserved === null) firstObserved = { source, label, error: describe(error) };
    }
    function finish(ok) {
      terminalEvents++;
      if (outcome !== null) return;
      const current = lab.view();
      if (!ok && firstObserved === null) {
        remember("transaction", "tx", lab.tx.error || fault("AbortError", "Đã abort, thiếu nguyên nhân riêng"));
      }
      outcome = {
        ok, code: ok ? (warnings.length ? "COMMITTED_WITH_SKIP_IN_LAB" : "COMMITTED_IN_LAB") : "ABORTED_IN_LAB",
        txError: describe(lab.tx.error),
        firstObserved: copy(firstObserved),
        requests: copy(requests), warnings: copy(warnings), committed: current.committed
      };
      settlements++;
      for (const unsubscribe of subscriptions.splice(0)) unsubscribe();
      resolveDone(copy(outcome));
    }
    // Terminal observer tồn tại trước request và trước thao tác setup có thể lỗi.
    listen(lab.tx, "complete", () => finish(true));
    listen(lab.tx, "abort", () => finish(false));
    listen(lab.tx, "error", event => {
      lab.record("app tx logger: target=" + event.target.label +
        ", currentTarget=" + event.currentTarget.label +
        ", prevented=" + event.defaultPrevented);
      // Không settle, không preventDefault và không thay chính sách request.
    });
    function cancel() {
      if (lab.view().state !== "running") return false;
      remember("user-intent", "stop", fault("UserStopLab", "Người học yêu cầu dừng"));
      return lab.abort();
    }
    const duplicate = ["default-error", "skip-duplicate", "stop-only", "throw-handler"].includes(kind);
    const plan = [
      ["put", { id: "a", title: "Đã sửa trong lượt" }],
      ["add", { id: duplicate ? "a" : "b", title: "Thẻ thứ hai" }],
      ["add", { id: "c", title: "Thẻ cuối" }]
    ];
    try {
      for (const [index, [mode, dto]] of plan.entries()) {
        const req = lab.enqueue(mode, dto);
        listen(req, "success", () => {
          requests.push({ label: req.label, result: req.result });
          if (kind === "abort-after-first" && index === 0) cancel();
        });
        listen(req, "error", event => {
          const error = req.error;
          if (lab.view().state === "aborting") {
            lab.record("app: hậu quả hủy tại " + req.label + ", không đè firstObserved");
            return;
          }
          remember("request", req.label, error);
          if (kind === "stop-only" && index === 1) event.stopPropagation();
          const maySkip = ["skip-duplicate", "throw-handler"].includes(kind) &&
            index === 1 && error.name === "ConstraintError";
          if (maySkip) {
            event.preventDefault();
            warnings.push({ label: req.label, code: "SKIPPED_EXPECTED_DUPLICATE" });
            if (kind === "throw-handler") throw new Error("Lỗi cố định trong handler của lab");
          }
        });
        if (kind === "setup-error" && index === 0) {
          throw fault("SetupErrorLab", "Setup dừng sau một request đã xếp");
        }
      }
      if (kind === "abort-now") cancel();
      if (kind === "complete-listener-error") {
        // Listener này cố ý đứng ngoài observer của app và ném sau khi đã commit.
        lab.tx.addEventListener("complete", () => { throw new Error("Observer sau commit bị lỗi giả"); });
      }
    } catch (error) {
      remember("setup", "enqueue-plan", error);
      lab.abort();
    }
    return {
      done,
      step: () => lab.step(),
      cancel,
      drain() {
        for (let i = 0; i < 12 && lab.step(); i++) { /* chỉ chạy fixture nhỏ */ }
        if (lab.view().state !== "finished") throw new Error("Fixture không kết thúc trong giới hạn");
        return this.snapshot();
      },
      snapshot() {
        return copy({ kind, lab: lab.view(), requests, warnings, firstObserved,
          outcome, settlements, terminalEvents, appListeners: subscriptions.length });
      }
    };
  }
  globalThis.idbOutcomeLesson = Object.freeze({ choices, createRun, makeLab });
})();
</script>
<script>
"use strict";
(() => {
  const api = globalThis.idbOutcomeLesson;
  const select = document.getElementById("scenario");
  const status = document.getElementById("status");
  const view = document.getElementById("view");
  const start = document.getElementById("start");
  const next = document.getElementById("next");
  const all = document.getElementById("all");
  const cancel = document.getElementById("cancel");
  let run = null;
  for (const [value, label] of Object.entries(api.choices)) {
    const option = document.createElement("option");
    option.value = value;
    option.textContent = label;
    select.append(option);
  }
  function draw() {
    const snapshot = run?.snapshot() || null;
    view.textContent = JSON.stringify(snapshot, null, 2);
    const state = snapshot?.lab.state;
    const finished = state === "finished";
    next.disabled = !run || finished;
    all.disabled = !run || finished;
    cancel.disabled = !run || state !== "running";
    status.textContent = !snapshot ? "Chọn fixture rồi tạo lượt." :
      snapshot.outcome ? snapshot.outcome.code :
      state === "aborting" ? "Đang hoàn tất hủy trong lab; chưa có outcome cuối." :
      "Chưa có kết quả cả lượt; hãy quan sát committed và requests riêng.";
  }
  function act(command) {
    try { command(); draw(); }
    catch (error) {
      status.textContent = "Lỗi điều khiển lab: " + String(error.message || error.name || error);
    }
  }
  start.addEventListener("click", () => act(() => {
    // Bỏ lượt cũ trong RAM. Không có callback bất đồng bộ đẩy vào view của lượt mới.
    run = api.createRun(select.value);
  }));
  next.addEventListener("click", () => act(() => run?.step()));
  all.addEventListener("click", () => act(() => run?.drain()));
  cancel.addEventListener("click", () => act(() => run?.cancel()));
  select.value = "success";
  draw();
})();
</script>
</html>
```

### 5.2. Ba quyết định thiết kế đáng giữ

**Đặt observer terminal trước công việc có thể thất bại.** Ca setup chỉ xếp được một request rồi gặp lỗi. Nếu chỉ gắn `abort` listener sau vòng xếp hàng, app có thể bỏ lỡ cơ chế kết thúc mà chính nó cần đợi. Demo dựng observer, Promise và cleanup trước. Đây là thứ tự trách nhiệm của app, không phải một đề nghị kéo dài transaction native để đợi việc không liên quan.

**Chẩn đoán và settlement có đường riêng.** `remember()` giữ lần đầu app quan sát được vấn đề; `transaction.onerror` ghi log; `finish()` nhận terminal event. Ca bỏ qua chứng minh một log lỗi vẫn có thể xuất hiện trong lượt commit. Ca abort có pending request chứng minh lỗi ở các request sau không được ghi đè bối cảnh dừng ban đầu.

**Một outcome cuối là snapshot, không phải một view sống.** `finish()` dựng dữ liệu trả về, tăng bộ đếm settlement một lần, gỡ listener của app và resolve bản sao. `snapshot()` cũng trả bản sao. Caller có thể định dạng hoặc chỉnh object mình nhận mà không sửa dữ liệu hay outcome nội bộ. Demo dùng JSON copy chỉ vì DTO đã được giới hạn thành dữ liệu JSON nhỏ; không dùng helper này làm thay thế structured clone cho mọi kiểu JavaScript.

### 5.3. Đọc đúng tên firstObserved

Tên này có chủ đích. Đó là **lần đầu ứng dụng quan sát** lỗi hoặc ý định dừng trong hợp đồng của lab. Nó không khẳng định biết nguyên nhân vật lý đầu tiên, thứ tự sự kiện giữa nhiều transaction hay mọi lỗi đã xảy ra trong engine. Các tình huống độc lập không được gộp thành một “xếp hạng lỗi” chung.

- Với `default-error`, firstObserved và txError đều là ConstraintError của r2.
- Với `throw-handler`, firstObserved vẫn là ConstraintError; txError là AbortError mô phỏng do handler ném lỗi.
- Với `abort-now`, firstObserved là ý định dừng, txError null; các r1–r3 nhận AbortError sau đó chỉ là quá trình drain của lab.
- Với `commit-error`, không có request lỗi trước đó; abort listener giữ thông tin lỗi của transaction.
- Với `skip-duplicate`, firstObserved vẫn chứa lỗi request đã được bỏ qua; outcome vẫn có thể `ok: true`. Vì vậy, không viết điều kiện `firstObserved !== null` để quyết định cả lượt thất bại.

Nếu sản phẩm muốn gọi một field là `primaryFailure`, nó cần quy tắc khác: lỗi nào thực sự khiến mục tiêu nghiệp vụ không đạt, lỗi nào được chấp nhận và lỗi nào chỉ là chẩn đoán phụ. Không đổi tên rồi mặc định có thể suy ra tất cả từ “lỗi đến trước”.

## 6. Theo dõi các đường đi khó mà không suy quá bằng chứng

### 6.1. Một bước success rồi đường abort

Ở ca `default-error`, sau bước đầu tiên, `working` mang tiêu đề mới nhưng `committed` vẫn là bản gốc. Bước thứ hai gặp khóa trùng. Lab ghi lỗi, phát error và bắt đầu rollback. Request cuối đang chờ chưa tự biến mất: bước tiếp theo cho nó một AbortError mô phỏng, sau đó mới có terminal abort.

Cần quan sát cả **thời điểm** và **dữ liệu**. Nếu chỉ kiểm “cuối cùng `ok === false`”, một implementation sai có thể vẫn để bản ghi đã sửa lọt vào committed. Nếu chỉ kiểm committed về gốc, implementation sai có thể resolve outcome từ request error quá sớm mà chưa dọn listener. Hai assertion bảo vệ hai bất biến khác nhau.

Một request từng success không bị viết lại lịch sử thành “chưa bao giờ chạy”. Mảng `requests` giữ khóa `a` của r1. Thứ bị rollback là thay đổi trong transaction, không phải ký ức của logger hay việc JavaScript đã chạy callback. Đây là lý do không dùng `requests.length` để tính số bản ghi đã lưu bền vững.

### 6.2. Một lỗi được bỏ qua vẫn cần một terminal outcome

Ở `skip-duplicate`, error event của r2 bị ngăn hành vi mặc định nhưng vẫn nổi bọt đến tx logger. Request r2 không được thêm vào mảng kết quả thành công. Cảnh báo giữ label r2. Request r3 có thể tiếp tục, sau đó mới có complete.

Chính sách mẫu là “giữ bản có sẵn, không thay nó bằng DTO trùng”. Không có việc đổi `add` thành `put` ngầm. Nếu requirement là nhập một bản ghi phải khớp hoàn toàn với bản có sẵn, cần thêm so sánh và kết quả nghiệp vụ riêng. Mô hình hiện tại không làm so sánh ấy, và không được dùng warning như giấy phép bỏ qua ràng buộc khác.

Cũng không nên tự động retry cùng transaction sau khi nó đã abort. Một transaction kết thúc không trở lại running bằng việc caller thử lại request cũ. Bản thật cần một lượt transaction mới với mục tiêu và điều kiện lặp lại rõ ràng. Bài này không có auto-retry để tránh che mất điểm kết thúc đang cần học.

### 6.3. Vì sao hủy chủ động có txError null?

Một người dùng bấm Dừng không nhất thiết là lỗi lưu trữ. Lab giữ ý định đó trong `firstObserved`, gọi abort mà không truyền một lỗi engine giả và đợi terminal abort. Pending request nhận AbortError không khiến message biến thành “database hỏng”.

Ở API native, `transaction.error` không phải nơi lưu mọi lý do nghiệp vụ tùy ý của app. Cần một biến ngoài transaction để ghi ý định dừng hoặc lỗi setup mà app đang xử lý. Không sửa thuộc tính readonly của transaction, không kỳ vọng có thể truyền tùy ý một reason object vào `IDBTransaction.abort()` như một số API hủy khác.

Khi lượt đã finished, nút Dừng trong demo bị vô hiệu hóa; gọi `run.cancel()` trả false. Đây là guard của API ứng dụng. Không suy rằng native `abort()` cũng trả false ở mọi trạng thái không hợp lệ. Những exception native cần được đọc theo hợp đồng phương thức, không theo facade RAM của bài.

### 6.4. Lỗi commit không cần có request error trước đó

Ca commit lỗi cho cả ba request success. Không có target request thất bại để logger bám vào. Sau bước commit giả thất bại, lab chuyển sang aborting rồi phát abort. Nếu caller chỉ quan sát request hoặc chỉ đợi một event error cụ thể, caller có thể không tạo được kết quả cuối đúng.

Lỗi UnknownError trong fixture được phát cố định từ cờ cấu hình. Nó không đo quota, không ghi đĩa, không mô phỏng crash và không dự đoán một browser sẽ dùng tên lỗi nào trong mọi điều kiện I/O. Điều được kiểm là **kiến trúc quan sát kết quả**, không phải cách tái tạo lỗi thiết bị.

### 6.5. Complete đã xảy ra rồi renderer mới lỗi

Ở ca observer ném lỗi sau complete, app đã nhận terminal thành công và gỡ listener của mình trước khi listener cố ý lỗi được gọi. Lab ghi lỗi đó vào `engineNotes`. Dữ liệu committed không quay về baseline; outcome không đổi thành aborted.

Không nên gộp try/catch cho “lưu và render” rồi báo chung “lưu thất bại” ở catch. Trong bản thật, lưu thành công nhưng UI lỗi có thể cần một thông báo thay thế, telemetry không chứa dữ liệu nhạy cảm hoặc nút tải lại trạng thái. Quyết định tiếp theo phải dựa trên việc lưu đã được xác nhận, không lặp ghi vì mất một lần vẽ.

### 6.6. Callback success cũng có thể gây sự cố

Ca có sẵn tập trung vào error handler, nhưng nguyên tắc không chỉ dành cho error. Nếu một listener request ném exception không được xử lý theo đường nền tảng, transaction có thể bị hủy. Trong code giao diện thật, tránh đưa nhiều công việc dễ lỗi vào callback gắn trực tiếp với request. Tách xử lý có kiểm soát, chuẩn bị dữ liệu trước và công bố kết quả ở tầng phù hợp.

Không có lời hứa “bọc mọi thứ trong catch là transaction sẽ an toàn”. Nếu catch nuốt một lỗi vi phạm bất biến rồi tiếp tục, app có thể commit dữ liệu không đạt yêu cầu của chính mình. Cần chọn rõ: lỗi này được phép tiếp tục hay phải chủ động abort, và bằng chứng nào chứng minh quyết định đó đúng.

## 7. Kiểm thử từ chính mã đã lưu

### 7.1. Bộ assertion công bố

Chạy khối sau trong cùng trang sau khi demo được nạp, hoặc trong một harness chỉ chạy script lõi và có `globalThis.idbOutcomeLesson`. Mỗi ca tạo lượt mới. Không nối factory với IndexedDB thật để “làm test thực tế hơn”; đó là một loại kiểm thử khác và cần môi trường riêng.

Bộ test kiểm cả đường cuối và checkpoint ở giữa. Nó không lấy số assertion làm đại diện cho kiểm thử browser. Một assertion nhỏ đúng hợp đồng thường hữu ích hơn nhiều dòng log không có điều kiện thất bại.

```js
(() => {
  const { createRun, makeLab, choices } = globalThis.idbOutcomeLesson;
  let count = 0;
  function check(value, message) {
    count++;
    if (!value) throw new Error("Assertion " + count + ": " + message);
  }
  const base = [{ id: "a", title: "Gốc" }];
  const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const first = createRun("success");
  check(first.snapshot().outcome === null, "chưa có outcome khi vừa xếp hàng");
  check(first.snapshot().requests.length === 0, "chưa có kết quả request");
  first.step();
  check(first.snapshot().requests.length === 1, "r1 success đã được quan sát");
  check(first.snapshot().outcome === null, "r1 success không chốt cả lượt");
  check(equal(first.snapshot().lab.committed, base), "chưa commit baseline vẫn nguyên");
  check(first.snapshot().lab.working[0].title !== "Gốc", "working đã khác baseline");
  first.drain();
  check(first.snapshot().outcome.ok, "success cuối là complete");
  check(first.snapshot().outcome.committed.length === 3, "ba card trong lab");
  check(first.snapshot().outcome.requests.length === 3, "ba request success");
  check(first.snapshot().outcome.txError === null, "không tx error khi complete");
  const def = createRun("default-error");
  def.step(); def.step();
  check(def.snapshot().lab.state === "aborting", "lỗi mặc định bắt đầu abort");
  check(def.snapshot().outcome === null, "không settle từ request error");
  check(def.snapshot().firstObserved.error.name === "ConstraintError", "giữ bối cảnh lỗi r2");
  def.drain();
  check(!def.snapshot().outcome.ok, "default-error thất bại cả lượt");
  check(equal(def.snapshot().outcome.committed, base), "rollback không lọt ghi của r1");
  check(def.snapshot().outcome.requests.length === 1, "lịch sử r1 không bị xóa");
  check(def.snapshot().outcome.txError.name === "ConstraintError", "tx có lỗi gây abort mặc định");
  const skip = createRun("skip-duplicate"); skip.drain();
  check(skip.snapshot().outcome.ok, "chính sách bỏ qua cho phép complete");
  check(skip.snapshot().outcome.code === "COMMITTED_WITH_SKIP_IN_LAB", "kết quả có warning");
  check(skip.snapshot().outcome.warnings.length === 1, "một lỗi dự kiến được bỏ qua");
  check(skip.snapshot().outcome.requests.length === 2, "request lỗi không biến thành success");
  check(skip.snapshot().outcome.committed.map(x => x.id).join() === "a,c", "giữ a, thêm c, không b");
  check(skip.snapshot().outcome.firstObserved.error.name === "ConstraintError", "firstObserved không quyết định ok");
  check(skip.snapshot().lab.trace.some(x => x.includes("app tx logger") && x.includes("prevented=true")), "preventDefault không chặn nổi bọt");
  const stop = createRun("stop-only"); stop.drain();
  check(!stop.snapshot().outcome.ok, "stopPropagation không cứu transaction");
  check(stop.snapshot().outcome.txError.name === "ConstraintError", "mặc định vẫn dùng lỗi request");
  check(!stop.snapshot().lab.trace.some(x => x.includes("app tx logger: target=r2")), "ancestor không thấy lỗi r2");
  const thrown = createRun("throw-handler"); thrown.drain();
  check(!thrown.snapshot().outcome.ok, "handler ném lỗi thì không complete");
  check(thrown.snapshot().outcome.txError.name === "AbortError", "tx error khác request error");
  check(thrown.snapshot().outcome.firstObserved.error.name === "ConstraintError", "firstObserved vẫn giữ lỗi đã quan sát");
  check(thrown.snapshot().lab.engineNotes.length === 1, "một exception handler được ghi riêng");
  for (const kind of ["abort-now", "abort-after-first", "setup-error"]) {
    const run = createRun(kind); run.drain();
    check(!run.snapshot().outcome.ok, kind + " kết thúc abort");
    check(run.snapshot().outcome.txError === null, kind + " không bịa lỗi engine");
    check(equal(run.snapshot().outcome.committed, base), kind + " giữ baseline");
    check(run.snapshot().outcome.firstObserved.source !== "request", kind + " pending AbortError không đè bối cảnh");
  }
  const after = createRun("abort-after-first"); after.drain();
  check(after.snapshot().outcome.requests.length === 1, "đã success một request vẫn abort được lượt trong lab");
  const commit = createRun("commit-error");
  commit.step(); commit.step(); commit.step();
  check(commit.snapshot().requests.length === 3, "mọi request đã success trước commit lỗi");
  check(commit.snapshot().outcome === null, "ba request tốt vẫn chưa chốt");
  commit.step();
  check(commit.snapshot().lab.state === "aborting", "commit lỗi chuyển sang aborting");
  commit.drain();
  check(!commit.snapshot().outcome.ok, "commit error không báo saved");
  check(commit.snapshot().outcome.txError.name === "UnknownError", "giữ tx error tại commit");
  check(equal(commit.snapshot().outcome.committed, base), "commit lỗi giữ dữ liệu cũ");
  const observer = createRun("complete-listener-error"); observer.drain();
  check(observer.snapshot().outcome.ok, "exception sau complete không rollback");
  check(observer.snapshot().lab.engineNotes[0].phase === "transaction.complete", "lỗi observer có nhãn riêng");
  check(observer.snapshot().outcome.committed.length === 3, "dữ liệu đã chốt còn nguyên");
  for (const kind of Object.keys(choices)) {
    const run = createRun(kind); run.drain();
    check(run.snapshot().settlements === 1, kind + " settle đúng một lần");
    check(run.snapshot().appListeners === 0, kind + " gỡ listener của app");
    check(run.step() === false && run.cancel() === false, kind + " terminal không chạy lại");
  }
  const detached = first.snapshot(); detached.outcome.committed[0].title = "Bản sao";
  check(first.snapshot().outcome.committed[0].title !== "Bản sao", "snapshot không sửa lõi");
  const lab = makeLab();
  const request = lab.enqueue("put", { id: "b", title: "Nhỏ" });
  let pendingName = "";
  try { void request.error; } catch (error) { pendingName = error.name; }
  check(pendingName === "InvalidStateError", "đọc error khi pending bị chặn");
  console.log("PASS", count, "assertions của fixture RAM");
})();
```

### 7.2. Những phép thử bổ sung nên ưu tiên

Bộ test công bố không thay thế việc đọc code. Một regression tốt nhắm vào một giả định dễ sai:

- Bấm dừng sau hai request success: cả hai đã được quan sát nhưng committed cuối vẫn là baseline.
- Gọi `cancel()` hai lần: lần đầu đổi state, lần sau không đổi firstObserved hay thêm outcome.
- Cố sửa object nhận từ `done`: lõi không đổi, giống quy tắc snapshot.
- Gắn listener success có lỗi: lab phải giữ dữ liệu cũ sau abort, không chỉ kiểm có một engine note.
- Gọi `step()` lồng từ listener: guard của lab ngăn việc làm rối scheduler; đó là lỗi điều khiển fixture, không phải tên exception native.
- Sửa một DTO sau khi enqueue: giá trị đã được chụp ở ranh giới nhận request, nên thao tác không đọc một reference đang tiếp tục bị đổi.
- Chạy ca skip rồi sửa chính sách thành bỏ qua mọi lỗi: test cần phát hiện hợp đồng đã bị nới sai, không chỉ đếm một warning.

Tất cả phép thử vẫn dùng tối đa ba id, payload rất nhỏ và một lượt độc lập. Không dùng stress, tăng request vô hạn hoặc làm đầy storage để kiểm “độ chắc”. Các hành vi ấy không giúp chứng minh bất biến của adapter đang học.

### 7.3. Ma trận bằng chứng

| Lớp cần kiểm | Fixture RAM có thể kiểm gì? | Điều chưa được suy ra |
| --- | --- | --- |
| Quyền chốt outcome | App chỉ gán một kết quả từ terminal event | Native engine giao event đúng lịch |
| Bối cảnh lỗi | Pending AbortError không ghi đè intent/setup/request đầu | Nguyên nhân vật lý đầy đủ của lỗi I/O |
| Bỏ qua có chủ đích | Chỉ đúng r2 ConstraintError mới gọi preventDefault | Mọi app đều nên bỏ qua duplicate |
| Rollback trong mô hình | Committed không đổi sau abort ở các checkpoint | Thử crash, durability hoặc khôi phục thiết bị |
| Lan truyền mô phỏng | target/currentTarget và hai cờ có đường riêng | Toàn bộ DOM dispatch/capture/listener semantics |
| UI qua DOM shim | Handler và text output theo snapshot | Rendering, focus, keyboard hoặc assistive technology |
| Parse/compile | Khối code không có lỗi cú pháp trong runtime dùng kiểm | Browser compatibility của mọi engine/version |
| Boundedness | Request, card, trace và bước có giới hạn cố định | Throughput, lượng bộ nhớ hay giới hạn storage thực |

Khi triển khai thật, cần thêm kiểm thử browser với một database thử biệt lập, tự tạo, thuộc phạm vi dự án và có chính sách dọn rõ ràng. Không chuyển demo này sang dữ liệu đang dùng rồi coi kết quả test RAM là giấy phép chạy. Bài hiện tại không thực hiện bước native ấy và không cung cấp một script dọn database thật.

### 7.4. Bằng chứng của bản mã đã lưu

Mã trong Markdown được trích lại và chạy trên **Node v24.24.0** khi soạn bài. Bộ test công bố in **PASS 85 assertions**. Sáu khối JavaScript, gồm cả năm lời giải thực hành, được parse và thực thi; hai script trong HTML được compile. Bộ bổ sung có **114 assertions lõi/biên** và **70 assertions qua DOM/event shim**, đều PASS. Có kiểm riêng Promise done chỉ được quan sát một lần, bản sao không sửa lõi, dừng ở các checkpoint 0–3 request, lỗi callback success, guard bước lồng, giới hạn bốn request và đường nổi bọt qua ba node mô phỏng.

Harness đặt bẫy truy cập các API kho, cookie và primitive mạng; số lần chạm các cổng native đó bằng **0**. Đây là bằng chứng việc test đã giữ trong phạm vi fixture, không phải một phép xác nhận bảo mật toàn diện. DOM shim chỉ có các phần tử, handler và thuộc tính mà UI dùng. Nó không có layout engine, focus, tương tác bàn phím hoặc cây accessibility.

**Chưa kiểm:** IndexedDB native, DOM event dispatch native của các IDB object, lịch task/microtask của trình duyệt, multi-tab, quota, I/O, persistence, durability, crash/restart, CSS/rendering, keyboard và assistive technology. Không có request mạng, database thật hoặc dữ liệu của người dùng được dùng trong bước kiểm. Giữ nguyên nhãn này khi dùng số assertion để tóm tắt bài; không rút gọn thành “đã test trình duyệt”.

### 7.5. Kiểm duyệt độc lập Phase 2

Bản Markdown được trích mã và kiểm lại độc lập trên **Node v24.24.0**. Bộ công bố vẫn in **PASS 85 assertions**; bộ độc lập có **304 assertions lõi/biên** và **70 assertions DOM/event shim**, đều PASS. Tám đơn vị JavaScript/script được compile; cả năm lời giải thực hành thực thi thành công. Có kiểm riêng các checkpoint dừng 0–3 request, bản sao trả qua Promise, request còn pending, thứ tự target/currentTarget, stopPropagation không dừng listener cùng node, lỗi listener ở request/transaction/connection, pending error không làm sống lại lượt đã hủy, guard bước lồng và giới hạn request. Bẫy truy cập kho, cookie và primitive mạng ghi nhận **0** lần chạm.

Đối chiếu nguồn sơ cấp độc lập gồm W3C IndexedDB về phát success/error, abort và commit; WHATWG DOM về cờ ngăn mặc định và cờ dừng lan truyền. Các kiểm chứng này giữ nguyên giới hạn ở mục 7.3–7.4: mô hình RAM không chứng minh dispatch, lịch task, độ bền hay hành vi IndexedDB native. Không có database, request mạng hoặc dữ liệu người dùng nào được dùng; toàn bộ tám fenced block gốc được giữ nguyên byte.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần tìm | Cách sửa kiểm chứng được |
| --- | --- | --- |
| UI báo lưu sau r1 | Gộp request success với commit cả lượt | Đặt outcome null ở checkpoint sau r1; chờ complete |
| Logger thấy error là reject cả lượt | Dùng quan sát lỗi làm terminal observer | Chỉ ghi trace trong tx error; kiểm ca skip vẫn complete |
| Không có log tx nên tưởng không lỗi | stopPropagation che ancestor nhưng không ngăn mặc định | Kiểm state/abort và defaultPrevented riêng |
| Gọi preventDefault ở mọi error | Không có chính sách nghiệp vụ cho lỗi được bỏ qua | Guard label, loại lỗi và trạng thái; ngoài guard để lỗi đi theo đường mặc định |
| Request trùng được ghi thành success | Nhầm bỏ qua với sửa kết quả của request | Giữ warning; requests thành công không chứa request lỗi |
| Lỗi r2 bị thay bằng AbortError r3 | Lấy lỗi đến sau làm lý do chính | firstObserved write-once, phân biệt drain sau abort |
| Hủy chủ động báo database hỏng | Tạo một lỗi engine để giải thích ý định người dùng | Lưu intent riêng; cho phép txError null |
| Catch setup rồi trả ngay đã hủy | Chưa quan sát pending request và terminal abort | Tạo observer trước setup, request abort rồi chờ terminal |
| Tất cả request tốt nhưng ghi vẫn thất bại | Không theo dõi bước commit | Thêm fixture commit-error, quan sát abort không cần request error trước |
| Renderer lỗi làm outcome đổi về abort | Gộp lỗi báo cáo với trạng thái đã commit | Kết quả lưu bất biến; lỗi observer nằm ở kênh chẩn đoán khác |
| Lượt kết thúc mà listener còn giữ closure | Cleanup thiếu một terminal branch | Dùng một danh sách unsubscribe và kiểm appListeners về 0 |
| Promise fulfill bị diễn giải thành thành công | Caller không đọc hợp đồng outcome | Kiểm outcome.ok; không dựa vào việc await không ném lỗi |

Bảng trên là những lỗi thiết kế có thể quan sát bằng fixture. Nó không phải danh sách đầy đủ mọi lỗi IndexedDB. Khi gặp một tên exception native, hãy đọc điều kiện gây lỗi của đúng phương thức và state hiện tại; không gán luôn vào nhánh gần giống trong lab.

## Bài thực hành

Mỗi bài độc lập, dùng fixture mới hoặc factory RAM có sẵn. Không thêm dữ liệu cá nhân, không gọi IndexedDB hoặc storage thật, không mở mạng và không tăng giới hạn để thử sức chịu tải. Viết dự đoán trước khi chạy. Đáp án đưa ra một cách kiểm, không phải yêu cầu mọi ứng dụng có cùng tên biến hoặc code kết quả.

### Bài 1. Một request đã thành công, nhưng quyền báo lưu ở đâu?

Tạo ca `success`, thực hiện đúng hai bước. Viết `inspectBeforeCommit()` trả ba trường: số request success, có outcome chưa và id trong committed. Sau đó chạy hết và trả outcome cuối. Dự đoán giá trị trước khi viết assertion.

<details>
<summary>Mở đáp án Bài 1 và giải thích</summary>

```js
function inspectBeforeCommit() {
  const run = idbOutcomeLesson.createRun("success");
  run.step(); run.step();
  const before = run.snapshot();
  const observed = {
    requestSuccesses: before.requests.length,
    hasOutcome: before.outcome !== null,
    committedIds: before.lab.committed.map(row => row.id).join()
  };
  if (observed.requestSuccesses !== 2 || observed.hasOutcome || observed.committedIds !== "a") {
    throw new Error("Checkpoint trước commit không đúng");
  }
  run.drain();
  if (!run.snapshot().outcome.ok) throw new Error("Fixture success chưa complete");
  return { before: observed, after: run.snapshot().outcome };
}
inspectBeforeCommit();
```

Trước commit, observed phải là 2, false, `a`. Mảng `requests` kể về kết quả đã trả, còn committed thuộc điểm chốt của cả lượt. Ngay cả sau request thứ ba success, vẫn cần bước commit của lab. Không dùng độ dài mảng requests như biên nhận lưu.

</details>

### Bài 2. Một lỗi nổi bọt, hai kết quả cuối khác nhau

So sánh `default-error`, `skip-duplicate` và `stop-only`. Viết bảng RAM gồm ok, tên txError và liệu trace có dòng logger `target=r2` hay không. Chứng minh có lỗi được logger nhìn thấy nhưng lượt thành công, và có lượt thất bại dù logger không nhìn thấy r2.

<details>
<summary>Mở đáp án Bài 2 và giải thích</summary>

```js
function compareErrorPaths() {
  const rows = ["default-error", "skip-duplicate", "stop-only"].map(kind => {
    const run = idbOutcomeLesson.createRun(kind); run.drain();
    const s = run.snapshot();
    return { kind, ok: s.outcome.ok, txError: s.outcome.txError?.name || null,
      r2AtTx: s.lab.trace.some(line => line.includes("app tx logger: target=r2")) };
  });
  if (rows[0].ok || rows[0].txError !== "ConstraintError" || !rows[0].r2AtTx) throw new Error("Mặc định sai");
  if (!rows[1].ok || rows[1].txError !== null || !rows[1].r2AtTx) throw new Error("Bỏ qua sai");
  if (rows[2].ok || rows[2].txError !== "ConstraintError" || rows[2].r2AtTx) throw new Error("Chặn lan truyền sai");
  return rows;
}
compareErrorPaths();
```

Ca skip ngăn mặc định, không ngăn nổi bọt. Ca stop làm điều ngược lại. Logger và terminal outcome thuộc hai nguồn bằng chứng khác nhau. Bảng này không chứng minh việc bỏ qua mọi duplicate là đúng nghiệp vụ; nó chỉ chứng minh chính sách hẹp của fixture hoạt động như đã mô tả.

</details>

### Bài 3. Bảo toàn bối cảnh khi pending request bị hủy

Với `abort-now` và `setup-error`, kiểm rằng txError null, firstObserved không bị đổi thành lỗi request và settlements bằng 1. Sau khi hoàn tất, sửa bản sao nhận từ snapshot rồi đọc lại để kiểm lõi không đổi.

<details>
<summary>Mở đáp án Bài 3 và giải thích</summary>

```js
function inspectAbortContext() {
  return ["abort-now", "setup-error"].map(kind => {
    const run = idbOutcomeLesson.createRun(kind); run.drain();
    const a = run.snapshot();
    const expected = kind === "abort-now" ? "user-intent" : "setup";
    if (a.outcome.ok || a.outcome.txError !== null || a.outcome.firstObserved.source !== expected) {
      throw new Error("Mất bối cảnh trước quá trình drain");
    }
    if (a.settlements !== 1 || a.appListeners !== 0) throw new Error("Kết thúc hoặc cleanup sai");
    a.outcome.firstObserved.source = "đã sửa bản sao";
    if (run.snapshot().outcome.firstObserved.source !== expected) throw new Error("Lộ state nội bộ");
    return { kind, first: run.snapshot().outcome.firstObserved };
  });
}
inspectAbortContext();
```

`AbortError` ở các request chưa chạy không được dùng để thay thế ý định dừng hoặc lỗi setup. Null ở txError không có nghĩa không xảy ra abort; đó là dữ kiện riêng của đường hủy. Quyền sửa object trả về cũng không phải quyền sửa kết quả nội bộ.

</details>

### Bài 4. Chặn một mutation “tối ưu hóa” sai

Một người sửa code để gọi `finish(true)` ngay sau success của request cuối, vì cho rằng không còn request thì đã xong. Không cần sửa core để kiểm nguy cơ. Viết test từ fixture `commit-error` thể hiện checkpoint mọi request success nhưng outcome vẫn null, rồi kiểm outcome cuối là abort và committed giữ baseline.

<details>
<summary>Mở đáp án Bài 4 và giải thích</summary>

```js
function rejectPrematureCompletion() {
  const run = idbOutcomeLesson.createRun("commit-error");
  run.step(); run.step(); run.step();
  const checkpoint = run.snapshot();
  if (checkpoint.requests.length !== 3 || checkpoint.outcome !== null) {
    throw new Error("Mutation chốt sớm từ request cuối bị phát hiện");
  }
  run.drain();
  const final = run.snapshot();
  if (final.outcome.ok || final.outcome.txError?.name !== "UnknownError" ||
      final.outcome.committed.length !== 1 || final.outcome.committed[0].title !== "Gốc") {
    throw new Error("Không bảo toàn kết quả khi commit lỗi");
  }
  return final.outcome;
}
rejectPrematureCompletion();
```

Nếu mutation xuất hiện, assertion outcome null ở checkpoint sẽ bắt nó, không cần chờ đến khi một hệ thống thật gặp lỗi I/O. Không đổi fixture thành phép thử quota hoặc ghi đĩa; điều cần kiểm là quyền chốt kết quả, không phải khả năng tạo lỗi thiết bị.

</details>

### Bài 5. Lỗi thông báo không viết lại lịch sử commit

So sánh `throw-handler` với `complete-listener-error`. Cả hai đều có một engine note, nhưng một ca abort và một ca complete. Viết `classifyCallbackFailure()` trả `{ kind, ok, phase, txError }` và kiểm phân biệt ấy.

<details>
<summary>Mở đáp án Bài 5 và giải thích</summary>

```js
function classifyCallbackFailure() {
  const rows = ["throw-handler", "complete-listener-error"].map(kind => {
    const run = idbOutcomeLesson.createRun(kind); run.drain();
    const s = run.snapshot();
    if (s.lab.engineNotes.length !== 1) throw new Error("Fixture phải có một note");
    return { kind, ok: s.outcome.ok, phase: s.lab.engineNotes[0].phase,
      txError: s.outcome.txError?.name || null };
  });
  if (rows[0].ok || rows[0].phase !== "request.error" || rows[0].txError !== "AbortError") {
    throw new Error("Lỗi request handler phân loại sai");
  }
  if (!rows[1].ok || rows[1].phase !== "transaction.complete" || rows[1].txError !== null) {
    throw new Error("Lỗi sau complete bị nhầm với rollback");
  }
  return rows;
}
classifyCallbackFailure();
```

Số lượng exception không quyết định trạng thái lưu. Thời điểm và trách nhiệm của callback mới quyết định cách xử lý. Một lỗi hiển thị sau commit cần được báo cáo, nhưng không được làm app gửi lại ghi một cách vô điều kiện hoặc hứa rằng dữ liệu cũ đã được phục hồi.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `transaction.onerror` được gọi chưa đủ để reject kết quả cả lượt?
2. `preventDefault()` làm request lỗi trở thành request success hay chỉ thay đổi một quyết định tiếp theo?
3. Vì sao stopPropagation có thể làm logger im lặng nhưng lượt vẫn abort?
4. Khi mọi request đã success, lớp quan sát nào còn thiếu nếu chưa có complete?
5. Vì sao txError null không đồng nghĩa với “lượt không bị hủy”?
6. Vì sao firstObserved có thể không null trong một outcome ok, và vì sao không nên gọi nó là nguyên nhân vật lý chắc chắn?

<details>
<summary>Mở đáp án và giải thích Câu 1–6</summary>

1. Error có thể nổi bọt từ request; app có thể đã chấp nhận một lỗi dự kiến bằng chính sách hẹp. Kết quả cả lượt phải đến từ terminal event, không từ nơi logger đứng.
2. Request vẫn thất bại. Việc ngăn mặc định không sửa result, không chạy lại operation và không bảo đảm transaction sẽ thành công ở các bước còn lại.
3. Hai cờ điều khiển hai trách nhiệm khác nhau. Dừng lan truyền không đặt cờ ngăn hành vi mặc định, nên một logger không nhìn thấy không chứng minh không có lỗi.
4. Cần quan sát điểm commit của transaction. Ca commit-error cho ba request tốt nhưng sau đó abort; request cuối không có thẩm quyền chốt cả lượt.
5. Hủy chủ động không nhất thiết mang một lỗi engine trong transaction.error. App nên giữ ý định riêng và vẫn đợi abort, không bịa một lỗi lưu trữ.
6. Ca skip giữ lỗi request đã được bỏ qua để giải thích warning. Đó là lịch sử quan sát của app trong một hợp đồng hẹp, không phải kiến thức toàn bộ về thứ tự hoặc nguyên nhân bên trong engine.

</details>

## Checklist trước khi xuất bản

- [ ] Terminal observer được tạo trước khi xếp request hoặc chạy setup có thể ném lỗi.
- [ ] Tên biến và thông điệp phân biệt request result, working, committed và outcome cả lượt.
- [ ] Có checkpoint request success nhưng outcome vẫn null, kể cả sau request cuối.
- [ ] Error listener ở transaction không tự quyết định thất bại chỉ vì được gọi.
- [ ] Mọi lời gọi preventDefault có guard rõ và chính sách nghiệp vụ cho phép bỏ qua.
- [ ] Không dùng stopPropagation như một cách cứu transaction hoặc che lỗi khỏi kết quả.
- [ ] Pending AbortError không ghi đè ý định dừng, lỗi setup hoặc bối cảnh request đã giữ.
- [ ] Chấp nhận transaction.error có thể null ở hủy chủ động, không nhầm với không abort.
- [ ] Cả complete và abort đi qua cùng một cổng settlement và cleanup của app.
- [ ] Lỗi observer sau complete không làm đổi outcome hoặc tự động ghi lại.
- [ ] Snapshot trả cho caller không cho phép sửa state nội bộ của lab.
- [ ] Báo cáo test ghi rõ RAM/Node/shim và những mục native chưa được kiểm.

## Tổng kết

Một thiết kế xử lý lỗi rõ ràng không cần tất cả sự kiện nói cùng một điều. Request kể về một operation, logger kể về điều app quan sát, transaction kể về điểm kết thúc của cả lượt, còn UI kể cho người dùng biết kết quả ấy. Lỗi xuất hiện khi một tầng nhận thay quyền của tầng khác: request báo success thay cho commit, error logger báo thất bại thay cho abort, hoặc renderer báo lỗi rồi viết lại lịch sử lưu.

Giữ những quyền đó tách biệt giúp kiểm thử nhỏ có giá trị. Ca duplicate cho thấy khả năng tiếp tục có chủ đích; ca stop-only tách lan truyền khỏi mặc định; ca abort-now và setup-error bảo vệ bối cảnh; ca commit-error bắt lỗi chốt sớm; ca observer lỗi sau complete bảo vệ kết quả đã xác nhận. Tất cả chỉ dùng dữ liệu tổng hợp trong RAM, không cần chạm vào một database hay quota thật.

Bước tiếp theo khi đưa ý tưởng vào sản phẩm là kiểm riêng adapter native trong một môi trường thử có giới hạn rõ. Không dùng số assertion của lab như bằng chứng đã kiểm browser, event loop, durability hoặc khả năng truy cập. Chất lượng của báo cáo nằm ở việc nói chính xác điều đã chứng minh, và không hứa những điều thí nghiệm chưa chạm tới.

## Tài liệu tham khảo

Nguồn sơ cấp và tài liệu API chính thức được đối chiếu khi soạn ngày **17-12-2026**. IndexedDB 3.0 ở bản Editor’s Draft; đọc trạng thái tài liệu khi triển khai. Tên fixture, giới hạn dữ liệu, MiniNode, lịch bước và hình dạng outcome là thiết kế học tập riêng, không phải yêu cầu chuẩn.

1. [W3C IndexedDB: IDBRequest](https://w3c.github.io/IndexedDB/#request-api): thuộc tính và thời điểm quan sát kết quả request.
2. [W3C IndexedDB: IDBTransaction](https://w3c.github.io/IndexedDB/#transaction-api): error, abort, commit và các sự kiện của transaction.
3. [W3C IndexedDB: phát error event](https://w3c.github.io/IndexedDB/#fire-an-error-event): điều kiện hủy mặc định và exception từ listener; cần đọc cùng state của transaction.
4. [W3C IndexedDB: abort transaction](https://w3c.github.io/IndexedDB/#abort-transaction): rollback, request đang chờ và sự kiện kết thúc hủy.
5. [W3C IndexedDB: commit transaction](https://w3c.github.io/IndexedDB/#commit-transaction): điểm xác nhận complete khác với kết quả request.
6. [WHATWG DOM: Event](https://dom.spec.whatwg.org/#interface-event): target/currentTarget, lan truyền và ngăn hành vi mặc định là các khái niệm riêng.
7. [WHATWG HTML: event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): nền tảng task/event mà nút Bước kế của fixture không thay thế.
8. [ECMAScript: Promise objects](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise-objects): Promise settlement và hợp đồng giá trị trả về; fulfillment của wrapper không tự mang nghĩa nghiệp vụ lưu thành công.
