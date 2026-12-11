# Cô lập session, cookie, localStorage và dữ liệu người dùng

Kiểm thử giao diện thường chạy nhiều test, nhiều tab và nhiều tài khoản trên cùng một máy hoặc browser process. Nếu các test dùng chung session, cookie hoặc localStorage, một test đăng nhập có thể làm test khác tự động đăng nhập; một test đổi tenant có thể khiến test khác nhìn thấy dữ liệu sai; một test logout có thể xóa trạng thái mà test đang chạy song song cần dùng. Kết quả là test pass khi chạy riêng nhưng flaky khi chạy cả suite.

Cô lập trạng thái người dùng cần xem xét cả dữ liệu trong trình duyệt và dữ liệu phía server. Browser context, cookie jar, localStorage, sessionStorage, IndexedDB, cache và service worker có vòng đời khác nhau. Account, tenant, session server-side và record nghiệp vụ lại được lưu ở hệ thống backend. Chỉ xóa cookie hoặc gọi `localStorage.clear()` không đủ để bảo đảm một người dùng đã được cô lập hoàn toàn.

## 1. Các lớp trạng thái cần phân biệt

Trạng thái người dùng trong một bài test có thể nằm ở nhiều lớp:

| Lớp | Phạm vi chia sẻ | Ví dụ | Cách cô lập thường dùng |
|---|---|---|---|
| Browser process | Có thể chứa nhiều browser context/profile. | Tiến trình Chrome/Firefox. | Quản lý context hoặc session riêng cho từng test/worker. |
| Browser context/profile | Các tab trong cùng context thường dùng chung cookie và storage theo origin. | Playwright `BrowserContext`, profile trình duyệt. | Tạo context/profile mới cho từng test hoặc user. |
| Cookie jar | Chia sẻ giữa các tab trong cùng context theo domain/path và thuộc tính cookie. | Session cookie, refresh token cookie. | Cookie jar riêng; dùng API browser để xóa cookie. |
| localStorage | Theo origin, chia sẻ giữa các tab trong cùng context. | Access token, preference, selected tenant. | Context mới hoặc xóa theo origin. |
| sessionStorage | Theo origin và top-level browsing context (thường là từng tab). | Trạng thái wizard hoặc dữ liệu tạm của tab. | Tab/context mới hoặc xóa trong đúng tab. |
| IndexedDB và Cache Storage | Theo origin trong browser context. | Offline data, cache ứng dụng, bản ghi phía client. | Context mới hoặc cleanup origin-specific. |
| Service worker | Đăng ký theo origin và có thể điều khiển nhiều trang trong context. | Background sync, request interception, offline cache. | Context mới hoặc unregister khi tái sử dụng profile. |
| Session phía server | Được backend quản lý, có thể tồn tại dù browser đã xóa cookie. | Session ID, refresh token record, server-side login state. | Logout/revoke hoặc cleanup qua API quản trị test được phép. |
| Dữ liệu nghiệp vụ | Được lưu trong database/service. | User profile, order, cart, permission, tenant data. | Fixture riêng, owner/run ID và cleanup có phạm vi. |

Điểm quan trọng là phạm vi của từng lớp khác nhau. Hai tab có thể có `sessionStorage` riêng nhưng vẫn dùng chung cookie và `localStorage`. Hai browser context có thể chạy trong cùng một process nhưng có cookie jar và storage riêng. Hai context khác nhau vẫn có thể đăng nhập cùng một account backend và cùng sửa một đơn hàng.

## 2. Browser context và profile là ranh giới cô lập chính

Browser context là một phiên duyệt web độc lập trong browser process. Trong Playwright, mỗi `BrowserContext` có cookie jar và browser storage riêng. Tạo context mới thường là cách đơn giản nhất để bắt đầu test với trạng thái trình duyệt sạch.

```text
                 Browser process
                        |
          +-------------+-------------+
          |                           |
     Context A                   Context B
          |                           |
     Cookie jar A                 Cookie jar B
     localStorage A               localStorage B
     IndexedDB A                  IndexedDB B
          |                           |
     Tab A1, Tab A2               Tab B1, Tab B2
```

Các tab trong Context A có thể chia sẻ cookie và localStorage theo origin. Context B có trạng thái browser riêng. Tuy vậy, nếu A và B cùng đăng nhập bằng một user backend, dữ liệu nghiệp vụ phía server vẫn có thể bị chia sẻ.

### 2.1. Dùng context mới cho mỗi test

Với Playwright Test, fixture `page` mặc định được tạo trong một browser context riêng cho mỗi test. Nếu tự quản lý context, tạo và đóng context trong cùng vòng đời test:

```typescript
import { test, expect } from '@playwright/test';

test('starts with a clean browser session', async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: process.env.BASE_URL!,
  });
  try {
    const page = await context.newPage();
    await page.goto('/account');

    await expect(page.getByRole('heading', { name: 'Sign in' }))
      .toBeVisible();
  } finally {
    await context.close();
  }
});
```

Trong test suite thông thường, ưu tiên fixture `page`/`context` do Playwright Test quản lý để giảm code lifecycle. Chỉ tự tạo context khi cần nhiều user hoặc cần cấu hình khác nhau trong cùng một test.

### 2.2. Không dùng chung page cho nhiều test

Một page có trạng thái điều hướng, tab, form, dialog và storage phụ thuộc context. Chia sẻ page giữa các test khiến kết quả phụ thuộc thứ tự và có thể tạo tương tác bất ngờ khi test chạy song song.

Nếu test cần mở nhiều tab của cùng một người dùng, tạo nhiều page trong cùng context. Nếu test cần hai người dùng khác nhau, tạo hai context độc lập thay vì chỉ mở hai tab.

### 2.3. Đóng context ngay cả khi test thất bại

Đóng context trong fixture teardown hoặc `finally`. Việc đóng context kết thúc các page và giải phóng trạng thái browser thuộc context. Nếu browser process hoặc runner bị kill, teardown trong process có thể không chạy; CI vẫn cần quản lý process và dọn tài nguyên runner sau job.

## 3. Cookie: domain, path và thuộc tính bảo mật

Cookie thường được dùng để duy trì session hoặc lưu token. Cookie có thể được chia sẻ giữa nhiều trang cùng domain theo domain/path rules, nên việc đổi tab không tạo cookie jar mới.

Các thuộc tính cần hiểu:

- `Domain`: xác định host/domain được gửi cookie. Cookie host-only chỉ áp dụng cho host đã tạo nó.
- `Path`: giới hạn URL path mà browser gửi cookie.
- `Expires`/`Max-Age`: thời hạn tồn tại.
- `Secure`: chỉ gửi qua kết nối bảo mật theo quy tắc cookie.
- `HttpOnly`: JavaScript phía trang không đọc được cookie.
- `SameSite`: kiểm soát việc gửi cookie trong ngữ cảnh same-site/cross-site.
- `Partitioned`: hỗ trợ cookie partitioned trong browser có triển khai CHIPS; phạm vi được phân vùng theo top-level site.

Không giả định mọi cookie đều có thể đọc hoặc xóa bằng JavaScript. Cookie `HttpOnly` không xuất hiện trong `document.cookie`; test cần dùng browser automation API hoặc kiểm tra hành vi HTTP tương ứng.

### 3.1. Xóa cookie bằng Playwright

```typescript
const context = await browser.newContext({
  baseURL: process.env.BASE_URL!,
});
try {
  await context.clearCookies();
  const page = await context.newPage();
  await page.goto('/');
  // Thực hiện test với cookie jar đã được làm sạch.
} finally {
  await context.close();
}
```

Trong thực tế, context mới thường đã có cookie jar trống; `clearCookies()` hữu ích khi cố ý tái sử dụng context. API xóa cookie của browser context có thể xóa cả cookie HttpOnly mà JavaScript không thể truy cập.

### 3.2. Kiểm tra cookie session

Nếu mục tiêu test là xác minh cookie có thuộc tính bảo mật đúng, dùng API browser để đọc metadata cookie hoặc kiểm tra `Set-Cookie` response header đã redact. Xác minh các thuộc tính liên quan như `HttpOnly`, `Secure`, `SameSite`, `Path` và `Max-Age` theo yêu cầu bảo mật.

Không ghi giá trị session cookie vào log, screenshot hoặc test report. Nếu cần chứng minh cookie đã thay đổi, so sánh sự hiện diện, tên hoặc thuộc tính cần thiết thay vì in secret value.

### 3.3. Logout và xóa cookie không phải cùng một hành động

Xóa cookie ở browser chỉ làm client ngừng gửi cookie đó. Session phía server có thể vẫn còn hiệu lực cho tới khi hết hạn hoặc bị revoke. Test logout cần xác minh cả:

1. Browser không còn gửi credential session sau logout theo contract.
2. Server đã vô hiệu hóa session/refresh token nếu hệ thống yêu cầu revoke.
3. Request truy cập tài nguyên được bảo vệ sau logout bị từ chối.
4. Back navigation không làm lộ dữ liệu nhạy cảm đã được cache trong trang.

Không kết luận logout an toàn chỉ vì nút logout điều hướng về trang đăng nhập.

## 4. localStorage và sessionStorage

Hai API Web Storage có giao diện tương tự nhưng khác phạm vi và vòng đời.

| Đặc điểm | localStorage | sessionStorage |
|---|---|---|
| Phạm vi | Theo origin trong browser context. | Theo origin và top-level browsing context (thường là tab). |
| Chia sẻ giữa tab | Các tab cùng origin trong cùng context chia sẻ. | Các tab thường có vùng riêng; tab được mở từ tab khác có thể nhận bản sao ban đầu trong một số trường hợp. |
| Vòng đời | Tồn tại qua lần điều hướng và có thể tồn tại giữa các lần mở browser tùy profile. | Gắn với page session/tab và thường mất khi tab đóng. |
| Truy cập JavaScript | Có thể truy cập từ script cùng origin. | Có thể truy cập từ script cùng origin trong tab tương ứng. |
| Dùng phổ biến | Preference, client state, một số token. | Wizard state, dữ liệu tạm theo tab. |

Storage bị ràng buộc bởi origin (scheme, host và port). `https://app.example.test` và `http://app.example.test` là hai origin khác nhau; `app.example.test` và `admin.example.test` cũng khác origin.

### 4.1. Xóa storage theo origin

JavaScript chỉ có thể thao tác storage của origin hiện tại. Cần điều hướng tới đúng origin trước khi gọi:

```typescript
const page = await context.newPage();
await page.goto('https://app.example.test/');

await page.evaluate(() => {
  localStorage.clear();
  sessionStorage.clear();
});
```

`localStorage.clear()` xóa tất cả key của origin hiện tại trong context đó; không dùng trên context chia sẻ nếu test khác cần dữ liệu. `sessionStorage.clear()` chỉ xóa storage của tab/page session hiện tại.

Nếu ứng dụng dùng nhiều origin, phải xử lý từng origin bằng một page phù hợp hoặc tạo context mới. Không thể xóa storage của một origin khác bằng cách gọi `localStorage.clear()` trên trang hiện tại.

### 4.2. Không nhầm localStorage với cookie

Token có thể được lưu trong localStorage hoặc cookie tùy thiết kế. Xóa localStorage không xóa cookie; xóa cookie không xóa localStorage. Nếu test cần xác minh hành vi khi chưa đăng nhập, hãy kiểm tra mọi cơ chế credential mà ứng dụng thực sự dùng.

### 4.3. Storage event và nhiều tab

Thay đổi localStorage ở một tab có thể phát `storage` event tới các document cùng origin khác trong context, ngoại trừ document thực hiện thay đổi. Điều này có thể kích hoạt ứng dụng đồng bộ trạng thái đăng nhập giữa các tab.

Test đa tab cần xác định hành vi mong đợi: logout ở một tab có phải làm tab khác mất session ngay không, hay chỉ khi request tiếp theo bị từ chối? Dùng hai page cùng context để kiểm tra chia sẻ localStorage/cookie của cùng user; dùng hai context để kiểm tra user khác nhau.

## 5. IndexedDB, Cache Storage và service worker

Một số ứng dụng lưu dữ liệu người dùng ngoài Web Storage:

- IndexedDB lưu dữ liệu có cấu trúc và có thể chứa nhiều object store.
- Cache Storage giữ response cho service worker hoặc offline application.
- Service worker có thể intercept request, phục vụ nội dung cache hoặc chạy background sync.
- Cache HTTP của browser và cache ứng dụng có vòng đời riêng.

Xóa localStorage không xóa các loại dữ liệu này. Một test có thể vẫn nhìn thấy dữ liệu cũ dù `localStorage` đã trống vì ứng dụng đọc từ IndexedDB hoặc Cache Storage.

### 5.1. Ưu tiên context/profile mới

Context mới là lựa chọn tốt để cô lập browser storage. Khi phải tái sử dụng persistent profile, cần có cleanup cụ thể cho IndexedDB, Cache Storage và service worker của từng origin. Các thao tác này phụ thuộc browser API và quyền của trang; cần kiểm tra trong đúng môi trường browser được hỗ trợ.

Ví dụ cleanup trong origin hiện tại:

```typescript
await page.evaluate(async () => {
  const registrations = await navigator.serviceWorker.getRegistrations();
  await Promise.all(registrations.map(registration => registration.unregister()));

  const cacheNames = await caches.keys();
  await Promise.all(cacheNames.map(name => caches.delete(name)));

  if ('databases' in indexedDB) {
    const databases = await indexedDB.databases();
    await Promise.all(
      databases
        .filter(database => database.name)
        .map(database => new Promise<void>((resolve, reject) => {
          const request = indexedDB.deleteDatabase(database.name!);
          request.onsuccess = () => resolve();
          request.onerror = () => reject(request.error);
          request.onblocked = () => reject(new Error(
            `Deleting IndexedDB ${database.name} was blocked`
          ));
        }))
    );
  }
});
```

API `indexedDB.databases()` không có ở mọi browser/version cũ; cần feature detection và chiến lược riêng nếu browser target không hỗ trợ. Xóa database có thể bị chặn khi tab/worker khác còn mở connection. Trong test suite, đóng page/context sau khi thu thập evidence thường an toàn hơn việc cố xóa storage đang được ứng dụng sử dụng.

## 6. Authentication state và storageState

Để tiết kiệm thời gian, test suite đôi khi đăng nhập một lần rồi lưu trạng thái xác thực để tạo context cho các test. Playwright hỗ trợ lưu và nạp storage state.

```typescript
// Tạo auth state bằng một context riêng.
const authContext = await browser.newContext({
  baseURL: process.env.BASE_URL!,
});
try {
  const page = await authContext.newPage();
  await page.goto('/login');
  await page.getByLabel('Email').fill('qa-user@example.test');
  await page.getByLabel('Password').fill(process.env.QA_TEST_PASSWORD!);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Dashboard' }))
    .toBeVisible();

  await authContext.storageState({ path: 'playwright/.auth/user.json' });
} finally {
  await authContext.close();
}

// Dùng state cho một context test độc lập.
const userContext = await browser.newContext({
  baseURL: process.env.BASE_URL!,
  storageState: 'playwright/.auth/user.json',
});
// Đóng userContext trong fixture teardown hoặc finally sau khi dùng.
```

Đây là ví dụ minh họa; `process.env.QA_TEST_PASSWORD` phải được cấp qua secret store của CI. Không ghi password vào source, YAML test fixture hoặc report.

### 6.1. Storage state là credential nhạy cảm

File storage state có thể chứa cookie và localStorage token. Xem nó như secret:

- Đặt trong thư mục được gitignore.
- Không commit lên repository hoặc đính kèm artifact công khai.
- Giới hạn quyền đọc và retention.
- Dùng account test có quyền tối thiểu.
- Tạo state mới khi credential bị revoke hoặc hết hạn.
- Không dùng state của một user cho test khác user.

### 6.2. storageState không đại diện cho mọi browser state

Storage state thường lưu cookie và localStorage theo hỗ trợ của Playwright; có tùy chọn để lưu IndexedDB ở các phiên bản hỗ trợ. Nó không phải bản sao toàn bộ profile browser. `sessionStorage`, service worker, Cache Storage, tab history và mọi trạng thái UI không tự động được khôi phục chỉ bằng file này.

Nếu test cần `sessionStorage`, hãy khởi tạo nó rõ ràng trong context/page mới bằng script phù hợp với origin, hoặc thực hiện login/flow tạo state trong chính tab. Không dựa vào việc storageState sẽ khôi phục sessionStorage.

### 6.3. Tách auth state theo user và quyền

Tạo state riêng cho từng role hoặc account, ví dụ `buyer`, `support` và `admin`. Không đổi role trong một file state bằng cách chỉnh token hoặc cookie thủ công. Quyền phải được cấp từ hệ thống identity/fixture và xác minh bằng hành vi thực tế.

## 7. Cô lập nhiều người dùng trong cùng một test

Một số luồng cần hai người dùng tương tác, chẳng hạn buyer tạo đơn và support xử lý đơn, hoặc admin thay đổi quyền rồi user thường xác minh truy cập.

### 7.1. Dùng context riêng cho từng user

```typescript
import { test, expect } from '@playwright/test';

test('buyer and support see the same order with different permissions',
  async ({ browser }) => {
    const buyerContext = await browser.newContext({
      baseURL: process.env.BASE_URL!,
      storageState: 'playwright/.auth/buyer.json',
    });
    const supportContext = await browser.newContext({
      baseURL: process.env.BASE_URL!,
      storageState: 'playwright/.auth/support.json',
    });

    try {
      const buyerPage = await buyerContext.newPage();
      const supportPage = await supportContext.newPage();

      await buyerPage.goto('/orders');
      await buyerPage.getByRole('button', { name: 'Create order' }).click();
      const orderCode = await readCreatedOrderCode(buyerPage);

      await supportPage.goto(`/support/orders/${orderCode}`);
      await expect(supportPage.getByText(orderCode)).toBeVisible();
    } finally {
      await Promise.all([
        buyerContext.close(),
        supportContext.close(),
      ]);
    }
  }
);
```

Mỗi user có cookie jar và localStorage riêng. Dữ liệu order vẫn là dữ liệu backend dùng chung theo quyền; test cần tạo order riêng theo run ID và cleanup sau khi hoàn tất.

### 7.2. Hai tab không tương đương hai user

Nếu mở hai tab trong cùng context, chúng thường chia sẻ cookie và localStorage. Đăng nhập user B ở tab thứ hai có thể làm tab thứ nhất cũng gửi cookie của user B. Điều này làm test quyền truy cập không hợp lệ.

Để kiểm tra cùng một user ở nhiều tab, dùng nhiều page trong một context. Để kiểm tra hai user, dùng hai context hoặc hai browser profile riêng.

### 7.3. Không dùng chung account mutable giữa worker

Hai context riêng vẫn có thể đăng nhập cùng một account. Nếu test thay đổi preference, cart, password, tenant hoặc session của account đó, worker khác có thể bị ảnh hưởng. Cấp account lease độc quyền cho test cần thay đổi state, hoặc tạo user riêng theo test run.

## 8. Dữ liệu người dùng phía server

Browser storage chỉ là một phần của trạng thái. Backend có thể lưu:

- User profile, role, permission và membership.
- Tenant, organization và cấu hình theo user.
- Session record, refresh token và thiết bị đăng nhập.
- Cart, order, saved search, notification và preference.
- Audit log, login history và security challenge.

Xóa localStorage không xóa những dữ liệu này. Logout cũng không nhất thiết xóa profile, cart hoặc order. Cần phân biệt hành vi sản phẩm với cleanup test.

### 8.1. Dùng fixture và định danh riêng

Tạo user hoặc dữ liệu theo test run bằng business key có thể truy vết, ví dụ:

```text
run_id: run-1842
buyer: qa-buyer-run1842
support: qa-support-run1842
tenant: tenant-run1842
order: order-run1842-01
```

Đây là alias minh họa, không phải credential. Nếu account được cấp từ pool, lưu lease ID và trả lease sau khi reset đúng trạng thái.

### 8.2. Phân quyền và tenant isolation

Đối với test multi-tenant, chuẩn bị tối thiểu hai tenant và user thuộc từng tenant. Xác minh user A không thể đọc hoặc sửa record của tenant B dù biết ID. Không chỉ ẩn menu trên UI; kiểm tra API/backend từ cùng session user để xác nhận authorization được thực thi phía server.

Khi tạo record, gắn tenant ID và owner/run ID. Cleanup phải lọc theo phạm vi sở hữu; không xóa toàn bộ dữ liệu theo user email hoặc tenant chung.

### 8.3. Cleanup dữ liệu server-side

Sau test, xác định rõ dữ liệu cần xóa, dữ liệu cần giữ làm evidence và dữ liệu chuẩn không được thay đổi. Ưu tiên API cleanup hoặc fixture manager được phê duyệt. Nếu dùng SQL, giới hạn bằng run ID/tenant riêng và tôn trọng quan hệ khóa ngoại.

Nếu test đang điều tra defect, có thể giữ record cần thiết với trạng thái retained, owner và expiry. Không giữ session/token sống lâu hơn cần thiết; revoke credential nếu test tạo credential tạm.

## 9. Cô lập trong Selenium/WebDriver

Trong Selenium, một WebDriver session mới thường tạo browser session/profile riêng do driver quản lý. Nên tạo driver cho mỗi test hoặc worker theo fixture lifecycle, sau đó gọi `quit()` trong teardown.

```java
WebDriver driver = new ChromeDriver(options);
try {
    driver.get("https://app.example.test");
    // Test dùng session browser riêng.
} finally {
    driver.quit();
}
```

Nếu tái sử dụng cùng session, có thể xóa cookie và Web Storage trong origin hiện tại:

```java
driver.get("https://app.example.test");
driver.manage().deleteAllCookies();

JavascriptExecutor js = (JavascriptExecutor) driver;
js.executeScript("window.localStorage.clear();");
js.executeScript("window.sessionStorage.clear();");
driver.navigate().refresh();
```

Đoạn code phải điều hướng tới đúng origin trước khi truy cập Web Storage. Theo WebDriver, `deleteAllCookies()` xóa cookie áp dụng cho domain của tài liệu hiện tại trong session đó; `localStorage.clear()` và `sessionStorage.clear()` chỉ xử lý origin/tab hiện tại. Nếu ứng dụng dùng nhiều origin, IndexedDB hoặc service worker, cách reset này chưa đủ. Một WebDriver session mới thường đáng tin cậy hơn việc tái sử dụng profile đã có trạng thái.

Không chia sẻ một WebDriver instance giữa test chạy song song. Mỗi worker cần driver/session riêng; nếu dùng Selenium Grid, mỗi test tạo session mới và kết thúc session đúng cách.

## 10. Cô lập theo test, worker và suite

Không phải tài nguyên nào cũng cần tạo mới cho mỗi test. Chọn scope dựa trên khả năng thay đổi trạng thái và chi phí cấp phát.

| Scope | Dùng khi | Rủi ro cần quản lý |
|---|---|---|
| Theo test method | Test thay đổi session, cookie, user preference hoặc dữ liệu nghiệp vụ. | Tốn thời gian đăng nhập/khởi tạo hơn. |
| Theo test class | Các test dùng cùng fixture bất biến hoặc cùng một luồng được reset rõ ràng. | Test có thể giữ state nếu teardown thiếu. |
| Theo worker | Worker chạy test tuần tự và account/browser context được lease riêng. | State sót giữa các test cùng worker. |
| Theo suite | Chỉ dành cho dữ liệu tham chiếu bất biến hoặc service dùng chung không giữ state người dùng. | Một thay đổi toàn cục có thể ảnh hưởng nhiều test. |

### 10.1. Parallel execution

Khi chạy song song, mỗi test cần browser context riêng và dữ liệu backend có ownership riêng. Không dùng cùng một `storageState` nếu test sẽ mutate account state; không dùng cùng account nếu một test logout hoặc đổi mật khẩu.

Nếu nhiều test cần cùng một user chỉ đọc, có thể dùng cùng auth snapshot nhưng vẫn tạo context riêng cho từng test. Cần xác nhận session server-side cho phép nhiều phiên đồng thời và test không thay đổi trạng thái dùng chung.

### 10.2. Test retry

Khi test được retry sau failure, browser context mới không tự xóa dữ liệu backend do lần thử trước tạo. Dùng run ID và attempt ID để nhận diện dữ liệu; cleanup phải xử lý cả tài nguyên từ attempt thất bại trước đó.

Không dùng cùng một username hoặc order code không idempotent qua nhiều lần retry nếu backend giữ record cũ. Fixture nên có idempotency key hoặc tạo tài nguyên riêng theo attempt, sau đó cleanup theo ownership.

## 11. Kiểm tra logout, session expiry và session fixation

Các test authentication cần phân biệt trạng thái client với trạng thái server.

### 11.1. Logout

Một luồng logout có thể:

1. Gửi request revoke hoặc invalidate session tới backend.
2. Xóa cookie hoặc client token.
3. Xóa user-specific state ở browser nếu sản phẩm yêu cầu.
4. Điều hướng về trang public/login.
5. Từ chối request tiếp theo sử dụng credential cũ.

Test nên lưu dấu hiệu credential đã được revoke mà không ghi giá trị secret. Sau logout, thử truy cập endpoint bảo vệ bằng session cũ và xác minh bị từ chối.

### 11.2. Session expiry

Không chờ thời gian hết hạn thật nếu có cơ chế test clock hoặc cấu hình TTL dành riêng cho test. Dùng token/session có expiry được kiểm soát, hoặc clock injection ở backend. Sau expiry, xác minh request bị từ chối và ứng dụng đưa user về flow đăng nhập phù hợp.

Không thay đổi giờ hệ thống của runner để ép session hết hạn; điều đó có thể ảnh hưởng toàn bộ test process và TLS.

### 11.3. Session fixation và rotation

Nếu ứng dụng rotate session ID sau login hoặc privilege elevation, kiểm tra cookie/session identifier thay đổi theo yêu cầu và session cũ không còn được chấp nhận. Không in session ID vào report; có thể so sánh hai giá trị trong memory rồi chỉ ghi kết luận.

### 11.4. Browser back và cached page

Sau logout, dùng browser back để kiểm tra trang nhạy cảm không tiếp tục hiển thị dữ liệu đã cache nếu yêu cầu bảo mật quy định. Tuy nhiên, nội dung UI còn nằm trong browser memory không chứng minh session phía server vẫn hợp lệ; cần thử request bảo vệ để xác minh authorization.

## 12. Chẩn đoán lỗi rò rỉ trạng thái

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Test tự đăng nhập dù chưa login | Cookie hoặc localStorage từ context/profile cũ. | Tạo context mới, kiểm tra auth state được nạp. |
| User A thấy dữ liệu của user B | Dùng chung account, cookie jar, tenant hoặc backend fixture. | So sánh context, account lease, tenant ID và owner/run ID. |
| Test logout làm test khác fail | Hai test chia sẻ context/account/session. | Tách browser context và account mutable. |
| Xóa localStorage nhưng dữ liệu vẫn còn | Cookie, IndexedDB, Cache Storage hoặc backend state. | Xác định nguồn dữ liệu thực tế và cleanup đúng lớp. |
| Test pass riêng nhưng fail song song | Shared account, browser profile, localStorage hoặc record backend. | Gắn worker/run ID và kiểm tra ownership/parallel fixture. |
| Test fail sau retry | Backend data từ attempt trước còn tồn tại. | Dùng attempt ID và cleanup tài nguyên cũ theo owner. |
| Logout xong vẫn gọi API được | Server session chưa revoke hoặc token khác còn hiệu lực. | Thử request bảo vệ với credential cũ và kiểm tra server revocation. |
| Tab thứ hai đổi user làm tab đầu đổi theo | Cookie/localStorage dùng chung trong context. | Dùng context riêng cho mỗi user. |
| Dữ liệu cũ xuất hiện sau refresh | Service worker, cache hoặc IndexedDB. | Kiểm tra storage origin và chạy trong context mới. |

Khi điều tra, ghi test run ID, worker ID, context/page label, account alias, tenant alias và origin. Không ghi cookie value, token, password hoặc dữ liệu cá nhân thật.

## 13. Bằng chứng và quyền riêng tư

Screenshot, video, trace và browser log có thể chứa tên người dùng, email, địa chỉ, nội dung tài khoản hoặc dữ liệu nhạy cảm. Bằng chứng cần đủ để tái hiện lỗi nhưng phải được giới hạn dữ liệu.

Thực hành nên áp dụng:

- Dùng account và dữ liệu giả dành riêng cho test.
- Redact token, cookie, password và thông tin cá nhân trước khi lưu artifact.
- Không chụp trang quản trị có dữ liệu người dùng ngoài phạm vi test.
- Giới hạn quyền đọc artifact và thời gian retention.
- Gắn evidence với test run/test case thay vì tên người dùng thật.
- Thu thập evidence cần thiết trước khi cleanup browser/server state.
- Revoke session và xóa credential tạm sau test.

Không đính kèm file storageState vào report thông thường. Nếu cần dùng trong CI, lưu trong secret-protected workspace và xóa sau khi job hoàn tất.

## 14. Ví dụ một test đăng nhập sạch và xác minh logout

Ví dụ dưới đây dùng Playwright context mới để kiểm tra login, sau đó xác minh session cũ không còn được chấp nhận sau logout:

```typescript
import { test, expect } from '@playwright/test';

test('logout invalidates the current session', async ({ browser }) => {
  const context = await browser.newContext({
    baseURL: process.env.BASE_URL!,
  });
  try {
    const page = await context.newPage();
    await page.goto('/login');

    await page.getByLabel('Email').fill('qa-user@example.test');
    await page.getByLabel('Password').fill(process.env.QA_TEST_PASSWORD!);
    await page.getByRole('button', { name: 'Sign in' }).click();
    await expect(page.getByRole('heading', { name: 'Dashboard' }))
      .toBeVisible();

    const cookiesBeforeLogout = await context.cookies();
    expect(cookiesBeforeLogout.some(cookie => cookie.name === 'session'))
      .toBeTruthy();

    await page.getByRole('button', { name: 'Log out' }).click();
    await expect(page).toHaveURL(/login/);

    const protectedResponse = await page.request.get(
      new URL('/api/me', process.env.BASE_URL!).toString()
    );
    expect(protectedResponse.status()).toBe(401);

    const cookiesAfterLogout = await context.cookies();
    expect(cookiesAfterLogout.some(cookie => cookie.name === 'session'))
      .toBeFalsy();
  } finally {
    await context.close();
  }
});
```

Ví dụ giả định ứng dụng dùng cookie tên `session`, endpoint `/api/me` trả `401` sau logout và logout xóa cookie ở browser. Thay các chi tiết này theo contract thực tế. Nếu hệ thống dùng token trong localStorage hoặc refresh token, bổ sung kiểm tra đúng cơ chế. Không in cookie value ra output.

## 15. Checklist review cô lập trạng thái người dùng

### Browser và storage

- [ ] Mỗi test có browser context/profile riêng theo scope đã chọn.
- [ ] Không chia sẻ page hoặc WebDriver session giữa test song song.
- [ ] Cookie jar được cô lập và thuộc tính bảo mật được kiểm tra khi cần.
- [ ] localStorage được xử lý theo đúng origin.
- [ ] sessionStorage được xử lý theo đúng tab/page session.
- [ ] IndexedDB, Cache Storage và service worker được xem xét nếu ứng dụng sử dụng.
- [ ] storageState được quản lý như secret và không commit vào repository.

### User và backend data

- [ ] User/account/tenant có alias và owner/run ID rõ ràng.
- [ ] Test mutable state dùng account lease hoặc user riêng.
- [ ] Hai user dùng context riêng, không chỉ hai tab.
- [ ] Dữ liệu nghiệp vụ được tạo riêng và cleanup theo ownership.
- [ ] Logout/expiry xác minh cả client state và server-side session.
- [ ] Test quyền truy cập xác minh tại backend/API, không chỉ ẩn UI.

### Parallel execution và evidence

- [ ] Worker không dùng chung browser profile hoặc account mutable.
- [ ] Retry không để dữ liệu attempt trước làm ảnh hưởng attempt sau.
- [ ] Context/driver được đóng khi test pass hoặc fail.
- [ ] Evidence được redact và gắn với run/test ID.
- [ ] Credential tạm được revoke và artifact nhạy cảm có retention phù hợp.
- [ ] Có kiểm tra test chạy riêng, toàn suite và song song.

## 16. Duy trì isolation trong CI/CD

Trong CI, tạo browser context hoặc WebDriver session mới cho mỗi test theo chính sách suite. Dùng account pool có lease hoặc user fixture riêng cho test cần thay đổi trạng thái. Nếu dùng auth snapshot để giảm thời gian đăng nhập, tạo snapshot riêng theo role, bảo vệ file và đảm bảo server session không bị test khác revoke.

Theo dõi số test gặp lỗi do trạng thái đăng nhập, session conflict, duplicate data và cleanup failure. Khi một test flaky, kiểm tra browser context/profile, cookie, localStorage, account lease, tenant và dữ liệu backend trước khi tăng retry.

Khi nâng browser version hoặc automation framework, kiểm tra lại hành vi storage, service worker, cookie policy và auth state. Cookie `SameSite`, third-party cookie policy và partitioned cookie có thể thay đổi theo browser; test bảo mật cần chạy trên browser/version nằm trong ma trận hỗ trợ.

Cô lập tốt giúp mỗi test bắt đầu từ trạng thái người dùng có thể dự đoán, không bị ảnh hưởng bởi test khác và có thể cleanup an toàn. Khi browser context, storage, server session và dữ liệu nghiệp vụ được quản lý theo đúng phạm vi, test UI sẽ ổn định hơn trong cả chạy tuần tự lẫn song song và bằng chứng có thể truy vết mà không làm lộ credential.
