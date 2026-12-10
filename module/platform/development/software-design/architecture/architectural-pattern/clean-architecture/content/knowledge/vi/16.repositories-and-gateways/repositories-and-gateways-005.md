# Thiết kế truy vấn, phân trang và sắp xếp bằng kiểu dữ liệu độc lập framework

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao repository/gateway port nên nhận **tiêu chí truy vấn do application định nghĩa**, không để lộ kiểu HTTP, ORM hoặc thư viện truy vấn.
2. Thiết kế **filter**, **sort**, **page request** và **page result** có bất biến rõ ràng: giới hạn trang, thứ tự xác định, đơn vị dữ liệu và phạm vi đọc được phép.
3. Phân biệt **offset pagination** với **cursor/keyset pagination** về chi phí, tính nhất quán và nhu cầu của giao diện.
4. Ánh xạ kiểu truy vấn thuần sang SQL/ORM trong persistence adapter mà không làm lộ tên cột, Pageable, Page hoặc database cursor vào use case.
5. Phòng tránh SQL injection qua ORDER BY, truy vấn không giới hạn, rò dữ liệu khác chủ sở hữu, cursor giả mạo và mất chính xác số tiền.
6. Thiết kế kiểm thử unit, integration và kiểm tra **Dependency Rule** phù hợp với từng lớp.

## 1. Vấn đề: nhu cầu truy vấn bị trói vào framework

Màn hình **“Đơn hàng của tôi”** cần lọc theo trạng thái, tổng tiền và khoảng thời gian; người mua có thể chọn thứ tự sắp xếp và chuyển trang. Một giải pháp nhanh thường truyền gần như toàn bộ HTTP query vào ORM:

~~~typescript
// Anti-pattern minh họa: HTTP/ORM/ủy quyền trộn với nhau.
async function listOrders(req: HttpRequest, orm: SomeOrm) {
  return orm.order.findMany({
    where: { ownerId: req.user.id, ...req.query },
    orderBy: req.query.sort,
    skip: Number(req.query.page) * Number(req.query.size),
    take: Number(req.query.size)
  });
}
~~~

Đây không chỉ là chuyện code nằm sai thư mục. Giao thức bên ngoài đang quyết định trực tiếp bộ lọc, biểu thức ORDER BY và chi phí truy vấn. Chưa có hợp đồng nào bảo đảm size tối đa, dữ liệu sở hữu hoặc thứ tự ổn định. Một trường client thêm vào có thể vô tình mở rộng phạm vi truy vấn.

Với Spring Data, biểu hiện tương tự là để use case công bố kiểu framework:

~~~java
// Không nên dùng chữ ký này làm hợp đồng application core.
interface ListOrdersUseCase {
    org.springframework.data.domain.Page<OrderJpaEntity> list(
        org.springframework.data.domain.Pageable pageable
    );
}
~~~

Chữ ký phụ thuộc cả Spring Data và JPA entity. Khi chuyển từ REST sang CLI hoặc đổi công nghệ lưu trữ, use case bị ảnh hưởng dù **nhu cầu nghiệp vụ** vẫn chỉ là “tìm đơn của khách theo tiêu chí, lấy một trang”.

**Clean Architecture đặt ranh giới chuyển đổi:** application xác định *được lọc gì, được sắp xếp gì, một trang có thể lớn đến đâu, kết quả nghĩa là gì*; persistence adapter quyết định *SQL, index, ORM, driver và cách lấy hàng thực tế*.

### Câu hỏi phân loại

Nếu bỏ Spring/JPA/Prisma/PostgreSQL và thay bằng một kho dữ liệu khác, khái niệm **trang 2, 20 đơn, trạng thái PAID, sắp xếp mới nhất** có còn ý nghĩa không? Có. Vì vậy, chúng có thể trở thành các kiểu dữ liệu thuần do application sở hữu.

Ngược lại, SQL ORDER BY, ResultSet, Sort của Spring Data, Prisma orderBy hoặc query builder AST riêng một thư viện **không** nên là kiểu của hợp đồng bên trong.

## 2. Repository và gateway trong luồng đọc

Repository port là hợp đồng mà use case dùng để truy cập dữ liệu theo ngôn ngữ ứng dụng. Gateway port là khái niệm rộng hơn, mô tả năng lực từ bên ngoài; một gateway có thể gọi search engine hoặc dịch vụ tìm kiếm từ xa thay vì trực tiếp dùng SQL.

| Thành phần | Trách nhiệm chính | Có được biết framework không? |
| --- | --- | --- |
| Entity, Value Object | Quy tắc miền, bất biến | Không |
| Use case | Xác định phạm vi tìm kiếm, chính sách truy vấn | Không |
| OrderFilters, OrderSort, PageSpec | Hợp đồng truy vấn theo nghĩa ứng dụng | Không |
| OrderReadPort | Năng lực đọc mà use case cần | Không |
| Persistence/search adapter | Ánh xạ criteria, thực thi truy vấn, mapping dữ liệu | Có, ở vòng ngoài |
| Controller | Parse HTTP query và danh tính tin cậy | Có, ở vòng ngoài |
| Presenter | Biến PageSlice thành view model/JSON | Có, ở vòng ngoài |

### Read model không nhất thiết là entity

Một trang danh sách thường chỉ cần mã đơn, trạng thái, tổng tiền và thời gian tạo. Không cần thiết tải cả aggregate với địa chỉ, chi tiết thanh toán và từng dòng hàng để hiển thị bốn trường. Một **read projection** do application sở hữu có thể phù hợp hơn.

Điều đó không bắt buộc triển khai CQRS phức tạp hoặc tách database. Cùng một database vẫn có thể có **port đọc** trả OrderSummary và **port ghi** làm việc với Order aggregate. Đơn vị phân chia là trách nhiệm, không phải số lượng cơ sở dữ liệu.

## 3. Tình huống xuyên suốt và các quy ước

Ca sử dụng **ListMyOrders** hỗ trợ:

- Chỉ xem đơn hàng thuộc **người mua đã xác thực**, không cho client tùy ý chọn ownerId.
- Lọc trạng thái: **DRAFT**, **PAID**, **CANCELLED**.
- Lọc tổng tiền tối thiểu theo **số nguyên VND**, không dùng chuỗi đã định dạng.
- Lọc thời gian tạo theo khoảng **[createdFrom, createdBefore)** biểu diễn bằng mili-giây Unix epoch UTC.
- Sắp xếp theo **CREATED_AT** hoặc **TOTAL_VND**, mỗi trường ASC hoặc DESC.
- Phân trang **index bắt đầu từ 0**, page size mặc định 20, tối đa 100, chỉ số trang tối đa 10.000 trong ví dụ.
- Một chế độ dòng thời gian riêng hỗ trợ cursor với thứ tự **createdAt DESC, id DESC**.

Đây là các **quy ước minh họa**, không phải giới hạn mặc định của mọi hệ thống. Sản phẩm thật phải quyết định danh sách trường lọc, phạm vi số tiền, index, chi phí, độ sâu trang và ngữ nghĩa consistency theo yêu cầu.

### Những bất biến không được bỏ qua

1. Tất cả truy vấn đều bị giới hạn bởi **ownerId từ danh tính đáng tin cậy**.
2. Page size có giới hạn, không có size = -1 với nghĩa “lấy tất cả”.
3. Sort có khóa phụ duy nhất để tránh thứ tự không xác định giữa các hàng trùng giá trị.
4. ORDER BY không chứa chuỗi SQL do client cung cấp.
5. totalVnd chính xác, createdAt có đơn vị nhất quán, dữ liệu null/lỗi không bị biến thành mặc định có vẻ hợp lệ.
6. Kết quả trả về là model của application; HTTP DTO được tạo ở presenter.

## 4. Hướng phụ thuộc và luồng dữ liệu

~~~mermaid
flowchart LR
    CLIENT["Web / CLI"] --> CTRL["Controller / input adapter"]
    CTRL --> UC["ListMyOrders use case"]
    UC --> QUERY["OrderSearchQuery"]
    UC --> PORT["OrderReadPort"]
    SQL["SQL / ORM adapter"] -.->|implements| PORT
    SQL --> DB[("Storage")]
    SQL -->|"PageSlice<OrderSummary>"| UC
    UC --> VIEW["Presenter / view mapper"]
    VIEW --> CLIENT
~~~

Sơ đồ mô tả **luồng chạy**. Ở mức **phụ thuộc mã nguồn**, application định nghĩa OrderReadPort, bộ lọc và kết quả; SQL adapter import các kiểu đó để triển khai. Application không import class SQL adapter hay framework Pageable. Composition root biết các implementation để inject vào use case.

~~~text
application -> domain
application -> interface OrderReadPort (nằm trong application)
adapters/db -> application/domain + SQL/ORM/driver
adapters/http -> application + HTTP framework
adapters/presentation -> application + formatter
bootstrap -> concrete implementations
~~~

Sự đảo chiều phụ thuộc không cấm use case gọi repository lúc chạy: lời gọi đi qua **interface do phía trong sở hữu**.

## 5. Thiết kế bộ kiểu độc lập framework

Ví dụ chính dùng TypeScript, nhưng cùng cách biểu diễn có thể triển khai bằng Java record, Kotlin data class hoặc C# record. Đặt tên theo nhu cầu ứng dụng thay vì tên lớp của framework.

~~~typescript
// application/orders/OrderReadContracts.ts
export type OrderState = "DRAFT" | "PAID" | "CANCELLED";
export type OrderSortField = "CREATED_AT" | "TOTAL_VND";
export type SortDirection = "ASC" | "DESC";

export type OrderFilters = Readonly<{
  states: readonly OrderState[];
  minTotalVnd?: bigint;
  createdFromMs?: number;
  createdBeforeMs?: number;
}>;

// index bắt đầu từ 0; size là số hàng tối đa được yêu cầu.
export type PageSpec = Readonly<{
  index: number;
  size: number;
}>;

export type OrderSort = Readonly<{
  field: OrderSortField;
  direction: SortDirection;
}>;

export type OrderSummary = Readonly<{
  id: string;
  state: OrderState;
  createdAtEpochMs: number;
  totalVnd: bigint;
}>;

export type PageSlice<T> = Readonly<{
  items: readonly T[];
  pageIndex: number;
  pageSize: number;
  hasNext: boolean;
}>;

export type OrderSearchQuery = Readonly<{
  ownerId: string; // do application xác định từ actor.
  filters: OrderFilters;
  page: PageSpec;
  sort: OrderSort;
}>;

export interface OrderReadPort {
  search(query: OrderSearchQuery):
    Promise<PageSlice<OrderSummary>>;
}
~~~

**OrderFilters** chứa các tiêu chí được phép; **OrderSort** chỉ cho chọn hai trường, không chấp nhận một SQL expression tùy ý; **PageSpec** là ý nghĩa trang, không phải PageRequest của Spring; **OrderSummary** là projection của ứng dụng, không phải ORM entity.

### Vì sao PageSlice không bắt buộc có totalCount?

Để biết có trang tiếp theo, adapter có thể đọc **size + 1 hàng**. Đây thường là một query đọc trang, thay vì còn phải đếm mọi hàng phù hợp. COUNT(*) có thể tốn thời gian, đặc biệt khi filter phức tạp hoặc dữ liệu lớn.

Nếu trải nghiệm cần biết **số đơn chính xác hoặc số trang**, có thể định nghĩa một CountedPage<T> hoặc thêm totalCount theo hợp đồng riêng; đồng thời cần xác định count được đo ở cùng snapshot với danh sách không. **Không để Page<T> của một thư viện ngầm quyết định rằng mọi use case phải tính tổng số bản ghi.**

### Ngữ nghĩa của bộ lọc

| Trường | Ý nghĩa | Điều cần làm rõ |
| --- | --- | --- |
| states = [] | Không áp dụng filter trạng thái | Không ngầm hiểu là “không trạng thái nào” |
| minTotalVnd | Tổng tiền không thấp hơn mức đã cho | VND nguyên đơn vị; so sánh exact |
| createdFromMs | Mốc đầu **bao gồm** | Instant, không phải ngày lịch mơ hồ |
| createdBeforeMs | Mốc cuối **loại trừ** | Tránh một giao dịch nằm trong hai khoảng kề nhau |
| ownerId | Phạm vi truy cập bắt buộc | Lấy từ principal đáng tin cậy, không lấy từ HTTP query |
| sort | Thứ tự được phép | Phải có tie-breaker duy nhất ở adapter |

Không cần mang định dạng vi-VN, tiền có dấu phân cách hoặc múi giờ của server vào OrderFilters. Nếu HTTP nhận **ngày lịch** do người dùng chọn, tầng giao tiếp cần diễn giải ngày theo timezone được xác nhận trước khi tạo khoảng instant.

## 6. Chuẩn hóa và kiểm tra yêu cầu truy vấn

TypeScript type không bảo đảm dữ liệu từ HTTP hợp lệ tại runtime. Application cần bảo vệ giới hạn và semantics ngay cả khi một CLI adapter hoặc worker gọi cùng use case.

~~~typescript
// application/orders/MakeOrderQuery.ts
import type {
  OrderFilters, OrderSearchQuery, OrderSort,
  OrderState, OrderSortField, SortDirection
} from "./OrderReadContracts";

const MAX_PAGE_SIZE = 100;
const MAX_PAGE_INDEX = 10_000;
const MAX_FILTER_TOTAL_VND = 1_000_000_000_000n;
const STATES: readonly OrderState[] = [
  "DRAFT", "PAID", "CANCELLED"
];
const SORT_FIELDS: readonly OrderSortField[] = [
  "CREATED_AT", "TOTAL_VND"
];
const DIRECTIONS: readonly SortDirection[] = [
  "ASC", "DESC"
];

export class InvalidOrderSearch extends Error {
  constructor(public readonly field: string) {
    super("INVALID_ORDER_SEARCH");
  }
}

export function makeOrderQuery(input: {
  ownerId: string;
  states?: readonly OrderState[];
  minTotalVnd?: bigint;
  createdFromMs?: number;
  createdBeforeMs?: number;
  pageIndex: number;
  pageSize: number;
  sort: OrderSort;
}): OrderSearchQuery {
  if (typeof input.ownerId !== "string" ||
      !input.ownerId.trim()) {
    throw new InvalidOrderSearch("ownerId");
  }
  if (!Number.isSafeInteger(input.pageIndex) ||
      input.pageIndex < 0 ||
      input.pageIndex > MAX_PAGE_INDEX) {
    throw new InvalidOrderSearch("pageIndex");
  }
  if (!Number.isSafeInteger(input.pageSize) ||
      input.pageSize < 1 ||
      input.pageSize > MAX_PAGE_SIZE) {
    throw new InvalidOrderSearch("pageSize");
  }
  const states = input.states ?? [];
  if (states.some(s => !STATES.includes(s))) {
    throw new InvalidOrderSearch("states");
  }
  if (!input.sort ||
      !SORT_FIELDS.includes(input.sort.field) ||
      !DIRECTIONS.includes(input.sort.direction)) {
    throw new InvalidOrderSearch("sort");
  }
  if (input.minTotalVnd !== undefined &&
      (typeof input.minTotalVnd !== "bigint" ||
       input.minTotalVnd < 0n ||
       input.minTotalVnd > MAX_FILTER_TOTAL_VND)) {
    throw new InvalidOrderSearch("minTotalVnd");
  }
  const from = input.createdFromMs;
  const before = input.createdBeforeMs;
  for (const time of [from, before]) {
    if (time !== undefined && !Number.isSafeInteger(time)) {
      throw new InvalidOrderSearch("createdAtRange");
    }
  }
  if (from !== undefined && before !== undefined &&
      from >= before) {
    throw new InvalidOrderSearch("createdAtRange");
  }

  const filters: OrderFilters = {
    states: [...new Set(states)],
    minTotalVnd: input.minTotalVnd,
    createdFromMs: from,
    createdBeforeMs: before
  };
  return {
    ownerId: input.ownerId,
    filters,
    page: { index: input.pageIndex, size: input.pageSize },
    sort: { ...input.sort }
  };
}
~~~

Giới hạn tổng tiền lọc 1.000.000.000.000 VND chỉ là một quy định **dành cho truy vấn minh họa**, không phải bất biến cho mọi loại Money trong domain. Quy tắc size tối đa được ứng dụng bảo vệ để mọi kênh đều không có quyền yêu cầu vô hạn.

Với pageIndex ≤ 10.000 và pageSize ≤ 100, offset được giới hạn ở mức tối đa 1.000.000 trong ví dụ; điều này không khẳng định truy vấn OFFSET 1.000.000 sẽ nhanh. Nhóm cần đo query thực và có thể giới hạn nhỏ hơn.

### Phạm vi chủ sở hữu không phải filter tùy chọn

Nếu thiết kế một query có ownerId tùy chọn, một adapter có thể vô tình bỏ điều kiện owner_id khi client không truyền. Tách rõ những **điều kiện bảo mật bắt buộc** khỏi các **bộ lọc UX tùy chọn**. Ở ví dụ này, ownerId là trường bắt buộc do phía trong tạo.

## 7. Use case tạo query từ danh tính tin cậy

~~~typescript
// application/orders/ListMyOrders.ts
import type {
  OrderReadPort, OrderSort, OrderState,
  OrderSummary, PageSlice
} from "./OrderReadContracts";
import { makeOrderQuery } from "./MakeOrderQuery";

export type ListMyOrdersInput = Readonly<{
  actorId: string; // đã được xác thực ở inbound adapter
  states?: readonly OrderState[];
  minTotalVnd?: bigint;
  createdFromMs?: number;
  createdBeforeMs?: number;
  pageIndex: number;
  pageSize: number;
  sort: OrderSort;
}>;

export interface ListMyOrdersInputBoundary {
  execute(input: ListMyOrdersInput):
    Promise<PageSlice<OrderSummary>>;
}

export class ListMyOrders
    implements ListMyOrdersInputBoundary {
  constructor(private readonly orders: OrderReadPort) {}

  execute(input: ListMyOrdersInput):
      Promise<PageSlice<OrderSummary>> {
    const query = makeOrderQuery({
      ownerId: input.actorId,
      states: input.states,
      minTotalVnd: input.minTotalVnd,
      createdFromMs: input.createdFromMs,
      createdBeforeMs: input.createdBeforeMs,
      pageIndex: input.pageIndex,
      pageSize: input.pageSize,
      sort: input.sort
    });
    return this.orders.search(query);
  }
}
~~~

Use case biết **ai đang tìm đơn** và nhu cầu danh sách, nhưng không tạo SQL, Hibernate Specification hoặc ORM filter object. Repository adapter chỉ nhận hợp đồng được application tạo ra.

Một hệ thống đa tenant có thể cần tenantId và policy xem thay mặt người khác. Khi đó query scope nên được xác định bằng một **read-access scope** đã qua kiểm tra quyền, thay vì đơn giản tin client tự khai tenantId. Một danh sách thuộc tổ chức cũng phải được kiểm soát quyền đọc ở application và tại adapter.

## 8. HTTP controller parse query, không truyền raw query vào ORM

Giả sử request:

~~~http
GET /v1/me/orders?state=PAID,CANCELLED&page=2&size=20&sort=createdAt:desc&minTotalVnd=100000
Authorization: Bearer <access-token>
~~~

Theo hợp đồng minh họa:

- page bắt đầu từ 0;
- sort chỉ chấp nhận createdAt hoặc total và asc/desc;
- amount dùng chuỗi chữ số thập phân không âm;
- state là mã enum;
- không có trường ownerId do client tùy ý chọn.

~~~typescript
// adapters/http/ParseOrdersQuery.ts
import type { ListMyOrdersInput }
  from "../../application/orders/ListMyOrders";
import type { OrderSort, OrderState }
  from "../../application/orders/OrderReadContracts";

export class InvalidOrdersHttpQuery extends Error {}

function parseInteger(
  text: string | undefined, fallback: number
): number {
  if (text === undefined) return fallback;
  if (!/^(0|[1-9][0-9]*)$/.test(text) ||
      text.length > 15) {
    throw new InvalidOrdersHttpQuery();
  }
  const n = Number(text);
  if (!Number.isSafeInteger(n)) {
    throw new InvalidOrdersHttpQuery();
  }
  return n;
}

function parseStates(text?: string): OrderState[] {
  if (text === undefined) return [];
  if (!text) throw new InvalidOrdersHttpQuery();
  const values = text.split(",");
  const allowed = ["DRAFT", "PAID", "CANCELLED"];
  if (values.some(s => !allowed.includes(s))) {
    throw new InvalidOrdersHttpQuery();
  }
  return [...new Set(values)] as OrderState[];
}

function parseSort(text?: string): OrderSort {
  if (text === undefined) {
    return { field: "CREATED_AT", direction: "DESC" };
  }
  const parts = text.split(":");
  if (parts.length !== 2) {
    throw new InvalidOrdersHttpQuery();
  }
  const field = parts[0] === "createdAt" ? "CREATED_AT"
    : parts[0] === "total" ? "TOTAL_VND" : null;
  const direction = parts[1] === "asc" ? "ASC"
    : parts[1] === "desc" ? "DESC" : null;
  if (!field || !direction) {
    throw new InvalidOrdersHttpQuery();
  }
  return { field, direction };
}

export function parseOrdersQuery(
  query: Readonly<Record<string, string | undefined>>,
  authenticatedActorId: string
): ListMyOrdersInput {
  let minTotalVnd: bigint | undefined;
  if (query.minTotalVnd !== undefined) {
    if (!/^(0|[1-9][0-9]*)$/.test(query.minTotalVnd) ||
        query.minTotalVnd.length > 20) {
      throw new InvalidOrdersHttpQuery();
    }
    minTotalVnd = BigInt(query.minTotalVnd);
  }
  return {
    actorId: authenticatedActorId,
    states: parseStates(query.state),
    minTotalVnd,
    pageIndex: parseInteger(query.page, 0),
    pageSize: parseInteger(query.size, 20),
    sort: parseSort(query.sort)
  };
}
~~~

Đây là ví dụ về **parse và mapping**, chưa phải HTTP framework controller đầy đủ. Authentication middleware phải xác minh danh tính trước khi cấp authenticatedActorId. Nếu framework trả array/nested object cho query parameter lặp, adapter phải chặn hoặc giải thích tường minh trước khi gọi parser nhận string. Nếu client gửi ngày lịch, adapter phải xác định timezone rồi chuyển thành khoảng instant có quy ước rõ.

Input parse lỗi → HTTP 400; thiếu authentication → 401; application từ chối pageSize vượt giới hạn → phản hồi 4xx theo hợp đồng. Presenter chỉ biến PageSlice thành JSON/format phù hợp; không tự lấy ORM row hoặc hiển thị toàn bộ dữ liệu của entity.

## 9. Offset pagination: chọn trang theo chỉ số

Với index bắt đầu từ 0:

~~~text
index=0, size=20 -> OFFSET 0 LIMIT 20
index=1, size=20 -> OFFSET 20 LIMIT 20
index=2, size=20 -> OFFSET 40 LIMIT 20
~~~

### Phải có thứ tự xác định

~~~sql
-- Thiếu tie-breaker: nhiều hàng có cùng created_at_ms.
ORDER BY created_at_ms DESC;

-- Có tie-breaker duy nhất, nhất quán.
ORDER BY created_at_ms DESC, id DESC;
~~~

Nếu nhiều hàng trùng createdAt, database được phép trả chúng theo những thứ tự khác nhau khi không có khóa phụ. Đến ranh giới hai trang, người dùng có thể thấy lặp hoặc bỏ sót. Cần thêm **khóa duy nhất** như id vào cuối ORDER BY; nếu sort tổng tiền cũng cần:

~~~sql
ORDER BY total_vnd ASC, id ASC;
~~~

Khóa id phải thật sự duy nhất; cách so sánh collation giữa ORDER BY và các điều kiện cursor phải tương thích. Không mặc định ID dạng chuỗi tăng theo thời gian.

### Lấy size + 1 để biết hasNext

Nếu page size = 20, truy vấn có thể lấy 21 hàng. Adapter trả 20 hàng đầu; nếu có hàng thứ 21 thì hasNext = true. Cách này tránh COUNT(*) trong các use case chỉ cần điều hướng.

**hasNext không phải lời hứa bất biến:** hàng mới có thể được thêm/xóa sau lúc truy vấn. Nếu cần tổng số bản ghi, hãy bổ sung contract count rõ ràng và cân nhắc chi phí, tính nhất quán của COUNT.

### Schema và index minh họa

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    owner_id VARCHAR(64) NOT NULL,
    state VARCHAR(20) NOT NULL,
    created_at_ms BIGINT NOT NULL,
    total_vnd BIGINT NOT NULL,
    CHECK (total_vnd >= 0)
);

CREATE INDEX idx_orders_owner_created_id
ON orders (owner_id, created_at_ms DESC, id DESC);
~~~

created_at_ms được lưu bằng BIGINT mili-giây để tránh vấn đề cursor bị mất độ chính xác giữa timestamp của database và timestamp phía ứng dụng. Nếu DB thực tế lưu TIMESTAMP với microsecond, cần giữ một biểu diễn cursor đủ độ chính xác, không cắt xuống millisecond rồi mong keyset không bỏ sót hàng.

Index trên hữu ích cho timeline mỗi người; truy vấn có nhiều bộ lọc hoặc sort theo total_vnd có thể cần index khác. Phải dùng EXPLAIN/EXPLAIN ANALYZE và đo tải, không đoán rằng một index phù hợp tất cả.

### Persistence adapter chuyển criteria thành SQL

~~~typescript
// adapters/persistence/SqlOrderReadAdapter.ts
import type {
  OrderReadPort, OrderSearchQuery, OrderSummary,
  OrderState, OrderSortField, PageSlice, SortDirection
} from "../../application/orders/OrderReadContracts";

type DbParam = string | number;

interface DbRow {
  id: string;
  state: string;
  created_at_ms: string; // Driver trả BIGINT dạng chuỗi.
  total_vnd: string;
}

export interface DbReader {
  query<T>(
    sql: string, params: readonly DbParam[]
  ): Promise<readonly T[]>;
}

const sortColumn: Record<OrderSortField, string> = {
  CREATED_AT: "created_at_ms",
  TOTAL_VND: "total_vnd"
};
const sortDirection: Record<SortDirection, string> = {
  ASC: "ASC",
  DESC: "DESC"
};

function mapState(value: string): OrderState {
  if (value === "DRAFT" ||
      value === "PAID" ||
      value === "CANCELLED") return value;
  throw new Error("INVALID_STORED_ORDER_STATE");
}

function mapRow(row: DbRow): OrderSummary {
  if (typeof row.id !== "string" || !row.id ||
      typeof row.created_at_ms !== "string" ||
      typeof row.total_vnd !== "string") {
    throw new Error("INVALID_STORED_ORDER_DATA");
  }
  const createdAtEpochMs = Number(row.created_at_ms);
  const totalVnd = BigInt(row.total_vnd);
  if (!Number.isSafeInteger(createdAtEpochMs) ||
      totalVnd < 0n) {
    throw new Error("INVALID_STORED_ORDER_DATA");
  }
  return {
    id: row.id,
    state: mapState(row.state),
    createdAtEpochMs,
    totalVnd
  };
}

export class SqlOrderReadAdapter implements OrderReadPort {
  constructor(private readonly db: DbReader) {}

  async search(q: OrderSearchQuery):
      Promise<PageSlice<OrderSummary>> {
    const where: string[] = ["owner_id = $1"];
    const params: DbParam[] = [q.ownerId];
    const bind = (value: DbParam): string => {
      params.push(value);
      return "$" + params.length;
    };

    if (q.filters.states.length > 0) {
      const positions = q.filters.states.map(s => bind(s));
      where.push("state IN (" + positions.join(", ") + ")");
    }
    if (q.filters.minTotalVnd !== undefined) {
      where.push("total_vnd >= " +
        bind(q.filters.minTotalVnd.toString()));
    }
    if (q.filters.createdFromMs !== undefined) {
      where.push("created_at_ms >= " +
        bind(q.filters.createdFromMs));
    }
    if (q.filters.createdBeforeMs !== undefined) {
      where.push("created_at_ms < " +
        bind(q.filters.createdBeforeMs));
    }

    // Cột và chiều chỉ được lấy từ allowlist tĩnh.
    const column = sortColumn[q.sort.field];
    const direction = sortDirection[q.sort.direction];
    if (!column || !direction) {
      throw new Error("INVALID_SORT_CONTRACT");
    }
    const orderBy = column + " " + direction +
      ", id " + direction;
    const offset = q.page.index * q.page.size;
    const limitParam = bind(q.page.size + 1);
    const offsetParam = bind(offset);

    const sql =
      "SELECT id, state, created_at_ms, total_vnd " +
      "FROM orders WHERE " + where.join(" AND ") +
      " ORDER BY " + orderBy +
      " LIMIT " + limitParam +
      " OFFSET " + offsetParam;

    const rows = await this.db.query<DbRow>(sql, params);
    return {
      items: rows.slice(0, q.page.size).map(mapRow),
      pageIndex: q.page.index,
      pageSize: q.page.size,
      hasNext: rows.length > q.page.size
    };
  }
}
~~~

SQL sử dụng placeholder kiểu PostgreSQL. DbReader là abstraction **bên trong adapter**, không phải application port; driver cụ thể sẽ cung cấp cách chạy query và mapping BIGINT. Khi thay ORM/DBMS, chỉnh lớp adapter thay vì sửa OrderSearchQuery.

**Về injection:** giá trị filter, limit và offset được parameterize; tên cột và hướng sort không được lấy nguyên từ request mà lấy từ **allowlist tĩnh**. Không ghép chuỗi ORDER BY do client gửi trực tiếp vào SQL.

**Về NULL:** schema minh họa NOT NULL. Với JOIN hoặc dữ liệu cũ, adapter phải phát hiện dữ liệu không hợp lệ, không biến NULL amount thành 0, NULL time thành “bây giờ” hoặc trạng thái lạ thành PAID. Lỗi dữ liệu lưu trữ không phải lỗi 400 của người dùng.

### Đánh đổi của offset

Offset dễ cho giao diện chọn trang bất kỳ, nhưng OFFSET sâu thường buộc DB duyệt/bỏ qua nhiều hàng; chi phí có thể tăng đáng kể. Ngoài ra, nếu một đơn mới được chèn lên đầu giữa hai lần lật trang, trang kế tiếp có thể lặp hoặc bỏ sót hàng. Tie-breaker giúp có thứ tự xác định **trong một snapshot**, nhưng không làm nhiều request độc lập tự trở thành snapshot duy nhất.

Với dữ liệu nhỏ hoặc UX cần nhảy trang 1/2/3, offset vẫn có thể là lựa chọn phù hợp. Với dòng thời gian dài và thường xuyên thay đổi, nên đánh giá keyset/cursor.

## 10. Keyset/cursor pagination: tiếp tục từ một vị trí

Cursor pagination không dùng chỉ số trang để tính OFFSET. Thay vào đó, nó nhận một **vị trí sau hàng cuối** của trang trước để tiếp tục cùng một thứ tự.

Với timeline chỉ cho phép:

~~~sql
ORDER BY created_at_ms DESC, id DESC
~~~

giả sử hàng cuối của trang trước có:

~~~text
created_at_ms = 1760000000000
id            = O-120
~~~

Trang tiếp theo cần tìm các hàng **đứng sau** cặp khóa đó:

~~~sql
-- Phần điều kiện tiếp tục; truy vấn đầy đủ còn có
-- owner_id, filter trạng thái, tiền và khoảng thời gian.
WHERE created_at_ms < :last_created_ms
   OR (created_at_ms = :last_created_ms
       AND id < :last_id)
ORDER BY created_at_ms DESC, id DESC
LIMIT :size_plus_one;
~~~

**Vì sao cần id?** Nhiều đơn có thể được tạo trong cùng một mili-giây. Nếu cursor chỉ chứa createdAt, hàng còn lại có cùng timestamp có thể bị bỏ sót ở trang sau. Tie-breaker id phải duy nhất và dùng **cùng thứ tự so sánh** trong ORDER BY và điều kiện tiếp tục.

### 10.1. Kiểu cursor của application không phải token HTTP

~~~typescript
// application/orders/TimelineContracts.ts
import type {
  OrderFilters,
  OrderSummary
} from "./OrderReadContracts";

// Vị trí logic sau khi cursor token đã được kiểm tra.
export type OrderCursorPosition = Readonly<{
  createdAtEpochMs: number;
  orderId: string;
}>;

export type TimelineQuery = Readonly<{
  ownerId: string;
  filters: OrderFilters;
  limit: number;
  after?: OrderCursorPosition;
}>;

export type TimelineSlice = Readonly<{
  items: readonly OrderSummary[];
  nextPosition: OrderCursorPosition | null;
}>;

export interface OrderTimelinePort {
  timeline(query: TimelineQuery): Promise<TimelineSlice>;
}
~~~

Port chỉ biết **khóa vị trí logic**, không biết Base64, HMAC, cookie hay framework request. Trong ví dụ, timeline luôn dùng **CREATED_AT DESC, ID DESC**. Nếu muốn cursor trên TOTAL_VND, cần định nghĩa một dạng position chứa totalVnd và orderId, đồng thời sửa điều kiện so sánh tương ứng.

### 10.2. Ánh xạ keyset vào database

Một adapter có thể tạo câu truy vấn:

~~~sql
-- Pseudocode: adapter bỏ qua các filter không được yêu cầu.
SELECT id, state, created_at_ms, total_vnd
FROM orders
WHERE owner_id = :trusted_owner
  AND state IN (:allowed_states)
  AND total_vnd >= :min_total
  AND created_at_ms >= :from_ms
  AND created_at_ms < :before_ms
  AND (
    :is_first_page = TRUE
    OR created_at_ms < :last_created_ms
    OR (
      created_at_ms = :last_created_ms
      AND id < :last_id
    )
  )
ORDER BY created_at_ms DESC, id DESC
LIMIT :limit_plus_one;
~~~

Các placeholder minh họa ngữ nghĩa, **không phải SQL chạy được nguyên trạng trên mọi DBMS**. Ví dụ một số driver không tự mở rộng array cho IN (:allowed_states); adapter cần bind từng giá trị hoặc dùng toán tử array được hỗ trợ. Phải thêm dấu ngoặc đúng để ownerId và filter luôn áp dụng cho cả nhánh OR.

Khi yêu cầu limit = 20, adapter lấy tối đa 21 hàng:

1. Trả **20 hàng đầu**.
2. Nếu có hàng thứ 21 thì nextPosition lấy từ **hàng cuối trong 20 hàng trả về**, không lấy hàng thứ 21.
3. Nếu không có hàng thứ 21, nextPosition = null.
4. Lần tiếp theo áp dụng lại **cùng các filter** và điều kiện keyset.

Lý do lấy vị trí của hàng thứ 20: hàng thứ 21 chưa được trả cho client và phải được phép xuất hiện ở trang kế tiếp. Lấy hàng thứ 21 làm cursor sẽ **bỏ sót chính hàng đó**.

### 10.3. Keyset không phải snapshot

Keyset thường giúp giảm ảnh hưởng của bản ghi mới **chen vào đầu timeline**, vì trang sau chỉ đọc những khóa cũ hơn vị trí đã biết. Nhưng nó **không cam kết** kết quả không đổi:

- Xóa một hàng trước khi client tải trang sau làm số hàng thực tế thay đổi.
- Một trường sort **có thể thay đổi** sẽ làm hàng dịch chuyển, có nguy cơ lặp hoặc bị bỏ sót.
- Cùng một filter thay đổi hoặc quyền truy cập bị thu hồi làm tập kết quả đổi.
- Nhiều trang đọc ở các transaction khác nhau không đương nhiên có cùng database snapshot.

Đối với **báo cáo kiểm toán, đối soát hay xuất dữ liệu yêu cầu không mất bản ghi**, cần thiết kế watermark, snapshot, transaction isolation hoặc cơ chế đồng bộ riêng phù hợp. Không được hứa “exactly once cho toàn bộ dữ liệu” chỉ vì dùng cursor.

### 10.4. So sánh offset và cursor

| Tiêu chí | Offset | Cursor/keyset |
| --- | --- | --- |
| Điều hướng | Trang bất kỳ theo index | Tiếp tục từ vị trí đã biết |
| UX phù hợp | Bảng nhỏ, trang 1/2/3, nhảy trang | “Tải thêm”, infinite scroll, batch |
| Chi phí trang sâu | Có thể cao do bỏ qua nhiều hàng | Có thể hiệu quả nếu index phù hợp |
| Khi chèn hàng mới đầu danh sách | Dễ lặp/bỏ sót giữa các trang | Ít ảnh hưởng hơn với khóa sort ổn định |
| Cần thứ tự xác định | Có | Có, đặc biệt quan trọng cho cursor |
| Hiển thị tổng số trang | Dễ biểu diễn nếu có COUNT | Không tự cung cấp |
| Vấn đề dữ liệu cập nhật đồng thời | Vẫn xảy ra | Vẫn xảy ra; không tạo snapshot |
| Chi tiết triển khai | LIMIT/OFFSET hoặc tương đương | Seek predicate trên khóa sắp xếp |

Không có lựa chọn luôn đúng. **UX và hợp đồng nhất quán** phải được quyết định trước khi chọn kỹ thuật.

## 11. Cursor token phải được bảo vệ ở biên giao tiếp

HTTP client thường nhận:

~~~json
{
  "items": [
    { "id": "O-121", "state": "PAID" }
  ],
  "nextCursor": "opaque-signed-token"
}
~~~

Client chỉ nên **lưu và gửi lại** token, không giải nghĩa. Nếu token chỉ Base64-encode JSON thì client vẫn có thể giải mã và sửa nội dung. **Base64 không phải chữ ký hay mã hóa bảo mật.**

### Thành phần hữu ích trong payload đã bảo vệ

| Thuộc tính | Vai trò |
| --- | --- |
| version | Phân biệt các phiên bản định dạng cursor |
| position | createdAtEpochMs + orderId |
| sortId | Phát hiện cursor bị dùng với thứ tự khác |
| filterFingerprint | Ràng buộc vị trí với bộ lọc ban đầu |
| subject/tenant binding | Ngăn dùng token của người khác |
| expiresAt | Giới hạn thời gian sử dụng khi cần |
| MAC/signature | Phát hiện token bị thay đổi, ví dụ HMAC |

Một quy trình đúng trách nhiệm:

1. **Inbound adapter** đọc chuỗi cursor, giới hạn độ dài và format.
2. **Cursor codec ở adapter** xác minh chữ ký, version, thời hạn, subject, filter fingerprint và sortId.
3. Sau khi hợp lệ, adapter chuyển token thành **OrderCursorPosition**, không đưa token HTTP thô vào application.
4. **Use case** gắn ownerId từ principal và gọi OrderTimelinePort.
5. **Repository adapter** chạy keyset query và trả TimelineSlice.
6. **Presenter/HTTP adapter** tạo token tiếp theo từ nextPosition (nếu có), với các ràng buộc và chữ ký phù hợp.

Lưu ý **codec không được là lý do tin token để cấp quyền**. Dù cursor đã ký, persistence adapter vẫn phải luôn có owner_id/tenant_id theo phạm vi đã được application cấp. Không lấy ownerId tự khai từ payload token thay cho identity đã xác thực.

Nếu filter khác trang đầu nhưng cursor vẫn được gửi lại, hợp đồng có thể từ chối với INVALID_CURSOR hoặc yêu cầu client bắt đầu lại. Không lặng lẽ dùng vị trí cũ với bộ lọc mới.

Nếu token chứa thông tin nhạy cảm và có thể được client Base64-decode, chữ ký **không che nội dung**. Tránh đặt thông tin nhạy cảm vào token hoặc dùng mã hóa đã được thiết kế/kiểm thử khi cần. Không tự triển khai thuật toán ký hoặc mã hóa trong presenter.

## 12. Sắp xếp nhiều trường, NULL, collation và N+1

### 12.1. Khi cần sort theo nhiều trường

Một bảng quản trị có thể cần sort:

~~~text
state ASC, createdAt DESC, id DESC
~~~

Hợp đồng có thể mở rộng:

~~~typescript
type SortTerm = Readonly<{
  field: "STATE" | "CREATED_AT" | "TOTAL_VND";
  direction: "ASC" | "DESC";
}>;
type MultiSort = Readonly<{
  terms: readonly SortTerm[];
}>;
~~~

Đặt **số trường sort tối đa**, không cho lặp một trường với hướng mâu thuẫn, và bổ sung khóa id duy nhất. Cursor nhiều trường cần một **lexicographic predicate** khớp với tất cả hướng ASC/DESC và quy ước NULL; không thể chỉ thêm điều kiện id nhỏ hơn rồi coi như đúng.

### 12.2. NULL phải có thứ tự quy định

Nếu trường sắp xếp có thể NULL, cần thống nhất NULLS FIRST/LAST và điều kiện cursor tương ứng. Đừng dùng kiểu optional ở application mà không có semantics: **NULL được hiểu là chưa có giá trị**, không đương nhiên là số 0 hoặc chuỗi rỗng.

Một database có thể có mặc định NULL ordering khác database khác. Nếu chuyển adapter mà muốn cùng hành vi, hợp đồng phải nói rõ trường nào có thể NULL và vị trí của chúng.

### 12.3. Collation ảnh hưởng sort chuỗi

Sort theo tên khách hoặc mã vùng phụ thuộc quy tắc so sánh chữ hoa/chữ thường, dấu tiếng Việt, locale và collation của database. Application có thể định nghĩa một sort có ngữ nghĩa như CUSTOMER_NAME_ASC, nhưng adapter phải áp dụng quy ước tương thích với hợp đồng đó.

Không nên sort theo **nhãn đã bản địa hóa** của trạng thái như “Đã thanh toán”, vì đổi bản dịch có thể đổi thứ tự một cách khó kiểm soát. Nếu nghiệp vụ yêu cầu thứ tự ưu tiên trạng thái, hãy khai báo một **thứ tự có tên** và được xác nhận.

### 12.4. Sort key có thể thay đổi

totalVnd, state hoặc updatedAt có thể đổi trong lúc client tải trang. Nếu hệ thống cần một quá trình đồng bộ không mất dữ liệu, chọn khóa bất biến/watermark hoặc snapshot thay vì kỳ vọng cursor trên một trường mutable bảo đảm mọi hàng được đi qua đúng một lần.

### 12.5. Tránh N+1 và nhân bản hàng khi JOIN

Tải 100 OrderSummary rồi gọi thêm 100 query để lấy tên khách, ảnh hay tổng tiền là **N+1**. Có thể dùng projection, JOIN được kiểm soát hoặc batch loading.

Nhưng JOIN một-nhiều cũng có thể **nhân bản Order row** trước LIMIT/OFFSET, khiến trang có số đơn ít hơn kỳ vọng hoặc cùng đơn xuất hiện nhiều lần. Hãy phân trang trên **đúng đơn vị kết quả** (một order), ví dụ chọn ID của trang trước rồi batch fetch dữ liệu phụ, hoặc thiết kế read model chuyên biệt.

## 13. Khi thay adapter, semantics vẫn phải được bảo vệ

OrderReadPort có thể được triển khai bằng PostgreSQL, một read replica hoặc search service. Về mã nguồn, mọi adapter có thể implements interface chung. Nhưng **thay thế về kỹ thuật không tự động đồng nghĩa về hành vi**.

Ví dụ:

- Database chính cung cấp dữ liệu gần với thời điểm commit, read replica có độ trễ.
- Search index cập nhật bất đồng bộ có thể không chứa đơn vừa tạo.
- Bộ máy tìm kiếm có collation, pagination limit và quy tắc tính điểm khác database quan hệ.
- Một nhà cung cấp search chỉ hỗ trợ cursor cho một số dạng sort.

Hãy ghi rõ trong hợp đồng repository:

1. Kết quả có cần phản ánh bản ghi vừa ghi hay chấp nhận eventual consistency?
2. Sort có bảo đảm xác định khi giá trị trùng không?
3. Có hỗ trợ mọi filter được công bố không?
4. Có tính tổng bản ghi không; nếu có, chính xác hay xấp xỉ?
5. Điều kiện truy cập theo tenant/người dùng được bảo vệ thế nào?

Nếu tìm kiếm toàn văn xếp hạng độ liên quan khác hẳn tra cứu đơn chính xác, **định nghĩa SearchOrdersPort riêng** có thể tốt hơn kéo mọi chức năng vào một GenericRepository với predicate và sort tùy ý.

## 14. Kiểm thử: chứng minh từ hợp đồng đến adapter thật

### 14.1. Unit test use case bằng spy port

~~~typescript
// application/orders/ListMyOrders.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { ListMyOrders } from "./ListMyOrders";
import type {
  OrderReadPort, OrderSearchQuery,
  OrderSummary, PageSlice
} from "./OrderReadContracts";

class SpyReadPort implements OrderReadPort {
  readonly queries: OrderSearchQuery[] = [];

  async search(query: OrderSearchQuery):
      Promise<PageSlice<OrderSummary>> {
    this.queries.push(query);
    return {
      items: [],
      pageIndex: query.page.index,
      pageSize: query.page.size,
      hasNext: false
    };
  }
}

test("scope theo actor đáng tin cậy và giữ filter", async () => {
  const spy = new SpyReadPort();
  await new ListMyOrders(spy).execute({
    actorId: "C-42",
    states: ["PAID", "CANCELLED"],
    minTotalVnd: 100_000n,
    pageIndex: 2,
    pageSize: 20,
    sort: { field: "CREATED_AT", direction: "DESC" }
  });

  assert.equal(spy.queries.length, 1);
  assert.equal(spy.queries[0].ownerId, "C-42");
  assert.deepEqual(
    spy.queries[0].filters.states,
    ["PAID", "CANCELLED"]
  );
  assert.equal(
    spy.queries[0].filters.minTotalVnd,
    100_000n
  );
  assert.deepEqual(spy.queries[0].page, {
    index: 2, size: 20
  });
});
~~~

Test này chứng minh use case điều phối và đặt scope, **không chứng minh adapter SQL có thật sự lọc owner_id**. Cần integration test riêng.

### 14.2. Unit test kiểm tra bất biến query

~~~typescript
// application/orders/MakeOrderQuery.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  makeOrderQuery,
  InvalidOrderSearch
} from "./MakeOrderQuery";

const base = {
  ownerId: "C-42",
  pageIndex: 0,
  pageSize: 20,
  sort: {
    field: "CREATED_AT" as const,
    direction: "DESC" as const
  }
};

test("page size vượt giới hạn bị từ chối", () => {
  assert.throws(
    () => makeOrderQuery({
      ...base, pageSize: 10_000
    }),
    InvalidOrderSearch
  );
});

test("khoảng thời gian rỗng bị từ chối", () => {
  assert.throws(
    () => makeOrderQuery({
      ...base, createdFromMs: 2000, createdBeforeMs: 2000
    }),
    InvalidOrderSearch
  );
});

test("tiền bigint vẫn giữ nguyên giá trị", () => {
  const query = makeOrderQuery({
    ...base, minTotalVnd: 2_500_000n
  });
  assert.equal(query.filters.minTotalVnd, 2_500_000n);
});
~~~

### 14.3. Integration test cho SQL và keyset

Với database kiểm thử, chuẩn bị hàng có **createdAt và total trùng nhau**, nhiều chủ sở hữu và các giá trị biên:

| Ca | Dữ liệu/điều kiện | Kết quả cần kiểm chứng |
| --- | --- | --- |
| I-01 | Đơn của A và B cùng trạng thái | Chỉ thấy đơn của actor A |
| I-02 | Lọc PAID và minTotalVnd | Đúng giao của các filter |
| I-03 | Một đơn đúng createdFromMs | Được bao gồm |
| I-04 | Một đơn đúng createdBeforeMs | Bị loại trừ |
| I-05 | Nhiều đơn cùng createdAt | Sắp xếp theo id tie-breaker ổn định |
| I-06 | size 2, có 3 đơn hợp lệ | Trả 2, hasNext=true; trang sau trả đơn còn lại |
| I-07 | Không còn dữ liệu | items rỗng, hasNext=false |
| I-08 | Total VND lớn nhưng trong giới hạn lưu trữ | Không mất chữ số khi chuyển BIGINT |
| I-09 | Driver trả trạng thái lạ/null | Adapter báo dữ liệu lỗi, không trả projection giả |
| I-10 | Sort request không hợp lệ | Bị từ chối, không lọt SQL expression bất kỳ |
| I-11 | Cursor qua hàng trùng timestamp | Không bỏ sót hàng ở ranh giới |
| I-12 | Cursor thuộc actor A được dùng bởi B | Bị từ chối hoặc không thể vượt scope B |
| I-13 | Dữ liệu mới xuất hiện giữa hai trang offset | Ghi nhận tính nhất quán thực tế, không kỳ vọng snapshot |

Integration test nên sử dụng cơ chế transaction/isolation và kiểu dữ liệu **giống môi trường thực tế**, vì nhiều lỗi về BIGINT, NULL, ORDER BY, collation, index hoặc query plan không xuất hiện ở fake repository.

### 14.4. Test HTTP controller và presenter

Controller phải kiểm tra:

1. Thiếu principal: không gọi use case, trả 401.
2. page âm, size bằng 0, size vượt mức, page không phải số nguyên: từ chối đúng.
3. sort chứa tên cột lạ hoặc biểu thức SQL: bị chặn.
4. Query parameter trùng lặp/array hoặc chuỗi quá dài: không bị type confusion.
5. ownerId do client đưa vào không được dùng để thay actor đã xác thực.
6. Created-date với timezone được chọn phải được chuyển thành khoảng instant đúng hợp đồng.

Presenter phải kiểm tra:

1. Chuyển totalVnd bigint thành chuỗi decimal và mã tiền tệ VND.
2. Giữ pageIndex/pageSize/hasNext đúng nghĩa.
3. Không serialize nguyên ORM row hoặc dữ liệu riêng tư của owner.
4. Chỉ phát nextCursor nếu có nextPosition và token đã được ký/giới hạn hợp lệ.

### 14.5. Architecture test cho Dependency Rule

~~~text
domain/*       KHÔNG import application, HTTP, ORM, SQL adapter
application/*  KHÔNG import Spring Pageable/Page, JPA Criteria,
               Prisma, TypeORM, SQL driver, adapters/*
adapters/db/*  CÓ THỂ import application/domain và database framework
adapters/http/* CÓ THỂ import application và HTTP framework
bootstrap/*    CÓ THỂ import concrete implementations
~~~

Trong Java có thể dùng ArchUnit; trong TypeScript dùng dependency-cruiser hoặc quy tắc import của ESLint. Không đủ chỉ đặt interface vào package application nếu chữ ký của nó **vẫn trả kiểu Page/JpaEntity của framework**.

## 15. Các anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Repository port nhận Pageable/Specification của ORM | Application phụ thuộc framework | Kiểu PageSpec/Filter/Sort thuần |
| Trả JPA/Prisma entity cho màn hình | Rò schema, lazy load và dữ liệu nhạy cảm | Read projection có trường rõ ràng |
| Nối raw ORDER BY từ query string | SQL injection và truy vấn mất kiểm soát | Allowlist cột/hướng sort |
| pageSize không giới hạn | DoS, tốn RAM/CPU/băng thông | Ràng buộc size và độ sâu |
| ORDER BY chỉ createdAt | Hàng cùng thời điểm không có thứ tự xác định | Tie-breaker id duy nhất |
| Dùng OFFSET rất sâu không đo chi phí | Query chậm khó dự đoán | Giới hạn độ sâu, đánh giá keyset |
| Mọi trang đều chạy COUNT(*) | Tốn tài nguyên, count có thể lệch | PageSlice + hasNext, count có điều kiện |
| Cursor chỉ Base64 không ký | Client sửa được vị trí, scope | HMAC/codec được kiểm thử |
| Cursor áp với filter khác | Bỏ sót/lặp hàng | Filter/sort fingerprint |
| Scope đọc dựa vào ownerId của client | Rò dữ liệu người dùng/tenant | Scope từ principal, áp dụng trong SQL |
| Dùng float cho tiền | Mất chính xác, sai filter | bigint/decimal exact |
| Dùng sort key mutable cho đồng bộ cần snapshot | Trùng/mất hàng giữa các trang | Khóa bất biến, watermark/snapshot |
| Lỗi DB bị chuyển thành “không có dữ liệu” | Giấu sự cố hạ tầng | Phân loại lỗi riêng |
| JOIN một-nhiều rồi LIMIT trực tiếp | Nhân bản hàng, trang sai đơn vị | Phân trang ID/đọc projection |
| GenericRepository nhận raw predicate mọi nơi | Không có ngữ nghĩa và giới hạn | Port chuyên trách theo use case |

## 16. Checklist khi thiết kế một truy vấn mới

1. **Mô tả nhu cầu tìm kiếm** theo ngôn ngữ nghiệp vụ: ai xem, lọc gì, sắp xếp gì, UX muốn “trang 2” hay “tải thêm”?
2. **Định nghĩa scope bắt buộc:** owner, tổ chức, tenant hoặc quyền khác lấy từ nguồn tin cậy.
3. **Thiết kế read model tối thiểu:** chỉ chứa dữ liệu cần trả; phân biệt projection với aggregate.
4. **Định nghĩa Filter, Sort, PageSpec/CursorPosition thuần:** enum/VO, quy ước NULL, khoảng thời gian, tiền và giới hạn.
5. **Chọn chiến lược phân trang:** offset cho truy cập trang bất kỳ, cursor cho tiến trình theo vị trí; ghi nhận đặc tính consistency.
6. **Bảo đảm thứ tự xác định:** thêm tie-breaker duy nhất, thống nhất collation và hướng sắp xếp.
7. **Định nghĩa kết quả port:** hasNext, cursor hay count theo nhu cầu thực; không kế thừa kiểu framework.
8. **Viết SQL/ORM adapter:** parameter binding, sort allowlist, mapping dữ liệu exact, xử lý NULL/lỗi và index.
9. **Thiết kế HTTP adapter:** parse có kiểm soát, giới hạn request/cursor, bảo vệ danh tính và mã lỗi.
10. **Kiểm thử hợp đồng:** unit test query/use case, integration test adapter, test bảo mật, concurrency và dependency rule.
11. **Đo hiệu năng thực tế:** query plan, số hàng scan, độ trễ p95/p99, memory, số lần truy vấn; điều chỉnh index/chính sách theo số liệu.

Một hệ thống nhỏ có thể chỉ cần một read port và một mapper. Không phải mọi truy vấn đều cần framework query specification riêng. Mục tiêu là **ranh giới thay đổi hợp lý**, không phải tăng số lượng abstraction.

## 17. Bài tập vận dụng: lịch sử giao dịch ví điện tử

Một ứng dụng ví cần GET /me/transactions với các chức năng:

- Lọc giao dịch CREDIT hoặc DEBIT.
- Lọc theo khoảng ngày lịch do người dùng chọn trong múi giờ của họ.
- Lọc số tiền tối thiểu VND.
- Sắp xếp thời gian ghi sổ mới nhất trước.
- Dùng cursor để tải nhiều trang vì dữ liệu lớn và liên tục tăng.

Giả định nghiệp vụ: người dùng chỉ được xem ví mà họ sở hữu hoặc được cấp quyền đọc; ID giao dịch ghi sổ không đổi; số tiền phải chính xác; client có thể gửi lại cursor cũ hoặc cố ý sửa token.

**Yêu cầu thực hành:**

1. Thiết kế TransactionFilters, TransactionCursorPosition, TransactionSummary, CursorSlice và TransactionReadPort hoàn toàn độc lập framework.
2. Phân biệt **ngày lịch** người dùng chọn với **instant UTC** dùng để lọc bookedAt; nêu rõ ranh giới chuyển đổi timezone.
3. Thiết kế input boundary bảo đảm wallet/tenant scope được xác thực và áp dụng vào query; không tin walletId tự khai.
4. Viết điều kiện keyset cho booked_at_ms DESC, transaction_id DESC, gồm trường hợp cùng timestamp.
5. Thiết kế cursor token có version, position, sortId, filter fingerprint, subject binding, expiry và chữ ký.
6. Nêu ít nhất tám test: cùng timestamp, nhiều ví, amount exact, khoảng thời gian, token bị sửa, filter thay đổi, hàng mới chèn vào và lỗi dữ liệu lưu trữ.
7. Giải thích vì sao báo cáo đối soát yêu cầu dữ liệu bất biến phải dùng snapshot/watermark hoặc cơ chế ledger phù hợp, không chỉ cursor.

### Hướng giải tham khảo

Application dùng TransactionFilters với loại giao dịch, số tiền exact và khoảng instant **[from, before)**. Inbound adapter kiểm tra timezone IANA và chuyển ngày lịch theo quy tắc sản phẩm thành khoảng instant; use case áp dụng quyền đọc ví rồi gắn scope tin cậy vào TransactionReadPort. Persistence adapter dùng truy vấn keyset với điều kiện **booked_at_ms nhỏ hơn cursor hoặc bằng thời điểm và transaction_id nhỏ hơn ID cursor**, kết hợp mọi filter và owner scope.

HTTP adapter xác minh chữ ký và fingerprint của cursor trước khi cung cấp vị trí thuần cho use case; presenter tạo token tiếp theo và trả số tiền ở dạng machine-readable chính xác. Nếu cần một danh sách giao dịch cố định cho kiểm toán, phải dùng khả năng snapshot hoặc watermark có ngữ nghĩa thích hợp với ledger.

## Ghi nhớ

**Truy vấn, phân trang và sắp xếp là nhu cầu của ứng dụng; SQL, ORM Pageable và cursor token là chi tiết triển khai.** Thiết kế Filter, Sort, PageSpec, CursorPosition và PageSlice bằng kiểu dữ liệu độc lập framework; gắn phạm vi truy cập theo danh tính tin cậy, bảo đảm thứ tự xác định và giới hạn chi phí. Persistence adapter ánh xạ chúng thành truy vấn an toàn; HTTP adapter kiểm tra input/token; presenter định dạng kết quả. Khi giữ hướng phụ thuộc mã nguồn theo **Dependency Rule**, hệ thống có thể thay database, ORM, framework và kênh giao tiếp mà không viết lại chính sách đọc dữ liệu.
