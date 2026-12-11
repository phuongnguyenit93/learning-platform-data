# Theo dõi test chậm và lựa chọn tối ưu theo bằng chứng

Test suite có thể chậm dần theo thời gian khi số test tăng, fixture phức tạp hơn, dữ liệu lớn lên hoặc CI phải chạy nhiều job đồng thời. Cảm giác rằng “pipeline chậm” chưa đủ để quyết định cần tối ưu ở đâu. Thời gian có thể bị tiêu tốn khi chờ runner, cài dependency, khởi tạo service, chạy test, retry, thu thập artifact hoặc chờ shard cuối cùng. Nếu chỉ tăng worker hoặc rút ngắn test mà không đo các phần này, nhóm có thể tăng chi phí và flaky rate mà thời gian phản hồi không cải thiện.

Theo dõi test chậm là quá trình thu thập thời gian thực thi có định danh, so sánh theo cùng điều kiện, tìm nguyên nhân và ưu tiên thay đổi dựa trên lợi ích đo được. Tối ưu tốt phải giảm thời gian phản hồi hoặc chi phí vận hành mà vẫn giữ độ bao phủ, tính độc lập, khả năng tái lập và giá trị phát hiện lỗi của bộ kiểm thử.

## 1. Xác định “chậm” ở đúng phạm vi

Trước khi đặt mục tiêu, cần xác định thời gian nào đang gây ảnh hưởng. Một test case chậm khác với một job CI chậm; suite có thể mất nhiều thời gian do hàng đợi runner dù bản thân test chạy nhanh.

| Phạm vi | Thời gian cần đo | Câu hỏi chính |
|---|---|---|
| Test case | Từ lúc test bắt đầu đến khi hoàn tất | Test nào tiêu tốn nhiều thời gian nhất? |
| Fixture/hook | Setup, before/after, teardown | Chi phí nằm ở chuẩn bị dữ liệu hay cleanup? |
| Test file/worker | Tổng thời gian và thời gian chờ trong worker | Có file hoặc worker nào kéo dài bất thường? |
| Shard/job | Từ lúc job bắt đầu đến khi hoàn tất | Shard nào là điểm nghẽn của pipeline? |
| Pipeline | Từ lúc được kích hoạt đến khi có kết quả gate | Thời gian nằm ở queue, build, test hay upload? |
| Dependency | Database, API, queue, browser, service container | Test đang chờ thành phần nào? |

Một pipeline có thể có tổng thời gian CPU thấp nhưng elapsed time cao vì nhiều khoảng chờ. Ngược lại, nhiều test chạy song song có thể làm CPU/RAM tăng mạnh nhưng rút ngắn thời gian hoàn tất. Vì vậy, luôn phân biệt **elapsed time** (thời gian thực trôi qua) với **resource time** (CPU, I/O hoặc tài nguyên đã tiêu thụ).

## 2. Thiết lập baseline trước khi tối ưu

Baseline là số liệu đại diện cho trạng thái hiện tại. Không lấy một lần chạy duy nhất làm chuẩn vì cache, tải runner, mạng và dịch vụ phụ thuộc có thể biến động.

Trước khi đo, cố định hoặc ghi nhận:

- Commit SHA, branch, build ID và phiên bản test runner.
- Runtime, package lockfile, OS/container image và browser version.
- Môi trường, service dependency, database và trạng thái dữ liệu.
- Số worker, shard, matrix concurrency và runner class.
- Seed dữ liệu, thứ tự test, retry và timeout.
- Cache trạng thái nóng/lạnh nếu cache ảnh hưởng đáng kể.

Đo nhiều lần trên cùng cấu hình, loại bỏ hoặc đánh dấu các lần chạy bị ảnh hưởng bởi sự cố môi trường đã biết. Giữ cả số liệu thô để có thể kiểm tra lại cách tổng hợp. Nếu thay runner hoặc tăng worker giữa hai phép đo, không so sánh trực tiếp như thể điều kiện giống nhau.

Baseline cần được lưu theo từng test và từng job, không chỉ lưu tổng thời gian suite. Khi test mới được thêm hoặc fixture thay đổi, có thể xác định phần nào làm thời gian tăng và liệu mức tăng đó có hợp lý với phạm vi kiểm thử mới hay không.

## 3. Đo các thành phần thời gian của pipeline

Thời gian pipeline có thể chia thành nhiều đoạn:

```text
Trigger
  └── Queue wait
       └── Runner provisioning
            └── Checkout / dependency install / build
                 └── Environment and fixture setup
                      └── Test execution
                           └── Retry / teardown
                                └── Report and artifact upload
                                     └── Gate result
```

Đo từng đoạn bằng timestamp hoặc metric của CI. Ví dụ, nếu test chỉ chạy 8 phút nhưng pipeline mất 25 phút, cần tìm 17 phút còn lại ở queue, cài dependency, khởi tạo service hoặc upload. Tối ưu test case sẽ không giải quyết phần thời gian đó.

Nên ghi các mốc:

- Thời điểm job được xếp hàng và thời điểm runner bắt đầu.
- Thời gian checkout, restore cache, cài dependency và build.
- Thời gian khởi động container, browser, database và fixture.
- Thời gian từng test, setup/teardown và retry.
- Thời gian tạo report, nén và upload artifact.
- Thời gian từ khi job hoàn tất đến khi quality gate cập nhật kết quả.

Nếu CI không cung cấp đủ chi tiết, thêm log mốc thời gian ở script hoặc test reporter. Dùng timestamp UTC để nối sự kiện giữa máy; đo duration trong cùng tiến trình bằng đồng hồ monotonic như `performance.now()` để tránh ảnh hưởng khi đồng hồ hệ thống được điều chỉnh.

## 4. Theo dõi duration theo test ID

Mỗi kết quả thời gian cần gắn với định danh ổn định. Tối thiểu lưu:

- `run_id`, `test_id`, `test_execution_id` và attempt.
- Tên test, file, project/browser, worker và shard.
- `started_at`, `finished_at`, `duration_ms`.
- Trạng thái pass/fail/error/skipped/aborted và reason code.
- Commit, build, môi trường và runner.
- Thời gian setup, test body và teardown nếu runner hỗ trợ.
- Link report, trace hoặc artifact khi test chậm bất thường.

Không chỉ ghi tên hiển thị vì tên có thể trùng hoặc đổi. Dùng ID của runner kết hợp đường dẫn và title để truy ngược. Khi test được đổi tên hoặc di chuyển file, duy trì mapping nếu hệ thống quản lý test yêu cầu lịch sử liên tục.

Ví dụ custom reporter cho Playwright Test ghi duration theo từng attempt:

```ts
import type { Reporter, TestCase, TestResult } from '@playwright/test/reporter';

class DurationReporter implements Reporter {
  onTestEnd(test: TestCase, result: TestResult): void {
    console.log(JSON.stringify({
      event: 'test.duration',
      test_id: test.id,
      title: test.titlePath().join(' > '),
      file: test.location.file,
      line: test.location.line,
      attempt: result.retry,
      status: result.status,
      duration_ms: result.duration,
      worker_index: result.workerIndex,
    }));
  }
}

export default DurationReporter;
```

Đăng ký reporter trong cấu hình Playwright và chuyển stdout của job vào hệ thống log hoặc artifact. `result.duration` đo thời gian của attempt; nếu test retry, mỗi attempt cần được giữ riêng để không làm sai lệch thời gian và trạng thái cuối. Có thể bổ sung `run_id`, commit và môi trường từ metadata của job để truy vấn xuyên pipeline.

## 5. Dùng percentile và xu hướng, không chỉ dùng trung bình

Thời gian test thường có phân bố lệch: phần lớn lần chạy nhanh, một số lần bị chậm do tải hoặc dependency. Giá trị trung bình có thể che khuất đuôi phân bố.

- **p50 (median):** một nửa lần chạy nhanh hơn hoặc bằng giá trị này; đại diện cho lần chạy điển hình.
- **p90/p95:** cho biết vùng đuôi chậm; hữu ích khi đánh giá trải nghiệm CI không ổn định.
- **p99:** giúp phát hiện những lần chạy rất chậm khi có đủ dữ liệu.
- **Maximum:** chỉ ra lần chậm nhất nhưng rất nhạy với ngoại lệ.
- **Mean:** hữu ích cho tổng chi phí trung bình, nhưng không nên dùng một mình để đặt ngưỡng.

Với số mẫu nhỏ, p95 và p99 dao động mạnh. Cần đủ lần chạy và cùng điều kiện để so sánh. Khi test chạy ít, hiển thị cả số mẫu và các lần chậm nhất để người đọc hiểu giới hạn thống kê.

Ví dụ truy vấn PostgreSQL trên bảng lịch sử test:

```sql
SELECT
  test_id,
  COUNT(*) AS sample_count,
  percentile_cont(0.50) WITHIN GROUP (ORDER BY duration_ms) AS p50_ms,
  percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms) AS p95_ms,
  MAX(duration_ms) AS max_ms
FROM test_execution_metrics
WHERE started_at >= NOW() - INTERVAL '14 days'
  AND status = 'passed'
GROUP BY test_id
HAVING COUNT(*) >= 20
ORDER BY p95_ms DESC;
```

Truy vấn chỉ là ví dụ; tên bảng và cột cần khớp hệ thống lưu metric. Lọc theo cùng browser, môi trường và runner class nếu các nhóm có đặc tính thời gian khác nhau. Không gộp test chạy local với test chạy CI rồi kết luận rằng duration tăng hoặc giảm do bản sửa.

## 6. Tìm test và job đóng góp nhiều nhất vào thời gian

Có hai cách nhìn bổ sung:

1. **Chi phí từng test:** test nào có p50/p95 cao, chạy thường xuyên và tiêu tốn nhiều thời gian.
2. **Ảnh hưởng đến tổng thời gian:** test hoặc shard nào quyết định thời điểm pipeline kết thúc.

Một test mất 3 phút nhưng chỉ chạy nightly có thể ít ảnh hưởng hơn test mất 40 giây chạy trên mọi pull request. Một test chậm trong shard cuối có thể kéo dài toàn bộ pipeline dù các shard khác đã xong.

Khi lập danh sách ưu tiên, xem xét:

- Duration p50 và p95 của test.
- Số lần test chạy trong ngày hoặc tuần.
- Tần suất xuất hiện trong gate quan trọng.
- Tỷ lệ retry, timeout và flaky.
- Mức tiêu thụ CPU/RAM, browser, database connection và I/O.
- Chi phí setup/teardown và thời gian chờ dependency.
- Mức độ quan trọng của hành vi được test bảo vệ.

Đừng chỉ tối ưu test dài nhất. Hãy tìm test có tổng chi phí lớn nhất trong luồng phản hồi cần cải thiện và xác định phần chi phí có thể loại bỏ mà không giảm giá trị kiểm thử.

## 7. Phân loại nguyên nhân test chậm

| Nhóm nguyên nhân | Dấu hiệu | Cách xác minh |
|---|---|---|
| Setup/fixture | Test body ngắn nhưng thời gian tổng dài | Đo hook, tạo dữ liệu, migration và teardown |
| Chờ cố định hoặc async | Có nhiều sleep, polling hoặc timeout | Ghi thời gian chờ và điều kiện kết thúc |
| Network/service | Request chậm hoặc gọi nhiều service | Trace request, latency, retry và status code |
| Database | Query chậm, lock hoặc connection pool đầy | Query plan, lock wait, connection metrics |
| Browser/UI | Khởi động browser, tải trang, render hoặc screenshot lâu | Browser trace, action timing và resource profile |
| Thuật toán/test code | CPU cao, vòng lặp hoặc xử lý dữ liệu lớn | CPU profile, flame graph và benchmark |
| Tài nguyên runner | CPU throttling, memory pressure, disk I/O | Metrics runner, container quota và OOM events |
| Lập lịch CI | Queue wait, shard mất cân bằng, job concurrency thấp | Job timeline và thời gian từng shard |
| Retry/flaky | Một test có nhiều attempt hoặc timeout lặp lại | Lịch sử attempt và reason code |
| Artifact/report | Nén, trace, video hoặc upload chiếm nhiều thời gian | Đo thời gian và dung lượng từng bước |

Không gán nguyên nhân chỉ từ tương quan. Ví dụ, test chậm cùng lúc CPU cao có thể do test tiêu thụ CPU hoặc do nhiều job khác cùng dùng runner. Cần profile đúng tiến trình và đối chiếu thời điểm.

## 8. Điều tra setup và fixture

Fixture có thể tốn thời gian hơn chính assertion. Các nguyên nhân thường gặp là tạo dữ liệu lớn, khởi động service lặp lại, chạy migration mỗi test, đăng nhập lại nhiều lần hoặc cleanup quét toàn bộ database.

Các bước kiểm tra:

- Đo riêng `beforeAll`, `beforeEach`, test body, `afterEach` và `afterAll`.
- Xác định fixture nào được khởi tạo lặp lại mà có thể tái sử dụng an toàn.
- Đếm số request tạo dữ liệu và số query chạy trong setup.
- Kiểm tra teardown có xóa theo ID cụ thể hay quét phạm vi rộng.
- So sánh chi phí fixture per-test, per-worker và per-suite.

Có thể dùng fixture per-worker cho service tốn kém nếu trạng thái dùng chung được cô lập bằng namespace và test không sửa dữ liệu của nhau. Không chuyển fixture từ per-test sang global chỉ để giảm thời gian nếu việc đó tạo shared state, phụ thuộc thứ tự hoặc race condition.

Với test UI, có thể chuẩn bị dữ liệu qua API hoặc fixture trực tiếp thay vì đi qua nhiều màn hình trước mỗi test, miễn là hành vi cần kiểm tra không phải chính quy trình tạo dữ liệu đó. Ví dụ, test kiểm tra nút lưu hồ sơ có thể tạo user qua API rồi kiểm tra giao diện cập nhật; test kiểm tra quy trình đăng ký vẫn phải thực hiện luồng đăng ký trên UI.

## 9. Điều tra thao tác chờ và timeout

Sleep cố định có thể làm test chậm ngay cả khi ứng dụng phản hồi nhanh, đồng thời vẫn fail khi phản hồi chậm hơn khoảng chờ. Thay bằng chờ điều kiện có timeout phù hợp.

Ví dụ không hiệu quả:

```ts
await page.getByRole('button', { name: 'Lưu' }).click();
await page.waitForTimeout(5000);
await expect(page.getByRole('status')).toHaveText('Đã lưu');
```

Ví dụ chờ theo trạng thái:

```ts
await page.getByRole('button', { name: 'Lưu' }).click();
await expect(page.getByRole('status')).toHaveText('Đã lưu', {
  timeout: 8000,
});
```

Chờ theo điều kiện giúp test kết thúc ngay khi điều kiện đạt. Nếu trạng thái không đạt, timeout tạo lỗi có ý nghĩa hơn. Khi test thường xuyên dùng gần hết timeout, điều tra latency và backend; không chỉ tăng ngưỡng. Với tác vụ bất đồng bộ, chờ event, response hoặc trạng thái nghiệp vụ thay vì ngủ một khoảng cố định.

## 10. Điều tra database và API

Test integration có thể chậm do query không có index, N+1 request, dữ liệu fixture lớn, lock contention hoặc gọi dịch vụ ngoài nhiều lần.

Kiểm tra:

- Query count và thời gian từng query, không chỉ tổng thời gian test.
- Query plan với dữ liệu đại diện; xác minh index có được sử dụng.
- Lock wait, transaction dài và connection pool saturation.
- Request count, retry, response size và latency p50/p95.
- Các endpoint bị gọi lặp do test setup hoặc ứng dụng render nhiều lần.
- Dữ liệu test có thể giảm kích thước mà vẫn giữ trường hợp cần kiểm tra không.

Ví dụ `EXPLAIN ANALYZE` có thể giúp xem kế hoạch và thời gian query trên PostgreSQL, nhưng nó thực thi câu lệnh. Chỉ chạy trên dữ liệu/môi trường an toàn, đặc biệt với câu lệnh ghi; dùng transaction có rollback hoặc bản sao kiểm thử khi phù hợp. Không chạy profiling nặng trên production chỉ để tối ưu test.

Nếu test phụ thuộc API bên ngoài, cân nhắc stub/mock ở đúng ranh giới cho test logic, còn giữ một tập integration test nhỏ để xác minh contract thật. Không mock toàn bộ dependency đến mức test không còn kiểm tra luồng tích hợp mà nó được giao bảo vệ.

## 11. Điều tra browser và UI test

Browser test có nhiều chi phí: khởi động process, tạo context, tải ứng dụng, đăng nhập, render, chụp ảnh, quay video và ghi trace. Hãy đo từng đoạn để tìm nơi có thể giảm thời gian.

- Tái sử dụng browser process khi runner hỗ trợ, nhưng tạo browser context riêng cho từng test để giữ isolation.
- Tránh đăng nhập lại trong mọi test nếu có thể dùng storage state được tạo an toàn; vẫn giữ test đăng nhập riêng để kiểm tra authentication.
- Giảm số bước UI chỉ dùng để tạo precondition; dùng API/fixture khi không làm mất mục tiêu kiểm thử.
- Chỉ bật video/trace/screenshot theo nhu cầu, ví dụ lưu khi fail hoặc retry.
- Dùng locator và assertion chờ đúng trạng thái thay vì sleep.
- Theo dõi request chậm, tài nguyên ảnh/font lớn và script bên thứ ba.
- Không giảm viewport, browser project hoặc coverage tương thích nếu đó là phạm vi được yêu cầu.

Playwright trace có thể cho biết action, locator, snapshot và request liên quan. Dùng trace của test chậm để xác định thời gian nằm ở navigation, locator wait, response hay assertion. Nếu chỉ đo duration tổng, rất khó biết thao tác nào cần tối ưu.

## 12. Tối ưu code và thuật toán trong test

Test code cũng có thể là nguồn tiêu tốn CPU. Ví dụ, so sánh snapshot lớn, tạo dữ liệu ngẫu nhiên quá nhiều, đọc lại cùng file trong vòng lặp hoặc thực hiện xử lý đồng bộ nặng trên event loop.

Khi CPU profile cho thấy test code là điểm nóng:

- Giảm dữ liệu xuống kích thước nhỏ nhất vẫn bao phủ điều kiện cần kiểm tra.
- Tái sử dụng dữ liệu bất biến và kết quả tính toán an toàn.
- Tránh lặp lại parse/serialize hoặc compile trong từng test nếu có thể thực hiện một lần.
- Chọn thuật toán có độ phức tạp phù hợp với kích thước dữ liệu.
- Chỉ tạo snapshot hoặc artifact nặng khi cần chẩn đoán.
- Tránh tối ưu vi mô khi thời gian chủ yếu nằm ở network hoặc setup.

Profile trước khi thay đổi. Một vòng lặp có vẻ phức tạp trong code chưa chắc là nút thắt; phần lớn thời gian có thể nằm ở database hoặc browser.

## 13. Tối ưu CI, cache và lập lịch

Nếu thời gian nằm ngoài test body, xem xét quy trình CI:

- Cache dependency theo lockfile và runtime version.
- Tái sử dụng build artifact giữa các job thay vì build lại không cần thiết.
- Dùng runner image có dependency phổ biến được chuẩn bị sẵn nếu việc cập nhật image được kiểm soát.
- Chạy job độc lập song song khi không có dependency thứ tự.
- Giới hạn matrix concurrency theo capacity để tránh quá tải runner và backend.
- Chia shard theo duration lịch sử thay vì chia đều số lượng test.
- Giảm queue wait bằng runner pool hoặc lịch chạy phù hợp.
- Tách unit, integration và UI test sang runner có tài nguyên tương ứng.

Cache cần có khóa chính xác và cơ chế invalidation. Cache sai phiên bản có thể làm test chạy trên dependency cũ hoặc tạo kết quả không tái lập. Ghi cache hit/miss và thời gian restore/save để biết cache có thực sự tiết kiệm thời gian hay không.

### Cân bằng shard theo thời gian

Chia đều số test không đảm bảo các shard hoàn tất cùng lúc. Dùng thời gian chạy lịch sử để phân phối test sao cho tổng duration dự kiến giữa các shard gần nhau. Cập nhật phân bổ khi test mới được thêm hoặc thời gian thay đổi.

Một shard rất dài sẽ quyết định elapsed time của suite. Tuy nhiên, không chia nhỏ một test workflow nếu việc đó phá vỡ trạng thái cần kiểm tra. Cân bằng ở cấp test hoặc nhóm test độc lập, đồng thời giữ fixture và dependency trong phạm vi thích hợp.

## 14. Chọn tối ưu theo lợi ích, rủi ro và chi phí

Không phải test chậm nào cũng cần tối ưu ngay. Một test chậm nhưng bảo vệ giao dịch trọng yếu có thể đáng giữ nguyên; một test chậm do setup lặp lại và chạy trên mọi pull request có thể là mục tiêu ưu tiên cao.

Có thể xếp hạng cơ hội theo các yếu tố:

| Yếu tố | Câu hỏi |
|---|---|
| Tác động thời gian | Có thể giảm bao nhiêu elapsed time hoặc resource time? |
| Tần suất | Test/job chạy bao nhiêu lần mỗi ngày? |
| Ảnh hưởng gate | Có nằm trên đường phản hồi bắt buộc của pull request/release không? |
| Mức tin cậy | Thay đổi có làm tăng flaky rate hoặc giảm isolation không? |
| Độ bao phủ | Có làm mất kiểm tra một browser, vai trò hoặc contract quan trọng không? |
| Chi phí thay đổi | Cần bao nhiêu công sức, rủi ro và bảo trì về sau? |
| Khả năng đo | Có thể so sánh trước/sau trên cùng điều kiện không? |

Một công thức ưu tiên đơn giản có thể là:

\[
PriorityScore = \frac{ExpectedTimeSaved \times RunFrequency \times GateImpact}{ChangeCost \times RiskFactor}
\]

Đây chỉ là cách sắp xếp thảo luận, không phải chỉ số khách quan. Nhóm cần thống nhất thang đo cho từng yếu tố. Một cơ hội tiết kiệm nhiều phút nhưng làm mất kiểm tra bảo mật hoặc tính đúng đắn phải bị loại dù điểm số cao.

Ưu tiên thay đổi có lợi ích lớn, rủi ro thấp và dễ xác minh trước: loại bỏ sleep cố định, giảm fixture trùng lặp, sửa query chậm đã được profile, cân bằng shard. Thay đổi lớn như viết lại suite hoặc giảm phạm vi browser cần đánh giá kỹ hơn.

## 15. Giữ độ bao phủ khi tối ưu

Mục tiêu là làm test hiệu quả hơn, không làm test ít giá trị hơn. Trước khi bỏ hoặc rút gọn một bước, xác định nó đang bảo vệ yêu cầu nào.

- Nếu bỏ một thao tác UI để tạo dữ liệu, bảo đảm có test khác vẫn kiểm tra chính thao tác UI đó.
- Nếu chuyển một test từ end-to-end sang API, giữ lại một số luồng UI smoke để xác minh trải nghiệm tích hợp.
- Nếu giảm số browser chạy trên pull request, có lịch chạy browser matrix đầy đủ ở nightly hoặc trước release.
- Nếu giảm dữ liệu fixture, giữ các trường hợp biên và dữ liệu đại diện.
- Nếu cache một tài nguyên, xác minh cache không che lỗi invalidation hoặc cập nhật dữ liệu.
- Nếu tăng song song, kiểm tra test isolation và shared state.

Không dùng quarantine, skip hoặc retry như biện pháp tối ưu thời gian. Những cách này có thể làm pipeline xanh nhanh hơn nhưng giảm tín hiệu chất lượng hoặc che lỗi. Nếu cần thay đổi phạm vi, ghi rõ coverage bị ảnh hưởng và người phê duyệt.

## 16. Đặt ngân sách thời gian và cảnh báo

Sau khi có baseline, đặt budget cho test hoặc nhóm test theo mục tiêu phản hồi. Budget có thể dựa trên p50/p95, thời gian tối đa hoặc tỷ lệ tăng so với baseline.

Ví dụ chính sách:

- Cảnh báo khi p95 của test tăng trên 30% so với baseline trong nhiều lần chạy liên tiếp.
- Điều tra test có p95 vượt ngưỡng của nhóm hoặc có retry/timeout tăng bất thường.
- Theo dõi thời gian queue và setup riêng với test execution.
- Cảnh báo khi một shard kéo dài vượt xa các shard khác.
- Đặt ngân sách tổng cho pull request và ngân sách riêng cho nightly regression.

Các ngưỡng trên chỉ là ví dụ; cần chọn theo dữ liệu và mục tiêu của dự án. Tránh cảnh báo theo một lần chạy đơn lẻ vì sẽ tạo noise. Dùng cửa sổ thời gian, số mẫu tối thiểu và ngưỡng tăng đủ lớn để phát hiện thay đổi đáng kể.

Budget không nên biến thành timeout cứng tùy tiện. Nếu test vượt budget nhưng vẫn hoàn tất đúng, có thể cảnh báo hoặc tạo ticket hiệu năng; nếu timeout làm test dừng, trạng thái và bằng chứng phải phản ánh việc bị ngắt hoặc lỗi thực thi theo quy tắc báo cáo của nhóm.

## 17. Xác minh hiệu quả trước và sau tối ưu

Mỗi thay đổi tối ưu cần có giả thuyết, phép đo trước, thay đổi và phép đo sau trên cùng điều kiện.

Quy trình đề xuất:

1. Chọn test/job có số liệu cho thấy là điểm nghẽn.
2. Ghi baseline với commit, runner, worker, seed, browser và môi trường xác định.
3. Nêu giả thuyết cụ thể, ví dụ “setup tạo cùng fixture ba lần trong một worker”.
4. Thực hiện một thay đổi nhỏ.
5. Chạy đủ lần để so sánh p50/p95 và số mẫu.
6. So sánh flaky rate, retry, resource use, coverage và artifact.
7. Chấp nhận thay đổi nếu thời gian cải thiện có ý nghĩa và các chỉ số chất lượng không suy giảm.
8. Theo dõi trong CI sau merge để xác nhận hiệu quả tồn tại dưới tải thực.

Ví dụ: trước tối ưu, test mất p50 42 giây và p95 71 giây; sau khi bỏ sleep cố định và chờ điều kiện, p50 còn 18 giây, p95 29 giây. Nếu tỷ lệ fail và coverage giữ nguyên, đó là cải thiện có bằng chứng. Nếu p50 giảm nhưng retry tăng, cần điều tra vì có thể thay đổi đã làm test kém ổn định.

Không so sánh một lần chạy cache nóng với một lần chạy cache lạnh rồi kết luận tối ưu. Dùng nhiều lần, cùng loại runner và ghi trạng thái cache. Khi thay đổi nhiều yếu tố cùng lúc, khó xác định thay đổi nào tạo ra lợi ích hoặc rủi ro.

## 18. Duy trì hồ sơ hiệu năng của test suite

Một dashboard hoặc báo cáo định kỳ nên hiển thị:

- Tổng elapsed time của pipeline theo branch và loại workflow.
- Queue wait, setup/build, test execution và artifact upload.
- Test chậm nhất theo p50/p95 và số lần chạy.
- Shard/job chậm nhất và độ lệch giữa các shard.
- Retry, timeout, flaky rate và test bị quarantine.
- CPU, RAM, throttling, database latency và queue depth.
- Cache hit rate và thời gian restore/save.
- Xu hướng thời gian theo commit hoặc theo tuần.

Đặt link từ điểm dữ liệu đến test report, trace hoặc run cụ thể. Một con số p95 tăng cần dẫn tới bằng chứng để người điều tra biết test nào và điều kiện nào tạo ra thay đổi.

## 19. Ví dụ kế hoạch tối ưu theo bằng chứng

Giả sử pipeline pull request mất 24 phút. Số liệu cho thấy:

| Thành phần | Thời gian |
|---|---:|
| Queue wait | 4 phút |
| Checkout, install và build | 5 phút |
| Unit test | 2 phút |
| Integration test | 4 phút |
| UI test | 7 phút |
| Report và upload | 2 phút |

UI test là phần chạy lâu nhất, nhưng queue wait và install/build cộng lại cũng chiếm 9 phút. Vì vậy, kế hoạch có thể gồm hai luồng: phân tích trace của UI test để loại bỏ chờ cố định và fixture lặp; đồng thời đo cache dependency và runner queue để giảm thời gian ngoài test. Không nên chỉ tăng số UI worker trước khi biết browser và backend có chịu được tải.

Sau mỗi thay đổi, đo lại toàn pipeline. Nếu UI test giảm 3 phút nhưng runner queue tăng 4 phút do matrix concurrency, tổng thời gian còn tệ hơn. Đánh giá phải dựa trên elapsed time của gate và chi phí tài nguyên, không chỉ duration của một bước.

## 20. Checklist theo dõi và tối ưu

- [ ] Đã xác định phạm vi chậm: test, fixture, job, queue hay toàn pipeline.
- [ ] Baseline có đủ lần chạy và cùng điều kiện so sánh.
- [ ] Duration gắn với test ID, run ID, attempt, worker và môi trường.
- [ ] Có p50/p95, số mẫu và xu hướng, không chỉ mean hoặc maximum.
- [ ] Đã xác định test/shard đóng góp nhiều nhất vào elapsed time.
- [ ] Đã phân loại nguyên nhân: setup, wait, network, DB, browser, code, runner, retry hoặc artifact.
- [ ] Mỗi thay đổi có giả thuyết và bằng chứng trước khi sửa.
- [ ] Fixture được tái sử dụng chỉ khi isolation và ownership vẫn đúng.
- [ ] Shard được cân bằng theo duration lịch sử.
- [ ] Concurrency được chọn theo CPU, RAM và capacity của dependency.
- [ ] Không dùng tăng timeout, retry, skip hoặc quarantine để che thời gian chậm.
- [ ] Độ bao phủ và khả năng phát hiện lỗi được giữ nguyên hoặc có quyết định thay đổi rõ ràng.
- [ ] Đã đo trước/sau trên cùng cấu hình và theo dõi lại trong CI.
- [ ] Dashboard có link đến run, report và artifact để điều tra.

Theo dõi test chậm và lựa chọn tối ưu theo bằng chứng giúp nhóm giảm thời gian phản hồi mà vẫn bảo vệ chất lượng. Khi đo đúng từng thành phần, dùng percentile và lịch sử theo test ID, tìm nguyên nhân trước khi thay đổi và xác minh cả tốc độ lẫn độ ổn định sau tối ưu, test suite có thể phát triển mà không biến CI thành nút thắt khó dự đoán.
