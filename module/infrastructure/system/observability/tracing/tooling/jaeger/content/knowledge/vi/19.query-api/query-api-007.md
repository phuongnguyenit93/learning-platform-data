# Rủi ro phụ thuộc trực tiếp vào endpoint JSON nội bộ của giao diện

Một ứng dụng nội bộ có thể cần lấy danh sách service, tìm trace, hiển thị span hoặc dựng trang điều tra riêng từ Jaeger. Cách nhanh nhất thường là mở Jaeger UI trong trình duyệt, xem tab Network, sao chép một request JSON mà giao diện đang gọi rồi dùng request đó trong dashboard hoặc script. Cách làm này có thể hoạt động trong thời gian dài, nhưng tạo ra phụ thuộc vào chi tiết triển khai của giao diện mà Jaeger không cam kết duy trì như một hợp đồng tích hợp.

Cần phân biệt endpoint được tài liệu Jaeger công bố và hỗ trợ với endpoint nội bộ chỉ được frontend sử dụng. Một đường dẫn có dạng JSON hoặc nằm dưới tiền tố `/api` không tự động là API ổn định. Ngược lại, một endpoint được UI gọi vẫn có thể là Query API được hỗ trợ nếu tài liệu của đúng phiên bản công bố nó và định nghĩa contract. Quyết định tích hợp phải dựa trên hợp đồng được hỗ trợ, không dựa trên việc request hiện đang chạy được trong trình duyệt.

Với Jaeger v2, Query service cung cấp khả năng truy vấn trace và metadata theo cấu hình triển khai. Phiên bản Jaeger, query extension, storage backend, authentication proxy và cách đóng gói UI có thể ảnh hưởng endpoint thực tế. Vì vậy, đội phát triển cần xác minh API trong tài liệu của release đang chạy, đặt một lớp tích hợp có kiểm soát và kiểm thử contract khi nâng cấp.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung phân tích rủi ro khi phụ thuộc trực tiếp vào endpoint JSON nội bộ của UI, cách nhận diện API được hỗ trợ, cách thiết kế adapter/facade, xử lý thay đổi phiên bản, bảo mật và kiểm thử tương thích.

## 1. Endpoint UI nội bộ và API được hỗ trợ

Một giao diện web thường cần gọi backend để tải dữ liệu. Frontend có thể gọi một API công khai, một backend-for-frontend (BFF), hoặc một route nội bộ chỉ phục vụ đúng phiên bản UI đó.

Các loại endpoint cần phân biệt:

| Loại endpoint | Mục đích | Có thể dùng cho tích hợp dài hạn? |
|---|---|---|
| Supported Query API | Hợp đồng truy vấn được tài liệu hóa và hỗ trợ | Có, trong giới hạn contract và version policy |
| UI internal endpoint | Request riêng mà frontend dùng để dựng màn hình | Không nên phụ thuộc nếu không có cam kết hỗ trợ |
| Backend storage API | API trực tiếp của Elasticsearch/OpenSearch hoặc storage khác | Chỉ dùng khi use case yêu cầu và schema được quản lý riêng |
| Custom integration facade | API do tổ chức tự xây để che giấu thay đổi của Jaeger | Có, nếu tổ chức quản lý contract và vận hành |
| Browser-only route | Route phục vụ asset, session hoặc state của UI | Không phải giao diện tích hợp dữ liệu |

Một endpoint được UI gọi không tự động thuộc nhóm UI internal. Cần kiểm tra tài liệu API, OpenAPI/Swagger nếu release cung cấp, chính sách tương thích và thông tin deprecation. Nếu tài liệu công bố endpoint là Query API thì có thể dùng theo contract. Nếu chỉ tìm thấy nó trong JavaScript bundle hoặc Network panel mà không có cam kết hỗ trợ, hãy coi đó là implementation detail.

### 1.1. Hợp đồng API là gì?

Hợp đồng API mô tả những điều bên gọi có thể dựa vào:

- HTTP method và route.
- Query parameters và kiểu dữ liệu.
- Request/response schema.
- Ý nghĩa của trường và đơn vị thời gian.
- Error status và error body.
- Authentication, authorization và tenant scope.
- Pagination, sorting và giới hạn kết quả.
- Versioning, deprecation và compatibility policy.

Nếu một endpoint không có contract rõ ràng, client không biết trường nào bắt buộc, trường nào có thể đổi, cách xử lý dữ liệu thiếu hay liệu kết quả có bị giới hạn ngầm.

### 1.2. Vì sao UI endpoint có thể thay đổi?

Frontend cần tối ưu cho trải nghiệm người dùng. Khi UI thay đổi, đội phát triển có thể:

- Đổi tên route hoặc query parameter.
- Chuyển từ REST sang GraphQL hoặc BFF.
- Gộp nhiều request thành một request.
- Đổi response shape để giảm payload.
- Thêm trường chỉ phục vụ component.
- Thay đổi cách phân trang hoặc tải dữ liệu.
- Đổi cơ chế session, CSRF hoặc authentication.
- Di chuyển endpoint giữa UI server và Query service.

Những thay đổi này có thể hợp lý với sản phẩm, nhưng phá vỡ script hoặc dashboard bên ngoài nếu client phụ thuộc vào request nội bộ.

## 2. Rủi ro khi phụ thuộc trực tiếp vào endpoint JSON nội bộ

### 2.1. Contract drift và thay đổi schema

Một UI endpoint có thể trả JSON với cấu trúc không được công bố. Client tự giả định các trường như `data`, `items`, `traceID`, `spans` hoặc `processes` luôn tồn tại. Một bản nâng cấp UI có thể đổi tên, lồng sâu hoặc loại bỏ trường mà không xem đây là breaking change của API công khai.

Hậu quả:

- Dashboard hiển thị rỗng dù Jaeger vẫn có trace.
- Script parse JSON lỗi sau khi nâng cấp.
- Client bỏ qua trường mới hoặc hiểu sai giá trị cũ.
- Integration tạo dữ liệu sai mà không báo lỗi rõ ràng.

Không nên viết client dựa trên response mẫu lấy từ một lần mở DevTools. Cần có schema được tài liệu hóa hoặc schema do facade của tổ chức định nghĩa.

### 2.2. Phụ thuộc vào cấu trúc frontend

Một request nội bộ có thể được tạo từ state của React/Vue hoặc một lớp frontend cụ thể. Nó có thể cần cookie, session token, CSRF header, route prefix hoặc một request bootstrap trước đó. Script chạy độc lập sẽ thất bại khi không có ngữ cảnh trình duyệt.

Khi frontend thay đổi cách quản lý session hoặc chuyển sang BFF, request cũ có thể không còn được chấp nhận. Việc mô phỏng browser session trong backend integration cũng làm tăng độ phức tạp và bề mặt bảo mật.

### 2.3. Thay đổi cách xác thực và phân quyền

UI có thể dùng cookie đăng nhập, reverse proxy hoặc cơ chế SSO. Endpoint nội bộ không nhất thiết có authentication contract phù hợp cho service-to-service. Tích hợp bằng cách sao chép cookie từ trình duyệt hoặc dùng tài khoản cá nhân tạo ra rủi ro:

- Credential hết hạn hoặc bị thu hồi.
- Quyền truy cập phụ thuộc người đăng nhập.
- Token bị lộ trong log hoặc script.
- Không có audit identity riêng cho integration.
- Quyền của client rộng hơn nhu cầu truy vấn.

Tích hợp backend nên dùng identity riêng, quyền tối thiểu và cơ chế auth được hỗ trợ cho môi trường triển khai.

### 2.4. Thay đổi giới hạn và semantics truy vấn

UI thường chỉ tải dữ liệu phù hợp với một màn hình. Endpoint nội bộ có thể áp dụng giới hạn kết quả, sort order hoặc time range mặc định mà frontend hiểu nhưng client ngoài không biết.

Ví dụ, một dashboard giả định response chứa mọi trace của một service trong một giờ. Endpoint có thể chỉ trả một trang đầu, giới hạn số trace, cắt span hoặc áp dụng khoảng thời gian mặc định. Dashboard khi đó đưa ra kết luận thiếu dữ liệu.

Cần biết rõ:

- Giới hạn kết quả tối đa.
- Có pagination hay không.
- Pagination dùng offset, cursor hay cơ chế khác.
- Time range được diễn giải theo đơn vị nào.
- Kết quả có sort ổn định không.
- Có thể trả partial result không.
- Query timeout và giới hạn tải là gì.

Không tự thêm `page=2`, `limit=1000` hoặc cursor giả định nếu API không công bố semantics đó.

### 2.5. Tích hợp bị khóa vào một phiên bản

Nếu client gọi route nội bộ, tổ chức vô tình tạo compatibility requirement với UI build cụ thể. Nâng Jaeger, đổi container image hoặc thay reverse proxy có thể phá tích hợp dù Query API chính thức vẫn tương thích.

Điều này khiến việc nâng cấp phải kiểm thử những phụ thuộc không được Jaeger công nhận. Một thay đổi frontend nhỏ có thể trở thành incident của dashboard nghiệp vụ.

### 2.6. Rủi ro hiệu năng và tải truy vấn

UI endpoint được thiết kế cho tương tác người dùng có thể không chịu được polling dày hoặc truy vấn song song từ nhiều hệ thống. Một script gọi mỗi vài giây có thể tạo tải lớn lên Query service và storage.

Các vấn đề có thể gặp:

- Query fan-out nhiều shard.
- Response trace lớn.
- Nhiều request trùng lặp.
- Không có cache phù hợp.
- Không có rate limit rõ ràng.
- Query timeout làm client retry liên tục.

Không dùng endpoint nội bộ như một API metrics streaming. Nếu cần dashboard liên tục, cân nhắc metrics phù hợp, cache, polling có giới hạn hoặc pipeline sự kiện riêng.

### 2.7. Rủi ro bảo mật và dữ liệu

Trace có thể chứa attributes nhạy cảm, exception messages, URL, định danh giao dịch hoặc metadata của service. Endpoint UI nội bộ có thể trả nhiều dữ liệu hơn màn hình đang hiển thị, hoặc không có cơ chế phân quyền theo service/tenant như client kỳ vọng.

Một integration cần xác định:

- Ai được phép truy vấn service nào?
- Có tenant/namespace isolation không?
- Trace attributes nào được phép hiển thị?
- Có cần redaction trước khi trả dữ liệu không?
- Log của client có ghi TraceId hoặc payload nhạy cảm không?
- Có audit truy vấn và giới hạn export dữ liệu không?

Không coi việc endpoint đang ẩn sau UI login là một mô hình authorization đủ cho service-to-service.

## 3. Cách xác định endpoint có được hỗ trợ hay không

Thực hiện theo thứ tự:

1. Xác định Jaeger version và image digest đang chạy.
2. Mở tài liệu API của đúng release.
3. Tìm Query API hoặc API reference tương ứng.
4. Đối chiếu HTTP method, path, query parameters và response schema.
5. Kiểm tra OpenAPI/Swagger hoặc API spec nếu release cung cấp.
6. Đọc release notes và deprecation notes.
7. Xác minh auth, proxy prefix và network exposure trong deployment.
8. Chỉ dùng endpoint ngoài tài liệu khi đã chấp nhận rõ rủi ro và có lớp cách ly do tổ chức quản lý.

Không suy luận API contract từ tên route. `/api/traces` hoặc `/api/services` có thể là Query API trong một phiên bản/cấu hình, nhưng đường dẫn tương tự ở một frontend khác có thể chỉ là endpoint nội bộ. Tài liệu đúng release mới là căn cứ.

### 3.1. Kiểm tra từ Jaeger UI và browser Network

DevTools hữu ích để khám phá request UI gửi, nhưng chỉ nên dùng để hiểu luồng dữ liệu:

- Mở Jaeger UI và thực hiện một thao tác tìm trace.
- Quan sát request, response status và payload.
- Ghi lại endpoint, headers và query parameters phục vụ phân tích.
- So sánh với API reference của release.
- Phân loại request là documented API hay UI implementation detail.

Không sao chép cookie, bearer token hoặc session header vào script. Không đưa dữ liệu xác thực vào issue, log hoặc tài liệu.

### 3.2. Kiểm tra cấu hình deployment

Đối chiếu:

- Jaeger Query service và port.
- Ingress/reverse proxy path prefix.
- TLS termination.
- Authentication proxy hoặc OIDC gateway.
- NetworkPolicy và service account.
- Query extension configuration.
- Jaeger version và backend storage.

Một API được hỗ trợ vẫn có thể không truy cập được từ client do network/auth policy. Đừng khắc phục bằng cách gọi route nội bộ từ trình duyệt nếu service-to-service access chưa được thiết kế.

## 4. Chọn giao diện tích hợp phù hợp

Không phải mọi nhu cầu đều cần truy vấn raw trace qua Jaeger API.

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Mở trace cụ thể để điều tra | Jaeger UI với TraceId hoặc supported Query API | Giữ trải nghiệm và semantics của Jaeger |
| Tìm trace theo service/time range | Supported Query API của release | Dùng contract truy vấn được công bố |
| Dashboard request rate, error rate, latency | Prometheus/Grafana hoặc metrics backend | Metrics phù hợp cho tổng hợp và polling |
| Quan hệ service-to-service | Servicegraph metrics hoặc nguồn dependency được hỗ trợ | Tránh truy vấn lặp lại nhiều trace để dựng graph |
| Phân tích nghiệp vụ theo event | Event/log/analytics pipeline riêng | Trace backend không phải kho dữ liệu nghiệp vụ tổng quát |
| Tích hợp nhiều Jaeger version | Adapter/facade do tổ chức quản lý | Cô lập khác biệt phiên bản |
| Lưu trữ và tìm kiếm chuyên sâu | API/storage contract được hỗ trợ | Tránh phụ thuộc schema index nội bộ |

Ví dụ, một dashboard muốn hiển thị error rate theo service mỗi 30 giây không nên tải hàng nghìn trace rồi tự đếm. Hãy dùng metrics được tạo từ instrumentation hoặc Collector. Jaeger Query API phù hợp hơn khi người dùng cần mở một trace cụ thể để điều tra.

## 5. Thiết kế adapter/facade giữa ứng dụng và Jaeger

Nếu nhiều hệ thống cần truy cập trace, tạo một lớp adapter nội bộ để gom logic xác thực, query validation, giới hạn tải và chuẩn hóa response. Adapter gọi supported Query API của Jaeger, còn client nội bộ chỉ phụ thuộc contract do tổ chức định nghĩa.

~~~mermaid
flowchart LR
    A["Dashboard / Automation / Internal tools"] --> B["Observability API facade"]
    B --> C["AuthN / AuthZ"]
    C --> D["Query validation and limits"]
    D --> E["Jaeger supported Query API"]
    E --> F["Jaeger Query service"]
    F --> G[("Trace storage")]
    B --> H["Audit / Metrics / Logs"]
~~~

Lợi ích:

- UI và client nghiệp vụ không cần biết endpoint nội bộ.
- Jaeger version có thể thay đổi sau một adapter boundary.
- Có thể áp dụng auth và rate limit nhất quán.
- Response được chuẩn hóa theo contract nội bộ.
- Có thể cache các truy vấn metadata ít thay đổi.
- Dễ kiểm thử và theo dõi lỗi.

Adapter không làm endpoint nội bộ trở thành API được hỗ trợ. Nó chỉ cách ly phụ thuộc; phần gọi Jaeger vẫn cần dùng contract chính thức hoặc chấp nhận một rủi ro được quản lý.

### 5.1. Định nghĩa contract nội bộ

Một contract đơn giản nên nêu:

- Version của facade.
- Endpoint và HTTP method.
- Request schema.
- Response schema.
- Ý nghĩa timestamp và timezone.
- Giới hạn time range và kết quả.
- Pagination nếu được hỗ trợ.
- Error codes.
- Authentication và authorization.
- Cache behavior và freshness.
- Deprecation policy.

Ví dụ contract do tổ chức định nghĩa:

~~~http
GET /observability/v1/services/{service}/traces?start=<timestamp>&end=<timestamp>&limit=<bounded-limit>
Authorization: Bearer <service-token>
~~~

Response minh họa:

~~~json
{
  "items": [
    {
      "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
      "startTimeUnixNano": "1733659200000000000",
      "durationMs": 125,
      "rootService": "checkout-api"
    }
  ],
  "nextCursor": null
}
~~~

Đây là ví dụ về contract của facade, không phải tuyên bố rằng Jaeger Query API có đúng route hoặc response shape này. Tổ chức cần version, tài liệu và test riêng cho API của mình.

### 5.2. Giữ logic Jaeger trong một module

Không để mọi client tự tạo URL Jaeger hoặc parse raw response. Đưa logic vào một module duy nhất:

- Query client: giao tiếp với supported API.
- Mapper: chuyển response Jaeger sang model nội bộ.
- Validator: giới hạn service, time range và filters.
- Auth provider: cấp credential service-to-service.
- Error mapper: ánh xạ lỗi Jaeger sang lỗi facade.
- Telemetry: metrics/logs cho request, latency và failure.

Nếu Jaeger đổi response trong một bản nâng cấp, chỉ adapter cần thay đổi sau khi contract test xác nhận.

## 6. Các quy tắc khi gọi Query API

### 6.1. Xác thực query parameters

Client cần kiểm tra input trước khi gửi:

- Service name có thuộc phạm vi được phép không.
- Start/end timestamp hợp lệ và start nhỏ hơn end.
- Time range không vượt giới hạn.
- Operation/tag filter có kích thước hợp lý.
- Limit không vượt quota.
- TraceId có đúng định dạng.
- Không cho phép URL hoặc query string tùy ý từ người dùng đi thẳng vào backend.

Validation giúp tránh query quá rộng và giảm nguy cơ abuse.

### 6.2. Timestamp và timezone

API có thể dùng Unix seconds, milliseconds, microseconds hoặc nanoseconds tùy endpoint/schema. Không đoán đơn vị từ số chữ số rồi dùng trực tiếp. Đọc API spec và viết conversion ở một nơi.

Đối với trace, timestamp thường được biểu diễn ở độ chính xác cao. Khi chuyển sang JavaScript Date hoặc hệ thống chỉ hỗ trợ milliseconds, có thể mất độ chính xác. Giữ raw timestamp hoặc integer/string theo contract nếu cần đối chiếu span chính xác.

Luôn ghi timezone rõ ràng khi hiển thị thời gian. Tránh so sánh timestamp local với UTC mà không chuyển đổi.

### 6.3. Giới hạn kết quả và pagination

Một truy vấn có thể trả nhiều trace và response lớn. Dùng limit có giới hạn nếu API hỗ trợ. Nếu có cursor/token pagination, lưu cursor theo đúng contract và không tự tạo offset.

Không giả định mọi endpoint Jaeger đều hỗ trợ pagination giống nhau. Một số truy vấn có thể chỉ có giới hạn kết quả hoặc semantics riêng. Nếu không có pagination ổn định, chia time range hoặc service scope theo cách được API hỗ trợ; không phát sinh hàng trăm truy vấn đồng thời.

### 6.4. Query timeout và retry

Thiết lập timeout cho kết nối và toàn bộ request. Retry chỉ với lỗi tạm thời phù hợp, dùng exponential backoff và jitter. Không retry vô hạn với 400, 401 hoặc 403.

Với 429 hoặc 503, tôn trọng Retry-After nếu backend/proxy cung cấp. Giới hạn số lần retry và tổng thời gian. Một query đã timeout có thể vẫn đang chạy ở backend; retry dồn dập làm tăng tải thêm.

### 6.5. Cache

Metadata như danh sách service hoặc operation có thể được cache trong thời gian ngắn nếu yêu cầu freshness cho phép. Trace search thường nhạy với thời gian và dữ liệu mới nên cần TTL cache thận trọng.

Cache key cần bao gồm các tham số có ảnh hưởng kết quả, ví dụ tenant, service, time range, filters và query API version. Không chia sẻ cache giữa tenant hoặc principal có quyền khác nhau.

### 6.6. Xử lý response linh hoạt nhưng có kiểm soát

Client nên:

- Xác thực các trường bắt buộc.
- Cho phép bỏ qua trường bổ sung nếu contract cho phép.
- Không coi trường thiếu là giá trị mặc định hợp lệ nếu ngữ nghĩa quan trọng.
- Phân biệt response rỗng với lỗi truy vấn.
- Kiểm tra Content-Type và response size.
- Không parse payload lớn không giới hạn vào memory.

Tolerant reader không có nghĩa chấp nhận mọi response. Khi trường bắt buộc biến mất hoặc kiểu dữ liệu thay đổi, fail rõ ràng và phát cảnh báo contract mismatch.

## 7. Ví dụ gọi API theo contract được hỗ trợ

Trước khi triển khai, thay base URL và path bằng endpoint được tài liệu của Jaeger release hiện tại công bố. Ví dụ sau minh họa cách gọi HTTP tổng quát; placeholder không phải route nội bộ hay endpoint cụ thể của Jaeger.

~~~bash
curl --fail-with-body \
  --connect-timeout 3 \
  --max-time 10 \
  -H "Accept: application/json" \
  -H "Authorization: Bearer $JAEGER_QUERY_TOKEN" \
  "$JAEGER_QUERY_BASE/<documented-query-route>?<documented-parameters>"
~~~

Lưu ý:

- Dùng HTTPS và xác minh certificate trong môi trường production.
- Cấp token qua secret manager hoặc workload identity.
- Không in token vào terminal log.
- Không hardcode cookie của UI.
- Dùng route/parameters đã xác minh trong tài liệu release.
- Giới hạn response size và timeout ở client/proxy.

### 7.1. Ví dụ client TypeScript có timeout

~~~typescript
type QueryResult<T> = {
  items: T[];
};

class QueryApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
  }
}

async function getJson<T>(
  baseUrl: string,
  documentedPath: string,
  token: string,
): Promise<T> {
  const url = new URL(documentedPath, baseUrl);
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8_000);

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: {
        Accept: "application/json",
        Authorization: `Bearer ${token}`,
      },
      signal: controller.signal,
    });

    if (!response.ok) {
      throw new QueryApiError(
        `Jaeger Query API returned HTTP ${response.status}`,
        response.status,
      );
    }

    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.includes("application/json")) {
      throw new QueryApiError("Unexpected response content type");
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof QueryApiError) {
      throw error;
    }

    if (controller.signal.aborted) {
      throw new QueryApiError("Jaeger Query API request timed out");
    }

    throw new QueryApiError("Jaeger Query API request failed");
  } finally {
    clearTimeout(timeout);
  }
}
~~~

Đoạn code minh họa cách xử lý timeout và HTTP errors. Trong ứng dụng thực tế, bổ sung schema validation bằng thư viện phù hợp, kiểm tra URL/path allowlist, retry policy có giới hạn và logging không chứa token hoặc payload nhạy cảm. Kiểu `QueryResult<T>` chỉ là ví dụ contract nội bộ; response Jaeger thực tế cần map theo API spec của release.

## 8. Quản lý version và compatibility

### 8.1. Ghi nhận phiên bản đang chạy

Lưu lại:

- Jaeger image tag và digest.
- Jaeger version.
- Query service endpoint và path prefix.
- Storage backend/version.
- Ingress/reverse proxy version/config.
- Authentication proxy hoặc identity provider.
- API spec/OpenAPI revision nếu có.
- Adapter version và contract version.

Không chỉ ghi `latest`. Cần biết chính xác binary nào đã được triển khai khi một integration bắt đầu lỗi.

### 8.2. Compatibility matrix

Duy trì bảng tương thích:

| Jaeger release | API contract | Adapter version | Kiểm thử |
|---|---|---|---|
| Release hiện tại | Query API spec đã pin | v1 | PASS/FAIL theo pipeline |
| Release nâng cấp | Spec mục tiêu | v2 hoặc tương thích | Chạy staging trước rollout |
| Release cũ cần hỗ trợ | Spec cũ được ghi nhận | Adapter mapping tương ứng | Chỉ duy trì trong thời hạn đã định |

Không giả định minor/patch release luôn giữ mọi UI internal endpoint. Với supported API, đọc release notes và deprecation policy; vẫn chạy integration tests trước khi nâng cấp.

### 8.3. Quy trình nâng cấp

1. Chọn Jaeger release mục tiêu.
2. Đọc API documentation và release notes.
3. So sánh route, query parameters và response schema.
4. Cập nhật API spec hoặc adapter mapping.
5. Chạy contract tests với phiên bản mục tiêu.
6. Chạy staging end-to-end với dữ liệu trace đại diện.
7. Canary adapter hoặc Query service nếu kiến trúc hỗ trợ.
8. Theo dõi error rate, latency và response validation.
9. Rollback nếu contract hoặc query behavior không đạt.
10. Gỡ code tương thích cũ sau thời gian chuyển đổi được phê duyệt.

Nếu integration hiện phụ thuộc endpoint không tài liệu hóa, hãy coi nâng cấp Jaeger/UI là thay đổi có rủi ro cao cho tới khi thay thế hoặc cô lập phụ thuộc đó.

## 9. Contract testing cho integration

Contract test kiểm tra client và server có còn đồng ý về request/response. Với Jaeger integration, cần test cả schema và semantics.

Các nhóm kiểm thử:

- Route và HTTP method tồn tại.
- Query parameters được chấp nhận.
- Timestamp đúng đơn vị và timezone.
- Response Content-Type đúng.
- Các trường bắt buộc hiện diện và đúng kiểu.
- TraceId và span fields map đúng.
- Response rỗng được xử lý hợp lệ.
- HTTP 400/401/403/404/429/5xx được map đúng.
- Timeout và backend unavailable không làm client treo.
- Query limit và pagination tuân theo contract.
- Authorization không cho truy vấn vượt scope.
- Upgrade Jaeger không phá adapter.

### 9.1. Fixture response

Lưu response mẫu đã được làm sạch dữ liệu nhạy cảm và gắn với API version cụ thể. Fixture nên bao gồm:

- Trace có nhiều span.
- Trace có lỗi.
- Trace không có span con.
- Response rỗng.
- Attribute không có hoặc có kiểu dữ liệu khác.
- Error response.
- Response có trường bổ sung.

Không dùng fixture lấy từ endpoint UI không được tài liệu hóa làm contract chính thức. Nếu cần duy trì tạm thời, đánh dấu fixture là compatibility snapshot của một Jaeger build cụ thể và có ngày hết hạn.

### 9.2. Consumer-driven contract

Nếu nhiều client dùng facade, các client có thể mô tả trường và semantics mà họ cần. Facade kiểm tra thay đổi có phá contract không trước khi release.

Không để client phụ thuộc toàn bộ raw response của Jaeger. Chỉ expose các trường có use case và owner rõ ràng. Điều này giảm tác động khi Jaeger thêm hoặc thay đổi các trường không liên quan.

## 10. Xử lý lỗi và quan sát integration

Một integration tốt phải tự quan sát được. Tạo metrics riêng cho:

- Request count theo operation và status class.
- Request latency.
- Timeout count.
- Response validation failures.
- Jaeger upstream 4xx/5xx.
- Rate limit responses.
- Cache hit/miss.
- Payload size.
- Query volume theo client/service.
- Authentication/authorization denials.

Không đưa TraceId, user ID, URL đầy đủ hoặc token vào metric labels. Các giá trị có cardinality cao nên ở log có kiểm soát hoặc trace attributes phù hợp, không dùng làm dimensions metrics.

### 10.1. Ma trận lỗi HTTP

| HTTP status | Diễn giải thường gặp | Cách xử lý |
|---|---|---|
| 400 | Query parameter hoặc request không hợp lệ | Không retry; sửa request |
| 401 | Thiếu hoặc token không hợp lệ | Kiểm tra identity/token |
| 403 | Identity không có quyền | Kiểm tra policy và scope |
| 404 | Route hoặc resource không tồn tại | Xác minh API version/path |
| 408 | Request timeout ở proxy/server | Giới hạn retry, kiểm tra query/backend |
| 429 | Rate limit | Tôn trọng Retry-After và giảm concurrency |
| 500 | Lỗi phía server | Ghi request context an toàn, retry có giới hạn nếu phù hợp |
| 502/503/504 | Upstream unavailable/overloaded/timeout | Kiểm tra Query service, proxy và storage |

Không map mọi lỗi thành response rỗng. Nếu API trả 403 nhưng facade trả `items: []`, người dùng sẽ hiểu sai rằng service không có trace. Giữ khác biệt giữa “không có dữ liệu” và “không thể truy vấn”.

### 10.2. Log có cấu trúc

Log nên có:

- Correlation ID của request facade.
- Client identity.
- Jaeger release/API contract version.
- Operation name.
- HTTP status.
- Duration.
- Retry count.
- Kết quả schema validation.

Không log bearer token, session cookie, toàn bộ trace payload hoặc dữ liệu nhạy cảm. Có thể log TraceId nếu policy cho phép và log access được kiểm soát.

## 11. Di chuyển khỏi endpoint UI nội bộ

Nếu đã có client phụ thuộc endpoint UI nội bộ, cần lập kế hoạch chuyển đổi theo từng bước.

### Bước 1: Inventory phụ thuộc

Tìm các ứng dụng, script, dashboard và cron job đang gọi endpoint. Ghi lại route, method, parameters, headers, response fields và tần suất gọi. Không ghi lại credential.

### Bước 2: Phân loại contract

Với từng endpoint, xác định:

- Có trong API documentation của release không?
- Có OpenAPI spec không?
- Có deprecation policy không?
- Có auth/service identity được hỗ trợ không?
- Có pagination/limit semantics rõ không?
- Có tương thích với version mục tiêu không?

### Bước 3: Xác định use case

Nếu client chỉ cần request rate hoặc latency, chuyển sang metrics. Nếu cần trace detail, dùng supported Query API. Nếu cần một schema riêng cho nhiều client, tạo facade.

### Bước 4: Xây adapter và contract

Tạo endpoint nội bộ có version, request/response schema, validation, auth và rate limit. Adapter gọi supported Query API và map dữ liệu.

### Bước 5: Chạy song song

Trong một khoảng thời gian, so sánh kết quả giữa client cũ và adapter mới trên cùng time range/filter. Kiểm tra số trace, TraceId, span count và error handling. Chú ý sampling và giới hạn kết quả để so sánh đúng.

### Bước 6: Chuyển client

Chuyển từng consumer sang facade/API được hỗ trợ. Theo dõi lỗi, latency và tải Query service.

### Bước 7: Loại bỏ phụ thuộc cũ

Sau khi tất cả consumer chuyển đổi và có thời gian ổn định, xóa route/client code cũ. Cập nhật tài liệu ownership và compatibility matrix.

Không xóa endpoint hoặc thay UI trước khi inventory xác nhận không còn consumer phụ thuộc.

## 12. Tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Integration hỏng sau khi nâng Jaeger | UI route hoặc response schema thay đổi | Đối chiếu API docs, release notes và contract test |
| Browser hoạt động nhưng script 401 | Endpoint dựa vào cookie/session/CSRF | Dùng service identity và auth contract được hỗ trợ |
| UI thấy trace nhưng dashboard không thấy | Client dùng sai time unit, filter hoặc pagination | Kiểm tra request semantics và response mapping |
| Dashboard chỉ hiển thị một phần trace | Endpoint có result limit hoặc response bị cắt | Kiểm tra limit/pagination được tài liệu hóa |
| Request trả 200 nhưng dữ liệu thiếu | Response shape hoặc query semantics thay đổi | Validate schema và so sánh với trace mẫu |
| Query service quá tải | Polling dày, truy vấn rộng, response lớn | Thêm rate limit, cache và giới hạn time range |
| Client không tìm thấy route | Proxy prefix hoặc endpoint đổi | Kiểm tra deployment config và API version |
| Dữ liệu của tenant khác xuất hiện | Authorization/cache key không tách tenant | Kiểm tra auth scope và cache isolation |
| Không phân biệt rỗng với lỗi | Client map mọi status thành empty list | Tách response rỗng và upstream failure |
| Client parse lỗi khi có field mới | Parser giả định schema đóng | Dùng schema validation và tolerant reader có kiểm soát |

## 13. Thực hành: xây integration an toàn cho Jaeger

Mục tiêu là xây một client tìm trace qua contract được hỗ trợ và có thể nâng Jaeger mà không làm các ứng dụng nghiệp vụ phụ thuộc vào UI implementation.

### Bước 1: Ghi nhận phiên bản

Ghi Jaeger v2 release, image digest, query endpoint, storage backend và reverse proxy path.

### Bước 2: Tìm API contract

Mở tài liệu của đúng release. Xác định endpoint truy vấn service/trace, parameters, response schema, auth và limits. Nếu không tìm thấy contract cho request UI đang dùng, đánh dấu request đó là nội bộ.

### Bước 3: Xác định nhu cầu client

Ghi rõ client cần trace detail, service metadata hay metrics tổng hợp. Không lấy toàn bộ trace nếu chỉ cần một chỉ số đã có trong metrics backend.

### Bước 4: Thiết kế facade

Định nghĩa route versioned, schema, auth, time range limit, rate limit và error mapping. Chỉ expose các trường cần thiết.

### Bước 5: Viết client

Client gọi documented Query API, có timeout, validation, giới hạn response, retry có điều kiện và logging an toàn. Không phụ thuộc cookie của Jaeger UI.

### Bước 6: Viết contract tests

Dùng fixture đã làm sạch và test với Jaeger staging. Xác minh schema, error statuses, timestamp, filters và pagination theo tài liệu.

### Bước 7: Kiểm thử nâng cấp

Triển khai release Jaeger mục tiêu trong staging. Chạy lại contract tests và kiểm tra dữ liệu thực. Xác nhận thay đổi UI không làm hỏng facade nếu Query API contract vẫn giữ nguyên.

### Bước 8: Theo dõi production

Theo dõi latency, upstream error, request volume, timeout, cache và schema validation. Đặt cảnh báo cho lỗi tăng đột biến hoặc response bất thường.

## 14. Nguyên tắc vận hành

- Chỉ xem endpoint là supported khi tài liệu của release công bố contract hoặc nhà cung cấp xác nhận hỗ trợ.
- Không suy ra API ổn định từ việc UI đang gọi một route JSON.
- Ghi Jaeger version, image digest và API contract version.
- Dùng service identity thay vì cookie/session cá nhân.
- Đặt facade/adaptor để cô lập khác biệt phiên bản nếu có nhiều consumer.
- Chọn metrics cho nhu cầu tổng hợp; dùng Query API cho điều tra trace.
- Xác thực input, time range, filters, response size và result limits.
- Không giả định pagination hoặc timestamp unit nếu spec không nêu.
- Có timeout, retry có giới hạn, backoff và rate limiting.
- Phân biệt response rỗng với lỗi upstream.
- Không ghi token, cookie hoặc trace payload nhạy cảm vào log.
- Kiểm thử contract trên mỗi lần nâng Jaeger hoặc proxy.
- Có migration plan cho client đang phụ thuộc endpoint không tài liệu hóa.
- Theo dõi query latency, error rate, rate limit và schema mismatch.
- Không truy cập trực tiếp storage schema nếu Query API đáp ứng use case.

## 15. Checklist hoàn thành

- [ ] Phân biệt supported Query API với UI internal endpoint.
- [ ] Xác minh endpoint từ tài liệu Jaeger đúng release.
- [ ] Không coi mọi route `/api` là contract ổn định.
- [ ] Hiểu rủi ro schema drift, auth, pagination và query semantics.
- [ ] Chọn đúng tín hiệu: metrics cho tổng hợp, Query API cho trace detail.
- [ ] Ghi Jaeger version, image digest và API spec.
- [ ] Có service identity và quyền tối thiểu.
- [ ] Có adapter/facade nếu nhiều client cần schema ổn định.
- [ ] Có request validation, time range và result limits.
- [ ] Xử lý timestamp unit và timezone theo spec.
- [ ] Có timeout, retry policy, backoff và rate limit.
- [ ] Phân biệt empty result với 4xx/5xx.
- [ ] Có contract tests và fixture đã làm sạch dữ liệu.
- [ ] Kiểm thử compatibility trước khi nâng Jaeger.
- [ ] Theo dõi latency, errors, payload size và schema mismatch.
- [ ] Đã inventory và có lộ trình thay thế endpoint nội bộ nếu đang sử dụng.

## Tài liệu tham khảo

- [Jaeger documentation — phiên bản và API reference](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger project source and release history](https://github.com/jaegertracing/jaeger)
- [OpenTelemetry — Trace API and SDK](https://opentelemetry.io/docs/specs/otel/trace/)
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
