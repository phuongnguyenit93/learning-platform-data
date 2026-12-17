# Hiểu CORS, preflight và giới hạn của no-cors

> **Trọng tâm bài học:** Phân biệt điều kiện chia sẻ phản hồi, bước preflight và dữ liệu mà JavaScript thực sự quan sát được. **Nguyên tắc cốt lõi:** Chỉ dựng danh mục khi có phản hồi đọc được, HTTP phù hợp và dữ liệu đúng hợp đồng; không coi `no-cors`, `status: 0` hay một test mô hình là bằng chứng đã đọc được dịch vụ.

## Mục tiêu học tập

- Tính cùng/khác origin bằng `URL`, phân biệt scheme, host và port với path/query.
- Chọn cách giải thích đúng cho ba mode trong phạm vi GET không redirect của bài.
- Dự đoán khi nào profile header cố định cần preflight và vì sao preflight đạt chưa đủ.
- Phân biệt header cho phép gửi yêu cầu với header cho phép đọc metadata phản hồi.
- Tách Promise rejected, HTTP lỗi đọc được và view opaque mà không đoán dữ liệu bị ẩn.
- Kiểm chứng bất biến và trạng thái giao diện của 13 fixture, ghi rõ giới hạn của bằng chứng offline.

Một trang danh mục có thể hiển thị giao diện bình thường nhưng không đọc được dữ liệu ở một origin khác. Đổi sang `no-cors` rồi thấy Promise không còn bị từ chối chưa chứng minh danh mục đã tải được. Cần phân biệt **gửi được**, **được chia sẻ phản hồi**, **đọc được dữ liệu** và **dữ liệu đáp ứng hợp đồng ứng dụng**.

Bài này dùng một cửa hàng văn phòng phẩm hoàn toàn hư cấu. Toàn bộ ví dụ chạy bằng chuỗi, object và dữ liệu nhúng; không gọi mạng, không đọc cookie, không dùng tài khoản và không thay đổi dịch vụ. Mục đích là dự đoán đúng ranh giới quan sát của JavaScript, không tự viết lại hệ thống bảo mật của trình duyệt.

## 1. Bắt đầu từ origin và nhu cầu đọc dữ liệu

Với các URL HTTPS thông thường trong bài, origin gồm bộ ba **scheme, host, port**. Đường dẫn và query không quyết định origin. `https://learn.example.test` và `https://learn.example.test:443` cùng origin sau khi URL được chuẩn hóa; đổi sang host `catalog.example.test` hoặc port `8443` là khác origin. Đừng dùng so sánh tiền tố chuỗi để quyết định hai URL cùng origin. [MDN: Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin).

Đây chỉ là phép tính trên URL, không truy cập địa chỉ:

```js
const page = new URL("https://learn.example.test/lessons/9");
const candidates = [
  "https://learn.example.test/catalog",
  "https://learn.example.test:443/catalog?lang=vi",
  "https://catalog.example.test/catalog",
  "https://learn.example.test:8443/catalog"
];
const comparisons = candidates.map(value => {
  const target = new URL(value);
  return { origin: target.origin, sameOrigin: target.origin === page.origin };
});
console.table(comparisons);
// sameOrigin lần lượt: true, true, false, false.
```

Các tên miền trong bài là dữ kiện, không phải điểm đến để mở. Trang HTML thực hành có thể mở từ tệp cục bộ vì nó dùng một **origin giả định** cố định, không dựa vào `location.origin` của tệp. Nó không chứng minh rằng các tệp `file:` có chung origin hay có thể đọc lẫn nhau.

Trước khi nói đến CORS, viết yêu cầu sản phẩm: “Trang cần đọc JSON danh mục công khai và hiển thị hai tên sản phẩm.” Nếu không đọc được body thì yêu cầu đó chưa được đáp ứng, dù một thao tác ở tầng khác có vẻ hoàn tất.

## 2. CORS đặt thêm điều kiện chia sẻ, không thay hợp đồng HTTP

CORS là cơ chế trình duyệt dùng để kiểm tra việc chia sẻ phản hồi qua origin. Dịch vụ công bố chính sách bằng các response header; mã giao diện chọn `mode` và mô tả yêu cầu, nhưng không tự cấp quyền đọc bằng cách thêm response header vào request. [WHATWG Fetch: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol).

Một ứng dụng nên theo dõi các câu hỏi riêng:

| Câu hỏi | Ví dụ kết luận đúng | Không được suy ra |
| --- | --- | --- |
| Hai URL có cùng origin không? | Host khác nên là cross-origin | Hai host cùng thương hiệu thì cùng origin |
| Chính sách chia sẻ có đáp ứng không? | Phản hồi đọc được theo CORS | Người dùng đã có quyền nghiệp vụ |
| Trạng thái HTTP có phù hợp không? | Nhận phản hồi 503 đọc được | CORS hỏng chỉ vì `ok` là false |
| Body có đúng hợp đồng không? | JSON có mảng `items` đúng cấu trúc | JSON parse được thì luôn dùng được |
| Giao diện đã thể hiện kết quả chưa? | Hai tên có trong danh sách | Promise fulfilled nghĩa là tác vụ người dùng xong |

CORS không phải hệ thống đăng nhập, phân quyền hoặc xác nhận thao tác. Danh mục bài này chỉ đọc dữ liệu giả nên không cần triển khai những hệ thống đó. Ứng dụng thực vẫn cần các lớp bảo vệ phù hợp với chức năng của nó.

### Chính sách phải xuất phát từ chủ sở hữu dịch vụ

Giả sử bên quản lý danh mục chủ động cho đúng trang học đọc tài nguyên công khai của mình. Ý định cấu hình có thể được ghi lại như sau; đây là **mô tả thiết kế**, không phải cấu hình có thể chép vào một máy chủ:

```json
{
  "resource": "/catalog",
  "allowedOrigins": ["https://learn.example.test"],
  "allowedMethods": ["GET"],
  "allowedRequestHeaders": ["X-Catalog-View"],
  "exposedResponseHeaders": ["X-Catalog-Version"],
  "credentials": "omit",
  "purpose": "Danh mục hư cấu công khai, chỉ đọc"
}
```

Danh sách origin là lựa chọn có chủ đích, không phải quy tắc phản chiếu mọi giá trị đầu vào. Bài không cung cấp cấu hình triển khai thực, không mở rộng danh sách và không thêm điểm đến tùy ý.

## 3. Ba mode không có cùng lời hứa

| Mode dùng trong bài | Khi đích khác origin | Cách hiểu phù hợp |
| --- | --- | --- |
| `same-origin` | Không cho yêu cầu cross-origin theo mode này | Ràng buộc ứng dụng chỉ dùng tài nguyên cùng origin |
| `cors` | Áp dụng kiểm tra CORS để chia sẻ phản hồi | Phù hợp khi mã cần đọc JSON từ origin được dịch vụ cho phép |
| `no-cors` | Bị giới hạn phương thức/header; phản hồi cross-origin có thể là opaque | Không phải lựa chọn để đọc JSON bị CORS từ chối |

`mode` không đồng nghĩa `credentials`. Toàn bộ kịch bản ở đây cố định `credentials: "omit"`; không mô phỏng phiên đăng nhập. Các nguồn khởi tạo tài nguyên khác nhau có thể có mode mặc định khác nhau, vì vậy không khái quát mặc định của một lời gọi API cho mọi thẻ HTML. [MDN: Request.mode](https://developer.mozilla.org/en-US/docs/Web/API/Request/mode).

`no-cors` không có nghĩa “bỏ mọi kiểm tra bảo mật” hay “được quyền đọc phản hồi”. Nếu ứng dụng yêu cầu danh mục JSON đọc được, một kết quả opaque phải được coi là **không đáp ứng yêu cầu dữ liệu**. Không dùng mode này để che một lỗi tích hợp.

Cũng không nên thuộc lòng “cứ `no-cors` thì luôn opaque”: trong phạm vi URL thông thường không redirect của bài, một yêu cầu đến **cùng origin** vẫn có thể cho phản hồi basic. Quan hệ origin và đường xử lý của request quan trọng hơn việc chỉ nhìn tên tùy chọn.

## 4. Preflight là một bước kiểm tra trước, không phải kết quả cuối

Với một số yêu cầu CORS, trình duyệt thực hiện preflight bằng `OPTIONS` trước yêu cầu chính. Đây là công việc của nền tảng, không phải lời gọi `OPTIONS` mà giao diện phải tự thêm. Preflight mô tả phương thức và các header cần được chấp thuận. [MDN: Preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request).

Trong bài chỉ xét hai hình dạng GET đọc danh mục:

1. `Accept: application/json` ngắn, thông thường: không tạo nhu cầu preflight do header này trong mô hình.
2. Thêm `X-Catalog-View: summary` theo hợp đồng hư cấu: là header ngoài safelist, nên có nhu cầu preflight khi cross-origin.

Tên và giá trị header đều có thể liên quan đến điều kiện safelist. Một số phương thức hoặc loại body khác cũng ảnh hưởng, nhưng bộ mô phỏng không cố phân loại chúng. Cụm “simple request” thường gặp trong tài liệu là cách gọi lịch sử, không có nghĩa “an toàn về nghiệp vụ” hoặc “không cần CORS”. [MDN: CORS, simple requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS#simple_requests).

Dòng thời gian khi chưa có quyền phù hợp trong preflight cache:

```text
Mô tả GET với X-Catalog-View
    → Trình duyệt kiểm tra trước bằng OPTIONS
        → Không được chấp thuận: không tiến hành GET trong nhánh này
        → Được chấp thuận: tiến hành GET
            → Phản hồi GET vẫn phải đáp ứng kiểm tra chia sẻ
                → Chia sẻ được: JavaScript nhận phản hồi lọc
                → Không chia sẻ được: Promise fetch bị từ chối
```

Ba hệ quả thực hành:

- Preflight thành công chưa xác nhận HTTP của GET là 200.
- Preflight thành công không miễn kiểm tra chia sẻ trên phản hồi GET.
- Không thấy `OPTIONS` không đủ để kết luận không có CORS: yêu cầu có thể không cần preflight, hoặc trình duyệt đã có quyền phù hợp trong preflight cache. Cache này khác HTTP cache thông thường. Thời gian lưu có thể chịu giới hạn của trình duyệt, không phải cam kết ứng dụng được bỏ qua kiểm tra mãi mãi. [MDN: Access-Control-Max-Age](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Max-Age).

Demo luôn giả định preflight cache trống cho mỗi lần tính. Vì thế nó dự đoán **bước cần làm theo giả định**, không dự đoán số gói tin của một trình duyệt đang chạy.

### Sơ đồ quyết định trong phạm vi mô hình

Sơ đồ tóm tắt **GET, hai origin giả định, hai profile đã biết và cache preflight trống**. Nó không phải toàn bộ thuật toán Fetch; các nhãn “đạt” và “không đạt” lấy từ fixture, không phải chẩn đoán chi tiết mà script nhận được từ lỗi thật.

```mermaid
flowchart TD
    A["Chọn fixture GET đóng, credentials omit"] --> B{"Cùng origin giả định?"}
    B -->|Có| C["Dự đoán view basic"]
    B -->|Không| D{"Mode same-origin?"}
    D -->|Có| E["Dự đoán rejected, không modelView"]
    D -->|Không| F{"Mode no-cors?"}
    F -->|Có| G["Dự đoán opaque, không suy ra HTTP nội bộ"]
    F -->|Không| H{"Profile tagged cần preflight?"}
    H -->|Có| I{"Fixture preflight chấp thuận?"}
    I -->|Không| E
    I -->|Có| J{"Fixture phản hồi GET được chia sẻ?"}
    H -->|Không| J
    J -->|Không| E
    J -->|Có| K["Dự đoán view cors"]
    C --> L{"HTTP, kiểu nội dung và dữ liệu đạt hợp đồng?"}
    K --> L
    L -->|Có| M["Hiển thị hai sản phẩm từ dữ liệu nhúng"]
    L -->|Không| N["Danh sách trống, báo lớp lỗi quan sát được"]
    G --> N
    E --> N
```

## 5. Đừng trộn header yêu cầu, quyền đọc và header phản hồi

| Header | Thuộc phía nào trong CORS | Điều nó giải quyết |
| --- | --- | --- |
| `Origin` | Thông tin origin do nền tảng quản lý trên request phù hợp | Bối cảnh trang khởi tạo |
| `Access-Control-Request-Method` | Request preflight do trình duyệt tạo | Phương thức của yêu cầu chính |
| `Access-Control-Request-Headers` | Request preflight do trình duyệt tạo, khi cần | Các tên header yêu cầu được hỏi quyền |
| `Access-Control-Allow-Origin` | Response | Origin nào được chia sẻ phản hồi |
| `Access-Control-Allow-Methods` | Response preflight | Các phương thức được chấp thuận |
| `Access-Control-Allow-Headers` | Response preflight | Các header request được chấp thuận |
| `Access-Control-Expose-Headers` | Response | Các header response bổ sung mà JavaScript được đọc |

`Allow-Headers` không làm `X-Catalog-Version` xuất hiện trong `response.headers`; đó là vai trò của `Expose-Headers`. Ngược lại, expose phiên bản danh mục không cho phép giao diện gửi tùy ý request header. [MDN: Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers), [MDN: Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers).

Đối với phản hồi CORS, không phải mọi response header đều được lộ ra. `Content-Type` thuộc nhóm được chia sẻ theo safelist, còn một header tùy chỉnh như `X-Catalog-Version` cần được expose phù hợp. Vì vậy “công cụ mạng thấy header” và “`response.headers.get()` đọc được header” là hai phát biểu khác nhau.

Khi chính sách trả origin cụ thể thay đổi tùy request, thiết kế cache cần xét `Vary: Origin`; nếu không, phản hồi dành cho một biến thể có thể được dùng sai cho biến thể khác. Đây là trách nhiệm tích hợp phía dịch vụ/cache, không phải lý do để giao diện tự thêm header phản hồi. [MDN: Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin), [MDN: Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary).

## 6. Opaque là giới hạn quan sát, không phải mã HTTP của dịch vụ

Trong phản hồi opaque, bề mặt JavaScript không cung cấp body thực và các header thực. `status` quan sát được là `0`, `ok` là `false`, `body` là `null`. Số 0 không phải một HTTP status do máy chủ gửi. [MDN: Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type).

So sánh ba tình huống:

| Tình huống | Promise của fetch gốc, nếu tới nhánh đã nêu | Phần ứng dụng được biết |
| --- | --- | --- |
| CORS cho phép chia sẻ, dịch vụ trả 503 | Fulfilled với phản hồi đọc được | Có thể thấy 503; vẫn là lỗi HTTP theo hợp đồng |
| Kiểm tra CORS không đáp ứng | Rejected | Không có phản hồi đọc được để lấy status/body |
| Cross-origin `no-cors` cho opaque | Có thể fulfilled với opaque | Không suy ra HTTP nội bộ thành công hay thất bại |

`catch` của fetch không phải “hàm nhận mọi HTTP lỗi”. Đồng thời một `TypeError` từ fetch không đủ để kết luận nguyên nhân duy nhất là CORS: còn nhiều loại lỗi ở đường xử lý khác. Phần kiểm tra lỗi trong ứng dụng cần giữ điều chưa biết, thay vì tạo thông báo chắc chắn từ một tín hiệu chung. [MDN: Window.fetch](https://developer.mozilla.org/en-US/docs/Web/API/Window/fetch).

Gọi một body reader không tạo quyền đọc body bị ẩn. Không dùng một chuỗi rỗng thu được ở bề mặt đã lọc làm bằng chứng máy chủ thật trả danh mục rỗng; đừng đem nó đi suy ra tồn kho hoặc trạng thái giao dịch.

## 7. Ví dụ hoàn chỉnh: bàn dự đoán ngoại tuyến

### 7.1. Hợp đồng của bài thực hành

**Hành trình đầu-cuối để nghiệm thu bản sao:** chọn 02 rồi bấm Tính, nhận `modelView.type = "cors"`, status 200 và hai dòng “Bút bi — 5000 đồng”, “Vở ô ly — 12000 đồng”. Chọn 03 rồi bấm Tính: không còn view đọc được và cả hai dòng bị xóa. Chọn 04 rồi bấm Tính: vẫn có view, nhưng status 503 khiến danh sách trống. Nhánh biên 09/10 có cùng bề mặt opaque mặc dù dữ kiện nội bộ khác nhau; không có cách giải thích hợp lệ nào trong bài cho phép suy ra HTTP nội bộ từ view đó.

Lưu toàn bộ khối HTML dưới thành `cors-decision-lab.html`, rồi mở bằng trình duyệt có JavaScript thông thường. Không có nút gửi mạng và không cần máy chủ. Nhãn giao diện luôn nhắc đây là **dự đoán bằng mô hình**.

- Trang giả định: `https://learn.example.test`.
- Hai đích cố định: `/catalog` cùng origin và danh mục hư cấu tại `https://catalog.example.test/catalog`.
- Chỉ GET, không body, credentials cố định omit.
- Hai profile request đã biết: `plain` và `tagged`.
- Mỗi lần tính độc lập, không redirect, Service Worker, cache, tài nguyên nhúng hoặc chính sách khác.
- Chỉ có 13 kịch bản chọn sẵn. Không nhận URL, origin, header hoặc JSON do người dùng nhập.
- `modelView` là object minh họa, **không phải Response**, không mô phỏng các body reader, stream hay cơ chế thực thi CORS gốc.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
  <title>Bàn dự đoán CORS ngoại tuyến</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 64rem;
           margin: 2rem auto; padding: 0 1rem; color: #172334; background: #f7fafc; }
    h1, h2 { line-height: 1.25; }
    .notice { border-left: .3rem solid #325aa8; padding: .7rem 1rem; background: #edf3ff; }
    label, select, button { display: block; margin: .6rem 0; }
    select, button { font: inherit; max-width: 100%; padding: .55rem; }
    pre { overflow: auto; padding: 1rem; background: #142338; color: #eef5ff; }
    :focus-visible { outline: .2rem solid #995600; outline-offset: .2rem; }
  </style>
</head>
<body>
  <h1>Bàn dự đoán CORS ngoại tuyến</h1>
  <p class="notice">Chỉ tính trên dữ liệu nhúng. Không gửi request.
    Không phải trình duyệt thực thi CORS. Mọi origin là giả định.</p>
  <label for="scenario">Kịch bản</label>
  <select id="scenario"></select>
  <button id="run" type="button">Tính dự đoán</button>
  <button id="check" type="button">Tự kiểm mô hình</button>
  <p id="status" role="status">Chưa tính.</p>
  <h2>Dự đoán ở bề mặt JavaScript</h2>
  <pre id="output">Chưa có kết quả.</pre>
  <h2>Danh mục chỉ hiện khi dữ liệu đáp ứng hợp đồng</h2>
  <p id="message">Chưa có danh mục.</p>
  <ul id="items"></ul>
<script>
"use strict";

const CLIENT_ORIGIN = "https://learn.example.test";
const TARGETS = Object.freeze({
  local: "https://learn.example.test/catalog",
  api: "https://catalog.example.test/catalog"
});
const CATALOG = Object.freeze([
  Object.freeze({ id: "p1", name: "Bút bi", price: 5000 }),
  Object.freeze({ id: "p2", name: "Vở ô ly", price: 12000 })
]);
const SCENARIOS = Object.freeze([
  ["local", "01. Cùng origin, mode cors", "local", "cors", "plain", true, true, false, 200],
  ["shared", "02. CORS chia sẻ đúng origin", "api", "cors", "plain", true, true, false, 200],
  ["missing", "03. GET không preflight nhưng thiếu quyền chia sẻ", "api", "cors", "plain", true, false, false, 200],
  ["http503", "04. CORS hợp lệ nhưng HTTP 503", "api", "cors", "plain", true, true, false, 503],
  ["preflight-ok", "05. Header riêng được chấp thuận", "api", "cors", "tagged", true, true, false, 200],
  ["preflight-denied", "06. Preflight không chấp thuận header riêng", "api", "cors", "tagged", false, true, false, 200],
  ["actual-missing", "07. Preflight đạt, phản hồi GET không chia sẻ", "api", "cors", "tagged", true, false, false, 200],
  ["same-origin-only", "08. Mode same-origin gặp đích khác origin", "api", "same-origin", "plain", true, true, false, 200],
  ["opaque200", "09. no-cors cross-origin, fixture nội bộ 200", "api", "no-cors", "plain", true, true, false, 200],
  ["opaque503", "10. no-cors cross-origin, fixture nội bộ 503", "api", "no-cors", "plain", true, true, false, 503],
  ["local-no-cors", "11. no-cors nhưng đích cùng origin", "local", "no-cors", "plain", true, true, false, 200],
  ["version-exposed", "12. CORS có expose phiên bản", "api", "cors", "plain", true, true, true, 200],
  ["local-tagged", "13. Header riêng nhưng cùng origin", "local", "cors", "tagged", true, true, false, 200]
].map(row => Object.freeze({
  id: row[0], label: row[1], target: row[2], mode: row[3], profile: row[4],
  preflightAllows: row[5], actualAllows: row[6], exposeVersion: row[7],
  internalStatus: row[8]
})));

function readScenario(id) {
  const found = SCENARIOS.find(item => item.id === id);
  if (!found) throw new RangeError("Mã kịch bản không có trong danh sách.");
  return found;
}

// Chỉ nhận các object fixture đã đóng băng ở trên, không nhận cấu hình tùy ý.
function predict(scenario) {
  if (!SCENARIOS.includes(scenario)) {
    throw new TypeError("Chỉ nhận fixture gốc của bài.");
  }
  const sameOrigin = new URL(TARGETS[scenario.target]).origin === CLIENT_ORIGIN;
  const trace = ["MÔ HÌNH: GET chỉ đọc, credentials omit; cache preflight trống."];
  const result = {
    evidence: "OFFLINE_MODEL_ONLY",
    sameOrigin,
    preflightPlanned: false,
    actualRequestPlanned: false,
    prediction: "",
    modelStage: "",
    modelView: null,
    trace
  };
  function rejectAt(stage) {
    result.prediction = "rejected";
    result.modelStage = stage;
    trace.push("Dự đoán Promise fetch gốc sẽ bị từ chối trong giả định này.");
    trace.push("Tên bước chỉ biết nhờ fixture, không phải chi tiết lỗi JS thực nhận.");
    return result;
  }
  if (!sameOrigin && scenario.mode === "same-origin") {
    trace.push("Mode không cho phép đích khác origin.");
    return rejectAt("mode");
  }
  // Profile tagged chỉ là GET + X-Catalog-View: summary đã quy ước.
  // Không phải thuật toán kiểm tra safelist tổng quát.
  const needsPreflight = !sameOrigin && scenario.mode === "cors"
    && scenario.profile === "tagged";
  if (needsPreflight) {
    result.preflightPlanned = true;
    trace.push("Cần preflight theo profile tagged của mô hình.");
    if (!scenario.preflightAllows) {
      trace.push("Fixture preflight không chấp thuận; không lên kế hoạch GET.");
      return rejectAt("preflight");
    }
    trace.push("Fixture preflight chấp thuận GET và header riêng.");
  }
  result.actualRequestPlanned = true;
  trace.push("Lên kế hoạch GET; đây vẫn không phải một lần gửi mạng.");
  if (!sameOrigin && scenario.mode === "cors" && !scenario.actualAllows) {
    trace.push("Fixture GET không đáp ứng chia sẻ cho origin giả định.");
    return rejectAt("actual-cors-check");
  }
  result.prediction = "fulfilled";
  result.modelStage = "filtered-view";
  if (!sameOrigin && scenario.mode === "no-cors") {
    result.modelView = {
      type: "opaque", status: 0, ok: false, headers: {}, bodyText: null
    };
    trace.push("Chỉ mô tả bề mặt opaque, không xuất status/body HTTP nội bộ.");
    return result;
  }
  const type = sameOrigin ? "basic" : "cors";
  const headers = { "content-type": "application/json" };
  if (sameOrigin || scenario.exposeVersion) headers["x-catalog-version"] = "v1";
  result.modelView = {
    type,
    status: scenario.internalStatus,
    ok: scenario.internalStatus >= 200 && scenario.internalStatus <= 299,
    headers,
    bodyText: JSON.stringify(scenario.internalStatus === 200
      ? { items: CATALOG }
      : { error: "Danh mục giả đang bảo trì" })
  };
  trace.push("Chỉ đưa các header có trong bề mặt đã quy ước vào modelView.");
  return result;
}

// Hàm diễn giải object mô hình, không nhận Response gốc.
function interpretModel(result) {
  if (result.prediction !== "fulfilled") {
    return { message: "Không có phản hồi đọc được theo giả định.", items: [] };
  }
  const view = result.modelView;
  if (view.type === "opaque") {
    return { message: "Opaque: không đủ thông tin để dựng danh mục.", items: [] };
  }
  if (!view.ok) {
    return { message: "HTTP " + view.status + ": chưa có danh mục hợp lệ.", items: [] };
  }
  if (view.headers["content-type"] !== "application/json") {
    return { message: "Fixture không đúng kiểu nội dung.", items: [] };
  }
  let data;
  try { data = JSON.parse(view.bodyText); }
  catch { return { message: "Fixture không phải JSON hợp lệ.", items: [] }; }
  if (!data || !Array.isArray(data.items) || data.items.length > 10
      || !data.items.every(item => item && typeof item.id === "string"
        && typeof item.name === "string" && item.name.length <= 80
        && Number.isSafeInteger(item.price) && item.price >= 0)) {
    return { message: "Fixture sai cấu trúc danh mục.", items: [] };
  }
  return { message: "Dữ liệu mô hình đáp ứng hợp đồng; đây không phải bằng chứng mạng.",
    items: data.items };
}

function runModelChecks() {
  let passed = 0;
  function check(condition, name) {
    if (!condition) throw new Error("Không đạt: " + name);
    passed += 1;
  }
  const get = id => predict(readScenario(id));
  const local = get("local");
  check(local.modelView.type === "basic", "cùng origin là basic trong fixture");
  check(!get("local-tagged").preflightPlanned, "header riêng cùng origin không tạo CORS preflight");
  const shared = get("shared");
  check(shared.modelView.type === "cors", "được chia sẻ là cors");
  check(interpretModel(shared).items.length === 2, "danh mục có hai mục");
  check(shared.modelView.headers["x-catalog-version"] === undefined, "không expose thì không thấy phiên bản");
  check(get("version-exposed").modelView.headers["x-catalog-version"] === "v1", "expose phiên bản");
  const missing = get("missing");
  check(!missing.preflightPlanned && missing.actualRequestPlanned, "GET đơn giản đi đến kiểm tra phản hồi");
  check(missing.prediction === "rejected" && missing.modelView === null, "thiếu chia sẻ không có view");
  const denied = get("preflight-denied");
  check(denied.preflightPlanned && !denied.actualRequestPlanned, "dừng sau preflight");
  const allowed = get("preflight-ok");
  check(allowed.preflightPlanned && allowed.modelView.ok, "hai bước đều đạt");
  const late = get("actual-missing");
  check(late.actualRequestPlanned && late.prediction === "rejected", "preflight đạt chưa đủ");
  const http = get("http503");
  check(http.prediction === "fulfilled" && http.modelView.status === 503, "HTTP 503 có phản hồi");
  check(interpretModel(http).items.length === 0, "không dựng danh mục từ lỗi HTTP");
  const mode = get("same-origin-only");
  check(!mode.preflightPlanned && !mode.actualRequestPlanned, "mode chặn đích khác origin");
  const opaque = get("opaque200");
  check(opaque.modelView.type === "opaque" && opaque.modelView.status === 0, "opaque status 0");
  check(!opaque.modelView.ok && opaque.modelView.bodyText === null, "opaque không lộ body");
  check(Object.keys(opaque.modelView.headers).length === 0, "opaque không lộ header");
  check(JSON.stringify(opaque.modelView) === JSON.stringify(get("opaque503").modelView), "không phân biệt status nội bộ từ view");
  check(interpretModel(opaque).items.length === 0, "không dựng danh mục từ opaque");
  check(get("local-no-cors").modelView.type === "basic", "no-cors cùng origin không phải opaque ở fixture");
  let unknownRejected = false;
  try { readScenario("khong-co"); } catch (error) { unknownRejected = error instanceof RangeError; }
  check(unknownRejected, "từ chối mã lạ");
  let cloneRejected = false;
  try { predict({ ...readScenario("shared") }); }
  catch (error) { cloneRejected = error instanceof TypeError; }
  check(cloneRejected, "không nhận object cấu hình ngoài fixture");
  check(SCENARIOS.every(item => predict(item).evidence === "OFFLINE_MODEL_ONLY"), "mọi kết quả mang nhãn mô hình");
  return { passed, evidence: "OFFLINE_MODEL_ONLY", networkCalls: 0 };
}

const select = document.getElementById("scenario");
const runButton = document.getElementById("run");
const checkButton = document.getElementById("check");
const statusLine = document.getElementById("status");
const output = document.getElementById("output");
const message = document.getElementById("message");
const list = document.getElementById("items");
for (const scenario of SCENARIOS) {
  const option = document.createElement("option");
  option.value = scenario.id;
  option.textContent = scenario.label;
  select.append(option);
}
function renderResult() {
  list.replaceChildren();
  try {
    const result = predict(readScenario(select.value));
    const display = interpretModel(result);
    output.textContent = JSON.stringify(result, null, 2);
    message.textContent = display.message;
    for (const item of display.items) {
      const li = document.createElement("li");
      li.textContent = item.name + " — " + item.price + " đồng";
      list.append(li);
    }
    statusLine.textContent = "Đã tính bằng mô hình; không có request mạng.";
  } catch {
    output.textContent = "Không thể tính fixture được chọn.";
    message.textContent = "Không có danh mục.";
    statusLine.textContent = "Dừng ở kiểm tra đầu vào mô hình.";
  }
}
runButton.addEventListener("click", renderResult);
checkButton.addEventListener("click", () => {
  try {
    const report = runModelChecks();
    statusLine.textContent = report.passed + " điều kiện mô hình đạt; chưa kiểm thử CORS gốc.";
  } catch (error) {
    statusLine.textContent = error instanceof Error ? error.message : "Tự kiểm không đạt.";
  }
});
renderResult();
</script>
</body>
</html>
```

### 7.2. Các hành trình cần đối chiếu

Mỗi lần chọn kịch bản, bấm **Tính dự đoán**. Việc chỉ đổi select không tự tính; danh mục/kết quả cũ được thay khi bấm nút. Không dùng kết quả đang hiện cho một lựa chọn mới chưa tính.

| Chọn | Dự đoán chính | Danh mục trên giao diện sau khi bấm |
| --- | --- | --- |
| 02 | Fulfilled; type cors; status 200 | Bút bi và Vở ô ly |
| 03 | Rejected ở kiểm tra phản hồi của mô hình; không preflight | Trống, thông báo chưa có phản hồi đọc được |
| 04 | Fulfilled nhưng status 503, ok false | Trống, thông báo HTTP 503 |
| 05 | Có preflight; GET được chia sẻ | Hai sản phẩm |
| 06 | Dừng sau preflight; không lên kế hoạch GET | Trống |
| 07 | Có preflight và GET, nhưng không có modelView | Trống |
| 09 rồi 10 | Hai modelView opaque giống nhau | Đều trống; không đoán HTTP nội bộ từ status 0 |
| 11 | Basic dù mode no-cors trong fixture cùng origin | Hai sản phẩm |
| 12 so với 02 | Chỉ 12 có x-catalog-version trong modelView | Cùng hai sản phẩm; khác quyền đọc metadata |
| 13 | Không CORS preflight vì cùng origin | Hai sản phẩm |

Dữ kiện “fixture nội bộ 200/503” xuất hiện ở nhãn để người học biết tác giả đã đặt hai đầu vào khác nhau. Nó **không phải thông tin mà opaque response thật tiết lộ**. Khi đối chiếu 09 và 10, chỉ so sánh `modelView`, không dùng nhãn kịch bản để tuyên bố đã đọc được HTTP nội bộ.

### 7.3. Vì sao chương trình được chia như vậy?

**Danh sách đóng thay vì ô URL:** bài cần kiểm tra suy luận, không cần gửi request. `readScenario()` từ chối mã lạ, còn `predict()` chỉ nhận đúng object trong `SCENARIOS`. Việc nhận diện object là ranh giới của fixture, không phải kỹ thuật phân quyền cho ứng dụng thực.

**Kế hoạch tách khỏi quan sát:** `preflightPlanned` và `actualRequestPlanned` chỉ là bước trong mô hình. Một kết quả “planned: true” không có nghĩa request đã rời máy, được nhận hay hoàn thành trên một dịch vụ. Phân biệt này ngăn bài vô tình tạo bằng chứng mạng giả.

**Không trả Response giả:** một object với `type: "opaque"` không thể thay cho đối tượng gốc do nền tảng tạo. Tên `modelView` và nhãn `OFFLINE_MODEL_ONLY` tránh làm người đọc hiểu nhầm rằng test thuần JavaScript đã xác nhận thực thi CORS. Không có hàm gửi nào được gọi.

**Không render chỉ dựa vào fulfilled:** `interpretModel()` còn xét opacity, HTTP, loại nội dung và cấu trúc. Mỗi nhánh không đạt trả mảng trống. `list.replaceChildren()` xóa kết quả cũ trước lần tính tiếp để không hiển thị danh mục thành công cũ bên cạnh thông báo lỗi mới.

**CSP là lớp giới hạn bổ sung của trang mẫu:** `connect-src 'none'` thể hiện ý định không kết nối, nhưng bài vẫn không chứa lời gọi mạng ngay cả khi bỏ qua CSP. Việc thấy một meta CSP không phải kiểm chứng độc lập rằng toàn bộ môi trường không thể truy cập mạng.

**Mọi nội dung hiển thị bằng text:** ví dụ dùng `textContent`, không ghép tên sản phẩm hay kết quả JSON thành HTML. Nó không cần tài nguyên bên ngoài, bộ nhớ bền vững, cookie, Service Worker hay quyền đặc biệt.

## 8. Kiểm thử cái gì, chưa kiểm thử cái gì?

Nút **Tự kiểm mô hình** chạy 23 điều kiện của `runModelChecks()`. Nó kiểm tra các nhánh và bất biến do chính bài quy ước: lỗi mode, hai bước preflight/GET, HTTP khác quyền chia sẻ, opacity và đầu vào đóng. Nếu sửa hàm, hãy chạy lại và đối chiếu điều kiện bị sai.

Kết quả 23 điều kiện đạt không chứng minh mã mô phỏng trùng hoàn toàn với Fetch Standard. Đặc biệt, chương trình không triển khai thuật toán safelist đầy đủ, phân vùng cache, redirect, chính sách tài nguyên khác, tín hiệu hủy, luồng body, ràng buộc cookie hay quyết định của một engine thật.

| Lớp bằng chứng | Có thể kết luận | Không thể kết luận |
| --- | --- | --- |
| Tính origin bằng `URL` | Chuỗi HTTP(S) đã được chuẩn hóa như kết quả in ra | Tài nguyên ở URL tồn tại hoặc truy cập được |
| Unit test hàm mô hình | Hàm trả kết quả đúng bảng fixture đã định | Trình duyệt thực thi CORS đúng như test |
| Kiểm tra cú pháp script | Mã có thể parse trong môi trường kiểm tra | DOM, bàn phím và đọc màn hình đều hoạt động |
| Mở trang HTML và thao tác thủ công | Giao diện trên môi trường vừa thử hoạt động ở các bước vừa làm | Đã thử native preflight, transport hoặc mọi trình duyệt |
| Test Response trong Node | Một số API Response hoạt động theo runtime đó | CORS origin-policy trong cửa sổ trình duyệt đã được kiểm tra |

Bài này không báo cáo đã chạy native CORS/preflight, network, bàn phím hay công nghệ hỗ trợ. Đó là các hạng mục **chưa kiểm thử**, không phải lỗi đã xác nhận và cũng không phải tính năng đã đạt.

Khi ghi kết quả học tập, dùng câu cụ thể: “Ở mô hình offline, kịch bản 06 không lên kế hoạch GET.” Tránh câu “Trình duyệt đã chặn GET của dịch vụ”, vì không có dịch vụ nào được gọi.

## 9. Đọc vấn đề tích hợp mà không đoán vượt bằng chứng

Trong một dự án đã được cho phép kiểm thử, phân chia trách nhiệm trước khi sửa cấu hình. Giao diện cần biết origin trang, tài nguyên dự kiến, method/header theo hợp đồng, nhu cầu đọc body và nhu cầu metadata. Chủ sở hữu dịch vụ xác nhận chính sách chia sẻ cho tài nguyên đó. Chỉ thay đổi một giả định sau khi hai phía đã thống nhất ý nghĩa.

Bài học từ các ca offline có thể chuyển thành câu hỏi trao đổi:

- “Cần JSON đọc được hay chỉ một tài nguyên nhúng?” Danh mục của bài cần JSON đọc được.
- “Header riêng có thật sự là một phần hợp đồng?” Đừng thêm header không cần thiết rồi quên điều kiện đi kèm.
- “Quyền chia sẻ có áp dụng cả phản hồi lỗi không?” Một 503 đọc được khác một lần fetch bị từ chối mà không có status.
- “Mã đang cần đọc header nào?” Phiên bản danh mục và body là hai nhu cầu riêng.
- “Kết luận này đến từ log mô hình, object Response hay quan sát trình duyệt?” Ba lớp đó không thay thế nhau.

Không đổi mode để làm biến mất dấu hiệu lỗi khi chưa hiểu mục tiêu dữ liệu. Cũng không đưa token, cookie, URL riêng hoặc nguyên response body vào bản mô tả sự cố. Ví dụ trong bài chỉ dùng dữ kiện công khai hư cấu.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể trong phạm vi bài |
| --- | --- | --- |
| Không có OPTIONS nên bỏ qua CORS | GET có thể không cần preflight; quyền chia sẻ phản hồi vẫn quyết định dữ liệu đọc được | Đối chiếu 02/03: cùng không preflight nhưng chỉ 02 có view; ghi hai câu hỏi riêng |
| Preflight đạt nên dựng danh mục ngay | GET còn kiểm tra chia sẻ, HTTP và dữ liệu; kết quả có thể vẫn không dùng được | Đối chiếu 05/07/04; chỉ gọi render danh mục sau khi `interpretModel()` trả items hợp lệ |
| Dùng no-cors để lấy JSON cần đọc | View cross-origin opaque không cung cấp body thực, danh mục không thể được dựng từ đó | Giữ items rỗng ở 09; giữ yêu cầu sản phẩm cần phản hồi chia sẻ đọc được thay vì đổi mode để che lỗi |
| Đặt thông báo “HTTP 0” từ opaque | 0 là giá trị ở bề mặt lọc, không phải mã dịch vụ; suy luận tình trạng máy chủ sẽ sai | So sánh view 09/10 và dùng nhãn “không quan sát được HTTP nội bộ” |
| Báo chắc chắn dịch vụ chưa nhận gì khi CORS lỗi | Có nhánh mô hình đã lên kế hoạch GET trước bước chia sẻ, nhưng đó cũng chưa phải bằng chứng lưu lượng | Ở 03/07 chỉ báo không có view đọc được; tách planned của mô hình khỏi kết luận gửi/nhận thật |
| Chỉ dùng catch để xử lý mọi HTTP 4xx/5xx | HTTP lỗi đọc được vẫn có thể fulfilled nên danh mục thành công cũ có thể bị giữ lại | Ở 04, xét view.ok rồi trả thông báo HTTP 503 và items rỗng như `interpretModel()` |
| Dùng Allow-Headers thay cho Expose-Headers | Chấp thuận header gửi lên không cấp quyền đọc metadata phản hồi | Tách hai trường của mô tả chính sách; đối chiếu profile tagged 05 với phiên bản exposed 12 |
| Báo browser CORS đã đạt vì model test đạt | Test chạy thuật toán do tác giả viết; bỏ sót thực thi nền tảng và điều kiện môi trường | Ghi “23 điều kiện mô hình đạt”; để native browser/preflight/transport là chưa kiểm thử |
| Cho rằng thấy header ở một công cụ thì JS đọc được | CORS có bề mặt header lọc riêng; giao diện có thể phụ thuộc metadata không quan sát được | Đối chiếu 02/12; xử lý trường phiên bản vắng mặt thay vì giả định luôn có |
| Giữ danh mục cũ cạnh lỗi của lần tính mới | State lần thành công trước chưa bị xóa, dễ bị hiểu là dữ liệu mới | Giữ `list.replaceChildren()` đầu mỗi lượt tính; kiểm chứng 02 → 03 từ 2 mục về 0 mục |

## Bài thực hành

Làm trên bản sao HTML riêng; mỗi bài bắt đầu từ bản gốc. Không đổi danh sách đích, không thêm gọi mạng, không thêm tài khoản hoặc cơ chế kết nối. Các bài dưới kiểm tra suy luận và trạng thái giao diện, không kiểm thử chính sách trình duyệt.

### Bài 1: Ba câu hỏi khác nhau

Dùng các kịch bản 03, 04 và 09. Với từng ca, ghi: (a) có modelView không, (b) có biết HTTP thực từ bề mặt mô hình không, (c) có dựng được danh mục không. Phải giải thích vì sao câu (b) không trả cùng đáp án cho cả ba ca.

### Bài 2: Một nhãn kết quả không gây hiểu nhầm

Bổ sung sau phần JSON một dòng `summary` bằng hàm thuần, không sửa `predict()`. Kết quả phải là:

- `modelView === null`: “Dự đoán không có phản hồi đọc được”.
- `type === "opaque"`: “Dự đoán không quan sát được HTTP nội bộ”.
- Trường hợp còn lại: “Dự đoán đọc được HTTP ” kèm status.

Không dùng `status === 0` làm điều kiện đầu tiên, vì trước đó có thể không có modelView. Kiểm thử với 03, 04, 09 và 02.

### Bài 3: Xóa dữ liệu cũ đúng thời điểm

Thực hiện 02 → 06 → 12 → 04, mỗi lần đều bấm tính. Ghi số mục danh sách sau từng bước và nội dung thông báo cuối. Sau đó chỉ thay đổi select sang 02 nhưng **chưa** bấm nút: kết quả hiện tại thuộc lượt nào? Đề xuất một dòng giao diện làm rõ “đang hiển thị kết quả của kịch bản nào” mà không tự gửi request.

### Bài 4: Mở rộng kiểm tra bất biến của mô hình

Viết một hàm trả số kết quả đáp ứng từng điều kiện sau, lặp đúng 13 fixture gốc:

1. `prediction === "rejected"` thì `modelView === null`.
2. View opaque thì status bằng 0, ok false, không có header và bodyText null.
3. Danh sách mà `interpretModel()` trả về không rỗng thì prediction fulfilled, view không opaque và ok true.

Hàm phải ném lỗi nếu một điều kiện bị vi phạm, không chỉ đếm rồi in. Không chuyển hàm thành công cụ kiểm tra một URL ngoài bài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:** 03 không có modelView, nên không đọc được HTTP từ kết quả dự đoán bị từ chối. 04 có view cors với 503, nên biết mã trong bề mặt mô hình nhưng không dựng danh mục. 09 có view opaque nhưng không biết HTTP nội bộ từ view ấy. Cả ba đều không dựng danh mục; lý do không giống nhau.

**Bài 2:** Đặt hàm sau cạnh các hàm thuần. Nó nhận object mô hình, không dùng cho Response gốc:

```js
function summarizePrediction(result) {
  if (result.modelView === null) {
    return "Dự đoán không có phản hồi đọc được";
  }
  if (result.modelView.type === "opaque") {
    return "Dự đoán không quan sát được HTTP nội bộ";
  }
  return "Dự đoán đọc được HTTP " + result.modelView.status;
}
```

Trong `renderResult()`, có thể thêm `summary` vào object được đưa vào `JSON.stringify`, hoặc tạo một phần tử văn bản riêng. Đừng thay `modelView` thành một Response tự dựng. Bốn kết quả mong đợi lần lượt là không có phản hồi đọc được, đọc được HTTP 503, không quan sát được HTTP nội bộ, đọc được HTTP 200.

Thay riêng phép gán `output.textContent` trong `renderResult()` bằng đoạn sau để thực sự đưa dòng tóm tắt vào phần JSON, sau khi đã thêm hàm trên cạnh các hàm thuần:

```js
output.textContent = JSON.stringify({
  ...result,
  summary: summarizePrediction(result)
}, null, 2);
```

Bốn phép đối chiếu cụ thể cho hàm thuần:

```js
const summaryCases = [
  ["missing", "Dự đoán không có phản hồi đọc được"],
  ["http503", "Dự đoán đọc được HTTP 503"],
  ["opaque200", "Dự đoán không quan sát được HTTP nội bộ"],
  ["shared", "Dự đoán đọc được HTTP 200"]
];
for (const [id, expected] of summaryCases) {
  const actual = summarizePrediction(predict(readScenario(id)));
  if (actual !== expected) throw new Error("Sai tóm tắt: " + id);
}
```

**Bài 3:** Số mục là 2 → 0 → 2 → 0. Cuối cùng thông báo HTTP 503. Chỉ thay select không tính lại nên kết quả vẫn thuộc lượt 04. Một cách làm rõ là lưu `scenario.label` của lượt vừa tính và đưa vào `statusLine.textContent`; khi select đổi thì nhắc “Lựa chọn đã đổi; bấm Tính để thay kết quả”. Nếu muốn tự tính khi đổi select, phải sửa mô tả hành vi tương ứng và vẫn chỉ tính hàm offline, không thêm transport.

Một thay đổi cụ thể cho nhãn: trong nhánh thành công của `renderResult()`, thay dòng gán thông báo “Đã tính…” bằng dòng dưới. `select.value` tại thời điểm tính được đọc đồng bộ; không có tác vụ mạng bất đồng bộ xen giữa.

```js
statusLine.textContent = "Đang hiển thị: " + readScenario(select.value).label
  + ". Kết quả mô hình, không có request mạng.";
```

Nếu muốn nhắc ngay khi lựa chọn đổi mà vẫn giữ nhãn kết quả cũ, thêm đoạn sau **sau lời gọi `renderResult();` cuối script**. `shownLabel` ghi lại đúng lần vừa bấm tính; sự kiện đổi lựa chọn không gọi `predict()` và không thay danh sách.

```js
let shownLabel = readScenario(select.value).label;
runButton.addEventListener("click", () => {
  shownLabel = readScenario(select.value).label;
});
select.addEventListener("change", () => {
  statusLine.textContent = "Lựa chọn đã đổi; bấm Tính để thay kết quả. "
    + "Kết quả đang hiển thị thuộc: " + shownLabel + ".";
});
```

Thứ tự listener quan trọng: listener `renderResult` gốc đã được đăng ký trước, listener mới chỉ lưu nhãn của cùng lượt chọn. Phạm vi đề chỉ dùng 13 option gốc; không coi cách lưu nhãn này là một bộ điều khiển giao diện tổng quát.

**Bài 4:** Một đáp án dùng ngay các hàm và hằng trong script:

```js
function checkAllInvariants() {
  const counts = { total: 0, rejected: 0, opaque: 0, rendered: 0 };
  const require = (condition, note) => {
    if (!condition) throw new Error(note);
  };
  for (const scenario of SCENARIOS) {
    const result = predict(scenario);
    const view = result.modelView;
    const display = interpretModel(result);
    counts.total += 1;
    if (result.prediction === "rejected") {
      counts.rejected += 1;
      require(view === null, "Rejected có view: " + scenario.id);
    }
    if (view && view.type === "opaque") {
      counts.opaque += 1;
      require(view.status === 0 && view.ok === false
        && Object.keys(view.headers).length === 0 && view.bodyText === null,
        "Opaque lộ dữ liệu: " + scenario.id);
    }
    if (display.items.length > 0) {
      counts.rendered += 1;
      require(result.prediction === "fulfilled" && view !== null
        && view.type !== "opaque" && view.ok === true,
        "Render sai điều kiện: " + scenario.id);
    }
  }
  return counts;
}
// Kỳ vọng: { total: 13, rejected: 4, opaque: 2, rendered: 6 }.
```

Hàm kiểm tra tính nhất quán của các fixture và chính sách render. Nó không chứng minh browser CORS và không xác nhận dịch vụ có tồn tại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai URL chỉ khác path/query vẫn có thể cùng origin, còn đổi port có thể làm khác origin?
2. Vì sao không thấy OPTIONS trong một quan sát chưa đủ để kết luận cơ chế CORS không tham gia?
3. `Access-Control-Allow-Headers` và `Access-Control-Expose-Headers` phục vụ hai nhu cầu nào của hai phía?
4. Tại sao mã không nên biến mọi `TypeError` từ fetch thành thông báo chắc chắn “máy chủ cấu hình CORS sai”?
5. Vì sao một object mô hình chứa `type: "opaque"` không thay thế được bằng chứng từ `Response` gốc?
6. Nếu bản HTML mở từ `file:` vẫn tính được bảng dự đoán, điều đó có chứng minh các tệp cục bộ được quyền đọc lẫn nhau không?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Với các URL HTTPS thông thường của bài, origin dùng scheme/host/port sau chuẩn hóa, không dùng path/query. Cổng mặc định 443 được chuẩn hóa tương ứng; 8443 là cổng khác. Phép tính URL không chứng minh có kết nối.
2. Có yêu cầu không cần preflight; cũng có lần kiểm tra phù hợp đã được lưu trong preflight cache. Phải tách “không quan sát thấy OPTIONS” khỏi “không có kiểm tra chia sẻ phản hồi”.
3. Allow-Headers thuộc chấp thuận header của request chính ở preflight; Expose-Headers chỉ định metadata phản hồi bổ sung mà mã được đọc. Expose phiên bản không cho phép gửi header tùy ý; cho phép gửi header cũng không tự expose phản hồi.
4. Một tín hiệu lỗi chung có nhiều nguyên nhân khả dĩ. Mã chỉ biết lần fetch không đưa lại phản hồi đọc được theo đường xử lý đó; muốn quy nguyên nhân phải có bằng chứng được phép quan sát, không đoán status/body bị ẩn.
5. Nó là dữ liệu tác giả tự dựng và không thực thi bộ lọc nền tảng. Test của `predict()` xác nhận hợp đồng mô hình, không xác nhận browser transport hay quyền đọc dữ liệu thật.
6. Không. Demo luôn tính với `CLIENT_ORIGIN` giả định và dữ kiện nhúng, không đọc tệp khác hay dựa vào origin thật của `file:`. Kết luận về quyền đọc tệp nằm ngoài bằng chứng của bài.

</details>

## Checklist trước khi xuất bản

- [ ] Dùng `URL.origin` cho so sánh HTTPS trong bài; không dùng tiền tố hay tên thương hiệu.
- [ ] Giữ đúng 13 fixture và hai đích hư cấu; không thêm ô URL hoặc thao tác gửi mạng.
- [ ] Ghi rõ GET chỉ đọc, credentials omit, không redirect và cache preflight giả định trống.
- [ ] Giải thích được vì sao profile tagged khác plain khi cross-origin, nhưng không phải thuật toán safelist tổng quát.
- [ ] Phân biệt preflight bị từ chối với phản hồi GET không chia sẻ; cả hai không có modelView.
- [ ] Đối chiếu 04: fulfilled và HTTP 503 vẫn không dựng danh mục.
- [ ] Đối chiếu 09/10: hai view opaque giống nhau, không suy ra HTTP/body nội bộ.
- [ ] Đối chiếu 02/12: phiên bản header chỉ xuất hiện ở view được quy ước expose.
- [ ] Chạy 02 → 06 → 12 → 04 và kiểm tra số mục 2 → 0 → 2 → 0, không giữ dữ liệu thành công cũ.
- [ ] Nút tự kiểm trả 23 điều kiện mô hình đạt; không đổi tên thành kết quả native CORS.
- [ ] Mọi kết quả/giải thích tiếp tục dùng text, không chèn dữ liệu vào HTML.
- [ ] Báo riêng native browser/preflight/transport, bàn phím và công nghệ hỗ trợ là chưa kiểm thử nếu chưa có phép thử thực tế.

## Chốt lại mô hình tư duy

Khi xây dựng trang đọc API, đừng bắt đầu từ “thêm tùy chọn nào để hết lỗi”. Bắt đầu từ quyền sở hữu tài nguyên, origin, nhu cầu đọc dữ liệu và hợp đồng đã thống nhất. Sau đó mới phân biệt preflight, kiểm tra chia sẻ phản hồi, HTTP và xử lý body.

Trong bài, đủ bằng chứng để dựng danh mục chỉ xuất hiện ở các fixture có **view đọc được, HTTP phù hợp và dữ liệu đúng hợp đồng**. Fulfilled không đứng một mình, status 0 không phải mã HTTP nội bộ, và `no-cors` không tạo quyền đọc. Đây là ba nguyên tắc giúp tránh biến một lỗi tích hợp rõ ràng thành một kết quả trông có vẻ thành công nhưng không dùng được.

## Tài liệu tham khảo

- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): định nghĩa CORS protocol, preflight và filtered response; là chuẩn đối chiếu, không phải thuật toán đầy đủ của mô hình trong bài.
- [MDN: CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): giải thích request cần/không cần preflight và giới hạn của thông tin lỗi cung cấp cho script.
- [MDN: Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin): phân biệt origin bằng scheme/host/port, cùng các trường hợp opaque origin.
- [MDN: Request.mode](https://developer.mozilla.org/en-US/docs/Web/API/Request/mode) và [Response.type](https://developer.mozilla.org/en-US/docs/Web/API/Response/type): tách mode của yêu cầu khỏi kiểu phản hồi quan sát được.
- [MDN: Preflight request](https://developer.mozilla.org/en-US/docs/Glossary/Preflight_request): ai tạo preflight và cache nào lưu kết quả.
- [MDN: Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Headers) và [Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Expose-Headers): phân biệt quyền gửi request header với quyền đọc response header.
- [MDN: Window.fetch](https://developer.mozilla.org/en-US/docs/Web/API/Window/fetch): phân biệt phản hồi HTTP lỗi với Promise bị từ chối.
