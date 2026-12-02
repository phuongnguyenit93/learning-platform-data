# Phân biệt mô tả API, thử gọi API và quyền truy cập dịch vụ thật

> **Chương: API Catalog.** Trong **DEVOPS_BACKSTAGE**, API Catalog giúp developer khám phá hợp đồng API, biết service nào cung cấp hoặc sử dụng API, tìm owner và hiểu cách tích hợp. API Docs có thể hiển thị OpenAPI và cung cấp thao tác `Try It Out` để gửi request thật. Tuy nhiên, tài liệu mô tả một endpoint, nút thử gọi gửi một HTTP request, còn quyền truy cập được quyết định bởi hệ thống xác thực và authorization của API đích. Hiểu rõ ba lớp này giúp tránh nhầm rằng đăng ký API vào Catalog đồng nghĩa với việc người dùng đã được cấp quyền gọi dịch vụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt API entity, API definition, API endpoint và API runtime.
2. Khai báo API trong Software Catalog bằng `kind: API` và `spec.definition`.
3. Liên kết Component cung cấp hoặc tiêu thụ API bằng `providesApis` và `consumesApis`.
4. Hiểu API Docs plugin hiển thị OpenAPI, AsyncAPI và GraphQL như thế nào.
5. Giải thích thao tác `Try It Out` tạo request thật tới server được mô tả trong OpenAPI.
6. Kiểm tra điều kiện HTTPS, CORS, DNS, network và `servers` trước khi thử gọi.
7. Phân biệt Backstage sign-in, API authentication và API authorization.
8. Chọn gọi trực tiếp từ browser, đi qua Backstage proxy hoặc xây backend plugin.
9. Giới hạn HTTP methods được phép dùng trong Swagger UI.
10. Kiểm tra quyền, lỗi và audit ở service đích trước khi đưa API vào sử dụng.

## 2. Ba lớp cần phân biệt

API Catalog, API Docs và API runtime có liên quan nhưng giải quyết các vấn đề khác nhau.

| Lớp | Câu hỏi chính | Backstage hoặc hệ thống nào chịu trách nhiệm? |
|---|---|---|
| Mô tả API (contract) | API có endpoint nào, schema gì, request/response ra sao? | API entity, OpenAPI/AsyncAPI/GraphQL definition và API Docs |
| Thử gọi API (Try It Out) | Request mẫu có gửi được tới server không, response là gì? | Swagger UI trong browser hoặc công cụ thử API |
| Quyền truy cập dịch vụ thật | Ai được gọi endpoint nào, với dữ liệu và hành động nào? | API gateway, identity provider, service authentication và authorization |

Ví dụ: Catalog có thể hiển thị một API có endpoint `GET /payments` và `POST /payments`. Người dùng đọc được hợp đồng này không có nghĩa họ được phép tạo payment. `Try It Out` có thể gửi request GET thành công nhưng request POST vẫn bị service trả về `401 Unauthorized` hoặc `403 Forbidden`.

### 2.1 Những gì API Catalog cung cấp

API entity trong Software Catalog mô tả một interface mà Component có thể cung cấp. Entity có thể lưu tên, mô tả, owner, system, loại definition, lifecycle, schema, operation, parameters, request/response và quan hệ giữa API với Component cung cấp hoặc tiêu thụ nó.

API Catalog là danh mục metadata và hợp đồng. Nó không phải API gateway, không chạy service thay cho team sở hữu API và không tự cấp credential cho người xem.

### 2.2 Những gì Try It Out thực hiện

Với OpenAPI, API Docs sử dụng Swagger UI để hiển thị operation và cho phép người dùng điền parameter, request body, authentication rồi gửi request. Request được gửi tới server URL mà OpenAPI definition chỉ định.

Kết quả hiển thị là phản hồi của lần gọi tại thời điểm thử. Nó có thể giúp kiểm tra nhanh endpoint, nhưng không chứng minh API luôn hoạt động, có SLA, chịu được tải production hoặc người dùng khác cũng có quyền tương tự.

### 2.3 Những gì quyết định quyền truy cập

Service thật phải xác thực request và quyết định principal có được phép thực hiện operation hay không. Quyết định này có thể dựa trên access token, API key, mTLS certificate, scope, role, permission, tenant, resource ownership, network boundary hoặc quy tắc nghiệp vụ.

Trường `spec.owner` trong API entity cho biết team chịu trách nhiệm về API để người khác liên hệ. Nó không phải ACL và không tự cấp quyền runtime cho thành viên của team đó.

## 3. Khai báo API entity trong Software Catalog

API entity sử dụng `apiVersion: backstage.io/v1alpha1` và `kind: API`. Các field quan trọng:

| Field | Ý nghĩa |
|---|---|
| `metadata.name` | Tên định danh API entity trong Catalog |
| `metadata.description` | Mô tả mục đích API |
| `spec.type` | Định dạng definition, ví dụ `openapi`, `asyncapi`, `graphql`, `grpc` |
| `spec.lifecycle` | Trạng thái vòng đời API |
| `spec.owner` | Team hoặc user chịu trách nhiệm |
| `spec.system` | System mà API thuộc về, nếu có |
| `spec.definition` | Nội dung hợp đồng API theo format đã khai báo |

`spec.lifecycle: production` biểu thị trạng thái vòng đời do owner công bố; nó không phải health check hay cam kết SLA. Tương tự, `info.version` trong OpenAPI là phiên bản của contract được mô tả, không tự chứng minh deployment nào đang chạy phiên bản đó.

Ví dụ API entity cho Payments:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  namespace: default
  name: payments-api
  description: API tạo và tra cứu giao dịch thanh toán
  tags:
    - payments
    - rest
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  system: payment-platform
  definition: |
    openapi: "3.0.3"
    info:
      title: Payments API
      version: 1.4.0
      description: API quản lý giao dịch thanh toán
    servers:
      - url: https://api.example.com/payments/v1
    paths:
      /payments:
        get:
          summary: Liệt kê payment mà caller được phép xem
          operationId: listPayments
          responses:
            '200':
              description: Danh sách payment
        post:
          summary: Tạo payment mới
          operationId: createPayment
          requestBody:
            required: true
            content:
              application/json:
                schema:
                  type: object
                  required:
                    - amount
                    - currency
                  properties:
                    amount:
                      type: number
                    currency:
                      type: string
          responses:
            '201':
              description: Payment đã được tạo
            '401':
              description: Chưa xác thực
            '403':
              description: Không đủ quyền
    components:
      securitySchemes:
        bearerAuth:
          type: http
          scheme: bearer
    security:
      - bearerAuth: []
```

`spec.definition` phải chứa definition đúng format đã chọn. Với OpenAPI, `servers` xác định base URL cho các operation. Nếu thiếu `servers`, OpenAPI widget có thể dùng origin của trang Backstage làm base URL; khi đó `Try It Out` có thể gửi request nhầm về chính Backstage.

### 3.1 Lưu definition trong descriptor hoặc tham chiếu file

Với API nhỏ, có thể viết definition trực tiếp trong `catalog-info.yaml`. Với API lớn, nên tách OpenAPI spec thành file riêng để dễ review, validate và tái sử dụng.

Ví dụ tham chiếu file cùng repository:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: payments-api
spec:
  type: openapi
  lifecycle: production
  owner: group:default/payments-team
  definition:
    $text: ./openapi/payments.yaml
```

Catalog hỗ trợ các placeholder như `$text`, `$json` và `$yaml` để nạp nội dung từ file hoặc URL. Nếu lấy definition từ host ngoài các integration được cấu hình, backend cần allowlist host/path qua `backend.reading.allow`. Chỉ cho phép nguồn spec đáng tin cậy; tránh trỏ definition vào URL do người dùng tùy ý cung cấp.

### 3.2 Liên kết Component cung cấp và tiêu thụ API

Component dùng `spec.providesApis` để khai báo API mà nó cung cấp và `spec.consumesApis` để khai báo API mà nó sử dụng.

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  namespace: default
  name: payments-service
spec:
  type: service
  lifecycle: production
  owner: group:default/payments-team
  system: payment-platform
  providesApis:
    - payments-api
  consumesApis:
    - fraud-score-api
```

Các quan hệ này giúp developer nhìn được service nào cung cấp API và service nào phụ thuộc vào API. Chúng là quan hệ Catalog để khám phá dependency; chúng không tạo network route, không đăng ký client và không cấp access token.

## 4. API Docs plugin và các định dạng được hiển thị

`@backstage/plugin-api-docs` bổ sung API Explorer và nội dung API trên trang Catalog entity. Plugin có thể hiển thị API entity ở danh sách API độc lập và tab API/Definition của entity.

Theo tài liệu plugin hiện hành, renderer mặc định hỗ trợ:

| Định dạng | Khả năng hiển thị |
|---|---|
| OpenAPI 2 và 3 | API operations, parameters, request/response và Swagger UI |
| AsyncAPI 2 và 3 | Mô tả message-driven/event-driven API |
| GraphQL | GraphQL schema |
| Định dạng khác | Hiển thị dạng plain text hoặc bổ sung renderer tùy chỉnh |

Catalog model có thể nhận `spec.type: grpc`, nhưng điều đó không có nghĩa API Docs mặc định cung cấp đầy đủ interactive gRPC client. Nếu dùng định dạng chưa có renderer, cần plugin/custom widget phù hợp hoặc công cụ chuyên dụng.

Trong new frontend system, có thể bật extension cho API definition và danh sách API bằng cấu hình app:

```yaml
app:
  extensions:
    - entity-content:api-docs/definition
    - entity-content:api-docs/apis
    - entity-card:api-docs/providing-components:
        config:
          filter:
            kind: api
    - entity-card:api-docs/consuming-components:
        config:
          filter:
            kind: api
```

Với old frontend system, plugin cần được gắn vào route/API entity page theo cách cấu hình của hệ thống cũ. Hãy dùng đúng hướng dẫn theo frontend system mà Backstage app đang chạy.

## 5. Try It Out gửi request tới đâu?

`Try It Out` không chỉ đọc schema. Khi người dùng thực thi một operation, Swagger UI tạo HTTP request theo OpenAPI definition:

1. Chọn operation, ví dụ `GET /payments`.
2. Nhập path/query parameter hoặc request body nếu operation cần.
3. Cung cấp authentication nếu API yêu cầu.
4. Swagger UI ghép base URL trong `servers` với path của operation.
5. Browser gửi request tới endpoint đó.
6. Response status, headers và body được hiển thị trong widget.

Ví dụ:

```yaml
servers:
  - url: https://api.example.com/payments/v1
paths:
  /payments:
    get:
      operationId: listPayments
```

Request sẽ hướng tới `https://api.example.com/payments/v1/payments`. Đường dẫn này là đích request, không phải nơi Backstage lưu definition.

### 5.1 Kiểm tra base URL

OpenAPI 3 sử dụng `servers`. OpenAPI 2 sử dụng `host`, `basePath` và `schemes`. AsyncAPI có server definition riêng cho broker/protocol.

Không nên dùng URL placeholder hoặc URL production thật trong mọi môi trường. Có thể quản lý definition theo môi trường hoặc cấu hình server phù hợp để tránh gửi dữ liệu thử nghiệm vào production.

Nếu widget gửi request về host của Backstage, hãy kiểm tra `servers` trước. Khi không có server URL, Swagger UI có thể fallback về `window.location.origin`.

### 5.2 Browser phải tiếp cận được endpoint

Khi Swagger UI gửi request trực tiếp từ browser, máy của người dùng phải phân giải được DNS và có network route tới endpoint. API phải phục vụ HTTPS và cho phép CORS phù hợp với origin của Backstage.

Điều này thường cần kiểm tra:

- Endpoint có reachable từ laptop/browser của developer không?
- Developer có cần VPN hoặc private network không?
- TLS certificate có hợp lệ và được browser tin cậy không?
- API có trả CORS headers cho origin của Backstage không?
- Preflight request `OPTIONS` có được gateway xử lý không?
- HTTP method và request headers có được CORS policy cho phép không?

API chỉ reachable từ cluster hoặc private subnet của Backstage backend chưa chắc reachable từ browser người dùng. Nếu endpoint không thể truy cập trực tiếp, xem xét dùng proxy hoặc backend plugin.

## 6. Phân biệt Backstage sign-in, API authentication và authorization

Đây là phần quan trọng nhất khi cho phép thử gọi API.

### 6.1 Backstage sign-in xác định người đang dùng portal

Backstage authentication xác định danh tính user/service trong hệ sinh thái Backstage. Backstage token được dùng để gọi các Backstage backend API có yêu cầu credentials.

Token này không tự động trở thành credential hợp lệ của Payments API. API đích phải biết và tin issuer/token đó, hoặc phải có cơ chế trao đổi token phù hợp.

Backstage có thể cấu hình nhiều auth provider: một provider dùng cho sign-in và provider khác dùng để ủy quyền truy cập third-party resources. Việc cấu hình provider không tự động thêm token vào mọi request của Swagger UI.

### 6.2 API authentication xác định caller của service

API thật có thể yêu cầu HTTP Basic hoặc Bearer token, OAuth 2.0/OIDC access token, API key, mutual TLS, service-to-service identity hoặc signed request.

OpenAPI mô tả cơ chế này trong `components.securitySchemes` và `security`. Ví dụ Bearer token:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
security:
  - bearerAuth: []
```

Ví dụ OAuth2 Authorization Code:

```yaml
components:
  securitySchemes:
    paymentsOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.com/oauth2/authorize
          tokenUrl: https://identity.example.com/oauth2/token
          scopes:
            payments.read: Đọc payment
            payments.write: Tạo payment
security:
  - paymentsOAuth:
      - payments.read
```

Các khai báo này giúp Swagger UI biết API mong đợi kiểu credential và scope nào. Chúng không tạo OAuth client, không tự cấp scope cho user và không thay đổi policy của service.

Để bật OAuth2 Authorization Code flow trong Swagger UI, cần cấu hình OAuth client với redirect URI, grant type và scopes phù hợp. Plugin README cũng hướng dẫn đặt file `oauth2-redirect.html` trong `app/public` và điều chỉnh Content Security Policy theo yêu cầu triển khai. Phải đăng ký đúng redirect URI cho từng môi trường Backstage.

### 6.3 Authorization quyết định caller được làm gì

Sau khi request được xác thực, service hoặc API gateway vẫn phải kiểm tra quyền:

- Caller có scope `payments.read` không?
- Caller có quyền tạo payment không?
- Caller có được truy cập payment thuộc tenant này không?
- Caller có được gọi endpoint ở môi trường production không?
- Operation có cần approval hoặc step-up authentication không?

`spec.owner`, `spec.lifecycle`, API tags và Catalog relation không thay thế các kiểm tra này. Một người có quyền xem API definition không mặc nhiên có quyền gọi API; người gọi được API cũng có thể chỉ được thực hiện một tập con operations.

### 6.4 Không nhúng secret vào Catalog hoặc frontend

Không đặt API key, password, private key hoặc access token dài hạn trong:

- `catalog-info.yaml` hoặc `spec.definition`.
- OpenAPI example, default value hoặc example request.
- File cấu hình frontend được build và phân phối cho browser.
- `requestInterceptor` dùng chung một secret tĩnh cho mọi người dùng.
- Query string hoặc URL có thể xuất hiện trong browser history/log.

OpenAPI nên mô tả security scheme và ví dụ giả. Credential thực cần được lấy qua OAuth flow, user delegation hoặc backend secret store theo thiết kế bảo mật của tổ chức.

## 7. Chọn cách gọi API: trực tiếp, proxy hay backend plugin

Có ba hướng phổ biến khi frontend Backstage cần gọi một API đang tồn tại. Quyết định dựa trên network, CORS, credential và logic authorization.

| Cách gọi | Request đi từ đâu? | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|---|
| Direct browser request | Browser của user tới API | API public/reachable, HTTPS, CORS đúng, không cần secret tĩnh | CORS, network của user, OAuth và token exposure |
| Backstage proxy | Browser tới Backstage backend, backend proxy tới API | API nội bộ, không có CORS hoặc cần một ingress chung | Proxy auth, allowed methods/headers, target auth |
| Custom backend plugin | Browser tới Backstage backend plugin, plugin gọi service | Cần token exchange, per-user authorization, mTLS, aggregation hoặc audit | Permission checks, validation, secret storage và logging |

### 7.1 Gọi trực tiếp từ browser

Đây là lựa chọn đơn giản khi API được thiết kế để browser gọi trực tiếp:

- API có HTTPS và CORS policy rõ ràng.
- Endpoint reachable từ máy người dùng.
- Không cần chia sẻ service secret giữa các user.
- API tự xác thực và authorization từng request.
- OAuth token có thể được browser lấy an toàn theo flow đã cấu hình.

Nếu browser báo CORS error, Backstage không thể bỏ qua chính sách bảo mật của browser bằng cách chỉ sửa OpenAPI definition.

### 7.2 Dùng Backstage proxy cho API nội bộ

Backstage backend có plugin proxy để frontend gọi downstream service qua một route dưới backend. Ví dụ cấu hình chỉ cho phép GET:

```yaml
proxy:
  endpoints:
    '/payments-read':
      target: https://payments.internal.example.com
      changeOrigin: true
      credentials: require
      allowedMethods:
        - GET
```

Trong ví dụ này:

- Browser gọi endpoint proxy trên Backstage backend.
- Proxy chuyển tiếp request tới Payments service.
- `credentials: require` yêu cầu caller có Backstage user hoặc service credentials; các credentials này không tự được forward tới upstream.
- `allowedMethods: [GET]` giới hạn proxy ở read-only HTTP method.

Các chế độ credentials cần phân biệt:

| Giá trị | Hành vi |
|---|---|
| `require` | Caller phải có Backstage credentials; không forward chúng tới upstream |
| `forward` | Caller phải có Backstage credentials và proxy forward chúng tới upstream |
| `dangerously-allow-unauthenticated` | Proxy không yêu cầu Backstage credentials; upstream vẫn có thể tự xác thực |

Nếu upstream cần Authorization header riêng, cần cấu hình rõ header được phép forward. Proxy mặc định chỉ chuyển tiếp một tập header an toàn; có thể dùng `allowedHeaders` để cho phép `Authorization` khi thật sự cần.

Ví dụ cấu hình một static upstream token:

```yaml
proxy:
  endpoints:
    '/payments-read':
      target: https://payments.internal.example.com
      credentials: require
      allowedMethods:
        - GET
      headers:
        Authorization: Bearer ${PAYMENTS_READ_TOKEN}
```

Đây là danh tính service dùng chung ở upstream. Mọi caller được phép dùng route có thể khiến proxy sử dụng token đó. Vì vậy chỉ dùng với scope tối thiểu, giới hạn method/path, giới hạn caller và không dùng cấu hình này để giả lập quyền riêng của từng user. Nếu cần phân quyền theo người gọi, hãy xác thực user và ủy quyền tại backend plugin hoặc để upstream nhận token delegated của user.

`credentials: require` chỉ bảo vệ route proxy bằng Backstage credentials. Nó không tự kiểm tra người gọi có quyền đọc payment cụ thể ở upstream. Không bật `dangerously-allow-unauthenticated` chỉ để khắc phục lỗi 401/403.

### 7.3 Khi nào cần custom backend plugin?

Dùng backend plugin khi integration cần logic vượt quá proxy tĩnh:

- Đổi Backstage user identity sang token của downstream service.
- Gọi OAuth token exchange hoặc service-to-service authentication.
- Giữ secret, certificate hoặc private key ở backend.
- Kiểm tra Backstage permission trước khi thực hiện operation.
- Áp dụng tenant/resource authorization theo user.
- Validate request body, giới hạn endpoint hoặc lọc dữ liệu response.
- Thêm audit, rate limit, caching, retry và circuit breaker.
- Kết nối protocol hoặc network mà browser không thể truy cập.

Backend plugin cần xác thực caller và kiểm tra quyền ở từng operation. Không coi việc request đi qua backend là đủ an toàn nếu route không có permission policy.

## 8. Giới hạn Try It Out theo mức rủi ro

Try It Out có thể thực thi GET, POST, PUT, PATCH hoặc DELETE nếu OpenAPI definition và Swagger UI cho phép. Một thao tác thử có thể tạo dữ liệu thật hoặc làm thay đổi trạng thái service.

| Mức rủi ro | Ví dụ | Khuyến nghị |
|---|---|---|
| Read-only | GET danh sách hoặc chi tiết | Có thể cho phép với dữ liệu test phù hợp |
| Tạo dữ liệu | POST tạo payment | Chỉ dùng sandbox/test tenant, payload giả |
| Thay đổi dữ liệu | PUT/PATCH cập nhật payment | Cần scope hẹp và dữ liệu có thể khôi phục |
| Xóa dữ liệu | DELETE payment | Tắt trong portal chung hoặc yêu cầu quy trình riêng |
| Hành động tài chính/thực thi | Capture, refund, transfer | Không bật thử trên production; dùng sandbox và approval |

API Docs cho phép tùy chỉnh `supportedSubmitMethods` của OpenAPI widget. Có thể chỉ cho phép một số method:

```tsx
const supportedSubmitMethods = ['get', 'head'];

const definitionWidgets = defaultDefinitionWidgets().map(widget => {
  if (widget.type === 'openapi') {
    return {
      ...widget,
      component: definition => (
        <OpenApiDefinitionWidget
          definition={definition}
          supportedSubmitMethods={supportedSubmitMethods}
        />
      ),
    };
  }

  return widget;
});
```

Đoạn code là phần cấu hình widget trong `apiDocsConfigRef` factory của app. Danh sách rỗng sẽ tắt `Try It Out` cho OpenAPI widget. Việc ẩn hoặc giới hạn method trong UI chỉ giảm khả năng thao tác nhầm; service vẫn phải enforce authorization ở server.

### 8.1 Thiết kế môi trường thử nghiệm

- Ưu tiên sandbox API và test tenant.
- Dùng dữ liệu giả, tránh thông tin khách hàng thật.
- Cấp OAuth scope chỉ đọc nếu bài tập chỉ cần GET.
- Giới hạn rate và quota để tránh test gây tải.
- Dùng idempotency key cho operation tạo dữ liệu nếu API hỗ trợ.
- Có cơ chế reset/cleanup dữ liệu test.
- Không cho phép browser lưu credential dùng chung hoặc secret dài hạn.

## 9. Phân biệt API entity với Catalog REST API

Có hai khái niệm dễ bị gọi chung là “Catalog API”:

1. **API entity:** một entity có `kind: API` mô tả interface của một service, ví dụ Payments API.
2. **Software Catalog REST API:** endpoint của Backstage backend để đọc/query entity metadata, ví dụ `/api/catalog/entities/by-query`.

Software Catalog REST API phục vụ việc tích hợp với Catalog metadata. Nó không phải endpoint của Payments service. Khi gọi Catalog REST API, client cần dùng Backstage backend URL và credentials theo policy của Backstage. Khi gọi Payments API, client cần dùng base URL và authentication do Payments service yêu cầu.

Ví dụ query Catalog entities:

```http
GET /api/catalog/entities/by-query?filter=kind=API
Authorization: Bearer <BACKSTAGE_TOKEN>
```

Đây là request tới Backstage Catalog backend. Trong khi:

```http
GET https://api.example.com/payments/v1/payments
Authorization: Bearer <PAYMENTS_API_ACCESS_TOKEN>
```

là request tới Payments API thật. Hai token có thể có issuer, audience, scope và cách kiểm tra hoàn toàn khác nhau.

## 10. Quy trình kiểm tra trước khi bật Try It Out

Thực hiện theo trình tự sau để tìm lỗi đúng lớp:

1. **Catalog entity:** xác nhận API entity tồn tại, owner, lifecycle và definition đúng.
2. **Definition:** validate OpenAPI; kiểm tra path, method, schema, response và security scheme.
3. **Server URL:** xác nhận `servers` trỏ tới đúng môi trường.
4. **Network:** kiểm tra browser có DNS, VPN, route và TLS tới host đó không.
5. **CORS:** kiểm tra preflight và các header/method cần thiết.
6. **Authentication:** lấy credential đúng loại, audience và scope.
7. **Authorization:** dùng principal thử nghiệm để xác minh policy tại service.
8. **Try It Out:** gửi request read-only hoặc sandbox trước.
9. **Service logs:** đối chiếu request ID, principal, route, response status và audit.
10. **Governance:** giới hạn method, environment và nhóm user được phép thử.

Một lần thử thành công chỉ xác nhận request cụ thể đã được chấp nhận trong điều kiện cụ thể. Nó không chứng minh mọi operation, mọi user hoặc mọi môi trường đều được phép.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| API entity có trong Catalog nhưng không có Definition tab | API Docs extension chưa được bật hoặc entity không phải kind API | Kiểm tra plugin và entity page extensions |
| API definition hiển thị dạng text | Format chưa có renderer mặc định | Dùng OpenAPI/AsyncAPI/GraphQL được hỗ trợ hoặc custom renderer |
| Try It Out gọi nhầm host Backstage | OpenAPI thiếu `servers` | Khai báo đúng server base URL |
| Browser báo CORS error | Upstream chưa cho phép origin/method/header | Cấu hình CORS tại API gateway/service hoặc dùng proxy |
| Browser không resolve host | API chỉ có DNS/private route trong cluster | Dùng VPN, proxy hoặc backend plugin |
| Lỗi certificate | TLS chain không được browser tin cậy hoặc hostname không khớp | Sửa certificate và hostname; không tắt kiểm tra TLS |
| 401 Unauthorized | Thiếu token, token hết hạn, sai issuer/audience hoặc sai auth scheme | Kiểm tra security scheme và token flow |
| 403 Forbidden | Caller đã xác thực nhưng thiếu scope/role/resource permission | Kiểm tra policy tại API gateway/service |
| Backstage login rồi nhưng API vẫn 401 | Backstage token không được upstream chấp nhận | Cấu hình delegated OAuth hoặc backend token exchange |
| Proxy trả 401 | Caller thiếu Backstage credentials hoặc proxy policy không phù hợp | Kiểm tra proxy credentials mode và backend auth |
| Proxy trả 403 | Method bị chặn hoặc upstream từ chối quyền | Kiểm tra allowedMethods và service policy |
| POST body bị mất qua proxy | Request body đã được middleware tiêu thụ trước proxy | Xem xét proxy.reviveConsumedRequestBodies và Content-Type |
| GET được nhưng POST/DELETE bị chặn | supportedSubmitMethods hoặc allowedMethods chỉ cho read | Kiểm tra giới hạn ở UI và proxy; vẫn giữ server-side policy |
| Definition lấy từ URL không load | Host chưa được allowlist trong backend reading | Kiểm tra backend.reading.allow và integration |
| Response hiển thị dữ liệu khác user mong đợi | Dùng shared service token hoặc upstream không nhận user identity | Chuyển sang per-user delegated authorization |
| API owner không được phép thao tác | Catalog owner chỉ là metadata trách nhiệm | Cấp quyền tại API gateway/service theo policy thực tế |

## 12. Bài thực hành: mô tả và thử gọi Payments API an toàn

### Bối cảnh

DEVOPS_BACKSTAGE quản lý Component `payments-service` và API entity `payments-api`. Team muốn developer xem hợp đồng API, thử endpoint GET trong sandbox và hiểu vì sao thao tác POST cần quyền riêng.

### Phần A — Tạo API entity

1. Tạo API entity với `kind: API` và `spec.type: openapi`.
2. Khai báo owner, lifecycle, system và definition.
3. Khai báo `servers` trỏ tới sandbox URL.
4. Thêm security scheme Bearer/OAuth2 theo yêu cầu sandbox.
5. Liên kết Component bằng `providesApis`.

### Phần B — Hiển thị trong API Docs

1. Bật API Definition extension cho API entity.
2. Bật API list hoặc API explorer nếu app cần.
3. Mở API entity trong Catalog và kiểm tra definition.
4. Xác minh các operation và base URL được hiển thị đúng.
5. Kiểm tra Try It Out chỉ cho phép GET/HEAD ở môi trường thực hành.

### Phần C — Thử request

1. Mở `GET /payments`.
2. Cấp access token sandbox có scope `payments.read`.
3. Gửi request với query parameter hợp lệ.
4. Xác minh response status, body và request ID.
5. Thử request khi không có token để quan sát 401.
6. Thử token không có scope phù hợp để quan sát 403 nếu sandbox có policy tương ứng.

### Phần D — Kiểm tra POST

1. Mô tả `POST /payments` trong OpenAPI.
2. Giữ operation POST ở chế độ sandbox.
3. Chỉ bật method này khi có test tenant và scope `payments.write`.
4. Gửi payload giả theo schema.
5. Xác minh service audit ghi đúng principal và kết quả.
6. Xóa hoặc reset dữ liệu thử theo quy trình sandbox.

### Phần E — So sánh direct request và proxy

| Kiểm tra | Direct browser | Backstage proxy |
|---|---|---|
| Browser cần reach API host | Có | Không cần reach upstream trực tiếp |
| CORS tại upstream | Cần cấu hình | Có thể xử lý tại proxy |
| Backstage credentials | Không tự động trở thành API token | Có thể yêu cầu ở proxy route |
| Secret upstream | Không nên đưa vào browser | Có thể giữ ở backend nhưng phải giới hạn route |
| Authorization theo user | API cần nhận user token phù hợp | Cần forward/delegate hoặc backend plugin kiểm tra |
| Network nội bộ | Browser phải có VPN/route | Backend cần có route tới upstream |

### Tiêu chí hoàn thành

- Tạo được API entity với definition hợp lệ.
- Liên kết Component cung cấp API đúng.
- Hiểu API Catalog chỉ mô tả contract và quan hệ.
- Biết Try It Out gửi request tới server được mô tả.
- Kiểm tra được HTTPS, CORS, network và server URL.
- Phân biệt Backstage sign-in với API authentication.
- Giải thích được 401 và 403.
- Không đặt secret vào Catalog hoặc frontend.
- Giới hạn được methods thử gọi theo môi trường.
- Biết khi nào cần proxy hoặc backend plugin.
- Service thật vẫn enforce authorization ở server.

### Câu hỏi tự kiểm tra

1. API entity khác API endpoint đang chạy như thế nào?
2. `spec.definition` và `servers` có vai trò gì?
3. `Try It Out` gửi request từ browser hay từ Catalog backend?
4. Vì sao thiếu `servers` có thể khiến request đi về origin Backstage?
5. Vì sao API definition có security scheme mà vẫn có thể trả 401?
6. Khác biệt giữa authentication và authorization là gì?
7. Vì sao `spec.owner` không tự cấp quyền gọi API?
8. Khi nào cần dùng Backstage proxy?
9. Vì sao `credentials: require` không có nghĩa upstream đã xác thực user?
10. Cách nào để tắt Try It Out hoặc giới hạn HTTP methods?
11. Vì sao không nên đưa API key dùng chung vào requestInterceptor?
12. Catalog REST API khác Payments API thật ở đâu?

## 13. Tài liệu tham khảo

- [Backstage — Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage — API Documentation plugin](https://github.com/backstage/backstage/tree/master/plugins/api-docs)
- [Backstage — API Docs plugin reference](https://backstage.io/api/stable/modules/_backstage_plugin-api-docs.html)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Proxying](https://backstage.io/docs/plugins/proxying/)
- [Backstage — Call Existing API](https://backstage.io/docs/next/plugins/call-existing-api/)
- [Backstage — Software Catalog REST API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [Swagger UI — Configuration](https://swagger.io/docs/open-source-tools/swagger-ui/usage/configuration/)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)

> **Lưu ý phiên bản:** API Docs extension, renderer, Swagger UI configuration và frontend wiring có thể khác giữa new frontend system, old frontend system và phiên bản plugin. Các ví dụ proxy là cấu hình backend tổng quát; cần kiểm tra target, credential mode, allowed headers/methods và policy của API gateway trong môi trường triển khai. Ví dụ chỉ mô tả request sandbox; không dùng Try It Out để thao tác dữ liệu production nếu chưa có kiểm soát phù hợp. Bài này tập trung vào phân biệt contract, thử gọi và quyền truy cập; chưa thực hiện vòng Content QA chuyên môn.

