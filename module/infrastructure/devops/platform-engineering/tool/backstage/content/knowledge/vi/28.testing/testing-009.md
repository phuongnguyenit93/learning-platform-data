# Kiểm tra luồng đăng nhập, tạo thành phần và đọc TechDocs từ đầu đến cuối

## 1. Mục tiêu của kiểm thử end-to-end

Một developer portal chỉ thực sự hoạt động khi người dùng có thể đăng nhập, tạo một thành phần phần mềm theo quy trình tự phục vụ, tìm thấy thành phần trong Software Catalog và đọc tài liệu kỹ thuật của chính thành phần đó. Các bước này đi qua nhiều plugin và dịch vụ: Identity Provider, Backstage frontend/backend, Scaffolder, SCM, Catalog, TechDocs generator và file storage.

Kiểm thử end-to-end (E2E) xác nhận luồng đó từ góc nhìn của người dùng trong trình duyệt thật. Bài test không chỉ kiểm tra một hàm hay một API riêng lẻ; nó kiểm tra các hệ thống được cấu hình cùng nhau có tạo ra kết quả mà developer cần hay không.

Trong module **DEVOPS_BACKSTAGE**, luồng chính cần xác minh:

1. Người dùng đăng nhập qua Identity Provider và được ánh xạ thành Backstage identity.
2. Người dùng mở Software Templates và chọn template tạo service.
3. Người dùng nhập thông tin, review và chạy template.
4. Scaffolder tạo repository cùng các file cần thiết, bao gồm Catalog descriptor và TechDocs source.
5. Catalog nhận Component mới và hiển thị entity detail.
6. TechDocs tạo hoặc đọc site đã publish và hiển thị nội dung đúng với Component vừa tạo.

Kết quả mong đợi là một Component có thể tìm thấy trong Catalog và có trang TechDocs đọc được sau khi workflow hoàn tất.

## 2. E2E khác gì unit test và integration test?

Ba tầng test trả lời ba câu hỏi khác nhau:

| Tầng | Phạm vi | Ví dụ | Tốc độ và chi phí |
| --- | --- | --- | --- |
| Unit test | Một hàm, component hoặc processor | Kiểm tra validation của form hoặc Catalog processor | Nhanh, ít phụ thuộc |
| Integration test | Một số thành phần giao tiếp với nhau | Backend Scaffolder gọi action và trả task status | Trung bình |
| E2E test | Luồng người dùng xuyên frontend, backend và dịch vụ tích hợp | Login → Create Component → Catalog → TechDocs | Chậm hơn, cần môi trường gần thực tế |

E2E không thay thế unit/integration tests. Chỉ nên dùng E2E cho các hành trình quan trọng mà lỗi kết hợp giữa nhiều thành phần sẽ ảnh hưởng trực tiếp đến developer. Validation từng field, mapping relation hay xử lý error riêng vẫn nên được kiểm thử ở tầng thấp hơn.

## 3. Luồng cần kiểm thử và ranh giới hệ thống

| Bước | Thành phần | Kết quả cần xác nhận |
| --- | --- | --- |
| Sign-in | Auth frontend, auth backend, IdP, sign-in resolver | User đăng nhập được và có đúng Backstage identity |
| Chọn template | Scaffolder frontend, Catalog | Template đúng xuất hiện và mở được form |
| Chạy task | Scaffolder backend, action modules | Task hoàn tất, không có step thất bại |
| Publish source | GitHub/GitLab hoặc SCM | Repository được tạo trong test organization |
| Register entity | Catalog backend/provider | Component xuất hiện với entity reference dự kiến |
| Generate docs | TechDocs generator hoặc CI | Site được tạo và publish |
| Read docs | TechDocs frontend/backend/storage | Trang tài liệu tải được và có nội dung mong đợi |

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant UI as Backstage UI
    participant IdP as Identity Provider
    participant SF as Scaffolder
    participant SCM as Git provider
    participant Cat as Software Catalog
    participant TD as TechDocs

    Dev->>UI: Open portal
    UI->>IdP: Sign in
    IdP-->>UI: Authenticated identity
    Dev->>UI: Choose service template
    UI->>SF: Create task
    SF->>SCM: Create repository and publish files
    SCM-->>SF: Repository URL
    SF->>Cat: Register catalog-info.yaml
    Cat-->>UI: Component becomes available
    TD->>SCM: Read docs source
    TD-->>UI: Serve generated documentation
    Dev->>UI: Open Component Docs
    UI-->>Dev: Render TechDocs content
~~~

Các hệ thống có thể chạy bất đồng bộ. Task hoàn tất không nhất thiết có nghĩa Catalog đã xử lý xong entity hoặc TechDocs đã publish xong site. Test phải đợi từng trạng thái theo đúng ranh giới của nó.

## 4. Điều kiện tiên quyết của môi trường E2E

Chuẩn bị một môi trường riêng cho E2E, có cấu hình gần với staging nhưng dữ liệu và credential được giới hạn:

- Backstage frontend và backend chạy được bằng cấu hình E2E.
- Auth provider và sign-in resolver hoạt động với một test identity.
- Software Catalog, Scaffolder và TechDocs đã được cài và đăng ký.
- Có template chuyên dùng cho luồng E2E, tạo Component có TechDocs.
- SCM integration có quyền tạo repository trong test organization/project.
- Catalog có thể đọc repository vừa tạo.
- TechDocs generator và publisher/storage được cấu hình.
- Có cách dọn repository, entity và tài nguyên test sau khi chạy.

Không chạy E2E tạo repository bằng credential production có quyền rộng. Dùng test organization, namespace hoặc project riêng và token tối thiểu cần thiết.

## 5. Chuẩn hóa dữ liệu test

Mỗi lần chạy cần tạo Component name duy nhất để nhiều lần chạy không ghi đè nhau:

~~~ts
const runId = Date.now().toString();
const componentName = 'e2e-payments-' + runId;
const repositoryName = componentName;
~~~

Đưa run ID vào metadata hoặc một annotation dành riêng cho test nếu template cho phép:

~~~yaml
metadata:
  name: e2e-payments-1730000000000
  annotations:
    devops-backstage.example.com/e2e-run: '1730000000000'
~~~

Quy tắc dữ liệu:

- Dùng slug chữ thường, số và dấu gạch ngang.
- Dùng owner test có tồn tại trong Catalog.
- Repository nằm trong organization/project dành riêng cho test.
- Không dùng lại entity reference giữa các worker chạy song song.
- Ghi lại entity reference, task ID và repository URL để cleanup.
- Không đưa token hoặc thông tin đăng nhập vào test title, report hay log.

## 6. Chọn test identity và Identity Provider

E2E login cần kiểm tra cả UI sign-in lẫn ánh xạ identity ở backend. Dùng một account chuyên dụng trên IdP test tenant hoặc một provider test được cấu hình riêng cho môi trường E2E.

Account test nên có:

- Backstage User entity tương ứng trong Catalog.
- Owner hoặc Group phù hợp để chạy template.
- Quyền chạy template và đọc Component/TechDocs.
- Không có quyền admin hoặc quyền production không cần thiết.
- Credential được cấp qua secret variables của CI.

Nếu dùng GitHub OAuth, test có thể đi qua trang đăng nhập và consent của GitHub. Nếu dùng OIDC, selectors và các bước MFA sẽ phụ thuộc IdP. Giữ test provider flow sát cấu hình thực tế; không giả mạo Backstage token trong browser để bỏ qua sign-in resolver.

Guest provider chỉ phù hợp với local development. Không dùng guest identity làm bằng chứng rằng sign-in và user mapping production hoạt động.

## 7. Tổ chức Playwright E2E

Backstage app được tạo bằng create-app có thể có Playwright configuration và script E2E. Kiểm tra script trong package.json của workspace hiện tại; tài liệu CI của Backstage sử dụng lệnh:

~~~bash
yarn test:e2e
~~~

Một cấu trúc thư mục gợi ý:

~~~text
e2e/
  auth.setup.ts
  create-component-and-read-docs.spec.ts
playwright/
  .auth/
playwright.config.ts
~~~

Thư mục lưu browser state phải được thêm vào .gitignore:

~~~gitignore
playwright/.auth/
playwright-report/
test-results/
~~~

Browser storage state có thể chứa cookie, local storage và header đủ để impersonate test user. Không commit file đó, kể cả vào repository private.

## 8. Cấu hình Playwright

Ví dụ cấu hình Chromium, base URL và setup project xác thực:

~~~ts
import { defineConfig, devices } from '@playwright/test';

const baseURL =
  process.env.E2E_BASE_URL || 'http://localhost:3000';
const authFile = 'playwright/.auth/user.json';

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: {
    timeout: 15_000,
  },
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? 'list' : 'html',
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'setup',
      testMatch: /auth\.setup\.ts/,
    },
    {
      name: 'chromium',
      use: {
        ...devices['Desktop Chrome'],
        storageState: authFile,
      },
      dependencies: ['setup'],
    },
  ],
  webServer: process.env.E2E_START_LOCAL === 'true'
    ? {
        command: 'yarn start',
        url: baseURL,
        reuseExistingServer: !process.env.CI,
        timeout: 180_000,
      }
    : undefined,
});
~~~

Nếu chạy với Backstage đã deploy, đặt E2E_BASE_URL và không bật E2E_START_LOCAL. Nếu chạy local, webServer giúp Playwright khởi động app và chờ URL sẵn sàng. Điều chỉnh timeout theo thời gian startup thực tế của backend và plugin.

Không bật quá nhiều worker cho test tạo repository hoặc entity dùng chung. Khi cần chạy song song, mỗi worker phải có account, repository slug và dữ liệu độc lập.

## 9. Tạo authenticated browser state

Playwright khuyến nghị xác thực một lần trong setup project rồi tái sử dụng storage state cho các test cần đăng nhập. Với provider mở popup, đăng ký listener trước khi click để không bỏ lỡ popup.

Ví dụ minh họa cho GitHub OAuth:

~~~ts
import { test as setup, expect } from '@playwright/test';
import fs from 'node:fs/promises';

const authFile = 'playwright/.auth/user.json';

setup('sign in with the E2E identity', async ({ page }) => {
  await fs.mkdir('playwright/.auth', { recursive: true });
  await page.goto('/');

  const popupPromise = page.waitForEvent('popup');
  await page.getByRole('button', { name: /github/i }).click();
  const authPage = await popupPromise;

  await authPage.getByLabel('Username or email address')
    .fill(process.env.E2E_IDP_USERNAME!);
  await authPage.getByLabel('Password')
    .fill(process.env.E2E_IDP_PASSWORD!);
  await authPage.getByRole('button', { name: /sign in/i }).click();

  // Có thể cần thêm bước consent/MFA theo chính sách IdP test.
  await authPage.waitForEvent('close');

  await page.goto('/settings');
  await expect(page.getByText(process.env.E2E_EXPECTED_USER!))
    .toBeVisible();

  await page.context().storageState({ path: authFile });
});
~~~

Selectors của IdP phụ thuộc provider và ngôn ngữ giao diện. Với redirect flow, thực hiện các bước trên cùng page và chờ URL quay về Backstage thay vì đợi popup đóng. Nếu IdP có MFA, dùng test tenant hoặc flow tự động được IdP hỗ trợ; không tắt MFA của người dùng production để làm test dễ hơn.

## 10. Xác minh login và Backstage identity

Chỉ thấy trang chủ không đủ để kết luận user đã đăng nhập đúng. Cần kiểm tra:

- Trang sign-in đã biến mất.
- Profile hoặc Settings hiển thị account mong đợi.
- User entity reference được ánh xạ đúng theo sign-in resolver.
- User có thể truy cập Catalog và Create theo quyền được cấp.
- Refresh trang không làm mất session.
- Mở route cần authentication trực tiếp vẫn giữ đúng trạng thái.

Có thể kiểm tra profile bằng UI:

~~~ts
test('authenticated user can open settings', async ({ page }) => {
  await page.goto('/settings');
  await expect(page.getByText(process.env.E2E_EXPECTED_USER!))
    .toBeVisible();
});
~~~

Đừng assertion vào access token hoặc cookie value. Test danh tính qua UI và hành vi được phép của user; token là dữ liệu nhạy cảm và có thể thay đổi định dạng giữa các version.

## 11. Chuẩn bị Software Template dành cho E2E

Để test ổn định, nên có template riêng như `e2e-service-with-docs`. Template này cần:

- Parameters có label rõ ràng để Playwright định vị bằng accessible name.
- Owner được chọn từ User/Group test đã tồn tại.
- Tên Component và repository có thể thay đổi theo run ID.
- Các steps tạo skeleton, publish SCM và register Catalog entity.
- Skeleton luôn chứa Catalog descriptor và TechDocs files.
- Output có repository URL và entity reference hoặc link mở Catalog.

Không nên phụ thuộc vào template demo hoặc template của nhóm khác nếu nội dung và labels có thể thay đổi mà test không được cập nhật. Template E2E nên là contract được quản lý cùng portal.

## 12. Bộ file mà template cần tạo

Repository của Component cần có ít nhất:

~~~text
payments-api/
  catalog-info.yaml
  mkdocs.yml
  docs/
    index.md
    operations.md
~~~

Ví dụ Catalog descriptor:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ values.componentName }}
  description: E2E component created by DEVOPS_BACKSTAGE
  annotations:
    backstage.io/techdocs-ref: dir:.
spec:
  type: service
  lifecycle: experimental
  owner: ${{ values.owner }}
~~~

Ví dụ MkDocs config:

~~~yaml
site_name: ${{ values.componentName }}
site_description: Documentation generated by the E2E template
nav:
  - Home: index.md
  - Operations: operations.md
plugins:
  - techdocs-core
~~~

Ví dụ nội dung tài liệu:

~~~markdown
# ${{ values.componentName }}

Welcome to the DEVOPS_BACKSTAGE E2E documentation.

E2E_DOC_MARKER: ${{ values.componentName }}

## Getting started

This page was generated by the service template.
~~~

Unique marker giúp test xác nhận đúng tài liệu thuộc đúng Component, tránh trường hợp trang TechDocs cũ hoặc nội dung cache được hiển thị.

## 13. Mở Create và chọn template

Software Templates xuất hiện tại route /create. Playwright nên dùng role/label thay cho CSS selector phụ thuộc cấu trúc DOM.

Ví dụ:

~~~ts
await page.goto('/create');

await expect(
  page.getByRole('heading', { name: /service with techdocs/i }),
).toBeVisible();

await page.getByRole('button', { name: /choose/i }).click();
~~~

Nếu template card không dùng heading/button như ví dụ, dùng accessible name thực tế của template hoặc thêm data-testid ổn định trong phần UI do tổ chức quản lý. Không dùng selector kiểu .MuiCard-root:nth-child(2) vì thay đổi layout có thể làm test hỏng dù chức năng vẫn đúng.

## 14. Điền parameters và review

Giả sử template có các field Component name, Owner và Repository:

~~~ts
await page.getByLabel('Component name').fill(componentName);
await page.getByLabel('Repository name').fill(repositoryName);
await page.getByLabel('Owner').fill('group:default/platform-team');

await page.getByRole('button', { name: /next/i }).click();

await expect(
  page.getByRole('heading', { name: /review/i }),
).toBeVisible();

await expect(page.getByText(componentName)).toBeVisible();
await page.getByRole('button', { name: /create/i }).click();
~~~

Owner picker có thể là autocomplete chứ không phải input text; khi đó mở danh sách và chọn option đúng. Kiểm tra dữ liệu trên Review page trước khi submit để test không vô tình tạo repository sai organization hoặc sai tên.

## 15. Chờ Scaffolder task hoàn tất

Sau khi submit, Scaffolder tạo task và frontend hiển thị tiến trình. Các bước có thể gồm fetch skeleton, render template, publish repository, register entity và tạo TechDocs metadata.

~~~ts
await expect(
  page.getByText(/task completed|completed successfully/i),
).toBeVisible({ timeout: 120_000 });

await expect(
  page.getByRole('link', { name: /repository/i }),
).toBeVisible();

await expect(
  page.getByRole('link', { name: /open in catalog/i }),
).toBeVisible();
~~~

Nếu task thất bại, lưu task ID, mở step log và xác định action lỗi. Không chỉ kiểm tra nút Create đã được click. Task status cần đạt trạng thái thành công và các output quan trọng phải có giá trị.

Thời gian timeout phụ thuộc SCM API, task queue và số steps. Dùng deadline hợp lý; không tăng timeout vô hạn để che lỗi integration.

## 16. Xác minh repository output

Sau khi Scaffolder hoàn tất, kiểm tra repository URL và các file mà template đã publish:

- Repository thuộc test organization/project.
- Repository name khớp run ID.
- Có catalog-info.yaml với kind Component và metadata.name mong đợi.
- Có backstage.io/techdocs-ref.
- Có mkdocs.yml.
- Có docs/index.md và unique marker.

Có thể kiểm tra nội dung repository qua link trong trang task hoặc SCM API bằng test credential riêng. Không cần tải toàn bộ repository nếu mục tiêu E2E là xác nhận đường đi của user; chỉ kiểm tra các file quan trọng.

Nếu repository được tạo thành công nhưng thiếu docs files, lỗi nằm ở template skeleton/render/publish. Nếu files có trong repository nhưng TechDocs chưa hiển thị, tiếp tục kiểm tra Catalog annotation, generator và publisher.

## 17. Đợi Component xuất hiện trong Catalog

Scaffolder có thể register location trước khi Catalog hoàn tất đọc descriptor và xử lý entity. Catalog ingestion có tính bất đồng bộ; do đó không giả định entity có ngay khi task hoàn tất.

Mở entity qua link Open in Catalog nếu task output cung cấp. Nếu test điều hướng trực tiếp, route entity detail thường có dạng:

~~~text
/catalog/{namespace}/{kind}/{name}
~~~

Ví dụ:

~~~ts
const entityPath =
  '/catalog/default/component/' + componentName;

await expect.poll(
  async () => {
    await page.goto(entityPath);
    return page.getByRole('heading', { name: componentName })
      .isVisible()
      .catch(() => false);
  },
  {
    timeout: 120_000,
    intervals: [500, 1_000, 2_000],
  },
).toBe(true);
~~~

Đường dẫn có thể khác nếu app tùy chỉnh route hoặc namespace. Dùng route ref thực tế của Catalog trong app. Polling giúp chờ Catalog eventual consistency; không dùng một sleep cố định rồi giả định entity đã được stitch.

## 18. Xác minh entity detail

Khi Component xuất hiện, kiểm tra các field quan trọng:

- Tên Component đúng với run ID.
- Kind là Component.
- Owner là Group/User test dự kiến.
- Lifecycle/type đúng với template.
- Repository link trỏ tới repository mới.
- TechDocs annotation được nhận diện và trang Docs xuất hiện.

Không chỉ kiểm tra tiêu đề. Một Component có thể xuất hiện trong Catalog nhưng thiếu annotation TechDocs hoặc owner do template tạo descriptor sai.

## 19. Hiểu hai chế độ tạo TechDocs

E2E cần biết TechDocs của môi trường đang chạy theo chế độ nào:

| Chế độ | Cách tạo site | Điều test phải chờ |
| --- | --- | --- |
| Basic/local builder | TechDocs backend chuẩn bị source và tạo site trong Backstage runtime | Request đọc docs có thể kích hoạt generation; chờ site render |
| Recommended/external builder | CI/CD tạo site và publish lên storage bên ngoài; Backstage đọc site đã publish | Chờ pipeline publish thành công và artifact sẵn sàng |

Với Recommended deployment, TechDocs backend thường ở read-only mode (techdocs.builder: external). E2E không nên kỳ vọng mở trang Docs sẽ tự chạy generator. Phải có bước CI publish artifact hoặc fixture site được chuẩn bị trước.

## 20. Kiểm tra TechDocs source contract

TechDocs cần nguồn tài liệu gắn với Catalog entity. Những điểm quan trọng:

- backstage.io/techdocs-ref xác định vị trí source; dir:. thường dùng khi catalog-info.yaml, mkdocs.yml và docs/ nằm cùng root repository.
- mkdocs.yml định nghĩa site name, navigation và plugin.
- docs/index.md là entry point tối thiểu.
- Navigation phải trỏ tới file thực sự tồn tại.
- MkDocs build phải thành công trước khi site có thể đọc được.

Nếu annotation dùng url: hoặc dir:./sub-folder, source phải trỏ tới đúng thư mục chứa mkdocs.yml và docs directory. Test cần xác minh cả annotation lẫn layout thực tế của repository.

## 21. Chờ TechDocs generation/publishing

Với Basic mode, trang đọc có thể kích hoạt bước prepare/generate/publish. Dùng một timeout riêng cho TechDocs vì bước này có thể chậm hơn Catalog ingestion.

Với Recommended mode, CI workflow nên:

1. Lấy source repository vừa được tạo.
2. Chạy TechDocs CLI/container để build site.
3. Publish site vào storage đã cấu hình.
4. Ghi lại build result và Component entity reference.
5. Chỉ đánh dấu test fixture sẵn sàng sau khi publish thành công.

Trong E2E test, đợi tín hiệu pipeline hoàn tất hoặc kiểm tra artifact metadata/object tồn tại bằng test harness. Không chờ bằng một khoảng sleep cố định.

## 22. Mở trang TechDocs và xác minh nội dung

TechDocs page thường có route dạng:

~~~text
/docs/{namespace}/{kind}/{name}
~~~

Từ Component entity page, ưu tiên click tab Docs/TechDocs do Backstage render. Điều này kiểm tra người dùng có thể tìm và mở tài liệu từ ngữ cảnh Component.

~~~ts
await page.getByRole('tab', { name: /docs|techdocs/i }).click();

await expect(
  page.getByRole('heading', { name: componentName }),
).toBeVisible({ timeout: 60_000 });

await expect(
  page.getByText('E2E_DOC_MARKER: ' + componentName),
).toBeVisible({ timeout: 60_000 });

await expect(
  page.getByRole('link', { name: /operations/i }),
).toBeVisible();
~~~

Tên tab và heading phụ thuộc TechDocs frontend version và customization của app. Dùng accessible name thực tế; unique marker là assertion quan trọng để chứng minh nội dung vừa tạo đã được phục vụ.

## 23. Kiểm tra trang tài liệu tải đầy đủ

Không chỉ xác nhận text có mặt. Nên kiểm tra:

- Reader page không hiển thị lỗi TechDocs hoặc trang Not Found.
- Heading và unique marker đúng Component.
- Navigation link mở đúng tài liệu phụ.
- Ảnh, CSS hoặc asset quan trọng không trả 404.
- Không có JavaScript console error nghiêm trọng.
- Không có request TechDocs backend/storage bị 401/403/5xx.

Tránh dùng networkidle làm điều kiện duy nhất vì app có thể có polling hoặc request nền. Chờ các phần tử nội dung cụ thể xuất hiện và kiểm tra các response quan trọng.

## 24. Một E2E test xuyên suốt

Ví dụ test kết hợp các bước. Tên template, labels và route phải khớp với app đã cấu hình:

~~~ts
import { test, expect } from '@playwright/test';

test('developer creates a service and reads its TechDocs', async ({ page }) => {
  const componentName = 'e2e-payments-' + Date.now();
  const repositoryName = componentName;

  await page.goto('/create');
  await expect(page.getByRole('heading', {
    name: /service with techdocs/i,
  })).toBeVisible();
  await page.getByRole('button', { name: /choose/i }).click();

  await page.getByLabel('Component name').fill(componentName);
  await page.getByLabel('Repository name').fill(repositoryName);
  await page.getByLabel('Owner').fill('group:default/platform-team');

  await page.getByRole('button', { name: /next/i }).click();
  await expect(page.getByRole('heading', { name: /review/i }))
    .toBeVisible();
  await expect(page.getByText(componentName)).toBeVisible();

  await page.getByRole('button', { name: /^create$/i }).click();
  await expect(page.getByText(/task completed|completed successfully/i))
    .toBeVisible({ timeout: 120_000 });

  const entityPath =
    '/catalog/default/component/' + componentName;

  await expect.poll(
    async () => {
      await page.goto(entityPath);
      return page.getByRole('heading', { name: componentName })
        .isVisible()
        .catch(() => false);
    },
    { timeout: 120_000, intervals: [500, 1_000, 2_000] },
  ).toBe(true);

  await expect(page.getByRole('tab', { name: /docs|techdocs/i }))
    .toBeVisible();
  await page.getByRole('tab', { name: /docs|techdocs/i }).click();

  await expect(
    page.getByText('E2E_DOC_MARKER: ' + componentName),
  ).toBeVisible({ timeout: 120_000 });
});
~~~

Đây là skeleton minh họa. Nếu template tạo repository qua SCM, cần đảm bảo test organization, token và TechDocs publishing pipeline đã sẵn sàng. Nếu route entity hoặc Docs tab được tùy chỉnh, thay bằng route/accessibility contract của app.

## 25. Xử lý parallel execution và cleanup

Test tạo Component và repository có side effects. Nếu nhiều test chạy cùng lúc với cùng repository name hoặc cùng account, chúng có thể ghi đè hoặc đọc nhầm dữ liệu của nhau.

Các biện pháp:

- Sinh slug riêng cho từng test/worker.
- Giới hạn workers nếu SCM hoặc IdP có rate limit thấp.
- Không dùng chung entity reference giữa các test.
- Ghi lại repository URL, task ID và entity reference.
- Dùng cleanup job xóa test repository và unregister test location/entity nếu policy cho phép.
- Chỉ cleanup tài nguyên có annotation hoặc prefix thuộc E2E.
- Nếu cleanup thất bại, ghi báo cáo để xử lý; không xóa resource không thuộc test run.

Có thể giữ lại test data trong một thời gian ngắn để debug, sau đó cleanup theo TTL. Không dùng repository production làm fixture có thể bị xóa.

## 26. Negative scenarios cần có

Ngoài happy path, thêm một số luồng thất bại quan trọng:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User chưa đăng nhập mở route được bảo vệ | Được chuyển tới sign-in hoặc bị từ chối theo app config |
| User đăng nhập nhưng không có quyền chạy template | Không tạo task |
| Template input sai | Validation hiển thị lỗi, không tạo repository |
| SCM token hết hạn | Task thất bại ở publish step, log không lộ token |
| Catalog không đọc được repository | Component chưa xuất hiện và có processing error có thể chẩn đoán |
| Thiếu TechDocs annotation | Docs tab không được hiển thị hoặc trang thông báo chưa cấu hình |
| MkDocs build lỗi | TechDocs không hiển thị nội dung cũ như thể build mới thành công |
| Storage trả 403/404 | Reader báo lỗi phù hợp, trace chỉ rõ nguồn |
| User không có quyền đọc docs | Request bị từ chối theo chính sách dữ liệu |

Negative tests nên độc lập với happy path để lỗi của một case không làm bẩn trạng thái test khác.

## 27. Kiểm tra authorization trong E2E

E2E cần xác nhận user identity thực sự được dùng để áp dụng quyền:

- Test account có quyền tạo template có thể chạy task.
- Test account không có quyền không thể chạy action nhạy cảm.
- User chỉ đọc được Component/TechDocs nằm trong phạm vi policy.
- Frontend ẩn nút không được xem là kiểm soát duy nhất; thử gọi route/API qua browser nếu test permission.
- Service credential của Scaffolder/TechDocs không vô tình biến mọi user thành người có quyền admin.

Đừng chỉ dùng một account admin cho mọi E2E. Account admin có thể che giấu lỗi permission và ownership mà developer thông thường sẽ gặp.

## 28. Chẩn đoán lỗi theo từng chặng

| Triệu chứng | Vị trí cần kiểm tra |
| --- | --- |
| Sign-in popup không mở | SignInPage provider config, browser popup policy, redirect URL |
| IdP xác thực thành công nhưng Backstage quay lại sign-in | Auth backend callback, resolver, User entity mapping, cookie/state |
| User vào được portal nhưng không thấy Create | Scaffolder frontend route, template Catalog registration, permission |
| Template không xuất hiện | Template entity, Catalog rules, ownership/visibility |
| Task thất bại | Task step log, action registration, SCM integration, token scopes |
| Task thành công nhưng Catalog không có entity | catalog-info.yaml, catalog:register, Catalog location rules và processing status |
| Entity có nhưng thiếu Docs tab | backstage.io/techdocs-ref, TechDocs frontend/backend plugin |
| Docs tab có nhưng trang trắng | Generator, storage publisher, source URL, MkDocs nav |
| Docs cũ vẫn xuất hiện | Build/publish chưa hoàn tất, artifact version hoặc cache |
| Test chập chờn | Dùng fixed sleep, selector không ổn định, shared test data hoặc upstream rate limit |

Điều tra theo request/task ID và run ID. Tách lỗi sign-in, Scaffolder, Catalog và TechDocs để không nhầm lỗi ở bước trước với lỗi ở bước sau.

## 29. Bảo vệ credential và dữ liệu E2E

E2E thường cần IdP credentials, SCM token và đôi khi storage credentials. Bảo vệ chúng như secret production:

- Chỉ cấp quyền cho test tenant/organization/bucket.
- Đưa secrets qua CI secret store hoặc environment variables.
- Không log giá trị secret, browser storage state hoặc Authorization headers.
- Không đưa secret vào template parameters hoặc repository output.
- Xóa storage state sau khi job kết thúc nếu runner được tái sử dụng.
- Rotate token và thu hồi account khi không còn sử dụng.
- Giữ test artifacts có thời hạn và hạn chế quyền truy cập.

Không lưu screenshot/video chứa thông tin cá nhân hoặc dữ liệu nhạy cảm vào nơi công khai. Nếu report cần lưu lâu, áp dụng access control và retention phù hợp.

## 30. Tích hợp E2E vào CI

Backstage CI template có thể tích hợp Playwright bằng script E2E. Một pipeline tổng quát:

~~~yaml
steps:
  - name: Install dependencies
    run: yarn install --immutable

  - name: Run unit and integration tests
    run: yarn backstage-cli repo test

  - name: Build Backstage
    run: yarn build:all

  - name: Run end-to-end tests
    run: yarn test:e2e
    env:
      E2E_BASE_URL: http://localhost:3000
      E2E_IDP_USERNAME: ${{ secrets.E2E_IDP_USERNAME }}
      E2E_IDP_PASSWORD: ${{ secrets.E2E_IDP_PASSWORD }}
      E2E_EXPECTED_USER: ${{ vars.E2E_EXPECTED_USER }}
~~~

Đây là ví dụ pipeline minh họa; CI runner phải khởi động Backstage và các dependency trước E2E step. Nếu dùng environment đã deploy, E2E_BASE_URL trỏ tới environment đó. Secret syntax cần điều chỉnh theo GitHub Actions, GitLab CI, Azure DevOps hoặc hệ thống CI thực tế.

Nên chạy:

- Unit/integration tests ở mọi pull request.
- E2E smoke flow khi có thay đổi Auth, Scaffolder, Catalog, TechDocs hoặc app routing.
- E2E full suite trên staging theo lịch hoặc trước release.
- Cross-browser tests khi có nhu cầu hỗ trợ browser cụ thể.

## 31. Thu thập artifacts và báo cáo

Khi test fail, cần đủ dữ liệu để tái hiện:

- Playwright trace.
- Screenshot và video khi fail.
- Browser console errors.
- Failed network requests và HTTP status.
- Backstage task ID và failed step.
- Component entity reference.
- Repository URL.
- TechDocs build/publish run ID.
- E2E run ID và timestamp.

Trace có thể chứa DOM, request data hoặc thông tin phiên. Giới hạn quyền truy cập và retention. Trước khi đính kèm report vào ticket công khai, kiểm tra và loại bỏ dữ liệu nhạy cảm.

## 32. Bài thực hành

Xây dựng E2E flow cho DEVOPS_BACKSTAGE:

1. Chuẩn bị IdP test account và Backstage User entity tương ứng.
2. Cấu hình sign-in resolver và xác minh profile trong Settings.
3. Tạo template e2e-service-with-docs có parameters ổn định.
4. Template tạo Component descriptor, MkDocs config và docs/index.md.
5. Cấu hình SCM test organization và credential giới hạn quyền.
6. Cấu hình TechDocs Basic hoặc Recommended mode cho test environment.
7. Tạo Playwright setup project để đăng nhập và lưu storage state.
8. Viết test mở Create, chọn template, nhập parameters và Review.
9. Chạy task và xác nhận Scaffolder hoàn tất.
10. Xác minh repository có Catalog descriptor và TechDocs source.
11. Chờ Catalog entity xuất hiện qua UI.
12. Mở Docs tab của Component và kiểm tra unique marker.
13. Chạy một negative test với user không có quyền tạo template.
14. Lưu trace/report khi fail.
15. Cleanup repository và test data theo run ID.
16. Đưa yarn test:e2e vào CI cho staging hoặc E2E environment.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| Login | IdP xác thực và resolver ánh xạ đúng user | ... |
| Session | Refresh route không làm mất session | ... |
| Template | Template E2E xuất hiện và mở form | ... |
| Task | Scaffolder hoàn tất tất cả steps | ... |
| Repository | SCM tạo đúng repository trong test org | ... |
| Catalog | Component có đúng entity reference/owner | ... |
| TechDocs source | Annotation, mkdocs.yml và docs/index.md tồn tại | ... |
| TechDocs publish | Build và storage artifact sẵn sàng | ... |
| TechDocs reader | Nội dung marker hiển thị đúng Component | ... |
| Authorization | User không đủ quyền không tạo được task | ... |
| Cleanup | Chỉ tài nguyên thuộc E2E run bị xóa | ... |

## 33. Checklist trước khi merge hoặc release

- [ ] E2E environment có Backstage, IdP, SCM, Catalog, Scaffolder và TechDocs.
- [ ] Sign-in resolver ánh xạ đúng test identity.
- [ ] Không dùng guest provider làm bằng chứng cho production login.
- [ ] Playwright setup project tạo storage state an toàn.
- [ ] playwright/.auth/ và test artifacts nhạy cảm nằm trong .gitignore.
- [ ] Template E2E có labels/accessible names ổn định.
- [ ] Mỗi run tạo Component/repository name duy nhất.
- [ ] Scaffolder task phải đạt trạng thái thành công.
- [ ] Repository có catalog-info.yaml và đúng entity metadata.
- [ ] backstage.io/techdocs-ref trỏ đúng source.
- [ ] mkdocs.yml và docs/index.md tồn tại.
- [ ] Catalog entity được chờ bằng polling có deadline.
- [ ] Test xác minh entity detail, owner và repository link.
- [ ] TechDocs Basic/Recommended mode được xử lý đúng.
- [ ] Recommended mode chờ CI publish artifact trước khi đọc.
- [ ] TechDocs reader hiển thị unique marker của Component.
- [ ] Có negative test cho login, permission, task và docs failure.
- [ ] E2E credentials có scope tối thiểu và không bị ghi vào log.
- [ ] Parallel tests không chia sẻ entity/repository name.
- [ ] Cleanup chỉ xóa tài nguyên có run ID/prefix thuộc test.
- [ ] CI lưu trace/report có kiểm soát quyền truy cập.

Người học hoàn thành chủ đề **Kiểm thử — Kiểm tra luồng đăng nhập, tạo thành phần và đọc TechDocs từ đầu đến cuối** khi có thể thiết lập test identity, tự động hóa sign-in, chạy Software Template, xác nhận Component được đăng ký trong Catalog và đọc đúng TechDocs content trên trình duyệt thật. Đây là bằng chứng tích hợp quan trọng cho **DEVOPS_BACKSTAGE**: developer có thể đi từ danh tính đã xác thực tới một service mới có Catalog metadata và tài liệu kỹ thuật truy cập được.

## Tài liệu tham khảo

- [Backstage — Setting up CI](https://backstage.io/docs/getting-started/ci/)
- [Backstage — Logging into Backstage](https://backstage.io/docs/getting-started/logging-in/)
- [Backstage — Authentication in Backstage](https://backstage.io/docs/auth/)
- [Backstage — Create a Component](https://backstage.io/docs/getting-started/create-a-component/)
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/)
- [Backstage — Creating and Publishing TechDocs](https://backstage.io/docs/features/techdocs/creating-and-publishing/)
- [Backstage — TechDocs How-To Guides](https://backstage.io/docs/features/techdocs/how-to-guides/)
- [Backstage — TechDocs Configuration](https://backstage.io/docs/features/techdocs/configuration/)
- [Backstage — Frontend Plugin Testing](https://backstage.io/docs/next/golden-path/plugins/frontend/testing/)
- [Playwright — Authentication](https://playwright.dev/docs/auth)
- [Playwright — Test Configuration](https://playwright.dev/docs/test-configuration)
