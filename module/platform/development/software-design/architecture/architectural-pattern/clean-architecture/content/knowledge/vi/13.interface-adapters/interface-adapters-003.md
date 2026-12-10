# Phân chia controller, presenter, persistence adapter và integration adapter

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích trách nhiệm và **lý do thay đổi** của bốn nhóm interface adapter: **controller**, **presenter**, **persistence adapter** và **integration adapter**.
2. Phân biệt **luồng gọi khi hệ thống chạy** với **hướng phụ thuộc mã nguồn** theo Dependency Rule của Clean Architecture.
3. Thiết kế các hợp đồng input boundary, output boundary, repository port và external-service port do application sở hữu, không làm lộ kiểu HTTP, ORM hay SDK của đối tác.
4. Thực hiện ánh xạ dữ liệu và lỗi tại từng biên, bảo vệ tính hợp lệ của domain model và dữ liệu nhạy cảm.
5. Lắp ghép adapter tại composition root, kiểm thử từng trách nhiệm riêng và nhận diện lỗi thiết kế khi controller, presenter hoặc adapter chứa quá nhiều chính sách nghiệp vụ.

## 1. Interface Adapter làm nhiệm vụ gì?

Trong Clean Architecture, vòng **Interface Adapters** chuyển đổi dữ liệu giữa cách nhìn của **use case/entity** với cách nhìn của **giao diện, lưu trữ và dịch vụ bên ngoài**. Bản thân adapter không phải nơi quyết định toàn bộ chính sách nghiệp vụ.

Ví dụ, người mua muốn đổi địa chỉ giao hàng trước khi đơn được chuyển đi. Khi xử lý, ứng dụng có thể phải:

- Nhận một HTTP request chứa địa chỉ và xác định người mua đã đăng nhập.
- Kiểm tra chính sách: người mua có sở hữu đơn không, đơn còn được phép đổi địa chỉ không.
- Nhờ một dịch vụ bên ngoài xác minh vùng giao hàng và chuẩn hóa địa chỉ.
- Lưu địa chỉ mới vào cơ sở dữ liệu với cơ chế tránh ghi đè khi đơn bị thay đổi đồng thời.
- Trả cho client địa chỉ đã chấp nhận hoặc lý do từ chối phù hợp với hợp đồng API.

Năm công việc trên không nên bị dồn vào một controller dài hàng trăm dòng. Phân chia trách nhiệm giúp chính sách về **khi nào được đổi địa chỉ** không phải sửa chỉ vì chuyển REST sang CLI, PostgreSQL sang một loại lưu trữ khác hoặc thay nhà cung cấp kiểm tra địa chỉ.

### Bốn vai trò cần nhớ

| Thành phần | Nhận gì? | Chuyển thành gì? | Thay đổi khi nào? |
| --- | --- | --- | --- |
| **Controller** (inbound adapter) | HTTP/GraphQL/CLI request, dữ liệu xác thực | Input model/command của use case | Thay endpoint, transport, cách xác thực hoặc format request |
| **Presenter** (outbound presentation adapter) | Response model của use case | JSON/view model, HTTP status, thông báo CLI | Thay giao diện, định dạng phản hồi hoặc hợp đồng API |
| **Persistence adapter** (outbound data adapter) | Yêu cầu đọc/ghi qua repository port | SQL, ORM, hàng dữ liệu, kết quả commit | Thay DBMS, schema, ORM, transaction hay cơ chế lưu |
| **Integration adapter** (outbound service adapter) | Lời gọi qua external-service port | HTTP/SDK/message tới hệ thống thứ ba; phản hồi được chuẩn hóa | Thay đối tác, endpoint, authentication, retry, SDK, payload |

Một ứng dụng còn có thể có inbound adapter từ message queue, scheduler, batch job; outbound adapter gửi email, gọi payment gateway hoặc publish sự kiện. Bảng trên giúp phân tách **bốn trách nhiệm thường gặp**, không khẳng định mọi hệ thống bắt buộc có đúng bốn class.

## 2. Hai hướng khác nhau: phụ thuộc mã nguồn và luồng thực thi

Sơ đồ dưới mô tả các thành phần của ca sử dụng **ChangeDeliveryAddress**:

~~~mermaid
flowchart LR
    CLIENT["Web / Mobile client"] --> CTRL["HTTP Controller"]

    subgraph INNER["Application + Domain"]
        UC["ChangeDeliveryAddress Interactor"]
        DOM["DeliveryOrder + ShippingAddress"]
        RP["DeliveryOrderRepository port"]
        VP["AddressVerifier port"]
        OB["ChangeAddressOutputBoundary"]
    end

    CTRL --> UC
    UC --> DOM
    UC --> RP
    UC --> VP
    UC --> OB

    SQL["SqlDeliveryOrderAdapter"] -.->|implements| RP
    EXT["ProviderAddressVerifier"] -.->|implements| VP
    PRES["HttpChangeAddressPresenter"] -.->|implements| OB

    SQL --> DB[("Database")]
    EXT --> SERVICE["Address provider API"]
    PRES --> RESP["HTTP response"]
~~~

**Lưu ý về mũi tên:** các mũi tên liền biểu diễn lời gọi logic khi thực thi; các mũi tên nét đứt **implements** nhấn mạnh adapter hiện thực interface ở phía trong. Đây là sơ đồ khái niệm, không phải toàn bộ quan hệ import.

Theo **Dependency Rule**, mã nguồn ở vòng ngoài **được phép biết** kiểu của use case/domain. Mã nguồn use case/domain **không import** HTTP framework, JPA entity, SQL driver, provider SDK hoặc presenter cụ thể.

Ví dụ:

~~~text
Hướng chạy:
HTTP request -> Controller -> Interactor -> AddressVerifier port
                                        -> ProviderAddressVerifier -> Provider API
                              Interactor -> DeliveryOrderRepository port
                                        -> SqlDeliveryOrderAdapter -> Database
                              Interactor -> OutputBoundary -> Presenter -> HTTP response

Hướng phụ thuộc mã nguồn:
Controller             -> Application input contract
Presenter              -> Application output contract
Persistence adapter    -> Application repository contract + Domain types
Integration adapter    -> Application external-service contract + Domain types
Interactor             -> Domain + các interface do Application sở hữu
Composition root       -> biết các implementation cụ thể và nối chúng lại
~~~

Vì các interface nằm trong application, một interactor có thể gọi phương thức repository hoặc dịch vụ bên ngoài **lúc chạy** mà vẫn không phụ thuộc vào class SQL/HTTP/SDK **khi biên dịch**. Đây là **Dependency Inversion**, không phải mâu thuẫn giữa các sơ đồ.

## 3. Xác định ranh giới từ yêu cầu nghiệp vụ

Giả sử cửa hàng áp dụng chính sách **minh họa**:

1. Chỉ người mua sở hữu đơn mới được đổi địa chỉ qua kênh tự phục vụ.
2. Chỉ đơn có trạng thái **PREPARING** được đổi địa chỉ. Đơn **DISPATCHED** hoặc **CANCELLED** bị từ chối.
3. Địa chỉ mới phải có đường phố, thành phố, mã bưu chính và mã quốc gia; hệ thống trong ví dụ chỉ phục vụ **VN**.
4. Một dịch vụ bên ngoài xác định địa chỉ có phục vụ được không và có thể trả **địa chỉ chuẩn hóa**.
5. Chỉ địa chỉ đã được xác nhận có thể phục vụ mới được lưu.
6. Nếu đơn thay đổi trạng thái/phiên bản giữa lúc đọc và lúc ghi, yêu cầu phải thất bại có kiểm soát, không ghi đè trạng thái mới.
7. Một thay đổi được báo thành công **chỉ sau khi** lưu trữ xác nhận đã ghi.

Đây là các giả định nhằm học cách đặt ranh giới. Trong sản phẩm thật cần xác nhận thêm cách xử lý địa chỉ chưa chuẩn hóa, khả năng giao hàng, quốc gia hỗ trợ, nguồn danh tính và yêu cầu thời gian phản hồi.

### Phân loại từng quy tắc

| Quy tắc / công việc | Nơi chịu trách nhiệm chính | Vì sao? |
| --- | --- | --- |
| Body JSON hợp lệ; trường cần thiết là chuỗi | Controller/validation adapter | Phụ thuộc hợp đồng transport |
| Người gọi đã xác thực | Authentication middleware/controller | Phụ thuộc cơ chế danh tính ở biên |
| Người mua có sở hữu đơn hay không | Use case hoặc domain policy | Chính sách quyền đối với ca sử dụng |
| Đơn chỉ được đổi địa chỉ khi PREPARING | DeliveryOrder entity | Bất biến về vòng đời đơn |
| Địa chỉ phải có các thành phần hợp lệ | ShippingAddress value object | Bất biến của giá trị miền |
| Có giao được đến địa chỉ này không? | Use case gọi AddressVerifier port | Cần dữ liệu/năng lực từ bên ngoài |
| Gọi API nhà cung cấp với token, timeout | Integration adapter | Cơ chế tích hợp có thể thay |
| Ánh xạ hàng dữ liệu thành DeliveryOrder | Persistence adapter | Cơ chế lưu trữ và schema |
| Lưu với version đúng, tránh lost update | Repository contract + persistence adapter | Bảo đảm tính nhất quán của thao tác ghi |
| Chọn mã HTTP, field JSON và thông điệp | Presenter | Hợp đồng hiển thị/transport |

Một **quy tắc miền** có thể ảnh hưởng nhiều adapter, nhưng không nên bị nhân bản vào từng adapter như nguồn quyết định duy nhất.

## 4. Lõi miền: tạo entity và value object không dính framework

Các ví dụ tiếp theo dùng TypeScript với cú pháp module ECMAScript. Mỗi đoạn biểu diễn **một file logic**. Mục tiêu là thiết kế trách nhiệm; khi đưa vào dự án thực tế, cần bổ sung cấu hình TypeScript, validation, package và chính sách hạ tầng phù hợp.

### 4.1. ShippingAddress kiểm soát ý nghĩa của dữ liệu

~~~typescript
// domain/ShippingAddress.ts
export type ShippingAddress = Readonly<{
  street: string;
  city: string;
  postalCode: string;
  countryCode: "VN";
}>;

export class InvalidShippingAddress extends Error {
  constructor() {
    super("INVALID_SHIPPING_ADDRESS");
  }
}

export function makeShippingAddress(input: {
  street: string;
  city: string;
  postalCode: string;
  countryCode: string;
}): ShippingAddress {
  const street = input.street.trim();
  const city = input.city.trim();
  const postalCode = input.postalCode.trim();
  const countryCode = input.countryCode;

  if (!street || !city || !postalCode ||
      countryCode !== "VN") {
    throw new InvalidShippingAddress();
  }

  return Object.freeze({
    street, city, postalCode, countryCode: "VN" as const
  });
}
~~~

Hàm tạo Address:

- Kiểm tra dữ liệu có nghĩa đối với miền.
- Chuẩn hóa khoảng trắng ở đầu/cuối mà không biến đổi tùy tiện số nhà hoặc dấu tiếng Việt.
- Trả về object bất biến ở runtime (các field đều là string).
- Không biết trường HTTP được đặt tên shippingAddress, provider dùng line_1 hay database có cột address_street.

Định dạng mã bưu chính Việt Nam, quy tắc địa chỉ nhiều dòng và kiểm tra vùng thực tế cần được xác nhận riêng. Việc **địa chỉ hợp lệ về cấu trúc** không đồng nghĩa **đối tác vận chuyển có thể giao đến đó**.

### 4.2. DeliveryOrder bảo vệ chuyển trạng thái

~~~typescript
// domain/DeliveryOrder.ts
import type { ShippingAddress } from "./ShippingAddress";
import { makeShippingAddress } from "./ShippingAddress";

export type DeliveryOrderStatus =
  | "PREPARING"
  | "DISPATCHED"
  | "CANCELLED";

export class OrderCannotChangeAddress extends Error {
  constructor() {
    super("ORDER_NOT_EDITABLE");
  }
}

export class DeliveryOrder {
  private address: ShippingAddress;

  constructor(
    public readonly id: string,
    public readonly customerId: string,
    public readonly status: DeliveryOrderStatus,
    initialAddress: ShippingAddress,
    public readonly version: number
  ) {
    if (!id || !customerId ||
        !Number.isSafeInteger(version) || version < 0) {
      throw new Error("INVALID_ORDER_STATE");
    }

    // Ngay cả khi khôi phục dữ liệu, không giữ reference mutable.
    this.address = makeShippingAddress(initialAddress);
  }

  canChangeAddress(): boolean {
    return this.status === "PREPARING";
  }

  changeDeliveryAddress(next: ShippingAddress): void {
    if (!this.canChangeAddress()) {
      throw new OrderCannotChangeAddress();
    }
    this.address = makeShippingAddress(next);
  }

  deliveryAddress(): ShippingAddress {
    return this.address;
  }
}
~~~

Entity biết **đơn còn được đổi địa chỉ hay không** và bảo vệ dữ liệu được gán vào. Nó không quyết định API địa chỉ nào sẽ được gọi, không tự ghi SQL và không biết presenter trả response bằng JSON hay HTML.

Tùy nghiệp vụ, việc kiểm tra quyền sở hữu có thể nằm trong domain policy nếu quyền là một khái niệm miền. Trong ví dụ, use case kiểm tra customerId với danh tính đã xác thực từ input.

## 5. Application định nghĩa các hợp đồng mà adapter phải tuân thủ

Nếu domain chịu trách nhiệm chính sách nội tại, application/use case điều phối dữ liệu và nguồn lực ngoài. Các port nên có tên theo **năng lực cần thiết**, không phải theo thư viện sẽ dùng.

~~~typescript
// application/ChangeAddressContracts.ts
import type { DeliveryOrder } from "../domain/DeliveryOrder";
import type { ShippingAddress } from "../domain/ShippingAddress";

export type ChangeAddressInput = Readonly<{
  orderId: string;
  actorCustomerId: string;
  proposedAddress: ShippingAddress;
}>;

export type ChangeAddressRejection =
  | "ORDER_NOT_FOUND"
  | "NOT_AUTHORIZED"
  | "ORDER_NOT_EDITABLE"
  | "ADDRESS_UNSUPPORTED"
  | "VERIFIER_UNAVAILABLE"
  | "CONCURRENT_UPDATE";

export type ChangeAddressResponse =
  | Readonly<{
      kind: "CHANGED";
      orderId: string;
      address: ShippingAddress;
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: ChangeAddressRejection;
    }>;

// Input boundary: controller/CLI gọi vào use case.
export interface ChangeAddressInputBoundary {
  execute(input: ChangeAddressInput): Promise<void>;
}

// Output boundary: use case công bố kết quả cho presenter.
export interface ChangeAddressOutputBoundary {
  present(response: ChangeAddressResponse): void;
}

// Output port: use case cần khả năng đọc/lưu đơn.
export interface DeliveryOrderRepository {
  findById(orderId: string): Promise<DeliveryOrder | null>;
  saveAddressIfVersionMatches(
    orderId: string,
    expectedVersion: number,
    address: ShippingAddress
  ): Promise<"SAVED" | "CONFLICT">;
}

export type AddressVerification =
  | Readonly<{ kind: "VERIFIED"; address: ShippingAddress }>
  | Readonly<{ kind: "UNSERVICEABLE" }>
  | Readonly<{ kind: "TEMPORARILY_UNAVAILABLE" }>;

// Output port: use case cần xác minh khả năng giao hàng.
export interface AddressVerifier {
  verify(address: ShippingAddress): Promise<AddressVerification>;
}
~~~

Trong code này:

- **InputBoundary** dành cho kênh đầu vào gọi use case.
- **OutputBoundary** dành cho presenter nhận response model; không phải API gửi ra hãng vận chuyển.
- **DeliveryOrderRepository** mô tả điều kiện **lưu có kiểm soát phiên bản**, không để lộ SQL/JPA.
- **AddressVerifier** mô tả năng lực kiểm tra địa chỉ, không trả JSON hay mã lỗi riêng của provider.

Hai output port phía dưới không làm một việc: **repository/integration gateway** cung cấp dữ liệu hoặc thao tác cần cho use case; **presenter output boundary** trình bày kết quả đã được use case quyết định.

### Hợp đồng không chỉ là chữ ký

Hành vi của saveAddressIfVersionMatches phải được ghi rõ:

1. Chỉ cập nhật địa chỉ khi bản ghi còn **PREPARING** và version hiện hành bằng expectedVersion.
2. Khi cập nhật thành công, tăng version và xác nhận SAVED sau khi dữ liệu đã commit.
3. Khi không thỏa điều kiện, không đổi dữ liệu và trả CONFLICT.
4. Lỗi kết nối, dữ liệu hỏng, transaction thất bại không được giả thành một kết quả thành công.

TypeScript interface không mô tả được toàn bộ điều này. Integration test là bằng chứng để xem persistence adapter thực sự giữ cam kết.

## 6. Use case điều phối bốn adapter mà không biết implementation

~~~typescript
// application/ChangeDeliveryAddressInteractor.ts
import type {
  AddressVerifier,
  ChangeAddressInput,
  ChangeAddressInputBoundary,
  ChangeAddressOutputBoundary,
  ChangeAddressRejection,
  DeliveryOrderRepository
} from "./ChangeAddressContracts";

export class ChangeDeliveryAddressInteractor
    implements ChangeAddressInputBoundary {
  constructor(
    private readonly orders: DeliveryOrderRepository,
    private readonly verifier: AddressVerifier,
    private readonly output: ChangeAddressOutputBoundary
  ) {}

  async execute(input: ChangeAddressInput): Promise<void> {
    const reject = (reason: ChangeAddressRejection): void => {
      this.output.present({ kind: "REJECTED", reason });
    };

    const order = await this.orders.findById(input.orderId);
    if (!order) return reject("ORDER_NOT_FOUND");

    if (order.customerId !== input.actorCustomerId) {
      return reject("NOT_AUTHORIZED");
    }
    if (!order.canChangeAddress()) {
      return reject("ORDER_NOT_EDITABLE");
    }

    const verification = await this.verifier.verify(
      input.proposedAddress
    );

    if (verification.kind === "UNSERVICEABLE") {
      return reject("ADDRESS_UNSUPPORTED");
    }
    if (verification.kind === "TEMPORARILY_UNAVAILABLE") {
      return reject("VERIFIER_UNAVAILABLE");
    }

    // Chính sách miền kiểm tra lại trạng thái và dữ liệu.
    order.changeDeliveryAddress(verification.address);

    const saveResult = await this.orders.saveAddressIfVersionMatches(
      order.id, order.version, order.deliveryAddress()
    );
    if (saveResult === "CONFLICT") {
      return reject("CONCURRENT_UPDATE");
    }

    // Chỉ công bố thành công SAU khi lưu trữ xác nhận.
    this.output.present({
      kind: "CHANGED",
      orderId: order.id,
      address: order.deliveryAddress()
    });
  }
}
~~~

Thứ tự xử lý có chủ ý:

1. Tải đơn từ repository port.
2. Kiểm tra quyền và điều kiện trạng thái **trước khi gọi dịch vụ ngoài**, tránh phát sinh request tích hợp không cần thiết.
3. Gọi AddressVerifier port để nhận địa chỉ đã xác minh và có thể đã được chuẩn hóa.
4. Yêu cầu entity thay đổi theo hành vi nghiệp vụ.
5. Gọi repository port ghi có điều kiện; nếu xung đột, trả kết quả từ chối.
6. Gửi response model cho presenter khi thực sự đã có kết quả cuối.

Interactor này **không import Express/Fastify, PostgreSQL driver, ORM, provider client hoặc HTTP presenter**. Đây là điểm giữ cho chính sách nghiệp vụ độc lập giao diện và hạ tầng.

Một lỗi ngoại lệ từ database hoặc provider chưa được phân loại là lỗi hệ thống; nó cần được xử lý ở outer boundary, không được nuốt và đổi thành ADDRESS_UNSUPPORTED một cách tùy tiện.

## 7. Controller: chuyển transport thành ý định của ứng dụng

Controller thuộc phía **đầu vào**. Nó có nhiệm vụ nhận request theo giao thức, kiểm tra dữ liệu cú pháp, xác định principal đã được xác thực, xây input model và gọi input boundary.

Giả sử API cung cấp:

~~~http
PATCH /v1/orders/O-72/delivery-address
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "shippingAddress": {
    "street": "12 Đường Số 5",
    "city": "TP. Hồ Chí Minh",
    "postalCode": "700000",
    "countryCode": "VN"
  }
}
~~~

Controller không nên lấy customerId từ body do người dùng tự gửi. Một authentication adapter/middleware đã kiểm tra token mới được cung cấp principal tin cậy.

### HTTP DTO và controller minh họa

~~~typescript
// adapters/http/ChangeAddressController.ts
import {
  InvalidShippingAddress,
  makeShippingAddress
} from "../../domain/ShippingAddress";
import type {
  ChangeAddressInputBoundary
} from "../../application/ChangeAddressContracts";
import type { HttpChangeAddressPresenter }
  from "./HttpChangeAddressPresenter";

type HttpRequest = Readonly<{
  params: { orderId: unknown };
  body: unknown;
  principal?: { customerId: string };
}>;

type HttpResponse = Readonly<{
  status: number;
  body: unknown;
}>;

function isObject(value: unknown):
    value is Record<string, unknown> {
  return typeof value === "object"
    && value !== null && !Array.isArray(value);
}

export class ChangeAddressController {
  constructor(
    private readonly useCase: ChangeAddressInputBoundary,
    private readonly presenter: HttpChangeAddressPresenter
  ) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    if (!request.principal) {
      return {
        status: 401,
        body: { code: "UNAUTHENTICATED" }
      };
    }
    if (typeof request.params.orderId !== "string" ||
        !request.params.orderId.trim()) {
      return {
        status: 400,
        body: { code: "INVALID_ORDER_ID" }
      };
    }

    const body = request.body;
    if (!isObject(body) || !isObject(body.shippingAddress)) {
      return {
        status: 400,
        body: { code: "INVALID_ADDRESS_PAYLOAD" }
      };
    }
    const raw = body.shippingAddress;
    if (
      typeof raw.street !== "string" ||
      typeof raw.city !== "string" ||
      typeof raw.postalCode !== "string" ||
      typeof raw.countryCode !== "string"
    ) {
      return {
        status: 400,
        body: { code: "INVALID_ADDRESS_PAYLOAD" }
      };
    }

    try {
      const proposedAddress = makeShippingAddress({
        street: raw.street,
        city: raw.city,
        postalCode: raw.postalCode,
        countryCode: raw.countryCode
      });

      await this.useCase.execute({
        orderId: request.params.orderId,
        actorCustomerId: request.principal.customerId,
        proposedAddress
      });
      return this.presenter.response();
    } catch (error) {
      if (error instanceof InvalidShippingAddress) {
        return {
          status: 400,
          body: { code: "INVALID_ADDRESS_PAYLOAD" }
        };
      }
      throw error; // outer middleware xử lý sự cố không dự kiến
    }
  }
}
~~~

Trong dự án thực, framework route adapter còn xử lý parsing JSON an toàn, giới hạn kích thước body, rate limit, CSRF/CORS theo bối cảnh, xác thực token và log correlation ID. Các chi tiết này được giữ ở vòng ngoài.

**Tại sao controller được phép gọi makeShippingAddress?** Controller có thể phụ thuộc **vào domain** để chuyển dữ liệu hợp lệ thành VO. Hướng phụ thuộc từ ngoài vào trong vẫn đúng. Việc tạo VO từ input không trao cho controller quyền quyết định “đơn nào được sửa”, vì chính sách thay trạng thái nằm ở entity/use case.

### Controller không phải nơi làm các việc sau

~~~typescript
// Anti-pattern: controller chứa toàn bộ nghiệp vụ và SQL/SDK.
async function badController(req: any, db: any, provider: any) {
  const row = await db.query("SELECT ...");
  if (row.status === "PREPARING") {
    const verified = await provider.validate(req.body.address);
    await db.query("UPDATE orders SET address = ...");
    return { status: 200, body: verified };
  }
  return { status: 409 };
}
~~~

Nếu dùng cùng nghiệp vụ từ CLI, batch job hoặc message consumer, nhóm phải sao chép logic từ badController. Thêm điều kiện “không đổi địa chỉ sau khi bàn giao vận chuyển” có thể khiến các kênh không nhất quán. Controller nên tập trung vào **chuyển transport → input boundary**.

## 8. Presenter: chuyển response model thành hợp đồng phản hồi

Presenter thuộc phía **đầu ra trình bày**. Nó nhận một response model do interactor quyết định và chuyển thành hình dạng mà kênh sử dụng cần. Một HTTP presenter có thể lựa chọn mã trạng thái, tên trường JSON, ẩn dữ liệu nhạy cảm và thông điệp công khai.

~~~typescript
// adapters/http/HttpChangeAddressPresenter.ts
import type {
  ChangeAddressOutputBoundary,
  ChangeAddressRejection,
  ChangeAddressResponse
} from "../../application/ChangeAddressContracts";

type HttpView = Readonly<{
  status: number;
  body: unknown;
}>;

const codeToHttp: Record<ChangeAddressRejection, number> = {
  ORDER_NOT_FOUND: 404,
  NOT_AUTHORIZED: 404,
  ORDER_NOT_EDITABLE: 409,
  ADDRESS_UNSUPPORTED: 422,
  VERIFIER_UNAVAILABLE: 503,
  CONCURRENT_UPDATE: 409
};

export class HttpChangeAddressPresenter
    implements ChangeAddressOutputBoundary {
  private view: HttpView | null = null;

  present(result: ChangeAddressResponse): void {
    if (result.kind === "REJECTED") {
      const publicCode = result.reason === "NOT_AUTHORIZED"
        ? "ORDER_NOT_FOUND"
        : result.reason;

      this.view = {
        status: codeToHttp[result.reason],
        body: { code: publicCode }
      };
      return;
    }

    this.view = {
      status: 200,
      body: {
        orderId: result.orderId,
        deliveryAddress: {
          street: result.address.street,
          city: result.address.city,
          postalCode: result.address.postalCode,
          countryCode: result.address.countryCode
        }
      }
    };
  }

  response(): HttpView {
    if (!this.view) {
      throw new Error("PRESENTER_NOT_CALLED");
    }
    return this.view;
  }
}
~~~

Các quyết định của presenter:

- Kết quả **CHANGED** được công bố dưới dạng HTTP 200 và JSON của phiên bản API hiện tại.
- **NOT_AUTHORIZED** được biểu diễn bên ngoài giống **ORDER_NOT_FOUND** trong ví dụ, tránh vô tình tiết lộ đơn hàng của người khác có tồn tại hay không. Đây là lựa chọn bảo mật cần thống nhất theo sản phẩm.
- **CONCURRENT_UPDATE** là 409; client có thể làm mới trạng thái trước khi yêu cầu lại.
- **VERIFIER_UNAVAILABLE** là 503; UI có thể thông báo thử lại sau.
- Không công bố số version nội bộ, token provider, SQL exception hay toàn bộ dữ liệu của entity.

Presenter **không tự gọi repository** để cập nhật đơn, không hỏi provider “địa chỉ có được giao không” và không quyết định lại quyền sửa. Nó trình bày điều use case đã kết luận.

### Presenter có thể phục vụ nhiều kênh

Nếu ứng dụng thêm CLI cho nhân viên chăm sóc khách hàng, một CliChangeAddressPresenter có thể nhận cùng ChangeAddressResponse và tạo dòng văn bản:

~~~typescript
// adapters/cli/CliChangeAddressPresenter.ts
import type {
  ChangeAddressOutputBoundary,
  ChangeAddressResponse
} from "../../application/ChangeAddressContracts";

export class CliChangeAddressPresenter
    implements ChangeAddressOutputBoundary {
  text = "";

  present(result: ChangeAddressResponse): void {
    if (result.kind === "REJECTED") {
      this.text = "Không đổi được địa chỉ: " + result.reason;
    } else {
      this.text =
        "Đơn " + result.orderId + " được cập nhật địa chỉ tại " +
        result.address.city;
    }
  }
}
~~~

HTTP và CLI **không phải** hai bản cài đặt của chính sách thay địa chỉ. Chúng chỉ khác cách nhận ý định và cách trình bày kết quả; use case và entity được dùng lại.

### Có nhất thiết phải có interface presenter?

Không. Với một use case nhỏ, interactor có thể trả **application response DTO** thuần, còn HTTP controller gọi presenter/mapper để tạo JSON. Điều này vẫn tuân thủ Dependency Rule nếu application không phụ thuộc kiểu HTTP. Output boundary dạng interface hữu ích khi muốn tách interactor với presenter theo phong cách Clean Architecture kinh điển, hỗ trợ nhiều presenter hoặc kiểm thử bằng spy.

Tránh tạo một interface chỉ truyền tiếp dữ liệu qua nhiều lớp mà không có ranh giới thay đổi rõ ràng. **Phân chia trách nhiệm** quan trọng hơn số lượng class.

## 9. Persistence adapter: che giấu database, ORM và giao dịch

Persistence adapter triển khai DeliveryOrderRepository. Nó biết cách lưu trữ dữ liệu, trong khi application chỉ biết **cần tìm đơn** và **cần lưu địa chỉ nếu phiên bản còn đúng**.

Giả sử bảng dữ liệu có các trường:

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    address_street TEXT NOT NULL,
    address_city TEXT NOT NULL,
    address_postal_code VARCHAR(32) NOT NULL,
    address_country_code CHAR(2) NOT NULL,
    version BIGINT NOT NULL
);
~~~

Đây chỉ là một schema minh họa; hệ thống thật còn constraint, index, quan hệ khóa ngoại và kế hoạch migration tương ứng.

### Persistence row và mapper ở ngoài domain

~~~typescript
// adapters/persistence/OrderRowMapper.ts
import {
  DeliveryOrder,
  type DeliveryOrderStatus
} from "../../domain/DeliveryOrder";
import {
  makeShippingAddress,
  type ShippingAddress
} from "../../domain/ShippingAddress";

export type OrderRow = Readonly<{
  id: string;
  customer_id: string;
  status: string;
  address_street: string;
  address_city: string;
  address_postal_code: string;
  address_country_code: string;
  version: number;
}>;

function parseStatus(value: string): DeliveryOrderStatus {
  if (value === "PREPARING" ||
      value === "DISPATCHED" ||
      value === "CANCELLED") return value;
  throw new Error("INVALID_PERSISTED_ORDER_STATUS");
}

export function orderFromRow(row: OrderRow): DeliveryOrder {
  const address = makeShippingAddress({
    street: row.address_street,
    city: row.address_city,
    postalCode: row.address_postal_code,
    countryCode: row.address_country_code
  });

  return new DeliveryOrder(
    row.id,
    row.customer_id,
    parseStatus(row.status),
    address,
    row.version
  );
}

export function addressToColumns(address: ShippingAddress) {
  return {
    address_street: address.street,
    address_city: address.city,
    address_postal_code: address.postalCode,
    address_country_code: address.countryCode
  };
}
~~~

Điểm quan trọng:

- Domain DeliveryOrder không có tên cột **customer_id**, **address_street** hay một loại ResultSet.
- Mapping **row → domain** xây VO và entity đã hợp lệ; dữ liệu lưu trữ không thể vượt qua validation mà không bị phát hiện.
- Mapping **domain → row** giữ nguyên giá trị và đơn vị, không tự thay ý nghĩa của địa chỉ.
- Khi schema đổi hoặc ORM đổi, cập nhật mapper/adapter thay vì thêm setter tùy ý vào entity.

### Repository adapter triển khai hợp đồng application

~~~typescript
// adapters/persistence/SqlDeliveryOrderAdapter.ts
import type {
  DeliveryOrderRepository
} from "../../application/ChangeAddressContracts";
import type {
  ShippingAddress
} from "../../domain/ShippingAddress";
import type {
  DeliveryOrder
} from "../../domain/DeliveryOrder";
import { orderFromRow, type OrderRow }
  from "./OrderRowMapper";

// Trừu tượng hóa một client SQL do adapter/hạ tầng quản lý.
export interface SqlClient {
  oneOrNone<T>(
    sql: string,
    params: readonly unknown[]
  ): Promise<T | null>;

  execute(
    sql: string,
    params: readonly unknown[]
  ): Promise<number>; // số hàng bị ảnh hưởng sau commit
}

export class SqlDeliveryOrderAdapter
    implements DeliveryOrderRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(orderId: string): Promise<DeliveryOrder | null> {
    const row = await this.db.oneOrNone<OrderRow>(
      "SELECT id, customer_id, status, address_street, " +
      "address_city, address_postal_code, address_country_code, " +
      "version FROM orders WHERE id = $1",
      [orderId]
    );
    return row ? orderFromRow(row) : null;
  }

  async saveAddressIfVersionMatches(
    orderId: string,
    expectedVersion: number,
    address: ShippingAddress
  ): Promise<"SAVED" | "CONFLICT"> {
    const affected = await this.db.execute(
      "UPDATE orders SET address_street = $1, " +
      "address_city = $2, address_postal_code = $3, " +
      "address_country_code = $4, version = version + 1 " +
      "WHERE id = $5 AND version = $6 " +
      "AND status = 'PREPARING'",
      [
        address.street,
        address.city,
        address.postalCode,
        address.countryCode,
        orderId,
        expectedVersion
      ]
    );
    if (affected === 0) return "CONFLICT";
    if (affected !== 1) throw new Error("UNEXPECTED_ROW_COUNT");
    return "SAVED";
  }
}
~~~

Ví dụ dùng placeholder kiểu PostgreSQL, còn SqlClient là interface nội bộ của **adapter**, không phải application port. Driver cụ thể có thể cần chuyển tên placeholder, API trả số dòng và cách điều khiển transaction. **Điều kiện version + status trong UPDATE** giúp ngăn ghi đè một đơn đã bị đổi trạng thái trong lúc gọi provider.

**Bảo đảm concurrency chỉ có hiệu lực nếu mọi đường ghi liên quan cập nhật version một cách nhất quán.** Nếu một luồng khác chuyển PREPARING sang DISPATCHED mà không tăng version, điều kiện status vẫn chặn cập nhật trong ví dụ. Tuy nhiên, các quy tắc kiểm tra phức tạp hơn có thể yêu cầu transaction/locking. Nếu nhiều bảng phải được thay đổi cùng lúc, repository adapter cần giữ atomicity như hợp đồng cam kết.

### Không chuyển lỗi hạ tầng thành lỗi nghiệp vụ tùy tiện

Một lỗi SQL timeout, mất kết nối hay constraint hỏng không có nghĩa đơn **không tồn tại**. Adapter phải để lỗi kỹ thuật được xử lý đúng tại boundary hệ thống, không trả null để use case báo ORDER_NOT_FOUND. Khi dữ liệu lịch sử không hợp lệ, hệ thống cần có logging và chiến lược migration rõ ràng, không tự tạo một entity có trạng thái giả.

Nếu framework ORM cần constructor mặc định, annotation hoặc proxy, có thể dùng persistence entity riêng và mapper. Domain không cần import ORM chỉ để thỏa đòi hỏi hạ tầng.

## 10. Integration adapter: che giấu API, SDK và chính sách kết nối

Ứng dụng cần biết “địa chỉ này có được hỗ trợ giao hàng không?” nhưng không cần biết dịch vụ đối tác dùng field **line_1**, **region_name**, mã lỗi **OUTSIDE_SERVICE_AREA** hay giao thức xác thực riêng.

Vì vậy, một AddressVerifier port được adapter hiện thực bằng client của provider.

~~~typescript
// adapters/integration/ProviderAddressVerifier.ts
import type {
  AddressVerifier,
  AddressVerification
} from "../../application/ChangeAddressContracts";
import {
  makeShippingAddress,
  type ShippingAddress
} from "../../domain/ShippingAddress";

type ProviderResult =
  | Readonly<{
      status: "OK";
      normalized: {
        line_1: string;
        region_name: string;
        postal: string;
        country: string;
      };
    }>
  | Readonly<{ status: "OUTSIDE_SERVICE_AREA" }>
  | Readonly<{ status: "TEMPORARY_FAILURE" }>;

export interface AddressProviderClient {
  checkAddress(input: {
    line_1: string;
    region_name: string;
    postal: string;
    country: string;
  }): Promise<ProviderResult>;
}

export class ProviderAddressVerifier
    implements AddressVerifier {
  constructor(private readonly client: AddressProviderClient) {}

  async verify(
    address: ShippingAddress
  ): Promise<AddressVerification> {
    const result = await this.client.checkAddress({
      line_1: address.street,
      region_name: address.city,
      postal: address.postalCode,
      country: address.countryCode
    });

    if (result.status === "OUTSIDE_SERVICE_AREA") {
      return { kind: "UNSERVICEABLE" };
    }
    if (result.status === "TEMPORARY_FAILURE") {
      return { kind: "TEMPORARILY_UNAVAILABLE" };
    }

    // Provider data không được tin là VO hợp lệ ngay.
    const normalizedAddress = makeShippingAddress({
      street: result.normalized.line_1,
      city: result.normalized.region_name,
      postalCode: result.normalized.postal,
      countryCode: result.normalized.country
    });
    return {
      kind: "VERIFIED",
      address: normalizedAddress
    };
  }
}
~~~

Trong production, AddressProviderClient có thể được cài bằng REST, GraphQL, gRPC hoặc SDK. Các trách nhiệm quan trọng của integration adapter gồm:

1. **Protocol translation:** đổi ShippingAddress sang request schema riêng của provider rồi chuyển response thành AddressVerification.
2. **Authentication và secret management:** lấy token từ cấu hình bảo mật, không đưa secret vào domain hay response.
3. **Timeout/deadline:** giới hạn thời gian gọi để không làm request treo mãi.
4. **Retry/backoff/circuit breaker:** áp dụng theo tính chất idempotent của lời gọi và chính sách hệ thống, có giới hạn để tránh tăng tải khi provider lỗi.
5. **Phân loại lỗi:** không hỗ trợ địa chỉ là một kết quả nghiệp vụ dự kiến; provider tạm ngừng là lỗi có thể xử lý khác; payload hỏng là sự cố tích hợp.
6. **Quan sát:** metric, trace và log an toàn; không log toàn bộ địa chỉ hay token nếu không cần thiết.
7. **Phiên bản hóa hợp đồng:** khi provider đổi tên field/mã lỗi, adapter cập nhật mà không làm rò cấu trúc mới vào application.

**Không biến mọi lỗi thành UNSERVICEABLE.** Nếu timeout do mạng, trả “không hỗ trợ địa chỉ” sẽ khiến người dùng hiểu sai. Adapter có thể phân loại những lỗi kết nối được dự kiến thành TEMPORARILY_UNAVAILABLE; những lỗi lạ hoặc dữ liệu hỏng cần được giám sát như lỗi kỹ thuật.

### Integration adapter khác persistence adapter thế nào?

Cả hai có thể gọi một hệ thống ở ngoài tiến trình và đều triển khai output port. Điểm phân biệt mang tính **trách nhiệm**:

- Persistence adapter quản lý **biểu diễn, truy vấn và cam kết lưu trữ** của dữ liệu do hệ thống sở hữu.
- Integration adapter quản lý **hợp đồng và tương tác với một năng lực/nhà cung cấp bên ngoài**, ví dụ kiểm tra địa chỉ, cổng thanh toán, ERP hoặc dịch vụ email.

Một repository triển khai bằng HTTP gọi một data service vẫn có thể được xem là persistence adapter theo vai trò dữ liệu; một payment gateway lưu dữ liệu tạm trong database vẫn là integration adapter theo vai trò thanh toán. **Công nghệ HTTP hay SQL tự nó không quyết định loại adapter.**

## 11. Composition root: lắp ghép mà không đảo chiều phụ thuộc

Composition root nằm ở lớp khởi động/triển khai, có quyền biết concrete implementation. Với presenter có state, tránh dùng chung instance giữa nhiều request.

~~~typescript
// bootstrap/changeAddressHandler.ts
import { ChangeDeliveryAddressInteractor }
  from "../application/ChangeDeliveryAddressInteractor";
import { ChangeAddressController }
  from "../adapters/http/ChangeAddressController";
import { HttpChangeAddressPresenter }
  from "../adapters/http/HttpChangeAddressPresenter";
import type { DeliveryOrderRepository, AddressVerifier }
  from "../application/ChangeAddressContracts";

export type RuntimeDependencies = Readonly<{
  orders: DeliveryOrderRepository;
  verifier: AddressVerifier;
}>;

export async function handleRequest(
  request: {
    params: { orderId: unknown };
    body: unknown;
    principal?: { customerId: string };
  },
  deps: RuntimeDependencies
) {
  // Presenter mới theo từng request để tránh lẫn state.
  const presenter = new HttpChangeAddressPresenter();
  const interactor = new ChangeDeliveryAddressInteractor(
    deps.orders, deps.verifier, presenter
  );
  const controller = new ChangeAddressController(
    interactor, presenter
  );
  return controller.handle(request);
}
~~~

Ở startup, thành phần bootstrap tạo SqlDeliveryOrderAdapter từ database client thật và ProviderAddressVerifier từ provider client thật, rồi truyền chúng vào handleRequest. Có thể cấu hình DI container, nhưng **application và domain không import container hoặc concrete adapter**.

Phần trên truyền các interface vào handler để việc minh họa ngắn gọn; trong ứng dụng lớn, dependency instances và request scope được cấu hình bởi container/HTTP server. Nguyên tắc không đổi: **nơi khởi tạo biết implementation, lõi chỉ biết contract**.

### Chú ý lỗi trạng thái chung của presenter

Nếu HttpChangeAddressPresenter chứa trường view mutable mà được đăng ký dưới dạng singleton, hai request đồng thời có thể ghi đè kết quả của nhau. Hãy dùng **request-scoped presenter**, immutable response transformation hoặc cho controller nhận kết quả application DTO thuần để tránh state chia sẻ.

## 12. Bảo vệ ranh giới dữ liệu và lỗi

Bốn adapter đều chuyển đổi dữ liệu nhưng **không chuyển đổi cùng một thứ**.

| Biên | Dữ liệu phía ngoài | Dữ liệu phía trong | Lỗi cần diễn đạt |
| --- | --- | --- | --- |
| Controller → Use case | JSON, route, principal từ middleware | ChangeAddressInput + ShippingAddress | Thiếu field, sai format, chưa xác thực |
| Use case → Presenter | ChangeAddressResponse | HttpView/CLI text | Ánh xạ mã nghiệp vụ thành thông điệp công khai |
| Repository port → Persistence | DeliveryOrder, ID, version, Address | Row/cột/SQL/ORM | Conflict, dữ liệu lưu trữ lỗi, mất kết nối |
| Verifier port → Integration | ShippingAddress | Provider request/response | Không hỗ trợ vùng, tạm không sẵn sàng, payload lỗi |

### Validation không chỉ là một lớp

- **Controller:** kiểm tra schema và kiểu dữ liệu của request; không tự quyết định đơn đã giao hay chưa.
- **Value object:** bảo vệ ý nghĩa của ShippingAddress; không biết provider nào chấp nhận địa chỉ.
- **Use case/entity:** kiểm tra danh tính, trạng thái, quy trình và hậu điều kiện.
- **Integration adapter:** không tin payload từ provider; chuyển về kiểu hợp lệ của application/domain.
- **Persistence adapter:** không tin dữ liệu cũ vô điều kiện; kiểm tra mapping và bảo vệ consistency tại commit.
- **Presenter:** quyết định dữ liệu nào được công bố; không làm lộ exception kỹ thuật.

Một kiểm tra có thể được thực hiện ở nhiều lớp để **phòng thủ**, nhưng cần phân biệt nơi sở hữu **quy tắc chuẩn** với nơi thực thi kiểm tra **định dạng hoặc cơ chế**.

### Phân biệt lỗi dự kiến và lỗi hạ tầng

| Tình huống | Phản hồi ứng dụng | HTTP gợi ý | Đối tượng chịu trách nhiệm |
| --- | --- | --- | --- |
| Không xác thực | Controller chặn | 401 | Authentication + controller |
| Payload sai cấu trúc | Controller chặn | 400 | Controller |
| Đơn không tồn tại | ORDER_NOT_FOUND | 404 | Use case → presenter |
| Không sở hữu đơn | NOT_AUTHORIZED (có thể che thành 404) | 404/403 theo chính sách | Use case → presenter |
| Đơn đã xuất kho | ORDER_NOT_EDITABLE | 409 | Entity/use case → presenter |
| Provider xác nhận không giao được | ADDRESS_UNSUPPORTED | 422 | Integration adapter → use case → presenter |
| Provider tạm không sẵn sàng | VERIFIER_UNAVAILABLE | 503 | Integration adapter → use case → presenter |
| Version không còn đúng | CONCURRENT_UPDATE | 409 | Persistence adapter → use case → presenter |
| DB driver hỏng hoặc dữ liệu lưu trữ lỗi | Lỗi kỹ thuật | 5xx | Persistence/outer exception handler |
| Provider trả dữ liệu bất thường | Lỗi tích hợp | 5xx/502 theo hợp đồng | Integration/outer exception handler |

HTTP status trong bảng là **đề xuất tùy hợp đồng API**, không phải bản chất của use case. Presenter có thể hiển thị lỗi theo CLI, message response hoặc GraphQL mà không đổi chính sách trong interactor.

### Không log quá mức dữ liệu nhạy cảm

Địa chỉ giao hàng là dữ liệu cá nhân. Khi ghi log và trace, hãy ưu tiên request ID, mã lỗi, độ trễ và trạng thái tích hợp hơn là toàn bộ street hoặc access token. Việc ẩn thông tin ở presenter **không thay thế** kiểm soát log tại controller, repository và integration adapter.

## 13. Kiểm thử riêng từng adapter và use case

Phân chia trách nhiệm chỉ có giá trị nếu có thể kiểm chứng độc lập. Một chiến lược thực dụng là:

| Nhóm test | Dựng thành phần nào? | Không cần dựng gì? | Mục tiêu |
| --- | --- | --- | --- |
| Domain unit test | ShippingAddress, DeliveryOrder | HTTP server, DB, provider | Invariant và trạng thái hợp lệ |
| Use case unit test | Interactor + fake repository + fake verifier + spy presenter | SQL, SDK, framework | Đúng thứ tự, đúng nhánh và kết quả |
| Controller test | Controller + fake input boundary + presenter | Domain đầy đủ, DB thật | Parse/auth/input mapping |
| Presenter test | Presenter + response model mẫu | Use case, DB, provider | JSON/status/che dữ liệu |
| Persistence integration test | SQL adapter + DB test | HTTP, provider | Mapping, transaction, concurrency |
| Integration contract test | Provider adapter + mock server/sandbox | DB, presenter | Request/response mapping, lỗi/timeout |
| Architecture test | Import graph/package/module | Hệ thống đang chạy | Chặn phụ thuộc mã nguồn ngược |

### 13.1. Fake repository, fake integration và spy presenter

~~~typescript
// application/ChangeDeliveryAddressInteractor.test.ts
import assert from "node:assert/strict";
import { test } from "node:test";
import { DeliveryOrder } from "../domain/DeliveryOrder";
import { makeShippingAddress } from "../domain/ShippingAddress";
import { ChangeDeliveryAddressInteractor }
  from "./ChangeDeliveryAddressInteractor";
import type {
  DeliveryOrderRepository,
  AddressVerifier,
  ChangeAddressOutputBoundary,
  ChangeAddressResponse
} from "./ChangeAddressContracts";

const oldAddress = makeShippingAddress({
  street: "1 Đường A",
  city: "Hà Nội",
  postalCode: "100000",
  countryCode: "VN"
});

const newAddress = makeShippingAddress({
  street: "12 Đường B",
  city: "Hà Nội",
  postalCode: "100000",
  countryCode: "VN"
});

class SpyOutput implements ChangeAddressOutputBoundary {
  readonly calls: ChangeAddressResponse[] = [];
  present(response: ChangeAddressResponse): void {
    this.calls.push(response);
  }
}

test("chỉ báo CHANGED sau khi repository xác nhận SAVED", async () => {
  const saved: string[] = [];
  let verificationCalls = 0;

  const orders: DeliveryOrderRepository = {
    findById: async () =>
      new DeliveryOrder(
        "O-72", "C-1", "PREPARING", oldAddress, 7
      ),
    saveAddressIfVersionMatches: async (id, ver, address) => {
      assert.equal(id, "O-72");
      assert.equal(ver, 7);
      assert.deepEqual(address, newAddress);
      saved.push(id);
      return "SAVED";
    }
  };
  const verifier: AddressVerifier = {
    verify: async () => {
      verificationCalls++;
      return { kind: "VERIFIED", address: newAddress };
    }
  };
  const output = new SpyOutput();

  await new ChangeDeliveryAddressInteractor(
    orders, verifier, output
  ).execute({
    orderId: "O-72",
    actorCustomerId: "C-1",
    proposedAddress: newAddress
  });

  assert.equal(verificationCalls, 1);
  assert.deepEqual(saved, ["O-72"]);
  assert.deepEqual(output.calls, [{
    kind: "CHANGED",
    orderId: "O-72",
    address: newAddress
  }]);
});

test("đơn đã DISPATCHED thì không gọi provider hay ghi", async () => {
  let externalCalls = 0;
  let writeCalls = 0;
  const orders: DeliveryOrderRepository = {
    findById: async () =>
      new DeliveryOrder(
        "O-72", "C-1", "DISPATCHED", oldAddress, 8
      ),
    saveAddressIfVersionMatches: async () => {
      writeCalls++;
      return "SAVED";
    }
  };
  const verifier: AddressVerifier = {
    verify: async () => {
      externalCalls++;
      return { kind: "VERIFIED", address: newAddress };
    }
  };
  const output = new SpyOutput();

  await new ChangeDeliveryAddressInteractor(
    orders, verifier, output
  ).execute({
    orderId: "O-72",
    actorCustomerId: "C-1",
    proposedAddress: newAddress
  });

  assert.equal(externalCalls, 0);
  assert.equal(writeCalls, 0);
  assert.deepEqual(output.calls, [{
    kind: "REJECTED",
    reason: "ORDER_NOT_EDITABLE"
  }]);
});

test("xung đột version không được trả thành công", async () => {
  const orders: DeliveryOrderRepository = {
    findById: async () =>
      new DeliveryOrder(
        "O-72", "C-1", "PREPARING", oldAddress, 7
      ),
    saveAddressIfVersionMatches: async () => "CONFLICT"
  };
  const verifier: AddressVerifier = {
    verify: async () =>
      ({ kind: "VERIFIED", address: newAddress })
  };
  const output = new SpyOutput();

  await new ChangeDeliveryAddressInteractor(
    orders, verifier, output
  ).execute({
    orderId: "O-72",
    actorCustomerId: "C-1",
    proposedAddress: newAddress
  });

  assert.deepEqual(output.calls, [{
    kind: "REJECTED",
    reason: "CONCURRENT_UPDATE"
  }]);
});
~~~

Unit test use case không chạy với database hoặc provider thật. Nó chứng minh logic điều phối, **không chứng minh transaction/version check ở SQL adapter hoạt động đúng**. Cần integration test riêng cho điều đó.

### 13.2. Kiểm thử controller

Với fake ChangeAddressInputBoundary và presenter, kiểm tra:

1. Không có principal: trả 401 và **không gọi use case**.
2. orderId trống hoặc body sai loại: trả 400, không gọi use case.
3. JSON hợp lệ: use case nhận orderId và **customerId từ principal đã xác thực**, không từ body.
4. Country code không hỗ trợ hoặc địa chỉ trống: trả lỗi input theo hợp đồng.
5. Khi use case phát exception hệ thống, controller **không biến ngoại lệ thành thành công giả**.

Các test này thuộc logic giao thức và mapping, không thay thế unit test policy của entity.

### 13.3. Kiểm thử presenter

Truyền trực tiếp ChangeAddressResponse vào HttpChangeAddressPresenter rồi kiểm tra:

- CHANGED tạo response JSON đúng tên field và mã HTTP 200.
- ORDER_NOT_EDITABLE ánh xạ thành 409.
- NOT_AUTHORIZED không làm lộ ID/tồn tại của đơn; ví dụ ánh xạ thành 404.
- Không có token provider, version nội bộ hay exception SQL trong body.
- Presenter request-scoped không chia sẻ view mutable giữa các request.

Presenter test không cần HTTP server hay database.

### 13.4. Integration test persistence và provider

**Persistence adapter:**

- Đọc row thành DeliveryOrder với đúng địa chỉ, version và trạng thái.
- Ghi PREPARING với đúng version thành công, version tăng một.
- Ghi với version cũ hoặc trạng thái DISPATCHED trả CONFLICT và không thay đổi địa chỉ.
- Hai request đồng thời cùng version chỉ tối đa một request ghi thành công.
- Dữ liệu lỗi hoặc row null không bị ánh xạ thành một entity hợp lệ giả.

**Integration adapter:**

- Request gửi đúng line_1, region_name, postal và country.
- Provider trả OK thì tạo VO hợp lệ với địa chỉ chuẩn hóa.
- OUTSIDE_SERVICE_AREA → UNSERVICEABLE; TEMPORARY_FAILURE → TEMPORARILY_UNAVAILABLE.
- Timeout/rate limit/unexpected payload được phân loại, log, metric và xử lý theo chính sách, không biến thành địa chỉ được chấp nhận.
- Thay version provider API không thay đổi interface AddressVerifier của application.

### 13.5. Kiểm thử hướng phụ thuộc

Có thể dùng dependency-cruiser, ESLint import rules hoặc công cụ phân tích module để xác minh:

~~~text
domain/*          KHÔNG import application/* hoặc adapters/*
application/*     CÓ THỂ import domain/*
application/*     KHÔNG import adapters/*, express, SQL driver, provider SDK
adapters/http/*   CÓ THỂ import application/* và domain/*
adapters/sql/*    CÓ THỂ import application/*, domain/* và SQL/ORM
adapters/vendor/* CÓ THỂ import application/*, domain/* và provider SDK
bootstrap/*       CÓ THỂ import mọi implementation cần lắp ghép
~~~

Đừng nhầm quy tắc **application không import integration adapter** với “application không được gọi dịch vụ ngoài”. Nó gọi dịch vụ **thông qua interface**; adapter là implementation được inject ở runtime.

## 14. Những lỗi thiết kế phổ biến

| Dấu hiệu | Rủi ro | Cách cải thiện |
| --- | --- | --- |
| Controller trực tiếp query database và gọi provider | Nghiệp vụ bị gắn với HTTP, khó dùng lại | Controller chỉ mapping và gọi input boundary |
| Presenter tự quyết định đơn được đổi địa chỉ | UI chứa business rule; CLI có thể cho kết quả khác | Chuyển policy vào entity/use case |
| Repository port trả ORM model | Lõi phụ thuộc schema/ORM | Mapper từ row/entity sang domain model tại adapter |
| Integration port trả nguyên JSON vendor | Use case gắn với hợp đồng đối tác | Chuẩn hóa thành type/enum do application sở hữu |
| Use case new SqlRepository() hoặc new ProviderClient() | Không đổi implementation và test độc lập được | Inject interface từ composition root |
| DTO JSON dùng làm entity miền | Domain mang field transport, annotation/framework | Tách transport DTO và domain VO/entity |
| Database timeout được coi là ORDER_NOT_FOUND | Trả sai lý do, che lỗi hệ thống | Tách kết quả dự kiến và exception hạ tầng |
| Provider timeout được coi là địa chỉ không hỗ trợ | Từ chối sai yêu cầu hợp lệ | Phân loại tạm không sẵn sàng riêng |
| Presenter singleton giữ response mutable | Trộn response giữa các request | Request scope hoặc presenter thuần |
| Kiểm tra version chỉ trước khi gọi provider | Lost update khi đơn đổi trong lúc chờ | Conditional update/transaction tại commit |
| Unit test fake được xem là đủ kiểm chứng SQL | Race và mapping có thể sai trong DB thật | Integration test adapter và concurrency |
| Có interface cho mọi class dù không có lý do thay đổi | Phức tạp không cần thiết | Tạo boundary có trách nhiệm cụ thể |

### Anti-corruption layer và integration adapter

Khi một hệ thống ngoài có khái niệm khác hẳn miền ứng dụng, integration adapter có thể đóng vai trò **anti-corruption layer**: nó dịch khái niệm, status code và data shape của đối tác về ngôn ngữ mà application hiểu.

Ví dụ provider dùng trạng thái VALID_ADDRESS cho “địa chỉ có định dạng hợp lệ” nhưng chưa chắc “có thể giao hàng”. Adapter **không được tự coi hai ý nghĩa đó là tương đương**. Cần làm rõ hợp đồng provider trước khi trả VERIFIED; nếu provider không xác nhận khả năng phục vụ, use case cần nguồn dữ liệu khác hoặc một chính sách rõ hơn.

Mục tiêu không phải tạo một wrapper 1:1 quanh SDK; mục tiêu là bảo vệ **ngữ nghĩa của use case** khỏi việc thay đổi hoặc diễn giải sai hợp đồng bên ngoài.

## 15. Hướng dẫn phân rã một controller lớn

Giả sử ứng dụng đang có một controller thực hiện hơn mười bước: parse JSON, kiểm tra quyền, truy vấn bảng orders, gọi carrier API, sửa row, chọn HTTP status và render JSON. Có thể tách dần:

1. **Ghi các rule nghiệp vụ và trường hợp biên** trước khi chuyển code: điều kiện quyền, trạng thái, khả năng phục vụ, hậu điều kiện ghi và xung đột.
2. **Tạo input/output model của use case** không dùng HTTP/ORM/SDK type; đặt tên theo ngôn ngữ nghiệp vụ.
3. **Đưa policy nội tại vào entity/VO:** kiểm tra trạng thái và bảo vệ dữ liệu hợp lệ.
4. **Tạo repository port:** mô tả năng lực tìm/lưu và bảo đảm concurrency; chuyển SQL hiện có thành persistence adapter.
5. **Tạo integration port:** mô tả khả năng xác minh địa chỉ; bọc SDK/HTTP client trong integration adapter.
6. **Chuyển orchestration vào interactor:** gọi các port, xử lý kết quả dự kiến, công bố một response model.
7. **Thu gọn controller:** xác thực/parse/validate transport, tạo input và gọi use case.
8. **Tách presenter:** ánh xạ kết quả use case sang JSON/status/CLI mà không sửa dữ liệu.
9. **Lắp ghép ở composition root** và chạy kiểm thử theo từng ranh giới.
10. **Kiểm tra thay đổi giả định:** đổi provider, đổi DB, đổi HTTP framework, thêm CLI. Xác nhận chính sách miền không phải sửa chỉ vì lựa chọn kỹ thuật thay đổi.

Đi từng luồng có kiểm thử giúp giảm rủi ro tái cấu trúc. Không nên đổi cả schema, provider và HTTP contract cùng lúc chỉ để “trông giống Clean Architecture”.

## 16. Bài tập vận dụng: phê duyệt hoàn tiền

Một dịch vụ thương mại điện tử có endpoint **POST /orders/{id}/refund**. Controller cũ:

1. Nhận orderId và số tiền từ JSON.
2. Đọc đơn từ PostgreSQL; kiểm tra đơn đã thanh toán và số tiền chưa hoàn.
3. Gọi API cổng thanh toán để thực hiện refund.
4. Ghi bản ghi refund và cập nhật tổng tiền đã hoàn trong database.
5. Trả JSON trạng thái REFUNDED hoặc lỗi.

Đặc điểm nghiệp vụ cần lưu ý: cổng thanh toán **có thể hoàn tiền thành công nhưng response bị timeout**; cơ sở dữ liệu nội bộ và cổng thanh toán không có một transaction chung.

**Yêu cầu thực hành:**

1. Phân loại từng bước thành trách nhiệm của controller, presenter, persistence adapter, integration adapter hoặc use case/domain.
2. Đề xuất input boundary, output boundary, RefundRepository port và PaymentRefundGateway port không làm lộ PostgreSQL driver hay SDK payment.
3. Thiết kế response model phân biệt **refund đã xác nhận**, **đang xử lý**, **bị từ chối** và **chưa biết kết quả** thay vì trả REFUNDED ngay sau khi gửi lệnh.
4. Đề xuất idempotency key, các trạng thái chuyển đổi, cách nhận webhook đã xác minh và cơ chế đối soát/giải quyết timeout.
5. Giải thích vì sao không được để presenter gọi payment API, hoặc để persistence adapter tự ý đổi trạng thái nghiệp vụ mà use case không biết.
6. Viết ít nhất sáu ca kiểm thử: payload lỗi, không đủ quyền, số tiền không hợp lệ, payment declined, timeout chưa xác định và callback trùng.

### Gợi ý đáp án

- **Controller** nhận lệnh, xác thực principal và chuyển số tiền thành Money theo hợp đồng API.
- **Use case/domain** kiểm tra quyền, trạng thái đơn, số tiền còn có thể hoàn, điều phối tiến trình hoàn tiền và quyết định kết quả nghiệp vụ.
- **Persistence adapter** đọc/lưu đơn và giao dịch hoàn, hỗ trợ version, transaction cục bộ và outbox khi cần.
- **Integration adapter** triển khai PaymentRefundGateway, chuyển request/result từ payment SDK sang dữ liệu ứng dụng, bảo vệ idempotency và xử lý lỗi network.
- **Presenter** chỉ biến response model thành mã HTTP/JSON, không tự thực hiện refund.
- **Composition root** nối các interface với implementation phù hợp.

Khi cổng thanh toán đã thực hiện refund nhưng phản hồi bị timeout, không được phát lệnh hoàn tiền khác với idempotency key mới một cách mù quáng. Một quy trình có trạng thái trung gian, đối soát với provider và idempotency giúp tránh hoàn tiền trùng. Đây là ví dụ vì sao việc phân chia adapter phải đi cùng **hợp đồng về trạng thái và tính nhất quán**, không chỉ di chuyển code giữa các file.

## Ghi nhớ

**Controller nhận ý định từ một kênh; presenter trình bày kết quả; persistence adapter lưu và đọc dữ liệu; integration adapter tương tác với hệ thống bên ngoài.** Bốn thành phần này có lý do thay đổi khác nhau và được nối bằng các hợp đồng do application sở hữu. Chính sách nghiệp vụ nằm trong entity/use case, dữ liệu và lỗi được ánh xạ tại các biên, còn composition root chọn implementation cụ thể. Khi hướng phụ thuộc mã nguồn tuân thủ **Dependency Rule**, việc đổi giao diện, database, provider hoặc framework không tự động buộc lõi nghiệp vụ thay đổi — và từng phần có thể được kiểm thử độc lập.
