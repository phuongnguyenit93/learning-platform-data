# Truyền cấu hình và dịch vụ phụ thuộc qua đầu vào tường minh

Một hàm nhìn qua có thể chỉ nhận một giá trị nhưng vẫn phụ thuộc vào **cấu hình môi trường**, **đồng hồ hệ thống**, **biến toàn cục**, **cơ sở dữ liệu** hoặc **dịch vụ mạng**. Các phụ thuộc không xuất hiện trong chữ ký hàm khiến việc suy luận, kiểm thử và tái sử dụng trở nên khó khăn: cùng một lời gọi có thể trả kết quả khác nhau tùy vào trạng thái bên ngoài.

Trong chương **Trạng thái và tác dụng phụ** của module **FUNCTIONAL_PROGRAMMING**, ta xem cách **truyền cấu hình và dịch vụ qua đầu vào tường minh** như một kỹ thuật quan trọng để tách *logic tính toán* khỏi *nơi lấy dữ liệu và thực hiện I/O*. Đây là một hình thức **dependency injection (DI)** theo phong cách hàm: thay vì để hàm tự tìm phụ thuộc ẩn, nơi gọi cung cấp đúng những giá trị hoặc khả năng mà hàm cần.

**Lưu ý về tính thuần túy:** truyền một dịch vụ truy cập cơ sở dữ liệu qua tham số làm phụ thuộc **hiển lộ**, nhưng **không** tự biến hàm gọi dịch vụ đó thành pure function. Mục tiêu là biết phụ thuộc nằm ở đâu, cô lập tác dụng phụ, bảo đảm logic thuần túy nhận đủ đầu vào và thiết kế ranh giới thực thi rõ ràng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **phụ thuộc ẩn** vào cấu hình, thời gian, ngẫu nhiên, I/O và trạng thái chia sẻ.
2. Phân biệt **truyền dữ liệu cấu hình** với **truyền một dịch vụ có khả năng gây tác dụng phụ**.
3. Thiết kế chữ ký hàm dùng kiểu bất biến và các **port/service interface** nhỏ để diễn đạt nhu cầu rõ ràng.
4. Xây dựng một luồng **functional core – imperative shell**: quyết định nghiệp vụ thuần túy, còn adapter thực hiện I/O.
5. Sử dụng **parameter injection**, **factory/closure injection** và **composition root** đúng mục đích.
6. Kiểm thử một cách xác định bằng fake clock, fake repository và cấu hình được truyền riêng cho từng tình huống.
7. Nhận biết các đánh đổi về vòng đời phụ thuộc, song song, cấu hình bí mật, xử lý lỗi và thiết kế quá trừu tượng.

## 1. Phụ thuộc ẩn xuất hiện ở đâu?

Xét một hàm tính phí giao hàng dựa trên ngưỡng miễn phí:

~~~ts
// Ví dụ cố ý có phụ thuộc ẩn.
const GLOBAL_CONFIG = { freeShippingFrom: 500_000 };

function shippingFee(subtotal: number): number {
  return subtotal >= GLOBAL_CONFIG.freeShippingFrom ? 0 : 30_000;
}
~~~

Chữ ký **shippingFee(subtotal)** gợi ý kết quả chỉ phụ thuộc subtotal. Nhưng thực tế, công thức còn đọc **GLOBAL_CONFIG.freeShippingFrom**. Nếu cấu hình bị thay đổi trong khi chạy, cùng một subtotal có thể dẫn đến kết quả khác:

~~~ts
console.log(shippingFee(450_000)); // 30000
GLOBAL_CONFIG.freeShippingFrom = 400_000;
console.log(shippingFee(450_000)); // 0
~~~

Đây không chỉ là vấn đề “có biến toàn cục”. Điều đáng quan tâm là **đầu vào thực tế không được biểu đạt đầy đủ**.

Một hàm khác có thể đọc đồng hồ:

~~~ts
function greeting(): string {
  return new Date().getHours() < 12
    ? "Chào buổi sáng"
    : "Chào buổi chiều";
}
~~~

Một hàm nữa tự gọi network:

~~~ts
async function loadProfile(id: string): Promise<unknown> {
  const response = await fetch("/api/profiles/" + encodeURIComponent(id));
  if (!response.ok) throw new Error("Không tải được hồ sơ");
  return response.json();
}
~~~

Ba hàm trên khác nhau về loại phụ thuộc nhưng cùng đặt câu hỏi cho người đọc: **nó cần những gì ngoài tham số đang thấy?**

| Phụ thuộc | Ví dụ nguồn ẩn | Hệ quả thường gặp |
| --- | --- | --- |
| Cấu hình | process.env, biến module, cấu hình singleton | Khó tái hiện kết quả theo môi trường |
| Thời gian | Date.now(), new Date() | Bài kiểm thử phụ thuộc giờ chạy |
| Ngẫu nhiên/ID | Math.random(), UUID generator | Khó tái lập dữ liệu đầu ra |
| Dữ liệu ngoài | Database, fetch, hệ thống tệp | Cần mạng hoặc tài nguyên thật khi kiểm thử |
| Quan sát/ghi log | console, hệ thống telemetry | Có tác dụng phụ dù giá trị trả về đúng |
| Trạng thái chia sẻ | Cache mutable, singleton, biến toàn cục | Các lời gọi ảnh hưởng lẫn nhau |

Giải pháp của bài này là **chỉ rõ nhu cầu của hàm và đưa nguồn cung cấp nhu cầu đó ra bên ngoài**.

## 2. Hai kiểu truyền phụ thuộc phải phân biệt

### 2.1. Truyền giá trị cấu hình: một đầu vào dữ liệu

~~~ts
type ShippingPolicy = Readonly<{
  freeShippingFrom: number;
  standardFee: number;
}>;

function calculateShipping(
  subtotal: number,
  policy: ShippingPolicy,
): number {
  return subtotal >= policy.freeShippingFrom
    ? 0
    : policy.standardFee;
}

const defaultPolicy: ShippingPolicy = {
  freeShippingFrom: 500_000,
  standardFee: 30_000,
};

console.log(calculateShipping(450_000, defaultPolicy)); // 30000
~~~

Ở đây, hàm nhận **toàn bộ dữ kiện cần thiết**. Khi policy và subtotal không đổi, hàm không đọc hay sửa trạng thái ngoài; nó có thể là **pure function**. Giá trị trả về có thể suy luận từ đầu vào, và việc kiểm thử không cần mô phỏng môi trường.

~~~ts
const campaignPolicy: ShippingPolicy = {
  freeShippingFrom: 400_000,
  standardFee: 20_000,
};

console.log(calculateShipping(450_000, campaignPolicy)); // 0
~~~

Cấu hình trở thành **một phần của mô hình nghiệp vụ**. Hai chính sách được biểu diễn thành hai giá trị độc lập; không cần sửa một biến chung rồi khôi phục giá trị cũ.

### 2.2. Truyền dịch vụ: một đầu vào biểu diễn khả năng

~~~ts
type Profile = Readonly<{
  id: string;
  name: string;
}>;

type ProfileReader = Readonly<{
  findById: (id: string) => Promise<Profile | null>;
}>;

async function displayProfile(
  id: string,
  profiles: ProfileReader,
): Promise<string> {
  const profile = await profiles.findById(id);
  return profile === null
    ? "Không tìm thấy"
    : "Xin chào " + profile.name;
}
~~~

Hàm displayProfile không còn biết chi tiết **đọc từ HTTP, SQL hay dữ liệu giả**. Nó chỉ yêu cầu một khả năng: **findById**. Đây là **phụ thuộc được truyền tường minh**.

Tuy nhiên, displayProfile vẫn là **hàm bất đồng bộ có thể thực hiện I/O** qua profiles.findById. Nó **không thuần túy** chỉ vì phụ thuộc đi qua tham số. Để giữ phần logic thuần, ta có thể tách bước định dạng:

~~~ts
function formatProfile(profile: Profile | null): string {
  return profile === null
    ? "Không tìm thấy"
    : "Xin chào " + profile.name;
}

async function displayProfileSeparated(
  id: string,
  profiles: ProfileReader,
): Promise<string> {
  const profile = await profiles.findById(id);
  return formatProfile(profile);
}
~~~

**formatProfile** chỉ xử lý dữ liệu và có thể kiểm thử độc lập. **displayProfileSeparated** là lớp điều phối có tác dụng phụ thông qua dịch vụ. Cách phân chia này minh họa nguyên tắc **functional core – imperative shell**.

### 2.3. Tóm tắt hai kiểu phụ thuộc

| Kiểu phụ thuộc | Đầu vào tường minh | Có thể thuần túy? | Ví dụ |
| --- | --- | --- | --- |
| Giá trị bất biến | policy, quy tắc, ngưỡng, trạng thái tại thời điểm xác định | Có, nếu hàm chỉ tính toán | calculateShipping(subtotal, policy) |
| Khả năng/dịch vụ | clock.now, repository.find, logger.write | Bản thân lời gọi dịch vụ có thể gây hiệu ứng | displayProfile(id, profiles) |
| Kết quả đã đọc từ dịch vụ | profile, timestamp, dữ liệu cấu hình đã giải mã | Có, khi chỉ tính trên các giá trị này | formatProfile(profile) |

Điểm quan trọng: **truyền dữ liệu** và **truyền cách truy cập dữ liệu** là hai lựa chọn thiết kế khác nhau. Nếu phép tính chỉ cần một số timestamp, hãy cân nhắc truyền **timestamp** thay vì truyền cả đối tượng Clock.

## 3. Pure function và ranh giới chức năng

Trong thiết kế phong cách hàm, hãy bắt đầu bằng câu hỏi: **phần nào của bài toán có thể diễn đạt như một hàm từ dữ liệu sang dữ liệu?**

Ví dụ một khuyến mại chỉ có hiệu lực trước hạn:

~~~ts
type Promotion = Readonly<{
  discountRate: number;
  expiresAtMs: number;
}>;

function discountAmount(
  subtotal: number,
  promotion: Promotion,
  nowMs: number,
): number {
  const active = nowMs < promotion.expiresAtMs;
  return active ? subtotal * promotion.discountRate : 0;
}

const promotion: Promotion = {
  discountRate: 0.1,
  expiresAtMs: Date.UTC(2030, 0, 1),
};

const result = discountAmount(
  200_000,
  promotion,
  Date.UTC(2029, 11, 31),
);
console.log(result); // 20000
~~~

**nowMs** là **dữ liệu** truyền vào, không phải lệnh yêu cầu đọc thời gian. Vì thế discountAmount có thể được kiểm tra với bất kỳ thời điểm giả định nào, không phụ thuộc đồng hồ máy đang chạy.

Phần điều phối có quyền lấy timestamp:

~~~ts
type Clock = Readonly<{
  nowMs: () => number;
}>;

function calculateDiscountNow(
  subtotal: number,
  promotion: Promotion,
  clock: Clock,
): number {
  return discountAmount(subtotal, promotion, clock.nowMs());
}

const systemClock: Clock = {
  nowMs: () => Date.now(),
};
~~~

**calculateDiscountNow** gọi clock.nowMs(), nên kết quả phụ thuộc nguồn thời gian được cung cấp. Clock có thể là dịch vụ có tác dụng phụ hoặc có trạng thái; đây là lớp **adapter/điều phối**, không còn là hàm thuần túy theo nghĩa chặt.

### Vì sao không luôn truyền toàn bộ Clock?

Nếu một bộ quy tắc chỉ cần kiểm tra **một lần** tại một thời điểm, cách rõ nhất thường là **đọc đồng hồ một lần tại ranh giới** rồi truyền cùng một nowMs vào mọi phép tính:

~~~ts
function evaluateCampaign(
  subtotal: number,
  promotion: Promotion,
  nowMs: number,
): Readonly<{ discount: number; active: boolean }> {
  return {
    discount: discountAmount(subtotal, promotion, nowMs),
    active: nowMs < promotion.expiresAtMs,
  };
}

function evaluateCampaignAtRequestTime(
  subtotal: number,
  promotion: Promotion,
  clock: Clock,
) {
  const nowMs = clock.nowMs(); // Chụp một thời điểm cho toàn bộ quyết định.
  return evaluateCampaign(subtotal, promotion, nowMs);
}
~~~

Nếu các hàm con tự gọi clock riêng, yêu cầu nghiệp vụ có thể nhận **những thời điểm hơi khác nhau**, nhất là gần hạn kết thúc. Một **snapshot đầu vào tường minh** giúp kết quả nhất quán hơn.

## 4. Dependency Injection theo phong cách hàm

**Dependency injection** không đòi hỏi container, decorator hay framework. Cốt lõi là **nơi sử dụng phụ thuộc không tự quyết định phải tạo phụ thuộc bằng cách nào**.

Có ba hình thức thường gặp.

### 4.1. Parameter injection: truyền ở mỗi lời gọi

~~~ts
function formatAmount(
  amount: number,
  config: Readonly<{ currencySymbol: string }>,
): string {
  return amount + " " + config.currencySymbol;
}

formatAmount(300, { currencySymbol: "VND" });
formatAmount(300, { currencySymbol: "USD" });
~~~

Ưu điểm: phụ thuộc hiện rõ tại mọi call site, dễ đọc và dễ thay thế. Nhược điểm: nếu một nhóm hàm cùng cần nhiều phụ thuộc, chữ ký có thể dài và lặp lại.

### 4.2. Factory injection: cấp phụ thuộc một lần rồi trả hàm

~~~ts
type AmountConfig = Readonly<{
  currencySymbol: string;
}>;

function createFormatter(config: AmountConfig) {
  return (amount: number): string =>
    amount + " " + config.currencySymbol;
}

const formatVnd = createFormatter({ currencySymbol: "VND" });
console.log(formatVnd(300)); // "300 VND"
~~~

**Closure** của hàm trả về giữ quyền truy cập đến config. Đây vẫn là **phụ thuộc được cấp tường minh tại thời điểm tạo**: nó không tự tìm trong biến toàn cục.

Tuy vậy, có một điểm cần nhận biết:

~~~ts
const mutableConfig = { currencySymbol: "VND" };
const formatter = createFormatter(mutableConfig);

mutableConfig.currencySymbol = "USD";
console.log(formatter(300)); // "300 USD"
~~~

Readonly trong TypeScript chỉ hạn chế **các thao tác sửa thông qua tham chiếu được gắn kiểu Readonly**; nó **không tự đóng băng đối tượng ở runtime**. Nếu cấu hình có thể bị thay đổi bên ngoài, closure có thể vẫn nhìn thấy giá trị mới. Khi cần snapshot, dùng đối tượng cấu hình thực sự bất biến hoặc sao chép các giá trị cần thiết vào closure:

~~~ts
function createStableFormatter(config: AmountConfig) {
  const symbol = config.currencySymbol;
  return (amount: number): string => amount + " " + symbol;
}
~~~

### 4.3. Dependency record: gom đúng nhóm khả năng cần thiết

~~~ts
type AuditLogger = Readonly<{
  info: (message: string) => void;
}>;

type Dependencies = Readonly<{
  clock: Clock;
  logger: AuditLogger;
}>;

function createAuditedOperation(deps: Dependencies) {
  return (operationName: string): number => {
    const startedAt = deps.clock.nowMs();
    deps.logger.info("Bắt đầu: " + operationName);
    return startedAt;
  };
}
~~~

Đối tượng deps làm nhóm phụ thuộc **có tên**. Tuy nhiên, đây chỉ là phép gom hình thức; hàm trả về **không còn thuần túy** vì gọi clock/logger.

Một thiết kế tốt nên có **phụ thuộc nhỏ nhất cần thiết**, ví dụ Clock và AuditLogger, thay vì truyền một đối tượng **AppContext** khổng lồ chứa database, HTTP client, cache, toàn bộ cấu hình và mọi dịch vụ trong hệ thống.

## 5. Functional core – imperative shell: ví dụ đặt hàng

Đây là mô hình hữu ích khi chương trình vừa cần nghiệp vụ rõ ràng vừa không tránh được I/O:

~~~mermaid
flowchart TB
    A["Yêu cầu / sự kiện đầu vào"] --> B["Imperative shell: đọc dữ liệu, cấu hình, thời gian"]
    B --> C["Functional core: quyết định thuần túy"]
    C --> D["Kết quả: dữ liệu và quyết định"]
    D --> E["Imperative shell: lưu / ghi log / gửi phản hồi"]
~~~

Ta sẽ triển khai một ví dụ tối giản: xác định một yêu cầu đặt hàng có hợp lệ không, tính tổng tiền và chỉ khi hợp lệ mới lưu qua repository.

### 5.1. Định nghĩa dữ liệu và quy tắc thuần túy

~~~ts
type OrderItem = Readonly<{
  productId: string;
  unitPriceCents: bigint;
  quantity: bigint;
}>;

type OrderPolicy = Readonly<{
  maxItems: number;
  freeShippingFromCents: bigint;
  shippingFeeCents: bigint;
}>;

type OrderSummary = Readonly<{
  subtotalCents: bigint;
  shippingCents: bigint;
  totalCents: bigint;
}>;

type Decision<T> =
  | Readonly<{ tag: "accepted"; value: T }>
  | Readonly<{ tag: "rejected"; reason: string }>;

function calculateOrder(
  items: readonly OrderItem[],
  policy: OrderPolicy,
): Decision<OrderSummary> {
  if (items.length === 0) {
    return { tag: "rejected", reason: "Đơn hàng trống" };
  }
  if (items.length > policy.maxItems) {
    return { tag: "rejected", reason: "Vượt số dòng hàng cho phép" };
  }
  if (
    items.some(item =>
      item.quantity <= 0n ||
      item.unitPriceCents < 0n ||
      item.productId.trim() === "",
    )
  ) {
    return { tag: "rejected", reason: "Dòng hàng không hợp lệ" };
  }

  const subtotalCents = items.reduce(
    (sum, item) => sum + item.unitPriceCents * item.quantity,
    0n,
  );
  const shippingCents =
    subtotalCents >= policy.freeShippingFromCents
      ? 0n
      : policy.shippingFeeCents;

  return {
    tag: "accepted",
    value: {
      subtotalCents,
      shippingCents,
      totalCents: subtotalCents + shippingCents,
    },
  };
}
~~~

Hàm calculateOrder chỉ phụ thuộc vào items và policy, không đọc thời gian, database hoặc biến toàn cục. Việc sử dụng bigint nhằm minh họa phép tính số nguyên trên **đơn vị tiền nhỏ nhất**; mã ứng dụng thực tế còn cần quy tắc tiền tệ, làm tròn, giới hạn số lượng và xác thực policy.

### 5.2. Khai báo port lưu dữ liệu

~~~ts
type StoredOrder = Readonly<{
  id: string;
  totalCents: bigint;
}>;

type OrderRepository = Readonly<{
  save: (order: StoredOrder) => Promise<void>;
}>;

type IdGenerator = Readonly<{
  nextId: () => string;
}>;

type OrderLogger = Readonly<{
  info: (message: string) => void;
  error: (message: string) => void;
}>;

type OrderDependencies = Readonly<{
  repository: OrderRepository;
  ids: IdGenerator;
  logger: OrderLogger;
}>;
~~~

Các kiểu này mô tả **năng lực** cần dùng. Không có dòng nào nói “phải dùng SQL” hoặc “phải dùng một logging framework cụ thể”. TypeScript dùng **structural typing**, nên bất kỳ đối tượng nào có các hàm phù hợp đều có thể đóng vai trò implementation.

### 5.3. Shell điều phối qua phụ thuộc được truyền vào

~~~ts
type PlaceOrderResult =
  | Readonly<{ tag: "placed"; id: string; totalCents: bigint }>
  | Readonly<{ tag: "rejected"; reason: string }>;

function createPlaceOrder(
  policy: OrderPolicy,
  deps: OrderDependencies,
) {
  return async (
    items: readonly OrderItem[],
  ): Promise<PlaceOrderResult> => {
    const decision = calculateOrder(items, policy);

    if (decision.tag === "rejected") {
      return decision;
    }

    const id = deps.ids.nextId();
    const totalCents = decision.value.totalCents;

    await deps.repository.save({ id, totalCents });
    deps.logger.info("Đã lưu đơn hàng " + id);

    return { tag: "placed", id, totalCents };
  };
}
~~~

**createPlaceOrder** nhận chính sách và phụ thuộc ở lúc tạo hàm, sau đó trả một hàm điều phối. Phần calculateOrder vẫn thuần túy; hàm trả về có thể gây tác dụng phụ qua ID generator, repository và logger.

**Không nên suy rằng thao tác lưu luôn thành công:** ví dụ để ngoại lệ từ repository.save đi ra ngoài. Một API sản xuất có thể chuyển lỗi cơ sở dữ liệu thành **Result** hoặc lỗi typed riêng, nhưng phải phân biệt lỗi nghiệp vụ (rejected) với lỗi vận hành (lưu thất bại). Ghi log thành công được đặt **sau await save**; nếu save ném lỗi, sẽ không có log “Đã lưu”.

### 5.4. Nơi tạo phụ thuộc thật: composition root

~~~ts
// Các adapter dưới đây minh họa lớp khởi tạo ứng dụng.
const inMemory: StoredOrder[] = [];

const repository: OrderRepository = {
  save: async order => {
    inMemory.push(order);
  },
};

let nextNumber = 1;
const ids: IdGenerator = {
  nextId: () => "O-" + nextNumber++,
};

const logger: OrderLogger = {
  info: message => console.log(message),
  error: message => console.error(message),
};

const orderPolicy: OrderPolicy = {
  maxItems: 10,
  freeShippingFromCents: 500_000n,
  shippingFeeCents: 30_000n,
};

const placeOrder = createPlaceOrder(orderPolicy, {
  repository,
  ids,
  logger,
});

// Chỉ khi gọi placeOrder, shell mới chạy.
// await placeOrder([{ productId: "A", unitPriceCents: 250_000n, quantity: 2n }]);
~~~

**Composition root** là nơi ứng dụng quyết định dùng implementation nào và ghép phụ thuộc vào nhau. Trong ví dụ này, repository là bộ nhớ; ở production, có thể là adapter SQL hoặc HTTP **cùng hợp đồng**. Phần calculateOrder không cần đổi.

**Quan trọng:** repository bộ nhớ ở ví dụ chỉ minh họa cách ghép phụ thuộc, không phải mô hình lưu trữ sản xuất: thiếu độ bền, khóa đồng thời, transaction, xác thực dữ liệu và cơ chế phục hồi.

## 6. Kiểm thử không cần môi trường thật

### 6.1. Kiểm thử core bằng dữ liệu

~~~ts
const policy: OrderPolicy = {
  maxItems: 3,
  freeShippingFromCents: 300n,
  shippingFeeCents: 20n,
};

const accepted = calculateOrder(
  [{ productId: "A", unitPriceCents: 100n, quantity: 2n }],
  policy,
);

console.assert(accepted.tag === "accepted");
if (accepted.tag === "accepted") {
  console.assert(accepted.value.totalCents === 220n);
}

const rejected = calculateOrder([], policy);
console.assert(rejected.tag === "rejected");
~~~

Không cần database, đồng hồ hoặc logger vì hàm lõi chỉ nhận dữ liệu. Hai lần gọi với cùng dữ liệu bất biến tạo cùng quyết định.

### 6.2. Kiểm thử shell bằng fake dependencies

~~~ts
async function testPlaceOrder(): Promise<void> {
  const saved: StoredOrder[] = [];
  const messages: string[] = [];

  const deps: OrderDependencies = {
    repository: {
      save: async order => {
        saved.push(order);
      },
    },
    ids: {
      nextId: () => "TEST-001",
    },
    logger: {
      info: message => { messages.push(message); },
      error: message => { messages.push("ERR: " + message); },
    },
  };

  const place = createPlaceOrder(policy, deps);
  const result = await place([
    { productId: "A", unitPriceCents: 200n, quantity: 2n },
  ]);

  console.assert(result.tag === "placed");
  console.assert(saved.length === 1);
  console.assert(saved[0]?.id === "TEST-001");
  console.assert(saved[0]?.totalCents === 400n);
  console.assert(messages.length === 1);
}
~~~

Fake repository lưu bản ghi vào mảng trong bài kiểm thử; fake ID generator trả ID cố định. Test có thể xác minh cả **giá trị trả về** lẫn **tác dụng phụ đã thực hiện qua port**. Không cần sửa biến cấu hình toàn cục hoặc chặn một singleton.

### 6.3. Kiểm tra “không gọi dịch vụ” ở nhánh không hợp lệ

~~~ts
async function testRejectedOrderDoesNotSave(): Promise<void> {
  let saveCalls = 0;
  let idCalls = 0;

  const deps: OrderDependencies = {
    repository: {
      save: async () => { saveCalls += 1; },
    },
    ids: {
      nextId: () => {
        idCalls += 1;
        return "TEST";
      },
    },
    logger: {
      info: () => {},
      error: () => {},
    },
  };

  const place = createPlaceOrder(policy, deps);
  const result = await place([]);

  console.assert(result.tag === "rejected");
  console.assert(saveCalls === 0);
  console.assert(idCalls === 0);
}
~~~

Bài kiểm thử này không chỉ hỏi “đầu ra là gì?” mà còn hỏi **hành động nào không được phép xảy ra**. Đó là giá trị lớn của ranh giới phụ thuộc tường minh đối với nghiệp vụ có tác dụng phụ.

## 7. Truyền phụ thuộc cho đồng hồ, ngẫu nhiên và ID

Một trong những nguồn gây kiểm thử không ổn định là **thời gian thực**:

~~~ts
function isExpired(expiresAtMs: number, nowMs: number): boolean {
  return nowMs >= expiresAtMs;
}

const expiresAtMs = 1_800_000;
console.assert(isExpired(expiresAtMs, 1_799_999) === false);
console.assert(isExpired(expiresAtMs, 1_800_000) === true);
~~~

Hàm isExpired là thuần túy vì thời gian được cung cấp như một giá trị. Khi cần đọc đồng hồ:

~~~ts
type TimeSource = Readonly<{
  nowMs: () => number;
}>;

function hasExpired(
  expiresAtMs: number,
  clock: TimeSource,
): boolean {
  return isExpired(expiresAtMs, clock.nowMs());
}

const fakeClock: TimeSource = { nowMs: () => 1_800_000 };
console.log(hasExpired(expiresAtMs, fakeClock)); // true
~~~

Tương tự, nếu một hàm cần **ngẫu nhiên**, nên truyền giá trị đã sinh hoặc một giao diện cung cấp giá trị ngẫu nhiên. Tuy nhiên, **không dùng một fake generator dự đoán được thay cho bộ sinh số an toàn trong các mục đích bảo mật**, và không mặc định mọi mã định danh có thể thay bằng một bộ đếm trong production.

### Bảng chọn loại đầu vào

| Nhu cầu của logic | Phụ thuộc nên ưu tiên cho pure core | Phụ thuộc cấp cho shell |
| --- | --- | --- |
| Kiểm tra hết hạn | nowMs: number | clock.nowMs() |
| Tính giá sau khuyến mại | discountRate, policy | provider đọc cấu hình |
| Chọn ngẫu nhiên theo giá trị đã rút | randomValue: number trong miền được định nghĩa | nguồn ngẫu nhiên phù hợp |
| Gắn mã định danh | id: string đã được tạo | IdGenerator |
| Định dạng hồ sơ | profile: Profile \| null | ProfileReader |
| Ra quyết định ghi dữ liệu | Command/Decision thuần túy | Repository.execute/save |

Tách **dữ liệu đã được lấy** khỏi **dịch vụ lấy dữ liệu** thường giúp phần quy tắc đơn giản hơn.

## 8. Vòng đời phụ thuộc và cấu hình phải rõ ràng

Truyền phụ thuộc tường minh giải quyết vấn đề “hàm dùng cái gì?”. Nhưng ứng dụng còn phải quyết định “phụ thuộc được tạo khi nào?” và “được chia sẻ tới đâu?”.

### 8.1. Cấu hình ứng dụng, yêu cầu và người dùng

Ví dụ:

- **App-scoped:** điểm cuối dịch vụ, giá trị mặc định đã kiểm tra, policy ít thay đổi.
- **Request-scoped:** requestId, thời điểm nhận yêu cầu, thông tin tenant/người dùng đã xác thực, phiên bản cấu hình áp dụng cho request.
- **Operation-scoped:** một transaction, bộ đếm tạm, bộ nhớ đệm chỉ dùng cho một phép tính.

Không nên đưa **requestId** hoặc **tenantId** vào biến toàn cục mutable. Nếu hai yêu cầu chạy xen kẽ, thông tin của yêu cầu này có thể rò vào yêu cầu kia.

~~~ts
type RequestContext = Readonly<{
  requestId: string;
  tenantId: string;
  nowMs: number;
}>;

function auditLabel(
  context: RequestContext,
  action: string,
): string {
  return "[" + context.tenantId + "/" + context.requestId + "] " + action;
}

const a: RequestContext = {
  requestId: "r-a",
  tenantId: "team-a",
  nowMs: 1000,
};
const b: RequestContext = {
  requestId: "r-b",
  tenantId: "team-b",
  nowMs: 2000,
};

console.log(auditLabel(a, "Create")); // [team-a/r-a] Create
console.log(auditLabel(b, "Create")); // [team-b/r-b] Create
~~~

Với đầu vào tường minh, các phép tính độc lập không phải tranh nhau một biến “currentTenant” dùng chung. Nhưng điều đó **không tự bảo đảm phân quyền**: lớp truy cập dữ liệu vẫn phải kiểm tra quyền và ranh giới tenant khi tương tác với hệ thống thật.

### 8.2. Cấu hình nạp một lần hay cập nhật động?

Nếu cấu hình cần **ổn định trong toàn bộ request**, hãy chụp một snapshot rồi truyền xuống các hàm. Nếu ứng dụng cần **cập nhật cấu hình động**, hãy biểu diễn rõ nơi nào đọc phiên bản mới và thời điểm nào yêu cầu được phép nhìn thấy thay đổi.

~~~ts
type FeatureFlags = Readonly<{
  enableGiftWrap: boolean;
}>;

function createRequestOptions(flags: FeatureFlags) {
  const enableGiftWrap = flags.enableGiftWrap;

  return () => ({
    allowGiftWrap: enableGiftWrap,
  });
}
~~~

Ở đây, giá trị boolean được chụp tại lúc tạo hàm, nên cùng request không bất ngờ đổi quy tắc khi một đối tượng cấu hình gốc bị sửa. Cần chọn chính sách **snapshot hay live read** một cách chủ đích, không dựa vào tác dụng tình cờ của closure.

### 8.3. Không chuyển cả đối tượng ứng dụng cho mọi hàm

Một kiểu như sau quá rộng:

~~~ts
type GiantContext = Readonly<{
  // Giả sử đây là toàn bộ dịch vụ của hệ thống.
  database: unknown;
  cache: unknown;
  payments: unknown;
  logger: unknown;
  clock: unknown;
  config: unknown;
}>;
~~~

Nếu một hàm chỉ cần clock, nên truyền **Clock** hoặc trực tiếp **nowMs**. Càng nhiều quyền được cấp, càng khó biết hàm có thể làm gì và càng dễ có phụ thuộc ẩn **bên trong một object tường minh nhưng quá lớn**. Hợp đồng phụ thuộc nhỏ giúp code review và kiểm thử chính xác hơn.

## 9. Kiểm soát lỗi và thứ tự tác dụng phụ

**Truyền dịch vụ qua đầu vào** làm rõ khả năng thực hiện tác dụng phụ, nhưng không giải quyết tự động cách xử lý thất bại.

### 9.1. Phân biệt lỗi nghiệp vụ với lỗi vận hành

Trong ví dụ đặt hàng:

- **rejected** là kết quả tính toán dựa trên dữ liệu đầu vào và chính sách: đơn trống, vượt số dòng, dòng hàng sai.
- **repository.save thất bại** là lỗi vận hành: mất kết nối, timeout, xung đột ghi, tài nguyên không sẵn sàng.

Có thể lựa chọn quy tắc như:

~~~ts
type SaveOutcome =
  | Readonly<{ tag: "saved"; id: string }>
  | Readonly<{ tag: "failed"; reason: string }>;

async function saveWithOutcome(
  order: StoredOrder,
  repository: OrderRepository,
): Promise<SaveOutcome> {
  try {
    await repository.save(order);
    return { tag: "saved", id: order.id };
  } catch {
    return { tag: "failed", reason: "Không thể lưu đơn hàng" };
  }
}
~~~

Đoạn code che chi tiết lỗi hạ tầng khỏi kết quả nghiệp vụ; trong hệ thống thật, lỗi gốc vẫn cần được ghi nhận ở kênh quan sát phù hợp mà không làm lộ thông tin nhạy cảm. Không nên bắt và đổi **mọi** lỗi thành “thất bại có thể thử lại”: một lỗi lập trình cũng có thể bị nuốt nếu catch quá rộng.

### 9.2. Thứ tự tác dụng phụ phải là lựa chọn có chủ đích

Trong một hoạt động lưu đơn và gửi thông báo:

~~~text
1. Kiểm tra điều kiện nghiệp vụ.
2. Sinh mã định danh.
3. Lưu đơn hàng.
4. Gửi thông báo nếu việc lưu thành công.
~~~

Đổi thứ tự 3 và 4 có thể khiến người dùng nhận thông báo “đã đặt hàng” dù dữ liệu chưa được lưu. Nếu lưu thành công rồi gửi thông báo thất bại, cần kế hoạch **retry**, **idempotency**, hoặc một cơ chế đảm bảo phát sự kiện phù hợp như **outbox pattern** trong hệ thống có yêu cầu nhất quán cao.

Đây là trách nhiệm của **imperative shell/orchestration**, không phải của pure function. Việc tiêm dịch vụ không bảo đảm tính nguyên tử, không tự biến chuỗi I/O thành transaction và không tự ngăn tác dụng phụ lặp.

### 9.3. Dependency injection không đồng nghĩa với lazy evaluation

~~~ts
function createService(reader: ProfileReader) {
  return (id: string) => reader.findById(id);
}

const service = createService({
  findById: async id => ({ id, name: "Demo" }),
});
~~~

Ở đây việc tạo **service** không gọi reader.findById; lời gọi chỉ xảy ra khi thực thi **service(id)**. Nhưng điều này là do **thiết kế factory/closure cụ thể**. Nếu bên trong createService đã gọi reader.findById ngay, I/O có thể bắt đầu tại thời điểm khởi tạo.

**Không có quy tắc rằng DI tự làm I/O lười hoặc chạy một lần.** Tính lười, ghi nhớ kết quả và vòng đời phụ thuộc cần được quyết định riêng.

## 10. Nâng mức tách biệt: trả về quyết định/command thay vì gọi I/O

Khi cần kiểm thử quy tắc điều phối chặt chẽ hơn, phần thuần túy có thể trả **một kế hoạch hành động dưới dạng dữ liệu**. Shell sẽ giải thích kế hoạch đó và thực thi I/O.

Ví dụ đơn giản:

~~~ts
type OrderCommand =
  | Readonly<{ tag: "do-nothing"; reason: string }>
  | Readonly<{
      tag: "save-order";
      id: string;
      totalCents: bigint;
    }>;

function planOrder(
  items: readonly OrderItem[],
  policy: OrderPolicy,
  generatedId: string,
): OrderCommand {
  const decision = calculateOrder(items, policy);

  if (decision.tag === "rejected") {
    return { tag: "do-nothing", reason: decision.reason };
  }

  return {
    tag: "save-order",
    id: generatedId,
    totalCents: decision.value.totalCents,
  };
}

async function executeOrderCommand(
  command: OrderCommand,
  repository: OrderRepository,
): Promise<void> {
  if (command.tag === "save-order") {
    await repository.save({
      id: command.id,
      totalCents: command.totalCents,
    });
  }
}
~~~

**planOrder** là pure function khi đầu vào ổn định; nó không cần repository. Nó chỉ trả về quyết định **đã được mô tả dưới dạng dữ liệu**. **executeOrderCommand** là nơi tác dụng phụ xảy ra.

Ưu điểm của cách này là có thể kiểm tra kế hoạch trước khi chạy:

~~~ts
const command = planOrder([], policy, "TEST-ID");
console.assert(command.tag === "do-nothing");
~~~

Nhược điểm là thêm kiểu command, lớp diễn giải và logic đồng bộ giữa các tầng. Không cần ép mọi hàm I/O nhỏ vào mô hình command; hãy áp dụng khi **cần audit, dry-run, kiểm tra quyết định, replay hoặc sự tách biệt rõ ràng của hành động**.

**Chi tiết cần lưu ý:** ví dụ nhận generatedId đã tạo sẵn. Nếu muốn tránh sinh ID khi đơn không hợp lệ, có thể cho planner tạo quyết định “cần ID” rồi shell chỉ sinh ID sau khi quyết định đã hợp lệ, hoặc giữ cách triển khai ở mục 5. Việc chọn ranh giới nào cũng có đánh đổi về tính đơn giản và tránh tác dụng phụ thừa.

## 11. Các sai lầm thường gặp

### 11.1. Đổi biến toàn cục thành một service locator toàn cục

~~~ts
// Mẫu cần tránh:
// function checkout(items: Item[]) {
//   const repository = ServiceRegistry.resolve("orders");
//   return repository.save(items);
// }
~~~

Phụ thuộc chỉ bị chuyển từ biến toàn cục sang **tra cứu ẩn ở runtime**, chứ chưa xuất hiện trong chữ ký hàm. Một service locator có thể phù hợp với một số hệ thống plugin, nhưng không nên nhầm nó với **parameter injection tường minh**.

### 11.2. Truyền quá nhiều phụ thuộc

Một hàm nhận 15 service có thể là dấu hiệu ôm quá nhiều trách nhiệm. Cần kiểm tra xem có thể tách logic nghiệp vụ, phối hợp các bước hoặc định nghĩa một port hẹp hơn hay không. Không phải cứ gom 15 service vào một object deps là thiết kế tốt.

### 11.3. Cho rằng Readonly bảo đảm bất biến ở runtime

Readonly chỉ là ràng buộc của hệ thống kiểu TypeScript. Đối tượng con, các tham chiếu ngoài và dữ liệu trả về từ dịch vụ vẫn có thể bị thay đổi. Cần chọn snapshot, cấu trúc bất biến hoặc quy tắc sở hữu phù hợp với nghiệp vụ.

### 11.4. Tiêm dịch vụ rồi khẳng định hàm thuần túy

Một hàm gọi repository.save hoặc clock.now có thể có hành vi phụ thuộc ngoại cảnh. **Có đầu vào tường minh là điều kiện thuận lợi để kiểm soát phụ thuộc, nhưng không phải định nghĩa purity**.

### 11.5. Dùng fake test thay cho kiểm thử tích hợp

Fake repository giúp kiểm tra **cách điều phối**, nhưng không chứng minh adapter SQL thật có transaction, schema, độ bền hay xử lý timeout đúng. Cần kiểm thử tích hợp tại ranh giới phù hợp để xác minh hợp đồng thật của port.

### 11.6. Trộn cấu hình cho nhiều tenant vào một singleton mutable

Nếu thay chính sách chung trước mỗi request, hai request xen kẽ có thể dùng nhầm chính sách. Cấu hình request/tenant cần được truyền theo scope cụ thể, cùng kiểm tra phân quyền ở tầng truy cập dữ liệu.

### 11.7. Đưa bí mật vào mọi tầng

API key, token và mật khẩu là **phụ thuộc nhạy cảm**. Cần giới hạn chúng ở adapter hoặc thành phần có quyền sử dụng; không truyền toàn bộ cấu hình bí mật qua các pure functions vốn chỉ cần tỷ lệ, ngưỡng hoặc dữ liệu nghiệp vụ.

### 11.8. Tạo trừu tượng DI phức tạp khi chưa cần

Với dự án nhỏ, tham số tường minh và một factory đơn giản thường đủ. DI container có thể hữu ích khi đồ thị phụ thuộc và vòng đời trở nên lớn, nhưng cũng tăng chi phí điều hướng code, đăng ký và xử lý lỗi cấu hình.

## 12. Quy trình thiết kế cho một chức năng mới

Khi xây dựng chức năng có cấu hình và I/O, có thể làm theo trình tự sau:

1. **Liệt kê các đầu vào thật**: dữ liệu nghiệp vụ, chính sách, thời điểm, người dùng/tenant, các dịch vụ cần dùng.
2. **Xác định phép tính thuần túy**: biểu diễn quyết định từ dữ liệu sang dữ liệu bằng các hàm rõ ràng.
3. **Chọn cách chụp dữ liệu**: đọc cấu hình một lần, chụp timestamp, giữ phiên bản policy nếu cần nhất quán.
4. **Khai báo port nhỏ**: những thao tác như findById, save, nowMs hoặc emitLog; tránh một object ứng dụng quá rộng.
5. **Tạo adapter ở composition root**: lựa chọn nguồn thật và cấp chúng cho shell/factory.
6. **Điều phối tác dụng phụ**: xác định thứ tự, điều kiện chạy, lỗi, retry, hủy và transaction theo yêu cầu.
7. **Kiểm thử hai tầng**: test pure core bằng dữ liệu và test shell bằng fake; bổ sung kiểm thử tích hợp cho adapter thật.
8. **Đo độ phức tạp và hiệu năng**: chỉ tăng số lớp trừu tượng khi đổi lại được sự rõ ràng, kiểm soát hoặc tái sử dụng thực sự.

### Cây lựa chọn nhanh

~~~mermaid
flowchart TD
    A["Hàm cần gì ngoài dữ liệu đang nhận?"] --> B{"Chỉ cần một giá trị đã biết?"}
    B -->|Có| C["Truyền giá trị/snapshot tường minh"]
    B -->|Không| D["Cần gọi một khả năng ngoài?"]
    D -->|Có| E["Khai báo port nhỏ cho dịch vụ"]
    E --> F["Tiêm dịch vụ vào shell/factory"]
    F --> G["Tách logic thuần khỏi I/O"]
    D -->|Không| H["Giữ hàm thuần và đơn giản"]
    C --> H
~~~

## 13. Bài tập thực hành

### Bài 1 — Tìm phụ thuộc ẩn

Cho đoạn code:

~~~ts
let discountRate = 0.2;

function finalPrice(price: number): number {
  if (Date.now() % 2 === 0) {
    return price * (1 - discountRate);
  }
  return price;
}
~~~

Hãy liệt kê toàn bộ đầu vào thực tế. Viết lại theo hướng nhận **discountRate** và **nowMs** tường minh, đồng thời giải thích khi nào hàm mới có thể là pure function.

### Bài 2 — Chọn truyền giá trị hay truyền dịch vụ

Với bốn tình huống, hãy quyết định tham số phù hợp:

1. Tính số ngày còn lại nếu đã có thời điểm hiện tại.
2. Đọc hồ sơ khách hàng từ cơ sở dữ liệu theo mã.
3. Định dạng số tiền bằng ký hiệu tiền tệ.
4. Gửi một thông báo khi lưu đơn hàng thành công.

Tình huống nào nên thuộc pure core, tình huống nào thuộc shell?

### Bài 3 — Kiểm thử bằng fake clock

Viết hàm isExpired(expiresAtMs, nowMs) và một wrapper nhận Clock. Tạo fakeClock trả giá trị cố định. Kiểm tra tại thời điểm **bằng** expiresAtMs, đơn có được coi là hết hạn không? Vì sao kiểm thử này ổn định hơn việc dùng Date.now() trực tiếp?

### Bài 4 — Thiết kế repository port

Một dịch vụ cần tìm một đơn hàng và đánh dấu đã xử lý. Định nghĩa giao diện repository tối thiểu, tách hàm quyết định “có được đánh dấu không?” ra khỏi hàm lưu, và mô tả cách xử lý khi save thất bại.

### Bài 5 — Cấu hình request-scoped

Hai tenant A và B có ngưỡng miễn phí vận chuyển khác nhau. Hãy chỉ ra vấn đề nếu chương trình dùng biến toàn cục **currentPolicy**, rồi đề xuất một API nhận policy theo request. Cần chú ý điều gì nếu cấu hình có thể thay đổi trong lúc request xử lý?

### Bài 6 — Thiết kế kiểm thử shell

Từ createPlaceOrder ở mục 5, viết fake repository đếm số lần save và fake ID generator đếm số lần nextId. Gọi hàm với một đơn hàng trống. Xác định số lần hai dịch vụ phải được gọi và ý nghĩa của phép kiểm thử.

### Bài 7 — Phân biệt explicit DI và purity

Nhận xét hai khẳng định:

1. “Hàm nhận Clock làm tham số thì chắc chắn thuần túy.”
2. “Hàm nhận timestamp đã chụp và chỉ tính toán trên nó có thể thuần túy.”

Đưa một phản ví dụ và giải thích sự khác nhau.

### Bài 8 — Lập kế hoạch cho tác dụng phụ

Sau khi lưu đơn hàng, hệ thống cần phát sự kiện và gửi email. Hãy xây dựng một sơ đồ các bước, vị trí đặt logic tính toán thuần túy và các điểm có thể lỗi. Đề xuất cách hạn chế gửi email lặp nếu client retry request.

### Gợi ý đáp án

- **Bài 1:** Đầu vào thực gồm price, discountRate, thời điểm đọc từ hệ thống. Đổi thành finalPrice(price, discountRate, nowMs), không đọc hay sửa trạng thái bên ngoài; quy tắc tính toán có thể trở nên xác định.
- **Bài 2:** (1) Truyền nowMs và expiresAtMs vào pure function; (2) Tiêm ProfileReader/Repository vào shell; (3) Truyền currencySymbol/config cho hàm định dạng; (4) Dùng NotificationService được tiêm vào shell và chạy sau khi save thành công.
- **Bài 3:** Với quy tắc nowMs >= expiresAtMs, tại thời điểm bằng hạn là **đã hết hạn**. Fake clock làm bài kiểm thử độc lập giờ thực.
- **Bài 4:** Port có thể gồm findById và save; quyết định chuyển trạng thái dựa trên dữ liệu trả về là pure function. Lỗi save cần được xử lý/lan truyền theo hợp đồng, không báo thành công giả.
- **Bài 5:** Singleton mutable có thể bị thay khi hai request xen kẽ. Đọc policy đúng tenant, tạo snapshot/phiên bản cho từng request và luôn kiểm tra phân quyền dữ liệu.
- **Bài 6:** Đơn trống bị rejected; cả save lẫn nextId phải được gọi **0 lần**, vì không có lý do tạo ID hoặc ghi dữ liệu.
- **Bài 7:** (1) Sai, clock.nowMs có thể đọc thời gian thật. (2) Đúng nếu hàm chỉ dùng đầu vào bất biến và không gây tác dụng phụ.
- **Bài 8:** Pure core tạo quyết định; shell lưu, phát sự kiện và gửi email theo chính sách. Retry cần **idempotency key**, kiểm soát trạng thái đã gửi hoặc mô hình outbox/consumer idempotent tùy mức độ đảm bảo yêu cầu.

## Ghi nhớ

- **Truyền phụ thuộc tường minh** giúp thấy rõ một hàm cần **dữ liệu nào** và **khả năng I/O nào**, thay vì âm thầm đọc biến toàn cục hoặc singleton.
- **Truyền cấu hình bất biến** vào một phép tính có thể giúp nó trở thành pure function; **tiêm dịch vụ có tác dụng phụ** chỉ làm hiệu ứng dễ xác định và kiểm soát hơn, **không tự tạo purity**.
- Thiết kế **functional core – imperative shell** tách hàm quyết định thuần túy khỏi adapter đọc dữ liệu, lưu trữ, đồng hồ và logger.
- **Parameter injection** rõ ở mỗi lần gọi; **factory/closure injection** cấp phụ thuộc một lần. Đặt việc tạo adapter thật ở **composition root**.
- **Readonly** không tự làm dữ liệu bất biến tại runtime. Phải thiết kế scope và snapshot cho cấu hình, thời gian và tenant để tránh phụ thuộc thay đổi bất ngờ.
- Fake dependencies giúp kiểm thử cả đầu ra và những I/O **đã hoặc không được gọi**; kiểm thử tích hợp vẫn cần thiết để xác minh adapter thật.
- DI không tự xử lý transaction, retry, hủy, cache hoặc bảo mật. Chọn port nhỏ, hạn chế cấp quyền không cần thiết và giữ rõ thứ tự tác dụng phụ.

Khi các giá trị cấu hình và dịch vụ được cung cấp như những **đầu vào có tên và hợp đồng rõ ràng**, chương trình dễ hiểu, dễ kiểm thử và ít phụ thuộc môi trường hơn. Đây không chỉ là kỹ thuật tổ chức code, mà còn là cách suy luận cụ thể về **trạng thái, thời điểm đọc dữ liệu và ranh giới tác dụng phụ** trong lập trình hàm.
