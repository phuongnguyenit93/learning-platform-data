# Các thành phần của Web Components và phạm vi áp dụng

> **Trọng tâm bài học:** Phân chia đúng trách nhiệm của Custom Elements, Shadow DOM, template và slot để tạo một giao diện dùng lại được mà không kéo theo toàn bộ ứng dụng. **Nguyên tắc cốt lõi:** Chốt hợp đồng đầu vào, trạng thái và sự kiện trước, rồi chỉ chọn các khả năng nền tảng thực sự cần cho hợp đồng đó.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt trách nhiệm của Custom Elements, Shadow DOM, `template` và `slot`.
- Chỉ ra phần nào thuộc giao diện công khai, phần nào là chi tiết triển khai của một component.
- Đọc được một custom element đơn giản: đăng ký tên, dựng cấu trúc một lần, cập nhật khi attribute thay đổi.
- Truyền nội dung từ trang vào component, nhận sự kiện ngữ nghĩa và không phụ thuộc selector nội bộ.
- Chọn giữa HTML gốc, hàm dựng DOM, component trong framework và Web Components dựa trên nhu cầu thực tế.
- Xác định các bằng chứng cần kiểm tra thêm về trình duyệt, bàn phím, công nghệ hỗ trợ và tích hợp.

Một trang học tập có thể cần cùng một thẻ bài học ở danh sách tìm kiếm, trang lộ trình và bảng tiến độ. Sao chép HTML ban đầu khá dễ; giữ hành vi, giao diện và hợp đồng tích hợp của ba bản sao đồng nhất mới là phần khó. Web Components cho phép đóng gói một phần giao diện thành phần tử DOM có thể dùng lại, nhưng không tự quyết định kiến trúc ứng dụng thay bạn.

Bài này xây dựng mô hình tổng thể trước khi đi sâu vào từng API. Bạn sẽ làm một thẻ bài học hoạt động hoàn toàn ngoại tuyến, thay đổi trạng thái lưu trong bộ nhớ của trang và phát thông báo cho mã bên ngoài. Ví dụ không đăng nhập, không gọi API, không đọc tệp của người dùng và không lưu dữ liệu sau khi tải lại.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết class JavaScript, kế thừa cơ bản, `querySelector`, attribute, listener và sự kiện DOM. Không cần bundler, thư viện hoặc máy chủ để chạy ví dụ chính.

## 2. Bốn mảnh ghép, không phải bốn thứ bắt buộc luôn đi cùng nhau

| Mảnh ghép | Câu hỏi nó trả lời | Dấu hiệu trong ví dụ |
| --- | --- | --- |
| Custom Elements | Làm sao một tên thẻ có class, API và phản ứng vòng đời riêng? | `class LessonCard extends HTMLElement`, `customElements.define(...)` |
| Shadow DOM | Làm sao component có cây DOM nội bộ và phạm vi style riêng? | `attachShadow({ mode: "open" })` |
| HTML template | Làm sao chuẩn bị sẵn cấu trúc để tạo các bản sao? | `<template>` và `template.content.cloneNode(true)` |
| Slot | Nội dung do trang sở hữu được trình bày ở đâu trong shadow tree? | `<slot name="title">` và `<slot>` |

Đây là một cách phối hợp các khả năng của nền tảng, không phải một đối tượng có sẵn tên `WebComponent` mà bạn phải khởi tạo. Có thể viết custom element không dùng Shadow DOM. Có thể dùng Shadow DOM trên phần tử phù hợp mà không đăng ký custom element. Một template cũng có thể phục vụ hàm dựng DOM thông thường. Slot trong bài dùng để phối hợp light DOM với shadow tree, không phải cú pháp nội suy JavaScript.

Đừng đưa đủ mọi API vào mỗi component chỉ để chứng minh nó là Web Component. Nếu một hàm tạo các hàng danh sách đã đáp ứng việc dùng lại và không cần API phần tử riêng, hàm đó có thể là lựa chọn nhẹ hơn.

### Custom Elements: tên thẻ là điểm tích hợp

Trong bài, `<lp-lesson-card>` là autonomous custom element: tên thẻ riêng, class kế thừa `HTMLElement`. Tên hợp lệ cần tuân thủ quy tắc của chuẩn; lựa chọn tên chữ thường có dấu gạch nối và tiền tố của dự án như `lp-lesson-card` là cách dễ quản lý. Chỉ có dấu gạch nối chưa đủ để mọi chuỗi tùy ý thành tên hợp lệ. Đăng ký nối tên với class trong registry đang dùng. [HTML Standard: Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-elements).

Một biến JavaScript trỏ đến phần tử vẫn có thể dùng các thao tác DOM quen thuộc. Điểm bổ sung là hợp đồng mà tác giả component định nghĩa, chẳng hạn property `saved` và sự kiện `lesson-save-change`. Tên có vẻ giống HTML không khiến chúng tự có ngữ nghĩa của nút, form hay vùng điều hướng.

### Shadow DOM: một cây nội bộ, không phải một tài liệu độc lập

Phần tử `<lp-lesson-card>` là **host**. Shadow root gắn vào host chứa cấu trúc bên trong. Các phần tử con viết trực tiếp trong host thuộc **light DOM**. Khi dùng slot, chúng vẫn thuộc cây light DOM; quá trình phân phối slot không biến chúng thành con DOM của thẻ `slot`. [DOM Standard: Shadow tree](https://dom.spec.whatwg.org/#shadow-trees).

Selector của `document` không tự xuyên vào các shadow tree để tìm phần tử nội bộ. Tuy nhiên, font và một số giá trị kế thừa, CSS custom properties, nội dung được slot và các điểm style công khai vẫn cần thiết kế rõ. `mode: "closed"` làm getter `host.shadowRoot` không cung cấp shadow root, chứ không biến component thành vùng chứa bí mật hoặc một biên phân quyền. [MDN: Using shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM).

Vì thế, dùng shadow để giảm phụ thuộc cấu trúc và style, không dùng nó để bảo vệ dữ liệu mà trang không được phép biết. Nếu một widget cần một ngữ cảnh tài liệu tách biệt, phải đánh giá công cụ phù hợp với yêu cầu đó; đây không phải bài toán mà thêm `closed` sẽ giải quyết.

### Template: khuôn cấu trúc, không phải bộ đồng bộ dữ liệu

Trong trường hợp template thông thường của ví dụ, nội dung ở `template.content` là một `DocumentFragment` chưa được trình bày như nội dung trang. Mỗi instance nhận một bản sao sâu. Việc đổi dữ liệu sau đó vẫn do mã component thực hiện; không có cơ chế binding tự sinh chỉ vì dùng `template`. Bài không dùng Declarative Shadow DOM. [HTML Standard: The template element](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element).

Nếu chuyển thẳng các node của `template.content` vào instance đầu mà không clone, bạn đã tiêu thụ khuôn thay vì tạo một bản sao. Kết quả là instance sau có thể không nhận cấu trúc mong muốn. Đây là lỗi về quyền sở hữu node, không phải giới hạn của việc dùng nhiều component.

### Slot: trang cấp nội dung, component cấp bố cục

Slot có tên nhận các con phù hợp của host có attribute `slot` tương ứng. Slot không tên nhận nội dung không được chỉ định sang slot có tên. Fallback của slot dùng khi không có node được gán vào slot đó; nó không phải phép kiểm tra mọi trường hợp “nội dung có nghĩa hay không”. Ví dụ một phần tử rỗng đã được gán vẫn không đồng nghĩa với không có node được gán. [MDN: Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots).

Trong thẻ bài học, trang quyết định tên bài và đoạn mô tả. Component không cần biết tên đó đến từ tệp tĩnh hay dữ liệu API. Cách tách này giữ phần nội dung gần nơi lắp ráp trang, trong khi hành vi lưu bài có một chỗ triển khai.

## 3. Thiết kế hợp đồng trước khi viết class

Giả sử chúng ta có hai bài hư cấu:

- Mã `dom`: “DOM cơ bản”, ban đầu chưa lưu.
- Mã `events`: “Sự kiện trong trình duyệt”, ban đầu đã lưu.

Một lần bấm chỉ thay trạng thái của đúng thẻ đó. Trang cần biết mã bài và trạng thái mới để hiển thị một thông báo. Không có khái niệm tài khoản, đồng bộ máy chủ hay xác nhận ghi bền vững trong bài này.

| Bề mặt công khai | Hợp đồng của ví dụ | Điều không hứa |
| --- | --- | --- |
| Tên phần tử | `lp-lesson-card` | Không thay thế mọi kiểu thẻ trong hệ thống |
| Attribute `lesson-id` | Chuỗi định danh do trang cấp | Component không tự tạo mã toàn cục hoặc kiểm tra tồn tại trên máy chủ |
| Attribute `saved` | Có mặt nghĩa là đã lưu; vắng mặt nghĩa là chưa lưu | `saved="false"` không có nghĩa là false |
| Property `saved` | Nhận và trả boolean sau khi phần tử đã được định nghĩa/nâng cấp | Không nhận chuỗi `"true"`, object hay Promise |
| Slot `title` | Nội dung chữ của tiêu đề, dùng phần tử như `span` | Không tự chọn cấp heading cho mọi ngữ cảnh |
| Slot mặc định | Đoạn nội dung mô tả do trang quản lý | Không tự kiểm duyệt hoặc biến dữ liệu thành HTML |
| Sự kiện `lesson-save-change` | Sau thao tác người dùng: `detail` có `lessonId`, `saved` | Đổi property bằng chương trình không phát lại sự kiện này |
| Biến CSS `--lesson-accent` | Màu đường viền nhấn của thẻ | Không cam kết style của mọi node nội bộ |

**Quyết định thiết kế thứ nhất:** `saved` là một nguồn trạng thái duy nhất, được biểu diễn bằng sự có mặt của attribute. Getter đọc nguồn đó, setter đổi nguồn đó, và hàm render đọc lại nguồn đó. Không có một biến `_saved` khác có thể quên đồng bộ.

**Quyết định thiết kế thứ hai:** sự kiện mô tả “trạng thái lưu vừa thay đổi do người dùng”, không mô tả “nút ở vị trí thứ ba vừa được bấm”. Trang không phải học selector của nút bên trong để tích hợp.

**Quyết định thiết kế thứ ba:** component dùng một nút HTML gốc. Không thêm `role="button"` lên host rồi tự viết lại thao tác bàn phím. Nút gốc cung cấp ngữ nghĩa và cơ chế kích hoạt phù hợp; `aria-pressed` thể hiện trạng thái bật/tắt, còn tên nút giữ ổn định. Vẫn phải kiểm tra trải nghiệm thực tế trong ngữ cảnh dùng. [MDN: The button element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/button), [WAI-ARIA APG: Button Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/button/).

**Giới hạn có chủ ý:** shadow tree của thẻ dùng `h2`; trang minh họa đặt các thẻ dưới `h1`. Trong thư viện tổng quát, cần thiết kế lại cách cung cấp heading nếu component xuất hiện ở nhiều cấp tài liệu. Không giải quyết việc này bằng cách đặt tùy tiện nhiều cấp heading theo kích thước chữ.

### Luồng phối hợp trong bản minh họa

Sơ đồ dưới phân biệt cấu trúc dựng một lần với hai đường cập nhật sau nâng cấp. Mũi tên là quan hệ trách nhiệm của mã ví dụ, không mô tả toàn bộ thuật toán phản ứng của trình duyệt.

```mermaid
flowchart TD
  A["Trang cấp host và template"] --> B["Đăng ký tên với class"]
  B --> C["Mỗi instance dựng shadow và clone template"]
  C --> D["Slot trình bày nội dung do trang cấp"]
  D --> E["Render từ attribute saved"]
  E --> F{"Nguồn thay đổi tiếp theo?"}
  F -->|"Click nút"| G["Đảo trạng thái qua property boolean"]
  F -->|"Mã trang đặt property"| H["Kiểm kiểu boolean và đổi attribute"]
  G --> I["Phản ứng attribute cập nhật node hiện có"]
  H --> I
  I --> J{"Thao tác có đến từ handler click?"}
  J -->|"Có"| K["Phát lesson-save-change trên host"]
  J -->|"Không"| L["Không phát sự kiện thao tác"]
  K --> M["Trang cập nhật thông báo ngoài thẻ"]
  M --> F
  L --> F
```

## 4. Ví dụ hoàn chỉnh: hai thẻ bài học ngoại tuyến

**Đầu vào cụ thể:** hai bản ghi `dom` và `events` cùng tiêu đề, mô tả và trạng thái ban đầu ở hợp đồng trên. **Sản phẩm đầu ra:** một tệp HTML độc lập hiển thị hai thẻ; bấm một thẻ đổi boolean của riêng nó và thông báo ngoài nêu đúng bài, không ghi bền vững.

Ba lựa chọn thiết kế được kiểm tra xuyên suốt ví dụ là: attribute làm nguồn trạng thái duy nhất; một nút gốc giữ nguyên node khi render; và sự kiện mang mã bài thay vì chi tiết DOM nội bộ. Các nhánh biên gồm thiếu nội dung slot, mã bài ngoài bảng tên, boolean viết thành chuỗi và gỡ/nối lại instance; phần 7 chỉ rõ cách quan sát từng nhánh.

Chép toàn bộ khối dưới vào một tệp `lesson-cards.html`, mở bằng trình duyệt hiện đại, rồi thử từng thẻ. Mã đặt script sau template và các thẻ, để các đầu vào tĩnh đã được phân tích trước khi đăng ký. Không cần cài gói, tải font hay có mạng.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Thẻ bài học ngoại tuyến</title>
  <style>
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #172033;
      background: #ffffff;
    }
    lp-lesson-card { display: block; margin-block: 1rem; }
    lp-lesson-card[lesson-id="events"] { --lesson-accent: #7054a6; }
    #activity { min-height: 3.2em; }
  </style>
</head>
<body>
  <h1>Tủ bài học minh họa</h1>
  <p>Trạng thái chỉ tồn tại trong trang này. Tải lại sẽ về dữ liệu ban đầu.</p>

  <lp-lesson-card lesson-id="dom">
    <span slot="title">DOM cơ bản</span>
    <p>Tìm phần tử và cập nhật nội dung bằng các API DOM.</p>
  </lp-lesson-card>

  <lp-lesson-card lesson-id="events" saved>
    <span slot="title">Sự kiện trong trình duyệt</span>
    <p>Gắn listener và phân biệt sự kiện với hành động ứng dụng.</p>
  </lp-lesson-card>

  <p id="activity" role="status">Chưa có thao tác lưu hoặc bỏ lưu.</p>

  <template id="lesson-card-template">
    <style>
      :host { display: block; color: inherit; }
      article {
        border: 1px solid #697386;
        border-inline-start: 0.4rem solid var(--lesson-accent, #245a8d);
        border-radius: 0.5rem;
        padding: 1rem;
        background: #ffffff;
      }
      h2 { margin-block: 0 0.5rem; font-size: 1.25rem; }
      button {
        font: inherit;
        padding: 0.4rem 0.8rem;
        color: #172033;
        background: #ffffff;
        border: 2px solid #245a8d;
        border-radius: 0.3rem;
      }
      button[aria-pressed="true"] { background: #e6f1fb; }
      button:focus-visible { outline: 3px solid #8b3e00; outline-offset: 3px; }
      .state { margin-block-end: 0; }
    </style>
    <article aria-labelledby="title">
      <h2 id="title"><slot name="title">Bài học chưa đặt tên</slot></h2>
      <div class="description"><slot><p>Chưa có mô tả.</p></slot></div>
      <button type="button" aria-pressed="false" aria-labelledby="action title">
        <span id="action">Lưu bài</span>
      </button>
      <p class="state"></p>
    </article>
  </template>

  <script>
    (() => {
      const activity = document.getElementById("activity");
      const template = document.getElementById("lesson-card-template");
      const names = new Map([
        ["dom", "DOM cơ bản"],
        ["events", "Sự kiện trong trình duyệt"]
      ]);

      if (!("customElements" in window) ||
          !("attachShadow" in HTMLElement.prototype) ||
          !("content" in template)) {
        activity.textContent = "Trình duyệt này chỉ hiển thị nội dung tĩnh của bản minh họa.";
        return;
      }

      class LessonCard extends HTMLElement {
        static get observedAttributes() {
          return ["saved"];
        }

        constructor() {
          super();
          const root = this.attachShadow({ mode: "open" });
          root.append(template.content.cloneNode(true));
          this._button = root.querySelector("button");
          this._state = root.querySelector(".state");

          // Listener thuộc node nội bộ, chỉ gắn một lần cho mỗi instance.
          this._button.addEventListener("click", () => {
            this.saved = !this.saved;
            this.dispatchEvent(new CustomEvent("lesson-save-change", {
              bubbles: true,
              composed: true,
              detail: {
                lessonId: this.getAttribute("lesson-id") || "",
                saved: this.saved
              }
            }));
          });
        }

        connectedCallback() {
          this._render();
        }

        attributeChangedCallback(name, oldValue, newValue) {
          if (oldValue !== newValue) this._render();
        }

        get saved() {
          return this.hasAttribute("saved");
        }

        set saved(value) {
          if (typeof value !== "boolean") {
            throw new TypeError("saved cần một giá trị boolean.");
          }
          this.toggleAttribute("saved", value);
        }

        _render() {
          const saved = this.saved;
          this._button.setAttribute("aria-pressed", String(saved));
          this._state.textContent = saved
            ? "Đang lưu trong bản minh họa."
            : "Chưa lưu trong bản minh họa.";
        }
      }

      document.addEventListener("lesson-save-change", (event) => {
        const { lessonId, saved } = event.detail;
        const name = names.get(lessonId) || "Bài học không có mã trong dữ liệu mẫu";
        activity.textContent = name + (saved ? ": đã lưu." : ": đã bỏ lưu.");
      });

      // Tệp độc lập này đăng ký đúng một lần trong registry mặc định của trang.
      customElements.define("lp-lesson-card", LessonCard);
    })();
  </script>
</body>
</html>
```

### Kết quả cần đối chiếu

| Hành động | Trạng thái DOM dự kiến | Dấu hiệu cần quan sát trên giao diện |
| --- | --- | --- |
| Mở trang | Thẻ `dom` không có `saved`; thẻ `events` có `saved` | Một bài chưa lưu, một bài đã lưu; tiêu đề và mô tả vẫn đọc được |
| Bấm nút ở thẻ `dom` | `saved` xuất hiện trên đúng host đó; nút có `aria-pressed="true"` | Dòng trạng thái trong thẻ đổi; thông báo ngoài nêu đúng bài |
| Bấm lại cùng nút | `saved` bị bỏ; `aria-pressed="false"` | Không tạo thêm thẻ hoặc nút; thông báo đổi sang đã bỏ lưu |
| Đổi trạng thái ở thẻ `events` | Thẻ `dom` không bị sửa | Hai instance không dùng chung trạng thái lưu |
| Tải lại trang | Dữ liệu quay về markup ban đầu | Không giả vờ đây là dữ liệu đã ghi bền vững |

Với bàn phím, hãy kiểm tra Tab đến từng nút và kích hoạt theo cơ chế nút gốc. Khi đổi trạng thái, mã chỉ cập nhật attribute và chữ trong node hiện có, không dựng lại nút đang nhận focus. Việc kiểm tra viền focus, thứ tự đọc, tên nút gồm “Lưu bài” và tên bài, trạng thái pressed và thông báo `status` vẫn phải làm trong tổ hợp trình duyệt/công nghệ hỗ trợ thực tế.

## 5. Đọc ví dụ theo từng ranh giới trách nhiệm

### 5.1. Khi đăng ký, markup có sẵn được nâng cấp

Hai host đã có trong trang trước lời gọi `define`. Sau khi định nghĩa được đăng ký, phần tử phù hợp có thể được nâng cấp theo cơ chế custom elements. Không cần xóa markup cũ rồi `new` một thẻ khác để nhận hành vi. Constructor bắt đầu bằng `super()`, dựng nội bộ, không đọc attribute hoặc con light DOM trong constructor. Phần cập nhật dựa trên đầu vào ở callback. [HTML Standard: Requirements for custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance).

Việc đặt script cuối tài liệu là một quyết định của bản minh họa, không phải luật rằng mọi custom element phải được đăng ký cuối trang. Khi tách mã thành module hoặc thư viện dùng chung, cần có chiến lược tải và nâng cấp rõ ràng. Không đặt cùng một tệp đăng ký hai lần rồi che lỗi đăng ký trùng mà không xác minh class và phiên bản đang tồn tại.

Một trang lớn có thể phải chờ định nghĩa trước khi dùng API riêng. `whenDefined(name)` trả Promise liên quan đến việc định nghĩa tên đó; nó không phải tín hiệu chung rằng component đã tải dữ liệu hay hoàn thành tác vụ bất đồng bộ. [MDN: CustomElementRegistry.whenDefined](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined).

Trong bản chạy đã mở và đã định nghĩa ở trên, thử bằng Console:

```javascript
const card = document.querySelector('lp-lesson-card[lesson-id="dom"]');
customElements.whenDefined("lp-lesson-card").then(() => {
  card.saved = true;
  console.log(card.saved); // true
  card.saved = false;
  console.log(card.saved); // false
});
```

Không dùng đoạn chờ này như một giao thức “sẵn sàng” hoàn chỉnh cho mọi tình huống tạo phần tử rời hoặc registry khác. Trong ví dụ, các host đích đã nằm trong tài liệu và chỉ dùng registry mặc định. Đặt property riêng trước khi phần tử được nâng cấp là một ca tích hợp khác cần thiết kế, không nằm trong hợp đồng tối thiểu của bài.

### 5.2. Khởi tạo một lần khác với kết nối một lần

Constructor gắn listener trên nút nội bộ của mỗi instance đúng một lần. `connectedCallback` chỉ cập nhật hiển thị nên gọi lại không tạo nút hoặc listener mới. Một phần tử có thể được gỡ rồi nối lại; đừng coi callback kết nối như sự kiện chỉ xuất hiện một lần trong cả đời đối tượng. Nếu sau này thêm listener lên `window`, timer hoặc subscription, cần xác định cách thu hồi và đăng ký lại phù hợp. [MDN: Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements).

Ví dụ hiện tại không có tài nguyên ngoài instance cần dọn khi ngắt kết nối, nên không thêm `disconnectedCallback` rỗng chỉ để đủ tên API. Nút con vẫn thuộc shadow tree của chính instance khi host được gỡ. Giữ một listener trên nút đó không giống đăng ký một listener toàn cục mới mỗi lần kết nối.

### 5.3. Đổi trạng thái không đồng nghĩa với phát sự kiện người dùng

Khi bấm nút, mã đổi `saved`, rồi phát `lesson-save-change` trên host. Khi trang tự đặt `card.saved = true`, mã vẫn render lại nhưng không phát sự kiện này. Đó là hợp đồng được chọn để tránh vòng phản hồi: trang phản ứng với sự kiện, đặt lại dữ liệu, rồi vô tình nhận lại cùng sự kiện.

`bubbles` phục vụ listener ủy quyền trên tổ tiên. `composed` quyết định khả năng đi qua ranh giới shadow trong đường truyền. Sự kiện ví dụ phát từ host, không phải từ nút nội bộ; nếu host nằm trong một shadow tree khác thì lựa chọn `composed: true` còn có ý nghĩa với việc đi ra ngoài cây đó. Không nên suy ra mọi sự kiện tự tạo đều mặc định vượt shadow boundary. [MDN: Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed).

Trang nhận dữ liệu nghiệp vụ nhỏ trong `detail`, thay vì cần truy tìm nút qua `event.target`. Trong các sự kiện đi qua shadow, target có thể được retarget để phù hợp với ranh giới cây; selector bám vào target nội bộ không phải hợp đồng bền vững. [DOM Standard: Events](https://dom.spec.whatwg.org/#events).

Nếu sau này thật sự ghi lên máy chủ, “người dùng vừa chọn lưu” và “máy chủ đã ghi thành công” phải là hai trạng thái được phân biệt. Sự kiện trong bản minh họa không phải biên lai ghi dữ liệu.

### 5.4. Slot giữ quyền sở hữu nội dung cho trang

Trong Console, vẫn có thể tìm `span[slot="title"]` bằng selector trên host, vì span thuộc light DOM:

```javascript
const domCard = document.querySelector('lp-lesson-card[lesson-id="dom"]');
console.log(domCard.querySelector('[slot="title"]').textContent);
// DOM cơ bản

console.log(domCard.querySelector("button"));
// null: nút thuộc shadow tree, không phải con light DOM của host.

console.log(domCard.shadowRoot.querySelector("button").getAttribute("aria-pressed"));
// "true" hoặc "false", tùy trạng thái hiện tại của bản chạy.
```

Hai lệnh cuối dùng để học mô hình cây, không phải mẫu tích hợp cho ứng dụng tiêu thụ component. Nếu ứng dụng phải sửa `shadowRoot.querySelector("button")` để dùng component, hãy hỏi liệu hợp đồng public có đang thiếu một property hoặc sự kiện cần thiết không.

Không coi mọi node trong slot mặc định là đoạn mô tả hợp lệ theo nghiệp vụ. Ví dụ chỉ cấp các đoạn văn tĩnh do tác giả kiểm soát. Một thư viện nhận nội dung phức tạp cần ghi rõ loại nội dung được phép, nội dung nào tương tác được, và trách nhiệm kiểm tra của nơi gọi.

### 5.5. Có phạm vi style không có nghĩa là không cần theme

Trang đổi `--lesson-accent` trên thẻ thứ hai, còn style nội bộ dùng `var(...)` để nhận giá trị. Đây là điểm theme nhỏ, có chủ đích. Màu nhấn không phải dấu hiệu duy nhất của trạng thái lưu: còn có chữ và `aria-pressed`.

Với thư viện cần cho phép trang style một phần tử nội bộ cụ thể, `part` và `::part()` là một lựa chọn thiết kế API style; không nhất thiết phải mở mọi node. Bài chưa xuất `part`, nên không cam kết các class `.state` hoặc `.description` là public. [MDN: ::part()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/::part).

Nội dung slotted không được biến thành shadow child chỉ vì hiển thị trong thẻ. Nếu dùng `::slotted()`, phải hiểu phạm vi selector của nó thay vì kỳ vọng style mọi hậu duệ sâu trong nội dung được gán. Ví dụ này để trang tự style phần mô tả light DOM, không cần `::slotted()`. [MDN: ::slotted()](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/::slotted).

## 6. Phạm vi áp dụng: quyết định bằng chi phí tích hợp

Web Components có ích khi ranh giới DOM công khai là điều bạn thực sự cần. “Không phụ thuộc framework” là một lợi ích tiềm năng của hợp đồng HTML/DOM, không phải lời đảm bảo rằng mọi framework hoặc mọi wrapper đều truyền property, boolean và sự kiện đúng ý bạn mà không kiểm thử.

| Tình huống | Hướng cân nhắc đầu tiên | Điều cần xác minh |
| --- | --- | --- |
| Một khối văn bản lặp lại ở một trang | Template phía máy chủ hoặc hàm dựng DOM | Đã có đủ tính dùng lại chưa? |
| Một nút gửi biểu mẫu | `button` gốc | Có thật sự thiếu khả năng nền tảng nào không? |
| Một cụm UI dùng ở nhiều ứng dụng với công nghệ khác nhau | Web Component có API nhỏ, tài liệu rõ | Đầu vào, sự kiện, theme, khả năng tiếp cận và vòng đời tích hợp |
| Màn hình ứng dụng đã thống nhất framework | Component theo công cụ hiện có | Có lợi ích đủ lớn để thêm một mô hình state/tích hợp khác không? |
| Nội dung cần có ích khi script chưa chạy | HTML nền có nghĩa, nâng cấp dần | Nội dung fallback và thao tác cốt lõi còn dùng được đến mức nào? |
| Cần router, cache API, phân quyền, kiểm tra form toàn ứng dụng | Thiết kế các lớp ứng dụng tương ứng | Custom element không tự cung cấp các chức năng đó |
| Cần cô lập CSS cho một cụm UI | Cân nhắc Shadow DOM cùng API theme | Những style nào phải đi qua ranh giới? |

### Một cách ra quyết định thực dụng

Trước khi chọn công cụ, hãy trả lời ba câu hỏi bằng chi tiết của sản phẩm:

1. **Ai là người tiêu thụ?** Nếu chỉ có một nơi dùng và cùng một hệ công cụ, sự đơn giản có thể quan trọng hơn tính độc lập. Nếu nhiều nhóm dùng cùng một thẻ trên các trang khác nhau, hợp đồng DOM chung đáng đầu tư hơn.
2. **Cái gì cần ổn định?** Với thẻ bài học, mã bài, boolean lưu, slot và sự kiện cần ổn định. Thứ tự div, tên biến nội bộ và cách triển khai render có thể thay đổi.
3. **Ai trả chi phí bảo trì?** Component dùng lại cần người chịu trách nhiệm về tài liệu, phiên bản, kiểm thử trình duyệt, keyboard/AT, theme và hồi quy. Một tên thẻ đẹp không làm các trách nhiệm đó biến mất.

Ví dụ trong bài chỉ là một ranh giới nhỏ của nền tảng học tập. Nó không nên tự tải lộ trình, đọc token, thay router hay giành quyền quyết định lưu trên máy chủ. Nếu đưa tất cả vào thẻ, tái sử dụng một thẻ sẽ kéo theo toàn bộ ứng dụng.

### Khi dùng với framework hoặc máy chủ

Trong một thử nghiệm tích hợp, hãy xác minh ít nhất bốn đường: attribute dạng chuỗi, property có kiểu, sự kiện DOM tự tạo, và thời điểm định nghĩa/nâng cấp. Không dùng một bản demo thuần DOM để kết luận đường tích hợp framework đã đúng.

Markup được máy chủ trả về, khả năng nhìn thấy nội dung trước nâng cấp và quá trình hydration là các quyết định riêng. Ví dụ dùng inline script không chứng minh một chiến lược SSR hoặc hydration cho thư viện sản phẩm. Tương tự, một registry mặc định trong trang nhỏ không chứng minh nhiều phiên bản cùng tên sẽ cùng tồn tại mà không cần thiết kế.

Không cần áp dụng mọi kỹ thuật nâng cao ở bài tổng quan này. Cần nhận ra chúng là phần phải đánh giá khi phạm vi sử dụng mở rộng.

## 7. Các tình huống biên nên thử ngay

### Attribute boolean có mặt với giá trị “false”

Chạy trên bản demo đã định nghĩa:

```javascript
const sample = document.querySelector('lp-lesson-card[lesson-id="dom"]');
sample.setAttribute("saved", "false");
console.log(sample.saved); // true: theo hợp đồng, attribute đang có mặt.
sample.removeAttribute("saved");
console.log(sample.saved); // false
sample.saved = true;      // Property yêu cầu boolean thật.
```

Đây là hợp đồng tác giả áp dụng cho attribute của custom element, không phải mọi attribute tùy biến đều tự được trình duyệt diễn giải thành boolean. Không viết `sample.saved = "false"`; setter ví dụ chủ động từ chối kiểu chuỗi để phát hiện việc dùng sai.

### Thiếu tiêu đề hoặc mô tả

Thử một thẻ mới bằng mã sau sau khi trang đã định nghĩa component:

```javascript
const emptyCard = document.createElement("lp-lesson-card");
emptyCard.setAttribute("lesson-id", "extra");
document.body.append(emptyCard);
```

Vì không có nội dung được gán, các fallback của slot được dùng. Mã `extra` không có trong `names`, nên thông báo ngoài dùng nhãn dự phòng. Đây là đường demo để quan sát đầu vào thiếu, không phải khuyến nghị xuất bản danh sách toàn những bài “chưa đặt tên”. Kiểm tra chất lượng nội dung vẫn thuộc quy trình biên soạn và lắp ráp trang.

### Gỡ rồi nối lại cùng instance

```javascript
const reusedCard = document.querySelector('lp-lesson-card[lesson-id="events"]');
const parent = reusedCard.parentNode;
const next = reusedCard.nextSibling;
const savedBefore = reusedCard.saved;
reusedCard.remove();
parent.insertBefore(reusedCard, next);
console.log(reusedCard.saved === savedBefore); // true
```

Thử bấm một lần sau khi nối lại và kiểm tra chỉ có một thông báo sự kiện của thao tác đó. Không suy ra rằng mọi cơ chế di chuyển phần tử trong nền tảng có cùng callback theo mọi cách; bản thử dùng chính thao tác gỡ và chèn đã nêu.

### Script không chạy

Đọc trang sau khi tắt JavaScript theo công cụ trình duyệt bạn dùng rồi tải lại. Tên và đoạn mô tả ở light DOM phải vẫn là nội dung có ích; không có nút lưu của shadow tree vì hành vi chưa được dựng. Mục tiêu fallback của ví dụ là đọc được nội dung, không phải cung cấp tính năng lưu ngoại tuyến khi không có JavaScript.

## 8. Kiểm thử: điều gì được chứng minh ở mỗi lớp?

| Lớp | Có thể đối chiếu | Không được kết luận thay |
| --- | --- | --- |
| Đọc mã và kiểm tra cú pháp | Tên API, thứ tự khai báo, cấu trúc hàm, block đóng đủ | Không chứng minh nâng cấp, slotting hoặc render thật |
| Test logic bằng mock được kiểm soát | Quy tắc boolean, số sự kiện do handler chủ động phát, dữ liệu `detail` | Không chứng minh thuật toán trình duyệt hoặc accessibility tree |
| Test DOM trong trình duyệt thật | Hai instance, shadow root, slot, phản ứng attribute, gỡ/nối lại | Chưa đủ để kết luận người dùng trình đọc màn hình nhận đúng thông báo |
| Thử bàn phím và công nghệ hỗ trợ | Hành trình tác vụ, tên, trạng thái, thông báo trong cấu hình đã ghi nhận | Không tự chứng nhận toàn bộ hệ thống đạt WCAG |
| Test trong trang tiêu thụ | Framework/wrapper, theme, nội dung thật, chu kỳ mount/unmount | Không thay cho thử các trình duyệt mục tiêu khác |

Khi tự chạy, ghi rõ trình duyệt, phiên bản, hệ điều hành, cách thao tác và kết quả quan sát. Với công nghệ hỗ trợ, ghi cả tên và phiên bản, không chỉ “đã test a11y”. Một kết quả pass có phạm vi là cấu hình và ca thử đã thực hiện.

Danh sách ca thử khởi đầu cho ví dụ:

1. Mở mới: trạng thái hai bài khớp markup.
2. Bấm một lần: chỉ đúng instance đổi; trang nhận đúng mã và boolean.
3. Bấm hai lần: trạng thái trở lại ban đầu; không mọc thêm node.
4. Đặt property bằng chương trình: giao diện đổi nhưng không phát sự kiện thao tác người dùng.
5. Attribute `saved="false"`: vẫn được hiểu là có lưu theo hợp đồng.
6. Gỡ rồi nối lại: trạng thái giữ, không nhân đôi handler.
7. Thiếu nội dung slot: fallback có nghĩa; phần tử rỗng có slot là một trường hợp riêng.
8. Không có JavaScript: vẫn đọc được tên và mô tả gốc, không có thao tác lưu giả.
9. Bàn phím: thấy focus ở nút, kích hoạt đúng, không bị nhảy focus do thay node.
10. Công nghệ hỗ trợ: xác minh tên chứa hành động và tên bài, pressed phản ánh trạng thái, status không gây thông báo khó hiểu hoặc lặp ngoài dự kiến.

Các mục về trình duyệt và công nghệ hỗ trợ ở đây là **kế hoạch tự kiểm thử**, không phải báo cáo rằng mọi mục đã được chạy. Không có kết quả mock nào thay thế những quan sát đó.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao dễ phát sinh lỗi | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| Gọi mọi khối HTML lặp lại là cần Web Component | Tăng bề mặt API và chi phí tích hợp mà chưa có lợi ích | Bắt đầu từ nhu cầu dùng lại và quyền sở hữu hành vi |
| Mặc định custom element phải có Shadow DOM | Gắn nhầm khái niệm API phần tử với mô hình cây nội bộ | Chọn từng khả năng theo yêu cầu |
| Dùng `saved="false"` để bỏ lưu | Hợp đồng presence boolean vẫn coi là true | Bỏ attribute hoặc đặt property boolean false |
| Dựng lại toàn bộ shadow tree mỗi lần bấm | Làm mất node đang focus và trạng thái con không cần mất | Dựng cấu trúc một lần, cập nhật phần cần thay |
| Gắn listener trong callback kết nối mà không có chiến lược | Có thể nhân đôi đăng ký hoặc tài nguyên sau nối lại | Xác định phần một lần và phần theo kết nối |
| Trang dùng selector nội bộ làm API | Refactor nội bộ sẽ làm hỏng trang tiêu thụ | Cấp property, slot, event hoặc điểm theme có tài liệu |
| Cho rằng Shadow DOM tự làm UI dễ tiếp cận | Host tùy biến không tự có nghĩa của mọi điều khiển | Giữ HTML gốc bên trong, kiểm tra tên/trạng thái/bàn phím |
| Coi closed shadow là nơi giữ bí mật | Nhầm encapsulation với quyền truy cập dữ liệu | Dùng đúng mô hình bảo vệ dữ liệu của ứng dụng, không dựa vào chế độ shadow |
| Nhét cả router và lưu máy chủ vào thẻ đơn giản | Ranh giới component kéo theo phụ thuộc toàn ứng dụng | Để component phát ý định/trạng thái, lớp ứng dụng điều phối |
| Kiểm thử cú pháp rồi ghi “đã chạy trên trình duyệt” | Hai loại bằng chứng khác nhau | Báo đúng lớp đã thử và phần còn chưa xác minh |

## Bài thực hành

Mỗi bài độc lập. Bài 1–3 dùng một bản sao mới của tệp ngoại tuyến, chưa thao tác ở Console; chờ trang đăng ký phần tử trước khi gọi API riêng. Bài 4–5 dùng đúng tình huống giả định được nêu, không cần triển khai thêm ứng dụng.

### Bài 1. Chỉ ra bốn mảnh ghép

Trong ví dụ hoàn chỉnh, tìm đúng dòng hoặc cụm dòng tương ứng với tên thẻ, class/registry, shadow root, template clone, named slot và default slot. Lập bảng gồm đoạn mã, trách nhiệm và thứ nó không tự cung cấp; giải thích mảnh nào có thể tồn tại mà không cần những mảnh còn lại.

### Bài 2. Thêm một thẻ mà không sửa class

Thêm bài hư cấu `workers` với tiêu đề “Xử lý nền”, mô tả “Tách tác vụ dài khỏi luồng giao diện.” và trạng thái ban đầu chưa lưu. Bổ sung tên vào dữ liệu mẫu ngoài component để thông báo có nhãn đúng. Không sửa selector nội bộ hoặc phương thức của class. Đầu ra cần có là markup mới, một dòng dữ liệu tên và dự đoán trạng thái ba thẻ sau khi bấm thẻ mới một lần.

### Bài 3. Phân biệt đổi bằng chương trình và thao tác người dùng

Trên trang mới, chọn thẻ mã `dom` đang chưa lưu. Gắn một listener kiểm đếm `lesson-save-change` trực tiếp lên thẻ, đặt `card.saved = true`, rồi bấm nút của thẻ đúng một lần. Viết mã gắn/tháo listener và dự đoán số sự kiện cùng `detail` ở mỗi bước. Không đo bằng số lần callback attribute.

### Bài 4. Chọn công cụ cho hai nhu cầu

Nhu cầu A là hiện cùng một đoạn hướng dẫn tĩnh ở hai vị trí trên một trang. Nhu cầu B là một cụm chọn bài được dùng bởi nhiều nhóm với các công nghệ giao diện khác nhau, có hành vi, theme và tài liệu phiên bản riêng. Với mỗi nhu cầu, đề xuất giải pháp, nêu hai chi phí phải cân nhắc và một điều kiện khiến bạn đổi quyết định. Không kết luận Web Components luôn tốt hơn hoặc luôn nặng hơn.

### Bài 5. Viết báo cáo kiểm thử trung thực

Giả sử bạn mới parse JavaScript và chạy một mock kiểm tra setter boolean; chưa mở trang trong trình duyệt. Viết ba câu: điều đã xác minh, điều chưa xác minh và bước kiểm tra tiếp theo. Lập riêng một ca bàn phím với điều kiện đầu vào, thao tác và kết quả cần quan sát. Không điền sẵn kết quả thực tế khi chưa chạy.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

| Đoạn mã | Trách nhiệm | Không tự cung cấp |
| --- | --- | --- |
| `lp-lesson-card`, `class LessonCard extends HTMLElement`, `customElements.define` | Nối tên phần tử với class và API riêng | Không tự tạo shadow hoặc kho dữ liệu |
| `this.attachShadow({ mode: "open" })` | Tạo cây nội bộ gắn với host | Không tạo ranh giới phân quyền |
| `template.content.cloneNode(true)` | Tạo bản sao sâu cấu trúc khuôn | Không đồng bộ dữ liệu sau đó |
| `slot name="title"` và `slot` không tên | Chọn vị trí trình bày nội dung trang | Không đổi quyền sở hữu node light DOM |

Custom element có thể dùng light DOM; template có thể phục vụ hàm dựng DOM thông thường; shadow có thể gắn vào host phù hợp mà không cần custom element. Slot của bài phối hợp với shadow tree, nên không coi bốn khả năng là bốn công tắc luôn phải bật cùng nhau.

### Đáp án bài 2

Chèn cạnh hai thẻ hiện có, trước script:

```html
<lp-lesson-card lesson-id="workers">
  <span slot="title">Xử lý nền</span>
  <p>Tách tác vụ dài khỏi luồng giao diện.</p>
</lp-lesson-card>
```

Trong cùng scope của script, thêm `names.set("workers", "Xử lý nền");` sau khởi tạo Map và trước sử dụng. Không có attribute saved nên thẻ mới chưa lưu. Sau một lần bấm thẻ mới, chỉ `workers` có saved mới xuất hiện và pressed true; `dom` vẫn chưa lưu, `events` vẫn đã lưu. Status ngoài dự kiến là “Xử lý nền: đã lưu.” vì trang ánh xạ mã sang tên, không bắt class biết trước tên bài.

### Đáp án bài 3

Sau khi phần tử đã định nghĩa, chạy khối đầu tiên trong Console:

```javascript
const card = document.querySelector('lp-lesson-card[lesson-id="dom"]');
const observed = [];
const recordChange = (event) => {
  observed.push({ ...event.detail });
};
card.addEventListener("lesson-save-change", recordChange);
card.saved = true;
console.log(observed.length); // 0, card.saved là true.
```

Sau đó dùng bàn phím hoặc chuột kích hoạt nút của chính thẻ dom đúng một lần. Chỉ sau thao tác đó, chạy khối thứ hai:

```javascript
console.log(observed); // [{ lessonId: "dom", saved: false }]
card.removeEventListener("lesson-save-change", recordChange);
```

Khi đặt property, setter đổi attribute và render, nhưng không gọi dispatchEvent. Handler click đọc true, đảo sang false rồi phát một sự kiện có boolean false. Dùng cùng tham chiếu hàm khi tháo listener để phiên quan sát kết thúc rõ ràng; đoạn này không tự khẳng định đã kiểm tra bàn phím thật.

### Đáp án bài 4

A có thể dùng khuôn phía máy chủ hoặc hàm dựng DOM đã có: chi phí là giữ nội dung đồng nhất và tích hợp vào pipeline hiện tại. Nếu A phát triển thành một cụm tương tác có API chung ở nhiều ứng dụng, đánh giá lại ranh giới component.

B có lý do thử Web Component với property/event/slot/theme rõ: hai chi phí chính là ma trận tích hợp với các bên tiêu thụ và bảo trì trải nghiệm bàn phím/AT qua phiên bản. Nếu thực tế chỉ còn một ứng dụng, cùng framework và không có nhu cầu hợp đồng DOM độc lập, component theo công cụ đang dùng có thể đơn giản hơn. Chọn bằng bối cảnh và thử nghiệm tích hợp, không bằng số API được dùng.

### Đáp án bài 5

“Đã xác minh JavaScript parse được và mock đã kiểm tra quy tắc setter boolean. Chưa xác minh nâng cấp, slotting, render, bàn phím hoặc công nghệ hỗ trợ trên trình duyệt thật. Bước tiếp theo là mở tệp ngoại tuyến trong cấu hình mục tiêu, ghi môi trường và chạy các hành trình tác vụ đã định.”

Ca bàn phím: trang mới, dom chưa lưu và events đã lưu; Tab tới nút thẻ dom, kiểm tra focus nhìn thấy, nhấn Space một lần rồi tiếp tục Tab. Kết quả kỳ vọng là dom đã lưu, events không đổi, focus không bị thay node làm mất vị trí, lần Tab tiếp theo đi tiếp có nghĩa. Tách cột “kỳ vọng” khỏi “quan sát thực tế”; sau đó mới kiểm tra tên, trạng thái và status với AT, vì kiểm tra bàn phím không thay cho quan sát AT.

</details>

## Câu hỏi tự kiểm tra

1. Một custom element không gọi attachShadow có còn là custom element không? Vì sao?
2. Vì sao clone template không tạo ra cơ chế binding tự động?
3. Nội dung được gán vào slot đổi cha DOM sang phần tử slot hay vẫn thuộc light DOM của host?
4. Tại sao saved="false" và card.saved = false có kết quả khác trong hợp đồng bài này?
5. bubbles và composed trả lời cùng một câu hỏi về đường sự kiện không? Vì sao ví dụ đặt cả hai dù phát trên host?
6. Vì sao tên nút toggle ổn định và closed shadow không đủ để kết luận component vừa dễ tiếp cận vừa bảo vệ dữ liệu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Có. Định nghĩa tên/class cùng API phần tử không bắt buộc dùng cây shadow; chọn cây nội bộ là quyết định riêng.
2. Clone tạo node ở thời điểm gọi. Những thay đổi dữ liệu sau đó chỉ xuất hiện nếu mã render chủ động cập nhật, nên template không thay cho quản lý state.
3. Vẫn thuộc light DOM. Slot là nơi phân phối để trình bày, không phải thao tác chuyển node thành con DOM của slot; điều này giải thích selector trên host còn tìm thấy nội dung được cấp.
4. Hợp đồng attribute dựa vào sự có mặt, nên chuỗi false vẫn là true. Property yêu cầu boolean thật và false khiến setter bỏ attribute; không suy quy tắc này cho mọi custom attribute.
5. Không. bubbles liên quan đến nổi bọt qua tổ tiên; composed liên quan đến đi qua shadow boundary. Event được phát trên host nên không cần thoát chính shadow của thẻ, nhưng host có thể đang nằm trong shadow của component khác. Cần chọn cả hai theo hợp đồng tích hợp, không mặc định mọi event phải dùng chúng.
6. Tên ổn định với pressed giúp thể hiện ý nghĩa toggle, nhưng vẫn phải kiểm tra tên tính được, trạng thái và hành trình thực tế. Closed chỉ thay quyền lấy root qua getter thông thường, không phải phân quyền dữ liệu; hai yêu cầu tiếp cận và bảo vệ dữ liệu phải được thiết kế/kiểm chứng riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Viết rõ nơi dùng lại và lý do cần API phần tử thay vì chỉ nhân bản HTML.
- [ ] Chỉ ra trách nhiệm của class/registry, shadow, template và slot mà không coi chúng bắt buộc đi cùng.
- [ ] Định nghĩa tên hợp lệ đúng một lần trong registry mà ví dụ sử dụng.
- [ ] Constructor chỉ dựng nội bộ; đầu vào attribute được xử lý sau theo hợp đồng vòng đời.
- [ ] Mỗi instance clone khuôn riêng, không tiêu thụ template hoặc dùng chung node trạng thái.
- [ ] Kiểm tra cả saved vắng mặt, có mặt, có giá trị chuỗi false và property sai kiểu.
- [ ] Đổi property bằng chương trình không phát sự kiện thao tác; một click hợp lệ phát đúng một sự kiện đã công bố.
- [ ] Thử hai instance và gỡ/nối lại: không đổi lẫn state, không nhân listener, không tạo lại nút mỗi lần render.
- [ ] Xác định fallback cho slot không có node và phân biệt với node được gán nhưng rỗng.
- [ ] Ghi rõ điểm theme công khai; trang tiêu thụ không dựa vào selector shadow nội bộ.
- [ ] Có kế hoạch và kết quả riêng cho keyboard/AT; không gọi parse hoặc mock là thử trình duyệt hay chứng nhận WCAG.
- [ ] Không hứa lưu bền vững hoặc phân quyền bằng encapsulation; công bố giới hạn bộ nhớ, heading và tích hợp.

## 9. Điều cần mang theo

Một Web Component tốt không được đo bằng việc dùng đủ API, mà bằng một ranh giới rõ và một hợp đồng dễ dùng. Custom Elements giúp phần tử có tên và hành vi; Shadow DOM tổ chức cây nội bộ; template cung cấp khuôn; slot cho phép trang đưa nội dung vào bố cục của component.

Trong ví dụ, trang sở hữu dữ liệu bài và thông báo tổng; component sở hữu một thẻ và trạng thái boolean minh họa. Sự phân chia này mới là lý do tái sử dụng được. Nếu chưa xác định được đầu vào, đầu ra và trách nhiệm kiểm thử, hãy làm rõ chúng trước khi thêm một tên thẻ mới.

## Tài liệu tham khảo

- [WHATWG HTML — Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-elements): định nghĩa, registry, nâng cấp và ràng buộc constructor.
- [WHATWG DOM — Shadow trees](https://dom.spec.whatwg.org/#shadow-trees): mô hình cây, host và slot assignment; dùng để phân biệt cây DOM với cách trình bày.
- [WHATWG HTML — Template](https://html.spec.whatwg.org/multipage/scripting.html#the-template-element): template contents và nội dung khuôn thông thường.
- [MDN — Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements): hướng dẫn API vòng đời và phản ứng với attribute.
- [MDN — Using shadow DOM](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_shadow_DOM): truy cập shadow root và phạm vi đóng gói.
- [MDN — Using templates and slots](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_templates_and_slots): nội dung có tên, mặc định và fallback.
- [MDN — Event.composed](https://developer.mozilla.org/en-US/docs/Web/API/Event/composed): đường truyền sự kiện qua shadow boundary; không đánh đồng với bubbling.
