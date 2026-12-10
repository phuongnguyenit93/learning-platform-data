# Mục tiêu của Clean Architecture và những vấn đề về khả năng thay đổi mà nó giải quyết

## 1. Vì sao khả năng thay đổi là một bài toán kiến trúc?

Phần mềm được sửa đổi liên tục: doanh nghiệp thay đổi quy tắc tính phí, sản phẩm thêm kênh bán hàng, nhóm vận hành chuyển cơ sở dữ liệu, hoặc đội ngũ nâng cấp framework. Thách thức không chỉ là **viết được chức năng mới**, mà còn là **thay đổi một yêu cầu mà không phải sửa hàng loạt thành phần không liên quan**.

Xét một hệ thống bán hàng có yêu cầu:

> Đơn từ 500.000 VNĐ được miễn phí giao hàng. Đơn dưới ngưỡng này có phí 25.000 VNĐ trong nội thành và 40.000 VNĐ ở ngoại thành.

Ở phiên bản đầu, lập trình viên đặt trực tiếp công thức tính phí vào HTTP controller; controller đọc dữ liệu bằng ORM rồi trả JSON. Cách này có thể nhanh khi hệ thống nhỏ. Tuy nhiên, khi thêm ứng dụng di động, chức năng tính phí phải được gọi từ một luồng khác. Khi đổi ORM, code chứa công thức nghiệp vụ cũng dễ bị kéo vào quá trình sửa. Khi chạy kiểm thử, muốn xác nhận một quy tắc tính phí đơn giản lại phải khởi động web server hoặc chuẩn bị database.

Một chuỗi phụ thuộc như sau khiến các thay đổi dễ lan rộng:

```text
HTTP controller
    ├── hiểu request/response của framework
    ├── truy vấn trực tiếp bằng ORM
    └── tự tính quy tắc phí giao hàng
```

Vấn đề cốt lõi là **quyết định nghiệp vụ bị trộn với cơ chế kỹ thuật**. Framework, database và giao thức HTTP có vòng đời thay đổi khác với quy tắc tính phí. Khi chúng cùng nằm trong một thành phần, thay đổi ở một phía dễ làm hỏng phía còn lại.

### Sau bài này, người học có thể

- Giải thích mục tiêu của Clean Architecture theo góc nhìn **chi phí và phạm vi ảnh hưởng của thay đổi**.
- Phân biệt chính sách nghiệp vụ với cơ chế triển khai như HTTP, ORM và hệ quản trị cơ sở dữ liệu.
- Đọc Dependency Rule và hiểu vì sao mã nguồn ở lớp ngoài phụ thuộc vào lớp trong.
- Nhận diện lợi ích, giới hạn, chi phí áp dụng và dấu hiệu cần tách ranh giới trong một hệ thống thực tế.

## 2. Clean Architecture hướng tới điều gì?

**Clean Architecture** là cách tổ chức phụ thuộc trong phần mềm nhằm giữ các chính sách cốt lõi của hệ thống độc lập với những lựa chọn triển khai dễ thay đổi. Mục tiêu thực tế của nó là **giảm chi phí sửa đổi và kiểm thử khi nhu cầu kinh doanh hoặc hạ tầng tiến hóa**.

Trong module kiến trúc này, Clean Architecture được áp dụng để tách **chính sách nghiệp vụ** khỏi **giao diện, cơ sở dữ liệu và framework** theo **Dependency Rule**, thông qua entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc. Bài tổng quan hiện tại tập trung vào *tại sao* việc tách đó quan trọng; các kỹ thuật chi tiết được minh họa vừa đủ để thấy cơ chế giải quyết vấn đề.

Các mục tiêu chính:

1. **Bảo vệ quy tắc nghiệp vụ.** Điều kiện miễn phí vận chuyển không phải biết Express, Spring, React, PostgreSQL hay tên bảng dữ liệu.
2. **Khoanh vùng ảnh hưởng của thay đổi.** Đổi giao diện hoặc công nghệ lưu trữ chủ yếu tác động lên adapter tương ứng; sửa cách tính phí chủ yếu tác động lên domain/use case và các kiểm thử liên quan.
3. **Đảo chiều phụ thuộc ở những điểm cần thiết.** Use case định nghĩa những gì nó cần từ bên ngoài dưới dạng hợp đồng (interface/port); adapter bên ngoài hiện thực hợp đồng đó.
4. **Giữ kiểm thử nghiệp vụ nhanh và rõ ràng.** Có thể kiểm tra một quy tắc hoặc use case bằng dữ liệu trong bộ nhớ, không cần trình duyệt, HTTP server hay database thật.
5. **Hoãn những quyết định kỹ thuật có thể hoãn.** Nhóm vẫn có thể chọn framework, công nghệ lưu trữ hoặc cách trình bày khi yêu cầu rõ hơn, với điều kiện các ranh giới đã được thiết kế phù hợp.

Clean Architecture **không hứa mọi thay đổi đều rẻ**. Khi chính sách nghiệp vụ đổi thật sự, domain và use case vẫn cần sửa. Nếu thay cơ sở dữ liệu làm đổi đặc tính nhất quán hoặc khả năng truy vấn, thiết kế ứng dụng cũng có thể cần điều chỉnh. Kiến trúc giúp *quản lý* hệ quả của thay đổi, chứ không loại bỏ mọi phụ thuộc trong hệ thống.

## 3. Những vấn đề về khả năng thay đổi được giải quyết

| Vấn đề trong thiết kế ghép chặt | Biểu hiện thường gặp | Clean Architecture hỗ trợ như thế nào |
| --- | --- | --- |
| Quy tắc nằm trong UI/controller | Thêm REST API hoặc tác vụ chạy nền thì phải chép công thức sang nơi khác | Đặt chính sách trong domain/use case; nhiều đầu vào dùng chung một luồng nghiệp vụ |
| Nghiệp vụ phụ thuộc trực tiếp ORM/SQL | Đổi schema hoặc cách lưu trữ kéo theo sửa lớp tính toán | Đặt hợp đồng đọc/ghi dữ liệu ở phía trong, hiện thực bằng adapter ở phía ngoài |
| Quy tắc bị đóng đinh vào nhà cung cấp bên ngoài | Đổi cổng thanh toán buộc sửa mã xử lý đặt hàng | Use case gọi payment port; từng nhà cung cấp có adapter riêng |
| Kiểm thử phải dựng toàn bộ hệ thống | Một phép tính nhỏ cần HTTP server, container và database | Kiểm thử entity/use case riêng, thay port bằng fake/stub |
| Thành phần có nhiều lý do để thay đổi | Một lớp sửa khi đổi giao diện, dữ liệu *hoặc* chính sách | Tách trách nhiệm và xác lập ranh giới phụ thuộc rõ ràng |
| Quyết định công nghệ lan vào toàn bộ codebase | API của framework xuất hiện trong mọi lớp | Giới hạn API của framework ở adapter và composition root |

### 3.1. Một thay đổi, nhiều nơi phải sửa

Giả sử cần thay ngưỡng miễn phí vận chuyển từ 500.000 lên 650.000 VNĐ. Nếu quy tắc bị sao chép trong web controller, tiến trình chạy nền và mobile backend, mỗi nơi đều phải sửa. Hệ thống dễ xuất hiện hai kết quả tính phí khác nhau.

Khi **một chính sách có một nguồn thực thi rõ ràng**, các adapter khác nhau đều đi qua cùng domain/use case. Thay đổi chính sách có nơi để thực hiện và nơi để kiểm thử. Điều đó không tự động giải quyết việc đồng bộ nhiều service độc lập; các service riêng vẫn cần quản lý phiên bản hợp đồng và triển khai.

### 3.2. Thay công nghệ làm rung chuyển nghiệp vụ

Giả sử use case nhận trực tiếp kiểu `Prisma.Order` hoặc `JpaRepository`. Điều đó khiến các công cụ lưu trữ trở thành một phần của hợp đồng nghiệp vụ. Khi nâng ORM hoặc đổi schema, thay đổi có thể lan đến use case dù quy tắc kinh doanh không đổi.

Với một port như `OrderReader.findById(id)` trả về dữ liệu nghiệp vụ, use case chỉ quan tâm **khả năng tìm đơn hàng**. PostgreSQL, API bên ngoài hay dữ liệu giả trong kiểm thử có thể đảm nhiệm khả năng đó bằng các adapter khác nhau. Dĩ nhiên, hợp đồng phải phản ánh nhu cầu thật; trừu tượng hóa quá tổng quát sẽ che mất khả năng quan trọng của hệ lưu trữ.

### 3.3. Kiểm thử chậm và khó chẩn đoán

Khi quy tắc nằm trong controller có phụ thuộc HTTP và database, một bài kiểm thử thất bại có thể do cấu hình máy chủ, kết nối dữ liệu hoặc bản thân công thức. Tách quy tắc thành hàm thuần giúp kiểm tra nhanh các trường hợp biên; kiểm thử use case với fake giúp xác nhận luồng nghiệp vụ; kiểm thử tích hợp dành cho adapter xác nhận SQL, HTTP và cấu hình hoạt động thật.

Kết quả mong muốn là **lỗi được định vị đúng lớp**, và nhóm không phải dùng kiểm thử tích hợp đắt đỏ cho mọi nhánh quyết định nghiệp vụ.

## 4. Dependency Rule: nguyên tắc giữ các ranh giới

Một cách trình bày phổ biến của Clean Architecture gồm bốn vòng khái niệm, từ trong ra ngoài:

1. **Entities / Domain:** các thực thể và quy tắc nghiệp vụ cốt lõi, chẳng hạn điều kiện tính phí giao hàng.
2. **Use Cases / Application:** điều phối một mục đích người dùng, ví dụ lấy báo giá giao hàng cho đơn hàng.
3. **Interface Adapters:** chuyển dữ liệu và lời gọi giữa application với controller, presenter, persistence adapter hoặc dịch vụ ngoài.
4. **Frameworks & Drivers:** công nghệ cụ thể như web framework, hệ quản trị cơ sở dữ liệu, UI, thiết bị hoặc SDK.

**Dependency Rule:** *phụ thuộc mã nguồn hướng vào trong*. Mã ở vòng trong không được biết tên hay kiểu dữ liệu đặc thù của vòng ngoài. Lớp ngoài có thể import lớp trong để sử dụng chính sách của nó.

```mermaid
flowchart TB
    subgraph Outside["Frameworks & Drivers / Interface Adapters"]
      Controller["HTTP Controller"]
      SqlAdapter["SQL OrderReader Adapter"]
    end
    subgraph Application["Use Cases / Application"]
      UseCase["GetShippingQuote"]
      Port["OrderReader (port)"]
    end
    subgraph Domain["Entities / Domain"]
      Policy["shippingFee(Order)"]
    end
    Controller -->|"gọi"| UseCase
    UseCase -->|"sử dụng"| Port
    UseCase -->|"sử dụng"| Policy
    SqlAdapter -.->|"implements / import"| Port
```

Mũi tên ở sơ đồ diễn tả **phụ thuộc ở cấp mã nguồn và quan hệ thực hiện hợp đồng**, không phải trình tự gọi đầy đủ lúc chạy. Khi use case thực thi, lời gọi qua `OrderReader` vẫn được chuyển đến object `SqlOrderReader` ở lớp ngoài. Điều này có thể xảy ra vì use case chỉ nhìn thấy **interface do phía trong sở hữu**; thành phần khởi tạo ứng dụng cung cấp hiện thực cụ thể.

**Phụ thuộc mã nguồn** và **hướng điều khiển lúc chạy** vì vậy không luôn cùng chiều. Đây là điểm quan trọng của Dependency Inversion:

```text
Phụ thuộc mã nguồn:
  HTTP Controller ──> Use Case ──> OrderReader interface
  SQL Adapter ───────────────────> OrderReader interface

Luồng gọi lúc chạy:
  HTTP Controller ──> Use Case ──> (qua interface) SQL Adapter ──> Database
```

### Ranh giới không đồng nghĩa với nhiều service

Một ứng dụng monolith có thể tuân thủ Clean Architecture khi các package/module được tách hợp lý và import tuân thủ hướng phụ thuộc. Không cần tách microservice, không cần một project cho mỗi lớp, cũng không nhất thiết áp dụng số vòng cố định. Tên gọi và số lượng lớp có thể khác nhau giữa dự án; điều cần giữ là **chính sách quan trọng được cách ly khỏi chi tiết kỹ thuật có vòng đời thay đổi riêng**.

## 5. Ví dụ: chuyển quy tắc phí giao hàng ra khỏi HTTP và database

Giả định công ty có một REST API trả phí giao hàng theo mã đơn. Database lưu tổng tiền và khu vực giao hàng. Nếu đặt phép tính vào controller, yêu cầu thêm kênh bán hàng mới hoặc thay database sẽ khiến việc tái sử dụng khó khăn. Ta phân chia thành các trách nhiệm nhỏ:

| Thành phần | Trách nhiệm | Có thể biết gì? |
| --- | --- | --- |
| `Order` và `shippingFee` (domain) | Diễn tả dữ liệu và chính sách tính phí | Giá trị đơn và quy tắc nghiệp vụ |
| `GetShippingQuote` (use case) | Lấy đơn và tính báo giá | Domain, hợp đồng `OrderReader` |
| `OrderReader` (port) | Nêu nhu cầu đọc đơn của use case | Kiểu `Order`, không nêu SQL/ORM |
| `PostgresOrderReader` (adapter) | Chuyển dữ liệu lưu trữ sang `Order` | SQL driver/ORM và port |
| HTTP controller (adapter) | Đọc input, gọi use case, trả response | Framework và use case |
| Composition root | Tạo adapter, nối chúng vào use case | Các hiện thực cụ thể và cấu hình |

### 5.1. Domain không phụ thuộc framework

```typescript
// domain/shipping.ts
export type Order = Readonly<{
  id: string;
  subtotalVnd: number;
  destination: "noi-thanh" | "ngoai-thanh";
}>;

export function shippingFee(order: Order): number {
  if (!Number.isSafeInteger(order.subtotalVnd) || order.subtotalVnd < 0) {
    throw new Error("Tổng tiền đơn hàng không hợp lệ");
  }

  if (order.subtotalVnd >= 500_000) return 0;
  return order.destination === "noi-thanh" ? 25_000 : 40_000;
}
```

Hàm này nhận dữ liệu nghiệp vụ và trả kết quả; nó không import HTTP, framework hay cơ sở dữ liệu. Việc dùng số nguyên VNĐ tránh lỗi biểu diễn số thực cho ví dụ này. Với tiền tệ có phần thập phân, cần mô hình tiền phù hợp (chẳng hạn đơn vị nhỏ nhất hoặc decimal), và phải xác thực dữ liệu đi vào từ các ranh giới bên ngoài.

### 5.2. Use case chỉ phụ thuộc hợp đồng nó cần

```typescript
// application/get-shipping-quote.ts
import { shippingFee, type Order } from "../domain/shipping";

export interface OrderReader {
  findById(id: string): Promise<Order | null>;
}

export class GetShippingQuote {
  constructor(private readonly orders: OrderReader) {}

  async execute(orderId: string): Promise<{ feeVnd: number }> {
    const order = await this.orders.findById(orderId);
    if (order === null) throw new Error("Không tìm thấy đơn hàng");
    return { feeVnd: shippingFee(order) };
  }
}
```

`GetShippingQuote` không biết đơn được đọc từ PostgreSQL, một dịch vụ khác hay dữ liệu giả. Hợp đồng `OrderReader` được định nghĩa ở phía application bởi nhu cầu của use case. Nếu triển khai thực tế có thêm quy tắc ủy quyền, giới hạn truy cập dữ liệu hoặc xử lý lỗi theo loại, use case và adapter cần diễn đạt rõ các trách nhiệm này; ví dụ đang cố ý đơn giản để tập trung vào chiều phụ thuộc.

### 5.3. Adapter và composition root nối phần bên ngoài

Adapter PostgreSQL hiện thực `OrderReader`, dùng driver hoặc ORM để lấy bản ghi rồi chuyển thành `Order`. Controller chỉ chuyển mã đơn từ request sang `GetShippingQuote.execute` và chuyển kết quả hoặc lỗi sang HTTP response. Tại **composition root** (thường ở bước khởi động ứng dụng), ta ghép các thành phần:

```typescript
// Ví dụ wiring, lược bỏ import và cấu hình framework
const orderReader = new PostgresOrderReader(databaseClient);
const quoteShipping = new GetShippingQuote(orderReader);
const controller = new ShippingController(quoteShipping);
router.get("/orders/:id/shipping", controller.handle);
```

Đoạn này minh họa cách nối phụ thuộc, không phải ví dụ chạy độc lập: các lớp adapter, router và client là thành phần ứng dụng cần triển khai. Việc nối tại composition root cho phép thay `PostgresOrderReader` bằng adapter khác mà **không sửa `GetShippingQuote`** nếu hợp đồng vẫn phù hợp.

### 5.4. Kiểm thử quy tắc và use case không cần database

```typescript
// Ví dụ kiểm thử với API assert của môi trường test
import { strict as assert } from "node:assert";
import { shippingFee } from "./domain/shipping";
import { GetShippingQuote } from "./application/get-shipping-quote";

assert.equal(
  shippingFee({
    id: "A1", subtotalVnd: 500_000, destination: "ngoai-thanh"
  }),
  0
);

const useCase = new GetShippingQuote({
  findById: async () => ({
    id: "A2", subtotalVnd: 200_000, destination: "noi-thanh"
  })
});
assert.deepEqual(await useCase.execute("A2"), { feeVnd: 25_000 });
```

Để có kiểm thử đầy đủ, nhóm cần thêm các trường hợp như 499.999 VNĐ, đơn ngoại thành, đơn không tồn tại và tổng tiền không hợp lệ. Bên cạnh kiểm thử thuần, **adapter thật vẫn cần integration test** để xác minh ánh xạ cột, truy vấn, giao dịch và kết nối database. Tách ranh giới không khiến việc kiểm thử tích hợp trở nên không cần thiết.

### 5.5. Khi yêu cầu thay đổi, sửa gì?

| Yêu cầu mới | Khu vực thường cần sửa | Khu vực thường giữ nguyên |
| --- | --- | --- |
| Tăng ngưỡng miễn phí lên 650.000 VNĐ | Domain policy và các kiểm thử chính sách | HTTP controller, adapter lưu trữ |
| Thêm giao diện CLI dùng chung báo giá | Thêm CLI adapter và wiring | Domain, use case, database adapter |
| Thay PostgreSQL bằng nguồn dữ liệu khác có cùng năng lực | Thêm/thay `OrderReader` adapter và kiểm thử tích hợp | Domain và use case |
| Đổi REST sang GraphQL | Adapter đầu vào và wiring | Chính sách và use case |
| Bổ sung khuyến mãi phụ thuộc hồ sơ khách hàng | Domain/use case, có thể mở rộng port đọc dữ liệu | Các adapter không liên quan, tùy hợp đồng |

Từ “thường” ở bảng trên có chủ ý: nếu thay đổi tác động đến hợp đồng, tính nhất quán dữ liệu hoặc quy tắc toàn hệ thống, nhiều lớp cùng thay đổi là hợp lý. Mục tiêu không phải ép mọi thay đổi chỉ sửa một file; mục tiêu là **phạm vi sửa đổi tương ứng đúng với bản chất yêu cầu**.

## 6. Đo được khả năng thay đổi bằng những dấu hiệu nào?

Không thể chứng minh Clean Architecture chỉ bằng sơ đồ vòng tròn. Cần nhìn vào thực tế thay đổi mã nguồn:

- **Phạm vi ảnh hưởng:** đổi ORM có buộc sửa domain/use case không? Thay một điều kiện miễn phí vận chuyển có buộc sửa HTTP controller không?
- **Hướng import:** package domain/application có import `express`, `spring-web`, `prisma`, `typeorm` hoặc các kiểu request/response thuộc framework không?
- **Khả năng kiểm thử:** phép tính và use case có chạy với fake/in-memory port mà không cần database thật không?
- **Tính thay thế:** một adapter mới có tuân thủ hợp đồng sẵn có mà không bắt use case biết tên nhà cung cấp không?
- **Khả năng hiểu và sửa:** khi đọc yêu cầu nghiệp vụ, lập trình viên có tìm thấy chính sách ở một vị trí rõ ràng không?

Những câu hỏi này có thể được đưa vào review code và kiểm tra kiến trúc tự động. Ví dụ, cấu hình lint/module-boundary có thể cấm import từ `infrastructure` hoặc `web` vào `domain` và `application`. Kiểm tra phụ thuộc kết hợp với bài test tình huống thay đổi giúp đánh giá kiến trúc có thực sự hỗ trợ tính thay đổi hay chỉ được phân thư mục cho đẹp.

## 7. Những ngộ nhận và đánh đổi khi áp dụng

**Ngộ nhận 1: “Clean Architecture buộc phải có bốn tầng và nhiều interface cho mọi class.”** Bốn vòng là mô hình tư duy về mức độ chính sách và chi tiết. Không cần tạo interface cho hàm thuần hoặc thành phần ổn định chỉ có một cách dùng. Port hữu ích khi nó diễn đạt nhu cầu của use case ở một ranh giới cần cách ly.

**Ngộ nhận 2: “Application không được gọi ra database hoặc hệ thống bên ngoài.”** Nó hoàn toàn có thể làm điều đó lúc chạy, thông qua port. Quy tắc cần bảo vệ là **không import phụ thuộc kỹ thuật vào mã chính sách**.

**Ngộ nhận 3: “Thay database hoặc framework luôn không chạm tới nghiệp vụ.”** Một công nghệ mới có thể không đáp ứng truy vấn, giao dịch, bảo đảm nhất quán hoặc độ trễ mà use case cần. Khi đó có thể phải thiết kế lại hợp đồng hoặc cả luồng nghiệp vụ. Kiến trúc chỉ tạo ranh giới để vấn đề được nhìn thấy và xử lý có chủ đích.

**Ngộ nhận 4: “Càng nhiều lớp càng dễ bảo trì.”** Quá nhiều wrapper, mapping và interface một-một làm tăng số file phải đọc, che khuất luồng thực thi và khiến thay đổi đơn giản trở nên chậm. Phân lớp có giá trị khi mỗi ranh giới ngăn một loại thay đổi lan rộng hoặc làm cho chính sách rõ ràng hơn.

### Khi nào lợi ích thường lớn hơn chi phí?

Clean Architecture đặc biệt hữu ích nếu nghiệp vụ có nhiều quy tắc quan trọng, có nhiều đầu vào/đầu ra, tồn tại lâu dài, cần kiểm thử chặt chẽ, hoặc có khả năng thay nhà cung cấp và công nghệ. Với một script ngắn hay CRUD đơn giản, thiết kế phân tách nhẹ nhàng thường đủ; có thể bắt đầu bằng hàm domain thuần, một use case rõ trách nhiệm và chỉ thêm port tại những ranh giới có nhu cầu thật.

Ngoài ra, Clean Architecture không thay thế thiết kế phân tán, an toàn thông tin, tính nhất quán giao dịch, xử lý lỗi, quan sát hệ thống hay hiệu năng. Các nhu cầu này vẫn phải được thiết kế và kiểm thử riêng.

## 8. Cách tiến dần từ thiết kế ghép chặt sang Clean Architecture

Với một dự án đang hoạt động, không cần viết lại toàn bộ:

1. **Chọn một thay đổi đau nhất.** Ví dụ mỗi lần đổi phí giao hàng phải sửa ở ba controller.
2. **Ghi lại hành vi hiện tại.** Thêm kiểm thử bao phủ ngưỡng miễn phí, vùng giao và dữ liệu lỗi để tránh sai lệch khi tách.
3. **Trích xuất chính sách thành mã thuần.** Đưa công thức tính phí vào domain, dùng kiểu dữ liệu thuộc nghiệp vụ.
4. **Đặt một use case điều phối.** Use case gọi chính sách và xác định dữ liệu cần đọc hoặc ghi.
5. **Thiết kế port theo nhu cầu của use case.** Chẳng hạn `OrderReader.findById`; tránh xuất thẳng API của ORM ra phía trong.
6. **Viết adapter và nối ở composition root.** Tách xử lý HTTP, SQL, SDK khỏi lớp chính sách.
7. **Kiểm tra lại phạm vi sửa đổi.** Thử kịch bản đổi công thức hoặc thay adapter, chạy unit test và integration test cần thiết, đồng thời chặn import đi ngược ranh giới.

Chỉ tách thêm ranh giới khi quan sát thấy lợi ích về kiểm thử, hiểu code hoặc khả năng thay thế. Một bước refactor thành công phải **giữ đúng hành vi bên ngoài** trong khi làm cấu trúc bên trong dễ thay đổi hơn.

## 9. Tự kiểm tra hiểu bài

**Tình huống A:** Controller hiện vừa xác thực HTTP, vừa tính chiết khấu, vừa gọi SQL trực tiếp. Công ty muốn thêm job hàng đêm áp dụng cùng chính sách chiết khấu. Hãy xác định phần nào nên đặt trong domain/use case, phần nào ở adapter và lợi ích đối với job mới.

*Gợi ý:* chính sách chiết khấu cần một nguồn thực thi; controller và job là hai input adapter cùng gọi use case. Đọc/ghi dữ liệu qua port nếu cần cách ly kỹ thuật.

**Tình huống B:** Nhóm đã tạo `OrderRepository`, nhưng interface trả về trực tiếp đối tượng `Prisma.OrderGetPayload`. Phụ thuộc nào chưa được cách ly?

*Gợi ý:* kiểu của ORM vẫn lọt qua ranh giới vào application. Hãy chuyển dữ liệu thành kiểu thuộc nghiệp vụ hoặc một kiểu hợp đồng do phía trong định nghĩa, rồi mapping trong adapter.

**Câu hỏi tự đánh giá:** Nếu tuần sau đổi HTTP API thành một giao diện khác nhưng quy tắc giao hàng không đổi, những file nào lý tưởng nên giữ nguyên? Nếu câu trả lời là “toàn bộ mã domain và phần chính của use case”, bạn đã nắm được mục tiêu về khả năng thay đổi của Clean Architecture.

## 10. Ghi nhớ

Clean Architecture tổ chức phụ thuộc để **những thành phần dễ thay đổi như giao diện, database và framework không chi phối chính sách nghiệp vụ**. Entity và use case nằm ở trung tâm; port diễn tả điều chúng cần; adapter thực hiện cách giao tiếp với thế giới bên ngoài; composition root lắp ghép toàn bộ. Tuân thủ Dependency Rule, kiểm thử theo ranh giới và quan sát phạm vi ảnh hưởng của thay đổi là cách biến mục tiêu kiến trúc thành lợi ích thực tế.
