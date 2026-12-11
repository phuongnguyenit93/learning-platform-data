# Đặt timeout theo thao tác, test, suite và toàn bộ job

Một đợt kiểm thử có thể bị treo ở một thao tác giao diện, chờ một request, chạy mã setup, chờ cả test, hoặc mắc kẹt trong một suite lớn. Nếu chỉ đặt một timeout duy nhất ở cuối pipeline, nhóm thường biết job đã hết giờ nhưng khó xác định công việc nào đã tiêu thụ thời gian. Nếu đặt timeout quá ngắn ở từng thao tác, test lại thất bại do độ trễ bình thường của môi trường CI. Vì vậy, cần đặt giới hạn theo nhiều tầng và phân bổ ngân sách thời gian từ ngoài vào trong.

Trong vận hành kiểm thử, timeout là một phần của thiết kế test và CI/CD. Timeout phù hợp giúp phát hiện thao tác không tiến triển, giới hạn tài nguyên bị chiếm giữ và tạo điều kiện để thu thập bằng chứng. Timeout phải đi cùng cơ chế hủy tác vụ, xử lý lỗi và retry có kiểm soát; chỉ dừng chờ mà để công việc nền tiếp tục chạy có thể làm rò rỉ tài nguyên hoặc gây tác dụng phụ.

## 1. Phân biệt bốn tầng timeout

Một pipeline thường có ít nhất bốn tầng thời gian. Mỗi tầng bảo vệ một phạm vi khác nhau và cần có thông báo lỗi riêng.

| Tầng | Phạm vi | Ví dụ | Khi hết giờ cần biết |
|---|---|---|---|
| Thao tác (operation/action) | Một hành động cụ thể trong test | Chờ phần tử hiển thị, tải trang, gọi API, tải tệp | Hành động nào hết giờ, đã chờ bao lâu, trạng thái cuối |
| Test | Toàn bộ một test case, có thể gồm setup, hành động và assertion theo quy tắc của runner | Test đăng nhập và cập nhật hồ sơ | Test nào hết giờ, bước cuối cùng, log và trace |
| Suite hoặc project | Một nhóm test hoặc một lượt chạy của runner | Bộ hồi quy giao diện trên Chromium | Nhóm nào chưa hoàn tất, test nào đang chạy, số test còn lại |
| Job hoặc pipeline | Toàn bộ công việc CI, có thể gồm checkout, cài dependency, build, test, upload artifact | Job kiểm thử trình duyệt trên một worker | Giai đoạn nào tiêu thụ thời gian, bước nào bị runner kết thúc |

Các tầng có quan hệ bao hàm: thao tác nằm trong test, test nằm trong suite hoặc project, suite chạy trong job. Timeout ở tầng ngoài phải đủ lớn để các tầng bên trong hoàn tất trong điều kiện bình thường, đồng thời còn thời gian cho teardown và lưu artifact. Nếu timeout của một thao tác dài hơn thời gian còn lại của test, job có thể dừng test trước khi thao tác tự báo timeout; báo cáo khi đó thường kém hữu ích.

Một cấu hình minh họa có thể là:

```text
Job CI                  30 phút
└── Test suite          22 phút
    ├── Test case       45 giây
    │   ├── Navigation  12 giây
    │   ├── UI action    8 giây
    │   └── Assertion    5 giây
    └── Teardown / lưu báo cáo: phần ngân sách còn lại
```

Các con số trên chỉ minh họa quan hệ giữa các tầng. Giá trị thật phải dựa trên số liệu của dự án, loại test, tài nguyên CI và yêu cầu thời gian phản hồi. Không nên sao chép một bộ số cố định sang mọi suite.

## 2. Đặt timeout ở cấp thao tác

Timeout thao tác giới hạn thời gian chờ cho một hành động cụ thể. Ví dụ: chờ điều hướng, chờ locator xuất hiện, đợi response, tải tệp hoặc gọi dịch vụ thử nghiệm. Đây thường là tầng gần nguyên nhân nhất, nên lỗi cần chỉ rõ tên thao tác và điều kiện đang chờ.

Không nên dùng cùng một giới hạn cho mọi hành động. Chờ một nút đã được render thường cần thời gian ngắn hơn một luồng tải tệp lớn hoặc một lần điều hướng qua dịch vụ bên ngoài. Hãy phân loại thao tác:

- **Tương tác DOM:** chờ phần tử hiển thị, enabled, stable hoặc nhận được sự kiện.
- **Điều hướng:** chờ URL, document hoặc trạng thái ứng dụng sau navigation.
- **Mạng/API:** chờ response, streaming, polling hoặc tác vụ bất đồng bộ phía máy chủ.
- **Tài nguyên lớn:** tải lên, tải xuống, tạo báo cáo hoặc xử lý tệp.
- **Điều kiện nghiệp vụ:** chờ trạng thái đơn hàng, tác vụ nền hoặc dữ liệu được đồng bộ.

Ưu tiên chờ theo điều kiện có ý nghĩa thay vì chờ một khoảng thời gian cố định. Ví dụ, chờ thông báo “Đã lưu” hoặc response tương ứng giúp test kết thúc ngay khi điều kiện đạt. `waitForTimeout(5000)` chỉ chờ đủ năm giây dù ứng dụng hoàn tất sau 100 mili giây, đồng thời vẫn có thể thất bại nếu môi trường cần lâu hơn năm giây.

Ví dụ Playwright:

```ts
import { test, expect } from '@playwright/test';

test('lưu hồ sơ và xác nhận trạng thái', async ({ page }) => {
  await page.goto('/profile', { timeout: 12_000 });

  const saveButton = page.getByRole('button', { name: 'Lưu' });
  await expect(saveButton).toBeVisible({ timeout: 4_000 });
  await saveButton.click({ timeout: 5_000 });

  await expect(page.getByRole('status')).toHaveText('Đã lưu', {
    timeout: 6_000,
  });
});
```

Các giới hạn ở ví dụ trên là giới hạn riêng cho từng API chờ. Test vẫn cần một timeout tổng thể đủ lớn cho toàn bộ luồng. Khi một thao tác thất bại, thông báo cần cho biết đang chờ navigation, locator hay assertion nào; đừng bắt mọi timeout rồi ném lại một lỗi chung “test failed”.

## 3. Đặt timeout ở cấp test

Timeout test giới hạn thời gian một test case được phép tiêu thụ. Nó bảo vệ runner khỏi test bị treo do vòng lặp vô hạn, promise không hoàn tất, chờ event không xảy ra hoặc một thao tác không có timeout riêng.

Timeout test cần bao phủ các bước thuộc phạm vi thực thi mà runner quy định. Cần kiểm tra tài liệu của runner để biết timeout có tính cả `beforeEach`, fixture setup, hook teardown hay không; các framework không nhất thiết áp dụng giống nhau. Nếu teardown bị giới hạn riêng, phải có ngân sách dọn dẹp phù hợp.

Ví dụ cấu hình Playwright Test:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  timeout: 45_000,
  expect: {
    timeout: 5_000,
  },
  use: {
    actionTimeout: 8_000,
    navigationTimeout: 15_000,
  },
});
```

`timeout` là giới hạn cho một test, `expect.timeout` giới hạn thời gian chờ của assertion tự động, còn `actionTimeout` và `navigationTimeout` giới hạn các loại thao tác tương ứng. Cần bảo đảm cấu hình của từng thao tác không vượt quá ngân sách còn lại của test. Một test cũng có thể đặt timeout riêng khi có lý do rõ ràng:

```ts
import { test, expect } from '@playwright/test';

test('tạo báo cáo lớn', async ({ page }) => {
  test.setTimeout(90_000);

  await page.goto('/reports');
  await page.getByRole('button', { name: 'Tạo báo cáo' }).click();
  await expect(page.getByText('Báo cáo sẵn sàng')).toBeVisible();
});
```

Chỉ tăng timeout riêng cho test có đặc điểm hợp lý, chẳng hạn xử lý báo cáo lớn được xác định trong yêu cầu. Nếu nhiều test cần tăng timeout liên tục, hãy điều tra nguyên nhân chậm ở fixture, dữ liệu, mạng hoặc thiết kế test thay vì nâng mặc định cho toàn bộ suite.

## 4. Đặt timeout ở cấp suite hoặc project

Suite timeout giới hạn một nhóm test hoặc một project chạy trên một cấu hình cụ thể. Nó giúp pipeline không tiêu thụ vô hạn thời gian khi nhiều test chậm, retry kéo dài hoặc worker bị kẹt. Một suite có thể gồm hàng trăm test; vì vậy cần dựa trên số lượng test, mức song song, thời gian setup và chi phí lưu báo cáo.

Với Playwright Test, có thể đặt `globalTimeout` để giới hạn toàn bộ lượt chạy của runner:

```ts
import { defineConfig } from '@playwright/test';

export default defineConfig({
  timeout: 45_000,
  workers: process.env.CI ? 2 : undefined,
  globalTimeout: 20 * 60 * 1000,
  reporter: [['list'], ['html', { open: 'never' }]],
});
```

`globalTimeout` giới hạn thời gian của toàn bộ test run do Playwright quản lý. Nếu cần giới hạn riêng một nhóm, hãy tổ chức project hoặc job tương ứng và dùng cơ chế timeout của runner hay CI phù hợp. Đừng nhầm timeout của một test với timeout của toàn bộ test run.

Khi suite timeout, báo cáo cần giúp trả lời: worker nào đang bận, test nào đang chạy, test nào đã hoàn tất, số lần retry đã tiêu thụ bao nhiêu thời gian và artifact nào đã được lưu. Nếu suite thường xuyên chạm giới hạn, xem lại phân bổ test, mức song song, thời gian khởi tạo browser, dữ liệu dùng chung và các test có thời gian chạy dài bất thường.

## 5. Đặt timeout ở cấp job và pipeline CI/CD

Job timeout là lớp bảo vệ cuối cùng do hệ thống CI hoặc bộ điều phối công việc áp dụng. Nó thường bao gồm nhiều bước ngoài test: checkout mã nguồn, khôi phục cache, cài dependency, build, khởi động dịch vụ, chạy test, thu thập artifact và dọn môi trường.

Ví dụ GitHub Actions:

```yaml
jobs:
  browser-tests:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-node@v4
        with:
          node-version: 22
          cache: npm

      - run: npm ci
      - run: npx playwright install --with-deps
      - run: npm run build
      - run: npx playwright test

      - name: Upload test artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: playwright-report
          path: playwright-report/
```

Trong ví dụ, job có giới hạn 30 phút. Các bước cài đặt và build cũng tiêu thụ ngân sách này. `if: always()` giúp bước upload được xét chạy sau khi các bước trước kết thúc, kể cả khi test thất bại; tuy nhiên, nếu runner cưỡng chế kết thúc job vì timeout thì không thể đảm bảo bước upload hoặc cleanup còn cơ hội chạy. Vì vậy, timeout của suite nên ngắn hơn job timeout một khoảng đủ để thu thập artifact và thực hiện teardown.

Nếu pipeline có nhiều job phụ thuộc nhau, giới hạn thời gian của một job không nhất thiết giới hạn toàn workflow. Cần hiểu chính sách timeout của nền tảng CI, giới hạn của runner tự quản lý và thời gian chờ của môi trường triển khai. Ghi rõ job nào có deadline và giai đoạn nào nằm trong phạm vi deadline đó.

## 6. Phân bổ ngân sách thời gian từ ngoài vào trong

Thay vì chọn các timeout độc lập, hãy bắt đầu từ deadline ngoài cùng rồi phân bổ ngân sách cho từng tầng. Có thể biểu diễn như sau:

```text
Job deadline
  ├── Checkout / install / build
  ├── Test run deadline
  │     ├── Test deadline
  │     │     ├── Setup / fixture
  │     │     ├── Operation deadline
  │     │     ├── Assertions
  │     │     └── Teardown
  │     └── Reporter / artifact preparation
  └── Upload artifacts / cleanup
```

Một cách phân bổ thực tế:

1. Đo thời gian của từng giai đoạn trên môi trường CI đại diện, gồm cả lúc tải cao.
2. Xác định deadline của job dựa trên giới hạn nền tảng CI và nhu cầu phản hồi của nhóm.
3. Trừ thời gian checkout, cài dependency, build và khởi tạo dịch vụ để xác định ngân sách dành cho test run.
4. Trừ phần thời gian dành cho reporter, upload artifact và cleanup để xác định giới hạn suite.
5. Phân bổ thời gian cho từng test theo độ phức tạp, sau đó đặt timeout nhỏ hơn cho từng thao tác quan trọng.
6. Kiểm tra các giới hạn lồng nhau để timeout bên trong không vượt quá thời gian còn lại của tầng cha.

Ví dụ, nếu job có 30 phút, bước cài đặt và build thường cần 5 phút, còn upload báo cáo và cleanup cần 3 phút, suite nên có deadline thấp hơn 22 phút để còn khoảng dự phòng. Nếu suite có 200 test và hai worker, không thể đơn giản chia 22 phút cho 200 để ra timeout test; thời gian chạy phụ thuộc phân bố test, fixture, tài nguyên và mức song song. Cần xem thời gian thực tế theo test và theo worker.

Với các hệ thống có thể truyền deadline, hãy truyền thời điểm kết thúc hoặc thời gian còn lại xuống các lớp bên trong. Mỗi thao tác dùng giá trị nhỏ hơn giữa giới hạn riêng và ngân sách còn lại của test. Cách này ngăn một request bắt đầu khi test chỉ còn vài mili giây rồi tiếp tục chạy sau khi test đã hết giờ.

## 7. Chọn giá trị timeout dựa trên dữ liệu

Timeout quá ngắn tạo false failure; timeout quá dài làm lỗi thật bị phát hiện muộn và chiếm worker. Hãy dựa trên số liệu của môi trường đại diện:

- Thu thập phân bố thời gian chạy, không chỉ thời gian trung bình. Các giá trị p50, p90, p95 và p99 cho biết độ lệch và phần đuôi của phân bố.
- Tách số liệu theo loại thao tác, browser, hệ điều hành, môi trường, kích thước dữ liệu và mức tải.
- Đo riêng thời gian setup, thao tác, assertion, teardown và lưu artifact.
- Xem xét biến động khi CI chạy song song, cold start, cache miss hoặc dịch vụ phụ thuộc chậm.
- Đặt giới hạn có khoảng dự phòng phù hợp với yêu cầu và SLO, đồng thời theo dõi số lần timeout sau khi thay đổi.

Không chọn timeout chỉ dựa trên một lần chạy nhanh trên máy cá nhân. Máy CI có thể ít CPU hoặc bộ nhớ hơn, chạy trong container, tải nhiều job đồng thời hoặc truy cập dịch vụ qua mạng khác. Ngược lại, cũng không nên đặt một timeout cực dài để che đi một thao tác thường xuyên mất quá nhiều thời gian.

Nếu thời gian thao tác có phân bố nhiều đỉnh, hãy tìm nguyên nhân của từng nhóm. Ví dụ, phần lớn điều hướng hoàn tất nhanh nhưng một nhóm chậm do cache miss hoặc khởi động dịch vụ. Một timeout lớn duy nhất có thể che khuất vấn đề này. Phân loại điều kiện và đặt giới hạn riêng sẽ tạo chẩn đoán tốt hơn.

## 8. Hủy tác vụ khi timeout xảy ra

Timeout có ý nghĩa khi hệ thống ngừng chờ và tác vụ thực sự có cơ hội dừng. Một lỗi phổ biến là dùng `Promise.race()` với timer rồi cho rằng promise còn lại đã bị hủy. `Promise.race()` chỉ quyết định promise nào được quan sát trước; nó không tự dừng request, timer, truy vấn cơ sở dữ liệu hay tác vụ nền.

Với API hỗ trợ `AbortSignal`, hãy truyền tín hiệu hủy đến thao tác. Ví dụ:

```ts
async function fetchWithTimeout(
  url: string,
  timeoutMs: number,
): Promise<Response> {
  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort(new Error(`Request timed out after ${timeoutMs} ms`));
  }, timeoutMs);

  try {
    return await fetch(url, { signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}
```

Khi hết giờ, `fetch` nhận tín hiệu abort và từ chối promise. `finally` dọn timer trong cả trường hợp thành công và thất bại. Với thư viện không hỗ trợ hủy, cần kiểm tra cơ chế dừng riêng của thư viện hoặc giới hạn tài nguyên ở tầng bao quanh. Không giả định rằng việc caller ngừng chờ sẽ kết thúc công việc phía server.

Hủy tác vụ cũng cần lan truyền theo tầng: khi test bị hủy, thao tác đang chạy nên nhận tín hiệu dừng; sau đó test có thể thực hiện teardown trong ngân sách còn lại. Nếu tác vụ đã gửi lệnh ghi dữ liệu đến server, abort phía client không chứng minh server chưa xử lý. Cần kiểm tra trạng thái hoặc dùng idempotency key trước khi quyết định gửi lại.

## 9. Kết hợp timeout với retry có kiểm soát

Retry giúp vượt qua lỗi tạm thời như kết nối chập chờn hoặc dịch vụ phụ thuộc quá tải trong thời gian ngắn. Nhưng retry không phải cách sửa một thao tác chậm hoặc test treo. Mỗi lần thử lại tiêu thụ thêm thời gian, và có thể nhân đôi tác dụng phụ nếu lần đầu đã được server xử lý dù client không nhận được response.

Một chính sách retry nên xác định rõ:

- **Điều kiện được retry:** lỗi mạng tạm thời, HTTP status có thể phục hồi hoặc lỗi tài nguyên được xác định rõ.
- **Điều kiện không retry:** assertion sai, lỗi validation, lỗi lập trình, selector sai hoặc dữ liệu đầu vào không hợp lệ.
- **Số lần thử tối đa:** giới hạn rõ ràng, không retry vô hạn.
- **Khoảng chờ:** backoff tăng dần và jitter để nhiều worker không đồng loạt gửi lại.
- **Ngân sách tổng:** mọi lần thử và khoảng chờ phải nằm trong deadline của test và job.
- **Tính an toàn:** thao tác phải idempotent hoặc có cơ chế chống trùng lặp trước khi retry.
- **Khả năng truy vết:** lưu lỗi ban đầu, số lần thử, khoảng chờ và kết quả từng lần.

Ví dụ backoff có jitter:

```ts
function retryDelayMs(attempt: number): number {
  const baseMs = 250;
  const maxMs = 4_000;
  const exponential = Math.min(maxMs, baseMs * 2 ** attempt);
  const jitter = Math.random() * exponential * 0.2;
  return exponential + jitter;
}
```

Đây chỉ là hàm tính khoảng chờ; nó không tự quyết định lỗi nào được retry hoặc khi nào phải dừng. Trong test tái lập, nguồn jitter cần được kiểm soát hoặc ghi nhận. Nếu thời gian còn lại của test nhỏ hơn khoảng chờ cộng thời gian tối thiểu để thực hiện thao tác, hãy dừng thay vì bắt đầu một lần thử chắc chắn không thể hoàn tất.

Không retry toàn bộ test một cách mù quáng. Nếu test đã tạo đơn hàng hoặc cập nhật hồ sơ trước khi timeout, chạy lại từ đầu có thể tạo bản ghi trùng. Hãy xác định điểm có tác dụng phụ và trạng thái thực tế trước khi retry. Với test UI, retry một assertion chờ trạng thái có thể phù hợp; retry cả workflow ghi dữ liệu cần cơ chế reset hoặc dữ liệu độc lập.

## 10. Phân biệt timeout, lỗi chậm và flaky test

Timeout là biểu hiện rằng một giới hạn thời gian đã bị vượt qua; nó chưa phải nguyên nhân gốc. Khi gặp timeout, phân loại theo bằng chứng:

| Biểu hiện | Hướng điều tra |
|---|---|
| Một thao tác luôn vượt giới hạn | Kiểm tra selector, điều kiện chờ, request, hiệu năng và giới hạn cấu hình |
| Chỉ chậm trong CI | Kiểm tra CPU, RAM, worker, cold start, cache, mạng và tải dịch vụ |
| Lúc thành công lúc timeout | Kiểm tra race condition, dữ liệu dùng chung, lịch thực thi, tác vụ nền và biến động mạng |
| Test timeout nhưng thao tác riêng không timeout | Kiểm tra tổng thời gian setup, nhiều bước tuần tự, retry và assertion |
| Suite timeout trong khi nhiều test đều chậm nhẹ | Kiểm tra mức song song, số lượng test, fixture lặp lại và phân bổ worker |
| Job timeout trước khi suite kết thúc | Kiểm tra build/install, deadline suite, upload artifact và giới hạn runner |
| Timeout sau khi đã có tác dụng phụ | Kiểm tra trạng thái phía server, request đã gửi và tính idempotent trước khi retry |

Nếu cùng một test lúc xanh lúc đỏ trong điều kiện tương tự, có thể đó là flaky test. Ghi lại thời gian từng bước, seed, worker, retry và trạng thái dữ liệu. Không nâng timeout liên tục mà không tìm hiểu vì sao thời gian chạy dao động. Một test chỉ ổn định sau khi tăng giới hạn từ 10 lên 90 giây có thể đang che giấu request treo hoặc chờ sai điều kiện.

## 11. Thu thập bằng chứng khi timeout

Thông báo “timeout exceeded” là chưa đủ để điều tra. Mỗi tầng nên cung cấp bằng chứng phù hợp:

- Tên test, tên thao tác hoặc step đang chạy.
- Timeout được cấu hình, thời gian thực tế đã tiêu thụ và ngân sách còn lại.
- Thời điểm bắt đầu/kết thúc, build, commit, browser và worker.
- URL, locator hoặc endpoint đang chờ; trạng thái cuối cùng quan sát được.
- Log console, request/response, mã HTTP, thời gian phản hồi và correlation ID.
- Trace, screenshot, video hoặc stack trace tại thời điểm thất bại.
- Số lần retry, nguyên nhân retry và thời gian đã dùng cho mỗi lần.
- Trạng thái teardown và artifact nào đã được lưu thành công.

Nên ghi sự kiện bắt đầu và kết thúc cho các giai đoạn quan trọng. Khi có deadline, log cả deadline hoặc thời gian còn lại để biết thao tác bị timeout vì chính nó chậm hay vì tầng cha sắp hết ngân sách. Đồng bộ múi giờ trong log để so sánh giữa runner và dịch vụ; đo duration bằng đồng hồ monotonic để tránh sai lệch khi đồng hồ hệ thống được điều chỉnh.

Khi lưu trace, HAR, log hoặc screenshot, loại bỏ token, cookie xác thực, mật khẩu và dữ liệu cá nhân. Artifact cần có tên liên kết với run ID, job, project và test để nhóm truy xuất được. Không để log chứa bí mật chỉ vì job thất bại.

## 12. Checklist thiết kế và vận hành timeout

- [ ] Có timeout riêng cho thao tác, test, suite/project và job.
- [ ] Các timeout lồng nhau phù hợp với ngân sách của tầng cha.
- [ ] Có phần dự phòng cho teardown, reporter, upload artifact và cleanup.
- [ ] Timeout thao tác được chọn theo loại hành động và số liệu thực tế.
- [ ] Ưu tiên chờ theo điều kiện thay vì sleep cố định.
- [ ] Tác vụ hỗ trợ hủy nhận tín hiệu cancellation khi hết giờ.
- [ ] Không giả định `Promise.race()` tự hủy công việc còn lại.
- [ ] Retry có giới hạn, backoff, jitter và ngân sách tổng.
- [ ] Chỉ retry lỗi có thể phục hồi và thao tác an toàn hoặc có idempotency.
- [ ] Lỗi timeout được phân loại, lưu log và artifact cần thiết.
- [ ] Theo dõi tỷ lệ timeout, thời gian chạy và số lần retry sau mỗi thay đổi.
- [ ] Điều chỉnh timeout dựa trên dữ liệu, không chỉ để làm pipeline xanh.

Khi timeout được đặt theo từng tầng, nhóm có thể biết thao tác nào chậm, test nào tiêu thụ quá nhiều thời gian và job nào thiếu ngân sách. Kết hợp deadline, hủy tác vụ, retry có giới hạn và bằng chứng đầy đủ giúp các đợt kiểm thử kết thúc trong giới hạn dự đoán được, đồng thời vẫn giữ khả năng tái hiện và điều tra lỗi.
