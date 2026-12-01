# Sử dụng config, logger, discovery và URL reader

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của core services và dependency injection trong New Backend System.
- Khai báo dependency tới rootConfig, logger, discovery và urlReader trong backend plugin.
- Đọc cấu hình bắt buộc, tùy chọn và cấu hình lồng nhau bằng các typed getter.
- Ghi log theo level và bổ sung metadata để truy vết hoạt động của plugin.
- Tìm địa chỉ nội bộ hoặc địa chỉ bên ngoài của backend plugin khác bằng Discovery Service.
- Phân biệt service discovery với Catalog entity discovery và URL Reader.
- Đọc file, thư mục và tìm file trong GitHub/GitLab/Bitbucket bằng URL Reader.
- Cấu hình integration, allowlist và bảo vệ URL Reader trước SSRF hoặc rò rỉ nội dung.
- Kết hợp các core services trong plugin Runbooks của DEVOPS_BACKSTAGE.

## 1. Core services trong New Backend System

Backstage New Backend System cung cấp các dịch vụ nền tảng để plugin dùng chung những khả năng như đọc cấu hình, ghi log, truy cập database, xác thực, lập lịch và đọc nội dung từ hệ thống bên ngoài. Các dịch vụ này được gọi là **core services**.

Một plugin không tự khởi tạo logger, config loader hay URL reader riêng. Plugin khai báo service mà nó cần, sau đó backend framework inject implementation phù hợp vào hàm khởi tạo.

Ví dụ, backend plugin runbooks trong DEVOPS_BACKSTAGE có thể cần:

- rootConfig để đọc URL repository và giới hạn nguồn runbook.
- logger để ghi lại quá trình tải tài liệu và lỗi đồng bộ.
- discovery để tìm địa chỉ nội bộ của Catalog hoặc plugin khác.
- urlReader để đọc file index và tài liệu từ GitHub/GitLab có cấu hình integration.

```mermaid
flowchart TD
    A[Backstage backend] --> B[Dependency injection]
    B --> C[Runbooks backend plugin]
    C --> D[rootConfig]
    C --> E[logger]
    C --> F[discovery]
    C --> G[urlReader]
    D --> H[app-config.yaml]
    E --> I[Backend log pipeline]
    F --> J[Plugin endpoints]
    G --> K[GitHub / GitLab / Bitbucket / URL allowlist]
```

Các core service reference được export từ package @backstage/backend-plugin-api thông qua namespace coreServices. Một số service có scope root và được dùng chung trong backend; một số service có scope plugin và được tạo riêng cho từng plugin. rootConfig là root-scoped service; logger, discovery và urlReader là các service mà plugin thường khai báo làm dependency trong init.

### 1.1. Khai báo dependency trong backend plugin

Trong New Backend System, plugin được tạo bằng createBackendPlugin. Hàm register khai báo phần mở rộng và đăng ký hàm khởi tạo qua registerInit. Thuộc tính deps mô tả các service mà plugin yêu cầu:

```ts
import {
  coreServices,
  createBackendPlugin,
} from '@backstage/backend-plugin-api';

export const runbooksPlugin = createBackendPlugin({
  pluginId: 'runbooks',
  register(env) {
    env.registerInit({
      deps: {
        config: coreServices.rootConfig,
        logger: coreServices.logger,
      },
      async init({ config, logger }) {
        const sourceConfigured = config.has('runbooks.source.url');
        logger.info('Runbooks backend plugin initialized', {
          sourceConfigured,
        });
      },
    });
  },
});
```

Backend đảm bảo service dependency được khởi tạo trước khi gọi init. Plugin nhận đúng interface đã khai báo, không cần biết implementation được tạo ở đâu hoặc backend đang chạy trên một process hay nhiều instance.

### 1.2. Vì sao nên dùng dependency injection?

- **Dễ kiểm thử:** test có thể cung cấp implementation giả cho từng service.
- **Dễ thay đổi hạ tầng:** operator có thể thay implementation của service mà không sửa logic plugin.
- **Giữ ranh giới plugin:** plugin chỉ nhận những service đã khai báo.
- **Dễ đọc:** danh sách deps cho biết plugin cần những khả năng nào.

Không khởi tạo trực tiếp implementation nội bộ của core service hoặc truy cập singleton toàn cục. Hãy dùng service reference mà framework cung cấp.

## 2. Đọc cấu hình bằng Root Config Service

### 2.1. Vai trò của rootConfig

coreServices.rootConfig cung cấp quyền đọc cấu hình đã được Backstage nạp từ các file app-config.yaml và các nguồn cấu hình được cấu hình cho backend. Đây là root-scoped service, nên các plugin có thể đọc những nhánh cấu hình được cấp cho ứng dụng.

Mỗi plugin nên có một namespace cấu hình riêng để tránh trùng key với plugin khác. Ví dụ:

```yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/main/index.yaml
    refreshIntervalMinutes: 15
  display:
    includeDrafts: false
    maxItems: 200
```

Ở đây:

- runbooks.source.url xác định file index của runbook.
- runbooks.source.refreshIntervalMinutes là khoảng thời gian đồng bộ.
- runbooks.display.includeDrafts điều khiển việc hiển thị bản nháp.
- runbooks.display.maxItems giới hạn số mục được xử lý.

### 2.2. Đọc giá trị bắt buộc và tùy chọn

Trong Config/RootConfigService, nên dùng typed getter để xác định kiểu dữ liệu:

| Phương thức | Kết quả | Hành vi khi thiếu key |
| --- | --- | --- |
| getString(key) | string | Ném lỗi. |
| getNumber(key) | number | Ném lỗi. |
| getBoolean(key) | boolean | Ném lỗi. |
| getConfig(key) | Config con | Ném lỗi. |
| getStringArray(key) | string[] | Ném lỗi. |
| getOptionalString(key) | string hoặc undefined | Trả undefined. |
| getOptionalNumber(key) | number hoặc undefined | Trả undefined. |
| getOptionalBoolean(key) | boolean hoặc undefined | Trả undefined. |
| getOptionalConfig(key) | Config hoặc undefined | Trả undefined. |

Các phương thức optional vẫn kiểm tra kiểu. Ví dụ getOptionalNumber sẽ báo lỗi nếu giá trị tồn tại nhưng được khai báo thành chuỗi.

Ví dụ:

```ts
const runbooksConfig = config.getConfig('runbooks');
const sourceConfig = runbooksConfig.getConfig('source');
const sourceUrl = sourceConfig.getString('url');
const refreshMinutes =
  sourceConfig.getOptionalNumber('refreshIntervalMinutes') ?? 15;

const displayConfig = runbooksConfig.getOptionalConfig('display');
const includeDrafts =
  displayConfig?.getOptionalBoolean('includeDrafts') ?? false;
const maxItems = displayConfig?.getOptionalNumber('maxItems') ?? 200;
```

getConfig phù hợp với nhánh bắt buộc phải có. getOptionalConfig phù hợp với nhánh có thể vắng mặt và cho phép plugin dùng giá trị mặc định. Không dùng config.get() không có kiểu chỉ để lấy nhanh object JSON khi typed getter đã đáp ứng nhu cầu.

### 2.3. Xác thực cấu hình khi khởi tạo

Đọc cấu hình bắt buộc trong bước khởi tạo giúp phát hiện sớm lỗi cấu hình:

```ts
const sourceConfig = config.getConfig('runbooks.source');
const sourceUrl = sourceConfig.getString('url');
const refreshMinutes =
  sourceConfig.getOptionalNumber('refreshIntervalMinutes') ?? 15;

if (!Number.isInteger(refreshMinutes) || refreshMinutes < 1) {
  throw new Error(
    'runbooks.source.refreshIntervalMinutes must be a positive integer',
  );
}

const parsedSourceUrl = new URL(sourceUrl);
if (parsedSourceUrl.protocol !== 'https:') {
  throw new Error('Runbook source URL must use HTTPS');
}
```

Kiểm tra URL và giới hạn nghiệp vụ ngay khi đọc config giúp tránh tạo scheduled task hoặc request với giá trị không hợp lệ. Những validation này là quy tắc của plugin; URL Reader vẫn áp dụng integration và allowlist của backend khi đọc URL.

### 2.4. Đưa secret vào cấu hình

Không ghi token thật vào file cấu hình được commit. Dùng biến môi trường hoặc secret manager của môi trường triển khai:

```yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/main/index.yaml
    token: ${RUNBOOKS_GITHUB_TOKEN}
```

Biến môi trường phải được cấp cho backend process thông qua secret store của môi trường. Không đưa giá trị secret vào frontend config, Catalog entity, response API, log hoặc lỗi trả về cho người dùng.

Nếu URL Reader dùng GitHub/GitLab integration có sẵn, nên cấu hình credential trong integrations để URL Reader tự chọn reader và xác thực theo host. Chỉ tạo một token riêng trong namespace plugin khi API nguồn thực sự cần credential riêng.

### 2.5. Cấu hình nhiều môi trường

Có thể đặt giá trị chung trong app-config.yaml và ghi đè theo môi trường trong file cấu hình tương ứng:

```yaml
# app-config.yaml
runbooks:
  source:
    refreshIntervalMinutes: 15
  display:
    includeDrafts: false
```

```yaml
# app-config.production.yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/main/index.yaml
```

```yaml
# app-config.local.yaml
runbooks:
  source:
    url: https://github.com/acme/platform-runbooks/blob/development/index.yaml
```

Giữ khác biệt môi trường ở cấu hình. Không hard-code branch, hostname hoặc endpoint production trong code plugin.

## 3. Ghi log bằng Logger Service

### 3.1. Plugin logger và root logger

Backstage có hai logger service:

- Plugin logger: lấy qua coreServices.logger. Logger này gắn plugin ID vào metadata của log entry, giúp phân biệt log từ runbooks, catalog, auth hoặc plugin khác.
- Root logger: lấy qua coreServices.rootLogger. Đây là logger nền được dùng bởi root services và phù hợp khi triển khai hoặc tùy chỉnh logging ở cấp backend.

Trong backend plugin thông thường, ưu tiên coreServices.logger. Không cần tự thêm plugin ID vào từng thông điệp vì logger đã gắn metadata plugin.

### 3.2. Các log level

LoggerService cung cấp các phương thức:

| Level | Mục đích | Ví dụ |
| --- | --- | --- |
| debug | Chi tiết phục vụ điều tra lỗi. | URL host đã chọn, số trang dữ liệu, cache hit/miss. |
| info | Sự kiện vận hành bình thường. | Plugin khởi tạo, đồng bộ hoàn tất, số runbook đã đọc. |
| warn | Tình huống bất thường nhưng hệ thống vẫn có thể tiếp tục. | Nguồn tạm thời không sẵn sàng, bỏ qua một bản ghi không hợp lệ. |
| error | Thao tác thất bại cần xử lý. | Không thể đọc repository, API trả lỗi hoặc đồng bộ thất bại. |

Ví dụ:

```ts
logger.debug('Loading runbook source', {
  sourceHost: new URL(sourceUrl).host,
});

logger.info('Runbook index loaded', {
  documentCount: runbooks.length,
});

logger.warn('Runbook has no owner', {
  runbookId: runbook.id,
});

logger.error('Unable to load runbook index', error);
```

Logger hỗ trợ metadata có cấu trúc thông qua đối số thứ hai. Các field như sourceHost, documentCount, runbookId hoặc durationMs giúp hệ thống log có thể lọc và tổng hợp mà không phải phân tích chuỗi thông điệp.

### 3.3. Gắn metadata theo ngữ cảnh bằng child logger

Khi xử lý một đợt đồng bộ hoặc một request, có thể tạo child logger để gắn context chung:

```ts
const syncLogger = logger.child({
  operation: 'sync-runbooks',
  source: 'platform-runbooks',
});

syncLogger.info('Starting runbook synchronization');
syncLogger.info('Runbook synchronization completed', {
  loaded: 42,
  skipped: 2,
  durationMs: 1830,
});
```

Child logger giúp các log cùng một thao tác có metadata nhất quán. Với request handler, có thể thêm request ID hoặc entity reference nếu các giá trị đó không chứa dữ liệu nhạy cảm.

### 3.4. Cấu hình mức log toàn backend

Root logger được cấu hình trong app-config.yaml:

```yaml
backend:
  logger:
    level: info
    meta:
      environment: production
    overrides:
      - matchers:
          plugin: runbooks
        level: debug
```

- level xác định mức tối thiểu được ghi ra log. Mặc định là info.
- meta bổ sung metadata cho mọi log entry.
- overrides cho phép thay đổi mức log theo plugin hoặc matcher.

Biến môi trường LOG_LEVEL có thể ghi đè mức log toàn cục. Các mức theo thứ tự giảm dần về độ chi tiết là debug, info, warn và error.

Chỉ bật debug trong thời gian điều tra có kiểm soát vì log chi tiết có thể tăng dung lượng và vô tình làm lộ dữ liệu nếu plugin ghi quá nhiều context.

### 3.5. Không ghi secret hoặc dữ liệu nhạy cảm

Không ghi:

- Access token, API key, password, private key hoặc cookie.
- Header Authorization hoặc URL có query string chứa credential.
- Toàn bộ nội dung file nếu file có thể chứa thông tin nội bộ hoặc dữ liệu cá nhân.
- Payload request/response không cần thiết.

Khi log lỗi từ HTTP client, chỉ ghi status, host, operation và correlation ID. Không log nguyên request headers hoặc secret trong config.

## 4. Tìm endpoint plugin bằng Discovery Service

### 4.1. Discovery Service giải quyết vấn đề gì?

Các backend plugin có thể cần gọi API của plugin khác. Ví dụ:

- Plugin runbooks cần truy vấn Catalog để tìm Component và owner.
- Plugin deployment cần gọi API của Scaffolder hoặc plugin nội bộ.
- Plugin audit cần gửi sự kiện tới plugin events.

Không nên hard-code URL như localhost:7007/api/catalog. Địa chỉ này có thể thay đổi khi Backstage được triển khai sau reverse proxy, ingress, service mesh hoặc chia thành nhiều backend.

Discovery Service cung cấp base URL của plugin theo plugin ID và cấu hình triển khai:

| Phương thức | URL trả về | Dùng khi |
| --- | --- | --- |
| getBaseUrl(pluginId) | Base URL nội bộ, không có dấu / ở cuối. | Backend plugin gọi backend plugin khác trong cùng hệ thống. |
| getExternalBaseUrl(pluginId) | Base URL bên ngoài có thể truy cập từ frontend hoặc dịch vụ ngoài. | Tạo callback URL hoặc webhook URL. |

Discovery chỉ giải quyết định tuyến. Nó không cấp token, không xác thực request và không quyết định người dùng có quyền truy cập dữ liệu hay không.

### 4.2. Lấy internal base URL

Khai báo dependency:

```ts
deps: {
  discovery: coreServices.discovery,
},
```

Sau đó lấy URL của plugin đích:

```ts
const catalogBaseUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(catalogBaseUrl + '/entities/by-query');
```

Base URL không có dấu / ở cuối. Có thể nối với path của API plugin đích, nhưng phải dùng đúng endpoint mà plugin đó công bố.

### 4.3. Luôn resolve URL ngay trước mỗi request

Không lấy base URL một lần lúc khởi tạo API client rồi giữ mãi. Cần gọi getBaseUrl ngay trước mỗi request. Discovery có thể trả địa chỉ khác nhau theo thời điểm hoặc topology triển khai, đặc biệt khi backend dùng dynamic routing.

Ví dụ:

```ts
async function fetchCatalogComponents() {
  const baseUrl = await discovery.getBaseUrl('catalog');
  const response = await fetch(
    baseUrl + '/entities/by-query?filter=kind%3DComponent',
  );

  if (!response.ok) {
    throw new Error(
      'Catalog request failed with status ' + response.status,
    );
  }

  return response.json();
}
```

Ví dụ này tập trung vào định tuyến. Trong New Backend System, endpoint backend mặc định yêu cầu xác thực. Request thực tế phải gắn service token phù hợp như phần tiếp theo.

### 4.4. Xác thực khi gọi plugin khác

Discovery không tự thêm Authorization header. Với service-to-service request, dùng Auth Service để cấp token cho plugin đích:

```ts
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: await auth.getOwnServiceCredentials(),
  targetPluginId: 'catalog',
});
const baseUrl = await discovery.getBaseUrl('catalog');
const response = await fetch(
  baseUrl + '/entities/by-query?filter=kind%3DComponent',
  {
    headers: {
      Authorization: 'Bearer ' + token,
    },
  },
);
```

Ví dụ trên thực hiện request dưới danh tính của chính plugin runbooks. Nếu request được khởi tạo trong HTTP handler thay mặt người dùng, hãy lấy credentials từ request bằng Http Auth Service rồi truyền credentials đó vào onBehalfOf. Cách này giữ nguyên principal và quyền của người khởi tạo.

Khai báo thêm dependency:

```ts
deps: {
  auth: coreServices.auth,
  httpAuth: coreServices.httpAuth,
  discovery: coreServices.discovery,
},
```

Trong HTTP handler:

```ts
const credentials = await httpAuth.credentials(req);
const { token } = await auth.getPluginRequestToken({
  onBehalfOf: credentials,
  targetPluginId: 'catalog',
});
```

Không lưu token để tái sử dụng lâu dài. Hãy yêu cầu token ngay trước request vì token có thời hạn và phạm vi đích.

### 4.5. Internal URL và external URL khác nhau

Ví dụ:

```ts
const internalCatalogUrl = await discovery.getBaseUrl('catalog');
const callbackUrl = await discovery.getExternalBaseUrl('runbooks');
```

Internal URL dùng cho lưu lượng backend-to-backend. External URL dùng khi hệ thống bên ngoài cần gọi ngược vào Backstage, ví dụ webhook hoặc callback. Không dùng external URL cho request nội bộ nếu internal URL phù hợp hơn.

### 4.6. Phân biệt Discovery Service với Catalog entity discovery

Tên discovery có thể xuất hiện trong nhiều ngữ cảnh:

- Backend Discovery Service tìm endpoint của backend plugin theo plugin ID.
- Catalog location/provider discovery tìm entity descriptor từ Git repository, URL hoặc hệ thống nguồn để đưa vào Software Catalog.
- Frontend Discovery API tìm base URL của backend plugin từ frontend app.

Ba cơ chế có mục tiêu và API khác nhau. Bài học này tập trung vào coreServices.discovery của backend plugin.

## 5. Đọc nội dung ngoài bằng URL Reader Service

### 5.1. URL Reader dùng để làm gì?

URL Reader Service cung cấp cách đọc nội dung từ những nguồn đã cấu hình integration hoặc những host được backend cho phép. Các reader tích hợp sẵn hỗ trợ những hệ thống như GitHub, GitLab, Bitbucket, Gitea, Gerrit và một số object storage.

Các tình huống phù hợp:

- Đọc file index YAML chứa danh sách runbook.
- Đọc Markdown hoặc YAML trong repository để tạo tài liệu nội bộ.
- Đọc một thư mục tài liệu để đồng bộ vào plugin.
- Tìm file theo glob như tất cả file Markdown trong thư mục docs.
- Đọc nội dung từ host nội bộ được operator cho phép.

URL Reader không phải công cụ tìm endpoint của Backstage plugin. Discovery tìm địa chỉ dịch vụ; URL Reader đọc nội dung từ hệ thống nguồn.

### 5.2. Ba phương thức chính

API hiện hành của UrlReaderService có ba phương thức:

| Phương thức | Đầu vào | Kết quả |
| --- | --- | --- |
| readUrl(url, options?) | URL của một file | Response có buffer, ETag và thời điểm sửa đổi nếu provider hỗ trợ. |
| readTree(url, options?) | URL của repository hoặc thư mục | Cây file có thể duyệt, đọc nội dung hoặc trích xuất ra thư mục. |
| search(url, options?) | URL có glob pattern | Danh sách file khớp pattern và ETag của cây nguồn. |

Trong một số ví dụ tài liệu cũ có thể thấy phương thức read. Với API type hiện hành của backend-plugin-api, dùng readUrl cho thao tác đọc file đơn lẻ và kiểm tra type theo đúng release của workspace.

### 5.3. Đọc một file từ GitHub

Khai báo dependency:

```ts
deps: {
  urlReader: coreServices.urlReader,
},
```

Đọc file bằng URL thân thiện có thể copy từ giao diện Git:

```ts
const response = await urlReader.readUrl(
  'https://github.com/acme/platform-runbooks/blob/main/index.yaml',
);

const buffer = await response.buffer();
const content = buffer.toString('utf8');

logger.info('Runbook index downloaded', {
  bytes: buffer.byteLength,
  etag: response.etag,
});
```

URL Reader chọn reader phù hợp với host, sử dụng credential từ integration đã cấu hình và chuyển URL thân thiện sang API của provider. Với GitHub, dùng URL dạng github.com/.../blob/...; không tự chuyển sang raw.githubusercontent.com nếu reader yêu cầu URL chuẩn của provider.

### 5.4. Cấu hình GitHub integration

Ví dụ cấu hình GitHub integration:

```yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
```

Token được cấp cho backend bằng secret store hoặc biến môi trường. URL Reader sử dụng integration phù hợp khi đọc file từ host đó. GitLab và Bitbucket có cấu hình integration riêng; mỗi host cần được khai báo đúng loại và credential tương ứng.

Nếu cần đọc private repository, service credential của integration phải có quyền đọc repository đó. URL Reader không thể tự cấp quyền mà Git provider chưa cấp cho token.

### 5.5. Đọc cây thư mục và lấy danh sách file

readTree đọc toàn bộ repository hoặc một thư mục con. Response có thể cung cấp danh sách file và hàm đọc nội dung từng file:

```ts
const tree = await urlReader.readTree(
  'https://github.com/acme/platform-runbooks/blob/main/docs',
);

const files = await tree.files();

for (const file of files) {
  logger.debug('Found runbook source file', {
    path: file.path,
  });

  if (file.path.endsWith('.md')) {
    const content = await file.content();
    logger.info('Read runbook Markdown', {
      path: file.path,
      bytes: content.byteLength,
    });
  }
}
```

Nếu cần một thư mục vật lý để gọi công cụ build hoặc parser dạng filesystem, dùng tree.dir() để trích xuất cây và xử lý đường dẫn trả về. Phải dọn thư mục tạm sau khi hoàn thành; không để nội dung repository tích lũy vô hạn trên backend host.

### 5.6. Tìm file bằng glob

search nhận URL có glob pattern và trả danh sách file phù hợp:

```ts
const result = await urlReader.search(
  'https://github.com/acme/platform-runbooks/blob/main/**/*.md',
);

logger.info('Runbook Markdown files discovered', {
  fileCount: result.files.length,
  etag: result.etag,
});

for (const file of result.files) {
  logger.debug('Matched runbook file', {
    url: file.url,
  });
}
```

Ví dụ pattern:

| Pattern | Ý nghĩa |
| --- | --- |
| .../docs/**/*.md | Tất cả file Markdown trong docs và các thư mục con. |
| .../catalog-info.yaml | File descriptor Catalog tại vị trí được chỉ định. |
| .../services/*/runbook.yaml | File runbook trong từng thư mục service cấp một. |

Khả năng glob cụ thể phụ thuộc URL reader của provider. Kiểm tra behavior của integration đang dùng khi pattern có wildcard ở nhiều cấp.

### 5.7. Tái sử dụng ETag để tránh tải lại nội dung

URL Reader hỗ trợ ETag-based caching. Lần đọc đầu, lưu ETag trả về. Lần tiếp theo truyền ETag đó vào options:

```ts
import { NotModifiedError } from '@backstage/errors';

const previousEtag = await loadSavedEtag();

try {
  const response = await urlReader.readUrl(sourceUrl, {
    etag: previousEtag,
  });

  const content = await response.buffer();

  if (response.etag) {
    await saveEtag(response.etag);
  }

  await updateRunbookIndex(content);
} catch (error) {
  if (NotModifiedError.is(error)) {
    logger.debug('Runbook source has not changed');
    return;
  }
  throw error;
}
```

loadSavedEtag và saveEtag là các hàm của plugin để lưu ETag vào Cache Service hoặc database. ETag giúp tránh tải và parse lại nội dung khi provider xác nhận file không thay đổi. Với nguồn không hỗ trợ ETag, response có thể không có giá trị này.

### 5.8. Khi nào cần custom URL Reader?

Nếu hệ thống nguồn là một Git provider hoặc object storage đã được hỗ trợ, ưu tiên reader tích hợp sẵn. Chỉ tạo custom reader khi nguồn nội bộ có URL format/API riêng hoặc không thể được xử lý bởi reader hiện tại.

Custom reader cần implement các phương thức đọc file, đọc cây và tìm file theo hợp đồng UrlReaderService. Sau đó đăng ký reader factory qua urlReaderFactoriesServiceRef và predicate để chọn reader cho host tương ứng. Nếu tự viết reader, phải giữ các nguyên tắc xác thực, allowlist, timeout, ETag, giới hạn kích thước và bảo vệ đường dẫn như reader mặc định.

## 6. Cấu hình allowlist và bảo vệ URL Reader

### 6.1. backend.reading.allow

URL Reader mặc định có thể đọc các nguồn integration đã được cấu hình. Với host ngoài những integration thông thường, operator có thể khai báo host và path được phép trong backend.reading.allow:

```yaml
backend:
  reading:
    allow:
      - host: docs.acme.example.com
        paths:
          - /runbooks/
      - host: artifacts.acme.example.com
        paths:
          - /public/catalog/
```

Host khớp chính xác hoặc theo wildcard subdomain được hỗ trợ. Path có thể giới hạn thêm phạm vi đọc; nếu bỏ paths, toàn bộ path trên host đó được cho phép.

Không dùng allowlist rộng như mọi host hoặc toàn bộ domain nội bộ nếu plugin chỉ cần đọc một thư mục. Chỉ khai báo host và path cần thiết cho chức năng.

### 6.2. SSRF và redirect

URL Reader đọc tài nguyên từ phía backend, nên URL đầu vào có thể khiến backend gửi request tới địa chỉ không mong muốn nếu allowlist được cấu hình quá rộng hoặc kiểm tra redirect không đầy đủ.

Các nguyên tắc:

- Không cho người dùng tùy ý nhập URL rồi truyền thẳng vào URL Reader.
- Kiểm tra scheme, hostname và path theo cấu hình nghiệp vụ.
- Không cho phép truy cập endpoint metadata của cloud provider, loopback hoặc địa chỉ quản trị nội bộ.
- Giới hạn kích thước nội dung, timeout, số file và độ sâu xử lý.
- Cập nhật Backstage/backend-defaults theo các bản vá bảo mật.

Trong năm 2026, Backstage đã công bố bản vá SSRF cho FetchUrlReader vì redirect từ host allowlisted có thể dẫn tới URL nội bộ chưa được allowlist. Các phiên bản backend-defaults đã vá được công bố gồm 0.12.2, 0.13.2, 0.14.1 và 0.15.0 trở lên theo release line tương ứng. Release Backstage v1.47 cũng bổ sung kiểm tra redirect chain theo backend.reading.allow. Hãy đối chiếu release line đang cài và cập nhật bản vá phù hợp; allowlist chặt chẽ vẫn cần thiết.

### 6.3. URL Reader không tự áp dụng quyền của người dùng

URL Reader hoạt động bằng service context và credential của integration, không tự tích hợp với Backstage permission system hoặc quyền cá nhân trên Git provider. Vì vậy, người dùng có thể đọc nội dung mà token backend truy cập được ngay cả khi chính tài khoản Git của họ không có quyền.

Trước khi trả nội dung đọc được về frontend:

- Xác định nội dung có được phép công bố cho mọi người dùng Backstage hay không.
- Nếu nội dung có phân quyền, kiểm tra quyền ở plugin hoặc giới hạn nguồn theo đối tượng được phép.
- Không cho phép một endpoint công khai tùy ý đọc private repository chỉ bằng service token.
- Cân nhắc tắt hoặc thay resolver nếu placeholder hoặc plugin có thể đọc nội dung private ngoài chính sách.

URL Reader là cơ chế truy xuất dữ liệu. Nó không thay thế authorization và không đảm bảo quyền người dùng cuối được giữ nguyên từ nguồn.

## 7. Kết hợp các core services trong plugin Runbooks

Giả sử DEVOPS_BACKSTAGE có repository chứa runbook Markdown và một file index YAML. Plugin runbooks cần đọc index, ghi log trạng thái đồng bộ và lấy thông tin Component từ Catalog để gắn runbook với service tương ứng.

Luồng xử lý:

1. Đọc URL nguồn và giới hạn số mục từ rootConfig.
2. Tạo child logger cho thao tác đồng bộ.
3. Dùng URL Reader đọc file index từ GitHub integration.
4. Parse nội dung và kiểm tra dữ liệu đầu vào.
5. Dùng Discovery Service tìm internal URL của Catalog.
6. Dùng Auth Service cấp plugin request token cho Catalog.
7. Gọi API Catalog, đối chiếu entity reference và hoàn tất đồng bộ.

```mermaid
sequenceDiagram
    participant R as Runbooks plugin
    participant C as Root Config
    participant L as Logger
    participant U as URL Reader
    participant D as Discovery
    participant A as Auth Service
    participant K as Catalog plugin
    R->>C: Đọc source URL và giới hạn
    R->>L: Tạo context log
    R->>U: readUrl(index.yaml)
    U-->>R: Nội dung và ETag
    R->>D: getBaseUrl(catalog)
    D-->>R: Internal Catalog URL
    R->>A: getPluginRequestToken(catalog)
    A-->>R: Service token
    R->>K: GET entities/by-query
    K-->>R: Catalog entities
    R->>L: Ghi kết quả đồng bộ
```

### 7.1. Đọc và kiểm tra runbook index

Hàm sau minh họa cách dùng config, logger và URL Reader cùng nhau:

```ts
import {
  type LoggerService,
  type RootConfigService,
  type UrlReaderService,
} from '@backstage/backend-plugin-api';

type RunbookIndexDependencies = {
  config: RootConfigService;
  logger: LoggerService;
  urlReader: UrlReaderService;
};

export async function loadRunbookIndex({
  config,
  logger,
  urlReader,
}: RunbookIndexDependencies) {
  const sourceUrl = config.getString('runbooks.source.url');
  const maxItems =
    config.getOptionalNumber('runbooks.display.maxItems') ?? 200;
  const taskLogger = logger.child({
    operation: 'load-runbook-index',
  });

  try {
    const response = await urlReader.readUrl(sourceUrl);
    const buffer = await response.buffer();

    taskLogger.info('Runbook index downloaded', {
      bytes: buffer.byteLength,
      etag: response.etag,
    });

    const entries = parseRunbookIndex(buffer.toString('utf8'));
    const limitedEntries = entries.slice(0, maxItems);

    taskLogger.info('Runbook index parsed', {
      total: entries.length,
      selected: limitedEntries.length,
    });

    return limitedEntries;
  } catch (error) {
    if (error instanceof Error) {
      taskLogger.error('Runbook index synchronization failed', error);
    } else {
      taskLogger.error('Runbook index synchronization failed', {
        error: String(error),
      });
    }
    throw error;
  }
}
```

parseRunbookIndex là hàm parser của plugin, cần xác thực schema và từ chối entry thiếu ID, title hoặc location. Trong ứng dụng thực tế, gọi hàm này từ request handler hoặc scheduled task. Không nên tải repository lớn hoặc chờ dịch vụ ngoài phản hồi lâu trong init vì có thể làm chậm thời gian khởi động backend.

### 7.2. Gọi Catalog qua Discovery và Auth

Hàm sau minh họa request backend-to-backend dưới danh tính service của plugin runbooks:

```ts
import {
  type AuthService,
  type DiscoveryService,
  type LoggerService,
} from '@backstage/backend-plugin-api';

type CatalogDependencies = {
  auth: AuthService;
  discovery: DiscoveryService;
  logger: LoggerService;
};

export async function loadCatalogComponents({
  auth,
  discovery,
  logger,
}: CatalogDependencies) {
  const { token } = await auth.getPluginRequestToken({
    onBehalfOf: await auth.getOwnServiceCredentials(),
    targetPluginId: 'catalog',
  });
  const baseUrl = await discovery.getBaseUrl('catalog');

  const response = await fetch(
    baseUrl + '/entities/by-query?filter=kind%3DComponent',
    {
      headers: {
        Authorization: 'Bearer ' + token,
      },
    },
  );

  if (!response.ok) {
    logger.error('Catalog query failed', {
      status: response.status,
    });
    throw new Error('Unable to load Catalog components');
  }

  const result = await response.json();
  logger.info('Catalog components loaded');
  return result;
}
```

Khi request bắt đầu từ HTTP handler và cần giữ quyền của người dùng, lấy credentials bằng Http Auth Service từ request rồi dùng credentials đó làm onBehalfOf. Không dùng getOwnServiceCredentials cho một thao tác cần thực hiện theo quyền người dùng.

### 7.3. Đặt công việc đồng bộ ở đúng lifecycle

Plugin init phù hợp để:

- Đọc cấu hình bắt buộc và kiểm tra giá trị.
- Tạo service, router và scheduled task.
- Ghi log plugin đã sẵn sàng.

Plugin init không phù hợp để tải lượng lớn dữ liệu hoặc chờ các API ngoài có thể chậm. Với đồng bộ định kỳ:

- Đăng ký task bằng Scheduler Service.
- Đặt timeout và tần suất phù hợp với nguồn.
- Ghi log số mục thành công/thất bại và thời gian chạy.
- Dùng ETag hoặc lastModifiedAfter nếu provider hỗ trợ.
- Đảm bảo lần chạy thất bại không xóa dữ liệu hợp lệ đã index trước đó.

## 8. Kiểm thử và vận hành

### 8.1. Kiểm thử config

- Thiếu runbooks.source.url phải tạo lỗi cấu hình rõ ràng.
- refreshIntervalMinutes phải là số nguyên dương.
- URL không dùng HTTPS phải bị từ chối nếu chính sách yêu cầu HTTPS.
- Giá trị tùy chọn thiếu phải nhận default hợp lý.
- Kiểm tra cấu hình production và local không trỏ nhầm repository.

### 8.2. Kiểm thử logger

- Kiểm tra log có plugin ID và metadata operation.
- Kiểm tra level debug bị lọc khi log level toàn cục là info.
- Kiểm tra lỗi ghi đủ context nhưng không chứa token hoặc nội dung file.
- Kiểm tra error object được ghi ở dạng có thể truy vết.

### 8.3. Kiểm thử Discovery

- Xác minh plugin ID đích đúng.
- Kiểm tra internal URL trong môi trường local và môi trường có ingress.
- Kiểm tra URL được resolve ngay trước mỗi request.
- Xác minh request có token hợp lệ cho target plugin.
- Kiểm tra lỗi 401/403, 404 và timeout được xử lý rõ ràng.

### 8.4. Kiểm thử URL Reader

- Đọc file từ repository public và private có integration.
- Đọc cây thư mục và chỉ xử lý file theo phần mở rộng cho phép.
- Tìm file bằng glob và kiểm tra số kết quả.
- Kiểm tra ETag không đổi và ETag thay đổi.
- Kiểm tra host ngoài allowlist bị từ chối.
- Kiểm tra URL sai scheme, path không hợp lệ và redirect tới host chưa được phép.
- Kiểm tra file quá lớn, timeout, provider 401/403 và 404.
- Xác minh nội dung private không bị trả cho người dùng không có quyền.

### 8.5. Kiểm tra log khi chạy local

Trong môi trường phát triển, có thể tạm bật debug cho plugin runbooks:

```yaml
backend:
  logger:
    level: info
    overrides:
      - matchers:
          plugin: runbooks
        level: debug
```

Khởi động backend, quan sát log theo plugin ID và xác nhận quá trình đọc index. Khi hoàn tất điều tra, đưa mức log về phù hợp với môi trường.

## 9. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Plugin không khởi động | Thiếu config bắt buộc hoặc sai kiểu dữ liệu. | Kiểm tra namespace config và dùng typed getter phù hợp. |
| getString báo lỗi key không tồn tại | Cấu hình chưa được khai báo trong app-config. | Thêm key bắt buộc hoặc dùng getOptionalString nếu key thực sự tùy chọn. |
| getOptionalNumber vẫn ném lỗi | Giá trị tồn tại nhưng được khai báo thành chuỗi. | Sửa YAML thành number, không bọc giá trị số trong dấu nháy. |
| Plugin đọc nhầm URL theo môi trường | Giá trị config production/local chưa được tách rõ. | Kiểm tra file app-config theo môi trường và thứ tự merge. |
| Không thấy log plugin | Logger dependency chưa được inject hoặc level đang lọc log. | Kiểm tra coreServices.logger và backend.logger/LOG_LEVEL. |
| Log thiếu plugin ID | Dùng rootLogger thay vì plugin logger. | Dùng coreServices.logger cho log trong plugin. |
| Log có secret | Ghi nhầm config, header hoặc URL có token. | Loại bỏ secret khỏi metadata và rotate credential nếu đã bị lộ. |
| discovery.getBaseUrl trả lỗi | Plugin ID sai hoặc plugin đích không được cài. | Kiểm tra plugin ID và backend feature registration. |
| Request plugin-to-plugin trả 401 | Thiếu service token hoặc token sai targetPluginId. | Dùng Auth Service tạo token cho đúng plugin đích. |
| Request plugin-to-plugin trả 403 | Token hợp lệ nhưng caller không được phép thao tác. | Kiểm tra auth policy, permission policy và endpoint đích. |
| URL Reader không tìm thấy reader | Host không thuộc integration đã cấu hình hoặc allowlist. | Cấu hình integration phù hợp hoặc backend.reading.allow cho host ngoài. |
| GitHub/GitLab trả 401 | Token integration sai, hết hạn hoặc thiếu quyền repository. | Cấp credential đọc tối thiểu và kiểm tra host integration. |
| URL Reader trả 403 | Credential có thể xác thực nhưng không có quyền truy cập tài nguyên. | Kiểm tra repository visibility và quyền của service account. |
| URL Reader từ chối URL raw | URL không theo format thân thiện mà provider reader hỗ trợ. | Dùng URL dạng blob/tree của Git provider. |
| readTree trả quá nhiều file | Đọc cả repository thay vì thư mục con hoặc thiếu filter. | Giới hạn URL tree, dùng filter và kiểm soát số file/kích thước. |
| search không tìm thấy file | Glob pattern hoặc branch/path sai. | Kiểm tra URL, branch, path và khả năng glob của reader provider. |
| File không thay đổi nhưng vẫn tải lại | Không lưu hoặc không truyền ETag. | Lưu ETag của lần đọc trước và truyền vào options. |
| NotModifiedError bị coi là lỗi đồng bộ | Chưa xử lý trường hợp ETag không đổi. | Bắt NotModifiedError và kết thúc lần chạy như trạng thái không có thay đổi. |
| URL Reader truy cập host nội bộ ngoài dự kiến | Allowlist rộng hoặc redirect không được kiểm soát. | Thu hẹp allowlist, cập nhật backend-defaults đã vá và kiểm tra redirect chain. |
| Người dùng xem được private file không có quyền Git | URL Reader dùng service credential và không áp quyền người dùng tự động. | Thêm authorization ở plugin hoặc không trả nội dung private cho nhóm người dùng đó. |

## 10. Bài thực hành: xây dựng Runbooks backend plugin

### Đề bài

DEVOPS_BACKSTAGE cần backend plugin đọc danh mục runbook từ repository GitHub nội bộ, tra cứu Component trong Catalog và ghi log mỗi lần đồng bộ. Hãy sử dụng rootConfig, logger, discovery và URL Reader theo đúng ranh giới.

### Bước 1. Khai báo cấu hình

Tạo namespace runbooks trong app-config:

- source.url trỏ tới file index.yaml trong repository.
- source.refreshIntervalMinutes đặt lịch đồng bộ.
- display.maxItems giới hạn số runbook được xử lý.
- Credential GitHub được đặt trong secret store/environment.

### Bước 2. Inject core services

Trong backend plugin, khai báo:

- coreServices.rootConfig
- coreServices.logger
- coreServices.discovery
- coreServices.urlReader
- coreServices.auth khi cần gọi plugin khác.

### Bước 3. Đọc runbook index

- Dùng typed getter để lấy URL và giới hạn.
- Dùng urlReader.readUrl để đọc file.
- Parse nội dung và kiểm tra schema.
- Ghi log số byte, ETag và số entry.

### Bước 4. Tra cứu Catalog

- Dùng discovery.getBaseUrl('catalog') ngay trước request.
- Dùng auth.getPluginRequestToken với targetPluginId catalog.
- Gọi endpoint query Catalog.
- Đối chiếu entity reference của runbook với Component.

### Bước 5. Kiểm tra bảo mật

- Chỉ cho phép URL nguồn đã được cấu hình.
- Dùng GitHub integration với quyền đọc tối thiểu.
- Kiểm tra backend.reading.allow nếu nguồn nằm ngoài integration.
- Không log token hoặc nội dung private.
- Xác minh quyền đọc trước khi trả dữ liệu về frontend.

### Bước 6. Kiểm thử vận hành

- Thử URL hợp lệ và URL không hợp lệ.
- Thử repository private và token thiếu quyền.
- Thử ETag không đổi.
- Thử Catalog trả 401/403/404.
- Kiểm tra log và trạng thái lần đồng bộ.

### Tiêu chí hoàn thành

- [ ] Plugin khai báo đủ các dependency cần thiết.
- [ ] Config dùng typed getter và có validation.
- [ ] Logger ghi log theo level, có plugin ID và metadata.
- [ ] Discovery tìm đúng internal endpoint của Catalog.
- [ ] Request tới Catalog có service token phù hợp.
- [ ] URL Reader đọc được file từ GitHub integration.
- [ ] ETag được lưu và tái sử dụng.
- [ ] URL ngoài integration được giới hạn bằng allowlist.
- [ ] Không ghi secret vào log hoặc response.
- [ ] Nội dung private được kiểm soát quyền trước khi trả cho người dùng.

### Câu hỏi tự kiểm tra

**1. Vì sao plugin khai báo core service trong deps?**

Để backend framework inject implementation, quản lý lifecycle và cho phép thay thế service trong test hoặc khi triển khai.

**2. getString và getOptionalString khác nhau thế nào?**

getString ném lỗi khi key thiếu; getOptionalString trả undefined. Cả hai đều kiểm tra kiểu string.

**3. Vì sao nên dùng coreServices.logger thay vì rootLogger trong plugin?**

Plugin logger tự gắn plugin ID vào metadata của log entry, giúp lọc log theo plugin.

**4. Discovery Service có cấp service token không?**

Không. Discovery chỉ trả base URL. Auth Service tạo token cho request plugin-to-plugin.

**5. getBaseUrl và getExternalBaseUrl khác nhau thế nào?**

getBaseUrl trả internal endpoint cho backend-to-backend; getExternalBaseUrl trả URL bên ngoài phù hợp callback hoặc webhook.

**6. URL Reader khác fetch trực tiếp thế nào?**

URL Reader chọn reader theo integration, hỗ trợ xác thực với provider, đọc file/tree/search và dùng ETag. Fetch trực tiếp không tự có các khả năng đó.

**7. Vì sao dùng URL dạng blob/tree thay vì raw URL?**

Reader của Git provider nhận URL thân thiện và tự chuyển sang API của provider; raw URL có thể không khớp URL format mà reader hỗ trợ.

**8. backend.reading.allow bảo vệ điều gì?**

Nó giới hạn host/path mà backend được phép đọc bằng FetchUrlReader. Allowlist cần tối thiểu và không được bao gồm endpoint metadata hoặc tài nguyên nội bộ nhạy cảm.

**9. Vì sao URL Reader có thể gây rò rỉ private content?**

Reader dùng service credential, không tự áp quyền Git của từng người dùng Backstage. Plugin phải kiểm soát quyền trước khi trả nội dung.

**10. Khi nào cần custom URL Reader?**

Khi nguồn dữ liệu có URL/API riêng chưa được reader tích hợp sẵn hỗ trợ; custom reader phải tuân thủ cùng hợp đồng và yêu cầu bảo mật.

## Tài liệu tham khảo

- [Backstage — Backend Services](https://backstage.io/docs/backend-system/architecture/services/): service reference, dependency injection, service scope và plugin metadata.
- [Backstage — Core Backend Service APIs](https://backstage.io/docs/backend-system/core-services/index/): danh mục các core service có sẵn trong backend.
- [Backstage — Root Config Service](https://backstage.io/docs/backend-system/core-services/root-config/): đọc app-config và cấu hình root config service.
- [Backstage — Reading Configuration](https://backstage.io/docs/conf/reading/): typed getters và required/optional configuration.
- [Backstage — Logger Service](https://backstage.io/docs/backend-system/core-services/logger/): plugin logger, root logger và cách ghi log.
- [Backstage — Root Logger Service](https://backstage.io/docs/backend-system/core-services/root-logger/): cấu hình level, metadata và overrides.
- [Backstage — Discovery Service](https://backstage.io/docs/backend-system/core-services/discovery/): internal/external plugin base URL.
- [Backstage — URL Reader Service](https://backstage.io/docs/backend-system/core-services/url-reader/): readUrl, readTree, search, integrations và custom readers.
- [Backstage — Service-to-Service Auth](https://backstage.io/docs/auth/service-to-service-auth/): xác thực giữa các backend plugin.
- [Backstage — Threat Model](https://backstage.io/docs/overview/threat-model/): rủi ro URL Reader, allowlist, plugin trust và bảo vệ secret.
- [Backstage — Release v1.47.0](https://backstage.io/docs/releases/v1.47.0/): thay đổi kiểm tra redirect chain trong URL Reader.
- [Backstage — GHSA-q2x5-4xjx-c6p9](https://github.com/backstage/backstage/security/advisories/GHSA-q2x5-4xjx-c6p9): bản vá SSRF của FetchUrlReader và các phiên bản backend-defaults bị ảnh hưởng.

## Kết luận

Trong New Backend System, config, logger, discovery và URL Reader là các core services được inject qua dependency của plugin. rootConfig giúp đọc cấu hình có kiểu và hỗ trợ tách giá trị theo môi trường; logger cung cấp log có metadata plugin; Discovery Service tìm đúng internal hoặc external endpoint mà không hard-code URL; URL Reader đọc file, cây thư mục và kết quả tìm kiếm từ các nguồn đã cấu hình integration. Khi kết hợp thêm Auth Service cho service-to-service request, kiểm soát allowlist và kiểm tra quyền đối với nội dung private, plugin DEVOPS_BACKSTAGE có thể tích hợp dữ liệu vận hành một cách nhất quán, dễ kiểm thử và an toàn.
