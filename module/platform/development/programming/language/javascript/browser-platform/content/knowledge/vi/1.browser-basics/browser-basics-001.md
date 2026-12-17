# Vai trò của JavaScript, Web APIs và môi trường thực thi trong trình duyệt

> **Trọng tâm:** Tách logic JavaScript khỏi khả năng mà nền tảng web cung cấp, rồi xác định tài liệu và thời điểm đoạn mã đang chạy. **Nguyên tắc cốt lõi:** khi một thao tác không thành công, kiểm tra đúng lớp ngôn ngữ, API, dữ liệu hoặc ngữ cảnh thay vì suy rằng mọi lỗi đều do công thức hay cú pháp.

## Mục tiêu học tập

- Phân loại cú pháp, đối tượng dựng sẵn, Web API và hợp đồng nghiệp vụ trong một đoạn mã trình duyệt.
- Tách hàm tính tiến độ khỏi phần đọc, ghi DOM để kiểm thử từng trách nhiệm độc lập.
- Dự đoán thứ tự phần đồng bộ, phản ứng Promise và callback timer trong ví dụ đã cho.
- Chẩn đoán lỗi do tài liệu, khả năng của môi trường hoặc dữ liệu đầu vào bằng dấu hiệu quan sát cụ thể.
- Thiết kế nhánh lỗi và cơ chế bỏ qua kết quả cũ khi ứng dụng nhận công việc bất đồng bộ.

Một nút “Tính tiến độ” có thể nhìn giống nhau trên nhiều trang nhưng cách nó hoạt động gồm nhiều phần: HTML tạo nút và ô nhập liệu, JavaScript quyết định cách tính, DOM cho mã đọc và sửa tài liệu, còn trình duyệt tiếp nhận thao tác rồi gọi bộ xử lý sự kiện. Khi tách được các phần này, ta biết nên sửa công thức, selector, thời điểm khởi tạo hay cấu hình môi trường thay vì đổi mã ngẫu nhiên.

Bài học dùng tình huống bảng tiến độ học tập để xây dựng mô hình ban đầu cho JavaScript Browser Platform. Những chủ đề như biểu mẫu, Fetch, lưu trữ, ngoại tuyến và Web Workers đều cần mô hình này, nhưng mỗi chủ đề sẽ có quy tắc riêng. Ở đây, mục tiêu là giải thích đúng **mã nào làm gì, ai cung cấp khả năng đó và mã đang chạy trong ngữ cảnh nào**.

## 1. Ba câu hỏi để đọc một đoạn mã trên web

Hãy bắt đầu bằng ba câu hỏi, thay vì coi mọi tên gọi trong tệp `.js` đều là tính năng của ngôn ngữ:

1. **Đoạn mã tính toán điều gì?** Chẳng hạn, từ 3 bài hoàn thành trong 8 bài, tính ra tỷ lệ 37,5%.
2. **Đoạn mã yêu cầu môi trường làm gì?** Chẳng hạn, tìm ô kết quả trên trang hoặc đăng ký một hàm xử lý khi người dùng bấm nút.
3. **Đoạn mã được thực thi ở đâu và lúc nào?** Trong tài liệu nào, trên trang hay trong worker, ngay trong lời gọi hiện tại hay trong callback được chạy về sau?

Xét ví dụ:

```js
const completed = [true, false, true, true];
const count = completed.filter(Boolean).length;

const output = document.querySelector("#result");
if (output) {
  output.textContent = `Đã hoàn thành ${count} bài.`;
}
```

`const`, mảng, lời gọi hàm, phép truy cập thuộc tính và template literal là cú pháp/cơ chế của JavaScript. `Array.prototype.filter` là một phương thức dựng sẵn thuộc phần ngôn ngữ. `document`, thao tác tìm phần tử và `textContent` thuộc khả năng tài liệu mà nền tảng web cung cấp.

Nếu chạy riêng hai dòng đầu trong một môi trường JavaScript không có trang web, việc đếm vẫn có ý nghĩa. Dòng dùng `document` cần môi trường có tài liệu tương ứng. Đây là căn cứ để tách logic nghiệp vụ khỏi mã kết nối giao diện, không phải lý do để tránh dùng DOM trong ứng dụng trình duyệt.

ECMAScript được đặc tả tách khỏi từng môi trường chủ. Trình duyệt là một môi trường cung cấp thêm các đối tượng và cơ chế vào/ra cho chương trình. Xem phần “Overview”, “Web Scripting” và “Hosts and Implementations” của [ECMAScript Language Specification](https://tc39.es/ecma262/).

## 2. JavaScript, engine và Web APIs đảm nhiệm những phần nào?

Ba thuật ngữ này liên quan chặt chẽ nhưng không thay thế nhau:

| Thành phần | Trách nhiệm khi xây dựng bảng tiến độ | Ví dụ |
| --- | --- | --- |
| Ngôn ngữ JavaScript | Diễn đạt dữ liệu, phép tính và điều khiển luồng | `if`, hàm, object, `Number.isInteger`, `Promise` |
| Engine JavaScript | Thực thi chương trình theo ngữ nghĩa của ngôn ngữ | Đánh giá biểu thức, gọi hàm, quản lý các đối tượng JavaScript |
| Web APIs | Cho chương trình tương tác với tài liệu và dịch vụ của nền tảng | DOM, sự kiện, Fetch, bộ hẹn giờ, Worker |
| Mã ứng dụng | Kết hợp các khả năng để đáp ứng yêu cầu cụ thể | Kiểm tra số bài, tính tỷ lệ, hiển thị kết quả |

Web API không nhất thiết là lời gọi mạng. `element.addEventListener()` là một API dù không gửi yêu cầu HTTP. Ngược lại, một API nghiệp vụ như `/api/progress` là giao diện do phía máy chủ của ứng dụng định nghĩa; `fetch()` chỉ là một cơ chế để ứng dụng yêu cầu tài nguyên đó.

Một phương thức có thể được gọi bằng cú pháp JavaScript nhưng thuộc đặc tả khác. Vì thế, khi tra cứu cần tìm **chủ thể định nghĩa hành vi**, không chỉ tìm phần mở rộng của tệp chứa mã.

- Muốn biết `Array.prototype.map()` trả về gì: tra tài liệu ngôn ngữ.
- Muốn biết `querySelector()` tìm ở đâu: tra DOM và selector.
- Muốn biết khi nào callback bộ hẹn giờ được gọi: tra cơ chế của nền tảng web.
- Muốn biết máy chủ yêu cầu trường JSON nào: tra hợp đồng API của ứng dụng.

Mô hình trách nhiệm của ví dụ có thể vẽ như sau. Đây là sơ đồ khái niệm, không phải bản vẽ số lượng thread hay tiến trình của một trình duyệt cụ thể.

```mermaid
flowchart TD
    User["Người học nhập số và bấm nút"] --> Event["Trình duyệt phân phối sự kiện"]
    Event --> Handler["Hàm xử lý của ứng dụng"]
    Handler --> Read["Đọc giá trị qua DOM"]
    Read --> Compute["Kiểm tra và tính bằng JavaScript"]
    Compute --> Render["Ghi kết quả vào DOM"]
    Render --> Display["Trình duyệt cập nhật hiển thị khi phù hợp"]
    Compute --> Error["Nhánh dữ liệu không hợp lệ"]
    Error --> Render
```

## 3. Môi trường thực thi không chỉ là một engine

Để một đoạn mã ứng dụng hoạt động, cần nhiều hơn khả năng hiểu cú pháp. Khi chẩn đoán, nên ghi nhận ít nhất bốn lớp thông tin:

**Bề mặt toàn cục.** Mã của một trang thường truy cập `window`, `document` và những API được cung cấp cho trang. `globalThis` là cách tham chiếu giá trị toàn cục mà không hard-code tên `window`; dùng tên đó không làm cho mọi API đều có mặt ở mọi nơi.

**Tài liệu và đối tượng đang được thao tác.** `document.querySelector()` truy vấn tài liệu mà biến `document` đại diện, không tìm xuyên mọi tab và mọi iframe. Một selector đúng vẫn có thể trả về `null` nếu chọn sai tài liệu hoặc phần tử chưa được tạo.

**Cơ chế gọi lại.** Bộ xử lý sự kiện, callback bộ hẹn giờ và phản ứng Promise không phải các vòng lặp do ứng dụng tự gọi thủ công. Chương trình đăng ký công việc; môi trường phối hợp việc thực hiện theo cơ chế tương ứng.

**Điều kiện được sử dụng.** Một API có thể phụ thuộc khả năng hỗ trợ, ngữ cảnh an toàn, quyền người dùng hay chính sách tài liệu. Việc thuộc tính tồn tại chưa chứng minh một thao tác cụ thể chắc chắn thành công.

Ví dụ kiểm tra trước khi dùng một khả năng:

```js
if (typeof globalThis.fetch !== "function") {
  throw new Error("Môi trường hiện tại không cung cấp Fetch.");
}
```

Đây chỉ là kiểm tra **sự hiện diện của hàm**. Nó không chứng minh máy chủ truy cập được, dữ liệu đúng định dạng hoặc yêu cầu được phép. Nhánh lỗi khi gọi API vẫn cần được thiết kế.

Trong DevTools, hãy xem URL và execution context đang chọn trước khi chạy lệnh thử. Console của trang cha và Console của một iframe có thể cùng hiểu JavaScript nhưng nhìn thấy hai cây DOM khác nhau. Cũng không nên suy một tab tương đương đúng một tiến trình hay đúng một thread: đó không phải mô hình đủ chính xác để giải thích mọi hành vi nền tảng.

## 4. Cùng ngôn ngữ, khác tập khả năng

Người viết ứng dụng thường gặp ba nơi thực thi sau:

| Nơi chạy | Phần có thể tái sử dụng | Phần cần xem lại |
| --- | --- | --- |
| Trang trong trình duyệt | Phép tính, cấu trúc dữ liệu và thuật toán thuần | Tài liệu, sự kiện giao diện, quyền và vòng đời trang |
| Dedicated Web Worker | Nhiều phép tính JavaScript và các API được worker hỗ trợ | Không có `window`/`document` của trang để sửa DOM trực tiếp; giao tiếp qua thông điệp |
| Môi trường JavaScript phía máy chủ hoặc công cụ kiểm thử | Logic không phụ thuộc DOM | Các API vào/ra và tập đối tượng toàn cục do môi trường đó cung cấp |

Ví dụ hàm tính tiến độ có thể dùng trong cả trang và worker nếu nó chỉ nhận số rồi trả dữ liệu. Hàm `renderProgress()` dùng `document` thì không thể chuyển nguyên sang worker và kỳ vọng nó tự tìm được nút trên trang.

Web Worker là cách tách một phần tính toán khỏi mã giao diện, không phải công tắc làm mọi chương trình nhanh hơn. Cần tính cả chi phí khởi tạo, truyền dữ liệu và nhận kết quả. Một phép chia tỷ lệ đơn giản không đáng tạo worker riêng; một khối tính toán lớn cần đo đạc rồi mới lựa chọn.

[HTML Standard: Web workers](https://html.spec.whatwg.org/multipage/workers.html) mô tả môi trường worker và cơ chế thông điệp. Bài học hiện tại chỉ cần nhớ ranh giới trách nhiệm: worker xử lý dữ liệu được giao, còn trang chịu trách nhiệm cập nhật giao diện của mình.

## 5. Từ mã đồng bộ đến công việc chạy về sau

### Lời gọi đồng bộ không bị callback bộ hẹn giờ chen ngang tùy ý

Trong ví dụ đơn giản dưới đây, khi callback click đang chạy bình thường, các lệnh đồng bộ của nó tiếp tục theo thứ tự chương trình. Đăng ký một callback không có nghĩa callback chạy ngay tại dòng đăng ký.

```js
console.log("A: bắt đầu");

setTimeout(() => {
  console.log("D: callback bộ hẹn giờ");
}, 0);

Promise.resolve().then(() => {
  console.log("C: phản ứng Promise");
});

console.log("B: kết thúc phần đồng bộ");
```

Với đoạn mã độc lập này trong một trang thông thường, thứ tự quan sát là A, B, C, D. Phần đồng bộ xong trước; phản ứng Promise được xử lý qua microtask; callback timer được gọi ở một task về sau. `0` không có nghĩa “ngay lập tức” và không phải một cam kết về thời điểm tuyệt đối.

### Task và microtask không phải hai tên cho cùng một hàng đợi

Hãy dùng mô hình đọc mã vừa đủ: công việc như sự kiện hay timer được điều phối qua các task; phản ứng Promise đi qua microtask. Khi thực hiện microtask checkpoint, các microtask tiếp tục được xử lý cho đến khi hàng đợi microtask cạn. Vì vậy, tự tạo thêm microtask vô hạn có thể làm trang không có cơ hội xử lý công việc khác.

Đây không phải quy tắc “mọi thứ trong trình duyệt nằm trong một hàng đợi FIFO duy nhất”. Khi hai nguồn công việc độc lập cùng sẵn sàng, đừng xây logic ứng dụng bằng cách đoán thứ tự tổng quát của tất cả callback. Hãy biểu đạt phụ thuộc bằng dữ liệu, Promise hoặc một giao thức rõ ràng. Cơ chế chuẩn được định nghĩa trong [HTML Standard: Web application APIs](https://html.spec.whatwg.org/multipage/webappapis.html), phần Event loops và microtask checkpoint.

### Đã ghi DOM không đồng nghĩa người dùng đã nhìn thấy khung hình mới

Nếu mã gán `output.textContent = "Đang tính"` rồi tính đồng bộ rất lâu, dữ liệu DOM có thể đã đổi nhưng màn hình chưa kịp phản ánh trạng thái trung gian. Không dùng số lần gán DOM để suy ra số lần vẽ. Cũng không dùng `setTimeout(..., 0)` như bằng chứng rằng trình duyệt chắc chắn đã vẽ một khung hình trước callback.

Với công việc CPU lớn, khai báo hàm là `async` hoặc bọc phép tính trong `Promise.resolve().then(...)` không tự chuyển phép tính sang worker. Cần thay đổi cách phân chia công việc hoặc nơi thực thi, rồi đo kết quả tương tác thực tế.

## 6. Sản phẩm mẫu: bảng tính tiến độ học tập

### Yêu cầu và dữ liệu

Người học nhập tổng số bài và số bài đã hoàn thành, rồi bấm “Tính tiến độ”. Chương trình phải:

- Chỉ chấp nhận số nguyên: tổng lớn hơn 0, số hoàn thành từ 0 đến tổng.
- Hiển thị phần trăm đến một chữ số thập phân và số bài còn lại.
- Ghi dấu vết để phân biệt phần đồng bộ, phản ứng Promise và callback timer.
- Báo lỗi rõ ràng nếu dữ liệu không hợp lệ.

Đây là ví dụ chạy hoàn toàn trong trang, không dùng máy chủ nghiệp vụ, lưu trữ hay tài khoản. Tạo một tệp HTML ở môi trường học tập và mở qua máy chủ phát tệp tĩnh hiện có. Mã không gửi dữ liệu ra bên ngoài.

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Quan sát môi trường JavaScript</title>
</head>
<body>
  <h1>Tiến độ học tập</h1>
  <p>
    <label for="total">Tổng số bài</label>
    <input id="total" type="number" min="1" step="1" value="8">
  </p>
  <p>
    <label for="completed">Đã hoàn thành</label>
    <input id="completed" type="number" min="0" step="1" value="3">
  </p>
  <button id="calculate" type="button">Tính tiến độ</button>
  <p id="result" role="status">Chưa tính.</p>
  <h2>Dấu vết của lượt tính gần nhất</h2>
  <pre id="trace"></pre>

  <script type="module">
    function calculateProgress(total, completed) {
      if (!Number.isSafeInteger(total) || total <= 0) {
        throw new Error("Tổng số bài phải là số nguyên dương an toàn.");
      }
      if (!Number.isSafeInteger(completed) || completed < 0 || completed > total) {
        throw new Error("Số hoàn thành phải là số nguyên từ 0 đến tổng số bài.");
      }
      return {
        percent: (completed / total) * 100,
        remaining: total - completed
      };
    }

    const totalInput = document.querySelector("#total");
    const completedInput = document.querySelector("#completed");
    const button = document.querySelector("#calculate");
    const result = document.querySelector("#result");
    const trace = document.querySelector("#trace");

    if (!totalInput || !completedInput || !button || !result || !trace) {
      throw new Error("Thiếu phần tử bắt buộc của bảng tiến độ.");
    }

    let latestRun = 0;

    function appendTrace(run, message) {
      if (run !== latestRun) return;
      trace.textContent += `${message}\n`;
    }

    button.addEventListener("click", () => {
      const run = ++latestRun;
      trace.textContent = "";
      appendTrace(run, "A: bắt đầu callback click");

      try {
        const progress = calculateProgress(
          totalInput.valueAsNumber,
          completedInput.valueAsNumber
        );
        result.textContent =
          `${progress.percent.toFixed(1)}% hoàn thành; còn ${progress.remaining} bài.`;
        appendTrace(run, "B: đã tính và cập nhật DOM");

        Promise.resolve().then(() => {
          appendTrace(run, "D: phản ứng Promise");
        });

        setTimeout(() => {
          appendTrace(run, "E: callback timer");
        }, 0);
      } catch (error) {
        result.textContent = error instanceof Error ? error.message : "Không tính được tiến độ.";
        appendTrace(run, "B: đã xử lý dữ liệu không hợp lệ");
      }

      appendTrace(run, "C: kết thúc phần đồng bộ");
    });
  </script>
</body>
</html>
```

### Kết quả cần đối chiếu

Với dữ liệu 8 và 3, kết quả phải là `37.5% hoàn thành; còn 5 bài.` Dấu vết của lượt hợp lệ hiện theo thứ tự A, B, C, D, E. Không diễn giải khoảng cách thời gian giữa các dòng thành bảo đảm rằng một callback luôn đến sau đúng một số mili giây.

Thử các nhánh sau, không cần sửa mã:

| Đầu vào | Kết quả mong đợi | Điều được kiểm tra |
| --- | --- | --- |
| Tổng 8, hoàn thành 0 | 0.0%, còn 8 bài | Biên dưới hợp lệ |
| Tổng 8, hoàn thành 8 | 100.0%, còn 0 bài | Biên trên hợp lệ |
| Tổng 0, hoàn thành 0 | Thông báo tổng không hợp lệ | Không chia cho 0 |
| Tổng 8, hoàn thành 9 | Thông báo số hoàn thành không hợp lệ | Không báo tỷ lệ vượt phạm vi nghiệp vụ |
| Để trống một ô | Thông báo phù hợp, không hiển thị `NaN%` | `valueAsNumber` không được dùng khi chưa kiểm tra |
| Tổng 8, hoàn thành 2.5 | Thông báo số hoàn thành không hợp lệ | Không tin riêng thuộc tính `step` của ô nhập |

Các thuộc tính HTML `min` và `step` giúp mô tả dữ liệu hợp lệ cho giao diện, nhưng nút ở đây là nút thường, không gửi một form. Hàm kiểm tra dữ liệu vẫn là nơi quyết định có được tính hay không.

### Vì sao tách mã như vậy?

**Hàm tính nhận số, không nhận phần tử DOM.** Có thể kiểm thử công thức mà không cần dựng trang. Nếu có lỗi “8 và 3 ra 50%”, trước hết kiểm tra dữ liệu và hàm tính, thay vì tìm lỗi phân phối sự kiện.

**Bộ xử lý click là lớp kết nối.** Nó đọc giao diện, gọi logic rồi trình bày kết quả. Thay đổi cách hiển thị không buộc ta thay công thức tính.

**Dùng `textContent` cho dữ liệu văn bản.** Kết quả không cần được phân tích thành HTML. DOM Standard định nghĩa cây tài liệu và các thao tác trên node; xem [DOM Standard](https://dom.spec.whatwg.org/) để tra `querySelector`, `textContent` và `EventTarget`.

**Mỗi lượt tính có mã riêng.** Nếu sau này tăng độ trễ timer và người dùng bấm lần nữa trước khi timer cũ chạy, `latestRun` ngăn dấu vết cũ lẫn vào lượt mới. Callback cũ vẫn có thể được gọi; mã ứng dụng chọn bỏ qua kết quả không còn phù hợp. Bài toán “kết quả bất đồng bộ đến muộn” cần quy tắc ứng dụng, không thể giải quyết chỉ bằng việc đặt callback vào hàng đợi.

**Dấu vết không giả định mỗi dòng là một khung hình.** Bài thử xác nhận thứ tự chạy của các phần mã, không đo trực tiếp số lần vẽ giao diện.

## 7. Mở rộng sang Fetch mà không nhầm vai trò các lớp

Khi dữ liệu tiến độ lấy từ máy chủ, cần thêm ít nhất ba câu hỏi: yêu cầu có thực hiện được không, HTTP trả trạng thái gì và dữ liệu nhận về có đúng hợp đồng không? Dùng `await` giúp diễn đạt luồng chờ, nhưng không tự trả lời các câu hỏi đó.

Ví dụ dưới đây là một hàm độc lập, **chỉ chạy được khi ứng dụng có endpoint cùng origin `/api/progress`** trả JSON dạng `{"total":8,"completed":3}`. Nó không phải phần bắt buộc để chạy trang minh họa ở trên.

```js
async function loadProgress() {
  const response = await fetch("/api/progress");
  if (!response.ok) {
    throw new Error(`Không tải được tiến độ: HTTP ${response.status}`);
  }

  const data = await response.json();
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    throw new Error("Dữ liệu tiến độ phải là một object.");
  }

  return calculateProgress(data.total, data.completed);
}
```

`fetch()` là khả năng nền tảng. Promise và `await` là phương tiện tổ chức việc chờ trong JavaScript. Cấu trúc `{total, completed}` và quy tắc hoàn thành không vượt tổng là hợp đồng của ứng dụng này.

Trong mô hình Fetch, nhận được phản hồi HTTP 404 không tự biến thành Promise bị từ chối vì lý do HTTP 404. Ở đây, mã chủ động kiểm tra `response.ok`, rồi mới đọc JSON và kiểm tra dữ liệu. Lỗi mạng, lỗi đọc JSON và lỗi dữ liệu đều có thể làm hàm không trả về kết quả hợp lệ; bên gọi phải có nhánh xử lý lỗi để cập nhật giao diện. Tra phần Fetch methods và Response của [Fetch Standard](https://fetch.spec.whatwg.org/) khi cần phân biệt các bước này.

Không dùng việc đọc được một URL trong thanh địa chỉ làm bằng chứng JavaScript của ứng dụng chắc chắn được đọc phản hồi đó. Điều hướng trang và đọc dữ liệu từ script là hai thao tác khác nhau, chịu các điều kiện tương ứng. Khi gặp lỗi, hãy kiểm tra URL, origin và chính sách được áp dụng thay vì vô hiệu hóa bảo vệ trình duyệt.

## 8. Quy trình chẩn đoán theo lớp

Giả sử người học báo “Bấm nút không thấy gì”. Một quy trình kiểm tra có ích là:

1. **Tài nguyên đã được tải chưa?** Xem Console có lỗi cú pháp hoặc lỗi tải script; xem Network nếu tệp JavaScript tách riêng. Mã không được thực thi thì kiểm tra công thức chưa có ý nghĩa.
2. **Đang nhìn đúng tài liệu chưa?** Xác nhận URL và execution context. Tìm `#calculate` trong DOM thực tế, không chỉ trong mã nguồn mình dự định phục vụ.
3. **Đã đến bộ xử lý chưa?** Đặt breakpoint tại đầu callback click. Nếu chưa dừng, kiểm tra phần tử được gắn listener và đường đi thao tác của người dùng.
4. **Đầu vào thực tế là gì?** Xem `valueAsNumber`; ô trống không phải giá trị 0 mặc định của nghiệp vụ.
5. **Kết quả tính đúng không?** Với 8 và 3, kiểm tra `percent` bằng 37.5 và `remaining` bằng 5 trước khi kết luận lỗi DOM.
6. **Đang chờ công việc nào?** Nếu là Fetch, xem yêu cầu và trạng thái phản hồi. Nếu là timer, không coi độ trễ bằng 0 là tín hiệu đã chạy.

Một vài dấu hiệu giúp tránh sửa sai tầng:

| Biểu hiện | Tầng cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| `document is not defined` | Môi trường/ngữ cảnh chạy | Đưa mã DOM về trang; giữ phần tính toán độc lập nếu chạy trong công cụ khác |
| `querySelector()` trả `null` | Tài liệu, selector và thời điểm | Chọn đúng tài liệu, kiểm tra phần tử đã tồn tại và dùng dấu hiệu khởi tạo phù hợp |
| Giao diện đứng dù hàm khai báo `async` | Công việc CPU đồng bộ | Đo phần tính toán, giảm lượng việc hoặc thiết kế xử lý nền nếu cần |
| `NaN%` xuất hiện | Kiểm tra dữ liệu | Chặn giá trị không phải số nguyên hợp lệ trước công thức |
| HTTP lỗi vẫn vào nhánh đọc dữ liệu | Hợp đồng Fetch/HTTP | Kiểm tra trạng thái phản hồi trước khi đọc và xử lý dữ liệu |

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Nguyên nhân và hệ quả | Cách sửa và kiểm chứng |
| --- | --- | --- |
| Xem `document` là thành phần luôn có của JavaScript rồi chạy mã DOM trong worker | Worker không có tài liệu của trang; mã dừng trước khi xử lý dữ liệu | Giữ hàm tính thuần nhận số; gửi kết quả cho trang để trang cập nhật DOM. Kiểm thử hàm tính với 8 và 3 mà không tạo `document`. |
| Sửa công thức khi `querySelector()` trả `null` | Lỗi nằm ở tài liệu, selector hoặc thời điểm tạo nút; công thức chưa được gọi | Xem URL và execution context, kiểm tra selector trong tài liệu đó, rồi chọn mốc khởi tạo sau khi phần tử có mặt. |
| Dùng `Number(input.value)` và coi ô trống là số 0 hợp lệ | Chuyển chuỗi trống thành 0 có thể che việc người dùng chưa nhập dữ liệu | Đọc `valueAsNumber`, kiểm tra bằng `Number.isSafeInteger` và quy tắc phạm vi; thử ô trống, số lẻ và số hoàn thành vượt tổng. |
| Bọc phép tính CPU nặng trong `async` hoặc `.then()` rồi kỳ vọng giao diện không bị chặn | Cách biểu diễn việc chờ không tự chuyển nơi thực thi phép tính; tương tác vẫn bị trì hoãn | Đo phần việc nặng, giảm hoặc chia công việc; cân nhắc worker cho tính toán phù hợp, không cho truy cập DOM. |
| Coi `setTimeout(fn, 0)` là chạy ngay hoặc bảo đảm một lần vẽ trước `fn` | Timer đăng ký công việc về sau, không cam kết một thời điểm tuyệt đối hay số khung hình | Biểu đạt phụ thuộc bằng dữ liệu hoặc Promise; chỉ dùng dấu vết A–E để kiểm tra thứ tự của ví dụ, không suy tốc độ vẽ từ nó. |
| Chỉ kiểm tra `typeof fetch === "function"` hoặc chỉ dùng `catch` để nhận HTTP 404 | Sự hiện diện API không chứng minh yêu cầu thành công; HTTP lỗi vẫn có thể trả về `Response` | Kiểm tra `response.ok`, đọc JSON và xác thực dữ liệu theo từng bước; thử riêng lỗi mạng, HTTP lỗi và JSON không hợp lệ. |
| Để callback timer của lượt trước ghi vào vùng kết quả mới | Công việc cũ có thể hoàn thành sau thao tác mới, làm lẫn dấu vết hoặc hiển thị dữ liệu lỗi thời | Gắn mã `run` cho từng lượt và so với `latestRun` trước khi ghi; tăng độ trễ rồi bấm hai lần để xác nhận dấu vết cũ bị bỏ qua. |

## Bài thực hành

1. **Phân loại trách nhiệm.** Cho đoạn mã `const percent = (3 / 8) * 100; document.querySelector("#result").textContent = percent.toFixed(1);`. Trang đã có `#result`. Lập bảng ba cột: biểu thức hoặc tên gọi, lớp cung cấp hành vi, kết quả quan sát được. Phân biệt ít nhất phép chia, `toFixed`, truy vấn DOM và gán `textContent`.
2. **Chặn dữ liệu biên.** Dùng quy tắc của hàm `calculateProgress(total, completed)` để lập bảng kết quả cho sáu cặp `(8, 3)`, `(8, 0)`, `(8, 8)`, `(0, 0)`, `(8, 9)` và `(8, NaN)`. Với cặp hợp lệ, ghi phần trăm một chữ số thập phân và số còn lại; với cặp lỗi, ghi điều kiện phải chặn trước khi hiển thị.
3. **Bỏ qua callback cũ.** Trong bản sao sản phẩm mẫu, đặt độ trễ timer là 1.000 ms. Lượt A nhập `(8, 3)` rồi bấm; trước khi timer A chạy, đổi thành `(10, 6)` và bấm lượt B. Ghi kết quả giao diện cuối cùng, dấu vết thuộc lượt nào và phép so sánh cần có để timer A không ghi xen vào lượt B. Giả định không có lượt bấm thứ ba.
4. **Thiết kế bảng tải tiến độ.** Ứng dụng có `/api/progress`; mỗi lượt tải chỉ có một yêu cầu. Xét bốn kết quả độc lập: HTTP 200 với `{"total":10,"completed":6}`, HTTP 404, HTTP 200 nhưng thân không đọc được thành JSON, và HTTP 200 với `{"total":4,"completed":7}`. Lập luồng kiểm tra cùng trạng thái giao diện cuối cho từng kết quả. Không giả định cả bốn xảy ra trong cùng một lượt; không cần triển khai máy chủ.

<details>
<summary>Đáp án gợi ý cho Bài thực hành</summary>

1. Phép chia và nhân thuộc ngữ nghĩa JavaScript, tạo số `37.5`; `Number.prototype.toFixed(1)` là phương thức dựng sẵn, trả chuỗi `"37.5"`. `document.querySelector()` là thao tác DOM tìm phần tử trong tài liệu hiện tại. Gán `textContent` dùng ngữ nghĩa phép gán của JavaScript để gọi hành vi cập nhật văn bản của DOM; nút hiện `37.5`, không tự thêm dấu `%` vì mã không nối ký tự đó.
2. `(8, 3)` → `37.5%`, còn 5; `(8, 0)` → `0.0%`, còn 8; `(8, 8)` → `100.0%`, còn 0. `(0, 0)` bị chặn vì tổng phải lớn hơn 0. `(8, 9)` bị chặn vì hoàn thành vượt tổng. `(8, NaN)` bị chặn vì số hoàn thành không phải số nguyên an toàn. Các kiểm tra đi trước công thức nên không hiển thị `NaN%` hay kết quả vượt phạm vi nghiệp vụ.
3. Giao diện cuối là `60.0% hoàn thành; còn 4 bài.` Dấu vết cuối thuộc lượt B, gồm A, B, C, D, E theo các nhãn của mã mẫu. Callback timer A có thể vẫn chạy nhưng `run !== latestRun` là đúng nên nó không nối dòng; timer B mới được ghi. Việc bỏ qua kết quả cũ không đồng nghĩa timer A đã bị hủy.
4. Đi theo chuỗi yêu cầu → `response.ok` → đọc JSON → kiểm tra cấu trúc object → `calculateProgress` → hiển thị thành công. Kết quả thứ nhất hiện `60.0%`, còn 4. HTTP 404 hiện lỗi HTTP, không đi tiếp như một kết quả hợp lệ. JSON không đọc được hiện lỗi định dạng, không có tiến độ mới. Cặp 4/7 hiện lỗi dữ liệu nghiệp vụ. Bên gọi phải bắt lỗi và kết thúc trạng thái “Đang tải” ở các nhánh lỗi, vì chỉ khai báo hàm `async` không tự quản lý giao diện.

</details>

## Câu hỏi tự kiểm tra

Không cần thuộc tên mọi Web API để trả lời các câu hỏi dưới đây. Hãy chỉ ra trách nhiệm và điều kiện của từng phần:

1. Trong `document.querySelector("#result").textContent = String(42)`, phần nào thuộc khả năng tài liệu và phần nào là chuyển đổi giá trị bằng JavaScript?
2. Vì sao hàm tính tiến độ có thể chuyển sang worker, còn hàm đọc `document` thì không thể chuyển nguyên trạng?
3. Nếu đổi timer trong ví dụ thành 1.000 ms rồi bấm hai lần nhanh, dữ liệu nào giúp phân biệt hai lượt? Có cần khẳng định callback cũ sẽ không được gọi không?
4. Vì sao `Promise.resolve().then(() => calculateVeryLargeResult())` vẫn có thể gây chậm giao diện nếu phép tính nặng và chạy trên agent của trang?
5. Nếu `typeof globalThis.fetch === "function"`, ta đã biết những gì và chưa thể kết luận những gì về việc tải tiến độ?

<details>
<summary>Đáp án gợi ý cho Câu hỏi tự kiểm tra</summary>

1. `document`, `querySelector()` và `textContent` gắn với DOM. `String(42)` chuyển giá trị thành chuỗi bằng đối tượng dựng sẵn của JavaScript. Phép gán nối hai phần lại theo ngữ nghĩa ngôn ngữ.
2. Hàm tính chỉ cần đầu vào số và không phụ thuộc tài liệu. Worker có môi trường riêng, không sở hữu `document` của trang. Phần cập nhật giao diện phải được thực hiện ở nơi có tài liệu tương ứng.
3. `run` chụp mã lượt hiện tại, còn `latestRun` lưu lượt mới nhất. Không cần khẳng định timer cũ biến mất; chỉ cần callback cũ không được ghi vào dấu vết của lượt mới.
4. Microtask không tự tạo nơi tính toán độc lập. Hàm nặng vẫn chạy ở nơi callback được thực thi và có thể trì hoãn công việc khác. Cần đo và thay đổi cách xử lý, không chỉ đổi cách bọc lời gọi.
5. Ta biết môi trường hiện tại có thuộc tính `fetch` dạng hàm. Chưa biết URL truy cập được, yêu cầu được phép, HTTP thành công, thân phản hồi đọc được hay dữ liệu đúng hợp đồng. Vì vậy vẫn cần xử lý lỗi trong từng lần gọi và kiểm tra phản hồi.

</details>

## Checklist nghiệm thu

- [ ] Chỉ rõ tên gọi nào thuộc JavaScript, tên gọi nào do DOM hoặc nền tảng web cung cấp.
- [ ] Hàm tính tiến độ chỉ nhận dữ liệu số và có thể kiểm thử mà không tạo tài liệu.
- [ ] Trước khi gắn listener, xác nhận đủ năm phần tử bắt buộc của bảng tiến độ.
- [ ] Đầu vào trống, số lẻ, tổng bằng 0 và hoàn thành vượt tổng đều không tạo kết quả hợp lệ.
- [ ] Với 8 và 3, giao diện hiện `37.5%` và còn 5 bài.
- [ ] Dấu vết của lượt hợp lệ là A, B, C, D, E; không dùng khoảng cách log để kết luận số lần vẽ.
- [ ] Khi tăng độ trễ và bấm hai lượt, callback cũ không ghi vào dấu vết của lượt mới.
- [ ] Nếu bổ sung Fetch, phân biệt lỗi mạng, HTTP lỗi, lỗi đọc JSON và dữ liệu ngoài hợp đồng.
- [ ] Khi chẩn đoán DOM, ghi lại URL và execution context thay vì giả định mọi iframe dùng cùng `document`.

## Tổng kết

Đọc một chương trình trình duyệt theo ba trục: **logic JavaScript**, **khả năng của nền tảng** và **ngữ cảnh/thời điểm thực thi**. Công thức đúng chưa đủ nếu mã chạy sai nơi; API tồn tại chưa đủ nếu điều kiện sử dụng không đáp ứng; ghi DOM xong cũng chưa chứng minh một khung hình đã được hiển thị. Tách hàm tính khỏi lớp kết nối giao diện giúp kiểm thử và chẩn đoán từng trách nhiệm rõ ràng hơn.

## Tài liệu tham khảo

- [ECMAScript Language Specification](https://tc39.es/ecma262/) — tra phạm vi ngôn ngữ, các đối tượng dựng sẵn và quan hệ với môi trường chủ.
- [HTML Standard: Web application APIs](https://html.spec.whatwg.org/multipage/webappapis.html) — tra môi trường script, event loop, task và microtask checkpoint.
- [DOM Standard](https://dom.spec.whatwg.org/) — tra mô hình node, truy vấn tài liệu, `textContent` và sự kiện.
- [HTML Standard: Web workers](https://html.spec.whatwg.org/multipage/workers.html) — tra global scope của worker và cơ chế trao đổi thông điệp với trang.
- [Fetch Standard](https://fetch.spec.whatwg.org/) — tra Request, Response, `fetch()` và điều kiện thành công của phản hồi.
