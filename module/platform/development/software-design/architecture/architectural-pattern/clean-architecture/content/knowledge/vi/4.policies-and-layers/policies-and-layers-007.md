# Điều chỉnh số tầng theo nhu cầu thay vì sao chép cứng bốn thư mục

## 1. Vấn đề: hiểu Clean Architecture thành một mẫu cây thư mục

Nhiều dự án bắt đầu bằng cách tạo sẵn bốn thư mục:

```text
src/
  entities/
  use-cases/
  interface-adapters/
  frameworks-and-drivers/
```

Sau đó nhóm cố đưa mọi tệp vào đúng một thư mục, tạo interface cho mọi class và thêm các lớp trung gian chỉ để “đủ tầng”. Với một ứng dụng báo giá thuần túy, điều này khiến một phép tính nhỏ bị trải qua nhiều lớp chuyển tiếp. Với một hệ thống lớn có nhiều lĩnh vực nghiệp vụ, bốn thư mục toàn cục lại dễ biến thành những thư mục khổng lồ chứa các chức năng ít liên quan.

**Bốn vòng thường gặp trong sơ đồ Clean Architecture mô tả trách nhiệm và hướng phụ thuộc, không quy định số thư mục bắt buộc.** Kiến trúc tốt phải giúp chính sách nghiệp vụ đứng độc lập với UI, cơ sở dữ liệu và framework; số tầng và cách sắp tệp là phương tiện để thực hiện mục tiêu đó.

Bài học này thuộc chủ đề **Chính sách và tầng** của Clean Architecture. Chúng ta sẽ phân biệt ba khái niệm hay bị đánh đồng, phân tích cách chọn ranh giới, rồi đi qua ví dụ TypeScript từ một chức năng đơn giản đến một use case có truy cập dữ liệu. Nguyên tắc xuyên suốt là **Dependency Rule**: các phụ thuộc mã nguồn hướng vào phía chính sách có tính ổn định cao hơn.

## 2. Vòng kiến trúc, tầng mã nguồn, module và thư mục khác nhau thế nào?

| Khái niệm | Diễn đạt | Không đồng nghĩa với |
| --- | --- | --- |
| **Vòng (circle)** | Vùng trách nhiệm trong sơ đồ Clean Architecture: chính sách cốt lõi ở trong, cơ chế tương tác ở ngoài | Một thư mục nhất định phải tồn tại |
| **Tầng (layer)** | Tập hợp những thành phần cùng một loại trách nhiệm hoặc mức chính sách | Một package, thư viện hoặc tiến trình duy nhất |
| **Module** | Đơn vị đóng gói một năng lực và công bố hợp đồng rõ ràng với phần còn lại | Một microservice hoặc một thư mục toàn cục |
| **Thư mục (folder)** | Cách sắp xếp tệp trên đĩa để tìm và quản lý mã | Bằng chứng cho việc phụ thuộc đã đúng hướng |
| **Đơn vị triển khai** | Ứng dụng, thư viện, dịch vụ hoặc tiến trình được đóng gói và phát hành | Ranh giới module bên trong mã nguồn |

Ví dụ, một module `enrollment` có thể chứa domain policy, use case và adapter trong các thư mục con. Module `billing` có thể có các phần tương tự nhưng không chia sẻ chi tiết triển khai. Cả hai vẫn được triển khai chung trong một **modular monolith**. Ngược lại, một dự án có bốn thư mục đúng tên vẫn vi phạm Clean Architecture nếu `use-cases/` import trực tiếp `PrismaClient` hay controller HTTP.

**Ranh giới có ý nghĩa khi quyết định:** ai sở hữu quy tắc, ai được phụ thuộc vào ai, dữ liệu nào được truyền qua hợp đồng và chi tiết nào có thể thay đổi độc lập.

## 3. Bốn vòng kinh điển là bản đồ chính sách và cơ chế

Một cách diễn giải phổ biến của Clean Architecture gồm bốn vòng:

1. **Entities:** quy tắc, bất biến và mô hình nghiệp vụ cốt lõi, thường có giá trị ngoài một luồng giao diện cụ thể.
2. **Use Cases:** chính sách đặc thù cho ứng dụng, điều phối các bước để đáp ứng một mục tiêu của tác nhân sử dụng.
3. **Interface Adapters:** chuyển đổi dữ liệu và giao thức giữa use case với thế giới bên ngoài, ví dụ HTTP controller, presenter, persistence adapter.
4. **Frameworks & Drivers:** chi tiết cơ chế như web framework, database driver, UI framework, SDK, hạ tầng chạy ứng dụng.

Đây là **một mô hình tham chiếu**. Một adapter thực tế có thể chứa lời gọi driver, nên không nhất thiết cần một package riêng chỉ dành cho lớp “Frameworks & Drivers”. Tương tự, một chính sách nhỏ có thể không cần tách một thư mục entity riêng nếu không có sự phân biệt trách nhiệm thực chất với use case.

```mermaid
flowchart LR
    FW["Framework / Driver<br/>SQL, HTTP, SDK"] --> AD["Interface Adapters<br/>mapping và giao tiếp"]
    AD --> UC["Use Cases<br/>chính sách ứng dụng"]
    UC --> EN["Entities / Domain<br/>quy tắc cốt lõi"]
```

Các mũi tên là **phụ thuộc mã nguồn**, không nhất thiết là luồng gọi khi chạy. Trong kiến trúc sử dụng interface/port, adapter SQL có thể được use case gọi ở runtime, nhưng mã nguồn của adapter phụ thuộc vào port do application sở hữu. Nhờ vậy use case không import adapter SQL.

### 3.1. Những nguyên tắc phải giữ dù số tầng thay đổi

- **Domain không biết chi tiết kỹ thuật:** không nhận `Request` của web framework, entity ORM, SQL row hay object của SDK để áp dụng quy tắc nghiệp vụ.
- **Chính sách ứng dụng không phụ thuộc vào implementation ngoại vi:** use case diễn đạt năng lực cần thiết qua hợp đồng của phía trong khi cần I/O.
- **Dữ liệu qua biên có ngữ nghĩa rõ:** inbound adapter chuyển HTTP/CLI/event thành input của use case; outbound adapter đổi kiểu của database/SDK thành kiểu phù hợp với domain/application.
- **Lắp ghép ở biên:** composition root được phép biết các concrete adapter, cấu hình và framework để nối thành hệ thống chạy được.
- **Kiểm thử phù hợp từng trách nhiệm:** kiểm thử quy tắc domain/use case độc lập hạ tầng; kiểm thử adapter xác minh mapping và tích hợp thực tế.

Các nguyên tắc này quan trọng hơn việc bắt mọi dự án có đúng bốn cấp thư mục.

### 3.2. Điều có thể thay đổi

Có thể hợp nhất nhiều trách nhiệm rất nhỏ trong cùng một tệp, thêm các lớp chính sách trung gian khi quy tắc phức tạp hơn, chia theo năng lực nghiệp vụ, hoặc đặt adapter ở từng module. Cũng có thể tách một thư viện domain dùng chung khi có hợp đồng chung ổn định.

Tuy vậy, **giảm số thư mục không phải giấy phép đảo hướng phụ thuộc**. Nếu đặt domain và SQL adapter chung trong một tệp, chúng vẫn có thể bị buộc phải thay đổi cùng nhau. Hãy đánh giá nguồn import, kiểu dữ liệu và quyền sở hữu trước khi quyết định gộp.

## 4. Ví dụ 1: chức năng thuần túy chỉ cần ranh giới đơn giản

Giả sử ứng dụng thương mại điện tử cần báo giá giỏ hàng. Yêu cầu hiện tại được xác nhận:

- Mỗi dòng hàng có đơn giá VND không âm và số lượng nguyên dương.
- Nếu tổng tiền hàng từ 500.000 VND, giảm 5%; nếu không, không giảm.
- Kết quả là tiền hàng, số tiền giảm và tổng phải trả.
- Không cần truy cập database hay dịch vụ bên ngoài để tính báo giá.

Một cấu trúc hợp lý có thể chỉ gồm hai phần:

```text
src/
  pricing/
    quote.ts        # quy tắc và thao tác báo giá thuần túy
    http-route.ts   # xác thực/ánh xạ HTTP; phụ thuộc vào quote.ts
  main.ts           # khởi chạy ứng dụng
```

Hàm nghiệp vụ có thể được viết rõ ràng mà không tạo class hoặc interface không cần thiết:

```ts
// pricing/quote.ts
export type CartLine = Readonly<{
  unitPriceVnd: number;
  quantity: number;
}>;

export type Quote = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  totalVnd: number;
}>;

export function quoteCart(lines: readonly CartLine[]): Quote {
  if (
    lines.length === 0 ||
    lines.some(
      (line) =>
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
    )
  ) {
    throw new Error("Invalid cart");
  }

  const subtotal = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  if (!Number.isSafeInteger(subtotal)) {
    throw new Error("Amount out of range");
  }

  const discount =
    subtotal >= 500_000 ? Math.floor(subtotal * 5 / 100) : 0;

  return {
    subtotalVnd: subtotal,
    discountVnd: discount,
    totalVnd: subtotal - discount
  };
}
```

Giỏ có hai sản phẩm đơn giá 300.000 VND cho kết quả `subtotalVnd = 600_000`, `discountVnd = 30_000`, `totalVnd = 570_000`. Hàm không phụ thuộc HTTP, ORM hoặc framework, nên có thể được gọi từ REST, CLI hoặc một test thuần túy.

Ở phiên bản này, chính sách domain và thao tác ứng dụng đơn giản có thể cùng ở `quote.ts` vì chưa có điều phối nhiều thành phần. Nếu về sau xuất hiện luồng lấy hạng thành viên, áp dụng mã ưu đãi và lưu báo giá, lúc ấy mới có lý do để tách entity/domain policy và use case.

**Điều đã được bảo vệ:** HTTP route không quyết định chính sách giảm giá; một thay đổi về JSON/request không buộc chỉnh hàm `quoteCart`.

**Điều chưa cần:** `QuoteRepository`, `QuoteFactory`, `IQuoteService` và bốn thư mục rỗng. Không có một phụ thuộc ngoại vi hay biến thể thực tế nào biện minh cho các abstraction đó.

### 4.1. Kiểm thử mức chính sách không cần khởi tạo tầng ứng dụng

```ts
// pricing/quote.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { quoteCart } from "./quote";

test("giỏ 600.000 VND được giảm 5%", () => {
  assert.deepEqual(
    quoteCart([{ unitPriceVnd: 300_000, quantity: 2 }]),
    { subtotalVnd: 600_000, discountVnd: 30_000, totalVnd: 570_000 }
  );
});

test("từ chối số lượng bằng 0", () => {
  assert.throws(
    () => quoteCart([{ unitPriceVnd: 100_000, quantity: 0 }]),
    /Invalid cart/
  );
});
```

Điểm thiết kế cần chú ý là test gọi trực tiếp chính sách, không mock HTTP controller. Cần kiểm thử riêng việc HTTP adapter xác thực JSON, xử lý lỗi và ánh xạ kết quả; việc đó không quyết định số lượng thư mục của domain.

## 5. Ví dụ 2: nghiệp vụ ghi danh có phụ thuộc dữ liệu thực sự

Sau khi nền tảng học tập có tính năng ghi danh khóa học, một use case phải:

1. Tìm các khóa tiên quyết của khóa học người học muốn đăng ký.
2. Lấy danh sách khóa học người học đã hoàn thành.
3. Kiểm tra đủ điều kiện nghiệp vụ.
4. Ghi một lượt ghi danh nếu hợp lệ.
5. Trả kết quả để adapter HTTP/CLI chuyển thành phản hồi phù hợp.

Vì có dữ liệu từ persistence, ta cần ranh giới giữa **chính sách** và **cơ chế đọc/ghi**. Số thư mục có thể là ba nhóm bên trong module `enrollment` cùng một bootstrap dùng chung:

```text
src/
  enrollment/
    domain/
      eligibility.ts
    application/
      enroll-learner.ts
    adapters/
      http/
        enrollment-handler.ts
      persistence/
        sql-course-catalog.ts
        sql-learning-history.ts
        sql-enrollment-store.ts
  bootstrap/
    main.ts
```

Thư mục `adapters/persistence` sử dụng driver SQL bên trong implementation, nên chưa cần một thư mục tầng thứ tư chỉ để đặt driver. Điều quan trọng là `domain/` và `application/` không import `adapters/`.

### 5.1. Domain giữ quy tắc đủ điều kiện

```ts
// enrollment/domain/eligibility.ts
export function hasAllPrerequisites(
  requiredCourseIds: readonly string[],
  completedCourseIds: readonly string[]
): boolean {
  const completed = new Set(completedCourseIds);
  return requiredCourseIds.every((courseId) => completed.has(courseId));
}
```

Hàm chỉ trả lời câu hỏi nghiệp vụ: đã hoàn thành toàn bộ khóa tiên quyết chưa? Nó không cần biết dữ liệu được lấy từ SQL, file CSV hay API. Với danh sách tiên quyết rỗng, `every` trả `true`, phù hợp với chính sách “không có tiên quyết thì đã thỏa điều kiện tiên quyết”; các quy tắc khác như khóa học còn mở hoặc quyền truy cập có thể được bổ sung khi có yêu cầu.

### 5.2. Use case định nghĩa đúng năng lực I/O cần sử dụng

```ts
// enrollment/application/enroll-learner.ts
import { hasAllPrerequisites } from "../domain/eligibility";

export interface CourseCatalog {
  requiredCourses(courseId: string): Promise<readonly string[]>;
}

export interface LearningHistory {
  completedCourses(learnerId: string): Promise<readonly string[]>;
}

export interface EnrollmentStore {
  save(learnerId: string, courseId: string): Promise<void>;
}

export type EnrollInput = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{ status: "ENROLLED" }>
  | Readonly<{ status: "REJECTED"; reason: "PREREQUISITES" }>;

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly history: LearningHistory,
    private readonly enrollments: EnrollmentStore
  ) {}

  async execute(input: EnrollInput): Promise<EnrollResult> {
    const [required, completed] = await Promise.all([
      this.courses.requiredCourses(input.courseId),
      this.history.completedCourses(input.learnerId)
    ]);

    if (!hasAllPrerequisites(required, completed)) {
      return { status: "REJECTED", reason: "PREREQUISITES" };
    }

    await this.enrollments.save(input.learnerId, input.courseId);
    return { status: "ENROLLED" };
  }
}
```

Ba port diễn đạt **nhu cầu của use case**: đọc tiên quyết, đọc lịch sử học tập, lưu ghi danh. Chúng không nhắc tới table, ORM, transaction API hay `HttpRequest`. Có một implementation SQL duy nhất cũng đủ lý do tạo các port này: database là phụ thuộc ngoài có thật; use case cần được kiểm thử và sửa độc lập khỏi database.

Không nhất thiết cả hệ thống phải có ba repository tổng quát tương ứng ba port. Mỗi port có đúng phương thức cần cho hành vi hiện tại; application sở hữu hợp đồng, adapter chọn cách hiện thực.

### 5.3. Adapter che chi tiết SQL và cấu trúc bản ghi

```ts
// enrollment/adapters/persistence/sql-learning-history.ts
import {
  type LearningHistory
} from "../../application/enroll-learner";

type EnrollmentDb = {
  findCompletedCourseRows(
    learnerId: string
  ): Promise<readonly { course_code: string }[]>;
};

export class SqlLearningHistory implements LearningHistory {
  constructor(private readonly db: EnrollmentDb) {}

  async completedCourses(learnerId: string): Promise<readonly string[]> {
    const rows = await this.db.findCompletedCourseRows(learnerId);
    return rows.map((row) => row.course_code);
  }
}
```

`SqlLearningHistory` phụ thuộc vào `LearningHistory` do application định nghĩa. Ngược lại, `EnrollLearner` chỉ phụ thuộc vào interface và domain function. Các adapter SQL khác hiện thực `CourseCatalog` và `EnrollmentStore` theo cùng hướng này.

Composition root khởi tạo các implementation cụ thể:

```ts
// bootstrap/main.ts — mã minh họa phần lắp ghép
const enrollLearner = new EnrollLearner(
  new SqlCourseCatalog(db),
  new SqlLearningHistory(db),
  new SqlEnrollmentStore(db)
);
const handler = new EnrollmentHttpHandler(enrollLearner);
```

Trong ứng dụng thực, `db`, các lớp adapter và `EnrollmentHttpHandler` được import/khởi tạo tại bootstrap. Đoạn lắp ghép này cố ý chỉ minh họa nơi được phép biết cả interface, implementation và giao thức.

### 5.4. Hướng phụ thuộc vẫn nhất quán

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> APP["Application<br/>EnrollLearner + 3 ports"]
    SQL["SQL adapters"] --> APP
    APP --> DOMAIN["Domain<br/>hasAllPrerequisites"]
    BOOT["Composition root"] --> HTTP
    BOOT --> SQL
    BOOT --> APP
```

**Lúc chạy**, `EnrollLearner` gọi một đối tượng `SqlLearningHistory`. **Lúc biên dịch**, chỉ `SqlLearningHistory` import port `LearningHistory`; use case không import SQL adapter. Đó là dependency inversion ở một ranh giới I/O đang thật sự tồn tại.

### 5.5. Test use case với fake port

```ts
// enrollment/application/enroll-learner.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EnrollLearner,
  type CourseCatalog,
  type LearningHistory,
  type EnrollmentStore
} from "./enroll-learner";

test("thiếu khóa tiên quyết thì không lưu ghi danh", async () => {
  const courses: CourseCatalog = {
    requiredCourses: async () => ["intro-to-programming"]
  };
  const history: LearningHistory = {
    completedCourses: async () => []
  };
  let saved = false;
  const enrollments: EnrollmentStore = {
    save: async () => {
      saved = true;
    }
  };

  const result = await new EnrollLearner(
    courses,
    history,
    enrollments
  ).execute({ learnerId: "learner-1", courseId: "advanced-architecture" });

  assert.deepEqual(result, {
    status: "REJECTED",
    reason: "PREREQUISITES"
  });
  assert.equal(saved, false);
});
```

Test này không cần SQL driver hoặc HTTP server. Ta kiểm chứng chính sách “không ghi danh khi thiếu tiên quyết”, còn mapping và câu truy vấn của SQL adapter cần được kiểm chứng bằng integration test riêng.

**Giới hạn của ví dụ:** nếu hệ thống yêu cầu ngăn ghi danh trùng lặp, bảo đảm tính đúng khi dữ liệu tiên quyết thay đổi đồng thời hoặc ghi nhiều bảng trong cùng một giao dịch, cần xác định bất biến và ranh giới transaction ở nơi lưu trữ. Việc có port không tự giải quyết race condition hay tính nguyên tử dữ liệu.

## 6. Chọn cách tổ chức theo quy mô và lý do thay đổi

Không có bảng quy đổi cứng “ứng dụng nhỏ = hai tầng, ứng dụng lớn = bốn tầng”. Các tình huống sau là lựa chọn khởi đầu để cân nhắc:

| Bối cảnh | Cấu trúc có thể phù hợp | Vì sao |
| --- | --- | --- |
| Công cụ tính toán thuần túy, không I/O | Một module chứa hàm/domain policy; wrapper CLI/HTTP nếu có | Chưa cần repository, interface hoặc container |
| REST API có một nghiệp vụ và lưu SQL | Domain/application, inbound/outbound adapter, bootstrap; thư mục có thể gộp nếu nhỏ | Database và HTTP đã là phụ thuộc cần cô lập |
| Modular monolith nhiều tính năng | `features/enrollment/{domain,application,adapters}`, `features/billing/{...}` | Giữ mã cùng một năng lực ở gần nhau, tránh thư mục toàn cục quá lớn |
| Nghiệp vụ phức tạp, nhiều quy tắc độc lập | Tách rõ entity, value object, domain policy, application workflow, port/adapters | Bất biến và use case có vòng đời thay đổi khác nhau |
| Nhiều kênh giao tiếp REST, CLI, events | Nhiều inbound adapter dùng chung use case và model nội bộ | Không sao chép chính sách cho từng giao thức |
| Nhiều nhà cung cấp thanh toán/lưu trữ thật sự | Port theo nhu cầu use case, nhiều outbound adapter và wiring phù hợp | Tránh coupling với SDK/contract của từng vendor |
| Nhiều nhóm, nhiều vùng nghiệp vụ có quyền sở hữu riêng | Ranh giới module rõ, có thể tách package hoặc deploy khi lợi ích đã được xác nhận | Giảm lan truyền thay đổi; deployment là quyết định bổ sung |

Hãy đánh giá từng feature vì một module `pricing` có thể chỉ cần một domain function, trong khi module `enrollment` có nhiều use case và adapter. **Không phải mọi module trong cùng repository đều phải có cây thư mục giống hệt nhau.**

## 7. Tổ chức theo tầng toàn cục hay theo tính năng?

Hai cấu trúc sau có thể đều tuân thủ Clean Architecture nếu hướng import được giữ đúng.

### 7.1. Theo tầng toàn cục

```text
src/
  domain/
    pricing/
    enrollment/
  application/
    pricing/
    enrollment/
  adapters/
    http/
    persistence/
  bootstrap/
```

Ưu điểm: dễ nhìn thấy các loại trách nhiệm ở quy mô nhỏ và dễ áp dụng một số quy tắc import theo package. Hạn chế: khi tính năng tăng, mã của một nghiệp vụ nằm rải rác; thư mục `adapters/` hoặc `application/` có thể rất lớn, việc xác định quyền sở hữu theo nhóm trở nên khó.

### 7.2. Theo feature/module với tầng cục bộ

```text
src/
  modules/
    pricing/
      domain/
      application/
      adapters/
    enrollment/
      domain/
      application/
      adapters/
  bootstrap/
```

Ưu điểm: hành vi, test và adapter của một năng lực nghiệp vụ ở gần nhau; dễ xác định nhóm chịu trách nhiệm và thay đổi theo feature. Hạn chế: cần quy ước rõ giao tiếp giữa các module, tránh `enrollment/adapters` đọc thẳng database của `pricing` hoặc import file nội bộ của module khác.

**Lựa chọn không nằm ở hình dáng đẹp hơn.** Hãy dựa trên khả năng tìm mã, quyền sở hữu bất biến, chu kỳ thay đổi và đường import. Với cấu trúc theo feature, có thể xây các public API, linter rule hoặc dependency graph rule để cấm truy cập xuyên vào chi tiết adapter/module nội bộ.

### 7.3. Khi chia theo feature, hướng phụ thuộc có hai chiều phân loại

Cần phân biệt:

1. **Trong một feature:** adapter hướng vào application; application hướng vào domain. Domain không phụ thuộc vào adapter/framework.
2. **Giữa các feature:** một module chỉ dùng hợp đồng công khai của module khác khi thật sự có quan hệ nghiệp vụ. Không được cho phép mọi package ở tầng application tùy ý truy cập cấu trúc nội bộ của feature khác chỉ vì “chúng cùng tầng”.

Ví dụ, nếu `enrollment` cần xác minh học viên đã thanh toán gói học, nó nên làm việc qua một hợp đồng năng lực được xác định rõ, chẳng hạn `SubscriptionEntitlementReader`, hoặc qua API/event được quản lý; không nên đọc trực tiếp bảng `billing.subscriptions` mà `billing` sở hữu. Việc tạo hợp đồng này có lý do rõ: năng lực xác minh quyền học cần thiết trong use case.

## 8. Khi nào nên gộp tầng, khi nào nên thêm tầng?

### 8.1. Gộp khi trách nhiệm thực sự đơn giản

Nên cân nhắc gộp code khi những phần vốn bị tách ra chỉ có vai trò truyền tiếp:

```ts
// Nhiều lớp trung gian không mang thêm quy tắc:
class PriceFacade {
  constructor(private readonly manager: PriceManager) {}
  getQuote(input: QuoteInput) {
    return this.manager.getQuote(input);
  }
}

class PriceManager {
  constructor(private readonly calculator: PriceCalculator) {}
  getQuote(input: QuoteInput) {
    return this.calculator.getQuote(input);
  }
}
```

Nếu `Facade` và `Manager` không chuyển giao thức, không kiểm soát transaction, không phối hợp use case và không sở hữu policy riêng, chúng làm tăng quãng đường đọc mã. Một hàm/application service có trách nhiệm rõ có thể tốt hơn.

Gộp tầng **không** có nghĩa đẩy logic kiểm tra đủ điều kiện ghi danh vào HTTP controller, hoặc truyền `Prisma.User` vào domain policy. Những cách gộp đó tạo phụ thuộc sai hướng.

### 8.2. Thêm tầng hoặc ranh giới khi có lực thay đổi cụ thể

Những dấu hiệu có giá trị:

- Nhiều inbound channel (REST, CLI, event consumer) cần dùng chung một chính sách mà không sao chép.
- Use case bắt đầu cần điều phối transaction hoặc nhiều adapter; chính sách domain phải được tách khỏi workflow.
- Một SDK/database mới xuất hiện và cần che kiểu dữ liệu, lỗi, lifecycle khỏi use case.
- Một nhóm quy tắc nghiệp vụ có bất biến riêng cần được bảo vệ trước nhiều lối vào.
- Hai năng lực nghiệp vụ phát hành hoặc thay đổi độc lập, đang tạo nhiều sửa đổi xuyên module.
- Một hệ thống bên ngoài thường gây test chậm/khó lặp lại; port nhỏ giúp test use case độc lập.

Sự thay đổi có thể dẫn tới thêm một package, interface hoặc adapter; không nhất thiết phải tạo thêm một **vòng tròn kiến trúc toàn cục**.

### 8.3. Không dùng số lượng class hay số thư mục làm thước đo

Một dự án có 20 lớp không hiển nhiên có kiến trúc tốt hơn dự án có 5 lớp. Một class có một implementation cũng không hiển nhiên thừa: port repository giữ SQL khỏi application có lợi ích thật. Tương tự, một module ít class có thể vẫn coupling cao nếu trực tiếp dùng database model hoặc global state ở mọi nơi.

Thước đo đáng dùng hơn là **phạm vi lan truyền thay đổi, tính độc lập của test, khả năng hiểu trách nhiệm và tính tuân thủ Dependency Rule**.

## 9. Các anti-pattern khi sao chép cứng bốn thư mục

| Biểu hiện | Tại sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| `entities/` chứa ORM entity có decorator của framework | Đưa phụ thuộc hạ tầng vào chính sách cốt lõi | Giữ domain model độc lập; ánh xạ ORM model trong adapter |
| `use-cases/` import `SqlRepository` cụ thể | Use case bị ràng buộc vào implementation | Tạo outbound port do application sở hữu; adapter hiện thực port |
| `interface-adapters/` là thư mục hỗn hợp của mọi feature | Khó biết ai sở hữu logic, khó thay đổi một tính năng | Nhóm adapter theo feature hoặc năng lực, giữ giao tiếp công khai |
| `frameworks-and-drivers/` chỉ chứa các lớp chuyển tiếp vô nghĩa | Độ phức tạp tăng nhưng không có boundary mới | Đặt driver ngay trong implementation của adapter thích hợp |
| Mỗi use case có `IUseCase` và `UseCaseImpl` chỉ vì mẫu | Nhiều tên gọi hơn mà không giảm coupling | Dùng class/hàm cụ thể nếu inbound adapter có thể phụ thuộc vào contract use case ổn định |
| Mọi feature đều có bốn thư mục dù ba thư mục rỗng | Cấu trúc phình to; người học nhầm thư mục với trách nhiệm | Chỉ tạo những package có mã và ranh giới thật sự |
| Chia một domain function thành microservice riêng | Thêm mạng, retry, lỗi từng phần, dữ liệu phân tán | Bắt đầu với module logic; tách triển khai khi có yêu cầu rõ |
| Chia theo tầng nhưng để các module tự ý import nội bộ của nhau | Phụ thuộc chéo ngoài dự kiến, thay đổi lan rộng | Public API module, quy tắc import và quyền sở hữu dữ liệu |

### 9.1. Cẩn trọng với thuật ngữ “domain model” và “database model”

Tên `UserEntity` không làm một class của ORM trở thành entity domain. Cần xem hành vi, bất biến và phụ thuộc của nó. Nếu lớp chứa annotation SQL, lazy-loading collection hoặc dùng transaction session, đặt nó ở vùng dữ liệu hạ tầng sẽ an toàn hơn; ứng dụng có thể ánh xạ sang kiểu domain phù hợp.

### 9.2. Cẩn trọng với tầng chung (shared)

Một thư mục `shared/` lớn chứa mọi tiện ích dễ trở thành nơi các module phụ thuộc ngầm vào nhau. Chỉ chia sẻ các khái niệm thực sự ổn định và có chủ sở hữu rõ. Với quy tắc nghiệp vụ riêng, có thể chấp nhận một chút lặp mã ban đầu hơn là gắn hai feature vào abstraction chung chưa có bằng chứng.

## 10. Quy trình chọn và điều chỉnh tầng khi phát triển

### Bước 1. Xác định chính sách cốt lõi

Liệt kê bất biến và quy tắc: “Học viên thiếu tiên quyết không được ghi danh”, “Giỏ từ 500.000 VND được giảm 5%”. Xác định phần nào vẫn đúng nếu đổi UI, database, framework. Đó là ứng viên cho domain policy.

### Bước 2. Xác định use case thực tế

Viết rõ actor, input, output, lỗi dự kiến và các bước điều phối. Nếu mọi thứ chỉ là một phép tính thuần túy, một hàm là đủ. Nếu có workflow đọc dữ liệu, kiểm tra và lưu, một use case riêng có vai trò rõ ràng.

### Bước 3. Vẽ bản đồ phụ thuộc hiện tại

Đánh dấu HTTP, queue, database, SDK, filesystem và các module nghiệp vụ khác. Nếu application đang import `PrismaClient` hoặc `HttpRequest`, đó là vấn đề cần xử lý. Nếu chỉ domain function A gọi domain function B, không tự động cần thêm interface.

### Bước 4. Tạo boundary tại nơi có nhu cầu cô lập thật

Tách inbound adapter khi có giao thức, outbound port khi có I/O cần đảo chiều phụ thuộc, domain policy khi có bất biến cần bảo vệ. Đặt port ở phía cần năng lực và gọi bằng ngôn ngữ nghiệp vụ: `LearningHistory.completedCourses` có ý nghĩa hơn `DatabaseGateway.query`.

### Bước 5. Chọn cây thư mục thuận tiện cho nhóm

Với ít feature, tổ chức theo tầng toàn cục có thể dễ đọc. Với nhiều feature và quyền sở hữu rõ, tổ chức theo module/feature thường thuận tiện. Trong cả hai cách, ranh giới logic được quyết định bởi interface, import và dữ liệu; thư mục chỉ hỗ trợ thực thi quy tắc.

### Bước 6. Kiểm tra bằng các thay đổi giả định

Thử ba tình huống: đổi REST thành CLI; đổi SQL thành API; thay đổi quy tắc tiền giảm. Xem phần mã nào phải sửa. Hệ thống có boundary đúng sẽ giữ thay đổi giao thức, công nghệ và chính sách trong các khu vực tương ứng, trừ khi yêu cầu thật sự thay đổi hợp đồng.

### Bước 7. Bảo vệ hướng phụ thuộc bằng công cụ và test

Có thể dùng quy tắc import, lint, dependency graph hoặc package visibility để ngăn `domain → adapters`, `application → framework` và chu trình giữa module. Viết unit test cho policy/use case với fake port; integration test cho SQL, HTTP và các hợp đồng I/O.

### Bước 8. Refactor khi cấu trúc không còn phản ánh nghiệp vụ

Khi một module quá lớn hoặc nhiều phần thay đổi độc lập, hãy tách theo trách nhiệm có thật, di chuyển adapter và cập nhật public API. Khi một tầng chỉ truyền lời gọi mà không có lý do tồn tại, có thể gộp lại. Việc thêm/bớt tầng là hoạt động bảo trì bình thường, không phải dấu hiệu Clean Architecture thất bại.

## 11. Bài tập ứng dụng: ba hệ thống, ba cấu trúc

Xét ba bối cảnh trong cùng nền tảng học tập:

**Bối cảnh A — Máy tính điểm nội bộ:** nhận danh sách điểm đã xác thực và trọng số, trả điểm trung bình; không lưu dữ liệu hoặc gọi hệ thống ngoài.

**Bối cảnh B — Đăng ký khóa học:** có quy tắc tiên quyết, đọc lịch sử học tập từ SQL, ghi danh và trả response HTTP.

**Bối cảnh C — Hoàn tiền khóa học:** cần kiểm tra chính sách hoàn tiền, lấy giao dịch, gọi cổng thanh toán ngoài, ghi ledger và phát sự kiện kiểm toán. Có yêu cầu rõ về retry, idempotency và tính nhất quán dữ liệu.

**Yêu cầu:** Với mỗi bối cảnh, phác thảo nhóm trách nhiệm/module; giải thích nơi cần port/adapters; vẽ hướng import quan trọng; chọn cách kiểm thử; chỉ ra một abstraction có nguy cơ bị tạo quá sớm.

**Một hướng giải tham khảo:**

| Bối cảnh | Cấu trúc hợp lý | Ranh giới và kiểm thử |
| --- | --- | --- |
| **A** | Một module `grading` với hàm domain, thêm wrapper CLI/HTTP nếu cần | Test công thức thuần túy; chưa cần repository hoặc strategy đa thuật toán khi chưa có biến thể |
| **B** | Module `enrollment` gồm domain policy, application use case, HTTP và SQL adapters, bootstrap | Port đọc tiến độ và lưu ghi danh do application sở hữu; unit test dùng fake, integration test SQL/HTTP |
| **C** | Module `refund` với domain refund policy, use case điều phối, payment/ledger/event adapters và transaction/outbox tùy hợp đồng nhất quán | Cần hợp đồng I/O rõ, idempotency, xử lý lỗi; kiểm thử policy, retry/integration và failure cases |

Trong **C**, nhiều adapter không có nghĩa tự động nên thêm microservice hoặc tách tất cả bước thành nhiều tầng “manager”. Thiết kế transaction, idempotency và event/outbox cần xuất phát từ yêu cầu nhất quán thực tế, không từ mong muốn làm sơ đồ nhiều vòng hơn.

## 12. Checklist đánh giá cấu trúc trước khi chốt

Đối với mỗi module, hãy trả lời:

1. **Chính sách ở đâu?** Người đọc có thể tìm được entity, bất biến và quy tắc nghiệp vụ mà không phải đọc HTTP handler hoặc SQL query không?
2. **Use case điều phối gì?** Có công việc ứng dụng thật, hay chỉ là một lớp gọi chuyển tiếp vô nghĩa?
3. **Mã nguồn phụ thuộc hướng nào?** Domain/application có import framework, adapter, driver cụ thể hoặc model database không?
4. **Port nào giải quyết phụ thuộc thật?** Mỗi interface có phục vụ nhu cầu I/O, test hoặc hợp đồng module rõ ràng không?
5. **Dữ liệu có được ánh xạ tại boundary?** Có truyền `Request`, ORM model hay SDK response sâu vào policy không?
6. **Module có gắn kết theo nghiệp vụ?** Các phần trong cùng module thay đổi vì những lý do liên quan không?
7. **Tổ chức thư mục có hỗ trợ bảo trì?** Tìm toàn bộ hành vi ghi danh có phải mở nhiều thư mục toàn cục khó quản lý không?
8. **Kiểm thử độc lập được không?** Có thể test chính sách/use case không cần chạy web server, SQL và SDK ngoài không?
9. **Chi phí thêm tầng có đáng không?** Tầng mới thực hiện trách nhiệm riêng hay chỉ truyền lời gọi?
10. **Khi nhu cầu thay đổi, cấu trúc có thích nghi được không?** Có thể bổ sung adapter, port hoặc tách module mà vẫn giữ quy tắc phụ thuộc cốt lõi không?

Đây là câu hỏi đánh giá, không phải một hệ thống điểm số để tối ưu số lượng file.

## 13. Kết luận

Clean Architecture tách **chính sách nghiệp vụ** khỏi **cơ chế giao tiếp và lưu trữ** bằng các boundary có hướng phụ thuộc nhất quán. Bốn vòng tham chiếu giúp nhận biết trách nhiệm, nhưng **không phải mẫu bắt buộc gồm bốn thư mục, bốn package, bốn project hay bốn service**.

Với một phép tính thuần túy, có thể chỉ cần một module chính sách và adapter giao diện mỏng. Khi xuất hiện workflow và I/O thật, thêm use case và các port/adapters phù hợp. Khi hệ thống lớn lên, tổ chức theo feature, chia module hoặc thêm ranh giới triển khai nếu các yêu cầu thay đổi, sở hữu và vận hành biện minh cho điều đó.

**Câu hỏi quyết định không phải “đã đủ bốn tầng chưa?”, mà là “các quy tắc nghiệp vụ đang được bảo vệ khỏi những chi tiết nào, và mỗi ranh giới hiện tại giúp hệ thống dễ thay đổi, kiểm thử hoặc hiểu hơn ra sao?”**
