# Giảm trạng thái trung gian và các bước chuyển đổi biểu diễn

> **Chương:** Thiết kế theo dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Giữ một luồng dữ liệu có hợp đồng rõ ràng, tránh tạo những bản sao/trạng thái chỉ dùng một lần, và chỉ chuyển biểu diễn khi có lý do về ngữ nghĩa, ranh giới tin cậy, hiệu năng hoặc quyền sở hữu.

Một hệ thống xử lý đơn hàng có thể nhận JSON, chuyển sang object, chuyển thành một lớp entity, chuyển sang DTO khác, lọc thành mảng mới, tạo mảng sau tính giá, gom nhóm vào một tập khác, rồi tuần tự hóa thành JSON. Từng bước nhìn riêng đều có thể hợp lệ. Nhưng khi ghép lại, chương trình có thể:

- Cấp phát rất nhiều object và buffer trung gian.
- Quét lặp lại cùng vùng dữ liệu lớn, tăng lưu lượng qua cache và áp lực garbage collector (GC).
- Làm dữ liệu lệch nhau khi có nhiều bản sao của cùng một trạng thái.
- Bắt buộc đồng bộ nhiều mô hình định danh, đơn vị và trạng thái.
- Khó kiểm tra thời điểm một bản ghi đã được xác thực, tính toán, lưu hoặc công bố.
- Thêm chi phí chuyển kiểu không cần thiết giữa JSON, object, mảng số, hàng/cột, mã hóa nhị phân và mô hình lưu trữ.

Giải pháp **không phải xóa tất cả các biến trung gian**. Một bước xác thực dữ liệu, một snapshot dùng cho transaction, một bộ đệm có quyền sở hữu riêng hoặc một DTO bảo vệ API có thể là **ranh giới quan trọng cần giữ**. Mục tiêu là phân biệt **trạng thái có ý nghĩa và vòng đời rõ ràng** với **dữ liệu tạm chỉ tồn tại do cách triển khai**.

Trong **Data-Oriented Programming (DOP)**, ta mô tả dữ liệu bằng hợp đồng tường minh, tách xử lý khỏi mô hình dữ liệu và giảm trạng thái biến đổi chia sẻ khó suy luận. Khi đi vào hiệu năng, việc loại bỏ những phép chuyển đổi và bản sao không cần thiết còn giúp tăng **tính cục bộ bộ nhớ**, hỗ trợ xử lý theo lô, bố trí AoS/SoA, ECS và SIMD. Tuy nhiên, **tính đúng đắn và ranh giới sở hữu dữ liệu luôn đứng trước việc tiết kiệm vài lần cấp phát**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **biểu diễn dữ liệu**, **trạng thái nghiệp vụ** và **trạng thái trung gian để tính toán**.
2. Vẽ bản đồ pipeline để nhận ra các lần chuyển biểu diễn, quét dữ liệu, tạo object/buffer và đồng bộ giữa các bản sao.
3. Tìm những bước `map`, `filter`, `project` và `reduce` có thể hợp nhất (*fusion*) hoặc thực hiện theo luồng (*streaming*) mà vẫn giữ cùng ngữ nghĩa.
4. Tính sơ bộ dung lượng buffer trung gian và số byte đọc/ghi ở mức thuật toán; không nhầm con số đó với băng thông DRAM đo được.
5. Viết ví dụ TypeScript xử lý một danh sách dòng đơn hàng bằng **dữ liệu vào đã xác thực**, tích lũy kết quả trong một workspace cục bộ và trả snapshot theo hợp đồng.
6. Nhận ra những phép tối ưu nguy hiểm khi có tác dụng phụ, thứ tự sự kiện, ngoại lệ, làm tròn số hoặc trạng thái được dùng đồng thời.
7. Giải thích khi nào chuyển từ JSON/DTO sang typed array/SoA là đáng giá và khi nào việc chuyển đi–chuyển lại làm mất lợi ích.
8. Thiết kế benchmark và kiểm thử so sánh phiên bản nhiều giai đoạn với phiên bản giảm trung gian, bao gồm peak memory và tính lặp lại.

## 2. Ba loại “trạng thái” không nên đánh đồng

Trong chủ đề này, **trạng thái** có thể mang ba nghĩa khác nhau.

| Loại | Ví dụ | Có nên giữ? |
| --- | --- | --- |
| **Trạng thái nghiệp vụ** | Đơn đang chờ thanh toán, đã thanh toán, đã giao | Có, nếu là sự thật nghiệp vụ cần quản lý và truy vết |
| **Trạng thái của hợp đồng xử lý** | Đầu vào chưa xác thực → dữ liệu đã xác thực; transaction đã commit | Có, khi phân biệt này bảo vệ bất biến hoặc quyết định bước tiếp |
| **Trung gian triển khai** | Mảng `filteredRows` chỉ dùng để gọi `map` một lần; object chỉ đổi tên trường rồi bỏ | Có thể bỏ nếu không đổi hành vi và không gây mất khả năng quan sát cần thiết |

Bỏ mảng trung gian **không có nghĩa** bỏ trạng thái `paid` hoặc bỏ kiểm tra quyền sở hữu đơn. Ngược lại, thêm một giai đoạn `ValidatedOrder` có thể làm kiến trúc **an toàn hơn**, dù nhìn trên sơ đồ có thêm một bước.

### 2.1. Vòng đời quan trọng hơn số lượng biến

Hai biến cục bộ như `sum` và `count` có thể được cập nhật trong một vòng lặp, nhưng không có bên ngoài nào giữ tham chiếu, không có I/O và kết quả cuối được công bố một lần. Đây là mutation **có phạm vi sở hữu rõ**.

Ngược lại, một object được gọi là “immutable” nhưng bị sao chép ở hàng chục module, rồi mỗi module tự tính lại thông tin dẫn xuất, có thể gây chi phí và **trạng thái lệch nhau về ý nghĩa**.

Cần hỏi: *Ai tạo dữ liệu? Ai được sửa? Ai có thể quan sát? Nó tồn tại đến khi nào? Dữ liệu nào là nguồn sự thật?*

## 3. Vẽ bản đồ luồng dữ liệu trước khi tối ưu

Giả sử API nhận nhiều đơn hàng đã xác thực, tổng hợp thành tiền những dòng được xác nhận và xuất bảng tóm tắt.

Một pipeline có thể có:

```text
Request JSON
  → parse
  → validate
  → Order objects
  → filteredRows[]
  → pricedRows[]
  → groupedTotals Map
  → summaryObjects[]
  → response DTO
  → JSON
```

Sơ đồ này chưa nói bước nào thừa. Ta cần đánh dấu **ranh giới cần thiết** và **trung gian có thể thay thế**:

```mermaid
flowchart TD
    A["HTTP JSON chưa tin cậy"] --> B["Parse + validation theo hợp đồng"]
    B --> C["Các dòng đã xác thực"]
    C --> D["Lọc: filteredRows[]"]
    D --> E["Tính: pricedRows[]"]
    E --> F["Nhóm: Map tổng tiền"]
    F --> G["Project + sắp xếp DTO"]
    G --> H["Serialize JSON"]
    B -. "Ranh giới tin cậy cần giữ" .-> C
    C -. "Có thể fusion khi các phép độc lập" .-> F
    F -. "Snapshot đầu ra cần rõ hợp đồng" .-> G
```

Những điểm cần ghi vào bản đồ:

- **Kích thước:** số phần tử \(N\), byte một phần tử và sức chứa dự phòng.
- **Số lượt duyệt:** mỗi phép `map/filter/reduce/sort` đi qua bao nhiêu bản ghi?
- **Bản sao:** thao tác nào tạo array/object/buffer mới?
- **Chuyển biểu diễn:** JSON → object → domain → column buffer → DTO, mỗi lần có cần không?
- **Tác dụng phụ:** bước nào gọi DB, mạng, clock, phát event hoặc cập nhật trạng thái chia sẻ?
- **Bất biến:** bước nào xác nhận kiểu, quyền, đơn vị, định danh và khả năng tính toán?
- **Điều kiện materialize:** có cần sort, random access, replay, checkpoint hoặc kết quả lưu bền vững không?

**Không nên tối ưu một pipeline khi chưa biết lần chuyển đổi nào thật sự tốn thời gian hoặc tạo rủi ro.** Một bước parser hơi dài nhưng đảm bảo không dữ liệu độc hại nào vào domain có thể là một chi phí hoàn toàn chính đáng.

## 4. Biểu diễn dữ liệu và lý do phải chuyển biểu diễn

Một thực thể có thể xuất hiện dưới nhiều dạng:

| Ranh giới | Biểu diễn thường gặp | Lý do tồn tại |
| --- | --- | --- |
| Mạng HTTP | Byte UTF-8 chứa JSON hoặc định dạng nhị phân | Tương thích giao thức và client |
| API boundary | Request DTO được kiểm tra từ `unknown` | Phân quyền trường, giới hạn kích thước, loại bỏ dữ liệu sai |
| Domain/application | Record với kiểu và bất biến đã xác nhận | Tính toán/nghiệp vụ rõ nghĩa |
| Kernel số | `Float32Array` / `Float64Array` / SoA | Cục bộ bộ nhớ, batch, SIMD khi phù hợp |
| Persistence | Row/document/event | Chỉ mục, transaction, lưu bền vững |
| Response boundary | Output DTO / canonical serialization | Trường được phép công bố, kiểu số và phiên bản API |

Chuyển biểu diễn có thể là **bắt buộc** hoặc **có mục đích**:

- Byte JSON thành dữ liệu có cấu trúc là cần thiết để đọc payload.
- `unknown` thành `ValidatedCommand` bảo vệ biên tin cậy.
- `bigint` thành chuỗi thập phân khi gửi JSON tránh mất độ chính xác số nguyên.
- Domain record thành **DTO allowlist** tránh lộ trường nội bộ.
- Danh sách object thành SoA một lần có thể đáng giá nếu thực hiện nhiều vòng tính số nặng.

Điều cần tránh là **đi qua nhiều dạng tương đương chỉ vì từng tầng thích một tên object khác**, đặc biệt khi mỗi phép chuyển đổi sao chép toàn bộ danh sách mà không bổ sung bất biến hay khả năng cần thiết.

### 4.1. Chuyển biểu diễn không đồng nghĩa với đổi schema

Đổi biểu diễn từ array of objects sang typed array có thể giữ nguyên các giá trị logic. Đổi từ `totalMinor` sang `totalMajor` lại thay **đơn vị**. Đổi từ ID có phân biệt chữ hoa thành ID viết hoa có thể làm đổi **định danh**. Hai trường hợp sau đòi hợp đồng nghiệp vụ, không phải chỉ tối ưu bộ nhớ.

### 4.2. Bản sao có thể là yếu tố bảo vệ

Một snapshot được sao chép tại biên giúp tách vùng dữ liệu mutable của client/worker khỏi miền tính toán. **Bỏ bản sao** để “zero-copy” mà không xác định ownership có thể khiến input bị sửa giữa chừng hoặc đầu ra thay đổi sau khi đã công bố.

Vì vậy, nên ưu tiên **giảm chuyển đổi dư thừa giữa các ranh giới đáng tin cậy**, thay vì bỏ mọi sao chép bất kể hoàn cảnh.

## 5. Một tiêu chí đơn giản: “Tạo xong để làm gì?”

Với mỗi mảng hoặc object trung gian, hãy hỏi:

1. Có dùng nhiều lần, cần truy cập ngẫu nhiên hoặc cần giữ thứ tự riêng không?
2. Có được lưu, gửi qua ranh giới, kiểm toán hoặc trả lại khi lỗi không?
3. Có biểu diễn một bất biến mới đã được xác minh không?
4. Có cần tồn tại đồng thời với dữ liệu cũ vì transaction, concurrency hoặc rollback không?
5. Nếu bỏ nó, có thay đổi thứ tự tính, cách làm tròn, điều kiện lỗi, khả năng retry hoặc xử lý tác dụng phụ không?
6. Dữ liệu đó chiếm bao nhiêu byte và sống đủ lâu để tạo áp lực cache/GC không?

Nếu cả sáu câu hỏi đều không cho thấy giá trị và nó chỉ được duyệt đúng một lần để tạo tập tiếp theo, **fusion hoặc xử lý theo luồng có thể phù hợp**.

Nhưng nếu mảng ấy là đầu vào cho phép `sort`, cần nhiều pass, dùng làm checkpoint hoặc là snapshot nhất quán, việc materialize có thể là chủ ý đúng.

## 6. Các phép biến đổi dễ hợp nhất

Một chuỗi hàm thường gặp:

```typescript
const answer = records
  .filter(predicate)
  .map(project)
  .reduce(reducer, initialValue);
```

Trong nhiều trường hợp, có thể thay bằng một vòng lặp:

```typescript
let state = initialValue;

for (const record of records) {
  if (!predicate(record)) continue;
  state = reducer(state, project(record));
}

const answer = state;
```

Ví dụ này chỉ hợp lệ khi:

- `predicate`, `project` và `reducer` hoạt động đúng theo hợp đồng trên cùng dữ liệu.
- Không có yêu cầu bên ngoài **quan sát mảng kết quả của từng bước**.
- Thứ tự tác dụng phụ, ngoại lệ và mutation được xem xét.
- Chuyển từ API hàm sang vòng lặp không vô tình thay nghĩa của `this`, chỉ số callback hay nguồn dữ liệu.
- Bộ tích lũy khởi tạo đúng và vòng lặp vẫn theo thứ tự mà phép toán yêu cầu.

**Lợi ích tiềm năng:** không tạo array của `filter`, array và object của `map`; giảm các lượt duyệt. **Đánh đổi:** đoạn code gộp có thể phức tạp hơn và khó kiểm thử từng quy tắc nếu gộp không có thiết kế.

Một cách cân bằng là **giữ các hàm quy tắc thuần, rõ tên** và chỉ gộp **cách thực thi trên dữ liệu**.

## 7. Case study nghiệp vụ: tổng hợp dòng đơn hàng

Giả sử service chỉ xử lý dữ liệu của **một tenant đã được xác thực**, và tập dữ liệu đầu vào đã đi qua biên validation.

Mỗi dòng đơn có:

- `orderId`: định danh đơn trong phạm vi tenant này.
- `lineId`: định danh dòng duy nhất trong đơn theo hợp đồng nguồn.
- `status`: `confirmed` hoặc `cancelled`.
- `quantity`: số nguyên an toàn, dương.
- `unitPriceMinor`: số nguyên `bigint` không âm theo **đơn vị tiền nhỏ nhất**.
- `currency`: cố định là `VND` trong ví dụ.

Yêu cầu: **chỉ tính dòng đã được xác nhận**, nhóm theo `orderId`, đếm số dòng và tính tổng tiền. Kết quả phải có thứ tự tăng dần theo `orderId` để client có thể so sánh hoặc render ổn định.

### 7.1. Hợp đồng và kiểu dữ liệu

```typescript
type OrderLine = Readonly<{
  orderId: string;
  lineId: string;
  status: "confirmed" | "cancelled";
  quantity: number;
  unitPriceMinor: bigint;
  currency: "VND";
}>;

type OrderTotal = Readonly<{
  orderId: string;
  lineCount: number;
  totalMinor: bigint;
  currency: "VND";
}>;

type Aggregate = {
  lineCount: number;
  totalMinor: bigint;
};

function compareIds(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function finishTotals(
  totals: ReadonlyMap<string, Aggregate>
): readonly OrderTotal[] {
  return [...totals].map(([orderId, value]) => ({
    orderId,
    lineCount: value.lineCount,
    totalMinor: value.totalMinor,
    currency: "VND" as const,
  })).sort((a, b) => compareIds(a.orderId, b.orderId));
}
```

**Giả định cần nói rõ:** `OrderLine` là kiểu **đã được tạo bởi parser/validator đáng tin**, không phải có thể tự áp đặt lên `unknown` từ mạng bằng một phép ép kiểu. Trước bước tổng hợp, hệ thống phải kiểm tra định dạng ID, quyền tenant, đơn vị, số lượng, tính hợp lệ của giá và chính sách với dòng trùng.

`Readonly` trong TypeScript không làm object bất biến tại runtime. Nơi gọi phải không sửa input trong suốt phép tính hoặc tạo snapshot/chuyển quyền sở hữu trước khi chạy.

### 7.2. Phiên bản dùng nhiều trung gian

```typescript
function totalsWithIntermediates(
  rows: readonly OrderLine[]
): readonly OrderTotal[] {
  const confirmed = rows.filter(
    (row) => row.status === "confirmed"
  );

  const priced = confirmed.map((row) => ({
    orderId: row.orderId,
    lineId: row.lineId,
    lineTotalMinor:
      row.unitPriceMinor * BigInt(row.quantity),
  }));

  const totals = new Map<string, Aggregate>();

  for (const row of priced) {
    const current = totals.get(row.orderId);

    if (current === undefined) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: row.lineTotalMinor,
      });
    } else {
      current.lineCount++;
      current.totalMinor += row.lineTotalMinor;
    }
  }

  return finishTotals(totals);
}
```

Ở đây có ba giai đoạn trên tập dòng:

1. `filter` tạo array mới chứa các **tham chiếu** tới dòng đã xác nhận (không sao chép sâu các object).
2. `map` tạo một array mới và những object `priced`.
3. `for...of` duyệt array `priced` để cập nhật bảng nhóm.

`Map` có trạng thái mutable **cục bộ**. Tại biên ra, `finishTotals` tạo các object kết quả và sắp xếp; bảng nhóm không bị lộ ra bên ngoài.

Thiết kế này rõ ràng, dễ debug và có thể hoàn toàn hợp lý với vài trăm dòng. Với hàng triệu dòng đi qua liên tục, các array/object trung gian có thể tăng áp lực cấp phát và GC.

### 7.3. Phiên bản hợp nhất một lượt

```typescript
function totalsFused(
  rows: readonly OrderLine[]
): readonly OrderTotal[] {
  const totals = new Map<string, Aggregate>();

  for (const row of rows) {
    if (row.status !== "confirmed") continue;

    const lineTotalMinor =
      row.unitPriceMinor * BigInt(row.quantity);

    const current = totals.get(row.orderId);

    if (current === undefined) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: lineTotalMinor,
      });
    } else {
      current.lineCount++;
      current.totalMinor += lineTotalMinor;
    }
  }

  return finishTotals(totals);
}
```

**Điểm thay đổi:** không tạo `confirmed[]` và `priced[]`. Mỗi dòng đi qua một vòng lặp; khi hợp lệ cho báo cáo thì tính tiền và cộng thẳng vào workspace nhóm.

**Điểm giữ nguyên:**

- Chỉ tính dòng `confirmed`.
- Dùng chính xác phép nhân/cộng `bigint`, không chuyển qua `number`.
- Ghi nhận đúng số dòng đã xác nhận cho mỗi đơn.
- Kết quả là các object mới và được sắp theo `orderId`.
- Không sửa `rows` hay object dòng đầu vào.
- Không gộp hai dòng chỉ vì cùng SKU; `lineId` vẫn là dữ kiện nguồn riêng, dù đầu ra đã **chuyển sang cấp định danh của báo cáo theo đơn**.

Bảng nhóm vẫn là **trung gian cần thiết** cho phép group-by, trừ khi dữ liệu nguồn có thứ tự/đặc điểm cho phép thuật toán khác. “Giảm trạng thái trung gian” không có nghĩa phải loại cả cấu trúc tích lũy.

## 8. Kiểm thử hai phiên bản có cùng ngữ nghĩa

```typescript
import { strict as assert } from "node:assert";

const rows: readonly OrderLine[] = [
  {
    orderId: "ORD-2",
    lineId: "L-1",
    status: "confirmed",
    quantity: 2,
    unitPriceMinor: 12500n,
    currency: "VND",
  },
  {
    orderId: "ORD-1",
    lineId: "L-1",
    status: "cancelled",
    quantity: 5,
    unitPriceMinor: 1000n,
    currency: "VND",
  },
  {
    orderId: "ORD-1",
    lineId: "L-2",
    status: "confirmed",
    quantity: 3,
    unitPriceMinor: 10000n,
    currency: "VND",
  },
  {
    orderId: "ORD-2",
    lineId: "L-2",
    status: "confirmed",
    quantity: 1,
    unitPriceMinor: 5000n,
    currency: "VND",
  },
];

const expected: readonly OrderTotal[] = [
  {
    orderId: "ORD-1",
    lineCount: 1,
    totalMinor: 30000n,
    currency: "VND",
  },
  {
    orderId: "ORD-2",
    lineCount: 2,
    totalMinor: 30000n,
    currency: "VND",
  },
];

assert.deepEqual(totalsWithIntermediates(rows), expected);
assert.deepEqual(totalsFused(rows), expected);

assert.deepEqual(
  totalsWithIntermediates(rows),
  totalsFused(rows)
);

assert.deepEqual(
  totalsFused([...rows].reverse()),
  expected
);
```

Test hoán vị dòng hợp lệ ở đây vì **tổng các số nguyên chính xác không phụ thuộc thứ tự**, và đầu ra được sắp theo một khóa xác định. Điều đó không có nghĩa có thể hoán đổi mọi loại event hoặc phép tính: chuỗi lệnh chuyển tiền, ưu tiên giảm giá hoặc phép cộng số thực có thể cần giữ thứ tự rõ ràng.

### 8.1. Thuộc tính nên kiểm thử thêm

- Đầu vào rỗng trả danh sách rỗng.
- Mọi dòng `cancelled` không đóng góp vào tổng hay số dòng.
- Mỗi `orderId` đầu ra xuất hiện đúng một lần.
- `totalMinor` không âm nếu đầu vào đã có giá/số lượng hợp lệ.
- Cùng tập dòng đã xác thực, kết quả độc lập với thứ tự đầu vào **chỉ khi nghiệp vụ cho phép**.
- Không phần tử nào của input bị thay đổi.
- Dòng trùng `lineId` phải được chặn theo hợp đồng nguồn nếu nguồn yêu cầu tính mỗi dòng đúng một lần; fusion không tự giải quyết vấn đề này.
- Khi cùng một sự kiện được giao qua queue nhiều lần, cần dedup/idempotency đúng ranh giới, không chỉ mong `Map` sẽ loại trùng vì nó nhóm theo `orderId`.

## 9. Bảng chuyển đổi và cấp phát trước/sau

Với \(N\) dòng đã xác thực và \(K\) dòng `confirmed`, cách làm nhiều trung gian thường phải giữ:

| Cấu trúc | Phiên bản nhiều bước | Phiên bản fused | Có cần tồn tại dài hơn một vòng? |
| --- | --- | --- | --- |
| Input `rows` | Có | Có | Phụ thuộc nguồn và ownership |
| `confirmed[]` | Khoảng \(K\) tham chiếu | Không | Không trong ví dụ |
| `priced[]` | Khoảng \(K\) object mới | Không | Không trong ví dụ |
| `totals Map` | Có | Có | Cần để gộp theo đơn |
| `summary[]` | Có | Có | Là kết quả cần công bố |
| Sắp xếp output | Có | Có | Cần vì hợp đồng thứ tự |

Về số lượt truy cập ở mức thuật toán:

- Bản nhiều bước quét \(N\) phần tử để lọc, quét \(K\) phần tử để tính tiền và quét \(K\) phần tử để gộp.
- Bản fused quét \(N\) phần tử một lần để đồng thời lọc, tính tiền và gộp.
- Cả hai còn phải tạo/sắp xếp kết quả theo số đơn nhóm.

**Không nên biến bảng này thành công thức thời gian chạy chính xác.** JS engine có các tối ưu, object headers, GC, hiệu suất `Map` và JIT khác nhau. Với tập dữ liệu nhỏ, code ba bước dễ hiểu có thể có chi phí chấp nhận được hoặc thậm chí chạy nhanh hơn một cách triển khai gộp viết chưa tốt.

### 9.1. Chi phí memory lớn nhất có thể nằm ngoài những mảng này

Nếu mỗi `OrderLine` là object JS có nhiều thuộc tính và hệ thống tải toàn bộ từ database vào RAM, chính cách **materialize input** có thể đã tạo hàng triệu object. Fusion chỉ bỏ hai lớp trung gian về sau; muốn giảm peak memory đáng kể, đôi khi cần **đọc theo stream/batch từ đầu**, thay vì tải toàn bộ `rows`.

Tương tự, nếu bảng nhóm có một triệu `orderId` khác nhau, `Map` vẫn lớn. Khi đó cần cân nhắc kế hoạch aggregate tại database, partition, external sort hoặc xử lý theo khóa để không cần giữ mọi nhóm trong RAM.

## 10. Ở ranh giới tin cậy: đừng bỏ validation để giảm một bước

Một client có thể gửi:

```json
{
  "orderId": "ORD-1",
  "status": "confirmed",
  "quantity": "2",
  "unitPriceMinor": "12500"
}
```

Nếu code tin `quantity` là `number` rồi chỉ ép kiểu TypeScript, chương trình có thể xử lý sai. Một pipeline tốt **không bỏ bước kiểm tra từ `unknown`** chỉ để có ít stage hơn.

Một validator riêng có thể:

1. Kiểm tra object và tập trường được phép.
2. Kiểm tra `status` thuộc enum, số lượng là số nguyên dương và không vượt giới hạn.
3. Kiểm tra `unitPriceMinor` là chuỗi thập phân hợp lệ rồi chuyển sang `bigint`.
4. Kiểm tra định danh, phạm vi tenant và dữ liệu liên quan theo hợp đồng.
5. Chỉ trả dạng `OrderLine` khi đã xác nhận đủ điều kiện.

**Tối ưu hợp lý:** hợp nhất những phép biến đổi dữ liệu **sau khi đầu vào đã có hợp đồng đáng tin**, không hợp nhất bằng cách đưa dữ liệu chưa kiểm tra vào vòng tính giá.

### 10.1. Đổi kiểu có thể là việc quan trọng về ngữ nghĩa

`"12500"` trong JSON biểu thị một chuỗi số tiền đơn vị nhỏ. Chuyển sang `12500n` để nhân cộng chính xác là một **thay đổi biểu diễn có lý do**. Trả lại `"12500"` ở response là một **bước serialization cần thiết** vì `JSON.stringify` không hỗ trợ trực tiếp `bigint` mặc định.

Không nên thay `bigint` bằng `number` chỉ để tránh chuyển đổi nếu có nguy cơ vượt `Number.MAX_SAFE_INTEGER` hoặc làm mất độ chính xác.

### 10.2. Một adapter DTO rõ ràng hơn việc trả domain object

```typescript
type OrderTotalDto = Readonly<{
  orderId: string;
  lineCount: number;
  totalMinor: string;
  currency: "VND";
}>;

function toOrderTotalDto(
  value: OrderTotal
): OrderTotalDto {
  return {
    orderId: value.orderId,
    lineCount: value.lineCount,
    totalMinor: value.totalMinor.toString(10),
    currency: value.currency,
  };
}

const dtos = totalsFused(rows).map(toOrderTotalDto);
const json = JSON.stringify({ items: dtos });
```

Đây là một phép chuyển biểu diễn **cần thiết ở biên API**. Nó bảo đảm tiền không mất chính xác và chỉ đưa ra những trường được cho phép. Đừng bỏ projection để tiết kiệm một `map` mà lộ dữ liệu nội bộ hay làm rối hợp đồng JSON.

## 11. Case study số học: ba buffer trung gian có thực sự cần không?

Xét một pipeline xử lý tín hiệu có ba bước:

\[
a_i=\operatorname{float32}(x_i\times gain)
\]

\[
b_i=\operatorname{float32}(a_i+bias)
\]

\[
out_i=\operatorname{float32}(\max(0,b_i)).
\]

Bài toán này phù hợp so sánh vì mỗi phần tử độc lập và cả ba phép đều diễn ra theo đúng cùng thứ tự đối với từng phần tử.

### 11.1. Phiên bản tách ba pass

```typescript
function transformStages(
  input: Float32Array,
  gain: number,
  bias: number
): Float32Array {
  const n = input.length;
  const scaled = new Float32Array(n);
  const shifted = new Float32Array(n);
  const output = new Float32Array(n);

  for (let i = 0; i < n; i++) {
    scaled[i] = input[i] * gain;
  }

  for (let i = 0; i < n; i++) {
    shifted[i] = scaled[i] + bias;
  }

  for (let i = 0; i < n; i++) {
    output[i] = Math.max(0, shifted[i]);
  }

  return output;
}
```

Hai buffer `scaled` và `shifted` là trạng thái trung gian chỉ dùng cho một bước kế tiếp. Nếu không có bên ngoài nào cần quan sát chúng, ta có thể thử hợp nhất.

### 11.2. Phiên bản fused bảo toàn các điểm làm tròn float32

```typescript
function transformFused(
  input: Float32Array,
  gain: number,
  bias: number
): Float32Array {
  const output = new Float32Array(input.length);

  for (let i = 0; i < input.length; i++) {
    const scaled = Math.fround(input[i] * gain);
    const shifted = Math.fround(scaled + bias);
    output[i] = Math.max(0, shifted);
  }

  return output;
}
```

Tại sao cần `Math.fround`?

Trong phiên bản ba pass, mỗi lần gán vào `Float32Array` **làm tròn giá trị về float32**. Nếu phiên bản fused giữ toàn bộ phép tính ở `number` (thường dùng độ chính xác nhị phân 64-bit của JavaScript) rồi chỉ làm tròn tại output cuối, kết quả có thể khác. `Math.fround` tái hiện **hai ranh giới lưu float32** của pipeline gốc.

Đây là một bài học quan trọng: một bước chuyển biểu diễn tưởng chỉ “tạm thời” có thể mang **ngữ nghĩa làm tròn, cắt ngưỡng hoặc chuẩn hóa**. Bỏ buffer vẫn được, nhưng phải giữ hiệu ứng cần thiết của ranh giới ấy.

### 11.3. Kiểm thử cả giá trị đặc biệt

```typescript
import { strict as assert } from "node:assert";

const input = new Float32Array([
  -10, -0, 0, 0.1, 1.5, 1000,
  NaN, Infinity, -Infinity,
]);

const stages = transformStages(input, 0.75, 0.25);
const fused = transformFused(input, 0.75, 0.25);

assert.equal(stages.length, fused.length);

for (let i = 0; i < stages.length; i++) {
  // Object.is phân biệt +0/-0 và coi NaN bằng NaN.
  assert.ok(
    Object.is(stages[i], fused[i]),
    "Khác tại chỉ số " + i
  );
}
```

Test này giúp phát hiện một số thay đổi về ngữ nghĩa số học. Trong ứng dụng sản phẩm, có thể chọn **từ chối `NaN`/`Infinity`** ở biên thay vì chấp nhận chúng như dữ liệu bình thường; dùng giá trị đặc biệt trong kiểm thử chỉ để phân tích hành vi chuyển đổi.

## 12. Mô hình chi phí buffer và traffic

Với \(N\) phần tử `float32`, mỗi phần tử 4 byte:

| Hạng mục | Ba pass | Fused |
| --- | --- | --- |
| Buffer đầu vào | \(4N\) byte | \(4N\) byte |
| Buffer `scaled` | \(4N\) byte | Không |
| Buffer `shifted` | \(4N\) byte | Không |
| Buffer đầu ra | \(4N\) byte | \(4N\) byte |
| Số pass trên dữ liệu | 3 | 1 |
| Tổng byte đọc/ghi logic trong các pass | Xấp xỉ \(24N\) byte | Xấp xỉ \(8N\) byte |
| Bộ nhớ payload bổ sung ngoài input/output | \(8N\) byte | 0 |

Giải thích \(24N\):

1. Đọc input \(4N\), ghi `scaled` \(4N\).
2. Đọc `scaled` \(4N\), ghi `shifted` \(4N\).
3. Đọc `shifted` \(4N\), ghi output \(4N\).

Tổng \(6\times4N=24N\) byte **truy cập logic**. Phiên bản fused đọc input và ghi output: \(2\times4N=8N\) byte.

Với \(N=1\,000\,000\), hai buffer trung gian dùng thêm khoảng **8 MB payload** theo hệ thập phân. Với dữ liệu lớn hơn nhiều hoặc nhiều request đồng thời, mức tiết kiệm có thể đáng kể.

**Không được coi \(24N\) và \(8N\) là byte DRAM thực tế chắc chắn phải truyền.** Các buffer có thể ở cache; write-allocate/write-back, prefetch, vectorization và cấp phát ảnh hưởng lưu lượng từng tầng. Bảng mô tả **công việc đọc/ghi ở mức mã**, là gợi ý cần kiểm chứng bằng profiling.

### 12.1. Peak memory khác tổng byte cấp phát

Có thể ba buffer không tồn tại cùng lúc trong một thiết kế khác, hoặc GC thu hồi ở những thời điểm khác nhau. **Peak live memory** là số byte còn đang được giữ vào thời điểm cao nhất, không phải chỉ tổng byte đã cấp phát từ đầu chương trình.

Mã ở phần 11 giữ cả `scaled`, `shifted` và `output` cho đến cuối hàm, nên payload của ba buffer có thể cùng tồn tại. Tuy nhiên việc engine thu gom và tối ưu lifetime của từng biến không được dự đoán chính xác chỉ từ TypeScript.

## 13. Fusion đúng hay sai phụ thuộc thứ tự và tác dụng phụ

Xét chuỗi:

```typescript
const result = rows
  .filter(isEligible)
  .map(calculatePrice);
```

Đổi thành:

```typescript
const result = rows
  .map(calculatePrice)
  .filter(isEligible);
```

**Không tương đương một cách tổng quát.** Bước tính giá trong phiên bản thứ hai chạy cả với dòng vốn sẽ bị loại; nó có thể ném lỗi, mất CPU hoặc tạo tác dụng phụ. Hơn nữa, `isEligible` ở hai trường hợp có thể được gọi trên **kiểu dữ liệu khác nhau**.

Tương tự, các phép biến đổi sau thường **không thể fusion tùy tiện**:

- **Sort:** cần biết quan hệ thứ tự giữa nhiều phần tử; phải materialize hoặc dùng thuật toán/nguồn đã sắp xếp phù hợp.
- **Distinct/dedup:** cần tập định danh đã thấy; không thể xóa mọi cấu trúc trạng thái trừ khi nguồn có đặc tính hỗ trợ.
- **Global average/normalization:** cần tổng hoặc thống kê của toàn tập; có thể phải có hai pass hoặc giữ đủ kết quả tạm.
- **Window/event time:** cửa sổ có trạng thái và điều kiện đóng; không thể xóa chỉ vì muốn một vòng lặp.
- **Join:** cần cấu trúc index/lookup hoặc nguồn đã sắp theo khóa.
- **Transaction/checkpoint:** biên commit/rollback có ngữ nghĩa độc lập với tiết kiệm memory.
- **Audit:** nếu quy định phải giữ dấu vết của bước xác nhận, bỏ nó có thể vi phạm yêu cầu kiểm toán.

### 13.1. Pure transformation và I/O

```typescript
// Minh họa điều nên tránh:
for (const row of rows) {
  const price = compute(row);
  await database.save(price);
  await email.sendConfirmation(row);
}
```

Một vòng lặp ít trung gian **không tự làm workflow này an toàn**. Lưu DB có thể thành công nhưng gửi email thất bại; retry có thể ghi hoặc gửi lặp. Tính nguyên tử, idempotency, transaction/outbox và thứ tự quyết định phải được thiết kế ở ranh giới I/O.

Tổ chức rõ hơn có thể là:

```text
Validate dữ liệu và quyền
    ↓
Tính quyết định bằng hàm thuần / local workspace
    ↓
Kiểm tra bất biến kết quả
    ↓
Ghi transaction / outbox
    ↓
Phát tác dụng phụ theo cơ chế retry/idempotency
```

Ở đây có **nhiều giai đoạn có ý nghĩa**, nhưng tránh được các bản sao dữ liệu dư thừa *bên trong mỗi giai đoạn*.

## 14. Streaming: không bắt buộc giữ toàn bộ input trong bộ nhớ

Nếu nguồn cung cấp nhiều triệu bản ghi, thay vì tải toàn bộ thành một array trước khi xử lý, có thể **tiêu thụ từng phần**.

Khái niệm:

```text
Nguồn dữ liệu (file/DB/queue)
  → decoder/validator
  → một record đã hợp lệ
  → filter + transform + aggregate
  → chỉ giữ trạng thái nhóm/kết quả cần thiết
```

Một async iterable TypeScript minh họa:

```typescript
async function totalsFromStream(
  source: AsyncIterable<OrderLine>
): Promise<readonly OrderTotal[]> {
  const totals = new Map<string, Aggregate>();

  for await (const row of source) {
    if (row.status !== "confirmed") continue;

    const lineTotalMinor =
      row.unitPriceMinor * BigInt(row.quantity);

    const current = totals.get(row.orderId);

    if (current === undefined) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: lineTotalMinor,
      });
    } else {
      current.lineCount++;
      current.totalMinor += lineTotalMinor;
    }
  }

  return finishTotals(totals);
}
```

Hàm không tạo một array cho toàn bộ các `OrderLine` chỉ để đi qua chúng, **nếu nguồn thực sự cung cấp theo luồng**. Nhưng `Map` vẫn tăng theo số `orderId` khác nhau. Nếu gần như mỗi dòng là một đơn riêng, memory của bộ tổng hợp có thể vẫn lớn.

### 14.1. Streaming không tự bảo đảm bộ nhớ luôn nhỏ

Nguồn có thể buffer hàng triệu record trước khi trả `AsyncIterable`. Decoder có thể materialize cả file trước khi yield. Bảng nhóm có thể lớn. Output yêu cầu sort toàn bộ nên cần giữ tất cả kết quả hoặc dùng external sorting.

Để có lợi ích end-to-end, cần kiểm soát **nguồn tạo dữ liệu, buffer các tầng, backpressure, lượng trạng thái aggregation và cách xuất kết quả**.

### 14.2. Có thể aggregate mà không giữ mọi nhóm khi nào?

Nếu nguồn **đã sắp theo `orderId`**, có thể hoàn tất tổng của một đơn rồi phát ra trước khi đọc đơn kế tiếp. Khi đó bộ nhớ nhóm có thể gần \(O(1)\), ngoài buffer cho một đơn.

Nhưng nếu nguồn chưa được sắp xếp, không được tự cho rằng những dòng thuộc cùng đơn luôn đứng cạnh nhau. Muốn giảm memory có thể:

- Đẩy group-by xuống database nếu phù hợp.
- Dùng external sort theo khóa rồi xử lý theo luồng.
- Partition theo hash với giới hạn bộ nhớ và gộp kết quả.
- Dùng hạ tầng streaming với state store và chính sách thời gian/cửa sổ rõ ràng.

Mỗi giải pháp có tradeoff về I/O, độ trễ, tính xác định và tính hoàn chỉnh của dữ liệu.

## 15. Chunking và backpressure: giảm peak memory có kiểm soát

**Chunking** chia input thành các khối có số phần tử tối đa để quản lý buffer. Ví dụ:

```typescript
async function* toChunks<T>(
  source: AsyncIterable<T>,
  chunkSize: number
): AsyncGenerator<readonly T[]> {
  if (
    !Number.isSafeInteger(chunkSize) ||
    chunkSize < 1
  ) {
    throw new RangeError("chunkSize không hợp lệ");
  }

  let chunk: T[] = [];

  for await (const item of source) {
    chunk.push(item);

    if (chunk.length >= chunkSize) {
      yield chunk;
      chunk = [];
    }
  }

  if (chunk.length > 0) {
    yield chunk;
  }
}
```

Hàm giữ tối đa khoảng `chunkSize` phần tử trong **buffer do nó tạo**, rồi bàn giao một array và bắt đầu buffer mới. Nó không sao chép sâu các object nguồn.

Ví dụ sử dụng:

```typescript
for await (const chunk of toChunks(source, 1000)) {
  // Xử lý chunk rồi mới yêu cầu chunk tiếp theo.
  await processChunk(chunk);
}
```

Với consumer kéo dữ liệu tuần tự và nguồn tôn trọng cơ chế kéo, mô hình này có thể hạn chế số chunk đang được xử lý. Tuy nhiên, **không thể khẳng định bộ nhớ toàn pipeline chỉ là 1000 phần tử**: nguồn, decoder, `processChunk` và các queue ở tầng trước/sau có thể buffer riêng.

### 15.1. Backpressure là hợp đồng toàn tuyến

**Backpressure** nghĩa là bên tiêu thụ chậm phải có cơ chế làm bên sản xuất giảm tốc hoặc giới hạn vùng chờ. Nếu nguồn cứ đọc/đẩy 100.000 sự kiện mỗi giây còn consumer xử lý 10.000, hàng chờ có thể tăng mãi.

Cần hiểu:

- Giới hạn queue, kích thước batch và chính sách khi đầy.
- Producer có thể tạm ngừng, retry hoặc từ chối tải không?
- Dữ liệu có thể mất được không; thứ tự nào phải giữ?
- Lỗi trong một batch có làm retry cả batch và phát lặp event không?
- Các batch chứa sự kiện phụ thuộc nhau có thể xử lý song song không?

Chunking giải quyết **đơn vị xử lý**; backpressure giải quyết **tốc độ và lượng dữ liệu chờ**. Hai khái niệm thường kết hợp, nhưng không thay nhau.

## 16. Lazy computation: trì hoãn chứ không tự động tiết kiệm

Một **iterator/generator** có thể phát từng phần tử khi cần, thay vì tạo ngay tất cả phần tử trung gian.

```typescript
function* confirmedLines(
  rows: Iterable<OrderLine>
): Generator<OrderLine> {
  for (const row of rows) {
    if (row.status === "confirmed") {
      yield row;
    }
  }
}

function sumLineTotals(
  rows: Iterable<OrderLine>
): bigint {
  let total = 0n;

  for (const row of rows) {
    total += row.unitPriceMinor * BigInt(row.quantity);
  }

  return total;
}

const total = sumLineTotals(confirmedLines(rows));
```

Ưu điểm: không tạo `confirmed[]`. Đổi lại:

- Generator có trạng thái thực thi và chi phí yield/next.
- Nếu duyệt iterator hai lần, có thể chạy lại toàn bộ phép tính hoặc không thể duyệt lại vì nguồn đã bị tiêu thụ.
- Nếu nguồn có I/O hoặc tác dụng phụ, tính lazy có thể thay **thời điểm thực hiện** và điều kiện lỗi.
- Một nguồn mutable có thể đổi giá trị giữa hai lần duyệt.
- Iterator chỉ giúp giảm materialization; không tự tối ưu layout vật lý hoặc cache locality.

**Lựa chọn thực tế:** với kernel nóng nhiều triệu phần tử số, một vòng lặp trực tiếp trên typed array có thể hiệu quả hơn nhiều lớp iterator; với dữ liệu đọc theo luồng có chi phí I/O lớn, iterator lại có thể làm kiến trúc dễ kiểm soát.

## 17. Zero-copy, view và aliasing: tiết kiệm copy có giá gì?

Một số API cho phép tạo **view** lên cùng vùng dữ liệu thay vì sao chép.

```typescript
const base = new Float32Array([10, 20, 30, 40, 50]);
const view = base.subarray(1, 4);
const copy = base.slice(1, 4);

view[0] = 999;

console.log(base[1]); // 999: view chia sẻ buffer.
console.log(copy[0]); // 20: copy độc lập.
```

`subarray` tránh sao chép các phần tử trong phạm vi view, nhưng **không phải snapshot độc lập**. Nơi khác sửa `base` thì `view` thấy dữ liệu đổi; nơi giữ view sửa dữ liệu thì base bị đổi.

`slice` tạo buffer mới với dữ liệu đã sao chép, tốn thời gian và RAM nhưng tạo ranh giới sở hữu dễ hiểu hơn.

### 17.1. Zero-copy có thể yêu cầu chuyển quyền sở hữu

Ở một số môi trường, `ArrayBuffer` có thể được **transfer** từ worker này sang worker khác. Khi chuyển thành công theo cơ chế của nền tảng, buffer phía gửi có thể bị **detach**; nơi gửi không còn được dùng vùng dữ liệu ấy như trước. Đây là một cách giảm copy đồng thời làm rõ ownership.

`SharedArrayBuffer` là trường hợp khác: nhiều worker có thể cùng truy cập vùng nhớ, nhưng cần cơ chế đồng bộ phù hợp; nó **không tự biến dữ liệu thành immutable hay race-free**.

Không nên gọi mọi view là “an toàn zero-copy”. Luôn hỏi:

- Có ai khác còn quyền ghi vào vùng dữ liệu này không?
- Ranh giới nào quyết định dữ liệu đã hoàn tất?
- Có thể thay đổi hoặc giải phóng vùng nhớ khi một view vẫn tồn tại không?
- Có cần snapshot chính xác cho rollback, audit hoặc response không?

### 17.2. Shallow copy và deep copy

`{ ...record }` chỉ sao chép các thuộc tính cấp đầu; object/mảng lồng nhau vẫn có thể dùng chung tham chiếu. Tương tự, `Array.from(records)` tạo array mới nhưng không clone sâu các object bên trong.

Không nên mô tả những thao tác này như cách tạo snapshot bất biến đầy đủ trừ khi các giá trị lồng đã được bảo vệ hoặc chủ ý chia sẻ.

## 18. Một biểu diễn chuẩn trong mỗi pha, không phải một biểu diễn cho toàn hệ thống

Một thiết kế thường cân bằng tốt là chọn **biểu diễn ưu tiên cho từng pha**:

```text
HTTP bytes / JSON
    ↓ parse + validate
Validated command/domain records
    ↓ dữ kiện server và nghiệp vụ
Stable calculation inputs
    ↓ chuyển sang numeric columns nếu có lợi
Owned mutable workspace (SoA / AoS / ECS chunks)
    ↓ tính và kiểm tra bất biến
Immutable/snapshot result
    ↓ project DTO allowlist + serialize
HTTP response
```

Các chuyển đổi ở đây được đặt tại **ranh giới có nghĩa**. Bên trong một pha tính toán lớn, tránh chuyển object ↔ array ↔ object lặp đi lặp lại.

### 18.1. Đừng làm lộ layout bộ nhớ vào API

Server có thể dùng:

```text
orderIds:  [ORD-1, ORD-2, ...]
totals:    [12000,  24000, ...]
statuses:  [1,      2, ...]
```

để xử lý theo cột. Nhưng API có thể cần trả:

```json
{
  "items": [
    {
      "orderId": "ORD-1",
      "totalMinor": "12000",
      "currency": "VND",
      "status": "paid"
    }
  ]
}
```

Đầu ra này không phải “bản sao thừa” nếu client cần **hợp đồng trao đổi có nghĩa rõ, trạng thái dễ hiểu và quyền đọc thích hợp**. Tối ưu tốt là **chuyển từ layout nội bộ sang DTO một lần khi trả**.

### 18.2. Đừng dùng API DTO làm kernel tính toán nếu không phù hợp

Nếu tính toán trên hàng triệu số thực mà mỗi vòng truy cập các object JSON có trường string, convert từng giá trị trong vòng nóng có thể tốn CPU và khó tận dụng cache.

Khi đã có nguồn đáng tin cậy, có thể chuyển **một lần** sang typed array/SoA, xử lý nhiều pass số học rồi chỉ đổi sang DTO ở biên cần trả kết quả. Chi phí chuyển đổi ban đầu nên được đánh giá so với số lần tái sử dụng.

## 19. AoS, SoA và ECS: tối ưu cả bố trí lẫn vòng đời

Việc giảm các bước chuyển biểu diễn có liên quan trực tiếp đến **bố trí bộ nhớ**.

| Layout | Thuận lợi | Rủi ro chuyển đổi/đồng bộ |
| --- | --- | --- |
| **AoS** | Các trường của một bản ghi nằm gần nhau | Quét từng cột có thể tải nhiều trường không dùng |
| **SoA** | Quét nhiều giá trị cùng trường liên tiếp | Mọi cột phải cùng số entity/thứ tự khi thêm/xóa |
| **AoSoA** | Block gồm các dải cột, có thể phù hợp SIMD | Cần xử lý block cuối, index phức tạp hơn |
| **Sparse set + dense values** | Duyệt active và tra cứu ID | Bảng ID → dense index phải cập nhật khi swap/compact |
| **ECS archetype/chunk** | Nhóm entity theo tập component, tính theo chunk | Thêm/xóa component có thể di chuyển entity giữa chunk |

### 19.1. Một bản sao dẫn xuất có thể là lựa chọn hợp lý

Giả sử một ECS lưu `Position` và `Velocity` trong vùng SoA nóng, còn `displayName` và lịch sử trong kho dữ liệu lạnh. Đây là **hai biểu diễn phục vụ hai nhu cầu**. Không cần cố nhét mọi trường vào một object rồi liên tục tách ra trong mỗi frame.

Nhưng nếu đồng thời lưu một bản `Position` trong object UI và một bản trong buffer số, cần có **quy tắc nguồn sự thật**: ai sở hữu dữ liệu mới nhất, cập nhật lúc nào và khi nào snapshot UI được phát hành?

Lựa chọn tốt thường là:

- Cập nhật vị trí trong **workspace số** có ownership rõ.
- Hoàn tất một frame hoặc một transaction.
- Chỉ lúc cần mới tạo **snapshot/projection** phục vụ giao diện.
- Không cho UI sửa trực tiếp buffer tính toán, trừ khi có hợp đồng điều phối rõ.

### 19.2. Cục bộ hóa không tự động đồng nghĩa giảm trạng thái

Một layout SoA có thể mang nhiều mảng hơn AoS. Nhưng những mảng ấy là **một biểu diễn dữ liệu được chuẩn hóa** chứ không phải các snapshot độc lập cạnh tranh nhau. Trạng thái dư thừa thực sự là khi cùng thông tin được giữ ở nhiều nơi có thể biến đổi độc lập mà không có quy tắc đồng bộ.

## 20. Sắp xếp, grouping và materialized view: khi nào trung gian nên giữ?

Không phải mọi trung gian là anti-pattern.

### 20.1. Sort

Để sắp xếp một danh sách chưa có thứ tự, chương trình thường cần giữ dữ liệu, chỉ số hoặc buffer tạm. Có thể dùng external sorting khi tập quá lớn.

Nếu kết quả được nhiều consumer sử dụng và cần thứ tự ổn định, materialized sorted view có thể giảm chi phí sort lại. Nhưng cần quy tắc **invalidate/refresh** khi nguồn thay đổi.

### 20.2. Group-by

Một bảng `Map` chứa aggregate là trạng thái cần thiết khi phải tổng hợp các nhóm được đan xen trong nguồn. Nó có thể được thay bằng stream đơn giản hơn nếu nguồn **đã được sắp theo khóa nhóm**, hoặc bằng aggregation của database.

Quy tắc nguồn xác định liệu ta có thể phát xong từng nhóm khi duyệt hay không. Không được khẳng định có thể giảm memory tới \(O(1)\) nếu các nhóm có thể xuất hiện lại ở cuối stream.

### 20.3. Materialized view

Một bản tổng hợp đã tính và lưu sẵn có thể là **trạng thái dẫn xuất có chủ đích** để phục vụ đọc nhanh. Nó làm tăng yêu cầu đồng bộ và version nhưng có thể rất đáng giá.

Phải quy định:

- Dữ liệu gốc nào tạo ra view?
- View được cập nhật đồng bộ hay cuối cùng nhất quán (*eventually consistent*)?
- Phiên bản/chính sách tính toán nào được dùng?
- Khi lỗi, view có thể ở trạng thái partial không?
- Người dùng có chấp nhận độ trễ cập nhật không?

Giảm trạng thái trung gian không có nghĩa cấm cache hay materialized view; nghĩa là **mỗi bản sao phải có mục đích, quyền sở hữu và chính sách nhất quán được công bố**.

## 21. Cấu trúc bất biến ở biên, mutation trong workspace

Một cách tổ chức phù hợp với DOP:

```mermaid
flowchart LR
    A["Snapshot đầu vào đã xác thực"] --> B["Mutable workspace thuộc một chủ"]
    B --> C["Tính toán, lọc, gộp, biến đổi cục bộ"]
    C --> D["Kiểm tra postcondition"]
    D --> E["Đóng gói kết quả để công bố"]
    E --> F["Snapshot/DTO đầu ra"]
```

Đặc điểm:

- Bên ngoài không giữ tham chiếu mutable tới vùng làm việc đang xử lý.
- Hàm có thể dùng biến đếm, buffer tạm, `Map` hoặc typed array mutable **nội bộ**.
- Kết quả chỉ được công bố sau khi hoàn tất điều kiện hậu.
- Nếu một bước lỗi, vùng làm việc có thể bị bỏ thay vì để trạng thái nửa vời lọt ra ngoài.
- Với giao dịch thật, còn phải đảm bảo transaction/rollback ở tầng lưu trữ, không chỉ giữ workspace trong RAM.

### 21.1. Đừng tưởng mutation cục bộ là atomic

Một hàm cập nhật 100.000 phần tử tại chỗ có thể throw ở phần tử thứ 80.000. Lúc đó 79.999 phần tử đầu đã thay đổi, dù chỉ một chủ sở hữu được ghi.

Nếu hợp đồng yêu cầu **all-or-nothing**, cần:

1. Tính vào buffer kết quả riêng, kiểm tra rồi thay thế.
2. Hoặc ghi nhật ký thay đổi/undo đủ để rollback.
3. Hoặc có transaction được cấp bởi kho lưu trữ.
4. Hoặc chia thành những đơn vị commit nhỏ với trạng thái partial được công bố rõ.

Một buffer sao chép trong trường hợp này **không phải lãng phí vô nghĩa**, mà là cơ chế bảo vệ tính nhất quán.

### 21.2. Pure API không bắt buộc tạo vô số bản sao

Một module có thể bộc lộ hàm thuần kiểu:

```typescript
type Summary = Readonly<{
  count: number;
  total: bigint;
}>;

function summarize(
  lines: readonly OrderLine[]
): Summary {
  let count = 0;
  let total = 0n;

  for (const line of lines) {
    if (line.status !== "confirmed") continue;
    count++;
    total +=
      line.unitPriceMinor * BigInt(line.quantity);
  }

  return { count, total };
}
```

Hàm dùng hai biến mutable cục bộ, nhưng **không thay input và không có tác dụng phụ quan sát từ ngoài**. Điều này phù hợp với mục tiêu lập trình lấy dữ liệu làm trung tâm và dễ kiểm thử.

## 22. Đo hiệu quả: tổng thời gian, peak memory và throughput

Một thay đổi fusion có thể giảm allocation nhưng không cải thiện thời gian nếu bottleneck nằm ở database hoặc network. Ngược lại, một thay đổi nhỏ ở đường xử lý nóng có thể ảnh hưởng lớn khi chạy hàng triệu lần.

### 22.1. Các chỉ số nên đo

| Chỉ số | Câu hỏi |
| --- | --- |
| **End-to-end latency** | Toàn tác vụ nhanh hơn không? |
| **Kernel throughput** | Số phần tử/s hoặc byte hữu ích/s có tăng không? |
| **Allocation count** | Có tạo ít array/object/buffer hơn không? |
| **Peak live/heap memory** | Đỉnh bộ nhớ có giảm không? |
| **GC pauses** | Có giảm thời gian chờ thu gom không? |
| **Cache misses/bandwidth** | Có bớt truy cập dữ liệu không cần thiết? |
| **CPU instructions/cycles** | Có tăng chi phí nhánh/kiểu dữ liệu trong vòng gộp không? |
| **Correctness** | Kết quả, thứ tự, lỗi và bất biến có được giữ không? |

### 22.2. Một microbenchmark không tạo dữ liệu trong mỗi phép thử

```typescript
function bench(
  label: string,
  run: () => readonly OrderTotal[],
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new RangeError("repetitions không hợp lệ");
  }

  let checksum = 0n;

  // Warm-up tối thiểu, chưa đủ cho kết luận nghiêm ngặt.
  for (let i = 0; i < 3; i++) {
    checksum += BigInt(run().length);
  }

  const start = performance.now();

  for (let i = 0; i < repetitions; i++) {
    const result = run();
    checksum += BigInt(result.length);
    checksum += result[0]?.totalMinor ?? 0n;
  }

  const elapsed = performance.now() - start;
  console.log({
    label,
    milliseconds: elapsed,
    checksum: checksum.toString(),
  });
}

bench(
  "intermediates",
  () => totalsWithIntermediates(rows),
  100
);

bench(
  "fused",
  () => totalsFused(rows),
  100
);
```

Đây chỉ là **bộ khung đo thời gian**; dữ liệu `rows` có bốn dòng nên quá nhỏ để đại diện workload lớn. Với phép đo thật:

- Tạo tập dữ liệu đại diện **trước** vùng timing, không thay input giữa hai bản.
- Đo nhiều lần, đảo thứ tự chạy để giảm thiên lệch cache/JIT.
- Ghi median và độ phân tán, không chỉ một lượt.
- Thử dữ liệu ít và nhiều nhóm, tỉ lệ `confirmed` khác nhau.
- Dùng công cụ memory/profiler của môi trường để đo allocation, heap và GC.
- Kiểm tra kết quả bằng test độc lập, không chỉ checksum độ dài.
- Phân biệt thời gian thực thi thuần với chi phí đọc database, chuyển JSON và gửi response.

### 22.3. Đừng dùng một con số làm toàn bộ lập luận

Nếu bản fused nhanh hơn 10% trong microbenchmark nhưng làm code khó bảo trì, ảnh hưởng có thể không đáng kể với tác vụ chỉ chạy vài lần mỗi ngày. Nếu thay đổi ấy giảm peak memory đủ để tránh out-of-memory khi có nhiều request đồng thời, lợi ích có thể quan trọng hơn tốc độ.

**Đánh giá tổng thể:** đúng đắn, khả năng vận hành, tính dễ hiểu, bảo mật và hiệu năng ở workload thực.

## 23. Khi tối ưu làm khó debug: giữ observability mà không nhân bản toàn bộ dữ liệu

Khi bỏ những array trung gian, ta có thể mất một vài điểm dễ đặt breakpoint hoặc kiểm tra trạng thái. Không cần quay lại lưu toàn bộ trung gian chỉ để debug; có các cách quan sát rẻ hơn:

- **Đếm số record ở từng điều kiện:** tổng input, hợp lệ, bị lọc, được nhóm.
- **Mã lỗi theo path và code:** dùng khi dữ liệu bị từ chối tại biên.
- **Metrics theo stage:** thời gian parse, validate, compute, serialize.
- **Request/correlation ID:** liên kết các log mà không ghi nguyên payload.
- **Sampling có giới hạn:** lưu một vài bản ghi đã làm sạch dữ liệu nhạy cảm khi được phép.
- **Checkpoint có mục đích:** chỉ khi nghiệp vụ/khôi phục cần.
- **Trace ID và version chính sách:** giải thích đầu ra được tính bằng quy tắc nào.

### 23.1. Ví dụ kết quả vừa có dữ liệu vừa có thống kê

```typescript
type SummaryDiagnostics = Readonly<{
  inputLines: number;
  acceptedLines: number;
  distinctOrders: number;
}>;

type SummaryResult = Readonly<{
  totals: readonly OrderTotal[];
  diagnostics: SummaryDiagnostics;
}>;

function totalsWithDiagnostics(
  rows: readonly OrderLine[]
): SummaryResult {
  const totals = new Map<string, Aggregate>();
  let acceptedLines = 0;

  for (const row of rows) {
    if (row.status !== "confirmed") continue;

    acceptedLines++;
    const amount =
      row.unitPriceMinor * BigInt(row.quantity);
    const current = totals.get(row.orderId);

    if (!current) {
      totals.set(row.orderId, {
        lineCount: 1,
        totalMinor: amount,
      });
    } else {
      current.lineCount++;
      current.totalMinor += amount;
    }
  }

  return {
    totals: finishTotals(totals),
    diagnostics: {
      inputLines: rows.length,
      acceptedLines,
      distinctOrders: totals.size,
    },
  };
}
```

Ta có thể theo dõi số lượng qua các giai đoạn mà **không cần giữ `confirmed[]` và `priced[]`**.

Tùy ứng dụng, `diagnostics` có thể dành cho hệ thống log/metrics chứ không được trả vào public API. Không log dữ liệu tài chính, token, PII hoặc payload nhạy cảm ngoài chính sách bảo mật.

## 24. Những sai lầm thường gặp

**“Ít biến hơn nghĩa là ít trạng thái hơn.”** Không. Biến cục bộ ngắn hạn có thể an toàn; một cache toàn cục bị sửa ở nhiều nơi mới là trạng thái khó kiểm soát.

**“Mọi array trung gian đều thừa.”** Không. Sort, checkpoint, snapshot transaction, validation và rollback có thể cần materialization.

**“Fusion luôn giữ nguyên ngữ nghĩa.”** Không. Đổi thứ tự lọc/tính, xử lý ngoại lệ, tính lazy và làm tròn số có thể thay hành vi.

**“Đổi qua `number` cho nhanh là ổn với tiền.”** Không. Số tiền cần đúng đơn vị và độ chính xác; `bigint`/decimal có thể là bắt buộc theo hợp đồng.

**“Typed array có nghĩa luôn immutable.”** Không. Các phần tử thường mutable; `subarray` còn chia sẻ buffer với nguồn.

**“Zero-copy lúc nào cũng an toàn hơn.”** Không. Zero-copy có thể làm rò alias writable hoặc khiến dữ liệu bị thay đổi trước khi tiêu thụ xong.

**“Không có array tạm thì không có allocation.”** Không. `Map`, object kết quả, generator, closure, wrapper và serializer vẫn có thể cấp phát.

**“Streaming nghĩa là O(1) bộ nhớ.”** Không. State của group-by, buffer nguồn, queue và output sort có thể tăng theo số bản ghi/khóa.

**“Tất cả phép biến đổi đều có thể làm trong một pass.”** Không. Global normalization, sort, join, transaction và các thuật toán có phụ thuộc có thể cần nhiều pass/trạng thái.

**“Tách mỗi bước thành một function thuần luôn phải tạo mảng mới.”** Không. Có thể dùng các hàm quy tắc thuần bên trong một vòng lặp fused; sự rõ ràng của hợp đồng không bắt buộc cấp phát trung gian.

**“SoA giảm số bản sao nên chắc chắn nhanh hơn.”** SoA là **layout dữ liệu**, không tự giảm số lần materialize. Nếu chuyển AoS ↔ SoA mỗi frame, chi phí có thể lớn hơn lợi ích.

**“Fusion loại bỏ nhu cầu transaction.”** Không. Tính đúng đắn khi ghi database hoặc gọi service ngoài cần transaction, idempotency và cơ chế khôi phục riêng.

**“Đo throughput đủ để biết tối ưu thành công.”** Không. Cần kiểm tra peak memory, latency, GC, đúng đắn, khả năng quan sát và vận hành.

## 25. Checklist trước khi loại bỏ một bước trung gian

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| **Ý nghĩa** | Trung gian này là dữ liệu nghiệp vụ, kết quả validation hay chỉ là array tạm? |
| **Ranh giới** | Có ngăn input chưa tin cậy, bảo vệ quyền đọc hoặc đảm bảo transaction không? |
| **Ownership** | Ai được giữ tham chiếu và sửa dữ liệu? Bỏ copy có tạo alias writable không? |
| **Định danh** | Mapping ID, phạm vi tenant và lineage có bị mất trong quá trình gộp/lọc không? |
| **Đơn vị** | Chuyển kiểu số, tiền tệ, thời gian và làm tròn có ý nghĩa cần giữ không? |
| **Thứ tự** | Thứ tự lọc/tính/sort/reduction có làm đổi kết quả hoặc lỗi không? |
| **Tính xác định** | Có đồng hồ, trạng thái ngoài, random, thứ tự event và dữ liệu tham chiếu không? |
| **Dữ liệu lớn** | Có thể xử lý theo stream/chunk? Aggregation state có tăng không giới hạn không? |
| **Biểu diễn** | Có chuyển AoS/SoA/DTO nhiều lần mà không tạo giá trị mới không? |
| **Tái sử dụng** | Một bản sao/materialized view được đọc nhiều lần có thật sự là chi phí thừa không? |
| **Lỗi** | Nếu một bước hỏng giữa chừng, có lộ output partial hoặc không thể rollback không? |
| **Đo lường** | Có đo cả tổng thời gian, allocation, GC, peak memory và benchmark tương đương không? |
| **Khả năng bảo trì** | Fusion có giữ rule rõ ràng và dễ kiểm thử, hay tạo một hàm quá lớn khó hiểu? |

Nếu một array chỉ dùng để duyệt một lần ngay sau khi tạo, không mang hợp đồng mới và không được quan sát ở ngoài, đó là **ứng viên tốt** để giảm. Nếu nó tồn tại để bảo vệ bất biến hoặc quyền sở hữu, phải giữ hoặc thay bằng cơ chế tương đương.

## 26. Bài tập thực hành

### Bài tập 1: Tìm trung gian có thể bỏ

Một hàm có:

```typescript
const active = users.filter((x) => x.active);
const ages = active.map((x) => x.age);
const sum = ages.reduce((s, x) => s + x, 0);
```

**Yêu cầu:** Viết lại thành một vòng lặp; nêu điều kiện để kết quả tương đương và khi nào dùng phiên bản ba bước vẫn hợp lý.

**Gợi ý:** Duyệt `users`, kiểm tra `active` rồi cộng `age`. Giả định `users` ổn định trong lúc duyệt, `age` là số hợp lệ và không có tác dụng phụ. Với số thực, giữ cùng thứ tự cộng để giảm khác biệt làm tròn.

### Bài tập 2: Giữ hay bỏ DTO?

Backend dùng `OrderRecord` chứa `orderId`, `totalMinor`, `customerId`, `internalRiskScore` và `internalNote`. API chỉ được trả mã đơn và tổng tiền.

**Yêu cầu:** Có nên trả thẳng `OrderRecord` để giảm một lần projection? Hãy thiết kế DTO và giải thích đơn vị tiền.

**Gợi ý:** Giữ projection allowlist, chỉ trả những trường được phép; `bigint` có thể được chuyển thành chuỗi thập phân và đi cùng mã tiền tệ. Đây là ranh giới ngữ nghĩa và bảo mật.

### Bài tập 3: Chi phí ba buffer float32

Với \(N=2\,000\,000\) số `float32`, pipeline tạo `scaled`, `shifted` và `output`, ngoài `input`.

**Yêu cầu:** Tính tổng payload của hai buffer trung gian cần loại bỏ và số byte đọc/ghi logic theo mô hình ba pass/fused.

**Gợi ý:** Mỗi buffer trung gian \(N\times4=8\) MB; bỏ hai buffer tiết kiệm 16 MB payload. Ba pass đọc/ghi \(24N=48\) MB; fused khoảng \(8N=16\) MB. Đây không phải byte DRAM đo trực tiếp.

### Bài tập 4: Bảo toàn làm tròn float32

Hai pass ghi vào `Float32Array`:

```typescript
tmp[i] = input[i] * gain;
out[i] = tmp[i] + bias;
```

**Yêu cầu:** Viết một pass không tạo `tmp` mà vẫn giữ điểm làm tròn do lưu vào `tmp`.

**Gợi ý:** Dùng `Math.fround(input[i] * gain)` trước khi cộng `bias` rồi ghi vào output.

### Bài tập 5: Streaming group-by có thể mất nhóm

Một stream gồm:

```text
(orderId=A, amount=10)
(orderId=B, amount=20)
(orderId=A, amount=30)
```

**Yêu cầu:** Giải thích vì sao không thể thấy `B` là tự kết luận nhóm `A` đã hoàn tất. Đề xuất điều kiện nguồn hoặc kỹ thuật giúp xử lý nhóm bằng bộ nhớ giới hạn.

**Gợi ý:** Cần nguồn được sắp theo khóa `orderId`, hoặc quản lý các nhóm đang mở bằng Map/state store, external sort/partition.

### Bài tập 6: Alias từ subarray

```typescript
const source = new Uint8Array([1, 2, 3, 4]);
const sliceView = source.subarray(1, 3);
sliceView[0] = 99;
```

**Yêu cầu:** Dự đoán `source` sau lệnh gán; giải thích khi nào `subarray` phù hợp và khi nào cần `slice`.

**Gợi ý:** `source[1]` trở thành 99 vì view chia sẻ buffer. Nếu cần snapshot độc lập có quyền sở hữu khác, dùng copy.

### Bài tập 7: Fusion không được đổi ý nghĩa ngoại lệ

Một phép `map` có thể throw khi giá trị không hợp lệ; phép `filter` loại các dòng không đủ điều kiện.

**Yêu cầu:** Phân tích sự khác nhau giữa `filter().map()` và `map().filter()` về trường hợp throw, số lần tính toán và thứ tự gọi.

**Gợi ý:** Dòng bị loại không đi qua `map` ở phiên bản filter trước, nhưng vẫn có thể gây lỗi ở phiên bản map trước.

### Bài tập 8: Chọn biểu diễn cho kernel nóng

Một ứng dụng giữ các particle dưới dạng object để UI chỉnh sửa, nhưng mô phỏng chạy 120 lần/giây trên hàng trăm nghìn particle.

**Yêu cầu:** Đề xuất một biên chuyển đổi object → SoA/typed array, cơ chế snapshot cho UI và quy tắc tránh đồng bộ hai bản mutable độc lập.

**Gợi ý:** Chuyển một lần ở lúc bắt đầu pha tính, dùng workspace số làm nguồn sự thật trong lúc chạy, định kỳ project snapshot cho UI; mọi thay đổi UI đi qua command đã xác thực.

### Bài tập 9: Khi nào snapshot trung gian là cần thiết?

Một xử lý hàng loạt cập nhật 100.000 bản ghi; đến bản ghi thứ 80.000 gặp lỗi.

**Yêu cầu:** Vì sao việc gộp toàn bộ vào một loop mutable có thể làm lộ kết quả partial? Đề xuất một cách đạt all-or-nothing.

**Gợi ý:** Dùng buffer kết quả riêng rồi validate/commit, cơ chế rollback hoặc transaction ở kho lưu trữ. Không được xóa snapshot chỉ để giảm RAM khi nó bảo vệ hợp đồng.

### Bài tập 10: Tính chi phí end-to-end

Một bản fused giảm 40% thời gian kernel nhưng kernel chỉ chiếm 5% thời gian toàn request, còn 95% là I/O.

**Yêu cầu:** Ước lượng mức giảm tổng thời gian nếu các phần khác không thay đổi, và nêu điều gì khác cần đo.

**Gợi ý:** Thời gian mới \(0{,}95+0{,}05\times0{,}6=0{,}98\) lần thời gian cũ, tức giảm khoảng **2%**. Cần đo latency, GC, memory peak và load nhiều request.

### Bài tập 11: Không giữ được backpressure

Producer nhận 50.000 event/giây, consumer xử lý được 10.000 event/giây. Queue không giới hạn.

**Yêu cầu:** Tính tốc độ tăng hàng chờ nếu không có mất mát, và đề xuất hợp đồng backpressure phù hợp.

**Gợi ý:** Hàng chờ tăng 40.000 event/giây. Cần giới hạn buffer, cho phép tạm ngừng producer, mở rộng consumer hoặc chính sách giảm tải đã định nghĩa rõ.

### Bài tập 12: Đánh giá một materialized view

Một dashboard liên tục đọc tổng doanh thu theo ngày; tính từ hàng trăm triệu event mất nhiều thời gian.

**Yêu cầu:** Có nên lưu sẵn view tổng hợp dù điều này tạo trạng thái dẫn xuất? Nêu những hợp đồng cần kèm theo.

**Gợi ý:** View có thể phù hợp nếu lợi ích đọc nhanh lớn hơn chi phí cập nhật; cần version, chính sách đồng bộ, độ trễ chấp nhận, lineage và xử lý event lặp.

## 27. Ghi nhớ

**Giảm trạng thái trung gian và chuyển đổi biểu diễn là giảm những lần lưu và di chuyển dữ liệu không tạo thêm giá trị**, không phải loại bỏ mọi giai đoạn.

- **Giữ ranh giới có ý nghĩa:** validation, authorization, domain invariants, transaction, ownership và DTO là những cơ chế bảo vệ hệ thống.
- **Giảm bản sao dư thừa trong từng pha:** một chuỗi `filter → map → reduce` có thể fusion khi cùng ngữ nghĩa, và dữ liệu rất lớn có thể xử lý streaming/chunk.
- **Tôn trọng các điểm chuyển đổi bắt buộc:** JSON ↔ domain, `bigint` ↔ chuỗi và float32 rounding mang hợp đồng rõ ràng.
- **Phân biệt số mảng với số nguồn sự thật:** SoA có thể có nhiều cột nhưng vẫn là một biểu diễn thống nhất; hai bản mutable tự do mới dễ dẫn tới trạng thái lệch nhau.
- **Giữ mutable workspace có chủ sở hữu:** biến đếm và buffer cục bộ giúp tính nhanh mà không làm trạng thái bên ngoài khó suy luận; nếu cần atomicity, phải có snapshot/commit phù hợp.
- **Đừng tối ưu mù:** giảm allocation không bảo đảm giảm toàn thời gian; cần đo peak memory, cache/GC, throughput và độ trễ end-to-end.
- **Không đánh đổi tính đúng đắn:** thứ tự nghiệp vụ, sai số số học, event trùng, phân quyền và tính xác định phải được kiểm tra trước/sau tối ưu.

Đó là một nguyên tắc thiết kế cốt lõi của **DATA_ORIENTED_PROGRAMMING**: biểu diễn dữ liệu và hợp đồng thật rõ; tổ chức xử lý sao cho một giá trị được tạo ra, sử dụng và công bố **đúng thời điểm cần thiết**; và lựa chọn layout, batch, ECS hay SIMD trên cơ sở workload thực tế. Khi làm được điều đó, chương trình có thể vừa **ít trạng thái khó kiểm soát hơn**, vừa **ít chi phí cấp phát và di chuyển dữ liệu hơn**, mà vẫn dễ kiểm thử và bảo trì.

