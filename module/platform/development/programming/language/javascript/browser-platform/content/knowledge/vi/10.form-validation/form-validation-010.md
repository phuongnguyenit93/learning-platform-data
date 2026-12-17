# Kết hợp xác thực phía trình duyệt với xác thực phía máy chủ

> **Trọng tâm bài học:** phối hợp phản hồi nhanh ở biểu mẫu với bộ kiểm tra độc lập của dịch vụ, dựa trên cùng hợp đồng về kiểu, miền giá trị và quy tắc nghiệp vụ. **Nguyên tắc cốt lõi:** giao diện giúp người dùng sửa dữ liệu, còn dịch vụ có thẩm quyền quyết định chấp nhận; chỉ hiển thị kết quả sau khi xác nhận đúng hợp đồng và đúng phiên bản bản nhập.

## Mục tiêu học tập

Sau khi học, bạn có thể:

- Chia một bộ quy tắc thành ràng buộc nhập liệu, quy tắc nghiệp vụ và quy tắc phụ thuộc trạng thái phía dịch vụ.
- Biến giá trị trong DOM thành một đối tượng gửi đi có kiểu và đơn vị rõ ràng.
- Phối hợp Constraint Validation API với kết quả kiểm tra từ một dịch vụ bất đồng bộ.
- Phân biệt lỗi theo trường, lỗi chung của biểu mẫu và lỗi chưa nhận được kết quả đáng tin cậy.
- Giữ thông báo lỗi gắn với đúng phiên bản dữ liệu mà người dùng đã gửi.
- Kiểm thử hai lớp kiểm tra một cách độc lập bằng dữ liệu học tập vô hại.

## 1. Bối cảnh và phạm vi

Một biểu mẫu có thể phản hồi rất nhanh nhưng vẫn chưa đủ điều kiện để hệ thống chấp nhận dữ liệu. Ngược lại, chỉ đợi máy chủ báo mọi lỗi sẽ khiến người dùng mất thời gian cho những lỗi đơn giản như bỏ trống một ô. Cách phối hợp đúng không phải chọn một trong hai, mà phân công rõ: **trình duyệt giúp người dùng nhập đúng; máy chủ quyết định dữ liệu có được chấp nhận hay không**.

Trong bài này, “xác thực biểu mẫu” có nghĩa là kiểm tra tính hợp lệ của dữ liệu (*validation*), không phải xác minh danh tính người dùng (*authentication*). Hai khái niệm này cần được tách biệt khi thiết kế ứng dụng JavaScript trong trình duyệt.

Bạn cần biết `submit`, `preventDefault()`, Promise, `async`/`await` và thao tác DOM cơ bản. Không cần dựng máy chủ, tài khoản, cơ sở dữ liệu hay cài thư viện cho ví dụ của bài.

> **Phạm vi thực hành:** toàn bộ ví dụ chạy trong một tệp HTML cục bộ, không gửi yêu cầu mạng. “Dịch vụ” là hàm mô phỏng việc kiểm tra dữ liệu kế hoạch học tập hư cấu. Vì mã của cả hai lớp đều nằm trong trình duyệt, ví dụ này **không tạo ra ranh giới tin cậy máy khách–máy chủ thực sự**. Khi triển khai thật, phần kiểm tra có thẩm quyền phải chạy độc lập ở phía máy chủ.

## 2. Hai lớp cùng kiểm tra, nhưng không cùng trách nhiệm

### 2.1. Trình duyệt: giảm công sửa lỗi

Các thuộc tính HTML như `required`, `min`, `max` và `step` mô tả điều kiện nhập. JavaScript có thể bổ sung quan hệ giữa nhiều trường và phản hồi dễ hiểu. MDN phân biệt rõ lợi ích trải nghiệm này với trách nhiệm kiểm tra dữ liệu ở phía máy chủ; thành công ở lớp giao diện không thay thế kiểm tra phía dịch vụ. [MDN: Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation)

Ví dụ, người học nhập số buổi bằng `0`: phản hồi ngay ở ô nhập tốt hơn việc phải đợi một vòng xử lý từ xa. Trình duyệt cũng là nơi thích hợp để đặt tiêu điểm vào lỗi, giữ nguyên nội dung đã nhập và thông báo đang xử lý.

### 2.2. Máy chủ: quyết định chấp nhận

Máy chủ cần tự áp dụng hợp đồng dữ liệu lên từng yêu cầu nhận được. Nó không suy ra rằng dữ liệu hợp lệ chỉ vì một giao diện đã hiển thị dấu tích xanh. Đầu vào phải được giải mã, kiểm tra kiểu, miền giá trị và quy tắc nghiệp vụ trước khi được dùng cho thao tác tiếp theo.

Ngoài các điều kiện tĩnh, máy chủ có thể biết những dữ kiện mà giao diện không có hoặc đã cũ: giới hạn của một chương trình học, số buổi còn mở trong đợt hiện tại, hoặc phiên bản quy định đang áp dụng. Trong hệ thống ghi dữ liệu, việc kiểm tra trạng thái và ghi nhận kết quả còn cần phối hợp với cơ chế nhất quán của tầng lưu trữ.

### 2.3. Bảng phân công

| Việc cần làm | Trình duyệt | Dịch vụ có thẩm quyền |
|---|---|---|
| Cho biết trường bắt buộc và đơn vị nhập | Hiển thị trước khi nhập | Có cùng quy định trong hợp đồng |
| Kiểm tra số nguyên, khoảng cho phép | Phản hồi nhanh | Tự kiểm tra lại đầu vào đã giải mã |
| Kiểm tra quan hệ tổng thời lượng | Báo sớm nếu có đủ dữ kiện | Áp dụng lại quy tắc nghiệp vụ |
| Kiểm tra giới hạn theo đợt hiện tại | Có thể hiển thị gợi ý | Tra trạng thái hiện tại và quyết định |
| Giữ bản nhập khi có lỗi | Có | Không yêu cầu gửi lại dữ liệu không cần thiết |
| Chỉ xác nhận thành công sau kết quả hợp lệ | Có | Trả kết quả có cấu trúc theo hợp đồng |

“Kiểm tra lại” không phải lãng phí: hai lớp phục vụ hai mục đích khác nhau. Điều cần tránh là **hai bản quy tắc mâu thuẫn**, chứ không phải sự hiện diện của hai lớp.

### 2.4. Sơ đồ phối hợp và các điểm dừng

```mermaid
flowchart TD
    A["Người dùng nhập hoặc sửa kế hoạch"] --> B{"Ràng buộc HTML đạt?"}
    B -->|Không| C["Chỉ rõ nơi sửa và giữ bản nhập"]
    C --> A
    B -->|Có| D["Chụp ba trường đúng kiểu và revision"]
    D --> E{"Tổng thời lượng đạt?"}
    E -->|Không| C
    E -->|Có| F["Dịch vụ mô phỏng kiểm tra độc lập"]
    F --> G{"Bản nhập vẫn cùng revision?"}
    G -->|Không| H["Bỏ kết quả cũ và mời kiểm tra lại"]
    H --> A
    G -->|Có| I{"Phản hồi đúng hợp đồng?"}
    I -->|Không| J["Báo chưa có kết quả hợp lệ và giữ dữ liệu"]
    J --> A
    I -->|Có| K{"Nhánh kết quả nào?"}
    K -->|invalid| L["Hiện lỗi theo trường và lỗi chung"]
    L --> A
    K -->|accepted| M["Xác nhận đề xuất được chấp nhận trong mô phỏng"]
```

Sơ đồ mô tả luồng có kiểm soát của ví dụ, không phải một kết nối mạng. Mỗi điểm dừng trả lời một câu hỏi khác nhau: dữ liệu nhập có nghĩa chưa, quy tắc có đạt không, kết quả còn liên quan không và phản hồi có dùng được không. Nút kiểm tra được mở lại khi lượt bất đồng bộ kết thúc, kể cả nhánh bỏ kết quả cũ hoặc không giải mã được phản hồi.

## 3. Thiết kế hợp đồng trước khi viết giao diện

Ta xây biểu mẫu đề xuất một kế hoạch học hư cấu. Đầu vào dịch vụ là một đối tượng có đúng ba thuộc tính:

| Thuộc tính | Kiểu trong đối tượng | Quy tắc tĩnh | Ý nghĩa |
|---|---|---|---|
| `theme` | Chuỗi | Một trong `dom`, `events` | Chủ đề học |
| `sessions` | Number nguyên | Từ 1 đến 8 | Số buổi |
| `minutesPerSession` | Number nguyên | Từ 15 đến 90, chia hết cho 15 | Phút mỗi buổi |

Quy tắc kết hợp: `sessions × minutesPerSession` không vượt quá **180 phút**.

Dữ kiện riêng của dịch vụ mô phỏng: đợt DOM hiện chấp nhận tối đa **6 buổi**, đợt Sự kiện tối đa **3 buổi**. Đây là dữ kiện hư cấu được cố định trong mã để kết quả thực hành lặp lại được, không phải thông tin về khóa học có thật. HTML vẫn có giới hạn chung là 8; phản hồi của dịch vụ sẽ giải thích giới hạn cụ thể của đợt.

Một đối tượng đầu vào hợp lệ về cấu trúc:

```json
{
  "theme": "dom",
  "sessions": 3,
  "minutesPerSession": 30
}
```

Chú ý `3` là Number, không phải chuỗi `"3"`. Ở giao diện, `.value` thường là chuỗi; ô số cung cấp `.valueAsNumber`. Dịch vụ của ví dụ yêu cầu đúng kiểu Number và không tự chuyển chuỗi thành số.

`Number.isInteger()` không thực hiện chuyển kiểu: chuỗi số không được coi là số nguyên; `NaN` và vô cực cũng không đạt. Khi kiểm tra giới hạn nghiệp vụ, vẫn cần kiểm tra khoảng bên cạnh tính nguyên. [MDN: Number.isInteger()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isInteger)

### Hợp đồng kết quả của ví dụ

Đây là định dạng riêng phục vụ bài học, không phải định dạng lỗi chuẩn bắt buộc cho mọi API:

```js
// Chấp nhận đề xuất; không phải xác nhận đã ghi vào cơ sở dữ liệu.
const acceptedExample = { kind: "accepted", totalMinutes: 90 };

// Không chấp nhận; trường nào sai có thông báo riêng.
const invalidExample = {
  kind: "invalid",
  fieldErrors: {
    sessions: "Đợt chủ đề này hiện nhận tối đa 6 buổi."
  },
  formError: "Hãy điều chỉnh kế hoạch theo các thông báo bên dưới."
};
```

Cần thống nhất trước những câu hỏi sau:

1. Tên trường trong phản hồi có trùng với tên trong hợp đồng đầu vào không?
2. Một trường có một hay nhiều lỗi? Ví dụ chọn một thông báo ưu tiên cho mỗi trường.
3. Lỗi không gắn được với một ô sẽ hiển thị ở đâu?
4. Kết quả thành công có nghĩa “đã kiểm tra”, “đã nhận xử lý” hay “đã lưu”? Ví dụ chỉ có nghĩa **đề xuất đã được chấp nhận trong mô phỏng**.

## 4. Ví dụ hoàn chỉnh: một tệp HTML, hai bộ kiểm tra

Lưu mã dưới đây thành một tệp HTML rồi mở bằng trình duyệt hiện đại. Không có `fetch`, thư viện ngoài hay địa chỉ dịch vụ. Hàm `simulateService()` chỉ tách bản dữ liệu đầu vào, chờ một khoảng ngắn rồi gọi bộ kiểm tra độc lập.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phối hợp hai lớp kiểm tra kế hoạch học</title>
  <style>
    body { font: 1rem/1.6 system-ui, sans-serif; max-width: 44rem;
      margin: 2rem auto; padding: 0 1rem; }
    label { display: block; font-weight: 650; margin-top: 1rem; }
    input, select, button { font: inherit; padding: .4rem; }
    input, select { display: block; max-width: 100%; }
    button { margin-top: 1rem; }
    .hint { margin: .25rem 0; }
    [aria-invalid="true"] { border: 2px solid #9a241c; }
    #errors { border: 2px solid #9a241c; padding: 1rem; margin-top: 1rem; }
    :focus-visible { outline: 3px solid #135cad; outline-offset: 3px; }
  </style>
</head>
<body>
  <h1>Đề xuất kế hoạch học</h1>
  <p>Đây là mô phỏng cục bộ. Tổng thời lượng tối đa 180 phút.</p>

  <form id="planForm">
    <label for="theme">Chủ đề</label>
    <select id="theme" name="theme" required>
      <option value="">Chọn chủ đề</option>
      <option value="dom">DOM</option>
      <option value="events">Sự kiện</option>
    </select>

    <label for="sessions">Số buổi</label>
    <input id="sessions" name="sessions" type="number"
      min="1" max="8" step="1" required aria-describedby="sessionsHint">
    <p id="sessionsHint" class="hint">Nhập số nguyên từ 1 đến 8.</p>

    <label for="minutesPerSession">Phút mỗi buổi</label>
    <input id="minutesPerSession" name="minutesPerSession" type="number"
      min="15" max="90" step="15" required aria-describedby="minutesHint">
    <p id="minutesHint" class="hint">15, 30, 45, 60, 75 hoặc 90 phút.</p>

    <button id="checkButton" type="submit">Kiểm tra đề xuất</button>
  </form>

  <p id="status" role="status" aria-live="polite" aria-atomic="true"></p>
  <section id="errors" aria-labelledby="errorHeading" tabindex="-1" hidden>
    <h2 id="errorHeading">Kế hoạch cần điều chỉnh</h2>
    <p id="formError"></p>
    <ul id="errorList"></ul>
  </section>

  <script>
    // ---- Phần mô phỏng dịch vụ: không đọc DOM hay validity của ô nhập. ----
    function isRecord(value) {
      return value !== null && typeof value === "object"
        && !Array.isArray(value);
    }

    function invalidResult(fieldErrors, formError) {
      return { kind: "invalid", fieldErrors, formError };
    }

    function validatePlanRequest(data) {
      const names = ["theme", "sessions", "minutesPerSession"];
      if (!isRecord(data)
          || Object.keys(data).length !== names.length
          || !names.every(name => Object.hasOwn(data, name))) {
        return invalidResult({}, "Dữ liệu kế hoạch chưa đúng cấu trúc.");
      }

      const errors = {};
      const supportedThemes = ["dom", "events"];
      const themeValid = typeof data.theme === "string"
        && supportedThemes.includes(data.theme);
      const sessionsValid = Number.isInteger(data.sessions)
        && data.sessions >= 1 && data.sessions <= 8;
      const minutesValid = Number.isInteger(data.minutesPerSession)
        && data.minutesPerSession >= 15 && data.minutesPerSession <= 90
        && data.minutesPerSession % 15 === 0;

      if (!themeValid) errors.theme = "Hãy chọn một chủ đề được hỗ trợ.";
      if (!sessionsValid) errors.sessions = "Số buổi phải là số nguyên từ 1 đến 8.";
      if (!minutesValid) {
        errors.minutesPerSession = "Phút mỗi buổi phải từ 15 đến 90, theo bước 15.";
      }

      if (sessionsValid && minutesValid
          && data.sessions * data.minutesPerSession > 180) {
        errors.minutesPerSession = "Tổng thời lượng không được vượt 180 phút.";
      }

      // Dữ kiện riêng của đợt học hư cấu, không lấy từ giao diện.
      const currentSessionLimits = { dom: 6, events: 3 };
      if (themeValid && sessionsValid
          && data.sessions > currentSessionLimits[data.theme]) {
        errors.sessions = "Đợt chủ đề này hiện nhận tối đa "
          + currentSessionLimits[data.theme] + " buổi.";
      }

      if (Object.keys(errors).length > 0) {
        return invalidResult(errors,
          "Hãy điều chỉnh kế hoạch theo các thông báo bên dưới.");
      }
      return {
        kind: "accepted",
        totalMinutes: data.sessions * data.minutesPerSession
      };
    }

    async function simulateService(request) {
      // Đầu vào của hàm này là đối tượng ba trường đã tạo ở giao diện.
      const detached = JSON.parse(JSON.stringify(request));
      await new Promise(resolve => setTimeout(resolve, 450));
      return validatePlanRequest(detached);
    }

    // ---- Phần trình duyệt: đọc biểu mẫu, quản lý trạng thái và phản hồi. ----
    const form = document.querySelector("#planForm");
    const checkButton = document.querySelector("#checkButton");
    const status = document.querySelector("#status");
    const errorPanel = document.querySelector("#errors");
    const formError = document.querySelector("#formError");
    const errorList = document.querySelector("#errorList");
    const fields = {
      theme: document.querySelector("#theme"),
      sessions: document.querySelector("#sessions"),
      minutesPerSession: document.querySelector("#minutesPerSession")
    };
    const labels = {
      theme: "Chủ đề", sessions: "Số buổi", minutesPerSession: "Phút mỗi buổi"
    };
    const fieldNames = Object.keys(fields);
    let pending = false;
    let revision = 0;

    function clearErrors() {
      for (const control of Object.values(fields)) {
        control.setCustomValidity("");
        control.removeAttribute("aria-invalid");
      }
      errorPanel.hidden = true;
      formError.textContent = "";
      errorList.replaceChildren();
    }

    // Chỉ nhận những nhánh và tên trường mà giao diện hiểu.
    function decodeResult(result, submitted) {
      if (!isRecord(result)) throw new Error("Kết quả không đúng hợp đồng.");
      if (result.kind === "accepted"
          && Number.isInteger(result.totalMinutes)
          && result.totalMinutes >= 15 && result.totalMinutes <= 180
          && result.totalMinutes === submitted.sessions * submitted.minutesPerSession) {
        return { kind: "accepted", totalMinutes: result.totalMinutes };
      }
      if (result.kind === "invalid" && isRecord(result.fieldErrors)
          && typeof result.formError === "string"
          && result.formError.length > 0 && result.formError.length <= 240) {
        const entries = Object.entries(result.fieldErrors);
        const validEntries = entries.every(([name, message]) =>
          fieldNames.includes(name) && typeof message === "string"
          && message.length > 0 && message.length <= 240);
        if (validEntries) {
          return { kind: "invalid", fieldErrors: Object.fromEntries(entries),
            formError: result.formError };
        }
      }
      throw new Error("Kết quả không đúng hợp đồng.");
    }

    function showServiceErrors(result) {
      formError.textContent = result.formError;
      for (const [name, message] of Object.entries(result.fieldErrors)) {
        const control = fields[name];
        control.setCustomValidity(message);
        control.setAttribute("aria-invalid", "true");
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.href = "#" + control.id;
        link.textContent = labels[name] + ": " + message;
        item.append(link);
        errorList.append(item);
      }
      errorPanel.hidden = false;
      errorPanel.focus();
    }

    form.addEventListener("input", event => {
      if (!Object.values(fields).includes(event.target)) return;
      revision += 1;
      // Quy tắc liên trường: sửa một trường có thể làm lỗi trường khác hết hiệu lực.
      clearErrors();
      status.textContent = pending
        ? "Bạn đã sửa bản nhập. Hãy chờ lượt kiểm tra đang chạy kết thúc."
        : "";
    });

    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (pending) return;
      clearErrors();
      status.textContent = "";
      if (!form.reportValidity()) return;

      const submitted = {
        theme: fields.theme.value,
        sessions: fields.sessions.valueAsNumber,
        minutesPerSession: fields.minutesPerSession.valueAsNumber
      };
      if (submitted.sessions * submitted.minutesPerSession > 180) {
        fields.minutesPerSession.setCustomValidity(
          "Giảm số buổi hoặc số phút để tổng thời lượng không quá 180 phút.");
        fields.minutesPerSession.reportValidity();
        return;
      }

      const submittedRevision = revision;
      pending = true;
      checkButton.disabled = true;
      form.setAttribute("aria-busy", "true");
      status.textContent = "Đang kiểm tra đề xuất trong mô phỏng…";

      try {
        const raw = await simulateService(submitted);
        if (submittedRevision !== revision) {
          status.textContent = "Bản nhập đã thay đổi. Hãy kiểm tra lại bản hiện tại.";
          return;
        }
        const result = decodeResult(raw, submitted);
        if (result.kind === "invalid") {
          status.textContent = "Đề xuất chưa được chấp nhận.";
          showServiceErrors(result);
          return;
        }
        status.textContent = "Đề xuất mô phỏng được chấp nhận: "
          + result.totalMinutes + " phút. Không có dữ liệu nào được lưu lên máy chủ.";
      } catch {
        status.textContent = submittedRevision !== revision
          ? "Bản nhập đã thay đổi. Hãy kiểm tra lại bản hiện tại."
          : "Chưa nhận được kết quả hợp lệ. Bản nhập vẫn được giữ nguyên.";
      } finally {
        pending = false;
        checkButton.disabled = false;
        form.removeAttribute("aria-busy");
      }
    });
  </script>
</body>
</html>
```

### 4.1. Nghiệm thu sản phẩm mẫu

**Đầu vào cụ thể:** ba ô của biểu mẫu, giới hạn tổng 180 phút, giới hạn đợt DOM 6 buổi và Sự kiện 3 buổi như hợp đồng ở mục 3. **Đầu ra hoàn chỉnh:** một trang HTML cục bộ có trạng thái đang kiểm tra, kết quả chấp nhận hoặc danh sách lỗi có liên kết về ô nhập; không tạo bản ghi và không gửi dữ liệu ra ngoài.

| Điều kiện ban đầu | Thao tác | Điều kiện đạt sau xử lý |
|---|---|---|
| DOM, 3 buổi, 30 phút/buổi | Kiểm tra và không sửa khi chờ | Báo chấp nhận 90 phút trong mô phỏng, không báo đã lưu; nút mở lại |
| Sự kiện, 4 buổi, 15 phút/buổi | Kiểm tra rồi sửa Số buổi thành 3 | Lượt đầu hiện lỗi giới hạn 3 buổi; khi sửa, lỗi cũ được xóa; lượt mới chấp nhận 45 phút |
| DOM, 3 buổi, 30 phút/buổi | Kiểm tra rồi sửa thành 2 buổi trước khi hoàn tất | Không hiện kết quả 90 phút cho bản 2 buổi; mời kiểm tra lại và giữ giá trị đang sửa |
| DOM, 6 buổi, 30 phút/buổi | Kiểm tra, giữ nguyên bản nhập | Chấp nhận đúng biên 180 phút; không dùng điều kiện loại bỏ cả dấu bằng |

Ba lựa chọn thiết kế cần giải thích khi nghiệm thu:

1. **Bộ kiểm tra dịch vụ không đọc DOM.** Nó nhận đối tượng thuần và tự kiểm tra kiểu, khoảng, quan hệ cùng giới hạn đợt. Nhờ vậy có thể kiểm thử trách nhiệm này độc lập; việc đặt hàm trong cùng trang chỉ phục vụ mô phỏng, không biến nó thành máy chủ thật.
2. **Kết quả lỗi và kết quả không đáng tin được tách riêng.** `invalid` đã giải mã dẫn người dùng tới nơi sửa; phản hồi sai cấu trúc đi vào nhánh chưa có kết quả hợp lệ. Cả hai đều giữ dữ liệu nhưng không được đưa ra cùng một kết luận.
3. **Giữ quyền sửa nhưng quản lý phiên bản.** Khóa riêng nút kiểm tra giảm lượt chồng nhau, còn `revision` ngăn kết quả cũ phủ lên dữ liệu mới. Đổi lại, người dùng cần chờ lượt đang chạy xong để kiểm tra lại.

Hai trường hợp biên bắt buộc là tổng **đúng 180 phút** và bản nhập đổi ngay trong khoảng chờ. Ngoài ra, một đối tượng thiếu trường phải bị hàm kiểm tra dịch vụ từ chối có cấu trúc; không tiếp tục tính nghiệp vụ bằng một giá trị chưa xác định. Mục 5 phân tích chi tiết hành vi tương tác, còn mục 8 cung cấp các ca tự kiểm tra cục bộ.

## 5. Đọc luồng xử lý theo ba tình huống

### 5.1. Nhập DOM, 3 buổi, 30 phút mỗi buổi

1. Ràng buộc HTML đạt: các trường có giá trị, số nằm trong khoảng và đúng bước.
2. Sự kiện `submit` đến trình xử lý; `preventDefault()` giữ trang ở lại để JavaScript điều phối.
3. Bản dữ liệu `submitted` chứa chuỗi mã chủ đề và hai Number. Tổng là `3 × 30 = 90`, không vượt 180.
4. Giao diện chụp `revision`, khóa riêng nút kiểm tra và chờ Promise của dịch vụ mô phỏng.
5. Bộ kiểm tra dịch vụ tự xác nhận cấu trúc, kiểu, miền giá trị, tổng thời lượng và giới hạn 6 buổi của DOM.
6. Giao diện kiểm tra cấu trúc kết quả, rồi mới báo chấp nhận 90 phút.

Thông báo cuối không dùng từ “đã lưu”, vì ví dụ không lưu kế hoạch. Đặt tên đúng trạng thái hoàn thành giúp tránh lỗi giao tiếp ngay cả khi mọi điều kiện số học đều đúng.

### 5.2. Nhập Sự kiện, 4 buổi, 15 phút mỗi buổi

Từng ô đều đạt ràng buộc HTML; tổng là 60 phút nên kiểm tra kết hợp ở giao diện cũng đạt. Tuy nhiên, đợt Sự kiện của dịch vụ chỉ nhận tối đa 3 buổi. Kết quả `invalid` gắn lỗi với `sessions`.

Giao diện giữ cả ba giá trị, đưa tiêu điểm tới vùng tổng hợp lỗi và cung cấp liên kết quay về ô Số buổi. Khi sửa từ 4 thành 3, sự kiện `input` xóa lỗi cũ. Lần kiểm tra sau làm việc với bản dữ liệu mới và có thể được chấp nhận.

Đây là **kết quả nghiệp vụ bình thường**, không phải lỗi JavaScript hay lỗi mạng. Không nên đẩy mọi phản hồi không thành công vào một thông báo chung “Hệ thống hỏng”.

### 5.3. Sửa số buổi trong lúc đang chờ

Giả sử đã gửi bản 3 buổi, rồi sửa thành 2 trước khi hàm mô phỏng trả kết quả. Sự kiện `input` tăng `revision`. Kết quả của bản 3 buổi không được dùng để gắn lỗi hoặc thông báo thành công cho bản 2 buổi.

Ví dụ chỉ cho phép một lượt kiểm tra đang chạy. Người dùng có thể tiếp tục sửa, nhưng cần đợi lượt cũ kết thúc rồi kiểm tra lại. Cơ chế này đơn giản hơn cho phép nhiều yêu cầu đồng thời; đổi lại, nó có một khoảng chờ ngắn. Chọn một chính sách rõ ràng sẽ tốt hơn việc trộn cả hai mà không kiểm soát kết quả đến muộn.

> Kiểm tra phiên bản ở giao diện chỉ tránh hiển thị kết quả cũ lên bản nhập mới. Nó không hoàn tác bất kỳ thao tác ghi nào tại máy chủ. Ví dụ hiện tại chỉ kiểm tra đề xuất nên không có thao tác ghi để hoàn tác.

## 6. Vì sao những chi tiết nhỏ trong mã lại quan trọng?

### 6.1. Không ghép trực tiếp chuỗi ô nhập thành dữ liệu nghiệp vụ

`submitted` được tạo bằng cách chọn đúng ba thuộc tính cần thiết. Hai trường số dùng `.valueAsNumber`, sau khi biểu mẫu đạt ràng buộc gốc. Không dùng cách chuyển đổi chấp nhận một phần chuỗi, cũng không coi chuỗi rỗng là số 0.

Bộ kiểm tra dịch vụ vẫn kiểm tra Number nguyên độc lập. Bản dữ liệu được chụp trước khi bắt đầu chờ; nó không trỏ tới giá trị đang thay đổi trong các ô nhập.

Đoạn `JSON.parse(JSON.stringify(request))` chỉ mô phỏng việc tách dữ liệu của ví dụ nhỏ này. Nó **không** là bộ kiểm tra, không là giải pháp sao chép chung cho mọi kiểu JavaScript và không thay thế tầng giải mã yêu cầu của máy chủ thật.

### 6.2. Quy tắc liên trường phải có thứ tự và điểm đặt lỗi rõ ràng

Quy tắc tổng thời lượng được tính sau khi các trường số đã có nghĩa. Bộ kiểm tra dịch vụ không thực hiện phép nhân để quyết định nghiệp vụ nếu một trường chưa đạt kiểu hoặc khoảng.

Cả số buổi và phút mỗi buổi đều có thể được sửa để tổng giảm. Ví dụ chọn gắn lỗi tổng vào `minutesPerSession`, nhưng thông báo nhắc cả hai cách sửa. Vì quan hệ này phụ thuộc hai ô, `clearErrors()` xóa lỗi tùy chỉnh của cả nhóm khi người dùng thay đổi một ô trong biểu mẫu nhỏ này.

Với biểu mẫu lớn, nên quản lý nhóm phụ thuộc cụ thể. Xóa toàn bộ lỗi của vài chục trường chỉ vì sửa một ô có thể làm người dùng mất hướng dẫn cần thiết.

### 6.3. Lỗi tùy chỉnh có vòng đời riêng

Theo HTML Standard, `setCustomValidity()` với thông báo khác rỗng thiết lập lỗi tùy chỉnh; chuỗi rỗng xóa lỗi đó. `reportValidity()` kiểm tra và yêu cầu trình duyệt báo những vấn đề tìm thấy. Cần chủ động xóa lỗi tùy chỉnh khi dữ liệu mà lỗi đề cập đã thay đổi. [HTML Standard: Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api)

Nếu quên xóa, người học có thể đã sửa đúng mà vẫn bị chặn bởi thông báo cũ. Trong ví dụ, lỗi dịch vụ và lỗi tổng thời lượng đều được xóa qua cùng hàm, còn các ràng buộc HTML vẫn tồn tại.

Với thao tác gửi thông thường, ràng buộc gốc có thể ngăn gửi trước khi trình xử lý `submit` chạy. Vì vậy đừng chỉ đợi lần gửi sau mới xóa lỗi cũ; mã đã xử lý việc này tại sự kiện nhập.

### 6.4. Khóa nút không đồng nghĩa khóa toàn biểu mẫu

Mã chỉ khóa nút kiểm tra để giảm thao tác lặp, đồng thời có cờ `pending` trong trình xử lý. Các ô vẫn sửa được. `finally` mở lại nút trong mọi nhánh: chấp nhận, từ chối, kết quả cũ hay ngoại lệ.

Khóa nút là chính sách giao diện, không phải cơ chế đảm bảo một thao tác nghiệp vụ chỉ xảy ra một lần trên máy chủ. Khi bổ sung thao tác ghi thật, cần thiết kế hành vi gửi lại và xử lý lặp ở phía dịch vụ theo tính chất nghiệp vụ; không suy ra bảo đảm đó từ `disabled`.

### 6.5. Phản hồi từ dịch vụ cũng cần hợp đồng

`decodeResult()` không coi mọi Promise được giải quyết là thành công. Nó yêu cầu một nhánh kết quả đã biết, đúng kiểu dữ liệu và tổng thời lượng phù hợp với bản gửi. Với lỗi theo trường, chỉ ba tên trong bản đồ `fields` được chấp nhận. Thuộc tính phản hồi không được sử dụng sẽ không được chuyển vào kết quả đã giải mã.

Giới hạn độ dài thông báo 240 ký tự là lựa chọn của ví dụ, giúp giao diện có một hợp đồng hiển thị cụ thể. Nó không phải giới hạn chung do HTML hoặc HTTP đặt ra. Ứng dụng thực có thể dùng mã lỗi ổn định cùng thông điệp đã bản địa hóa.

Các thông điệp được đặt vào DOM bằng `textContent`; liên kết quay về ô nhập được tạo từ ID đã có trong bản đồ điều khiển. Mã không biến chuỗi thông báo thành cấu trúc HTML.

### 6.6. Lỗi phải đọc được, không chỉ đổi màu

Ví dụ có nhãn cho từng điều khiển, hướng dẫn đơn vị, vùng trạng thái và vùng tổng hợp lỗi có thể nhận tiêu điểm. Thông báo lỗi chỉ ra trường nào và cần điều chỉnh gì. Màu viền là dấu hiệu bổ sung, không mang toàn bộ ý nghĩa. Cách tổ chức này phù hợp với hướng dẫn thông báo lỗi của W3C WAI. [W3C WAI: User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/)

Khi có lỗi dịch vụ, mã đưa tiêu điểm tới một vùng tổng hợp thay vì vừa bật nhiều thông báo trình duyệt vừa liên tục đổi tiêu điểm. Khi kiểm thử thật, cần quan sát thứ tự bàn phím và cách công nghệ hỗ trợ đọc thông báo; có thuộc tính ARIA không tự chứng minh toàn bộ trải nghiệm đã đạt yêu cầu.

## 7. Từ mô phỏng đến hệ thống thật: những gì giữ lại, những gì phải thay

### 7.1. Giữ hợp đồng, thay bộ điều hợp

Có thể giữ cách tách `submitted`, quản lý `pending`, so phiên bản và ánh xạ lỗi. Phần phải thay là bộ điều hợp `simulateService()`: ứng dụng thực có tầng giao tiếp với API và dịch vụ có thẩm quyền chạy ngoài trình duyệt.

Ở phía dịch vụ thật, chuỗi xử lý nên được thiết kế rõ:

```text
Nội dung yêu cầu
    → giải mã định dạng được hỗ trợ
    → kiểm tra cấu trúc và kiểu
    → kiểm tra miền giá trị, quan hệ giữa trường
    → kiểm tra quy tắc theo trạng thái hiện tại
    → thực hiện thao tác được phép nếu mọi điều kiện đạt
    → trả kết quả có cấu trúc
```

Việc kiểm tra quyền thực hiện thao tác là trách nhiệm riêng; một kế hoạch đúng kiểu không tự làm cho người gửi có quyền sửa tài nguyên của người khác. Tương tự, validation không thay thế cơ chế nhất quán khi ghi dữ liệu. Đây là những trách nhiệm cần bổ sung trong thiết kế sản phẩm, không được suy diễn là đã có trong mô phỏng này.

### 7.2. HTTP status và lỗi theo trường là hai cấp khác nhau

HTTP status cho biết loại kết quả ở cấp giao thức. Tên trường và hướng dẫn sửa cần nằm trong nội dung theo hợp đồng API. Chẳng hạn, `422 Unprocessable Content` mô tả trường hợp nội dung có kiểu và cú pháp được hiểu, nhưng các chỉ dẫn trong đó không xử lý được; `409 Conflict` nói về xung đột với trạng thái hiện tại của tài nguyên. Không phân loại bằng cách tìm một từ trong thông báo. [RFC 9110: 422](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.21), [RFC 9110: 409](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10)

Không cần mọi hệ thống dùng cùng một mã cho mọi quy tắc nghiệp vụ. Cần chọn mã theo ngữ nghĩa giao thức và ghi rõ cách ứng dụng diễn giải từng nhánh; không báo “đã lưu” chỉ vì đã nhận được một nội dung JSON.

Nếu API dùng **Problem Details**, RFC 9457 cung cấp mô hình chuẩn cho thông tin vấn đề trong phản hồi HTTP, với kiểu nội dung `application/problem+json`. Các chi tiết theo trường phải được định nghĩa theo loại vấn đề hoặc phần mở rộng của API; RFC không bắt buộc một field `fieldErrors` chung cho tất cả hệ thống. [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)

Ví dụ trong bài không triển khai HTTP và không tự nhận định dạng `{ kind, fieldErrors }` là Problem Details.

### 7.3. Không nhận được kết quả khác với dữ liệu sai

| Điều đã biết | Giao diện nên thể hiện | Không nên kết luận |
|---|---|---|
| Dịch vụ trả lỗi hợp lệ cho Số buổi | Giữ bản nhập, chỉ rõ giới hạn và nơi sửa | “Mất kết nối” |
| Phản hồi không theo hợp đồng | Chưa có kết quả hợp lệ, giữ dữ liệu | “Đề xuất được chấp nhận” |
| Tác vụ liên lạc không hoàn tất | Chưa xác định được kết quả qua kênh này | “Máy chủ chắc chắn chưa xử lý” |
| Kết quả thuộc phiên bản nhập cũ | Yêu cầu kiểm tra lại bản hiện tại | Gắn lỗi cũ lên ô vừa sửa |

Với thao tác ghi thật, kết nối gián đoạn có thể làm kết quả chưa rõ từ góc nhìn máy khách. Không tự động lặp lại mọi thao tác ghi chỉ vì chưa thấy thông báo; cần chính sách tra cứu kết quả hoặc gửi lại đã được thiết kế cho nghiệp vụ đó. Bài này tránh vấn đề ghi bằng cách chỉ kiểm tra một đề xuất cục bộ.

### 7.4. Hạn chế tình trạng hai lớp lệch quy tắc

Một nhóm có thể quản lý định nghĩa chung, tài liệu hợp đồng và bộ ca kiểm thử chung. Tuy nhiên, phía dịch vụ vẫn phải thực sự gọi bộ kiểm tra của nó; chia sẻ tên hàm hoặc tệp định nghĩa không tự thực thi quy tắc.

Khi thay giới hạn tĩnh, hãy cập nhật hướng dẫn hiển thị, ràng buộc HTML, kiểm tra ở dịch vụ và ca kiểm thử biên trong cùng kế hoạch thay đổi. Với dữ kiện thay đổi theo thời gian, giao diện nên ghi rõ đó là thông tin tham khảo nếu chưa được bảo đảm tại thời điểm chấp nhận. Đừng sao chép dữ kiện động thành một hằng số ở giao diện rồi xem nó là quyết định cuối cùng.

## 8. Kiểm thử theo lớp, không chỉ theo nút bấm

### 8.1. Ma trận hành vi của biểu mẫu

Chỉ dùng dữ liệu học tập sau trong tệp mô phỏng cục bộ:

| Chủ đề | Số buổi | Phút/buổi | Lớp phát hiện trước | Kết quả mong đợi |
|---|---:|---:|---|---|
| Chưa chọn | 2 | 30 | HTML | Yêu cầu chọn chủ đề |
| DOM | Trống | 30 | HTML | Yêu cầu nhập số buổi |
| DOM | 2 | 20 | HTML | Phút/buổi không đúng bước 15 |
| DOM | 3 | 90 | JavaScript giao diện | Tổng 270 phút vượt 180 |
| DOM | 6 | 30 | Dịch vụ mô phỏng | Chấp nhận đúng biên 180 phút |
| DOM | 7 | 15 | Dịch vụ mô phỏng | Lỗi Số buổi do giới hạn đợt là 6 |
| Sự kiện | 4 | 15 | Dịch vụ mô phỏng | Lỗi Số buổi do giới hạn đợt là 3 |
| Sự kiện | 3 | 60 | Dịch vụ mô phỏng | Chấp nhận đúng biên 180 phút |

Sau một ca bị từ chối bởi dịch vụ, sửa dữ liệu rồi gửi lại. Kiểm tra rằng lỗi tùy chỉnh cũ không còn chặn bản nhập đã sửa. Trong lúc chờ, thử sửa một trường và xác nhận giao diện không hiển thị thành công của bản cũ lên bản mới.

### 8.2. Kiểm tra hàm dịch vụ bằng đối tượng thuần

Các ca sau kiểm tra **hàm thuần của mô phỏng**, không gửi yêu cầu và không tác động dịch vụ bên ngoài. Có thể đặt đoạn này trong cùng thẻ `script`, sau phần khai báo hàm, để tự đối chiếu bằng Console.

```js
const localCases = [
  ["bình thường", { theme: "dom", sessions: 3, minutesPerSession: 30 }, "accepted"],
  ["đúng biên tổng", { theme: "events", sessions: 3, minutesPerSession: 60 }, "accepted"],
  ["vượt tổng", { theme: "dom", sessions: 3, minutesPerSession: 75 }, "invalid"],
  ["giới hạn đợt", { theme: "events", sessions: 4, minutesPerSession: 15 }, "invalid"],
  ["số buổi đang là chuỗi", { theme: "dom", sessions: "3", minutesPerSession: 30 }, "invalid"],
  ["số buổi không nguyên", { theme: "dom", sessions: 2.5, minutesPerSession: 30 }, "invalid"],
  ["sai bước phút", { theme: "dom", sessions: 2, minutesPerSession: 20 }, "invalid"],
  ["thiếu trường", { theme: "dom", sessions: 2 }, "invalid"]
];

for (const [name, input, expectedKind] of localCases) {
  const actual = validatePlanRequest(input);
  console.assert(actual.kind === expectedKind, name, actual);
}
```

Đây mới là kiểm tra phân loại nhánh. Khi viết kiểm thử chặt hơn, cần xác nhận trường lỗi cụ thể và `totalMinutes`, không chỉ `kind`. Ca vượt tổng phải chỉ ra nơi cần điều chỉnh; ca chuỗi số phải bị từ chối bởi kiểm tra kiểu của hàm, không âm thầm chuyển đổi.

### 8.3. Những kiểm tra không thể thay bằng hàm thuần

Hàm thuần không chứng minh rằng trình duyệt báo lỗi bản địa đúng lúc, tiêu điểm tới đúng nơi hay vùng trạng thái được đọc như mong muốn. Cần kiểm tra thủ công trên trình duyệt mục tiêu và, khi có yêu cầu tiếp cận, cùng công nghệ hỗ trợ phù hợp.

Cũng nên xác nhận các trạng thái giao diện: khi đang chờ, nút bị khóa nhưng ô nhập vẫn sửa được; khi kết thúc, nút luôn mở lại; khi lỗi, giá trị còn nguyên; khi gửi bản mới, thông báo cũ không còn gây hiểu nhầm. Đây là kiểm thử tích hợp DOM và tương tác, khác với kiểm thử hàm `validatePlanRequest()`.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| Chỉ kiểm tra ở giao diện | Coi trạng thái hợp lệ của ô nhập là bằng chứng cho dịch vụ | Dịch vụ thiếu kiểm tra đầu vào có thẩm quyền | Tại dịch vụ, tự kiểm tra cấu trúc, kiểu, khoảng và nghiệp vụ cho từng yêu cầu trước khi sử dụng dữ liệu |
| Dùng `value` dạng chuỗi cho trường hợp đồng yêu cầu Number | Không phân biệt dạng hiển thị trong DOM với kiểu gửi đi | Hai lớp hiểu khác kiểu hoặc đơn vị | Chọn ba trường có chủ đích, dùng `valueAsNumber` sau kiểm tra HTML và vẫn kiểm tra Number nguyên tại dịch vụ |
| Báo lỗi tổng khi một trường chưa có số hợp lệ | Tính quan hệ liên trường trước khi kiểm tra thành phần | Thông báo gây nhiễu, che lỗi cần sửa trước | Kiểm tra từng thành phần trước; chỉ nhân khi cả hai số đạt kiểu và miền giá trị |
| Giữ lỗi tùy chỉnh sau khi người dùng sửa | Không quản lý vòng đời `setCustomValidity()` và quan hệ phụ thuộc | Bản nhập mới vẫn bị thông báo cũ chặn | Khi trường liên quan thay đổi, dùng `setCustomValidity("")`, bỏ dấu lỗi và dựng lại thông báo ở lần kiểm tra phù hợp |
| Coi Promise hoàn tất là nghiệp vụ thành công | Không giải mã cấu trúc và nhánh phản hồi | Có thể hiển thị chấp nhận cho một kết quả lỗi | Chỉ báo chấp nhận sau `decodeResult()` và nhánh `kind === "accepted"`; không đồng nhất chấp nhận đề xuất với đã lưu |
| Xóa sạch biểu mẫu khi dịch vụ từ chối | Dùng reset như cách kết thúc mọi lượt gửi | Người dùng phải nhập lại dữ liệu vốn đúng | Giữ ba giá trị, hiện lỗi theo trường và vùng tổng hợp; chỉ xóa dữ liệu khi luồng sản phẩm thực sự yêu cầu |
| Dùng phản hồi cũ cho giá trị hiện tại | Không gắn kết quả với bản dữ liệu đã gửi | Lỗi hoặc thành công xuất hiện cho bản nhập khác | Chụp `submittedRevision`, so với `revision` trước khi dùng kết quả và mời kiểm tra lại nếu đã đổi |
| Gộp lỗi dữ liệu và lỗi liên lạc | Chỉ có một nhánh “thất bại” cho mọi nguyên nhân | Người dùng không biết cần sửa dữ liệu hay chờ, hoặc tưởng máy chủ chắc chắn chưa xử lý | Tách lỗi theo trường, lỗi chung và kết quả chưa xác định; với thao tác ghi thật, dùng chính sách tra cứu/gửi lại đã thiết kế |
| Kiểm tra giới hạn trạng thái rồi ghi riêng rẽ | Coi dữ kiện vừa đọc là luôn còn đúng khi ghi | Kết quả có thể không còn đúng tại thời điểm ghi nhận | Tại dịch vụ và tầng lưu trữ, phối hợp kiểm tra–ghi bằng cơ chế nhất quán phù hợp; khóa nút ở trình duyệt không giải quyết trách nhiệm này |

## Bài thực hành

Làm từng bài trên một bản sao cục bộ riêng của ví dụ, hoặc với hàm thuần đã được trích từ chính ví dụ. Không thêm thao tác lưu hay yêu cầu mạng; chỉ dùng dữ kiện kế hoạch học hư cấu.

### Bài 1: thay đổi một ràng buộc tĩnh

Đổi tổng thời lượng tối đa thành **240 phút**, giữ nguyên giới hạn số buổi theo từng chủ đề. Trước khi sửa mã, liệt kê các vị trí phải cập nhật. Đầu ra cần có danh sách thay đổi và kết quả kiểm tra DOM 4 buổi × 60 phút, DOM 4 buổi × 75 phút; chỉ rõ lớp phát hiện trước cho từng ca.

### Bài 2: tổng hợp cả hai lỗi độc lập

Giữ quy tắc ban đầu. Với Sự kiện 4 buổi × 60 phút, giải thích vì sao luồng biểu mẫu chặn ở tổng thời lượng trước, trong khi gọi riêng `validatePlanRequest()` với đối tượng đó có thể trả cả lỗi Số buổi và lỗi Phút mỗi buổi. Đầu ra là phép tính tổng, tên hai khóa lỗi của hàm thuần và hai điều kiện nghiệp vụ tương ứng.

### Bài 3: chọn chính sách khi người dùng đang sửa

Với lượt kiểm tra DOM 3 buổi × 30 phút, so sánh chính sách hiện tại với lựa chọn khóa cả nhóm ô nhập trong lúc kiểm tra. Viết **hai ưu điểm, hai nhược điểm và một ca kiểm thử cho mỗi chính sách**. Đầu ra là bảng so sánh và một lựa chọn có lý do cho biểu mẫu nhỏ này; cả hai lựa chọn phải khôi phục điều khiển khi lượt xử lý kết thúc.

### Bài 4: kiểm tra hợp đồng của kết quả

Dùng bản gửi cố định `{ theme: "dom", sessions: 3, minutesPerSession: 30 }`. Đối chiếu bốn fixture sau bằng `decodeResult()` trong môi trường cục bộ. Với từng fixture, ghi rõ hàm trả nhánh nào hoặc ném lỗi, rồi giải thích điều kiện quyết định. Không đưa fixture sai hợp đồng vào `showServiceErrors()` trước khi giải mã.

| Fixture | Giá trị phản hồi |
|---|---|
| R1 | `{ kind: "accepted", totalMinutes: 90 }` |
| R2 | `{ kind: "accepted", totalMinutes: "90" }` |
| R3 | `{ kind: "accepted", totalMinutes: 60 }` |
| R4 | `{ kind: "invalid", fieldErrors: { sessions: "Hãy giảm số buổi." }, formError: "Kế hoạch cần điều chỉnh." }` |

### Bài 5: lập bộ kiểm thử phục hồi giao diện

Giữ nguyên hợp đồng ban đầu và không sửa bản nhập trong khi chờ. Chuẩn bị ba ca độc lập, mỗi ca bắt đầu từ biểu mẫu sạch: **DOM 7 buổi × 15 phút** với dịch vụ mô phỏng bình thường; **DOM 3 buổi × 30 phút** với bộ điều hợp thử nghiệm cục bộ trả Promise bị từ chối; cùng đầu vào 3 × 30 với bộ điều hợp thử nghiệm trả `{ kind: "accepted", totalMinutes: "90" }`. Chỉ thay bộ điều hợp trong bản sao thử nghiệm, không gọi một dịch vụ khác.

Đầu ra là bảng dự đoán cho từng ca gồm: loại thông báo, vùng lỗi có hiện hay không, giá trị còn lại trong ba ô, trạng thái nút và `aria-busy` sau khi hoàn tất. Giải thích vì sao hai ca sau không được hiển thị lỗi nghiệp vụ theo trường hoặc thông báo chấp nhận.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án Bài 1

Cần cập nhật hướng dẫn 180 thành 240 phút, quy tắc liên trường ở trình duyệt, kiểm tra tổng và thông báo tương ứng trong `validatePlanRequest()`, cận trên `totalMinutes` trong `decodeResult()`, cùng ca kiểm thử và kết quả mong đợi. Không đổi giới hạn HTML 8 buổi, khoảng 15–90/bước 15 hoặc giới hạn đợt DOM 6/Sự kiện 3 vì đề không thay các quy tắc ấy.

DOM 4 × 60 = 240 được dịch vụ mô phỏng chấp nhận sau khi các lớp trước đạt; DOM 4 × 75 = 300 bị kiểm tra tổng ở giao diện chặn trước khi gọi mô phỏng. Hàm thuần của dịch vụ cũng phải từ chối ca 300 khi được kiểm thử độc lập. Chỉ sửa một chuỗi hướng dẫn hoặc một phép so sánh sẽ để hai lớp lệch hợp đồng.

### Đáp án Bài 2

Tổng là 4 × 60 = 240 phút, vượt 180. Các ô vẫn đạt ràng buộc HTML; trình xử lý `submit` đặt lỗi tổng lên `minutesPerSession` rồi trả về, nên luồng giao diện chưa gọi dịch vụ.

Hàm thuần kiểm tra độc lập, thu thập được `fieldErrors.minutesPerSession` do tổng vượt 180 và `fieldErrors.sessions` do 4 vượt giới hạn đợt Sự kiện là 3. Một lớp dừng sớm không làm quy tắc khác biến mất; đây là hai chính sách phản hồi khác nhau, không phải kết quả mâu thuẫn.

### Đáp án Bài 3

| Chính sách | Hai ưu điểm | Hai nhược điểm | Ca kiểm thử cụ thể |
|---|---|---|---|
| Cho sửa như ví dụ hiện tại | Không ngắt nhịp nhập; người dùng sửa được nhầm lẫn ngay khi nhận ra | Cần `revision` để nhận biết kết quả cũ; bản vừa sửa phải đợi lượt cũ xong mới kiểm tra lại | Gửi 3 × 30, sửa thành 2 × 30 trong khi chờ: giữ số 2, không hiện thành công 90 phút và mở lại nút khi lượt cũ xong |
| Khóa cả nhóm ô khi chờ | Bản đang hiển thị giữ cùng dữ kiện với bản gửi; kết quả không bị lệch do người dùng sửa trong thời gian khóa | Người dùng phải chờ mới sửa được; chờ lâu gây gián đoạn và cần thông báo rõ trạng thái bận | Gửi 3 × 30, xác nhận không sửa được ô trong khi chờ; sau kết quả hoặc ngoại lệ, các ô và nút đều được khôi phục, rồi nhập 2 × 30 được |

Với biểu mẫu nhỏ và lượt mô phỏng ngắn, có thể giữ chính sách cho sửa để người dùng không bị chặn nhập. Nếu triển khai lựa chọn khóa nhóm, phải chụp dữ liệu trước khi khóa, khôi phục đúng trạng thái `disabled` trước đó trong `finally`, và kiểm thử thông báo lẫn điều hướng bàn phím. Khóa điều khiển không tự cung cấp bảo đảm nhất quán hay chống xử lý lặp ở dịch vụ.

### Đáp án Bài 4

| Fixture | Kết quả | Vì sao |
|---|---|---|
| R1 | Trả `accepted`, tổng 90 | 90 là Number nguyên trong khoảng và bằng 3 × 30 của bản gửi |
| R2 | Ném lỗi hợp đồng | `"90"` là chuỗi; decoder không chuyển kiểu thay cho dịch vụ |
| R3 | Ném lỗi hợp đồng | 60 đúng kiểu và khoảng nhưng không bằng tổng 90 của bản gửi |
| R4 | Trả `invalid` với lỗi `sessions` | Nhánh được nhận biết, tên trường nằm trong bản đồ và cả hai thông báo là chuỗi không rỗng trong giới hạn độ dài |

R4 chỉ chứng minh phản hồi đúng **hình dạng hợp đồng** để giao diện hiển thị; decoder không tái tính toàn bộ quyết định nghiệp vụ của dịch vụ. Giải mã hợp đồng và quyết định chấp nhận là hai trách nhiệm khác nhau.

### Đáp án Bài 5

| Ca | Thông báo và vùng lỗi | Giá trị còn lại | Trạng thái cuối |
|---|---|---|---|
| DOM 7 × 15, mô phỏng bình thường | “Đề xuất chưa được chấp nhận”; hiện tổng hợp lỗi cùng lỗi Số buổi tối đa 6 | DOM, 7, 15 | Nút mở lại; thuộc tính `aria-busy` được bỏ |
| DOM 3 × 30, Promise bị từ chối | “Chưa nhận được kết quả hợp lệ”; không hiện vùng lỗi nghiệp vụ | DOM, 3, 30 | Nút mở lại; `aria-busy` được bỏ |
| DOM 3 × 30, tổng phản hồi là chuỗi | “Chưa nhận được kết quả hợp lệ”; không hiện vùng lỗi nghiệp vụ | DOM, 3, 30 | Nút mở lại; `aria-busy` được bỏ |

Ca đầu có kết quả `invalid` đúng hợp đồng và dữ kiện đủ để hướng dẫn sửa. Ca hai chưa có kết quả hợp lệ, ca ba có phản hồi nhưng decoder từ chối cấu trúc; không ca nào trong hai ca sau chứng minh dữ liệu kế hoạch sai hoặc đã được chấp nhận. Nhánh `finally` chịu trách nhiệm khôi phục trạng thái bận ở cả ba ca; `clearErrors()` bảo đảm vùng lỗi bắt đầu ẩn ở mỗi lượt.

</details>

## Câu hỏi tự kiểm tra

1. Validation, authentication và kiểm tra quyền thực hiện thao tác khác nhau ở điểm nào?
2. Vì sao máy chủ vẫn cần kiểm tra giới hạn đợt hiện tại, dù giao diện từng hiển thị giới hạn đúng?
3. Trong thao tác gửi biểu mẫu thông thường, tại sao xóa lỗi tùy chỉnh chỉ ở đầu trình xử lý `submit` có thể quá muộn?
4. `decodeResult()` kiểm tra phản hồi và `validatePlanRequest()` kiểm tra đầu vào có cùng trách nhiệm không?
5. Vì sao một đề xuất được chấp nhận trong ví dụ chưa có nghĩa là một kế hoạch đã được lưu, và `revision` có thể hoàn tác thao tác lưu thật không?
6. HTTP status đã đủ để chỉ người dùng sửa ô nào chưa? `fieldErrors` của ví dụ có phải thuộc tính bắt buộc của RFC 9457 không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Validation** kiểm tra dữ liệu đúng hợp đồng và quy tắc; **authentication** xác minh danh tính; kiểm tra quyền quyết định chủ thể đó có được làm thao tác trên tài nguyên hay không. Dữ liệu đúng không tự chứng minh danh tính hoặc quyền, nên không dùng một kiểm tra thay cả ba trách nhiệm.
2. Dữ kiện theo trạng thái có thể đổi sau khi giao diện hiển thị. Dịch vụ phải dùng trạng thái có thẩm quyền tại thời điểm quyết định; nếu còn ghi dữ liệu, cần phối hợp kiểm tra–ghi để tránh một kết quả vừa đúng đã trở nên cũ.
3. Lỗi tùy chỉnh khác rỗng khiến điều khiển không hợp lệ và kiểm tra tương tác gốc có thể dừng việc gửi trước khi phát `submit`. Vì vậy cần xóa hoặc tính lại lỗi khi dữ liệu liên quan thay đổi, không chỉ chờ tới trình xử lý gửi.
4. Không. `validatePlanRequest()` quyết định kế hoạch có đạt quy tắc mô phỏng hay không, còn `decodeResult()` xác nhận giao diện hiểu được nhánh và dữ liệu phản hồi cho bản đã gửi. Phản hồi sai hợp đồng không được tự chuyển thành kết quả thành công hay một lỗi nghiệp vụ tưởng tượng.
5. Ví dụ chỉ tính và kiểm tra một đề xuất cục bộ, không có thao tác lưu. `revision` chỉ ngăn áp dụng kết quả cũ lên bản nhập mới; nó không hủy hoặc hoàn tác một thay đổi đã xảy ra ở máy chủ thật.
6. Chưa đủ. HTTP status mô tả loại kết quả ở cấp giao thức; nội dung theo hợp đồng mới cung cấp nơi sửa và chi tiết phù hợp. `fieldErrors` là lựa chọn riêng của bài, không phải trường chung bắt buộc của RFC 9457; nếu dùng Problem Details, cần định nghĩa chi tiết theo trường bằng loại vấn đề/phần mở rộng phù hợp.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng nêu đúng ba trường, kiểu Number nguyên, đơn vị phút và các khoảng/bước cho phép.
- [ ] Hướng dẫn HTML và kiểm tra giao diện khớp các quy tắc tĩnh trong bộ kiểm tra dịch vụ.
- [ ] Bộ kiểm tra dịch vụ không đọc DOM và tự từ chối thiếu trường, sai kiểu, ngoài khoảng hoặc sai bước.
- [ ] Ca đúng biên 180 phút được chấp nhận khi không vi phạm giới hạn đợt; ca vượt biên bị từ chối.
- [ ] Giới hạn đợt DOM 6/Sự kiện 3 được kiểm tra độc lập; luồng giao diện hiện đúng trường lỗi và giữ bản nhập.
- [ ] Sửa trường liên quan xóa lỗi tùy chỉnh cũ; lần kiểm tra sau không còn bị thông báo hết hiệu lực chặn.
- [ ] Phản hồi sai kiểu, sai tổng hoặc có nhánh không nhận biết không tạo thông báo chấp nhận.
- [ ] Thay dữ liệu trong lúc chờ không nhận lỗi hay thành công thuộc phiên bản cũ.
- [ ] Mọi nhánh bất đồng bộ đều mở lại nút và bỏ `aria-busy`; không gửi thêm lượt khi `pending` còn đúng.
- [ ] Trên trình duyệt mục tiêu, kiểm tra bàn phím, nhãn, liên kết về trường và tiêu điểm vùng tổng hợp; kiểm tra công nghệ hỗ trợ phù hợp trước khi kết luận về khả năng tiếp cận.
- [ ] Thông báo dùng `textContent`, phân biệt lỗi theo trường với kết quả chưa xác định và không gọi “đã lưu” khi mới kiểm tra.
- [ ] Bản thực hành không có yêu cầu mạng hoặc dữ liệu thật; tài liệu nói rõ mô phỏng không cung cấp ranh giới tin cậy hay bảo đảm ghi dữ liệu của máy chủ.

## 9. Tóm tắt để áp dụng

- Bắt đầu từ hợp đồng: tên trường, kiểu, đơn vị, khoảng, quan hệ và ý nghĩa của “thành công”.
- Dùng HTML và JavaScript để phản hồi nhanh, nhưng vẫn để dịch vụ tự kiểm tra mọi đầu vào nó tiếp nhận.
- Xử lý lỗi như một phần của luồng bình thường: giữ dữ liệu, chỉ rõ nơi sửa và xóa trạng thái lỗi khi đã không còn phù hợp.
- Chỉ trình bày kết quả sau khi hiểu nhánh phản hồi và xác nhận nó thuộc đúng bản gửi.
- Tách ví dụ mô phỏng khỏi kiến trúc thật: một hàm nằm trong trình duyệt không thể đóng vai trò kiểm tra máy chủ có thẩm quyền.

## Tài liệu tham khảo

1. [MDN — Client-side form validation](https://developer.mozilla.org/en-US/docs/Learn_web_development/Extensions/Forms/Form_validation): vai trò kiểm tra ở giao diện và yêu cầu phối hợp với phía máy chủ.
2. [WHATWG HTML — Constraint validation API](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#the-constraint-validation-api): hành vi kiểm tra và lỗi tùy chỉnh của điều khiển biểu mẫu.
3. [MDN — Number.isInteger()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isInteger): kiểm tra số nguyên không chuyển kiểu.
4. [W3C WAI — User Notification](https://www.w3.org/WAI/tutorials/forms/notifications/): tổ chức phản hồi lỗi và thông báo cho người dùng biểu mẫu.
5. [RFC 9110 — HTTP Semantics, mục 15.5.10 và 15.5.21](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10): ngữ nghĩa `409` và `422`.
6. [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): mô hình thông tin lỗi HTTP và khả năng mở rộng cho từng loại vấn đề.
