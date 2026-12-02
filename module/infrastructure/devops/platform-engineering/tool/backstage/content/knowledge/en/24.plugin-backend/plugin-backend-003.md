# Tạo HTTP router và kiểm tra schema đầu vào

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Plugin backend  
> **Mục tiêu:** Xây dựng HTTP API cho backend plugin Backstage bằng Express và coreServices.httpRouter; thiết kế route rõ ràng; xác thực body, path parameter và query bằng schema; xử lý lỗi theo quy ước Backstage; bảo vệ endpoint bằng authentication/permission và kiểm thử hợp đồng request/response.

## 1. HTTP router nằm ở đâu trong backend plugin?

Backstage backend plugin cung cấp chức năng qua các endpoint HTTP. Plugin không tự mở một HTTP server riêng; nó đăng ký router với service coreServices.httpRouter. Backend framework quản lý prefix, authentication policy và vòng đời request.

Ví dụ plugin có ID devops đăng ký route GET /health và POST /deployments. Các URL đầy đủ là:

| Method | Path đầy đủ | Mục đích |
| --- | --- | --- |
| GET | /api/devops/health | Kiểm tra plugin đã sẵn sàng |
| GET | /api/devops/deployments | Liệt kê deployment |
| POST | /api/devops/deployments | Tạo deployment |
| GET | /api/devops/deployments/:deploymentId | Đọc một deployment |

Prefix /api/devops được tạo từ plugin ID. Router chỉ khai báo phần path tương đối như /deployments; không tự thêm /api hoặc plugin ID vào từng route.

HTTP router service cũng quản lý authentication policy cho các route. Mặc định request phải có credential hợp lệ; policy mặc định chấp nhận user và service credentials, trừ limited access token. Chỉ mở route không cần đăng nhập khi endpoint thực sự công khai.

## 2. Luồng xử lý một request

Một request đi qua nhiều lớp trước khi trả response:

~~~mermaid
flowchart TD
  Client["Frontend / API client"]
  Framework["Backstage HTTP router<br/>plugin prefix + auth policy"]
  Router["Express router"]
  Parse["Parse path, query, JSON body"]
  Validate["Schema validation"]
  Authz["Business authorization"]
  Service["Plugin service / database"]
  Response["HTTP response"]
  Error["Error handler"]

  Client --> Framework --> Router --> Parse --> Validate --> Authz --> Service --> Response
  Parse -. invalid .-> Error
  Validate -. invalid .-> Error
  Authz -. denied .-> Error
  Service -. failed .-> Error
~~~

Mỗi lớp có một nhiệm vụ:

- **HTTP router service:** gắn route vào backend và áp dụng authentication policy.
- **Express router:** phân luồng theo method/path, chạy middleware và handler.
- **Schema validation:** kiểm tra cấu trúc, kiểu dữ liệu, giới hạn và định dạng đầu vào.
- **Authorization:** xác định caller có quyền thực hiện hành động trên resource hay không.
- **Service layer:** thực hiện nghiệp vụ, truy vấn database hoặc gọi hệ thống ngoài.
- **Error handling:** chuyển lỗi thành HTTP response có ý nghĩa.

Không coi TypeScript type là validation runtime. TypeScript chỉ kiểm tra code lúc build; dữ liệu HTTP đến từ mạng nên phải được xem là unknown cho tới khi schema xác nhận.

## 3. Thiết kế route và HTTP contract

Dùng route mô tả tài nguyên và HTTP method thể hiện hành động. Một API quản lý deployment có thể theo quy ước:

| Method | Route | Thành công thường gặp | Ý nghĩa |
| --- | --- | --- | --- |
| GET | /deployments | 200 | Đọc danh sách |
| POST | /deployments | 201 | Tạo mới |
| GET | /deployments/:deploymentId | 200 | Đọc chi tiết |
| PATCH | /deployments/:deploymentId | 200 | Cập nhật một phần |
| DELETE | /deployments/:deploymentId | 204 | Xóa tài nguyên |

Một contract tốt cần quy định:

- Path parameter dùng để định danh tài nguyên.
- Query parameter dùng để lọc, phân trang hoặc điều chỉnh cách đọc.
- Request body chứa dữ liệu cần tạo/cập nhật.
- Response body có cấu trúc ổn định.
- Status code phân biệt thành công, lỗi đầu vào, quyền truy cập và trạng thái tài nguyên.
- Field bắt buộc, tùy chọn, giới hạn độ dài và enum được mô tả rõ.

Tránh đưa dữ liệu lớn vào query string, dùng POST chỉ để đọc dữ liệu đơn giản hoặc thiết kế route có tên hành động không nhất quán. Với API công khai cho nhiều consumer, nên có OpenAPI contract để client có thể sinh kiểu và kiểm tra tương thích.

## 4. Đăng ký HTTP router bằng backend system mới

Một backend plugin được tạo bằng createBackendPlugin. Khai báo dependency tới coreServices.httpRouter, sau đó gắn router trong registerInit.

~~~typescript
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

import { createRouter } from './service/router';
import { createDeploymentService } from './service/deploymentService';

export const devopsPlugin = createBackendPlugin({
  pluginId: 'devops',

  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },

      async init({ httpRouter, logger }) {
        const deploymentService = createDeploymentService({ logger });

        httpRouter.addAuthPolicy({
          path: '/health',
          allow: 'unauthenticated',
        });

        httpRouter.use(
          createRouter({
            deploymentService,
            logger,
          }),
        );

        logger.info('DevOps HTTP routes registered');
      },
    });
  },
});
~~~

Export plugin từ package entrypoint:

~~~typescript
export { devopsPlugin as default } from './plugin';
~~~

Thêm package vào backend app:

~~~typescript
const backend = createBackend();

backend.add(import('@internal/plugin-devops-backend'));

backend.start();
~~~

pluginId phải ổn định và duy nhất trong backend. Package có thể mang tên plugin-devops-backend, còn ID là devops; framework dùng ID để tạo URL prefix /api/devops.

## 5. Tách router khỏi plugin registration

Giữ route implementation trong file riêng giúp kiểm thử và tái sử dụng dễ hơn. Plugin chịu trách nhiệm inject dependency; router chịu trách nhiệm HTTP contract.

~~~typescript
import Router from 'express-promise-router';
import { InputError, NotFoundError } from '@backstage/errors';
import { z } from 'zod';

import type { LoggerService } from '@backstage/backend-plugin-api';

export type Deployment = {
  id: string;
  componentRef: string;
  environment: 'development' | 'staging' | 'production';
  version: string;
  replicas: number;
};

export type DeploymentService = {
  create(input: CreateDeploymentInput): Promise<Deployment>;
  getById(id: string): Promise<Deployment | undefined>;
  list(input: ListDeploymentsQuery): Promise<Deployment[]>;
};

export function createRouter(options: {
  deploymentService: DeploymentService;
  logger: LoggerService;
}) {
  const router = Router();

  // Route handlers are added below.

  return router;
}
~~~

express-promise-router chuyển promise rejection từ async handler vào Express error handling. Điều này giúp lỗi nghiệp vụ được xử lý ở một nơi thống nhất thay vì phải bọc từng handler trong nhiều khối try/catch.

Nếu dùng Router từ express thay cho express-promise-router, hãy kiểm tra cách phiên bản Express đang dùng xử lý rejected promise. Với Express 4, async handler thường cần try/catch và gọi next(error) hoặc một wrapper tương đương.

## 6. Định nghĩa schema cho request body

Dùng Zod để kiểm tra dữ liệu runtime. Schema cũng suy ra TypeScript type, giúp service nhận dữ liệu đã được kiểm tra.

Ví dụ body tạo deployment:

~~~typescript
import { z } from 'zod';

export const createDeploymentSchema = z
  .object({
    componentRef: z.string().trim().min(1).max(250),

    environment: z.enum([
      'development',
      'staging',
      'production',
    ]),

    version: z.string().trim().min(1).max(64),

    replicas: z.number().int().min(1).max(20).default(1),
  })
  .strict();

export type CreateDeploymentInput = z.output<
  typeof createDeploymentSchema
>;
~~~

Schema kiểm tra:

- componentRef phải là chuỗi không rỗng, đã trim và không quá 250 ký tự.
- environment chỉ nhận một trong ba giá trị được công bố.
- version có độ dài giới hạn.
- replicas là số nguyên từ 1 đến 20; nếu bỏ qua thì dùng giá trị mặc định là 1.
- .strict() từ chối field không được khai báo thay vì âm thầm chấp nhận payload thừa.

Không dùng .default() để che giấu field bắt buộc về mặt nghiệp vụ. Chỉ đặt default khi server có giá trị mặc định rõ ràng và được công bố trong contract.

## 7. Kiểm tra path parameter và query parameter

Path parameter và query parameter cũng là dữ liệu đầu vào. Đừng chỉ validate body rồi tin rằng req.params hoặc req.query luôn hợp lệ.

Schema cho ID và query danh sách:

~~~typescript
export const deploymentIdParamsSchema = z.object({
  deploymentId: z.string().uuid(),
});

export const listDeploymentsQuerySchema = z
  .object({
    environment: z
      .enum(['development', 'staging', 'production'])
      .optional(),

    limit: z.coerce.number().int().min(1).max(100).default(20),

    cursor: z.string().max(500).optional(),
  })
  .strict();

export type ListDeploymentsQuery = z.output<
  typeof listDeploymentsQuerySchema
>;
~~~

req.query.limit thường là chuỗi vì query string truyền qua URL. z.coerce.number() chuyển giá trị hợp lệ thành number trước khi kiểm tra giới hạn. Schema từ chối limit=abc, số âm, số thập phân hoặc giá trị vượt 100.

Ví dụ:

~~~text
GET /api/devops/deployments?environment=staging&limit=25
GET /api/devops/deployments/8d5e5d45-a7c0-4c30-b2e8-c51c4e25e3c1
~~~

Nếu API hỗ trợ nhiều cách biểu diễn query như repeated key hoặc comma-separated values, hãy quy định rõ và viết schema tương ứng. Không tự ép mọi dạng input thành chuỗi mà không xác định semantics.

## 8. Tạo helper parse và chuẩn hóa lỗi validation

Có thể tạo helper dùng chung để tránh lặp logic safeParse ở mỗi route:

~~~typescript
import { InputError } from '@backstage/errors';
import { z } from 'zod';

export function parseInput<TSchema extends z.ZodType>(
  schema: TSchema,
  value: unknown,
  source: string,
): z.output<TSchema> {
  const result = schema.safeParse(value);

  if (!result.success) {
    const details = result.error.issues
      .map(issue => {
        const field = issue.path.join('.') || '<root>';
        return field + ': ' + issue.message;
      })
      .join('; ');

    throw new InputError('Invalid ' + source + ': ' + details);
  }

  return result.data;
}
~~~

Helper này có ba nhiệm vụ:

1. Nhận dữ liệu chưa tin cậy với kiểu unknown.
2. Chỉ trả về result.data sau khi schema xác nhận thành công.
3. Ném InputError khi dữ liệu không hợp lệ, để error handling của backend chuyển lỗi theo quy ước API.

Dùng safeParse khi muốn tự quyết định cách phản hồi. Dùng parse khi muốn để Zod ném lỗi trực tiếp và có error middleware riêng chuyển lỗi Zod sang response phù hợp. Với Backstage API, nên chuẩn hóa thành InputError hoặc response lỗi có contract rõ ràng; không trả stack trace hoặc toàn bộ payload đầu vào cho client.

## 9. Kết hợp schema trong route handler

Dưới đây là các route của deployment API. Router chỉ truyền dữ liệu đã validate vào service layer:

~~~typescript
export function createRouter(options: {
  deploymentService: DeploymentService;
  logger: LoggerService;
}) {
  const router = Router();
  const { deploymentService, logger } = options;

  router.get('/health', (_request, response) => {
    response.status(200).json({ status: 'ok' });
  });

  router.get('/deployments', async (request, response) => {
    const query = parseInput(
      listDeploymentsQuerySchema,
      request.query,
      'query parameters',
    );

    const items = await deploymentService.list(query);

    response.status(200).json({ items });
  });

  router.post('/deployments', async (request, response) => {
    const input = parseInput(
      createDeploymentSchema,
      request.body,
      'request body',
    );

    const item = await deploymentService.create(input);

    logger.info('Deployment created', {
      deploymentId: item.id,
      componentRef: item.componentRef,
    });

    response.status(201).json({ item });
  });

  router.get('/deployments/:deploymentId', async (request, response) => {
    const { deploymentId } = parseInput(
      deploymentIdParamsSchema,
      request.params,
      'path parameters',
    );

    const item = await deploymentService.getById(deploymentId);

    if (!item) {
      throw new NotFoundError(
        'Deployment ' + deploymentId + ' was not found',
      );
    }

    response.status(200).json({ item });
  });

  return router;
}
~~~

Handler không truy cập trực tiếp database hoặc SCM. Nó xác thực HTTP input, gọi service layer và định dạng response. Service layer vẫn cần kiểm tra invariant nghiệp vụ, ví dụ component có tồn tại không, environment có cho phép deploy không hoặc caller có quyền trên component đó không.

Schema validation không thay thế business validation. Một componentRef đúng định dạng vẫn có thể tham chiếu tới entity không tồn tại.

## 10. Xử lý JSON body và Content-Type

Endpoint nhận JSON cần client gửi Content-Type: application/json và payload hợp lệ:

~~~http
POST /api/devops/deployments
Content-Type: application/json
Authorization: Bearer <backstage-token>

{
  "componentRef": "component:default/payments-api",
  "environment": "staging",
  "version": "2.4.1",
  "replicas": 2
}
~~~

Trong backend, kiểm tra request parser đã tạo req.body trước khi gọi schema. Nếu body không parse được, request cần bị từ chối ở tầng HTTP parsing. Không tự JSON.parse lại req.body khi framework đã parse JSON.

Các tình huống cần xử lý:

- Body rỗng trong khi endpoint yêu cầu object.
- JSON sai cú pháp.
- Content-Type không phù hợp.
- Payload có field lạ.
- Body vượt giới hạn kích thước.
- Client gửi null, array hoặc primitive trong khi schema yêu cầu object.

Không tăng giới hạn body chỉ để chấp nhận file upload lớn. Upload file nên dùng endpoint/transport phù hợp, giới hạn kích thước và kiểm tra nội dung riêng.

## 11. Phân biệt authentication và authorization

HTTP router service áp dụng authentication policy. Mặc định route yêu cầu credential hợp lệ, hỗ trợ user và service credential; limited access token không được chấp nhận theo policy mặc định.

Nếu endpoint /health thực sự công khai, khai báo rõ:

~~~typescript
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

Path trong auth policy phải khớp route tương đối của plugin, bao gồm placeholder nếu có. Không đặt policy unauthenticated cho endpoint tạo deployment, đọc dữ liệu nội bộ hoặc thay đổi resource.

Authentication trả lời “caller là ai và credential có hợp lệ không?”. Authorization trả lời “caller đó có được phép thực hiện hành động này không?”. Một user đã đăng nhập vẫn có thể không có quyền deploy vào production.

## 12. Lấy danh tính caller và kiểm tra permission

Nếu nghiệp vụ cần biết user hiện tại, inject coreServices.httpAuth và coreServices.userInfo. Chỉ gọi httpAuth.credentials khi code cần sử dụng credential; framework đã xác minh tính hợp lệ của incoming token trước khi handler chạy.

Ví dụ lấy user identity:

~~~typescript
const credentials = await httpAuth.credentials(request, {
  allow: ['user'],
});

const user = await userInfo.getUserInfo(credentials);

logger.info('Deployment requested', {
  userEntityRef: user.userEntityRef,
});
~~~

Nếu endpoint cần permission framework, inject coreServices.permissions và kiểm tra permission trước khi gọi service:

~~~typescript
const credentials = await httpAuth.credentials(request);

const [decision] = await permissions.authorize(
  [{ permission: deploymentCreatePermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError(
    'You are not allowed to create deployments',
  );
}
~~~

Permission phải được kiểm tra ở backend. Ẩn nút Deploy ở frontend không ngăn caller gọi trực tiếp HTTP API. Nếu quyền phụ thuộc resource, kiểm tra cả resource reference và rule phù hợp; không chỉ kiểm tra user đã đăng nhập.

## 13. Chuẩn hóa lỗi và HTTP status

Dùng error type phù hợp để caller phân biệt nguyên nhân:

| Trường hợp | Backstage error hoặc response | HTTP status thường dùng |
| --- | --- | --- |
| Input không đúng schema | InputError | 400 |
| Thiếu/sai credential | AuthenticationError | 401 |
| Đã xác thực nhưng không có quyền | NotAllowedError | 403 |
| Resource không tồn tại | NotFoundError | 404 |
| Trùng hoặc xung đột trạng thái | ConflictError | 409 |
| Payload không hỗ trợ media type | HTTP-layer error | 415 |
| Rate limit vượt ngưỡng | HTTP-layer error | 429 |
| Backend chưa sẵn sàng | ServiceUnavailableError | 503 |
| Lỗi không dự kiến | Error nội bộ | 500 |

Các status trên là quy ước API phổ biến; hãy xác nhận error middleware của phiên bản Backstage và framework đang dùng. @backstage/errors cung cấp common error types để mô tả lỗi nghiệp vụ. Không bắt mọi exception rồi đổi thành 400 vì như vậy sẽ che giấu lỗi server.

Không gửi stack trace, SQL, token, private endpoint hoặc dữ liệu nhạy cảm trong response. Log nội bộ có thể giữ stack trace với quyền truy cập phù hợp; response client chỉ nên chứa thông điệp có thể hành động và mã lỗi ổn định.

## 14. Middleware, logging và bảo vệ endpoint

Middleware cần có thứ tự rõ ràng. Một số concern có thể được xử lý bởi Backstage HTTP router service; concern riêng của plugin có thể đặt trong Express router.

Các điểm cần cân nhắc:

- **Authentication:** để HTTP router service áp dụng policy cho route.
- **Authorization:** kiểm tra permission ngay trước thao tác nghiệp vụ.
- **Validation:** validate input trước khi gọi service/database.
- **Rate limiting:** cấu hình tại backend hoặc gateway; không tự viết bộ đếm in-memory nếu backend có nhiều replica.
- **Logging:** ghi route, request ID, actor ref, resource ref và duration; không log credential/body nhạy cảm.
- **Timeout:** giới hạn thời gian gọi upstream để tránh request treo.
- **CORS/proxy:** cấu hình ở lớp backend/gateway theo deployment, không tùy tiện mở wildcard.
- **Body size:** đặt giới hạn phù hợp để tránh tiêu thụ bộ nhớ quá mức.

Backstage có thể bật rate limit trong cấu hình backend:

~~~yaml
backend:
  rateLimit:
    global: true
    window: 6s
    incomingRequestLimit: 100
    plugin:
      devops:
        window: 3s
        incomingRequestLimit: 50
~~~

Giá trị trên là ví dụ minh họa. Điều chỉnh theo lưu lượng thật, số replica, loại request và năng lực backend. Nếu backend chạy sau reverse proxy, chỉ bật trust proxy khi proxy được kiểm soát và cấu hình đúng; nếu không, địa chỉ client dùng để rate limit có thể không đáng tin.

## 15. Khi nào nên dùng OpenAPI schema-first?

Nếu API có nhiều consumer hoặc cần contract chặt chẽ, có thể dùng OpenAPI làm nguồn schema. Backstage hiện có bộ tooling schema-first để tạo typed Express router, client và kiểm tra request/response với OpenAPI spec. Tài liệu hiện đánh dấu hướng dẫn này là Experimental.

Quy trình cơ bản:

~~~bash
yarn backstage-repo-tools package schema openapi validate
yarn backstage-repo-tools repo schema openapi lint
yarn backstage-repo-tools package schema openapi generate --server
~~~

Lưu spec trong src/schema/openapi.yaml. Lệnh generate tạo router có kiểu tương ứng với path parameters, query và request body. Có thể sinh client cho package frontend hoặc package consumer riêng.

OpenAPI tooling giúp đồng bộ contract và code, nhưng không tự quyết định permission nghiệp vụ. Plugin vẫn phải xác thực caller, authorize hành động, kiểm tra dữ liệu phụ thuộc database và xử lý lỗi.

Với plugin nhỏ chỉ có một vài route, Zod schema trong router thường đủ đơn giản. Khi contract được chia sẻ, cần sinh client hoặc kiểm tra compatibility giữa nhiều release, cân nhắc schema-first OpenAPI và chấp nhận trạng thái Experimental của tooling.

## 16. Kiểm thử router và schema

Kiểm thử cần bao phủ cả input hợp lệ lẫn input không hợp lệ:

- Body thiếu field bắt buộc.
- Body có field không được khai báo.
- String rỗng, vượt giới hạn hoặc sai format.
- Enum không hợp lệ.
- Query string không phải số hoặc vượt giới hạn.
- Path ID không đúng UUID.
- Service trả về resource không tồn tại.
- Permission bị từ chối.
- Service ném lỗi bất ngờ.
- Request hợp lệ trả đúng status và response shape.

Kiểm thử schema helper riêng:

~~~typescript
describe('createDeploymentSchema', () => {
  it('accepts a valid deployment request', () => {
    const result = createDeploymentSchema.safeParse({
      componentRef: 'component:default/payments-api',
      environment: 'staging',
      version: '2.4.1',
      replicas: 2,
    });

    expect(result.success).toBe(true);
  });

  it('rejects an unknown environment', () => {
    const result = createDeploymentSchema.safeParse({
      componentRef: 'component:default/payments-api',
      environment: 'production-like',
      version: '2.4.1',
    });

    expect(result.success).toBe(false);
  });
});
~~~

Dùng supertest để gửi HTTP request tới router trong test. Có thể dựng test app với express, JSON parser và router; dùng fake service để xác nhận route truyền đúng dữ liệu đã validate.

Ví dụ integration test xác nhận plugin được mount dưới đúng prefix và route public health hoạt động:

~~~typescript
import { startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';

import { devopsPlugin } from './plugin';

describe('devops backend plugin', () => {
  it('serves the health route under the plugin prefix', async () => {
    const { server } = await startTestBackend({
      features: [devopsPlugin()],
    });

    await request(server)
      .get('/api/devops/health')
      .expect(200, { status: 'ok' });
  });
});
~~~

Với endpoint được bảo vệ, test harness cần gửi credential hợp lệ và cài permission policy/mock tương ứng. Hãy kiểm thử riêng trường hợp thiếu credential, credential sai loại và caller không có permission.

Để kiểm thử toàn bộ Backstage backend plugin, @backstage/backend-test-utils cung cấp startTestBackend. Hàm này khởi chạy backend test harness với mock services và trả HTTP server để supertest gọi route thật dưới prefix /api/<pluginId>. Kiểm thử cả auth policy và permission path trong harness.

Nếu dùng OpenAPI schema-first, wrapServer từ @backstage/backend-openapi-utils/testUtils có thể kiểm tra traffic request/response trong test so với OpenAPI contract.

## 17. Troubleshooting các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Route trả 404 | Sai plugin ID, route path hoặc plugin chưa được cài vào backend | Kiểm tra backend.add(...), plugin ID và path tương đối |
| Gọi /api/devops/... nhưng route không nhận | Router chưa được gắn qua httpRouter.use | Kiểm tra registerInit và httpRouter.use(router) |
| Request trả 401 | Thiếu token, token không hợp lệ hoặc auth policy yêu cầu credential khác | Kiểm tra Backstage auth và loại credential |
| Health check trả 401 | Chưa khai báo auth policy public cho đúng path | Kiểm tra addAuthPolicy và route path |
| Request trả 403 | Caller đã xác thực nhưng không được phép | Kiểm tra permission policy và resource rule |
| req.body là undefined | Content-Type/body parser hoặc request body sai | Gửi JSON đúng Content-Type và kiểm tra parser |
| Zod luôn từ chối query limit | Query string là string hoặc có dạng repeated key | Dùng coercion có kiểm soát và kiểm tra schema |
| Body hợp lệ nhưng service nhận field thiếu | Code truyền req.body thay vì dữ liệu đã parse | Truyền result.data từ schema |
| Async route lỗi nhưng response không chuẩn | Promise rejection không được chuyển tới Express error handling | Dùng express-promise-router hoặc wrapper next(error) |
| Client nhận 500 cho lỗi input | Validation error không được chuẩn hóa | Ném InputError hoặc dùng error response handler đúng quy ước |
| Route tạo deployment hai lần | Client retry POST hoặc thiếu idempotency policy | Thiết kế idempotency key và xử lý duplicate request |
| Test pass nhưng production 401 | Test bỏ qua HTTP router auth policy | Thêm test backend integration với auth policy thật |
| OpenAPI spec và route lệch nhau | Spec chưa validate/generate hoặc code handler thay đổi | Chạy validate, lint và contract test |
| Log chứa thông tin nhạy cảm | Log toàn bộ request hoặc authorization header | Chỉ log metadata tối thiểu, mask secret |

## 18. Bài thực hành: tạo API triển khai service

### Tình huống

DEVOPS_BACKSTAGE cần endpoint để frontend gửi yêu cầu tạo deployment cho một Catalog Component. API phải xác thực input, yêu cầu caller đã đăng nhập và trả về deployment mới được tạo.

### Bước 1 — Khai báo contract

Body có các field:

- componentRef: entity reference của Component.
- environment: development, staging hoặc production.
- version: phiên bản artifact.
- replicas: số replica từ 1 đến 20, mặc định 1.

Tạo createDeploymentSchema như ví dụ ở phần 6.

### Bước 2 — Tạo router

- Tạo src/service/router.ts.
- Dùng express-promise-router.
- Đăng ký POST /deployments.
- Parse request.body bằng schema.
- Chỉ chuyển parsed.data vào deploymentService.create.
- Trả 201 Created cùng deployment vừa tạo.

### Bước 3 — Đăng ký plugin

- Tạo backend plugin với pluginId: devops.
- Inject coreServices.httpRouter và coreServices.logger.
- Gắn router bằng httpRouter.use.
- Export plugin từ package entrypoint.
- Thêm plugin vào packages/backend/src/index.ts.

### Bước 4 — Bảo vệ endpoint

- Để endpoint tạo deployment dùng authentication mặc định.
- Chỉ cho phép caller có permission deployment.create.
- Không lấy componentRef từ body làm bằng chứng caller sở hữu Component.
- Kiểm tra Component tồn tại và environment có được phép deploy hay không ở service layer.
- Ghi log actor/resource ref, không ghi token.

### Bước 5 — Gửi request thử

~~~bash
curl -X POST http://localhost:7007/api/devops/deployments \
  -H "Authorization: Bearer <backstage-token>" \
  -H "Content-Type: application/json" \
  -d '{
    "componentRef": "component:default/payments-api",
    "environment": "staging",
    "version": "2.4.1",
    "replicas": 2
  }'
~~~

Request hợp lệ trả 201 và JSON chứa item. Nếu replicas là 0, environment không hợp lệ hoặc thiếu componentRef, API trả lỗi validation theo error contract của backend.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Body đủ field và hợp lệ | 201, có deployment mới |
| Thiếu componentRef | 400, báo input không hợp lệ |
| environment ngoài enum | 400, báo input không hợp lệ |
| replicas bằng 0 hoặc lớn hơn 20 | 400, báo input không hợp lệ |
| Body có field không được khai báo | Bị schema strict từ chối |
| Path ID không phải UUID | 400, báo path parameter không hợp lệ |
| Deployment không tồn tại | 404 |
| Không có credential | 401 |
| Caller không có permission | 403 |
| Service gặp lỗi bất ngờ | 500, không lộ stack trace |
| Request thành công | Response schema và status code đúng contract |

## 19. Checklist trước khi merge HTTP API

- [ ] Plugin có ID ổn định và route nằm dưới /api/<pluginId>.
- [ ] Router được inject qua coreServices.httpRouter.
- [ ] Route được tách khỏi plugin registration.
- [ ] Async handlers có cơ chế chuyển promise rejection tới error handling.
- [ ] Method/path và response contract được mô tả rõ.
- [ ] Body, path params và query đều được validate runtime.
- [ ] Request chưa validate được coi là unknown.
- [ ] Schema giới hạn độ dài, range, enum và field ngoài dự kiến.
- [ ] Service layer nhận dữ liệu đã parse, không nhận raw req.body.
- [ ] Business validation được thực hiện sau schema validation.
- [ ] Authentication policy mặc định được giữ cho endpoint nội bộ.
- [ ] Public endpoint chỉ được mở bằng auth policy cụ thể.
- [ ] Permission được kiểm tra ở backend trước thao tác nhạy cảm.
- [ ] Lỗi Input, NotFound, NotAllowed và Conflict có error type phù hợp.
- [ ] Response không chứa stack trace, token hoặc dữ liệu nhạy cảm.
- [ ] Rate limit, timeout, body size và logging phù hợp.
- [ ] Có test cho valid input, invalid input và business errors.
- [ ] Có integration test với startTestBackend và supertest.
- [ ] Nếu dùng OpenAPI, validate/lint spec và kiểm tra traffic với spec.
- [ ] Test route thực tế dưới /api/<pluginId>, gồm auth policy.
- [ ] Không log toàn bộ request body hoặc authorization header.

## Tài liệu tham khảo

- [Backstage — Building Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/): tạo plugin, inject core services và đăng ký router.
- [Backstage — Http Router Service](https://backstage.io/docs/backend-system/core-services/http-router/): prefix route, authentication policies và rate limiting.
- [Backstage — Http Auth Service](https://backstage.io/docs/backend-system/core-services/http-auth/): lấy và kiểm tra credentials của request.
- [Backstage — Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/): authorize user/service credentials cho action.
- [Backstage — Error Handling](https://backstage.io/docs/common-libraries/errors/): InputError, NotAllowedError, NotFoundError, ConflictError và response errors.
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/): startTestBackend, mock services và Supertest.
- [Backstage — Schema-first plugins with OpenAPI (Experimental)](https://backstage.io/docs/next/openapi/01-getting-started/): typed router, generated client và contract validation.
- [Backstage — Validate your OpenAPI spec against test data](https://backstage.io/docs/openapi/test-case-validation/): xác thực request/response trong test bằng OpenAPI.

> **Lưu ý phiên bản:** Ví dụ chính dùng New Backend System, coreServices.httpRouter, Express Promise Router và Zod. OpenAPI schema-first tooling hiện được Backstage đánh dấu Experimental. Kiểm tra package versions, Express version, Zod version và API của Backstage trong lockfile trước khi đưa code vào production.
