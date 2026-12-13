# Mảng, danh sách, tập hợp và bảng băm theo mẫu truy cập

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn cấu trúc lưu trữ bắt đầu từ **mẫu truy cập dữ liệu** (*access pattern*), thay vì dựa vào tên cấu trúc hoặc cảm giác “cấu trúc này nhanh hơn”.
2. So sánh mảng, danh sách liên kết, tập hợp và bảng băm về **tra cứu, duyệt, chèn/xóa, thứ tự, độ phức tạp, bộ nhớ và tính cục bộ**.
3. Phân biệt tính chất của **JavaScript `Array`, `Map`, `Set`** và mảng có kiểu như `Float32Array`, `Int32Array`; tránh giả định `Array` luôn là một vùng số liên tục.
4. Thiết kế các **chỉ mục suy ra** như `byId`, `byCategory`, tập ID đã gặp và hàng đợi vòng có giới hạn, với ranh giới quyền sở hữu rõ ràng.
5. Hiểu vì sao **\(O(1)\) kỳ vọng** của tra cứu hash không có nghĩa “luôn nhanh hơn duyệt mảng”, và vì sao bố trí bộ nhớ, cache CPU và cấp phát ảnh hưởng hiệu năng thực tế.
6. Vận dụng **batch, projection, SoA, locality và SIMD** khi dữ liệu lớn và profiling xác định đúng nút thắt, đồng thời giữ nguyên hợp đồng và bất biến nghiệp vụ.

## 1. Bắt đầu từ câu hỏi “dữ liệu được truy cập như thế nào?”

Trong **Data-Oriented Programming (DOP)**, mục tiêu là biểu diễn dữ liệu rõ ràng, tổ chức phép biến đổi minh bạch và hạn chế trạng thái biến đổi ngoài kiểm soát. Để đạt hiệu năng, ta cần bổ sung một câu hỏi của **Data-Oriented Design (DOD)**: dữ liệu được **đọc và ghi theo mẫu nào**?

Giả sử ứng dụng quản lý kho chứa 100.000 sản phẩm. Có các thao tác:

- Hiển thị một trang 30 sản phẩm theo thứ tự.
- Tra nhanh sản phẩm bằng SKU khi xử lý đơn hàng.
- Kiểm tra một SKU đã được xử lý trong batch hay chưa.
- Liệt kê tất cả sản phẩm thuộc danh mục `books`.
- Đưa các sự kiện tồn kho vào một hàng đợi giới hạn.
- Quét hàng triệu số lượng để tính thống kê.

Những yêu cầu này không nhất thiết cần cùng một cấu trúc lưu trữ:

| Mẫu truy cập chủ đạo | Cấu trúc nên cân nhắc trước | Lý do |
|---|---|---|
| Duyệt tuần tự, truy cập phần tử thứ \(i\) | **Mảng / vector** | Thuận tiện lưu có thứ tự, truy cập theo chỉ số |
| Nhiều lần tìm chính xác bằng khóa duy nhất | **Bảng băm / `Map`** | Tra khóa kỳ vọng gần \(O(1)\) với điều kiện phù hợp |
| Kiểm tra đã xuất hiện, loại trùng | **Tập hợp / `Set`** | Diễn đạt rõ tính duy nhất và phép membership |
| Chèn/xóa nhiều ở vị trí đã có **handle của nút** | **Danh sách liên kết** | Có thể thay liên kết trong \(O(1)\); tìm nút vẫn tốn công |
| Thêm cuối, lấy đầu liên tục với giới hạn bộ nhớ | **Hàng đợi vòng trên mảng** | Không phải dồn phần tử về đầu mỗi lần lấy |
| Tìm theo nhóm như danh mục | **Chỉ mục `Map<key, items[]>`** | Dựng index một lần, sau đó truy cập theo nhóm |
| Quét một vài trường số của nhiều phần tử | **Mảng có kiểu / SoA** | Vùng số có bố cục rõ, thuận lợi cho locality |

> **Nguyên tắc:** cấu trúc tốt là cấu trúc phù hợp với **đường xử lý quan trọng nhất**, không phải cấu trúc có một thao tác riêng lẻ được quảng cáo là nhanh nhất.

Ta sẽ xét lần lượt các cấu trúc, sau đó ghép chúng vào một ví dụ thực hành.

## 2. Những câu hỏi phải trả lời trước khi chọn cấu trúc

Một mô hình lưu trữ được đánh giá theo **workload** và **hợp đồng dữ liệu**. Ít nhất hãy ghi lại:

1. **Kích thước:** vài chục, vài nghìn hay vài triệu phần tử? Có giới hạn trên không?
2. **Tỷ lệ đọc/ghi:** đọc nhiều lần hay liên tục chèn, cập nhật, xóa?
3. **Kiểu truy vấn:** theo chỉ số, tìm bằng khóa, tìm khoảng giá trị, lọc theo thuộc tính hay quét toàn bộ?
4. **Thứ tự:** cần giữ thứ tự chèn, thứ tự theo thời gian, thứ tự sắp xếp hay hoàn toàn không quan tâm?
5. **Tính duy nhất:** một khóa chỉ được có một bản ghi? Có chấp nhận các bản ghi trùng nhau?
6. **Đơn vị cập nhật:** một phần tử, cả nhóm, một lô hay snapshot bất biến?
7. **Bộ nhớ:** lượng dữ liệu sống, chỉ mục phụ, buffer tạm và giới hạn RAM là bao nhiêu?
8. **Mức đồng thời:** một chủ sở hữu thực hiện mọi thay đổi hay nhiều luồng/worker cùng đọc, ghi?
9. **Độ mới dữ liệu:** index trong RAM là snapshot có phiên bản hay phải phản ánh cập nhật vừa ghi xuống database?
10. **Yêu cầu đúng:** phép tính có cần số nguyên chính xác, thứ tự xác định hoặc kiểm soát tràn số không?

Hai thuật toán có cùng độ phức tạp \(O(N)\) vẫn có thể khác nhau rõ rệt do số lượt duyệt, cache miss, số cấp phát và chi phí chuyển đổi dữ liệu. Phân tích Big-O là **một phần** của quyết định, không thay thế phép đo.

### 2.1. Cần tách “chi phí dựng” và “chi phí sử dụng”

Ví dụ, một lần tìm SKU trong mảng 20 phần tử có thể hợp lý hơn tạo `Map` trước rồi mới tìm. Nếu một danh sách 100.000 phần tử được tra SKU 10.000 lần, xây `Map` một lần có thể mang lại lợi ích lớn.

Mô hình chi phí đơn giản:

\[
T_{\text{linear-search}} \sim Q \cdot O(N)
\]

\[
T_{\text{indexed}} \sim O(N) + Q \cdot O(1)_{\text{kỳ vọng}}
\]

Trong đó \(N\) là số bản ghi, \(Q\) là số lần truy vấn. Công thức **không** cho biết hằng số thực tế hoặc chi phí RAM; chỉ cho thấy vì sao số lần lặp truy vấn ảnh hưởng đến lựa chọn.

## 3. Bảng so sánh mảng, danh sách, tập hợp và bảng băm

Giả sử \(N\) phần tử, chỉ xét các hiện thực thông dụng và bỏ qua tác động tải, GC, cache trong bảng đầu tiên.

| Thao tác | Mảng động | Danh sách liên kết đơn | Tập hợp hash | Bảng băm khóa → giá trị |
|---|---|---|---|---|
| Truy cập phần tử theo chỉ số \(i\) | \(O(1)\) | \(O(N)\) | Không phải giao diện chính | Không phải giao diện chính |
| Duyệt toàn bộ | \(O(N)\) | \(O(N)\) | \(O(N)\) | \(O(N)\) |
| Tìm giá trị bất kỳ | \(O(N)\) nếu không có chỉ mục | \(O(N)\) | Kỳ vọng \(O(1)\) với membership | Không áp dụng trực tiếp nếu tìm theo giá trị |
| Tìm theo khóa | \(O(N)\) nếu quét | \(O(N)\) nếu quét | Kỳ vọng \(O(1)\) cho khóa là giá trị phần tử | Kỳ vọng \(O(1)\) |
| Thêm cuối | Phân bổ trung bình \(O(1)\) | \(O(1)\) nếu giữ tail | Kỳ vọng \(O(1)\) | Kỳ vọng \(O(1)\) |
| Chèn giữa tại vị trí đã biết | \(O(N)\) do dời phần tử | \(O(1)\) nếu có nút trước | Không có vị trí theo chỉ số | Không có vị trí theo chỉ số |
| Xóa phần tử theo chỉ số/handle | \(O(N)\) trong trường hợp chung | \(O(1)\) nếu có nút trước | Xóa theo khóa kỳ vọng \(O(1)\) | Xóa theo khóa kỳ vọng \(O(1)\) |
| Giữ thứ tự có ý nghĩa | Theo chỉ số | Theo liên kết | Phụ thuộc cấu trúc; JS `Set` duyệt theo thứ tự thêm | Phụ thuộc cấu trúc; JS `Map` duyệt theo thứ tự thêm |
| Chi phí phụ | Dung lượng dự trữ, copy khi tăng kích thước | Node và con trỏ/tham chiếu | Bucket/metadata, tải và resize | Bucket/entry, khóa, giá trị, resize |

**Các chú ý quan trọng:**

- \(O(1)\) của hash table là **kỳ vọng/trung bình với hàm băm và phân bố phù hợp**; va chạm hoặc cấu trúc triển khai có thể làm một số thao tác chậm. Trường hợp xấu không được suy ra là luôn \(O(1)\).
- JavaScript **không bắt buộc** `Map` hoặc `Set` phải cài đặt đúng một loại bảng băm cụ thể; tiêu chuẩn yêu cầu đặc tính truy cập trung bình dưới tuyến tính, còn chi tiết do engine quyết định. Bảng dùng mô hình **hash table điển hình** để suy luận.
- Danh sách liên kết chỉ chèn/xóa \(O(1)\) **sau khi đã có vị trí nút thích hợp**. Nếu phải duyệt \(N\) phần tử để tìm nút, tổng chi phí vẫn \(O(N)\).
- Với JavaScript `Array`, hiệu năng và bố cục bộ nhớ phụ thuộc engine, loại phần tử và trạng thái mảng. Độ phức tạp trên là mô hình phổ biến, **không phải cam kết thực thi của ECMAScript**.
- Chọn cấu trúc cũng phải xét **độ mới dữ liệu, quyền cập nhật và khả năng tái hiện kết quả**.

## 4. Mảng: khi thứ tự và truy cập tuần tự là trọng tâm

**Mảng** thích hợp khi ta thường làm việc với một dãy phần tử có thứ tự, cần duyệt tất cả hoặc truy cập theo vị trí.

```typescript
type MetricEvent = Readonly<{
  id: string;
  value: number;
}>;

const events: ReadonlyArray<MetricEvent> = [
  { id: "E-1", value: 10 },
  { id: "E-2", value: 20 },
  { id: "E-3", value: 30 }
];

console.log(events[1].id); // "E-2"

const total = events.reduce((sum, event) => sum + event.value, 0);
console.log(total); // 60
```

Mảng có các lợi ích:

- Dễ biểu diễn **thứ tự nghiệp vụ** như thứ tự dòng hàng, thứ tự sự kiện hay trang kết quả.
- Dễ duyệt với `for`, `for...of`, `map`, `filter`, `reduce`.
- Dễ xử lý theo lô nếu dữ liệu đã nằm trong mảng.
- Với mảng số liên tục/typed array, việc truy cập tuần tự có thể tận dụng **spatial locality**.

### 4.1. Các thao tác cần cân nhắc

```typescript
const values = [10, 20, 30];

values.push(40);           // Thêm cuối.
values.pop();              // Xóa cuối.
values.splice(1, 0, 15);   // Chèn giữa: các phần tử sau bị dời.
values.splice(2, 1);       // Xóa giữa: các phần tử sau bị dời.

console.log(values);       // [10, 15, 30]
```

Đối với mảng lớn, chèn/xóa ở đầu hoặc giữa có thể phải di chuyển nhiều phần tử. Việc làm như vậy một lần là bình thường, nhưng thực hiện hàng triệu lần trong đường xử lý nóng có thể tốn kém.

**Không mặc định dùng `shift()` cho một hàng đợi rất lớn.** Việc lấy đầu mảng liên tục có thể kéo theo công việc duy trì chỉ số/dịch phần tử tùy engine. Nếu bài toán queue là trọng tâm, có thể dùng head index hoặc ring buffer.

### 4.2. Mảng JavaScript khác typed array

Một `Array<number>` trong JavaScript có thể chứa nhiều kiểu, phần tử rỗng (*hole*) và có bố cục nội bộ do engine quyết định:

```typescript
const mixed = [1, 2, 3];
mixed.push(4);
// Một Array thường; không được coi là buffer 4 số int32
// được đảm bảo liên tục trong bộ nhớ.

const numbers = new Float32Array([1, 2, 3, 4]);
// Bốn phần tử float32 trong một typed array có bố cục số rõ ràng.
```

`Float32Array` dùng số dấu phẩy động 32-bit, có giới hạn về độ chính xác. Không dùng nó cho tiền tệ nếu yêu cầu tính chính xác số nguyên/decimal. Với mảng có kiểu, chọn `Int32Array`, `Float64Array`, `BigInt64Array` hoặc biểu diễn khác dựa trên **miền giá trị và hợp đồng**, không chỉ dựa vào số byte.

### 4.3. Mảng động và cấp phát

Trong ngôn ngữ/hệ thống có vector dung lượng mở rộng, thêm cuối thường có chi phí **amortized \(O(1)\)**: đa số lần thêm không cần copy toàn bộ, đôi khi mở rộng capacity phải di chuyển nhiều phần tử. Trong JavaScript, cơ chế cấp phát/capacity là chi tiết của engine.

Nếu biết số lượng lớn từ trước, một số ngôn ngữ cung cấp `reserve(capacity)`; trong JS, kiểu mảng và cách tạo dữ liệu khác nhau có hiệu năng khác nhau. Không tự suy ra việc tạo `new Array(1_000_000)` là một tối ưu đáng tin cậy cho mọi engine; hãy benchmark và kiểm tra đặc tính “holey array”.

## 5. Danh sách liên kết: thuận lợi khi đã nắm vị trí nút

**Danh sách liên kết** lưu phần tử trong các node, mỗi node trỏ tới node tiếp theo (và có thể node trước đối với danh sách kép).

```mermaid
flowchart LR
    H["head"] --> A["Node A"]
    A --> B["Node B"]
    B --> C["Node C"]
    C --> N["null"]
```

Chèn một node ngay sau `Node B` có thể chỉ cần thay vài liên kết, **không phải dời mọi phần tử phía sau**.

### 5.1. Ví dụ danh sách đơn tối giản

```typescript
type LinkedNode<T> = {
  value: T;
  next: LinkedNode<T> | null;
};

function insertAfter<T>(
  previous: LinkedNode<T>,
  value: T
): LinkedNode<T> {
  const inserted: LinkedNode<T> = {
    value,
    next: previous.next
  };
  previous.next = inserted;
  return inserted;
}

function removeAfter<T>(previous: LinkedNode<T>): T | undefined {
  const victim = previous.next;
  if (victim === null) return undefined;

  previous.next = victim.next;
  victim.next = null;
  return victim.value;
}
```

Với **tham chiếu `previous` hợp lệ**, hai thao tác trên cần số bước liên kết hữu hạn. Nhưng để chèn sau node chứa một SKU nào đó, trước tiên phải **duyệt từ head để tìm node**; chi phí tìm kiếm vẫn tuyến tính.

Ví dụ còn giả định caller sở hữu danh sách và không có nơi khác đang duyệt/sửa cùng lúc. Nếu danh sách quản lý thêm `tail`, xóa phần tử cuối phải cập nhật `tail`; nếu không, cấu trúc sẽ hỏng. Khi viết thư viện hoàn chỉnh, phải bao phủ các trường hợp head, tail, node không thuộc danh sách và thao tác đồng thời.

### 5.2. Vì sao danh sách liên kết không mặc định nhanh hơn mảng?

- Node thường là những đối tượng phân tán trong bộ nhớ, tăng **pointer chasing** và cache miss.
- Mỗi node mang metadata/tham chiếu phụ; chi phí bộ nhớ có thể cao hơn dữ liệu thuần.
- Không có truy cập theo chỉ số \(O(1)\); tới node thứ 50.000 phải lần theo nhiều liên kết.
- Nhiều node nhỏ có thể làm tăng cấp phát và áp lực garbage collector.
- Khi phần lớn công việc là **duyệt toàn bộ**, mảng hoặc typed array thường có lợi thế về locality.

**Điều kiện phù hợp:** hệ thống giữ sẵn node handle và thường xuyên chèn/xóa ở đó, hoặc dùng một cấu trúc chuyên dụng có yêu cầu vòng đời cụ thể. Với JavaScript/TypeScript, không có `LinkedList` chuẩn như `Array`; phần lớn bài toán nghiệp vụ dùng array, map, set hoặc deque cài đặt riêng sẽ dễ bảo trì hơn.

## 6. Tập hợp: kiểm tra sự tồn tại và loại trùng

**Tập hợp** (*set*) biểu diễn một tập giá trị duy nhất. Mẫu thao tác chính:

- `add(value)`: thêm nếu chưa có.
- `has(value)`: kiểm tra thành viên.
- `delete(value)`: xóa theo giá trị.

Ví dụ xử lý các ID sự kiện:

```typescript
const seenIds = new Set<string>();
const incomingIds = ["E-1", "E-2", "E-1", "E-3", "E-2"];

const uniqueIds: string[] = [];

for (const id of incomingIds) {
  if (seenIds.has(id)) continue;
  seenIds.add(id);
  uniqueIds.push(id);
}

console.log(uniqueIds); // ["E-1", "E-2", "E-3"]
```

Tại sao vừa có `Set` vừa có `Array`?

- `Set` giải quyết **membership và loại trùng**.
- `Array` lưu **thứ tự xuất hiện đầu tiên** cho output.

Trong JavaScript, `Set` vốn duyệt theo thứ tự thêm nên có thể dùng `Array.from(seenIds)`, nhưng ví dụ này giúp thể hiện **hai trách nhiệm** độc lập. Với các ngôn ngữ khác, không nên tự giả định mọi set giữ thứ tự.

### 6.1. So sánh `includes` với `has`

Nếu mỗi phần tử đến đều dùng:

```typescript
const unique: string[] = [];
for (const id of incomingIds) {
  if (!unique.includes(id)) unique.push(id);
}
```

mỗi phép `includes` phải tìm tuyến tính trong danh sách đã tích lũy; với \(N\) ID đều khác nhau, tổng công việc có thể lên tới \(O(N^2)\).

Với `Set` có tính chất tra cứu hash trung bình, tổng công việc kỳ vọng gần \(O(N)\). Tuy nhiên với 5 phần tử, chênh lệch không đáng kể; với hàng triệu phần tử cần đo cả bộ nhớ của set.

### 6.2. Khác biệt về equality trong JavaScript

`Map` và `Set` dùng quy tắc so sánh khóa **SameValueZero**:

- Hai chuỗi giống nội dung được xem là cùng giá trị.
- `NaN` so sánh bằng `NaN` trong khóa/tập hợp.
- `+0` và `-0` được xem là một.
- Hai object có cấu trúc giống nhau nhưng **khác tham chiếu** vẫn là hai giá trị khác nhau.

```typescript
const byObject = new Set([
  { sku: "BOOK" },
  { sku: "BOOK" }
]);

console.log(byObject.size); // 2

const bySku = new Set(["BOOK", "BOOK"]);
console.log(bySku.size); // 1

const numberSet = new Set([NaN, NaN, +0, -0]);
console.log(numberSet.size); // 2
```

Nếu nghiệp vụ định nghĩa sản phẩm bằng `sku`, hãy đưa **`sku`** vào `Set` chứ không đưa hai object sản phẩm và hy vọng `Set` tự so sánh toàn bộ nội dung.

### 6.3. Set không đồng nghĩa idempotency lâu dài

`seenIds` trong RAM có thể giúp không xử lý trùng **trong một batch**. Nhưng sau khi process restart, tập này mất; khi chạy nhiều instance, mỗi instance giữ tập khác nhau.

Để tránh xử lý lặp một giao dịch tài chính hoặc event có hậu quả lưu trữ, cần **khóa idempotency được lưu bền vững** và một thao tác ghi/kiểm tra nguyên tử phù hợp. Không được coi một `Set` cục bộ là bảo đảm “exactly once” trên toàn hệ thống.

## 7. Bảng băm và `Map`: truy vấn bằng khóa

**Bảng băm** (*hash table*) dùng một phép băm khóa để định vị vị trí chứa hoặc tìm bản ghi. Với hàm băm, cơ chế xử lý va chạm và mức tải thích hợp, tra cứu/chèn/xóa có chi phí **kỳ vọng gần \(O(1)\)**.

Một bảng băm trong thực tế phải xử lý:

1. **Hashing:** chuyển khóa thành một đại diện phục vụ phân vùng/định vị.
2. **Collision:** nhiều khóa khác nhau có thể rơi vào cùng vị trí; phải so sánh khóa thực sự, không chỉ hash.
3. **Load factor:** khi bảng đầy hơn, chi phí va chạm có thể tăng; cần chiến lược resize/rehash.
4. **Resize:** có thể tốn \(O(N)\) ở một lần mở rộng nhưng được phân bổ qua nhiều thao tác trong một số thiết kế.
5. **Equality:** thế nào là “hai khóa giống nhau” phải được xác định.
6. **Memory overhead:** bucket, metadata, khóa, value và chỗ trống.

### 7.1. Dùng `Map` tra sản phẩm theo SKU

```typescript
type Product = Readonly<{
  sku: string;
  title: string;
  unitPriceVnd: number;
  active: boolean;
}>;

const products: ReadonlyArray<Product> = [
  { sku: "BOOK-1", title: "Sách", unitPriceVnd: 50_000, active: true },
  { sku: "PEN-1", title: "Bút", unitPriceVnd: 5_000, active: true }
];

const bySku = new Map<string, Product>();

for (const product of products) {
  if (bySku.has(product.sku)) {
    throw new Error("SKU trùng");
  }
  bySku.set(product.sku, product);
}

console.log(bySku.get("BOOK-1")?.title); // "Sách"
console.log(bySku.has("NOT-FOUND"));     // false
```

Thay vì quét `products.find(p => p.sku === sku)` cho mỗi lần tra cứu, ta xây index một lần rồi dùng `Map` nhiều lần. Chi phí đổi lại là **bộ nhớ chỉ mục và công việc khi nguồn thay đổi**.

### 7.2. `Map` khác plain object

Có thể dùng `Record<string, T>` hoặc object cho một từ điển khóa chuỗi đã kiểm soát, nhưng `Map` thích hợp khi:

- Khóa được thêm/xóa động.
- Khóa có thể không phải chuỗi.
- Cần API `size`, `has`, `get`, `set`, `delete` rõ nghĩa.
- Muốn tránh các vấn đề prototype/inherited properties trong dictionary object thông thường.

```typescript
const counts = new Map<string, number>();

for (const category of ["books", "pens", "books"]) {
  counts.set(category, (counts.get(category) ?? 0) + 1);
}

console.log(counts.get("books")); // 2
```

**Không dùng `if (map.get(key))` để kiểm tra một khóa tồn tại** khi giá trị hợp lệ có thể là `0`, `false`, `""` hoặc `undefined`. Hãy dùng `map.has(key)`, hoặc kiểm tra `undefined` nếu hợp đồng cấm giá trị đó.

Khi dùng object như từ điển cho khóa chưa tin cậy, cần chú ý các thuộc tính prototype và rủi ro prototype pollution; `Map` hoặc object không prototype (`Object.create(null)`) có thể phù hợp hơn, nhưng vẫn phải kiểm tra độ dài và tính hợp lệ của khóa.

### 7.3. Bảng băm không thay được truy vấn có thứ tự

Nếu yêu cầu “tìm 100 đơn có tổng tiền nằm giữa A và B theo thứ tự tăng”, bảng băm theo `orderId` không hỗ trợ tốt một truy vấn **theo khoảng**. Có thể cần:

- Mảng đã sắp xếp và tìm kiếm nhị phân.
- Cây tìm kiếm cân bằng hoặc B-tree.
- Chỉ mục database thích hợp.
- Một cấu trúc hỗ trợ range query.

Việc `Map` duyệt theo **thứ tự chèn** trong JavaScript không có nghĩa `Map` đã được sắp xếp theo khóa. **Thứ tự chèn ≠ thứ tự tăng dần của khóa**.

## 8. Hàng đợi: mảng với head index hoặc ring buffer

Một hàng đợi FIFO có thao tác **thêm cuối, lấy đầu**. Dùng một `Array` rồi `shift` lặp lại có thể tạo chi phí không mong muốn, nhất là với hàng đợi dài. Nếu cần giới hạn số phần tử đồng thời, **ring buffer** là một cấu trúc đáng cân nhắc.

### 8.1. Ví dụ ring buffer có giới hạn

```typescript
type TakeResult<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false }>;

class RingQueue<T> {
  private readonly slots: Array<T | undefined>;
  private head = 0;
  private lengthValue = 0;

  constructor(private readonly capacity: number) {
    if (!Number.isSafeInteger(capacity) || capacity <= 0) {
      throw new Error("Capacity phải là số nguyên dương");
    }
    this.slots = new Array<T | undefined>(capacity);
  }

  get length(): number {
    return this.lengthValue;
  }

  enqueue(value: T): boolean {
    if (this.lengthValue === this.capacity) return false;

    const tail = (this.head + this.lengthValue) % this.capacity;
    this.slots[tail] = value;
    this.lengthValue++;
    return true;
  }

  dequeue(): TakeResult<T> {
    if (this.lengthValue === 0) return { ok: false };

    const value = this.slots[this.head] as T;
    this.slots[this.head] = undefined; // Nhả tham chiếu đã tiêu thụ.
    this.head = (this.head + 1) % this.capacity;
    this.lengthValue--;
    return { ok: true, value };
  }
}

const queue = new RingQueue<string>(2);
console.log(queue.enqueue("A")); // true
console.log(queue.enqueue("B")); // true
console.log(queue.enqueue("C")); // false: đầy
console.log(queue.dequeue());    // { ok: true, value: "A" }
console.log(queue.enqueue("C")); // true
```

Thiết kế này có:

- `enqueue` và `dequeue` thực hiện một số bước hữu hạn (mô hình \(O(1)\)).
- Không di chuyển tất cả phần tử sau mỗi lần lấy đầu.
- **Giới hạn capacity**, giúp tránh queue phình vô hạn.
- Một ô được xóa tham chiếu khi dequeue để giảm retained memory.

**Giới hạn:** đây là cấu trúc minh họa **một chủ sở hữu**, không thread-safe. Nếu nhiều thread/worker cùng thao tác trên shared memory, cần đồng bộ theo mô hình bộ nhớ cụ thể. Trong TypeScript, ép kiểu `as T` ở bước đọc an toàn nhờ bất biến nội bộ “chỉ dequeue khi length > 0”; thay đổi triển khai phải tiếp tục bảo vệ bất biến đó.

### 8.2. Queue cũng là một hợp đồng backpressure

Khi `enqueue` trả `false`, caller phải quyết định:

- Từ chối công việc.
- Đợi khi có dung lượng.
- Giảm tốc độ đầu vào.
- Chuyển sang nơi lưu bền vững.
- Bỏ công việc theo một chính sách **được công bố rõ**.

Không được âm thầm mất đơn hàng hay khoản thanh toán chỉ vì queue đầy. “Queue có giới hạn” bảo vệ bộ nhớ, còn **ngữ nghĩa mất dữ liệu/retry** thuộc hợp đồng của use case.

## 9. Ví dụ xuyên suốt: đọc một catalog theo nhiều mẫu truy cập

Một sản phẩm cần xử lý hai kiểu công việc:

1. **Đọc theo thứ tự** để hiển thị hoặc xuất dữ liệu.
2. **Tra bằng SKU** hàng nghìn lần khi xây báo giá.
3. **Lọc theo danh mục** nhiều lần.
4. **Kiểm tra trùng SKU** trong danh sách yêu cầu mua.

Nếu chỉ có một mảng và mỗi lần đều `find`/`filter`, nhiều lượt quét có thể xuất hiện. Ta có thể giữ **một nguồn dữ liệu chuẩn** và các **chỉ mục suy ra**.

### 9.1. Hợp đồng dữ liệu

```typescript
type CatalogProduct = Readonly<{
  sku: string;
  title: string;
  category: string;
  active: boolean;
  unitPriceVnd: number;
}>;

type CatalogIndex = Readonly<{
  ordered: ReadonlyArray<CatalogProduct>;
  bySku: ReadonlyMap<string, CatalogProduct>;
  byCategory: ReadonlyMap<
    string,
    ReadonlyArray<CatalogProduct>
  >;
}>;

type CatalogErrorCode =
  | "INVALID_PRODUCT"
  | "DUPLICATE_SKU"
  | "INVALID_REQUEST"
  | "DUPLICATE_REQUEST_SKU"
  | "PRODUCT_NOT_FOUND"
  | "PRODUCT_INACTIVE"
  | "AMOUNT_OVERFLOW";

type CatalogError = Readonly<{
  code: CatalogErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: CatalogError }>;

function fail(
  code: CatalogErrorCode,
  path: string,
  message: string
): Result<never> {
  return { ok: false, error: { code, path, message } };
}

function validKey(value: unknown): value is string {
  return typeof value === "string" &&
    value.trim() !== "" &&
    value === value.trim();
}

function safePositiveInt(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value > 0;
}

function safeMoney(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0;
}
```

Mô hình có cả mảng và map nhưng không phải ba bản sao độc lập của toàn bộ bản ghi. Các chỉ mục có thể **chia sẻ tham chiếu đến các `CatalogProduct` không bị sửa**, trong khi container của mỗi index tách riêng.

`Readonly` và `ReadonlyMap` hạn chế mutation ở mức kiểu TypeScript, **không tự đóng băng dữ liệu ở runtime**. Caller vẫn phải tuân thủ quyền sở hữu; với nguồn dữ liệu không tin cậy cần parse runtime trước khi xây index.

### 9.2. Xây chỉ mục một lần

```typescript
function buildCatalogIndex(
  source: ReadonlyArray<CatalogProduct>
): Result<CatalogIndex> {
  const ordered: CatalogProduct[] = [];
  const bySku = new Map<string, CatalogProduct>();
  const groups = new Map<string, CatalogProduct[]>();

  for (let i = 0; i < source.length; i++) {
    const raw = source[i];

    if (!raw ||
        !validKey(raw.sku) ||
        typeof raw.title !== "string" ||
        !validKey(raw.category) ||
        typeof raw.active !== "boolean" ||
        !safeMoney(raw.unitPriceVnd)) {
      return fail(
        "INVALID_PRODUCT",
        "$[" + i + "]",
        "Sản phẩm không đạt hợp đồng dữ liệu"
      );
    }

    if (bySku.has(raw.sku)) {
      return fail(
        "DUPLICATE_SKU",
        "$[" + i + "].sku",
        "SKU phải duy nhất trong catalog"
      );
    }

    // Snapshot mới chỉ chứa các trường nguyên thủy đã kiểm tra.
    const product: CatalogProduct = {
      sku: raw.sku,
      title: raw.title,
      category: raw.category,
      active: raw.active,
      unitPriceVnd: raw.unitPriceVnd
    };

    ordered.push(product);
    bySku.set(product.sku, product);

    let group = groups.get(product.category);
    if (group === undefined) {
      group = [];
      groups.set(product.category, group);
    }
    group.push(product);
  }

  // Không xuất bản các mảng builder qua kiểu mutable.
  const byCategory = new Map<
    string,
    ReadonlyArray<CatalogProduct>
  >();

  for (const [category, items] of groups) {
    byCategory.set(category, items.slice());
  }

  return {
    ok: true,
    value: { ordered, bySku, byCategory }
  };
}
```

Hàm làm những việc có chủ đích:

- Phát hiện **trùng khóa** trước khi tạo index (tránh `Map.set` ghi đè âm thầm).
- Giữ **thứ tự source** trong `ordered`.
- Tra `SKU → product` qua `bySku`.
- Tra `category → products[]` qua `byCategory`.
- Tạo snapshot sản phẩm từ các trường nguyên thủy cần dùng, giảm rủi ro caller đổi object nguồn rồi ảnh hưởng index.

Đây là **snapshot của một lần xây dựng**, không tự động đồng bộ với database hoặc file nguồn. Khi catalog cập nhật, cần rebuild index hoặc áp dụng cập nhật có kiểm soát đồng thời vào các index, rồi công bố một phiên bản nhất quán.

### 9.3. Tra theo nhu cầu và giữ nguyên ý nghĩa

```typescript
function findProduct(
  index: CatalogIndex,
  sku: string
): CatalogProduct | undefined {
  return index.bySku.get(sku);
}

function listCategory(
  index: CatalogIndex,
  category: string
): ReadonlyArray<CatalogProduct> {
  return index.byCategory.get(category) ?? [];
}

function listFirstPage(
  index: CatalogIndex,
  pageSize: number
): ReadonlyArray<CatalogProduct> {
  if (!Number.isSafeInteger(pageSize) || pageSize < 0) {
    throw new Error("pageSize không hợp lệ");
  }
  return index.ordered.slice(0, pageSize);
}
```

Ba truy vấn biểu diễn **ba mẫu truy cập** khác nhau. Không nên ép mọi thứ qua `bySku`: map theo SKU không phải một cấu trúc phân trang đã sắp xếp theo thời gian hoặc tên.

### 9.4. Kết hợp `Map` và `Set` cho một batch báo giá

```typescript
type BasketItem = Readonly<{
  sku: string;
  quantity: number;
}>;

type QuoteLine = Readonly<{
  sku: string;
  quantity: number;
  lineTotalVnd: number;
}>;

type BasketQuote = Readonly<{
  currency: "VND";
  lines: ReadonlyArray<QuoteLine>;
  totalVnd: number;
}>;

function quoteBasket(
  index: CatalogIndex,
  items: ReadonlyArray<BasketItem>
): Result<BasketQuote> {
  const seen = new Set<string>();
  const lines: QuoteLine[] = [];
  let totalVnd = 0;

  for (let i = 0; i < items.length; i++) {
    const item = items[i];

    if (!item ||
        !validKey(item.sku) ||
        !safePositiveInt(item.quantity)) {
      return fail(
        "INVALID_REQUEST",
        "$.items[" + i + "]",
        "SKU hoặc số lượng không hợp lệ"
      );
    }

    if (seen.has(item.sku)) {
      return fail(
        "DUPLICATE_REQUEST_SKU",
        "$.items[" + i + "].sku",
        "Mỗi SKU chỉ được có một dòng trong request"
      );
    }
    seen.add(item.sku);

    const product = index.bySku.get(item.sku);
    if (product === undefined) {
      return fail(
        "PRODUCT_NOT_FOUND",
        "$.items[" + i + "].sku",
        "Không tìm thấy SKU"
      );
    }

    if (!product.active) {
      return fail(
        "PRODUCT_INACTIVE",
        "$.items[" + i + "].sku",
        "Sản phẩm đã ngừng bán"
      );
    }

    const lineTotalVnd = item.quantity * product.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotalVnd) ||
        !Number.isSafeInteger(totalVnd + lineTotalVnd)) {
      return fail(
        "AMOUNT_OVERFLOW",
        "$.items[" + i + "]",
        "Tổng tiền vượt miền số nguyên an toàn"
      );
    }

    totalVnd += lineTotalVnd;
    lines.push({
      sku: item.sku,
      quantity: item.quantity,
      lineTotalVnd
    });
  }

  return {
    ok: true,
    value: { currency: "VND", lines, totalVnd }
  };
}
```

Trong một vòng duyệt:

- `Array` `items` giữ thứ tự các dòng trong yêu cầu.
- `Set` `seen` bảo đảm mỗi SKU chỉ xuất hiện một lần.
- `Map` `bySku` tra sản phẩm bằng khóa.
- `Array` `lines` chứa kết quả đã tính theo thứ tự input.

**Không được tự động “bỏ qua SKU lặp”** nếu hợp đồng nghiệp vụ quy định phải báo lỗi. Việc chọn `Set` là lựa chọn cấu trúc; ý nghĩa nghiệp vụ vẫn là trách nhiệm của hàm.

### 9.5. Chạy thử toàn bộ ví dụ

```typescript
const source: ReadonlyArray<CatalogProduct> = [
  {
    sku: "BOOK-1", title: "Sách",
    category: "books", active: true,
    unitPriceVnd: 50_000
  },
  {
    sku: "PEN-1", title: "Bút",
    category: "stationery", active: true,
    unitPriceVnd: 5_000
  },
  {
    sku: "BOOK-2", title: "Sách khác",
    category: "books", active: false,
    unitPriceVnd: 80_000
  }
];

const built = buildCatalogIndex(source);

if (built.ok) {
  console.log(listCategory(built.value, "books").length); // 2

  const quote = quoteBasket(built.value, [
    { sku: "BOOK-1", quantity: 2 },
    { sku: "PEN-1", quantity: 3 }
  ]);

  if (quote.ok) {
    console.log(quote.value.totalVnd); // 115000
    console.log(quote.value.lines.length); // 2
  }
}
```

Ví dụ chỉ tính **tạm tính trên snapshot catalog**; chưa xác nhận tồn kho, thuế, chính sách giảm giá hoặc giữ giá khi thanh toán. Trong hệ thống thật, việc đặt hàng phải xác minh trạng thái tại thời điểm ghi và có cơ chế đồng thời phù hợp.

### 9.6. Chi phí xây index có đáng không?

Với \(N\) sản phẩm, `buildCatalogIndex` duyệt dữ liệu và xây các cấu trúc phụ với công việc kỳ vọng \(O(N)\). Một lần gọi `listCategory` sau đó chỉ tra nhóm và trả mảng đã có; nhưng nếu **chỉ gọi một lần** rồi bỏ index, việc dựng nhiều map có thể không đáng.

Ngược lại, với hàng nghìn lần tra SKU hoặc danh mục trên cùng snapshot, index có thể tránh nhiều lượt quét \(O(N)\). Vì vậy lựa chọn cần xét cả **số lần tái sử dụng snapshot**, không chỉ số phần tử.

## 10. Giữ nguồn sự thật và chỉ mục đồng bộ

Khi một hệ thống vừa giữ `ordered`, `bySku` và `byCategory`, có nguy cơ **ba cách nhìn bị lệch** nếu ai đó sửa riêng một cấu trúc:

```typescript
// Chỉ là phản ví dụ:
const items = [{ sku: "A", category: "books" }];
const byKey = new Map([["A", items[0]]]);

items.push({ sku: "B", category: "books" });
// byKey không tự xuất hiện khóa "B".
```

Để ngăn lỗi, cần thiết kế:

1. **Canonical source:** xác định bản ghi nào là nguồn sự thật.
2. **Derived indexes:** map và nhóm được xây từ canonical source.
3. **Ownership:** một module/use case duy nhất sở hữu thao tác cập nhật.
4. **Publish boundary:** chỉ công bố snapshot mới khi các chỉ mục tương ứng cùng hợp lệ.
5. **Versioning:** khi cần, gắn phiên bản catalog/snapshot để client biết dữ liệu đã dùng.
6. **Rebuild strategy:** có thể tái tạo index khi tải dữ liệu, phục hồi hoặc thay đổi schema.
7. **Consistency with storage:** nếu dữ liệu đến từ database, phải biết snapshot đọc có nhất quán hay không.

**Tính bất biến ở biên, mutation cục bộ trong builder** là một lựa chọn hợp lý: dùng `push` và `Map.set` trong hàm dựng rồi trả về một API chỉ đọc. Không nhất thiết copy toàn bộ mảng sau mỗi phần tử khi đang tạo index lần đầu.

### 10.1. Cập nhật một SKU

Có hai lựa chọn:

- **Rebuild toàn bộ:** đơn giản, dễ kiểm tra, có chi phí \(O(N)\) khi nguồn thay đổi.
- **Cập nhật gia tăng:** thêm/xóa/thay record ở `ordered` và các chỉ mục liên quan; cần xử lý thay đổi danh mục, thứ tự, duplicate key và rollback khi có lỗi.

Nếu catalog rất lớn và cập nhật liên tục, rebuild mỗi lần có thể không phù hợp. Khi đó có thể dùng persistent map, chia snapshot theo phân vùng, mutable index được sở hữu độc quyền hoặc database/read model có chiến lược đồng bộ rõ. Việc này phải xuất phát từ workload thật.

## 11. Tính cục bộ dữ liệu: Big-O không nói hết câu chuyện

Hai cấu trúc có thời gian duyệt \(O(N)\) nhưng có thể có tốc độ rất khác nhau trên phần cứng vì **bộ nhớ không có cùng chi phí truy cập**.

### 11.1. Spatial và temporal locality

- **Spatial locality:** truy cập một phần tử thường gần với việc truy cập các phần tử nằm liền kề trong bộ nhớ.
- **Temporal locality:** dữ liệu vừa được dùng có khả năng được dùng lại sớm.

CPU thường di chuyển dữ liệu giữa các tầng cache theo những đơn vị như **cache line**. Một vòng lặp qua vùng số liên tiếp có thể tận dụng việc nạp nhiều giá trị cùng lúc. Danh sách node rải rác có thể gây nhiều lần lần theo con trỏ, cache miss và bộ nhớ khó dự đoán.

```text
Dãy số liên tiếp:
[0.1][0.2][0.3][0.4][0.5][0.6] ...  -> truy cập tuần tự

Danh sách node rải rác:
Node A -> Node B -> Node C -> ...   -> truy cập qua tham chiếu
```

Đây là lý do một vòng duyệt mảng có thể thắng một danh sách liên kết mặc dù cả hai đều \(O(N)\). Tuy nhiên không thể kết luận chỉ từ sơ đồ: cần profiler hoặc benchmark trên runtime và kích thước dữ liệu thực.

### 11.2. AoS và SoA

**Array of Structures (AoS)** lưu theo từng bản ghi:

```typescript
type Particle = Readonly<{
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const particles: ReadonlyArray<Particle> = [
  { x: 1, y: 2, vx: 0.5, vy: 0.1 },
  { x: 3, y: 4, vx: 0.2, vy: 0.3 }
];
```

**Structure of Arrays (SoA)** tách từng trường thành một cột:

```typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

const columns: ParticleColumns = {
  x: new Float32Array([1, 3]),
  y: new Float32Array([2, 4]),
  vx: new Float32Array([0.5, 0.2]),
  vy: new Float32Array([0.1, 0.3])
};
```

Nếu một system chỉ cập nhật `x` từ `vx`, nó có thể duyệt hai cột số mà không cần đọc `y` và `vy`. Nhưng nếu một use case thường cần **mọi trường của một bản ghi**, AoS có thể dễ dùng hơn.

**Lưu ý:** array các object trong JS không bảo đảm layout struct liên tiếp. SoA dùng typed array giúp biểu diễn số có vùng lưu trữ xác định hơn; cần bảo đảm cùng chiều dài, đúng index và vòng đời buffer.

### 11.3. ECS và xử lý theo lô

**Entity–Component–System (ECS)** thường dùng ID entity và các tập component. Một system lấy những entity có component cần thiết, rồi duyệt nhóm đó để cập nhật. Bố trí theo component hoặc archetype có thể giúp tránh duyệt thuộc tính không dùng và tăng locality.

Nhưng:

- ECS không phải cách mặc định để xử lý danh sách sản phẩm/đơn hàng.
- Không tự có lợi ích SIMD nếu phép toán không phù hợp hoặc runtime không vectorize.
- ID của entity có thể cần **generation/version** để tránh tham chiếu tới entity đã xóa rồi tái sử dụng slot.
- Với các quan hệ nghiệp vụ, khóa ngoại và transaction database vẫn có vai trò riêng.

**Batch** giúp giảm overhead của nhiều thao tác nhỏ, nhưng tăng thời gian chờ gom lô và bộ nhớ tạm. Nên cân nhắc trên cơ sở latency, throughput và memory budget, không chỉ CPU.

## 12. Hiệu năng thực tế: đo, so sánh và giữ tính đúng

### 12.1. Định nghĩa workload benchmark

Thay vì hỏi “`Map` có nhanh hơn `Array` không?”, hãy đo những tình huống rõ ràng:

| Workload | Các phương án so sánh | Chỉ số |
|---|---|---|
| 10 lần tìm trong 20 sản phẩm | `Array.find` / `Map.get` | Tổng thời gian gồm cả dựng index |
| 10.000 lần tìm trong 100.000 sản phẩm | Quét tuyến tính / build Map rồi tra | Throughput, thời gian dựng, peak RAM |
| 1.000.000 ID có nhiều phần tử lặp | `Array.includes` / `Set.has` | Thời gian, số kết quả, memory |
| 100.000 lần FIFO | `Array.shift` / ring buffer | Thời gian, GC, độ dài queue |
| Quét 10 triệu số | Array number / typed array / SoA | CPU, bandwidth, allocation, tính đúng |
| Tìm theo nhóm | `filter` mỗi lần / `Map<category, items[]>` | Tổng thời gian và bộ nhớ index |

Cần thử cả dữ liệu ngẫu nhiên, dữ liệu lệch, các trường hợp hit/miss, thay đổi kích thước và tỷ lệ đọc/ghi. Phải kiểm tra **kết quả bằng nhau** trước khi kết luận phương án tối ưu.

### 12.2. Microbenchmark minh họa

```typescript
type Row = Readonly<{ id: string; value: number }>;

function benchmarkLookup(
  rows: ReadonlyArray<Row>,
  wantedIds: ReadonlyArray<string>
): Readonly<{
  arrayMs: number;
  indexedMs: number;
  checksumArray: number;
  checksumIndexed: number;
}> {
  let checksumArray = 0;
  const startArray = performance.now();

  for (const id of wantedIds) {
    checksumArray += rows.find(row => row.id === id)?.value ?? 0;
  }

  const arrayMs = performance.now() - startArray;

  const startIndexed = performance.now();
  const byId = new Map(rows.map(row => [row.id, row] as const));

  let checksumIndexed = 0;
  for (const id of wantedIds) {
    checksumIndexed += byId.get(id)?.value ?? 0;
  }

  const indexedMs = performance.now() - startIndexed;

  return { arrayMs, indexedMs, checksumArray, checksumIndexed };
}
```

Ở đây thời gian `indexedMs` **bao gồm chi phí xây Map**, giúp so sánh một lượt công việc trọn vẹn thay vì cố ý bỏ phần chi phí có lợi cho một phương án.

Điều kiện để kết quả checksum tương đương: `id` là duy nhất trong `rows`, các giá trị `value` có thể cộng với độ chính xác chấp nhận được và cả hai phương án dùng cùng thứ tự input `wantedIds`. Nếu có hai dòng cùng `id`, `Array.find` chọn dòng đầu nhưng `Map` được dựng bằng constructor sẽ giữ dòng cuối; phải cấm trùng hoặc định nghĩa rõ quy tắc ghi đè.

Đây chỉ là **khung benchmark**, không phải số đo có sẵn. Trong thực tế cần warm-up JIT, lặp nhiều lần, dùng cùng dữ liệu, quan sát phân bố thời gian, GC, CPU throttling và hạn chế benchmark bị trình tối ưu loại bỏ công việc. Đừng dùng một kết quả chạy đơn lẻ để khẳng định cấu trúc nhanh nhất trên mọi máy.

### 12.3. Chọn theo ngân sách bộ nhớ

Một `Map` hoặc `Set` chứa hàng triệu entry có thể tiêu thụ RAM đáng kể cho khóa, giá trị, metadata, bảng lưu và dự trữ capacity. Một index ngược `Map<category, items[]>` cũng giữ tham chiếu tới record, kéo dài vòng đời object.

Mô hình ước lượng:

\[
M_{\text{peak}} \approx
M_{\text{base}} + M_{\text{records}} +
M_{\text{indexes}} + M_{\text{buffers}} +
M_{\text{temporary}} + M_{\text{runtime}}
\]

Không có số byte trên entry đúng cho mọi JS engine; phải đo heap, RSS và retained size trên môi trường thật. Đối với file/stream rất lớn, xây `Map` của **toàn bộ dữ liệu** có thể sai kiến trúc. Hãy cân nhắc streaming, chunking, index ở database hoặc lưu dữ liệu trên đĩa.

## 13. Ranh giới với cơ sở dữ liệu và phân tán

Một `Map` trong RAM có thể truy cập nhanh nhưng không tự giải quyết:

- **Độ bền:** khi process tắt, dữ liệu có mất hay không?
- **Tính nhất quán:** các instance khác có nhìn thấy cùng phiên bản?
- **Atomicity:** việc cập nhật một bản ghi và nhiều chỉ mục có diễn ra cùng nhau không?
- **Transaction:** các điều kiện nghiệp vụ có được bảo vệ trước ghi đồng thời?
- **Authorization:** ai có quyền truy cập vào từng sản phẩm, đơn hoặc tài khoản?
- **Pagination/range:** có cần xử lý hàng triệu bản ghi mà không tải toàn bộ không?

### 13.1. N+1 queries không được giải quyết bằng Map “ảo”

Một ORM có thể khiến lệnh `order.customer.name` tự gọi database vì quan hệ chưa tải. Đó không phải truy cập `Map` trong RAM. Nếu làm với 100 đơn, có thể xuất hiện một query danh sách và 100 query bổ sung.

Giải pháp có thể là **join/projection**, **batch fetch**, **preload có kiểm soát**, hoặc xây read model cho các dữ liệu đã tải đúng phạm vi. Cần đo số round-trip và bytes trả về; không phải mọi join lớn đều tốt hơn batch fetch.

### 13.2. Snapshot có thể cũ

Nếu `bySku` được xây lúc 10:00, giá sản phẩm đổi lúc 10:05, chỉ mục RAM không tự cập nhật. Cần mô tả cách rebuild/invalidate, phiên bản và thời điểm hết hạn. Đối với thanh toán, số tiền hoặc tồn kho cần chốt ở ranh giới nghiệp vụ thích hợp, không dựa vào cache cũ.

### 13.3. ID trong Map không phải khóa ngoại

`bySku.set("P-1", product)` chỉ bảo đảm index có entry. Nó không tự bảo đảm mọi dòng đơn hàng tham chiếu SKU tồn tại, không kiểm tra vòng đời hay quyền. Tính toàn vẹn quan hệ có thể cần:

- Validation khi xây read model.
- Khóa ngoại và unique constraint trong database.
- Domain invariants ở mọi đường ghi.
- Giao dịch hoặc cập nhật có điều kiện cho thao tác nhiều bước.
- Kiểm soát đồng thời, version và idempotency.

Ranh giới **bộ nhớ – database – nghiệp vụ** phải rõ ngay cả khi code xử lý rất nhanh.

## 14. Lỗi thiết kế thường gặp

| Sai lầm | Vì sao sai hoặc tốn kém | Hướng cải thiện |
|---|---|---|
| Chọn `LinkedList` chỉ vì chèn \(O(1)\) | Phải tìm nút \(O(N)\); cache và node overhead | Đo toàn bộ chuỗi thao tác; chọn array/deque khi phù hợp |
| Quét array để tra cùng khóa hàng nghìn lần | \(O(QN)\) công việc lặp lại | Xây index `Map` khi được tái sử dụng |
| Xây `Map` chỉ để tìm một lần trong 5 phần tử | Tốn thêm cấp phát/index, lợi ích chưa rõ | Dùng `find` đơn giản; đo khi workload lớn |
| Dùng `Set<object>` để khử trùng theo nội dung | Object khác tham chiếu không tự bằng nhau | Khử trùng theo ID/khóa chuẩn hóa |
| Dùng `map.get(key)` như phép kiểm tra truthy | Làm mất giá trị `0`, `false` và chuỗi rỗng | `has` hoặc kiểm tra rõ theo hợp đồng |
| Để nhiều index mutable cập nhật độc lập | Dữ liệu theo danh mục và SKU có thể lệch | Một owner, xây/commit snapshot có kiểm soát |
| Coi `ReadonlyMap` là immutable runtime | Object thực có thể vẫn bị sửa qua alias | Đóng gói, bản sao ở biên, sở hữu rõ |
| Tăng kích thước queue vô hạn | Backlog tăng RAM, latency tăng | Bounded queue và backpressure |
| Cho rằng Map luôn có tra cứu \(O(1)\) trong mọi trường hợp | Va chạm, resize, engine và workload | Xem \(O(1)\) là kỳ vọng; benchmark thực tế |
| Dùng `Array` thường như buffer nhị phân liên tục | JS Array có thể có layout động | Typed array khi cần biểu diễn số rõ |
| Dùng `Float32Array` cho tiền | Giảm độ chính xác, sai nghiệp vụ | Kiểu tiền phù hợp và kiểm tra overflow |
| Sắp xếp hay đổi thứ tự phần tử “để tối ưu” | Có thể đổi ngữ nghĩa domain | Giữ thứ tự hoặc chứng minh phép toán giao hoán |
| Đẩy toàn bộ bảng database vào một Map khổng lồ | RAM, stale data, startup và GC tăng | Query projection, pagination, streaming |
| Dùng ECS/SIMD cho CRUD vài bản ghi | Phức tạp hơn mà không đúng bottleneck | Ưu tiên hợp đồng, SQL/index và phép đo |

## 15. Quy trình chọn cấu trúc cho một use case

1. **Đặt tên phép xử lý:** duyệt, tìm khóa, kiểm tra trùng, nhóm, xếp hàng hay quét số?
2. **Xác định tần suất và tỷ lệ:** \(N\) phần tử, \(Q\) truy vấn, số cập nhật và batch size.
3. **Ghi hợp đồng:** uniqueness, thứ tự, missing/null, quyền và độ mới dữ liệu.
4. **Chọn cấu trúc đơn giản đáp ứng hợp đồng:** array cho dãy; set cho membership; map cho lookup; queue vòng khi FIFO là bottleneck.
5. **Tách nguồn sự thật và index suy ra:** không để hai bản dữ liệu tự sửa lệch nhau.
6. **Đánh giá độ phức tạp tổng:** gồm cả dựng index, cập nhật, tìm, duyệt và giải phóng.
7. **Đánh giá bộ nhớ:** record, index, batch, queue, retained reference và headroom.
8. **Xác định ranh giới I/O:** dữ liệu ở RAM hay database, snapshot có phiên bản hay không?
9. **Thử workload đại diện:** cả hit/miss, dữ liệu lệch, tải đồng thời và kích thước lớn.
10. **Đo lại sau thay đổi:** throughput, p95/p99, CPU, allocation, GC, peak memory và tính đúng.

## 16. Bài tập thực hành

### Bài 1 — chọn cấu trúc

Có bốn yêu cầu:

1. Hiển thị 20 bình luận mới nhất theo thứ tự thời gian.
2. Kiểm tra ID của một triệu sự kiện đã xuất hiện trong batch.
3. Lấy sản phẩm theo SKU 50.000 lần trên cùng catalog.
4. Mô phỏng 500.000 hạt và quét vị trí `x`, vận tốc `vx` mỗi frame.

**Câu hỏi:** chọn cấu trúc hoặc kết hợp cấu trúc nào? Điều kiện gì có thể khiến bạn thay đổi lựa chọn?

**Gợi ý:** dãy có thứ tự/array (có thể query phân trang); `Set` cho membership; `Map` theo SKU với index tái sử dụng; typed array/SoA cho dữ liệu số quét theo frame. Với dữ liệu quá lớn so với RAM, database/streaming có thể phù hợp hơn.

### Bài 2 — so sánh tổng chi phí

Có \(N=100.000\) sản phẩm và \(Q=10.000\) lần tìm SKU.

**Câu hỏi:** nếu quét mảng cho mỗi lần tìm, cận trên theo mô hình tuyến tính khoảng bao nhiêu lần kiểm tra phần tử? Nếu xây Map rồi tra, độ phức tạp kỳ vọng tổng là gì?

**Gợi ý:** \(NQ=1.000.000.000\) lần so sánh ở cận trên theo mô hình quét toàn bộ; index tốn khoảng \(O(N)\) để xây và \(O(Q)\) kỳ vọng để tra, đổi lại là RAM và chi phí cập nhật.

### Bài 3 — tìm lỗi của `Set`

```typescript
const uniqueProducts = new Set([
  { sku: "A" },
  { sku: "A" }
]);
console.log(uniqueProducts.size);
```

**Câu hỏi:** kết quả là bao nhiêu? Làm sao sửa nếu mục tiêu khử trùng theo `sku` mà vẫn giữ bản ghi đầu tiên?

**Gợi ý:** kết quả là 2 do object khác tham chiếu. Dùng một `Set<string>` để ghi nhận SKU và mảng kết quả lưu record đầu tiên.

### Bài 4 — queue có giới hạn

Một queue nhận 2.000 job/s nhưng worker chỉ xử lý 1.500 job/s bền vững.

**Câu hỏi:** nếu tốc độ đến giữ nguyên, queue sẽ tăng như thế nào? Vì sao ring buffer capacity 10.000 không giải quyết gốc rễ? Cần cơ chế gì khi queue đầy?

**Gợi ý:** backlog tăng trung bình khoảng 500 job/s trong giai đoạn tải ổn định (trước khi áp dụng biện pháp khác). Ring buffer chỉ giới hạn RAM; cần backpressure, giảm tải, scale khi downstream còn capacity hoặc lưu bền vững theo hợp đồng.

### Bài 5 — so sánh mảng và danh sách liên kết

Bạn phải chèn 1.000 phần tử vào giữa một danh sách 100.000 phần tử.

**Câu hỏi:** vì sao “linked list chèn \(O(1)\)” chưa đủ để chọn? Điều gì thay đổi nếu hệ thống đã giữ sẵn node handle cho mọi vị trí cần chèn?

**Gợi ý:** tìm vị trí có thể tốn \(O(N)\) mỗi lần. Nếu có node handle và quyền sở hữu an toàn, cập nhật liên kết có thể \(O(1)\), nhưng phải xét cache, metadata, traversal và GC.

### Bài 6 — xử lý chỉ mục bị lệch

Giả sử catalog thay đổi `category` của một SKU từ `books` sang `stationery` nhưng code chỉ cập nhật `bySku`.

**Câu hỏi:** truy vấn `listCategory` có thể sai ra sao? Đề xuất hai cách xử lý.

**Gợi ý:** `byCategory` vẫn chứa bản ghi cũ hoặc thiếu bản ghi mới. Có thể rebuild toàn bộ snapshot và công bố một lần, hoặc cập nhật gia tăng mọi index trong một vùng sở hữu/transaction thích hợp.

### Bài 7 — đánh giá benchmark

Một nhóm kết luận “`Map` nhanh hơn `Array`” vì benchmark chỉ đo `Map.get` và `Array.find`, bỏ qua thời gian dựng Map. Nhóm khác đo một lần rồi kết luận “Array nhanh hơn Map”.

**Câu hỏi:** cả hai kết luận thiếu yếu tố nào? Thiết kế phép đo công bằng cho 1 lần tìm và 10.000 lần tìm.

**Gợi ý:** bao gồm chi phí chuẩn bị, số lần tái sử dụng, bộ nhớ, phân bố hit/miss, JIT/GC và kích thước dữ liệu. Kết quả có thể khác theo workload.

### Bài 8 — chọn nơi thực hiện quan hệ

API hiển thị 25 đơn trong một trang và cần tên khách hàng cùng số dòng hàng. Hiện ứng dụng gọi SQL 51 lần: 1 lần cho đơn, rồi 2 query cho mỗi đơn.

**Câu hỏi:** có cần tải toàn bộ database vào RAM rồi xây Map không? Những cách nào giảm round-trip mà vẫn giữ giới hạn bộ nhớ?

**Gợi ý:** query projection, join có kiểm soát, batch fetch theo 25 ID hoặc aggregate SQL phù hợp. Đo query plan, bytes trả về và latency thay vì xây cache toàn bộ theo mặc định.

## 17. Ghi nhớ

- **Mảng** phù hợp dãy có thứ tự, truy cập theo chỉ số và quét tuần tự; chèn/xóa giữa thường tốn dịch chuyển.
- **Danh sách liên kết** cho phép chèn/xóa cục bộ khi đã có node handle; tìm nút và pointer chasing có thể tốn kém.
- **Tập hợp** diễn đạt tính duy nhất và membership; với JavaScript `Set`, object được so sánh theo tham chiếu.
- **Bảng băm/Map** phù hợp lookup bằng khóa, nhưng có chi phí index, metadata, resize và cần chính sách trùng khóa.
- **Lựa chọn cấu trúc phải xét toàn chuỗi thao tác:** dựng → đọc → ghi → hủy → công bố; không chỉ một Big-O.
- **Nguồn sự thật và index phải nhất quán**; `Readonly` ở TypeScript không tự bảo vệ runtime.
- **Locality và bố trí bộ nhớ** quan trọng với vòng lặp dữ liệu lớn; typed array, SoA, batch, ECS và SIMD chỉ nên dùng khi workload phù hợp.
- **RAM không thay thế database:** snapshot, transaction, khóa ngoại, version, phân quyền và idempotency vẫn cần được thiết kế riêng.

Khi thiết kế một phép xử lý, đừng bắt đầu bằng câu hỏi **“Dùng Array, LinkedList, Set hay Map?”**. Hãy bắt đầu bằng **“Dữ liệu nào được đọc, truy cập theo cách nào, bao nhiêu lần, cập nhật ở đâu, và phải đúng theo hợp đồng nào?”**. Từ những câu trả lời đó, bạn mới chọn cấu trúc đủ đơn giản để hiểu và đủ phù hợp để đạt mục tiêu hiệu năng.
