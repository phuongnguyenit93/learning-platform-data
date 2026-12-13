# Đồ thị đối tượng, tham chiếu gián tiếp và dữ liệu phân tán

## Mục tiêu học tập

Sau khi hoàn thành bài học này, bạn có thể:

1. Giải thích **đồ thị đối tượng** (*object graph*) và phân biệt quan hệ nghiệp vụ với liên kết bằng **tham chiếu trong bộ nhớ**.
2. Mô tả **tham chiếu gián tiếp** (*indirection*) và **pointer chasing**: vì sao truy cập `a.next.next.value` có thể đắt hơn duyệt một vùng dữ liệu liên tục, dù cùng số bước tính toán.
3. Nhận diện tác động của **cache line, locality, working set, TLB, cấp phát và garbage collection** khi đối tượng nằm phân tán trong heap.
4. So sánh object graph với **mảng bản ghi, ID + bảng tra, mảng cạnh, adjacency list và Compressed Sparse Row (CSR)**; xác định lúc nào mỗi bố cục hợp lý.
5. Viết ví dụ TypeScript dựng cùng một đồ thị từ dữ liệu có hợp đồng, xử lý đồ thị có chu trình bằng thuật toán lặp và tạo một cấu trúc **CSR dùng typed array**.
6. Cân nhắc các đánh đổi **tính đúng, bất biến, dữ liệu phân tán, truy cập ngẫu nhiên, độ dễ thay đổi và hiệu năng**, không tự cho rằng SoA/CSR luôn nhanh hơn object.
7. Xây dựng một phép đo công bằng, phân biệt **chi phí chuyển đổi bố cục**, **chi phí truy vấn**, bộ nhớ đỉnh và **thời gian đầu cuối**.

---

## 1. Vì sao đồ thị đối tượng là vấn đề bố trí bộ nhớ?

Trong phần mềm nghiệp vụ, mô hình thường biểu diễn dữ liệu bằng những object tham chiếu tới nhau:

- Một `Order` giữ tham chiếu tới `Customer`.
- Một `Order` có mảng `OrderLine`.
- Mỗi `OrderLine` trỏ tới một `Product`.
- Một `User` có `manager`; manager lại giữ danh sách nhân viên.
- Một graph dependency chứa các `Task`; mỗi task trỏ tới những task tiếp theo.

Cách biểu diễn này có ưu điểm: **tên trường gần với ngôn ngữ miền**, code đi từ một quan hệ tới quan hệ kế tiếp rất trực quan.

```typescript
type Category = {
  id: string;
  title: string;
  parent: Category | null;
  children: Category[];
};

const root: Category = {
  id: "all",
  title: "Tất cả",
  parent: null,
  children: []
};

const books: Category = {
  id: "books",
  title: "Sách",
  parent: root,
  children: []
};

root.children.push(books);
console.log(root.children[0].parent === root); // true
```

Nhưng các object này **không nhất thiết được đặt cạnh nhau trong RAM**. Một object có thể chứa tham chiếu đến object khác; CPU cần tìm hoặc tải đối tượng tiếp theo rồi mới biết giá trị nào phải đọc. Nếu có hàng triệu object và đường truy cập sâu, chi phí cấp phát, cache miss và lần theo tham chiếu có thể lớn.

**Đây không phải lập luận chống lập trình hướng đối tượng.** Một đồ thị object nhỏ, truy cập ít, là mô hình hoàn toàn hợp lý. Bài học tập trung vào thời điểm **mẫu truy cập thực tế** khiến cách bố trí dữ liệu quan trọng hơn vẻ tự nhiên của quan hệ object.

Theo tinh thần **Data-Oriented Programming (DOP)**, dữ liệu và phép xử lý có hợp đồng tường minh; theo góc nhìn **Data-Oriented Design (DOD)**, ta còn hỏi: *đường xử lý nóng cần những byte nào, theo thứ tự nào, và phần cứng phải lấy chúng qua bao nhiêu lần gián tiếp?*

### 1.1. Đồ thị logic khác cách xếp byte vật lý

Xét một cây danh mục:

```mermaid
flowchart TB
    A["Danh mục gốc"] --> B["Sách"]
    A --> C["Văn phòng phẩm"]
    B --> D["Sách kỹ thuật"]
    B --> E["Tiểu thuyết"]
```

Sơ đồ mô tả **quan hệ logic**. Nó không nói các node nằm trên cùng cache line, cùng trang bộ nhớ hay thậm chí cùng vùng cấp phát.

Có thể tạo đúng sơ đồ đó bằng:

- Những object riêng lẻ với các trường `children` chứa tham chiếu.
- Mảng object có `parentId`.
- Các ID số và một bảng tra chỉ mục.
- Các mảng liên tục chứa con và vị trí bắt đầu của mỗi danh sách con.
- Cấu trúc trong database, được đọc thành một projection phục vụ riêng một use case.

Tất cả có thể biểu diễn cùng quan hệ nhưng có **đường truy cập và chi phí cập nhật** khác nhau.

## 2. Ba tầng khái niệm: quan hệ, tham chiếu và địa chỉ

Để tránh nhầm lẫn, hãy phân biệt:

| Tầng | Câu hỏi | Ví dụ |
|---|---|---|
| **Quan hệ miền** | Node A có liên hệ gì với B? | “Một danh mục có danh mục cha” |
| **Tham chiếu trong chương trình** | Từ A, code tìm B bằng cách nào? | `a.parent` hoặc `byId.get(a.parentId)` |
| **Vị trí bộ nhớ vật lý** | Dữ liệu của B nằm ở đâu khi CPU đọc? | Gần A, ở cache khác hay phải đọc DRAM? |

Một tham chiếu JavaScript là một khái niệm ngôn ngữ. Nó **không bảo đảm** là địa chỉ máy thô có thể tự đọc, và runtime có thể dùng pointer compression, hidden class, object movement hoặc biểu diễn nội bộ khác. Ta dùng từ **pointer chasing** để mô tả mô hình hiệu năng khi phải truy cập liên tiếp những vùng dữ liệu thông qua tham chiếu.

### 2.1. Dạng object graph

```typescript
type Employee = {
  id: string;
  manager: Employee | null;
};

const ceo: Employee = { id: "E-0", manager: null };
const lead: Employee = { id: "E-1", manager: ceo };
const dev: Employee = { id: "E-2", manager: lead };

console.log(dev.manager?.manager?.id); // "E-0"
```

Về mặt logic, phải đọc `dev.manager` để biết đối tượng quản lý, rồi đọc `lead.manager` để tới cấp tiếp theo. Trên mã máy, runtime có thể tối ưu các bước, nhưng **phụ thuộc dữ liệu** giữa các lần đọc vẫn là yếu tố cần xét.

### 2.2. Dạng ID và bảng tra

```typescript
type EmployeeRow = Readonly<{
  id: string;
  managerId: string | null;
}>;

const employees: ReadonlyArray<EmployeeRow> = [
  { id: "E-0", managerId: null },
  { id: "E-1", managerId: "E-0" },
  { id: "E-2", managerId: "E-1" }
];

const byId = new Map(employees.map(row => [row.id, row] as const));

const engineer = byId.get("E-2");
const manager = engineer?.managerId
  ? byId.get(engineer.managerId)
  : undefined;
```

Cách này không tự động nhanh hơn: một `Map.get` có overhead, hashing, so sánh khóa và có thể truy cập vùng nhớ rải rác. Nhưng nó giúp **tách danh tính khỏi vị trí object**, dễ tạo projection hoặc thay bố cục nội bộ về sau.

### 2.3. Dạng chỉ số dày đặc

Nếu tất cả employee của một snapshot đã được đánh số `0, 1, ..., N-1`, quan hệ có thể biểu diễn bằng một chỉ số nguyên:

```typescript
const managerIndex = new Int32Array([-1, 0, 1]);
// index 0 không có manager, index 1 -> 0, index 2 -> 1.

function findGrandManager(index: number): number {
  const manager = managerIndex[index];
  return manager >= 0 ? managerIndex[manager] : -1;
}

console.log(findGrandManager(2)); // 0
```

Dữ liệu số trong typed array có bố cục rõ, nhưng phép đọc `managerIndex[manager]` vẫn **phụ thuộc vào kết quả lần đọc trước**. Bố cục liên tục làm giảm một số chi phí; nó **không xóa mọi sự phụ thuộc**.

Chỉ số số nguyên còn cần quy tắc vòng đời: khi xóa một entity và dùng lại slot, chỉ số cũ có thể trỏ nhầm đối tượng mới. Trong hệ thống dài hạn, hãy dùng **ID ổn định**, hoặc **handle gồm index + generation/version** khi tái sử dụng slot.

## 3. Chi phí của tham chiếu gián tiếp

**Indirection** xảy ra khi ta không truy cập trực tiếp dữ liệu cuối cùng mà phải qua một hoặc nhiều mức tham chiếu:

```text
Truy cập trực tiếp theo index:
buffer[i] -> một vị trí được tính từ base + offset

Truy cập qua đồ thị:
node -> children array -> child reference -> child object -> payload

Tra theo ID:
id -> hash/index lookup -> record -> một trường của record
```

Mỗi bước gián tiếp có thể bao gồm:

1. Đọc tham chiếu hoặc chỉ số.
2. Xác định nơi chứa vùng dữ liệu kế tiếp.
3. Chờ cache/TLB hoặc bộ nhớ phục vụ nếu vùng đó chưa sẵn.
4. Đọc trường cần thiết của object đích.
5. Tiếp tục bước kế tiếp.

Nếu địa chỉ bước tiếp theo **chỉ biết sau khi bước hiện tại hoàn tất**, CPU khó phát song song nhiều yêu cầu nhớ cho cùng chuỗi phụ thuộc.

### 3.1. Độ phức tạp không kể hết chi phí

| Mẫu | Chi phí thuật toán thường gặp | Vấn đề phần cứng có thể có |
|---|---|---|
| Quét `Float64Array` liên tục | \(O(N)\) | Giới hạn băng thông khi tập lớn |
| Quét mảng một triệu object | \(O(N)\) | Đọc mảng tham chiếu và payload object ở nơi khác |
| Lần theo `node.next` một triệu lần | \(O(N)\) | Chuỗi load phụ thuộc, pointer chasing |
| Tra `Map` cho hàng triệu ID | Kỳ vọng gần \(O(1)\)/lookup | Hash, metadata, truy cập khó dự đoán, cache miss |
| Duyệt adjacency CSR | \(O(V+E)\) với phép duyệt toàn graph | Cạnh liên tục; truy cập giá trị node có thể không tuần tự |

Bảng mô tả **khả năng xảy ra**, không phải khẳng định tốc độ tuyệt đối. Một graph nhỏ nằm hoàn toàn trong cache có thể chạy rất nhanh; một mảng liên tục cực lớn vẫn có thể bị giới hạn bởi băng thông DRAM.

### 3.2. Ví dụ trực quan về đường nhớ

```mermaid
flowchart LR
    subgraph G["Graph object: vị trí có thể phân tán"]
      A["Node A"] --> B["Node B"]
      B --> C["Node C"]
      C --> D["Node D"]
    end
    subgraph F["Flat data: vùng có quy luật"]
      I["indices: 0 1 2 3"]
      W["weights: 2 3 5 7"]
      O["offsets: 0 1 2 3 3"]
    end
```

Sơ đồ chỉ là **mô hình minh họa**. Object không phải luôn nằm xa nhau, và dữ liệu dạng mảng không phải luôn ở L1. Lợi ích của dạng phẳng là **mối quan hệ địa chỉ và số byte cần đọc dễ kiểm soát hơn**.

## 4. Cache line, locality và dữ liệu phân tán

CPU thường chuyển dữ liệu giữa bộ nhớ và cache theo **khối**, không nhất thiết đúng từng trường 4 hoặc 8 byte. Nhiều CPU phổ biến dùng cache line **64 byte**, nhưng đây là giá trị minh họa chứ không phải thông số chung của mọi kiến trúc.

Giả sử một vùng chứa liên tục 16 số float32 (4 byte/số). Với cache line 64 byte và các điều kiện alignment phù hợp, ta có thể chứa 16 số trong một line. Khi vòng lặp đọc lần lượt 16 số, dữ liệu gần nhau có khả năng đã được tải cùng khối.

Ngược lại, nếu mỗi node chứa một trường `weight` 4 byte nhưng node nằm trên những cache line khác nhau, một lần đọc `weight` có thể làm phần cứng mang về nhiều byte mà vòng xử lý không dùng.

### 4.1. Ba dạng locality

- **Spatial locality:** những byte cần dùng nằm gần nhau trong không gian địa chỉ.
- **Temporal locality:** vùng dữ liệu vừa đọc sẽ sớm được dùng lại.
- **Instruction locality:** mã thực thi lặp lại thường có lợi từ instruction cache; dù bài này tập trung data cache, nó vẫn ảnh hưởng vòng lặp.

Tổ chức dữ liệu theo đường truy cập **nhiều khả năng tạo locality hơn** là một ý tưởng trung tâm của DOD. Nhưng nếu một API chỉ đọc một đơn hàng gồm năm dòng, việc đổi toàn bộ mô hình thành cấu trúc phẳng rất có thể không đáng chi phí thiết kế.

### 4.2. Working set và lượng dữ liệu nóng

**Working set** là tập dữ liệu được truy cập lặp lại trong một khoảng thời gian. Nếu một system chỉ cần `positionX` và `velocityX` để cập nhật hàng triệu entity, mà mỗi entity còn chứa tên, metadata và lịch sử, thì phần lớn trường không dùng trở thành **cold data**.

Cách tổ chức theo trường nóng/lạnh có thể tách:

```text
Hot data (được quét liên tục):
entityIndex[] | positionX[] | velocityX[]

Cold data (chỉ tra khi cần):
Map<entityId, { displayName, note, metadata }>
```

Việc tách ra giảm khả năng đọc thừa vào đường xử lý nóng, nhưng cần hợp đồng **entityIndex ↔ entityId** và quy tắc cập nhật/xóa để không tạo dữ liệu lệch.

### 4.3. TLB và trang bộ nhớ

CPU dùng **TLB** để cache thông tin dịch địa chỉ ảo sang địa chỉ vật lý. Khi graph trải rộng trên rất nhiều trang, ngoài data-cache miss còn có thể xuất hiện **TLB miss** và công việc tra bảng trang.

- **Data-cache miss:** thiếu một cache line đang cần trong cache được xét.
- **TLB miss:** thiếu bản dịch địa chỉ ở TLB.
- **Page fault:** cơ chế bộ nhớ ảo cần xử lý một tình huống về trang, đôi khi liên quan tới hệ điều hành hoặc I/O.

Ba sự kiện **không đồng nghĩa**. Không nên nói mỗi lần đọc một node rải rác đều gây page fault hoặc truy cập SSD. Điều cần nhớ là footprint lớn và mẫu truy cập phân tán có thể đụng **nhiều lớp chi phí bộ nhớ**.

### 4.4. Đọc ngẫu nhiên vẫn có thể là yêu cầu đúng

Một graph mạng xã hội, đồ thị đường đi hay dependency graph thường phải theo các cạnh do dữ liệu quyết định. Không thể “chuyển tất cả thành duyệt tuần tự” mà vẫn giữ mọi bài toán.

Tối ưu đúng là **giảm overhead không cần thiết** trong phần có thể kiểm soát:

- Gắn ID số dày đặc cho một snapshot.
- Dùng adjacency liên tục để quét những cạnh của một node.
- Tách payload lạnh khỏi trường cần duyệt.
- Dùng batch thay vì mỗi cạnh thực hiện một lệnh gọi từ xa.
- Sắp xếp hoặc phân vùng graph khi bài toán cho phép và đo được lợi ích.

## 5. Vấn đề riêng của object graph: identity, aliasing và chu trình

Chi phí hiệu năng chỉ là một mặt. Một đồ thị object có thể làm **trạng thái biến đổi khó kiểm soát** nếu nhiều nơi chia sẻ tham chiếu.

### 5.1. Aliasing: hai đường đi tới cùng object

```typescript
type MutableProduct = {
  sku: string;
  priceVnd: number;
};

type MutableLine = {
  product: MutableProduct;
  quantity: number;
};

const product: MutableProduct = {
  sku: "BOOK-7",
  priceVnd: 50_000
};

const orderA: MutableLine = { product, quantity: 1 };
const orderB: MutableLine = { product, quantity: 2 };

orderA.product.priceVnd = 100_000;
console.log(orderB.product.priceVnd); // 100000
```

Hai đơn giữ cùng tham chiếu `product`. Một phép ghi ở `orderA` đã ảnh hưởng đường đọc của `orderB`.

Điều này có thể **đúng** nếu cả hai phải thấy giá hiện tại của catalog, nhưng **sai** nếu cần lưu giá tại thời điểm đặt hàng. Vấn đề cốt lõi là **hợp đồng dữ liệu và quyền sở hữu**, không phải chỉ kích thước bộ nhớ.

Để lập hóa đơn lịch sử, nên lưu một **snapshot đơn giá** trong dòng hàng. Để đọc catalog hiện tại, có thể giữ `productId` và tra snapshot catalog phù hợp.

### 5.2. Chu trình và giới hạn của duyệt đệ quy

```typescript
type Person = {
  id: string;
  friends: Person[];
};

const a: Person = { id: "A", friends: [] };
const b: Person = { id: "B", friends: [a] };
a.friends.push(b);

// a -> b -> a tạo chu trình.
```

Một hàm đệ quy không có tập `visited` có thể chạy mãi trên graph có chu trình. Ngay cả graph không có chu trình nhưng có độ sâu lớn, đệ quy cũng có thể làm tràn call stack.

Nếu cần duyệt graph tổng quát, nên có:

- **Tập các node đã thăm** hoặc các ID đã thăm.
- **Queue/stack tường minh** khi độ sâu không bị giới hạn an toàn.
- Quy tắc rõ liệu cùng node qua nhiều đường đi được tính **một lần** hay **theo số đường đi**.
- Ranh giới dừng khi input quá lớn hoặc sai hợp đồng.

### 5.3. JSON và object graph có chu trình

`JSON.stringify(a)` trên object graph `a ↔ b` có chu trình sẽ thất bại nếu không có logic chuyển đổi riêng. Lý do là JSON biểu diễn cây object/value, không có hệ thống tham chiếu object tùy ý giống heap.

Một dạng dữ liệu bằng **ID và danh sách cạnh** có thể serialize gọn và rõ:

```json
{
  "nodes": [
    { "id": "A", "friendIds": ["B"] },
    { "id": "B", "friendIds": ["A"] }
  ]
}
```

Như vậy graph vẫn có chu trình theo **quan hệ logic**, nhưng biểu diễn truyền tải không cần object lồng nhau vô hạn.

### 5.4. Sao chép nông, sao chép sâu và structural sharing

`{ ...graphRoot }` chỉ sao chép object ngoài cùng. Nếu `children` hoặc `friends` được chia sẻ, việc sửa các phần tử lồng nhau vẫn tác động tới snapshot cũ.

Sao chép sâu toàn bộ một graph lớn lại có thể tốn RAM/CPU, phải xử lý chu trình và giữ đúng **tính đồng nhất tham chiếu** của các node được nhiều nơi trỏ tới.

Một lựa chọn là:

1. Dùng ID ổn định hoặc dense index cho quan hệ.
2. Chỉ copy những container/bản ghi thay đổi.
3. Giữ phần không đổi theo **structural sharing** khi hợp đồng không cho phép mutation từ các alias.
4. Công bố snapshot mới khi tất cả bất biến đã được xác nhận.

Không tự kết luận copy-on-write hay immutable update luôn nhanh hơn mutation: chi phí phụ thuộc số lần ghi, số phiên bản giữ lại và cấu trúc lưu trữ.

## 6. JavaScript/TypeScript: đừng suy diễn địa chỉ vật lý từ kiểu dữ liệu

Trong bài này, ví dụ dùng TypeScript. Những điểm cần phân biệt:

| Biểu diễn | Điều có thể giả định | Điều không nên giả định |
|---|---|---|
| `{ x, y }` object | Có các trường theo ngữ nghĩa JS | Object dài đúng 16 byte, ở sát object kế tiếp |
| `Array<Node>` | Có chỉ số và thứ tự phần tử | Tất cả `Node` nằm liên tục như struct C |
| `Map<string, Node>` | Tra bằng khóa và duyệt theo thứ tự chèn của JS Map | Thực thi đúng một kiểu hash table, mỗi lookup đúng một cache line |
| `Float64Array` | Mỗi phần tử có dạng float64, vùng dữ liệu typed array liên tục | Bảo đảm dữ liệu luôn ở L1 hoặc mọi phép tính không mất chính xác |
| `Uint32Array` | Phần tử là số nguyên không dấu 32-bit | Biểu diễn đủ mọi ID hoặc chỉ số của một hệ thống tùy ý |
| `Readonly<T>` | Hạn chế phép gán ở mức TypeScript | Đóng băng runtime hoặc ngăn alias mutable |
| `Object.freeze(obj)` | Bảo vệ các property trực tiếp của object ở runtime theo hợp đồng JS | Tự làm bất biến sâu mọi object/typed array liên quan |

Một engine JavaScript hiện đại có thể dùng:

- Hidden classes/shapes để tối ưu truy cập property.
- Inline caches cho các property access lặp lại.
- Object layout và pointer compression riêng.
- Garbage collector có thể di chuyển/compact object.
- JIT có thể inline, loại bỏ cấp phát hoặc tối ưu vòng lặp trong một số điều kiện.

Những tối ưu này khiến **không thể suy ra chính xác số cache miss từ dòng TypeScript**. Để biết hiệu năng thật, cần profiler và benchmark của runtime đang dùng.

### 6.1. Cấp phát và GC

Một triệu node object có thể cần một triệu vùng dữ liệu node, chưa kể mảng con, bảng tra, chuỗi ID và metadata. Sự khác nhau giữa mảng object và typed array không chỉ là bytes payload, mà còn:

- Số lần cấp phát.
- Số tham chiếu GC cần theo dõi.
- Kích thước retained heap.
- Độ phân tán của đường đọc.
- Chi phí xây dựng và giải phóng mô hình.

Nhưng không phải “nhiều object = chắc chắn chậm”. Runtime có thể tối ưu mạnh và một cấu trúc nhỏ có thể nằm trọn trong cache. **Số đo và mẫu truy cập** quyết định.

## 7. Chọn cách biểu diễn graph theo thao tác

| Cách biểu diễn | Truy cập láng giềng | Chi phí phụ/ưu điểm | Trường hợp thích hợp |
|---|---|---|---|
| **Object references** | `node.next`, `node.children` | Dễ chỉnh sửa, API trực quan; có alias, object overhead | Graph nhỏ hoặc thay đổi cấu trúc liên tục |
| **ID + Map** | `byId.get(id)` | Tách danh tính; Map tốn metadata/hash | Nghiệp vụ, API, tập không quá lớn, nhiều lookup |
| **Adjacency list theo mảng** | `neighborsByIndex[i]` | Nhóm cạnh theo node; mỗi danh sách có container | Graph vừa, cập nhật tương đối dễ |
| **Edge list** | Mảng các cặp `(from,to)` | Đơn giản cho import, xử lý từng cạnh theo lô | Streaming edge, sort/group, analytics |
| **CSR (Compressed Sparse Row)** | `neighbors[offsets[i] ... offsets[i+1])` | Cạnh liên tục, ít container; cập nhật cạnh không thuận | Graph tương đối ổn định, duyệt nhiều lần |
| **Adjacency matrix** | `matrix[i][j]` hoặc bitset | Kiểm tra cạnh bằng index; cần \(O(V^2)\) ô | Graph nhỏ/dày đặc, nhiều truy vấn membership |

**Chọn dựa trên workload:**

- Có **thường xuyên thêm/xóa cạnh** không? Một adjacency list mutable có thể thuận lợi hơn CSR phải xây lại.
- Graph có **thưa** (*sparse*, \(E\) nhỏ hơn đáng kể \(V^2\)) hay **dày**?
- Cần duyệt mọi cạnh nhiều lần, hay chỉ tra một node trong mỗi request?
- Có cần serialize qua network, làm việc với nhiều process, hoặc lưu bền vững?
- Có cần giữ lịch sử nhiều phiên bản?
- Dữ liệu có vượt giới hạn RAM và phải xử lý theo chunk/streaming không?

### 7.1. Object graph không đồng nghĩa “dữ liệu phân tán” theo mọi nghĩa

Từ “phân tán” trong tiêu đề bài này chủ yếu nói **các object không bảo đảm nằm cạnh nhau trong bộ nhớ** (*scattered memory layout*). Nó **không** tự có nghĩa là **distributed system** chạy trên nhiều máy.

Hai khái niệm phải tách biệt:

- **Phân tán trong RAM:** locality, indirection, GC, cache/TLB.
- **Phân tán giữa máy/dịch vụ:** network latency, serialization, RPC, consistency, partial failure.

Nếu một phép đọc quan hệ từ object trong RAM chuyển thành gọi API để lấy node ở service khác, chi phí thường do **network/I/O và giao thức nhất quán** chi phối chứ không chỉ cache miss.

## 8. Ví dụ xuyên suốt: mô hình đồ thị phụ thuộc công việc

Ta xây dựng một graph **có hướng** dùng cho các công việc trong pipeline. Mỗi node có:

- `id`: định danh ổn định trong snapshot.
- `costUnits`: số nguyên không âm mô tả chi phí hoặc đơn vị công việc, chỉ để minh họa phép tổng.
- `nextIds`: danh sách ID node có thể đi tới.

Một graph có thể chứa chu trình. Bài toán: **từ node A, tổng costUnits của những node phân biệt nào có thể tới được?**

Ta sẽ viết hai biểu diễn:

1. **Object graph** với `next` là mảng tham chiếu tới object.
2. **CSR** với mảng số `offsets`, `neighbors` và `costUnits`.

Hai cách dùng **cùng các hàng dữ liệu đã kiểm tra**; so sánh kết quả có thể xác nhận tính đúng trước khi đo hiệu năng.

### 8.1. Dữ liệu thô và hợp đồng lỗi

Các đoạn TypeScript từ `8.1` đến `8.7` được viết theo thứ tự để có thể ghép vào cùng một file.

```typescript
type JobRow = Readonly<{
  id: string;
  costUnits: number;
  nextIds: ReadonlyArray<string>;
}>;

type GraphErrorCode =
  | "INVALID_SHAPE"
  | "INVALID_ID"
  | "INVALID_WEIGHT"
  | "DUPLICATE_ID"
  | "MISSING_REFERENCE"
  | "DUPLICATE_EDGE"
  | "TOO_LARGE"
  | "ROOT_NOT_FOUND"
  | "SUM_OVERFLOW";

type GraphIssue = Readonly<{
  code: GraphErrorCode;
  path: string;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; issue: GraphIssue }>;

function success<T>(value: T): Result<T> {
  return { ok: true, value };
}

function failure<T = never>(
  code: GraphErrorCode,
  path: string,
  message: string
): Result<T> {
  return { ok: false, issue: { code, path, message } };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validGraphId(value: unknown): value is string {
  return typeof value === "string" &&
    value.length > 0 &&
    value.length <= 128 &&
    value.trim() === value;
}

function validCostUnits(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 2_147_483_647;
}
```

Giới hạn `costUnits` trong miền số nguyên có dấu 32-bit để dùng `Int32Array` mà không làm tràn biểu diễn. Giá trị 2.147.483.647 là giới hạn kiểu dữ liệu của ví dụ, **không phải quy tắc nghiệp vụ chung**.

### 8.2. Kiểm tra dữ liệu đầu vào ở ranh giới

Không được dùng `JSON.parse(text) as JobRow[]` thay cho kiểm tra runtime: TypeScript cast không xác minh payload.

```typescript
function parseJobRows(raw: unknown): Result<ReadonlyArray<JobRow>> {
  if (!Array.isArray(raw)) {
    return failure(
      "INVALID_SHAPE",
      "$",
      "Đồ thị phải là mảng các bản ghi."
    );
  }

  // Giới hạn minh họa tránh cấp phát quá lớn từ input tùy ý.
  if (raw.length > 1_000_000) {
    return failure(
      "TOO_LARGE",
      "$",
      "Vượt số node cho phép trong ví dụ."
    );
  }

  const rows: JobRow[] = [];

  for (let i = 0; i < raw.length; i++) {
    const entry: unknown = raw[i];
    const path = "$[" + i + "]";

    if (!isRecord(entry)) {
      return failure(
        "INVALID_SHAPE",
        path,
        "Mỗi node phải là object."
      );
    }

    if (!validGraphId(entry.id)) {
      return failure(
        "INVALID_ID",
        path + ".id",
        "ID phải là chuỗi đã chuẩn hóa, dài 1–128 ký tự."
      );
    }

    if (!validCostUnits(entry.costUnits)) {
      return failure(
        "INVALID_WEIGHT",
        path + ".costUnits",
        "costUnits phải là số nguyên trong miền int32 không âm."
      );
    }

    if (!Array.isArray(entry.nextIds)) {
      return failure(
        "INVALID_SHAPE",
        path + ".nextIds",
        "nextIds phải là mảng."
      );
    }

    const nextIds: string[] = [];
    for (let j = 0; j < entry.nextIds.length; j++) {
      const nextId: unknown = entry.nextIds[j];
      if (!validGraphId(nextId)) {
        return failure(
          "INVALID_ID",
          path + ".nextIds[" + j + "]",
          "ID cạnh không hợp lệ."
        );
      }
      nextIds.push(nextId);
    }

    rows.push({
      id: entry.id,
      costUnits: entry.costUnits,
      nextIds
    });
  }

  return success(rows);
}
```

Hàm trên kiểm tra **shape, miền biểu diễn, độ dài ID và giới hạn số node**. Nó chưa xác minh ID đích có tồn tại hoặc cạnh có trùng hay không: đó là phần kiểm tra **toàn vẹn tham chiếu** khi xây graph.

Với dữ liệu thực sự không tin cậy, nên bổ sung giới hạn **kích thước tổng payload, tổng số cạnh, độ sâu và deadline xử lý** ngay từ adapter/serializer. Ví dụ chỉ thực hiện giới hạn cạnh khi xây CSR ở bước sau.

### 8.3. Dựng object graph có tham chiếu trực tiếp

Builder dùng mutation **cục bộ** để gắn cạnh sau khi đã tạo tất cả node. Không công bố graph nếu phát hiện ID trùng hoặc tham chiếu bị thiếu.

```typescript
type ObjectJob = Readonly<{
  id: string;
  costUnits: number;
  next: ReadonlyArray<ObjectJob>;
}>;

type DraftJob = {
  id: string;
  costUnits: number;
  next: DraftJob[];
};

function buildObjectGraph(
  rows: ReadonlyArray<JobRow>
): Result<ReadonlyMap<string, ObjectJob>> {
  const byId = new Map<string, DraftJob>();

  for (const row of rows) {
    if (byId.has(row.id)) {
      return failure(
        "DUPLICATE_ID",
        row.id,
        "Một ID chỉ được có một node."
      );
    }
    byId.set(row.id, {
      id: row.id,
      costUnits: row.costUnits,
      next: []
    });
  }

  for (const row of rows) {
    const node = byId.get(row.id)!;
    const seen = new Set<string>();

    for (const nextId of row.nextIds) {
      if (seen.has(nextId)) {
        return failure(
          "DUPLICATE_EDGE",
          row.id,
          "Cạnh trùng trong nextIds."
        );
      }
      seen.add(nextId);

      const target = byId.get(nextId);
      if (target === undefined) {
        return failure(
          "MISSING_REFERENCE",
          row.id,
          "Cạnh trỏ tới ID không tồn tại."
        );
      }
      node.next.push(target);
    }
  }

  return success(byId);
}
```

**Lưu ý:** kiểu `ReadonlyMap` và `ReadonlyArray` là hợp đồng TypeScript ở biên; object và Map nội bộ **không được đóng băng runtime**. Hàm an toàn theo mô hình “builder là chủ sở hữu duy nhất, bên nhận chỉ đọc” nếu không ai cast hoặc dùng alias mutable để sửa graph.

Nếu cần một mô hình chống mutation cả ở runtime, phải đóng gói các tham chiếu, dùng API chỉ đọc thật sự, snapshot hóa hoặc thư viện/chiến lược phù hợp với graph có chu trình.

### 8.4. Duyệt object graph không đệ quy

Ta dùng BFS theo queue với **head index**, tránh `Array.shift()` lặp lại. Dùng `Set<ObjectJob>` để xử lý chu trình và chỉ cộng chi phí mỗi node một lần.

```typescript
function sumReachableObject(
  graph: ReadonlyMap<string, ObjectJob>,
  rootId: string
): Result<number> {
  const root = graph.get(rootId);
  if (root === undefined) {
    return failure(
      "ROOT_NOT_FOUND",
      rootId,
      "Không có node gốc."
    );
  }

  const visited = new Set<ObjectJob>([root]);
  const queue: ObjectJob[] = [root];
  let head = 0;
  let total = 0;

  while (head < queue.length) {
    const node = queue[head++];

    if (!Number.isSafeInteger(total + node.costUnits)) {
      return failure(
        "SUM_OVERFLOW",
        node.id,
        "Tổng vượt miền số nguyên an toàn."
      );
    }
    total += node.costUnits;

    for (const next of node.next) {
      if (visited.has(next)) continue;
      visited.add(next);
      queue.push(next);
    }
  }

  return success(total);
}
```

**Tập visited có ý nghĩa:** nếu A trỏ B và C, còn cả B lẫn C cùng trỏ D, ta cộng D **một lần**. Nếu bài toán yêu cầu đếm tổng chi phí **mỗi đường đi**, đó là một hợp đồng hoàn toàn khác, đặc biệt khi có chu trình.

**Đường truy cập bộ nhớ:** mỗi lần đọc `node.next` phải lấy mảng tham chiếu; rồi đọc từng `ObjectJob` để lấy chi phí và danh sách cạnh kế tiếp. Các object có thể phân tán; queue và visited còn làm phát sinh container/cấp phát phụ.

### 8.5. CSR: lưu danh sách kề trong các mảng số

**Compressed Sparse Row (CSR)** cho graph có hướng thường dùng:

- `offsets`: `V + 1` phần tử. Cạnh của node `i` nằm trong `neighbors[offsets[i] ... offsets[i+1])`.
- `neighbors`: `E` phần tử chỉ số node đích, các cạnh của một node nằm kề nhau trong mảng.
- `costUnits`: một cột chi phí theo node index.
- `idToIndex`: ánh xạ ID bên ngoài tới chỉ số dày đặc trong snapshot.

Ví dụ graph:

```text
A -> B, C
B -> D
C -> D
D -> A
E -> (không có cạnh)

Index:      A=0, B=1, C=2, D=3, E=4
offsets:    [0, 2, 3, 4, 5, 5]
neighbors:  [1, 2, 3, 3, 0]

A: neighbors[0..2) = [1, 2] => B, C
B: neighbors[2..3) = [3]    => D
C: neighbors[3..4) = [3]    => D
D: neighbors[4..5) = [0]    => A
E: neighbors[5..5) = []     => rỗng
```

CSR thường giúp đọc danh sách cạnh của một node như **một đoạn liên tục**, giảm object/container riêng cho từng danh sách. Tuy nhiên các ID đích trong `neighbors` có thể nhảy ngẫu nhiên khi đọc `costUnits[neighbor]`. Vì vậy CSR **giảm một số dạng indirection**, không biến mọi phép duyệt graph thành truy cập tuần tự hoàn toàn.

### 8.6. Dựng CSR với kiểm tra chỉ số và tham chiếu

```typescript
type CsrGraph = Readonly<{
  idToIndex: ReadonlyMap<string, number>;
  ids: ReadonlyArray<string>;
  offsets: Uint32Array;
  neighbors: Uint32Array;
  costUnits: Int32Array;
}>;

function buildCsrGraph(
  rows: ReadonlyArray<JobRow>
): Result<CsrGraph> {
  const n = rows.length;
  if (n > 1_000_000) {
    return failure(
      "TOO_LARGE",
      "$",
      "Vượt số node giới hạn trong ví dụ."
    );
  }

  const idToIndex = new Map<string, number>();

  for (let i = 0; i < n; i++) {
    const id = rows[i].id;
    if (idToIndex.has(id)) {
      return failure(
        "DUPLICATE_ID",
        id,
        "Một ID chỉ được có một node."
      );
    }
    idToIndex.set(id, i);
  }

  const offsets = new Uint32Array(n + 1);
  const costUnits = new Int32Array(n);
  let edgeTotal = 0;

  // Lượt 1: kiểm tra và tính vị trí bắt đầu mỗi danh sách cạnh.
  for (let i = 0; i < n; i++) {
    const row = rows[i];
    const seen = new Set<string>();

    for (const nextId of row.nextIds) {
      if (seen.has(nextId)) {
        return failure(
          "DUPLICATE_EDGE",
          row.id,
          "Cạnh trùng trong nextIds."
        );
      }
      seen.add(nextId);

      if (!idToIndex.has(nextId)) {
        return failure(
          "MISSING_REFERENCE",
          row.id,
          "Cạnh trỏ tới ID không tồn tại."
        );
      }
    }

    edgeTotal += row.nextIds.length;
    if (edgeTotal > 5_000_000) {
      return failure(
        "TOO_LARGE",
        row.id,
        "Vượt số cạnh giới hạn trong ví dụ."
      );
    }

    offsets[i + 1] = edgeTotal;
    costUnits[i] = row.costUnits;
  }

  // Lượt 2: ghi cạnh vào một vùng liên tục.
  const neighbors = new Uint32Array(edgeTotal);

  for (let i = 0; i < n; i++) {
    let cursor = offsets[i];

    for (const nextId of rows[i].nextIds) {
      neighbors[cursor++] = idToIndex.get(nextId)!;
    }
  }

  return success({
    idToIndex,
    ids: rows.map(row => row.id),
    offsets,
    neighbors,
    costUnits
  });
}
```

Trong pipeline ví dụ, `parseJobRows` là ranh giới đảm bảo `costUnits` thuộc miền int32 và `nextIds` có kiểu đúng. `buildCsrGraph` nhận **đầu vào đã kiểm tra**. Nếu ứng dụng cho phép code khác gọi builder trực tiếp với dữ liệu không đáng tin, phải bảo vệ hợp đồng ở điểm vào công khai đó nữa.

**Giới hạn typed array:** `Uint32Array` mã hóa chỉ số không dấu 32-bit; một graph vượt miền chỉ số hoặc giới hạn bộ nhớ/runtime cần biểu diễn khác. Ví dụ tự giới hạn ở một triệu node/năm triệu cạnh, nhỏ hơn nhiều miền tối đa, để tập trung vào ý tưởng và giảm nguy cơ cấp phát quá lớn.

### 8.7. Duyệt CSR và xử lý chu trình

```typescript
function sumReachableCsr(
  graph: CsrGraph,
  rootId: string
): Result<number> {
  const root = graph.idToIndex.get(rootId);
  if (root === undefined) {
    return failure(
      "ROOT_NOT_FOUND",
      rootId,
      "Không có node gốc."
    );
  }

  const nodeCount = graph.costUnits.length;
  const visited = new Uint8Array(nodeCount);
  const queue = new Uint32Array(nodeCount);

  let head = 0;
  let tail = 0;
  let total = 0;

  visited[root] = 1;
  queue[tail++] = root;

  while (head < tail) {
    const node = queue[head++];

    if (!Number.isSafeInteger(total + graph.costUnits[node])) {
      return failure(
        "SUM_OVERFLOW",
        graph.ids[node],
        "Tổng vượt miền số nguyên an toàn."
      );
    }
    total += graph.costUnits[node];

    const start = graph.offsets[node];
    const end = graph.offsets[node + 1];

    for (let pos = start; pos < end; pos++) {
      const next = graph.neighbors[pos];
      if (visited[next] !== 0) continue;

      visited[next] = 1;   // Đánh dấu khi đưa vào queue.
      queue[tail++] = next;
    }
  }

  return success(total);
}
```

**Vì sao queue không bị tràn `nodeCount`?** Mỗi node được đưa vào queue **tối đa một lần** do đánh dấu `visited` ngay trước khi enqueue. Điều này dựa trên bất biến CSR hợp lệ: chỉ số cạnh nằm trong khoảng `0..nodeCount-1` và không có thay đổi đồng thời vào buffer.

`Uint8Array` giúp lưu một byte mỗi cờ visited và `Uint32Array` lưu chỉ số queue. Cách này không cấp phát một object wrapper cho mỗi phần tử queue; dù vậy nó vẫn cần vùng nhớ \(O(V)\) cho visited và queue ở mỗi lượt BFS.

Nếu muốn tái sử dụng buffer cho nhiều BFS, phải xác định **quyền sở hữu**, vòng đời, cách reset visited và khả năng nhiều request cùng chạy. Tránh chia sẻ một visited array mutable giữa các request nếu không có cơ chế đồng bộ.

### 8.8. Chạy hai cách biểu diễn trên cùng dữ liệu

```typescript
const rawGraph: unknown = [
  { id: "A", costUnits: 10, nextIds: ["B", "C"] },
  { id: "B", costUnits: 20, nextIds: ["D"] },
  { id: "C", costUnits: 30, nextIds: ["D"] },
  { id: "D", costUnits: 40, nextIds: ["A"] },
  { id: "E", costUnits: 50, nextIds: [] }
];

const parsed = parseJobRows(rawGraph);

if (!parsed.ok) {
  console.error(parsed.issue);
} else {
  const objectGraph = buildObjectGraph(parsed.value);
  const csrGraph = buildCsrGraph(parsed.value);

  if (objectGraph.ok && csrGraph.ok) {
    const a = sumReachableObject(objectGraph.value, "A");
    const b = sumReachableCsr(csrGraph.value, "A");

    console.log(a); // { ok: true, value: 100 }
    console.log(b); // { ok: true, value: 100 }
  }
}
```

Node `E` không tới được từ `A`, nên không được cộng. Chu trình `D → A` không gây lặp vô hạn nhờ visited. Cả hai phép duyệt đều tính \(10+20+30+40=100\).

**Tổng bằng nhau chưa chứng minh hai cách luôn đúng**. Cần thêm test với graph rỗng, root không tồn tại, cạnh trùng, tham chiếu thiếu, self-loop, nhiều đường tới một node, graph rất sâu và tổng vượt miền số nguyên an toàn.

## 9. Phân tích độ phức tạp: đối tượng và CSR không có Big-O thần kỳ

Giả sử:

- \(V\) là số node.
- \(E\) là số cạnh.
- Đồ thị được coi là đủ hợp lệ và các phép tra map có chi phí trung bình kỳ vọng gần \(O(1)\).

| Công việc | Object graph | CSR |
|---|---|---|
| Dựng từ ID + danh sách cạnh | Kỳ vọng \(O(V+E)\) | Kỳ vọng \(O(V+E)\), cộng vài lượt đi qua dữ liệu |
| Duyệt BFS từ một node | \(O(V_r+E_r)\) trên phần tới được | \(O(V_r+E_r)\) trên phần tới được |
| Tìm node theo ID | Map tra khóa, kỳ vọng gần \(O(1)\) | Map ID → index, kỳ vọng gần \(O(1)\) |
| Quét toàn bộ cạnh của một node | Mảng tham chiếu tới object | Đoạn liên tục trong `neighbors` |
| Thêm/xóa cạnh | Có thể cập nhật mảng tham chiếu của node | Thường cần dời dữ liệu hoặc xây lại |
| Giữ snapshot cũ | Cần ownership/copy/structural sharing | Có thể công bố buffer mới, nhưng chi phí copy lớn |
| Bố trí payload | Object do runtime quản lý, có thể phân tán | Typed array có độ rộng phần tử cố định |
| Metadata/phần phụ | Node object, mảng con, tham chiếu, Map và GC | Offsets, neighbor indices, IDs/Map và buffer xây dựng |

**Điểm chính:** cả hai vẫn là \(O(V+E)\) cho một lượt BFS toàn graph. CSR có thể giảm hằng số và làm locality của các cạnh tốt hơn; nhưng nếu graph nhỏ hoặc thay đổi cạnh liên tục, chi phí dựng/chuyển đổi có thể khiến cách object hiệu quả hoặc dễ bảo trì hơn.

### 9.1. Ví dụ tính bytes cho các cột CSR

Với graph có \(V=1.000.000\) node và \(E=4.000.000\) cạnh, dùng:

- `offsets: Uint32Array(V + 1)` → \(4(V+1)=4.000.004\) byte.
- `neighbors: Uint32Array(E)` → \(4E=16.000.000\) byte.
- `costUnits: Int32Array(V)` → \(4V=4.000.000\) byte.

Tổng payload số của **ba buffer CSR chính**:

\[
M_{\text{CSR-core}}=4(V+1)+4E+4V
\]

\[
=24.000.004\text{ byte}\approx24\text{ MB (thập phân)}
\]

**Con số này không bao gồm**:

- `idToIndex` và chuỗi `ids`, cũng như mảng và object nguồn.
- Overhead của `ArrayBuffer`/typed-array view và runtime.
- Bộ nhớ builder sử dụng tạm thời.
- Bộ nhớ BFS: `visited` 1 byte/node và `queue` 4 byte/node → thêm khoảng **5 MB** cho một lượt BFS toàn kích thước.
- Các bản CSR cũ nếu có người đọc giữ snapshot.

Do vậy khoảng **29 MB** chỉ là payload ba buffer chính cộng visited/queue cho ví dụ, **không phải peak RSS hay heap tổng** của tiến trình. Nếu cùng lúc giữ cả object graph, dữ liệu nguồn và CSR để so sánh, peak memory có thể lớn hơn đáng kể.

### 9.2. Khi nào xây CSR đáng chi phí?

Một lần xây CSR có thêm các lượt quét và cấp phát. Nếu một request chỉ cần đi qua 5 node, dùng CSR toàn hệ thống có thể là lãng phí.

CSR đáng xem xét nếu:

- Graph tương đối ổn định.
- Có rất nhiều lượt duyệt hoặc truy vấn theo các cạnh.
- Bottleneck được đo là memory bandwidth/cache miss/cấp phát.
- Dữ liệu số có thể được biểu diễn bằng dense index an toàn.
- Có chiến lược cập nhật và công bố snapshot mới khi graph thay đổi.

Ngược lại, nếu mỗi request thêm/xóa cạnh liên tục, adjacency list hoặc graph object với quyền sở hữu rõ ràng có thể đơn giản hơn và rẻ hơn về tổng chi phí.

## 10. Cấu trúc dữ liệu không chỉ có hai cực “object” và “flat”

Có nhiều phương án nằm giữa:

### 10.1. Array of Structures (AoS)

Một mảng các bản ghi:

```typescript
type PositionRecord = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const records: ReadonlyArray<PositionRecord> = [
  { id: 1, x: 0, y: 0, vx: 2, vy: 1 },
  { id: 2, x: 5, y: 8, vx: 1, vy: 3 }
];
```

Mỗi record có các thuộc tính liên quan, thuận tiện khi một use case đọc **nhiều trường của cùng một thực thể**. Nhưng `Array<object>` trong JavaScript không đảm bảo một mảng struct phẳng giống C/C++.

### 10.2. Structure of Arrays (SoA)

Chia thành các cột số:

```typescript
type PositionColumns = Readonly<{
  entityIds: Uint32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function advanceX(
  columns: PositionColumns,
  dt: number
): void {
  const n = columns.x.length;

  if (
    columns.vx.length !== n ||
    columns.y.length !== n ||
    columns.vy.length !== n ||
    columns.entityIds.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Các cột không khớp hoặc dt không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    columns.x[i] += columns.vx[i] * dt;
  }
}
```

Nếu phép xử lý chỉ cần `x` và `vx`, SoA giúp không phải đi qua các trường lạnh. Nhưng hàm `advanceX` **sửa buffer tại chỗ**: chỉ dùng khi có quyền sở hữu phù hợp; `Readonly<...>` không đóng băng typed array ở runtime.

### 10.3. Chunked/AoSoA

Có thể chia nhiều entity thành chunk nhỏ, trong mỗi chunk bố trí SoA hoặc một nhóm record cố định (AoSoA, Array of Structures of Arrays). Cách này cân bằng:

- Duyệt trường số theo nhóm.
- Phân vùng công việc giữa worker.
- Giới hạn vùng cần copy khi ghi.
- Tận dụng cache tốt với working set phù hợp.

Đổi lại là chi phí tìm chunk, quản lý index, di chuyển entity giữa chunk và bảo đảm ID không bị tái sử dụng sai.

### 10.4. ECS: entity ID và component storage

Trong **Entity–Component–System (ECS)**, entity thường là ID/handle. Component như Position, Velocity, Health được lưu tách khỏi logic của các system. Khi các entity có cùng component được nhóm hợp lý, system có thể đọc một dãy dữ liệu phù hợp với phép xử lý.

Tuy nhiên:

- ECS không tự bảo đảm locality; cách tổ chức storage và query mới quyết định.
- ECS không thay thế invariant nghiệp vụ, vòng đời hay kiểm tra ID hợp lệ.
- Khi thêm/xóa component có thể cần di chuyển dữ liệu giữa các nhóm/archetype.
- Một hệ thống CRUD với vài bản ghi thường không cần ECS.

## 11. Đọc theo quan hệ: graph traversal, database join và batch

Trong một request hiển thị chi tiết đơn hàng, code có thể cần `Order → Customer → OrderLine → Product`. Nếu mỗi bước `order.customer` hoặc `line.product` của ORM **gây truy vấn database ngầm**, vấn đề lớn nhất thường là **I/O round-trip**, không phải cache miss của object graph.

### 11.1. N+1 queries khác với pointer chasing

```text
Trường hợp A — graph đã có trong RAM:
order.lines[i].product.name
=> các lần đọc tham chiếu trong bộ nhớ

Trường hợp B — lazy loading qua ORM:
order.lines[i].product.name
=> có thể kích hoạt truy vấn SQL / network
```

Hai đoạn code trông giống nhau nhưng chi phí khác nhau nhiều bậc. Đừng tối ưu bố trí heap trước khi biết đây có phải **N+1 query** hay không.

Các hướng giảm I/O:

- Dùng **projection** chỉ đọc trường cần thiết.
- **JOIN** có kiểm soát trong database khi dữ liệu quan hệ phù hợp.
- **Batch fetch** nhiều ID trong một truy vấn thay vì gọi một query cho mỗi bản ghi.
- Kiểm tra query plan và index theo điều kiện lọc.
- Phân trang hoặc streaming khi tập dữ liệu lớn.

### 11.2. Không phải mọi graph đều nên tải hết vào RAM

Nếu dữ liệu nằm trong database và service chỉ xử lý một đơn mỗi request, nạp hàng triệu đơn và dựng CSR có thể làm tăng RAM, thời gian khởi động và độ trễ đồng bộ.

Một phép đọc nghiệp vụ phù hợp có thể là:

```text
Repository lấy một aggregate/projection cần thiết
    -> Adapter kiểm tra hợp đồng
    -> Phép biến đổi thuần trong RAM
    -> DTO hoặc trạng thái kế tiếp
```

Với job phân tích graph lớn, mô hình ngược lại có thể hợp lý: nạp một snapshot theo batch hoặc stream, xây index dùng lại, chạy nhiều thuật toán rồi giải phóng.

### 11.3. Hợp đồng giữa phân tán trong RAM và phân tán giữa dịch vụ

Nếu cạnh `A → B` nằm ở một service khác, việc duyệt graph có thể phát sinh **RPC fan-out**, timeout hoặc dữ liệu không nhất quán. Cần batch request, cache có phiên bản, quy tắc lỗi một phần và deadline. CSR trên một process không giải quyết được những vấn đề đó.

## 12. Immutability, quyền sở hữu và phiên bản graph

Các mẫu có graph lớn thường đối mặt với hai kiểu nhu cầu đối nghịch:

- **Nhiều reader:** muốn giữ một snapshot ổn định.
- **Writer:** muốn thêm, xóa hoặc đổi node/cạnh với chi phí thấp.

### 12.1. Read-only snapshot và mutable draft

Một thiết kế có thể:

1. Đọc hoặc nhận graph phiên bản `v`.
2. Tạo một **draft thuộc sở hữu riêng** để áp dụng command.
3. Kiểm tra ID, cạnh, invariant và version.
4. Công bố snapshot `v+1` khi hoàn tất.
5. Giữ snapshot cũ tới khi không còn reader.

Với object graph, draft có thể dùng copy-on-write theo những object/container trên đường sửa. Với CSR, cách đơn giản thường là tạo buffer mới rồi công bố nguyên khối; nếu thay ít cạnh trên một graph khổng lồ, **chunked/persistent representation** có thể giảm số byte phải copy nhưng tăng phức tạp.

### 12.2. Readonly không phải deep immutability

`ReadonlyMap` chỉ ngăn `set`/`delete` ở mức kiểu TS thông thường. Một `Uint32Array` trong một object `Readonly` vẫn có thể bị ghi qua tham chiếu của người giữ buffer.

Do đó cần:

- Một **owner duy nhất** đối với vùng mutable.
- Không để API đọc giữ alias có thể viết.
- Với input ngoài, parse/clone hợp đồng rõ ràng.
- Giao thức vòng đời buffer nếu tái sử dụng vùng nhớ.
- Kiểm tra phiên bản/CAS khi nhiều writer cùng cập nhật nguồn dữ liệu.

### 12.3. Snapshot trong RAM không thay thế transaction

Hai request cùng đọc version 5, mỗi request dựng một graph version 6 hợp lệ. Nếu cả hai ghi đè không kiểm tra version, có thể **mất cập nhật**.

Giao thức lưu nên có thao tác **kiểm tra và ghi nguyên tử** hoặc transaction phù hợp; với nhiều dịch vụ còn cần idempotency và cách xử lý lỗi từng phần.

Một graph CSR bất biến sau khi xây dựng **không chứng minh** dữ liệu đã được đọc từ một snapshot database nhất quán. Khi cần tính nhất quán, tầng I/O phải thiết kế isolation/version/transaction cho việc đọc và ghi.

## 13. Tối ưu bằng batch: giảm overhead nhưng giữ thứ tự

Từ graph object, một batch truy vấn có thể cần đi qua 10.000 root. Nếu mỗi root lại:

- Đọc catalog bên ngoài qua network.
- Dựng lại cùng một index ID.
- Tạo nhiều object trung gian.
- Cấp phát lại những buffer dùng chung.

thì chi phí lặp có thể lớn hơn bản thân phép duyệt.

Một số lựa chọn:

- **Dựng chỉ mục một lần** cho snapshot rồi dùng lại cho nhiều root.
- **Batch lookup** nhiều ID thay vì gọi một request cho mỗi node.
- **Tái sử dụng buffer visited** có vòng đời rõ nếu các BFS xử lý tuần tự.
- **Chunking** graph để giới hạn working set.
- **Nhóm công việc độc lập** theo phân vùng dữ liệu để cải thiện locality và giảm tranh chấp.

Nhưng phải nhớ:

- Đổi thứ tự xử lý có thể làm thay đổi kết quả nếu phép toán có phụ thuộc.
- Một batch rất lớn có thể làm tăng tail latency và peak memory.
- Tái sử dụng buffer mutable giữa hai request song song dễ tạo race.
- Caching/index phải có chính sách độ mới và phiên bản.

**Batch là lựa chọn về ranh giới công việc**, không phải lời hứa rằng mọi phép duyệt graph sẽ nhanh hơn.

## 14. Concurrency: false sharing, ownership và NUMA

Khi nhiều lõi xử lý graph lớn, dữ liệu phân tán còn có tác động đến việc chia công việc.

### 14.1. False sharing

Hai worker có thể ghi **hai bộ đếm khác nhau** nhưng vô tình nằm trên cùng cache line. Cache coherence phải phối hợp việc cập nhật line đó, làm tăng traffic dù không có xung đột logic trên một biến.

Cách giảm khi đã đo được:

- Cho mỗi worker một **local counter**, sau đó reduce.
- Chia graph theo **chunk** với vùng ghi riêng.
- Căn chỉnh/padding cấu trúc chia sẻ nếu runtime/ISA cho phép và hiệu quả đã được xác minh.

Padding tăng memory footprint và không phải lúc nào cũng giảm tổng thời gian; đừng áp dụng đại trà.

### 14.2. Data race khác cache coherence

Phần cứng có cache coherence không biến phép `count = count + 1` thành một transaction nguyên tử. Nếu hai worker sửa cùng biến, cần atomic/lock hoặc owner model.

Với JavaScript thông thường, các worker không tự động chia sẻ object heap; dùng `SharedArrayBuffer` và `Atomics` lại có một mô hình đồng bộ riêng. Không thể coi `Readonly` trong TypeScript là cơ chế đồng bộ luồng.

### 14.3. NUMA

Trên một số máy nhiều socket/miền bộ nhớ, vùng RAM gần một lõi có thể được truy cập nhanh hơn vùng RAM thuộc miền xa (NUMA). Graph quá lớn và các worker di chuyển qua nhiều node có thể bị ảnh hưởng.

Dù vậy, nên tối ưu ở mức **algorithm, dữ liệu cần đọc và cách phân vùng** trước khi điều chỉnh thread pinning, memory affinity hay cấu hình NUMA. Với service nhỏ, loại tinh chỉnh này thường không phải bottleneck.

## 15. Benchmark công bằng giữa object graph và CSR

Một benchmark tốt phải trả lời **một câu hỏi cụ thể**: trên workload nào, kích thước nào, với số lần dùng lại graph bao nhiêu, CSR có cải thiện mục tiêu thực không?

### 15.1. Hai nhóm chi phí phải tách và ghép lại

1. **Chi phí dựng model:** parse, kiểm tra, lập ID index, tạo node object hoặc buffer CSR.
2. **Chi phí sử dụng:** truy vấn root, BFS/DFS, tính toán trên payload, giữ snapshot và GC.

Nếu dữ liệu được dựng **một lần và truy vấn một triệu lần**, chi phí truy vấn chi phối. Nếu chỉ truy vấn **một lần**, thời gian dựng có thể chi phối.

Hãy báo cả:

\[
T_{\text{end-to-end}} =
T_{\text{decode}}+
T_{\text{validate}}+
T_{\text{build}}+
T_{\text{queries}}+
T_{\text{output}}
\]

Với pipeline thực, còn có I/O, xếp hàng, phân bổ tài nguyên và đồng bộ. **Không chỉ đo hàm BFS** rồi kết luận ứng dụng sẽ nhanh hơn tương ứng.

### 15.2. Chỉ số cần đo

| Chỉ số | Giá trị phân tích |
|---|---|
| Thời gian dựng mô hình | Có đáng trả chi phí chuyển sang CSR? |
| Thời gian BFS cho từng tập root | Mẫu truy cập có thuận cho CSR? |
| Số node/cạnh thực sự được tới | So sánh công việc tương đương |
| p50/p95/p99 khi truy vấn tương tác | Tail latency có thay đổi? |
| Throughput các truy vấn độc lập | Có cải thiện khi nhiều root? |
| Heap/RSS và peak memory | Có vượt ngân sách RAM khi giữ cả hai model? |
| Allocation rate và GC pause | Object graph có tạo nhiều áp lực GC? |
| CPU stalls/cache/TLB counters (nếu có) | Giả thuyết về indirection/locality có được ủng hộ? |
| Tính đúng và lỗi dữ liệu | Có đổi ngữ nghĩa khi tối ưu? |

### 15.3. Thử thay đổi kích thước và hình dạng graph

Đừng chỉ dùng graph tạo ngẫu nhiên hoàn toàn. Hãy thử:

- **Chuỗi dài:** nhiều node nối tiếp, dễ lộ pointer chasing.
- **Ngôi sao:** một node có rất nhiều cạnh, quét một danh sách lớn.
- **Graph thưa:** ít cạnh trên mỗi node.
- **Graph dày:** nhiều cạnh, dễ tăng băng thông và memory.
- **Nhiều thành phần tách rời:** root thường chỉ đi qua tập nhỏ.
- **Nhiều node chung:** cùng node có thể được gặp từ nhiều đường.
- **Graph liên tục thay đổi:** phải tính chi phí rebuild CSR.

Và thử các tỷ lệ **số lượt truy vấn / số lần cập nhật** khác nhau. Một mô hình nhanh ở trạng thái đọc-nhiều có thể không phù hợp với workload ghi-nhiều.

### 15.4. Khung đo TypeScript minh họa

Đo các hàm đã định nghĩa mà không đưa ra con số được bịa:

```typescript
type TimedResult = Readonly<{
  elapsedMs: number;
  checksum: number;
}>;

function timeObjectQueries(
  graph: ReadonlyMap<string, ObjectJob>,
  roots: ReadonlyArray<string>
): TimedResult {
  const started = performance.now();
  let checksum = 0;

  for (const root of roots) {
    const result = sumReachableObject(graph, root);
    if (!result.ok) throw new Error(result.issue.code);
    checksum += result.value;
  }

  return {
    elapsedMs: performance.now() - started,
    checksum
  };
}

function timeCsrQueries(
  graph: CsrGraph,
  roots: ReadonlyArray<string>
): TimedResult {
  const started = performance.now();
  let checksum = 0;

  for (const root of roots) {
    const result = sumReachableCsr(graph, root);
    if (!result.ok) throw new Error(result.issue.code);
    checksum += result.value;
  }

  return {
    elapsedMs: performance.now() - started,
    checksum
  };
}
```

Các hàm đo chỉ bao gồm **giai đoạn truy vấn**, không có thời gian xây model. Phải đo `buildObjectGraph` và `buildCsrGraph` riêng, rồi tổng hợp theo số lần dùng lại thực tế.

Ngoài ra:

- Warm-up JIT trước khi ghi kết quả.
- Chạy nhiều lượt và báo phân bố, không dùng một phép đo duy nhất.
- Đảo thứ tự benchmark để giảm tác động cache/JIT.
- Dùng cùng tập root và cùng dữ liệu.
- Kiểm tra checksum và cả lỗi; nếu tổng vượt miền số nguyên an toàn thì dùng accumulator/cách kiểm tra khác phù hợp.
- Đo cả peak memory, không chỉ `elapsedMs`.
- Dùng profiler phù hợp; không suy ra cache-miss rate chỉ từ tốc độ.
- Một kết quả trong trình duyệt hoặc laptop không đại diện cho mọi server CPU.

**Không được tối ưu bằng cách bỏ bước visited hoặc bỏ kiểm tra tràn tổng** chỉ để có kết quả benchmark nhanh hơn mà sai hợp đồng.

## 16. Những hiểu lầm phổ biến

| Hiểu lầm | Điều cần hiểu đúng |
|---|---|
| “Object graph luôn chậm.” | Graph nhỏ, nằm trong cache hoặc ít truy cập có thể rất phù hợp. |
| “Mảng object trong JS là mảng struct liên tục.” | Tham chiếu phần tử có thứ tự; layout object phụ thuộc runtime. |
| “Một tham chiếu JS đúng là một con trỏ 64-bit.” | Biểu diễn nội bộ do engine quyết định; có thể có pointer compression. |
| “Chuyển sang ID + Map là xóa được indirection.” | Map có hashing và truy cập riêng; dense index/CSR mới giảm một số dạng gián tiếp. |
| “CSR làm mọi truy cập thành tuần tự.” | Cạnh liên tục theo node; truy cập node đích vẫn có thể ngẫu nhiên. |
| “Hai BFS \(O(V+E)\) phải chạy nhanh như nhau.” | Allocation, cache, TLB, memory bandwidth và hằng số khác. |
| “ReadonlyMap/Readonly làm dữ liệu bất biến thật.” | TypeScript chỉ ràng buộc tĩnh; alias runtime vẫn có thể ghi. |
| “Object graph có chu trình không thể xử lý.” | Có thể duyệt bằng visited và thuật toán lặp; serialization cần định dạng khác. |
| “Copy sâu graph luôn an toàn.” | Có chu trình, alias identity, chi phí RAM/CPU và tài nguyên đặc biệt. |
| “CSR là lựa chọn tốt nhất cho graph luôn đổi.” | Chèn/xóa cạnh có thể đòi rebuild hoặc chuyển vùng lớn. |
| “Cache miss luôn là truy cập SSD.” | Thường được phục vụ từ cache khác hoặc RAM; page fault là cơ chế khác. |
| “Bố trí phẳng tự giải quyết N+1 query.” | N+1 là vấn đề I/O tại tầng ORM/repository; cần batch fetch/projection. |
| “ECS và SIMD luôn tăng tốc độ.” | Phải có mẫu truy cập và đường thực thi tương thích; cần đo. |
| “Dùng typed array thì dữ liệu tiền sẽ chính xác.” | Phải chọn miền số, precision và overflow theo hợp đồng. |
| “Benchmark truy vấn là đủ.” | Nếu chỉ dùng graph một lần, thời gian dựng có thể quan trọng hơn. |

## 17. Bài tập thực hành

### Bài 1 — vẽ đường truy cập của object graph

Cho chuỗi `Node A → Node B → Node C → Node D`, mỗi node chứa `next` và `cost`.

**Yêu cầu:** vẽ những lần đọc phụ thuộc để tính tổng `cost`. Giải thích vì sao bốn node cùng thuộc một graph logic không có nghĩa chúng nằm cạnh nhau trong RAM.

**Gợi ý:** muốn tới node kế tiếp phải đọc `next` của node hiện tại; vị trí object do allocator/runtime quyết định.

### Bài 2 — tính payload CSR

Có \(V=200.000\) node và \(E=600.000\) cạnh. Dùng `Uint32Array` cho offsets/neighbors và `Int32Array` cho weight.

**Yêu cầu:** tính payload byte cho ba buffer chính và thêm visited một byte/node, queue bốn byte/node. Chỉ ra ít nhất bốn loại chi phí chưa được tính.

**Gợi ý:** \(4(V+1)+4E+4V=4.000.004\) byte cho CSR core; visited + queue là \(5V=1.000.000\) byte. Chưa tính ID/Map, bản ghi nguồn, overhead runtime, builder/snapshot cũ.

### Bài 3 — tìm lỗi khi bỏ visited

Một graph có `A → B` và `B → A`. Một lập trình viên viết BFS chỉ enqueue cạnh mà không có tập visited.

**Yêu cầu:** phân tích điều gì xảy ra. Khi hai đường `A → B → D` và `A → C → D` cùng tới D, bạn phải tính D một lần hay hai lần trong bài toán của ví dụ?

**Gợi ý:** không có visited, chu trình có thể chạy mãi. Trong bài này, mỗi node phân biệt được cộng đúng một lần.

### Bài 4 — phân biệt danh tính và vị trí

Một hệ thống đánh ID ngoài `U-123` thành index 7, nhưng xóa node rồi dùng lại slot 7 cho `U-999`.

**Yêu cầu:** mô tả lỗi stale handle. Đề xuất cơ chế giữ tham chiếu an toàn.

**Gợi ý:** ID ổn định hoặc generation/version cho slot. Không để handle cũ trỏ nhầm entity mới.

### Bài 5 — chọn bố cục cho ba tình huống

1. API tra chi tiết một đơn hàng 5 dòng mỗi request.
2. Job chạy BFS trên graph tĩnh 5 triệu cạnh, hàng chục nghìn root.
3. Ứng dụng editor thường xuyên thêm/xóa cạnh trên graph vài trăm node.

**Yêu cầu:** chọn object graph, ID + Map, CSR hay giải pháp lai cho từng trường hợp. Giải thích cả chi phí dựng, cập nhật và bộ nhớ.

**Gợi ý:** API nhỏ ưu tiên projection và tính nhất quán; job graph tĩnh có thể thử CSR; editor nhỏ/ghi-nhiều có thể dùng adjacency list hoặc object graph dễ thao tác.

### Bài 6 — aliasing và dữ liệu lịch sử

Hai dòng hóa đơn trỏ tới cùng object `Product` đang có `priceVnd = 50.000`. Sau đó giá được sửa thành 60.000.

**Yêu cầu:** cho biết lỗi nếu hóa đơn lịch sử luôn tính bằng `line.product.priceVnd`. Thiết kế lại dữ liệu để phân biệt giá hiện tại với giá khi đặt.

**Gợi ý:** lưu `unitPriceVndAtOrder` trên dòng hoặc snapshot giá có phiên bản. Quan hệ dùng chung không đồng nghĩa mọi thuộc tính phải dùng chung ngữ nghĩa theo thời gian.

### Bài 7 — CSR và tính đúng

Cho danh sách:

```text
A -> [B, C]
B -> [D]
C -> [D]
D -> [A]
E -> []
```

**Yêu cầu:** viết `offsets` và `neighbors` khi đánh số A=0, B=1, C=2, D=3, E=4. Duyệt từ A và xác định những node tới được.

**Gợi ý:** `offsets = [0, 2, 3, 4, 5, 5]`, `neighbors = [1, 2, 3, 3, 0]`; node tới được A, B, C, D.

### Bài 8 — phân biệt TLB, cache và page fault

Một profiler cho biết cache misses tăng khi graph tăng từ 10.000 lên 10 triệu node.

**Yêu cầu:** có thể kết luận chắc chắn rằng máy đang đọc SSD cho mỗi cạnh không? Những số liệu nào khác sẽ giúp xác định bottleneck?

**Gợi ý:** không. Cần CPU cycles/stalls, memory bandwidth, LLC misses, TLB misses, page faults, heap/RSS, số cạnh được duyệt và thời gian truy vấn.

### Bài 9 — thiết kế benchmark công bằng

Một nhóm đo chỉ BFS trên CSR nhưng đo cả parse + build + BFS cho object graph, rồi tuyên bố CSR nhanh hơn 10 lần.

**Yêu cầu:** chỉ ra vấn đề và đề xuất hai cách báo kết quả phù hợp với hai workload: “dựng một lần, duyệt một lần” và “dựng một lần, duyệt 10.000 lần”.

**Gợi ý:** luôn báo riêng build và query, rồi tính tổng với tần suất thực. Giữ cùng đầu vào, output và điều kiện benchmark.

### Bài 10 — batch và dữ liệu phân tán giữa máy

Mỗi cạnh của một graph dependency trỏ tới ID công việc ở một service khác, nên BFS naïve thực hiện hàng nghìn request mạng nối tiếp.

**Yêu cầu:** vì sao chuyển `Node` sang `Uint32Array` trong một service chưa đủ giải quyết? Đề xuất những cải tiến ở ranh giới I/O.

**Gợi ý:** bottleneck là RPC fan-out/latency. Cần batch fetch, projection, cache với phiên bản, hạn chế truy cập, timeout và chiến lược lỗi một phần.

### Bài 11 — snapshot và cập nhật cạnh

Một reader giữ CSR phiên bản 8 trong khi writer muốn thêm cạnh vào graph.

**Yêu cầu:** giải thích vì sao writer không nên sửa buffer phiên bản 8 tại chỗ. Nêu chiến lược tạo phiên bản 9 và tradeoff bộ nhớ.

**Gợi ý:** tạo snapshot mới rồi công bố, hoặc dùng chunk/persistent structure có ownership. Reader cũ phải tiếp tục thấy nội dung phiên bản 8; peak memory có thể bao gồm cả hai phiên bản.

### Bài 12 — AoS, SoA và thuộc tính lạnh

Một triệu entity có `x, y, vx, vy, displayName, metadata`, nhưng system vị trí chỉ dùng `x` và `vx`.

**Yêu cầu:** đề xuất hot/cold split. Vì sao không nên ép `displayName` thành số và đưa vào cùng typed array? Cần bảo đảm gì về index?

**Gợi ý:** số trong typed array cho đường tính; tên/metadata ở nguồn riêng theo ID. Phải giữ mapping ID ↔ index nhất quán khi chèn/xóa.

## 18. Checklist áp dụng trong dự án

Trước khi đổi object graph sang dạng phẳng, hãy trả lời:

1. **Quan hệ logic là gì?** Một–nhiều, nhiều–nhiều, chu trình, quyền sở hữu và vòng đời nào?
2. **Phép toán thực tế là gì?** BFS, DFS, tra ID, join, quét payload số hay thêm/xóa cạnh?
3. **Dữ liệu lớn tới đâu?** \(V\), \(E\), số trường nóng/lạnh, kích thước working set, số phiên bản giữ lại.
4. **Nút thắt đã đo là gì?** CPU, memory stall, bandwidth, GC, network, database hay contention?
5. **Bố cục hiện tại có indirection không cần thiết không?** Object/mảng con/hash lookup qua bao nhiêu bước?
6. **Có thể dùng ID/index mà giữ đúng danh tính không?** Cần generation/version không?
7. **Có cần thêm chỉ mục?** Nếu dùng Map/CSR, bao nhiêu lần truy vấn mới bù chi phí dựng?
8. **Ai sở hữu quyền ghi?** Typed array, Map và graph snapshot có alias mutable không?
9. **Cập nhật xảy ra bao lâu một lần?** Object list dễ sửa hay CSR tĩnh có lợi hơn?
10. **Có thay đổi thứ tự tính toán không?** Floating-point, nghiệp vụ “first match wins” hoặc hiệu ứng phụ có yêu cầu gì?
11. **Bộ nhớ đỉnh là bao nhiêu?** Tính cả nguồn, builder, index, visited, queue và snapshot cũ.
12. **Đã kiểm tra cùng kết quả chưa?** Đặc biệt với graph chu trình, node trùng, cạnh thiếu và dữ liệu quá lớn.
13. **Có đo cả xây dựng và truy vấn không?** Không chỉ microbenchmark đường nóng.
14. **Có cần dữ liệu mới nhất từ database/service không?** Snapshot RAM và typed array không tự bảo đảm consistency.
15. **Độ phức tạp mới có đáng bảo trì không?** Giữ giải pháp đơn giản nếu lợi ích đo được không đáng kể.

## 19. Ghi nhớ

- **Object graph** thuận tiện biểu diễn quan hệ trực tiếp, nhưng các object không bảo đảm nằm liên tục trong bộ nhớ; nhiều tham chiếu có thể dẫn đến pointer chasing.
- **Indirection** tạo thêm phụ thuộc khi đọc dữ liệu và có thể tăng cache/TLB miss; độ phức tạp \(O(N)\) không phản ánh đầy đủ chi phí phần cứng.
- **Aliasing và chu trình** vừa là vấn đề tính đúng vừa làm deep clone, serialization, GC và traversal khó hơn; cần hợp đồng ownership và visited.
- **ID + Map, adjacency list và CSR** là những cách biểu diễn cùng graph với đánh đổi khác nhau về độ dễ thay đổi, metadata, locality và chi phí dựng.
- **CSR** đặt danh sách cạnh thành các đoạn liên tục trong typed array; nó không bảo đảm mọi truy cập node đích là tuần tự hoặc nhanh hơn object graph trên mọi workload.
- **SoA, hot/cold split, chunking, ECS và batch** có thể giúp đường xử lý số lớn đọc đúng các trường cần thiết.
- **Tính bất biến và đồng thời** phải được thiết kế rõ khi giữ nhiều snapshot hoặc dùng buffer chia sẻ; `Readonly` không thay thế cơ chế runtime.
- **Bộ nhớ trong RAM và dữ liệu phân tán giữa máy là hai vấn đề khác nhau**; database/network round-trip thường cần giải pháp I/O chứ không phải chỉ thay layout.
- **Tối ưu phải có bằng chứng:** đo build, query, RAM, GC, latency và tính đúng; không chọn cấu trúc chỉ vì có tên “data-oriented”.

Khi tiếp cận một đồ thị dữ liệu, hãy bắt đầu bằng **quan hệ và hợp đồng đúng**, rồi nhìn sang **đường đi vật lý gần đúng của dữ liệu**: có bao nhiêu lần phải đi qua tham chiếu, bao nhiêu byte bị đọc thừa, tập nóng có thể nằm trong cache không và những thao tác nào đáng gom lô. Việc tách dữ liệu khỏi hành vi, biểu diễn theo ID và chọn bố cục phù hợp có thể làm hệ thống **dễ kiểm thử, ít trạng thái ngầm và hiệu quả hơn** — nhưng chỉ khi lợi ích được xác nhận trên workload thực tế.
