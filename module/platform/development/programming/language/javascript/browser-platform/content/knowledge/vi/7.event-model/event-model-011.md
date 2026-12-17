# Thiết kế hợp đồng sự kiện và dữ liệu trong detail

> **Trọng tâm bài học:** Thiết kế tên, thời điểm, đường truyền và dữ liệu `detail` để người nhận biết chính xác tín hiệu là đề nghị hay kết quả đã commit. **Nguyên tắc cốt lõi:** Chủ sở hữu trạng thái quyết định commit; payload nhỏ, có schema và snapshot đúng thời điểm không biến sự kiện thành một giao dịch hay cơ chế xác nhận quyền.

## Mục tiêu học tập

- Viết hợp đồng chỉ rõ nguồn phát, ý nghĩa, thời điểm và ba cờ Event.
- Phân biệt đề nghị có thể hủy với thông báo kết quả không thể hủy.
- Dựng snapshot phẳng không đổi theo model và giải thích giới hạn của freeze nông.
- Kiểm tra schema, miền giá trị và phiên bản mà không ép kiểu ngầm.
- Kiểm chứng đầu ra của thành công, từ chối, không thay đổi và payload không phù hợp.
- Tách phạm vi instance, khởi tạo observer và cleanup khỏi lịch sử sự kiện.

Một bộ chọn bài có thể phát tín hiệu để thanh trạng thái, vùng xem trước và bộ ghi nhật ký cùng cập nhật. Vấn đề không nằm ở việc viết được `new CustomEvent()`. Vấn đề là ba nơi nhận tín hiệu có hiểu cùng một điều hay không: đây là yêu cầu hay kết quả đã xảy ra, dữ liệu thuộc thời điểm nào, ai được sửa nó và nhận sự kiện có đồng nghĩa đã được phép thay trạng thái không?

Bài học này thiết kế một giao diện sự kiện nhỏ cho mã JavaScript trong trình duyệt. Trọng tâm là hợp đồng giữa các thành phần và dữ liệu trong `detail`, không xây dựng event bus toàn ứng dụng, không gọi máy chủ và không lưu thông tin cá nhân. Các ví dụ dùng mã bài giả lập. Bạn nên biết `addEventListener()`, `dispatchEvent()`, object JavaScript và sự khác nhau giữa hủy hành vi với dừng lan truyền.

## 1. Viết ý nghĩa trước khi viết tên sự kiện

Giả sử thành phần quản lý bài đang chọn. Hai nhu cầu rất khác nhau thường bị gom thành một tên như `update`:

- **Đề nghị thay đổi:** thành phần chuẩn bị chọn bài khác; một chính sách đồng bộ có thể từ chối.
- **Thông báo thay đổi:** thành phần đã cập nhật lựa chọn; nơi khác có thể đọc kết quả, không đảo ngược bằng `preventDefault()`.

Một hợp đồng tốt cần trả lời được các câu hỏi sau mà không mở mã xử lý nội bộ:

| Câu hỏi | Quyết định cho bộ chọn trong bài |
| --- | --- |
| Điều gì xảy ra? | Đổi mã bài đang chọn, không đổi nội dung bài hoặc tiến độ học |
| Ai sở hữu trạng thái? | Bộ chọn; nơi nghe không gán trực tiếp vào model của nó |
| Phát từ đâu? | Element gốc của đúng bộ chọn |
| Ai có thể nghe? | Listener trực tiếp và vùng chứa bên ngoài theo đường bubble |
| Khi nào phát? | Một tín hiệu trước commit và một tín hiệu sau commit |
| Dữ liệu nào bắt buộc? | Phiên bản, mã lượt, bài trước, bài sau, số phiên bản trạng thái và lý do |
| Có hủy được không? | Chỉ đề nghị trước commit; kết quả đã commit thì không |
| Dữ liệu có sửa được không? | Snapshot phẳng do bên phát tạo, mọi field là primitive và được freeze |
| Bỏ lỡ tín hiệu thì sao? | Dùng trạng thái ban đầu hoặc API đọc hiện tại; không coi event là kho lưu |

Các giá trị ở cột phải là **lựa chọn thiết kế của ví dụ**, không phải một khuôn bắt buộc của nền tảng. Tên có dấu hai chấm như `lesson-picker:selection-change` chỉ là quy ước đặt tên; trình duyệt không tạo namespace hay phân quyền vì có dấu đó.

Chọn tên theo nghĩa mà người nhận cần dùng. `button-clicked` buộc người nhận hiểu cấu trúc điều khiển. `selection-change` nói về kết quả của thành phần, dù người dùng thao tác chuột, bàn phím hay một API nội bộ được cho phép. Không đặt tên chung `change` cho nhiều ý nghĩa không tương thích rồi bắt mọi listener đoán theo các field tình cờ có trong payload.

## 2. Detail là dữ liệu được gắn vào Event, không phải model tự động được sao chép

`CustomEvent` bổ sung `detail` vào mô hình `Event`. Nếu không truyền `detail`, giá trị mặc định là `null`; dữ liệu đã truyền được đọc lại qua thuộc tính này. Nền tảng không tự xác minh schema nghiệp vụ của dữ liệu. [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent)

```js
const payload = { version: 1, lessonId: "dom-intro" };
const event = new CustomEvent("lesson-picker:selection-change", {
  detail: payload,
});

console.log(event.detail === payload); // true
payload.lessonId = "forms-intro";
console.log(event.detail.lessonId); // forms-intro
```

Đây không phải một lần gửi JSON. Trong cùng ngữ cảnh JavaScript của ví dụ, object được giữ bằng tham chiếu. Việc thuộc tính `event.detail` chỉ đọc không làm cho các thuộc tính của object bên trong trở thành bất biến. [MDN: CustomEvent.detail](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/detail)

Hệ quả thiết kế: nếu phát chính object state, một observer vô ý sửa `detail.lessonId` có thể tác động tới nguồn mà bộ chọn đang dùng. Ngay cả không sửa, observer giữ payload có thể thấy dữ liệu khác khi model bị sửa về sau. Nhật ký “bài đã chọn ở lượt 3” không nên lặng lẽ biến thành bài của lượt 4.

Thay vì truyền cả model, tạo một bản ghi nhỏ ở thời điểm phát:

```js
const state = { selectedId: "dom-intro", revision: 3 };
const detail = Object.freeze({
  version: 1,
  lessonId: state.selectedId,
  revision: state.revision,
});

state.selectedId = "forms-intro";
state.revision = 4;
console.log(detail.lessonId, detail.revision); // dom-intro 3
```

Bản ghi này không chứa object lồng nhau nên freeze ở lớp ngoài phù hợp. `Object.freeze()` có phạm vi nông: nếu field là một object hoặc mảng, phần bên trong không tự bị đóng băng. Nó cũng không tạo bản sao. [MDN: Object.freeze()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze)

Ba chính sách cần phân biệt:

1. **Chia sẻ một tham chiếu có quyền sửa:** phù hợp một số giao thức nội bộ đặc biệt nhưng dễ tạo phụ thuộc theo thứ tự listener. Phải mô tả rất rõ ai được sửa field nào.
2. **Snapshot phẳng có primitive:** phù hợp thông báo mã bài, revision, trạng thái. Dễ kiểm tra, ghi log và giữ độc lập với model.
3. **Sao chép một cấu trúc lớn:** có thể cần khi dữ liệu thực sự là một cây độc lập. Phải xét chi phí, loại dữ liệu và chính sách sửa bản sao.

`structuredClone()` tạo bản sao sâu đối với các loại được thuật toán hỗ trợ; nó không làm bản sao tự thành readonly. Không dùng nó như một nghi thức cho mọi event nếu chỉ cần ba chuỗi và một số. [MDN: structuredClone()](https://developer.mozilla.org/en-US/docs/Web/API/Window/structuredClone)

Cũng không coi “clone được” là tiêu chuẩn duy nhất của giao diện: function và DOM node không phải loại dữ liệu được structured clone sao chép, còn một số thông tin như descriptor hoặc prototype riêng không được giữ nguyên theo cách bạn có thể mong đợi. Hợp đồng thuần dữ liệu nhỏ giúp tránh phải phụ thuộc những khác biệt đó. [MDN: Structured clone algorithm](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API/Structured_clone_algorithm)

## 3. Mô tả schema bằng ý nghĩa, không chỉ bằng kiểu

Một field kiểu `number` vẫn quá mơ hồ: đó là phần trăm, chỉ số, thời gian hay phiên bản? Field `previousLessonId` có thể là `null` không? `reason` là văn bản tùy ý hay một tập giá trị nhỏ? Hãy ghi nghĩa, miền giá trị và cách xử lý phiên bản chưa hiểu.

Trong bài, hai tên sự kiện là:

- `lesson-picker:before-selection-change`: đề nghị đổi lựa chọn.
- `lesson-picker:selection-change`: thông báo lựa chọn đã đổi.

Cả hai dùng các field chung sau:

| Field | Miền giá trị trong bài | Ý nghĩa |
| --- | --- | --- |
| `version` | Số nguyên đúng bằng `1` | Phiên bản schema của payload, không phải revision của state |
| `requestId` | Chuỗi `pick-1`, `pick-2`, ... | Ghép đề nghị với kết quả trong một lần mount bộ chọn |
| `previousLessonId` | `null` hoặc một mã trong catalog | Lựa chọn đã có trước thao tác |
| `lessonId` | Một mã trong catalog | Lựa chọn được đề nghị hoặc đã commit, tùy loại sự kiện |
| `reason` | Chuỗi `apply` | Lý do nghiệp vụ mà bản mẫu hỗ trợ |

Đề nghị có thêm `baseRevision`: revision hiện tại trước thao tác. Thông báo có `revision`: revision mới sau commit. Hai field khác tên để người đọc không phải đoán số đó thuộc trước hay sau.

`requestId` ở đây chỉ hữu ích trong vòng đời của bộ chọn. Tải lại trang có thể bắt đầu lại `pick-1`. Nếu sau này ghép log từ nhiều thành phần, cần một phạm vi định danh bổ sung do ứng dụng thiết kế. Không đổi nghĩa field hiện có thành “mã toàn hệ thống” chỉ vì tên nghe có vẻ đủ rộng.

Chính sách v1 của bài:

- Bỏ payload thiếu field bắt buộc, sai kiểu, sai revision hoặc không có mã bài trong catalog.
- Không tự chuyển `"2"` thành `2`, không coi chuỗi rỗng là chưa chọn.
- Bỏ field bổ sung mà người nhận không dùng. Chỉ dựng lại các field đã biết; không sao chép mù toàn bộ object đầu vào.
- Không xử lý `version: 2` bằng decoder v1. Nếu cần tương thích, thêm một nhánh chuyển đổi rõ ràng có ca thử riêng.

Đây là chính sách dễ dự đoán cho một API nội bộ nhỏ. Một giao diện có yêu cầu khác có thể từ chối cả field lạ, hoặc hỗ trợ một số phiên bản cùng lúc. Điều quan trọng là bên phát và bên nhận thống nhất, không phải chọn cùng một chính sách cho mọi dự án.

### Kiểm tra ở biên không có nghĩa xác nhận quyền

Decoder trả một bản ghi đã kiểm tra hoặc `null`. Nó không chứng minh người gọi được phép thay lựa chọn, không xác nhận dữ liệu tới từ máy chủ và không làm JavaScript cùng trang thành các vùng cách ly.

Các decoder trong ví dụ giả định dữ liệu tích hợp là object thuần do mã ứng dụng hợp tác tạo. Đọc thuộc tính của một object có getter hoặc Proxy có thể chạy mã của object ấy; hàm kiểm tra hình dạng không phải sandbox cho mã đối nghịch. Dữ liệu từ dịch vụ ngoài cần được kiểm tra tại biên dịch vụ thích hợp; các quyết định phân quyền vẫn thuộc nơi có thẩm quyền, không nằm ở tên sự kiện hay `isTrusted`.

## 4. Yêu cầu có thể hủy khác với thông báo đã xảy ra

Cần quyết định ai thực hiện hành động. Trong mẫu, bên phát đề nghị vẫn là bên commit. Một listener chính sách chỉ có quyền từ chối trước commit:

```js
function notifyBeforeChange(target, detail) {
  const request = new CustomEvent(
    "lesson-picker:before-selection-change",
    {
      detail,
      bubbles: true,
      composed: false,
      cancelable: true,
    },
  );

  return target.dispatchEvent(request);
}
```

Boolean trả về của `dispatchEvent()` nói về cờ hủy, không phải việc đã có listener, mọi observer đều thành công hay một yêu cầu mạng đã hoàn tất. Listener được gọi đồng bộ trong lần phân phối này; việc `await` bên trong callback không làm `dispatchEvent()` chờ kết quả Promise. Ngoại lệ ném trong listener được báo theo cơ chế của nền tảng, không phải một kênh trả lỗi nghiệp vụ về caller. [MDN: dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent)

Vì vậy, không dùng mẫu sau cho chính sách cần hỏi máy chủ:

```js
// Minh họa cách nghĩ sai, không phải cơ chế kiểm tra hợp lệ.
async function latePolicy(event) {
  await Promise.resolve();
  event.preventDefault();
}
```

Khi phần chờ tiếp tục, caller có thể đã đọc boolean và commit. Hợp đồng cancelable của bài chỉ cho quyết định **đồng bộ**. Nếu phải kiểm tra bất đồng bộ, hãy để một hàm trả Promise sở hữu toàn bộ thao tác, chờ kết quả rồi mới commit. Sau commit mới phát thông báo cho những nơi cần quan sát. Không lén thay giao thức đồng bộ thành bất đồng bộ mà giữ nguyên ý nghĩa của tên sự kiện.

Một lựa chọn thường rõ hơn:

```js
async function chooseAfterCheck(id, dependencies) {
  const result = await dependencies.check(id);
  if (!result.allowed) return { ok: false, reason: "not-allowed" };

  // dependencies.commit còn phải kiểm tra trạng thái/vòng đời hiện hành.
  return dependencies.commit(id);
}
```

Đoạn này chỉ biểu diễn ranh giới trách nhiệm, không phải implementation Fetch. Khi có nhiều yêu cầu đồng thời, hàm sở hữu commit còn phải quản lý lượt nào được quyền nhận kết quả, việc tháo view, hủy tác vụ và dữ liệu đầu vào thay đổi trong lúc chờ.

Thông báo sau commit là sự thật đã được chủ sở hữu xác lập. Không đặt `cancelable: true` chỉ để “linh hoạt hơn”. Nếu cần hoàn tác, thiết kế một thao tác mới với đầu vào, điều kiện và kết quả riêng; không biến observer thành nơi ngầm quay ngược state đã công bố.

### Sơ đồ của một đề nghị thuộc bộ chọn

```mermaid
flowchart TD
    A["Nhận mã bài được đề nghị"] --> B{"Còn sống, không bận, mã hợp lệ và có thay đổi?"}
    B -->|Không| X["Trả sớm, không tạo đề nghị hoặc thông báo"]
    B -->|Có| C["Giữ changing, dựng proposal phẳng có baseRevision"]
    C --> D["Dispatch đề nghị có thể hủy, listener chạy đồng bộ"]
    D --> E{"Không bị hủy và ngữ cảnh commit còn đúng?"}
    E -->|Không| F["Không commit, không có thông báo thành công"]
    E -->|Có| G["Chủ sở hữu thay state và render đúng một lần"]
    G --> H["Dựng result mới có revision sau commit"]
    H --> J["Dispatch thông báo không thể hủy"]
    J --> K["Observer kiểm tra schema rồi đọc snapshot của lượt"]
    K --> I["Finally của lượt sở hữu nhả changing"]
    F --> I
```

Sơ đồ mô tả đường thông thường của demo, không phải một bảo đảm mọi listener đều chạy thành công. Nhánh trả sớm chưa giữ `changing`, nên không thu hồi quyền của một lượt đang chạy. Sau khi chủ sở hữu đã commit, lỗi ở nơi quan sát không biến kết quả thành “chưa từng xảy ra”; thông báo cũng không làm nhiệm vụ rollback.

## 5. Chọn đường truyền vừa đủ cho người cần nghe

`bubbles`, `composed` và `cancelable` trả lời những câu hỏi khác nhau. Trong hợp đồng của bài, đề nghị và kết quả đều bubble để vùng chứa xử lý chính sách hoặc ghi nhận; chỉ đề nghị cancelable. Cả hai không được thiết kế để đi xuyên một shadow boundary. Các cờ phải được chọn theo API công khai của thành phần, không bật đồng loạt vì nghĩ “thêm khả năng sẽ tốt hơn”. Mô hình phân phối và cờ của Event được định nghĩa trong [WHATWG DOM Standard](https://dom.spec.whatwg.org/#interface-event).

| Quyết định | Điều cần chứng minh trước khi dùng |
| --- | --- |
| Phát trực tiếp trên root | Root đại diện đúng đối tượng nghiệp vụ, không chỉ là nút con tình cờ được bấm |
| Bật bubble | Vùng chứa có lý do hợp lệ để nghe nhiều instance qua một listener |
| Bật composed | Payload là API công khai phù hợp bên ngoài ranh giới thành phần |
| Dùng EventTarget riêng | Không cần đường cây DOM; phụ thuộc giữa nơi nghe và bus được quản lý rõ |
| Nghe ở document | Thực sự cần phạm vi tài liệu, có cleanup và phân biệt instance |

Chỉ phát ra field tối thiểu cần thiết. Không gửi DOM node nội bộ, callback riêng, object tài khoản, token hoặc toàn bộ câu trả lời API để người nhận tự lọc. Payload công khai có thể được listener khác cùng trang đọc; `composed: false` không biến `detail` thành một kho bí mật.

Truyền mã bài thay vì node của thẻ bài còn giúp component thay HTML mà không phá observer. Người nhận cần hiển thị tiêu đề có thể tra catalog thuộc trách nhiệm của mình. Nếu thật sự cần title snapshot để ghi lịch sử, hãy thêm field đó với ngữ nghĩa tại thời điểm phát, không buộc người nhận đọc một node có thể đã thay đổi.

## 6. Ví dụ hoàn chỉnh: bộ chọn bài có hợp đồng hai thời điểm

Tạo một file HTML với toàn bộ nội dung dưới đây. Trang không dùng thư viện, không gọi mạng, không lưu storage. Các mã và tiêu đề là dữ liệu học tập cố định. Mở file bằng trình duyệt hiện đại có `CustomEvent` và `AbortController`.

### Dữ kiện đầu vào và đầu ra nghiệm thu

Catalog có đúng ba mã `dom-intro`, `forms-intro`, `js-intro`; ban đầu chưa chọn bài, revision và sequence bằng 0. Đầu vào là mã trong select và checkbox chính sách thử. Đầu ra cần quan sát riêng gồm dòng state đã commit, kết quả của lần áp dụng, snapshot tại observer và nhật ký giới hạn 30 dòng. Không có dữ liệu mạng, storage hay tiến độ thật.

Một lần đổi được chấp nhận tạo một đề nghị và một thông báo có cùng requestId; lần không đổi không tạo cả hai. Một đề nghị bị từ chối có thể tăng sequence nhưng không tăng revision. Bảng sau mã là tiêu chí đầu-cuối cho đúng một lần tải mới, không phải yêu cầu cộng bộ đếm giữa các ca độc lập.

Bộ chọn sở hữu `state`. Vùng app ngoài bộ chọn có một chính sách minh họa: khi checkbox được bật, từ chối đề nghị chọn `js-intro`. Đây là quy tắc giao diện phục vụ thử nghiệm, không phải xác thực hay phân quyền. Nhật ký chỉ giữ các bản ghi văn bản có giới hạn.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Hợp đồng sự kiện chọn bài</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 2rem auto;
      max-width: 54rem; padding: 0 1rem; }
    section, aside { border: 1px solid #767676; border-radius: .5rem;
      padding: 1rem; margin-block: 1rem; }
    button, select { font: inherit; margin: .3rem; padding: .35rem; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      max-height: 20rem; overflow: auto; background: #f1f3f5;
      padding: .8rem; }
    :focus-visible { outline: 3px solid #005fcc; outline-offset: 3px; }
  </style>
</head>
<body>
<main id="app">
  <h1>Bộ chọn bài có hợp đồng sự kiện</h1>
  <p>Chọn một mã rồi bấm Áp dụng. Không có thao tác gửi dữ liệu ra ngoài.</p>
  <label>
    <input id="block-js" type="checkbox">
    Chính sách thử: tạm không cho chọn bài JavaScript
  </label>

  <section id="picker" aria-labelledby="picker-title">
    <h2 id="picker-title">Chọn bài</h2>
    <label for="candidate">Bài đề nghị</label>
    <select id="candidate">
      <option value="dom-intro">DOM cơ bản</option>
      <option value="forms-intro">Biểu mẫu cơ bản</option>
      <option value="js-intro">JavaScript cơ bản</option>
    </select>
    <button id="apply" type="button">Áp dụng lựa chọn</button>
    <p id="current"></p>
    <p id="outcome" role="status"></p>
  </section>

  <aside aria-labelledby="observer-title">
    <h2 id="observer-title">Nơi quan sát bên ngoài</h2>
    <p id="observed">Chưa nhận thông báo thay đổi.</p>
    <button id="check-shape" type="button">Thử decoder với mẫu sai</button>
    <p id="shape-result" role="status"></p>
    <pre id="log" aria-label="Nhật ký hợp đồng"></pre>
  </aside>
  <button id="dispose" type="button">Gỡ hành vi demo</button>
</main>
<script type="module">
const BEFORE = "lesson-picker:before-selection-change";
const CHANGED = "lesson-picker:selection-change";
const app = document.querySelector("#app");
const picker = document.querySelector("#picker");
const candidate = document.querySelector("#candidate");
const applyButton = document.querySelector("#apply");
const blockJs = document.querySelector("#block-js");
const current = document.querySelector("#current");
const outcome = document.querySelector("#outcome");
const observed = document.querySelector("#observed");
const checkButton = document.querySelector("#check-shape");
const shapeResult = document.querySelector("#shape-result");
const disposeButton = document.querySelector("#dispose");
const log = document.querySelector("#log");

const catalog = new Map([
  ["dom-intro", "DOM cơ bản"],
  ["forms-intro", "Biểu mẫu cơ bản"],
  ["js-intro", "JavaScript cơ bản"],
]);
const listeners = new AbortController();
const lines = [];
let state = Object.freeze({ selectedId: null, revision: 0 });
let sequence = 0;
let changing = false;
let disposed = false;

function writeLog(message) {
  lines.push(message);
  if (lines.length > 30) lines.shift();
  log.textContent = lines.join("\n");
}

function readCommon(value) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    return null;
  }
  const { version, requestId, previousLessonId, lessonId, reason } = value;
  if (version !== 1) return null;
  if (typeof requestId !== "string" || requestId.length > 64 ||
      !/^pick-[1-9]\d*$/.test(requestId)) return null;
  if (previousLessonId !== null && !catalog.has(previousLessonId)) return null;
  if (!catalog.has(lessonId) || reason !== "apply") return null;
  return { version, requestId, previousLessonId, lessonId, reason };
}

function readRequest(value) {
  const common = readCommon(value);
  if (!common) return null;
  const baseRevision = value.baseRevision;
  if (!Number.isSafeInteger(baseRevision) || baseRevision < 0) return null;
  return Object.freeze({ ...common, baseRevision });
}

function readChange(value) {
  const common = readCommon(value);
  if (!common) return null;
  const revision = value.revision;
  if (!Number.isSafeInteger(revision) || revision < 1) return null;
  return Object.freeze({ ...common, revision });
}

function render() {
  const title = state.selectedId === null ? "Chưa chọn" :
    catalog.get(state.selectedId);
  current.textContent = `Hiện tại: ${title}; revision=${state.revision}`;
}

function requestSelection(lessonId) {
  if (disposed) return "Demo đã gỡ.";
  if (changing) return "Đang xử lý một lượt; không nhận lượt lồng nhau.";
  if (!catalog.has(lessonId)) return "Mã bài không thuộc catalog.";
  if (lessonId === state.selectedId) return "Lựa chọn không đổi; không phát thêm.";
  if (state.revision >= Number.MAX_SAFE_INTEGER ||
      sequence >= Number.MAX_SAFE_INTEGER) return "Đã tới giới hạn bộ đếm.";

  changing = true;
  try {
    const proposal = Object.freeze({
      version: 1,
      requestId: `pick-${++sequence}`,
      previousLessonId: state.selectedId,
      lessonId,
      reason: "apply",
      baseRevision: state.revision,
    });
    const request = new CustomEvent(BEFORE, {
      detail: proposal, bubbles: true, composed: false, cancelable: true,
    });
    const notCancelled = picker.dispatchEvent(request);
    if (!notCancelled) return `${proposal.requestId}: bị chính sách từ chối.`;

    // Quyền commit vẫn thuộc thành phần, kể cả khi không có policy listener.
    if (disposed || state.revision !== proposal.baseRevision ||
        state.selectedId !== proposal.previousLessonId) {
      return `${proposal.requestId}: ngữ cảnh không còn hợp lệ.`;
    }
    state = Object.freeze({
      selectedId: proposal.lessonId,
      revision: proposal.baseRevision + 1,
    });
    render();
    const result = Object.freeze({
      version: 1,
      requestId: proposal.requestId,
      previousLessonId: proposal.previousLessonId,
      lessonId: state.selectedId,
      reason: proposal.reason,
      revision: state.revision,
    });
    picker.dispatchEvent(new CustomEvent(CHANGED, {
      detail: result, bubbles: true, composed: false, cancelable: false,
    }));
    return `${proposal.requestId}: đã áp dụng, revision=${state.revision}.`;
  } finally {
    changing = false;
  }
}

function onBefore(event) {
  if (event.target !== picker) return;
  const value = readRequest(event.detail);
  if (!value) {
    event.preventDefault();
    writeLog("Policy: payload đề nghị không đúng v1.");
    return;
  }
  const denied = blockJs.checked && value.lessonId === "js-intro";
  if (denied) event.preventDefault();
  writeLog(`${value.requestId}: trước commit, base=${value.baseRevision}; ` +
    (denied ? "từ chối" : "không từ chối"));
}

function onChanged(event) {
  if (event.target !== picker) return;
  const value = readChange(event.detail);
  if (!value) {
    writeLog("Observer: bỏ payload không đúng v1.");
    return;
  }
  observed.textContent = `Nhận ${value.requestId}: ${value.lessonId}; ` +
    `revision=${value.revision}`;
  writeLog(`${value.requestId}: sau commit, revision=${value.revision}; ` +
    `từ ${value.previousLessonId ?? "chưa chọn"} sang ${value.lessonId}`);
}

function onApply() {
  outcome.textContent = requestSelection(candidate.value);
}

function onCheckShape() {
  const sample = {
    version: 1, requestId: "pick-1", previousLessonId: null,
    lessonId: "dom-intro", reason: "apply", revision: "1",
  };
  const parsed = readChange(sample);
  shapeResult.textContent = parsed === null ?
    "Đã bỏ mẫu: revision là chuỗi, không phải số nguyên. State không đổi." :
    "Mẫu được nhận.";
}

function dispose() {
  if (disposed) return;
  disposed = true;
  listeners.abort();
  applyButton.disabled = true;
  candidate.disabled = true;
  blockJs.disabled = true;
  checkButton.disabled = true;
  disposeButton.disabled = true;
  outcome.textContent = "Đã gỡ hành vi; giữ nguyên lựa chọn và nhật ký.";
}

app.addEventListener(BEFORE, onBefore, { signal: listeners.signal });
app.addEventListener(CHANGED, onChanged, { signal: listeners.signal });
applyButton.addEventListener("click", onApply, { signal: listeners.signal });
checkButton.addEventListener("click", onCheckShape, { signal: listeners.signal });
disposeButton.addEventListener("click", dispose, { signal: listeners.signal });
render();
</script>
</body>
</html>
```

### Đọc kết quả theo hợp đồng

Với một lần tải mới, làm đúng chuỗi sau; không cộng kết quả từ một phiên cũ:

| Thao tác | Trạng thái bộ chọn | Tín hiệu nhìn thấy |
| --- | --- | --- |
| Vừa mở | Chưa chọn, revision 0 | Không có thay đổi được phát chỉ vì render ban đầu |
| Áp dụng DOM | DOM, revision 1 | `pick-1` trước commit rồi `pick-1` sau commit |
| Áp dụng DOM lần nữa | DOM, revision 1 | Không phát, không tăng sequence |
| Bật chặn JavaScript rồi áp dụng JavaScript | Vẫn DOM, revision 1 | `pick-2` trước commit bị từ chối; không có `pick-2` sau commit |
| Áp dụng Biểu mẫu | Biểu mẫu, revision 2 | `pick-3` trước commit, sau đó kết quả revision 2 |
| Thử decoder với mẫu sai | Vẫn Biểu mẫu, revision 2 | Chỉ báo đã bỏ mẫu sai; không phát một thông báo thay đổi giả |
| Gỡ hành vi | Giữ state và nhật ký hiện có | Không còn listener do demo đăng ký |

Chú ý revision chỉ tăng khi commit, còn requestId tăng cho mỗi **đề nghị thực sự được tạo**, kể cả đề nghị bị từ chối. Không suy revision từ số đuôi của requestId.

Demo không tự đồng bộ select về lựa chọn đã commit sau khi bị từ chối. Select thể hiện **bài đang đề nghị**; dòng “Hiện tại” thể hiện **bài đã chọn**. Hai khái niệm được giữ riêng để người học nhìn rõ tác động của policy. Một sản phẩm thật có thể chọn phục hồi điều khiển hoặc đánh dấu thay đổi chưa áp dụng, miễn là không báo sai state đã được chấp nhận.

### Hai biên cần nghiệm thu riêng

**Không thay đổi:** sau khi DOM đã là lựa chọn hiện tại, áp dụng DOM thêm lần nữa phải giữ revision, sequence và số dòng log. Hàm vẫn có thể trả một thông báo cho nút điều khiển; đó không phải một sự kiện “state vừa đổi”.

**Từ chối rồi thử một đề nghị mới:** tải lại, bật chặn và đề nghị JavaScript. State vẫn chưa chọn ở revision 0; chỉ có log trước commit của `pick-1`. Tắt chặn rồi áp dụng JavaScript lần nữa tạo `pick-2`, commit revision 1 và có thông báo kết quả. Không dùng lại proposal hoặc requestId cũ để mô tả một thao tác mới.

### Những quyết định giữ cho ví dụ có thể tích hợp

**Một chủ sở hữu commit.** Vùng app chỉ hủy đề nghị; nó không gán state. Observer chỉ công bố bản ghi đã nhận; nó không tăng revision. Nếu cả ba listener tự sửa cùng một model, việc có nhiều nơi nghe sẽ trở thành nhiều nơi quyết định một lần đổi.

**Dựng snapshot mới ở mỗi thời điểm.** Payload kết quả không phải proposal được thêm field tại chỗ. Nó là object riêng, có revision mới và không chứa baseRevision. Người giữ proposal vẫn giữ đúng dữ kiện đề nghị, kể cả sau commit.

**Không dựa vào thứ tự observer để tính nghiệp vụ.** State và vùng hiển thị chính được cập nhật trước thông báo. Nếu observer sau này hỏng, chủ sở hữu không báo rằng state chưa đổi. Muốn đảm bảo tất cả bước phải thành công cùng nhau thì cần một thiết kế thao tác có kết quả rõ, không dùng một chùm thông báo như giao dịch nhiều bên.

**Chặn đề nghị lồng nhau.** `dispatchEvent()` gọi listener trước khi trả về, nên listener có thể gọi lại API thành phần nếu API ấy được công bố. Cờ `changing` đặt ra chính sách đơn giản: không nhận yêu cầu lồng nhau trong cùng thao tác. Đây là chính sách của bài, không phải bảo đảm EventTarget tự cung cấp. Khi cần xếp yêu cầu tiếp theo, hãy thiết kế hàng đợi và điều kiện kết thúc rõ ràng, không xếp vô hạn từ mọi observer.

**Cleanup thuộc một lần gắn.** AbortController gom đăng ký của chính demo. Tắt nút chỉ là phản hồi giao diện; lệnh `abort()` mới là đường thu hồi nhóm listener trong ví dụ. Nếu thêm timer, Fetch hoặc tác vụ riêng, phải dọn các tài nguyên đó theo hợp đồng của chúng; signal của listener không tự bao trùm mọi công việc phát sinh.

## 7. Thử hợp đồng bằng ca độc lập thay vì chỉ nhìn màn hình cuối

Một UI cuối cùng hiện đúng tên bài chưa đủ chứng minh hợp đồng đúng. Hãy kiểm tra cả tín hiệu không được phép xuất hiện.

### Ca A: không thay đổi thì không phát

Tải lại demo. Áp dụng DOM một lần, ghi số dòng nhật ký, rồi áp dụng DOM thêm ba lần. Revision vẫn là 1; nhật ký không tăng. Nếu hệ thống muốn phát tín hiệu “người dùng áp dụng lại”, dùng một ý nghĩa khác, không giả làm state đã thay đổi.

### Ca B: từ chối không tạo kết quả thành công

Tải lại demo, bật chặn JavaScript ngay rồi áp dụng JavaScript. Lựa chọn vẫn là `null`, revision 0. Nhật ký có đề nghị `pick-1` nhưng không có kết quả. Bỏ chặn rồi áp dụng lại: kết quả là `pick-2`, revision 1. Đây là hai lượt khác nhau, không phải một đề nghị được sống lại.

### Ca C: payload sai kiểu bị bỏ mà không đổi state

Tải lại, bấm thử decoder. Dòng trạng thái báo bỏ mẫu có revision là chuỗi. Đây là kiểm tra trực tiếp decoder với dữ liệu giả lập, **không phát sự kiện cùng tên để giả rằng bộ chọn đã commit**. Nếu cần kiểm thử listener, tạo fixture tách biệt, đăng ký observer và cung cấp payload chuẩn/sai trên fixture đó; không làm lẫn vào nhật ký nghiệp vụ thật.

### Ca D: snapshot không đổi theo state mới

Trong một bản thử riêng, thêm một biến `firstResult = null` trong cùng module và ở đầu nhánh nhận payload hợp lệ của `onChanged` thêm:

```js
if (firstResult === null) firstResult = value;
```

Sau hai lượt chọn DOM rồi Biểu mẫu, quan sát `firstResult.lessonId` vẫn là `dom-intro`, revision vẫn 1. `value` do decoder dựng lại bằng các field primitive. Không kiểm tra bằng cách mở chậm một object Event trong Console rồi coi những gì DevTools hiện là ảnh chụp lịch sử.

### Ca E: vắng listener chính sách không đồng nghĩa đã được kiểm tra bên ngoài

Trong một bản demo mới chỉ dành cho ca này, bỏ đăng ký `onBefore` rồi bật checkbox và chọn JavaScript. Bộ chọn vẫn kiểm tra catalog và chấp nhận lựa chọn. Checkbox không còn tác dụng vì nơi thực thi policy đã bị bỏ.

Kết luận cần rút ra không phải “đây là cách cho phép một hành động”, mà là **sự vắng mặt của một lời từ chối không chứng minh một chính sách bắt buộc đã chạy**. Với ràng buộc bắt buộc, đặt kiểm tra trong đường lệnh được chủ sở hữu đảm bảo thực thi; không giao việc đó cho một listener có thể chưa được mount.

### Ca F: phiên bản mới không được suy đoán thành phiên bản cũ

Chạy decoder trên một fixture riêng có payload đầy đủ nhưng `version: 2`. Kết quả phải là `null`. Sau đó thử `version: 1` với một field bổ sung không dùng: decoder v1 của bài vẫn nhận và không đưa field ấy vào snapshot trả về. Hai kết quả này đến từ hai chính sách tương thích khác nhau đã được công bố, không phải kiểm tra tùy hứng.

Các ca kiểm thử logic không thay thế thử tích hợp trong trình duyệt: cần dùng thao tác bàn phím, kiểm tra đường bubble thực, phản hồi trạng thái và cleanup khi thành phần bị tháo. Không dùng một sự kiện tổng hợp thành công làm bằng chứng cho mọi hành vi native của điều khiển.

## 8. Khi hợp đồng lớn lên: phiên bản, nhiều nơi nhận và công việc đến muộn

### Thêm dữ liệu mà không làm người nhận đoán lại nghĩa

Nếu chỉ cần thêm `sourceView` tùy chọn, phải nêu rõ giá trị khi field vắng và người nhận cũ có được bỏ qua hay không. Nếu đổi `lessonId` từ chuỗi thành object, đó không còn là mở rộng vô hại đối với decoder hiện tại.

Một lộ trình thực tế cho một nhóm nhỏ:

1. Viết schema và ca nhận/từ chối cho v1 trước.
2. Xác định chỗ chuyển đổi ở biên khi có v2, không nhét các phép đoán vào mọi observer.
3. Giữ hai phiên bản có ý nghĩa rõ trong thời gian chuyển tiếp nếu thật sự cần.
4. Gỡ nhánh cũ khi các nơi dùng đã chuyển xong theo bằng chứng kiểm thử.

Không mặc định phát cả hai tên sự kiện cho cùng thay đổi nếu một consumer có thể nghe cả hai rồi cộng đếm hai lần. Cần quy tắc migration, không chỉ một dòng comment “hỗ trợ tương thích”.

### Observer bắt đầu async phải giữ đúng dữ kiện và vòng đời của nó

Giả sử vùng xem trước nhận mã bài rồi tải thêm một mô tả. Nó nên lấy snapshot mã bài và revision ngay trong callback. Trước khi nhận kết quả phải biết mình còn là vùng xem trước hiện hành và lượt đọc đó còn được chấp nhận.

Payload không phải một cách giải quyết race condition. Có revision giúp so sánh, nhưng phải thống nhất phạm vi: revision của bộ chọn A không so sánh được với revision của bộ chọn B. Đổi lựa chọn, tháo view hay lỗi mạng đều cần chính sách riêng của observer. Không lưu Event để sau `await` mới hỏi `currentTarget` rồi tìm lại dữ liệu mà callback ban đầu đã biết.

Nếu app cần trạng thái hiện tại khi mount một observer mới, nên có đường đọc snapshot hiện tại hoặc truyền trạng thái ban đầu lúc mount. Event trước đó đã phát không tự được giao lại. Đừng phát lại một thông báo cũ chỉ để “đánh thức” observer mới nếu tên của nó khẳng định một thay đổi mới vừa xảy ra.

### Kênh trong cùng trang không phải kênh qua Worker hoặc cửa sổ khác

`CustomEvent.detail` trong các ví dụ là dữ liệu giữa mã cùng trang. Chuyển công việc sang Worker hay iframe dùng cơ chế giao tiếp riêng; không mặc định cùng identity object, cùng cách clone hay cùng phạm vi listener. Khi đổi kênh, kiểm tra lại schema, lỗi truyền dữ liệu và chủ sở hữu kết quả. Một giao diện payload nhỏ giúp chuyển đổi dễ hơn nhưng không thay thế thiết kế kênh mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Thêm observer làm kết quả lựa chọn đổi | Observer sửa model hoặc payload chung; kết quả phụ thuộc nơi nghe nào chạy trước | Giữ commit trong bộ chọn, phát một snapshot mới và không cho observer sửa state |
| Một field lúc là chuỗi, lúc là object | Schema đổi nghĩa nhưng người nhận vẫn dùng decoder cũ; phép đọc có thể sai hoặc bị bỏ | Chốt miền giá trị; thêm chuyển đổi có chủ đích hoặc phiên bản mới, kiểm thử cả vắng và sai field |
| UI báo thành công trước khi kiểm tra async xong | Caller coi boolean dispatch là kết quả Promise; thao tác đã commit trước quyết định kiểm tra | Để hàm async sở hữu chờ và kiểm tra ngữ cảnh rồi commit, sau đó mới thông báo |
| Chính sách tùy chọn chỉ có tác dụng ở một số nơi mount | Listener không tồn tại hoặc nghe sai root; không bị hủy không chứng minh kiểm tra bắt buộc đã chạy | Kiểm tra dependency khi tích hợp; đặt điều kiện bắt buộc trong đường lệnh do chủ sở hữu đảm bảo |
| Thêm component làm nhật ký nhân đôi | Listener quá rộng không lọc instance hoặc không được gỡ; một commit bị nhận như nhiều commit | Thu hẹp root, lọc nguồn theo hợp đồng và abort đúng nhóm khi tháo observer |
| Nhật ký cũ đổi theo lựa chọn mới | Lưu model hoặc object lồng dùng chung thay vì dữ kiện tại thời điểm phát | Dựng bản ghi primitive mới; kiểm chứng cả mã bài và revision sau khi model đổi |
| Nghe thông báo rồi phát lại cùng nghĩa vô điều kiện | Nơi quan sát tự tạo vòng phản hồi hoặc đếm lại một thay đổi | Chọn một chủ sở hữu phát cho một commit; dùng đường đọc snapshot riêng để khởi tạo |
| Người nhận cần selector riêng của người phát | Payload thiếu dữ liệu nghiệp vụ nên consumer phụ thuộc DOM nội bộ, dễ hỏng khi đổi markup | Công bố mã và dữ kiện tối thiểu cần dùng; không gửi node, callback, token hay toàn bộ model |

Không giải quyết tất cả bằng `stopPropagation()`. Một sự kiện không tới observer khác không có nghĩa hợp đồng đã tốt hơn. Cũng không gọi `preventDefault()` trên mọi notification để biểu thị “đã xử lý”; đã nhận và yêu cầu hủy là hai nghĩa khác nhau.

## Bài thực hành

Các bài dưới đây độc lập. Dùng bản demo mới hoặc fixture mới cho từng bài, không mang revision và sequence từ bài trước sang bài sau.

### Bài 1: viết hợp đồng trước implementation

Một bộ lọc danh sách cần thông báo giá trị tìm kiếm đã áp dụng. Dữ liệu là chuỗi truy vấn dài tối đa 80 ký tự, một trạng thái chỉ xem bài đang học và revision bắt đầu từ 0. Trạng thái ban đầu là truy vấn rỗng, chỉ xem bài đang học bằng false; lần áp dụng đầu giữ cả hai giá trị ấy. Chỉ thông báo khi bộ lọc thật sự đổi. Không có bước từ chối bên ngoài.

Hãy chọn tên, nguồn phát, ba cờ Event và schema. Nêu giá trị đầu ra sau một lần áp dụng chuỗi rỗng ở trạng thái ban đầu, rồi sau khi áp dụng `DOM`. Phân biệt dữ liệu biểu mẫu đang gõ với bộ lọc đã áp dụng. Không thêm sự kiện cancelable nếu không có chủ thể nào được giao quyền từ chối.

### Bài 2: tìm lỗi chia sẻ tham chiếu

Cho một component phát `detail: state`, trong đó state có `selectedId` và `meta.revision`. Observer giữ `detail` làm lịch sử. Sau đó component đổi cả hai field.

Giải thích vì sao lịch sử không còn là snapshot; đề xuất payload phẳng thay thế và chỉ ra vì sao `Object.freeze({ ...state })` chưa tự giải quyết field `meta` đang dùng chung. Đầu ra phải có một phép kiểm chứng cho cả mã bài và revision cũ, không chỉ cho identity của object ngoài.

### Bài 3: xác định giới hạn của hủy đồng bộ

Fixture có một EventTarget riêng, một đề nghị cancelable và listener async chờ một Promise đã resolve rồi mới gọi `preventDefault()`. Caller đọc boolean ngay khi `dispatchEvent()` trở về và quyết định commit lúc đó.

Viết thứ tự các mốc: vào listener, trả khỏi dispatch, quyết định của caller, phần tiếp tục sau await. Đề xuất một thiết kế hàm trả Promise khi điều kiện bắt buộc phải kiểm tra async. Không đánh đồng cờ Event có thể được đọc về sau với quyết định caller đã thực hiện trước đó.

### Bài 4: tách hai instance và một observer mới

Trang có bộ chọn A revision 5 và bộ chọn B revision 2. Một vùng xem trước mới mount chỉ phục vụ A. Nó cần trạng thái hiện tại và sau đó theo dõi thay đổi của A.

Nêu đường lấy snapshot ban đầu, nơi đăng ký listener, cách định danh phạm vi và điểm cleanup. Không so sánh revision 5 của A với revision 2 của B để quyết định dữ liệu nào “mới hơn”. Giải thích vì sao phát lại thông báo thay đổi lịch sử của A không phải lựa chọn mặc định cho việc khởi tạo observer.

Tự đối chiếu bằng câu hỏi: một người chỉ đọc hợp đồng của bạn có dự đoán được khi nào không có event, khi nào có một event và khi nào thao tác không được commit hay không? Nếu câu trả lời vẫn phụ thuộc vào thứ tự các observer tình cờ được đăng ký, hợp đồng chưa tách rõ trách nhiệm.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Đáp án 1. Hợp đồng bộ lọc đã áp dụng

Có thể chọn tên `lesson-filter:applied-change`, phát từ root của đúng bộ lọc. Chọn `bubbles: true` nếu vùng chứa cần quan sát nhiều bộ lọc, `composed: false` trong phạm vi không công bố qua shadow boundary, `cancelable: false` vì đây là kết quả đã áp dụng và không có quyền từ chối bên ngoài.

Schema v1 có `version: 1`, `query` là chuỗi không quá 80 ký tự, `onlyLearning` là boolean và `revision` là số nguyên an toàn. Hợp đồng này so sánh nguyên chuỗi, không tự thêm trim; nếu sản phẩm muốn chuẩn hóa thì phải quy định trước khi so sánh. Model ban đầu chứa query rỗng, onlyLearning false, revision 0. Thông báo chỉ được phát sau một thay đổi, nên revision của **payload thông báo** bắt đầu từ 1; đường đọc snapshot hiện tại vẫn có thể trả revision 0.

| Bước trong chuỗi riêng của bài 1 | State sau áp dụng | Số thông báo mới |
| --- | --- | --- |
| Áp dụng query rỗng, false ở ban đầu | Query rỗng, false, revision 0 | 0 |
| Tiếp đó áp dụng DOM, false | Query DOM, false, revision 1 | 1, với đúng snapshot này |
| Áp dụng DOM, false lần nữa | Vẫn revision 1 | 0 |

Giá trị đang gõ thuộc draft của form, không phải state bộ lọc đã áp dụng. Người nhận không phải đoán từ sự kiện input xem bộ lọc đã được chấp nhận hay chưa. Không cần một đề nghị cancelable cho yêu cầu chỉ công bố kết quả.

### Đáp án 2. Giữ giá trị lịch sử thay vì giữ model

Nếu `detail === state`, cả field selectedId và object meta đều còn thuộc model sống. Freeze một bản sao ngoài không sao chép meta, nên meta.revision vẫn có thể đổi theo state. Một snapshot phẳng tách cả hai giá trị tại thời điểm phát giải quyết đúng yêu cầu này.

```js
const stateForTest = {
  selectedId: "dom-intro",
  meta: { revision: 3 },
};
const shallow = Object.freeze({ ...stateForTest });
const snapshot = Object.freeze({
  version: 1,
  lessonId: stateForTest.selectedId,
  revision: stateForTest.meta.revision,
});

stateForTest.selectedId = "forms-intro";
stateForTest.meta.revision = 4;

console.assert(shallow.meta === stateForTest.meta);
console.assert(shallow.meta.revision === 4);
console.assert(snapshot.lessonId === "dom-intro");
console.assert(snapshot.revision === 3);
```

Hai assert cuối kiểm chứng **giá trị**, không chỉ identity của vỏ object. Với cấu trúc thực sự cần lồng, phải chọn clone và chính sách sửa có chủ đích; freeze nông không tự biến một cây dữ liệu chung thành bản ghi bất biến.

### Đáp án 3. Giữ quyết định async trong thao tác có kết quả

Trong fixture của đề, thứ tự là:

1. Listener bắt đầu và chạy đến await.
2. `dispatchEvent()` trả về true vì lúc này chưa có ai đặt cờ hủy.
3. Caller đọc true và thực hiện quyết định commit đồng bộ.
4. Sau khi stack hiện tại kết thúc, phần tiếp tục sau await mới gọi preventDefault.

Cờ của Event có thể thành true ở bước 4, nhưng không quay ngược boolean đã đọc hoặc commit đã xảy ra. Đó là lý do fixture này chứng minh **giới hạn của giao thức**, không phải một cách viết policy async đúng.

Nếu kiểm tra là bắt buộc, chọn hàm `chooseAfterCheck(id, dependencies)` trả Promise như phần 4: chờ kết quả kiểm tra, từ chối bằng kết quả rõ ràng nếu không đạt; khi đạt vẫn xét lại phiên hiện hành, input và quyền commit. Nếu view đã tháo hoặc lượt mới thay lượt cũ thì trả kết quả đã hết hiệu lực, không commit. Chỉ chủ sở hữu sau commit mới phát notification. Cần ca thử kiểm tra chậm, từ chối, lỗi và tháo view trong lúc chờ; một listener trả Promise không đáp ứng hợp đồng ấy.

### Đáp án 4. Mount một observer của A, không ghép đồng hồ của A với B

Định danh instance bằng object root A hoặc một API được truyền riêng cho A. Đăng ký listener trên root ấy và lọc `event.target === rootA` theo hợp đồng của mẫu; nếu mở rộng tới thành phần lồng hoặc shadow root thì cập nhật hợp đồng nguồn phát, không tự nới điều kiện.

Trong một lượt mount đồng bộ, gắn listener rồi đọc snapshot hiện tại qua getter của A hoặc dữ liệu khởi tạo do chủ sở hữu truyền. Không await giữa hai bước. Render snapshot A revision 5 như **trạng thái ban đầu**, không ghi nó như commit mới. Getter phải trả dữ liệu hiện tại đã tách khỏi model; schema snapshot ban đầu được định nghĩa riêng vì nó không cần requestId của một đề nghị cũ.

Sau đó chỉ nhận các thay đổi của A. Revision 2 của B không thấp hơn revision 5 của A theo nghĩa thời gian toàn trang: mỗi số thuộc một bộ đếm riêng. Nếu observer tải thêm dữ liệu async, giữ snapshot mã bài và token của lần mount/lần tải, bỏ kết quả cũ trước khi render. Khi tháo, abort listener của observer, thu hồi token và dọn công việc mà observer đã tạo.

Điều kiện đạt: mount chỉ hiển thị A hiện tại, không tăng revision của A; một thay đổi của B không đổi vùng xem trước; một thay đổi hợp lệ của A cập nhật một lần; sau cleanup không có cập nhật đến muộn. Phát lại thông báo lịch sử để khởi tạo sẽ mô tả sai rằng có một thay đổi mới, đồng thời có thể đánh thức consumer khác ngoài observer vừa mount.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao tên có tiền tố `before-` không đủ để tạo quyền từ chối? Ai phải tôn trọng cờ hủy?
2. `version`, `requestId` và `revision` của demo trả lời ba câu hỏi nào? Vì sao suffix của requestId không cho biết revision?
3. Readonly của thuộc tính detail, freeze của payload và clone dữ liệu khác nhau ở đâu?
4. Decoder v1 nên xử lý một field phụ chưa dùng và một payload version 2 như thế nào trong chính sách bài này? Vì sao không ép chuỗi số thành số?
5. Nếu một observer ném lỗi sau commit, có nên báo lựa chọn chưa xảy ra hoặc cố hủy notification không? Khi nào cần một giao thức khác?
6. Vì sao `composed: false`, kiểm tra schema hoặc `isTrusted` đều không thay thế quyết định quyền truy cập dữ liệu?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Tiền tố chỉ là quy ước ngữ nghĩa. Bên phát phải tạo event cancelable và đọc cờ/kết quả dispatch **trước commit**; listener quyết định đồng bộ. Nếu caller bỏ qua kết quả, tên event không tự ngăn nghiệp vụ.
2. Version xác định schema; requestId ghép một đề nghị với kết quả trong cùng lần mount; revision đếm state đã commit. Đề nghị bị từ chối tăng sequence nhưng không tăng revision, nên hai số không có phép ánh xạ bằng suffix.
3. Readonly không cho thay thuộc tính detail theo cách gán thông thường, nhưng object nó trỏ tới vẫn có thể đổi. Freeze khóa object được đưa vào và chỉ nông; clone tách dữ liệu được hỗ trợ thành bản sao nhưng không tự khóa bản sao. Snapshot primitive mới cộng freeze phù hợp payload nhỏ của demo.
4. Decoder v1 bỏ field phụ bằng cách chỉ dựng lại field đã biết, nhưng trả null cho version 2. Đây là chính sách đã công bố, không phải quy tắc bắt buộc của mọi schema. Ép kiểu ngầm che việc bên phát đã sai hợp đồng; từ chối rõ cho phép sửa ở đúng biên.
5. Không. Commit thuộc chủ sở hữu đã xảy ra; notification không thể hủy và không phải giao dịch nhiều observer. Nếu kết quả nhiều bước phải cùng thành công, thiết kế thao tác phối hợp có kết quả/lỗi và đường khôi phục rõ, rồi công bố sự thật đã xác lập.
6. Composed chỉ chọn đường sự kiện; schema chỉ kiểm tra hình dạng và miền dữ liệu; isTrusted nói về nguồn phát theo nền tảng. Không cái nào tạo một ranh giới phân quyền giữa mã cùng trang. Không đặt bí mật vào payload; kiểm tra quyền ở nơi có thẩm quyền và không coi một listener tùy chọn là bảo đảm bắt buộc.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng nêu rõ event là đề nghị hay kết quả, thời điểm phát và một chủ sở hữu commit.
- [ ] Tên, root phát và cờ bubbles/composed/cancelable khớp thiết kế, không bật cờ theo thói quen.
- [ ] Schema định nghĩa kiểu, miền giá trị, null, phiên bản và cách xử lý field bổ sung.
- [ ] Mỗi lượt tạo Event mới và payload mới; requestId không bị diễn dịch thành revision toàn hệ thống.
- [ ] Payload chỉ có dữ liệu cần dùng; không chứa model sống, node riêng, callback hay bí mật.
- [ ] Thử giữ snapshot rồi đổi model; cả mã bài lẫn revision lịch sử vẫn giữ đúng giá trị.
- [ ] Thử chọn lại cùng bài: không có event, revision, sequence hoặc log thay đổi thừa.
- [ ] Thử từ chối rồi đề nghị mới: không có notification giả, revision chỉ tăng khi commit.
- [ ] Thử sai kiểu, mã ngoài catalog và version chưa hỗ trợ: bị bỏ theo chính sách, không ép kiểu.
- [ ] Ràng buộc bắt buộc nằm trong đường lệnh được đảm bảo; boolean dispatch không được coi là kết quả async.
- [ ] Observer mới có snapshot ban đầu riêng, listener đúng instance và cleanup công việc của nó.
- [ ] Thử thao tác bàn phím, vùng trạng thái, nhật ký giới hạn và gỡ demo trong trình duyệt; ghi rõ phần nào mới chỉ kiểm tra logic.

## Kết luận

Thiết kế sự kiện là thiết kế một giao diện giữa những nơi có vòng đời và trách nhiệm khác nhau. Bắt đầu từ nghĩa của tín hiệu, chủ sở hữu commit và thời điểm dữ liệu có giá trị. Sau đó mới chọn tên, đường truyền và các field của `detail`.

Với một thay đổi nhỏ, snapshot phẳng, decoder rõ ràng và một chủ sở hữu thường dễ hiểu hơn một object model lớn được chia sẻ cho mọi listener. Nếu cần một kết quả bắt buộc hoặc công việc async phải hoàn tất, hãy biểu đạt điều đó bằng một thao tác có kết quả rõ; dùng thông báo sự kiện để công bố điều đã xảy ra, không để mọi nơi đoán điều gì có thể đã xảy ra.

## Tài liệu tham khảo

- [WHATWG DOM Standard: CustomEvent](https://dom.spec.whatwg.org/#interface-customevent): giao diện chuẩn của CustomEvent và dữ liệu detail.
- [WHATWG DOM Standard: Event](https://dom.spec.whatwg.org/#interface-event): cờ Event và ranh giới ý nghĩa của phân phối/hủy.
- [MDN: CustomEvent()](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/CustomEvent): khởi tạo, tên sự kiện và giá trị detail mặc định.
- [MDN: CustomEvent.detail](https://developer.mozilla.org/en-US/docs/Web/API/CustomEvent/detail): đọc dữ liệu đã gắn vào sự kiện, không đồng nhất readonly với bất biến sâu.
- [MDN: EventTarget.dispatchEvent()](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/dispatchEvent): đồng bộ, boolean cờ hủy và cách báo ngoại lệ của listener.
- [MDN: Object.freeze()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): giới hạn freeze nông và quan hệ với object gốc.
- [MDN: Window.structuredClone()](https://developer.mozilla.org/en-US/docs/Web/API/Window/structuredClone): bản sao theo thuật toán structured clone, khác việc freeze dữ liệu.
- [MDN: Structured clone algorithm](https://developer.mozilla.org/en-US/docs/Web/API/Web_Workers_API/Structured_clone_algorithm): loại dữ liệu và thông tin không được sao chép như một object thông thường.
