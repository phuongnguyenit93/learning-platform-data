# Dùng setTimeout và setInterval với cơ chế hủy rõ ràng

> **Trọng tâm bài học:** Thiết kế timer có chủ sở hữu để Dừng, Đặt lại và Bắt đầu lại không nhận nhầm kết quả từ phiên cũ. **Nguyên tắc cốt lõi:** xóa lịch, kết thúc phần chờ và thu hồi quyền cập nhật là ba trách nhiệm khác nhau, phải phối hợp thay vì trông chờ một lời gọi clear giải quyết tất cả.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giữ đúng handle của timer theo chủ sở hữu và đối chiếu với đường cleanup tương ứng.
- Phân biệt xóa lịch, kết thúc Promise đang chờ và thu hồi quyền nhận kết quả.
- Chọn interval có chính sách bỏ nhịp hoặc timeout nối tiếp theo kết quả.
- Ngăn continuation và finally cũ sửa phiên mới sau Dừng, Đặt lại hoặc Bắt đầu lại.
- Thiết kế phép thử hủy có kiểm soát và báo riêng phần chưa kiểm tra bằng timer trình duyệt thật.

Một bản xem trước kết quả học tập cần cập nhật vài lần, cho phép dừng giữa chừng và bắt đầu lại. Viết một lời gọi timer rất ngắn; bảo đảm phiên đã dừng không còn sửa màn hình mới là phần khó. Bài này xây dựng cơ chế đó trong một trang JavaScript trình duyệt, không gọi dịch vụ mạng, không lưu dữ liệu bền vững và không tạo tác vụ chạy vô hạn.

## 1. Bối cảnh và phạm vi

Bạn cần đọc được hàm, closure, Promise, async/await và sự kiện DOM. Không cần thư viện. Các số trong ví dụ là dữ liệu thực hành, không phải cấu hình tối ưu cho sản phẩm.

Phạm vi là timer của Window trong trang web. Ví dụ không dùng đối tượng Timeout của Node.js, lịch nền bền vững hay đồng hồ đếm ngược mang tính cam kết thời gian.

## 2. Chọn lịch trước khi chọn API

Với yêu cầu “cập nhật sau một khoảng”, hãy hỏi tiếp: cập nhật một lần, lặp theo nhịp hay chờ việc trước xong mới đặt lịch mới?

| Ý định của ứng dụng | Công cụ phù hợp để bắt đầu | Hợp đồng cần viết thêm |
| --- | --- | --- |
| Hiện một phản hồi chậm một lần | setTimeout | Ai thay thế hoặc hủy phản hồi cũ? |
| Kiểm tra trạng thái cục bộ định kỳ, callback ngắn | setInterval | Nếu đang bận thì bỏ nhịp hay ghi nhận yêu cầu? |
| Mỗi lượt có chờ bất đồng bộ, không muốn hai lượt đang dở | setTimeout sau khi lượt trước kết thúc | Khoảng nghỉ được tính sau hoàn tất, không phải nhịp cố định |
| Cập nhật hình ảnh theo khung hình | Cân nhắc requestAnimationFrame | Không lấy interval làm đồng hồ khung hình |
| Nhắc vào ngày mai dù trang đã đóng | Không giải quyết bằng timer trang | Cần một cơ chế có vòng đời khác |

Một lựa chọn quan trọng của lab: interval sẽ **bỏ nhịp khi bận**, không xếp hàng vô hạn. Timeout nối tiếp sẽ đặt lượt mới sau khi lượt hiện tại đã hoàn tất. Cả hai cùng giới hạn bốn kết quả được nhận, nhờ vậy người học so sánh được chính sách mà không tạo công việc không giới hạn.

## 3. Timeout một lần: handle thuộc về ai?

setTimeout trả về ID sau khi đặt lịch; nó không làm các câu lệnh tiếp theo chờ tại chỗ. Dùng hàm làm callback và truyền delay dạng số, thay vì truyền chuỗi mã hay một chuỗi có đơn vị. [MDN: setTimeout](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout)

Ví dụ tự chứa này chỉ giữ tối đa một timeout. Mỗi lần hẹn mới thay thế lần trước:

```js
function createOneShot(write) {
  let timeoutId = null;

  function cancel() {
    if (timeoutId !== null) {
      clearTimeout(timeoutId);
      timeoutId = null;
    }
  }

  return {
    schedule(message) {
      cancel();
      timeoutId = setTimeout(() => {
        timeoutId = null;
        write(message);
      }, 600);
    },
    cancel
  };
}

const reminder = createOneShot((message) => console.log(message));
reminder.schedule("Bản xem trước thứ nhất");
reminder.schedule("Chỉ bản này còn lịch");
reminder.cancel();
```

Trong hợp đồng của ví dụ:

1. Factory sở hữu handle, bên dùng không sửa trực tiếp.
2. Hẹn lần hai hủy lần một trước khi nhận lịch mới.
3. Callback xóa handle đang lưu khi đã bắt đầu xử lý.
4. Hủy lần nữa không làm phát sinh công việc.

ID là dấu nhận diện một timer trong global liên quan, không phải số mili giây và không phải Promise. Dùng null làm trạng thái “không giữ handle” giúp đọc điều kiện rõ ràng. Trong trình duyệt, hai API timer dùng chung nhóm ID, nhưng nên ghép setTimeout/clearTimeout và setInterval/clearInterval theo cặp để dễ bảo trì. clearTimeout với ID không hợp lệ không báo lỗi; điều đó không chứng minh ứng dụng đã dọn đúng tài nguyên. [MDN: clearTimeout](https://developer.mozilla.org/en-US/docs/Web/API/Window/clearTimeout)

Ví dụ này đủ cho một callback đồng bộ nhỏ. Nếu write bắt đầu một việc bất đồng bộ, hủy timeout không tự thu hồi quyền của kết quả việc đó. Phần tiếp theo giải quyết khoảng trống này.

## 4. Ba tầng của “hủy” không được gộp làm một

### 4.1. Bỏ lịch chưa chạy

Theo thuật toán timer, tác vụ kiểm tra ID/giá trị nội bộ trước khi gọi handler. Xóa timer làm lượt không còn hợp lệ bị bỏ qua khi kiểm tra đó diễn ra. API không phải cách ngắt một handler đã bắt đầu chạy. Quy tắc này khác với lời khẳng định sai rằng “đã vào hàng đợi thì chắc chắn không thể hủy”. [WHATWG HTML: timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers)

### 4.2. Kết thúc phần việc đang chờ

Giả sử callback đã tạo một Promise mô phỏng công việc. Chỉ gọi clearInterval sẽ dừng những lần gọi sau, nhưng không giải quyết Promise đó.

Trong lab, mỗi khoảng chờ có hai đường kết thúc do ứng dụng định nghĩa:

- Timer hết chờ: Promise nhận true.
- Phiên bị dừng: timer bị xóa và Promise nhận false.

Đây là hợp đồng riêng của helper trong bài, không phải giá trị trả về của clearTimeout. Chính sách false là “đã hủy phần chờ”, không phải kết quả nghiệp vụ thành công.

### 4.3. Thu hồi quyền ghi kết quả

Có thể phần chờ đã resolve true, rồi phiên bị dừng trước khi đoạn sau await được thực hiện trong một phép kiểm thử có kiểm soát. Hủy handle lúc ấy không rút lại giá trị Promise. Do đó, sau await vẫn phải kiểm tra phiên còn hiện hành.

Một token không tự dừng CPU, I/O hay timer. Nó là điều kiện để quyết định **kết quả này còn quyền được nhận hay không**. Lab kết hợp cả ba tầng thay vì coi một tầng thay thế được tất cả.

AbortController cũng không tự biết timer do bạn tạo: API tự viết phải chủ động đọc signal và nối hành động hủy của mình. Không có tham số signal chuẩn trong lời gọi Window.setTimeout của ví dụ này. [DOM Standard: aborting activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities)

### Sơ đồ quyền nhận kết quả và đường dừng

Sơ đồ mô tả hợp đồng ứng dụng, không phải giản đồ thời gian của trình duyệt. Nhánh Dừng có thể được yêu cầu giữa các đoạn xử lý đồng bộ; nó không ngắt ngang một đoạn JavaScript đang chạy.

```mermaid
flowchart TD
  A["Bắt đầu với cấu hình đã kiểm tra"] --> B{"Đã có phiên hiện hành?"}
  B -->|"Có"| C["Từ chối mở thêm lịch"]
  B -->|"Không"| D["Tạo danh tính phiên và lịch đầu"]
  D --> E["Callback nhịp được gọi"]
  E --> F{"Phiên còn quyền và còn ngân sách?"}
  F -->|"Không còn quyền"| G["Bỏ callback cũ"]
  F -->|"Hết ngân sách"| N["Thu hồi current và active"]
  F -->|"Còn"| H{"Đang bận?"}
  H -->|"Có"| I["Ghi bỏ nhịp rồi chờ nhịp khác"]
  I --> E
  H -->|"Không"| J["Giữ hàm hủy phần chờ"]
  J --> K["Promise phần chờ kết thúc"]
  K --> L{"Hoàn tất và phiên còn quyền?"}
  L -->|"Không"| G
  L -->|"Có"| M{"Kết quả mô phỏng lỗi?"}
  M -->|"Có"| N
  M -->|"Không"| O["Nhận kết quả vào đúng phiên"]
  O --> T{"Đã đủ bốn kết quả?"}
  T -->|"Có"| N
  T -->|"Chưa: chờ nhịp hoặc hẹn timeout tiếp"| E
  P["Dừng, Đặt lại hoặc rời vòng đời"] --> N
  N --> Q["Xóa interval và timeout kế tiếp"]
  Q --> R["Hủy và settle các phần chờ"]
  R --> S["Hiển thị trạng thái dừng hoặc hoàn tất"]
```


## 5. Interval không tự chờ Promise của callback

Một callback async trả về Promise khi gặp phần chờ. Việc đăng ký interval không biến Promise ấy thành điều kiện cho lượt tiếp theo. Vì vậy, nhiều **lượt công việc đang chờ** có thể cùng tồn tại dù các đoạn JavaScript đồng bộ trên cùng luồng không chạy song song. Khi cần hoàn tất lượt cũ rồi mới nghỉ và làm lượt mới, dùng timeout nối tiếp là lựa chọn rõ hơn. [MDN: setInterval, execution duration](https://developer.mozilla.org/en-US/docs/Web/API/Window/setInterval#ensure_that_execution_duration_is_shorter_than_interval_frequency)

Xét một lịch **giả định để phân tích**, không phải kết quả đo:

| Mốc minh họa | Interval với cờ bận | Timeout sau hoàn tất |
| --- | --- | --- |
| Lượt đầu bắt đầu | Chuyển sang bận | Chuyển sang bận |
| Có nhịp định kỳ khi lượt đầu còn chờ | Tăng bộ đếm bỏ nhịp; không mở lượt thứ hai | Chưa đặt timeout tiếp theo |
| Lượt đầu hoàn tất | Nhận kết quả, về chờ nhịp | Nhận kết quả, mới đặt timeout nghỉ |
| Người dùng dừng trong khoảng chờ | Xóa interval và phần chờ do phiên sở hữu | Xóa timeout kế tiếp hoặc phần chờ do phiên sở hữu |
| Continuation cũ xuất hiện | Kiểm tra phiên rồi bỏ qua | Kiểm tra phiên rồi bỏ qua |

Nếu nghiệp vụ cần giữ yêu cầu cuối cùng thay vì bỏ nhịp, đó là một chính sách khác: thêm một cờ yêu cầu đang chờ với giới hạn rõ ràng. Đừng âm thầm biến mỗi nhịp bị lỡ thành một công việc bù.

## 6. Hợp đồng của lab ngoại tuyến

Trang tạo bốn bản xem trước đánh số 1–4. Mỗi kết quả là một dòng chữ cục bộ. Người học chọn:

- Lịch interval có bỏ nhịp khi bận, hoặc timeout nối tiếp.
- Độ trễ công việc mô phỏng 100 hoặc 900 ms.
- Không lỗi, hoặc báo lỗi mô phỏng ở kết quả thứ hai.

Khoảng lịch là 300 ms. Đây là giá trị yêu cầu của lab, không phải cam kết đo được. Bấm Bắt đầu chụp cấu hình hiện tại; thay lựa chọn giữa phiên chỉ áp dụng cho phiên sau.

Các điều kiện nghiệm thu của ứng dụng:

| Tình huống | Kết quả cần có |
| --- | --- |
| Bắt đầu khi chưa chạy | Tạo đúng một phiên; đặt lịch đầu |
| Bắt đầu lần nữa khi đang chạy | Không mở phiên thứ hai |
| Nhịp interval đến khi bận | Ghi nhận bỏ nhịp, không nhận thêm công việc |
| Dừng khi đang chờ công việc | Giữ các kết quả đã nhận, hủy phần chờ còn sở hữu |
| Đặt lại rồi bắt đầu ngay | Phiên cũ không được sửa bộ đếm hay kết quả mới |
| Nhận kết quả thứ tư | Tự dừng và giải phóng lịch |
| Lỗi mô phỏng ở lượt thứ hai | Dừng phiên, giữ kết quả thứ nhất, không lên lịch tiếp |
| Trang bị ẩn hoặc nhận pagehide | Dừng phiên; trở lại trang không tự chạy lại |
| Nhịp được gọi quá ngân sách lab | Dừng ở ngưỡng 40 nhịp được quan sát |

Giới hạn nhịp là van an toàn của bài tập. Nó không đảm bảo một thời hạn thực tế: trang có thể bị đình chỉ nên một nhịp chưa có cơ hội chạy.

## 7. Ví dụ hoàn chỉnh: hai chính sách lịch, cùng một đường dừng

**Đầu vào cụ thể:** mỗi phiên chụp `mode`, `periodMs=300`, `workMs` thuộc `100/900` và `failAt` thuộc `0/2`. **Sản phẩm đầu ra:** một trang HTML độc lập với tối đa bốn kết quả được nhận, snapshot kiểm tra được, nhật ký hữu hạn và phản hồi bắt đầu/dừng/lỗi/hoàn tất. Không đòi một số mili giây hay số nhịp bỏ cố định mới coi là đúng.

Lưu toàn bộ khối thành một tệp HTML rồi mở trong trình duyệt hiện đại. Không cần máy chủ, tài khoản hoặc mạng. Phần controller nhận timer và hàm đo thời gian qua tham số để kiểm thử logic; khi chạy trang, chúng được nối với API Window.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Timer có chủ sở hữu</title>
  <style>
    body { font: 1rem/1.6 system-ui; max-width: 54rem;
      margin: 2rem auto; padding: 0 1rem; }
    label { display: block; margin-top: 1rem; }
    select, button { font: inherit; padding: .45rem; }
    button { margin: .8rem .4rem .4rem 0; }
    :focus-visible { outline: 3px solid #174ea6; outline-offset: 3px; }
    .box { border: 1px solid #777; border-radius: .5rem; padding: 1rem; }
    #trace { max-height: 18rem; overflow: auto; }
  </style>
</head>
<body>
  <h1>Timer có chủ sở hữu</h1>
  <p id="guide">Mỗi phiên nhận tối đa 4 kết quả. Các lựa chọn được
    chụp khi bấm Bắt đầu; có thể chỉnh cho phiên sau.</p>
  <label for="mode">Chính sách đặt lịch</label>
  <select id="mode" aria-describedby="guide">
    <option value="serial">Timeout sau khi lượt trước xong</option>
    <option value="interval">Interval, bỏ nhịp khi đang bận</option>
  </select>
  <label for="work">Khoảng chờ công việc mô phỏng</label>
  <select id="work">
    <option value="100">100 ms</option>
    <option value="900">900 ms</option>
  </select>
  <label for="failure">Lỗi mô phỏng</label>
  <select id="failure">
    <option value="0">Không có</option>
    <option value="2">Ở kết quả thứ hai</option>
  </select>
  <div>
    <button type="button" id="start">Bắt đầu</button>
    <button type="button" id="stop">Dừng</button>
    <button type="button" id="reset">Đặt lại</button>
  </div>
  <p id="status" role="status" aria-atomic="true">Sẵn sàng.</p>
  <section class="box" aria-labelledby="result-heading">
    <h2 id="result-heading">Kết quả hiện tại</h2>
    <p id="phase">Sẵn sàng</p>
    <p id="counts">Đã nhận 0/4; nhịp 0; bỏ 0.</p>
    <p id="result">Chưa có bản xem trước.</p>
  </section>
  <details>
    <summary>Nhật ký chẩn đoán, không phải đồng hồ chính xác</summary>
    <ol id="trace"></ol>
  </details>

  <script>
    function createTimerRunner({ timers, now, view }) {
      const LIMIT = 4;
      const MAX_TICKS = 40;
      let serialNumber = 0;
      let current = null;

      const initialDisplay = () => ({
        done: 0, ticks: 0, skipped: 0,
        phase: "Sẵn sàng",
        result: "Chưa có bản xem trước."
      });
      let display = initialDisplay();

      function owns(session) {
        return current === session && session.active;
      }

      function paint() {
        view.paint({ ...display, running: current !== null });
      }

      function validate(config) {
        if (!["serial", "interval"].includes(config.mode)) {
          throw new TypeError("Chính sách không hợp lệ.");
        }
        if (!Number.isInteger(config.periodMs) ||
            config.periodMs < 100 || config.periodMs > 2000) {
          throw new RangeError("Khoảng lịch phải từ 100 đến 2000 ms.");
        }
        if (![100, 900].includes(config.workMs) ||
            ![0, 2].includes(config.failAt)) {
          throw new RangeError("Cấu hình mô phỏng không hợp lệ.");
        }
        return {
          mode: config.mode, periodMs: config.periodMs,
          workMs: config.workMs, failAt: config.failAt
        };
      }

      function finish(message, phase = "Đã dừng") {
        const session = current;
        if (session === null) return false;

        // Thu hồi quyền trước khi giải quyết bất kỳ Promise đang chờ.
        current = null;
        session.active = false;
        if (session.intervalId !== null) {
          timers.clearInterval(session.intervalId);
          session.intervalId = null;
        }
        if (session.nextId !== null) {
          timers.clearTimeout(session.nextId);
          session.nextId = null;
        }
        for (const cancel of [...session.waits]) cancel();
        display.phase = phase;
        paint();
        if (message !== null) view.announce(message);
        return true;
      }

      function waitFor(session, milliseconds) {
        return new Promise((resolve) => {
          if (!owns(session)) {
            resolve(false);
            return;
          }
          let settled = false;
          let id = null;
          const settle = (ok) => {
            if (settled) return;
            settled = true;
            timers.clearTimeout(id);
            session.waits.delete(cancel);
            resolve(ok);
          };
          const cancel = () => settle(false);
          id = timers.setTimeout(() => settle(true), milliseconds);
          session.waits.add(cancel);
        });
      }

      function scheduleNext(session) {
        if (!owns(session)) return;
        session.nextId = timers.setTimeout(() => {
          session.nextId = null;
          tick(session);
        }, session.config.periodMs);
      }

      async function runWork(session) {
        if (!owns(session) || session.busy) return;
        session.busy = true;
        display.phase = "Đang chờ công việc mô phỏng";
        paint();
        const startedAt = now();
        view.log("Phiên " + session.number + ": bắt đầu lượt " +
          (session.done + 1) + ".");

        try {
          const completed = await waitFor(session, session.config.workMs);
          if (!completed || !owns(session)) return;

          const next = session.done + 1;
          if (next === session.config.failAt) {
            throw new Error("Lỗi do lựa chọn mô phỏng của lab.");
          }
          session.done = next;
          display.done = next;
          display.result = "Phiên " + session.number +
            ": bản xem trước " + next + " đã được nhận.";
          view.log("Nhận lượt " + next + "; chờ quan sát " +
            Math.round(now() - startedAt) + " ms.");
        } catch (error) {
          if (owns(session)) {
            view.log(error instanceof Error ? error.message : "Lỗi mô phỏng.");
            finish("Phiên đã dừng vì lỗi mô phỏng; có thể bắt đầu lại.", "Lỗi");
          }
          return;
        } finally {
          // Chỉ sửa object của phiên này, không sửa phiên mới.
          session.busy = false;
        }

        if (!owns(session)) return;
        if (session.done === LIMIT) {
          finish("Đã nhận đủ 4 bản xem trước.", "Hoàn tất");
          return;
        }
        display.phase = "Chờ lượt tiếp";
        paint();
        if (session.config.mode === "serial") scheduleNext(session);
      }

      function tick(session) {
        if (!owns(session)) return;
        session.ticks += 1;
        display.ticks = session.ticks;
        if (session.ticks >= MAX_TICKS) {
          finish("Đã hết ngân sách nhịp của lab.", "Dừng theo giới hạn");
          return;
        }
        if (session.busy) {
          session.skipped += 1;
          display.skipped = session.skipped;
          paint();
          view.log("Bỏ nhịp vì phiên vẫn đang bận.");
          return;
        }
        void runWork(session);
      }

      function start(config) {
        const checked = validate(config);
        if (current !== null) {
          view.announce("Đang có một phiên; hãy Dừng hoặc Đặt lại trước.");
          return false;
        }
        const session = {
          number: ++serialNumber, config: checked, active: true,
          busy: false, done: 0, ticks: 0, skipped: 0,
          intervalId: null, nextId: null, waits: new Set()
        };
        current = session;
        display = initialDisplay();
        display.phase = "Đã đặt lịch đầu";
        view.clearLog();
        paint();
        view.announce("Đã bắt đầu phiên mới, tối đa 4 kết quả.");
        if (checked.mode === "interval") {
          session.intervalId = timers.setInterval(
            () => tick(session), checked.periodMs
          );
        } else {
          scheduleNext(session);
        }
        return true;
      }

      function stop(message = "Đã dừng; giữ các kết quả đã nhận.") {
        return finish(message);
      }

      function reset() {
        finish(null);
        display = initialDisplay();
        view.clearLog();
        paint();
        view.announce("Đã đặt lại; chưa có phiên đang chạy.");
      }

      paint();
      return {
        start, stop, reset,
        snapshot: () => ({ ...display, running: current !== null })
      };
    }

    const byId = (id) => document.getElementById(id);
    const mode = byId("mode");
    const work = byId("work");
    const failure = byId("failure");
    const trace = byId("trace");

    const runner = createTimerRunner({
      timers: {
        setTimeout: (fn, ms) => window.setTimeout(fn, ms),
        clearTimeout: (id) => window.clearTimeout(id),
        setInterval: (fn, ms) => window.setInterval(fn, ms),
        clearInterval: (id) => window.clearInterval(id)
      },
      now: () => performance.now(),
      view: {
        paint(state) {
          byId("phase").textContent = state.phase;
          byId("counts").textContent = "Đã nhận " + state.done +
            "/4; nhịp " + state.ticks + "; bỏ " + state.skipped + ".";
          byId("result").textContent = state.result;
        },
        announce(message) {
          byId("status").textContent = message;
        },
        clearLog() {
          trace.replaceChildren();
        },
        log(message) {
          const row = document.createElement("li");
          row.textContent = message;
          trace.append(row);
          while (trace.children.length > 40) {
            trace.firstElementChild.remove();
          }
        }
      }
    });

    byId("start").addEventListener("click", () => {
      try {
        runner.start({
          mode: mode.value, periodMs: 300,
          workMs: Number(work.value), failAt: Number(failure.value)
        });
      } catch (error) {
        byId("status").textContent = error instanceof Error
          ? error.message : "Không đọc được cấu hình.";
      }
    });
    byId("stop").addEventListener("click", () => runner.stop());
    byId("reset").addEventListener("click", () => runner.reset());

    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        runner.stop("Đã dừng khi trang bị ẩn; không tự chạy lại.");
      }
    });
    window.addEventListener("pagehide", () => {
      runner.stop("Đã dừng khi rời trang; không tự chạy lại.");
    });
  </script>
</body>
</html>
```

Hợp đồng bổ sung cho controller: các hàm timer được tiêm vào phải đặt callback bất đồng bộ, như API Window; các hàm view là renderer đồng bộ không ném lỗi và không gọi ngược vào controller. Mock vi phạm hợp đồng đó không được dùng để kết luận controller tương đương với trình duyệt.

### 7.1. Vì sao chọn các ranh giới này?

1. **Một object cho một phiên:** `current === session` giữ danh tính, không chỉ một cờ running dùng chung. Khi reset tạo phiên khác, callback cũ không thể nhận quyền bằng cách thấy cờ chạy lại thành true.
2. **Phần chờ sở hữu cả timer lẫn hàm settle:** `waits` chứa hàm hủy hợp tác, nên Dừng không để async function treo chỉ vì timeout đã bị clear. Chốt `settled` ngăn hai đường hủy/hết chờ giải quyết helper hai lần.
3. **Chính sách lịch tách khỏi cách nhận kết quả:** interval chỉ mở công việc khi không bận; serial chỉ hẹn tiếp sau hoàn tất. Cả hai dùng cùng `owns` và `finish` nên không phải nhân đôi logic dừng.
4. **Renderer không giành quyền điều khiển:** view đồng bộ, không ném lỗi, không tái nhập là tiền điều kiện đã công bố. Nếu tích hợp view có thể gọi ngược, cần thiết kế lại hợp đồng, không kết luận lab hiện tại đã xử lý trường hợp đó.

**Nhánh biên cần đối chiếu:** resolve phần chờ rồi Dừng trước continuation phải giữ `done=0`; lỗi ở lượt hai giữ kết quả thứ nhất; nhịp số 40 dừng trước khi mở công việc mới; trang được hiện lại không tự start. Đây là kết quả theo mã/fixture hoặc tiêu chí cần thử, không phải báo cáo đo trình duyệt đã chạy.


## 8. Đọc lab theo quyền sở hữu

### 8.1. Một phiên giữ ba nhóm tài nguyên khác nhau

- intervalId: nhịp định kỳ của chế độ interval.
- nextId: lần gọi tiếp theo của chế độ timeout nối tiếp.
- waits: tập hàm kết thúc các khoảng chờ công việc.

Tập waits giữ **hàm hủy**, không chỉ ID. Mỗi hàm vừa xóa timer vừa settle Promise. Nếu chỉ gom các ID rồi clear mà quên resolve, các hàm async đang chờ có thể không có đường tiếp tục để kết thúc hợp tác.

Một khoảng chờ tự xóa hàm cancel khỏi tập khi settle. Do đó, stop không phải duyệt lại mọi lần chờ từng xuất hiện từ đầu phiên. Việc chụp [...session.waits] khi hủy làm vòng duyệt độc lập với thao tác xóa phần tử bên trong.

### 8.2. Thu hồi quyền trước, dọn tài nguyên sau

finish đặt current về null và active về false trước khi gọi cancel. Bất kỳ continuation nào được giải quyết sau đó đều thất bại ở owns.

Có hai lớp bảo vệ:

1. Callback tick cũ phải qua owns trước khi tăng số nhịp.
2. Công việc đang chờ phải qua owns sau await, trước khi nhận kết quả.

Không kiểm tra một lần duy nhất khi bắt đầu rồi tin rằng phiên vẫn còn quyền sau thời gian chờ.

### 8.3. finally không được phá phiên mới

finally chỉ đặt busy của object session cũ về false. Nó không đặt current, không gọi paint và không lên lịch. Nếu phiên cũ kết thúc trong lúc phiên mới đang chờ, bước này không được mở khóa hoặc đổi trạng thái phiên mới.

Các thao tác viết vào display, thông báo và đặt lịch tiếp đều nằm trên nhánh còn sở hữu. Đây là ranh giới cần giữ khi thêm lưu trữ hay Fetch trong một bài khác.

### 8.4. Mô hình cấu hình có giá trị tại thời điểm bắt đầu

validate trả về object mới gồm bốn primitive đã kiểm tra. Controller không giữ object cấu hình của bên gọi. Đổi select khi phiên đang chạy không làm phiên đổi chính sách giữa chừng.

Thử sửa cấu hình trên UI rồi bấm Bắt đầu lần nữa: lời gọi trả false, không tạo timer mới. Muốn dùng cấu hình mới, Dừng rồi Bắt đầu. Đặt lại xóa cả kết quả và nhật ký, nhưng không tái sử dụng danh tính phiên cũ.

### 8.5. Dừng không phải hoàn tác

Dừng giữ các kết quả đã được nhận. Đặt lại mới xóa phần hiển thị. Không có thao tác bên ngoài cần hoàn tác trong lab, nhưng sự phân biệt này rất quan trọng trong ứng dụng thật: clearTimeout không thu hồi một bản ghi đã gửi hay đảo ngược một tác dụng phụ đã hoàn tất.

## 9. Thời gian yêu cầu, thời gian quan sát và thời gian nghiệp vụ

Đừng kiểm tra bằng câu “đúng 300 ms thì phải có kết quả”. Timer có thể chạy muộn vì các công việc khác, trạng thái trang và chính sách trình duyệt. Delay bằng 0 cũng không có nghĩa gọi đồng bộ ngay tại dòng đặt lịch. Không dùng timer trang cho một cam kết thời gian dài hoặc suy số nhịp thành số giây chính xác. [MDN: setTimeout, delays](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout#reasons_for_longer_delays_than_specified)

Nhật ký dùng performance.now để quan sát khoảng chờ trong cùng trang. Nguồn thời gian này có tính đơn điệu; không đồng nghĩa số đo luôn có độ phân giải tối đa, cũng không là đồng hồ lịch để lưu một hạn chót cho ngày khác. [MDN: performance.now](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now)

Lab không ghi một bảng kết quả tốc độ mẫu giả làm kết quả chạy thật. Bạn cần tự ghi trình duyệt, phiên bản, trạng thái trang, cấu hình và số đo thực tế. Khi cần kiểm tra logic hủy, hãy điều khiển callback trong mock thay vì cố bấm đúng một mili giây trên giao diện.

Nếu xây một đồng hồ thời lượng ngắn, tính từ mốc thời gian phù hợp rồi render giá trị hiện tại, thay vì mỗi interval trừ cứng một đơn vị. Nếu xây lịch dài có ý nghĩa nghiệp vụ, thiết kế nguồn thời gian, lưu trạng thái và khôi phục riêng; bài này không triển khai bài toán đó.

## 10. Vòng đời trang và giao diện

Lab chủ động dừng khi bị ẩn, nên không phải công cụ đo throttling ở tab nền. Khi quay lại, người dùng tự Bắt đầu nếu muốn. Listener pagehide là lớp dự phòng của trang, không phải cơ chế đảm bảo hoàn tất việc lưu khi tiến trình bị đóng. Sự kiện vòng đời không được bảo đảm xuất hiện trong mọi cách đóng ứng dụng. [MDN: pagehide](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event)

Nếu chuyển controller vào component của ứng dụng một trang:

- Chủ component phải gọi stop trước khi tháo màn hình.
- Tự gỡ các listener thuộc component khi kết thúc vòng đời đó.
- Không chờ pagehide, vì đổi route nội bộ có thể không phát sự kiện này.
- Khi gắn lại, tạo view/controller đúng phạm vi hoặc có quy trình nối lại rõ ràng.
- Không cho một timer toàn cục giữ view cũ chỉ vì component mới có cùng ID.

Các nút trong lab vẫn dùng được bằng bàn phím và không bị đổi nhãn trong lúc chạy. Không tự gọi focus sau mỗi kết quả. Chỉ một vùng status thông báo bắt đầu, dừng, lỗi và hoàn tất; nhật ký nhịp không phải live region để tránh biến các dòng chẩn đoán thành chuỗi thông báo liên tục. Đây là ý đồ thiết kế, chưa phải bằng chứng đã thử với trình đọc màn hình. [WAI: status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

## 11. Kiểm thử: tách logic khỏi lịch thật

### 11.1. Kiểm tra cấu trúc và controller có kiểm soát

Có thể cung cấp một bộ timer giả chỉ lưu callback và cho bài kiểm thử gọi từng callback theo ý muốn. Với kiểu test đó, đối chiếu các bất biến sau:

- Một start thành công chỉ tạo một lịch đầu.
- start khi bận không làm tăng số lịch đang giữ.
- Interval bận không mở thêm phần chờ công việc.
- stop xóa cả lịch lặp, lịch nối tiếp và timeout của phần chờ.
- Resolve công việc rồi stop trước khi xả microtask không tạo kết quả.
- Sau reset/start mới, ép gọi callback cũ không sửa snapshot mới.
- Bốn lần nhận thành công dẫn tới trạng thái Hoàn tất, không còn lịch.
- Lỗi mô phỏng không đặt timeout tiếp.
- Gọi stop hai lần không tạo thông báo hoặc tài nguyên mới ở lần sau.
- Sửa object trả về từ snapshot không thay đổi controller.

Không chạy một vòng lặp vô hạn để “chờ” callback. Với mock, cho phép xả Promise continuation bằng await trong test rồi kiểm tra snapshot. Khi ép callback đã bị clear chạy lại, bạn đang thử phòng thủ của controller trước một fixture cũ, không khẳng định trình duyệt sẽ gọi callback đó.

### 11.2. Kế hoạch kiểm tra trình duyệt thật

Bảng sau là **kịch bản cần chạy**, không phải báo cáo PASS đã quan sát.

| Ca | Cách thử | Điều cần quan sát |
| --- | --- | --- |
| 1 | Timeout nối tiếp, 100 ms, không lỗi | Bốn kết quả, tự Hoàn tất |
| 2 | Timeout nối tiếp, 900 ms | Không có nhịp bỏ vì chỉ đặt lịch sau hoàn tất |
| 3 | Interval, 900 ms | Có thể quan sát nhịp bỏ khi bận; không nhận hai lượt cùng lúc |
| 4 | Dừng trước nhịp đầu | Không có kết quả mới |
| 5 | Dừng khi đang chờ công việc | Kết quả dừng ổn định sau khi đợi thêm |
| 6 | Đặt lại rồi Bắt đầu ngay | Chỉ phiên mới được nhận kết quả |
| 7 | Bấm Bắt đầu nhiều lần | Không nhân số lịch |
| 8 | Lỗi mô phỏng ở lượt hai | Giữ một kết quả, thông báo lỗi, có thể chạy lại |
| 9 | Chuyển tab hoặc thu nhỏ theo hành vi trình duyệt | Trang ẩn thì phiên dừng; trở lại không tự chạy |
| 10 | Điều hướng đi rồi quay lại nếu trang được khôi phục | Không tiếp tục phiên cũ âm thầm |
| 11 | Tab/Shift+Tab và kích hoạt ba nút | Nhãn rõ, viền focus thấy được, không có focus bị giật theo nhịp |
| 12 | Trình đọc màn hình theo môi trường mục tiêu | Thông báo trạng thái có ích, nhật ký không liên tục cắt lời |

Trình duyệt có thể trì hoãn timer, nên không lấy một số nhịp bỏ cố định làm oracle cho ca 3. Đối chiếu điều kiện “không có hai phần việc đồng thời được nhận” và các trạng thái, không so tuyệt đối số mili giây.

Kiểm tra cú pháp, DOM giả và snapshot không chứng minh timer Window thực thi đúng lịch, CSS focus hoạt động, vòng đời trang phát sự kiện hay AT đọc đúng câu. Mỗi lớp bằng chứng cần báo riêng.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Hướng sửa trong thiết kế |
| --- | --- | --- |
| Bấm Bắt đầu hai lần làm bộ đếm tăng bất thường | Không có chủ sở hữu phiên duy nhất | Chặn start khi đang có phiên |
| Dừng xong vẫn nhận một kết quả | Chỉ clear lịch, không kiểm tra sau await | Thu hồi quyền và chặn continuation cũ |
| Async chờ mãi sau Dừng | Xóa timer nhưng không settle Promise của helper | Định nghĩa đường hủy hoàn chỉnh |
| Phiên cũ mở khóa phiên mới | finally sửa cờ toàn cục | Giữ trạng thái bận trên object phiên |
| Interval tạo nhiều công việc đang dở | Không có chính sách khi bận | Bỏ nhịp, gộp yêu cầu hoặc chọn timeout nối tiếp |
| Timeout nối tiếp không dừng được | Ghi handle vào biến cục bộ mất khỏi cleanup | Chủ phiên giữ nextId |
| Chỉnh select làm lượt hiện tại đổi luật | Giữ tham chiếu cấu hình sống | Chụp cấu hình đã kiểm tra khi start |
| Số đếm được hiểu là số giây đã trôi | Coi mỗi nhịp là một đơn vị thời gian | Tách đếm sự kiện với đo thời gian |
| Thông báo quá ồn | Mọi dòng log đều nằm trong live region | Giới hạn thông báo theo chuyển trạng thái |
| Component tháo rồi vẫn bị giữ | Timer/listener ngoài vòng đời component | Cleanup trước khi tháo và gỡ listener thuộc nó |
| Nhiều lần thử làm log phình mãi | Không giới hạn chẩn đoán | Xóa theo phiên và giới hạn số dòng |
| Test mock PASS được gọi là hỗ trợ trình duyệt PASS | Gộp các lớp bằng chứng | Báo rõ phần nào đã chạy, phần nào chưa chạy |

Một mẹo đọc mã: tìm tất cả điểm đặt lịch, sau đó đối chiếu mỗi điểm với một chỗ giữ handle và một đường giải phóng. Tiếp theo tìm mọi đoạn sau await và hỏi nó còn quyền ghi hay không.

## Bài thực hành

Làm trên bản sao độc lập của trang, chỉ dùng dữ liệu giả trong lab.

### Bài 1. Truy vết Dừng trước nhịp đầu

Chọn timeout nối tiếp rồi Bắt đầu và Dừng trước khi tick đầu chạy. Ghi tên tài nguyên đã được tạo, tài nguyên bị xóa, giá trị running và done cuối cùng. Đối chiếu vì sao waits vẫn rỗng ở thời điểm đó.

Đầu ra cần nộp: bảng tài nguyên trước/sau Dừng và snapshot cuối; giải thích dựa trên đường gọi thực tế.

### Bài 2. Continuation đã được giải quyết nhưng mất quyền

Dùng timer giả có quyền gọi callback phần chờ. Cho callback ấy resolve true, gọi stop, rồi mới xả Promise continuation. Dự đoán snapshot cuối cùng và viết assertion cho done, running, phase.

Đầu ra cần nộp: phép thử hữu hạn điều khiển chính xác thứ tự resolve → stop → continuation và mô tả phạm vi bằng chứng.

### Bài 3. Thêm cấu hình “ba kết quả”

Chuyển LIMIT cố định thành cấu hình có miền 1–4, được chụp khi bắt đầu. Sửa cách hiển thị và điều kiện dừng, nhưng không cho thay đổi giới hạn của phiên đang chạy khi select đổi.

Đầu ra cần đối chiếu: giới hạn ba thì có đúng ba kết quả được nhận; giá trị 0, 5, NaN bị từ chối trước khi tạo lịch; một phiên cũ không dùng giới hạn của phiên mới.

### Bài 4. Chính sách dừng khi bận khác nhau

Giữ lại nút Dừng có nghĩa hiện tại. Thêm một hành động riêng “Không lên lịch thêm, chờ lượt hiện tại xong”, để triển khai dừng mềm theo một hợp đồng độc lập. Viết rõ trạng thái đang dừng, điểm ngừng tạo nhịp và điều kiện duy nhất được nhận kết quả cuối.

Không chỉ đổi nhãn Dừng trong code cũ: finish hiện tại giải quyết các waits bằng false và thu hồi quyền ngay, nên không thể đồng thời có nghĩa “vẫn nhận kết quả đang chờ”.

### Bài 5. Bọc controller trong một vùng giao diện có tháo/gắn

Thêm nút tháo vùng lab khỏi DOM và gắn lại đúng instance. Chủ vùng phải stop trước tháo, gỡ listener của vùng theo hợp đồng bạn chọn và không nhân listener khi gắn lại.

Đầu ra cần quan sát: sau mười chu kỳ hữu hạn, mỗi lần kích hoạt chỉ bắt đầu một phiên; kết quả phiên trước khi tháo không ghi vào vùng mới. Báo riêng kiểm thử controller giả, hành vi DOM thật và bàn phím/AT nếu đã chạy.


<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Đáp án 1. Dừng trước nhịp đầu

Ngay sau start ở chế độ serial, `nextId` giữ timeout đầu, `intervalId=null`, `waits.size=0` và `done=0`. Dừng thu hồi `current`/`active` trước, xóa `nextId` rồi gán null; chưa có lần gọi `runWork` nên không có timeout mô phỏng cần hủy. Kết thúc: `running=false`, `done=0`, `ticks=0`, `phase="Đã dừng"`. Gọi Dừng lần hai trả false và không tạo tài nguyên. Giữ `done=0` không chứng minh cleanup đúng: còn phải kiểm tra bộ timer không giữ lịch nào.

### Đáp án 2. Resolve rồi mất quyền

Trích nguyên hàm `createTimerRunner` vào cùng scope với phép thử dưới đây, không kèm đoạn nối DOM của trang. Bộ timer chỉ lưu callback và cho test chọn thứ tự; nó không mô phỏng thuật toán timer Window. Tất cả vòng lặp đều hữu hạn.

```js
async function checkResolvedThenStopped(createRunner) {
  let nextId = 0;
  const pending = new Map();
  const timers = {
    setTimeout(fn) {
      const id = ++nextId;
      pending.set(id, fn);
      return id;
    },
    clearTimeout(id) { pending.delete(id); },
    setInterval() { throw new Error("Ca này chỉ dùng serial."); },
    clearInterval() {}
  };
  function fireFirst() {
    const first = pending.entries().next();
    if (first.done) throw new Error("Thiếu callback dự kiến.");
    const [id, fn] = first.value;
    pending.delete(id);
    fn();
  }
  const runner = createRunner({
    timers,
    now: () => 0,
    view: {
      paint() {}, announce() {}, clearLog() {}, log() {}
    }
  });
  runner.start({
    mode: "serial", periodMs: 300, workMs: 100, failAt: 0
  });
  fireFirst(); // tick: tạo phần chờ công việc
  fireFirst(); // resolve(true), chưa cho continuation của runWork chạy
  runner.stop();
  await Promise.resolve();
  const state = runner.snapshot();
  if (state.done !== 0 || state.running ||
      state.phase !== "Đã dừng" || pending.size !== 0) {
    throw new Error("Continuation cũ đã phá trạng thái dừng.");
  }
  return state;
}
```

`completed` là true nhưng `owns(session)` là false, nên phần sau await thoát trước khi tăng done. Việc xả Promise trong runtime test chỉ xác nhận logic controller theo thứ tự đã ép, không xác nhận một chuỗi bấm người dùng sẽ tạo cùng thứ tự trong trình duyệt.

### Đáp án 3. Giới hạn chụp theo phiên

Một bản sửa đầy đủ phải thay **mọi** chỗ dùng số 4 làm giới hạn hiển thị/nghiệp vụ, không thay `MAX_TICKS=40`. Thực hiện các thay đổi sau trong bản sao độc lập:

1. Bỏ `const LIMIT = 4`. Thêm `limit: 4` vào object của `initialDisplay`, sửa chữ ban đầu ở HTML thành `0/4` như cũ.
2. Trong `validate`, trước return, từ chối khi `!Number.isInteger(config.limit)` hoặc ngoài `1..4`; thêm `limit: config.limit` vào object mới trả về. Không ép kiểu chuỗi âm thầm trong validate.
3. Sau `display = initialDisplay()` trong start, gán `display.limit = checked.limit`. Điều kiện hoàn tất dùng `session.done === session.config.limit`. Hai thông báo start/hoàn tất ghép `checked.limit` hoặc `session.config.limit` thay cho số 4.
4. Thêm select có nhãn `limit` với bốn option `1,2,3,4`; handler start truyền `limit: Number(limitSelect.value)`. Hàm paint ghép `"/" + state.limit` thay cho `"/4"`. Đặt lại đưa mẫu số về mặc định 4; phiên sau chụp lựa chọn select mới.
5. Không đọc select ở tick hoặc sau await. Giới hạn nhận từ object `checked` đã sao chép, nên UI không thay luật của phiên đang chạy.

Lõi kiểm tra đầu vào thêm vào validate là:

```js
if (!Number.isInteger(config.limit) ||
    config.limit < 1 || config.limit > 4) {
  throw new RangeError("Giới hạn phải là số nguyên từ 1 đến 4.");
}
```

Với limit=3: sau ba lần nhận, `done=3`, `limit=3`, `running=false` và không còn lịch. Kiểm tra 0, 5, NaN trước start trên controller mới: mỗi lần ném RangeError, pending timer vẫn rỗng. Thử đổi select sang 1 sau khi phiên ba đã bắt đầu: phiên hiện hành vẫn nhận tối đa ba. Lý do không chỉ sửa điều kiện dừng là mẫu số và thông báo sai sẽ làm người dùng thấy “chưa đủ 4” dù tác vụ đã hoàn tất đúng ba.

### Đáp án 4. Dừng mềm là trạng thái riêng

Giữ nguyên stop cũ. Thêm `draining: false` vào session trong start và công bố `drain` trên object API trả về. Hàm sau dùng những helper sẵn có trong closure `createTimerRunner`:

```js
function drain() {
  const session = current;
  if (session === null || session.draining) return false;
  session.draining = true;
  if (session.intervalId !== null) {
    timers.clearInterval(session.intervalId);
    session.intervalId = null;
  }
  if (session.nextId !== null) {
    timers.clearTimeout(session.nextId);
    session.nextId = null;
  }
  if (!session.busy) {
    return finish("Đã dừng mềm; không có lượt đang chờ.", "Đã dừng mềm");
  }
  display.phase = "Đang dừng mềm";
  paint();
  view.announce("Không mở lượt mới; đang chờ lượt hiện tại.");
  return true;
}
```

Để hàm đó có đủ hiệu lực, thêm chốt `if (session.draining) return;` ngay sau kiểm tra owns trong `scheduleNext` và ngay sau kiểm tra owns trong `tick`. Nó chặn cả callback cũ bị ép gọi trong fixture, dù lịch đã clear. Không thêm draining vào `owns`, vì lượt đang chờ vẫn được phép nhận một kết quả cuối.

Trong `runWork`, sau finally và `if (!owns(session)) return`, chèn đoạn sau **trước** kiểm tra LIMIT của bản gốc:

```js
if (session.draining) {
  finish("Đã nhận lượt cuối và dừng mềm.", "Đã dừng mềm");
  return;
}
```

Bổ sung một nút riêng `type="button"` có nhãn “Dừng mềm”, nối click tới `runner.drain()`; không thay handler Dừng. Với ca bận, draining vẫn giữ running=true, giữ đúng một phần chờ, không còn lịch nhịp; khi phần chờ xong hợp lệ nhận thêm đúng một kết quả rồi finish. Nếu phần chờ lỗi, nhánh catch cũ báo Lỗi và cleanup. Nếu Dừng/Đặt lại/trang ẩn đến trước, stop cũ thu hồi quyền ngay, nên không nhận kết quả cuối. Ca không bận dừng ngay, không tạo phần chờ mới. Đây là khác biệt trạng thái, không chỉ khác câu thông báo.

### Đáp án 5. Chủ vùng quản lý một phiên gắn

Dùng bản sao lab nguyên gốc. Giữ nguyên `createTimerRunner` và HTML, nhưng thay **toàn bộ phần nối DOM từ `const byId` tới hết script** bằng đoạn sau. Đoạn này tạo hai nút điều khiển bên ngoài vùng có thể tháo; không thêm ID trùng. Mỗi lần gắn dùng controller mới, còn các node giao diện được giữ nguyên instance. Cleanup thu hồi quyền trước khi tháo và gỡ cả listener document/window thuộc phiên gắn.

```js
const scriptNode = document.currentScript;
const panel = document.createElement("div");
for (const child of [...document.body.children]) {
  if (child !== scriptNode) panel.append(child);
}
const anchor = document.createComment("Vị trí vùng timer");
document.body.insertBefore(anchor, scriptNode);
document.body.insertBefore(panel, scriptNode);

const controls = document.createElement("p");
const detachButton = document.createElement("button");
const attachButton = document.createElement("button");
detachButton.type = attachButton.type = "button";
detachButton.textContent = "Tháo vùng timer";
attachButton.textContent = "Gắn lại vùng timer";
controls.append(detachButton, attachButton);
document.body.insertBefore(controls, anchor);

function mountTimerPanel(root) {
  const listeners = new AbortController();
  const options = { signal: listeners.signal };
  const find = (id) => root.querySelector("#" + id);
  const trace = find("trace");
  const runner = createTimerRunner({
    timers: {
      setTimeout: (fn, ms) => window.setTimeout(fn, ms),
      clearTimeout: (id) => window.clearTimeout(id),
      setInterval: (fn, ms) => window.setInterval(fn, ms),
      clearInterval: (id) => window.clearInterval(id)
    },
    now: () => performance.now(),
    view: {
      paint(state) {
        find("phase").textContent = state.phase;
        find("counts").textContent = "Đã nhận " + state.done +
          "/4; nhịp " + state.ticks + "; bỏ " + state.skipped + ".";
        find("result").textContent = state.result;
      },
      announce(message) { find("status").textContent = message; },
      clearLog() { trace.replaceChildren(); },
      log(message) {
        const row = document.createElement("li");
        row.textContent = message;
        trace.append(row);
        while (trace.children.length > 40) {
          trace.firstElementChild.remove();
        }
      }
    }
  });
  runner.reset();
  find("start").addEventListener("click", () => {
    try {
      runner.start({
        mode: find("mode").value, periodMs: 300,
        workMs: Number(find("work").value),
        failAt: Number(find("failure").value)
      });
    } catch (error) {
      find("status").textContent = error instanceof Error
        ? error.message : "Cấu hình không hợp lệ.";
    }
  }, options);
  find("stop").addEventListener("click", () => runner.stop(), options);
  find("reset").addEventListener("click", () => runner.reset(), options);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) runner.stop("Đã dừng khi trang bị ẩn.");
  }, options);
  window.addEventListener("pagehide", () => runner.stop(), options);
  let mounted = true;
  return () => {
    if (!mounted) return;
    mounted = false;
    runner.stop("Đã dừng trước khi tháo vùng.");
    listeners.abort();
  };
}

let dispose = mountTimerPanel(panel);
detachButton.addEventListener("click", () => {
  if (dispose === null) return;
  dispose();
  dispose = null;
  panel.remove();
});
attachButton.addEventListener("click", () => {
  if (dispose !== null) return;
  anchor.after(panel);
  dispose = mountTimerPanel(panel);
});
```

`dispose=null` là trạng thái không gắn; bấm Tháo/Gắn lặp không tạo listener trùng. Node được gắn lại nhưng bộ đếm được reset có chủ ý, không khôi phục phiên chạy cũ. Hai nút ngoài vùng giữ đường thao tác khi panel đã mất khỏi DOM. Đoạn dành cho script nội tuyến cổ điển như lab, không chép nguyên vào module có `document.currentScript=null`. Thử mười chu kỳ hữu hạn với fixture để đếm listener/timer, rồi thử DOM/bàn phím thật riêng: assertion về cleanup không chứng minh việc nhả bộ nhớ hay AT đã đọc đúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giá trị trả về của setTimeout không phải cách chờ callback hoàn tất?
2. Một timer task đã được xếp nhưng chưa gọi handler có nhất thiết không thể hủy nữa không? Cần phân biệt nó với handler đã bắt đầu thế nào?
3. Vì sao dùng một biến running toàn cục là chưa đủ khi phiên cũ và mới cùng từng tồn tại?
4. Tại sao cờ busy không có nghĩa JavaScript đang chạy song song trên cùng luồng?
5. finally nên được phép sửa những gì khi một phiên đã mất quyền?
6. Kết quả mock về số handle bằng 0 và done không đổi cho phép kết luận gì, và chưa cho phép kết luận gì?

<details>
<summary>Đáp án gợi ý cho 6 câu tự kiểm tra</summary>

1. Nó là ID dùng để quản lý lịch trong global liên quan; setTimeout trả về sau khi đặt lịch. Muốn biểu diễn hoàn tất phải có hợp đồng riêng như Promise của helper, và vẫn phải thiết kế đường hủy.
2. Không. Thuật toán timer kiểm tra ID và giá trị nội bộ trước khi gọi handler; clear có thể làm kiểm tra đó thất bại. Khi handler đã chạy, clear không ngắt đoạn JavaScript đang thực hiện hoặc tự đảo tác dụng phụ; cần hủy hợp tác và chốt quyền nhận kết quả.
3. Sau khi start phiên mới, running có thể trở lại true và callback cũ nhìn nhầm là còn chạy. So danh tính `current === session` cùng active chứng minh đúng phiên, không chỉ một trạng thái giống nhau.
4. Busy biểu thị một lượt ứng dụng còn đang dở qua khoảng await. Nhiều lượt có thể cùng chờ Promise dù các đoạn đồng bộ trên cùng luồng chỉ lần lượt chạy; chính sách bỏ nhịp ngăn chồng lượt đang dở đó.
5. Chỉ sửa tài nguyên/trạng thái thuộc object phiên cũ trong hợp đồng đã chọn. Lab cho finally đặt session.busy=false; nó không được đặt current, viết display, gọi paint hoặc đặt lịch cho một phiên có thể đã bị thay.
6. Nó xác nhận cleanup và chốt quyền của controller trong những thứ tự fixture đã chạy. Nó không chứng minh lịch timer Window, throttling, vòng đời trang, paint, bàn phím, AT hoặc bộ nhớ đã giải phóng; phải báo môi trường và phần chưa chạy riêng.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi điểm setTimeout/setInterval có chủ sở hữu và đường clear tương ứng.
- [ ] Handle rỗng dùng null; callback và cleanup đưa handle về trạng thái nhất quán.
- [ ] Start khi đã có phiên không tạo timer hoặc phần chờ thứ hai.
- [ ] Chính sách interval khi bận được ghi rõ và có giới hạn, không âm thầm bù mọi nhịp.
- [ ] Serial chỉ hẹn lượt mới sau khi công việc hiện tại đã kết thúc và còn quyền.
- [ ] Dừng thu hồi quyền trước khi settle các helper và giữ đúng nghĩa không hoàn tác.
- [ ] Helper đang chờ có đường hủy hoàn chỉnh, không chỉ clear rồi để Promise pending.
- [ ] Mọi đoạn sau await và trước ghi kết quả/đặt lịch đều xác minh đúng phiên.
- [ ] finally cũ không thay current, display hoặc lịch của phiên mới.
- [ ] Cấu hình được kiểm tra/sao chép; bốn kết quả, ngân sách nhịp và nhật ký đều hữu hạn.
- [ ] Chủ component dừng/gỡ listener khi tháo; trở lại trang không tự khởi động phiên cũ.
- [ ] Báo riêng logic fixture, timer trình duyệt, bàn phím/AT và số đo; không cam kết delay chính xác.

## 12. Điều cần giữ lại

Cơ chế hủy tốt không chỉ là một lời gọi clear. Nó có chủ tài nguyên rõ ràng, đường kết thúc phần chờ và điều kiện nhận kết quả. Interval có thể dùng an toàn khi chính sách bận được công bố; timeout nối tiếp hợp với khoảng nghỉ tính sau hoàn tất. Dừng, đặt lại và hoàn tất phải đi qua một đường dọn thống nhất, trong khi continuation cũ luôn phải tự chứng minh còn quyền trước khi chạm giao diện.

## Tài liệu tham khảo

- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): thuật toán timer và kiểm tra việc hủy trước handler.
- [MDN — Window.setTimeout](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout): dạng lời gọi, giá trị delay và các lý do callback chạy muộn.
- [MDN — Window.setInterval](https://developer.mozilla.org/en-US/docs/Web/API/Window/setInterval): lịch lặp và khi nên dùng timeout nối tiếp.
- [MDN — Window.clearTimeout](https://developer.mozilla.org/en-US/docs/Web/API/Window/clearTimeout): handle, giá trị trả về và ID không hợp lệ.
- [DOM Standard — Aborting ongoing activities](https://dom.spec.whatwg.org/#aborting-ongoing-activities): hợp đồng hợp tác khi API tự hỗ trợ signal.
- [MDN — Performance.now](https://developer.mozilla.org/en-US/docs/Web/API/Performance/now): nguồn thời gian của nhật ký quan sát.
- [MDN — Window.pagehide](https://developer.mozilla.org/en-US/docs/Web/API/Window/pagehide_event): vòng đời trang và giới hạn của cleanup khi rời trang.
- [WAI — Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html): phản hồi trạng thái không cần chuyển focus.
