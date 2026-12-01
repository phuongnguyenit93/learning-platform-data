# Theo dõi trạng thái, nhật ký và lỗi từng bước

## 1. Vì sao cần theo dõi Scaffolder task?

Trong module **DEVOPS_BACKSTAGE**, Software Templates cung cấp golden paths để lập trình viên tạo service, website, thư viện, API hoặc tài nguyên hạ tầng. Một lần chạy template có thể gồm nhiều bước: lấy skeleton, render file, tạo repository, cấu hình CI, mở pull request, đăng ký Component vào Software Catalog và triển khai lên môi trường thử nghiệm.

Các bước này có thể gọi nhiều hệ thống ngoài và mất từ vài giây tới vài phút. Nếu chỉ hiển thị một thông báo “đang tạo” hoặc “thất bại”, người dùng không biết:

- Task đang chờ worker hay đang chạy?
- Bước nào đã hoàn thành, bước nào đang thực thi?
- Action nào tạo ra lỗi đầu tiên?
- Các bước sau có bị bỏ qua không?
- Có thể hủy hoặc retry an toàn không?
- Repository hoặc tài nguyên ngoài nào đã được tạo trước khi task thất bại?

Scaffolder quản lý mỗi lần chạy template như một **task độc lập** có ID riêng. Backend lưu trạng thái task và các sự kiện phát sinh trong quá trình thực thi; frontend theo dõi tiến độ, log từng step và kết quả cuối cùng.

Bài học này hướng dẫn cách đọc task lifecycle, theo dõi step status, xem log trực tiếp và lịch sử sự kiện, chẩn đoán lỗi, hủy/retry task, bật recovery khi worker gặp sự cố và thiết kế action có thể phục hồi an toàn.

## 2. Kiến trúc thực thi và theo dõi task

Luồng cơ bản:

~~~mermaid
flowchart TD
    USER["Người dùng chọn Template<br/>và gửi parameters"]
    FRONT["Scaffolder Frontend"]
    API["Scaffolder Backend API"]
    BROKER["Task Broker / Task Store"]
    WORKER["Task Worker"]
    ACTIONS["Actions theo thứ tự<br/>fetch / publish / register / deploy"]
    EVENTS["Task events và step logs"]
    UI["Task Page / Task List"]
    EXT["Git provider / Catalog / Cloud"]

    USER --> FRONT --> API --> BROKER
    BROKER --> WORKER --> ACTIONS
    ACTIONS <--> EXT
    WORKER --> EVENTS
    BROKER --> EVENTS
    EVENTS --> API --> UI
    UI --> FRONT
~~~

Các thành phần:

| Thành phần | Trách nhiệm |
| --- | --- |
| Scaffolder Frontend | Thu thập parameters, gửi yêu cầu tạo task và hiển thị tiến độ |
| Scaffolder Backend | Kiểm tra template, parameters, permissions và tạo task |
| Task Broker | Lưu/đọc task, phân phối task cho worker, ghi event và xử lý cancel/retry |
| Task Worker | Claim task và chạy các step/action theo thứ tự |
| Template Action | Thực hiện một công việc cụ thể như fetch file, publish repository hoặc gọi API |
| Task Event | Ghi nhận log, trạng thái step, completion, cancellation hoặc recovery |
| Task Page | Hiển thị task status, step progress, log và output cho người dùng |

Một task có ID duy nhất. ID này được trả về khi Scaffolder tạo task thành công; người dùng có thể mở lại trang chi tiết để xem task và log sau khi rời khỏi trang tạo template.

## 3. Vòng đời của task và step

Task có trạng thái tổng thể; mỗi step cũng có trạng thái riêng. Không nên nhầm trạng thái task với trạng thái của một step.

### 3.1. Trạng thái task

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| `open` | Task đã được tạo và đang chờ worker claim hoặc đã được đưa lại hàng đợi sau recovery | Worker có hoạt động và có nhận task không? |
| `processing` | Worker đã claim task và đang thực thi | Step hiện tại, log mới nhất và heartbeat |
| `completed` | Task đã hoàn thành thành công | Output links, repository và Catalog registration |
| `failed` | Một step thất bại và task kết thúc theo luồng lỗi | Step đầu tiên lỗi, exception và side effects đã xảy ra |
| `cancelled` | Task đã nhận yêu cầu hủy và kết thúc | Step nào đã chạy trước khi hủy? |

Schema trạng thái Scaffolder cũng có giá trị `skipped`; giá trị này thường có ý nghĩa rõ nhất ở cấp step, khi điều kiện `if` không thỏa hoặc step không được chạy sau một lỗi trước đó.

~~~mermaid
stateDiagram-v2
    [*] --> open: Task được tạo
    open --> processing: Worker claim
    processing --> completed: Tất cả step cần thiết thành công
    processing --> failed: Step lỗi
    processing --> cancelled: Nhận yêu cầu hủy
    processing --> open: Recovery sau worker crash / stale heartbeat
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
~~~

Sơ đồ mô tả luồng thường gặp. Task recovery có thể đưa task đang `processing` trở lại `open` khi heartbeat đã stale và tính năng recovery được bật.

### 3.2. Trạng thái step

Mỗi step có `id`, `name`, action và trạng thái thực thi:

| Trạng thái step | Ý nghĩa |
| --- | --- |
| `open` | Step chưa được thực thi |
| `processing` | Action của step đang chạy |
| `completed` | Action hoàn thành |
| `failed` | Action phát sinh lỗi |
| `cancelled` | Action bị hủy |
| `skipped` | Step không được chạy do điều kiện hoặc luồng lỗi |

Ví dụ một template tạo service:

~~~yaml
steps:
  - id: fetch
    name: Fetch service skeleton
    action: fetch:template
    input:
      url: ./skeleton

  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: register
    name: Register in Catalog
    action: catalog:register
    input:
      repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
      catalogInfoPath: /catalog-info.yaml
~~~

Task detail có thể hiển thị:

| Step ID | Step name | Status | Log |
| --- | --- | --- | --- |
| `fetch` | Fetch service skeleton | completed | Đã tải skeleton và render file |
| `publish` | Publish repository | processing | Đang tạo repository trên GitHub |
| `register` | Register in Catalog | open | Chờ step publish hoàn tất |

Nếu step `publish` thất bại, step `register` thường bị bỏ qua vì không có output hợp lệ từ step trước.

### 3.3. Step có điều kiện

Trường `if` trong `spec.steps` có thể quyết định step có được chạy hay không:

~~~yaml
steps:
  - id: deploy
    name: Deploy to staging
    action: acme:deploy
    if: ${{ parameters.deployToStaging }}
    input:
      environment: staging
~~~

Nếu điều kiện không thỏa, step được đánh dấu `skipped`. Khi đọc log, hãy phân biệt step bị skip do điều kiện với step bị skip vì một step trước đó thất bại.

## 4. Theo dõi task trong giao diện Backstage

### 4.1. Trang tạo template

Người dùng truy cập `/create`, chọn Template, nhập parameters, xem lại dữ liệu và nhấn Create. Sau khi backend tạo task, frontend nhận task ID và chuyển sang trang theo dõi task.

Trang task thường hiển thị:

- Trạng thái tổng thể.
- Các step theo thứ tự khai báo.
- Step đang chạy và thời gian bắt đầu/kết thúc.
- Log của từng step.
- Nút Cancel khi task còn có thể hủy.
- Output links khi task hoàn tất, ví dụ repository hoặc Catalog entity.

Nếu task thất bại, chọn step lỗi để xem log liên quan. Hãy tìm **lỗi đầu tiên làm task thất bại**; các step sau bị skip có thể chỉ là hậu quả.

### 4.2. Task List

Từ trang Create, mở menu ngữ cảnh ở góc phải phía trên và chọn **Task List** để xem những lần chạy template trước đây. Mỗi lần chạy có task ID riêng, ngay cả khi người dùng chọn cùng một Template và nhập cùng parameters.

Task List giúp:

- Tìm task theo người tạo hoặc trạng thái trong phạm vi quyền được cấp.
- Mở lại task đã hoàn thành/thất bại.
- Xem log và output của một lần chạy cũ.
- Chọn Start Over để khởi chạy một task mới từ đầu với parameters được điền sẵn.

**Start Over** khác với **Retry**. Start Over tạo một execution mới; Retry gọi lại task cũ theo cơ chế retry của Scaffolder.

### 4.3. Frontend hook theo dõi event stream

`@backstage/plugin-scaffolder-react` cung cấp hook `useTaskEventStream(taskId)`. Hook trả về trạng thái tổng hợp để giao diện render:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `loading` | Đang tải trạng thái ban đầu hoặc kết nối stream |
| `error` | Lỗi khi lấy/stream task events |
| `task` | Task metadata và trạng thái tổng thể |
| `steps` | Step state được nhóm theo step ID |
| `stepLogs` | Các dòng log theo từng step ID |
| `completed` | Task đã kết thúc thành công |
| `cancelled` | Task đã bị hủy |
| `output` | Output cuối cùng của task nếu có |

Ví dụ component:

~~~tsx
import { useTaskEventStream } from '@backstage/plugin-scaffolder-react';

export function TaskProgress({ taskId }: { taskId: string }) {
  const stream = useTaskEventStream(taskId);

  if (stream.loading) {
    return <Progress />;
  }

  if (stream.error) {
    return <ErrorPanel error={stream.error} />;
  }

  return (
    <div>
      <h2>Task status: {stream.task?.status ?? 'unknown'}</h2>

      {Object.entries(stream.steps).map(([stepId, step]) => (
        <section key={stepId}>
          <h3>{stepId}</h3>
          <p>Status: {step.status}</p>
          <pre>
            {(stream.stepLogs[stepId] ?? []).join('\n')}
          </pre>
        </section>
      ))}

      {stream.completed && <p>Scaffolder task completed.</p>}
      {stream.cancelled && <p>Scaffolder task cancelled.</p>}
    </div>
  );
}
~~~

Các component `Progress` và `ErrorPanel` là UI minh họa, có thể thay bằng component của ứng dụng. Trong giao diện production, cần xử lý cả trường hợp chưa có task metadata, stream reconnect và task đã kết thúc trước khi người dùng mở trang.

## 5. Task API: truy vấn trạng thái và sự kiện

Các endpoint dưới đây thuộc Scaffolder backend. Base URL thường là:

~~~text
{backend.baseUrl}/api/scaffolder
~~~

Trong môi trường local, URL thường bắt đầu bằng `http://localhost:7007/api/scaffolder`. Reverse proxy hoặc backend base URL của tổ chức có thể thay đổi đường dẫn.

### 5.1. Các endpoint chính

| Method | Endpoint | Mục đích |
| --- | --- | --- |
| POST | `/v2/tasks` | Tạo task từ Template và parameters |
| GET | `/v2/tasks` | Liệt kê task |
| GET | `/v2/tasks/:taskId` | Lấy metadata và trạng thái task |
| GET | `/v2/tasks/:taskId/eventstream` | Nhận sự kiện/log trực tiếp bằng SSE |
| GET | `/v2/tasks/:taskId/events` | Lấy snapshot event đã ghi |
| POST | `/v2/tasks/:taskId/cancel` | Gửi tín hiệu hủy task |
| POST | `/v2/tasks/:taskId/retry` | Retry task đã thất bại |

Ví dụ lấy trạng thái:

~~~http
GET /api/scaffolder/v2/tasks/9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

Task response thường có các trường:

~~~json
{
  "id": "9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1",
  "createdAt": "2026-11-30T09:30:00.000Z",
  "lastHeartbeatAt": "2026-11-30T09:30:18.000Z",
  "status": "processing",
  "spec": {
    "templateInfo": {
      "entityRef": "template:default/nodejs-service"
    },
    "steps": []
  }
}
~~~

Đây là response rút gọn để minh họa cấu trúc; nội dung `spec` thực tế chứa các bước, parameters và metadata của template.

### 5.2. Liệt kê task và lọc

Task API v2 hỗ trợ lọc theo người tạo và trạng thái, cùng phân trang:

~~~http
GET /api/scaffolder/v2/tasks?createdBy=user:default/jane-doe&status=failed&limit=20&offset=0
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

Các query parameter thường dùng:

| Parameter | Ý nghĩa |
| --- | --- |
| `createdBy` | EntityRef của người tạo |
| `status` | Một hoặc nhiều trạng thái cần lọc |
| `limit` | Số task tối đa trong một trang |
| `offset` | Số bản ghi bỏ qua |
| `order` | Thứ tự sắp xếp theo field được API hỗ trợ |

Frontend cũng có `ScaffolderApi.listTasks` với `filterByOwnership: 'owned' | 'all'`, `limit` và `offset`. Kết quả thực tế còn bị giới hạn bởi Permission Framework; filter `all` không có nghĩa người dùng mặc nhiên được xem task của mọi người.

### 5.3. Snapshot events và event stream

Hai endpoint cung cấp hai cách lấy log:

- **Event stream:** giữ kết nối SSE để nhận event mới khi task đang chạy.
- **Events snapshot:** trả về danh sách event đã có tại thời điểm truy vấn.

Ví dụ lấy event snapshot:

~~~http
GET /api/scaffolder/v2/tasks/9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1/events?after=12
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

`after` là event ID dùng để lấy sự kiện sau một mốc đã biết, hữu ích khi client cần tiếp tục đọc sau khi reconnect hoặc phân trang theo tiến trình sự kiện.

Event có cấu trúc khái quát:

~~~json
{
  "id": 13,
  "taskId": "9e82d7b0-4e6a-4c4d-9e8b-7f1d9c1f42a1",
  "type": "log",
  "createdAt": "2026-11-30T09:30:19.000Z",
  "body": {
    "message": "Repository created successfully",
    "stepId": "publish",
    "status": "completed"
  }
}
~~~

Các loại event được dùng trong task stream gồm:

| Event type | Ý nghĩa |
| --- | --- |
| `log` | Có log hoặc thay đổi trạng thái liên quan tới step |
| `completion` | Task phát event hoàn tất |
| `cancelled` | Task bị hủy |
| `recovered` | Task được khôi phục sau sự cố worker khi recovery được bật |

Không phải mọi event đều có đủ `stepId` hoặc `status`; hai trường này là optional trong event body.

### 5.4. SSE và long polling

Frontend mặc định có thể sử dụng EventStream để nhận log liên tục. Nếu kết nối SSE bị proxy hoặc mạng đóng sớm, Scaffolder có tùy chọn long polling làm phương án thay thế.

Tài liệu frontend hiện hành hướng dẫn đăng ký `ScaffolderClient` với `useLongPollingLogs: true` trong `packages/app/src/apis.ts` khi gặp lỗi event stream đóng sớm. Tùy phiên bản Backstage, import `ScaffolderClient` có thể nằm ở `@backstage/plugin-scaffolder` hoặc đã được chuyển sang `@backstage/plugin-scaffolder-common`; hãy dùng API đúng với package đang cài.

## 6. Ghi log trong custom action

Custom action nhận `ctx.logger` là LoggerService để ghi thông tin trong quá trình thực thi. Những log này giúp người dùng và đội Platform biết action đang làm gì.

Ví dụ:

~~~ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';

export const createRepositoryCheckAction = () =>
  createTemplateAction({
    id: 'acme:repository:check',
    description: 'Check whether the requested repository is available',
    schema: {
      input: {
        repository: z => z.string(),
      },
      output: {
        available: z => z.boolean(),
      },
    },
    async handler(ctx) {
      ctx.logger.info('Checking repository availability');

      const available = await checkRepository(ctx.input.repository);

      if (!available) {
        ctx.logger.warn('Repository name is already in use');
        throw new Error('Repository name is unavailable');
      }

      ctx.logger.info('Repository name is available');
      ctx.output('available', true);
    },
  });
~~~

`checkRepository` là hàm nghiệp vụ minh họa cần được triển khai. Ví dụ thể hiện cách log các mốc có ích và để lỗi được truyền về task engine. Không log raw request, token hoặc nội dung secret để tìm lỗi.

### 6.1. Viết log có ích

Một log tốt nên trả lời được:

- Action đang thực hiện công việc gì?
- Đang thao tác trên resource nào (dùng ID/slug không nhạy cảm)?
- Kết quả thành công hay thất bại?
- Nếu lỗi, bước kiểm tra tiếp theo là gì?

Ví dụ:

~~~ts
ctx.logger.info('Creating repository', {
  repository: repositorySlug,
  visibility: 'private',
});

ctx.logger.info('Repository created', {
  repositoryUrl,
});
~~~

Không ghi:

- Access token, refresh token, password hoặc API key.
- Secret value được truyền qua `environment.secrets`.
- Toàn bộ headers hoặc request body có thể chứa credential.
- Nội dung file cấu hình có private key hoặc thông tin kết nối.

Backstage tự động mask secrets trong Scaffolder logs và secrets chỉ khả dụng cho backend actions, không gửi về frontend. Tuy nhiên, masking không thay thế việc thiết kế log an toàn: custom action không nên tự ghép secret vào message, error hoặc URL.

### 6.2. Không nuốt lỗi

Khi action gặp lỗi, cần ném lỗi để task engine đánh dấu step là failed:

~~~ts
try {
  await publishRepository();
} catch (error) {
  ctx.logger.error('Publishing repository failed');
  throw new Error('Unable to publish repository');
}
~~~

Ví dụ trên cố ý trả thông báo đã làm sạch. Trong thực tế, có thể wrap lỗi với nguyên nhân kỹ thuật không nhạy cảm và giữ cause để backend log/monitoring điều tra. Không chỉ log lỗi rồi return bình thường; nếu return thành công, Scaffolder có thể đánh dấu step completed dù công việc chưa hoàn tất.

### 6.3. Phân biệt task log và backend log

| Nơi ghi | Mục đích | Người xem |
| --- | --- | --- |
| Task event/log | Tiến độ và thông báo liên quan trực tiếp tới từng step | Người chạy template và người có quyền đọc task |
| Backend application log | Stack trace, lỗi database, lỗi worker, integration và hạ tầng | Đội vận hành/platform |
| Audit event | Ai tạo, xem, hủy, retry hoặc stream task; khi nào và kết quả | Security/Compliance/Platform |
| Log hệ thống ngoài | Request và trạng thái từ Git provider, cloud, CI/CD | Đội sở hữu hệ thống ngoài |

Task log không thay thế backend log hoặc audit log. Khi điều tra sự cố production, cần ghép task ID, step ID và timestamp giữa các nguồn log.

## 7. Khi một step thất bại

Theo mặc định, khi một step lỗi:

1. Scaffolder ghi log và đánh dấu step là `failed`.
2. Task được đánh dấu `failed`.
3. Các step tiếp theo không chạy và thường hiển thị `skipped`.
4. Người dùng có thể mở step lỗi để xem log.
5. Người vận hành xác định nguyên nhân trước khi retry hoặc Start Over.

Ví dụ:

~~~text
Task: nodejs-service
Status: failed

fetch       completed
publish     failed
register    skipped
notify      skipped
~~~

Nếu `publish` lỗi vì repository đã tồn tại, step `register` không có repository URL hợp lệ để đăng ký. Việc nó bị skip không phải lỗi độc lập thứ hai.

### 7.1. Chạy cleanup sau lỗi

Template có thể dùng status check functions `failure()` và `always()` trong trường `if` để chạy cleanup hoặc audit step sau khi có lỗi:

~~~yaml
steps:
  - id: createRepo
    name: Create repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}

  - id: deploy
    name: Deploy to staging
    action: acme:deploy
    input:
      repositoryUrl: ${{ steps.createRepo.output.remoteUrl }}

  - id: cleanup
    name: Cleanup partial resources
    action: acme:cleanup
    if: ${{ failure() }}
    input:
      repositoryUrl: ${{ parameters.repoUrl }}

  - id: audit
    name: Record workflow result
    action: debug:log
    if: ${{ always() }}
    input:
      message: 'Scaffolder workflow reached its final stage'
~~~

`failure()` chỉ chạy step khi một step trước đó thất bại; `always()` chạy bất kể các step trước thành công hay thất bại. Dùng cleanup để xử lý tài nguyên đã tạo dở, nhưng cleanup cũng có thể thất bại và cần log riêng.

Không đặt một bước cleanup có tính phá hủy ở `always()` nếu nó có thể xóa tài nguyên đã tạo thành công. Hãy thiết kế điều kiện và kiểm tra trạng thái resource trước khi thực hiện.

### 7.2. Chẩn đoán theo step

Khi thấy step failed:

1. Xác định `stepId` và action ID.
2. Tìm log đầu tiên có thông báo lỗi, không chỉ xem dòng cuối.
3. Đọc input đã truyền cho action nhưng tránh hiển thị secret.
4. Kiểm tra output của step trước nếu action hiện tại phụ thuộc vào output đó.
5. Đối chiếu backend logs tại cùng timestamp và task ID.
6. Kiểm tra hệ thống ngoài: Git provider, Catalog, cloud API, registry hoặc deployment platform.
7. Xác định side effect đã xảy ra trước khi chọn retry hay Start Over.

## 8. Hủy task và giới hạn của cancellation

Người dùng có thể chọn Cancel trên trang task hoặc gọi:

~~~http
POST /api/scaffolder/v2/tasks/{taskId}/cancel
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

Backend gửi tín hiệu hủy tới Task Broker. Khi task bị hủy:

- Các step tiếp theo sẽ không được thực thi theo luồng bình thường.
- Step đang chạy chỉ dừng ngay nếu action hỗ trợ cancellation.
- Nếu action đang gọi API ngoài nhưng không truyền abort signal hoặc không có cơ chế dừng, request ngoài có thể tiếp tục.
- Một side effect đã hoàn thành trước lúc hủy không tự động được rollback.

### 8.1. Hỗ trợ cancellation trong custom action

Action context có `signal?: AbortSignal`. Custom action nên truyền signal tới API/fetch hoặc thư viện hỗ trợ cancellation:

~~~ts
async handler(ctx) {
  ctx.logger.info('Starting external operation');

  const response = await fetch(externalApiUrl, {
    method: 'POST',
    signal: ctx.signal,
  });

  if (!response.ok) {
    throw new Error('External operation failed');
  }

  ctx.logger.info('External operation completed');
}
~~~

Nếu thư viện ngoài không hỗ trợ AbortSignal, action cần có timeout, kiểm tra trạng thái và cơ chế cleanup phù hợp. Không nên hứa rằng Cancel sẽ đảo ngược thao tác đã gửi tới GitHub, cloud hoặc hệ thống triển khai.

## 9. Retry, Start Over và task recovery

Ba cơ chế có mục đích khác nhau:

| Cơ chế | Hành vi | Dùng khi |
| --- | --- | --- |
| Retry | Tiếp tục chạy lại task đã lỗi theo cơ chế retry của backend | Lỗi tạm thời hoặc đã khắc phục nguyên nhân |
| Start Over | Tạo một task execution mới từ đầu, parameters cũ được điền sẵn và có thể chỉnh | Muốn chạy lại toàn bộ workflow hoặc đổi input |
| Task Recovery | Backend tự khôi phục task bị worker crash/timeout khi cấu hình bật | Cần tăng khả năng tiếp tục task sau sự cố hạ tầng |

### 9.1. Retry không luôn có cùng semantics

Scaffolder API có endpoint:

~~~http
POST /api/scaffolder/v2/tasks/{taskId}/retry
Authorization: Bearer <BACKSTAGE_TOKEN>
~~~

API trả task ID cho execution được retry. Tài liệu API mô tả retry bắt đầu task lại từ điểm thất bại. Tuy nhiên, hành vi cụ thể phụ thuộc task recovery:

- Khi task recovery được bật, các step đã hoàn thành được bỏ qua; Scaffolder tiếp tục từ step chưa hoàn tất và khôi phục step outputs.
- Khi task recovery tắt (mặc định), retry chạy lại các step theo hành vi cũ; secrets bị xóa khi task được claim và các step có thể chạy lại từ đầu.

Do đó, trước khi retry task đã publish repository hoặc tạo cloud resource, phải kiểm tra xem lần chạy trước đã tạo side effect nào. Retry không thay thế việc xác minh trạng thái resource bên ngoài.

### 9.2. Task recovery

Cấu hình cơ bản:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 30 }
~~~

Khi bật recovery:

- Task ở trạng thái `processing` nhưng heartbeat stale có thể được đưa về `open`.
- Secrets được giữ tới khi task đạt trạng thái kết thúc (`completed` hoặc `failed`).
- Các step đã hoàn thành được bỏ qua khi tiếp tục.
- Step outputs đã hoàn tất được phục hồi để các step sau dùng lại.
- Event `recovered` có thể được phát để UI biết task đã được khôi phục.

`lastHeartbeatAt` trên task giúp nhận biết thời điểm worker gần nhất báo heartbeat. Nếu task ở `processing` quá lâu mà heartbeat không đổi, hãy kiểm tra worker, database, process và recovery configuration trước khi kết luận action bị treo.

### 9.3. Workspace serialization là cấu hình riêng

Bật `taskRecovery.enabled` không tự động lưu toàn bộ filesystem workspace. Nếu task tạo file trong workspace và cần giữ file đó sau khi worker restart, phải cài workspace provider và cấu hình riêng:

~~~yaml
scaffolder:
  taskRecovery:
    enabled: true
    staleTimeout: { seconds: 30 }
    workspaceProvider: gcpBucket
    gcsBucket:
      name: acme-scaffolder-workspaces
~~~

Provider phải được cài và đăng ký trong backend. Các lựa chọn được tài liệu hóa gồm:

| Provider | Đặc điểm |
| --- | --- |
| `database` | Lưu workspace vào database; giới hạn 50 MB và phù hợp development, không khuyến nghị production |
| `gcpBucket` | Lưu workspace trong Google Cloud Storage; cần cấu hình workload identity và bucket |

Ví dụ cài module GCP:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-scaffolder-backend-module-gcp
~~~

~~~ts
// packages/backend/src/index.ts
backend.add(import('@backstage/plugin-scaffolder-backend-module-gcp'));
~~~

Không cấu hình `workspaceProvider` nếu chưa cài và đăng ký module tương ứng; backend có thể từ chối provider chưa được đăng ký.

### 9.4. Thiết kế action idempotent

Khi task có thể retry hoặc recovery, một action có thể được gọi lại dù lần gọi trước đã tạo side effect. Ví dụ action tạo repository có thể tạo thành công ở Git provider, nhưng worker crash trước khi Scaffolder ghi nhận step hoàn tất.

Action nên:

- Kiểm tra resource đã tồn tại trước khi tạo.
- Dùng idempotency key hoặc external operation ID nếu API hỗ trợ.
- Lưu/checkpoint kết quả của side effect đã hoàn tất.
- Nếu resource đã tồn tại và thuộc đúng task, trả lại kết quả hiện có thay vì tạo trùng.
- Không xóa resource đã tồn tại trước task nếu không chứng minh được task sở hữu nó.

Ví dụ dùng checkpoint:

~~~ts
const repository = await ctx.checkpoint({
  key: 'createRepository.v1',
  fn: async () => {
    return await createRepository({
      name: ctx.input.name,
    });
  },
});

ctx.output('repositoryUrl', repository.url);
~~~

Checkpoint lưu kết quả thành công theo key trong phạm vi task. Nếu task được phục hồi và key đã hoàn thành, callback có thể được bỏ qua và giá trị đã lưu được trả lại. Khi thay đổi kiểu output hoặc semantics của checkpoint, hãy đổi key version như `createRepository.v2`.

## 10. Quyền đọc, hủy và retry task

Task logs có thể chứa thông tin về repository, tên resource và trạng thái triển khai. Vì vậy, không phải mọi user đều được phép xem tất cả task.

Scaffolder tích hợp Permission Framework với các permission chính:

| Permission | Mục đích |
| --- | --- |
| `scaffolder.task.read` | Đọc task và log/sự kiện của task |
| `scaffolder.task.cancel` | Hủy task |
| `scaffolder.task.create` | Tạo task mới và được dùng trong kiểm tra retry |

Các permission exports này hiện được cung cấp qua alpha entry point `@backstage/plugin-scaffolder-common/alpha`; hãy đối chiếu package/version đang cài trước khi import. Plugin kiểm tra quyền ở backend, còn policy quyết định user nào được đọc, tạo hoặc hủy task.

Backend kiểm tra task-level authorization theo principal và policy:

- GET task và đọc event stream cần quyền đọc task.
- Cancel cần quyền cancel và quyền đọc task.
- Retry cần quyền tạo task và quyền đọc task gốc.
- List task có thể lọc theo ownership conditions để người dùng chỉ nhìn thấy task được phép.

Ví dụ policy có thể cho phép user đọc/hủy task do chính họ tạo; nhóm Platform có quyền xem tất cả task; một nhóm operator được retry task thuộc service mà họ quản lý. Hãy định nghĩa các quy tắc này trong Permission Policy thay vì chỉ ẩn nút Cancel/Retry ở frontend.

## 11. Audit events và khả năng truy vết

Task logs mô tả tiến trình bên trong workflow; Audit Events ghi nhận hoạt động truy cập và thao tác với Scaffolder.

Scaffolder backend phát audit event với `eventId: task` và `actionType` tương ứng:

| actionType | Hoạt động |
| --- | --- |
| `create` | Tạo task |
| `list` | Liệt kê task |
| `get` | Xem task |
| `cancel` | Hủy task |
| `retry` | Retry task |
| `stream` | Mở task event stream |
| `events` | Đọc snapshot event |
| `dry-run` | Chạy dry-run task |
| `stale-cancel` | Hệ thống tự động hủy task stale |
| `execute` | Bắt đầu/kết thúc thực thi task thật; không phát sinh cho dry-run |

Với audit event của dry-run, metadata có `meta.isDryLog: true` để phân biệt với execution thật.

Để điều tra một lần chạy:

1. Lấy task ID từ UI/API.
2. Xem task metadata và `createdAt`.
3. Xem step status và event log.
4. Ghi lại step ID, event ID và timestamp có lỗi.
5. Tìm audit event create/execute/cancel/retry cùng task ID.
6. Đối chiếu backend log và log của hệ thống ngoài.

Không nên dùng task log làm audit trail bất biến duy nhất. Nếu tổ chức cần lưu lịch sử dài hạn, hãy chuyển audit events và log vận hành sang hệ thống observability/SIEM phù hợp với chính sách retention.

## 12. Bảo vệ secrets trong log và task details

Scaffolder hỗ trợ secret parameters và `scaffolder.defaultEnvironment.secrets`. Secrets chỉ được cung cấp cho backend actions, không hiển thị trong frontend form. Backstage tự động mask secrets trong task logs.

Ví dụ:

~~~yaml
scaffolder:
  defaultEnvironment:
    secrets:
      GITHUB_TOKEN: ${GITHUB_TOKEN}
      REGISTRY_TOKEN: ${REGISTRY_TOKEN}
~~~

Action có thể dùng:

~~~yaml
steps:
  - id: publish
    name: Publish package
    action: acme:package:publish
    input:
      token: ${{ environment.secrets.REGISTRY_TOKEN }}
~~~

Quy tắc:

- Không log secret dù hệ thống có masking.
- Không đưa secret vào output, URL, error message hoặc generated file.
- Không đưa raw parameters chứa secret vào audit event.
- Chỉ truyền secret tới action thực sự cần.
- Hạn chế người có quyền đọc task và event logs.
- Khi bật task recovery, hiểu rõ secrets được giữ tới terminal state; bảo vệ database/workspace và giới hạn quyền vận hành tương ứng.

## 13. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Task ở `open` quá lâu | Worker chưa claim, worker dừng hoặc concurrency limit | Kiểm tra worker logs, process và queue |
| Task ở `processing` nhưng không có log mới | Action đang chờ API ngoài, worker treo hoặc stream bị đứt | Kiểm tra heartbeat, backend logs và hệ thống ngoài |
| Task báo failed ở step publish | Token thiếu quyền, repo đã tồn tại, branch/ruleset hoặc API lỗi | Mở log step publish và kiểm tra Git provider |
| Step sau bị skipped | Step trước failed hoặc điều kiện `if` không thỏa | Kiểm tra lỗi đầu tiên và step condition |
| Cancel không dừng action ngay | Action không hỗ trợ AbortSignal hoặc request ngoài đã gửi | Kiểm tra `ctx.signal` và trạng thái resource ngoài |
| Retry tạo repository trùng | Action không idempotent hoặc task recovery chưa bật | Kiểm tra side effect và idempotency/checkpoint |
| Task không được phục hồi | `taskRecovery.enabled` chưa bật, heartbeat chưa stale hoặc workspace provider sai | Kiểm tra config, worker và module provider |
| Task recovery bỏ qua step đã hoàn tất | Đây là hành vi mong đợi khi recovery bật | Kiểm tra step outputs và checkpoint |
| Task không có workspace file sau restart | Recovery bật nhưng workspace serialization chưa bật | Cài và cấu hình workspace provider |
| Event stream đóng sớm | Proxy/network đóng SSE | Kiểm tra EventStream; cân nhắc `useLongPollingLogs: true` |
| Không xem được task/log | Thiếu `scaffolder.task.read` hoặc task-level condition không thỏa | Kiểm tra identity và Permission Policy |
| Không hủy được task | Thiếu `task.cancel` hoặc task không còn ở trạng thái có thể hủy | Kiểm tra permission và task status |
| Không retry được task | Thiếu `task.create` hoặc không có quyền đọc task gốc | Kiểm tra policy và ownership |
| Task hoàn tất nhưng repository không thấy | Output link sai hoặc publish action trả URL khác | Kiểm tra output và Git provider |
| Log không có nội dung action | Custom action không dùng `ctx.logger` | Bổ sung log theo các mốc nghiệp vụ |
| Lỗi chỉ thấy ở backend log | Exception bị wrap/không được ghi vào task log | Giữ lỗi có thông báo an toàn và đối chiếu task ID |

### 13.1. Event stream đóng sớm

Nếu trang task không cập nhật log nhưng task vẫn chạy:

1. Mở Developer Tools → Network.
2. Tìm request `/api/scaffolder/v2/tasks/{taskId}/eventstream`.
3. Kiểm tra response có `Content-Type: text/event-stream` không.
4. Kiểm tra reverse proxy/load balancer có timeout hoặc buffering SSE không.
5. Xem backend logs khi client disconnect.
6. Nếu cần, cấu hình Scaffolder client dùng long polling thay cho EventStream.

Không kết luận task thất bại chỉ vì browser mất kết nối. Có thể tải lại trang Task Page hoặc lấy task/event snapshot qua API.

### 13.2. Task stale

Nếu task ở `processing` nhưng heartbeat không đổi:

1. Xác định worker nào đã claim task.
2. Kiểm tra log worker tại thời điểm `lastHeartbeatAt`.
3. Kiểm tra API ngoài có request bị treo hoặc timeout không.
4. Nếu recovery bật, xác minh `staleTimeout` và workspace provider.
5. Nếu recovery tắt, đánh giá side effect trước khi hủy hoặc tạo task mới.

Không tự động xóa task chỉ vì không có log mới; một action có thể đang chờ một thao tác ngoài kéo dài.

## 14. Checklist vận hành cho DEVOPS_BACKSTAGE

### Theo dõi tiến độ

- [ ] Mỗi lần chạy có task ID được lưu và có thể truy cập lại.
- [ ] Task List lọc theo ownership/status phù hợp.
- [ ] Task detail hiển thị status, step và log.
- [ ] Event stream hoặc long polling hoạt động sau reload/reconnect.
- [ ] Có thể phân biệt step failed, skipped và cancelled.
- [ ] Output links được kiểm tra sau khi task completed.

### Xử lý lỗi và phục hồi

- [ ] Custom actions log các mốc nghiệp vụ có ích.
- [ ] Error message đủ rõ nhưng không lộ secret.
- [ ] Cleanup step dùng `failure()` hoặc `always()` đúng mục đích.
- [ ] Custom actions hỗ trợ AbortSignal khi có thể.
- [ ] Side effects được thiết kế idempotent.
- [ ] Checkpoint được dùng cho thao tác tốn kém hoặc tạo resource.
- [ ] Task recovery được kiểm thử khi worker restart.
- [ ] Workspace provider được cấu hình riêng nếu cần giữ file sau restart.

### Bảo mật và audit

- [ ] Task read/cancel/create permissions được cấu hình.
- [ ] Task-level ownership conditions được kiểm thử.
- [ ] Secrets không xuất hiện trong task logs, outputs hoặc audit events.
- [ ] Audit events được gửi tới nơi lưu trữ phù hợp.
- [ ] Log retention và backup phù hợp yêu cầu vận hành.
- [ ] Task ID, step ID và timestamp được dùng để liên kết log giữa các hệ thống.

## 15. Bài thực hành định hướng

Xây một template `nodejs-service` cho DEVOPS_BACKSTAGE với các step fetch skeleton, publish repository, register Catalog và deploy staging.

1. Tạo template có step ID ổn định và tên step dễ hiểu.
2. Chạy task và quan sát trạng thái `open`, `processing`, `completed`.
3. Thêm custom action ghi log bằng `ctx.logger` ở các mốc bắt đầu, thành công và lỗi.
4. Làm cho step publish thất bại trong môi trường thử nghiệm; xác định step nào failed và step nào skipped.
5. Thêm cleanup step với `if: ${{ failure() }}` để xử lý tài nguyên tạo dở.
6. Hủy một task đang chạy và kiểm tra custom action có phản ứng với `ctx.signal`.
7. Mở Task List, truy vấn task bằng API v2 và tải snapshot events.
8. Kiểm tra event stream; thử long polling nếu môi trường test đóng SSE sớm.
9. Retry một task đã lỗi sau khi xác minh side effect của lần chạy trước.
10. Bật `scaffolder.taskRecovery.enabled` trong môi trường staging và mô phỏng worker restart.
11. Thêm checkpoint cho action tạo resource để tránh tạo trùng sau recovery.
12. Cấu hình task permissions để người dùng chỉ đọc/hủy task thuộc phạm vi được phép.
13. Đối chiếu task logs, backend logs và audit events bằng task ID.
14. Xác minh không có token hoặc secret xuất hiện trong log và output.

**Kết quả mong đợi:** người học có thể theo dõi task và step status, đọc event/log, xác định nguyên nhân lỗi đầu tiên, sử dụng cancel/retry/recovery đúng cách, xây custom action có log và cancellation support, đồng thời bảo vệ task history và secrets trong DEVOPS_BACKSTAGE.

## Tài liệu tham khảo

- [Backstage – Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage – Tasks API](https://backstage.io/docs/next/features/software-templates/api/tasks/)
- [Backstage – Scaffolder API](https://backstage.io/docs/features/software-templates/api/scaffolder/)
- [Backstage – Software Template Configuration and Task Recovery](https://backstage.io/docs/next/features/software-templates/configuration/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/next/features/software-templates/writing-custom-actions/)
- [Backstage – Writing Templates and Step Conditions](https://backstage.io/docs/next/features/software-templates/writing-templates/)
- [Backstage – Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/next/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage – useTaskEventStream API](https://backstage.io/api/stable/functions/_backstage_plugin-scaffolder-react.index.useTaskEventStream.html)
- [Backstage – TaskStream API](https://backstage.io/api/stable/types/_backstage_plugin-scaffolder-react.index.TaskStream.html)
- [Backstage – LogEvent API](https://backstage.io/api/next/types/_backstage_plugin-scaffolder-common.index.LogEvent.html)
- [Backstage – ScaffolderTask API](https://backstage.io/api/stable/types/_backstage_plugin-scaffolder-common.index.ScaffolderTask.html)
