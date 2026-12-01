# Kiểm soát log, dữ liệu nhạy cảm và kết quả trả về

## Mục tiêu học tập

Sau bài học thuộc chương **Custom actions**, bạn có thể:

1. Phân biệt backend logs, Scaffolder task events và audit events.
2. Thiết kế input/output schema để custom action chỉ nhận và công bố dữ liệu cần thiết.
3. Ghi log có cấu trúc bằng `ctx.logger` mà không làm lộ token, password, dữ liệu cá nhân hoặc payload nội bộ.
4. Sử dụng `ui:field: Secret`, `environment.secrets` và permission tags để bảo vệ thông tin nhạy cảm.
5. Trả kết quả bằng `ctx.output` và sử dụng output trong các bước tiếp theo.
6. Kiểm soát ai được đọc task, task logs, parameter, step và thực thi action.
7. Thiết kế thông báo lỗi, retry và audit trail có thể điều tra mà không tiết lộ bí mật.

Trong mô-đun **DEVOPS_BACKSTAGE**, custom actions mở rộng Scaffolder để kết nối hệ thống nội bộ, cấp tài nguyên cloud, tạo repository hoặc gọi API DevOps. Những action này thường xử lý credential và dữ liệu có thể được lưu trong task history, logs hoặc output. Vì vậy, kiểm soát log, dữ liệu nhạy cảm và kết quả trả về là một phần của thiết kế action, không phải công việc bổ sung sau khi tích hợp đã chạy.

## 1. Ba bề mặt dữ liệu cần quản lý

Khi một Scaffolder task chạy, dữ liệu có thể xuất hiện ở nhiều nơi. Ba bề mặt quan trọng có mục đích khác nhau:

```mermaid
flowchart TB
  USER["Developer submits template"]
  TEMPLATE["Template parameters / steps"]
  ENGINE["Scaffolder task engine"]
  ACTION["Custom action handler"]
  LOGGER["Backend logger<br/>ctx.logger"]
  TASK["Scaffolder task events<br/>steps, logs, outputs"]
  AUDIT["Audit events<br/>create, read, cancel, stream"]
  OUTPUT["Step outputs<br/>ctx.output"]
  UI["Task page / template output"]
  NEXT["Later template steps"]
  USER --> TEMPLATE
  TEMPLATE --> ENGINE
  ENGINE --> ACTION
  ENGINE --> TASK
  ACTION --> LOGGER
  ACTION --> OUTPUT
  OUTPUT --> TASK
  OUTPUT --> NEXT
  TASK --> UI
  TEMPLATE --> AUDIT
  TASK --> AUDIT
```

| Bề mặt | Mục đích | Ví dụ |
| --- | --- | --- |
| **Backend logs** | Điều tra lỗi vận hành của backend và custom action | Action bắt đầu, mã lỗi đã chuẩn hóa, thời gian xử lý |
| **Scaffolder task events/logs** | Hiển thị tiến trình và kết quả từng bước cho người dùng có quyền | Step đang chạy, log message, step output |
| **Audit events** | Ghi nhận hoạt động truy cập và thao tác để kiểm toán | Tạo task, đọc task, stream logs, retry, cancel, dry run |

Không nên coi ba bề mặt này là một nơi lưu log duy nhất. Backend logger giúp đội vận hành chẩn đoán; task events do task engine ghi nhận để theo dõi workflow; audit events giúp truy vết ai đã thao tác với Scaffolder. Mỗi bề mặt cần thời hạn lưu trữ, quyền đọc và nội dung phù hợp.

## 2. Thiết kế input và output schema trước khi viết handler

Custom action được tạo bằng `createTemplateAction` từ `@backstage/plugin-scaffolder-node`. Schema định nghĩa dữ liệu mà action nhận và dữ liệu mà action có thể công bố.

Ví dụ action cấp một namespace:

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

export const createNamespaceAction = () =>
  createTemplateAction({
    id: 'acme:namespace:create',
    description: 'Creates a namespace for a service.',
    schema: {
      input: {
        name: z =>
          z.string().min(3).max(40).regex(/^[a-z][a-z0-9-]*$/),
        ownerRef: z =>
          z.string({ description: 'Catalog owner entity reference' }),
        environment: z =>
          z.enum(['development', 'staging', 'production']),
      },
      output: {
        namespace: z => z.string(),
        resourceUrl: z => z.string().url(),
        requestId: z => z.string(),
      },
    },
    async handler(ctx) {
      // Implementation is added below.
    },
  });
```

Trong thiết kế này:

- `input` chỉ chứa những trường action thực sự cần để thực hiện công việc.
- `output` chỉ chứa kết quả mà template hoặc người dùng cần sử dụng tiếp.
- Không khai báo output chứa token, password, private key, HTTP authorization header hoặc toàn bộ response của API.
- `name` được giới hạn bằng độ dài và regex để tránh tên không hợp lệ.
- `environment` dùng enum để giới hạn giá trị vào các môi trường được phép.

### Giữ output nhỏ và ổn định

Một action có thể gọi hệ thống ngoài và nhận về object rất lớn. Không nên đưa toàn bộ object đó vào `ctx.output`. Hãy chọn một số trường có ý nghĩa như ID tài nguyên, URL không chứa credential và mã yêu cầu để tra cứu.

| Dữ liệu nhận từ hệ thống ngoài | Có nên trả qua `ctx.output`? | Lý do |
| --- | --- | --- |
| `namespace` hoặc `resourceId` | Có | Bước sau cần tham chiếu tài nguyên |
| URL giao diện không chứa token | Có, nếu người dùng cần | Cho phép mở kết quả |
| Request/correlation ID | Có thể | Hỗ trợ điều tra lỗi |
| Access token hoặc refresh token | Không | Bí mật xác thực |
| HTTP header `Authorization` | Không | Có thể cho phép truy cập hệ thống |
| Raw API response | Thường không | Có thể chứa metadata nội bộ hoặc dữ liệu cá nhân |
| Stack trace của lỗi | Không | Có thể tiết lộ cấu trúc nội bộ |

Schema output vừa giúp action có hợp đồng rõ ràng, vừa giúp người viết template biết trường nào có thể tham chiếu qua `steps.<stepId>.output`.

## 3. Ghi log an toàn bằng ctx.logger

Trong handler, `ctx.logger` cung cấp LoggerService để ghi thông tin vận hành. Hãy ghi sự kiện có ý nghĩa, dùng severity phù hợp và thêm các trường có thể giúp tìm kiếm mà không đưa dữ liệu bí mật vào log.

### Nên ghi những gì?

- Tên action và bước nghiệp vụ đang thực hiện.
- Tên template hoặc môi trường nếu thông tin đó không nhạy cảm.
- Resource ID đã được tạo, nếu ID không phải credential.
- Mã lỗi đã chuẩn hóa và trạng thái retryable.
- Thời gian xử lý, số lượng tài nguyên và correlation/request ID.
- Kết quả thành công/thất bại ở mức tổng quan.

### Không ghi những gì?

- Toàn bộ `ctx.input` hoặc object cấu hình đầy đủ.
- Token, password, API key, cookie, private key hoặc secret.
- HTTP request/response headers.
- Payload người dùng có thể chứa thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm.
- URL có query parameter chứa credential.
- Raw exception nếu message hoặc response body có thể chứa dữ liệu nhạy cảm.

Ví dụ:

```ts
async handler(ctx) {
  const { name, ownerRef, environment } = ctx.input;

  ctx.logger.info('Starting namespace provisioning', {
    name,
    environment,
  });

  try {
    const result = await namespaceClient.create({
      name,
      ownerRef,
      environment,
    });

    ctx.output('namespace', result.name);
    ctx.output('resourceUrl', result.consoleUrl);
    ctx.output('requestId', result.requestId);

    ctx.logger.info('Namespace provisioning completed', {
      namespace: result.name,
      requestId: result.requestId,
    });
  } catch (error) {
    const failureCode = classifyProvisioningError(error);

    ctx.logger.error('Namespace provisioning failed', {
      name,
      environment,
      failureCode,
    });

    throw new Error(
      'Namespace provisioning failed (' + failureCode + ').',
    );
  }
}
```

`classifyProvisioningError` là hàm nội bộ của ví dụ, chuyển lỗi thư viện/API thành mã lỗi an toàn như `INVALID_REQUEST`, `ACCESS_DENIED`, `RATE_LIMITED` hoặc `UPSTREAM_UNAVAILABLE`. Không log trực tiếp `error.message`, response body hoặc request config nếu chưa biết chúng có thể chứa gì.

### Chọn mức log

| Mức | Dùng khi | Ví dụ |
| --- | --- | --- |
| `debug` | Chi tiết hỗ trợ phát triển, không chứa payload nhạy cảm | Nhánh xử lý, số lượng bản ghi |
| `info` | Sự kiện bình thường có ý nghĩa vận hành | Bắt đầu/kết thúc cấp namespace |
| `warn` | Tình huống cần chú ý nhưng action vẫn có thể tiếp tục | Retry do rate limit |
| `error` | Action thất bại và cần điều tra | Hệ thống đích từ chối yêu cầu |

Logger của backend có thể gắn metadata plugin để truy vấn log theo nguồn phát. Cấu hình `backend.logger.level` kiểm soát mức log; biến môi trường `LOG_LEVEL` có thể ghi đè mức cấu hình tùy phiên bản. Không bật `debug` rộng trong production nếu log có nguy cơ ghi quá nhiều dữ liệu.

Trong custom action context hiện hành, `ctx.logger` là LoggerService. Trường `logStream` cũ đã bị loại bỏ; không giả định gọi `ctx.logger.info` sẽ tự tạo một task event log hiển thị trong Task page. Task event stream và backend logs là hai bề mặt riêng. Nếu cần một luồng log riêng cho trải nghiệm người dùng, hãy thiết kế và kiểm soát luồng đó rõ ràng, đồng thời tránh đưa secret vào nội dung.

## 4. Bảo vệ secret trong biểu mẫu và template

Không phải mọi chuỗi người dùng nhập đều là dữ liệu thông thường. Scaffolder có field `Secret` để bảo vệ giá trị bí mật.

### Dùng ui:field: Secret

Khi khai báo một parameter có `ui:field: Secret`, giá trị đó được tham chiếu qua `secrets.*`, không phải `parameters.*`.

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: deploy-service
  title: Deploy service
spec:
  owner: group:default/platform-engineering
  type: service
  parameters:
    - title: Thông tin triển khai
      required:
        - serviceName
      properties:
        serviceName:
          title: Service name
          type: string
        deployToken:
          title: Deployment token
          type: string
          ui:field: Secret
  steps:
    - id: deploy
      name: Deploy service
      action: acme:deployment:create
      input:
        serviceName: ${{ parameters.serviceName }}
        token: ${{ secrets.deployToken }}
```

Giá trị Secret không được truy cập qua `parameters.deployToken`. Scaffolder bảo vệ secret khỏi các endpoint REST và tự động mask secret trong logs. Secret cũng không được hiển thị như một giá trị thông thường trong review step. Masking là lớp bảo vệ bổ sung; không log secret, một phần secret hoặc dữ liệu được biến đổi từ secret.

Không dùng `ui:widget: password` để thay thế. Cấu hình đó không cung cấp cùng cơ chế bảo vệ; hãy dùng field extension `Secret`.

### Dùng secrets được cấu hình ở backend

Với credential dùng chung của môi trường, cấu hình `scaffolder.defaultEnvironment.secrets` và lấy qua `environment.secrets.*` trong Template:

```yaml
scaffolder:
  defaultEnvironment:
    secrets:
      DEPLOYMENT_API_TOKEN: ${DEPLOYMENT_API_TOKEN}
      REGISTRY_PASSWORD: ${REGISTRY_PASSWORD}
```

Trong Template:

```yaml
steps:
  - id: deploy
    name: Deploy service
    action: acme:deployment:create
    input:
      token: ${{ environment.secrets.DEPLOYMENT_API_TOKEN }}
```

Các secret trong `defaultEnvironment` được resolve từ biến môi trường, chỉ có ở backend action execution và tự động mask trong logs. Chúng không xuất hiện trong frontend form. Dùng secret manager hoặc secret injection của môi trường triển khai để cấp giá trị; không ghi credential thật vào `app-config.yaml` hoặc Git.

### Không nhầm Secret với giá trị mặc định

`defaultEnvironment.parameters` dành cho giá trị cấu hình mặc định không bí mật, ví dụ region hoặc tên registry. `defaultEnvironment.secrets` dành cho credential. Không đặt token trong `parameters` chỉ vì action cần truy cập giá trị đó.

## 5. Giới hạn người được đọc parameter và step nhạy cảm

Masking secret giúp tránh lộ giá trị trong các bề mặt được hỗ trợ. Trong một số workflow, cần kiểm soát cả việc ai được xem một parameter hoặc step.

Template hỗ trợ gắn tag qua `backstage:permissions`:

```yaml
parameters:
  - title: Thông tin service
    properties:
      serviceName:
        type: string
      internalDescription:
        type: string
    backstage:permissions:
      tags:
        - secret
steps:
  - id: provision
    name: Provision resource
    action: acme:namespace:create
    input:
      name: ${{ parameters.serviceName }}
    backstage:permissions:
      tags:
        - secret
```

Tag `secret` chỉ đánh dấu dữ liệu/step để policy có thể phân biệt. Bản thân tag không tự tạo quyền truy cập. Permission policy cần xử lý các permission `templateParameterReadPermission` và `templateStepReadPermission`, rồi dùng condition tương ứng để ẩn những phần được gắn tag khỏi người dùng không đủ quyền.

Điều này hữu ích khi template có tham số nội bộ, thông tin vận hành hoặc step chỉ dành cho nhóm Platform. Hãy kiểm tra API permission và package export của phiên bản Backstage đang dùng; các permission liên quan có thể được đánh dấu alpha.

## 6. Kiểm soát ai được đọc task và task logs

Task history có thể chứa tên repository, resource ID, output và log từ các action. Vì vậy, quyền đọc task và quyền hủy task cần được thiết kế riêng.

Scaffolder cung cấp các permission như:

| Permission | Mục đích |
| --- | --- |
| `taskCreatePermission` | Cho phép tạo task |
| `taskReadPermission` | Cho phép đọc task và task events/logs |
| `taskCancelPermission` | Cho phép hủy task |
| `actionExecutePermission` | Kiểm soát action nào có thể được thực thi |
| `templateParameterReadPermission` | Kiểm soát khả năng đọc parameter |
| `templateStepReadPermission` | Kiểm soát khả năng đọc step |
| `templateDryRunPermission` | Kiểm soát quyền gửi inline dry-run template |

Ví dụ policy khái niệm: developer được đọc task do mình tạo, còn Platform Admin được đọc tất cả task. Permission `taskReadPermission` có thể trả conditional decision sử dụng rule `isTaskOwner`; `taskCancelPermission` được đánh giá riêng. Điều này giúp người có quyền xem không nhất thiết có quyền hủy.

Task log/event APIs bao gồm stream và snapshot của task events. Nếu cho phép đọc task bất kỳ, người dùng có thể tiếp cận dữ liệu output/log của các workflow khác. Không cấp `taskReadPermission` rộng chỉ để giao diện task list hoạt động thuận tiện.

### Giới hạn action và input

`actionExecutePermission` có thể được dùng để giới hạn action ID. Policy có thể từ chối một action cụ thể hoặc giới hạn input theo property. Ví dụ, một người không được gọi action xóa repository hoặc không được truyền một giá trị nhạy cảm vào action debug.

Quyền gọi action của Scaffolder bổ sung cho authorization của hệ thống đích. Action có thể được phép chạy trong Backstage nhưng API GitHub, Kubernetes hoặc cloud vẫn phải xác thực credential và quyền tương ứng.

## 7. Phân biệt task logs với audit events

Scaffolder backend phát audit events cho các hoạt động chính. Một số nhóm sự kiện:

| Event | Ghi nhận |
| --- | --- |
| `template-parameter-schema` | Lấy parameter schema của template |
| `action-fetch` | Lấy danh sách action đã cài |
| `task` + `create` | Tạo task |
| `task` + `list` / `get` | Đọc danh sách hoặc chi tiết task |
| `task` + `cancel` | Hủy task |
| `task` + `retry` | Retry task lỗi |
| `task` + `stream` / `events` | Truy cập task log stream hoặc snapshot |
| `task` + `dry-run` | Tạo dry-run task |
| `task` + `execute` | Bắt đầu/kết thúc thực thi task thật |

Audit events là dấu vết của hoạt động, không phải nơi lưu raw input/output để debug. Với dry run, audit metadata có `isDryLog: true`; event `execute` không phát sinh cho dry run.

Audit event cho biết request được gửi ở chế độ dry-run; nó không tự ngăn custom action gọi hệ thống ngoài. Action cần khai báo `supportsDryRun: true` và kiểm tra `ctx.isDryRun` trước khi tạo tài nguyên hoặc thực hiện side effect.

Kết hợp audit events với task logs để trả lời hai câu hỏi khác nhau:

- **Ai đã làm gì?** Dùng audit trail và identity.
- **Action đã xử lý ra sao?** Dùng task events cùng backend logs đã được làm sạch.

Đặt retention và quyền truy cập theo chính sách tổ chức. Không ghi lại credential vào audit metadata để tăng khả năng truy vết.

## 8. Trả kết quả bằng ctx.output

`ctx.output` đặt giá trị đầu ra cho action. Những giá trị này được kiểm tra theo `schema.output`, có thể được các step sau tham chiếu và được dùng trong phần output của Template.

Ví dụ:

```ts
schema: {
  input: {
    serviceName: z => z.string(),
  },
  output: {
    deploymentId: z => z.string(),
    dashboardUrl: z => z.string().url(),
  },
},
async handler(ctx) {
  const deployment = await deployService(ctx.input.serviceName);

  ctx.output('deploymentId', deployment.id);
  ctx.output('dashboardUrl', deployment.dashboardUrl);
}
```

Trong Template, step sau có thể dùng:

```yaml
steps:
  - id: deploy
    action: acme:deployment:create
    input:
      serviceName: ${{ parameters.serviceName }}
  - id: notify
    action: acme:notification:send
    input:
      deploymentId: ${{ steps.deploy.output.deploymentId }}
```

Phần `spec.output` có thể hiển thị liên kết hoặc nội dung cho người dùng:

```yaml
output:
  links:
    - title: Open deployment dashboard
      url: ${{ steps.deploy.output.dashboardUrl }}
```

Chỉ công bố URL đã được chuẩn hóa và không chứa token trong query string. Không đưa token, mật khẩu hoặc dữ liệu nội bộ vào `ctx.output`, vì output có thể được lưu trong task result và hiển thị cho người có quyền đọc task.

### Output nên là metadata, không phải bản sao response

| Kết quả | Cách trả về |
| --- | --- |
| ID của resource | `ctx.output('resourceId', id)` |
| URL giao diện | `ctx.output('resourceUrl', safeUrl)` |
| Trạng thái đã chuẩn hóa | `ctx.output('status', 'created')` |
| Raw API response | Không trả nguyên object; chỉ chọn trường cần thiết |
| Credential hoặc header | Không bao giờ trả về |
| Dữ liệu người dùng không cần cho bước sau | Không đưa vào output |

## 9. Xử lý lỗi mà không tiết lộ dữ liệu nhạy cảm

Thông báo lỗi cần đủ rõ để người dùng biết hành động thất bại và bước tiếp theo, nhưng không được chứa token, payload nội bộ hoặc stack trace.

Phân loại lỗi trước khi trả về:

| Nhóm lỗi | Nội dung phù hợp cho người dùng | Thông tin vận hành có thể ghi |
| --- | --- | --- |
| Input không hợp lệ | Tên hoặc cấu hình chưa đúng | Mã validation và field liên quan |
| Không đủ quyền | Tài khoản không có quyền thực hiện thao tác | Permission code, hệ thống đích, request ID |
| Resource đã tồn tại | Tài nguyên trùng hoặc không thể tạo | Resource ID nếu được phép ghi |
| Rate limit | Hệ thống tạm thời giới hạn yêu cầu | HTTP status, retry-after |
| Upstream unavailable | Hệ thống đích chưa phản hồi | Provider code, thời gian, correlation ID |
| Unexpected error | Không thể hoàn tất thao tác; liên hệ Platform với task ID | Error class và safe failure code |

Không đưa các thông tin sau vào message trả về cho người dùng:

- Stack trace.
- Raw response body từ provider.
- Request headers hoặc authorization context.
- SQL query chứa dữ liệu người dùng.
- Đường dẫn file nội bộ hoặc secret mount path.
- Token, password hoặc URL có credential.

Nếu cần hỗ trợ điều tra, trả một mã yêu cầu an toàn để đội vận hành tìm log tương ứng. Tránh trả nguyên `error.message` khi lỗi có thể đến từ thư viện bên ngoài và chứa dữ liệu nhạy cảm.

## 10. Task recovery, retry và tính idempotent

Scaffolder có thể phục hồi task sau khi worker restart hoặc crash nếu task recovery được bật. Khi task chạy lại, một action có thể được thực thi lại trong một số tình huống. Vì vậy, action tạo tài nguyên ngoài cần thiết kế idempotent.

Ví dụ, action tạo namespace có thể:

1. Dùng một idempotency key ổn định theo task và operation.
2. Kiểm tra tài nguyên đã tồn tại trước khi tạo.
3. Dùng API hỗ trợ request idempotency nếu có.
4. Chỉ công bố output sau khi đã xác định kết quả.
5. Không log idempotency key nếu nó có thể được dùng như credential.

`ctx.checkpoint` có thể lưu kết quả của một thao tác đã thành công để khi task recovery, callback không chạy lại và kết quả đã lưu được trả về. Checkpoint key phải duy nhất trong phạm vi task; nếu thay đổi cấu trúc giá trị trả về, hãy đổi key/version để tránh đọc lại cache cũ không tương thích.

Task recovery giữ secret tới khi task kết thúc ở trạng thái terminal khi tính năng này được bật. Hãy xác định thời hạn lưu trữ task và workspace, quyền đọc task, và quy trình xóa dữ liệu theo chính sách tổ chức.

## 11. Ví dụ hoàn chỉnh: action tạo deployment có log và output an toàn

Ví dụ sau tập trung vào cách quản lý log, secret và output. `deploymentClient` và `classifyError` là dependency/hàm nội bộ của module, không phải API Backstage có sẵn.

```ts
import { createTemplateAction } from '@backstage/plugin-scaffolder-node';
import { type z } from 'zod/v3';

type Dependencies = {
  deploymentClient: {
    create(input: {
      serviceName: string;
      environment: string;
      token: string;
    }): Promise<{
      id: string;
      dashboardUrl: string;
      requestId: string;
    }>;
  };
};

export const createDeploymentAction = ({
  deploymentClient,
}: Dependencies) =>
  createTemplateAction({
    id: 'acme:deployment:create',
    description: 'Creates a deployment for a service.',
    schema: {
      input: {
        serviceName: z => z.string().min(3).max(40),
        environment: z =>
          z.enum(['development', 'staging', 'production']),
        token: z => z.string().min(1),
      },
      output: {
        deploymentId: z => z.string(),
        dashboardUrl: z => z.string().url(),
        requestId: z => z.string(),
      },
    },
    supportsDryRun: true,
    async handler(ctx) {
      const { serviceName, environment, token } = ctx.input;

      if (ctx.isDryRun) {
        ctx.logger.info('Dry run: deployment request validated', {
          serviceName,
          environment,
        });
        return;
      }

      ctx.logger.info('Starting deployment', {
        serviceName,
        environment,
      });

      try {
        const result = await deploymentClient.create({
          serviceName,
          environment,
          token,
        });

        ctx.output('deploymentId', result.id);
        ctx.output('dashboardUrl', result.dashboardUrl);
        ctx.output('requestId', result.requestId);

        ctx.logger.info('Deployment created', {
          serviceName,
          environment,
          deploymentId: result.id,
          requestId: result.requestId,
        });
      } catch (error) {
        const failureCode = classifyError(error);

        ctx.logger.error('Deployment failed', {
          serviceName,
          environment,
          failureCode,
        });

        throw new Error(
          'Deployment failed (' + failureCode + '). Contact the Platform team with the task details.',
        );
      }
    },
  });
```

Template có thể chuyển token qua secret context:

```yaml
parameters:
  - title: Deployment
    required:
      - serviceName
      - environment
      - deploymentToken
      - deploymentToken
    properties:
      serviceName:
        type: string
      environment:
        type: string
        enum:
          - development
          - staging
          - production
      deploymentToken:
        title: Deployment token
        type: string
        ui:field: Secret
steps:
  - id: deploy
    name: Create deployment
    action: acme:deployment:create
    input:
      serviceName: ${{ parameters.serviceName }}
      environment: ${{ parameters.environment }}
      token: ${{ secrets.deploymentToken }}
output:
  links:
    - title: Deployment dashboard
      url: ${{ steps.deploy.output.dashboardUrl }}
```

Ví dụ này ghi log tên service, môi trường, deployment ID và request ID. Token chỉ được chuyển vào handler để gọi hệ thống đích; không được ghi log hoặc trả về output. Trong triển khai thực tế, dashboard URL cần được kiểm tra host/protocol và loại bỏ query string chứa credential nếu provider trả URL có thông tin nhạy cảm.

## 12. Kiểm thử log, secret và output

Không chỉ kiểm tra action chạy thành công. Hãy xác nhận thông tin nhạy cảm không xuất hiện trong bất kỳ bề mặt nào mà người dùng hoặc operator có thể đọc.

### Checklist kiểm thử

- [ ] Input schema từ chối tên hoặc environment không hợp lệ.
- [ ] Secret field hiển thị dạng bảo vệ trong biểu mẫu.
- [ ] Template truy cập secret qua `secrets.*`, không qua `parameters.*`.
- [ ] Backend action nhận được secret và gọi được hệ thống đích.
- [ ] Secret không xuất hiện trong review step, task logs, backend logs, audit metadata hoặc output.
- [ ] Action không log toàn bộ `ctx.input`.
- [ ] Log success có resource ID/request ID nhưng không có credential.
- [ ] Log failure chỉ chứa failure code đã chuẩn hóa.
- [ ] Output schema chỉ có các trường cần cho step sau hoặc người dùng.
- [ ] Task output không chứa raw API response hoặc URL có credential.
- [ ] User không có `taskReadPermission` không thể đọc task logs.
- [ ] User không có quyền đọc secret-tagged parameter/step không xem được chúng.
- [ ] User không được phép thực thi action nhạy cảm bị policy từ chối.
- [ ] Custom action khai báo `supportsDryRun: true` và kiểm tra `ctx.isDryRun` trước side effect; audit metadata đánh dấu dry-run.
- [ ] Retry/recovery không tạo trùng tài nguyên ngoài.

### Ma trận test case

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| LOG-01 | Action chạy thành công | Có log bắt đầu/kết thúc và resource ID |
| LOG-02 | Token là secret parameter | Token được mask và không hiện trong REST review |
| LOG-03 | Handler nhận lỗi chứa token trong message | Log chỉ ghi failure code an toàn |
| LOG-04 | Action gọi `ctx.output` với resource URL | URL được hiển thị và dùng được ở step sau |
| LOG-05 | Action cố đưa token vào output | Schema/thiết kế kiểm thử phát hiện và loại bỏ |
| LOG-06 | Người khác đọc task của user | Policy giới hạn theo task owner |
| LOG-07 | Người khác đọc step gắn tag `secret` | Policy không cho xem step |
| LOG-08 | User gọi action bị hạn chế | `actionExecutePermission` từ chối |
| LOG-09 | Task bị retry sau lỗi tạm thời | Không tạo resource trùng |
| LOG-10 | Task chạy dry run | Không có side effect và audit event mang cờ dry-run |
| LOG-11 | Logger ở mức `info` | Debug details không xuất hiện trong production logs |
| LOG-12 | Dashboard URL chứa query credential | Output URL được làm sạch hoặc không công bố |

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách sửa |
| --- | --- | --- |
| Log toàn bộ `ctx.input` | Có thể lộ secret và dữ liệu người dùng | Chọn trường an toàn và log theo cấu trúc |
| Dùng password widget cũ | Giá trị không được bảo vệ như Secret field | Dùng `ui:field: Secret` |
| Truy cập secret qua `parameters.*` | Không đúng context, có thể lộ giá trị | Dùng `secrets.*` hoặc `environment.secrets.*` |
| Đưa token vào `ctx.output` | Token có thể xuất hiện trong task result | Chỉ trả ID, URL sạch và trạng thái |
| Trả raw exception | Tiết lộ provider, endpoint hoặc response nội bộ | Chuẩn hóa mã lỗi và thông báo |
| Gắn tag `secret` nhưng không có policy | Tag không tự ẩn parameter/step | Xử lý permission read trong policy |
| Cấp quyền đọc mọi task cho tất cả | Người dùng có thể xem log/output của workflow khác | Giới hạn `taskReadPermission` theo owner/role |
| Dùng một quyền cho đọc và hủy task | Quyền vượt quá nhu cầu | Tách `taskReadPermission` và `taskCancelPermission` |
| Chỉ kiểm tra quyền ở frontend | API vẫn có thể bị gọi trực tiếp | Enforce permission ở backend |
| Action không idempotent | Retry có thể tạo tài nguyên trùng | Dùng idempotency key hoặc checkpoint |
| Ghi raw payload vào audit event | Tạo thêm bản sao dữ liệu nhạy cảm | Audit metadata chỉ chứa thông tin tối thiểu |

## 14. Bài thực hành

**Bối cảnh:** nhóm Platform có custom action `acme:deployment:create` để triển khai service lên Kubernetes. Action nhận service name, environment và token; sau khi deploy cần trả về deployment ID cùng dashboard URL.

**Yêu cầu:**

1. Khai báo `schema.input` và `schema.output` bằng Zod.
2. Dùng `ui:field: Secret` cho token và tham chiếu bằng `secrets.deploymentToken`.
3. Ghi log bắt đầu/kết thúc và lỗi bằng `ctx.logger`, chỉ sử dụng trường không nhạy cảm.
4. Không log toàn bộ input, HTTP headers, raw response hoặc stack trace.
5. Trả deployment ID, dashboard URL đã làm sạch và request ID bằng `ctx.output`.
6. Thêm `spec.output.links` để người dùng mở dashboard.
7. Đánh dấu một parameter/step nhạy cảm bằng `backstage:permissions.tags` và cấu hình policy tương ứng.
8. Giới hạn `taskReadPermission` để developer chỉ đọc task do mình tạo; Platform Admin có thể đọc tất cả.
9. Kiểm soát `actionExecutePermission` cho production deployment.
10. Kiểm thử retry/recovery để bảo đảm không tạo deployment trùng.
11. Bật dry-run support cho action và xác nhận nhánh `ctx.isDryRun` không gọi API tạo deployment.

**Tiêu chí hoàn thành:** secret chỉ đến backend action; logs và task output không chứa credential; output có schema và chỉ gồm dữ liệu cần thiết; policy giới hạn task/step/action; lỗi được chuẩn hóa; retry không tạo side effect trùng.

## 15. Câu hỏi tự kiểm tra

1. Backend logs, task events và audit events khác nhau ở mục đích nào?
2. Vì sao không nên log toàn bộ `ctx.input`?
3. `ui:field: Secret` thay đổi cách tham chiếu parameter như thế nào?
4. Secret trong `defaultEnvironment` được truy cập bằng context nào?
5. Tag `secret` trong `backstage:permissions` có tự ẩn parameter hoặc step không?
6. `taskReadPermission` bảo vệ dữ liệu nào?
7. Vì sao quyền đọc task và quyền hủy task phải được tách riêng?
8. `ctx.output` nên trả dữ liệu nào và cần tránh dữ liệu nào?
9. Audit event `dry-run` khác event `execute` như thế nào?
10. Vì sao custom action cần idempotent khi bật task recovery?

**Gợi ý:** backend logger hỗ trợ vận hành; task events hiển thị tiến trình; audit events truy vết thao tác; Secret field dùng `secrets.*`; `defaultEnvironment` dùng `environment.secrets.*`; tag cần permission policy; taskRead cho phép đọc task/log; taskCancel là quyền riêng; output chỉ chứa metadata kết quả; dry-run được đánh dấu riêng; recovery có thể chạy lại action.

## Tài liệu tham khảo

- [Backstage – Writing Custom Actions](https://backstage.io/docs/features/software-templates/writing-custom-actions/) — `createTemplateAction`, input/output schema, context, logger và checkpoint.
- [Backstage – Scaffolder Node Changelog](https://github.com/backstage/backstage/blob/master/plugins/scaffolder-node/CHANGELOG.md) — thay đổi context action và việc loại bỏ `logStream` cũ.
- [Backstage – Writing Templates: Using Secrets](https://backstage.io/docs/features/software-templates/writing-templates/) — `ui:field: Secret`, `secrets.*` và secret masking.
- [Backstage – Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/) — `defaultEnvironment`, secrets và task recovery.
- [Backstage – Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/) — task logs, secret tags, action execution và permission policy.
- [Backstage – Scaffolder Audit Events](https://backstage.io/docs/features/software-templates/audit-events/) — event schema và thao tác task được audit.
- [Backstage – Logger Service](https://backstage.io/docs/backend-system/core-services/logger/) — plugin logger và cách ghi log backend.
- [Backstage – Writing Tests for Actions](https://backstage.io/docs/features/software-templates/writing-tests-for-actions/) — kiểm thử custom action.
- [Backstage – Dry Run Testing](https://backstage.io/docs/features/software-templates/dry-run-testing/) — kiểm thử action ở chế độ dry run.

Ví dụ trong bài là khung thiết kế. Permission exports, API alpha, task recovery và cơ chế log có thể thay đổi theo phiên bản Backstage; hãy đối chiếu tài liệu đúng release và kiểm thử trên môi trường tương ứng trước khi triển khai.
