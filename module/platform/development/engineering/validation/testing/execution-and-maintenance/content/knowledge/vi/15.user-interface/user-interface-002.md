# Chờ trạng thái giao diện ổn định bằng điều kiện quan sát được

Kiểm thử giao diện thường thất bại khi test thao tác nhanh hơn quá trình trình duyệt cập nhật trang. Nút đã xuất hiện nhưng chưa bật, spinner vừa biến mất nhưng dữ liệu chưa render xong, một modal đang đóng animation hoặc danh sách được cập nhật sau khi API trả response. Nếu test dùng `sleep` một khoảng thời gian cố định, kết quả có thể pass trên máy nhanh nhưng fail trên CI hoặc khi hệ thống tải cao.

**Chờ trạng thái giao diện ổn định** là việc chỉ thực hiện bước tiếp theo khi một điều kiện có ý nghĩa đối với test đã được quan sát và duy trì theo yêu cầu. Điều kiện có thể là phần tử hiển thị, nút được bật, nội dung đúng, overlay đã biến mất, URL đã đổi, layout đã ngừng dịch chuyển hoặc dữ liệu nghiệp vụ đã xuất hiện. Thời gian chờ phải hữu hạn; khi hết hạn, test cần cung cấp bằng chứng để xác định trạng thái cuối.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, chờ theo điều kiện quan sát được giúp kết quả kiểm thử có thể tái lập và truy vết qua các môi trường. Điều quan trọng là xác định trạng thái nào chứng minh hành động đã hoàn tất, chọn đúng điều kiện để chờ và ghi nhận bằng chứng khi điều kiện không xuất hiện.

## 1. Vì sao giao diện cần chờ?

Trình duyệt và ứng dụng web thực hiện nhiều công việc bất đồng bộ: tải tài nguyên, gọi API, cập nhật DOM, tính toán layout, chạy animation, xử lý event và render lại component. Một thao tác của test có thể khởi động chuỗi công việc này nhưng không đợi toàn bộ chuỗi hoàn tất.

Ví dụ, khi người dùng nhấn “Lưu”:

1. Trình duyệt gửi request.
2. Ứng dụng hiển thị spinner và tạm khóa nút.
3. Server lưu dữ liệu.
4. Response trở về trình duyệt.
5. Ứng dụng cập nhật state và render nội dung mới.
6. Spinner biến mất, nút được bật lại và thông báo thành công xuất hiện.

Nếu test chỉ chờ nút xuất hiện, nó có thể thao tác khi nút vẫn bị disable. Nếu chỉ chờ spinner biến mất, nó có thể đọc nội dung cũ trước khi component render lại. Nếu chỉ chờ response HTTP, nó có thể đi trước bước cập nhật giao diện.

Các nguyên nhân phổ biến khác:

- Font, ảnh hoặc dữ liệu tải chậm làm kích thước và vị trí phần tử thay đổi.
- SPA cập nhật DOM sau khi route đã đổi.
- Debounce/throttle trì hoãn việc tìm kiếm hoặc validation.
- WebSocket hoặc polling cập nhật trạng thái sau request ban đầu.
- Menu, dialog và tooltip có animation.
- Overlay, toast hoặc loading mask chặn tương tác trong một khoảng thời gian.
- Danh sách ảo hóa chỉ render các item đang nằm trong viewport.
- CI runner có CPU, RAM hoặc network khác máy phát triển.

## 2. Phân biệt “đã xuất hiện” với “đã sẵn sàng”

Một phần tử có mặt trong DOM chưa chắc người dùng có thể tương tác với nó. Trạng thái sẵn sàng cần được định nghĩa theo hành vi đang kiểm tra.

| Trạng thái | Ý nghĩa | Khi nào hữu ích |
|---|---|---|
| Attached | Phần tử tồn tại trong DOM | Xác nhận component đã được tạo hoặc selector đã tìm thấy node. |
| Visible | Phần tử hiển thị theo quy tắc của công cụ | Đọc nội dung hoặc kiểm tra giao diện. |
| Enabled | Control được bật và không bị disable | Trước khi click hoặc nhập liệu. |
| Editable | Trường nhập liệu có thể nhận dữ liệu | Trước khi fill/type. |
| Receives events | Phần tử có thể nhận pointer event tại vị trí tương tác | Tránh click vào phần tử bị overlay che. |
| Stable | Vị trí/kích thước không còn thay đổi theo tiêu chí của công cụ | Khi layout hoặc animation có thể làm click sai vị trí. |
| Hidden/detached | Phần tử bị ẩn hoặc rời DOM | Xác nhận spinner, dialog hoặc overlay đã đóng. |
| Correct content/state | Nội dung, thuộc tính hoặc trạng thái nghiệp vụ đã đạt giá trị mong đợi | Sau thao tác lưu, tìm kiếm, lọc hoặc chuyển trạng thái. |

“Ổn định” không có nghĩa mọi network request đã kết thúc hoặc toàn bộ trang không còn thay đổi. Một dashboard có thể liên tục nhận dữ liệu mới nhưng nút “Tạo báo cáo” vẫn sẵn sàng. Chờ đúng điều kiện cần cho test thường chính xác và nhanh hơn chờ trang ở trạng thái hoàn toàn tĩnh.

## 3. Chọn điều kiện theo hành vi cần xác minh

Trước khi viết wait, hãy mô tả trạng thái đích bằng một câu có thể kiểm chứng:

- “Sau khi mở form, trường Email hiển thị và có thể nhập.”
- “Sau khi lưu, thông báo `Đã lưu` xuất hiện và mã hồ sơ mới được hiển thị.”
- “Sau khi chọn bộ lọc, danh sách chỉ chứa đơn thuộc trạng thái `PENDING`.”
- “Khi dialog đóng, overlay không còn chặn nút phía sau.”
- “Sau khi gửi yêu cầu, URL chuyển sang trang chi tiết có đúng mã đơn.”

Tránh điều kiện mơ hồ như “đợi trang tải xong” nếu không chỉ rõ dấu hiệu nào chứng minh ứng dụng đã sẵn sàng. `document.readyState === 'complete'` chỉ nói về trạng thái tải tài liệu và tài nguyên theo trình duyệt; nó không chứng minh request nghiệp vụ, render SPA hoặc xử lý nền đã hoàn tất.

## 4. Các kiểu chờ thường gặp

### Chờ theo sự kiện

Đăng ký chờ một sự kiện hoặc response trước khi kích hoạt thao tác có thể tạo ra nó. Ví dụ, bắt đầu chờ response của `POST /orders`, sau đó click nút gửi. Cách này tránh bỏ lỡ response xảy ra quá nhanh trước khi listener được đăng ký.

### Chờ theo trạng thái phần tử

Chờ locator đạt trạng thái visible, hidden, attached, detached, enabled hoặc editable. Dùng khi điều kiện cần kiểm tra nằm trực tiếp trên UI element.

### Chờ theo nội dung hoặc thuộc tính

Chờ text, value, attribute, class hoặc ARIA state đạt giá trị mong đợi. Cách này phù hợp với thông báo, trạng thái đơn hàng, bộ lọc và validation.

### Chờ theo điều kiện ứng dụng

Chờ một trạng thái có ý nghĩa nghiệp vụ, ví dụ bản ghi có mã xác định xuất hiện trong bảng hoặc badge chuyển thành `Approved`. Đây thường là bằng chứng tốt hơn việc chỉ chờ spinner biến mất.

### Chờ theo thời gian có giới hạn

Polling một điều kiện cho đến khi đúng hoặc hết timeout. Dùng khi thời điểm hoàn tất không biết trước, chẳng hạn cập nhật qua WebSocket hoặc job nền. Polling cần có timeout, interval và thông tin chẩn đoán.

Không dùng một loại wait cho mọi tình huống. Chờ response API không thay thế kiểm tra nội dung UI; chờ phần tử visible cũng không chứng minh dữ liệu đã được lưu.

## 5. Trình tự chờ trước và sau thao tác

Một test ổn định thường có ba phần:

1. **Chờ điều kiện trước thao tác:** phần tử đúng đã hiển thị, được bật và có thể tương tác.
2. **Thực hiện thao tác:** click, fill, select hoặc gửi form đúng một lần theo kịch bản.
3. **Chờ kết quả sau thao tác:** xác minh response hoặc trạng thái giao diện thể hiện hành vi đã hoàn tất.

```mermaid
flowchart TD
    A[Định nghĩa trạng thái đích] --> B[Chờ điều kiện trước thao tác]
    B --> C{Điều kiện đạt trong timeout?}
    C -->|Không| X[Thu bằng chứng và báo timeout]
    C -->|Có| D[Thực hiện thao tác]
    D --> E[Chờ response hoặc state transition]
    E --> F{Kết quả mong đợi xuất hiện?}
    F -->|Không| Y[Thu DOM, screenshot, log và trạng thái cuối]
    F -->|Có| G[Đối chiếu expected/actual và lưu bằng chứng]
```

Không lặp lại thao tác ghi chỉ vì kết quả UI chưa xuất hiện. Request đầu có thể đã được server xử lý dù response hoặc render bị chậm. Nếu cần retry một hành động không idempotent, phải kiểm tra trạng thái trước hoặc dùng idempotency key theo hợp đồng.

## 6. Playwright: locator và auto-wait

Playwright tự chờ một số điều kiện actionability trước các thao tác như `click()` và `fill()`. Với click, Playwright kiểm tra các điều kiện liên quan như phần tử hiển thị, ổn định, nhận pointer event và được bật. Vì vậy, nên dùng `Locator` thay vì tìm element một lần rồi giữ handle quá lâu.

Ví dụ:

```ts
import { test, expect } from '@playwright/test';

test('lưu hồ sơ và hiển thị thông báo thành công', async ({ page }) => {
  await page.goto('/profiles/new');

  const emailInput = page.getByLabel('Email');
  const saveButton = page.getByRole('button', { name: 'Lưu' });

  await expect(emailInput).toBeVisible();
  await expect(emailInput).toBeEditable();
  await emailInput.fill('qa-run-8421@example.test');

  await expect(saveButton).toBeEnabled();
  await saveButton.click();

  await expect(page.getByRole('status'))
    .toHaveText('Đã lưu');
  await expect(page.getByTestId('profile-email'))
    .toHaveText('qa-run-8421@example.test');
});
```

Các web-first assertion như `toBeVisible()`, `toHaveText()` và `toBeEnabled()` tự retry cho tới khi điều kiện đạt hoặc timeout. Timeout assertion có thể được cấu hình trong Playwright config hoặc ở assertion cụ thể. Giá trị email trong ví dụ chỉ là dữ liệu giả dành cho test.

Auto-wait của action không thay thế assertion hậu điều kiện. `click()` hoàn tất có nghĩa thao tác click đã được thực hiện theo điều kiện actionability của Playwright; nó không chứng minh nghiệp vụ lưu thành công. Test vẫn cần xác minh thông báo, record ID hoặc trạng thái cuối theo yêu cầu.

## 7. Playwright: chờ response và trạng thái UI

Khi thao tác kích hoạt một request cụ thể, đăng ký chờ response trước khi thực hiện thao tác:

```ts
const responsePromise = page.waitForResponse(response =>
  response.url().endsWith('/api/profiles') &&
  response.request().method() === 'POST'
);

await page.getByRole('button', { name: 'Lưu' }).click();

const response = await responsePromise;
expect(response.status()).toBe(201);

await expect(page.getByRole('status')).toHaveText('Đã lưu');
```

Điều kiện response nên đủ cụ thể để không bắt nhầm request khác tới cùng endpoint. Nếu ứng dụng có nhiều request `POST /api/profiles` chạy đồng thời, có thể lọc thêm theo payload, query, header hoặc correlation ID.

Response `201` chỉ xác minh API response theo hợp đồng. Assertion UI sau đó vẫn cần thiết nếu test đang kiểm tra hành vi giao diện. Nếu API trả `202 Accepted`, cần chờ trạng thái xử lý cuối riêng thay vì giả định công việc nền đã hoàn tất ngay.

## 8. Playwright: chờ locator, URL và nội dung

Có thể chờ một trạng thái cụ thể của locator:

```ts
const spinner = page.getByTestId('loading-indicator');
const resultList = page.getByRole('list', { name: 'Kết quả tìm kiếm' });

await expect(spinner).toBeHidden();
await expect(resultList).toBeVisible();
await expect(resultList.getByRole('listitem')).toHaveCount(3);
```

Nếu thao tác điều hướng, chờ URL hoặc heading đích:

```ts
await page.getByRole('link', { name: 'Chi tiết đơn hàng' }).click();

await expect(page).toHaveURL(/\/orders\/[^/]+$/);
await expect(page.getByRole('heading', { name: 'Chi tiết đơn hàng' }))
  .toBeVisible();
```

Chỉ chờ spinner ẩn có thể chưa đủ nếu spinner không được render trong một số nhánh hoặc biến mất trước khi nội dung mới xuất hiện. Kết hợp với assertion trên kết quả thực tế giúp xác nhận ứng dụng đã đạt trạng thái cần thiết.

## 9. Playwright: chờ trạng thái ứng dụng bất đồng bộ

Một số UI cập nhật sau khi server xử lý job nền hoặc nhận message. Khi đó, có thể dùng `expect.poll` để kiểm tra một giá trị quan sát được qua API hoặc UI:

```ts
await expect.poll(async () => {
  return await page.getByTestId('order-status').textContent();
}, {
  timeout: 15_000,
  intervals: [200, 500, 1_000]
}).toBe('CONFIRMED');
```

Ví dụ dùng Playwright Test. Timeout 15 giây và các interval chỉ minh họa; hãy căn cứ vào hợp đồng/SLO và tốc độ môi trường test. Nếu poll một API trạng thái, lọc theo ID duy nhất của test run và xác minh response hợp lệ. Không poll một endpoint rộng có thể trả về dữ liệu của run khác.

Với event hoặc WebSocket, có thể chờ tín hiệu cụ thể rồi mới kiểm tra UI. Tuy nhiên, nếu mục tiêu là xác minh người dùng nhìn thấy trạng thái, assertion cuối vẫn nên đọc UI chứ không dừng ở việc event đã đến.

## 10. Vì sao không nên phụ thuộc vào `networkidle`?

`networkidle` thường được hiểu là trình duyệt không còn request mạng trong một khoảng thời gian ngắn. Đây không phải điều kiện tổng quát chứng minh ứng dụng đã sẵn sàng.

Các ứng dụng hiện đại có thể giữ kết nối WebSocket, analytics, long polling, telemetry hoặc request nền liên tục. Một trang có thể không bao giờ đạt network idle dù giao diện đã dùng được. Ngược lại, network có thể yên trong chốc lát trước khi một timer hoặc callback bắt đầu cập nhật UI.

Playwright hỗ trợ các load state như `domcontentloaded`, `load` và `networkidle`, nhưng nên chọn theo mục đích:

- `domcontentloaded`: tài liệu HTML đã được parse.
- `load`: sự kiện load của trang đã xảy ra.
- `networkidle`: mạng đạt điều kiện idle mà Playwright định nghĩa trong khoảng thời gian liên quan.

Với SPA, hãy chờ locator, nội dung, URL hoặc trạng thái nghiệp vụ cụ thể. Dùng load state như một mốc điều hướng khi cần, không dùng nó làm bằng chứng duy nhất rằng ứng dụng đã hoàn tất xử lý.

## 11. Selenium: explicit wait với WebDriverWait

Selenium cung cấp `WebDriverWait` để chờ một điều kiện dựa trên trạng thái trình duyệt. Đây thường là lựa chọn phù hợp hơn việc gọi `Thread.sleep()`.

Ví dụ Java:

```java
WebDriverWait wait = new WebDriverWait(driver, Duration.ofSeconds(10));

By saveButton = By.id("save-profile");
By successMessage = By.cssSelector("[role='status']");

WebElement email = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("email"))
);
email.sendKeys("qa-run-8421@example.test");

WebElement button = wait.until(
    ExpectedConditions.elementToBeClickable(saveButton)
);
button.click();

String message = wait.until(
    ExpectedConditions.visibilityOfElementLocated(successMessage)
).getText();

assertEquals("Đã lưu", message);
```

`visibilityOfElementLocated` chờ phần tử được tìm thấy và hiển thị. `elementToBeClickable` thường kiểm tra phần tử visible và enabled; nó không bảo đảm mọi animation hoặc overlay tùy biến của ứng dụng đã kết thúc. Nếu ứng dụng có overlay, cần chờ overlay biến mất hoặc chờ một điều kiện nhận tương tác phù hợp trước khi click.

## 12. Selenium: FluentWait và điều kiện tùy chỉnh

`FluentWait` cho phép cấu hình timeout, polling interval và loại exception được bỏ qua trong lúc chờ. Nó hữu ích khi cần một điều kiện quan sát riêng, ví dụ trạng thái loading đã biến mất và kết quả mới có mặt.

```java
Wait<WebDriver> wait = new FluentWait<>(driver)
    .withTimeout(Duration.ofSeconds(12))
    .pollingEvery(Duration.ofMillis(250))
    .ignoring(NoSuchElementException.class);

WebElement result = wait.until(webDriver -> {
    WebElement element = webDriver.findElement(
        By.cssSelector("[data-testid='order-status']")
    );

    if (element.isDisplayed() && "CONFIRMED".equals(element.getText())) {
        return element;
    }
    return null;
});
```

Ví dụ minh họa một điều kiện tùy chỉnh. Chỉ bỏ qua exception dự kiến trong giai đoạn chờ; không bỏ qua mọi exception vì có thể che lỗi selector, lỗi session hoặc lỗi ứng dụng. Khi hết timeout, nên ghi lại điều kiện cuối và exception gần nhất.

## 13. Selenium: stale element và DOM thay thế

Trong SPA, framework có thể thay thế node DOM sau khi cập nhật state. Một `WebElement` đã tìm thấy trước đó có thể trở thành stale khi test tiếp tục dùng nó.

Nguyên nhân thường gặp:

- Component render lại sau response.
- Danh sách được thay bằng một tập node mới.
- Modal bị đóng và mở lại.
- Điều hướng thay đổi document hoặc frame.

Khi DOM có thể thay đổi, lưu `By` locator và tìm phần tử mới bên trong điều kiện wait thay vì giữ `WebElement` cũ quá lâu. Selenium có `ExpectedConditions.stalenessOf(element)` để chờ element cũ rời DOM và `refreshed(...)` để đánh giá lại một điều kiện khi phần tử được render lại.

```java
WebElement oldResult = driver.findElement(By.id("search-results"));
driver.findElement(By.id("search-button")).click();

wait.until(ExpectedConditions.stalenessOf(oldResult));

WebElement newResult = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("search-results"))
);
assertTrue(newResult.getText().contains("Kết quả mới"));
```

Chỉ chờ stale không chứng minh nội dung mới đã sẵn sàng; ví dụ tiếp tục chờ element mới và đối chiếu text. Không bắt `StaleElementReferenceException` rồi tiếp tục thao tác trên cùng element cũ.

## 14. Selenium: tránh trộn implicit wait và explicit wait

Implicit wait là thời gian mặc định WebDriver chờ khi tìm element. Explicit wait chờ một điều kiện cụ thể. Khi trộn hai cơ chế, mỗi lần `findElement` bên trong explicit wait có thể tiêu tốn implicit wait, khiến thời gian thực tế vượt xa timeout dự kiến.

Đối với suite cần điều kiện chờ rõ ràng, nên đặt implicit wait về 0 hoặc không dùng implicit wait, rồi dùng `WebDriverWait`/`FluentWait` cho từng trạng thái cần kiểm tra. Giữ một chiến lược nhất quán để timeout có ý nghĩa và dễ chẩn đoán.

Không cấu hình implicit wait rất dài để “chữa” lỗi không tìm thấy element. Điều đó làm mọi lần tìm locator chậm và có thể che nguyên nhân thật như sai selector, sai module UI hoặc điều kiện chưa được xác định.

## 15. Chờ overlay, spinner và animation

Overlay và spinner thường chặn tương tác trong khi ứng dụng xử lý. Chỉ chờ phần tử đích visible có thể không đủ nếu overlay vẫn nằm phía trên.

Một trình tự phù hợp:

1. Xác nhận action đã khởi động đúng request hoặc trạng thái loading.
2. Chờ spinner/overlay biến mất theo locator cụ thể.
3. Chờ phần tử đích enabled và nhận được tương tác.
4. Thực hiện click/fill.
5. Chờ kết quả sau thao tác.

Playwright auto-wait kiểm tra actionability của thao tác click, bao gồm điều kiện phần tử nhận event. Tuy vậy, nếu overlay của ứng dụng không được phản ánh đúng trong hit-testing hoặc có animation tùy biến, assertion trên overlay vẫn hữu ích. Selenium thường cần explicit wait cho overlay hidden và control clickable.

Không chờ mọi animation trên trang nếu chỉ một dialog đang ảnh hưởng test. Nếu animation gây ra layout shift, có thể giảm animation trong cấu hình test được kiểm soát, nhưng vẫn nên giữ một số kiểm tra phù hợp để phát hiện lỗi tương tác thực tế.

## 16. Chờ layout ổn định và phần tử không còn dịch chuyển

Một element có thể visible và enabled nhưng vị trí vẫn đang thay đổi do ảnh/font tải chậm, banner xuất hiện hoặc animation. Khi click theo tọa độ, test có thể tác động nhầm phần tử.

Playwright có kiểm tra `stable` trong actionability: bounding box của phần tử không thay đổi trong ít nhất hai frame liên tiếp trước khi thực hiện một số action. Đây là định nghĩa kỹ thuật của Playwright, không phải cam kết rằng toàn bộ trang đã ổn định.

Với Selenium, không có một ExpectedCondition tổng quát tương đương cho mọi layout. Có thể dùng locator semantic và click bằng WebDriver thay vì tọa độ; nếu cần kiểm tra geometry, đo bounding rectangle qua JavaScript ở các lần poll liên tiếp và chỉ tiếp tục khi sai khác nằm trong ngưỡng đã định. Cần cân nhắc device scale, animation và font rendering để tránh ngưỡng quá chặt.

Không nên tự viết một hàm “ổn định” dựa trên một lần đọc bounding box. Cần quan sát nhiều mẫu trong một khoảng có giới hạn, đồng thời xác định phần tử nào thực sự quan trọng với test.

## 17. Chờ dữ liệu sau tìm kiếm, lọc và debounce

Các trường tìm kiếm thường có debounce để giảm số request. Khi test nhập từ khóa, request có thể chỉ được gửi sau một khoảng chờ; kết quả có thể cập nhật sau response.

Test nên chờ kết quả có dấu hiệu rõ:

- URL/query parameter chứa từ khóa mong đợi nếu đó là hợp đồng điều hướng.
- Request tìm kiếm tương ứng đã hoàn tất nếu cần kiểm tra API.
- Loading indicator biến mất.
- Kết quả hiển thị đúng từ khóa hoặc đúng record ID.
- Empty state xuất hiện khi không có kết quả.

Không chờ một số mili giây cố định sau khi gõ. Chờ nội dung hoặc state transition cần kiểm tra. Với kết quả ảo hóa, có thể phải scroll tới vùng chứa item trước khi locator có thể tìm thấy node đang được render.

## 18. Chờ dialog, menu và trạng thái đóng

Dialog và menu có thể đóng bằng click, phím Escape, chọn item hoặc hành động bên ngoài. Test cần xác định kết quả đóng theo accessibility và DOM.

Ví dụ với Playwright:

```ts
const dialog = page.getByRole('dialog', { name: 'Xác nhận xóa' });
await expect(dialog).toBeVisible();

await dialog.getByRole('button', { name: 'Hủy' }).click();

await expect(dialog).toBeHidden();
await expect(page.getByRole('button', { name: 'Tạo mới' }))
  .toBeEnabled();
```

Dialog hidden chưa chắc overlay đã rời DOM hoặc không còn chặn click. Nếu ứng dụng giữ backdrop riêng, xác minh backdrop hidden/detached hoặc kiểm tra thao tác tiếp theo có thể nhận tương tác. Chờ đúng locator theo vai trò/accessibility giúp test ít phụ thuộc vào cấu trúc CSS nội bộ.

## 19. Timeout: chọn giới hạn và phân cấp hợp lý

Timeout quá ngắn làm test fail khi môi trường dao động bình thường. Timeout quá dài làm feedback chậm và che lỗi thực sự. Hãy xác định timeout theo loại điều kiện và hợp đồng.

| Loại chờ | Cơ sở đặt timeout |
|---|---|
| Locator/actionability | Thời gian render và tương tác bình thường của component trong môi trường test |
| API response | Timeout của API/SLO và mục tiêu của test |
| Navigation | Thời gian điều hướng theo môi trường, không đồng nhất với thời gian render nội dung SPA |
| Background job | SLA/SLO hoặc acceptance criteria cho công việc nền |
| Animation | Thời lượng animation được thiết kế, cộng biên hợp lý của runner |
| Toàn bộ test | Ngân sách thời gian cho setup, hành động, wait và cleanup |

Timeout của một assertion không nên lớn hơn timeout toàn test theo cách khiến lỗi chỉ được báo ở cấp suite mà không còn thời gian thu bằng chứng. Có thể đặt timeout mặc định ở config và override cho một số thao tác có căn cứ. Ghi lại giá trị timeout thực tế trong report hoặc test configuration.

Khi một điều kiện hết hạn, đừng chỉ tăng timeout ngay. Trước tiên kiểm tra trạng thái cuối: selector có đúng không, request có được gửi không, response ra sao, overlay còn không, DOM có thay đổi không và runner có quá tải không.

## 20. Phân biệt timeout sản phẩm với timeout của test

Timeout chờ UI và timeout của ứng dụng là hai giới hạn khác nhau:

- **Application timeout:** thời hạn sản phẩm chờ server, dependency hoặc thao tác nghiệp vụ.
- **Navigation/request timeout:** giới hạn của browser automation khi chờ navigation hoặc network response.
- **Assertion/wait timeout:** giới hạn test chờ một trạng thái UI.
- **Test timeout:** giới hạn tổng thời gian cho test case.
- **CI job timeout:** giới hạn pipeline/runner.

Nếu test timeout ở 10 giây trong khi sản phẩm được phép xử lý trong 30 giây, test có thể báo lỗi giả. Ngược lại, nếu test chờ 2 phút trong khi yêu cầu là kết quả phải xuất hiện trong 5 giây, test đang che một vi phạm SLO. Các giới hạn phải nhất quán với mục tiêu kiểm thử.

## 21. Xử lý lỗi khi điều kiện chờ không đạt

Khi wait timeout, lưu bằng chứng trước khi browser hoặc test context bị đóng:

- URL hiện tại và navigation history nếu có.
- Screenshot toàn trang và vùng component liên quan.
- DOM snapshot hoặc locator state cuối cùng.
- Text, attribute, enabled/visible state của phần tử đích.
- Request/response liên quan, status code và thời gian.
- Browser console error và page error.
- Trace của Playwright hoặc log WebDriver.
- Timestamp, test ID, run ID, build, browser version và viewport.
- Điều kiện chờ, timeout, polling interval và số lần đánh giá.

Không lưu cookie, access token, password hoặc dữ liệu cá nhân thật vào artifact. Screenshot và DOM có thể chứa thông tin nhạy cảm; cần dùng tài khoản/dữ liệu test và redaction theo chính sách của môi trường.

## 22. Phân tích nguyên nhân UI wait thất bại

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| Locator không tìm thấy | Selector sai, component chưa render, sai frame/shadow root hoặc route sai | DOM snapshot, URL, locator count và console log |
| Element visible nhưng click timeout | Element bị overlay che, disabled, animation hoặc vị trí thay đổi | Screenshot, overlay state, bounding box và actionability log |
| Spinner ẩn nhưng dữ liệu cũ | UI cập nhật nhiều bước hoặc spinner không đại diện trạng thái cuối | Response, record ID, text và app state |
| Test đọc text quá sớm | Chưa chờ render/async state | DOM trước/sau, response timing và assertion trace |
| Stale element | DOM node bị thay thế sau rerender/navigation | Locator strategy, rerender timing và DOM snapshot |
| Test pass local, fail CI | Tốc độ, viewport, font, browser version, CPU/network hoặc dữ liệu khác | Trace, video, screenshot, runner metrics và build metadata |
| Wait đôi lúc hết hạn | Race condition, dependency chậm, selector không ổn định hoặc timeout không phù hợp | Phân phối thời gian, log theo run ID và điều kiện cuối |
| Click gửi form hai lần | Retry action khi response chậm hoặc click bị lặp | Network log, request ID, record count và idempotency behavior |

Phân loại lỗi trước khi sửa. Selector sai cần sửa locator; overlay cần chờ trạng thái overlay; API chậm cần điều tra dependency/SLO; UI không cập nhật dù response thành công có thể là defect sản phẩm. Một wait timeout không tự động chứng minh lỗi nằm ở test hoặc ở ứng dụng.

## 23. Retry và chống flaky test

Một số framework hỗ trợ retry toàn bộ test khi fail. Retry có thể giúp thu thập tín hiệu về flakiness, nhưng không phải cách sửa đồng bộ UI.

Nguyên tắc:

- Ưu tiên web-first assertion và explicit wait theo điều kiện.
- Không retry click, submit hoặc thao tác ghi khi chưa biết lần đầu đã được xử lý chưa.
- Chỉ retry hành động có tính idempotent hoặc có cơ chế xác minh trạng thái trước.
- Không dùng retry toàn test để biến kết quả không ổn định thành pass mà không lưu lần fail đầu.
- Ghi rõ retry attempt, trạng thái cuối và artifact của từng attempt.
- Tìm nguyên nhân gốc: selector, overlay, network, state leakage, dữ liệu, animation hoặc môi trường.

Với Playwright, có thể bật retry ở cấp project/CI để thu thập dữ liệu flake, nhưng report phải thể hiện test đã fail ở attempt trước. Với Selenium, nên xây explicit wait và điều kiện idempotent thay vì bọc mọi thao tác trong vòng lặp retry chung.

## 24. Tổ chức helper chờ có thể bảo trì

Nếu nhiều test lặp lại cùng một điều kiện, có thể đưa wait vào page object hoặc component object. Helper nên mô tả trạng thái nghiệp vụ/UI, không chỉ tên chung chung như `waitForPage()`.

Ví dụ:

```ts
class OrderPage {
  constructor(private readonly page: Page) {}

  async waitUntilOrderIsConfirmed(orderId: string) {
    await expect(this.page.getByTestId('order-id')).toHaveText(orderId);
    await expect(this.page.getByTestId('order-status'))
      .toHaveText('CONFIRMED');
  }
}
```

Helper này nói rõ trạng thái cần đạt. Trong một dự án lớn, locator có thể được scope vào card/order row tương ứng để tránh match nhiều order. Không tạo helper bao trùm mọi loại wait với nhiều cờ boolean khó hiểu; helper nên nhỏ và phản ánh một điều kiện có ý nghĩa.

Không giấu timeout hoặc swallow exception bên trong helper. Khi timeout, lỗi cần nêu locator/điều kiện, thời hạn và trạng thái quan sát được để người đọc có thể điều tra.

## 25. Ví dụ xuyên suốt: tìm kiếm đơn hàng trong SPA

Giả sử trang quản lý đơn hàng có ô tìm kiếm với debounce, gửi API request rồi render danh sách kết quả. Test cần tìm một đơn có mã `ORD-8421-17`.

**Precondition**

- Người dùng test đã đăng nhập và có quyền xem đơn.
- Dữ liệu test có mã đơn duy nhất.
- Trang đang ở module quản lý đơn hàng.
- Viewport và browser được cố định trong cấu hình test.

**Thực thi với Playwright**

```ts
const search = page.getByRole('searchbox', { name: 'Tìm đơn hàng' });
const result = page.getByRole('row', { name: /ORD-8421-17/ });

await expect(search).toBeVisible();
await search.fill('ORD-8421-17');

await expect(result).toBeVisible({ timeout: 10_000 });
await expect(result).toContainText('ORD-8421-17');
await expect(result.getByTestId('order-status')).toHaveText('PENDING');
```

Timeout 10 giây là ví dụ; dùng ngưỡng phù hợp với hợp đồng và môi trường. Nếu kết quả có thể phân trang hoặc virtualize, test cần chờ đúng request/page và scroll tới vùng render phù hợp trước khi kiểm tra row.

**Khi test timeout**

1. Kiểm tra request tìm kiếm có được gửi sau debounce không.
2. Kiểm tra response status và payload có chứa order ID không.
3. Kiểm tra locator row có match đúng bảng và đúng mã đơn không.
4. Kiểm tra loading overlay, empty state hoặc lỗi API có xuất hiện không.
5. Lưu screenshot, DOM, console, network log và timestamp.

Nếu API trả kết quả đúng nhưng row không xuất hiện, có thể lỗi nằm ở mapping/render/filter phía UI. Nếu request không được gửi, kiểm tra event handler/debounce. Nếu API trả rỗng do dữ liệu chưa được seed đúng, đây là lỗi precondition hoặc test data. Bằng chứng giúp phân biệt các nguyên nhân này.

## 26. Những anti-pattern cần tránh

- **Dùng `Thread.sleep` hoặc `waitForTimeout` làm cơ chế đồng bộ chính:** thời gian cố định không phản ánh trạng thái ứng dụng.
- **Chờ `document.readyState` rồi giả định SPA đã sẵn sàng:** tài liệu đã tải không có nghĩa request và render nghiệp vụ hoàn tất.
- **Chờ `networkidle` cho mọi trang:** kết nối nền có thể khiến trạng thái này không bao giờ xuất hiện hoặc không liên quan tới điều kiện cần test.
- **Chỉ chờ element attached:** node trong DOM có thể vẫn ẩn hoặc disabled.
- **Chỉ chờ spinner hidden:** nội dung mới có thể chưa được render.
- **Giữ WebElement cũ qua rerender:** gây stale element.
- **Trộn implicit và explicit wait:** làm timeout khó dự đoán.
- **Tăng timeout để che selector sai:** test chậm hơn nhưng không ổn định hơn.
- **Retry thao tác ghi:** có thể tạo bản ghi/giao dịch trùng.
- **Chỉ kiểm tra API response trong UI test:** bỏ sót lỗi hiển thị hoặc trạng thái control.
- **Chỉ kiểm tra toast message:** không chứng minh nội dung hoặc trạng thái cuối đúng.
- **Bỏ qua artifact của lần fail đầu:** mất bằng chứng về flakiness.
- **Dùng selector theo tọa độ hoặc CSS mong manh:** dễ vỡ khi layout thay đổi.

## 27. Checklist chờ trạng thái UI ổn định

**Trước khi thao tác**

- [ ] Xác định locator semantic ổn định theo role, label hoặc test ID.
- [ ] Xác định trạng thái cần có: attached, visible, enabled, editable hoặc receives events.
- [ ] Xác minh overlay/loading state không cản thao tác.
- [ ] Chờ response/event trước thao tác nếu cần đăng ký listener để tránh bỏ lỡ.
- [ ] Timeout có căn cứ và không vượt ngân sách toàn test.

**Sau khi thao tác**

- [ ] Chờ trạng thái kết quả cụ thể, không chỉ chờ action kết thúc.
- [ ] Xác minh text, value, URL, row, badge hoặc business state mong đợi.
- [ ] Với xử lý bất đồng bộ, dùng polling có timeout hữu hạn.
- [ ] Với DOM rerender, tìm lại locator và không dùng element stale.
- [ ] Không retry thao tác ghi khi chưa xác minh trạng thái lần đầu.

**Khi timeout**

- [ ] Ghi điều kiện chờ, timeout và trạng thái cuối.
- [ ] Lưu screenshot, DOM/trace, console và network evidence.
- [ ] Liên kết test ID, run ID, build, browser và viewport.
- [ ] Phân biệt lỗi selector, setup, network, ứng dụng và môi trường.
- [ ] Redact token, cookie, password và dữ liệu nhạy cảm khỏi artifact.

Chờ giao diện ổn định bằng điều kiện quan sát được giúp test bám sát trạng thái người dùng thực sự nhìn thấy và thao tác được. Hãy chọn điều kiện đúng cho từng bước, tận dụng auto-wait và web-first assertion của Playwright hoặc explicit wait của Selenium, đặt timeout hữu hạn và lưu bằng chứng khi chờ thất bại. Khi không dùng thời gian cố định để đoán trạng thái, suite sẽ ít flaky hơn, nhanh hơn và dễ phân tích trong CI/CD.
