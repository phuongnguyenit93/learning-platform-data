# Phạm vi hoạt động, secure context và giới hạn truy cập DOM

> **Trọng tâm bài học:** Tách điều kiện môi trường, phạm vi đăng ký, controller của trang hiện tại và ngữ cảnh thực thi thành bốn câu hỏi độc lập. **Nguyên tắc cốt lõi:** Có một đăng ký phù hợp không chứng minh trang đang được điều khiển, còn một worker đang chạy không có quyền trực tiếp sửa DOM hoặc giữ biến toàn cục mãi mãi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của Service Worker mà không gọi nó là một tab ẩn hoặc một tiến trình nền luôn sống.
2. Phân biệt điều kiện secure context với suy đoán chỉ dựa vào tiền tố `https:`; tách điều kiện đó khỏi hỗ trợ API và chính sách sử dụng.
3. Đọc scope, origin và đăng ký phù hợp trong một tập URL đơn giản, hiểu vì sao phạm vi hẹp nhất cần được thiết kế có chủ đích.
4. Tách đăng ký, worker active, controller quan sát được và lần thực thi đang chạy thành những trạng thái khác nhau.
5. Đặt việc hiển thị ở trang, chuyển dữ liệu nhỏ qua một hợp đồng rõ ràng và bỏ kết quả không còn thuộc lượt giao diện hiện tại.
6. Kiểm chứng mô hình bằng fixture hữu hạn, đồng thời chỉ ra điều chưa được chứng minh về trình duyệt thật.

## 1. Bắt đầu từ bốn câu hỏi, không từ một lời gọi API

Giả sử nền tảng học JavaScript có khu vực khóa học và một phòng thực hành. Một người phát triển muốn bổ sung khả năng ngoại tuyến. Khi mở trang khóa học, họ thấy dòng “worker active” rồi cho rằng mọi thứ đã sẵn sàng: trang hiện tại đã được điều khiển, tài nguyên đã có bản sao, worker có thể cập nhật giao diện và tiếp tục đếm tiến độ ở một biến toàn cục.

Bốn suy luận đó không đi cùng nhau. Bài này chưa xây dựng bộ ngoại tuyến, chưa đăng ký một Service Worker và chưa xử lý yêu cầu mạng. Việc cần làm trước là có từ vựng và mô hình quan sát đủ chính xác để không đưa những lời hứa sai vào kiến trúc sau này.

Hãy hỏi theo thứ tự:

| Câu hỏi | Bằng chứng phù hợp | Điều chưa được phép kết luận |
| --- | --- | --- |
| Ngữ cảnh có đủ điều kiện tối thiểu không? | Trạng thái secure context, API được cung cấp và chính sách liên quan | Đăng ký hoặc cài đặt chắc chắn thành công |
| Đăng ký nào phù hợp với URL client? | Scope và thuật toán chọn đăng ký trong đúng ngữ cảnh lưu trữ | Trang đang mở đã đổi controller |
| Trang này hiện có controller nào? | Quan sát controller của chính client ở thời điểm đó | Mọi trang khác có cùng trạng thái |
| Đoạn mã đang chạy ở đâu? | Ngữ cảnh trang hay ServiceWorkerGlobalScope | Worker có `document`, hoặc RAM của worker là dữ liệu bền vững |

Những hàng trên là một trình tự thiết kế và chẩn đoán, không phải thuật toán thay thế trình duyệt. Đầu vào của demo bên dưới đều là dữ kiện tổng hợp trong RAM. Địa chỉ có đuôi `.invalid` chỉ là chuỗi để phân tích; không có bước nào mở chúng.

### 1.1. Sản phẩm đầu ra của bài

Kết thúc bài, bạn có một trang HTML học tập có thể:

- Chọn một trong mười hai tình huống đã định trước.
- Nhìn riêng kết quả kiểm tra điều kiện, đăng ký ứng viên và controller được khai báo trong fixture.
- Tạo một yêu cầu tính bản tóm tắt nhỏ, giao kết quả theo bước và quan sát trang mới là nơi vẽ kết quả.
- Thay lượt giao diện hoặc khởi tạo lại runtime mô phỏng để thấy vì sao cần kiểm quyền sở hữu kết quả.
- Chạy lại bộ assertion trên chính core đã lưu.

Trang đó **không** chứa lời gọi đăng ký, không tạo Worker thật, không có handler chặn mạng, không truy cập cache hay kho dữ liệu và không gọi mạng. Nó cũng không dò đăng ký sẵn có trong trình duyệt của người học.

### 1.2. Những điều không nằm trong phạm vi

Bài chưa hướng dẫn vòng đời cài đặt/cập nhật đầy đủ, chiến lược cache, thông báo đẩy, công việc nền, xử lý yêu cầu hay phối hợp phiên bản tài nguyên. Chúng cần hợp đồng riêng. Việc một ứng dụng có thể dùng Service Worker không có nghĩa mọi chức năng cần đưa vào đó.

Nếu yêu cầu chỉ là tính toán tốn CPU cho một trang đang mở, hãy phân tích nhu cầu worker tính toán riêng thay vì chọn Service Worker chỉ vì có chữ “worker”. Nếu yêu cầu chỉ là đổi nhãn nút, trang có DOM đã có đủ trách nhiệm đó. Bài toán quyết định công cụ, không phải ngược lại.

## 2. Bản đồ ngắn của nền tảng thật

### 2.1. Trang, registration, worker và runtime

Bốn tên này thường xuất hiện gần nhau nhưng không chỉ cùng một vật:

| Khái niệm | Nên hiểu bằng câu hỏi nào? | Một ví dụ suy luận sai |
| --- | --- | --- |
| Trang/client | Ai đang sử dụng ứng dụng ở ngữ cảnh này? | Một tab có controller thì tab kia chắc cũng có |
| Registration | Nhóm thông tin nào gắn với scope và ngữ cảnh lưu trữ? | Object registration còn tồn tại thì runtime luôn chạy |
| Worker theo phiên bản | Phiên bản mã nào đang ở vai trò installing, waiting hoặc active? | Có active thì trang mở từ trước chắc đã được điều khiển |
| Runtime đang thực thi | Lần thực thi hiện tại đang xử lý công việc nào? | Biến trong runtime vẫn giữ nguyên sau khi worker khởi động lại |

Theo mô hình Service Workers, thời gian sống của lần thực thi gắn với việc xử lý sự kiện; trình duyệt có thể kết thúc một worker không còn công việc. Registration và client không phải cùng một vòng đời với lần thực thi đó. Controller là quan hệ của một client cụ thể, không phải một cờ “đã cài cho cả website”. Đối chiếu [mô hình và lifetime của Service Workers](https://w3c.github.io/ServiceWorker/#service-worker-concept) và [controller](https://w3c.github.io/ServiceWorker/#navigator-service-worker-controller).

Từ đó, trong thiết kế của bài:

- Bộ đếm ở RAM chỉ là số lần một runtime mô phỏng đã xử lý yêu cầu, không phải tổng tiến độ học.
- Danh sách đăng ký được fixture giữ riêng với bộ đếm đó.
- Một lần khởi tạo lại runtime không tự biến thành mất registration.
- Một trang đang ở trong URL có thể phù hợp scope vẫn cần bằng chứng controller riêng.

Không dùng sự tồn tại của object JavaScript ở trang để suy ra một tiến trình hệ điều hành đang sống. Bạn đang làm việc với các abstraction của nền tảng web.

### 2.2. Secure context không chỉ là phép kiểm chuỗi

Service Worker là tính năng bị giới hạn theo secure context. Trên triển khai web thông thường, hãy chuẩn bị HTTPS đúng cho ứng dụng. Tuy nhiên, `url.startsWith("https:")` không phải bộ đánh giá secure context: quan hệ nhúng và các origin được coi là có thể tin cậy cũng liên quan. Loopback/localhost có cách xử lý phát triển riêng trong tiêu chuẩn; không suy rộng thành mọi URL HTTP đều đủ điều kiện. Khi cần quan sát trạng thái thật, `isSecureContext` là thông tin do nền tảng cung cấp, không phải phép đo được demo này thực hiện. Xem [Secure Contexts: ngữ cảnh nhúng](https://w3c.github.io/webappsec-secure-contexts/#examples-framed) và [origin có thể tin cậy](https://w3c.github.io/webappsec-secure-contexts/#is-origin-trustworthy).

Ngay cả một giá trị secure context đúng cũng chưa trả lời:

- API có được cung cấp cho môi trường đang dùng không?
- Chính sách, cấu hình hoặc lựa chọn sử dụng có cho phép tính năng không?
- Mã script có đúng origin và được phục vụ đúng điều kiện không?
- Việc cài đặt và kích hoạt có thành công không?
- Client hiện tại có controller không?

Ở demo, ba cờ `secure`, `apiAvailable`, `policyAllowed` là **đầu vào giả định**. Core không kiểm `navigator`, không đọc `isSecureContext` thật và không kết luận engine hỗ trợ Service Worker. Ca `insecure` cố ý vẫn có URL HTTPS ở chuỗi mô tả, nhưng cờ secure bằng false, nhằm buộc người học không lấy chuỗi thay cho trạng thái môi trường.

Đó không phải phép tái hiện một frame cụ thể. Nó chỉ kiểm rằng chương trình tiếp nhận dữ kiện đã được cung cấp thay vì tự bịa một kết luận thuận tiện.

### 2.3. Scope là phạm vi chọn client, không phải quyền đọc DOM

Scope là URL của đăng ký. Trong trường hợp URL đơn giản cùng ngữ cảnh lưu trữ, lựa chọn đăng ký dựa trên khớp tiền tố phù hợp, ưu tiên scope dài hơn; sau đó còn phải xét worker active của đăng ký được chọn. Bài chỉ mô phỏng một tập path kết thúc bằng `/`, không query, không fragment, không mã hóa path và không phân vùng. Script cùng origin và giới hạn scope còn chịu các kiểm tra đăng ký riêng của nền tảng; scope mặc định thường gắn với thư mục script. Xem [đăng ký và scope](https://w3c.github.io/ServiceWorker/#service-worker-registration-concept) và [registration matching](https://w3c.github.io/ServiceWorker/#scope-match-algorithm).

Đọc ví dụ sau như **bảng kế hoạch của chủ ứng dụng**, không như cấu hình có thể tự đem áp dụng lên một dịch vụ bên ngoài:

| ID giả định | Scope | Phiên bản active trong fixture |
| --- | --- | --- |
| root | `https://learn.invalid/` | 1 |
| course | `https://learn.invalid/course/` | 1 |
| lab | `https://learn.invalid/course/lab/` | 2 |

Với URL `https://learn.invalid/course/lab/start`, mô hình chọn `lab`. Nó không chọn `root` chỉ vì root xuất hiện trước trong mảng. Nếu đăng ký `lab` không có active, mô hình báo `NO_ACTIVE`, không tự lùi về worker rộng hơn để có một kết quả “đẹp”.

Với URL `https://learn.invalid/courses/start`, scope `/course/` không khớp. Dấu `/` cuối có ý nghĩa trong cách thiết kế path của ví dụ. Không nên biến kiểm tra prefix thành một hệ thống phân quyền, cũng không tự mở rộng scope chỉ để làm mất thông báo lỗi. Khi triển khai thuộc quyền quản trị của mình, chọn phạm vi nhỏ có lý do và giữ cấu hình phía máy chủ nhất quán; bài này không thay đổi cấu hình đó.

Scope cũng không phải danh sách mọi URL tài nguyên được phép xử lý, không phải chính sách CORS và không cấp quyền sửa giao diện. Bài không cài bất kỳ cơ chế xử lý request nào; hãy tránh suy từ bảng path sang những quyền không được nó mô tả.

### 2.4. Vì sao không đọc `document` trong worker?

Một Service Worker chạy trong `ServiceWorkerGlobalScope`, dựa trên ngữ cảnh worker, không phải một `Window` có Document của trang. Để đổi giao diện, trang tiếp nhận dữ liệu phù hợp rồi tự render. Đối chiếu [ServiceWorkerGlobalScope](https://w3c.github.io/ServiceWorker/#serviceworkerglobalscope) và [WorkerGlobalScope của HTML](https://html.spec.whatwg.org/multipage/workers.html#the-workerglobalscope-common-interface).

Trong kiến trúc mẫu, một hàm xử lý dữ liệu nhận `topic` và trả `count` cùng một nhãn ngắn. Nó không nhận element, selector, callback render hoặc object DOM. Trang giữ `output` và gọi `textContent` sau các cổng kiểm tra. Đây là ranh giới do ứng dụng chọn để dễ giải thích và kiểm thử; không phải một polyfill của truyền thông điệp native.

Không đưa DOM vào dữ liệu rồi hy vọng cơ chế truyền sẽ biến nó thành DOM ở phía kia. Chuyển một yêu cầu dữ liệu nhỏ, có schema và định danh lượt. Quyết định element nào đổi màu vẫn thuộc trang.

## 3. Hợp đồng của phòng thí nghiệm

### 3.1. Ba kết quả cần giữ riêng

`inspect()` có ba nhóm dữ kiện:

1. `analysis.planCode`: điều kiện của **kế hoạch trong lab**, ví dụ `INSECURE`, `NO_MATCH` hoặc `CANDIDATE`.
2. `analysis.selected`: đăng ký được phép chọn trong tập URL giản lược; có thể null, hoặc có activeVersion bằng null.
3. `analysis.controller`: bằng chứng controller do fixture khai báo, có ba trạng thái `UNOBSERVED`, `NONE`, `OBSERVED`.

`UNOBSERVED` khác `NONE`. Nhánh thứ nhất nghĩa là đầu vào chưa cung cấp quan sát; nhánh thứ hai nghĩa là snapshot đã cung cấp null. Cả hai đều chưa được phép làm đường tạo yêu cầu mô phỏng. Không thay thông tin thiếu bằng giả định “chưa có”, rồi dùng giả định đó làm kết luận nền tảng.

`CANDIDATE` không mang nghĩa registered, installed, controlled hay offline-ready. Nó chỉ là đầu ra của các điều kiện mà lab có mô hình hóa. Giao diện luôn in nhãn đầy đủ để người học không rút gọn quá mức.

### 3.2. Dữ kiện và giới hạn cố định

- Mười hai ca; tối đa ba đăng ký tổng hợp mỗi ca.
- Hai chủ đề được phép: `dom`, `events`.
- Mỗi instance phát tối đa tám yêu cầu và giữ tối đa hai yêu cầu chờ.
- Các nhãn được dựng từ enum cố định; không đưa văn bản người dùng vào HTML.
- Nhật ký giữ tám dòng gần nhất.
- Không có timer, worker, fetch, storage, cookie, cache, IndexedDB hoặc registry native.
- URL chỉ được parse để so origin/path; không phải đích truy cập.

Các giới hạn đó làm kết quả có thể dự đoán bằng tay. Chúng không phải hạn mức của Service Worker thật.

### 3.3. Quyền sở hữu của kết quả

Một vé mô phỏng chứa:

| Field | Vai trò trong lab | Không được hiểu là |
| --- | --- | --- |
| `requestId` | Chọn yêu cầu mới nhất của instance | ID tài khoản hoặc bí mật |
| `viewEpoch` | Phân biệt lượt giao diện | Cơ chế xác thực người dùng |
| `runtimeEpoch` | Bỏ công việc thuộc runtime mô phỏng cũ | Thuộc tính native của ServiceWorker |
| `controllerId`/`controllerVersion` | Ghi nhận snapshot mà lab dùng để gửi | Bằng chứng lấy được từ trình duyệt |
| `topic` | Enum công khai nhỏ | Dữ liệu học cá nhân |

Hàm worker giả chỉ tính dữ liệu. Hàm chấp nhận ở trang quyết định có còn được hiển thị không. Việc kết quả tính đúng chưa đủ để nó còn thuộc giao diện hiện tại.

### 3.4. Sơ đồ quyết định

```mermaid
flowchart TD
  A[Chọn fixture mới] --> B{Secure được cung cấp?}
  B -->|Không| C[INSECURE]
  B -->|Có| D{API và policy cho phép?}
  D -->|Không| E[Không tạo yêu cầu lab]
  D -->|Có| F{Script cùng origin trong kế hoạch?}
  F -->|Không| G[SCRIPT_ORIGIN_MISMATCH]
  F -->|Có| H[Chọn scope khớp dài nhất]
  H --> I{Có registration?}
  I -->|Không| J[NO_MATCH]
  I -->|Có| K{Có active trong fixture?}
  K -->|Không| L[NO_ACTIVE]
  K -->|Có| M[CANDIDATE chỉ là kế hoạch]
  M --> N{Controller được quan sát riêng?}
  N -->|Không| O[Không gửi dữ liệu mô phỏng]
  N -->|Có| P[Tạo vé dữ liệu nhỏ]
  P --> Q[Hàm xử lý thuần trả dữ liệu]
  Q --> R{Đúng runtime, view, request?}
  R -->|Không| S[Bỏ kết quả cũ]
  R -->|Có| T[Trang render bằng textContent]
```

Nhánh `M → N` là chỗ dễ bị bỏ quên nhất. Một bộ chọn scope không có đủ thông tin để trả lời quan hệ controller của trang đã tồn tại. Lab có ca `nested` để làm hai ô đó khác nhau một cách có chủ đích.

## 4. Ví dụ hoàn chỉnh: quan sát ranh giới mà không đăng ký worker

Lưu toàn bộ khối HTML vào một file học tập riêng do bạn tạo. Trang không có tài nguyên bên ngoài. Có thể mở để quan sát UI mà không triển khai lên máy chủ hay cấp quyền gì. Việc UI mở được không phải kiểm thử Service Worker native.

Thử trước ba thao tác:

1. Chọn `first`, nhìn `CANDIDATE` nhưng controller bằng `NONE`, bấm Tạo yêu cầu và thấy bị từ chối.
2. Chọn `nested`, nhìn ứng viên là `lab` nhưng snapshot controller là `course`; đây là hai dữ kiện riêng.
3. Chọn `controlled`, tạo yêu cầu, thay lượt view rồi giao kết quả. Worker giả có thể tính xong nhưng trang phải bỏ kết quả cũ.

```html
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Scope và ngữ cảnh Service Worker: lab RAM</title>
<style>
body{font:16px/1.55 system-ui;max-width:950px;margin:2rem auto;padding:0 1rem}
fieldset{margin:1rem 0;padding:1rem}button,select{font:inherit;margin:.25rem;padding:.4rem}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f1f4f7;padding:1rem}
.notice{border-left:5px solid #185d88;padding:.7rem;background:#edf7ff}
output{display:block;min-height:1.5em;font-weight:600}button:focus,select:focus{outline:3px solid #935900}
</style>
</head>
<body>
<h1>Scope, controller và DOM</h1>
<p class="notice">Chỉ mô hình RAM. Không đăng ký Service Worker, không chặn mạng,
không đọc cache hoặc đăng ký thật. URL .invalid chỉ là dữ liệu.</p>
<fieldset>
<legend>Chọn dữ kiện tổng hợp</legend>
<label for="case">Tình huống</label><select id="case"></select>
<label for="topic">Chủ đề</label>
<select id="topic"><option value="dom">DOM</option><option value="events">Sự kiện</option></select>
<button id="reset" type="button">Tạo lại ca</button>
</fieldset>
<fieldset>
<legend>Điều khiển mô phỏng theo bước</legend>
<button id="prepare" type="button">Tạo yêu cầu</button>
<button id="deliver" type="button">Giao kết quả đầu</button>
<button id="restart" type="button">Khởi tạo lại runtime RAM</button>
<button id="view" type="button">Thay lượt view</button>
<button id="dispose" type="button">Tháo lab</button>
</fieldset>
<p>Thông báo thao tác:</p><output id="status" aria-live="polite"></output>
<p>Kết quả do trang vẽ:</p><output id="result"></output>
<h2>Snapshot của mô hình</h2><pre id="snapshot"></pre>
<script>
(() => {
  "use strict";
  const ORIGIN = "https://learn.invalid";
  const TOPICS = Object.freeze({ dom: 2, events: 3 });
  const IDS = Object.freeze([
    "controlled", "first", "nested", "no-active", "no-match", "insecure",
    "no-api", "policy-denied", "cross-script", "different-origin",
    "lookalike-path", "unobserved"
  ]);
  const copy = value => JSON.parse(JSON.stringify(value));
  const own = (value, key) => Object.prototype.hasOwnProperty.call(value, key);
  const integer = value => Number.isSafeInteger(value) && value > 0;
  function fixture(id) {
    if (!IDS.includes(id)) throw new TypeError("Unknown fixture");
    const cfg = {
      id, secure: true, apiAvailable: true, policyAllowed: true,
      pageURL: ORIGIN + "/course/start",
      scriptURL: ORIGIN + "/course/sw.js",
      registrations: [
        { id: "root", scope: ORIGIN + "/", activeVersion: 1 },
        { id: "course", scope: ORIGIN + "/course/", activeVersion: 1 },
        { id: "lab", scope: ORIGIN + "/course/lab/", activeVersion: 2 }
      ],
      observedController: { id: "course", version: 1 }
    };
    if (id === "first") cfg.observedController = null;
    if (id === "nested" || id === "no-active") {
      cfg.pageURL = ORIGIN + "/course/lab/start";
    }
    if (id === "no-active") {
      cfg.registrations[2].activeVersion = null;
      cfg.observedController = null;
    }
    if (id === "no-match") {
      cfg.pageURL = ORIGIN + "/help/start";
      cfg.registrations = cfg.registrations.slice(1);
      cfg.observedController = null;
    }
    if (id === "insecure") cfg.secure = false;
    if (id === "no-api") cfg.apiAvailable = false;
    if (id === "policy-denied") cfg.policyAllowed = false;
    if (id === "cross-script") cfg.scriptURL = "https://static.invalid/sw.js";
    if (id === "different-origin") {
      cfg.pageURL = "https://other.invalid/course/start";
      cfg.scriptURL = "https://other.invalid/course/sw.js";
      cfg.observedController = null;
    }
    if (id === "lookalike-path") {
      cfg.pageURL = ORIGIN + "/courses/start";
      cfg.observedController = { id: "root", version: 1 };
    }
    if (id === "unobserved") delete cfg.observedController;
    return cfg;
  }
  function selectRegistration(cfg) {
    const page = new URL(cfg.pageURL);
    const matches = cfg.registrations.filter(registration => {
      const scope = new URL(registration.scope);
      return scope.origin === page.origin && page.pathname.startsWith(scope.pathname);
    });
    matches.sort((a, b) => b.scope.length - a.scope.length);
    return matches[0] || null;
  }
  function controllerEvidence(cfg) {
    if (!own(cfg, "observedController")) return { state: "UNOBSERVED" };
    if (cfg.observedController === null) return { state: "NONE" };
    return { state: "OBSERVED", ...copy(cfg.observedController) };
  }
  function analyze(cfg) {
    let planCode;
    let selected = null;
    if (!cfg.secure) planCode = "INSECURE";
    else if (!cfg.apiAvailable) planCode = "API_UNAVAILABLE";
    else if (!cfg.policyAllowed) planCode = "POLICY_BLOCKED";
    else if (new URL(cfg.pageURL).origin !== new URL(cfg.scriptURL).origin) {
      planCode = "SCRIPT_ORIGIN_MISMATCH";
    } else {
      selected = selectRegistration(cfg);
      planCode = !selected ? "NO_MATCH" :
        selected.activeVersion === null ? "NO_ACTIVE" : "CANDIDATE";
    }
    return {
      planCode, selected: selected ? copy(selected) : null,
      controller: controllerEvidence(cfg),
      capabilities: { workerHasDOM: false, pageRenders: true, durableGlobals: false }
    };
  }
  function workerReply(ticket) {
    if (!ticket || typeof ticket !== "object" || Array.isArray(ticket)) {
      throw new TypeError("Invalid ticket");
    }
    const fields = ["kind", "requestId", "viewEpoch", "runtimeEpoch",
      "controllerId", "controllerVersion", "topic"];
    if (Object.keys(ticket).length !== fields.length ||
        !fields.every(key => own(ticket, key)) ||
        ticket.kind !== "SUMMARY_REQUEST" ||
        !integer(ticket.requestId) || !integer(ticket.viewEpoch) ||
        !integer(ticket.runtimeEpoch) || !integer(ticket.controllerVersion) ||
        !["root", "course", "lab"].includes(ticket.controllerId) ||
        !own(TOPICS, ticket.topic)) {
      throw new TypeError("Invalid ticket");
    }
    return {
      kind: "SUMMARY_RESULT", requestId: ticket.requestId,
      viewEpoch: ticket.viewEpoch, runtimeEpoch: ticket.runtimeEpoch,
      controllerId: ticket.controllerId, controllerVersion: ticket.controllerVersion,
      topic: ticket.topic, count: TOPICS[ticket.topic],
      label: ticket.topic === "dom" ? "Hai mục DOM tổng hợp" : "Ba mục sự kiện tổng hợp"
    };
  }
  function make(id) {
    const cfg = fixture(id);
    const analysis = analyze(cfg);
    let viewEpoch = 1;
    let runtimeEpoch = 1;
    let issued = 0;
    let latest = 0;
    let handled = 0;
    let applied = 0;
    let disposed = false;
    let result = null;
    let pending = [];
    const log = [];
    function note(code) {
      log.push(code);
      if (log.length > 8) log.shift();
      return { ok: code === "QUEUED" || code === "APPLIED" ||
        code === "VIEW_CHANGED" || code === "RUNTIME_RESTARTED" || code === "DISPOSED", code };
    }
    function canPrepare() {
      if (disposed) return "DISPOSED";
      if (analysis.planCode !== "CANDIDATE") return analysis.planCode;
      if (analysis.controller.state !== "OBSERVED") return "NO_OBSERVED_CONTROLLER";
      if (issued >= 8) return "LAB_LIMIT";
      if (pending.length >= 2) return "QUEUE_FULL";
      return null;
    }
    function prepare(topic) {
      const blocked = canPrepare();
      if (blocked) return { ...note(blocked), ok: false };
      if (!own(TOPICS, topic)) return note("INVALID_TOPIC");
      latest = ++issued;
      const ticket = {
        kind: "SUMMARY_REQUEST", requestId: latest, viewEpoch, runtimeEpoch,
        controllerId: analysis.controller.id,
        controllerVersion: analysis.controller.version, topic
      };
      pending.push(ticket);
      return { ...note("QUEUED"), ticket: copy(ticket) };
    }
    function deliver() {
      if (disposed) return { ...note("DISPOSED"), ok: false };
      if (!pending.length) return note("EMPTY_QUEUE");
      const ticket = pending.shift();
      if (ticket.runtimeEpoch !== runtimeEpoch) return note("STALE_RUNTIME");
      const reply = workerReply(ticket);
      handled += 1;
      if (reply.viewEpoch !== viewEpoch) return note("STALE_VIEW");
      if (reply.requestId !== latest) return note("OUTDATED_REQUEST");
      if (analysis.controller.state !== "OBSERVED" ||
          reply.controllerId !== analysis.controller.id ||
          reply.controllerVersion !== analysis.controller.version) {
        return note("CONTROLLER_CHANGED");
      }
      result = copy(reply);
      applied += 1;
      return { ...note("APPLIED"), result: copy(result) };
    }
    function replaceView() {
      if (disposed) return { ...note("DISPOSED"), ok: false };
      viewEpoch += 1;
      latest = 0;
      result = null;
      return note("VIEW_CHANGED");
    }
    function restartRuntime() {
      if (disposed) return { ...note("DISPOSED"), ok: false };
      runtimeEpoch += 1;
      handled = 0;
      return note("RUNTIME_RESTARTED");
    }
    function dispose() {
      if (disposed) return { ok: true, code: "ALREADY_DISPOSED" };
      disposed = true;
      pending = [];
      result = null;
      viewEpoch += 1;
      return note("DISPOSED");
    }
    function inspect() {
      return copy({
        fixture: cfg.id, pageURL: cfg.pageURL, scriptURL: cfg.scriptURL,
        analysis, viewEpoch, runtimeEpoch, issued, latest, handled, applied,
        disposed, pending: pending.length, result, log
      });
    }
    return Object.freeze({ prepare, deliver, replaceView, restartRuntime, dispose, inspect });
  }
  globalThis.scopeLesson = Object.freeze({
    ids: IDS, make, workerReply,
    describe: id => analyze(fixture(id))
  });
})();
</script>
<script>
(() => {
  "use strict";
  const byId = id => document.getElementById(id);
  const select = byId("case");
  for (const id of scopeLesson.ids) {
    const option = document.createElement("option");
    option.value = id;
    option.textContent = id;
    select.append(option);
  }
  select.value = "controlled";
  let lab = null;
  function render(message) {
    const state = lab.inspect();
    byId("snapshot").textContent = JSON.stringify(state, null, 2);
    byId("status").textContent = message;
    byId("result").textContent = state.result ? state.result.label : "Chưa có kết quả của view này";
  }
  function reset() {
    if (lab) lab.dispose();
    lab = scopeLesson.make(select.value);
    render("Đã tạo fixture mới; chưa quan sát môi trường trình duyệt thật");
  }
  function action(fn) {
    try { render(fn().code); }
    catch (error) { render("Lỗi của lab: " + error.message); }
  }
  byId("prepare").addEventListener("click", () => action(() => lab.prepare(byId("topic").value)));
  byId("deliver").addEventListener("click", () => action(() => lab.deliver()));
  byId("restart").addEventListener("click", () => action(() => lab.restartRuntime()));
  byId("view").addEventListener("click", () => action(() => lab.replaceView()));
  byId("dispose").addEventListener("click", () => action(() => lab.dispose()));
  byId("reset").addEventListener("click", reset);
  select.addEventListener("change", reset);
  reset();
})();
</script>
</body>
</html>
```

### 4.1. Ba quyết định thiết kế của case

**Điều kiện được cung cấp, không được đo bằng mẹo.** Một fixture nói secure bằng false thì core giữ nguyên ý nghĩa đó, dù chuỗi URL bắt đầu bằng HTTPS. Cái giá là lab không xác nhận môi trường thật; lợi ích là kiểm được logic tiếp nhận thông tin mà không trộn kết luận của engine với suy đoán từ URL.

**Ứng viên và controller có ô riêng.** `nested` có ứng viên `lab` nhưng snapshot controller `course`. Core không “sửa cho khớp”. Bài không tái hiện thuật toán chuyển controller; nó buộc người đọc hiểu một kế hoạch chọn scope và một quan sát hiện tại có thể không phải cùng câu hỏi. Khi dữ kiện quan sát chưa có, `UNOBSERVED` không bị ép thành null.

**Worker trả dữ liệu, trang quyết định hiển thị.** `workerReply` không nhận DOM. `deliver` kiểm quyền của runtime, view, request và snapshot controller trước khi lưu `result`; script UI mới render. Nhánh `STALE_VIEW` minh họa một kết quả tính đúng nhưng không còn phù hợp để vẽ. Đây là chính sách ứng dụng mô phỏng, không phải cờ native có tên viewEpoch.

### 4.2. Vì sao `no-active` không lùi về `course`?

Việc lọc chỉ các đăng ký có active rồi mới chọn scope sẽ trả một câu trả lời khác. Với lab, cách đó che đi dữ kiện quan trọng: scope cụ thể nhất đã phù hợp, nhưng đăng ký đó chưa có active. Chương trình phải nói rõ `NO_ACTIVE`, không tìm một đường rộng hơn chỉ để nút tiếp tục hoạt động.

Điều này không biến lab thành bộ mô phỏng cài đặt. Các trạng thái waiting/installing không được chạy. Bài chỉ giữ đúng thứ tự hai câu hỏi mà nó có mô hình: chọn đăng ký trước, xem active sau. Các ca khởi tạo, cập nhật và control thực tế cần kiểm riêng ở chương trình native được cho phép.

### 4.3. `copy()` không phải serializer của thông điệp native

Dữ liệu của core chỉ gồm object thường, enum, số nhỏ, chuỗi và null. Vì thế JSON copy đủ cho snapshot học tập này. Nó không phải mô hình structured clone của nền tảng: không có Blob, Map, Set, graph lặp, transferable hay DOM object.

Không thay `copy` thành một lời hứa rằng mọi payload đều truyền được. Trong ứng dụng khác, chọn schema có chủ đích, kiểm tra dữ liệu nhận và phân biệt giới hạn dữ liệu của mình với cơ chế sao chép của nền tảng. Lab không gửi `postMessage` thật và không kiểm nguồn thông điệp của một worker thật.

## 5. Chạy từng ca và giải thích đầu ra

Bảng sau áp dụng đúng snapshot lúc tạo instance, chưa thao tác thêm. `selected` null trong các nhánh điều kiện là vì lab dừng phân tích kế hoạch ở đó; không phải bằng chứng registry native trống.

| Fixture | planCode | selected | Controller do fixture cung cấp | Ý nghĩa cần giữ |
| --- | --- | --- | --- | --- |
| controlled | CANDIDATE | course/1 | OBSERVED course/1 | Đủ cho đường gửi mô phỏng, không chứng minh native |
| first | CANDIDATE | course/1 | NONE | Có ứng viên không có nghĩa trang đã controlled |
| nested | CANDIDATE | lab/2 | OBSERVED course/1 | Lựa chọn scope và quan sát trang là hai dữ kiện |
| no-active | NO_ACTIVE | lab/null | NONE | Không bỏ qua scope cụ thể để chọn active rộng hơn |
| no-match | NO_MATCH | null | NONE | Không có đăng ký phù hợp trong tập fixture |
| insecure | INSECURE | null | OBSERVED theo dữ kiện khác | Không dùng HTTPS string để đảo cờ secure |
| no-api | API_UNAVAILABLE | null | OBSERVED theo dữ kiện khác | Không hỗ trợ API khác với không có đăng ký |
| policy-denied | POLICY_BLOCKED | null | OBSERVED theo dữ kiện khác | Không tự tìm cách vượt chính sách |
| cross-script | SCRIPT_ORIGIN_MISMATCH | null | OBSERVED theo dữ kiện khác | Kế hoạch script khác origin bị chặn trong lab |
| different-origin | NO_MATCH | null | NONE | Cùng path nhưng origin khác không thành cùng phạm vi |
| lookalike-path | CANDIDATE | root/1 | OBSERVED root/1 | `/courses/` không phải `/course/` |
| unobserved | CANDIDATE | course/1 | UNOBSERVED | Thiếu quan sát không bị giả thành null |

Một số ca giữ nguyên snapshot controller gốc khi thay cờ điều kiện. Đó là chủ đích để kiểm core không dùng một ô quan sát thay cho ô khác; không được gọi chúng là ảnh chụp một tình huống native đã thực sự xảy ra. `prepare` vẫn tuân theo cổng kế hoạch và không tạo yêu cầu trong ba ca bị chặn.

### 5.1. Ca bình thường có ba thời điểm

Tạo `controlled` rồi chọn DOM:

1. Trước `prepare`, `issued=0`, `pending=0`, `result=null`.
2. Sau `prepare`, `issued=1`, `pending=1`, kết quả vẫn null. Vé đã được tạo không có nghĩa tính xong hay vẽ xong.
3. Sau `deliver`, `handled=1`, `applied=1`, `pending=0`, kết quả có count bằng 2.

`handled` đếm kết quả qua xử lý thuần của runtime hiện tại; `applied` đếm lần trang đã chấp nhận trong vòng đời instance. Hai số đó có thể khác nhau. Không dùng chúng làm tiến độ học thật.

### 5.2. Hai yêu cầu, kết quả cũ đến trước

Ở fixture mới, tạo DOM rồi tạo Sự kiện. Queue có hai vé và `latest=2`. Khi giao vé DOM đầu tiên, worker giả tính được nhưng trang trả `OUTDATED_REQUEST`; `handled=1`, `applied=0`, `result=null`. Giao vé thứ hai mới trả `APPLIED` và có count bằng 3.

Chính sách ở đây là “chỉ yêu cầu mới nhất được vẽ”. Không phải mọi sản phẩm đều cần chính sách đó, nhưng sản phẩm nào cũng cần nói rõ. Nếu giao diện là một bảng nhiều hàng độc lập, có thể cần định danh theo từng hàng thay vì một biến latest chung. Không thay chính sách mà quên thay expected output của test.

### 5.3. Thay view khi có kết quả chờ

Tạo DOM rồi bấm Thay lượt view. Core tăng `viewEpoch`, bỏ result và latest của view cũ, nhưng giữ vé để người học nhìn nhánh bỏ kết quả. Giao vé đó trả `STALE_VIEW`.

Trong một ứng dụng thật, một tác vụ có thể cần được hủy, còn kết quả chưa thể hủy vẫn phải được ngăn công bố sai. Bài không giả vờ rằng tăng một số RAM đã hủy công việc ở engine. Nó chỉ thực hiện việc thuộc quyền trang trong mô hình: không tiếp nhận một kết quả cũ làm kết quả view mới.

### 5.4. Khởi tạo lại runtime không phải xóa registration

Sau một lần giao thành công, bấm Khởi tạo lại runtime RAM. `runtimeEpoch` tăng và `handled` trở về 0, nhưng `analysis.selected` và `analysis.controller` không đổi. Một vé tạo trước restart bị từ chối `STALE_RUNTIME` khi giao.

Đó là một thí nghiệm về thiết kế RAM, không phải cách trình duyệt xử lý thông điệp đang bay qua một lần dừng worker. Chỉ từ lab này, không được khẳng định event native bị bỏ, được chạy lại, hay được giao theo thứ tự nào. Kết luận chắc ở đây là bộ đếm runtime không thể làm nguồn chân lý bền vững.

Lưu ý `applied` thuộc phía trang của instance nên không reset theo runtime. Nếu muốn tổng thể hiện “đã xử lý trong runtime”, đọc `handled`, không lấy nhầm `applied`. Tên bộ đếm phải thể hiện chủ sở hữu.

### 5.5. Tháo lab và làm lại

`dispose` bỏ queue và result, thu hồi quyền dùng instance. Gọi lần hai trả `ALREADY_DISPOSED` mà không phát sinh tác dụng phụ thêm. Các lệnh tạo/giao/thay view/restart sau đó bị từ chối; chỉ `inspect` vẫn cho đọc snapshot.

Nút Tạo lại ca tạo một instance mới. Nó không unregister, không xóa cache, không dọn dữ liệu của origin và không ảnh hưởng đăng ký có sẵn. “Reset” trong một sản phẩm phải nói rõ đang reset phần nào. Ở bài học này, chỉ RAM của lab được thay.

## 6. Bộ kiểm thử công bố từ core

Chạy khối sau sau script core trong môi trường JavaScript có `URL`. Không cần chạy script UI hoặc mở trình duyệt. Hàm sẽ dừng ngay tại assertion sai. Số assertion được trả là phép đếm thực tế, không viết cứng vào nhãn thành công.

```javascript
function runScopeLessonTests(L = globalThis.scopeLesson) {
  let checks = 0;
  const assert = (ok, name) => {
    checks += 1;
    if (!ok) throw new Error("FAIL " + name);
  };
  const equal = (a, b, name) => assert(JSON.stringify(a) === JSON.stringify(b), name);
  equal(L.ids.length, 12, "twelve fixtures");
  const expected = {
    controlled: "CANDIDATE", first: "CANDIDATE", nested: "CANDIDATE",
    "no-active": "NO_ACTIVE", "no-match": "NO_MATCH", insecure: "INSECURE",
    "no-api": "API_UNAVAILABLE", "policy-denied": "POLICY_BLOCKED",
    "cross-script": "SCRIPT_ORIGIN_MISMATCH", "different-origin": "NO_MATCH",
    "lookalike-path": "CANDIDATE", unobserved: "CANDIDATE"
  };
  for (const id of L.ids) equal(L.describe(id).planCode, expected[id], id);
  equal(L.describe("nested").selected.id, "lab", "longest scope");
  equal(L.describe("nested").controller.id, "course", "independent observation");
  equal(L.describe("no-active").selected.id, "lab", "no active fallback");
  equal(L.describe("no-active").selected.activeVersion, null, "selected without active");
  equal(L.describe("lookalike-path").selected.id, "root", "slash boundary");
  equal(L.describe("first").controller.state, "NONE", "observed null");
  equal(L.describe("unobserved").controller.state, "UNOBSERVED", "not observed");
  const a = L.make("controlled");
  equal(a.inspect().result, null, "initial result");
  const p = a.prepare("dom");
  equal(p.code, "QUEUED", "queued");
  equal(a.inspect().result, null, "queue is not completion");
  p.ticket.topic = "events";
  equal(a.deliver().result.count, 2, "ticket copy");
  equal(a.inspect().handled, 1, "handled count");
  equal(a.inspect().applied, 1, "applied count");
  const snapshot = a.inspect();
  snapshot.result.count = 99;
  equal(a.inspect().result.count, 2, "snapshot copy");
  equal(a.deliver().code, "EMPTY_QUEUE", "empty queue");
  equal(a.prepare("unknown").code, "INVALID_TOPIC", "topic gate");
  equal(a.inspect().issued, 1, "invalid not issued");
  const b = L.make("controlled");
  b.prepare("dom"); b.prepare("events");
  equal(b.prepare("dom").code, "QUEUE_FULL", "queue bound");
  equal(b.inspect().issued, 2, "full not issued");
  equal(b.deliver().code, "OUTDATED_REQUEST", "older request");
  equal(b.inspect().result, null, "old not applied");
  equal(b.deliver().result.count, 3, "new request");
  equal(b.inspect().handled, 2, "two computations");
  equal(b.inspect().applied, 1, "one application");
  const c = L.make("controlled");
  c.prepare("dom"); c.replaceView();
  equal(c.deliver().code, "STALE_VIEW", "stale view");
  equal(c.inspect().result, null, "new view unchanged");
  c.prepare("events");
  equal(c.deliver().result.count, 3, "new view works");
  const d = L.make("controlled");
  d.prepare("dom"); d.restartRuntime();
  equal(d.deliver().code, "STALE_RUNTIME", "old runtime");
  equal(d.inspect().handled, 0, "old not computed");
  equal(d.inspect().analysis.selected.id, "course", "registration unchanged");
  d.prepare("events"); d.deliver(); d.restartRuntime();
  equal(d.inspect().handled, 0, "runtime counter resets");
  equal(d.inspect().applied, 1, "page count separate");
  for (const id of ["first", "unobserved"]) {
    const lab = L.make(id);
    equal(lab.prepare("dom").code, "NO_OBSERVED_CONTROLLER", id + " gate");
    equal(lab.inspect().pending, 0, id + " no work");
  }
  for (const id of ["insecure", "no-api", "policy-denied", "cross-script",
                    "no-active", "no-match", "different-origin"]) {
    equal(L.make(id).prepare("dom").code, expected[id], id + " prepare");
  }
  const e = L.make("controlled");
  e.prepare("dom");
  equal(e.dispose().code, "DISPOSED", "dispose");
  equal(e.inspect().pending, 0, "queue removed");
  equal(e.prepare("dom").ok, false, "disposed prepare");
  equal(e.deliver().ok, false, "disposed deliver");
  equal(e.dispose().code, "ALREADY_DISPOSED", "idempotent dispose");
  const f = L.make("controlled");
  for (let i = 0; i < 8; i += 1) { f.prepare("dom"); f.deliver(); }
  equal(f.prepare("dom").code, "LAB_LIMIT", "issued bound");
  assert(f.inspect().log.length <= 8, "bounded log");
  let rejected = false;
  try { L.workerReply({ kind: "SUMMARY_REQUEST" }); } catch { rejected = true; }
  assert(rejected, "invalid payload");
  equal(L.describe("controlled").capabilities.workerHasDOM, false, "worker no DOM");
  return { checks, fixtures: L.ids.length, status: "PASS" };
}
console.log(runScopeLessonTests());
```

### 6.1. Mỗi nhóm test bảo vệ điều gì?

- Ma trận mười hai ca bảo vệ thứ tự điều kiện và việc không ghép nhầm bằng chứng.
- `no-active` bảo vệ thứ tự “chọn scope, xét active”, không chỉ kiểm một nhãn cuối.
- Vé và snapshot copy bảo vệ quyền sở hữu object trong RAM.
- Hai yêu cầu bảo vệ chính sách latest-only của case.
- Thay view và restart bảo vệ hai ranh giới đời sống khác nhau.
- Dispose bảo vệ việc kết thúc instance, không biến cleanup thành thao tác nền tảng thật.
- Hạn queue và issued bảo vệ quy mô thí nghiệm; chúng không đo throughput của trình duyệt.
- Invalid payload bảo vệ hợp đồng dữ liệu, không được diễn giải thành kiểm thử an ninh của thông điệp native.

Một assertion PASS chỉ chứng minh code và dữ kiện mà nó thực thi. Tên test có chữ controller không làm Node có controller Service Worker; test đang kiểm object RAM.

### 6.2. Những thiếu sót chủ đích của mô hình

Mô hình không có storage key, partitioning, script fetching, MIME/CSP, service worker job queue, lịch install/activate, document navigation thực, event delivery native, structured cloning native hay quyền engine. Không dùng `selectRegistration` như thư viện để thay thuật toán scope của một website thật.

Nó cũng không có resource cache hoặc mạng dự phòng. Vì vậy, `CANDIDATE` và `APPLIED` không được đổi nhãn thành “ngoại tuyến đã sẵn sàng”. Muốn xác nhận khả năng ngoại tuyến, cần một tập yêu cầu và tiêu chí khác; bài này không thực hiện tập đó.

### 6.3. Bằng chứng thực thi của bản soạn

Core đã lưu được trích từ chính khối HTML và chạy trên Node v24.24.0: bộ công bố trả **65 assertions / 12 fixture PASS**. Một bộ kiểm bổ sung có **180 assertions** cho snapshot tách rời, schema vé, dữ kiện controller độc lập với ứng viên, queue/giới hạn, các epoch và dispose đều PASS. Cả năm lời giải được thực thi; sáu khối JavaScript và hai script HTML compile được. Không dùng kết quả của bản code khác để xác nhận bản đã lưu.

Một DOM/event shim có kiểm trạng thái qua **57 assertions**: chọn đủ mười hai ca, tạo/giao, nhãn lỗi, kết quả cũ, thay view, restart, dispose và reset. Các cổng truy cập native cache, storage, worker và mạng bị đặt bẫy trong môi trường kiểm; số lượt chạm bằng **0**. Đây không phải kiểm render, focus, keyboard hoặc công nghệ hỗ trợ trên trình duyệt. Không có phép đo hiệu năng.

Nhánh CONTROLLER_CHANGED là cổng phòng vệ của code khi so snapshot; fixture cố định không mô phỏng thay đổi controller giữa hai bước, nên không có tuyên bố coverage native cho nhánh đó. Tương tự, workerHasDOM=false là dữ kiện mô hình được đối chiếu tài liệu, không phải một phép đo ServiceWorkerGlobalScope thật do test Node thực hiện.

### 6.4. Kiểm duyệt độc lập của bản hoàn thiện

Bản core và UI được trích lại từ Markdown để rà soát độc lập trên Node v24.24.0. Bộ công bố vẫn trả **65 assertions / 12 fixture PASS**; **220 assertions bổ sung** kiểm dữ kiện ứng viên/controller tách biệt, bản sao vé/snapshot, schema từng field, các cổng từ chối, queue hữu hạn, latest-only, thay view, restart và dispose đều PASS. Cả năm lời giải chạy đúng; tổng cộng sáu khối JavaScript cùng hai script HTML compile được. Các fixture nhỏ không bị mở rộng thành thử tải.

Một DOM/event shim độc lập chạy thêm **93 assertions PASS** qua đủ mười hai lựa chọn, nhãn phản hồi, kết quả đang chờ, dữ kiện thiếu, kết quả cũ, giới hạn và làm lại instance. Các bẫy truy cập registration/worker, cache/storage và mạng ghi nhận **0** lượt chạm. Shim chỉ kiểm logic nối UI; không chứng minh render, focus, keyboard, AT hoặc Service Worker native. Nhánh CONTROLLER_CHANGED vẫn là cổng chưa có ca chuyển controller, không được cộng thành coverage đã thực thi.

Đối chiếu nguồn sơ cấp xác nhận matching phụ thuộc storage key và tiền tố URL được tuần tự hóa; controller thuộc client; lifetime runtime gắn sự kiện. Secure Contexts và giao diện worker global được kiểm riêng. Đây là rà soát tài liệu cho diễn giải của bài, không phải phép chạy thuật toán engine. Toàn bộ tám fenced blocks gốc được giữ nguyên từng byte.

## 7. Từ mô hình về kiến trúc ứng dụng

### 7.1. Giữ UI thuộc về trang

Một thiết kế nhỏ có thể tách:

- **Environment adapter:** thu thập trạng thái thật cần thiết khi được phép triển khai.
- **Policy/core:** diễn giải dữ kiện, giữ trạng thái và đưa ra hành động phù hợp.
- **Worker-side logic:** làm công việc dữ liệu không dựa vào DOM.
- **View adapter:** nhận kết quả hợp lệ, cập nhật giao diện và khả năng truy cập.

Trong bài, cả bốn vai trò ở cùng một trang để người học đọc được. Điều đó không biến `workerReply` thành một Service Worker thật. Chữ “worker-side” mô tả trách nhiệm có thể tách, không nói rằng JavaScript đã chạy trên thread khác.

Một phép kiểm hữu ích là đọc chữ ký hàm: nếu hàm xử lý dữ liệu cần `button`, `document` hoặc selector, ranh giới đang quá rộng. Nếu view phải biết registry chọn scope ra sao mới đổi nhãn, trách nhiệm cũng đang bị trộn. Tách không phải để có nhiều file; tách để mỗi lời hứa có nơi kiểm chứng.

### 7.2. Không dùng scope làm cơ chế phân quyền

Path giúp tổ chức phạm vi hoạt động, không thay quyền truy cập dữ liệu của ứng dụng. Scope có thể chọn client trong một ngữ cảnh, nhưng không phải bằng chứng người dùng được đọc một bản ghi, cũng không phải vùng cách ly dữ liệu cho các tính năng cùng origin.

Vì vậy, core của lab không có tài khoản và không giữ dữ liệu cá nhân. `controllerId` và `viewEpoch` là token điều phối nội bộ, không phải bí mật hoặc credential. Không thêm ý nghĩa an ninh vào một số thứ tự chỉ vì nó giúp test stale result.

### 7.3. Khi thiếu điều kiện, giữ đường dùng trang bình thường

Các trạng thái `API_UNAVAILABLE`, `INSECURE` hoặc `POLICY_BLOCKED` nên là đầu vào của một quyết định trải nghiệm rõ ràng. Với bài học hiện tại, hành động phù hợp là tiếp tục đọc nội dung trang thông thường và không bật chức năng mô phỏng yêu cầu.

Không lặp yêu cầu, không tìm cách mở rộng phạm vi trái mục đích và không gọi một cơ chế khác để né lựa chọn của môi trường. Thiếu worker không tự làm nội dung HTML mất giá trị. Cần tránh thông báo “ứng dụng hỏng” cho một tính năng bổ sung không khả dụng.

Thông báo nên nói phần nào không có, phần nào vẫn dùng được. Ví dụ: “Không có thông tin controller cho lượt này; nội dung bài vẫn đọc được.” Câu đó chính xác hơn “Service Worker không được cài” khi bạn chưa có bằng chứng về registration.

### 7.4. Global state chỉ là tối ưu tạm thời

Nếu một biến toàn cục dùng để nhớ kết quả tính gần đây, hãy đặt tên là cache RAM và có đường tính lại. Đừng đặt nó làm nguồn duy nhất cho trạng thái cần khôi phục. Trong lab, restart xóa `handled`, nhưng một DTO đầy đủ mới vẫn tính được kết quả.

Suy luận ngược cũng sai: registration sống lâu hơn một lượt trang không có nghĩa dữ liệu đã được sao lưu. Khả năng tồn tại của registration, độ bền của kho và bản sao độc lập là các câu hỏi riêng. Bài không ghi vào bất kỳ kho nào và không hứa khôi phục sau khi đóng trang.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách nghĩ sai | Nguyên nhân cần kiểm tra | Cách sửa có thể đối chiếu trong bài |
| --- | --- | --- |
| URL có HTTPS nên bỏ qua cờ secure=false | Lấy dấu hiệu của URL thay kết quả môi trường | Chạy `insecure`; phải giữ INSECURE và không tạo vé |
| API không được cung cấp bị gọi là không có registration | Trộn khả năng quan sát với kết quả quan sát | Giữ API_UNAVAILABLE riêng, không bịa registry trống |
| Có active là báo trang đã controlled | Trộn registration với client | Chạy `first`: CANDIDATE nhưng controller NONE |
| Thiếu quan sát controller bị ép thành null | Dùng giá trị mặc định làm bằng chứng | Chạy `unobserved`: giữ UNOBSERVED riêng |
| Chọn root vì xuất hiện trước trong mảng | Thứ tự dữ liệu được dùng thay độ cụ thể | Chạy `nested`: selected phải là lab |
| Bỏ đăng ký cụ thể chưa active để chọn rộng hơn | Lọc active trước bước chọn registration | Chạy `no-active`: selected lab/null, NO_ACTIVE |
| `/courses/` bị coi là thuộc `/course/` | Bỏ dấu phân tách trong hợp đồng path | Chạy lookalike-path: selected root |
| Worker giả nhận element rồi đổi UI | Trộn xử lý dữ liệu và view | Hàm workerReply chỉ nhận vé schema nhỏ, UI dùng textContent |
| Kết quả DOM cũ ghi đè lựa chọn Sự kiện | Không có chính sách thứ tự | Tạo hai vé, vé đầu phải OUTDATED_REQUEST |
| Thay view xong kết quả cũ vẫn hiện | Quyền công bố không gắn đời view | Tăng viewEpoch, bỏ result và từ chối STALE_VIEW |
| Lấy bộ đếm runtime làm tổng bền vững | Không xác định chủ sở hữu và lifetime | Restart đưa handled về0; không gọi đó là mất registration |
| Reset lab bị hiểu là dọn worker thật | Nhãn thao tác che phạm vi tác dụng | Ghi rõ chỉ tạo lại RAM, không registry/cache/storage native |

Bảng này không yêu cầu “sửa cho mọi nhánh thành thành công”. Có những nhánh đúng là phải dừng hành động. Một kết quả từ chối rõ ràng thường có ích hơn một cờ `ready=true` được suy ra từ thiếu thông tin.

## Bài thực hành

Mỗi bài độc lập, dùng `scopeLesson` và fixture mới. Không thêm URL thật, registration native, mạng, storage, dữ liệu cá nhân hoặc tác vụ tải lớn. Viết expected output trước rồi mới mở đáp án.

### Bài 1. Phân biệt ba mức quan sát

Dựng một bảng gồm `controlled`, `first`, `unobserved`. Mỗi hàng có `planCode`, `controller.state` và kết quả `prepare("dom")`. Kiểm rằng không có lệnh nào tự biến quan sát thiếu thành controller. Giải thích vì sao cả ba cùng CANDIDATE nhưng không được cùng một nhãn “sẵn sàng”.

<details>
<summary>Mở đáp án Bài 1</summary>

```javascript
function answerScope1(L = scopeLesson) {
  const rows = ["controlled", "first", "unobserved"].map(id => {
    const lab = L.make(id);
    const before = lab.inspect();
    return { id, plan: before.analysis.planCode,
      controller: before.analysis.controller.state, prepare: lab.prepare("dom").code };
  });
  const expected = [
    { id: "controlled", plan: "CANDIDATE", controller: "OBSERVED", prepare: "QUEUED" },
    { id: "first", plan: "CANDIDATE", controller: "NONE", prepare: "NO_OBSERVED_CONTROLLER" },
    { id: "unobserved", plan: "CANDIDATE", controller: "UNOBSERVED", prepare: "NO_OBSERVED_CONTROLLER" }
  ];
  if (JSON.stringify(rows) !== JSON.stringify(expected)) throw new Error("Observation matrix");
  return rows;
}
console.log(answerScope1());
```

Kế hoạch có ứng viên không cung cấp thông tin còn thiếu cho trang hiện tại. Hai nhánh từ chối có cùng hành động ở lab nhưng nguyên nhân quan sát khác nhau; cần giữ nguyên khi giải thích.

</details>

### Bài 2. Độ cụ thể trước khả năng sử dụng

Dựng bảng cho `nested`, `no-active`, `lookalike-path`, `different-origin`. Kiểm ID selected và activeVersion nếu có. Vì sao không lọc bỏ đăng ký chưa active trước khi chọn scope?

<details>
<summary>Mở đáp án Bài 2</summary>

```javascript
function answerScope2(L = scopeLesson) {
  const rows = ["nested", "no-active", "lookalike-path", "different-origin"].map(id => {
    const value = L.describe(id);
    return [id, value.selected ? value.selected.id : null,
      value.selected ? value.selected.activeVersion : null, value.planCode];
  });
  const expected = [
    ["nested", "lab", 2, "CANDIDATE"],
    ["no-active", "lab", null, "NO_ACTIVE"],
    ["lookalike-path", "root", 1, "CANDIDATE"],
    ["different-origin", null, null, "NO_MATCH"]
  ];
  if (JSON.stringify(rows) !== JSON.stringify(expected)) throw new Error("Scope matrix");
  return rows;
}
console.log(answerScope2());
```

Lọc active trước sẽ làm hàng no-active chọn một scope rộng hơn và che mất trạng thái cần báo. Bảng chỉ áp dụng URL giản lược và tập đăng ký của lab; nó không chứng minh engine đã chạy matching.

</details>

### Bài 3. Tính xong không có nghĩa được vẽ

Tạo hai yêu cầu trong cùng view, DOM trước Sự kiện sau. Giao lần lượt và trả kết quả gồm hai mã, handled và applied. Kiểm rằng kết quả cuối thuộc chủ đề mới. Sau đó giải thích tại sao không nên chỉ kiểm `handled===2`.

<details>
<summary>Mở đáp án Bài 3</summary>

```javascript
function answerScope3(L = scopeLesson) {
  const lab = L.make("controlled");
  lab.prepare("dom"); lab.prepare("events");
  const first = lab.deliver().code;
  const afterFirst = lab.inspect();
  if (afterFirst.result !== null || afterFirst.applied !== 0) throw new Error("Old applied");
  const second = lab.deliver().code;
  const state = lab.inspect();
  if (first !== "OUTDATED_REQUEST" || second !== "APPLIED" ||
      state.handled !== 2 || state.applied !== 1 || state.result.topic !== "events") {
    throw new Error("Latest ownership");
  }
  return { first, second, handled: state.handled, applied: state.applied };
}
console.log(answerScope3());
```

Handled chỉ cho thấy hàm xử lý đã chạy, không chứng minh trang đã áp dụng đúng kết quả. Một bug có thể vẽ cả hai hoặc vẽ sai thứ tự mà vẫn có handled bằng2.

</details>

### Bài 4. Hai loại khởi tạo lại

So sánh thay view với restart runtime trên hai instance mới, mỗi instance đang có một vé. Kiểm mã khi giao vé cũ. Sau đó tạo vé mới để chứng minh cả hai instance vẫn dùng được. Không viết lời giải rằng một trong hai thao tác đã unregister.

<details>
<summary>Mở đáp án Bài 4</summary>

```javascript
function answerScope4(L = scopeLesson) {
  const viewLab = L.make("controlled");
  viewLab.prepare("dom"); viewLab.replaceView();
  const viewCode = viewLab.deliver().code;
  const runtimeLab = L.make("controlled");
  runtimeLab.prepare("dom"); runtimeLab.restartRuntime();
  const runtimeCode = runtimeLab.deliver().code;
  if (viewCode !== "STALE_VIEW" || runtimeCode !== "STALE_RUNTIME") throw new Error("Epochs");
  for (const lab of [viewLab, runtimeLab]) {
    if (lab.inspect().analysis.selected.id !== "course") throw new Error("Registration changed");
    lab.prepare("events");
    if (lab.deliver().code !== "APPLIED") throw new Error("Cannot resume fixture");
  }
  return { viewCode, runtimeCode };
}
console.log(answerScope4());
```

Hai epoch là hai chính sách của lab; chúng không phải field của API native. Trong cả hai trường hợp, việc mới có vé mới, còn đăng ký giả định không bị đụng tới.

</details>

### Bài 5. Kết thúc có phạm vi và không làm sống lại instance

Viết một helper tạo yêu cầu, dispose rồi thử prepare, deliver, replaceView, restartRuntime. Kiểm tất cả bị từ chối và queue/result đã sạch. Tạo một instance khác để chứng minh dispose không phải biến toàn cục “tắt mọi worker”.

<details>
<summary>Mở đáp án Bài 5</summary>

```javascript
function answerScope5(L = scopeLesson) {
  const old = L.make("controlled");
  old.prepare("dom"); old.dispose();
  const results = [old.prepare("dom"), old.deliver(), old.replaceView(), old.restartRuntime()];
  if (!results.every(value => value.ok === false && value.code === "DISPOSED")) {
    throw new Error("Disposed instance reused");
  }
  const state = old.inspect();
  if (state.pending !== 0 || state.result !== null || !state.disposed) throw new Error("Cleanup");
  if (old.dispose().code !== "ALREADY_DISPOSED") throw new Error("Dispose twice");
  const fresh = L.make("controlled");
  fresh.prepare("dom");
  if (fresh.deliver().code !== "APPLIED") throw new Error("Independent instance");
  return { oldPending: state.pending, freshApplied: fresh.inspect().applied };
}
console.log(answerScope5());
```

Helper chỉ quản lý object RAM mà nó sở hữu. Không có lệnh unregister hoặc clear nào cần thêm để làm bài này “đầy đủ” hơn; thêm chúng sẽ đổi phạm vi tác dụng của bài tập.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cờ secure context đúng vẫn chưa đủ để thông báo “Service Worker đã hoạt động cho trang này”?
2. Sự khác nhau giữa `UNOBSERVED` và `NONE` có ý nghĩa gì, dù cả hai cùng chặn prepare trong lab?
3. Scope cụ thể nhất chưa có active có được thay bằng scope rộng hơn chỉ để có một worker trong mô hình không?
4. Tại sao `workerReply` không nhận một element và vì sao count bằng2 vẫn chưa đủ để trang vẽ kết quả?
5. Sau restart runtime, handled về0 có chứng minh registration bị mất hay tiến độ học bị xóa không?
6. Bộ test Node của bài đã kiểm được gì và chưa kiểm được gì về Service Worker thật?

<details>
<summary>Mở đáp án và giải thích Câu 1–6</summary>

1. Secure context là một điều kiện môi trường. Hỗ trợ, chính sách, script, tiến trình cài đặt/kích hoạt và quan hệ controller của client là các dữ kiện khác. Lab chỉ mô hình một phần kế hoạch, không đăng ký thật.
2. UNOBSERVED nghĩa là chưa có thông tin được cung cấp; NONE nghĩa là có snapshot null. Giữ chúng riêng để không biến thiếu khả năng quan sát thành kết luận rằng quan hệ không tồn tại.
3. Không trong hợp đồng bài này. Chọn registration phù hợp trước, rồi xem active; no-active phải giữ selected lab/null và báo NO_ACTIVE. Đổi thứ tự sẽ che vấn đề thay vì giải thích nó.
4. DOM thuộc trang; worker-side logic ở đây chỉ tính DTO. Count đúng chưa kiểm viewEpoch, request mới nhất và quyền công bố. Kết quả đúng nhưng cũ vẫn phải bị bỏ.
5. Không. Handled là RAM của runtime mô phỏng, registration nằm ở snapshot khác và không có dữ liệu tiến độ thật. Bài không thao tác bất kỳ kho nào để kết luận xóa hay khôi phục dữ liệu.
6. Test kiểm các nhánh và bất biến của core, copy/snapshot, queue, stale result và cleanup trong mô hình. Nó không kiểm secure context native, đăng ký, scope matching engine, lifecycle, message delivery, thread, offline, cache hay giao diện/keyboard/AT thực.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi thông báo nói rõ đang mô tả điều kiện, registration, controller hay runtime.
- [ ] Không dùng kiểm tiền tố HTTPS thay cho trạng thái secure context được quan sát đúng nơi.
- [ ] Tách không hỗ trợ API, bị chặn theo policy và không có thông tin controller.
- [ ] Có lý do cho scope hẹp; không lấy scope làm cơ chế phân quyền dữ liệu.
- [ ] Bộ chọn của lab xét scope trước active; không tự lùi về scope rộng để che NO_ACTIVE.
- [ ] Ghi rõ giới hạn URL và việc không mô hình storage key/partition hoặc matching đầy đủ.
- [ ] Worker-side function chỉ nhận/trả dữ liệu nhỏ, không nhận DOM hoặc callback view.
- [ ] Trang kiểm quyền của view/request trước khi công bố; có test kết quả cũ.
- [ ] RAM runtime không được gọi là trạng thái bền vững hoặc bản sao lưu.
- [ ] Reset/dispose chỉ tác động instance được sở hữu; không thêm lệnh native ngoài phạm vi.
- [ ] Phân biệt test Node/DOM shim và đối chiếu tài liệu với kiểm thử trình duyệt thực.
- [ ] Không đổi nhãn CANDIDATE/APPLIED thành registered, controlled hoặc offline-ready.

## 8. Tổng kết và ranh giới bằng chứng

Service Worker hữu ích khi ứng dụng cần một nơi xử lý sự kiện tách khỏi vòng đời giao diện cụ thể. Để dùng đúng, trước tiên phải biết đoạn mã đang ở đâu, scope mô tả điều gì và bằng chứng nào chứng minh client hiện tại được điều khiển. Một thuật ngữ “worker sẵn sàng” gộp quá nhiều trách nhiệm sẽ làm lỗi khó chẩn đoán hơn.

Core của bài chọn cách giữ từng điều kiện thành dữ kiện riêng, truyền yêu cầu nhỏ và để trang quyết định hiển thị. Các nhánh bị chặn, kết quả cũ và runtime khởi tạo lại không phải ngoại lệ cần giấu; chúng là các đầu ra bình thường của hợp đồng.

Toàn bộ thí nghiệm chỉ dùng RAM và URL parser. **Không có đăng ký Service Worker, worker thread, interception, HTTP, cache/storage, thông điệp native hay dữ liệu người dùng được truy cập.** Khi mô hình chạy trên Node, nó không trở thành phép đo trình duyệt. Native secure context, scope matching, lifecycle, control transition, message delivery, dừng/khởi động lại runtime, offline, render, keyboard và công nghệ hỗ trợ đều cần bộ kiểm riêng nếu triển khai về sau.

## Tài liệu tham khảo

Các nguồn sơ cấp được đối chiếu ngày **17-12-2026**. Service Workers Nightly là bản Editor’s Draft, còn HTML là Living Standard; không xem chi tiết một bản thảo như bảng bảo đảm hỗ trợ của mọi trình duyệt. Diễn giải, fixture và code trong bài là thiết kế học tập riêng; không sao chép thuật toán engine.

1. [W3C Service Workers: model, worker và lifetime](https://w3c.github.io/ServiceWorker/#service-worker-concept), dùng để tách worker, registration, client và lần thực thi.
2. [W3C Service Workers: ServiceWorkerContainer và controller](https://w3c.github.io/ServiceWorker/#serviceworkercontainer), dùng để đối chiếu ý nghĩa quan hệ controller riêng của client.
3. [W3C Service Workers: registration matching](https://w3c.github.io/ServiceWorker/#scope-match-algorithm), nguồn kiểm thứ tự chọn scope; demo chỉ mô hình tập URL giản lược, không thay thuật toán này.
4. [W3C Service Workers: ServiceWorkerGlobalScope](https://w3c.github.io/ServiceWorker/#serviceworkerglobalscope), nguồn cho việc phân biệt worker global với Window/Document.
5. [W3C Secure Contexts](https://w3c.github.io/webappsec-secure-contexts/), dùng để phân biệt URL đáng tin cậy, ngữ cảnh nhúng và trạng thái secure context.
6. [WHATWG HTML: WorkerGlobalScope](https://html.spec.whatwg.org/multipage/workers.html#the-workerglobalscope-common-interface), nguồn về ngữ cảnh global của worker; không suy vòng đời Service Worker từ ví dụ Dedicated Worker.
7. [WHATWG URL: origin](https://url.spec.whatwg.org/#concept-url-origin), dùng cho khái niệm origin; các địa chỉ `.invalid` trong bài chỉ được parse, không được truy cập.
8. [WHATWG HTML: structured data](https://html.spec.whatwg.org/multipage/structured-data.html), dùng để phân biệt cơ chế dữ liệu của nền tảng với JSON copy có hợp đồng hẹp trong lab.
