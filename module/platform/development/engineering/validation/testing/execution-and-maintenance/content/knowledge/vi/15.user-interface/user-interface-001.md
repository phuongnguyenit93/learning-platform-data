# Chuẩn bị browser, driver, viewport và cấu hình thiết bị

Kiểm thử giao diện tự động chỉ có thể cho kết quả đáng tin cậy khi browser, driver, kích thước vùng hiển thị và cấu hình thiết bị được chuẩn bị nhất quán. Cùng một trang web có thể hiển thị khác nhau giữa Chrome và Firefox, giữa desktop và mobile, hoặc giữa cửa sổ có viewport rộng và cửa sổ có viewport hẹp. Một test pass trên máy cá nhân nhưng fail trong CI có thể xuất phát từ browser version, font, timezone, locale, scale factor, chế độ headless hoặc dữ liệu profile khác nhau.

Chuẩn bị môi trường UI test cần xác định rõ **browser nào được chạy, driver nào điều khiển nó, phiên bản và binary nằm ở đâu, viewport thực tế là bao nhiêu, thiết bị được mô phỏng với những đặc tính nào và session được cô lập ra sao**. Các thông tin này phải được ghi lại cùng test run để khi có lỗi, nhóm có thể tái hiện đúng môi trường.

## 1. Các thành phần của môi trường browser automation

Một phiên browser automation thường có các thành phần sau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Browser | Ứng dụng hiển thị và chạy trang web | Chrome, Firefox, Edge, Safari |
| Browser binary | File thực thi của browser | `chrome`, `firefox`, `msedge` |
| Driver | Thành phần giao tiếp giữa automation client và browser | ChromeDriver, GeckoDriver, EdgeDriver, SafariDriver |
| Automation client | Thư viện điều khiển browser từ test code | Selenium WebDriver |
| Browser session | Phiên làm việc được tạo với capabilities cụ thể | Một session Chrome trên Selenium Grid |
| Viewport | Vùng nội dung trang web có thể nhìn thấy | 1365 × 768 CSS pixels |
| Screen/device profile | Kích thước màn hình, scale factor và đặc tính thiết bị | Desktop, tablet hoặc mobile profile |
| Runtime configuration | Locale, timezone, proxy, certificate, download path và timeout | `vi-VN`, `Asia/Ho_Chi_Minh` |

Browser và driver là hai thành phần khác nhau. Browser thực thi trang web; driver nhận lệnh WebDriver và chuyển chúng tới browser. Selenium client gửi lệnh tới driver hoặc remote endpoint. Nếu browser không khởi động, driver không tương thích hoặc session capabilities bị từ chối, test có thể fail trước khi mở trang.

```mermaid
flowchart LR
    A[Test code] --> B[Selenium WebDriver client]
    B --> C[Driver or Grid endpoint]
    C --> D[Browser process]
    D --> E[Web application]
    F[Browser options and capabilities] --> C
    G[Viewport and device profile] --> D
```

## 2. Chọn browser theo phạm vi cần kiểm thử

Không phải mọi test đều cần chạy trên mọi browser. Chọn browser theo đối tượng người dùng, mức độ rủi ro và ma trận hỗ trợ của sản phẩm.

Ví dụ ma trận:

| Nhóm kiểm thử | Browser gợi ý | Mục tiêu |
| --- | --- | --- |
| Smoke test chính | Browser desktop được hỗ trợ rộng nhất | Xác minh luồng quan trọng sau mỗi build |
| Cross-browser regression | Chrome, Firefox, Edge hoặc Safari theo support matrix | Phát hiện khác biệt rendering và behavior |
| Mobile web | Browser engine và phiên bản mobile mục tiêu | Kiểm tra responsive, touch và navigation |
| Compatibility test | Phiên bản browser tối thiểu và phiên bản hiện hành được hỗ trợ | Phát hiện lỗi do khác biệt phiên bản |
| Accessibility/visual check | Browser và viewport đại diện cho người dùng | Kiểm tra focus, semantics và bố cục |

Danh sách browser phải xuất phát từ chính sách hỗ trợ của sản phẩm. Không cần kiểm thử browser không nằm trong phạm vi hỗ trợ, trừ khi có mục tiêu tương thích riêng. Khi thay đổi browser matrix, ghi lại lý do và nhóm test nào chạy trên từng browser.

## 3. Quản lý browser và driver version

Browser và driver cần tương thích. Khi nâng browser nhưng giữ driver cũ, session có thể không tạo được hoặc gặp lỗi giao tiếp. Khi driver được nâng mà browser binary không tương thích, lỗi cũng có thể xảy ra.

### Các cách quản lý driver

- **Selenium Manager:** các phiên bản Selenium hiện đại có thể tự phát hiện browser và quản lý driver phù hợp trong nhiều môi trường.
- **Driver được cài sẵn:** pipeline cài driver theo phiên bản đã khóa trong image hoặc tool cache.
- **Remote WebDriver/Grid:** browser và driver chạy trên node riêng; test client chỉ kết nối tới endpoint từ xa.
- **Container image cố định:** browser, driver và hệ điều hành được đóng gói trong image đã version hóa.

Không nên vừa để Selenium Manager tự tải driver, vừa cấu hình một đường dẫn driver cũ mà không biết cơ chế nào được ưu tiên. Chọn một cách quản lý rõ ràng và ghi lại phiên bản thực tế của browser, driver và Selenium client.

### Chrome và ChromeDriver

Với Chrome, quy tắc tương thích phụ thuộc cách phân phối browser/driver và phiên bản. Các bản Chrome for Testing hiện đại cung cấp thông tin phiên bản tương ứng để chọn ChromeDriver. Hãy dùng Selenium Manager hoặc quy trình pin version theo hướng dẫn chính thức của browser, thay vì áp dụng một quy tắc major-version cũ cho mọi phiên bản.

### Firefox và GeckoDriver

GeckoDriver giao tiếp với Firefox thông qua WebDriver. Cần kiểm tra ma trận tương thích GeckoDriver/Firefox và hệ điều hành. Nếu dùng Firefox ESR, nên khóa phiên bản ESR và driver tương ứng để môi trường CI không tự thay đổi giữa các lần chạy.

### Edge và Safari

Edge sử dụng EdgeDriver; phiên bản driver cần phù hợp với phiên bản Edge đã cài. Safari trên macOS cung cấp SafariDriver thông qua hệ thống của Apple; cần bật Remote Automation theo hướng dẫn môi trường và quyền máy Mac. Safari không thể được chạy như browser desktop native trên Windows/Linux runner.

### Ghi nhận version trong report

Mỗi run nên lưu tối thiểu:

- Browser name và browser version.
- Browser binary path hoặc image reference nếu phù hợp.
- Driver name và driver version.
- Selenium client version.
- Operating system/image version.
- Local hay remote execution, Grid endpoint/node nếu được phép ghi.

Nếu test fail sau khi nâng browser, các thông tin này giúp phân biệt regression sản phẩm với thay đổi môi trường.

## 4. Cấu hình browser bằng Selenium 4

Trong Selenium 4, nên dùng lớp `Options` tương ứng với browser để khai báo capabilities và browser-specific arguments. Ví dụ với Chrome:

```java
ChromeOptions options = new ChromeOptions();
options.addArguments("--headless=new");
options.addArguments("--window-size=1440,900");
options.setAcceptInsecureCerts(false);

WebDriver driver = new ChromeDriver(options);
```

Các option phải phù hợp với phiên bản browser và môi trường. Một số flag có thể thay đổi hoặc bị loại bỏ theo thời gian. Không nên thêm hàng loạt flag từ một cấu hình cũ mà không hiểu tác động.

Ví dụ Firefox:

```java
FirefoxOptions options = new FirefoxOptions();
options.addArguments("-headless");
options.setAcceptInsecureCerts(false);

WebDriver driver = new FirefoxDriver(options);
```

Ví dụ Edge:

```java
EdgeOptions options = new EdgeOptions();
options.addArguments("--headless=new");
options.addArguments("--window-size=1440,900");

WebDriver driver = new EdgeDriver(options);
```

Nếu chạy trên Grid, truyền `Options` vào `RemoteWebDriver` cùng URL của Grid thay vì tạo driver local. Grid node cần có browser tương ứng và phải chấp nhận capabilities đã yêu cầu.

## 5. W3C WebDriver capabilities

Capabilities mô tả browser session mà client muốn tạo. Một số capability chuẩn thường dùng:

| Capability | Ý nghĩa |
| --- | --- |
| `browserName` | Tên browser mong muốn |
| `browserVersion` | Phiên bản browser hoặc constraint theo hạ tầng |
| `platformName` | Nền tảng chạy browser |
| `acceptInsecureCerts` | Có chấp nhận certificate không tin cậy trong session không |
| `pageLoadStrategy` | Thời điểm lệnh điều hướng được xem là hoàn tất |
| `timeouts` | Giới hạn implicit, page load và script |
| `proxy` | Cấu hình proxy theo WebDriver capability |

Browser-specific options được truyền qua extension capability có namespace, ví dụ `goog:chromeOptions` hoặc `moz:firefoxOptions`. Không tự đặt capability tùy ý mà không kiểm tra driver/Grid có hỗ trợ.

Ví dụ cấu hình timeout:

```java
driver.manage().timeouts()
    .pageLoadTimeout(Duration.ofSeconds(30));
driver.manage().timeouts()
    .scriptTimeout(Duration.ofSeconds(15));
driver.manage().timeouts()
    .implicitlyWait(Duration.ZERO);
```

Implicit wait, page load timeout và script timeout điều khiển các loại chờ khác nhau. Nên dùng explicit wait cho điều kiện giao diện cụ thể; tránh đặt implicit wait lớn đồng thời với nhiều explicit wait vì thời gian chờ có thể khó dự đoán.

## 6. Phân biệt screen size, window size và viewport

Ba khái niệm này thường bị nhầm lẫn:

- **Screen size:** kích thước màn hình hoặc màn hình logic của thiết bị.
- **Window size:** kích thước cửa sổ browser, có thể gồm cả thanh tiêu đề và viền tùy hệ điều hành.
- **Viewport size:** kích thước vùng nội dung trang web mà CSS layout sử dụng.

Khi test responsive, viewport thường là đại lượng quan trọng nhất. Đặt cửa sổ browser rộng 1440 pixel không đảm bảo viewport nội dung cũng rộng đúng 1440 pixel vì còn phần chrome của browser và hệ điều hành.

Trong Selenium, có thể đặt kích thước cửa sổ bằng:

```java
driver.manage().window().setSize(new Dimension(1440, 900));
```

Sau đó, đọc kích thước viewport từ JavaScript:

```java
JavascriptExecutor js = (JavascriptExecutor) driver;
Long width = (Long) js.executeScript("return window.innerWidth");
Long height = (Long) js.executeScript("return window.innerHeight");
```

Nếu test cần xác minh breakpoint CSS, nên ghi nhận `window.innerWidth` và `window.innerHeight`, không chỉ dựa vào window size đã yêu cầu.

### CSS pixels và device pixels

CSS layout thường dùng CSS pixels. Màn hình vật lý có thể có nhiều device pixels cho một CSS pixel, tùy device pixel ratio (DPR). Ví dụ DPR bằng 2 có nghĩa một CSS pixel tương ứng hai device pixels theo mỗi chiều trong mô hình scale thông thường. Screenshot có thể có kích thước pixel khác viewport CSS.

Để điều tra visual mismatch, ghi nhận:

- `window.innerWidth` và `window.innerHeight`.
- `window.devicePixelRatio`.
- Screen width/height nếu liên quan.
- Browser zoom và OS display scaling.
- Screenshot pixel dimensions.

Không so sánh screenshot theo kích thước file ảnh mà bỏ qua CSS viewport và DPR.

## 7. Chuẩn hóa viewport cho responsive test

Viewport cần được chọn theo breakpoint và layout thực tế của sản phẩm. Có thể định nghĩa một bộ profile đại diện:

| Profile | Viewport tham khảo (CSS px) | Mục tiêu |
| --- | ---: | --- |
| Small mobile | 360 × 800 | Nội dung trên màn hình hẹp |
| Large mobile | 390 × 844 | Mobile phổ biến |
| Tablet portrait | 768 × 1024 | Bố cục tablet dọc |
| Tablet landscape | 1024 × 768 | Bố cục tablet ngang |
| Desktop | 1365 × 768 | Desktop/laptop thông dụng |
| Large desktop | 1440 × 900 hoặc lớn hơn | Layout rộng và nội dung nhiều cột |

Các kích thước là profile tham khảo, không phải chuẩn bắt buộc. Nên chọn kích thước sát các breakpoint trong CSS và thiết bị người dùng thực tế. Nếu breakpoint là 768px, cần test cả ngay dưới, đúng tại và ngay trên breakpoint để phát hiện điều kiện `min-width`/`max-width` sai.

Ví dụ test breakpoint:

```java
int[] widths = {767, 768, 769};

for (int width : widths) {
    driver.manage().window().setSize(new Dimension(width, 900));
    // Chờ layout ổn định rồi kiểm tra menu và cột nội dung.
}
```

Trong thực tế, dùng test parameterized hoặc tạo một browser session theo profile để tránh thay đổi kích thước trong khi animation/layout chưa ổn định.

## 8. Mobile emulation và thiết bị thật

Mobile emulation giúp kiểm tra nhanh responsive layout, touch emulation, user agent và một số đặc tính thiết bị. Tuy nhiên, nó không tương đương thiết bị thật.

Các yếu tố có thể cần mô phỏng:

- Viewport width/height.
- Device pixel ratio.
- User agent.
- Touch capability.
- Orientation.
- Locale và timezone.
- Geolocation và permission.
- Network throttling nếu công cụ hỗ trợ.

Với Chrome, Selenium có thể cấu hình mobile emulation thông qua Chrome options trong các phiên bản hỗ trợ:

```java
Map<String, Object> deviceMetrics = new HashMap<>();
deviceMetrics.put("width", 390);
deviceMetrics.put("height", 844);
deviceMetrics.put("pixelRatio", 3.0);

Map<String, Object> mobileEmulation = new HashMap<>();
mobileEmulation.put("deviceMetrics", deviceMetrics);
mobileEmulation.put("userAgent", "Mozilla/5.0 (Mobile Test Profile)");

ChromeOptions options = new ChromeOptions();
options.setExperimentalOption("mobileEmulation", mobileEmulation);
WebDriver driver = new ChromeDriver(options);
```

Đây là ví dụ minh họa; user agent và device profile nên lấy từ cấu hình thiết bị đã được quản lý, không tự dùng chuỗi giả lập không phản ánh browser mục tiêu. Một số tính năng mobile emulation phụ thuộc Chrome DevTools Protocol và có thể thay đổi theo browser version.

Thiết bị thật vẫn cần thiết cho các lỗi phụ thuộc hệ điều hành, bàn phím, safe area, browser chrome, cảm biến, permission, hiệu năng hoặc behavior native. Emulation là lớp kiểm tra nhanh; không thay thế hoàn toàn device testing khi sản phẩm có yêu cầu mobile quan trọng.

## 9. Locale, timezone và ngôn ngữ browser

Locale và timezone có thể ảnh hưởng đến nội dung giao diện, định dạng ngày/giờ, số thập phân, tiền tệ, sắp xếp và validation.

Các cấu hình cần kiểm soát:

- Ngôn ngữ browser (`Accept-Language`).
- Locale của JavaScript/browser.
- Timezone của browser/OS.
- Format ngày, số, tiền tệ.
- Font hỗ trợ ký tự và ngôn ngữ cần kiểm tra.
- Hướng văn bản nếu có hỗ trợ RTL.

Ví dụ kiểm tra locale trong browser:

```javascript
Intl.DateTimeFormat().resolvedOptions().locale
Intl.DateTimeFormat().resolvedOptions().timeZone
navigator.language
```

Đặt locale hoặc timezone bằng browser options/OS/container theo browser và phiên bản. Không giả định chỉ đặt header `Accept-Language` sẽ thay đổi mọi API locale của JavaScript hoặc timezone của browser.

Với test ngày giờ, nên cố định timezone và clock test nếu có thể. Một test chạy ở UTC và một test chạy ở UTC+7 có thể hiển thị ngày khác nhau quanh nửa đêm dù backend trả cùng một instant.

## 10. Browser profile, cookie và session state

Browser profile có thể chứa cookie, local storage, cache, service worker, extension, permission và lịch sử. Nếu test dùng profile cũ, kết quả có thể phụ thuộc lần chạy trước.

Các nguyên tắc:

- Tạo profile hoặc user data directory riêng cho mỗi session/worker.
- Không chia sẻ profile mutable giữa các test chạy song song.
- Dùng browser session mới cho test cần trạng thái đăng nhập sạch.
- Chỉ tái sử dụng profile khi mục tiêu test yêu cầu kiểm tra persistence.
- Xóa profile tạm sau khi session kết thúc.
- Không lưu credential thật trong profile hoặc artifact.

Với Chrome, `--user-data-dir` có thể chỉ tới profile riêng. Nếu hai browser process dùng cùng một user data directory, browser có thể từ chối mở profile hoặc tạo xung đột dữ liệu.

## 11. Headless và headed mode

Headless chạy browser mà không cần cửa sổ giao diện hiển thị. Đây là lựa chọn phổ biến trong CI vì không cần desktop session. Headed mode hữu ích khi debug trực tiếp hoặc khi môi trường yêu cầu tương tác với cửa sổ.

| Khía cạnh | Headless | Headed |
| --- | --- | --- |
| Hiển thị cửa sổ | Không | Có |
| CI/container | Thường dễ triển khai | Có thể cần display server/desktop session |
| Debug trực quan | Khó quan sát trực tiếp | Dễ theo dõi thao tác |
| Font/GPU/window behavior | Có thể khác tùy môi trường | Phụ thuộc desktop/display stack |
| Screenshot/video | Vẫn có thể thu thập | Có thể thu thập |

Không mặc định headless và headed cho kết quả pixel-identical. Khi lỗi chỉ xảy ra ở một mode, so sánh browser version, viewport, font, GPU setting, OS image và permission. Dùng cùng mode giữa các lần so sánh để tránh tạo biến số mới.

Flag headless thay đổi theo browser version. Kiểm tra tài liệu browser và tránh giữ flag cũ không còn hiệu lực.

## 12. Browser options cho download, proxy và certificate

Một số test cần tải file, truy cập qua proxy hoặc làm việc với môi trường dùng certificate nội bộ.

### Download directory

Đặt download directory riêng cho mỗi test hoặc worker để tránh ghi đè và dễ cleanup. Đảm bảo thư mục tồn tại, có quyền ghi và browser được cấu hình để không hiển thị prompt ngoài dự kiến. Sau khi tải, chờ file hoàn tất thay vì chỉ kiểm tra file đã xuất hiện; browser có thể đang ghi file tạm.

### Proxy

Proxy có thể ảnh hưởng DNS, TLS, authentication và network latency. Ghi nhận proxy profile và không ghi credential proxy vào log. Nếu CI dùng proxy khác local, cần kiểm tra endpoint và certificate chain.

### Certificate

`acceptInsecureCerts` cho phép session chấp nhận certificate không tin cậy theo khả năng WebDriver. Chỉ bật trong môi trường test được kiểm soát khi mục tiêu yêu cầu. Không bật mặc định vì có thể che lỗi TLS hoặc cấu hình certificate của sản phẩm.

## 13. Chạy browser trên Selenium Grid hoặc remote service

Remote WebDriver cho phép test chạy trên browser node khác máy với test runner. Điều này hỗ trợ nhiều browser, OS và parallel session.

Ví dụ:

```java
ChromeOptions options = new ChromeOptions();
options.setCapability("browserVersion", "stable");
options.setCapability("platformName", "linux");
options.addArguments("--headless=new");

WebDriver driver = new RemoteWebDriver(
    URI.create(gridUrl).toURL(),
    options
);
```

`gridUrl` cần đến từ cấu hình môi trường, không hard-code credential hoặc endpoint nhạy cảm vào test. Capability `browserVersion` có thể được Grid hiểu theo cách riêng; dùng version cụ thể hoặc label được hạ tầng hỗ trợ nếu cần tái lập chính xác.

Khi chạy remote, cần lưu thêm:

- Grid endpoint hoặc tên cluster theo policy.
- Node/browser version thực tế được cấp.
- Session ID.
- Platform/OS image.
- Video/log link nếu Grid cung cấp.
- Requested capabilities và returned capabilities.

Không chỉ ghi capability đã yêu cầu; Grid có thể cấp browser version hoặc node khác theo matching policy. Returned capabilities mới cho biết session thực tế.

## 14. Cô lập browser khi chạy song song

Mỗi test hoặc worker cần session riêng. Không chia sẻ cùng `WebDriver` instance giữa nhiều test đồng thời vì browser session có state: URL, tab, cookie, local storage, focus và dialog.

Các tài nguyên nên được cô lập:

- WebDriver session.
- Browser profile/user data directory.
- Download directory.
- Screenshot/video output path.
- Port hoặc local proxy nếu mỗi session mở dịch vụ riêng.
- Test account/data nếu UI thao tác trạng thái server.
- Temporary files và browser cache.

Một factory có thể tạo browser session theo test profile:

```java
public WebDriver createDriver(BrowserProfile profile) {
    ChromeOptions options = new ChromeOptions();
    options.addArguments("--window-size=" +
        profile.windowWidth() + "," + profile.windowHeight());
    options.addArguments("--user-data-dir=" + profile.userDataDirectory());

    if (profile.headless()) {
        options.addArguments("--headless=new");
    }

    return new ChromeDriver(options);
}
```

`BrowserProfile` nên được tạo với ID duy nhất cho worker/session. Factory không nên trả lại một driver singleton dùng chung cho toàn bộ suite.

## 15. Quản lý vòng đời browser session

Browser process và driver process là resource cần được giải phóng. Nếu test fail nhưng không gọi `quit()`, process có thể còn chạy, chiếm RAM, port và session trên Grid.

Với JUnit, có thể dùng `@BeforeEach` và `@AfterEach`, hoặc extension quản lý WebDriver:

```java
class CheckoutTest {
    private WebDriver driver;

    @BeforeEach
    void setUp() {
        driver = new ChromeDriver(new ChromeOptions());
    }

    @AfterEach
    void tearDown() {
        if (driver != null) {
            driver.quit();
        }
    }
}
```

Trong triển khai thực tế, nên dùng `try/finally` hoặc JUnit extension để cleanup vẫn chạy khi setup/test thất bại một phần. `quit()` kết thúc toàn bộ session; `close()` chỉ đóng cửa sổ/tab hiện tại và có thể để session tồn tại nếu còn cửa sổ khác.

Nếu cần chụp screenshot khi test fail, phải thu thập evidence trước khi `quit()` đóng session. Có thể dùng `AfterTestExecutionCallback` hoặc exception handler để chụp ảnh và log, rồi để lifecycle cleanup kết thúc browser.

## 16. Readiness check trước khi chạy UI test

Không bắt đầu suite ngay sau khi cài browser/driver. Cần xác minh browser có thể khởi động và tạo session với cấu hình dự kiến.

Readiness check nên gồm:

1. Browser binary tồn tại và có thể thực thi.
2. Driver hoặc Selenium Manager có thể tìm/khởi chạy driver phù hợp.
3. Browser và driver version tương thích.
4. Session tạo thành công với capabilities yêu cầu.
5. Browser thực tế có đúng version, platform và mode mong đợi.
6. Viewport và DPR đọc từ browser khớp profile trong sai số cho phép.
7. Locale, timezone và language được áp dụng.
8. Browser truy cập được base URL và môi trường test đã sẵn sàng.
9. Download/temp directory có quyền ghi.
10. Screenshot có thể chụp và artifact có thể lưu.
11. Session được đóng và browser process được giải phóng.

Một smoke page nội bộ có thể xác minh browser, JavaScript, viewport và kết nối mạng trước khi chạy suite lớn. Nếu readiness fail, pipeline nên đánh dấu lỗi môi trường và lưu log khởi tạo thay vì báo hàng loạt test nghiệp vụ thất bại.

## 17. Chẩn đoán lỗi browser và driver

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Session không tạo được | Driver không tương thích, binary không tìm thấy hoặc browser không khởi động | Đọc driver log, browser version và binary path |
| `SessionNotCreatedException` | Browser/driver version hoặc capabilities không phù hợp | Kiểm tra requested/returned capabilities và compatibility |
| Browser mở rồi tắt ngay | Crash, flag không hợp lệ, profile bị khóa hoặc thiếu thư viện hệ thống | Kiểm tra browser stderr, profile path và OS dependencies |
| Test fail chỉ trên CI | Headless, font, viewport, permission hoặc image khác local | So sánh environment manifest và screenshot |
| Viewport không đúng kích thước | Window chrome, scale factor hoặc mobile emulation | Đọc `innerWidth`, `innerHeight`, DPR và screen metrics |
| Mobile layout khác thiết bị thật | Emulation không mô phỏng đầy đủ browser/OS behavior | Chạy thêm trên thiết bị thật hoặc cloud device |
| Browser process tồn tại sau test | Không gọi `quit()` hoặc teardown bị bỏ qua | Kiểm tra JUnit lifecycle và session cleanup |
| Download không hoàn tất | Directory sai, permission hoặc file tạm còn tồn tại | Kiểm tra download path, browser prefs và completion condition |
| Test phụ thuộc cookie cũ | Profile được tái sử dụng | Tạo profile/session mới và kiểm tra storage state |
| Grid cấp sai browser version | Capability matching hoặc node pool không phù hợp | Kiểm tra returned capabilities và node metadata |

## 18. Ghi lại cấu hình thiết bị trong test evidence

Khi UI test fail, screenshot đơn lẻ có thể không đủ để giải thích khác biệt. Ghi lại cấu hình session cùng evidence.

Một manifest tham khảo:

```json
{
  "run_id": "ui-ci-8421",
  "test_id": "CHECKOUT-UI-014",
  "browser": {
    "name": "chrome",
    "version": "pinned-version",
    "mode": "headless",
    "driver_version": "recorded-version"
  },
  "platform": {
    "os": "linux",
    "image": "ui-test-image:2026.12"
  },
  "viewport": {
    "inner_width": 390,
    "inner_height": 844,
    "device_pixel_ratio": 3
  },
  "locale": "vi-VN",
  "timezone": "Asia/Ho_Chi_Minh",
  "session_id": "session-reference",
  "artifacts": [
    "failure.png",
    "browser-console.log"
  ]
}
```

Đây là cấu trúc minh họa; không lưu endpoint hoặc session data nhạy cảm. Manifest nên ghi version thực tế và giá trị viewport đọc từ browser, không chỉ giá trị đã yêu cầu trong options.

## 19. Ví dụ chuẩn bị một profile desktop và mobile

Một factory có thể nhận profile từ test configuration:

```java
record BrowserProfile(
    String name,
    int windowWidth,
    int windowHeight,
    boolean headless,
    String locale,
    String timezone
) {}
```

Profile desktop và mobile có thể được khai báo trong config test:

```yaml
browserProfiles:
  desktop:
    width: 1440
    height: 900
    headless: true
    locale: vi-VN
    timezone: Asia/Ho_Chi_Minh
  mobile:
    width: 390
    height: 844
    headless: true
    locale: vi-VN
    timezone: Asia/Ho_Chi_Minh
```

Khi cần mobile emulation thực sự, bổ sung device scale factor, touch và user agent theo browser support. Không chỉ thay window width rồi gọi đó là mobile device test.

Test có thể chạy cùng một kịch bản trên các profile đại diện, nhưng report cần ghi profile name và browser thực tế. Nếu một profile không được hỗ trợ bởi browser cụ thể, đánh dấu rõ trong matrix thay vì silently skip.

## 20. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Cập nhật browser tự động nhưng không khóa driver | CI có thể lỗi sau một lần image refresh | Pin version hoặc quản lý qua Selenium Manager có kiểm soát |
| Chỉ ghi window size, không ghi viewport | Breakpoint CSS khó tái hiện | Ghi `innerWidth`, `innerHeight` và DPR |
| Dùng profile chung cho nhiều worker | Cookie/storage và download bị xung đột | Tạo user data/download directory riêng |
| Coi mobile emulation là thiết bị thật | Bỏ sót lỗi touch/OS/browser chrome | Bổ sung device testing cho luồng rủi ro cao |
| Bật accept insecure certs mặc định | Che lỗi TLS | Chỉ bật khi test có mục tiêu rõ |
| Headless và headed dùng cấu hình khác nhau | Khó so sánh kết quả | Chuẩn hóa profile và ghi mode trong report |
| Dùng `close()` thay cho `quit()` | Session hoặc browser process còn tồn tại | Kết thúc toàn bộ session bằng `quit()` |
| Chụp evidence sau khi quit browser | Không còn session để lấy screenshot | Capture trước teardown |
| Không ghi returned capabilities của Grid | Không biết node thực tế đã cấp | Lưu requested và returned capabilities |
| Đặt implicit wait lớn cùng explicit wait | Thời gian chờ khó dự đoán | Dùng explicit wait theo điều kiện và giữ implicit wait hợp lý |

## 21. Checklist chuẩn bị browser trước khi chạy test

Trước khi bắt đầu UI suite, hãy xác nhận:

- [ ] Browser nằm trong support matrix và version được khóa hoặc quản lý có kiểm soát.
- [ ] Driver/browser binary tương thích và có thể khởi động.
- [ ] Selenium client và remote Grid version được ghi nhận.
- [ ] Capabilities phù hợp với browser/node thực tế.
- [ ] Headless/headed mode được chọn rõ ràng.
- [ ] Viewport được xác minh bằng kích thước CSS thực tế.
- [ ] DPR, screen size và browser zoom được ghi nhận khi cần.
- [ ] Mobile emulation được phân biệt với thiết bị thật.
- [ ] Locale, timezone, language và font phù hợp test.
- [ ] Profile, download directory và session được cô lập.
- [ ] Proxy/certificate policy được cấu hình có chủ đích.
- [ ] Timeout và page load strategy phù hợp với suite.
- [ ] Browser readiness smoke check thành công trước suite chính.
- [ ] Screenshot/log được lưu cùng browser/device manifest.
- [ ] Browser session được `quit()` và resource được giải phóng sau test.

Chuẩn bị browser, driver, viewport và cấu hình thiết bị theo profile có phiên bản giúp UI test ổn định và dễ tái hiện. Khi browser/driver tương thích, viewport được đo đúng, device emulation có giới hạn rõ, profile được cô lập và readiness được kiểm tra trước suite, nhóm có thể phân biệt lỗi ứng dụng với sai lệch môi trường. Ghi lại returned capabilities, browser version và device metrics cùng evidence giúp điều tra các khác biệt giữa local, CI và thiết bị người dùng thực tế.
