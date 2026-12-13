# Kiểm tra hợp đồng tại ranh giới hệ thống và tránh kiểm tra lặp thừa

Trong chương **Hợp đồng dữ liệu** của **Data-Oriented Programming (DOP)**, một hệ thống cần biết dữ liệu nào được chấp nhận, ý nghĩa của từng trường và điều kiện nào phải luôn đúng. Nhưng kiểm tra ở đâu và kiểm tra bao nhiêu lần cũng quan trọng. Nếu mọi hàm nội bộ đều tự xác thực lại cùng một cấu trúc, mã nguồn trở nên dài, tốn CPU và khó biết nơi nào chịu trách nhiệm cho hợp đồng. Nếu bỏ qua kiểm tra ở ranh giới, dữ liệu không hợp lệ có thể lan sâu vào chương trình và gây lỗi khó truy tìm.

Nguyên tắc thực hành là **kiểm tra dữ liệu khi nó đi qua ranh giới tin cậy, chuyển nó thành dạng nội bộ có hợp đồng rõ ràng, rồi dùng dạng đã xác thực xuyên suốt các bước xử lý nội bộ**. Khi dữ liệu đi ra một hệ thống khác, được đọc lại từ nguồn có thể thay đổi, hoặc có thể bị sửa sau khi xác thực, cần đánh giá lại hợp đồng tại ranh giới mới.

Điều này phù hợp với mục tiêu DOP: tách dữ liệu khỏi xử lý, biểu diễn hợp đồng rõ ràng và hạn chế trạng thái biến đổi. Nó cũng hỗ trợ DOD vì chi phí kiểm tra được đặt ở điểm có ý nghĩa, thay vì lặp đi lặp lại trong vòng lặp nóng hoặc trên từng bước xử lý một cách máy móc.

## 1. Hợp đồng dữ liệu và ranh giới tin cậy

**Hợp đồng dữ liệu** mô tả những gì một thành phần chấp nhận và cam kết cung cấp. Một hợp đồng thường xác định:

- **Cấu trúc:** tên trường, kiểu, trường bắt buộc hay tùy chọn, cấu trúc lồng nhau.
- **Miền giá trị:** giới hạn số, độ dài chuỗi, tập giá trị cho phép, định dạng.
- **Ngữ nghĩa:** đơn vị đo, múi giờ, ý nghĩa của giá trị thiếu, quy tắc làm tròn.
- **Bất biến:** điều kiện phải luôn đúng, ví dụ số lượng lớn hơn 0 hoặc mã định danh không rỗng.
- **Phiên bản và khả năng tương thích:** cách xử lý khi schema được mở rộng hoặc thay đổi.
- **Lỗi:** cách báo dữ liệu sai và cách người gọi phải phản ứng.

**Ranh giới tin cậy** (trust boundary) là nơi dữ liệu đi từ một nguồn mà thành phần hiện tại không thể mặc nhiên tin cậy sang phần xử lý của nó. Những ví dụ phổ biến:

| Ranh giới | Dữ liệu cần kiểm tra | Lý do |
|---|---|---|
| HTTP/API ingress | JSON, query, header, tham số route | Người gọi có thể gửi dữ liệu sai kiểu, thiếu trường hoặc cố tình tạo tải lớn |
| Message queue/event bus | Payload sự kiện | Producer có thể khác phiên bản, lỗi hoặc gửi trùng |
| File/import | CSV, JSON, file nhị phân | Nội dung có thể bị sửa, cắt cụt hoặc không đúng định dạng |
| Plugin/SDK/FFI | Giá trị từ thư viện hoặc tiến trình khác | Ranh giới kiểu và runtime không được TypeScript bảo đảm |
| Database read | Bản ghi cũ hoặc dữ liệu do nhiều phiên bản ứng dụng ghi | Có thể tồn tại schema cũ, dữ liệu lỗi hoặc giá trị ngoài giả định hiện tại |
| RPC/service-to-service | Request và response từ dịch vụ khác | Dịch vụ có thể triển khai, phát hành và nâng cấp độc lập |

Một hàm nội bộ nhận dữ liệu đã được xác thực từ một bước trước, nằm trong cùng phạm vi sở hữu và không bị sửa, thường **không cần lặp lại toàn bộ kiểm tra cấu trúc**. Tuy nhiên, nếu hàm đó nhận dữ liệu từ một ranh giới mới, hoặc dữ liệu có thể bị thay đổi bởi tác nhân khác, việc xác thực lại có lý do rõ ràng.

## 2. Phân biệt parse, validate, normalize và xử lý nghiệp vụ

Các thao tác này thường đi cùng nhau nhưng có mục tiêu khác nhau:

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| **Parse (phân tích cú pháp)** | Dữ liệu có thể được đọc thành cấu trúc không? | Chuyển chuỗi JSON thành giá trị JavaScript |
| **Validate (xác thực)** | Giá trị có đúng hợp đồng không? | quantity là số nguyên dương; currency thuộc tập cho phép |
| **Normalize (chuẩn hóa)** | Có thể chuyển nhiều cách biểu diễn hợp lệ về một dạng thống nhất không? | Cắt khoảng trắng mã SKU, chuẩn hóa đơn vị hoặc timestamp |
| **Business rule (quy tắc nghiệp vụ)** | Dữ liệu hợp lệ về cấu trúc có được phép thực hiện hành động này không? | Khách hàng có đủ hạn mức để đặt đơn? |
| **Authorization (phân quyền)** | Người gọi có quyền thực hiện hành động trên tài nguyên này không? | Người dùng có quyền đọc đơn hàng cụ thể? |

Ví dụ, một chuỗi JSON có thể parse thành object. Nhưng điều đó không chứng minh quantity hợp lệ, và kể cả khi quantity hợp lệ thì chưa chắc khách hàng được phép mua sản phẩm. **Kiểm tra schema không thay thế quy tắc nghiệp vụ hoặc phân quyền.**

Một luồng thường gặp:

```mermaid
flowchart TD
    A["Dữ liệu không tin cậy"] --> B["Parse"]
    B --> C{"Đúng cấu trúc?"}
    C -->|"Không"| X["Trả lỗi dữ liệu"]
    C -->|"Có"| D["Validate miền giá trị và bất biến"]
    D --> E{"Hợp đồng hợp lệ?"}
    E -->|"Không"| X
    E -->|"Có"| F["Normalize / tạo kiểu nội bộ"]
    F --> G["Quy tắc nghiệp vụ và phân quyền"]
    G --> H["Logic xử lý nội bộ"]
```

Không phải mọi hệ thống đều cần các bước riêng biệt hoặc theo đúng tên gọi này. Một schema parser có thể parse, validate và normalize trong cùng một hàm. Điều quan trọng là biết **điều kiện nào đã được kiểm tra và kết quả nào được bảo đảm**.

## 3. Vì sao không nên lặp lại cùng một kiểm tra ở mọi hàm?

Giả sử một request đặt hàng được xác thực tại API ingress. Sau đó nó đi qua các bước tính giá, áp dụng khuyến mãi, tính thuế và tạo hóa đơn. Nếu cả bốn hàm đều tự kiểm tra lại rằng quantity là số nguyên dương, mã sẽ có các vấn đề:

1. **Lặp logic:** cùng một quy tắc có nhiều bản triển khai; khi hợp đồng đổi, có nơi cập nhật và nơi bị bỏ sót.
2. **Tăng chi phí:** duyệt lại danh sách, kiểm tra chuỗi, parse ngày hoặc kiểm tra cấu trúc lồng nhau nhiều lần có thể tốn đáng kể trên tập dữ liệu lớn.
3. **Mờ trách nhiệm:** người đọc khó biết hàm nào chịu trách nhiệm từ chối dữ liệu sai và hàm nào được phép giả định dữ liệu hợp lệ.
4. **Khó kiểm thử:** test từng hàm phải chuẩn bị lại toàn bộ dữ liệu hợp lệ theo cách trùng lặp, thay vì tập trung vào phép tính của hàm.
5. **Không giải quyết đúng rủi ro:** kiểm tra lại một object mutable không bảo đảm nó không bị sửa ngay sau lần kiểm tra đó.

Ví dụ về kiểm tra lặp:

```ts
function calculateSubtotal(rawLines: unknown): number {
  if (!Array.isArray(rawLines)) {
    throw new Error("lines phải là mảng");
  }
  // Kiểm tra lại cấu trúc từng phần tử...
  // Sau đó mới tính subtotal.
  return 0;
}

function calculateTax(rawLines: unknown, taxRate: number): number {
  if (!Array.isArray(rawLines)) {
    throw new Error("lines phải là mảng");
  }
  // Lặp lại cùng kiểm tra phần tử...
  // Sau đó mới tính thuế.
  return 0;
}
```

Hai hàm đều nhận unknown, nghĩa là chúng chưa thể dựa vào một hợp đồng nội bộ. Cách thiết kế tốt hơn là tạo **một điểm xác thực ở ranh giới**, trả về một kiểu dữ liệu chỉ được tạo sau khi kiểm tra thành công. Các bước sau nhận kiểu đó.

## 4. Xác thực một lần và tạo kiểu dữ liệu nội bộ đã xác thực

TypeScript kiểm tra kiểu khi biên dịch, nhưng dữ liệu từ JSON, HTTP, file hoặc database thường đi vào dưới dạng unknown. Khai báo một biến là Order không tự kiểm tra nội dung runtime. Ta cần parser hoặc schema validator để biến dữ liệu chưa tin cậy thành giá trị có hợp đồng.

Ví dụ dưới đây dùng TypeScript thuần để thể hiện ý tưởng; thư viện schema runtime cũng có thể thực hiện vai trò tương tự.

```ts
type ValidationIssue = Readonly<{
  path: string;
  code: string;
  message: string;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issues: ReadonlyArray<ValidationIssue> }>;

type Currency = "VND" | "USD";
type OrderId = string & { readonly __brand: "OrderId" };

type OrderItem = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type ValidatedOrder = Readonly<{
  id: OrderId;
  currency: Currency;
  items: ReadonlyArray<OrderItem>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseOrder(input: unknown): ValidationResult<ValidatedOrder> {
  const issues: ValidationIssue[] = [];
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "OBJECT_REQUIRED",
        message: "Đơn hàng phải là object" }],
    };
  }

  const rawId = input.id;
  const rawCurrency = input.currency;
  const rawItems = input.items;

  const id = typeof rawId === "string" ? rawId.trim() : "";
  if (id.length === 0 || id.length > 64) {
    issues.push({
      path: "id",
      code: "INVALID_ID",
      message: "ID phải có từ 1 đến 64 ký tự",
    });
  }

  const currencyIsValid =
    rawCurrency === "VND" || rawCurrency === "USD";
  if (!currencyIsValid) {
    issues.push({
      path: "currency",
      code: "INVALID_CURRENCY",
      message: "Tiền tệ chỉ chấp nhận VND hoặc USD",
    });
  }

  const items: OrderItem[] = [];
  if (!Array.isArray(rawItems) || rawItems.length === 0 ||
      rawItems.length > 100) {
    issues.push({
      path: "items",
      code: "INVALID_ITEMS",
      message: "Đơn hàng phải có từ 1 đến 100 dòng",
    });
  } else {
    for (let index = 0; index < rawItems.length; index++) {
      const rawItem = rawItems[index];
      const path = "items[" + index + "]";
      if (!isRecord(rawItem)) {
        issues.push({
          path,
          code: "OBJECT_REQUIRED",
          message: "Dòng hàng phải là object",
        });
        continue;
      }

      const sku = typeof rawItem.sku === "string"
        ? rawItem.sku.trim()
        : "";
      const quantity = rawItem.quantity;
      const unitPriceMinor = rawItem.unitPriceMinor;
      let itemValid = true;

      if (sku.length === 0 || sku.length > 40) {
        issues.push({
          path: path + ".sku",
          code: "INVALID_SKU",
          message: "SKU phải có từ 1 đến 40 ký tự",
        });
        itemValid = false;
      }
      if (typeof quantity !== "number" ||
          !Number.isSafeInteger(quantity) || quantity < 1 ||
          quantity > 10_000) {
        issues.push({
          path: path + ".quantity",
          code: "INVALID_QUANTITY",
          message: "Số lượng phải là số nguyên từ 1 đến 10.000",
        });
        itemValid = false;
      }
      if (typeof unitPriceMinor !== "number" ||
          !Number.isSafeInteger(unitPriceMinor) ||
          unitPriceMinor < 0) {
        issues.push({
          path: path + ".unitPriceMinor",
          code: "INVALID_PRICE",
          message: "Đơn giá phải là số nguyên không âm an toàn",
        });
        itemValid = false;
      }

      if (itemValid) {
        items.push({
          sku,
          quantity: quantity as number,
          unitPriceMinor: unitPriceMinor as number,
        });
      }
    }
  }

  if (issues.length > 0) {
    return { ok: false, issues };
  }

  // Chỉ tạo branded value sau khi mọi điều kiện đã được kiểm tra.
  return {
    ok: true,
    value: {
      id: id as OrderId,
      currency: rawCurrency as Currency,
      items,
    },
  };
}
```

ValidatedOrder là kiểu nội bộ được parser tạo ra sau khi kiểm tra. Parser **tạo object mới** từ các trường đã chuẩn hóa, không trả lại nguyên object chưa tin cậy. Điều này tránh việc caller giữ một tham chiếu khác rồi sửa dữ liệu gốc sau khi kiểm tra.

Một số chi tiết quan trọng:

- Tham số đầu vào là unknown, vì dữ liệu runtime chưa được chứng minh kiểu.
- Parser kiểm tra cả cấu trúc lẫn miền giá trị, giới hạn số dòng và độ dài chuỗi.
- Lỗi chứa path và code để caller có thể hiển thị hoặc ghi nhận có cấu trúc.
- OrderId dùng branded type để phân biệt ID đã qua parser với chuỗi bất kỳ trong mã nội bộ.
- Readonly giúp TypeScript hạn chế ghi qua tham chiếu được khai báo, nhưng không đóng băng object ở runtime.

**Lưu ý kỹ thuật:** branded type chỉ là kỹ thuật ở thời điểm biên dịch; nó không bảo vệ dữ liệu trước mã JavaScript, ép kiểu hoặc thao tác không an toàn. Chỉ parser/constructor được tin cậy mới nên tạo giá trị mang brand. Với dự án thực tế, có thể dùng thư viện schema runtime để giảm mã parser thủ công, nhưng vẫn cần hiểu rõ giới hạn và đầu ra của schema đó.

## 5. Dùng kiểu đã xác thực trong các hàm nội bộ

Khi parseOrder thành công, các bước nội bộ có thể nhận ValidatedOrder thay vì unknown:

```ts
type OrderSummary = Readonly<{
  orderId: OrderId;
  lineCount: number;
  totalMinor: number;
}>;

function calculateOrderSummary(order: ValidatedOrder): OrderSummary {
  let totalMinor = 0;
  for (const item of order.items) {
    totalMinor += item.quantity * item.unitPriceMinor;
  }

  return {
    orderId: order.id,
    lineCount: order.items.length,
    totalMinor,
  };
}

function handleIncomingOrder(input: unknown) {
  const parsed = parseOrder(input);
  if (!parsed.ok) {
    return { accepted: false as const, issues: parsed.issues };
  }

  const summary = calculateOrderSummary(parsed.value);
  return { accepted: true as const, summary };
}
```

calculateOrderSummary không cần kiểm tra lại items có phải mảng hay quantity có phải số nguyên dương. Hợp đồng của nó là nhận ValidatedOrder. Trách nhiệm xác thực đã được thực hiện ở điểm chuyển từ dữ liệu không tin cậy sang dữ liệu nội bộ.

Trong mã sản phẩm, parser có thể còn phải kiểm tra tổng tiền không vượt giới hạn, số lượng tối đa theo chính sách và quan hệ giữa các trường. Khi đó, parser hoặc một bước xác thực miền nghiệp vụ tạo ra một kiểu kết quả tương ứng. **Không nên gắn nhãn “validated” nếu còn điều kiện thiết yếu chưa được kiểm tra.**

## 6. Kiểm tra một lần không có nghĩa tin dữ liệu mãi mãi

Quy tắc tránh kiểm tra lặp chỉ đúng khi các giả định sau được giữ:

1. Giá trị đã được xác thực bằng đúng phiên bản hợp đồng cần dùng.
2. Sau xác thực, dữ liệu không bị sửa theo cách phá vỡ bất biến.
3. Các hàm nội bộ nhận đúng kiểu và không có đường ép kiểu tùy tiện.
4. Dữ liệu chưa đi qua một ranh giới mới làm mất bảo đảm.
5. Ngữ cảnh nghiệp vụ cần thiết vẫn còn hiệu lực.

Nếu một trong các điều kiện trên không còn đúng, cần xác thực lại hoặc dùng cơ chế bảo vệ tương ứng.

Ví dụ, object mutable có thể bị sửa sau khi parser trả về. Dù ValidatedOrder dùng Readonly, mã JavaScript bên ngoài hoặc một tham chiếu mutable khác vẫn có thể thay đổi object ở runtime. Các cách giảm rủi ro:

- Parser tạo cấu trúc mới và chỉ giữ những trường được chấp nhận.
- Không đưa tham chiếu mutable nội bộ cho consumer không đáng tin.
- Dùng cấu trúc bất biến hoặc quy ước sở hữu rõ ràng.
- Nếu cần, đóng băng object ở runtime; lưu ý Object.freeze chỉ đóng băng nông nếu không xử lý đệ quy.
- Với typed array hoặc buffer dùng chung, xác định quyền ghi, vòng đời và cơ chế đồng bộ.

**Kiểm tra tại ranh giới** cũng không phải giấy phép bỏ qua ràng buộc ở database. Database constraints như NOT NULL, CHECK, khóa ngoại và unique index bảo vệ tính toàn vẹn khi có nhiều writer, tác vụ migration hoặc lỗi ứng dụng. Chúng là lớp bảo vệ độc lập tại ranh giới lưu trữ, không phải việc lặp lại vô nghĩa trong mọi hàm nội bộ.

## 7. Khi nào cần xác thực lại?

Không có quy tắc “chỉ kiểm tra một lần trong toàn bộ hệ thống”. Một ứng dụng có thể đi qua nhiều ranh giới tin cậy:

| Tình huống | Có cần kiểm tra lại? | Cách suy nghĩ |
|---|---|---|
| Nhiều hàm nội bộ nhận cùng object đã xác thực, không bị sửa | Thường không | Dùng kiểu nội bộ và giữ bất biến |
| Gửi dữ liệu qua message queue rồi consumer khác nhận | Có | Payload đã serialize; consumer là ranh giới mới |
| Ghi database rồi đọc lại sau thời gian dài | Thường có | Dữ liệu có thể do phiên bản khác ghi hoặc schema đã thay đổi |
| Nhận dữ liệu từ plugin hoặc script bên ngoài | Có | TypeScript không bảo đảm kiểu ở runtime |
| Dữ liệu bị cập nhật qua shared buffer | Cần kiểm tra/đồng bộ theo giao thức | Bảo đảm tính nhất quán và quyền sở hữu |
| Chuyển từ model nội bộ sang API response | Kiểm tra hợp đồng đầu ra nếu ranh giới yêu cầu | Tránh lộ trường nội bộ hoặc phát sai schema |
| Kiểm tra lại cùng một điều kiện trong từng hàm nhỏ, không có thay đổi trạng thái | Thường thừa | Chuyển trách nhiệm về parser hoặc constructor |

Một điểm tinh tế: **xác thực cấu trúc** và **kiểm tra quyền thực hiện hành động** có thời hạn khác nhau. Một ValidatedOrder có thể vẫn đúng schema sau 10 phút, nhưng người dùng có thể đã mất quyền đặt hàng hoặc giá sản phẩm đã thay đổi. Điều kiện nghiệp vụ theo thời điểm phải được đánh giá ở thời điểm thực hiện hành động, không thể dựa vào lần parse trước.

## 8. Tránh kiểm tra lặp nhưng vẫn bảo vệ tài nguyên

Validation có thể tốn CPU, nhưng một số giới hạn cũng là biện pháp bảo vệ hệ thống. Không nên bỏ các giới hạn này chỉ vì đã xác thực kiểu:

- **Kích thước request:** giới hạn số byte trước khi parse JSON.
- **Độ sâu lồng nhau:** giới hạn depth hoặc cấu trúc đệ quy để tránh tốn stack/bộ nhớ.
- **Số phần tử:** giới hạn kích thước array, số dòng import hoặc số component trong một batch.
- **Độ dài chuỗi:** tránh chuỗi khổng lồ gây tốn bộ nhớ hoặc logging quá mức.
- **Chi phí biểu thức:** tránh regex dễ bị ReDoS hoặc parser có độ phức tạp không kiểm soát.
- **Rate limit và quota:** giới hạn tần suất theo người gọi/tài nguyên.

Những kiểm tra này không nhất thiết lặp trong mọi hàm nội bộ. Chúng nên được đặt tại lớp tiếp nhận request hoặc nơi cấp phát tài nguyên, trước khi hệ thống làm công việc tốn kém.

Ngoài ra, không nên ghi nguyên payload nhạy cảm vào log lỗi. Validation error nên chỉ ra đường dẫn và loại lỗi cần thiết, tránh lộ token, mật khẩu hoặc dữ liệu cá nhân.

## 9. Phiên bản schema và khả năng tương thích

Một consumer có thể nhận dữ liệu từ producer đang chạy phiên bản khác. Vì vậy, hợp đồng không chỉ là danh sách trường mà còn là quy tắc tương thích.

| Thay đổi schema | Rủi ro | Hướng xử lý |
|---|---|---|
| Thêm trường tùy chọn | Consumer cũ có thể không biết trường mới | Quy định bỏ qua, giữ lại hoặc từ chối trường lạ |
| Thêm trường bắt buộc | Payload cũ không có trường đó | Versioning, default có ý nghĩa hoặc migration |
| Đổi tên trường | Producer và consumer lệch phiên bản | Hỗ trợ chuyển tiếp trong thời gian migration |
| Đổi đơn vị hoặc ngữ nghĩa | Kiểu vẫn đúng nhưng ý nghĩa sai | Dùng phiên bản/đơn vị rõ, chuyển đổi tại ranh giới |
| Thu hẹp miền giá trị | Dữ liệu cũ có thể không còn hợp lệ | Migration và báo lỗi có kiểm soát |

Không phải API nào cũng nên từ chối mọi trường chưa biết. Một hợp đồng mở có thể cho phép consumer bỏ qua trường bổ sung để tương thích tiến; hợp đồng nghiêm ngặt có thể từ chối để phát hiện lỗi cấu hình. Hãy chọn rõ theo giao thức và rủi ro, không dựa vào thói quen.

Với message/event, nên có trường phiên bản hoặc một cách xác định schema. Consumer có thể chuyển payload phiên bản cũ sang kiểu nội bộ hiện tại bằng adapter. Sau khi chuyển đổi, các bước nghiệp vụ nội bộ chỉ cần dùng một biểu diễn thống nhất.

## 10. Chi phí validation và vị trí đặt kiểm tra

Validation không phải luôn đắt. Kiểm tra một vài trường số thường rẻ; parse cấu trúc sâu, regex phức tạp, xác thực chữ ký, tra cứu database hoặc duyệt hàng triệu phần tử có chi phí khác nhau. Cần phân biệt:

| Loại kiểm tra | Ví dụ | Vị trí phù hợp |
|---|---|---|
| Cấu trúc và kiểu runtime | Object, array, string, number | Ranh giới nhận dữ liệu |
| Miền giá trị | Số nguyên dương, độ dài tối đa | Parser/schema tại ranh giới |
| Bất biến miền | Tổng tiền an toàn, quan hệ giữa các trường | Constructor hoặc hàm xác thực miền |
| Quy tắc theo thời điểm | Hạn mức còn đủ, giá còn hiệu lực | Ngay trước hành động nghiệp vụ |
| Phân quyền | Người gọi có quyền trên tài nguyên | Lớp authorization tại mỗi hành động được bảo vệ |
| Tính toàn vẹn lưu trữ | Unique, foreign key, transaction | Database |
| Điều kiện hiệu năng/tài nguyên | Batch size, request size, rate limit | Ingress và điểm cấp phát tài nguyên |

Tránh đặt một hàm validate tổng quát ở mọi tầng chỉ để tạo cảm giác an toàn. Thay vào đó, ghi rõ **ai chịu trách nhiệm cho từng loại điều kiện**. Một hàm nội bộ có thể dùng ValidatedOrder và tập trung vào tính toán; một repository có thể chịu trách nhiệm ánh xạ và ràng buộc database; một service khác phải xác thực payload mới ở ranh giới message.

## 11. Kiểm thử hợp đồng mà không lặp test ở mọi hàm

Có thể tổ chức kiểm thử theo các lớp trách nhiệm:

1. **Parser/schema tests:** kiểm tra payload hợp lệ, sai kiểu, thiếu trường, giới hạn, giá trị biên và thông báo lỗi.
2. **Domain logic tests:** truyền kiểu đã xác thực vào hàm nghiệp vụ, tập trung vào kết quả và quy tắc, không test lại parser.
3. **Integration tests:** kiểm tra ranh giới HTTP, queue, database và ánh xạ dữ liệu thực tế.
4. **Compatibility tests:** xác minh producer/consumer phiên bản khác nhau xử lý schema theo hợp đồng.
5. **Security/resource tests:** request quá lớn, quá sâu, quá nhiều phần tử hoặc lỗi có chủ đích.

Ví dụ kiểm tra parser và hàm nội bộ:

```ts
const validInput = {
  id: "order-42",
  currency: "VND",
  items: [
    { sku: "BOOK-A", quantity: 2, unitPriceMinor: 50_000 },
  ],
};

const parsed = parseOrder(validInput);
if (!parsed.ok) {
  throw new Error("Fixture hợp lệ nhưng parser từ chối");
}

const summary = calculateOrderSummary(parsed.value);
if (summary.totalMinor !== 100_000) {
  throw new Error("Tổng tiền không đúng");
}

const invalid = parseOrder({
  id: "",
  currency: "EUR",
  items: [{ sku: "X", quantity: 0, unitPriceMinor: -1 }],
});
if (invalid.ok || invalid.issues.length < 3) {
  throw new Error("Parser phải báo các trường không hợp lệ");
}
```

Trong ví dụ, parser chịu trách nhiệm chứng minh dữ liệu đầu vào hợp lệ; calculateOrderSummary chịu trách nhiệm phép tính trên kiểu đã xác thực. Không cần tạo test lặp lại cùng một parser trong từng hàm nội bộ, nhưng vẫn nên kiểm tra hàm nội bộ với các trường hợp nghiệp vụ riêng.

## 12. Quy trình áp dụng trong một hệ thống

1. **Liệt kê ranh giới tin cậy:** HTTP, queue, file, database, plugin, RPC và đầu ra gửi sang hệ khác.
2. **Viết hợp đồng cho từng ranh giới:** cấu trúc, kiểu, miền giá trị, đơn vị, bất biến, phiên bản và quy tắc trường lạ.
3. **Parse từ kiểu không tin cậy:** dùng unknown hoặc byte/string thô ở đầu vào; không ép kiểu trực tiếp thành model nội bộ.
4. **Validate và normalize:** kiểm tra điều kiện, tạo một giá trị nội bộ đã xác thực, ghi nhận lỗi có cấu trúc.
5. **Truyền kiểu đã xác thực:** các hàm nội bộ nhận dữ liệu có hợp đồng, tránh parse và kiểm tra cấu trúc lặp lại.
6. **Quản lý mutation và quyền sở hữu:** giữ dữ liệu ổn định hoặc công bố rõ vùng được ghi; tránh tham chiếu mutable thoát khỏi phạm vi kiểm soát.
7. **Kiểm tra lại khi có ranh giới mới:** serialize, gửi queue, đọc từ nguồn có thể đổi hoặc chuyển sang hệ thống khác.
8. **Đo chi phí và kiểm thử:** profile validation ở ingress, test parser, logic, integration và khả năng tương thích; chỉ tối ưu khi có số đo.

## 13. Nhầm lẫn thường gặp

**“TypeScript đã khai báo type nên không cần validate JSON.”** Sai. Kiểu TypeScript không chạy ở runtime và không tự kiểm tra payload bên ngoài.

**“Chỉ validate một lần cho toàn bộ vòng đời dữ liệu.”** Sai. Dữ liệu có thể đi qua nhiều trust boundary, bị lưu rồi đọc lại, hoặc thay đổi sau xác thực. Mỗi ranh giới mới cần đánh giá hợp đồng.

**“Hàm nội bộ nào cũng phải kiểm tra lại mọi trường.”** Không cần nếu nó nhận kiểu đã xác thực, dữ liệu không bị thay đổi và trách nhiệm hợp đồng được bảo đảm. Kiểm tra lặp không thay thế quản lý quyền sở hữu.

**“Validate schema là đủ để cho phép hành động.”** Không. Phân quyền, hạn mức, trạng thái tài khoản, giá hiện tại và các điều kiện nghiệp vụ có thể thay đổi theo thời gian.

**“Database đã có constraint thì API không cần kiểm tra.”** Không. API cần từ chối sớm và trả lỗi phù hợp; database cần bảo vệ tính toàn vẹn trước nhiều writer và lỗi ứng dụng. Hai lớp phục vụ mục đích khác nhau.

**“Dữ liệu đã xác thực thì không thể bị sửa.”** Không. Branded type, Readonly hay type assertion không tự khóa bộ nhớ ở runtime. Phải thiết kế snapshot và quyền sở hữu.

## 14. Bài tập tự kiểm tra

### Tình huống A — API nhận đơn hàng

API đã parse JSON và chuyển nó thành Order. Bốn hàm tính giá, tính thuế, tạo hóa đơn và ghi lịch sử đều duyệt lại để kiểm tra items là mảng và quantity là số nguyên dương. Có thể tổ chức lại thế nào?

> **Gợi ý:** Tạo parser tại ingress nhận unknown, xác thực cấu trúc và miền giá trị, rồi trả ValidatedOrder. Các hàm nội bộ nhận kiểu đó và tập trung vào nghiệp vụ. Kiểm tra lại khi serialize/gửi sang service khác hoặc đọc từ nguồn có thể thay đổi.

### Tình huống B — Dữ liệu queue từ nhiều phiên bản producer

Consumer nhận event có thể do producer cũ hoặc mới phát ra. Có nên bỏ validation vì event đã được service nội bộ gửi?

> **Gợi ý:** Không. Queue là ranh giới giữa tiến trình và phiên bản triển khai. Xác định schema/version, validate payload, chuyển đổi phiên bản cũ về kiểu nội bộ hiện tại rồi xử lý. Tránh lặp parser trong từng hàm nội bộ sau adapter.

### Tình huống C — Vòng lặp xử lý hàng triệu mẫu

Một hàm validate lại độ dài, kiểu và miền giá trị của mọi trường ở mỗi lần consumer quét dữ liệu. Có nên xóa tất cả kiểm tra?

> **Gợi ý:** Không xóa máy móc. Kiểm tra dữ liệu khi tạo batch/snapshot, giới hạn kích thước và quyền sở hữu. Consumer nội bộ dùng kiểu đã xác thực. Nếu buffer có thể bị sửa hoặc nhận dữ liệu mới giữa các lần quét, cần đồng bộ hoặc xác thực tại ranh giới cập nhật. Đo chi phí để biết validation nào thực sự nóng.

## Kết luận

**Kiểm tra hợp đồng tại ranh giới hệ thống và tránh kiểm tra lặp thừa** nghĩa là xác định rõ nơi dữ liệu còn chưa tin cậy, parse/validate/normalize tại đó, rồi tạo kiểu nội bộ thể hiện những bảo đảm đã đạt được. Các hàm nội bộ nhận kiểu này có thể tập trung vào phép biến đổi mà không lặp lại cùng kiểm tra cấu trúc. Khi dữ liệu qua một ranh giới mới, bị sửa, đổi phiên bản hoặc cần thỏa điều kiện nghiệp vụ theo thời điểm, phải đánh giá lại những bảo đảm liên quan. Cách làm này kết hợp **hợp đồng rõ ràng, ít trạng thái biến đổi và tách dữ liệu khỏi xử lý** của DOP với việc kiểm soát chi phí validation và dữ liệu trong các đường xử lý hiệu năng cao.
