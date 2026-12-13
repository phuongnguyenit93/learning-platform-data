# Phân biệt dữ liệu vận chuyển, dữ liệu nghiệp vụ và biểu diễn lưu trữ

Trong **Data Oriented Programming (DOP)**, dữ liệu không nhất thiết có một hình dạng duy nhất ở mọi nơi. Một thông điệp gửi qua HTTP, dữ liệu mà quy tắc nghiệp vụ xử lý và các cột ghi xuống cơ sở dữ liệu có **mục đích, vòng đời và ràng buộc khác nhau**. Dùng chung một kiểu đối tượng cho cả ba có vẻ tiện lúc đầu, nhưng thường khiến việc thay API làm ảnh hưởng cơ sở dữ liệu, để lộ trường nội bộ hoặc đưa dữ liệu chưa xác thực vào nơi quyết định nghiệp vụ.

Bài học thuộc chương **API dữ liệu** của module **DATA_ORIENTED_PROGRAMMING**. Chúng ta sẽ phân biệt **dữ liệu vận chuyển (transport/wire data)**, **dữ liệu nghiệp vụ (domain data)** và **biểu diễn lưu trữ (persistence representation)**; sau đó xây dựng các phép chuyển đổi có hợp đồng rõ ràng, ít trạng thái biến đổi, dễ kiểm thử. Những nguyên tắc ấy cũng áp dụng khi thiết kế pipeline xử lý theo lô và tối ưu cách bố trí bộ nhớ, tính cục bộ, ECS hoặc SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả trách nhiệm của **request/response DTO**, **mô hình miền**, **bản ghi lưu trữ** và **projection để đọc**.
2. Giải thích vì sao hai biểu diễn có thể chứa trường giống nhau nhưng **không có cùng hợp đồng**.
3. Xác định vị trí giải mã, kiểm tra cấu trúc, chuẩn hóa, kiểm tra bất biến nghiệp vụ, ghi nguyên tử và chuyển đổi phản hồi.
4. Thiết kế phép ánh xạ giữa các tầng mà không để API hoặc database vô tình quyết định quy tắc miền.
5. Xử lý an toàn các khác biệt về ID, đơn vị, ngày giờ, kiểu số, giá trị thiếu/null, enum và khả năng tương thích phiên bản.
6. Biết khi nào dùng cấu trúc mảng/cột và xử lý theo lô ở bên trong mà **không làm thay đổi hợp đồng API bên ngoài**.

## 2. Ba hình dạng dữ liệu, ba lý do tồn tại

Giả sử một dịch vụ nhận yêu cầu tạo đơn hàng. Client gửi JSON qua HTTP, hệ thống quyết định xem có thể tạo đơn hay không, rồi lưu dữ liệu vào các bảng quan hệ.

| Lớp biểu diễn | Câu hỏi cần trả lời | Tối ưu chủ yếu cho | Ví dụ |
| --- | --- | --- | --- |
| **Vận chuyển (wire / DTO)** | Bên ngoài gửi và nhận dữ liệu thế nào? | Giao thức, khả năng tương thích, JSON/schema, phân quyền, thông điệp lỗi | `customerId`, `lines`, `quantityText`. |
| **Nghiệp vụ (domain)** | Dữ liệu có nghĩa gì và được phép thay đổi ra sao? | Bất biến, trạng thái hợp lệ, tên có ý nghĩa, quyết định độc lập hạ tầng | `CreateOrderCommand`, `Order`, `quantity: number`, `status: "pending"`. |
| **Lưu trữ (storage)** | Phải lưu và truy xuất dữ liệu thế nào để bền vững, nhất quán? | Khóa, kiểu cột, index, transaction, truy vấn, migration | `orders.status_code`, `order_lines.quantity_int`, khóa ngoại. |

Một **API response** cũng là dữ liệu vận chuyển, nhưng không nhất thiết có cùng hình dạng với **API request**: client không được tự cung cấp những trường do server cấp như ID mới, trạng thái chính thức hay thời điểm ghi.

**Dữ liệu vận chuyển không có nghĩa chỉ là JSON**, và **dữ liệu lưu trữ không có nghĩa chỉ là SQL**. HTTP, gRPC, CSV, message queue đều là các ranh giới vận chuyển; database quan hệ, document store, key-value store và tệp nhị phân đều là biểu diễn lưu trữ. Điều quan trọng là **hợp đồng của từng ranh giới**, không phải tên công nghệ.

### Một đối tượng không nên gánh mọi vai trò

Ví dụ kiểu dùng chung:

~~~typescript
type EverythingOrder = {
  id?: string;
  customerId: string;
  statusCode?: number;
  quantityText?: string;
  quantity?: number;
  createdAtMs?: number;
  databaseVersion?: number;
};
~~~

Kiểu này đặt ra các câu hỏi khó trả lời: `statusCode` có do client gửi không? Khi `quantityText` và `quantity` khác nhau, trường nào có thẩm quyền? Có thể tạo đơn thiếu ID hay không? `databaseVersion` có được đưa ra API công khai? Các thuộc tính tùy chọn không giúp kiểm soát những **trạng thái bất hợp lệ**.

Thay vào đó, hãy biểu diễn từng giai đoạn bằng một cấu trúc đủ thông tin và chỉ những trường được phép xuất hiện ở giai đoạn đó.

## 3. Nhìn các chuyển đổi như một pipeline

~~~mermaid
flowchart LR
    A["HTTP JSON / Message"] --> B["Decode: kiểm tra cấu trúc"]
    B --> C["Convert: chuẩn hóa kiểu và đơn vị"]
    C --> D["Domain: kiểm tra bất biến và ra quyết định"]
    D --> E["Commit: ghi nguyên tử"]
    E --> F["Storage: bảng / tài liệu / sự kiện"]
    E --> G["Presenter: response DTO"]
    G --> H["HTTP JSON response"]
    F --> I["Load + kiểm tra ánh xạ"]
    I --> J["Domain / Read projection"]
~~~

Mỗi mũi tên là một phép biến đổi có hợp đồng:

| Bước | Đầu vào | Đầu ra hoặc lỗi |
| --- | --- | --- |
| Decode | `unknown` từ nguồn ngoài | DTO có cấu trúc đúng hoặc lỗi schema/kiểu. |
| Convert | DTO đã kiểm tra | Lệnh có kiểu và đơn vị nội bộ hoặc lỗi chuyển đổi. |
| Decide | Lệnh + ngữ cảnh nghiệp vụ tin cậy | Quyết định/giá trị miền hoặc lỗi nghiệp vụ. |
| Commit | Quyết định + trạng thái lưu trữ hiện hành | Kết quả đã ghi hoặc xung đột/lỗi hạ tầng. |
| Persist mapping | Giá trị miền đã chấp thuận | Bản ghi/cột theo schema lưu trữ. |
| Present | Kết quả có quyền công bố | DTO phản hồi công khai, không lộ dữ liệu nội bộ. |

**Lưu ý về thứ tự:** trong triển khai thật, ánh xạ sang các bản ghi lưu trữ thường diễn ra **trước** thao tác commit, và presenter chỉ trả thành công **sau khi** commit hoàn tất. Sơ đồ biểu diễn các trách nhiệm logic, không bắt buộc chúng là các service độc lập hay các thao tác diễn ra cùng thứ tự vật lý trong mọi hệ thống.

Tách các phép biến đổi giúp hạn chế trạng thái biến đổi khó theo dõi: thay vì liên tục sửa một object từ lúc nhận request đến lúc ghi DB, mỗi bước **nhận dữ liệu đã đủ điều kiện và tạo giá trị mới**. Biến đổi cục bộ bên trong một hàm vẫn có thể được dùng nếu quyền sở hữu bộ nhớ rõ ràng.

## 4. Ví dụ: đơn hàng qua ba lớp biểu diễn

Giả sử API phiên bản 1 nhận số lượng ở dạng **chuỗi số thập phân** vì phải tương thích một client cũ. Một API thiết kế mới hoàn toàn có thể chọn số JSON, nhưng ở đây cách biểu diễn bằng chuỗi giúp thấy rõ ranh giới chuyển đổi.

### 4.1. Request DTO trên đường truyền

~~~http
POST /v1/orders
Content-Type: application/json
~~~

~~~json
{
  "customerId": " C-01 ",
  "lines": [
    { "productId": "P-10", "quantityText": "2" },
    { "productId": "P-20", "quantityText": "3" }
  ],
  "note": null
}
~~~

Hợp đồng request này quy định:

- `customerId` là chuỗi do client cung cấp; khoảng trắng hai đầu được chuẩn hóa theo chính sách API.
- `lines` là mảng các object, mỗi phần tử có `productId` và `quantityText` kiểu chuỗi.
- `quantityText` là chuỗi chỉ chứa chữ số thập phân không âm, không dấu cộng, không khoảng trắng và không số 0 ở đầu (trừ chính `"0"`). Giá trị `"0"` **parse được** nhưng không hợp lệ để đặt hàng.
- `note` có thể vắng mặt hoặc bằng `null`; **riêng với CREATE trong ví dụ**, cả hai có nghĩa “không có ghi chú”. Chuỗi ghi chú cần giới hạn độ dài ở bước nghiệp vụ.
- Client không được chọn `orderId`, `status` hoặc `createdAt`; server chịu trách nhiệm xác định chúng.

Đặc biệt, **wire contract không có quyền khẳng định kho còn hàng**. Client có thể đã nhìn thấy số lượng trên giao diện nhưng giá trị đó có thể cũ.

### 4.2. Dữ liệu nghiệp vụ sau chuyển đổi

~~~typescript
type CreateOrderCommand = Readonly<{
  customerId: string;          // đã chuẩn hóa
  lines: readonly Readonly<{
    productId: string;
    quantity: number;          // số nguyên đã parse
  }>[];
  note: string | null;
}>;

type OrderStatus = "pending" | "confirmed";

type Order = Readonly<{
  id: string;                  // do hệ thống cấp
  customerId: string;
  status: OrderStatus;
  createdAtMs: number;         // Unix epoch, đơn vị millisecond
  lines: CreateOrderCommand["lines"];
  note: string | null;
}>;
~~~

Mô hình miền không mang trường `quantityText`, vì tại đây số lượng đã được diễn giải thành số. Trạng thái sử dụng tên có ý nghĩa (`"pending"`, `"confirmed"`) thay vì mã cột database. `createdAtMs` mang **đơn vị thời gian tường minh**; không trộn giây và mili giây.

### 4.3. Biểu diễn lưu trữ

Một lược đồ quan hệ minh họa:

~~~sql
CREATE TABLE orders (
    id VARCHAR(64) PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    status_code SMALLINT NOT NULL CHECK (status_code IN (1, 2)),
    created_at_ms BIGINT NOT NULL,
    note_text VARCHAR(500) NULL
);

CREATE TABLE order_lines (
    order_id VARCHAR(64) NOT NULL REFERENCES orders(id),
    line_index INTEGER NOT NULL CHECK (line_index >= 0),
    product_id VARCHAR(64) NOT NULL,
    quantity_int INTEGER NOT NULL
        CHECK (quantity_int BETWEEN 1 AND 100),
    PRIMARY KEY (order_id, line_index),
    UNIQUE (order_id, product_id)
);
~~~

Ví dụ đặt mã `status_code = 1` cho `pending` và `2` cho `confirmed`. Đó là **quy ước của adapter lưu trữ**, không phải điều client cần biết. Một số database có thể dùng kiểu enum, chuỗi hoặc bảng trạng thái thay vì mã số.

Quan hệ một–nhiều được tách thành bảng `orders` và `order_lines`; cấu trúc domain vẫn có thể giữ các dòng ngay trong một `Order`. **Biểu diễn lưu trữ là lựa chọn triển khai**, không nên ép toàn bộ mã nghiệp vụ làm việc với những hàng dữ liệu riêng lẻ.

Ở đây chúng ta chỉ minh họa hai bảng. Hệ thống thực tế còn cần ràng buộc đến khách hàng/sản phẩm, dữ liệu lịch sử giá, thông tin giao dịch, index phục vụ truy vấn và chính sách xóa theo nghiệp vụ.

## 5. Ví dụ TypeScript: chuyển đổi tường minh theo giai đoạn

Các đoạn mã trong phần này có thể đặt theo đúng thứ tự trong một tệp TypeScript. Chúng mô tả phần **giải mã → quyết định → ánh xạ**, không tự kết nối database hay thực hiện giao dịch.

### 5.1. Kết quả và lỗi dưới dạng dữ liệu

~~~typescript
type Stage = "structure" | "conversion" | "domain";

type Issue = Readonly<{
  stage: Stage;
  path: string;
  code: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T>(issues: readonly Issue[]): Result<T> {
  return { ok: false, issues };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}
~~~

Giữ lỗi thành dữ liệu giúp client hoặc tầng HTTP trả mã và vị trí trường cụ thể. Đó là một **hợp đồng đầu ra**, thay vì buộc mọi nơi phải bắt exception và phân tích thông điệp chuỗi.

### 5.2. Decode: chỉ kiểm tra hình dạng request

~~~typescript
type WireLine = Readonly<{
  productId: string;
  quantityText: string;
}>;

type CreateOrderRequest = Readonly<{
  customerId: string;
  lines: readonly WireLine[];
  note: string | null;
}>;

function decodeRequest(input: unknown): Result<CreateOrderRequest> {
  if (!isRecord(input)) {
    return failure([{
      stage: "structure", path: "$", code: "OBJECT_REQUIRED",
      message: "Body phải là object"
    }]);
  }

  const issues: Issue[] = [];
  const rawCustomerId = input["customerId"];
  const rawLines = input["lines"];
  const hasNote = Object.prototype.hasOwnProperty.call(input, "note");
  const rawNote = hasNote ? input["note"] : null;
  const lines: WireLine[] = [];

  if (typeof rawCustomerId !== "string") {
    issues.push({
      stage: "structure", path: "customerId", code: "STRING_REQUIRED",
      message: "customerId phải là chuỗi"
    });
  }

  if (!Array.isArray(rawLines)) {
    issues.push({
      stage: "structure", path: "lines", code: "ARRAY_REQUIRED",
      message: "lines phải là mảng"
    });
  } else {
    for (let i = 0; i < rawLines.length; i++) {
      const raw: unknown = rawLines[i];
      const path = "lines[" + i + "]";
      if (!isRecord(raw)) {
        issues.push({
          stage: "structure", path, code: "OBJECT_REQUIRED",
          message: "Dòng đơn hàng phải là object"
        });
        continue;
      }

      const productId = raw["productId"];
      const quantityText = raw["quantityText"];
      if (typeof productId !== "string") {
        issues.push({
          stage: "structure", path: path + ".productId",
          code: "STRING_REQUIRED", message: "productId phải là chuỗi"
        });
      }
      if (typeof quantityText !== "string") {
        issues.push({
          stage: "structure", path: path + ".quantityText",
          code: "STRING_REQUIRED", message: "quantityText phải là chuỗi"
        });
      }
      if (typeof productId === "string" &&
          typeof quantityText === "string") {
        lines.push({ productId, quantityText });
      }
    }
  }

  if (rawNote !== null && typeof rawNote !== "string") {
    issues.push({
      stage: "structure", path: "note", code: "INVALID_NOTE",
      message: "note phải là chuỗi hoặc null"
    });
  }

  if (issues.length > 0) return failure(issues);
  return success({
    customerId: rawCustomerId as string,
    lines,
    note: rawNote as string | null
  });
}
~~~

Hàm `decodeRequest` cố ý không hỏi liệu `"0"` có được đặt hàng hay không, cũng chưa tra cứu khách hàng. Nó chỉ chứng minh các trường có hình dạng phù hợp. Phần dữ liệu chưa biết như `undefined` có thể tồn tại trong object JavaScript nhưng **không phải giá trị hợp lệ của JSON**; trong ví dụ này nếu một client trực tiếp gọi hàm với `note: undefined`, decoder sẽ từ chối.

### 5.3. Convert: chuẩn hóa và diễn giải giá trị

~~~typescript
function toCommand(
  wire: CreateOrderRequest
): Result<CreateOrderCommand> {
  const issues: Issue[] = [];
  const customerId = wire.customerId.trim();
  const lines: { productId: string; quantity: number }[] = [];

  for (let i = 0; i < wire.lines.length; i++) {
    const line = wire.lines[i];
    const path = "lines[" + i + "]";

    if (!/^(0|[1-9][0-9]*)$/.test(line.quantityText)) {
      issues.push({
        stage: "conversion", path: path + ".quantityText",
        code: "INVALID_INTEGER_TEXT",
        message: "quantityText phải là chữ số nguyên không âm"
      });
      continue;
    }

    const quantity = Number(line.quantityText);
    if (!Number.isSafeInteger(quantity)) {
      issues.push({
        stage: "conversion", path: path + ".quantityText",
        code: "INTEGER_OUT_OF_RANGE",
        message: "Số lượng vượt miền số nguyên an toàn"
      });
      continue;
    }

    lines.push({ productId: line.productId.trim(), quantity });
  }

  if (issues.length > 0) return failure(issues);
  return success({
    customerId,
    lines,
    note: wire.note === null ? null : wire.note.trim()
  });
}
~~~

Hàm chuyển đổi tạo giá trị miền với các đơn vị rõ ràng; không áp đặt luật “số lượng phải từ 1 đến 100”. Chuỗi `"0"` chuyển thành số `0` thành công, để quy tắc nghiệp vụ quyết định. Chuỗi `"2.5"` thất bại khi parse; việc gọi `parseInt("2.5")` và nhận `2` sẽ là lỗi làm mất thông tin.

### 5.4. Domain: kiểm tra quy tắc mà không sửa trạng thái ngoài

~~~typescript
type OrderFacts = Readonly<{
  orderIdFromServer: string;
  nowMs: number;
  activeCustomers: ReadonlySet<string>;
  availableByProduct: ReadonlyMap<string, number>;
}>;

function decideCreateOrder(
  command: CreateOrderCommand,
  facts: OrderFacts
): Result<Order> {
  const issues: Issue[] = [];

  if (!facts.activeCustomers.has(command.customerId)) {
    issues.push({
      stage: "domain", path: "customerId",
      code: "CUSTOMER_INACTIVE",
      message: "Khách hàng không hoạt động"
    });
  }
  if (command.lines.length === 0) {
    issues.push({
      stage: "domain", path: "lines",
      code: "ORDER_EMPTY",
      message: "Đơn hàng phải có mặt hàng"
    });
  }
  if (command.note !== null && command.note.length > 500) {
    issues.push({
      stage: "domain", path: "note",
      code: "NOTE_TOO_LONG",
      message: "Ghi chú tối đa 500 ký tự"
    });
  }

  const seen = new Set<string>();
  for (let i = 0; i < command.lines.length; i++) {
    const line = command.lines[i];
    const path = "lines[" + i + "]";

    if (line.productId === "") {
      issues.push({
        stage: "domain", path: path + ".productId",
        code: "EMPTY_PRODUCT_ID", message: "Thiếu ID sản phẩm"
      });
    }
    if (seen.has(line.productId)) {
      issues.push({
        stage: "domain", path: path + ".productId",
        code: "DUPLICATE_PRODUCT", message: "Sản phẩm bị lặp trong đơn"
      });
    }
    seen.add(line.productId);

    if (line.quantity < 1 || line.quantity > 100) {
      issues.push({
        stage: "domain", path: path + ".quantity",
        code: "INVALID_QUANTITY", message: "Số lượng phải từ 1 đến 100"
      });
    }

    const available = facts.availableByProduct.get(line.productId);
    if (available === undefined) {
      issues.push({
        stage: "domain", path: path + ".productId",
        code: "UNKNOWN_PRODUCT", message: "Không tìm thấy sản phẩm"
      });
    } else if (line.quantity > available) {
      issues.push({
        stage: "domain", path: path + ".quantity",
        code: "OUT_OF_STOCK", message: "Không đủ tồn kho"
      });
    }
  }

  if (issues.length > 0) return failure(issues);
  return success({
    id: facts.orderIdFromServer,
    customerId: command.customerId,
    status: "pending",
    createdAtMs: facts.nowMs,
    lines: command.lines,
    note: command.note
  });
}
~~~

Lệnh đã qua kiểm tra vẫn **chưa tự động trở thành một đơn hàng đã lưu**. `activeCustomers` và `availableByProduct` là snapshot: nếu một request khác giữ hàng trong lúc này, kiểm tra “còn hàng” phải được bảo vệ lại ở bước **commit nguyên tử**, bằng transaction, khóa hoặc cơ chế đồng thời phù hợp. `orderIdFromServer` và `nowMs` là dữ kiện do tầng điều phối cung cấp; tầng miền không tự gọi clock, đọc database hay tạo ID ngẫu nhiên.

Trong hệ thống thật, adapter/điều phối cũng cần kiểm tra định dạng ID và thời điểm do server cấp, đảm bảo ID duy nhất tại nơi ghi, xác thực quyền tạo đơn, và dùng khóa idempotency để xử lý yêu cầu gửi lặp. Ví dụ chỉ minh họa hợp đồng ra quyết định.

### 5.5. Ánh xạ giá trị miền sang các bản ghi lưu trữ

~~~typescript
type OrderRow = Readonly<{
  id: string;
  customer_id: string;
  status_code: 1 | 2;
  created_at_ms: number;
  note_text: string | null;
}>;

type OrderLineRow = Readonly<{
  order_id: string;
  line_index: number;
  product_id: string;
  quantity_int: number;
}>;

type StoredOrder = Readonly<{
  header: OrderRow;
  lines: readonly OrderLineRow[];
}>;

function toStorage(order: Order): StoredOrder {
  return {
    header: {
      id: order.id,
      customer_id: order.customerId,
      status_code: order.status === "pending" ? 1 : 2,
      created_at_ms: order.createdAtMs,
      note_text: order.note
    },
    lines: order.lines.map((line, index) => ({
      order_id: order.id,
      line_index: index,
      product_id: line.productId,
      quantity_int: line.quantity
    }))
  };
}
~~~

Hàm `toStorage` không tự ghi database. Tầng persistence chịu trách nhiệm thực thi giao dịch ghi **header và tất cả lines**, không để tình trạng header đã lưu nhưng lines còn thiếu nếu hợp đồng yêu cầu một đơn nguyên vẹn.

Khi **đọc ngược từ database**, cần ánh xạ từ `status_code` về giá trị miền và kiểm tra mọi mã không hỗ trợ, tính nhất quán khóa ngoại, thứ tự `line_index`, giới hạn số và tính hợp lệ của timestamp. Không nên ép kiểu dòng DB thô thành `Order` rồi mặc nhiên tin hợp lệ. Ví dụ:

~~~typescript
function decodeStoredStatus(code: number): Result<OrderStatus> {
  switch (code) {
    case 1: return success("pending");
    case 2: return success("confirmed");
    default: return failure([{
      stage: "conversion",
      path: "orders.status_code",
      code: "UNKNOWN_STORED_STATUS",
      message: "Mã trạng thái lưu trữ không được hỗ trợ"
    }]);
  }
}
~~~

**Không tự suy một giá trị không biết thành `"pending"`**, vì có thể biến bản ghi bị hỏng hoặc phiên bản mới thành một trạng thái hợp lệ giả tạo.

### 5.6. Presenter: tạo response DTO

~~~typescript
type OrderResponse = Readonly<{
  orderId: string;
  status: "PENDING" | "CONFIRMED";
  createdAt: string; // ISO 8601 UTC
  lines: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
}>;

function toResponse(order: Order): OrderResponse {
  return {
    orderId: order.id,
    status: order.status === "pending" ? "PENDING" : "CONFIRMED",
    createdAt: new Date(order.createdAtMs).toISOString(),
    lines: order.lines.map(line => ({
      productId: line.productId,
      quantity: line.quantity
    }))
  };
}
~~~

`toResponse` cố ý **không** công bố `note` và không tiết lộ `status_code` hoặc `created_at_ms`. Một ứng dụng khác có thể cho phép xem ghi chú tùy quyền truy cập; điều quan trọng là **chọn các trường công khai một cách có chủ đích**, không trả toàn bộ row database. Hàm giả định `createdAtMs` đã được cấp và xác thực là thời điểm trong phạm vi `Date` hỗ trợ.

Ví dụ kết quả:

~~~json
{
  "orderId": "O-900",
  "status": "PENDING",
  "createdAt": "2026-12-10T10:00:00.000Z",
  "lines": [
    { "productId": "P-10", "quantity": 2 },
    { "productId": "P-20", "quantity": 3 }
  ]
}
~~~

Đây là **hợp đồng phản hồi của API**, không phải một row được tuần tự hóa trực tiếp. Server chỉ nên trả trạng thái tạo đơn thành công sau khi cơ chế lưu trữ xác nhận giao dịch tương ứng đã commit.

### 5.7. Ghép các bước: chuẩn bị khác với ghi thành công

~~~typescript
function prepareOrder(
  input: unknown,
  facts: OrderFacts
): Result<Order> {
  const wire = decodeRequest(input);
  if (!wire.ok) return wire;

  const command = toCommand(wire.value);
  if (!command.ok) return command;

  return decideCreateOrder(command.value, facts);
}

// Trong adapter thực tế (mã giả):
// 1. Authenticate/authorize.
// 2. Decode và prepareOrder.
// 3. Trong transaction: kiểm tra tồn kho hiện tại,
//    giữ hàng và ghi toStorage(order) nguyên tử.
// 4. Commit thành công mới trả JSON từ toResponse(order).
// 5. Nếu thất bại, trả lỗi phù hợp; không trả thành công giả.
~~~

Nếu `prepareOrder` trả `ok: true`, ta mới có **một quyết định hợp lệ dựa trên dữ kiện được cung cấp**, chưa phải bảo đảm cuối cùng rằng ghi dữ liệu sẽ thành công trong môi trường đồng thời.

## 6. Sự khác biệt khó thấy: cùng tên trường, khác ngữ nghĩa

### 6.1. Định danh

ID trên API có thể là chuỗi theo quy ước, ID nghiệp vụ là kiểu riêng, còn database dùng số nguyên hoặc UUID. Việc đổi biểu diễn cần **ánh xạ có kiểm tra**:

~~~text
Request:        "customerId": "C-01"
Domain:         CustomerId("C-01")
Storage:        customer_id = "C-01"  hoặc khóa nội bộ 4102
Response:       "customerId": "C-01"  (nếu được phép công bố)
~~~

Nếu database dùng khóa số 4102, không mặc định có thể thay 4102 thành giá trị public. Thông thường cần lớp ánh xạ `externalId ↔ internalId` có quy tắc duy nhất và vòng đời. **Không tin ID từ client là quyền truy cập**; phải kiểm tra phân quyền ở adapter/use case.

### 6.2. Ngày giờ

~~~text
Wire:       "2026-12-10T17:00:00+07:00"
Domain:     cùng thời điểm, biểu diễn thống nhất ở UTC hoặc epoch ms
Storage:    TIMESTAMPTZ, epoch ms hoặc dạng tương thích database
Response:   "2026-12-10T10:00:00.000Z"
~~~

Hai chuỗi thời gian này biểu diễn **cùng một thời điểm**, dù giá trị ký tự khác nhau. Không được bỏ phần offset rồi coi giờ địa phương là UTC. Cần quy định rõ độ chính xác, múi giờ, lịch và cách xử lý timestamp thiếu offset. Mỗi ranh giới phải biết đơn vị là **giây, mili giây hay micro giây**.

### 6.3. Số tiền và số đo

Một API có thể truyền tiền ở đơn vị nhỏ nhất dưới dạng **chuỗi số nguyên thập phân**:

~~~json
{ "amountMinor": "125000", "currency": "VND" }
~~~

Tầng miền có thể dùng kiểu `Money` gồm lượng nguyên chính xác và mã tiền tệ; tầng lưu trữ dùng `DECIMAL` hoặc `BIGINT` theo quy định. Khi dùng `bigint` trong JavaScript, không thể đưa trực tiếp vào `JSON.stringify` mà không có quy tắc tuần tự hóa. Hãy chuyển sang chuỗi đã kiểm tra hoặc định dạng API đã công bố.

Không chuyển tiền thành `number` dấu phẩy động rồi mặc nhiên tin phép cộng/nhân luôn chính xác. Không cộng VND với USD chỉ vì cùng là “amount”.

### 6.4. Thiếu, null và mặc định

Đối với **CREATE** trong ví dụ, thiếu `note` và `note: null` cùng có nghĩa “không có ghi chú”. Nhưng với **PATCH**, chúng có thể mang hai ý định khác nhau:

| PATCH input | Hợp đồng giả định | Kết quả |
| --- | --- | --- |
| Không có trường `note` | Không thay đổi | Giữ ghi chú cũ. |
| `"note": null` | Xóa ghi chú | Lưu `null`. |
| `"note": "Giao buổi chiều"` | Thay nội dung | Lưu giá trị mới. |

Một DTO dùng cho CREATE không nên được dùng nguyên xi làm PATCH nếu khác biệt này là quan trọng. Và **giá trị mặc định là quy tắc tại một ranh giới xác định**, không phải lý do để mọi nơi âm thầm thay `null`, `0` hay chuỗi rỗng bằng một giá trị khác.

### 6.5. Enum và trạng thái

~~~text
Wire response:   "PENDING"
Domain status:   "pending"
Storage code:    1
~~~

Cả ba nói về cùng trạng thái trong ví dụ, nhưng **mã hóa khác nhau và mức độ ổn định khác nhau**. Nếu thêm trạng thái `cancelled`, cần quyết định cách tương thích với client cũ và cách migrate cột lưu trữ. Tránh ánh xạ mặc định “mọi giá trị không biết = pending”.

## 7. API không phải bản sao của schema database

Trả trực tiếp kết quả `SELECT *` ra API làm **lộ cấu trúc lưu trữ**, khó thay database mà không phá client. Ngược lại, lấy request JSON rồi ghi thẳng vào row DB khiến client có thể vô tình điều khiển các trường không được phép.

Một vài dấu hiệu ranh giới sai:

- API public có trường `password_hash`, `internal_status_code` hoặc `deleted_at` chỉ vì các cột đó có trong bảng.
- Request tạo đơn cho phép client tự truyền `orderId`, `isPaid` hoặc `unitPriceAtPurchase` mà không có kiểm soát.
- Đổi tên cột từ `customer_id` sang `buyer_id` làm hỏng client dù ý nghĩa nghiệp vụ không đổi.
- Cột database `NULL` được dùng thay cho cả “chưa biết”, “không áp dụng” và “đã xóa” dù nghiệp vụ cần phân biệt.
- Truy vấn đọc chậm vì mọi endpoint đều tải nguyên object graph; một projection trả về các trường cần dùng có thể phù hợp hơn.

**Không nhất thiết ba biểu diễn luôn khác nhau hoàn toàn.** Với một ứng dụng nhỏ, DTO và domain có thể có những trường và kiểu giống nhau. Vẫn nên **phân biệt trách nhiệm ở ranh giới**: kiểm tra dữ liệu ngoài, ra quyết định nghiệp vụ, công bố trường, và chọn cách lưu. Không cần tạo ba lớp với hàng trăm dòng boilerplate chỉ để “đúng mô hình”.

## 8. Phiên bản hóa và thay đổi lược đồ

Ba hợp đồng có tốc độ thay đổi khác nhau:

| Thay đổi | Tác động | Cách tiếp cận |
| --- | --- | --- |
| API đổi `quantityText` thành `quantity` kiểu number | Client cũ có thể gửi sai kiểu | Hỗ trợ decoder v1/v2 riêng, cùng ánh xạ về một lệnh miền. |
| Miền bổ sung trạng thái `cancelled` | Quy tắc chuyển trạng thái và output thay đổi | Bổ sung case rõ ràng, xác định hành vi client cũ. |
| Storage tách một bảng thành hai bảng | Cần migration/query khác | Giữ API/domain ổn định, sửa adapter lưu trữ. |
| Storage đổi epoch ms sang TIMESTAMPTZ | Kiểu lưu và cách parse thay đổi | Ánh xạ lại thời gian có kiểm tra đơn vị/múi giờ. |
| API bổ sung trường tùy chọn | Client cũ không gửi trường | Quy định mặc định, tính tương thích và không thay nghĩa trường cũ. |

Một chiến lược thực dụng:

1. **Mở rộng:** thêm khả năng đọc dữ liệu cũ và mới, hoặc thêm cột mới khi cần.
2. **Di chuyển:** backfill và chuyển các writer/reader theo kế hoạch.
3. **Thu hẹp:** chỉ bỏ hỗ trợ cũ khi đã xác minh các bên tiêu thụ dữ liệu không còn phụ thuộc.

Không tự ý đổi nghĩa một field chỉ vì kiểu kỹ thuật giống nhau. **Version của API** nói về hợp đồng với client; **version migration database** nói về cấu trúc lưu trữ; hai thứ không nhất thiết tăng cùng lúc.

### Event data là một hợp đồng riêng

Nếu sau khi tạo đơn hệ thống gửi `OrderCreated` cho dịch vụ khác, đó là **một hợp đồng vận chuyển khác**, không phải đối tượng domain thô hoặc row database:

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "eventId": "evt-001",
  "orderId": "O-900",
  "occurredAt": "2026-12-10T10:00:00.000Z"
}
~~~

Sự kiện có thể cần ID duy nhất để consumer xử lý idempotent, timestamp chuẩn và version schema. Nếu commit dữ liệu và phát sự kiện phải nhất quán, cân nhắc **transactional outbox** hoặc giải pháp tương đương. Không phát sự kiện “đã tạo” trước commit rồi giả định hai tác dụng phụ luôn cùng thành công.

## 9. Khi đọc dữ liệu: domain model và read projection không phải một

Không phải truy vấn nào cũng cần nạp toàn bộ `Order`. Ví dụ màn hình danh sách đơn có thể chỉ cần:

~~~json
[
  { "orderId": "O-900", "status": "PENDING", "lineCount": 2 },
  { "orderId": "O-901", "status": "CONFIRMED", "lineCount": 1 }
]
~~~

`lineCount` có thể được tính từ bảng `order_lines` hoặc từ một **read model/projection** được duy trì riêng. Nó không nhất thiết được lưu trong domain aggregate. Việc dùng bản chiếu giúp truy vấn nhẹ hơn, nhưng nếu projection cập nhật bất đồng bộ thì cần công bố **độ trễ nhất quán**.

**Không dùng bản chiếu đọc có thể trễ để quyết định nghiệp vụ phụ thuộc trạng thái hiện hành**, như kiểm tra số hàng có thể bán. Bước ghi cần đọc/khóa đúng nguồn có thẩm quyền hoặc dùng cơ chế kiểm soát phiên bản phù hợp.

Đây là điểm khác nhau giữa **hình dạng phù hợp để hiển thị** và **hình dạng phù hợp để quyết định**: cùng mô tả một đối tượng, nhưng mang mức bảo đảm khác nhau.

## 10. Liên hệ DOP: batching, bố trí bộ nhớ, ECS và SIMD

Khi nhận hàng triệu bản ghi, hiệu năng có thể phụ thuộc vào cách bố trí dữ liệu **bên trong**. Không cần bắt client gửi API ở dạng các mảng cột chỉ vì bộ xử lý nội bộ sử dụng **Structure of Arrays (SoA)**.

~~~text
Wire (JSON/CSV):
  [{ productId:"P-10", quantity:2 },
   { productId:"P-20", quantity:3 }]

Domain (dữ liệu đã kiểm tra):
  [{ productId:"P-10", quantity:2 },
   { productId:"P-20", quantity:3 }]

Internal batch (một lựa chọn tối ưu):
  productIndex: [17, 42]
  quantity:     [ 2,  3]
  valid:        [ 1,  1]
~~~

Các `productIndex` là mã/chỉ mục nội bộ đã giải quyết từ ID có thẩm quyền trong một phiên xử lý; chúng **không phải ID public ổn định**. Nếu dữ liệu được nén hoặc sắp xếp lại, mapping ID ↔ chỉ mục cũng phải được cập nhật.

Ví dụ tổng số đơn vị từ cột số lượng đã được xác thực:

~~~typescript
function totalUnits(
  quantities: Uint32Array,
  valid: Uint8Array
): number {
  if (quantities.length !== valid.length) {
    throw new Error("Chiều dài cột không khớp");
  }
  let total = 0;
  for (let i = 0; i < quantities.length; i++) {
    if (valid[i] === 1) {
      const next = total + quantities[i];
      if (!Number.isSafeInteger(next)) {
        throw new Error("Tổng vượt miền số nguyên an toàn");
      }
      total = next;
    }
  }
  return total;
}
~~~

Trong pipeline này, **hợp đồng miền** đảm bảo dữ liệu đã được giải mã và kiểm tra; **hợp đồng batch nội bộ** đảm bảo độ dài cột, quyền ghi vào buffer và quy tắc đọc giá trị hợp lệ. Kết quả tính toán có thể được ánh xạ lại sang DTO hoặc record theo mục tiêu xử lý.

### Cân nhắc hiệu năng theo thực tế

- **Tính cục bộ (locality):** cột số liên tiếp thường thuận lợi khi phải quét rất nhiều phần tử, nhưng lợi ích phụ thuộc thao tác và nền tảng.
- **Xử lý theo lô:** tách parse/validate khỏi bước tính số học có thể giảm nhánh và cho phép xử lý nhiều bản ghi cùng cách.
- **SIMD:** phép toán đều đặn trên cột số thích hợp hơn các bước parse JSON, truy vấn bảng băm hoặc kiểm tra quyền. Không phải cứ dùng `TypedArray` thì chương trình sẽ tự được vector hóa.
- **ECS:** entity ID trao đổi qua mạng và runtime handle/slot của component có thể khác nhau; adapter chuyển đổi và xác thực ánh xạ. System cập nhật các cột theo quyền đọc/ghi và thứ tự xử lý đã định.
- **Đánh đổi bộ nhớ:** chuyển AoS sang SoA, thêm bitmap trạng thái hoặc mã hóa ID cần thêm bước biến đổi và chi phí lưu; chỉ dùng khi profiling cho thấy lợi ích.

Tư duy xuyên suốt là **công khai biểu diễn ổn định ở ranh giới**, còn cấu trúc phục vụ tối ưu có thể thay đổi ở bên trong nếu phép chuyển đổi giữ nguyên ý nghĩa dữ liệu.

## 11. Bảo mật và quyền sở hữu dữ liệu ở các ranh giới

Mỗi ranh giới là một điểm có thể đưa dữ liệu chưa tin cậy vào hoặc làm lộ dữ liệu không nên công bố:

| Ranh giới | Nguy cơ | Biện pháp |
| --- | --- | --- |
| Request → domain | Mass assignment: client gửi thêm `isAdmin`, `isPaid`, `status` | Chỉ chọn trường được phép, không spread nguyên input vào model. |
| Request → domain | ID thuộc tài nguyên người khác | Authenticate, authorize theo hành động và đối tượng, không chỉ kiểm tra ID có tồn tại. |
| Domain → storage | Ghi trạng thái qua bước kiểm tra bất biến, race condition | Transaction, unique/foreign key, compare-and-set hoặc khóa phù hợp. |
| Storage → response | Lộ trường nội bộ, PII, token, dữ liệu đã xóa | DTO/serializer công khai có whitelist trường và kiểm tra quyền. |
| Domain → event | Gửi dữ liệu nhạy cảm cho consumer không cần biết | Schema sự kiện tối thiểu, phân quyền và chính sách lưu giữ. |
| Storage → domain | Bản ghi cũ/hỏng có mã enum không nhận diện | Decode có kiểm tra, không cast hoặc gán giá trị mặc định tùy tiện. |

Một nguyên tắc hữu ích: **mỗi trường chỉ nên đi qua ranh giới khi có lý do nghiệp vụ và quyền hợp lệ**. Sự tiện lợi của việc copy toàn bộ object không bù được chi phí về bảo mật và thay đổi schema.

## 12. Kiểm thử từng hợp đồng và toàn bộ luồng

Không chỉ kiểm tra một endpoint “trả 201” hay không. Hãy đặt kiểm thử cho từng phép ánh xạ:

| Ca kiểm thử | Mong đợi |
| --- | --- |
| Request thiếu `lines` | Decode báo lỗi cấu trúc, chưa chạy domain. |
| `quantityText: "2.5"` | Lỗi chuyển đổi; không ép thành 2. |
| `quantityText: "0"` | Chuyển đổi thành số 0; domain từ chối số lượng không hợp lệ. |
| `quantityText: "2"`, khách hợp lệ và đủ hàng | Domain tạo giá trị `Order` ở trạng thái pending. |
| Client gửi thêm `status: "confirmed"` | Adapter không được sử dụng để cấp trạng thái; hợp đồng phải công bố chính sách từ chối hoặc bỏ qua trường thừa. |
| Database chứa `status_code=99` | Decode từ storage báo lỗi; không tự giả vờ đó là pending. |
| DB đổi tên cột | API response không đổi nếu ý nghĩa miền vẫn như cũ. |
| Hai request cùng tranh kho | Commit không được chấp thuận cả hai khi tổng yêu cầu vượt kho. |
| DB chỉ ghi được header, không ghi được lines | Transaction rollback; không công bố đơn đã tạo. |
| Kết quả chứa trường bí mật trong row | Presenter không đưa trường đó vào response. |

Một số bất biến nên được kiểm tra như thuộc tính:

1. **Không tự làm mất dữ liệu:** Chuỗi không parse được phải trả lỗi, không thay bằng giá trị tùy ý.
2. **Không thay đổi đầu vào:** Decoder và converter không sửa object client truyền vào.
3. **Không tạo trạng thái bất hợp lệ:** Giá trị `Order` chỉ được tạo sau khi có dữ kiện phù hợp và kiểm tra miền.
4. **Lưu trữ nhất quán:** Các bản ghi cùng một đơn được ghi/xóa theo transaction và khóa ngoại.
5. **Response được kiểm soát:** Chỉ trường được công bố; không có thuộc tính database nội bộ.
6. **Tương thích theo phiên bản:** DTO v1/v2 được chuyển về cùng hợp đồng miền khi có thể, hoặc trả lỗi tương thích rõ ràng.

### Minh họa hai ca đầu vào

~~~typescript
const validInput = {
  customerId: " C-01 ",
  lines: [
    { productId: "P-10", quantityText: "2" },
    { productId: "P-20", quantityText: "3" }
  ],
  note: null
};

const facts: OrderFacts = {
  orderIdFromServer: "O-900",
  nowMs: Date.parse("2026-12-10T10:00:00.000Z"),
  activeCustomers: new Set(["C-01"]),
  availableByProduct: new Map([
    ["P-10", 5],
    ["P-20", 10]
  ])
};

const good = prepareOrder(validInput, facts);
console.log(good.ok); // true: hợp lệ theo snapshot

const bad = prepareOrder({
  customerId: "C-01",
  lines: [{ productId: "P-10", quantityText: "0" }]
}, facts);
console.log(bad.ok); // false: lỗi domain INVALID_QUANTITY
~~~

Các ví dụ xác nhận kết quả **chuẩn bị dữ liệu**, không thay thế kiểm thử tích hợp với database, transaction, API thực tế và hệ thống phân quyền.

## 13. Cách chọn kiến trúc vừa đủ

Không phải mọi dự án đều cần ba lớp framework, ba tập DTO cho mỗi thuộc tính hoặc hệ thống mapper tự động. Có thể bắt đầu bằng **hàm thuần nhỏ, kiểu dữ liệu có tên rõ và các ranh giới dễ kiểm thử**.

| Bối cảnh | Cách triển khai hợp lý |
| --- | --- |
| API CRUD nhỏ, quy tắc đơn giản | Decoder/validator + phép ánh xạ rõ, ít abstraction. |
| Nghiệp vụ có bất biến và trạng thái phức tạp | Domain command/model tách khỏi request và row DB. |
| Nhiều phiên bản client | DTO/decoder theo version, chuẩn hóa về domain thống nhất. |
| Báo cáo truy vấn chuyên biệt | Read projection riêng, không nhất thiết materialize toàn bộ domain. |
| Xử lý hàng triệu bản ghi | Decode/validate tại ranh giới, sau đó chuyển sang batch/columnar layout khi cần. |
| Nhiều service và sự kiện | Contract sự kiện độc lập, versioning, idempotency và xử lý eventual consistency. |

**Dấu hiệu nên tách mạnh hơn:** đổi giao thức làm hỏng nghiệp vụ; đổi schema DB buộc client cập nhật; client có thể sửa trường server sở hữu; test rule nghiệp vụ phải dựng HTTP và database; hoặc hiệu năng đòi chuyển dữ liệu nội bộ sang cấu trúc khác mà không được phép thay API.

**Dấu hiệu đang thiết kế quá mức:** nhiều lớp chỉ copy trường y hệt, không có quy tắc riêng, không có lý do tương thích, và mỗi thay đổi buộc sửa hàng loạt mã ánh xạ vô ích. Hãy tách **nghĩa và trách nhiệm**, không tách chỉ để tăng số lượng kiểu.

## 14. Bài tập vận dụng

**Bài tập 1 — Cấp quyền từ client.** Request tạo tài khoản chứa `{"email":"a@example.com","role":"admin","isVerified":true}`. API cho phép client nhập email, nhưng `role` và `isVerified` do server quản lý. Bạn sẽ chuyển dữ liệu thế nào?

*Gợi ý:* DTO công khai chỉ cho phép trường đã định nghĩa; trường không được phép phải bị từ chối hoặc bỏ qua theo chính sách công bố. Domain quyết định quyền/trạng thái từ dữ kiện có thẩm quyền; storage không bao giờ nhận trực tiếp các cờ tùy ý từ request.

**Bài tập 2 — Đổi schema lưu trữ.** Trước đây database lưu trạng thái bằng `status_code=1`. Sau migration, trạng thái được lưu thành chuỗi `"pending"`. API vẫn trả `"PENDING"`. Cần thay đổi tầng nào?

*Gợi ý:* Sửa adapter đọc/ghi DB và migration; hợp đồng miền và response có thể giữ nguyên. Trong giai đoạn chuyển tiếp, cần xác định cách đọc bản ghi cũ/mới mà không mất ý nghĩa.

**Bài tập 3 — Thời gian.** Request gửi `"2026-12-10T17:00:00+07:00"` nhưng database lưu timestamp theo UTC. API cần trả gì nếu hợp đồng output yêu cầu ISO UTC?

*Đáp án:* `"2026-12-10T10:00:00.000Z"`. Không được bỏ offset rồi lưu `17:00Z` vì sẽ đổi thời điểm thực tế.

**Bài tập 4 — Xử lý theo lô.** Một pipeline nhận danh sách các giao dịch, cần tổng hợp số lượng theo sản phẩm ở 10 triệu dòng. Có nên bắt endpoint công khai chỉ chấp nhận mảng cột `productIndex[]` và `quantity[]`?

*Gợi ý:* Không bắt buộc. Có thể giữ wire contract dễ dùng, giải mã/kiểm tra một lần rồi dùng mã số, mảng cột hoặc bitmap nội bộ để xử lý hiệu năng cao. Nếu thay giao thức public bằng columnar format, cần lý do và versioning rõ ràng.

**Bài tập 5 — Truy vấn đọc.** Danh sách đơn chỉ hiển thị ID, trạng thái và số dòng. Có nhất thiết nạp mọi đối tượng nghiệp vụ và tất cả dòng đơn để trả API?

*Gợi ý:* Không. Có thể truy vấn hoặc xây một projection chỉ chứa trường cần thiết, miễn ý nghĩa trạng thái, quyền truy cập và mức nhất quán được bảo đảm.

## 15. Ghi nhớ

- **Dữ liệu vận chuyển** trả lời “trao đổi thế nào”; **dữ liệu nghiệp vụ** trả lời “có nghĩa và được phép gì”; **biểu diễn lưu trữ** trả lời “lưu và truy xuất ra sao”.
- **Đặt ranh giới có tên và hợp đồng:** decode → convert → domain → commit → persist/present. Đừng truyền nguyên object JSON qua mọi tầng hoặc trả thẳng row database.
- **Bất biến quan trọng thuộc miền và nơi ghi có thẩm quyền**, không thuộc vẻ ngoài của DTO. Kiểm tra dựa trên snapshot không thay cho ghi nguyên tử.
- **Chuyển đổi phải giữ ý nghĩa:** ID, đơn vị tiền, thời điểm, nullable, enum và giá trị mặc định phải có quy tắc. Không âm thầm “sửa” dữ liệu không hợp lệ.
- **Tương thích API, tiến hóa miền và migration lưu trữ là ba mối quan tâm khác nhau.** Một thay đổi nội bộ không nên tự động trở thành thay đổi hợp đồng public.
- **DOP cân bằng dễ hiểu và hiệu năng:** giữ dạng trao đổi ổn định, dùng dạng nội bộ phù hợp cho xử lý theo lô, cache locality, ECS hoặc SIMD nếu đã xác minh lợi ích thực tế.

**Câu hỏi chốt:** Với mỗi trường dữ liệu, bạn có nói được **ai được phép gửi, ai quyết định ý nghĩa, ai có quyền cập nhật, nó được mã hóa khi lưu như thế nào, và phần nào có thể thay đổi mà không làm hỏng API bên ngoài** hay không?
