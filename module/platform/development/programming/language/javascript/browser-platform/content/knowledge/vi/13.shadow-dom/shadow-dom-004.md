# Theo dõi slotchange và đọc assignedElements

> **Trọng tâm bài học:** Đọc đúng đầu vào đang được gán cho slot và cập nhật tóm tắt khi danh sách hoặc nội dung cần thiết thay đổi. **Nguyên tắc cốt lõi:** slotchange là tín hiệu đọc lại hiện tại, còn việc theo dõi hậu duệ và dừng tài nguyên phải tuân theo hợp đồng riêng của component.

## Mục tiêu học tập

Sau bài này, bạn cần làm được các việc sau:

- Lấy danh sách phần tử được gán trực tiếp bằng `assignedElements()`, thay vì tìm nhầm các phần tử con của chính thẻ slot.
- Chọn `assignedNodes()` khi văn bản thuần cũng là đầu vào có nghĩa.
- Đọc trạng thái ban đầu rõ ràng và dùng `slotchange` làm tín hiệu đọc lại trạng thái hiện tại.
- Tách việc quan sát thay đổi phép gán khỏi việc theo dõi tiêu đề bên trong phần tử đã gán.
- Viết đường kết nối, ngắt kết nối và kết nối lại không nhân đôi listener hoặc giữ observer của nội dung cũ.
- Kiểm thử đúng lớp: mô phỏng logic không thay cho bằng chứng về phân phối slot gốc, thời điểm sự kiện, bàn phím hoặc công nghệ hỗ trợ.


Một component nhận hai thẻ bài học qua slot. Sau đó trang ngoài thêm thẻ thứ ba, đổi thứ tự hoặc sửa tiêu đề bên trong thẻ thứ nhất. Ba việc đều làm giao diện thay đổi, nhưng không phải cả ba đều tạo ra cùng một tín hiệu.

Bài này xây dựng một “kệ bài học” ngoại tuyến để phân biệt **thay đổi danh sách được phân phối**, **thay đổi nội dung của một phần tử đã được phân phối** và **thay đổi cách phần tử được nhìn thấy**. Mục đích không phải đếm số sự kiện cho đẹp: component cần biết khi nào phải đọc lại đầu vào, đọc bằng API nào và ngừng quan sát thứ gì khi bị tháo khỏi trang.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn nên biết cách tạo một autonomous custom element, gắn shadow root, dùng slot mặc định và named slot, đồng thời hiểu DOM cha/con khác với cách nội dung được trình bày qua slot.

Không cần máy chủ, Fetch, thư viện hay tài khoản. Toàn bộ dữ liệu trong phòng thực hành là dữ liệu hư cấu.

## 2. Tín hiệu nào đang thay đổi?

Hãy đặt tên cho ba lớp trước khi viết handler:

| Lớp cần quan sát | Câu hỏi ứng dụng đặt ra | Công cụ phù hợp trong bài |
| --- | --- | --- |
| Danh sách được gán | Những node nào đang thuộc slot này, theo thứ tự nào? | Đọc API gán slot và nghe slotchange |
| Nội dung trong mục được nhận | Tiêu đề bên trong một article đã đổi chưa? | Quan sát đúng subtree được nhận bằng MutationObserver |
| Trình bày và khả năng tương tác | Mục có đang ẩn, bị che hoặc nhận focus được không? | Chính sách riêng và kiểm tra trình duyệt, không suy từ số lượng phần tử được gán |

Một article được gán vẫn có thể mang `hidden`. Một article không có `hidden` vẫn có thể không nằm trong slot đang đọc. Vì vậy “hai phần tử được gán” không đồng nghĩa với “hai mục đang nhìn thấy”, càng không chứng minh “hai mục được đọc đúng bởi trình đọc màn hình”.

Bài tập của ta là quản lý đầu vào component. Không biến phép đếm kỹ thuật thành kết luận về trải nghiệm.

### 2.1. Danh sách được gán không phải DOM con của slot

Với cấu trúc:

```html
<lesson-shelf>
  <article data-lesson>DOM</article>
</lesson-shelf>
```

và trong shadow root có `<slot></slot>`, article vẫn là node con trong light DOM của host. Không có bước chuyển article thành DOM con của slot. Vì vậy `slot.children` và `slot.querySelectorAll("article")` không phải cách lấy các article từ trang ngoài.

Chỉ con trực tiếp phù hợp của host mới tham gia phép gán ở ranh giới này. Một article nằm sâu trong wrapper không tự trở thành một mục được gán riêng. Đây là lý do hợp đồng “mỗi mục là một article con trực tiếp” cần được viết ra, không chỉ ngầm giả định. [Thuật toán tìm slot và slottable của WHATWG DOM](https://dom.spec.whatwg.org/#finding-slots-and-slottables) là cơ sở để đối chiếu quan hệ này.

### 2.2. Đọc phần tử hay đọc mọi node?

`assignedElements()` mặc định trả một mảng các Element được gán trực tiếp. Nó không đưa Text vào mảng. `assignedNodes()` mặc định đọc cả các node được gán, do đó có thể thấy text node mà API phần tử bỏ qua. Kết quả đọc là một mảng ở thời điểm gọi, không phải một collection sống mà bạn giữ mãi rồi mong tự đổi. [Giao diện HTMLSlotElement trong HTML Standard](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element)

Để chọn API, hãy hỏi đầu vào của component là gì:

- Nếu component nhận các thẻ bài học có cấu trúc, mảng Element là điểm bắt đầu hợp lý.
- Nếu component cho phép một đoạn chữ thuần làm nội dung chính, bỏ toàn bộ Text có thể làm hiểu sai trạng thái.
- Nếu cần kiểm tra slot có đầu vào trực tiếp hay không, chỉ nhìn `assignedElements().length` là chưa đủ.

Ví dụ một slot mặc định chỉ nhận một text node chứa `"Ghi chú"`. Khi đó mảng phần tử có thể rỗng, nhưng slot không phải đang dùng fallback. Khoảng trắng xuống dòng trong markup cũng có thể tạo Text được gán cho slot mặc định; nó không phải một bài học hợp lệ theo hợp đồng của ứng dụng.

## 3. Hiểu đúng slotchange

Nghe trực tiếp trên slot giúp đường xử lý rõ ràng:

```js
const slot = shadowRoot.querySelector("slot");
const readCurrentAssignment = () => {
  const elements = slot.assignedElements();
  console.log(elements);
};

slot.addEventListener("slotchange", readCurrentAssignment);
readCurrentAssignment();
```

Đoạn này minh họa hai trách nhiệm khác nhau:

1. **Đăng ký lắng nghe** để nhận các thay đổi về sau.
2. **Chủ động đọc ngay** để dựng trạng thái hiện tại.

Không viết component chỉ đúng nếu may mắn bắt được một sự kiện khởi tạo. Cũng không cần giả định rằng slot đã có dữ liệu ngay trong constructor; dữ liệu con và thời điểm parser/kết nối cần được xử lý ở vòng đời phù hợp.

### 3.1. Thêm, bớt, chuyển slot và đổi thứ tự

Trong phép gán theo tên của bài này, các thao tác sau có thể thay đổi danh sách cần đọc:

- Thêm hoặc bỏ một con trực tiếp phù hợp của host.
- Đổi `slot` của một phần tử để nó chuyển sang slot khác hoặc không còn khớp slot nào.
- Sắp lại thứ tự các phần tử được gán.
- Đổi cấu trúc hoặc tên slot trong shadow tree của một thiết kế khác.

Khi được thông báo, handler không nhận sẵn một bản diff nghiệp vụ kiểu “mục B vừa được thêm”. Hãy đọc lại danh sách hiện tại rồi đối chiếu nếu thật sự cần diff.

Một góc biên khác: thay đổi con fallback trực tiếp của chính slot khi nó không có node được gán cũng có thể làm slot được đưa vào diện thông báo. Vì vậy nhận sự kiện không tự chứng minh mảng `assignedElements()` mặc định đã khác. Đường đọc lại phải an toàn cả khi danh sách nghiệp vụ vẫn rỗng. [WHATWG DOM: các bước chèn và loại bỏ node](https://dom.spec.whatwg.org/#concept-node-insert)

Thuật toán chuẩn gom các slot cần báo và đưa việc thông báo vào cơ chế microtask. Vì thế không dùng “mỗi thao tác DOM tương ứng đúng một callback” làm hợp đồng ứng dụng. Nhiều biến đổi gần nhau có thể được gộp. Bài này luôn suy trạng thái từ dữ liệu hiện tại, không cộng/trừ bộ đếm dựa trên số lần sự kiện. [WHATWG DOM: signaling slot change](https://dom.spec.whatwg.org/#signaling-slot-change)

### 3.2. Sửa cháu bên trong không phải đổi phép gán

Giả sử slot vẫn nhận đúng cùng một article. Khi trang đổi dữ liệu của text node trong `<strong data-title>` bên trong article, danh sách article không đổi. Đừng chờ `slotchange` báo mọi thay đổi sâu bên trong nó. [MDN: slotchange event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/slotchange_event)

Nếu tóm tắt của component phụ thuộc tiêu đề đó, có ba lựa chọn thiết kế thường gặp:

- Chỉ đọc lại khi trang gọi một method công khai.
- Đặt hợp đồng sự kiện nội dung do trang hoặc component con phát ra.
- Dùng MutationObserver giới hạn vào các mục đang được nhận.

Bài này chọn cách thứ ba để quan sát rõ sự khác nhau. Đây là lựa chọn cho ví dụ, không phải quy định rằng mọi slot đều cần MutationObserver.

### 3.3. Không cần chặn sự kiện

`slotchange` là thông báo, không phải yêu cầu người dùng đang chờ phê duyệt. Nó không có ý nghĩa “hủy phép gán” bằng `preventDefault()`. Sự kiện có bubbling nhưng không composed; listener ở document không phải đường quan sát đáng tin cho sự kiện phát trong shadow root. Nghe trực tiếp trên slot hoặc tại shadow root của component mình sở hữu. [WHATWG DOM: notify mutation observers](https://dom.spec.whatwg.org/#notify-mutation-observers)

Nếu trang ngoài cần biết số mục hợp lệ, hãy thiết kế API công khai riêng. Đừng ép trang phụ thuộc tên slot và chi tiết observer nội bộ.

### 3.4. Một đường đồng bộ cho nhiều nguồn gọi

Sơ đồ mô tả chính sách của ứng dụng, không mô phỏng bộ lập lịch native. Kết nối, sự kiện slot, lô thay đổi nội dung hoặc lệnh công khai đều dẫn đến cùng một phép suy trạng thái hiện tại.

```mermaid
flowchart TD
  A["Kết nối hoặc kết nối lại"] --> B["Cài một listener và chủ động đồng bộ"]
  C["Nhận slotchange"] --> D{"Phiên còn hoạt động và host còn kết nối?"}
  E["Nhận lô thay đổi nội dung"] --> D
  F["Gọi refresh"] --> D
  B --> D
  D -->|"Không"| G["Không đọc hoặc ghi đầu ra"]
  D -->|"Có"| H["Đọc nodes và elements hiện tại"]
  H --> I["Chọn article đúng hợp đồng và suy tiêu đề"]
  I --> J["Ngắt observer cũ rồi theo dõi tập article mới"]
  J --> K["Ghi chẩn đoán và tóm tắt trong shadow tree"]
  H --> L{"Có node gán trực tiếp?"}
  L -->|"Không"| M["Báo đang dùng fallback"]
  L -->|"Có"| N["Không suy fallback từ số article"]
  O["Ngắt kết nối"] --> P["Bỏ listener và ngắt observer"]
  P --> G
```

Nhánh không có article nhưng vẫn có Text đi qua “Có” ở phép kiểm tra node trực tiếp. Khi kết nối lại, đọc hiện tại thay cho phát lại một lịch sử mà component không thu thập lúc bị tháo.

## 4. Fallback và flatten không phải cùng một câu hỏi

Hãy tách hai ý định:

- **Tôi được trang ngoài truyền trực tiếp những phần tử nào?**
- **Nếu đi theo quy tắc làm phẳng slot, danh sách nội dung là gì?**

`assignedElements()` không truyền tùy chọn trả các phần tử được gán trực tiếp. Khi không có node gán trực tiếp, nó không tự đưa phần tử fallback vào kết quả mặc định. Với `{ flatten: true }`, thuật toán đi theo việc làm phẳng, có thể lấy fallback và xử lý các slot gặp trong đường phân phối. Đây không phải lệnh tìm đệ quy mọi phần tử con như `querySelectorAll("*")`. [WHATWG HTML: assignedElements](https://html.spec.whatwg.org/multipage/scripting.html#dom-slot-assignedelements)

Trong kệ bài học:

- Danh sách nghiệp vụ lấy từ phép gán trực tiếp.
- Một đoạn `<p>` dự phòng do component sở hữu không được tính thành bài học người dùng truyền vào.
- Chẩn đoán có thể hiển thị cả số phần tử làm phẳng để người học so sánh.
- Điều kiện “đang dùng fallback” căn cứ vào việc không có node gán trực tiếp ở slot này, không chỉ không có article hợp lệ.

Ví dụ slot chỉ nhận một `<div>` không thuộc hợp đồng. Danh sách bài học hợp lệ rỗng nhưng fallback vẫn không thay thế div đó. Component cần báo rõ “có đầu vào nhưng không có mục hợp lệ”, thay vì nói “không có nội dung”.

Tương tự, một mảng phần tử làm phẳng không phải ảnh chụp pixel hay accessibility tree. Bạn vẫn phải kiểm tra giao diện và công nghệ hỗ trợ riêng.

## 5. Hợp đồng của kệ bài học

### 5.1. Đầu vào

Custom element `<lesson-shelf>` trong bài nhận:

- Một Element có `slot="heading"` làm tiêu đề nhìn thấy.
- Các `article[data-lesson]` con trực tiếp, không có named slot, làm mục.
- Trong mỗi mục, phần tử đầu tiên khớp `[data-title]` cung cấp tiêu đề tóm tắt.
- Các Text ở slot mặc định được giữ làm nội dung truyền vào nhưng không tính là bài học.
- Các Element khác trong slot mặc định được thống kê là đầu vào ngoài hợp đồng.

Component không sửa, chuyển hoặc xóa nội dung light DOM để “chuẩn hóa” cho mình.

Các dấu cấu trúc `data-lesson`, `data-key` và `data-title` được coi là ổn định trong một lượt sử dụng. Demo tự theo dõi nội dung node bên trong mục, không tự theo dõi việc trang đổi các attribute đánh dấu ấy. Nếu thay chúng, trang phải gọi `refresh()` khi kệ đang kết nối, hoặc chấp nhận lần đọc lại lúc gắn lại. Đây là giới hạn của hợp đồng demo, không phải giới hạn của MutationObserver.

### 5.2. Đầu ra và chính sách

Component hiển thị:

- Nội dung slot nguyên bản.
- Số node trực tiếp, số Element trực tiếp, số Text và số mục hợp lệ.
- Số Element theo kết quả làm phẳng để đối chiếu fallback.
- Danh sách tóm tắt tiêu đề.
- Các bộ đếm chẩn đoán về lần đọc và nguồn gọi.

Bộ đếm chỉ phục vụ học tập. Không đưa chúng vào API nghiệp vụ, không dùng để chứng minh chuẩn trình duyệt và không đặt một assert cố định “bấm nút này thì chính xác tăng một”.

### 5.3. Thay đổi nào được quan sát?

| Thay đổi | Tín hiệu chính của thiết kế | Điều cần đọc lại |
| --- | --- | --- |
| Thêm article con trực tiếp | slotchange | Danh sách gán và tập subtree cần theo dõi |
| Bỏ article | slotchange | Danh sách và ngừng theo dõi mục đã rời slot |
| Đổi slot của article | slotchange | Danh sách còn thuộc slot mặc định |
| Đảo thứ tự article | slotchange | Thứ tự mục hiện tại |
| Đổi text trong data-title | MutationObserver trên các article được nhận | Nội dung tóm tắt |
| Đặt hidden trên article | Không phải thay đổi danh sách gán | Không đổi phép đếm mục được gán |
| Tách host khỏi document | disconnectedCallback | Dừng tài nguyên của phiên kết nối |
| Nối host lại | connectedCallback và lần đọc chủ động | Tình trạng mới nhất, kể cả đã đổi khi ở ngoài trang |

Observer của bài chỉ theo dõi `childList` và `characterData` trong các mục hợp lệ. Nó không đọc thuộc tính dữ liệu để suy tiêu đề và không theo dõi mọi attribute. Nếu bạn đổi hợp đồng để tiêu đề lấy từ `data-label`, bạn phải bổ sung chính sách attribute tương ứng, không thể mong observer hiện tại tự biết.

## 6. Ví dụ hoàn chỉnh: đọc hiện tại, theo dõi đúng phạm vi

**Dữ kiện và đầu ra đầu-cuối:** host ban đầu có named heading, hai article mang khóa dom và events, cùng một Text trực tiếp. Người dùng thao tác bằng nút ngoài host; sản phẩm giữ nguyên node nguồn và dựng số đếm cùng hai dòng tóm tắt trong shadow tree. Chỉ giữ heading dẫn đến không có mục hợp lệ và dùng fallback; chỉ còn Text dẫn đến không có mục hợp lệ nhưng không dùng fallback.

**Ba quyết định thiết kế:** (1) lấy đầu vào trực tiếp thay vì flatten để không nhận nhầm fallback; (2) gom nguồn gọi vào phép suy hiện tại để không lệ thuộc số callback; (3) giới hạn observer vào các article đang nhận và chỉ ghi shadow tree để tách quyền sở hữu. Các mục 6.1–6.5 phân tích tiếp trạng thái đầu, đổi tập quan sát, vòng phản hồi và kết nối lại.

Lưu toàn bộ đoạn sau thành một tệp HTML UTF-8 và mở bằng trình duyệt có Custom Elements, Shadow DOM và MutationObserver. Không có yêu cầu mạng, lưu trữ hay gửi biểu mẫu.

Nội dung light DOM ban đầu được viết trên một dòng để số Text trực tiếp dễ dự đoán: hai article và một đoạn chữ thuần, không có Text thụt dòng xen giữa. Khi tự định dạng lại markup, số node Text có thể khác mà số mục hợp lệ vẫn bằng hai.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thực hành slotchange</title>
  <style>
    body { font: 1rem/1.6 system-ui; max-width: 68rem; margin: 2rem auto; padding: 0 1rem; }
    .controls { display: flex; flex-wrap: wrap; gap: .5rem; margin-block: 1rem; }
    button { font: inherit; padding: .4rem .75rem; }
    button:focus-visible { outline: 3px solid #1261a0; outline-offset: 3px; }
    lesson-shelf { display: block; }
    article[data-lesson] { padding: .5rem; border-inline-start: .25rem solid #48725c; }
    #action-status { min-height: 1.7em; }
    .hint { color: #333; }
  </style>
</head>
<body>
  <h1>Phân biệt phép gán và nội dung bên trong</h1>
  <p class="hint">
    Các nút chỉ thay dữ liệu giả ở máy này. Nhật ký kỹ thuật không phải
    bằng chứng về thông báo của trình đọc màn hình.
  </p>

  <div class="controls" aria-label="Thao tác với dữ liệu thử">
    <button id="add" type="button">Thêm bài</button>
    <button id="remove" type="button">Bỏ bài cuối</button>
    <button id="reorder" type="button">Đưa bài đầu xuống cuối</button>
    <button id="rename" type="button">Sửa chữ tiêu đề bài đầu</button>
    <button id="park" type="button">Chuyển slot bài đầu</button>
    <button id="hide" type="button">Đổi hidden bài đầu</button>
    <button id="clear" type="button">Chỉ giữ tiêu đề</button>
    <button id="reset" type="button">Đặt lại dữ liệu</button>
    <button id="read" type="button">Đọc lại chủ động</button>
    <button id="detach" type="button">Tách kệ khỏi trang</button>
    <button id="attach" type="button">Gắn kệ trở lại</button>
  </div>
  <p id="action-status" role="status"></p>

  <div id="mount">
    <lesson-shelf id="shelf"><span slot="heading">Kệ bài học ngoại tuyến</span><article data-lesson data-key="dom"><strong data-title>DOM căn bản</strong><p>Đọc và cập nhật node.</p></article><article data-lesson data-key="events"><strong data-title>Sự kiện</strong><p>Quản lý listener theo vòng đời.</p></article>Ghi chú chữ thuần.</lesson-shelf>
  </div>

  <template id="shelf-template">
    <style>
      :host { display: block; border: 2px solid #40586d; padding: 1rem; }
      h2 { margin-block-start: 0; }
      .source { border: 1px dashed #677; padding: .75rem; margin-block: 1rem; }
      .diagnostics { background: #f0f4f7; color: #172333; padding: .75rem; }
      .diagnostics p { margin-block: .3rem; }
      ul { padding-inline-start: 1.5rem; }
    </style>
    <section>
      <h2><slot name="heading">Kệ bài học</slot></h2>
      <p>Nội dung được truyền vào:</p>
      <div class="source">
        <slot data-items><p data-fallback>Chưa có nội dung trực tiếp.</p></slot>
      </div>
      <div class="diagnostics">
        <p data-counts></p>
        <p data-fallback-state></p>
        <p data-counters></p>
      </div>
      <h3>Tóm tắt các article đúng hợp đồng</h3>
      <ul data-summary></ul>
      <p data-empty hidden>Không có article hợp lệ trong slot mặc định.</p>
    </section>
  </template>

  <script>
  (() => {
    "use strict";

    const byId = (id) => document.getElementById(id);
    const status = byId("action-status");
    const required = [
      "customElements" in window,
      "attachShadow" in HTMLElement.prototype,
      "MutationObserver" in window,
      "HTMLSlotElement" in window
        && "assignedElements" in HTMLSlotElement.prototype
    ];
    if (!required.every(Boolean)) {
      status.textContent = "Môi trường thiếu API cho phòng thực hành.";
      document.querySelectorAll(".controls button").forEach((button) => {
        button.disabled = true;
      });
      return;
    }

    const normalizeTitle = (text) =>
      String(text ?? "").replace(/\s+/gu, " ").trim();

    function readAssignment(slot) {
      const nodes = slot.assignedNodes();
      const elements = slot.assignedElements();
      const itemElements = elements.filter((element) =>
        element.localName === "article"
        && element.hasAttribute("data-lesson")
      );
      const items = itemElements.map((element, index) => ({
        key: element.getAttribute("data-key") || "muc-" + (index + 1),
        title: normalizeTitle(
          element.querySelector("[data-title]")?.textContent
        ) || "(chưa có tiêu đề)"
      }));

      return {
        itemElements,
        items,
        nodeCount: nodes.length,
        elementCount: elements.length,
        textCount: nodes.filter((node) => node.nodeType === 3).length,
        ignoredElementCount: elements.length - itemElements.length,
        flattenedElementCount: slot.assignedElements({ flatten: true }).length,
        usesFallback: nodes.length === 0
      };
    }

    class LessonShelf extends HTMLElement {
      #slot;
      #counts;
      #fallbackState;
      #counters;
      #summary;
      #empty;
      #observer;
      #active = false;
      #reads = 0;
      #slotEvents = 0;
      #contentBatches = 0;

      #onSlotChange = () => {
        if (!this.#active || !this.isConnected) return;
        this.#slotEvents += 1;
        this.#sync("slotchange");
      };

      #onContentChange = () => {
        if (!this.#active || !this.isConnected) return;
        this.#contentBatches += 1;
        this.#sync("nội dung trong article");
      };

      constructor() {
        super();
        const root = this.attachShadow({ mode: "open" });
        root.append(
          document.importNode(byId("shelf-template").content, true)
        );
        this.#slot = root.querySelector("[data-items]");
        this.#counts = root.querySelector("[data-counts]");
        this.#fallbackState = root.querySelector("[data-fallback-state]");
        this.#counters = root.querySelector("[data-counters]");
        this.#summary = root.querySelector("[data-summary]");
        this.#empty = root.querySelector("[data-empty]");
        this.#observer = new MutationObserver(this.#onContentChange);
      }

      connectedCallback() {
        if (this.#active) return;
        this.#active = true;
        this.#slot.addEventListener("slotchange", this.#onSlotChange);
        this.#sync("kết nối: đọc chủ động");
      }

      disconnectedCallback() {
        this.#active = false;
        this.#slot.removeEventListener("slotchange", this.#onSlotChange);
        this.#observer.disconnect();
      }

      refresh() {
        if (!this.#active || !this.isConnected) return false;
        this.#sync("refresh: đọc chủ động");
        return true;
      }

      #sync(reason) {
        if (!this.#active || !this.isConnected) return;
        const model = readAssignment(this.#slot);
        this.#reads += 1;

        // Chỉ giữ các mục hiện đang thuộc hợp đồng.
        this.#observer.disconnect();
        for (const element of model.itemElements) {
          this.#observer.observe(element, {
            subtree: true,
            childList: true,
            characterData: true
          });
        }

        this.#counts.textContent =
          "Trực tiếp: " + model.nodeCount + " node; "
          + model.elementCount + " Element; "
          + model.textCount + " Text; "
          + model.items.length + " bài hợp lệ; "
          + model.ignoredElementCount + " Element ngoài hợp đồng.";

        this.#fallbackState.textContent =
          "Fallback: " + (model.usesFallback ? "đang dùng" : "không dùng")
          + ". Số Element khi flatten: "
          + model.flattenedElementCount + ".";

        this.#counters.textContent =
          "Lần đọc: " + this.#reads
          + "; slotchange đã xử lý: " + this.#slotEvents
          + "; lô nội dung đã xử lý: " + this.#contentBatches
          + "; nguồn mới nhất: " + reason + ".";

        const fragment = this.ownerDocument.createDocumentFragment();
        for (const item of model.items) {
          const li = this.ownerDocument.createElement("li");
          li.textContent = item.key + ": " + item.title;
          fragment.append(li);
        }
        this.#summary.replaceChildren(fragment);
        this.#empty.hidden = model.items.length !== 0;
      }
    }

    // Tệp này là một demo độc lập, chỉ đăng ký tên một lần.
    customElements.define("lesson-shelf", LessonShelf);

    const shelf = byId("shelf");
    const mount = byId("mount");
    let sequence = 2;
    let renameCount = 0;

    const sourceArticles = () => Array.from(shelf.children).filter(
      (element) => element.matches("article[data-lesson]")
    );

    const report = (message) => {
      status.textContent = message;
    };

    function makeArticle(key, title) {
      const article = document.createElement("article");
      article.setAttribute("data-lesson", "");
      article.setAttribute("data-key", key);
      const strong = document.createElement("strong");
      strong.setAttribute("data-title", "");
      strong.textContent = title;
      const text = document.createElement("p");
      text.textContent = "Nội dung minh họa ngoại tuyến.";
      article.append(strong, text);
      return article;
    }

    function resetData() {
      sequence = 2;
      renameCount = 0;
      const heading = document.createElement("span");
      heading.slot = "heading";
      heading.textContent = "Kệ bài học ngoại tuyến";
      shelf.replaceChildren(
        heading,
        makeArticle("dom", "DOM căn bản"),
        makeArticle("events", "Sự kiện"),
        document.createTextNode("Ghi chú chữ thuần.")
      );
      report("Đã đặt lại hai bài và một Text trực tiếp.");
    }

    byId("add").addEventListener("click", () => {
      sequence += 1;
      shelf.append(makeArticle("them-" + sequence, "Bài thêm " + sequence));
      report("Đã thêm một article con trực tiếp.");
    });

    byId("remove").addEventListener("click", () => {
      const articles = sourceArticles();
      const last = articles[articles.length - 1];
      if (!last) {
        report("Không có article để bỏ.");
        return;
      }
      last.remove();
      report("Đã bỏ article cuối trong light DOM.");
    });

    byId("reorder").addEventListener("click", () => {
      const articles = sourceArticles();
      if (articles.length < 2) {
        report("Cần ít nhất hai article để đổi thứ tự.");
        return;
      }
      shelf.append(articles[0]);
      report("Đã đưa article đầu light DOM xuống cuối.");
    });

    byId("rename").addEventListener("click", () => {
      const first = sourceArticles()[0];
      if (!first) {
        report("Không có article để sửa tiêu đề.");
        return;
      }
      renameCount += 1;
      const title = first.querySelector("[data-title]");
      // Với dữ liệu của demo, strong có đúng một Text con.
      title.firstChild.data = "Tiêu đề được sửa " + renameCount;
      report("Đã sửa CharacterData bên trong article, không thay article.");
    });

    byId("park").addEventListener("click", () => {
      const first = sourceArticles()[0];
      if (!first) {
        report("Không có article để đổi slot.");
        return;
      }
      if (first.getAttribute("slot") === "parking") {
        first.removeAttribute("slot");
        report("Đã trả article đầu về slot mặc định.");
      } else {
        first.setAttribute("slot", "parking");
        report("Đã chuyển article đầu sang tên parking không có slot khớp.");
      }
    });

    byId("hide").addEventListener("click", () => {
      const first = sourceArticles()[0];
      if (!first) {
        report("Không có article để đổi hidden.");
        return;
      }
      first.hidden = !first.hidden;
      report("Đã đổi hidden; phép gán article không bị đổi bởi thao tác này.");
    });

    byId("clear").addEventListener("click", () => {
      const heading = Array.from(shelf.children).find(
        (element) => element.getAttribute("slot") === "heading"
      );
      shelf.replaceChildren(...(heading ? [heading] : []));
      report("Đã bỏ mọi đầu vào của slot mặc định, giữ named heading.");
    });

    byId("reset").addEventListener("click", resetData);

    byId("read").addEventListener("click", () => {
      report(shelf.refresh()
        ? "Đã chủ động đọc và đồng bộ hiện tại."
        : "Kệ chưa kết nối; chưa chạy refresh.");
    });

    byId("detach").addEventListener("click", () => {
      if (!shelf.isConnected) {
        report("Kệ đã ở ngoài trang.");
        return;
      }
      shelf.remove();
      report("Đã tách kệ. Có thể sửa dữ liệu rồi gắn lại.");
    });

    byId("attach").addEventListener("click", () => {
      if (shelf.isConnected) {
        report("Kệ đang ở trên trang.");
        return;
      }
      mount.append(shelf);
      report("Đã gắn lại kệ; connectedCallback đọc hiện tại.");
    });

    report("Sẵn sàng. Bắt đầu từ hai article và một Text trực tiếp.");
  })();
  </script>
</body>
</html>
```

### 6.1. Đọc trạng thái đầu tiên như thế nào?

Khi được nâng cấp và kết nối, instance cài listener rồi chạy `#sync` chủ động. Do đó danh sách tóm tắt không cần chờ một lần bấm. Các slot event khởi tạo còn chờ có thể khiến component đọc thêm; việc đọc lặp không được làm dữ liệu sai.

Sau khi trang ổn định, với markup nguyên bản:

- Slot mặc định nhận hai article và một Text.
- `assignedElements()` cho hai article.
- Có hai bài hợp lệ, không dùng fallback.
- Danh sách tóm tắt giữ thứ tự DOM căn bản, Sự kiện.
- Named heading không lọt vào danh sách mục.

Đây là **kỳ vọng kiểm thử** để bạn xác minh trên trình duyệt, không phải một bản ghi rằng môi trường biên soạn đã chạy và quan sát kết quả native.

### 6.2. Vì sao không dùng flatten làm danh sách nghiệp vụ?

Bấm “Chỉ giữ tiêu đề” bỏ toàn bộ node ở slot mặc định. Component vẫn có một `<p data-fallback>` trong shadow tree. Nếu đếm phần tử làm phẳng như dữ liệu bên ngoài, bạn sẽ báo nhầm một bài học đang tồn tại.

Trong code, `items` được suy từ `elements` mặc định. `flattenedElementCount` chỉ là chẩn đoán. Không có nhánh nào biến fallback thành article đầu vào hoặc chuyển fallback về light DOM.

Sự tách biệt này cũng khiến thông báo rỗng chính xác hơn. “Không có article hợp lệ” là nhận xét về hợp đồng dữ liệu; “đang dùng fallback” là nhận xét về phép gán. Hai cờ có thể khác nhau.

### 6.3. Vì sao quan sát lại tập article sau mỗi lần đọc?

Giả sử kệ đang theo dõi article A và B. Trang chuyển A sang tên slot không khớp. Nếu observer vẫn gắn vào A, những lần sửa tiêu đề A về sau có thể khiến component tính lại dù A không còn là đầu vào được nhận.

Mỗi lần `#sync` trong demo:

1. Đọc danh sách mới.
2. Ngắt toàn bộ đăng ký observer cũ.
3. Chỉ quan sát các article hợp lệ của danh sách mới.
4. Cập nhật phần chẩn đoán và tóm tắt do component sở hữu.

Nếu nội dung đổi rồi article bị bỏ trước lúc callback được giao, lần đọc vẫn lấy trạng thái hiện tại. Component này không cần bảo tồn lịch sử mọi thay đổi trung gian; nó cần kết quả cuối khớp danh sách hiện hành.

Với danh sách rất lớn, bạn có thể đối chiếu Set cũ/mới để giữ những đăng ký không đổi. Nhưng hãy đo trước, và giữ cách xử lý node rời slot thật rõ. Tối ưu không được đổi ý nghĩa hợp đồng.

### 6.4. Vì sao render không tạo vòng lặp observer?

Observer chỉ gắn vào những article light DOM đã chọn. `#sync` ghi vào các node chẩn đoán trong shadow tree, không sửa article hoặc tiêu đề nguồn. Hai miền ghi/đọc không chồng lên nhau theo thiết kế của demo.

Khi điều chỉnh ví dụ, đừng vừa quan sát toàn bộ host bằng `subtree: true` vừa tự sửa nội dung truyền vào trong mỗi callback. Một lần “thêm class cho đẹp” hoặc “bọc lại tiêu đề” có thể tạo chuỗi phản hồi khó chẩn đoán. Hãy quyết định ai sở hữu dữ liệu đó trước.

Tùy chọn của MutationObserver phải phản ánh thứ cần theo dõi: `childList` cho thêm/bớt node con, `characterData` cho dữ liệu Text, `subtree` để mở rộng xuống bên trong các mục đã chọn. [MDN: MutationObserver.observe](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/observe)

### 6.5. Điều gì xảy ra khi tách rồi gắn lại?

Nút điều khiển nằm ngoài host nên vẫn hoạt động khi kệ bị tháo. Bạn có thể tách kệ, thêm bài hoặc sửa tiêu đề, rồi gắn lại.

Lúc tách, phiên quan sát được dừng. Lúc gắn, component không giả định đã nghe được mọi việc xảy ra khi ở ngoài trang: nó cài lại listener và đọc một lần hiện tại. Các arrow function làm handler giữ identity ổn định để `removeEventListener` tháo đúng listener.

Bộ đếm chẩn đoán không đặt lại theo mỗi phiên, nhưng dữ liệu hiển thị luôn được suy lại. Đừng viết bài kiểm thử phụ thuộc số chính xác của callback còn chờ từ một chu kỳ trước; hãy kiểm tra không nhân đôi listener và kết quả sau cùng đúng.

Demo không hỗ trợ di chuyển host sang document khác, thay thế shadow template, ghi lại nội dung private hoặc đăng ký tên lần hai. Muốn mở rộng sang adoption hoặc hot reload, bạn phải thiết kế thêm vòng đời tài nguyên và registry tương ứng.

## 7. Đi qua từng thí nghiệm có kiểm soát

Mỗi ca dưới đây nên bắt đầu bằng “Đặt lại dữ liệu”, rồi chờ giao diện ổn định. Quan sát cả nội dung slot lẫn danh sách tóm tắt. Không dùng số callback tuyệt đối làm chuẩn đạt.

| Ca | Thao tác | Kỳ vọng cần kiểm tra |
| --- | --- | --- |
| 1 | Mở trang nguyên bản | Hai mục hợp lệ, ba node trực tiếp, không fallback |
| 2 | Thêm bài | Mục mới xuất hiện đúng thứ tự và được đưa vào tập quan sát |
| 3 | Bỏ bài cuối | Mục bị bỏ không còn trong tóm tắt |
| 4 | Đưa bài đầu xuống cuối | Thứ tự tóm tắt đổi theo phần tử được gán |
| 5 | Sửa chữ tiêu đề bài đầu | Tóm tắt đổi nhờ quan sát nội dung, article vẫn là cùng node |
| 6 | Chuyển slot bài đầu | Article ấy rời slot mặc định; số mục hợp lệ giảm |
| 7 | Chuyển slot lần nữa | Article trở về vị trí phù hợp trong thứ tự light DOM |
| 8 | Đổi hidden | Phần trình bày có thể thay đổi, số mục được gán không giảm vì hidden |
| 9 | Bỏ hai article nhưng để Text | Không có mục hợp lệ, nhưng không dùng fallback |
| 10 | Chỉ giữ tiêu đề | Slot mặc định không có node trực tiếp; fallback xuất hiện |
| 11 | Tách, sửa dữ liệu, gắn lại | Lần đọc lúc kết nối lại cho kết quả mới nhất |
| 12 | Đọc lại nhiều lần | Không thêm article, không đổi thứ tự và không tự sinh vòng lặp |

Với ca 5, nhìn bộ đếm sau khi khởi tạo đã yên. Một sự kiện khởi tạo còn chờ không có nghĩa việc sửa Text tạo ra slotchange. Để kết luận về nguồn sự kiện, cần tách các thao tác theo lượt và ghi trạng thái trước/sau.

Với ca 6, nút chọn “article đầu light DOM”, không phải “article đầu đang được gán”. Nhờ vậy bấm lại cùng nút có thể trả đúng article về slot mặc định. Đây là chủ ý của bộ điều khiển thử nghiệm.

Với ca 9, thực hiện bỏ bài cuối hai lần sau khi đặt lại. Text vẫn tồn tại. Đừng sửa ca này thành “Chỉ giữ tiêu đề”, vì hai thao tác kiểm tra hai nhánh khác nhau.

## 8. Khi nào cần đọc thêm assignedNodes hoặc flatten?

### 8.1. Kiểm tra đúng trạng thái rỗng

Một component nhận nội dung tự do không thể quyết định “không có nội dung” chỉ bằng số Element. Nếu bài toán có chính sách bỏ qua khoảng trắng, hãy nói rõ đó là chính sách ứng dụng và xử lý Text có chủ đích.

Ví dụ hàm sau nhận một mảng node đã đọc, bỏ Comment và Text toàn khoảng trắng theo chính sách riêng. Nó **không** mô phỏng thuật toán slot của trình duyệt và cũng không kiểm tra khả năng nhìn thấy:

```js
function hasMeaningfulInput(nodes) {
  return nodes.some((node) => {
    if (node.nodeType === 1) return true;
    return node.nodeType === 3 && node.data.trim() !== "";
  });
}
```

Dùng nó để đưa ra phản hồi dữ liệu có thể phù hợp. Nhưng nếu một Text khoảng trắng vẫn được gán, chính sách “không có nội dung có nghĩa” không tự làm fallback của trình duyệt xuất hiện. Hai trạng thái phải được quản lý riêng.

### 8.2. Không dùng flatten để tìm mọi hậu duệ

Nếu slot nhận một article chứa p, strong và button, làm phẳng không biến tất cả các hậu duệ đó thành một mảng các phần tử độc lập. Nếu hợp đồng cần tìm một tiêu đề trong từng article, hãy duyệt article rồi dùng querySelector theo hợp đồng, giống demo.

Khi có component lồng nhau và tái phân phối slot, hãy vẽ đúng từng host, shadow root và slot trước khi chọn flatten. Đừng thêm tùy chọn chỉ để kết quả “có vẻ đầy hơn”. [MDN: assignedElements và tùy chọn flatten](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/assignedElements)

### 8.3. Mảng cũ không phải trạng thái mới

Giữ một mảng trả về rồi đổi light DOM không biến mảng ấy thành danh sách cập nhật. Đọc mới trong handler. Nếu cần diff, so danh tính node cũ/mới rồi định nghĩa rõ “đổi chỗ” khác “đổi nội dung”.

Đừng giữ mảng node cũ vô thời hạn chỉ để làm nhật ký. Nếu chỉ cần lịch sử chẩn đoán, có thể lưu bản ghi text hoặc khóa do ứng dụng quản lý, đồng thời đặt giới hạn số bản ghi. Một snapshot DOM có thể tiếp tục giữ tham chiếu đến node đã rời giao diện.

## 9. Kiểm thử theo đúng bằng chứng

### 9.1. Kiểm tra logic ứng dụng

Có thể mô phỏng `assignedElements` trả về các Element thử, rồi kiểm tra:

- Hàm chỉ nhận article có data-lesson.
- Thứ tự đầu ra giữ thứ tự đầu vào.
- Tiêu đề được chuẩn hóa và có giá trị dự phòng.
- Text không làm tăng số Element nhưng ảnh hưởng số node.
- Kết quả flatten không bị dùng làm danh sách mục.
- Observer cũ bị ngắt trước khi quan sát tập mới.
- Render chỉ ghi các node nội bộ, không xóa hay di chuyển node nguồn.

Các phép kiểm tra này có ích cho lỗi của mã do mình viết. Chúng không chứng minh trình duyệt thực hiện phép gán giống mock.

### 9.2. Kiểm tra trên trình duyệt thật

Để xác minh phần nền tảng, cần chạy tệp trên môi trường có API gốc và ghi:

- Tên/phiên bản trình duyệt, hệ điều hành và bản tệp.
- Các thao tác đúng thứ tự, dữ liệu trước/sau và kỳ vọng.
- Quan sát identity của node khi đổi nội dung so với khi thay node.
- Phép gán và cập nhật giao diện sau khi callback được giao.
- Trường hợp văn bản thuần, khoảng trắng, named slot và fallback.
- Chu kỳ tách/gắn lại nhiều lần, không nhân đôi phản ứng.

Có thể lấy snapshot kết quả ở một bước đã ổn định và assert theo nội dung. Tránh `setTimeout` với một thời gian rất ngắn rồi tuyên bố đó là bảo đảm tiêu chuẩn cho mọi trình duyệt. Công cụ kiểm thử nên chờ điều kiện cụ thể và có thời hạn báo lỗi.

### 9.3. Bàn phím và công nghệ hỗ trợ

Các nút ngoài host là button gốc. Kệ không tự chuyển focus khi tóm tắt đổi, còn vùng status ngoài thông báo hành động của bộ điều khiển. Tuy nhiên điều đó chỉ mô tả ý định thiết kế.

Bạn vẫn phải kiểm tra Tab/Shift+Tab, focus nhìn thấy và cách trình đọc màn hình đọc các mục được phân phối. Không suy rằng metadata hoặc danh sách DOM đúng thì thứ tự đọc và thông báo thực tế chắc chắn đúng.

Trong môi trường chỉ chạy kiểm tra cú pháp hoặc mock, ghi rõ “chưa kiểm thử native slot, trình duyệt, bàn phím và AT”. Không đổi câu đó thành “đã PASS” chỉ vì tất cả unit test xanh. Demo cũng không phải chứng nhận đáp ứng WCAG.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa trong phạm vi bài |
| --- | --- | --- |
| Đếm không ra article được truyền vào | Dùng slot.children hoặc querySelector trên slot | Dùng assignedElements cho danh sách gán |
| Component có dữ liệu nhưng tóm tắt ban đầu rỗng | Chỉ nghe sự kiện về sau | Cài listener rồi đọc chủ động lúc kết nối |
| Sửa tiêu đề nhưng tóm tắt không đổi | Mong slotchange theo dõi mọi cháu | Chọn method, sự kiện nội dung hoặc observer đúng phạm vi |
| Không có Element nên báo fallback sai | Text vẫn đang được gán | Đối chiếu assignedNodes cho điều kiện gán rỗng |
| Đếm fallback thành bài học | Dùng flatten cho danh sách nghiệp vụ | Tách đầu vào trực tiếp và nội dung làm phẳng |
| Một thao tác tăng nhiều lần đọc | Cả slotchange và observer có thể dẫn đến đọc lại | Giữ đồng bộ idempotent, kiểm tra kết quả thay vì callback tuyệt đối |
| Sửa mục đã rời slot vẫn làm kệ hoạt động | Observer giữ subtree cũ | Cập nhật tập quan sát theo danh sách mới |
| Render dẫn đến chuỗi callback | Quan sát chính miền mình đang ghi | Tách nguồn light DOM khỏi đầu ra shadow DOM |
| Đặt hidden làm số đếm “sai” | Nhầm được gán với đang nhìn thấy | Đặt tên phép đếm rõ và kiểm tra trình bày riêng |
| Document không nhận slotchange | Dựa vào sự kiện không composed vượt shadow root | Nghe trực tiếp tại slot của component |
| Gắn lại thì phản ứng bị nhân đôi | Cài listener mới mà không tháo đúng hàm cũ | Giữ identity handler, dọn phiên và đọc lại |
| Wrapper chứa nhiều article chỉ được tính một node | Nhầm hậu duệ với con trực tiếp được gán | Chốt hợp đồng hoặc thiết kế parser nội dung riêng |

Nếu chỉ thay phần tử bằng clone để “sửa cập nhật”, bạn có thể làm mất identity, trạng thái và listener do trang ngoài sở hữu. Hãy xác định sai ở việc đọc danh sách, quan sát nội dung hay render trước khi thay dữ liệu.

## Bài thực hành

Mỗi bài làm trên một bản sao riêng với dữ liệu hư cấu. Ghi dự đoán trước khi chạy, rồi ghi quan sát và phần chưa chạy. Đáp án là lời giải đối chiếu, không phải biên bản đã thử native.

### Bài 1. Rỗng về nghiệp vụ nhưng chưa fallback

Sau “Đặt lại dữ liệu”, bỏ hai article nhưng giữ đoạn chữ thuần. Ghi bốn giá trị: số node trực tiếp, số Element trực tiếp, số bài hợp lệ và trạng thái fallback.

### Bài 2. Phần tử ngoài hợp đồng

Thêm một `<div>` con trực tiếp, không có slot, chứa dòng chữ “Ghi chú bổ sung”. Không gắn data-lesson. Yêu cầu kệ vẫn trình bày đầu vào ấy nhưng không liệt kê nó thành bài.

### Bài 3. Cùng node, chữ khác

Giữ tham chiếu article đầu rồi sửa dữ liệu Text của tiêu đề. Kiểm tra article trước/sau có cùng identity, và dự đoán vì sao tóm tắt có thể cập nhật dù danh sách gán không đổi.

### Bài 4. Tiêu đề chuyển sang thuộc tính

Thiết kế một biến thể: tiêu đề nghiệp vụ lấy từ `data-label` của article, không lấy textContent. Viết hợp đồng missing/empty và sửa đúng phạm vi quan sát.

Quy ước missing, rỗng và chỉ khoảng trắng đều cho “(chưa có tiêu đề)”. Nộp thay đổi ở bộ đọc, options observer, dữ liệu ban đầu/hàm tạo và nút đổi tiêu đề để biến thể chạy đầu-cuối; render không ghi ngược nguồn.

### Bài 5. Phòng ngừa rò tài nguyên qua mười chu kỳ

Lập một quy trình tách/gắn mười lần, có thay dữ liệu khi kệ ở ngoài trang. Yêu cầu cuối cùng hiển thị đúng dữ liệu hiện tại và không nhân đôi listener.

Ở chu kỳ thứ k, đổi tiêu đề article đầu thành “Lượt k” khi host đang tháo. Ghi điều kiện chờ hữu hạn, kiểm tra cùng instance và tập observer sau khi chuyển một article ra khỏi slot; không suy thu hồi bộ nhớ từ tổng reads.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

Sau khi bỏ hai article từ dữ liệu đã đặt lại: **1 node trực tiếp, 0 Element trực tiếp, 0 bài hợp lệ, không dùng fallback**. Named heading không thuộc slot mặc định; Text “Ghi chú chữ thuần.” vẫn được gán. Số bài bằng không là kết luận về hợp đồng article, không phải về việc không còn node.

Nếu đã tự định dạng lại markup, hãy đếm cả các Text thụt dòng; chúng có thể đổi số node nhưng không tự tạo article.

**Lưu ý đối chiếu:** Text vẫn là đầu vào slot mặc định; số bài hợp lệ bằng không không kéo theo phép gán rỗng. Nếu markup đã tự định dạng lại, kiểm tra cả các Text khoảng trắng thay vì chép số của bản gốc.

### Đáp án Bài 2

Trên bản sao mới đang kết nối, chạy riêng đoạn sau trong Console:

```js
const shelfForExtra = document.getElementById("shelf");
const extra = document.createElement("div");
extra.textContent = "Ghi chú bổ sung";
shelfForExtra.append(extra);
```

Kỳ vọng với dữ liệu nguyên bản: **4 node, 3 Element, 2 bài hợp lệ, 1 Element ngoài hợp đồng**, không dùng fallback. Div là con trực tiếp nhận slot mặc định nhưng không khớp bộ lọc article/data-lesson. Nó vẫn được giữ trong light DOM; render tóm tắt không được tự ý xóa nguồn. Khi thử tích hợp, chờ điều kiện kết quả dự kiến trong thời hạn công bố và ghi môi trường; bản thân đoạn thao tác không là biên bản đã thử native.

**Lưu ý đối chiếu:** số Element trực tiếp tăng, số Element ngoài hợp đồng tăng, danh sách items không đổi. Không dùng component để tự ý xóa div.

### Đáp án Bài 3

Đoạn thay đổi sau giữ nguyên cả article và Text:

```js
const shelfForRename = document.getElementById("shelf");
const originalArticle = shelfForRename.querySelector("article[data-lesson]");
const originalTitleText = originalArticle.querySelector("[data-title]").firstChild;
originalTitleText.data = "DOM và node";
console.log(
  shelfForRename.querySelector("article[data-lesson]") === originalArticle
);
```

Kỳ vọng identity article vẫn true; danh sách hai article và thứ tự không đổi; dòng tóm tắt đầu thành “dom: DOM và node”. Observer nội dung với characterData/subtree có trách nhiệm báo đọc lại. Nếu harness chỉ gọi callback thủ công, kết luận giới hạn ở logic ứng dụng; không ghi đã xác minh sự kiện native.

**Lưu ý đối chiếu:** phân biệt callback observer nội dung với slotchange. Nếu thao tác quá sớm sau khởi tạo, làm lại sau khi các cập nhật ban đầu đã ổn định; không suy nguồn sự kiện từ một bộ đếm tổng thiếu mốc.

### Đáp án Bài 4

Quy ước missing, rỗng hoặc toàn khoảng trắng đều cho “(chưa có tiêu đề)”. Trong object literal của items.map, thay riêng biểu thức title bằng:

```js
title: normalizeTitle(element.getAttribute("data-label"))
  || "(chưa có tiêu đề)"
```

Đây là một thuộc tính object, không phải câu lệnh chạy riêng. Giữ hàm normalizeTitle có sẵn để null, chuỗi rỗng và khoảng trắng đều đi tới fallback. Trong vòng lặp observe hiện có của #sync, dùng:

```js
this.#observer.observe(element, {
  subtree: true,
  childList: true,
  characterData: true,
  attributes: true,
  attributeFilter: ["data-label"]
});
```

Giữ childList/characterData để không làm mất khả năng theo dõi nội dung đang giải thích trong bài; thêm attributes với đúng tên mới. Vì subtree bật, data-label trên hậu duệ cũng có thể gây lần đọc dư, nhưng bộ đọc vẫn chỉ lấy label của article. Muốn tối thiểu hóa có thể tách observer thuộc tính chỉ trên article; khi ấy phải dọn cả hai observer, là một mở rộng riêng.

Để biến thể chạy đầu-cuối: thêm data-label="DOM căn bản" và data-label="Sự kiện" cho hai article markup. Trong makeArticle(key, title), thêm article.setAttribute("data-label", title) ngay sau data-key; resetData dùng hàm này nên cũng nhận label. Thay toàn bộ handler rename của bản sao bằng:

```js
byId("rename").addEventListener("click", () => {
  const first = sourceArticles()[0];
  if (!first) {
    report("Không có article để sửa nhãn.");
    return;
  }
  renameCount += 1;
  first.setAttribute("data-label", "Nhãn được sửa " + renameCount);
  report("Đã sửa data-label; không ghi đè tiêu đề nguồn.");
});
```

Đoạn này nằm trong closure demo, nơi có byId/sourceArticles/report/renameCount; không dán nguyên vào Console ngoài closure và không cài thêm bên cạnh handler cũ. Đổi chữ nút thành “Sửa nhãn bài đầu” cho sát ý nghĩa mới. Kiểm tra riêng missing, "", "   " và "DOM có nhãn": ba ca đầu cho fallback, ca cuối cho chữ chuẩn hóa. Render chỉ đọc label và ghi đầu ra, không ghi ngược nguồn.

**Lưu ý đối chiếu:** việc thêm `attributes: true` phải đi cùng `attributeFilter: ["data-label"]` nếu đó là thuộc tính duy nhất cần theo dõi. Đọc lại giá trị khi kết nối và khi danh sách gán đổi; không bật quan sát mọi thuộc tính rồi dùng render để ghi ngược data-label.

### Đáp án Bài 5

Một quy trình đạt yêu cầu:

1. Đặt lại dữ liệu và giữ tham chiếu host/article đầu; ghi trạng thái đầu ổn định.
2. Với k từ 1 đến 10, remove cùng host; kiểm tra refresh trả false khi ngoài trang. Sửa Text tiêu đề article đang giữ thành “Lượt k”.
3. Gắn đúng host về mount, không clone. Chờ điều kiện tóm tắt chứa đúng “dom: Lượt k” trong một thời hạn kiểm thử được công bố, rồi ghi kết quả. Không dùng một khoảng chờ ngắn cố định như bảo đảm của chuẩn.
4. Rà mã: handler giữ identity, active bảo vệ cài listener, disconnect tháo listener và ngắt observer. Trong harness, đếm số đăng ký đang hoạt động mỗi phiên; không cộng mọi lần gọi add qua nhiều phiên thành lỗi trùng.
5. Sau lượt mười, chuyển article đầu sang parking và chờ mô hình bỏ nó. Xác nhận tập observe mới chỉ còn article được nhận; sau khi lô cũ đã xử lý, sửa Text article bị loại không được làm nó xuất hiện lại.
6. Ghi môi trường, thao tác, điều kiện chờ, quan sát và phần chưa chạy. Tổng reads có thể tăng vì đọc chủ động hoặc nhiều nguồn báo; không dùng nó để kết luận rò bộ nhớ.

Cleanup đúng thiết kế và mock không chứng minh bộ nhớ đã được thu hồi. Muốn kết luận bộ nhớ cần phép đo riêng; một kế hoạch thử chưa chạy không được ghi PASS.

**Lưu ý đối chiếu:** tách kiểm tra mã cleanup với quan sát native. Các lần đọc chủ động có thể làm tổng bộ đếm tăng; điều đó không tự là lỗi. Bằng chứng quan trọng là mỗi phiên chỉ có một đăng ký listener theo thiết kế, observer không giữ tập cũ và kết quả hiện tại đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao slot.children và assignedElements không thể dùng thay thế cho nhau?
2. assignedElements trả mảng rỗng có đủ để kết luận đang dùng fallback không? Nêu phản ví dụ.
3. Vì sao handler nên đọc hiện tại thay vì tăng/giảm số bài theo số lần slotchange?
4. Sửa Text tiêu đề mà không thay article cần tín hiệu gì để tóm tắt cập nhật? Mọi component có bắt buộc dùng cùng lựa chọn không?
5. Mảng assignedElements cũ có tự đổi khi light DOM đổi thứ tự không? flatten có phải truy vấn mọi hậu duệ không?
6. Vì sao mock xanh và thuộc tính DOM đúng chưa đủ kết luận bàn phím, AT và bộ nhớ đều đạt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. slot.children hỏi về con trong cây DOM của chính slot, chẳng hạn fallback do component tạo. assignedElements hỏi về các Element được gán qua ranh giới host; chúng vẫn có cha light DOM. Hai API hỏi hai quan hệ khác, không chỉ là hai cách viết.
2. Không. Một Text “Ghi chú” có thể đang được gán, khiến mảng Element rỗng mà node gán vẫn tồn tại. Cần assignedNodes cho câu hỏi đầu vào trực tiếp rỗng; số mục hợp lệ cũng là điều kiện khác.
3. Thông báo có thể được gộp và không chứa diff nghiệp vụ. Suy lại hiện tại giữ kết quả đúng khi nhiều thao tác gần nhau, có đọc chủ động, hoặc có sự kiện không thay số article.
4. Observer characterData/childList đúng subtree là lựa chọn của demo; method công khai hoặc sự kiện nội dung theo hợp đồng cũng có thể phù hợp. Nội dung sâu thay đổi không tự là đổi phép gán, nên không chờ slotchange cho mọi trường hợp.
5. Không, mảng là snapshot lần gọi; cần đọc mới để có thứ tự hiện tại. flatten theo quy tắc slot/fallback, không thay querySelectorAll cho mọi hậu duệ. Cần giữ cả hai giới hạn khi đếm hay viết diff.
6. Mock chỉ thử những quy tắc harness đặt ra. Vận hành bàn phím, thông báo AT và thu hồi bộ nhớ cần loại bằng chứng khác; công bố phần đã chạy/chưa chạy và môi trường. Cleanup theo thiết kế không tự chứng minh hết tham chiếu hoặc bộ nhớ đã được trả.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng article con trực tiếp, marker ổn định và quyền sở hữu light DOM được ghi rõ.
- [ ] Dùng assignedElements cho Element và assignedNodes cho điều kiện đầu vào trực tiếp rỗng.
- [ ] Ca chỉ có Text hoặc khoảng trắng không bị báo nhầm fallback từ số Element.
- [ ] flatten không làm fallback bị tính thành bài truyền vào.
- [ ] Listener có identity ổn định và lần đọc chủ động khi kết nối.
- [ ] Mọi nguồn đồng bộ đọc hiện tại, không cộng/trừ bài theo tổng callback.
- [ ] Observer chỉ gắn tập article hiện được nhận, options khớp dữ liệu thực sự được đọc.
- [ ] Ngắt kết nối dọn listener/observer; nối lại lấy cả thay đổi khi ở ngoài trang.
- [ ] Render chỉ ghi vùng sở hữu, không sửa node nguồn hoặc tạo vòng phản hồi.
- [ ] Text, ngoài hợp đồng, đổi slot/thứ tự và mười chu kỳ có kỳ vọng riêng.
- [ ] Tách kết quả cú pháp/mocks, native slot, bàn phím, AT và đo bộ nhớ; chưa chạy không thành PASS.
- [ ] Thử thực tế ghi môi trường/phiên bản, chờ điều kiện hữu hạn, không kết luận WCAG từ demo.

## 10. Điều cần mang theo

Slot là một ranh giới đầu vào, không phải một máy theo dõi mọi thay đổi giao diện. Chọn `assignedElements` cho phần tử, `assignedNodes` khi loại node có ý nghĩa, và chỉ dùng flatten khi câu hỏi thật sự liên quan đến phân phối làm phẳng.

Hãy chủ động dựng trạng thái đầu tiên, đọc lại khi được báo và suy kết quả từ hiện tại. Nếu kết quả phụ thuộc nội dung sâu trong phần tử được gán, chọn thêm một hợp đồng quan sát rõ ràng. Khi phiên kết nối kết thúc, dừng tài nguyên của phiên đó.

Một component dễ kiểm thử là component nói rõ mình nhận gì, bỏ qua gì, sở hữu vùng ghi nào và loại bằng chứng nào còn thiếu. Số lượng callback không thay cho những câu trả lời ấy.

## Tài liệu tham khảo

- [WHATWG DOM: finding slots and slottables](https://dom.spec.whatwg.org/#finding-slots-and-slottables): đối chiếu ranh giới host, con trực tiếp và slot được tìm thấy.
- [WHATWG DOM: signaling slot change](https://dom.spec.whatwg.org/#signaling-slot-change): kiểm tra cơ chế đưa slot vào tập cần thông báo và lịch microtask.
- [WHATWG HTML: HTMLSlotElement](https://html.spec.whatwg.org/multipage/scripting.html#the-slot-element): tra kiểu kết quả và thuật toán assignedNodes, assignedElements, flatten.
- [MDN: HTMLSlotElement slotchange](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/slotchange_event): xem đặc tính sự kiện và giới hạn với nội dung con.
- [MDN: assignedElements](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/assignedElements) và [assignedNodes](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/assignedNodes): tra cách gọi, loại kết quả và tùy chọn của hai API.
- [MDN: MutationObserver.observe](https://developer.mozilla.org/en-US/docs/Web/API/MutationObserver/observe): chọn phạm vi quan sát theo hợp đồng dữ liệu, thay vì quan sát rộng không có lý do.
