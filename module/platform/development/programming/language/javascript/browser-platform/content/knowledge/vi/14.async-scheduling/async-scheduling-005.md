# Chia nhỏ tác vụ dài và chủ động nhường luồng chính

> **Trọng tâm bài học:** Chia một công việc hữu hạn thành các đoạn có giới hạn và chọn chỗ chờ thật sự phù hợp để nhường quyền lập lịch. **Nguyên tắc cốt lõi:** Tách kích thước đoạn, quyền cập nhật của từng lượt và thời điểm công bố kết quả; có điểm nhường không có nghĩa đã paint hoặc đã xử lý một thao tác Hủy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận ra đoạn đồng bộ nào đang chiếm luồng chính, kể cả khi nó nằm trong hàm `async`.
- Chọn đơn vị xử lý nhỏ có đầu vào, đầu ra và chi phí có thể kiểm soát.
- Kết hợp giới hạn số phần tử với ngân sách thời gian mềm cho mỗi đoạn.
- Phân biệt nhường sang công việc tiếp theo với chỉ nối thêm microtask.
- Đặt quy tắc Hủy, Làm lại và công bố kết quả mà callback cũ không được phá.
- Đánh giá riêng tính đúng của bộ điều phối và trải nghiệm thực tế trong trình duyệt.


Một màn hình có nút “Tạo bản tổng hợp” không chỉ cần ra đúng kết quả. Trong lúc tính, người dùng còn muốn sửa lựa chọn cho lượt sau, bấm Hủy, hoặc tiếp tục thao tác ở phần khác của trang. Nếu handler giữ luồng chính cho đến khi làm xong mọi việc, các nút có mặt trên DOM vẫn chưa chắc được xử lý kịp lúc.

Bài này thiết kế một hàng công việc nhỏ, hữu hạn và hoàn toàn ngoại tuyến. Mục tiêu là hiểu cách đặt ranh giới giữa các đoạn xử lý, giữ kết quả nhất quán và thu hồi quyền cập nhật của lượt cũ. Không cần cố làm máy chậm đi để học cơ chế đó.

## 1. Bối cảnh và kiến thức chuẩn bị

Bạn cần biết hàm, vòng lặp, mảng, Promise, `async/await`, event listener và cập nhật DOM bằng `textContent`.

Không có yêu cầu tải dữ liệu, gửi biểu mẫu, lưu trữ hay cài thư viện trong ví dụ.

## 2. Bắt đầu từ khoảng thời gian không thể chen vào

### Một hàm async vẫn có phần đồng bộ

Xét một công cụ đọc các bản ghi bài học và tính tổng số phút. Nếu hàm xử lý cả danh sách trước điểm chờ đầu tiên, thêm từ khóa `async` không tự chia danh sách thành nhiều task.

```js
async function totalMinutes(records) {
  let total = 0;
  for (const record of records) {
    total += record.minutes;
  }
  return total;
}
```

Với vài bản ghi nhỏ, cách này có thể hoàn toàn hợp lý. Điều cần xem là công việc thật trong mỗi lượt: chuẩn hóa chuỗi, tra cứu, tạo node, đo layout, giải mã hay tính toán có thể có giá khác nhau. Không suy từ một vòng lặp cộng số rẻ sang kết luận rằng mọi danh sách cùng độ dài đều rẻ.

Một điểm chờ chỉ có ích cho khả năng đáp ứng nếu nó tạo đúng loại ranh giới. Promise đã hoàn thành không phải giấy phép để trình duyệt xử lý một task nhập liệu khác ngay giữa hai phần tính.

### Long task là tín hiệu đo, không phải ngân sách nên dùng hết

Long Tasks API dùng ngưỡng 50 ms cho báo cáo task dài. Không nên hiểu thành “mỗi đoạn cứ dưới 50 ms là giao diện tốt”. Một đoạn ngắn hơn vẫn có thể trễ so với nhu cầu tương tác, nhất là khi ghép thêm các phần việc khác. Ngược lại, đếm số phần tử không trực tiếp đo thời gian. [Đặc tả Long Tasks API](https://wicg.github.io/longtasks/#report-long-tasks)

Trong thiết kế dưới đây, ngân sách 4 ms chỉ là điểm bắt đầu để thử, không phải chuẩn chất lượng hoặc thời hạn mà JavaScript có thể cưỡng chế. Mã kiểm tra thời gian **sau một đơn vị việc**; nó không cắt ngang đơn vị ấy.

### Cơ hội render không đồng nghĩa một ảnh đã xuất hiện

Nhường luồng tạo chỗ để hệ thống lập lịch công việc khác. Nó không buộc trình duyệt phải vẽ giữa mọi hai đoạn, cũng không xác nhận nội dung vừa ghi đã đến mắt người dùng. HTML phân biệt task, microtask checkpoint và các cơ hội cập nhật rendering. Không dùng một mô hình cố định “mỗi task xong là paint” để suy kết quả. [HTML: event loop processing model](https://html.spec.whatwg.org/multipage/webappapis.html#event-loop-processing-model)

Đối với một nút Hủy, câu hỏi kiểm thử phù hợp là: khi thao tác Hủy được xử lý, lượt cũ có ngừng tạo thay đổi không? Đó là một bất biến của ứng dụng. “Người dùng luôn thấy đúng một khung tiến độ cho mỗi đoạn” lại là một lời hứa khác, không được ví dụ đưa ra.

## 3. Chia theo đơn vị có nghĩa, không chỉ cắt vòng lặp

Trước khi chọn API nhường, hãy viết ra một đơn vị việc.

Trong bài, một đơn vị là:

1. Đọc một bản ghi hư cấu có tiêu đề tối đa 80 code unit, nhóm thuộc danh sách cho phép và số phút là số nguyên nhỏ.
2. Chuẩn hóa tiêu đề thành chuỗi hiển thị.
3. Cộng vào bản tổng hợp riêng của lượt.
4. Giữ tối đa sáu dòng xem trước.

Đơn vị này không sửa DOM, không truy cập mạng và không gọi mã từ bản ghi. Mỗi bước có đầu ra kiểm tra được. Nếu trong ứng dụng thật một bản ghi có thể chứa tài liệu rất lớn, giới hạn “mỗi đoạn tám bản ghi” chưa giải quyết được trường hợp một bản ghi quá nặng. Khi đó phải chia tiếp bên trong đơn vị, đổi thuật toán, hoặc cân nhắc chuyển phần tính phù hợp sang Worker.

### Chụp đầu vào, giữ kết quả riêng

Có ba lựa chọn độc lập:

| Câu hỏi | Hợp đồng của lab | Vì sao chọn như vậy |
|---|---|---|
| Thay lựa chọn khi đang chạy có ảnh hưởng lượt hiện tại không? | Không; mỗi lượt chụp số bản ghi, cỡ đoạn và nhánh nhường ngay lúc bắt đầu | Tránh nửa lượt dùng cấu hình cũ, nửa lượt dùng cấu hình mới |
| Tiến độ có phải kết quả cuối không? | Không; nó chỉ cho biết phần đã duyệt của lượt hiện hành | Không nhầm một tổng còn thiếu với tổng đã nghiệm thu |
| Khi nào hiện bản tổng hợp? | Chỉ khi đã xử lý đủ và lượt vẫn còn quyền cập nhật | Hủy không để lại một kết quả mang vẻ hoàn tất |

Các bản ghi nguồn được tạo từ hằng trong tệp, số lượng tối đa 600. Chúng được đóng băng từng bản ghi; mỗi lượt chỉ lấy một mảng tham chiếu mới. Đó là hợp đồng đủ cho dữ liệu phẳng của lab, không phải khẳng định rằng `Object.freeze` sao chép sâu mọi cấu trúc.

Chuẩn bị dữ liệu, sao chép mảng và render cuối cũng có chi phí. Giới hạn nhỏ giúp những đoạn này có phạm vi rõ. Khi thay bằng đầu vào lớn thật, cần đo và thiết kế chúng lại, không chỉ tối ưu phần nằm trong vòng lặp chính.

## 4. Chọn điểm nhường đúng loại

### Microtask không phải đường nhường sang task khác

`queueMicrotask` dùng cho công việc trong hàng microtask. `await Promise.resolve()` cũng không tự biến vòng lặp CPU thành chuỗi task độc lập cho giao diện. Dùng chúng để giữ thứ tự hoặc ghép thay đổi nhỏ là một quyết định khác với nhường luồng chính. [HTML: microtask queuing](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#microtask-queuing)

Không cần tạo một chuỗi microtask dài để chứng minh điều này. Chỉ cần kiểm tra cơ chế hẹn tiếp: nó hẹn một task/continuation mới hay tiếp tục trong hàng microtask đang được xử lý?

### scheduler.yield và nhánh timer dự phòng

`scheduler.yield()` trả về Promise phục vụ tiếp tục sau khi nhường. Theo tài liệu WICG đang ở dạng Draft Community Group Report, continuation có quy tắc ưu tiên riêng, không giống đặt tùy tiện một timer; API cũng không nhận đối số signal trực tiếp. Bài gọi nó từ lượt bắt đầu bằng thao tác người dùng, không bọc trong `postTask` hay thiết kế hệ ưu tiên riêng. [WICG: Scheduler](https://wicg.github.io/scheduling-apis/#scheduler)

Khi API không có, lab dùng một Promise được hoàn thành bởi callback `setTimeout(..., 0)`. Đây là nhánh có ranh giới task nhưng **không giả lập ưu tiên continuation**. Con số 0 không có nghĩa chạy ngay hoặc đúng sau 0 ms; timer lồng còn chịu quy tắc delay tối thiểu. [HTML: timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

Dữ liệu tương thích MDN kiểm tra ngày 17/12/2026 ghi nhận `yield` từ Chrome 129, Firefox 142 và Safari chưa hỗ trợ; các mục mirror cần đọc theo hệ dữ liệu tương thích. Vì vậy mã kiểm tra **đúng phương thức** thay vì đoán từ tên trình duyệt hay chỉ từ sự tồn tại của `scheduler`. [Dữ liệu gốc Scheduler trong BCD](https://github.com/mdn/browser-compat-data/blob/main/api/Scheduler.json)

Lab cho phép ép dùng timer để kiểm tra nhánh dự phòng. Nếu một API hiện diện nhưng lời gọi thất bại, lượt báo lỗi; không âm thầm đổi chiến lược giữa chừng rồi báo rằng đã chạy thành công với nhánh cũ.

### Vì sao không dùng rAF hay idle callback cho mọi đoạn?

- Nếu việc chính là cập nhật theo khung hình, `requestAnimationFrame` đáng cân nhắc. Nhưng chuyển toàn bộ tính toán nặng vào callback đó không làm nó miễn chi phí.
- Với việc nền không gấp, `requestIdleCallback` có thể hợp ngữ nghĩa hơn; vẫn cần giới hạn công việc mỗi lần và xét tương thích.
- Bản tổng hợp do người dùng vừa yêu cầu không được lab định nghĩa là việc chỉ làm khi rảnh. Vì vậy bài chọn một vòng xử lý có điểm nhường rõ.

`requestIdleCallback` được đặc tả cho lập lịch việc nền hợp tác; callback không phải một giấy phép chạy không giới hạn. [Cooperative Scheduling of Background Tasks](https://w3c.github.io/requestidlecallback/)

## 5. Ngân sách mềm và quyền cập nhật

### Hai chốt cho một đoạn

Lab dừng đoạn khi đạt một trong hai điều kiện:

- Đã làm tối đa tám hoặc 24 bản ghi, tùy lựa chọn.
- Sau một bản ghi, thời gian đo đã chạm ngân sách 4 ms.

Chốt số lượng vẫn có ích khi phép đo thời gian có độ phân giải thô hoặc công việc quá rẻ. Chốt thời gian giúp đoạn co lại khi một thiết bị chậm hơn. Không chốt nào có thể ngắt một lần `analyzeRecord` đang chạy.

Dùng `performance.now()` để đo khoảng thời gian cùng time origin; đừng thay bằng giờ lịch rồi giả định không bị chỉnh. Các phép đo có thể bị giảm độ phân giải, và số hiển thị đến hai chữ số thập phân không có nghĩa độ chính xác tương ứng. [High Resolution Time](https://www.w3.org/TR/hr-time-3/#dom-performance-now)

### Hủy là thu hồi quyền, không tua ngược JavaScript

Một lượt được đại diện bằng một object riêng. Biến `current` chỉ trỏ đến lượt được quyền cập nhật UI:

- Bắt đầu: tạo object, gán vào `current`.
- Đang chờ: có thể bấm Hủy hoặc Làm lại.
- Hủy: đặt `current = null` **trước** khi giải quyết chỗ chờ.
- Tiếp tục: so object hiện tại với object của lượt; không còn khớp thì trả về.
- Hoàn thành: chỉ công bố tổng khi còn khớp.

Nhánh timer có hàm dọn chỗ chờ: xóa timer và resolve Promise để coroutine không bị treo mãi. Nhánh `scheduler.yield` không được lab hủy vật lý; sau khi Promise đó kết thúc, kiểm tra quyền sẽ chặn mọi cập nhật cũ.

Khi Hủy còn nằm trong hàng sự kiện, JavaScript chưa đọc được ý định ấy. Do đó độ dài đoạn nhỏ vẫn quan trọng. Một cờ `cancelled` đặt rất nhiều chỗ không giúp nút Hủy được xử lý giữa một hàm đồng bộ không nhường.

### Sơ đồ quyền tiếp tục của một lượt

```mermaid
flowchart TD
  A["Bắt đầu: chụp đầu vào và nhận quyền current"] --> B["Yêu cầu nhường trước đoạn"]
  B --> C{"Nhánh đã chọn cho lượt?"}
  C -->|"Có API"| D["Chờ scheduler.yield"]
  C -->|"Dự phòng"| E["Chờ timer có hàm dọn"]
  D --> F{"Lượt còn là current?"}
  E --> F
  F -->|"Không"| G["Trả về, không viết giao diện"]
  F -->|"Có"| H["Xử lý một bản ghi vào tổng riêng"]
  H --> I{"Còn bản ghi và chưa chạm hai chốt?"}
  I -->|"Có"| H
  I -->|"Không"| J["Chốt đoạn và công bố tiến độ"]
  J --> K{"Còn bản ghi?"}
  K -->|"Có"| B
  K -->|"Không và còn quyền"| L["Công bố kết quả hoàn tất"]
  L --> M["Thả current và báo hoàn tất"]
  N["Hủy hoặc Làm lại khi được xử lý"] --> O["Thu hồi current trước rồi dọn chỗ chờ timer"]
  O --> F
  D -->|"Reject"| P{"Catch còn sở hữu lượt?"}
  E -->|"Lỗi"| P
  P -->|"Không"| G
  P -->|"Có"| Q["Thả quyền, không công bố tổng và báo lỗi"]
```

Sơ đồ mô tả hợp đồng của controller, không mô phỏng bộ lập lịch trình duyệt. Mũi tên Hủy chỉ xảy ra khi handler Hủy thực sự được gọi; nó không chen ngang một lần xử lý bản ghi đang chạy. Sau đoạn cuối không cần một lần nhường mới để công bố kết quả nhỏ đã được giới hạn.

## 6. Ví dụ hoàn chỉnh: tổng hợp bài học theo từng đoạn

Lưu toàn bộ khối sau thành `chunked-summary.html`, rồi mở bằng trình duyệt có JavaScript hiện đại. Không có request mạng hoặc thư viện ngoài. Dữ liệu chỉ là bản ghi giả được tạo từ các hằng trong tệp.

Dữ kiện để đối chiếu:

- Chọn 180 bản ghi: mỗi nhóm có 60 bài; tổng 1.800 phút.
- Chọn 600 bản ghi: mỗi nhóm có 200 bài; tổng 6.000 phút.
- Số đoạn có thể lớn hơn phép chia theo cỡ đoạn do ngân sách thời gian.
- Lab nhỏ nên có thể hoàn tất rất nhanh. Không tăng tải, tạo vòng đợi bận hoặc làm chậm máy chỉ để dễ bấm Hủy; dùng kiểm thử có chỗ chờ điều khiển được cho nhánh đó.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Tổng hợp theo đoạn nhỏ</title>
  <style>
    body { font: 1rem/1.55 system-ui, sans-serif; max-width: 48rem;
      margin: 2rem auto; padding: 0 1rem; color: #182536; }
    label { display: block; margin-top: .8rem; }
    select, button { font: inherit; padding: .45rem; }
    button { margin: .8rem .3rem .3rem 0; }
    :focus-visible { outline: 3px solid #9b4600; outline-offset: 3px; }
    progress { width: 100%; }
    section { border-top: 1px solid #a8b3c0; margin-top: 1rem; }
    #result:empty { display: none; }
  </style>
</head>
<body>
  <h1>Tổng hợp bài học ngoại tuyến</h1>
  <p id="configHint">Lựa chọn đang sửa áp dụng cho lượt bắt đầu kế tiếp.</p>

  <label for="count">Số bản ghi</label>
  <select id="count" aria-describedby="configHint">
    <option value="180">180</option>
    <option value="600" selected>600</option>
  </select>

  <label for="cap">Tối đa mỗi đoạn</label>
  <select id="cap" aria-describedby="configHint">
    <option value="8">8 bản ghi</option>
    <option value="24">24 bản ghi</option>
  </select>

  <label for="mode">Cách nhường</label>
  <select id="mode" aria-describedby="configHint">
    <option value="auto">Ưu tiên scheduler.yield nếu có</option>
    <option value="timer">Luôn dùng timer dự phòng</option>
  </select>

  <div>
    <button id="start" type="button">Bắt đầu</button>
    <button id="cancel" type="button">Hủy lượt hiện tại</button>
    <button id="reset" type="button">Làm lại màn hình</button>
    <button id="probe" type="button">Ghi nhận thao tác khác</button>
  </div>
  <p id="probeText">Thao tác khác: 0</p>
  <p id="status" role="status" aria-atomic="true">Sẵn sàng.</p>

  <section aria-labelledby="progressHeading">
    <h2 id="progressHeading">Tiến độ lượt hiện tại</h2>
    <label for="progress">Bản ghi đã duyệt</label>
    <progress id="progress" value="0" max="600"></progress>
    <p id="progressText">Chưa có lượt.</p>
    <p id="metrics">Chưa có số đo.</p>
  </section>
  <section aria-labelledby="resultHeading">
    <h2 id="resultHeading">Bản tổng hợp hoàn tất</h2>
    <div id="result"></div>
  </section>

  <script>
    "use strict";
    (() => {
      const GROUPS = Object.freeze(["dom", "events", "forms"]);
      const DATA = Object.freeze(Array.from({ length: 600 }, (_, i) =>
        Object.freeze({
          title: "  Bài học   " + (i + 1) + "  ",
          group: GROUPS[i % GROUPS.length],
          minutes: 8 + (i % 5)
        })
      ));
      const ui = Object.fromEntries([
        "count", "cap", "mode", "start", "cancel", "reset", "probe",
        "probeText", "status", "progress", "progressText", "metrics", "result"
      ].map(id => [id, document.getElementById(id)]));
      const BUDGET_MS = 4;
      let current = null;
      let probeCount = 0;

      function isCurrent(run) {
        return current === run;
      }

      function analyzeRecord(record) {
        if (typeof record.title !== "string" || record.title.length > 80 ||
            !GROUPS.includes(record.group) ||
            !Number.isInteger(record.minutes) ||
            record.minutes < 0 || record.minutes > 60) {
          throw new TypeError("Bản ghi ngoài hợp đồng của lab");
        }
        return {
          title: record.title.normalize("NFC").trim().replace(/\s+/gu, " "),
          group: record.group,
          minutes: record.minutes
        };
      }

      function publishProgress(run) {
        if (!isCurrent(run)) return;
        ui.progress.max = run.rows.length;
        ui.progress.value = run.done;
        ui.progressText.textContent =
          "Đã duyệt " + run.done + "/" + run.rows.length +
          " bản ghi; " + run.chunks + " đoạn.";
        ui.metrics.textContent =
          run.path + "; " + run.yields + " lần yêu cầu nhường; " +
          "đoạn tính dài nhất đo được " + run.maxWorkMs.toFixed(2) + " ms.";
      }

      async function yieldNow(run) {
        run.yields += 1;
        if (run.scheduler) {
          await run.scheduler.yield();
          return;
        }
        await new Promise(resolve => {
          let settled = false;
          const finish = () => {
            if (settled) return;
            settled = true;
            run.cancelWait = null;
            resolve();
          };
          const id = setTimeout(finish, 0);
          run.cancelWait = () => {
            clearTimeout(id);
            finish();
          };
        });
      }

      function cancelCurrent(message, announce = true) {
        const old = current;
        if (!old) {
          if (announce) ui.status.textContent = "Không có lượt đang chạy.";
          return false;
        }
        current = null;
        if (old.cancelWait) old.cancelWait();
        if (announce) {
          ui.status.textContent = message;
          ui.progressText.textContent =
            "Đã hủy ở " + old.done + "/" + old.rows.length +
            "; chưa công bố bản tổng hợp.";
        }
        return true;
      }

      function publishResult(run) {
        const summary = document.createElement("p");
        summary.textContent =
          run.done + " bài; tổng " + run.totalMinutes + " phút. " +
          "DOM: " + run.counts.dom + "; Events: " + run.counts.events +
          "; Forms: " + run.counts.forms + ".";
        const list = document.createElement("ul");
        for (const title of run.preview) {
          const item = document.createElement("li");
          item.textContent = title;
          list.append(item);
        }
        ui.result.replaceChildren(summary, list);
      }

      async function execute(run) {
        try {
          await yieldNow(run);
          if (!isCurrent(run)) return;
          while (run.done < run.rows.length) {
            const started = performance.now();
            let taken = 0;
            do {
              const item = analyzeRecord(run.rows[run.done]);
              run.totalMinutes += item.minutes;
              run.counts[item.group] += 1;
              if (run.preview.length < 6) run.preview.push(item.title);
              run.done += 1;
              taken += 1;
            } while (
              run.done < run.rows.length &&
              taken < run.cap &&
              performance.now() - started < BUDGET_MS
            );
            run.chunks += 1;
            run.maxWorkMs = Math.max(
              run.maxWorkMs, performance.now() - started
            );
            publishProgress(run);
            if (!isCurrent(run)) return;
            if (run.done < run.rows.length) {
              await yieldNow(run);
              if (!isCurrent(run)) return;
            }
          }
          if (!isCurrent(run)) return;
          publishResult(run);
          current = null;
          ui.status.textContent =
            "Hoàn tất " + run.done + " bài. Bản tổng hợp đã sẵn sàng.";
        } catch (error) {
          if (!isCurrent(run)) return;
          current = null;
          if (run.cancelWait) run.cancelWait();
          ui.result.replaceChildren();
          ui.status.textContent =
            "Có lỗi xử lý. Chưa công bố bản tổng hợp; có thể thử lại.";
          ui.progressText.textContent =
            "Lượt lỗi sau " + run.done + " bản ghi.";
          console.error("Lỗi trong lab tổng hợp:", error);
        }
      }

      function start() {
        if (current) {
          ui.status.textContent =
            "Một lượt đang chạy. Hãy Hủy trước khi bắt đầu lượt khác.";
          return;
        }
        const count = Number(ui.count.value);
        const cap = Number(ui.cap.value);
        const mode = ui.mode.value;
        if (![180, 600].includes(count) || ![8, 24].includes(cap) ||
            !["auto", "timer"].includes(mode)) {
          ui.status.textContent = "Cấu hình không hợp lệ.";
          return;
        }
        const candidate = globalThis.scheduler;
        const scheduler = mode === "auto" && candidate &&
          typeof candidate.yield === "function" ? candidate : null;
        const run = {
          rows: DATA.slice(0, count), cap, scheduler,
          path: scheduler ? "scheduler.yield" : "timer dự phòng",
          done: 0, chunks: 0, yields: 0, maxWorkMs: 0,
          totalMinutes: 0, counts: { dom: 0, events: 0, forms: 0 },
          preview: [], cancelWait: null
        };
        current = run;
        ui.result.replaceChildren();
        publishProgress(run);
        ui.status.textContent = "Đang tổng hợp " + count + " bài.";
        void execute(run);
      }

      ui.start.addEventListener("click", start);
      ui.cancel.addEventListener("click", () => {
        cancelCurrent("Đã hủy. Không có bản tổng hợp mới.");
      });
      ui.reset.addEventListener("click", () => {
        cancelCurrent("", false);
        ui.result.replaceChildren();
        ui.progress.value = 0;
        ui.progressText.textContent = "Chưa có lượt.";
        ui.metrics.textContent = "Chưa có số đo.";
        ui.status.textContent = "Đã làm lại màn hình; lựa chọn được giữ.";
      });
      ui.probe.addEventListener("click", () => {
        probeCount += 1;
        ui.probeText.textContent = "Thao tác khác: " + probeCount;
      });
      window.addEventListener("pagehide", () => {
        cancelCurrent("Đã dừng lượt khi rời trang.");
      });
    })();
  </script>
</body>
</html>
```

## 7. Đọc ví dụ bằng những quyết định quan trọng

### 7.1. Nhường trước đoạn tính đầu tiên

Handler ghi trạng thái bắt đầu, rồi `execute` chờ một lượt nhường trước khi duyệt. Như vậy phần tính không nối ngay vào toàn bộ phần chuẩn bị của handler.

Đây vẫn không phải lệnh “hãy paint trạng thái bắt đầu trước”. Nếu dữ liệu rất nhỏ, kết quả có thể xuất hiện mà bạn không kịp phân biệt các trạng thái trung gian. Mục tiêu của điểm chờ là tạo ranh giới lập lịch, không kéo dài tác vụ để làm hiệu ứng tiến độ.

### 7.2. Cỡ đoạn là trần số bản ghi, không phải số bản ghi cố định

Với 600 bản ghi và cap 8, một lượt hoàn tất cần **ít nhất** 75 đoạn. Có thể nhiều hơn nếu thời gian đạt 4 ms sớm. Khi hoàn tất bình thường, mã có một lần nhường ban đầu và một lần giữa các đoạn, nên số lần yêu cầu nhường bằng số đoạn.

Nếu Hủy hoặc lỗi, không dùng đẳng thức đó làm điều kiện buộc mọi lượt phải thỏa. Chẳng hạn Hủy ngay ở chỗ chờ đầu tiên có thể cho yields bằng 1 và chunks bằng 0. Một lần yêu cầu nhường cũng không đồng nghĩa một sự kiện người dùng đã được xử lý ở giữa.

### 7.3. Số đo chỉ bao đoạn tính

`maxWorkMs` bắt đầu ngay trước vòng `do...while`, kết thúc sau phần cập nhật bộ tổng hợp trong bộ nhớ. Nó không bao toàn bộ handler, các microtask, `publishProgress`, render cuối, CSS hoặc công việc khác của trang.

Nhờ tên và phạm vi rõ, số đó hữu ích để so hai cấu hình trong một điều kiện kiểm thử. Nó không được gắn nhãn “thời gian task dài nhất” hoặc “độ trễ nhập liệu”. Muốn đánh giá các câu hỏi sau, phải quan sát thêm bằng trình duyệt và công cụ đo tương ứng.

### 7.4. Không cập nhật một live region sau mỗi đoạn

Tiến độ số được ghi vào `progress` và đoạn văn bình thường. Vùng `status` chỉ thay ở các mốc hành động, không nhận một thông báo cho mỗi tám bản ghi. Bài không coi việc ghi vào `role="status"` là bằng chứng trình đọc màn hình đã nói đúng câu; cần thử tổ hợp trình duyệt/công nghệ hỗ trợ thật.

Các nút giữ nguyên nhãn và không bị code ép chuyển focus. Tuy vậy, thứ tự Tab, độ rõ focus và cách thông báo tiến độ vẫn là phần phải kiểm tra trực tiếp. Không kết luận một giao diện tiếp cận được chỉ vì thuộc tính ARIA có mặt.

### 7.5. Callback cũ được phép thức dậy nhưng không được viết

Xét chuỗi:

1. Lượt A chờ.
2. Người dùng Hủy A, rồi Bắt đầu B.
3. Continuation của A kết thúc chờ sau B đã bắt đầu.
4. `current === A` là false, nên A trả về.
5. B tiếp tục dùng object, số đếm và bản tổng hợp riêng.

Không dùng một cờ toàn cục `running = true` để thay thế phép so danh tính. Nếu B đã đặt cờ true trở lại, A có thể tưởng mình vẫn hợp lệ. Danh tính lượt tránh lỗi “cũ nhưng thấy cờ mới”.

Quy tắc này cũng áp dụng cho nhánh `catch`: lỗi muộn của A không được xóa kết quả hoặc ghi thông báo lỗi lên B.

### 7.6. Hủy không có nghĩa hoàn tác mọi tác dụng phụ

Lab chỉ thay bộ tổng hợp riêng và tiến độ cho đến lúc hoàn tất, nên Hủy không phải hoàn tác dữ liệu ngoài trang. Nếu thay `analyzeRecord` bằng thao tác gửi hoặc lưu có tác dụng phụ, hợp đồng hiện tại không còn đủ. Phải thiết kế riêng tính lặp lại, xác nhận và trạng thái đã cam kết; không hứa nút Hủy sẽ tự thu hồi những gì bên ngoài đã nhận.

## 8. Thử các nhánh trước khi nói về tốc độ

Dưới đây là **kế hoạch kiểm thử**, không phải kết quả quan sát đã chạy trên một trình duyệt cụ thể.

| Ca | Thao tác | Điều cần đối chiếu |
|---|---|---|
| 180 bản ghi | Chạy auto, cap 8 | Tổng 1.800 phút, 60 bài mỗi nhóm, sáu dòng xem trước |
| 600 bản ghi | Chạy auto, cap 24 | Tổng 6.000 phút, 200 bài mỗi nhóm |
| Ép dự phòng | Chọn timer rồi chạy | Metrics ghi timer; kết quả nghiệp vụ không đổi |
| Thiếu API | Chạy trong môi trường không có phương thức yield | Không phát sinh lỗi chỉ vì thiếu phương thức; dùng timer |
| Bắt đầu chồng | Bấm Bắt đầu khi còn lượt | Không tạo bộ tổng hợp thứ hai; báo đang có lượt |
| Đổi lựa chọn | Sửa count/cap/mode khi đang chạy | Lượt cũ dùng snapshot; lượt sau dùng lựa chọn mới |
| Hủy trong chỗ chờ | Hủy một lượt còn đang chạy | Không công bố kết quả cuối; tiến độ dừng |
| Hủy rồi bắt đầu | Cho A chờ, Hủy, bắt đầu B, rồi cho A tiếp tục | A không ghi lên B, kể cả lỗi muộn |
| Làm lại khi chờ | Bấm Làm lại, rồi đợi callback cũ | Không tự xuất hiện lại kết quả/tiến độ cũ |
| Thao tác khác | Dùng nút ghi nhận khi có cơ hội thao tác | Bộ đếm khác hoạt động độc lập; không suy ra SLA từ một lần thử |
| Lỗi lời gọi nhường | Cho adapter yield reject trong test có kiểm soát | Chỉ lượt hiện hành được báo lỗi; lần chạy sau vẫn dùng được |
| Rời rồi trở lại trang | Đi khỏi trang khi chờ, xét cả quay lại bằng lịch sử | Lượt cũ đã mất quyền; màn hình không tự hoàn tất lượt cũ |

Đối với ca Hủy, một lượt thật có thể quá nhanh để thao tác bằng tay. Có thể dùng debugger để dừng ở điểm chờ, hoặc kiểm thử controller bằng Promise do bộ kiểm thử giữ quyền resolve. **Promise điều khiển này chỉ kiểm tra quyền cập nhật và vòng đời; nó không chứng minh cách trình duyệt lập lịch yield.**

Không sửa lab thành công việc lớn, vòng chờ bận hoặc chuỗi vô hạn để tạo tình huống xấu. Dữ liệu nhỏ đủ kiểm tra rằng thuật toán có đúng các chốt và không bỏ sót bản ghi.

### Ghi bằng chứng đúng tên

- **Kiểm tra thuần:** đưa bản ghi hợp lệ/không hợp lệ vào phần chuẩn hóa và đối chiếu tổng; không cần đồng hồ thật.
- **Mock/controller:** điều khiển chỗ chờ, cho A tiếp tục sau B, đối chiếu không có ghi cũ; không gọi đây là kiểm thử native scheduler.
- **Tích hợp trình duyệt:** mở tệp, chạy hai nhánh, ghi phiên bản, trạng thái tab, cap và dữ liệu; quan sát tác vụ/độ dài đoạn bằng DevTools.
- **Bàn phím và AT:** thử đường Tab, kích hoạt nút, trạng thái Hủy/hoàn tất và thông báo; ghi riêng điều chưa thử.
- **Đo hiệu năng:** ghi cả tổng thời gian lẫn chi phí từng đoạn và cảm nhận nhập liệu. Một số đo tốt không thay cho các phần còn lại.

Bản thân bài này không đưa ra số hiệu năng hoặc kết quả native/browser/AT đã được chứng minh bằng các mock.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả cần đối chiếu | Điều chỉnh phù hợp |
|---|---|---|
| Hàm async nhưng nút Hủy vẫn chờ lâu | Phần đồng bộ trước điểm nhường hoặc một bản ghi giữ luồng quá lâu | Chia đơn vị nhỏ hơn hoặc đổi nơi xử lý |
| Có await ở mỗi phần tử mà UI vẫn không có chỗ xử lý task khác | Chỉ chờ Promise đã hoàn thành hoặc nối microtask, không tạo ranh giới task cần thiết | Dùng ranh giới phù hợp với mục tiêu nhường |
| Công việc nhẹ mà tổng thời gian tăng nhiều | Nhường quá dày và ghi UI quá thường có thể làm chi phí điều phối lấn phần tính | Đo rồi điều chỉnh cap/ngân sách, không bỏ toàn bộ chốt |
| Cap thấp nhưng đoạn vẫn dài | Một phần tử hoặc bước công bố sau đoạn vẫn có chi phí lớn, ngoài khả năng cắt của cap | Đo từng phần; ngân sách không ngắt ngang một hàm |
| Hủy xong lại xuất hiện kết quả | Thiếu kiểm tra danh tính sau await cho phép continuation cũ công bố | Thu hồi quyền trước; kiểm tra ở mọi đường tiếp tục |
| Hủy timer xong hàm async treo | Xóa callback duy nhất sẽ resolve mà không settle chỗ chờ theo đường khác | Dọn timer và giải quyết chỗ chờ theo hợp đồng |
| Lỗi cũ xóa màn hình lượt mới | Catch không kiểm tra quyền nên lỗi từ A ghi đè B | Guard cả đường thành công lẫn lỗi |
| Tổng chỉ đúng với một cấu hình | Đọc lại input giữa lượt làm thay đổi dữ kiện mà bộ tổng hợp đang dùng | Chụp cấu hình một lần |
| Đổi progress nhưng không thấy từng bước | Ghi DOM không đảm bảo một lần paint cho mỗi thay đổi | Kiểm tra kết quả và rendering bằng bằng chứng riêng |
| Giọng đọc thông báo dồn dập | Ghi status sau mọi đoạn có thể tạo phản hồi quá dày thay vì mốc tác vụ | Giữ mốc thông báo có ý nghĩa; thử AT thật |
| Cứ dưới 50 ms là cho PASS | Dùng ngưỡng báo cáo long task thay cho mục tiêu tương tác bỏ sót nhu cầu thực tế | Đặt mục tiêu theo tác vụ và đo trong bối cảnh |
| Dữ liệu lớn vẫn chậm sau khi chia vòng lặp | Chuẩn bị, sao chép, công bố DOM cuối hoặc thuật toán còn tốn dù vòng lặp đã có yield | Xem toàn đường đi, không chỉ điểm yield |

## 9. Áp dụng ngoài phòng thực hành

### Chọn ngân sách bằng phản hồi, không bằng một con số truyền miệng

Giữ trần số lượng và đo cùng một đầu vào trên các thiết bị mục tiêu. Nếu từng bản ghi nhanh nhưng số lượt hẹn quá lớn, tăng cap có thể giảm overhead. Nếu thời gian mỗi đơn vị dao động mạnh, giảm cap chưa đủ; cần tách việc hoặc dùng một chiến lược khác.

Phần logic tính và phần công bố UI cũng có thể có nhịp khác nhau. Có thể tổng hợp nhiều đoạn trước khi cập nhật một tiến độ nhìn thấy, miễn người dùng vẫn có thông tin đúng và nhánh Hủy không phụ thuộc vào tần suất render. Không nên thêm một scheduler thứ hai cho UI trước khi có nhu cầu rõ; càng nhiều lịch, càng cần sổ quyền sở hữu.

### Worker không phải bản thay tên cho yield

Yield hợp tác vẫn tính trên luồng đang chạy. Nếu phần CPU phù hợp có thể tách khỏi DOM và được đo là đáng chuyển đi, Worker là một hướng thiết kế khác. Khi chuyển, cần tính chi phí truyền dữ liệu, sở hữu kết quả, hủy và kết thúc worker. Bài không giả định chỉ cần bọc phần tử vào Promise là đã chuyển luồng.

### Ưu tiên không thay cho tính đúng

Một hệ thống lớn có thể dùng các mức ưu tiên hoặc nhiều hàng công việc. Trước khi thêm chúng, hãy giữ các bất biến đơn giản: dữ liệu snapshot, kết quả chưa cam kết tách riêng, một chủ sở hữu UI và callback cũ không có quyền viết. Thứ tự ưu tiên tốt không sửa được tổng sai hoặc kết quả từ lượt đã bị Hủy.

## Bài thực hành

Làm từng bài trên bản sao ngoại tuyến và dữ liệu hư cấu; không tăng số bản ghi vượt giới hạn của lab. Ghi riêng **kết quả mong đợi**, **kết quả đã quan sát** và **phần chưa chạy**. Không dùng số đo hoặc fixture thay cho chứng cứ native.

### Bài 1 — Chứng minh tổng không phụ thuộc cách chia

Đầu vào là 180 bản ghi do lab tạo, lần lượt dùng cap 8 và cap 24. Chạy mỗi cấu hình ở chế độ auto và timer dự phòng; giữ nguyên dữ liệu và quy tắc chuẩn hóa.

Đầu ra cần nộp: bảng bốn ca có tổng phút, số bài mỗi nhóm, sáu tên xem trước, số đoạn và số lần yêu cầu nhường. Nêu một quan hệ số học phải đúng khi hoàn tất và một đại lượng không cần giống nhau. Nếu auto không có API, ghi đúng nhánh đã dùng, không gọi đó là ca native scheduler.

### Bài 2 — Kiểm thử Hủy mà không làm máy chậm

Trong harness riêng của bản sao lab, cấp một đối tượng scheduler giả có phương thức yield trả Promise do test giữ quyền resolve/reject. Không sửa scheduler thật của trang đang sử dụng. Ghi lại mọi lần result, progressText và status bị ghi.

Bắt đầu A rồi Hủy ngay ở chỗ chờ đầu; bắt đầu B trước khi cho A resolve. Cho B xử lý ít nhất một đoạn. Lặp ca độc lập với A reject muộn; thêm ca Làm lại trong lúc A chờ.

Đầu ra: bảng thứ tự thao tác, chủ sở hữu mong đợi và mọi lần ghi quan sát được. A không được công bố kết quả hoặc xóa thông báo/tiến độ của B sau khi mất quyền. Không kết luận gì về lịch native từ test này.

### Bài 3 — Giảm số lần cập nhật tiến độ

Dùng 180 bản ghi và cap 8. Thay chính sách **trong execute**: chỉ công bố tiến độ sau mỗi ba đoạn tính và luôn công bố ở đoạn cuối. Giữ lần công bố ban đầu trong start, điểm nhường sau mỗi đoạn và các handler Hủy/Làm lại.

Đầu ra: thay đổi mã chính xác, một bảng đếm chunks/yields/lần công bố tiến độ và một ca Hủy ở giữa hai lần công bố. Không dùng số lần ghi UI làm số lần nhường. Không yêu cầu trạng thái tiến độ trung gian phải được paint.

### Bài 4 — Đưa dữ liệu lỗi vào kiểm thử thuần

Dùng riêng hai bản ghi: `{ title: "Bài A", group: "dom", minutes: 8.5 }` và `{ title: "Bài B", group: "other", minutes: 10 }`. Thêm bản ghi đối chứng hợp lệ `{ title: "  Bài   C  ", group: "forms", minutes: 0 }`.

Đầu ra: ba kết quả của analyzeRecord hoặc bản sao nguyên hàm này trong harness. Sau đó kiểm tra bản sao controller với một trong hai bản ghi lỗi ở vị trí đầu vào nhỏ, xác nhận không có tổng hoàn tất và lượt sau với dữ liệu gốc vẫn hoạt động. Không thêm tải hoặc dữ liệu thật.

### Bài 5 — Viết hợp đồng cho một công việc khác

Thiết kế công cụ chuẩn hóa tối đa 120 nhãn bài học hư cấu, mỗi nhãn tối đa 80 code unit. Đầu ra là tối đa sáu nhãn xem trước và tổng số nhãn đã chuẩn hóa; không có mạng/lưu trữ.

Đầu ra cần nộp: bảng nêu đơn vị việc, giới hạn đầu vào, phần không thể ngắt, snapshot, ngân sách mềm, chỗ nhường, điểm commit và đường Hủy/Làm lại. Viết thêm ba tiêu chí nghiệm thu cho đổi lựa chọn giữa lượt, callback cũ và một nhãn không hợp lệ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.** Cả bốn ca hoàn tất đều có tổng **1.800 phút**, **60 bài DOM, 60 Events và 60 Forms**. Sáu tên đã chuẩn hóa là “Bài học 1”, “Bài học 2”, “Bài học 3”, “Bài học 4”, “Bài học 5”, “Bài học 6”. Chu kỳ số phút 8–12 có tổng 50 mỗi năm bản ghi, lặp 36 lần; nhóm luân phiên ba giá trị, mỗi nhóm nhận 60 bản ghi. Mỗi chỉ số được tăng đúng một lần nên cách chia đoạn không đổi kết quả nghiệp vụ.

- Cap 8 cần ít nhất 23 đoạn; cap 24 cần ít nhất 8 đoạn. Đây là cận dưới, không bắt buộc số đoạn đúng bằng cận: chốt 4 ms có thể kết thúc đoạn sớm.
- Ở lượt hoàn tất không lỗi/Hủy, **yields bằng chunks**: một lần nhường đầu tiên cộng một lần giữa mỗi hai đoạn.
- Tổng thời gian, số đoạn thực tế và maxWorkMs không phải bất biến giữa hai nhánh. Nhánh timer có thể chịu delay, và phép đo có độ phân giải/chi phí riêng.
- Nếu chưa chạy browser, bảng nên ghi “mong đợi theo thuật toán”, không điền số đo giả. Bằng chứng bốn ca dùng mock chỉ xác nhận thuật toán và adapter đã chọn.

**Bài 2.** Test lưu Promise đầu của A vào sổ chờ riêng, chụp trace sau khi Hủy và bắt đầu B. Hủy đặt current thành null trước; B nhận một object mới. Vì thế resolve A chỉ đánh thức continuation cũ, gặp `current !== A` và trả về trước vòng xử lý. Với reject A, catch cũng gặp guard và trả về; nó không xóa result hoặc ghi lỗi lên B.

| Bước | Ai có quyền? | Điều cần đối chiếu |
|---|---|---|
| Bắt đầu A, giữ Promise đầu | A | Có trạng thái bắt đầu; chưa công bố tổng |
| Hủy A | Không có | Handler Hủy được phép ghi thông báo Hủy |
| Bắt đầu B, giữ Promise đầu B | B | B có trạng thái bắt đầu và tiến độ riêng |
| Resolve hoặc reject Promise A | B | Không có ghi UI do A sau thời điểm mất quyền |
| Resolve từng chỗ chờ B theo số hữu hạn | B, rồi không có khi xong | Chỉ B công bố tổng đúng |
| Ca mới: A chờ, bấm Làm lại, rồi resolve A | Không có | Progress về 0, result rỗng và không tự trở lại |

Không so trace tổng bằng “không có ghi nào”: handler Hủy, Làm lại và B có quyền ghi. Phải gắn mỗi ghi với lượt hoặc mốc điều khiển tương ứng. Với nhánh timer, thêm ca Hủy khi timer chưa chạy: hàm dọn gọi clearTimeout và resolve chỗ chờ để execute có thể thoát qua guard. Với nhánh giả scheduler, test chủ động settle Promise cũ để kiểm tra continuation; điều đó không chứng minh ứng dụng hủy vật lý scheduler.yield.

**Bài 3.** Giữ nguyên publishProgress. Trong execute, thay đúng lời gọi publishProgress sau khi tăng chunks và cập nhật maxWorkMs bằng:

```js
if (run.chunks % 3 === 0 || run.done === run.rows.length) {
  publishProgress(run);
}
```

Không thay lời gọi trong start và không dời await yieldNow. Nếu lượt hoàn tất với C đoạn, số lần gọi publishProgress **trong execute** là `Math.ceil(C / 3)`; cộng thêm một lần ban đầu trong start nếu đang đếm toàn lượt. Số lần yêu cầu nhường vẫn bằng C ở lượt hoàn tất bình thường. Nếu C chia hết cho 3, đoạn cuối chỉ gọi một lần do một điều kiện OR, không gọi hai lần.

Ca Hủy sau đoạn thứ tư minh họa sự khác nhau: con trỏ nội bộ đã qua bốn đoạn nhưng lần công bố thường gần nhất ở đoạn ba. Handler Hủy vẫn lấy old.done để ghi vị trí thật; không cần gọi publishProgress cho lượt đã mất quyền. Với test có đồng hồ cố định khiến mỗi đoạn lấy đủ cap, 180 bản ghi/cap 8 cho C=23, tám lần công bố trong execute và một lần đầu. Đồng hồ fixture chỉ làm test xác định, không dự đoán số đoạn native.

**Bài 4.** Hai bản ghi đầu phải ném TypeError trước khi trả item; một bản ghi vi phạm miền số nguyên, bản còn lại vi phạm danh sách nhóm. Bản đối chứng trả `{ title: "Bài C", group: "forms", minutes: 0 }`; số 0 hợp lệ vì miền là từ 0 tới 60, không được kiểm tra bằng truthiness.

Trong controller, dùng bản sao mảng hữu hạn có bản ghi lỗi để test. Khi analyzeRecord ném, execute chuyển sang catch, chỉ nếu còn là current mới thả quyền, xóa result và ghi trạng thái lỗi. Các tổng nội bộ có thể đã có phần tính trước lỗi nhưng không được xuất bản như kết quả hoàn tất. Sau lỗi, start với dữ liệu gốc tạo object mới nên có thể hoàn tất. Không kiểm tra bằng cách sửa DATA đóng băng tại runtime; harness cấp fixture cho bản sao có điểm tiêm phụ thuộc rõ ràng. Lỗi dữ liệu và lỗi yield có thể cùng đi qua catch nhưng phải được ghi nhận là hai nguyên nhân khác nhau trong báo cáo test.

**Bài 5.** Một hợp đồng mẫu:

| Phần | Quy tắc đề xuất |
|---|---|
| Đơn vị việc | Kiểm tra một chuỗi, NFC, trim và gom khoảng trắng; trả chuỗi, không sửa DOM |
| Giới hạn | Mảng tối đa 120 phần tử; mỗi phần tử là chuỗi tối đa 80 code unit; từ chối cả lượt nếu ngoài hợp đồng |
| Snapshot | Sao chép mảng chuỗi và cấu hình ngay lúc Bắt đầu; đổi lựa chọn chỉ ảnh hưởng lượt sau |
| Phần đồng bộ | Chuẩn bị nhỏ, một lần chuẩn hóa chuỗi và commit sáu dòng cuối; không giả vờ ngân sách ngắt được chúng |
| Chia đoạn | Tối đa 8 nhãn, dừng sớm khi chạm ngân sách mềm đã chọn sau một nhãn |
| Chỗ nhường | Trước đoạn đầu và giữa các đoạn, dùng scheduler.yield hoặc timer đã khai báo |
| Commit | Chỉ current và đã duyệt đủ mới thay kết quả cuối bằng DOM text APIs |
| Hủy/Làm lại | Thu hồi current trước, dọn timer và settle chỗ chờ nếu có; callback cũ phải thoát ở cả thành công lẫn catch |

Ba tiêu chí nghiệm thu: đổi cấu hình khi A chờ không đổi snapshot A; Hủy A rồi bắt đầu B khiến mọi continuation A không được ghi lên B; nhãn là object thay vì chuỗi làm lượt lỗi mà không công bố kết quả hoàn tất, sau đó lượt hợp lệ vẫn dùng được. Bảng là một phương án thiết kế chứ chưa phải kết quả browser. Cần thử thêm Tab, thông báo trạng thái và việc người dùng có thao tác được trong các điều kiện thực tế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm async vào một hàm xử lý mảng chưa tự chia phần tính thành nhiều task?
2. Một ngân sách 4 ms có cưỡng chế dừng ngay bản ghi đang được xử lý không? Vì sao?
3. Vì sao clearTimeout chưa đủ để kết thúc một hàm async đang await Promise của timer?
4. Tại sao một cờ running chung có thể sai sau khi Hủy A rồi bắt đầu B?
5. Có scheduler.yield nghĩa là đã hỗ trợ mọi phương thức Scheduler và chắc chắn đã paint sau await không?
6. Nếu maxWorkMs nhỏ nhưng giao diện vẫn đáp ứng kém, cần xem thêm những phần việc nào?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Phần trước điểm chờ vẫn chạy đồng bộ. async tạo hợp đồng Promise cho kết quả/lỗi, không tự tách vòng lặp; chờ một Promise đã xong còn có thể chỉ nối microtask, không tạo ranh giới task nhập liệu mà mục tiêu yêu cầu.
2. Không. Đồng hồ được đọc giữa các đơn vị việc; một lời gọi đang chạy phải trả về mới đến phép kiểm tra tiếp theo. Ngân sách là chốt mềm kết hợp trần số bản ghi, không phải quyền ngắt JavaScript.
3. clearTimeout chỉ dọn lịch callback. Nếu callback là nơi duy nhất gọi resolve mà không có đường settle khác, coroutine có thể chờ mãi. Adapter của lab vừa dọn timer vừa resolve theo hợp đồng, rồi guard quyền quyết định thoát.
4. B đặt running=true trở lại có thể khiến continuation A tưởng nó vẫn đang hoạt động. So identity `current === run` phân biệt được hai lượt; catch cũng cần guard để lỗi cũ không ghi lên B.
5. Không cho cả hai. Kiểm tra đúng phương thức đã dùng và không suy ra API khác từ object scheduler. Nhường tạo ranh giới lập lịch; paint là quan sát/khâu rendering khác, không có số khung hiển thị được đảm bảo bởi lời gọi này.
6. maxWorkMs chỉ đo phần tính trong vòng đoạn. Cần xem khâu chuẩn bị/sao chép, cập nhật tiến độ, commit DOM cuối, style/layout/rendering, các công việc khác và điều kiện thiết bị/tab; đánh giá trải nghiệm nhập liệu và AT bằng bằng chứng riêng thay vì đổi tên số đo cũ.

</details>

## Checklist trước khi xuất bản

- [ ] Xác định rõ một đơn vị việc và giới hạn đầu vào của đơn vị đó; không có tải không giới hạn.
- [ ] Chụp dữ liệu/cấu hình theo lượt; thay input giữa lượt không làm thay hợp đồng đã nhận.
- [ ] Bộ tổng hợp riêng không sửa nguồn dữ liệu và không công bố tổng còn thiếu như hoàn tất.
- [ ] Mỗi đoạn có trần số lượng cùng ngân sách mềm; tài liệu nêu rõ không ngắt được một đơn vị đang chạy.
- [ ] Chỗ nhường là nhánh được khai báo, không coi await Promise đã xong là timer hay worker.
- [ ] Kiểm tra đúng scheduler.yield; nhánh dự phòng không tự nhận ưu tiên tương đương.
- [ ] Thu hồi current trước khi dọn chỗ chờ; kiểm tra lại quyền sau mỗi await và trong catch.
- [ ] Dọn timer đồng thời settle Promise đang chờ; không để lượt Hủy treo vô thời hạn do adapter.
- [ ] Kiểm tra hoàn tất, lỗi dữ liệu, lỗi yield, Hủy, Làm lại và A cũ tiếp tục sau B bằng test hữu hạn.
- [ ] Giữ phản hồi tiến độ khác với kết quả cuối; live region không phát thông báo cho từng đoạn.
- [ ] Ghi đúng phạm vi maxWorkMs và kiểm tra riêng chi phí chuẩn bị, ghi DOM cùng tương tác thực tế.
- [ ] Báo rõ test nào là thuần/mock, test nào native/browser/bàn phím/AT chưa chạy; không suy ra paint hoặc SLA từ fixture.

## 10. Điều cần mang theo

Chia nhỏ công việc có hai phần: **đặt ranh giới đủ nhỏ** và **lập lịch phần tiếp theo qua đúng loại chỗ chờ**. Sau đó vẫn phải xử lý sự thật rằng ứng dụng có thể đổi trạng thái ở giữa.

Trong lab, giới hạn bản ghi và ngân sách mềm kiểm soát kích thước đoạn; danh tính lượt kiểm soát quyền viết; bộ tổng hợp riêng kiểm soát thời điểm công bố. Nhờ tách ba trách nhiệm, có thể thử tính đúng bằng các chỗ chờ có kiểm soát mà không giả vờ rằng mock đã chứng minh paint, độ trễ nhập liệu hoặc hành vi công nghệ hỗ trợ.

## Tài liệu tham khảo

- [WHATWG HTML — Event loops](https://html.spec.whatwg.org/multipage/webappapis.html#event-loops): định nghĩa task, microtask và mô hình xử lý/cập nhật rendering.
- [WHATWG HTML — Timers và microtask queuing](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html): tra ranh giới của queueMicrotask, delay tối thiểu và giới hạn lời hứa của timer.
- [WICG — Prioritized Task Scheduling](https://wicg.github.io/scheduling-apis/): Draft Community Group Report về Scheduler và continuation; không coi là W3C Recommendation.
- [MDN BCD — Scheduler](https://github.com/mdn/browser-compat-data/blob/main/api/Scheduler.json): nguồn dữ liệu tương thích cho đúng phương thức, cần kiểm tra lại khi đổi dải trình duyệt.
- [Long Tasks API](https://wicg.github.io/longtasks/): tra phạm vi và ngưỡng báo cáo task dài, không dùng làm ngân sách UI mặc định.
- [W3C — High Resolution Time](https://www.w3.org/TR/hr-time-3/): tra time origin, performance.now và giới hạn độ phân giải.
- [Cooperative Scheduling of Background Tasks](https://w3c.github.io/requestidlecallback/): đối chiếu khi nhu cầu thực sự là công việc nền có thể đợi.
