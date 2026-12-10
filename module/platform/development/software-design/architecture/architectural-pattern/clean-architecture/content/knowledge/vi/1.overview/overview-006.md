# Khả năng kiểm thử nghiệp vụ mà không khởi động hạ tầng

## 1. Mục tiêu và ý nghĩa

Một lợi ích quan trọng của **Clean Architecture** là có thể kiểm tra các quyết định nghiệp vụ mà **không cần chạy web server, kết nối cơ sở dữ liệu, khởi tạo message broker hoặc nạp toàn bộ framework**. Đây là hệ quả trực tiếp của **Dependency Rule**: mã ở vòng trong chứa chính sách nghiệp vụ không phụ thuộc vào chi tiết kỹ thuật ở vòng ngoài.

Sau bài này, người học có thể:

- Phân biệt kiểm thử quy tắc nghiệp vụ với kiểm thử cách hệ thống giao tiếp cùng hạ tầng.
- Thiết kế entity, use case và các interface (*port/boundary*) để thay database, đồng hồ hệ thống và dịch vụ bên ngoài bằng đối tượng kiểm thử.
- Viết unit test cho chính sách thuần và use-case test với fake, kiểm tra cả kết quả lẫn tác động lên cổng lưu trữ.
- Xác định những rủi ro vẫn phải được kiểm tra bằng integration test và end-to-end test.

Khả năng kiểm thử độc lập hạ tầng không có nghĩa là mọi phần mềm đều có thể được kiểm chứng hoàn toàn bằng unit test. Nó có nghĩa là **phần quyết định đúng/sai theo nghiệp vụ có thể được kiểm thử nhanh, có kiểm soát và ít phụ thuộc môi trường**.

## 2. Vì sao việc gắn nghiệp vụ với hạ tầng làm kiểm thử khó khăn?

Giả sử chức năng áp mã giảm giá được viết ngay trong HTTP controller:

~~~ts
// Ví dụ minh họa cách tổ chức khó kiểm thử
async function applyCouponHttp(req: any, res: any) {
  const order = await orm.order.findUnique({
    where: { id: req.body.orderId },
  });
  const coupon = await orm.coupon.findUnique({
    where: { code: req.body.couponCode },
  });

  if (order.status !== "draft") {
    return res.status(409).json({ error: "ORDER_NOT_DRAFT" });
  }
  if (new Date() > new Date(coupon.validUntil)) {
    return res.status(409).json({ error: "COUPON_EXPIRED" });
  }

  const discount = Math.floor(order.subtotalVnd * coupon.percent / 100);
  await orm.order.update({
    where: { id: order.id },
    data: { discountVnd: discount },
  });
  return res.json({ payableVnd: order.subtotalVnd - discount });
}
~~~

Đoạn trên gom nhiều trách nhiệm vào cùng một nơi: đọc HTTP, truy vấn ORM, lấy thời gian thực, thực thi điều kiện nghiệp vụ, cập nhật database và tạo HTTP response. Một bài kiểm thử về quy tắc “đơn hàng đã thanh toán không được giảm giá” có thể phải chuẩn bị request/response, ORM mock và dữ liệu database. Thay đổi framework hoặc schema cũng dễ khiến các bài kiểm thử nghiệp vụ bị ảnh hưởng.

Ngoài vấn đề phụ thuộc, ví dụ còn bỏ sót kiểm tra dữ liệu không tồn tại, áp mã lặp lại và quy tắc biểu diễn thời hạn. Chúng ta sẽ dùng một thiết kế có trách nhiệm rõ ràng để cô lập các quyết định này.

## 3. Clean Architecture tạo ra ranh giới kiểm thử như thế nào?

Một cách phân chia hữu ích:

| Thành phần | Trách nhiệm | Cách kiểm thử điển hình |
| --- | --- | --- |
| **Entity / domain policy** | Bảo vệ trạng thái và bất biến nghiệp vụ, tính toán theo dữ liệu đầu vào | Unit test trực tiếp, không dùng I/O |
| **Use case / application service** | Điều phối một hành vi: đọc dữ liệu qua port, áp chính sách, lưu kết quả, trả output | Use-case test với fake hoặc stub được truyền vào |
| **Input/output boundary (port)** | Khai báo những gì use case cần, theo ngôn ngữ nghiệp vụ | Được thay bằng fake trong use-case test; kiểm tra hợp đồng ở tầng adapter |
| **Interface adapter** | Chuyển HTTP, SQL, message hoặc dữ liệu từ hệ ngoài thành dạng mà core hiểu | Integration/contract test cho adapter |
| **Composition root** | Lắp các implementation thực vào use case ở điểm khởi động ứng dụng | Kiểm thử cấu hình hoặc smoke test khi cần |

Sơ đồ dưới đây mô tả **hướng phụ thuộc mã nguồn**. Controller và adapter biết tới core; core chỉ biết các interface do chính core định nghĩa.

~~~mermaid
flowchart TB
    Controller["HTTP controller<br/>(interface adapter)"] --> UseCase["ApplyCoupon<br/>(use case)"]
    UseCase --> Policy["applyCouponPolicy<br/>(domain policy)"]
    UseCase --> Ports["Orders, Coupons, BusinessClock<br/>(ports thuộc core)"]
    DbAdapter["SQL/ORM adapter"] -. "triển khai" .-> Ports
    ClockAdapter["System clock adapter"] -. "triển khai" .-> Ports
    Root["Composition root"] --> Controller
    Root --> DbAdapter
    Root --> ClockAdapter
~~~

Ở **runtime**, use case gọi phương thức trên một đối tượng repository cụ thể. Nhưng ở **mã nguồn**, use case tham chiếu interface do vòng trong sở hữu; adapter ngoài triển khai interface đó. Đây chính là *Dependency Inversion* giúp tuân thủ Dependency Rule.

Đừng đặt kiểu dữ liệu ORM, đối tượng HTTP request, kết nối SQL hay hàm đọc biến môi trường vào chữ ký của domain/use case. Những chi tiết đó được chuyển đổi ở ranh giới adapter.

## 4. Ví dụ xuyên suốt: áp mã giảm giá cho đơn hàng

### 4.1. Xác định quy tắc và đầu vào

Giả sử hệ thống bán khóa học áp dụng các quy tắc:

1. Chỉ đơn hàng ở trạng thái **draft** được nhận mã giảm giá.
2. Mỗi đơn hàng chỉ được áp **một mã**.
3. Mã phải tồn tại và chưa hết hạn, tính theo **ngày nghiệp vụ**.
4. Phần trăm giảm giá là số nguyên từ 1 đến 100; giá trị giảm được làm tròn xuống đơn vị đồng.
5. Sau khi hợp lệ, đơn hàng được lưu; use case trả về số tiền giảm và số tiền phải thanh toán.

Ta mô hình hóa **Order** và **Coupon** bằng dữ liệu miền đơn giản, đặt phép chuyển trạng thái vào domain policy, còn việc tải/lưu vào use case. Để ví dụ tập trung vào ranh giới kiểm thử, domain policy được viết như hàm thuần thay vì một class entity có phương thức; cả hai lựa chọn đều có thể phù hợp Clean Architecture.

### 4.2. Mã core không import framework hay ORM

Tệp minh họa **src/core/apply-coupon.ts**:

~~~ts
export type Order = Readonly<{
  id: string;
  status: "draft" | "paid";
  subtotalVnd: number;
  discountVnd: number;
  appliedCouponCode: string | null;
}>;

export type Coupon = Readonly<{
  code: string;
  percent: number;
  validUntil: string; // Ngày chuẩn hóa YYYY-MM-DD
}>;

export class BusinessRuleViolation extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Domain policy: nhận dữ liệu, trả dữ liệu mới, không làm I/O.
export function applyCouponPolicy(
  order: Order,
  coupon: Coupon,
): Order {
  if (order.status !== "draft") {
    throw new BusinessRuleViolation("ORDER_NOT_DRAFT");
  }
  if (order.appliedCouponCode !== null) {
    throw new BusinessRuleViolation("COUPON_ALREADY_APPLIED");
  }
  if (!Number.isSafeInteger(order.subtotalVnd) || order.subtotalVnd <= 0) {
    throw new BusinessRuleViolation("INVALID_SUBTOTAL");
  }
  if (!Number.isInteger(coupon.percent) ||
      coupon.percent < 1 || coupon.percent > 100) {
    throw new BusinessRuleViolation("INVALID_DISCOUNT_RATE");
  }

  // Nhân và chia trên số nguyên; kết quả không vượt subtotal an toàn.
  const discountVnd = Number(
    (BigInt(order.subtotalVnd) * BigInt(coupon.percent)) / 100n,
  );

  return {
    ...order,
    discountVnd,
    appliedCouponCode: coupon.code,
  };
}

// Output ports: core sở hữu hợp đồng, adapter ngoài sẽ triển khai.
export interface Orders {
  findById(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

export interface Coupons {
  findByCode(code: string): Promise<Coupon | null>;
}

export interface BusinessClock {
  todayISO(): string; // YYYY-MM-DD theo múi giờ đã thống nhất
}

export class ApplyCoupon {
  constructor(
    private readonly orders: Orders,
    private readonly coupons: Coupons,
    private readonly clock: BusinessClock,
  ) {}

  async execute(command: {
    orderId: string;
    couponCode: string;
  }): Promise<{ discountVnd: number; payableVnd: number }> {
    const order = await this.orders.findById(command.orderId);
    if (!order) {
      throw new BusinessRuleViolation("ORDER_NOT_FOUND");
    }

    const coupon = await this.coupons.findByCode(command.couponCode);
    if (!coupon) {
      throw new BusinessRuleViolation("COUPON_NOT_FOUND");
    }

    // Ngày hết hạn được tính là còn hiệu lực.
    if (coupon.validUntil < this.clock.todayISO()) {
      throw new BusinessRuleViolation("COUPON_EXPIRED");
    }

    const changed = applyCouponPolicy(order, coupon);
    await this.orders.save(changed);

    return {
      discountVnd: changed.discountVnd,
      payableVnd: changed.subtotalVnd - changed.discountVnd,
    };
  }
}
~~~

Trong ví dụ này:

- **Domain policy** xử lý bất biến trạng thái và phép tính; có thể gọi trực tiếp như một hàm thông thường.
- **Use case** kiểm tra sự tồn tại, hiệu lực theo ngày, điều phối các port và lưu dữ liệu.
- **Orders, Coupons, BusinessClock** là những interface thuộc core. Chúng không yêu cầu PostgreSQL, Prisma, Express hay một DI container.
- **Input command** và **output** chỉ chứa dữ liệu ứng dụng. Controller quyết định ánh xạ lỗi nghiệp vụ thành HTTP 400/404/409; mã core không biết HTTP status.

Định dạng ngày phải được chuẩn hóa thống nhất thành YYYY-MM-DD trong một múi giờ nghiệp vụ xác định; khi đó phép so sánh chuỗi theo thứ tự từ điển cho kết quả đúng theo ngày. Trong sản phẩm thực tế, adapter chịu trách nhiệm chuẩn hóa dữ liệu ngày, còn chính sách tiền tệ cần quy định rõ đơn vị, làm tròn, thuế và cách biểu diễn số.

### 4.3. Kiểm thử use case hoàn toàn trong bộ nhớ

Tệp minh họa **test/apply-coupon.test.ts** sử dụng Vitest. Test runner là công cụ chạy kiểm thử; **không có web server, database hoặc bộ chứa dependency injection nào được khởi động**.

~~~ts
import { describe, expect, it } from "vitest";
import {
  ApplyCoupon,
  applyCouponPolicy,
  type BusinessClock,
  type Coupon,
  type Coupons,
  type Order,
  type Orders,
} from "../src/core/apply-coupon";

const originalOrder: Order = {
  id: "order-1",
  status: "draft",
  subtotalVnd: 200_000,
  discountVnd: 0,
  appliedCouponCode: null,
};

const welcomeCoupon: Coupon = {
  code: "WELCOME10",
  percent: 10,
  validUntil: "2026-12-31",
};

class FakeOrders implements Orders {
  private readonly rows = new Map<string, Order>();
  saveCalls = 0;

  constructor(...initial: Order[]) {
    for (const order of initial) this.rows.set(order.id, { ...order });
  }

  async findById(id: string): Promise<Order | null> {
    const stored = this.rows.get(id);
    return stored ? { ...stored } : null;
  }

  async save(order: Order): Promise<void> {
    this.rows.set(order.id, { ...order });
    this.saveCalls += 1;
  }

  snapshot(id: string): Order | null {
    const stored = this.rows.get(id);
    return stored ? { ...stored } : null;
  }
}

function fixture(options: {
  order?: Order;
  coupon?: Coupon | null;
  today?: string;
} = {}) {
  const orders = new FakeOrders(options.order ?? originalOrder);
  const coupon = options.coupon === undefined
    ? welcomeCoupon : options.coupon;

  const coupons: Coupons = {
    async findByCode(code) {
      return coupon && coupon.code === code ? { ...coupon } : null;
    },
  };
  const clock: BusinessClock = {
    todayISO: () => options.today ?? "2026-12-10",
  };

  return {
    orders,
    useCase: new ApplyCoupon(orders, coupons, clock),
  };
}

const command = {
  orderId: "order-1",
  couponCode: "WELCOME10",
};

describe("ApplyCoupon", () => {
  it("áp mã hợp lệ và lưu đơn hàng đã giảm giá", async () => {
    const { orders, useCase } = fixture();

    await expect(useCase.execute(command)).resolves.toEqual({
      discountVnd: 20_000,
      payableVnd: 180_000,
    });
    expect(orders.snapshot("order-1")).toMatchObject({
      discountVnd: 20_000,
      appliedCouponCode: "WELCOME10",
    });
    expect(orders.saveCalls).toBe(1);
  });

  it("từ chối đơn đã thanh toán và không lưu", async () => {
    const { orders, useCase } = fixture({
      order: { ...originalOrder, status: "paid" },
    });

    await expect(useCase.execute(command))
      .rejects.toThrow("ORDER_NOT_DRAFT");
    expect(orders.saveCalls).toBe(0);
  });

  it("từ chối mã hết hạn với ngày do test kiểm soát", async () => {
    const { orders, useCase } = fixture({ today: "2027-01-01" });

    await expect(useCase.execute(command))
      .rejects.toThrow("COUPON_EXPIRED");
    expect(orders.saveCalls).toBe(0);
  });

  it("từ chối áp mã lần thứ hai", async () => {
    const { orders, useCase } = fixture({
      order: { ...originalOrder, appliedCouponCode: "OLD10" },
    });

    await expect(useCase.execute(command))
      .rejects.toThrow("COUPON_ALREADY_APPLIED");
    expect(orders.saveCalls).toBe(0);
  });

  it("từ chối mã không tồn tại", async () => {
    const { orders, useCase } = fixture({ coupon: null });

    await expect(useCase.execute(command))
      .rejects.toThrow("COUPON_NOT_FOUND");
    expect(orders.saveCalls).toBe(0);
  });
});

describe("applyCouponPolicy", () => {
  it("không làm thay đổi đơn hàng đầu vào", () => {
    const changed = applyCouponPolicy(originalOrder, welcomeCoupon);

    expect(changed.discountVnd).toBe(20_000);
    expect(originalOrder.discountVnd).toBe(0);
    expect(originalOrder.appliedCouponCode).toBeNull();
  });
});
~~~

Để chạy riêng ví dụ, cấu hình dự án TypeScript hỗ trợ ES2020 trở lên (do sử dụng BigInt), cài Vitest rồi chạy lệnh **npx vitest run test/apply-coupon.test.ts**. Đây là mã minh họa độc lập với một framework ứng dụng cụ thể.

**Vì sao các kiểm thử này có giá trị?**

- FakeOrders giữ trạng thái trong một Map và sao chép dữ liệu khi đọc/lưu. Nhờ vậy test có thể nhận ra lỗi quên gọi phương thức lưu, thay vì vô tình nhìn thấy đối tượng bị sửa qua tham chiếu chung.
- Fake Coupons quy định chính xác mã nào tồn tại; BusinessClock ấn định ngày. Kiểm thử không thất thường vì thời gian trên máy CI hoặc dữ liệu trong môi trường dùng chung.
- Test kiểm tra cả **output**, **trạng thái được lưu** và **không lưu khi bị từ chối**. Đây là các hành vi quan sát được từ hợp đồng use case.
- Khi đổi ORM, hệ quản trị cơ sở dữ liệu hoặc HTTP framework, các test trên vẫn nên chạy mà không cần sửa miễn là chính sách và hợp đồng core không đổi.

Có thể bổ sung các ca biên: đơn hàng không tồn tại, ngày hết hạn đúng hôm nay, phần trăm 1 và 100, đơn giá quá nhỏ làm giảm giá về 0, dữ liệu tiền không hợp lệ và lỗi khi gọi port lưu. Đặc biệt, ngày hết hạn đúng hôm nay phải **được chấp nhận** theo quy tắc đã công bố.

## 5. Lắp hạ tầng ở composition root

Khi chạy ứng dụng thật, nơi khởi tạo hệ thống sẽ chọn implementation cụ thể cho những interface ở core:

~~~ts
// Pseudocode tại composition root (các adapter được định nghĩa ở tầng ngoài)
const useCase = new ApplyCoupon(
  new PostgresOrders(dbPool),
  new PostgresCoupons(dbPool),
  new VietnamBusinessClock(),
);

const controller = new ApplyCouponHttpController(useCase);
httpRouter.post("/orders/apply-coupon", controller.handle);
~~~

Controller chuyển request thành command, gọi use case rồi ánh xạ output hoặc lỗi thành response. PostgreSQL adapter chuyển bản ghi sang Order/Coupon và triển khai các phương thức port; adapter đồng hồ cung cấp ngày nghiệp vụ. **Phần lớn thiết lập hạ tầng chỉ diễn ra ở composition root và adapter**, vì thế bộ kiểm thử nghiệp vụ không cần đi qua chúng.

Đây cũng là cách tái cấu trúc một hệ thống vốn chứa logic trong controller:

1. Trích quy tắc quyết định trạng thái và phép tính thành domain policy/entity độc lập.
2. Chuyển quy trình nghiệp vụ thành use case nhận command và trả output không phụ thuộc HTTP.
3. Khai báo port theo **nhu cầu của use case**; để adapter triển khai truy vấn và lưu trữ.
4. Đưa bước tạo instance adapter và nối các dependency về composition root.
5. Viết các test cho quy tắc và use case trước khi tối ưu hoặc thay đổi hạ tầng.

Không cần tạo interface cho mọi hàm thuần. Interface hữu ích tại ranh giới có hiệu ứng phụ hoặc biến động như repository, hệ thống thanh toán, đồng hồ, bộ sinh ID và nhà cung cấp email.

## 6. Tầng kiểm thử nào kiểm tra điều gì?

**Không khởi động hạ tầng** là một lựa chọn đúng cho các kiểm thử *quy tắc và orchestration*. Tuy nhiên nó không chứng minh adapter hoạt động đúng với hạ tầng thật.

| Loại kiểm thử | Chạy hạ tầng thật? | Ví dụ điều cần chứng minh |
| --- | --- | --- |
| **Domain unit test** | Không | Mã giảm giá không áp dụng được cho đơn đã thanh toán; phép tính và làm tròn chính xác |
| **Use-case test với fake** | Không | Mã hết hạn bị từ chối; đơn hợp lệ được lưu qua Orders; khi lỗi không gọi save |
| **Adapter integration/contract test** | Có thể cần database hoặc dịch vụ kiểm thử | PostgresOrders ánh xạ dữ liệu đúng, thao tác lưu bền vững, truy vấn trả đúng lỗi |
| **API/consumer contract test** | Tùy mức độ, có thể dùng server kiểm thử | HTTP controller chuyển command, lỗi và response theo hợp đồng API |
| **End-to-end test** | Thường có | Một người dùng thực sự áp mã qua UI/API và đọc được đơn hàng đã cập nhật |

Một số vấn đề **không thể xác nhận chỉ bằng fake**:

- **Giao dịch và cạnh tranh**: hai yêu cầu đồng thời có thể đọc cùng trạng thái đơn, cùng áp mã; việc giữ bất biến cần chiến lược giao dịch, khóa hoặc điều kiện cập nhật nguyên tử ở adapter/database.
- **Sai lệch hợp đồng**: adapter có thể không lưu trường appliedCouponCode, trả kiểu ngày sai hoặc không xử lý null giống như fake.
- **Sự cố I/O**: timeout, retry, lỗi mạng, database ngắt kết nối và các trường hợp ghi không chắc chắn cần kiểm thử ở ranh giới phù hợp.
- **Cấu hình hệ thống**: composition root có thể nối nhầm implementation dù use case tự nó đúng.

Đối với thao tác nhiều bản ghi cần tính nguyên tử, có thể thêm một port như UnitOfWork hoặc thiết kế lệnh lưu có điều kiện theo nghiệp vụ. Không nên giả định việc gọi hai phương thức repository riêng biệt tự động có cùng một transaction.

## 7. Phân biệt fake, stub, mock và kiểm thử hành vi

- **Stub** trả dữ liệu đã định trước, chẳng hạn Coupons trả về một mã còn hạn.
- **Fake** có implementation đơn giản nhưng hoạt động được, chẳng hạn FakeOrders lưu vào Map.
- **Mock/spy** ghi nhận những lời gọi quan trọng, hữu ích nếu hợp đồng yêu cầu tác động như “không được lưu khi lỗi”.

Đừng sao chép toàn bộ cách ORM hoạt động vào fake hoặc viết kỳ vọng cho từng lời gọi nội bộ mà nghiệp vụ không quan tâm. Một bài kiểm thử bền vững ưu tiên **kết quả nghiệp vụ, thay đổi trạng thái và hiệu ứng quan sát được**, để có thể tái cấu trúc thuật toán mà không phải viết lại test.

Ví dụ, việc xác nhận saveCalls bằng 0 trong nhánh lỗi là có ý nghĩa vì đây là bảo đảm “đơn hàng không bị ghi lại khi mã không hợp lệ”. Ngược lại, kiểm tra repository được đọc trước hay sau đồng hồ thường chỉ ràng buộc chi tiết triển khai, trừ khi thứ tự đó thuộc hợp đồng nghiệp vụ.

## 8. Dấu hiệu thiết kế còn khó kiểm thử và cách cải thiện

| Dấu hiệu | Tác động | Hướng xử lý |
| --- | --- | --- |
| Use case tự gọi new Date(), random ID hoặc đọc biến môi trường | Test không quyết định được thời gian, ID hoặc cấu hình | Truyền Clock, IdGenerator hay cấu hình đã chuẩn hóa qua constructor |
| Entity hoặc use case import ORM, SDK cloud, web framework | Unit test phải tải dependency bên ngoài | Đảo chiều phụ thuộc qua port thuộc core; chuyển mã SDK vào adapter |
| Controller chứa phần lớn quy tắc nghiệp vụ | Kiểm thử gắn chặt HTTP và mapping lỗi | Trích entity/domain policy và use case, giữ controller mỏng |
| Test dùng database chung cho mọi trường hợp | Chậm, dễ phụ thuộc dữ liệu và thứ tự chạy | Test nghiệp vụ với fake; dành database riêng cho integration test |
| Mock sâu nhiều lớp và bắt buộc đúng từng lời gọi nội bộ | Thay đổi cấu trúc code làm test vỡ dù hành vi đúng | Assert output, trạng thái và tác động có ý nghĩa ở boundary |
| Core phụ thuộc vào container DI ở runtime | Khó tạo use case độc lập | Dùng constructor thuần; để composition root chịu trách nhiệm wire |

### Danh sách tự kiểm tra

- Có thể gọi domain policy chỉ với dữ liệu đầu vào, không cần mở kết nối hay tạo HTTP request?
- Có thể tự khởi tạo use case bằng các fake nhỏ trong một bài test?
- Có thể điều khiển thời gian, ID và dữ liệu bên ngoài để cùng một input cho cùng kết quả?
- Khi đổi database hoặc framework, các bài kiểm thử chính sách nghiệp vụ có còn giữ nguyên?
- Các adapter và những tính chất như transaction, mapping dữ liệu, kết nối thật có được kiểm thử ở mức riêng phù hợp?

## 9. Kết luận

Clean Architecture nâng cao khả năng kiểm thử bằng cách đặt **quy tắc nghiệp vụ ở vòng trong** và buộc các chi tiết bên ngoài phụ thuộc vào những **boundary do vòng trong định nghĩa**. Domain policy có thể được kiểm tra như hàm thuần; use case có thể được khởi tạo với fake repository và đồng hồ cố định. Chúng ta kiểm chứng nhanh những quyết định cốt lõi mà không khởi động HTTP server, database hay framework ứng dụng.

Giá trị thực sự đến từ việc **phân định đúng trách nhiệm**: kiểm thử nghiệp vụ độc lập để phát hiện lỗi chính sách, rồi dùng kiểm thử adapter và end-to-end ở những nơi cần xác nhận sự tương tác với hạ tầng thật. Hai nhóm này bổ sung cho nhau để hệ thống vừa dễ thay đổi, vừa đáng tin cậy.
