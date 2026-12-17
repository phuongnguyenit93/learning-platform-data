# Quản lý trạng thái đang gửi và ngăn gửi lặp

> **Trọng tâm bài học:** Quản lý một lượt gửi hiện hành từ lúc nhận ý định tới lúc công bố kết quả, kể cả thử lại và hủy chờ. **Nguyên tắc cốt lõi:** Khóa giao diện không thay quyền sở hữu công việc; chỉ lượt còn hiện hành được sửa UI, còn nơi nhận chịu trách nhiệm nhận ra thao tác logic đã áp dụng.

## Mục tiêu học tập

- Thiết kế cổng nhận chung cho nút native và requestSubmit, giữ chỗ trước các callback có thể gọi lồng.
- Chụp và giải mã dữ liệu trước khi disabled control, không giữ DOM làm dữ liệu của lượt gửi.
- Phân biệt lượt thử, thao tác logic và biên nhận bằng các ca lỗi xác nhận cụ thể.
- Kiểm chứng callback cũ không công bố kết quả hoặc mở khóa lượt mới.
- Thiết kế thử lại giữ mã khi tiếp tục cùng ý định, nhưng tạo mã mới khi chính sách xác định ý định mới.
- Thu hồi listener và quyền cập nhật mà không coi abort hoặc pagehide là hoàn tác tại nơi nhận.

Một biểu mẫu không trở thành an toàn trước gửi lặp chỉ vì nút Gửi đổi sang màu xám. Người dùng có thể kích hoạt bằng bàn phím, ứng dụng có thể gọi `requestSubmit()`, một callback cũ có thể về sau khi view đã đóng, hoặc lần gửi trước đã được xử lý nhưng phản hồi chưa tới nơi.

Trong bài này, “đang gửi” là **một quyền sở hữu công việc đang chờ**, không phải một hiệu ứng tải. Ta xây dựng một biểu mẫu kế hoạch đọc bằng JavaScript trong trình duyệt, dùng DOM và sự kiện native, rồi quản lý việc nhận yêu cầu, chụp dữ liệu, chờ kết quả, thử lại và dọn dẹp. Nơi nhận hoàn toàn giả lập trong bộ nhớ; bài không gửi mạng, không dùng tài khoản và không có giao dịch thật.

Kiến thức nên có: xử lý `submit`, phân biệt property của control với dữ liệu `FormData`, dùng Promise và hiểu vai trò cơ bản của `AbortController`.

## 1. Ba câu hỏi cần tách trước khi đặt tên biến

Xét tình huống một người chọn mã bài `dom`, số phiên đọc là `2`, rồi bấm Gửi hai lần.

Có ít nhất ba câu hỏi khác nhau:

| Câu hỏi | Thành phần phải trả lời |
| --- | --- |
| View này có đang chờ một lượt không? | Bộ điều khiển biểu mẫu trong trình duyệt |
| Hai lần thử có cùng một ý định nghiệp vụ không? | Hợp đồng về thao tác và dữ liệu được chụp |
| Nơi nhận đã áp dụng thao tác đó chưa? | Nơi nhận có trạng thái bền vững và quy tắc xử lý của nó |

Một biến `isSubmitting` có thể hỗ trợ câu hỏi đầu. Nó không tự trả lời hai câu sau.

Ta dùng ba tên riêng trong bài:

- **Lượt thử**: một lần gọi hàm nhận giả lập. Lượt thứ nhất có thể lỗi; lượt thứ hai có thể thử lại.
- **Thao tác logic**: ý định với một snapshot dữ liệu xác định và một mã thao tác. Nhiều lượt thử có thể cùng thuộc một thao tác logic.
- **Biên nhận**: kết quả mà nơi nhận cung cấp sau khi đã áp dụng hoặc nhận ra thao tác đã áp dụng.

Với dữ liệu không đổi, lỗi phản hồi không buộc ta tạo một thao tác logic mới. Ngược lại, khi người dùng đổi `dom/2` thành `events/3`, đó là dữ liệu mới; không được dùng lại mã cũ mà âm thầm gắn nội dung khác.

Đây là quyết định của thiết kế bài mẫu. Sản phẩm thật phải định nghĩa thế nào là “cùng ý định”. Hai lần đặt cùng một cấu hình đôi khi là lặp, nhưng hai lần yêu cầu tạo hai tài liệu giống nhau lại có thể là hai ý định hợp lệ. Không thể suy điều đó chỉ từ việc hai object có cùng chuỗi JSON.

### Những bảo đảm và giới hạn

Mẫu sẽ bảo đảm:

1. Trong một lần mount, chỉ một lượt thử đang được view công nhận là hiện hành.
2. Yêu cầu thêm trong lúc bận không khởi động công việc nhận mới.
3. Mỗi lượt dùng snapshot thu trước khi khóa control.
4. Callback cũ không được công bố thành công, báo lỗi hoặc mở khóa lượt mới.
5. Thử lại dữ liệu không đổi dùng lại mã thao tác logic.
6. Nơi nhận giả lập chỉ áp dụng một lần cho cùng mã và cùng dữ liệu.

Mẫu **không** chứng minh mạng thực chỉ có một yêu cầu vật lý, không biến `abort()` thành hoàn tác và không hứa “đúng một lần” cho mọi hệ thống phân tán.

## 2. Chọn một cổng nhận ý định chung

Đặt quyết định nhận công việc ở handler `submit` của đúng form, thay vì chỉ ở `click` của một nút. Nút submit native và đường `requestSubmit()` có thể hội tụ vào handler này. Khi constraint validation của nền tảng không đạt, đường gửi native có thể dừng trước khi có `submit`. [MDN: sự kiện submit](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event)

Handler của ứng dụng làm ba việc đồng bộ trước khi bắt đầu chờ:

1. Hủy hành vi mặc định mà ứng dụng đang nhận trách nhiệm thay thế.
2. Kiểm tra cổng bận.
3. Giữ chỗ cho lượt mới.

Không đặt bước giữ chỗ sau `await`. Nếu cả hai lượt đều được đi tới điểm chờ trước khi cờ đổi, cả hai đều có thể được nhận.

Cần tách **cổng logic** với **khóa giao diện**:

- Cổng logic là object `active` do bộ điều khiển sở hữu.
- Khóa giao diện là `disabled` và thông điệp cho người dùng.
- `aria-busy` mô tả trạng thái cập nhật; nó không tự chặn sự kiện, không khóa nút và không khởi động hay hủy Promise.

Bộ điều khiển phải đúng ngay cả khi một đường lệnh gọi tới form trong lúc nút đã disabled. Không dựa vào CSS như `pointer-events: none`: nó không đại diện cho mọi cách kích hoạt.

### Vì sao giữ chỗ trước cả lúc thu dữ liệu?

Thu dữ liệu có thể dẫn tới callback khác trong hệ thống. Chẳng hạn việc dựng `FormData` từ form có thể giao `formdata`; validation cũng có thể phát các sự kiện liên quan. Trong một ứng dụng có nhiều thành phần, callback đó có thể yêu cầu gửi lại hoặc tháo view.

Vì vậy mẫu tạo một object lượt trước khi đọc dữ liệu, nhưng **chưa khóa các control**. Nếu có reentrancy, cổng đã đóng. Sau các bước có thể gọi mã khác, mẫu kiểm tra lại lượt còn sở hữu quyền hay không.

Đừng nhầm điều này với khóa luồng JavaScript. Đây là hợp đồng của một bộ điều khiển trong một realm, không phải mutex dùng cho các tab hay cho máy chủ.

## 3. Snapshot phải có trước trạng thái bận trên giao diện

Control disabled thường không được đưa vào tập dữ liệu biểu mẫu. Nếu khóa cả fieldset rồi mới dựng `FormData`, các giá trị cần gửi có thể biến mất. [MDN: disabled](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled)

Thứ tự trong bài là:

```text
giữ chỗ logic
→ kiểm tra form và đọc dữ liệu
→ giải mã thành snapshot thuần
→ gắn snapshot vào thao tác logic
→ khóa control và thông báo đang chờ
→ gọi nơi nhận
```

Snapshot không phải chính object DOM, collection sống hay toàn bộ Event. Nó chỉ có các giá trị cần thiết, ví dụ:

```json
{
  "lesson": "dom",
  "blocks": 2
}
```

Mã bài là một mã trong tập cho phép. Số phiên là số nguyên trong miền 1–5 của bài mẫu. Sau khi đọc, handler không tiếp tục tra `input.value` trong callback thành công để đoán lượt cũ đã gửi gì.

Một nút submit có tên và giá trị có thể tham gia dữ liệu của lượt. Dùng tham số submitter thích hợp của constructor `FormData` khi cần giữ thông tin đó. `event.submitter` có thể là `null`; không suy nút gửi từ `document.activeElement`. [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData), [MDN: submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter)

Mẫu chỉ có một ý định `save`. Trường hợp không có submitter được ánh xạ rõ ràng về ý định đó, không tự chọn một nút bất kỳ. Nếu sau này thêm “lưu nháp” và “xác nhận”, cần cập nhật decoder và định nghĩa từng đường đi, không chỉ thêm button rồi đọc `value` một cách lỏng lẻo.

### Không xóa bản đang sửa để biểu diễn “đã gửi”

Khi hoàn tất, mẫu hiển thị biên nhận cùng dữ liệu mà nó xác nhận; mẫu không reset form. Điều này tránh hai hiểu nhầm:

- Xóa nội dung không phải bằng chứng nơi nhận đã áp dụng.
- Kết quả của snapshot cũ không có quyền xóa phần người dùng vừa sửa sau đó.

Trong thiết kế khác, muốn reset sau thành công phải có điều kiện rõ: view còn sống, đúng lượt, phiên bản bản nháp vẫn khớp và người dùng chưa bắt đầu ý định mới.

## 4. Mỗi lượt phải có danh tính để callback biết mình còn quyền hay không

Chỉ kiểm tra `busy === true` sau `await` là chưa đủ. Lượt A có thể đã bị hủy chờ; lượt B đang chạy nên busy lại là true. Nếu A thấy true rồi ghi kết quả, nó đang mượn trạng thái của B.

Mẫu giữ nguyên object `job` cho mỗi lượt:

```js
function owns(job) {
  return !disposed &&
    active === job &&
    !job.controller.signal.aborted;
}
```

Ba điều kiện có vai trò riêng:

- `disposed`: cả instance còn tồn tại theo hợp đồng không?
- `active === job`: lượt này có còn là lượt hiện hành không?
- `signal.aborted`: chủ sở hữu đã yêu cầu dừng hợp tác chưa?

Ở đường hủy, bỏ `active` **trước** khi phát tín hiệu abort. Việc abort có thể kích hoạt callback đồng bộ của mã nhận signal. Khi callback đó chạy, lượt cũ đã mất quyền.

Ở `finally`, chỉ lượt vẫn là `active` mới được mở khóa:

```js
finally {
  if (active === job) {
    active = null;
    paint();
  }
}
```

Không dùng một `finally` vô điều kiện để bật lại nút. Một callback cũ hoàn tất sau khi lượt mới bắt đầu phải là no-op đối với UI mới.

`AbortController` là kênh yêu cầu hủy mà công việc phải hỗ trợ. Nó không làm mọi hàm tự ngừng và không đảo ngược tác dụng đã xảy ra. Với Fetch, việc hủy chờ ở phía trình duyệt cũng không phải xác nhận rằng hệ thống nhận chưa xử lý. [DOM Standard: aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities), [Fetch Standard: abort fetch](https://fetch.spec.whatwg.org/#abort-fetch)

### Sơ đồ quyền sở hữu của một lượt

Sơ đồ mô tả bộ điều khiển local của bài, không mô tả việc máy chủ thật tuần tự hóa yêu cầu. Nhánh biên nhận cũ không gọi receiver; nhánh lỗi đầu vào chưa làm tăng bộ đếm lượt thử.

```mermaid
flowchart TD
    A["Ý định gửi tới handler của form"] --> B["Hủy mặc định đồng bộ"]
    B --> C{"Instance sống và chưa có active?"}
    C -->|Không| X["Từ chối, không khởi động lượt nhận"]
    C -->|Có| D["Giữ object job trước validation và thu dữ liệu"]
    D --> E{"Dữ liệu hợp lệ và job còn sở hữu?"}
    E -->|Không| Y["Bỏ lượt chưa gửi, chỉ chủ sở hữu được sửa UI"]
    E -->|Có| F["Chọn thao tác logic theo snapshot hiện tại"]
    F --> G{"Thao tác đã có biên nhận?"}
    G -->|Có| H["Công bố lại biên nhận, không tăng lượt thử"]
    G -->|Không| I["Gắn operation, tăng attempt và khóa control"]
    I --> J["Chờ receiver của snapshot đã chụp"]
    J --> K{"Job vẫn là active và chưa bị thu hồi?"}
    K -->|Không| Z["Bỏ kết quả và không mở khóa lượt mới"]
    K -->|Có| L["Kiểm tra biên nhận hoặc giữ trạng thái chưa xác nhận"]
    L --> M["Finally chỉ nhả active nếu còn đúng job"]
    N["Dừng chờ, chỉnh sửa hoặc pagehide"] --> O["Bỏ active trước rồi abort job"]
    O --> Z
    P["Dispose instance"] --> Q["Thu hồi job và abort nhóm host"]
    Q --> Z
```

## 5. Ví dụ hoàn chỉnh: một form, một lượt hiện hành, nhiều lần thử có kiểm soát

### Phạm vi và cách chạy

Tạo một file `pending-form.html` bằng toàn bộ nội dung dưới đây rồi mở qua môi trường phát triển HTTP/HTTPS của bạn.

- Chỉ có các mã bài giả `dom`, `events`, `forms` và số phiên 1–5.
- Không có `fetch`, gửi biểu mẫu HTTP, storage hoặc thư viện bên ngoài.
- Form dùng `method="dialog"` trong một `dialog` đang mở không modal. Nếu chưa có JavaScript, đường mặc định chỉ đóng dialog khi đạt validation, không gửi tới máy chủ.
- Khi JavaScript chạy, handler hủy mặc định và dùng nơi nhận trong bộ nhớ.
- Tải lại trang tạo một thí nghiệm mới, bao gồm sổ nhận và số thứ tự. Mã `sample-op-1` chỉ định danh trong instance mô phỏng, không phải đề xuất khóa toàn cục cho production.
- Cần trình duyệt hiện đại hỗ trợ `FormData(form, submitter)`, `AbortController` và tùy chọn `signal` của listener.

Bốn kịch bản của nơi nhận:

| Kịch bản | Hành vi có chủ đích |
| --- | --- |
| Bình thường | Sau khoảng chờ, áp dụng và trả biên nhận |
| Lỗi trước khi nhận, một lần | Lần thử đầu của mã thao tác bị từ chối trước khi ghi sổ; thử lại có thể thành công |
| Mất xác nhận, một lần | Ghi sổ rồi mới từ chối Promise của lần thử đầu; thử lại cùng mã phải lấy lại biên nhận |
| Trả muộn, không hợp tác hủy | Vẫn hoàn tất khoảng chờ dù signal bị abort; callback UI cũ phải bị loại |

Thời gian 900 và 1800 ms là dữ kiện mô phỏng, không phải cam kết lập lịch của trình duyệt.

### Đầu ra để nghiệm thu ca mẫu

Mỗi hàng bắt đầu từ lần tải mới, trừ chuỗi thao tác được ghi ngay trong hàng. Sổ nhận chỉ cập nhật trên màn hình khi bấm nút đọc; bộ đếm lượt thử không phải bộ đếm click.

| Đầu vào và thao tác | Đầu ra cần quan sát |
| --- | --- |
| dom/2, Bình thường; gửi rồi chờ | attempt = 1; công bố R001 cho dom/2; control mở lại |
| dom/2, Bình thường; gửi rồi gọi API hai lần trước khi xong | attempt = 1; ignored = 2 nếu cả hai yêu cầu tới handler; sổ cuối có một record |
| events/3, Mất xác nhận; đợi lỗi rồi thử lại không đổi dữ liệu | Hai lượt thử, cùng sample-op-1; sổ chỉ có R001; UI chỉ nhận biên nhận khi lần thử sau trả kết quả hợp lệ |
| forms/1, Trả muộn; dừng chờ rồi mở lượt mới | Khi lượt cũ xong trước lượt mới trong fixture, UI vẫn bận cho job mới; không có biên nhận cũ tự chen vào |
| dom/2 đã xác nhận; gửi lại không đổi dữ liệu | Không khởi động lượt nhận mới; giữ cùng biên nhận và attempt |

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phòng thử trạng thái đang gửi</title>
  <style>
    body { max-width: 58rem; margin: 2rem auto; padding: 0 1rem;
      font: 1rem/1.6 system-ui, sans-serif; }
    dialog[open] { position: static; width: auto; margin: 1rem 0;
      border: 1px solid #677; padding: 1rem; }
    label { display: block; margin: .6rem 0; }
    button, select, input { font: inherit; }
    button { margin: .25rem .4rem .25rem 0; }
    :focus-visible { outline: 3px solid #164fbe; outline-offset: 3px; }
    pre { white-space: pre-wrap; overflow-wrap: anywhere;
      background: #f1f4f7; padding: .8rem; }
    #status { min-height: 3em; }
  </style>
</head>
<body>
<main id="lab">
  <h1>Một lượt hiện hành</h1>
  <p>Chỉ dùng dữ liệu mẫu. Không có yêu cầu mạng hay dữ liệu lưu lại.</p>

  <label for="scenario">Kịch bản nhận giả lập</label>
  <select id="scenario">
    <option value="ok">Bình thường</option>
    <option value="fail">Lỗi trước khi nhận, một lần cho mỗi mã</option>
    <option value="lost">Mất xác nhận, một lần cho mỗi mã</option>
    <option value="late">Trả muộn và không hợp tác hủy</option>
  </select>

  <dialog open aria-labelledby="form-title">
    <h2 id="form-title">Kế hoạch đọc mẫu</h2>
    <form id="plan-form" method="dialog" autocomplete="off">
      <fieldset id="fields">
        <legend>Dữ liệu của một thao tác</legend>
        <label>Bài
          <select name="lesson">
            <option value="dom">DOM</option>
            <option value="events">Sự kiện</option>
            <option value="forms">Biểu mẫu</option>
          </select>
        </label>
        <label>Số phiên đọc
          <input name="blocks" type="number"
            min="1" max="5" step="1" value="2" required>
        </label>
      </fieldset>
      <button id="send" type="submit" name="intent" value="save">
        Gửi hoặc thử lại
      </button>
    </form>
  </dialog>

  <div aria-label="Điều khiển thí nghiệm">
    <button id="again" type="button">Thử yêu cầu qua API</button>
    <button id="cancel" type="button" disabled>Dừng chờ lượt hiện tại</button>
    <button id="inspect" type="button">Đọc sổ nhận mô phỏng</button>
    <button id="dispose" type="button">Gỡ hành vi của phòng thử</button>
  </div>
  <p>Nút API được để dùng trong lúc bận để kiểm tra cổng logic.
    Đây không phải cách bố trí bắt buộc cho ứng dụng thật.</p>

  <p id="status" role="status" aria-atomic="true">Chưa có lượt thử.</p>
  <p id="counts"></p>
  <h2>Biên nhận đã công bố gần nhất</h2>
  <pre id="receipt">Chưa có.</pre>
  <h2>Sổ nhận tại lần đọc có chủ đích</h2>
  <pre id="ledger">Bấm Đọc sổ nhận mô phỏng để xem.</pre>
</main>

<script type="module">
function createReceiver() {
  const records = new Map();
  const failedOnce = new Set();
  const lostOnce = new Set();

  function signature(snapshot) {
    return JSON.stringify([snapshot.lesson, snapshot.blocks]);
  }

  function wait(ms, signal, cooperate) {
    return new Promise((resolve, reject) => {
      let finished = false;
      let timer = null;

      function finish(error) {
        if (finished) return;
        finished = true;
        if (timer !== null) clearTimeout(timer);
        if (cooperate) signal.removeEventListener("abort", onAbort);
        if (error) reject(error);
        else resolve();
      }

      function onAbort() {
        finish(signal.reason ??
          new DOMException("Đã dừng chờ.", "AbortError"));
      }

      if (cooperate && signal.aborted) {
        onAbort();
        return;
      }
      if (cooperate) {
        signal.addEventListener("abort", onAbort, { once: true });
      }
      timer = setTimeout(() => {
        if (cooperate && signal.aborted) onAbort();
        else finish();
      }, ms);
    });
  }

  return {
    async send(operation, { signal, scenario }) {
      const cooperate = scenario !== "late";
      await wait(cooperate ? 900 : 1800, signal, cooperate);

      if (cooperate && signal.aborted) {
        throw signal.reason ??
          new DOMException("Đã dừng chờ.", "AbortError");
      }

      const key = operation.key;
      const fingerprint = signature(operation.snapshot);
      const existing = records.get(key);

      if (existing) {
        if (existing.fingerprint !== fingerprint) {
          throw new Error("Cùng mã nhưng khác dữ liệu mẫu.");
        }
        return existing.receipt;
      }

      if (scenario === "fail" && !failedOnce.has(key)) {
        failedOnce.add(key);
        throw new Error("Lỗi mô phỏng trước khi ghi sổ. Có thể thử lại.");
      }

      const receipt = Object.freeze({
        key,
        number: "R" + String(records.size + 1).padStart(3, "0"),
        lesson: operation.snapshot.lesson,
        blocks: operation.snapshot.blocks
      });
      records.set(key, { fingerprint, receipt });

      if (scenario === "lost" && !lostOnce.has(key)) {
        lostOnce.add(key);
        throw new Error(
          "Đã ghi sổ nhưng mất xác nhận mô phỏng. Hãy thử lại cùng dữ liệu."
        );
      }
      return receipt;
    },

    inspect() {
      return Array.from(records.values(), item => ({ ...item.receipt }));
    }
  };
}

function mountLab(root, receiver) {
  const form = root.querySelector("#plan-form");
  const fields = root.querySelector("#fields");
  const send = root.querySelector("#send");
  const again = root.querySelector("#again");
  const cancel = root.querySelector("#cancel");
  const inspect = root.querySelector("#inspect");
  const disposeButton = root.querySelector("#dispose");
  const scenario = root.querySelector("#scenario");
  const status = root.querySelector("#status");
  const counts = root.querySelector("#counts");
  const receiptView = root.querySelector("#receipt");
  const ledger = root.querySelector("#ledger");

  const allowedLessons = new Set(["dom", "events", "forms"]);
  const allowedScenarios = new Set(["ok", "fail", "lost", "late"]);
  const host = new AbortController();

  let disposed = false;
  let active = null;
  let operation = null;
  let operationNo = 0;
  let attemptNo = 0;
  let ignored = 0;
  let lastReceipt = null;

  function listen(target, type, callback) {
    target.addEventListener(type, callback, { signal: host.signal });
  }

  function announce(message) {
    status.textContent = message;
  }

  function paintCounts() {
    counts.textContent =
      "Lượt thử đã khởi động: " + attemptNo +
      "; yêu cầu bị chặn khi bận: " + ignored + ".";
  }

  function paint() {
    const busy = active !== null;
    fields.disabled = disposed || busy;
    send.disabled = disposed || busy;
    scenario.disabled = disposed || busy;
    cancel.disabled = disposed || !busy;
    again.disabled = disposed;
    inspect.disabled = disposed;
    disposeButton.disabled = disposed;
    form.setAttribute("aria-busy", String(busy));
    paintCounts();
    receiptView.textContent = lastReceipt
      ? JSON.stringify(lastReceipt, null, 2)
      : "Chưa có.";
  }

  function owns(job) {
    return !disposed &&
      active === job &&
      !job.controller.signal.aborted;
  }

  function one(data, name) {
    const values = data.getAll(name);
    if (values.length !== 1 || typeof values[0] !== "string") {
      throw new Error("Trường " + name + " phải có đúng một chuỗi.");
    }
    return values[0];
  }

  function readSnapshot(submitter) {
    if (submitter !== null && submitter !== send) {
      throw new Error("Nút gửi không thuộc hợp đồng của phòng thử.");
    }
    const data = submitter === null
      ? new FormData(form)
      : new FormData(form, submitter);

    const allowedNames = new Set(["lesson", "blocks", "intent"]);
    if (Array.from(data.keys()).some(name => !allowedNames.has(name))) {
      throw new Error("Có tên trường ngoài hợp đồng mẫu.");
    }

    const lesson = one(data, "lesson");
    const rawBlocks = one(data, "blocks");
    const intentValues = data.getAll("intent");

    if (submitter === null) {
      if (intentValues.length !== 0) {
        throw new Error("Đường API không có entry intent của nút.");
      }
    } else if (one(data, "intent") !== "save") {
      throw new Error("Ý định của nút không hợp lệ.");
    }

    if (!allowedLessons.has(lesson) || !/^[1-5]$/.test(rawBlocks)) {
      throw new Error("Chọn một mã bài mẫu và số nguyên từ 1 đến 5.");
    }
    return Object.freeze({ lesson, blocks: Number(rawBlocks) });
  }

  function fingerprint(snapshot) {
    return JSON.stringify([snapshot.lesson, snapshot.blocks]);
  }

  function cancelCurrent(message) {
    const job = active;
    if (job === null) return false;
    active = null;
    if (job.operation && !job.operation.receipt) {
      job.operation.state = "uncertain";
    }
    job.controller.abort(
      new DOMException("Chủ sở hữu đã dừng chờ.", "AbortError")
    );
    announce(message);
    paint();
    return true;
  }

  function checkReceipt(value, op) {
    return value !== null &&
      typeof value === "object" &&
      value.key === op.key &&
      typeof value.number === "string" &&
      value.lesson === op.snapshot.lesson &&
      value.blocks === op.snapshot.blocks;
  }

  async function settle(job, mode) {
    try {
      const result = await receiver.send(job.operation, {
        signal: job.controller.signal,
        scenario: mode
      });
      if (!owns(job)) return;
      if (!checkReceipt(result, job.operation)) {
        throw new Error("Biên nhận không khớp snapshot của lượt.");
      }
      job.operation.receipt = result;
      job.operation.state = "confirmed";
      lastReceipt = result;
      announce("Đã xác nhận " + result.number +
        " cho " + result.lesson + "/" + result.blocks + ".");
    } catch (error) {
      if (!owns(job)) return;
      job.operation.state = "uncertain";
      announce(error instanceof Error
        ? error.message
        : "Chưa nhận được xác nhận. Giữ nguyên dữ liệu để thử lại.");
    } finally {
      if (active === job) {
        active = null;
        paint();
      }
    }
  }

  function onSubmit(event) {
    event.preventDefault();
    if (disposed || !event.cancelable || !event.defaultPrevented) return;

    if (active !== null) {
      ignored += 1;
      paintCounts();
      return;
    }

    const job = {
      controller: new AbortController(),
      operation: null
    };
    active = job;

    try {
      if (!form.reportValidity()) {
        if (owns(job)) {
          active = null;
          announce("Dữ liệu chưa đạt ràng buộc của form.");
          paint();
        }
        return;
      }
      if (!owns(job)) return;

      const snapshot = readSnapshot(event.submitter ?? null);
      const mode = scenario.value;
      if (!allowedScenarios.has(mode)) {
        throw new Error("Kịch bản mô phỏng không hợp lệ.");
      }
      if (!owns(job)) return;

      const mark = fingerprint(snapshot);
      if (operation === null || operation.fingerprint !== mark) {
        operationNo += 1;
        operation = {
          key: "sample-op-" + operationNo,
          fingerprint: mark,
          snapshot,
          state: "new",
          receipt: null
        };
      }

      if (operation.receipt !== null) {
        lastReceipt = operation.receipt;
        active = null;
        announce("Dữ liệu này đã được xác nhận: " +
          operation.receipt.number + ". Không tạo lượt thử mới.");
        paint();
        return;
      }

      job.operation = operation;
      operation.state = "pending";
      attemptNo += 1;
      announce("Đang chờ " + operation.key +
        ". Bản nhận là " + snapshot.lesson + "/" + snapshot.blocks + ".");
      paint();
      void settle(job, mode);
    } catch (error) {
      if (!owns(job)) return;
      active = null;
      announce(error instanceof Error
        ? error.message
        : "Không thể thu dữ liệu của biểu mẫu.");
      paint();
    }
  }

  function onEdit() {
    if (disposed) return;
    if (!cancelCurrent(
      "Dữ liệu được sửa khi đang chờ; lượt cũ không được cập nhật view."
    )) {
      announce("Bản đang sửa chưa được xác nhận bằng một lượt mới.");
    }
  }

  function requestFromAPI() {
    if (!disposed) form.requestSubmit();
  }

  function onCancel() {
    cancelCurrent(
      "Đã dừng chờ. Chưa kết luận nơi nhận có áp dụng hay không; " +
      "thử lại cùng dữ liệu dùng lại mã thao tác."
    );
  }

  function onInspect() {
    if (disposed) return;
    ledger.textContent = JSON.stringify(receiver.inspect(), null, 2);
  }

  function onPageHide() {
    if (!disposed) {
      cancelCurrent("Đã rời trang; không tự gửi lại khi quay về.");
    }
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    const job = active;
    active = null;
    if (job !== null) {
      job.controller.abort(
        new DOMException("View đã được gỡ.", "AbortError")
      );
    }
    host.abort();
    announce("Đã gỡ hành vi; nội dung và biên nhận cũ vẫn đọc được.");
    paint();
  }

  listen(form, "submit", onSubmit);
  listen(form, "input", onEdit);
  listen(form, "change", onEdit);
  listen(again, "click", requestFromAPI);
  listen(cancel, "click", onCancel);
  listen(inspect, "click", onInspect);
  listen(disposeButton, "click", dispose);
  listen(window, "pagehide", onPageHide);

  paint();
  return dispose;
}

const root = document.getElementById("lab");
const disposeLab = mountLab(root, createReceiver());
// Khi nhúng vào một view, chủ sở hữu gọi disposeLab() lúc tháo view.
// Không mount lần thứ hai vào cùng root khi instance cũ còn hoạt động.
</script>
</body>
</html>
```

### Hợp đồng của các con số trên giao diện

“Lượt thử đã khởi động” chỉ tăng ngay trước khi gọi nơi nhận, không tăng vì một click, vì một lần validation thất bại hay vì một yêu cầu bị cổng bận loại.

“Yêu cầu bị chặn khi bận” chỉ đếm những yêu cầu đã tới handler khi đang có `active`. Nếu nút disabled khiến một thao tác không phát yêu cầu, bộ đếm đó không tăng. Không dùng nó để suy tổng số lần người dùng định bấm.

“Sổ nhận” là một lần đọc có chủ đích của bộ Map trong mô phỏng, không phải bảng tự cập nhật liên tục. Sau một callback muộn đã mất quyền UI, sổ trên màn hình có thể còn cũ cho tới khi bấm Đọc sổ. Đây là cách tách “view đã biết gì” khỏi “nơi nhận đã làm gì”.

### Vì sao chọn bốn ranh giới thiết kế này?

1. **Giữ chỗ logic trước, khóa control sau:** reportValidity và dựng FormData có thể gọi mã khác; active đã có chủ giúp từ chối yêu cầu lồng, nhưng control vẫn chưa bị loại khỏi tập entry lúc chụp.
2. **Job không phải operation:** mỗi lần thử có controller riêng; thử lại cùng ý định giữ operation. Nhờ đó hủy một lần chờ không xóa dữ kiện để đối chiếu biên nhận đã tồn tại.
3. **Biên nhận gắn snapshot, không gắn ô nhập hiện tại:** checkReceipt đối chiếu key, lesson và blocks của operation. Vùng kết quả được đặt tên là biên nhận gần nhất, không bị trình bày như preview của dữ liệu vừa sửa.
4. **Chỉ chủ sở hữu nhả cổng:** owns kiểm tra trong try/catch; finally đối chiếu đúng object active. Abort host và job có phạm vi khác nhau, nên pagehide không vô tình tháo luôn khả năng tiếp tục của cùng document.

**Biên mất xác nhận:** receiver có thể đã ghi sổ dù Promise bị từ chối. Mẫu giữ nguyên key và dữ liệu để lần thử sau nhận lại record, thay vì tự tạo tác dụng thứ hai. **Biên phản hồi cũ:** kịch bản late bỏ qua abort, nên guard vẫn bắt buộc; quyền cập nhật bị thu hồi không đồng nghĩa công việc vật lý dừng. Hai biên phải thử riêng, không lấy việc nút đổi disabled làm chứng cứ đã xử lý cả hai.

## 6. Đi theo từng đường kết thúc để kiểm chứng thiết kế

### 6.1. Thành công bình thường

Tải lại, giữ `dom/2`, chọn Bình thường rồi Gửi.

- Trong lúc chờ, control dữ liệu và nút gửi native bị khóa, nút Dừng chờ dùng được.
- “Lượt thử” là 1.
- Khi nhận `R001`, control mở lại và biên nhận ghi đúng `dom/2`.
- Bấm Gửi lại mà không đổi dữ liệu: vẫn một lượt thử, vẫn `R001`.
- Đổi sang `events/3` rồi gửi: tạo mã thao tác mới và biên nhận khác.

Đây là chính sách đặt kế hoạch của mẫu, không phải quy tắc phổ quát rằng không bao giờ được gửi hai payload giống nhau.

Biến `operation` chỉ giữ thao tác logic gần nhất, không tra toàn bộ lịch sử theo payload. Nếu đã gửi A, sau đó gửi B, rồi quay lại A, mẫu tạo ba mã thao tác khác nhau. Việc quay lại cùng giá trị sau một ý định khác được coi là ý định mới. Muốn có chính sách khác phải thiết kế nó rõ ràng, không mở rộng lời hứa của bộ nhớ một phần tử này.

### 6.2. Yêu cầu lặp trong khi bận

Trong một lần tải mới, Gửi rồi bấm Thử yêu cầu qua API vài lần trước khi Promise hoàn tất.

Đầu ra quan trọng:

- `attemptNo` vẫn là 1.
- Bộ đếm bị chặn tăng theo những lần API thực sự đi tới handler.
- Không có nhiều lời hẹn “đang chờ” cùng sở hữu UI.
- Sổ nhận cuối cùng có một biên nhận cho mã này.

Nút API cố ý là đường thử cổng logic, không phải lời khuyên giữ mọi lệnh gửi bật trong production. Nếu ứng dụng thật có nhiều đường gọi lệnh, hãy đưa chúng về cùng một bộ điều khiển hoặc cùng một hàm admission có hợp đồng thống nhất.

### 6.3. Lỗi trước khi nhận và thử lại

Chọn Lỗi trước khi nhận, một lần rồi gửi trong một lần tải mới.

Lần đầu báo lỗi; sổ nhận rỗng. Đừng sửa dữ liệu, bấm Gửi hoặc thử lại:

- Số lượt thử lên 2.
- Mã thao tác vẫn là `sample-op-1`.
- Khi thành công, sổ chỉ có `R001`.

Không reset toàn bộ state trong `catch`. Nếu bỏ mất mã thao tác ngay khi lỗi, ứng dụng sẽ không còn biết lần thử kế tiếp có đang tiếp tục một ý định hay tạo ý định mới.

Mẫu không tự retry. Người dùng quyết định thử lại sau khi đã đọc thông báo. Một sản phẩm tự retry cần thêm giới hạn lần thử, khoảng chờ và điều kiện được phép, nhưng các chính sách đó vẫn phải giữ cùng hợp đồng thao tác.

### 6.4. Nơi nhận đã áp dụng nhưng xác nhận bị mất

Tải mới, chọn Mất xác nhận, một lần, gửi rồi đợi thông báo lỗi.

Bấm Đọc sổ: đã có `R001`. Tuy UI chưa công bố thành công, nơi nhận mô phỏng đã ghi sổ.

Bấm Gửi hoặc thử lại mà không đổi dữ liệu:

- Thử lại cùng `sample-op-1`.
- Nơi nhận tìm thấy record cũ với cùng fingerprint và trả lại `R001`.
- Sổ không tăng thành hai record.

Thông điệp “mất xác nhận” ở đây là dữ kiện của kịch bản ta tự tạo. Trong hệ thống thật, timeout hoặc lỗi mạng thường không cho client quyền biết nơi nhận đã ghi hay chưa. Nên dùng ngôn ngữ “chưa xác nhận được” và một đường đối chiếu, thay vì khẳng định “chưa lưu”.

### 6.5. Dừng chờ một tác vụ không hợp tác rồi mở lượt mới

Tải mới, chọn Trả muộn. Gửi, bấm Dừng chờ trước khi nó hoàn tất, sau đó đổi kịch bản về Bình thường nhưng giữ dữ liệu rồi gửi lại.

Lượt mới và lượt cũ có thể còn tồn tại vật lý cùng lúc trong mô phỏng. Tuy nhiên:

- Chỉ object `job` mới được `active` giữ.
- Callback cũ không được thay status, biên nhận hoặc trạng thái disabled của lượt mới.
- Cùng mã thao tác được nơi nhận tra lại; nếu lượt nào đã ghi trước, lượt sau nhận cùng biên nhận.
- Sổ chỉ có một record cho thao tác đó.

Nếu đổi **dữ liệu** sau khi dừng chờ, lần gửi tiếp theo tạo mã mới. Lượt cũ vẫn có thể được nơi nhận áp dụng và lượt mới cũng được áp dụng. Đó không phải lỗi của cổng gửi lặp: người dùng đã tạo hai ý định với dữ liệu khác. UI thật phải làm rõ chính sách khi thay một thao tác chưa biết kết quả, thay vì ngầm hứa rằng thay form sẽ xóa tác dụng cũ.

### 6.6. Gỡ view và quay về từ lịch sử

Gửi kịch bản Trả muộn rồi gỡ hành vi trước khi chờ xong.

Nội dung và biên nhận cũ còn đọc được; nhóm listener đã abort; kết quả muộn không làm view sống lại. Các nút bị khóa vì instance kết thúc.

Với `pagehide`, mẫu chỉ dừng chờ lượt hiện tại, không abort cả nhóm listener host. Nếu cùng document được khôi phục, bộ điều khiển vẫn ở trạng thái nghỉ và không tự gửi lại. Không coi mỗi lần quay lại là một yêu cầu mới. Tải lại document tạo một instance mới; sổ mô phỏng mất theo bộ nhớ của nó.

`pagehide` không được bảo đảm luôn phát, đặc biệt khi hệ điều hành kết thúc trình duyệt. Vì vậy nó không phải cơ chế chốt dữ liệu cuối cùng hay bảo đảm hủy tại nơi nhận; cổng single-flight và hợp đồng thao tác vẫn phải đúng mà không đợi sự kiện rời trang. [MDN: pagehide](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event)

Bài chưa chạy kiểm thử điều hướng, bfcache hay trợ năng trên trình duyệt thực. Các ca đó là ma trận cần thử khi tích hợp, không phải kết quả đã được bảo đảm bởi một kiểm thử Promise.

## 7. Vì sao mẫu không chỉ dùng một Boolean?

Một Boolean là đủ cho một số ví dụ ngắn, nếu toàn bộ công việc không bao giờ được thay thế, hủy hoặc vượt vòng đời. Ở đây object lượt giải quyết các trường hợp khác nhau mà một cờ dễ trộn:

| Tình huống | Điều cần giữ |
| --- | --- |
| Đang thu dữ liệu và có callback lồng | Có chỗ giữ trước khi khóa UI |
| Đang chờ bình thường | Ai được phép nhận kết quả |
| Hủy xong rồi thử lại | Lượt mới khác lượt cũ, thao tác logic có thể vẫn giống |
| Lỗi xác nhận | Mã thao tác chưa bị xóa |
| Thành công xong bấm lại | Nhận ra snapshot đã có biên nhận |
| Gỡ view | Không callback nào được gọi paint lại |

Tên `state` trên operation mô tả thông tin của thao tác: `new`, `pending`, `uncertain`, `confirmed`. Cổng nhận trong mẫu dựa vào `active`, không dựa vào cách phân tích chuỗi status trong DOM.

Đừng đặt DOM thành nguồn chân lý như:

```text
nếu nút đang có chữ “Đang gửi…” thì bỏ qua
```

Nội dung nút có thể được dịch, thay để cải thiện trải nghiệm hoặc chưa kịp phản ánh lỗi. Model thuần dễ kiểm thử hơn và không buộc logic nghiệp vụ phụ thuộc văn bản trình bày.

### Lựa chọn khác: từ chối, thay thế hay xếp hàng?

Mẫu chọn **từ chối yêu cầu mới khi còn active**. Đây là single-flight của instance.

- **Thay thế lượt cũ** phù hợp một số truy vấn tra cứu, nhưng không tự an toàn cho một thao tác có tác dụng ở nơi nhận.
- **Xếp hàng** cần snapshot riêng cho từng mục, giới hạn hàng và chính sách hủy. Không tạo hàng vô hạn chỉ vì người dùng bấm nhanh.
- **Gộp theo dữ liệu** cần hợp đồng nói rõ thế nào là cùng thao tác; không so chuỗi JSON một cách tùy tiện cho mọi nghiệp vụ.
- **Chặn trong một khoảng thời gian** chỉ là throttle/debounce. Hết khoảng đó, yêu cầu vẫn có thể đang chờ. Nó không thay cổng active và không thay quy tắc nơi nhận.

Đừng thêm cả bốn chiến lược trong cùng handler mà không chỉ ra chiến lược nào quyết định ở mỗi trạng thái.

## 8. Khi nối một API thật, trách nhiệm được mở rộng ở đâu?

Không cần gửi mạng để thấy giới hạn của mẫu:

1. **Bộ Map chỉ sống trong instance.** Tab khác hoặc document khác không chia sẻ nó.
2. **Mã sample không có phạm vi toàn hệ thống.** Backend cần hợp đồng khóa, thời hạn, phạm vi người dùng và cách ràng buộc với payload.
3. **Tra rồi ghi trong mock là một đoạn đồng bộ.** Nơi nhận thật cần bảo đảm nguyên tử phù hợp để hai yêu cầu đồng thời không cùng tạo tác dụng.
4. **Fingerprint của mẫu chỉ gồm hai trường cố định.** Payload thực có thể cần chuẩn hóa theo schema; không dùng một phép serialize ngẫu nhiên như định nghĩa nghiệp vụ.
5. **Abort phía client không hoàn tác phía server.** Nếu chưa biết kết quả, UI cần trạng thái chưa xác nhận và cách đối chiếu.
6. **HTTP thành công chưa đủ thay giải mã kết quả.** Phản hồi cần được xác nhận hình dạng và liên hệ với thao tác đang chờ trước khi công bố.
7. **Giữ dữ liệu không phải giữ mọi thứ.** Chỉ chụp trường cần thiết; không ghi thông tin cá nhân, token hay toàn bộ payload vào log để “chống lặp”.

Không suy từ việc dùng POST rằng thao tác tự có tính lặp an toàn; điều đó phụ thuộc hợp đồng của ứng dụng và nơi nhận. [MDN: POST](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/POST)

Trong sản phẩm, một thông báo lỗi nên trả lời: bản đang sửa còn không, lần thử hiện tại đã kết thúc chưa, có biết tác dụng ở nơi nhận không, và người dùng nên làm gì tiếp theo. Không tự xóa form và bắt nhập lại để giải quyết một lỗi nhận phản hồi.

### Tách “hủy chờ” với “hủy thao tác”

Nút trong mẫu được đặt tên Dừng chờ, không phải Hủy kế hoạch. Nó chỉ thu hồi quyền chờ của lượt phía client và yêu cầu receiver hợp tác.

Nếu sản phẩm thật cần hủy thao tác đã được nơi nhận tiếp nhận, đó là một lệnh nghiệp vụ khác với kết quả riêng. Cần trạng thái, quyền và xác nhận phù hợp; không lấy việc controller đã aborted làm biên nhận hủy.

## 9. Trạng thái phải hiểu được cả khi không nhìn thấy vòng xoay

Mẫu có `role="status"` đặt ngoài form đang `aria-busy`. Mục đích là thông báo các thay đổi như đang chờ, đã nhận hay chưa xác nhận mà không tự chuyển focus mỗi lần Promise xong. Cần thử bằng công nghệ hỗ trợ thực tế trong ứng dụng. [W3C WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Các quyết định UX khác:

- Control dữ liệu bị khóa khi bận để snapshot không bị đổi qua thao tác bình thường.
- Nút Dừng chờ nằm ngoài fieldset dữ liệu, nên vẫn có thể kích hoạt.
- Nội dung kết quả dùng text, không chỉ màu.
- Không giật focus về nút Gửi khi callback hoàn tất.
- Giữ biên nhận trước cùng snapshot của nó; thông báo mới không làm người đọc tưởng đó là kết quả của form hiện tại.
- Khi gỡ, giữ HTML tĩnh để vẫn đọc được bài thử.

`aria-busy` không phải lớp khóa của ứng dụng. Việc đặt nó trên một vùng còn có thể ảnh hưởng thời điểm công nghệ hỗ trợ công bố thay đổi trong vùng. Chọn phạm vi có chủ đích, không bọc toàn bộ trang và mọi thông báo chờ vào cùng một vùng busy. [MDN: aria-busy](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-busy)

## Lỗi thường gặp và cách sửa

Đếm riêng ý định tới handler, lượt thực sự gọi receiver và record đã áp dụng. Ba số này giúp định vị lỗi thay vì thêm disabled ở mọi nút.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| Bấm nhanh tạo hai lượt nhận | Cổng được đặt sau await hoặc chỉ nằm trong click; hai đường có thể cùng nhận việc | Dùng submit làm cổng chung, đặt active trước chờ và trước callback thu dữ liệu; chỉ mount một chủ trên form |
| Thiếu lesson hoặc blocks sau khi thêm trạng thái tải | Fieldset đã disabled trước khi dựng FormData, khiến control không tham gia entry | Giữ chỗ logic, chụp và giải mã trước; sau đó mới khóa UI, đọc submitter riêng theo hợp đồng |
| Kết quả cũ bật lại nút khi lượt mới vẫn chờ | Finally vô điều kiện hoặc chỉ nhìn Boolean busy, không nhận ra busy thuộc job khác | Chỉ nhả cổng khi active === job; kiểm tra owns trước mọi thông báo kết quả |
| Mỗi lần Thử lại có record mới dù cùng ý định | Catch xóa operation hoặc mỗi lần gọi luôn tạo key; nơi nhận mất căn cứ liên hệ lượt trước | Giữ key và snapshot của cùng operation khi chưa xác nhận; nội dung mới dùng key mới theo chính sách |
| Dừng chờ nhưng sổ nhận vẫn có thêm record | Công việc không hợp tác hoặc đã có tác dụng trước khi abort; hủy chờ bị hiểu thành hoàn tác | Báo chưa kết luận kết quả, cho đối chiếu/thử lại cùng key; không che record hoặc khẳng định chưa lưu |
| Sửa form làm biên nhận cũ trông như kết quả mới | Vùng lịch sử không ghi rõ snapshot được xác nhận, hoặc callback đọc lại value hiện tại | Ghi lesson/blocks trong biên nhận và đặt nhãn lịch sử; preview hiện tại là vùng riêng nếu cần |
| View đã gỡ còn báo lỗi Promise chưa xử lý | Gỡ listener không xử lý hộ công việc async đã khởi động | Giữ catch/finally cho settle, thu hồi job và host đúng phạm vi; callback cũ vẫn kết thúc nhưng không paint |
| Chỉ đổi aria-busy hoặc khóa con trỏ rồi coi đã chống lặp | Thuộc tính trình bày/trợ năng không tạo cổng nghiệp vụ và không chặn mọi đường gọi | Duy trì active trong model; disabled phục vụ trải nghiệm, role=status ngoài vùng busy thông báo mà không giật focus |

## Bài thực hành

Mỗi bài dưới đây dùng một lần tải mới hoặc một fixture mới. Không cộng dồn counters và sổ nhận giữa các bài. Chỉ dùng dữ liệu mẫu của bài.

### Bài 1. Phân biệt bị chặn với không được phát

Đầu vào: `dom/2`, Bình thường, sổ rỗng. Bắt đầu một lượt rồi kích hoạt nút API hai lần trong thời gian chờ. Không đổi dữ liệu.

Yêu cầu: dự đoán số lượt thử, số yêu cầu bị chặn đã tới handler và số record sau khi hoàn tất. Giải thích vì sao bấm một nút native đang disabled không nhất thiết làm bộ đếm bị chặn tăng.

### Bài 2. Thử lại sau khi mất xác nhận

Đầu vào: `events/3`, Mất xác nhận một lần, sổ rỗng. Gửi, đợi lỗi, đọc sổ rồi thử lại cùng dữ liệu.

Yêu cầu: ghi mã thao tác ở hai lần thử, số lượt thử, số record, và số biên nhận được công bố cuối cùng. Không dùng thao tác reset để làm mất chứng cứ lần đầu đã ghi sổ.

### Bài 3. Callback cũ không được mở khóa lượt mới

Đầu vào: `forms/1`, kịch bản Trả muộn. Hủy chờ trước khi hoàn tất; bắt đầu lượt mới cùng dữ liệu. Dùng fixture điều khiển được thứ tự để cho Promise cũ hoàn tất khi Promise mới vẫn đang chờ.

Yêu cầu: tại thời điểm Promise cũ hoàn tất, chỉ ra giá trị logic của active, trạng thái control và biên nhận được phép công bố. Nếu bỏ điều kiện trong finally, lỗi gì có thể xuất hiện?

### Bài 4. Cùng mã nhưng khác dữ liệu là lỗi hợp đồng

Đầu vào: một receiver mới. Gọi bằng các object thao tác giả do bạn tự tạo trong fixture: lần đầu key `test-op-1`, snapshot `dom/2`; sau đó cùng key nhưng snapshot `forms/4`. Không sửa demo để nhận key từ một control tự do.

Yêu cầu: mô tả kết quả mong đợi của lần thứ hai, số record trong sổ và vì sao âm thầm trả biên nhận cũ hoặc âm thầm ghi đè đều gây hiểu nhầm. Bổ sung một ca cùng key/cùng snapshot để đối chiếu.

### Bài 5. Kết thúc instance khi còn công việc không hợp tác

Đầu vào: một lượt Trả muộn đang chờ và chưa có biên nhận UI. Gọi hàm dispose, sau đó cho receiver hoàn tất.

Yêu cầu: liệt kê phần nào có thể tiếp tục trong mock, phần nào không còn được đổi, và tám đăng ký listener của mount thuộc về ai. Nêu rõ tại sao không cần phát một submit giả để “báo gỡ”.


<details>
<summary>Đáp án gợi ý cho năm bài thực hành</summary>

### Đáp án bài 1

Với đúng hai lệnh API tới handler khi lượt đầu còn active: attemptNo = 1, ignored = 2; khi receiver thành công, sổ có một record và UI công bố R001 cho dom/2. Handler tăng ignored rồi return trước lúc gọi receiver. Một thao tác không phát submit vì nút native disabled thì không tới nhánh đó và không tăng ignored; đừng suy số ý định của con người từ bộ đếm sự kiện.

### Đáp án bài 2

Cả hai lượt dùng sample-op-1, snapshot events/3. Sau lượt đầu: attemptNo = 1, sổ đã có R001 nhưng receipt UI vẫn chưa có; operation.state là uncertain. Sau thử lại: attemptNo = 2, sổ vẫn một record, UI công bố R001 cho events/3. Receiver tra key/fingerprint trước nhánh lostOnce nên trả biên nhận đã tồn tại, không ghi lại. Đây là kết quả đã biết của mock; lỗi nhận phản hồi ngoài thực tế chưa cho quyền kết luận nơi nhận có ghi hay chưa.

### Đáp án bài 3

active vẫn trỏ object job mới, fieldset/send/scenario vẫn disabled, cancel còn dùng được và receipt UI vẫn chưa có trong fixture mới này. Lượt cũ không qua owns; finally của nó cũng không thỏa active === job. Nếu finally cũ tự đặt active = null và paint, cổng mới bị mở sớm; lượt thứ ba có thể được nhận dù job mới chưa xong, còn kết quả hợp lệ của job mới lại bị coi là không sở hữu.

Để kiểm thử, chụp text của status/receipt và disabled ngay trước khi resolve Promise cũ; sau các microtask, các giá trị phải giữ nguyên và receiver chưa nhận thêm lời gọi. Sau đó mới resolve lượt mới để kiểm tra đường hoàn tất hợp lệ. Không phụ thuộc timer chạy đúng 900 hoặc 1800 ms.

### Đáp án bài 4

Dùng cùng scenario ok và signal chưa abort cho các lần gọi độc lập. Lần đầu test-op-1/dom/2 tạo R001. Lần thứ hai cùng key nhưng forms/4 phải reject với lỗi khác dữ liệu; sổ vẫn một record dom/2. Ca đối chiếu cùng key/dom/2 trả lại cùng R001, không tăng records. Trả biên nhận dom/2 cho forms/4 làm người gọi tưởng dữ liệu mới đã nhận; ghi đè lại phá ràng buộc key–snapshot và xóa lịch sử của kết quả cũ. Kiểm tra điều này trong receiver mới bằng dữ liệu cố định, không thêm ô cho người dùng tùy ý nhập key vào demo.

### Đáp án bài 5

Receiver late có thể hoàn tất timer và ghi sổ trong bộ nhớ riêng; nó không hứa hợp tác signal. Instance đã disposed, active đã null, host đã abort; không được đổi status, receipt, counters hoặc mở lại control từ kết quả đó. Tám đăng ký của mount gồm submit/input/change trên form, click trên again/cancel/inspect/disposeButton và pagehide trên window; tất cả dùng signal host. Listener abort tạm thời bên trong wait là tài nguyên riêng của receiver, không thuộc con số tám này.

Gọi dispose hai lần phải an toàn. Dispose là lệnh của chủ sở hữu, không cần tạo submit giả: phát submit có thể khởi động đường nhận ý định, còn mục đích ở đây là kết thúc quyền nhận. Sau gỡ, HTML và biên nhận trước còn đọc được; dữ liệu trong bộ nhớ mất khi document bị hủy hoặc tải lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao debounce hoặc disabled không đủ diễn đạt single-flight của một instance?
2. Vì sao cần giữ chỗ active trước FormData nhưng chưa disabled fieldset ở thời điểm đó?
3. Khi A đã bị dừng chờ và B đang chạy, kiểm tra busy là true có cho A quyền báo thành công không?
4. Hai payload có giá trị giống nhau có luôn là cùng một ý định không? Trong mẫu, A rồi B rồi A được xử lý ra sao?
5. Tại sao operation.state = uncertain không đồng nghĩa nơi nhận chắc chắn chưa áp dụng?
6. Vì sao phải phân biệt host, job và receiver khi gỡ view hoặc pagehide?

<details>
<summary>Đáp án nhanh và lý do</summary>

1. Debounce chỉ chọn thời điểm theo khoảng chờ, còn disabled chỉ ảnh hưởng các đường giao diện nhất định. Single-flight cần cổng active mà mọi đường nhận công việc dùng chung, đóng tới khi lượt hiện hành kết thúc hoặc mất quyền.
2. Constructor có thể giao callback formdata, nên cổng cần tồn tại để chống yêu cầu gọi lồng. Disabled trước constructor lại có thể loại control khỏi entry list. Hai bước giữ chỗ và khóa UI có mục tiêu khác nhau.
3. Không. Busy có thể thuộc B. A phải đối chiếu object job của mình với active và kiểm tra vòng đời/signal; finally cũng phải giữ cùng ranh giới đó.
4. Không: ý định là hợp đồng nghiệp vụ, không chỉ phép so object. Mẫu chỉ giữ operation gần nhất nên A–B–A tạo ba key; nó không tra toàn bộ lịch sử theo fingerprint.
5. Uncertain là kiến thức phía client: chưa có biên nhận hợp lệ để công bố. Ở lost, sổ đã ghi trước khi Promise reject; ở fail thì chưa ghi. Ngoài mock, cùng biểu hiện lỗi có thể không phân biệt được hai trường hợp.
6. Host sở hữu các listener sống theo instance; job sở hữu một lần chờ; receiver có thể còn công việc/tác dụng riêng. Pagehide chỉ thu hồi job và không tự gửi lại; dispose thu hồi cả host. Không thao tác nào tự chứng minh receiver đã hoàn tác.

</details>

## Checklist trước khi xuất bản

- [ ] Nút submit và đường API hội tụ vào đúng một cổng; mỗi root chỉ có một mount đang sở hữu.
- [ ] Active được giữ trước validation/thu dữ liệu, kiểm tra lại quyền sau callback có thể gọi lồng.
- [ ] Snapshot được giải mã đúng lesson/blocks/intent trước khi disabled control; callback sau chờ không đọc lại input để đoán dữ liệu cũ.
- [ ] Hai API request trong lúc bận không tăng attempt; ignored chỉ đếm lần thật sự tới handler.
- [ ] Ca lost rồi retry giữ key/snapshot và chỉ có một record ở receiver mô phỏng.
- [ ] Cùng key nhưng khác dữ liệu bị từ chối; chính sách A–B–A không được quảng bá như dedup lịch sử toàn cục.
- [ ] Resolve và reject của job đã mất quyền không sửa status, receipt, disabled hoặc active của job mới.
- [ ] Finally chỉ nhả đúng object job; hủy bỏ active trước khi abort signal.
- [ ] Dừng chờ dùng ngôn ngữ chưa xác nhận, không hứa hoàn tác tác dụng nơi nhận.
- [ ] Dispose lặp lại không lỗi; tám listener host được thu hồi và callback muộn không hồi sinh UI.
- [ ] Status có nội dung phân biệt snapshot, nằm ngoài vùng busy và không giật focus khi Promise xong.
- [ ] Kiểm thử browser native validation, bàn phím, điều hướng và trợ năng được ghi riêng với bằng chứng; mock không được báo như thử trình duyệt thật.

## 10. Mô hình cần giữ lại

Chống gửi lặp không nằm ở một mẹo sự kiện. Nó là chuỗi quyền sở hữu:

- Nhận ý định ở một cổng chung và giữ chỗ trước khi chờ.
- Thu đúng snapshot trước khi khóa UI.
- Phân biệt lượt thử với thao tác logic.
- Gắn kết quả vào đúng lượt còn hiện hành.
- Chỉ chủ sở hữu hiện tại được mở khóa.
- Thử lại theo hợp đồng, không suy thất bại nghiệp vụ chỉ từ lỗi nhận phản hồi.
- Dọn listener, thu hồi quyền và không tự gửi lại khi view quay về.
- Để nơi nhận thật chịu trách nhiệm cho bảo đảm xử lý lặp trong phạm vi của nó.

Khi viết kiểm thử, đừng chỉ khẳng định “nút đã disabled”. Hãy chứng minh không có lời gọi nhận thứ hai, dữ liệu chụp đúng, callback muộn bị loại và sổ nhận không tăng ngoài chính sách thao tác đã chọn.

## Tài liệu tham khảo

- [HTML Standard: HTMLFormElement](https://html.spec.whatwg.org/multipage/forms.html#the-form-element): API form và đường requestSubmit; nguồn chuẩn để phân biệt sự kiện với lệnh điều khiển.
- [HTML Standard: Form submission algorithm](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#form-submission-algorithm): validation, submitter, sự kiện submit, dựng entry list và nhánh method dialog.
- [MDN: submit event](https://developer.mozilla.org/en-US/docs/Web/API/HTMLFormElement/submit_event): các đường kích hoạt và trường hợp validation dừng trước submit.
- [MDN: SubmitEvent.submitter](https://developer.mozilla.org/en-US/docs/Web/API/SubmitEvent/submitter): đích đọc ý định của nút và trường hợp null.
- [MDN: FormData constructor](https://developer.mozilla.org/en-US/docs/Web/API/FormData/FormData): dữ liệu của form/submitter, điều kiện xuất hiện trong tập entry.
- [MDN: disabled](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/disabled): tác động lên khả năng dùng control, focus và dữ liệu được đưa vào form.
- [DOM Standard: Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities) và [MDN: AbortController.abort](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort): signal, lý do hủy và giới hạn hợp tác.
- [Fetch Standard: Abort fetch](https://fetch.spec.whatwg.org/#abort-fetch): phân biệt việc kết thúc chờ ở client với hợp đồng xử lý nghiệp vụ của một nơi nhận.
- [MDN: POST](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods/POST): phương thức HTTP không tự tạo ra chính sách lặp an toàn cho một nghiệp vụ.
- [W3C WAI: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) và [MDN: aria-busy](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Attributes/aria-busy): phản hồi trạng thái mà không giật focus và phạm vi vùng đang cập nhật.
- [MDN: pagehide event](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event): tra giới hạn độ tin cậy và phân biệt tín hiệu rời trang với bảo đảm kết thúc công việc.
