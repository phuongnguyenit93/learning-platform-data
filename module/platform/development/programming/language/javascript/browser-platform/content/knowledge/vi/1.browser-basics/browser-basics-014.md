# Kiểm tra modulepreload trong Network và phân biệt tải trước với thực thi module

> **Trọng tâm:** Tách bằng chứng tải tài nguyên khỏi đánh giá module và khỏi kết quả mà hàm tính năng tạo ra. **Nguyên tắc cốt lõi:** tải trước chỉ chuẩn bị đường dùng; hãy giữ import, xử lý lỗi và phép đo độc lập thay vì suy rằng có request sớm là tính năng đã chạy.

## Mục tiêu học tập

- Phân biệt tải module, chuẩn bị module map, đánh giá mã cấp cao nhất và gọi hàm export.
- Đối chiếu URL của link tải trước với URL được phân giải tại module gọi import.
- Thiết kế dấu đánh giá và nhật ký để kiểm chứng lượt dùng đầu, lượt dùng lại và lỗi dữ liệu.
- Chọn bằng chứng từ Network, Resource Timing và DOM phù hợp với từng câu hỏi chẩn đoán.
- Lập phép đối chứng có và không có tải trước mà giữ điều kiện cache, dữ kiện và cách thao tác nhất quán.


Trong một trang học, phần báo cáo tiến độ có thể chỉ mở khi người học bấm nút. Nếu đợi đến lượt bấm mới bắt đầu tìm và tải mã, người dùng có thể phải chờ mạng. Nếu đưa toàn bộ tính năng vào script khởi động, trang lại phải đánh giá cả phần mã mà nhiều người không dùng.

`modulepreload` cho phép chuẩn bị module sớm mà chưa chạy phần mã ở cấp cao nhất của module. Muốn kiểm chứng điều đó, cần tách bằng chứng **tài nguyên đã được yêu cầu** khỏi bằng chứng **mã đã được đánh giá** và khỏi kết quả **tính năng đã cập nhật giao diện**. Bài học dùng một bảng tính tiến độ nhỏ để quan sát ba điều kiện này độc lập.


Sơ đồ sau mô tả hai đường hội tụ ở cùng module đã được chọn. Cạnh tải trước không đi thẳng tới bước đánh giá hoặc cập nhật giao diện:

```mermaid
flowchart TD
    HTML["HTML khai báo link modulepreload"] --> Resolve["Phân giải href từ base tài liệu"]
    Resolve --> Prepare["Tải và chuẩn bị module map"]
    User["Người học bấm mở tính năng"] --> Import["Dynamic import chọn URL và loại module"]
    Prepare -. "được import dùng lại" .-> Ready["Chờ module và đồ thị hợp lệ"]
    Import --> Ready
    Ready --> Evaluate["Đánh giá module nếu chưa đánh giá"]
    Evaluate --> Call["Gọi hàm export với dữ kiện"]
    Call --> Valid{"Dữ kiện hợp lệ?"}
    Valid -->|Có| UI["Cập nhật kết quả DOM"]
    Valid -->|Không| Error["Báo lỗi nghiệp vụ và cho thử lại"]
```

## 1. Tách tải, chuẩn bị, đánh giá và gọi hàm

Có thể đặt bốn câu hỏi cho cùng một tệp `report.js`:

| Câu hỏi | Bằng chứng thích hợp | Chưa thể kết luận |
| --- | --- | --- |
| Trình duyệt có yêu cầu tài nguyên chưa? | Dòng request, URL và thời điểm trong Network | Module đã chạy hay chưa |
| Phản hồi có đúng mã module không? | Status, Content-Type, nội dung Response và lỗi Console | Mọi dependency và nghiệp vụ đều thành công |
| Mã ở cấp cao nhất đã được đánh giá chưa? | Một dấu `performance.mark()` hoặc breakpoint đặt trong module | Hàm được export đã được gọi với dữ liệu hợp lệ |
| Tính năng có tạo đúng kết quả không? | Kiểm tra trạng thái DOM và kết quả với dữ kiện cụ thể | Lần tải sau sẽ nhanh bằng lần này |

Ở đây, **đánh giá module** là bước thực thi mã cấp cao nhất sau khi các điều kiện của đồ thị module cho phép. **Gọi hàm được export** là một công việc khác. Module có thể đã được đánh giá, nhưng người dùng chưa yêu cầu tạo báo cáo. Hàm tạo báo cáo cũng có thể được gọi nhiều lần dù phần cấp cao nhất chỉ chạy một lần trong cùng một danh tính module của tài liệu.

Hãy tránh dùng một câu “tệp đã load” để nói thay cho cả bốn câu hỏi. Khi báo lỗi, ghi rõ điều kiện đã kiểm chứng, ví dụ: “Response trả về JavaScript, nhưng dấu đánh giá chưa xuất hiện trước lượt bấm” hoặc “import thành công, hàm báo lỗi vì số hoàn thành lớn hơn tổng số”.

## 2. modulepreload chuẩn bị module, không thay lời gọi sử dụng

Khai báo tối thiểu cho một JavaScript module:

```html
<link rel="modulepreload" href="./report.js">
```

Trình duyệt xử lý tài nguyên theo cơ chế dành cho module và lưu kết quả trong module map của tài liệu để dùng về sau. Chỉ riêng khai báo này không thực hiện các hiệu ứng của mã cấp cao nhất. Việc sử dụng về sau, chẳng hạn `import("./report.js")`, mới có thể dẫn đến đánh giá module. `preload` thông thường không cung cấp cùng bước chuẩn bị module map. Xem [HTML Standard về modulepreload](https://html.spec.whatwg.org/multipage/links.html#link-type-modulepreload).

Ví dụ, trong một module không có lỗi, đoạn sau là một dấu đánh giá:

```js
performance.mark("report:evaluated");
console.info("report.js đang được đánh giá");

export function title() {
  return "Tiến độ học tập";
}
```

Nếu chỉ có link tải trước mà không có đường sử dụng module, không nên thấy log này vì riêng tải trước. Nếu log đã xuất hiện, trước tiên tìm một `<script type="module">`, static import, dynamic import hoặc mã khởi động khác đang dùng cùng module. Đừng kết luận trình duyệt đã “chạy vì preload” trước khi tìm đường thực thi ấy.

Sự kiện `load` của link không phải lời xác nhận tính năng sẵn sàng. Nó không đợi mọi dependency. Trình duyệt có thể tải trước dependency như một tối ưu, nhưng ứng dụng không nên dựa vào việc đó diễn ra giống nhau ở mọi triển khai. Với một thí nghiệm cần chuẩn bị hai module cụ thể, có thể khai báo hai link rõ ràng.

Không dùng việc gắn listener `load` vào một link đã có từ lâu để suy rằng nó chưa từng hoàn tất: sự kiện cũ không được phát lại cho listener mới. Network của một lần điều hướng mới dễ đối chiếu hơn việc thêm listener muộn rồi chờ mãi.

Tải trước là một tối ưu, không phải điều kiện để thuật toán của tính năng đúng. Khi môi trường không hỗ trợ quan hệ này, đường import bình thường vẫn phải hoạt động. Có thể hỏi `document.createElement("link").relList.supports("modulepreload")` ở môi trường có phương thức `supports`, nhưng kết quả hỗ trợ không thay việc kiểm tra request thành công. Các dự đoán tải sớm trong bài giả định trình duyệt có hỗ trợ, không bị chính sách chặn và các URL được phục vụ đúng.

## 3. URL và danh tính module quyết định việc tái sử dụng

`href` của link được phân giải từ base của tài liệu. Specifier tương đối trong một tệp module lại được phân giải từ URL module chứa câu import. Hai chuỗi trông giống nhau chưa chắc đến cùng URL.

Giả sử trang ở `https://learn.example/course/index.html`, còn mã khởi động ở `https://learn.example/course/scripts/main.js`:

```html
<link rel="modulepreload" href="./report.js">
<script type="module" src="./scripts/main.js"></script>
```

```js
// Trong scripts/main.js:
await import("./report.js");
```

Link chỉ tới `/course/report.js`; câu import chỉ tới `/course/scripts/report.js`. Một request sớm cho URL thứ nhất không chuẩn bị cho URL thứ hai. Để chẩn đoán, so sánh **Request URL đầy đủ** thay vì chỉ tên cột `report.js`.

Có thể xem mốc của module đang chạy mà không tải một module khác:

```js
console.log(import.meta.url);
console.log(new URL("./report.js", import.meta.url).href);
```

Trong cùng tài liệu, module map phân biệt URL và loại module. Query hoặc fragment khác có thể tạo danh tính khác; đừng thêm `?time=` để “làm mới phép đo” rồi coi đó là cùng điều kiện tái sử dụng. Mỗi lần điều hướng mới cũng tạo bối cảnh khác với lần import thứ hai trong tài liệu hiện tại. Cơ chế này được mô tả trong [HTML Standard về module map](https://html.spec.whatwg.org/multipage/webappapis.html#module-map).

Ví dụ dưới đây đặt tất cả tệp cùng thư mục và không dùng `<base>`, import map hay query. Cách bố trí đó giúp thí nghiệm tập trung vào tải trước và đánh giá, không lẫn một lỗi phân giải đường dẫn.

## 4. Sản phẩm mẫu: chuẩn bị báo cáo nhưng chỉ chạy khi bấm

### Dữ kiện và bố trí

Tạo bốn tệp trong một thư mục thực hành riêng. Phục vụ thư mục này qua máy chủ HTTP tĩnh của môi trường phát triển, với `.js` được trả về bằng JavaScript MIME type phù hợp. Không mở bằng `file://` và không cần cài thư viện ngoài.

```text
module-lab/
  index.html
  main.js
  report.js
  format.js
```

Bảng tính nhận tổng số bài và số bài đã hoàn thành. Với tổng `12`, hoàn thành `3`, kết quả phải là `3/12 bài — 25%`. `format.js` và `report.js` có dấu đánh giá riêng. Trước lượt bấm đầu, chúng được tải trước nhưng chưa có dấu đánh giá do mã của ví dụ tạo ra.

### index.html

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Phân biệt modulepreload và đánh giá module</title>
  <link rel="modulepreload" href="./report.js">
  <link rel="modulepreload" href="./format.js">
  <script type="module" src="./main.js"></script>
</head>
<body>
  <main>
    <h1>Báo cáo tiến độ</h1>
    <form id="progress-form">
      <p>
        <label>Tổng số bài
          <input id="total" type="number" min="1" step="1"
                 value="12" required>
        </label>
      </p>
      <p>
        <label>Đã hoàn thành
          <input id="completed" type="number" min="0" step="1"
                 value="3" required>
        </label>
      </p>
      <button id="open-report" type="submit">Tạo báo cáo</button>
    </form>
    <p id="status" role="status"></p>
    <p id="result">Chưa tạo báo cáo.</p>
    <h2>Nhật ký của ứng dụng</h2>
    <pre id="log"></pre>
    <button id="show-timing" type="button">Đọc Resource Timing</button>
    <pre id="timing"></pre>
  </main>
</body>
</html>
```

### main.js

```js
const form = document.querySelector("#progress-form");
const totalInput = document.querySelector("#total");
const completedInput = document.querySelector("#completed");
const openButton = document.querySelector("#open-report");
const status = document.querySelector("#status");
const result = document.querySelector("#result");
const logNode = document.querySelector("#log");
const timingButton = document.querySelector("#show-timing");
const timingNode = document.querySelector("#timing");

if (!form || !totalInput || !completedInput || !openButton ||
    !status || !result || !logNode || !timingButton || !timingNode) {
  throw new Error("Trang thử nghiệm thiếu phần tử bắt buộc.");
}

let busy = false;
let attempt = 0;

function log(message) {
  logNode.textContent += `${performance.now().toFixed(1)} ms: ${message}\n`;
}

function evaluationCount() {
  return performance.getEntriesByName("lesson-report:evaluated", "mark").length;
}

log(`main.js đã chạy; số dấu đánh giá report: ${evaluationCount()}`);
status.textContent = "Chưa import tính năng báo cáo bằng thao tác người dùng.";

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (busy) return;

  busy = true;
  openButton.disabled = true;
  attempt += 1;
  const id = attempt;
  const start = `report-import:${id}:start`;
  const end = `report-import:${id}:end`;
  const measure = `report-import:${id}`;

  status.textContent = "Đang lấy module báo cáo...";
  performance.mark(start);
  log(`Lượt ${id}: bắt đầu import; dấu đánh giá report: ${evaluationCount()}`);

  try {
    const report = await import("./report.js");
    performance.mark(end);
    performance.measure(measure, start, end);
    log(`Lượt ${id}: import hoàn tất; dấu đánh giá report: ${evaluationCount()}`);

    report.renderReport(
      result,
      Number(completedInput.value),
      Number(totalInput.value)
    );
    status.textContent = "Đã cập nhật báo cáo.";
    log(`Lượt ${id}: renderReport đã tạo kết quả hợp lệ.`);
  } catch (error) {
    result.textContent = "Chưa có báo cáo hợp lệ cho lượt này.";
    status.textContent = error instanceof Error
      ? error.message
      : "Không thể tạo báo cáo.";
    log(`Lượt ${id}: thất bại; dấu đánh giá report: ${evaluationCount()}`);
    console.error(error);
  } finally {
    busy = false;
    openButton.disabled = false;
  }
});

timingButton.addEventListener("click", () => {
  const wanted = new Set([
    new URL("./report.js", import.meta.url).href,
    new URL("./format.js", import.meta.url).href
  ]);
  const resources = performance.getEntriesByType("resource")
    .filter((entry) => wanted.has(entry.name))
    .map((entry) => ({
      url: entry.name,
      initiatorType: entry.initiatorType,
      startTime: Number(entry.startTime.toFixed(1)),
      duration: Number(entry.duration.toFixed(1)),
      transferSize: entry.transferSize
    }));
  const measures = performance.getEntriesByType("measure")
    .filter((entry) => entry.name.startsWith("report-import:"))
    .map((entry) => ({
      name: entry.name,
      duration: Number(entry.duration.toFixed(1))
    }));

  timingNode.textContent = JSON.stringify({
    resources,
    measures,
    reportEvaluations: evaluationCount()
  }, null, 2);
});
```

### report.js

```js
import { formatPercent } from "./format.js";

performance.mark("lesson-report:evaluated");
console.info("Đánh giá report.js");

export function renderReport(target, completed, total) {
  if (!target || typeof target.textContent !== "string") {
    throw new TypeError("Thiếu vùng hiển thị báo cáo.");
  }
  if (!Number.isInteger(total) || total <= 0 ||
      !Number.isInteger(completed) || completed < 0 || completed > total) {
    throw new RangeError("Cần số nguyên: tổng > 0 và 0 <= hoàn thành <= tổng.");
  }

  target.textContent = `${completed}/${total} bài — ${formatPercent(completed, total)}`;
}
```

### format.js

```js
performance.mark("lesson-format:evaluated");
console.info("Đánh giá format.js");

export function formatPercent(completed, total) {
  return new Intl.NumberFormat("vi-VN", {
    style: "percent",
    maximumFractionDigits: 1
  }).format(completed / total);
}
```

### Quan sát theo ba thời điểm

**Trước lượt bấm:** mở DevTools trước khi tải lại trang. Hai link trong `head` yêu cầu `report.js` và `format.js`; `main.js` vẫn là một module được dùng thực sự để khởi tạo giao diện. Nhật ký của main phải cho thấy số dấu đánh giá report bằng `0`. Không được lấy việc main đã chạy để kết luận mọi module được preload đều chạy.

**Lượt bấm đầu:** với dữ kiện mặc định, import dẫn đến đánh giá dependency rồi report. Console có dấu của format trước report; nhật ký sau import báo một dấu report. Vùng kết quả hiển thị `3/12 bài — 25%`. Đó là ba bằng chứng khác nhau: dấu đánh giá, Promise import hoàn tất và hàm đã tạo kết quả.

**Lượt bấm sau:** đổi số hoàn thành thành `6` rồi bấm lại. Kết quả thành `6/12 bài — 50%`; hàm được gọi lại, nhưng số dấu report vẫn là `1` trong tài liệu hiện tại. Không nên tạo một URL có query mới cho lượt bấm này.

Không gán một số mili giây cố định cho bất kỳ bước nào. Nếu bấm khi preload còn đang tải, import có thể còn phải chờ. Nếu CPU đang bận, mạng hoàn tất cũng không bảo đảm mã được đánh giá ngay tại thời điểm bạn muốn.

### Vì sao thiết kế như vậy?

- **Không static import report trong main.** Nếu có static import ở đầu main, module sẽ được dùng trong luồng khởi động; thí nghiệm không còn tách được thời điểm bấm.
- **Dấu được đặt ở cấp module, không trong hàm.** Dấu trong `renderReport()` chỉ đếm lượt gọi hàm, không chứng minh số lần đánh giá module.
- **Hai link có URL trùng các module được dùng.** Cùng thư mục giúp loại lỗi base; Network vẫn phải kiểm tra URL thực tế thay vì tin tên file.
- **Chuẩn bị không đồng nghĩa thao tác thành công.** Kiểm tra dữ kiện trong `renderReport()` tạo một nhánh lỗi ứng dụng riêng với lỗi mạng hoặc lỗi cú pháp.
- **Nút bị khóa trong lúc chờ.** Việc chống lượt submit đang chồng nhau làm nhật ký dễ đọc, không biến preload thành cơ chế quản lý trạng thái giao diện.

**Nhánh biên:** nhập số hoàn thành `13` khi tổng là `12`. Các ràng buộc số nguyên của ví dụ được kiểm tra trong module và báo lỗi phù hợp; việc import vẫn có thể đã thành công, dấu đánh giá vẫn là `1`. Đưa số về `3`, bấm lại và xác nhận tính năng hoạt động mà không cần đánh giá lại module. Nếu nhập số âm hoặc để trống, HTML validation có thể ngăn submit ngay từ trước handler; đừng nhầm đường chặn đó với lỗi được hàm module ném ra.

## 5. Đọc một lần tải trong Network

Dùng cùng một trang, bật ghi Network trước khi reload. Lọc theo `report.js` rồi kiểm tra:

1. **Request URL:** có đúng thư mục, origin và query đang được import không?
2. **Status và Response:** server trả mã JavaScript hay trả HTML của trang dự phòng?
3. **Initiator:** khai báo link hay đường mã nào dẫn tới yêu cầu? Mở chi tiết hoặc stack nếu công cụ có cung cấp.
4. **Waterfall và Timing:** yêu cầu được bắt đầu trước hay sau lượt người dùng bấm?
5. **Cache và nguồn phản hồi:** ghi lại trạng thái cache, redirect và Service Worker nếu có.

Các tên cột hoặc cách trình bày có thể thay đổi giữa trình duyệt. Trong Chrome DevTools, tham khảo [Network features reference](https://developer.chrome.com/docs/devtools/network/reference) để tìm bảng request, Initiator và Timing; không dùng màu hoặc nhãn giao diện như một quy tắc của JavaScript.

Một request `200` chứng minh server đã trả phản hồi tương ứng trong lượt quan sát, không chứng minh hàm export đã chạy. Một dòng hiển thị cache cũng không chứng minh mã đã được đánh giá. Ngược lại, không có dòng mới sau lượt bấm có thể phù hợp với việc module đã được chuẩn bị trong tài liệu; cần đối chiếu dấu đánh giá và kết quả, không kết luận import bị bỏ qua.

Đừng chỉ đếm “đã thấy hai dòng”. Có thể một dòng thuộc lần điều hướng cũ nếu bật Preserve log, một dòng là URL có query khác hoặc một request chuyển hướng. Ghi URL đầy đủ và giới hạn bằng chứng vào đúng lượt đang thử.

## 6. Thiết kế phép đối chứng có và không có tải trước

Để xem lợi ích trong **môi trường thử hiện tại**, làm hai lượt điều hướng mới:

| Điều kiện | Lượt A | Lượt B |
| --- | --- | --- |
| Link modulepreload | Giữ cả hai | Bỏ cả hai trong bản sao HTML thử nghiệm |
| Đường dùng module | Chỉ dynamic import khi submit | Giữ nguyên |
| Dữ kiện | Tổng 12, hoàn thành 3 | Giữ nguyên |
| Trạng thái cache và cấu hình mạng | Ghi rõ | Dùng cùng cấu hình để đối chiếu |
| Thời điểm thao tác | Sau khi trang ổn định, ghi lại | Làm theo cùng quy ước |

Đối chiếu thời điểm các request bắt đầu và số dấu đánh giá trước lượt bấm. Bằng chứng mong muốn của A là request chuẩn bị đã bắt đầu sớm, nhưng dấu report vẫn chưa có. B không có đường tải sớm từ link của ví dụ; request phục vụ tính năng chỉ bắt đầu khi đường import được sử dụng.

Nếu bật “Disable cache” khi DevTools mở, ghi rõ bạn đang giảm tác động HTTP cache cho thí nghiệm. Nó không có nghĩa lần import thứ hai trong **cùng tài liệu** phải tải và đánh giá lại module. Muốn quan sát lượt đầu, tạo một lần điều hướng mới; xóa bảng Network hoặc `performance.clearResourceTimings()` không xóa module map.

Chạy nhiều lượt nếu cần so sánh độ trễ. Không báo “nhanh hơn 80%” từ một lượt duy nhất, không quy toàn bộ khoảng đo `report-import:*` thành thời gian mạng. Khoảng đó còn có thể bao gồm việc chờ đồ thị module, đánh giá và lập lịch. Ngoài dữ liệu đo, ghi cả các điều kiện khiến người đọc có thể lặp lại thí nghiệm.

## 7. Resource Timing bổ sung bằng chứng, không thay thế tất cả công cụ

Nút “Đọc Resource Timing” lọc các entry theo đúng URL của hai module. `startTime`, `duration` và `initiatorType` giúp liên hệ yêu cầu với đường tải tài nguyên; các measure riêng là khoảng mà ứng dụng chủ động ghi quanh import. Chúng không phải cùng một loại entry.

`transferSize === 0` không tự chứng minh module không dùng mạng hay đã được đánh giá. Cache và giới hạn quan sát chéo origin có thể ảnh hưởng số liệu; Service Worker cũng làm cách diễn giải phức tạp hơn. Quy tắc về các trường và khả năng quan sát được mô tả trong [W3C Resource Timing](https://www.w3.org/TR/resource-timing/).

Nếu không thấy entry, kiểm tra đã dùng URL đúng chưa, buffer có bị xóa không và tài nguyên thuộc bối cảnh nào. Nếu muốn chứng minh mã của report đã được đánh giá, xem dấu `lesson-report:evaluated` hoặc dùng breakpoint ở chính module. Không dùng một chỉ số tải tài nguyên để thay câu hỏi về thực thi.

Với tài nguyên khác origin, quyền tải module và quyền đọc chi tiết timing là hai câu hỏi riêng. Không sửa cấu hình CORS theo kiểu rộng hơn cần thiết chỉ để làm một bảng số liệu đẹp hơn. Bắt đầu thí nghiệm bằng các tài nguyên cùng origin như ví dụ, rồi xử lý cấu hình tích hợp thật theo hợp đồng của hệ thống.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Thấy status thành công rồi kết luận module đã đánh giá. | Máy chủ có thể trả HTML dự phòng; ngay cả JavaScript đúng cũng chỉ có thể đang được chuẩn bị. | Đọc Response và Content-Type, rồi đối chiếu dấu cấp module hoặc breakpoint. Sửa URL/quy tắc phục vụ nếu nhận HTML, không chuyển sang classic để che lỗi. |
| Link trỏ đúng root nhưng tính năng vẫn lỗi vì dependency. | Đồ thị có một import sai; thành công của tài nguyên gốc không chứng minh đồ thị hợp lệ. | Mở lỗi import và request dependency, sửa đúng cạnh sai. Khôi phục mã rồi điều hướng mới để kiểm tra root, dependency và kết quả cùng lượt. |
| Dấu đánh giá xuất hiện trước thao tác và quy lỗi cho preload. | Một static import, thẻ module khác hoặc mã khởi động đã dùng tính năng; thí nghiệm không còn tách hai đường. | Tìm đường dùng module trong bản mã thực sự được trình duyệt nạp, kể cả output sau build. Bỏ đường dùng sớm trong bản thử, tải lại và xác nhận dấu trước bấm về 0. |
| Hai log đánh giá bị xem là bằng chứng một module chạy lại trong cùng điều kiện. | Hai URL có query/fragment khác, hai iframe hoặc hai lần điều hướng không dùng cùng danh tính và bối cảnh. | Ghi URL đầy đủ, loại module và context; xóa log hiển thị cũ rồi thử một tài liệu với URL cố định. Đừng đếm gộp log của các lần reload. |
| Preload hoàn tất nhưng import vẫn có độ trễ, rồi tiếp tục thêm link tải trước. | CPU bận, đánh giá module, top-level await hoặc dependency chưa sẵn sàng có thể chiếm phần chờ còn lại. | Đo riêng request và khoảng import, dùng Performance/breakpoint để tìm phần chờ. Chỉ tối ưu đoạn có bằng chứng; không đồng nhất mọi độ trễ với mạng. |
| Gắn listener load vào link sau khi trang ổn định rồi chờ mãi. | Sự kiện đã phát không được phát lại cho listener mới; không nhận sự kiện không chứng minh tải trước chưa xong. | Với phép thử sự kiện, đăng ký trước khi bắt đầu tải; với chẩn đoán hiện tại, điều hướng mới và đọc Network. Dù nhận load, vẫn kiểm tra đồ thị và điểm dùng. |
| Xóa bảng Network hoặc clearResourceTimings rồi coi import tiếp theo là lượt dùng đầu. | Thao tác chỉ xóa bằng chứng hiển thị hoặc timing buffer, không xóa module map. Thí nghiệm có thể đang đo module đã đánh giá. | Tạo lần điều hướng mới cho phép thử lượt đầu; ghi cache riêng. Trong cùng tài liệu, dùng số dấu cấp module để phân biệt dùng lại với đánh giá mới. |

## Bài thực hành

Mỗi bài có bộ dữ kiện riêng. Các URL dưới miền .example chỉ là dữ kiện tính toán, không yêu cầu truy cập Internet. Khi chạy mã, dùng thư mục và máy chủ HTTP thử nghiệm của bạn; không sửa mã sản phẩm.

1. **Tách ba loại bằng chứng.** Trang chỉ có link modulepreload tới ./idle.js; không script nào import module đó. Mã cấp module của idle.js đặt dấu idle:evaluated, còn hàm export chưa được gọi. Giả định trình duyệt hỗ trợ và request đúng URL đã trả JavaScript thành công. Nộp bảng ba dòng: điều đã biết về request, số dấu kỳ vọng, và điều chưa biết về kết quả tính năng. Thêm một bước kiểm tra nếu dấu khác dự đoán.
2. **Sửa mốc URL mà không đổi module.** Trang ở https://learn.example/course/index.html có link href="./report.js"; module gọi ở https://learn.example/course/scripts/main.js dùng import("./report.js"). Không có base hay import map. Nộp hai URL tuyệt đối và một href thay thế để link chuẩn bị đúng module đang được import; không thêm query mới.
3. **Lập trace dùng lại và lỗi dữ liệu.** Trong một tài liệu mới của sản phẩm bốn tệp, chờ mỗi lượt kết thúc rồi nhập lần lượt 3/12, 6/12, 13/12 và 3/12. Giữ nguyên URL; HTML cho phép trường hợp 13 đi tới handler và hàm renderReport thực hiện kiểm tra đã nêu. Nộp bảng số dấu report, kết quả hợp lệ hay lỗi và trạng thái nút sau từng lượt. Giải thích vì sao lượt dữ liệu lỗi không cần đánh giá lại module.
4. **Tìm lớp lỗi bằng phản hồi.** Có ba tình huống độc lập: A, report.js nhận 200 nhưng Content-Type là text/html và Response là trang dự phòng; B, report.js là JavaScript đúng nhưng import ./missing-format.js trả 404; C, toàn bộ đồ thị hợp lệ nhưng completed=13 và total=12. Với mỗi tình huống, nộp lớp cần kiểm tra, bằng chứng tiếp theo và một sửa đổi nhỏ nhất. Không dùng một nhãn “preload hỏng” cho cả ba.
5. **Thiết kế phép đối chứng.** Hai bản HTML cùng dùng dynamic import("./report.js") khi submit; bản A có link đúng URL, bản B không có link. Tổng là 12, hoàn thành 3; không có đường import sớm khác. Hãy lập quy trình hai lần điều hướng mới, ghi ít nhất bốn điều kiện phải giữ hoặc mô tả, hai bằng chứng trước bấm và hai bằng chứng sau bấm. Nêu cách xử lý nếu link A bị đổi nhầm sang ./unused/report.js mà import vẫn giữ nguyên, và giới hạn của kết luận nếu chỉ có một lượt đo.

<details>
<summary>Đáp án gợi ý cho bài thực hành</summary>

1. Request đã xảy ra và phản hồi đúng mã; dấu idle:evaluated kỳ vọng là 0 vì link không sử dụng module để đánh giá; chưa có bằng chứng hàm tính năng đã chạy hoặc tạo kết quả. Nếu dấu lớn hơn 0, tìm thẻ module, static/dynamic import hoặc mã khởi động khác đang dùng đúng URL trong chính tài liệu đó. Không lấy việc request xong để bác bỏ dấu cấp module.
2. Link tới https://learn.example/course/report.js; import tới https://learn.example/course/scripts/report.js. Dùng href="./scripts/report.js" trên link để cùng chọn URL thứ hai. Href dựa trên tài liệu, còn specifier dựa trên module chứa import, nên tên file giống nhau chưa đủ.
3. Sau lượt 1: dấu=1, kết quả 3/12 bài — 25%, nút bật lại. Lượt 2: dấu=1, kết quả 6/12 bài — 50%, nút bật lại. Lượt 3: dấu=1, báo dữ kiện không hợp lệ và không giữ báo cáo cũ như kết quả hợp lệ của lượt này, nút bật lại. Lượt 4: dấu=1, kết quả 3/12 bài — 25%, nút bật lại. Module đã được đánh giá ở lần dùng đầu; kiểm tra dữ liệu nằm trong hàm được gọi từng lượt, còn finally mở lại nút kể cả khi hàm ném lỗi.
4. A là phản hồi sai kiểu/nội dung: đọc Response, Content-Type và URL; sửa route hoặc đường dẫn để trả JavaScript thật. B là lỗi đồ thị: đọc thông báo import và request dependency; sửa tên file/cạnh import hoặc bổ sung đúng tài nguyên ở đường đã quy định. C là lỗi hợp đồng ứng dụng: import và dấu đánh giá có thể đã thành công; kiểm tra dữ kiện và đưa completed về khoảng 0..total, không chỉnh link. Mỗi sửa đổi ứng với bằng chứng của chính ca đó.
5. Mỗi bản bắt đầu ở lần điều hướng mới. Giữ hoặc ghi rõ URL/phiên bản mã, trạng thái cache, cấu hình mạng, dữ kiện và quy ước thời điểm submit; không xóa buffer để giả lập tài liệu mới. Trước bấm, so thời điểm request đúng URL và số dấu report=0. Sau bấm, kiểm tra import/kết quả 3/12 và dấu report=1; ghi cả khoảng đo nếu so độ trễ. Với link sai, request ./unused/report.js là đường chuẩn bị khác; import đúng ./report.js vẫn phải được kiểm tra và xử lý bình thường, không coi lỗi link là đủ để kết luận tính năng thất bại. Một lượt chỉ minh họa cơ chế và số đo của điều kiện ấy, chưa chứng minh phần trăm cải thiện ổn định.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao log nằm trong hàm renderReport không thể dùng một mình để đếm số lần đánh giá module?
2. Sự kiện load của link có chờ mọi dependency và xác nhận tính năng sẵn sàng không?
3. Một import xảy ra khi preload còn đang tải: có được phép giả định Promise hoàn tất ngay không?
4. Tại sao xóa Resource Timing không biến lượt import sau thành lượt dùng đầu của module?
5. Nếu transferSize là 0, còn thiếu loại bằng chứng nào trước khi kết luận report đã được đánh giá và hiển thị đúng?
6. Nếu hai đường dùng cùng URL nhưng ở hai iframe riêng, có nên cộng số dấu rồi khẳng định module bị đánh giá lặp trong một tài liệu không?

<details>
<summary>Đáp án gợi ý cho câu hỏi tự kiểm tra</summary>

1. Hàm export có thể được gọi nhiều lần sau một lần đánh giá. Đặt dấu tại cấp module để theo dõi đánh giá và giữ log hàm để theo dõi hành vi riêng.
2. Không. Sự kiện dành cho tài nguyên gốc không đợi mọi dependency và không kiểm tra dữ liệu/hành vi ứng dụng. Điểm dùng vẫn phải chờ và xử lý lỗi import, rồi kiểm tra kết quả.
3. Không. Import vẫn có thể chờ module, dependency và đánh giá. Preload là chuẩn bị sớm chứ không tạo bảo đảm thời gian hoàn tất cho mọi lần gọi.
4. Timing buffer lưu bằng chứng đo, module map lưu trạng thái module. Xóa một loại không xóa loại còn lại; dùng điều hướng mới khi cần bối cảnh lượt đầu.
5. Cần dấu cấp module hoặc breakpoint cho đánh giá và phép kiểm tra DOM với dữ kiện cụ thể cho hành vi. Một trường đo tài nguyên không trả lời thay cả hai câu hỏi ấy.
6. Không. Mỗi tài liệu có bối cảnh riêng; phải nhóm bằng chứng theo tài liệu/context và URL trước khi diễn giải. Cùng chuỗi URL không hợp nhất module map giữa hai iframe.

</details>

## Checklist nghiệm thu

- [ ] Link tải trước được khai báo trước lúc dùng và hướng tới đúng URL tuyệt đối mà import chọn.
- [ ] Dữ kiện đối chứng không có base, query hoặc import map thay đổi ngầm giữa các lượt.
- [ ] Response của root và dependency là đúng mã, MIME và đường dẫn đã quy định.
- [ ] Không có static import hay đường dùng khác đánh giá tính năng trước thao tác cần quan sát.
- [ ] Dấu đếm đánh giá được đặt ở cấp module; log gọi hàm được ghi riêng.
- [ ] Lượt đầu 3/12 tạo 25%; lượt dùng lại 6/12 tạo 50% và không tăng dấu đánh giá.
- [ ] Dữ kiện 13/12 đi vào nhánh lỗi ứng dụng, nút được mở lại và không hiển thị kết quả cũ như thành công.
- [ ] Lỗi URL tải trước được theo dõi riêng; đường import đúng vẫn có xử lý thành công/thất bại tại điểm dùng.
- [ ] Mỗi phép thử lượt đầu dùng điều hướng mới, ghi trạng thái cache và cấu hình mạng.
- [ ] Kết luận đo phân biệt thời gian tài nguyên, khoảng import và kết quả giao diện; không suy cải thiện cố định từ một lượt.

## Ghi nhớ

Network trả lời về yêu cầu tài nguyên; dấu hoặc breakpoint trong module trả lời về đánh giá; kiểm thử DOM trả lời về kết quả tính năng. Khi dùng modulepreload, giữ ba loại bằng chứng ấy riêng biệt. Chỉ tải trước những phần có cơ sở sẽ được dùng, bảo toàn đường sử dụng và xử lý lỗi bình thường, rồi đo trong điều kiện có thể lặp lại.

## Tài liệu tham khảo

- [HTML Standard: Link type modulepreload](https://html.spec.whatwg.org/multipage/links.html#link-type-modulepreload) — tra cách chuẩn bị module, khác biệt với preload và giới hạn của sự kiện link.
- [HTML Standard: Module map](https://html.spec.whatwg.org/multipage/webappapis.html#module-map) — tra danh tính theo URL và loại module, cùng phạm vi tái sử dụng trong tài liệu.
- [HTML Standard: The script element](https://html.spec.whatwg.org/multipage/scripting.html#the-script-element) — đối chiếu đường sử dụng module qua thẻ script và thuộc tính liên quan.
- [Chrome DevTools: Network features reference](https://developer.chrome.com/docs/devtools/network/reference) — tìm công cụ kiểm tra request, initiator, timing và cache trong Network.
- [W3C Resource Timing](https://www.w3.org/TR/resource-timing/) — tra ý nghĩa và giới hạn quan sát của các trường đo tài nguyên; đây là đặc tả đang được phát triển.
