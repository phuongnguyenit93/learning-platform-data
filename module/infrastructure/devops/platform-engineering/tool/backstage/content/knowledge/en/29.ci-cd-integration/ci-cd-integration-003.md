# Chạy kiểm thử theo package và kiểm thử tích hợp cần thiết

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Tích hợp CI/CD  
> **Mục tiêu:** Thiết kế quy trình kiểm thử phù hợp với cấu trúc Yarn workspaces của Backstage. Bài học hướng dẫn chạy test theo package và phạm vi thay đổi, chọn đúng kiểm thử đơn vị/tích hợp/E2E, kiểm thử database và dịch vụ ngoài, rồi kết nối các bước này vào CI để phát hiện lỗi trước khi merge và phát hành portal.

## 1. Vì sao cần kiểm thử theo package?

Backstage thường được tổ chức thành một monorepo gồm frontend app, backend app, plugin, backend module, thư viện dùng chung và các package cấu hình. Một thay đổi nhỏ trong một plugin có thể ảnh hưởng tới package khác thông qua dependency, extension point hoặc service contract.

Chạy toàn bộ test sau mỗi lần sửa một file làm chậm vòng phản hồi. Chỉ chạy một test file lại có thể bỏ sót lỗi ở package phụ thuộc hoặc integration boundary. Cần chọn phạm vi test theo mức độ rủi ro:

- Khi đang phát triển một hàm hoặc component, chạy test liên quan trực tiếp.
- Khi thay đổi một package, chạy toàn bộ test của package đó.
- Khi thay đổi public API, extension point hoặc dependency dùng chung, kiểm tra các package consumer bị ảnh hưởng.
- Trước khi merge, chạy pipeline CI có lint, type-check, test, build và kiểm tra cấu hình.
- Trước release hoặc khi thay đổi database/auth/network, chạy thêm integration và E2E cần thiết.

Backstage CLI có lệnh **repo test** để điều phối test trong monorepo và **package test** để chạy test theo cấu hình của một package. Dùng đúng lệnh giúp thống nhất Jest setup, test discovery và hành vi watch/CI giữa các package.

## 2. Phân biệt các tầng kiểm thử

Không phải mọi test đều cần khởi động toàn bộ Backstage backend hoặc gọi hệ thống thật. Chọn tầng kiểm thử theo hợp đồng cần xác minh:

| Tầng | Phạm vi | Dùng để xác minh | Chi phí |
| --- | --- | --- | --- |
| Unit test | Một hàm, class hoặc component | Logic, nhánh lỗi, mapping, validation | Thấp |
| Package test | Toàn bộ test trong một package | Hành vi nội bộ package và regression cục bộ | Thấp đến vừa |
| Integration test | Nhiều thành phần qua interface thật | Router + service, migration + database, plugin + core service | Vừa |
| Contract test | Producer/consumer của API hoặc schema | Request/response, compatibility, OpenAPI | Vừa |
| End-to-end test | Portal chạy như người dùng thực tế | Sign-in, navigation, plugin interaction, workflow xuyên hệ thống | Cao |
| Smoke test sau deploy | Instance đã triển khai | Readiness, route chính, kết nối phụ thuộc | Thấp nhưng cần môi trường |

Một test có chữ integration trong tên không nhất thiết phải khởi động production-like environment. Ví dụ dùng startTestBackend với mock service là integration test cho backend plugin vì nó chạy qua backend harness, HTTP router và request thực. Test database với PostgreSQL thật kiểm tra thêm dialect, migration và transaction.

## 3. Xác định package và dependency trước khi chạy test

Trong Backstage monorepo, package thường có tên như:

~~~text
packages/
  app/
  backend/
plugins/
  catalog/
    package.json
  catalog-backend/
    package.json
  catalog-backend-module-example/
    package.json
  example-plugin/
    package.json
~~~

Tên workspace thực tế được khai báo trong package.json của package. Không suy ra tên workspace chỉ từ tên folder; hãy đọc field name.

Ví dụ:

~~~json
{
  "name": "@internal/plugin-catalog-backend-module-metadata-rules",
  "scripts": {
    "test": "backstage-cli package test",
    "lint": "backstage-cli package lint",
    "build": "backstage-cli package build"
  }
}
~~~

Một thay đổi trong plugin-catalog-backend-module-metadata-rules có thể ảnh hưởng tới package backend đang cài module, package node chứa extension point và các package dùng chung model. Khi sửa public API, kiểm tra consumer và compatibility, không chỉ test package tạo ra API đó.

## 4. Chuẩn hóa test script cho package

Backstage CLI cung cấp cấu hình Jest mặc định cho package. Test file thường đặt trong src và dùng infix .test.; ví dụ ComponentMetadataProcessor.test.ts.

Ví dụ package script:

~~~json
{
  "scripts": {
    "test": "backstage-cli package test",
    "test:watch": "backstage-cli package test --watch",
    "lint": "backstage-cli package lint",
    "build": "backstage-cli package build"
  }
}
~~~

Ở root package.json, script test thường trỏ tới backstage-cli repo test:

~~~json
{
  "scripts": {
    "test": "backstage-cli repo test"
  }
}
~~~

Khi mọi package tuân theo convention này, root CLI có thể gom các package có test script vào grouped configuration để điều phối test. Tránh tự tạo nhiều Jest config không cần thiết cho từng package vì sẽ làm khác biệt môi trường chạy giữa local và CI.

Nếu repository dùng test runner hoặc script riêng, giữ nguyên convention của repository và xác minh lệnh từ package.json thực tế trước khi đưa vào pipeline.

## 5. Chạy một test file trong lúc phát triển

Khi đang sửa một test hoặc một hành vi cụ thể, truyền đường dẫn test file cho repo test:

~~~bash
yarn backstage-cli repo test plugins/catalog-backend-module-metadata-rules/src/ComponentMetadataProcessor.test.ts
~~~

Có thể truyền các tùy chọn Jest sau lệnh:

~~~bash
yarn backstage-cli repo test plugins/catalog-backend-module-metadata-rules/src/ComponentMetadataProcessor.test.ts --runInBand
~~~

runInBand hữu ích khi cần chẩn đoán lỗi phụ thuộc thứ tự hoặc giới hạn tài nguyên. Không nên bật mặc định cho toàn bộ suite nếu test có thể chạy song song an toàn.

Một số lưu ý:

- Chạy từ repository root để CLI tìm đúng workspace configuration.
- Dùng path tương đối với root để lệnh dễ dùng trong CI.
- Không đặt test trong thư mục build output.
- Tên test nên mô tả hành vi cần xác minh.
- Nếu test phụ thuộc thời gian, random hoặc trạng thái toàn cục, sửa nguyên nhân thay vì chỉ chạy lại cho đến khi pass.

## 6. Chạy toàn bộ test của một package

Có hai cách thường dùng, tùy package script và Yarn version:

~~~bash
# Từ repository root, gọi script test của workspace
yarn workspace @internal/plugin-catalog-backend-module-metadata-rules test

# Hoặc vào thư mục package và chạy CLI package test
cd plugins/catalog-backend-module-metadata-rules
yarn backstage-cli package test
~~~

Lệnh package test dùng cấu hình Jest mặc định của Backstage CLI và forward các option không nhận diện sang Jest. NODE_ENV được đặt thành test trong lúc chạy.

Ví dụ chạy không watch:

~~~bash
yarn workspace @internal/plugin-catalog-backend-module-metadata-rules test --runInBand
~~~

Nếu package không khai báo test script, dùng trực tiếp yarn backstage-cli package test trong workspace hoặc bổ sung script theo convention dự án. Tên workspace trong lệnh phải khớp field name của package.

## 7. Chạy các package bị ảnh hưởng trong monorepo

repo test hỗ trợ --since <ref> để chỉ chạy test ở các package thay đổi kể từ Git ref:

~~~bash
yarn backstage-cli repo test --since origin/main
~~~

Lệnh này hữu ích trong pull request khi CI đã fetch ref cần so sánh. Cần bảo đảm origin/main tồn tại trong checkout và trỏ tới base branch đúng của PR. Với shallow checkout, pipeline có thể phải fetch thêm history hoặc base ref.

Có thể dùng success cache để bỏ qua package không đổi đã test thành công ở lần chạy trước:

~~~bash
yarn backstage-cli repo test --since origin/main --success-cache
~~~

Cache mặc định của CLI nằm trong node_modules/.cache/backstage-cli. Có thể chọn thư mục khác:

~~~bash
yarn backstage-cli repo test --success-cache --success-cache-dir .cache/backstage-tests
~~~

Không dùng success cache như bằng chứng test đã chạy nếu cache key không phản ánh đầy đủ input liên quan. Khi thay Node version, lockfile, Jest config, shared test setup hoặc biến môi trường, cân nhắc xóa cache hay chạy full suite.

## 8. Phân biệt changed package và impacted package

Package có file thay đổi chưa chắc là toàn bộ phạm vi bị ảnh hưởng. Ví dụ:

- Sửa implementation riêng trong một backend plugin thường ảnh hưởng trực tiếp package đó.
- Sửa type/interface trong package -node có thể ảnh hưởng nhiều plugin và backend module đang import nó.
- Sửa shared config, test helper hoặc entity model có thể ảnh hưởng rộng hơn danh sách file thay đổi.
- Sửa package app có thể ảnh hưởng build frontend và E2E của portal.

Dùng --since để giảm phạm vi ban đầu, sau đó bổ sung test cho các consumer hoặc boundary có liên quan. Với thay đổi public API, hãy test producer và ít nhất một consumer thực tế.

| Loại thay đổi | Phạm vi test khuyến nghị |
| --- | --- |
| Private helper không export | Test file và package sở hữu helper |
| Backend route nội bộ | Package backend plugin + integration HTTP test |
| Public service interface | Package cung cấp interface + package consumer |
| Database migration | Unit test service + database integration test trên dialect production |
| Config schema | Config validation + plugin initialization test |
| Permission policy | Permission unit test + endpoint integration test 401/403/allow |
| Frontend route hoặc page | Package frontend + build + E2E route chính |
| Shared Backstage API package | Package thay đổi + các consumer được chọn + full type check |

## 9. Unit test và package test cần xác minh điều gì?

Unit test nên tập trung vào logic thuần, không dựng hạ tầng không cần thiết. Ví dụ một hàm ánh xạ trạng thái CI/CD:

~~~typescript
type ExternalBuildStatus =
  | 'queued'
  | 'in_progress'
  | 'completed';

type PortalBuildStatus =
  | 'pending'
  | 'running'
  | 'succeeded'
  | 'failed';

export function mapBuildStatus(
  status: ExternalBuildStatus,
  conclusion?: 'success' | 'failure' | 'cancelled',
): PortalBuildStatus {
  if (status === 'queued') {
    return 'pending';
  }

  if (status === 'in_progress') {
    return 'running';
  }

  if (conclusion === 'success') {
    return 'succeeded';
  }

  return 'failed';
}
~~~

Test các trường hợp thành công và biên:

~~~typescript
describe('mapBuildStatus', () => {
  it('maps a queued build to pending', () => {
    expect(mapBuildStatus('queued')).toBe('pending');
  });

  it('maps an active build to running', () => {
    expect(mapBuildStatus('in_progress')).toBe('running');
  });

  it('maps a completed successful build to succeeded', () => {
    expect(mapBuildStatus('completed', 'success')).toBe('succeeded');
  });

  it('maps a failed or cancelled completion to failed', () => {
    expect(mapBuildStatus('completed', 'cancelled')).toBe('failed');
  });
});
~~~

Trong ví dụ thực tế, nếu cần phân biệt cancelled với failed thì bổ sung trạng thái domain riêng thay vì gộp hai trạng thái. Test cần phản ánh contract của sản phẩm.

Package test nên bao phủ:

- Hành vi public export.
- Input hợp lệ và không hợp lệ.
- Lỗi từ dependency.
- Giá trị mặc định và cấu hình.
- Quy tắc idempotency/retry nếu package xử lý event.
- Serialization và mapping response.
- Regression cho lỗi đã từng xảy ra.

Không viết test chỉ lặp lại implementation từng dòng; kiểm tra kết quả có ý nghĩa với caller.

## 10. Integration test backend plugin bằng test backend harness

Với backend plugin New Backend System, @backstage/backend-test-utils cung cấp startTestBackend. Hàm này khởi động backend harness cùng mock core services, nhận plugin/module cần kiểm thử và trả HTTP server để Supertest gọi route.

~~~typescript
import {
  mockServices,
  startTestBackend,
} from '@backstage/backend-test-utils';
import request from 'supertest';

import { deploymentPlugin } from './plugin';

describe('deployment plugin integration', () => {
  it('serves the deployment health route', async () => {
    const { server } = await startTestBackend({
      features: [
        deploymentPlugin(),
        mockServices.logger.factory(),
      ],
    });

    const response = await request(server)
      .get('/api/deployment/health');

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ status: 'ok' });
  });
});
~~~

Đây là test tích hợp vì request đi qua backend harness, plugin registration, HTTP router và handler. Mock service giúp kiểm soát dependency mà không cần chạy toàn bộ hệ thống ngoài.

Dùng mockServices.<service>.mock() khi cần assert lời gọi hoặc cung cấp implementation giả. Dùng .factory() khi chỉ cần một mock service mặc định. Nếu plugin có extension point hoặc module registration, thêm module đó vào features để xác minh wiring.

## 11. Kiểm thử với service giả và service thật

Chọn mock hay real service dựa trên câu hỏi cần kiểm tra:

| Dependency | Dùng mock/fake khi | Dùng service thật khi |
| --- | --- | --- |
| Logger | Kiểm tra message/context được ghi | Ít khi cần trong test plugin |
| Config | Kiểm tra nhánh cấu hình khác nhau | Kiểm tra config schema và merge config |
| Database | Test logic không phụ thuộc dialect | Test query, migration, transaction và constraint |
| HTTP client/upstream | Kiểm tra mapping lỗi/response | Kiểm tra integration trong môi trường sandbox |
| Permission service | Kiểm tra allow/deny branch | Test wiring và policy integration |
| Scheduler | Kiểm tra task registration/callback | Test phối hợp scheduler với nhiều instance |
| Catalog API | Kiểm tra service xử lý entity | Test query/permission trên backend harness |

Mock service không chứng minh database migration chạy được hoặc HTTP contract tương thích với upstream. Ngược lại, test dùng real database cho mọi nhánh input thường chậm và khó chẩn đoán.

Một bộ test tốt dùng nhiều tầng: unit test với fake, integration test với service phù hợp và một số contract/smoke test với dependency thật trong môi trường cô lập.

## 12. Kiểm thử lời gọi HTTP tới hệ thống bên ngoài bằng MSW

Plugin Backstage thường gọi GitHub, GitLab, Kubernetes, Argo CD hoặc hệ thống nội bộ. Không để test gọi Internet hoặc production API thật. Dùng Mock Service Worker (MSW) để chặn HTTP request ở network boundary, trong khi giữ HTTP client thật của plugin.

~~~typescript
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const worker = setupServer();

registerMswTestHooks(worker);

describe('CI provider client', () => {
  it('reads a workflow run from the provider', async () => {
    worker.use(
      http.get(
        'https://ci.example.com/api/runs/42',
        ({ request }) => {
          expect(request.headers.get('authorization'))
            .toBe('Bearer test-token');

          return HttpResponse.json({
            id: 42,
            status: 'completed',
            conclusion: 'success',
          });
        },
      ),
    );

    const result = await ciProvider.getRun(42);

    expect(result.status).toBe('succeeded');
  });
});
~~~

registerMswTestHooks thiết lập và dọn MSW theo vòng đời Jest; cấu hình của Backstage có thể từ chối request không khớp handler. Điều này ngăn test vô tình gọi API thật khi thiếu mock.

Hãy viết handler cho các trường hợp:

- 200 với payload hợp lệ.
- 401/403 khi credential sai hoặc thiếu quyền.
- 404 khi resource không tồn tại.
- 429 với Retry-After.
- 5xx và timeout.
- Payload sai schema hoặc thiếu field.
- Pagination, event trùng và response đến trễ.

Không mock method nội bộ của HTTP client nếu mục tiêu là kiểm tra request thực tế, header, URL và response parsing.

## 13. Database integration test với TestDatabases

@backstage/backend-test-utils cung cấp TestDatabases để chạy test trên database engine thực, thường dùng Testcontainers/Docker. Cùng một test có thể chạy trên SQLite, PostgreSQL hoặc MySQL nếu plugin tuyên bố hỗ trợ các dialect đó.

~~~typescript
import {
  TestDatabases,
  type TestDatabaseId,
} from '@backstage/backend-test-utils';

describe('DeploymentStore', () => {
  const databases = TestDatabases.create({
    ids: ['SQLITE_3', 'POSTGRES_18'],
  });

  async function createSubject(databaseId: TestDatabaseId) {
    const knex = await databases.init(databaseId);
    const store = new DeploymentStore({ database: knex });

    await store.runMigrations();

    return { knex, store };
  }

  it.each(databases.eachSupportedId())(
    'persists a request on %s',
    async databaseId => {
      const { store } = await createSubject(databaseId);

      await store.create({
        id: 'deployment-42',
        componentRef: 'component:default/payments-api',
        environment: 'staging',
      });

      await expect(store.get('deployment-42'))
        .resolves.toMatchObject({
          id: 'deployment-42',
          environment: 'staging',
        });
    },
  );
});
~~~

Các database ID trong ví dụ chỉ là minh họa; chọn đúng các ID mà phiên bản Backstage và package đang hỗ trợ. Tạo một TestDatabases instance trong mỗi test file/describe scope theo hướng dẫn API; không khởi tạo container vật lý riêng cho từng test case nếu có thể tái sử dụng database instance.

Khi chạy local, test database thường chỉ dùng SQLite để phản hồi nhanh. Khi CI được đặt, TestDatabases có thể chạy tất cả engine đã khai báo. Testcontainers cần Docker hoặc runtime container tương thích.

## 14. Chạy integration test với database do CI cấp

Nếu CI không cho phép Docker/Testcontainers, TestDatabases hỗ trợ connection string từ environment variables. Các tên được tài liệu Backstage công bố gồm:

~~~bash
BACKSTAGE_TEST_DATABASE_POSTGRES17_CONNECTION_STRING
BACKSTAGE_TEST_DATABASE_POSTGRES13_CONNECTION_STRING
BACKSTAGE_TEST_DATABASE_MYSQL8_CONNECTION_STRING
~~~

Tên engine và phiên bản phải khớp với phiên bản package đang dùng. Có thể cung cấp database service riêng cho job CI, sau đó truyền connection string qua secret/environment của runner.

Chỉ dùng database test chuyên dụng, có thể xóa và không chứa dữ liệu thật. Không áp dụng cấu hình giảm durability hoặc tắt fsync lên database dùng chung hay production. Nếu CI dùng PostgreSQL service riêng, việc tối ưu durability chỉ được thực hiện theo hướng dẫn Backstage và chỉ trên instance disposable dành riêng cho test.

Sau mỗi test, dọn record/schema/container theo API quản lý của test harness. Không để test phụ thuộc thứ tự chạy hoặc dữ liệu còn lại từ job trước.

## 15. Kiểm thử module và service factory

Backend module có thể đăng ký service factory hoặc mở rộng plugin qua extension point. Unit test cho function đơn lẻ không xác minh được module có đăng ký đúng dependency và factory hay không.

Dùng startTestBackend để khởi động feature set có plugin và module; dùng ServiceFactoryTester khi chỉ cần kiểm tra service factory trong context cô lập:

~~~typescript
import {
  mockServices,
  ServiceFactoryTester,
} from '@backstage/backend-test-utils';

import { deploymentSummaryServiceFactory } from './deploymentSummaryService';

describe('deploymentSummaryServiceFactory', () => {
  it('reads the configured refresh interval', async () => {
    const tester = ServiceFactoryTester.from(
      deploymentSummaryServiceFactory,
      {
        dependencies: [
          mockServices.rootConfig.factory({
            data: {
              deployment: {
                refreshIntervalMinutes: 15,
              },
            },
          }),
        ],
      },
    );

    const service = await tester.get('deployment');

    expect(service.getRefreshIntervalMinutes()).toBe(15);
  });
});
~~~

Dùng test backend harness nếu cần kiểm tra plugin/module registration, extension point, HTTP router hoặc lifecycle. Dùng ServiceFactoryTester cho factory nhỏ để test dependency injection và kết quả khởi tạo mà không dựng HTTP server.

## 16. Frontend integration và end-to-end test

Frontend package có thể kiểm tra component/page bằng React Testing Library, mock API ở network boundary hoặc test router trong app test harness. Các test này nên xác minh hành vi người dùng:

- Component hiển thị đúng trạng thái loading/error/empty.
- Action bị disable khi user không có permission.
- Click link điều hướng tới route đúng.
- API response được render theo contract.
- Form validation chặn dữ liệu không hợp lệ.

E2E test dùng Playwright để chạy ứng dụng trong browser thật và xác minh luồng xuyên frontend/backend. Với Backstage app được tạo từ template, cấu hình Playwright có thể cung cấp script test:e2e:

~~~bash
yarn test:e2e
~~~

E2E nên tập trung vào luồng có giá trị cao như sign-in, Catalog navigation, tạo template, xem TechDocs hoặc gửi deployment request. Không biến mọi nhánh validation thành E2E vì sẽ làm suite chậm và khó ổn định.

Dùng test account, seed data và mock/sandbox integration. Không dùng tài khoản cá nhân hoặc credential production trong browser automation.

## 17. Kiểm tra lint, type và build cùng test

Test pass không có nghĩa package có thể build hoặc backend khởi động. CI của Backstage thường kiểm tra nhiều lớp:

~~~bash
# Lint toàn repository
yarn backstage-cli repo lint

# Type check đầy đủ, không dựa vào incremental cache
yarn tsc:full

# Test tất cả package
yarn backstage-cli repo test

# Phát hiện API deprecated
yarn backstage-cli repo list-deprecations

# Build toàn bộ package và backend bundle
yarn build:all

# Kiểm tra config mặc định và production
yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

tsc:full thực hiện type check nghiêm ngặt hơn lệnh incremental thông thường. build:all bắt lỗi đóng gói/import mà type check có thể không phát hiện.

Config check dùng --lax để cho phép environment variable chưa được resolve trong CI khi secret production không có mặt; --strict vẫn kiểm tra cấu trúc theo config schema. Cần truyền đủ config file mà production dùng.

Docker build có thể chạy sau build:all:

~~~bash
yarn build-image
~~~

Đây là bước có chi phí cao hơn; nhiều nhóm chạy ở nhánh chính hoặc release workflow thay vì mọi pull request.

## 18. Tổ chức CI pipeline theo lớp kiểm tra

Một pipeline pull request có thể chia thành các stage:

~~~mermaid
flowchart TD
  PR["Pull request"]
  Install["Install immutable dependencies"]
  Fast["Lint + type check + config check"]
  Unit["Package / changed-package tests"]
  Integration["Backend + DB + remote-service integration"]
  Build["Build all packages"]
  E2E["Selected Playwright E2E"]
  Gate{"All required checks pass?"}
  Merge["Allow merge"]
  Block["Block merge and report failures"]

  PR --> Install --> Fast --> Unit --> Integration --> Build --> E2E --> Gate
  Gate -->|Yes| Merge
  Gate -->|No| Block
~~~

Không nhất thiết chạy mọi test nặng trong mọi PR. Có thể thiết kế:

- **PR fast lane:** lint, type-check, changed package tests, config check.
- **PR integration lane:** integration tests cho package có thay đổi ở DB/auth/API/permission.
- **Main branch:** full repo tests, build all, image build.
- **Nightly/release:** full database matrix, E2E suite, smoke test và vulnerability scan.

Branch protection phải yêu cầu đúng các status check cần thiết. Một job bị skip vì path filter không được vô tình coi là đã xác minh nếu thay đổi đó vẫn ảnh hưởng consumer.

## 19. Ví dụ GitHub Actions cho Backstage

Workflow mẫu sau cài dependency một lần, chạy các kiểm tra bắt buộc trên pull request và nhánh chính. Điều chỉnh Node/Yarn theo package.json, .yarnrc.yml và phiên bản Backstage của repository.

~~~yaml
name: Backstage CI

on:
  pull_request:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    env:
      CI: 'true'
      NODE_OPTIONS: '--max-old-space-size=8192'

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: 24
          cache: yarn

      - name: Enable Corepack
        run: corepack enable

      - name: Install dependencies
        run: yarn install --immutable

      - name: Lint
        run: yarn backstage-cli repo lint

      - name: Type check
        run: yarn tsc:full

      - name: Check deprecated APIs
        run: yarn backstage-cli repo list-deprecations

      - name: Test
        run: yarn backstage-cli repo test

      - name: Build
        run: yarn build:all

      - name: Validate configuration
        run: yarn backstage-cli config:check --lax --strict --config app-config.yaml --config app-config.production.yaml
~~~

Các điểm cần lưu ý:

- CI=true làm test chạy không watch và chọn hành vi CI deterministic.
- NODE_OPTIONS tăng heap cho TypeScript và bundling trong monorepo lớn.
- yarn install --immutable bảo đảm lockfile không bị thay đổi ngầm trong CI.
- Cấu hình production cần có trong repository dưới dạng cấu trúc không chứa secret; giá trị secret vẫn được resolve từ environment.
- Thêm Docker build sau build:all nếu muốn kiểm tra image trong PR.
- Thêm test:e2e trong job riêng nếu workflow có browser dependencies và test environment phù hợp.

## 20. Ví dụ chạy test theo phạm vi PR

Với repository lớn, có thể dùng một job nhanh chạy test các package thay đổi:

~~~yaml
- name: Test changed packages
  run: yarn backstage-cli repo test --since origin/main
~~~

Trước bước này, cần fetch base branch để ref có sẵn:

~~~yaml
- name: Checkout full history
  uses: actions/checkout@v4
  with:
    fetch-depth: 0
~~~

Nếu dùng success-cache, cấu hình cache key phải tính đến các đầu vào ảnh hưởng tới kết quả test như lockfile, Node version, test config và source. Không cache kết quả test qua một thay đổi dependency hoặc test environment mà không invalidation.

Đối với thay đổi public API, thêm job kiểm thử consumer hoặc chạy full suite. Changed package selection tối ưu thời gian, nhưng không thay phân tích dependency graph và rủi ro tương thích.

## 21. Cache dependency và artifact đúng cách

Cache CI có thể giảm thời gian cài Yarn và build, nhưng cache không được làm thay đổi kết quả kiểm thử.

| Dữ liệu | Cache? | Key nên dựa vào |
| --- | --- | --- |
| Yarn download cache | Có | OS + Node/Yarn + lockfile |
| node_modules | Có thể, tùy CI và install strategy | OS + Node + lockfile |
| Backstage CLI success cache | Có | Source/ref + lockfile + test config |
| Build output | Chỉ khi pipeline kiểm soát dependency | Source + lockfile + build config |
| Docker layer cache | Có | Dockerfile + build context/dependency |
| Test database data | Không tái sử dụng giữa job độc lập | Tạo mới hoặc reset rõ ràng |
| Test report/coverage | Lưu artifact để xem | Run ID/commit SHA |

Không cache database volume giữa các PR test nếu test không đảm bảo isolation. Không tải artifact build từ branch khác mà không xác minh commit SHA và dependency lockfile.

## 22. Coverage, test report và quality gate

Coverage giúp tìm vùng code ít được test, nhưng tỷ lệ cao không tự chứng minh test có chất lượng. Một test gọi hàm mà không assert kết quả vẫn có thể tăng coverage.

Đặt coverage theo package hoặc vùng rủi ro:

- Business logic và state transition.
- Authorization/permission decision.
- Error mapping và retry logic.
- Migration, transaction và idempotency.
- Parser/normalizer cho payload bên ngoài.
- Các nhánh timeout, rate limit và fallback.

Ví dụ bật coverage cho package:

~~~bash
yarn workspace @internal/plugin-deployment-backend test --coverage
~~~

Jest hỗ trợ xuất coverage report theo cấu hình package. Lưu report dạng artifact hoặc gửi tới hệ thống coverage nếu tổ chức có sử dụng. Nếu đặt threshold, bắt đầu từ baseline có thể duy trì và tăng dần; không hạ threshold tự động khi PR thất bại.

Quality gate nên ưu tiên hành vi quan trọng và test regression có ý nghĩa hơn là một con số coverage duy nhất.

## 23. Làm test ổn định trong CI

Một test chỉ pass trên máy lập trình viên nhưng thất bại ngẫu nhiên trên CI làm giảm độ tin cậy của pipeline.

Nguyên nhân thường gặp:

- Phụ thuộc thứ tự chạy hoặc state dùng chung giữa test.
- Không cleanup server, database, timer, event listener hoặc file tạm.
- Dùng sleep để chờ tác vụ bất đồng bộ thay vì chờ condition.
- Gọi API thật hoặc dùng credential thật.
- Phụ thuộc timezone, locale hoặc clock hiện tại.
- Dùng random ID không seed hoặc snapshot không ổn định.
- Test chạy song song nhưng ghi chung file/database.
- Timeout quá thấp cho testcontainer hoặc CI runner.

Cách khắc phục:

- Tạo fixture riêng và cleanup trong afterEach/afterAll.
- Dùng fake clock khi test logic thời gian.
- Dùng MSW và từ chối HTTP request không có handler.
- Tạo database riêng hoặc schema riêng cho mỗi test suite.
- Dùng unique key và idempotent setup.
- Chờ event/promise hoặc condition có timeout rõ ràng.
- Chạy lại test flaky để điều tra, không dùng retry để che lỗi.

## 24. Bảo vệ secret và dữ liệu trong CI

CI có thể cần token để tải package private, gọi sandbox API hoặc publish image. Test không nên nhận nhiều quyền hơn cần thiết.

- Dùng token chỉ đọc cho install và token có quyền tối thiểu cho publish.
- Tách secret của pull request từ fork khỏi secret của trusted branch.
- Không in environment, request headers hoặc full config vào log.
- Không dùng production database hoặc production API cho integration test.
- Dùng fixture đã làm sạch, không dùng bản sao dữ liệu người dùng thật.
- Thu hồi token ngắn hạn sau khi job hoàn tất nếu hệ thống hỗ trợ.
- Giới hạn permissions của GitHub Actions theo job.
- Không chạy script từ pull request không tin cậy với secret có quyền ghi.

Với external service, ưu tiên MSW hoặc sandbox account. Nếu phải dùng service thật, tạo environment test riêng và giới hạn dữ liệu, quyền, quota và thời gian sống của credential.

## 25. Troubleshooting lỗi test và pipeline

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| repo test chỉ chạy một phần khi local | CLI chạy changed tests/watch theo mặc định | Đặt CI=true hoặc chỉ định phạm vi test rõ ràng |
| CI không tìm thấy base ref | Checkout nông hoặc chưa fetch branch | Fetch base branch và xác minh ref trước --since |
| Package không có test được phát hiện | Thiếu test script hoặc sai tên file | Thêm backstage-cli package test, dùng .test. trong filename |
| Workspace command báo không tìm thấy package | Dùng sai tên workspace | Đọc name trong package package.json |
| Jest không tìm thấy module | Dependency khai báo sai workspace hoặc import path | Kiểm tra dependency và package exports |
| Test chạy local nhưng fail trong CI | Dựa vào watch, state, timezone hoặc môi trường cục bộ | Chạy với CI=true, cố định fixture và cleanup |
| Integration test gọi Internet | Thiếu MSW handler | Bật unmatched request rejection và khai báo handler |
| Database test chỉ chạy SQLite | Chưa bật CI hoặc chưa khai báo engine | Đặt CI=true, khai báo TestDatabases IDs và cấp Docker/connection string |
| Testcontainers không khởi động | Docker/runtime không sẵn sàng | Cấp service phù hợp cho CI runner |
| Migration pass SQLite nhưng fail PostgreSQL | SQL/dialect hoặc constraint khác nhau | Chạy TestDatabases trên dialect production |
| Test suite timeout khi cleanup DB | Nhiều database instance hoặc drop database chậm | Tái sử dụng TestDatabases theo file và giảm concurrency phù hợp |
| tsc:full hết bộ nhớ | Monorepo lớn, heap mặc định thấp | Tăng NODE_OPTIONS theo tài nguyên runner |
| build:all pass nhưng Docker build fail | Dockerfile cần bundle hoặc file bị thiếu | Chạy build trước image, kiểm tra build context |
| Config check báo thiếu env | CI không có secret production | Dùng --lax --strict và cung cấp config cấu trúc hợp lệ |
| Coverage thấp dù nhiều test | Test không bao phủ nhánh hoặc chỉ assert sơ sài | Bổ sung assertion và case lỗi quan trọng |
| Test flaky khi chạy song song | Shared state hoặc race condition | Tách fixture/resource và kiểm tra concurrency |
| PR xanh nhưng release lỗi | Thiếu config/build/image/E2E gate | Bổ sung bước phù hợp với rủi ro release |

## 26. Bài thực hành: thiết lập kiểm thử CI cho plugin triển khai

### Tình huống

DEVOPS_BACKSTAGE có package @internal/plugin-deployment-backend. Plugin cung cấp API tạo deployment, lưu request trong PostgreSQL, đọc trạng thái từ CI provider và dùng permission để bảo vệ production deployment.

### Bước 1 — Chia test theo tầng

| Package/Boundary | Test cần có |
| --- | --- |
| plugin-deployment-backend | Unit test mapping trạng thái, validation và state transition |
| Router + service | Integration test qua startTestBackend và Supertest |
| Database store | Test migration, unique constraint, transaction trên SQLite và PostgreSQL |
| CI provider client | MSW test cho 200/401/403/404/429/5xx/timeout |
| Permission | Test allow/deny và endpoint trả 403 khi thiếu quyền |
| Frontend deployment page | Component test cho loading/error/success |
| Toàn portal | Playwright E2E cho luồng gửi request và xem trạng thái |

### Bước 2 — Chạy nhanh trong lúc phát triển

~~~bash
# Một test file
yarn backstage-cli repo test plugins/deployment-backend/src/service/DeploymentStore.test.ts

# Toàn package
yarn workspace @internal/plugin-deployment-backend test

# Các package thay đổi kể từ main
yarn backstage-cli repo test --since origin/main
~~~

Sau khi thay đổi service interface hoặc extension point, chạy thêm package consumer bị ảnh hưởng.

### Bước 3 — Chạy integration test

- Khởi động plugin bằng startTestBackend.
- Inject mock permission/config/logger service.
- Dùng Supertest gọi endpoint thật.
- Dùng MSW chặn HTTP tới CI provider.
- Dùng TestDatabases để chạy migration và query trên SQLite/PostgreSQL.
- Xác minh test không gửi request ra Internet khi thiếu handler.

### Bước 4 — Thiết lập PR pipeline

- Cài dependency bằng yarn install --immutable.
- Chạy lint và full type-check.
- Chạy test changed packages để phản hồi nhanh.
- Chạy integration tests của plugin deployment.
- Chạy config check.
- Chạy build all trước Docker image build.
- Chạy E2E trên môi trường test nếu PR thay đổi luồng người dùng.

### Bước 5 — Thiết lập release gate

Trước khi deploy:

- Chạy full test suite với CI=true.
- Chạy database test trên dialect production.
- Kiểm tra config production không chứa secret hard-code.
- Build image từ đúng commit đã kiểm thử.
- Lưu image digest và test report làm release evidence.
- Sau deploy, chạy smoke test health/API và kiểm tra log/metrics.

### Tiêu chí hoàn thành

- Có test script theo convention cho package.
- Có lệnh chạy một test file, một package và changed packages.
- Có unit, backend integration, database integration và remote HTTP tests.
- Có test E2E cho luồng quan trọng.
- CI chạy lint, type-check, tests, config check và build.
- Database test không truy cập dữ liệu production.
- CI không gọi external API ngoài mock/sandbox đã khai báo.
- Test report và commit SHA được gắn với kết quả pipeline.

## 27. Checklist trước khi bật CI required checks

- [ ] Mỗi package có test script phù hợp với Backstage CLI.
- [ ] Test file dùng convention .test. và nằm trong source test root.
- [ ] Có thể chạy một test file từ repository root.
- [ ] Có thể chạy toàn bộ test của một workspace.
- [ ] Có thể chạy changed package bằng repo test --since.
- [ ] Base ref được fetch đầy đủ trong pull request.
- [ ] Full CI dùng CI=true để tắt watch và chạy suite theo chế độ CI.
- [ ] Unit test tập trung vào business logic và error branch.
- [ ] Backend integration test dùng startTestBackend và Supertest khi cần.
- [ ] External HTTP test dùng MSW và chặn unmatched request.
- [ ] Database integration test dùng TestDatabases cho dialect cần hỗ trợ.
- [ ] Testcontainers có Docker/runtime phù hợp.
- [ ] Migration được chạy trong test và cleanup rõ ràng.
- [ ] Test permission bao phủ allow/deny và resource access.
- [ ] E2E chỉ tập trung vào luồng người dùng quan trọng.
- [ ] Lint và tsc:full được chạy trong CI.
- [ ] repo list-deprecations được dùng khi phù hợp.
- [ ] Config check bao gồm cấu hình production.
- [ ] build:all chạy trước Docker image build.
- [ ] CI cache key dựa trên dependency/config phù hợp.
- [ ] Không cache dữ liệu test giữa job nếu không bảo đảm isolation.
- [ ] Không dùng production secret/API/database cho test.
- [ ] Test cleanup server, timer, database và temporary resources.
- [ ] Flaky test được điều tra, không bị che bằng retry vô hạn.
- [ ] Branch protection yêu cầu các status checks cần thiết.
- [ ] Artifact, test report và commit SHA được lưu làm release evidence.

## Tài liệu tham khảo

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/): pipeline CI, lint, type-check, test, config validation, build và Docker image.
- [Backstage — Test Module](https://backstage.io/docs/tooling/cli/module-test/): repo test, package test, --since, success cache và Jest options.
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/): startTestBackend, mock services, MSW, TestDatabases và ServiceFactoryTester.
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/): backend plugin/module architecture và test harness.
- [Backstage — Build System](https://backstage.io/docs/tooling/cli/build-system/): cấu hình package build, Jest và TypeScript.
- [Backstage — Contributing](https://backstage.io/docs/contribute/): quy trình phát triển và các lệnh kiểm tra trong monorepo.
- [MSW — Mock Service Worker](https://mswjs.io/docs/): chặn request tại network boundary và mô phỏng response HTTP.
- [Playwright — Test Runner](https://playwright.dev/docs/test-intro): browser automation và E2E testing.

> **Lưu ý phiên bản:** Ví dụ tập trung vào Yarn workspaces, Backstage CLI và New Backend System. Tên package workspace, Node/Yarn version, database ID và test script phải khớp repository thực tế. Kiểm tra package.json, lockfile và tài liệu của đúng Backstage release trước khi đưa lệnh vào CI.
