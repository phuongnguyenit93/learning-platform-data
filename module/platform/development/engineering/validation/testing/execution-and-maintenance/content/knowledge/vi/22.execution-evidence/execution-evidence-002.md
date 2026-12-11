# Gắn log với test ID, run ID, request ID và timestamp

Khi một test thất bại, log của test runner thường chỉ cho biết assertion nào sai hoặc thao tác nào timeout. Nguyên nhân thật có thể nằm ở API, database, queue, service nền hoặc một request khác chạy cùng thời điểm. Nếu log ở mỗi thành phần không chia sẻ định danh và thời gian thống nhất, người điều tra phải đoán dòng log nào thuộc về lần chạy nào.

Gắn log với `test ID`, `run ID`, `request ID` và timestamp tạo ra một đường liên kết từ test đến các dịch vụ mà test gọi. Nhóm có thể lọc toàn bộ sự kiện của một lần chạy, lần theo request qua nhiều thành phần, phân biệt retry và dựng lại trình tự xảy ra lỗi. Đây là nền tảng để thu thập bằng chứng, phân tích thất bại và bảo trì test suite có thể truy vết.

## 1. Phân biệt các định danh

Mỗi định danh có phạm vi và vòng đời riêng. Không nên dùng một UUID duy nhất cho mọi mục đích vì sẽ khó phân biệt một test, một lần chạy, một request và một lần thử lại.

| Định danh | Phạm vi | Vòng đời | Dùng để trả lời |
|---|---|---|---|
| `run_id` | Một lần thực thi pipeline hoặc test suite | Từ khi job bắt đầu đến khi kết thúc | Sự kiện này thuộc lần chạy CI nào? |
| `test_id` | Một test case logic trong một phiên bản suite | Ổn định qua các lần chạy nếu runner cung cấp ID ổn định | Test nào tạo ra sự kiện? |
| `test_execution_id` | Một lần thực hiện cụ thể của test trong một run | Một lần thực thi, kể cả retry | Lần thực thi nào của test đã tạo log? |
| `attempt` / `retry` | Một lần thử của test hoặc thao tác | Tăng theo mỗi lần chạy lại | Đây là lần đầu hay lần retry? |
| `request_id` | Một request nhận bởi một service hoặc một hop | Riêng cho từng request/hop theo quy ước hệ thống | Request cụ thể nào thất bại? |
| `correlation_id` | Một luồng nghiệp vụ hoặc workflow xuyên nhiều service | Giữ nguyên trong toàn bộ luồng liên quan | Các request và sự kiện nào cùng thuộc một thao tác nghiệp vụ? |
| `trace_id` / `span_id` | Một distributed trace và từng đơn vị công việc trong trace | Trace bao phủ các span liên quan | Request đi qua những service và bước nào? |

`run_id` nên duy nhất giữa các pipeline run, chẳng hạn ID do CI cấp hoặc UUID được tạo khi bắt đầu. `test_id` nên đại diện cho test logic, không dùng số thứ tự test trong danh sách vì thứ tự có thể thay đổi. `test_execution_id` phân biệt lần chạy của test trong một run; `attempt` cho biết lần thử cụ thể. Nếu runner cung cấp ID test ổn định, dùng ID đó và kết hợp với run ID để tạo khóa thực thi.

`request_id` thường được tạo ở ranh giới nhận request. Khi request đi qua nhiều service, mỗi service có thể ghi request ID riêng cho hop của mình, đồng thời giữ `correlation_id` hoặc `trace_id` để nối các sự kiện. Quy ước phải rõ ràng: nếu gateway giữ nguyên một request ID xuyên suốt toàn bộ chuỗi, hãy ghi đó là ID đầu vào; nếu service tạo ID mới, lưu cả ID cha hoặc trace context để không làm đứt liên kết.

Không nhầm `correlation_id` với `trace_id`. Correlation ID là khóa liên kết do hệ thống hoặc ứng dụng quy định cho một luồng nghiệp vụ. Trace ID theo chuẩn tracing như W3C Trace Context và thường đi cùng span ID để mô tả quan hệ cha-con và thời gian của từng bước. Một hệ thống có thể dùng trace ID làm correlation ID nếu quy ước được thống nhất, nhưng hai khái niệm không tự động đồng nghĩa.

## 2. Thiết kế bộ trường log tối thiểu

Log phục vụ điều tra nên có cấu trúc, có thể lọc và có tên trường thống nhất. Log JSON theo từng dòng (JSON Lines) phù hợp để thu thập từ nhiều tiến trình và hệ thống tập trung.

Một bản ghi log cho test có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `timestamp` | Thời điểm sự kiện theo định dạng chuẩn, tốt nhất là UTC |
| `level` | Mức độ: debug, info, warn, error |
| `event` | Tên sự kiện ngắn, ổn định, ví dụ `test.started` hoặc `http.request.failed` |
| `message` | Mô tả dễ đọc cho người vận hành |
| `run_id` | Lần chạy CI/test suite |
| `test_id` | Test logic liên quan |
| `test_execution_id` | Lần thực hiện cụ thể của test |
| `attempt` | Số lần thử hoặc retry |
| `request_id` | Request liên quan, nếu có |
| `correlation_id` | Workflow hoặc thao tác nghiệp vụ liên quan |
| `trace_id`, `span_id` | Distributed trace, nếu có |
| `service`, `environment` | Thành phần và môi trường phát log |
| `duration_ms` | Thời gian xử lý đo tại tiến trình phát log |
| `status`, `error_code` | Kết quả và mã lỗi có thể phân loại |

Không phải mọi dòng log đều cần mọi trường. Log khởi tạo suite có thể chưa có `test_id`; log của test không gọi API có thể không có `request_id`. Hãy bảo đảm các trường có ý nghĩa được truyền xuyên suốt, còn trường không áp dụng thì có thể bỏ qua hoặc để null theo quy ước của hệ thống.

Ví dụ hai dòng JSON cho một request lỗi:

```json
{"timestamp":"2026-12-11T04:10:02.123Z","level":"info","event":"test.started","run_id":"ci-4821","test_id":"profile-save","test_execution_id":"ci-4821-profile-save-1","attempt":0,"service":"e2e-runner","environment":"staging"}
{"timestamp":"2026-12-11T04:10:04.812Z","level":"error","event":"http.request.failed","run_id":"ci-4821","test_id":"profile-save","test_execution_id":"ci-4821-profile-save-1","attempt":0,"request_id":"req-73a1","correlation_id":"flow-9c20","service":"profile-api","environment":"staging","duration_ms":2680,"status":503,"error_code":"UPSTREAM_UNAVAILABLE"}
```

Các giá trị ID ở ví dụ chỉ là dữ liệu giả lập. Trong hệ thống thật, hãy dùng ID được tạo theo quy tắc thống nhất và tránh đưa dữ liệu cá nhân, token hoặc nội dung bí mật vào trường log.

## 3. Tạo run ID và test execution ID

`run_id` nên được tạo đúng một lần ở đầu job và truyền cho mọi tiến trình con. Nếu CI đã cấp ID duy nhất, ưu tiên dùng ID đó hoặc kết hợp tên project/job để tránh va chạm giữa các hệ thống. Nếu chạy cục bộ, có thể tạo UUID khi khởi động test runner.

Test runner cần phát log bắt đầu và kết thúc cho từng test. Mỗi sự kiện nên ghi `run_id`, `test_id`, `test_execution_id`, `attempt`, project/browser và worker. Khi test retry, giữ nguyên `test_id` và `run_id`, nhưng phân biệt attempt hoặc execution ID. Nhờ đó, nhóm biết lần đầu thất bại còn lần sau thành công, thay vì gộp hai kết quả thành một.

Ví dụ minh họa với Playwright Test:

```ts
import { test } from '@playwright/test';

const runId = process.env.CI_RUN_ID;
if (!runId) throw new Error('CI_RUN_ID must be set by the test launcher');

test('lưu hồ sơ', async ({ page }, testInfo) => {
  const testId = testInfo.testId;
  const testExecutionId = `${runId}:${testId}:retry-${testInfo.retry}`;

  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level: 'info',
    event: 'test.started',
    run_id: runId,
    test_id: testId,
    test_execution_id: testExecutionId,
    attempt: testInfo.retry,
    project: testInfo.project.name,
    worker: testInfo.workerIndex,
  }));

  await page.goto('/profile');
  // Các bước kiểm thử tiếp theo...
});
```

`testInfo.testId`, `testInfo.retry`, `testInfo.project.name` và `testInfo.workerIndex` giúp nhận diện test, lần retry, project và worker trong Playwright Test. Mẫu trên minh họa một sự kiện bắt đầu; trong dự án thật, nên đóng gói thành fixture hoặc reporter để phát cả sự kiện kết thúc, trạng thái, duration và lỗi. `CI_RUN_ID` phải được tạo một lần bởi CI hoặc launcher trước khi khởi động runner rồi truyền cho mọi worker. Không tạo fallback UUID ở phạm vi module trong mỗi worker vì mỗi tiến trình có thể nhận một run ID khác nhau.

Nếu cần ID thực thi không phụ thuộc cách ghép chuỗi, tạo UUID riêng cho mỗi attempt và lưu `test_id`, `run_id`, `attempt` bên cạnh. Điều quan trọng là khóa có thể truy vấn và quan hệ giữa test logic với từng attempt không bị mất.

## 4. Gắn request ID và correlation ID vào request

Test ID cho biết test nào tạo hoạt động; request ID cho biết request cụ thể nào đi qua một service. Correlation ID liên kết các request phát sinh từ cùng một luồng nghiệp vụ. Khi test gọi API trực tiếp, client có thể truyền correlation ID và một request ID duy nhất cho từng lần gọi nếu hợp đồng hệ thống hỗ trợ.

Ví dụ với Node.js `fetch`:

```ts
import { randomUUID } from 'node:crypto';

async function callProfileApi(input: {
  baseUrl: string;
  runId: string;
  testId: string;
  testExecutionId: string;
  correlationId: string;
}) {
  const requestId = randomUUID();
  const startedAt = performance.now();

  const response = await fetch(`${input.baseUrl}/api/profile`, {
    headers: {
      'x-run-id': input.runId,
      'x-test-id': input.testId,
      'x-test-execution-id': input.testExecutionId,
      'x-correlation-id': input.correlationId,
      'x-request-id': requestId,
    },
  });

  const durationMs = performance.now() - startedAt;
  console.log(JSON.stringify({
    timestamp: new Date().toISOString(),
    level: response.ok ? 'info' : 'error',
    event: 'http.response.received',
    run_id: input.runId,
    test_id: input.testId,
    test_execution_id: input.testExecutionId,
    correlation_id: input.correlationId,
    request_id: requestId,
    status: response.status,
    duration_ms: Math.round(durationMs),
  }));

  return response;
}
```

Các header `x-run-id`, `x-test-id`, `x-test-execution-id`, `x-correlation-id` và `x-request-id` là ví dụ về quy ước nội bộ; chúng không phải tên header bắt buộc của HTTP. Hãy thống nhất tên header giữa test runner, gateway và service. Không cho phép client tùy ý ghi đè các trường định danh tin cậy nếu hệ thống có ranh giới bảo mật; gateway có thể xác thực, chuẩn hóa hoặc tạo lại request ID.

Request ID trong ví dụ được tạo mới cho từng lần gọi. Correlation ID giữ nguyên trong cùng workflow. Nếu service nhận request và tạo request ID nội bộ mới, log cả ID nhận vào và ID nội bộ hoặc ghi quan hệ cha-con để truy vấn vẫn nối được chuỗi.

Với UI test chạy qua browser, không nhất thiết phải chèn request ID tĩnh vào mọi request bằng một header chung. Hãy truyền correlation ID ở mức browser context hoặc session nếu kiến trúc cho phép, còn gateway/service tạo request ID riêng cho từng request. Với request từ bên thứ ba, không thêm header tùy tiện vì có thể gây preflight CORS hoặc gửi thông tin kiểm thử ra ngoài phạm vi dự kiến.

## 5. Truyền ngữ cảnh qua service và tác vụ bất đồng bộ

Một request có thể đi qua API gateway, service nghiệp vụ, database, message broker và worker nền. Nếu mỗi thành phần chỉ ghi ID cục bộ, việc điều tra sẽ dừng ở ranh giới service. Hãy truyền ngữ cảnh theo hợp đồng rõ ràng:

1. Gateway nhận hoặc tạo `request_id`, xác định `correlation_id` và tạo trace context nếu tracing được bật.
2. Service ghi các ID vào log khi nhận request.
3. Khi gọi service khác, truyền correlation/trace context và ghi request ID của hop mới.
4. Khi phát message, đưa correlation ID và trace context vào metadata/header của message theo chuẩn broker hoặc ứng dụng.
5. Consumer khôi phục context khi xử lý message và ghi ID vào log.
6. Khi workflow kết thúc, ghi sự kiện hoàn tất hoặc thất bại với cùng correlation ID.

Ví dụ metadata của message:

```json
{
  "message_id": "msg-18b2",
  "correlation_id": "flow-9c20",
  "causation_id": "req-73a1",
  "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
  "run_id": "ci-4821",
  "test_id": "profile-save"
}
```

`message_id` nhận diện message; `causation_id` chỉ ra sự kiện hoặc request đã tạo message; `correlation_id` liên kết workflow; `traceparent` mang trace context theo W3C Trace Context. Tùy chính sách, `run_id` và `test_id` có thể được giữ trong môi trường kiểm thử để truy ngược về test. Không nên mặc định đưa các header nội bộ của test vào message production nếu chúng không cần thiết hoặc có thể tiết lộ thông tin về pipeline.

Nếu message được xử lý nhiều lần, ghi `message_id`, attempt của consumer và trạng thái xử lý. Đừng dùng lại cùng một `request_id` cho nhiều request độc lập. Giữ nguyên correlation ID để nối workflow, nhưng mỗi lần nhận request hoặc xử lý message nên có định danh riêng.

## 6. Dùng distributed tracing khi cần theo dõi nhiều service

Log cho biết từng sự kiện; distributed tracing cho biết quan hệ giữa các bước và thời gian của chúng. Khi một test tạo nhiều request, trace giúp nhìn thấy service nào gọi service nào, span nào chậm và lỗi phát sinh ở đâu.

W3C Trace Context định nghĩa header `traceparent` để truyền trace ID, parent span ID và cờ trace. Các thư viện tương thích OpenTelemetry có thể tự động tạo và truyền context qua HTTP hoặc message broker khi được cấu hình instrumentation phù hợp. Nên dùng chuẩn này thay vì tự tạo một định dạng trace riêng.

Một trace có thể có cấu trúc:

```text
test: profile-save
└── browser action: click Save
    └── HTTP POST /api/profile
        └── profile-service: update profile
            ├── database: UPDATE profile
            └── publish profile.updated
                └── notification-worker: process message
```

Mỗi span nên ghi thời gian bắt đầu, duration, trạng thái và các thuộc tính có ích như service, endpoint hoặc test ID. Không ghi payload nhạy cảm vào span attributes. Trace ID nên được lưu trong log để người điều tra có thể mở trace từ một dòng log hoặc tìm log từ trace.

Không cần bật tracing chi tiết cho mọi test nếu chi phí thu thập lớn. Có thể bật sampling cho pipeline nightly, lỗi quan trọng hoặc một tỷ lệ nhỏ của test run. Với lần chạy lỗi cần bằng chứng đầy đủ, hãy chọn chính sách sampling phù hợp để trace không bị bỏ qua đúng lúc cần điều tra.

## 7. Ghi timestamp đúng cách

Timestamp cho biết sự kiện xảy ra khi nào, nhưng chỉ hữu ích khi định dạng và cách đo thời gian nhất quán. Nên dùng timestamp UTC theo RFC 3339/ISO 8601, có ký hiệu `Z` hoặc offset rõ ràng, ví dụ `2026-12-11T04:10:02.123Z`.

Các quy tắc quan trọng:

- Ghi thời gian sự kiện ở UTC để so sánh giữa runner, service và database.
- Đồng bộ đồng hồ máy bằng NTP hoặc cơ chế tương đương; ghi nhận nếu hệ thống có clock skew đáng kể.
- Dùng độ chính xác phù hợp, thường là mili giây hoặc micro giây khi cần phân tích sự kiện gần nhau.
- Ghi `duration_ms` bằng đồng hồ monotonic trong cùng tiến trình, không lấy hiệu hai wall-clock timestamp từ hai máy khác nhau.
- Phân biệt thời điểm sự kiện xảy ra (`timestamp`) với thời điểm hệ thống thu thập log (`observed_at`) nếu log được chuyển tiếp hoặc gửi trễ.
- Không trộn timestamp local không có timezone trong cùng một hệ thống log.

Đồng hồ wall-clock có thể được điều chỉnh bởi NTP hoặc người vận hành; do đó thời gian có thể nhảy tiến hoặc lùi. Đồng hồ monotonic phù hợp để đo duration vì không bị thay đổi theo giờ hệ thống. Khi so sánh log từ nhiều máy, timestamp UTC giúp sắp xếp gần đúng, nhưng clock skew vẫn có thể khiến thứ tự hai sự kiện rất gần nhau bị đảo. Với luồng quan trọng, bổ sung trace parent-child, sequence number hoặc timestamp tại cùng một service để hiểu quan hệ nhân quả.

Ví dụ bản ghi có cả thời điểm sự kiện và thời gian xử lý:

```json
{
  "timestamp": "2026-12-11T04:10:02.123Z",
  "observed_at": "2026-12-11T04:10:02.180Z",
  "duration_ms": 2680,
  "event": "http.request.completed"
}
```

## 8. Gắn log với test runner và CI metadata

CI cung cấp nhiều thông tin cần lưu để một log có thể được tìm lại: workflow/run ID, job name, attempt của job, commit SHA, branch, pull request, runner OS, container image và thời điểm bắt đầu. Kết hợp metadata CI với `test_id` và `request_id` để truy vấn theo nhiều hướng.

Một metadata record có thể gồm:

```json
{
  "run_id": "ci-4821",
  "job_id": "e2e-chromium-1",
  "commit_sha": "<commit-sha>",
  "branch": "feature/profile-save",
  "runner_os": "linux",
  "browser": "chromium",
  "browser_version": "<version>",
  "environment": "staging",
  "started_at": "2026-12-11T04:09:00Z"
}
```

Ghi metadata một lần ở đầu job và đưa các trường cần thiết vào log từng test. Tránh sao chép mọi biến môi trường vào log; chỉ allowlist các giá trị không nhạy cảm cần cho tái hiện. Các biến như token, password, cookie, private key hoặc URL có query chứa thông tin xác thực phải được loại bỏ.

Nếu job được retry ở cấp CI, giữ `run_id` gốc nếu nền tảng coi đó là cùng workflow run, đồng thời ghi `job_attempt` hoặc `workflow_attempt` để phân biệt. Nếu lần chạy lại được tạo thành workflow run mới, dùng run ID mới và lưu `rerun_of` trỏ về run cũ. Quy ước này giúp so sánh lần đầu và lần chạy lại mà không trộn log.

## 9. Tổ chức log để dễ truy vấn

Đưa log vào hệ thống tập trung hoặc lưu artifact theo định dạng nhất quán. Trường định danh nên là field riêng, không chỉ nhúng trong câu `message`.

Ví dụ truy vấn khái niệm:

```text
run_id = "ci-4821"
AND test_id = "profile-save"
ORDER BY timestamp ASC
```

Để lần theo một request:

```text
request_id = "req-73a1"
OR correlation_id = "flow-9c20"
OR trace_id = "4bf92f3577b34da6a3ce929d0e0e4736"
```

Tên cú pháp truy vấn tùy hệ thống log. Mục tiêu là có thể lọc theo `run_id`, thu hẹp bằng `test_id`, mở rộng qua `correlation_id` hoặc `trace_id`, rồi sắp xếp theo timestamp. Nếu log JSON được lưu dưới dạng text không parse field, việc tìm kiếm sẽ kém chính xác và khó tổng hợp.

Đặt tên `event` ổn định theo quy ước như `test.started`, `test.failed`, `http.request.started`, `http.request.completed`, `db.query.failed` và `job.cancelled`. Tránh dùng nội dung message làm tên sự kiện vì message thường thay đổi và khó thống kê.

## 10. Bảo mật và chất lượng dữ liệu log

Log có thể chứa thông tin xác thực, dữ liệu người dùng, dữ liệu thử nghiệm hoặc nội dung request. Định danh giúp liên kết sự kiện nhưng không có nghĩa nên ghi toàn bộ payload.

- Không ghi password, bearer token, session cookie, private key hoặc secret.
- Che hoặc loại bỏ email, số điện thoại, địa chỉ và dữ liệu cá nhân nếu không cần thiết.
- Không đưa payload đầy đủ vào `message`, span attribute hoặc query string.
- Kiểm tra và làm sạch dữ liệu đầu vào để tránh log injection qua newline hoặc ký tự điều khiển.
- Giới hạn quyền đọc log và artifact; đặt retention theo nhu cầu điều tra.
- Không chấp nhận `run_id`, `test_id` hoặc `correlation_id` từ client bên ngoài mà không xác thực hoặc chuẩn hóa ở ranh giới tin cậy.
- Tránh dùng ID chứa tên người dùng, email hoặc thông tin nội bộ nhạy cảm.

Khi cần ghi dữ liệu để tái hiện, ưu tiên fixture giả lập, mã tham chiếu hoặc bản đã làm sạch. Nếu phải liên kết với một bản ghi trong hệ thống, dùng ID kỹ thuật có quyền truy cập kiểm soát thay vì sao chép toàn bộ nội dung bản ghi vào log.

## 11. Quy trình điều tra một test thất bại

Giả sử test `profile-save` thất bại trong CI và báo HTTP 503. Có thể điều tra theo trình tự:

1. Tìm `run_id` của job và xác nhận commit, browser, môi trường, job attempt.
2. Lọc log theo `test_id` để xác định test execution và attempt bị lỗi.
3. Tìm `request_id` trong log runner hoặc response để xác định request thất bại.
4. Dùng `correlation_id` hoặc `trace_id` để tìm log ở gateway, profile service, database và worker nền.
5. Sắp xếp theo timestamp và xem `duration_ms` để tìm đoạn chậm hoặc bị gián đoạn.
6. So sánh attempt đầu và retry; xác định lỗi có ổn định hay chỉ xuất hiện trong một lần.
7. Đối chiếu trace, screenshot, response code và dữ liệu fixture đã làm sạch.
8. Ghi lại định danh và điều kiện tái hiện trong defect để người khác có thể tìm đúng log.

Nếu chỉ có `run_id` mà không có `test_id`, sẽ khó biết test nào tạo request. Nếu chỉ có `test_id` mà thiếu `request_id`, khó lần theo request qua nhiều service. Nếu thiếu timestamp hoặc duration, khó xác định thứ tự và vị trí tiêu thụ thời gian. Các trường này bổ sung cho nhau và nên được thiết kế cùng nhau ngay từ đầu.

## 12. Checklist triển khai

- [ ] Mỗi pipeline run có `run_id` duy nhất và được truyền đến worker.
- [ ] Mỗi test có `test_id` ổn định và `test_execution_id` cho lần thực thi.
- [ ] Retry có trường `attempt` hoặc `retry` để phân biệt các lần thử.
- [ ] Mỗi request có `request_id` theo quy ước của service.
- [ ] `correlation_id` được truyền qua các service và tác vụ bất đồng bộ liên quan.
- [ ] Trace context W3C/OpenTelemetry được truyền khi hệ thống dùng distributed tracing.
- [ ] Log có cấu trúc, tên field và event nhất quán.
- [ ] Timestamp được ghi theo UTC; duration đo bằng đồng hồ monotonic.
- [ ] Log có service, environment, status, error code và duration khi phù hợp.
- [ ] Có thể truy vấn từ run ID đến test, request, correlation và trace.
- [ ] Log và trace không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Defect lưu các ID và điều kiện cần thiết để tìm lại bằng chứng.

Khi log gắn được test ID, run ID, request ID và timestamp, mỗi lần chạy kiểm thử trở thành một chuỗi sự kiện có thể truy vết. Nhóm có thể đi từ test thất bại đến request cụ thể, từ request đến service liên quan và từ đó đến trace hoặc log nền. Kết hợp định danh rõ ràng, timestamp chuẩn, log có cấu trúc và quy tắc bảo mật giúp điều tra nhanh hơn và giữ bằng chứng có thể tái lập qua các lần chạy.
