# Kiểm thử tương thích định dạng và di trú lược đồ

## Mục tiêu và bối cảnh

Một ứng dụng lưu đơn hàng theo JSON phiên bản 1 (v1). Sau vài năm, phiên bản 2 (v2) thêm phí vận chuyển, chuyển một số trường sang cấu trúc rõ ràng hơn và thay đổi cách biểu diễn ghi chú. Việc cập nhật một `interface` TypeScript và cho phép parser nhận thêm trường **không chứng minh** rằng hệ thống vẫn đọc đúng dữ liệu cũ. Ngược lại, một lệnh di trú (*migration*) chạy thành công trên 10 bản ghi mẫu cũng chưa chứng minh nó an toàn trên hàng triệu bản ghi, khi client cũ vẫn đang gửi dữ liệu và worker có thể nhận lại cùng message.

Chủ đề **“Kiểm thử tương thích định dạng và di trú lược đồ”** thuộc chương **Kiểm thử** của **Data Oriented Programming (DOP)**. Đích đến không chỉ là “parse không ném lỗi”, mà là **dữ liệu sau khi đọc và chuyển đổi vẫn giữ đúng ý nghĩa, hợp đồng, phiên bản, quyền sở hữu và các bất biến nghiệp vụ**.

Ta sẽ dùng một ví dụ xuyên suốt: đơn hàng được lưu trong JSON, có thể gửi qua message broker, chuyển sang schema v2 và tạo góc nhìn đọc theo lô. Các kỹ thuật tương tự được áp dụng khi làm việc với Protobuf, Avro, tệp nhị phân, cơ sở dữ liệu quan hệ, SoA, ECS và các pipeline batch.

Sau bài học, bạn có thể:

1. Phân biệt **tương thích wire format**, **tương thích schema**, **tương thích ngữ nghĩa** và **tính đúng của migration**.
2. Lập **ma trận reader/writer** trước khi phát hành phiên bản mới; nêu rõ chiều backward và forward.
3. Thiết kế **golden fixtures** độc lập và kiểm thử **round-trip, differential, negative, property-based, metamorphic**.
4. Bảo vệ sự khác biệt giữa **trường thiếu**, `null`, giá trị rỗng, `false`, `0` và default.
5. Viết parser TypeScript kiểm tra v1/v2, di trú sang miền dữ liệu thống nhất và encode lại theo phiên bản mới.
6. Kiểm thử chống **cắt byte, payload quá lớn, enum lạ, integer ngoài miền, khóa lặp và thông điệp sai version**.
7. Xây bài kiểm thử migration **lặp lại, có checkpoint, ghi theo revision, khôi phục khi lỗi**, không làm mất update đồng thời.
8. Đối soát **bất biến tổng tiền, số dòng và thứ tự** trước/sau chuyển đổi; nêu giới hạn của phép đo round-trip.
9. Lên quy trình release nhiều phiên bản: expand reader → phát hành writer → backfill → đối soát → contract.
10. Đánh giá chi phí validate, decode, migrate, chuyển dạng cột, GC và tính cục bộ mà không đánh đổi độ chính xác.

> **Phạm vi:** các ví dụ TypeScript chạy theo logic dữ liệu, không phụ thuộc framework. `bigint` được dùng cho tiền VND nguyên, sau đó chuyển thành **chuỗi số nguyên thập phân** khi mã hóa JSON để tránh mất chính xác. Các đoạn SQL là minh họa về transaction/CAS, cần điều chỉnh theo DB và kiến trúc thật. Bài tập trung xây chiến lược kiểm thử; vòng QA học thuật toàn module là một bước riêng.

## 1. Một thay đổi schema tạo ra ít nhất bốn loại rủi ro

Giả sử một payload cũ:

~~~json
{
  "schemaVersion": 1,
  "orderId": "O-101",
  "revision": 7,
  "confirmed": true,
  "items": [
    { "sku": "P-01", "quantity": 2, "unitPriceVnd": "120000" },
    { "sku": "P-02", "quantity": 1, "unitPriceVnd": "80000" }
  ]
}
~~~

Phiên bản mới muốn biểu diễn:

~~~json
{
  "schemaVersion": 2,
  "id": "O-101",
  "revision": 7,
  "status": "confirmed",
  "currency": "VND",
  "shippingFeeVnd": "0",
  "note": { "kind": "unprovided" },
  "lines": [
    { "lineNo": 1, "sku": "P-01", "quantity": 2, "unitPriceVnd": "120000" },
    { "lineNo": 2, "sku": "P-02", "quantity": 1, "unitPriceVnd": "80000" }
  ]
}
~~~

Những thay đổi cần kiểm thử:

| Lớp | Câu hỏi phải trả lời | Một lỗi khó nhận ra |
| --- | --- | --- |
| **Encoding / wire** | Byte có giải mã đúng UTF-8, đúng message boundary, đúng loại và giới hạn không? | Chuỗi tiền lớn bị chuyển sang `number` rồi mất chữ số |
| **Schema** | Tên trường, kiểu, required, enum và version có được xử lý không? | Reader v1 không nhận ra `lines` thay cho `items` |
| **Ngữ nghĩa** | Giá, đơn vị, trạng thái, giá trị mặc định còn cùng ý nghĩa không? | Thiếu phí vận chuyển trong v1 bị suy thành phí đang chờ thanh toán |
| **Di trú/lưu trữ** | Backfill có bỏ sót, ghi đè cập nhật mới, nhân đôi hoặc mất dữ liệu khi retry không? | Job cũ ghi lại bản v1 và xóa dữ liệu v2 đã cập nhật |

**Điều kiện “deserialize thành công” chỉ kiểm tra một phần nhỏ.** Nếu người đọc diễn giải 120.000 VND thành 120.000 đồng tiền khác, cả parser và schema validator vẫn có thể không báo lỗi.

### Đặt oracle kiểm thử ở đâu?

Một *test oracle* là tiêu chí độc lập để quyết định đúng/sai. Đối với chuyển đổi dữ liệu, nên có nhiều oracle:

- Các trường miền và trạng thái phải bằng kết quả mong đợi đã được phê duyệt.
- Các **bất biến** (tổng tiền, số dòng, khóa, giá lịch sử, version) phải giữ nguyên hoặc thay đổi theo quy tắc cụ thể.
- Các payload không được hỗ trợ phải **bị từ chối rõ ràng**, không được tự sửa ngầm.
- Trạng thái sau retry, restart, xử lý sai thứ tự phải **không ghi trùng và không quay về phiên bản cũ**.
- Kết quả truy vấn phải phù hợp với mức nhất quán mà API tuyên bố.

Không nên để chính một hàm migration tạo **cả dữ liệu thực tế lẫn giá trị kỳ vọng** của test; nếu hàm sai, hai phía có thể sai giống nhau.

## 2. Định nghĩa tương thích bằng ma trận reader × writer

Với hai phiên bản, xét các thành phần sau:

- `W1`: writer phát payload v1.
- `W2`: writer phát payload v2.
- `R1`: reader cũ chỉ hiểu v1.
- `R2`: reader mới hiểu cả v1 và v2, chuẩn hóa về kiểu miền v2.

| Writer → Reader | R1: chỉ v1 | R2: v1 và v2 |
| --- | --- | --- |
| **W1 gửi v1** | **PASS** nếu cùng hợp đồng cũ | **PASS** nếu migration v1→v2 đúng |
| **W2 gửi v2** | **FAIL** theo hợp đồng hiện tại | **PASS** nếu parser v2 đúng |

Điều này cho thấy việc phát `W2` khi còn `R1` là **không an toàn**, trừ khi có một tầng chuyển đổi về v1 và chứng minh không làm mất thông tin mà client cũ cần.

Các định nghĩa thường dùng:

- **Backward compatibility:** reader **mới** đọc được dữ liệu do writer **cũ** tạo.
- **Forward compatibility:** reader **cũ** đọc được dữ liệu do writer **mới** tạo.
- **Full compatibility:** cả hai chiều được hỗ trợ theo một hợp đồng đã công bố.

Tên gọi tương thích chỉ có nghĩa trong phạm vi **phiên bản, tính năng và chính sách cụ thể**. Một parser v1 chấp nhận khóa thừa không có nghĩa nó hiểu phí vận chuyển v2. Nếu nó bỏ qua phí ấy mà tiếp tục báo tổng thanh toán, kết quả có thể **đúng cú pháp nhưng sai nghiệp vụ**.

### Có thể “downgrade” v2 về v1 không?

Chỉ khi dữ liệu v2 nằm trong **tập con biểu diễn được** của v1. Ví dụ v1 không có trạng thái `cancelled`, không có phí vận chuyển và chỉ có dòng theo thứ tự liên tiếp. Một đơn v2 có `shippingFeeVnd = 25000` **không thể** chuyển về v1 mà vẫn giữ đúng tổng tiền nếu hợp đồng v1 không có chỗ chứa phí.

Vì thế bài test downgrade phải có cả **trường hợp chấp nhận** và **trường hợp từ chối do mất ngữ nghĩa**, không chỉ kiểm tra tên trường.

## 3. Ma trận kiểm thử phải bao phủ cả thay đổi ít rõ ràng

Một schema evolution có thể thêm trường, bỏ trường, đổi tên, đổi kiểu hoặc đổi ý nghĩa.

| Thay đổi | Oracle cần kiểm chứng |
| --- | --- |
| Thêm trường tùy chọn | Reader mới xử lý v1 thiếu trường theo quy tắc lịch sử; reader cũ xử lý trường lạ theo chính sách |
| Thêm trường bắt buộc | Dữ liệu cũ có được migrate hoặc bị từ chối đúng không? |
| Đổi tên `orderId → id` | Có map đủ mọi bản ghi; không vô tình giữ cả hai trường xung đột |
| `boolean confirmed → status enum` | `true/false` có đúng ánh xạ không; trạng thái mới có downgrade được không? |
| Thay `number` bằng decimal string | Giá trị lớn vượt `MAX_SAFE_INTEGER` có giữ nguyên không? |
| Thay `null` bằng tagged union | Có phân biệt **thiếu** với **đã clear** sau migration không? |
| Đổi đơn vị tiền hoặc nhiệt độ | Có phép chuyển và quy tắc làm tròn rõ, không chỉ đổi tên |
| Đổi thứ tự phần tử | API có yêu cầu thứ tự không; dòng nào tương ứng ID nào? |
| Xóa trường | Có hệ đọc cũ còn phụ thuộc; có dữ liệu lịch sử cần lưu không? |
| Đổi enum/tag nhị phân | Trường hợp unknown, reserved tag, wire type và default/presence |
| Đổi cách tính tổng | Có `calculationVersion` hoặc migration rõ; không áp công thức mới lên snapshot cũ tùy tiện |
| Đổi index hoặc projection | Đối soát kết quả truy vấn, không chỉ việc migration SQL thành công |

**Quy tắc học thuật:** tương thích về loại dữ liệu không tự suy ra tương thích về **ý nghĩa**. Một trường `priceVnd` bị đổi đơn vị sang “nghìn VND” vẫn có thể là chuỗi thập phân hợp lệ nhưng mang giá trị sai 1.000 lần.

## 4. Thiết kế schema mẫu và miền dữ liệu đích

Ta chọn quy tắc minh họa:

**Dữ liệu v1** chứa `orderId`, `revision`, `confirmed`, `items`; `note` là tùy chọn. Nếu không có `note` nghĩa là **chưa cung cấp**; có `note: null` nghĩa là **đã xóa**; có chuỗi khác rỗng nghĩa là đã ghi chú. Theo hợp đồng sản phẩm v1, **không tồn tại phí vận chuyển**, nên v2 được phép đặt `shippingFeeVnd = 0` cho v1; nếu sự thật lịch sử khác, migration này **không được dùng**.

**Dữ liệu v2** có `id`, `revision`, `status` (`draft/confirmed/cancelled`), `currency = "VND"`, phí vận chuyển, `note` dạng union, và `lines` có `lineNo` rõ ràng.

**Các bất biến của bài:**

- `id/sku` là chuỗi không rỗng, `revision/quantity/lineNo` là số nguyên dương an toàn.
- `unitPriceVnd` và `shippingFeeVnd` trên wire là **chuỗi số nguyên thập phân không âm** tối đa 18 chữ số; dùng `bigint` trong miền.
- Một đơn có tối đa 10.000 dòng; mỗi `lineNo` chỉ xuất hiện một lần trong đơn.
- Các dòng có thứ tự xác định; khi chuyển v1 sang v2, `lineNo = vị trí + 1`.
- `totalVnd = Σ(quantity × unitPriceVnd) + shippingFeeVnd`.
- `revision` mô tả phiên bản **nghiệp vụ** của đơn; thao tác chỉ đổi cách lưu trữ phải có cơ chế version lưu trữ/CAS riêng nếu cần.

~~~ts
type OrderStatus = "draft" | "confirmed" | "cancelled";

type Note =
  | Readonly<{ kind: "unprovided" }>
  | Readonly<{ kind: "cleared" }>
  | Readonly<{ kind: "text"; value: string }>;

type LineV2 = Readonly<{
  lineNo: number;
  sku: string;
  quantity: number;
  unitPriceVnd: bigint;
}>;

type OrderV2 = Readonly<{
  schemaVersion: 2;
  id: string;
  revision: number;
  status: OrderStatus;
  currency: "VND";
  shippingFeeVnd: bigint;
  note: Note;
  lines: readonly LineV2[];
}>;

const MAX_LINES = 10_000;
const MAX_MESSAGE_BYTES = 2 * 1024 * 1024;
const MAX_DECIMAL_DIGITS = 18;
~~~

`Readonly` của TypeScript giúp mô tả hợp đồng nhưng **không tự kiểm tra JSON** và không đóng băng mọi alias mutable. Parser sẽ **tạo object mới** và trả dữ liệu dạng giá trị đơn giản, có thể kiểm thử độc lập.

## 5. Parser runtime: không dùng ép kiểu để thay validation

Ở biên nhận dữ liệu từ mạng hoặc tệp, `JSON.parse(...) as OrderV2` không phải validation. Hãy nhận `unknown` rồi đọc từng trường.

~~~ts
function asRecord(value: unknown, name: string): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error(name + " phải là object");
  }
  return value as Record<string, unknown>;
}

function hasOwn(value: Record<string, unknown>, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(value, key);
}

function requiredText(value: unknown, name: string): string {
  if (typeof value !== "string" ||
      value.length === 0 || value.trim().length === 0) {
    throw new Error(name + " phải là chuỗi không rỗng");
  }
  return value;
}

function positiveInt(value: unknown, name: string): number {
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value <= 0) {
    throw new Error(name + " phải là số nguyên dương an toàn");
  }
  return value;
}

function moneyVnd(value: unknown, name: string): bigint {
  if (typeof value !== "string" ||
      value.length > MAX_DECIMAL_DIGITS ||
      !/^(0|[1-9][0-9]*)$/.test(value)) {
    throw new Error(name + " phải là chuỗi thập phân không âm");
  }
  return BigInt(value);
}

function noteV1(raw: Record<string, unknown>): Note {
  if (!hasOwn(raw, "note")) {
    return Object.freeze({ kind: "unprovided" });
  }
  if (raw.note === null) {
    return Object.freeze({ kind: "cleared" });
  }
  return Object.freeze({
    kind: "text",
    value: requiredText(raw.note, "note"),
  });
}

function noteV2(value: unknown): Note {
  const raw = asRecord(value, "note");

  if (raw.kind === "unprovided" || raw.kind === "cleared") {
    if (Object.keys(raw).length !== 1) {
      throw new Error("note có trường thừa");
    }
    return raw.kind === "unprovided"
      ? Object.freeze({ kind: "unprovided" })
      : Object.freeze({ kind: "cleared" });
  }

  if (raw.kind === "text") {
    if (Object.keys(raw).length !== 2) {
      throw new Error("note text phải có đúng kind và value");
    }
    return Object.freeze({
      kind: "text",
      value: requiredText(raw.value, "note.value"),
    });
  }

  throw new Error("note.kind chưa hỗ trợ");
}
~~~

### Vì sao cần phân biệt `null` và vắng mặt?

~~~ts
const x: unknown = {};
const y: unknown = { note: null };
const z: unknown = { note: "" };

// noteV1(asRecord(x, "x")) -> { kind: "unprovided" }
// noteV1(asRecord(y, "y")) -> { kind: "cleared" }
// noteV1(asRecord(z, "z")) -> ném lỗi
~~~

Nếu dùng `raw.note ?? ""` để chuẩn hóa, **cả vắng mặt và null** bị gom thành chuỗi rỗng; test chỉ kiểm tra “parse thành công” có thể không phát hiện mất thông tin. `JSON.stringify` còn bỏ qua thuộc tính có giá trị `undefined`, trong khi `null` được giữ trên wire; kiểm thử encoding phải xét đúng đặc điểm đó.

## 6. Một parser cho từng phiên bản, một kiểu miền thống nhất

Trước hết, chuyển mảng dòng hàng sang đối tượng mới đã kiểm tra:

~~~ts
function parseLines(
  input: unknown,
  version: 1 | 2
): readonly LineV2[] {
  if (!Array.isArray(input) || input.length > MAX_LINES) {
    throw new Error("Danh sách dòng hàng không hợp lệ");
  }

  const lineNos = new Set<number>();
  const result: LineV2[] = [];

  for (let i = 0; i < input.length; i++) {
    const raw = asRecord(input[i], "line[" + i + "]");
    const lineNo = version === 1
      ? i + 1
      : positiveInt(raw.lineNo, "lineNo");

    if (lineNos.has(lineNo)) {
      throw new Error("lineNo bị trùng");
    }
    lineNos.add(lineNo);

    result.push(Object.freeze({
      lineNo,
      sku: requiredText(raw.sku, "sku"),
      quantity: positiveInt(raw.quantity, "quantity"),
      unitPriceVnd: moneyVnd(raw.unitPriceVnd, "unitPriceVnd"),
    }));
  }

  return Object.freeze(result);
}
~~~

**Migration v1 → kiểu miền v2:**

~~~ts
function migrateV1(rawInput: unknown): OrderV2 {
  const raw = asRecord(rawInput, "order v1");
  if (raw.schemaVersion !== 1) {
    throw new Error("Không phải đơn v1");
  }
  if (typeof raw.confirmed !== "boolean") {
    throw new Error("confirmed phải là boolean");
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requiredText(raw.orderId, "orderId"),
    revision: positiveInt(raw.revision, "revision"),
    status: raw.confirmed ? "confirmed" : "draft",
    currency: "VND",
    // Chỉ hợp lệ vì hợp đồng lịch sử v1 đã xác nhận không có phí.
    shippingFeeVnd: 0n,
    note: noteV1(raw),
    lines: parseLines(raw.items, 1),
  });
}
~~~

**Parser cho v2 được ghi đúng schema:**

~~~ts
function parseV2(rawInput: unknown): OrderV2 {
  const raw = asRecord(rawInput, "order v2");
  if (raw.schemaVersion !== 2) {
    throw new Error("Không phải đơn v2");
  }
  if (raw.status !== "draft" &&
      raw.status !== "confirmed" &&
      raw.status !== "cancelled") {
    throw new Error("Trạng thái không hợp lệ");
  }
  if (raw.currency !== "VND") {
    throw new Error("Đơn vị tiền chưa hỗ trợ");
  }

  return Object.freeze({
    schemaVersion: 2,
    id: requiredText(raw.id, "id"),
    revision: positiveInt(raw.revision, "revision"),
    status: raw.status,
    currency: "VND",
    shippingFeeVnd: moneyVnd(raw.shippingFeeVnd, "shippingFeeVnd"),
    note: noteV2(raw.note),
    lines: parseLines(raw.lines, 2),
  });
}

function parseStoredOrder(value: unknown): OrderV2 {
  const raw = asRecord(value, "order");
  if (raw.schemaVersion === 1) return migrateV1(raw);
  if (raw.schemaVersion === 2) return parseV2(raw);
  throw new Error("Schema version chưa hỗ trợ");
}
~~~

**Hai quy tắc quan trọng để kiểm thử:**

1. Thiếu `shippingFeeVnd` trong **v1** là bình thường và được migrate thành 0 dựa trên lịch sử v1. Thiếu trường ấy trong **v2** là **lỗi schema**, không được tự điền default để che lỗi writer.
2. Đọc dữ liệu v1 luôn qua `migrateV1`. Đọc dữ liệu v2 qua `parseV2`. Không dùng một hàm “điền mọi trường thiếu” cho cả hai vì chính sách version khác nhau.

Các parser ở đây **bỏ qua trường chưa nhận diện** tại cấp đơn/dòng để minh họa cách chỉ giữ field đã biết; chúng **không** cho phép field đó ảnh hưởng đến domain object. Trong API có nguy cơ lạm dụng quyền, nên chọn chính sách whitelist/từ chối unknown fields khi cần. `noteV2` được kiểm tra chặt hơn vì union trạng thái không cho phép field ẩn.

## 7. Golden fixtures: đóng băng dữ liệu lịch sử làm bằng chứng

*Golden fixture* là dữ liệu đầu vào và kỳ vọng **được review độc lập**, được giữ nguyên qua các lần thay code. Khi codec thay đổi, fixture cũ giúp nhận ra sự cố tương thích.

Ví dụ v1 cố định bằng một chuỗi JSON lịch sử; không tạo fixture bằng chính `migrateV1` trong lúc test:

~~~ts
const goldenV1Json =
  '{"schemaVersion":1,"orderId":"O-101","revision":7,' +
  '"confirmed":true,"items":[' +
  '{"sku":"P-01","quantity":2,"unitPriceVnd":"120000"},' +
  '{"sku":"P-02","quantity":1,"unitPriceVnd":"80000"}]}';

const goldenV1WithNullJson =
  '{"schemaVersion":1,"orderId":"O-102","revision":3,' +
  '"confirmed":false,"note":null,"items":[]}';

const goldenV2Json =
  '{"schemaVersion":2,"id":"O-201","revision":9,' +
  '"status":"confirmed","currency":"VND",' +
  '"shippingFeeVnd":"10000","note":' +
  '{"kind":"text","value":"Giao buổi sáng"},' +
  '"lines":[{"lineNo":1,"sku":"P-02","quantity":2,' +
  '"unitPriceVnd":"80000"}]}';
~~~

Một bộ golden hoàn chỉnh thường giữ **byte gốc** từ môi trường/sản phẩm thực (đã được phép sử dụng và ẩn danh dữ liệu cá nhân), file schema/descriptor tương ứng, kết quả miền kỳ vọng và lý do nghiệp vụ. Với giao thức nhị phân, fixture phải chứa những byte cố định, không chỉ các object trước khi encode.

**Không ghi đè golden để làm bài test “xanh” sau khi thay codec.** Khi hợp đồng thực sự đổi, cần review sự khác nhau, thêm fixture mới và giữ fixture cũ tương ứng với các reader còn được hỗ trợ.

### Một oracle độc lập cho ví dụ

~~~ts
function totalVnd(order: OrderV2): bigint {
  let sum = order.shippingFeeVnd;
  for (const line of order.lines) {
    sum += BigInt(line.quantity) * line.unitPriceVnd;
  }
  return sum;
}

function check(condition: boolean, message: string): void {
  if (!condition) throw new Error("TEST FAILED: " + message);
}

const historical = parseStoredOrder(JSON.parse(goldenV1Json));
check(historical.schemaVersion === 2, "migrate về domain v2");
check(historical.id === "O-101", "không đổi ID");
check(historical.status === "confirmed", "giữ confirmed");
check(historical.note.kind === "unprovided", "giữ absent note");
check(historical.shippingFeeVnd === 0n, "phí v1 đúng bằng 0");
check(historical.lines[0]?.lineNo === 1, "lineNo ổn định");
check(historical.lines[1]?.lineNo === 2, "thứ tự dòng ổn định");
check(totalVnd(historical) === 320_000n, "tổng 320000 VND");

const cleared = parseStoredOrder(JSON.parse(goldenV1WithNullJson));
check(cleared.note.kind === "cleared", "explicit null khác absent");
check(totalVnd(cleared) === 0n, "đơn không dòng có tổng 0");

const v2 = parseStoredOrder(JSON.parse(goldenV2Json));
check(totalVnd(v2) === 170_000n, "2*80000+10000");
~~~

Các phép tính tổng là oracle có thể **tính tay** từ fixture: v1 `2×120000 + 1×80000 = 320000`, v2 `2×80000 + 10000 = 170000`. Đây là kiểm thử ngữ nghĩa, không phụ thuộc thứ tự khóa JSON.

## 8. Encoder v2: kiểm thử round-trip từ wire tới miền rồi về wire

Ở biên JSON, `bigint` phải được chuyển sang **decimal string**. `JSON.stringify` không mã hóa `bigint` trực tiếp theo mặc định. Ta cũng phải xác định rõ tên trường và các giá trị union.

~~~ts
function toWireV2(order: OrderV2): Record<string, unknown> {
  return {
    schemaVersion: 2,
    id: order.id,
    revision: order.revision,
    status: order.status,
    currency: order.currency,
    shippingFeeVnd: order.shippingFeeVnd.toString(),
    note: order.note.kind === "text"
      ? { kind: "text", value: order.note.value }
      : { kind: order.note.kind },
    lines: order.lines.map((line) => ({
      lineNo: line.lineNo,
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd.toString(),
    })),
  };
}

function encodeV2Json(order: OrderV2): Uint8Array {
  const wire = toWireV2(order);
  // Tự kiểm tra cấu trúc wire được sinh ở biên encode.
  parseV2(wire);
  const bytes = new TextEncoder().encode(JSON.stringify(wire));
  if (bytes.byteLength > MAX_MESSAGE_BYTES) {
    throw new Error("Thông điệp vượt giới hạn byte");
  }
  return bytes;
}

function decodeOrderJson(bytes: Uint8Array): OrderV2 {
  if (bytes.byteLength === 0 ||
      bytes.byteLength > MAX_MESSAGE_BYTES) {
    throw new Error("Kích thước payload không hợp lệ");
  }
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const untrusted: unknown = JSON.parse(text);
  return parseStoredOrder(untrusted);
}
~~~

**Round-trip ngữ nghĩa:**

~~~ts
function normalizedFingerprint(order: OrderV2): string {
  // Dùng làm oracle test, KHÔNG phải hash bảo mật.
  const w = toWireV2(order);
  return JSON.stringify(w);
}

const fromV1Bytes = decodeOrderJson(
  new TextEncoder().encode(goldenV1Json)
);

const roundTripped = decodeOrderJson(
  encodeV2Json(fromV1Bytes)
);

check(
  normalizedFingerprint(roundTripped) ===
  normalizedFingerprint(fromV1Bytes),
  "round-trip giữ nguyên hợp đồng miền"
);
check(roundTripped.note.kind === "unprovided", "giữ presence");
check(totalVnd(roundTripped) === 320_000n, "không đổi tổng");
~~~

**Không yêu cầu byte v1 bằng byte v2.** Ta đã **di trú** từ hai schema có tên trường khác nhau; mục đích là giá trị miền đúng, không phải tái tạo byte gốc. Nếu hệ thống dùng chữ ký số, hàm canonicalization hoặc snapshot byte-for-byte, đó là một hợp đồng khác và phải kiểm thử riêng.

**Giới hạn của round-trip:** nếu encoder và decoder cùng có một lỗi (ví dụ cả hai âm thầm nhân mọi giá với 100), test encode→decode có thể vẫn PASS. Vì vậy, phải **kết hợp golden fixture, oracle tính tay và kiểm thử chéo giữa implementation độc lập**.

### Không dùng `JSON.stringify(order)` trực tiếp

`OrderV2` chứa `bigint` nên serialize trực tiếp sẽ ném lỗi. Ngoài ra, nếu domain object có những trạng thái như `undefined` hoặc alias mutable, JSON có thể bỏ trường hoặc đổi ngữ nghĩa. **DTO wire phải tách khỏi model trong RAM** và có các phép chuyển đổi công khai.

## 9. Downgrade có điều kiện: từ chối mất ngữ nghĩa

Một reader v1 chỉ hiểu `confirmed: boolean`, không biết trạng thái `cancelled`, phí vận chuyển hoặc `lineNo` tùy ý. Nếu phải hỗ trợ client cũ, có thể **giới hạn** chuyển ngược.

~~~ts
function encodeV1WhenRepresentable(order: OrderV2): Uint8Array {
  if (order.status === "cancelled") {
    throw new Error("V1 không biểu diễn cancelled");
  }
  if (order.currency !== "VND" || order.shippingFeeVnd !== 0n) {
    throw new Error("V1 không biểu diễn tiền phí/đơn vị này");
  }
  if (order.lines.some((line, i) => line.lineNo !== i + 1)) {
    throw new Error("V1 không giữ lineNo tùy ý");
  }

  const wire: Record<string, unknown> = {
    schemaVersion: 1,
    orderId: order.id,
    revision: order.revision,
    confirmed: order.status === "confirmed",
    items: order.lines.map((line) => ({
      sku: line.sku,
      quantity: line.quantity,
      unitPriceVnd: line.unitPriceVnd.toString(),
    })),
  };

  // Không thêm khóa note nếu dữ liệu lịch sử chưa cung cấp.
  if (order.note.kind === "cleared") wire.note = null;
  if (order.note.kind === "text") wire.note = order.note.value;

  const bytes = new TextEncoder().encode(JSON.stringify(wire));
  if (bytes.byteLength > MAX_MESSAGE_BYTES) {
    throw new Error("Payload v1 quá lớn");
  }
  return bytes;
}
~~~

Thử các trường hợp:

~~~ts
const legacyBytes = encodeV1WhenRepresentable(historical);
const restoredLegacy = decodeOrderJson(legacyBytes);

check(
  normalizedFingerprint(restoredLegacy) ===
  normalizedFingerprint(historical),
  "downgrade trong tập con được hỗ trợ"
);

function mustReject(action: () => unknown): void {
  let rejected = false;
  try { action(); } catch { rejected = true; }
  if (!rejected) throw new Error("Đáng ra phải từ chối dữ liệu");
}

mustReject(() => encodeV1WhenRepresentable(v2));
// v2 có shippingFeeVnd = 10000, không thể backport nguyên nghĩa.

const cancelled = parseV2({
  ...toWireV2(historical),
  status: "cancelled",
});
mustReject(() => encodeV1WhenRepresentable(cancelled));
~~~

**Không “sửa cho qua” bằng cách bỏ `shippingFeeVnd` và giữ tên hàm là downgrade.** Đó là một phép biến đổi mất thông tin; nếu một báo cáo cũ cần tổng thanh toán, nó sẽ tính thiếu. Nếu phải thiết kế API tương thích ở mức một phần thông tin, hãy đặt tên và hợp đồng rõ rằng nó **không thể** thay thế đơn v2 đầy đủ.

## 10. Negative tests: dữ liệu lỗi phải bị chặn ở đúng ranh giới

Một bộ test chỉ có dữ liệu hợp lệ sẽ bỏ qua phần lớn lỗi production. Cần tối thiểu các nhóm:

| Nhóm | Test cụ thể | Kỳ vọng |
| --- | --- | --- |
| **Version** | Thiếu version, số 3 hoặc chuỗi `"2"` | Từ chối hoặc route đúng decoder được hỗ trợ |
| **Encoding** | UTF-8 không hợp lệ, JSON bị cắt, nhiều object nối sai framing | Từ chối, không tạo domain object |
| **Giới hạn byte** | Empty bytes, payload hơn 2 MiB | Từ chối trước parse |
| **Kiểu dữ liệu** | `quantity = "2"`, `confirmed = 1` | Không tự coercion |
| **Tiền** | `"12.5"`, `"-1"`, `"01"`, chuỗi quá dài, số JSON thay vì chuỗi | Từ chối để không mất precision |
| **ID và line** | SKU rỗng, `lineNo` trùng, quá 10.000 dòng | Từ chối |
| **Presence** | Note v1 thiếu, null, chuỗi; note v2 tag sai | Giữ ý nghĩa hoặc từ chối |
| **Trạng thái** | Status mới mà reader không hiểu | Không tự coi là draft |
| **Đơn vị** | `currency = "USD"` | Từ chối theo hợp đồng v2 hiện tại |
| **Data corruption** | V2 thiếu shippingFee | Từ chối, không dùng default của v1 |
| **Concurrency** | Hai update trên cùng row version | Chỉ một commit hợp lệ |
| **Security** | Payload sâu, kích cỡ lớn, unknown field độc hại | Giới hạn tài nguyên, không merge vào object đặc quyền |

Ví dụ test dữ liệu lỗi:

~~~ts
mustReject(() => decodeOrderJson(new Uint8Array(0)));

mustReject(() => decodeOrderJson(
  new Uint8Array([0xff, 0xfe]) // Không phải UTF-8 hợp lệ.
));

mustReject(() => parseStoredOrder({
  schemaVersion: 1,
  orderId: "O-101",
  revision: 7,
  confirmed: "true",
  items: [],
}));

mustReject(() => parseV2({
  ...toWireV2(historical),
  shippingFeeVnd: undefined,
}));

mustReject(() => parseV2({
  ...toWireV2(historical),
  lines: [
    { lineNo: 1, sku: "P-01", quantity: 1, unitPriceVnd: "5" },
    { lineNo: 1, sku: "P-02", quantity: 1, unitPriceVnd: "6" },
  ],
}));

mustReject(() => parseV2({
  ...toWireV2(historical),
  lines: [{ lineNo: 1, sku: "P-01",
    quantity: 1, unitPriceVnd: "9007199254740993.0" }],
}));

mustReject(() => parseStoredOrder({
  ...JSON.parse(goldenV2Json),
  schemaVersion: 3,
}));
~~~

**Với JSON có khóa lặp**, `JSON.parse` thông thường chấp nhận cú pháp và giữ giá trị cuối cho khóa trùng, nên parser object phía sau **không thể biết** văn bản gốc có hai khóa `shippingFeeVnd`. Nếu hợp đồng bảo mật yêu cầu từ chối duplicate keys, phải dùng **parser/tokenizer phát hiện từ lúc parse văn bản** hoặc codec có quy tắc canonical, chứ không kiểm tra `Object.keys` sau khi đã parse.

Giới hạn 2 MiB trong ví dụ cũng **không tự bảo đảm** chống mọi kiểu từ chối dịch vụ: cần hạn mức độ sâu, số message in-flight, CPU, timeout, số phần tử và chi phí chuyển dữ liệu.

## 11. Property-based và metamorphic testing cho migration

Một số lượng fixture cố định khó bao phủ toàn bộ tổ hợp. *Property-based testing* sinh nhiều input hợp lệ rồi kiểm tra các **tính chất luôn phải đúng**. *Metamorphic testing* tạo ra phép biến đổi có quan hệ đầu ra được biết mà không phải tự tay tính mọi kết quả.

### Một bộ sinh dữ liệu có seed để test tái lập

Ví dụ không phụ thuộc thư viện, cố tình nhỏ để dễ đọc:

~~~ts
function pseudoRandom(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state;
  };
}

const random = pseudoRandom(20261213);

function generatedOrder(index: number): OrderV2 {
  const lineCount = random() % 8;
  const lines = Array.from({ length: lineCount }, (_, i) => ({
    lineNo: i + 1,
    sku: "SKU-" + String(random() % 500),
    quantity: 1 + (random() % 100),
    unitPriceVnd: String(random() % 1_000_000),
  }));

  return parseV2({
    schemaVersion: 2,
    id: "TEST-" + index,
    revision: 1,
    status: random() % 2 === 0 ? "draft" : "confirmed",
    currency: "VND",
    shippingFeeVnd: String(random() % 50_000),
    note: { kind: "unprovided" },
    lines,
  });
}
~~~

Các thuộc tính:

~~~ts
for (let i = 0; i < 200; i++) {
  const order = generatedOrder(i);
  const again = decodeOrderJson(encodeV2Json(order));

  check(
    normalizedFingerprint(order) === normalizedFingerprint(again),
    "v2 round-trip lần " + i
  );
  check(totalVnd(order) === totalVnd(again),
    "tổng tiền bảo toàn lần " + i);

  // Metamorphic: đổi thứ tự dòng không đổi tổng,
  // nhưng ĐỔI thứ tự có thể đổi ngữ nghĩa API nên chỉ kiểm tra tổng.
  const wire = toWireV2(order);
  if (!Array.isArray(wire.lines)) {
    throw new Error("Wire lines không phải mảng");
  }
  const reordered = parseV2({
    ...wire,
    lines: [...wire.lines].reverse(),
  });
  check(totalVnd(reordered) === totalVnd(order),
    "tổng không phụ thuộc thứ tự các dòng");
}
~~~

**Một phép biến đổi chỉ bảo toàn một số thuộc tính.** Đảo dòng có thể giữ tổng, nhưng **không giữ thứ tự** nếu API cam kết hiển thị theo `lineNo` hay vị trí; không nên coi hai order hoàn toàn giống nhau. Kiểm thử phải phân biệt *invariant* cần giữ với dữ liệu có thể thay đổi theo phép thử.

Các property hữu ích khác:

- Với mọi order v1 hợp lệ, `migrateV1` cho v2 với `shippingFeeVnd = 0n` và tổng từ dòng không đổi.
- Với mọi order v2 đủ điều kiện downgrade, `decode(encodeV1WhenRepresentable(v2))` giữ ý nghĩa các trường biểu diễn được.
- Với order có phí vận chuyển khác 0 hoặc status cancelled, downgrade phải từ chối.
- Tổng không âm nếu các số đầu vào không âm; số dòng bằng kích thước mảng.
- Hai dòng có cùng `lineNo` bị từ chối, dù giá trị tiền đúng.
- Parser không sửa dữ liệu đầu vào; parse cùng input nhiều lần tạo cùng ngữ nghĩa.

Trong dự án thật, dùng thư viện property-based với **shrinking** để tìm input nhỏ nhất gây lỗi và lưu seed/reproducer. Một bộ sinh tự viết không chứng minh được đã bao phủ mọi lớp payload; nó bổ sung, không thay thế, fixtures độc lập và kiểm thử tích hợp.

## 12. Differential tests: so hai đường xử lý độc lập

Khi di trú, một cách tìm lỗi có giá trị là chạy **hai đường tính độc lập** và so sánh trên cùng dữ liệu nguồn.

~~~mermaid
flowchart LR
    A["Nguồn v1 / golden bytes"] --> B["Reader v1 + phép tính lịch sử"]
    A --> C["Migration v1→v2 + reader mới"]
    B --> D["Oracle và đối soát"]
    C --> D
    D --> E["Pass / diff có giải thích"]
~~~

Ví dụ viết phép tính v1 **độc lập với `migrateV1`**:

~~~ts
function legacyTotalFromV1(input: unknown): bigint {
  const raw = asRecord(input, "v1");
  if (raw.schemaVersion !== 1 || !Array.isArray(raw.items) ||
      raw.items.length > MAX_LINES) {
    throw new Error("Dữ liệu v1 không hợp lệ");
  }

  let sum = 0n;
  for (const item of raw.items) {
    const line = asRecord(item, "v1 item");
    const quantity = positiveInt(line.quantity, "quantity");
    const unit = moneyVnd(line.unitPriceVnd, "unitPriceVnd");
    sum += BigInt(quantity) * unit;
  }
  return sum;
}

const oldData: unknown = JSON.parse(goldenV1Json);
const originalTotal = legacyTotalFromV1(oldData);
const migratedTotal = totalVnd(migrateV1(oldData));

check(originalTotal === 320_000n, "oracle v1 tính tay");
check(migratedTotal === originalTotal, "migration không đổi tổng");
~~~

Ở production, đường legacy dùng làm oracle nên lấy từ một bản triển khai đã biết đúng/được kiểm chứng hoặc một công thức nghiệp vụ độc lập. Trong ví dụ này, cả hai vẫn dùng `moneyVnd` cho parsing và vì vậy **có thể chia sẻ lỗi trong hàm đó**; oracle tính tay từ golden và test miền tiền là lớp phòng vệ bổ sung.

**Không so sánh mọi trường theo byte** nếu migration cố ý đổi representation. Đối soát đúng có thể gồm:

| Dữ liệu | Kỳ vọng |
| --- | --- |
| ID đơn, revision | Giữ nguyên |
| Confirmed v1 | Ánh xạ thành status v2 |
| Số dòng và SKU/quantity/price | Bảo toàn theo thứ tự |
| Note v1 absent/null/text | Giữ ba trạng thái phân biệt |
| Shipping fee v1 | Bằng 0 theo hợp đồng lịch sử đã xác nhận |
| Tổng tiền VND | Bằng trước migration |
| Byte JSON và tên khóa | **Được phép khác** |
| Object identity / vị trí RAM | **Không phải** một phần của hợp đồng |

## 13. Kiểm thử tính idempotent và phiên bản ở storage

Một hàm đọc v1 thành domain v2 có thể thuần; nhưng **backfill database** có side effect. Nếu process crash giữa chừng, job phải chạy lại mà không làm mất cập nhật mới.

Ta phân biệt:

- `schemaVersion`: phiên bản hình dạng dữ liệu trên storage/wire.
- `revision` trong đơn: phiên bản **nghiệp vụ** của aggregate.
- `rowVersion` của storage: bộ đếm dùng so sánh-và-đổi (*compare-and-swap, CAS*) nếu thao tác lưu trữ cần khóa riêng.
- `migrationJobId`/checkpoint: xác định lần backfill và vị trí đã xử lý.
- `eventId`: định danh giao message; khác với revision.

### Mô hình thay đổi an toàn

~~~text
1. Đọc (id, schemaVersion=1, rowVersion=v, payload).
2. Validate payload; migrate v1→v2 trong bộ nhớ.
3. So sánh với fixture/oracle hoặc kiểm tra bất biến.
4. UPDATE có điều kiện:
   WHERE id = id AND schema_version = 1 AND row_version = v
5. Nếu cập nhật 1 dòng: thành công, row_version tăng.
6. Nếu cập nhật 0 dòng: đối tượng đã đổi; đọc lại/skip/retry
   theo chính sách, không ghi đè mù.
7. Ghi checkpoint sau khi tác động đã bền hoặc dùng transaction
   thích hợp để không đánh dấu hoàn tất quá sớm.
~~~

SQL minh họa (trong một DB hỗ trợ transaction theo thiết kế):

~~~sql
UPDATE order_documents
SET
    schema_version = 2,
    payload_json = :validated_v2_json,
    row_version = row_version + 1
WHERE id = :order_id
  AND schema_version = 1
  AND row_version = :observed_row_version;
-- Kiểm tra số dòng affected = 1.
-- Nếu = 0, KHÔNG ghi bản cũ đè lên bản mới.
~~~

Ở lần chạy thứ hai, bản ghi đã có `schema_version = 2` nên câu lệnh không cập nhật. Đây là một phần của **idempotent backfill**. Nếu dữ liệu v2 chưa được tạo đúng hoặc lần trước ghi dở ngoài transaction, chỉ “thấy version 2 thì bỏ qua” sẽ không đủ; phải có validation và checksum/progress theo hợp đồng.

Nếu cập nhật domain trong lúc backfill, `rowVersion` đảm bảo worker migration đọc dữ liệu cũ không ghi đè snapshot mới. Transaction/DB constraint phải bảo vệ atomicity của UPDATE; kiểm tra `rowVersion` trong application mà không có điều kiện UPDATE **không ngăn race**.

### Kiểm thử fault injection

| Tình huống chèn lỗi | Kỳ vọng |
| --- | --- |
| Crash trước UPDATE | Không có bản ghi v2 dở dang; chạy lại hợp lệ |
| Crash sau UPDATE, trước checkpoint | Chạy lại không ghi đè; nhận biết v2 đã được tạo |
| Hai worker migrate cùng một order | Tối đa một CAS thành công tại rowVersion cũ |
| Client mới cập nhật order khi job đang tính | CAS cũ thất bại, không mất ghi của client |
| Retry event đã xuất bản | Consumer bỏ trùng hoặc UPSERT theo version |
| Dữ liệu v1 không thể parse | Quarantine có lý do, không “mặc định hóa” tùy tiện |
| Quay lại bản writer cũ | Không ghi đè dữ liệu v2 nếu không có chuyển đổi về v1 hợp lệ |
| Hết thời gian chờ | Công việc chờ được retry có kiểm soát, không tăng unbounded in-flight |

**Vấn đề checkpoint:** nếu checkpoint và UPDATE nằm ở hai hệ khác nhau, không mặc nhiên có một transaction xuyên cả hai. Có thể thiết kế backfill idempotent với CAS, checkpoint bảo thủ và cơ chế chạy lại. Đừng hứa “exactly once” chỉ nhờ một cờ đã xử lý trong RAM.

## 14. Dữ liệu bất đồng bộ và compatibility test khi event đến muộn

Để phát triển schema trên event stream, một bộ test phải xét **dữ liệu đến không theo thứ tự triển khai**:

~~~mermaid
sequenceDiagram
    participant W1 as Writer v1
    participant W2 as Writer v2
    participant Q as Queue
    participant R2 as Reader v2
    W1->>Q: Event v1 trước khi nâng cấp
    W2->>Q: Event v2 sau khi nâng cấp
    Q-->>R2: Event v2
    Q-->>R2: Event v1 đến muộn
    Note over R2: Decode theo schema từng message và check aggregate revision
~~~

Một reader mới phải **đọc cả wire v1 và v2** trong thời gian chuyển tiếp. Nếu hệ thống dùng **transactional outbox**, writer ghi thay đổi nguồn và bản ghi outbox trong cùng transaction, nhưng publisher có thể giao event lặp; consumer vẫn cần idempotency và version guard. Việc **decode được** không đồng nghĩa có thể **áp dụng** cả hai event vào projection theo thứ tự đến:

- Nếu event v1 mang order revision 8 còn event v2 mang revision 9, consumer không được để event v1 làm lùi state về revision 8.
- Nếu event v1 và v2 cùng revision nhưng khác summary, đó là xung đột cần kiểm tra.
- Nếu event là delta thay vì full snapshot, phải có log offset, version gap và luật replay phù hợp.
- Nếu payload v2 có trạng thái v1 không hiểu, không nên gửi nó cho reader v1 rồi trông chờ reader ấy “bỏ qua trường lạ”.

### Test ma trận phiên bản trên pipeline

Cần mô phỏng ít nhất:

1. R1 nhận v1 (đúng).
2. R2 nhận v1 (migrate đúng).
3. R2 nhận v2 (đúng).
4. R1 nhận v2 (từ chối rõ hoặc được chuyển đổi có điều kiện).
5. R2 nhận v2 rồi v1 cũ (không lùi revision).
6. R2 nhận duplicate message cùng `eventId` (không cộng số lần hai).
7. R2 nhận hai message cùng version khác payload (báo conflict).
8. R2 restart rồi replay queue (khôi phục checkpoint/đánh dấu đã xử lý).
9. Một event dùng schema ID không tồn tại trong registry (quarantine/fetch/retry theo chính sách).
10. Một event quá lớn, bị cắt hoặc không đúng encoding (không làm chết toàn consumer).

**Ghi nhớ:** không có một chính sách chung “bỏ qua tất cả event lỗi”. Với dữ liệu quan trọng, phải lưu dấu vết lỗi, phân loại retryable/permanent, tránh retry vô hạn và theo dõi dead-letter queue có trách nhiệm.

## 15. Kiểm thử format nhị phân và schema registry

JSON có thể mang tên trường ngay trong payload; giao thức nhị phân thường phụ thuộc vào schema/tag/descriptor được phân phối riêng hoặc nhúng trong container. Vì vậy, bộ test tương thích phải thêm các lớp kiểm tra theo định dạng.

### Protocol Buffers

Một số trường hợp quan trọng:

- Reader cũ gặp field number mới: xử lý unknown fields có đúng quy tắc runtime không?
- **Không tái sử dụng field number** cho ngữ nghĩa không tương thích.
- Đổi field type/wire type có làm reader cũ diễn giải sai hoặc mất dữ liệu không?
- `optional`, `oneof` và scalar với implicit presence có giữ được khác biệt giữa **không gửi** và **gửi giá trị mặc định** theo mong muốn không?
- Enum value mới: reader cũ xử lý ra sao, có vô tình coi là trạng thái an toàn khác không?
- Dữ liệu được encode/parse qua nhiều ngôn ngữ và phiên bản runtime khác nhau có giữ đúng trường không?

Ví dụ: một field `quantity = 0` có thể khác với trường không có mặt. Nếu schema dùng proto3 scalar với **implicit presence**, chỉ đọc số 0 có thể không biết writer đã gửi trường hay chưa. Khi hợp đồng cần presence, dùng cơ chế explicit presence phù hợp rồi viết golden test cho cả hai trường hợp.

### Avro

Thử cụ thể tổ hợp:

- Writer schema v1 + reader schema v1.
- Writer schema v1 + reader schema v2 có default hợp lệ.
- Writer schema v2 + reader schema v1 theo quy tắc resolution.
- Union có `null` và trường thiếu; reader default có được áp dụng **đúng lúc**?
- Field đổi tên/type; có alias hoặc resolution hợp lệ không?

**Đừng coi reader default là “writer đã lưu giá trị mặc định”.** Đây là quy tắc đọc khi writer schema không có trường; cần test việc re-encode/backfill có giữ ý nghĩa mong muốn.

### Nhị phân layout cố định, Arrow/Parquet

Với layout byte tự thiết kế, cần test **magic, version, byte order, offset, length prefix, record count, alignment** và khả năng trả về lỗi khi nhận short read/trailing bytes. `DataView` khi đọc một `Uint8Array.subarray` phải dùng đúng `byteOffset`/`byteLength` của view, không giả định buffer bắt đầu ở byte 0.

Với Arrow IPC/Parquet hoặc file cột có schema metadata, cần test **cột thiếu, nullable bitmap, vector length, kiểu số, compression, schema evolution, row group/batch boundaries**. Một file có thể giải nén được nhưng ghép sai `quantity[i]` và `unitPrice[i]`; test dữ liệu miền phải bắt lỗi này.

### Schema registry và checksum

Nếu message dùng `schemaId`, test cả trường hợp ID chưa cache, registry tạm lỗi, schema ID không biết và rollback. `schemaId`/checksum **không phải chữ ký xác thực**; nếu nguồn không đáng tin, kiểm tra authentication/authorization và integrity phù hợp. Không tải schema tùy ý từ địa chỉ do payload cung cấp nếu chưa có cơ chế tin cậy.

## 16. Migration sang SoA, batch và SIMD phải giữ bất biến

Một pipeline có thể decode `OrderV2[]`, rồi tạo cột số cho phép tính tổng. Lỗi thường gặp không nằm ở parser JSON mà ở **phép chuyển layout**: sắp xếp một cột nhưng quên cột kia, trộn các phiên bản hoặc dùng `0` thay cho missing.

Ví dụ chỉ dùng những dòng đã có **giá không âm** và `quantity` an toàn. Để giữ chính xác tiền lớn, mảng `bigint[]` được dùng thay vì ép về `Float64Array`:

~~~ts
type LineColumns = Readonly<{
  quantities: Int32Array;
  pricesVnd: readonly bigint[];
}>;

function toLineColumns(order: OrderV2): LineColumns {
  const quantities = new Int32Array(order.lines.length);
  const pricesVnd: bigint[] = new Array(order.lines.length);

  for (let i = 0; i < order.lines.length; i++) {
    const line = order.lines[i]!;
    // Int32Array chỉ giữ đúng quantity trong miền signed 32-bit.
    if (line.quantity > 0x7fff_ffff) {
      throw new Error("quantity không biểu diễn được bằng Int32");
    }
    quantities[i] = line.quantity;
    pricesVnd[i] = line.unitPriceVnd;
  }

  return {
    quantities,
    pricesVnd: Object.freeze(pricesVnd),
  };
}

function lineTotalFromColumns(columns: LineColumns): bigint {
  if (columns.quantities.length !== columns.pricesVnd.length) {
    throw new Error("Số dòng của các cột không khớp");
  }
  let sum = 0n;
  for (let i = 0; i < columns.quantities.length; i++) {
    const qty = columns.quantities[i]!;
    if (qty <= 0) throw new Error("quantity không hợp lệ");
    sum += BigInt(qty) * columns.pricesVnd[i]!;
  }
  return sum;
}

const cols = toLineColumns(historical);
check(
  lineTotalFromColumns(cols) + historical.shippingFeeVnd
    === totalVnd(historical),
  "SoA không làm đổi tổng tiền"
);
~~~

**Caveat:** `Readonly<LineColumns>` không đóng băng phần tử `Int32Array`. Nếu một worker khác sửa `quantities` trong lúc tính, kết quả có thể đổi. Test đúng còn cần kiểm tra **quyền sở hữu buffer, snapshot, ranh giới công bố** khi dùng concurrency hoặc buffer pooling.

### Những phép thử phù hợp với DOP

- **AoS ↔ SoA differential:** cùng snapshot nguồn phải cho cùng kết quả sau khi chiếu cột.
- **Partition/batch invariance:** chia lô khác nhau vẫn phải giữ tổng toàn tập theo hợp đồng số học (với `bigint` không tràn trong miền ví dụ).
- **Cross-chunk identity:** không mất/đếm trùng `orderId` hay `lineNo` khi merge.
- **Field presence:** nếu một trường có thể thiếu, biểu diễn cột phải có validity bitmap/trạng thái; `0` không mặc định bằng “vắng”.
- **ECS:** component version và slot/ID alignment giữ nguyên sau migration và compaction.
- **SIMD:** phép xử lý vector phải trả kết quả tương đương reference implementation, kể cả phần đuôi không đủ một vector, số âm, overflow hoặc dữ liệu không hợp lệ theo hợp đồng.

Cần tách rõ mục tiêu: migration đúng về ngữ nghĩa, layout đúng về dữ liệu, và tối ưu đúng về hiệu năng là **ba phép kiểm tra khác nhau**.

## 17. Kiểm thử hệ thống khi deploy nhiều phiên bản

Một lộ trình phổ biến:

~~~mermaid
flowchart LR
    A["1. Chốt schema và oracle"] --> B["2. R2 đọc v1/v2"]
    B --> C["3. Phát hành W2 có điều kiện"]
    C --> D["4. Backfill + dual-read/replay"]
    D --> E["5. Đối soát và giám sát"]
    E --> F["6. Contract v1 khi an toàn"]
~~~

Trước mỗi bước, cần có **điều kiện cho phép tiếp tục**:

| Giai đoạn | Điều kiện PASS trước khi đi tiếp |
| --- | --- |
| Chốt hợp đồng | Ma trận reader/writer, migration policy và ví dụ lỗi đã review |
| Triển khai reader mới | Golden v1/v2, negative tests và dashboard lỗi parser PASS |
| Bật writer v2 | Không còn reader bắt buộc chỉ nhận v1, hoặc có gateway downgrade không mất dữ liệu |
| Chạy backfill | CAS/idempotency/fault injection PASS, backup/rollback sẵn sàng |
| Đối soát | Count, ID, tổng tiền, version, tỷ lệ lỗi/quarantine đạt ngưỡng đã xác định |
| Ngừng hỗ trợ v1 | Không còn dữ liệu lịch sử/retry/queue/client cần v1 trong thời hạn retention |

Một **rollback code** không tự rollback schema hoặc xóa các bản ghi v2 đã tồn tại. Nếu quay về writer/reader v1 trong khi storage đã có v2, có thể gây mất dữ liệu hoặc không đọc được. Chiến lược rollback cần phân biệt **tạm dừng phát dữ liệu mới**, **giữ reader hai phiên bản** và **khôi phục dữ liệu**.

### Canary, shadow và dual-write

- **Canary:** bật writer v2 cho một tập nhỏ producer/tenant được cho phép, theo dõi kết quả và lỗi.
- **Shadow read:** reader mới xử lý bản sao dữ liệu và so sánh với đường cũ, **không ghi side effect** của shadow lên production.
- **Dual-write:** ghi cả v1 và v2 theo một cơ chế được kiểm soát; rất dễ lệch nếu một phía thành công và phía kia thất bại.
- **Replay:** phát lại message lịch sử vào một môi trường thử nghiệm cách ly để kiểm tra parser/consumer mới.

Shadow và replay cần **ẩn danh dữ liệu nhạy cảm**, cô lập lệnh thanh toán/email/thông báo, giới hạn tải và giữ trace phục vụ đối soát.

## 18. Đo hiệu năng mà không bỏ qua tính đúng

Thay đổi format và schema có thể làm đổi đường đi dữ liệu:

\[
T_{\text{pipeline}} \approx
T_{\text{decode}}+
T_{\text{validate}}+
T_{\text{migrate}}+
T_{\text{project}}+
T_{\text{query}}+
T_{\text{encode}}.
\]

Đây là mô hình chi phí theo giai đoạn, **không phải công thức wall-clock chính xác** nếu các bước chồng lấn theo worker hoặc I/O bất đồng bộ.

Nên đo:

| Metric | Mục đích |
| --- | --- |
| Thời gian parse v1/v2, p50/p95/p99 | Nhận biết version nào tốn CPU hoặc tail latency |
| Thời gian validate và migrate | Tìm chỗ đắt hơn so với chỉ decode |
| Số byte wire, sau nén và trước nén | Chi phí mạng/lưu trữ |
| Allocation, live heap/RSS, GC | Ảnh hưởng object/array trung gian |
| Tốc độ backfill (bản ghi/s) | Thời gian vận hành job |
| Tỷ lệ CAS conflict/retry | Mức cạnh tranh với workload ghi thật |
| Lag của projection/consumer | Dữ liệu đọc có bắt kịp nguồn không |
| Số payload lỗi theo lý do | Có writer phát schema sai hoặc bị tấn công không |
| Count/total/version diff | Kiểm soát tính đúng của dữ liệu |
| Thời gian và chi phí rollback/rebuild | Khả năng phục hồi khi migration lỗi |

### Benchmark công bằng

1. So sánh **cùng snapshot dữ liệu và cùng output domain**.
2. Thử batch 1, 100, 10.000 và sát giới hạn; có mẫu rỗng, null, nhiều dòng và tiền lớn.
3. Đo codec riêng và **end-to-end decode→validate→migrate→query→encode**.
4. Warm-up runtime, chạy nhiều vòng, kiểm tra kết quả sau mỗi vòng và lưu cấu hình máy/runtime.
5. Đo hệ có client cũ, job backfill và consumer chạy đồng thời.
6. Ghi nhận CPU, allocation, GC, memory, throughput, p95/p99 và tỷ lệ lỗi.
7. Không bỏ qua chi phí cập nhật projection, checkpoint, version check, chuyển AoS/SoA và retry.
8. Khi tối ưu bằng batch/SIMD, luôn đối chiếu với reference implementation độc lập.

**Không so JSON decode thành object với binary decode chỉ lấy một số rồi tuyên bố định dạng thứ hai nhanh hơn toàn diện.** Hai bên đã thực hiện **khối lượng công việc khác nhau**. Có thể trình bày hai benchmark riêng: **cùng DTO đầu ra** và **direct aggregation** nếu đó là yêu cầu sản phẩm.

## 19. Checklist QA trước khi đánh dấu migration thành công

Dưới đây là checklist rút gọn có thể đưa vào kế hoạch kiểm thử:

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Có ma trận reader/writer? | PASS/FAIL của mọi tổ hợp còn được hỗ trợ |
| Có golden bytes từ dữ liệu cũ? | Fixture độc lập, version schema và kỳ vọng miền |
| Có test absent/null/0/false/empty? | Kết quả và policy rõ theo version |
| Có test round-trip và test độc lập? | Domain equality + oracle tính tay/differential |
| Có lỗi input được từ chối? | Version, length, UTF-8, tiền, enum, duplicate ID |
| Có kiểm tra tương thích nhị phân? | Field tag/unknown/presence/schemaId/endianness nếu áp dụng |
| Có thử retry/crash/concurrent update? | Fault injection, CAS, checkpoint, replay |
| Có phương án rebuild/rollback? | Runbook và bài test khôi phục trên dữ liệu mẫu |
| Có đối soát theo version? | Count, totals, IDs, snapshots và lag |
| Có kiểm tra output sau projection? | AoS/SoA, cột cùng độ dài, ownership, ID/slot |
| Có đo chi phí toàn pipeline? | CPU, memory, latency, throughput, backfill |
| Có người chịu trách nhiệm duyệt? | Quyết định về bất biến và ngưỡng chấp nhận đã ghi nhận |

### Các sai lầm thường gặp

- Chỉ kiểm tra `JSON.parse` không ném lỗi, bỏ qua validation.
- Sinh expected fixture từ chính encoder đang thử.
- Quá tin round-trip khi encoder và decoder có thể mắc cùng lỗi.
- Dùng default v1 cho bản ghi v2 bị hỏng.
- Bỏ dấu presence bằng cách gộp `null` và trường thiếu.
- Ép tiền lớn thành `number`, gây mất precision.
- Nâng writer trước khi toàn bộ reader cần thiết hỗ trợ.
- Dùng version của message thay cho revision của aggregate.
- Backfill bằng UPDATE không có CAS, làm mất update đồng thời.
- Cho rằng broker giao đúng một lần nên consumer không cần idempotency.
- So sánh output theo byte dù migration chủ đích đổi schema, hoặc chỉ so tổng mà bỏ sót ID/trạng thái/thứ tự.
- Xem schema registry/checksum là bảo vệ xác thực và phân quyền.
- Kết luận tốc độ từ một microbenchmark không tính chi phí migrate/validation.
- Tối ưu layout thành SoA rồi để cột mất thẳng hàng hoặc bị sửa qua alias.
- Xóa parser v1 khi vẫn còn event/file lịch sử hoặc client cũ cần replay.

## 20. Bài tập vận dụng

**Bài 1 — Ma trận phiên bản.** Vẽ ma trận W1/W2 và R1/R2 theo bài, rồi thêm R3 chỉ đọc v3. Khi nào phép phát hành W2 sẽ làm gián đoạn một client R1? Đề xuất thứ tự triển khai an toàn.

**Bài 2 — Golden và oracle độc lập.** Với đơn O-101, tính tay `2×120000+1×80000=320000`. Viết fixture v1 và kỳ vọng miền v2; giải thích tại sao không lấy `encodeV2Json(migrateV1(...))` làm “golden” đầu vào độc lập.

**Bài 3 — Absent, null, empty.** Tạo ba v1 payload lần lượt không có `note`, có `note:null` và `note:""`. Giải thích kết quả parser. Vì sao đổi cả ba thành `null` khi di trú làm mất thông tin?

**Bài 4 — Validation tiền chính xác.** Thử `unitPriceVnd` với `"0"`, `"01"`, `"-10"`, `"12.5"`, `"9007199254740993"` và giá trị số JSON. Trường hợp nào được nhận theo `moneyVnd`? Vì sao chuỗi tiền lớn không nên đi qua `Number`?

**Bài 5 — Round-trip.** Tạo order v2 có ba dòng, `shippingFeeVnd="25000"` và `note.kind="text"`. Kiểm tra `parseV2 → encodeV2Json → decodeOrderJson` giữ nghĩa tất cả trường, không chỉ tổng tiền.

**Bài 6 — Downgrade.** Kiểm thử `encodeV1WhenRepresentable` cho draft/confirmed có shipping 0 và lineNo 1,2; rồi cho cancelled, phí khác 0 và lineNo 10,20. Tại sao “chỉ bỏ trường mới” không phải downgrade tương thích?

**Bài 7 — Test lỗi wire.** Thử payload UTF-8 sai, JSON cắt giữa chuỗi, 2 MiB+1 byte, unknown version và malformed list. Đề xuất lớp nào từ chối trước để tiết kiệm CPU/RAM. Tại sao hậu xử lý object không nhận biết được duplicate keys của JSON text?

**Bài 8 — Property-based.** Dùng `pseudoRandom` tạo 1.000 đơn hợp lệ với seed cố định. Viết ba property: round-trip, tổng sau decode, tính không đổi của tổng khi hoán vị dòng. Sau đó cho một ca thất bại và mô tả cách lưu seed/fixture thu nhỏ.

**Bài 9 — Differential.** Viết một hàm tính tổng trực tiếp từ v1 độc lập với `migrateV1`, so với `totalVnd(migrateV1(v1))`. Nêu vì sao hai hàm chia sẻ cùng helper vẫn có thể cùng sai và cần thêm oracle tính tay.

**Bài 10 — CAS khi backfill.** Hai worker cùng đọc `rowVersion=5`. Worker A UPDATE thành v2 thành công, worker B chạy tiếp. B phải làm gì? Nếu application cập nhật đơn nghiệp vụ lên rowVersion 6 trong lúc migration đang tính, vì sao UPDATE không điều kiện gây mất dữ liệu?

**Bài 11 — Restart và retry.** Job đã migrate 90.000/100.000 bản ghi rồi crash trước khi ghi checkpoint mới. Thiết kế chạy lại với `schemaVersion`, `rowVersion` và idempotent update. Nếu một bản ghi không thể parse, hãy mô tả quarantine và cách tiếp tục mà không coi toàn job đã hoàn tất.

**Bài 12 — Event đến muộn.** Consumer nhận order revision 9 trước revision 8, rồi nhận lặp revision 9. Đề xuất luật áp dụng nếu event là full snapshot, sau đó giải thích vì sao cùng luật không thể áp dụng máy móc nếu event là delta.

**Bài 13 — Protobuf/Avro presence.** Với trường nguyên `retryLimit=0`, phân biệt không gửi với gửi 0 khi dùng proto3 implicit presence; đề xuất cơ chế explicit presence. Với Avro, nêu khi nào reader default được dùng và vì sao nó không tạo ra sự kiện lịch sử mới.

**Bài 14 — SoA và tính đúng.** Sau migration, tạo cột `Int32Array quantities` và `bigint[] pricesVnd`. So sánh tổng với reference AoS, thử hoán vị riêng một cột và kiểm tra test có bắt sai không. Vì sao `Readonly<LineColumns>` không tự bảo vệ buffer khỏi alias?

**Bài 15 — Kế hoạch release.** Viết checklist canary/shadow, migration có checkpoint, đo diff, rollback và điều kiện gỡ reader v1. Nêu ít nhất năm metric bắt buộc trước khi cho phép writer v2 trở thành mặc định.

## Ghi nhớ

**Kiểm thử tương thích không dừng ở việc decoder đọc được byte.** Hãy kiểm chứng **schema, ý nghĩa, tính toán, phiên bản, sự hiện diện của trường, khả năng khôi phục và hành vi khi nhiều phiên bản cùng chạy**. Kết hợp **golden fixtures độc lập**, **ma trận reader/writer**, **negative tests**, **round-trip**, **property/metamorphic tests**, **oracle nghiệp vụ** và **fault injection** để không phụ thuộc vào một loại bằng chứng duy nhất.

Trong Data Oriented Programming, migration nên là **phép biến đổi dữ liệu có hợp đồng rõ**, tách khỏi lệnh ghi và cơ chế lưu trữ; thao tác backfill có side effect phải có **CAS/idempotency/checkpoint**. Khi chuyển sang SoA, ECS, batch hoặc SIMD, tiếp tục so với representation tham chiếu và bảo vệ quyền sở hữu vùng nhớ. **Một schema mới chỉ thực sự tương thích khi dữ liệu cũ được hiểu đúng và dữ liệu mới không làm sai các reader còn được hỗ trợ.**
