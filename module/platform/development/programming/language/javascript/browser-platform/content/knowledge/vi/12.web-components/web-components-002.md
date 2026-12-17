# Định nghĩa autonomous custom element với customElements.define

> **Trọng tâm bài học:** Định nghĩa một autonomous custom element bằng tên và constructor phù hợp, rồi kiểm chứng từng instance qua các lần kết nối. **Nguyên tắc cốt lõi:** Registry quản lý định nghĩa; trạng thái, view và listener phải có chủ sở hữu cùng vòng đời rõ ràng ở từng instance.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đăng ký một tên hợp lệ bằng `customElements.define()` và giải thích kết quả trả về.
- Phân biệt registry, constructor, instance và trạng thái kết nối của một node.
- Phân chia công việc giữa constructor, callback kết nối và callback thuộc tính.
- Thiết kế hợp đồng boolean, method và sự kiện cho bộ đếm nhiều instance.
- Kiểm chứng định nghĩa muộn, cấu hình động và tái kết nối không tạo thêm view hoặc listener.
- Phân loại bằng chứng từ kiểm tra cú pháp, mock, trình duyệt và công nghệ hỗ trợ.

## Từ một tên thẻ đến một loại phần tử

Giả sử trang luyện tập có nhiều bộ đếm phiên học. Mỗi bộ đếm cần nhãn riêng, số đếm riêng, nút tăng và khả năng tạm khóa. Nếu mỗi nơi tự tìm DOM rồi gắn handler, việc tháo một vùng giao diện và gắn lại rất dễ tạo thêm listener hoặc làm mất trạng thái.

Ta sẽ thiết kế một phần tử `<study-tally>`. Trang chứa chịu trách nhiệm đặt nó ở đâu và nghe sự kiện; phần tử chịu trách nhiệm giữ số đếm và cập nhật giao diện của chính nó. Đây là một ví dụ nhỏ để học ranh giới giữa **khai báo class**, **đăng ký định nghĩa**, **tạo instance** và **kết nối instance vào tài liệu**.

Kiến thức cần có: class JavaScript, `extends`/`super`, thao tác DOM, thuộc tính HTML và sự kiện. Ví dụ chạy hoàn toàn ngoại tuyến, không dùng thư viện, không gọi API và không lưu dữ liệu sau khi tải lại trang.

## Autonomous không có nghĩa là một button tự nhiên

Bộ khung tối thiểu có dạng sau; hãy chạy nó trong một trang thử riêng:

```js
class StudyBadge extends HTMLElement {
  constructor() {
    super();
  }
}

customElements.define("study-badge", StudyBadge);
```

Tên dùng trong HTML là `study-badge`, không phải tên class `StudyBadge`. Đây là autonomous custom element: ta dùng thẻ riêng `<study-badge></study-badge>`, không truyền tùy chọn `extends` vào `define()`. Đừng trộn nó với customized built-in dùng một thẻ gốc và `is`. [MDN: define()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/define)

Trong thiết kế bộ đếm của bài, host `study-tally` chỉ là vỏ chứa. Ta đặt **button HTML thật** bên trong để thực hiện thao tác tăng. Không tự viết lại phím Enter, Space hay thứ tự Tab cho host. Một tên thẻ riêng không phải lời cam kết rằng nó đã có ngữ nghĩa điều khiển phù hợp.

Autonomous custom element cũng không bắt buộc phải có Shadow DOM. Bài này cố ý dùng light DOM để tập trung vào đăng ký và vòng đời. Điều đó kéo theo hợp đồng rõ ràng: phần tử sở hữu nội dung con của nó; trang ngoài không sửa các node nội bộ. Đây là quy ước tích hợp, không phải cơ chế ngăn mã ngoài truy cập.

## Chọn tên và hiểu registry

### Một quy ước tên dễ kiểm soát

Đối với mã của nhóm, hãy dùng tiền tố riêng và tên ASCII viết thường có dấu gạch nối, chẳng hạn `lp-study-tally`. Tiền tố giúp giảm va chạm giữa các gói.

Tên hợp lệ phải bắt đầu bằng chữ thường ASCII, có `-` và không chứa chữ hoa ASCII; còn có các ràng buộc về tên phần tử và danh sách tên dành riêng. Ví dụ `font-face` có gạch nối nhưng vẫn không dùng được. Đây không phải toàn bộ ngữ pháp tên; khi xây công cụ kiểm tra tổng quát, đối chiếu [HTML Standard: valid custom element name](https://html.spec.whatwg.org/multipage/custom-elements.html#valid-custom-element-name).

| Tên minh họa | Kết luận trong bài |
| --- | --- |
| `study-tally` | Phù hợp với quy ước đã chọn |
| `studytally` | Thiếu dấu gạch nối |
| `Study-tally` | Có chữ hoa ASCII |
| `font-face` | Thuộc danh sách dành riêng |

### Registry lưu định nghĩa, không lưu số đếm

Trong toàn bộ ví dụ, `customElements` là `window.customElements` của chính tài liệu đang mở. Lời gọi `define("study-tally", StudyTally)` đăng ký cặp tên–constructor vào registry đó. Nó không trả về một phần tử; giá trị trả về là `undefined`. [MDN: define()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/define)

Muốn hỏi tên đã có định nghĩa chưa:

```js
const Tally = customElements.get("study-tally");

if (Tally === undefined) {
  console.log("Chưa đăng ký tên study-tally trong registry này.");
} else {
  console.log("Đã có constructor:", Tally);
}
```

`get()` trả constructor hoặc `undefined`, không phải danh sách instance. Muốn lấy một instance, vẫn dùng API DOM như `document.querySelector("study-tally")`. [MDN: get()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/get)

Bài không triển khai scoped registry. Khi tích hợp nhiều tài liệu, iframe hoặc registry có phạm vi, không suy rộng câu “đã đăng ký ở đây” thành “mọi nơi đều đã đăng ký”.

### Va chạm phải có thông báo, không bị che đi

Đăng ký trùng tên hoặc dùng lại cùng constructor cho tên khác trong cùng registry có thể gây `NotSupportedError`. Tên không hợp lệ gây `SyntaxError`; đối số không phải constructor gây `TypeError`. Bảng này chỉ nêu các nhóm lỗi hay gặp, không liệt kê mọi trường hợp. [MDN: define()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/define)

Đừng bao toàn bộ đăng ký trong `catch {}` rỗng. Cũng đừng mặc định rằng `if (!customElements.get(name))` đủ chứng minh hai phiên bản thư viện có cùng API. Trong demo, ta dừng phần khởi tạo của trang khi tên đã tồn tại và hiện thông báo rõ ràng. Khi sửa class trong lúc học, cách đơn giản là tải lại trang thử sạch, không cố thay định nghĩa cũ tại chỗ.

### Luồng đăng ký và phục vụ trong demo

Sơ đồ sau mô tả chính sách của trang thử, không phải bản chép toàn bộ thuật toán reactions của trình duyệt. Hai đường tạo gặp nhau ở cùng định nghĩa; đường tái kết nối không tạo lại số đếm.

```mermaid
flowchart TD
  A["Trang đã có markup study-tally"] --> B{"API đăng ký có sẵn?"}
  B -->|"Không"| C["Giữ fallback và khóa bộ điều khiển"]
  B -->|"Có"| D{"Tên đã có định nghĩa?"}
  D -->|"Có"| E["Thông báo xung đột và dừng bootstrap"]
  D -->|"Chưa"| F["Gọi define với class phù hợp"]
  F -->|"Lỗi đăng ký"| E
  F -->|"Thành công"| G["Nâng cấp instance đang ở tài liệu"]
  F -->|"Thành công"| H["Tạo instance thứ hai bằng createElement"]
  H --> I["Đặt label rồi kết nối vào trang"]
  G --> J["Bảo đảm view, gắn handler, render"]
  I --> J
  J --> K{"Thao tác tiếp theo?"}
  K -->|"Tăng hợp lệ"| L["Đổi số, render và phát sự kiện tăng"]
  L --> K
  K -->|"Tách khỏi tài liệu"| M["Gỡ handler, giữ instance và số đếm"]
  M -->|"Gắn lại cùng node"| J
```

Đăng ký thành công chưa phải bằng chứng mọi node đều nâng cấp thành công: lỗi trong constructor hoặc callback cần được xem ở node cụ thể và console. Hàm tích hợp ở phần sau kiểm tra riêng node, còn ma trận kiểm thử phân biệt kết quả dự kiến với quan sát thực tế.

## Viết constructor nhỏ, để kết nối làm phần việc của kết nối

Constructor của custom element phải bắt đầu bằng `super()`. Không dựa vào thuộc tính hoặc các node con của host tại đây; không thêm thuộc tính hay light-DOM children cho host trong constructor. Hãy dùng nó để tạo trạng thái nội bộ, tham chiếu handler và, khi thiết kế cần, shadow root. [MDN: Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements)

Đối với bộ đếm của ta:

| Việc | Nơi thực hiện | Lý do của thiết kế |
| --- | --- | --- |
| Đặt số đếm bằng 0 | Constructor | Mỗi instance có trạng thái riêng |
| Tạo hàm xử lý tăng | Constructor | Giữ cùng một tham chiếu để gỡ listener |
| Tạo nội dung hiển thị lần đầu | `connectedCallback` qua `_ensureView()` | Không sửa light DOM của host trong constructor |
| Gắn listener vào nút | `connectedCallback` | Bắt đầu phục vụ khi được kết nối |
| Gỡ listener | `disconnectedCallback` | Kết thúc lượt kết nối hiện tại |
| Đọc `label`, `disabled` và render | Sau khởi tạo view hoặc khi thuộc tính đổi | Giao diện lấy cấu hình hiện tại, không lấy bản chụp cũ |
| Đăng ký tên | Mã bootstrap ngoài class | Một định nghĩa phục vụ nhiều instance |

Callback kết nối không phải “constructor thứ hai chỉ chạy một lần”. Với thao tác tháo/gắn thông thường, nó có thể chạy lại; callback thuộc tính cũng có thể được gọi khi nâng cấp phần tử đã có thuộc tính. Chuyển trạng thái giữ nguyên kết nối bằng cơ chế di chuyển chuyên biệt là chủ đề khác. [HTML Standard: constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance)

Trong demo, cờ `_view` chỉ bảo vệ **tạo view một lần**, không ngăn toàn bộ callback kết nối. Nếu viết `if (this._view) return;` ngay đầu `connectedCallback`, lần gắn lại có thể không gắn lại listener đã được gỡ.

## Hợp đồng của study-tally trước khi viết mã

Đây là lựa chọn cho bài thực hành, không phải hành vi mặc định của mọi custom element.

### Đầu vào và đầu ra

| Giao diện công khai | Quy ước |
| --- | --- |
| Thuộc tính HTML `label` | Chuỗi sau khi trim; thiếu hoặc rỗng dùng “Phiên học” |
| Thuộc tính HTML `disabled` | Có mặt nghĩa là khóa nút tăng; chuỗi `"false"` vẫn là có mặt |
| Property `disabled` | Getter boolean; setter dùng chuyển đổi boolean và phản chiếu sự có mặt của thuộc tính |
| Property `count` | Chỉ đọc trong API đã công bố; số nguyên từ 0 đến 99 |
| Method `reset()` | Đặt số đếm về 0, không đổi nhãn hoặc trạng thái khóa |
| Sự kiện `study-tally-change` | Phát sau lần tăng thành công; `detail` chứa `label` và `count`; nổi bọt |
| Nội dung con của host | Fallback trước khởi tạo; bị thay thế đúng một lần bởi view do phần tử sở hữu |

Ta kiểm tra sự có mặt bằng `hasAttribute()`, không kiểm tra `Boolean(getAttribute(...))`: giá trị của thuộc tính rỗng và sự có mặt của nó là hai câu hỏi khác nhau. [MDN: hasAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasAttribute)

Giới hạn 99 được chọn để thao tác thử có điểm dừng. Đây không phải giới hạn của nền tảng. Đạt 99 thì nút tăng bị disabled; nút đặt lại của trang vẫn còn dùng được.

### Hai nguồn thay đổi, hai thông báo khác nhau

- Người học bấm tăng trong thành phần: số đếm đổi, thành phần phát `study-tally-change`.
- Trang gọi `reset()`: số đếm đổi nhưng không phát sự kiện tăng. Trang hiện kết quả của chính thao tác đặt lại.

Nhờ vậy người tích hợp không nhầm “một lần tăng” với “mọi thay đổi có thể xảy ra”. Nếu sản phẩm cần sự kiện cho mọi thay đổi, hãy đặt tên và hợp đồng khác, rồi sửa cả bên phát lẫn bên nghe.

Dữ liệu sự kiện là một object mới chỉ chứa chuỗi và số, không đưa các node nội bộ ra ngoài. Cơ chế `detail` thuộc về `CustomEvent`; tên, nội dung và thời điểm phát trong ví dụ là quyết định của ta. [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent)

## Ví dụ hoàn chỉnh: một thẻ có trước định nghĩa, một thẻ tạo sau

Lưu **toàn bộ** khối dưới thành `study-tally.html` rồi mở bằng một trình duyệt hỗ trợ các API dùng trong bài. Không cần cài gói hay chạy máy chủ. Mã nằm cuối `body`, sau markup mẫu, để việc phân tích cú pháp nội dung mẫu đã hoàn tất trước khi đăng ký.

Demo chỉ dành cho cùng một tài liệu. Không có chức năng gửi, đồng bộ, chấm điểm hay xác nhận số phiên học thật.

**Kịch bản đầu-cuối:** Đầu vào là hai nhãn “Luyện DOM” và “Luyện sự kiện”, mỗi số đếm bắt đầu bằng 0; giới hạn được chọn là 99. Đầu ra là một tệp HTML đầy đủ có hai nhóm thao tác độc lập, thông báo cấu hình và ba nút điều khiển instance thứ nhất. Người học tăng, khóa, đặt lại, tách và gắn lại để đối chiếu các bất biến; nhánh thiếu API hoặc xung đột tên phải dừng rõ thay vì báo thành công giả.

Các phân tích sau mã giải thích riêng ba quyết định thiết kế: giữ node button ổn định, giữ tham chiếu handler và kiểm tra kết nối. Phần giới hạn nêu các trường hợp biên để không suy rộng demo thành một thư viện tổng quát.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Đăng ký autonomous custom element</title>
  <style>
    body {
      max-width: 48rem;
      margin: 2rem auto;
      padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif;
      color: #182230;
      background: #fff;
    }
    study-tally {
      display: block;
      margin-block: 1rem;
    }
    fieldset {
      border: 1px solid #667085;
      border-radius: .4rem;
      padding: 1rem;
      min-width: 0;
    }
    legend { font-weight: 700; }
    button {
      margin: .25rem;
      padding: .5rem .75rem;
      font: inherit;
    }
    button:focus-visible {
      outline: 3px solid #174ea6;
      outline-offset: 3px;
    }
    button:disabled { opacity: .65; }
    #registry-status { padding: .5rem; background: #eef4ff; }
  </style>
</head>
<body>
  <h1>Hai bộ đếm, một định nghĩa</h1>
  <p>
    Tăng từng bộ đếm rồi thử tháo và gắn lại bộ thứ nhất.
    Số đếm chỉ nằm trong bộ nhớ của trang này.
  </p>

  <p id="registry-status">Chưa chạy phần đăng ký.</p>

  <section aria-label="Các bộ đếm minh họa">
    <div id="first-mount">
      <study-tally id="first-tally" label="Luyện DOM">
        <p>Bộ đếm Luyện DOM chưa khởi tạo; hiện chưa thể ghi nhận phiên.</p>
      </study-tally>
    </div>
    <div id="second-mount"></div>
  </section>

  <fieldset id="demo-controls" disabled>
    <legend>Điều khiển bộ đếm thứ nhất</legend>
    <button id="reset-first" type="button">Đặt bộ thứ nhất về 0</button>
    <button id="toggle-disabled" type="button">Khóa nút tăng bộ thứ nhất</button>
    <button id="toggle-mounted" type="button">Tách bộ thứ nhất khỏi trang</button>
  </fieldset>

  <p id="page-status" role="status"></p>
  <noscript>
    <p>Cần JavaScript để chạy bài minh họa; nội dung này không ghi nhận dữ liệu.</p>
  </noscript>

  <script>
    (() => {
      const registryStatus = document.getElementById("registry-status");
      const controls = document.getElementById("demo-controls");

      if (!window.customElements ||
          typeof window.customElements.define !== "function") {
        registryStatus.textContent =
          "Môi trường này chưa có API đăng ký cần dùng. Các nút thử vẫn bị khóa.";
        return;
      }

      class StudyTally extends HTMLElement {
        static observedAttributes = ["label", "disabled"];

        constructor() {
          super();
          this._count = 0;
          this._view = null;

          this._onAdd = () => {
            if (!this.isConnected || this.disabled || this._count >= 99) {
              return;
            }

            this._count += 1;
            this._render();

            this.dispatchEvent(new CustomEvent("study-tally-change", {
              bubbles: true,
              detail: {
                label: this.label,
                count: this._count
              }
            }));
          };
        }

        get count() {
          return this._count;
        }

        get label() {
          return (this.getAttribute("label") ?? "").trim() || "Phiên học";
        }

        get disabled() {
          return this.hasAttribute("disabled");
        }

        set disabled(value) {
          this.toggleAttribute("disabled", Boolean(value));
        }

        reset() {
          this._count = 0;
          this._render();
        }

        connectedCallback() {
          if (!this.isConnected) return;

          this._ensureView();
          this._view.button.addEventListener("click", this._onAdd);
          this._render();
        }

        disconnectedCallback() {
          this._view?.button.removeEventListener("click", this._onAdd);
        }

        attributeChangedCallback(name, oldValue, newValue) {
          if (oldValue === newValue) return;
          this._render();
        }

        _ensureView() {
          if (this._view) return;

          const doc = this.ownerDocument;
          const box = doc.createElement("fieldset");
          const legend = doc.createElement("legend");
          const status = doc.createElement("p");
          const button = doc.createElement("button");

          status.setAttribute("role", "status");
          button.type = "button";
          button.textContent = "Thêm một phiên học";

          box.append(legend, status, button);
          this._view = { box, legend, status, button };

          // Hợp đồng: light DOM của host thuộc quyền sở hữu của thành phần.
          // Fallback ban đầu chỉ được thay thế ở lần tạo view đầu tiên.
          this.replaceChildren(box);
        }

        _render() {
          if (!this._view) return;

          const { legend, status, button } = this._view;
          if (legend.textContent !== this.label) {
            legend.textContent = this.label;
          }

          const message =
            this.label + ": " + this._count + " phiên đã hoàn thành.";
          if (status.textContent !== message) {
            status.textContent = message;
          }

          button.disabled = this.disabled || this._count >= 99;
        }
      }

      const tagName = "study-tally";

      if (customElements.get(tagName) !== undefined) {
        registryStatus.textContent =
          "Tên study-tally đã có định nghĩa. Hãy thử trong trang sạch, không nạp hai bản.";
        return;
      }

      try {
        customElements.define(tagName, StudyTally);
      } catch (error) {
        registryStatus.textContent =
          "Đăng ký không thành công (" + error.name + "). Xem console để tìm nguyên nhân.";
        console.error(error);
        return;
      }

      const first = document.getElementById("first-tally");
      const firstMount = document.getElementById("first-mount");
      const secondMount = document.getElementById("second-mount");
      const resetButton = document.getElementById("reset-first");
      const disabledButton = document.getElementById("toggle-disabled");
      const mountedButton = document.getElementById("toggle-mounted");
      const pageStatus = document.getElementById("page-status");

      // Tạo instance sau define; đặt cấu hình trước khi kết nối.
      const second = document.createElement(tagName);
      second.setAttribute("label", "Luyện sự kiện");
      secondMount.append(second);

      // Chỉ ghi nhật ký kỹ thuật ở console, không tạo thêm live region.
      document.addEventListener("study-tally-change", (event) => {
        console.log("Một lần tăng đã được phát:", event.detail);
      });

      resetButton.addEventListener("click", () => {
        first.reset();
        pageStatus.textContent =
          "Đã đặt bộ Luyện DOM về 0; không đổi trạng thái khóa hay vị trí gắn.";
      });

      disabledButton.addEventListener("click", () => {
        first.disabled = !first.disabled;
        disabledButton.textContent = first.disabled
          ? "Mở khóa nút tăng bộ thứ nhất"
          : "Khóa nút tăng bộ thứ nhất";
        pageStatus.textContent = first.disabled
          ? "Đã khóa nút tăng của bộ thứ nhất."
          : "Đã mở khóa nút tăng của bộ thứ nhất.";
      });

      mountedButton.addEventListener("click", () => {
        if (first.isConnected) {
          first.remove();
          mountedButton.textContent = "Gắn bộ thứ nhất trở lại";
          pageStatus.textContent =
            "Đã tách bộ thứ nhất. Trang vẫn giữ tham chiếu đến cùng instance.";
        } else {
          firstMount.append(first);
          mountedButton.textContent = "Tách bộ thứ nhất khỏi trang";
          pageStatus.textContent =
            "Đã gắn lại cùng instance; số đếm được giữ nguyên.";
        }
      });

      controls.disabled = false;
      registryStatus.textContent =
        customElements.get(tagName) === StudyTally
          ? "Đã đăng ký study-tally. Hai bộ đếm dùng chung class, không dùng chung số đếm."
          : "Cần kiểm tra lại định nghĩa đang được dùng.";
    })();
  </script>
</body>
</html>
```

### Bốn quan sát đầu tiên

1. Markup của bộ Luyện DOM xuất hiện **trước** lời gọi `define`. Khi định nghĩa được đăng ký trong demo, phần tử được nâng cấp và tạo giao diện.
2. Bộ Luyện sự kiện được tạo **sau** đăng ký bằng `createElement`, rồi mới gắn vào `second-mount`.
3. Tăng bộ thứ nhất không thay số của bộ thứ hai: `_count` là trạng thái của từng instance, không phải property static của class.
4. Tách rồi gắn lại bộ thứ nhất không tạo một instance mới. Ta vẫn giữ biến `first` trỏ tới cùng object, nên số đếm còn nguyên.

Điểm thứ tư không phải cam kết lưu bền. Tải lại trang sẽ tạo một tài liệu và các instance khác. Thay phần tử cũ bằng một node mới cũng không tự chuyển số đếm.

### Vì sao không dựng lại cả view mỗi lần tăng?

Nếu mỗi lần render đều `replaceChildren` và tạo button khác, node mà người dùng đang thao tác sẽ biến mất. Demo chỉ thay fallback một lần; sau đó giữ nguyên button, cập nhật chuỗi trạng thái và `disabled`.

Ta cũng không đưa dữ liệu `label` vào một chuỗi HTML. Dù nhãn là “Luyện DOM” hay một chuỗi có dấu ngoặc, nó chỉ được gán vào `textContent` và hiển thị như văn bản. Đây là lựa chọn xử lý dữ liệu của ví dụ, không phải chức năng tự động của custom elements.

### Vì sao tạo handler một lần và gỡ đúng tham chiếu?

Mỗi lần tạo một arrow function mới là tạo một object hàm khác. Muốn gỡ listener đã gắn, phải giữ tham chiếu phù hợp; nhìn giống nội dung mã không làm hai hàm trở thành một. [MDN: addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener)

Trong demo, `_onAdd` thuộc từng instance, được tạo một lần. Mỗi lượt kết nối gắn nó vào cùng button; mỗi lượt ngắt kết nối gỡ nó. Bài kiểm tra quan trọng là tháo/gắn nhiều lần rồi bấm **một** lần: số phải tăng đúng một.

### Vì sao callback kiểm tra isConnected?

`isConnected` cho biết node đang kết nối trực tiếp hoặc gián tiếp với một `Document`, không cho biết node đang nhìn thấy trên màn hình. [MDN: isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected)

Điều kiện trong `connectedCallback` giúp tránh bắt đầu lượt phục vụ nếu callback được xử lý khi node không còn kết nối. Điều kiện trong handler là phòng vệ cho hợp đồng ứng dụng: handler chỉ tăng khi instance đang gắn, không khóa và chưa đạt giới hạn. Nó không thay thế việc gỡ listener.

### Những giới hạn cố ý giữ lại

- Demo không hỗ trợ trang ngoài thay hoặc xóa các node nội bộ sau khởi tạo. Nếu cần nội dung do tác giả cung cấp, hãy thiết kế hợp đồng khác thay vì tùy tiện ghi đè.
- Không xử lý chuyển instance sang tài liệu khác; không dùng ví dụ làm mẫu đầy đủ cho iframe.
- `disabled` của host là API do ta triển khai. Nó không tự biến host thành form control, không tự tạo giá trị gửi form và không phải quyền truy cập.
- Không tự chuyển focus khi tăng, khóa hoặc gắn lại. Khi thử bàn phím, người dùng điều khiển các thao tác tháo/gắn qua nút nằm ngoài phần bị tách.
- `role="status"` thể hiện ý định thông báo thay đổi, không chứng minh mọi tổ hợp trình duyệt/trình đọc màn hình sẽ đọc giống nhau. Cần thử riêng.
- Không có fetch, timer, observer hay tài nguyên nền. Nếu bổ sung chúng, phải bổ sung quy tắc bắt đầu, hủy và ngăn kết quả cũ cập nhật lượt mới.

## Định nghĩa muộn, nâng cấp và chờ đúng điều kiện

### Có thẻ chưa có nghĩa là đã có API

Khi HTML có một tên custom element nhưng định nghĩa chưa sẵn sàng, đừng gọi method riêng ngay. Định nghĩa có thể tới sau, và một subtree rời tài liệu cũng cần được xem xét riêng. `upgrade(root)` cho phép yêu cầu nâng cấp subtree đó trước khi kết nối. [MDN: upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade)

Hãy phân biệt ba câu hỏi:

| Câu hỏi | Cách đặt vấn đề |
| --- | --- |
| Tên đã được định nghĩa chưa? | Hỏi registry bằng `get` hoặc `whenDefined` |
| Node này đã là một instance hoạt động của định nghĩa chưa? | Kiểm tra node cụ thể và lỗi khởi tạo |
| Thành phần đã kết nối, hoàn thành công việc bất đồng bộ riêng chưa? | Kiểm tra kết nối và hợp đồng sẵn sàng của thành phần |

`whenDefined(name)` trả Promise hoàn thành với constructor khi tên được định nghĩa; tên không hợp lệ làm Promise bị từ chối. Nó không phải thao tác tải script và không phải tín hiệu hoàn tất mọi công việc của mọi instance. Nếu không ai đăng ký tên hợp lệ đó, việc chờ có thể không kết thúc. [MDN: whenDefined()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined)

### Một hàm tích hợp cho node cụ thể

Đoạn sau chạy trong tài liệu đã nạp định nghĩa của demo; nó không thay cho bộ khởi tạo ở trên. Phần kiểm tra thất bại đưa lỗi về caller, không coi việc chờ tên là bằng chứng mọi node đều khởi tạo thành công.

```js
async function resetKnownTally(node) {
  if (!(node instanceof HTMLElement) || node.localName !== "study-tally") {
    throw new TypeError("Cần một study-tally của cùng tài liệu thử.");
  }

  const Tally = await customElements.whenDefined("study-tally");
  customElements.upgrade(node);

  if (!(node instanceof Tally) || !node.matches(":defined")) {
    throw new Error("Node này chưa nâng cấp thành công.");
  }

  node.reset();
  return node.count;
}

const tally = document.getElementById("first-tally");
resetKnownTally(tally).then(
  (count) => console.log("Số sau đặt lại:", count),
  (error) => console.error("Không đặt lại được:", error)
);
```

`reset()` của thiết kế này không yêu cầu view đã có: nếu instance chưa kết nối, nó đặt trạng thái và `_render` tạm chưa làm gì. Lần kết nối sau sẽ hiển thị trạng thái hiện tại. Đây là một lý do nên tách trạng thái khỏi thao tác dựng DOM.

Không gán property tùy biến trước khi định nghĩa nếu chưa có quy ước xử lý riêng. Một property riêng được tạo sớm trên object có thể che accessor sau nâng cấp. Với demo, dùng `setAttribute("disabled", "")` trước định nghĩa hoặc chờ định nghĩa/nâng cấp rồi mới dùng `node.disabled = true`. Không gán `count`: API đã công bố đây là property chỉ đọc.

### Tạo instance sau khi đăng ký

Trong demo, `document.createElement("study-tally")` biểu thị rõ loại phần tử cần tạo, sau đó cấu hình thuộc tính rồi append. `createElement` chỉ tạo node; việc kết nối xảy ra ở thao tác chèn. [MDN: createElement()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createElement)

Một cách khác trong cùng môi trường là lấy constructor đã đăng ký rồi dùng `new`:

```js
const Tally = customElements.get("study-tally");

if (Tally === undefined) {
  throw new Error("Cần đăng ký study-tally trước.");
}

const extra = new Tally();
extra.setAttribute("label", "Ôn tập");
document.getElementById("second-mount").append(extra);
```

Đoạn này cố ý chạy **sau** đăng ký. Đừng coi `new` là cách bỏ qua registry hoặc bỏ qua các yêu cầu dành cho constructor phần tử.

## Kiểm thử theo từng lớp bằng chứng

Các bước sau là **kế hoạch kiểm thử và kết quả mong đợi**, không phải tuyên bố đã chạy trên mọi trình duyệt hay công nghệ hỗ trợ.

### Kiểm tra registry và hai đường tạo

Mở trang thử sạch, mở console rồi thực hiện:

```js
const first = document.getElementById("first-tally");
const Tally = customElements.get("study-tally");

console.assert(typeof Tally === "function", "Phải tìm thấy constructor");
console.assert(first instanceof Tally, "Bộ thứ nhất phải dùng đúng class");
console.assert(first.matches(":defined"), "Node phải định nghĩa thành công");
console.assert(first.count === 0, "Kiểm tra ngay sau khi tải trang sạch");

const extra = document.createElement("study-tally");
extra.setAttribute("label", "Bộ kiểm tra");
console.assert(!extra.isConnected, "Tạo chưa đồng nghĩa với kết nối");
document.getElementById("second-mount").append(extra);
console.assert(extra.count === 0, "Instance mới có số đếm riêng");
```

Nếu dòng về `instanceof` không đạt, đừng bỏ assertion đi. Kiểm tra console xem constructor có lỗi, trang có nạp một phiên bản khác hoặc node có thuộc tài liệu/registry khác không. Bài này không có cơ chế làm cho một instance khởi tạo lỗi trở thành “đã chạy” chỉ bằng việc gọi lại `define`.

### Ma trận hành vi của demo

| Ca | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Hai instance | Tăng Luyện DOM một lần | Luyện DOM = 1, Luyện sự kiện = 0 |
| Tái kết nối | Tách/gắn bộ thứ nhất ba lần rồi tăng một lần | Chỉ tăng thêm 1; không thêm button |
| Cấu hình động | Đổi `label` bằng `setAttribute` | Legend và thông báo số đếm dùng nhãn mới |
| Nhãn rỗng | Đặt `label` thành chuỗi toàn khoảng trắng | Hiện nhãn mặc định “Phiên học” |
| Boolean HTML | Đặt `disabled="false"` | Vẫn khóa tăng vì thuộc tính đang có mặt |
| Boolean property | Gán `disabled = false` sau nâng cấp | Bỏ thuộc tính; mở nút nếu chưa đạt 99 |
| Đặt lại khi khóa | Khóa rồi dùng nút đặt lại ngoài thành phần | Số về 0, vẫn khóa |
| Đặt lại khi tách | Tách rồi đặt lại, sau đó gắn lại | Gắn lại thấy 0 |
| Điểm dừng | Tăng đến 99 | Không tăng quá 99; vẫn có đường đặt lại |
| Không JavaScript | Tải trang khi tắt JavaScript | Có fallback, không giả vờ đã ghi phiên |
| Đăng ký trùng | Chạy bản khởi tạo trong tài liệu đã có cùng tên | Có thông báo dừng, không âm thầm dùng API khác |
| Tải lại trang | Tăng rồi reload | Số trở lại 0 theo phạm vi lưu trữ của demo |

### Bàn phím và công nghệ hỗ trợ

Dùng Tab/Shift+Tab để đi qua các button; kích hoạt bằng phím mà button HTML của trình duyệt hỗ trợ. Kiểm tra viền focus còn nhìn thấy và bấm tăng không thay button đang thao tác. Tách/gắn qua nút điều khiển bên ngoài, rồi kiểm tra đường đi tiếp.

Với trình đọc màn hình, ghi rõ trình duyệt, phiên bản, hệ điều hành và công cụ. Quan sát tên nhóm, tên nút, số đếm và thông báo thay đổi. Đừng suy từ `role` tồn tại trong DOM thành “đã đọc đúng”. Nếu thông báo ban đầu gây ồn hoặc cập nhật không rõ ngữ cảnh trong tổ hợp thử, lưu lại bước tái hiện và điều chỉnh chính sách thông báo trước khi kết luận.

Kiểm tra cú pháp JavaScript chỉ chứng minh mã phân tích được. Test với DOM giả có thể kiểm tra số đếm, việc gắn/gỡ tham chiếu handler và chuỗi render; nó không chứng minh parser nâng cấp đúng thời điểm, native focus, sự kiện bàn phím thật hay thông báo của công nghệ hỗ trợ. Bản thử này cũng không phải một chứng nhận tuân thủ khả năng tiếp cận.

## Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng sửa trong phạm vi bài |
| --- | --- | --- |
| Có thẻ nhưng method riêng không tồn tại | Chưa đăng ký, nạp mã lỗi hoặc node chưa nâng cấp | Kiểm tra registry, console và node cụ thể |
| `define` không trả phần tử | Nhầm định nghĩa với instance | Tạo/lấy instance bằng DOM hoặc constructor đã đăng ký |
| Tên có gạch nối vẫn bị từ chối | Chữ hoa, tên dành riêng hoặc tên không hợp lệ khác | Chọn tên theo quy ước và kiểm tra chuẩn |
| Lỗi khi tạo bằng `createElement` nhưng đường khác có vẻ chạy | Constructor dựa vào thuộc tính/con hoặc sửa host quá sớm | Đưa phần việc đó ra khỏi constructor |
| Một lần bấm tăng nhiều lần | Tạo thêm handler ở mỗi kết nối | Giữ tham chiếu ổn định và gỡ đúng listener |
| Gắn lại thấy nút không phản ứng | Cờ “đã khởi tạo” bỏ qua cả việc đăng ký listener | Tách bảo vệ tạo view khỏi lượt kết nối |
| Sửa nhãn ngoài mà giao diện không đổi | Thiếu quan sát thuộc tính hoặc render đọc giá trị cũ | Dùng `observedAttributes` và render từ cấu hình hiện tại |
| `disabled="false"` vẫn khóa | Hợp đồng boolean theo sự có mặt | Bỏ thuộc tính hoặc dùng property boolean đúng thời điểm |
| Mất focus sau mỗi lần tăng | Dựng lại node điều khiển | Giữ view ổn định, cập nhật phần cần đổi |
| Hai bộ đếm có cùng số không mong muốn | Đặt trạng thái ở biến chung hoặc static | Đưa số đếm về từng instance |
| Tên đã tồn tại nhưng app vẫn chạy sai | Guard đăng ký che xung đột phiên bản | Xác nhận hợp đồng hoặc dừng rõ, không bỏ qua lỗi |
| Tắt JavaScript vẫn thấy nội dung như đã ghi nhận | Fallback gây hiểu nhầm | Nói rõ chức năng chưa khởi tạo và chưa ghi dữ liệu |

## Bài thực hành

Dùng bản sao trang ngoại tuyến với dữ liệu hư cấu. Mỗi bài bắt đầu từ trang demo sạch trừ khi đề nêu một thay đổi cần giữ; không cần mạng hay thư viện. Tự giải trước rồi mở đáp án.

### Bài 1. Một định nghĩa, ba instance

**Đầu vào:** Hai bộ đếm của demo đang ở 0; thêm bộ thứ ba có nhãn “Ôn sự kiện”. Tăng ba bộ lần lượt 1, 2, 3 lần.

**Đầu ra cần có:** Ba số độc lập là 1, 2, 3; bộ thứ ba có nút tăng riêng. Registry vẫn chỉ cần một lời gọi đăng ký tên `study-tally`, không sao chép class.

### Bài 2. Kiểm tra vòng đời mà không đổi instance

**Đầu vào:** Bộ thứ nhất có số 2 và không khóa. Tách nó, gọi đặt lại khi còn tách rồi gắn lại. Sau đó tách/gắn năm lần và tăng một lần.

**Đầu ra cần có:** Sau đặt lại và gắn lại là 0; sau lần tăng cuối là 1. Tham chiếu instance và node button không đổi; chỉ có một button tăng trong host.

### Bài 3. Bổ sung cấu hình nhãn mặc định riêng

**Đầu vào:** Bản sao class có getter `label` như demo; cần mặc định “Phiên ôn tập”. Thử ba cấu hình: không có thuộc tính, `label="   "` và `label="Luyện DOM"`.

**Đầu ra cần có:** Hai cấu hình đầu dùng mặc định mới; nhãn không rỗng giữ nguyên. Chỉ có một nơi quyết định giá trị mặc định; legend và thông báo phải nhất quán.

### Bài 4. Chứng minh hợp đồng sự kiện

**Đầu vào:** Bộ thứ nhất đang kết nối, mở khóa và có số 0. Listener bên ngoài chỉ lưu sự kiện của bộ này vào một mảng trong bộ nhớ. Tăng một lần, đổi nhãn thành “Ôn DOM”, gọi `reset()` rồi tăng tiếp.

**Đầu ra cần có:** Đúng hai bản ghi `study-tally-change`: `Luyện DOM/1`, rồi `Ôn DOM/1`. Đổi nhãn và đặt lại không tự tạo bản ghi tăng; dọn listener sau thử nghiệm.

### Bài 5. Viết báo cáo kiểm thử có giới hạn rõ

**Đầu vào:** Trang demo nguyên bản và các ca tái kết nối, boolean, đặt lại khi tách trong ma trận. Chọn một trình duyệt có sẵn; thử bàn phím riêng, công nghệ hỗ trợ riêng nếu có.

**Đầu ra cần có:** Bảng gồm ca, bước thử, kết quả mong đợi, kết quả thực tế, loại bằng chứng và môi trường/phiên bản. Phần chưa chạy ghi “chưa kiểm thử”; ít nhất một dòng ghi rõ giới hạn không thể kết luận bằng mock.

<details>
<summary>Đáp án gợi ý Bài thực hành</summary>

**Bài 1.** Sau khi trang đã đăng ký thành công, tạo thêm instance và cấu hình nhãn; không định nghĩa lại tên:

```js
const thirdTally = document.createElement("study-tally");
thirdTally.setAttribute("label", "Ôn sự kiện");
document.getElementById("second-mount").append(thirdTally);
```

Dùng nút của từng nhóm tăng lần lượt 1, 2, 3. Đọc `count` ở ba host để đối chiếu 1/2/3; chúng dùng chung class nhưng mỗi constructor tạo `_count` riêng. Việc bộ thứ ba cùng mount với bộ thứ hai không làm chúng dùng chung số đếm.

**Bài 2.** Giữ `const saved = document.getElementById("first-tally")` và `const savedButton = saved.querySelector("button")` trước khi tách. Dùng nút tách của trang, nút đặt lại rồi nút gắn lại; `saved.count` phải là 0. Lặp tách/gắn năm lần qua cùng bộ điều khiển, bấm tăng một lần rồi kiểm tra `saved.count === 1`, `document.getElementById("first-tally") === saved`, `saved.querySelector("button") === savedButton` và `saved.querySelectorAll("button").length === 1`. Trang giữ cùng node; `_ensureView()` không dựng lại view; callback kết nối vẫn phải gắn lại listener đã gỡ. Không thay phần tử bằng `createElement` trong thao tác gắn lại.

**Bài 3.** Chỉ thay chuỗi dự phòng trong getter thành `return (this.getAttribute("label") ?? "").trim() || "Phiên ôn tập";`. Thiếu thuộc tính và chuỗi toàn khoảng trắng đều cho chuỗi rỗng sau chuẩn hóa nên dùng mặc định; “Luyện DOM” vẫn có nội dung nên giữ nguyên. `_render()` cùng `detail.label` đọc getter đó, tránh một mặc định riêng ở mỗi callback. Tải lại bản thử để class mới được đăng ký trong tài liệu mới, không gọi `define` lần hai để thay class cũ.

**Bài 4.** Chạy đoạn chuẩn bị sau khi demo đã khởi tạo và trước chuỗi thao tác; hai nút tăng được kích hoạt thủ công theo đề:

```js
const eventTally = document.getElementById("first-tally");
const records = [];
const recordIncrease = (event) => {
  if (event.target !== eventTally) return;
  records.push({
    label: event.detail.label,
    count: event.detail.count
  });
};
document.addEventListener("study-tally-change", recordIncrease);
```

Sau lần tăng đầu, gọi `eventTally.setAttribute("label", "Ôn DOM")`, rồi `eventTally.reset()` và tăng lần hai bằng nút. `records` phải có đúng `[{label: "Luyện DOM", count: 1}, {label: "Ôn DOM", count: 1}]`. Dọn bằng `document.removeEventListener("study-tally-change", recordIncrease)`. Chỉ `_onAdd` phát sự kiện; đổi thuộc tính và `reset` chỉ render. Nếu sản phẩm cần thông báo mọi thay đổi, phải định nghĩa hợp đồng khác thay vì sửa phép thử để che sự khác biệt.

**Bài 5.** Báo cáo đạt phải để người khác tái hiện được, chẳng hạn:

| Ca | Bước và mong đợi | Thực tế cần ghi | Bằng chứng/môi trường |
| --- | --- | --- | --- |
| Tái kết nối | Tách/gắn 3 lần, tăng 1; chỉ tăng 1 và giữ button | Giá trị trước/sau cùng kết quả so node | Ghi trực tiếp quan sát trong trình duyệt và phiên bản đã dùng |
| Boolean | Đặt `disabled="false"`; nút vẫn khóa | Thuộc tính, `button.disabled`, thao tác thực tế | Tách quan sát DOM khỏi kiểm tra bàn phím |
| Đặt lại khi tách | Tách, reset, gắn; số 0 | Số thực tế và trạng thái khóa còn giữ | Ghi môi trường cùng bước ban đầu |
| Thông báo AT | Tăng bằng bàn phím; cần câu thông báo có ngữ cảnh | Ghi câu nghe được, hoặc “chưa kiểm thử” | OS, trình duyệt và AT/phiên bản; mock không chứng minh câu được đọc |

Các ô “thực tế” không có sẵn đáp án PASS: phải điền từ lượt thử thật. Nếu chỉ chạy kiểm tra logic với mock, ghi rõ điều đó và để parser upgrade, native focus/keyboard, AT ở trạng thái chưa kiểm thử. Người đọc phải phân biệt lỗi logic, giới hạn demo và thiếu bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giá trị trả về từ `define()` không phải cách lấy bộ đếm vừa xuất hiện trên trang?
2. Nếu `get("study-tally")` trả một constructor, đã đủ khẳng định mọi node cùng tên có method hoạt động chưa?
3. Vì sao chuyển việc gắn listener vào trong nhánh “chưa có view” khiến một instance gắn lại bị hỏng?
4. `disabled=""`, `disabled="false"` và property `disabled = false` khác nhau ra sao trong hợp đồng demo?
5. Vì sao `whenDefined()` không thay thế việc tải script hoặc kiểm tra trạng thái sẵn sàng riêng của một thành phần?
6. Có thể kết luận native focus hoặc trình đọc màn hình đúng chỉ vì mock và kiểm tra cú pháp đều đạt không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra</summary>

1. `define()` đăng ký định nghĩa và trả `undefined`. Muốn thao tác một bộ đếm phải lấy node cụ thể bằng DOM hoặc tạo instance sau đăng ký; một định nghĩa có thể phục vụ nhiều node.
2. Chưa đủ. `get` trả định nghĩa của registry; một node cụ thể có thể chưa nâng cấp, thuộc ngữ cảnh khác hoặc đã khởi tạo lỗi. Cần kiểm tra node, console và hợp đồng API như hàm tích hợp trong bài.
3. Khi tách, `disconnectedCallback` đã gỡ listener nhưng `_view` vẫn còn. Nếu lần kết nối sau bỏ qua toàn bộ callback vì view tồn tại, nút không được phục vụ lại. Bảo vệ tạo view một lần phải tách khỏi gắn/gỡ theo kết nối.
4. Hai dạng thuộc tính đều đang có mặt nên getter cho `true`; chuỗi `"false"` không phải phép phủ định sự có mặt. Gán property boolean `false` sau nâng cấp gọi setter để bỏ thuộc tính; nút chỉ mở nếu số còn dưới 99. Gán chuỗi `"false"` cho property lại bị `Boolean()` chuyển thành `true`.
5. Promise đó theo dõi định nghĩa của tên trong registry, không tự nạp mã. Khi định nghĩa xuất hiện cũng chưa nói rằng mọi công việc bất đồng bộ do một instance tự đặt ra đã hoàn tất; cần hợp đồng readiness riêng và đường xử lý lỗi/chờ không kết thúc.
6. Không. Parse chỉ kiểm tra cú pháp; mock kiểm tra các nhánh được mô hình hóa. Phải quan sát native keyboard/focus trong trình duyệt và AT với môi trường cụ thể, không biến sự tồn tại của `role` thành bằng chứng đã đọc đúng.

</details>

## Checklist trước khi xuất bản

- [ ] Tên đăng ký hợp lệ và có quy ước tiền tố, không chỉ dựa vào dấu gạch nối.
- [ ] Tài liệu phân biệt `define`/`get`/`whenDefined` với tạo và lấy instance.
- [ ] Đường xung đột tên hoặc lỗi đăng ký dừng rõ, không che lỗi hay báo đã khởi tạo giả.
- [ ] Constructor gọi `super`, chỉ tạo nền nội bộ, không đọc cấu hình hoặc sửa light DOM của host.
- [ ] Mỗi instance giữ số đếm riêng; thử hai bộ không làm đổi số của nhau.
- [ ] View và node button giữ nguyên khi tăng hoặc tái kết nối; fallback chỉ được thay một lần.
- [ ] Gắn/gỡ cùng tham chiếu handler theo kết nối; thử lặp tách/gắn rồi tăng đúng một lần.
- [ ] Getter/setter boolean và thuộc tính quan sát khớp hợp đồng; kiểm tra cả chuỗi `"false"`.
- [ ] `reset` khi khóa hoặc tách vẫn đặt trạng thái đúng, không phát sự kiện tăng.
- [ ] Nhãn chỉ render dạng văn bản; sự kiện chỉ mang dữ liệu công khai và có thời điểm phát rõ.
- [ ] Có ca thử giới hạn 99, cấu hình rỗng, không JavaScript, định nghĩa muộn và reload.
- [ ] Báo cáo tách parse/mock khỏi thử trình duyệt, bàn phím và AT; phần chưa chạy không được đánh dấu đạt.

## Điểm cần mang theo

`customElements.define` thiết lập một loại phần tử trong registry; từng node trên trang mới là các instance sử dụng loại đó. Một thiết kế dùng được cần thêm hợp đồng thuộc tính/property, vòng đời lặp lại an toàn, quyền sở hữu DOM và cách báo lỗi đăng ký.

Với bộ đếm này, những bất biến quan trọng là: số nằm ở từng instance; constructor không đọc cấu hình host; view chỉ tạo một lần; listener được gắn/gỡ theo kết nối; render không thay node button; boolean được hiểu theo hợp đồng công khai. Đó là những điều có thể kiểm tra được, thay vì chỉ thấy một thẻ có dấu gạch nối rồi coi thành phần đã hoàn tất.

## Tài liệu tham khảo

- [WHATWG HTML: Custom elements](https://html.spec.whatwg.org/multipage/custom-elements.html): định nghĩa chuẩn, tên hợp lệ, yêu cầu constructor và nâng cấp. Dùng để giải quyết các câu hỏi về quy tắc nền tảng.
- [MDN: Using custom elements](https://developer.mozilla.org/en-US/docs/Web/API/Web_components/Using_custom_elements): cách triển khai class, callback và lưu ý vòng đời.
- [MDN: CustomElementRegistry.define()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/define), [get()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/get), [whenDefined()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined), [upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade): đối chiếu riêng đăng ký, tra cứu, chờ định nghĩa và nâng cấp.
- [MDN: Document.createElement()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createElement): tạo node bằng API DOM, khác với chèn node vào tài liệu.
- [MDN: EventTarget.addEventListener()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/addEventListener): danh tính listener và việc giữ tham chiếu để quản lý vòng đời.
- [MDN: Element.hasAttribute()](https://developer.mozilla.org/en-US/docs/Web/API/Element/hasAttribute), [CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent), [Node.isConnected](https://developer.mozilla.org/en-US/docs/Web/API/Node/isConnected): các API DOM mà hợp đồng demo sử dụng.
