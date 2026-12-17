# Dùng formdata event để bổ sung dữ liệu trước khi gửi

> **Trọng tâm bài học:** Dùng formdata để bổ sung đúng danh sách entry của lượt dựng, rồi kiểm tra đầu ra trước khi công bố snapshot. **Nguyên tắc cốt lõi:** Sửa dữ liệu được giao theo hợp đồng tên và số lượng rõ ràng, hoàn tất đồng bộ và không nhầm việc dựng dữ liệu với việc gửi hay được chấp nhận.

## Mục tiêu học tập

- Xác định lúc constructor nhận form kích hoạt formdata, kể cả khi không có submit.
- Phân biệt property formData chỉ đọc với đối tượng có entry vẫn sửa được.
- Chọn set, append, delete và getAll theo cardinality và thứ tự của hợp đồng.
- Thiết kế helper gọi lặp ổn định với context được chụp cho một thao tác.
- Xử lý lỗi quy tắc, tái nhập và đầu ra bị sửa sau callback của mình.
- Kiểm chứng snapshot, bộ đếm và cleanup bằng các ca độc lập trong phạm vi form được giao.

Một biểu mẫu chọn bài học đã có các control cho mã bài, cách đọc và các phần muốn xem. Ngoài các lựa chọn ấy, ứng dụng còn cần ghi phiên bản hợp đồng dữ liệu, ngôn ngữ giao diện và lựa chọn có kèm hướng dẫn hay không. Không nhất thiết phải tạo thêm một loạt hidden input rồi liên tục đồng bộ chúng với state JavaScript.

`formdata` cung cấp một điểm chỉnh **danh sách dữ liệu vừa được dựng**. Đây không phải thông báo “máy chủ đã nhận”, cũng không phải một bộ gửi mạng. Bài này dùng chính điểm chỉnh đó để tạo các snapshot cục bộ, quan sát đầu ra và hiểu ranh giới trách nhiệm trước khi ghép vào một luồng gửi thật.

Bạn cần biết cách lấy một `HTMLFormElement`, nghe sự kiện và đọc các cặp bằng `FormData`. Tất cả dữ kiện trong ví dụ là mã bài học cố định. Không nhập dữ liệu cá nhân, không mở tệp, không lưu trình duyệt và không truyền thông tin đi đâu.

## 1. Đặt formdata vào đúng đường dữ liệu

Hãy chia một lần xử lý thành bốn câu hỏi:

1. Những control nào đóng góp vào danh sách ban đầu?
2. Ứng dụng muốn chỉnh chính danh sách đó theo hợp đồng nào?
3. Bên gọi có chấp nhận đầu ra cuối cùng để thực hiện công việc tiếp không?
4. Nếu có gửi, kết quả gửi được xác nhận ở đâu?

`formdata` phục vụ câu hỏi thứ hai. Hai sự kiện có tên gần nhau nhưng trả lời những việc khác nhau:

| Điểm quan sát | Câu hỏi phù hợp | Điều không được suy ra |
| --- | --- | --- |
| `input`, `change` | Control vừa được biên tập hoặc xác nhận lựa chọn ra sao? | Một payload mới đã được dựng |
| `submit` | Một lượt gửi form đang được đề nghị, với ngữ cảnh submitter nào? | Dữ liệu đã đi qua mạng thành công |
| `formdata` | Danh sách entry vừa dựng cần được bổ sung, thay hoặc loại tên nào? | Người dùng vừa bấm nút gửi, hoặc một yêu cầu mạng chắc chắn tồn tại |
| Kết quả của tầng gửi | Đường truyền và giao thức ứng dụng đã trả lời gì? | Giao diện hiện tại vẫn thuộc lượt đã gửi |

Điều dễ gây ngạc nhiên là **chỉ dựng dữ liệu để xem cũng có thể chạy handler `formdata`**. Đừng đặt tác dụng phụ không liên quan, chẳng hạn tự gửi tiếp, tự điều hướng hay đánh dấu “đã hoàn tất”, vào handler này.

Theo [MDN về `formdata`](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/formdata_event), sự kiện gắn với việc dựng entry list và được kích hoạt cả qua constructor nhận form. Vì vậy một công cụ xem trước, một bài kiểm thử và một luồng gửi đều có thể chạm cùng điểm mở rộng.

Ví dụ này chỉ cung cấp các nút `type="button"`. Chúng dựng dữ liệu, không đề nghị gửi form. Không có `fetch`, `XMLHttpRequest` hay một hàm gửi ngầm.

## 2. Sửa đối tượng được giao, không dựng lại cùng form trong handler

Hợp đồng nhỏ nhất có thể viết như sau:

```js
function addContractFields(data, locale) {
  data.set("schema", "reading-plan/v1");
  data.set("locale", locale);
}

const form = document.querySelector("#reading-plan");

function onFormData(event) {
  if (event.target !== form) return;
  addContractFields(event.formData, "vi");
}

form.addEventListener("formdata", onFormData);
const payload = new FormData(form);

// Các thay đổi đồng bộ của handler đã có trong dữ liệu trả về.
console.log(payload.get("schema")); // reading-plan/v1

// Khi chủ sở hữu kết thúc view:
form.removeEventListener("formdata", onFormData);
```

Đoạn ngắn giả định form đã tồn tại. Nó minh họa giao diện, chưa có giải mã cấu trúc, xử lý lỗi hay UI hoàn chỉnh như phần thực hành bên dưới.

### Readonly không có nghĩa nội dung FormData bị đóng băng

`event.formData` là property chỉ đọc: không dùng phép gán property để thay nó bằng một đối tượng mới. Nhưng đối tượng nhận được vẫn cung cấp các phương thức sửa entry như `set`, `append`, `delete`. Tài liệu [FormDataEvent.formData](https://developer.mozilla.org/en-US/docs/Web/API/FormDataEvent/formData) phân biệt giá trị property với các thao tác trên dữ liệu.

Một cách nghĩ hữu ích là “mình được giao quyền chỉnh danh sách của lượt này”, không phải “mình được giao quyền thay mọi state của form”. Handler nhận `data`, tính từ context đã rõ rồi sửa `data`; không cần truy tìm thêm dữ liệu ở ngoài phạm vi bài.

### Nội dung truyền sang kết quả không đòi hai object cùng danh tính

Đừng kiểm tra `event.formData === payload` làm tiêu chí thành công. Ở thời điểm callback chạy, phép gán `payload` phía ngoài còn chưa hoàn tất. Hợp đồng cần kiểm chứng là **entry sau chỉnh xuất hiện trong kết quả constructor**, không phải giữ một tham chiếu Event để so danh tính về sau.

[Thuật toán dựng entry list trong HTML Standard](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list) mô tả việc giao dữ liệu cho sự kiện rồi trả bản sao danh sách. Cách viết vững là hoàn tất sửa trong callback và chỉ giữ một snapshot thuần khi cần lịch sử.

### Không gọi new FormData(form) từ chính formdata của form đó

Khi đang xử lý entry list của một form, hãy dùng `event.formData`. Việc lại dựng từ cùng form là tái nhập vào một thao tác chưa kết thúc, không phải cách “lấy bản mới nhất” hợp lệ.

Thuật toán constructor trong [XMLHttpRequest Standard](https://xhr.spec.whatwg.org/#dom-formdata) có đường báo `InvalidStateError` khi việc dựng danh sách không thể bắt đầu do trạng thái đang xây dựng. Thiết kế tránh tái nhập tốt hơn thêm `try/catch` để che lỗi rồi tiếp tục với dữ liệu không rõ nguồn.

`new FormData()` không nhận form là trường hợp khác: đó là một danh sách rỗng độc lập. Nó không tự biết form nào và không tự gọi handler đã đăng ký trên form. Ví dụ cuối bài dùng nó làm fixture để thử quy tắc thuần.

## 3. Quyết định tên nào là một giá trị, tên nào là danh sách

Trước khi chọn phương thức, viết ra hình dạng payload. Với kế hoạch đọc giả lập, hợp đồng sẽ là:

| Tên | Số lượng | Ý nghĩa trong bài mẫu |
| --- | --- | --- |
| `lesson` | Đúng 1 | Một trong `dom`, `events`, `forms` |
| `mode` | Đúng 1 | `brief` hoặc `deep` |
| `topic` | Từ 0 đến 3, mỗi mã không lặp | Các phần đã chọn: `outline`, `examples`, `exercises` |
| `schema` | Đúng 1 | Phiên bản `reading-plan/v1` |
| `locale` | Đúng 1 | Chuỗi cố định `vi` |
| `guide` | 0 hoặc 1 | Có chuỗi `included` khi công tắc hướng dẫn được chọn |

Các tên bổ sung là dữ kiện công khai của mẫu, **không phải bằng chứng quyền hạn hoặc danh tính**. Một ứng dụng thật không được tin một chuỗi client gửi lên chỉ vì chuỗi đó nằm trong hidden input hay được handler ghi vào.

Chọn phương thức theo hợp đồng:

- `set("schema", ...)`: chủ sở hữu quyết định một giá trị duy nhất cho tên này. Nếu danh sách đã có cùng tên thì không giữ một giá trị cũ cạnh giá trị mới.
- `append("topic", ...)`: phù hợp khi đang dựng lại một danh sách nhiều entry cùng tên theo thứ tự đã quyết định.
- `delete("ui_only")`: loại tên chỉ phục vụ màn hình thử khỏi snapshot được công bố.
- `getAll("topic")`: đọc đủ danh sách; `get("topic")` không thay thế được yêu cầu này.

Xem hợp đồng phương thức ở [MDN: set](https://developer.mozilla.org/en-US/docs/Web/API/FormData/set), [append](https://developer.mozilla.org/en-US/docs/Web/API/FormData/append), [delete](https://developer.mozilla.org/en-US/docs/Web/API/FormData/delete) và [getAll](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll).

### Bổ sung không đồng nghĩa tích lũy mãi

Nếu mỗi lần áp dụng chính sách đều `append` thêm một `schema`, cùng một danh sách có thể có nhiều phiên bản schema. Có khi nhìn `get("schema")` vẫn thấy giá trị đầu và tưởng mọi thứ đúng, trong khi bên xử lý đọc đủ các entry lại thấy mâu thuẫn.

Trong bài mẫu, chạy lại hàm bổ sung với cùng dữ liệu và cùng context phải cho cùng danh sách. Đây là yêu cầu thiết kế của hàm, không phải tính chất tự có của mọi listener. Ta đạt nó bằng cách:

1. Kiểm tra các trường gốc trước khi sửa.
2. Dùng `set` cho scalar do ứng dụng sở hữu.
3. Xóa rồi dựng lại mảng `topic` theo thứ tự có chủ đích, loại mã lặp.
4. Khi công tắc hướng dẫn tắt, xóa `guide` thay vì chỉ không thêm nữa.

Bước thứ tư quan trọng khi sửa **cùng** đối tượng. Một snapshot mới có thể chưa có `guide`, nhưng đối tượng đã từng được bổ sung thì có thể còn entry đó từ lượt trước.

### Không sửa control để sửa payload đã dựng

Giả sử handler chỉ thay `select.value`. Hành động đó đổi giao diện hiện tại, không diễn đạt rõ việc sửa danh sách đã được giao. Ngược lại, `data.set(...)` không tự đổi nhãn hoặc lựa chọn trên màn hình.

Giữ hai đường riêng giúp bạn giải thích được cả hai câu: “người dùng vẫn chọn chế độ sâu” và “payload có thêm schema”. Chỉ khi nghiệp vụ thật sự cần cập nhật control, hãy thực hiện qua một lệnh riêng và cho người dùng thấy thay đổi đó.

## 4. Thời điểm, phạm vi và lỗi không được hiểu nhầm

### Handler phải hoàn thành phần chỉnh đồng bộ

Không đặt `await` trước các phép sửa mà bên gọi cần ngay sau constructor. Hệ thống dispatch sự kiện không dùng Promise trả về từ callback như một bước chờ của việc dựng payload.

Nếu context cần chuẩn bị trước, điều phối công việc đó ở phía gọi: chuẩn bị xong, kiểm tra view còn sống và đầu vào vẫn thuộc lượt được chấp nhận, rồi mới dựng dữ liệu. Một vòng đời bất đồng bộ cần chính sách nhận kết quả cũ riêng; `formdata` không tự cấp chính sách đó.

Không nên giữ `event.formData` trong closure để vài giây sau mới thêm giá trị và nghĩ phần đã gửi hay phần đã trả về constructor sẽ tự cập nhật. Bài thực hành không dùng callback chậm, nên đầu ra đồng bộ có thể đối chiếu rõ ràng.

### formdata không phải nơi hủy một lượt gửi

Sự kiện chuẩn này không có hợp đồng hủy bằng `preventDefault()`. Nếu ứng dụng sở hữu luồng submit và cần quyết định có tiếp tục không, quyết định ấy nằm ở handler `submit` phù hợp hoặc ở bộ điều phối trước bước gửi do ứng dụng gọi. [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event) mô tả điểm quan sát lượt gửi.

Cũng không dùng `throw` trong callback làm tín hiệu chắc chắn cho bên gọi constructor. DOM báo ngoại lệ của listener qua cơ chế báo lỗi; đó không phải giao diện trả lỗi nghiệp vụ đáng tin cho caller. [DOM Standard: gọi listener](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke) là nguồn để đối chiếu ranh giới này.

Trong ví dụ, callback **bắt lỗi quy tắc và ghi vào bản ghi của lượt đang xây dựng**. Khi constructor trở về, caller kiểm tra bản ghi cùng payload cuối. Không chấp nhận dữ liệu chỉ vì callback đã được gọi.

### Nghe trên đúng form và phân biệt nguồn mô tả

Mẫu gắn listener trực tiếp lên form mà nó sở hữu, kèm kiểm tra `event.target`. Không dựa vào một listener toàn tài liệu rồi đoán form từ control đang focus.

Có một chi tiết cần tra bằng nguồn chuẩn: HTML Standard hiện quy định sự kiện dựng entry list có `bubbles` là `true`; mô tả tóm tắt trên trang MDN `formdata event` được đối chiếu khi soạn bài lại ghi không bubble. Khi gặp khác biệt đó, dùng thuật toán chuẩn và thử đúng môi trường đích nếu thiết kế cần ủy quyền. Bài mẫu không phụ thuộc vào ủy quyền hay thứ tự giữa các form. Không tự biến khác biệt tài liệu thành kết luận rằng mọi trình duyệt đã được đo thử.

Một listener tổ tiên cũng không tạo ra giao dịch nguyên tử cho nhiều module. Nếu nhiều nơi cùng sở hữu `schema`, thay đổi cuối có thể phụ thuộc thứ tự đăng ký. Tốt hơn là một chủ sở hữu điều phối các hàm biến đổi theo thứ tự rõ ràng, mỗi hàm có phạm vi tên được công bố.

### Luồng của một lượt dựng do instance sở hữu

Sơ đồ tách chỉnh trong callback khỏi quyết định công bố. Finally của collect luôn nhả activeBuild trước khi caller nhận payload hoặc xử lý lỗi. Số lần dựng không đồng nghĩa số báo cáo thành công.

```mermaid
flowchart TD
    A["Người dùng gọi một nút thử"] --> B{"Instance còn sống và không activeBuild?"}
    B -->|Không| X["Không nhận thao tác mới"]
    B -->|Có| C["Chụp context công khai của thao tác"]
    C --> D["Giữ record và gọi constructor nhận form"]
    D --> E["Nền tảng dựng entry list và phát formdata"]
    E --> F["Handler đúng form kiểm tra gốc và sửa dữ liệu được giao"]
    F --> G{"Quy tắc hoàn tất không lỗi?"}
    G -->|Không| H["Ghi error vào record của lượt"]
    G -->|Có| I["Tăng handled của record"]
    H --> J["Constructor trở về hoặc ném lỗi"]
    I --> J
    J --> K{"Còn sống, đúng một handled và đầu ra hợp lệ?"}
    K -->|Không| L["Chuẩn bị từ chối snapshot"]
    K -->|Có| M["Chuẩn bị trả payload cho caller"]
    L --> O["Finally nhả activeBuild và cập nhật bộ đếm"]
    M --> O
    O --> P{"Caller nhận được payload?"}
    P -->|Có| Q["Công bố cặp string và tăng reports"]
    P -->|Không| R["Báo lỗi và giữ báo cáo cũ"]
    S["Chủ sở hữu gỡ view"] --> T["Đặt disposed, gỡ sáu listener và khóa nút"]
    T --> X
```

Nhánh compare gọi collect hai lần nối tiếp với cùng context; reapply gọi collect một lần rồi helper trực tiếp trên kết quả. Mỗi lần bấm vẫn chỉ công bố một báo cáo. Sơ đồ không mô phỏng gửi mạng.

## 5. Ví dụ hoàn chỉnh: bổ sung hợp đồng cho snapshot kế hoạch đọc

Tạo một file `formdata-event-lab.html` với toàn bộ mã sau rồi mở bằng trình duyệt hiện đại. Không cần dịch vụ phụ trợ. Trang không cung cấp nút submit; các thao tác chỉ đọc control của phòng thử và hiển thị snapshot cục bộ. Nút gỡ kết thúc các handler của instance, không xóa file hay gửi dữ liệu.

Dữ kiện ban đầu:

- Bài chọn `dom`, chế độ `brief`.
- Chọn phần `outline` và `examples`; chưa chọn `exercises`.
- Công tắc kèm hướng dẫn được bật và không có `name`, nên chỉ do context ứng dụng quyết định.
- Hai hidden input chứa `ui_only=local-preview` và `schema=old-template`. Cả hai đều là giá trị giả công khai để quan sát loại tên và thay scalar.
- Mỗi lần bấm nút dùng context mới chụp tại đầu thao tác. Không có thay đổi ngầm theo đồng hồ hay ngẫu nhiên.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử formdata cục bộ</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; margin: 1.5rem auto;
      max-width: 56rem; padding: 0 1rem; color: #15263d; }
    section, fieldset { border: 1px solid #91a4bd; border-radius: .5rem;
      padding: 1rem; margin-block: 1rem; }
    label { display: block; margin-block: .6rem; }
    select, button { font: inherit; }
    button { margin: .3rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid #805400; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #eff4fa; padding: 1rem; max-height: 28rem; overflow: auto; }
    .note { color: #394e69; }
  </style>
</head>
<body>
  <main>
    <h1>Bổ sung dữ liệu của một snapshot</h1>
    <p>Chỉ dùng các mã bài học có sẵn. Không có gửi mạng hay lưu dữ liệu.</p>
    <section id="lab" aria-labelledby="lab-title">
      <h2 id="lab-title">Kế hoạch đọc giả lập</h2>
      <form id="plan-form">
        <fieldset>
          <legend>Lựa chọn gốc</legend>
          <label>Bài học
            <select name="lesson" id="lesson">
              <option value="dom">DOM</option>
              <option value="events">Sự kiện</option>
              <option value="forms">Biểu mẫu</option>
            </select>
          </label>
          <label>Cách đọc
            <select name="mode" id="mode">
              <option value="brief">Tóm lược</option>
              <option value="deep">Đọc sâu</option>
            </select>
          </label>
          <fieldset>
            <legend>Phần muốn xem</legend>
            <label><input type="checkbox" name="topic" value="outline" checked>
              Dàn ý</label>
            <label><input type="checkbox" name="topic" value="examples" checked>
              Ví dụ</label>
            <label><input type="checkbox" name="topic" value="exercises">
              Bài tập</label>
          </fieldset>
          <input type="hidden" name="ui_only" value="local-preview">
          <input type="hidden" name="schema" value="old-template">
        </fieldset>
      </form>
      <label><input type="checkbox" id="guide" checked>
        Bổ sung hướng dẫn vào snapshot</label>
      <p class="note">Công tắc này không có name; nó là context, không phải entry gốc.</p>
      <div>
        <button type="button" id="build">Tạo snapshot</button>
        <button type="button" id="compare">Đối chiếu hai snapshot</button>
        <button type="button" id="reapply">Áp dụng quy tắc lần nữa</button>
        <button type="button" id="dispose">Gỡ hành vi demo</button>
      </div>
      <p id="status" role="status">Chưa có snapshot. Hãy bấm một nút thử.</p>
      <p id="counts">Lần dựng: 0; sự kiện formdata nhận: 0; báo cáo thành công: 0.</p>
      <h3>Snapshot gần nhất được chấp nhận</h3>
      <pre id="result">Chưa có dữ liệu.</pre>
    </section>
  </main>
  <script>
  (() => {
    "use strict";
    const root = document.querySelector("#lab");
    const form = root.querySelector("#plan-form");
    const guide = root.querySelector("#guide");
    const buildButton = root.querySelector("#build");
    const compareButton = root.querySelector("#compare");
    const reapplyButton = root.querySelector("#reapply");
    const disposeButton = root.querySelector("#dispose");
    const status = root.querySelector("#status");
    const counts = root.querySelector("#counts");
    const result = root.querySelector("#result");
    const lessonCodes = new Set(["dom", "events", "forms"]);
    const modes = new Set(["brief", "deep"]);
    const topicCodes = new Set(["outline", "examples", "exercises"]);
    const finalNames = new Set(["lesson", "mode", "topic", "schema", "locale", "guide"]);
    const registry = [];
    let disposed = false;
    let activeBuild = null;
    let builds = 0;
    let formdataEvents = 0;
    let reports = 0;

    function listen(target, type, callback) {
      target.addEventListener(type, callback);
      registry.push([target, type, callback]);
    }

    function scalar(data, name, allowed) {
      const values = data.getAll(name);
      if (values.length !== 1 || typeof values[0] !== "string" ||
          !allowed.has(values[0])) {
        throw new Error("Trường " + name + " không đúng hợp đồng mẫu.");
      }
      return values[0];
    }

    function topicsOf(data) {
      const values = data.getAll("topic");
      if (values.some(value => typeof value !== "string" || !topicCodes.has(value))) {
        throw new Error("Danh sách topic có mã không được mẫu hỗ trợ.");
      }
      return [...new Set(values)];
    }

    function readContext() {
      return Object.freeze({ locale: "vi", guide: guide.checked });
    }

    function enhance(data, context) {
      // Kiểm tra phần gốc trước khi bắt đầu sửa danh sách.
      scalar(data, "lesson", lessonCodes);
      scalar(data, "mode", modes);
      const topics = topicsOf(data);
      if (context.locale !== "vi" || typeof context.guide !== "boolean") {
        throw new Error("Context không đúng phạm vi phòng thử.");
      }
      // Chỉ giữ các tên thuộc hợp đồng công khai.
      for (const name of new Set(data.keys())) {
        if (!finalNames.has(name)) data.delete(name);
      }
      data.set("schema", "reading-plan/v1");
      data.set("locale", context.locale);
      if (context.guide) data.set("guide", "included");
      else data.delete("guide");
      // Giữ thứ tự đã có, nhưng mỗi mã chỉ xuất hiện một lần.
      data.delete("topic");
      for (const topic of topics) data.append("topic", topic);
    }

    function checkFinal(data, context) {
      scalar(data, "lesson", lessonCodes);
      scalar(data, "mode", modes);
      scalar(data, "schema", new Set(["reading-plan/v1"]));
      scalar(data, "locale", new Set([context.locale]));
      const guides = data.getAll("guide");
      if (context.guide ? guides.length !== 1 || guides[0] !== "included"
                        : guides.length !== 0) {
        throw new Error("Trường guide không khớp context của lượt dựng.");
      }
      const topics = topicsOf(data);
      if (topics.length !== data.getAll("topic").length) {
        throw new Error("Đầu ra còn mã topic lặp.");
      }
      for (const [name, value] of data) {
        if (!finalNames.has(name) || typeof value !== "string") {
          throw new Error("Đầu ra có tên hoặc kiểu ngoài hợp đồng.");
        }
      }
    }

    function updateCounts() {
      counts.textContent = "Lần dựng: " + builds +
        "; sự kiện formdata nhận: " + formdataEvents +
        "; báo cáo thành công: " + reports + ".";
    }

    function onFormData(event) {
      if (disposed || event.target !== form) return;
      formdataEvents += 1;
      const record = activeBuild;
      try {
        enhance(event.formData, record ? record.context : readContext());
        if (record) record.handled += 1;
      } catch (error) {
        // Không dùng throw của listener làm giao diện trả lỗi cho caller.
        if (record) record.error = error;
        else status.textContent = "Một lượt dựng ngoài nút thử không hợp lệ.";
      }
    }

    function collect(context) {
      if (disposed || activeBuild) {
        throw new Error("Instance đã gỡ hoặc đang dựng dữ liệu.");
      }
      const record = { context, handled: 0, error: null };
      activeBuild = record;
      builds += 1;
      try {
        const data = new FormData(form);
        if (disposed) throw new Error("Instance đã kết thúc trong lượt dựng.");
        if (record.error) throw record.error;
        if (record.handled !== 1) {
          throw new Error("Chưa nhận đúng một callback formdata của lượt dựng.");
        }
        // Kiểm tra sau constructor, không chỉ ngay trong callback của mình.
        checkFinal(data, context);
        return data;
      } finally {
        activeBuild = null;
        updateCounts();
      }
    }

    function pairsOf(data) {
      return Array.from(data, ([name, value]) => [name, value]);
    }

    function run(kind) {
      if (disposed || activeBuild) return;
      const context = readContext();
      try {
        const first = collect(context);
        let comparison = null;
        if (kind === "compare") {
          const second = collect(context);
          comparison = JSON.stringify(pairsOf(first)) === JSON.stringify(pairsOf(second));
        } else if (kind === "reapply") {
          const before = JSON.stringify(pairsOf(first));
          enhance(first, context);
          checkFinal(first, context);
          comparison = before === JSON.stringify(pairsOf(first));
        }
        reports += 1;
        result.textContent = JSON.stringify({
          operation: kind,
          pairs: pairsOf(first),
          topics: first.getAll("topic"),
          stable: comparison
        }, null, 2);
        status.textContent = kind === "build"
          ? "Đã dựng và kiểm tra snapshot cục bộ; không có dữ liệu được gửi."
          : comparison ? "Kết quả đối chiếu ổn định; không gửi dữ liệu."
                       : "Đối chiếu khác nhau: cần kiểm tra quy tắc hoặc listener khác.";
      } catch (error) {
        status.textContent = "Không chấp nhận snapshot: " + error.message +
          " Báo cáo thành công trước đó được giữ nguyên.";
      } finally {
        updateCounts();
      }
    }

    function preventAccidentalSubmit(event) {
      event.preventDefault();
      if (!disposed) status.textContent = "Phòng thử không cung cấp chức năng gửi form.";
    }

    function dispose() {
      if (disposed) return;
      disposed = true;
      for (const [target, type, callback] of registry.splice(0)) {
        target.removeEventListener(type, callback);
      }
      for (const button of [buildButton, compareButton, reapplyButton, disposeButton]) {
        button.disabled = true;
      }
      status.textContent = "Đã gỡ sáu listener; giữ báo cáo để đọc. Tải lại để thử phiên mới.";
    }

    listen(form, "formdata", onFormData);
    listen(form, "submit", preventAccidentalSubmit);
    listen(buildButton, "click", () => run("build"));
    listen(compareButton, "click", () => run("compare"));
    listen(reapplyButton, "click", () => run("reapply"));
    listen(disposeButton, "click", dispose);
    updateCounts();
  })();
  </script>
</body>
</html>
```

### Đầu ra cần đọc, không chỉ nhìn một thông báo thành công

Với trạng thái ban đầu, `pairs` của snapshot phải có nội dung sau theo thứ tự trong mẫu:

```json
[
  ["lesson", "dom"],
  ["mode", "brief"],
  ["schema", "reading-plan/v1"],
  ["locale", "vi"],
  ["guide", "included"],
  ["topic", "outline"],
  ["topic", "examples"]
]
```

Không có `ui_only`, không còn `schema=old-template`, và hai chủ đề vẫn là hai entry. Chuỗi `schema` mới thay vị trí của schema cũ; các chủ đề được dựng lại ở cuối theo quy tắc của hàm. Thứ tự này là kết quả của mã mẫu, không phải lời khuyên mọi API nghiệp vụ đều phải dùng cùng thứ tự.

`stable` là `null` ở nút tạo thông thường vì không làm phép so sánh. Ở hai nút đối chiếu, nó phải là `true` khi không sửa mã và không có listener khác can thiệp. Nó chỉ mô tả phép so cụ thể trong cùng thao tác, không chứng minh mọi dữ kiện tương lai đều bất biến.

Có sáu listener trong mã: hai trên form và bốn trên nút. Cleanup giữ đúng target, type và tham chiếu callback cho cả sáu đăng ký. Khi tích hợp, kiểm tra chính đường gỡ thay vì chỉ tin thông báo trên giao diện.

### Hợp đồng nghiệm thu của sản phẩm mẫu

Mỗi hàng là ca độc lập từ trạng thái ban đầu, trừ khi nêu bước trước. Bộ đếm chỉ mô tả thao tác của phòng thử.

| Đầu vào / thao tác | Đầu ra được chấp nhận | Bằng chứng cần đối chiếu |
| --- | --- | --- |
| Tạo snapshot, hướng dẫn bật | Bảy cặp string như JSON; một schema và hai topic | Lần dựng 1, formdata 1, báo cáo 1; stable là null |
| Đối chiếu hai snapshot | Hai danh sách bằng nhau với cùng context | Lần dựng 2, formdata 2, báo cáo 1; stable là true |
| Áp dụng quy tắc lần nữa | Danh sách sau helper bằng trước helper | Lần dựng 1, formdata 1, báo cáo 1; không tích lũy schema/topic |
| Tắt hướng dẫn rồi tạo mới | Không có guide, entry hợp lệ khác còn nguyên | Context mới có guide false; checkbox không tự là entry gốc |
| Tạo thành công rồi chỉ đổi control | Báo cáo trước vẫn giữ nguyên | Không constructor mới, không tăng bộ đếm; muốn đọc lại phải gọi nút |
| Thêm mode thứ hai trong bản thử riêng | Không công bố payload sai scalar | Lượt dựng/callback tăng nhưng reports không tăng; giữ kết quả cũ |
| Gỡ rồi gọi callback nút đã giữ trong fixture | Không dựng hay công bố thêm | Disposed chặn callback cũ; registry đã gỡ sáu đăng ký |

**Biên lỗi và biên kết thúc khác nhau.** Sai cấu trúc chỉ từ chối lượt dựng; sửa fixture rồi thử lại được vì finally nhả activeBuild. Dispose kết thúc cả instance; sửa control không làm nó hoạt động trở lại. Các phép thử chỉ dùng form giả của bài, không đọc form thật của người dùng.

### Bốn quyết định giúp ví dụ dễ kiểm chứng

**Một context cho một thao tác.** Nút đối chiếu chụp `guide` một lần rồi dùng cùng context cho cả hai constructor. Nếu một ứng dụng thật cho context thay đổi giữa hai lần, đầu ra khác nhau có thể là hành vi đúng, không phải constructor làm hỏng dữ liệu.

**Callback không công bố thành công.** `onFormData` chỉ chỉnh danh sách và ghi tình trạng. Sau constructor, `checkFinal` mới rà đầu ra. Một callback chạy được không chứng minh các listener sau nó không thay dữ liệu nữa.

**Lỗi giữ báo cáo trước.** Nếu cấu trúc form bị thay khiến có hai `lesson`, `scalar` từ chối thay vì lấy đại giá trị đầu. Giao diện chỉ báo lỗi; không ghi đè snapshot thành công gần nhất bằng một kết quả nửa chừng.

**Không giữ Event hoặc FormData làm lịch sử lâu dài.** `result.textContent` nhận JSON của các cặp string đã đọc. Báo cáo không tiếp tục thay khi select đổi; muốn có snapshot mới phải bấm nút. Không có `innerHTML` với nội dung payload.

### Biên kết thúc instance

`dispose()` gọi lặp không làm đăng ký xuất hiện lại. Các callback đều gắn với cùng vòng đời; không còn timer hoặc tác vụ chậm cần hủy trong mẫu này. Sau khi gỡ, không có nút tạo snapshot nào của instance còn hoạt động.

Gỡ handler bổ sung không có nghĩa nền tảng mất khả năng dựng `FormData`. Một đoạn mã khác có thể tự dựng từ form nếu ứng dụng cho phép. Điều được kết thúc ở đây là trách nhiệm của **instance phòng thử**, không phải một quyền toàn trang. Khi đưa vào router, chủ sở hữu view cần gọi cleanup ở điểm tháo thật sự.

## 6. Thử các ca độc lập và giải thích thay đổi

Mỗi ca dưới bắt đầu bằng một lần tải trang mới. Không cộng số liệu của ca trước. Bảng dùng số lượt do ba nút của mẫu thực hiện; không có tiện ích khác tự dựng `FormData` từ form.

| Ca | Thao tác | Kết quả cần đối chiếu |
| --- | --- | --- |
| A | Bấm Tạo snapshot một lần | `builds=1`, nhận 1 `formdata`, báo cáo thành công 1; payload như bảng ban đầu |
| B | Bỏ chọn hướng dẫn rồi Tạo snapshot | Không có `guide`; những phần vẫn chọn được giữ |
| C | Đổi bài thành `forms`, cách đọc thành `deep`, chọn thêm bài tập rồi Tạo snapshot | Một lesson, một mode, ba topic; không còn mã bài cũ trong snapshot mới |
| D | Bấm Đối chiếu hai snapshot một lần | Hai lượt dựng, hai callback, một báo cáo; `stable=true` |
| E | Bấm Áp dụng quy tắc lần nữa một lần | Một lượt dựng, một callback, một báo cáo; lần gọi helper trực tiếp không phát thêm `formdata`; `stable=true` |
| F | Bỏ chọn cả ba chủ đề rồi Tạo snapshot | `topics=[]`; không có entry `topic`; vẫn có schema/locale đúng |
| G | Tạo snapshot rồi đổi select mà không bấm nút | Báo cáo giữ snapshot cũ; control hiện tại và snapshot là hai thời điểm khác nhau |
| H | Gỡ hành vi demo | Các nút thử bị khóa; báo cáo giữ nguyên để đọc; tải lại để có instance mới |

Ở ca D, “một báo cáo” không có nghĩa “một sự kiện”. Ở ca E, “áp dụng hai lần” không có nghĩa “dựng hai lần”. Đây là lý do tách `builds`, `formdataEvents`, `reports` thay vì chỉ tăng một biến chung có tên mơ hồ.

Có thể thử lỗi cấu trúc bằng một **bản sao HTML riêng**: thêm một select `name="lesson"` cùng form với một trong các mã mẫu. Không cần dữ liệu ngoài. Khi tạo snapshot, báo cáo mới phải bị từ chối vì scalar có hai giá trị. Mục tiêu là kiểm tra decoder của ví dụ, không hướng dẫn sửa dữ liệu của một hệ thống khác.

Nếu đổi `name` của checkbox chủ đề thành một tên không thuộc hợp đồng, tên đó không xuất hiện ở đầu ra cuối. Nhưng đừng suy rằng xóa ở handler là một cơ chế bảo vệ dữ liệu toàn diện: dữ liệu đã được dựng vào bộ nhớ trong bước trước. Cách giảm thu thập tốt hơn là không đặt control nhạy cảm hoặc tên không cần thiết vào form ngay từ đầu.

## 7. Thử helper độc lập với form và với trình duyệt

Một hàm biến đổi nhận `FormData` và context rõ ràng có thể được thử mà không cần bắt đầu bằng chuột, focus hay submit. Để làm việc đó trong bài này, đặt fixture vào cùng script với các hàm, trong một bản HTML sao dùng riêng để thử. Không sao chép thêm lần đăng ký handler lên form đang chạy.

```js
const fixture = new FormData();
fixture.append("lesson", "events");
fixture.append("mode", "deep");
fixture.append("topic", "examples");
fixture.append("topic", "examples");
fixture.append("ui_only", "local-preview");
fixture.append("schema", "old-template");

const context = Object.freeze({ locale: "vi", guide: false });
enhance(fixture, context);
checkFinal(fixture, context);
const first = JSON.stringify(pairsOf(fixture));

enhance(fixture, context);
checkFinal(fixture, context);
const second = JSON.stringify(pairsOf(fixture));

console.assert(first === second);
console.assert(fixture.getAll("topic").length === 1);
console.assert(fixture.getAll("schema").length === 1);
console.assert(!fixture.has("ui_only"));
console.assert(!fixture.has("guide"));
```

Fixture chứng minh quy tắc trên đúng dữ kiện đã cấp: loại tên UI, một schema, loại topic lặp, bỏ hướng dẫn và gọi lặp ổn định. Nó **không** chứng minh trình duyệt đã dựng entry list từ control đúng cách, sự kiện native đã bubble ra sao hay tính năng hỗ trợ ra sao trên thiết bị thực.

Cũng không dùng một `new Event("formdata")` rồi chờ có `event.formData`. Tên loại không tự tạo property chuyên biệt. Khi thực sự cần kiểm thử callback sự kiện tổng hợp, phải cung cấp đúng đối tượng phù hợp và hiểu rằng phép phát thủ công không tự dựng control list hay khởi động gửi native. Với mục tiêu thử quy tắc dữ liệu của bài này, gọi helper rõ ràng đơn giản hơn.

Kiểm thử nên tách ba tầng:

- **Hàm biến đổi:** entry và context xác định, kiểm tra đầu ra và trường hợp sai cấu trúc.
- **Tích hợp form:** dựng từ chính form, kiểm tra callback đồng bộ, các lựa chọn hiện tại và thay đổi không lan ngược lên control.
- **Luồng gửi của ứng dụng thật:** hợp đồng chấp nhận, vòng đời UI và phản hồi nghiệp vụ. Tầng này không nằm trong demo cục bộ và không được nhận là đã kiểm thử chỉ từ một dòng JSON.

## 8. Ghép vào ứng dụng mà không mở rộng dữ liệu ngoài ý định

### Chuẩn bị metadata trước, công bố rõ tên và mục đích

`locale` và `schema` trong bài là hai chuỗi công khai có vai trò rõ. Đừng biến “tiện thể thêm metadata” thành thu thập dấu vết trình duyệt, định danh cá nhân hoặc thông tin đang nằm ở khu vực khác của trang. Cần tên nào thì thiết kế tên đó, giải thích lý do và không thêm thông tin chỉ vì một API có thể đọc được.

Nếu muốn snapshot tối thiểu hơn nữa, cân nhắc tự dựng `new FormData()` từ model đã giải mã, thay vì thu cả form rồi xóa nhiều tên. Lựa chọn ấy không phải kém đúng vì không dùng event; nó có thể phù hợp khi hợp đồng payload nhỏ hơn nhiều giao diện. Bài này chọn `formdata` vì cần một điểm bổ sung chung cho dữ liệu form có sẵn.

### Không lấy constructor làm thao tác “đọc vô tác dụng phụ”

Sau khi có listener, `new FormData(form)` có thể chạy mã ứng dụng. Nếu một logger dựng lại form để ghi log ở mỗi lần `input`, callback bổ sung cũng chạy theo và có thể gây chi phí không cần thiết. Hãy ghi các thống kê nhỏ đã được cho phép, hoặc chỉ dựng khi thực sự cần một payload.

Handler mẫu không gọi mạng, không tạo timestamp và không tăng một mã giao dịch rồi ghi nó vào payload. Bộ đếm chỉ phục vụ UI thử nghiệm; đừng mang kiểu đếm đó vào định nghĩa “số lần người dùng gửi”.

### Một tầng chịu trách nhiệm gửi

Nếu sau này ứng dụng có một handler submit chủ động gửi, đừng đồng thời gửi trong `formdata`. Nếu để native form gửi, cũng không thêm một `fetch` thứ hai từ event rồi coi nó là “bổ sung”. Việc bổ sung dữ liệu và việc tạo yêu cầu là hai trách nhiệm riêng.

Khi cần dữ liệu của nút submit, bên gọi phải chọn constructor và submitter thích hợp từ ngữ cảnh submit. `FormDataEvent` không có sẵn một property submitter để thay cho `SubmitEvent.submitter`. Đọc [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData) khi mở rộng theo nhánh này. Ví dụ hiện tại không có submitter và không bịa một tên hành động từ `document.activeElement`.

### Tách chấp nhận payload khỏi tin client

`checkFinal` xác nhận hợp đồng trong phạm vi demo. Nó giúp ứng dụng tránh tự xuất dữ liệu sai hình dạng, không thay thế kiểm tra của nơi nhận dữ liệu. Một thông báo UI “đã dựng” cũng không được đổi thành “đã lưu” khi chưa có kết quả lưu.

Nếu cần chuyển đổi sang JSON trong ứng dụng thật, giữ chủ ý cho tên lặp. Phép ép tất cả thành một object scalar có thể mất nhiều giá trị cùng tên. Bảng `pairs` trong bài giữ nguyên các entry để người học nhìn thấy điều đó; nó không đề xuất một định dạng mạng chung cho mọi dịch vụ.

## Lỗi thường gặp và cách sửa

Không cần thêm listener khắp nơi để sửa payload. Đi từ bước tạo đến điểm đọc, kiểm tra cả nguyên nhân và đầu ra:

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Không có schema sau lần dựng | Handler chưa gắn, đã gỡ, sai form hoặc caller dùng constructor rỗng | Gắn đúng form trước constructor; đối chiếu handled và kiểm tra schema sau khi trở về |
| get đúng nhưng nhiều schema | append thêm scalar hoặc nhiều module sở hữu cùng tên; giá trị đầu che các entry khác | Dùng set cho scalar, kiểm tra getAll đúng một giá trị và chỉ rõ chủ sở hữu tên |
| Caller không thấy phần bổ sung muộn | Sửa sau await/timer không thuộc phần đồng bộ mà constructor cần | Chuẩn bị context trước; sửa đồng bộ rồi kiểm tra ngay sau constructor |
| Control đổi mà báo cáo không đổi | Nhầm snapshot công bố với trạng thái control hiện tại | Giữ lịch sử bằng cặp string; dựng mới khi gọi nút, không sửa ngược báo cáo cũ |
| Console có lỗi nhưng caller công bố tiếp | Coi ngoại lệ listener là giá trị lỗi trả về của constructor | Handler ghi record.error; caller xét record và checkFinal, chỉ tăng reports sau chấp nhận |
| Xem trước gây gửi hai lần | Handler bổ sung tự gửi đồng thời với tầng submit | Formdata chỉ biến đổi entry; một tầng riêng sở hữu gửi và xác nhận, demo không gửi |
| Một trường hoặc tên lặp biến mất | Nhầm mọi control với entry đủ điều kiện, hoặc set/ép scalar làm mất danh sách | Kiểm tra name, checked, disabled và allowlist; dùng getAll cho tên lặp, phân biệt chủ ý loại với lỗi |
| Sau khi gỡ vẫn có callback | Remove bằng hàm khác, sai target/type hoặc mount hai lần | Registry giữ đúng đăng ký; gỡ cả sáu, đặt disposed và thử callback cũ không tăng builds/reports |

Bản chẩn đoán cần thao tác, số constructor do mình gọi, context, các tên đầu ra và điểm chấp nhận. Không cần ghi dữ liệu nhạy cảm hay toàn bộ form thật để chứng minh lỗi số lượng entry. Gỡ handler không thu hồi API FormData khỏi mã khác trên trang.

## Bài thực hành

Các bài dưới độc lập. Mỗi bài dùng bản HTML mới hoặc fixture mới. Không sửa bài trước rồi mặc nhiên lấy trạng thái đó cho bài sau.

### Bài 1. Đổi chính sách cho scalar và danh sách

Dùng fixture có `lesson=forms`, `mode=brief`, ba entry topic lần lượt `outline`, `outline`, `exercises`, một `schema=old-template`. Context là `locale=vi`, không kèm hướng dẫn.

Viết dự đoán đủ cho `getAll("schema")`, `getAll("topic")`, `getAll("guide")`. Sau đó áp dụng helper hai lần và đối chiếu bằng danh sách cặp. Giải thích vì sao một mảng có hai topic không mâu thuẫn với hợp đồng “mỗi mã không lặp”.

### Bài 2. Tách context khỏi danh sách control

Dùng bản mới của demo. Tạo snapshot khi hướng dẫn bật, tắt công tắc nhưng chưa tạo lại, rồi tạo snapshot lần nữa.

Ghi ba điều riêng: trạng thái công tắc, báo cáo đang hiển thị và danh sách guide của lần dựng cuối. Yêu cầu là báo cáo không tự thay ở bước chỉ đổi công tắc; snapshot mới phải bỏ guide. Không thêm listener tự gửi hay tự dựng trong mỗi lần đổi công tắc.

### Bài 3. Bảo vệ hợp đồng scalar

Trong một bản HTML riêng, thêm control mẫu thứ hai có `name="mode"` và giá trị `deep`. Không sửa helper để lấy đại giá trị đầu.

Khi bấm tạo, phải báo không chấp nhận snapshot; số báo cáo thành công không tăng. Nếu trước đó đã có báo cáo thành công, nội dung báo cáo cũ không bị ghi đè bằng danh sách một phần. Chỉ ra hai nơi có trách nhiệm phát hiện lỗi và quyết định không công bố.

### Bài 4. Thêm một metadata công khai có chủ sở hữu

Thêm `reader_version` với giá trị cố định `demo-v2`. Nêu trước cardinality, tên, ý nghĩa và nơi cập nhật phiên bản. Sửa helper, tập tên đầu ra và kiểm tra cuối cho khớp; không thêm một ID người dùng hay một giá trị lấy từ môi trường.

Đầu ra của hai lần áp dụng với cùng context phải chỉ có một reader_version; tính năng gỡ vẫn loại hết đăng ký của instance. Trình bày vì sao chỉ thêm `append` vào callback chưa đủ chứng minh yêu cầu này.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

### Đáp án Bài 1

| Phép đọc sau lần đầu | Kết quả |
| --- | --- |
| getAll("schema") | ["reading-plan/v1"] |
| getAll("topic") | ["outline", "exercises"] |
| getAll("guide") | [] |

Thứ tự cặp là lesson/forms, mode/brief, schema/reading-plan/v1, locale/vi, topic/outline, topic/exercises. Scalar schema thay tại vị trí cũ; locale mới được thêm; topic được xóa rồi thêm ở cuối theo lần xuất hiện đầu tiên.

Áp dụng lần hai cho cùng danh sách và context không đổi các cặp. Hai topic khác mã đáp ứng danh sách nhiều giá trị; hai entry outline trùng đã được gộp. Số phần tử danh sách khác số lần một mã được phép lặp.

### Đáp án Bài 2

| Bước | Công tắc | Báo cáo hiển thị | Guide của snapshot mới nhất |
| --- | --- | --- | --- |
| Tạo lần đầu | Bật | Có guide/included | ["included"] |
| Chỉ tắt công tắc | Tắt | Vẫn báo cáo lần đầu | Vẫn ["included"] |
| Tạo lần thứ hai | Tắt | Báo cáo mới không có guide | [] |

Sau bước cuối, builds, formdataEvents và reports đều 2 nếu mỗi lần chỉ bấm nút tạo thông thường. Công tắc không có name và không có listener tự dựng. readContext chụp nó khi bắt đầu thao tác mới; báo cáo và context cũ không liên kết sống tới checkbox.

### Đáp án Bài 3

Nếu cả hai control mode đóng góp entry, scalar từ chối vì getAll có hai giá trị dù từng chuỗi đều thuộc tập cho phép. onFormData bắt lỗi vào record.error; collect kiểm tra record rồi ném cho run xử lý. Nhánh catch của run không tăng reports hoặc gán result.textContent.

Nếu bản HTML sai từ đầu thì chưa có báo cáo thành công để giữ. Muốn thử giữ báo cáo cũ, tạo một snapshot hợp lệ trước rồi thêm control thứ hai trong chính bản thử local. Lần sai làm builds/formdataEvents tăng, reports và result giữ nguyên. Finally của collect nhả activeBuild để sửa cấu trúc rồi thử lại. Chính sách này không rollback mọi sửa entry trung gian; nó ngăn công bố kết quả sai.

### Đáp án Bài 4

Hợp đồng mới: reader_version là scalar bắt buộc, công khai, đúng "demo-v2", do mã phòng thử sở hữu. Không lấy nó từ thiết bị hoặc danh tính. Phối hợp ba thay đổi:

1. Thêm tên vào finalNames trước mọi lần dựng.
2. Trong enhance, cùng nhóm scalar do ứng dụng sở hữu, dùng set cho giá trị cố định.
3. Trong checkFinal, kiểm tra đúng một giá trị thuộc tập được phép.

```js
// Thêm vào phần thiết lập tập tên, trước mọi lượt dựng:
finalNames.add("reader_version");

// Chèn trong enhance, cùng các scalar được ghi:
data.set("reader_version", "demo-v2");

// Chèn trong checkFinal:
scalar(data, "reader_version", new Set(["demo-v2"]));
```

Đây là ba vị trí chèn vào script gốc, không phải script độc lập. Đặt cả ba dòng ở cuối IIFE sẽ khiến hai dòng cuối thiếu data và không hoàn thành yêu cầu.

Đối chiếu lần đầu, lần áp dụng lại và getAll("reader_version") đều cho một chuỗi. Append chưa chứng minh cardinality khi gọi lại; set mà không cập nhật finalNames/checkFinal cũng chưa đủ hợp đồng. Không thêm listener nên registry vẫn sáu đăng ký; dispose và callback cũ phải không tăng builds/reports.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao constructor nhận form dùng để xem trước vẫn chạy mã ứng dụng, còn constructor rỗng không chạy handler của form?
2. Property event.formData chỉ đọc có cấm sửa entry không? Cần chứng minh danh tính object hay nội dung của lượt dựng?
3. Vì sao preventDefault và ngoại lệ listener không phải giao thức từ chối payload trong callback formdata?
4. Nếu listener khác chạy sau handler của bạn rồi sửa schema, kiểm tra trong handler đã đủ chưa? Ai quyết định công bố?
5. Vì sao callback không thể await để constructor chờ, và giữ event.formData không làm bản đã trả về tự cập nhật?
6. Khi mô tả API khác thuật toán chuẩn về bubbling, cần xác minh thiết kế thế nào mà không nhận fixture là bằng chứng trình duyệt?

<details>
<summary>Đáp án gợi ý cho sáu câu tự kiểm tra</summary>

1. Constructor nhận form yêu cầu dựng entry list và phát formdata trong quá trình đó; “đọc để xem” vẫn có callback. Constructor rỗng tạo danh sách độc lập, không xác định form để phát.
2. Readonly áp dụng cho property, không loại phương thức set/append/delete của object trả về. Kiểm tra entry sau constructor là bằng chứng phù hợp; không so object khi phép gán payload ngoài còn chưa hoàn tất.
3. Formdata chuẩn không cancelable; preventDefault không cấp quyền hủy bước tiếp. Ngoại lệ listener đi qua cơ chế báo lỗi sự kiện, không phải giá trị trả lỗi nghiệp vụ. Ghi record lỗi rồi kiểm tra ở caller trước công bố.
4. Chưa đủ vì callback sau có thể đổi đầu ra. Caller kiểm tra payload sau constructor, chỉ công bố khi hợp lệ. Nhiều module cần một chủ sở hữu và thứ tự biến đổi rõ; event không tạo giao dịch nguyên tử.
5. Dispatch không await Promise callback để hoàn tất constructor. Thuật toán trả bản sao entry list sau chỉnh đồng bộ; sửa object giữ lại muộn không cập nhật bản sao đã trả. Chuẩn bị context trước, sau đó dựng đồng bộ khi lượt còn hợp lệ.
6. Đọc thuật toán chuẩn cho nguồn/cờ, đối chiếu mô tả API và thử tích hợp trình duyệt đích nếu cần delegation. Mẫu nghe trực tiếp đúng form nên không phụ thuộc bubbling. Fixture helper chỉ chứng minh quy tắc entry trên dữ kiện đã cấp, không xác nhận sự kiện native hay mọi thiết bị.

</details>

## Checklist trước khi xuất bản

- [ ] Listener gắn trước constructor trên đúng form và kiểm tra event.target.
- [ ] Ca compare cho builds/events/reports là 2/2/1, ca reapply là 1/1/1.
- [ ] Cardinality của lesson, mode, schema, locale, guide và topic được nêu rõ.
- [ ] Set dùng cho scalar sở hữu, getAll cho tên lặp; mã topic trùng được xử lý đúng chính sách.
- [ ] Helper gọi hai lần cùng context cho cùng danh sách cặp, kể cả guide tắt.
- [ ] Không dựng lại cùng form trong handler; sửa event.formData được giao.
- [ ] Mọi sửa entry cần cho caller hoàn tất đồng bộ; công việc chậm chuẩn bị ở tầng ngoài.
- [ ] Caller xét record.error, handled và payload sau constructor trước khi tăng reports.
- [ ] Lượt sai giữ báo cáo thành công trước; finally nhả activeBuild để thử lại.
- [ ] Lịch sử là cặp string mẫu, dùng textContent, không giữ Event làm lịch sử.
- [ ] Không mạng, dữ liệu cá nhân hoặc metadata ngoài hợp đồng; xóa tên không được coi là ngăn thu thập ban đầu.
- [ ] Dispose gỡ đủ sáu đăng ký, khóa nút và callback cũ không dựng/công bố thêm.

## Kết luận

Điểm mạnh của `formdata` là chỉnh được entry list vừa dựng mà không buộc UI phải mang thêm các control đồng bộ. Muốn dùng điểm mở rộng đó vững, hãy giữ hợp đồng tên và số lượng rõ, sửa đúng dữ liệu được giao, hoàn tất phần cần thiết đồng bộ và để một chủ sở hữu riêng quyết định bước tiếp theo.

Một snapshot có schema không có nghĩa đã gửi. Một callback được gọi không có nghĩa đầu ra cuối đã hợp lệ. Và một payload hợp lệ ở client không tự biến thành kết quả nghiệp vụ được bên nhận xác nhận.

## Tài liệu tham khảo

- [WHATWG HTML: Constructing the entry list](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#constructing-the-entry-list): thuật toán chuẩn để đối chiếu thời điểm giao `FormDataEvent`, cờ bubbles và kết quả danh sách sau callback.
- [WHATWG HTML: FormDataEvent](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-formdataevent-interface): hợp đồng property formData và quan hệ của nó với dữ liệu lượt dựng.
- [WHATWG XMLHttpRequest: FormData](https://xhr.spec.whatwg.org/#interface-formdata): constructor, trạng thái tái nhập và các thao tác entry.
- [MDN: formdata event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/formdata_event): cách dùng sự kiện và phạm vi trigger; đối chiếu chi tiết bubbling với thuật toán chuẩn như đã lưu ý.
- [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): phân biệt tạo rỗng, tạo từ form và tham số submitter.
- [MDN: FormDataEvent.formData](https://developer.mozilla.org/en-US/docs/Web/API/FormDataEvent/formData): property chỉ đọc trả về đối tượng có thể sửa entry.
- [MDN: set](https://developer.mozilla.org/en-US/docs/Web/API/FormData/set), [append](https://developer.mozilla.org/en-US/docs/Web/API/FormData/append), [delete](https://developer.mozilla.org/en-US/docs/Web/API/FormData/delete), [getAll](https://developer.mozilla.org/en-US/docs/Web/API/FormData/getAll): đối chiếu scalar, tên lặp và chính sách dựng lại danh sách.
- [WHATWG DOM: Calling event listeners](https://dom.spec.whatwg.org/#concept-event-listener-inner-invoke): ranh giới trả về callback, báo ngoại lệ và việc không có hợp đồng await Promise của listener.
- [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event): điểm xử lý đề nghị gửi, khác với bổ sung payload.
