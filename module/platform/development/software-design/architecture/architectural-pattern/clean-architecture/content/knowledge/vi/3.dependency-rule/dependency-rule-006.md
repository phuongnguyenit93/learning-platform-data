# Nhận diện phụ thuộc bắc cầu và chu trình giữa package hoặc module

> **Chương:** Dependency Rule
> **Module:** `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`
> **Ngữ cảnh:** Áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo Dependency Rule. Việc nhìn ra đường phụ thuộc gián tiếp và các vòng phụ thuộc giúp thiết kế entity, use case, boundary, adapter, composition root và kiểm thử kiến trúc trước khi tái cấu trúc hệ thống.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Biểu diễn quan hệ giữa các package/module bằng đồ thị có hướng, phân biệt **phụ thuộc trực tiếp**, **phụ thuộc bắc cầu** và **chu trình**.
2. Lần theo đường phụ thuộc gián tiếp để phát hiện trường hợp mã nghiệp vụ cuối cùng phụ thuộc vào database, UI hoặc framework.
3. Tìm chu trình bằng cách đọc đồ thị, duyệt DFS hoặc xác định **thành phần liên thông mạnh** (strongly connected component, SCC).
4. Phân biệt chu trình ở mức file, package và kiến trúc; chọn cách phá chu trình phù hợp với Dependency Rule.
5. Đặt quy tắc kiểm tra tự động để ngăn những quan hệ phụ thuộc sai xuất hiện trở lại.

## 1. Đọc đúng chiều mũi tên phụ thuộc

Trong bài này, ký hiệu **`A → B`** nghĩa là **A phụ thuộc vào B**: mã nguồn của A cần kiểu dữ liệu, hàm, giao diện hoặc thành phần do B cung cấp. Mũi tên đi **từ bên sử dụng đến bên được sử dụng**; không phải chiều gọi HTTP hay chiều dữ liệu chạy.

Hãy coi kiến trúc là một đồ thị có hướng:

- **Đỉnh (vertex):** một file, package, project hoặc module, tùy cấp phân tích.
- **Cạnh (edge) `A → B`:** A có quan hệ phụ thuộc đến B theo tiêu chí đang đo, chẳng hạn `import` trong mã nguồn hay khai báo `dependencies` trong cấu hình build.
- **Đường đi (path):** chuỗi cạnh liên tiếp; ví dụ `A → B → C`.
- **Khả đạt (reachability):** từ A có thể đi theo các mũi tên đến B.

Ví dụ một luồng phụ thuộc hợp lệ trong Clean Architecture:

```mermaid
flowchart LR
    UI["HTTP Adapter"] --> UC["Application / Use Case"]
    UC --> DOMAIN["Domain / Entity"]
    DB["Database Adapter"] --> PORT["Repository Port (Application)"]
    UC --> PORT
    ROOT["Composition Root"] --> UI
    ROOT --> DB
    ROOT --> UC
```

Use case biết hợp đồng `Repository Port`, trong khi database adapter triển khai hợp đồng đó. Adapter phụ thuộc vào phần bên trong; use case không cần nhập một lớp `SqlRepository` cụ thể.

**Dependency Rule:** Phụ thuộc ở mức mã nguồn phải hướng về chính sách nghiệp vụ bên trong. Chính sách ở vòng trong không được biết chi tiết của vòng ngoài như controller, ORM, database driver hay framework. Vì vậy, cần xem **toàn bộ đường đi**, không dừng ở một cạnh `import` dễ thấy.

## 2. Phụ thuộc trực tiếp và phụ thuộc bắc cầu

Giả sử có đồ thị:

```mermaid
flowchart LR
    A["Module A"] --> B["Module B"]
    B --> C["Module C"]
    C --> D["Module D"]
```

| Quan hệ | Cách nhận diện | Ý nghĩa |
| --- | --- | --- |
| **Trực tiếp** | Có cạnh `A → B` | A tham chiếu trực tiếp thành phần của B. |
| **Bắc cầu** | Có đường `A → B → C` gồm ít nhất hai cạnh | A không nhất thiết nhập C trực tiếp, nhưng A có thể bị ảnh hưởng bởi thay đổi ở một mắt xích trong chuỗi. |
| **Chu trình** | Có đường `A → … → A` gồm ít nhất một cạnh | Tồn tại vòng phụ thuộc; các module trong vòng không thể sắp hoàn toàn theo một thứ tự tuyến tính về phụ thuộc. |

Ở hình trên, `A → B` là trực tiếp; `A → C` và `A → D` là bắc cầu. Phụ thuộc bắc cầu **không mặc nhiên sai**: `HTTP Adapter → Use Case → Domain` là đường gián tiếp bình thường. Nó trở thành vấn đề khi đường này vượt qua một ranh giới kiến trúc bị cấm hoặc tạo sự phụ thuộc thay đổi khó kiểm soát.

### 2.1. Ví dụ: domain bị kéo ra ngoài qua package "dùng chung"

Xét hệ thống tính thuế với ba package:

```text
src/
├── domain/
│   └── pricing.ts
├── shared/
│   └── tax.ts
└── infrastructure/
    └── runtime-config.ts
```

```typescript
// domain/pricing.ts
import { calculateTax } from "../shared/tax";

export function grossAmount(netMinor: number): number {
  return netMinor + calculateTax(netMinor);
}
```

```typescript
// shared/tax.ts
import { runtimeConfig } from "../infrastructure/runtime-config";

export function calculateTax(netMinor: number): number {
  return Math.round(netMinor * runtimeConfig.taxRateBasisPoints / 10_000);
}
```

```typescript
// infrastructure/runtime-config.ts
export const runtimeConfig = {
  taxRateBasisPoints: Number(process.env.TAX_RATE_BPS ?? 1000),
};
```

Ở `pricing.ts` không có dòng nào nhập trực tiếp `runtime-config.ts`. Tuy nhiên đồ thị thực tế là:

```mermaid
flowchart LR
    D["domain/pricing"] --> S["shared/tax"]
    S --> I["infrastructure/runtime-config"]
```

Do đó tồn tại đường **`domain → shared → infrastructure`**. Domain đã phụ thuộc bắc cầu vào cơ chế lấy cấu hình môi trường. Điều này có thể khiến việc kiểm thử quy tắc giá, chạy nghiệp vụ trong bối cảnh khác hoặc thay cách cấu hình phải kéo theo mã hạ tầng. Tên package `shared` không bảo đảm nó độc lập với hạ tầng; phải xem các cạnh đi ra từ nó.

Một cách sửa là truyền **giá trị đầu vào cần cho chính sách nghiệp vụ** vào hàm domain:

```typescript
// domain/pricing.ts
export function grossAmount(
  netMinor: number,
  taxRateBasisPoints: number
): number {
  const taxMinor = Math.round(netMinor * taxRateBasisPoints / 10_000);
  return netMinor + taxMinor;
}
```

```typescript
// application/quote-price.ts
import { grossAmount } from "../domain/pricing";
import type { TaxPolicyPort } from "./ports/tax-policy-port";

export class QuotePrice {
  constructor(private readonly taxPolicy: TaxPolicyPort) {}

  async execute(netMinor: number): Promise<number> {
    const rate = await this.taxPolicy.currentRateBasisPoints();
    return grossAmount(netMinor, rate);
  }
}
```

```typescript
// application/ports/tax-policy-port.ts
export interface TaxPolicyPort {
  currentRateBasisPoints(): Promise<number>;
}
```

```typescript
// infrastructure/env-tax-policy.ts
import type { TaxPolicyPort } from "../application/ports/tax-policy-port";

export class EnvTaxPolicy implements TaxPolicyPort {
  async currentRateBasisPoints(): Promise<number> {
    return Number(process.env.TAX_RATE_BPS ?? 1000);
  }
}
```

Composition root (mã khởi tạo ở vòng ngoài) tạo `new QuotePrice(new EnvTaxPolicy())`. Domain chỉ biết dữ liệu thuế được truyền vào; application biết cổng `TaxPolicyPort`; adapter hạ tầng triển khai cổng ấy.

Đồ thị sau sửa có chiều:

```text
application/quote-price → domain/pricing
application/quote-price → application/ports/tax-policy-port
infrastructure/env-tax-policy → application/ports/tax-policy-port
composition-root → application/quote-price
composition-root → infrastructure/env-tax-policy
```

Không còn đường `domain → infrastructure`. Việc đưa một interface vào **vòng trong** và để adapter ở **vòng ngoài** thực thi interface là một ứng dụng của Dependency Inversion.

### 2.2. Ba câu hỏi khi gặp một đường bắc cầu

1. **Đỉnh đích nằm ở lớp nào?** Đích là domain/application hay là infrastructure/framework/UI?
2. **Có đường từ vòng trong đến vòng ngoài không?** Ví dụ `domain → shared → database` hoặc `application → utility → web-controller` đều cần điều tra.
3. **Đường phụ thuộc có thực sự xuất phát từ mã nguồn chính thức không?** Nếu chỉ có trong test fixture, cấu hình đóng gói hoặc runtime wiring ở composition root, cách đánh giá có thể khác.

Phát hiện đường bắc cầu là bước tìm **quan hệ kiến trúc**, không đồng nghĩa mọi thay đổi ở C đều chắc chắn làm A phải biên dịch lại. Mức tác động phụ thuộc vào API công khai, cách đóng gói và việc triển khai.

## 3. Chu trình phụ thuộc: dấu hiệu và hậu quả

**Chu trình** xuất hiện khi một module có thể đi theo các cạnh phụ thuộc để quay lại chính nó. Vòng hai đỉnh `A → B → A` và vòng ba đỉnh `A → B → C → A` đều là chu trình.

```mermaid
flowchart LR
    O["orders"] --> I["inventory"]
    I --> P["payments"]
    P --> O
```

Giả sử:

- `orders` cần `inventory` để kiểm tra khả dụng.
- `inventory` lại nhập mã `payments` để quyết định giữ hàng.
- `payments` nhập `orders` để cập nhật đơn.

Đây là **một chu trình liên package**, dù không file nào nhất thiết có `import` trực tiếp quay về chính nó.

Chu trình làm ranh giới trách nhiệm mờ đi: khó kiểm thử từng module độc lập, khó xác định thứ tự khởi tạo và khó thay riêng một module. Trong một số môi trường, vòng import còn có thể gây lỗi khởi tạo do giá trị chưa sẵn sàng; ở môi trường khác, build vẫn chạy nhưng độ kết dính tăng. **Không nên kết luận chương trình chắc chắn lỗi runtime chỉ vì thấy chu trình.**

### 3.1. Chu trình nhỏ cũng có thể ẩn trong lớp trung gian

```text
packages/orders/service → packages/payments/client
packages/payments/client → packages/shared/events
packages/shared/events → packages/orders/service
```

Tìm cặp import qua lại trong một file là chưa đủ. Khi thêm mắt xích ở giữa, chu trình vẫn tồn tại ở mức đồ thị.

### 3.2. Nhận diện bằng thành phần liên thông mạnh

Một **SCC** là nhóm đỉnh mà từ mỗi đỉnh đều có đường đi đến mọi đỉnh còn lại trong nhóm. Với đồ thị có hướng:

- SCC gồm **từ hai đỉnh trở lên** luôn chứa ít nhất một chu trình.
- SCC chỉ có **một đỉnh** là chu trình nếu đỉnh đó có cạnh tự nối `A → A`.
- Sau khi gộp mỗi SCC thành một đỉnh, đồ thị thu được **không còn chu trình**; nhờ đó dễ nhìn các khối đang kết dính mạnh.

Ví dụ `orders → inventory → payments → orders` tạo một SCC gồm cả ba package. Khi báo lỗi kiến trúc, liệt kê nhóm SCC và một đường vòng cụ thể thường hữu ích hơn chỉ báo “có 1 cycle”.

### 3.3. Chu trình file và chu trình package khác nhau

Một package có nhiều file import vòng nhau có thể vẫn là **một đỉnh duy nhất** nếu đồ thị đang xét ở cấp package. Ngược lại, file trong `orders` nhập `payments` và một file trong `payments` nhập `orders` tạo chu trình **giữa hai package**, dù không có file nào tự import lại.

Vì vậy, trước khi kết luận phải nói rõ **đơn vị phân tích**:

| Cấp phân tích | Đỉnh đại diện cho | Thích hợp để |
| --- | --- | --- |
| File | `.ts`, `.java`, `.cs`... | Tìm import vòng, vấn đề khởi tạo cụ thể. |
| Package/module nguồn | `domain`, `application`, `orders`... | Kiểm tra ranh giới trách nhiệm và Dependency Rule. |
| Project/workspace package | Gói build hoặc thư viện phát hành | Tìm vòng trong cấu hình build, khó khăn khi phát hành độc lập. |

## 4. Thu thập đúng dữ liệu phụ thuộc

Để xây đồ thị, cần định nghĩa **cạnh nào được tính**. Một cấu hình thực tế nên ít nhất phân biệt:

| Nguồn quan hệ | Có nên đưa vào đồ thị? | Lưu ý |
| --- | --- | --- |
| `import`, `export ... from`, `require` | Có, cho đồ thị mã nguồn | Re-export có thể che bớt đường phụ thuộc thực tế. |
| `import type` / tham chiếu kiểu | Có, khi đo kết dính ở mức mã nguồn | Có thể bị loại khỏi JavaScript lúc chạy nhưng vẫn ràng buộc API/kiểu khi phát triển. |
| `import()` động | Ghi nhận nếu công cụ phân tích được | Có thể là cạnh chỉ xuất hiện theo điều kiện ở runtime. |
| Khai báo phụ thuộc trong `package.json`, Gradle, Maven... | Có, nhưng ở **đồ thị build/package riêng** | Phụ thuộc được cài đặt hoặc phân giải không luôn đồng nghĩa có import mã nguồn. |
| Gọi qua interface/port được inject | Ghi nhận phía khai báo interface và các adapter triển khai | Không tự suy ra application import lớp adapter cụ thể. |
| String reflection, plugin discovery, cấu hình runtime | Cần bổ sung khi cần phân tích runtime | Công cụ quét import tĩnh có thể bỏ sót. |
| Test mocks, fixtures, generated files | Tùy mục tiêu, thường nên gắn nhãn riêng | Tránh quy tắc cho mã sản phẩm bị nhiễu bởi phụ thuộc chỉ dùng trong test. |

**Phân biệt hai khái niệm “bắc cầu”:** Trình quản lý gói có thể báo package A kéo thêm thư viện C vì A phụ thuộc B và B khai báo phụ thuộc C. Đây là **phụ thuộc cài đặt/bản dựng bắc cầu**. Khi kiểm tra Clean Architecture, cần quan sát **đường tham chiếu giữa các module mã nguồn** và phân lớp chúng theo ranh giới kiến trúc. Hai đồ thị có thể liên quan nhưng không thay thế cho nhau.

Các công cụ phân tích import hoặc module graph (ví dụ các công cụ cho TypeScript, Java `jdeps`, tiện ích phân tích dependency của hệ build) hỗ trợ trích xuất cạnh. Không cần phụ thuộc vào tên công cụ cụ thể: đầu ra tối thiểu cần có **danh sách đỉnh và cạnh có hướng**, kèm đường dẫn nguồn để kiểm tra khi phát hiện vi phạm.

## 5. Quy trình tìm phụ thuộc bắc cầu và chu trình

### Bước 1 — Chọn ranh giới và thống nhất tên module

Ví dụ repository có `packages/domain`, `packages/application`, `packages/adapters/http`, `packages/adapters/postgres` và `apps/server`. Chuẩn hóa mỗi file thành module sở hữu; import tương đối hay alias đều phải được giải về cùng đường dẫn thực tế.

### Bước 2 — Tạo danh sách kề của đồ thị

Với mỗi module A, ghi các module được A phụ thuộc trực tiếp. Bỏ các cạnh nội bộ A → A nếu đang phân tích giữa các package, nhưng vẫn giữ chúng khi điều tra ở cấp file.

```text
http-adapter: [application]
postgres-adapter: [application, domain]
application: [domain]
domain: []
composition-root: [http-adapter, postgres-adapter, application]
```

Đồ thị ví dụ không có chu trình và không có đường từ domain đến adapter. Một adapter được phép biết domain hoặc interface ứng dụng; chiều ngược lại là vấn đề cần tìm.

### Bước 3 — Tính đường đi để tìm bắc cầu

Với mỗi module thuộc vòng trong, tìm xem có đạt đến đỉnh thuộc **nhóm bị cấm** không. BFS (duyệt theo chiều rộng) có thể trả ra đường đi ngắn nhất theo số cạnh, giúp người sửa nhìn thấy mắt xích trung gian.

Đoạn TypeScript sau minh họa kiểm tra trên **đồ thị đã trích xuất**:

```typescript
type Graph = Record<string, string[]>;

function findPath(
  graph: Graph,
  source: string,
  target: string
): string[] | undefined {
  const queue: string[][] = [[source]];
  const visited = new Set<string>([source]);

  for (let i = 0; i < queue.length; i++) {
    const path = queue[i];
    const current = path[path.length - 1];
    if (current === target) return path;

    for (const next of graph[current] ?? []) {
      if (visited.has(next)) continue;
      visited.add(next);
      queue.push([...path, next]);
    }
  }
  return undefined;
}

const graph: Graph = {
  domain: ["shared"],
  shared: ["infrastructure"],
  infrastructure: [],
};

const path = findPath(graph, "domain", "infrastructure");
console.log(path?.join(" -> "));
// domain -> shared -> infrastructure
```

Với `source !== target`, đường trả về có **hai phần tử** là trực tiếp; **từ ba phần tử** là bắc cầu. Hàm trên tìm đường giữa hai đỉnh đã chọn, chưa tự phát hiện chu trình khi `source === target`: nó trả ngay đường độ dài 0. Hãy dùng thuật toán riêng cho chu trình ở bước 4.

Khi viết architecture test, có thể duyệt mọi đỉnh domain/application và tìm đường đến `infrastructure`, `framework`, `web` theo tập quy tắc thiết kế. Báo rõ **nguồn → các bước trung gian → đích bị cấm**; câu báo đơn giản “domain phụ thuộc database” chưa đủ để định vị lỗi.

### Bước 4 — Phát hiện chu trình và nhóm liên thông mạnh

Có hai cách phổ biến:

- **DFS với ba trạng thái:** trắng (chưa thăm), xám (đang nằm trên ngăn xếp duyệt), đen (đã duyệt xong). Gặp cạnh từ đỉnh đang duyệt đến **đỉnh xám** cho biết một chu trình; truy ngược stack để in đường vòng.
- **Tarjan hoặc Kosaraju:** tìm tất cả SCC trong thời gian `O(V + E)`. Với SCC có nhiều đỉnh (hoặc một đỉnh tự nối), xuất danh sách module và một vòng cụ thể bên trong.

Đối với đồ thị hữu hạn, phép **sắp xếp topo** chỉ thành công đầy đủ nếu không có chu trình. Nó hữu ích như một phép kiểm nhanh, nhưng không chỉ ra nhóm nào cần tách; SCC giúp làm điều đó.

### Bước 5 — Đối chiếu kết quả với ranh giới và xác minh lại sau sửa

Phân loại từng phát hiện:

1. **Đường bắc cầu hợp lệ:** ví dụ `http-adapter → application → domain`; giữ nguyên.
2. **Đường bắc cầu đi ngược Dependency Rule:** ví dụ `domain → shared → postgres-adapter`; phải bỏ mắt xích gây kéo chính sách ra ngoài.
3. **Chu trình xuyên ranh giới:** ví dụ `application → infrastructure → application`; cần đảo chiều phụ thuộc, tách contract hoặc thay cách phối hợp.
4. **Chu trình nội bộ:** kiểm tra thêm tác động; dù không xuyên vòng Clean Architecture, vẫn có thể là dấu hiệu các thành phần khó thay đổi độc lập.

Chạy lại phép trích xuất đồ thị **sau khi thay đổi code**. Chỉ xóa một dòng import mà vẫn còn đường khác đến adapter thì ranh giới chưa được khôi phục.

## 6. Phá chu trình mà vẫn giữ Dependency Rule

Giả sử `orders` gọi `payments` để thu tiền, còn `payments` gọi ngược `orders` để cập nhật trạng thái:

```text
orders/service → payments/service
payments/service → orders/service
```

Nếu hai bên cùng phụ thuộc concrete service của nhau, ta có chu trình và mối kết dính khó kiểm thử. Một thiết kế thường phù hợp là để **use case điều phối quy trình**, còn nghiệp vụ lõi chỉ giữ chính sách của mình:

```mermaid
flowchart TD
    ROOT["Composition Root"] --> CHECKOUT["Checkout Use Case"]
    CHECKOUT --> ORDER["Order Domain"]
    CHECKOUT --> PORT["Payment Gateway Port"]
    ADAPTER["Payment Provider Adapter"] --> PORT
    ROOT --> ADAPTER
```

Ví dụ tối giản:

```typescript
// domain/order.ts
export interface Order {
  id: string;
  totalMinor: number;
}

export function canCheckout(order: Order): boolean {
  return order.totalMinor > 0;
}
```

```typescript
// application/payment-gateway.ts
export interface PaymentGateway {
  charge(orderId: string, amountMinor: number): Promise<boolean>;
}
```

```typescript
// application/checkout.ts
import { canCheckout } from "../domain/order";
import type { Order } from "../domain/order";
import type { PaymentGateway } from "./payment-gateway";

export class Checkout {
  constructor(private readonly paymentGateway: PaymentGateway) {}

  async execute(order: Order): Promise<boolean> {
    if (!canCheckout(order)) return false;
    return this.paymentGateway.charge(order.id, order.totalMinor);
  }
}
```

```typescript
// infrastructure/fake-payment-adapter.ts
import type { PaymentGateway } from "../application/payment-gateway";

export class FakePaymentAdapter implements PaymentGateway {
  async charge(_orderId: string, _amountMinor: number): Promise<boolean> {
    return true;
  }
}
```

```typescript
// bootstrap.ts: composition root
import { Checkout } from "./application/checkout";
import { FakePaymentAdapter } from "./infrastructure/fake-payment-adapter";

const checkout = new Checkout(new FakePaymentAdapter());
```

Khi thay adapter thật, `Checkout` và `Order` không cần nhập lớp cụ thể ở hạ tầng. Trong ví dụ thực tế cần bổ sung kết quả thanh toán, idempotency, xử lý lỗi và cập nhật trạng thái phù hợp; đây chỉ là mô hình **chiều phụ thuộc**.

Nếu không có một use case điều phối duy nhất, có thể tách **contract ổn định** ở vòng phù hợp hoặc sử dụng **domain event** để module khác phản ứng mà phía phát sự kiện không nhập trực tiếp phía xử lý. Tuy nhiên, chuyển từ gọi trực tiếp sang event **không tự động** xóa kết dính: phải kiểm tra sự kiện nằm ở đâu, ai sở hữu schema, và bên phát có biết concrete consumer hay không.

| Dấu hiệu | Hướng xử lý | Điểm cần kiểm tra |
| --- | --- | --- |
| `domain → shared → database` | Giữ phép tính thuần trong domain; đưa cấu hình hoặc truy cập dữ liệu vào port/value truyền từ ngoài | Sau sửa, domain không còn đường đến infrastructure. |
| `application ↔ adapter` | Đặt interface/port ở application; adapter triển khai, composition root lắp ghép | Application không import concrete adapter. |
| Hai feature service gọi ngược nhau | Tách trách nhiệm điều phối ra một use case hoặc tách contract độc lập | Không tạo một package `common` nhập ngược cả hai feature. |
| Chu trình do kiểu dữ liệu dùng chung | Chuyển kiểu hoặc hợp đồng ổn định sang module được cả hai phép phụ thuộc vào | Module mới không import ngược hai module sử dụng. |
| Chu trình sinh từ `index.ts` re-export | Làm rõ ranh giới public API và import tới đúng module được phép | Kiểm tra dependency graph sau khi chỉnh barrel export. |

**Không nên “chữa” chu trình bằng cách đổi import tĩnh thành import động, service locator hoặc gọi tên lớp bằng string chỉ để công cụ hết báo.** Quan hệ phụ thuộc thực tế có thể vẫn còn và trở nên khó quan sát hơn.

## 7. Thiết lập kiểm tra kiến trúc trong CI

Một kiểm tra hữu ích cần ba thành phần:

1. **Nguồn đồ thị:** quét import/source references trên mã nguồn chính, resolve alias và gom file về package sở hữu; lưu cả thông tin đường dẫn file tạo cạnh.
2. **Chính sách:** định nghĩa những đường bị cấm, chẳng hạn `domain` không được đạt đến `application`, `adapters`, `framework`; `application` không được đạt đến `adapters` hoặc `framework`. Kiểm tra cả cạnh trực tiếp và đường bắc cầu.
3. **Báo cáo:** liệt kê đường phụ thuộc tối thiểu gây lỗi và SCC/chu trình xuyên package. CI thất bại khi có vi phạm mới.

Ví dụ quy tắc bằng ngôn ngữ tự nhiên:

```text
RULE-1: domain không được phụ thuộc trực tiếp hoặc gián tiếp vào application/adapters/framework.
RULE-2: application không được phụ thuộc trực tiếp hoặc gián tiếp vào adapters/framework.
RULE-3: không có SCC chứa từ hai package cấp cao trở lên.
RULE-4: mọi adapter giao tiếp với use case qua contract ở vòng trong.
```

Tùy hệ thống, quy tắc “cấm mọi chu trình” có thể được áp dụng ở mức **package kiến trúc** thay vì mọi file; đừng đánh đồng một nhóm kiểu tham chiếu lẫn nhau bên trong package với chu trình vượt ranh giới có mức rủi ro lớn hơn.

Để báo cáo có thể hành động được, đừng chỉ ghi “RULE-2 failed”; nên ghi:

```text
RULE-2 FAILED
application/checkout
  -> shared/telemetry
  -> adapters/postgres

Cạnh cần xem trước: shared/telemetry -> adapters/postgres
```

Nếu hệ thống được chia thành nhiều package phát hành, hãy chạy thêm một kiểm tra riêng trên **đồ thị khai báo phụ thuộc package/build**. Điều đó giúp phát hiện vòng build ngay cả khi trình quét import mã nguồn chưa quan sát được.

## 8. Bài tập thực hành có đáp án

Cho đồ thị phụ thuộc package sau (mỗi dòng ghi các đỉnh mà package ở bên trái phụ thuộc):

```text
web:         [application]
application: [domain, shared]
domain:      []
shared:      [infra]
infra:       [application]
```

Yêu cầu:

1. Nêu một phụ thuộc trực tiếp và một phụ thuộc bắc cầu xuất phát từ `application`.
2. Xác định SCC chứa chu trình, viết ra ít nhất một đường vòng.
3. Theo Dependency Rule, package nào đang làm `application` phụ thuộc vào infrastructure, dù application không import infra trực tiếp?
4. Đề xuất một hướng tái cấu trúc, sau đó vẽ lại những cạnh liên quan.

**Gợi ý tự kiểm tra trước khi xem đáp án:** Bắt đầu từ `application → shared`, tiếp tục đi theo những cạnh đi ra từ `shared` và `infra`.

<details>
<summary><strong>Đáp án và giải thích</strong></summary>

1. `application → domain` là trực tiếp. `application → shared → infra` là bắc cầu.
2. `application → shared → infra → application` là một chu trình. SCC gồm ba đỉnh `application`, `shared`, `infra`. `web` và `domain` không thuộc SCC này.
3. Cạnh `shared → infra` kéo `application` đến hạ tầng; đồng thời cạnh `infra → application` khép vòng. Chỉ đổi tên `shared` không giải quyết vấn đề.
4. Nếu `shared` đang dùng database để tra một giá trị, chuyển hợp đồng truy xuất thành `application/ports/value-source`. Để `infra` triển khai port; application tiêu thụ port qua injection, còn utility trong shared (nếu còn) chỉ làm việc thuần. Đồ thị mong muốn có thể là:

    ```text
    web → application
    application → domain
    application → shared-pure
    infra → application
    composition-root → infra
    composition-root → application
    ```

   Không còn `application → infra` và cũng không còn vòng `application → shared → infra → application`. Cần chạy lại kiểm tra graph để chắc chắn không có một đường gián tiếp khác.

</details>

## 9. Checklist khi review pull request

- [ ] Đã ghi rõ mũi tên `A → B` có nghĩa là **A phụ thuộc B**, thống nhất cấp file/package/project.
- [ ] Đã xem **đường đi bắc cầu** từ domain/application đến các module bên ngoài, không chỉ import trực tiếp.
- [ ] Đã nhận diện SCC và đường vòng cụ thể, kể cả chu trình ba package trở lên.
- [ ] Đã tách đồ thị mã nguồn, đồ thị build và quan hệ runtime khi phân tích, tránh kết luận từ một nguồn không đủ.
- [ ] Khi tách interface/port, hợp đồng nằm ở vòng trong, adapter và composition root ở vòng ngoài.
- [ ] Sau sửa, đồ thị không còn đường bị cấm hoặc SCC xuyên ranh giới; CI có quy tắc để phát hiện tái diễn.

**Ghi nhớ:** Muốn bảo vệ Dependency Rule, hãy hỏi không chỉ “module này import ai?” mà cả **“từ module này, đi theo tất cả các mũi tên thì cuối cùng có thể chạm tới ai?”**. Đường bắc cầu cho thấy sự ràng buộc gián tiếp; chu trình cho thấy các module ràng buộc ngược lẫn nhau. Cả hai đều phải được phân tích trên **đúng cấp đồ thị** và **đúng ranh giới kiến trúc**.
