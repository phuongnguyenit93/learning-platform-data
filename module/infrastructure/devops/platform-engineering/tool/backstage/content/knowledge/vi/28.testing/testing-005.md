# Kiểm thử router backend bằng service được giả lập phù hợp

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** để tạo cổng thông tin tự phục vụ cho lập trình viên. Backend plugin kết nối portal với SCM, CI/CD, Kubernetes, hệ thống phát hành và các API nội bộ. Router của plugin nhận HTTP request, kiểm tra input, gọi service nghiệp vụ và trả response cho frontend.

Một router test có ích phải kiểm tra được hành vi của HTTP endpoint trong khi vẫn kiểm soát các dependency bên ngoài. Nếu test gọi Git provider, database production hoặc cloud API thật, kết quả sẽ chậm, dễ chập chờn và có thể tạo thay đổi ngoài ý muốn. Nếu mock cả router hoặc toàn bộ code đang kiểm tra, test lại không chứng minh được endpoint hoạt động.

Bài học sử dụng hai lớp kiểm thử:

- **Router unit test:** chạy Express router trực tiếp với fake service để kiểm tra input, response và error mapping.
- **Backend integration test:** chạy plugin thật trong **startTestBackend**, thay service bằng mock/factory phù hợp và gọi HTTP endpoint bằng **supertest**.

Sau bài học, người học có thể:

1. Chọn fake, stub, mock hoặc service thật theo mục tiêu test.
2. Tách router factory khỏi plugin registration và service implementation.
3. Inject custom service qua service reference của Backstage backend system.
4. Dùng **createServiceMock** hoặc service factory để thay dependency trong test.
5. Dùng **mockServices** để giả lập core services.
6. Gọi endpoint qua **startTestBackend** và **supertest**.
7. Mock HTTP upstream bằng MSW mà vẫn chạy HTTP client thật.
8. Kiểm tra validation, authentication, authorization và error response.
9. Kiểm thử database bằng **TestDatabases** khi hành vi phụ thuộc SQL.
10. Quản lý trạng thái và tài nguyên để test độc lập, lặp lại được.

## 2. Chọn loại test double phù hợp

Test double là đối tượng thay thế dependency thật trong lúc test. Không phải mọi trường hợp đều cần một mock có nhiều assertion.

| Loại | Hành vi | Khi nên dùng |
| --- | --- | --- |
| **Fake** | Có implementation đơn giản nhưng chạy được, ví dụ mảng trong memory | Router cần dữ liệu mẫu và muốn kiểm tra kết quả trong process |
| **Stub** | Trả kết quả cố định hoặc lỗi được định trước | Kiểm tra một nhánh xử lý như upstream timeout hoặc không tìm thấy resource |
| **Mock** | Ghi nhận lời gọi và tham số, thường dùng jest.fn() | Cần xác minh router/service gọi dependency đúng hợp đồng |
| **Spy** | Quan sát lời gọi tới implementation đang tồn tại | Chỉ cần kiểm tra một tương tác cụ thể mà vẫn muốn dùng implementation thật |
| **Real service** | Dùng implementation thật với tài nguyên kiểm thử | Kiểm tra tích hợp database, HTTP client hoặc migration trên engine thực |

Chọn mức thay thế thấp nhất đủ đạt mục tiêu:

- Kiểm tra logic route, dùng fake service.
- Kiểm tra dependency được gọi với tham số nào, dùng mock.
- Kiểm tra HTTP client tạo đúng URL/header và xử lý response, dùng MSW để chặn network trong khi giữ client thật.
- Kiểm tra SQL, transaction và migration, dùng database test thật.
- Kiểm tra plugin wiring, dùng backend harness và thay service implementation tại ranh giới dependency injection.

Không mock router trong integration test của chính router đó. Nếu thay chính đối tượng đang kiểm tra, test chỉ xác nhận mock được gọi.

## 3. Thiết kế router để dễ kiểm thử

Router nên là một factory nhận dependency qua tham số. Plugin factory chịu trách nhiệm inject service và mount router; service nghiệp vụ chịu trách nhiệm truy cập dữ liệu hoặc hệ thống ngoài.

Ví dụ cấu trúc package:

~~~text
plugins/release-history-backend/
└── src/
    ├── plugin.ts
    ├── index.ts
    ├── service/
    │   └── ReleaseService.ts
    └── router/
        ├── createRouter.ts
        └── createRouter.test.ts
~~~

### 3.1. Khai báo service interface

Ví dụ service trả về danh sách release:

~~~ts
// src/service/ReleaseService.ts
export type Release = {
  id: string;
  component: string;
  version: string;
  environment: string;
};

export interface ReleaseService {
  listReleases(options: {
    component?: string;
  }): Promise<Release[]>;
}
~~~

Interface chỉ mô tả hợp đồng mà router cần. Router không cần biết dữ liệu đến từ PostgreSQL, Git provider hay API CI/CD.

### 3.2. Tạo router factory

~~~ts
// src/router/createRouter.ts
import { Router } from 'express';
import type { LoggerService } from '@backstage/backend-plugin-api';
import type { ReleaseService } from '../service/ReleaseService';

export type RouterOptions = {
  releaseService: ReleaseService;
  logger: LoggerService;
};

export function createRouter(options: RouterOptions) {
  const { releaseService, logger } = options;
  const router = Router();

  router.get('/releases', async (req, res) => {
    const component = req.query.component;

    if (component !== undefined && typeof component !== 'string') {
      res.status(400).json({ error: 'invalid_component' });
      return;
    }

    try {
      const items = await releaseService.listReleases({
        component,
      });

      res.status(200).json({ items });
    } catch (error) {
      logger.error(
        'Failed to list releases',
        error instanceof Error ? error : new Error(String(error)),
      );
      res.status(503).json({
        error: 'release_service_unavailable',
      });
    }
  });

  return router;
}
~~~

Router có ba trách nhiệm rõ ràng:

1. Xác thực hình dạng input tại HTTP boundary.
2. Gọi service theo interface đã định nghĩa.
3. Chuyển kết quả/lỗi thành HTTP response contract.

Thông tin lỗi nội bộ được ghi ở server; response chỉ trả mã lỗi ổn định. Không trả stack trace, database error hoặc credential của upstream về frontend.

### 3.3. Inject service vào backend plugin

Trong backend system mới, custom service có thể được công bố qua **ServiceRef**. Đây là hợp đồng dependency injection, giúp plugin nhận implementation thật ở production và fake/mock implementation trong test.

~~~ts
// src/service/releaseServiceRef.ts
import { createServiceRef } from '@backstage/backend-plugin-api';
import type { ReleaseService } from './ReleaseService';

export const releaseServiceRef = createServiceRef<ReleaseService>({
  id: 'release-history.releaseService',
  scope: 'plugin',
});
~~~

Plugin nhận service reference và đăng ký router:

~~~ts
// src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { createRouter } from './router/createRouter';
import { releaseServiceRef } from './service/releaseServiceRef';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        releaseService: releaseServiceRef,
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
      },
      async init({ releaseService, httpRouter, logger }) {
        httpRouter.use(
          createRouter({ releaseService, logger }),
        );
      },
    });
  },
});
~~~

Service reference trên cần có service factory thật được cài trong backend production. Bài học tập trung cách inject implementation; factory production thường được export từ package service/node hoặc package backend theo kiến trúc plugin.

Với plugin ID **release-history**, HTTP Router service mount router dưới prefix:

~~~text
/api/release-history
~~~

Endpoint hoàn chỉnh là:

~~~text
GET /api/release-history/releases
~~~

### 3.4. Chuẩn bị test dependencies

Đặt test utilities và thư viện HTTP test trong devDependencies của backend plugin:

~~~sh
yarn workspace @internal/plugin-release-history-backend add --dev @backstage/backend-test-utils supertest msw
~~~

Tên workspace phải khớp package name thực tế. Workspace Backstage đã có thể cài sẵn một số package dùng chung; kiểm tra dependency hiện tại trước khi thêm để tránh khai báo trùng.

## 4. Unit test router với fake service

Unit test tạo Express app nhỏ, gắn router và dùng **supertest** gọi route. Không cần khởi động backend instance vì mục tiêu ở đây là kiểm tra handler và response.

~~~ts
// src/router/createRouter.test.ts
import express from 'express';
import request from 'supertest';
import { mockServices } from '@backstage/backend-test-utils';
import { createRouter } from './createRouter';

describe('createRouter', () => {
  it('returns releases for the requested component', async () => {
    const releaseService = {
      async listReleases({ component }: { component?: string }) {
        return [
          {
            id: 'rel-001',
            component: component ?? 'payments-api',
            version: '1.8.0',
            environment: 'production',
          },
        ];
      },
    };

    const logger = mockServices.logger.mock();
    const app = express();
    app.use(createRouter({ releaseService, logger }));

    const response = await request(app)
      .get('/releases')
      .query({ component: 'payments-api' });

    expect(response.status).toBe(200);
    expect(response.body).toEqual({
      items: [
        {
          id: 'rel-001',
          component: 'payments-api',
          version: '1.8.0',
          environment: 'production',
        },
      ],
    });
  });
});
~~~

**releaseService** trong ví dụ là fake: nó có implementation đơn giản và trả dữ liệu trong memory. Test xác minh HTTP response mà không phụ thuộc database hoặc API ngoài.

### 4.1. Kiểm tra validation

Router phải từ chối query parameter sai kiểu hoặc không hợp lệ trước khi gọi service.

~~~ts
it('rejects repeated component query parameters', async () => {
  const listReleases = jest.fn().mockResolvedValue([]);
  const releaseService = { listReleases };
  const logger = mockServices.logger.mock();
  const app = express();
  app.use(createRouter({ releaseService, logger }));

  const response = await request(app)
    .get('/releases?component=payments-api&component=orders-api');

  expect(response.status).toBe(400);
  expect(response.body).toEqual({ error: 'invalid_component' });
  expect(listReleases).not.toHaveBeenCalled();
});
~~~

Assertion **not.toHaveBeenCalled()** chứng minh router dừng tại boundary và không gọi dependency với input sai.

### 4.2. Kiểm tra lỗi service

Stub service reject để kiểm tra router chuyển lỗi thành response an toàn:

~~~ts
it('maps service failure to 503', async () => {
  const releaseService = {
    listReleases: jest.fn().mockRejectedValue(
      new Error('database connection details must stay private'),
    ),
  };
  const logger = mockServices.logger.mock();
  const app = express();
  app.use(createRouter({ releaseService, logger }));

  const response = await request(app).get('/releases');

  expect(response.status).toBe(503);
  expect(response.body).toEqual({
    error: 'release_service_unavailable',
  });
  expect(JSON.stringify(response.body)).not.toContain(
    'database connection details',
  );
  expect(logger.error).toHaveBeenCalled();
});
~~~

Không kiểm tra nội dung stack trace cụ thể vì nó thay đổi theo runtime. Hãy kiểm tra response contract, status code và việc logger được gọi.

## 5. Dùng mock khi cần xác minh tương tác

Fake phù hợp để kiểm tra kết quả. Mock phù hợp khi cần xác minh router truyền đúng tham số hoặc gọi service đúng số lần.

Ví dụ:

~~~ts
const listReleases = jest.fn().mockResolvedValue([]);
const releaseService = { listReleases };

// Gắn router vào Express app và gọi GET /releases?component=payments-api

expect(listReleases).toHaveBeenCalledTimes(1);
expect(listReleases).toHaveBeenCalledWith({
  component: 'payments-api',
});
~~~

Không lạm dụng assertion về thứ tự gọi method nội bộ. Test nên kiểm tra hành vi quan sát được từ hợp đồng của router; nếu implementation thay đổi nhưng HTTP behavior không đổi, test không nên thất bại vô cớ.

## 6. Kiểm thử plugin thật bằng startTestBackend

Unit test không chứng minh plugin đã được đăng ký đúng trong backend. Có thể router chạy tốt trong Express app nhưng plugin production quên khai báo dependency, mount sai prefix hoặc không đăng ký service factory.

**@backstage/backend-test-utils** cung cấp **startTestBackend** để chạy một backend test harness. Harness bao gồm các mock core services, nhận plugin/module trong **features** và trả về HTTP server. Dùng **supertest** để gọi API qua HTTP router thật.

### 6.1. Mock custom service bằng createServiceMock

Backstage cung cấp **createServiceMock** để tạo mock factory cho custom **ServiceRef**:

~~~ts
// src/service/releaseServiceMock.ts
import { createServiceMock } from '@backstage/backend-test-utils';
import { releaseServiceRef } from './releaseServiceRef';

export const releaseServiceMock = createServiceMock(
  releaseServiceRef,
  () => ({
    listReleases: jest.fn(),
  }),
);
~~~

Trong integration test:

~~~ts
import {
  releaseServiceMock,
} from '../service/releaseServiceMock';
import { startTestBackend } from '@backstage/backend-test-utils';
import request from 'supertest';
import { releaseHistoryPlugin } from '../plugin';

describe('releaseHistoryPlugin', () => {
  it('serves releases through the registered backend router', async () => {
    const service = releaseServiceMock({
      listReleases: jest.fn().mockResolvedValue([
        {
          id: 'rel-001',
          component: 'payments-api',
          version: '1.8.0',
          environment: 'production',
        },
      ]),
    });

    const { server } = await startTestBackend({
      features: [
        releaseHistoryPlugin(),
        service.factory,
      ],
    });

    const response = await request(server)
      .get('/api/release-history/releases')
      .query({ component: 'payments-api' });

    expect(response.status).toBe(200);
    expect(response.body.items).toHaveLength(1);
    expect(service.listReleases).toHaveBeenCalledWith({
      component: 'payments-api',
    });
  });
});
~~~

Mock factory cung cấp implementation thay thế cho service reference. Plugin và HTTP router vẫn chạy thật; chỉ service nghiệp vụ được thay bằng mock. Đây là cách kiểm tra wiring và HTTP contract cùng lúc.

Nếu workspace chưa có **createServiceMock** ở phiên bản đang dùng, có thể tạo service factory test bằng **createServiceFactory** với cùng **serviceRef**, **deps: {}** và implementation trả dữ liệu mẫu.

### 6.2. Khi nào cần mockServices?

**mockServices** cung cấp factory và mock cho core services. Một số cách dùng:

| Cách gọi | Mục đích |
| --- | --- |
| **mockServices.logger.factory()** | Cung cấp logger mock/fake trong backend harness |
| **mockServices.logger.mock()** | Có object để assert logger method đã được gọi |
| **mockServices.rootConfig.factory({ data })** | Cung cấp config test |
| **mockServices.urlReader.mock()** | Kiểm tra plugin gọi URL reader |
| **mockServices.permissions.factory({ result: 'ALLOW' })** | Mô phỏng kết quả permission |
| **mockServices.scheduler()** | Dùng scheduler mock có thể điều khiển trong test |

Ví dụ config và logger:

~~~ts
const mockLogger = mockServices.logger.mock();
const config = mockServices.rootConfig.factory({
  data: {
    releaseHistory: {
      pageSize: 20,
    },
  },
});

const { server } = await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    config,
    mockLogger.factory,
  ],
});
~~~

**startTestBackend** đã cung cấp một số mock core services mặc định. Chỉ thêm override khi test cần giá trị hoặc hành vi khác mặc định; đăng ký nhiều factory cho cùng một service có thể tạo xung đột hoặc thay implementation không như dự kiến.

### 6.3. Mock service core và custom service khác nhau

**mockServices** dành cho các core service đã được Backstage cung cấp. Service nghiệp vụ riêng như **ReleaseService** cần service reference/factory riêng và mock theo đúng interface đó.

Không dùng mock logger để thay **ReleaseService**, hoặc thay database mock để giả lập hành vi nghiệp vụ. Mỗi mock phải nằm đúng boundary mà plugin khai báo trong **deps**.

## 7. Kiểm thử HTTP client và upstream bằng MSW

Nếu service thật gọi GitHub, GitLab hoặc API CI/CD, có thể giữ nguyên HTTP client và dùng **Mock Service Worker (MSW)** để chặn request mạng.

Đây là cách kiểm thử tốt hơn việc mock method nội bộ của HTTP client vì test vẫn đi qua:

- Cách client tạo URL và query.
- Header authentication.
- Serialization/deserialization.
- Xử lý status code.
- Timeout và retry logic được cấu hình trong client.

Ví dụ:

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

describe('ReleaseService HTTP client', () => {
  const worker = setupServer();
  registerMswTestHooks(worker);

  it('sends authorization and maps the upstream response', async () => {
    worker.use(
      http.get(
        'https://releases.example.test/api/releases',
        ({ request }) => {
          expect(request.headers.get('authorization')).toBe(
            'Bearer test-token',
          );

          return HttpResponse.json({
            items: [
              {
                id: 'rel-001',
                component: 'payments-api',
                version: '1.8.0',
                environment: 'production',
              },
            ],
          });
        },
      ),
    );

    // Khởi tạo ReleaseService bằng HTTP client thật với test config.
    // Gọi listReleases() và assert kết quả đã được chuyển đổi.
  });
});
~~~

**registerMswTestHooks** quản lý việc start/stop server và reset handler theo Jest lifecycle. Backstage cấu hình MSW để reject request không khớp mock rule, giúp test không vô tình gửi request tới hệ thống production.

Nên viết các handler riêng cho:

- HTTP 200 với response hợp lệ.
- HTTP 401/403 từ upstream.
- HTTP 404 khi resource không tồn tại.
- HTTP 429 khi bị rate limit.
- HTTP 500/503.
- Network error hoặc timeout.
- Response JSON sai schema.

MSW mock ở ranh giới network. Không cần mock luôn **ReleaseService** nếu mục tiêu là kiểm tra chính HTTP client của service đó.

## 8. Authentication và authorization trong router test

Router backend của Backstage thường được mount qua HTTP Router service, nơi authentication middleware được áp dụng theo policy. Test trực tiếp Express router không kiểm tra middleware này; integration test qua **startTestBackend** mới kiểm tra được phần wiring HTTP.

Phân biệt:

- **Authentication:** request đại diện cho ai hoặc service nào?
- **Authorization:** danh tính đó được phép thực hiện hành động gì?

Các test nên bao gồm:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Không có credentials | Request bị từ chối nếu route yêu cầu authentication |
| User credentials hợp lệ | Route nhận đúng user identity |
| Service credentials hợp lệ | Route chấp nhận hoặc từ chối theo policy |
| User không có quyền | HTTP 403 hoặc response theo permission contract |
| User có quyền | Request được xử lý |
| Credential không hợp lệ | HTTP 401 |

Test backend harness có mock **auth**, **httpAuth**, **userInfo** và **permissions**. Có thể thay các mock này khi cần điều khiển credential hoặc permission result. Với permission test, **mockServices.permissions.factory({ result: 'DENY' })** và **ALLOW** giúp kiểm tra hai nhánh policy; cần đảm bảo plugin thực sự gọi permission service trong đường xử lý được test.

Lưu ý quan trọng: **mockServices.httpAuth** mặc định xem request không có credential header là request của mock user principal. Vì vậy, một request không có header trong test harness không chứng minh route là public và cũng không chứng minh middleware đã từ chối anonymous caller. Muốn test trường hợp không có danh tính, override **defaultCredentials** bằng fixture none-principal tương ứng với phiên bản Backstage đang dùng hoặc cung cấp **httpAuth** mock trả về tình huống không có credentials. Kết quả status phụ thuộc auth policy của route.

Để test user/service caller, dùng token fixture do **mockCredentials.user.token(...)** hoặc **mockCredentials.service.token(...)** tạo ra rồi gửi qua Authorization header:

~~~ts
import { mockCredentials } from '@backstage/backend-test-utils';

const token = mockCredentials.user.token('user:default/guest');
const response = await request(server)
  .get('/api/release-history/releases')
  .set('Authorization', 'Bearer ' + token);
~~~

Nếu endpoint được mở công khai có chủ đích, test cần xác nhận chỉ endpoint đó cho phép anonymous access.

Không bỏ authentication trong production chỉ để làm test dễ chạy. Nếu route có public auth policy, test phải xác nhận policy chỉ mở đúng path và không làm lộ dữ liệu nội bộ.

## 9. Kiểm thử database dependency

Nếu router gọi service có truy vấn SQL, fake service chỉ xác minh được hành vi HTTP và mapping kết quả. Nó không kiểm tra câu query, transaction, migration hoặc khác biệt giữa database engine.

Backstage cung cấp **TestDatabases** trong **@backstage/backend-test-utils** để tạo database tạm thời, bao gồm database thật qua Testcontainers:

~~~ts
import {
  TestDatabases,
  type TestDatabaseId,
} from '@backstage/backend-test-utils';

describe('ReleaseHistoryStore', () => {
  const databases = TestDatabases.create({
    ids: ['POSTGRES_18', 'SQLITE_3'],
  });

  it.each(databases.eachSupportedId())(
    'works with %s',
    async (databaseId: TestDatabaseId) => {
      const knex = await databases.init(databaseId);
      const store = new ReleaseHistoryStore(knex);

      await store.runMigrations();
      await store.insert({
        id: 'rel-001',
        component: 'payments-api',
        version: '1.8.0',
        environment: 'production',
      });

      await expect(
        store.listReleases({ component: 'payments-api' }),
      ).resolves.toHaveLength(1);
    },
  );
});
~~~

Ví dụ trên giả định store có các method và migration tương ứng. Điều chỉnh danh sách database ID theo engine mà plugin thật sự hỗ trợ. **TestDatabases.create** nên được gọi một lần trong **describe** của file test; mỗi test dùng logical database riêng qua **init**, tránh khởi tạo nhiều container vật lý không cần thiết.

Khi muốn test router cùng database thật, có thể chạy backend test harness với database service factory được cấu hình cho test database. Giữ test store riêng để kiểm tra SQL chi tiết và integration router để kiểm tra HTTP contract; không bắt mọi test router phải khởi động container database.

## 10. Kiểm thử scheduler và tác vụ nền khi router kích hoạt

Một số router không chạy tác vụ ngay mà tạo job hoặc yêu cầu scheduler xử lý. Khi đó cần kiểm tra cả response HTTP lẫn tác vụ được đăng ký đúng.

**mockServices.scheduler** có thể dùng để trigger task trong test:

~~~ts
const scheduler = mockServices.scheduler();

const { server } = await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    scheduler.factory(),
  ],
});

// Gọi endpoint tạo tác vụ qua supertest.
// Sau đó trigger task theo task ID đã đăng ký:
await scheduler.triggerTask('release-history-sync');

// Kiểm tra trạng thái hoặc dữ liệu đã được cập nhật.
~~~

Scheduler mock mặc định có thể chạy task khi backend khởi động, trừ khi task được cấu hình manual hoặc có initial delay. Nếu test cần điều khiển thời điểm chạy, cấu hình task và dùng scheduler mock chuyên biệt để tránh test phụ thuộc timing.

Không dùng **setTimeout** dài để chờ worker trong test. Dùng promise, mock scheduler, deferred signal hoặc polling có timeout ngắn và điều kiện rõ ràng.

## 11. Kiểm tra response contract

Một endpoint ổn định cần có contract rõ ràng về status code, content type, JSON shape và error code.

Ví dụ contract:

| Tình huống | HTTP status | Body |
| --- | --- | --- |
| Thành công | 200 | { items: [...] } |
| Query sai | 400 | { error: 'invalid_component' } |
| Chưa xác thực | 401 | Error response theo Backstage middleware |
| Không đủ quyền | 403 | Error response theo permission policy |
| Không tìm thấy | 404 | { error: 'release_not_found' } |
| Upstream không sẵn sàng | 503 | { error: 'release_service_unavailable' } |

Không chỉ assert status 200. Hãy kiểm tra body, field bắt buộc, kiểu dữ liệu, header cần thiết và việc service được gọi đúng input.

Nếu plugin công bố OpenAPI schema, có thể bổ sung contract validation để phát hiện response lệch schema. Contract test nên tập trung vào API công khai; tránh khóa test vào cấu trúc object nội bộ của service.

## 12. Tổ chức test suite và cleanup

Một test suite tốt phải độc lập, có thể chạy riêng lẻ và không phụ thuộc thứ tự chạy:

- Tạo fake data mới trong từng test.
- Không chia sẻ mutable mock giữa test nếu không reset.
- Dùng **jest.clearAllMocks()** hoặc tạo mock mới theo từng test khi phù hợp.
- MSW reset handler qua **registerMswTestHooks**.
- Không dùng port cố định nếu **supertest** có thể nhận server trực tiếp.
- Không gọi API thật hoặc database production.
- Dọn timer, listener, worker và connection do test tự tạo.
- Không để test phụ thuộc thứ tự đăng ký plugin hoặc thời gian chạy task.
- Dùng tên fixture mô tả nghiệp vụ thay vì dữ liệu ngẫu nhiên khó đọc.

**startTestBackend** quản lý test backend harness; các test tạo tài nguyên riêng như database container hoặc worker vẫn phải dùng cơ chế cleanup tương ứng. Không bỏ qua lỗi cleanup vì nó có thể khiến test sau bị ảnh hưởng.

## 13. Ma trận kiểm thử đề xuất

| Tầng | Thành phần thật | Thành phần giả lập | Công cụ |
| --- | --- | --- | --- |
| Router unit | Express router | ReleaseService fake/mock, logger mock | Jest, Express, supertest |
| Plugin integration | Plugin, HTTP Router, route | Custom service mock, core mock services | startTestBackend, supertest |
| HTTP client | Client và serialization | Remote server response | MSW |
| Service/database | Store, SQL, migration | Database tạm | TestDatabases, Testcontainers |
| Authorization | HTTP middleware và permission flow | User/service credentials, permission result | Backend test harness, mock services |
| Scheduler | Plugin task registration | Scheduler clock/trigger | mockServices.scheduler |

Không cần chạy toàn bộ ma trận trong mỗi test. Chọn tầng có thể phát hiện lỗi với chi phí thấp nhất; thêm integration test tại các boundary quan trọng.

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Router unit test pass nhưng endpoint thật 404 | Plugin chưa mount router hoặc URL thiếu prefix | Test bằng startTestBackend, kiểm tra plugin ID và httpRouter.use |
| Backend test không khởi động | Thiếu service factory cho custom ServiceRef | Đăng ký mock factory hoặc production default factory |
| Mock service không được gọi | Plugin đang inject reference khác hoặc test dùng nhầm factory | Kiểm tra deps, service ID và factory được thêm vào features |
| startTestBackend báo duplicate service | Có nhiều factory cho cùng ServiceRef | Chỉ thêm một factory override cho service đó |
| Test trả 401 | HTTP auth middleware đang yêu cầu credential | Cấu hình mock auth phù hợp và kiểm tra auth policy |
| Test trả 403 | Permission mock đang deny hoặc user thiếu quyền | Kiểm tra permission request và test cả allow/deny |
| MSW báo unhandled request | URL/method không khớp handler | Kiểm tra base URL, path, query và method |
| Test vô tình gọi mạng thật | Không cài registerMswTestHooks hoặc mock sai URL | Đăng ký hooks và để unmatched request bị reject |
| Response test không ổn định | Mock dùng chung state hoặc task chạy bất đồng bộ | Reset mock và điều khiển scheduler/promise rõ ràng |
| Database test fail trên CI | Docker/Testcontainers hoặc dialect không được hỗ trợ | Kiểm tra Docker availability và chỉ test engine được hỗ trợ |
| Test treo sau khi hoàn tất | Server, timer, worker hoặc connection chưa đóng | Bổ sung cleanup và kiểm tra open handles |
| Assert service call thất bại | Router truyền object khác hoặc query chưa parse như dự kiến | Assert input ở boundary và kiểm tra request fixture |

### Quy trình chẩn đoán

1. Chạy riêng router unit test để xác minh handler.
2. Chạy integration test bằng **startTestBackend** để xác minh wiring.
3. Kiểm tra feature list có plugin và đúng service factory.
4. Kiểm tra request URL đã có **/api/<pluginId>** chưa.
5. Xem mock call history để biết router có gọi dependency không.
6. Kiểm tra MSW handler nếu service gọi HTTP ngoài.
7. Kiểm tra auth và permission mock nếu nhận 401/403.
8. Chạy database test riêng nếu lỗi nằm ở SQL/migration.
9. Kiểm tra tài nguyên còn mở khi test runner kết thúc.

## 15. Bài tập thực hành

**Tình huống:** Backend plugin **release-history** của DEVOPS_BACKSTAGE cung cấp **GET /releases**. Router nhận query **component**, gọi service đọc dữ liệu release và trả **{ items: [...] }**. Service có thể truy cập PostgreSQL và gọi API CI/CD để bổ sung trạng thái deploy.

**Yêu cầu:**

1. Tạo ReleaseService interface và service reference.
2. Tách createRouter khỏi plugin factory.
3. Viết fake service để test response thành công.
4. Viết mock service để xác minh router truyền đúng component.
5. Kiểm tra query lặp hoặc sai kiểu trả HTTP 400 và không gọi service.
6. Kiểm tra service reject trả HTTP 503 với error code ổn định, không lộ exception.
7. Dùng createServiceMock thay custom service trong startTestBackend.
8. Gọi endpoint /api/release-history/releases bằng supertest.
9. Mock core logger/config bằng mockServices khi plugin cần.
10. Dùng MSW chặn API CI/CD và kiểm tra authorization header, response 200, 401, 429, 503.
11. Kiểm thử store bằng TestDatabases trên database engine được hỗ trợ.
12. Nếu router tạo scheduled task, dùng scheduler mock để trigger và xác minh kết quả.
13. Kiểm tra auth/permission allow và deny.
14. Bảo đảm test không gửi request thật, không dùng database production và không để tài nguyên mở.

**Tiêu chí hoàn thành:** Router unit test và backend integration test đều pass; mock được gắn đúng service reference; HTTP contract ổn định; upstream được giả lập ở ranh giới network; database test chạy trên engine được hỗ trợ; test có thể chạy riêng lẻ và không phụ thuộc thứ tự.

## 16. Checklist trước khi merge

- [ ] Router được tách thành factory và nhận dependency qua options.
- [ ] Service interface mô tả đúng hợp đồng nghiệp vụ.
- [ ] Unit test dùng fake/mock phù hợp với mục tiêu.
- [ ] Test không mock chính router đang được kiểm tra.
- [ ] Validation chạy trước khi gọi service.
- [ ] Success response có status và JSON schema đúng.
- [ ] Error response không làm lộ exception hoặc secret.
- [ ] Có assertion về service call khi điều đó thuộc contract.
- [ ] Có ít nhất một integration test với startTestBackend.
- [ ] Custom service mock được đăng ký qua đúng ServiceRef.
- [ ] Core services được thay qua mockServices khi cần.
- [ ] HTTP client thật được kiểm tra qua MSW.
- [ ] Unmatched network request bị chặn.
- [ ] Authentication và authorization có test allow/deny phù hợp.
- [ ] SQL/migration được test bằng database tạm trên engine hỗ trợ.
- [ ] Scheduler được điều khiển, không phụ thuộc sleep dài.
- [ ] Test tạo tài nguyên có cleanup.
- [ ] Không có token, secret hoặc dữ liệu production trong fixture.
- [ ] Test chạy riêng lẻ và không phụ thuộc thứ tự.

## 17. Ghi nhớ

Kiểm thử router backend cần chọn test double đúng ranh giới. Fake service giúp kiểm tra response và logic route; mock giúp xác minh lời gọi và tham số; MSW giữ HTTP client thật nhưng thay remote server; TestDatabases xác minh SQL trên engine thật. Với Backstage backend system, startTestBackend chạy plugin trong harness có mock core services, còn custom service được thay qua ServiceRef và factory hoặc createServiceMock. Kết hợp router unit test với integration test qua supertest giúp kiểm tra cả handler lẫn plugin wiring mà không phụ thuộc hệ thống production. Đây là nền tảng để các API tích hợp trong DEVOPS_BACKSTAGE có contract ổn định, lỗi được xử lý an toàn và test chạy lặp lại được.

## Tài liệu tham khảo

- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — mockServices API](https://backstage.io/api/stable/variables/_backstage_backend-test-utils.index.mockServices.html)
- [Backstage — createServiceMock API](https://backstage.io/api/stable/functions/_backstage_backend-test-utils.index.createServiceMock.html)
- [Backstage — TestDatabases API](https://backstage.io/api/stable/classes/_backstage_backend-test-utils.index.TestDatabases.html)
- [MSW — Mock Service Worker](https://mswjs.io/docs/)
- [Jest — Mock Functions](https://jestjs.io/docs/mock-functions)
- [Supertest](https://github.com/ladjs/supertest)
