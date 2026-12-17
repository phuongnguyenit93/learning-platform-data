# Xử lý thuộc tính được gán trước khi phần tử được định nghĩa

> **Trọng tâm bài học:** Tiếp nhận property được gán trước định nghĩa vào đúng setter, thay vì chỉ kiểm tra giá trị đọc ra có vẻ đúng. **Nguyên tắc cốt lõi:** Chỉ di chuyển tên API thuộc hợp đồng sau khi kiểm tra descriptor và dữ liệu, ở thời điểm setter đã có đủ state để chạy mà không phụ thuộc DOM.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt own data property với accessor kế thừa và giải thích vì sao setter bị che.
- Kiểm tra sự có mặt, loại descriptor và khả năng xóa mà không gọi getter của bên tích hợp.
- Thiết kế whitelist, chuẩn hóa đầu vào và thứ tự replay để không mất dữ liệu có thể kiểm tra trước.
- Chọn constructor hoặc lần kết nối đầu dựa trên điều kiện của setter và hợp đồng readiness.
- Kiểm chứng ba đường cấu hình trước định nghĩa, nâng cấp bản rời và gán sau định nghĩa.
- Tách kiểm tra JavaScript thuần, mô phỏng điều phối và quan sát thật về upgrade, UI hoặc công nghệ hỗ trợ.

## 1. Bài toán: dữ liệu đến sớm hơn mã của component

Một trang học tập có thể hiển thị khung giao diện trước, còn mã Web Component được nạp sau. Trong khoảng chờ đó, trang đã lấy được dữ liệu và thực hiện `card.lessons = ["DOM", "Sự kiện"]`. Nếu thẻ chưa được định nghĩa, phép gán có thể tạo một property riêng trên chính đối tượng phần tử. Khi class xuất hiện, property đó vẫn có thể che setter mà class cung cấp.

Triệu chứng dễ gây nhầm: đọc `card.lessons` thấy đúng mảng, nhưng danh sách không được vẽ; gán lần nữa cũng không chạy setter. Vấn đề không nhất thiết là một request chưa xong hay một callback bị mất. Dữ liệu đang nằm ở một nơi khác với trạng thái mà component dùng để render.

Trong bài này, **property** là thuộc tính JavaScript như `element.lessons`; **attribute** là thuộc tính HTML như `element.getAttribute("data-kind")`. Đề bài tập trung vào property. Không chuyển mảng thành chuỗi trong attribute để né lỗi.

Bạn nên biết class, getter/setter, prototype, `customElements.define()` và các callback kết nối. Ví dụ chính chạy ngoại tuyến, không Fetch, không lưu dữ liệu, không phụ thuộc framework.

## 2. Tại sao setter có mặt nhưng không được gọi?

### 2.1. Hai vị trí khác nhau trên cùng một đường tra cứu

Hãy dùng mô hình JavaScript nhỏ sau. Đây là **mô hình tra cứu property trên đối tượng thường**, không phải cách nâng cấp DOM và không được thay cho `customElements.define()`.

```javascript
const api = {
  get caption() {
    return this.appliedCaption;
  },
  set caption(value) {
    this.appliedCaption = value.trim();
  }
};

const sample = {};
sample.caption = "  DOM  "; // Tạo own data property.
Object.setPrototypeOf(sample, api); // Chỉ phục vụ mô hình này.

sample.caption = "  Sự kiện  "; // Vẫn ghi vào own property.
console.log(sample.caption); // "  Sự kiện  "
console.log(sample.appliedCaption); // undefined
console.log(Object.getOwnPropertyDescriptor(sample, "caption"));
// { value: "  Sự kiện  ", writable: true,
//   enumerable: true, configurable: true }
```

Ở mô hình này, setter nằm trên `api` nhưng `sample` đã có tên `caption` của riêng nó. Phép gán cập nhật giá trị riêng đó thay vì đi đến setter. Đây là hệ quả của cơ chế property trong ECMAScript, không phải cơ chế bắt sự kiện DOM. Khi không còn own property cùng tên, phép gán mới có thể đi đến accessor kế thừa. [ECMAScript: OrdinarySetWithOwnDescriptor](https://tc39.es/ecma262/multipage/ordinary-and-exotic-objects-behaviours.html#sec-ordinarysetwithowndescriptor).

### 2.2. Đổi class không có nghĩa là chuyển dữ liệu vào setter

Với thẻ chưa định nghĩa trong ví dụ chính, các phép gán sớm dùng tên API chưa có accessor tương ứng. Sau khi nâng cấp, ta cần một bước do tác giả component viết để chuyển dữ liệu đó vào hợp đồng setter. Trình duyệt không tự gọi lại mọi phép gán JavaScript đã xảy ra trước đó.

Có thể hình dung trạng thái cần chuyển như sau:

| Trước khi tiếp nhận lại | Sau khi tiếp nhận lại thành công |
| --- | --- |
| `caption` là own data property chứa chuỗi gốc | Không còn own property `caption` |
| Getter/setter trên class bị che | Phép truy cập đi đến API của class |
| Giá trị có thể chưa được chuẩn hóa | Setter đã kiểm tra, chuẩn hóa và lưu |
| Mảng đầu vào có thể còn dùng chung tham chiếu | Component có bản chụp theo hợp đồng |
| Đọc property đúng chưa chứng minh UI đúng | Kiểm tra cả property, trạng thái và nội dung |

Quá trình custom-element upgrade được định nghĩa trong HTML Standard. Phần xử lý giá trị sớm trong bài là một lớp chính sách của component đặt trên quá trình đó. [WHATWG: Upgrades](https://html.spec.whatwg.org/multipage/custom-elements.html#upgrades).

## 3. Hợp đồng phải có trước thủ thuật delete rồi gán lại

Một helper ba dòng không tự trả lời được các câu hỏi tích hợp. Với component `study-plan-lazy` của bài, hợp đồng được chốt như sau:

| Mục | Quyết định của ví dụ |
| --- | --- |
| API được nhận lại | Chỉ `caption` và `lessons` |
| `caption` | Chuỗi nguyên thủy, trim, không rỗng |
| `lessons` | Mảng thường do trang quản lý, tối đa 8 chuỗi không rỗng sau trim |
| Giá trị mặc định | Caption “Kế hoạch học”; danh sách rỗng |
| Nguồn dữ liệu sớm hợp lệ | Own **data** property có thể xóa |
| Own accessor hoặc property không thể xóa | Từ chối bằng lỗi rõ ràng; không âm thầm bỏ qua |
| Hai lần gán trước define | Giá trị đang còn trong property tại lúc tiếp nhận được dùng |
| Hai property cùng có mặt | Độc lập; không có quan hệ phụ thuộc thứ tự |
| Attribute HTML | Không phải nguồn cấu hình cho hai property này |
| Thời điểm tiếp nhận | Trong constructor, sau `super()` và sau khởi tạo private state |
| Setter | Đồng bộ, chỉ cập nhật state; không cần DOM đã kết nối |
| Dữ liệu sau tiếp nhận | Mảng được sao chép; getter trả bản sao |
| Hành vi khi ngắt rồi kết nối lại | Giữ state; không tiếp nhận lại cấu hình khởi đầu |
| Kế thừa class component | Ngoài phạm vi demo; không thêm lớp con thay đổi cùng API |

Giới hạn “mảng thường do trang quản lý” có chủ ý. Không có cam kết hỗ trợ Proxy, mảng có getter tại chỉ số hay một đối tượng chứa hành vi tùy ý; các đầu vào đó nằm ngoài hợp đồng, không phải đều được nhận diện và chặn tự động. Đây không phải bộ chuyển đổi mọi đối tượng JavaScript thành dữ liệu an toàn.

Có thể chọn hợp đồng khác, nhưng phải viết ra. Ví dụ, nếu `selectedId` chỉ hợp lệ sau khi `items` đã được áp dụng, hai property không còn độc lập. Khi đó cần quy định thứ tự hoặc nhận một object cấu hình thống nhất, thay vì tình cờ dựa vào thứ tự liệt kê key.

### 3.1. Giữ nguyên ý nghĩa của false, 0, chuỗi rỗng và undefined

Không phát hiện giá trị sớm bằng `if (this[name])`. Một API khác có thể cho phép `false`, `0` hoặc chuỗi rỗng. Câu hỏi đầu tiên là “có property riêng không?”, không phải “giá trị có truthy không?”.

Đồng thời, “có mặt với giá trị `undefined`” khác “không có property riêng”. Với hợp đồng `caption` của bài, `undefined` là lỗi kiểu; không lặng lẽ đổi sang mặc định. Hợp đồng khác có thể coi nó là reset. Bước phát hiện không được quyết định thay phần kiểm tra dữ liệu.

`Object.getOwnPropertyDescriptor()` cho phép xem descriptor mà không đọc qua getter của property đó. Descriptor của data property có `value`; descriptor của accessor có `get`/`set`. [ECMAScript: Object.getOwnPropertyDescriptor](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.getownpropertydescriptor).

### 3.2. Không quét toàn bộ property trên phần tử

Đừng dùng `for...in` rồi delete tất cả tên tìm được. Phần tử DOM có API nền tảng, trang tích hợp có thể có dữ liệu riêng, và component chỉ sở hữu các tên đã công bố.

Trong bài, whitelist luôn chỉ có hai tên. Không nhận lại `id`, `className`, `style`, `tabIndex` hoặc mọi tên bắt đầu bằng một quy ước tự đoán. Bước di chuyển này phục vụ đúng API được thiết kế, không phải “làm sạch” đối tượng phần tử.

## 4. Các bước tiếp nhận lại giá trị sớm

Luồng của ví dụ có năm bước:

1. Đọc descriptor của từng tên trong whitelist.
2. Từ chối descriptor không thuộc hợp đồng.
3. Chuẩn hóa mọi giá trị đang chờ trước khi xóa bất kỳ property nào.
4. Xóa own property đã kiểm tra.
5. Gán lại cùng tên để đi qua setter của class.

Việc kiểm tra dữ liệu của cả hai tên trước bước 4 giúp tránh tình huống caption đã bị xóa nhưng sau đó mới phát hiện danh sách không hợp lệ. Tuy nhiên, đây **không phải giao dịch tổng quát có rollback** cho mọi setter và mọi đối tượng. Nó dựa vào hai setter độc lập, đồng bộ và không gây tác dụng phụ ra ngoài của demo.

Sơ đồ dưới mô tả chính sách tiếp nhận của lab, không thay thế thuật toán upgrade của trình duyệt. Nhánh kiểm tra dữ liệu kết thúc trước khi bắt đầu xóa; lỗi phát sinh ngoài giả định hai setter độc lập vẫn không được coi là có rollback tự động.

```mermaid
flowchart TD
  A["Instance được tạo hoặc nâng cấp"] --> B["Khởi tạo private state sau super"]
  B --> C["Xét tên tiếp theo trong whitelist"]
  C --> D{"Có own descriptor?"}
  D -->|"Không"| E{"Đã xét hết tên?"}
  D -->|"Có"| F{"Data descriptor và configurable?"}
  F -->|"Không"| G["Báo lỗi, không tự đọc getter hoặc xóa"]
  F -->|"Có"| H["Chuẩn hóa giá trị vào pending"]
  H -->|"Dữ liệu lỗi"| G
  H -->|"Hợp lệ"| E
  E -->|"Chưa"| C
  E -->|"Rồi"| I["Xóa từng own property đã kiểm tra"]
  I --> J["Gán lại qua setter đồng bộ"]
  J --> K["State được cập nhật, view chưa có thì chưa render"]
  K --> L["Hoàn tất constructor và marker cấu hình"]
  L --> M{"Đã kết nối?"}
  M -->|"Chưa"| N["Giữ cấu hình, chờ kết nối"]
  M -->|"Rồi"| O["Tạo view một lần và render state hiện tại"]
  N --> O
  O --> P["Gán tiếp qua setter; reconnect không replay cache cũ"]
```

Mẫu tối thiểu dưới đây chỉ minh họa một tên. Nó giả định setter đã có, không cần DOM, và dữ liệu đã hợp lệ theo API:

```javascript
function replayOneDataProperty(target, name) {
  const descriptor = Object.getOwnPropertyDescriptor(target, name);
  if (descriptor === undefined) return false;

  if (!Object.hasOwn(descriptor, "value") || !descriptor.configurable) {
    throw new TypeError("Không thể tiếp nhận property: " + name);
  }

  const value = descriptor.value;
  if (!Reflect.deleteProperty(target, name)) {
    throw new TypeError("Không xóa được own property: " + name);
  }

  target[name] = value;
  return true;
}
```

Không áp dụng helper trên cho một tên tùy ý lấy từ người dùng. Trong ví dụ đầy đủ, danh sách tên đóng và bước chuẩn hóa đều được viết rõ.

Sau replay thành công, kiểm tra `Object.hasOwn(element, "caption")` cần cho kết quả `false`. Nếu nó lại là `true` ngay sau đó, hãy kiểm tra class field trùng tên, một đoạn `Object.defineProperty()` hoặc code tích hợp vừa định nghĩa lại property. Không sửa triệu chứng bằng cách delete tên đó trên mỗi lần render.

## 5. Chọn thời điểm: constructor hay lần kết nối đầu tiên?

Có hai chiến lược thường gặp. Không nên trộn ưu điểm của chiến lược này vào lời hứa của chiến lược kia.

| Chiến lược | Điều kiện để dùng | Điều phải nói với bên tích hợp |
| --- | --- | --- |
| Tiếp nhận trong constructor | Setter chỉ cần private state đã khởi tạo, không đọc/ghi cấu hình host hay phụ thuộc kết nối | Có thể kiểm tra property sau khi instance đã được nâng cấp thành công, kể cả khi còn rời DOM |
| Tiếp nhận trong lần kết nối đầu | Setter cần phần UI hoặc thiết lập chỉ có ở bước kết nối | “Đã có định nghĩa” hoặc “đã nâng cấp” chưa chắc có nghĩa giá trị sớm đã được tiếp nhận |

Demo chọn cách đầu. Constructor chỉ chuẩn bị state, replay các property không phản chiếu vào attribute và gắn shadow root. Việc tạo nội dung hiển thị được để cho `connectedCallback()` có guard.

Đây là cách giữ ranh giới phù hợp với quy tắc constructor: không kiểm tra attributes/children của host, không thêm attributes hay light-DOM children cho host, và không giả định chỉ có đường nâng cấp. [WHATWG: Requirements for custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance).

Nếu setter của bạn gọi `setAttribute()`, thêm light-DOM children, gọi network hoặc cần một control đã render, không bê nguyên chỗ gọi replay trong bài sang constructor. Hãy thiết kế lại setter hoặc chuyển bước tiếp nhận sang một giai đoạn phù hợp, rồi định nghĩa lại readiness.

### 5.1. Thứ tự khởi tạo quan trọng hơn vị trí nhìn thấy trong file

Các private field của class sau được khởi tạo trước phần thân constructor sau `super()`. Vì vậy, bước replay gọi setter khi `#caption`, `#lessons` và `#view` đã có giá trị nền.

Ngược lại, public field trùng với API có thể làm hỏng dữ liệu trước khi helper kịp nhìn thấy:

```javascript
class BaseModel {
  set caption(value) {
    this.lastAccepted = value;
  }
}

class FieldModel extends BaseModel {
  caption = "Mặc định của field";
}

const fieldModel = new FieldModel();
console.log(Object.hasOwn(fieldModel, "caption")); // true
console.log(fieldModel.lastAccepted); // undefined
```

Public field định nghĩa property riêng thay vì thực hiện một phép gán đi qua setter kế thừa. Với custom element được nâng cấp, một field công khai cùng tên còn có thể ghi đè dữ liệu được gán sớm. Đừng đặt `caption = ...` hoặc `lessons = ...` trên instance của class trong bài. Dùng private state cho giá trị nền. [ECMAScript: DefineField](https://tc39.es/ecma262/multipage/abstract-operations.html#sec-definefield), [MDN: Public class fields](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Classes/Public_class_fields).

Với TypeScript hoặc công cụ biên dịch, cần kiểm tra JavaScript thực sự được phát hành. Một khai báo phục vụ kiểm tra kiểu và một class field được phát ra lúc chạy không có cùng tác dụng. Bài này không giả định cấu hình build cụ thể.

## 6. Ví dụ hoàn chỉnh: ba đường đến cùng một API

### 6.1. Tình huống và kết quả cần quan sát

Trang có ba bản kế hoạch:

- **Bản đầu** đã có trong tài liệu và được gán property hai lần trước định nghĩa.
- **Bản rời** cũng được gán sớm, nhưng còn nằm ngoài tài liệu; sau define, trang chủ động gọi `upgrade()` cho nó.
- **Bản tạo sau** được tạo bằng `createElement()` sau khi định nghĩa đã tồn tại.

**Đầu vào cụ thể:** bản đầu nhận caption cuối “  Buổi sáng: DOM  ” và mảng hai chuỗi `" DOM "`, `"Sự kiện"`; bản rời nhận hai bài “Biểu mẫu”, “Xác thực”; bản tạo sau nhận một bài “Custom Elements”. **Đầu ra cần đối chiếu:** các getter trả dữ liệu đã trim, không còn own property trùng API, đúng danh sách theo từng bản và giá trị mới còn nguyên sau reconnect. Bảng ở phần 6.2 xác định từng mốc; đây là kỳ vọng chứ không phải kết quả browser đã đo.

Các nút đều là button HTML gốc. Component chỉ hiển thị nội dung, không thêm đường Tab riêng, không tự focus, không đặt timer hoặc tài nguyên cần dọn dẹp theo phiên kết nối. Nhật ký quan sát không phải công cụ chứng minh công nghệ hỗ trợ đã phát một thông báo.

Lưu toàn bộ khối dưới thành một tệp HTML UTF-8 và mở bằng trình duyệt hiện đại có Custom Elements, Shadow DOM và `Object.hasOwn()`. Mỗi lần tải lại trang sẽ tạo một registry của trang mới cho bài lab.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tiếp nhận property gán sớm</title>
  <style>
    body {
      font: 1rem/1.6 system-ui, sans-serif;
      max-width: 64rem;
      margin: 2rem auto;
      padding: 0 1rem;
      color: #172a3a;
      background: #fff;
    }
    button {
      font: inherit;
      margin: .3rem .3rem .3rem 0;
      padding: .5rem .8rem;
    }
    button:focus-visible {
      outline: 3px solid #0759ab;
      outline-offset: 3px;
    }
    section { margin-block: 1.5rem; }
    pre {
      padding: 1rem;
      background: #eef3f8;
      white-space: pre-wrap;
      overflow-wrap: anywhere;
    }
    study-plan-lazy { display: block; margin-block: .7rem; }
  </style>
</head>
<body>
  <h1>Property đến trước định nghĩa</h1>
  <p>Dữ liệu hư cấu, chỉ xử lý trong trang. Không có tác vụ gửi hay lưu.</p>

  <div>
    <button type="button" id="register">1. Định nghĩa và nâng cấp</button>
    <button type="button" id="update" disabled>2. Gán lại qua setter</button>
    <button type="button" id="attach" disabled>3. Chèn bản rời</button>
    <button type="button" id="reconnect" disabled>4. Gỡ và gắn lại bản đầu</button>
  </div>
  <p id="status" role="status">Chưa chạy mã cấu hình.</p>

  <section>
    <h2>Bản đầu, đã ở trong tài liệu</h2>
    <div id="early-holder">
      <study-plan-lazy id="early">
        <p>Nội dung chờ: component chưa được định nghĩa.</p>
      </study-plan-lazy>
    </div>
  </section>

  <section>
    <h2>Bản tạo sau định nghĩa</h2>
    <div id="fresh-holder"></div>
  </section>

  <section>
    <h2>Bản rời, chèn khi người dùng yêu cầu</h2>
    <div id="detached-holder"></div>
  </section>

  <section>
    <h2>Nhật ký cấu hình</h2>
    <p>Nhật ký giới hạn 12 dòng; không đặt live region cho toàn bộ khối.</p>
    <pre id="trace"></pre>
  </section>

  <script>
    "use strict";

    const TAG = "study-plan-lazy";
    const registerButton = document.querySelector("#register");
    const updateButton = document.querySelector("#update");
    const attachButton = document.querySelector("#attach");
    const reconnectButton = document.querySelector("#reconnect");
    const statusLine = document.querySelector("#status");
    const trace = document.querySelector("#trace");
    const early = document.querySelector("#early");
    const earlyHolder = document.querySelector("#early-holder");
    const freshHolder = document.querySelector("#fresh-holder");
    const detachedHolder = document.querySelector("#detached-holder");
    const traceLines = [];

    function log(message) {
      traceLines.push(message);
      if (traceLines.length > 12) traceLines.shift();
      trace.textContent = traceLines.join("\n");
    }

    const supported =
      "customElements" in window &&
      typeof Element.prototype.attachShadow === "function" &&
      typeof Object.hasOwn === "function";

    if (!supported) {
      registerButton.disabled = true;
      statusLine.textContent =
        "Trình duyệt thiếu API cần cho lab; nội dung chờ vẫn ở trong HTML.";
    } else {
    function normalizeCaption(value) {
      if (typeof value !== "string" || value.trim() === "") {
        throw new TypeError("caption phải là chuỗi không rỗng.");
      }
      return value.trim();
    }

    function normalizeLessons(value) {
      if (!Array.isArray(value) || value.length > 8) {
        throw new TypeError("lessons phải là mảng tối đa 8 chuỗi.");
      }

      const copy = Array.from(value, (entry) => {
        if (typeof entry !== "string" || entry.trim() === "") {
          throw new TypeError("Mỗi bài phải là chuỗi không rỗng.");
        }
        return entry.trim();
      });
      return Object.freeze(copy);
    }

    class StudyPlanLazy extends HTMLElement {
      #caption = "Kế hoạch học";
      #lessons = Object.freeze([]);
      #root;
      #view = null;
      #configurationReady = false;

      constructor() {
        super();
        this.#replayPendingProperties();
        this.#root = this.attachShadow({ mode: "open" });
        this.#configurationReady = true;
      }

      get configurationReady() {
        return this.#configurationReady;
      }

      get caption() {
        return this.#caption;
      }

      set caption(value) {
        const next = normalizeCaption(value);
        this.#caption = next;
        this.#render();
      }

      get lessons() {
        return [...this.#lessons];
      }

      set lessons(value) {
        const next = normalizeLessons(value);
        this.#lessons = next;
        this.#render();
      }

      #replayPendingProperties() {
        const fields = [
          ["caption", normalizeCaption],
          ["lessons", normalizeLessons]
        ];
        const pending = [];

        // Kiểm tra và chuẩn hóa hết trước khi xóa tên đầu tiên.
        for (const [name, normalize] of fields) {
          const descriptor = Object.getOwnPropertyDescriptor(this, name);
          if (descriptor === undefined) continue;

          if (!Object.hasOwn(descriptor, "value") ||
              descriptor.configurable !== true) {
            throw new TypeError("Property sớm không được hỗ trợ: " + name);
          }

          pending.push([name, normalize(descriptor.value)]);
        }

        for (const [name, value] of pending) {
          if (!Reflect.deleteProperty(this, name)) {
            throw new TypeError("Không xóa được property sớm: " + name);
          }

          // Tên không còn là own property; gọi setter trên class.
          this[name] = value;
        }
      }

      connectedCallback() {
        if (!this.isConnected) return;

        if (this.#view === null) {
          const doc = this.ownerDocument;
          const style = doc.createElement("style");
          style.textContent =
            ":host{display:block}" +
            "article{border:1px solid #688198;border-radius:.5rem;padding:1rem}" +
            "h3{margin-top:0}p{margin-bottom:.4rem}ul{margin-bottom:0}";

          const article = doc.createElement("article");
          const heading = doc.createElement("h3");
          const summary = doc.createElement("p");
          const list = doc.createElement("ul");
          article.append(heading, summary, list);
          this.#root.append(style, article);
          this.#view = { heading, summary, list };
        }

        this.#render();
      }

      #render() {
        // Setter dùng được trước khi connectedCallback tạo view.
        if (this.#view === null) return;

        this.#view.heading.textContent = this.#caption;
        this.#view.summary.textContent =
          this.#lessons.length === 0
            ? "Chưa có bài học trong kế hoạch."
            : "Số bài trong kế hoạch: " + this.#lessons.length;

        const nodes = this.#lessons.map((lesson) => {
          const item = this.ownerDocument.createElement("li");
          item.textContent = lesson;
          return item;
        });
        this.#view.list.replaceChildren(...nodes);
      }
    }

    // Cả hai đối tượng đều tồn tại trước customElements.define().
    const seed = [" DOM ", "Sự kiện"];
    early.caption = "Bản ghi tạm";
    early.caption = "  Buổi sáng: DOM  ";
    early.lessons = seed;

    const detached = document.createElement(TAG);
    detached.caption = "Bản rời: Biểu mẫu";
    detached.lessons = ["Biểu mẫu", "Xác thực"];

    function describe(label, element) {
      log(label + ": " + JSON.stringify({
        ownCaption: Object.hasOwn(element, "caption"),
        ownLessons: Object.hasOwn(element, "lessons"),
        caption: element.caption,
        lessons: element.lessons
      }));
    }

    statusLine.textContent = "Hai bản đã nhận property trước định nghĩa.";
    describe("Trước define, bản đầu", early);
    describe("Trước define, bản rời", detached);

    registerButton.addEventListener("click", () => {
      registerButton.disabled = true;

      try {
        if (customElements.get(TAG) !== undefined) {
          throw new Error("Tên phần tử đã được đăng ký bởi mã khác.");
        }

        customElements.define(TAG, StudyPlanLazy);
        customElements.upgrade(detached);

        // define() không phải phiếu xác nhận từng instance đã thành công.
        const ready = [early, detached].every((element) =>
          element.matches(":defined") &&
          element instanceof StudyPlanLazy &&
          element.configurationReady === true &&
          !Object.hasOwn(element, "caption") &&
          !Object.hasOwn(element, "lessons")
        );
        if (!ready) {
          throw new Error("Có instance chưa hoàn tất cấu hình của lab.");
        }

        const fresh = document.createElement(TAG);
        fresh.caption = "Bản tạo sau: Web Components";
        fresh.lessons = ["Custom Elements"];
        freshHolder.append(fresh);

        // Sau replay, sửa nguồn cũ không được âm thầm sửa state bên trong.
        seed.push("Chỉ có trong mảng nguồn sau replay");

        describe("Sau define, bản đầu", early);
        describe("Sau upgrade, bản rời chưa chèn", detached);
        describe("Bản tạo sau", fresh);
        log("Mảng nguồn có " + seed.length +
            " mục; bản đầu vẫn có " + early.lessons.length + " mục.");

        updateButton.disabled = false;
        attachButton.disabled = false;
        reconnectButton.disabled = false;
        statusLine.textContent =
          "Đã cấu hình ba bản. Bản rời chưa được chèn vào trang.";
      } catch (error) {
        statusLine.textContent = "Không hoàn tất lab: " + error.message;
        log("Lỗi cấu hình; xem thêm console và tải lại sau khi sửa đầu vào.");
      }
    });

    updateButton.addEventListener("click", () => {
      try {
        early.caption = "Buổi chiều: Ôn tập";
        early.lessons = ["DOM", "Sự kiện", "Biểu mẫu"];
        describe("Sau phép gán mới", early);
        statusLine.textContent = "Bản đầu đã nhận giá trị mới qua setter.";
      } catch (error) {
        statusLine.textContent = "Không nhận giá trị mới: " + error.message;
      }
    });

    attachButton.addEventListener("click", () => {
      detachedHolder.append(detached);
      attachButton.disabled = true;
      describe("Bản rời sau khi chèn", detached);
      statusLine.textContent = "Đã chèn bản rời; cấu hình được giữ nguyên.";
    });

    reconnectButton.addEventListener("click", () => {
      early.remove();
      earlyHolder.append(early);
      describe("Bản đầu sau kết nối lại", early);
      statusLine.textContent =
        "Đã kết nối lại cùng một đối tượng; không phát lại giá trị khởi đầu.";
    });
    }
  </script>
</body>
</html>
```

### 6.2. Các quan sát dự kiến

Bảng sau là **kỳ vọng để đối chiếu khi chạy**, không phải biên bản thử trình duyệt.

| Mốc | Bản đầu | Bản rời | Bản tạo sau |
| --- | --- | --- | --- |
| Trước bấm nút 1 | Có own `caption`/`lessons`; chuỗi còn khoảng trắng | Có hai own property; chưa trong tài liệu | Chưa tồn tại |
| Sau nút 1 | Getter trả “Buổi sáng: DOM”; hai own property biến mất | Đã được `upgrade()`; getter dùng được; chưa có UI nối vào trang | Có một bài “Custom Elements” |
| Mảng `seed` được thêm mục | Vẫn chỉ có hai bài; đã chụp dữ liệu lúc replay | Không liên quan | Không liên quan |
| Sau nút 2 | Caption mới và ba bài; vẫn không có own API trùng tên | Không đổi | Không đổi |
| Sau nút 3 | Không đổi | UI xuất hiện với hai bài đã gán sớm | Không đổi |
| Sau nút 4 | Giữ giá trị hiện tại, kể cả giá trị từ nút 2 | Không đổi | Không đổi |

Nút 2 có thể bấm lại nhiều lần; nó cập nhật cùng dữ liệu mà không thêm handler. Nút 4 có thể dùng trước hoặc sau nút 2. Không có control bên trong bản kế hoạch nên việc gỡ bản đầu không xóa control đang giữ focus của người dùng.

Nhánh `supported` chạy trước phần tạo class và gán cấu hình; nếu thiếu API, lab giữ nội dung chờ và không cho bắt đầu thao tác nâng cấp. Đây là thông báo giới hạn, không phải polyfill cho trình duyệt cũ.

### 6.3. Vì sao normalize trước khi delete?

Giả sử caption hợp lệ nhưng `lessons` chứa `null`. Nếu xóa/gán ngay từng tên, caption có thể được chuyển trước khi lỗi ở danh sách xuất hiện. Demo dựng `pending` chỉ sau khi từng giá trị qua kiểm tra, rồi mới bắt đầu đổi vị trí.

Các normalizer được gọi lại trong setter. Điều đó cố ý giữ một cổng kiểm tra chung cho cả đường gán sớm và đường gán muộn. Với dữ liệu nhỏ của bài, chi phí sao chép tối đa tám chuỗi là chấp nhận được. Với dữ liệu lớn, có thể cần tách “chuẩn hóa” và “áp dụng state” nhưng vẫn phải giữ cùng hợp đồng, thay vì cho đường replay bỏ qua kiểm tra.

Cũng không đọc `this[name]` để chụp giá trị sớm. Một own accessor có thể chạy mã khi bị đọc; đây không phải kiểu đầu vào lab nhận. Việc từ chối descriptor đó giúp một lỗi tích hợp xuất hiện tại ranh giới thay vì ẩn trong quá trình render.

### 6.4. Vì sao replay không được render ngay?

Trong constructor của lab, `#view` vẫn là `null`. Setter cập nhật state rồi `#render()` trở về ngay. Không có chuyện đọc `children`, tra attribute cấu hình hoặc tạo light-DOM list trong lúc constructor chạy.

Khi kết nối, view được tạo một lần và được render từ state hiện tại. Bản rời vì thế có thể hoàn tất cấu hình trước khi có view, còn bản tạo sau có thể nhận property trước khi được append. Đây là hai cách đi đến cùng một hợp đồng, không phải hai bộ setter khác nhau.

Nếu thêm một thao tác đo kích thước vào setter, bạn đã thay đổi điều kiện đúng của thiết kế. Đo layout, focus hoặc gửi request không tự trở nên hợp lệ chỉ vì đặt sau một helper replay.

### 6.5. Vì sao getter cũng trả bản sao?

Trong lab, `const read = early.lessons; read.push("Khác");` không cập nhật component. Muốn thay danh sách, bên tích hợp phải gán lại `early.lessons = next`.

Nếu getter trả trực tiếp mảng nội bộ, người dùng API có thể sửa state mà không qua setter, không chạy chuẩn hóa và không gọi render. Khi đó trang có thể lại thấy property “đúng” nhưng UI không khớp, lần này vì rò rỉ tham chiếu chứ không phải property shadowing.

Đây là lựa chọn API, không phải tính năng tự động của custom elements. Nếu sản phẩm cần mô hình dữ liệu có quan sát thay đổi sâu, hãy thiết kế rõ cơ chế thông báo; đừng mô tả một array bình thường như dữ liệu có tính phản ứng.

## 7. Những nhánh biên cần quyết định rõ

### 7.1. Gán nhiều lần trước định nghĩa không phải một hàng đợi

Hai lần gán `early.caption` trước define chỉ để lại giá trị cuối đang được giữ. Component không có lịch sử của lần gán “Bản ghi tạm” để tự khôi phục hay phát event cho nó.

Tương tự, nếu trang gán mảng rồi sửa chính mảng đó **trước** replay, giá trị được chuẩn hóa là nội dung mảng tại thời điểm replay. Sao chép trong setter sau nâng cấp không thể quay lại chụp một phiên bản quá khứ chưa từng được lưu. Nếu cần snapshot ngay từ lúc nạp dữ liệu, trang gọi API phải giữ snapshot của chính nó.

### 7.2. Có definition chưa chắc mọi đối tượng rời đã được nâng cấp

`whenDefined(name)` trả Promise gắn với việc tên được định nghĩa trong registry; nó không hứa một đối tượng rời cụ thể đã render hay dữ liệu bất đồng bộ của component đã tải xong. Khi kiểm soát một subtree rời và cần nâng cấp ngay, dùng API `upgrade(root)` đúng registry rồi kiểm tra readiness do component công bố. [MDN: whenDefined()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined), [MDN: upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade).

Trong lab, `configurationReady` chỉ nghĩa constructor đã hoàn tất bước cấu hình đồng bộ của class. Nó không đồng nghĩa có view đang kết nối, không phải cam kết network, và không chứng minh người dùng công nghệ hỗ trợ nhận được nội dung.

Nếu mở rộng ví dụ sang nhiều registry, nhiều window hoặc thư viện được tải trễ, phải chỉ rõ registry nào sở hữu định nghĩa. Bài lab sử dụng global registry của một trang; không lấy một phép kiểm tra ở trang này làm bằng chứng cho một registry khác.

### 7.3. Dữ liệu không hợp lệ trước nâng cấp khác lỗi setter sau nâng cấp

Sau khi phần tử đã sẵn sàng, `early.caption = null` gọi setter và có thể bị bắt bằng `try...catch` bao quanh phép gán. Setter lab chuẩn hóa trước khi ghi nên giữ state cũ khi kiểm tra đầu vào thất bại.

Nhưng dữ liệu không hợp lệ đang chờ trong constructor có thể làm quá trình nâng cấp instance thất bại. Không suy ra rằng `try...catch` quanh `define()` luôn nhận mọi lỗi constructor của từng phần tử. Cần quan sát lỗi được báo, trạng thái instance và điều kiện readiness. Lab kiểm tra `:defined` cùng marker cấu hình thay vì chỉ dựa vào registry có tên.

Sau một failed upgrade, đừng chạy lại helper trên đối tượng hỏng rồi tuyên bố đã sửa được vòng đời của nó. Sửa nguyên nhân tích hợp, tạo instance mới với cấu hình hợp lệ hoặc tải lại lab. Với sản phẩm cần cho phép sửa cấu hình và thử lại ngay trên instance, hãy thiết kế một API cấu hình có kết quả lỗi, thay vì để sai dữ liệu ứng dụng làm constructor thất bại. [WHATWG: Upgrade an element](https://html.spec.whatwg.org/multipage/custom-elements.html#concept-upgrade-an-element).

### 7.4. Không phải mọi descriptor đều là dữ liệu cần “cứu”

Một property không configurable không thể được helper xóa theo hợp đồng. Một own accessor có thể có ý nghĩa chủ động của bên tích hợp. Tự đọc getter rồi xóa accessor là thay đổi quyền sở hữu API ngoài điều đã thống nhất.

Lab từ chối cả hai. Không có nhánh lặng lẽ bỏ qua rồi cho component tiếp tục hiển thị mặc định như thể đã nhận dữ liệu. Khi tích hợp thư viện khác, việc thấy accessor có thể là dấu hiệu hai bên đang tranh cùng một tên và cần sửa giao ước.

### 7.5. Attribute và property không tự có thứ tự ưu tiên

Ví dụ không đọc attribute cấu hình nên không có xung đột. Nếu sau này thêm `caption` attribute, bạn cần viết quy tắc: attribute là giá trị khai báo ban đầu, property sớm có được ưu tiên không, callback attribute có được ghi đè sau replay không?

Không xử lý bằng cách dựa vào thứ tự attribute xuất hiện trong HTML. Có thể giữ cờ “đã cấu hình bằng property”, tách giá trị khai báo khỏi giá trị hiện tại, hoặc đưa mọi đầu vào qua một hàm hợp nhất. Chọn giải pháp theo hợp đồng sản phẩm và kiểm thử riêng những đường trước/sau define.

### 7.6. Đừng replay lại mỗi lần kết nối

Reconnect không phải một lần tạo instance mới. Sau nút 2, cấu hình hiện tại đã là “Buổi chiều: Ôn tập”. Nếu code cache dữ liệu sớm rồi phát lại mỗi lần connected, nút 4 sẽ vô tình đưa component về “Buổi sáng: DOM”.

Giữ giá trị khởi tạo và giá trị hiện tại là hai khái niệm khác nhau. Nếu cần nút reset, hãy công bố một phương thức reset có nghĩa rõ ràng. Đừng dùng lifecycle callback làm reset ẩn.

## 8. Kiểm thử mà không đánh đồng mô phỏng với trình duyệt

### 8.1. Lớp kiểm tra JavaScript thuần

Có thể thử các normalizer và helper descriptor bằng đối tượng thường:

- Không có property riêng thì không phát lại.
- Data property hợp lệ được chuyển qua setter.
- Giá trị falsy được phát hiện theo sự có mặt; quyết định nhận/từ chối do normalizer.
- Accessor không bị gọi chỉ để xem descriptor.
- Property không configurable còn nguyên khi bị từ chối.
- Normalizer ném lỗi trước khi property đang chờ bị xóa.

Các kiểm tra này tốt cho logic của mình. Chúng không chứng minh thuật toán upgrade, reaction queue, parser, shadow rendering hoặc khả năng tiếp cận của trình duyệt.

### 8.2. Ma trận chạy lab trong trình duyệt

Ghi phiên bản trình duyệt, hệ điều hành, tệp lab đang chạy và kết quả thực tế. Không điền PASS bằng cách suy ra từ output của Node.

| Ca | Thao tác | Kỳ vọng chính |
| --- | --- | --- |
| 1 | Tải trang, chưa bấm nút 1 | Hai object có own property; bản đầu có fallback |
| 2 | Bấm nút 1 | Bản đầu được chuẩn hóa, không còn own API cùng tên |
| 3 | Xem nhật ký bản rời sau nút 1 | Đã nâng cấp và có cấu hình dù chưa có view nối vào tài liệu |
| 4 | Xem bản tạo sau | Gán qua setter ngay, có một bài |
| 5 | Xem thay đổi `seed` sau replay | State bản đầu vẫn có hai bài |
| 6 | Bấm 2 rồi 4 | Ba bài và caption mới vẫn được giữ |
| 7 | Bấm 3 | Bản rời hiển thị dữ liệu cũ đúng hợp đồng |
| 8 | Gán mảng rỗng qua console sau nút 1 | Danh sách rỗng được nhận, thông báo “Chưa có bài học” |
| 9 | Gán `caption = null` sau nút 1 trong try/catch | Có lỗi; caption và UI cũ không đổi |
| 10 | Chỉ dùng Tab/Shift+Tab và phím kích hoạt button | Điều khiển lab dùng được; không có focus tự nhảy vào card |
| 11 | Tắt JavaScript rồi tải lại | Nội dung chờ còn trong HTML; các thao tác nâng cấp không hoạt động |
| 12 | Thử với trình đọc màn hình trong môi trường đã ghi | Ghi cấu trúc tiêu đề, danh sách và thông báo thực tế, không dự đoán lời đọc |

Các ca lỗi constructor nên làm trên một bản sao mới của lab. Đừng sửa descriptor trên trang đang dùng làm mẫu thành công rồi trộn hai chuỗi quan sát thành một kết quả.

### 8.3. Dấu hiệu nghiệm thu hợp đồng tiếp nhận

Một ca không chỉ kiểm tra `element.caption === expected`. Nó cần kiểm tra đủ:

- Đúng giá trị đã đi vào đường chuẩn hóa.
- Không còn own property che API class.
- Gán lần tiếp theo thực sự cập nhật state/UI.
- Dữ liệu được tách tham chiếu theo hợp đồng.
- Không làm mất giá trị mới khi reconnect.
- Không bỏ qua lỗi descriptor hoặc dữ liệu đầu vào.
- Không phát một “sự kiện người dùng đã sửa” chỉ vì đang áp cấu hình.

Hướng dẫn “make properties lazy” của nhóm phát triển nền tảng cũng nhấn mạnh việc tiếp nhận những property được đặt trước khi định nghĩa sẵn sàng. Trong bài này, phần kiểm tra descriptor, kiểu dữ liệu và thời điểm render là các quyết định cụ thể bổ sung cho hợp đồng của lab. [web.dev: Custom Element best practices](https://web.dev/articles/custom-elements-best-practices#make_properties_lazy).

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần xem | Cách điều chỉnh |
| --- | --- | --- |
| Getter trả đúng mảng nhưng UI không đổi | Own data property đang che setter | Xem own descriptor; tiếp nhận đúng whitelist |
| Gán tiếp vẫn không gọi setter | Tên API còn nằm trực tiếp trên instance | Kiểm tra bước delete và code định nghĩa lại property |
| Dữ liệu sớm biến thành mặc định | Public class field hoặc assignment mặc định chạy trước capture | Dùng private state; capture trước thao tác có thể ghi đè API |
| Giá trị `false` hoặc `0` mất | Kiểm tra bằng truthiness | Kiểm tra descriptor/sự có mặt, rồi validate kiểu |
| Lỗi ngẫu nhiên khi bắt đầu replay | Helper đọc một own getter có tác dụng phụ | Chỉ hỗ trợ descriptor đã thỏa thuận; không tự gọi getter |
| Trang treo vì recursion | Setter gọi lại chính tên property vô điều kiện | Viết private state; không dùng property API làm backing field |
| Bản tạo sau define hỏng nhưng bản nâng cấp được | Constructor dựa vào attribute/children chỉ có ở đường upgrade | Giữ constructor không phụ thuộc những dữ liệu đó |
| Bản rời vẫn có property riêng | Chưa nâng cấp hoặc chọn chiến lược replay khi kết nối | Chọn đúng registry và readiness contract |
| Reconnect khôi phục cấu hình cũ | Replay lại một cache khởi tạo | Chỉ nhận cấu hình ban đầu một lần; reset là API riêng |
| Sửa mảng ngoài làm state đổi âm thầm | Chia sẻ tham chiếu ngoài hợp đồng | Chụp đầu vào, bảo vệ đường đọc, yêu cầu gán lại |
| Chạy define lần nữa để “sửa” instance lỗi | Nhầm registration với cấu hình và vòng đời instance | Sửa dữ liệu; tạo instance mới hoặc tải lại môi trường lab |
| Test mock qua nên báo browser PASS | Mô phỏng đã bỏ qua chính thuật toán nền tảng cần kiểm tra | Ghi riêng loại bằng chứng và chạy ma trận trình duyệt thật |

## Bài thực hành

Các bài độc lập, từ nhận diện đến thiết kế hợp đồng. Dùng dữ liệu hư cấu trên bản sao ngoại tuyến; khi yêu cầu chạy trình duyệt, hãy ghi riêng ca chưa chạy, không lấy kết quả mô hình JavaScript làm kết quả upgrade thật.

### Bài 1: phát hiện che setter

Trong một phiên JavaScript mới, chạy mô hình `api`/`sample` ở phần 2 và khai báo helper ở phần 4. Ghi descriptor của `sample.caption`, áp helper, rồi gán `sample.caption = "  Biểu mẫu  "`.

**Đầu ra:** bảng trước/sau gồm own descriptor, giá trị đọc và `appliedCaption`; chứng minh lần gán cuối đi qua setter. Nêu rõ phép thử này kiểm chứng điều gì và không kiểm chứng điều gì.

### Bài 2: có mặt với undefined

Tạo một bản sao mới của lab. Chỉ thay **lần gán caption thứ hai** trước định nghĩa bằng `early.caption = undefined`; giữ nguyên mọi mã khác. Trước nút 1, ghi descriptor; sau nút 1, ghi thông báo của lab, trạng thái cho phép của nút 2 và các dấu hiệu readiness đã dùng trong mã.

**Đầu ra:** dự đoán có giải thích về sự có mặt của property, bước từ chối đầu vào và khả năng thử lại instance. Nếu chưa có trình duyệt thật, nộp dự đoán cùng kế hoạch quan sát thay vì ghi PASS.

### Bài 3: chứng minh thời điểm sao chép

Bản A của lab thêm `seed.push("Biểu mẫu")` ngay trước `customElements.define(TAG, StudyPlanLazy)` trong handler nút 1. Bản B giữ nguyên. Cả hai vẫn giữ phép `seed.push(...)` sau replay của mã gốc. Bấm nút 1 một lần trên mỗi trang mới.

**Đầu ra:** bảng số mục của `seed` và `early.lessons` sau handler ở A và B; chỉ ra thời điểm nguồn còn dùng chung và thời điểm component đã có snapshot. Không bấm nút 2 trong ca này.

### Bài 4: kiểm tra descriptor bị từ chối

Dùng helper phần 4 trên hai đối tượng thường độc lập có prototype là `api`: đối tượng A có own accessor `caption`, getter tăng bộ đếm; đối tượng B có own data property `caption = "DOM"` với `configurable: false`. Bắt lỗi mỗi lần gọi helper và so descriptor trước/sau.

**Đầu ra:** mỗi đối tượng có kết quả lỗi, số lần getter bị đọc và bằng chứng descriptor được giữ nguyên. Không đưa descriptor bất thường vào lab thành công rồi trộn kết quả hai loại ca.

### Bài 5: thiết kế hai property phụ thuộc nhau

Một biến thể có `items = [{id: "dom"}, {id: "events"}]` và `selectedId = "events"`. ID phải là chuỗi không rỗng, duy nhất; lựa chọn hoặc là `null`, hoặc trỏ đến một item hiện có. Sau đó bên tích hợp thay danh sách thành chỉ còn `{id: "dom"}`.

**Đầu ra:** một bảng hợp đồng cho cấu hình sớm, cấu hình muộn, thứ tự hợp nhất, dữ liệu không hợp lệ, xóa item đang chọn, snapshot và readiness. Chọn rõ chính sách khi lựa chọn mất và ít nhất ba ca nghiệm thu. Giải thích vì sao gọi lần lượt hai setter tùy ý không đủ chứng minh cập nhật nguyên tử.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án bài 1

Sau mô hình phần 2, own descriptor còn giá trị `"  Sự kiện  "`, trong khi `appliedCaption` là `undefined`. Helper xóa own property rồi gọi setter kế thừa với giá trị đó. Có thể đối chiếu tiếp như sau sau khi đã chạy mô hình và khai báo helper:

```javascript
const beforeReplay = Object.getOwnPropertyDescriptor(sample, "caption");
console.assert(beforeReplay.value === "  Sự kiện  ");
console.assert(sample.appliedCaption === undefined);
console.assert(replayOneDataProperty(sample, "caption") === true);
console.assert(Object.getOwnPropertyDescriptor(sample, "caption") === undefined);
console.assert(sample.caption === "Sự kiện");
sample.caption = "  Biểu mẫu  ";
console.assert(sample.appliedCaption === "Biểu mẫu");
console.assert(sample.caption === "Biểu mẫu");
console.assert(Object.hasOwn(sample, "caption") === false);
```

Bảng rút ra là: trước replay có own data property chưa trim; sau replay không có own property và backing state là “Sự kiện”; sau phép gán cuối vẫn không có own property và backing state là “Biểu mẫu”. Lý do là phép gán đã đi đến setter thay vì cập nhật dữ liệu che nó. Đây chỉ kiểm tra tra cứu/gán property cùng helper trên đối tượng thường, không có parser, custom-element upgrade hoặc render DOM.

### Đáp án bài 2

Descriptor **có tồn tại** và chứa `value: undefined`. Nó khác trường hợp `Object.getOwnPropertyDescriptor(...) === undefined`, nghĩa là không có own property đó. Lưu ý `JSON.stringify()` có thể bỏ một field mang giá trị undefined trong nhật ký; không dùng việc thiếu chữ trong JSON để kết luận descriptor không tồn tại.

Khi bản đầu được nâng cấp, `normalizeCaption(undefined)` ném lỗi trước khi vòng xóa bắt đầu. Vì vậy, theo luồng đã viết, dữ liệu chờ của bản đầu chưa được chuyển qua setter, marker cấu hình không đạt và điều kiện `ready` không qua. Handler báo không hoàn tất lab và nút 2 vẫn disabled. Bản rời có thể đã nâng cấp thành công độc lập; registry có tên không biến mọi instance thành thành công. Đây là dự đoán cần đối chiếu bằng các quan sát thật đã ghi môi trường.

Không dùng try/catch quanh define như bảo đảm bắt mọi lỗi constructor của từng instance; cũng không bấm define lần nữa để chữa failed upgrade. Sửa đầu vào và tải lại bản sao lab, hoặc tạo instance mới hợp lệ theo hợp đồng tích hợp. Nếu muốn lỗi cấu hình có thể sửa ngay trên cùng instance, nên tách cấu hình có kết quả lỗi ra khỏi constructor.

### Đáp án bài 3

| Bản | Ngay trước replay | Sau handler: seed | Sau handler: early.lessons |
| --- | --- | --- | --- |
| A | Nguồn đã có DOM, Sự kiện, Biểu mẫu | 4 mục, do mã gốc còn push thêm sau replay | 3 mục đã được chuẩn hóa và chụp |
| B | Nguồn chỉ có DOM, Sự kiện | 3 mục, do push gốc sau replay | 2 mục đã được chuẩn hóa và chụp |

Own property trước định nghĩa giữ tham chiếu tới seed, nên việc push trước replay có hiệu lực với dữ liệu được nhận. Normalizer/setter tạo bản sao khi replay; push sau đó không thể sửa snapshot. Getter tiếp tục trả bản sao, do đó sửa mảng đọc từ getter cũng không phải cách cập nhật component. Kết quả đếm này giả định đúng một lần handler và không bấm nút 2 như đề yêu cầu.

### Đáp án bài 4

Chạy khối dưới sau khi đã khai báo `api` ở phần 2 và helper phần 4. Nó chỉ thử đối tượng thường:

```javascript
let getterReads = 0;
const accessorSample = Object.create(api);
Object.defineProperty(accessorSample, "caption", {
  get() { getterReads += 1; return "DOM"; },
  configurable: true
});
const lockedSample = Object.create(api);
Object.defineProperty(lockedSample, "caption", {
  value: "DOM", writable: true, configurable: false
});
for (const target of [accessorSample, lockedSample]) {
  const before = Object.getOwnPropertyDescriptor(target, "caption");
  let rejected = false;
  try { replayOneDataProperty(target, "caption"); }
  catch (error) { rejected = error instanceof TypeError; }
  const after = Object.getOwnPropertyDescriptor(target, "caption");
  console.assert(rejected);
  console.assert(after.configurable === before.configurable);
  console.assert(after.enumerable === before.enumerable);
  if (Object.hasOwn(before, "value")) {
    console.assert(after.value === before.value);
    console.assert(after.writable === before.writable);
  } else {
    console.assert(after.get === before.get && after.set === before.set);
  }
}
console.assert(getterReads === 0);
```

Cả hai ca phải bị từ chối trước delete. Descriptor API cho biết loại property mà không chạy getter; kiểm tra configurable ngăn cố xóa dữ liệu ngoài hợp đồng. Không cần đọc `target.caption` để kiểm tra ca accessor, vì chính phép đọc đó sẽ làm tăng bộ đếm và phá ý nghĩa phép thử.

### Đáp án bài 5

Một phương án hợp lệ là dùng **một API cấu hình nhóm** `configure({items, selectedId})` làm đường commit; property riêng nếu có chỉ là giao diện được thiết kế bao quanh cùng chính sách. Không dùng thứ tự liệt kê key làm thứ tự nghiệp vụ.

| Tình huống | Hợp đồng được chọn |
| --- | --- |
| Mặc định | Danh sách rỗng, selectedId bằng null |
| Cấu hình sớm | Capture descriptor của đúng hai tên; từ chối accessor/non-configurable; dựng snapshot ứng viên trước khi xóa tên nào |
| Hợp nhất | Chuẩn hóa và kiểm tra ID duy nhất của items trước; kiểm tra selectedId trên đúng snapshot ứng viên, không trên state cũ |
| Cấu hình nhóm không hợp lệ | ID trùng, thiếu hoặc selectedId không có trong items thì từ chối toàn bộ trước commit; giữ state cũ và chưa xóa dữ liệu chờ nếu lỗi còn ở pha kiểm tra |
| Gán nhóm muộn | Cùng một normalize/validate; chỉ thay một private state tổng hợp sau khi cả cặp hợp lệ, rồi render một lần |
| Thay riêng danh sách | API thay items có chủ đích giữ lựa chọn nếu còn ID đó; nếu mất thì đặt null, không tự chọn item đầu |
| Quyền sở hữu | Chụp các bản ghi ID đầu vào, không giữ mảng/bản ghi có thể bị bên ngoài sửa; đường đọc không lộ backing state |
| Readiness | Cấu hình đã được chấp nhận khác với đã render/connected; chưa hứa dữ liệu từ dịch vụ hay AT |

Ca nghiệm thu tối thiểu: cặp gốc cho lựa chọn events; thay items chỉ còn dom cho lựa chọn null; configure nhóm với selectedId lạ bị từ chối và giữ cặp cũ; đảo thứ tự ghi các property sớm nhưng cùng dữ kiện cho cùng kết quả; sửa nguồn sau commit không đổi state. Cần thêm ca descriptor từ chối trước xóa khi triển khai replay.

Hai setter gọi tuần tự có thể khiến setter đầu thay state rồi setter sau ném lỗi, hoặc có side effect trước khi lỗi được biết. Chỉ một bước normalize/validate toàn cặp và commit private state rõ ràng mới hỗ trợ lời hứa trên cho phần cấu hình nội bộ; nó vẫn không tự rollback DOM, network hoặc callback tùy ý. Nếu triển khai khác chính sách đã chọn, phải đổi cả hợp đồng lẫn ca nghiệm thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao getter trả đúng giá trị vẫn chưa chứng minh setter hoặc UI đã được cập nhật?
2. Tại sao không dùng truthiness để nhận diện property được gán sớm? undefined có được coi như không có property không?
3. Khi nào replay trong constructor phù hợp, và điều gì thay đổi nếu setter bắt đầu phản chiếu attribute?
4. Vì sao public class field cùng tên API có thể phá bước capture dù helper nằm ngay sau super?
5. whenDefined và configurationReady của lab lần lượt bảo đảm điều gì, chưa bảo đảm điều gì?
6. Vì sao chuẩn hóa hai property trước delete giúp giảm mất dữ liệu nhưng chưa tạo một giao dịch tổng quát?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Own data property có thể đang che accessor của class. Giá trị đọc ra thuộc property đó chứ không phải state mà render dùng; kiểm tra descriptor, backing result và phép gán kế tiếp mới phân biệt được hai đường.
2. false, 0, chuỗi rỗng hoặc undefined có thể đang được lưu trong một descriptor tồn tại. Phát hiện bằng descriptor/sự có mặt, sau đó áp hợp đồng kiểu; riêng caption của lab từ chối undefined chứ không coi là vắng mặt.
3. Constructor dùng được khi private state đã có và setter đồng bộ không phụ thuộc view/host attributes hay children. Setter phản chiếu attribute làm thay đổi điều kiện đó; phải thiết kế lại setter hoặc dời replay sang giai đoạn phù hợp và công bố readiness mới, không chỉ di chuyển helper máy móc.
4. Public field tạo own data property trong quá trình khởi tạo instance, không gọi setter kế thừa; nó có thể ghi đè giá trị sớm trước khi thân constructor capture. Private backing state tránh đụng cùng tên API; với mã biên dịch phải xem mã JavaScript được phát ra.
5. whenDefined gắn với định nghĩa trong registry, không phải một bản rời cụ thể đã upgrade hay render. configurationReady là marker class tự đặt sau cấu hình đồng bộ của chính instance trong lab; không thay bằng chứng connected, dữ liệu bất đồng bộ hoặc thông báo AT.
6. Kiểm tra trước phát hiện được lỗi dữ liệu còn có thể từ chối mà chưa xóa tên nào. Nhưng sau đó một setter hoặc thao tác ngoài giả định vẫn có thể lỗi/tạo side effect; hai setter độc lập của lab không phải cơ chế rollback cho mọi đối tượng.

</details>

## Checklist trước khi xuất bản

- [ ] Whitelist chỉ chứa các property do component công bố; không quét hay xóa toàn bộ API DOM.
- [ ] Phân biệt rõ descriptor vắng mặt với data descriptor mang giá trị falsy hoặc undefined.
- [ ] Từ chối accessor và non-configurable theo hợp đồng trước khi đọc getter hoặc xóa tên.
- [ ] Chuẩn hóa toàn bộ đầu vào có thể kiểm tra trước bước delete đầu tiên.
- [ ] Không có public field hoặc assignment mặc định che/ghi đè các tên API cần tiếp nhận.
- [ ] Setter dùng ở constructor chỉ cần private state, không đọc/ghi attributes hoặc light-DOM children của host.
- [ ] Sau replay thành công không còn own caption/lessons và lần gán tiếp theo thực sự đi qua setter.
- [ ] Mảng đầu vào và dữ liệu đọc ra tuân thủ snapshot; sửa nguồn ngoài không đổi state âm thầm.
- [ ] Cả ba đường trước define, upgrade bản rời và create-after-define có ca nghiệm thu riêng.
- [ ] Reconnect giữ giá trị hiện tại, không phát lại cache cấu hình khởi đầu hoặc thêm view trùng.
- [ ] Registry readiness, cấu hình instance, render và AT được báo riêng; failed upgrade không được coi là sửa bằng define lại.
- [ ] Báo đúng ca đã chạy và ca chưa chạy; kiểm tra browser/keyboard/AT thật trước khi đưa ra kết luận tương ứng.

## 9. Điều cần mang theo

Giá trị được gán sớm không tự mất đi khi định nghĩa xuất hiện, nhưng cũng không tự trở thành state của component. Hãy tìm đúng nơi chứa dữ liệu, tiếp nhận nó qua API đã công bố và kiểm tra lại phép gán tiếp theo.

Quy tắc thực hành của bài là: **whitelist tên, xem descriptor, kiểm tra dữ liệu, xóa own property phù hợp, rồi gán qua setter ở thời điểm setter đã có đủ điều kiện chạy**. Private state, chiến lược render và readiness phải hỗ trợ quy tắc đó. Một helper replay không thể thay thế toàn bộ hợp đồng tích hợp.

## Tài liệu tham khảo

- [WHATWG HTML — Upgrades](https://html.spec.whatwg.org/multipage/custom-elements.html#upgrades): thuật toán nâng cấp và các nhánh thất bại.
- [WHATWG HTML — Requirements for custom element constructors and reactions](https://html.spec.whatwg.org/multipage/custom-elements.html#custom-element-conformance): giới hạn của công việc trong constructor.
- [ECMAScript — OrdinarySetWithOwnDescriptor](https://tc39.es/ecma262/multipage/ordinary-and-exotic-objects-behaviours.html#sec-ordinarysetwithowndescriptor): phân biệt data property riêng và accessor kế thừa.
- [ECMAScript — Object.getOwnPropertyDescriptor](https://tc39.es/ecma262/multipage/fundamental-objects.html#sec-object.getownpropertydescriptor): xem descriptor theo tên thay vì đọc qua accessor.
- [ECMAScript — DefineField](https://tc39.es/ecma262/multipage/abstract-operations.html#sec-definefield): ngữ nghĩa tạo instance field; đối chiếu cùng [MDN: Public class fields](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Classes/Public_class_fields).
- [MDN — CustomElementRegistry.upgrade()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/upgrade) và [whenDefined()](https://developer.mozilla.org/en-US/docs/Web/API/CustomElementRegistry/whenDefined): tách nâng cấp một subtree khỏi sự tồn tại của định nghĩa.
- [web.dev — Custom Element best practices](https://web.dev/articles/custom-elements-best-practices#make_properties_lazy): bối cảnh thực hành tiếp nhận property được đặt sớm.
