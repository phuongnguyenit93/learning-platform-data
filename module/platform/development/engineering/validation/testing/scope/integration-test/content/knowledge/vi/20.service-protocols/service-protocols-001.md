# Kiểm tra GraphQL query, mutation và error response

> **Chương:** Giao thức dịch vụ  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **GraphQL schema**, **query operation**, **mutation operation**, field resolver, variables và selection set với đường truyền HTTP.
2. Đọc và kiểm tra chính xác **GraphQL response**: trường **data**, mảng **errors**, **path**, **locations**, **extensions**, lỗi xảy ra trước thực thi và **partial data** khi một field resolver thất bại.
3. Giải thích cách **nullability** và **non-null error propagation** tác động đến hình dạng **data**, đặc biệt với danh sách và nested objects.
4. Dùng **Spring for GraphQL**, **GraphQlTester**, **HttpGraphQlTester**, JUnit và PostgreSQL Testcontainers để kiểm thử query/mutation với service, transaction và database thật.
5. Kiểm tra lỗi **coercion của variable**, validation nghiệp vụ, authn/authz, query depth/complexity, N+1/DataLoader và consistency của mutation.
6. Xây fixture độc lập, kiểm tra commit/rollback/idempotency/concurrency, phân biệt transport status với GraphQL errors, và tổ chức CI phù hợp.

## 1. GraphQL là một giao thức truy vấn theo schema, không chỉ là một URL khác của REST

Một REST API có thể có **GET /v1/stock/SKU-42** và **POST /v1/reservations**. Với GraphQL, client thường gửi tài liệu truy vấn đến một endpoint chung như **POST /graphql**, đồng thời chỉ định trường nào và dạng dữ liệu nào nó cần.

~~~graphql
query StockDetails($sku: ID!) {
  stock(sku: $sku) {
    sku
    available
    version
  }
}
~~~

Variables đi kèm:

~~~json
{
  "sku": "SKU-42"
}
~~~

GraphQL server kiểm tra query dựa trên **schema**, thực thi các **field resolver** phù hợp và tạo response có hình dạng theo **selection set** do client yêu cầu.

~~~mermaid
flowchart LR
    A[GraphQL client] --> B[POST /graphql]
    B --> C[HTTP handler / GraphQL engine]
    C --> S[Schema validation + variable coercion]
    S --> R[Resolver @QueryMapping / @MutationMapping]
    R --> SV[Application service]
    SV --> DB[(PostgreSQL)]
    SV -. Nếu có .-> K[(Kafka / external API)]
    R --> X[Execution result: data + errors]
    X --> A
~~~

GraphQL không loại bỏ service, transaction hay database. Nó thêm **một lớp hợp đồng truy vấn và thực thi** nằm trước các thành phần nghiệp vụ. Vì vậy integration test phải chứng minh cả **GraphQL contract** lẫn **kết quả thật của các hệ thống đằng sau**.

### 1.1. Những thuật ngữ không nên trộn lẫn

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Schema** | Hợp đồng kiểu dữ liệu, field, argument, nullability | **type Query**, **type Mutation**, **Stock!** |
| **Query operation** | Đọc/truy vấn dữ liệu theo selection set | **query { stock(...) { available } }** |
| **Mutation operation** | Hành động thay đổi hoặc gây side effect theo schema | **mutation { reserveStock(...) { ... } }** |
| **Field resolver / data fetcher** | Hàm lấy giá trị cho một field | **@QueryMapping**, **@SchemaMapping** |
| **Variable** | Input values tách khỏi document | **$sku: ID!**, **{"sku":"..."}** |
| **Scalar** | Kiểu lá và quy tắc serialize/coerce | **String**, **Int**, **ID**, **Boolean** |
| **Non-null** | Field không được trả null nếu không có lỗi lan truyền | **available: Int!** |
| **List** | Field trả danh sách với nullability độc lập | **[Reservation!]!** |
| **Execution error** | Lỗi khi resolver đang thực thi | DB exception được map thành GraphQLError |
| **Request error** | Query không parse/validate/coerce được | Unknown field, thiếu variable non-null |
| **GraphQL transport** | HTTP/WebSocket hoặc transport khác truyền request/response | **POST /graphql** |

**Không mặc định một mutation luôn tạo đúng một transaction** chỉ nhờ tên gọi **mutation**. GraphQL quy định quy tắc thực thi operation, còn ranh giới **@Transactional**, commit, retry và việc gọi hệ thống khác phải do ứng dụng thiết kế.

### 1.2. Vì sao một status 200 chưa đủ?

Response GraphQL có thể thành công về HTTP nhưng chứa lỗi của resolver:

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Thông tin nhà cung cấp tạm thời không khả dụng",
      "path": ["stock", "supplierNote"],
      "extensions": {
        "code": "SUPPLIER_UNAVAILABLE"
      }
    }
  ]
}
~~~

Ở đây field **stock.available** đã thành công, còn **stock.supplierNote** lỗi. Nếu test chỉ assert HTTP 200 hoặc chỉ kiểm tra **data.stock.sku**, nó có thể bỏ sót việc một field trong selection set thất bại.

**Nguyên tắc:** Với GraphQL, test **transport status**, **data shape/value**, **errors**, **extensions**, **nullability** và **side effects** theo đúng hợp đồng. Không thay thế tất cả bằng duy nhất một assertion HTTP status.

## 2. Cấu trúc HTTP request/response GraphQL

### 2.1. Một request POST GraphQL

~~~http
POST /graphql HTTP/1.1
Content-Type: application/json
Accept: application/graphql-response+json, application/json

{
  "query": "query Stock($sku: ID!) { stock(sku: $sku) { sku available } }",
  "operationName": "Stock",
  "variables": {
    "sku": "SKU-42"
  }
}
~~~

Cấu trúc body thông dụng gồm:

- **query**: GraphQL document dạng chuỗi.
- **variables**: JSON object ánh xạ tên variable sang giá trị đầu vào.
- **operationName**: tên operation cần thực thi khi document có nhiều operation; có thể được cung cấp cả khi chỉ có một operation.
- **extensions**: metadata tùy chọn theo giao thức hoặc cơ chế được hai phía thống nhất.

Trường **Accept** nên phản ánh media type server hỗ trợ; **application/graphql-response+json** là media type chuyên dụng theo GraphQL-over-HTTP, còn **application/json** thường có để tương thích. **Quy tắc HTTP status của lỗi trước thực thi có thể phụ thuộc media type được thương lượng, transport implementation và phiên bản framework.** Không hardcode rằng mọi lỗi GraphQL phải luôn HTTP 200.

### 2.2. Response không lỗi

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3
    }
  }
}
~~~

Khi không có lỗi, trường **errors** có thể vắng mặt. Không bắt buộc server phải tạo **"errors":[]**; test cần theo contract và GraphQL response semantics, không tự ép một response format không có trong đặc tả.

### 2.3. Response có lỗi một phần

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier service unavailable",
      "locations": [{"line": 1, "column": 50}],
      "path": ["stock", "supplierNote"],
      "extensions": {"code": "SUPPLIER_UNAVAILABLE"}
    }
  ]
}
~~~

Các trường quan trọng:

- **message**: nội dung lỗi dành cho client, không chứa stack trace/SQL/credential.
- **locations**: vị trí trong document khi có thể xác định; line/column thay đổi nếu document thay đổi cách xuống dòng.
- **path**: đường field dẫn đến lỗi trong execution result, bao gồm tên field hoặc alias và index của list khi phù hợp.
- **extensions**: metadata có cấu trúc, thường dùng **code**, **classification**, **correlationId** nếu đã định nghĩa.

Với public API, thường nên assert **extensions.code** là hợp đồng ổn định hơn so với so khớp toàn bộ **message** hoặc line/column không có lý do nghiệp vụ.

### 2.4. Request error khác execution error

**Request error** có thể xảy ra trước khi một resolver được thực thi:

~~~graphql
query Broken {
  doesNotExist
}
~~~

Field **doesNotExist** không tồn tại trong schema → validation thất bại; không nên có database mutation hoặc các field resolver được chạy từ operation không hợp lệ.

Một ví dụ khác:

~~~graphql
query Stock($sku: ID!) {
  stock(sku: $sku) { available }
}
~~~

nhưng client không cung cấp **sku**; đây là lỗi coercion của variable bắt buộc ở cấp request, không phải một **SKU_NOT_FOUND** từ repository.

**Execution error** xảy ra khi resolver được gọi nhưng thất bại, ví dụ truy vấn supplier service bị timeout, hoặc mutation bị từ chối do không đủ hàng.

| Lớp lỗi | Điểm phát sinh | Hình dạng data | Bằng chứng cần test |
|---|---|---|---|
| Syntax/parse | Parser GraphQL | Thường không có **data** | Không gọi service/DB; có errors |
| Schema validation | Trường/argument sai | Thường không có **data** | Không chạy operation |
| Variable coercion | Input không khớp GraphQL scalar/non-null | Thường không có **data** | Không có side effects |
| Authn/authz | HTTP filter hoặc field-level resolver | Tùy tầng xử lý | Status/GraphQL error đúng, không lộ dữ liệu |
| Business validation | Mutation resolver/service | **data** có thể null/partial | Error code, không ghi dở |
| Downstream failure | DB, Kafka, REST service | Có thể partial tùy nullability | Không giấu lỗi, không khẳng định sai về commit |
| Serialization non-null | Resolver trả null cho field **!** | Null bubbling có thể lên tới root | Path/errors và data đúng semantics |

## 3. Nullability và error bubbling: bài học bắt buộc trước khi viết assertion

### 3.1. Ý nghĩa của các kiểu GraphQL

| Kiểu schema | Có thể trả null cho field? | Có thể có null element? |
|---|---|---|
| **Stock** | Có | Không áp dụng |
| **Stock!** | Không | Không áp dụng |
| **[Stock]** | Có | Có |
| **[Stock!]** | Có | Không |
| **[Stock]!** | Không | Có |
| **[Stock!]!** | Không | Không |

Ví dụ schema:

~~~graphql
type Stock {
  sku: ID!
  available: Int!
  supplierNote: String
}

type Query {
  stock(sku: ID!): Stock
  stocks: [Stock!]!
}
~~~

Nếu resolver **supplierNote** lỗi, GraphQL có thể gán field đó thành **null**, giữ lại **stock.sku** và **stock.available**, rồi thêm một phần tử trong **errors**, vì **supplierNote: String** là nullable.

Nếu resolver **available: Int!** trả null hoặc lỗi, GraphQL không thể giữ **available:null** bên trong một Stock hợp lệ theo schema. Lỗi **lan lên parent nullable gần nhất**; với **Query.stock: Stock**, kết quả có thể là **"stock":null** cùng với **errors** tại path **["stock","available"]**.

Nếu parent cũng non-null, lỗi tiếp tục bubble đến một ancestor nullable hoặc đến mức **data:null**. Đó không phải lỗi của JSON serializer; đó là semantics của GraphQL non-null.

### 3.2. Mảng có element lỗi

~~~graphql
type Query {
  reservations: [Reservation!]!
}
~~~

Nếu một phần tử Reservation không thể tạo hợp lệ và không có nullable boundary trong đường list/element, lỗi có thể làm toàn field danh sách trở thành null và tiếp tục bubble tùy schema. Không viết test kỳ vọng phần tử lỗi tự động được thay bằng **null** trong **[Reservation!]!**.

### 3.3. Alias và error path

~~~graphql
query {
  current: stock(sku: "SKU-42") {
    sku
    supplierNote
  }
}
~~~

Khi **supplierNote** lỗi, **path** có thể là:

~~~json
["current", "supplierNote"]
~~~

chứ không phải **["stock","supplierNote"]**, vì execution path dùng **response name** sau alias. Đây là điểm cần kiểm tra khi client dùng aliases và khi debug error paths trong mảng/nested objects.

### 3.4. Query không có row không nhất thiết là error

Với schema **stock(sku: ID!): Stock**, việc không có row có thể hợp lệ và trả:

~~~json
{
  "data": { "stock": null }
}
~~~

không có **errors**, nếu contract quy định nullable field biểu diễn “không tìm thấy”. Nếu tổ chức muốn trả lỗi **STOCK_NOT_FOUND**, resolver phải chủ động ném lỗi/được mapping, và test phải theo quyết định đó. GraphQL không tự ánh xạ một field nullable **null** thành HTTP 404 như REST detail endpoint.

## 4. Xác định hợp đồng GraphQL trước khi kiểm thử

Ta dùng Inventory Service. Dữ liệu tồn kho đọc từ PostgreSQL; mutation giữ hàng trong một DB transaction, tránh cập nhật trùng bằng **orderId UNIQUE**. Một trường **supplierNote** được lấy từ một phụ thuộc khác để minh họa **partial error**; nó không ảnh hưởng available hay transaction giữ hàng.

### 4.1. Schema SDL có kiểu và nullability rõ ràng

Ví dụ file schema trong **src/main/resources/graphql/inventory.graphqls**:

~~~graphql
type Query {
  stock(sku: ID!): Stock
  reservationsBySku(sku: ID!, first: Int = 20): [Reservation!]!
}

type Mutation {
  reserveStock(input: ReserveStockInput!): ReservationPayload!
}

type Stock {
  sku: ID!
  available: Int!
  version: Int!
  supplierNote: String
}

type Reservation {
  reservationId: ID!
  orderId: ID!
  sku: ID!
  quantity: Int!
  status: String!
}

input ReserveStockInput {
  orderId: ID!
  sku: ID!
  quantity: Int!
}

type ReservationPayload {
  reservationId: ID!
  orderId: ID!
  sku: ID!
  quantity: Int!
  status: String!
}
~~~

Một số quyết định trong ví dụ:

1. **Query.stock** nullable: SKU không tồn tại được trả bằng null, không mặc nhiên là lỗi.
2. **Stock.available: Int!**: nếu dữ liệu không đọc được hoặc mapper trả null, lỗi có thể làm cả **stock** null theo nguyên tắc bubble.
3. **supplierNote: String** nullable: lỗi dịch vụ phụ trợ không được làm mất các trường stock đã có.
4. **reservationsBySku** luôn trả danh sách; không tìm thấy thì **[]**, không phải null.
5. **first** có default trong schema là 20, nhưng **defaultValue trong SDL không kiểm tra giới hạn miền**, vì vậy service vẫn kiểm tra **1 ≤ first ≤ 100**.
6. Mutation **reserveStock** trả payload **non-null** khi thành công. Nếu resolver throw, GraphQL có thể trả **data:null** vì field nằm dưới **Mutation** và được khai báo non-null.
7. **ID!** là GraphQL scalar dùng cho định danh, không tự bảo đảm SKU/orderId đúng định dạng UUID hoặc thuộc một namespace nghiệp vụ. Muốn ID có cấu trúc riêng, cần validation/custom scalar và test.

Schema này là hợp đồng học tập; trong sản phẩm thật, trường status có thể được định nghĩa bằng enum thay vì **String**, khi đó cần xem xét schema evolution và tương thích client.

### 4.2. Một query có variable và selection set

~~~graphql
query StockDetails($sku: ID!) {
  stock(sku: $sku) {
    sku
    available
    version
  }
}
~~~

Variables:

~~~json
{"sku":"SKU-42"}
~~~

Trường **supplierNote** không được yêu cầu nên resolver cho trường này **không cần thực thi**. Đây là một khác biệt quan trọng so với việc controller REST luôn tạo một DTO có đầy đủ các trường.

Một integration test hữu ích cần khẳng định:

- Stock từ PostgreSQL thật được chuyển thành đúng **available/version**.
- Server không tự trả field không nằm trong selection set.
- Missing SKU xử lý đúng theo nullable schema.
- Không phát sinh error khi truy vấn chỉ những field hợp lệ và dependency đủ.

### 4.3. Mutation với input object

~~~graphql
mutation Reserve($input: ReserveStockInput!) {
  reserveStock(input: $input) {
    reservationId
    orderId
    sku
    quantity
    status
  }
}
~~~

Variables:

~~~json
{
  "input": {
    "orderId": "ORD-IT-42",
    "sku": "SKU-42",
    "quantity": 2
  }
}
~~~

Expected **business state** sau khi mutation thành công:

~~~text
Before:
  stock(SKU-42).available = 3
  reservations(ORD-IT-42) = 0

After:
  stock(SKU-42).available = 1
  reservations(ORD-IT-42) = 1
~~~

Mutation test không chỉ assert payload chứa **status: RESERVED**. Nó phải **đọc lại DB** và chứng minh không có ghi dở hoặc side effect trùng trong các nhánh lỗi.

### 4.4. Các mã lỗi nghiệp vụ cần định nghĩa rõ

Ví dụ contract:

| Tình huống | extensions.code | Hành vi dữ liệu |
|---|---|---|
| quantity ≤ 0 | **INVALID_QUANTITY** | Không ghi DB |
| available không đủ | **OUT_OF_STOCK** | Không ghi reservation; stock không đổi |
| orderId đã dùng với payload khác | **IDEMPOTENCY_CONFLICT** | Không tạo reservation thứ hai |
| supplierNote lấy từ hệ khác lỗi | **SUPPLIER_UNAVAILABLE** | Trả các field stock còn lại, supplierNote=null |
| Query.stock SKU không tồn tại | Không có error theo ví dụ | **data.stock=null** |
| Field không tồn tại trong schema | GraphQL validation error | Không gọi resolver hoặc ghi DB |
| Variable input thiếu/không đúng kiểu | GraphQL coercion error | Không có mutation side effects |

**Error code là hợp đồng do ứng dụng chủ động đặt**, không phải mã có sẵn của toàn bộ GraphQL spec. Mã và thông điệp phải được ánh xạ nhất quán bằng exception handler; test không nên giả định mọi **DataIntegrityViolationException** từ database đều là **OUT_OF_STOCK**.

## 5. PostgreSQL: nguồn sự thật của mutation

### 5.1. Migration cho stock và reservations

Giả sử Flyway tạo bảng sau bằng migration của ứng dụng:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status = 'RESERVED'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_reservations_sku_created
    ON reservations(sku, created_at DESC, reservation_id DESC);
~~~

**PostgreSQL** kiểm tra unique/FK/CHECK trong transaction. Nếu một request thử giữ số lượng vượt available, lệnh UPDATE cần trả kết quả không thành công và transaction rollback marker reservation. Nếu hai request khác nhau cùng tranh đơn vị cuối cùng, quyết định chính xác không thể dựa trên một cached GET; phải dựa trên **atomic SQL/locking/version**.

### 5.2. Data types của tầng Java

~~~java
import java.util.UUID;

record StockView(String sku, int available, int version) {}

record ReserveStockInput(String orderId, String sku, int quantity) {}

record ReservationPayload(
    UUID reservationId,
    String orderId,
    String sku,
    int quantity,
    String status
) {}

class InvalidQuantityException extends RuntimeException {
    InvalidQuantityException(int quantity) {
        super("quantity must be positive: " + quantity);
    }
}

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("insufficient stock for SKU: " + sku);
    }
}

class IdempotencyConflictException extends RuntimeException {
    IdempotencyConflictException(String orderId) {
        super("orderId is used with another payload: " + orderId);
    }
}

class SupplierUnavailableException extends RuntimeException {
    SupplierUnavailableException(String sku) {
        super("supplier lookup temporarily unavailable: " + sku);
    }
}
~~~

Các record Java là dữ liệu trao đổi nội bộ. GraphQL engine bind **ReserveStockInput** từ SDL input object; serializer GraphQL chỉ trả những field client chọn. Không nhầm **GraphQL Int** (giá trị nguyên trong miền 32-bit có dấu) với PostgreSQL BIGINT hoặc Java long; khi nâng kiểu miền nghiệp vụ, cần schema/custom scalar hoặc thiết kế biểu diễn phù hợp.

### 5.3. Query service dùng JDBC thật

~~~java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
class StockQueryService {
    private final JdbcTemplate jdbc;

    StockQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    StockView findStock(String sku) {
        List<StockView> rows = jdbc.query(
            """
            SELECT sku, available, version
            FROM stock
            WHERE sku = ?
            """,
            (rs, index) -> new StockView(
                rs.getString("sku"),
                rs.getInt("available"),
                rs.getInt("version")
            ),
            sku
        );
        return rows.stream().findFirst().orElse(null);
    }

    List<ReservationPayload> reservationsBySku(
            String sku, int first) {
        if (first < 1 || first > 100) {
            throw new IllegalArgumentException(
                "first must be between 1 and 100"
            );
        }
        return jdbc.query(
            """
            SELECT reservation_id, order_id, sku, quantity, status
            FROM reservations
            WHERE sku = ?
            ORDER BY created_at DESC, reservation_id DESC
            LIMIT ?
            """,
            (rs, index) -> new ReservationPayload(
                rs.getObject("reservation_id", java.util.UUID.class),
                rs.getString("order_id"),
                rs.getString("sku"),
                rs.getInt("quantity"),
                rs.getString("status")
            ),
            sku, first
        );
    }
}
~~~

Với **Query.stock nullable**, không thấy row được trả bằng null; GraphQL tạo **stock:null** mà không báo lỗi. Với **reservationsBySku: [Reservation!]!**, service luôn trả **List**, kể cả danh sách rỗng.

**ORDER BY created_at DESC, reservation_id DESC** giúp test pagination và thứ tự danh sách ổn định hơn. Nếu dữ liệu bị thay đổi trong lúc đọc nhiều trang, offset pagination vẫn có thể trùng/bỏ row; đó là bài toán khác cần cursor/keyset pagination và test riêng.

### 5.4. Command service dùng một transaction và UNIQUE(order_id)

Để chống cập nhật trùng, ví dụ dùng **INSERT marker trước, UPDATE tồn kho sau**, nhưng giữ cả hai lệnh trong **một PostgreSQL transaction**:

~~~java
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationCommandService {
    private final JdbcTemplate jdbc;

    ReservationCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReservationPayload reserve(ReserveStockInput input) {
        if (input.quantity() <= 0) {
            throw new InvalidQuantityException(input.quantity());
        }
        if (input.orderId().isBlank() || input.sku().isBlank()) {
            throw new IllegalArgumentException(
                "orderId and sku must not be blank"
            );
        }

        UUID newId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, order_id, sku, quantity, status
            )
            VALUES (?, ?, ?, ?, 'RESERVED')
            ON CONFLICT (order_id) DO NOTHING
            """,
            newId, input.orderId(), input.sku(), input.quantity()
        );

        if (inserted == 0) {
            List<ReservationPayload> existing = jdbc.query(
                """
                SELECT reservation_id, order_id, sku, quantity, status
                FROM reservations
                WHERE order_id = ?
                """,
                (rs, index) -> new ReservationPayload(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getString("order_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    rs.getString("status")
                ),
                input.orderId()
            );

            ReservationPayload prior = existing.stream()
                .findFirst()
                .orElseThrow(() -> new IllegalStateException(
                    "duplicate orderId without a visible reservation"
                ));

            if (!prior.sku().equals(input.sku())
                    || prior.quantity() != input.quantity()) {
                throw new IdempotencyConflictException(input.orderId());
            }
            return prior; // Retry tương đương: không trừ stock lần nữa.
        }

        int affected = jdbc.update(
            """
            UPDATE stock
            SET available = available - ?,
                version = version + 1
            WHERE sku = ?
              AND available >= ?
            """,
            input.quantity(), input.sku(), input.quantity()
        );
        if (affected != 1) {
            // RuntimeException rollback marker đã INSERT.
            throw new OutOfStockException(input.sku());
        }

        return new ReservationPayload(
            newId,
            input.orderId(),
            input.sku(),
            input.quantity(),
            "RESERVED"
        );
    }
}
~~~

**Tại sao ví dụ này phù hợp integration test?**

- **UNIQUE(order_id)** của PostgreSQL xử lý hai command có cùng business key, kể cả khi chúng đến đồng thời.
- **UPDATE ... WHERE available >= quantity** ngăn hai command khác nhau tranh tồn kho theo cách đọc-ghi đơn giản gây oversell.
- Nếu UPDATE không thành công, RuntimeException làm rollback **INSERT reservation** của cùng transaction.
- Retry cùng key và cùng payload có thể nhận lại cùng reservationId mà không làm giảm tồn kho lần hai.
- Retry cùng key nhưng payload khác bị từ chối bằng error code riêng.

**Giới hạn phải công bố:**

1. Nếu SKU không tồn tại, **INSERT reservation** có thể vi phạm FK trước bước UPDATE; bài minh họa chưa map mọi SQL exception thành một mã **SKU_NOT_FOUND**. Đừng tự suy ra nó từ error code của OutOfStock.
2. Khi có deadlock, serialization failure, network timeout hoặc failover, transaction outcome có thể không rõ từ phía client. Idempotency business key vẫn cần cho retry sau kết quả không chắc chắn.
3. Bài này chưa ghi outbox/Kafka event. Nếu mutation phải phát sự kiện, nên ghi **outbox row trong cùng transaction**, rồi kiểm tra luồng publisher/consumer ở test riêng.
4. Không gọi phương thức **@Transactional** bằng self-invocation nếu muốn transaction interceptor hoạt động theo proxy Spring.
5. Schema, code và test giả định PostgreSQL JDBC cùng Spring Boot app đã được cấu hình; chúng là mẫu học tập trong project thực, không phải một repository build độc lập.

## 6. Spring for GraphQL: resolver và error handler

### 6.1. Controller ánh xạ field của schema

~~~java
import java.util.List;

import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.MutationMapping;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.graphql.data.method.annotation.SchemaMapping;
import org.springframework.stereotype.Controller;

@Controller
class InventoryGraphQlController {
    private final StockQueryService queries;
    private final ReservationCommandService commands;

    InventoryGraphQlController(
            StockQueryService queries,
            ReservationCommandService commands) {
        this.queries = queries;
        this.commands = commands;
    }

    @QueryMapping
    StockView stock(@Argument("sku") String sku) {
        return queries.findStock(sku);
    }

    @QueryMapping
    List<ReservationPayload> reservationsBySku(
            @Argument("sku") String sku,
            @Argument("first") int first) {
        return queries.reservationsBySku(sku, first);
    }

    @MutationMapping
    ReservationPayload reserveStock(
            @Argument("input") ReserveStockInput input) {
        return commands.reserve(input);
    }

    @SchemaMapping(typeName = "Stock", field = "supplierNote")
    String supplierNote(StockView source) {
        // Demo một dependency riêng đang lỗi. Chỉ chạy khi query
        // yêu cầu field nullable supplierNote.
        throw new SupplierUnavailableException(source.sku());
    }
}
~~~

**Các điểm cần hiểu đúng:**

- **@Controller** ở đây phục vụ GraphQL field mappings, không khai báo endpoint HTTP theo kiểu **@RestController**.
- **@QueryMapping** liên kết method với field ở **type Query**, còn **@MutationMapping** liên kết method với field ở **type Mutation**.
- **@Argument** nhận argument sau GraphQL variable coercion. **GraphQL ID** thường được chuyển thành String trong Java khi binding tới String; việc diễn giải ID như UUID/format nghiệp vụ cần validation khác nếu có.
- **@SchemaMapping** xử lý field con khi selection set yêu cầu; với **Stock.supplierNote** nullable, lỗi có thể sinh **partial data**.
- Resolver gọi service thật, không dùng repository mock trong full integration test.
- Spring GraphQL xử lý mapping theo annotation, schema và runtime configuration; một ứng dụng dùng Kotlin, records/POJO hoặc custom scalar có binding khác cần test theo code thật.

Đoạn **supplierNote** chủ đích luôn throw để xây một phép thử partial error. Trong production, trường này có thể gọi một supplier API thật, và integration test phải quyết định dùng stub contract hay phụ thuộc thật tùy phạm vi.

### 6.2. Error codes qua @GraphQlExceptionHandler

~~~java
import java.util.Map;

import graphql.GraphQLError;
import graphql.GraphqlErrorBuilder;
import graphql.schema.DataFetchingEnvironment;
import org.springframework.graphql.data.method.annotation.GraphQlExceptionHandler;
import org.springframework.graphql.execution.ErrorType;
import org.springframework.web.bind.annotation.ControllerAdvice;

@ControllerAdvice
class InventoryGraphQlErrorAdvice {

    @GraphQlExceptionHandler
    GraphQLError invalidArgument(
            IllegalArgumentException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("GraphQL argument violates the business contract")
            .extensions(Map.of("code", "INVALID_ARGUMENT"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError invalidQuantity(
            InvalidQuantityException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("Quantity must be greater than zero")
            .extensions(Map.of("code", "INVALID_QUANTITY"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError outOfStock(
            OutOfStockException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("Not enough stock for this reservation")
            .extensions(Map.of("code", "OUT_OF_STOCK"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError idempotencyConflict(
            IdempotencyConflictException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.BAD_REQUEST)
            .message("Order ID already used with another payload")
            .extensions(Map.of("code", "IDEMPOTENCY_CONFLICT"))
            .build();
    }

    @GraphQlExceptionHandler
    GraphQLError supplierUnavailable(
            SupplierUnavailableException ex,
            DataFetchingEnvironment env) {
        return GraphqlErrorBuilder.newError(env)
            .errorType(ErrorType.INTERNAL_ERROR)
            .message("Supplier information is temporarily unavailable")
            .extensions(Map.of("code", "SUPPLIER_UNAVAILABLE"))
            .build();
    }
}
~~~

Đây là ví dụ về **Spring for GraphQL annotated exception handling**. **@ControllerAdvice** không biến mọi exception thành cùng một GraphQL error: chỉ những kiểu được handler xử lý mới có mã **code** đã định nghĩa. Các exception khác có thể được xử lý bởi resolver/handler mặc định với thông điệp tổng quát tùy cấu hình.

**Không lộ** SQL, stack trace, hostname của dependency hoặc nội dung exception kỹ thuật trong **message** trả cho client. Các chi tiết phục vụ điều tra nằm ở server logs/traces kèm correlation ID an toàn. Đừng dựa vào việc GraphQL engine mặc định gửi một trường **extensions.code** đã được tổ chức đặt tên nếu ứng dụng chưa tự ánh xạ.

### 6.3. Tại sao phải kiểm tra error.path?

Với query:

~~~graphql
query {
  stock(sku: "SKU-42") {
    sku
    available
    supplierNote
  }
}
~~~

nếu **supplierNote** thất bại, handler tạo một error tại vị trí field resolver. Hợp đồng mong đợi:

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier information is temporarily unavailable",
      "path": ["stock", "supplierNote"],
      "extensions": {
        "code": "SUPPLIER_UNAVAILABLE"
      }
    }
  ]
}
~~~

Tùy framework, **extensions** còn có các field như **classification**. Test nên assert các field đã công bố, không nhất thiết snapshot toàn bộ error JSON nếu có metadata nội bộ hoặc thứ tự field thay đổi.

### 6.4. Lỗi mutation non-null

Mutation trong schema được khai báo:

~~~graphql
type Mutation {
  reserveStock(input: ReserveStockInput!): ReservationPayload!
}
~~~

Nếu service ném **OutOfStockException**, handler ánh xạ thành **errors[0].extensions.code = OUT_OF_STOCK**. Vì field **reserveStock** là non-null, nó không thể nhận null trong một **data** object hợp lệ của operation, nên error có thể bubble đến root và response thường có **data:null**. Không nên assert **data.reserveStock=null** một cách cứng nhắc khi schema khai báo field non-null và null bubbling lên root.

Nếu muốn hỗ trợ một payload dạng **success/failure union** thay vì dựa vào GraphQL errors cho lỗi nghiệp vụ dự kiến, có thể thiết kế **union** hoặc **result object** riêng với schema và client fragments tương ứng. Đó là một lựa chọn hợp đồng; bài này dùng **GraphQL errors + extensions.code** để minh họa.

### 6.5. Không dùng lỗi HTTP 500 để phân biệt mọi lỗi GraphQL

Một lỗi **INVALID_QUANTITY** hoặc **OUT_OF_STOCK** xảy ra trong resolver có thể được biểu diễn trong GraphQL **errors** trên response HTTP thành công về transport, trong khi query parse sai có thể được trả HTTP 400 theo media type/transport. Ngoài ra, authentication filter có thể trả **401/403** trước khi đi vào GraphQL engine.

Vì thế:

1. Kiểm tra HTTP status khi **đường truyền** là một phần hợp đồng.
2. Kiểm tra **errors** khi lỗi được GraphQL engine biểu diễn như lỗi request/execution.
3. Kiểm tra **database state** để xác nhận không có side effects ngoài ý muốn.
4. Khi có authentication, bảo đảm test đã cung cấp credentials và role đúng trước khi kết luận coercion/validation.

## 7. Chọn tầng kiểm thử GraphQL

### 7.1. So sánh phạm vi chứng minh

| Hình thức test | Thành phần thật | Khẳng định mạnh nhất | Điều chưa chứng minh |
|---|---|---|---|
| Unit test gọi service Java | Logic service, các dependency có thể mock | Rule tính toán và nhánh exception | Schema GraphQL, transport, DB thật |
| **@GraphQlTest** | GraphQL schema, annotated resolver và những bean được slice nạp | Field mapping, coercion, error handler tại GraphQL layer | Query SQL thật nếu repository/service mock |
| **GraphQlTester** với execution service | GraphQL execution trong JVM | Query document, variables, GraphQL result | Socket HTTP nếu không dùng HTTP tester |
| **HttpGraphQlTester** + RANDOM_PORT | GraphQL HTTP server, Spring context | Transport, schema, resolver, service, DB thật khi cấu hình | Gateway/TLS/external topology nếu không có |
| Full integration với PostgreSQL Testcontainers | DB engine, JDBC, transaction thật | Query/mutation state và constraints | Kafka side effects nếu broker không chạy |
| System test với nhiều services/brokers | Topology liên hệ thống | Contract liên hệ thống, eventual consistency | Mọi trường hợp tải/failover production |

**GraphQlTester** là API kiểm tra operation và GraphQL response; **HttpGraphQlTester** là một biến thể gửi request qua HTTP. Dùng đúng tester theo mức bằng chứng muốn đạt. Đừng gọi **@GraphQlTest** có toàn mock service rồi tuyên bố đã kiểm tra database transaction.

### 7.2. Khi nào dùng @GraphQlTest?

Khi muốn kiểm tra nhanh:

- Query field **stock** được map tới đúng method.
- Variable **sku** được bind thành argument Java.
- Field **supplierNote** gây partial error đúng GraphQL semantics.
- Schema type và field name không bị sai.
- Exception handler trả error code đã công bố.

Ví dụ skeleton:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.graphql.GraphQlTest;
import org.springframework.graphql.test.tester.GraphQlTester;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.Mockito.when;

@GraphQlTest(InventoryGraphQlController.class)
class InventoryGraphQlSliceTest {

    @Autowired GraphQlTester graphQlTester;

    @MockitoBean StockQueryService queries;
    @MockitoBean ReservationCommandService commands;

    @Test
    void queryFieldMapsToResolver() {
        when(queries.findStock("SKU-1"))
            .thenReturn(new StockView("SKU-1", 3, 0));

        graphQlTester.document("""
                query {
                  stock(sku: "SKU-1") {
                    sku available version
                  }
                }
                """)
            .execute()
            .path("stock.available")
            .entity(Integer.class)
            .isEqualTo(3);
    }
}
~~~

**Giới hạn version:** Annotation **@MockitoBean** được cung cấp bởi các phiên bản Spring Framework mới hơn (ví dụ Spring Framework 6.2+), còn dự án cũ có thể dùng **@MockBean** theo Spring Boot version tương ứng. Đây là skeleton về slice test, cần dependency **spring-graphql-test** và setup Spring Boot đúng version. Nếu advice bị lọc khỏi slice theo cấu hình, cần import/include nó theo cơ chế test slice tương ứng; không mặc định tất cả bean production đều có mặt trong **@GraphQlTest**.

## 8. Integration test qua HTTP thật và PostgreSQL Testcontainers

### 8.1. Thiết kế môi trường

Bộ test tiếp theo dùng:

- **JUnit Jupiter** cho lifecycle và assertions.
- **@SpringBootTest(webEnvironment = RANDOM_PORT)** để khởi chạy HTTP server thật.
- **HttpGraphQlTester**, được tạo từ **WebClient** tới **http://localhost:{port}/graphql**.
- **PostgreSQL Testcontainers** cấp datasource URL/credentials động.
- **JdbcTemplate** để seed và đọc trực tiếp DB sau mutation, tránh kiểm tra chỉ bằng object Java.
- Migration thật tạo bảng **stock** và **reservations**.

Không cần mock repository/service, nên các nhánh thành công và rollback đi qua SQL/constraint thật. Nếu dùng **spring-boot-starter-web** làm servlet transport, **WebClient** trong test vẫn cần các dependency cần thiết cho HTTP reactive client; việc thêm WebClient không làm controller nghiệp vụ phải chuyển sang WebFlux.

~~~mermaid
flowchart LR
    T[JUnit + HttpGraphQlTester] --> HTTP[Spring Boot HTTP /graphql]
    HTTP --> G[GraphQL schema + execution]
    G --> R[Annotated field resolvers]
    R --> S[Query / Command services]
    S --> JDBC[JdbcTemplate + transaction manager]
    JDBC --> PG[(PostgreSQL Testcontainers)]
    T -. Seed/SQL readback .-> PG
~~~

### 8.2. Kiểm thử có cần một HTTP server thật?

Nếu chỉ kiểm tra binding hoặc resolver schema, **GraphQlTester** trong một slice có thể nhanh hơn. Nhưng khi hợp đồng bao gồm **Content-Type, Authorization header, HTTP status, proxy routing hoặc wire protocol**, phải có test HTTP phù hợp.

Đoạn code bên dưới dùng server RANDOM_PORT để chứng minh **application HTTP boundary**. Nó vẫn chưa chạy external gateway, TLS termination hay một client khác triển khai GraphQL theo cách riêng; muốn kiểm tra các thành phần đó cần topology bổ sung.

### 8.3. Full integration test với HttpGraphQlTester

Ví dụ giả định project có **spring-boot-starter-graphql**, **spring-boot-starter-jdbc**, Spring Boot application, schema SDL ở mục 4, các service/resolver/advice ở mục 5–6, PostgreSQL JDBC driver và Flyway migration tạo schema. Đối với HTTP client test cần **spring-graphql-test** và **WebClient** (Spring WebFlux client dependency tương thích); Testcontainers cần module JUnit Jupiter và PostgreSQL.

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.graphql.test.tester.HttpGraphQlTester;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.reactive.function.client.WebClient;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryGraphQlHttpIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;

    private HttpGraphQlTester graphQl;
    private final String token = UUID.randomUUID().toString();
    private final String sku = "SKU-GQL-" + token;
    private final String orderId = "ORD-GQL-" + token;

    private static final String RESERVE = """
        mutation Reserve($input: ReserveStockInput!) {
          reserveStock(input: $input) {
            reservationId orderId sku quantity status
          }
        }
        """;

    @BeforeEach
    void seed() {
        graphQl = HttpGraphQlTester.create(
            WebClient.create("http://localhost:" + port + "/graphql")
        );
        jdbc.update(
            """
            INSERT INTO stock(sku, available, version)
            VALUES (?, 3, 0)
            """,
            sku
        );
    }

    @AfterEach
    void clean() {
        // Xóa reservation trước stock theo foreign key.
        jdbc.update(
            "DELETE FROM reservations WHERE sku = ?", sku
        );
        jdbc.update(
            "DELETE FROM stock WHERE sku = ?", sku
        );
    }

    private Map<String, Object> input(int quantity) {
        return Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", quantity
        );
    }

    private int available() {
        return jdbc.queryForObject(
            "SELECT available FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int version() {
        return jdbc.queryForObject(
            "SELECT version FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE order_id = ?",
            Integer.class, orderId
        );
    }

    @Test
    void queryReadsStockThroughRealHttpAndPostgres() {
        graphQl.document("""
                query ReadStock($sku: ID!) {
                  stock(sku: $sku) {
                    sku available version
                  }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("stock.available")
            .entity(Integer.class)
            .isEqualTo(3);

        graphQl.document("""
                query ReadStock($sku: ID!) {
                  stock(sku: $sku) { sku version }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("stock.version")
            .entity(Integer.class)
            .isEqualTo(0);
    }

    @Test
    void unknownSkuReturnsNullWithoutGraphQlError() {
        String absentSku = "ABSENT-" + UUID.randomUUID();

        graphQl.document("""
                query ReadStock($sku: ID!) {
                  stock(sku: $sku) { sku available }
                }
                """)
            .variable("sku", absentSku)
            .execute()
            .path("stock")
            .valueIsNull();
    }

    @Test
    void listQueryWithoutRowsReturnsEmptyList() {
        graphQl.document("""
                query ListReservations($sku: ID!) {
                  reservationsBySku(sku: $sku) {
                    reservationId
                  }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("reservationsBySku")
            .entityList(Map.class)
            .hasSize(0);
    }

    @Test
    void mutationCommitsReservationAndDecreasesStock() {
        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.orderId")
            .entity(String.class)
            .isEqualTo(orderId);

        assertEquals(1, available());
        assertEquals(1, version());
        assertEquals(1, reservationCount());
        assertEquals(
            2,
            jdbc.queryForObject(
                "SELECT quantity FROM reservations WHERE order_id = ?",
                Integer.class, orderId
            )
        );

        // Query GraphQL đọc lại dữ liệu sau mutation thành công.
        graphQl.document("""
                query ListReservations($sku: ID!) {
                  reservationsBySku(sku: $sku, first: 1) {
                    orderId quantity status
                  }
                }
                """)
            .variable("sku", sku)
            .execute()
            .path("reservationsBySku[0].status")
            .entity(String.class)
            .isEqualTo("RESERVED");
    }

    @Test
    void invalidQuantityReturnsBusinessErrorAndNoWrites() {
        var response = graphQl.document(RESERVE)
            .variable("input", input(0))
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "INVALID_QUANTITY",
                errors.get(0).getExtensions().get("code")
            );
            assertEquals(
                List.of("reserveStock"),
                errors.get(0).getPath()
            );
        });

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void insufficientStockRollsBackReservationMarker() {
        var response = graphQl.document(RESERVE)
            .variable("input", input(4))
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "OUT_OF_STOCK",
                errors.get(0).getExtensions().get("code")
            );
        });

        assertEquals(3, available());
        assertEquals(0, version());
        assertEquals(0, reservationCount());
    }

    @Test
    void repeatingSameMutationDoesNotDecreaseStockTwice() {
        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.orderId")
            .entity(String.class)
            .isEqualTo(orderId);

        UUID originalId = jdbc.queryForObject(
            "SELECT reservation_id FROM reservations WHERE order_id = ?",
            UUID.class, orderId
        );
        assertNotNull(originalId);

        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.reservationId")
            .entity(String.class)
            .isEqualTo(originalId.toString());

        assertEquals(1, available());
        assertEquals(1, version());
        assertEquals(1, reservationCount());
    }

    @Test
    void duplicateIdWithDifferentPayloadIsConflict() {
        graphQl.document(RESERVE)
            .variable("input", input(2))
            .execute()
            .path("reserveStock.orderId")
            .entity(String.class)
            .isEqualTo(orderId);

        var response = graphQl.document(RESERVE)
            .variable("input", input(1))
            .execute();
        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "IDEMPOTENCY_CONFLICT",
                errors.get(0).getExtensions().get("code")
            );
        });

        assertEquals(1, reservationCount());
        assertEquals(1, available());
    }

    @Test
    void nullableSupplierFieldErrorPreservesOtherData() {
        var response = graphQl.document("""
                query SupplierDetails($sku: ID!) {
                  stock(sku: $sku) {
                    sku
                    available
                    supplierNote
                  }
                }
                """)
            .variable("sku", sku)
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "SUPPLIER_UNAVAILABLE",
                errors.get(0).getExtensions().get("code")
            );
            assertEquals(
                List.of("stock", "supplierNote"),
                errors.get(0).getPath()
            );
        });
        response.path("stock.sku")
            .entity(String.class)
            .isEqualTo(sku);
        response.path("stock.available")
            .entity(Integer.class)
            .isEqualTo(3);
        response.path("stock.supplierNote").valueIsNull();
    }

    @Test
    void queryArgumentOutsideRangeIsHandled() {
        var response = graphQl.document("""
                query TooLarge($sku: ID!) {
                  reservationsBySku(sku: $sku, first: 101) {
                    reservationId
                  }
                }
                """)
            .variable("sku", sku)
            .execute();

        response.errors().satisfy(errors -> {
            assertEquals(1, errors.size());
            assertEquals(
                "INVALID_ARGUMENT",
                errors.get(0).getExtensions().get("code")
            );
        });
        assertEquals(0, reservationCount());
    }
}
~~~

### 8.4. Tại sao đọc lại PostgreSQL thay vì chỉ nhìn GraphQL payload?

Trong ví dụ, **@Transactional** nằm ở application service; test method **không** được gắn **@Transactional**. Khi HTTP request/mutation kết thúc, giao dịch service đã commit thành công hoặc rollback theo chính sách. **JdbcTemplate** đọc lại database trực tiếp:

- Mutation thành công: **available từ 3 xuống 1**, **version tăng**, **đúng một reservation**.
- Mutation không đủ stock: **available giữ 3**, **không có reservation marker** bị commit.
- Retry cùng orderId/payload: **reservationId không đổi**, version không tăng thêm.
- Cùng orderId nhưng payload khác: error code đúng và state bất biến.

Nếu chỉ assert GraphQL trả một **ReservationPayload** có status **RESERVED**, ta chưa chứng minh database thật đã commit hay một service khác nhìn thấy row.

### 8.5. Những giới hạn của test này

1. **HttpGraphQlTester** gửi request đến server Spring Boot thật trên localhost; chưa có gateway hoặc TLS proxy.
2. PostgreSQL Testcontainers là dependency thật; nhưng không có Kafka container, nên test không xác nhận event delivery.
3. Test retry nêu trên là **tuần tự**. Nó bảo vệ idempotent replay thông thường, không tự chứng minh mọi interleaving khi hai mutation cùng chạy đồng thời.
4. Không có authentication starter trong ví dụ. Nếu ứng dụng có Spring Security, cần gửi credentials/roles test hợp lệ; không tắt security rồi tuyên bố test authorization đã đạt.
5. Code giả định datasource và GraphQL schema đã cấu hình đúng; nếu project đang dùng Spring MVC và WebClient, dependency/test starter phải tương thích với Spring Boot version.
6. JUnit instance mới cho mỗi method là mặc định thông thường của JUnit Jupiter; fixture có UUID riêng theo test, cleanup không xóa dữ liệu người khác. Nếu đổi test lifecycle hoặc chạy cùng transaction/parallel, cần đánh giá lại isolation.

### 8.6. Tại sao không đặt @Transactional trên JUnit class?

Với **RANDOM_PORT**, server xử lý request qua HTTP trên thread khác với JUnit test method. **Test-managed transaction** gắn ở JUnit không tự bao phủ transaction phía HTTP server. Nếu setup fixture được INSERT nhưng chưa commit, server có thể không đọc thấy nó theo isolation level của PostgreSQL.

Ngược lại, nếu test đọc lại dữ liệu ngay trong một transaction JUnit, nó có thể thấy các thay đổi chưa commit của chính test. Vì mục tiêu ở đây là **chứng minh mutation đã commit**, dùng test method không gắn transaction và fixture bằng JDBC autocommit là lựa chọn có chủ đích.

## 9. Kiểm tra lỗi trước khi resolver được gọi: syntax, schema và variables

### 9.1. Test matrix cho GraphQL document

| Test case | Query/variables | Lớp bị chặn | Assertion quan trọng |
|---|---|---|---|
| Query hợp lệ | **stock(sku: "SKU-42")** | Resolver + DB | data.stock đúng; không errors |
| Thiếu variable bắt buộc | **$sku: ID!** nhưng variables={} | Variable coercion | Có errors; không gọi service/mutation |
| Variable null | **{"sku":null}** với ID! | Variable coercion | Có errors; không lén bind empty string |
| Chọn field không tồn tại | **stock { notAField }** | Schema validation | Có errors, không có data hợp lệ |
| Argument sai tên | **stock(id:"SKU-42")** | Schema validation | Có errors; không chạy đúng resolver |
| Scalar sai kiểu | **quantity:"two"** với Int! | Variable coercion | Không commit reservation |
| Giá trị Int vượt miền | **quantity:2147483648** | GraphQL Int coercion | Không đi vào business service |
| Input hợp lệ về kiểu nhưng sai miền | **quantity:0** | Business service | INVALID_QUANTITY; DB bất biến |
| Dữ liệu không tồn tại | SKU ID hợp lệ nhưng không có row | Resolver/DB | **data.stock=null**, không error theo contract |
| Query sai cú pháp | Thiếu dấu ngoặc hoặc selection set | Parser | errors, không có mutation side effect |

**Phân biệt:** **"two"** là kiểu dữ liệu sai cho **Int!**, nên GraphQL có thể từ chối trước khi gọi **@MutationMapping**. **0** là GraphQL Int hợp lệ, nhưng service có thể từ chối vì quantity phải dương. Hai tình huống không nên có cùng assertion về error code nếu error handler chỉ xử lý service exception.

### 9.2. Test thô qua WebClient khi cần quan sát HTTP status

**HttpGraphQlTester** tập trung vào GraphQL result; với request error có thể có nhiều quy tắc HTTP status tùy media type đã thương lượng và phiên bản server. Khi cần kiểm tra trực tiếp **status, Content-Type và body lỗi**, hãy dùng HTTP client để lấy cả status lẫn body mà không để phương thức **retrieve()** tự ném exception trước khi đọc lỗi 4xx.

Ví dụ bổ sung cho class integration test mục 8:

~~~java
import java.time.Duration;
import java.util.Map;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

record RawGraphQlReply(int httpStatus, JsonNode body) {}

private RawGraphQlReply rawRequest(
        String document,
        Map<String, Object> variables) {
    return WebClient.create(
            "http://localhost:" + port + "/graphql"
        )
        .post()
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of(
            "query", document,
            "variables", variables
        ))
        .exchangeToMono(response ->
            response.bodyToMono(JsonNode.class)
                .map(body -> new RawGraphQlReply(
                    response.statusCode().value(), body
                ))
        )
        .block(Duration.ofSeconds(10));
}

@Test
void missingVariableIsRejectedBeforeBusinessMutation() {
    RawGraphQlReply reply = rawRequest("""
        mutation Reserve($input: ReserveStockInput!) {
          reserveStock(input: $input) {
            reservationId
          }
        }
        """, Map.of()); // Bỏ variable input bắt buộc.

    assertNotNull(reply);
    assertTrue(reply.body().path("errors").isArray());
    assertTrue(reply.body().path("errors").size() > 0);
    assertFalse(reply.body().has("data"));
    assertEquals(3, available());
    assertEquals(0, reservationCount());
}

@Test
void unknownFieldIsSchemaValidationError() {
    RawGraphQlReply reply = rawRequest("""
        query {
          stock(sku: "SKU-UNKNOWN") { impossibleField }
        }
        """, Map.of());

    assertNotNull(reply);
    assertTrue(reply.body().path("errors").isArray());
    assertTrue(reply.body().path("errors").size() > 0);
    assertFalse(reply.body().has("data"));
    assertEquals(0, reservationCount());
}
~~~

Đoạn này là **phần bổ sung vào class test ở mục 8**, cần import static các assertion và thư viện Jackson tương ứng. **block(Duration)** ở đây nằm trong **JUnit test harness**, không nằm trong WebFlux controller/reactive production pipeline; nó có deadline hữu hạn để test không treo vô tận.

**Vì sao ví dụ không assert một HTTP status cố định?** Nó đang minh họa **GraphQL request error body** và tác động dữ liệu, còn status cần được pin theo **media type và contract transport cụ thể** của dự án. Trong một test bắt buộc bảo vệ HTTP status, hãy cấu hình **Accept** đúng media type server hỗ trợ và assert chính xác status đã công bố (ví dụ 400 cho một số request error khi dùng **application/graphql-response+json**). Đừng dùng một phép đoán HTTP 200/400 thay thế cho contract.

### 9.3. Đừng nhầm GraphQL error với exception nội bộ không được xử lý

Nếu resolver ném exception không được map, Spring GraphQL có thể trả một lỗi tổng quát dạng **INTERNAL_ERROR** kèm path/correlation ID. Điều đó tốt hơn việc lộ stack trace, nhưng vẫn là **lỗi thực**; không được bỏ qua chỉ vì HTTP request nhận 200.

Trong test, hãy kiểm tra:

- Có đúng số lượng lỗi mong đợi không, hay xuất hiện thêm lỗi ngoài dự kiến?
- Lỗi có path tới field đang kiểm tra không?
- Error code ổn định có được ứng dụng chủ động tạo không?
- Các field khác trong partial result còn giữ giá trị không?
- Không có bất kỳ mutation side effect nào khi tài liệu chưa qua parser/validation/coercion?

### 9.4. Response size và selection set do client quyết định

GraphQL client có thể yêu cầu:

~~~graphql
query {
  reservationsBySku(sku: "SKU-42", first: 100) {
    reservationId
    orderId
    sku
    quantity
    status
  }
}
~~~

Khi test, cần kiểm tra giới hạn **first** và output size. Một query không giới hạn hoặc nested traversal sâu có thể gây nhiều truy vấn và tiêu tốn CPU/DB. **GraphQL introspection** và fragments cũng ảnh hưởng cách query được viết và thực thi; nên giới hạn depth/complexity theo cơ chế được framework hỗ trợ nếu API public hoặc có client không đáng tin.

## 10. Test null bubbling và error path sâu hơn

### 10.1. Nullable field lỗi nhưng các sibling vẫn còn

Với:

~~~graphql
type Stock {
  sku: ID!
  available: Int!
  supplierNote: String
}
~~~

Khi supplierNote error, GraphQL có thể trả:

~~~json
{
  "data": {
    "stock": {
      "sku": "SKU-42",
      "available": 3,
      "supplierNote": null
    }
  },
  "errors": [
    {
      "message": "Supplier information is temporarily unavailable",
      "path": ["stock", "supplierNote"],
      "extensions": {"code": "SUPPLIER_UNAVAILABLE"}
    }
  ]
}
~~~

**Assertion đủ mạnh** phải kiểm tra cả lỗi và dữ liệu còn lại, như method **nullableSupplierFieldErrorPreservesOtherData()** trong mục 8. Nếu test chỉ kiểm tra mảng errors, server có thể vô tình trả **data:null** mà test vẫn xanh.

### 10.2. Non-null child lỗi có thể làm cả parent null

Giả sử một resolver cho **Stock.available: Int!** throw hoặc trả null, trong khi parent **Query.stock: Stock** nullable. Kết quả có thể:

~~~json
{
  "data": {
    "stock": null
  },
  "errors": [
    {
      "message": "Stock could not be resolved",
      "path": ["stock", "available"]
    }
  ]
}
~~~

**Không** assert **data.stock.available=null** như thể nó được phép hiện diện. Non-null propagation loại bỏ parent không hợp lệ ở nullable boundary gần nhất.

Với **Query.stock: Stock!** thay vì **Stock**, lỗi có thể bubble đến root và biến **data** thành null. Mỗi lần thay đổi dấu **!** trong schema là một thay đổi hợp đồng quan trọng; cần contract tests cho client đang dựa vào đó.

### 10.3. Error paths trong mảng và alias

Ví dụ GraphQL result path:

~~~json
["orders", 2, "items", 0, "price"]
~~~

cho biết lỗi xảy ra ở **phần tử index 2** của orders, rồi phần tử index 0 của items, field price. Khi dùng alias:

~~~graphql
query {
  primary: stock(sku: "SKU-42") {
    supplierNote
  }
}
~~~

path mong đợi có thể là **["primary","supplierNote"]**. Không phụ thuộc một path hardcoded **["stock", ...]** khi client đã đổi response name.

### 10.4. Có nên snapshot toàn bộ GraphQL JSON?

Snapshot test có thể hữu ích khi schema/output cố định, nhưng nên tránh phụ thuộc không cần thiết vào:

- Thứ tự thuộc tính JSON object.
- Text ngẫu nhiên của lỗi nội bộ.
- Line/column của GraphQL document khi đổi formatting.
- UUID mới sinh theo request.
- Trace ID, timestamp hoặc metadata chỉ có ở runtime.

Một cách cân bằng: dùng **field-level assertions** cho giá trị và cấu trúc quan trọng, kiểm tra có/không có **errors**, so sánh **extensions.code/path** theo contract, và snapshot có chọn lọc đối với response do team kiểm soát chặt.

## 11. Query, N+1 và DataLoader trong GraphQL

### 11.1. Selection set sâu có thể tạo N+1 SQL queries

Trong GraphQL, resolver cho **field con** có thể chạy với từng phần tử parent. Nếu query lấy 100 reservations rồi mỗi reservation lại gọi repository để lấy Stock, một SQL cho danh sách cộng thêm 100 SQL load stock có thể tạo N+1.

Giả sử schema được mở rộng:

~~~graphql
extend type Reservation {
  stock: Stock
}
~~~

Và client chọn:

~~~graphql
query {
  reservationsBySku(sku: "SKU-42", first: 100) {
    orderId
    stock {
      sku
      available
    }
  }
}
~~~

Nếu **stock** resolver query PostgreSQL cho từng Reservation, tổng số round-trips có thể tăng tuyến tính với số phần tử (trừ khi ORM/cache/dedup trong provider giúp giảm). Trong bài thực tế, nhiều reservations có thể cùng một SKU nên N+1 còn phụ thuộc số keys phân biệt; vẫn cần đo DB query count.

### 11.2. DataLoader batching

**DataLoader** có thể gom các yêu cầu cùng kiểu trong một lượt GraphQL execution, thực hiện truy vấn theo batch và ánh xạ kết quả về đúng source objects/keys. Trong Spring for GraphQL, có thể dùng **@BatchMapping** hoặc **BatchLoaderRegistry** tùy nhu cầu.

Ví dụ conceptual **@BatchMapping** sau khi schema thêm **Reservation.stock**:

~~~java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.graphql.data.method.annotation.BatchMapping;
import org.springframework.stereotype.Controller;

@Controller
class ReservationStockBatchResolver {
    private final StockQueryService queries;

    ReservationStockBatchResolver(StockQueryService queries) {
        this.queries = queries;
    }

    @BatchMapping(typeName = "Reservation", field = "stock")
    Map<ReservationPayload, StockView> stock(
            List<ReservationPayload> reservations) {
        // Code dưới chỉ mô tả API mapping; KHÔNG thực sự tối ưu N+1.
        Map<ReservationPayload, StockView> values = new HashMap<>();
        for (ReservationPayload reservation : reservations) {
            values.put(
                reservation,
                queries.findStock(reservation.sku())
            );
        }
        return values;
    }
}
~~~

**Cảnh báo:** Ví dụ trên chỉ minh họa **hình dạng @BatchMapping**; nó **vẫn thực hiện một query mỗi reservation** và do đó **chưa giải quyết N+1**. Implementation đúng phải nhận một tập **distinct SKUs**, query SQL một lần hoặc theo batch giới hạn:

~~~sql
SELECT sku, available, version
FROM stock
WHERE sku IN (:skuList);
~~~

sau đó map kết quả theo SKU về từng Reservation. Với **NamedParameterJdbcTemplate**, có thể bind danh sách thay vì ghép SQL từ input không tin cậy. Nếu danh sách quá dài, cần batching theo giới hạn tham số/query plan; không tạo IN clause vô hạn.

### 11.3. Bài test nào chứng minh DataLoader hoạt động?

Một test chỉ assert GraphQL trả đủ 100 reservations **không chứng minh N+1 đã được khắc phục**. Cần:

1. Seed nhiều reservations với nhiều SKU khác nhau.
2. Thực hiện selection set có field con cần load.
3. Đo hoặc đếm số SQL **thuộc đúng query đang test**, tránh nhiễu từ test khác.
4. Assert dữ liệu từng reservation đúng SKU và không có cross-request cache leakage.
5. Kiểm tra batching/dispatch thực thi ở mức phù hợp; DataLoader thường có cache **theo từng request**, không nên coi nó là Redis cache toàn hệ thống.

Nếu test dùng Hibernate statistics hoặc datasource query counter toàn process trong khi các test song song, count có thể bị nhiễu. Hãy cô lập workload hoặc instrument đường repository cụ thể trước khi đặt ngưỡng.

### 11.4. Query complexity và denial-of-service

GraphQL cho phép client tự chọn nhiều field, dùng aliases, fragments và nested traversal. Một query không giới hạn có thể tăng số resolver calls, kích thước response, memory và DB load.

Cần cân nhắc:

- Giới hạn depth/complexity/nodes theo công cụ trong GraphQL Java/Spring GraphQL phiên bản sử dụng.
- Pagination bắt buộc với các trường list lớn.
- Budget/timeouts/connection pool và rate limiting phù hợp.
- Authorization ở field/nested resources, không chỉ root query.
- Persisted queries/allowlisting khi mô hình client phù hợp.

Integration test nên có query biên hợp lệ và query vượt giới hạn, assert bị từ chối **trước khi gây side effect**, hoặc không thực hiện số DB calls quá mức; đừng chỉ kiểm tra GraphQL parser có thể đọc query đó.

## 12. Mutation concurrency, idempotency và transaction boundaries

### 12.1. Hai mutation requests khác nhau có thể chạy đồng thời

GraphQL quy định execution của các top-level mutation fields trong **một mutation operation** theo thứ tự serial. Nhưng **hai HTTP requests** gửi hai mutation operations khác nhau vẫn có thể được server xử lý **đồng thời**.

Vì vậy, không được suy diễn:

> “Dùng mutation thì mọi request ghi sẽ được tuần tự hóa và không thể race.”

Nếu hai orderId khác nhau cùng giữ đơn vị stock cuối cùng, database phải bảo vệ invariant:

~~~text
Before:
  SKU-ONE available=1
  reservations ORD-A=0, ORD-B=0

Concurrent:
  mutation reserveStock(ORD-A, SKU-ONE, 1)
  mutation reserveStock(ORD-B, SKU-ONE, 1)

After:
  available=0
  đúng một reservation
  một mutation thành công, một mutation trả OUT_OF_STOCK
~~~

Một test gọi A rồi mới gọi B không tạo ra concurrency, dù vẫn hữu ích để kiểm tra rule cơ bản.

### 12.2. Code test hai HTTP requests với barrier

Đoạn sau là **method bổ sung vào class integration test** mục 8. Nó dùng **WebClient** thô để thu body của cả response thành công và GraphQL errors. Phần code cần import các lớp Java/Jackson/HTTP tương ứng.

~~~java
import java.time.Duration;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

record MutationOutcome(boolean success, String errorCode) {}

private MutationOutcome reserveRaw(String id, int quantity) {
    JsonNode json = WebClient.create(
            "http://localhost:" + port + "/graphql"
        )
        .post()
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(Map.of(
            "query", RESERVE,
            "variables", Map.of(
                "input", Map.of(
                    "orderId", id,
                    "sku", sku,
                    "quantity", quantity
                )
            )
        ))
        .exchangeToMono(response ->
            response.bodyToMono(JsonNode.class)
        )
        .block(Duration.ofSeconds(10)); // JUnit worker thread.

    if (json == null) {
        throw new IllegalStateException("No GraphQL response");
    }

    JsonNode receipt = json.path("data").path("reserveStock");
    if (receipt.isObject()) {
        return new MutationOutcome(true, null);
    }

    JsonNode errors = json.path("errors");
    if (!errors.isArray() || errors.isEmpty()) {
        throw new AssertionError("Expected GraphQL errors");
    }
    return new MutationOutcome(
        false,
        errors.get(0).path("extensions")
            .path("code").asText()
    );
}

@Test
void twoDifferentOrdersCannotReserveTheLastUnit()
        throws Exception {
    jdbc.update(
        "UPDATE stock SET available = 1 WHERE sku = ?",
        sku
    );

    ExecutorService pool = Executors.newFixedThreadPool(2);
    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    String orderA = "ORD-A-" + UUID.randomUUID();
    String orderB = "ORD-B-" + UUID.randomUUID();

    Callable<MutationOutcome> a = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Barrier timed out");
        }
        return reserveRaw(orderA, 1);
    };
    Callable<MutationOutcome> b = () -> {
        ready.countDown();
        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Barrier timed out");
        }
        return reserveRaw(orderB, 1);
    };

    try {
        Future<MutationOutcome> fa = pool.submit(a);
        Future<MutationOutcome> fb = pool.submit(b);
        assertTrue(ready.await(5, TimeUnit.SECONDS));
        start.countDown();

        MutationOutcome ra = fa.get(15, TimeUnit.SECONDS);
        MutationOutcome rb = fb.get(15, TimeUnit.SECONDS);

        int successCount =
            (ra.success() ? 1 : 0) +
            (rb.success() ? 1 : 0);
        assertEquals(1, successCount);

        MutationOutcome rejected =
            ra.success() ? rb : ra;
        assertEquals("OUT_OF_STOCK", rejected.errorCode());

        assertEquals(0, available());
        Integer rows = jdbc.queryForObject(
            "SELECT count(*) FROM reservations WHERE sku = ?",
            Integer.class, sku
        );
        assertEquals(1, rows);
    } finally {
        start.countDown();
        pool.shutdownNow();
        pool.awaitTermination(5, TimeUnit.SECONDS);
        // @AfterEach dọn các row theo SKU sau khi workers kết thúc.
    }
}
~~~

**Hai điểm quan trọng về bằng chứng:**

1. Barrier bảo đảm hai tasks đã sẵn sàng trước khi cùng bắt đầu request, nhưng **chưa bảo đảm đúng hai transaction bị overlap tại câu UPDATE**. Muốn test lịch lock cụ thể, cần thêm hook tại transaction/query boundary hoặc PostgreSQL lock instrumentation.
2. Nếu một worker bị treo và không kết thúc sau deadline, không được tiếp tục cleanup database đang bị worker sử dụng mà không xét race; nên hủy môi trường test riêng hoặc kiểm soát lifecycle chặt hơn. Trong thực hành CI, lỗi timeout/hang phải làm suite fail, không được giấu nó.

### 12.3. Hai request cùng orderId nhưng cùng payload

Một scenario concurrency khác:

~~~text
Before: available=3, chưa có reservation ORD-DUP
When:  hai HTTP mutations đồng thời với ORD-DUP, SKU, quantity=2
Then:  cả hai có thể nhận cùng một ReservationPayload thành công
       chỉ một reservation được commit
       available=1, version chỉ tăng một lần
~~~

Vì **UNIQUE(order_id)**, hai transaction không thể cùng commit hai rows trùng orderId. Tuy vậy, test phải xác minh cả **reservationId** (không chỉ count=1) và số stock thực sự đã giảm. Nếu một request có payload khác, kết quả được xác định theo **IDEMPOTENCY_CONFLICT** contract.

**Không** xử lý duplicate bằng cách chỉ SELECT trước khi INSERT, vì cả hai concurrent requests có thể SELECT thấy chưa có rồi cùng INSERT. Unique constraint/transaction là lớp bảo vệ thực.

### 12.4. Hai root mutation fields trong một document không phải một atomic transaction

Xét:

~~~graphql
mutation {
  first: reserveStock(
    input: {
      orderId: "ORD-A",
      sku: "SKU-42",
      quantity: 1
    }
  ) { orderId }

  second: reserveStock(
    input: {
      orderId: "ORD-B",
      sku: "SKU-42",
      quantity: 100
    }
  ) { orderId }
}
~~~

GraphQL execution xử lý các root mutation fields theo thứ tự serial, nhưng **mỗi lần gọi @Transactional service** thường có ranh giới transaction của riêng nó. Có thể xảy ra:

1. Field **first** commit PostgreSQL thành công.
2. Field **second** thất bại do không đủ hàng.
3. Response có data/errors theo nullability, nhưng thay đổi của **first** **không tự động rollback** chỉ vì field **second** lỗi.

Nếu sản phẩm cần một lệnh business atomic thực hiện nhiều hành động, hãy thiết kế **một mutation** điều phối toàn bộ hành động trong một transaction phù hợp, thay vì dựa vào việc client gửi hai top-level fields trong cùng một operation.

### 12.5. Non-null ở mutation root còn ảnh hưởng dữ liệu lỗi

Trong schema hiện tại, **reserveStock: ReservationPayload!**. Nếu một root field lỗi, null bubbling có thể làm **data:null** và client không thấy giá trị của root field khác dù nó đã commit. Đây là lý do rất nguy hiểm nếu client chỉ nhìn response **data:null** rồi cho rằng **không có bất kỳ side effect nào**.

Test phải phân biệt **GraphQL presentation semantics** và **transaction outcome**. Khi contract cần nhiều kết quả độc lập, xem xét nullable mutation fields hoặc thiết kế result objects rõ ràng; nhưng dù schema có thay đổi, việc rollback cần được quyết định ở tầng transaction thực.

## 13. Security: authentication HTTP và authorization theo field

### 13.1. HTTP filter có thể chặn trước GraphQL execution

Khi Spring Security được bật, request tới **/graphql** có thể nhận:

- **401** khi thiếu hoặc sai authentication, tùy security entry point.
- **403** khi được xác thực nhưng không có quyền, tùy cấu hình.
- GraphQL **errors** khi request qua HTTP security nhưng một field resolver/service kiểm tra authorization và từ chối ở GraphQL layer.

Không được mặc định mọi lỗi permission đều ở **errors[0]**. Nếu filter chain từ chối trước khi GraphQL engine nhận request, response có thể không chứa một GraphQL execution result.

### 13.2. Field-level security là quan trọng với selection set

Giả sử Stock có trường:

~~~graphql
type Stock {
  sku: ID!
  available: Int!
  version: Int!
  supplierCost: Float
}
~~~

Client bình thường được đọc **available** nhưng không được đọc **supplierCost**. Chỉ bảo vệ root **Query.stock** không đủ nếu cả hai nhóm client cùng được gọi root query. Cần bảo vệ **supplierCost resolver** hoặc chính sách dữ liệu ở service.

Test có thể gửi cùng query bằng hai roles:

~~~graphql
query {
  stock(sku: "SKU-42") {
    sku
    available
    supplierCost
  }
}
~~~

Expected:

- User đủ quyền: **supplierCost** theo dữ liệu và policy.
- User thiếu quyền: GraphQL error/nullable field hoặc HTTP rejection theo hợp đồng; **không lộ giá trị supplierCost**.
- User thuộc tenant khác: không đọc được stock/quan hệ của tenant A bằng cách đổi **sku** hoặc nested field.

Không bật tắt security chỉ để giúp integration test trả 200 rồi báo test authorization đạt. Dùng test JWT hoặc authenticated principal được Spring Security hỗ trợ, và đưa role/tenant identity từ nguồn đáng tin cậy.

### 13.3. Không nhầm field masking với row-level authorization

Một ứng dụng có thể mask **supplierCost** mà vẫn vô tình trả một reservation của tenant khác trong **reservationsBySku**. Authorization phải được áp dụng vào **tập row được query**, không chỉ serializer hoặc field resolver.

Với multi-tenant GraphQL, test ít nhất:

- Tenant A chỉ thấy rows của A.
- Tenant B không thấy rows của A dù đoán được SKU/ID.
- Nested selections và DataLoader không dùng cache của request khác gây rò dữ liệu.
- Mutations không ghi vào entity thuộc tenant khác.

Nếu DataLoader hoặc Redis cache dùng key chỉ bằng SKU, trong khi SKU có thể trùng giữa tenants, cần đưa tenant identity vào key hoặc thiết kế rõ global uniqueness.

### 13.4. Query complexity cũng là một phần security

Một client có thể tạo query rất sâu, nhiều aliases hoặc lặp selection để tăng số resolver calls. Không nhất thiết là tấn công cố ý: một GraphQL query do frontend tạo sai cũng có thể làm cạn DB connection pool.

Test nên bao gồm:

1. Query vừa dưới giới hạn depth/complexity → được thực thi đúng.
2. Query vượt giới hạn → bị từ chối với error/transport status đã định nghĩa.
3. Không có database side effect với query bị từ chối ở validation phase.
4. Một query hợp lệ nhưng tốn dữ liệu vẫn bị pagination/authorization kiểm soát.

**Không** mặc định GraphQL engine tự bật query cost limits trong mọi Spring Boot version. Cấu hình instrumentation/limits phải được kiểm chứng trong môi trường thật.

## 14. Mutation, external API và Kafka: kiểm tra đúng ranh giới tích hợp

### 14.1. Mutation hoàn tất không đồng nghĩa mọi hệ thống bên ngoài đồng bộ

Giả sử Inventory mutation giữ hàng rồi Order Service cần được thông báo:

~~~text
GraphQL reserveStock
    → Spring @Transactional ReservationCommandService
      → PostgreSQL UPDATE stock
      → PostgreSQL INSERT reservation
      → PostgreSQL INSERT outbox_event
    → COMMIT
    → Outbox publisher
    → Kafka reservation.confirmed
    → Order consumer cập nhật order status
~~~

Khi HTTP GraphQL trả payload **RESERVED**, đó là bằng chứng cho điều gì? Theo contract phải định nghĩa rõ:

- DB reservation đã commit.
- Outbox event đã được ghi trong transaction nếu đó là một phần business contract.
- Có hoặc chưa có bảo đảm event đã được publish lên Kafka.
- Order Service đã xử lý event hay vẫn đang ở trạng thái eventual consistency.

Một **HttpGraphQlTester** với PostgreSQL thật nhưng **không có Kafka broker/consumer** chỉ kiểm tra DB và GraphQL boundary. Không được tuyên bố đã kiểm tra delivery giữa hai service.

### 14.2. Ví dụ mutation trả response trong khi event đang chờ

~~~json
{
  "data": {
    "reserveStock": {
      "reservationId": "d95f97fd-e173-46a4-9714-35bc26001c21",
      "orderId": "ORD-IT-1",
      "sku": "SKU-42",
      "quantity": 2,
      "status": "RESERVED"
    }
  }
}
~~~

Đây là một ví dụ JSON. Status **RESERVED** trong database có thể hợp lệ ngay cả khi Order Service chưa chuyển order sang **READY**. Nếu client yêu cầu state bên Order Service, một API/query khác hoặc một subscription/event channel phải phản ánh rõ trạng thái đồng bộ đến đâu.

### 14.3. GraphQL error khi downstream thất bại và side effects đã commit

Một anti-pattern:

~~~text
reserveStock:
  commit PostgreSQL reservation
  gọi synchronous HTTP sang Order Service
  Order Service timeout
  throw GraphQL error ORDER_UNAVAILABLE
~~~

Client thấy GraphQL errors và không có payload, rồi retry. Nhưng database có thể **đã commit** trước khi lỗi xảy ra. Nếu mutation không idempotent, stock có thể bị trừ lần hai.

Cách thiết kế an toàn hơn tùy hợp đồng:

1. Giữ **transaction boundary** ở PostgreSQL cho stock/reservation/outbox.
2. Dùng **idempotency key** để retry không tạo side effect trùng.
3. Định nghĩa response của mutation là “đã nhận/đã commit” hay “toàn bộ downstream đã hoàn tất”.
4. Với workflow bất đồng bộ, dùng trạng thái tiến trình và event/outbox; client có thể query status sau.
5. Khi outcome không chắc chắn, không trả một thông điệp gây hiểu lầm rằng “chưa có gì xảy ra”.

**GraphQL errors không phải transaction coordinator.** Thêm một error vào response không thể rollback một commit đã xảy ra.

### 14.4. Integration test với Kafka thực cần nhiều loại assertion

Một scenario mở rộng:

~~~gherkin
Scenario: GraphQL reservation dẫn đến order update qua Kafka
  Given stock SKU-IT có available = 3
  And order ORD-IT chưa có reservation
  And Kafka topic/test consumer được cô lập
  When GraphQL mutation reserveStock quantity = 2 thành công
  Then GraphQL response có một reservationId
  And PostgreSQL stock available = 1
  And PostgreSQL có đúng một reservation và outbox event
  And outbox publisher phát event lên Kafka thật
  And Order consumer xử lý event đến trạng thái được yêu cầu
~~~

Các bằng chứng tách biệt:

- **GraphQL schema:** mutation/field/variable/response đúng.
- **Inventory DB:** transaction commit, constraints, idempotency đúng.
- **Outbox:** event record được tạo cùng transaction.
- **Kafka:** broker đã nhận event, consumer/test observer có tín hiệu phù hợp.
- **Order DB:** state của hệ thống đích đã thay đổi đúng.

Với asynchronous consumer, dùng polling có timeout hữu hạn và chỉ xác nhận “đã xử lý đầy đủ” khi có tín hiệu hoặc trạng thái phù hợp. Không đặt **Thread.sleep(5000)** cố định rồi assert một row: CI có thể quá nhanh hoặc quá chậm. Không lấy Kafka record được publish làm bằng chứng consumer đã xử lý.

### 14.5. Test replay/duplicate events

Nếu event có **eventId**:

~~~json
{
  "eventId": "EVT-IT-1",
  "reservationId": "d95f97fd-e173-46a4-9714-35bc26001c21",
  "orderId": "ORD-IT-1",
  "quantity": 2
}
~~~

thì consumer cần policy idempotency khi event bị redeliver. Một test có thể publish **cùng eventId hai lần**, chờ cả hai lần được xử lý hoặc bỏ qua, rồi kiểm tra state không đổi lần hai.

**Không suy ra exactly-once side effects chỉ từ việc dùng Kafka transactions hoặc cùng một consumer group.** Atomicity giữa Kafka offsets và DB downstream cần được thiết kế đúng; inbox/dedup và transaction trong DB đích thường là thành phần cần kiểm tra.

## 15. Schema evolution và GraphQL contract testing

### 15.1. Vì sao thay đổi schema có thể phá client cũ?

Một client lưu query:

~~~graphql
query {
  stock(sku: "SKU-42") {
    sku
    available
  }
}
~~~

Nếu server xóa hoặc đổi tên field **available**, query của client cũ thất bại ở validation, ngay cả khi database và application service vẫn hoạt động tốt.

Thay đổi có nguy cơ phá tương thích:

- Xóa field/type đang dùng hoặc đổi tên không qua deprecation/cutover.
- Đổi **Stock** từ nullable sang non-null hoặc ngược lại theo cách làm đổi error bubbling mà client phụ thuộc.
- Biến argument trước đây tùy chọn thành bắt buộc.
- Thay kiểu scalar, enum values hoặc input object fields.
- Bỏ quyền truy cập field mà client đang dùng mà không cập nhật contract.
- Đổi format/error code của **extensions** đã được client dùng để xử lý UI/retry.

GraphQL thường khuyến khích **additive schema evolution** và **@deprecated**, nhưng thêm field hoặc enum value vẫn có thể tác động đến client code theo cách codegen/handling hiện tại. Cần contract tests cho những queries và mutations thực sự được client sử dụng.

### 15.2. Một phép thử tương thích có thể chạy như thế nào?

1. Lưu một tập **GraphQL documents đại diện** từ web/mobile/service clients trong test resources của dự án.
2. Với schema mới, validate những documents đó vẫn hợp lệ, bao gồm variables bắt buộc và selection sets.
3. Thực thi một số documents quan trọng với fixture thật hoặc stub được kiểm soát.
4. Kiểm tra **nullability/data/error codes** mà client dựa vào.
5. Khi đổi input/mutation hoặc business transaction, chạy integration tests với database thật.
6. Nếu đang rolling deploy client/server, thử **client cũ ↔ server mới** và **client mới ↔ server cũ** theo version compatibility được cam kết.

**Schema validation pass** chưa chứng minh resolver hoạt động đúng với dữ liệu thật; nó chỉ chứng minh operation hợp lệ theo kiểu và tên field. Cần thêm các test thông qua service/DB cho những đường quan trọng.

### 15.3. Không snapshot introspection là phép kiểm tra duy nhất

GraphQL introspection có thể trả schema metadata, nhưng một snapshot schema lớn thường gây nhiều khác biệt không liên quan khi nâng thư viện/scalar descriptions/directives. Nó cũng **không chứng minh transaction, error mapping hoặc authorization**.

Nên kết hợp:

- Schema diff theo mức breaking change của contract.
- Bộ persisted/client documents được validate.
- JUnit integration tests cho queries/mutations/error responses.
- Security tests cho fields/tenants.
- Performance tests cho DataLoader/query complexity ở workload phù hợp.

### 15.4. GraphQL over HTTP và persisted queries

Một hệ thống có thể dùng **persisted queries** (document được định danh bằng hash hoặc mapping do client/server hỗ trợ). Khi đó contract test phải kiểm tra:

- Client và server thống nhất hash/document.
- Cache/bộ lưu persisted queries có lifecycle phù hợp.
- Request không có query body nhưng có persisted ID được xử lý theo protocol triển khai.
- Query bị cấm hoặc hash lạ được từ chối an toàn.
- Mutation không bị thực thi hai lần vì client retry một persisted request có side effects.

Không mặc định Spring GraphQL tự hỗ trợ một giao thức persisted query cụ thể chỉ vì API dùng GraphQL. Phải xác nhận implementation và cấu hình project.

## 16. Fixture, transaction và Spring TestContext

### 16.1. Fixture phải mô tả trạng thái nghiệp vụ trước mỗi GraphQL operation

Ví dụ:

| Given | When | Then |
|---|---|---|
| SKU-A available=3, chưa có ORD-A | reserveStock ORD-A qty=2 | Stock=1; một reservation |
| SKU-A available=3 | reserveStock qty=0 | INVALID_QUANTITY, không ghi DB |
| SKU-A available=3 | reserveStock qty=4 | OUT_OF_STOCK, rollback marker |
| ORD-A đã được giữ qty=2 | Retry ORD-A qty=2 | Cùng reservationId, available giữ 1 |
| ORD-A đã được giữ qty=2 | Retry ORD-A qty=1 | IDEMPOTENCY_CONFLICT, state không đổi |
| SKU-A không tồn tại | query stock | data.stock=null, không errors |
| Supplier service fail | query có supplierNote | Partial data và SUPPLIER_UNAVAILABLE |
| Schema không có field | Query field sai tên | Request validation errors, không chạy resolver |

Nên đặt **sku/orderId UUID suffix riêng theo test**, như ở mục 8. Khi cleanup, xóa reservation trước stock vì foreign key. Nếu cùng container phục vụ nhiều test classes, không dùng **TRUNCATE** chung trong các suites có thể chạy song song.

### 16.2. Cache ApplicationContext khác DB fixture

**Spring TestContext cache** có thể dùng lại **ApplicationContext** khi các test classes có cấu hình tương đương. Việc context được dùng lại:

- Không có nghĩa PostgreSQL được reset.
- Không tự xóa reservations hoặc Kafka messages.
- Có thể gây lỗi nếu connection details vẫn trỏ tới container đã dừng ở class trước.

Nếu dùng **@Container static** theo test class, cần đồng bộ **container lifecycle** với context cache. Có thể dùng container chung theo scope phù hợp, context isolation khi cần hoặc lifecycle chiến lược khác. **@DirtiesContext** chỉ evict context và có chi phí khởi động, **không** thay thế cleanup dữ liệu.

### 16.3. Transaction rollback trong test không tự rollback server RANDOM_PORT

Nếu JUnit method gắn **@Transactional** rồi seed một row chưa commit, server RANDOM_PORT xử lý HTTP GraphQL ở transaction khác có thể không thấy row đó. Nếu mutation đã commit trên server, rollback transaction JUnit cũng **không tự đảo lại** commit bên server.

Đây là nguyên nhân thường gặp khi:

~~~text
@DataJpaTest đọc được fixture
nhưng @SpringBootTest(RANDOM_PORT) query stock trả null
~~~

Sự khác biệt có thể ở **transaction visibility và fixture setup**, không phải GraphQL schema. Hãy tạo Given có commit hoàn tất trước request khi cần, hoặc chọn kiểu test in-process cùng transaction có chủ đích và ghi rõ scope.

### 16.4. Đừng cleanup trước khi consumer bất đồng bộ xong

Nếu mutation phát Kafka event và test xóa stock/reservation ngay sau HTTP response, consumer có thể vẫn đang xử lý và thất bại vì FK/row không còn tồn tại. Hãy:

1. Đợi những side effects asynchronous thuộc scenario đạt trạng thái đã định.
2. Kiểm tra đúng số message đã xử lý/được bỏ qua.
3. Dọn outbox/inbox, reservations, stock theo thứ tự FK và ownership.
4. Đảm bảo consumer/topic/group dùng namespace riêng khi suite chạy parallel.

Trong test không có Kafka, không nên gọi cleanup trì hoãn giả tạo; chỉ dọn những tài nguyên thực sự do test tạo.

## 17. Lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
|---|---|---|
| HTTP 200 nhưng **errors** có dữ liệu | Resolver hoặc field con thất bại | Kiểm tra path, extensions.code, stack trace nội bộ |
| HTTP 400 trước resolver | Parse/validation/coercion hoặc policy transport | Kiểm tra media type, body errors, biến bắt buộc |
| **data.stock=null** không errors | Query nullable không tìm thấy row | Kiểm tra SKU/fixture và schema nullable |
| **data:null** khi một field non-null lỗi | Non-null bubbling lên root | Kiểm tra dấu ! và error.path |
| Query đúng nhưng không gọi DB | Test slice mock hoặc cache hiện hữu | Kiểm tra setup GraphQlTester và dependency thật |
| Query lấy 100 rows nhưng DB chạy 101 queries | N+1 field resolver | Query counter, DataLoader/BatchMapping |
| Missing variable không bị service bắt | Coercion xảy ra trước resolver | Test request error thay vì business exception |
| Error code không như mong đợi | Advice không được nạp hoặc exception khác loại | Xem @GraphQlExceptionHandler và nested cause |
| Mutation trả error nhưng DB đã đổi | Commit trước downstream error | Kiểm tra transaction boundary, idempotency, outbox |
| Retry tạo hai reservations | Thiếu UNIQUE hoặc key sai | DB schema, hai requests, payload fingerprint |
| Hai orders cùng giữ hàng cuối | Read-check-write không atomic | Conditional UPDATE/locks/transaction concurrency test |
| GraphQL error message lộ SQL | Handler gửi exception kỹ thuật | Định nghĩa safe message/code, logs nội bộ |
| Test GraphQL chạy riêng xanh, suite connection refused | Spring context cache vs Testcontainers lifecycle | Kiểm tra JDBC URL/container và context reuse |
| Mutation lỗi 403 trước coercion test | Spring Security filter chặn | Gửi auth/roles đúng trước khi test validation |
| DataLoader trả dữ liệu tenant khác | Cache key/scope không gồm tenant | Bảo vệ row-level authorization và per-request cache |
| Kafka event đã publish nhưng Order chưa đổi | Consumer bất đồng bộ/chưa xử lý | Poll state thật và ack/inbox/consumer logs |

**Một GraphQL integration test tốt không biến tất cả lỗi thành “500”.** Nó xác định request đã đi qua những tầng nào, GraphQL result có được tạo hay chưa, lỗi gắn với field nào và database đã commit/rollback gì.

## 18. Thiết kế suite GraphQL cho CI

### 18.1. Phân tầng test để cân bằng tốc độ và độ tin cậy

| Suite | Thời điểm chạy | Công cụ minh họa | Mục đích |
|---|---|---|---|
| **Domain/unit** | Mỗi commit/PR | JUnit/Mockito | Rule quantity, mapping, policy thuần |
| **GraphQL schema/slice** | Mỗi PR | @GraphQlTest + GraphQlTester | SDL, field mapping, variable coercion, resolver errors |
| **Database integration** | Mỗi PR có persistence quan trọng | Spring TestContext + PostgreSQL Testcontainers | Transaction, UNIQUE/FK/CHECK, SQL query |
| **GraphQL HTTP integration** | Mỗi PR hoặc gate build | RANDOM_PORT + HttpGraphQlTester + PostgreSQL | Wire response, query/mutation/error, DB state |
| **Security & contract** | Mỗi thay đổi auth/schema | JWT test + client documents | Tenant/field authorization và backwards compatibility |
| **Concurrency integration** | Theo gate phù hợp | Hai HTTP clients + barrier + PostgreSQL | Retry đồng thời, oversell, transaction outcome |
| **Messaging integration** | Những luồng async quan trọng | Kafka + PostgreSQL Testcontainers | Outbox, consumer, replay, eventual consistency |
| **Resilience/performance** | Trước release hoặc môi trường riêng | Fault injection + profiling/load tool | Timeout, p95/p99, connection pool, gateway/failover |

**Không nhất thiết dựng toàn bộ hệ thống cho mỗi test field mapping.** Có thể dùng @GraphQlTest cho nhanh, nhưng các đường ảnh hưởng tồn kho hoặc đơn hàng cần một số integration tests đi qua database thật.

### 18.2. Gradle/JUnit cần chạy đúng task

Một project có thể đặt các tests trong:

~~~text
src/test/java/
  .../InventoryGraphQlSliceTest.java

src/integrationTest/java/
  .../InventoryGraphQlHttpIT.java
  .../ReservationConcurrencyIT.java
~~~

**src/integrationTest/java** chỉ có ý nghĩa với Gradle khi source set/JVM Test Suite và task tương ứng đã được cấu hình. Ví dụ CI có thể chạy:

~~~bash
./gradlew test integrationTest
~~~

Đây là **lệnh tham khảo**, không khẳng định project nào cũng có task integrationTest. Nếu build chỉ có **test**, cần đặt tests trong source set đó hoặc cấu hình task riêng. CI phải fail khi assertions không đạt, không bật ignoreFailures cho gate quan trọng.

### 18.3. Quản lý dependency và versions

Các dependency thường cần cho ví dụ:

| Thành phần | Mục đích |
|---|---|
| **spring-boot-starter-graphql** | GraphQL execution và Spring GraphQL integration |
| **spring-graphql-test** | GraphQlTester, HttpGraphQlTester |
| **spring-boot-starter-jdbc** | JdbcTemplate, DataSource/transaction |
| **spring-boot-starter-web** hoặc web transport phù hợp | HTTP endpoint |
| **spring-webflux** hoặc starter client phù hợp | WebClient dùng cho HttpGraphQlTester test |
| **spring-boot-starter-test** | JUnit Jupiter, Spring Test, assertions |
| **testcontainers-junit-jupiter** | JUnit lifecycle cho containers |
| **testcontainers-postgresql** | PostgreSQL container |
| **org.postgresql:postgresql** | JDBC driver |
| **Flyway/Liquibase** | Schema migration khi project dùng |

Tên artifact/group ID chính xác có thể khác theo BOM major version Testcontainers và Gradle dependency management. Chọn bộ version được Spring Boot/JDK hỗ trợ; đừng sao chép một danh sách phiên bản không được kiểm chứng vào project.

### 18.4. Đảm bảo fixture không làm CI flaky

Trước khi chạy một test HTTP GraphQL:

1. Container PostgreSQL đã sẵn sàng và migration đã chạy xong.
2. Fixture **SKU/orderId** là duy nhất, không trùng giữa parallel workers.
3. Mọi INSERT Given đã commit để HTTP server nhìn thấy.
4. Không có test method khác xóa/truncate cùng rows đang được sử dụng.
5. Các consumers/async tasks thuộc scenario đã hoàn tất trước cleanup.
6. Timeout của HTTP/SQL/concurrent worker có giới hạn hợp lý.
7. Test không phụ thuộc thứ tự execution của JUnit test classes.

Khi test cần tạo interleaving, dùng **barrier/latch ở test harness**, không cài **Thread.sleep** tùy ý trong production resolver. Sau failure, giải phóng worker trong finally và giữ log/trace đủ chẩn đoán.

### 18.5. Observability giúp chẩn đoán GraphQL error tốt hơn

Với mỗi request, có thể ghi:

- **Operation name** và một định danh query/document đã sanitize, thay vì log toàn bộ input nhạy cảm.
- Correlation/request ID, principal/tenant ID an toàn.
- Field resolver/error path, error code và classification.
- Timing, số SQL queries và connection pool utilization theo operation.
- Outbox event ID, Kafka publish/consumer lag khi có messaging.
- GraphQL **data:null** do non-null bubbling hay lỗi request không có data.

Không log secrets hoặc variables chứa dữ liệu cá nhân chỉ vì GraphQL query đi qua một endpoint chung.

Trong CI, lưu **JUnit XML/test reports**, Spring/GraphQL logs có liên quan và container logs khi failure. Khi lỗi xảy ra ở test concurrency, ghi nhận thread/transaction ID hoặc marker đủ để xác định thứ tự lệnh, không chỉ một thông điệp “expected 1 but was 2”.

### 18.6. Performance của GraphQL không thể chỉ dựa vào một JUnit timeout

Một test correctness có thể đặt timeout hữu hạn để tránh treo, nhưng không nên assert “mọi query phải hoàn tất dưới 30ms” trên shared CI runner. Latency bị ảnh hưởng bởi Docker startup, CPU contention, DB cold cache, network scheduling và GC.

Với performance, xây workload riêng:

~~~text
Dataset: 100k reservations, 10k SKUs
Queries: danh sách 20/100 rows, có nested fields
Concurrency: 20/100 clients theo profile
Metrics: p50/p95/p99, DB query count, connection pool,
         GraphQL resolver count, error rate, GC
~~~

Các số trên chỉ là **workload minh họa**, không phải SLA phổ quát. Nếu mục tiêu là kiểm tra N+1, ưu tiên số SQL query và batching evidence; nếu mục tiêu là API throughput, cần thử nghiệm môi trường kiểm soát và traffic mix đại diện.

## 19. Bài tập thực hành

### Bài tập A — Phân biệt GraphQL data và errors

Cho schema:

~~~graphql
type Query {
  order(id: ID!): Order
}

type Order {
  id: ID!
  status: String!
  trackingUrl: String
}
~~~

Resolver **trackingUrl** gọi một carrier API đang timeout. Hãy thiết kế ba test:

1. Query chỉ yêu cầu **id,status**: không cần gọi carrier API; không errors.
2. Query yêu cầu **id,status,trackingUrl**: trackingUrl=null, data còn id/status, errors có path **["order","trackingUrl"]**.
3. Nếu schema đổi **trackingUrl: String!**, dự đoán cách null bubbling ảnh hưởng **data.order**.

**Tiêu chí đạt:** Không coi HTTP 200 là chứng minh operation không có lỗi; phải kiểm tra cả **data** và **errors**.

### Bài tập B — Query variables và schema validation

Cho:

~~~graphql
query Find($sku: ID!) {
  stock(sku: $sku) {
    sku available
  }
}
~~~

Hãy viết case matrix cho:

- SKU hợp lệ có row.
- SKU hợp lệ không có row.
- Thiếu variable sku.
- sku=null.
- Truyền quantity kiểu chuỗi thay vì Int trong một mutation.
- Chọn field không tồn tại.
- Query dùng alias **current: stock(...)** và kiểm tra error path tương ứng.

Trong mỗi case, chỉ ra lỗi xảy ra ở **parser, validation, coercion, resolver hay database**. Nhớ rằng **GraphQL ID!** không tự định nghĩa SKU phải là UUID.

### Bài tập C — Mutation và transaction rollback

Given stock available=3, chưa có orderId ORD-IT. When:

~~~graphql
mutation {
  reserveStock(input: {
    orderId: "ORD-IT",
    sku: "SKU-IT",
    quantity: 5
  }) {
    reservationId status
  }
}
~~~

Thiết kế một full integration test dùng PostgreSQL Testcontainers. Yêu cầu assert:

1. Có GraphQL error **OUT_OF_STOCK** theo contract.
2. **data** được xử lý theo non-null semantics của mutation field.
3. PostgreSQL available giữ 3, version không tăng.
4. Không có reservation marker nào được commit.
5. Không có outbox event đã commit nếu ứng dụng có transactional outbox.

Giải thích vì sao assert lỗi exception trong service nhưng không đọc lại DB là chưa đủ.

### Bài tập D — Retry cùng orderId, payload trùng và payload khác

Given stock available=3.

~~~text
Call 1: orderId=ORD-A, sku=SKU-A, quantity=2
Call 2: orderId=ORD-A, sku=SKU-A, quantity=2
Call 3: orderId=ORD-A, sku=SKU-A, quantity=1
~~~

Hãy xác định:

- Query/mutation result từng lần.
- Số reservations cuối.
- Stock available/version cuối.
- Cách UNIQUE constraint, transaction và idempotency conflict phối hợp.
- Vì sao không nên lưu duy nhất một khóa Redis "processed:ORD-A" để thay DB constraint.

Mở rộng: chạy Call 1 và Call 2 **đồng thời** qua hai GraphQL HTTP clients và chứng minh chỉ một side effect.

### Bài tập E — Hai root mutation fields có atomic không?

Client gửi:

~~~graphql
mutation {
  a: reserveStock(
    input: {orderId:"A",sku:"SKU-1",quantity:1}
  ) { orderId }

  b: reserveStock(
    input: {orderId:"B",sku:"SKU-1",quantity:999}
  ) { orderId }
}
~~~

Hãy:

1. Phân biệt serial execution của root mutation fields và transaction boundaries của **@Transactional**.
2. Dự đoán database state nếu a commit, b thất bại.
3. Giải thích vì sao GraphQL response **data:null** có thể không chứng minh chưa có side effect.
4. Thiết kế một mutation khác nếu business yêu cầu atomicity cho cả a và b.

### Bài tập F — Phát hiện N+1

Một query trả 100 orders và nested **customer** field. Server hiện chạy 101 SQL queries. Hãy thiết kế:

- Schema mở rộng và selection set.
- Một test fixture chứa nhiều orders với một số customers trùng và khác nhau.
- Cách quan sát số SQL trước/sau khi dùng DataLoader/@BatchMapping.
- Cách batch query với IN parameters và map kết quả đúng source order.
- Vì sao có **@BatchMapping** nhưng bên trong vẫn loop query từng row chưa giải quyết N+1.

### Bài tập G — Authorization ở nested field

GraphQL Query.stock cho phép user bình thường xem **available** nhưng chỉ role **SUPPLY_MANAGER** được xem **supplierCost**.

Hãy thiết kế security tests:

- Request không xác thực.
- User đã xác thực nhưng thiếu role.
- User có role phù hợp.
- User tenant B đoán SKU của tenant A.
- Query không yêu cầu supplierCost.

Với mỗi case, chỉ ra lỗi có thể nằm ở HTTP filter hay GraphQL field resolver, response cần assert gì và làm sao bảo đảm không lộ thông tin nhạy cảm qua error message.

### Bài tập H — GraphQL + Kafka outbox

Inventory mutation commit reservation và outbox; publisher đưa event sang Kafka; Order consumer cập nhật order status. Hãy thiết kế Given–When–Then kiểm chứng:

- GraphQL payload chính xác.
- DB commit reservation/stock/outbox atomic.
- Event được phát và consumer xử lý.
- Retry cùng orderId không tạo outbox/event nghiệp vụ trùng ngoài policy.
- Replay cùng eventId không làm Order cập nhật hai lần.

Chỉ rõ khi nào cần PostgreSQL Testcontainers, Kafka Testcontainers, HTTP client thật và polling có timeout hữu hạn. Không gọi một test có broker mock là bằng chứng đã chạy Kafka network thật.

## 20. Checklist review GraphQL integration test

- [ ] Phân biệt query, mutation, schema SDL, argument, variable, field resolver và HTTP transport.
- [ ] Query document được kiểm tra đúng field, selection set, alias và variables.
- [ ] Test GraphQL result có **data** và **errors** đúng; không chỉ assert HTTP status 200.
- [ ] Khi không có lỗi, không buộc server phải trả **errors:[]** nếu contract không yêu cầu.
- [ ] Request errors (parse/validation/coercion) được phân biệt với execution errors tại resolver.
- [ ] GraphQL **ID** không bị nhầm với một UUID validator mặc định.
- [ ] Missing/null/non-null arguments và sai kiểu scalar có test riêng.
- [ ] Các field nullable/non-null, list element nullability và error bubbling được kiểm tra đúng.
- [ ] Error path có tên field, alias và list index theo execution result; không gắn cứng location không cần thiết.
- [ ] Error **extensions.code** chỉ được assert khi ứng dụng đã định nghĩa/mapping rõ.
- [ ] Error messages không lộ SQL, stack traces, secrets hoặc chi tiết hệ thống nội bộ.
- [ ] Query không tìm thấy row trả null hay error đúng theo schema contract.
- [ ] Query list không có dữ liệu trả [] nếu được khai báo **[T!]!**.
- [ ] Mutation thành công được đọc lại qua database thật; không chỉ xác minh payload response.
- [ ] Mutation lỗi đã rollback đủ stock/reservation/outbox theo transaction boundary.
- [ ] UNIQUE business key và payload comparison bảo vệ idempotency; retry không giảm stock hai lần.
- [ ] Hai requests đồng thời có test barrier/hook, timeout và assert database state cuối.
- [ ] Không suy diễn hai root mutation fields serial đồng nghĩa một DB transaction chung.
- [ ] Full integration test dùng PostgreSQL Testcontainers và JDBC/ORM thật, không mock service/repository đường mục tiêu.
- [ ] @GraphQlTest được dùng cho schema/resolver slice, không tuyên bố đã kiểm tra DB thực khi service mock.
- [ ] HttpGraphQlTester hoặc HTTP client thật được dùng khi mục tiêu gồm protocol/wire contract.
- [ ] Lỗi HTTP status được assert theo media type/GraphQL-over-HTTP contract đã thương lượng.
- [ ] Với Spring Security, authentication/authorization và field/tenant access được kiểm tra đầy đủ.
- [ ] Query complexity/depth, pagination, DataLoader batching và N+1 được đánh giá theo workload.
- [ ] DataLoader không làm lộ dữ liệu giữa tenants hoặc requests qua cache scope sai.
- [ ] Nếu có Kafka, outbox/consumer/replay và eventual consistency được kiểm tra bằng broker thật khi cần.
- [ ] GraphQL schema evolution có test queries/mutations thực của client cũ theo compatibility policy.
- [ ] Fixture có UUID riêng và đã commit trước HTTP request; cleanup đúng FK/async lifecycle.
- [ ] Spring TestContext cache và Testcontainers lifecycle không khiến datasource trỏ vào container đã dừng.
- [ ] JUnit không dùng @Transactional để vô tình che lỗi commit của HTTP server RANDOM_PORT.
- [ ] CI chạy đúng Gradle/JUnit suite, lưu reports/log an toàn và fail gate khi bất biến bị vi phạm.
- [ ] Báo cáo test nêu đúng phạm vi bằng chứng; không đồng nhất GraphQL response hợp lệ với hệ thống liên service đã hoàn tất.

**Ghi nhớ:** **GraphQL query** cần được kiểm tra theo schema, variables, selection set và dữ liệu trả về; **mutation** cần được kiểm tra cả transaction, idempotency và trạng thái PostgreSQL sau commit; **error response** cần đọc đúng data, errors, path, extensions và null bubbling thay vì chỉ nhìn HTTP status. Kết hợp **JUnit, Spring TestContext, GraphQlTester/HttpGraphQlTester, PostgreSQL Testcontainers, fixture độc lập và concurrency có kiểm soát** sẽ tạo bộ test tích hợp đáng tin cậy, đồng thời giữ rõ giới hạn của từng tầng khi có security, Kafka, external API và CI.
