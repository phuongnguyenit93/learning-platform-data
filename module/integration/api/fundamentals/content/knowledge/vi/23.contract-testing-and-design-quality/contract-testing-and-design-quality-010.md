# Consumer-driven contract và xác minh kỳ vọng của bên sử dụng

## 1. Một API “đúng schema” nhưng khiến hệ thống đối tác ngừng hoạt động

Nhóm **Order Service** cung cấp API cho hệ thống kho, ứng dụng thanh toán và trang quản trị. Mỗi bên chỉ sử dụng một phần chức năng:

- Kho cần đọc `id`, `status` và `items[].sku` để chuẩn bị hàng.
- Thanh toán cần `id`, `totalMinor`, `currency` và mã lỗi khi trạng thái không cho phép thanh toán.
- Trang quản trị cần danh sách đơn, phân trang, thứ tự mới nhất và thông báo hủy.

Provider phát hành một bản sửa “không thay đổi JSON Schema”: mọi `GET /orders/{id}` vẫn trả một object hợp lệ, nhưng default `status` của đơn được đổi từ `confirmed` sang `accepted` trong một luồng chuyển trạng thái. Hệ thống kho chỉ xử lý `confirmed` nên dừng xuất hàng. API vẫn trả `HTTP 200`, metrics HTTP không báo lỗi, nhưng **tích hợp đã hỏng về ngữ nghĩa**.

Một vấn đề khác: provider đổi `409 ORDER_NOT_CANCELLABLE` thành `422 INVALID_ORDER_STATE` để “chuẩn hóa lỗi”. Client thanh toán trước đó có nhánh xử lý theo `409 + code`, nên bắt đầu retry thay vì hiển thị bước phục hồi. Đây là thay đổi **hành vi consumer**, dù provider cho rằng lỗi mới chính xác hơn.

**Consumer-driven contract testing (CDC)** giúp các bên ghi nhận cụ thể những interactions mà consumer đang phụ thuộc, rồi cho **provider chạy xác minh trên implementation thật** trước khi phát hành một thay đổi. Nhưng CDC không phải chứng minh toán học rằng mọi tương tác đều an toàn; nó là một lớp kiểm thử có phạm vi rõ và phải được kết hợp với kiểm thử nghiệp vụ, quyền truy cập, đồng thời, hiệu năng và độ tin cậy.

Trong chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** của module `INTEGRATION_API_FUNDAMENTALS`, bài này xây nền tảng áp dụng CDC khi API là **hợp đồng giao tiếp giữa các hệ thống**: từ request-response, HTTP và lỗi, đến phiên bản, khả năng tương thích, bảo mật và các đánh đổi trong vận hành.

## 2. Phân biệt consumer, provider, interaction và contract

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Consumer** | Phần mềm gọi API hoặc xử lý message/event mà bên khác cung cấp. | Warehouse Client gọi Orders API. |
| **Provider** | Dịch vụ chịu trách nhiệm thực thi API hoặc phát message theo hợp đồng. | Order Service. |
| **Interaction** | Một tình huống giao tiếp cụ thể: request, response hoặc message cùng điều kiện liên quan. | `GET /orders/ORD-42` trả `200` với `status:"confirmed"`. |
| **Contract** | Tập kỳ vọng mà consumer và provider cần cùng đáp ứng; có thể được biểu diễn bằng dữ liệu kiểm thử. | Các tương tác `200`, `404`, `409` mà Warehouse Client cần. |
| **Consumer test** | Chạy code consumer với một mock cấu hình theo kỳ vọng và ghi contract. | Client parse `Order.status` từ mock. |
| **Provider verification** | Chạy lại những kỳ vọng contract trên provider implementation thực tế ở môi trường có kiểm soát. | Gọi service test deployment để xác nhận `200` đúng response. |
| **Provider state** | Điều kiện dữ liệu/quyền đầu vào cho một interaction. | “Đơn ORD-42 tồn tại trong tenant A và đã confirmed”. |
| **Contract broker/repository** | Nơi lưu contracts, versions và verification results để phối hợp nhiều bên. | Hệ thống lưu các pacts và ma trận tương thích. |

“Consumer” là **vai trò tại một ranh giới giao tiếp**, không phải tên cố định của một tổ chức. Order Service là *provider* với Warehouse Client, nhưng là *consumer* khi gọi Payment API.

### 2.1. Sơ đồ hai chiều trách nhiệm

```mermaid
sequenceDiagram
    participant C as Consumer application
    participant M as Mock provider
    participant P as Provider application
    participant R as Contract repository
    C->>M: Request từ code consumer thật
    M-->>C: Response theo expectations
    C->>R: Publish contract version
    P->>R: Fetch relevant contracts
    P->>P: Setup provider state
    P->>P: Verify request/response behavior
    P->>R: Publish verification result
    Note over C,P: CI kiểm tính tương thích trước deployment
```

Trong workflow này, **consumer thiết kế kỳ vọng dựa trên nhu cầu của mình**; provider giữ quyền sở hữu implementation và quyết định cách đáp ứng các kỳ vọng đã thống nhất. Không nên cho consumer tự thêm yêu cầu vô hạn vào contract mà provider chưa review.

### 2.2. Contract phải đủ cụ thể nhưng không quá chặt

Kho cần `id` và `status`, không cần một chuỗi base64 của hình ảnh sản phẩm. Nếu contract yêu cầu provider trả **mọi field, đúng thứ tự JSON properties, cùng timestamp và cùng ID ngẫu nhiên**, một thay đổi bổ sung field vô hại có thể làm test vỡ. Ngược lại, matcher chỉ kiểm “response là object bất kỳ” thì không bảo vệ được consumer khi field `status` bị xóa.

Mục tiêu là ghi **những bất biến ở giao diện mà consumer thực sự cần**, với loại và mức chặt tương ứng.

## 3. CDC khác OpenAPI, schema validation, integration và end-to-end testing

Các kỹ thuật bổ sung cho nhau:

| Kỹ thuật | Câu hỏi chính | Nguồn kỳ vọng | Giới hạn chính |
| --- | --- | --- | --- |
| **OpenAPI/specification review** | API công bố những paths, schemas, statuses, headers nào? | Provider và các bên review hợp đồng công khai. | Spec không tự bảo đảm server thực hiện đúng. |
| **Schema validation** | Body có đúng shape/range/required fields? | JSON Schema/OpenAPI/IDL. | Không suy ra business effect hoặc retry semantics. |
| **Consumer-driven contract** | Provider có đáp ứng chính những interactions consumer phụ thuộc? | Consumer examples + matchers + provider state. | Bỏ sót những thứ consumer chưa ghi và interactions không kiểm. |
| **Provider unit/component test** | Domain service/handler có đáp ứng invariants và rules? | Provider business logic. | Có thể không đi qua HTTP serialization/gateway. |
| **Integration test** | DB, auth, queue, gateway và service phối hợp đúng? | Hệ thống/test scenario. | Môi trường test không đại diện toàn bộ production. |
| **End-to-end test** | Một luồng nghiệp vụ xuyên nhiều thành phần có thành công? | User/business journey. | Đắt, chậm, khó cô lập nguyên nhân, dễ flaky. |
| **Load/security/fault test** | Hành vi khi có tải, lỗi, race và đối tượng không được phép? | Threat model/SLO/domain invariant. | Phải được thiết kế riêng; không tự có từ CDC. |

### 3.1. CDC không thay đặc tả API công khai

Nếu provider có mười consumers nhưng chỉ ba bên xuất bản CDC, việc xóa field **không xuất hiện trong ba contracts** vẫn có thể phá bảy bên còn lại hoặc vi phạm OpenAPI công khai. Do đó provider phải đối chiếu **contract tests, API specification, policy phiên bản và mức sử dụng thực tế**.

### 3.2. CDC không phải một kiểm thử E2E nhỏ gọn

Một consumer test thường chỉ chạy consumer với mock được cô lập; provider verification chạy provider với state được chuẩn bị và không nhất thiết gọi mọi dependency sản xuất. Điều này giảm độ khó và tăng tốc feedback, nhưng không chứng minh DNS/TLS, queue delivery, tenant production data hay giao dịch tài chính thực tế.

### 3.3. CDC và compatibility diff không bắt cùng lỗi

Diff OpenAPI có thể phát hiện “đổi required field thành optional” hoặc “bỏ status `409`”, nhưng không phát hiện provider đổi giá trị `status:"confirmed"` thành `"accepted"` chỉ trong một trạng thái nghiệp vụ nếu enum vẫn cho phép cả hai. Một CDC scenario nhắm đúng tình huống đó sẽ bắt được. Ngược lại, CDC không có interaction về một endpoint public khác thì diff spec có thể phát hiện thay đổi mà CDC không thấy.

## 4. Chọn đúng ranh giới và quyền sở hữu hợp đồng

CDC hữu ích khi có **ranh giới giao tiếp ổn định** giữa các teams hoặc services được triển khai độc lập:

- Frontend ↔ Backend-for-frontend/Orders API.
- Order Service ↔ Payment Provider.
- Warehouse Worker ↔ Catalog API.
- Event consumer ↔ Event producer.
- Đối tác B2B ↔ Public API được version hóa.

Không nhất thiết tạo CDC cho mọi lời gọi function nội bộ trong một monolith, vì chi phí lưu contract và versioning có thể lớn hơn lợi ích. Với cùng codebase được build/deploy như một đơn vị, unit/integration tests có thể phù hợp hơn; với nhiều consumers phiên bản khác nhau cùng tồn tại lâu ngày, CDC đem lại giá trị rõ.

### 4.1. Ai sở hữu điều gì?

| Công việc | Consumer | Provider | Nền tảng tích hợp |
| --- | --- | --- | --- |
| Xác định dữ liệu cần dùng | Chủ trì. | Phản biện tính hợp lý. | Hỗ trợ chuẩn công khai. |
| Viết consumer interaction tests | Chủ trì. | Có thể review và tư vấn. | Cung cấp tooling. |
| Xây provider states | Mô tả yêu cầu data state. | Chủ trì thiết lập state an toàn. | Cung cấp test fixtures. |
| Verify trên provider | Quan tâm kết quả. | Chịu trách nhiệm chạy và sửa. | Quản lý CI/broker. |
| Phát hiện breaking change | Báo yêu cầu không đáp ứng. | Quyết định migration/versioning. | Đánh giá rủi ro rollout. |
| Bảo mật và dữ liệu riêng tư | Không gửi secrets trong contract. | Đảm bảo authorization. | Bảo vệ repository, logs. |
| Release/deploy | Chịu trách nhiệm phiên bản consumer. | Chịu trách nhiệm phiên bản provider. | Thiết lập compatibility gate phù hợp. |

**Một contract file không cho consumer quyền ra lệnh provider phải implement mọi hành vi.** Contract được thống nhất bằng review, product constraints, versioning và quyền sở hữu rõ, nhất là khi consumer muốn những dữ liệu mà provider không được phép tiết lộ.

## 5. Đi từ user journey đến expectation có thể kiểm

Giả sử Warehouse Client có workflow:

```text
1. Nhận order ID từ hàng đợi.
2. GET /v1/orders/{orderId}.
3. Nếu status=confirmed thì chuẩn bị giao hàng.
4. Nếu 404 thì ghi nhận không tìm thấy/không được tiết lộ.
5. Nếu 429 hoặc 503 thì backoff rồi thử lại có giới hạn.
6. Nếu status=cancelled thì không xuất hàng.
```

Những kỳ vọng đáng ghi vào consumer contract:

| Điều consumer cần | Interaction | Điều xác minh |
| --- | --- | --- |
| Đơn confirmed đã tồn tại | `GET /orders/ORD-42`, provider state confirmed | `200`, body có `id`, `status:"confirmed"` và các fields kho dùng. |
| Đơn đã hủy | `GET /orders/ORD-42`, provider state cancelled | `200`, `status:"cancelled"`. |
| Không có order trong phạm vi cho phép | Provider state absent | `404`/Problem Details theo contract. |
| Vượt rate limit | Provider state quota exceeded nếu có thể tái lập | `429` và `Retry-After` nếu consumer phụ thuộc. |
| Provider tạm không sẵn | Có thể tạo bằng state/fault harness thích hợp | `503`/error body policy; client backoff. |

Những thứ **chưa cần** ghi nếu consumer không dùng:

- Mọi field của order và nested customer profile.
- `createdAt` chính xác tới mili-giây nếu kho không dựa vào nó.
- `X-Request-ID` phải đúng một chuỗi cố định.
- Thứ tự các JSON object keys.
- Một ID ngẫu nhiên cụ thể như `ORD-42` trong mọi response production.

### 5.1. Khi nào phải chặt hơn?

Nếu warehouse tạo picking list chỉ khi `status:"confirmed"`, giá trị đó là **semantics thật**, không nên matcher “bất kỳ string”. Nếu consumer tính tiền từ `totalMinor`, phải kiểm kiểu dữ liệu, đơn vị, currency và giới hạn; không chỉ thấy property tồn tại. Nếu `nextCursor` là một opaque string, có thể không cần match exact token nhưng phải kiểm trạng thái có/không có cursor theo case.

### 5.2. Một interaction không nhất thiết chỉ có happy path

Consumer cần biết cách phân nhánh `200`, `404`, `409`, `429`, `503` và network timeout. **Không phải tất cả đều nên đặt vào cùng một provider state**: mỗi case cần preconditions tái lập được hoặc test harness chuyên biệt, tránh một test dựa vào dữ liệu ngẫu nhiên từ test trước.

## 6. Consumer test: sử dụng code thật để gọi mock có expectation

Ví dụ dưới đây là **TypeScript pseudocode kiểu Pact**, cố ý tách phần framework adapter để người đọc tập trung vào cơ chế. API tên `contractMock`, `recordContract` và `OrdersClient` **không phải exported APIs của một thư viện cụ thể**:

```typescript
test("warehouse can load a confirmed order", async () => {
  const contractMock = createContractMock();

  contractMock.expectInteraction({
    description: "get a confirmed order",
    providerState: "order ORD-42 is confirmed for tenant A",
    request: {
      method: "GET",
      path: "/v1/orders/ORD-42",
      headers: {
        Accept: "application/json"
      }
    },
    response: {
      status: 200,
      headers: {
        "Content-Type": "application/json"
      },
      body: {
        id: like("ORD-42"),
        status: equal("confirmed"),
        items: eachLike({
          sku: like("SKU-12"),
          quantity: integer(2)
        }, { min: 1 })
      }
    }
  });

  await contractMock.withServer(async (baseUrl) => {
    const client = new OrdersClient({
      baseUrl,
      tokenProvider: () => "test-token"
    });
    const order = await client.getOrder("ORD-42");
    expect(order.status).toBe("confirmed");
    expect(order.items[0].sku).toBeTruthy();
  });

  await contractMock.verifyAllExpectedCalls();
  await recordContract(contractMock, "warehouse-client", "order-service");
});
```

### 6.1. Bốn công đoạn của consumer test

1. **Arrange:** khai báo provider state, request matcher và response expectation.
2. **Act:** chạy **code consumer thật** qua HTTP client/SDK vào mock endpoint.
3. **Assert:** kiểm consumer quyết định đúng (nhận confirmed, không lỗi parse) và interaction được mock ghi nhận.
4. **Publish:** xuất contract versioned để provider verify.

Nếu test chỉ tự tạo một JSON object rồi so `expect(body).toEqual(body)`, nó không kiểm URI/query/header serialization của SDK. Dùng đường gọi thực của consumer giúp phát hiện những sai khác này sớm.

### 6.2. Mock là một đối tượng kiểm thử, không phải một kết luận về provider

Test trên chạy xanh khi mock đáp ứng kỳ vọng. Chỉ khi **provider verification** chạy cùng interaction trên Order Service thực sự mới biết handler/provider serialization có phù hợp không. Chạy test consumer với mock ba mươi lần không thay được bước đó.

### 6.3. Chia responsibility khi test thất bại

- Consumer test fail vì SDK gọi sai URL → sửa consumer/SDK.
- Consumer test fail vì expectation trái nhu cầu đã thống nhất → review lại contract.
- Provider verification fail vì server trả thiếu field → provider sửa implementation hoặc lập kế hoạch migration.
- Provider verification fail vì state không được setup → sửa test setup, **không coi đó là bằng chứng server sai** nếu interaction chưa được chạy.

## 7. Provider verification: thực thi kỳ vọng trên API thật

Một provider verifier đọc các interactions từ contract đã phát hành và gửi requests tới Order Service trong môi trường test:

```mermaid
sequenceDiagram
    participant V as Provider verifier
    participant S as State setup handler
    participant P as Order Service
    participant D as Test database
    V->>S: Setup "order ORD-42 confirmed for tenant A"
    S->>D: Seed deterministic data
    S-->>V: Setup complete
    V->>P: GET /v1/orders/ORD-42 + test auth
    P->>D: Read order with tenant scope
    D-->>P: Confirmed order
    P-->>V: HTTP 200 + JSON body
    V->>V: Match expected status/body/headers
    V->>S: Cleanup or reset isolated fixture
```

Verification không nhất thiết phải chạy toàn bộ microservices thật. Provider có thể chạy trong môi trường test với controlled database và stubs cho downstream không thuộc ranh giới đang kiểm; **nhưng handler HTTP, serialization, security policy cần kiểm phải là code thật**.

### 7.1. Provider verification cần kiểm gì?

- Request method, path, query, relevant headers và body theo interaction.
- Status và các response headers mà consumer phụ thuộc.
- Required properties, types, enum/business value và matching rules.
- Tính đúng provider state khi chọn scenario.
- Ít nhất những security decisions và transformations thuộc provider boundary đang được test.
- Phân biệt lỗi do **setup/test harness** với lỗi implementation.

Không giả định một provider verification chạy xanh sẽ xác nhận **database uniqueness, transaction isolation hoặc SLA**; những bài test đó cần được bổ sung ở lớp khác.

### 7.2. Mock và provider verification có thể dùng cùng contract

Đó là ý nghĩa quan trọng của CDC: consumer không viết một mock response rồi provider tự đoán kỳ vọng. Contract có thể được xuất bản dưới định dạng framework như Pact; provider tải đúng artifact/version đó và kiểm trên code của mình.

## 8. Provider states: điều kiện đầu vào phải xác định và cô lập

Một interaction “GET order thành công” không chỉ cần request URL. Nó cần **dữ liệu thế giới trước request**:

```text
Provider state:
  "order ORD-42 is confirmed for tenant A"

Setup:
  - Tenant A tồn tại.
  - Token test có quyền đọc orders của tenant A.
  - ORD-42 tồn tại, thuộc tenant A, status confirmed.
  - Có ít nhất một order line hợp lệ.

When:
  GET /v1/orders/ORD-42

Then:
  HTTP 200
  status = confirmed
  items có sku/quantity hợp lệ
```

### 8.1. State setup nên làm gì?

Provider team thường sở hữu một state handler setup fixture bằng repository/test factory hoặc API nội bộ có phân quyền:

```typescript
const providerStates = {
  "order ORD-42 is confirmed for tenant A": async () => {
    await resetIsolatedTestScope("contract-test-run-17");
    await fixtures.createTenant("tenant-A");
    await fixtures.createOrder({
      id: "ORD-42",
      tenantId: "tenant-A",
      status: "confirmed",
      items: [{ sku: "SKU-12", quantity: 2 }]
    });
  },
  "order ORD-42 does not exist for tenant A": async () => {
    await resetIsolatedTestScope("contract-test-run-17");
    await fixtures.createTenant("tenant-A");
  }
};
```

Đây là **pseudocode**, không phải state callback API của Pact cụ thể. Tên fixtures có thể phải nhận parameters hoặc tạo IDs động để chạy song song. Test data ở đây hoàn toàn giả.

### 8.2. Tính lặp lại và độc lập

Một test không được phụ thuộc vào việc test khác đã tạo `ORD-42` hoặc vào dữ liệu production thật. Cần cô lập transaction/tenant, teardown/reset, stable test clock, seed IDs và xử lý parallel tests. Nếu các verification jobs ghi đè dữ liệu chung, report có thể thất thường (*flaky*) và che đi lỗi thật.

### 8.3. Tên provider state là ngữ nghĩa, không phải SQL script do consumer điều khiển

Consumer nói **“order confirmed trong tenant A”**, không yêu cầu provider thực hiện một câu SQL cụ thể. Provider có quyền thay schema/storage và dùng handler mới miễn điều kiện nghiệp vụ tương đương được thiết lập. Đừng để consumer gửi raw SQL, DB credentials hoặc arbitrary test code qua contract.

### 8.4. State handler không nên bypass chính thứ được kiểm

Seed dữ liệu trực tiếp có thể hợp lý để kiểm GET response, nhưng nếu mục tiêu test là “POST tạo order thực sự commit” thì không được dùng state handler tạo sẵn chính side effect đó rồi khẳng định POST thành công chỉ vì GET thấy record. Phân biệt **precondition để verification chạy** với **postcondition phải được provider tạo**.

## 9. Matching rules: chính xác khi cần, linh hoạt khi hợp lý

Kỳ vọng quá chặt gây false failures; kỳ vọng quá lỏng bỏ sót breaking changes.

| Dữ liệu | Matcher thường hợp lý | Không nên |
| --- | --- | --- |
| HTTP status | Match **chính xác** `200`, `201`, `409`... theo scenario. | Chỉ kiểm “2xx bất kỳ” nếu consumer cần body. |
| HTTP method/path | Match đúng operation/route. | Chấp nhận mọi path chứa `orders`. |
| ID do server cấp | Kiểm nonempty string/format đã cam kết. | Cứng hóa một ID ngẫu nhiên production. |
| `status` dùng để quyết định nghiệp vụ | Match exact giá trị đã cam kết trong state. | “Một chuỗi bất kỳ” khi client cần `confirmed`. |
| `quantity` | Integer, giới hạn dương nếu consumer dùng. | Number bất kỳ kể cả số âm nếu contract cấm. |
| `createdAt` | Date-time format nếu consumer parse. | Một timestamp cố định trong mọi run. |
| `items[]` | Array và mỗi item có required shape; số lượng tối thiểu nếu cần. | Bắt đúng ba items khi consumer chỉ cần ít nhất một. |
| `Content-Type` | Media type phù hợp, có thể có parameters. | So exact string bỏ qua charset policy. |
| `Retry-After` | Hợp đồng có thể yêu cầu header đúng syntax/parse được. | Bắt delay luôn bằng 10 nếu không cam kết. |
| Unknown response fields | Thường cho phép fields bổ sung theo contract. | Yêu cầu body chỉ có đúng N keys nếu API cho additive evolution. |

### 9.1. Like-type khác exact value

Giả sử consumer dùng:

```json
{"status":"confirmed","totalMinor":125000,"currency":"VND"}
```

Matcher kiểu `string` cho `status` có thể chấp nhận `"cancelled"`; test vẫn xanh dù consumer xử lý sai. Nên match exact `"confirmed"` trong provider state tương ứng. Ngược lại, matcher exact `totalMinor=125000` đôi khi quá chặt nếu con số không phải một cam kết business của scenario; nếu consumer tính thuế/đối soát số tiền, lại phải có **fixtures đủ xác định** để kiểm chính xác.

### 9.2. Array và thứ tự

Với một collection mà API cam kết sort `createdAt DESC, id DESC`, phải có test kiểm order, không chỉ type các phần tử. Với `items` là tập không có thứ tự cam kết, một test `items[0].id==="ORD-1"` có thể brittle. Quyết định phụ thuộc **contract ordering**, không đơn thuần framework có hỗ trợ matcher nào.

### 9.3. Headers có semantics riêng

`Content-Type: application/json; charset=utf-8` có thể tương thích với consumer nhận JSON; kiểm media type nên hiểu parameters. `ETag`/`Location`/`Retry-After`/`Link` lại có ngữ nghĩa workflow cần kiểm được, không chỉ nhìn thấy field có string.

## 10. Ghi những gì consumer cần, nhưng không làm yếu hợp đồng công khai

CDC thường theo nguyên tắc **consumer yêu cầu tối thiểu để vận hành đúng**. Ví dụ consumer chỉ cần:

```json
{
  "id":"ORD-42",
  "status":"confirmed"
}
```

Provider có thể trả thêm:

```json
{
  "id":"ORD-42",
  "status":"confirmed",
  "createdAt":"2026-11-27T09:00:00Z",
  "totalMinor":125000,
  "currency":"VND"
}
```

Nếu hợp đồng/public schema cho phép additive response fields, consumer nên **bỏ qua những properties mình không dùng** thay vì fail vì response nhiều trường. Nhưng điều đó không cho provider quyền xóa `currency` nếu **một consumer khác** hoặc OpenAPI public contract vẫn cam kết nó.

### 10.1. Không dùng CDC để hợp thức hóa thiếu sót do không viết test

Giả sử provider muốn bỏ `GET /orders/{id}` nhưng không consumer nào trong Pact Broker đang có interaction vì một đối tác chưa kết nối Broker. “Broker xanh” không có nghĩa removal an toàn. Phải dùng inventory, logs có kiểm soát, công bố version/deprecation và contract conformance riêng.

### 10.2. Đừng viết contract “mọi field đều optional”

Nếu tất cả fields optional, provider trả `{}` vẫn có thể thỏa matcher rất yếu. CDC phải định nghĩa **minimum viable expectations** của mỗi workflow, đặc biệt IDs, money/currency, status, pagination continuation và critical error codes.

## 11. Hợp đồng request: consumer phải thực sự gửi đúng gì?

CDC không chỉ kiểm **response**. Consumer có thể cần đảm bảo chính code SDK/HTTP client của mình tạo request đúng:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: checkout-operation-771

{
  "externalOrderId": "000771",
  "items": [{"sku": "SKU-12", "quantity": 2}],
  "currency": "VND"
}
```

Những điều cần xét:

| Thành phần | Contract consumer có thể cần | Lỗi thường gặp |
| --- | --- | --- |
| HTTP method | `POST` cho tạo tài nguyên. | SDK gọi `PUT`/GET sai operation. |
| Path và path parameter | `/v1/orders/{id}`, ID percent-encoded đúng. | Ký tự `/` hoặc `?` làm đổi URI. |
| Query | `limit` và `cursor` đúng kiểu và đúng encoding. | Dùng tên `pageToken` sai; bỏ filter lúc lấy trang sau. |
| `Accept` | Response JSON/schema version được hỗ trợ. | Server trả media type khác mà SDK parse sai. |
| `Content-Type` | Body JSON được diễn giải đúng. | `application/x-www-form-urlencoded` ngoài ý muốn. |
| `Authorization` | Có credential ở transport khi cần. | Quên header hoặc forward sang host khác. |
| `Idempotency-Key` | Stable key trong phạm vi một logical operation. | Mỗi retry tự tạo key mới. |
| JSON body | `externalOrderId` string giữ leading zeros; `quantity` integer. | Serializer đổi ID thành số hoặc bỏ field khác null. |

### 11.1. Contract có nên chứa credential thật?

Không. Test chỉ cần token giả cho consumer mock (nếu mock không kiểm JWT) và một cơ chế inject test credentials khi provider verify. Không ghi access token, API key hay secret thật trong contract artifact hoặc CI logs.

### 11.2. Request matcher phải cho phép variability hợp lệ

Idempotency key trong mỗi business operation có thể khác nhau. Contract nên kiểm **key có mặt/đủ dạng**, trừ scenario cụ thể kiểm replay cùng key. Nếu contract bắt literal `Idempotency-Key: checkout-operation-771` cho mọi business request, nó có thể buộc các lần tạo đơn hợp lệ dùng chung key. Hãy phân biệt **giá trị ví dụ để verifier phát request** với **matching rule phản ánh cam kết**.

### 11.3. URL-encoding là một lỗi tích hợp thực

Nếu user-provided reference có giá trị `A/B 001`, path segment phải được encode đúng theo URI semantics. Một client gọi `/orders/A/B 001` có thể route nhầm; contract test có fixture chứa reserved characters để phát hiện serializer/transport behavior. Không dùng việc “types đều là string” làm bằng chứng URL được xây đúng.

## 12. Hợp đồng response: status, body, headers và ý nghĩa

Đối với API create:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-42
Content-Type: application/json
ETag: "order-42-v1"

{
  "id": "ORD-42",
  "status": "created",
  "externalOrderId": "000771"
}
```

Consumer có thể cần cả body, status và `Location`. Nếu SDK bỏ response headers rồi trả mỗi `Order`, consumer muốn conditional update bằng `If-Match` sẽ không lấy được ETag.

### 12.1. Contract không chỉ cần “2xx”

| Status | Ý nghĩa trong interaction | Vì sao phải test riêng? |
| --- | --- | --- |
| `200 OK` | Đọc representation hoặc hoàn tất operation trả body. | Parser/model, field semantics. |
| `201 Created` | Resource được tạo. | Location, ID và postcondition tạo resource. |
| `202 Accepted` | Công việc được tiếp nhận để xử lý sau. | Client cần theo dõi operation, không coi là business success. |
| `204 No Content` | Thành công không có response content. | Client không được gọi `response.json()`. |
| `304 Not Modified` | Conditional GET không trả representation mới. | Cache/ETag/authorization; không hiểu là page rỗng. |
| `409 Conflict` | Xung đột với state hay business key. | Hướng recovery khác retry tạm thời. |
| `412 Precondition Failed` | `If-Match`/precondition không thỏa. | Re-fetch/review state, tránh lost update. |
| `429 Too Many Requests` | Vượt rate/quota theo scope policy. | Backoff, `Retry-After`, retry budget. |
| `503 Service Unavailable` | Dịch vụ tạm không thể xử lý. | Retry policy khác validation errors. |

Nếu consumer dùng `statusCode === 201` để biết đơn đã được tạo, một provider đổi sang `202` phải có kế hoạch tương thích và operation monitor; “cả hai đều 2xx” không phải bằng chứng CDC compatible.

### 12.2. Response schema có thể chấp nhận additive fields nhưng không đổi nghĩa

Một provider thêm `deliveryInstructions` optional có thể là additive change nếu không làm client strict parser vỡ. Nhưng đổi `totalMinor` từ “đơn vị nhỏ nhất” thành “đơn vị tiền chính” trong cùng field/kiểu number là breaking ngữ nghĩa mà schema matcher numeric không phát hiện. CDC cần case assertion hoặc provider semantic test cho dữ liệu consumer thực sự tính toán.

## 13. Error contract: consumer cần xử lý hành động, không chỉ exception

Một lỗi theo **Problem Details (RFC 9457)**:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/order-duplicate",
  "title": "External reference đã tồn tại",
  "status": 409,
  "code": "EXTERNAL_ORDER_DUPLICATE",
  "externalOrderId": "000771"
}
```

`code` và `externalOrderId` là **extension members của API**, không phải members bắt buộc của RFC 9457. Provider phải tránh đưa tenant khác, PII hoặc internal stack traces vào error body.

### 13.1. Những thứ nên kiểm

- HTTP status `409` đúng với lỗi duplicate đã công bố.
- `Content-Type` là `application/problem+json` nếu consumer parse theo media type.
- Stable `type` hoặc `code` để machine xử lý.
- `title`/`detail` có thể thay đổi/localize nếu tài liệu nói chỉ cho người đọc.
- Không rò thông tin không được phép khi resource thuộc tenant khác.
- Nếu có recovery link/reference, cần quyền và semantics rõ.

### 13.2. Không “assert exact error object” chỉ vì mock có ví dụ

Nếu test yêu cầu `title === "External reference đã tồn tại"`, đội biên tập dịch câu chữ có thể khiến contract fail vô lý. Ngược lại, nếu test chỉ kiểm HTTP `409` mà bỏ `code`, consumer sẽ không phân biệt business duplicate với request state conflict. Kỳ vọng tốt là **HTTP status + mã định danh ổn định + field cần thiết**, cho phép extensions không liên quan.

### 13.3. HTTP gateway là ranh giới khác

Provider contract thường chạy ứng dụng, nhưng production gateway có thể trả `502/503/504` với HTML hoặc body rỗng. Consumer phải xử lý network and gateway errors bằng tests riêng; không giả định mọi non-2xx là Problem JSON. Nếu gateway là bộ phận của public API contract, cần kiểm nó tại lớp integration/edge nữa.

## 14. Kiểm security boundary: CDC giúp gì và chưa đủ gì?

Một CDC interaction có thể nêu “caller không có permission đọc order” và kỳ vọng `403` hoặc `404` theo policy. Nhưng các provider state mocks có thể vô tình cấp một test user “superadmin”, khiến mọi `GET` đều xanh. Vì thế:

1. **Consumer test** có thể xác minh client gửi bearer header và xử lý deny response.
2. **Provider verification** có thể dùng test identities/scopes thật để xác minh vài tình huống access được công bố.
3. **Security tests** phải bao gồm object-level authorization, tenant isolation, revoked tokens, invalid audience, replay, injection và leak qua error messages/cache.

### 14.1. Không suy identity từ request body

```http
GET /v1/orders/ORD-42?tenantId=tenant-A HTTP/1.1
Authorization: Bearer <tenant-B-token>
```

Một provider phải quyết định tenant scope từ **định danh đã xác thực**, không từ query do caller tự khai. Contract cho phép `tenantId` request parameter không đồng nghĩa được override authorization.

### 14.2. `403` và `404` theo policy

Với object thuộc tenant khác, provider có thể chọn `404` để không tiết lộ tồn tại, hoặc `403` nếu đó là chính sách được công bố và không gây lộ không mong muốn. Test phải được đồng ý về policy thay vì áp một status bất kỳ. **Không mô phỏng trạng thái “tenant-B cannot access A” mà để test thực ra chỉ gọi public ID cùng tenant**.

### 14.3. Contract chứa mẫu dữ liệu cũng cần bảo mật

Contract repository/Broker có thể lưu request bodies và expected responses, nên không đưa JWT thật, secret, email khách hàng, địa chỉ, phone hay payment details. Tạo synthetic fixtures, redaction và phân quyền artifact. Nếu provider states nhận parameters, không cho attacker chèn SQL/script hoặc sửa dữ liệu production qua test endpoints.

## 15. Idempotency: expectation khác bảo đảm exactly-once

Consumer tạo order qua HTTP `POST`; nếu response bị mất sau khi provider commit, việc retry có thể tạo tác động trùng. Một contract có thể mô tả:

```text
Given:
  no order with externalOrderId "000771" in tenant A

When:
  POST /orders with Idempotency-Key=K, body X

Then:
  initial request creates one order

When retry:
  POST same K and same canonical logical request X

Then:
  provider returns result/reference to same logical operation
  without creating a second order
```

### 15.1. Vì sao static interaction không đủ?

Một static mock có thể luôn trả `ORD-42` cho mọi `POST` mà không lưu state. Test consumer chỉ thấy cùng ID, **không chứng minh provider deduplicate**. Ngay cả provider verification của một request tạo đơn cũng chưa kiểm:

- Hai requests cùng key đến **đồng thời**.
- Cùng key với **payload khác**.
- Key khác nhau nhưng trùng **business reference**.
- Server crash sau DB commit trước response.
- TTL hết hạn và replay policy.
- Event/outbox được phát lặp trong retry.

Các thuộc tính này cần provider integration/concurrency/fault-injection tests kết hợp với CDC về error/result contract.

### 15.2. Không ép mọi provider trả cùng status khi replay

Một provider có thể chọn replay `201` nguyên response hoặc trả `200` với existing resource theo contract. Consumer cần biết behavior **đã được cam kết**, không tự coi việc có nhiều status 2xx là lỗi nếu đặc tả cho phép. Tuy nhiên, một mock quá rộng “200 hoặc 201 bất kỳ” sẽ không giúp phát hiện thay đổi semantics khi client chỉ xử lý 201.

### 15.3. Idempotency không thay business uniqueness

Hai keys khác nhau cùng `externalOrderId` vẫn cần invariant unique trong tenant nếu business contract yêu cầu. CDC có thể kiểm client xử lý `409 EXTERNAL_ORDER_DUPLICATE`, nhưng provider cần DB unique constraint/transaction bảo vệ dưới concurrency.

## 16. Pagination: test đúng continuation semantics

Một Warehouse Client duyệt orders theo cursor:

```http
GET /v1/orders?limit=2&sort=createdAt:desc,id:desc HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-43","createdAt":"2026-11-27T09:01:00Z"},
    {"id":"ORD-42","createdAt":"2026-11-27T09:00:00Z"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-C1"
  }
}
```

Sau đó:

```http
GET /v1/orders?limit=2&sort=createdAt:desc,id:desc&cursor=opaque-C1 HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "items":[{"id":"ORD-41","createdAt":"2026-11-27T08:59:00Z"}],
  "pageInfo":{"hasNextPage":false,"nextCursor":null}
}
```

### 16.1. Consumer-driven expectations cần có

- Client gửi lại đúng cursor do provider trả, không tự tạo offset.
- Giữ filter/sort/tenant scope giữa pages.
- Không dừng chỉ vì `items.length < limit` nếu `hasNextPage=true`.
- Dừng khi `hasNextPage=false` hoặc continuation terminal theo contract.
- Có max pages/deadline và phát hiện lặp cursor để tránh vòng lặp.
- Xử lý `INVALID_CURSOR`/`CURSOR_EXPIRED` theo error contract.
- Không làm lộ token/cursor nhạy cảm trong logs.

### 16.2. Provider verification cần gì?

Provider states có ít nhất ba orders đúng sort, cùng timestamps nếu test tie-breaker; kiểm response đầu/cursor cuối và state khi cursor mismatch. Một matcher quá lỏng cho `items[]` có thể chấp nhận “page 2 là page 1 lặp lại”. Đối với **same dataset**, cần kiểm tập IDs/order ở integration test liên trang.

### 16.3. Snapshot và dữ liệu sống không thuộc về schema

Keyset cursor không tự hứa quét đúng một lần khi sort key `updatedAt` có thể thay đổi. CDC có thể ghi kỳ vọng cụ thể về snapshot/watermark nếu provider cam kết; nếu không, consumer phải thiết kế dedup/checkpoint/reconciliation. Không giả định mọi khách hàng đều cần **snapshot isolation**, nhưng không được hứa nó chỉ vì contract test trang 1 xanh.

## 17. Async operation: hợp đồng trạng thái được consumer sử dụng

Một consumer tạo export:

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: export-20261127
Content-Type: application/json

{"type":"orders","format":"csv"}
```

Provider có thể trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-11
Content-Type: application/json

{"id":"OP-11","status":"queued"}
```

Consumer phải theo dõi status cho đến `succeeded`, `failed` hoặc `cancelled` theo contract; `202` chỉ có nghĩa request được chấp nhận để xử lý sau, không phải file đã tạo.

### 17.1. Các interactions hữu ích

| Provider state | Request | Expected behavior |
| --- | --- | --- |
| Job vừa accepted | `GET /operations/OP-11` | `200` + `queued`. |
| Worker xử lý | `GET` operation | `200` + `running`, optional progress. |
| Hoàn thành và result tồn tại | `GET` operation | `200` + `succeeded` + result link/ref. |
| Thất bại terminal | `GET` operation | `200` + `failed` + mã lỗi an toàn. |
| Hủy có hiệu lực | `GET` operation | `200` + `cancelled`. |
| Nhận yêu cầu hủy chưa xong | `POST` cancellation | `202` + `cancellation_requested` nếu contract dùng. |

### 17.2. Không mock thứ tự sự kiện thành SLA

Mock có thể cho lần GET thứ ba luôn `succeeded`. Test này giúp UI thử flow, **không chứng minh** operation production luôn xong sau ba lần poll. Cần timeout/retry/backoff/monitoring riêng; các trạng thái có thể kéo dài hoặc chuyển sang lỗi/hủy.

### 17.3. Cancellation race không thể chứng minh bằng các GET tuần tự

Nếu worker hoàn tất cùng lúc consumer hủy, state machine phải bảo vệ đúng terminal transition. CDC test `POST cancellation → 202` kiểm giao diện; provider concurrency tests phải xác nhận không thể vừa `succeeded` vừa `cancelled` cho cùng logical operation theo model.

## 18. Message consumer-driven contracts: event khác request-response

Với asynchronous integration, một service **phát message** mà service khác **nhận và xử lý**:

```json
{
  "eventId": "evt-102",
  "eventType": "order.confirmed",
  "occurredAt": "2026-11-27T09:00:00Z",
  "order": {
    "id": "ORD-42",
    "status": "confirmed"
  }
}
```

Warehouse Worker là **message consumer**; Order Service là **message provider/producer**. Consumer có thể viết contract cho event shape, headers/content type hoặc metadata, rồi provider xác minh nó thực sự có thể **sinh ra message hợp đồng** trong một provider state.

### 18.1. Một message contract kiểm những gì?

- Event type và payload fields được consumer dùng.
- Dữ liệu có kiểu/đơn vị phù hợp; `eventId` nonempty, `occurredAt` đúng format.
- Enum `status` có giá trị được chấp nhận ở scenario.
- Message metadata/headers nếu consumer phụ thuộc, ví dụ event version.
- Có thể sinh event từ provider state tương ứng.

### 18.2. Message contract không tự kiểm delivery

Ngay cả khi provider sinh được message đúng schema, điều đó **không chứng minh**:

- Broker giao đúng một lần.
- Events luôn tới consumer theo cùng thứ tự đã phát.
- Webhook callback có chữ ký HMAC hợp lệ ở production.
- Consumer xử lý duplicate mà không phát business effects trùng.
- Outbox được commit cùng DB transaction.
- Dead-letter/retry và retention không làm mất event.

Cần event integration, replay/dedup, signature/security và fault-injection tests riêng.

### 18.3. Webhook roles phải đặt đúng

Với `POST /partner-webhook`, **Order Service** là bên chủ động gửi HTTP callback, nhưng nếu xét theo **message contract**, Order Service là *producer/provider* của event, đối tác là *consumer*. Đối tác có thể host một HTTP endpoint để nhận; đừng nhầm việc “receiver là HTTP server” với vai trò “API provider” trong toàn bộ kiến trúc CDC.

## 19. Contract cho thay đổi: additive fields, enums và error codes

Một provider thay đổi JSON:

```json
{
  "id": "ORD-42",
  "status": "confirmed",
  "warehouseZone": "HCM-A"
}
```

Nếu `warehouseZone` là optional/additive và consumer bỏ qua unknown fields, thay đổi **thường tương thích** với CDC tối thiểu. Tuy nhiên, nếu client deserializer strict reject unknown fields hoặc field gây leak dữ liệu, cần xét lại.

### 19.1. Một số thay đổi thường nguy hiểm

| Thay đổi | Ảnh hưởng consumer | CDC có thể bắt? |
| --- | --- | --- |
| Xóa `status` required | Client không quyết định được trạng thái. | Có, nếu expectation yêu cầu field. |
| Đổi `status` từ `confirmed` sang `accepted` trong scenario | Client không xử lý trạng thái mới. | Có, nếu matcher exact/behavior assert. |
| Đổi `totalMinor` từ integer sang string | Parser/tính toán có thể lỗi. | Có, khi matcher type chặt. |
| Đổi đơn vị totalMinor thành currency major units nhưng vẫn integer | Sai số tiền âm thầm. | Chỉ nếu test semantic value/rule. |
| Thêm response field optional | Thường vô hại. | Matcher strict quá mức có thể fail giả. |
| Xóa `409 EXTERNAL_ORDER_DUPLICATE` | Client không còn nhánh conflict như cũ. | Có nếu interaction lỗi được ghi. |
| Đổi default sort/page scheme | Có thể bỏ/lặp records. | Chỉ nếu test sort và multi-page behavior. |
| Tăng latency p99 từ 300ms lên 20s | Client timeout/budget bị phá. | Không từ CDC thông thường; cần performance/SLO tests. |
| Thay quota policy | Client gặp `429` thường hơn. | Có thể kiểm response shape, không đo tác động tải. |

### 19.2. “Consumer không yêu cầu” khác “provider được tự do xóa”

Một consumer-driven contract có thể không nhắc `currency` vì kho không dùng, nhưng Payment Consumer và public OpenAPI lại yêu cầu `currency`. Provider phải xem **tất cả contracts có liên quan và các cam kết công khai**, không chỉ pact của client lớn nhất.

### 19.3. Unknown enum không luôn an toàn

Thêm `"refunded"` vào enum `status` có thể phá generated SDK dùng exhaustive switch. Có thể chọn pattern “unknown state” hoặc version/feature negotiation, nhưng điều đó phải được consumer thiết kế và test thật. Không mặc định thêm enum member là backward-compatible giống thêm optional object property.

## 20. CDC không cấm provider cải tiến implementation

Một lợi ích của CDC là provider có thể thay DB schema, cache, language hoặc queue implementation mà vẫn giữ **observable contract**.

```text
Trước:
  Order API → monolithic SQL database
Sau:
  Order API → order service + cache + event stream

Consumer expectation:
  GET order confirmed → 200 + id/status/items theo contract
```

Nếu consumer test không khóa chặt SQL query, nội bộ class name hay sort không được hứa, provider có quyền refactor. Nhưng đổi kiến trúc cũng có thể tạo **eventual consistency, stale reads hoặc retry behavior mới**; nếu consumer phụ thuộc “POST thành công thì GET đọc thấy ngay”, đó là observable guarantee cần kiểm hoặc thỏa thuận thay đổi.

### 20.1. Điều consumer không nên điều khiển

- Provider dùng bảng DB tên gì, index nào.
- Worker dùng RabbitMQ, Kafka hay in-process queue.
- Serialization framework hoặc ORM bên trong.
- Tên internal exceptions/stack traces.
- Retry attempts giữa các dependencies khi kết quả observable giữ đúng.

### 20.2. Điều provider vẫn phải giữ

- HTTP status, headers, media type và fields đã cam kết.
- Business postconditions và error semantics thực sự được công bố.
- Authorization, dữ liệu theo tenant và privacy invariants.
- Idempotency, consistency, ordering và retention nếu là một phần hợp đồng.
- Performance/SLO, rate limits và compatibility policy đã thống nhất.

## 21. Nhiều consumers, nhiều versions: tương thích là một ma trận

Giả sử có:

- Warehouse Client versions `1.8` và `2.0`.
- Payment Adapter versions `3.4` và `3.5`.
- Order Service provider versions `5.2` và `5.3`.

Không thể chỉ nói “provider version 5.3 đã pass contract test” mà thiếu **consumer version nào**, **contract content nào** và **môi trường nào** được xét.

| Consumer version | Contract revision | Provider 5.2 | Provider 5.3 |
| --- | --- | --- | --- |
| Warehouse 1.8 | `CW-18` | PASS | PASS |
| Warehouse 2.0 | `CW-20` | FAIL | PASS |
| Payment 3.4 | `CP-34` | PASS | FAIL |
| Payment 3.5 | `CP-35` | PASS | PASS |

Trong ma trận minh họa này, provider 5.3 **chưa an toàn để deploy vào môi trường vẫn dùng Payment 3.4**, dù đã pass mọi contract mới nhất. Tương tự, Warehouse 2.0 có thể không deploy được nếu môi trường chỉ có provider 5.2.

### 21.1. “Latest” của consumer không phải tập consumer đang chạy

Một ứng dụng mobile có thể tồn tại hàng tháng trên thiết bị người dùng, nhiều backend workers có thể chậm nâng cấp, và một đối tác B2B có lịch release riêng. Cổng tương thích cần xét **những versions đã hoặc sắp thực sự giao tiếp trong môi trường đích**, không chỉ branch main mới nhất.

### 21.2. Consumer version khác contract revision

Consumer có thể thay UI nhưng không đổi interactions, hoặc thay một URL/header khiến contract revision khác ngay trong cùng major version. Nên gắn mỗi contract với:

- Consumer name/identity.
- Consumer source revision/build version.
- Provider name.
- Pact/contract content hash/version.
- Branch/environment/deployment context khi có.
- Creation/publish timestamp và verification provenance.

### 21.3. Một verification result chỉ có giá trị cho đúng tổ hợp

PASS của provider `5.2` trên contract `CW-18` **không chứng minh** provider `5.3` pass `CW-18`. Một refactor provider có thể làm rơi field. Khi phát hành code mới, phải verify relevant contracts cho provider build mới hoặc dùng cơ chế chứng minh tương thích được định nghĩa rõ.

## 22. Contract repository/Broker và cổng trước triển khai

Một broker kiểu Pact lưu các phiên bản contracts cùng kết quả xác minh của provider. Luồng tổng quát:

```mermaid
flowchart LR
    C["Consumer CI build"] --> P["Publish pact + version"]
    P --> B["Contract Broker"]
    V["Provider CI verification"] --> B
    B --> M["Matrix verified combinations"]
    M --> G{"Deployment target compatible?"}
    G -->|Yes| D["Deploy + record deployment"]
    G -->|No or Unknown| H["Block/review/run verification"]
```

Một câu hỏi quan trọng trước deploy là:

> *“Version sắp triển khai có được xác minh tương thích với các versions đối tác sẽ cùng chạy ở môi trường đích hay chưa?”*

Các hệ có tooling như Pact Broker có thể cung cấp khả năng truy vấn **có thể triển khai** (*can-i-deploy*) dựa trên ma trận verification và version/deployment records. Cú pháp CLI/API và khả năng chọn branch/environment thay đổi theo phiên bản tooling, nên ở đây mô tả **nguyên tắc**, không khẳng định một câu lệnh cụ thể luôn chạy được.

### 22.1. Trạng thái nên phân biệt rõ

| Tình huống | Quyết định phù hợp |
| --- | --- |
| Provider build mới PASS mọi relevant consumer versions | Có bằng chứng tương thích theo tập contract hiện biết. |
| Một consumer contract FAIL | Chặn deploy hoặc có exception/migration được phê duyệt. |
| Không có verification result cho tổ hợp | **UNKNOWN**, không tự coi là PASS. |
| Consumer chưa publish contract | Cần bổ sung/đánh giá bằng OpenAPI/spec tests và thông tin thực tế. |
| Provider state setup lỗi | Kết quả verification chưa xác nhận, phải sửa harness rồi chạy lại. |
| Có bug security nghiêm trọng trong bản cũ | Cân nhắc hotfix và migration đặc biệt; không giữ lỗ hổng chỉ để ma trận xanh. |

### 22.2. Ghi nhận versions thực sự deploy

Nếu broker biết Consumer 3.5 đã được build nhưng production vẫn chạy 3.4, một compatibility gate dựa vào “latest published” có thể ra quyết định sai. Cần báo cáo deployments/releases đúng môi trường và cập nhật khi rollback, canary hoặc nhiều versions tồn tại song song.

### 22.3. Gate là chứng cứ, không phải miễn trách nhiệm

Ma trận chỉ có interactions đã publish/verify. Nó không tự đánh giá business invariants không có test, lộ dữ liệu, performance regressions hoặc các clients không kết nối broker. Gate nên nằm cạnh OpenAPI diff, unit/integration/security tests, monitoring và release review.

## 23. Branches, ephemeral environments và vòng đời contract

Một lỗi vận hành thường gặp: developer ở branch thử nghiệm publish pact mới, provider main chưa triển khai feature nên tất cả deployments production bị chặn, dù contract thử nghiệm **chưa đại diện consumer đang chạy**.

Cần phân biệt:

1. **Branch contract**: kỳ vọng của code chưa được phát hành.
2. **Released consumer version**: artifact đã sẵn sàng dùng.
3. **Deployed consumer version**: phiên bản thực sự chạy trong môi trường đích.
4. **Provider candidate**: build đang được verify.
5. **Provider deployed version**: build đang phục vụ traffic.

### 23.1. Một pipeline phối hợp

```text
Consumer PR:
  consumer tests against mock
  → publish candidate contract tagged/linked to branch + commit
  → optionally trigger provider verification on test build

Provider PR:
  verify relevant active/current consumer contracts
  → publish results for provider candidate source version

Deploy consumer:
  check candidate compatibility with provider version(s)
  in target environment → deploy → record deployment

Deploy provider:
  check compatibility with consumer versions in target environment
  → deploy → record deployment
```

Không nên chỉ chạy producer/provider verification một lần mỗi tuần rồi coi mọi consumer commits giữa tuần đều tương thích. Đồng thời, không cần yêu cầu full system E2E ở mọi contract PR nếu đã có provider verification chạy nhanh và mục tiêu được phân tách.

### 23.2. Xử lý khi branch đổi tên hoặc hợp nhất

Đặt chính sách về branch selection, pending/WIP pacts, retention và promotion. Một pending contract có thể báo hiệu provider chưa hỗ trợ feature mới mà **chưa nhất thiết chặn mọi build trên main**, tùy policy CI và khả năng tool. Nhưng đến lúc triển khai consumer thực sự phụ thuộc feature đó, phải có provider support đã verified. Không dùng “pending” làm cách bỏ qua một breaking change trong production.

### 23.3. Version metadata phải được kiểm soát

Nếu CI gắn mọi build là `version=latest`, broker không phân biệt tổ hợp đã pass. Hãy dùng immutable commit hash/artifact version, giữ metadata nguồn code và môi trường. Các contract artifacts có thể được làm sạch theo retention nhưng không xóa mất bằng chứng đang cần cho một version vẫn đang chạy.

## 24. Provider states dưới CI: tránh flaky verification

Nhiều lỗi CDC tưởng là incompatibility nhưng thực chất đến từ **test isolation**:

```text
Verifier A: seed ORD-42 status=confirmed
Verifier B: seed ORD-42 status=cancelled
Verifier A: GET ORD-42 → cancelled
→ FAIL ngẫu nhiên
```

Khi chạy parallel, state setup cần:

- Namespace/test tenant riêng hoặc unique IDs.
- Transaction rollback/reset khả thi; không để fixtures từ run trước.
- Đồng hồ giả hoặc tolerance hợp lý cho timestamps.
- Không dựa vào thứ tự thực thi test.
- Kiểm credentials/scope của từng interaction.
- Giới hạn thời gian và chờ eventual consistency có budget nếu hợp đồng cho phép.
- Không có shared mutable external sandbox data nếu không kiểm soát.
- Định danh failure setup/state khác failure HTTP contract.

### 24.1. Tại sao phải tránh `sleep(5000)` vô điều kiện?

Một job async có thể hoàn tất trong 2s ở máy dev nhưng 8s trong CI. `sleep(5000)` khiến test vừa chậm vừa flaky. Nếu hợp đồng hứa eventual consistency trong một deadline, hãy poll có **deadline hữu hạn**, interval/backoff và điều kiện kết thúc rõ, không coi một delay cố định là bảo đảm.

### 24.2. Dữ liệu seed khác dữ liệu thật

Provider test có thể seed trực tiếp vào DB để tạo precondition, nhưng không nên cố tình bypass **HTTP serialization hoặc authorization middleware** khi đó là boundary đang verify. Nếu test chỉ gọi controller function trong memory và tự tạo response object, nó không kiểm actual path/header encoding.

### 24.3. Những business values cần ổn định

Nếu có mô hình giá/tax, dùng fixtures đơn giá, currency, rounding policy và expected total có thể tái lập. Với các giá trị dựa vào “giờ hiện tại”, truyền test clock/time provider. Không dùng ID/sequence ngẫu nhiên làm exact response matcher trừ khi contract yêu cầu.

## 25. CDC và chất lượng test: chống brittle lẫn under-specification

Hai cực đoan:

**Quá chặt:**

```text
Body phải có đúng 12 keys, đúng thứ tự
Request ID luôn "req-1"
createdAt luôn "2026-11-27T09:00:00Z"
Error detail phải khớp từng ký tự
```

**Quá lỏng:**

```text
HTTP response thuộc nhóm 2xx
Body là object
status là string bất kỳ
items là array bất kỳ
```

### 25.1. Một rubric đánh giá kỳ vọng

| Tiêu chí | Câu hỏi thực tế |
| --- | --- |
| **Relevance** | Field/status này consumer có thật sự dùng để ra quyết định? |
| **Precision** | Matcher có bắt giá trị sai có ảnh hưởng đến workflow không? |
| **Flexibility** | Có cho phép provider thay đổi implementation/fields không liên quan? |
| **Determinism** | State, clock và data fixtures có lặp lại được? |
| **Recoverability** | Errors/retry/timeout có được xử lý phù hợp? |
| **Security** | Không có secrets, PII, data ngoài tenant; auth scope đúng? |
| **Traceability** | Có biết interaction thuộc workflow/consumer version nào? |
| **Maintainability** | Có owner và policy update/deprecate cho contract không? |
| **Coverage** | Có đủ positive/negative/business states không? |
| **Deployability** | Provider verification results có tương ứng môi trường sẽ cùng chạy? |

### 25.2. Nhìn theo “điều gì sẽ hỏng?”

Với mỗi expectation, hỏi: **nếu provider thay một giá trị khác mà test vẫn PASS, consumer có gặp hậu quả không?** Nếu có, matcher đang quá yếu. Nếu provider thay một field không được consumer dùng mà test FAIL, matcher có thể quá chặt.

### 25.3. Không khuyến khích mirror implementation chi tiết

Consumer test gọi `getOrder()` như client thật, không truy cập trực tiếp repository/ORM của provider. Provider test có thể setup state bằng fixture nội bộ nhưng assertion hợp đồng phải quan sát ở boundary. Điều này giữ khả năng refactor backend.

## 26. Độ phủ CDC: đo theo hành vi thay vì chỉ số interactions

Một project có 2.000 interactions trùng nhau không nhất thiết an toàn hơn project có 100 scenarios chọn đúng rủi ro.

Nên lập **coverage matrix**:

| Dimension | Ví dụ cần có |
| --- | --- |
| Operations | GET item, POST create, PATCH conditional, GET list, cancel/async. |
| HTTP statuses | 200, 201, 202, 204, 404, 409, 412, 422, 429 theo nhu cầu consumer. |
| Domain states | created, confirmed, cancelled, shipped, failed. |
| Data shape | Required/optional/null/unknown fields, arrays rỗng/đầy, Unicode. |
| Authorization | Authorized/denied/other tenant, tùy test layer. |
| Pagination | First/middle/final, invalid cursor, sort ties. |
| Retry/timeout | Lost response, 429/503/backoff, idempotent replay ở integration layer. |
| Events | Message variants, metadata, signature/dedup trong test bổ sung. |
| Versions | Active consumer releases cùng provider candidate. |

### 26.1. Các chỉ số có ích

- Tỷ lệ **relevant contract versions** đã được verify với provider candidate.
- Số interaction failures theo consumer và nguyên nhân.
- Số field/status breaking changes bị phát hiện trước release.
- Thời gian provider verification CI và tỷ lệ flaky do state setup.
- Số deployments bị chặn do thiếu verification vs fail thật.
- Consumers/SDK versions chưa có contract hoặc còn trên phiên bản cũ.
- Contract drift incidents trong production và thời gian phục hồi.

Đừng báo “100% test pass” mà không nói **test nào, revision nào, env nào và những trường hợp chưa bao phủ**.

## 27. Kết hợp CDC với OpenAPI để không bỏ hợp đồng công khai

Một mô hình hai chiều:

```mermaid
flowchart TD
    S["OpenAPI public contract"] --> L["Lint + schema compatibility diff"]
    S --> D["Docs/SDK generation"]
    C["Consumer scenarios"] --> P["Publish consumer contracts"]
    P --> V["Provider verification"]
    L --> G["Release gate"]
    V --> G
    T["Security + concurrency + performance tests"] --> G
    G --> R["Release + monitoring"]
```

OpenAPI có phạm vi **public obligations rộng**, CDC làm nổi bật **những thứ consumers hiện hữu đang phụ thuộc**. Khi hai nguồn xung đột, cần review, không tự coi Pact luôn thắng OpenAPI hoặc ngược lại.

### 27.1. Một ví dụ thay đổi enum

Provider định thêm `"refunded"` vào Order status:

- **Spec diff:** nhận diện enum mở rộng, đánh giá khả năng tương thích.
- **Consumer contracts:** Warehouse Client có switch exhaustive chỉ xử lý created/confirmed/cancelled, có thể cần trạng thái unknown/fallback.
- **Provider verification:** xác nhận vẫn phục vụ trạng thái cũ đúng trong các provider states.
- **Consumer tests mới:** thử unknown enum/recovery nếu contract cho phép.
- **Release policy:** cân nhắc feature flag/rollout theo consumer versions.

Một CDC interaction chỉ dùng `status:"confirmed"` sẽ không tự kiểm rằng consumer biết xử lý `"refunded"`; cần thêm scenario/fallback test hoặc version negotiation.

### 27.2. Thêm optional field không phải miễn review

Ngay cả khi CDC matcher bỏ qua unknown field, một field mới có thể tăng payload, lộ dữ liệu, đổi caching behavior hoặc gây vấn đề cho client strict JSON deserializer. Hãy đánh giá ở spec/schema/security/SDK compatibility layer.

## 28. Khi contract test FAIL: phân loại và sửa đúng tầng

| Failure | Nguyên nhân khả dĩ | Phản ứng |
| --- | --- | --- |
| Provider thiếu field consumer yêu cầu | Breaking implementation hoặc kỳ vọng chưa thống nhất. | So với public spec/consumer need; sửa provider hoặc migration. |
| Consumer gọi sai path | SDK/client version sai, URL encoding lỗi. | Sửa consumer, kiểm request serialization. |
| State handler không seed đúng | Fixture/setup failure. | Sửa test harness, chạy lại; không tuyên provider sai. |
| Assertion bắt exact timestamp ngẫu nhiên | Contract brittle. | Đổi matcher phù hợp nếu timestamp exact không phải nghĩa vụ. |
| Status `409` đổi thành `422` | Có thể breaking error/recovery semantics. | Review/reversion/version, không ép test chấp nhận mọi 4xx. |
| Provider trả `200` thay vì `201` | Tạo resource semantics hoặc replay policy khác. | Xác định contract đúng và kiểm hậu điều kiện. |
| Gateway trả HTML `503` | Contract không xét edge failures. | Thêm fault/integration tests cho consumer, kiểm gateway policy. |
| Cursor test trả cùng trang lặp | Mock bug hoặc provider pagination bug. | Kiểm server thật và continuation semantics. |
| Test tenant A đọc được B | Vi phạm authorization nghiêm trọng. | Chặn release/sửa bảo mật; không nới matcher. |
| Contract broker thiếu result | Unknown compatibility, CI wiring/metadata lỗi. | Verify đúng versions, không chuyển unknown thành PASS. |

### 28.1. Không “sửa cho xanh” bằng cách bỏ assertion quan trọng

Nếu provider không còn trả `currency` mà Payment Consumer cần để tính money, xóa field khỏi CDC chỉ để CI pass có thể biến lỗi rõ ràng thành sai số tiền âm thầm. Cần xem đó là breaking change và có kế hoạch xử lý đầy đủ.

### 28.2. Một failure tốt phải có thông tin phục hồi

Thông báo test nên nêu:

```text
Consumer: warehouse-client build 47c2
Provider candidate: order-service build b73f
Interaction: GET confirmed order
Provider state: confirmed order for tenant A
Mismatch: $.status expected "confirmed", actual "accepted"
Classification: semantic contract mismatch
Recommended next step: review state transition / consumer version
```

Không đưa bearer token, thông tin khách hàng thật hoặc private DB row vào failure logs. Định danh IDs trong ví dụ nên là synthetic.

## 29. Khi nào CDC không phải lựa chọn tốt nhất?

Không nên áp CDC tràn lan nếu:

- Provider và consumer thuộc cùng một application deploy nguyên khối, unit/component tests đã bao phủ và CDC tăng chi phí hơn giá trị.
- Consumer chỉ gọi một external API ít kiểm soát và provider không thể nhận/chạy consumer contracts; khi đó dùng API conformance/sandbox tests, backward-compat SDK adapter và monitoring phù hợp.
- Bên sử dụng không xác định hoặc quá nhiều unknown public clients; OpenAPI và semantic version policy, usage telemetry và public integration tests quan trọng hơn một tập CDC không đầy đủ.
- Nhiệm vụ chính là bảo đảm **transaction invariants, load, resilience hoặc security**; CDC có thể kiểm boundary một phần, nhưng không thay các loại test chuyên biệt.
- Hợp đồng đang thay đổi hàng giờ do prototype không có consumers độc lập; cần cân nhắc giai đoạn ổn định trước khi vận hành broker/version gates.

CDC rất hữu ích khi teams triển khai độc lập, cần biết thay đổi nào làm một **consumer cụ thể** thất bại, nhưng hiệu quả cao nhất khi kết hợp với **hợp đồng công khai ổn định và test business correctness**.

### 29.1. CDC không bắt buộc dùng một thương hiệu framework

Một tổ chức có thể dùng Pact, custom JSON interactions, contract fixtures, protobuf schema compatibility checks kết hợp provider verification, hoặc các công cụ khác. **Tên framework không tạo ra giá trị nếu không có bước consumer assertions → contract version → provider verification → rollout decision**.

### 29.2. Provider không thể xác minh các clients không xuất hiện

Nếu có đối tác bên ngoài không kết nối contract broker, provider vẫn phải giữ public API compatibility, thông báo deprecation, cung cấp sandbox/staging và migration guide, theo dõi sử dụng endpoint/version khi phù hợp với privacy. CDC nên được xem là **một phần của bằng chứng** chứ không phải danh sách đầy đủ mọi phụ thuộc trong hệ sinh thái.

## 30. Ví dụ contract artifact: mô tả kỳ vọng có thể kiểm chứng

Để nhìn rõ bản chất, sau đây là **JSON mô hình hóa một contract tương tác**, **không phải Pact JSON specification hợp lệ để đưa thẳng vào Pact Broker**. Mục tiêu là đọc được từng thành phần và liên hệ với test:

```json
{
  "consumer": "warehouse-client",
  "consumerVersion": "2.4.1",
  "provider": "order-service",
  "interaction": {
    "description": "warehouse reads confirmed order",
    "providerState": {
      "name": "confirmed order exists for authorized tenant",
      "parameters": {
        "orderId": "ORD-42",
        "tenantFixture": "tenant-A"
      }
    },
    "request": {
      "method": "GET",
      "path": "/v1/orders/ORD-42",
      "headers": {
        "Accept": "application/json"
      }
    },
    "expectedResponse": {
      "status": 200,
      "headers": {
        "Content-Type": "application/json"
      },
      "bodyExample": {
        "id": "ORD-42",
        "status": "confirmed",
        "items": [
          {"sku": "SKU-12", "quantity": 2}
        ]
      },
      "matchingRules": {
        "$.id": "string, nonempty",
        "$.status": "exact 'confirmed'",
        "$.items": "array, min length 1",
        "$.items[*].sku": "string, nonempty",
        "$.items[*].quantity": "integer, >= 1",
        "additionalResponseProperties": "allowed"
      }
    }
  }
}
```

### 30.1. Contract có thể kiểm những gì?

Từ artifact trên, một verifier có thể:

1. Chuẩn bị trạng thái “đơn confirmed thuộc tenant A”.
2. Gửi `GET /v1/orders/ORD-42` với auth/test headers phù hợp.
3. Kiểm `200` và `Content-Type`.
4. Đọc JSON, khớp các fields consumer phụ thuộc.
5. Báo kết quả gắn với consumer version và provider candidate.

### 30.2. Artifact không quy định cách thực thi storage

Consumer không được đặt yêu cầu “provider phải có bảng `orders` với cột `created_at`”. Nó cần observed behavior, không cần biết DB. Provider tự chọn fixtures, transactions hoặc test service để bảo đảm state.

### 30.3. Matching rule cần được định nghĩa bằng thư viện thật

Chuỗi `"integer, >= 1"` trong minh họa **không phải matcher có sẵn** của Pact hay OpenAPI. Khi chọn framework, phải chuyển nó thành các matchers/validators framework thực sự hỗ trợ. Một số library chỉ có integer matcher, còn range logic cần provider-side assertions hoặc custom verification.

### 30.4. Tác động của content type

Nếu provider đổi `Content-Type` sang XML, matcher body JSON không còn ý nghĩa ngay cả khi tag XML chứa cùng dữ liệu. Media types là một phần wire contract, không nên bị bỏ qua bởi test parser tự động.

## 31. Ví dụ mã giả: consumer test, provider verification và CI gate

Ví dụ TypeScript dưới đây dùng **test DSL tưởng tượng** để thể hiện quy trình độc lập với framework. Những hàm `expectInteraction`, `verifyProvider` và `publishVerification` là **pseudocode**, không phải APIs của Pact được bảo đảm chạy nguyên trạng.

### 31.1. Consumer interaction test

```typescript
test("Warehouse uses confirmed status", async () => {
  await contractHarness.expectInteraction({
    provider: "order-service",
    description: "confirmed order",
    state: {
      name: "confirmed order exists for authorized tenant",
      params: { orderId: "ORD-42" }
    },
    request: {
      method: "GET",
      path: "/v1/orders/ORD-42",
      headers: {
        Accept: "application/json"
      }
    },
    response: {
      status: 200,
      body: {
        id: matchNonEmptyString("ORD-42"),
        status: matchExact("confirmed"),
        items: matchArrayWithMinimum(
          { sku: matchString("SKU-12"), quantity: matchPositiveInt(2) },
          1
        )
      }
    }
  });

  await contractHarness.withMock(async (baseUrl) => {
    const client = makeWarehouseOrdersClient(baseUrl, "test-token");
    const order = await client.getOrder("ORD-42");
    expect(order.status).toBe("confirmed");
    expect(order.items[0].sku).toBeTruthy();
  });

  await contractHarness.assertExpectedCallsReceived();
});
```

Đây là **một consumer test**: nó xác nhận logic consumer với mock, đồng thời tạo dữ liệu contract cho provider. Không kiểm DB thật.

### 31.2. Provider verification runner

```typescript
test("Order service verifies warehouse contract", async () => {
  const providerBuild = process.env.PROVIDER_BUILD_ID;
  const contractRevision = await contractStore.fetchRelevantPact({
    consumer: "warehouse-client",
    provider: "order-service",
    environment: "staging"
  });

  const result = await contractVerifier.verifyProvider({
    target: "http://127.0.0.1:8000",
    contract: contractRevision,
    providerStateSetup: async (state) => {
      await fixtures.resetNamespace();
      if (state.name ===
          "confirmed order exists for authorized tenant") {
        await fixtures.createAuthorizedConfirmedOrder({
          id: state.params.orderId
        });
        return;
      }
      throw new Error("Unknown provider state: " + state.name);
    },
    authProvider: () => fixtures.getTenantATestBearerToken()
  });

  await contractStore.publishVerification({
    contractRevision,
    providerBuild,
    result
  });
  expect(result.success).toBe(true);
});
```

Trong implementation thật:

- Có thể phải chạy server test deployment trước verifier và quản lý port/lifecycle.
- Một số verifiers dùng state setup URL/callback khác, token injection khác.
- Nên chạy provider state setup **trước mỗi interaction** và cleanup/reset đủ riêng.
- Test credentials phải được quản lý an toàn, không commit vào contract file.
- `result.success` chỉ phản ánh interaction verification, không phải toàn bộ product correctness.

### 31.3. Release gate quyết định theo môi trường đích

```text
if no verification for selected (providerCandidate, activeConsumerVersions):
    BLOCK: UNKNOWN_COMPATIBILITY
else if any relevant contract verification fails:
    BLOCK: INCOMPATIBLE_CONTRACT
else if public API compatibility/security/integration gates fail:
    BLOCK: OTHER_RELEASE_RISK
else:
    ALLOW according to release policy
    record actual deployments after successful rollout
```

**Không tự coi việc xuất bản contract là xác minh provider.** Cần verification result gắn đúng provider source revision. Một canary/cấp phát nhiều provider versions cũng phải xét consumers sẽ truy cập instance nào.

## 32. Case study: Order API đổi trạng thái, kiểm thử CDC bắt lỗi trước release

### 32.1. Bối cảnh

Một hệ thương mại điện tử có ba consumers:

| Consumer | Dùng dữ liệu gì? | Business action |
| --- | --- | --- |
| **Warehouse** | `Order.id`, `Order.status`, `items[].sku`. | Chỉ pick hàng khi order confirmed. |
| **Payment** | `Order.id`, `status`, `totalMinor`, `currency`. | Tạo payment authorization nếu order hợp lệ. |
| **Admin UI** | `status`, `createdAt`, `nextCursor`. | Hiển thị bảng và thao tác hủy. |

Provider muốn tách `confirmed` thành hai trạng thái mới:

```text
Old:
  created → confirmed → shipped

New:
  created → accepted → allocated → shipped
```

Đây có thể là thiết kế nghiệp vụ tốt hơn vì tách “đã nhận” khỏi “đã cấp hàng”, nhưng nếu provider thay `confirmed` thành `accepted` trong `GET /orders/{id}` mà không thông báo, Warehouse Client cũ có thể **không pick đơn**.

### 32.2. Chỉ diff OpenAPI có thể bỏ sót

Giả sử enum `status` trong spec cũ đã bao gồm `accepted` để thử nghiệm, nhưng provider chưa từng trả nó trong scenario “order đã được xác nhận” trước đây. OpenAPI diff không thấy enum mới. Một số schema tests chỉ kiểm status thuộc enum nên đều PASS.

Warehouse contract có interaction:

```text
Given "order ORD-42 confirmed for tenant A"
When  GET /v1/orders/ORD-42
Then  HTTP 200
      $.status == "confirmed"
      $.items[*].sku is a valid nonempty string
```

Provider candidate trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "accepted",
  "items": [{"sku":"SKU-12","quantity":2}]
}
```

CDC verification FAIL rõ:

```text
Interaction: warehouse reads confirmed order
Provider state: confirmed order for tenant A
Mismatch: $.status
Expected exact "confirmed"
Actual "accepted"
Provider candidate: order-service@new-build
Affected consumer: warehouse-client@deployed-version
```

### 32.3. Chọn giải pháp, không xóa test để xanh

Provider và consumers có vài lựa chọn:

1. **Giữ external contract v1**, map internal `accepted/allocated` thành `confirmed` khi business postcondition cũ thật sự đạt. Phải cẩn thận không báo confirmed trước khi cấp hàng nếu kho dựa vào cam kết đó.
2. **Triển khai consumer mới trước**, cho nó hiểu `accepted/allocated` và có policy an toàn, rồi chuyển provider khi ma trận tương thích cho phép.
3. **Tạo version/representation mới** nếu semantics và business postcondition đã thay mạnh; hỗ trợ v1 trong migration window.
4. **Feature flag theo consumer capability** nếu cần, có observability và plan gỡ bỏ, không tạo behavior âm thầm khác nhau không thể debug.

**Không nên** đổi consumer contract thành `status is any string` chỉ để pass. Như vậy mất chính điều bảo vệ việc không pick hàng sai.

### 32.4. Thêm một lỗi không CDC bắt nếu chưa ghi

Một đêm sau, provider đổi default order list sorting từ `createdAt DESC` sang `updatedAt DESC`. Admin UI bắt đầu lặp/bỏ records khi phân trang. Nếu CDC chỉ có một interaction `GET /orders?page=1` với matcher “items array” mà không kiểm thứ tự, nó **không phát hiện** breaking behavior. Cần bổ sung interaction có nhiều records cùng timestamp/tie-breaker và integration tests duyệt nhiều trang khi dữ liệu thay đổi.

### 32.5. Kết quả kiểm chứng nên báo thế nào?

Không nói “CDC bảo đảm toàn bộ API không breaking”. Hãy báo:

```text
Provider candidate: order-service@sha-NEW
Verified:
  Warehouse deployed contract: FAIL (semantic status)
  Payment deployed contract: PASS
  Admin deployed contract: PASS for current interaction set
OpenAPI compatibility diff: PASS for schema checks performed
Security/concurrency/pagination tests: separately pending or passed
Decision: BLOCK provider deployment pending Warehouse migration
```

Một báo cáo như vậy **có thể hành động**, chỉ rõ consumer nào và điều kiện nào chưa đáp ứng, không tạo ảo tưởng rằng “tất cả xanh” khi còn blocker.

### 32.6. Bài học thiết kế

CDC giúp nhìn thấy **semantic breaking change trong một workflow có consumer cụ thể**, nhưng chỉ bắt điều đã được consumer ghi. Provider cần tiếp tục giữ public contract, kiểm domain invariants, auth/tenant, pagination và backward compatibility với clients không đăng ký. Một ranh giới rõ giữa “contract expectation” và “business correctness” giúp biết lỗi phải sửa ở đâu.

## 33. Ma trận kiểm thử từ consumer expectations đến provider runtime

| Scenario | Consumer test/mock | Provider contract verification | Test bổ sung cần có |
| --- | --- | --- | --- |
| GET confirmed order | Client nhận `id`/`status`/`items`. | Provider state confirmed → `200` và fields đúng. | State transition/business correctness. |
| GET cancelled order | Consumer ngừng pick. | Provider trả `status:"cancelled"`. | Cancellation race và side effects. |
| 404 not found | Client xử lý absence an toàn. | Provider state absent → `404` theo policy. | Privacy giữa các tenants. |
| Unauthorized token | Consumer xử lý `401`. | Có thể verify với test identity. | Token signature/audience/expiry/rotation. |
| Cross-tenant ID | Client không lộ state. | Provider state B truy cập A → deny. | Object-level authorization, brute-force resistance. |
| POST create | Client gửi body/headers đúng, parse `201`. | Provider tạo/đọc resource đúng trong test. | Transaction, uniqueness, durability. |
| Duplicate business key | Client hiểu `409 + code`. | Provider state key đã tồn tại → conflict. | Concurrent insert và DB unique constraint. |
| Same idempotency key | Client reuse key sau timeout. | Có thể verify sequential replay theo setup. | Race, crash-after-commit, TTL và outbox. |
| Same key, changed payload | Client xử lý key conflict. | Provider từ chối theo fingerprint policy. | Storage atomicity và key scope. |
| 422 validation error | Client sửa input. | Provider trả expected code/schema. | Domain validators và edge cases. |
| 412 conditional update | Client re-fetch ETag. | Provider dùng stale `If-Match` → `412`. | Concurrent lost-update tests. |
| 429 rate limit | Client backoff, parse `Retry-After`. | Có thể setup quota-exceeded state. | Real quota/window/load behavior. |
| 503 overload | Client dừng retry theo budget. | Provider/gateway tạo error behavior thích hợp. | Saturation/chaos tests. |
| Network timeout | Client không coi là definitive fail. | Không dễ kiểm qua HTTP response interaction. | Fault proxy, commit ambiguity. |
| Page 1 và next cursor | Client đọc pageInfo, gọi trang kế. | Provider state có đủ dữ liệu trả continuation. | Multi-page completeness và snapshot semantics. |
| Invalid cursor | Client phục hồi an toàn. | Provider trả stable cursor error. | Token tamper, tenant binding/expiry. |
| Default ordering | Client phụ thuộc sort. | Provider state có tied keys, response đúng order. | DB query/index changes, mutable data. |
| Empty collection | Client dừng đúng. | `200 items=[]` nếu contract hứa. | Cursor/total coherence. |
| 202 async task | Client theo dõi operation. | Provider trả operation monitor shape. | Queue durability/worker failure/cancel race. |
| Operation failed | Client xử lý business failure trong GET 200. | State failed → body error code đúng. | Retry attempts và finality. |
| Event message schema | Consumer deserialize event. | Provider có thể sinh message đúng contract. | Broker delivery, dedup, ordering. |
| Duplicate webhook | Consumer deduplicate event ID. | Có thể test message/event structure. | Delivery retry, ACK loss, outbox/inbox. |
| Signed webhook | Receiver validate signature. | Producer sinh metadata/body như contract. | Real HMAC, timestamp replay, key rotation. |
| Additional response field | Client bỏ qua nếu hợp đồng cho phép. | Provider output đáp ứng matchers required. | SDK strict parser và privacy review. |
| Unknown enum value | Client có fallback an toàn. | Provider có thể tạo state mới nếu feature. | Release/feature flags và compatibility. |
| Unknown error code | Client giữ diagnostics và không retry mù. | Provider có response type/code theo spec. | Gateway/SDK fallback. |
| Big integer/string ID | Client giữ leading zeros/precision. | Provider returns expected wire types. | Cross-language numeric serialization. |
| Cache/ETag | Client xử lý `304` và validator. | Provider responses có headers đúng. | Cache partition, `Vary`/tenant security. |
| File/stream response | Client không buffer vô hạn. | Provider content type và body semantics. | Backpressure, truncation, checksum/range. |
| SDK regeneration | Client build với models mới. | Provider verify current contract versions. | Package/API surface/dependency compatibility. |

### 33.1. Mức ưu tiên theo rủi ro

Nếu nguồn lực hạn chế, bắt đầu từ những interactions có **business impact lớn và tần suất cao**: tạo payment/order, business conflicts, authorization, cùng key retry, status transitions và pagination phục vụ đồng bộ. Sau đó bổ sung độ phủ cho corner cases, error gateway và performance theo threat/SLO. Không bỏ qua negative cases chỉ vì happy path chiếm phần lớn requests.

### 33.2. “Provider verification PASS” phải gắn với fixture context

Một report hợp lệ nên ghi provider build, contract content revision, state handlers đã chạy và những assertions pass/fail. Nếu bỏ qua một provider state do không setup được mà report vẫn tổng thể PASS, kết quả thiếu căn cứ.

## 34. Bài tập vận dụng

**Bài 1 — Định nghĩa.** Trong luồng Warehouse Client gọi Order Service, bên nào là consumer và provider? Vai trò có cố định khi Order Service gọi Payment API không?

**Bài 2 — CDC và OpenAPI.** Vì sao một provider verification PASS với Warehouse Client không đủ để khẳng định có thể xóa mọi field không xuất hiện trong warehouse contract?

**Bài 3 — Mock.** Consumer test chạy xanh với mock `GET /orders/ORD-42`. Nó đã chứng minh provider production trả đúng `status:"confirmed"` chưa?

**Bài 4 — Provider state.** Một interaction GET confirmed order cần những preconditions nào? Vì sao không nên phụ thuộc order do test khác tạo?

**Bài 5 — Matcher.** Nếu Warehouse Client chỉ pick khi `status="confirmed"`, matcher “`status is string`” đủ chưa? Tại sao?

**Bài 6 — ID.** Provider tự cấp order ID khác nhau giữa test runs. Có nhất thiết bắt `id==="ORD-42"` trong response production không? Trường hợp nào exact match cần thiết?

**Bài 7 — Error code.** Client xử lý `409 + code EXTERNAL_ORDER_DUPLICATE`. Test chỉ assert `status is 4xx` có thể bỏ sót lỗi gì?

**Bài 8 — 204.** Consumer gọi `response.json()` với mọi response 2xx. Provider thay `200 {}` bằng `204`. Tác động nào?

**Bài 9 — Authorization.** Mock kiểm header `Authorization` tồn tại. Đủ để nói Order Service ngăn tenant B đọc đơn tenant A chưa?

**Bài 10 — Idempotency.** Mock luôn trả cùng `ORD-42` cho hai POST. Điều đó chứng minh không có duplicate DB inserts khi mất response không?

**Bài 11 — Đồng thời.** Hai POST khác idempotency keys nhưng cùng business reference đến gần như cùng lúc. Contract test đơn lẻ có đủ chặn duplicate không? Cần gì bổ sung?

**Bài 12 — Cursor.** Mock trả `hasNextPage:true` cùng `nextCursor` lặp vô hạn. Consumer phải có biện pháp gì?

**Bài 13 — Snapshot.** Provider dùng keyset cursor và sort ổn định. Có thể hứa mỗi record được xử lý đúng một lần khi `updatedAt` bị cập nhật liên tục không?

**Bài 14 — 202.** API tạo export trả `202` và operation ID. Consumer có thể coi file đã tạo xong không? CDC nên kiểm thêm các states nào?

**Bài 15 — Event.** Provider sinh đúng event `order.confirmed`, nhưng broker giao event hai lần. Message contract PASS có chứng minh consumer không gửi hai shipments không?

**Bài 16 — Webhook roles.** Order Service gửi HTTP POST đến webhook endpoint của Warehouse. Ai là message producer/provider trong CDC message contract? Ai là consumer?

**Bài 17 — Additive fields.** Provider thêm field `warehouseZone` vào JSON. Vì sao nên tránh assertion “response có đúng N properties”, và khi nào field mới vẫn rủi ro?

**Bài 18 — Enum.** Provider thêm `status:"refunded"`. Consumer dùng exhaustive switch cho ba statuses cũ. Thêm enum có chắc backward-compatible không?

**Bài 19 — Contract versions.** Provider 5.3 PASS Warehouse 2.0 nhưng FAIL Payment 3.4, mà production vẫn dùng Payment 3.4. Có nên deploy ngay 5.3 không?

**Bài 20 — UNKNOWN.** Contract Broker không có verification result cho consumer đang chạy. Nên coi đó là PASS, FAIL hay UNKNOWN? Hành động tiếp theo?

**Bài 21 — Pending branch.** Consumer branch chưa triển khai công bố contract mới, provider main chưa hỗ trợ. Có bắt buộc chặn mọi release production ngay không? Phải đảm bảo điều gì trước khi consumer mới deploy?

**Bài 22 — Flaky provider states.** Hai verification jobs cùng sửa `ORD-42` trong shared DB. Vì sao test fail ngẫu nhiên và cách xử lý?

**Bài 23 — False positive.** Contract chỉ match `totalMinor` là integer, provider đổi ngữ nghĩa từ minor units sang major units. CDC có thể chạy xanh không? Cần test gì?

**Bài 24 — False negative.** Consumer test exact match toàn bộ JSON, provider thêm optional field hợp lệ. Test fail có nhất thiết là breaking change không?

**Bài 25 — SLO.** Provider PASS mọi CDC nhưng p99 latency tăng từ 200ms lên 15s. Có thể kết luận chất lượng thiết kế vẫn đạt không? Cần kiểm gì?

**Bài 26 — An toàn dữ liệu.** Một contract fixture chứa access token production và email thật. Có nên publish lên Broker nội bộ không? Làm gì?

**Bài 27 — CDC không đủ cho public API.** Provider có nhiều anonymous/unknown consumers không publish contracts. Có thể bỏ v1 endpoint vì Broker không thấy ai dùng không?

**Bài 28 — Điều tra lỗi.** Provider verification fail vì state handler chưa tạo tenant A, response trả `404` thay `200`. Kết luận gì và sửa ở đâu?

<details>
<summary>Gợi ý đáp án</summary>

1. Warehouse Client là consumer, Order Service provider. Khi Order Service gọi Payment API, Order Service trở thành consumer của Payment Provider tại ranh giới đó.
2. CDC chỉ phản ánh những interactions đã ghi; còn các consumers khác, public OpenAPI, versioning và de facto dependencies.
3. Chưa. Test mới xác nhận code consumer tương tác được với mock; cần provider verification trên implementation thật.
4. Order tồn tại, thuộc tenant đúng, status confirmed, test principal có quyền và items hợp lệ. Dùng isolated deterministic state để tránh phụ thuộc thứ tự/race tests.
5. Chưa. Bất kỳ string như cancelled/accepted vẫn match nhưng consumer có thể quyết định sai. Cần exact giá trị confirmed ở scenario.
6. Thường không cần exact random ID; kiểm kiểu/format và identity relation. Exact ID có thể cần trong deterministic fixture để chứng minh response đúng resource được yêu cầu.
7. Có thể chấp nhận 403/422 hoặc một code khác khiến consumer recovery sai. Cần exact status và stable error type/code theo contract.
8. `204` không có response content; `response.json()` có thể ném parse error. Cần version/migration và handler đúng status semantics.
9. Chưa. Test token signature, audience, scopes và object/tenant-level authorization trên provider thật; mock header-only không đủ.
10. Không. Mock có thể tĩnh/không lưu state; cần DB transaction, unique constraints, idempotency records và crash/retry tests.
11. Chưa. Idempotency theo key không chặn business-key collision; cần uniqueness theo scope trong DB và concurrent integration tests.
12. Có max pages/deadline, phát hiện lặp cursor, checkpoint và dừng/báo lỗi thay vì infinite loop.
13. Không. Mutable sort keys có thể làm record nhảy qua cursor; cần snapshot, event/change feed hoặc reconciliation theo yêu cầu.
14. Không. `202` chỉ accepted. Nên kiểm queued/running/succeeded/failed/cancelled và cancellation_requested nếu contract hỗ trợ, cùng result/error links.
15. Không. Cần consumer dedup event ID, inbox/transaction, retries/order tests và quan sát delivery. Message shape đúng không bảo đảm exactly-once.
16. Order Service là producer/provider của message; Warehouse là message consumer, dù Warehouse có HTTP callback server.
17. Strict exact-shape tạo fail giả với additive fields; field mới vẫn rủi ro nếu PII, payload cost lớn, strict SDK, cache hoặc schema policy bị vi phạm.
18. Không. Exhaustive switch/enum deserializer có thể lỗi; cần fallback, version/feature negotiation và tests trên variants mới.
19. Không theo mặc định. Cần tương thích với Payment 3.4 đang chạy, migration/adapter hoặc exception có kiểm soát trước deploy.
20. UNKNOWN. Chạy verification cho đúng version pair, kiểm metadata và target environment; không tự coi thiếu bằng chứng là PASS.
21. Không nhất thiết chặn mọi production build chỉ vì contract branch chưa chạy. Trước khi consumer mới deploy, provider version đích phải được verify/support theo policy; quản lý pending/WIP.
22. Test state collision tạo race/flaky. Dùng isolated namespaces/tenants/IDs, state reset và coordination phù hợp.
23. Có. Matcher numeric không phân biệt units; thêm semantic fixture/assertions và business contract tests cho money/currency.
24. Không nhất thiết. Nếu contract cho phép additive response fields và consumer không dùng field mới, matcher quá strict cần sửa; vẫn review security/SDK.
25. Không. CDC không đảm bảo SLO; cần load/performance/deadline tests, monitoring và đo tác động với consumers.
26. Không. Dùng fake tokens/synthetic data, revoke/rotate secret đã lộ, loại dữ liệu nhạy cảm khỏi artifacts/logs và kiểm truy cập/retention.
27. Không. Cần giữ public compatibility, API inventory/telemetry, deprecation và migration. Broker không có đầy đủ mọi consumer.
28. Trước hết là setup/fixture failure, chưa chứng minh provider code sai. Sửa state handler/test environment rồi verify lại; phân biệt lỗi setup với contract mismatch thật.

</details>

## 35. Checklist triển khai Consumer-Driven Contract Testing

1. **Ranh giới:** consumer và provider nào triển khai độc lập và cần bảo vệ compatibility?
2. **Nhu cầu thật:** interaction gắn với user/business workflow nào, không chỉ ví dụ đẹp?
3. **Contract owner:** consumer viết expectations, provider review/verify, ai quản trị broker và releases?
4. **Source of truth:** CDC liên hệ với OpenAPI/public docs và compatibility policies thế nào?
5. **Coverage:** có happy path, validation, business conflicts, auth, rate limit, async và pagination phù hợp?
6. **Request:** method/path/query/headers/body có kiểm wire serialization mà consumer thật sử dụng?
7. **Response:** status, media type, required fields và workflow headers có matcher đủ chính xác?
8. **Semantic matchers:** business states/money/currency được kiểm nghĩa, không chỉ kiểu?
9. **Flexibility:** cho phép additive fields/IDs/timestamps thay đổi khi không phải cam kết?
10. **Provider state:** setup deterministic, isolated, không phụ thuộc test order/production data?
11. **Verifier:** chạy trên provider code thật ở boundary cần kiểm; test reports gắn build/version?
12. **Negative cases:** lỗi `400/401/403/404/409/412/422/429/503` có được phân nhánh theo contract?
13. **Bảo mật:** identities/tenant scope và việc không lộ dữ liệu được kiểm thêm ngoài CDC?
14. **Idempotency:** same key replay/changed payload và business uniqueness được kiểm ở integration/concurrency?
15. **Pagination:** sort tie-breaker/cursor/filter/next/expiry/snapshot được document/test phù hợp?
16. **Async:** `202` khác terminal result; các trạng thái lỗi/hủy được xử lý?
17. **Messages:** event shape khác broker delivery; duplicate/out-of-order/dedup có test riêng?
18. **Unknowns:** client có fallback với unknown enum/error codes mà không tự retry nguy hiểm?
19. **Version metadata:** contract/source commit/consumer/provider build được lưu bất biến?
20. **Active consumers:** biết những phiên bản thực sự chạy ở môi trường đích, không chỉ latest?
21. **Compatibility gate:** FAIL và UNKNOWN được xử lý rõ, không tự greenwash?
22. **CI:** consumer mock tests, publish, provider verification, spec diff, security/integration gates?
23. **Flakiness:** provider state setup, parallel isolation, clocks và asynchronous deadlines có được kiểm soát?
24. **Data hygiene:** không chứa production tokens/PII trong artifacts, test logs và reports?
25. **Changes:** khi contract test FAIL có review semantics/migration, không xóa assertion để pass?
26. **Scale:** tests chạy đủ nhanh để feedback PR, các bài load/fault sâu có cadence hợp lý?
27. **Observability:** theo dõi mismatches, unverified versions, consumer adoption và production drift?
28. **Public clients:** không coi hợp đồng của vài registered consumers là toàn bộ API obligations?
29. **Governance:** có quy trình deprecate/sunset và loại bỏ contracts không còn được deploy?
30. **Bằng chứng:** report có nêu điều gì được chứng minh, phạm vi test và phần nào vẫn chưa kiểm?

## 36. Tài liệu tham khảo và kết luận

- [Pact Documentation — Consumer Driven Contract Testing](https://docs.pact.io/): khái niệm Pact, interactions, provider states, provider verification, Broker và nguyên tắc phối hợp versions.
- [Pact Broker](https://docs.pact.io/pact_broker): quản lý contracts, verification results, versioning và kiểm tra compatibility theo môi trường triển khai.
- [Martin Fowler — Consumer-Driven Contracts](https://martinfowler.com/articles/consumerDrivenContracts.html): tư duy thiết kế hợp đồng theo nhu cầu người sử dụng và trách nhiệm giữa các nhóm.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): machine-readable mô tả HTTP operations, parameters, schemas, responses và security schemes.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): kiểu dữ liệu, required/optional, composition và validation cần lưu ý khi sinh matchers.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, media types, conditional requests, `202` và idempotent method semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): error envelope `application/problem+json`, standard members và application extensions.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): conditional caching, `ETag`/`Vary` và privacy implications của responses.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và `429 Too Many Requests`.
- [CloudEvents Specification](https://github.com/cloudevents/spec): định dạng metadata sự kiện tùy chọn cho message/event integrations; **không phải mọi webhook đều theo CloudEvents**.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): các rủi ro object-level authorization, resource consumption và thiết kế API bảo mật.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): authorization, validation, secrets và lỗi khi tích hợp REST APIs.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): tham khảo mở rộng về giao tiếp phân tán, consistency, event delivery và race conditions.

**Điểm ghi nhớ:** **Consumer-driven contract** biến những điều consumer thực sự phụ thuộc thành các interactions có thể chạy và version hóa. **Consumer test trên mock** kiểm consumer tạo request và đọc response theo kỳ vọng; **provider verification** kiểm những kỳ vọng đó trên implementation của provider với provider states được chuẩn bị. **Broker và compatibility gate** giúp trả lời version nào có bằng chứng chạy được cùng nhau ở môi trường đích, nhưng trạng thái **UNKNOWN không phải PASS**. CDC phát hiện tốt những breaking changes ở giao diện đã được mô tả; nó **không tự chứng minh toàn bộ bảo mật, giao dịch, idempotency, event delivery, pagination consistency hay hiệu năng**. Muốn một API là hợp đồng giao tiếp đáng tin cậy, hãy phối hợp CDC với OpenAPI, kiểm thử integration/concurrency/security và quy trình phát hành dựa trên bằng chứng từ các consumers đang thật sự sử dụng dịch vụ.
