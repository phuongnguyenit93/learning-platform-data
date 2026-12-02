# Hiển thị tài liệu API và tùy chỉnh renderer khi cần

## 1. Mục tiêu của API documentation trong Backstage

API là hợp đồng mà một Component cung cấp cho Component khác sử dụng. Hợp đồng này có thể mô tả HTTP endpoints, event channels, GraphQL schema hoặc interface gRPC. Khi chỉ lưu đường dẫn API trong repository hay wiki, developer phải tự tìm đúng tài liệu, xác định owner và kiểm tra phiên bản trước khi tích hợp.

Backstage biểu diễn hợp đồng dưới dạng entity `kind: API` trong Software Catalog. Plugin `@backstage/plugin-api-docs` đọc API entity, chọn renderer dựa trên `spec.type` và hiển thị định nghĩa ở trang API hoặc trang Component liên quan. Người dùng có thể đọc operations, request/response schemas, event messages và lần theo Component cung cấp hoặc tiêu thụ API.

Trong module **DEVOPS_BACKSTAGE**, API Catalog kết nối Software Catalog với developer portal: API có owner, lifecycle, System, definition và quan hệ tới các Component. Bài này tập trung vào cách chuẩn bị API entity, hiển thị definition bằng plugin và mở rộng renderer khi định dạng nội bộ chưa được hỗ trợ.

## 2. Phân biệt API entity và API definition

Hai khái niệm này có vai trò khác nhau:

| Thành phần | Nội dung | Ví dụ |
| --- | --- | --- |
| **API entity** | Metadata và định danh API trong Catalog | `api:default/payments-http` |
| `spec.type` | Loại định dạng của hợp đồng | `openapi`, `asyncapi`, `graphql`, `grpc` |
| `spec.definition` | Nội dung máy đọc được mô tả hợp đồng | OpenAPI YAML, AsyncAPI YAML, GraphQL SDL |
| API Docs renderer | Thành phần frontend trình bày definition | OpenAPI viewer, AsyncAPI viewer, GraphQL schema viewer |
| Component relation | Cho biết service nào cung cấp/tiêu thụ API | `providesApis`, `consumesApis` |

Catalog quản lý API entity và metadata. Renderer thuộc frontend plugin. Việc API entity được ingest thành công không đảm bảo definition hợp lệ hoặc có renderer phù hợp; cần kiểm tra riêng cả Catalog schema lẫn định dạng mà renderer hỗ trợ.

## 3. Cấu trúc API entity trong Software Catalog

API entity sử dụng `apiVersion: backstage.io/v1alpha1` và `kind: API`. Các trường chính:

| Trường | Bắt buộc? | Ý nghĩa |
| --- | --- | --- |
| `metadata.name` | Có | Tên định danh API trong namespace |
| `metadata.description` | Không | Mô tả ngắn về mục đích API |
| `metadata.tags` | Không | Nhãn phân loại/tìm kiếm |
| `spec.type` | Có | Định dạng definition, ví dụ `openapi` |
| `spec.lifecycle` | Có | `experimental`, `production`, `deprecated` hoặc taxonomy của tổ chức |
| `spec.owner` | Có | User/Group chịu trách nhiệm API |
| `spec.system` | Không | System mà API thuộc về |
| `spec.definition` | Có | Hợp đồng API theo định dạng được khai báo |

Ví dụ API entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
  title: Payments HTTP API
  description: API tạo và tra cứu giao dịch thanh toán
  tags:
    - payments
    - http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  system: system:default/commerce-platform
  definition: |
    openapi: 3.0.3
    info:
      title: Payments API
      version: 1.4.0
    servers:
      - url: https://api.example.com/payments/v1
    paths:
      /payments:
        get:
          summary: Liệt kê giao dịch thanh toán
          responses:
            '200':
              description: Danh sách giao dịch
```

`spec.type` phải khớp với format thật của `spec.definition`. Nếu khai báo `openapi` nhưng definition là GraphQL SDL, Catalog có thể vẫn ingest entity theo schema chung nhưng OpenAPI renderer không thể parse nội dung đó.

## 4. Liên kết definition từ file riêng

Với API definition dài, không nên nhúng hàng nghìn dòng vào `catalog-info.yaml`. Catalog descriptor hỗ trợ placeholder `$text`, `$json` và `$yaml` để đọc nội dung từ file khác.

Ví dụ repository:

```text
payments-api/
├── catalog-info.yaml
└── api/
    └── openapi.yaml
```

Descriptor tham chiếu file:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-http
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $text: ./api/openapi.yaml
```

`$text` đọc nội dung file và nhúng thành chuỗi trong `spec.definition`. `$json` và `$yaml` parse nội dung thành cấu trúc tương ứng; với API definition dạng text, `$text` thường dễ hiểu nhất.

Catalog cũng có hỗ trợ `$openapi` trong cấu hình descriptor để tải OpenAPI document và resolve các `$ref` theo cơ chế của Catalog. Ví dụ:

```yaml
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $openapi: ./api/openapi.yaml
```

Khi tham chiếu file hoặc URL ngoài các integration đã cấu hình, backend có thể cần `backend.reading.allow` giới hạn host và path được phép đọc. Chỉ allowlist nguồn tin cậy; không mở quyền đọc tùy ý tới mọi host. Nếu definition tham chiếu schema bên ngoài, cần bảo đảm các `$ref` được resolve trong pipeline/catalog reader theo chính sách network và auth của tổ chức.

## 5. Các định dạng API và renderer

Catalog chấp nhận `spec.type` là chuỗi và tổ chức có thể định nghĩa taxonomy riêng. Những type phổ biến gồm:

| `spec.type` | Nội dung definition | Công dụng |
| --- | --- | --- |
| `openapi` | OpenAPI 2/3 YAML hoặc JSON | HTTP endpoints, parameters, request/response và schemas |
| `asyncapi` | AsyncAPI 2/3 | Event-driven API, channels, operations và message payloads |
| `graphql` | GraphQL SDL | Types, queries, mutations, subscriptions và directives |
| `grpc` | Protocol Buffers | Service, RPC methods và message types cho gRPC |
| Custom type | Định dạng do tổ chức định nghĩa | SQL schema, Avro, event schema hoặc contract nội bộ |

Tài liệu plugin `@backstage/plugin-api-docs` hiện công bố renderer tích hợp cho OpenAPI 2/3, AsyncAPI 2/3 và GraphQL; format khác được hiển thị dạng plain text cho tới khi có renderer phù hợp. Catalog có thể nhận `grpc` như một type hợp lệ, nhưng cần kiểm tra phiên bản plugin đang cài để biết renderer gRPC có sẵn hay cần custom renderer. Không suy luận rằng Catalog chấp nhận type đồng nghĩa frontend đã có widget.

## 6. Plugin `@backstage/plugin-api-docs` làm gì?

API Docs plugin mở rộng giao diện Catalog với các thành phần:

| Thành phần | Vai trò |
| --- | --- |
| API Explorer page | Trang độc lập liệt kê và tìm API entities |
| API Definition content/card | Render `spec.definition` theo `spec.type` |
| Providing Components card | Liệt kê Component cung cấp API đang xem |
| Consuming Components card | Liệt kê Component tiêu thụ API đang xem |
| Provided/Consumed APIs cards | Hiển thị API mà một Component cung cấp hoặc sử dụng |

Plugin dùng dữ liệu từ Catalog. Nó không tự sinh OpenAPI/AsyncAPI definition từ source code và cũng không tự xác minh service đang chạy đúng hợp đồng. Definition cần được duy trì trong repository hoặc nguồn chuẩn, sau đó Catalog ingest và frontend render.

## 7. Cài plugin và bật extension trong New Frontend System

Ứng dụng tạo từ `@backstage/create-app` thường đã có API Docs plugin. Nếu chưa có, thêm dependency:

```bash
yarn --cwd packages/app add @backstage/plugin-api-docs
```

Với **New Frontend System**, plugin được phát hiện qua cơ chế feature discovery khi package đã được cài. Có thể bật entity cards và content extensions trong `app-config.yaml`:

```yaml
app:
  extensions:
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
```

Các extension ID và filter quyết định nội dung xuất hiện trên entity page. Kiểm tra `README-alpha.md` đi kèm đúng version plugin để biết đầy đủ extension, default state và option hỗ trợ. API extension ở `/alpha` có thể thay đổi giữa các release.

## 8. Tích hợp trong Old/Classic Frontend System

Với ứng dụng dùng frontend classic, cần wire API Explorer route trong `packages/app/src/App.tsx`:

```tsx
import { ApiExplorerPage } from '@backstage/plugin-api-docs';

// Bên trong FlatRoutes hiện có
<Route path="/api-docs" element={<ApiExplorerPage />} />
```

Sau đó thêm tab Definition vào API entity page trong `packages/app/src/components/catalog/EntityPage.tsx`:

```tsx
import {
  EntityApiDefinitionCard,
  EntityConsumingComponentsCard,
  EntityProvidingComponentsCard,
} from '@backstage/plugin-api-docs';

const apiPage = (
  <EntityLayout>
    <EntityLayout.Route path="/" title="Overview">
      <Grid container spacing={3}>
        <Grid item xs={12} md={6}>
          <EntityProvidingComponentsCard />
        </Grid>
        <Grid item xs={12} md={6}>
          <EntityConsumingComponentsCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
    <EntityLayout.Route path="/definition" title="Definition">
      <Grid container spacing={3}>
        <Grid item xs={12}>
          <EntityApiDefinitionCard />
        </Grid>
      </Grid>
    </EntityLayout.Route>
  </EntityLayout>
);
```

Đăng ký layout cho `kind: API` bằng `EntitySwitch`:

```tsx
export const entityPage = (
  <EntitySwitch>
    <EntitySwitch.Case if={isKind('api')} children={apiPage} />
    <EntitySwitch.Case>{defaultEntityPage}</EntitySwitch.Case>
  </EntitySwitch>
);
```

Đây là ví dụ classic frontend với `EntityLayout`/`EntitySwitch`; không đặt đoạn code này vào New Frontend System. Nếu app đang dùng Backstage UI mới thay cho MUI Grid, thay wrapper layout theo UI primitives hiện có.

## 9. Renderer được chọn như thế nào?

API Docs plugin đọc `apiEntity.spec.type`, sau đó tìm widget tương ứng trong danh sách `defaultDefinitionWidgets()`. Mỗi `ApiDefinitionWidget` có các trường quan trọng:

- `type`: giá trị phải khớp với `spec.type`.
- `title`: tên định dạng hiển thị.
- `component`: React component nhận definition dạng string và render nội dung.
- `rawLanguage` (nếu có): ngôn ngữ dùng khi hiển thị raw definition.

Nếu không tìm thấy widget, plugin có thể dùng plain-text rendering/fallback tùy phiên bản. Vì vậy, custom renderer cần giữ fallback cho các type mặc định để không làm mất khả năng xem OpenAPI/AsyncAPI/GraphQL khi bổ sung type riêng.

## 10. Tạo custom renderer cho định dạng nội bộ

Giả sử tổ chức lưu SQL schema trong API entity với `spec.type: sql`. Có thể cung cấp renderer thông qua `apiDocsConfigRef` trong classic frontend API factories.

```tsx
import { ApiEntity } from '@backstage/catalog-model';
import { createApiFactory } from '@backstage/core-plugin-api';
import {
  ApiDefinitionWidget,
  apiDocsConfigRef,
  defaultDefinitionWidgets,
} from '@backstage/plugin-api-docs';
import { SqlRenderer } from './components/SqlRenderer';

export const apiFactories = [
  createApiFactory({
    api: apiDocsConfigRef,
    deps: {},
    factory: () => {
      const defaults = defaultDefinitionWidgets();

      return {
        getApiDefinitionWidget: (apiEntity: ApiEntity) => {
          if (apiEntity.spec.type === 'sql') {
            return {
              type: 'sql',
              title: 'SQL Schema',
              component: definition => (
                <SqlRenderer definition={definition} />
              ),
            } as ApiDefinitionWidget;
          }

          return defaults.find(widget => widget.type === apiEntity.spec.type);
        },
      };
    },
  }),
];
```

Đăng ký `apiFactories` vào danh sách API factories mà classic app sử dụng. `SqlRenderer` là component do tổ chức tự viết; component nên parse/validate definition trước khi hiển thị, xử lý input sai định dạng và không render raw HTML tùy ý.

Ví dụ API entity sử dụng custom renderer:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: billing-schema
  description: Schema dữ liệu billing dùng giữa các service
spec:
  type: sql
  lifecycle: production
  owner: group:default/data-platform
  definition: |
    CREATE TABLE invoice (
      invoice_id UUID PRIMARY KEY,
      customer_id UUID NOT NULL,
      total_amount DECIMAL(12, 2) NOT NULL
    );
```

`spec.type: sql` chỉ có ý nghĩa khi app đã đăng ký renderer tương ứng. Nếu app chưa có widget, definition có thể chỉ được hiển thị dưới dạng plain text.

## 11. Ghi đè renderer OpenAPI mặc định

Không nhất thiết phải viết renderer hoàn toàn mới. Có thể lấy widget mặc định rồi thay component cho type `openapi`. Ví dụ, giới hạn các HTTP methods được phép trong tính năng **Try It Out**:

```tsx
import {
  OpenApiDefinitionWidget,
  apiDocsConfigRef,
  defaultDefinitionWidgets,
} from '@backstage/plugin-api-docs';
import { createApiFactory } from '@backstage/core-plugin-api';

export const apiFactories = [
  createApiFactory({
    api: apiDocsConfigRef,
    deps: {},
    factory: () => {
      const supportedSubmitMethods = ['get', 'post'];
      const widgets = defaultDefinitionWidgets().map(widget => {
        if (widget.type !== 'openapi') {
          return widget;
        }

        return {
          ...widget,
          component: definition => (
            <OpenApiDefinitionWidget
              definition={definition}
              supportedSubmitMethods={supportedSubmitMethods}
            />
          ),
        };
      });

      return {
        getApiDefinitionWidget: (apiEntity: ApiEntity) =>
          widgets.find(widget => widget.type === apiEntity.spec.type),
      };
    },
  }),
];
```

Nếu truyền mảng rỗng `supportedSubmitMethods: []`, tính năng Try It Out bị vô hiệu hóa. Đây là lựa chọn hữu ích khi portal chỉ được phép hiển thị contract, không được gửi request thực tới API.

## 12. Cấu hình base URL cho OpenAPI Try It Out

OpenAPI definition cần khai báo API base URL trong `servers`. Nếu không có `servers`, Swagger UI có thể fallback về `window.location.origin`, tức host của trang Backstage, thay vì host của API thật.

Ví dụ đúng:

```yaml
openapi: 3.0.3
info:
  title: Payments API
  version: 1.4.0
servers:
  - url: https://api.example.com/payments/v1
paths:
  /payments:
    get:
      summary: Liệt kê giao dịch
      responses:
        '200':
          description: Thành công
```

OpenAPI 2.0 dùng `host`, `basePath` và `schemes`; OpenAPI 3.x dùng `servers`. AsyncAPI cũng dùng `servers` để mô tả broker/server tương ứng. Không đặt URL giả hoặc localhost vào production contract vì Try It Out và consumer có thể dùng nhầm endpoint.

## 13. Kiểm soát Try It Out, OAuth và request interceptor

Try It Out có thể gửi request thực tới API được mô tả. Trước khi bật, cần xác định người dùng nào được phép gọi, API có CORS phù hợp không, có cần OAuth hay không và những HTTP methods nào được cho phép.

Các lựa chọn:

- Chỉ render definition và truyền `supportedSubmitMethods: []` để tắt Try It Out.
- Chỉ cho phép method đọc như `get` nếu portal không cần ghi dữ liệu.
- Dùng OpenAPI `securitySchemes` để mô tả OAuth2/API security scheme đúng với API.
- Dùng `requestInterceptor` để bổ sung header khi thực sự cần, nhưng không nhúng shared admin token vào frontend.
- Đăng ký OAuth client với đúng redirect URI, grant type và scope; kiểm tra CSP nếu dùng Swagger UI OAuth redirect page.

Ví dụ OpenAPI 3 OAuth2 Authorization Code:

```yaml
components:
  securitySchemes:
    oauth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.com/oauth2/authorize
          tokenUrl: https://identity.example.com/oauth2/token
          scopes:
            payments:read: Đọc giao dịch
            payments:write: Tạo giao dịch
security:
  - oauth:
      - payments:read
```

Plugin documentation mô tả việc thêm `oauth2-redirect.html` vào `app/public/` khi dùng OAuth Authorization Code flow trong Swagger UI và cập nhật Content Security Policy theo hash của file tĩnh. Hãy dùng hướng dẫn đúng với version plugin, không bật CSP rộng hoặc `unsafe-inline` chỉ để làm OAuth redirect hoạt động.

Nếu dùng `requestInterceptor`, chỉ thêm credential do user/session cung cấp theo flow bảo mật đã thiết kế. Không hardcode API key, bearer token hoặc cookie dùng chung trong frontend bundle; mọi người dùng có thể xem source bundle và request browser.

## 14. Custom resolver cho external references trong AsyncAPI

AsyncAPI definition có thể tham chiếu schema bên ngoài bằng `$ref`. Theo cấu hình mặc định của API Docs plugin, external references không được tự động resolve trong mọi trường hợp. Tham chiếu tới toàn bộ external document có thể hiển thị placeholder; tham chiếu tới fragment bên trong external document có thể lỗi.

Khi cần resolve schema từ registry nội bộ, có thể cung cấp `resolvers` cho `AsyncApiDefinitionWidget` thông qua custom `apiDocsConfigRef` renderer. Resolver xác định schema/URI có thể đọc và cách tải nội dung; có thể thêm auth header nếu registry yêu cầu.

Trước khi bật resolver:

- Chỉ cho phép scheme/host của schema registry đã phê duyệt.
- Không fetch URL tùy ý lấy từ definition nếu chưa validate, để tránh SSRF từ browser/backend context.
- Không để credential dài hạn hoặc quyền đọc rộng trong frontend.
- Đặt timeout, giới hạn response size và xử lý lỗi resolver.
- Giữ source schema có version và kiểm soát thay đổi để API definition có thể tái tạo.

Nếu schema đã có thể bundle vào API definition trong CI, việc publish definition tự chứa thường đơn giản hơn việc phụ thuộc nhiều external resolver khi người dùng mở trang.

## 15. Hiển thị quan hệ giữa API và Component

API entity trở nên hữu ích hơn khi được liên kết với các Component trong Catalog. Component khai báo `providesApis` nếu cung cấp API và `consumesApis` nếu sử dụng API.

Ví dụ Component cung cấp API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  providesApis:
    - api:default/payments-http
```

Ví dụ Component tiêu thụ API:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-service
spec:
  type: service
  lifecycle: production
  owner: group:default/commerce-team
  consumesApis:
    - api:default/payments-http
```

Catalog tạo relations `providesApi`/`apiProvidedBy` và `consumesApi`/`apiConsumedBy`. API Docs cards có thể hiển thị các Component này ngay trên API page. Nhờ đó, API owner thấy consumer nào có thể bị ảnh hưởng khi thay đổi contract.

## 16. API Explorer, lọc và phân trang

API Explorer page cung cấp danh sách API entities độc lập với trang entity. Người dùng có thể tìm API theo tên, mô tả, type, owner hoặc tag theo khả năng của Catalog/search configuration.

Với classic frontend, `ApiExplorerPage` có thể cấu hình pagination, ví dụ:

```tsx
<Route
  path="/api-docs"
  element={<ApiExplorerPage pagination={{ mode: 'offset', limit: 20 }} />}
/>
```

Với New Frontend System, page/extension API Docs được plugin discovery và app configuration điều khiển. Kiểm tra extension reference của phiên bản plugin trước khi đổi route hoặc cấu hình pagination.

Để danh sách API hữu ích, nên thống nhất taxonomy cho `spec.type`, lifecycle và tags. Tránh dùng nhiều giá trị đồng nghĩa như `rest`, `REST`, `http-api`, `open-api` nếu tất cả đều biểu diễn OpenAPI contract; taxonomy nhất quán giúp filter và renderer hoạt động dự đoán được.

## 17. Quản lý version, lifecycle và chất lượng contract

`spec.lifecycle` cho biết mức độ trưởng thành của API entity trong Catalog. Đây là metadata để người dùng hiểu trạng thái API; không thay thế version trong definition hoặc chính sách versioning thực tế.

Các nguyên tắc nên áp dụng:

- Dùng version contract rõ ràng trong `info.version` của OpenAPI hoặc trường tương ứng trong AsyncAPI.
- Giữ API entity name ổn định cho cùng một logical API; nếu cần major version song song, xác định quy ước entity/version rõ ràng.
- Đặt `lifecycle: experimental` cho API chưa có cam kết ổn định, `production` cho API được duy trì, `deprecated` khi đã công bố kế hoạch ngừng sử dụng.
- Cập nhật definition cùng pull request thay đổi service/API implementation.
- Kiểm tra breaking changes bằng lint/diff tool trong CI trước khi merge.
- Giữ `servers`, authentication scheme, error response và examples đồng bộ với API đang chạy.
- Gắn owner và System để consumer biết nhóm liên hệ và phạm vi kiến trúc.

Catalog không tự xác minh runtime service có khớp definition. Nếu cần contract testing, dùng pipeline riêng (ví dụ schema lint, compatibility check, consumer-driven contract tests) rồi công bố trạng thái qua integration/plugin thích hợp.

## 18. Bảo mật và quản trị API documentation

API definition có thể chứa server URLs, schema nội bộ, examples, authentication metadata và external references. Trước khi publish:

- Không nhúng token, password, private key, cookie hoặc dữ liệu production thật vào examples.
- Không đưa thông tin endpoint quản trị/private vào API definition nếu người đọc Catalog không được phép biết.
- Hạn chế external `$ref` tới host đã allowlist; tránh backend đọc URL tùy ý.
- Kiểm soát `Try It Out` và HTTP methods; không cho phép thao tác ghi/xóa nếu portal chỉ cần đọc contract.
- Không hardcode credential trong `requestInterceptor` hoặc custom renderer frontend.
- Dùng OAuth scope tối thiểu và redirect URI chính xác khi bật Swagger UI OAuth.
- Custom renderer phải escape/sanitize nội dung, validate input và không thực thi HTML/JavaScript từ definition.
- Bảo vệ API source repository bằng owner/review/CODEOWNERS và kiểm tra definition trong CI.
- Áp dụng quyền đọc Catalog và API docs theo mô hình bảo mật của portal; đừng giả định ẩn tab là kiểm soát quyền dữ liệu.

Nếu một API chỉ dành cho một nhóm người dùng, cần kiểm soát quyền ở nguồn dữ liệu, Catalog/backend và hệ thống API đích. API Docs renderer là lớp hiển thị, không phải cơ chế authorization cho endpoint thật.

## 19. Troubleshooting renderer và API definition

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Không thấy API entity trong Catalog | Descriptor chưa ingest hoặc `kind`/location sai | Kiểm tra Catalog location, processing errors và `catalog-info.yaml` |
| Entity xuất hiện nhưng Definition trống | Thiếu `spec.definition` hoặc placeholder không resolve | Kiểm tra `spec.definition`, `$text`/`$openapi` và source file |
| OpenAPI hiển thị plain text | `spec.type` sai hoặc widget không được đăng ký | Kiểm tra `spec.type: openapi`, plugin và `defaultDefinitionWidgets()` |
| OpenAPI parser báo lỗi | Definition không hợp lệ hoặc OpenAPI version/schema sai | Validate YAML/JSON bằng OpenAPI linter và xem lỗi parser |
| Try It Out gọi nhầm Backstage host | OpenAPI thiếu `servers` | Thêm `servers` đúng API base URL |
| Try It Out bị CORS/error | API không cho phép origin Backstage hoặc auth chưa cấu hình | Kiểm tra CORS, OAuth client, scope và browser network |
| Component không xuất hiện ở Providing Components | Component thiếu `providesApis` hoặc API reference sai | Kiểm tra `providesApis` và entity reference |
| Consumer không xuất hiện | Component thiếu `consumesApis` hoặc relation chưa ingest | Kiểm tra `consumesApis` và Catalog processing |
| Custom renderer không được chọn | `apiDocsConfigRef` chưa đăng ký hoặc type mismatch | Kiểm tra API factory, `spec.type` và widget `type` |
| Custom renderer làm mất OpenAPI mặc định | Không fallback về `defaultDefinitionWidgets()` | Giữ fallback cho widget mặc định |
| AsyncAPI `$ref` báo lỗi | External refs không được resolve mặc định | Cấu hình resolver đã allowlist hoặc bundle schema |
| Renderer không nhận thay đổi config | App chưa reload/rebuild hoặc dùng sai frontend system | Xác định classic/new frontend và kiểm tra extension/API factory |

Thứ tự điều tra nên là **Catalog entity → `spec.type`/`spec.definition` → source/reference resolution → plugin/version → renderer registration → frontend integration → browser request/CORS/OAuth**. Điều này giúp tách lỗi dữ liệu khỏi lỗi giao diện và lỗi API runtime.

## 20. Bài thực hành

Tích hợp API Docs cho `payments-http` trong Backstage development environment:

1. Tạo API entity `api:default/payments-http` với `spec.type: openapi`, lifecycle, owner và System.
2. Đưa OpenAPI definition vào `api/openapi.yaml` và tham chiếu bằng `$text` hoặc `$openapi`.
3. Bổ sung `servers` trỏ tới base URL thử nghiệm; không dùng endpoint production để thử Try It Out.
4. Đăng ký API entity vào Catalog và xác nhận definition được ingest.
5. Cài hoặc xác nhận `@backstage/plugin-api-docs` đã có trong app.
6. Nếu dùng New Frontend System, bật `entity-content:api-docs/definition` và API cards cần thiết.
7. Nếu dùng classic frontend, wire `/api-docs`, API entity layout và `EntityApiDefinitionCard`.
8. Tạo Component `payments-api-service` khai báo `providesApis` tới API entity.
9. Tạo Component `checkout-service` khai báo `consumesApis` tới API entity.
10. Mở API page và kiểm tra definition cùng danh sách providing/consuming components.
11. Tạo một API entity `sql` và custom renderer `SqlRenderer`; xác nhận fallback OpenAPI/AsyncAPI vẫn hoạt động.
12. Thử vô hiệu hóa Try It Out bằng `supportedSubmitMethods: []` và xác nhận không gửi request.
13. Thử sai `servers` hoặc `$ref` để quan sát lỗi, sau đó sửa contract.
14. Chạy linter/compatibility check cho definition trong CI và ghi nhận quy trình review.

Bảng ghi nhận:

| Hạng mục | Kết quả cần xác nhận | Ghi nhận |
| --- | --- | --- |
| API entity | Kind, type, lifecycle, owner và definition hợp lệ | ... |
| Definition source | `$text`/`$openapi` đọc đúng file | ... |
| Built-in renderer | OpenAPI được render đúng | ... |
| Entity page | Definition tab/card hiển thị | ... |
| API Explorer | Trang danh sách mở được | ... |
| Relations | Provider và consumer xuất hiện đúng | ... |
| Custom renderer | Type `sql` hiển thị bằng component riêng | ... |
| Try It Out | Method/base URL/CORS/auth được kiểm soát | ... |
| Security | Không có secret hoặc endpoint nhạy cảm trong definition | ... |

## 21. Checklist và tiêu chí hoàn thành

Trước khi đưa API Catalog và renderer vào sử dụng, hãy xác nhận:

- [ ] API được mô hình hóa bằng entity `kind: API` với `apiVersion: backstage.io/v1alpha1`.
- [ ] `metadata.name`, `spec.type`, `spec.lifecycle`, `spec.owner` và `spec.definition` có giá trị hợp lệ.
- [ ] `spec.type` khớp định dạng thực của definition và renderer mà app hỗ trợ.
- [ ] Definition có thể được quản lý inline hoặc tham chiếu file bằng `$text`/`$openapi` phù hợp.
- [ ] External source/`$ref` được giới hạn qua integration và `backend.reading.allow`.
- [ ] API Docs plugin đã được cài và extension/page được bật theo frontend system.
- [ ] Classic frontend dùng đúng `ApiExplorerPage`, `EntityApiDefinitionCard` và entity layout.
- [ ] New frontend system dùng extension IDs đúng phiên bản plugin.
- [ ] Custom renderer được đăng ký qua `apiDocsConfigRef` trong app phù hợp và giữ fallback mặc định.
- [ ] OpenAPI definition khai báo `servers` đúng để Try It Out không gọi nhầm Backstage host.
- [ ] `supportedSubmitMethods` giới hạn đúng; dùng `[]` nếu cần tắt Try It Out.
- [ ] OAuth redirect/CSP/scope được cấu hình theo tài liệu plugin khi cần OAuth2.
- [ ] AsyncAPI external refs chỉ dùng resolver/host đã được kiểm soát.
- [ ] Component khai báo `providesApis`/`consumesApis` đúng để API relations hiển thị.
- [ ] API version, lifecycle, deprecation và owner có quy ước quản trị rõ ràng.
- [ ] CI validate schema, lint và compatibility trước khi merge definition.
- [ ] Không có token, secret, dữ liệu production hoặc endpoint nhạy cảm trong definition/examples.
- [ ] Custom renderer xử lý input sai, escape nội dung và không thực thi HTML/JavaScript tùy ý.

Người học hoàn thành chủ đề **API Catalog — Hiển thị tài liệu API và tùy chỉnh renderer khi cần** khi có thể tạo API entity, liên kết definition, bật API Docs plugin, hiển thị hợp đồng trên entity page, kết nối API với Component provider/consumer và viết custom renderer cho type riêng. Đây là kỹ năng giúp **DEVOPS_BACKSTAGE** biến API contract thành tài sản có owner, lifecycle, khả năng khám phá và trải nghiệm đọc thống nhất trong developer portal.

## Tài liệu tham khảo

- [Backstage — Descriptor Format: Kind API](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — API Docs Plugin](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html)
- [Backstage — API Docs Plugin README](https://github.com/backstage/backstage/blob/master/plugins/api-docs/README.md)
- [Backstage — API Docs Extension Reference](https://github.com/backstage/backstage/blob/master/plugins/api-docs/README-alpha.md)
- [Backstage — Catalog Configuration and URL Reading](https://backstage.io/docs/features/software-catalog/configuration/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [AsyncAPI Specification](https://www.asyncapi.com/docs/reference/specification/latest)
