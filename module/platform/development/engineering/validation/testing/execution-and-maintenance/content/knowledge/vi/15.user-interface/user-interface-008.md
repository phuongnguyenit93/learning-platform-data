# Đối chiếu thực thi headless với trình duyệt có giao diện

Kiểm thử giao diện web thường được chạy ở hai chế độ: **headless**, trong đó trình duyệt hoạt động mà không mở cửa sổ giao diện cho người dùng quan sát, và **headed**, trong đó trình duyệt mở cửa sổ đồ họa. Cả hai chế độ đều có thể tải trang, chạy JavaScript, tạo DOM, tính toán layout và thực hiện tương tác tự động. Tuy nhiên, chúng có thể cho kết quả khác nhau do cấu hình trình duyệt, hệ điều hành, font, đồ họa, kích thước viewport, quyền truy cập và cách môi trường CI quản lý tiến trình.

Headless thường phù hợp với kiểm thử tự động số lượng lớn trong CI/CD vì không cần desktop session và dễ điều phối trên runner. Headed hữu ích khi cần quan sát trực tiếp hành vi giao diện, điều tra lỗi liên quan đến focus/hover, xác minh tương tác hoặc tái hiện vấn đề chỉ xuất hiện trong cửa sổ trình duyệt. Nhóm cần hiểu khác biệt giữa hai chế độ để chọn phạm vi chạy hợp lý và không kết luận rằng một test đã ổn định chỉ vì nó pass ở một chế độ.

## 1. Headless và headed là gì?

**Headless browser** là trình duyệt được khởi chạy mà không hiển thị cửa sổ đồ họa thông thường. Trình duyệt vẫn thực hiện phần lớn công việc của một browser: tải tài nguyên, xử lý HTML/CSS, xây dựng DOM, chạy JavaScript, tính layout, xử lý sự kiện và tạo ảnh chụp màn hình. Test điều khiển browser qua WebDriver, Chrome DevTools Protocol hoặc API của framework.

**Headed browser** là trình duyệt chạy với cửa sổ đồ họa. Người kiểm thử có thể quan sát trang đang hiển thị, vị trí con trỏ, trạng thái focus, animation và các thay đổi trên màn hình trong lúc automation điều khiển.

Headed không nhất thiết có nghĩa là cửa sổ xuất hiện trên màn hình vật lý của người đang chạy test. Trong CI trên Linux, browser có thể mở cửa sổ trên virtual display như Xvfb. Với Selenium Grid hoặc browser farm, cửa sổ có thể nằm trên node từ xa và cần VNC/video hoặc công cụ quan sát phiên để xem.

### 1.1. Trình duyệt vẫn render trong headless

Headless không phải là chế độ bỏ qua giao diện rồi chỉ gọi API hoặc kiểm tra DOM. Browser vẫn cần tính toán CSS, layout, paint và nhiều phần của rendering pipeline để thực hiện thao tác, đo kích thước phần tử hoặc chụp screenshot. Vì vậy, headless có thể phát hiện lỗi giao diện như phần tử bị ẩn, sai vị trí, không nhận click hoặc layout tràn.

Tuy nhiên, kết quả hiển thị không được bảo đảm giống từng pixel với headed trên mọi hệ điều hành và mọi phiên bản browser. Các khác biệt về font, graphics backend, device scale factor, window manager và cấu hình môi trường vẫn có thể làm thay đổi hình ảnh hoặc thời điểm sự kiện.

## 2. So sánh hai chế độ

| Tiêu chí | Headless | Headed |
|---|---|---|
| Cửa sổ trình duyệt | Không mở cửa sổ đồ họa thông thường | Có cửa sổ đồ họa |
| Nhu cầu desktop/display | Thường không cần display server | Cần display server hoặc desktop session; CI có thể dùng virtual display |
| Quan sát trực tiếp | Chủ yếu qua log, screenshot, trace và video | Có thể quan sát cửa sổ trong lúc test chạy |
| Tốc độ và tài nguyên | Thường dễ chạy nhiều phiên trên CI; hiệu năng thực tế tùy workload | Có thêm chi phí cửa sổ, compositor và display; không phải lúc nào cũng chậm hơn |
| Rendering | Vẫn thực hiện DOM/layout/paint; graphics path có thể khác môi trường headed | Rendering qua graphics/display stack của môi trường có giao diện |
| Debug tương tác | Cần dùng trace, screenshot, DOM snapshot và log | Dễ nhìn thấy focus, hover, popup và trạng thái trực quan |
| Khả năng chạy song song | Phù hợp với số lượng worker lớn nếu runner đủ tài nguyên | Cần tính thêm tài nguyên display và giới hạn phiên đồ họa |
| CI/CD | Phù hợp với phần lớn regression tự động | Hữu ích cho nhóm kiểm thử đại diện hoặc điều tra lỗi |
| Native OS UI | Khả năng phụ thuộc framework và môi trường; không nên giả định xử lý được mọi hộp thoại hệ điều hành | Có thể quan sát UI hệ điều hành nếu môi trường automation hỗ trợ |

Headless thường được chọn làm chế độ mặc định của suite tự động. Headed được dùng có chủ đích cho các tình huống cần quan sát hoặc phụ thuộc vào môi trường đồ họa. Với các luồng quan trọng, chạy một tập kiểm thử đại diện ở cả hai chế độ giúp phát hiện giả định ngầm về môi trường.

## 3. Những khác biệt có thể ảnh hưởng kết quả

Không nên xem headless là nguyên nhân mặc định khi một test chỉ fail ở một chế độ. Trước tiên cần so sánh browser version, OS image, viewport, dữ liệu, network, font và cách test chờ trạng thái.

### 3.1. Phiên bản browser và rendering engine

Kết quả phụ thuộc phiên bản browser thực tế được khởi chạy. Một máy local có thể dùng Chrome cài sẵn, trong khi CI dùng Chromium do Playwright tải hoặc browser do Selenium node cung cấp. Dù cả hai đều dựa trên Chromium, chúng có thể khác phiên bản, build flags, codec hoặc thư viện hệ thống.

Các bản Chromium hiện đại đã hội tụ nhiều phần của implementation headless và headed, nhưng điều đó không loại bỏ khác biệt do hệ điều hành, graphics stack, font và cấu hình launch. Vì vậy:

- Pin browser version hoặc browser image trong CI khi cần tái lập.
- Ghi lại browser name, version, channel và driver version.
- Không so sánh screenshot từ hai browser version khác nhau như thể đó chỉ là khác biệt headless/headed.
- Khi lỗi xuất hiện sau nâng cấp browser, chạy lại trên phiên bản trước và phiên bản mới trong cùng môi trường để cô lập nguyên nhân.

### 3.2. Viewport, kích thước cửa sổ và device scale factor

Viewport là vùng nội dung mà CSS dùng để bố trí trang. Kích thước cửa sổ browser và viewport không giống nhau: cửa sổ headed còn có thanh công cụ, viền và phần trang trí của hệ điều hành. Headless thường nhận viewport theo cấu hình automation.

Các giá trị cần kiểm soát:

- `window.innerWidth` và `window.innerHeight`.
- `window.devicePixelRatio`.
- CSS viewport và kích thước screenshot theo pixel.
- Orientation và responsive breakpoint.
- Zoom level và browser scale.

Nếu test phụ thuộc responsive layout, hãy đặt viewport rõ ràng thay vì dựa vào kích thước cửa sổ mặc định. Với visual regression, lưu cả viewport CSS và device scale factor cùng screenshot baseline.

### 3.3. Font và cách rasterize chữ

Font có thể khác giữa runner Linux và máy Windows/macOS. Một font không được cài sẽ bị thay bằng fallback, làm thay đổi độ rộng chữ, line wrapping, chiều cao component và vị trí nút. Cách rasterize glyph cũng có thể khác theo OS và graphics stack.

Nếu screenshot hoặc layout phụ thuộc font:

- Cài cùng bộ font trong image CI và môi trường so sánh.
- Dùng font web được đóng gói cùng ứng dụng khi phù hợp.
- Chờ font tải xong trước khi chụp screenshot, ví dụ kiểm tra `document.fonts.ready`.
- Không dùng pixel baseline tạo trên một OS để so trực tiếp với OS khác nếu chưa chuẩn hóa môi trường.

### 3.4. GPU, WebGL, canvas và video

Browser có thể dùng graphics acceleration hoặc software rendering tùy runner và launch configuration. Điều này ảnh hưởng đến WebGL, canvas, video decode, animation và screenshot. Một test canvas có thể pass trên headed có GPU nhưng fail hoặc tạo ảnh khác trên headless runner không có cùng graphics support.

Không thêm các flag như `--disable-gpu` hoặc flag tắt sandbox theo thói quen. Chỉ thay đổi launch option khi có bằng chứng và hiểu ảnh hưởng. Nếu sản phẩm hỗ trợ WebGL hoặc video, kiểm tra trên cấu hình browser/runner đại diện cho môi trường người dùng.

### 3.5. Thời gian, animation và scheduling

Headed có thể chịu ảnh hưởng của compositor, frame scheduling và trạng thái cửa sổ. Headless có thể có tốc độ thực thi khác do không phải cập nhật màn hình vật lý. Các test dựa vào `sleep(1000)` hoặc giả định animation hoàn tất sau một khoảng cố định dễ cho kết quả khác nhau.

Ưu tiên chờ điều kiện có ý nghĩa:

- Chờ phần tử hiển thị hoặc có thể tương tác.
- Chờ response API hoặc trạng thái ứng dụng hoàn tất.
- Chờ animation kết thúc nếu animation là mục tiêu kiểm tra.
- Chờ font hoặc tài nguyên quan trọng tải xong khi chụp screenshot.
- Đặt timeout hữu hạn và ghi trạng thái quan sát được khi timeout.

Không dùng việc tăng timeout vô hạn để che giấu race condition. Nếu test cần kiểm tra thời gian animation, hãy đo theo tiêu chí rõ ràng thay vì chờ tùy ý.

### 3.6. Focus, hover, pointer và tương tác

Một số lỗi chỉ xuất hiện khi có cửa sổ thực tế hoặc khi focus thay đổi: menu mở bằng hover, tooltip, keyboard navigation, drag-and-drop, context menu hoặc cửa sổ popup. Headless vẫn hỗ trợ nhiều sự kiện pointer/keyboard qua automation API, nhưng nó không tái tạo mọi chi tiết của thiết bị nhập liệu vật lý.

Với test tương tác:

- Dùng locator theo role, label hoặc test ID ổn định.
- Đưa phần tử vào trạng thái tương tác bằng API browser automation, không phụ thuộc vị trí con trỏ trên màn hình.
- Kiểm tra focus bằng `document.activeElement` hoặc assertion accessibility phù hợp.
- Với hover, xác minh menu thực sự xuất hiện sau sự kiện hover.
- Với drag-and-drop, kiểm tra cả trạng thái nguồn và đích.
- Chỉ dùng tọa độ tuyệt đối khi vị trí chuột là một phần của mục tiêu test.

### 3.7. Dialog, file, clipboard và native OS UI

Browser automation thường có API riêng để xử lý JavaScript dialog, file chooser, upload/download và clipboard. Các API này đáng tin cậy hơn việc cố click một hộp thoại hệ điều hành bằng tọa độ.

Phân biệt:

- JavaScript `alert`, `confirm`, `prompt`: dialog do browser quản lý, thường có API automation tương ứng.
- File upload: thường dùng API `setInputFiles` hoặc send keys vào input file.
- File download: dùng download event hoặc cấu hình thư mục tải xuống.
- Clipboard: cần cấp quyền và cấu hình context phù hợp.
- Native OS dialog, system tray hoặc cửa sổ ứng dụng ngoài browser: cần công cụ desktop automation hoặc môi trường headed phù hợp; không phải browser automation nào cũng điều khiển được.

Nếu yêu cầu test là kiểm tra native UI của hệ điều hành, headless browser không thể đại diện đầy đủ cho luồng đó. Hãy dùng môi trường và công cụ phù hợp với mục tiêu.

## 4. Chọn chế độ theo mục tiêu kiểm thử

| Mục tiêu | Chế độ ưu tiên | Lý do |
|---|---|---|
| Smoke test UI trong mỗi pull request | Headless | Chạy nhanh và dễ mở rộng trên runner |
| Regression UI tự động số lượng lớn | Headless, bổ sung headed theo mẫu | Giảm chi phí và vẫn kiểm tra khác biệt môi trường |
| Điều tra lỗi chỉ xuất hiện khi click/focus/hover | Headed | Quan sát trực tiếp tương tác và trạng thái cửa sổ |
| Visual regression | Cả hai khi cần; baseline riêng theo môi trường | Phát hiện sai lệch rendering và khác biệt graphics |
| Kiểm tra native dialog hoặc tích hợp desktop | Headed với desktop automation | Cần cửa sổ và môi trường đồ họa thực tế |
| Chạy trên browser farm không có desktop session | Headless hoặc headed qua virtual display | Tùy khả năng node và cách thu thập phiên |
| Kiểm tra responsive layout | Cả hai có viewport được cố định | Responsive phụ thuộc viewport và DPR hơn là việc có cửa sổ |

Không cần nhân đôi toàn bộ suite ở cả hai chế độ nếu chi phí quá lớn. Có thể chạy toàn bộ smoke/regression headless và một nhóm headed đại diện cho luồng có rủi ro tương tác hoặc hiển thị cao.

## 5. Chạy Playwright ở headless và headed

Playwright Test chạy browser headless theo mặc định. Có thể dùng `--headed` để mở cửa sổ browser trong lúc test chạy. Cùng một test code nên được sử dụng ở cả hai chế độ để so sánh môi trường công bằng.

### 5.1. Cấu hình môi trường ổn định

Ví dụ `playwright.config.ts`:

```typescript
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  retries: 0,
  use: {
    browserName: 'chromium',
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
    locale: 'vi-VN',
    timezoneId: 'Asia/Ho_Chi_Minh',
    colorScheme: 'light',
    reducedMotion: 'reduce',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure'
  },
  projects: [
    {
      name: 'chromium',
      use: { browserName: 'chromium' }
    }
  ]
});
```

Ví dụ pin các điều kiện có thể ảnh hưởng đến kết quả. Giá trị locale/timezone, viewport và reduced motion cần được chọn theo mục tiêu sản phẩm. Nếu test cần xác minh animation, không nên ép `reducedMotion: 'reduce'` cho chính test đó. `retries: 0` ở đây giúp lần so sánh ban đầu không bị che bởi test retry; chính sách retry của CI có thể được cấu hình riêng sau khi suite ổn định.

### 5.2. Chạy cùng test ở hai chế độ

```bash
# Headless (mặc định)
npx playwright test --project=chromium

# Headed
npx playwright test --project=chromium --headed
```

Đảm bảo hai lệnh dùng cùng build, test data, browser version, project, viewport và biến môi trường. Nếu headed chạy trên máy local còn headless chạy trên CI, đây là phép so sánh hai môi trường; cần ghi rõ khác biệt OS, font, network và runtime.

### 5.3. Một test có thể dùng ở cả hai chế độ

```typescript
import { test, expect } from '@playwright/test';

test('người dùng mở được trang hồ sơ', async ({ page }) => {
  await page.goto('/profile');

  await expect(
    page.getByRole('heading', { name: 'Thông tin hồ sơ' })
  ).toBeVisible();

  await page.getByRole('button', { name: 'Chỉnh sửa' }).click();

  await expect(
    page.getByRole('dialog', { name: 'Chỉnh sửa hồ sơ' })
  ).toBeVisible();
});
```

Test dùng locator theo ngữ nghĩa và chờ trạng thái thay vì dựa vào tọa độ hoặc sleep cố định. Có thể chạy nguyên test này bằng hai lệnh ở trên. Nếu chỉ một chế độ fail, trace và screenshot sẽ giúp xác định điểm khác nhau.

### 5.4. Thu thập trace, screenshot và video

Trace có thể chứa timeline hành động, locator, snapshot DOM, network và screenshot theo thời điểm. Video giúp quan sát diễn biến ở headed hoặc headless. Nên giữ artifact khi fail và gắn chúng với Test Run ID, Execution ID, browser version và mode.

Không chỉ lưu screenshot cuối cùng nếu lỗi xảy ra giữa một chuỗi tương tác. Giữ trace hoặc video đủ để thấy trạng thái trước và sau hành động gây lỗi. Artifact có thể chứa dữ liệu người dùng hoặc token; cần làm sạch và giới hạn quyền truy cập.

## 6. Chạy Selenium WebDriver ở hai chế độ

Với Selenium, chế độ headless thường được thiết lập qua browser options. Headed là mặc định nếu không thêm headless argument và môi trường có display phù hợp.

Ví dụ Java với Chrome:

```java
import org.openqa.selenium.Dimension;
import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;

public final class BrowserFactory {
    public static WebDriver create() {
        boolean headless = Boolean.parseBoolean(
            System.getProperty("ui.headless", "true")
        );

        ChromeOptions options = new ChromeOptions();
        if (headless) {
            options.addArguments("--headless");
        }

        WebDriver driver = new ChromeDriver(options);
        driver.manage().window().setSize(new Dimension(1440, 900));
        return driver;
    }
}
```

Chạy headless theo mặc định:

```bash
./mvnw test
```

Chạy headed:

```bash
./mvnw -Dui.headless=false test
```

Ví dụ minh họa cách truyền chế độ qua system property. Trong dự án thật, `BrowserFactory` cần được tích hợp với fixture/extension và luôn đóng driver trong teardown (`quit()`) kể cả khi test fail. Cú pháp headless có thể thay đổi theo browser/version; kiểm tra đúng phiên bản Chrome đang dùng.

Đặt kích thước cửa sổ không bảo đảm CSS viewport của headed và headless giống tuyệt đối vì cửa sổ headed có phần chrome của browser. Nếu so sánh layout, ghi nhận thêm `window.innerWidth`, `window.innerHeight` và `devicePixelRatio` trong từng execution.

## 7. Chuẩn hóa điều kiện để so sánh công bằng

Muốn xác định khác biệt đến từ headless hay headed, cần giữ các yếu tố khác ổn định. Nếu thay đổi nhiều điều kiện cùng lúc, không thể quy nguyên nhân cho chế độ browser.

| Yếu tố | Cách chuẩn hóa |
|---|---|
| Browser | Cùng browser name, version, channel và binary |
| Driver | Cùng driver version tương thích với browser |
| OS/runtime | Cùng OS image, architecture và thư viện hệ thống khi có thể |
| Viewport | Đặt width/height và ghi giá trị `window.innerWidth/innerHeight` |
| Device scale | Đặt hoặc ghi `devicePixelRatio` |
| Font | Cài cùng font và chờ web font tải xong |
| Locale/timezone | Cố định locale, timezone và định dạng ngày/giờ |
| Color scheme | Cố định light/dark và contrast preference nếu liên quan |
| Motion | Cố định reduced motion hoặc kiểm tra animation riêng |
| Data | Cùng seed, fixture version và trạng thái đầu vào |
| Network | Cùng endpoint, proxy, latency profile và trạng thái service |
| Permissions | Cùng quyền camera, geolocation, clipboard, notification và download |
| Feature flags | Cùng giá trị và application build |

Nếu headed chạy local và headless chạy CI, hãy tạo một headed run trên cùng loại CI runner hoặc virtual display nếu cần tách riêng ảnh hưởng của display mode khỏi OS và dependency.

## 8. Kiểm tra viewport và trạng thái browser thực tế

Không nên chỉ dựa vào cấu hình khai báo. Ghi nhận giá trị browser thực sự sử dụng trong test report.

Ví dụ với Playwright:

```typescript
const browserInfo = await page.evaluate(() => ({
  userAgent: navigator.userAgent,
  viewportWidth: window.innerWidth,
  viewportHeight: window.innerHeight,
  devicePixelRatio: window.devicePixelRatio,
  visibilityState: document.visibilityState,
  language: navigator.language,
  timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
}));

console.log(JSON.stringify(browserInfo, null, 2));
```

Các giá trị này giúp so sánh điều kiện chạy và giải thích một số sai khác. Không dùng `userAgent` làm bằng chứng duy nhất về headless/headed; browser có thể thay đổi cách thể hiện theo version và cấu hình. Cũng không nên viết test sản phẩm phụ thuộc vào việc phát hiện mode nếu mode không thuộc hợp đồng của ứng dụng.

## 9. Debug lỗi chỉ xuất hiện ở một chế độ

Khi test pass ở headless nhưng fail ở headed, hoặc ngược lại, nên điều tra theo một quy trình cố định.

1. **Xác nhận cùng test và build.** Kiểm tra commit, fixture, feature flag và test data.
2. **So sánh browser/runtime.** Ghi browser version, driver, OS, fonts và launch arguments.
3. **So sánh viewport.** Kiểm tra CSS viewport, DPR, zoom và responsive breakpoint.
4. **Xem trace/video.** Tìm bước đầu tiên mà DOM, network hoặc trạng thái giao diện khác nhau.
5. **Kiểm tra readiness.** Xác minh test chờ đúng response/state, không dựa vào sleep.
6. **Kiểm tra tương tác.** Focus, hover, overlay, popup, file chooser, dialog và scroll.
7. **Kiểm tra graphics/font.** Đặc biệt với canvas, WebGL, video và screenshot pixel.
8. **Chạy lặp có kiểm soát.** Lặp cùng chế độ và cùng seed để xác định lỗi có tái hiện không.
9. **Thay đổi một yếu tố mỗi lần.** Ví dụ chỉ đổi browser version hoặc font để xác định nguyên nhân.
10. **Ghi kết luận.** Phân loại lỗi sản phẩm, test, browser, môi trường hoặc cấu hình runner.

Không lập tức thêm `--disable-gpu`, tăng timeout hoặc chuyển toàn bộ suite sang headed. Mỗi thay đổi cần gắn với bằng chứng cụ thể và được kiểm tra lại trên môi trường đại diện.

### 9.1. Dấu hiệu thường gặp

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| Phần tử nằm ngoài viewport chỉ ở một mode | Viewport, window size, DPR, responsive breakpoint |
| Click bị intercept | Overlay, animation, scroll position, element stability |
| Menu hover không mở | Pointer event, hover target, timing và CSS state |
| Screenshot khác font hoặc line break | Font cài đặt, web font loading, OS rasterization |
| Canvas/WebGL khác hình | GPU/software rendering, driver và browser build |
| Test timeout ngẫu nhiên | Fixed sleep, network variance, race condition hoặc quá nhiều worker |
| Download không xuất hiện | Download event, permission, path và browser context config |
| Popup/dialog không được xử lý | Event handler được đăng ký quá muộn hoặc sai loại dialog |
| Test chỉ fail trên CI headed | Display server, window manager, permission và virtual display |

## 10. Visual regression giữa headless và headed

Visual regression so sánh screenshot với baseline đã được phê duyệt. Kết quả pixel có thể khác do anti-aliasing, font, GPU, browser version và device scale factor dù DOM và hành vi giống nhau.

Để kiểm tra visual đáng tin cậy:

- Tạo baseline trên môi trường đã pin browser, OS image, font và viewport.
- Giữ DPR, color scheme, locale và animation policy ổn định.
- Chờ font, ảnh và dữ liệu async tải xong trước khi chụp.
- Ẩn hoặc cố định nội dung động như timestamp, avatar ngẫu nhiên và quảng cáo trong môi trường test.
- Xem diff và ngữ cảnh DOM trước khi chấp nhận thay đổi baseline.
- Dùng baseline riêng nếu headed và headless thật sự có rendering khác nhau mà dự án chấp nhận.

Không cập nhật baseline tự động chỉ vì test fail. Một thay đổi pixel có thể là regression thật, ví dụ nút bị che hoặc text bị cắt. Nếu khác biệt chỉ do môi trường, chuẩn hóa môi trường trước khi tạo baseline mới.

## 11. Headed browser trong CI

Trên Linux CI, headed browser cần display server. Một lựa chọn là Xvfb, tạo virtual framebuffer để browser có thể mở cửa sổ mà không cần màn hình vật lý. Cách cài và khởi chạy phụ thuộc runner image và CI provider.

Ví dụ ở mức lệnh trên môi trường có Xvfb:

```bash
xvfb-run -a ./mvnw -Dui.headless=false test
```

Lệnh chỉ hoạt động khi `xvfb-run` và Xvfb đã được cài, user của runner có quyền chạy chúng và Chrome/driver có thể truy cập display được tạo. Trên Windows hoặc macOS runner, cách cấp desktop session khác nhau.

Với Selenium Grid hoặc browser farm, headed browser có thể chạy ở node từ xa. Cần kiểm tra khả năng bật VNC/video hoặc session recording của nhà cung cấp. Việc test runner điều khiển WebDriver thành công không có nghĩa người dùng đang nhìn thấy cửa sổ trên máy local.

### 11.1. Tài nguyên và concurrency

Headed test có thể tiêu thụ thêm CPU, RAM và tài nguyên display. Nếu chạy nhiều browser cùng lúc trên một virtual display, compositor hoặc X server có thể trở thành nút thắt. Cần đo concurrency phù hợp, theo dõi memory leak và bảo đảm driver/browser process được đóng sau mỗi execution.

Không chạy headed song song với số worker cao hơn năng lực runner chỉ để rút ngắn thời gian. Browser bị thiếu RAM hoặc display quá tải có thể tạo lỗi timeout khó phân biệt với defect.

## 12. Những giới hạn cần hiểu rõ

- Headless không kiểm tra đầy đủ trải nghiệm người dùng trên thiết bị vật lý, màn hình cảm ứng hoặc phần cứng ngoại vi.
- Headed automation không thay thế kiểm thử thủ công hoặc kiểm thử accessibility bằng screen reader thực tế.
- Browser automation không nhất thiết điều khiển được native dialog, system tray hay ứng dụng ngoài browser.
- Một test pass ở cả hai chế độ không chứng minh mọi browser, OS và thiết bị đều hoạt động đúng.
- Một test fail ở headless không tự chứng minh sản phẩm lỗi; có thể là cấu hình runner, font, graphics hoặc test timing.
- Một test pass sau khi chuyển sang headed không xóa bằng chứng lỗi headless; CI có thể vẫn dùng headless ở môi trường phát hành.
- Không nên cố vượt cơ chế anti-bot hoặc CAPTCHA của hệ thống bên thứ ba. Dùng sandbox, test endpoint hoặc cấu hình kiểm thử được nhà cung cấp cho phép.

## 13. Chiến lược kiểm thử kết hợp

Một chiến lược thực tế có thể chia thành ba lớp:

| Lớp | Chế độ | Phạm vi |
|---|---|---|
| Fast feedback | Headless | Smoke test, form validation, navigation, API/UI contract và regression theo pull request |
| UI confidence | Headless + một tập headed đại diện | Luồng đăng nhập, thanh toán sandbox, menu, dialog, responsive và các tương tác có rủi ro |
| Visual/desktop investigation | Headed trên môi trường chuẩn hóa | Visual baseline, native integration, focus/hover và lỗi khó tái hiện |

Có thể chạy toàn bộ suite headless trên mọi pull request, sau đó chạy headed subset theo lịch, trước release hoặc khi thay đổi có tác động đến UI. Nếu một lỗi chỉ xuất hiện ở headed, giữ test reproduction ở headed cho đến khi xác định nguyên nhân; đồng thời đánh giá liệu CI headless có bỏ sót rủi ro quan trọng hay không.

## 14. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Cho rằng headless không render giao diện | Bỏ qua lỗi layout và tương tác | Hiểu browser vẫn thực hiện DOM/layout/paint |
| So sánh headless CI với headed local khác OS | Quy nhầm nguyên nhân cho browser mode | Chuẩn hóa OS, browser, font và data |
| Dùng kích thước cửa sổ thay cho viewport | Responsive breakpoint không giống nhau | Ghi `innerWidth`, `innerHeight` và DPR |
| Dùng sleep cố định để chờ UI | Flaky theo tốc độ runner | Chờ locator, response hoặc trạng thái thực tế |
| Tắt GPU/sandbox không có lý do | Thay đổi môi trường và giảm độ tin cậy | Chỉ thay launch flag theo bằng chứng |
| Dùng chung screenshot baseline giữa OS khác nhau | Visual diff nhiễu | Pin môi trường hoặc quản lý baseline riêng |
| Không lưu trace/video khi fail | Khó tìm bước gây sai lệch | Thu thập artifact và gắn execution ID |
| Giả định headed luôn hiện trên desktop local | Không quan sát được browser trên CI/Grid | Dùng virtual display hoặc VNC/session recording |
| Dùng headed cho toàn bộ suite không đo tài nguyên | CI chậm hoặc thiếu RAM/display | Chọn subset và giới hạn concurrency |
| Chuyển mode để làm test pass | Che lỗi môi trường hoặc sản phẩm | Giữ kết quả hai mode và điều tra nguyên nhân |

## 15. Quy trình đối chiếu headless và headed

1. **Chọn test đại diện.** Ưu tiên luồng có tương tác, responsive hoặc visual risk.
2. **Pin điều kiện chạy.** Browser/driver version, OS image, font, viewport, DPR, locale và data.
3. **Chạy headless.** Lưu status, trace, screenshot, console và network log.
4. **Chạy headed.** Dùng cùng build, test code và cấu hình; nếu dùng virtual display, ghi rõ.
5. **So sánh kết quả.** Đối chiếu bước fail đầu tiên, DOM state, viewport, screenshot và timing.
6. **Tái hiện có kiểm soát.** Chạy lại cùng mode/seed và thay đổi một yếu tố mỗi lần.
7. **Phân loại nguyên nhân.** Application defect, test defect, browser version, rendering, display hoặc CI configuration.
8. **Cập nhật test/environment.** Sửa locator, wait condition, fixture hoặc runner theo nguyên nhân đã xác minh.
9. **Xác minh lại.** Chạy test mục tiêu ở cả hai mode và regression suite phù hợp.
10. **Lưu bằng chứng.** Ghi browser mode, version, viewport, environment, Test Run ID và artifact.

## 16. Checklist trước khi đưa UI test vào CI/CD

**Cấu hình browser và môi trường**

- [ ] Đã xác định browser mode cho từng nhóm test.
- [ ] Browser/driver version và OS image được pin hoặc ghi nhận.
- [ ] Viewport, DPR, locale, timezone và color scheme được kiểm soát.
- [ ] Font và graphics dependency cần thiết đã được cài.
- [ ] Headed runner có display server hoặc virtual display hợp lệ.
- [ ] Browser launch flags chỉ được thêm khi có lý do kỹ thuật rõ ràng.

**Chất lượng test**

- [ ] Cùng test code có thể chạy ở headless và headed khi cần so sánh.
- [ ] Locator dựa trên role/label/test ID ổn định.
- [ ] Test chờ trạng thái thực tế thay vì sleep cố định.
- [ ] Focus, hover, popup, dialog, download và file upload được kiểm tra theo đúng loại UI.
- [ ] Dữ liệu, feature flag và permission nhất quán giữa các mode.
- [ ] Test không phụ thuộc vào việc phát hiện headless/headed nếu điều đó không thuộc yêu cầu sản phẩm.

**Bằng chứng và vận hành**

- [ ] Có screenshot/trace/video khi fail theo chính sách lưu trữ.
- [ ] Report ghi browser mode, version, viewport và Test Run ID.
- [ ] Visual baseline được tạo trên môi trường chuẩn hóa.
- [ ] Concurrency phù hợp với CPU, RAM và display capacity.
- [ ] Driver/browser process được đóng sau mỗi execution.
- [ ] Lỗi chỉ xuất hiện ở một mode được giữ lại và điều tra, không bị che bằng đổi mode.
- [ ] CI có smoke/regression headless và headed subset theo rủi ro.

Đối chiếu headless với headed giúp nhóm hiểu test đang xác minh hành vi browser trong điều kiện nào. Khi chuẩn hóa browser, viewport, font, dữ liệu và readiness, đồng thời lưu trace/screenshot cho từng lần chạy, nhóm có thể tận dụng headless để mở rộng regression trong CI và dùng headed để điều tra các vấn đề tương tác hoặc hiển thị mà không làm mất dấu khác biệt môi trường.
