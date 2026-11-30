# Tách trách nhiệm, che giấu thông tin và quản lý sự phụ thuộc

Một chương trình có thể chạy đúng hôm nay nhưng rất khó sửa vào ngày mai. Khi một thay đổi nhỏ về quy tắc nghiệp vụ buộc lập trình viên sửa cả giao diện, truy vấn cơ sở dữ liệu và logic gửi thông báo, vấn đề thường nằm ở **ranh giới giữa các thành phần**.

Ba ý tưởng nền tảng giúp kiểm soát tình trạng đó:

- **Tách trách nhiệm (separation of concerns):** chia hệ thống thành những phần đảm nhiệm các mối quan tâm khác nhau, để mỗi thay đổi có nơi xử lý tương đối rõ ràng.
- **Che giấu thông tin (information hiding):** chỉ công bố những gì bên ngoài cần biết; giữ các quyết định triển khai có khả năng thay đổi ở phía sau một giao diện ổn định.
- **Quản lý sự phụ thuộc (dependency management):** kiểm soát thành phần nào cần biết và gọi thành phần nào, đặc biệt là hướng phụ thuộc giữa quy tắc nghiệp vụ và công nghệ cụ thể.

Ba nguyên tắc bổ trợ nhau: **tách trách nhiệm** xác định ranh giới, **che giấu thông tin** giúp ranh giới đó có ý nghĩa, còn **quản lý sự phụ thuộc** giữ cho các ranh giới không bị phá vỡ khi hệ thống phát triển. Đây là những khái niệm cơ bản trong khoa học máy tính và thiết kế phần mềm, từ một chương trình nhỏ đến hệ thống nhiều dịch vụ.

## 1. Tại sao cấu trúc phần mềm ảnh hưởng đến chi phí thay đổi?

Giả sử một ứng dụng bán hàng có chức năng tạo đơn. Khi nhận yêu cầu từ người dùng, chương trình phải kiểm tra dữ liệu, tính tổng tiền, lưu đơn hàng và trả kết quả qua HTTP. Nếu tất cả việc này nằm trong một hàm, hàm đó có thể ngắn ở phiên bản đầu tiên nhưng dần trở thành điểm phải sửa cho nhiều loại thay đổi:

| Yêu cầu mới | Phần kiến thức thực sự cần thay đổi |
| --- | --- |
| Thay JSON đầu vào hoặc mã HTTP trả về | Giao tiếp HTTP |
| Thêm quy tắc giảm giá | Chính sách tính giá |
| Chuyển từ SQLite sang PostgreSQL | Lưu trữ dữ liệu |
| Thay cách sinh mã đơn | Cấp định danh |
| Bổ sung kiểm tra quyền tạo đơn | Quy tắc phân quyền và lớp thực thi nghiệp vụ |

Nếu mỗi yêu cầu đều bắt buộc sửa cùng một khối mã, các mối quan tâm đang bị trộn lẫn. Hệ quả thường thấy là khó kiểm thử riêng từng quy tắc, dễ gây lỗi dây chuyền và khó cho nhiều người làm việc độc lập.

Hai thuộc tính giúp đánh giá cấu trúc:

- **Cohesion (độ kết dính):** những chức năng bên trong một thành phần liên quan chặt chẽ đến cùng một mục đích hay không. Một thành phần có độ kết dính cao thường dễ đặt tên, giải thích và thay đổi.
- **Coupling (độ ghép nối):** một thành phần biết hoặc dựa vào bao nhiêu chi tiết của các thành phần khác. Ghép nối càng sâu vào chi tiết triển khai, thay đổi càng dễ lan rộng.

Mục tiêu thiết kế thường là **độ kết dính cao và mức ghép nối được kiểm soát**, không phải triệt tiêu mọi liên hệ. Các thành phần bắt buộc phải tương tác để tạo nên hành vi của hệ thống.

## 2. Tách trách nhiệm: đặt mỗi quyết định vào đúng chỗ

### 2.1. Trách nhiệm là gì?

Một *responsibility* là lý do mà một thành phần phải chịu trách nhiệm thực hiện hoặc lý do chính đáng khiến nó cần thay đổi. Ví dụ:

- Bộ điều khiển HTTP chuyển yêu cầu mạng thành dữ liệu đầu vào thích hợp và chuyển kết quả thành phản hồi.
- Dịch vụ ca sử dụng điều phối quy trình tạo đơn.
- Chính sách tính giá quyết định cách tính thành tiền.
- Kho lưu trữ đơn hàng lưu và truy xuất đơn.
- Thành phần gửi email xử lý cách giao tiếp với nhà cung cấp email.

**Separation of concerns (SoC)** là nguyên tắc rộng: mỗi mối quan tâm có một vị trí tương đối độc lập trong thiết kế. **Single Responsibility Principle (SRP)** áp dụng tư tưởng này ở cấp lớp hoặc mô-đun: nên có một nhóm lý do thay đổi có liên quan chặt chẽ, thay vì gom nhiều trách nhiệm do các nhóm yêu cầu độc lập chi phối.

Một lớp có thể có nhiều phương thức mà vẫn thực hiện một trách nhiệm. Ngược lại, một hàm chỉ dài 15 dòng vẫn có thể trộn nhiều trách nhiệm.

### 2.2. Ví dụ: bộ điều khiển làm quá nhiều việc

Đoạn TypeScript dưới đây là ví dụ *cố ý thiết kế chưa tốt*; `db` là đối tượng truy vấn cơ sở dữ liệu giả định:

```ts
async function createOrderHttp(request: HttpRequest) {
  const lines = request.body.lines;

  if (!Array.isArray(lines) || lines.length === 0) {
    return { status: 400, body: { error: "Empty order" } };
  }

  const totalVnd = lines.reduce(
    (sum: number, line: OrderLine) =>
      sum + line.quantity * line.unitPriceVnd,
    0
  );

  const orderId = generateOrderId();
  await db.query(
    "INSERT INTO orders (id, total_vnd) VALUES (?, ?)",
    [orderId, totalVnd]
  );

  return { status: 201, body: { orderId, totalVnd } };
}
```

Hàm đang biết đồng thời về HTTP, cấu trúc dữ liệu nhập, cách tính tiền, sinh mã và SQL. Các chi tiết ấy không phải lúc nào cũng thay đổi cùng nhau.

Cách tổ chức rõ ràng hơn là đặt bộ điều khiển ở ranh giới HTTP, bộ xử lý ca sử dụng ở lớp ứng dụng, quy tắc tính giá trong thành phần chính sách và mã SQL trong bộ thích ứng lưu trữ.

### 2.3. Tách theo mối quan tâm, không chỉ tách theo số dòng

Việc chuyển một hàm dài thành năm hàm nhỏ **chưa chắc** đã tạo ra ranh giới tốt. Nếu năm hàm vẫn dùng chung một cấu trúc dữ liệu nội bộ dễ thay đổi hoặc cùng gọi trực tiếp SQL, chúng vẫn bị ghép nối mạnh.

Khi chọn nơi tách, hãy hỏi:

1. **Điều gì có thể thay đổi độc lập?** Ví dụ: công thức khuyến mãi và công nghệ lưu trữ.
2. **Ai cần biết quyết định đó?** Bộ điều khiển HTTP không cần biết bảng cơ sở dữ liệu được đặt tên thế nào.
3. **Đầu vào và đầu ra tối thiểu là gì?** Một chính sách tính giá có thể nhận các dòng hàng hợp lệ và trả tổng tiền.
4. **Có bất biến nào phải bảo vệ?** Đơn đã thanh toán không được quay về trạng thái nháp tùy ý.
5. **Tách ra có làm đường đi của chương trình dễ hiểu hơn không?** Quá nhiều lớp trung gian cũng có chi phí.

### 2.4. Các cấp độ tách trách nhiệm

| Cấp độ | Ví dụ ranh giới | Vấn đề giải quyết |
| --- | --- | --- |
| Hàm | `calculateTotal` và `validateOrder` | Giữ từng phép biến đổi có mục đích rõ |
| Lớp hoặc mô-đun | `PricingPolicy` và `OrderRepository` | Cô lập quy tắc tính giá khỏi lưu trữ |
| Gói hoặc thư mục | `orders/domain`, `orders/application`, `orders/infrastructure` | Thể hiện hướng phụ thuộc và quyền sở hữu mã |
| Tiến trình hoặc dịch vụ | Dịch vụ đặt hàng và dịch vụ thông báo | Tách triển khai, vận hành khi thật sự cần |

Không có quy tắc rằng mỗi mối quan tâm phải trở thành một microservice. Trong nhiều trường hợp, tách thành các mô-đun của **một ứng dụng duy nhất** đơn giản và đáng tin cậy hơn.

## 3. Che giấu thông tin: bảo vệ ranh giới trước thay đổi

### 3.1. Che giấu điều gì?

*Information hiding* là tư tưởng thiết kế mô-đun quanh những **quyết định có thể thay đổi** và giấu chúng khỏi người dùng mô-đun. Những quyết định thường cần giấu gồm:

- Cấu trúc bảng và câu SQL cụ thể.
- Thuật toán sắp xếp, tìm kiếm, tính chiết khấu.
- Cấu trúc dữ liệu nội bộ: mảng, bản đồ băm, hàng đợi.
- Cách quản lý bộ nhớ đệm, thử lại yêu cầu mạng hoặc phân trang.
- Chi tiết của một thư viện hay dịch vụ bên thứ ba.

Bên ngoài mô-đun chỉ nên thấy **hợp đồng (contract)** cần thiết: thao tác nào được hỗ trợ, dữ liệu hợp lệ, kết quả, lỗi và cam kết hành vi.

**Đóng gói (encapsulation)** là cơ chế nhóm trạng thái và hành vi vào một đơn vị, đồng thời kiểm soát khả năng truy cập, chẳng hạn `private` trong TypeScript/Java. **Che giấu thông tin** là mục tiêu thiết kế rộng hơn: giấu quyết định để tránh làm các thành phần khác lệ thuộc vào quyết định đó. Có `private` nhưng vẫn trả ra cấu trúc nội bộ có thể sửa trực tiếp thì ranh giới vẫn yếu.

### 3.2. Ví dụ: bảo vệ bất biến của kho hàng

Giả sử số lượng tồn kho không được âm. Nếu bất kỳ đoạn mã nào cũng có thể sửa trực tiếp một bản đồ tồn kho, bất biến này rất dễ bị phá vỡ.

```ts
class Inventory {
  private readonly available = new Map<string, number>();

  addStock(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Quantity must be positive");
    }
    this.available.set(
      sku,
      (this.available.get(sku) ?? 0) + quantity
    );
  }

  reserve(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("Invalid quantity");
    }

    const current = this.available.get(sku) ?? 0;
    if (current < quantity) {
      throw new Error("Insufficient stock");
    }
    this.available.set(sku, current - quantity);
  }

  getAvailable(sku: string): number {
    return this.available.get(sku) ?? 0;
  }
}
```

Người sử dụng chỉ gọi `reserve`, `addStock` hoặc `getAvailable`. Họ không cần biết tồn kho đang được cất trong `Map`, cơ sở dữ liệu hay một cấu trúc khác.

Ví dụ này minh họa bất biến **trong một đối tượng và một luồng thực thi**. Với nhiều yêu cầu đặt hàng đồng thời, cần thêm cơ chế nguyên tử ở nơi lưu trữ như giao dịch, khóa hoặc cập nhật có điều kiện. Dùng `private` tự nó không ngăn được hai tiến trình cùng đặt quá số lượng còn lại.

### 3.3. Giao diện công khai nên nhỏ và mang ý nghĩa nghiệp vụ

So sánh hai giao diện của kho đơn hàng:

```ts
// Phơi bày quyết định lưu trữ cho bên gọi:
interface LeakyOrderStore {
  runSql(query: string, params: unknown[]): Promise<unknown>;
}

// Nêu năng lực mà bên gọi thực sự cần:
interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}
```

Ở phiên bản đầu, mọi bên gọi có thể viết SQL và bị ảnh hưởng khi đổi cơ sở dữ liệu hoặc cấu trúc bảng. Ở phiên bản sau, thay đổi nằm trong lớp triển khai `OrderRepository` miễn là hợp đồng vẫn được giữ.

Không nên làm hợp đồng quá rộng. Nếu một ca sử dụng chỉ cần `save`, có thể tách ra một giao diện ghi chuyên biệt. Tuy vậy, chia giao diện thành nhiều mảnh siêu nhỏ chỉ để đạt tiêu chí hình thức có thể làm mã khó theo dõi hơn.

**Một giao diện ổn định là giao diện ổn định về ý nghĩa**, không chỉ ổn định về tên. Thay đổi từ “tổng tiền đã gồm thuế” sang “tổng tiền chưa gồm thuế” có thể phá vỡ hợp đồng ngay cả khi kiểu dữ liệu và chữ ký hàm giữ nguyên.

### 3.4. Đừng để dữ liệu nội bộ thoát ra ngoài

Một mô-đun có thể vô tình để lộ thông tin dù không xuất phương thức SQL. Ví dụ, trả về tham chiếu trực tiếp đến mảng hoặc đối tượng có thể sửa khiến bên gọi thay đổi trạng thái mà không đi qua bước kiểm tra. Có thể dùng bản sao, kiểu chỉ đọc ở mức biên dịch, đối tượng giá trị bất biến hoặc phương thức nghiệp vụ để giới hạn quyền sửa.

Lưu ý: `readonly` của TypeScript chủ yếu là ràng buộc của hệ thống kiểu khi biên dịch; nó không tự tạo tính bất biến sâu ở thời gian chạy.

## 4. Quản lý sự phụ thuộc: ai phải biết ai?

### 4.1. Phụ thuộc là một quan hệ cần thiết nhưng có chi phí

Thành phần A phụ thuộc vào B nếu A phải biết B để biên dịch, xây dựng hoặc chạy đúng. Có nhiều dạng phụ thuộc:

- **Phụ thuộc mã nguồn:** A import lớp, hàm hoặc kiểu từ B.
- **Phụ thuộc lúc chạy:** A cần một đối tượng, cơ sở dữ liệu hay dịch vụ mạng để hoàn thành thao tác.
- **Phụ thuộc dữ liệu:** A dựa vào cấu trúc hay ý nghĩa của dữ liệu B cung cấp.
- **Phụ thuộc thứ tự:** A chỉ hoạt động nếu B đã khởi tạo hoặc thực hiện bước trước.

Không phải mọi phụ thuộc đều xấu. Vấn đề là **phụ thuộc vào đúng mức trừu tượng và theo hướng có thể kiểm soát**.

Đối với ứng dụng nghiệp vụ, quy tắc cốt lõi thường thay đổi vì yêu cầu kinh doanh; thư viện HTTP, driver SQL hay nhà cung cấp email thay đổi vì công nghệ. Để quy tắc nghiệp vụ phụ thuộc trực tiếp vào từng công nghệ khiến phần cốt lõi phải sửa theo các lựa chọn bên ngoài.

### 4.2. Đảo ngược phụ thuộc (Dependency Inversion Principle)

Nguyên tắc đảo ngược phụ thuộc (DIP) có hai ý chính:

1. Mô-đun chính sách cấp cao không nên phụ thuộc trực tiếp vào mô-đun triển khai cấp thấp; cả hai phụ thuộc vào những trừu tượng thích hợp.
2. Trừu tượng không nên bị chi phối bởi chi tiết triển khai; chi tiết triển khai tuân theo hợp đồng trừu tượng.

Ví dụ, `PlaceOrder` chỉ biết `OrderRepository`; lớp `SqlOrderRepository` sẽ thực hiện hợp đồng đó bằng SQL.

```mermaid
flowchart TD
    HTTP["HTTP Controller"] --> UC["PlaceOrder (ca sử dụng)"]
    UC --> PRICE["PricingPolicy (hợp đồng)"]
    UC --> REPO["OrderRepository (hợp đồng)"]
    RULE["StandardPricing (triển khai)"] -. "thực hiện" .-> PRICE
    SQL["SqlOrderRepository (triển khai)"] -. "thực hiện" .-> REPO
    SQL --> DB[("Cơ sở dữ liệu")]
```

Mũi tên liền biểu diễn thành phần dùng hợp đồng; mũi tên nét đứt biểu diễn thành phần thực hiện hợp đồng. Mặc dù lúc chạy `PlaceOrder` sẽ dùng một kho SQL cụ thể, mã nghiệp vụ không cần import lớp SQL ấy. Nơi khởi tạo ứng dụng có trách nhiệm nối chúng với nhau.

### 4.3. Dependency injection không đồng nghĩa với DIP

**Dependency injection (DI)** là kỹ thuật cung cấp đối tượng phụ thuộc từ bên ngoài, thường qua hàm tạo, thay vì để đối tượng tự tạo phụ thuộc trong mã của mình.

```ts
// Phụ thuộc cứng vào một triển khai cụ thể:
class TightOrderService {
  private readonly repo = new SqlOrderRepository(/* ... */);
}

// Phụ thuộc được truyền từ ngoài:
class PlaceOrder {
  constructor(
    private readonly repo: OrderRepository,
    private readonly pricing: PricingPolicy,
    private readonly ids: IdGenerator
  ) {}
}
```

DI giúp thay thế đối tượng trong kiểm thử và trong lúc cấu hình ứng dụng. DIP trả lời câu hỏi sâu hơn: **mã nguồn nên phụ thuộc theo hướng nào và vào hợp đồng do ai định nghĩa?** Ta có thể dùng DI nhưng vẫn ghép chặt nếu tham số hàm tạo là lớp driver cụ thể. Ngược lại, không nhất thiết dùng một thư viện DI để thực hiện DIP; truyền tham số thủ công là đủ trong nhiều ứng dụng.

### 4.4. Tránh phụ thuộc vòng tròn

Nếu mô-đun `orders` import `payments` và `payments` cũng import ngược `orders`, việc thay đổi, kiểm thử và khởi tạo có thể khó kiểm soát.

```text
Phụ thuộc vòng:
orders ---> payments
   ^           |
   |-----------|

Sau khi xem lại trách nhiệm:
checkout ---> orders
    |
    +---------> payments
```

Một mô-đun điều phối cấp cao (`checkout`) có thể gọi hai năng lực độc lập. Một hướng khác là phát sự kiện hoặc định nghĩa hợp đồng ở nơi thích hợp. Chọn cách nào phụ thuộc vào yêu cầu đồng bộ, tính nhất quán và độ phức tạp chấp nhận được. Đừng thêm hàng đợi thông điệp chỉ để xử lý một vòng phụ thuộc trong mã khi việc chuyển trách nhiệm là đủ.

## 5. Ví dụ xuyên suốt: thiết kế chức năng tạo đơn hàng

Ví dụ sau dùng TypeScript và số tiền đồng Việt Nam dưới dạng số nguyên `VND` để dễ quan sát. Các đoạn mã mô tả **lõi của ca sử dụng**; tầng HTTP, cách nạp giá từ danh mục sản phẩm, việc sinh định danh và kết nối cơ sở dữ liệu sẽ được nối ở rìa ứng dụng.

### 5.1. Định nghĩa các hợp đồng ở ranh giới nghiệp vụ

```ts
type OrderLine = {
  sku: string;
  quantity: number;
  unitPriceVnd: number;
};

type Order = {
  id: string;
  lines: readonly OrderLine[];
  totalVnd: number;
};

interface PricingPolicy {
  totalVnd(lines: readonly OrderLine[]): number;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface IdGenerator {
  nextId(): string;
}
```

`PricingPolicy` nói *cần tính tổng tiền*; `OrderRepository` nói *cần lưu đơn*; `IdGenerator` nói *cần lấy mã đơn*. Chúng không buộc ca sử dụng biết thuật toán giảm giá, tên bảng SQL hoặc cách tạo UUID.

Ở hệ thống thật, `unitPriceVnd` phải do phía máy chủ lấy từ nguồn giá đáng tin cậy. **Không tin giá do trình duyệt gửi lên**, vì người dùng có thể thay đổi nội dung yêu cầu. Đây là yêu cầu về ranh giới tin cậy bên cạnh yêu cầu tổ chức mã.

### 5.2. Ca sử dụng chỉ điều phối hành vi cần thiết

```ts
class PlaceOrder {
  constructor(
    private readonly repo: OrderRepository,
    private readonly pricing: PricingPolicy,
    private readonly ids: IdGenerator
  ) {}

  async execute(lines: readonly OrderLine[]) {
    if (lines.length === 0) {
      throw new Error("Order must have at least one line");
    }

    for (const line of lines) {
      if (
        line.sku.trim() === "" ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0
      ) {
        throw new Error("Invalid order line");
      }
    }

    const totalVnd = this.pricing.totalVnd(lines);
    if (!Number.isSafeInteger(totalVnd) || totalVnd < 0) {
      throw new Error("Invalid total");
    }

    const order: Order = {
      id: this.ids.nextId(),
      lines: lines.map((line) => ({ ...line })),
      totalVnd
    };

    await this.repo.save(order);
    return { orderId: order.id, totalVnd: order.totalVnd };
  }
}
```

Ở đây:

- `PlaceOrder` quyết định **trình tự** tạo đơn, kiểm tra tiền điều kiện và lưu kết quả.
- `PricingPolicy` chịu trách nhiệm **cách tính tiền**.
- `OrderRepository` chịu trách nhiệm **cách lưu**.
- `IdGenerator` chịu trách nhiệm **cách tạo mã**.
- Bộ điều khiển HTTP, nếu có, chỉ chuyển đổi dữ liệu và lỗi ở biên giao tiếp.

Việc sao chép các dòng hàng giúp tránh giữ nguyên tham chiếu đến đối tượng đầu vào có thể bị sửa bên ngoài. Đối với dữ liệu phức tạp hơn, cần xem xét đối tượng giá trị bất biến hoặc cơ chế sao chép phù hợp.

### 5.3. Triển khai cụ thể có thể thay mà không sửa ca sử dụng

```ts
class StandardPricing implements PricingPolicy {
  totalVnd(lines: readonly OrderLine[]): number {
    return lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPriceVnd,
      0
    );
  }
}

class InMemoryOrderRepository implements OrderRepository {
  private readonly orders = new Map<string, Order>();

  async save(order: Order): Promise<void> {
    this.orders.set(order.id, {
      ...order,
      lines: order.lines.map((line) => ({ ...line }))
    });
  }

  async findById(id: string): Promise<Order | undefined> {
    const order = this.orders.get(id);
    return order
      ? { ...order, lines: order.lines.map((line) => ({ ...line })) }
      : undefined;
  }
}

class SequentialIds implements IdGenerator {
  private next = 1;

  nextId(): string {
    return "ORD-" + this.next++;
  }
}

// Composition root: nơi nối các triển khai khi khởi tạo.
const repo = new InMemoryOrderRepository();
const service = new PlaceOrder(
  repo,
  new StandardPricing(),
  new SequentialIds()
);
```

`InMemoryOrderRepository` phù hợp cho ví dụ hoặc kiểm thử, **không có tính bền vững sau khi tiến trình kết thúc**. Trong sản phẩm thật, có thể thay bằng `SqlOrderRepository` triển khai cùng hợp đồng, xử lý transaction và lỗi lưu trữ thích hợp. `SequentialIds` cũng chỉ để minh họa; định danh đa tiến trình phải bảo đảm tính duy nhất theo yêu cầu hệ thống.

Một hạn chế thiết kế có chủ ý: ví dụ tách thao tác lưu qua hợp đồng nhưng chưa giải quyết bảo đảm không trùng mã, cập nhật tồn kho đồng thời, thanh toán hay giao dịch phân tán. Những vấn đề này cần cơ chế riêng ở tầng dữ liệu và trong quy trình nghiệp vụ.

### 5.4. Kiểm thử độc lập phần chính sách

Bởi ca sử dụng nhận các phụ thuộc qua hàm tạo, có thể kiểm thử nó mà không cần chạy máy chủ HTTP hay cơ sở dữ liệu thật:

```ts
let savedOrder: Order | undefined;

const fakeRepo: OrderRepository = {
  async save(order) {
    savedOrder = order;
  }
};

const fixedPricing: PricingPolicy = {
  totalVnd() {
    return 125_000;
  }
};

const fixedIds: IdGenerator = {
  nextId() {
    return "ORD-TEST";
  }
};

const useCase = new PlaceOrder(fakeRepo, fixedPricing, fixedIds);
const result = await useCase.execute([
  { sku: "BOOK-01", quantity: 1, unitPriceVnd: 125_000 }
]);

console.assert(result.orderId === "ORD-TEST");
console.assert(result.totalVnd === 125_000);
console.assert(savedOrder?.id === "ORD-TEST");
```

Đây là kiểm thử minh họa cho đường đi thành công; cần thêm tình huống đầu vào không hợp lệ và lỗi lưu dữ liệu. `console.assert` chỉ in chẩn đoán khi điều kiện sai, nên trong dự án thật hãy sử dụng bộ kiểm thử có assertion ném lỗi và báo kết quả rõ ràng. Đồng thời phải có **kiểm thử tích hợp** với bộ lưu trữ SQL thật để xác nhận rằng triển khai tuân thủ hợp đồng; chỉ dùng fake không phát hiện được sai khác về transaction, schema hay ràng buộc duy nhất.

## 6. Điều gì xảy ra khi yêu cầu thay đổi?

Một thiết kế tốt thể hiện giá trị rõ nhất khi xuất hiện thay đổi:

| Thay đổi | Nơi sửa dự kiến | Thành phần ít bị ảnh hưởng |
| --- | --- | --- |
| Thêm chương trình giảm giá | Triển khai `PricingPolicy` hoặc chính sách liên quan | HTTP, kho đơn |
| Chuyển cơ sở dữ liệu | Triển khai `OrderRepository` và cấu hình | Ca sử dụng, chính sách giá |
| Đổi định dạng phản hồi REST | Bộ điều khiển/bộ ánh xạ DTO | Chính sách giá, kho đơn |
| Đổi cách sinh mã | Triển khai `IdGenerator` | Ca sử dụng, chính sách giá |
| Thay quy tắc xác thực quyền đặt hàng | Chính sách phân quyền và nơi gọi chính sách | Driver SQL, cơ chế sinh mã |

Các hàng này là **mục tiêu thiết kế**, không phải bảo đảm tuyệt đối. Nếu thay đổi nghiệp vụ thực sự làm đổi ý nghĩa hợp đồng, nhiều thành phần cần thay đổi là điều hợp lý. Không nên giữ nguyên giao diện cũ bằng mọi giá nếu nó trở nên sai lệch hoặc gây hiểu nhầm.

## 7. Những phụ thuộc phức tạp vẫn cần xử lý riêng

### 7.1. Giao dịch và tác dụng phụ

Tách thành các mô-đun không tự bảo đảm tính nguyên tử. Nếu ca sử dụng vừa ghi đơn vào cơ sở dữ liệu, vừa gọi cổng thanh toán và gửi email, có thể xảy ra tình huống đã thu tiền nhưng lưu đơn thất bại, hoặc email gửi đi rồi giao dịch cơ sở dữ liệu bị rollback.

Cần phân biệt:

- Những thay đổi cùng một cơ sở dữ liệu có thể đưa vào **giao dịch** phù hợp.
- Tác dụng phụ sang dịch vụ khác cần thiết kế **idempotency**, xử lý thử lại, sự kiện bền vững hoặc cơ chế **transactional outbox** tùy yêu cầu.
- Khi cần nhất quán theo nhiều bước dài, có thể dùng quy trình bù trừ như **saga**, đi kèm trạng thái và lỗi rõ ràng.

Ranh giới mô-đun giúp xác định nơi sở hữu từng quyết định. Cơ chế nhất quán mới là thứ bảo vệ dữ liệu khi nhiều thành phần cùng tham gia.

### 7.2. Các mối quan tâm xuyên suốt

Ghi log, đo lường, xác thực và kiểm soát truy cập thường xuất hiện ở nhiều phần hệ thống. Không nhất thiết sao chép mọi đoạn xử lý vào từng ca sử dụng:

- Middleware hoặc adapter thích hợp cho các công việc chung ở biên HTTP, như đọc token hay ghi thời lượng xử lý.
- Quy tắc **ai được phép thực hiện hành động nghiệp vụ nào** nên được thực thi ở ranh giới đáng tin cậy phù hợp, thường ở tầng ứng dụng hoặc miền nghiệp vụ, để không bị bỏ qua khi có một đầu vào khác ngoài HTTP.
- Bộ đo lường và log nên có giao diện rõ, tránh khiến logic cốt lõi phụ thuộc vào thư viện quan sát cụ thể.

### 7.3. Độ ổn định của hợp đồng

Không phải cứ dùng interface là đã cách ly thay đổi. Nếu giao diện `OrderRepository` nhận trực tiếp `SqlRow`, ca sử dụng vẫn phụ thuộc vào mô hình lưu trữ. Nếu một API trả về cả trường nội bộ không cần thiết, bên gọi sẽ dần sử dụng chúng, khiến việc bỏ trường khó khăn.

Hãy xem giao diện như một lời hứa về **hành vi**, **dữ liệu** và **lỗi**. Khi sửa nó, kiểm tra người tiêu thụ hợp đồng và kiểm thử tương thích.

## 8. Sai lầm thường gặp và cách điều chỉnh

| Sai lầm | Vì sao gây hại | Cách điều chỉnh |
| --- | --- | --- |
| Một lớp vừa nhận HTTP, tính giá, lưu SQL, gửi email | Nhiều lý do thay đổi cùng tập trung | Tách adapter, ca sử dụng, chính sách và bộ tích hợp |
| Chia thành hàng chục lớp chỉ chuyển tiếp một phương thức | Tăng số nơi cần đọc mà không thêm ranh giới có ích | Chỉ tạo lớp khi có trách nhiệm hoặc quyết định cần cô lập |
| Lạm dụng interface cho mọi lớp | Tăng chi phí điều hướng, tên và cấu hình | Dùng trừu tượng nơi có nhu cầu thay thế hoặc bảo vệ một ranh giới |
| Cho nơi gọi sửa trực tiếp trạng thái của đối tượng | Dễ phá vỡ bất biến | Cung cấp phương thức diễn đạt thao tác nghiệp vụ |
| Đưa SQL, HTTP request hoặc đối tượng framework vào lõi nghiệp vụ | Làm lõi phụ thuộc vào công nghệ | Chuyển đổi sang kiểu dữ liệu thích hợp tại biên |
| Hai mô-đun import lẫn nhau | Khó thay đổi, khởi tạo và kiểm thử | Xem lại trách nhiệm điều phối hoặc tách hợp đồng dùng chung |
| Kiểm thử toàn bộ chỉ qua HTTP + database | Chậm, khó xác định lỗi ở đâu | Kết hợp kiểm thử đơn vị cho chính sách với kiểm thử tích hợp ở ranh giới |
| Mỗi tính năng thành một microservice | Tăng chi phí mạng, vận hành và nhất quán | Bắt đầu bằng mô-đun rõ ràng, tách tiến trình khi có lý do thực tế |

Có lúc thiết kế đơn giản nhất chỉ là hai hàm trong cùng một tệp. Ranh giới là công cụ để kiểm soát thay đổi, không phải mục tiêu để tối đa hóa số lớp hay số giao diện.

## 9. Quy trình thực hành khi thiết kế hoặc cải tiến mã

**Bước 1 – Liệt kê các hành vi và thay đổi có thể xảy ra.** Với ví dụ đơn hàng: kiểm tra đầu vào, tính giá, lưu dữ liệu, điều phối thanh toán, trình bày phản hồi. Đánh dấu hành vi nào cùng thuộc một chính sách.

**Bước 2 – Xác định phần ổn định và phần dễ đổi.** Quy tắc “đơn cần có ít nhất một dòng hàng” khác với quyết định “lưu bằng PostgreSQL”. Phần cốt lõi chỉ nên biết các năng lực kỹ thuật nó cần.

**Bước 3 – Định nghĩa hợp đồng từ góc nhìn bên sử dụng.** Thay vì thiết kế một lớp SQL rồi buộc mọi bên gọi tuân theo, hãy hỏi ca sử dụng cần thao tác nào: `save(order)`, `findById(id)` hay `reserveStock(sku, quantity)`.

**Bước 4 – Chọn hướng phụ thuộc.** Quy tắc nghiệp vụ gọi hợp đồng; adapter triển khai hợp đồng. Nơi khởi tạo ứng dụng ghép triển khai cụ thể với ca sử dụng.

**Bước 5 – Bảo vệ bất biến và dữ liệu.** Không công bố cấu trúc trạng thái nội bộ nếu bên ngoài không cần. Kiểm tra cả việc sửa đối tượng qua tham chiếu và việc cập nhật đồng thời ở nhiều tiến trình.

**Bước 6 – Kiểm thử theo ranh giới.** Kiểm thử chính sách tính tiền riêng, kiểm thử ca sử dụng bằng fake và kiểm thử việc lưu thật bằng tích hợp. Dùng tình huống lỗi để kiểm chứng hợp đồng.

**Bước 7 – Đánh giá sau một thay đổi thực tế.** Nếu sửa chính sách giá vẫn phải chỉnh nhiều lớp HTTP hay SQL, xem lại nơi đặt trách nhiệm hoặc kiểu dữ liệu bị lộ. Nếu phải đi qua quá nhiều lớp chuyển tiếp, cân nhắc gộp lại.

## 10. Bài tập tự luyện

**Bài 1 – Tìm mối quan tâm bị trộn.** Một hàm `registerUser` vừa kiểm tra email, băm mật khẩu, thực thi SQL, gửi email chào mừng và trả mã HTTP. Hãy phân nhóm trách nhiệm và chỉ ra nhóm nào thay đổi khi đổi nhà cung cấp email.

*Gợi ý:* xác thực dữ liệu và quy tắc tài khoản thuộc ứng dụng/miền, lưu trữ thuộc repository, gửi email thuộc adapter, phản hồi thuộc HTTP. Đổi nhà cung cấp chỉ nên chủ yếu tác động adapter email cùng cấu hình và kiểm thử tích hợp tương ứng.

**Bài 2 – Tìm chi tiết bị lộ.** Một giao diện `CustomerRepository` có phương thức `runSql(text: string)` và mọi dịch vụ nghiệp vụ tự viết câu truy vấn. Điều gì xảy ra nếu đổi tên bảng? Hãy đề xuất hai phương thức theo ý nghĩa nghiệp vụ.

*Gợi ý:* đổi tên bảng có thể lan sang nhiều dịch vụ. Những phương thức như `findById(id)` và `save(customer)` giữ SQL ở phía sau hợp đồng.

**Bài 3 – Điều chỉnh hướng phụ thuộc.** `OrderService` khởi tạo trực tiếp `PostgresOrderRepository` trong hàm tạo. Hãy đổi thiết kế để có thể dùng fake repository trong kiểm thử. Vì sao chỉ chuyển câu lệnh `new` sang một hàm khác trong cùng `OrderService` chưa giải quyết triệt để ghép nối?

*Gợi ý:* truyền `OrderRepository` qua hàm tạo và lắp `PostgresOrderRepository` ở nơi khởi tạo ứng dụng. Nếu `OrderService` vẫn import lớp PostgreSQL thì chính sách cấp cao vẫn biết chi tiết công nghệ.

## 11. Ghi nhớ cốt lõi

Khi xem xét một mô-đun, hãy tự đặt ba câu hỏi:

1. **Trách nhiệm:** mô-đun này phải thay đổi vì những loại yêu cầu nào?
2. **Thông tin:** quyết định nội bộ nào đang bị lộ qua API hoặc dữ liệu trả về?
3. **Phụ thuộc:** nếu thay một thư viện, thuật toán hoặc cơ sở dữ liệu, có bao nhiêu mô-đun khác buộc phải sửa?

Một cấu trúc tốt không loại bỏ hoàn toàn việc sửa nhiều tệp. Nó giúp những thay đổi thường gặp diễn ra ở **đúng nơi**, giữ bất biến được bảo vệ và giúp người phát triển hiểu được hệ thống qua những hợp đồng nhỏ, có ý nghĩa. Đó là nền tảng để tiếp tục học về thiết kế hướng đối tượng, kiến trúc phân lớp, kiểm thử phần mềm, hệ thống phân tán và khả năng bảo trì lâu dài.

