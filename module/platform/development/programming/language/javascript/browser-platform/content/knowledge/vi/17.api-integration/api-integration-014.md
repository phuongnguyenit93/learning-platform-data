# Kết hợp nhiều API và giới hạn mức song song

> **Trọng tâm bài học:** Kết hợp danh mục, đề cương và tiến độ theo quan hệ phụ thuộc, đồng thời giới hạn số tác vụ đã nhận nhưng chưa kết thúc. **Nguyên tắc cốt lõi:** Giữ chỗ tới khi đọc và xác thực body xong, ghép theo định danh, rồi chỉ công bố phần dữ liệu đáp ứng chính sách của lượt hiện tại.

## Mục tiêu học tập

- Vẽ được phụ thuộc danh mục → tác vụ chi tiết → thẻ kết hợp, chỉ ra bước không được khởi động sớm.
- Phân biệt giới hạn đồng thời, giới hạn tốc độ bắt đầu và CPU song song bằng các chỉ số khác nhau.
- Xác định chính xác thời điểm nhận và nhả một chỗ khi mapper còn phải đọc, kiểm tra JSON.
- Kết hợp kết quả settled theo key và revision, phân loại complete, limited và unavailable mà không bịa giá trị thiếu.
- Kiểm chứng dừng nhận việc và chặn công bố sau hủy, kể cả khi một adapter không hợp tác.
- Thiết kế phép thử hữu hạn cho thứ tự ngược, lỗi nhánh và lỗi đồng bộ; báo đúng giới hạn của mock so với trình duyệt.


Một thẻ khóa học có thể lấy tiêu đề từ danh mục, số bài từ đề cương và tiến độ từ một nguồn khác. Viết ba lời gọi bất đồng bộ không khó. Phần khó là xác định lời gọi nào phụ thuộc lời gọi nào, có bao nhiêu việc được bắt đầu, một nhánh lỗi làm mất phần nào của giao diện và điều gì còn được công bố khi người dùng dừng.

Bài này xây dựng một bảng danh mục từ **ba nguồn logic chỉ đọc**. Tất cả dữ kiện nằm trong một tệp HTML. “Nguồn” ở đây là các adapter mô phỏng trả `Response` do chương trình tạo; không có máy chủ, endpoint, tài khoản hay lời gọi mạng. Người học tự bấm để giao từng kết quả, nhờ đó có thể kiểm tra thứ tự hoàn tất mà không đoán theo tốc độ máy.

## 1. Vẽ quan hệ dữ liệu trước khi chọn Promise

Ba câu hỏi nền là: đầu vào nào phải có trước, đơn vị nào chiếm một chỗ trong pool và kết quả thiếu phần nào vẫn có thể sử dụng. Cần biết `async/await`, Promise, `Response.json()`, `Map` và `AbortController` trước khi chạy ví dụ.

### 1.1. Độc lập không có nghĩa là được bắt đầu tùy lúc

Trong bài, danh mục gốc trả ba mã:

| Mã | Tiêu đề | Số bài trong nguồn đề cương | Số bài hoàn thành trong nguồn tiến độ |
| --- | --- | ---: | ---: |
| `dom` | DOM căn bản | 8 | 4 |
| `events` | Sự kiện | 6 | 1 |
| `components` | Web Components | 10 | 0 |

Hai cột số là dữ kiện của adapter, không được chép thẳng từ bảng vào renderer để lách phần đọc nguồn. Ứng dụng phải đọc danh mục để có tập mã hợp lệ, sau đó tạo hai việc cho mỗi mã:

1. Đọc đề cương: `outline:<id>`.
2. Đọc tiến độ: `progress:<id>`.

Đọc đề cương và tiến độ của cùng một mã không phụ thuộc nhau. Phép ghép cuối mới cần cả hai. Nhưng cả sáu việc đều phụ thuộc danh mục gốc. Không khởi động sáu việc trước rồi nói rằng lỗi danh mục đã ngăn công việc không cần thiết.

Đây là một đồ thị phụ thuộc nhỏ: danh mục → sáu tác vụ độc lập → ghép ba thẻ. Nếu một sản phẩm cần kết quả A để dựng đầu vào B, việc đặt A và B vào cùng `Promise.all` không xóa được phụ thuộc ấy.

### 1.2. Bốn khái niệm không nên gọi chung là “song song”

| Khái niệm | Câu hỏi nó trả lời | Ví dụ trong bài |
| --- | --- | --- |
| Quan hệ phụ thuộc | Việc này có đủ đầu vào chưa? | Chưa có mã danh mục thì chưa tạo detail task |
| Mức đồng thời | Có bao nhiêu tác vụ đã nhận nhưng chưa kết thúc? | Tối đa hai mapper đang hoạt động |
| Tốc độ bắt đầu | Trong một khoảng thời gian được bắt đầu bao nhiêu việc? | Bài không triển khai rate limiter |
| Thực thi CPU song song | Mã JavaScript có chạy trên các luồng tính toán khác nhau không? | Bài không tạo Web Worker |

Giới hạn hai việc đang hoạt động **không** đồng nghĩa với hai yêu cầu mỗi giây. Nếu mỗi việc rất ngắn, nhiều việc có thể nối tiếp nhau trong một giây. Cũng không có cơ sở nói rằng đổi `limit` từ một thành hai làm mã biến đổi dữ liệu nặng chạy trên hai lõi CPU. Promise không tự tạo worker; mô hình agent/event loop của nền tảng vẫn là một vấn đề riêng. [WHATWG HTML: agents và event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops)

Con số hai là lựa chọn có chủ đích cho phòng thực hành hữu hạn này, không phải khuyến nghị chung cho mọi dịch vụ.

## 2. Promise kết hợp kết quả, không thay bạn lập lịch

### 2.1. Promise.all dành cho hợp đồng cần đủ các nhánh

Khi mọi giá trị đều cần có, `Promise.all` cho một điểm chờ chung. Mảng kết quả theo thứ tự đầu vào; khi một Promise đầu vào bị từ chối, Promise tổng bị từ chối. Nó không cung cấp thao tác tự hủy những công việc còn lại. [ECMAScript: Promise.all](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.all)

Trong đoạn minh họa hoàn toàn tại chỗ sau, **việc gọi từng hàm trong map** tạo ra các Promise. Không phải `Promise.all` quyết định chờ cho tới lúc có chỗ trống rồi mới gọi hàm tiếp:

```javascript
async function combineRequiredLocally() {
  const jobs = [
    async () => ({ source: "catalog", revision: "r1" }),
    async () => ({ source: "outline", lessons: 8 })
  ];
  return Promise.all(jobs.map((job) => job()));
}
```

Nếu viết `const promises = tasks.map(startTask)` trước, rồi chia mảng `promises` thành nhóm hai để await, các việc có thể đã bắt đầu hết. Bạn chỉ giới hạn cách chờ, chưa giới hạn cách bắt đầu.

### 2.2. Promise.allSettled dành cho việc cần quan sát từng nhánh

`Promise.allSettled` chờ các đầu vào settle rồi trả từng trạng thái cùng giá trị hoặc lý do tương ứng. Nó không biến lý do lỗi thành dữ liệu hợp lệ, cũng không tự đặt mức đồng thời. [ECMAScript: Promise.allSettled](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.allsettled)

```javascript
async function inspectIndependentLocally() {
  const jobs = [
    async () => "Đề cương sẵn sàng",
    async () => { throw new Error("Nguồn mô phỏng chưa có"); }
  ];
  const outcomes = await Promise.allSettled(jobs.map((job) => job()));
  return outcomes.map((outcome) => outcome.status);
  // ["fulfilled", "rejected"], theo thứ tự jobs.
}
```

Pool trong bài dùng kết quả dạng settled cho sáu nhánh. Nó không gọi trực tiếp `Promise.allSettled` trên sáu lời gọi đã bắt đầu. Thay vào đó, chỉ tạo tối đa hai vòng worker logic; mỗi vòng lấy một tác vụ rồi chờ mapper của tác vụ ấy kết thúc trước khi lấy việc tiếp.

Từ “worker” ở đây chỉ là tên một hàm `async` chạy vòng lặp. Nó **không phải Web Worker**, tiến trình hay agent mới.

### 2.3. Fail-fast và dừng công việc là hai quyết định

Fail-fast của một Promise tổng là cách báo lỗi sớm cho bên chờ. Muốn dừng việc đang chạy phải có cơ chế hủy riêng và adapter phải hợp tác. Muốn không khởi động việc còn nằm trong hàng thì scheduler phải kiểm tra trước lần nhận tiếp.

Trong sản phẩm, có thể chọn dừng phần còn lại khi một phụ thuộc bắt buộc hỏng. Bài này chọn khác: **sau khi danh mục đã hợp lệ, tiếp tục thu kết quả của sáu nhánh để phân loại từng thẻ**. Một đề cương không có không làm biến mất hai thẻ còn lại. Đây là chính sách nội dung, không phải điều mà Promise tự suy ra.

### Sơ đồ vòng đời của một lượt đọc

Sơ đồ mô tả chính sách của lab: lỗi nhánh được thu riêng; hủy là điều kiện dừng chung chứ không phải một thẻ lỗi để tiếp tục công bố.

```mermaid
flowchart TD
  A["Bắt đầu với profile và limit cố định"] --> B["Đọc và kiểm tra danh mục"]
  B --> C{"Danh mục hợp lệ?"}
  C -->|Không| D["Lỗi trang, không tạo detail"]
  C -->|Có| E["Tạo tối đa sáu task theo mã danh mục"]
  E --> F{"Signal còn hiệu lực và có việc?"}
  F -->|Có| G{"Còn chỗ trong giới hạn?"}
  G -->|Không| H["Chờ mapper đã nhận settle"]
  H --> F
  G -->|Có| I["Nhận một chỉ số, gọi mapper"]
  I --> J["Chờ Response, đọc body và xác thực"]
  J --> S{"Signal đã bị hủy?"}
  S -->|Có| M
  S -->|Không| K["Ghi fulfilled hoặc rejected đúng ô"]
  K --> L["Nhả chỗ của mapper"]
  L --> F
  F -->|Không| M["Chờ mọi việc đã nhận kết thúc"]
  M --> N{"Lượt đã bị hủy?"}
  N -->|Có| O["Trả lý do hủy, không công bố thẻ"]
  N -->|Không| P["Ghép key và đối chiếu revision"]
  P --> Q["Áp chính sách bắt buộc và tùy chọn"]
  Q --> R["Công bố success, partial, error hoặc empty"]
```

Chỗ trống cho phép nhận tiếp; nó không cho phép vượt phụ thuộc. Trong mã, các vòng async tự tiếp tục sau await, không có vòng lặp bận để kiểm tra liên tục.

## 3. Hợp đồng của một chỗ trong pool

Một “chỗ” bắt đầu khi gọi mapper và kết thúc khi Promise của mapper settle. Mapper ở đây bao gồm:

- Chờ adapter giao `Response`.
- Kiểm tra mã HTTP và loại nội dung theo hợp đồng mô phỏng.
- Đọc JSON.
- Kiểm tra cấu trúc và chuẩn hóa phần dữ liệu.

Không nhả chỗ ngay khi nhận metadata nếu ứng dụng còn đang đọc body. Hai giai đoạn này không phải cùng một lời hứa; Fetch mô tả Promise trả phản hồi và các phương thức tiêu thụ body riêng. [WHATWG Fetch: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method), [Body mixin](https://fetch.spec.whatwg.org/#body-mixin)

Các bất biến của pool:

1. Chỉ số kế tiếp chỉ được nhận một lần.
2. Không có `await` giữa việc đọc `nextIndex` và tăng nó.
3. Không quá `limit` mapper chưa settle trong một lần chạy.
4. Kết quả của tác vụ thứ i luôn được ghi vào ô i.
5. Lỗi của một tác vụ được giữ tại ô của nó; không tự thử lại.
6. Khi signal đã hủy, không nhận thêm tác vụ.
7. Khi hủy, không trả một mảng thành công một phần như thể lượt đọc đã hoàn tất.

Pool chỉ nhận **mảng đặc tối đa sáu phần tử** và `limit` bằng một hoặc hai. Nó không phải thư viện lịch tổng quát: không có hàng vô hạn, ưu tiên, giới hạn theo dịch vụ, cache, retry hoặc rate limiter.

### 3.1. Giữ thứ tự theo đầu vào, ghép theo định danh

Đầu vào sau danh mục là:

```text
outline:dom
progress:dom
outline:events
progress:events
outline:components
progress:components
```

Bên hoàn tất trước được nhận việc tiếp theo, nhưng không được quyết định thứ tự thẻ. `results[index]` giữ thứ tự tác vụ. `combine()` sau đó lập bản đồ theo key và duyệt lại danh mục gốc.

Không ghép bằng cách lấy mảng số bài theo thứ tự hoàn tất rồi zip với mảng tiêu đề. Khi thời điểm hoàn tất thay đổi, cách ghép ấy có thể gán tiến độ của khóa này cho khóa khác mà không có lỗi JavaScript nào.

### 3.2. Chỉ số khác với tính nhất quán dữ liệu

Đúng `courseId` vẫn chưa đủ. Mọi nguồn của thẻ phải có phiên bản `revision` phù hợp; tiến độ cũng không được vượt số bài. Nếu đề cương thuộc `r1` mà tiến độ thuộc `r2`, ứng dụng không có bằng chứng chúng mô tả cùng một ảnh chụp.

Trong bài:

- Không có đề cương hợp lệ: thẻ `unavailable`.
- Có đề cương nhưng thiếu tiến độ: thẻ `limited`, hiện “tiến độ chưa có”.
- Có tiến độ khác phiên bản hoặc lớn hơn số bài: cũng `limited`, mã `INCONSISTENT`.
- Đủ hai nguồn phù hợp: thẻ `complete`.

“Chưa có tiến độ” không được đổi ngầm thành số không. Số không là dữ liệu hợp lệ của Web Components trong fixture; thiếu dữ liệu là một điều khác.

## 4. Hủy cả nhóm nhưng vẫn nói thật về việc còn chạy

`AbortController` không cưỡng bức mọi Promise tùy ý ngừng thực thi. Một API có thể bỏ qua signal; việc hủy cũng không thay thế quy tắc công bố kết quả của ứng dụng. [WHATWG DOM: aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities)

Bài dùng cùng signal cho danh mục và các nhánh. Adapter thông thường bỏ đăng ký listener và loại kết quả đang chờ khi hủy. Tình huống `ignores-abort` cố ý có một nhánh không hợp tác: `outline:dom` vẫn chờ người học giao kết quả.

Khi ấy:

1. Pool không nhận bốn việc còn xếp hàng.
2. Nhánh hợp tác kết thúc theo hủy.
3. Nhánh không hợp tác vẫn chiếm chỗ tới khi settle.
4. Lượt tổng vẫn đang chờ, không công bố danh mục.
5. Người học trả nốt kết quả bị giữ; Promise tổng từ chối bằng lý do hủy.
6. Chỉ lúc đó mới cho bắt đầu lượt khác.

Không dùng `Promise.race` để tuyên bố mọi công việc nền đã dừng. Phòng thực hành cũng không giả định một nguồn không hợp tác sẽ tự hoàn tất sau một khoảng thời gian cụ thể.

Giới hạn là **theo một lượt chạy trên trang này**. Trang không cho mở lượt mới khi lượt trước còn chờ nên các lượt không cộng dồn trong demo. Một pool riêng trong mỗi thành phần của sản phẩm không tự tạo ra trần đồng thời chung cho toàn ứng dụng hay nhiều tab.

## 5. Ví dụ hoàn chỉnh: ba nguồn logic, một hàng chờ hữu hạn

Lưu toàn bộ khối HTML dưới thành một tệp cục bộ rồi mở trong trình duyệt có `Response`, `AbortController`, `Object.hasOwn` và `Array.prototype.at`. Không cần package, máy chủ hay Internet. Không thay mã nguồn bằng dịch vụ thật trong bài thực hành.

**Kịch bản nghiệm thu đầu-cuối:** Chọn all-ok và limit 2, bấm Bắt đầu rồi trả catalog; quan sát đúng hai detail đầu. Trả liên tiếp cuối hàng và giữ outline DOM tới cuối: kết quả phải là ba thẻ theo DOM/Sự kiện/Web Components với 4/8, 1/6, 0/10, bảy lần start, hàng cuối rỗng. Chạy lại optional-error phải ra partial với tiến độ Sự kiện chưa có, không phải 0/6. Đây là đầu vào/kết quả của fixture, chưa là phép thử HTTP hay trình duyệt.

### 5.1. Những gì trang làm và không làm

- Danh mục tối đa ba khóa học; tối đa sáu việc chi tiết.
- Có chín profile cố định; không nhận URL, header hoặc nội dung yêu cầu từ người dùng.
- `Response` được dựng từ object nhúng nhỏ; không có `fetch()`, cookie, tài khoản hay lưu trữ bền vững.
- Hai nút giao kết quả cho phần tử đầu hoặc cuối hàng. Chúng điều khiển fixture, không điều khiển mạng.
- Các lỗi 503 là dữ kiện giả định, không phải phản hồi quan sát từ dịch vụ.
- Hủy không làm phát sinh lượt thử lại.
- CSP thể hiện ý định không kết nối, nhưng không thay cho việc đọc mã và kiểm thử.

Profile:

| Giá trị | Dữ kiện được thay đổi | Kết quả cuối khi trả hết, không hủy |
| --- | --- | --- |
| `all-ok` | Không thay | `success`, ba thẻ đầy đủ |
| `optional-error` | Tiến độ Sự kiện trả 503 giả | `partial`, thẻ Sự kiện thiếu tiến độ |
| `required-error` | Đề cương DOM trả 503 giả | `partial`, thẻ DOM chưa dùng được |
| `bad-schema` | Số bài Web Components là chuỗi `"10"` | `partial`, không ép chuỗi thành số |
| `cross-version` | Tiến độ DOM thuộc `r2` | `partial`, không ghép tiến độ khác phiên bản |
| `base-error` | Danh mục gốc trả 503 giả | `error`, không tạo sáu việc chi tiết |
| `empty` | Danh mục có mảng rỗng hợp lệ | `empty`, không gọi detail |
| `all-required-error` | Cả ba đề cương trả 503 giả | `error`, ba thẻ đều chưa dùng được |
| `ignores-abort` | Đề cương DOM bỏ qua signal | Nếu không hủy: như all-ok; nếu hủy: chờ giao nốt rồi cancelled |

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
  <title>Ba nguồn logic và pool hai chỗ</title>
  <style>
    body { max-width: 62rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; color: #183247; background: #f6f9fc; }
    fieldset { padding: 1rem; border: 1px solid #64748b; }
    label { display: inline-block; margin: .3rem 1rem .3rem 0; }
    select, button { font: inherit; padding: .4rem .6rem; margin: .2rem; }
    button:focus-visible, select:focus-visible { outline: 3px solid #9b4000; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; padding: .8rem;
      background: #e6edf5; border: 1px solid #a3b6c8; min-height: 2rem; }
    li { margin: .4rem 0; }
    #status { font-weight: 650; }
  </style>
</head>
<body>
  <h1>Danh mục từ ba nguồn logic</h1>
  <p>Mọi dữ kiện nằm tại chỗ. Nút trả kết quả điều khiển fixture, không gửi mạng.</p>
  <fieldset>
    <legend>Chọn một lượt thử</legend>
    <label for="scenario">Profile
      <select id="scenario">
        <option value="all-ok">Đủ dữ liệu</option>
        <option value="optional-error">Thiếu tiến độ Sự kiện</option>
        <option value="required-error">Thiếu đề cương DOM</option>
        <option value="bad-schema">Sai kiểu số bài</option>
        <option value="cross-version">Khác phiên bản tiến độ</option>
        <option value="base-error">Lỗi danh mục gốc</option>
        <option value="empty">Danh mục rỗng hợp lệ</option>
        <option value="all-required-error">Thiếu cả ba đề cương</option>
        <option value="ignores-abort">Một nhánh không hợp tác hủy</option>
      </select>
    </label>
    <label for="limit">Số chỗ
      <select id="limit"><option value="2">2</option><option value="1">1</option></select>
    </label>
    <div>
      <button id="start" type="button">Bắt đầu lượt</button>
      <button id="stop" type="button">Dừng lượt</button>
      <button id="first" type="button">Trả kết quả đầu hàng</button>
      <button id="last" type="button">Trả kết quả cuối hàng</button>
      <button id="reset" type="button">Đặt lại quan sát</button>
      <button id="test" type="button">Tự kiểm tra logic pool</button>
    </div>
  </fieldset>
  <p id="status" role="status" aria-live="polite"></p>
  <p id="metrics"></p>
  <h2>Những lời gọi mô phỏng đang chờ</h2>
  <pre id="queue"></pre>
  <h2>Danh mục đã kết hợp</h2>
  <ol id="cards"></ol>
  <h2>Nhật ký giao kết quả</h2>
  <pre id="trace"></pre>
  <p id="checks"></p>
  <script>
"use strict";

class LabFault extends Error {
  constructor(code) {
    super(code);
    this.name = "LabFault";
    this.code = code;
  }
}

const COURSES = Object.freeze([
  Object.freeze({ id: "dom", title: "DOM căn bản", lessons: 8, completed: 4 }),
  Object.freeze({ id: "events", title: "Sự kiện", lessons: 6, completed: 1 }),
  Object.freeze({ id: "components", title: "Web Components", lessons: 10, completed: 0 })
]);
const SCENARIOS = Object.freeze([
  "all-ok", "optional-error", "required-error", "bad-schema",
  "cross-version", "base-error", "empty", "all-required-error",
  "ignores-abort"
]);
const ROUTES = new Set(["catalog"]);
for (const course of COURSES) {
  ROUTES.add("outline:" + course.id);
  ROUTES.add("progress:" + course.id);
}

function fixture(scenario, key) {
  if (!SCENARIOS.includes(scenario) || !ROUTES.has(key)) {
    throw new LabFault("INPUT");
  }
  if (key === "catalog") {
    return {
      status: scenario === "base-error" ? 503 : 200,
      body: {
        revision: "r1",
        items: scenario === "empty" ? [] :
          COURSES.map(({ id, title }) => ({ id, title }))
      }
    };
  }
  const [kind, id] = key.split(":");
  const row = COURSES.find((course) => course.id === id);
  const failure =
    (scenario === "optional-error" && key === "progress:events") ||
    (scenario === "required-error" && key === "outline:dom") ||
    (scenario === "all-required-error" && kind === "outline");
  const body = kind === "outline"
    ? { revision: "r1", courseId: id, lessons: row.lessons }
    : { revision: "r1", courseId: id, completed: row.completed };
  if (scenario === "bad-schema" && key === "outline:components") {
    body.lessons = "10";
  }
  if (scenario === "cross-version" && key === "progress:dom") {
    body.revision = "r2";
  }
  return { status: failure ? 503 : 200, body };
}

// Hàng giao kết quả thủ công: không timer, không fetch, không endpoint.
function createManualTransport(scenario, onChange = () => {}) {
  if (!SCENARIOS.includes(scenario)) throw new LabFault("INPUT");
  const pending = new Map();
  const trace = [];
  let nextTicket = 0;
  let active = 0;
  let peak = 0;
  let monitorFailed = false;

  function record(message) {
    trace.push(message);
    if (trace.length > 40) trace.shift();
  }
  function snapshot() {
    return Object.freeze({
      active, peak, monitorFailed,
      pending: Object.freeze(Array.from(pending.values(), (entry) =>
        Object.freeze({ ticket: entry.ticket, key: entry.key, ignoresAbort: entry.ignoresAbort })
      )),
      trace: Object.freeze(trace.slice())
    });
  }
  function notify() {
    try {
      onChange(snapshot());
    } catch {
      // Lỗi bộ quan sát không được biến thành lỗi nguồn hoặc tạo lượt thử lại.
      monitorFailed = true;
    }
  }
  function request(key, signal) {
    if (!ROUTES.has(key)) return Promise.reject(new LabFault("INPUT"));
    signal.throwIfAborted();
    const ticket = ++nextTicket;
    const ignoresAbort = scenario === "ignores-abort" && key === "outline:dom";
    return new Promise((resolve, reject) => {
      let settled = false;
      function settle(ok, value) {
        if (settled) return;
        settled = true;
        signal.removeEventListener("abort", abort);
        pending.delete(ticket);
        active -= 1;
        record((ok ? "finish " : "reject ") + ticket + " " + key);
        if (ok) resolve(value);
        else reject(value);
        notify();
      }
      function abort() {
        settle(false, signal.reason);
      }
      const entry = {
        ticket, key, ignoresAbort,
        release() {
          const item = fixture(scenario, key);
          settle(true, new Response(JSON.stringify(item.body), {
            status: item.status,
            headers: { "Content-Type": "application/json" }
          }));
        }
      };
      pending.set(ticket, entry);
      active += 1;
      peak = Math.max(peak, active);
      record("start " + ticket + " " + key);
      if (!ignoresAbort) signal.addEventListener("abort", abort, { once: true });
      // Kiểm tra lại sau khi cài listener để API giữ hợp đồng với signal.
      if (signal.aborted && !ignoresAbort) abort();
      notify();
    });
  }
  function release(which) {
    const entries = Array.from(pending.values());
    const entry = which === "last" ? entries.at(-1) : entries[0];
    if (!entry) return false;
    entry.release();
    return true;
  }
  return Object.freeze({ request, release, snapshot });
}

// Giới hạn của bài: mảng đặc tối đa sáu tác vụ, limit thuộc {1, 2}.
async function mapLimitSettled(items, limit, mapper, signal) {
  if (!Array.isArray(items) || items.length > 6 ||
      !Number.isInteger(limit) || limit < 1 || limit > 2 ||
      typeof mapper !== "function") {
    throw new LabFault("INPUT");
  }
  const input = Array.from(items);
  for (let index = 0; index < items.length; index += 1) {
    if (!Object.hasOwn(items, index)) throw new LabFault("INPUT");
  }
  signal.throwIfAborted();
  const results = new Array(input.length);
  let nextIndex = 0;
  async function worker() {
    while (!signal.aborted) {
      const index = nextIndex;
      if (index >= input.length) return;
      nextIndex += 1; // Không có await giữa việc nhận chỉ số và tăng chỉ số.
      try {
        const value = await mapper(input[index], signal);
        signal.throwIfAborted();
        results[index] = { status: "fulfilled", value };
      } catch (reason) {
        if (signal.aborted) return;
        results[index] = { status: "rejected", reason };
      }
    }
  }
  const workers = Array.from(
    { length: Math.min(limit, input.length) },
    () => worker()
  );
  await Promise.all(workers);
  signal.throwIfAborted();
  return results;
}

async function readJSON(transport, key, signal) {
  const response = await transport.request(key, signal);
  signal.throwIfAborted();
  if (response.status !== 200) throw new LabFault("HTTP");
  if (response.headers.get("Content-Type") !== "application/json") {
    throw new LabFault("MEDIA");
  }
  let value;
  try {
    value = await response.json();
  } catch (error) {
    signal.throwIfAborted();
    throw new LabFault(error instanceof SyntaxError ? "JSON" : "BODY");
  }
  signal.throwIfAborted();
  return value;
}
function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function validRevision(value) {
  return value === "r1" || value === "r2";
}
async function readCatalog(transport, signal) {
  const dto = await readJSON(transport, "catalog", signal);
  if (!isRecord(dto) || dto.revision !== "r1" ||
      !Array.isArray(dto.items) || dto.items.length > 3) {
    throw new LabFault("SCHEMA");
  }
  const seen = new Set();
  const rows = dto.items.map((item) => {
    const known = isRecord(item) && COURSES.find((row) => row.id === item.id);
    if (!known || item.title !== known.title || seen.has(item.id)) {
      throw new LabFault("SCHEMA");
    }
    seen.add(item.id);
    return Object.freeze({ id: item.id, title: item.title });
  });
  return Object.freeze({ revision: dto.revision, rows: Object.freeze(rows) });
}
function makeTasks(catalog) {
  return catalog.rows.flatMap((row) => [
    Object.freeze({ kind: "outline", id: row.id, key: "outline:" + row.id }),
    Object.freeze({ kind: "progress", id: row.id, key: "progress:" + row.id })
  ]);
}
async function readPart(transport, task, signal) {
  const dto = await readJSON(transport, task.key, signal);
  const field = task.kind === "outline" ? "lessons" : "completed";
  if (!isRecord(dto) || !validRevision(dto.revision) || dto.courseId !== task.id ||
      !Number.isInteger(dto[field]) || dto[field] < 0 || dto[field] > 20 ||
      (task.kind === "outline" && dto[field] < 1)) {
    throw new LabFault("SCHEMA");
  }
  return Object.freeze({
    revision: dto.revision, courseId: dto.courseId, [field]: dto[field]
  });
}
function safeCode(reason) {
  const known = ["INPUT", "HTTP", "MEDIA", "JSON", "BODY", "SCHEMA"];
  return reason instanceof LabFault && known.includes(reason.code)
    ? reason.code : "UNEXPECTED";
}
function combine(catalog, tasks, results) {
  const byKey = new Map(tasks.map((task, index) => [task.key, results[index]]));
  const cards = catalog.rows.map((course) => {
    const outline = byKey.get("outline:" + course.id);
    const progress = byKey.get("progress:" + course.id);
    if (outline.status === "rejected") {
      return { id: course.id, title: course.title, kind: "unavailable",
        issue: "outline:" + safeCode(outline.reason) };
    }
    if (outline.value.revision !== catalog.revision) {
      return { id: course.id, title: course.title, kind: "unavailable", issue: "VERSION" };
    }
    const base = { id: course.id, title: course.title, lessons: outline.value.lessons };
    if (progress.status === "rejected") {
      return { ...base, kind: "limited", issue: "progress:" + safeCode(progress.reason) };
    }
    if (progress.value.revision !== catalog.revision ||
        progress.value.completed > base.lessons) {
      return { ...base, kind: "limited", issue: "INCONSISTENT" };
    }
    return { ...base, kind: "complete", completed: progress.value.completed };
  });
  const usable = cards.filter((card) => card.kind !== "unavailable").length;
  const kind = cards.length === 0 ? "empty" :
    usable === 0 ? "error" :
    cards.every((card) => card.kind === "complete") ? "success" : "partial";
  return Object.freeze({ kind, cards: Object.freeze(cards.map(Object.freeze)) });
}

async function readDashboard(transport, limit, signal) {
  const catalog = await readCatalog(transport, signal);
  const tasks = makeTasks(catalog);
  const results = await mapLimitSettled(
    tasks, limit, (task, sharedSignal) => readPart(transport, task, sharedSignal), signal
  );
  signal.throwIfAborted();
  return combine(catalog, tasks, results);
}

async function runPoolChecks() {
  let passed = 0;
  function check(condition, message) {
    if (!condition) throw new Error("CHECK: " + message);
    passed += 1;
  }
  async function flush() {
    for (let index = 0; index < 8; index += 1) await Promise.resolve();
  }
  const controller = new AbortController();
  const starts = [];
  const gates = new Map();
  let active = 0;
  let peak = 0;
  const result = mapLimitSettled(["a", "b", "c", "d"], 2, (key) => {
    starts.push(key);
    active += 1;
    peak = Math.max(peak, active);
    return new Promise((resolve, reject) => {
      gates.set(key, (ok) => {
        active -= 1;
        if (ok) resolve(key.toUpperCase());
        else reject(new LabFault("HTTP"));
      });
    });
  }, controller.signal);
  check(starts.join("") === "ab", "chỉ khởi động a và b");
  gates.get("b")(true);
  await flush();
  check(starts.join("") === "abc", "b hoàn tất mới nhận c");
  gates.get("c")(false);
  await flush();
  check(starts.join("") === "abcd", "lỗi c không bỏ d");
  gates.get("d")(true);
  gates.get("a")(true);
  const settled = await result;
  check(peak === 2, "đỉnh tác vụ đang chạy là hai");
  check(active === 0, "không còn tác vụ chạy");
  check(settled.map((row) => row.status).join(",") ===
    "fulfilled,fulfilled,rejected,fulfilled", "thứ tự theo đầu vào");
  check(settled[0].value === "A" && settled[1].value === "B",
    "giá trị không theo thứ tự hoàn tất");
  check(settled[2].reason.code === "HTTP", "giữ lỗi nhánh");
  check(settled[3].value === "D", "giữ thành công sau lỗi nhánh");

  let calls = 0;
  const empty = await mapLimitSettled([], 2, () => { calls += 1; }, controller.signal);
  check(empty.length === 0 && calls === 0, "mảng rỗng không gọi mapper");
  const thrown = await mapLimitSettled([0, 1], 1, (value) => {
    if (value === 0) throw new LabFault("SCHEMA");
    return "one";
  }, controller.signal);
  check(thrown[0].status === "rejected" && thrown[1].value === "one",
    "bắt lỗi đồng bộ và tiếp tục");

  const stopping = new AbortController();
  const waiting = [];
  let stopStarts = 0;
  const stopped = mapLimitSettled([0, 1, 2, 3], 2, () => {
    stopStarts += 1;
    // Cố tình không hợp tác hủy; phải tự hoàn tất hai Promise đã nhận.
    return new Promise((resolve) => waiting.push(resolve));
  }, stopping.signal).then(
    () => ({ rejected: false }),
    (reason) => ({ rejected: true, reason })
  );
  const reason = new Error("user-stop");
  stopping.abort(reason);
  check(stopStarts === 2, "hủy không nhận thêm việc");
  let finished = false;
  stopped.then(() => { finished = true; });
  await flush();
  check(!finished, "không hứa dừng Promise không hợp tác");
  waiting.forEach((resolve) => resolve("late"));
  const stopOutcome = await stopped;
  check(stopOutcome.rejected && stopOutcome.reason === reason,
    "trả lý do hủy, không công bố kết quả muộn");
  check(stopStarts === 2, "c và d không bắt đầu sau hủy");

  const prior = new AbortController();
  prior.abort(reason);
  let priorCode;
  try {
    await mapLimitSettled([0], 1, () => { calls += 1; }, prior.signal);
  } catch (error) { priorCode = error; }
  check(priorCode === reason && calls === 0, "hủy trước khi bắt đầu");
  for (const limit of [0, 3, 1.5]) {
    let invalid = false;
    try { await mapLimitSettled([0], limit, () => 1, controller.signal); }
    catch (error) { invalid = error.code === "INPUT"; }
    check(invalid, "từ chối limit ngoài miền");
  }
  let sparse = false;
  try { await mapLimitSettled(new Array(2), 1, () => 1, controller.signal); }
  catch (error) { sparse = error.code === "INPUT"; }
  check(sparse, "từ chối mảng có lỗ");
  return passed;
}

function mount(doc) {
  const get = (id) => doc.getElementById(id);
  const ui = {
    scenario: get("scenario"), limit: get("limit"), start: get("start"),
    stop: get("stop"), first: get("first"), last: get("last"),
    reset: get("reset"), test: get("test"), status: get("status"),
    queue: get("queue"), metrics: get("metrics"), cards: get("cards"),
    trace: get("trace"), checks: get("checks")
  };
  let current = null;
  let lastTransport = null;
  let testing = false;
  let state = { phase: "idle", report: null, code: null };
  const labels = {
    idle: "Chưa đọc danh mục.",
    loading: "Đang đọc. Hãy trả kết quả đầu hoặc cuối hàng.",
    cancelling: "Đã yêu cầu dừng; đang chờ những việc đã nhận kết thúc.",
    cancelled: "Đã dừng lượt, không công bố danh mục.",
    empty: "Danh mục hợp lệ nhưng không có khóa học.",
    success: "Đủ dữ liệu từ ba nguồn logic.",
    partial: "Có dữ liệu dùng được, một số phần chưa đầy đủ.",
    error: "Không có danh mục dùng được trong lượt này."
  };
  function render() {
    const transport = current ? current.transport : lastTransport;
    const stats = transport ? transport.snapshot() :
      { pending: [], trace: [], active: 0, peak: 0, monitorFailed: false };
    ui.status.textContent = labels[state.phase] +
      (state.code ? " Mã phân loại: " + state.code + "." : "");
    ui.metrics.textContent = "Đang chạy: " + stats.active +
      "; đỉnh quan sát: " + stats.peak + "." +
      (stats.monitorFailed ? " Bộ quan sát từng gặp lỗi riêng." : "");
    ui.queue.textContent = stats.pending.length
      ? stats.pending.map((entry) =>
          "#" + entry.ticket + " " + entry.key +
          (entry.ignoresAbort ? " (không hợp tác hủy)" : "")
        ).join("\n")
      : "Hàng giao kết quả đang trống.";
    ui.trace.textContent = stats.trace.join("\n");
    ui.cards.replaceChildren();
    for (const card of state.report ? state.report.cards : []) {
      const item = doc.createElement("li");
      let text = card.title + ": ";
      if (card.kind === "unavailable") text += "chưa có đề cương dùng được";
      else {
        text += card.lessons + " bài; ";
        text += card.kind === "complete"
          ? "đã học " + card.completed + "/" + card.lessons
          : "tiến độ chưa có";
      }
      if (card.issue) text += " [" + card.issue + "]";
      item.textContent = text;
      ui.cards.append(item);
    }
    const busy = current !== null;
    ui.start.disabled = busy || testing;
    ui.reset.disabled = busy || testing;
    ui.scenario.disabled = busy || testing;
    ui.limit.disabled = busy || testing;
    ui.stop.disabled = !busy || current.controller.signal.aborted;
    ui.first.disabled = !busy || stats.pending.length === 0;
    ui.last.disabled = !busy || stats.pending.length === 0;
    ui.test.disabled = busy || testing;
  }
  async function start() {
    if (current || testing) return;
    const scenario = ui.scenario.value;
    const limit = Number(ui.limit.value);
    if (!SCENARIOS.includes(scenario) || ![1, 2].includes(limit)) {
      state = { phase: "error", report: null, code: "INPUT" };
      render();
      return;
    }
    const job = { controller: new AbortController(), transport: null };
    current = job;
    state = { phase: "loading", report: null, code: null };
    job.transport = createManualTransport(scenario, render);
    render();
    try {
      const report = await readDashboard(job.transport, limit, job.controller.signal);
      if (current === job && !job.controller.signal.aborted) {
        state = { phase: report.kind, report, code: null };
      }
    } catch (error) {
      if (current === job) {
        state = job.controller.signal.aborted
          ? { phase: "cancelled", report: null, code: null }
          : { phase: "error", report: null, code: safeCode(error) };
      }
    } finally {
      if (current === job) {
        lastTransport = job.transport;
        current = null;
        render();
      }
    }
  }
  function stop() {
    if (!current || current.controller.signal.aborted) return;
    state = { phase: "cancelling", report: null, code: null };
    current.controller.abort(new DOMException("Dừng lượt ngoại tuyến", "AbortError"));
    render();
  }
  function release(which) {
    if (!current) return false;
    const released = current.transport.release(which);
    render();
    return released;
  }
  function reset() {
    if (current || testing) return;
    lastTransport = null;
    state = { phase: "idle", report: null, code: null };
    ui.checks.textContent = "";
    render();
  }
  ui.start.addEventListener("click", () => { void start(); });
  ui.stop.addEventListener("click", stop);
  ui.first.addEventListener("click", () => release("first"));
  ui.last.addEventListener("click", () => release("last"));
  ui.reset.addEventListener("click", reset);
  ui.test.addEventListener("click", async () => {
    if (current || testing) return;
    testing = true;
    render();
    try {
      const count = await runPoolChecks();
      ui.checks.textContent = count + " điều kiện logic pool PASS; chưa phải kiểm thử trình duyệt.";
    } catch {
      ui.checks.textContent = "Kiểm tra logic pool không đạt; chưa có kết luận trình duyệt.";
    } finally {
      testing = false;
      render();
    }
  });
  render();
  return Object.freeze({
    start, stop, release, reset,
    state: () => state,
    transport: () => current ? current.transport : lastTransport,
    busy: () => current !== null
  });
}

if (typeof document !== "undefined") mount(document);

  </script>
</body>
</html>
```

### 5.2. Đọc ranh giới trong mã

**Transport chỉ biết giao Response.** `createManualTransport()` chỉ chấp nhận bảy key cố định: một danh mục và sáu detail. Các key không phải URL. `release()` chọn một phần tử đang chờ rồi tạo phản hồi tổng hợp. Gọi lại release khi hàng rỗng trả false, không tạo việc.

**Mapper sở hữu cả đọc và xác thực.** `readPart()` chỉ hoàn tất sau khi `readJSON()` và kiểm tra kiểu/range/định danh xong. Phần chuẩn hóa trả object mới có các trường cần dùng; renderer không nhận DTO thô.

**Pool không biết “optional”.** Scheduler chỉ giữ fulfillment hoặc rejection theo vị trí. Quyết định đề cương bắt buộc và tiến độ có thể thiếu nằm ở `combine()`. Nhờ vậy, thay chính sách giao diện không đòi thay cách giới hạn đồng thời.

**Lỗi gốc và lỗi nhánh khác nhau.** Lỗi danh mục xảy ra trước khi tạo tasks, đi tới catch của lượt tổng. Lỗi đề cương hoặc tiến độ nằm trong kết quả settled. Không có lời gọi thứ tám ẩn để “cố lấy lại” dữ liệu.

**Bộ quan sát không điều khiển retry.** `onChange` chỉ phục vụ cập nhật quan sát. Nếu callback này ném, transport đặt cờ `monitorFailed` riêng, không gọi nguồn lại hoặc biến phản hồi thành lỗi HTTP. Đây là lựa chọn của lab, không phải cơ chế sửa được một DOM đã bị ứng dụng khác phá. Các lỗi DOM thực cần được chẩn đoán riêng.

**Trạng thái trang và trạng thái thẻ không phải cùng enum.** Trang partial có thể chứa thẻ complete, limited và unavailable. Trang error do cả ba đề cương thiếu vẫn giữ ba thẻ thông báo chưa dùng được; nó không hiển thị các con số bịa. Lỗi danh mục gốc thì không có dữ liệu thẻ để liệt kê.

**Một lượt có chủ sở hữu rõ.** `current === job` cùng signal là điều kiện trước công bố. Trong demo không có hai lượt hoạt động; kiểm tra identity còn thể hiện ai có quyền dọn `current`. Nút bắt đầu/đặt lại bị khóa tới khi cả nhóm thực sự settle.

### 5.3. Đọc đúng số liệu quan sát

`active` và `peak` trên trang là số lời gọi **transport mô phỏng** chưa được giao hoặc hủy. Dòng `finish` trong nhật ký nghĩa là transport đã giao Response; nó không có nghĩa JSON đã được đọc và mapper đã nhả chỗ.

Bất biến “không quá hai mapper” được kiểm riêng bằng gate trong `runPoolChecks()`. Đỉnh transport không vượt hai là một quan sát phù hợp, nhưng riêng nó chưa chứng minh slot đã bao trùm body đọc đúng cách.

Không dùng chỉ số này để suy ra số kết nối HTTP, HTTP/2 stream, giới hạn của trình duyệt, lưu lượng thực hay hiệu năng máy chủ. Demo không đo bất kỳ thứ nào trong số đó.

### 5.4. HTTP và body trong fixture

Adapter chỉ chấp nhận 200 và đúng loại `application/json` theo hợp đồng nhỏ của lab. Đây không phải quy tắc “mọi API chỉ được trả 200”. `Response` 503 tổng hợp có body nhỏ trong bộ nhớ; bài dừng xử lý nhánh mà không đọc body lỗi.

Nếu áp dụng tư duy adapter cho một sản phẩm thật, cần quyết định đọc có giới hạn hay hủy body không dùng và kiểm thử riêng. Không suy từ fixture tại chỗ rằng đã kiểm chứng vòng đời tài nguyên của kết nối thật.

### 5.5. Trạng thái hỗ trợ đọc màn hình là thiết kế, chưa phải chứng nhận

Trang có label, button gốc và một vùng `role="status"`. Nó không chuyển focus sau mỗi kết quả. Nhật ký chi tiết không được đặt toàn bộ vào live region để tránh chủ động thiết kế một luồng thông báo quá dày.

Mục đích là giúp người dùng nhận biết tiến trình mà không buộc chuyển focus, phù hợp hướng giải thích về status message của WAI. Việc đã có thuộc tính ARIA không chứng minh thông báo được đọc đúng trong mọi tổ hợp trình duyệt/công nghệ hỗ trợ. [W3C WAI: Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

## 6. Các hành trình cần chạy với kết quả đối chiếu

Mỗi hành trình bắt đầu từ trạng thái mới, không cộng dồn với hành trình trước. Chọn profile/số chỗ, bấm Bắt đầu, rồi dùng các nút giao kết quả. Giữa hai lần bấm, để trình duyệt xử lý phần tiếp tục bất đồng bộ.

### 6.1. Hoàn tất ngược nhưng hiển thị đúng thứ tự

Với `all-ok`, limit 2:

1. Lúc đầu chỉ có `catalog`.
2. Trả catalog. Có `outline:dom` và `progress:dom`.
3. Liên tiếp trả cuối hàng: progress DOM, outline Sự kiện, progress Sự kiện, outline Web Components, progress Web Components.
4. Đề cương DOM vẫn còn ở đầu hàng. Trả nó.
5. Giao diện công bố đúng ba thẻ theo DOM, Sự kiện, Web Components, với 4/8, 1/6, 0/10.

Đỉnh transport bằng hai. Không có giai đoạn nào khởi động đủ sáu việc cùng lúc. Thứ tự hoàn tất không quyết định thứ tự thẻ hoặc định danh.

Với limit 1, sau catalog chỉ có một detail tại một thời điểm. Nút trả đầu và cuối đều tác động cùng phần tử khi hàng chỉ có một việc.

### 6.2. Lỗi tùy chọn không làm mất đề cương

Chọn `optional-error` và trả hết. Thẻ Sự kiện hiện sáu bài nhưng “tiến độ chưa có”, không phải 0/6. Hai thẻ khác đủ thông tin. Trạng thái trang là partial.

Có bảy lần start trong nhật ký nếu hoàn tất không hủy: một catalog và sáu detail. Không có retry 503; bài chỉ phân loại phần dữ liệu thiếu.

### 6.3. Lỗi bắt buộc được khoanh theo thẻ

Chọn `required-error`. Đề cương DOM bị từ chối theo HTTP giả định. Thẻ DOM chưa có đề cương dùng được; dữ liệu tiến độ DOM nếu đọc thành công cũng không đủ tạo một thẻ complete. Sự kiện và Web Components vẫn có thể dùng.

Chọn `all-required-error`: cả ba thẻ unavailable, trạng thái trang error. Đây không phải “empty”; danh mục có ba mục nhưng không có đề cương nào dùng được.

### 6.4. Phụ thuộc hỏng không tạo việc thừa

Với `base-error`, trả catalog rồi quan sát error và chỉ một lần start. Không có task detail được tạo.

Với `empty`, trả catalog rồi nhận empty. Mảng rỗng đã được xác thực khác với lỗi đọc danh mục; số lần start cũng chỉ một.

### 6.5. Hủy hợp tác

Với all-ok, trả catalog để có hai detail, rồi Dừng lượt. Hai lời gọi đang chờ bị loại khỏi hàng, không tạo bốn detail còn lại. Kết quả cuối là cancelled và không có danh mục được công bố.

Nếu hủy ngay lúc chỉ có catalog, cũng không có task detail nào bắt đầu. Không coi cancel là một nhánh lỗi nguồn có thể bù bằng dữ liệu khác.

### 6.6. Hủy một nhánh không hợp tác

Chọn ignores-abort, trả catalog rồi Dừng lượt:

- Progress DOM hợp tác hủy.
- Outline DOM vẫn chờ giao kết quả.
- Nút Bắt đầu còn khóa; Trả kết quả vẫn dùng được.
- Sau khi trả outline DOM, lượt chuyển cancelled, không hiển thị thành công muộn.
- Tổng số start là ba: catalog và hai detail đầu, không phải bảy.

Trạng thái “đang chờ việc đã nhận kết thúc” là có chủ ý. Trong sản phẩm thật, adapter không hợp tác và không bao giờ settle có thể giữ lượt chờ mãi; lab có nút trả kết quả để kiểm soát điểm kết thúc, không hứa một cơ chế dừng cưỡng bức.

## 7. Kiểm thử theo bất biến, không chỉ theo ảnh giao diện

### 7.1. Nút tự kiểm tra logic pool

Khi không có lượt đang chạy, bấm Tự kiểm tra logic pool. Hàm công bố trong HTML trả **20 điều kiện** khi thành công. Nó tạo Promise gate tại chỗ, không dùng transport mạng và không cần thời gian chờ thực.

Những lớp được kiểm:

| Nhóm | Bằng chứng logic |
| --- | --- |
| Giới hạn | Chỉ a, b bắt đầu trước; c được nhận sau b |
| Tiếp tục sau lỗi nhánh | c bị từ chối nhưng d vẫn được xử lý |
| Thứ tự | Mảng kết quả theo a, b, c, d dù hoàn tất ngược |
| Số chỗ | Đỉnh mapper là hai, cuối không còn mapper chạy |
| Đầu vào | Mảng rỗng không gọi mapper; limit sai và mảng có lỗ bị chặn |
| Lỗi đồng bộ | Mapper ném trước await vẫn trở thành kết quả rejected |
| Hủy | Không nhận việc mới; giữ đúng lý do hủy |
| Không hợp tác | Không tuyên bố xong trước khi hai Promise đã nhận settle |

Các lượt `flush()` chỉ đẩy chuỗi Promise đã kiểm soát tới checkpoint trong phép thử này. Không dùng tám lượt microtask làm một quy tắc chung cho thời điểm trình duyệt hoàn tất mạng, layout hay hiển thị.

### 7.2. Những kiểm tra bổ sung hữu ích

Một harness có thể lấy các hàm thuần và adapter trong cùng script để kiểm:

- Chín profile với cả hai limit và thứ tự giao ngược.
- Mỗi profile thông thường có tối đa bảy transport call; base-error/empty chỉ có một.
- Phân biệt thiếu progress với progress thật bằng không.
- Sai kiểu số bài và khác revision không lọt thành thẻ complete.
- Hủy trước/sau catalog; hủy ở nhánh không hợp tác.
- Callback quan sát ném không tạo thêm request.
- Bản chụp input không thay khi caller sửa mảng gốc.
- Dọn active/pending về không sau một lượt đã kết thúc.

Bộ kiểm đã chạy trên nội dung ví dụ bằng Promise và API dựng Response/AbortController của Node, kèm DOM shim có kiểm soát để đối chiếu trạng thái nút/danh sách. Phần đó kiểm logic JavaScript và đối tượng dựng tại chỗ, **không phải kiểm thử trình duyệt**.

Chưa có bằng chứng về HTTP thực, lịch trình mạng, bàn phím/focus gốc, công nghệ hỗ trợ, cache, CORS hay hiệu năng hiển thị. Không đổi nhãn một phép thử DOM giả thành “browser pass”.

### 7.3. Ranh giới để mở rộng

Bài không triển khai timeout vì việc giao kết quả là thủ công và hữu hạn. Không suy rằng mọi adapter trong ứng dụng thật đều sẽ settle. Nếu thêm deadline, phải xác định ngân sách bao trùm phần nào, dừng nhận việc mới khi nào, adapter nào hợp tác hủy và ai có quyền công bố cuối.

Bài cũng không có snapshot nguyên tử xuyên dịch vụ. Trường revision chỉ giúp **phát hiện một số trường hợp không tương thích** trong fixture. Nó không làm ba nguồn trở thành một giao dịch thống nhất.

## Lỗi thường gặp và cách sửa

### 1. Giới hạn Promise đã chạy

**Biểu hiện:** “limit 2” nhưng nhật ký ghi sáu lần start trước bất kỳ lần finish nào.

**Nguyên nhân:** `tasks.map(start)` đã gọi hết mapper rồi mới chia nhóm để await.

**Hướng sửa:** truyền dữ liệu/hàm chưa chạy vào scheduler; chỉ gọi mapper khi có chỗ.

### 2. Nhầm settle sớm với hủy phần còn lại

**Biểu hiện:** Promise tổng đã rejected nhưng các adapter khác vẫn có hoạt động hoặc tiếp tục ghi giao diện.

**Nguyên nhân:** dựa vào fail-fast của Promise.all như một cơ chế hủy.

**Hướng sửa:** thiết kế cả stop-dequeue, signal hợp tác và điều kiện công bố. Kiểm tra riêng từng lớp.

### 3. Nhả chỗ ngay khi có Response

**Biểu hiện:** số transport đang chờ nhỏ nhưng nhiều body vẫn đọc/parse đồng thời ngoài dự kiến.

**Nguyên nhân:** mapper trả Response thô, phần đọc/kiểm tra được đẩy ra sau pool.

**Hướng sửa:** định nghĩa đơn vị công việc và để mapper trả mô hình đã được chấp nhận. Nếu cố ý tách các tầng có giới hạn riêng, phải đo và gọi tên từng giới hạn.

### 4. Ghép theo thứ tự hoàn tất

**Biểu hiện:** đúng số thẻ nhưng tiến độ bị gán nhầm khóa học khi cố tình trả kết quả ngược.

**Nguyên nhân:** push kết quả vào mảng hoàn tất rồi ghép bằng vị trí với danh mục gốc.

**Hướng sửa:** giữ chỉ số đầu vào và key ổn định; kiểm tra courseId/revision trước join.

### 5. Dùng số không để che phần thiếu

**Biểu hiện:** nguồn tiến độ lỗi mà giao diện báo chưa học bài nào.

**Nguyên nhân:** `progress?.completed ?? 0` biến “không có dữ liệu” thành một kết luận nghiệp vụ.

**Hướng sửa:** dùng trạng thái limited với nhãn thiếu dữ liệu. Chỉ hiện 0 khi nhận được số 0 đúng hợp đồng.

### 6. Đồng thời không có giới hạn tổng thể

**Biểu hiện:** mỗi panel có limit 2 nhưng ba panel tạo tới sáu việc, cộng thêm lượt cũ chưa dừng.

**Nguyên nhân:** tưởng giới hạn cục bộ là trần của toàn hệ thống.

**Hướng sửa:** ghi rõ phạm vi. Khi cần trần chung, dùng chủ sở hữu lịch chung với chính sách công bằng và vòng đời rõ; không tự nhân pool theo mọi render.

### 7. Thu thập lỗi nhưng không có chính sách hiển thị

**Biểu hiện:** dùng settled rồi render mọi value như thể đã đủ dữ liệu, hoặc bỏ toàn bộ trang chỉ vì progress tùy chọn lỗi.

**Nguyên nhân:** scheduler đang bị giao luôn quyết định nội dung mà nó không biết.

**Hướng sửa:** tách combine/policy; viết rõ bắt buộc theo trang hay theo thẻ, optional và không tương thích.

### 8. Hủy giả tạo ra kết luận thành công muộn

**Biểu hiện:** thông báo “đã dừng” nhưng một Promise không hợp tác vẫn đưa thẻ vào danh mục.

**Nguyên nhân:** chỉ đổi text nút hoặc race, không kiểm tra signal/quyền công bố sau await.

**Hướng sửa:** không nhận thêm việc, chờ đúng hợp đồng đã chọn và chặn publication khi signal hủy. Đừng hứa dừng công việc mà adapter không hỗ trợ.

### 9. Cho callback quan sát làm phát sinh retry

**Biểu hiện:** renderer hoặc logger ném lỗi rồi source được gọi lại.

**Nguyên nhân:** đặt cả công việc nguồn và callback quan sát trong một catch coi mọi lỗi là lỗi nguồn.

**Hướng sửa:** phân định kênh telemetry/giao diện và kênh dữ liệu; lỗi quan sát không chứng minh cần gọi API lại. Lab giữ cờ riêng và không có retry.

## Bài thực hành

Năm bài độc lập, đi từ quan sát và tính lịch tới hủy, đổi chính sách rồi sửa mapper. Mỗi bài bắt đầu bằng bản HTML gốc mới, không cộng dồn thay đổi; chỉ dùng dữ kiện hữu hạn đã nhúng, không thêm mạng, URL, tài khoản hoặc dữ liệu lớn.

### Bài 1. Theo dấu hàng chờ

Dùng all-ok, limit 2. Trả catalog trước, sau đó liên tiếp trả cuối hàng cho tới lúc chỉ còn outline DOM, rồi trả nốt nó.

Viết:

1. Thứ tự bắt đầu sáu detail.
2. Thứ tự giao sáu detail.
3. Thứ tự ba thẻ và các tỷ lệ.
4. Vì sao đỉnh transport không chứng minh được toàn bộ thời gian chiếm slot?

### Bài 2. Tính lịch giả định

Đây là bài toán trên giấy, **không phải số đo demo hoặc dịch vụ thực**. Giả định catalog mất hai đơn vị thời gian; sáu detail theo thứ tự đầu vào có thời lượng 6, 1, 2, 3, 4, 1. Mỗi tác vụ độc lập sau catalog, không lỗi, không có chi phí chuyển việc.

Tính tổng thời gian với:

- Một chỗ.
- Hai chỗ theo FIFO của bài.
- Mốc giả định nếu sáu detail cùng bắt đầu sau catalog.

Nêu điều mốc cuối không có quyền thay đổi trong hợp đồng.

### Bài 3. Không hợp tác hủy

Dùng ignores-abort, limit 2. Trả catalog rồi bấm Dừng khi hai detail đầu đang chờ.

Dự đoán số phần tử pending, trạng thái trang và trạng thái nút Bắt đầu ngay sau khi các Promise hợp tác đã phản ứng. Sau đó trả phần tử còn lại. Ghi kết quả cuối và tổng số lần start. Tách rõ bằng chứng về hủy nguồn khỏi bằng chứng về chặn công bố.

### Bài 4. Đổi chính sách bắt buộc theo trang

Từ bản gốc, thêm một hàm thuần `requireEveryOutline(report)`. Nếu có ít nhất một thẻ unavailable, hàm trả báo cáo error với mảng thẻ rỗng. Nếu không, trả nguyên báo cáo.

Áp dụng sau combine, không thay pool hoặc adapter. Viết kết quả cho required-error, optional-error, cross-version và empty. Giải thích vì sao đây chưa phải fail-fast và không làm giảm số source call của một lượt đã trả hết.

### Bài 5. Mapper ném đồng bộ trước transport

Trong một bản mới, thay mapper trong readDashboard để riêng task outline:events ném `new LabFault("SCHEMA")` ngay trong callback mapper, trước khi gọi readPart. Các task khác giữ nguyên.

Dùng all-ok và trả hết:

- Tổng số transport call là bao nhiêu?
- Trang và từng thẻ có trạng thái gì?
- Pool có bỏ mất tác vụ sau phần bị ném không?
- Vì sao cần kiểm tra trường hợp ném đồng bộ dù readPart thường là async?

Lập bảng đối chiếu bản gốc và bản sửa về số transport call, thứ tự thẻ và chính sách thiếu dữ liệu; nêu phép kiểm nào sẽ phát hiện scheduler dừng nhầm sau lỗi mapper.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và lý do cho năm bài thực hành</summary>

Đối chiếu lý do, không chỉ chuỗi kết quả. Mã dùng tên hàm của demo phải đặt trong cùng script; một đoạn thay thế bên trong hàm không phải chương trình chạy độc lập.

### Bài 1

Thứ tự bắt đầu là outline DOM, progress DOM, outline Sự kiện, progress Sự kiện, outline Web Components, progress Web Components. Đó là thứ tự nhận task FIFO.

Thứ tự giao là progress DOM, outline Sự kiện, progress Sự kiện, outline Web Components, progress Web Components, cuối cùng outline DOM. Việc trả cuối hàng liên tục giữ tác vụ lâu nhất ở đầu hàng.

Thẻ vẫn theo DOM, Sự kiện, Web Components, lần lượt 4/8, 1/6, 0/10. Transport đánh dấu đã giao Response trước khi mapper đọc JSON/kiểm tra xong; số đang chờ không đo đủ giai đoạn sau ấy.

### Bài 2

Một chỗ: 2 + 6 + 1 + 2 + 3 + 4 + 1 = **19 đơn vị**.

Hai chỗ: tính mốc tương đối sau catalog:

| Mốc | Sự kiện |
| ---: | --- |
| 0 | Bắt đầu hai task đầu, thời lượng 6 và 1 |
| 1 | Task thứ hai xong, bắt đầu task thứ ba dài 2 |
| 3 | Task thứ ba xong, bắt đầu task thứ tư dài 3 |
| 6 | Hai task đang hoạt động cùng xong; bắt đầu hai task cuối dài 4 và 1 |
| 7 | Task cuối dài 1 xong |
| 10 | Task dài 4 xong, đủ kết quả |

Cộng hai đơn vị catalog thành **12 đơn vị**. Hai completion tại mốc 6 có thể được xử lý lần lượt theo microtask nhưng giả định không có chi phí chuyển việc khiến tổng lịch không đổi.

Nếu sáu detail cùng bắt đầu: 2 + max(6, 1, 2, 3, 4, 1) = **8 đơn vị**. Mốc này vi phạm trần hai của bài. Không được dùng nó để tuyên bố nên bỏ giới hạn; cũng không phải dự báo hiệu năng HTTP thật.

### Bài 3

Sau phản ứng hủy, pending còn một: outline DOM. Trang vẫn cancelling và nút Bắt đầu còn khóa. Progress DOM đã hợp tác, bốn task cuối chưa được nhận.

Giao nốt outline DOM làm nhóm settle, nhưng checkpoint signal không cho trả báo cáo thành công. Trang cancelled, không có thẻ, tổng ba lần start.

Việc progress bị loại cho thấy adapter ấy hợp tác. Việc kết quả outline muộn không xuất hiện chỉ chứng minh quy tắc công bố; nó không chứng minh outline từng bị dừng.

### Bài 4

Đặt hàm này trước readDashboard:

```javascript
function requireEveryOutline(report) {
  if (report.cards.some((card) => card.kind === "unavailable")) {
    return Object.freeze({ kind: "error", cards: Object.freeze([]) });
  }
  return report;
}
```

Đổi dòng trả cuối readDashboard thành:

```javascript
return requireEveryOutline(combine(catalog, tasks, results));
```

Đây là dòng thay thế **bên trong hàm async đã có**, không phải chương trình chạy độc lập.

| Profile | Sau thay đổi |
| --- | --- |
| required-error | error, không công bố thẻ |
| optional-error | partial, thẻ Sự kiện vẫn limited |
| cross-version | partial, tiến độ DOM bị giữ lại |
| empty | empty, không có thẻ unavailable để kích hoạt error |

Toàn bộ sáu detail vẫn được thu trước khi combine. Vì vậy, lượt không hủy vẫn có bảy transport call, trừ profile catalog lỗi/rỗng. Thay chính sách nhận kết quả cuối không tự chuyển thành dừng lập lịch sớm.

### Bài 5

Thay toàn bộ readDashboard bằng phiên bản sau trong bản sao riêng:

```javascript
async function readDashboard(transport, limit, signal) {
  const catalog = await readCatalog(transport, signal);
  const tasks = makeTasks(catalog);
  const results = await mapLimitSettled(tasks, limit, (task, sharedSignal) => {
    if (task.key === "outline:events") {
      throw new LabFault("SCHEMA");
    }
    return readPart(transport, task, sharedSignal);
  }, signal);
  signal.throwIfAborted();
  return combine(catalog, tasks, results);
}
```

Có **sáu transport call**: catalog và năm task còn lại. Task outline Sự kiện vẫn được scheduler nhận, nhưng ném trước transport nên không có start cho route đó.

Trang partial; DOM và Web Components complete, Sự kiện unavailable với mã outline:SCHEMA. Progress Sự kiện có thể hoàn tất nhưng không bù được đề cương thiếu. Task sau chỗ bị ném vẫn được xử lý.

Mapper là một hàm do bên gọi truyền; nó có thể ném trước khi trả Promise. Đặt lời gọi mapper trong try/await giúp một lỗi như vậy đi đúng ô settled. Nút Tự kiểm tra logic pool của bản gốc cũng có ca lỗi đồng bộ riêng.

| Tiêu chí | Bản gốc all-ok | Bản sửa mapper |
| --- | --- | --- |
| Transport call | 7 | 6 |
| Thứ tự thẻ | DOM, Sự kiện, Web Components | Giữ nguyên |
| Trang | success | partial |
| Thẻ Sự kiện | complete, 1/6 | unavailable, outline:SCHEMA |

Để bắt lỗi dừng nhầm scheduler, kiểm cả hai task Web Components vẫn được nhận và thẻ đó complete sau khi outline:events ném. Chỉ đếm một lỗi rejected chưa đủ xác nhận phần hàng chờ phía sau đã chạy.

</details>

## Câu hỏi tự kiểm tra

1. Nếu chỉ số peak của transport là 2, đã đủ chứng minh không quá hai mapper đọc body cùng lúc chưa? Cần quan sát thêm ranh giới nào?
2. Đổi Promise.all thành Promise.allSettled có tự biến sáu hàm đã gọi thành một hàng chờ hai chỗ không? Vì sao?
3. Hai vòng async nhận nextIndex trong cùng lượt JavaScript có cần await giữa đọc và tăng chỉ số không? Điều đó sẽ phá bất biến nào?
4. Vì sao progress là 0 của Web Components không thể dùng làm giá trị thay thế khi nguồn progress Sự kiện lỗi?
5. Đúng courseId nhưng khác revision có đủ để ghép dữ liệu không? Kiểm tra revision có tạo ra giao dịch nguyên tử xuyên nguồn không?
6. Nếu một adapter không hợp tác và không bao giờ settle, hợp đồng chờ-drain của bài có bảo đảm nút Bắt đầu được mở lại sau một thời hạn cố định không?

<details>
<summary>Mở đáp án sáu câu tự kiểm tra</summary>

1. Chưa. Transport finish chỉ là giao Response; cần đo số mapper từ lúc gọi tới khi đọc và xác thực body settle. Số liệu của hai lớp có thể khác nhau.
2. Không. Hai combinator chỉ quan sát Promise đầu vào; việc gọi hàm tạo công việc trước đó đã xảy ra. Scheduler phải giữ các công việc chưa chạy và chỉ nhận khi có chỗ.
3. Không đặt await giữa hai thao tác nhận và tăng. Trong cùng agent, đoạn đồng bộ ấy hoàn tất trước lần nhường điều khiển; nếu tự tách nó bằng await, hai vòng có thể nhận cùng chỉ số và làm mất tính duy nhất.
4. Số 0 là một kết luận từ dữ liệu hợp lệ, còn lỗi là chưa có bằng chứng về số hoàn thành. Giữ limited và nhãn thiếu dữ liệu để không biến điều chưa biết thành kết luận sai.
5. Không đủ theo hợp đồng của lab. Revision không khớp làm phần dữ liệu đó chưa được nhận; phép so sánh chỉ phát hiện một số bất nhất, không biến các adapter độc lập thành snapshot nguyên tử.
6. Không. Bài chỉ dừng nhận việc mới và chặn công bố, còn chờ mọi việc đã nhận settle. Timeout hoặc tách quyền sử dụng giao diện cần một hợp đồng khác và không được mô tả như đã cưỡng bức dừng nguồn.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ khởi tạo detail sau khi catalog đã đọc và xác thực thành công; base-error chỉ có một start.
- [ ] Danh mục rỗng hợp lệ ra empty, không bị gộp với lỗi gốc hoặc mọi đề cương unavailable.
- [ ] Task chưa nhận vẫn chưa gọi adapter; limit chỉ nhận 1 hoặc 2 trên mảng đặc tối đa sáu phần tử.
- [ ] Đo chỗ mapper từ gọi tới đọc/xác thực body settle, không dùng riêng peak transport thay bằng chứng đó.
- [ ] Kết quả giữ ô chỉ số đầu vào và ghép theo courseId/key/revision, kể cả khi hoàn tất ngược.
- [ ] Phân biệt complete/limited/unavailable; số 0 chỉ hiện khi progress hợp lệ, không dùng để che lỗi.
- [ ] Lỗi một mapper, kể cả ném đồng bộ, nằm đúng ô rejected và không làm bỏ việc tiếp theo trong lượt không hủy.
- [ ] Signal hủy ngăn dequeue tiếp; kết quả muộn không công bố, nhánh không hợp tác vẫn được mô tả là đang chờ.
- [ ] Bắt đầu/đặt lại chỉ mở khi nhóm đã kết thúc theo hợp đồng, không tạo pool mới chồng lên lượt chưa drain.
- [ ] Giữ đầu vào hữu hạn, không mạng/tài khoản và không dùng fixture để suy ra số kết nối hay tốc độ dịch vụ thật.
- [ ] Quan sát trạng thái UI bằng text; ghi browser/keyboard/AT là chưa thử nếu chỉ có Node hoặc DOM shim.
- [ ] Thực hành và tự kiểm có đáp án ẩn khớp từng số; code fence, bảng và details đóng mở sạch.

## Giới hạn cần giữ khi mang tư duy ra ứng dụng

Tách ba trách nhiệm: adapter tạo dữ liệu được chấp nhận, scheduler quản lý việc nào được bắt đầu và combine quyết định nội dung có thể công bố. Không để thiếu dữ liệu biến ngầm thành giá trị nghiệp vụ, cũng không để kết quả muộn vượt qua quyền sở hữu của lượt đọc.

Ví dụ hiện tại chỉ là một bài lab đóng, nhỏ, read-only. Nó chưa giải quyết hạn mức dịch vụ, ưu tiên giữa người dùng, deadline sản phẩm, xác thực phiên, giao dịch nhiều dịch vụ hoặc công việc không bao giờ settle. Việc tái sử dụng cần bắt đầu bằng hợp đồng của hệ thống, không phải tăng con số hai rồi gọi đó là tối ưu.

## Tài liệu tham khảo

Các nguồn mô tả cơ chế nền; pool tối đa sáu tác vụ và chính sách combine là thiết kế của lab, không phải thuật toán do đặc tả yêu cầu:

- [ECMAScript: Promise.all](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.all) và [Promise.allSettled](https://tc39.es/ecma262/multipage/control-abstraction-objects.html#sec-promise.allsettled): kết hợp Promise, thứ tự kết quả và các trạng thái settle.
- [WHATWG DOM: aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): controller, signal, reason và hợp đồng hợp tác hủy.
- [WHATWG Fetch: Fetch methods](https://fetch.spec.whatwg.org/#fetch-method) và [Body mixin](https://fetch.spec.whatwg.org/#body-mixin): phân biệt có phản hồi với đọc được body.
- [WHATWG HTML: event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): mô hình chạy mã, không phải cam kết CPU song song của Promise.
- [W3C WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): ý định của thông báo trạng thái không lấy focus; không thay kiểm thử công nghệ hỗ trợ.
