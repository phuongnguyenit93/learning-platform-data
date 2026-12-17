# Tái sử dụng markup với template và nội dung truyền vào

> **Trọng tâm bài học:** Tạo bản sao cấu trúc riêng cho từng khung và phân phối đúng nội dung do trang sở hữu, thay vì dùng chung một cây node cho nhiều vị trí. **Nguyên tắc cốt lõi:** Xác định ai được sửa nguồn mẫu, shadow tree và light DOM trước khi viết cập nhật; giữ đúng instance khi tác vụ chỉ cần sửa chữ hoặc di chuyển.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Lấy đúng cây mẫu qua `HTMLTemplateElement.content` và tạo bản sao sâu cho từng lần sử dụng.
- Giải thích vì sao chèn một fragment sẽ chuyển các node con của nó, không tạo một hộp fragment nằm trong trang.
- Chọn giữa sao chép nội dung, chuyển node hiện có và phân phối nội dung qua slot.
- Thiết kế hợp đồng rõ ràng giữa template nội bộ và các phần nội dung bên ngoài.
- Tạo nhiều instance độc lập, tránh ID trùng và tránh giả định listener được sao chép cùng markup.
- Kiểm tra kết quả bằng đúng lớp bằng chứng: cấu trúc, logic ứng dụng, trình duyệt, bàn phím và công nghệ hỗ trợ.

## 1. Bối cảnh và kiến thức chuẩn bị

Một màn hình học tập có nhiều khung ghi chú. Mỗi khung cần cùng đường viền, vùng tiêu đề, nội dung chính, tài nguyên bổ sung và nút đánh dấu cần ôn. Tuy nhiên, ghi chú về DOM không được dùng chung node với ghi chú về sự kiện; mỗi khung phải giữ trạng thái đánh dấu riêng. Trang sử dụng khung cũng cần quyết định câu chữ và cấu trúc nội dung của mình.

Bài này giải quyết hai việc khác nhau: **tái sử dụng cấu trúc do component sở hữu** và **tiếp nhận nội dung do trang sở hữu**. Nếu không tách chúng, một lệnh thay nội dung có thể vô tình xóa cả nút, listener hoặc nội dung người dùng đang đọc.

Bạn cần biết `querySelector`, `createElement`, `append`, `textContent`, listener của nút và cách định nghĩa một custom element cơ bản. Ví dụ dùng Shadow DOM ở mức đủ để đặt slot; không yêu cầu thư viện, máy chủ hay kết nối mạng.

## 2. Mẫu cấu trúc không phải một instance đang hiển thị

Với `<template>` HTML thông thường, phần markup nằm trong mẫu chưa được đưa lên giao diện. Cây cần sử dụng nằm ở thuộc tính `content`, là một `DocumentFragment`, không phải các node con thông thường của chính phần tử template. Đây là điểm xuất phát được định nghĩa trong [WHATWG HTML: template](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element).

```html
<template id="hint-template">
  <aside class="hint">
    <h3 data-title></h3>
    <p data-description></p>
  </aside>
</template>
```

Ở đây có ba vai trò nên đặt tên riêng trong khi đọc mã:

| Vai trò | Biến ví dụ | Ai được sửa trong thiết kế của bài? |
| --- | --- | --- |
| Nguồn cấu trúc | `source` | Tác giả component, trước khi tạo instance |
| Bản sao còn rời | `fragment` | Hàm dựng instance để điền dữ liệu |
| Node đã được chèn | `hint` | Chủ sở hữu instance, theo hợp đồng cập nhật |

Quy ước của bài: sau khi chương trình khởi tạo, không thay đổi nguồn template. Quy ước này không phải khóa do trình duyệt cung cấp. Nó giúp đọc mã: nếu cần đổi nội dung một ghi chú, hãy tìm instance đó, không sửa bản thiết kế chung.

Một template cũng không tự định nghĩa custom element. Bạn có thể dùng nó với DOM thường, hoặc lấy nó làm cấu trúc shadow của một custom element. Việc chọn custom element là quyết định về API và vòng đời, không phải điều kiện để dùng template.

### 2.1. Lấy bản sao rồi mới điền dữ liệu

Đoạn JavaScript dưới đây dùng với mẫu `hint-template` ở trên và một phần tử đích do trang cấp:

```js
function createHint(targetDocument, source, title, description) {
  const fragment = targetDocument.importNode(source.content, true);
  const hint = fragment.querySelector('.hint');
  hint.querySelector('[data-title]').textContent = title;
  hint.querySelector('[data-description]').textContent = description;
  return fragment;
}

// Ví dụ sử dụng trong cùng trang:
const source = document.getElementById('hint-template');
const target = document.createElement('div');
const first = createHint(document, source, 'DOM', 'Đọc cây trước khi sửa.');
const second = createHint(document, source, 'Sự kiện', 'Theo dõi nguồn hành động.');
target.append(first, second);
document.body.append(target);
```

Trong thiết kế này, mỗi lần gọi tạo một bộ node mới. Hai câu mô tả không ghi đè nhau. Tham số `true` yêu cầu sao chép cả cây con; bỏ nó sẽ không mang theo phần nội dung sâu mà ví dụ cần. `importNode()` tạo bản sao trong ngữ cảnh tài liệu đích, khác với việc giữ ngữ cảnh tài liệu nguồn của `cloneNode()`. Xem [MDN: importNode](https://developer.mozilla.org/en-US/docs/Web/API/Document/importNode).

Việc dùng `targetDocument` là lựa chọn có chủ đích: hàm nhận biết nơi bản sao sẽ được dùng. Bài không khai thác registry theo phạm vi hoặc custom element lồng trong mẫu. Nếu bổ sung những khả năng đó, phải kiểm tra thêm quá trình khởi tạo và nâng cấp; đừng suy ra mọi component đã sẵn sàng chỉ vì đã có một fragment.

### 2.2. Đừng lấy cây gốc của nguồn đi dùng một lần

Nếu chèn thẳng `source.content` vào một vùng đích, bạn đang lấy các node ra khỏi nguồn. Lần sử dụng tiếp theo không còn bản thiết kế ban đầu. Nếu tái sử dụng cùng một bản sao đã chèn, bạn cũng không có instance thứ hai.

Đây là lý do ta đặt tên `createHint`, không đặt tên `getSharedHint`. Mỗi lời gọi có ý nghĩa tạo mới, và người gọi nhận một kết quả riêng để chèn.

## 3. Hiểu quyền sở hữu khi append, clone và import

`DocumentFragment` là nơi tập hợp node tạm thời, không phải một phần tử bao có thể tô nền hay nhận bố cục trong trang. Sau khi chèn fragment, các node con chuyển đến đích; fragment còn lại rỗng. Đây là hành vi được mô tả trong [MDN: DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment).

Vì thế, hãy tìm và giữ tham chiếu cần dùng **trước khi** chèn, hoặc truy vấn từ vùng instance đã chèn. Trong ví dụ `createHint`, trả fragment là đủ cho thao tác chèn. Nếu sau đó cần thay tên một hint cụ thể, có thể đổi API thành trả `{ fragment, element: hint }`. Đó là một hợp đồng do ta thiết kế, không phải bản thân fragment tự lưu lịch sử vị trí của con.

### 3.1. Một node không thể cùng thuộc hai cha

Khi append một node đang ở chỗ khác, node được chuyển sang chỗ mới. Nếu mục tiêu là giữ hai bản hiển thị độc lập, hãy tạo hoặc sao chép hai cây. Nếu mục tiêu là chuyển đúng một nội dung cùng trạng thái của nó, chuyển node là lựa chọn phù hợp. Cơ chế chuyển được giải thích tại [MDN: appendChild](https://developer.mozilla.org/en-US/docs/Web/API/Node/appendChild).

Trong một trang ghi chú, hãy hỏi rõ:

- “Thêm một ghi chú giống cấu trúc” nghĩa là tạo node mới.
- “Chuyển ghi chú sang cột đã chọn” nghĩa là di chuyển đúng instance.
- “Đưa nội dung của trang vào khung component” có thể dùng slot, không cần nhân đôi nội dung.

Đừng dùng một thao tác để thay cho ba ý định đó rồi chữa triệu chứng bằng truy vấn toàn trang.

### 3.2. Sao chép markup không phải sao chép toàn bộ hành vi

`cloneNode()` không mang theo listener được đăng ký bằng `addEventListener()` hoặc gán qua thuộc tính như `onclick`. Nó cũng có thể nhân đôi ID của nguồn. [MDN: cloneNode](https://developer.mozilla.org/en-US/docs/Web/API/Node/cloneNode) nêu rõ các giới hạn này.

Trong bài, chúng ta không gắn listener lên `source.content` rồi mong mọi bản sao tự có chức năng. Listener của nút nội bộ được gắn khi instance mới được dựng. Template không chứa thuộc tính handler nội tuyến. Các điểm tìm kiếm bên trong dùng `data-*`, không dùng ID toàn trang để phân biệt instance.

Nếu cần `label` và `input` có ID trong nhiều bản sao đặt vào cùng light DOM, bạn phải tạo một ID riêng cho mỗi cặp và cập nhật đồng bộ `for` cùng mọi tham chiếu liên quan. Chỉ đổi ID của input nhưng giữ `for` cũ là một thay đổi chưa hoàn chỉnh.

## 4. Chọn cách truyền nội dung trước khi viết component

Với khung ghi chú, ta quyết định:

| Phần | Chủ sở hữu trong ví dụ | Cách đưa vào |
| --- | --- | --- |
| Viền, khoảng cách, nút đánh dấu | Component | Bản sao template vào shadow root |
| Câu tiêu đề của ghi chú | Trang sử dụng | Node có `slot="title"` |
| Một hoặc nhiều đoạn nội dung | Trang sử dụng | Các con không có tên slot, vào slot mặc định |
| Tài nguyên bổ sung | Trang sử dụng | Node có `slot="footer"` |
| Trạng thái đã đánh dấu | Mỗi instance | Biến riêng và `aria-pressed` trên nút nội bộ |
| Thông báo thao tác gần nhất | Trang chứa danh sách | Một vùng status ở ngoài danh sách |

Slot là vị trí phân phối trong shadow tree. Nội dung truyền vào vẫn là các node light DOM của host; slot không sao chép hay đổi cha DOM của chúng thành con của phần tử `<slot>`. Vì thế trang có thể tiếp tục giữ tham chiếu và cập nhật nội dung mình sở hữu. Xem [WHATWG DOM: slot assignment](https://dom.spec.whatwg.org/#shadow-tree-slots).

Cách chia này phù hợp với bài vì nội dung mỗi ghi chú vốn thuộc trang, còn khung và nút có cùng cách vận hành. Không cần biến mỗi đoạn văn, danh sách hoặc liên kết thành một chuỗi HTML truyền qua attribute.

### 4.1. Hợp đồng slot phải cụ thể

Trong ví dụ hoàn chỉnh ở phần sau:

- `title` nhận một `span` ngắn, không đặt thêm nút hay một heading lồng bên trong. Component đã cung cấp `h2`.
- Slot mặc định nhận nội dung đọc, như `p` hoặc một `div` chứa các đoạn, không nhận một trang HTML hoàn chỉnh.
- `footer` nhận một liên kết tài nguyên nội trang do tác giả trang lựa chọn.
- Mỗi slot đặt tên được thiết kế cho một phần nội dung chính. Trình duyệt có thể phân phối nhiều node vào cùng tên, nhưng đó không tự động là giao diện mà ta muốn hỗ trợ.
- Node có tên slot không tồn tại trong template không được đưa vào một slot mặc định chỉ vì tên bị viết sai.

Các giới hạn “một span” hay “một liên kết” là hợp đồng của component minh họa, không phải hạn chế chung của nền tảng. Khi tích hợp vào sản phẩm, hãy kiểm tra và báo lỗi hợp đồng ở nơi thích hợp, thay vì tự tiện xóa nội dung của bên sử dụng.

### 4.2. Nội dung dự phòng không đồng nghĩa với chuỗi đã trim rỗng

Một `<slot>` có thể có nội dung dự phòng để dùng khi không có node được gán. Tuy nhiên, một node được truyền vào nhưng không có chữ có nghĩa vẫn là một node. Khoảng trắng trực tiếp trong host cũng có thể thuộc slot mặc định. Không nên dùng kết quả nhìn thấy “trống” làm bằng chứng rằng nền tảng đã chọn fallback. [MDN: Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots).

Vì muốn quan sát fallback rõ ràng, instance thứ ba trong demo được viết liền, không có nội dung giữa hai thẻ. Trong ứng dụng thật, quyết định một tiêu đề chỉ có khoảng trắng là hợp lệ hay không nên được xử lý ở lớp dữ liệu hoặc hợp đồng nội dung.

### 4.3. Đường quyết định từ ý định đến node

Sơ đồ áp dụng cho hợp đồng ghi chú trong bài, không phải thuật toán đầy đủ của trình duyệt. Nhánh tạo mới được dùng cho form; hai nhánh còn lại giữ nguyên những node đã tồn tại.

```mermaid
flowchart TD
  A["Yêu cầu thay đổi ghi chú"] --> B{"Cần instance mới?"}
  B -->|"Có"| C{"Nguồn template đã hợp lệ?"}
  C -->|"Không"| D["Dừng khởi tạo và báo thiếu nguồn"]
  C -->|"Có"| E["Import bản sao sâu vào tài liệu đích"]
  E --> F["Chèn bản sao vào shadow root riêng"]
  F --> G["Gắn listener lên nút của instance"]
  G --> H["Trang cấp các node light DOM"]
  H --> I["Slot phân phối nội dung hoặc dùng fallback"]
  B -->|"Không"| J{"Chỉ sửa câu chữ do trang cấp?"}
  J -->|"Có"| K["Sửa textContent trên đúng node trang"]
  J -->|"Di chuyển khung"| L["Chuyển chính host đang có"]
  I --> M["Đối chiếu node và trạng thái rồi kiểm thử native riêng"]
  K --> M
  L --> M
```

## 5. Ví dụ hoàn chỉnh: nhiều khung ghi chú ngoại tuyến

### 5.1. Bối cảnh, đầu vào và kết quả dự kiến

Lưu toàn bộ khối dưới đây thành một tệp HTML và mở trong trình duyệt. Ví dụ không gửi dữ liệu, không tải tài nguyên bên ngoài và không lưu lâu dài. Tải lại trang sẽ đưa các ghi chú về dữ liệu mẫu.

Ban đầu có hai ghi chú có nội dung và một khung rỗng để quan sát fallback. Form tạo thêm ghi chú từ hai chuỗi: tiêu đề và nội dung. Chương trình chỉ cho chuỗi đi vào node văn bản qua `textContent`; không diễn giải hai chuỗi đó như markup. Liên kết footer được chương trình tạo với đích nội trang cố định.

Kết quả cần đối chiếu:

1. Ba khung dùng cùng cấu trúc nhưng không chia sẻ trạng thái đánh dấu.
2. Nút đánh dấu thay đổi đúng instance và tạo một thông báo ở vùng status chung.
3. Ghi chú mới có đủ tiêu đề, nội dung, liên kết và nút nội bộ.
4. Hai chuỗi thiếu nội dung có nghĩa bị từ chối, không sinh một khung dở dang.
5. Việc thêm khung không thay lại toàn bộ danh sách và không chủ động lấy focus khỏi người đang nhập.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Khung ghi chú dùng template</title>
  <style>
    body {
      max-width: 58rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172033;
      background: #f7f9fc;
    }
    form {
      display: grid;
      gap: .75rem;
      padding: 1rem;
      border: 1px solid #667085;
      background: white;
    }
    label { display: grid; gap: .25rem; font-weight: 600; }
    input, textarea, button { font: inherit; }
    input, textarea { padding: .5rem; }
    button { padding: .5rem .8rem; }
    :focus-visible { outline: 3px solid #7545bf; outline-offset: 3px; }
    #note-list { display: grid; gap: 1rem; margin-block: 1.5rem; }
    #page-status { min-height: 1.6em; }
    study-note { display: block; }
  </style>
</head>
<body>
  <h1>Ghi chú luyện tập</h1>
  <p>Thử đánh dấu từng khung và tạo một ghi chú ngắn bằng form.</p>
  <form id="note-form" novalidate>
    <label for="note-title">Tiêu đề, tối đa 80 ký tự
      <input id="note-title" name="title" required maxlength="80">
    </label>
    <label for="note-body">Nội dung, tối đa 400 ký tự
      <textarea id="note-body" name="body" required maxlength="400" rows="3"></textarea>
    </label>
    <button type="submit">Thêm ghi chú</button>
  </form>
  <p id="page-status" role="status"></p>

  <div id="note-list">
    <study-note>
      <span slot="title">Đọc cây DOM</span>
      <p>Chọn đúng vùng cần cập nhật trước khi thay nội dung.</p>
      <a slot="footer" href="#ghi-chu">Đọc ghi chú thực hành</a>
    </study-note>
    <study-note>
      <span slot="title">Phân biệt nguồn sự kiện</span>
      <div>
        <p>Ghi lại thao tác người học muốn thực hiện.</p>
        <ul><li>Một lần bấm chỉ cập nhật một trạng thái.</li></ul>
      </div>
      <a slot="footer" href="#ghi-chu">Xem cách đối chiếu</a>
    </study-note>
    <study-note></study-note>
  </div>

  <section id="ghi-chu">
    <h2>Ghi chú thực hành</h2>
    <p>Các dữ kiện đều giả định và chỉ nằm trong trang đang mở.</p>
  </section>
  <noscript>
    <p>JavaScript chưa hoạt động. Nội dung mẫu vẫn đọc được;
      chức năng tạo và đánh dấu cần JavaScript.</p>
  </noscript>

  <template id="note-template">
    <style>
      :host { display: block; }
      article {
        border: 1px solid #667085;
        border-radius: .5rem;
        padding: 1rem;
        background: white;
      }
      h2 { margin-block: 0 .75rem; font-size: 1.3rem; }
      .body { margin-block: .75rem; }
      footer { border-top: 1px solid #ccd2dc; padding-top: .75rem; }
      button {
        font: inherit;
        padding: .4rem .7rem;
        border: 1px solid #26344c;
        border-radius: .25rem;
        background: white;
        color: #172033;
      }
      button[aria-pressed="true"] { background: #dae8ff; }
      button:focus-visible { outline: 3px solid #7545bf; outline-offset: 3px; }
      [data-state] { margin-block: .5rem 0; }
    </style>
    <article>
      <h2><slot name="title">Chuyên đề chưa đặt tên</slot></h2>
      <div class="body"><slot><p>Chưa có nội dung ghi chú.</p></slot></div>
      <footer>
        <slot name="footer"><p>Chưa có tài nguyên bổ sung.</p></slot>
        <p><button type="button" data-mark aria-pressed="false">Cần ôn lại</button></p>
        <p data-state>Chưa đánh dấu.</p>
      </footer>
    </article>
  </template>

  <script>
    (() => {
      'use strict';
      const source = document.getElementById('note-template');
      const list = document.getElementById('note-list');
      const form = document.getElementById('note-form');
      const titleInput = document.getElementById('note-title');
      const bodyInput = document.getElementById('note-body');
      const status = document.getElementById('page-status');

      if (!(source instanceof HTMLTemplateElement)) {
        throw new Error('Thiếu template ghi chú.');
      }

      function normalizeDraft(titleValue, bodyValue) {
        const title = titleValue.trim();
        const body = bodyValue.trim();
        if (title.length === 0 || title.length > 80) {
          return { ok: false, field: 'title', message: 'Nhập tiêu đề từ 1 đến 80 ký tự sau khi bỏ khoảng trắng đầu/cuối.' };
        }
        if (body.length === 0 || body.length > 400) {
          return { ok: false, field: 'body', message: 'Nhập nội dung từ 1 đến 400 ký tự sau khi bỏ khoảng trắng đầu/cuối.' };
        }
        return { ok: true, title, body };
      }

      class StudyNote extends HTMLElement {
        #marked = false;
        #button;
        #state;

        constructor() {
          super();
          const root = this.attachShadow({ mode: 'open' });
          const fragment = this.ownerDocument.importNode(source.content, true);
          root.append(fragment);
          this.#button = root.querySelector('[data-mark]');
          this.#state = root.querySelector('[data-state]');
          this.#button.addEventListener('click', () => {
            this.#marked = !this.#marked;
            this.#button.setAttribute('aria-pressed', String(this.#marked));
            this.#state.textContent = this.#marked ? 'Đã đánh dấu.' : 'Chưa đánh dấu.';
            this.dispatchEvent(new CustomEvent('review-change', {
              bubbles: true,
              detail: { marked: this.#marked }
            }));
          });
        }
      }

      customElements.define('study-note', StudyNote);

      function createNote(draft) {
        const note = document.createElement('study-note');
        const title = document.createElement('span');
        title.slot = 'title';
        title.textContent = draft.title;
        const body = document.createElement('p');
        body.textContent = draft.body;
        const footer = document.createElement('a');
        footer.slot = 'footer';
        footer.setAttribute('href', '#ghi-chu');
        footer.textContent = 'Đọc ghi chú thực hành';
        note.append(title, body, footer);
        return note;
      }

      form.addEventListener('submit', (event) => {
        event.preventDefault();
        const draft = normalizeDraft(titleInput.value, bodyInput.value);
        if (!draft.ok) {
          status.textContent = draft.message;
          (draft.field === 'title' ? titleInput : bodyInput).focus();
          return;
        }
        const note = createNote(draft);
        list.append(note);
        status.textContent = `Đã thêm ghi chú “${draft.title}”. Dữ liệu chỉ ở trong trang này.`;
      });

      list.addEventListener('review-change', (event) => {
        const note = event.target;
        if (!(note instanceof StudyNote) || typeof event.detail?.marked !== 'boolean') return;
        const suppliedTitle = note.querySelector('[slot="title"]');
        const label = suppliedTitle?.textContent.trim() || 'Khung dự phòng';
        status.textContent = event.detail.marked
          ? `Đã đánh dấu “${label}” cần ôn.`
          : `Đã bỏ đánh dấu “${label}”.`;
      });
    })();
  </script>
</body>
</html>
```

### 5.2. Vì sao mẫu không chứa dữ liệu từng ghi chú?

Template chỉ giữ cấu trúc và câu dự phòng. Hai bài mẫu có dữ liệu trong light DOM; ghi chú mới nhận dữ liệu từ form rồi tạo các node của trang. Nhờ đó, đổi tiêu đề ghi chú thứ nhất không đòi hỏi sửa template chung, và đổi khoảng cách khung trong template không đòi hỏi dựng lại nội dung do trang sở hữu.

`source` đã được lấy sau khi trình phân tích HTML đi qua template. Constructor không tìm con của host để đoán nội dung. Nó tạo shadow root của riêng mình, đưa vào cấu trúc đã biết và nối listener cho nút vừa tạo. Hợp đồng của constructor custom element được nêu trong [WHATWG: Requirements for custom element constructors](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance).

Mỗi instance có `#marked`, `#button` và `#state` riêng. Nút không nằm trong light DOM do người gọi truyền vào. Khi form thêm một ghi chú, `createElement('study-note')` tạo một instance mới; ta không sao chép một host đang sử dụng rồi giả định trạng thái nội bộ của nó được nhân bản.

### 5.3. Vì sao truyền node thay vì truyền một chuỗi markup?

Đầu vào của form được định nghĩa là **văn bản**. Vì vậy `createNote` tạo sẵn loại node và chỉ đặt câu chữ bằng `textContent`. Ký tự `&` hoặc dấu ngoặc trong một tiêu đề học tập vẫn là ký tự để đọc. Người dùng form không có quyền chọn loại phần tử hay điểm đến của liên kết footer trong ví dụ này.

Đó là một hợp đồng dữ liệu hẹp, không phải một bộ xử lý HTML tổng quát. Nếu sản phẩm cần nội dung giàu định dạng, phải có một thiết kế riêng cho định dạng được phép, nguồn nội dung và đường xuất bản. Đừng biến form văn bản của demo thành một hàm nhận markup tùy ý chỉ bằng cách đổi một dòng gán.

Shadow DOM cũng không làm nội dung trở thành đáng tin hay biến component thành ranh giới cấp quyền. Ở bài này, lý do dùng nó là chia trách nhiệm cấu trúc và vị trí nội dung, không phải che giấu dữ liệu.

### 5.4. Vì sao không thay lại cả danh sách sau khi thêm?

`list.append(note)` chỉ thêm một instance. Ba instance cũ không bị tạo lại, nên trạng thái đánh dấu và tham chiếu của chúng vẫn ở đó. Cách này phù hợp với tác vụ “thêm một ghi chú”. Nếu viết lại cả danh sách để thực hiện cùng tác vụ, bạn phải tự giải quyết thêm các vấn đề giữ trạng thái, focus và nội dung do bên ngoài quản lý.

Demo không tự chuyển focus sang ghi chú mới. Người học có thể tiếp tục sửa form và dùng Tab để đi tiếp. Vùng status cung cấp phản hồi bằng chữ. Đây là ý định thiết kế; phải thử bằng bàn phím và trình đọc màn hình thật để biết trải nghiệm trong tổ hợp sử dụng, không thể kết luận chỉ từ việc thấy thuộc tính `role` trong DOM.

### 5.5. Vì sao listener không cần cài lại mỗi lần nối host?

Listener của nút gắn một lần lên node bên trong chính instance, ngay sau khi bản sao đã được chèn vào shadow root. Demo không đặt timer hoặc listener trên `window`/`document`, và không dựng lại shadow tree trong `connectedCallback`.

Nếu di chuyển đúng host hiện có, các tham chiếu nội bộ vẫn chỉ vào những node của host đó. Đây không phải lời hứa rằng mọi loại component không cần quản lý kết nối. Nếu bổ sung tài nguyên bên ngoài hoặc công việc nền, bạn phải thiết kế vòng đời tương ứng, thay vì chỉ sao chép cách không có callback của demo này.

## 6. Quan sát nội dung được truyền vào mà không giành quyền sở hữu

Mở DevTools và chọn một instance. Nội dung tiêu đề vẫn tìm được qua `note.querySelector('[slot="title"]')` ở light DOM. Nút nội bộ lại nằm ở `note.shadowRoot.querySelector('[data-mark]')`. Hai đường truy vấn này cố ý có phạm vi khác nhau.

Nếu cần kiểm tra node nào được phân phối vào một slot, dùng API của slot thay vì suy ra từ tất cả con của host. `assignedNodes()` gồm cả node văn bản; `assignedElements()` chỉ trả phần tử. Tham số `flatten` liên quan đến cách lấy kết quả qua các slot lồng và fallback, không phải lệnh sao chép node. Xem [MDN: assignedNodes](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/assignedNodes).

Đoạn sau là một **thao tác quan sát thêm** trên trang demo đang chạy, không cần đưa vào class:

```js
const note = document.querySelector('study-note');
const defaultSlot = note.shadowRoot.querySelector('slot:not([name])');
const assigned = defaultSlot.assignedNodes();
console.log(assigned.map((node) => ({
  type: node.nodeType,
  preview: node.textContent.trim().slice(0, 50)
})));
```

Trong phần tử đầu tiên, kết quả có thể gồm các text node chỉ để thụt dòng bên cạnh đoạn `p`. Điều đó không có nghĩa trang chứa thêm nhiều đoạn ghi chú có nghĩa. Cần phân biệt cấu trúc node với dữ liệu nghiệp vụ mà giao diện muốn đếm.

### 6.1. Khi nào quan tâm slotchange?

Khi tập node được gán thay đổi, bạn có thể cần cập nhật một chỉ báo về việc slot có nội dung bên ngoài hay không. `slotchange` dùng cho thay đổi phân phối, không phải bộ theo dõi mọi chỉnh sửa sâu bên trong một node đã được gán. Chẳng hạn, sửa câu chữ trong một `p` vẫn được gán không có nghĩa chắc chắn có một sự kiện phân phối mới. [MDN: slotchange](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/slotchange_event).

Vì vậy trong demo, component không sao chép nội dung `p` vào một vùng riêng rồi cố giữ hai phiên bản đồng bộ. Trang sửa node của mình, và slot tiếp tục trình bày node đó. Nếu một sản phẩm thật cần tính số từ hoặc tổng hợp nội dung sâu, hãy chọn một hợp đồng cập nhật dữ liệu rõ ràng; đừng gán trách nhiệm đó cho `slotchange` một cách ngầm định.

### 6.2. Đừng dùng template như lệnh render lại toàn bộ host

Lệnh thay `note.textContent` sẽ đụng vào light DOM mà trang sở hữu. Lệnh thay toàn bộ `note.shadowRoot` sẽ đụng vào nút và tham chiếu riêng của instance. Hai thao tác đều lớn hơn nhiệm vụ “đổi một câu mô tả”.

Để sửa nội dung của ghi chú mẫu đầu tiên, trang có thể giữ tham chiếu đoạn `p` của mình và đổi `textContent` trên chính đoạn đó. Để sửa trạng thái đánh dấu, đi qua hành động hoặc API đã thiết kế cho component. Không nên để hai bên cùng xem cả host là một vùng tùy ý xóa và dựng lại.

## 7. Các quyết định khi đưa mẫu vào ứng dụng lớn hơn

### 7.1. Chọn thời điểm lấy mẫu

Ở demo, template là một phần cố định trong tài liệu, có trước script và trước đăng ký tên. Nếu tách mã thành module tải ở thời điểm khác, cần bảo đảm nguồn có mặt trước khi constructor cần dùng nó. Chờ tên custom element được định nghĩa không thay cho việc nạp mọi tài nguyên và dữ liệu mà component cần.

Một nhóm có thể chọn đóng gói nguồn mẫu cùng module, nhóm khác chọn mẫu do trang cấp. Cả hai đều cần mô tả nguồn đáng tin cậy và thời điểm sẵn sàng. Đừng biến việc `getElementById()` trả `null` thành một lỗi ngẫu nhiên khó tìm sau nhiều lần tương tác.

### 7.2. Đừng để nhân bản làm sai ngữ nghĩa tài liệu

Demo dùng `h2` vì các khung ghi chú nằm dưới một `h1`. Nếu đặt component vào nơi đã có cấu trúc heading khác, phải xem lại hợp đồng đó. Một template thống nhất hình thức chưa đủ bảo đảm mọi vị trí nhúng đều có cấu trúc đọc hợp lý.

Tương tự, trang cấp footer cần chọn văn bản liên kết mô tả được đích. Không nên dùng cùng một câu “bấm đây” cho nhiều tài nguyên khác nhau rồi xem việc clone thành công là đã xong phần nội dung.

### 7.3. Cẩn thận với trạng thái tương tác

Nếu nội dung truyền vào có một input đang được nhập, di chuyển node đó và tạo lại một input giống hệt không phải cùng một tác vụ. Bản thiết kế phải quyết định đang giữ đúng instance hay tạo mới. Với nội dung có focus, lựa chọn này cần được kiểm tra trong trình duyệt, không chỉ đối chiếu chuỗi HTML cuối cùng.

Bài cố ý dùng nội dung đọc trong slot mặc định để tập trung vào cơ chế tái sử dụng. Khi mở rộng cho form, hãy bổ sung yêu cầu về nhãn, giá trị hiện tại, trạng thái đã sửa và đường đi bàn phím.

### 7.4. Tối ưu dựa trên quan sát, không dựa trên tên API

Fragment hữu ích để dựng một nhóm node rõ ràng trước khi chèn. Không nên quảng bá mọi cách dùng fragment là “luôn nhanh hơn” hoặc “chỉ render đúng một lần”. Với danh sách thực tế, hãy đo tác vụ của chính ứng dụng, đồng thời giữ mã dễ kiểm tra. Phân biệt tính thuận tiện về cấu trúc với một kết luận đo hiệu năng chưa có dữ liệu.

## 8. Ma trận tự kiểm tra bản chạy

Bảng dưới là **kế hoạch kiểm thử** với dữ liệu hư cấu. Nó không phải bản ghi đã chạy trên một trình duyệt hay trình đọc màn hình cụ thể.

| Ca | Thao tác | Điều cần quan sát |
| --- | --- | --- |
| Khởi đầu | Mở tệp mới | Hai ghi chú có nội dung và một khung dự phòng; không có yêu cầu mạng từ demo |
| Tính độc lập | Đánh dấu khung đầu | Chỉ nút khung đầu có trạng thái nhấn; khung thứ hai không đổi |
| Đảo trạng thái | Đánh dấu rồi bỏ đánh dấu cùng khung | Chữ trạng thái và `aria-pressed` khớp; thông báo ngoài dùng đúng tiêu đề |
| Tạo mới | Nhập `Ôn DOM` và `Đọc cây theo vùng.` | Thêm đúng một khung, có nút hoạt động, không làm mất dấu các khung cũ |
| Bỏ khoảng trắng | Nhập khoảng trắng ở đầu/cuối hai chuỗi | Dữ liệu trong ghi chú mới được trim theo hợp đồng |
| Thiếu tiêu đề | Nhập tiêu đề chỉ có khoảng trắng | Không thêm khung; thông báo lý do, focus về trường tiêu đề |
| Thiếu nội dung | Có tiêu đề, nội dung chỉ khoảng trắng | Không thêm khung; focus về textarea |
| Văn bản thông thường | Dùng tiêu đề `DOM & sự kiện <cơ bản>` | Câu chữ được hiển thị dưới dạng văn bản, không tạo node phụ từ chuỗi |
| Cập nhật node trang | Sửa textContent của đoạn p đầu tiên | Nội dung trong khung cập nhật; nút không bị tạo lại |
| Nội dung dự phòng | Quan sát host rỗng viết liền | Có ba phần fallback đúng ý định, nút vẫn dùng được |
| Tên slot sai | Trên bản sao lab, đổi title thành tên khác | Chẩn đoán từ hợp đồng slot, không sửa template toàn cục để chữa một instance |
| Di chuyển instance | Giữ tham chiếu host rồi append về cuối danh sách | Vẫn là cùng object; kiểm tra dấu đang giữ và đường đi bàn phím sau thao tác |

### 8.1. Kiểm tra cấu trúc và logic có thể chứng minh gì?

Một kiểm tra tĩnh có thể tìm ID trùng trong tài liệu, kiểm tra đích liên kết nội trang, xác nhận template không chứa ID nội bộ và kiểm tra cú pháp JavaScript. Một mock có kiểm soát có thể kiểm tra nhánh chuẩn hóa dữ liệu, số lần tạo node hoặc việc mỗi callback cập nhật đúng tham chiếu.

Các kết quả đó không tự chứng minh việc phân phối slot thật, nâng cấp custom element thật, bố cục, đường Tab qua shadow tree hay câu mà trình đọc màn hình phát ra. Nếu chỉ chạy được mock, báo đúng “logic đã kiểm tra bằng mock”; phần native còn lại ghi chưa chạy.

### 8.2. Kiểm tra bằng bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab từ form qua các khung, kích hoạt nút native bằng bàn phím và đi theo liên kết nội trang. Quan sát viền focus, vị trí cuộn và khả năng đi tiếp. Với trình đọc màn hình, đối chiếu thứ tự đọc tiêu đề/nội dung và trạng thái nút nhấn, không chỉ nghe xem có phát một âm thanh hay không.

Ghi lại hệ điều hành, trình duyệt/phiên bản, công nghệ hỗ trợ/phiên bản, thao tác và quan sát. Một lần chạy thành công trong một tổ hợp không phải chứng nhận chung cho mọi tổ hợp hay cho toàn bộ tiêu chí khả năng tiếp cận.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Chỉ lần tạo đầu có nội dung | Chèn trực tiếp source.content đã chuyển hết con khỏi nguồn | Import một bản sao sâu mới cho mỗi instance; giữ nguồn không bị tiêu thụ |
| Khung trước mất nội dung khi thêm khung sau | Cùng một node được append sang cha mới, không được nhân đôi | Tạo hai cây riêng nếu cần hai bản; chỉ chuyển node khi thực sự muốn chuyển instance |
| Truy vấn fragment sau append trả null | Fragment tạm không còn chứa các node đã chèn | Giữ tham chiếu trước khi chèn hoặc truy vấn từ shadow root của instance |
| Mẫu có trong HTML nhưng không xuất hiện | Template thông thường chỉ cung cấp nguồn, không tự chèn bản hiển thị | Tách kiểm tra nguồn hợp lệ, tạo bản sao và chèn vào đích |
| Nút clone không có tác dụng | Listener gắn bằng addEventListener trên nguồn không được sao chép | Gắn listener lên nút của mỗi bản dựng; không chuyển sang handler nội tuyến để chữa lỗi |
| Tất cả nút tác động cùng một vùng | Truy vấn toàn document lấy sai phạm vi instance | Truy vấn từ fragment hoặc shadow root riêng và giữ tham chiếu của từng instance |
| Label của bản thứ hai trỏ bản thứ nhất | ID cố định bị lặp trong cùng cây nhưng IDREF vẫn dùng tên cũ | Sinh ID riêng rồi sửa đồng bộ for và mọi IDREF của cặp tương ứng |
| Nội dung truyền vào mất sau cập nhật | Xóa light DOM của host đã xóa node do trang sở hữu | Sửa đúng node hoặc API đã thỏa thuận, không đặt lại toàn bộ host |
| Fallback không hiện như dự đoán | Span rỗng hoặc text khoảng trắng vẫn có thể được gán vào slot | Quan sát assignedNodes trực tiếp; xử lý dữ liệu nghiệp vụ rỗng ở lớp hợp đồng |
| Đổi chữ trong p nhưng không nhận slotchange | Phân phối node không nhất thiết đổi khi sửa nội dung sâu | Sửa node trang trực tiếp hoặc thiết kế tín hiệu dữ liệu riêng; không coi slotchange là bộ quan sát mọi nội dung |
| Tên slot sai làm mất phần trình bày | Node có tên không khớp không tự chuyển sang slot mặc định | Đối chiếu chính xác title/footer trong hợp đồng rồi sửa phía cấp nội dung |
| Thêm ghi chú làm mất focus ở khung khác | Dựng lại cả danh sách đã thay các instance không liên quan | Append đúng khung mới, giữ node cũ và kiểm tra lại hành trình bàn phím thật |

## Bài thực hành

Làm trên bản sao tệp ngoại tuyến và chỉ dùng dữ liệu giả. Mỗi bài độc lập, không cần máy chủ, Fetch hay lưu trữ.

### Bài 1 — Hai instance không dùng chung node

Tạo hai ghi chú mới bằng form: `Phần tử` / `Xem quan hệ cha con.` và `Sự kiện` / `Xem đường truyền sự kiện.`. Đánh dấu khung thứ nhất, rồi sửa nội dung `p` của khung thứ hai qua tham chiếu DOM.

**Đầu ra cần đối chiếu:** hai đoạn `p` là hai object khác nhau; đánh dấu ở một khung không đổi `aria-pressed` của khung kia; sửa câu chữ không làm tăng số instance. **Gợi ý:** kiểm tra đồng nhất object bằng so sánh tham chiếu, không so sánh chỉ bằng `outerHTML`.

### Bài 2 — Hợp đồng footer có hai tài nguyên

Đề xuất một phiên bản hợp đồng cho phép footer nhận tối đa hai liên kết nội trang. Dùng hai đích cố định có thật trong bản lab: form note-form và phần ghi-chu; văn bản hai liên kết phải mô tả hai phần khác nhau. Không nhận URL từ form.

**Đầu ra cần đối chiếu:** viết rõ phía nào tạo liên kết, hai liên kết được đặt thế nào và thứ tự đọc mong muốn. **Gợi ý:** thử một vùng bao mang `slot="footer"` thay vì tự ý sao chép toàn bộ template cho mỗi tài nguyên. Sau đó kiểm tra bàn phím thật; ghi chưa chạy nếu chưa có môi trường.

### Bài 3 — Dự đoán fallback

Tạo ba host thử riêng: host không có con; host chỉ có một `span slot="title"` với chuỗi rỗng; host có node văn bản khoảng trắng ở vị trí mặc định. Trước khi mở DevTools, dự đoán phần nào đang có node được gán và phần nào dùng fallback.

**Đầu ra cần đối chiếu:** bảng dự đoán, kết quả `assignedNodes()` và nhận xét về khác biệt giữa node rỗng với dữ liệu nghiệp vụ rỗng. **Gợi ý:** không bật `{ flatten: true }` ngay từ đầu nếu câu hỏi là “node nào được gán trực tiếp”. Không xem một vùng trông trắng là đủ bằng chứng.

### Bài 4 — Sửa riêng một câu mà giữ nguyên nút

Giữ tham chiếu nút shadow của một khung mẫu. Cập nhật nội dung đoạn văn do trang cấp mà không thay host, shadow root hoặc toàn bộ danh sách.

**Đầu ra cần đối chiếu:** tham chiếu nút trước/sau vẫn bằng nhau; trạng thái đánh dấu giữ nguyên; câu mới xuất hiện đúng khung. **Gợi ý:** xác định node thuộc trang rồi sửa `textContent` trên nó. Không biến nhiệm vụ sửa một câu thành render lại cả component.

### Bài 5 — Tách kiểm tra logic khỏi kiểm tra nền tảng

Viết ít nhất sáu ca cho `normalizeDraft`: giá trị hợp lệ, tiêu đề trắng, nội dung trắng, biên 80 ký tự, biên 400 ký tự và dữ liệu vượt giới hạn. Sau đó viết kế hoạch ba ca phải chạy trong trình duyệt: phân phối slot, đánh dấu bằng bàn phím và giữ focus khi thêm khung.

**Đầu ra cần đối chiếu:** hai bảng riêng “logic” và “native”, có đầu vào, kỳ vọng, kết quả hoặc trạng thái chưa chạy. **Gợi ý:** JavaScript `length` trong hợp đồng minh họa đo số đơn vị mã UTF-16, không phải số ký tự mà người đọc luôn cảm nhận; không tự đổi sang một phép đo khác mà vẫn giữ nhãn giới hạn cũ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1 — Chứng minh tính độc lập bằng tham chiếu

Sau khi dùng form thêm hai bộ dữ liệu đúng đề, hai host mới là hai phần tử cuối của danh sách. Đoạn đối chiếu sau chạy riêng trong DevTools của lab; click bằng mã chỉ kiểm tra logic handler, không thay thế thử bàn phím thật.

```js
const listForTest = document.getElementById('note-list');
const [firstNote, secondNote] = [...listForTest.querySelectorAll('study-note')].slice(-2);
const firstBody = firstNote.querySelector('p');
const secondBody = secondNote.querySelector('p');
const firstButton = firstNote.shadowRoot.querySelector('[data-mark]');
const secondButton = secondNote.shadowRoot.querySelector('[data-mark]');
const instanceCount = listForTest.querySelectorAll('study-note').length;
console.assert(firstNote !== secondNote && firstBody !== secondBody);
if (firstButton.getAttribute('aria-pressed') === 'false') firstButton.click();
secondBody.textContent = 'Xem đường truyền từ đúng node phát sự kiện.';
console.assert(firstButton.getAttribute('aria-pressed') === 'true');
console.assert(secondButton.getAttribute('aria-pressed') === 'false');
console.assert(firstBody.textContent === 'Xem quan hệ cha con.');
console.assert(listForTest.querySelectorAll('study-note').length === instanceCount);
```

Đạt khi mọi điều kiện đúng và câu mới chỉ xuất hiện ở khung thứ hai. Hai cây độc lập nhờ mỗi lần khởi tạo import một bản cấu trúc mới; việc sửa p của trang không đụng vào nút riêng của khung khác.

### Đáp án bài 2 — Mở rộng hợp đồng, không mở rộng quyền nhận URL

Hợp đồng mới: trang cấp đúng một div mang slot footer, bên trong có một hoặc hai liên kết nội trang thuộc hai đích đã ấn định. Component vẫn chỉ phân phối div; trang chịu trách nhiệm câu chữ và thứ tự con. Với bản lab mới, thay footer của khung mẫu đầu như sau:

```js
const noteForFooter = document.querySelector('study-note');
const footerGroup = document.createElement('div');
footerGroup.slot = 'footer';
for (const [href, label] of [
  ['#note-form', 'Về form tạo ghi chú'],
  ['#ghi-chu', 'Đọc ghi chú thực hành']
]) {
  const paragraph = document.createElement('p');
  const link = document.createElement('a');
  link.setAttribute('href', href);
  link.textContent = label;
  paragraph.append(link);
  footerGroup.append(paragraph);
}
noteForFooter.querySelector('[slot="footer"]').replaceWith(footerGroup);
```

Thứ tự DOM mong muốn là liên kết về form rồi liên kết đến hướng dẫn, sau đó mới đến nút Cần ôn lại trong footer của template. Không nhận thêm điểm đến từ form và không sửa template chung để chữa riêng một khung. Khi thử bàn phím, ghi khả năng tới/kích hoạt từng liên kết, focus và cuộn quan sát được; một fragment URL không phải lời hứa rằng focus luôn chuyển theo ý muốn trên mọi trình duyệt.

### Đáp án bài 3 — Node rỗng vẫn khác không có node

Tạo từng host bằng DOM để không thêm khoảng trắng thụt dòng ngoài ý muốn. Với host B chỉ thêm span rỗng có slot title; với host C chỉ thêm một Text chứa ba dấu cách. Kết quả trực tiếp dự kiến:

| Host | Title: node được gán / fallback | Mặc định: node được gán / fallback | Footer |
| --- | --- | --- | --- |
| A: không có con | 0 / dùng fallback | 0 / dùng fallback | Dùng fallback |
| B: span title rỗng | 1 / không dùng fallback | 0 / dùng fallback | Dùng fallback |
| C: text ba dấu cách | 0 / dùng fallback | 1 / không dùng fallback | Dùng fallback |

Một cách dựng và ghi quan sát là:

```js
const hostA = document.createElement('study-note');
const hostB = document.createElement('study-note');
const emptyTitle = document.createElement('span');
emptyTitle.slot = 'title';
hostB.append(emptyTitle);
const hostC = document.createElement('study-note');
hostC.append(document.createTextNode('   '));
document.getElementById('note-list').append(hostA, hostB, hostC);
for (const [label, host] of [['A', hostA], ['B', hostB], ['C', hostC]]) {
  for (const slot of host.shadowRoot.querySelectorAll('slot')) {
    console.log(label, slot.name || 'mặc định', slot.assignedNodes());
  }
}
```

assignedNodes không truyền flatten cho biết danh sách được gán trực tiếp, không phải danh sách chữ nhìn thấy. Khi danh sách trực tiếp rỗng, nội dung dự phòng vẫn có thể được trình bày; bật flatten thay đổi loại câu hỏi đang quan sát. Bảng là dự đoán theo mô hình chuẩn, cần đối chiếu trên browser thật. Không dùng một mock tự trả các mảng như bảng để kết luận nền tảng đã thực hiện đúng phân phối.

### Đáp án bài 4 — Cập nhật nhỏ nhất, giữ đúng chủ sở hữu

Trên một bản lab mới, lấy khung đầu có p do trang cấp. Đánh dấu trước khi sửa để chứng minh không chỉ giữ hình thức của nút mà còn giữ trạng thái trong instance:

```js
const noteToEdit = document.querySelector('study-note');
const buttonBefore = noteToEdit.shadowRoot.querySelector('[data-mark]');
if (buttonBefore.getAttribute('aria-pressed') === 'false') buttonBefore.click();
const pageParagraph = noteToEdit.querySelector('p');
pageParagraph.textContent = 'Cập nhật đúng đoạn văn, giữ nguyên khung ghi chú.';
const buttonAfter = noteToEdit.shadowRoot.querySelector('[data-mark]');
console.assert(buttonBefore === buttonAfter);
console.assert(buttonAfter.getAttribute('aria-pressed') === 'true');
console.assert(pageParagraph.parentNode === noteToEdit);
```

Thay text của p giữ chính p và host; không dùng một chuỗi HTML giống nút cũ để đánh tráo kiểm tra đồng nhất. Các assert kiểm tra tham chiếu và trạng thái ứng dụng; tác động focus thật vẫn cần lượt thao tác có bàn phím.

### Đáp án bài 5 — Hai bảng và hai mức kết luận

normalizeDraft là hàm cục bộ trong IIFE. Muốn kiểm thử riêng, sao chép đúng định nghĩa thuần của nó vào ngữ cảnh thử độc lập, không cần gỡ phạm vi của demo hoặc thêm hàm công khai chỉ để chạy bảng. Dùng `'a'.repeat(n)` để tạo chuỗi chữ a dài n đơn vị mã UTF-16.

| Ca logic | Đầu vào title / body | Kết quả dự kiến |
| --- | --- | --- |
| Hợp lệ và trim | Chuỗi hai bên có dấu cách quanh Ôn DOM / Đọc cây | ok true; title Ôn DOM và body Đọc cây |
| Tiêu đề trắng | Ba dấu cách / Đọc cây | ok false; field title |
| Nội dung trắng | Ôn DOM / ba dấu cách | ok false; field body |
| Biên tiêu đề | `'a'.repeat(80)` / x | ok true; title length 80 |
| Vượt tiêu đề | `'a'.repeat(81)` / x | ok false; field title |
| Biên nội dung | x / `'a'.repeat(400)` | ok true; body length 400 |
| Vượt nội dung | x / `'a'.repeat(401)` | ok false; field body |
| Cả hai không hợp lệ | Chuỗi rỗng / chuỗi rỗng | field title, vì kiểm tra tiêu đề trước |

Hàm nhận chuỗi trong hợp đồng của form; bảng không hứa xử lý mọi kiểu JavaScript. Không đổi chữ ký bằng cách tự ép mọi object thành chuỗi để làm một ca ngoài hợp đồng vượt qua.

| Ca native | Đầu vào và thao tác | Điều cần quan sát / cách báo |
| --- | --- | --- |
| Phân phối slot | Ba host của bài 3, đọc assignedNodes và giao diện | Ghi mảng thực, fallback từng slot và môi trường; chưa mở browser thì NOT_RUN |
| Đánh dấu bằng bàn phím | Tab tới nút native, kích hoạt theo bàn phím nền tảng | Đối chiếu nút đúng khung, aria-pressed và viền focus; mock click không phải kết quả này |
| Không giành focus khi thêm | Nhập dữ liệu hợp lệ rồi gửi form bằng bàn phím | Ghi điểm focus trước/sau, số khung và khả năng đi tiếp; thử AT riêng nếu cần xác nhận thông báo |

Mỗi dòng thêm cột kết quả thực tế khi chạy, không điền PASS bằng suy luận. Cặp bảng giúp giữ ca logic tái lập được mà vẫn nhìn thấy phần bằng chứng nền tảng chưa có.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao template.content khác với các node con DOM thông thường của chính template?
2. Sau khi append một DocumentFragment, vì sao truy vấn trên fragment có thể không tìm được phần tử vừa chèn?
3. Slot có đổi cha DOM của node được cấp vào thành chính slot không? Điều đó ảnh hưởng quyền sửa nội dung thế nào?
4. Vì sao sao chép markup có nút không đủ để sao chép listener addEventListener và trạng thái riêng của một instance đang dùng?
5. Khi span title không có chữ, vì sao không thể chỉ nhìn vùng trống để kết luận fallback đang hiển thị?
6. Một bộ mock xác nhận mọi nhánh normalizeDraft đã đúng có chứng minh được đường Tab, phân phối slot và thông báo AT không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Template thông thường cung cấp nguồn trong fragment content riêng; nó không tự là một instance đã chèn. Tìm dữ liệu bằng template.childNodes thay cho content là đọc sai cây đang cần nhân bản.
2. Thao tác chèn chuyển các con của fragment sang đích, không chèn một phần tử bao fragment. Muốn cập nhật sau đó phải giữ tham chiếu hoặc truy vấn từ đích, không coi fragment như bản đồ lưu vị trí cũ.
3. Không. Node vẫn ở light DOM của host, chỉ được phân phối vào vị trí trình bày. Trong hợp đồng bài này, trang tiếp tục sửa node đó; component giữ cấu trúc shadow và trạng thái riêng của nút.
4. Listener đăng ký bằng API không được copy cùng markup; trạng thái JavaScript riêng cũng không phải hợp đồng nhân bản host đang chạy. Demo tạo instance mới rồi gắn listener lên nút của chính nó, thay vì lấy một host cũ làm bản thiết kế.
5. Span rỗng vẫn là một node được gán có tên. Nội dung nhìn trắng có thể do node đó không có chữ chứ không phải do fallback rỗng; cần kiểm tra đúng danh sách được gán và hợp đồng dữ liệu.
6. Không. Mock chỉ chứng minh những quy tắc và nhánh mà mô hình thử thực hiện. Cơ chế slot/upgrade native, thao tác bàn phím, hình ảnh focus và lời đọc AT đòi hỏi quan sát riêng trong môi trường được ghi rõ.

</details>

## Checklist trước khi xuất bản

- [ ] Nguồn template tồn tại đúng kiểu trước khi bất kỳ constructor nào cần dùng nó.
- [ ] Mỗi lần tạo instance import một bản cấu trúc sâu mới, không tiêu thụ source.content.
- [ ] Quyền sửa nguồn, shadow tree và light DOM được ghi rõ trong hợp đồng.
- [ ] Truy vấn nội bộ giới hạn theo instance; không dùng node toàn trang cho mọi nút.
- [ ] Không có ID lặp trong cùng cây; mọi label và IDREF có đích tương ứng.
- [ ] Listener gắn lên node thực của từng instance, không trông chờ clone sao chép listener API.
- [ ] Tên title/footer và loại nội dung cho phép khớp giữa template với trang cấp nội dung.
- [ ] Kiểm tra riêng host trống, span rỗng, text khoảng trắng và tên slot không tồn tại.
- [ ] Chuỗi form chỉ đi vào textContent; đích liên kết footer vẫn thuộc tập cố định của lab.
- [ ] Ca dữ liệu không hợp lệ không thêm host dở dang; báo đúng trường cần sửa.
- [ ] Sửa câu chữ hoặc thêm khung không thay lại các instance không liên quan; kiểm tra cả tham chiếu và trạng thái.
- [ ] Ghi riêng kết quả tĩnh/mock, browser, bàn phím và AT; phần chưa chạy vẫn ghi chưa chạy, không tuyên bố đạt chung.

## 9. Điều cần mang theo

Một thiết kế tái sử dụng tốt không chỉ làm cho hai đoạn giao diện trông giống nhau. Nó còn nói rõ ai tạo nguồn mẫu, ai sở hữu mỗi bản sao, ai được sửa nội dung truyền vào và trạng thái nào phải được giữ lại.

Với tình huống trong bài, cấu trúc nội bộ được tạo mới cho mỗi khung, còn nội dung của trang được đưa qua slot. Chúng ta không tiêu thụ nguồn mẫu, không dùng lại một node cho hai vị trí, không nhận markup từ form và không sửa lại cả danh sách để thêm một ghi chú. Các quyết định nhỏ đó giúp việc kiểm tra và mở rộng có một ranh giới rõ ràng.

## Tài liệu tham khảo

- [WHATWG HTML — The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element): mô hình template thông thường và nơi chứa nội dung mẫu.
- [WHATWG DOM — Shadow tree slots](https://dom.spec.whatwg.org/#shadow-tree-slots): phân phối node giữa light DOM và vị trí slot.
- [WHATWG HTML — Custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): kiểm tra ràng buộc khi dựng instance.
- [MDN — Document.importNode](https://developer.mozilla.org/en-US/docs/Web/API/Document/importNode) và [Node.cloneNode](https://developer.mozilla.org/en-US/docs/Web/API/Node/cloneNode): phân biệt ngữ cảnh bản sao, listener và ID.
- [MDN — DocumentFragment](https://developer.mozilla.org/en-US/docs/Web/API/DocumentFragment) và [Node.appendChild](https://developer.mozilla.org/en-US/docs/Web/API/Node/appendChild): hiểu nguồn, fragment tạm và node đã chuyển đến đích.
- [MDN — Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots): đối chiếu cách cấp nội dung và nội dung dự phòng.
- [MDN — assignedNodes](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/assignedNodes) và [slotchange](https://developer.mozilla.org/en-US/docs/Web/API/HTMLSlotElement/slotchange_event): chọn đúng loại quan sát mà bài cần.
