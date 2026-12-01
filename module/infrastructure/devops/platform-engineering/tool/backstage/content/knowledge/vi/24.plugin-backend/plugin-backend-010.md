# Định nghĩa vòng đời khởi động hoặc dừng và kiểm thử router

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Các backend plugin kết nối portal với SCM, CI/CD, Kubernetes, hệ thống phát hành và API nội bộ. Một plugin production cần quản lý tài nguyên theo đúng vòng đời của backend, dừng tác vụ nền an toàn khi process kết thúc và cung cấp HTTP API có thể kiểm thử độc lập.

Bài học tập trung vào hai năng lực:

- **Lifecycle:** khởi tạo plugin, đăng ký startup hook, dừng worker, timer, consumer và connection khi backend shutdown.
- **Router testing:** kiểm tra HTTP route thật qua test backend harness, xác minh status code, response, authentication, validation và lỗi từ dịch vụ phụ thuộc.

Sau bài học, người học có thể:

1. Phân biệt plugin initialization, startup hook, shutdown hook và before-shutdown hook.
2. Dùng `coreServices.lifecycle` để đăng ký công việc cần dọn dẹp.
3. Hiểu khi nào cần `coreServices.rootLifecycle`.
4. Thiết kế worker nền có cơ chế dừng và drain an toàn.
5. Phân biệt readiness với liveness và cấu hình graceful shutdown.
6. Tạo Express router theo HTTP Router service của Backstage.
7. Kiểm thử route bằng `startTestBackend` và `supertest`.
8. Mock core services và HTTP service bên ngoài bằng MSW.
9. Kiểm tra error path, authentication và shutdown behavior.

## 2. Hai vòng đời cần quản lý

Backend plugin có hai lớp vòng đời liên quan:

1. **Vòng đời feature:** backend resolve service dependency, khởi tạo module và plugin, rồi mới xem backend đã sẵn sàng phục vụ.
2. **Vòng đời process:** backend nhận tín hiệu dừng, đánh dấu readiness không còn đạt, cho load balancer ngừng gửi traffic, chạy các hook cleanup và đóng các tài nguyên còn lại.

Không nên dùng một callback duy nhất để làm mọi việc. `init` phù hợp với công việc cần hoàn thành để plugin được khởi tạo; startup hook phù hợp với công việc cần chạy sau khi plugin hoặc toàn backend đã khởi tạo; shutdown hook dành cho cleanup.

~~~mermaid
flowchart TD
  A["Backend process starts"] --> B["Resolve feature graph<br/>services and dependencies"]
  B --> C["Initialize modules"]
  C --> D["Initialize plugins<br/>register routes and resources"]
  D --> E["Plugin/root startup hooks"]
  E --> F["Backend ready<br/>readiness = healthy"]
  F --> G["Receive SIGTERM / stop request"]
  G --> H["Readiness becomes unhealthy"]
  H --> I["Drain incoming traffic"]
  I --> J["Before-shutdown hooks<br/>root lifecycle"]
  J --> K["Plugin shutdown hooks"]
  K --> L["Root shutdown hooks"]
  L --> M["Process exits"]
~~~

Sơ đồ mô tả luồng khái quát. Framework quản lý thứ tự hook và service; plugin chỉ đăng ký callback và phải bảo đảm callback của mình hoàn tất hoặc trả lỗi có thể quan sát được.

## 3. Initialization không giống startup hook

Plugin được định nghĩa bằng `createBackendPlugin`. Trong `register`, plugin gọi `env.registerInit` để khai báo dependency và hàm `init`.

Ví dụ:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        logger: coreServices.logger,
      },
      async init({ logger }) {
        logger.info('Initializing Release History plugin');
        // Tạo service, router hoặc resource cần thiết ở đây.
      },
    });
  },
});
~~~

Backend khởi tạo service dependency trước khi truyền chúng vào `init`. Backend chờ quá trình khởi tạo feature hoàn tất trước khi xem startup thành công. Nếu `init` reject, backend ghi nhận lỗi startup và có thể dừng quá trình khởi động.

### 3.1. Việc nào thuộc init?

Đặt trong `init` những công việc cần hoàn thành để plugin sẵn sàng:

- Tạo service instance và client.
- Đăng ký HTTP router.
- Kiểm tra cấu hình bắt buộc.
- Chuẩn bị schema hoặc migration theo cơ chế của plugin.
- Đăng ký module extension point và resource.
- Khởi tạo worker nếu plugin cần worker hoạt động ngay khi instance chạy.

Nếu bước khởi tạo thất bại và plugin không thể phục vụ đúng, hãy để lỗi được báo về startup. Không nuốt lỗi rồi để backend báo healthy trong khi chức năng chính chưa sẵn sàng.

### 3.2. Việc nào thuộc startup hook?

`coreServices.lifecycle.addStartupHook` đăng ký callback chạy khi plugin đã được khởi tạo. Dùng hook này khi công việc cần chạy sau init, ví dụ làm nóng cache, bắt đầu hoạt động phụ thuộc trạng thái đã khởi tạo hoặc phát thông báo nội bộ sau khi plugin sẵn sàng.

Plugin-scoped startup hook chờ plugin tương ứng được khởi tạo. Root-scoped startup hook chờ tất cả plugin đã khởi tạo. Đừng dựa vào thứ tự `backend.add` để suy ra plugin A luôn hoàn tất trước plugin B; các plugin có thể khởi tạo đồng thời.

Ví dụ:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        lifecycle: coreServices.lifecycle,
        logger: coreServices.logger,
      },
      async init({ lifecycle, logger }) {
        lifecycle.addStartupHook(async () => {
          logger.info('Release History plugin initialization is complete');
          // Chạy tác vụ cần plugin đã được khởi tạo.
        });
      },
    });
  },
});
~~~

Startup hook có thể trả Promise. Backend đợi hook hoàn tất trước khi đánh dấu quá trình startup tương ứng hoàn thành. Không đặt tác vụ vô hạn trong startup hook; chỉ khởi động worker rồi trả về, sau đó quản lý worker qua shutdown hook.

## 4. Dùng Lifecycle Service để dọn dẹp tài nguyên

`coreServices.lifecycle` là service dành cho plugin. Nó cho phép đăng ký callback chạy khi plugin/backend đang shutdown. Đây là nơi dọn dẹp:

- `setInterval` hoặc `setTimeout` lặp.
- Background worker hoặc queue consumer.
- Message broker subscription.
- WebSocket hoặc stream đang mở.
- Client có connection pool riêng.
- File watcher và listener.
- Tác vụ định kỳ do plugin tự quản lý.

Ví dụ worker có thể dừng:

~~~ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

type Worker = {
  stop(): Promise<void>;
};

async function startReleaseWorker(): Promise<Worker> {
  // Khởi tạo consumer/worker thật tại đây.
  return {
    async stop() {
      // Ngừng nhận việc mới và chờ công việc đang chạy hoàn tất.
    },
  };
}

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        lifecycle: coreServices.lifecycle,
        logger: coreServices.logger,
      },
      async init({ lifecycle, logger }) {
        const worker = await startReleaseWorker();
        logger.info('Release worker started');

        lifecycle.addShutdownHook(async () => {
          logger.info('Stopping release worker');
          await worker.stop();
          logger.info('Release worker stopped');
        });
      },
    });
  },
});
~~~

Đăng ký shutdown hook ngay sau khi tài nguyên được tạo thành công. Nếu khởi tạo worker thất bại trước khi có handle, không đăng ký callback giả. Nếu một init có nhiều bước tạo tài nguyên, hãy cleanup các bước đã thành công khi bước tiếp theo thất bại.

### 4.1. Dừng timer và tránh callback chạy sau shutdown

Ví dụ timer:

~~~ts
const timer = setInterval(() => {
  void refreshReleaseCache().catch(error => {
    logger.error('Release cache refresh failed', error as Error);
  });
}, 60_000);

lifecycle.addShutdownHook(() => {
  clearInterval(timer);
});
~~~

`clearInterval` ngăn các lần chạy mới. Nếu callback đang chạy, cần thêm cơ chế drain hoặc cancellation để không đóng database/HTTP client trong khi callback vẫn đang sử dụng chúng.

Không tạo timer hoặc promise nền mà không có cách theo dõi lỗi. Promise reject không được xử lý có thể tạo unhandled rejection và làm quá trình vận hành khó chẩn đoán.

### 4.2. Shutdown hook phải idempotent

Một callback cleanup nên an toàn nếu được gọi nhiều lần:

~~~ts
let stopped = false;

async function stopWorker() {
  if (stopped) {
    return;
  }

  stopped = true;
  await worker.stop();
}

lifecycle.addShutdownHook(stopWorker);
~~~

Đừng giả định process luôn kết thúc theo một đường duy nhất. Container có thể nhận SIGTERM, operator có thể chủ động stop backend trong test hoặc một thành phần quản lý có thể gọi cleanup nhiều lần. Idempotent cleanup giúp tránh đóng resource lặp và giảm lỗi khi shutdown.

### 4.3. Timeout và công việc dừng lâu

Shutdown hook cần kết thúc trong giới hạn thời gian process được cấp. Khi dừng worker:

1. Ngừng nhận message/job mới.
2. Đánh dấu consumer không còn nhận việc.
3. Chờ công việc đang chạy trong một khoảng thời gian có giới hạn.
4. Hủy request hoặc đóng connection còn lại nếu hết thời gian.
5. Ghi log số việc hoàn tất, bị hủy hoặc còn tồn.

Không đợi vô hạn một API ngoài hoặc queue consumer. Đặt timeout cho network request và drain operation; timeout phải thấp hơn grace period mà orchestrator cấp cho container.

## 5. Plugin lifecycle và root lifecycle

Backstage cung cấp hai service có mục đích khác nhau:

| Service | Scope | Mục đích |
| --- | --- | --- |
| `coreServices.lifecycle` | Plugin | Startup hook và shutdown hook của plugin |
| `coreServices.rootLifecycle` | Root | Startup, before-shutdown và shutdown hook của backend instance |

Plugin thông thường nên dùng `coreServices.lifecycle`. Không inject `rootLifecycle` vào plugin chỉ để có một callback dừng process; làm vậy sẽ trộn trách nhiệm cấp plugin với trách nhiệm điều phối toàn backend.

### 5.1. Root lifecycle

Root service có thể dùng `coreServices.rootLifecycle` để đăng ký hook ở cấp backend instance:

- `addStartupHook`: chạy sau khi tất cả plugin đã khởi tạo.
- `addBeforeShutdownHook`: chạy ngay khi backend bắt đầu shutdown.
- `addShutdownHook`: chạy trong giai đoạn root shutdown sau các plugin shutdown hook.

`addBeforeShutdownHook` hữu ích cho hành động cần xảy ra ngay khi nhận tín hiệu dừng, ví dụ đánh dấu hệ thống không nhận công việc mới. Hook này không thay thế cleanup cuối cùng của từng plugin.

Chỉ root-scoped service mới nên inject `coreServices.rootLifecycle`. Phần lớn plugin không cần override root lifecycle service; hãy dùng implementation mặc định và đăng ký cleanup qua plugin lifecycle.

### 5.2. Không dùng startup hook để tạo dependency giữa plugin

Các plugin khởi tạo độc lập và có thể chạy song song. Nếu plugin A cần API của plugin B:

- Dùng HTTP client và discovery service để gọi API của B.
- Đảm bảo B đã sẵn sàng theo cơ chế retry/backoff phù hợp.
- Không dựa vào thứ tự khai báo `backend.add`.
- Không import private service implementation từ package backend của B.

Nếu capability cần được chia sẻ trong cùng plugin, thiết kế extension point/module. Nếu cần phối hợp ở cấp backend, dùng root service có trách nhiệm rõ ràng.

## 6. Readiness, liveness và graceful shutdown

Backstage backend system cung cấp Root Health Service. Mặc định, root HTTP router expose:

| Endpoint | Ý nghĩa |
| --- | --- |
| `/.backstage/health/v1/liveness` | Process backend còn sống |
| `/.backstage/health/v1/readiness` | Backend sẵn sàng nhận traffic |

Readiness và liveness trả lời hai câu hỏi khác nhau:

- **Liveness:** process có còn hoạt động không? Nếu liveness fail kéo dài, orchestrator có thể restart container.
- **Readiness:** instance có thể nhận request mới không? Nếu readiness fail, load balancer nên ngừng gửi traffic tới instance.

Không nên làm liveness phụ thuộc mọi hệ thống ngoài. Nếu một API phụ trợ tạm thời lỗi, restart liên tục Backstage có thể làm sự cố lan rộng. Readiness có thể phản ánh việc instance không thể phục vụ, theo cách phù hợp với kiến trúc và health service.

### 6.1. Readiness khi shutdown

Từ Backstage 1.34, readiness mặc định chuyển sang HTTP 503 ngay khi process được yêu cầu shutdown. Điều này cho phép load balancer ngừng gửi traffic mới trước khi backend đóng các tài nguyên.

Có thể cấu hình khoảng delay để traffic được drain:

~~~yaml
backend:
  lifecycle:
    serverShutdownDelay: { seconds: 20 }
~~~

Trong khoảng delay này, health check đã báo unhealthy để orchestrator/load balancer loại instance khỏi pool. Sau đó backend tiếp tục các bước shutdown hook.

### 6.2. Request đến trong lúc startup

Backend có thể tạm dừng request cho tới khi startup hoàn tất. Thời gian chờ mặc định là 5 giây; có thể điều chỉnh:

~~~yaml
backend:
  lifecycle:
    startupRequestPauseTimeout: { seconds: 10 }
~~~

Nếu startup kéo dài hơn timeout, request bị từ chối thay vì chờ vô hạn. Điều chỉnh timeout không thay thế việc tối ưu init; hãy giữ init ngắn, tránh tải dữ liệu lớn hoặc gọi API không giới hạn trong quá trình startup.

### 6.3. Cấu hình deployment

Khi chạy trong Kubernetes, grace period của Pod cần đủ cho readiness chuyển unhealthy, load balancer/Ingress cập nhật endpoint, `serverShutdownDelay`, plugin shutdown hooks và worker drain, process hoàn tất trước `terminationGracePeriodSeconds`.

Ví dụ minh họa:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: backstage-backend
      lifecycle:
        preStop:
          exec:
            command: ['/bin/sh', '-c', 'sleep 5']
~~~

Đây là cấu hình minh họa, không phải yêu cầu bắt buộc cho mọi cluster. Cần tính toán delay theo hạ tầng ingress/service mesh và thời gian cleanup thật. Không đặt `serverShutdownDelay` cộng với cleanup lâu hơn grace period; orchestrator có thể kill process trước khi hook hoàn tất.

## 7. Thiết kế router có thể kiểm thử

Router nên là một module riêng, nhận các dependency cần thiết qua options. Tách route khỏi plugin factory giúp test handler mà không phải khởi động toàn bộ backend, thay service bằng mock, kiểm tra request validation và response schema, giữ logic nghiệp vụ trong service layer và dùng cùng router trong development lẫn production.

Ví dụ cấu trúc:

~~~text
plugins/release-history-backend/src/
├── plugin.ts
├── index.ts
├── router/
│   ├── createRouter.ts
│   └── createRouter.test.ts
└── service/
    ├── ReleaseService.ts
    └── ReleaseService.test.ts
~~~

### 7.1. Tạo router factory

~~~ts
// src/router/createRouter.ts
import { Router } from 'express';
import type { LoggerService } from '@backstage/backend-plugin-api';

export type Release = {
  id: string;
  component: string;
  version: string;
  environment: string;
};

export type ReleaseService = {
  listReleases(): Promise<Release[]>;
  stop?(): Promise<void>;
};

export type RouterOptions = {
  logger: LoggerService;
  releaseService: ReleaseService;
};

export async function createRouter(
  options: RouterOptions,
): Promise<Router> {
  const { logger, releaseService } = options;
  const router = Router();

  router.get('/health', (_req, res) => {
    res.status(200).json({ status: 'ok' });
  });

  router.get('/releases', async (_req, res, next) => {
    try {
      const items = await releaseService.listReleases();
      res.status(200).json({ items });
    } catch (error) {
      logger.error('Failed to list releases', error as Error);
      next(error);
    }
  });

  return router;
}
~~~

Router factory không tự mở cổng và không tạo process listener. Nó chỉ trả Express Router để plugin đăng ký qua HTTP Router service.

### 7.2. Gắn router vào backend plugin

~~~ts
// src/plugin.ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';
import { createRouter, type ReleaseService } from './router/createRouter';
import { ReleaseServiceImpl } from './service/ReleaseService';

export const releaseHistoryPlugin = createBackendPlugin({
  pluginId: 'release-history',
  register(env) {
    env.registerInit({
      deps: {
        httpRouter: coreServices.httpRouter,
        logger: coreServices.logger,
        lifecycle: coreServices.lifecycle,
      },
      async init({ httpRouter, logger, lifecycle }) {
        const releaseService: ReleaseService = new ReleaseServiceImpl();
        const router = await createRouter({ logger, releaseService });

        httpRouter.use(router);

        lifecycle.addStartupHook(async () => {
          logger.info('Release History plugin initialization is complete');
        });

        lifecycle.addShutdownHook(async () => {
          await releaseService.stop?.();
        });
      },
    });
  },
});
~~~

Trong ví dụ, `stop` là phương thức tùy chọn minh họa nếu service giữ tài nguyên nền. Nếu service chỉ thực hiện request stateless, không cần thêm shutdown hook giả.

Với plugin ID `release-history`, router được mount dưới prefix:

~~~text
/api/release-history
~~~

Các URL:

~~~text
GET /api/release-history/health
GET /api/release-history/releases
~~~

Không thêm lại prefix `/api/release-history` bên trong router. Dùng `coreServices.httpRouter` để giữ cơ chế authentication, middleware và route registration chuẩn của Backstage.

## 8. Authentication và router test

HTTP Router service bảo vệ endpoint bằng authentication mặc định. Test backend harness cung cấp mock services để route có thể được gọi trong môi trường test. Trong production, request vẫn phải có Backstage credentials hợp lệ.

Nếu endpoint chỉ dùng cho health probe không có token, chỉ mở đúng route health bằng auth policy:

~~~ts
httpRouter.addAuthPolicy({
  path: '/health',
  allow: 'unauthenticated',
});
~~~

Không mở unauthenticated cho `/releases` hoặc route chứa dữ liệu nội bộ. Authentication xác nhận danh tính request; authorization vẫn cần kiểm tra khi user chỉ được phép xem release của team hoặc component mà họ sở hữu.

## 9. Kiểm thử router bằng startTestBackend và supertest

Package `@backstage/backend-test-utils` cung cấp `startTestBackend`. Hàm này khởi động một backend test harness, cung cấp mock core services và trả về HTTP server. Kết hợp server với `supertest` để test route thật qua HTTP.

Ví dụ test endpoint của plugin có implementation service mặc định không gọi hệ thống bên ngoài:

~~~ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import request from 'supertest';
import { releaseHistoryPlugin } from '../plugin';

describe('releaseHistoryPlugin router', () => {
  it('serves the releases endpoint', async () => {
    const mockLogger = mockServices.logger.mock();
    const { server } = await startTestBackend({
      features: [
        releaseHistoryPlugin(),
        mockLogger.factory,
      ],
    });

    const response = await request(server)
      .get('/api/release-history/releases');

    expect(response.status).toBe(200);
    expect(response.body).toHaveProperty('items');
  });
});
~~~

Ví dụ trên giả định plugin được cấu hình để trả danh sách rỗng nếu chưa có dữ liệu. Nếu plugin cần service phụ thuộc, hãy inject fake implementation qua service factory hoặc extension point. Không để test vô tình gọi API production.

### 9.1. Mock service dependency

`mockServices` cung cấp mock factory cho các core service. Ví dụ:

~~~ts
const mockLogger = mockServices.logger.mock();
const mockConfig = mockServices.rootConfig.factory({
  data: {
    releaseHistory: {
      pageSize: 20,
    },
  },
});

const { server } = await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    mockLogger.factory,
    mockConfig,
  ],
});
~~~

Có thể override method cụ thể trong mock service để kiểm tra plugin gọi service đúng tham số. Với dependency nghiệp vụ do plugin tự định nghĩa, tạo service reference/factory hoặc extension point để test có thể thay implementation.

### 9.2. Test router trực tiếp

Khi muốn test handler nhanh mà không cần toàn backend:

~~~ts
import express from 'express';
import { mockServices } from '@backstage/backend-test-utils';
import request from 'supertest';
import { createRouter } from './createRouter';

describe('createRouter', () => {
  it('returns releases from the service', async () => {
    const logger = mockServices.logger.mock();
    const router = await createRouter({
      logger,
      releaseService: {
        async listReleases() {
          return [
            {
              id: 'rel-001',
              component: 'payments-api',
              version: '1.8.0',
              environment: 'production',
            },
          ];
        },
      },
    });

    const app = express();
    app.use(router);

    const response = await request(app).get('/releases');

    expect(response.status).toBe(200);
    expect(response.body.items).toHaveLength(1);
    expect(response.body.items[0].component).toBe('payments-api');
  });
});
~~~

Trong code test thật, khởi tạo `mockLogger` bằng logger mock của dự án hoặc một logger test đơn giản có đủ method được router sử dụng. Test trực tiếp router phù hợp với handler/response; test backend harness vẫn cần thiết để xác minh route prefix, auth middleware, service injection và đăng ký plugin.

## 10. Test lifecycle hook

Lifecycle cần test ở hai cấp:

1. Unit test kiểm tra plugin đã đăng ký callback cleanup và callback thực hiện đúng hành động.
2. Integration/smoke test chạy backend process, gửi SIGTERM và xác nhận log/resource được dọn trước khi process kết thúc.

Ví dụ unit test capture callback:

~~~ts
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import { releaseHistoryPlugin } from './plugin';

describe('releaseHistoryPlugin lifecycle', () => {
  it('registers a shutdown hook', async () => {
    const hooks: Array<() => void | Promise<void>> = [];
    const lifecycle = mockServices.lifecycle.mock({
      addShutdownHook: hook => {
        hooks.push(hook);
      },
    });

    await startTestBackend({
      features: [
        releaseHistoryPlugin(),
        lifecycle,
      ],
    });

    expect(hooks).toHaveLength(1);
  });
});
~~~

Đây là kiểm tra việc đăng ký callback. Để xác minh logic cleanup, gọi callback đã capture trong unit test riêng hoặc dùng worker/service giả lập để xác nhận `stop` được gọi. Test process-level cần chạy backend trong tiến trình test riêng, gửi SIGTERM và quan sát kết quả; không nên giả lập SIGTERM trong cùng Jest process vì có thể dừng cả test runner.

### 10.1. Test startup hook

Nếu plugin đăng ký startup hook như ví dụ router ở trên, có thể dùng mock logger để xác minh hook chạy sau init:

~~~ts
const mockLogger = mockServices.logger.mock();

await startTestBackend({
  features: [
    releaseHistoryPlugin(),
    mockLogger.factory,
  ],
});

expect(mockLogger.info).toHaveBeenCalledWith(
  'Release History plugin initialization is complete',
);
~~~

Thông điệp và số lần gọi phải khớp implementation thực tế. Không kiểm tra thứ tự khởi tạo giữa các plugin độc lập trừ khi có hợp đồng dependency cụ thể.

## 11. Kiểm thử HTTP lỗi và validation

Một router production cần kiểm tra cả response thành công lẫn lỗi:

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| Request hợp lệ | HTTP 200 và schema đúng |
| Query param thiếu/sai | HTTP 400 với thông báo an toàn |
| Không tìm thấy release | HTTP 404 nếu nghiệp vụ định nghĩa resource not found |
| User chưa xác thực | HTTP 401 |
| User không đủ quyền | HTTP 403 |
| Upstream timeout | HTTP 502/503 tùy contract của plugin |
| Upstream lỗi không dự kiến | HTTP 500, không lộ stack trace/secret |
| Method không hỗ trợ | HTTP 404/405 theo router contract |

Không trả nguyên văn exception nội bộ hoặc response có token từ upstream về frontend. Log đầy đủ ở server theo chính sách redaction; response chỉ chứa mã lỗi và thông tin đủ để người dùng xử lý.

### 11.1. Kiểm thử lỗi upstream bằng MSW

Nếu `ReleaseService` gọi API bên ngoài, dùng MSW để chặn HTTP request:

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const worker = setupServer();
registerMswTestHooks(worker);

it('handles upstream service failure', async () => {
  worker.use(
    http.get('https://releases.example.test/api/releases', () =>
      HttpResponse.json(
        { message: 'upstream unavailable' },
        { status: 503 },
      ),
    ),
  );

  // Gọi router/backend như test thông thường.
  // Xác minh status và response contract của plugin.
});
~~~

MSW hooks của Backstage thiết lập và dọn mock server theo lifecycle của Jest. Chế độ reject request không khớp mock rule giúp test không vô tình gọi ra Internet hoặc môi trường production.

### 11.2. Test request validation

Nếu route nhận `environment`:

~~~ts
router.get('/releases', async (req, res, next) => {
  const environment = req.query.environment;

  if (
    typeof environment !== 'string' ||
    !['development', 'staging', 'production'].includes(environment)
  ) {
    res.status(400).json({
      error: 'Invalid environment',
    });
    return;
  }

  try {
    const items = await releaseService.listReleases({ environment });
    res.status(200).json({ items });
  } catch (error) {
    next(error);
  }
});
~~~

Test:

~~~ts
const response = await request(app)
  .get('/releases')
  .query({ environment: 'unknown' });

expect(response.status).toBe(400);
expect(response.body).toEqual({ error: 'Invalid environment' });
~~~

Validate input ở biên router trước khi gọi service. Nếu có nhiều route dùng chung schema, đưa validation vào helper hoặc schema validator để tránh logic không nhất quán.

## 12. Quản lý test server và tài nguyên

`startTestBackend` tạo backend harness và HTTP server phục vụ test. Dùng harness để kiểm tra integration của plugin; router unit test có thể tạo Express app riêng để chạy nhanh.

Khi test tạo worker, interval hoặc external connection:

- Dùng mock service để không mở kết nối thật.
- Nếu test cần chạy worker thật, phải có cách dừng worker trong test cleanup.
- Không để timer hoặc listener sống qua test suite.
- Không dùng port cố định nếu không cần; server test có thể bind port động.
- Không chia sẻ cùng một backend test server giữa các test có state mutable.
- Reset MSW handlers và mock state giữa các test.

Nếu test tạo database, dùng `TestDatabases` của backend test utils hoặc database fixture riêng. Dọn database sau test và không dùng database production/shared để chạy destructive test.

## 13. Quan sát lifecycle và router trong production

Nên ghi log có cấu trúc tại các điểm:

- Plugin bắt đầu init và hoàn tất init.
- Worker bắt đầu chạy và số worker active.
- Startup hook hoàn tất.
- Shutdown signal nhận được.
- Readiness chuyển unhealthy.
- Worker ngừng nhận job mới.
- Số job đang drain và thời gian drain.
- Shutdown hook thành công/thất bại.
- Router status code, latency và upstream failure.

Không log authorization header, access token, secret hoặc toàn bộ request body có dữ liệu nhạy cảm.

Một số tín hiệu vận hành:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Startup duration | Thời gian init plugin và backend |
| Startup failure count | Số lần plugin không khởi tạo được |
| Shutdown hook duration | Thời gian cleanup |
| Shutdown hook failure count | Số callback cleanup thất bại |
| Active worker/jobs | Công việc còn chạy khi shutdown |
| Router request count | Lưu lượng theo route/status |
| Router latency | Thời gian phản hồi |
| Upstream error/timeout | Độ ổn định dịch vụ phụ thuộc |
| Readiness/liveness status | Tình trạng instance trong orchestrator |

## 14. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Backend không chuyển sang ready | Plugin init bị treo hoặc dependency không resolve | Xem startup log, timeout và dependency graph |
| Plugin không chạy startup hook | Hook chưa được đăng ký trong init hoặc init thất bại | Kiểm tra `registerInit` và startup result |
| Worker vẫn chạy sau shutdown | Thiếu shutdown hook hoặc callback không dừng worker | Đăng ký hook ngay sau khi tạo worker và test cleanup |
| Shutdown kéo dài | Drain không có timeout hoặc API ngoài bị treo | Đặt timeout, cancellation và giới hạn thời gian drain |
| Readiness không chuyển 503 khi dừng | Health service/version/config khác kỳ vọng | Kiểm tra Backstage version và Root Health Service |
| Container bị kill trước cleanup | `terminationGracePeriodSeconds` quá ngắn | Tăng grace period hoặc rút ngắn shutdown delay |
| Router trả 404 | Sai plugin ID prefix hoặc router chưa mount | Kiểm tra `httpRouter.use` và URL `/api/<pluginId>` |
| Router trả 401 | Request thiếu Backstage credentials | Kiểm tra HTTP auth và test auth fixture |
| Router trả 403 | Authorization từ chối user | Kiểm tra permission policy và ownership context |
| Router trả 500 | Handler throw hoặc upstream response không được xử lý | Xem server log, map lỗi và response contract |
| Test treo sau khi chạy | Timer, listener hoặc server chưa được dọn | Kiểm tra lifecycle cleanup và test hooks |
| Test gọi API thật | Thiếu MSW handler hoặc request chưa bị chặn | Dùng `registerMswTestHooks` và reject unmatched requests |
| Test khác nhau giữa local/CI | Database engine hoặc concurrency khác nhau | Chạy `TestDatabases` theo các engine được hỗ trợ |
| Test route pass nhưng plugin production lỗi | Chỉ test router riêng, chưa test backend wiring | Bổ sung `startTestBackend` integration test |

### Quy trình chẩn đoán

1. Đọc startup result và log của backend.
2. Xác định plugin init đã hoàn tất chưa.
3. Kiểm tra startup/shutdown hook có được đăng ký đúng scope không.
4. Kiểm tra health endpoint readiness và liveness.
5. Xác nhận URL router có prefix đúng plugin ID.
6. Test route bằng `supertest` trong router unit test.
7. Test lại qua `startTestBackend` để kiểm tra wiring và middleware.
8. Mock API ngoài bằng MSW và xác minh error mapping.
9. Chạy process-level shutdown test để kiểm tra drain và cleanup.

## 15. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có plugin `release-history` cung cấp API đọc danh sách release và một worker đồng bộ trạng thái từ CI/CD mỗi phút. Khi deploy phiên bản mới, Pod nhận SIGTERM nhưng đôi lúc worker vẫn ghi dữ liệu sau khi process bắt đầu shutdown. Router cũng chưa có test cho trường hợp upstream timeout.

**Yêu cầu:**

1. Tách router factory, service và plugin registration.
2. Inject `coreServices.lifecycle`, logger và HTTP router.
3. Đăng ký route `/health` và `/releases`.
4. Khởi động worker trong init và đăng ký shutdown hook.
5. Khi shutdown, ngừng nhận job mới, drain job đang chạy và đóng client.
6. Bảo đảm shutdown callback idempotent và có timeout.
7. Phân biệt plugin lifecycle với root lifecycle.
8. Kiểm tra readiness/liveness endpoint của backend.
9. Cấu hình `serverShutdownDelay` và Kubernetes termination grace period phù hợp.
10. Viết router test bằng Express + supertest.
11. Viết integration test bằng `startTestBackend`.
12. Mock HTTP upstream bằng MSW và test response 200, 400, 401, 403, 503.
13. Capture shutdown hook trong unit test và xác minh worker stop được gọi.
14. Thực hiện process-level smoke test gửi SIGTERM và kiểm tra log drain.

**Tiêu chí hoàn thành:** Router trả đúng response contract; test không gọi hệ thống thật; worker không nhận việc mới khi shutdown; công việc đang chạy được drain trong giới hạn; readiness chuyển unhealthy trước khi instance dừng; backend hoàn tất cleanup trong grace period.

## 16. Checklist trước production

- [ ] Plugin init chỉ chứa công việc cần hoàn tất trước khi phục vụ.
- [ ] Startup hook chỉ dùng cho công việc cần chạy sau init.
- [ ] Plugin dùng `coreServices.lifecycle` cho cleanup của chính plugin.
- [ ] Root service dùng `coreServices.rootLifecycle` khi cần điều phối toàn backend.
- [ ] Worker/timer/consumer có shutdown hook.
- [ ] Shutdown callback idempotent, có timeout và log.
- [ ] Worker ngừng nhận việc mới trước khi drain.
- [ ] Readiness và liveness được cấu hình đúng mục đích.
- [ ] `serverShutdownDelay` phù hợp với ingress/load balancer.
- [ ] Orchestrator grace period đủ cho traffic drain và cleanup.
- [ ] Router được mount qua `coreServices.httpRouter`.
- [ ] Route không tự lặp prefix `/api/<pluginId>`.
- [ ] Authentication mặc định được giữ; public health chỉ mở đúng route nếu cần.
- [ ] Router có validation và error mapping.
- [ ] Có router unit test bằng supertest.
- [ ] Có backend integration test bằng `startTestBackend`.
- [ ] HTTP ngoài được mock bằng MSW và request unmatched bị chặn.
- [ ] Test cleanup không để server, timer hoặc listener tồn tại.
- [ ] Có process-level smoke test cho SIGTERM/shutdown.
- [ ] Log và metrics đủ để điều tra startup, router và shutdown.

## 17. Ghi nhớ

`init` khởi tạo plugin và đăng ký resource cần thiết; `addStartupHook` chạy sau khi plugin hoặc backend đã khởi tạo; `addShutdownHook` dọn dẹp tài nguyên của plugin; `addBeforeShutdownHook` thuộc root lifecycle và phù hợp với hành động cần thực hiện ngay khi backend bắt đầu dừng. Plugin thường dùng `coreServices.lifecycle`, còn root service dùng `coreServices.rootLifecycle`. Root Health Service cung cấp readiness/liveness để orchestrator quản lý traffic. Router nên được tách thành factory, mount qua HTTP Router service và kiểm thử ở cả hai mức: unit test bằng Express/supertest và integration test bằng `startTestBackend`. Với DEVOPS_BACKSTAGE, quản lý worker có thể dừng, graceful shutdown và test error path giúp các backend integration hoạt động ổn định qua mỗi lần deploy.

## Tài liệu tham khảo

- [Backstage — Lifecycle Service](https://backstage.io/docs/backend-system/core-services/lifecycle/)
- [Backstage — Root Lifecycle Service](https://backstage.io/docs/backend-system/core-services/root-lifecycle/)
- [Backstage — Root Health Service](https://backstage.io/docs/backend-system/core-services/root-health/)
- [Backstage — Root HTTP Router Service](https://backstage.io/docs/backend-system/core-services/root-http-router/)
- [Backstage — HTTP Router Service](https://backstage.io/docs/backend-system/core-services/http-router/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Backend Plugins](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — Plugin Modules](https://backstage.io/docs/backend-system/architecture/modules/)
- [Backstage — Monitoring your deployment](https://backstage.io/docs/golden-path/deployment/monitoring/)
