# Retry với backoff, jitter và giới hạn số lần thử

> **Trọng tâm bài học:** Thiết kế việc thử lại cho một lượt đọc có số lần và thời gian hữu hạn, thay vì lặp mọi lỗi trong một khối catch. **Nguyên tắc cốt lõi:** Chỉ lặp công việc được hợp đồng cho phép, tôn trọng chỉ dẫn chờ và dừng ngay khi hết ngân sách hoặc mất quyền tiếp tục.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tổng số lần thực hiện với số lần thử lại và xác định đúng số khoảng nghỉ.
- Phân loại lỗi HTTP, lỗi dữ liệu, hủy và lỗi chưa biết trước khi quyết định gọi lại.
- Tính cửa sổ backoff có trần và full jitter với nguồn ngẫu nhiên được kiểm soát.
- Kết hợp Retry-After với jitter mà không cắt ngắn thời điểm được phép thử tiếp.
- Thiết kế ngân sách toàn lượt, timeout từng lần và dọn timer/listener trên mọi đường kết thúc.
- Kiểm chứng số lần, quyền hủy và lỗi observer bằng fixture ngoại tuyến, đồng thời ghi rõ điều chưa thử trong trình duyệt thật.

Một trang danh mục báo lỗi tạm thời. Thử lại ngay có thể giúp một người dùng, nhưng nếu mọi trang đều làm vậy, hệ thống đang bận phải xử lý thêm công việc. Ngược lại, giữ người dùng chờ rất lâu để hoàn thành một vòng lặp “đúng số lần” cũng không phải trải nghiệm tốt.

Bài này xây dựng một bộ điều phối **đọc danh mục**, có số lần thử hữu hạn, khoảng chờ tăng có trần, jitter, ngân sách toàn lượt và khả năng hủy. Ví dụ chạy hoàn toàn ngoại tuyến: tạo `Request`/`Response` trong bộ nhớ và gọi một transport giả định sẵn, không gọi `fetch`, không truy cập dịch vụ hoặc tài khoản.

## 1. Xác định hợp đồng trước khi viết vòng lặp

### 1.1. “Lần thử” khác “lần thử lại”

Trong bài:

- `attempt 1` là lần thực hiện đầu tiên.
- `maxAttempts = 3` nghĩa là **tối đa ba lần thực hiện tổng cộng**, không phải một lần đầu cộng ba lần thử lại.
- Chỉ chờ nếu có quyết định sẽ thực hiện một lần tiếp theo.
- Thành công, lỗi không được phép thử lại, hết số lần, hết ngân sách hoặc hủy đều kết thúc lượt.

Ví dụ một lượt thành công ở lần 3 có đường đi:

```text
attempt 1 thất bại → đợi → attempt 2 thất bại → đợi → attempt 3 thành công
```

Không có khoảng chờ sau thành công. Nếu lần 3 vẫn thất bại thì cũng không có khoảng chờ thứ ba.

### 1.2. Điều kiện nghiệp vụ đi trước danh sách mã lỗi

Một API được đọc qua GET chưa tự động đem lại mọi bảo đảm của sản phẩm. Cần biết lần gọi có thật sự chỉ đọc, hợp đồng lỗi là gì và lớp nào đã có retry.

HTTP có khái niệm idempotent: lặp cùng yêu cầu giữ cùng hiệu ứng được yêu cầu, không hứa trả cùng phản hồi. Không tự lặp thao tác không idempotent khi chưa có căn cứ phù hợp. [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)

**Hợp đồng cục bộ của bài:** chỉ đọc một danh mục nhỏ cố định. Bộ điều phối không nhận method, URL hoặc body từ giao diện; không bao bọc các lệnh ghi. Bài kế tiếp về chống trùng là một vấn đề khác: khóa nút và retry không tạo ra bảo đảm “đúng một lần” ở dịch vụ.

### 1.3. Một chủ sở hữu cho chính sách

Với cấu trúc adapter → bộ điều phối → controller → DOM, chỉ **bộ điều phối** quyết định thử lại tự động. Adapter thực hiện đúng một lần; controller quản lý một lượt; DOM thể hiện kết quả.

Nếu adapter và controller đều tự lặp ba lần, một hành động có thể gây nhiều lần thực hiện hơn người viết mã dự tính. Trước khi thêm vòng lặp, kiểm tra retry sẵn có trong SDK, adapter, lớp truy cập dữ liệu và hạ tầng. Đây là quyết định thiết kế của ứng dụng, không phải yêu cầu đặt mọi retry vào cùng một thư viện.

## 2. Chọn lỗi nào có thể thử lại

### 2.1. Phân loại theo ranh giới quan sát

`fetch()` nhận được HTTP thất bại không đồng nghĩa Promise của nó bị từ chối; đọc body còn là bước bất đồng bộ riêng. Chuẩn Fetch mô tả các ranh giới này, không cung cấp một chính sách retry nghiệp vụ chung. [WHATWG Fetch, fetch method](https://fetch.spec.whatwg.org/#fetch-method), [Body mixin](https://fetch.spec.whatwg.org/#body-mixin)

Bộ điều phối trong bài nhận lỗi có mã nội bộ:

| Kết quả | Có tự thử lại trong bài? | Lý do của chính sách |
| --- | --- | --- |
| HTTP 429, 502, 503, 504 | Có, nếu còn số lần và ngân sách | Danh sách nhỏ được hợp đồng mẫu chấp nhận |
| `TEMPORARY` do fixture tạo | Có | Nhánh tạm thời đã biết của transport giả |
| `ATTEMPT_TIMEOUT` | Có | Lượt đọc, nguồn mẫu hợp tác với hủy |
| HTTP 400, 401, 403, 404 hoặc mã khác | Không | Không mặc định cho rằng đợi sẽ sửa được yêu cầu |
| JSON không đọc được hoặc sai cấu trúc | Không | Không dùng retry để che lỗi dữ liệu |
| Phản hồi không quan sát được | Không | Không có căn cứ phân loại HTTP |
| Header chờ hiện diện nhưng không đọc hiểu theo hợp đồng | Không | Dừng bảo thủ thay vì bỏ qua chỉ dẫn |
| Hủy toàn lượt, hết ngân sách | Không | Lượt đã kết thúc |
| Ngoại lệ không thuộc loại nội bộ đã biết | Không | Có thể là lỗi chương trình; không đoán nguyên nhân |

Danh sách mã trên là **chính sách minh họa**, không có nghĩa mọi 5xx đều tạm thời hoặc mọi API đều nên xử lý giống nhau. Bài cố ý không tự thử lại 500, không sửa quyền truy cập, không đổi danh tính hay cấu hình để tiếp tục khi bị giới hạn.

### 2.2. Đừng gọi mọi TypeError là “mất mạng”

Một TypeError có thể phát sinh ở nhiều lớp. Bắt mọi ngoại lệ rồi gán `retryable = true` khiến lỗi lập trình cũng chạy lại.

Fixture chủ động ném `RetryFault("TEMPORARY")` cho một ca hữu hạn. Điều đó chỉ cho phép kiểm thử nhánh quyết định. Khi tích hợp nguồn thật, adapter phải có chính sách chẩn đoán và quan sát riêng; thông báo từ trình duyệt không luôn đủ để xác định nguyên nhân. Không suy DNS, CORS hoặc tình trạng dịch vụ từ một tên lỗi.

## 3. Backoff và jitter giải hai phần khác nhau

Giả sử lần thất bại vừa xảy ra là `a`, đếm từ 1. Chọn:

```text
window(a) = min(capMs, baseMs × 2^(a - 1))
jitter(a) = số nguyên ngẫu nhiên trong [0, window(a)]
```

Backoff mở rộng khoảng chờ theo lần thử; cap ngăn phần khoảng chờ do client tự chọn tăng mãi. Full jitter phân bố thời điểm thử lại trong cửa sổ đó thay vì để mọi client dùng cùng một mốc. Đây là biến thể được thảo luận trong [AWS Architecture Blog: Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/). Kết quả mô phỏng của nguồn không phải số đo hiệu quả cho ứng dụng của bạn.

Với `baseMs = 200`, `capMs = 1200`:

| Sau thất bại ở lần | Cửa sổ jitter | Nếu nguồn ngẫu nhiên trả 0,5, mã của bài cho |
| --- | --- | --- |
| 1 | 0–200 ms | 100 ms |
| 2 | 0–400 ms | 200 ms |
| 3 | 0–800 ms | 400 ms |
| 4 | 0–1200 ms | 600 ms |

Hàng 3–4 chỉ giải thích công thức; cấu hình demo mặc định chỉ có ba lần thực hiện nên tối đa **hai** khoảng chờ.

Mã dùng `Math.floor(r * (window + 1))` cho cửa sổ nguyên bao gồm hai đầu, với `0 ≤ r < 1`. Nguồn ngẫu nhiên có thể trả giá trị rất nhỏ, vì vậy một lần chờ 0 ms không chứng minh thuật toán sai. Bảo đảm quan trọng là số lần và ngân sách vẫn hữu hạn. Jitter không phải cơ chế cấp quyền, giới hạn tốc độ toàn hệ thống hay lời hứa không bao giờ có hai client trùng thời điểm.

Trong kiểm thử, tiêm `random` trả hằng số để tính được kết quả. Trong demo tương tác, dùng `Math.random`. Không dùng kết quả ngẫu nhiên thật để viết assertion yêu cầu một thời điểm chính xác.

## 4. Retry-After là ràng buộc chờ, không phải điều để cắt ngắn

`Retry-After` có hai dạng: số giây nguyên không âm hoặc HTTP-date. [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3) Phản hồi 429 có thể mang trường này để chỉ thời gian cần đợi trước yêu cầu mới. [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)

Bài chọn chính sách:

```text
serverRemaining = max(0, thời điểm được thử lại - thời điểm hiện tại)
delay = ceil(serverRemaining) + jitter
```

Phần jitter được cộng **sau** khoảng chờ còn lại của chỉ dẫn. Đây là lựa chọn bảo thủ của demo, không phải công thức bắt buộc của HTTP.

Phân biệt ba giới hạn:

1. `capMs` chỉ chặn cửa sổ jitter do client tự đặt.
2. `Retry-After` có thể lớn hơn `capMs` và không bị ép xuống cap.
3. `totalMs` là ngân sách của lượt. Nếu không đủ để đợi, **dừng lượt**, không giảm thời gian chỉ dẫn để gọi sớm.

Ví dụ còn 2600 ms nhưng chỉ dẫn còn 20.000 ms: dừng `BUDGET` ngay, không tạo thêm lần thực hiện, không hẹn yêu cầu ngầm khi người dùng đã rời trang. Thử lại thủ công trong sản phẩm cũng phải tôn trọng thời điểm cho phép còn hiệu lực; không để nút “Thử lại” trở thành cách bỏ qua cooldown.

### 4.1. Hai loại đồng hồ

Dùng thời gian đơn điệu như `performance.now()` để tính ngân sách trong một lượt. Dùng giờ lịch như `Date.now()` chỉ khi diễn giải HTTP-date, rồi chuyển một lần sang mốc đơn điệu tại thời điểm nhận phản hồi.

Đồng hồ máy có thể lệch và tab có thể bị trì hoãn. Demo chỉ minh họa chuyển đổi dựa trên đồng hồ cục bộ; không ước lượng độ lệch máy chủ, không khẳng định thời điểm lịch là chính xác tuyệt đối. Những vấn đề đó cần chính sách sản phẩm riêng.

### 4.2. Phạm vi parser của ví dụ

Parser dưới nhận delay-seconds và dạng ngày chuẩn IMF-fixdate do `toUTCString()` tạo. Nó **không phải parser HTTP-date đầy đủ** cho mọi định dạng lịch sử. Giá trị hiện diện nhưng ngoài hợp đồng bị từ chối; số quá lớn cũng dừng, không tràn số thành khoảng chờ ngắn.

Không đọc được header từ API trình duyệt không đủ để kết luận máy chủ không gửi. Ví dụ dùng phản hồi tổng hợp nên header đọc được; tích hợp thật cần hợp đồng hiển thị header phù hợp, không tìm cách vượt giới hạn đó.

## 5. Đếm số lần chưa đủ: cần deadline, hủy và dọn dẹp

Ba lần thử với mỗi lần có thể treo lâu vẫn có thể giữ giao diện quá lâu. Demo dùng:

- `maxAttempts = 3`: số lần thực hiện tối đa.
- `attemptMs = 500`: giới hạn chờ cho một lần đọc gồm metadata, body và kiểm tra dữ liệu.
- `totalMs = 2800`: ngân sách của toàn lượt, gồm mọi lần đọc và khoảng nghỉ.

Trước mỗi lần, trước khi đặt chờ và sau mỗi `await` quan trọng, kiểm tra signal/ngân sách. Bộ hủy toàn lượt truyền xuống bộ hủy từng lần và khoảng nghỉ. `finally` xóa timer/listener.

Mô hình AbortController/AbortSignal nằm trong [WHATWG DOM: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities). Demo dùng một wrapper kết thúc việc chờ khi signal hủy, đồng thời truyền signal vào công việc. **Ngừng chờ không tự dừng mọi công việc tùy ý.** Nguồn trong bài hợp tác với signal; một transport bỏ qua hủy có thể tiếp tục chạy bên dưới, không được nhận là đã bị chấm dứt hoặc hoàn tác.

Timer cũng không bảo đảm callback chạy đúng thời điểm đã yêu cầu. Vì vậy mã đối chiếu đồng hồ sau khi thức dậy; một tab bị trì hoãn không được tiếp tục gọi lần mới sau deadline. [WHATWG HTML: Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

### 5.1. Sơ đồ quyền tiếp tục của một lượt

Sơ đồ mô tả chính sách đóng của demo, không thay thuật toán HTTP hay Fetch. Mốc Retry-After chỉ tham gia sau khi lỗi đã được xác định là được phép thử lại.

```mermaid
flowchart TD
  A["Chụp policy và tạo ngân sách toàn lượt"] --> B{"Signal hoặc deadline đã dừng?"}
  B -->|Có| C["Kết thúc bằng reason hoặc BUDGET"]
  B -->|Không| D["Phát attempt và tạo scope từng lần"]
  D --> E["Đọc metadata, body và kiểm tra danh mục"]
  E --> F{"Hoàn thành hợp lệ trong ngân sách?"}
  F -->|Có| G["Dọn scope từng lần"]
  G --> H["Phát success ngoài catch của attempt"]
  H --> I["Trả kết quả, không gọi lại"]
  F -->|Không| J["Giữ lỗi và dọn scope từng lần"]
  J --> K{"Toàn lượt đã hủy hoặc hết giờ?"}
  K -->|Có| C
  K -->|Không| L{"Lỗi nằm trong chính sách thử lại?"}
  L -->|Không| M["Giữ nguyên lỗi và kết thúc"]
  L -->|Có| N{"Còn lần thực hiện?"}
  N -->|Không| O["Kết thúc EXHAUSTED"]
  N -->|Có| P["Tính Retry-After còn lại cộng jitter"]
  P --> Q{"Khoảng chờ còn nằm trong ngân sách?"}
  Q -->|Không| C
  Q -->|Có| R["Phát wait và ngủ có signal"]
  R --> B
  C --> S["Dọn scope toàn lượt trong finally"]
  I --> S
  M --> S
  O --> S
  D -.->|Observer ném lỗi| S
  H -.->|Observer ném lỗi| S
  R -.->|Observer ném lỗi hoặc hủy| S
```

Đường nét đứt chỉ nhánh kết thúc vì quan sát/hủy; nó không quay về phân loại lỗi nguồn. Vì vậy callback quan sát không có quyền tự mở thêm một vòng retry.

## 6. Ví dụ hoàn chỉnh: danh mục chỉ đọc, hoàn toàn ngoại tuyến

Lưu toàn bộ đoạn dưới thành một tệp HTML rồi mở trong trình duyệt hiện đại có `Request`, `Response`, `AbortController` và `performance.now`. Không cần package, máy chủ hay Internet.

**Kịch bản đầu-cuối để nghiệm thu bản sao:** chọn “503 hai lần rồi thành công”, bấm Bắt đầu lượt mới và quan sát ba sự kiện attempt, hai wait rồi một success. Đầu ra cuối có đúng hai khóa học dom/events, calls=3 và các điều khiển được mở lại; không có khoảng nghỉ sau thành công. Với random cố định 0,5 trong harness và attempt 80 ms, mô hình tính tay kết thúc ở 540 ms; đó không phải lời hứa đo thời gian thật.

**Nhánh biên bắt buộc:** chọn “Chỉ dẫn chờ vượt ngân sách” phải dừng BUDGET sau một lần fixture, không tạo sleep 20 giây hoặc giảm chỉ dẫn. Bấm Dừng trong khoảng nghỉ phải kết thúc bằng reason hủy và không bắt đầu lần kế tiếp; thử hai nhánh trên các lượt độc lập.

Dữ kiện cố định:

- Đích trong `Request` chỉ là nhãn `https://catalog.example.test/courses`; không có thao tác gửi.
- Thành công trả hai khóa học `dom`/`events`.
- Mỗi lượt tạo fixture mới; một ca không để lại số đếm cho ca sau.
- Mọi lần thực hiện có độ trễ mô phỏng 80 ms, trừ ca timeout là 900 ms.
- Không cookie, bí mật, storage, worker nền hay truy cập tài nguyên bên ngoài.
- Nút tự kiểm dùng tham số nhỏ cho các hàm thuần/điều phối, không phát sinh traffic.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="connect-src 'none'">
<title>Phòng thử retry ngoại tuyến</title>
<style>
body{font:1rem/1.55 system-ui;max-width:58rem;margin:2rem auto;padding:0 1rem}
label,button,select{font:inherit}button,select{margin:.3rem;padding:.45rem}
:focus-visible{outline:3px solid #1762b2;outline-offset:3px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f4f8;padding:1rem}
#status{min-height:2em}li{margin:.4rem 0}
</style>
</head>
<body>
<h1>Retry ngoại tuyến có giới hạn</h1>
<p>Chỉ mô phỏng danh mục cố định. Trang này không gọi mạng.</p>
<form id="form">
<label for="scenario">Tình huống</label>
<select id="scenario">
<option value="ok">Thành công ngay</option>
<option value="recover">503 hai lần rồi thành công</option>
<option value="throttle">429, chờ ít nhất một giây</option>
<option value="date">503 với HTTP-date</option>
<option value="long">Chỉ dẫn chờ vượt ngân sách</option>
<option value="exhaust">Hết ba lần</option>
<option value="missing">404 không tự thử lại</option>
<option value="badJson">JSON sai cú pháp</option>
<option value="badShape">JSON sai cấu trúc</option>
<option value="slow">Timeout lần đầu rồi thành công</option>
<option value="temporary">Lỗi tạm thời được fixture xác định</option>
<option value="badHint">Chỉ dẫn chờ ngoài hợp đồng</option>
</select>
<button id="start" type="submit">Bắt đầu lượt mới</button>
<button id="cancel" type="button" disabled>Dừng</button>
<button id="test" type="button">Tự kiểm logic</button>
</form>
<p id="status" role="status" aria-live="polite">Sẵn sàng.</p>
<ul id="catalog"></ul>
<h2>Nhật ký mô hình</h2>
<pre id="log" tabindex="0"></pre>
<script>
"use strict";

class RetryFault extends Error {
  constructor(kind, details = {}) {
    super(kind);
    this.name = "RetryFault";
    this.kind = kind;
    this.status = details.status ?? null;
    this.retryAt = details.retryAt ?? null;
  }
}

const browserClock = {
  now: () => performance.now(),
  wallNow: () => Date.now(),
  set: (fn, ms) => setTimeout(fn, ms),
  clear: id => clearTimeout(id)
};

function checkpoint(signal) {
  if (signal?.aborted) throw signal.reason;
}

function scopeFor(parent, ms, kind, clock) {
  const controller = new AbortController();
  const forward = () => controller.abort(parent.reason);
  let timer = null;
  if (parent?.aborted) forward();
  else {
    parent?.addEventListener("abort", forward, { once: true });
    timer = clock.set(
      () => controller.abort(new RetryFault(kind)), ms
    );
  }
  return {
    signal: controller.signal,
    dispose() {
      if (timer !== null) clock.clear(timer);
      parent?.removeEventListener("abort", forward);
    }
  };
}

function awaitWithSignal(work, signal) {
  checkpoint(signal);
  return new Promise((resolve, reject) => {
    let settled = false;
    function finish(fn, value) {
      if (settled) return;
      settled = true;
      signal.removeEventListener("abort", abort);
      fn(value);
    }
    function abort() { finish(reject, signal.reason); }
    signal.addEventListener("abort", abort, { once: true });
    if (signal.aborted) { abort(); return; }
    Promise.resolve().then(() => {
      checkpoint(signal);
      return work();
    }).then(
      value => finish(resolve, value),
      error => finish(reject, error)
    );
  });
}

function sleep(ms, signal, clock) {
  checkpoint(signal);
  return new Promise((resolve, reject) => {
    let timer = null;
    function cleanup() {
      if (timer !== null) clock.clear(timer);
      signal.removeEventListener("abort", abort);
    }
    function abort() {
      cleanup();
      reject(signal.reason);
    }
    signal.addEventListener("abort", abort, { once: true });
    if (signal.aborted) { abort(); return; }
    timer = clock.set(() => {
      cleanup();
      try { checkpoint(signal); resolve(); }
      catch (error) { reject(error); }
    }, ms);
  });
}

function retryAfterMs(raw, receivedWall) {
  if (raw === null) return null;
  const value = raw.trim();
  if (/^[0-9]+$/.test(value)) {
    const seconds = Number(value);
    if (!Number.isSafeInteger(seconds) ||
        seconds > Number.MAX_SAFE_INTEGER / 1000) {
      throw new RetryFault("HINT");
    }
    return seconds * 1000;
  }
  const imf = /^(Mon|Tue|Wed|Thu|Fri|Sat|Sun), [0-9]{2} (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2} GMT$/;
  if (!imf.test(value)) throw new RetryFault("HINT");
  const parsed = Date.parse(value);
  if (!Number.isFinite(parsed) ||
      new Date(parsed).toUTCString() !== value) {
    throw new RetryFault("HINT");
  }
  return Math.max(0, parsed - receivedWall);
}

function jitterMs(attemptNo, policy, random) {
  const r = random();
  if (!Number.isFinite(r) || r < 0 || r >= 1) {
    throw new RetryFault("CONFIG");
  }
  const windowMs = Math.min(
    policy.capMs, policy.baseMs * 2 ** (attemptNo - 1)
  );
  return Math.floor(r * (windowMs + 1));
}

function validatePolicy(policy) {
  const { maxAttempts, baseMs, capMs, attemptMs, totalMs } = policy;
  if (!Number.isInteger(maxAttempts) ||
      maxAttempts < 1 || maxAttempts > 5 ||
      !Number.isInteger(baseMs) || baseMs < 1 ||
      !Number.isInteger(capMs) || capMs < baseMs || capMs > 5000 ||
      !Number.isInteger(attemptMs) || attemptMs < 1 ||
      !Number.isInteger(totalMs) || totalMs < 1 ||
      attemptMs > 10000 || totalMs > 15000) {
    throw new RetryFault("CONFIG");
  }
}

function mayRetry(error) {
  return error instanceof RetryFault && (
    error.kind === "TEMPORARY" ||
    error.kind === "ATTEMPT_TIMEOUT" ||
    (error.kind === "HTTP" &&
      [429, 502, 503, 504].includes(error.status))
  );
}

async function retryRead({
  attempt, policy, signal, random = Math.random,
  clock = browserClock, onEvent = () => {}
}) {
  validatePolicy(policy);
  const started = clock.now();
  const deadline = started + policy.totalMs;
  const whole = scopeFor(signal, policy.totalMs, "BUDGET", clock);
  const emit = event => onEvent(Object.freeze({
    elapsed: Math.max(0, Math.round(clock.now() - started)), ...event
  }));
  try {
    for (let a = 1; a <= policy.maxAttempts; a++) {
      checkpoint(whole.signal);
      const remaining = deadline - clock.now();
      if (remaining <= 0) throw new RetryFault("BUDGET");
      emit({ phase: "attempt", attempt: a });
      const limit = Math.min(policy.attemptMs, remaining);
      const one = scopeFor(
        whole.signal, limit,
        limit < remaining ? "ATTEMPT_TIMEOUT" : "BUDGET", clock
      );
      let failure;
      let result;
      try {
        const courses = await awaitWithSignal(
          () => attempt({ signal: one.signal, attemptNo: a }),
          one.signal
        );
        checkpoint(whole.signal);
        if (clock.now() >= deadline) throw new RetryFault("BUDGET");
        result = { courses, attempts: a };
      } catch (error) {
        checkpoint(whole.signal);
        if (clock.now() >= deadline) throw new RetryFault("BUDGET");
        failure = error;
      } finally {
        one.dispose();
      }
      if (result) {
        emit({ phase: "success", attempt: a });
        return result;
      }
      if (!mayRetry(failure)) throw failure;
      if (a === policy.maxAttempts) {
        throw new RetryFault("EXHAUSTED", { status: failure.status });
      }
      const jitter = jitterMs(a, policy, random);
      const floor = failure.retryAt === null ? 0 :
        Math.max(0, Math.ceil(failure.retryAt - clock.now()));
      const delay = floor + jitter;
      const left = deadline - clock.now();
      if (!Number.isFinite(delay) || delay >= left) {
        throw new RetryFault("BUDGET", { status: failure.status });
      }
      emit({
        phase: "wait", attempt: a, delay,
        jitter, serverRemaining: floor, status: failure.status
      });
      await sleep(delay, whole.signal, clock);
      checkpoint(whole.signal);
    }
    throw new RetryFault("CONFIG");
  } finally {
    whole.dispose();
  }
}

function readCourses(value) {
  if (!value || typeof value !== "object" || Array.isArray(value) ||
      !Array.isArray(value.courses) || value.courses.length > 6) {
    throw new RetryFault("SCHEMA");
  }
  const ids = new Set();
  const rows = value.courses.map(row => {
    if (!row || typeof row !== "object" || Array.isArray(row) ||
        typeof row.id !== "string" ||
        !/^[a-z][a-z0-9-]{0,20}$/.test(row.id) ||
        ids.has(row.id) || typeof row.title !== "string" ||
        row.title.trim().length < 1 || row.title.length > 80) {
      throw new RetryFault("SCHEMA");
    }
    ids.add(row.id);
    return Object.freeze({ id: row.id, title: row.title.trim() });
  });
  return Object.freeze(rows);
}

function catalogAttempt(transport, clock = browserClock) {
  return async ({ signal, attemptNo }) => {
    checkpoint(signal);
    const request = new Request("https://catalog.example.test/courses", {
      method: "GET", credentials: "omit",
      headers: { Accept: "application/json" }, signal
    });
    const response = await transport(request, { signal, attemptNo });
    checkpoint(signal);
    const receivedMono = clock.now();
    const receivedWall = clock.wallNow();
    if (response.status === 0) throw new RetryFault("UNAVAILABLE");
    if (response.status !== 200) {
      let hint = null;
      try {
        if ([429, 503].includes(response.status)) {
          hint = retryAfterMs(
            response.headers.get("Retry-After"), receivedWall
          );
        }
      } finally {
        if (response.body && !response.body.locked) {
          try { await response.body.cancel(); } catch {}
        }
      }
      throw new RetryFault("HTTP", {
        status: response.status,
        retryAt: hint === null ? null : receivedMono + hint
      });
    }
    const type = response.headers.get("Content-Type") ?? "";
    if (type.split(";")[0].trim().toLowerCase() !== "application/json") {
      if (response.body && !response.body.locked) {
        try { await response.body.cancel(); } catch {}
      }
      throw new RetryFault("MEDIA");
    }
    let value;
    try { value = await response.json(); }
    catch {
      checkpoint(signal);
      throw new RetryFault("BODY_OR_JSON");
    }
    checkpoint(signal);
    return readCourses(value);
  };
}

const plans = Object.freeze({
  ok: ["ok"],
  recover: ["503", "503", "ok"],
  throttle: ["429", "ok"],
  date: ["date", "ok"],
  long: ["long", "ok"],
  exhaust: ["503", "503", "503"],
  missing: ["404"],
  badJson: ["badJson"],
  badShape: ["badShape"],
  slow: ["slow", "ok"],
  temporary: ["temporary", "ok"],
  badHint: ["badHint", "ok"]
});

function fixtureTransport(id, clock = browserClock) {
  if (!Object.hasOwn(plans, id)) throw new RetryFault("CONFIG");
  let calls = 0;
  const transport = async (request, { signal, attemptNo }) => {
    checkpoint(signal);
    if (request.url !== "https://catalog.example.test/courses" ||
        request.method !== "GET" || request.credentials !== "omit" ||
        request.body !== null || attemptNo !== calls + 1 ||
        calls >= plans[id].length) throw new RetryFault("CONFIG");
    const step = plans[id][calls++];
    await sleep(step === "slow" ? 900 : 80, signal, clock);
    if (step === "temporary") throw new RetryFault("TEMPORARY");
    if (step === "503") return new Response(null, { status: 503 });
    if (step === "404") return new Response(null, { status: 404 });
    if (["429", "long", "date", "badHint"].includes(step)) {
      const hints = {
        "429": "1", long: "20", badHint: "1.5",
        date: new Date(clock.wallNow() + 2000).toUTCString()
      };
      return new Response(null, {
        status: step === "429" || step === "long" ? 429 : 503,
        headers: { "Retry-After": hints[step] }
      });
    }
    const body = step === "badJson" ? '{"courses":[' :
      step === "badShape" ? JSON.stringify({ courses: 2 }) :
      JSON.stringify({ courses: [
        { id: "dom", title: "DOM căn bản" },
        { id: "events", title: "Sự kiện trình duyệt" }
      ] });
    return new Response(body, {
      status: 200, headers: { "Content-Type": "application/json" }
    });
  };
  return { transport, calls: () => calls };
}

async function runSelfChecks() {
  let count = 0;
  function check(ok, label) {
    if (!ok) throw new Error("SELF_CHECK: " + label);
    count++;
  }
  const wall = Date.UTC(2026, 0, 1);
  check(retryAfterMs(null, wall) === null, "missing");
  check(retryAfterMs("0", wall) === 0, "zero");
  check(retryAfterMs(" 2 ", wall) === 2000, "seconds");
  check(retryAfterMs(new Date(wall + 3000).toUTCString(), wall) ===
    3000, "date");
  check(retryAfterMs(new Date(wall - 1000).toUTCString(), wall) ===
    0, "past");
  for (const bad of ["", "-1", "1.5", "abc",
                     "999999999999999999999999"]) {
    let kind = "";
    try { retryAfterMs(bad, wall); } catch (e) { kind = e.kind; }
    check(kind === "HINT", "invalid hint");
  }
  const p = {
    maxAttempts: 3, baseMs: 200, capMs: 1200,
    attemptMs: 100, totalMs: 1000
  };
  check(jitterMs(1, p, () => 0) === 0, "jitter zero");
  check(jitterMs(1, p, () => .5) === 100, "jitter one");
  check(jitterMs(2, p, () => .5) === 200, "jitter two");
  check(jitterMs(5, p, () => .5) === 600, "cap");
  check(mayRetry(new RetryFault("HTTP", { status: 503 })), "503");
  check(!mayRetry(new RetryFault("HTTP", { status: 404 })), "404");
  check(!mayRetry(new TypeError("local")), "unknown");
  check(!mayRetry(new RetryFault("SCHEMA")), "schema");
  const tiny = { ...p, baseMs: 1, capMs: 1 };
  let calls = 0;
  const events = [];
  const success = await retryRead({
    policy: tiny, random: () => 0,
    onEvent: event => events.push(event),
    attempt: async () => {
      calls++;
      if (calls < 3) throw new RetryFault("TEMPORARY");
      return [];
    }
  });
  check(success.attempts === 3 && calls === 3, "three attempts");
  check(events.filter(e => e.phase === "wait").length === 2,
    "two waits");
  calls = 0;
  try {
    await retryRead({
      policy: tiny, random: () => 0,
      attempt: async () => {
        calls++;
        throw new RetryFault("HTTP", { status: 404 });
      }
    });
    check(false, "404 must reject");
  } catch (e) {
    check(e.kind === "HTTP" && calls === 1, "404 stops");
  }
  const controller = new AbortController();
  const reason = new RetryFault("CANCELLED");
  controller.abort(reason);
  calls = 0;
  try {
    await retryRead({
      policy: tiny, signal: controller.signal,
      attempt: async () => { calls++; return []; }
    });
    check(false, "abort must reject");
  } catch (e) {
    check(e === reason && calls === 0, "pre-abort");
  }
  return count;
}

const form = document.getElementById("form");
const choose = document.getElementById("scenario");
const start = document.getElementById("start");
const cancel = document.getElementById("cancel");
const test = document.getElementById("test");
const status = document.getElementById("status");
const log = document.getElementById("log");
const catalog = document.getElementById("catalog");
const policy = Object.freeze({
  maxAttempts: 3, baseMs: 200, capMs: 1200,
  attemptMs: 500, totalMs: 2800
});
let active = null;

function busy(value) {
  choose.disabled = value;
  start.disabled = value;
  test.disabled = value;
  cancel.disabled = !value;
}
function showRows(rows) {
  const nodes = rows.map(row => {
    const li = document.createElement("li");
    li.textContent = row.id + ": " + row.title;
    return li;
  });
  catalog.replaceChildren(...nodes);
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  if (active) return;
  const job = new AbortController();
  active = job;
  busy(true);
  catalog.replaceChildren();
  log.textContent = "";
  status.textContent = "Đang đọc danh mục ngoại tuyến…";
  let fixture;
  try {
    fixture = fixtureTransport(choose.value);
    const result = await retryRead({
      attempt: catalogAttempt(fixture.transport),
      policy, signal: job.signal,
      onEvent: entry => {
        log.textContent += JSON.stringify(entry) + "\n";
        if (entry.phase === "wait") {
          status.textContent = "Đang đợi " + entry.delay +
            " ms trước lần tiếp theo.";
        } else if (entry.phase === "attempt") {
          status.textContent = "Đang thực hiện lần " + entry.attempt + ".";
        }
      }
    });
    checkpoint(job.signal);
    showRows(result.courses);
    status.textContent = "Thành công sau " + result.attempts + " lần.";
  } catch (error) {
    const known = error instanceof RetryFault ? error.kind : "UNEXPECTED";
    status.textContent = "Lượt kết thúc: " + known +
      ". Không có lần tự thử lại nào đang chờ.";
  } finally {
    if (fixture) log.textContent += "calls=" + fixture.calls() + "\n";
    if (active === job) {
      active = null;
      busy(false);
    }
  }
});
cancel.addEventListener("click", () => {
  active?.abort(new RetryFault("CANCELLED"));
});
test.addEventListener("click", async () => {
  if (active) return;
  choose.disabled = start.disabled = test.disabled = true;
  try {
    const count = await runSelfChecks();
    status.textContent = "PASS: " + count + " điều kiện logic.";
  } catch {
    status.textContent = "Tự kiểm không đạt; chưa thể nhận là logic đúng.";
  } finally {
    choose.disabled = start.disabled = test.disabled = false;
  }
});
</script>
</body>
</html>
```

### 6.1. Đọc đường đi của một lần thất bại

Một lần thử gồm dựng `Request` mới, gọi fixture, xét HTTP, đọc JSON và xác thực danh mục. Hết 500 ms trước khi xong toàn bộ phần đó tạo `ATTEMPT_TIMEOUT`. HTTP lỗi có body được bỏ khi có thể; lỗi dọn body không tự thay một phản hồi HTTP bằng kết luận mất mạng.

Sau thất bại, `retryRead` kiểm tra tín hiệu toàn lượt trước. Vì vậy khi người dùng Dừng, lỗi hủy của lượt không bị đổi thành lỗi tạm thời của một lần và không lên lịch thêm.

Tiếp theo, nó xét loại lỗi, số lần, thời gian còn lại và khoảng chờ. Chỉ khi mọi điều kiện đạt mới phát sự kiện `wait` và đặt timer nghỉ. `onEvent` là điểm quan sát, không được phép lén bắt đầu retry khác. Nếu observer ném lỗi, lượt kết thúc; đây là lỗi quan sát của ứng dụng, không có lý do gọi nguồn thêm lần nữa. Cụ thể, emit success nằm ngoài catch của attempt và sau one.dispose(): lỗi tại success không quay lại mayRetry, kể cả khi observer dùng cùng lớp RetryFault.

### 6.2. Vì sao mỗi attempt cần đối tượng mới?

GET của bài không có body nên xây `Request` mới rẻ và rõ. `Response` của mỗi lần cũng mới, chỉ đọc body một lần. Không giữ Response lỗi cũ để “thử json lần nữa”, không dùng lại body đã tiêu thụ làm đầu vào của lần mới.

Đây không phải mẫu gửi lại mọi Request bằng clone. Với thao tác khác, khả năng tái tạo body và khả năng lặp nghiệp vụ đều phải được quyết định riêng.

### 6.3. Vì sao có cả timer và so đồng hồ?

Timer chủ động phát signal; so đồng hồ bảo vệ điểm quyết định nếu môi trường chạy callback chậm. `deadline` dùng cùng `clock.now` xuyên suốt. Khi khoảng ngủ thức dậy muộn, vòng lặp đầu kiểm tra ngân sách trước khi gọi fixture.

Không có lời hứa ngắt JavaScript đang chạy đồng bộ đúng tại deadline. Một đoạn tính toán đồng bộ dài vẫn có thể giữ event loop; mã chỉ có thể đối chiếu khi lấy lại quyền chạy. Giới hạn trong bài là hợp đồng chờ và chặn các lần tiếp theo, không phải bộ lập lịch thời gian thực.

### 6.4. Vì sao không đặt số lần không giới hạn?

Cap của backoff chỉ chặn khoảng chờ, không chặn số lần thực hiện. Lặp mãi với cap vẫn có thể duy trì công việc không cần thiết. Demo kết hợp trần ba lần, deadline, hủy và số ca đóng.

Nút Bắt đầu tạo lượt mới chỉ phục vụ phòng thử độc lập. Nó không lưu cooldown qua các lượt hoặc tab. **Không thay fixture bằng nguồn thật rồi dùng nút này để bỏ qua chỉ dẫn còn hiệu lực.** Sản phẩm cần quản lý thời điểm cho phép ở cấp chính sách phù hợp và vô hiệu hóa thao tác đến lúc đó; bài không tuyên bố có cơ chế ấy.

## 7. Hành trình thực hành có kết quả đối chiếu

Mỗi hàng bắt đầu từ một lượt mới; không cộng dồn calls giữa các hàng.

| Ca | Kết quả dự kiến | Số lần fixture | Dữ kiện cần xem |
| --- | --- | --- | --- |
| Thành công ngay | Hai khóa học, không có wait | 1 | attempt → success |
| 503 hai lần | Thành công lần 3 | 3 | Hai wait; jitter trong 0–200 và 0–400 |
| 429 | Thành công lần 2 | 2 | wait đầu có serverRemaining gần 1000, không bị cắt về 200 |
| HTTP-date | Thường thành công lần 2 theo lịch fixture | 2 nếu đủ ngân sách | Khoảng chờ lịch khoảng hơn một đến hai giây, tùy mốc giây lúc tạo |
| Chỉ dẫn quá dài | BUDGET, không có lần 2 | 1 | Không sleep 20 giây, không sleep rút ngắn |
| Hết ba lần | EXHAUSTED | 3 | Không wait sau attempt 3 |
| 404 | HTTP | 1 | Không tự thử lại |
| JSON sai | BODY_OR_JSON | 1 | Không đổi thông báo thành mất mạng |
| Sai cấu trúc | SCHEMA | 1 | Không retry để “hy vọng JSON khác” |
| Timeout lần đầu | Thành công lần 2 theo lịch bình thường | 2 | Lần 1 dừng chờ khoảng 500 ms, không chờ đủ 900 ms |
| Tạm thời đã biết | Thành công lần 2 | 2 | TEMPORARY chỉ là nhãn fixture |
| Chỉ dẫn “1.5” | HINT | 1 | Parser bảo thủ, không xem 1.5 giây là hợp lệ |

Đây là **kỳ vọng dưới lịch thực thi bình thường**, không cam kết thời gian chính xác. Khi tab bị treo hoặc bị trì hoãn, BUDGET có thể kết thúc sớm hơn số lần dự kiến. Ngân sách được ưu tiên hơn việc cố đủ số lần.

Thử thêm:

1. Chọn 429, đợi nhật ký wait, bấm Dừng. Không có attempt 2; điều khiển dùng lại được.
2. Chọn Timeout, bấm Dừng khi attempt 1 còn chạy. Kết quả CANCELLED, không lên lịch retry timeout.
3. Chạy lại ca thành công sau một lỗi. Danh mục không còn thông báo lỗi cũ cạnh kết quả mới.
4. Bấm tự kiểm. Bản gốc hiện `PASS: 22 điều kiện logic`. Nếu không đạt, không suy đoán “browser không hỗ trợ retry”; trước hết kiểm tra bản chép mã.

### 7.1. Những điều nhật ký không chứng minh

`calls=3` chỉ đếm lần gọi hàm fixture, không đếm gói tin HTTP, kết nối TCP hoặc yêu cầu máy chủ. `elapsed` là thời gian đồng hồ ở nơi chạy mã, không phải độ trễ dịch vụ. Không có nguồn thật để đo tải, hiệu quả backoff, hành vi CDN hay khả năng giảm lỗi.

Log không in URL tùy ý, body lỗi, token hoặc stack. Danh mục hiển thị bằng `textContent`. Các biện pháp này tạo một ví dụ dễ kiểm soát; chúng không thay thế đánh giá riêng về bảo mật và khả năng tiếp cận cho ứng dụng thật.

## 8. Kiểm thử chính sách bằng dữ kiện kiểm soát

### 8.1. Tách kiểm thử công thức khỏi thời gian

Kiểm thử `jitterMs` với random cố định, không chờ timer:

```javascript
const p = {
  maxAttempts: 3, baseMs: 200, capMs: 1200,
  attemptMs: 500, totalMs: 2800
};
console.assert(jitterMs(1, p, () => 0) === 0);
console.assert(jitterMs(1, p, () => 0.5) === 100);
console.assert(jitterMs(2, p, () => 0.5) === 200);
console.assert(jitterMs(5, p, () => 0.5) === 600);
```

Đặt đoạn này trong cùng scope script, sau các hàm của demo, hoặc trong một harness chép đúng các hàm cần thử. Nó không phải chương trình độc lập không có khai báo.

### 8.2. Ma trận cần có khi thay đổi bộ điều phối

| Nhóm | Đầu vào kiểm soát | Điều phải assert |
| --- | --- | --- |
| Số lần | Tất cả lần đều TEMPORARY | Số lần bằng maxAttempts, số wait bằng maxAttempts − 1 |
| Thành công | Tạm thời rồi thành công | Không có thêm gọi hoặc wait sau thành công |
| HTTP dừng | 404 ở lần 1 | Giữ lỗi HTTP; chỉ một lần |
| Hủy trước | Signal đã aborted | Không gọi attempt, giữ nguyên reason |
| Hủy khi nghỉ | Abort sau event wait | Timer nghỉ được dọn, không có lần tiếp |
| Hủy khi đọc | Abort trong transport | Signal con nhận hủy, không commit |
| Timeout từng lần | Nguồn hợp tác với signal | Có thể retry theo chính sách đọc |
| Deadline | Chờ thức dậy sau ngân sách | Không bắt đầu attempt tiếp |
| Retry-After dài | Floor vượt thời gian còn | BUDGET, không thu nhỏ floor |
| Dữ liệu | HTTP 200 nhưng JSON/schema sai | Không retry |
| Observer | onEvent ném lỗi | Không thử nguồn thêm lần vì lỗi observer |
| Dọn dẹp | Kết thúc mọi nhánh | Timer và listener do lượt tạo đã được bỏ |

Khi dùng đồng hồ giả, cần điều khiển cả timer và `clock.now` nhất quán, rồi chạy các microtask của Promise giữa bước tiến thời gian. Đổi setTimeout thành callback tức thì trong khi giữ đồng hồ thật không đủ để chứng minh nhánh deadline.

### 8.3. Ranh giới của bằng chứng

Tự kiểm trong trang tập trung vào parser/công thức/phân loại và vài đường điều phối. Kiểm thử bằng Node với `Request`/`Response`/AbortController gốc của Node xác nhận được hành vi ở runtime đó. DOM shim chỉ xác nhận logic gọi phương thức mô phỏng.

Không gọi các bằng chứng đó là thử trình duyệt, mạng, tốc độ thực hoặc công nghệ hỗ trợ. Cần đánh dấu **chưa kiểm thử** cho những phần chưa thực hiện, kể cả khi bài có label, focus style và vùng thông báo. Khi đánh giá tích hợp trình duyệt thật, cần thử điều khiển bàn phím, nút Dừng, tab nền và thông báo trạng thái bằng công cụ thực tế của môi trường mục tiêu.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân trong thiết kế | Hướng sửa |
| --- | --- | --- |
| maxRetries=3 nhưng không ai biết tổng mấy lần | Tên biến không chỉ rõ có tính lần đầu không | Dùng maxAttempts; viết rõ bảng đếm |
| Dịch vụ đang bận mà gọi lại tức thì nhiều lần | Mỗi catch tự gọi lại | Chỉ một nơi quyết định, có backoff và số lần hữu hạn |
| Mọi client vẫn cùng mốc chờ | Chỉ tăng 200/400/800 cố định | Thêm jitter trong cửa sổ, không bỏ trần |
| Đặt cap là tưởng đã an toàn | Chỉ chặn delay, không chặn calls | Cần thêm maxAttempts và totalMs |
| Chờ ngắn hơn Retry-After | Lấy min giữa mọi giới hạn | Giữ floor; không đủ ngân sách thì dừng |
| Retry JSON sai cấu trúc | Bắt cả parse/schema như lỗi tạm thời | Tách ranh giới và không retry lỗi dữ liệu |
| Hủy rồi vẫn có attempt tiếp | Khoảng nghỉ không nghe signal hoặc thiếu checkpoint | Hủy cả nghỉ; kiểm tra trước khi gọi nguồn |
| Nguồn đã thành công mà UI còn bị ghi lại | Vòng lặp/callback thừa vẫn hoạt động | Return ngay, dọn timer/listener, quản lý chủ sở hữu lượt |
| Thấy TypeError là khẳng định mất mạng | Suy nguyên nhân từ tên ngoại lệ | Ghi điều quan sát được; lỗi chưa phân loại dừng |
| Retry ba lần ở nhiều tầng | Không có chủ sở hữu chính sách | Kiểm tra SDK/adapter/controller trước khi thêm |
| Bỏ qua deadline để “đủ ba lần” | Số lần được xem là mục tiêu bắt buộc | Đó là trần; ngân sách/hủy kết thúc sớm |
| Test ngủ vài ms rồi đo chính xác bằng đồng hồ thật | Nhầm lịch timer với thời điểm thực thi | Tiêm clock/random, kiểm tra invariant thay thời gian mong manh |

## Bài thực hành

Mỗi bài bắt đầu từ bản HTML gốc, không cộng dồn sửa đổi từ bài trước. Không thay transport bằng mạng thật và không thêm mục nhập URL, tài khoản hay header tùy ý.

### Bài 1. Lập bảng trước khi chạy

Giữ `maxAttempts = 3`, `baseMs = 200`, `capMs = 1200`, không có chỉ dẫn máy chủ. Giả sử random luôn là 0,5, mỗi attempt mất 80 ms.

Tính thời điểm bắt đầu các attempt và thời điểm kết thúc cho ca recover. Bỏ qua thời gian xử lý JavaScript trong mô hình tính tay. Giải thích vì sao đây không phải assertion thời gian browser thật.

### Bài 2. Giảm số lần mà không sửa fixture

Đổi riêng maxAttempts thành 2, giữ ca recover có kế hoạch `503,503,ok`. Dự đoán calls, số wait và lỗi cuối. Không xóa phần tử ok trong fixture để ép kết quả.

### Bài 3. Chứng minh không cắt ngắn chỉ dẫn

Với thời điểm hiện tại là 1000 trên đồng hồ đơn điệu, lỗi có `retryAt = 6000`, `deadline = 4500` và jitter 100 ms:

1. Tính floor và delay.
2. Xác định có được đặt sleep không.
3. Viết một kiểm tra nhỏ của phép quyết định, không dùng timer thật.

### Bài 4. Kiểm tra hủy lúc nghỉ

Dùng ca recover, random cố định 0,5. Trong onEvent, khi nhận wait đầu tiên, phát hủy bằng cùng controller của lượt. Viết harness trong cùng script nhưng **không gọi qua handler giao diện**. Assert attempt chỉ được gọi một lần và lỗi giữ đúng object reason.

### Bài 5. Tổng hợp ranh giới lỗi nguồn và lỗi quan sát

Tạo attempt thử nghiệm trả một ngoại lệ `Error("lỗi xử lý cục bộ")` ngay lần đầu. Chạy retryRead với policy gốc. Assert ngoại lệ được giữ nguyên, calls=1, không có wait. Sau đó kiểm tra một attempt trả thành công ngay nhưng onEvent ném một RetryFault("TEMPORARY") riêng tại success: vẫn chỉ gọi attempt một lần, giữ nguyên lỗi observer, không phát wait hoặc thực hiện lại. Giải thích vì sao tên lớp lỗi không được mở rộng quyền thử lại sang callback quan sát.

<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

### Bài 1

Attempt 1 bắt đầu 0, thất bại ở 80. Jitter đầu 100 nên attempt 2 bắt đầu 180, thất bại 260. Jitter thứ hai 200 nên attempt 3 bắt đầu 460, thành công 540 ms. Tổng hai khoảng nghỉ 300 và ba lần thực hiện 240.

Mô hình tính tay giả định không có trì hoãn scheduler, timer và thao tác kiểm tra không tốn thời gian. Browser thật có thể chạy muộn, còn jitter thật thay đổi. Điều cần bảo vệ là không thực hiện sau deadline và không vượt số lần.

### Bài 2

Hai lần thực hiện, một wait, EXHAUSTED sau lỗi thứ hai. Phần tử ok không được chạm tới. Không có khoảng chờ sau lỗi ở lần cuối.

### Bài 3

floor = 5000 ms; delay = 5100 ms; còn 3500 ms. Phải dừng BUDGET, không sleep 3500 hay 1200 để thử lại sớm.

```javascript
const now = 1000;
const retryAt = 6000;
const deadline = 4500;
const floor = Math.max(0, Math.ceil(retryAt - now));
const delay = floor + 100;
console.assert(floor === 5000);
console.assert(delay === 5100);
console.assert(delay >= deadline - now); // dừng, không lên lịch
```

### Bài 4

Đặt hàm dưới sau các khai báo core trong script rồi gọi bằng `await checkCancelDuringWait()` từ harness cùng scope. Không chạy đồng thời với thao tác trang nếu dùng để quan sát riêng.

```javascript
async function checkCancelDuringWait() {
  const controller = new AbortController();
  const reason = new RetryFault("CANCELLED");
  let calls = 0;
  try {
    await retryRead({
      policy: {
        maxAttempts: 3, baseMs: 200, capMs: 1200,
        attemptMs: 500, totalMs: 2800
      },
      signal: controller.signal,
      random: () => 0.5,
      attempt: async () => {
        calls++;
        throw new RetryFault("TEMPORARY");
      },
      onEvent: event => {
        if (event.phase === "wait") controller.abort(reason);
      }
    });
    throw new Error("Đáng lẽ phải hủy");
  } catch (error) {
    if (error !== reason || calls !== 1) {
      throw new Error("Không giữ đúng hủy hoặc số lần");
    }
  }
  return true;
}
```

Signal đã hủy trước khi sleep được tạo, nên checkpoint của sleep ném ngay. Không có timer nghỉ hoặc attempt thứ hai. Trường hợp abort sau khi timer nghỉ đã được tạo vẫn cần phép thử riêng để kiểm tra cleanup listener/timer.

### Bài 5

```javascript
async function checkUnknownStops() {
  const original = new Error("lỗi xử lý cục bộ");
  let calls = 0;
  let waits = 0;
  try {
    await retryRead({
      policy: {
        maxAttempts: 3, baseMs: 200, capMs: 1200,
        attemptMs: 500, totalMs: 2800
      },
      attempt: async () => { calls++; throw original; },
      onEvent: event => { if (event.phase === "wait") waits++; }
    });
    throw new Error("Đáng lẽ phải thất bại");
  } catch (error) {
    if (error !== original || calls !== 1 || waits !== 0) {
      throw new Error("Lỗi chưa phân loại đã bị thử lại");
    }
  }
  return true;
}
```

Không có bằng chứng lỗi này tạm thời hoặc nằm ở transport. Dừng giúp lộ lỗi hợp đồng/chương trình thay vì tạo thêm công việc.



Đối với lỗi quan sát, thêm hàm độc lập dưới trong cùng scope. Mỗi phép kiểm tra tạo lượt mới, không dùng fixture của handler giao diện:

```javascript
async function checkObserverStops() {
  const observerError = new RetryFault("TEMPORARY");
  const events = [];
  let calls = 0;
  try {
    await retryRead({
      policy: {
        maxAttempts: 3, baseMs: 200, capMs: 1200,
        attemptMs: 500, totalMs: 2800
      },
      random: () => 0,
      attempt: async () => { calls++; return []; },
      onEvent: event => {
        events.push(event.phase);
        if (event.phase === "success") throw observerError;
      }
    });
    throw new Error("Đáng lẽ observer phải làm lượt thất bại");
  } catch (error) {
    if (error !== observerError || calls !== 1 ||
        events.join(",") !== "attempt,success") {
      throw new Error("Lỗi observer đã lọt vào chính sách retry");
    }
  }
  return true;
}
```

Bản điều phối đặt sự kiện success sau khối catch dành riêng cho attempt và sau dọn scope con. Vì vậy kể cả observer ném lỗi có cùng lớp/tên với một lỗi tạm thời, lỗi ấy vẫn đi thẳng qua finally toàn lượt; không bị diễn giải lại thành lỗi nguồn. Đây là khác biệt về ranh giới xử lý, không phải bộ lọc message của Error.

</details>

## Câu hỏi tự kiểm tra

1. maxAttempts=3 cho phép tối đa bao nhiêu khoảng nghỉ và vì sao không có khoảng nghỉ sau lần cuối?
2. Jitter có làm một chỉ dẫn Retry-After dài hơn ngân sách trở thành được phép thực hiện không?
3. Vì sao capMs không phải giới hạn tổng thời gian chờ của một lượt?
4. Promise đã cho Response có bảo đảm json() và kiểm tra danh mục sẽ thành công không?
5. Tại sao phải so deadline sau khi timer thức dậy, dù đã đặt timer hủy toàn lượt?
6. Nếu callback quan sát ném RetryFault("TEMPORARY"), vì sao không được coi nó là lỗi transport tạm thời?

<details>
<summary>Đáp án sáu câu tự kiểm tra</summary>

1. Tối đa hai khoảng nghỉ: nghỉ chỉ nối một thất bại được phép thử lại với một lần thực hiện còn lại. Khi đã tới trần ba lần, không còn lần tiếp theo để chờ.
2. Không. Chỉ dẫn là thời điểm sớm nhất theo chính sách bài; cộng jitter chỉ giữ hoặc đẩy muộn hơn. Không đủ ngân sách thì dừng BUDGET chứ không giảm chỉ dẫn.
3. capMs chỉ chặn cửa sổ jitter của một khoảng nghỉ. Lượt còn có nhiều attempt, body đọc bất đồng bộ và Retry-After; totalMs cùng checkpoint mới giới hạn toàn lượt.
4. Không. HTTP, đọc body, cú pháp JSON và schema là các ranh giới khác nhau. Bài chỉ retry những lớp đã được hợp đồng cho phép, không retry parse/schema để che sai dữ liệu.
5. Timer có thể bị chạy muộn và không ngắt mã đồng bộ đang chiếm event loop. Kiểm tra đồng hồ trước lần gọi mới và sau await ngăn tiếp tục khi ngân sách đã hết.
6. Nguồn đã hoàn thành; lỗi phát sinh khi quan sát kết quả, không phải lúc thực hiện nguồn. Đặt emit success ngoài catch của attempt giữ nguyên lỗi đó và không mở thêm lần gọi, dù nó dùng cùng lớp lỗi.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng chỉ cho đọc danh mục cố định; không bao vòng retry quanh tác vụ ghi chưa có bảo đảm.
- [ ] maxAttempts tính cả lần đầu; test trần ba lần có nhiều nhất hai wait.
- [ ] Chỉ một tầng sở hữu retry; adapter và controller không nhân số lần ngầm.
- [ ] Danh sách lỗi được phép thử lại là tường minh; lỗi JSON/schema và ngoại lệ chưa biết dừng.
- [ ] Random được tiêm để kiểm thử hai đầu cửa sổ và cap, không assert thời gian ngẫu nhiên thật.
- [ ] Retry-After được phân tích theo phạm vi đã nêu; header hiện diện nhưng sai hợp đồng không bị bỏ qua.
- [ ] capMs không cắt chỉ dẫn chờ; chỉ dẫn vượt phần ngân sách còn lại kết thúc BUDGET không có lần gọi mới.
- [ ] Deadline dùng đồng hồ đơn điệu; HTTP-date chỉ chuyển từ giờ lịch một lần khi nhận phản hồi.
- [ ] Hủy tới cả scope từng lần và khoảng nghỉ, giữ đúng reason và dọn timer/listener trong finally.
- [ ] Lỗi observer tại attempt/wait/success không bị đổi thành lý do retry nguồn; test success ném RetryFault vẫn calls=1.
- [ ] UI xóa kết quả cũ khi bắt đầu lượt, mở lại điều khiển sau mọi đường kết thúc và không in dữ liệu nhạy cảm.
- [ ] Báo cáo ghi đúng runtime/shim đã dùng; browser, HTTP, bàn phím, AT và cooldown xuyên lượt chưa thử thì vẫn để chưa kiểm thử.

## Kết luận

Retry là một quyết định về **được phép lặp cái gì, chờ bao lâu và khi nào dừng**. Backoff và jitter chỉ xử lý phần thời điểm. Một thiết kế hoàn chỉnh còn cần phân loại lỗi, số lần hữu hạn, ngân sách toàn lượt, tôn trọng chỉ dẫn chờ, hủy và dọn dẹp, cùng bằng chứng kiểm thử đúng lớp.

Phòng thử này cố định dữ liệu và không dùng mạng để người học quan sát được quyết định. Nó không phải thư viện retry sản xuất, không quản lý cooldown qua tab/lượt, không thay chính sách chống trùng và không chứng minh hiệu quả giảm tải cho dịch vụ thật.

## Tài liệu tham khảo

- [RFC 9110, mục 9.2.2](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): điều kiện lặp yêu cầu và ngữ nghĩa idempotent.
- [RFC 9110, mục 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): hai dạng Retry-After; parser của bài cố ý hẹp hơn tập HTTP-date lịch sử.
- [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): 429 và chỉ dẫn chờ có thể đi kèm.
- [AWS Architecture Blog: Exponential Backoff and Jitter](https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter/): động cơ và các biến thể jitter; không lấy kết quả mô phỏng làm số đo của demo.
- [WHATWG Fetch](https://fetch.spec.whatwg.org/#fetch-method): Request/Response, Promise trả phản hồi và đọc body.
- [WHATWG DOM, Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): signal, reason và tích hợp hủy.
- [WHATWG HTML, Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): lịch timer và giới hạn suy luận thời điểm.
