# Kiểm thử plugin trong môi trường riêng trước khi đưa vào sử dụng

## 1. Vì sao cần kiểm thử plugin trong môi trường riêng?

Plugin mở rộng Backstage bằng cách thêm trang, entity cards, API, backend routes, integrations hoặc workflow. Một plugin mới có thể chạy tốt trong ứng dụng mẫu nhưng vẫn gây lỗi khi kết hợp với phiên bản Backstage, cấu hình, identity provider, database, permission policy và các plugin đang có trong portal của tổ chức.

Kiểm thử trong môi trường riêng giúp phát hiện vấn đề trước khi ảnh hưởng developer đang sử dụng portal. Môi trường này nên tái hiện các thành phần quan trọng của production nhưng sử dụng dữ liệu, credential, URL và tài khoản thử nghiệm. Có thể kiểm tra plugin độc lập bằng test harness, sau đó kiểm tra toàn bộ luồng trong một Backstage sandbox hoặc staging instance.

Trong module **DEVOPS_BACKSTAGE**, hệ sinh thái plugin có thể bao gồm Catalog, TechDocs, Scaffolder, Search, API Docs, Argo CD, Kubernetes, CI/CD và các tích hợp nội bộ. Mỗi plugin cần được đánh giá về khả năng tương thích, trải nghiệm người dùng, hành vi backend, quyền truy cập và cách vận hành trước khi đưa vào developer portal chung.

## 2. Phân biệt unit test, integration test và sandbox validation

Ba lớp kiểm thử trả lời những câu hỏi khác nhau:

| Lớp | Phạm vi | Câu hỏi chính | Ví dụ |
| --- | --- | --- | --- |
| Unit/component test | Một hàm, component hoặc service | Logic có đúng với input và output dự kiến không? | Kiểm tra filter, parser, status badge |
| Plugin integration test | Plugin cùng Backstage test harness và mock services | Plugin có đăng ký API, routes và phụ thuộc đúng không? | Backend route trả JSON, frontend gọi API thành công |
| Sandbox/staging validation | Backstage instance gần production, kết nối dịch vụ thử nghiệm | Plugin có hoạt động đúng trong cấu hình và môi trường thực tế không? | Login, Catalog entity page, Argo CD status, TechDocs |
| End-to-end test | Người dùng thao tác qua browser với backend và nguồn tích hợp | Luồng hoàn chỉnh có hoạt động như người dùng mong đợi không? | Mở Component, xem deployment và truy cập runbook |

Không cần chạy mọi loại test cho từng thay đổi nhỏ. Một thay đổi logic nên được kiểm tra ở unit test; thay đổi API/backend cần integration test; thay đổi route, extension, identity hoặc cấu hình tích hợp cần kiểm tra trong sandbox và E2E theo mức độ ảnh hưởng.

## 3. Kiến trúc một môi trường plugin sandbox

Một sandbox hữu ích có cùng phiên bản Backstage và cấu trúc plugin với production, nhưng có tài nguyên tách biệt:

~~~mermaid
flowchart TD
    DEV[Developer / Reviewer] --> APP[Backstage Sandbox]
    APP --> FE[Frontend plugins]
    APP --> BE[Backend plugins]
    BE --> DB[(Sandbox database)]
    BE --> IDP[Test identity provider]
    BE --> MOCK[Mock services / Test APIs]
    BE --> STAGE[Dedicated staging integrations]
    FE --> UI[Test Catalog entities and pages]
    DATA[Seeded Catalog / Test Docs] --> DB
    PIPE[CI test pipeline] --> APP
    PIPE --> REPORT[Test reports and artifacts]
~~~

| Thành phần | Cách cô lập |
| --- | --- |
| Backstage frontend/backend | Instance hoặc deployment riêng, cùng release baseline với production |
| Database | Database riêng, dữ liệu giả lập và migration có thể reset |
| Identity provider | Tenant/client/application thử nghiệm, tài khoản test |
| Catalog | Entity, User, Group, API và Resource dành riêng cho sandbox |
| SCM | Repository thử nghiệm, branch và webhook riêng |
| CI/CD hoặc GitOps | Project, pipeline, Argo CD instance hoặc namespace thử nghiệm |
| Secrets | Secret manager path và credential riêng cho sandbox |
| Network | Chỉ cho phép truy cập các endpoint thử nghiệm được duyệt |
| Logs/metrics | Nhãn môi trường sandbox để không lẫn với production telemetry |

Không kết nối plugin thử nghiệm tới production database, production Argo CD, production Kubernetes cluster hoặc token dùng cho người dùng thật. Nếu cần kiểm tra một dịch vụ không có staging, dùng mock server hoặc test account có quyền tối thiểu và được chủ sở hữu dịch vụ cho phép.

## 4. Chọn plugin và kiểm tra nguồn gốc trước khi cài

Trước khi thêm plugin vào sandbox, ghi nhận:

- Package name, phiên bản và repository nguồn.
- Tác giả/nhóm duy trì, lịch sử release và tình trạng issue.
- License và các dependency quan trọng.
- Peer dependencies, yêu cầu Backstage version, Node.js và package manager.
- Plugin hỗ trợ New Frontend System, Classic Frontend System hay cả hai.
- Plugin có backend package/module, database migration, scheduled task hoặc external service không.
- Cấu hình, permissions, annotations và secrets mà plugin yêu cầu.

Đọc README và release notes của đúng phiên bản sẽ cài. Kiểm tra peerDependencies trong package manifest và so sánh với phiên bản các package Backstage trong ứng dụng. Không chỉ dựa vào việc package có thể cài thành công; một plugin có thể build được nhưng dùng API alpha đã thay đổi hoặc yêu cầu core package khác release.

Nếu plugin phụ thuộc API thuộc alpha/next, ghi nhận rõ rủi ro thay đổi và kiểm tra source/type definitions của đúng phiên bản. Với plugin cộng đồng, đánh giá khả năng duy trì và quy trình xử lý lỗ hổng trước khi cho phép chạy trong production.

## 5. Lập ma trận tương thích

Trước khi test, tạo một ma trận phiên bản để reviewer biết chính xác tổ hợp đã được kiểm tra:

| Thành phần | Giá trị cần ghi nhận | Điều cần xác minh |
| --- | --- | --- |
| Backstage release | Phiên bản app đang chạy | Plugin hỗ trợ release này |
| Frontend system | New hoặc Classic | Cách đăng ký route/extension phù hợp |
| Backend system | New hoặc Legacy | Plugin backend có đúng entrypoint/module không |
| Node.js | Phiên bản runtime | Nằm trong dải hỗ trợ của Backstage và plugin |
| Package manager | Yarn/corepack và version | Lockfile tái tạo được |
| Database | PostgreSQL hoặc engine hỗ trợ | Migration, query và connection tương thích |
| Plugin package | Phiên bản chính xác | Peer dependencies và changelog |
| Plugin dependencies | Các package liên quan | Không tạo nhiều phiên bản core không tương thích |
| External API | Phiên bản API dịch vụ | Schema, authentication và rate limit |

Ghi lại lockfile và commit SHA trong báo cáo test. Khi nâng plugin, nâng Backstage hoặc thay đổi frontend/backend system, chạy lại các kiểm tra liên quan thay vì dùng kết quả cũ cho một tổ hợp khác.

## 6. Chuẩn bị Backstage sandbox

Có thể dùng một Backstage app riêng hoặc một deployment sandbox được dựng từ cùng source/config baseline với production. Cách thứ hai giúp phát hiện khác biệt do cấu hình runtime, ingress, identity provider và database.

Ví dụ các profile cấu hình:

~~~text
app-config.yaml
app-config.development.yaml
app-config.sandbox.yaml
app-config.production.yaml
~~~

Profile sandbox nên khai báo URL, database, identity provider và integration endpoint riêng. Ví dụ:

~~~yaml
app:
  packages: all

examplePlugin:
  baseUrl: https://plugin-api.sandbox.example.test
  token: ${PLUGIN_SANDBOX_TOKEN}
~~~

Tên domain và biến môi trường trong ví dụ là placeholder. Secret thật phải được inject qua secret manager hoặc runtime environment, không lưu trong repository hay file cấu hình được commit.

Đặt sandbox với một database riêng và Catalog seed data có thể tạo lại. Dùng tài khoản admin thử nghiệm để cấu hình; dùng tài khoản developer thông thường để kiểm tra giao diện và quyền. Nếu app dùng feature discovery, xác nhận package frontend được phát hiện đúng; nếu app cài thủ công, xác nhận feature đã được truyền vào app. Backend plugin phải được đăng ký trong backend entrypoint hoặc được nạp theo cơ chế backend đang sử dụng.

## 7. Cài plugin vào sandbox theo đúng vị trí

Frontend plugin thường là dependency của package app:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-example
~~~

Backend plugin thường là dependency của package backend:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-example-backend
~~~

Tên package trong ví dụ chỉ là placeholder; thay bằng package thật theo tài liệu plugin. Với New Frontend System, feature discovery thường dùng cấu hình:

~~~yaml
app:
  packages: all
~~~

Nếu feature discovery không bật hoặc cần kiểm soát thứ tự, cài plugin thủ công qua app feature list theo hướng dẫn plugin. Với backend New Backend System, plugin thường được đăng ký bằng backend.add với package import tương ứng. Với Classic Frontend hoặc Legacy Backend, làm theo integration guide riêng của plugin; không trộn API của hai hệ thống.

Sau khi cài, kiểm tra lockfile, package manifest, startup logs, route/extension registry và backend plugin graph. Nếu plugin có backend module mở rộng plugin khác, phải cài cả package backend chính và module theo yêu cầu.

## 8. Chuẩn bị dữ liệu và tích hợp thử nghiệm

Dữ liệu test nên đủ để kiểm tra các trường hợp thực tế nhưng không chứa thông tin production:

| Dữ liệu | Ví dụ |
| --- | --- |
| Catalog Component | payments-api, checkout-service |
| Group/User | payments-team, test-developer |
| API entity | payments-http với OpenAPI definition giả lập |
| TechDocs | Getting started, deployment guide, troubleshooting |
| Argo CD Application | payments-api-sandbox với trạng thái sync/health test |
| Kubernetes resource | Deployment và Pod trong namespace sandbox |
| CI pipeline | Build thành công, build thất bại và build đang chạy |
| Identity | Admin test, developer read-only và user không có quyền |

Đối với external API, ưu tiên test endpoint riêng. Nếu chưa có endpoint thử nghiệm, mock HTTP responses trong unit/integration tests. Không dùng production API chỉ vì plugin chưa có mock; test có thể vô tình tạo dữ liệu, kích hoạt webhook hoặc tiêu thụ quota thật.

## 9. Thiết kế test plan và acceptance criteria

Trước khi chạy, viết test plan gắn từng yêu cầu với bằng chứng:

| Nhóm kiểm tra | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| Installation | Cài package và khởi động app | Không có dependency conflict hoặc startup error |
| Configuration | Thiếu/sai config bắt buộc | Báo lỗi rõ ràng, không lộ secret |
| Frontend | Mở page/card/extension | Render đúng và có loading/error/empty states |
| Backend | Gọi API hợp lệ/không hợp lệ | HTTP status và response schema đúng |
| Integration | External API trả 200/401/403/429/5xx | Plugin xử lý theo hợp đồng |
| Permissions | User được phép và bị từ chối | Chỉ đúng nhóm người dùng thấy/thực hiện được hành động |
| Data | Dữ liệu thiếu, lớn hoặc sai định dạng | Không crash, có validation/fallback phù hợp |
| Security | Input độc hại hoặc URL không được phép | Không thực thi nội dung và không gọi host trái phép |
| Performance | Dataset lớn hoặc API chậm | Có pagination, timeout và tải trong ngưỡng chấp nhận |
| Upgrade/rollback | Nâng hoặc gỡ plugin | Migration và rollback có thể kiểm soát |

Mỗi test case nên ghi precondition, steps, expected result, actual result, log/test report và người xác nhận. Đặt acceptance criteria trước khi chạy để tránh đánh giá plugin chỉ dựa trên việc trang có hiển thị.

## 10. Kiểm thử frontend component

Backstage cung cấp package @backstage/frontend-test-utils. Hàm renderInTestApp dựng component bên trong một Backstage test app để component có router, theme và API context cần thiết.

Ví dụ:

~~~tsx
import { screen } from '@testing-library/react';
import { renderInTestApp } from '@backstage/frontend-test-utils';
import { DeploymentCard } from './DeploymentCard';

describe('DeploymentCard', () => {
  it('shows the application and health status', async () => {
    await renderInTestApp(
      <DeploymentCard
        applicationName="payments-api-sandbox"
        healthStatus="Healthy"
      />,
    );

    expect(
      await screen.findByText('payments-api-sandbox'),
    ).toBeInTheDocument();
    expect(screen.getByText('Healthy')).toBeInTheDocument();
  });
});
~~~

Test component ở mức độc lập với extension nếu component có thể được dùng ở nhiều trang. Mock các Utility APIs mà component sử dụng bằng tùy chọn apis và mock API phù hợp, ví dụ Catalog API hoặc Identity API. Không gọi backend thật trong unit test.

Ngoài happy path, kiểm tra loading, empty state, lỗi API, dữ liệu thiếu, tên dài, quyền truy cập và khả năng dùng bàn phím. Nếu component có nút hành động, xác minh trạng thái disabled/loading và phản hồi khi thao tác thất bại.

## 11. Kiểm thử frontend extension

Với New Frontend System, extension có thể được kiểm tra riêng bằng createExtensionTester từ @backstage/frontend-test-utils. Cách này xác nhận extension tạo ra đúng element/data mà không cần chạy toàn bộ portal.

~~~tsx
import { screen } from '@testing-library/react';
import {
  createExtensionTester,
  renderInTestApp,
} from '@backstage/frontend-test-utils';
import { deploymentCardExtension } from './plugin';

describe('deployment card extension', () => {
  it('renders the extension content', async () => {
    const tester = createExtensionTester(deploymentCardExtension);
    await renderInTestApp(tester.reactElement());

    expect(
      await screen.findByText('Deployment status'),
    ).toBeInTheDocument();
  });
});
~~~

Nếu extension phụ thuộc extension input hoặc API, thêm các extension cần thiết vào tester và truyền API overrides. Kiểm tra extension có được phát hiện, có đúng plugin ID, extension ID và config schema trong app sandbox hay không. Với plugin Classic được chuyển đổi qua compatibility utilities, cần thêm test xác nhận route/card vẫn được mount đúng.

## 12. Kiểm thử backend plugin bằng test harness

Package @backstage/backend-test-utils cung cấp startTestBackend để khởi động backend test harness với mock core services. Có thể dùng supertest kiểm tra HTTP surface của plugin.

~~~ts
import { startTestBackend, mockServices } from '@backstage/backend-test-utils';
import request from 'supertest';
import { examplePlugin } from './plugin';

describe('examplePlugin', () => {
  it('serves the expected response', async () => {
    const { server } = await startTestBackend({
      features: [
        examplePlugin(),
        mockServices.rootConfig.factory({
          data: {
            examplePlugin: {
              greeting: 'sandbox',
            },
          },
        }),
      ],
    });

    const response = await request(server).get('/api/example/greeting');

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ greeting: 'sandbox' });
  });
});
~~~

Route trong ví dụ phải được thay bằng route thực tế của plugin. Test harness có thể override root config, logger, database, URL reader, permissions và các core services khác. Nhờ vậy, test xác minh plugin khởi tạo đúng và trả response đúng mà không cần deploy toàn bộ Backstage app.

Kiểm tra cả status code, response schema, validation, authorization và error mapping. Không chỉ test route thành công; cần kiểm tra 400 cho input sai, 401/403 khi không có quyền, 404 khi resource không tồn tại và 5xx khi dependency lỗi theo contract API của plugin.

## 13. Mock external HTTP bằng MSW

Backend plugin thường gọi GitHub, Argo CD, Kubernetes proxy hoặc API nội bộ. Dùng MSW để intercept HTTP request thực của client và trả response giả lập. Backstage backend-test-utils cung cấp registerMswTestHooks để setup/teardown server và có thể chặn request không có handler, tránh test vô tình gọi production.

~~~ts
import { registerMswTestHooks } from '@backstage/backend-test-utils';
import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

const worker = setupServer();
registerMswTestHooks(worker);

describe('deployment client', () => {
  it('sends the expected authorization header', async () => {
    worker.use(
      http.get(
        'https://argocd.sandbox.example.test/api/v1/applications/payments-api',
        ({ request }) => {
          expect(request.headers.get('authorization')).toBe('Bearer fake-token');
          return HttpResponse.json({
            metadata: { name: 'payments-api' },
            status: { sync: { status: 'Synced' } },
          });
        },
      ),
    );

    // Gọi service/client thật của plugin trong test.
  });
});
~~~

Tạo handler cho các tình huống 200, 400, 401, 403, 404, 429, timeout và 5xx. Kiểm tra plugin có retry đúng giới hạn, tôn trọng Retry-After nếu hỗ trợ, không log token và không biến lỗi upstream thành response thành công giả. Mọi outbound request không được mock nên fail trong test để phát hiện host chưa được kiểm soát.

## 14. Kiểm thử database và migration

Nếu plugin lưu dữ liệu, dùng test database riêng. @backstage/backend-test-utils cung cấp TestDatabases để chạy test trên database thật qua Testcontainers khi môi trường hỗ trợ.

~~~ts
import {
  TestDatabases,
  type TestDatabaseId,
} from '@backstage/backend-test-utils';

describe('plugin database', () => {
  const databases = TestDatabases.create({
    ids: ['SQLITE_3', 'POSTGRES_17'],
  });

  async function createSubject(databaseId: TestDatabaseId) {
    const knex = await databases.init(databaseId);
    const subject = new PluginStore({ database: knex });
    await subject.runMigrations();
    return { knex, subject };
  }

  it.each(databases.eachSupportedId())(
    'stores and reads records on %s',
    async databaseId => {
      const { subject } = await createSubject(databaseId);
      await subject.save({ id: 'test-1', value: 'sandbox' });
      await expect(subject.get('test-1')).resolves.toEqual({
        id: 'test-1',
        value: 'sandbox',
      });
    },
  );
});
~~~

Ví dụ minh họa; thay PluginStore, schema và danh sách database bằng implementation cùng engine mà plugin cam kết hỗ trợ. TestDatabases có thể chạy SQLite local để feedback nhanh và các engine đã khai báo trong CI. Database test được tạo cho test và dọn khi test file kết thúc.

Nếu plugin có migration, test từ database trống và từ phiên bản schema trước đó. Kiểm tra dữ liệu cũ được giữ, index/constraint đúng và migration lỗi không để database ở trạng thái nửa chừng. Không chạy migration thử nghiệm trên production database.

## 15. Kiểm thử hợp đồng API và tích hợp giữa frontend/backend

Frontend và backend cần thống nhất endpoint, request schema, response schema, authentication và error semantics. Một test hợp đồng nên xác minh:

- Frontend gọi đúng path, method và content type.
- Backend validate query/body/path parameters.
- Response có các field và kiểu dữ liệu mà frontend cần.
- Pagination, sorting và filtering có semantics nhất quán.
- Authentication header hoặc Backstage identity được truyền theo thiết kế.
- Lỗi upstream được chuyển thành lỗi plugin có thể xử lý.
- Không trả stack trace, token hoặc internal credential cho browser.

Nếu API được mô tả bằng OpenAPI, dùng schema làm contract để validate request/response hoặc generate client types. Khi thay đổi API, kiểm tra consumer hiện tại và backward compatibility trước khi release.

Với plugin gọi service ngoài, mock ở unit/integration tests; trong sandbox end-to-end dùng test endpoint thật khi có thể. Hai kiểu kiểm tra bổ sung cho nhau: mock giúp tái lập lỗi, còn staging endpoint xác nhận cấu hình, network, TLS và auth thực tế.

## 16. Chạy plugin trong Backstage sandbox hoàn chỉnh

Sau khi unit và plugin integration tests pass, cài plugin vào sandbox instance có database và identity provider riêng. Quy trình smoke test:

1. Khởi động frontend và backend, kiểm tra startup logs.
2. Đăng nhập bằng tài khoản test.
3. Mở trang plugin hoặc Catalog entity page có extension của plugin.
4. Kiểm tra route, navigation, entity annotations và config.
5. Thực hiện thao tác read-only trước, sau đó mới kiểm tra write action trong project test.
6. Kiểm tra backend gọi đúng test endpoint và không gọi production.
7. Kiểm tra logs, metrics, request ID và lỗi từ dependency.
8. Restart backend/frontend để xác nhận plugin không phụ thuộc state chỉ có trong memory.
9. Reset database/test data và chạy lại để xác nhận quy trình có thể tái tạo.

Với plugin cần Kubernetes, Argo CD, SCM hoặc CI/CD, dùng namespace/project/repository riêng. Nếu không có môi trường staging của hệ thống ngoài, dùng MSW hoặc mock server cho integration tests và ghi rõ phần nào chưa được xác nhận bằng hệ thống thật.

## 17. Kiểm thử end-to-end bằng Playwright

Playwright phù hợp để xác minh luồng người dùng qua browser với một Backstage instance đang chạy. E2E có thể phát hiện lỗi route, extension registration, CSS, authentication, API round-trip và permission mà unit test không nhìn thấy.

Ví dụ:

~~~ts
import { test, expect } from '@playwright/test';

test('developer can open the deployment page', async ({ page }) => {
  await page.goto('/catalog/default/component/payments-api');

  await expect(
    page.getByRole('heading', { name: 'payments-api' }),
  ).toBeVisible();

  await expect(
    page.getByText('Deployment status'),
  ).toBeVisible();
});
~~~

Test cần cấu hình base URL trỏ tới sandbox, dùng account test và fixture dữ liệu có thể reset. Không ghi username/password thật vào test source. Với authentication, dùng test identity provider hoặc storage state được bảo vệ trong CI secret store; không commit browser state chứa cookie/token.

Ưu tiên E2E cho các luồng quan trọng: login, mở entity, xem plugin card, filter/search, thực hiện hành động an toàn và xử lý lỗi. Không cần biến mọi component nhỏ thành E2E vì thời gian chạy và chi phí bảo trì cao hơn unit tests.

## 18. Kiểm thử identity, permissions và tenant isolation

Plugin có thể hiển thị dữ liệu nhạy cảm hoặc cung cấp hành động ghi. Kiểm tra tối thiểu các persona:

| Persona | Quyền kỳ vọng |
| --- | --- |
| Platform admin test | Cấu hình plugin và xem dữ liệu theo phạm vi quản trị |
| Service owner | Xem dữ liệu của service mình phụ trách và thực hiện hành động được cấp |
| Developer read-only | Xem trạng thái nhưng không thực hiện hành động ghi |
| User không có quyền | Không xem dữ liệu hoặc action bị cấm |
| Anonymous/unauthenticated | Chỉ truy cập endpoint được công khai rõ ràng |

Kiểm tra cả frontend visibility lẫn backend enforcement. Ẩn nút trên UI không đủ bảo vệ API; gọi trực tiếp backend endpoint bằng user không có quyền vẫn phải bị từ chối. Nếu plugin truy cập nguồn ngoài bằng service token dùng chung, cần xác định cách lọc dữ liệu theo user/ownership để không làm lộ tài nguyên mà người dùng không được phép xem.

Với multi-tenant hoặc nhiều environment, kiểm tra tenant A không thể truy cập dữ liệu tenant B bằng cách đổi entity reference, query parameter, URL hoặc ID. Kiểm tra quyền đọc và quyền ghi riêng biệt.

## 19. Kiểm thử bảo mật và dữ liệu đầu vào

Trước khi đưa plugin vào portal, kiểm tra:

- Secret chỉ tồn tại ở backend/secret manager, không nằm trong frontend bundle hoặc Catalog metadata.
- URL do người dùng nhập được validate; backend không fetch tùy ý URL nội bộ hoặc metadata endpoints.
- Nội dung HTML/Markdown/JSON được escape hoặc sanitize trước khi render.
- File upload/download có giới hạn loại file, kích thước và quyền truy cập nếu plugin hỗ trợ.
- API có authentication, authorization, input validation và rate limiting phù hợp.
- Logs không chứa access token, cookie, password, private key hoặc payload nhạy cảm.
- External links và redirect không mở đường cho open redirect.
- Dependency được kiểm tra lỗ hổng và license theo policy của tổ chức.
- CORS, CSP và TLS không bị nới rộng để làm test pass.
- Write actions không chạy trên project/cluster/repository production trong sandbox.

Thử input thiếu, sai kiểu, quá dài, ký tự đặc biệt, ID không tồn tại và payload lớn. Kiểm tra lỗi trả về không tiết lộ stack trace hoặc thông tin hạ tầng.

## 20. Kiểm thử lỗi, độ bền và hiệu năng

Plugin cần phản ứng có kiểm soát khi hệ thống phụ thuộc chậm hoặc không sẵn sàng:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| External API timeout | Request kết thúc trong thời gian giới hạn, UI hiển thị lỗi có thể hiểu |
| HTTP 429 | Tôn trọng rate limit/backoff theo thiết kế |
| HTTP 5xx | Retry có giới hạn nếu thao tác an toàn; không retry write không idempotent tùy tiện |
| Database unavailable | Startup/health check hoặc request báo lỗi rõ ràng |
| Invalid configuration | Plugin fail fast với thông báo thiếu key, không in secret |
| Large result set | Pagination/streaming; không tải toàn bộ dữ liệu vào memory |
| Duplicate webhook/event | Xử lý idempotent hoặc phát hiện trùng |
| Backend restart | Không mất state cần persistence |
| Một dependency down | Các plugin độc lập khác vẫn hoạt động trong giới hạn kiến trúc |

Đo latency p50/p95, error rate, số outbound requests, memory và thời gian startup với dữ liệu gần thực tế. Đặt ngưỡng theo yêu cầu của portal; không dùng một ngưỡng chung cho mọi plugin. Nếu plugin thêm scheduled jobs hoặc polling, kiểm tra tần suất, timeout và tác động lên API nguồn.

## 21. CI pipeline cho kiểm thử plugin

CI nên chạy các kiểm tra nhanh trước, sau đó mới đến các kiểm tra cần database/container hoặc Backstage instance hoàn chỉnh.

Ví dụ các bước ở mức khái quát:

~~~yaml
name: Plugin validation

on:
  pull_request:

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Install dependencies
        run: yarn install --immutable

      - name: Type check
        run: yarn tsc

      - name: Lint
        run: yarn lint

      - name: Unit and integration tests
        run: yarn test plugins/example

      - name: Build packages
        run: yarn build:all
~~~

Đây là workflow minh họa. Tên script và đường dẫn package cần điều chỉnh theo repository, phiên bản Backstage CLI và package scripts thực tế. Với plugin nằm trong workspace riêng, chạy lệnh test tại package hoặc dùng lệnh monorepo tương ứng.

Thêm job riêng cho database Testcontainers, E2E Playwright, dependency/security scan và sandbox deployment nếu plugin có backend/database/integrations. Không để test job truy cập production secrets. CI phải fail nếu có outbound request không được mock hoặc test report cho thấy assertion thất bại.

## 22. Promotion từ sandbox sang staging và production

Chỉ promote khi có bằng chứng từ test, reviewer và owner:

1. Pin package version và lockfile đã kiểm tra.
2. Lưu test report, E2E result, security scan và compatibility matrix.
3. Xác nhận cấu hình production không chứa secret hardcoded.
4. Xác nhận permission policy, service account và external scopes ở mức tối thiểu.
5. Chạy migration trong staging với snapshot/backup và kiểm tra rollback.
6. Deploy staging bằng cùng artifact/container image sẽ promote.
7. Smoke test trên staging với dữ liệu và identity phù hợp.
8. Có người sở hữu plugin và người vận hành tích hợp xác nhận.
9. Promote theo canary hoặc nhóm người dùng nhỏ nếu kiến trúc hỗ trợ.
10. Theo dõi logs, metrics, error rate và phản hồi người dùng sau release.

Không build lại một artifact khác sau khi staging pass nếu không chạy lại các kiểm tra tương ứng. Promotion nên chuyển cùng version/package/image đã được kiểm tra, chỉ thay đổi cấu hình và secrets theo môi trường.

## 23. Rollback và gỡ plugin an toàn

Trước khi release, xác định cách quay lại phiên bản trước:

- Lưu package version, lockfile và artifact/container image trước khi nâng.
- Ghi nhận migration có reversible không và cần backup nào.
- Biết cách tắt extension/page hoặc module nếu plugin gây lỗi.
- Có thể rollback frontend và backend đồng bộ để tránh API contract mismatch.
- Thu hồi token và webhook khi plugin bị gỡ hoặc phát hiện sự cố.
- Xóa test data và tài nguyên sandbox sau khi hoàn tất.

Không xóa database table hoặc secret chỉ vì đã gỡ frontend package. Backend plugin có thể còn migration, scheduled task, event subscription hoặc external resource. Kiểm tra hướng dẫn uninstall của plugin và xử lý tài nguyên theo thứ tự an toàn.

Nếu rollback schema không khả thi, cần kế hoạch forward-fix hoặc restore backup đã được diễn tập trong staging. Ghi rõ người quyết định rollback, điều kiện kích hoạt và cách xác minh portal đã ổn định.

## 24. Troubleshooting khi kiểm thử plugin

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Package cài được nhưng app không có page | Feature discovery chưa bật hoặc plugin chưa được đăng ký | Kiểm tra app.packages, features và route/extension |
| Backend không mount plugin | Thiếu backend.add/module hoặc package sai | Kiểm tra backend entrypoint và startup logs |
| Peer dependency warning | Plugin không tương thích Backstage release | Kiểm tra peerDependencies và compatibility matrix |
| Test component thiếu API | Chưa cung cấp API override/mock | Dùng renderInTestApp với apis hoặc TestApiProvider |
| Backend test không khởi động | Thiếu service dependency/config | Dùng startTestBackend và mockServices phù hợp |
| Test gọi nhầm external service | Chưa intercept outbound HTTP | Dùng MSW và chặn request không có handler |
| Database test pass local nhưng fail CI | Khác engine/version hoặc migration | Chạy TestDatabases trên engine production hỗ trợ |
| Sandbox login fail | Identity provider/client/redirect URI sai | Kiểm tra test tenant, callback URL và auth config |
| User không có quyền vẫn gọi được API | Chỉ ẩn UI, backend chưa enforce permission | Kiểm tra permission policy ở backend route/service |
| Plugin hoạt động ở sandbox nhưng không ở staging | Khác config, secret, DNS, TLS hoặc integration version | So sánh config effective và runtime logs |
| E2E flake | Dựa vào sleep cố định hoặc dữ liệu không ổn định | Chờ theo locator/state, reset fixture và cô lập test |
| Startup chậm hoặc memory tăng | Polling, scheduled task hoặc dữ liệu quá lớn | Profile, giới hạn concurrency/page size và cache |
| Rollback không khôi phục được | Migration hoặc external side effect không reversible | Diễn tập migration/restore và thiết kế forward recovery |

Thứ tự điều tra nên là **package/version → app/backend registration → effective config → identity/permissions → mock/test service → database/migration → browser/network → runtime observability**. Ghi lại commit, package version và test environment để có thể tái hiện lỗi.

## 25. Bài thực hành

Đánh giá một plugin tích hợp deployment trong sandbox của DEVOPS_BACKSTAGE:

1. Chọn plugin có frontend và backend package; ghi package version, peer dependencies và frontend/backend system được hỗ trợ.
2. Tạo Backstage sandbox riêng với database và identity provider thử nghiệm.
3. Tạo Catalog Component payments-api-sandbox và Group payments-team-sandbox.
4. Cài frontend/backend package vào đúng workspace và đăng ký theo hệ thống app/backend đang dùng.
5. Cấu hình endpoint giả lập và secret test; xác nhận không có production credential.
6. Viết frontend component test với renderInTestApp và API mocks.
7. Viết backend test với startTestBackend và supertest.
8. Dùng MSW mô phỏng upstream success, unauthorized, forbidden, rate limit và server error.
9. Nếu plugin lưu dữ liệu, kiểm thử migration và query trên database test.
10. Chạy sandbox smoke test: login, mở Component, xem deployment card và kiểm tra empty/error state.
11. Chạy Playwright cho luồng developer mở Component và xem deployment.
12. Kiểm tra user read-only, user không quyền và backend service token.
13. Mô phỏng external API timeout và xác nhận plugin phản hồi trong thời gian giới hạn.
14. Thu thập test report, logs, compatibility matrix và reviewer sign-off.
15. Diễn tập rollback package/config và xác nhận portal quay về trạng thái ổn định.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Plugin provenance | Repository, license, maintainer và version rõ ràng | ... |
| Compatibility | Backstage/Node/frontend/backend versions tương thích | ... |
| Sandbox isolation | Database, IdP, secrets và external endpoints riêng | ... |
| Frontend tests | Component và extension tests pass | ... |
| Backend tests | Routes, config, permissions và response pass | ... |
| External HTTP | MSW mock các status/error; không có request leak | ... |
| Database | Migration/query pass trên engine cần hỗ trợ | ... |
| E2E | Browser flow và route hoạt động | ... |
| Security | Không lộ secret, quyền được enforce ở backend | ... |
| Resilience | Timeout, rate limit và upstream failure được xử lý | ... |
| Rollback | Có thể khôi phục phiên bản trước theo kế hoạch | ... |

## 26. Checklist trước khi đưa plugin vào sử dụng

- [ ] Đã xác minh nguồn gốc, license, maintainer và tình trạng bảo trì của plugin.
- [ ] Đã kiểm tra peer dependencies, Backstage release, Node.js và package manager.
- [ ] Đã xác định plugin hỗ trợ New/Classic Frontend System và New/Legacy Backend System nào.
- [ ] Đã cài plugin trong sandbox riêng, không thay đổi production.
- [ ] Database, identity provider, Catalog seed data và external integrations được cô lập.
- [ ] Không dùng production secrets, production user data hoặc endpoint ghi production.
- [ ] Frontend component/extension tests có API mocks và kiểm tra error states.
- [ ] Backend tests dùng startTestBackend/mockServices và supertest cho routes.
- [ ] External HTTP calls được mock bằng MSW; request không có handler bị chặn.
- [ ] Database tests kiểm tra migration và engine mà plugin cam kết hỗ trợ.
- [ ] Contract/API tests xác minh request, response, pagination và error semantics.
- [ ] E2E test các luồng quan trọng trên Backstage sandbox/staging.
- [ ] Permissions được enforce ở backend; đã thử persona được phép và bị từ chối.
- [ ] Security review kiểm tra secret handling, input validation, URL access và logging.
- [ ] Performance/resilience được đánh giá với timeout, rate limit và dữ liệu lớn.
- [ ] CI lưu test report, lockfile, commit SHA và compatibility matrix.
- [ ] Staging dùng cùng artifact/package version dự kiến promote.
- [ ] Migration, rollback, token revocation và uninstall đã có kế hoạch.
- [ ] Có owner chịu trách nhiệm vận hành plugin sau khi release.

Người học hoàn thành chủ đề **Hệ sinh thái plugin — Kiểm thử plugin trong môi trường riêng trước khi đưa vào sử dụng** khi có thể dựng sandbox tách biệt, xác minh compatibility, kiểm thử frontend/backend/integrations, kiểm tra permission và bảo mật, chạy E2E trên staging, rồi promote hoặc rollback plugin theo bằng chứng. Đây là quy trình giúp **DEVOPS_BACKSTAGE** mở rộng hệ sinh thái plugin mà vẫn kiểm soát được chất lượng, rủi ro và khả năng vận hành của developer portal.

## Tài liệu tham khảo

- [Backstage — Testing Frontend Plugins](https://backstage.io/docs/next/frontend-system/building-plugins/testing/)
- [Backstage — Testing Backend Plugins and Modules](https://backstage.io/docs/backend-system/building-plugins-and-modules/testing/)
- [Backstage — Testing with Jest](https://backstage.io/docs/plugins/testing/)
- [Backstage — Installing Plugins](https://backstage.io/docs/frontend-system/building-apps/installing-plugins/)
- [Backstage — Configuring App with Plugins](https://backstage.io/docs/getting-started/configure-app-with-plugins/)
- [Backstage — Backend Plugin Architecture](https://backstage.io/docs/backend-system/architecture/plugins/)
- [Backstage — New Backend System](https://backstage.io/docs/plugins/new-backend-system/)
- [Playwright — Writing Tests](https://playwright.dev/docs/writing-tests)
- [MSW — Mock Service Worker](https://mswjs.io/docs/)
