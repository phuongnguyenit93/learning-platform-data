# Thiết kế trạng thái loading, empty, success và error

> **Trọng tâm bài học:** Thiết kế loading, empty, success và error như những lời khẳng định khác nhau về một lượt đọc và ảnh chụp đầu vào cụ thể. **Nguyên tắc cốt lõi:** Chỉ cho kết quả đúng chủ sở hữu chuyển trạng thái, không biến lỗi thành danh sách rỗng và không dùng biểu hiện thị giác thay cho dữ kiện.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách `idle` khỏi `empty` và định nghĩa điều kiện đi vào từng trạng thái.
- Dùng một nhãn trạng thái thay vì phối hợp nhiều cờ độc lập.
- Chỉ chuyển sang `success` hoặc `empty` sau khi dữ liệu qua kiểm tra hợp đồng.
- Gắn kết quả với ảnh chụp đầu vào và mã lượt, không để kết quả cũ ghi đè lượt mới.
- Thiết kế thông báo, hành động thử lại và hủy mà không làm mất ý nghĩa trạng thái.
- Phân biệt kiểm thử reducer/controller với kiểm thử trình duyệt và công nghệ hỗ trợ.

Một danh sách trống không nói được ứng dụng **chưa tải**, **đang tải**, **đã tải nhưng không có mục nào**, hay **không tải được**. Nếu bốn tình huống đều chỉ để lại khoảng trắng, người dùng phải đoán. Nếu mã dùng ba biến `isLoading`, `hasError`, `items` mà không có quy tắc chung, chính người viết cũng phải đoán tổ hợp nào hợp lệ.

Bài này xây một mô hình trạng thái nhỏ, rồi nối mô hình với một trang danh mục chạy hoàn toàn ngoại tuyến. Danh mục chỉ có dữ liệu hư cấu trong bộ nhớ; không gọi API thật, không đọc cookie, không lưu vào bộ nhớ bền vững. Mục tiêu là làm rõ **giao diện đang khẳng định điều gì về lượt đọc hiện tại**, không mô phỏng đầy đủ một hệ thống mạng.

## Bối cảnh và kiến thức cần có

Bạn cần biết object, mảng, Promise, `async/await`, sự kiện DOM và cách tạo một `Response` nhỏ. Chưa cần thư viện giao diện hay công cụ đóng gói.

## 1. Đặt tên cho điều người dùng có thể biết

### 1.1. Bốn trạng thái kết quả chưa đủ cho thời điểm bắt đầu

Với danh mục được tải khi người dùng yêu cầu, trang còn có một thời điểm **chưa có lượt đọc nào**. Bài dùng năm trạng thái:

| Nhãn | Ý nghĩa trong hợp đồng của bài | Điều giao diện không được ngụ ý |
| --- | --- | --- |
| `idle` | Chưa tải, hoặc người dùng vừa dừng lượt hiện tại | Đã kiểm tra và không có dữ liệu |
| `loading` | Một lượt đọc cụ thể đang chờ kết quả hợp lệ | Đã có kết quả mới |
| `empty` | Lượt đọc thành công, dữ liệu hợp lệ và số mục sau lọc bằng 0 | Có lỗi hoặc người dùng chưa làm gì |
| `success` | Lượt đọc thành công, dữ liệu hợp lệ và có ít nhất một mục | Mọi dữ liệu trên dịch vụ luôn còn mới |
| `error` | Lượt đọc hiện tại không hoàn tất theo hợp đồng | Chắc chắn thiết bị mất Internet |

Tên trạng thái là lựa chọn thiết kế của ứng dụng, không phải năm trạng thái có sẵn của Fetch. Một Promise chỉ có pending, fulfilled hoặc rejected; một Promise fulfilled vẫn có thể đưa về phản hồi HTTP không phù hợp hoặc dữ liệu sai hợp đồng.

Ví dụ, `Response` có status 503 không tự làm Promise của native `fetch` bị reject. Ứng dụng phải tự quyết định đó có phải kết quả chấp nhận được hay không. Trong bài, danh mục chỉ chấp nhận status 200, loại nội dung JSON và cấu trúc dữ liệu đã định nghĩa. [WHATWG Fetch: fetch method](https://fetch.spec.whatwg.org/#dom-global-fetch), [Response class](https://fetch.spec.whatwg.org/#response-class).

### 1.2. Empty là một kết luận, không phải giá trị mặc định của mảng

Giả sử `items = []` ngay khi trang khởi tạo. Mảng đó chỉ là giá trị khởi tạo trong JavaScript; nó không chứng minh dữ liệu ngoài trang rỗng.

Tương tự, không được bắt mọi lỗi rồi trả `[]`:

```js
// Mất thông tin: lỗi và kết quả hợp lệ rỗng trở nên không phân biệt được.
async function loadBadly(readCatalog) {
  try {
    return await readCatalog();
  } catch {
    return [];
  }
}
```

Một giao diện hiển thị “Không tìm thấy khóa học” từ kết quả này có thể đang che lỗi phân tích JSON. Sửa ở mô hình: kết quả rỗng hợp lệ phải đi theo nhánh thành công; lỗi phải giữ một nhánh riêng.

### 1.3. Không dùng lượng nội dung để thay cho trạng thái

`items.length === 0` không đủ để quyết định toàn bộ giao diện. “Không có mục” là một thuộc tính của **kết quả đã được xác nhận**, còn `loading` mô tả **công việc đang diễn ra**.

Trong sản phẩm giữ dữ liệu cũ khi tải lại, hoàn toàn có thể có danh sách hiện hữu và một lượt làm mới đang chờ. Khi đó cần mô hình khác, chẳng hạn `{ kind: "refreshing", previous: ... }`. Không nên nén nó vào cùng nhãn `success` rồi bật spinner ở một góc mà không giải thích dữ liệu thuộc lượt nào.

Bản nền tảng ở đây chọn **xóa kết quả cũ ngay khi bắt đầu lượt mới**. Lựa chọn này làm quy tắc đơn giản và minh bạch; không phải lựa chọn tốt nhất cho mọi sản phẩm.

## 2. Từ cờ rời rạc đến một trạng thái có hình dạng rõ

### 2.1. Những tổ hợp không nên tồn tại

Ba cờ boolean tạo ra tám tổ hợp ngay cả trước khi xét dữ liệu. Các tổ hợp như `isLoading = true` và `hasError = true` có thể mang ý nghĩa nào đó trong một thiết kế phức tạp, nhưng phải được định nghĩa. Nếu không, chúng thường chỉ là dấu vết của lần chạy trước chưa dọn.

Bài dùng một object có trường phân biệt `kind`:

```js
const examples = [
  { kind: "idle", message: "Chưa tải danh mục." },
  { kind: "loading", id: 1, snapshot: { query: "", scenario: "catalog" } },
  { kind: "empty", id: 1, snapshot: { query: "xyz", scenario: "catalog" } },
  {
    kind: "success",
    id: 2,
    snapshot: { query: "", scenario: "catalog" },
    rows: [{ id: "dom", title: "DOM căn bản" }]
  },
  {
    kind: "error",
    id: 3,
    snapshot: { query: "", scenario: "http-error" },
    code: "HTTP"
  }
];
```

Đây là ví dụ hình dạng dữ liệu, chưa phải toàn bộ mã chạy của trang. Trong demo, object và các hàng được đóng băng để tránh sửa vô tình; dữ liệu từ transport còn phải qua validator.

### 2.2. Bất biến của mô hình

Một **bất biến** là điều phải đúng sau mọi chuyển trạng thái được chấp nhận:

1. Chỉ có một `kind` hiện hành.
2. Chỉ `success` giữ mảng hàng không rỗng để hiển thị.
3. `empty` chỉ đến từ mảng hợp lệ có độ dài 0.
4. `error` có mã thông báo công khai, không có danh sách thành công cũ.
5. `loading`, `empty`, `success` và `error` đều gắn với một mã lượt và ảnh chụp đầu vào.
6. Kết quả chỉ được nhận khi mã lượt khớp lượt đang `loading`.
7. Hủy theo yêu cầu người dùng quay về `idle` với lời giải thích, không giả thành lỗi mạng.

Đây là quy tắc của bài, không phải bảo đảm do `Object.freeze` hay HTML tự cung cấp. Đóng băng object không kiểm chứng đúng sai về nghiệp vụ; reducer, controller và kiểm thử cùng bảo vệ quy tắc.

### 2.3. Ảnh chụp đầu vào khác ô nhập hiện tại

Người dùng có thể nhập “DOM”, bấm tải, rồi sửa ô thành “Sự kiện” trong khi chờ. Kết quả đang về vẫn thuộc “DOM”.

Vì vậy, một lượt giữ `snapshot` bất biến gồm `query` đã chuẩn hóa và `scenario` đã chọn. Phần mô tả kết quả đọc từ snapshot, không đọc lại giá trị hiện tại của ô nhập.

Nút **Thử lại bộ lọc vừa lỗi** cũng dùng snapshot của lỗi. Nếu người dùng muốn áp dụng giá trị mới trong form, họ bấm **Tải theo biểu mẫu**. Hai hành động khác nhau được đặt tên khác nhau.

## 3. Vẽ đường đi trước khi vẽ spinner

Bảng dưới mô tả chuyển trạng thái trong demo:

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái sau |
| --- | --- | --- | --- |
| Bất kỳ | `START` | Đầu vào đã chuẩn hóa, mã lượt mới | `loading` |
| `loading` | `RESOLVE` | Đúng mã lượt, mảng hợp lệ có mục | `success` |
| `loading` | `RESOLVE` | Đúng mã lượt, mảng hợp lệ rỗng | `empty` |
| `loading` | `REJECT` | Đúng mã lượt | `error` |
| `loading` | `CANCEL` | Đúng mã lượt | `idle` |
| Bất kỳ | Sự kiện kết thúc của lượt cũ | Mã không khớp hoặc không còn loading | Giữ nguyên |

Một reducer thuần nhận trạng thái và sự kiện, trả trạng thái mới. Nó không gọi DOM, không tạo timer và không hủy tác vụ. Nhờ đó, có thể đối chiếu bảng mà không cần mở trang.

Controller làm phần còn lại: tạo mã lượt, yêu cầu hủy lượt trước, gọi dịch vụ, rồi gửi sự kiện kết thúc. Renderer chỉ biến **trạng thái được chấp nhận** thành nội dung nhìn thấy.

Điểm cần chú ý là quyền hiển thị kết quả và việc dừng công việc là hai việc khác nhau. `AbortController` yêu cầu công việc hợp tác dừng; kiểm tra danh tính lượt ngăn kết quả không còn thuộc giao diện được commit. Không dùng một cơ chế để giả định thay cho cơ chế kia.

### Sơ đồ quyền chuyển trạng thái

Sơ đồ mô tả hợp đồng ứng dụng của bài, không phải các trạng thái do Fetch cung cấp. START hợp lệ thay lượt hiện hành; kết quả của lượt không còn chủ sở hữu bị bỏ qua trước khi renderer nhận dữ kiện.

```mermaid
flowchart TD
    A["Submit hoặc thử lại snapshot lỗi"] --> B{"Đầu vào hợp lệ?"}
    B -->|Không| C["Báo validation, giữ lượt đang chạy"]
    B -->|Có| D["Yêu cầu hủy lượt trước, tạo mã mới"]
    D --> E["Loading gắn snapshot, xóa rows cũ"]
    E --> F{"Kết quả hoặc yêu cầu dừng?"}
    F -->|Dừng| G["Bỏ quyền current, yêu cầu abort"]
    G --> H["Idle có thông báo đã dừng"]
    F -->|Kết quả| I{"Job còn là current?"}
    I -->|Không| J["Không publish kết quả cũ"]
    I -->|Có| K["Gửi terminal event đúng mã"]
    K --> L{"Reader trả mảng hợp lệ?"}
    L -->|Có| M{"Có hàng sau lọc?"}
    M -->|Có| N["Success giữ rows"]
    M -->|Không| O["Empty, không có rows thành công cũ"]
    L -->|Lỗi| P["Error với mã công khai"]
    N --> Q["Renderer đọc state đã chấp nhận"]
    O --> Q
    P --> Q
    H --> Q
```

Nhánh lỗi của reader chỉ giữ lớp lỗi công khai đã biết. Nếu chính renderer ném lỗi, đó là lỗi nội bộ ở đường publish, không phải bằng chứng transport lỗi; controller không đưa lỗi đó quay vào nhánh REJECT của lượt đọc.

## 4. Thiết kế thông báo và thao tác đi cùng trạng thái

### 4.1. Nội dung có thể hành động được

| Trạng thái | Thông báo mẫu | Hành động |
| --- | --- | --- |
| Idle ban đầu | “Chưa tải danh mục.” | Nhập bộ lọc và tải |
| Loading | “Đang đọc danh mục cho bộ lọc …” | Chờ, gửi bộ lọc mới hoặc dừng |
| Empty | “Đã đọc xong; không có mục khớp …” | Đổi bộ lọc hoặc ca |
| Success | “Đã đọc xong 3 mục …” | Đọc kết quả hoặc tải bộ lọc khác |
| Error | “Lượt đọc không hoàn tất theo hợp đồng HTTP.” | Thử lại snapshot, hoặc đổi ca |
| Idle sau dừng | “Đã dừng lượt hiện tại.” | Bắt đầu lượt khác |

Không đổi “Không có kết quả” thành “Có lỗi” chỉ vì người dùng không thích kết quả. Không hứa “Thử lại sẽ thành công”. Trong fixture cố định của bài, thử lại `http-error` vẫn lỗi; muốn kiểm tra phục hồi, chọn `catalog` và bắt đầu lượt mới.

### 4.2. Thông báo không nên chỉ là màu hoặc chuyển tiêu điểm

Thông báo trạng thái cần có chữ. Spinner hoặc màu đỏ chỉ là hỗ trợ thị giác. Demo giữ sẵn một phần tử `role="status"` rồi cập nhật nội dung của nó; không tự chuyển focus vào đó sau mỗi thay đổi.

WAI-ARIA 1.2 quy định `status` có giá trị ngầm định `aria-live="polite"` và `aria-atomic="true"`. Kỹ thuật ARIA22 của W3C minh họa việc dùng role này cho thông báo trạng thái mà không buộc người dùng chuyển focus. Điều đó **không chứng minh** mọi tổ hợp trình duyệt và trình đọc màn hình sẽ đọc demo đúng kỳ vọng; cần thử thực tế. [WAI-ARIA: status](https://www.w3.org/TR/wai-aria-1.2/#status), [W3C ARIA22](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22).

Vùng kết quả có `aria-busy` trong lúc chờ. Phần tử status nằm **ngoài** vùng đó để thông báo bắt đầu tải không bị đặt trong chính vùng còn bận. `aria-busy` là thông tin về cập nhật, không khóa nút hay hủy Promise. [WAI-ARIA: aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy).

### 4.3. Giữ hành động ổn định

Các nút tồn tại từ đầu; renderer chỉ thay `disabled` theo mô hình. Trang không tạo rồi xóa nút thử lại khi người dùng đang thao tác. Form vẫn nhận đầu vào trong lúc tải để có thể bắt đầu lượt mới.

Dù vậy, thay `disabled` hoặc thay danh sách vẫn cần kiểm tra bằng bàn phím trong trình duyệt mục tiêu. Không suy ra hành vi focus chỉ từ việc phần tử giữ nguyên trong cây DOM. Thuộc tính `disabled` có hành vi HTML riêng; nó không tương đương việc thêm một lớp CSS trông mờ. [WHATWG HTML: form controls disabled](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#enabling-and-disabling-form-controls:-the-disabled-attribute).

## 5. Hợp đồng của danh mục thực hành

Demo chỉ dùng tám mã ca có sẵn. Không có ô URL, tài khoản hoặc đầu vào header.

| Ca | Dữ kiện sau thời gian chờ giả lập | Kết quả mong đợi với bộ lọc rỗng |
| --- | --- | --- |
| `catalog` | JSON đúng, ba khóa học | Success, 3 mục |
| `empty` | JSON đúng, `items: []` | Empty |
| `http-error` | Response 503 | Error, mã HTTP |
| `bad-json` | Response 200 nhưng JSON sai cú pháp | Error, mã FORMAT |
| `bad-shape` | Response 200, JSON hợp lệ nhưng sai schema | Error, mã FORMAT |
| `wrong-type` | Response 200, loại nội dung văn bản | Error, mã FORMAT |
| `transport-error` | Adapter giả lập reject | Error, mã TRANSPORT |
| `slow` | Cùng dữ liệu catalog, chờ lâu hơn | Loading rồi Success, trừ khi bị thay hoặc dừng |

Ca bình thường dùng timer 600 ms, ca chậm dùng 2200 ms. Đây là số đặt cho bài để quan sát; timer thực không hứa callback chạy đúng thời điểm. Không dùng thời lượng này để suy ra đặc tính mạng hay hiệu năng.

Schema rất nhỏ: object chứa `items` là mảng tối đa 12 hàng; mỗi hàng có `id` không trùng theo mẫu cố định và `title` không rỗng, tối đa 80 code unit. Query sau trim tối đa 40 code unit. Bộ lọc không bỏ dấu; “DOM” và “dom” khớp trong dữ liệu này, còn gõ không dấu không được hứa sẽ khớp tên có dấu.

## 6. Ví dụ hoàn chỉnh: một tệp HTML, không gọi mạng

**Hành trình nghiệm thu đầu-cuối:** mở bản HTML gốc, giữ query rỗng và chọn `catalog`: sau START phải thấy Loading, busy true và không có hàng cũ; sau reader hoàn tất là Success với đúng DOM căn bản, Sự kiện trong trình duyệt, Biểu mẫu và dữ liệu. Sau đó tải query `không-tồn-tại` với cùng ca để nhận Empty; tải `bad-shape` để nhận Error/FORMAT chứ không phải Empty; cuối cùng tải `catalog`/query rỗng để phục hồi ba mục.

**Nhánh biên riêng:** bắt đầu `slow`/query DOM, rồi bắt đầu `catalog`/query Sự kiện. Chỉ lượt sau còn quyền công bố kết quả. Các mốc timer bên dưới là dữ kiện quan sát của fixture, không phải thời hạn mạng hoặc bằng chứng browser đã được thử.

Lưu toàn bộ khối dưới thành `catalog-state.html` rồi mở bằng trình duyệt hiện đại có `Response` và `AbortController`. Không cần cài thư viện hay chạy dịch vụ. CSP thể hiện ý định không kết nối, nhưng việc có meta CSP không phải bằng chứng độc lập rằng môi trường trình duyệt đã được kiểm thử.

Fieldset bắt đầu ở trạng thái disabled và chỉ mở sau khi JavaScript gắn xong handler. Khi JavaScript không chạy, form không cung cấp một đường gửi thay thế ngoài ý muốn. Nút kiểm tra mô hình chạy bộ kiểm tra riêng trong bộ nhớ, không thay dữ liệu của lượt đang hiển thị.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'none'">
  <title>Danh mục ngoại tuyến: trạng thái rõ ràng</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
           font: 1rem/1.55 system-ui, sans-serif; color: #18212b; background: #fff; }
    fieldset { padding: 1rem; border: 1px solid #687684; }
    label { display: block; margin-top: .7rem; }
    input, select, button { font: inherit; max-width: 100%; }
    input { width: 24rem; }
    button { margin: .8rem .3rem 0 0; padding: .45rem .65rem; }
    :focus-visible { outline: 3px solid #154ba5; outline-offset: 3px; }
    [hidden] { display: none !important; }
    #status { border-left: .3rem solid #31588d; padding: .6rem .8rem; }
    #validation, #error-note { color: #8b1b16; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f1f4f7; padding: 1rem; }
    li { padding: .25rem 0; }
  </style>
</head>
<body>
  <h1>Danh mục khóa học ngoại tuyến</h1>
  <p>Mọi kết quả là dữ liệu nhúng. Không có yêu cầu mạng hoặc dữ liệu tài khoản.</p>
  <noscript>Ví dụ cần JavaScript; các điều khiển chưa được bật.</noscript>

  <form id="catalog-form">
    <fieldset id="controls" disabled>
      <legend>Chọn đầu vào cho lượt đọc</legend>
      <label for="query">Từ khóa, có thể để trống</label>
      <input id="query" type="text" maxlength="40" aria-describedby="query-note validation">
      <p id="query-note">Tối đa 40 code unit sau khi bỏ khoảng trắng hai đầu; không bỏ dấu.</p>
      <label for="scenario">Ca ngoại tuyến</label>
      <select id="scenario">
        <option value="catalog">Danh mục hợp lệ</option>
        <option value="empty">Danh mục hợp lệ rỗng</option>
        <option value="http-error">HTTP 503 giả lập</option>
        <option value="bad-json">JSON sai cú pháp</option>
        <option value="bad-shape">JSON sai cấu trúc</option>
        <option value="wrong-type">Sai loại nội dung</option>
        <option value="transport-error">Adapter reject</option>
        <option value="slow">Danh mục hợp lệ chậm</option>
      </select>
      <button type="submit">Tải theo biểu mẫu</button>
      <button id="cancel" type="button" disabled>Dừng lượt hiện tại</button>
      <button id="retry" type="button" disabled>Thử lại bộ lọc vừa lỗi</button>
      <p id="validation"></p>
    </fieldset>
  </form>

  <p id="status" role="status" aria-atomic="true">Chưa tải danh mục.</p>
  <section id="results" aria-labelledby="results-title" aria-busy="false">
    <h2 id="results-title">Kết quả của lượt được chấp nhận</h2>
    <p id="selection">Chưa có bộ lọc đã thực hiện.</p>
    <p id="error-note" hidden></p>
    <ul id="catalog"></ul>
  </section>
  <details>
    <summary>Xem mô hình trạng thái để học</summary>
    <pre id="model"></pre>
  </details>
  <button id="check" type="button" disabled>Kiểm tra mô hình trong bộ nhớ</button>
  <p id="check-report"></p>

  <script>
    "use strict";

    const SCENARIOS = Object.freeze([
      "catalog", "empty", "http-error", "bad-json",
      "bad-shape", "wrong-type", "transport-error", "slow"
    ]);
    const CATALOG = Object.freeze([
      Object.freeze({ id: "dom", title: "DOM căn bản" }),
      Object.freeze({ id: "events", title: "Sự kiện trong trình duyệt" }),
      Object.freeze({ id: "forms", title: "Biểu mẫu và dữ liệu" })
    ]);
    const MESSAGES = Object.freeze({
      HTTP: "Lượt đọc không hoàn tất theo hợp đồng HTTP.",
      FORMAT: "Dữ liệu nhận được không đúng hợp đồng danh mục.",
      TRANSPORT: "Adapter giả lập không cung cấp được phản hồi trong lượt này.",
      UNKNOWN: "Lượt đọc không hoàn tất; chưa xác định được lớp lỗi."
    });

    class CatalogError extends Error {
      constructor(code) {
        super(code);
        this.name = "CatalogError";
        this.code = code;
      }
    }

    function makeSnapshot(raw) {
      if (!raw || typeof raw.query !== "string") throw new TypeError("QUERY");
      const query = raw.query.trim();
      if (query.length > 40 || !SCENARIOS.includes(raw.scenario)) {
        throw new TypeError("INPUT");
      }
      return Object.freeze({ query, scenario: raw.scenario });
    }

    function normalizeRows(value) {
      if (!value || typeof value !== "object" || !Array.isArray(value.items)
          || value.items.length > 12) {
        throw new CatalogError("FORMAT");
      }
      const ids = new Set();
      const rows = value.items.map(item => {
        if (!item || typeof item !== "object"
            || typeof item.id !== "string"
            || !/^[a-z][a-z0-9-]{0,15}$/.test(item.id)
            || ids.has(item.id)
            || typeof item.title !== "string"
            || item.title.trim().length === 0
            || item.title.length > 80) {
          throw new CatalogError("FORMAT");
        }
        ids.add(item.id);
        return Object.freeze({ id: item.id, title: item.title });
      });
      return Object.freeze(rows);
    }

    function pause(ms, signal) {
      if (signal.aborted) return Promise.reject(signal.reason);
      return new Promise((resolve, reject) => {
        const cleanup = () => signal.removeEventListener("abort", onAbort);
        const onAbort = () => {
          clearTimeout(timer);
          cleanup();
          reject(signal.reason);
        };
        const timer = setTimeout(() => {
          cleanup();
          resolve();
        }, ms);
        signal.addEventListener("abort", onAbort, { once: true });
      });
    }

    async function offlineTransport(snapshot, { signal }) {
      await pause(snapshot.scenario === "slow" ? 2200 : 600, signal);
      if (signal.aborted) throw signal.reason;
      if (snapshot.scenario === "transport-error") {
        throw new TypeError("OFFLINE_FIXTURE_REJECTION");
      }
      if (snapshot.scenario === "http-error") {
        return new Response("{}", { status: 503,
          headers: { "Content-Type": "application/json" } });
      }
      if (snapshot.scenario === "wrong-type") {
        return new Response("Danh mục bằng văn bản", { status: 200,
          headers: { "Content-Type": "text/plain; charset=utf-8" } });
      }
      const body = snapshot.scenario === "bad-json" ? "{"
        : snapshot.scenario === "bad-shape" ? '{"items":null}'
        : JSON.stringify({ items: snapshot.scenario === "empty" ? [] : CATALOG });
      return new Response(body, { status: 200,
        headers: { "Content-Type": "application/json; charset=utf-8" } });
    }

    function createReader(transport) {
      return async function readCatalog(snapshot, { signal }) {
        let response;
        try {
          response = await transport(snapshot, { signal });
        } catch (error) {
          if (signal.aborted) throw signal.reason;
          throw new CatalogError("TRANSPORT");
        }
        if (signal.aborted) throw signal.reason;
        if (response.status !== 200) throw new CatalogError("HTTP");
        const mediaType = (response.headers.get("Content-Type") || "")
          .split(";")[0].trim().toLowerCase();
        if (mediaType !== "application/json") throw new CatalogError("FORMAT");
        let value;
        try {
          value = await response.json();
        } catch (error) {
          if (signal.aborted) throw signal.reason;
          throw new CatalogError("FORMAT");
        }
        if (signal.aborted) throw signal.reason;
        const rows = normalizeRows(value);
        const needle = snapshot.query.toLocaleLowerCase("vi");
        return Object.freeze(rows.filter(row =>
          row.title.toLocaleLowerCase("vi").includes(needle)));
      };
    }

    const initialState = () => Object.freeze({
      kind: "idle", message: "Chưa tải danh mục."
    });

    function reduce(state, event) {
      if (event.type === "START") {
        return Object.freeze({
          kind: "loading", id: event.id, snapshot: event.snapshot
        });
      }
      if (state.kind !== "loading" || event.id !== state.id) return state;
      if (event.type === "RESOLVE") {
        if (!Array.isArray(event.rows)) throw new TypeError("ROWS");
        return event.rows.length === 0
          ? Object.freeze({ kind: "empty", id: state.id, snapshot: state.snapshot })
          : Object.freeze({ kind: "success", id: state.id,
              snapshot: state.snapshot, rows: event.rows });
      }
      if (event.type === "REJECT") {
        return Object.freeze({ kind: "error", id: state.id,
          snapshot: state.snapshot, code: event.code });
      }
      if (event.type === "CANCEL") {
        return Object.freeze({ kind: "idle", message: "Đã dừng lượt hiện tại." });
      }
      return state;
    }

    function publicCode(error) {
      return error instanceof CatalogError
        && Object.hasOwn(MESSAGES, error.code) ? error.code : "UNKNOWN";
    }

    function createController(read, publish) {
      let state = initialState();
      let sequence = 0;
      let current = null;

      function emit(event) {
        const next = reduce(state, event);
        if (next !== state) {
          state = next;
          publish(state);
        }
      }

      async function run(job) {
        let outcome;
        try {
          const rows = await read(job.snapshot, { signal: job.controller.signal });
          outcome = { type: "RESOLVE", id: job.id, rows };
        } catch (error) {
          outcome = job.controller.signal.aborted
            ? { type: "CANCEL", id: job.id }
            : { type: "REJECT", id: job.id, code: publicCode(error) };
        }
        // Chặn commit cũ, kể cả khi read không hợp tác với abort.
        if (current !== job) return state;
        current = null;
        // publish ở ngoài try đọc: lỗi renderer không bị đổi thành lỗi API.
        emit(outcome);
        return state;
      }

      function start(raw) {
        // Đầu vào sai không hủy lượt hợp lệ đang chạy.
        const snapshot = makeSnapshot(raw);
        if (current) current.controller.abort();
        const job = {
          id: ++sequence, snapshot, controller: new AbortController()
        };
        current = job;
        emit({ type: "START", id: job.id, snapshot });
        return run(job);
      }

      function stop() {
        if (!current) return false;
        const job = current;
        current = null;
        job.controller.abort();
        emit({ type: "CANCEL", id: job.id });
        return true;
      }

      function retry() {
        return state.kind === "error" ? start(state.snapshot) : null;
      }

      publish(state);
      return Object.freeze({ start, stop, retry, getState: () => state });
    }

    const form = document.getElementById("catalog-form");
    const queryInput = document.getElementById("query");
    const scenarioInput = document.getElementById("scenario");
    const cancelButton = document.getElementById("cancel");
    const retryButton = document.getElementById("retry");
    const status = document.getElementById("status");
    const results = document.getElementById("results");
    const list = document.getElementById("catalog");
    const selection = document.getElementById("selection");
    const errorNote = document.getElementById("error-note");
    const validation = document.getElementById("validation");
    const model = document.getElementById("model");

    function render(state) {
      results.setAttribute("aria-busy", "true");
      list.replaceChildren();
      errorNote.hidden = state.kind !== "error";
      errorNote.textContent = "";
      cancelButton.disabled = state.kind !== "loading";
      retryButton.disabled = state.kind !== "error";
      const filter = state.snapshot
        ? (state.snapshot.query === "" ? "(để trống)" : state.snapshot.query)
        : "";
      selection.textContent = state.snapshot
        ? "Bộ lọc đã thực hiện: " + filter + " | Ca: " + state.snapshot.scenario
        : "Chưa có bộ lọc đã thực hiện.";

      let message;
      switch (state.kind) {
        case "idle":
          message = state.message;
          break;
        case "loading":
          message = "Đang đọc danh mục cho bộ lọc " + filter + ".";
          break;
        case "empty":
          message = "Đã đọc xong; không có mục khớp bộ lọc " + filter + ".";
          break;
        case "success":
          for (const row of state.rows) {
            const li = document.createElement("li");
            li.textContent = row.title;
            list.append(li);
          }
          message = "Đã đọc xong " + state.rows.length
            + " mục cho bộ lọc " + filter + ".";
          break;
        case "error":
          message = MESSAGES[state.code] + " Có thể thử lại bộ lọc vừa lỗi hoặc chọn ca khác.";
          errorNote.textContent = "Mã của lượt hiện tại: " + state.code
            + ". Thử lại dùng ảnh chụp đầu vào trên, không lấy giá trị vừa sửa trong form.";
          break;
        default:
          throw new TypeError("STATE");
      }
      results.setAttribute("aria-busy", String(state.kind === "loading"));
      status.textContent = message;
      model.textContent = JSON.stringify(state, null, 2);
    }

    const app = createController(createReader(offlineTransport), render);

    function observe(promise) {
      if (promise) promise.catch(() => {
        validation.textContent =
          "Có lỗi nội bộ ở phần giao diện; hãy mở lại bản demo và kiểm tra mã.";
      });
    }

    form.addEventListener("submit", event => {
      event.preventDefault();
      validation.textContent = "";
      try {
        observe(app.start({
          query: queryInput.value, scenario: scenarioInput.value
        }));
      } catch {
        validation.textContent = "Bộ lọc không hợp lệ: kiểm tra độ dài và ca đã chọn.";
      }
    });
    cancelButton.addEventListener("click", () => app.stop());
    retryButton.addEventListener("click", () => {
      validation.textContent = "";
      observe(app.retry());
    });

    async function runModelChecks() {
      let passed = 0;
      const check = (condition, label) => {
        if (!condition) throw new Error("MODEL_CHECK: " + label);
        passed++;
      };
      const snap = makeSnapshot({ query: " DOM ", scenario: "catalog" });
      const rows = normalizeRows({ items: [{ id: "dom", title: "DOM căn bản" }] });
      const idle = initialState();
      const loading = reduce(idle, { type: "START", id: 1, snapshot: snap });
      check(idle.kind === "idle", "ban đầu");
      check(snap.query === "DOM", "trim");
      check(Object.isFrozen(snap), "snapshot");
      check(loading.kind === "loading" && !("rows" in loading), "loading sạch");
      check(reduce(loading, { type: "RESOLVE", id: 1, rows }).kind === "success", "có mục");
      check(reduce(loading, { type: "RESOLVE", id: 1, rows: [] }).kind === "empty", "rỗng");
      check(reduce(loading, { type: "REJECT", id: 1, code: "HTTP" }).kind === "error", "lỗi");
      check(reduce(loading, { type: "CANCEL", id: 1 }).kind === "idle", "dừng");
      check(reduce(loading, { type: "RESOLVE", id: 0, rows }) === loading, "sai mã");
      check(reduce(idle, { type: "RESOLVE", id: 1, rows }) === idle, "không có lượt");
      check(Object.isFrozen(loading), "state bất biến");
      const second = reduce(loading, { type: "START", id: 2, snapshot: snap });
      check(reduce(second, { type: "REJECT", id: 1, code: "HTTP" }) === second, "lỗi cũ");

      function deferred() {
        let resolve;
        const promise = new Promise(done => { resolve = done; });
        return { promise, resolve };
      }
      const old = deferred();
      const latest = deferred();
      const received = [];
      const c = createController(snapshot =>
        snapshot.query === "cũ" ? old.promise : latest.promise,
        state => received.push(state));
      const firstRun = c.start({ query: "cũ", scenario: "catalog" });
      const lastRun = c.start({ query: "mới", scenario: "catalog" });
      latest.resolve(rows);
      await lastRun;
      check(c.getState().kind === "success", "mới hoàn tất");
      check(c.getState().snapshot.query === "mới", "đúng snapshot");
      const before = received.length;
      old.resolve(Object.freeze([]));
      await firstRun;
      check(received.length === before, "cũ không publish");
      check(c.getState().kind === "success", "không bị cũ đổi empty");

      const pending = deferred();
      const stopped = createController(() => pending.promise, () => {});
      const pendingRun = stopped.start({ query: "", scenario: "catalog" });
      check(stopped.stop() === true, "dừng có lượt");
      check(stopped.getState().kind === "idle", "idle ngay khi dừng");
      pending.resolve(rows);
      await pendingRun;
      check(stopped.getState().kind === "idle", "xong muộn sau dừng");
      check(stopped.stop() === false, "dừng khi không có lượt");
      check(stopped.retry() === null, "không retry ngoài error");
      return { passed };
    }

    const checkButton = document.getElementById("check");
    checkButton.addEventListener("click", async () => {
      checkButton.disabled = true;
      const report = document.getElementById("check-report");
      report.textContent = "Đang kiểm tra mô hình riêng trong bộ nhớ.";
      try {
        report.textContent = "Mô hình PASS: " + (await runModelChecks()).passed
          + " điều kiện. Không phải kiểm thử trình duyệt hoặc mạng.";
      } catch {
        report.textContent = "Mô hình FAIL: kiểm tra lại bản mã đã sao chép.";
      } finally {
        checkButton.disabled = false;
      }
    });

    document.getElementById("controls").disabled = false;
    checkButton.disabled = false;
  </script>
</body>
</html>
```

### 6.1. Vì sao có cả kiểm tra current và kiểm tra id?

Controller giữ `current` để kiểm tra quyền commit của job thực tế. Reducer kiểm tra `id` để bảo vệ chuyển trạng thái khi nhận sự kiện không còn phù hợp.

Hai tầng có trách nhiệm khác nhau. Trong kiểm thử mô hình, có thể cấp cho controller một hàm đọc không hợp tác với abort. Hàm đó vẫn có thể resolve, nhưng không còn quyền publish. Trong một kiểm thử reducer riêng, có thể đưa trực tiếp sự kiện cũ vào để xác nhận mô hình giữ nguyên.

Không diễn giải điều này thành “hủy luôn dừng mọi công việc”. Demo có adapter hợp tác hủy timer; kiểm thử deferred chứng minh thêm rằng quyền hiển thị không phụ thuộc hoàn toàn vào sự hợp tác đó.

### 6.2. Vì sao không đặt isLoading=false trong finally?

`finally` vẫn hữu ích cho dọn tài nguyên thuộc một job. Vấn đề là **sửa trạng thái dùng chung mà không kiểm tra chủ sở hữu**.

Nếu A bị thay bởi B, rồi `finally` của A tắt cờ loading, giao diện sẽ nói B đã xong khi B còn chờ. Demo không có cờ loading dùng chung cần tắt. Một sự kiện kết thúc chỉ có hiệu lực với job hiện hành, và trạng thái kết thúc tự quyết định aria-busy.

Timer thuộc `pause` được dọn bởi chính `pause` khi resolve hoặc abort. Vòng đời tài nguyên và vòng đời hiển thị không bị gộp vào một dòng gán.

### 6.3. Vì sao không chỉ dùng disabled để tránh đua?

Trong demo, người dùng được phép tải bộ lọc khác trong lúc chờ. Ngay cả khi một sản phẩm chọn khóa nút gửi, mã vẫn có thể được gọi từ hành động khác hoặc một tác vụ nền.

`disabled` là quyết định thao tác giao diện; mã lượt và quyền commit là quy tắc dữ liệu. Không dùng giao diện mờ đi làm bằng chứng rằng không thể có kết quả cũ.

### 6.4. Vì sao lỗi renderer không được gọi là lỗi API?

Trong `run`, chỉ phần đọc nằm trong `try/catch` phân loại kết quả. `emit(outcome)` chạy sau khối đó. Nếu renderer có lỗi lập trình, không biến nó thành thông báo TRANSPORT rồi hướng người dùng thử lại yêu cầu.

`observe` chỉ chặn rejection cuối cùng thành thông báo “lỗi nội bộ ở phần giao diện” trong bản demo. Nó không tự sửa lỗi, không chuyển mô hình sang success và không xác định nguyên nhân mạng.

Tương tự, validation của form là lỗi đầu vào phía client. Nó không tạo một lượt đọc thất bại, cũng không hủy lượt hợp lệ đang chạy. Điều này có thể kiểm thử bằng cách gọi `start` với query quá dài trong khi một deferred hợp lệ còn chờ.

### 6.5. Vì sao hợp đồng HTTP chỉ nhận 200?

Đây là endpoint danh mục giả định trả một biểu diễn JSON đầy đủ. Status 204 không được tự đổi thành danh sách rỗng vì “đều không có gì”. Status 304 cũng không phải một JSON mới để đọc trực tiếp trong hợp đồng này.

Nếu API thật định nghĩa 204 là kết quả danh mục trống, có thể viết nhánh rõ ràng trong adapter và kiểm thử nó. Điều không nên làm là để renderer tự đoán từ status. Hợp đồng dữ liệu phải được quyết định trước khi trả về mảng hàng.

## 7. Chạy thử bằng các hành trình có kết quả đối chiếu

Mỗi hành trình bắt đầu từ trạng thái đã nêu; không cộng dồn kết luận về việc đã kiểm thử trình duyệt nếu bạn mới chạy hàm JavaScript.

### 7.1. Thành công, rỗng và phục hồi

1. Mở lại trang. Chưa bấm tải: status là “Chưa tải danh mục”, danh sách trống nhưng **không phải Empty**.
2. Giữ query rỗng, chọn `catalog`, bấm tải. Trong lúc chờ: kind loading, busy true, không có hàng thành công cũ.
3. Khi xong: kind success, ba tên được hiển thị, busy false, nút dừng disabled.
4. Nhập `không-tồn-tại` với cùng ca rồi tải. Khi xong: kind empty và không còn ba hàng cũ.
5. Xóa query rồi tải lại. Khi xong: ba hàng trở lại.

Ca `empty` với query rỗng cũng tạo Empty, nhưng bằng dữ liệu nguồn rỗng. Ca catalog với query không khớp tạo Empty sau lọc. Trong hợp đồng nhỏ này, cùng một thông báo là đủ; một sản phẩm khác có thể phân biệt hai lý do để đưa gợi ý chính xác hơn.

### 7.2. Lỗi không được hóa thành kết quả rỗng

1. Từ Success, chọn `bad-json` rồi tải.
2. Ngay khi bắt đầu, danh sách cũ bị xóa.
3. Khi xong, kind error, mã FORMAT, không hiển thị “không tìm thấy”.
4. Bấm thử lại: dùng lại snapshot `bad-json`, tiếp tục Error như fixture đã định nghĩa.
5. Chọn `catalog` và bấm tải theo biểu mẫu: giao diện có thể trở lại Success.

Thử tiếp `bad-shape` và `wrong-type`. Mã công khai cùng là FORMAT vì hành động của người dùng trong lab giống nhau; điều đó không có nghĩa ba nguyên nhân kỹ thuật là một. Nếu cần chẩn đoán nội bộ, thêm dữ kiện có cấu trúc ở lớp dịch vụ, không đưa raw body hay stack trace vào thông báo công khai.

### 7.3. Sửa form không sửa quá khứ

1. Nhập `DOM`, chọn `slow`, tải.
2. Trong lúc chờ, sửa ô thành `Sự kiện` nhưng **chưa bấm tải lại**.
3. Khi xong, danh sách có DOM và phần mô tả vẫn ghi bộ lọc DOM.
4. Bấm tải theo biểu mẫu. Lượt mới lấy giá trị Sự kiện.

Nếu phần mô tả đọc trực tiếp từ ô input, bước 3 có thể gắn nhãn sai cho dữ liệu đúng. Đây là lỗi nhất quán giao diện, không phải lỗi transport.

### 7.4. Lượt mới thay lượt cũ

1. Nhập DOM, chọn slow rồi tải.
2. Đổi thành Sự kiện, chọn catalog rồi tải ngay.
3. Lượt trước được yêu cầu hủy; kết quả được chấp nhận thuộc snapshot mới.
4. Khi trang ổn định, kind success với một mục Sự kiện, không bật lại DOM.
5. Dùng nút kiểm tra mô hình để đối chiếu thêm trường hợp hàm đọc **không** hợp tác abort.

Không dùng việc “một lần bấm đúng” làm bằng chứng cho mọi interleaving. Bộ kiểm tra deferred chủ động quyết định thứ tự hoàn tất để kiểm tra quy tắc; hành trình trình duyệt kiểm tra phần nối với điều khiển thật.

### 7.5. Hủy không phải thất bại của dịch vụ

1. Chọn slow rồi tải.
2. Bấm dừng trước khi ca kết thúc.
3. Giao diện chuyển Idle và báo đã dừng, busy false, không có nút thử lại lỗi.
4. Chờ thêm: kết quả bị hủy không được tự xuất hiện.
5. Tải catalog bình thường để kiểm tra lượt sau còn hoạt động.

Bài không có thao tác ghi nghiệp vụ nên không có thay đổi từ xa để hoàn tác. Trong một ứng dụng thật, việc ngừng chờ phía client không tự bảo đảm thao tác phía dịch vụ chưa xảy ra; đừng chuyển suy luận từ lab đọc danh mục sang giao dịch ghi.

## 8. Kiểm thử theo tầng, không nhận vơ bằng chứng

### 8.1. Mô hình thuần

Bảng chuyển trạng thái cần có kiểm thử cho:

- Mọi đường kết thúc của loading.
- Sự kiện sai mã hoặc đến khi không có lượt đang chờ.
- Một START mới thay loading cũ.
- Success có mục, Empty rỗng hợp lệ, Error không chứa rows cũ.
- Hủy và kết quả về sau hủy.

`runModelChecks` trong HTML trả về số điều kiện đã chạy. Hàm dùng deferred riêng cho hai tình huống controller; không gửi mạng, không chạm model của trang. Nó không thử native form validation, lịch task của browser hay cách trình đọc màn hình phát thông báo.

### 8.2. Hợp đồng dữ liệu và adapter

Kiểm thử reader bằng các Response nhỏ tạo trong bộ nhớ. Nên có status 503, loại nội dung sai, JSON hỏng, schema sai, mảng rỗng và query không khớp. Mục tiêu là bảo đảm mọi lỗi vẫn đi ra như lỗi, không vô tình trả `[]`.

Ví dụ dưới dành cho harness cùng phạm vi với các hàm của HTML. Nó không gọi `offlineTransport` và không tạo timer:

```js
async function checkReaderBoundaries() {
  const snapshot = makeSnapshot({ query: "", scenario: "catalog" });
  const signal = new AbortController().signal;
  let passed = 0;
  const goodReader = createReader(async () => new Response(
    JSON.stringify({ items: [] }),
    { status: 200, headers: { "Content-Type": "application/json" } }
  ));
  const rows = await goodReader(snapshot, { signal });
  if (rows.length !== 0) throw new Error("EMPTY");
  passed++;

  const badReader = createReader(async () => new Response("{",
    { status: 200, headers: { "Content-Type": "application/json" } }));
  try {
    await badReader(snapshot, { signal });
    throw new Error("EXPECTED_FORMAT_ERROR");
  } catch (error) {
    if (!(error instanceof CatalogError) || error.code !== "FORMAT") throw error;
    passed++;
  }
  return { passed };
}
```

Đoạn kiểm tra không khẳng định đã có một request thực. `new Response` tạo đối tượng; nó không kiểm tra DNS, TLS, CORS hay tính sẵn sàng của một dịch vụ. Ngữ nghĩa tạo Response và tiêu thụ body được đối chiếu trong [WHATWG Fetch: Response](https://fetch.spec.whatwg.org/#response-class) và [Body mixin](https://fetch.spec.whatwg.org/#body-mixin).

### 8.3. Renderer và trình duyệt

Một DOM shim có thể kiểm tra renderer đã:

- Dọn rows cũ khi vào Loading hoặc Error.
- Gán busy đúng với kind.
- Bật nút thử lại chỉ ở Error.
- Hiển thị snapshot thay cho input hiện tại.
- Dùng `textContent` cho tên và thông báo.

Nó không chứng minh CSS hiển thị đúng, nút được focus thế nào, Enter gửi form ra sao, hay thông báo được công nghệ hỗ trợ đọc vào lúc nào. Ghi riêng các phần **chưa thử** thay vì điền PASS từ đọc code.

Một phiếu kiểm tra trình duyệt nên nêu engine, phiên bản, cách mở tệp, phương thức nhập và công cụ hỗ trợ đã dùng. Với bàn phím, thử tab qua các điều khiển, gửi lại khi Loading, dừng và thử lại. Với công nghệ hỗ trợ, nghe cả thông báo bắt đầu lẫn kết thúc, kiểm tra không bị đọc lặp gây nhiễu và vẫn xác định được bộ lọc của kết quả.

## Lỗi thường gặp và cách sửa

### Dùng danh sách trống cho mọi tình huống

**Biểu hiện:** lần mở đầu, lúc tải và sau lỗi đều hiện “Không có mục”.

**Nguyên nhân:** renderer chỉ xét độ dài mảng, không xét kind và nguồn gốc dữ liệu.

**Sửa:** đặt nhãn trạng thái làm nguồn quyết định; chỉ vào Empty sau reader trả mảng hợp lệ rỗng.

### Thông báo lỗi mới cạnh dữ liệu cũ không nhãn

**Biểu hiện:** banner lỗi xuất hiện nhưng danh sách thành công trước đó vẫn trông như kết quả vừa tải.

**Nguyên nhân:** cập nhật thông báo mà quên chính sách dữ liệu cũ.

**Sửa:** với chính sách của bài, xóa rows khi START. Nếu muốn giữ dữ liệu cũ, thêm trạng thái hoặc trường freshness rõ ràng và sửa bảng chuyển trạng thái trước.

### Tắt loading từ lượt không còn hiện hành

**Biểu hiện:** spinner biến mất dù lượt mới còn chờ.

**Nguyên nhân:** `finally` của lượt trước sửa một cờ dùng chung.

**Sửa:** chỉ nhận sự kiện kết thúc đúng mã lượt; tài nguyên vẫn được dọn theo chủ sở hữu riêng.

### Bắt mọi lỗi rồi đổ tại mạng

**Biểu hiện:** JSON hỏng hoặc lỗi renderer cũng hiện “Mất Internet”.

**Nguyên nhân:** một catch ôm cả transport, parse, kiểm tra dữ liệu và DOM.

**Sửa:** phân định ranh giới; lời nhắn chỉ nói điều đã biết. Error không phải báo cáo nguyên nhân gốc.

### Thử lại không rõ đầu vào

**Biểu hiện:** người dùng sửa query trong form rồi bấm thử lại, nhưng không biết hệ thống dùng bộ lọc nào.

**Nguyên nhân:** không có snapshot hoặc đặt tên hành động quá chung.

**Sửa:** thử lại dùng snapshot lỗi; tải biểu mẫu dùng giá trị hiện tại; hiển thị ảnh chụp đã thực hiện.

### Hủy thành lỗi đỏ

**Biểu hiện:** bấm dừng theo ý mình lại nhận thông báo “Không thể tải”.

**Nguyên nhân:** xử lý mọi rejection như thất bại dịch vụ.

**Sửa:** phân biệt ý định hủy và kết quả lỗi; quyết định rõ trang quay về Idle hay giữ trạng thái khác.

### Chỉ khóa nút, không kiểm tra quyền commit

**Biểu hiện:** khi thêm đường gọi mới, kết quả cũ bắt đầu ghi đè.

**Nguyên nhân:** giả định trạng thái disabled loại bỏ mọi cạnh tranh.

**Sửa:** quy tắc mã lượt nằm trong controller/reducer, không chỉ ở handler của một nút.

### Live region được tạo sau khi kết quả đã có

**Biểu hiện:** trang nhìn thấy thông báo nhưng hành vi thông báo hỗ trợ không ổn định.

**Nguyên nhân:** tạo mới cả vùng status cùng với nội dung thay vì duy trì một vùng ổn định.

**Sửa:** có status ngay từ HTML và cập nhật nội dung; thử trên tổ hợp browser/AT mục tiêu. Không bảo đảm thứ tự phát chỉ từ cây DOM.

## Bài thực hành

Mỗi bài làm trên một bản sao HTML gốc, không cộng dồn sửa đổi. Chỉ dùng fixture nhúng; không thay transport bằng dịch vụ thật.

### Bài 1. Giải thích một danh sách trống

Từ trang mới mở, thực hiện lần lượt:

1. Chưa bấm gì.
2. Tải slow và quan sát trước khi hoàn tất.
3. Dừng lượt đó.
4. Tải empty và chờ xong.
5. Tải bad-shape và chờ xong.

Ở mỗi bước, ghi kind, busy, trạng thái nút thử lại và lý do danh sách không có hàng. Không chỉ ghi “items bằng 0”.

### Bài 2. Chứng minh snapshot

Nhập DOM, chọn slow và tải. Sửa input thành Sự kiện nhưng chưa tải lại.

- Viết kết quả và nhãn bộ lọc dự kiến.
- Sau khi lượt đó hoàn tất, bấm tải theo biểu mẫu và viết kết quả mới.
- Đề xuất một kiểm thử controller không dùng timer thật để bảo vệ quy tắc snapshot.

### Bài 3. Không coi 204 là Empty theo mặc định

Viết một harness cùng scope tạo reader từ transport luôn trả `new Response(null, { status: 204 })`. Gọi với snapshot hợp lệ và signal chưa hủy.

- Reader trả mảng rỗng hay ném lỗi? Mã nào?
- Khi controller dùng reader đó, kind kết thúc là gì?
- Nếu hợp đồng API sau này quy định 204 là danh mục trống, lớp nào phải đổi và cần thêm hai kiểm thử nào?

Không sửa renderer để đoán từ mã HTTP.

### Bài 4. Bổ sung ngữ cảnh cho kết quả rỗng

Giữ schema nguồn và bộ lọc của bài. Thiết kế một phiên bản reader trả thêm `emptyReason`, phân biệt `source-empty` với `no-match`.

Viết:

- Hợp đồng kết quả mới.
- Dữ kiện cần giữ trước và sau filter.
- Hai thông báo tương ứng.
- Những phần phải cập nhật ở reducer, renderer và kiểm thử để không làm hỏng quy tắc mã lượt.

Không bắt đầu bằng một điều kiện đọc giá trị ô input trong renderer.

### Bài 5. Kiểm thử lần về muộn bị lỗi

Dùng hai deferred: A bắt đầu trước, B bắt đầu sau. Cho B resolve thành một hàng Sự kiện. Sau đó cho A reject một `CatalogError("HTTP")`.

Viết hàm kiểm tra dùng `createController` gốc để xác nhận:

- Kết quả cuối vẫn là Success của B.
- Không có lượt publish mới do A reject.
- Nút thử lại không cần được bật bởi sự kiện của A.

Không dùng timer dài hoặc native request để tạo đua một cách may rủi.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>


### Bài 1

- Chưa bấm: Idle, busy false, retry disabled; chưa có lượt đọc.
- Slow đang chờ: Loading, busy true, retry disabled; chưa có kết quả được chấp nhận.
- Sau dừng: Idle, busy false, retry disabled; công việc không còn quyền commit.
- Empty hoàn tất: Empty, busy false, retry disabled; mảng đúng hợp đồng có 0 hàng.
- Bad-shape hoàn tất: Error, busy false, retry enabled; JSON parse được nhưng schema không hợp lệ.

Trong demo, trạng thái không lưu một mảng rows dùng chung cho cả năm bước. Sự khác nhau là ý nghĩa của kết quả, không phải chỉ là số phần tử.

### Bài 2

Lượt đầu dùng snapshot DOM/slow, nên kết quả có DOM và nhãn vẫn DOM. Việc sửa input chưa phát START mới. Lượt sau lấy Sự kiện/slow nếu bạn chỉ sửa query, hoặc ca khác nếu bạn chủ động đổi select.

Một kiểm thử không timer giữ deferred cho reader, bắt đầu với raw input rồi sửa object raw trước khi resolve. Snapshot được tạo bởi `makeSnapshot` phải vẫn mang query cũ. Không cần mô phỏng bàn phím để kiểm tra tính chất đó; bàn phím là một tầng kiểm thử riêng.

### Bài 3

Reader hiện tại từ chối ngay ở kiểm tra status, ném `CatalogError("HTTP")` và không gọi `json()`. Controller chuyển Error/HTTP. Không có căn cứ tạo Empty từ một response không đáp ứng hợp đồng.

Nếu hợp đồng mới chấp nhận 204, adapter/reader có thể trả một mảng hợp lệ rỗng ở nhánh rõ ràng trước đọc body. Cần kiểm thử 204 đi Empty mà không đọc body, đồng thời 503 vẫn đi Error chứ không bị quy tắc “không body” làm thành Empty.

Đây là harness hoàn chỉnh cho hợp đồng hiện tại, đặt cùng scope với demo. Hai assertions trên state đi cùng một kiểm tra rằng nhánh 204 không đọc body:

```js
async function check204IsNotEmpty() {
  let reads = 0;
  const read = createReader(async () => {
    const response = new Response(null, { status: 204 });
    response.json = async () => { reads++; return { items: [] }; };
    return response;
  });
  const states = [];
  const controller = createController(read, state => states.push(state));
  await controller.start({ query: "", scenario: "catalog" });
  const last = controller.getState();
  if (last.kind !== "error" || last.code !== "HTTP" || reads !== 0
      || states.map(state => state.kind).join(",") !== "idle,loading,error") {
    throw new Error("STATUS_204_CONTRACT");
  }
  return { kind: last.kind, code: last.code, bodyReads: reads };
}
```

Việc thay phương thức `json` trong harness là một spy có kiểm soát, không phải hành vi của một phản hồi HTTP thật. Kiểm tra này xác nhận đường gọi của reader; nó không chứng minh browser đã nhận status 204 từ mạng.


### Bài 4

Một hợp đồng có thể là:

```js
// Các object minh họa kết quả reader, không phải hàm chạy độc lập.
const sourceEmpty = { rows: [], emptyReason: "source-empty" };
const noMatch = { rows: [], emptyReason: "no-match" };
const found = {
  rows: [{ id: "dom", title: "DOM căn bản" }],
  emptyReason: null
};
```

Reader phải kiểm tra schema trước, giữ số hàng nguồn, rồi mới lọc. Nguồn có 0 hàng tạo source-empty; nguồn có hàng nhưng sau lọc không còn tạo no-match. Kết quả có hàng luôn đi cùng reason null.

Thông báo có thể là “Danh mục hiện chưa có khóa học” và “Không có khóa học khớp bộ lọc …”. Reducer nhận payload mới, xác nhận sự nhất quán giữa rows/reason rồi lưu reason chỉ cho Empty; mọi terminal event vẫn cần đúng mã lượt. Renderer chỉ đọc state đã được chấp nhận. Kiểm thử cả hai lý do, Success không reason, schema sai vẫn Error và kết quả cũ không thay reason mới.

Đây là thay đổi hợp đồng xuyên tầng; đổi mỗi câu chữ trong renderer chưa đủ. Nếu sau này phân trang, số hàng của một trang lại không đủ để kết luận toàn bộ danh mục trống.

### Bài 5

Đoạn sau dùng các hàm sẵn có trong cùng scope với demo:

```js
async function checkLateFailure() {
  function deferred() {
    let resolve, reject;
    const promise = new Promise((yes, no) => {
      resolve = yes;
      reject = no;
    });
    return { promise, resolve, reject };
  }
  const a = deferred();
  const b = deferred();
  const states = [];
  const controller = createController(snapshot =>
    snapshot.query === "A" ? a.promise : b.promise,
    state => states.push(state));

  const runA = controller.start({ query: "A", scenario: "catalog" });
  const runB = controller.start({ query: "B", scenario: "catalog" });
  b.resolve(normalizeRows({
    items: [{ id: "events", title: "Sự kiện trong trình duyệt" }]
  }));
  await runB;
  const before = states.length;
  a.reject(new CatalogError("HTTP"));
  await runA;
  const last = controller.getState();
  if (last.kind !== "success" || last.snapshot.query !== "B"
      || last.rows[0].id !== "events" || states.length !== before) {
    throw new Error("LATE_FAILURE_CHANGED_UI");
  }
  return { kind: last.kind, ignoredOldFailure: true };
}
```

A đã có catch trong `run` khi bắt đầu; reject sau đó không trở thành một lỗi chưa được xử lý. Quyền commit không còn nên A không publish. Renderer chỉ bật retry khi nhận state error; không có state error mới từ A để bật nút đó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `idle` và `empty` không nên dùng chung một thông báo dù cả hai đều chưa có hàng hiển thị?
2. Một Promise fulfilled có bảo đảm trạng thái Success trong bài không? Reader còn phải xác nhận những lớp nào?
3. Vì sao dọn timer của lượt A không trao cho A quyền tắt Loading của lượt B?
4. `aria-busy="true"` có tự khóa nút gửi hoặc ngăn kết quả cũ commit không? Cơ chế nào chịu trách nhiệm cho từng việc?
5. Vì sao role status có sẵn trong HTML vẫn chưa đủ để khẳng định demo đã đạt trải nghiệm công nghệ hỗ trợ?
6. Nếu `publish` ném lỗi sau khi reader trả mảng hợp lệ, có nên hiển thị mã TRANSPORT và tự thử lại reader không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Idle nói chưa có kết quả được xác nhận hoặc người dùng đã dừng; Empty nói một lượt đọc hợp lệ đã hoàn tất với không hàng sau lọc. Cùng hình ảnh trống nhưng khác dữ kiện và hành động tiếp theo.
2. Không. Reader kiểm tra status theo hợp đồng, loại nội dung, parse JSON và schema rồi mới lọc; chỉ mảng hợp lệ có hàng tạo Success, còn mảng hợp lệ rỗng tạo Empty.
3. Timer là tài nguyên của A, còn Loading đang mô tả B. Dọn tài nguyên không thay được kiểm tra current/id; terminal event cũ không được sửa state hiện hành.
4. Không. Thuộc tính ARIA mô tả vùng đang cập nhật; thuộc tính HTML disabled điều khiển tương tác gốc của nút, còn controller/reducer kiểm tra quyền commit. Chúng có vai trò khác nhau.
5. Role cung cấp ngữ nghĩa, không phải kết quả thử trên một tổ hợp browser/AT. Cần kiểm tra thông báo bắt đầu/kết thúc, đọc lặp, bộ lọc và hành trình bàn phím thật; DOM shim không quan sát các hành vi ấy.
6. Không. Reader đã hoàn tất, lỗi ở đường publish thuộc lớp giao diện. Tự gọi lại dữ liệu sẽ che lỗi lập trình và không sửa renderer; giữ ranh giới báo lỗi nội bộ thay vì bịa nguyên nhân mạng.

</details>

## Checklist trước khi xuất bản

- [ ] Định nghĩa riêng Idle, Loading, Empty, Success và Error; không lấy độ dài mảng khởi tạo làm bằng chứng đã đọc.
- [ ] Mọi START hợp lệ tạo mã mới và snapshot đã trim; đầu vào sai không hủy lượt hợp lệ đang chạy.
- [ ] Reader chỉ trả rows sau kiểm tra status, media type, JSON và schema; không catch rồi trả mảng rỗng.
- [ ] Success có ít nhất một hàng; Empty đến từ mảng hợp lệ rỗng; Error không giữ rows thành công cũ.
- [ ] Kết quả có đúng current và id mới được publish; thử cả resolve cũ lẫn reject cũ sau lượt mới.
- [ ] Dừng chuyển Idle có lời giải thích ngay, và kết quả đến muộn sau dừng không xuất hiện.
- [ ] Thử lại dùng snapshot của Error; tải theo biểu mẫu mới dùng input hiện tại và hai hành động có nhãn phân biệt.
- [ ] Timer/listener được dọn theo job; không dùng finally cũ sửa cờ Loading của lượt mới.
- [ ] Renderer chỉ đọc state được nhận và dùng textContent; danh sách cũ được dọn theo chính sách khi START.
- [ ] Status tồn tại từ HTML, nằm ngoài vùng busy; busy và disabled khớp kind mà không bị coi là cơ chế hủy.
- [ ] Fixture chỉ có tám ca cố định, không transport mạng, cookie, đích tùy ý hoặc lưu trữ bền vững.
- [ ] Ghi riêng PASS của reducer/Node/DOM shim và NOT_TESTED cho browser, transport, bàn phím, focus, AT nếu chưa thử.

## Kết luận và giới hạn của ví dụ

Một giao diện trạng thái tốt bắt đầu bằng lời hứa có thể kiểm chứng:

- Loading thuộc một lượt và một ảnh chụp đầu vào.
- Empty là kết quả hợp lệ rỗng, không phải nhãn cho mọi khoảng trắng.
- Success chỉ mang dữ liệu đã qua hợp đồng.
- Error giữ đúng mức hiểu biết, không bịa nguyên nhân.
- Hủy và kết quả về muộn không có quyền tùy tiện thay giao diện.

Demo cố ý xóa dữ liệu cũ khi tải, chỉ đọc một danh mục nhỏ và không có phân trang, cache, retry tự động, timeout toàn lượt, theo dõi tiến độ byte hay đồng bộ đa tab. Nếu thêm một khả năng, hãy sửa hợp đồng trạng thái và bảng chuyển trước, rồi mở rộng kiểm thử đúng tầng.

Các hàm trong bộ kiểm tra mô hình dùng Promise/deferred có kiểm soát. Một lần kiểm tra PASS ở đó không xác nhận transport thực, cách browser vẽ khung hình loading, hành vi bàn phím hoặc khả năng tiếp cận. Không đổi các mục chưa thử thành PASS chỉ vì mã có role và label.

## Tài liệu tham khảo

- [WHATWG Fetch — fetch method](https://fetch.spec.whatwg.org/#dom-global-fetch): Promise phản hồi và ranh giới lỗi.
- [WHATWG Fetch — Response và Body](https://fetch.spec.whatwg.org/#response-class): constructor, status, header và đọc body.
- [WHATWG DOM — aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): signal, reason và hợp tác hủy công việc; quyền commit là thiết kế bổ sung của bài.
- [WAI-ARIA 1.2 — status](https://www.w3.org/TR/wai-aria-1.2/#status) và [aria-busy](https://www.w3.org/TR/wai-aria-1.2/#aria-busy): ngữ nghĩa thông báo và vùng đang cập nhật.
- [W3C ARIA22](https://www.w3.org/WAI/WCAG22/Techniques/aria/ARIA22): cách dùng status trong một kỹ thuật hỗ trợ tiêu chí thông báo trạng thái; không phải chứng nhận demo đạt WCAG.
- [WHATWG HTML — disabled form controls](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#enabling-and-disabling-form-controls:-the-disabled-attribute): phân biệt trạng thái tương tác gốc với lớp CSS.
