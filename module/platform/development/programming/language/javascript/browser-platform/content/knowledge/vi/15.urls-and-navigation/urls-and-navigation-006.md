# Đồng bộ bộ lọc, phân trang và trạng thái giao diện với URL

> **Trọng tâm bài học:** Thiết kế một vòng đồng bộ trong đó URL mô tả bộ lọc, trang và cách xem đã được chấp nhận, còn chữ đang gõ vẫn là bản nháp. **Nguyên tắc cốt lõi:** kiểm tra và suy ra trạng thái trước, chỉ công bố kết quả mới sau khi địa chỉ được ghi thành công, và phục hồi lịch sử mà không tạo thêm bước duyệt.

## Mục tiêu học tập

- Phân loại trạng thái đã chấp nhận, bản nháp, dữ liệu nguồn và kết quả suy ra trước khi chọn trường đưa vào URL.
- Thiết kế codec đơn trị cho `q/cat/page/view`, phát hiện khóa lặp hoặc giá trị ngoài miền và kiểm chứng vòng đi/về.
- Tính đúng kết quả bằng thứ tự lọc, đếm, giới hạn trang và cắt lát; phân biệt reset trang do đổi bộ lọc với clamp khi phục hồi.
- Áp dụng push, replace hoặc không ghi theo từng ý định, đồng thời phục hồi URL mà không push ngược vào lịch sử.
- Xử lý lỗi ghi địa chỉ mà không công bố snapshot sai và giữ hoặc thay bản nháp đúng ngữ cảnh.
- Lập bằng chứng kiểm thử riêng cho codec, mô hình controller và trình duyệt/công nghệ hỗ trợ thật.

Một danh sách có ô tìm kiếm, bộ lọc và nút chuyển trang chưa chắc có trạng thái có thể quay lại. Người dùng có thể đang xem nhóm “Biểu mẫu”, trang 2, nhưng sau khi tải lại chỉ còn danh sách mặc định. Một lỗi khác khó chịu hơn: nút Quay lại làm địa chỉ đổi, còn bảng kết quả vẫn giữ nguyên. Cả hai đều xuất phát từ việc chưa xác định ai có quyền quyết định trạng thái đang được hiển thị.

Bài này xây dựng một hợp đồng nhỏ cho danh mục bài học ngoại tuyến. URL biểu diễn trạng thái đã chấp nhận; ô nhập có thể chứa bản nháp chưa áp dụng; danh sách và phân trang là kết quả suy ra từ trạng thái đó cùng một bộ dữ liệu cố định. Mục đích là tạo một vòng đi và về kiểm tra được, không phải viết một router tổng quát hoặc một cơ chế lưu toàn bộ ứng dụng.

## 1. Bối cảnh, kiến thức chuẩn bị và phạm vi

Bạn nên đọc được sự kiện `submit`, `input`, `change`, biết tạo node bằng DOM API và hiểu mảng có thể được lọc rồi cắt một đoạn. Kiến thức về `URL`, `URLSearchParams`, `history.pushState()` và `replaceState()` giúp đọc mã nhanh hơn, nhưng các trách nhiệm quan trọng đều được giải thích lại tại đây.

Sau buổi thực hành, bạn cần tự trả lời được:

- Trường nào cần xuất hiện trong địa chỉ để tải lại hoặc chia sẻ được cùng một góc nhìn?
- Khi bộ lọc đổi, trang hiện tại còn có nghĩa không?
- Bản nháp trong ô nhập có được coi là kết quả đang xem không?
- Lúc nào tạo một mốc mới bằng push, lúc nào sửa mốc hiện hành bằng replace?
- Khi Quay lại hoặc Tiến tới, phần nào được đọc lại và phần nào tuyệt đối không được tạo mốc mới?
- Nếu URL không đúng hợp đồng hoặc trình duyệt không chấp nhận cập nhật lịch sử, giao diện phải nói gì thay vì giả vờ thành công?

Đây là bài về trạng thái JavaScript trong trình duyệt. Không có Fetch, tài khoản, lưu trữ lâu dài, máy chủ dữ liệu hay thư viện giao diện. Mọi tên và bản ghi của lab đều là dữ liệu hư cấu.

## 2. Phân chia trạng thái trước khi viết bộ đồng bộ

Đừng bắt đầu bằng việc gắn `change` vào mọi control rồi ghi toàn bộ chúng vào query. Trước hết, tách các loại dữ liệu:

| Loại | Ví dụ của lab | Nơi quyết định | Có ghi vào URL? |
| --- | --- | --- | --- |
| Trạng thái đã chấp nhận | Từ khóa, nhóm, trang, cách trình bày | Snapshot được đọc hoặc ghi thành công với URL | Có |
| Bản nháp | Chữ đang gõ, nhóm vừa chọn nhưng chưa bấm Áp dụng | Các control của form | Chưa |
| Dữ liệu miền | Danh sách 12 bài cố định | Mảng dữ liệu của ứng dụng | Không |
| Kết quả suy ra | Tổng số khớp, tổng trang, ba dòng của trang | Hàm chọn dữ liệu | Không |
| Trạng thái thao tác | Lỗi History API, thông báo đã phục hồi | Bộ điều phối giao diện | Không |
| Chi tiết tạm thời | Focus đang ở ô nào, đang mở danh sách chọn | Trình duyệt và tác vụ người dùng | Không tự đưa vào URL |

Một URL không cần chứa `total=12`, `totalPages=4` và cả danh sách ID của trang 2. Nếu chúng được suy ra từ cùng dữ liệu, việc ghi lặp sẽ tạo thêm những nguồn sự thật có thể mâu thuẫn. Trong lab, `page=2` là lựa chọn, còn “có bốn trang” là kết quả tính toán.

Chính sách của bài là **chỉ cam kết bộ lọc khi người dùng bấm Áp dụng**. Khi họ gõ, một dòng chữ cho biết đang có bản nháp; kết quả không đổi. Nếu muốn lọc tức thời trong sản phẩm khác, bạn phải thiết kế lại chính sách lịch sử và phản hồi, không chỉ bỏ nút submit.

## 3. Viết schema và chiều đi, chiều về

Lab dành toàn bộ query của trang cho bốn khóa sau. Fragment, đường dẫn và phần còn lại của URL không bị bộ mã hóa sửa.

| Khóa | Ý nghĩa | Mặc định | Miền chấp nhận |
| --- | --- | --- | --- |
| `q` | Từ khóa trong tên bài | Chuỗi rỗng | Chuỗi được trim, tối đa 40 Unicode code point |
| `cat` | Nhóm bài | `all` | `all`, `dom`, `events`, `forms` |
| `page` | Trang yêu cầu, đánh số từ 1 | `1` | Chữ số thập phân từ 1 đến 999, không có số 0 đứng đầu |
| `view` | Cách trình bày | `list` | `list` hoặc `grid` |

Tất cả là trường đơn trị. `page=2&page=3` không được âm thầm chọn giá trị đầu hay cuối. Khóa lạ cũng bị từ chối trong **schema đóng của lab**. Đây là quyết định của ví dụ, không phải quy tắc cho mọi website. Khi tích hợp với chiến dịch, ngôn ngữ hoặc router khác, hãy phân chia namespace và quyền sở hữu query trước; đừng xóa khóa của bên khác bằng cách chép nguyên mã này.

URLSearchParams là danh sách cặp tên/giá trị. Lab dùng `getAll()` để phát hiện lặp, rồi để serializer xử lý mã hóa; không tự ghép dấu `&` vào chữ người dùng. [WHATWG URL: URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams)

Hai chiều của bộ chuyển đổi có nhiệm vụ khác nhau:

```text
URL -> đọc chuỗi -> kiểm tra schema -> trạng thái có kiểu
trạng thái có kiểu + dữ liệu -> trang hiệu lực + kết quả
trạng thái hiệu lực -> serializer ổn định -> URL chuẩn của lab
```

Với trạng thái đã chuẩn hóa, mong muốn là `decode(encode(state))` trả lại cùng ý nghĩa. Không yêu cầu mọi chuỗi đầu vào giữ nguyên byte. Ví dụ `?cat=all&page=1&view=list&q=` và query rỗng có cùng ý nghĩa trong lab; serializer chọn query rỗng làm dạng gọn.

### Trang hợp lệ về cú pháp nhưng không còn tồn tại

`page=999` đúng kiểu số của schema, nhưng dữ liệu cố định chỉ có bốn trang khi chưa lọc. Hàm chọn dữ liệu hạ trang hiệu lực xuống trang cuối. Với không có kết quả, trang hiệu lực vẫn là 1, tổng trang hiển thị theo quy ước là 1, và cả hai nút phân trang đều không có tác dụng.

Khi nhận một URL cần chuẩn hóa, lab dùng **replace trên đúng mốc hiện hành**, rồi mới công bố kết quả đã chuẩn hóa. Nếu việc ghi không thành công, nó hiện lỗi thay vì để URL nói trang 999 trong khi bảng lặng lẽ nói trang 4. Không tạo một mốc mới cho việc sửa dạng biểu diễn.

## 4. Chọn chính sách lịch sử theo hành trình

| Hành động | Chính sách của lab | Lý do |
| --- | --- | --- |
| Gõ từ khóa, sửa nhóm | Không ghi | Đây là bản nháp |
| Áp dụng bộ lọc | Push nếu trạng thái thật sự đổi; đặt trang về 1 | Quay lại có thể trở về bộ lọc trước |
| Trang trước, trang sau | Push nếu có trang đích | Một bước duyệt có nghĩa |
| Đổi list/grid | Replace mốc hiện hành | Lab coi cách trình bày là sửa góc nhìn hiện tại, không phải một bước duyệt mới |
| Nhận URL có mặc định thừa hoặc trang quá lớn | Replace nếu cần | Chuẩn hóa, không thêm bước |
| Quay lại, Tiến tới | Đọc URL và dựng lại; không push | Phục hồi không phải ý định tạo mốc mới |
| Khôi phục mặc định | Replace sau thao tác rõ ràng của người dùng | Có đường sửa URL lỗi mà không thêm mốc |

`pushState()` thêm mốc; `replaceState()` sửa mốc hiện hành và có thể bị từ chối. Lab kiểm tra cả lỗi lẫn địa chỉ đọc lại sau lời gọi. [WHATWG HTML: History](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface)

Lab không lưu một bản sao `q/cat/page/view` trong `history.state`: nó truyền `null`. Đây là trang độc lập và URL là đầu vào phục hồi có thể sao chép. Nếu sau này dùng `history.state` cho dữ liệu phụ, đừng để dữ liệu đó là điều kiện bắt buộc để một địa chỉ mới dán vào hoạt động.

Đổi list sang grid sẽ sửa mốc đang xem. Vì vậy khi đi ra rồi Quay lại, mốc đó mang cách trình bày đã sửa. Đây là hệ quả mong muốn của hợp đồng vừa chọn, không phải một lỗi “mất lịch sử”. Nếu sản phẩm cần Quay lại qua từng lần đổi view, hãy đổi riêng chính sách đó thành push và kiểm thử lại.

## 5. Một giao dịch ứng dụng, không phải hai handler đối nghịch

Cách dễ gây vòng lặp là: control đổi làm URL đổi; handler URL lại phát một sự kiện control; handler control tiếp tục ghi URL. Lab dùng một đường lệnh rõ ràng thay cho cơ chế phát sự kiện qua lại:

1. Thu nhận một ý định hợp lệ.
2. Tạo trạng thái kế tiếp và tính trang hiệu lực.
3. Mã hóa thành URL ứng viên bằng một đối tượng URL mới.
4. Ghi lịch sử theo chính sách đã chọn.
5. Đọc lại địa chỉ; chỉ khi đúng ứng viên mới thay snapshot đã chấp nhận.
6. Dựng kết quả từ snapshot đó; cập nhật control theo chính sách bản nháp.


### Luồng đồng bộ có hai điểm vào

```mermaid
flowchart TD
  A["Ý định từ control"] --> B{"Chỉ sửa bản nháp?"}
  B -->|"Có"| C["Giữ bản nháp, không ghi URL"]
  B -->|"Không"| D["Kiểm tra trạng thái và tính trang hiệu lực"]
  D --> E["Mã hóa URL ứng viên"]
  E --> F["Push hoặc replace theo chính sách"]
  G["Mở trang hoặc duyệt lịch sử"] --> H["Đọc URL và kiểm tra schema"]
  H -->|"Sai"| I["Ẩn kết quả, chờ phục hồi rõ ràng"]
  H -->|"Đúng"| J["Lọc và tính trang hiệu lực"]
  J --> K{"Cần chuẩn hóa URL?"}
  K -->|"Có"| L["Replace mốc hiện hành"]
  K -->|"Không"| O["Chấp nhận snapshot của URL"]
  F --> M{"Ghi thành công và đọc lại đúng?"}
  L --> M
  M -->|"Có"| O
  M -->|"Không"| N["Không công bố đích, báo lỗi"]
  O --> P["Dựng kết quả và cập nhật bản nháp theo ngữ cảnh"]
```

Nhánh đọc không gọi lại handler submit. Khi đã ở URL chuẩn, nhánh đó đi thẳng đến dựng giao diện; khi cần clamp hoặc bỏ mặc định thừa, nó chỉ replace mốc hiện hành. Nhánh lỗi giữ snapshot cũ chỉ khi snapshot ấy vẫn khớp địa chỉ, nếu không phải ẩn kết quả thay vì gắn nhãn nhầm cho dữ liệu.

Chiều phục hồi không đi qua handler Áp dụng. Nó đọc địa chỉ, kiểm tra và dựng UI trực tiếp; chỉ replace nếu cần chuẩn hóa. Việc gán `.value` trong mã cũng không được coi là thao tác submit của người dùng.

Đây là giao dịch ở mức ứng dụng nhỏ. Nó không làm DOM và session history trở thành một cơ sở dữ liệu có rollback tự động. Mã giả định các node tĩnh còn tồn tại và các thao tác render không bị mã bên ngoài phá hợp đồng. Nếu render sau ghi bị lỗi lập trình, cần báo lỗi và sửa nguyên nhân, không giả vờ rằng History API đã hoàn tác.

## 6. Ví dụ hoàn chỉnh: danh mục bài học có thể phục hồi từ URL

Lưu toàn bộ khối sau thành `url-catalog.html`, mở tệp trong một cửa sổ trình duyệt riêng. Lab chỉ thay query của chính URL hiện hành. Không tạo liên kết ra ngoài, không gọi mạng và không đổi đường dẫn. Nếu môi trường nhúng hoặc chính sách trình duyệt không chấp nhận History API, đường lỗi sẽ nói rõ và không báo đồng bộ thành công.


**Đầu vào và sản phẩm bàn giao:** một tệp HTML tự chứa 12 bản ghi hư cấu, bốn khóa query đơn trị và ba bản ghi mỗi trang. Đầu ra là danh mục có form bản nháp, danh sách/lưới, nút phân trang, địa chỉ chỉ đọc và thông báo kết quả. Không có dữ liệu hoặc dịch vụ bên ngoài để chuẩn bị.

| Given | When | Then theo hợp đồng lab |
| --- | --- | --- |
| Query rỗng, chưa có bản nháp | Áp dụng nhóm DOM, sang trang 2 rồi chọn grid | Có bốn kết quả DOM; hiện d4; URL chuẩn là `?cat=dom&page=2&view=grid`; đổi grid sửa mốc trang 2 |
| Mốc trang 2 grid được tạo từ trang 1 DOM | Quay lại rồi Tiến tới trong trình duyệt | Phục hồi lần lượt trang 1 DOM và trang 2 DOM grid, không push do phục hồi |
| Mở `?cat=dom&page=99` | Đọc và chuẩn hóa thành công | Replace về `?cat=dom&page=2`, hiện d4 và thông báo đã chuẩn hóa |
| Địa chỉ sai schema hoặc việc chuẩn hóa bị từ chối | Khởi tạo hoặc phục hồi | Không trưng kết quả cũ như kết quả hợp lệ; còn nút phục hồi mặc định theo lựa chọn rõ ràng |

Đây là tiêu chí nghiệm thu dự kiến, không phải tuyên bố đã quan sát traversal hay trình đọc màn hình. Sau khối mã, mục đi qua lab cung cấp các nhánh đầu-cuối; mục quyết định thiết kế giải thích riêng thứ tự lọc/phân trang, reset trang, giao dịch URL, tín hiệu phục hồi và khả năng tiếp cận.

Dùng cửa sổ riêng giúp bạn phân biệt lịch sử của lab với các trang trước đó. Lab giới hạn 12 lần push thành công trong một lần tải; đây chỉ là giới hạn sư phạm của bản chạy, không phải phép đếm tổng lịch sử trình duyệt.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Danh mục bài học theo URL</title>
  <style>
    body { font: 1rem/1.6 system-ui,sans-serif; max-width: 62rem;
      margin: 2rem auto; padding: 0 1rem; color: #17243a; }
    fieldset { border: 1px solid #a8b5c8; padding: 1rem; }
    label { display: block; margin-top: .5rem; }
    input, select, button { font: inherit; max-width: 100%; }
    input[type="text"], input[readonly] { box-sizing: border-box; width: 100%; }
    button { margin: .5rem .4rem .5rem 0; }
    :focus-visible { outline: 3px solid #1758b8; outline-offset: 3px; }
    [aria-disabled="true"] { opacity: .65; }
    [hidden] { display: none !important; }
    #rows { padding: 0; list-style: none; }
    #rows li { border: 1px solid #bac7d8; padding: .8rem; margin: .5rem 0; }
    #rows[data-view="grid"] { display: grid;
      grid-template-columns: repeat(auto-fit,minmax(12rem,1fr)); gap: .8rem; }
    #notice { border-left: .3rem solid #1758b8; padding-left: .8rem; }
    .quiet { color: #465870; }
  </style>
</head>
<body>
  <h1>Danh mục bài học theo URL</h1>
  <p>Dữ liệu hư cấu nằm trong tệp. Gõ chưa làm đổi kết quả.
    Dùng Quay lại/Tiến tới của trình duyệt sau khi áp dụng hoặc chuyển trang.</p>
  <p id="notice" role="status">JavaScript chưa khởi tạo; chưa có kết quả đồng bộ.</p>
  <form id="filters" novalidate>
    <fieldset id="filterFields" disabled>
      <legend>Bản nháp bộ lọc</legend>
      <label for="query">Tên bài có chứa</label>
      <input id="query" type="text" aria-describedby="queryHelp draftHint">
      <p id="queryHelp" class="quiet">Tối đa 40 Unicode code point sau khi bỏ khoảng trắng hai đầu.
        Có phân biệt dấu tiếng Việt, không phân biệt hoa thường.</p>
      <label for="category">Nhóm</label>
      <select id="category">
        <option value="all">Tất cả</option><option value="dom">DOM</option>
        <option value="events">Sự kiện</option><option value="forms">Biểu mẫu</option>
      </select>
      <p id="draftHint" class="quiet"></p>
      <button type="submit">Áp dụng bộ lọc</button>
      <button id="discard" type="button">Bỏ bản nháp</button>
    </fieldset>
  </form>
  <label for="view">Cách trình bày đã chấp nhận</label>
  <select id="view" disabled>
    <option value="list">Danh sách</option><option value="grid">Lưới</option>
  </select>
  <section id="results" aria-labelledby="resultTitle" hidden>
    <h2 id="resultTitle">Kết quả đã chấp nhận</h2>
    <p id="summary"></p>
    <ul id="rows" data-view="list"></ul>
  </section>
  <nav aria-label="Phân trang danh mục">
    <button id="previous" type="button" aria-disabled="true">Trang trước</button>
    <span id="pageInfo">Chưa có trang hợp lệ</span>
    <button id="next" type="button" aria-disabled="true">Trang sau</button>
  </nav>
  <p><button id="defaults" type="button">Khôi phục mặc định của lab</button></p>
  <label for="address">Địa chỉ hiện hành, chỉ đọc</label>
  <input id="address" readonly>
  <p id="diagnostic" class="quiet"></p>
  <noscript><p>Lab cần JavaScript để đọc URL và dựng danh mục.</p></noscript>
<script>
(() => {
  "use strict";
  const DATA = Object.freeze([
    { id: "d1", cat: "dom", title: "DOM cơ bản" },
    { id: "d2", cat: "dom", title: "DOM và phần tử" },
    { id: "d3", cat: "dom", title: "DOM với văn bản" },
    { id: "d4", cat: "dom", title: "DOM và danh sách" },
    { id: "e1", cat: "events", title: "Sự kiện cơ bản" },
    { id: "e2", cat: "events", title: "Sự kiện bàn phím" },
    { id: "e3", cat: "events", title: "Sự kiện biểu mẫu" },
    { id: "e4", cat: "events", title: "Sự kiện và vòng đời" },
    { id: "f1", cat: "forms", title: "Biểu mẫu cơ bản" },
    { id: "f2", cat: "forms", title: "Biểu mẫu có nhãn" },
    { id: "f3", cat: "forms", title: "Biểu mẫu và lựa chọn" },
    { id: "f4", cat: "forms", title: "Biểu mẫu và phản hồi" }
  ].map(Object.freeze));
  const CATEGORIES = new Set(["all", "dom", "events", "forms"]);
  const VIEWS = new Set(["list", "grid"]);
  const KEYS = new Set(["q", "cat", "page", "view"]);
  const DEFAULT = Object.freeze({ q: "", cat: "all", page: 1, view: "list" });
  const PAGE_SIZE = 3;
  const MAX_PUSHES = 12;

  function checkedState(raw) {
    if (typeof raw.q !== "string" || !CATEGORIES.has(raw.cat) ||
        !VIEWS.has(raw.view) || !Number.isInteger(raw.page) ||
        raw.page < 1 || raw.page > 999) {
      throw new Error("STATE_SCHEMA");
    }
    const q = raw.q.trim();
    if (Array.from(q).length > 40) throw new Error("QUERY_LENGTH");
    return Object.freeze({ q, cat: raw.cat, page: raw.page, view: raw.view });
  }

  function parseAddress(href) {
    const url = new URL(href);
    if (url.search.length > 1200) throw new Error("QUERY_SIZE");
    const params = url.searchParams;
    for (const [key] of params) {
      if (!KEYS.has(key) || params.getAll(key).length !== 1) {
        throw new Error("QUERY_SCHEMA");
      }
    }
    const pageText = params.get("page") ?? "1";
    if (!/^[1-9][0-9]{0,2}$/.test(pageText)) throw new Error("PAGE_SCHEMA");
    return checkedState({
      q: params.get("q") ?? "",
      cat: params.get("cat") ?? "all",
      page: Number(pageText),
      view: params.get("view") ?? "list"
    });
  }

  function selectPage(input) {
    const state = checkedState(input);
    const needle = state.q.toLocaleLowerCase("vi");
    const matched = DATA.filter(row =>
      (state.cat === "all" || row.cat === state.cat) &&
      row.title.toLocaleLowerCase("vi").includes(needle));
    const pages = Math.max(1, Math.ceil(matched.length / PAGE_SIZE));
    const page = Math.min(state.page, pages);
    const effective = Object.freeze({ ...state, page });
    return Object.freeze({
      state: effective, total: matched.length, pages,
      rows: Object.freeze(matched.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE))
    });
  }

  function encodeState(href, input) {
    const state = checkedState(input);
    const url = new URL(href);
    const params = new URLSearchParams();
    if (state.q !== "") params.set("q", state.q);
    if (state.cat !== "all") params.set("cat", state.cat);
    if (state.page !== 1) params.set("page", String(state.page));
    if (state.view !== "list") params.set("view", state.view);
    url.search = params.toString();
    return url.href;
  }

  const $ = id => document.getElementById(id);
  const ui = {
    form: $("filters"), fields: $("filterFields"), q: $("query"),
    cat: $("category"), draft: $("draftHint"), discard: $("discard"),
    view: $("view"), results: $("results"), rows: $("rows"),
    summary: $("summary"), previous: $("previous"), next: $("next"),
    page: $("pageInfo"), defaults: $("defaults"), address: $("address"),
    notice: $("notice"), diagnostic: $("diagnostic")
  };
  let current = null;
  let appliedHref = null;
  let pushes = 0;
  let renders = 0;

  function draftHint() {
    const dirty = current &&
      (ui.q.value !== current.state.q || ui.cat.value !== current.state.cat);
    ui.draft.textContent = dirty
      ? "Có bản nháp chưa áp dụng. Chuyển trang hoặc đổi cách xem vẫn dùng bộ lọc đã chấp nhận."
      : "Không có bản nháp. Kết quả bên dưới khớp bộ lọc đã chấp nhận.";
  }

  function render(selection, message, syncDraft) {
    const state = selection.state;
    current = selection;
    if (syncDraft) {
      ui.q.value = state.q;
      ui.cat.value = state.cat;
    }
    ui.view.value = state.view;
    ui.fields.disabled = false;
    ui.view.disabled = false;
    ui.results.hidden = false;
    const nodes = selection.rows.map(row => {
      const li = document.createElement("li");
      li.textContent = `${row.id}: ${row.title}`;
      return li;
    });
    if (nodes.length === 0) {
      const li = document.createElement("li");
      li.textContent = "Không có bài nào phù hợp. Thử bộ lọc khác.";
      nodes.push(li);
    }
    ui.rows.replaceChildren(...nodes);
    ui.rows.dataset.view = state.view;
    ui.summary.textContent = `${selection.total} bài khớp; từ khóa ${state.q || "(rỗng)"}; nhóm ${state.cat}.`;
    ui.page.textContent = `Trang ${state.page}/${selection.pages}`;
    ui.previous.setAttribute("aria-disabled", String(state.page === 1));
    ui.next.setAttribute("aria-disabled", String(state.page === selection.pages));
    ui.address.value = location.href;
    document.title = `Danh mục: trang ${state.page}/${selection.pages}`;
    renders += 1;
    ui.diagnostic.textContent = `Lần dựng UI: ${renders}; push thành công trong lượt tải này: ${pushes}/${MAX_PUSHES}.`;
    draftHint();
    ui.notice.textContent = `${message} ${selection.total} bài khớp, trang ${state.page}/${selection.pages}.`;
  }

  function rejectAddress() {
    current = null;
    appliedHref = location.href;
    ui.fields.disabled = true;
    ui.view.disabled = true;
    ui.results.hidden = true;
    ui.rows.replaceChildren();
    ui.previous.setAttribute("aria-disabled", "true");
    ui.next.setAttribute("aria-disabled", "true");
    ui.page.textContent = "Chưa có trang hợp lệ";
    ui.draft.textContent = "Bộ lọc chưa được đọc từ địa chỉ hợp lệ.";
    ui.address.value = location.href;
    ui.notice.textContent = "Chưa thể đồng bộ địa chỉ theo schema của lab. Không hiển thị kết quả cũ. Kiểm tra bốn khóa hoặc dùng Khôi phục mặc định.";
  }

  function writeHistory(mode, href) {
    if (href === location.href) return;
    if (mode === "push" && pushes >= MAX_PUSHES) throw new Error("PUSH_BUDGET");
    if (mode === "push") history.pushState(null, "", href);
    else if (mode === "replace") history.replaceState(null, "", href);
    else throw new Error("HISTORY_MODE");
    if (location.href !== href) throw new Error("URL_NOT_APPLIED");
    if (mode === "push") pushes += 1;
  }

  function restore(message, force = false) {
    if (!force && location.href === appliedHref) return;
    try {
      const before = location.href;
      const selection = selectPage(parseAddress(before));
      const canonical = encodeState(before, selection.state);
      writeHistory("replace", canonical);
      appliedHref = location.href;
      const suffix = before === canonical ? "" : " Đã chuẩn hóa mốc hiện hành, không thêm mốc.";
      render(selection, message + suffix, true);
    } catch {
      rejectAddress();
    }
  }

  function requireCurrent() {
    if (!current) return false;
    if (location.href !== appliedHref) {
      restore("Địa chỉ vừa đổi. Đã đọc lại; hãy thực hiện lại thao tác nếu vẫn cần.");
      return false;
    }
    return true;
  }

  function commit(input, mode, message, syncDraft) {
    let selection;
    let target;
    try {
      selection = selectPage(input);
      target = encodeState(location.href, selection.state);
    } catch {
      ui.notice.textContent = "Bản nháp chưa hợp lệ: kiểm tra nhóm, cách xem và giới hạn 40 code point của từ khóa. Địa chỉ và kết quả chưa đổi.";
      return;
    }
    try {
      writeHistory(mode, target);
    } catch {
      // Không công bố snapshot mới khi URL chưa được chấp nhận.
      if (current && location.href === appliedHref) {
        render(current, "Chưa ghi được địa chỉ hoặc đã hết ngân sách push. Vẫn giữ kết quả cũ và bản nháp.", false);
      } else rejectAddress();
      return;
    }
    appliedHref = location.href;
    render(selection, message, syncDraft);
  }

  if (typeof URL !== "function" || typeof URLSearchParams !== "function" ||
      typeof history.pushState !== "function" || typeof history.replaceState !== "function") {
    ui.defaults.disabled = true;
    ui.notice.textContent = "Môi trường thiếu URL hoặc History API cần thiết. Lab không khởi tạo bộ đồng bộ.";
    return;
  }

  ui.q.addEventListener("input", draftHint);
  ui.cat.addEventListener("change", draftHint);
  ui.form.addEventListener("submit", event => {
    event.preventDefault();
    if (!requireCurrent()) return;
    commit({ q: ui.q.value, cat: ui.cat.value, page: 1, view: current.state.view },
      "push", "Đã áp dụng bộ lọc.", true);
  });
  ui.discard.addEventListener("click", () => {
    if (!requireCurrent()) return;
    ui.q.value = current.state.q;
    ui.cat.value = current.state.cat;
    draftHint();
    ui.notice.textContent = "Đã bỏ bản nháp; địa chỉ và kết quả không đổi.";
  });
  ui.view.addEventListener("change", () => {
    if (!requireCurrent()) return;
    commit({ ...current.state, view: ui.view.value }, "replace",
      "Đã đổi cách trình bày trên mốc hiện hành.", false);
  });
  function changePage(delta) {
    if (!requireCurrent()) return;
    const page = current.state.page + delta;
    if (page < 1 || page > current.pages) return;
    commit({ ...current.state, page }, "push", "Đã chuyển trang.", false);
  }
  ui.previous.addEventListener("click", () => changePage(-1));
  ui.next.addEventListener("click", () => changePage(1));
  ui.defaults.addEventListener("click", () => {
    // Đây là hành động phục hồi rõ ràng, được phép thay query lỗi.
    commit(DEFAULT, "replace", "Đã khôi phục mặc định của lab.", true);
  });

  function onAddress() { restore("Đã phục hồi từ địa chỉ hiện hành."); }
  window.addEventListener("popstate", onAddress);
  window.addEventListener("hashchange", onAddress);
  window.addEventListener("pageshow", event => {
    if (event.persisted) restore("Đã đọc lại địa chỉ sau khi trang được phục hồi.", true);
  });
  restore("Đã mở danh mục từ địa chỉ.", true);
})();
</script>
</body>
</html>
```

## 7. Đi qua lab bằng dữ kiện cụ thể

### Khởi tạo và áp dụng

Query rỗng cho 12 bài, bốn trang, ba bài đầu là `d1`, `d2`, `d3`. Gõ `DOM` vào ô tìm kiếm: địa chỉ và ba dòng này chưa đổi; dòng bản nháp đổi. Chọn nhóm DOM rồi bấm Áp dụng: có bốn bài khớp, trang 1 gồm `d1` đến `d3`; địa chỉ có `q=DOM&cat=dom`, không cần `page=1` hoặc `view=list`.

Bấm Trang sau: `page=2`, chỉ có `d4`. Đổi sang Lưới: giữ từ khóa, nhóm và trang 2; thêm `view=grid` bằng replace. Bấm Quay lại của trình duyệt: trở về mốc trang 1 trước đó. Tiến tới trở lại mốc trang 2 đã được sửa sang grid. Chưa cần một máy chủ để tính lại bốn bài này.

Đây là kết quả dự kiến theo bộ dữ liệu và mã, không phải bản ghi đã chạy thử trên một tổ hợp trình duyệt/công nghệ hỗ trợ cụ thể.

### Đang có bản nháp nhưng lại chuyển trang

Từ trạng thái đã chấp nhận `cat=dom`, gõ `nhãn` nhưng chưa Áp dụng. Bấm Trang sau vẫn phân trang nhóm DOM; ô từ khóa tiếp tục giữ bản nháp. Lab không âm thầm tìm “nhãn” và cũng không xóa chữ người dùng vừa gõ. Dòng mô tả ngay dưới form nói rõ chính sách này.

Khi người dùng Quay lại, URL là nguồn phục hồi của toàn bộ góc nhìn. Bản nháp chưa cam kết bị thay bằng bộ lọc của mốc vừa đến. Nếu sản phẩm phải giữ một bản nháp độc lập xuyên lịch sử, hãy thiết kế kho bản nháp riêng với khóa và vòng đời cụ thể. Đừng nhét bản nháp vào trạng thái kết quả rồi vẫn gọi nó là chưa áp dụng.

### Có URL hợp lệ nhưng trang vượt dữ liệu

Thử mở lại bản sao lab với query `?cat=dom&page=99`. Có bốn bài của nhóm này nên trang hiệu lực là 2. Mốc hiện hành được replace thành `?cat=dom&page=2`, kết quả là `d4`, thông báo có nhắc chuẩn hóa. Không push để người dùng phải Quay lại qua một trang 99 vốn không hiển thị được.

Thử `?q=kh%C3%B4ng-c%C3%B3-b%C3%A0i&page=3`: không có kết quả, trang hiệu lực trở về 1; thông báo nêu số 0. Từ khóa được giữ, chỉ `page` thừa bị bỏ trong URL chuẩn. Đây là khác biệt giữa “kết quả rỗng hợp lệ” và “địa chỉ sai schema”.

### Sai schema không được giả làm mặc định

Các query `?page=0`, `?cat=khac`, `?page=2&page=3` hoặc `?extra=1` đều nằm ngoài hợp đồng. Lab không xóa chúng ngay khi đọc và không để kết quả cũ tiếp tục mang dáng vẻ đang khớp. Vùng kết quả được ẩn; đường Khôi phục mặc định vẫn dùng được.

Nút phục hồi chỉ được bấm sau một lựa chọn rõ ràng. Nó replace query bằng trạng thái mặc định. Lựa chọn này phù hợp trang demo độc lập; trong ứng dụng có nhiều chủ sở hữu URL, cần một chính sách phục hồi hẹp hơn.

## 8. Những quyết định thiết kế đáng giữ lại

### 8.1. Lọc trước, đếm trang sau, cắt trang cuối cùng

Trình tự là `filter -> total/pages -> page hiệu lực -> slice`. Nếu slice dữ liệu toàn bộ trước khi lọc, một trang có thể trống dù các bài khớp nằm ở trang khác. Nếu lấy tổng trang của dữ liệu chưa lọc, nút Trang sau sẽ dẫn tới trang không có nghĩa.

Lab giữ thứ tự bản ghi cố định và dùng page size bằng 3. Thêm sắp xếp nghĩa là thêm một bước trước phân trang và thêm trường vào schema. Cần kiểm tra khóa sắp xếp với danh sách hữu hạn, không đọc tên thuộc tính tùy ý từ URL rồi coi đó là hợp đồng miền.

### 8.2. Thay bộ lọc thì đặt lại trang

Ở trang 4 của toàn bộ dữ liệu, lọc nhóm DOM chỉ còn hai trang. Lệnh Áp dụng chủ động chọn `page: 1`, không dựa vào cơ chế clamp để tình cờ tới trang 2. Clamp dành cho việc phục hồi yêu cầu vượt dữ liệu; reset về trang 1 là chính sách cho ý định đổi tập kết quả. Hai việc có thể tạo kết quả khác nhau và đều cần được gọi đúng tên.

### 8.3. URL ứng viên độc lập, snapshot đã chấp nhận chỉ đổi sau ghi

`encodeState()` tạo URL mới và một URLSearchParams mới. Nó không sửa một đối tượng URL sống được nhiều thành phần giữ chung. `selectPage()` cũng trả snapshot mới. Khi History API lỗi, lab không thay `current` bằng snapshot đích rồi để địa chỉ ở mốc cũ.

Cần bảo vệ cả chiều ngược lại: nếu địa chỉ đã bị đổi trước khi sự kiện phục hồi được xử lý, `requireCurrent()` sẽ đọc lại rồi yêu cầu thực hiện lại thao tác. Lệnh chuyển trang không được tính từ snapshot cũ của một URL khác. Lab không có công việc bất đồng bộ lấy dữ liệu nên chưa cần AbortController hay token cho kết quả mạng.

### 8.4. Phục hồi có thể đến từ nhiều tín hiệu

Lab nghe cả `popstate` và `hashchange` vì nó giữ fragment của địa chỉ và không tự chiếm chức năng fragment. Cả hai đi qua cùng một hàm đọc địa chỉ; `appliedHref` ngăn một địa chỉ giống hệt bị dựng hai lần qua hai tín hiệu. Một URL mới được áp dụng trực tiếp từ lệnh của ứng dụng, không chờ handler traversal làm hộ.

Khi trang được phục hồi từ bộ nhớ lịch sử, nhánh `pageshow` có `persisted` yêu cầu đọc lại ngay cả khi chuỗi URL không đổi. Điều này tránh coi các control đã được trình duyệt phục hồi là snapshot cam kết của ứng dụng. Đây là chính sách của lab; cần kiểm tra trên trình duyệt thật thay vì suy diễn từ callback giả lập. [WHATWG HTML: cập nhật Document khi duyệt lịch sử](https://html.spec.whatwg.org/multipage/browsing-the-web.html#updating-the-document)

### 8.5. Không dùng live region hoặc focus để che một mô hình sai

Control có nhãn nhìn thấy, kết quả có tiêu đề và trạng thái có một nơi thông báo. Gõ bản nháp chỉ sửa lời nhắc bằng chữ thường, không liên tục phát số kết quả chưa được áp dụng. Khi cam kết xong, vùng `role="status"` báo kết quả mà mã không chủ động kéo focus đi nơi khác. [WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html), [WAI: Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/)

Hai nút phân trang tồn tại ổn định. Chúng dùng `aria-disabled` kết hợp guard thực thi để có thể giữ điểm tiếp tục của bàn phím; thuộc tính ARIA một mình không chặn click. Kết quả danh sách có thể được dựng lại vì chúng không chứa control đang chỉnh sửa. Nếu mỗi dòng sau này có nút hoặc form, không nên tiếp tục thay toàn bộ hàng mà không có chính sách danh tính node và focus.

Các lựa chọn trên không phải chứng nhận khả năng tiếp cận. Cần thực sự đi đường Tab, bấm nút biên, dùng trình đọc màn hình và quan sát thông báo trên môi trường mục tiêu.

## 9. Tích hợp với dữ liệu và hệ thống lớn hơn

Lab có dữ liệu cố định nên cùng URL trong cùng phiên bản tệp tạo cùng tập kết quả. Trong sản phẩm thật, số trang có thể đổi theo dữ liệu và quyền xem. URL lưu góc nhìn, không lưu nguyên một ảnh chụp dữ liệu ở thời điểm trước. Nếu muốn tái hiện đúng ảnh chụp, cần cơ chế phiên bản hoặc snapshot được thiết kế riêng.

Với dữ liệu tải bất đồng bộ, hãy tách ba việc: đọc trạng thái URL, yêu cầu dữ liệu, và quyền công bố kết quả. Khi người dùng đi tới một URL mới, kết quả cũ không được ghi đè chỉ vì về muộn. Chỉ tính trang cuối khi có thông tin đáng tin từ nguồn dữ liệu; đừng đếm một phần mảng của trang hiện tại rồi kết luận đó là toàn bộ tổng trang.

Ứng dụng dùng route đường dẫn cần máy chủ hoặc bộ phục vụ tĩnh trả đúng entry khi tải lại trực tiếp. Lab chỉ đổi query của tệp hiện hành nên không giải quyết cấu hình route máy chủ. Nó cũng không kiểm soát nút Back toàn bộ trình duyệt, không ngăn rời trang, và không tự thêm mốc để giữ người dùng ở lại.

Không đưa nội dung bí mật vào URL chỉ vì parser có thể chứa chuỗi. Địa chỉ có thể được sao chép, lưu dấu trang hoặc xuất hiện trong lịch sử. Với một bộ lọc cá nhân nhạy cảm, hãy quyết định xem trường đó có thật sự thuộc trạng thái chia sẻ không. Lab chỉ dùng từ khóa bài học hư cấu và không ghi log ra ngoài.

Nếu có router hiện hữu, bộ đồng bộ này nên trở thành codec và hàm suy dữ liệu nằm sau adapter của router. Không giữ đồng thời hai lớp cùng gọi pushState, cùng nghe popstate, rồi hy vọng chúng không tranh quyền sở hữu. `history.state = null`, xóa query lạ và ngân sách push của ví dụ đều là điều kiện riêng của trang độc lập, không phải hành vi thả vào mọi ứng dụng.

## 10. Ma trận kiểm thử theo từng lớp bằng chứng

Trước khi chạy ca, ghi tên và phiên bản trình duyệt, cách mở tệp, URL đầu vào và việc có đang dùng công nghệ hỗ trợ hay không. Bảng dưới là **kế hoạch đối chiếu**, không phải báo cáo đã chạy trình duyệt.

| Ca | Thao tác hoặc đầu vào | Kết quả cần quan sát |
| --- | --- | --- |
| 1 | Mở không query | 12 bài, trang 1/4, d1–d3 |
| 2 | Gõ DOM nhưng chưa Áp dụng | Bản nháp đổi, URL và kết quả giữ nguyên |
| 3 | Áp dụng `q=DOM`, nhóm DOM | Bốn bài, trang 1/2; một push nếu trạng thái khác |
| 4 | Trang sau rồi đổi grid | d4, trang 2/2; đổi view không thêm push |
| 5 | Quay lại rồi Tiến tới | URL, control và kết quả phục hồi cùng nhau |
| 6 | Có bản nháp, chuyển trang hoặc đổi view | Bản nháp được giữ; dùng bộ lọc đã chấp nhận |
| 7 | Có bản nháp, duyệt lịch sử | Bản nháp bị thay bằng góc nhìn của URL vừa tới |
| 8 | `?cat=dom&page=99` | Chuẩn hóa bằng replace về trang 2, không push |
| 9 | Từ khóa không khớp, có page thừa | Không kết quả, trang 1/1, giữ từ khóa |
| 10 | Khóa lặp, giá trị enum lạ, page 0 | Không hiện bảng cũ; không tự ghi đè query lỗi |
| 11 | Khôi phục mặc định từ URL lỗi | Replace theo thao tác rõ ràng; hiện 12 bài |
| 12 | Áp dụng lại cùng trạng thái | Không thêm mốc trùng chỉ vì bấm submit |
| 13 | Từ trang 4 đổi bộ lọc | Về trang 1 của tập mới, không giữ trang 4 |
| 14 | Ghi History bị từ chối hoặc hết 12 push | Không báo snapshot mới đã đồng bộ; view cũ và bản nháp đúng chính sách |
| 15 | `popstate` và `hashchange` cho cùng URL | Không dựng lặp chỉ vì hai tín hiệu |
| 16 | Tải lại cùng URL, phục hồi từ lịch sử | Codec được dùng lại; không phụ thuộc event.state |

Có thể kiểm tra hàm `checkedState`, `parseAddress`, `selectPage`, `encodeState` bằng runtime JavaScript và URL API. Những kiểm tra đó nên bao phủ round trip, miền giá trị, ký tự Unicode, khóa lặp, tổng số và lát cắt theo trang. Chúng không chứng minh History API thật đã sửa địa chỉ, nút Back thật tạo đúng sự kiện, hoặc trình đọc màn hình đã đọc thông báo.

Một mô hình DOM/History điều khiển được có thể kiểm tra rằng handler không push lúc phục hồi, không mất bản nháp khi đổi view, và không công bố snapshot mới khi adapter ném lỗi. Kết quả của mô hình chỉ xác nhận logic ứng dụng theo hợp đồng fixture. Cần lớp kiểm thử trình duyệt riêng cho native session history, form restoration, scroll và focus.

Đừng dùng `history.length` như số mốc do lab đã tạo. Lịch sử trước khi vào tệp và các bước không thuộc ứng dụng có thể đã tồn tại. Bộ đếm `pushes` chỉ đếm lời ghi đổi URL thành công của lab trong lần tải hiện hành. Việc tải lại đặt lại bộ đếm, không xóa lịch sử cũ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong phạm vi bài |
| --- | --- | --- |
| Tải lại mất bộ lọc | Khởi tạo chỉ lấy mặc định từ UI; địa chỉ chia sẻ không tái hiện góc nhìn | Gọi decoder và selector từ URL ngay khi mở trang, rồi mới dựng control và kết quả |
| Back đổi địa chỉ nhưng bảng không đổi | Chỉ render sau submit; kết quả mang nhãn của mốc khác | Cho traversal đi qua đường đọc URL, không qua handler Áp dụng |
| Back không thoát được góc nhìn | Restore lại push; mỗi lần lùi tạo thêm mốc | Chỉ đọc/dựng khi phục hồi; replace đúng mốc nếu thực sự cần canonicalization |
| Mỗi chữ tạo một bước Back | Coi bản nháp là cam kết; lịch sử bị chia theo thao tác gõ | Giữ `input` ở bản nháp và chỉ commit bằng submit trong chính sách của lab |
| Lọc ít hơn nhưng vẫn trang 4 | Giữ page của tập cũ; người dùng tới một trang không còn nghĩa | Lệnh đổi bộ lọc đặt `page: 1`, tách khỏi clamp khi mở URL |
| Trang trống dù có kết quả | Slice trước filter; loại nhầm các bản ghi ở trang khác | Thực hiện `filter → total/pages → clamp → slice` |
| URL và bảng nói hai trang khác nhau | Chỉ chuẩn hóa trong bộ nhớ; chia sẻ hoặc tải lại khác kết quả | Replace canonical URL trước khi công bố snapshot, hoặc hiển thị lỗi nếu không ghi được |
| Query lặp được đọc tùy tiện | Dùng `get()` để bỏ qua giá trị khác; hợp đồng đơn trị bị phá | Kiểm tra `getAll(key).length === 1` trước khi lấy giá trị |
| Chữ có dấu hoặc dấu cộng sai | Tự nối query hoặc giải mã nhiều lần; ký tự không quay về nguyên ý nghĩa | Đưa chuỗi gốc vào `URLSearchParams.set()` và đọc một lần bằng API tương ứng |
| Đổi view làm mất chữ đang gõ | Render luôn ghi đè control; bản nháp bị mất dù chưa bỏ | Giữ draft khi đổi view/chuyển trang, chỉ đồng bộ draft khi submit, bỏ nháp hoặc restore |
| Lỗi ghi URL nhưng bảng vẫn sang đích | Thay `current` trước ghi; dữ liệu mới không khớp địa chỉ cũ | Chỉ công bố snapshot sau khi ghi và đọc lại đúng URL; lỗi thì giữ snapshot còn khớp hoặc ẩn kết quả |
| Router khác mất trạng thái | Codec chiếm cả query và `history.state`; làm mất dữ liệu thuộc lớp khác | Tách namespace và một adapter ghi lịch sử; không tích hợp nguyên trang demo vào router hiện hữu |

## Bài thực hành

Làm trên bản sao ngoại tuyến, chỉ dùng dữ liệu giả cố định. Mỗi bài độc lập và bắt đầu lại từ bản gốc; ghi rõ đầu vào, URL dự kiến, kết quả và lớp bằng chứng. Không tính callback giả lập như một lần bấm Back thật.

### Bài 1: Viết bảng round trip

Cho năm trạng thái theo thứ tự `{q, cat, page, view}`:

1. `{"", "all", 1, "list"}`.
2. `{"", "dom", 2, "list"}`.
3. `{"Biểu mẫu", "forms", 1, "list"}`.
4. `{"A+B", "all", 1, "list"}`.
5. `{"không-có-bài", "all", 3, "grid"}`.

Tính bằng đúng dữ liệu 12 bài và page size 3: trang hiệu lực, tổng khớp, ID các dòng, query chuẩn và trạng thái đọc lại. Các bộ giá trị trên là ký pháp đề bài, không phải literal JavaScript. So sánh ý nghĩa sau chuẩn hóa, không yêu cầu giữ byte của query đầu vào.

### Bài 2: Thay chính sách lịch sử cho view

Từ query rỗng, sang trang 2 rồi đổi grid. Sửa riêng đổi list/grid từ replace thành push, không sửa codec. Viết bảng ba mốc của bản sửa, dự đoán một lần Quay lại, và so sánh với bản gốc. Sau đó thử trong cửa sổ riêng, ghi trình duyệt/phiên bản và kết quả quan sát; không dùng `history.length` làm oracle duy nhất.

### Bài 3: Thêm lựa chọn page size hữu hạn

Bắt đầu lại bản gốc. Thêm khóa đơn trị `size` nhận 3 hoặc 6, mặc định 3; thêm control và cập nhật decoder, encoder, selector, snapshot cùng kiểm thử. Đổi size chủ động về trang 1. Kiểm chứng ít nhất bốn ca: URL cũ không có size; toàn bộ dữ liệu với size 6; nhóm DOM với size 6; `?size=6&page=99`. Nêu cách xử lý `size=4` và khóa size lặp.

### Bài 4: Thiết kế đường lỗi ghi địa chỉ

Dùng adapter hoặc mô hình kiểm thử do bạn sở hữu để thao tác ghi ném lỗi **trước khi sửa URL**. Kiểm tra ba ca độc lập: (a) đang trang 1 DOM, gõ “nhãn” rồi Áp dụng; (b) đang trang 2 DOM, đổi grid; (c) khởi tạo ở `?cat=dom&page=99` nhưng replace chuẩn hóa thất bại. Ghi URL, snapshot được phép hiện, control/bản nháp và thông báo. Không monkey-patch History API của website ngoài bài.

### Bài 5: Phân chia quyền sở hữu khi tích hợp

Giả sử trang có bộ chọn ngôn ngữ sở hữu khóa `lang` với hai giá trị `vi` và `en`, còn danh mục sở hữu bốn khóa ban đầu. Đầu vào là `?lang=vi&cat=dom&page=2`; đổi danh mục sang nhóm forms. Viết hợp đồng giữ/xóa khóa, query đầu ra dự kiến, xử lý `lang=khac` hoặc khóa không thuộc hai namespace, và chỉ định bên duy nhất ghi lịch sử. Không cần thêm mạng hoặc router thư viện.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Query trong bảng không gồm đường dẫn và fragment; serializer vẫn giữ hai phần đó từ URL cơ sở.

| Ca | Tổng khớp; trang hiệu lực | ID dòng | Query chuẩn |
| --- | --- | --- | --- |
| 1 | 12; 1/4 | d1, d2, d3 | Rỗng |
| 2 | 4; 2/2 | d4 | `?cat=dom&page=2` |
| 3 | 4; 1/2 | f1, f2, f3 | `?q=Bi%E1%BB%83u+m%E1%BA%ABu&cat=forms` |
| 4 | 0; 1/1 | Không có ID; hiện lời nhắc rỗng | `?q=A%2BB` |
| 5 | 0; 1/1 | Không có ID; hiện lời nhắc rỗng | `?q=kh%C3%B4ng-c%C3%B3-b%C3%A0i&view=grid` |

Decoder trả lại bốn trường với kiểu và giá trị hiệu lực của mỗi ca. Ca 5 phải có `page: 1` sau selector, không phải 3, vì không có tập trang 3 để tái hiện. Ca 4 giữ dấu cộng nhờ `%2B`; dấu cộng trong query form-encoded biểu diễn khoảng trắng khi đọc, nên không tự ghép `q=A+B` để mong nhận lại “A+B”. Không lặp khóa mặc định trong query chuẩn.

**Bài 2.** Bản sửa có ba mốc ứng dụng: query rỗng → `?page=2` → `?page=2&view=grid`. Một lần Quay lại dự kiến trở về trang 2 list, gồm d4, e1, e2. Bản gốc chỉ có hai mốc vì grid replace mốc trang 2; một lần Quay lại dự kiến về trang 1 list, d1–d3. Handler đổi view đổi đối số `"replace"` thành `"push"` và thông báo cho đúng chính sách; không đổi đường restore. Dự đoán này từ mô hình, phải ghi tách kết quả native thực tế.

**Bài 3.** Bổ sung `size` vào danh sách khóa, mặc định và snapshot có kiểu; chỉ nhận số nguyên thuộc tập `{3, 6}`. Decoder kiểm tra đơn trị và chuỗi chính xác `"3"`/`"6"` trước chuyển số, không dùng ép kiểu chấp nhận ngầm `"06"` hoặc `"6.0"`. Encoder bỏ `size=3`, ghi `size=6`. Selector dùng size thay `PAGE_SIZE` khi tính `ceil(total/size)` và hai đầu slice. Handler đổi size lấy bộ lọc đã chấp nhận, chọn size mới, đặt page 1 và push theo chính sách đổi tập; render và restore đồng bộ control size để Back khôi phục được nó.

Kết quả: URL cũ vẫn 12 bài, 1/4 với size 3; `?size=6` cho 12 bài, 1/2, d1–d4/e1/e2; `?cat=dom&size=6` cho bốn bài d1–d4 trên 1/1; `?size=6&page=99` được replace về `?size=6&page=2`, hiện e3/e4/f1–f4. Thứ tự khóa serializer có thể do hợp đồng mới quy định, nhưng phải ổn định. `size=4` và khóa lặp bị từ chối chứ không cấp page size tùy ý. Cập nhật cả nút mặc định, giới hạn trang, draft policy và kiểm thử lịch sử vì state đã thêm một chiều.

**Bài 4.** (a) URL giữ `?cat=dom`, vẫn hiện d1–d3; ô tìm kiếm giữ “nhãn” và dòng báo lỗi nêu chưa ghi được, không công bố tập rỗng của bản nháp như kết quả đã chấp nhận. (b) URL giữ `?cat=dom&page=2`, vẫn d4 dạng list; control view được render về list, draft lọc nếu có vẫn giữ. (c) URL vẫn page 99, chưa có snapshot khớp để công bố; vùng kết quả ẩn, bộ lọc/view bị vô hiệu hóa, địa chỉ chỉ đọc và nút mặc định còn cho phục hồi rõ ràng. Nếu nút mặc định cũng ghi lỗi thì nó không được báo đã phục hồi. Khác biệt chính là giữ bản cũ chỉ khi bản ấy còn khớp URL; fixture chỉ xác minh các nhánh của controller, không chứng minh lỗi native của trình duyệt.

**Bài 5.** Một adapter trung tâm sở hữu thao tác History API; decoder ngôn ngữ và decoder danh mục chỉ trả trạng thái đã kiểm tra. Đổi nhóm reset page 1, giữ `lang=vi`, nên một query chuẩn hợp lệ là `?lang=vi&cat=forms`. Serializer danh mục không được xóa `lang` vì nó thuộc namespace đã được thỏa thuận. Có thể chọn schema tổng đóng chỉ gồm năm khóa; khi ấy `lang=khac` hoặc khóa ngoài cả hai namespace là lỗi tổng, không tự sửa thành mặc định. Bộ chọn ngôn ngữ phải được sửa hoặc phục hồi qua hành động rõ ràng theo hợp đồng. Chỉ adapter ghép URL ứng viên rồi ghi một lần, tránh hai lớp liên tục canonicalize lẫn nhau; các trường history.state hiện có cũng cần chủ sở hữu riêng trước tích hợp.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không đưa tổng số kết quả và danh sách ID của từng trang vào cùng URL với bộ lọc trong lab?
2. Reset trang khi đổi bộ lọc và clamp trang lúc mở URL khác nhau ở ý định nào?
3. Vì sao gọi `pushState()` thành công không có nghĩa handler `popstate` sẽ tự render ngay?
4. Khi URL chứa khóa lạ, tại sao lab không âm thầm hiển thị mặc định? Chính sách này có áp dụng nguyên xi cho mọi website không?
5. `aria-disabled="true"` có tự chặn nút Trang sau hay bảo đảm trình đọc màn hình thông báo đúng không?
6. Một bộ kiểm thử Node với mock History đều xanh cho phép kết luận gì, và chưa cho phép kết luận gì về Back, focus và thông báo?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Chúng là dữ liệu suy ra từ bộ lọc, trang, page size và tập bản ghi. Lưu lặp tạo hai nguồn có thể mâu thuẫn; URL của lab chỉ giữ lựa chọn đủ để tính lại, không phải snapshot dữ liệu.
2. Reset chọn trang 1 vì người dùng vừa đổi tập kết quả. Clamp giữ yêu cầu hợp lệ gần nhất trong phạm vi dữ liệu hiện có khi phục hồi, chẳng hạn trang 99 DOM thành trang 2. Không thay hai chính sách cho nhau chỉ vì đều tránh trang vượt giới hạn.
3. Push/replace là đường ghi lịch sử, không tự phát `popstate` để cập nhật UI. Lệnh ứng dụng phải công bố snapshot và render sau ghi; đường traversal là đầu vào riêng để đọc lại URL. Không tự dispatch sự kiện để tạo vòng submit–restore.
4. Địa chỉ sai hợp đồng không chứng minh người dùng muốn mặc định; hiển thị mặc định sẽ che lỗi và làm URL khác kết quả. Schema đóng thuộc riêng trang demo. Trong hệ thống nhiều chủ sở hữu phải thống nhất namespace, giữ khóa hợp lệ của lớp khác và một đường ghi.
5. Không. Thuộc tính ARIA mô tả trạng thái, còn handler phải guard trang biên để không chạy lệnh. Nhãn, focus ổn định và vùng status hỗ trợ mô hình tiếp cận, nhưng vẫn cần kiểm tra bàn phím và tổ hợp trình duyệt/trình đọc màn hình thực tế.
6. Có thể kết luận các hàm codec/selector và nhánh controller đúng với đầu vào và hợp đồng fixture đã chạy. Chưa chứng minh native session history, bfcache, khôi phục form, cuộn/focus hay cách AT đọc live region. Báo các mục ấy chưa kiểm thử thay vì suy rộng từ mock.

</details>

## Checklist trước khi xuất bản

- [ ] Liệt kê riêng các trường URL, bản nháp, dữ liệu nguồn và kết quả suy ra; không lưu tổng hoặc ID trang như nguồn sự thật thứ hai.
- [ ] Decoder kiểm tra khóa đơn trị, enum, giới hạn 40 code point, page 1–999 và từ chối khóa ngoài schema đã thỏa thuận.
- [ ] Codec đi/về giữ được chữ có dấu và dấu cộng; serializer bỏ mặc định thừa và giữ đường dẫn/fragment.
- [ ] Selector lọc trước đếm và slice; ca 0 kết quả, trang đầu/cuối và page vượt dữ liệu có kết quả dự kiến rõ ràng.
- [ ] Áp dụng bộ lọc reset page 1; gõ không commit; chuyển trang/đổi view giữ draft đúng hợp đồng.
- [ ] Bảng chính sách chỉ rõ push/replace/không ghi cho từng hành động; submit cùng trạng thái không thêm mốc trùng.
- [ ] Đường phục hồi đọc URL mà không push, dùng canonical replace có điều kiện và loại render lặp cùng địa chỉ.
- [ ] Khi History API lỗi, không công bố snapshot đích; chỉ giữ kết quả cũ nếu nó còn khớp địa chỉ.
- [ ] URL sai schema không giả thành mặc định; đường phục hồi mặc định là lựa chọn rõ ràng của người dùng.
- [ ] Văn bản từ URL được đưa vào DOM bằng `textContent`; lab không nhận HTML, không gọi mạng và không chứa bí mật trong query.
- [ ] Kiểm tra nhãn, đường Tab, nút biên, focus và vùng status trên môi trường mục tiêu; ghi rõ trình duyệt/AT hoặc đánh dấu chưa kiểm thử.
- [ ] Báo cáo tách test codec, controller mock và kiểm thử native; không dùng `history.length` hoặc số callback giả làm bằng chứng duyệt lịch sử thật.

## Điều cần giữ lại

Đồng bộ URL không phải sao chép mọi control lên thanh địa chỉ. Nó là một hợp đồng về trạng thái chia sẻ được, thời điểm cam kết, dạng biểu diễn, dữ liệu suy ra và cách phục hồi. Cùng một bộ codec phải dùng được lúc mở trang, sau một lệnh đã chấp nhận và khi người dùng quay lại.

Bản nháp có thể khác URL mà vẫn đúng, miễn là giao diện nói rõ kết quả đang thuộc snapshot nào. Ngược lại, bảng kết quả đã chấp nhận không được lặng lẽ khác URL. Hãy chọn push/replace bằng hành trình người dùng, dùng một đường dựng UI có chủ sở hữu, và nói đúng giới hạn của bằng chứng kiểm thử.

## Tài liệu tham khảo

- [WHATWG URL — URL và URLSearchParams](https://url.spec.whatwg.org/#api): Hợp đồng parser/serializer, danh sách cặp và cách thao tác query.
- [WHATWG HTML — History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface): Push, replace, state và điều kiện cập nhật URL.
- [WHATWG HTML — Updating the document](https://html.spec.whatwg.org/multipage/browsing-the-web.html#updating-the-document): Bối cảnh phục hồi Document khi duyệt session history; không thay bằng suy đoán từ một event giả.
- [WAI — Labeling Controls](https://www.w3.org/WAI/tutorials/forms/labels/): Nhãn và quan hệ control được dùng trong form của lab.
- [WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): Cách nghĩ về thông báo kết quả mà không tự chuyển focus.
