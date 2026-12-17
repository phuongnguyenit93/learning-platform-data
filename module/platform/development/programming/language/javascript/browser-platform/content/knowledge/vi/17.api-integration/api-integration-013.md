# Xử lý phiên hết hạn và phối hợp làm mới phiên

> **Trọng tâm bài học:** Phối hợp các lượt đọc khi cùng gặp dấu hiệu phiên hết hạn mà không tạo nhiều công việc làm mới hoặc công bố kết quả của vòng đời cũ. **Nguyên tắc cốt lõi:** Tách vé phiên, quyền hủy của người chờ và quyền công bố của panel; chỉ phục hồi hữu hạn theo hợp đồng, còn kết quả không xác nhận được phải dừng bảo thủ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt dấu hiệu HTTP với kết luận nghiệp vụ về phiên.
- Điều phối nhiều người chờ qua một công việc làm mới đang chạy.
- Tách hủy một lượt đọc khỏi hủy công việc dùng chung.
- Dùng một mốc vòng đời và một phiên bản để từ chối kết quả cũ.
- Giới hạn mỗi lượt đọc chỉ được gửi lại một lần trong mô hình đã biết.
- Đưa giao diện về trạng thái cần xác nhận phiên mà không tự thực hiện đăng nhập hay lặp vô hạn.

Một trang có hai vùng cùng đọc dữ liệu. Cả hai nhận được dấu hiệu phiên không còn được chấp nhận. Nếu mỗi vùng tự làm mới rồi tự gửi lại, ứng dụng dễ tạo hai lượt làm mới, cập nhật trạng thái ngược thứ tự hoặc hiển thị dữ liệu của một phiên đã kết thúc.

Vấn đề của bài không phải lấy hay lưu thông tin đăng nhập. Ta tập trung vào **quyền chuyển trạng thái**: ai được bắt đầu công việc dùng chung, ai được chờ, khi nào phải dừng và vì sao kết quả đến muộn không được khôi phục một phiên cũ.

Phòng thực hành chỉ dùng danh mục giả chỉ đọc, các nhãn `ready`, `refreshing`, `sign-in-required` và số phiên bản tưởng tượng. Không có tài khoản, token, cookie, mật khẩu, lưu trữ bền vững hoặc lời gọi mạng. Nút kết thúc phiên chỉ đổi mô hình trong bộ nhớ; bài không triển khai đăng nhập hay đăng xuất thật.

## 1. Bối cảnh và kiến thức cần có

Bạn cần biết Promise, `async`/`await`, `Response`, cách đọc body và `AbortController`. Bài không yêu cầu thư viện hay dịch vụ ngoài.

### Ba nhãn điều phối không thay thế nhau

| Giá trị | Câu hỏi nó trả lời trong bài |
| --- | --- |
| `epoch` | Công việc có thuộc cùng vòng đời phiên của trang không? |
| `version` | Trong vòng đời ấy, trạng thái đã được làm mới bao nhiêu bước? |
| `jobId` của panel | Kết quả có còn thuộc ý định đọc mới nhất ở vùng giao diện này không? |

Các con số này **không phải bằng chứng xác thực**. Máy chủ thật không được tin một số do JavaScript tự đặt để quyết định quyền truy cập. Trong demo chúng chỉ là nhãn điều phối nội bộ.

## 2. Không biến mọi lỗi thành “phiên hết hạn”

RFC 9110 mô tả 401 là yêu cầu thiếu thông tin xác thực hợp lệ cho tài nguyên; phản hồi 401 của máy chủ phải có challenge thích hợp trong `WWW-Authenticate`. 403 là máy chủ hiểu nhưng từ chối thực hiện. Hai mã này không tự quy định một API làm mới phiên. [RFC 9110, 15.5.2 và 15.5.4](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2).

Trong sản phẩm, chỉ chọn nhánh làm mới khi **hợp đồng của hệ thống** cho biết dấu hiệu nào có thể phục hồi bằng cơ chế ấy. Không đọc chữ trong thông báo lỗi bất kỳ rồi suy ra nguyên nhân.

| Quan sát | Quyết định của phòng thực hành | Điều không được kết luận |
| --- | --- | --- |
| `Response.status === 401` ở lần đọc đầu | Cho phép tối đa một vòng điều phối làm mới | Mọi 401 trên Internet đều cần cùng một cách xử lý |
| 403 | Dừng với nhãn không được phép; không làm mới | Làm mới nhiều lần sẽ tạo thêm quyền |
| 503 hoặc lỗi đọc body | Báo lỗi đúng tầng; không đổi thành hết hạn phiên | Phiên chắc chắn không còn hợp lệ |
| Làm mới bị từ chối theo fixture | Chuyển sang `sign-in-required` | Người dùng đã đăng nhập lại |
| Làm mới không xác nhận được hoặc quá ngân sách | Dừng bảo thủ với nguyên nhân `unconfirmed` | Đã chứng minh máy chủ từ chối phiên |
| Đọc lại vẫn 401 | Kết thúc vòng tự phục hồi | Nên tiếp tục đệ quy làm mới |

Ở API Fetch, nhận phản hồi và đọc xong body là hai bước khác nhau. HTTP không thành công vẫn có thể được biểu diễn bằng `Response`; một rejection không đủ để kết luận nguyên nhân hạ tầng. Đây là lý do bộ đọc của bài kiểm tra riêng status, body và schema. [WHATWG Fetch, Fetch methods và Body mixin](https://fetch.spec.whatwg.org/#fetch-method).

Demo tạo `Response` tổng hợp để kiểm tra consumer, không đóng vai máy chủ HTTP. Các mã giả và body nhỏ không chứng minh một hệ thống thật đã phát challenge, thực thi quyền hay vận chuyển dữ liệu.

## 3. Chốt các bất biến trước khi viết bộ điều phối

### 3.1. Một công việc làm mới cho một mốc phiên bản

Khi hai lần đọc cùng quan sát phiên bản 1, cả hai có thể nhận 401. Người đến trước tạo một `flight`; người đến sau chờ cùng Promise. Sau thành công, cả hai nhận vé phiên bản 2, không nhận bản sao của một bí mật.

Tình huống tinh tế hơn: 401 của người thứ hai đến sau khi người thứ nhất đã làm mới xong. So sánh `observed.version` với phiên bản hiện tại cho biết chỉ cần dùng phiên bản mới, không khởi động thêm một lượt làm mới từ dấu hiệu cũ.

### 3.2. Hủy người chờ không hủy tất cả

Panel A có thể không còn cần kết quả. Nó hủy **việc chờ của A**. Panel B vẫn được phép chờ công việc dùng chung. Vì thế signal của A không được dùng làm signal sở hữu duy nhất của `flight`.

Công việc dùng chung có ngân sách riêng. Mô hình này tiếp tục nó khi không còn người chờ, nhưng tối đa tới ngân sách đã đặt; không mở vòng thử lại nền. Chính sách “hết người chờ thì dừng” cũng có thể hợp lý, song cần đếm người chờ và điều phối riêng, không chỉ truyền signal của người gọi đầu tiên.

`AbortController` thông báo yêu cầu hủy tới hoạt động có tham gia giao thức signal; nó không tự thu hồi quyền công bố kết quả trong mã ứng dụng. Bài kiểm tra thêm vé và quyền sở hữu sau các điểm chờ. [WHATWG DOM, Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities).

### 3.3. Kết thúc phiên phải thu hồi cả kết quả đang bay

Một lượt làm mới có thể hoàn tất sau khi người dùng kết thúc mô hình phiên. Kết quả đó không được đổi `sign-in-required` thành `ready`. Tăng `epoch`, từ chối flight đang chờ và chỉ chấp nhận kết quả còn cùng mốc là ba phần của việc thu hồi.

Đổi trạng thái trong bộ nhớ không chứng minh phiên phía dịch vụ đã bị thu hồi. Demo không xử lý phần dịch vụ ấy.

### 3.4. Không phát lại tùy ý

`readCatalog()` là thao tác chỉ đọc trên dữ liệu cố định. Nó thử tối đa hai lần đọc: lần đầu và nhiều nhất một lần sau làm mới. Không có hàm wrapper nhận callback bất kỳ để tự thực hiện lại tác vụ.

Với một thao tác ghi, mất phản hồi và chưa thực hiện là hai điều khác nhau. Không áp dụng cơ chế đọc lại của bài vào lưu biểu mẫu, đặt hàng hay thao tác có tác động thật. Thiết kế đó cần hợp đồng riêng về ý định, kết quả chưa xác định và chống trùng.

### Sơ đồ quyền chuyển trạng thái

Đây là đường điều phối của **mô hình đóng**, không phải giao thức xác thực. Mọi nhánh đọc chỉ gọi source cục bộ; nhánh lỗi trong sơ đồ giữ đúng lớp lỗi, không tự thử lại.

```mermaid
flowchart TD
  A["Ý định đọc mới của panel"] --> B["forRead lấy vé hoặc chờ flight hiện có"]
  B -->|Phiên đã kết thúc| Z["Không công bố kết quả cũ"]
  B --> C["Đọc danh mục lần đầu"]
  C --> D{"Status là 401?"}
  D -->|Không| P{"Status đúng hợp đồng 200?"}
  D -->|Có| E{"Cùng epoch và version không vượt hiện tại?"}
  E -->|Không| Z
  E -->|Có| G{"Đã có flight dùng chung?"}
  G -->|Có| H["Chờ flight với signal riêng"]
  G -->|Không| F{"Version hiện tại mới hơn quan sát?"}
  F -->|Có| K["Dùng vé phiên bản mới"]
  F -->|Không| I["Lắp một flight và ngân sách riêng"]
  I --> H
  H --> J{"Kết quả đúng kiểu và còn quyền chuyển trạng thái?"}
  J -->|Có| K
  J -->|Lỗi của flight hiện tại| L["Dừng sign-in-required với cause đúng bằng chứng"]
  J -->|Vòng đời đã đổi| Z
  K --> M["Đọc lại đúng một lần"]
  M --> N{"Vẫn 401?"}
  N -->|Có| L
  N -->|Không| P
  P -->|Không| O["Giữ lỗi FORBIDDEN hoặc HTTP; không làm mới"]
  P -->|Có| Q{"Media, body, JSON và schema đạt?"}
  Q -->|Không| R["Báo lỗi dữ liệu đúng tầng"]
  Q -->|Có| S{"Vé usable và panel vẫn sở hữu job?"}
  S -->|Không| Z
  S -->|Có| T["Công bố danh mục đã kiểm tra"]
  H -.-> U["Người chờ phát hủy riêng"]
  U --> V["Từ chối lượt chờ; không hủy flight của người khác"]
```

Nhánh dùng version mới áp dụng khi không còn flight phải chờ; mã vẫn ưu tiên tham gia flight hiện tại trước khi xét dấu hiệu cũ. Việc kết thúc mô hình có thể xảy ra ở bất kỳ điểm chờ nào, nên kiểm tra epoch và quyền panel vẫn phải nằm sát ranh giới công bố.

## 4. Hợp đồng của phòng thực hành

Trang có hai panel A/B. Mỗi panel được đọc hoặc hủy độc lập. Nút “Đọc cả hai” khởi động hai lượt trong cùng một hành động để quan sát gộp công việc. “Giao kết quả làm mới” chỉ hoàn tất Promise cục bộ đang chờ, không gọi dịch vụ.

| Fixture | Lần đọc ở phiên bản 1 | Khi giao làm mới | Đọc ở phiên bản 2 |
| --- | --- | --- | --- |
| `recover` | 401 | `{ nextVersion: 2 }` | Hai khóa học hợp lệ |
| `denied` | 401 | Từ chối có nhãn `REFRESH_DENIED` | Không được đọc tiếp |
| `unavailable` | 401 | Rejection không xác nhận được | Không được đọc tiếp |
| `bad-refresh` | 401 | Sai kiểu: `nextVersion` là chuỗi | Không được đọc tiếp |
| `second-401` | 401 | Phiên bản 2 hợp lệ | Vẫn 401; dừng phục hồi |
| `forbidden` | 403 | Không có flight để giao | Không áp dụng |
| `bad-data` | 401 | Phiên bản 2 hợp lệ | HTTP 200 nhưng danh mục sai schema |

Ngân sách flight mặc định là **10 giây theo timer của môi trường**. Đây là thời hạn chờ của demo, không phải tuổi phiên. Callback timer có thể chạy muộn; bài không hứa chính xác thời gian thực. Bộ kiểm thử dùng đồng hồ giả để chọn nhánh một cách xác định, không chờ 10 giây.

**Giới hạn đóng:** bảy fixture, hai panel, tối đa một flight, mỗi lượt đọc tối đa hai lần gọi source, hai hàng dữ liệu, không cache và không người dùng thật. Đặt lại fixture sẽ kết thúc mô hình cũ, hủy người chờ, dọn Promise nguồn đang treo rồi tạo thế giới mới.

## 5. Ví dụ hoàn chỉnh: hai panel và một flight làm mới

**Hành trình nghiệm thu đầu-cuối:** đặt lại `recover`, bấm Đọc cả hai rồi chờ thấy `reads: 2`, `refreshes: 1`, `pending: true`; bấm Giao kết quả làm mới. Kết quả cần đạt là hai panel cùng hiện hai khóa học, `reads: 4`, `refreshes: 1`, `ready/version 2`. Đối chiếu thêm ca Hủy A trước khi giao: A không hiện hàng, B vẫn có hai hàng và chỉ có ba lần đọc. Đây là đầu vào và kết quả mong đợi của fixture, không phải báo cáo đã thao tác trên trình duyệt thật.

Lưu toàn bộ khối sau vào một tệp HTML rồi mở bằng trình duyệt có `Response`, `EventTarget`, `AbortController` và `async`/`await`. Không cần máy chủ, thư viện hoặc kết nối mạng. Nút “Tự kiểm tra core” tạo các thế giới thử riêng, không sử dụng hay sửa panel đang xem.

```html
<!doctype html>
<html lang="vi">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'; object-src 'none'; base-uri 'none'">
<title>Phối hợp phiên giả lập ngoại tuyến</title>
<style>
  body { font: 16px/1.55 system-ui, sans-serif; max-width: 64rem; margin: 2rem auto; padding: 0 1rem; }
  button, select { font: inherit; padding: .45rem; margin: .2rem; }
  button:focus-visible, select:focus-visible { outline: 3px solid #174bb7; outline-offset: 3px; }
  .panels { display: grid; grid-template-columns: repeat(auto-fit, minmax(16rem, 1fr)); gap: 1rem; }
  section { border: 1px solid #777; padding: 1rem; border-radius: .4rem; }
  pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f4f8; padding: .8rem; }
  .notice { border-left: .35rem solid #174bb7; padding-left: .7rem; }
</style>
<h1>Hai vùng đọc, một việc làm mới</h1>
<p class="notice">Chỉ là mô hình ngoại tuyến. Không có đăng nhập, cookie, token hay gửi dữ liệu.</p>
<label for="profile">Tình huống:</label>
<select id="profile">
  <option value="recover">Làm mới thành công</option>
  <option value="denied">Làm mới bị từ chối</option>
  <option value="unavailable">Không xác nhận được làm mới</option>
  <option value="bad-refresh">Kết quả làm mới sai hợp đồng</option>
  <option value="second-401">Đọc lại vẫn 401</option>
  <option value="forbidden">403, không làm mới</option>
  <option value="bad-data">Dữ liệu sai sau làm mới</option>
</select>
<button id="reset" type="button">Đặt lại fixture</button>
<button id="both" type="button">Đọc cả hai</button>
<button id="deliver" type="button">Giao kết quả làm mới</button>
<button id="end" type="button">Kết thúc mô hình phiên</button>
<p id="session-note" role="status" aria-atomic="true"></p>
<pre id="session-data"></pre>
<div class="panels">
  <section aria-labelledby="title-a">
    <h2 id="title-a">Panel A</h2>
    <button id="load-a" type="button">Đọc A</button>
    <button id="cancel-a" type="button">Hủy lượt A</button>
    <p id="note-a" role="status" aria-atomic="true"></p>
    <ul id="rows-a"></ul>
  </section>
  <section aria-labelledby="title-b">
    <h2 id="title-b">Panel B</h2>
    <button id="load-b" type="button">Đọc B</button>
    <button id="cancel-b" type="button">Hủy lượt B</button>
    <p id="note-b" role="status" aria-atomic="true"></p>
    <ul id="rows-b"></ul>
  </section>
</div>
<button id="checks" type="button">Tự kiểm tra core</button>
<pre id="check-result" role="status" aria-atomic="true">Chưa chạy.</pre>
<script>
"use strict";

class SessionFault extends Error {
  constructor(code) { super(code); this.name = "SessionFault"; this.code = code; }
}
function abortReason(signal) {
  return signal.reason ?? new DOMException("Đã hủy", "AbortError");
}
function checkAbort(signal) {
  if (signal?.aborted) throw abortReason(signal);
}
// Người chờ được hủy riêng; Promise dùng chung vẫn có handler tiêu thụ kết quả.
function waitWithSignal(promise, signal) {
  return new Promise((resolve, reject) => {
    let done = false;
    const finish = (fn, value) => {
      if (done) return;
      done = true;
      signal?.removeEventListener("abort", onAbort);
      fn(value);
    };
    const onAbort = () => finish(reject, abortReason(signal));
    Promise.resolve(promise).then(
      value => finish(resolve, value),
      error => finish(reject, error)
    );
    if (signal?.aborted) { onAbort(); return; }
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

function createSessionCoordinator({ refresh, timeoutMs = 10000, timers = globalThis }) {
  if (typeof refresh !== "function" || !Number.isInteger(timeoutMs) || timeoutMs < 1) {
    throw new TypeError("Cấu hình coordinator không hợp lệ");
  }
  const events = new EventTarget();
  let state = Object.freeze({ kind: "ready", epoch: 1, version: 1, cause: null });
  let flight = null;
  const snapshot = () => ({ ...state });
  const ticket = () => Object.freeze({ epoch: state.epoch, version: state.version });
  function change(next) {
    state = Object.freeze(next);
    events.dispatchEvent(new Event("change"));
  }
  function assertScope(value) {
    if (value.epoch !== state.epoch) throw new SessionFault("STALE_SCOPE");
    if (state.kind === "sign-in-required") throw new SessionFault("SIGN_IN_REQUIRED");
  }
  function assertUsable(value) {
    assertScope(value);
    if (state.kind !== "ready" || value.version !== state.version) {
      throw new SessionFault("STALE_TICKET");
    }
  }
  function retire(cause) {
    const old = flight;
    flight = null;
    change({ kind: "sign-in-required", epoch: state.epoch + 1, version: 0, cause });
    old?.reject(new SessionFault("STALE_SCOPE"));
  }
  function requireSignIn(value, cause) {
    assertScope(value);
    if (value.version !== state.version) throw new SessionFault("STALE_TICKET");
    retire(cause);
  }
  function startFlight(observed) {
    const record = { epoch: observed.epoch, version: observed.version, timer: null, reject: null, promise: null };
    let settle;
    const bounded = new Promise((resolve, reject) => {
      settle = resolve;
      record.reject = reject;
      record.timer = timers.setTimeout(() => reject(new SessionFault("REFRESH_TIMEOUT")), timeoutMs);
    });
    // Gọi adapter sau khi record đã được lắp hoàn chỉnh.
    Promise.resolve().then(() => {
      if (flight !== record || state.epoch !== record.epoch || state.kind !== "refreshing") {
        throw new SessionFault("STALE_SCOPE");
      }
      const work = refresh(Object.freeze({ ...observed }));
      events.dispatchEvent(new Event("change")); // Adapter đã tạo công việc chờ.
      return work;
    }).then(settle, record.reject);
    record.promise = bounded.then(result => {
      assertScope(observed);
      if (flight !== record || state.version !== record.version) throw new SessionFault("STALE_TICKET");
      if (!result || !Number.isSafeInteger(result.nextVersion) || result.nextVersion !== record.version + 1) {
        throw new SessionFault("REFRESH_BAD_RESULT");
      }
      change({ kind: "ready", epoch: state.epoch, version: result.nextVersion, cause: null });
      return ticket();
    }).catch(error => {
      // Không để flight của vòng đời cũ thay trạng thái hiện tại.
      if (state.epoch === record.epoch && flight === record) {
        const cause = error?.code === "REFRESH_DENIED" ? "denied" : "unconfirmed";
        retire(cause);
      }
      throw error;
    }).finally(() => {
      timers.clearTimeout(record.timer);
      if (flight === record) flight = null;
    });
    flight = record;
    change({ kind: "refreshing", epoch: state.epoch, version: state.version, cause: null });
    return record;
  }
  async function forRead(signal) {
    checkAbort(signal);
    if (state.kind === "sign-in-required") throw new SessionFault("SIGN_IN_REQUIRED");
    // Trong khi đang làm mới, lượt mới chờ thay vì đọc với version cũ.
    if (flight) return waitWithSignal(flight.promise, signal);
    return ticket();
  }
  async function afterExpired(observed, signal) {
    checkAbort(signal);
    assertScope(observed);
    if (state.version < observed.version) throw new SessionFault("STALE_TICKET");
    if (flight) return waitWithSignal(flight.promise, signal);
    if (state.version > observed.version) return ticket();
    const record = startFlight(observed);
    return waitWithSignal(record.promise, signal);
  }
  return {
    snapshot, forRead, afterExpired, assertScope, assertUsable, requireSignIn,
    end: () => retire("ended"),
    subscribe(fn) {
      events.addEventListener("change", fn);
      return () => events.removeEventListener("change", fn);
    }
  };
}

const PROFILES = Object.freeze([
  "recover", "denied", "unavailable", "bad-refresh", "second-401", "forbidden", "bad-data"
]);
function createOfflineSource(profile) {
  if (!PROFILES.includes(profile)) throw new TypeError("Fixture không tồn tại");
  let pending = null;
  let disposed = false;
  let reads = 0;
  let refreshes = 0;
  const json = (status, value) => new Response(JSON.stringify(value), {
    status, headers: { "Content-Type": "application/json" }
  });
  return {
    stats: () => ({ reads, refreshes, pending: pending !== null }),
    async read(version) {
      if (disposed) throw new SessionFault("SOURCE_DISPOSED");
      if (version !== 1 && version !== 2) throw new SessionFault("BAD_FIXTURE_VERSION");
      reads++;
      if (profile === "forbidden") return json(403, { label: "forbidden" });
      if (version === 1 || profile === "second-401") return json(401, { label: "not-accepted" });
      if (profile === "bad-data") return json(200, { items: [{ id: 7, title: null }] });
      return json(200, { items: [
        { id: "dom", title: "DOM căn bản" },
        { id: "events", title: "Sự kiện trình duyệt" }
      ] });
    },
    refresh(observed) {
      if (disposed || pending || observed.version !== 1) throw new SessionFault("FIXTURE_REFRESH_STATE");
      refreshes++;
      return new Promise((resolve, reject) => { pending = { resolve, reject }; });
    },
    deliver() {
      if (!pending) return false;
      const work = pending;
      pending = null;
      if (profile === "denied") work.reject(new SessionFault("REFRESH_DENIED"));
      else if (profile === "unavailable") work.reject(new TypeError("Fixture không xác nhận kết quả"));
      else work.resolve({ nextVersion: profile === "bad-refresh" ? "2" : 2 });
      return true;
    },
    dispose() {
      disposed = true;
      const work = pending;
      pending = null;
      work?.reject(new SessionFault("SOURCE_DISPOSED"));
    }
  };
}

function validateItems(value) {
  if (!value || !Array.isArray(value.items) || value.items.length > 2) throw new SessionFault("SCHEMA");
  const ids = new Set();
  return Object.freeze(value.items.map(row => {
    if (!row || typeof row.id !== "string" || !["dom", "events"].includes(row.id) || ids.has(row.id) ||
        typeof row.title !== "string" || row.title.length < 1 || row.title.length > 60) {
      throw new SessionFault("SCHEMA");
    }
    ids.add(row.id);
    return Object.freeze({ id: row.id, title: row.title });
  }));
}
function createCatalogAPI(session, source) {
  async function readOnce(value, signal) {
    checkAbort(signal);
    const response = await waitWithSignal(source.read(value.version), signal);
    checkAbort(signal);
    session.assertScope(value);
    return response;
  }
  return {
    async readCatalog({ signal } = {}) {
      let value = await session.forRead(signal);
      let response = await readOnce(value, signal);
      if (response.status === 401) {
        value = await session.afterExpired(value, signal);
        response = await readOnce(value, signal); // Chỉ một lần đọc lại.
        if (response.status === 401) {
          session.requireSignIn(value, "not-accepted-again");
          throw new SessionFault("SIGN_IN_REQUIRED");
        }
      }
      if (response.status === 403) throw new SessionFault("FORBIDDEN");
      if (response.status !== 200) throw new SessionFault("HTTP");
      if (response.headers.get("Content-Type")?.split(";", 1)[0].trim().toLowerCase() !== "application/json") {
        throw new SessionFault("MEDIA");
      }
      const raw = await waitWithSignal(response.json(), signal);
      checkAbort(signal);
      const items = validateItems(raw);
      session.assertUsable(value);
      return Object.freeze({ ticket: value, items });
    }
  };
}

function createManualClock() {
  let next = 0;
  const tasks = new Map();
  return {
    setTimeout(fn) { const id = ++next; tasks.set(id, fn); return id; },
    clearTimeout(id) { tasks.delete(id); },
    fire() { const all = [...tasks.values()]; tasks.clear(); for (const fn of all) fn(); },
    pending: () => tasks.size
  };
}
async function flushJobs() { for (let n = 0; n < 18; n++) await Promise.resolve(); }
async function runCoreChecks() {
  let passed = 0;
  const ok = (value, label) => { if (!value) throw new Error(label); passed++; };
  const outcome = promise => promise.then(value => ({ value }), error => ({ error }));
  function world(profile = "recover") {
    const clock = createManualClock();
    const source = createOfflineSource(profile);
    const session = createSessionCoordinator({ refresh: source.refresh, timers: clock });
    return { clock, source, session, api: createCatalogAPI(session, source) };
  }
  const w = world();
  const a = new AbortController();
  const pa = outcome(w.api.readCatalog({ signal: a.signal }));
  const pb = outcome(w.api.readCatalog());
  await flushJobs();
  ok(w.source.stats().reads === 2, "Hai lượt đầu");
  ok(w.source.stats().refreshes === 1, "Chỉ một refresh");
  ok(w.session.snapshot().kind === "refreshing", "Đang làm mới");
  a.abort(new DOMException("Hủy riêng A", "AbortError"));
  ok((await pa).error?.name === "AbortError", "A nhận hủy");
  ok(w.source.stats().pending, "Công việc chung còn chờ");
  w.source.deliver();
  const b = await pb;
  ok(b.value?.items.length === 2, "B vẫn nhận dữ liệu");
  ok(w.source.stats().reads === 3, "Chỉ B đọc lại");
  ok(w.clock.pending() === 0, "Dọn timer thành công");
  ok(w.session.snapshot().version === 2, "Đã lên version 2");
  ok(Object.isFrozen(b.value.items[0]), "Mô hình độc lập bất biến");

  const delayed = world();
  const t1 = await delayed.session.forRead();
  const t2 = await delayed.session.forRead();
  const first = outcome(delayed.session.afterExpired(t1));
  await flushJobs(); delayed.source.deliver();
  ok((await first).value.version === 2, "Flight đầu thành công");
  const late = await delayed.session.afterExpired(t2);
  ok(late.version === 2 && delayed.source.stats().refreshes === 1, "401 cũ không tạo refresh mới");
  delayed.session.end();
  ok((await outcome(delayed.session.forRead())).error?.code === "SIGN_IN_REQUIRED", "Lượt mới bị dừng sau end");

  const ended = world();
  const ep = outcome(ended.api.readCatalog());
  await flushJobs();
  ended.session.end();
  ended.source.deliver();
  ok(Boolean((await ep).error), "Kết quả cũ không thành công");
  await flushJobs();
  ok(ended.session.snapshot().kind === "sign-in-required", "Không hồi sinh sau end");
  ok(ended.clock.pending() === 0, "Dọn timer khi end");

  const timed = world();
  const tp = outcome(timed.api.readCatalog());
  await flushJobs(); timed.clock.fire();
  ok((await tp).error?.code === "REFRESH_TIMEOUT", "Nhận timeout đúng tầng");
  ok(timed.session.snapshot().cause === "unconfirmed", "Không gọi timeout là từ chối chắc chắn");
  timed.source.deliver(); await flushJobs();
  ok(timed.session.snapshot().kind === "sign-in-required", "Kết quả sau timeout bị bỏ");

  for (const profile of ["denied", "unavailable", "bad-refresh"]) {
    const f = world(profile);
    const p = outcome(f.api.readCatalog());
    await flushJobs(); f.source.deliver();
    ok(Boolean((await p).error), profile + " không thành công");
    ok(f.session.snapshot().kind === "sign-in-required", profile + " dừng bảo thủ");
    ok(f.session.snapshot().cause === (profile === "denied" ? "denied" : "unconfirmed"), profile + " lý do");
    ok(f.source.stats().reads === 1 && f.clock.pending() === 0, profile + " không đọc lại và dọn timer");
  }
  const forbidden = world("forbidden");
  ok((await outcome(forbidden.api.readCatalog())).error?.code === "FORBIDDEN", "403 giữ lớp lỗi");
  ok(forbidden.source.stats().refreshes === 0, "403 không làm mới");
  ok(forbidden.session.snapshot().kind === "ready", "403 không tự đổi trạng thái phiên");

  const twice = world("second-401");
  const p2 = outcome(twice.api.readCatalog());
  await flushJobs(); twice.source.deliver();
  ok((await p2).error?.code === "SIGN_IN_REQUIRED", "401 lặp thì dừng");
  ok(twice.source.stats().reads === 2 && twice.source.stats().refreshes === 1, "Không có vòng lặp phục hồi");

  const data = world("bad-data");
  const pd = outcome(data.api.readCatalog());
  await flushJobs(); data.source.deliver();
  ok((await pd).error?.code === "SCHEMA", "Phân biệt schema");
  ok(data.session.snapshot().kind === "ready", "Schema không phải hết phiên");

  const pre = world();
  const aborted = new AbortController(); aborted.abort();
  ok((await outcome(pre.api.readCatalog({ signal: aborted.signal }))).error?.name === "AbortError", "Preabort");
  ok(pre.source.stats().reads === 0 && pre.source.stats().refreshes === 0, "Preabort không bắt đầu source");
  return passed;
}

const el = id => document.getElementById(id);
const panels = Object.fromEntries(["a", "b"].map(id => [id, {
  id: 0, controller: null, kind: "idle", items: [],
  note: el("note-" + id), rows: el("rows-" + id), cancel: el("cancel-" + id)
}]));
let source = null;
let session = null;
let api = null;
let unsubscribe = null;
const messages = {
  idle: "Chưa đọc.", loading: "Đang đọc hoặc chờ làm mới…", success: "Đã nhận danh mục.",
  canceled: "Đã hủy lượt đọc này.", error: "Lượt đọc không thành công.", stale: "Lượt đọc không còn thuộc phiên hiện tại."
};
function renderAll() {
  if (!session) return;
  const state = session.snapshot();
  el("session-note").textContent = state.kind === "sign-in-required"
    ? "Cần xác nhận phiên qua luồng đăng nhập của sản phẩm; demo không thực hiện bước ấy."
    : state.kind === "refreshing" ? "Một công việc làm mới đang được chia sẻ." : "Mô hình đang sẵn sàng.";
  el("session-data").textContent = JSON.stringify({ session: state, fixture: source.stats() }, null, 2);
  el("deliver").disabled = !source.stats().pending;
  for (const panel of Object.values(panels)) {
    panel.rows.replaceChildren();
    if (state.kind === "sign-in-required") {
      panel.note.textContent = "Không hiển thị dữ liệu của mô hình phiên đã kết thúc.";
    } else {
      panel.note.textContent = messages[panel.kind];
      if (panel.kind === "success") {
        for (const item of panel.items) {
          const li = document.createElement("li");
          li.textContent = item.title;
          panel.rows.append(li);
        }
      }
    }
    panel.cancel.disabled = panel.controller === null;
  }
}
async function loadPanel(id) {
  const panel = panels[id];
  const mine = ++panel.id;
  panel.controller?.abort(new DOMException("Đổi lượt", "AbortError"));
  const control = new AbortController();
  panel.controller = control;
  panel.kind = "loading";
  panel.items = [];
  const localAPI = api;
  const localSession = session;
  renderAll();
  try {
    const result = await localAPI.readCatalog({ signal: control.signal });
    if (panel.id !== mine) return;
    localSession.assertUsable(result.ticket);
    panel.items = result.items;
    panel.kind = "success";
  } catch (error) {
    if (panel.id !== mine) return;
    panel.items = [];
    panel.kind = control.signal.aborted ? "canceled"
      : ["STALE_SCOPE", "STALE_TICKET"].includes(error?.code) ? "stale" : "error";
  } finally {
    if (panel.id === mine) { panel.controller = null; renderAll(); }
  }
}
function resetWorld() {
  unsubscribe?.();
  session?.end();
  source?.dispose();
  for (const panel of Object.values(panels)) {
    panel.id++;
    panel.controller?.abort(new DOMException("Đặt lại", "AbortError"));
    panel.controller = null; panel.kind = "idle"; panel.items = [];
  }
  source = createOfflineSource(el("profile").value);
  session = createSessionCoordinator({ refresh: source.refresh });
  api = createCatalogAPI(session, source);
  unsubscribe = session.subscribe(renderAll);
  renderAll();
}
for (const id of ["a", "b"]) {
  el("load-" + id).addEventListener("click", () => { void loadPanel(id); });
  el("cancel-" + id).addEventListener("click", () => {
    panels[id].controller?.abort(new DOMException("Người dùng hủy", "AbortError"));
  });
}
el("both").addEventListener("click", () => { void loadPanel("a"); void loadPanel("b"); });
el("deliver").addEventListener("click", () => { source.deliver(); renderAll(); });
el("reset").addEventListener("click", resetWorld);
el("end").addEventListener("click", () => { session.end(); renderAll(); });
el("checks").addEventListener("click", async () => {
  el("checks").disabled = true;
  el("check-result").textContent = "Đang kiểm tra logic trong các thế giới thử riêng…";
  try { el("check-result").textContent = "PASS: " + await runCoreChecks() + " điều kiện core; không phải kiểm thử trình duyệt."; }
  catch { el("check-result").textContent = "Có điều kiện core không đạt; cần đối chiếu mã và harness."; }
  finally { el("checks").disabled = false; }
});
resetWorld();
</script>
</html>
```

### 5.1. Vì sao `flight` được ghi trước khi gọi adapter?

`startFlight()` lắp record, Promise có giới hạn và nhánh dọn dẹp trước. Adapter được gọi ở một microtask sau đó. Người gọi thứ hai vì thế thấy cùng record thay vì tạo công việc cạnh tranh. Adapter có thể ném đồng bộ hoặc trả Promise bị từ chối; chuỗi Promise đưa cả hai về cùng đường xử lý.

Sau khi adapter tạo công việc chờ, coordinator phát thêm sự kiện để giao diện cập nhật nút Giao kết quả. Sự kiện này chỉ yêu cầu đọc lại snapshot; nó không xác nhận làm mới thành công. Trong một phần mềm lớn, tách rõ sự kiện thay đổi trạng thái và sự kiện chẩn đoán là lựa chọn có thể cân nhắc.

`finally` chỉ xóa slot nếu slot vẫn trỏ tới record đang kết thúc. Quy tắc so sánh theo danh tính này tránh việc phần dọn dẹp của công việc cũ xóa công việc khác đã thay thế nó. `clearTimeout` được gọi cả khi thành công, lỗi và kết thúc phiên.

### 5.2. Vì sao không dùng `Promise.race` để tuyên bố công việc đã bị hủy?

`bounded` chỉ giới hạn việc coordinator còn chấp nhận kết quả. Nó không làm Promise của source biến mất. Source ngoại tuyến cố ý cho phép bấm Giao kết quả sau timeout hoặc sau kết thúc phiên. Kết quả ấy đã có handler nhưng không còn quyền thay trạng thái.

Khi đặt lại fixture, `source.dispose()` còn giải phóng Promise nguồn đang chờ. Trong tích hợp thật, dọn công việc nền là trách nhiệm riêng của adapter; không suy từ việc ngừng chờ rằng máy chủ đã ngừng thực hiện.

Bài không đưa signal của panel vào `refresh()`. Đó là cách thể hiện rõ hai phạm vi: signal thuộc người chờ, còn ngân sách thuộc coordinator. Một panel bị hủy không “sở hữu” quyền hủy hoạt động dùng chung.

### 5.3. Hai lần kiểm tra trước công bố không dư thừa

Bộ đọc kiểm tra vé sau khi đọc và xác thực body. Controller kiểm tra lại sau khi `await readCatalog()` trở về, ngay trước khi nhận kết quả vào panel. Giữa hai thời điểm ấy vẫn có thể xuất hiện một hành động kết thúc phiên hoặc một ý định panel mới.

- `session.assertUsable()` bảo vệ vòng đời và phiên bản của phiên.
- `panel.id === mine` bảo vệ ý định hiện tại của panel.
- `control.signal.aborted` giúp phân loại việc người gọi đã hủy.

Không cơ chế nào thay được cả hai cơ chế còn lại. Đặc biệt, so sánh chuỗi tìm kiếm hay tên panel không phải so sánh danh tính công việc.

### 5.4. Dừng bảo thủ mà vẫn nói đúng điều biết được

Fixture `denied` có một kết quả từ chối được định nghĩa trước, nên `cause` là `denied`. Fixture `unavailable`, kết quả làm mới sai kiểu hoặc hết ngân sách chỉ đưa `cause` về `unconfirmed`.

Cả hai có thể cùng dẫn tới `sign-in-required` theo chính sách của demo, nhưng không có cùng ý nghĩa chẩn đoán. Nhãn này nghĩa là **ứng dụng không tiếp tục tự phục hồi** và cần người dùng đi qua luồng xác nhận phiên được sản phẩm thiết kế. Nó không nghĩa là một thao tác đăng nhập đã được thực hiện.

Không tự mở trang khác, không chuyển tới URL lấy từ phản hồi và không tự gửi lại mọi thao tác đang có trên màn hình. Kết quả làm mới của fixture chỉ chứa số nguyên `nextVersion`; nó không được dùng làm đích điều hướng hay thông tin truy cập.

### 5.5. Giao diện không giữ lại danh mục của mô hình đã kết thúc

Mỗi lần render đều kiểm tra `state.kind`. Khi là `sign-in-required`, danh sách hai panel bị xóa khỏi DOM cho dù mô hình riêng của một panel trước đó từng là `success`. Việc này làm chính sách hiển thị dễ quan sát.

Dữ liệu mẫu vốn công khai và không có danh tính. Với dữ liệu riêng trong sản phẩm, việc kết thúc phiên còn cần thiết kế rõ trách nhiệm xóa cache ứng dụng, dữ liệu giữ trong component và nội dung đang hiển thị. Bài không nhận là đã triển khai hay kiểm chứng quá trình đó.

Thông báo được gán qua `textContent`, danh sách dùng `createElement`, không ghép body lỗi vào HTML. `role="status"` giúp mô tả ý định thông báo không chuyển focus. Đây là ý định thiết kế, không phải chứng nhận trình đọc màn hình đã hoạt động đúng. Cần thử với công nghệ hỗ trợ thật. [W3C WAI, ARIA22](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22).

## 6. Chạy thử bằng hành trình có đầu vào và đầu ra

Mỗi hàng bắt đầu bằng Đặt lại fixture. Chọn giá trị mới trong select **chưa** đổi thế giới đang chạy; phải bấm Đặt lại để nhận nó. Không cộng dồn kết quả giữa các hàng.

| Hành trình | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| Hai panel cùng hết hạn | `recover` → Đọc cả hai → Giao kết quả | Trước giao: `reads: 2`, `refreshes: 1`, `pending: true`. Sau giao: hai panel có hai mục; `reads: 4`, `refreshes: 1`, `version: 2` |
| A không còn cần dữ liệu | `recover` → Đọc cả hai → Hủy A → Giao kết quả | A không có hàng; B có hai hàng; tổng số đọc là 3, chỉ một lần làm mới |
| Lượt mới tới khi đang làm mới | `recover` → Đọc A → chờ trạng thái refreshing → Đọc B → Giao kết quả | Trước giao thường chỉ có một lần đọc nguồn; B chờ flight thay vì đọc lại version 1; sau giao hai panel cùng thành công |
| Kết quả đến muộn | `recover` → Đọc cả hai → Kết thúc mô hình phiên → Giao kết quả | `sign-in-required` không trở lại ready; hai danh sách trống |
| Không xác nhận được | `unavailable` → Đọc A → Giao kết quả | `cause: unconfirmed`; không tự lặp làm mới hay đọc lại |
| Từ chối rõ theo hợp đồng giả | `denied` → Đọc A → Giao kết quả | `cause: denied`; không có danh mục |
| Đọc lại vẫn không được chấp nhận | `second-401` → Đọc A → Giao kết quả | Hai lần đọc, một lần làm mới; dừng, không đệ quy |
| Không được phép | `forbidden` → Đọc A | 403 trở thành lỗi của panel; `refreshes: 0`; nút Giao bị khóa |
| Dữ liệu không dùng được | `bad-data` → Đọc A → Giao kết quả | Phiên mô hình đã ready version 2 nhưng panel không hiển thị danh mục; lỗi schema không biến thành hết phiên |
| Làm mới trả sai kiểu | `bad-refresh` → Đọc A → Giao kết quả | Chuỗi `"2"` không được ép thành số 2; dừng với `unconfirmed` |
| Vượt ngân sách | `recover` → Đọc A → không giao kết quả | Khi callback ngân sách chạy, trạng thái dừng với `unconfirmed`; giao muộn không khôi phục |

Đường đi “B đến sau” phụ thuộc bạn đã thực sự thấy `refreshing` và bộ đếm hiện tại. Với “Đọc cả hai”, mã khởi động hai ý định ngay trong cùng handler để có ca chuẩn về hai lần đọc ban đầu. Đừng so một ca thao tác khác rồi kết luận bộ đếm phải giống nhau.

Sau mỗi ca thành công hoặc đã dừng, bạn có thể bắt đầu lại bằng Đặt lại fixture. Không diễn giải nút này là đăng nhập lại: nó chỉ tạo một coordinator và source mới trong bộ nhớ, với dữ liệu giả ban đầu.

## 7. Kiểm thử theo ranh giới

### 7.1. Hàm tự kiểm tra trong bài chứng minh điều gì?

`runCoreChecks()` kiểm tra **40 điều kiện** trên những thế giới độc lập, gồm gộp flight, hủy riêng A, 401 cũ, kết thúc phiên, timeout, lỗi làm mới, 403, 401 lặp, schema và preabort. Nó dùng `Response`/signal của môi trường đang chạy và đồng hồ giả cho ngân sách.

Điều kiện quan trọng không chỉ là “cuối cùng có hai hàng”. Bộ kiểm tra còn đối chiếu số lần source được gọi, trạng thái phiên, lý do dừng và số timer còn giữ. Một kết quả đúng với hai flight thừa vẫn là lỗi so với hợp đồng của bài.

Trước khi dùng bộ kiểm tra để kết luận, cần biết lớp bằng chứng:

| Lớp | Có thể kiểm tra | Không thể suy ra từ đó |
| --- | --- | --- |
| Hàm core với đồng hồ giả | Chọn nhánh timeout, gộp flight, dọn slot/timer, từ chối kết quả cũ | Timer trình duyệt chạy chính xác sau 10 giây |
| `Response`/signal native của Node | Quyền đọc body, constructor và Promise ở môi trường đó | Một yêu cầu HTTP đã được gửi từ browser |
| DOM shim có kiểm soát | Callback, số hàng, trạng thái nút và nhãn theo mã | Bố cục, thứ tự Tab, focus, thông báo của screen reader |
| Trình duyệt thật | Tương tác và API thực trong môi trường được ghi nhận | Máy chủ phiên, cookie hay cơ chế xác thực chưa được nối |
| Máy chủ/tài khoản thật | Ngoài phạm vi bài này | Không được đánh dấu là đã kiểm thử bởi demo |

Khi biên soạn bản này, mã được kiểm tra cú pháp, 40 điều kiện core được chạy trên Node và một harness DOM/nút/đồng hồ có kiểm soát được dùng để đối chiếu các hành trình. Không có kiểm thử native browser, HTTP, đăng nhập, cookie, bàn phím, focus hay công nghệ hỗ trợ được nhận là đã chạy.

### 7.2. Ca race nên dùng quyền điều khiển hoàn tất

Muốn chứng minh “kết thúc phiên rồi refresh mới hoàn tất” thì phải giữ được điểm hoàn tất ấy, như nút Giao hoặc Promise do test giữ. Đặt hai khoảng chờ tùy ý rồi hy vọng thứ tự đúng sẽ tạo test dễ chập chờn.

Một ma trận tốt nên có ít nhất:

1. Hai người cùng chờ và cùng nhận kết quả mới.
2. Một người hủy, người kia không bị hủy theo.
3. Tất cả người chờ hủy nhưng flight vẫn bị ngân sách chặn.
4. 401 quan sát cũ đến sau thành công mới.
5. Kết thúc vòng đời trước khi flight hoàn tất.
6. Đọc lại vẫn 401, bảo đảm không có lần thứ ba.
7. Body lỗi hoặc sai schema nhưng không lạc sang nhánh phiên.
8. Panel cũ hoàn tất sau khi đã có ý định panel mới.

Nếu một ca chỉ được xét bằng lập luận hoặc shim, ghi đúng như vậy. Không đổi nhãn thành “đã thử trên trình duyệt”.

### 7.3. Không dùng log làm kho thông tin phiên

Log hữu ích trong bài là enum giai đoạn, `epoch`, phiên bản giả, bộ đếm và nhãn lỗi hữu hạn. Không có token, cookie, body đăng nhập, URL trả về tùy ý hoặc thông tin người dùng để in.

Trong thiết kế thật, phần chẩn đoán và thông báo cho người dùng có thể có chủ sở hữu khác nhau. Đừng đưa nguyên lỗi nội bộ, stack trace hay dữ liệu phiên vào vùng live chỉ vì nó giúp người viết dễ xem trong Console.

## Lỗi thường gặp và cách sửa

### Mỗi `catch` đều gọi làm mới

**Biểu hiện:** JSON sai cú pháp hoặc lỗi UI làm xuất hiện thêm lượt làm mới.

**Nguyên nhân:** một khối bắt lỗi ôm tất cả các tầng rồi gọi chung một cơ chế phục hồi.

**Cách sửa:** đặt điều kiện dựa trên dấu hiệu đã được hợp đồng xác định. Trong bài, chỉ status 401 ở lần đọc đầu được đi vào `afterExpired`; 403, HTTP khác, body và schema là những đường khác.

### Hủy panel A làm panel B thất bại

**Biểu hiện:** B vẫn muốn dữ liệu nhưng nhận hủy ngay khi A bị đóng.

**Nguyên nhân:** controller của A được dùng cho flight chung.

**Cách sửa:** người chờ có signal riêng; công việc dùng chung có ngân sách và vòng đời riêng. Kiểm tra cả ca chỉ hủy A lẫn ca hủy tất cả.

### Biến `refreshing = false` nhưng Promise cũ vẫn còn

**Biểu hiện:** bộ đếm có hai lần làm mới hoặc caller cũ xóa slot của caller mới.

**Nguyên nhân:** trạng thái được lưu ở nhiều cờ, dọn dẹp không so danh tính record.

**Cách sửa:** dùng một slot flight làm điểm gộp, gắn mốc và phiên bản, chỉ dọn slot nếu `flight === record`. Nhãn giao diện đọc từ snapshot, không tự suy Promise đã kết thúc chỉ qua một cờ.

### Phản hồi muộn làm sống lại phiên đã kết thúc

**Biểu hiện:** sau End, bảng quay lại ready và hiện dữ liệu.

**Nguyên nhân:** callback làm mới chỉ kiểm tra giá trị trả về mà không kiểm tra vòng đời.

**Cách sửa:** thu hồi mốc `epoch`, từ chối người chờ và kiểm tra lại trước mọi chuyển trạng thái/công bố. Test phải giao kết quả sau End, không chỉ trước nó.

### 401 cũ khởi động lần làm mới thứ hai

**Biểu hiện:** A đã đưa phiên bản lên 2, nhưng phản hồi cũ của B lại khởi động flight mới.

**Nguyên nhân:** caller chỉ truyền boolean “đã hết hạn”, không truyền vé đã quan sát.

**Cách sửa:** giữ `observed.version`. Nếu hiện tại mới hơn và chưa có flight cần chờ, dùng trạng thái hiện tại. Không đem dấu hiệu của version 1 áp lên version 2.

### Đọc lại không có giới hạn

**Biểu hiện:** một fixture luôn 401 làm mã tự gọi chính nó liên tục.

**Nguyên nhân:** wrapper xử lý mọi 401 giống nhau mà không biết lần thử.

**Cách sửa:** giữ đường đi tường minh: đọc đầu → tối đa một làm mới → đọc lại → dừng. Không dùng đệ quy cho bộ đọc trong bài.

### Quá ngân sách bị gọi là “máy chủ từ chối phiên”

**Biểu hiện:** giao diện hoặc log khẳng định một sự kiện chưa quan sát được.

**Nguyên nhân:** gộp lựa chọn dừng bảo thủ với nguyên nhân kỹ thuật.

**Cách sửa:** giữ `unconfirmed` khác `denied`. Cả hai có thể cần người dùng xác nhận phiên, nhưng thông tin chẩn đoán phải trung thực.

### Đặt lại fixture nhưng kết quả cũ vẫn sửa panel mới

**Biểu hiện:** nguồn đã đổi nhưng danh mục hoặc trạng thái của ca trước xuất hiện trở lại.

**Nguyên nhân:** controller giữ `api` hoặc `session` qua biến toàn cục không ổn định, hoặc không thu hồi `jobId` của panel.

**Cách sửa:** mỗi lượt giữ `localAPI`, `localSession` và `mine`; reset tăng `panel.id`, kết thúc coordinator cũ, dọn source cũ. Kiểm tra ngay trước commit chứ không chỉ trước khi bắt đầu.

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc hoặc một thế giới test mới. Chỉ dùng các hàm và dữ liệu đóng trong bài; không thay source bằng tài khoản hay API thật. Các đoạn lời giải cần đặt **trong cùng script**, sau các khai báo core và trước hoặc sau phần wiring UI, để gọi được các hàm tên cục bộ.

Năm bài tăng từ dự đoán kết quả đến phân loại lỗi, kiểm tra dấu hiệu cũ rồi thiết kế vòng đời khi mọi người chờ đã rời đi.

### Bài 1. Dự đoán bộ đếm

Không chạy trước. Với fixture `recover`, dự đoán số `reads`, `refreshes`, số hàng A/B và trạng thái cuối cho ba ca riêng:

1. Đọc cả hai → Giao.
2. Đọc cả hai → Hủy A → Giao.
3. Đọc A → thấy refreshing → Đọc B → Giao.

Với ca thứ ba, giải thích vì sao không nên thêm một lần đọc version 1 cho B. Sau đó dùng trang để đối chiếu. Nếu bộ đếm khác, ghi lại thao tác thực tế trước khi sửa dự đoán.

### Bài 2. Danh mục rỗng không phải hết phiên

Tạo một source cục bộ mới: version 1 trả 401, làm mới trả version 2, version 2 trả HTTP 200 với `{ items: [] }`. Không sửa `validateItems` hay coordinator.

Chứng minh kết quả có mảng rỗng hợp lệ, phiên vẫn ready và tổng số đọc là 2. Không dùng `SIGN_IN_REQUIRED` để diễn giải độ dài bằng 0.

### Bài 3. HTTP khác không kích hoạt làm mới

Tạo source chỉ trả `Response` tổng hợp 503 với body JSON nhỏ, và một hàm `refresh()` tăng bộ đếm nếu bị gọi. Chứng minh bộ đọc trả nhãn `HTTP`, số làm mới bằng 0 và trạng thái phiên không tự chuyển sang sign-in-required.

Sau đó nêu phần còn thiếu nếu sản phẩm muốn cho người dùng chủ động thử lại sau lỗi đó. Không thêm vòng thử lại tự động vào bài.

### Bài 4. Chứng minh dấu hiệu hết hạn cũ không tạo flight mới

Chụp hai vé version 1, làm mới từ vé đầu tới version 2, rồi mới đưa vé thứ hai vào `afterExpired`. Yêu cầu:

- Cả hai kết quả là version 2.
- Source chỉ được gọi `refresh` một lần.
- Đồng hồ không còn timer.

Không dùng chờ thời gian thực để tạo thứ tự.

### Bài 5. Hủy tất cả người chờ

Khởi động hai lượt đọc, hủy cả hai trong khi đang chờ làm mới. Trước khi bắn đồng hồ giả, chứng minh phiên vẫn refreshing và chưa có kết luận denied. Sau đó bắn ngân sách; giao kết quả nguồn muộn; chứng minh trạng thái không hồi sinh.

Giải thích vì sao chính sách của bài vẫn có thể giữ một flight ngắn hạn khi không còn người chờ. Nếu muốn đổi chính sách này, cần thêm dữ kiện quản lý nào?

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và giải thích cho cả 5 bài</summary>

### Bài 1

| Ca | Reads | Refreshes | Hàng A | Hàng B | Trạng thái |
| --- | ---: | ---: | ---: | ---: | --- |
| Hai lượt cùng bắt đầu | 4 | 1 | 2 | 2 | ready, version 2 |
| Hủy riêng A trước giao | 3 | 1 | 0 | 2 | ready, version 2 |
| B đến sau khi flight đang chạy | 3 | 1 | 2 | 2 | ready, version 2 |

Trong ca thứ ba, B đợi `forRead()` trả vé mới rồi mới thực hiện lần đọc đầu của B. Ba lần đọc là: lần đầu của A, lần đọc lại của A, lần đầu của B. Không gọi việc gộp refresh là gộp mọi lần đọc: sau refresh A và B vẫn đọc độc lập.

### Bài 2

```javascript
async function proveEmptyIsAValidResult() {
  const clock = createManualClock();
  let reads = 0;
  let refreshes = 0;
  const source = {
    async read(version) {
      reads++;
      return new Response(JSON.stringify(version === 1 ? { label: "not-accepted" } : { items: [] }), {
        status: version === 1 ? 401 : 200,
        headers: { "Content-Type": "application/json" }
      });
    },
    async refresh() { refreshes++; return { nextVersion: 2 }; }
  };
  const session = createSessionCoordinator({ refresh: source.refresh, timers: clock });
  const result = await createCatalogAPI(session, source).readCatalog();
  if (result.items.length !== 0 || reads !== 2 || refreshes !== 1 || session.snapshot().kind !== "ready" || clock.pending() !== 0) {
    throw new Error("Đã trộn kết quả rỗng với lỗi phiên");
  }
  return { itemCount: result.items.length, reads, refreshes, kind: session.snapshot().kind };
}
```

“Không có khóa học” là kết quả danh mục hợp lệ của ca mới. Nó không đưa ra một nhận định mới nào về việc xác thực.

### Bài 3

```javascript
async function proveOtherHTTPDoesNotRefresh() {
  const clock = createManualClock();
  let refreshes = 0;
  const source = {
    async read() {
      return new Response(JSON.stringify({ label: "temporarily-unavailable" }), {
        status: 503, headers: { "Content-Type": "application/json" }
      });
    },
    async refresh() { refreshes++; return { nextVersion: 2 }; }
  };
  const session = createSessionCoordinator({ refresh: source.refresh, timers: clock });
  const result = await createCatalogAPI(session, source).readCatalog().then(
    () => "unexpected-success", error => error.code
  );
  if (result !== "HTTP" || refreshes !== 0 || session.snapshot().kind !== "ready" || clock.pending() !== 0) {
    throw new Error("Đã tự suy hết phiên từ HTTP khác");
  }
  return { result, refreshes, kind: session.snapshot().kind };
}
```

Nếu có nút thử lại chủ động, cần chỉ rõ thao tác nào được thực hiện, dữ liệu đầu vào còn đúng không, tình trạng của lượt cũ và cách không hiển thị kết quả cũ cạnh lỗi mới mà thiếu nhãn. Không bổ sung bằng cách cho mọi lỗi chạy lại trong `catch`.

### Bài 4

```javascript
async function proveLateExpiredObservation() {
  const clock = createManualClock();
  const source = createOfflineSource("recover");
  const session = createSessionCoordinator({ refresh: source.refresh, timers: clock });
  const a = await session.forRead();
  const b = await session.forRead();
  const pending = session.afterExpired(a);
  await flushJobs();
  if (!source.deliver()) throw new Error("Không có flight để giao");
  const first = await pending;
  const second = await session.afterExpired(b);
  if (first.version !== 2 || second.version !== 2 || source.stats().refreshes !== 1 || clock.pending() !== 0) {
    throw new Error("Dấu hiệu cũ đã tạo công việc thừa");
  }
  return { first, second, refreshes: source.stats().refreshes };
}
```

Vé `b` vẫn mang version 1. Nó không chứng minh version 2 bị từ chối. Test dùng thứ tự hoàn tất được điều khiển, không chạy đua hai timer tùy ý.

### Bài 5

```javascript
async function proveAllWaitersCanLeave() {
  const clock = createManualClock();
  const source = createOfflineSource("recover");
  const session = createSessionCoordinator({ refresh: source.refresh, timers: clock });
  const api = createCatalogAPI(session, source);
  const a = new AbortController();
  const b = new AbortController();
  const settle = promise => promise.then(() => "success", error => error.name);
  const pa = settle(api.readCatalog({ signal: a.signal }));
  const pb = settle(api.readCatalog({ signal: b.signal }));
  await flushJobs();
  a.abort(); b.abort();
  if (await pa !== "AbortError" || await pb !== "AbortError") throw new Error("Người chờ chưa được hủy");
  if (session.snapshot().kind !== "refreshing") throw new Error("Đã đổi nghĩa hủy người chờ");
  clock.fire();
  await flushJobs();
  if (session.snapshot().cause !== "unconfirmed") throw new Error("Sai nguyên nhân dừng");
  source.deliver();
  await flushJobs();
  if (session.snapshot().kind !== "sign-in-required" || clock.pending() !== 0) {
    throw new Error("Kết quả đến muộn còn quyền sửa trạng thái");
  }
  return "Hai người chờ đã rời đi; flight đã bị ngân sách chặn.";
}
```

Không còn người chờ không tự chứng minh công việc đã kết thúc. Đổi sang chính sách hủy flight khi không còn ai đòi hỏi đếm người chờ, giải phóng đăng ký đúng một lần và xác định hành vi khi người mới đến đúng lúc flight đang dừng. Signal của người đầu tiên không chứa đủ dữ kiện ấy.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao epoch, version và jobId của panel không thể gộp thành một cờ refreshing?
2. Vì sao hủy signal của A không đồng nghĩa với Promise làm mới dùng chung đã dừng?
3. Nhận 401 có tự xác định được cơ chế làm mới, và nhận 403 có nên đi theo cùng nhánh đó không?
4. Vì sao timeout và REFRESH_DENIED có thể cùng dẫn đến sign-in-required nhưng phải giữ hai cause khác nhau?
5. Đã nhận Response có đủ để công bố danh mục không; lỗi JSON/schema có nên làm mới phiên không?
6. Khi đặt lại fixture, vì sao vừa cần kết thúc coordinator cũ, vừa cần tăng id panel và dọn source cũ?

<details>
<summary>Mở đáp án 6 câu tự kiểm tra</summary>

1. **Ba phạm vi sở hữu khác nhau:** epoch đánh dấu vòng đời, version phân biệt kết quả làm mới trong vòng đời đó, jobId phân biệt ý định của một panel. Một boolean không cho biết kết quả đang về thuộc phạm vi nào, nên không đủ để chặn công bố cũ.
2. **Signal chỉ thu hồi việc chờ của A trong hợp đồng này.** Source và flight có vòng đời/ngân sách riêng; B vẫn có thể cần kết quả. Giữ handler tiêu thụ Promise chung còn tránh biến kết quả đến muộn thành rejection không được xử lý.
3. **Không.** 401 có ngữ nghĩa HTTP nhưng không định nghĩa API làm mới ứng dụng; bài chỉ nhận nó là dấu hiệu theo fixture đã chốt. 403 được tách thành FORBIDDEN và không tạo flight vì làm mới không tự tạo quyền.
4. **Bằng chứng khác nhau.** REFRESH_DENIED là từ chối đã biết của source giả, còn timeout chỉ là hết quyền chờ. Chọn dừng bảo thủ không cho phép tuyên bố đã quan sát được một quyết định từ chối của máy chủ.
5. **Chưa đủ.** Consumer còn phải xét status, media type, đọc body, parse, schema và quyền công bố. Sai JSON hay sai schema là lỗi dữ liệu trong bài, không phải dấu hiệu phiên cần phục hồi.
6. **Mỗi bước đóng một cửa khác nhau.** Kết thúc coordinator thu hồi vé/flight; tăng id khiến continuation panel cũ mất quyền commit; dispose giải phóng Promise nguồn đang giữ. Chỉ xóa DOM mà bỏ các chủ sở hữu ấy vẫn có thể để công việc cũ tác động về sau.

</details>

## Checklist trước khi xuất bản

- [ ] Nêu rõ mô hình chỉ dùng enum/version giả và danh mục chỉ đọc, không có tài khoản hay lời gọi mạng.
- [ ] Phân biệt 401, 403, HTTP khác, body/schema và nguyên nhân dừng chưa xác nhận.
- [ ] Hai panel bắt đầu cùng lúc chỉ tạo một refresh; sau giao thành công có bốn lần đọc và hai danh mục hai hàng.
- [ ] Hủy riêng A không hủy B hoặc flight chung; chỉ B đọc lại và tổng reads bằng ba.
- [ ] Người tới khi refreshing chờ vé mới thay vì đọc nguồn bằng version cũ.
- [ ] Dấu hiệu version cũ đến muộn không tạo flight thứ hai sau khi version mới đã ready.
- [ ] Mỗi lượt chỉ được đọc đầu và nhiều nhất một lần đọc lại; second-401 dừng mà không đệ quy.
- [ ] Timeout, rejection và kết quả sai kiểu đều dọn timer, giữ cause đúng mức bằng chứng.
- [ ] End hoặc reset trước khi giao kết quả không được phục hồi ready hay công bố dữ liệu cũ.
- [ ] Kiểm tra vé và jobId ngay trước commit; reset thu hồi panel cũ và dispose source cũ.
- [ ] Thông báo dùng nội dung hữu hạn qua textContent; không thêm dữ liệu phiên hoặc lỗi thô vào log/vùng status.
- [ ] Báo cáo riêng kết quả Node/shim và những mục browser/HTTP/auth/cookie/keyboard/AT chưa thử; không coi Mermaid kiểm tĩnh là đã render.

## Kết luận và giới hạn áp dụng

Điều phối làm mới phiên là một bài toán về quyền sở hữu, không chỉ là giữ một Promise toàn cục. Bài giữ riêng mốc vòng đời, phiên bản và ý định giao diện; chia sẻ công việc nhưng không chia sẻ quyền hủy tùy tiện; giới hạn phục hồi và từ chối kết quả cũ ở ranh giới công bố.

Những lựa chọn như nhận 401 làm dấu hiệu, chỉ đọc lại một lần, ngân sách 10 giây, `nextVersion` và trạng thái `unconfirmed` là **hợp đồng của phòng thực hành**. Chúng không được áp đặt lên mọi hệ thống phiên. Trước tích hợp thực tế, cần hợp đồng và đánh giá riêng của sản phẩm về cơ chế xác thực, nhiều tab, thu hồi, cache, tác vụ ghi và quyền riêng tư. Demo không triển khai các cơ chế ấy.

## Tài liệu tham khảo

Các nguồn chính để tra đúng lớp ngữ nghĩa; chính sách version/epoch của bài là thiết kế của fixture, không phải cơ chế xác thực do các chuẩn này định nghĩa:

- [RFC 9110 — 401 và 403](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2): ý nghĩa mã HTTP và challenge; không định nghĩa cơ chế làm mới riêng của ứng dụng.
- [WHATWG Fetch — Fetch methods](https://fetch.spec.whatwg.org/#fetch-method) và [Body mixin](https://fetch.spec.whatwg.org/#body-mixin): phản hồi, Promise và việc tiêu thụ body.
- [WHATWG DOM — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): signal, lý do hủy và trách nhiệm của hoạt động tham gia.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): nền tảng để hiểu ngân sách chờ không phải đồng hồ thời gian thực chính xác.
- [W3C WAI — ARIA22](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22): mục đích của thông báo trạng thái; không thay thế kiểm thử khả năng tiếp cận trên bản chạy thật.
