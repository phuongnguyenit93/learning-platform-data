# Thu thập screenshot, video, trace và browser console

Khi kiểm thử giao diện thất bại, một thông báo như “element not found” hoặc “expected text but was empty” thường chưa đủ để giải thích điều gì đã xảy ra trên trình duyệt. Trang có thể chưa tải xong, request API bị lỗi, JavaScript phát sinh exception, layout thay đổi theo viewport hoặc thao tác trước đó đã đưa ứng dụng vào trạng thái khác dự kiến. Nếu chỉ lưu kết quả pass/fail, người điều tra phải cố tái hiện lỗi trong một môi trường có thể đã thay đổi.

**Screenshot, video, trace và browser console** là các loại bằng chứng bổ sung cho nhau. Screenshot cho biết giao diện tại một thời điểm. Video thể hiện diễn tiến của phiên tương tác. Trace ghi lại chuỗi hành động và các sự kiện liên quan như DOM snapshot, network request hoặc thời gian thực thi. Browser console lưu thông báo JavaScript, warning và error. Khi được gắn với cùng test ID, run ID và correlation ID, các bằng chứng này giúp nhóm xác định lỗi nằm ở giao diện, ứng dụng, API hay môi trường.

Bài học này hướng dẫn cách chọn loại bằng chứng, thu thập đúng thời điểm, tích hợp capture vào automation, lưu artifact trong CI/CD và bảo vệ dữ liệu nhạy cảm. Mục tiêu là tạo ra bộ bằng chứng đủ để hiểu và tái lập lỗi mà không làm tăng chi phí lưu trữ hoặc rò rỉ thông tin từ phiên trình duyệt.

Sau bài học, người học có thể:

- Phân biệt screenshot, video, browser trace, network log và distributed trace.
- Chọn thời điểm và phạm vi capture phù hợp với loại lỗi UI.
- Thu thập screenshot viewport, full-page và element-level.
- Ghi video phiên browser và bảo đảm file được flush trước khi upload.
- Dùng Playwright trace, HAR và browser event listener.
- Thu thập browser console, page error, request failure và HTTP response lỗi.
- Tích hợp capture vào teardown, test hook và CI artifact.
- Gắn metadata, test ID, attempt và correlation ID vào bằng chứng.
- Che dữ liệu nhạy cảm, kiểm soát quyền truy cập và retention.
- Kiểm tra tính đầy đủ của artifact trước khi đóng defect.

## 1. Vai trò của từng loại bằng chứng

Không có một loại artifact nào trả lời được mọi câu hỏi. Chọn bằng chứng dựa trên điều cần điều tra.

| Loại bằng chứng | Cho biết điều gì? | Hữu ích khi |
|---|---|---|
| Screenshot | Trạng thái giao diện tại một thời điểm | Sai layout, nội dung, trạng thái nút, modal hoặc validation |
| Video | Diễn tiến thao tác và phản hồi theo thời gian | Race condition, animation, thao tác sai thứ tự, lỗi chỉ xuất hiện thoáng qua |
| Browser trace | Chuỗi action, snapshot, timing và sự kiện trình duyệt | Locator timeout, navigation, request chậm, DOM thay đổi |
| HAR/network log | Request/response, status, timing và header được ghi nhận | API lỗi, redirect, timeout, payload hoặc dependency |
| Browser console | JavaScript log, warning và exception | Lỗi script, promise rejection, resource load hoặc framework error |
| Performance trace | Main-thread activity, rendering, scripting và timing | UI chậm, long task, layout shift hoặc jank |
| Distributed trace | Request xuyên qua gateway, service và dependency | API hoặc backend chậm/lỗi sau thao tác UI |

### 1.1. Screenshot là ảnh chụp trạng thái

Screenshot có thể chứng minh trang đang hiển thị gì tại thời điểm capture, nhưng không cho biết các bước trước đó. Một screenshot sau khi test fail có thể không còn giữ trạng thái gây lỗi nếu ứng dụng đã chuyển trang hoặc tự đóng thông báo.

Nên chụp ngay tại điểm lỗi hoặc khi điều kiện quan trọng được quan sát. Với lỗi liên quan layout, ghi thêm viewport, device scale factor, browser và kích thước cửa sổ.

### 1.2. Video thể hiện trình tự

Video giúp người xem biết thao tác nào xảy ra trước, UI phản hồi ra sao và lỗi xuất hiện trong khoảng thời gian nào. Video không thay thế log vì khó tìm chính xác request nào lỗi, stack trace nào phát sinh hoặc selector nào timeout.

Video có thể bị cắt, nén hoặc không ghi được một số nội dung do browser/runner. Cần xác minh video tồn tại, có thể phát và bao phủ đúng khoảng thời gian.

### 1.3. Trace cho biết các sự kiện chi tiết

Trace thường chứa timeline, action, snapshot, network activity và metadata. Ví dụ Playwright Trace Viewer cho phép xem từng action, DOM snapshot trước/sau, screenshot liên quan và request/response được ghi nhận.

Trace không đồng nghĩa với distributed trace. Browser trace tập trung vào hoạt động trong phiên automation; distributed trace theo dõi request qua các service backend. Hai loại có thể liên kết bằng trace ID hoặc correlation ID nếu ứng dụng truyền context.

### 1.4. Browser console cho biết lỗi phía client

Console có thể chứa:

- Error do JavaScript.
- Unhandled promise rejection.
- Warning của framework hoặc thư viện.
- Lỗi tải script, font hoặc stylesheet.
- Cảnh báo CORS hoặc mixed content.
- Thông tin debug được ứng dụng ghi ra.

Console không nhất thiết chứa mọi lỗi network. Một request HTTP 500 có thể không tạo console error nếu ứng dụng xử lý response bình thường. Vì vậy, nên ghi cả response status và request failure.

## 2. Xác định mục tiêu capture trước khi chạy test

Trước khi bật mọi cơ chế recording, hãy xác định câu hỏi điều tra.

| Triệu chứng | Bằng chứng ưu tiên | Bằng chứng bổ sung |
|---|---|---|
| Element không tìm thấy | Screenshot, trace và DOM snapshot | Console, network |
| Layout sai hoặc lệch | Screenshot viewport/full-page | Browser version, viewport, video |
| Nút bấm không phản hồi | Video, trace, console | Request/response |
| Trang trắng hoặc crash | Screenshot, page error, console | Trace, network |
| API trả lỗi | Network log/HAR và response | Console, distributed trace |
| Trang tải chậm | Trace timing, performance trace | Network log, video |
| Lỗi chỉ xảy ra ngẫu nhiên | Video, trace, console theo attempt | Run metadata, environment |
| Kết quả khác giữa browser | Screenshot và browser metadata | Trace, viewport, font |
| Job nền không cập nhật UI | Video, trace, polling/network | Job ID, backend trace |

Không cần capture tất cả loại artifact cho mọi test. Một test unit/component không mở browser không cần video. Một lỗi visual có thể cần screenshot và viewport hơn là HAR đầy đủ.

### 2.1. Capture theo mức độ

Có thể tổ chức ba mức:

- **Mức cơ bản:** test report, screenshot khi fail và console error.
- **Mức điều tra:** thêm trace, request/response lỗi và video cho test không ổn định.
- **Mức chuyên sâu:** thêm HAR, performance trace và distributed trace cho lỗi liên quan timing hoặc nhiều service.

Bật recording nặng cho toàn bộ suite có thể làm tăng thời gian chạy, dung lượng artifact và nguy cơ lưu dữ liệu nhạy cảm. Hãy bắt đầu với capture on failure hoặc on retry, sau đó mở rộng khi có lý do.

## 3. Thiết kế quy ước lưu artifact

Artifact cần được nhận diện mà không phải mở từng file để đoán nó thuộc test nào.

### 3.1. Cấu trúc thư mục

Một cấu trúc tham khảo:

~~~text
artifacts/
  run-2026-12-11-1842/
    checkout/
      test-create-order/
        attempt-1/
          screenshot-failure.png
          video.webm
          trace.zip
          browser-console.json
          network-errors.json
          metadata.json
          test-result.xml
~~~

Tên thư mục cần chứa run ID, test ID và attempt. Không đưa email, tên khách hàng, token hoặc dữ liệu cá nhân vào tên file.

### 3.2. Metadata tối thiểu

Mỗi nhóm artifact nên đi cùng metadata:

| Trường | Mục đích |
|---|---|
| run_id | Nhận diện lần chạy CI hoặc local |
| test_id | Nhận diện test case |
| attempt | Phân biệt lần chạy lại |
| timestamp | Thời điểm capture và timezone |
| commit/build | Phiên bản mã nguồn được kiểm thử |
| browser/version | Phiên bản browser và engine |
| operating_system | Runner OS và kiến trúc |
| viewport | Chiều rộng, chiều cao và device scale factor |
| locale/timezone | Ngữ cảnh định dạng và thời gian |
| environment | Môi trường test, không chứa secret |
| test_data_ref | Mã fixture hoặc namespace đã làm sạch |
| correlation_id | Nối browser request với backend log |
| artifact_refs | Đường dẫn screenshot, video, trace và log |

### 3.3. Metadata manifest mẫu

~~~json
{
  "run_id": "UI-CI-1842",
  "test_id": "checkout.create-order",
  "attempt": 1,
  "commit": "7f3a2c1",
  "browser": {
    "name": "Chromium",
    "version": "recorded-by-runner"
  },
  "viewport": {
    "width": 1440,
    "height": 900,
    "device_scale_factor": 1
  },
  "environment": "staging-test",
  "correlation_id": "corr-ui-1842",
  "artifacts": {
    "screenshot": "screenshot-failure.png",
    "video": "video.webm",
    "trace": "trace.zip",
    "console": "browser-console.json"
  }
}
~~~

Đây là định dạng minh họa. Trong run thật, các giá trị browser/version, commit, timestamp và artifact reference phải lấy từ runner. Không ghi cookie, authorization header hoặc storage state vào manifest.

## 4. Thu thập screenshot đúng thời điểm

### 4.1. Screenshot viewport

Viewport screenshot ghi phần đang hiển thị trong vùng nội dung browser. Đây thường là bằng chứng tốt cho lỗi vị trí nút, modal, toast, validation message hoặc trạng thái màn hình tại điểm fail.

Với Playwright:

~~~javascript
await page.screenshot({
  path: "artifacts/screenshot-failure.png"
});
~~~

Screenshot mặc định chụp viewport. Hãy lưu thêm viewport dimensions để người xem hiểu kích thước khung hiển thị.

### 4.2. Full-page screenshot

Full-page screenshot chụp toàn bộ chiều dài trang, hữu ích cho lỗi bố cục dài, nội dung bị thiếu hoặc section bị đẩy lệch.

~~~javascript
await page.screenshot({
  path: "artifacts/full-page.png",
  fullPage: true
});
~~~

Full-page capture có thể tạo ảnh rất lớn và không phải lúc nào cũng phản ánh chính xác nội dung lazy-loaded nằm ngoài viewport. Nếu trang tải nội dung theo scroll, cần cuộn hoặc kích hoạt tải nội dung trước khi chụp.

### 4.3. Screenshot của element

Element screenshot giúp tập trung vào một component như form, bảng, modal hoặc card:

~~~javascript
await page.locator("[data-testid='checkout-summary']")
  .screenshot({ path: "artifacts/checkout-summary.png" });
~~~

Trước khi chụp, xác minh element tồn tại và ở trạng thái có thể chụp. Nếu locator timeout, chính timeout đó là bằng chứng; không nên chỉ bắt exception rồi bỏ qua screenshot mà không lưu trạng thái trang hiện tại.

### 4.4. Screenshot trong Selenium

Selenium WebDriver hỗ trợ screenshot qua TakesScreenshot:

~~~java
File screenshot = ((TakesScreenshot) driver)
    .getScreenshotAs(OutputType.FILE);

Files.copy(
    screenshot.toPath(),
    Path.of("artifacts", "screenshot-failure.png"),
    StandardCopyOption.REPLACE_EXISTING
);
~~~

Cần import các lớp `File`, `Files`, `Path`, `StandardCopyOption`, `TakesScreenshot` và `OutputType` theo project. Driver phải còn sống tại thời điểm capture; chụp sau `driver.quit()` sẽ không thực hiện được.

Screenshot WebDriver thông thường là ảnh viewport. Full-page screenshot không được chuẩn hóa đồng nhất giữa mọi browser/driver. Nếu cần full-page, dùng API riêng của browser hoặc giải pháp đã được kiểm chứng trong môi trường dự án và ghi rõ cách capture.

### 4.5. Che vùng nhạy cảm

Screenshot có thể chứa tên, email, địa chỉ, số điện thoại, dữ liệu thanh toán hoặc thông tin nội bộ. Cần dùng test data giả lập và che vùng nhạy cảm trước khi lưu/chia sẻ.

Playwright hỗ trợ mask locator trong screenshot:

~~~javascript
await page.screenshot({
  path: "artifacts/screenshot-safe.png",
  fullPage: true,
  mask: [
    page.locator("[data-testid='customer-email']"),
    page.locator("[data-testid='payment-reference']")
  ]
});
~~~

Mask chỉ áp dụng cho vùng được xác định. Nếu locator không tìm thấy hoặc nội dung nằm trong canvas/video, cần có biện pháp khác. Không coi mask là bảo đảm tuyệt đối; review artifact trước khi phát hành cho người không có quyền truy cập dữ liệu.

### 4.6. Khi nào nên chụp?

Nên capture:

- Ngay khi assertion thất bại.
- Trước khi teardown đóng browser hoặc chuyển trang.
- Khi phát hiện trạng thái bất thường có thể biến mất.
- Trước và sau một thao tác quan trọng nếu cần so sánh.
- Khi test retry để phân biệt attempt đầu và attempt sau.

Không chụp quá dày nếu không có mục tiêu rõ ràng. Có thể chụp một ảnh trước thao tác, một ảnh sau thao tác và một ảnh tại điểm lỗi.

## 5. Ghi video phiên browser

### 5.1. Khi video hữu ích

Video đặc biệt hữu ích với:

- Animation hoặc transition bị treo.
- Click xảy ra trước khi overlay biến mất.
- UI cập nhật chậm hoặc nhấp nháy.
- Test bị race condition.
- Lỗi phụ thuộc thứ tự thao tác.
- Một toast hoặc dialog chỉ xuất hiện trong thời gian ngắn.

Video cần đi cùng trace hoặc console khi cần biết nguyên nhân kỹ thuật. Video chỉ thể hiện điều người dùng nhìn thấy.

### 5.2. Ghi video bằng Playwright

Có thể bật video khi tạo browser context:

~~~javascript
const context = await browser.newContext({
  recordVideo: {
    dir: "artifacts/videos"
  }
});

const page = await context.newPage();

try {
  await page.goto(baseUrl);
  await runScenario(page);
} finally {
  await context.close();
}
~~~

Đóng context là bước quan trọng để hoàn tất và ghi file video. Nếu chỉ đóng page hoặc process kết thúc bất thường, video có thể không được flush đầy đủ. Lưu đường dẫn artifact do runner cung cấp hoặc lấy từ video object theo API của phiên bản Playwright đang dùng.

### 5.3. Chỉ giữ video khi fail

Với Playwright Test, có thể cấu hình video chỉ giữ khi test thất bại:

~~~javascript
// playwright.config.js
export default {
  use: {
    video: "retain-on-failure",
    screenshot: "only-on-failure",
    trace: "retain-on-failure"
  }
};
~~~

Tên chế độ cần tương thích với phiên bản Playwright Test của dự án. Nếu đang dùng runner khác hoặc Playwright Library trực tiếp, cơ chế ghi và giữ video cần được quản lý trong code/hook riêng.

### 5.4. Ghi metadata cho video

Nên lưu cùng video:

- Test ID và attempt.
- Browser/version.
- Viewport và device scale factor.
- Timestamp bắt đầu/kết thúc.
- Thời lượng video.
- Thời điểm lỗi nếu có.
- Trace/screenshot cùng attempt.
- Correlation ID.

Không dùng timestamp trong tên file làm dữ liệu duy nhất để liên kết vì độ chính xác thời gian và timezone có thể khác giữa runner.

## 6. Thu thập Playwright trace

### 6.1. Trace ghi lại điều gì?

Playwright Trace Viewer có thể cung cấp:

- Danh sách action đã thực thi.
- Thời gian bắt đầu/kết thúc action.
- Snapshot DOM trước/sau thao tác.
- Screenshot theo timeline nếu bật.
- Request/response network.
- Console message và page error.
- Source hoặc call location trong một số cấu hình.

Trace giúp trả lời câu hỏi “test đã làm gì trước khi fail?” và “trình duyệt thấy trạng thái nào tại thời điểm đó?”.

### 6.2. Bắt đầu và kết thúc trace bằng Playwright Library

~~~javascript
await context.tracing.start({
  screenshots: true,
  snapshots: true,
  sources: true
});

try {
  await runScenario(page);
} finally {
  await context.tracing.stop({
    path: "artifacts/trace.zip"
  });
}
~~~

Cần gọi `tracing.stop()` trước khi đóng browser context. Nếu test runner đã quản lý trace tự động, không nên khởi động thêm một trace thủ công trùng lặp nếu chưa có lý do.

### 6.3. Trace theo cấu hình Playwright Test

Trong Playwright Test, cấu hình trace có thể được đặt ở `use`:

~~~javascript
export default {
  use: {
    trace: "retain-on-failure"
  }
};
~~~

Một lựa chọn khác là `on-first-retry`, giúp giữ trace ở lần retry đầu tiên. Cách chọn phụ thuộc mục tiêu:

- `on`: ghi mọi lần chạy, dung lượng lớn.
- `on-first-retry`: ghi lần retry đầu để điều tra flaky test.
- `retain-on-failure`: giữ trace của test thất bại.
- `off`: không ghi trace.

Kiểm tra giá trị được hỗ trợ trong phiên bản runner hiện tại trước khi thay đổi cấu hình.

### 6.4. Mở và đọc trace

Trace ZIP có thể được mở bằng Playwright Trace Viewer. Khi phân tích:

1. Chọn test và attempt tương ứng.
2. Xem action timeline để xác định thao tác cuối trước lỗi.
3. Mở snapshot trước và sau action.
4. Kiểm tra locator, selector và trạng thái element.
5. Xem request/response liên quan.
6. Đối chiếu console message và page error.
7. Ghi nhận timing, timeout và correlation ID.

Không chỉ gửi file trace cho người khác mà không ghi test ID, attempt và lý do capture.

### 6.5. Trace không thay thế distributed trace

Browser trace có thể cho biết request URL, timing và status. Nó không nhất thiết cho biết service nội bộ nào chậm hoặc transaction backend bị rollback. Nếu cần truy vết backend, truyền trace context theo chuẩn đang dùng, ví dụ W3C Trace Context với `traceparent`, rồi liên kết browser evidence với distributed tracing platform.

## 7. Thu thập HAR và network evidence

### 7.1. HAR là gì?

HAR (HTTP Archive) là định dạng ghi lại các HTTP request và response theo cấu trúc, thường gồm URL, method, status, header, timing và thông tin nội dung tùy cấu hình.

HAR hữu ích khi điều tra:

- API trả 4xx/5xx.
- Request bị redirect.
- CORS hoặc preflight thất bại.
- Request timeout hoặc bị cancel.
- Payload khác expected.
- Response chậm hoặc thiếu header.

HAR không thay thế browser console hoặc video. Nó tập trung vào network exchange.

### 7.2. Ghi HAR với Playwright

Playwright BrowserContext hỗ trợ ghi HAR khi tạo context:

~~~javascript
const context = await browser.newContext({
  recordHar: {
    path: "artifacts/network.har",
    mode: "full",
    content: "omit"
  }
});

try {
  const page = await context.newPage();
  await runScenario(page);
} finally {
  await context.close();
}
~~~

Đóng context để hoàn tất việc ghi HAR. Các tùy chọn `mode` và `content` cần tương thích với phiên bản Playwright đang dùng. Nếu không cần body, cân nhắc cấu hình loại bỏ nội dung để giảm dung lượng và rủi ro dữ liệu.

### 7.3. Ghi request và response lỗi bằng event listener

Có thể thu thập network error ngay trong test:

~~~javascript
const networkErrors = [];

page.on("requestfailed", request => {
  networkErrors.push({
    type: "requestfailed",
    method: request.method(),
    url: request.url(),
    failure: request.failure()
  });
});

page.on("response", response => {
  if (response.status() >= 400) {
    networkErrors.push({
      type: "http-error",
      status: response.status(),
      method: response.request().method(),
      url: response.url()
    });
  }
});
~~~

Request bị fail ở tầng network khác với HTTP response 500. Một request 500 vẫn có response; `requestfailed` thường biểu thị không nhận được response hoàn chỉnh hoặc request bị hủy/lỗi network. Nên phân biệt hai loại trong report.

### 7.4. CORS và preflight

Khi browser gọi cross-origin API, request OPTIONS preflight có thể được gửi trước request chính. Nếu preflight thất bại, request nghiệp vụ có thể không được gửi. Network evidence cần giữ OPTIONS và response headers liên quan như Access-Control-Allow-Origin, Access-Control-Allow-Methods và Access-Control-Allow-Headers.

Không chỉ nhìn request POST bị thiếu rồi kết luận frontend không gọi API; cần xem preflight và console CORS error.

### 7.5. Rủi ro của HAR

HAR có thể chứa:

- Cookie và session identifier.
- Authorization header.
- Request/response body.
- URL có query parameter nhạy cảm.
- Dữ liệu cá nhân hoặc thông tin nghiệp vụ.
- Response chứa thông tin nội bộ.

Không lưu HAR đầy đủ vào artifact công khai. Hãy lọc hoặc loại bỏ nội dung nhạy cảm, giới hạn quyền truy cập và retention.

## 8. Thu thập browser console và JavaScript errors

### 8.1. Phân loại console message

Browser console có thể ghi các loại:

- `log`: thông tin debug.
- `info`: thông tin.
- `warning`: cảnh báo.
- `error`: lỗi.
- `debug`: thông tin chi tiết phụ thuộc browser.

Không coi mọi warning là defect. Phân loại theo mức độ, nguồn phát sinh và ảnh hưởng tới hành vi test. Một số warning có thể đến từ extension, browser policy hoặc thư viện bên thứ ba.

### 8.2. Thu thập console bằng Playwright

~~~javascript
const consoleMessages = [];
const pageErrors = [];

page.on("console", message => {
  consoleMessages.push({
    type: message.type(),
    text: message.text(),
    location: message.location()
  });
});

page.on("pageerror", error => {
  pageErrors.push({
    name: error.name,
    message: error.message,
    stack: error.stack
  });
});
~~~

`console` event thu thập message được ghi trong browser console. `pageerror` thu thập exception không được xử lý ở page. Hai loại này bổ sung cho nhau.

### 8.3. Thu thập console bằng Selenium

Với ChromeDriver, có thể bật browser logging qua capability:

~~~java
LoggingPreferences logging = new LoggingPreferences();
logging.enable(LogType.BROWSER, Level.ALL);

ChromeOptions options = new ChromeOptions();
options.setCapability("goog:loggingPrefs", logging);

WebDriver driver = new ChromeDriver(options);

try {
    // Thực thi test.
    LogEntries entries = driver.manage().logs().get(LogType.BROWSER);
    for (LogEntry entry : entries) {
        System.out.println(entry.getLevel() + ": " + entry.getMessage());
    }
} finally {
    driver.quit();
}
~~~

Ví dụ này dành cho cấu hình ChromeDriver hỗ trợ browser log. Khả năng và cách bật log khác nhau giữa browser/driver; với Selenium Grid hoặc WebDriver BiDi, cần xác minh capability được hỗ trợ ở phiên bản đang dùng.

Nên ghi log vào artifact có cấu trúc thay vì chỉ in ra console của test runner. Khi có thể, lưu timestamp, level, source URL và message.

### 8.4. Phân biệt console error với request failure

Ví dụ:

- JavaScript gọi fetch() và nhận HTTP 500 nhưng xử lý response: có thể có network response lỗi mà không có console error.
- Script tải về bị 404: có thể xuất hiện network error và console message.
- Promise rejection không được bắt: có thể phát page error hoặc unhandled rejection.
- Request bị chặn bởi CORS: có thể có request failure và console message tương ứng.

Để phân tích đầy đủ, thu thập console, page error và network event song song.

### 8.5. Giới hạn log

Console có thể rất lớn. Có thể giới hạn theo:

- Chỉ giữ warning/error.
- Chỉ giữ message từ origin của ứng dụng.
- Giữ N message gần nhất trước khi fail.
- Giới hạn kích thước mỗi message.
- Bỏ qua message đã được phân loại là noise theo policy.

Không lọc quá sớm tới mức bỏ mất lỗi quan trọng. Khi điều tra flaky test, nên giữ đủ timeline trước và sau điểm lỗi.

## 9. Kết hợp screenshot, video, trace và console

Bằng chứng mạnh nhất thường là nhiều loại artifact cùng attempt, được liên kết bằng metadata.

### 9.1. Một ví dụ chuỗi lỗi

Giả sử test nhấn nút “Tạo đơn” nhưng không thấy trang xác nhận:

1. Screenshot cho thấy spinner vẫn quay.
2. Video cho thấy click đã được thực hiện và spinner không dừng.
3. Trace cho thấy request POST /orders mất 15 giây rồi timeout.
4. Network log cho thấy request không nhận response.
5. Console không có JavaScript exception.
6. Correlation ID giúp nhóm backend tìm request trong gateway log.

Từ các bằng chứng này, nhóm có thể tập trung vào network/backend latency thay vì sửa locator hoặc CSS.

### 9.2. Timeline chung

Một manifest có thể ghi các mốc:

| Thời điểm | Sự kiện | Artifact |
|---|---|---|
| T0 | Mở trang checkout | Trace |
| T1 | Click Create order | Video/trace |
| T2 | Gửi POST /orders | HAR/network |
| T3 | Request timeout | Network log |
| T4 | Assertion timeout | Test report |
| T5 | Screenshot tại điểm fail | Screenshot |
| T6 | Thu thập console và flush video | Console/video |

Timestamp nên thống nhất timezone hoặc lưu dạng ISO 8601 có offset. Khi so sánh browser log với backend log, cần biết clock skew giữa các máy.

### 9.3. Không gộp artifact của nhiều attempt

Nếu test chạy retry, mỗi attempt phải có thư mục riêng. Không ghi đè screenshot hoặc trace của lần fail đầu bằng artifact của lần retry pass. Việc giữ riêng attempt giúp xác định test flaky và so sánh điều kiện.

## 10. Tích hợp capture vào vòng đời test

### 10.1. Capture trước khi đóng browser

Screenshot, console log và trace cần được thu thập khi page/context còn hoạt động. Video và HAR thường cần đóng context để flush file. Do đó, thứ tự teardown rất quan trọng:

1. Nhận biết test fail hoặc cần capture.
2. Chụp screenshot.
3. Ghi console/network snapshot.
4. Dừng trace và lưu file.
5. Đóng context để flush video/HAR.
6. Xác minh artifact tồn tại và có kích thước hợp lệ.
7. Upload artifact.
8. Đóng browser/process.

Nếu đóng browser trước khi chụp, evidence có thể mất. Nếu không đóng context đúng cách, video/HAR có thể chưa hoàn chỉnh.

### 10.2. Capture khi assertion thất bại

Có thể dùng try/catch/finally trong test hoặc hook của framework:

~~~javascript
try {
  await runScenario(page);
  await assertExpectedState(page);
} catch (error) {
  await page.screenshot({
    path: "artifacts/screenshot-failure.png",
    fullPage: true
  });
  throw error;
} finally {
  await context.close();
}
~~~

Ví dụ rút gọn. Trong thực tế, nếu screenshot capture cũng lỗi, cần giữ exception gốc của test và ghi riêng lỗi capture. Không để lỗi phụ khi lưu artifact che mất nguyên nhân test fail.

### 10.3. JUnit và Selenium

Với JUnit 5, có thể tích hợp capture trong extension hoặc `TestWatcher`. Cần thiết kế để extension có quyền truy cập driver/page của test và capture trước khi driver bị quit.

Một cách đơn giản là giữ driver trong test context, chụp khi catch exception, rồi mới teardown:

~~~java
try {
    checkoutPage.submitOrder();
    checkoutPage.assertConfirmation();
} catch (AssertionError | RuntimeException failure) {
    captureScreenshot(driver, artifactPath);
    captureBrowserLogs(driver, artifactPath);
    throw failure;
} finally {
    driver.quit();
}
~~~

Đây là ví dụ khái niệm. Nếu captureScreenshot hoặc captureBrowserLogs ném lỗi, cần bắt riêng để không thay thế exception gốc. Với suite lớn, nên gom logic vào extension/hook dùng chung thay vì lặp lại trong từng test.

### 10.4. Không capture trùng lặp vô ích

Nếu framework đã tự lưu screenshot, video và trace khi fail, hook riêng có thể tạo artifact trùng hoặc làm tăng thời gian teardown. Xác định một nơi chịu trách nhiệm chính cho từng loại evidence.

## 11. Tích hợp vào CI/CD

### 11.1. Capture theo failure/retry policy

Một policy thường dùng:

- Screenshot: chỉ khi fail.
- Video: giữ khi fail.
- Trace: ghi ở retry đầu hoặc giữ khi fail.
- Console: luôn thu thập error/warning, giới hạn kích thước.
- Network error: lưu request failure và response 4xx/5xx.
- HAR: bật theo suite hoặc khi điều tra lỗi API.
- Performance trace: chỉ bật cho test hiệu năng.

Policy cần cân bằng khả năng điều tra, thời gian chạy và dung lượng lưu trữ.

### 11.2. Upload artifact ngay cả khi test fail

Pipeline nên upload artifact trong bước luôn chạy, kể cả test command trả exit code khác 0. Nếu upload chỉ chạy sau khi test pass, bằng chứng quan trọng nhất sẽ bị mất.

Ví dụ GitHub Actions:

~~~yaml
- name: Run UI tests
  run: npm test

- name: Upload UI evidence
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: ui-evidence
    path: artifacts/
    if-no-files-found: ignore
    retention-days: 7
~~~

Ví dụ chỉ minh họa cấu trúc. Cần dùng action/version đã được tổ chức phê duyệt và đặt retention theo chính sách nội bộ. Với các hệ CI khác, dùng điều kiện always/when-always tương ứng.

### 11.3. Artifact upload phải giữ trạng thái test

Upload artifact thành công không làm test chuyển thành pass. Pipeline cần lưu riêng:

- Exit code của test.
- Kết quả upload artifact.
- Danh sách artifact được tạo.
- Artifact upload có đầy đủ hay không.
- Link hoặc artifact ID trong report.

Nếu upload thất bại, test vẫn giữ trạng thái fail; ghi thêm lỗi evidence collection để nhóm biết bằng chứng bị thiếu.

### 11.4. Dung lượng và retention

Theo dõi:

- Dung lượng trung bình mỗi test fail.
- Dung lượng theo run và suite.
- Số ngày giữ artifact.
- Số lần download.
- Tỷ lệ artifact hết hạn trước khi defect được xử lý.
- Tỷ lệ artifact bị xóa do policy.

Giữ screenshot thường rẻ hơn video/HAR/trace. Có thể áp dụng retention khác nhau theo loại artifact và mức độ nghiêm trọng.

## 12. Bảo vệ dữ liệu nhạy cảm trong browser evidence

Screenshot, video, trace và HAR có thể lưu nhiều dữ liệu hơn log văn bản thông thường.

### 12.1. Những dữ liệu cần chú ý

- Username, email, địa chỉ và số điện thoại.
- Thông tin thanh toán hoặc đơn hàng.
- Cookie và session identifier.
- Authorization header, access token và refresh token.
- Request/response body chứa dữ liệu cá nhân.
- Query string có token hoặc ID nhạy cảm.
- Nội dung trang quản trị và dữ liệu nội bộ.
- Source code hoặc đường dẫn nội bộ được nhúng trong trace.

### 12.2. Biện pháp giảm rủi ro

- Dùng tài khoản và dữ liệu test giả lập.
- Mask vùng nhạy cảm trên screenshot/video nếu công cụ hỗ trợ.
- Loại bỏ Authorization/Cookie khỏi network artifact.
- Không ghi body nếu không cần.
- Dùng HAR content omit khi đủ cho điều tra.
- Lọc query parameter và header trước khi chia sẻ.
- Giới hạn quyền truy cập artifact theo nhóm.
- Đặt retention và xóa theo policy.
- Không đính kèm trace/HAR vào issue công khai.
- Review artifact trước khi gửi ra ngoài nhóm.

### 12.3. Video khó che dữ liệu hơn screenshot

Mask một vùng trên screenshot không tự động che nội dung đó trong video. Nếu video ghi màn hình chứa dữ liệu nhạy cảm, cần dùng dữ liệu giả lập, che vùng trong quá trình recording hoặc xử lý video trước khi chia sẻ. Không mặc định công cụ record đã loại bỏ dữ liệu nhạy cảm.

### 12.4. Không lưu browser storage state không cần thiết

Playwright storage state có thể chứa cookie và token. Đây là dữ liệu xác thực có thể cho phép truy cập ứng dụng. Chỉ lưu khi thật sự cần cho tái hiện, bảo vệ như secret và đặt thời hạn ngắn. Không upload storage state cùng artifact công khai.

## 13. Đọc và phân tích browser evidence

### 13.1. Phân tích screenshot

Kiểm tra:

- Có đúng trang và đúng trạng thái không?
- Viewport và scale có khớp lần chạy gốc không?
- Có overlay, modal hoặc spinner che element không?
- Text có bị cắt hoặc font fallback không?
- Có lỗi layout do responsive breakpoint?
- Có dữ liệu fixture đúng không?
- Screenshot được chụp trước hay sau khi teardown?

Nếu lỗi visual, so sánh baseline và actual trong cùng browser, viewport, font và device scale factor.

### 13.2. Phân tích video

Tìm:

- Click có xảy ra không?
- Element có bị overlay che không?
- Có navigation hoặc reload bất ngờ không?
- Spinner hoặc skeleton kéo dài bao lâu?
- UI có nhấp nháy hoặc thay đổi kích thước không?
- Có thao tác nào xảy ra ngoài thứ tự không?

Dùng trace để nối khung hình với action và request cụ thể.

### 13.3. Phân tích trace

Tập trung vào action cuối trước failure:

- Locator có tìm được element không?
- Element có visible, enabled và stable không?
- Có navigation đang chờ không?
- Request nào chậm hoặc lỗi?
- Snapshot trước/sau có khác expected?
- Timeout bắt đầu ở bước nào?
- Có page error hoặc console error tương ứng?

Không vội tăng timeout nếu trace cho thấy request bị treo hoặc locator sai. Tăng timeout có thể che triệu chứng mà không xử lý nguyên nhân.

### 13.4. Phân tích console

Phân biệt:

- Lỗi thuộc source của ứng dụng.
- Lỗi từ third-party script.
- Lỗi do extension hoặc browser policy.
- Warning không ảnh hưởng chức năng.
- Lỗi chỉ xảy ra trong test environment.
- Lỗi xuất hiện trước hay sau action gây fail.

Ghi URL/source line và timestamp nếu browser cung cấp. Không coi console error nào cũng là nguyên nhân trực tiếp của test failure.

### 13.5. Phân tích network

Với từng request liên quan:

- Method và URL đã được làm sạch.
- Status code.
- Request/response timing.
- Redirect chain.
- Request failed hay có HTTP response.
- Content-Type và response size.
- Correlation ID.
- Có retry hoặc duplicate request không?

So sánh network timeline với video và backend trace để xác định lỗi phát sinh ở browser, gateway hay service.

## 14. Ví dụ Playwright: thu thập đầy đủ bằng chứng khi fail

Ví dụ sau minh họa một cách tổ chức capture thủ công. Trong dự án thực tế, nên dùng test runner hooks và artifact path riêng theo test ID/attempt.

~~~javascript
import fs from "node:fs/promises";
import path from "node:path";

async function runWithEvidence({ browser, baseUrl, artifactDir }) {
  await fs.mkdir(artifactDir, { recursive: true });

  const context = await browser.newContext({
    recordVideo: { dir: path.join(artifactDir, "videos") },
    recordHar: {
      path: path.join(artifactDir, "network.har"),
      mode: "full",
      content: "omit"
    }
  });

  const page = await context.newPage();
  const consoleMessages = [];
  const pageErrors = [];
  const networkErrors = [];

  page.on("console", message => {
    consoleMessages.push({
      type: message.type(),
      text: message.text(),
      location: message.location()
    });
  });

  page.on("pageerror", error => {
    pageErrors.push({
      name: error.name,
      message: error.message
    });
  });

  page.on("requestfailed", request => {
    networkErrors.push({
      method: request.method(),
      url: request.url(),
      failure: request.failure()
    });
  });

  page.on("response", response => {
    if (response.status() >= 400) {
      networkErrors.push({
        type: "http-error",
        status: response.status(),
        method: response.request().method(),
        url: response.url()
      });
    }
  });

  let failure;
  let traceStarted = false;
  const evidenceErrors = [];

  try {
    await context.tracing.start({
      screenshots: true,
      snapshots: true,
      sources: true
    });
    traceStarted = true;

    await page.goto(baseUrl);
    await page.getByRole("button", { name: "Create order" }).click();
    await page.getByText("Order created").waitFor();
  } catch (error) {
    failure = error;

    try {
      await page.screenshot({
        path: path.join(artifactDir, "screenshot-failure.png"),
        fullPage: true
      });
    } catch (captureError) {
      consoleMessages.push({
        type: "evidence-capture-error",
        text: captureError.message
      });
    }
  } finally {
    if (traceStarted) {
      try {
        await context.tracing.stop({
          path: path.join(artifactDir, "trace.zip")
        });
      } catch (captureError) {
        evidenceErrors.push("trace: " + captureError.message);
      }
    }

    try {
      await fs.writeFile(
        path.join(artifactDir, "browser-console.json"),
        JSON.stringify({ consoleMessages, pageErrors, networkErrors }, null, 2)
      );
    } catch (captureError) {
      evidenceErrors.push("console log: " + captureError.message);
    }

    try {
      await context.close();
    } catch (captureError) {
      evidenceErrors.push("context close: " + captureError.message);
    }
  }

  if (failure) {
    if (evidenceErrors.length > 0) {
      console.error("Evidence collection issues: " + evidenceErrors.join("; "));
    }
    throw failure;
  }

  if (evidenceErrors.length > 0) {
    throw new Error("Evidence collection failed: " + evidenceErrors.join("; "));
  }
}
~~~

Ví dụ này kết hợp video, HAR, screenshot, trace và browser event trong cùng một attempt. Khi triển khai, cần bảo đảm lỗi ghi file/đóng context không che exception gốc, đồng thời lọc URL/message trước khi lưu.

## 15. Ví dụ Selenium: screenshot và browser console khi fail

~~~java
public void captureFailure(WebDriver driver, Path artifactDir) {
    try {
        Files.createDirectories(artifactDir);

        byte[] screenshot = ((TakesScreenshot) driver)
            .getScreenshotAs(OutputType.BYTES);

        Files.write(
            artifactDir.resolve("screenshot-failure.png"),
            screenshot
        );
    } catch (WebDriverException | IOException captureError) {
        System.err.println("Screenshot capture failed: " + captureError.getMessage());
    }

    try {
        LogEntries entries = driver.manage().logs().get(LogType.BROWSER);
        List<String> lines = entries.getAll().stream()
            .map(entry -> entry.getLevel() + ": " + entry.getMessage())
            .toList();

        Files.write(
            artifactDir.resolve("browser-console.txt"),
            lines
        );
    } catch (WebDriverException | IOException captureError) {
        System.err.println("Browser log capture failed: " + captureError.getMessage());
    }
}
~~~

Gọi hàm capture trước khi `driver.quit()`. Cần kiểm tra Java version vì `Stream.toList()` yêu cầu Java 16 trở lên; với Java cũ hơn có thể dùng `Collectors.toList()`. Nếu dùng Selenium Grid, log capability và screenshot behavior có thể phụ thuộc remote driver.

## 16. Bằng chứng cho visual regression

Visual regression so sánh screenshot hiện tại với baseline đã được chấp nhận.

### 16.1. Điều kiện để so sánh có ý nghĩa

Cần kiểm soát:

- Browser engine và version.
- Viewport và device scale factor.
- OS và font rendering.
- Locale/timezone.
- Test data.
- Animation và transition.
- Dynamic timestamp, avatar hoặc quảng cáo.
- Scroll position.
- Loading state.

Nếu môi trường khác nhau, pixel diff có thể báo nhiều khác biệt không liên quan tới defect.

### 16.2. Mask vùng động

Các vùng có dữ liệu thay đổi theo thời gian có thể được mask theo contract, ví dụ avatar ngẫu nhiên hoặc timestamp. Không mask vùng chứa hành vi quan trọng như giá tiền, trạng thái đơn hoặc thông báo lỗi chỉ để làm test pass.

### 16.3. Đọc visual diff

Visual diff thường cho biết:

- Baseline image.
- Actual image.
- Difference image.
- Threshold hoặc tỷ lệ pixel thay đổi.

Cần review bằng mắt và đối chiếu yêu cầu. Một thay đổi nhỏ ở icon có thể vô hại; một thay đổi nhỏ ở nút thanh toán hoặc thông báo xác nhận có thể ảnh hưởng nghiêm trọng.

## 17. Tích hợp vào CI/CD và quản lý artifact

### 17.1. Quy tắc tên file và thư mục

Tên file nên ổn định và dễ tìm:

~~~text
<run-id>/<test-id>/<attempt>/
  screenshot-failure.png
  screenshot-full-page.png
  video.webm
  trace.zip
  network.har
  browser-console.json
  network-errors.json
  metadata.json
~~~

Nếu test ID chứa ký tự không phù hợp với filesystem, chuẩn hóa thành slug an toàn. Giữ test ID gốc trong metadata.

### 17.2. Upload ngay cả khi test fail

Bước upload nên chạy với điều kiện luôn thực thi sau test, kể cả khi test runner trả exit code khác 0. Tách kết quả test khỏi kết quả upload:

| Kết quả test | Upload artifact | Trạng thái cần báo |
|---|---|---|
| Pass | Thành công | Pass |
| Fail | Thành công | Fail, có bằng chứng |
| Fail | Thất bại | Fail, evidence incomplete |
| Pass | Thất bại | Pass test, evidence upload error nếu policy yêu cầu |

Không biến test fail thành pass chỉ vì upload artifact thành công.

### 17.3. Retention theo loại artifact

Có thể đặt retention khác nhau:

- Screenshot: giữ theo thời hạn xử lý defect.
- Video: giữ ngắn hơn nếu dung lượng lớn.
- Trace/HAR: giới hạn quyền truy cập và retention do có thể chứa payload.
- Console summary: giữ lâu hơn nếu đã được lọc.
- Metadata: giữ theo vòng đời defect và audit policy.

Retention phải theo chính sách của tổ chức và quy định dữ liệu. Không giữ mãi artifact có session data hoặc thông tin cá nhân.

### 17.4. Artifact phải liên kết với defect

Defect nên chứa:

- Run ID và attempt.
- Test ID.
- Browser/version và viewport.
- Bước tái hiện.
- Screenshot/video/trace reference.
- Console/network summary.
- Correlation ID.
- Expected và actual.
- Thời điểm lỗi.

Không chỉ dán ảnh vào ticket rồi bỏ metadata; khi cần tái hiện, nhóm phải biết ảnh thuộc lần chạy nào.

## 18. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ chụp screenshot sau khi browser đóng | Không có ảnh hoặc trạng thái đã mất | Capture trước teardown |
| Chỉ lưu ảnh, không lưu test/run ID | Khó liên kết với lần chạy | Dùng manifest và tên artifact ổn định |
| Ghi video nhưng không đóng context | Video chưa flush hoặc bị hỏng | Đóng context và xác minh file |
| Dùng full-page cho mọi test | Artifact lớn, khó xem | Chọn viewport hoặc element screenshot |
| Chỉ thu console, bỏ network | Không thấy HTTP response lỗi | Thu response và request failure |
| Coi requestfailed giống HTTP 500 | Phân tích sai tầng lỗi | Tách network failure và HTTP response |
| Bật HAR đầy đủ trên mọi test | Tốn dung lượng và có thể lộ payload | Bật có mục tiêu, lọc và retention |
| Dùng trace nhưng không giữ attempt | Mất ngữ cảnh retry | Tách thư mục theo attempt |
| Upload artifact chỉ khi pass | Mất bằng chứng của test fail | Dùng điều kiện upload luôn chạy |
| Console log không giới hạn | Artifact quá lớn và nhiễu | Giới hạn, lọc có kiểm soát |
| Không ghi viewport/browser version | Visual diff khó tái lập | Lưu metadata môi trường |
| Chia sẻ trace/HAR công khai | Lộ cookie, token hoặc dữ liệu | Redact và giới hạn quyền truy cập |
| Mask quá rộng | Che mất defect giao diện | Chỉ mask vùng dữ liệu nhạy cảm đã xác định |
| Capture lỗi làm mất exception gốc | Triage sai nguyên nhân | Giữ exception gốc và ghi capture error riêng |

## 19. Quy trình thu thập bằng chứng UI

Có thể áp dụng quy trình sau cho mỗi test UI:

1. **Chuẩn bị metadata:** run ID, test ID, attempt, commit, browser/version, viewport và environment.
2. **Khởi tạo recorder:** console listener, page error, network listener và trace/video/HAR theo policy.
3. **Thực thi test:** giữ correlation ID xuyên suốt request nếu ứng dụng hỗ trợ.
4. **Phát hiện bất thường:** ghi lại action, timestamp và exception gốc.
5. **Capture tại điểm lỗi:** screenshot viewport hoặc full-page phù hợp.
6. **Hoàn tất recorder:** stop trace, close context để flush video/HAR.
7. **Xác minh artifact:** file tồn tại, kích thước hợp lý, mở được và đúng attempt.
8. **Redact:** lọc token, cookie, dữ liệu cá nhân và payload không cần thiết.
9. **Upload:** đính kèm artifact cùng test report ngay cả khi test fail.
10. **Liên kết defect:** ghi expected/actual, run ID, correlation ID và artifact reference.
11. **Review:** kiểm tra bằng chứng có đủ để người khác hiểu và tái hiện lỗi không.
12. **Retention:** giữ hoặc xóa artifact theo policy và vòng đời defect.

## 20. Checklist review screenshot, video, trace và console

### Capture

- [ ] Screenshot được chụp trước khi browser/context đóng.
- [ ] Chọn đúng viewport, full-page hoặc element screenshot.
- [ ] Video bao phủ đúng khoảng thời gian cần điều tra.
- [ ] Trace được start/stop đúng lifecycle.
- [ ] HAR được bật khi cần phân tích network.
- [ ] Console, page error và request failure được phân loại.
- [ ] Artifact được tách riêng theo test ID và attempt.

### Metadata và truy vết

- [ ] Run ID, test ID, attempt và commit được lưu.
- [ ] Browser/version, OS, viewport và device scale factor được lưu.
- [ ] Timestamp có timezone.
- [ ] Correlation ID được liên kết với backend trace nếu có.
- [ ] Artifact reference được ghi trong test report/defect.
- [ ] Expected và actual được mô tả rõ.

### An toàn và vận hành

- [ ] Screenshot/video dùng dữ liệu test phù hợp.
- [ ] HAR/trace không chứa secret hoặc dữ liệu nhạy cảm chưa được lọc.
- [ ] Storage state không bị upload ngoài ý muốn.
- [ ] Artifact có quyền truy cập và retention phù hợp.
- [ ] Upload chạy cả khi test fail.
- [ ] Capture error không che exception gốc.
- [ ] File đã được xác minh tồn tại và có thể đọc.

## 21. Chỉ số vận hành chất lượng UI evidence

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Evidence completeness | Tỷ lệ test fail có đủ artifact theo policy | Phát hiện hook hoặc upload bị thiếu |
| Screenshot capture success | Tỷ lệ screenshot được tạo thành công | Kiểm tra timing và browser lifecycle |
| Trace availability | Tỷ lệ failure có trace đọc được | Đánh giá trace policy và flush |
| Video retention usefulness | Tỷ lệ video được dùng trong điều tra | Điều chỉnh capture scope và retention |
| Console error rate | Số test phát sinh console/page error | Theo dõi lỗi client-side |
| Network failure rate | Tỷ lệ test có request failure hoặc HTTP error | Phát hiện dependency/API instability |
| Artifact upload failure | Tỷ lệ artifact không upload được | Cải thiện CI storage và quyền |
| Time to diagnose UI defect | Thời gian từ failure tới xác định nguyên nhân | Đánh giá chất lượng evidence |
| Sensitive data finding | Số artifact chứa dữ liệu nhạy cảm ngoài policy | Cải thiện redaction và test data |

Không tối ưu số lượng artifact một cách máy móc. Mục tiêu là có đúng bằng chứng cần thiết, đọc được, liên kết được với lần chạy và an toàn để chia sẻ.

## 22. Nguyên tắc vận hành cần ghi nhớ

- Screenshot ghi trạng thái; video ghi diễn tiến; trace ghi timeline và sự kiện; console ghi thông điệp phía client.
- Thu thập bằng chứng trước khi browser/context bị teardown.
- Ghi video/HAR cần đóng context để flush artifact.
- Phân biệt browser trace với distributed trace.
- Thu cả HTTP response lỗi và request failure.
- Gắn run ID, test ID, attempt, browser metadata và correlation ID.
- Tách artifact của từng attempt để bảo toàn lịch sử flaky test.
- Upload bằng chứng kể cả khi test fail.
- Lọc cookie, token, payload và dữ liệu cá nhân trước khi chia sẻ.
- Giữ exception gốc khi capture hoặc upload artifact gặp lỗi.
- Xác minh artifact mở được và đủ ngữ cảnh trước khi đóng defect.

Bằng chứng UI có giá trị khi nó cho thấy trạng thái, trình tự và nguyên nhân liên quan trong cùng một lần chạy. Khi screenshot, video, trace và browser console được thu thập có chủ đích, liên kết bằng metadata và bảo vệ đúng cách, nhóm có thể phân tích lỗi giao diện nhanh hơn, tái hiện chính xác hơn và duy trì test suite đáng tin cậy trong CI/CD.
