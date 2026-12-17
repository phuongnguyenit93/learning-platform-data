# Ánh xạ lỗi API vào từng trường và lỗi chung của biểu mẫu

> **Trọng tâm bài học:** Chuyển phản hồi API thành lỗi cạnh đúng trường hoặc lỗi chung, đồng thời giữ nguyên dữ liệu để người dùng sửa được vấn đề. **Nguyên tắc cốt lõi:** Chỉ áp dụng phản hồi còn thuộc tác vụ và phiên bản dữ liệu hiện tại, qua hợp đồng được kiểm tra cùng bảng ánh xạ cho phép, rồi hiển thị bằng văn bản.

## Mục tiêu học tập

- Phân loại được lỗi ràng buộc HTML, lỗi trường, lỗi chung, lỗi giao thức và trường hợp chưa nhận được phản hồi.
- Thiết kế bảng ánh xạ khóa API sang trường nội bộ, giới hạn mã nhận diện và gộp thông điệp trùng.
- Triển khai vòng đời xóa lỗi API mà không xóa ràng buộc HTML hoặc lỗi tùy chỉnh do bộ khác sở hữu.
- Kiểm chứng phản hồi cũ không được thay lỗi, thông báo hay nút đang thuộc lần gửi mới.
- Kết nối lỗi cạnh trường, tóm tắt và trạng thái để có đường đọc và sửa lỗi bằng bàn phím.
- Tách và kiểm thử adapter bằng fixture ngoại tuyến, phân biệt kết quả mô phỏng với xác nhận nghiệp vụ thật.

Một phản hồi thất bại không đồng nghĩa với “mọi ô nhập đều sai”. Người dùng cần biết lỗi thuộc ô nào, việc gì không thể giải quyết bằng sửa một ô, và kết quả đó còn áp dụng cho dữ liệu hiện tại hay không. Bài này xây dựng bộ chuyển đổi từ lỗi API sang giao diện biểu mẫu JavaScript chạy trong trình duyệt, có quản lý thời điểm phản hồi và trạng thái xác thực.

Ví dụ là biểu mẫu đăng ký **kế hoạch đọc giả định**. Toàn bộ phản hồi được tạo trong bộ nhớ, không gọi mạng, không đọc tài khoản và không lưu dữ liệu. Đây là bài về DOM, sự kiện, biểu mẫu và hợp đồng lỗi, không phải triển khai một dịch vụ thật.

## 1. Ba câu hỏi trước khi hiển thị lỗi

Khi nhận một kết quả, xét lần lượt:

1. **Kết quả thuộc lần gửi nào?** Không gắn lỗi của dữ liệu cũ vào dữ liệu người dùng vừa sửa.
2. **Kết quả có đúng hợp đồng không?** JSON hợp lệ vẫn có thể thiếu trường hoặc sai kiểu.
3. **Lỗi có địa chỉ và hướng sửa rõ ràng không?** Có thì gắn vào trường đã biết; không thì dùng thông báo chung.

Sơ đồ xử lý và các điểm chặn:

```mermaid
flowchart TD
    A["Gửi biểu mẫu và xóa lỗi API cũ"] --> B{"Ràng buộc HTML đạt?"}
    B -->|Không| C["Báo ràng buộc cục bộ và dừng"]
    B -->|Có| D["Chụp dữ liệu, phiên bản và tác vụ"]
    D --> E["Nhận phản hồi mô phỏng"]
    E --> F{"Tác vụ còn quyền cập nhật?"}
    F -->|Không| G["Bỏ kết quả, không đổi UI của tác vụ mới"]
    F -->|Có| H{"Hợp đồng phản hồi hợp lệ?"}
    H -->|Không| I["Tạo lỗi giao thức chung"]
    H -->|Có| J["Phân loại thành công, lỗi trường hoặc lỗi chung"]
    I --> K["Hiển thị văn bản và đường sửa lỗi"]
    J --> K
    L["Người dùng sửa dữ liệu hoặc dừng chờ"] --> M["Thu hồi quyền tác vụ, xóa nhóm lỗi API"]
    M --> G
```

Chia nhỏ như vậy giúp thay API mà không viết lại giao diện, và kiểm thử bộ ánh xạ mà không cần máy chủ.

### Phân biệt các lớp thất bại

| Lớp | Ví dụ | Phản hồi giao diện phù hợp |
|---|---|---|
| Ràng buộc cục bộ | Bỏ trống mã; số ngày ngoài giới hạn HTML | Hướng dẫn sửa trường, chưa bắt đầu tác vụ |
| Lỗi nghiệp vụ có địa chỉ | Mã kế hoạch không còn khả dụng | Thông báo cạnh đúng trường |
| Lỗi nghiệp vụ toàn biểu mẫu | Kế hoạch đã thay đổi; tổ hợp lựa chọn không còn được hỗ trợ | Lỗi chung, giữ dữ liệu đã nhập |
| Lỗi giao thức | `issues` là chuỗi thay vì mảng | Thông báo không đọc được kết quả; không đánh dấu tùy tiện trường |
| Lỗi dịch vụ | Phản hồi 503 mô phỏng | Thông báo chung, không đổ lỗi cho dữ liệu |
| Không nhận được phản hồi | Tác vụ mô phỏng bị từ chối | Nói chưa nhận được kết quả; không khẳng định đã hay chưa xử lý |
| Tác vụ bị hủy hoặc hết hiệu lực | Người dùng sửa dữ liệu khi đang chờ | Bỏ kết quả cũ, không trình bày như lỗi nhập liệu |

Trong tích hợp HTTP thật, `Response.ok` chỉ phản ánh mã trạng thái trong khoảng 200–299. Nó không thay thế việc kiểm tra nội dung theo hợp đồng nghiệp vụ. Xem [tài liệu Response.ok](https://developer.mozilla.org/en-US/docs/Web/API/Response/ok). Ngược lại, không lấy mọi phản hồi 4xx làm lỗi của một trường. Cần biết loại lỗi mà API đã quy định.

## 2. Thiết kế hợp đồng lỗi trước, ánh xạ sau

Bài dùng hợp đồng **riêng của ví dụ**, không phải một định dạng lỗi phổ quát:

```json
{
  "kind": "validation",
  "issues": [
    { "field": "plan_code", "code": "CODE_UNAVAILABLE" },
    { "field": "duration_days", "code": "DURATION_UNSUPPORTED" },
    { "field": null, "code": "PLAN_COMBINATION" }
  ]
}
```

Quy ước:

- `field` là khóa dữ liệu của hợp đồng, không phải CSS selector, ID DOM hay nhãn dịch.
- `field: null` chỉ vấn đề của toàn biểu mẫu.
- `code` là mã ổn định để phía trình duyệt chọn thông điệp tiếng Việt đã duyệt.
- Danh sách hợp lệ có từ 1 đến 20 mục. Mỗi mục phải đúng kiểu.
- Mã hoặc trường chưa được hỗ trợ chuyển thành thông báo chung an toàn.
- Văn bản chẩn đoán, nếu API có gửi thêm, không tự động trở thành nội dung giao diện.

Ánh xạ của ứng dụng:

| Khóa trong hợp đồng | Điều khiển phía trình duyệt | Mã được nhận | Cách hiển thị |
|---|---|---|---|
| `plan_code` | `#plan-code` | `CODE_UNAVAILABLE` | Cạnh trường mã |
| `duration_days` | `#duration-days` | `DURATION_UNSUPPORTED` | Cạnh trường số ngày |
| `null` | Không có | `PLAN_COMBINATION` | Trong tóm tắt chung |
| Bất kỳ khóa hoặc mã khác | Không tự tìm DOM | Không diễn giải | Một thông báo dự phòng |

Không suy vị trí lỗi bằng cách tìm từ “mã” trong một câu thông báo. Khi dịch ngôn ngữ hoặc sửa câu chữ, cách suy đoán đó sẽ hỏng.

### Nếu API dùng Problem Details

[RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) quy định Problem Details, gồm các thành viên như `type`, `title`, `status`, `detail` và khả năng mở rộng. Một mảng lỗi theo trường phải có hợp đồng mở rộng cụ thể. Mảng `errors` trong ví dụ của RFC không có nghĩa mọi API đều cung cấp cấu trúc đó. Không phân tích câu chữ trong `detail` để suy mã hoặc trường; nên dùng dữ liệu có cấu trúc. Thành viên `status` trong nội dung cũng không thay thế trạng thái HTTP thực tế.

Trong dự án, viết adapter cho đúng phiên bản hợp đồng. Đừng để renderer phải biết đồng thời nhiều kiểu lỗi của nhiều dịch vụ.

## 3. Mô hình lỗi nội bộ nhỏ và có giới hạn

Sau bước giải mã, giao diện chỉ nhận một trong hai dạng:

```text
{ kind: "success" }

hoặc

{
  kind: "errors",
  fields: Map<tên trường phía giao diện, danh sách thông điệp>,
  general: danh sách thông điệp chung
}
```

`Map` chứa các khóa do ứng dụng công nhận. Nó không phải bản sao nguyên xi của đối tượng API.

Những nguyên tắc quan trọng:

- Chỉ gắn lỗi vào trường có trong danh sách cho phép.
- Không ghép khóa nhận được thành selector để tìm phần tử.
- Giữ thứ tự trường theo biểu mẫu, không phụ thuộc thứ tự API trả về.
- Gộp thông điệp trùng lặp, tránh một lỗi được đọc đi đọc lại.
- Nếu một mục sai cấu trúc, ví dụ này loại toàn bộ phản hồi xác thực và dùng thông báo chung. Đây là chính sách đơn giản, nhất quán, không áp dụng nửa kết quả.
- Nếu cấu trúc đúng nhưng mã chưa biết, vẫn giữ được các lỗi đã hiểu và thêm một thông báo chung cho phần chưa hiểu.
- Không gửi các giá trị vừa nhập vào nhật ký khi chỉ cần đếm mã lỗi hoặc đo loại lỗi.

Thông điệp cần nói **vấn đề và cách xử lý**. “Không hợp lệ” quá mơ hồ. “Mã này không còn khả dụng. Hãy chọn mã khác” hữu ích hơn. Không hứa “thử lại chắc chắn thành công” khi lỗi thuộc dịch vụ.

## 4. Vòng đời lỗi quan trọng ngang nội dung lỗi

### 4.1 Lỗi tùy chỉnh không tự biến mất

`setCustomValidity(message)` với chuỗi khác rỗng tạo lỗi tùy chỉnh; truyền chuỗi rỗng xóa lỗi đó. Xóa lỗi tùy chỉnh không xóa `required`, `min` hoặc các ràng buộc gốc. Xem [HTML Standard về Constraint Validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api).

Một lỗi phổ biến:

```javascript
// Đã gắn lỗi API nhưng không có đường xóa.
input.setCustomValidity("Mã này không còn khả dụng.");
// Những lần kiểm tra sau tiếp tục thất bại dù người dùng đã đổi mã.
```

Bài này dùng hai thời điểm xóa:

1. Khi dữ liệu liên quan thay đổi: hủy hiệu lực toàn bộ nhóm lỗi API.
2. Trước một lần thử mới: xóa lỗi API cũ rồi mới gọi `reportValidity()`.

Phạm vi sở hữu phải rõ ràng: trong ví dụ, bộ điều khiển này là nơi **duy nhất** ghi `setCustomValidity` cho hai ô nhập. Nếu nhiều bộ xác thực cùng dùng thuộc tính đó, cần mô hình hợp nhất lỗi theo nguồn; không để bộ này xóa lỗi tùy chỉnh của bộ khác.

### 4.2 Một lỗi thuộc một ảnh chụp dữ liệu

Giả sử gửi A, sau đó sửa số ngày rồi gửi B. Phản hồi A không được phép:

- Gắn lỗi lên dữ liệu B.
- Xóa lỗi vừa nhận của B.
- Tắt trạng thái đang chờ của B trong khối `finally`.
- Tuyên bố thành công cho dữ liệu hiện tại.

Vì vậy, mỗi lần gửi giữ một đối tượng tác vụ riêng, số phiên bản dữ liệu và dấu vết giá trị đã chụp. Bộ điều khiển so cả ba trước khi cập nhật DOM.

`AbortController` hữu ích để yêu cầu dừng công việc, nhưng logic đúng không được chỉ dựa vào việc hủy luôn thành công. Một phản hồi có thể đã hoàn tất hoặc một tác vụ tùy biến có thể không hợp tác với tín hiệu hủy. [DOM Standard](https://dom.spec.whatwg.org/#aborting-ongoing-activities) mô tả cơ chế tín hiệu hủy; kiểm tra quyền cập nhật giao diện vẫn là trách nhiệm của ứng dụng.

### 4.3 Tại sao xóa cả nhóm lỗi khi sửa một trường?

Một lỗi của mã có thể phụ thuộc số ngày. Không biết đồ thị phụ thuộc của quy tắc máy chủ thì xóa riêng lỗi của ô đang sửa dễ giữ lại kết luận đã lỗi thời.

Ví dụ chọn chính sách bảo thủ: sửa một trong hai trường làm mất hiệu lực toàn bộ kết quả API hiện tại. Điều này **không** có nghĩa dữ liệu mới đã đúng. Người dùng phải kiểm tra lại. Với biểu mẫu lớn, có thể xóa theo nhóm phụ thuộc đã được mô tả rõ.

## 5. Ví dụ HTML hoàn chỉnh, chạy ngoại tuyến

### Kịch bản đầu-cuối và tiêu chí chấp nhận

**Đầu vào cố định:** mã `DEMO01`, số ngày `21`, kịch bản `fields`. Hai giá trị đạt ràng buộc HTML; fixture 422 trả lỗi cho `plan_code`, `duration_days` và lặp lại lỗi mã. **Sản phẩm đầu ra:** tệp HTML hoàn chỉnh bên dưới giữ hai giá trị, hiển thị hai câu cạnh hai trường và hai nút trong tóm tắt, không tạo yêu cầu mạng. `21` không tự quyết định kết quả fixture; chọn kịch bản mới là thay dữ kiện mô phỏng.

| Given — trạng thái ban đầu | When — hành động/kết quả | Then — đầu ra phải quan sát được |
|---|---|---|
| `DEMO01`, `21`, chưa có lỗi | Gửi với `fields` | Hai trường có lỗi API; lỗi mã trùng chỉ xuất hiện một lần; tóm tắt có hai mục |
| Hai lỗi API đang hiện | Đổi số ngày thành `14` | Xóa cả nhóm lỗi API và yêu cầu kiểm tra lại; không báo thành công |
| Giá trị đạt HTML, không còn lỗi API | Gửi với `general` | Một lỗi chung; không ô nào nhận `aria-invalid="true"` từ API |
| Giá trị đạt HTML | Gửi với `malformed` hoặc `unknown` | Cả hai không tạo trường mới; lần lượt báo lỗi giao thức hoặc câu dự phòng |
| A còn chờ và cố ý bỏ qua hủy | Đổi kịch bản, gửi B trước khi A hoàn tất | A không cập nhật thông báo, lỗi hay nút của B; chỉ B được áp dụng |
| Một trường bắt buộc đang trống | Bấm gửi dù đã xóa lỗi API | Ràng buộc HTML vẫn chặn trước khi tạo tác vụ mô phỏng |

Nhánh biên không được đánh đồng: cấu trúc sai bị loại toàn bộ; mã mới có cấu trúc đúng dùng câu dự phòng; phản hồi đúng nhưng hết quyền thì không hiển thị gì từ phản hồi đó. Phần “Các lựa chọn cố ý” sau mã giải thích các quyết định thiết kế tạo ra những đầu ra này.

Lưu đoạn sau thành một tệp HTML tự chọn trên máy học, rồi mở bằng trình duyệt hiện đại. Tệp không tải thư viện, không dùng `fetch`, không ghi bộ nhớ cục bộ. Các kịch bản cố ý trả kết quả cố định, độc lập với dữ liệu nhập; chúng là **fixture giao diện**, không giả làm bộ kiểm tra nghiệp vụ thật.

`novalidate` cho phép trình xử lý `submit` chạy trước khi kiểm tra tương tác; mã sẽ xóa lỗi API cũ và tự gọi `reportValidity()`. `method="dialog"` không gửi dữ liệu qua mạng; ví dụ không đặt biểu mẫu trong hộp thoại và luôn chặn sự kiện gửi bằng JavaScript. Đây là phòng thực hành, không phải hành vi fallback của biểu mẫu sản xuất.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử ánh xạ lỗi biểu mẫu</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 46rem;
      margin: 2rem auto; padding: 0 1rem; color: #17212b; }
    label { display: block; font-weight: 600; margin-top: 1rem; }
    input:not([type="checkbox"]), select { font: inherit; padding: .4rem;
      max-width: 100%; box-sizing: border-box; }
    input[aria-invalid="true"] { border: 2px solid #a01818; }
    .hint { color: #425466; margin: .25rem 0; }
    .error { color: #a01818; margin: .25rem 0; }
    .summary { border: 2px solid #a01818; padding: 0 1rem 1rem; }
    button { font: inherit; margin: .5rem .5rem .5rem 0; }
    :focus-visible { outline: 3px solid #174dba; outline-offset: 3px; }
    [hidden] { display: none !important; }
  </style>
</head>
<body>
  <h1>Kế hoạch đọc giả định</h1>
  <p>Mọi kết quả dưới đây chỉ là mô phỏng trong bộ nhớ.</p>

  <section aria-labelledby="simulation-title">
    <h2 id="simulation-title">Điều khiển mô phỏng</h2>
    <label for="scenario">Kết quả của lần kiểm tra tiếp theo</label>
    <select id="scenario">
      <option value="fields">Hai trường bị từ chối, có mục trùng</option>
      <option value="mixed">Một lỗi trường và một lỗi chung</option>
      <option value="general">Xung đột toàn biểu mẫu</option>
      <option value="unknown">Trường và mã chưa được hỗ trợ</option>
      <option value="malformed">Cấu trúc phản hồi sai</option>
      <option value="service">Dịch vụ tạm thời không sẵn sàng</option>
      <option value="transport">Không nhận được phản hồi</option>
      <option value="success">Thành công mô phỏng</option>
    </select>
    <label>
      <input id="ignore-abort" type="checkbox">
      Mô phỏng tác vụ không hợp tác với tín hiệu hủy
    </label>
    <p class="hint">Tùy chọn cuối giúp quan sát việc bỏ qua kết quả cũ.</p>
  </section>

  <form id="reading-form" method="dialog" novalidate>
    <label for="plan-code">Mã kế hoạch</label>
    <input id="plan-code" name="planCode" required
      pattern="[A-Z][A-Z0-9]{2,11}" value="DEMO01"
      aria-describedby="plan-code-hint">
    <p id="plan-code-hint" class="hint">
      Từ 3 đến 12 ký tự, bắt đầu bằng chữ A–Z, còn lại là chữ A–Z hoặc số.
    </p>
    <p id="plan-code-error" class="error" hidden></p>

    <label for="duration-days">Số ngày</label>
    <input id="duration-days" name="durationDays" type="number"
      required min="3" max="90" step="1" value="21"
      aria-describedby="duration-days-hint">
    <p id="duration-days-hint" class="hint">
      Số nguyên từ 3 đến 90. Quy tắc nghiệp vụ có thể hẹp hơn giới hạn này.
    </p>
    <p id="duration-days-error" class="error" hidden></p>

    <button id="send" type="submit">Kiểm tra mô phỏng</button>
    <button id="cancel" type="button" disabled>Dừng chờ</button>
  </form>

  <p id="status" role="status" aria-atomic="true"></p>
  <button id="go-errors" type="button" hidden>Đến tóm tắt lỗi</button>
  <section id="summary" class="summary" hidden
    aria-labelledby="summary-title">
    <h2 id="summary-title" tabindex="-1"></h2>
    <ul id="error-list"></ul>
  </section>

  <script>
  (() => {
    "use strict";

    // Chỉ ID tĩnh do chương trình sở hữu được dùng để lấy DOM.
    const byId = (id) => document.getElementById(id);
    const form = byId("reading-form");
    const scenario = byId("scenario");
    const ignoreAbort = byId("ignore-abort");
    const send = byId("send");
    const cancel = byId("cancel");
    const status = byId("status");
    const summary = byId("summary");
    const summaryTitle = byId("summary-title");
    const errorList = byId("error-list");
    const goErrors = byId("go-errors");

    const fields = new Map([
      ["planCode", {
        input: byId("plan-code"),
        error: byId("plan-code-error"),
        hintId: "plan-code-hint",
        label: "Mã kế hoạch"
      }],
      ["durationDays", {
        input: byId("duration-days"),
        error: byId("duration-days-error"),
        hintId: "duration-days-hint",
        label: "Số ngày"
      }]
    ]);

    // Bảng cho phép: khóa API không được chuyển thẳng thành selector.
    const apiRules = new Map([
      ["plan_code", {
        localKey: "planCode",
        messages: new Map([
          ["CODE_UNAVAILABLE",
            "Mã này không còn khả dụng. Hãy chọn mã khác."]
        ])
      }],
      ["duration_days", {
        localKey: "durationDays",
        messages: new Map([
          ["DURATION_UNSUPPORTED",
            "Thời lượng này chưa được hỗ trợ. Chọn 7, 14 hoặc 28 ngày."]
        ])
      }]
    ]);
    const formMessages = new Map([
      ["PLAN_COMBINATION",
        "Tổ hợp lựa chọn này chưa được hỗ trợ. Hãy xem lại cả mã và số ngày."]
    ]);
    const fallback = "Có vấn đề chưa thể gắn với một trường. Hãy kiểm tra lại biểu mẫu.";
    const protocolMessage = "Không đọc được kết quả theo định dạng đã thống nhất. Hãy thử lại sau.";

    const isRecord = (value) =>
      value !== null && typeof value === "object" && !Array.isArray(value);

    const emptyErrors = () => ({
      kind: "errors", fields: new Map(), general: []
    });
    const generalError = (message) => ({
      kind: "errors", fields: new Map(), general: [message]
    });
    function addUnique(list, text) {
      if (!list.includes(text)) list.push(text);
    }

    // Thuần dữ liệu: không đọc/ghi DOM, không thay đổi packet.
    function decode(packet) {
      if (!isRecord(packet) || !Number.isInteger(packet.status) ||
          packet.status < 100 || packet.status > 599) {
        return generalError(protocolMessage);
      }
      const body = packet.body;

      if (packet.status >= 200 && packet.status <= 299) {
        return isRecord(body) && body.kind === "success"
          ? { kind: "success" }
          : generalError(protocolMessage);
      }
      if (packet.status >= 500) {
        return generalError("Dịch vụ mô phỏng tạm thời không sẵn sàng. Dữ liệu vẫn được giữ.");
      }
      if (packet.status === 409) {
        return isRecord(body) && body.kind === "conflict" &&
          body.code === "PLAN_CHANGED"
          ? generalError("Kế hoạch đã thay đổi. Hãy xem lại lựa chọn trước khi thử lại.")
          : generalError(protocolMessage);
      }
      if (packet.status !== 422 || !isRecord(body) ||
          body.kind !== "validation" || !Array.isArray(body.issues) ||
          body.issues.length < 1 || body.issues.length > 20) {
        return generalError(protocolMessage);
      }
      // Kiểm tra toàn bộ cấu trúc trước, không áp dụng nửa phản hồi.
      const wellFormed = body.issues.every((issue) =>
        isRecord(issue) &&
        (issue.field === null ||
          (typeof issue.field === "string" &&
            issue.field.length > 0 && issue.field.length <= 64)) &&
        typeof issue.code === "string" &&
        issue.code.length > 0 && issue.code.length <= 64
      );
      if (!wellFormed) return generalError(protocolMessage);

      const result = emptyErrors();
      for (const issue of body.issues) {
        if (issue.field === null) {
          addUnique(result.general, formMessages.get(issue.code) || fallback);
          continue;
        }
        const rule = apiRules.get(issue.field);
        const message = rule && rule.messages.get(issue.code);
        if (!rule || !message || !fields.has(rule.localKey)) {
          addUnique(result.general, fallback);
          continue;
        }
        if (!result.fields.has(rule.localKey)) {
          result.fields.set(rule.localKey, []);
        }
        addUnique(result.fields.get(rule.localKey), message);
      }
      return result;
    }

    // Fixture cố định; status là dữ kiện mô phỏng, không phải Response HTTP.
    function makeFixture(mode) {
      switch (mode) {
        case "fields":
          return { status: 422, body: { kind: "validation", issues: [
            { field: "plan_code", code: "CODE_UNAVAILABLE" },
            { field: "duration_days", code: "DURATION_UNSUPPORTED" },
            { field: "plan_code", code: "CODE_UNAVAILABLE" }
          ] } };
        case "mixed":
          return { status: 422, body: { kind: "validation", issues: [
            { field: "plan_code", code: "CODE_UNAVAILABLE" },
            { field: null, code: "PLAN_COMBINATION" }
          ] } };
        case "general":
          return { status: 409, body: {
            kind: "conflict", code: "PLAN_CHANGED"
          } };
        case "unknown":
          return { status: 422, body: { kind: "validation", issues: [
            { field: "retired_option", code: "RULE_RETIRED" },
            { field: "plan_code", code: "RULE_FUTURE" }
          ] } };
        case "malformed":
          return { status: 422, body: {
            kind: "validation", issues: "không phải mảng"
          } };
        case "service":
          return { status: 503, body: null };
        case "success":
          return { status: 201, body: { kind: "success" } };
        default:
          return { status: 400, body: null };
      }
    }

    function simulate(mode, signal, ignoreCancellation) {
      return new Promise((resolve, reject) => {
        let timer;
        const cleanup = () => signal.removeEventListener("abort", onAbort);
        const onAbort = () => {
          clearTimeout(timer);
          cleanup();
          reject(new DOMException("Đã hủy mô phỏng", "AbortError"));
        };
        if (!ignoreCancellation) {
          if (signal.aborted) {
            onAbort();
            return;
          }
          signal.addEventListener("abort", onAbort, { once: true });
        }
        timer = setTimeout(() => {
          cleanup();
          if (mode === "transport") {
            reject(new TypeError("Không nhận được phản hồi mô phỏng"));
          } else {
            resolve(makeFixture(mode));
          }
        }, 1200);
      });
    }

    let revision = 0;
    let activeJob = null;
    let hasOutcome = false;
    let disposed = false;
    const lifecycle = new AbortController();

    function snapshotKey() {
      return JSON.stringify([
        fields.get("planCode").input.value,
        fields.get("durationDays").input.value
      ]);
    }
    function setBusy(busy) {
      form.setAttribute("aria-busy", String(busy));
      send.disabled = busy;
      cancel.disabled = !busy;
      send.textContent = busy ? "Đang mô phỏng…" : "Kiểm tra mô phỏng";
    }
    function clearApiFeedback() {
      for (const field of fields.values()) {
        field.input.setCustomValidity("");
        field.input.removeAttribute("aria-invalid");
        field.input.setAttribute("aria-describedby", field.hintId);
        field.error.textContent = "";
        field.error.hidden = true;
      }
      errorList.replaceChildren();
      summary.hidden = true;
      goErrors.hidden = true;
      summaryTitle.textContent = "";
    }
    function cancelActive() {
      const previous = activeJob;
      activeJob = null; // Thu hồi quyền cập nhật trước khi phát tín hiệu hủy.
      if (previous) previous.controller.abort();
      setBusy(false);
    }
    function invalidate() {
      const hadRelevantResult = activeJob !== null || hasOutcome;
      revision += 1;
      cancelActive();
      clearApiFeedback();
      hasOutcome = false;
      status.textContent = hadRelevantResult
        ? "Dữ liệu hoặc kịch bản đã đổi. Kết quả cũ đã bỏ; hãy kiểm tra lại."
        : "";
    }
    function mayApply(job) {
      if (disposed || activeJob !== job) return false;
      if (job.revision !== revision || job.key !== snapshotKey()) {
        // Cũng bắt trường hợp script đổi value mà không phát input.
        clearApiFeedback();
        hasOutcome = false;
        status.textContent = "Dữ liệu đã đổi. Hãy kiểm tra lại.";
        return false;
      }
      return true;
    }

    function renderErrors(result) {
      clearApiFeedback();
      let count = 0;
      // Thứ tự DOM/registry, không theo thứ tự khóa từ API.
      for (const [key, field] of fields) {
        const messages = result.fields.get(key);
        if (!messages || messages.length === 0) continue;
        const text = messages.join(" ");
        field.error.textContent = text;
        field.error.hidden = false;
        field.input.setCustomValidity(text);
        field.input.setAttribute("aria-invalid", "true");
        field.input.setAttribute("aria-describedby",
          field.hintId + " " + field.error.id);

        const li = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = field.label + ": " + text;
        button.addEventListener("click", () => field.input.focus());
        li.append(button);
        errorList.append(li);
        count += 1;
      }
      for (const message of result.general) {
        const li = document.createElement("li");
        li.textContent = message;
        errorList.append(li);
        count += 1;
      }
      summaryTitle.textContent = "Có " + count + " mục cần xem";
      summary.hidden = false;
      goErrors.hidden = false;
      status.textContent = "Có " + count +
        " mục cần xem. Dùng nút Đến tóm tắt lỗi để đọc chi tiết.";
      // Không tự chuyển focus khi một phản hồi bất đồng bộ vừa tới.
    }

    async function handleSubmit(event) {
      event.preventDefault();
      if (disposed) return;
      cancelActive();
      clearApiFeedback();
      hasOutcome = false;
      status.textContent = "";

      // Xóa customError cũ trước, vẫn giữ required/min/max/pattern.
      if (!form.reportValidity()) {
        status.textContent = "Hãy sửa dữ liệu theo hướng dẫn của trình duyệt.";
        return;
      }
      const job = {
        revision,
        key: snapshotKey(),
        controller: new AbortController(),
        mode: scenario.value,
        ignoreCancellation: ignoreAbort.checked
      };
      activeJob = job;
      setBusy(true);
      status.textContent = "Đang chờ kết quả mô phỏng; bạn vẫn có thể sửa dữ liệu.";

      try {
        const packet = await simulate(
          job.mode, job.controller.signal, job.ignoreCancellation
        );
        if (!mayApply(job)) return;
        const result = decode(packet);
        hasOutcome = true;
        if (result.kind === "success") {
          status.textContent = "Thành công mô phỏng. Không có dữ liệu nào được gửi hay lưu.";
        } else {
          renderErrors(result);
        }
      } catch (error) {
        if (!mayApply(job)) return;
        if (error instanceof DOMException && error.name === "AbortError") {
          status.textContent = "Đã dừng chờ kết quả.";
        } else {
          hasOutcome = true;
          renderErrors(generalError(
            "Chưa nhận được kết quả mô phỏng. Dữ liệu vẫn còn để bạn kiểm tra và thử lại."
          ));
        }
      } finally {
        // A hoàn tất không được phép tắt trạng thái đang chờ của B.
        if (!disposed && activeJob === job) {
          activeJob = null;
          setBusy(false);
        }
      }
    }

    const listenerOptions = { signal: lifecycle.signal };
    form.addEventListener("submit", handleSubmit, listenerOptions);
    for (const field of fields.values()) {
      field.input.addEventListener("input", invalidate, listenerOptions);
    }
    scenario.addEventListener("change", invalidate, listenerOptions);
    ignoreAbort.addEventListener("change", invalidate, listenerOptions);
    cancel.addEventListener("click", () => {
      revision += 1;
      cancelActive();
      clearApiFeedback();
      hasOutcome = false;
      status.textContent = "Đã dừng chờ. Bạn có thể kiểm tra lại khi sẵn sàng.";
    }, listenerOptions);
    goErrors.addEventListener("click", () => {
      if (!summary.hidden) summaryTitle.focus();
    }, listenerOptions);

    function dispose() {
      if (disposed) return;
      disposed = true;
      const previous = activeJob;
      activeJob = null;
      if (previous) previous.controller.abort();
      lifecycle.abort();
    }
    window.addEventListener("pagehide", (event) => {
      // Nếu được giữ trong back-forward cache, trang còn có thể quay lại.
      if (!event.persisted) dispose();
    }, listenerOptions);
  })();
  </script>
</body>
</html>
```

### Các lựa chọn cố ý của ví dụ

**Không truyền dữ liệu vào fixture.** Bộ mô phỏng chỉ chọn kết quả theo kịch bản. Ảnh chụp hai giá trị vẫn được giữ để kiểm tra kết quả còn thuộc phiên bản giao diện hiện tại. Vì vậy “thành công” ở đây không chứng minh quy tắc nghiệp vụ của dữ liệu; nó chỉ kiểm tra nhánh giao diện thành công.

**Bộ chuyển đổi không cập nhật DOM.** `decode` tạo mô hình lỗi; `renderErrors` hiển thị. Registry được dùng để xác nhận khóa nội bộ nhưng bộ giải mã không đọc giá trị điều khiển. Có thể tách registry metadata khỏi phần tử DOM khi chuyển thành mô-đun kiểm thử độc lập.

**Lỗi chung không làm tất cả ô nhập thành invalid.** Khi phản hồi chỉ nói dịch vụ tạm ngừng, hai trường không nhận `setCustomValidity`. Tóm tắt vẫn có thông báo để người dùng biết điều gì xảy ra.

**Không dùng `innerHTML` cho thông báo.** Mọi câu đều đi qua `textContent` hoặc nút DOM được tạo rõ ràng. Không diễn giải dữ liệu phản hồi như HTML. Có thể đọc ngữ nghĩa API trong [DOM Standard về textContent](https://dom.spec.whatwg.org/#dom-node-textcontent).

**Không tự thử lại.** Nút kiểm tra là quyết định chủ động của người học. Với thao tác tạo dữ liệu thật, việc chưa nhận phản hồi không chứng minh máy chủ chưa xử lý. Chính sách gửi lại và tính chống tạo trùng phải được giải quyết trong hợp đồng hệ thống, không giấu trong renderer.

**Mỗi kết quả có quyền sở hữu UI.** `activeJob === job` bảo vệ cả nhánh thành công, lỗi và `finally`. So sánh ảnh chụp còn bắt được thay đổi giá trị bằng mã mà không có sự kiện `input`. Nếu ứng dụng thay đổi nhiều cấu hình quyết định kết quả, chúng cũng phải nằm trong phiên bản hoặc dấu vết tương đương.

**Tháo bộ điều khiển là một hành vi riêng.** `dispose` thu hồi quyền áp dụng kết quả, hủy tác vụ và gỡ các listener tĩnh bằng tín hiệu vòng đời. Khi dùng trong SPA hoặc Web Component, gọi nó ở vòng đời tháo component, không chỉ dựa vào `pagehide`. Trang được lưu trong back-forward cache không bị dispose vĩnh viễn trong ví dụ này.

## 6. Khả năng tiếp cận: lỗi phải tìm được, hiểu được và sửa được

Màu đỏ không đủ. Giao diện cần nhãn trường, câu mô tả, kết nối ngữ nghĩa và đường điều hướng.

Ví dụ duy trì:

- `label` trỏ đúng ô nhập.
- `aria-describedby` luôn giữ ID gợi ý, bổ sung ID lỗi khi lỗi API đang hiển thị.
- `aria-invalid="true"` chỉ gắn vào trường bị từ chối. Khi xóa lỗi API, bỏ thuộc tính để không tuyên bố sai rằng đã kiểm tra mọi ràng buộc.
- Tóm tắt có nút đưa focus đến từng điều khiển có lỗi.
- Thông báo trạng thái tồn tại từ đầu trong DOM, cập nhật bằng văn bản ngắn.
- Khi phản hồi đến, không giành focus khỏi nơi người dùng đang làm việc. Nút “Đến tóm tắt lỗi” là đường chuyển focus chủ động.
- Kiểm tra HTML diễn ra trực tiếp sau hành động gửi; trình duyệt có thể đưa focus đến trường không hợp lệ khi `reportValidity()` chạy.

[Hướng dẫn thông báo biểu mẫu của WAI](https://www.w3.org/WAI/tutorials/forms/notifications/) trình bày phản hồi tổng thể, thông báo cạnh trường và liên kết mô tả lỗi. [Giải thích WCAG 2.2 về Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) giúp phân biệt thông báo trạng thái với việc chuyển focus. Ví dụ chọn live region ngắn, không làm cả danh sách lỗi thành vùng thông báo dồn dập.

Không thể kết luận đạt khả năng tiếp cận chỉ vì đã có ARIA. Kiểm tra bằng bàn phím và trình đọc màn hình mục tiêu; cách thông báo thực tế còn phụ thuộc trình duyệt và công nghệ hỗ trợ. Tránh vừa `role="alert"` trên toàn tóm tắt, vừa thông báo dài ở live region, vừa tự focus cùng lúc mà chưa kiểm tra sự lặp lại.

## 7. Thực hành quan sát các chuyển trạng thái

### Thử lần đầu

1. Giữ mã `DEMO01` và số ngày `21`.
2. Chọn kịch bản hai trường bị từ chối, bấm kiểm tra.
3. Sau khoảng chờ mô phỏng, mỗi trường có đúng một câu lỗi; mục mã trùng không tạo thêm dòng.
4. Bấm “Đến tóm tắt lỗi”, rồi bấm mục “Số ngày”. Focus đến ô số ngày, giá trị vẫn giữ nguyên.
5. Đổi số ngày sang `14`. Cả hai lỗi API biến mất theo chính sách nhóm phụ thuộc; đây chưa phải xác nhận hợp lệ từ dịch vụ.
6. Chọn thành công mô phỏng rồi kiểm tra lại. Không có lỗi API cũ chặn lần mới.

### Thử điều kiện HTML

Xóa mã hoặc nhập số ngày ngoài khoảng 3–90 rồi bấm kiểm tra. Không có tác vụ mô phỏng bắt đầu; trình duyệt báo ràng buộc cục bộ. Sửa dữ liệu để tiếp tục.

Đừng dùng `form.submit()` để kiểm thử luồng gửi này: phương thức đó không đi qua trình xử lý `submit` như thao tác người dùng. Hãy dùng nút thật hoặc `requestSubmit()` khi cần kích hoạt luồng gửi bằng mã. Với `novalidate` trong ví dụ, bước kiểm tra chủ động trong handler vẫn quyết định có tiếp tục hay không.

### Thử phản hồi cũ và khối finally

1. Bật “tác vụ không hợp tác với tín hiệu hủy”.
2. Chọn kịch bản hai trường bị từ chối và bấm kiểm tra, gọi đó là A.
3. Khi A còn chờ, đổi kịch bản sang thành công. Việc đổi này hủy hiệu lực A và mở lại nút kiểm tra.
4. Bấm kiểm tra lần nữa, gọi đó là B.
5. Khi A hoàn tất, nó không được hiển thị lỗi và không được bật lại nút gửi đang thuộc B.
6. Chỉ B được hiển thị thành công mô phỏng.

Hủy là yêu cầu tiết kiệm công việc; kiểm tra quyền sở hữu mới quyết định kết quả nào được áp dụng.

### Ma trận tự kiểm tra

Các ca dưới đây độc lập; bắt đầu mỗi ca bằng dữ liệu hợp lệ theo HTML.

| Ca | Thao tác/kịch bản | Kết quả mong đợi |
|---|---|---|
| Một thông điệp trùng | Hai trường bị từ chối | Hai trường lỗi, hai mục tóm tắt; không nhân đôi mã |
| Lỗi trộn | Một lỗi trường và một lỗi chung | Chỉ trường mã invalid; tóm tắt có hai mục |
| Xung đột chung | Kịch bản 409 | Một lỗi chung; không trường nào bị gắn lỗi API |
| Khóa/mã mới | Kịch bản chưa được hỗ trợ | Một câu dự phòng; không tự tìm thêm điều khiển |
| Cấu trúc sai | `issues` không phải mảng | Lỗi giao thức chung; không vẽ một phần |
| Dịch vụ lỗi | Kịch bản 503 | Dữ liệu giữ nguyên, không đổ lỗi cho hai ô |
| Không nhận phản hồi | Kịch bản kết nối mô phỏng | Thông báo chung; nút kiểm tra mở lại |
| Hủy hợp tác | Bấm dừng khi chưa hoàn tất | Không xuất hiện lỗi “kết nối thất bại” |
| Hủy không hợp tác | Bật tùy chọn, bấm dừng, chờ | Không kết quả muộn nào thay thông báo dừng |
| Sửa khi chờ | Đổi một giá trị trước phản hồi | Bỏ kết quả cũ, yêu cầu kiểm tra lại |
| A hoàn tất sau khi B bắt đầu | Thực hiện trình tự A/B ở trên | A không đổi lỗi, trạng thái hoặc nút của B |
| Thử lại sau lỗi API | Nhận lỗi, chọn thành công, gửi lại | Không bị customError cũ giữ lại |
| Native còn sai | Xóa lỗi API nhưng để trường bắt buộc trống | `reportValidity()` vẫn chặn |
| Bàn phím | Tab đến tóm tắt, dùng Enter trên mục trường | Focus đến đúng ô; không mất dữ liệu |
| Thành công | Kịch bản thành công | Thông báo rõ là mô phỏng, không nhận là đã lưu thật |

Đây là tiêu chí kiểm thử để người học thực hiện, không phải tuyên bố mọi môi trường đã được kiểm thử.

## 8. Kiểm thử bộ chuyển đổi mà không phụ thuộc giao diện

`decode` không có hoạt động bất đồng bộ nên có thể kiểm tra riêng. Khi tách thành module, thay `fields.has` bằng tập tên trường nội bộ được truyền vào; không cần dựng cả trang chỉ để kiểm tra một mã lỗi.

Các tính chất nên kiểm tra bằng dữ liệu giả định:

1. Đầu vào thiếu `status` hoặc `status` không nguyên trả lỗi chung.
2. `issues: []` và danh sách dài quá giới hạn không được coi là thành công.
3. Một mục có `code` là số làm phản hồi xác thực sai hợp đồng.
4. Khóa cũ `retired_option` không tạo thêm trường lỗi.
5. Mã hợp lệ nhưng đặt dưới sai trường không được “mượn” thông điệp của trường khác.
6. Hai mục giống hệt nhau chỉ tạo một câu.
7. Một lỗi có địa chỉ đã hiểu và một mã mới tạo kết quả trộn, không che mất lỗi đã hiểu.
8. Nhánh thành công phải đúng hợp đồng thân phản hồi mà ví dụ yêu cầu.

Trong bài này, phản hồi 204 không có thân sẽ không khớp hợp đồng thành công có `kind: "success"`. Nếu API thật quy định 204 là thành công không thân, sửa adapter cho đúng hợp đồng đó, không cố đọc JSON rỗng rồi báo lỗi nhập liệu.

Giới hạn 20 mục là lựa chọn của ví dụ để giao diện và công việc giải mã có giới hạn, không phải giới hạn của HTTP hay RFC. Ở lớp truyền tải thật vẫn cần chính sách kích thước nội dung, thời gian chờ, kiểm tra media type, lỗi phân tích cú pháp và quan sát kỹ thuật phù hợp. Không đem đối tượng lỗi kỹ thuật thô hiển thị trực tiếp cho người dùng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổ nguyên phản hồi vào HTML | Không kiểm soát cấu trúc/nội dung hiển thị | Giải mã, bảng mã và `textContent` |
| Lấy tên trường làm selector | Gắn sai DOM; hợp đồng dữ liệu lẫn cấu trúc giao diện | Registry cho phép và tham chiếu phần tử tĩnh |
| Đánh dấu mọi ô invalid khi 503 | Người dùng không sửa được lỗi dịch vụ bằng thay dữ liệu | Lỗi chung, giữ đầu vào |
| Chỉ sửa câu lỗi nhưng quên customValidity | Native validation còn giữ lỗi cũ | Xóa cùng lúc mô hình, DOM và lỗi tùy chỉnh do mình sở hữu |
| Xóa riêng lỗi của ô vừa nhập trong mọi trường hợp | Giữ lại kết luận phụ thuộc ô khác | Xóa theo nhóm phụ thuộc hoặc toàn nhóm API |
| Chỉ dùng abort để chống phản hồi cũ | Hủy không bảo đảm mọi công việc dừng kịp | Token/đối tượng tác vụ + phiên bản dữ liệu |
| Mọi finally đều mở nút gửi | Lần cũ phá trạng thái lần mới | Chỉ tác vụ đang sở hữu UI được dọn trạng thái |
| Reset form khi có lỗi | Làm mất công sức nhập dữ liệu | Giữ giá trị, chỉ cập nhật phản hồi |
| Tự thử lại mọi lỗi kết nối | Có thể lặp tác động ở máy chủ thật | Hợp đồng gửi lại rõ ràng, người dùng biết trạng thái |
| Lỗi cạnh trường nhưng không có mô tả ngữ nghĩa | Người dùng công nghệ hỗ trợ khó biết liên hệ | Nhãn, mô tả và đường điều hướng đến trường |

### Khi biểu mẫu có phần động

Nếu danh sách trường thay đổi, cập nhật registry ở vòng đời component rồi vô hiệu hóa tác vụ cũ. Với hàng lặp, lỗi phải gắn bằng ID ổn định của hàng trong dữ liệu, không chỉ chỉ số mảng sau khi người dùng vừa sắp xếp lại. Bài này không triển khai các hàng lặp; nguyên tắc “địa chỉ còn tồn tại và còn cùng đối tượng” vẫn áp dụng.

### Khi giao diện và API dùng tên khác nhau

Không bắt API trả nhãn tiếng Việt hoặc ID DOM để renderer dễ viết hơn. Giữ một adapter tường minh, ví dụ `plan_code → planCode`. Đổi tên ô nhập, dịch nhãn và nâng phiên bản API là ba thay đổi khác nhau; bảng ánh xạ giúp nhận ra chỗ nào cần sửa.

## Bài thực hành

### Bài 1. Một trường có hai quy tắc nghiệp vụ

**Dữ kiện:** dùng `DEMO01` và `21`; thêm mã `CODE_PAUSED` với câu đã duyệt “Mã này đang tạm dừng. Hãy chọn mã khác.”. Fixture thứ nhất trả `CODE_UNAVAILABLE` rồi `CODE_PAUSED` cho `plan_code`; fixture thứ hai chỉ lặp `CODE_PAUSED` hai lần. **Đầu ra cần nộp:** hai fixture, bảng mã bổ sung và số câu/số mục tóm tắt của từng ca.

Thêm một mã giả định thứ hai cho `plan_code`, cùng hai fixture độc lập: một fixture trả cả hai mã và một fixture lặp một mã hai lần.

Yêu cầu: hai câu khác nhau xuất hiện một lần mỗi câu; tóm tắt vẫn có một nút cho trường mã; thứ tự câu ổn định theo chính sách đã chọn. Không đưa văn bản từ fixture thẳng vào DOM.

### Bài 2. Lỗi phụ thuộc hai trường

**Dữ kiện:** thêm mã chung `DURATION_PLAN_MISMATCH`, câu “Kế hoạch không hỗ trợ thời lượng đã chọn. Hãy xem lại hai lựa chọn.”; fixture 422 có đúng một issue với `field: null`. **Đầu ra cần nộp:** cấu hình thông điệp, fixture và hai lần quan sát độc lập: sửa mã; sửa số ngày.

Thêm mã lỗi chung giả định “kế hoạch không hỗ trợ thời lượng đã chọn”. Sau khi hiển thị, sửa từng trường trong hai lần chạy độc lập.

Yêu cầu: lỗi chung phải hết hiệu lực ở cả hai lần; không tự đánh dấu cả hai trường sai nếu hợp đồng không chỉ rõ trường nào chịu trách nhiệm. Người dùng biết cần kiểm tra lại.

### Bài 3. Nhận biết hợp đồng hỏng

**Dữ kiện:** cả ba packet có `status: 422`; lần lượt (1) thiếu `body.kind`, (2) `kind: "validation"` nhưng issue `{ field: "plan_code" }`, (3) `kind: "validation"` và issue `{ field: "plan_code", code: "RULE_FUTURE" }`. Các packet đều có `issues` là mảng một phần tử. **Đầu ra cần nộp:** ba fixture và bảng `fields.size`, nội dung `general`, lý do phân loại.

Tạo ba fixture thuần dữ liệu: thiếu `kind`, một issue thiếu `code`, và một mã chưa biết nhưng đúng kiểu.

Yêu cầu: hai fixture đầu đi vào lỗi giao thức; fixture cuối đi vào câu dự phòng theo chính sách tương thích. Giải thích vì sao “không hiểu mã mới” khác “không thể tin cấu trúc”.

### Bài 4. Chứng minh phản hồi cũ không có quyền

**Dữ kiện:** dùng dữ liệu đạt HTML và bật bỏ qua hủy; A bắt đầu tại mốc 0, đổi kịch bản rồi bắt đầu B khoảng 300 ms sau. Với độ trễ cố định 1200 ms, A xong trước B. Chạy hai ca riêng: A=`success`/B=`fields` và A=`fields`/B=`success`. **Đầu ra cần nộp:** bảng quan sát ngay sau A và sau B cho thông báo, lỗi trường, `aria-busy` và trạng thái hai nút. Các mốc chỉ để sắp thứ tự; không yêu cầu bộ định thời chạy chính xác tuyệt đối.

Chạy trình tự A/B, gồm cả A thành công/B lỗi và A lỗi/B thành công. Bật tùy chọn không hợp tác hủy.

Yêu cầu: ghi lại trạng thái sau A hoàn tất và sau B hoàn tất. Chỉ đúng thứ tự cuối cùng là chưa đủ; nút và trạng thái đang chờ của B cũng không được chớp sang trạng thái của A.

### Bài 5. Tách adapter khỏi trình bày

**Dữ kiện:** giữ hợp đồng, bảng mã và tất cả fixture hiện tại; tập trường nội bộ là `new Set(["planCode", "durationDays"])`. **Đầu ra cần nộp:** sơ đồ phụ thuộc của các mô-đun, chữ ký hàm giải mã và ít nhất bốn kiểm tra dữ liệu không có `document`: lỗi trùng, mã mới, cấu trúc hỏng, thành công. Không thêm thư viện hoặc kết nối mạng.

Tách bảng mã, bộ giải mã và bộ điều khiển DOM thành các mô-đun nhỏ. Bộ giải mã nhận tập tên trường đã biết như tham số.

Yêu cầu: kiểm thử giải mã không cần `document`; renderer không biết mã HTTP; bộ điều khiển giữ quyền quyết định phản hồi nào còn hiệu lực. Giữ bài tập hoàn toàn ngoại tuyến.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Bổ sung `CODE_PAUSED` vào đúng bảng thông điệp của `plan_code`, không vào bảng lỗi chung:

```javascript
apiRules.get("plan_code").messages.set(
  "CODE_PAUSED", "Mã này đang tạm dừng. Hãy chọn mã khác."
);
const twoRules = { status: 422, body: { kind: "validation", issues: [
  { field: "plan_code", code: "CODE_UNAVAILABLE" },
  { field: "plan_code", code: "CODE_PAUSED" }
] } };
const repeatedRule = { status: 422, body: { kind: "validation", issues: [
  { field: "plan_code", code: "CODE_PAUSED" },
  { field: "plan_code", code: "CODE_PAUSED" }
] } };
```

`twoRules` cho `fields.size === 1`, hai câu trong `fields.get("planCode")`, `general.length === 0`; renderer tạo **một** nút tóm tắt cho trường đó. `repeatedRule` cho một câu và một nút. `addUnique` giữ thứ tự lần xuất hiện đầu tiên trong fixture, còn thứ tự các trường theo registry; đó là hai chính sách thứ tự khác nhau. Mọi câu vẫn lấy từ bảng do ứng dụng sở hữu.

**Bài 2.** Bổ sung cấu hình và fixture sau trong phạm vi của ví dụ:

```javascript
formMessages.set("DURATION_PLAN_MISMATCH",
  "Kế hoạch không hỗ trợ thời lượng đã chọn. Hãy xem lại hai lựa chọn.");
const dependentFields = { status: 422, body: {
  kind: "validation", issues: [
    { field: null, code: "DURATION_PLAN_MISMATCH" }
  ]
} };
```

Khi áp dụng kết quả, `fields.size === 0`, một thông điệp chung, không trường nào nhận lỗi tùy chỉnh API. Trong lần chạy thứ nhất sửa mã; trong lần thứ hai hiển thị lại lỗi rồi sửa số ngày. Cả hai đều gọi `invalidate`, xóa tóm tắt và yêu cầu kiểm tra lại. Không gắn cùng một lỗi vào hai ô chỉ để tô đỏ vì hợp đồng không xác định ô nào sai.

**Bài 3.** Ba fixture tương ứng:

```javascript
const missingKind = { status: 422, body: { issues: [
  { field: "plan_code", code: "CODE_UNAVAILABLE" }
] } };
const missingCode = { status: 422, body: {
  kind: "validation", issues: [{ field: "plan_code" }]
} };
const futureCode = { status: 422, body: {
  kind: "validation", issues: [
    { field: "plan_code", code: "RULE_FUTURE" }
  ]
} };
```

| Packet | `fields.size` | `general` | Vì sao |
|---|---:|---|---|
| `missingKind` | 0 | Một `protocolMessage` | Không nhận diện được loại thân phản hồi đã thỏa thuận |
| `missingCode` | 0 | Một `protocolMessage` | Một issue sai kiểu/cấu trúc, nên loại toàn bộ theo chính sách bài |
| `futureCode` | 0 | Một `fallback` | Cấu trúc đọc được nhưng ứng dụng chưa có thông điệp cho mã mới |

Lỗi giao thức yêu cầu xem lại tích hợp, không đoán người dùng nhập sai. Mã mới có thể xuất hiện khi API và giao diện triển khai khác thời điểm; câu dự phòng giữ giao diện dùng được mà không diễn giải nội dung chưa hỗ trợ.

**Bài 4.** Hai ca có cùng trạng thái trung gian sau khi A hoàn tất: chưa có lỗi API, thông báo vẫn đang chờ B, `aria-busy="true"`, nút kiểm tra bị vô hiệu hóa, nút dừng được mở. A không có quyền thay đổi bất kỳ trạng thái nào trong số đó.

| Ca | Sau A hoàn tất, B còn chờ | Sau B hoàn tất |
|---|---|---|
| A thành công, B lỗi trường | Vẫn chờ B; chưa thông báo thành công của A | Hai trường lỗi, hai mục tóm tắt; không hiện thành công |
| A lỗi trường, B thành công | Vẫn chờ B; không hiện lỗi của A | Không còn lỗi API; thông báo thành công mô phỏng |

Sau B, cả hai ca đều có `aria-busy="false"`, nút kiểm tra được mở, nút dừng bị vô hiệu hóa. Điều kiện `activeJob === job` chặn A trong phần xử lý kết quả **và** trong `finally`; chỉ so phiên bản ở nhánh thành công không đủ. Khi quan sát thủ công không bắt được khoảng giữa hai phản hồi, chạy lại với khoảng cách khởi động lớn hơn nhưng vẫn cho B bắt đầu trước A hoàn tất; đừng kết luận chỉ từ màn hình cuối.

**Bài 5.** Một cách tách hợp lý là `contract.js → adapter.js`, còn `controller.js` dùng `adapter.js`, `renderer.js` và bộ mô phỏng. `contract.js` chứa bảng mã và câu thông báo; `adapter.js` không nhập renderer hay truy cập DOM. Chữ ký có thể là `decode(packet, knownFieldNames)`; chuyển nguyên các hàm trợ giúp dữ liệu và bảng mã hiện có vào lớp dữ liệu, thay duy nhất kiểm tra registry `fields.has(rule.localKey)` bằng `knownFieldNames.has(rule.localKey)`. `renderer.js` nhận mô hình lỗi và registry phần tử, không nhận packet HTTP. Controller giữ `mayApply`, phiên bản, trạng thái bận và việc gọi renderer.

Bốn kiểm tra sau chạy ở lớp adapter, với các fixture đã định nghĩa; chúng không cần tạo phần tử:

```javascript
const knownFieldNames = new Set(["planCode", "durationDays"]);
const duplicateResult = decode(repeatedRule, knownFieldNames);
console.assert(duplicateResult.fields.size === 1);
console.assert(duplicateResult.fields.get("planCode").length === 1);
const futureResult = decode(futureCode, knownFieldNames);
console.assert(futureResult.fields.size === 0);
console.assert(futureResult.general[0] === fallback);
const brokenResult = decode(missingCode, knownFieldNames);
console.assert(brokenResult.fields.size === 0);
console.assert(brokenResult.general[0] === protocolMessage);
const successResult = decode(
  { status: 201, body: { kind: "success" } }, knownFieldNames
);
console.assert(successResult.kind === "success");
```

Đây là lời gọi cho **phiên bản đã tách**, không phải thêm tham số vào hàm gốc rồi bỏ qua nó. Nếu dùng ES modules, xuất/nhập rõ các fixture và hằng số dùng trong kiểm tra. Nhờ tách lớp, kiểm tra ánh xạ không phụ thuộc HTML, còn kiểm tra tương tác vẫn được thực hiện riêng trong trình duyệt.

</details>

## Câu hỏi tự kiểm tra

1. `field: null` và một khóa trường chưa biết khác nhau thế nào? Chúng có được phép tự chọn một ô để đánh dấu lỗi không?
2. Vì sao `status: 204` với thân rỗng không thành công trong adapter của ví dụ dù thuộc nhóm 2xx?
3. Xóa câu lỗi cạnh trường và bỏ `aria-invalid` có đủ để bỏ lỗi của `setCustomValidity` không? Xóa lỗi tùy chỉnh có bỏ luôn `required` không?
4. Vì sao vẫn cần kiểm tra chủ sở hữu UI sau khi đã gọi `abort()`, nhất là trong `finally`?
5. Tại sao một issue thiếu `code` làm mất toàn bộ kết quả xác thực, còn một mã mới đúng kiểu không nhất thiết làm mất lỗi trường đã hiểu?
6. Live region ngắn và nút chủ động đến tóm tắt giải quyết hai nhu cầu khác nhau nào? Chỉ có ARIA đã đủ chứng minh dùng được với trình đọc màn hình chưa?
7. Fixture trả thành công khi số ngày là 21 có chứng minh dịch vụ thật chấp nhận 21 ngày hoặc đã lưu kế hoạch không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. `null` là địa chỉ toàn biểu mẫu có chủ đích trong hợp đồng; khóa mới là địa chỉ mà phiên bản giao diện chưa nhận diện. Cả hai không tự gắn vào ô đoán được: mã chung đã biết chọn câu đã duyệt, phần chưa hiểu dùng dự phòng.
2. Adapter còn yêu cầu thân là đối tượng có `kind: "success"`. 204 không thân không đạt hợp đồng **của bài**, nên báo lỗi giao thức; nếu API thật quy định 204 là thành công không thân thì phải sửa adapter theo quy định đó, không thay đổi ý nghĩa của 2xx.
3. Chưa đủ: lỗi tùy chỉnh có trạng thái riêng, cần `setCustomValidity("")` tại nơi sở hữu nó. Lệnh này chỉ xóa lỗi tùy chỉnh; `required` và các ràng buộc HTML khác vẫn được kiểm tra, nên ô trống vẫn có thể không hợp lệ.
4. Hủy là tín hiệu, tác vụ có thể đã xong hoặc không hợp tác. Kiểm tra chủ sở hữu mới ngăn kết quả cũ cập nhật UI; kiểm tra trong `finally` còn ngăn lần cũ mở nút gửi hoặc tắt trạng thái đang chờ của lần mới.
5. Thiếu `code` vi phạm cấu trúc, nên áp dụng chính sách loại toàn bộ để không trộn dữ liệu chưa tin cậy. Mã mới đúng kiểu giữ cấu trúc hợp lệ; chính sách tương thích cho phép giữ lỗi đã hiểu và thêm một thông báo chung cho phần chưa hiểu.
6. Live region thông báo thay đổi trạng thái mà không giành focus; nút tóm tắt cung cấp đường chủ động đến nội dung chi tiết rồi đến ô cần sửa. ARIA chỉ là cấu trúc dự kiến; vẫn phải thử bàn phím và tổ hợp trình duyệt/trình đọc màn hình mục tiêu để biết trải nghiệm thực tế.
7. Không: fixture chọn nhánh theo kịch bản, không kiểm tra dữ liệu bằng nghiệp vụ thật và không có máy chủ nhận/lưu. Nó chỉ chứng minh luồng giao diện đi vào nhánh thành công mô phỏng với dữ liệu HTML hợp lệ.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê rõ khóa API, trường nội bộ và các mã được phép; không suy trường từ câu văn hay ghép selector từ phản hồi.
- [ ] Kiểm tra cả trạng thái packet và cấu trúc thân, gồm giới hạn 1–20 issue cùng kiểu/độ dài của khóa và mã.
- [ ] Chạy ca lỗi trường, lỗi chung, lỗi trộn, mã mới, cấu trúc hỏng và thành công; đối chiếu số mục đúng với ma trận.
- [ ] Xác nhận lỗi trùng không tạo câu hoặc nút tóm tắt lặp; thứ tự trường theo registry, không theo thứ tự phản hồi.
- [ ] Xóa lỗi API đồng bộ ở mô hình, DOM, mô tả và `setCustomValidity` do bộ điều khiển sở hữu; không xóa ràng buộc HTML.
- [ ] Sửa từng trường sau lỗi phụ thuộc và khi đang chờ; kết quả cũ phải hết hiệu lực, không tuyên bố dữ liệu mới đã đúng.
- [ ] Thử A/B ở cả hai hướng thành công/lỗi với tác vụ bỏ qua hủy; A không được đổi thông báo, lỗi hay trạng thái bận của B.
- [ ] Thử hủy chủ động và không nhận phản hồi; giữ dữ liệu, phân biệt hai kết quả, không tự gửi lại hoặc khẳng định máy chủ chưa xử lý.
- [ ] Dùng văn bản và nút DOM do ứng dụng tạo; không đưa phản hồi kỹ thuật thô hoặc dữ liệu cá nhân vào thông báo/nhật ký.
- [ ] Kiểm tra nhãn, ID gợi ý/lỗi, đường đi bàn phím từ tóm tắt đến trường và live region trên công nghệ hỗ trợ mục tiêu; ghi rõ tổ hợp chưa thử.
- [ ] Thu hồi tác vụ và listener khi tháo component; không áp dụng kết quả muộn lên giao diện không còn tồn tại.
- [ ] Xác nhận tệp thực hành không có kết nối mạng/lưu trữ, chỉ dùng dữ liệu giả định và luôn gọi thành công là “mô phỏng”.

## Kết luận

Ánh xạ lỗi API là một quy trình có hợp đồng và vòng đời, không phải thao tác chép một chuỗi vào ô nhập:

- Giải mã và phân loại trước khi trình bày.
- Chỉ dùng trường và mã đã được cho phép.
- Có lỗi cạnh trường và lỗi chung, không đánh đồng hai loại.
- Xóa lỗi tùy chỉnh do mình sở hữu đúng lúc.
- Gắn kết quả với phiên bản dữ liệu và tác vụ đang sở hữu giao diện.
- Giữ dữ liệu, hiển thị văn bản an toàn và cung cấp đường sửa lỗi có thể tiếp cận.

Khi sáu điều này nhất quán, biểu mẫu không chỉ báo “có lỗi” mà còn giúp người dùng hiểu bước tiếp theo, kể cả khi dịch vụ phản hồi chậm, hợp đồng thay đổi hoặc dữ liệu đang được chỉnh sửa.

## Tài liệu tham khảo

1. [WHATWG HTML Standard — Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api). Tra cứu `setCustomValidity`, trạng thái lỗi tùy chỉnh và kiểm tra ràng buộc; dùng để tách lỗi API do ứng dụng sở hữu khỏi ràng buộc HTML.
2. [WHATWG DOM Standard — textContent](https://dom.spec.whatwg.org/#dom-node-textcontent). Tra cứu cách gán nội dung văn bản cho nút; đối chiếu renderer tạo thông báo bằng văn bản thay vì phân tích phản hồi như HTML.
3. [WHATWG DOM Standard — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities). Tra cứu `AbortController`, `AbortSignal` và cách tác vụ hợp tác với tín hiệu hủy; phân biệt yêu cầu hủy với quyền áp dụng kết quả do ứng dụng quản lý.
4. [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html). Tra cứu các thành viên chuẩn, ý nghĩa tư vấn của `status` và phần mở rộng; không lấy câu `detail` làm hợp đồng ánh xạ lỗi trường.
5. [W3C WAI — Forms Tutorial: User Notifications](https://www.w3.org/WAI/tutorials/forms/notifications/). Tra cứu phản hồi tổng thể, lỗi cạnh trường và liên kết mô tả; hỗ trợ thiết kế đường đi từ tóm tắt đến điều khiển cần sửa.
6. [W3C WAI — Understanding WCAG 2.2: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html). Tra cứu thông báo trạng thái không cần nhận focus và mục đích tránh ngắt công việc; đây là hướng dẫn giải thích, không thay thế kiểm thử khả năng tiếp cận thực tế.
