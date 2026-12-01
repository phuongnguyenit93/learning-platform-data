# Phân biệt xem trạng thái và thực thi thao tác thay đổi bên ngoài

## 1. Mục tiêu và bối cảnh

Backstage kết nối developer portal với các hệ thống DevOps như Git provider, CI/CD, Kubernetes, cloud, observability và incident management. Từ một trang Component, developer có thể xem build gần nhất, trạng thái deployment, health của workload, alert hoặc lịch sử release. Một số plugin còn cho phép khởi chạy pipeline, restart workload, scale deployment, tạo resource hay thay đổi cấu hình.

Hai nhóm khả năng này có tác động khác nhau. Đọc trạng thái thường chỉ truy vấn dữ liệu để giúp người dùng ra quyết định. Thực thi thao tác thay đổi có thể tạo chi phí, gián đoạn dịch vụ, thay đổi quyền, ghi dữ liệu hoặc ảnh hưởng production. Nếu portal dùng cùng một credential rộng quyền cho cả hai nhóm, một trang hiển thị trạng thái có thể vô tình trở thành đường thực thi lệnh ngoài ý muốn.

Bài học thuộc chương **Tích hợp DevOps** của module `DEVOPS_BACKSTAGE`, tập trung vào thiết kế ranh giới giữa:

- **Read/status:** đọc trạng thái, log, metric, inventory, lịch sử và kết quả operation.
- **Mutation/action:** tạo, cập nhật, xóa, restart, deploy, approve, trigger, cancel hoặc thay đổi cấu hình ở hệ thống ngoài.

Sau bài học, bạn có thể:

1. Phân loại tích hợp theo tác động thực tế thay vì chỉ dựa vào HTTP method hoặc tên plugin.
2. Thiết kế luồng đọc trạng thái với quyền read-only và credential phù hợp.
3. Thiết kế mutation qua backend/plugin hoặc Scaffolder action có kiểm soát.
4. Phân biệt authentication với authorization và cấu hình quyền theo người dùng, tài nguyên, môi trường và loại thao tác.
5. Thêm preview/dry-run, xác nhận, audit, idempotency và xử lý operation bất đồng bộ.
6. Kiểm thử cả luồng xem trạng thái lẫn luồng thay đổi bên ngoài.

## 2. Phân loại theo tác động

### 2.1. Xem trạng thái (read/status)

Các thao tác read/status lấy thông tin hiện có và không chủ ý làm thay đổi trạng thái nghiệp vụ của hệ thống đích. Ví dụ:

- Xem trạng thái workflow, build, test và release.
- Xem Kubernetes Deployment, Pod, Event, ReplicaSet và rollout status.
- Đọc log, metric, trace, alert và dashboard.
- Xem cloud resource inventory, quota, health và chi phí.
- Đọc pull request, commit, branch, issue và lịch sử deployment.
- Xem incident, change request và lịch sử xử lý.
- Poll trạng thái của một operation đã được khởi chạy trước đó.

Read/status vẫn có thể tiết lộ thông tin nhạy cảm. Log có thể chứa dữ liệu cá nhân, hostname nội bộ, stack trace hoặc vô tình có secret. Vì vậy, read-only không có nghĩa là public; vẫn cần authentication, authorization, lọc dữ liệu và audit truy cập khi phù hợp.

### 2.2. Thực thi thay đổi (mutation/action)

Mutation/action làm thay đổi dữ liệu, cấu hình, quyền hoặc trạng thái vận hành ở hệ thống ngoài. Ví dụ:

- Trigger, retry hoặc cancel pipeline.
- Deploy release, rollback, restart hoặc scale workload.
- Tạo/xóa namespace, cluster resource, cloud resource hoặc database.
- Merge pull request, approve deployment hoặc tạo release tag.
- Tạo webhook, cập nhật repository settings hoặc thay đổi branch protection.
- Tạo, acknowledge, resolve hoặc escalate incident.
- Thay đổi IAM role, policy, secret reference hoặc access grant.

Mutation có thể gây gián đoạn, phát sinh chi phí hoặc tạo thay đổi khó đảo ngược. Nó cần quyền cụ thể, giới hạn phạm vi, xác nhận ý định và khả năng truy vết.

### 2.3. Cùng một hệ thống có cả read và mutation

Không nên gắn nhãn toàn bộ tích hợp là read-only hoặc write-enabled. Một hệ thống thường cung cấp cả hai nhóm operation:

| Tích hợp | Read/status | Mutation/action |
| --- | --- | --- |
| Git provider | Đọc repo, branch, PR, commit, check status | Tạo repo, push, merge, tạo tag, thay đổi settings |
| CI/CD | Đọc pipeline run, log, artifact, trạng thái job | Trigger, retry, cancel run, promote release |
| Kubernetes | Đọc resource, event, rollout, health | Apply, patch, scale, restart, delete |
| Cloud platform | Đọc inventory, health, quota, cost | Provision, resize, change network, delete |
| Observability | Đọc metric, trace, log, alert | Acknowledge alert, mute rule, thay dashboard/rule |
| Incident management | Đọc incident, timeline, ownership | Tạo, assign, escalate, resolve incident |
| Secrets/IAM | Đọc metadata và trạng thái rotation được phép | Rotate, revoke, grant, change policy |

Một thao tác như `GET /deployments/:id/status` thường là read. Một thao tác `POST /deployments/:id/restart` là mutation. Tuy nhiên, HTTP method chỉ là tín hiệu kỹ thuật; endpoint `GET` được thiết kế sai vẫn có thể gây side effect. Hãy phân loại theo contract và tác động của operation, rồi dùng allowlist method như một lớp bảo vệ bổ sung.

### 2.4. Đọc trạng thái operation không phải khởi chạy operation

Sau khi trigger deployment, hệ thống đích thường trả operation ID hoặc run ID. Portal cần một luồng read riêng để poll trạng thái:

- Trigger deployment: mutation, có thể dùng `POST`.
- Đọc trạng thái deployment: read, thường dùng `GET`.
- Đọc log của deployment: read, nhưng có thể cần quyền và lọc dữ liệu riêng.
- Cancel deployment: mutation, có thể dùng `POST` hoặc `DELETE` tùy API.

Tách các operation này giúp người xem refresh trang nhiều lần mà không vô tình khởi chạy thêm deployment.

## 3. Kiến trúc tích hợp trong Backstage

### 3.1. Luồng đọc trạng thái

Một plugin frontend có thể gọi API bên ngoài theo ba cách phổ biến:

1. Gọi trực tiếp API public từ trình duyệt nếu API hỗ trợ CORS và không cần giữ credential bí mật ở backend.
2. Dùng Backstage proxy cho trường hợp đơn giản, ví dụ chuyển tiếp request đọc trạng thái tới API đã có sẵn.
3. Xây backend plugin riêng khi cần xử lý credential, chuẩn hóa response, lọc dữ liệu, kiểm tra quyền hoặc kết hợp nhiều upstream.

Luồng điển hình:

```mermaid
flowchart LR
    U["Developer"] --> F["Frontend plugin"]
    F --> B["Backstage backend / proxy"]
    B --> A["External DevOps API"]
    A --> B
    B --> F
    F --> U
```

Frontend chỉ nên nhận dữ liệu cần hiển thị. Token dùng để gọi upstream được giữ ở backend hoặc lấy theo cơ chế delegated identity phù hợp; không nhúng service token vào bundle frontend, query string, local storage hoặc log trình duyệt.

### 3.2. Luồng mutation

Mutation nên đi qua backend có trách nhiệm kiểm tra quyền và dữ liệu đầu vào, hoặc qua Scaffolder workflow cho thao tác chuẩn hóa nhiều bước:

```mermaid
flowchart TD
    U["Developer chọn thao tác"] --> P["Preview / xác định phạm vi"]
    P --> C["Xác nhận ý định"]
    C --> G["Backstage permission policy"]
    G -->|Deny| D["Từ chối và ghi nhận"]
    G -->|Allow| H["Backend plugin hoặc Scaffolder action"]
    H --> V["Validate lại input và precondition"]
    V --> X["External API"]
    X --> O["Operation ID / kết quả"]
    O --> R["Đọc lại trạng thái"]
    R --> A["Audit kết quả"]
```

Ẩn nút trên giao diện chỉ giúp trải nghiệm dễ hiểu. Nó không bảo vệ backend endpoint. Người dùng vẫn có thể gọi trực tiếp API; do đó, authorization phải được kiểm tra ở phía server trên mọi đường thực thi.

### 3.3. Chọn proxy hay backend plugin?

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Chuyển tiếp request đọc đơn giản tới API có sẵn | Backstage proxy với `allowedMethods` giới hạn |
| Cần map dữ liệu, lọc response, che field hoặc kết hợp nhiều API | Backend plugin |
| Cần delegated user identity hoặc kiểm tra quyền theo resource | Backend plugin tích hợp permission framework và credential phù hợp |
| Cần thao tác thay đổi có nhiều bước, log, retry và output | Scaffolder template/custom action |
| Cần thao tác nguy hiểm, cần approval/change window | Backend workflow có approval rõ ràng hoặc hệ thống change-management chuyên dụng |

Proxy chủ yếu chuyển tiếp HTTP request. Nó không tự hiểu nghiệp vụ như “chỉ được restart service thuộc owner của user” hoặc “chỉ deploy production khi có change approval”. Những quyết định này cần được thực thi bởi backend/plugin và upstream policy.

## 4. Thiết kế tích hợp read-only

### 4.1. Dùng credential có quyền đọc

Với luồng status, ưu tiên:

- Token chỉ có scope đọc trạng thái hoặc đọc resource cần hiển thị.
- Tài khoản service riêng cho từng integration, không dùng credential admin chung.
- Giới hạn project, namespace, repository hoặc environment mà token được phép truy cập.
- Tách quyền đọc log/secret metadata khỏi quyền đọc trạng thái thông thường nếu dữ liệu có độ nhạy khác nhau.
- Xoay vòng credential và theo dõi ngày hết hạn.

Nếu upstream hỗ trợ delegated user token, có thể dùng danh tính người dùng để upstream tự quyết định dữ liệu người đó được đọc. Nếu dùng service token chung, Backstage phải kiểm tra người dùng có được phép xem resource trước khi trả dữ liệu.

### 4.2. Giới hạn HTTP method ở Backstage proxy

Proxy backend hỗ trợ `allowedMethods`. Với endpoint chỉ dùng để xem trạng thái, cấu hình `GET` giúp từ chối các method thay đổi như `POST`, `PUT`, `PATCH` và `DELETE`:

```yaml
proxy:
  endpoints:
    '/deployment-status':
      target: https://deploy-api.internal.example.com/v1
      credentials: require
      allowedMethods:
        - GET
```

Frontend gọi qua route `/api/proxy/deployment-status/...` theo path mapping đã cấu hình. `credentials: require` yêu cầu request có Backstage user/service credentials; nó không đồng nghĩa với permission policy cho từng resource, và cũng không tự động biến upstream token thành identity của user.

Nếu upstream cần service credential, không nên mặc định thêm một Authorization header quyền rộng vào proxy dùng chung. Người dùng đã đăng nhập Backstage có thể thử gọi route đó trực tiếp. Hãy ưu tiên backend plugin kiểm tra quyền theo resource và tạo upstream request với scope tối thiểu. Nếu vẫn dùng header credential trong proxy, giới hạn method, route, header và quyền của token ở mức thấp nhất có thể.

### 4.3. Kiểm tra quyền đọc theo resource

Ví dụ: user thuộc nhóm `payments-team` được xem trạng thái workload trong namespace `payments`, còn nhóm khác chỉ xem service public. Backend cần:

1. Xác thực Backstage identity của caller.
2. Lấy entity/resource reference đã được xác định.
3. Kiểm tra permission policy hoặc ownership rule.
4. Chỉ gọi upstream với namespace/project đã được phép.
5. Lọc field nhạy cảm trước khi trả response.

Không cho frontend tự gửi một URL tùy ý rồi backend proxy nguyên URL đó. Điều này có thể biến portal thành open proxy hoặc tạo đường truy cập tới metadata service và endpoint nội bộ không dự kiến.

### 4.4. Cache và freshness của status

Status có thể được cache để giảm tải upstream, nhưng phải định nghĩa:

- TTL theo loại dữ liệu.
- Cách hiển thị thời điểm dữ liệu được đọc gần nhất.
- Cách refresh thủ công.
- Cách xử lý upstream timeout hoặc rate limit.
- Không dùng dữ liệu cache cũ làm bằng chứng cho phép mutation nguy hiểm.

Ví dụ: trạng thái build có thể cache vài chục giây; trạng thái rollout production cần được đọc mới trước khi quyết định rollback hoặc restart. Nếu upstream lỗi, hiển thị “không xác định/không cập nhật được” cùng thời điểm đọc cuối, không tự suy ra trạng thái healthy.

## 5. Thiết kế mutation/action có kiểm soát

### 5.1. Authentication và authorization là hai bước khác nhau

Authentication trả lời “request đến từ ai hoặc service nào?”. Authorization trả lời “identity đó được phép thực hiện thao tác nào trên resource nào?”.

Một request có Backstage token hợp lệ chưa chắc được phép restart workload production. Một service token có quyền gọi API Kubernetes cũng không có nghĩa mọi người dùng Backstage đều được sử dụng quyền đó.

Với mỗi mutation, cần xác định actor, resource, action, scope và policy:

- Actor: user, service hoặc automation nào khởi tạo thao tác?
- Resource: Component, repository, cluster, namespace, environment hoặc incident nào bị tác động?
- Action: restart, deploy, scale, delete, approve hay rotate?
- Scope: môi trường nào, project nào, số lượng resource nào?
- Policy: role, group, ownership, change window hoặc approval nào cho phép thao tác?

### 5.2. Enforce quyền ở backend

Backstage Permission Framework cho phép plugin khai báo permission và policy trung tâm quyết định ALLOW, DENY hoặc CONDITIONAL. Plugin phải thực sự gọi permission framework ở backend; chỉ cấu hình policy mà endpoint không enforce thì không tạo ra lớp bảo vệ.

Không giả định mọi backend endpoint được tự động bảo vệ granular chỉ vì ứng dụng đã cài Permission Framework. Plugin phải khai báo permission, thực hiện authorization check và có policy được cấu hình; nếu thiếu enforcement, route có thể vẫn truy cập được theo mặc định của backend.

Đối với custom backend plugin:

1. Xác thực request và lấy Backstage identity.
2. Tạo permission request cho operation/resource.
3. Gọi permission service để lấy decision.
4. Nếu DENY, dừng trước khi gọi upstream.
5. Nếu CONDITIONAL, đánh giá điều kiện trên resource cụ thể.
6. Chỉ sau khi được phép mới lấy credential và gọi API ngoài.

Không dựa vào việc frontend ẩn nút Deploy hoặc Disable action trong menu. Authorization phải chạy ở backend cho cả request từ UI, script hoặc client khác.

### 5.3. Dùng Scaffolder permission cho action thay đổi

Scaffolder tích hợp với Permission Framework. Có thể kiểm soát:

- `taskCreatePermission`: ai được tạo task/template.
- `actionExecutePermission`: ai được chạy action cụ thể.
- `taskReadPermission`: ai được xem task và log.
- `taskCancelPermission`: ai được hủy task.
- `templateStepReadPermission` và `templateParameterReadPermission`: ai được xem step/parameter được gắn tag.

Ví dụ, chỉ nhóm vận hành production được phép chạy action `acme:deploy:production`; người khác vẫn có thể chạy action deploy staging:

```typescript
import { actionExecutePermission } from '@backstage/plugin-scaffolder-common/alpha';
import {
  createScaffolderActionConditionalDecision,
  scaffolderActionConditions,
} from '@backstage/plugin-scaffolder-backend/alpha';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';

if (isPermission(request.permission, actionExecutePermission)) {
  if (isProductionOperator(user)) {
    return { result: AuthorizeResult.ALLOW };
  }

  return createScaffolderActionConditionalDecision(request.permission, {
    not: scaffolderActionConditions.hasActionId({
      actionId: 'acme:deploy:production',
    }),
  });
}
```

`isProductionOperator` là hàm policy của tổ chức, cần xác định membership/role từ identity source đáng tin cậy. Ví dụ minh họa này cho phép non-operator chạy các action khác nhưng từ chối action production. Policy thực tế cần xử lý cả trường hợp user không có identity hoặc membership chưa tải được.

### 5.4. Tách action đọc và action thay đổi

Đặt tên action thể hiện rõ verb và tác động:

| Action ID | Tác động |
| --- | --- |
| `acme:deploy:getStatus` | Read: lấy trạng thái deployment |
| `acme:deploy:getLogs` | Read: lấy log deployment |
| `acme:deploy:plan` | Read/preview: tính kế hoạch thay đổi, không apply |
| `acme:deploy:apply` | Mutation: triển khai release |
| `acme:deploy:restart` | Mutation: restart workload |
| `acme:deploy:rollback` | Mutation: rollback release |

Không dùng một action chung nhận `operation` tùy ý rồi thực hiện bất kỳ lệnh nào dựa trên input người dùng. Action riêng giúp policy giới hạn chính xác, log dễ hiểu và review template rõ ràng.

### 5.5. Dùng delegated identity hay service identity?

| Mô hình | Ưu điểm | Điều cần kiểm soát |
| --- | --- | --- |
| Delegated user credential | Upstream nhìn thấy actor thật và áp dụng quyền của user | Token scope, consent, expiry, refresh và cách truyền credential an toàn |
| Backend service credential | Dễ quản lý, phù hợp automation và tác vụ được ủy quyền | Backstage phải enforce policy theo user/resource; service account cần quyền tối thiểu |

Không giả định custom action luôn chạy bằng quyền cá nhân đã đăng nhập. Nếu action dùng service credential, upstream thường nhìn thấy service identity. Hãy ghi lại initiating user trong audit của Backstage và dùng delegated credential khi cần upstream enforce quyền theo user.

### 5.6. Xác thực lại input và precondition

Trước mutation, backend phải kiểm tra lại:

- Resource ID có tồn tại và thuộc đúng project/namespace không?
- Environment có nằm trong allowlist của action không?
- User có quyền trên đúng resource và đúng loại operation không?
- Desired state có hợp lệ và nằm trong quota không?
- Release/artifact có được phê duyệt và chưa bị thu hồi không?
- Change request hoặc maintenance window có còn hiệu lực không?

Không tin giá trị owner, namespace, cluster, environment hoặc URL do frontend gửi lên nếu có thể suy ra từ Catalog hay policy server. Validate input ở server và ràng buộc resource bằng định danh đã được kiểm tra.

## 6. Preview, xác nhận và thực thi

### 6.1. Hiển thị trước phạm vi thay đổi

Trước khi chạy mutation, portal nên hiển thị:

- Resource và environment sẽ bị tác động.
- Desired state và current state.
- Release/image/config version.
- Số lượng workload hoặc resource bị ảnh hưởng.
- Tác động dự kiến, downtime hoặc chi phí nếu có.
- Người yêu cầu, change ID và approval cần thiết.

Preview nên được tạo từ API plan/diff hoặc backend logic chỉ đọc. Không xây preview bằng cách gọi endpoint apply rồi cố gắng rollback.

### 6.2. Xác nhận thao tác nguy hiểm

Với thao tác có tác động lớn, yêu cầu người dùng xác nhận rõ nội dung cụ thể. Ví dụ:

```text
Thao tác: Deploy release
Service: payment-api
Environment: production
Release: payment-api:2.4.0
Namespace: payments-prod
Change request: CHG-1842
Tác động: thay image cho Deployment payment-api

Nhập tên service để xác nhận: payment-api
```

Xác nhận phải gắn với payload đã preview. Nếu người dùng đổi target, release hoặc environment sau khi preview, backend cần tạo preview mới và yêu cầu xác nhận lại.

### 6.3. Dry-run phải thật sự không tạo side effect

Scaffolder hỗ trợ dry-run cho custom action khi khai báo `supportsDryRun: true` và xử lý `ctx.isDryRun` trong handler. Khi dry-run:

- Có thể validate input và gọi API plan/read-only.
- Có thể trả output mô tả thay đổi dự kiến.
- Không gọi endpoint create/update/delete/restart/deploy.
- Không tạo webhook, branch, ticket hoặc resource tạm ở hệ thống đích trừ khi đó là hành vi test đã được thiết kế rõ.

Ví dụ khung custom action:

```typescript
export const deployAction = (client: DeployClient) =>
  createTemplateAction({
    id: 'acme:deploy:apply',
    supportsDryRun: true,
    schema: {
      input: {
        service: z => z.string(),
        environment: z => z.enum(['staging', 'production']),
        release: z => z.string(),
        changeRequestId: z => z.string(),
      },
      output: {
        operationId: z => z.string(),
        preview: z => z.string(),
      },
    },
    async handler(ctx) {
      const plan = await client.plan({
        service: ctx.input.service,
        environment: ctx.input.environment,
        release: ctx.input.release,
      });

      ctx.output('preview', plan.summary);

      if (ctx.isDryRun) {
        ctx.logger.info('Dry run validated; no deployment was started');
        return;
      }

      const apply = () =>
        client.apply({
          service: ctx.input.service,
          environment: ctx.input.environment,
          release: ctx.input.release,
          idempotencyKey: ctx.input.changeRequestId,
        });

      const result = ctx.checkpoint
        ? await ctx.checkpoint({
            key: 'deployment.apply.v1',
            fn: apply,
          })
        : await apply();

      ctx.output('operationId', result.operationId);
      ctx.logger.info('Deployment request accepted', {
        operationId: result.operationId,
        service: ctx.input.service,
        environment: ctx.input.environment,
      });
    },
  });
```

Đây là khung minh họa; `DeployClient` và các kiểu dữ liệu cần được cung cấp theo module thực tế. `changeRequestId` chỉ phù hợp làm idempotency key nếu nó định danh duy nhất một ý định deploy. Nếu một change request bao gồm nhiều service/environment hoặc nhiều lần deploy, hãy tạo operation request ID riêng hoặc ghép key từ change ID, resource, action và attempt đã được kiểm soát. Upstream phải thực sự hỗ trợ idempotency key; nếu không, action cần lưu operation ID/ownership ledger và truy vấn trước khi gửi lại request. Permission cho action phải được enforce bởi Scaffolder policy trước khi handler chạy.

### 6.4. Dry-run không thay thế approval

Dry-run chứng minh action có thể validate hoặc mô phỏng kế hoạch. Nó không chứng minh người dùng có quyền production, change request đã được phê duyệt hoặc trạng thái resource vẫn như lúc preview.

Trước khi apply, backend cần:

1. Kiểm tra permission lần cuối.
2. Kiểm tra approval/change ID còn hiệu lực.
3. Đọc lại current state và so sánh với state đã preview.
4. Từ chối hoặc yêu cầu preview lại nếu resource đã thay đổi.
5. Gửi mutation với idempotency key và correlation ID.

### 6.5. Xử lý operation bất đồng bộ

Nhiều hệ thống trả `202 Accepted` hoặc operation ID trước khi deployment hoàn tất. UI nên phân biệt:

- `requested`: yêu cầu đã được gửi.
- `accepted`: upstream đã nhận operation.
- `running`: operation đang thực thi.
- `succeeded`: trạng thái đích đã được xác nhận.
- `failed`: upstream báo lỗi cuối cùng.
- `unknown`: request timeout hoặc không xác định được kết quả.

Không hiển thị “Deploy thành công” chỉ vì HTTP request trả 200/202. Hãy poll operation status bằng read credential, có deadline, backoff và xử lý rate limit. Nếu timeout, báo “chưa xác định được kết quả” và tra cứu operation trước khi cho phép gửi lại.

## 7. Audit và truy vết thay đổi

### 7.1. Một mutation cần để lại bằng chứng gì?

Audit record nên cho phép trả lời:

- Ai đã yêu cầu thao tác?
- Ai hoặc policy nào đã phê duyệt?
- Thao tác nào đã chạy, trên resource nào và ở environment nào?
- Giá trị trước và sau thay đổi là gì?
- Change/ticket/request ID nào liên quan?
- Upstream operation ID hoặc deployment run ID là gì?
- Thời điểm yêu cầu, bắt đầu, hoàn tất và kết quả cuối?
- Nếu thất bại, lỗi thuộc bước nào và có side effect nào đã xảy ra?

Ví dụ audit record:

```json
{
  "event": "deployment.apply",
  "actor": "user:default/alex",
  "service": "component:default/payment-api",
  "environment": "production",
  "release": "payment-api:2.4.0",
  "changeRequestId": "CHG-1842",
  "operationId": "deploy-op-9821",
  "before": {
    "image": "payment-api:2.3.1"
  },
  "after": {
    "image": "payment-api:2.4.0"
  },
  "result": "succeeded"
}
```

Đây là cấu trúc minh họa. Không ghi bearer token, secret, private key, credential hoặc payload nhạy cảm vào audit. Nếu before/after chứa dữ liệu lớn, lưu reference tới snapshot có access control và retention phù hợp.

### 7.2. Kết hợp Scaffolder audit với audit upstream

Scaffolder backend phát audit event cho các hoạt động như tạo task, đọc task, hủy, retry, stream log, dry-run và thực thi task thật. Event `execute` biểu thị khởi tạo/hoàn tất thực thi task thật; event này không phát sinh trong dry-run.

Các event của Scaffolder giúp truy vết ai dùng template và task nào được chạy. Tuy nhiên, nếu action gọi API bên ngoài, hãy ghi thêm operation ID và kết quả do upstream trả về. Audit của Scaffolder không tự mô tả đầy đủ mọi thay đổi nghiệp vụ trong Git provider, Kubernetes hoặc cloud.

### 7.3. Correlation ID xuyên suốt

Mỗi mutation nên có correlation ID/request ID để liên kết:

- Backstage request hoặc Scaffolder task.
- Custom action và backend log.
- Upstream API request.
- Operation/run/deployment ID.
- Change-management record.
- Audit event.

Không dùng tên service hoặc user làm correlation ID vì chúng không duy nhất. Có thể dùng UUID hoặc ID của change request, kèm task ID để phân biệt các lần thử.

## 8. Idempotency, retry và compensation

### 8.1. Vì sao mutation cần idempotent?

Request có thể timeout sau khi upstream đã thực hiện thay đổi nhưng response bị mất. Worker có thể restart, task có thể retry hoặc người dùng bấm lại do không thấy phản hồi. Nếu mỗi lần gọi đều tạo thêm resource hoặc restart lại workload, cùng một ý định có thể tạo nhiều side effect.

Hãy thiết kế:

- Idempotency key ổn định cho cùng một operation.
- Operation ID được lưu để truy vấn kết quả.
- Kiểm tra trạng thái hiện tại trước khi gửi lại mutation.
- Ràng buộc uniqueness hoặc conditional update ở upstream khi có thể.
- Checkpoint cho Scaffolder action nếu task recovery được bật.

Idempotency key cần có scope rõ ràng, ví dụ một change request + resource + action. Không dùng lại key cho hai thao tác khác nhau chỉ vì cùng một service.

### 8.2. Không retry mù quáng

Trước khi retry:

1. Tra cứu operation ID hoặc idempotency key.
2. Đọc trạng thái resource ở upstream.
3. Xác định lần gọi trước đã thành công, đang chạy, thất bại hay chưa rõ.
4. Chỉ gửi lại nếu upstream xác nhận chưa thực hiện hoặc operation có semantics idempotent.

Retry lỗi network, HTTP 429 hoặc 5xx có thể phù hợp với backoff. Lỗi 400/401/403 thường cần sửa input hoặc credential; không nên retry vô hạn.

### 8.3. Tách trạng thái task khỏi trạng thái hệ thống đích

Scaffolder task `completed` chỉ có nghĩa các step đã chạy xong theo logic của template. Nó không tự chứng minh Deployment đã Ready hoặc pipeline đã thành công. Ngược lại, task `failed` không có nghĩa upstream chưa tạo resource.

Sau mutation, luôn đọc trạng thái từ hệ thống đích. Nếu task thất bại sau khi side effect đã xảy ra, cần tiếp tục theo dõi operation hoặc chạy compensation/reconciliation phù hợp.

### 8.4. Compensation phải có giới hạn

Không phải mọi mutation đều có thể rollback. Với operation có thể bù trừ:

- Chỉ rollback resource do task hiện tại tạo/thay đổi.
- Lưu revision hoặc state trước khi apply.
- Thực hiện compensation theo thứ tự ngược với dependency.
- Thiết kế compensation idempotent.
- Ghi lại từng bước rollback thành công/thất bại.

Không tự động xóa resource dùng chung hoặc xóa deployment chỉ vì bước sau thất bại. Nếu không thể xác minh ownership hoặc trạng thái cuối, đánh dấu kết quả `unknown` và chuyển sang reconciliation.

## 9. Ví dụ tích hợp status và deploy

### 9.1. Tách API đọc status khỏi API deploy

Giả sử portal cần hiển thị deployment status và cho phép operator deploy release mới:

| Backend route/action | Tác động | Kiểm soát |
| --- | --- | --- |
| `GET /deployment-status/:service` | Đọc status | Read permission, read-only credential, lọc response |
| `GET /deployment-operations/:id` | Poll operation | Read permission và kiểm tra caller được xem operation |
| `POST /deployment-plan` | Tính preview | Không side effect, validate target |
| `POST /deployment-operations` | Bắt đầu deploy | Production permission, approval, idempotency, audit |
| `POST /deployment-operations/:id/cancel` | Hủy deploy | Cancel permission và kiểm tra trạng thái operation |

Đừng dùng một route `/deployment` có thể đọc hoặc thay đổi dựa trên query parameter tùy ý. Route/action riêng giúp policy và audit dễ kiểm tra.

### 9.2. Template Scaffolder minh họa

Template có thể yêu cầu thông tin release và môi trường, sau đó chạy action preview và action apply. Các action có tiền tố `acme:` là custom action do tổ chức triển khai và đăng ký ở backend:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: deploy-service
  title: Deploy service
  description: Preview và triển khai một release đã được phê duyệt.
spec:
  owner: group:default/platform-team
  type: service
  parameters:
    - title: Deployment request
      required:
        - service
        - environment
        - release
        - changeRequestId
      properties:
        service:
          title: Service
          type: string
        environment:
          title: Environment
          type: string
          enum:
            - staging
            - production
        release:
          title: Release
          type: string
        changeRequestId:
          title: Approved change request
          type: string
  steps:
    - id: preview
      name: Validate and preview deployment
      action: acme:deploy:plan
      input:
        service: ${{ parameters.service }}
        environment: ${{ parameters.environment }}
        release: ${{ parameters.release }}
        changeRequestId: ${{ parameters.changeRequestId }}

    - id: deployStaging
      name: Deploy to staging
      action: acme:deploy:staging
      if: ${{ parameters.environment == 'staging' }}
      input:
        service: ${{ parameters.service }}
        release: ${{ parameters.release }}
        changeRequestId: ${{ parameters.changeRequestId }}

    - id: deployProduction
      name: Deploy to production
      action: acme:deploy:production
      if: ${{ parameters.environment == 'production' }}
      input:
        service: ${{ parameters.service }}
        release: ${{ parameters.release }}
        changeRequestId: ${{ parameters.changeRequestId }}

    - id: verify
      name: Verify deployment status
      action: acme:deploy:getStatus
      input:
        service: ${{ parameters.service }}
        environment: ${{ parameters.environment }}
```

Đây là ví dụ cấu trúc, không phải template có thể chạy ngay. Cần triển khai các custom action, schema, credential và permission policy tương ứng. Step preview chỉ đọc/plan. Step production phải bị giới hạn bằng `actionExecutePermission`; không dựa vào việc người dùng chọn `environment: production` trong form.

Nếu cần bước approval thủ công, hãy tích hợp hệ thống change-management hoặc cơ chế approval phù hợp. Không coi một parameter do người dùng tự nhập như `changeRequestId` là bằng chứng approval; backend phải tra cứu và xác minh change record ở hệ thống có thẩm quyền.

### 9.3. Trình tự thực thi an toàn

Một lần deploy production có thể đi theo trình tự:

1. User mở Component và xem deployment status hiện tại.
2. User chọn release và yêu cầu preview.
3. Backend xác minh release artifact, target environment và change request.
4. Portal hiển thị diff/tác động dự kiến.
5. User xác nhận thao tác.
6. Permission policy kiểm tra user được chạy action production.
7. Backend đọc lại current state, kiểm tra approval còn hiệu lực và gửi mutation với idempotency key.
8. Upstream trả operation ID; Backstage ghi audit event.
9. Portal poll status bằng read endpoint đến trạng thái terminal.
10. Chỉ hiển thị thành công khi deployment đạt trạng thái mong đợi.

## 10. Bảo mật và vận hành

### 10.1. Least privilege và tách credential

- Tách read credential khỏi mutation credential.
- Tách credential staging khỏi production.
- Dùng service identity riêng theo hệ thống hoặc nhóm action.
- Hạn chế scope theo resource, namespace, repository và operation.
- Ưu tiên token ngắn hạn/workload identity nếu upstream hỗ trợ.
- Không dùng token admin toàn tổ chức cho plugin chỉ cần đọc status.

### 10.2. Bảo vệ proxy và backend route

- Không cấu hình proxy thành open proxy nhận target URL tùy ý.
- Với status route, giới hạn `allowedMethods` ở `GET` nếu phù hợp.
- Không đặt `dangerously-allow-unauthenticated` cho endpoint nội bộ cần bảo vệ.
- Tránh tiêm Authorization header có quyền rộng vào proxy route mà nhiều người dùng có thể gọi.
- Dùng backend plugin khi cần permission theo user/resource hoặc cần biến đổi request trước khi gửi upstream.
- Kiểm tra path, query, header và response size để tránh SSRF, header leakage và log injection.

### 10.3. Kiểm soát đầu vào và output

- Validate resource identifier và environment theo allowlist.
- Không cho phép arbitrary shell command hoặc arbitrary URL từ template input.
- Giới hạn độ dài, số lượng và phạm vi mutation.
- Redact secret và thông tin nhạy cảm trong log/output.
- Không trả raw upstream error chứa token, internal endpoint hoặc stack trace cho frontend.
- Đặt timeout và giới hạn kích thước response.

### 10.4. Approval và separation of duties

Với production mutation có rủi ro cao, cân nhắc:

- Người tạo change request không phải người duyệt cuối.
- Approval theo owner/on-call/operations group.
- Maintenance window và freeze period.
- Giới hạn số replica hoặc số resource có thể thay đổi trong một lần.
- Break-glass flow có lý do, thời hạn và audit riêng.

Backstage có thể hiển thị và khởi chạy workflow, nhưng policy approval có thể nằm ở hệ thống change-management. Hãy xác định hệ thống nào là nguồn có thẩm quyền cho quyết định phê duyệt.

## 11. Kiểm thử và ma trận xác minh

### 11.1. Kiểm thử luồng read/status

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| User không có quyền xem resource | Backend trả DENY/403 trước khi gọi upstream |
| Token chỉ có quyền đọc | Status trả dữ liệu; mutation bị upstream từ chối |
| Upstream timeout | UI hiển thị trạng thái không xác định và thời điểm đọc cuối |
| Upstream trả log chứa secret | Backend redacts dữ liệu trước khi trả |
| Proxy nhận POST trên route status | Request bị từ chối bởi `allowedMethods` |
| Frontend gửi URL ngoài allowlist | Backend từ chối, không proxy tùy ý |

### 11.2. Kiểm thử mutation/action

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| User không có production permission | Action bị từ chối, upstream không nhận request |
| Change request không tồn tại/chưa approved | Mutation không được gửi |
| Dry-run | Có preview, không có side effect |
| Input target bị sửa sau preview | Backend yêu cầu preview/xác nhận lại |
| Upstream trả 202 | UI hiển thị accepted/running, chưa báo thành công |
| Request timeout sau khi upstream đã tạo operation | Tra cứu idempotency key/operation ID trước retry |
| Retry cùng operation key | Không tạo side effect trùng |
| Audit sink tạm thời lỗi | Theo policy: buffer/retry hoặc fail closed cho action nhạy cảm |
| Compensation thất bại | Task vẫn báo lỗi và ghi resource cần reconciliation |

### 11.3. Kiểm thử quyền và audit

- Thử gọi backend route trực tiếp, bỏ qua frontend.
- Thử user thuộc nhóm khác và user không có identity.
- Thử resource ngoài namespace/repository được cấp.
- Thử token hết hạn hoặc sai audience.
- Kiểm tra audit có actor, resource, action, operation ID, change ID và outcome.
- Xác minh log không chứa token, secret hoặc payload nhạy cảm.

Với mutation production, dùng sandbox account/project/namespace trong integration test. Không thử delete, restart hoặc rotate trên resource production chỉ để xác nhận permission.

## 12. Troubleshooting

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Status API trả 401 | Thiếu Backstage credential hoặc upstream token hết hạn | Kiểm tra auth flow và credential provider |
| User đăng nhập được nhưng xem resource bị 403 | Authentication thành công nhưng thiếu read permission | Kiểm tra permission policy và resource ownership |
| Mọi user đều có thể gọi mutation | Backend route không enforce permission | Thêm permission check ở server và giới hạn upstream credential |
| Proxy status route vẫn nhận POST | Chưa cấu hình `allowedMethods` hoặc route khác đang mở | Kiểm tra proxy endpoint và path mapping |
| Frontend thấy dữ liệu nhưng upstream ghi nhận service account | Backend dùng shared credential | Ghi actor trong audit; dùng delegated credential nếu cần upstream identity |
| Nút Deploy ẩn nhưng API vẫn chạy được | Chỉ ẩn UI, không enforce backend | Kiểm tra `actionExecutePermission`/backend route |
| Dry-run vẫn tạo resource | Custom action không kiểm tra `ctx.isDryRun` hoặc đánh dấu hỗ trợ sai | Thêm nhánh dry-run trước mọi mutation và test side effect |
| Deploy chạy hai lần | Retry không idempotent hoặc mất operation ID | Dùng idempotency key, checkpoint và read-before-retry |
| Task completed nhưng deployment chưa Ready | Chỉ kiểm tra request accepted | Poll trạng thái target và xác nhận condition cuối |
| Không tìm thấy audit record | Chỉ ghi log frontend hoặc không nối Scaffolder/upstream audit | Ghi audit ở backend và truyền correlation ID |
| Người dùng không xem được task của người khác | Task read policy giới hạn theo creator | Điều chỉnh `taskReadPermission` theo vai trò cần thiết |
| Mutation bị upstream từ chối dù Backstage cho phép | Upstream policy/token scope khác Backstage policy | Đồng bộ policy, scope credential và error mapping |

## 13. Bài tập thực hành

Một Backstage portal tích hợp Git provider, CI/CD và Kubernetes cho service `orders-api`. Developer cần xem trạng thái pipeline và deployment; nhóm vận hành được phép restart staging; chỉ nhóm production operator được deploy production.

Hãy thiết kế:

1. Danh sách read/status và mutation/action cho ba hệ thống.
2. Một proxy endpoint chỉ đọc pipeline/deployment status, giới hạn method và credential.
3. Backend permission rule cho phép user xem đúng resource thuộc nhóm của họ.
4. Hai Scaffolder action riêng: `acme:deploy:getStatus` và `acme:deploy:production`.
5. Permission policy giới hạn production action theo group.
6. Preview/dry-run và bước xác nhận gắn với change request.
7. Idempotency key, operation ID và polling trạng thái sau deploy.
8. Audit record chứa actor, resource, release, change ID và kết quả.
9. Test case cho direct API call, dry-run, retry, timeout và permission denial.

**Tiêu chí hoàn thành:** luồng đọc chỉ có quyền đọc; mutation bị enforce ở backend; người dùng chỉ thực hiện được action trên resource/environment được cấp; dry-run không tạo side effect; retry không lặp thao tác; kết quả được xác nhận từ upstream và có audit truy vết.

## Tài liệu tham khảo chính thức

- [Backstage – Permissions Overview](https://backstage.io/docs/permissions/overview/)
- [Backstage – Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage – Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage – Using the Backstage Proxy from a Plugin](https://backstage.io/docs/tutorials/using-backstage-proxy-within-plugin/)
- [Backstage – Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/)
- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/)
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/)
- [Backstage – Software Template Configuration and Task Recovery](https://backstage.io/docs/features/software-templates/configuration/)
