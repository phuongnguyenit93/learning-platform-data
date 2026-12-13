# Tách định nghĩa cấu trúc khỏi kiểm tra dữ liệu đầu vào

Trong **DATA_ORIENTED_PROGRAMMING**, dữ liệu được xem là một hợp đồng có thể đọc, kiểm tra và truyền qua các phép biến đổi độc lập. Hai việc thường bị trộn lẫn là **định nghĩa dữ liệu cần có cấu trúc gì** và **kiểm tra một giá trị thực tế có tuân theo hợp đồng đó hay không**. Chúng liên quan chặt chẽ nhưng không thay thế nhau.

Bài học thuộc chương **Hợp đồng dữ liệu**. Ta sẽ mô hình hóa kiểu dữ liệu, kiểm tra đầu vào ở ranh giới hệ thống, trả lỗi có cấu trúc và giữ phần xử lý nghiệp vụ tách khỏi I/O. Cách phân chia này giúp giảm trạng thái biến đổi, làm rõ đầu vào/đầu ra và tạo nền tảng để cân nhắc tính cục bộ bộ nhớ, xử lý theo lô, ECS hay SIMD khi có yêu cầu hiệu năng thực tế.

## 1. Phân biệt ba trách nhiệm

Giả sử API nhận một yêu cầu đặt hàng. Client gửi JSON; hệ thống phải xác định yêu cầu có đúng cấu trúc không, có thỏa điều kiện đơn hàng không, và cuối cùng có thể đặt mua sản phẩm hay không. Ba câu hỏi đó thuộc các trách nhiệm khác nhau.

| Trách nhiệm | Câu hỏi | Ví dụ | Thời điểm |
| --- | --- | --- | --- |
| **Định nghĩa cấu trúc (contract/type/schema)** | Một yêu cầu hợp lệ gồm những trường nào, kiểu gì, ý nghĩa gì? | `customerId: string`, `items: OrderLine[]` | Khi thiết kế giao diện giữa các thành phần |
| **Giải mã và kiểm tra đầu vào (decode/validate)** | Giá trị `unknown` vừa nhận có đúng cấu trúc và ràng buộc đầu vào không? | JSON có `items` là mảng; `quantity` là số nguyên trong miền quy định | Tại biên HTTP, CSV, message queue, file, database |
| **Kiểm tra quy tắc nghiệp vụ** | Dữ liệu đã được giải mã có được phép sử dụng trong bối cảnh hiện tại không? | SKU còn được bán? khách hàng có quyền đặt? tồn kho có đủ? | Sau khi lấy đủ dữ liệu nghiệp vụ, trước thao tác gây tác dụng phụ |

Sau ba bước trên, một **phép biến đổi** có thể nhận dữ liệu đã được kiểm tra cùng các tham số cần thiết để tính kết quả mới. Cuối cùng, lớp điều phối chịu trách nhiệm lưu kết quả hoặc trả phản hồi. Không nên để một kiểu dữ liệu tự kết nối cơ sở dữ liệu hay một hàm tính toán tự đọc HTTP request.

```mermaid
flowchart LR
    A["JSON / CSV / message<br/>unknown"] --> B["Giải mã + kiểm tra<br/>ranh giới dữ liệu"]
    C["Định nghĩa hợp đồng<br/>OrderCommand"] -. quy định .-> B
    B -->|Lỗi cấu trúc| E["ValidationIssue[]"]
    B -->|Hợp lệ| F["OrderCommand"]
    F --> G["Kiểm tra quy tắc<br/>với snapshot nghiệp vụ"]
    G -->|Vi phạm| H["BusinessIssue[]"]
    G -->|Được phép| I["Biến đổi dữ liệu"]
    I --> J["Điều phối lưu / trả kết quả"]
```

**Điểm mấu chốt:** tên kiểu `OrderCommand` cho biết hệ thống *mong đợi* gì; chỉ có **quy trình giải mã/kiểm tra** mới đánh giá được một payload cụ thể có đáp ứng mong đợi ấy hay không. Hợp đồng còn phải nêu rõ những ràng buộc không thể biểu đạt chỉ bằng tên kiểu.

## 2. Vì sao khai báo kiểu không đủ để kiểm tra runtime?

Với TypeScript, ta có thể khai báo:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderCommand = Readonly<{
  customerId: string;
  items: readonly OrderLine[];
}>;
```

Khai báo trên giúp trình biên dịch phát hiện nhiều lỗi **trong phần mã đã được kiểm tra kiểu**. Tuy nhiên, nó không khẳng định rằng một chuỗi JSON từ mạng thực sự chứa các trường đó:

```ts
// Payload nhận từ bên ngoài:
const rawJson = '{"customerId":12,"items":[{"sku":"A-01","quantity":"2"}]}';
const payload: unknown = JSON.parse(rawJson);

// Ép kiểu sau đây chỉ thuyết phục TypeScript, KHÔNG kiểm tra dữ liệu:
const unsafeOrder = payload as OrderCommand;
```

`unsafeOrder` vẫn mang `customerId` là số và `quantity` là chuỗi ở runtime. Gọi phương thức chuỗi hoặc nhân số lượng mà không kiểm tra có thể gây lỗi hoặc chuyển kiểu ngầm, khiến sai lệch khó phát hiện. Tương tự, `readonly` của TypeScript giới hạn phép gán khi kiểm tra kiểu; nó không tự đóng băng đối tượng JavaScript.

Ngay cả khi `quantity` thực sự là `number`, giá trị vẫn có thể là `0`, số âm, số lẻ, `NaN`, `Infinity` hoặc vượt giới hạn số nguyên an toàn. Do đó, hợp đồng nên phân biệt:

- **Hình dạng:** tên trường, kiểu, thuộc tính bắt buộc và quan hệ giữa các cấu trúc.
- **Miền giá trị:** ví dụ `quantity` phải là số nguyên từ `1` đến `1000`; `sku` là chuỗi không trống sau khi cắt khoảng trắng và dài tối đa 32 ký tự.
- **Ngữ nghĩa:** `sku` là mã sản phẩm, `customerId` là định danh khách hàng; `items` có từ 1 đến 100 dòng.
- **Chính sách xử lý:** giữ nguyên thứ tự dòng, cắt khoảng trắng hai đầu mã, không âm thầm chuyển chuỗi `"2"` thành số `2`, trả lỗi có đường dẫn đến trường sai.

Phần lớn ngôn ngữ có hệ kiểu tĩnh cũng có khoảng cách tương tự giữa định nghĩa và dữ liệu ngoài. Một `data class` trong Kotlin, `record` trong Java hoặc `struct` trong Rust không làm JSON không tin cậy trở nên hợp lệ chỉ nhờ được khai báo. Việc giải mã, kiểm tra các bất biến và xử lý lỗi vẫn cần được thiết kế.

## 3. Thiết kế hợp đồng trước, xác định quy tắc kiểm tra sau

Ta dùng đơn hàng gồm `customerId` và danh sách dòng `{sku, quantity}`. Hợp đồng miền sau giải mã có các cam kết:

| Trường | Cấu trúc | Điều kiện chấp nhận và chuẩn hóa |
| --- | --- | --- |
| `customerId` | `string` bắt buộc | Cắt khoảng trắng hai đầu, còn 1–64 ký tự |
| `items` | Mảng dòng hàng bắt buộc | Có từ 1–100 dòng, giữ thứ tự đầu vào |
| `items[i].sku` | `string` bắt buộc | Cắt khoảng trắng hai đầu, còn 1–32 ký tự |
| `items[i].quantity` | `number` bắt buộc | Số nguyên an toàn từ 1–1000; không ép kiểu từ chuỗi |

Giới hạn trên là **quy tắc minh họa của ứng dụng**, không phải các con số cố định của lập trình hướng dữ liệu. Trong ứng dụng thật, chúng phải xuất phát từ yêu cầu nghiệp vụ và được công bố cùng hợp đồng.

Thống nhất chính sách cho ví dụ: **bỏ qua trường bổ sung** trong đối tượng JSON để cho phép một số mở rộng tương thích; từ chối nếu thiếu trường bắt buộc hoặc trường có giá trị sai. Không hỗ trợ tự động đổi tên trường hay thay đổi kiểu. Nếu môi trường cần kiểm soát schema nghiêm ngặt, bộ giải mã có thể bổ sung bước từ chối trường không biết. Hai chính sách có ưu nhược điểm riêng; cần chọn có chủ đích.

Một kết quả giải mã phải biểu diễn cả thành công lẫn lỗi dự kiến. Ta định nghĩa `Result` để bộ xử lý không phải đoán ý nghĩa của `null` hay dựa vào thông điệp ngoại lệ:

```ts
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type OrderCommand = Readonly<{
  customerId: string;
  items: readonly OrderLine[];
}>;

type ValidationCode =
  | "INVALID_TYPE"
  | "REQUIRED"
  | "OUT_OF_RANGE";

type ValidationIssue = Readonly<{
  path: string;
  code: ValidationCode;
  message: string;
}>;

type DecodeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: readonly ValidationIssue[] }>;
```

`OrderCommand` mô tả **dạng dữ liệu dùng bên trong**; `ValidationIssue` mô tả **lỗi tại biên**. Việc tách chúng giúp thay thông báo lỗi hoặc cách đọc HTTP mà không phải sửa phép biến đổi đơn hàng. `path` có thể là `$.items[2].quantity` để UI chỉ rõ trường cần sửa; `code` ổn định hơn chuỗi `message` khi tích hợp giữa các hệ thống.

## 4. Cài đặt bộ giải mã từ `unknown` sang hợp đồng

Bộ giải mã nhận `unknown`; kiểm tra kiểu trước khi truy cập trường; chuẩn hóa chuỗi; tạo **dữ liệu mới**; thu thập lỗi có cấu trúc. Mã bên dưới dùng TypeScript thuần, không phụ thuộc thư viện HTTP hay cơ sở dữ liệu. Các kiểu ở mục 3 là một phần của ví dụ này.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value)
  );
}

function decodeOrderCommand(raw: unknown): DecodeResult<OrderCommand> {
  if (!isRecord(raw)) {
    return {
      ok: false,
      issues: [{
        path: "$",
        code: "INVALID_TYPE",
        message: "Yêu cầu phải là một đối tượng",
      }],
    };
  }

  const issues: ValidationIssue[] = [];
  const addIssue = (
    path: string,
    code: ValidationCode,
    message: string
  ): void => {
    issues.push({ path, code, message });
  };

  let customerId: string | undefined;
  if (typeof raw.customerId !== "string") {
    addIssue("$.customerId", "REQUIRED", "Cần mã khách hàng dạng chuỗi");
  } else {
    const normalized = raw.customerId.trim();
    if (normalized.length < 1 || normalized.length > 64) {
      addIssue(
        "$.customerId",
        "OUT_OF_RANGE",
        "Mã khách hàng phải dài 1–64 ký tự"
      );
    } else {
      customerId = normalized;
    }
  }

  const items: OrderLine[] = [];
  if (!Array.isArray(raw.items)) {
    addIssue("$.items", "INVALID_TYPE", "items phải là một mảng");
  } else if (raw.items.length < 1 || raw.items.length > 100) {
    addIssue("$.items", "OUT_OF_RANGE", "Cần từ 1 đến 100 dòng hàng");
  } else {
    for (const [index, rawItem] of raw.items.entries()) {
      const path = `$.items[${index}]`;
      if (!isRecord(rawItem)) {
        addIssue(path, "INVALID_TYPE", "Dòng hàng phải là đối tượng");
        continue;
      }

      let sku: string | undefined;
      if (typeof rawItem.sku !== "string") {
        addIssue(`${path}.sku`, "REQUIRED", "SKU phải là chuỗi");
      } else {
        const normalized = rawItem.sku.trim();
        if (normalized.length < 1 || normalized.length > 32) {
          addIssue(
            `${path}.sku`,
            "OUT_OF_RANGE",
            "SKU phải dài 1–32 ký tự"
          );
        } else {
          sku = normalized;
        }
      }

      const quantity = rawItem.quantity;
      if (
        typeof quantity !== "number" ||
        !Number.isSafeInteger(quantity) ||
        quantity < 1 ||
        quantity > 1000
      ) {
        addIssue(
          `${path}.quantity`,
          "OUT_OF_RANGE",
          "Số lượng phải là số nguyên từ 1 đến 1000"
        );
      } else if (sku !== undefined) {
        items.push({ sku, quantity });
      }
    }
  }

  if (issues.length > 0 || customerId === undefined) {
    return { ok: false, issues };
  }

  return {
    ok: true,
    value: { customerId, items },
  };
}
```

Thiết kế này có một số đặc điểm quan trọng:

1. **Không tin dữ liệu từ bên ngoài:** `isRecord` loại `null` và mảng trước khi đọc trường; mọi giá trị trường xuất phát từ `unknown`.
2. **Không ép kiểu ngầm:** `quantity: "2"` bị từ chối; nếu sản phẩm cần cho phép chuỗi số, phải định nghĩa riêng quy tắc chuyển đổi, ví dụ cách xử lý `"02"`, `"2.0"` và khoảng trắng.
3. **Có giới hạn kích thước:** từ chối mảng hơn 100 phần tử trước khi duyệt từng dòng, tránh xử lý không cần thiết một yêu cầu vượt giới hạn hợp đồng. Hạn mức kích thước body tổng thể vẫn nên được thực thi ở biên giao thức.
4. **Lỗi có cấu trúc:** có thể trả nhiều lỗi cho các dòng trong một yêu cầu; vì dữ liệu đầu vào bị giới hạn, số lỗi cũng có giới hạn theo cấu trúc đã chọn.
5. **Không làm thay đổi payload:** kết quả thành công được tạo từ các trường đã đọc và chuẩn hóa. `readonly` ở đây là cam kết của kiểu tĩnh; nếu cần bất biến runtime tuyệt đối, phải thêm cơ chế bảo vệ quyền sở hữu hoặc đóng băng đối tượng.

### Thử bằng các giá trị cụ thể

```ts
const good = decodeOrderCommand({
  customerId: "  C-104 ",
  items: [
    { sku: " A-01 ", quantity: 2 },
    { sku: "B-09", quantity: 1 },
  ],
});

if (good.ok) {
  console.log(good.value);
  // {
  //   customerId: "C-104",
  //   items: [
  //     { sku: "A-01", quantity: 2 },
  //     { sku: "B-09", quantity: 1 }
  //   ]
  // }
}

const bad = decodeOrderCommand({
  customerId: 104,
  items: [{ sku: "A-01", quantity: "2" }],
});

if (!bad.ok) {
  console.log(bad.issues.map((issue) => issue.path));
  // ["$.customerId", "$.items[0].quantity"]
}
```

Trong nhánh `good.ok`, TypeScript biết `good.value` có kiểu `OrderCommand`. Trong nhánh lỗi, code gọi chỉ có `issues` để tạo thông báo; nó không nhận một đơn hàng nửa hợp lệ. Tính chất **hoặc toàn bộ thành công, hoặc lỗi rõ ràng** làm ranh giới giữa dữ liệu chưa tin cậy và dữ liệu nội bộ dễ duy trì.

## 5. Không trộn kiểm tra đầu vào với quy tắc nghiệp vụ

Một SKU có chuỗi hợp lệ vẫn có thể **không tồn tại** trong danh mục hiện tại. Đây là kiểm tra **ngữ nghĩa phụ thuộc ngữ cảnh**, khác với việc trường `sku` có phải chuỗi hợp lệ hay không.

Giả sử lớp điều phối đã lấy một bản chụp danh mục sản phẩm. Ta đưa các SKU được bán vào một phép kiểm tra riêng:

```ts
type BusinessIssue = Readonly<{
  code: "UNKNOWN_SKU";
  sku: string;
}>;

function checkAllowedSkus(
  order: OrderCommand,
  activeSkus: ReadonlySet<string>
): readonly BusinessIssue[] {
  return order.items
    .filter((item) => !activeSkus.has(item.sku))
    .map((item) => ({ code: "UNKNOWN_SKU" as const, sku: item.sku }));
}

const decoded = decodeOrderCommand({
  customerId: "C-104",
  items: [{ sku: "A-01", quantity: 2 }],
});

if (decoded.ok) {
  const issues = checkAllowedSkus(
    decoded.value,
    new Set(["B-09"])
  );
  console.log(issues); // [{ code: "UNKNOWN_SKU", sku: "A-01" }]
}
```

`checkAllowedSkus` là một **phép kiểm tra thuần** đối với dữ liệu và tập SKU được truyền vào. Nó không tự truy cập cơ sở dữ liệu; đầu vào được lấy và quản lý ở bên ngoài. Nhờ đó, cùng một tập dữ liệu và cùng snapshot tạo ra cùng kết quả, thuận lợi cho kiểm thử.

Trong ứng dụng thực, một SKU có thể đổi trạng thái giữa lúc kiểm tra và lúc ghi đơn. Phép kiểm tra thuần **không tự bảo đảm nhất quán giao dịch**. Lớp điều phối và tầng lưu trữ phải quyết định cách khóa, kiểm tra phiên bản hay áp dụng giao dịch phù hợp.

Không nên nhồi mọi điều kiện vào `decodeOrderCommand` để rồi bộ giải mã vừa đọc JSON, vừa tải danh mục, vừa xác thực người dùng, vừa tính tiền. Làm như vậy khiến hàm phụ thuộc hạ tầng, khó dùng lại trong xử lý theo lô và khó kiểm thử đầu vào riêng biệt.

## 6. Đặt từng trách nhiệm vào ranh giới mô-đun

Một cách tổ chức nhỏ và dễ đọc là:

| Mô-đun | Chứa | Không chịu trách nhiệm |
| --- | --- | --- |
| `order-contract.ts` | Kiểu `OrderCommand`, `OrderLine`, `ValidationIssue`, `DecodeResult`; tài liệu bất biến | Đọc HTTP, truy vấn cơ sở dữ liệu |
| `order-decoder.ts` | `decodeOrderCommand(raw: unknown)`, các hàm kiểm tra và chuẩn hóa dữ liệu ngoài | Tìm SKU từ danh mục hay ghi đơn |
| `order-rules.ts` | `checkAllowedSkus` và quy tắc cần dữ liệu miền đã cung cấp | Tự lấy snapshot hoặc gọi dịch vụ ngoài |
| `order-service.ts` | Điều phối kiểm tra, truy vấn snapshot, biến đổi và lưu với chính sách giao dịch | Trộn toàn bộ logic giải mã vào controller |
| `http-adapter.ts` | Nhận body, ánh xạ lỗi sang mã HTTP và phản hồi | Tính thành tiền từ từng dòng JSON thô |

Đây là **ranh giới trách nhiệm**, không yêu cầu một file cho mỗi hàm hay bắt buộc có năm lớp riêng trong mọi ứng dụng. Với chương trình nhỏ, các hàm có thể cùng một file nhưng vẫn có chữ ký và quan hệ phụ thuộc rõ ràng.

Ví dụ luồng điều phối dạng *mã giả* (các cổng `catalogRepository`, `orderRepository`, `priceOrder` được ứng dụng cung cấp):

```ts
async function submitOrder(rawBody: unknown, deps: Dependencies) {
  const decoded = decodeOrderCommand(rawBody);
  if (!decoded.ok) {
    return { status: 400, body: { issues: decoded.issues } };
  }

  const catalog = await deps.catalogRepository.loadSnapshot();
  const businessIssues = checkAllowedSkus(
    decoded.value,
    catalog.activeSkus
  );
  if (businessIssues.length > 0) {
    return { status: 422, body: { issues: businessIssues } };
  }

  const priced = priceOrder(decoded.value, catalog);
  await deps.orderRepository.save(priced);
  return { status: 201, body: priced };
}
```

Mã giả lược bớt xác thực, phân quyền, xử lý lỗi I/O, tính idempotency và giao dịch lưu trữ để minh họa vị trí các bước. Trong ứng dụng vận hành, từng tác vụ này phải có hợp đồng riêng. Cần phân biệt **lỗi dữ liệu từ client** với **lỗi hạ tầng** (timeout, không tải được danh mục) thay vì trả cùng một thông báo.

## 7. Định nghĩa cấu trúc và validation có thể được liên kết thế nào?

Việc viết kiểu và bộ giải mã bằng tay giúp hiểu rõ trách nhiệm, nhưng với hàng chục hợp đồng, **hai nguồn định nghĩa riêng biệt** có nguy cơ bị lệch: đổi `quantity` thành `units` trong kiểu mà quên sửa decoder, hoặc cập nhật giới hạn đầu vào nhưng bỏ sót tài liệu API.

Có một số hướng tổ chức:

| Cách tiếp cận | Ưu điểm | Điều cần xem xét |
| --- | --- | --- |
| Viết kiểu và hàm decode thủ công | Dễ kiểm soát từng điều kiện, không cần phụ thuộc bổ sung | Phải kiểm tra đồng bộ giữa kiểu, runtime và tài liệu |
| Khai báo schema runtime rồi suy ra kiểu tĩnh | Một chỗ xác định nhiều quy tắc đầu vào; có thể tái dùng parser | Phải hiểu trường nào được chuẩn hóa, thứ tự bước và kiểu đầu ra sau biến đổi |
| Định nghĩa hợp đồng độc lập bằng JSON Schema/OpenAPI rồi sinh mã ở biên | Có ích khi nhiều ngôn ngữ/dịch vụ cần cùng một hợp đồng | Không tự thể hiện toàn bộ quy tắc nghiệp vụ hay bảo đảm mọi runtime đều đã validate |
| Dùng kiểu miền và factory/constructor được kiểm soát | Hữu ích khi muốn mọi instance nội bộ thỏa bất biến | Cần thiết kế quyền sở hữu và đường tạo đối tượng; vẫn phải giải mã dữ liệu ngoài |

Nếu sử dụng công cụ như Zod, Valibot hay thư viện kiểm tra schema khác, nguyên tắc vẫn giữ nguyên: **giá trị đầu vào là không tin cậy trước khi parse**, và giá trị sau parse chỉ được xem là hợp lệ theo đúng những điều kiện schema đã thực sự kiểm tra. Schema có thể cung cấp `default`, `coerce` hay `transform`; hãy công bố chính sách ấy vì nó thay đổi dữ liệu, có thể che giấu lỗi do client gửi sai kiểu.

Với hợp đồng xuất qua mạng, cần quản lý **phiên bản và khả năng tương thích**. Chẳng hạn, thay `quantity` từ số sang chuỗi trong phiên bản mới không được xem là thay đổi nội bộ đơn thuần. Bộ giải mã ở biên phải biết chấp nhận các phiên bản nào, chuyển đổi ra mô hình miền chung ra sao hoặc trả lỗi phiên bản không được hỗ trợ.

## 8. Kiểm thử theo từng ranh giới

Việc tách định nghĩa khỏi kiểm tra đầu vào tạo ra hai nhóm kiểm thử rõ ràng:

1. **Kiểm thử decoder:** từ các giá trị `unknown` cụ thể, xác minh kết quả `ok` hoặc `issues`, đường dẫn lỗi và dữ liệu đã chuẩn hóa.
2. **Kiểm thử nghiệp vụ:** chỉ cung cấp `OrderCommand` và các snapshot đã được tạo trong test; xác minh quy tắc SKU, tính tiền, bất biến đầu ra mà không cần mock JSON parser hay HTTP.

Các tình huống tối thiểu cho `decodeOrderCommand`:

| Đầu vào | Mong đợi |
| --- | --- |
| Đối tượng có đủ trường hợp lệ | `ok: true`; chuẩn hóa khoảng trắng; giữ thứ tự dòng |
| `null`, chuỗi, mảng thay cho object gốc | `INVALID_TYPE` tại `$` |
| Thiếu `customerId` hoặc truyền số | `REQUIRED` tại `$.customerId` |
| `customerId: "  "` hoặc hơn 64 ký tự | `OUT_OF_RANGE` tại `$.customerId` |
| `items: []` hoặc hơn 100 dòng | `OUT_OF_RANGE` tại `$.items` |
| `items` không phải mảng | `INVALID_TYPE` tại `$.items` |
| Một dòng là `null` hoặc `"abc"` | `INVALID_TYPE` tại vị trí dòng đó |
| SKU rỗng sau `trim` hoặc dài hơn 32 ký tự | `OUT_OF_RANGE` tại `$.items[i].sku` |
| Số lượng `"2"`, `0`, `-1`, `2.5`, `NaN`, `Infinity` | `OUT_OF_RANGE` tại `$.items[i].quantity` |
| SKU có dạng đúng nhưng không có trong snapshot danh mục | Decoder thành công; `checkAllowedSkus` trả `UNKNOWN_SKU` |
| Có trường bổ sung trong JSON | Decoder hiện tại bỏ qua trường bổ sung theo chính sách đã công bố |

Đừng chỉ kiểm thử lỗi: kiểm tra tính chất **thành công kéo theo hậu điều kiện** — mọi `items[i].quantity` nằm trong miền đã nêu, `sku` và `customerId` được chuẩn hóa, không có dòng hàng nào bị bỏ khi kết quả `ok: true`. Đồng thời, dữ liệu gốc không được sửa trong lúc giải mã.

Nếu trong ứng dụng có factory kiểm soát kiểu miền, hãy kiểm thử rằng **mọi con đường tạo đối tượng** đều duy trì bất biến, không chỉ trường hợp đi qua HTTP. Thêm kiểm thử tích hợp cho phiên bản schema, lỗi adapter và giao dịch lưu trữ khi thay đổi các phần đó.

## 9. Hiệu năng: phân tách rõ để tối ưu đúng chỗ

Validation có chi phí: duyệt các trường, tạo dữ liệu chuẩn hóa, cấp phát danh sách lỗi. Tuy nhiên, bỏ qua validation chỉ để tăng tốc sẽ chuyển rủi ro sang các bước xử lý sâu hơn, nơi lỗi khó truy vết và có thể làm sai dữ liệu đã lưu.

Trong một hệ thống xử lý hàng triệu bản ghi, cách tiếp cận hợp lý là **kiểm tra ở biên theo hợp đồng**, sau đó cho các bước xử lý nóng hoạt động trên dữ liệu đã được xác thực. Khi tối ưu, có thể cân nhắc:

- **Xử lý theo lô:** giải mã một lô có giới hạn, phân loại thành bản ghi hợp lệ/lỗi rồi đưa bản ghi hợp lệ vào bước xử lý tiếp theo; vẫn giữ được đường dẫn lỗi và vị trí nguồn.
- **Bố trí bộ nhớ và tính cục bộ:** đối với bước chỉ quét `quantity`, có thể chuyển dữ liệu đã kiểm tra sang mảng số liên tiếp (*structure of arrays*) thay vì duyệt toàn bộ đối tượng `{sku, quantity}` (*array of structures*). Việc chuyển đổi có chi phí, cần đo.
- **SIMD:** nếu các phép toán số trên dữ liệu đồng nhất là nút thắt, biểu diễn dạng cột có thể giúp vector hóa; khâu đọc JSON và tạo lỗi theo từng bản ghi không mặc nhiên hưởng lợi như vậy.
- **ECS:** nguyên tắc kiểm tra ở biên cũng áp dụng cho dữ liệu thành phần (*component*) nhập từ tệp hoặc mạng. Các hệ thống quét dữ liệu đồng nhất có thể dùng bố trí tối ưu, trong khi hợp đồng và việc giải mã vẫn là trách nhiệm rõ ràng.

Đo thông lượng, độ trễ, bộ nhớ cấp phát và tỷ lệ dữ liệu lỗi bằng tải đại diện trước khi thay đổi thiết kế. Tối ưu hóa bên trong không nên âm thầm thay đổi hợp đồng: ví dụ chuyển sang `Int32Array` có miền số và quy tắc tràn khác `number` của JavaScript; phải kiểm chứng tính tương đương kết quả.

## 10. Các lỗi thiết kế thường gặp

- **Nhầm ép kiểu với kiểm tra:** `payload as OrderCommand` không xác thực bất kỳ byte nào ở runtime; đầu vào ngoài phải được giải mã từ `unknown`.
- **Chỉ kiểm tra kiểu nguyên thủy:** `typeof quantity === "number"` chưa loại `NaN`, `Infinity`, số lẻ hoặc giá trị ngoài miền nghiệp vụ.
- **Nhồi kiểm tra mọi thứ vào một nơi:** decoder vừa truy vấn danh mục vừa ghi DB trở thành một tác vụ khó tái sử dụng; kiểm tra nghiệp vụ cần snapshot nên đứng ở bước riêng.
- **Âm thầm sửa lỗi client:** tự chuyển `"2"` thành `2` mà không có hợp đồng có thể che giấu thay đổi schema hoặc lỗi phía gọi.
- **Trả chuỗi lỗi duy nhất:** `"Invalid input"` khó dùng để đặt thông báo đúng trường và khó kiểm thử; nên trả mã cùng đường dẫn lỗi nhất quán.
- **Bỏ qua chính sách trường dư và phiên bản:** khi bên gửi thêm/đổi trường, hành vi nhận dữ liệu trở nên khó dự đoán nếu không công bố chấp nhận hay từ chối.
- **Tin rằng `readonly` bảo đảm bất biến runtime:** đối tượng JavaScript vẫn có thể bị sửa ngoài giao diện kiểu; khi cần cần có chiến lược quyền sở hữu, bản sao hoặc đóng băng.
- **Tối ưu bằng cách bỏ bớt ràng buộc:** hiệu năng phải được đo và tối ưu cục bộ sau khi bất biến được bảo đảm.

## 11. Bài tập vận dụng

Một dịch vụ nhận dữ liệu đo nhiệt độ từ thiết bị:

```json
{
  "deviceId": " sensor-17 ",
  "samples": [
    { "timestampMs": 1732000000000, "celsius": 22.5 },
    { "timestampMs": 1732000001000, "celsius": 22.8 }
  ]
}
```

Hãy thiết kế **hợp đồng nội bộ** và **bộ giải mã dữ liệu ngoài** tách biệt:

1. Khai báo cấu trúc `TemperatureBatch` và `Sample`, nêu đơn vị thời gian, nhiệt độ và các thuộc tính bắt buộc.
2. Viết `decodeTemperatureBatch(value: unknown)` trả `Result` có mã lỗi và `path`. Chọn quy tắc cho ID rỗng, số đo không hữu hạn, timestamp không nguyên và số mẫu vượt giới hạn. Nêu có chuẩn hóa dữ liệu hay không.
3. Thiết kế riêng `checkDevicePermission(batch, deviceSnapshot)` để kiểm tra thiết bị còn được phép gửi dữ liệu hay không; giải thích vì sao bước này không nằm trong decoder.
4. Liệt kê ít nhất sáu test gồm dữ liệu hợp lệ, dữ liệu sai hình dạng, giá trị ngoài miền, lỗi quyền truy cập và thay đổi phiên bản schema.
5. Giả sử mỗi lô chứa hàng trăm nghìn mẫu, đề xuất phép đo trước khi chuyển dữ liệu đã giải mã sang mảng cột để tính trung bình bằng batch/SIMD.

**Tự kiểm tra:** định nghĩa cấu trúc cho biết *dữ liệu được kỳ vọng trông thế nào*; bộ giải mã chứng minh *đầu vào này đáp ứng những điều kiện nào*; kiểm tra nghiệp vụ quyết định *giá trị hợp lệ có được sử dụng trong bối cảnh hiện tại không*. Các phép biến đổi chỉ nên nhận dữ liệu ở mức tin cậy phù hợp với hợp đồng của chúng.

**Ghi nhớ:** tách định nghĩa cấu trúc khỏi kiểm tra dữ liệu đầu vào làm rõ ranh giới tin cậy. Khi hợp đồng, decoder, quy tắc nghiệp vụ và phần điều phối có trách nhiệm riêng, ta có thể kiểm thử từng phần độc lập và tối ưu đường xử lý dữ liệu mà không đánh đổi tính đúng đắn.
