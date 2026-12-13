# Bảng tra cứu, chỉ mục gián tiếp và chi phí truy cập bổ sung

## 1. Bài toán: tra cứu nhanh về thuật toán chưa chắc đã nhanh trên CPU

Trong **Data Oriented Programming (DOP)**, chúng ta đặt dữ liệu, hợp đồng và phép xử lý ở vị trí trung tâm. Ở góc nhìn bố trí bộ nhớ, ta còn cần hiểu cách những giá trị đó được truy cập qua cache, TLB và bộ nhớ chính. Một thiết kế dễ gặp là: giữ dữ liệu ở một vùng liên tục để xử lý theo lô, đồng thời tạo một **bảng tra cứu** nhằm tìm đúng phần tử bằng mã định danh.

Ví dụ, một hệ thống học tập có một triệu học viên. Phép phân tích tiến độ muốn quét liên tục các cột `completedLessons` và `totalLessons`, còn API cần truy vấn tiến độ của một `learnerId` cụ thể. Nếu các ID không liên tiếp, API không thể trực tiếp dùng ID làm chỉ số trong mảng cột. Ta cần một **chỉ mục từ ID logic đến vị trí vật lý**.

Giải pháp này có lợi: dữ liệu chính có thể được bố trí thuận lợi cho quét tuần tự và SIMD, trong khi chỉ mục cung cấp khả năng tra cứu nhanh. Nhưng mỗi lần đi qua chỉ mục là một lần truy cập bổ sung, có thể đòi nạp thêm cache line, thậm chí chờ DRAM. Vì vậy:

> **Ít phép toán trong thuật toán không đồng nghĩa với ít thời gian chờ bộ nhớ.**

Bài học giúp bạn:

1. Phân biệt truy cập trực tiếp, bảng tra cứu, chỉ mục gián tiếp và nhiều tầng tham chiếu.
2. Giải thích **dependent load**, cache miss, TLB miss và memory-level parallelism.
3. Chọn giữa direct indexing, hash table, sorted index, sparse set và ánh xạ ID–vị trí.
4. Thiết kế thao tác tìm kiếm, duyệt theo chỉ mục, thêm/xóa và compact dữ liệu mà không phá bất biến.
5. Nhận diện tradeoff giữa độ ổn định của ID, locality, bộ nhớ phụ, khả năng SIMD và chi phí duy trì chỉ mục.
6. Lập benchmark so sánh đúng workload đọc ngẫu nhiên, quét liên tục, cập nhật và xử lý theo lô.

Trong bài, “chỉ mục” có nghĩa là cấu trúc phục vụ tra cứu; nó không nhất thiết là chỉ mục của cơ sở dữ liệu. Những kỹ thuật tương tự còn xuất hiện trong ECS, đồ thị, cột dữ liệu, bộ máy tìm kiếm và ứng dụng phân tích.

## 2. Truy cập trực tiếp và gián tiếp khác nhau ở đâu?

Giả sử dữ liệu giá trị được đặt liên tiếp:

~~~text
values:       [17, 20, 11, 45, 29, 36]
position:       0   1   2   3   4   5
~~~

Để đọc vị trí 3, CPU có thể tính địa chỉ từ base và kích thước phần tử:

\[
\text{address}(i) = \text{base} + i \times \text{sizeof(element)}
\]

Nếu `i` đã biết, đây là **truy cập theo chỉ số trực tiếp**.

Nhưng nếu caller chỉ biết `learnerId = 9042`, còn hàng của học viên này đang ở vị trí 3, ta cần một ánh xạ:

~~~text
logical ID: learnerId=9042
                |
                v
lookup / index: 9042 -> position=3
                |
                v
physical data: values[3] -> 45
~~~

Thao tác gồm ít nhất hai bước khái niệm:

1. **Tra cứu metadata** để tìm `position` tương ứng với ID.
2. **Dùng position** để truy cập giá trị.

Khi vị trí phải được đọc từ bộ nhớ trước khi biết địa chỉ giá trị, bước 2 **phụ thuộc** kết quả bước 1. Nếu hai vùng nhớ đều cache miss, CPU có thể phải chờ tuần tự nhiều tầng; không phải mọi lần đọc đều tự động chạy song song.

### Các thuật ngữ dễ nhầm

| Thuật ngữ | Vai trò | Ví dụ |
|---|---|---|
| **ID logic** | Danh tính ổn định theo hợp đồng nghiệp vụ | `learnerId = 9042` |
| **Index / position vật lý** | Vị trí hiện tại trong mảng/buffer | `position = 3` |
| **Lookup table** | Ánh xạ khóa sang giá trị hoặc vị trí | `Map<learnerId, position>` |
| **Indirect index** | Mảng vị trí được dùng để truy cập mảng khác | `values[positions[i]]` |
| **Pointer/reference** | Địa chỉ/tham chiếu đến object hoặc vùng dữ liệu | `node.next` |
| **Handle** | Token gián tiếp biểu diễn danh tính/lần cấp phát, có thể gồm index và generation | `{ slot: 5, generation: 12 }` |

Một vị trí có thể bị thay đổi khi dữ liệu được sắp xếp, lọc, xóa, compact hoặc chuyển chunk. **Không nên đưa index vật lý ra ngoài như ID bền vững** trừ khi hợp đồng đã xác định quyền sử dụng và vòng đời index.

## 3. Tại sao thêm một lần tra cứu có thể đắt?

Trên nhiều CPU, một cache line có kích thước 64 byte, nhưng giá trị thật phụ thuộc kiến trúc. Khi CPU cần đọc một số nguyên 4 byte chưa có trong cache, hệ thống có thể phải nạp cả line chứa số đó. Chi phí phụ thuộc tầng đang giữ dữ liệu:

~~~text
ID
 |
 v
hash/index lookup -- [cache line của bảng tra cứu]
 |
 v
position
 |
 v
values[position] -- [cache line của dữ liệu chính]
 |
 v
giá trị
~~~

Nếu chỉ mục và dữ liệu chính nằm trong cache, chi phí bổ sung có thể nhỏ. Nếu lookup phân tán và dữ liệu phân tán vượt LLC, các lần nạp line có thể phải tới DRAM.

**Điều quan trọng không phải chỉ số lần truy cập trên mã nguồn, mà là:**

- Có bao nhiêu **cache line khác nhau** phải nạp?
- Line đó đã ở L1/L2/LLC hay cần đi DRAM?
- Địa chỉ lần tải tiếp theo đã biết chưa, hay phụ thuộc kết quả lần tải trước?
- Có bao nhiêu yêu cầu bộ nhớ độc lập có thể đang xử lý đồng thời?
- Tra cứu có làm lệch working set, gây cache eviction hoặc TLB miss không?

### 3.1. Dependent load và pointer chasing

Một chuỗi con trỏ có mẫu:

~~~text
load node0.next
        |
        v
load node1.next
        |
        v
load node2.next
~~~

Địa chỉ bước kế tiếp phụ thuộc giá trị vừa đọc. Đó là **pointer chasing**. Khi mỗi node ở một vùng xa và cache miss, thời gian có thể bị chi phối bởi **latency** từng bước, dù lượng byte hữu ích rất nhỏ.

Bảng tra cứu hash cũng có thể có các tải phụ thuộc: cần đọc metadata/bucket để xác định nơi chứa key/value, rồi mới truy cập dữ liệu đích. Tuy nhiên không phải mọi hash table đều giống nhau: open addressing, probing và bố trí bucket liên tục có mẫu truy cập khác linked-chaining.

### 3.2. Băng thông không thay thế được latency

Một phép quét mảng lớn có thể phát hành nhiều yêu cầu bộ nhớ độc lập và tận dụng phần cứng prefetch. Một truy vấn ID ngẫu nhiên phải lần lượt tìm index rồi mới biết vị trí dữ liệu, nên thường có ít khả năng chồng lấp các lần đọc hơn.

Vì thế, cùng một máy có băng thông DRAM cao, quét liên tục và pointer chasing vẫn có thể khác nhau rất nhiều về **thông lượng hữu ích**. Không suy ra thời gian tra cứu từ một con số GB/s duy nhất.

## 4. Truy cập theo lô giúp che giấu chi phí gián tiếp

Giả sử có 1.000 ID cần tra cứu. Nếu xử lý từng ID theo kiểu “đọc index, đợi, rồi đọc data”, chương trình có thể tạo một chuỗi công việc khó chồng lấp. Khi các ID độc lập, ta có thể tạo pipeline:

~~~text
Batch IDs:      [idA, idB, idC, idD, ...]
                    |    |    |    |
Lookup phase:     posA posB posC posD     (có thể nhiều truy cập độc lập)
                    |    |    |    |
Gather phase:    valA valB valC valD     (truy cập theo các position)
                    \    |    |    /
                     xử lý kết quả
~~~

Tách lookup và gather có thể giúp CPU thấy nhiều yêu cầu độc lập, tận dụng **memory-level parallelism (MLP)** và đưa các giá trị cần dùng gần nhau trong thời gian. Không có bảo đảm mọi compiler/runtime sẽ tạo lợi ích; bản thân việc ghi mảng position tạm thời cũng tốn bộ nhớ và băng thông.

Khi kết quả phải trả theo thứ tự ID gốc, pipeline vẫn cần duy trì **mối liên hệ giữa vị trí query và kết quả**. Nếu sắp xếp các vị trí theo địa chỉ để đọc tuần tự hơn, phải có permutation để khôi phục thứ tự đầu ra.

## 5. Bảng tra cứu trực tiếp cho miền khóa dày

Nếu khóa là số nguyên không âm, nằm trong một khoảng nhỏ và gần như liên tục, có thể dùng **direct-address table**: vị trí trong bảng bằng chính khóa, giá trị trong bảng là position của hàng.

~~~typescript
// Ví dụ: ID học viên trong [0, 5], nhưng chỉ có 1, 3, 5.
const rowOfId = new Int32Array(6);
rowOfId.fill(-1); // -1 = ID không tồn tại
rowOfId[1] = 0;
rowOfId[3] = 1;
rowOfId[5] = 2;

const completed = new Int32Array([7, 12, 4]);

function findCompleted(id: number): number | null {
  if (!Number.isSafeInteger(id) || id < 0 || id >= rowOfId.length) {
    return null;
  }
  const row = rowOfId[id];
  if (row === -1) return null;
  return completed[row];
}

console.log(findCompleted(3)); // 12
console.log(findCompleted(2)); // null
~~~

Ở đây:

- `rowOfId[id]` là một tra cứu theo chỉ số trực tiếp.
- `completed[row]` là một truy cập gián tiếp sang cột dữ liệu.
- Sentinel `-1` phân biệt ID không tồn tại với vị trí hàng 0.
- Việc chọn `Int32Array` đặt ra giới hạn position có thể biểu diễn trong miền `int32`.

**Lợi ích:** lookup bảng thường `O(1)`, không phải tính hash hoặc so sánh key. Nếu bảng đủ nhỏ để ở cache, nó có thể rất nhanh.

**Giới hạn:** khi ID thưa hoặc phạm vi ID cực lớn, một bảng trực tiếp có thể lãng phí rất nhiều bộ nhớ.

### 5.1. Miền khóa thưa

Giả sử chỉ có 100.000 học viên nhưng ID lớn nhất là 1.000.000.000. Một direct-address table `Int32Array` theo toàn bộ miền cần khoảng 4 GB cho riêng bảng, chưa tính dữ liệu, dù số ID thực tế rất ít.

Với ID thưa, `Map<id, row>` hoặc một cấu trúc hash/index khác thường tiết kiệm hơn vì bộ nhớ phụ tỷ lệ với số khóa đang có, đổi lại là chi phí metadata, hashing/probing và tính cục bộ có thể khác.

**Quy tắc:** phân tích cả `số phần tử (N)` và `độ lớn miền khóa (U)`. Direct table có footprint `O(U)`, còn hash table có footprint thường `O(N)`, nhưng không nên dùng ký hiệu Big-O thay cho đo kích thước byte thực tế.

## 6. Bảng băm, tìm kiếm nhị phân và các kiểu chỉ mục

Không có một cấu trúc tra cứu tối ưu cho mọi tình huống.

| Cấu trúc | Tra cứu điển hình | Duyệt toàn bộ | Điểm cần cân nhắc |
|---|---|---|---|
| Mảng trực tiếp theo ID | `O(1)` khi ID trong miền hợp lệ | Có thể phải bỏ nhiều ô trống | Footprint lớn nếu miền ID thưa |
| Hash map | Trung bình thường gần `O(1)` | Duyệt bucket/key phụ thuộc implementation | Hashing, load factor, collision, cấp phát và tính cục bộ |
| Mảng key đã sắp + binary search | `O(log N)` so sánh | Dữ liệu key liên tục, thích hợp quét/range | Các bước binary search có thể nhảy xa, thêm/xóa có thể đắt |
| B-tree/B+tree | Tra cứu theo cấu trúc nhiều cấp | Thuận lợi cho range và lưu trữ lớn | Node/bucket, độ sâu cây, chi phí cập nhật |
| Sorted index positions | `O(log N)` tìm khóa; rồi một gather data | Có thể duyệt đúng thứ tự khóa mà không đổi dữ liệu gốc | Thêm một tầng indirection cho payload |
| Sparse set | `O(1)` membership theo ID số nguyên giới hạn | Duyệt dense IDs liên tục | Tốn sparse array theo miền ID và thay đổi thứ tự khi xóa |

Big-O đếm số bước theo kích thước dữ liệu, **không mô tả trực tiếp cache miss, nhánh rẽ, TLB miss hay chi phí cấp phát**. Một binary search `O(log N)` trên mảng key compact có thể nhanh hơn hash map trong một số workload; hash map có thể tốt hơn ở workload khác.

### 6.1. Chọn theo câu hỏi nghiệp vụ

- **Chỉ cần tìm ID cụ thể:** hash map hoặc direct-address table khi miền ID đủ dày.
- **Cần tìm theo khoảng điểm, thời gian hoặc tên:** sorted index, B-tree hoặc index có thứ tự.
- **Cần duyệt nhiều entity cùng component:** sparse set/dense array hoặc ECS storage thích hợp.
- **Cần cả truy vấn ngẫu nhiên và quét cột:** ID-to-position index + các cột dữ liệu liên tục.
- **Cần cập nhật rất thường xuyên:** đo thêm chi phí duy trì index, không chỉ tốc độ `get()`.

## 7. Chỉ mục gián tiếp giữ dữ liệu gốc liên tục

Giả sử bảng có các khóa học trong thứ tự nhập, nhưng báo cáo cần sắp theo số học viên mà không làm thay đổi thứ tự vật lý của dữ liệu:

~~~text
Physical rows:
  row 0: course A, learners 60
  row 1: course B, learners 20
  row 2: course C, learners 90

Sorted positions by learners ASC:
  [1, 0, 2]

Read through index:
  data[1], data[0], data[2]
  => B, A, C
~~~

Ta có thể lưu **permutation vector** hoặc sorted index để thay đổi cách duyệt mà không chép mọi hàng.

~~~typescript
const courseIds = ["A", "B", "C"] as const;
const learnerCounts = new Int32Array([60, 20, 90]);

const sortedRows = Array.from(
  { length: learnerCounts.length },
  (_, row) => row
).sort((a, b) =>
  learnerCounts[a] - learnerCounts[b] || a - b
);

console.log(sortedRows); // [1, 0, 2]

const sortedCourses = sortedRows.map(row => ({
  courseId: courseIds[row],
  learners: learnerCounts[row]
}));
~~~

Mảng `sortedRows` không chứa bản sao của mọi dữ liệu. Nó chỉ chứa các position. Điều này giảm chi phí sắp lại payload lớn, nhưng phép duyệt `data[sortedRows[i]]` có thể truy cập các dòng xa nhau và giảm locality so với quét theo thứ tự vật lý.

### 7.1. Truy vấn có chọn lọc và truy vấn quét

Nếu chỉ cần 10 hàng thỏa điều kiện, việc tìm 10 position rồi gather có thể tốt hơn quét cả triệu hàng. Nếu cần tính toán trên 95% hàng, quét cột liên tục có thể nhanh hơn đi qua một chỉ mục phải dereference cho từng hàng.

Đây là cơ sở của lựa chọn **index lookup vs sequential scan** trong nhiều hệ thống dữ liệu: query selectivity, kích thước payload, cache, khả năng batch và chi phí truy vấn đều ảnh hưởng kết quả.

## 8. Chỉ mục sắp xếp và tìm kiếm theo khóa

Mảng key đã sắp cho phép tìm kiếm nhị phân. Nhưng nếu dữ liệu chính không được sắp theo khóa, ta cần giữ một mảng position:

~~~typescript
type CourseRow = Readonly<{
  courseId: string;
  enrolled: number;
}>;

const rows: readonly CourseRow[] = [
  { courseId: "C", enrolled: 90 },
  { courseId: "A", enrolled: 60 },
  { courseId: "B", enrolled: 20 }
];

const byId = rows.map((_, i) => i)
  .sort((a, b) => rows[a].courseId.localeCompare(rows[b].courseId));

function findById(id: string): CourseRow | null {
  let lo = 0;
  let hi = byId.length;

  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);
    const at = rows[byId[mid]].courseId;
    if (at < id) lo = mid + 1;
    else hi = mid;
  }
  if (lo === byId.length) return null;
  const row = rows[byId[lo]];
  return row.courseId === id ? row : null;
}
~~~

Đoạn ví dụ cố ý dùng so sánh `<` để làm điều kiện lower-bound. **Vấn đề cần tránh:** phép so sánh dùng trong `sort()` và binary search **phải nhất quán**. Ở code trên, `localeCompare` và `<` không luôn cho cùng thứ tự với chuỗi Unicode hoặc locale khác nhau. Với tập mã ID ASCII có quy tắc so sánh rõ ràng, hãy dùng **cùng một comparator** ở cả hai nơi; ví dụ sửa bằng:

~~~typescript
const compareId = (a: string, b: string): number =>
  a < b ? -1 : a > b ? 1 : 0;

const indexById = rows.map((_, i) => i)
  .sort((a, b) => compareId(rows[a].courseId, rows[b].courseId));

function findCourse(id: string): CourseRow | null {
  let lo = 0;
  let hi = indexById.length;
  while (lo < hi) {
    const mid = lo + Math.floor((hi - lo) / 2);
    const key = rows[indexById[mid]].courseId;
    if (compareId(key, id) < 0) lo = mid + 1;
    else hi = mid;
  }
  if (lo >= indexById.length) return null;
  const candidate = rows[indexById[lo]];
  return compareId(candidate.courseId, id) === 0 ? candidate : null;
}
~~~

Ví dụ đầu tiên dùng hai comparator khác nhau để minh họa một **bug thiết kế thường gặp**; hãy sử dụng biến thể `findCourse` đã thống nhất comparator. Với hệ thống thật, còn cần xác định khóa có duy nhất hay không. Nếu có nhiều hàng cùng key, lower-bound tìm vị trí đầu, không tự biết cần trả một hay nhiều kết quả.

### Chỉ mục secondary không tự giữ đúng khi dữ liệu đổi

Nếu `rows[i].courseId` hoặc `enrolled` thay đổi, chỉ mục đã sắp có thể trở nên sai. Đó là **derived data**: dữ liệu phục vụ tra cứu được xây từ dữ liệu gốc. Khi nguồn đổi, cần cập nhật hoặc xây lại chỉ mục theo cùng một transaction/snapshot.

## 9. Sparse set trong ECS: kiểm tra thành viên và duyệt dense

Trong **Entity Component System (ECS)**, một tập entity có component nhất định thường cần hai thao tác:

- Trả lời nhanh “entity ID này có component không?”.
- Duyệt liên tục các entity đang có component để xử lý theo lô.

Một **sparse set** dùng hai vùng:

~~~text
dense:  [5, 12, 3]             # Chỉ chứa entity đang có component
position:0  1  2

sparse[5]  = 0
sparse[12] = 1
sparse[3]  = 2

has(id) =
  sparse[id] là vị trí hợp lệ
  và dense[sparse[id]] == id
~~~

Dense array thuận lợi cho quét. Sparse array giúp truy cập ID trong thời gian `O(1)` khi ID thuộc miền đã cấp, dù có thể làm tốn bộ nhớ khi miền ID lớn mà số entity ít.

### 9.1. Một triển khai tối thiểu

~~~typescript
class SparseSet {
  private readonly sparse: Int32Array;
  private readonly dense: number[] = [];

  constructor(capacity: number) {
    if (!Number.isSafeInteger(capacity) ||
        capacity <= 0 || capacity > 0x7FFFFFFF) {
      throw new RangeError("capacity không hợp lệ");
    }
    this.sparse = new Int32Array(capacity);
    this.sparse.fill(-1);
  }

  private validId(id: number): boolean {
    return Number.isSafeInteger(id) &&
      id >= 0 && id < this.sparse.length;
  }

  has(id: number): boolean {
    if (!this.validId(id)) return false;
    const pos = this.sparse[id];
    return pos >= 0 &&
      pos < this.dense.length &&
      this.dense[pos] === id;
  }

  add(id: number): boolean {
    if (!this.validId(id)) {
      throw new RangeError("ID ngoài miền đã cấp");
    }
    if (this.has(id)) return false;
    if (this.dense.length >= 0x7FFFFFFF) {
      throw new RangeError("Quá nhiều phần tử");
    }
    this.sparse[id] = this.dense.length;
    this.dense.push(id);
    return true;
  }

  remove(id: number): boolean {
    if (!this.has(id)) return false;
    const pos = this.sparse[id];
    const lastPos = this.dense.length - 1;
    const movedId = this.dense[lastPos];
    this.dense.pop();

    if (pos !== lastPos) {
      this.dense[pos] = movedId;
      this.sparse[movedId] = pos;
    }
    this.sparse[id] = -1;
    return true;
  }

  snapshotIds(): readonly number[] {
    return [...this.dense];
  }
}

const active = new SparseSet(100);
active.add(5);
active.add(12);
active.add(3);
active.remove(12);
console.log(active.snapshotIds()); // [5, 3]
~~~

Hàm `remove` dùng kỹ thuật **swap-with-last**. Xóa nhanh vì chuyển phần tử cuối vào vị trí bị xóa, nhưng **làm thay đổi thứ tự dense**. Nếu thứ tự là một bất biến nghiệp vụ, sparse set theo mẫu này không đủ; cần cấu trúc hoặc hợp đồng khác.

### 9.2. Dữ liệu component phải di chuyển nhất quán

Nếu `dense` chứa ID và có các cột component `x[]`, `y[]`, `velocity[]` song song, khi swap-with-last cần di chuyển **cùng position** ở mọi cột liên quan. Nếu chỉ cập nhật `dense` mà không chuyển data, entity sẽ đọc nhầm component của entity khác.

~~~text
Trước:
  dense IDs: [5, 12, 3]
  x values:  [A,  B, C]

Xóa 12 bằng swap-with-last:
  dense IDs: [5, 3]
  x values:  [A, C]           # Phải swap dữ liệu tương ứng
~~~

Bài học: cấu trúc giúp tìm ID nhanh, nhưng thêm một bất biến về **đồng bộ vị trí giữa nhiều cột**. Một API xóa entity phải duy trì toàn bộ ánh xạ trong một ranh giới cập nhật có kiểm soát.

## 10. Handle, generation và nguy cơ tham chiếu cũ

Một `position` trong dense array thường **không ổn định**: xóa/swap có thể làm entity khác đổi vị trí. Nếu API hoặc job dài hạn giữ position rồi dùng lại, nó có thể truy cập nhầm dữ liệu.

Giải pháp thường gặp trong entity registry là dùng **handle** gồm slot và generation:

~~~typescript
type Handle = Readonly<{
  slot: number;
  generation: number;
}>;

type RegistrySnapshot = Readonly<{
  generations: Uint32Array;
  positions: Int32Array; // -1 nghĩa là slot không active
}>;

function resolveHandle(
  registry: RegistrySnapshot,
  handle: Handle
): number | null {
  const { slot, generation } = handle;
  if (!Number.isSafeInteger(slot) ||
      slot < 0 || slot >= registry.positions.length ||
      registry.generations.length !== registry.positions.length) {
    return null;
  }
  if (!Number.isSafeInteger(generation) ||
      generation < 0 || generation > 0xFFFFFFFF) {
    return null;
  }
  if (registry.generations[slot] !== generation) return null;
  const position = registry.positions[slot];
  return position >= 0 ? position : null;
}
~~~

Khi giải phóng slot, hệ thống tăng generation và có thể tái sử dụng slot đó cho entity khác. Handle cũ có generation khác nên không còn hợp lệ. Tuy nhiên:

- Bảng `positions` phải được cập nhật khi compact/swap dữ liệu.
- Mọi cập nhật slot và generation cần có quy tắc đồng bộ nếu có nhiều writer.
- Generation hữu hạn có thể **quay vòng**; nếu dùng `Uint32`, sau đủ lần tái sử dụng sẽ có nguy cơ ABA. Chọn chính sách cấp phát, giới hạn hoặc kích thước thế hệ theo yêu cầu vòng đời.
- `Readonly` với typed array chỉ hỗ trợ kiểu ở mức giới hạn; nó không làm backing buffer bất biến ở runtime.
- Kiểm tra generation chống tham chiếu quá hạn, **không thay thế phân quyền** hay xác thực ID từ dữ liệu không tin cậy.

Việc thêm generation cũng có chi phí: metadata thêm, một lần đọc/so sánh và quản lý slot. Đổi lại, nó tránh một lớp lỗi rất khó phát hiện khi ID được tái sử dụng.

## 11. Nhiều tầng chỉ mục: một lần truy vấn có thể thành nhiều cache miss

Các hệ thống thực tế thường có chuỗi:

~~~text
learnerId
   |
   v
Hash map learnerId -> entity handle
   |
   v
Registry handle -> dense position
   |
   v
Chunk mapping dense position -> chunk/local index
   |
   v
Column offset -> byte range
   |
   v
Decode value
~~~

Mỗi tầng thêm trách nhiệm và có thể thêm truy cập bộ nhớ. Mức ảnh hưởng phụ thuộc:

- Metadata có nằm trong cache hay không.
- Việc tìm địa chỉ tầng sau có phụ thuộc kết quả tầng trước hay không.
- Cấu trúc có thể xử lý **nhiều query độc lập theo lô** hay không.
- Kích thước và tần suất sử dụng của từng bảng.
- Bộ nhớ có bị phân mảnh, truy cập cross-NUMA hoặc nhiều TLB miss không.

### 11.1. Công thức chi phí chỉ để lập giả thuyết

Với chuỗi `k` lần đọc *phụ thuộc* và đều miss ở tầng cache cao, thời gian chờ của một truy vấn có thể được ước lượng trực giác như:

\[
T \approx
\sum_{j=1}^{k} L_j + T_{\text{compute}}
\]

Trong đó `L_j` là phần latency không thể che giấu của lần đọc thứ `j`. Đây **không phải định luật chính xác**: CPU có out-of-order execution, MLP, prefetch, cache hit và trùng line có thể làm thay đổi đáng kể thời gian đo được. Nếu xử lý nhiều truy vấn độc lập, tổng throughput không đơn giản là số truy vấn nhân với công thức trên.

Một chỉ mục **không tự động xấu** chỉ vì thêm một lần dereference. Nếu nó giúp tránh quét một triệu hàng, chi phí thêm thường hoàn toàn đáng giá. Câu hỏi đúng là “tổng chi phí của toàn bộ workload có giảm không?”.

## 12. Gather, scatter và thứ tự truy cập

**Gather** đọc các phần tử từ một vùng dữ liệu theo một danh sách position. **Scatter** ghi kết quả vào các position được chọn:

~~~text
data:      [10, 20, 30, 40, 50]
positions: [4, 0, 3]

gather:    [50, 10, 40]

scatter (write back using same positions):
  data[4], data[0], data[3] được cập nhật
~~~

~~~typescript
function gatherInt32(
  data: Int32Array,
  positions: readonly number[]
): Int32Array {
  const output = new Int32Array(positions.length);
  for (let i = 0; i < positions.length; i++) {
    const p = positions[i];
    if (!Number.isSafeInteger(p) || p < 0 || p >= data.length) {
      throw new RangeError("Position ngoài phạm vi");
    }
    output[i] = data[p];
  }
  return output;
}

const values = new Int32Array([10, 20, 30, 40, 50]);
console.log([...gatherInt32(values, [4, 0, 3])]); // [50, 10, 40]
~~~

### 12.1. Sắp position để cải thiện locality

Nếu xử lý batch có thể thay đổi thứ tự tạm thời, sắp các position tăng dần có thể giảm nhảy địa chỉ:

~~~text
Query order:    [95, 3, 28, 4]
Sorted access:  [3, 4, 28, 95]
~~~

Nhưng kết quả vẫn phải ghép về từng query ban đầu. Ta có thể lưu cặp `(queryIndex, position)`, sắp theo position, đọc liên tục hơn, rồi ghi về output tại `queryIndex`.

**Không tự động sắp mọi batch.** Sắp xếp có chi phí `O(Q log Q)` và tạo metadata; với batch nhỏ hoặc position vốn đã cục bộ, lợi ích có thể không bù được chi phí. Hãy đo với phân bố ID thật.

### 12.2. Scatter và trùng vị trí

Nếu `positions = [2, 2]`, hai phép ghi sẽ đụng cùng một ô. Với cập nhật tuần tự, kết quả phụ thuộc thứ tự; với ghi song song, có thể phát sinh race hoặc cần atomic operation.

Trước khi scatter, phải định nghĩa hợp đồng:

- Từ chối trùng position?
- Dùng last-write-wins?
- Cộng dồn bằng phép reduction?
- Sử dụng atomic add hoặc một lần tổng hợp theo khóa trước khi ghi?

Không được giả định rằng “các ID logic khác nhau” luôn ánh xạ tới các position khác nhau nếu thiết kế có alias hoặc bảng index đã bị lỗi.

## 13. TLB, page size và truy cập gián tiếp

CPU dùng địa chỉ ảo; **Translation Lookaside Buffer (TLB)** giữ các bản dịch địa chỉ ảo sang địa chỉ vật lý được dùng gần đây. Nếu một lần truy cập đi tới nhiều trang nhớ khác nhau, TLB có thể miss, yêu cầu tra cứu bảng trang bổ sung.

~~~text
Nhiều lookup ngẫu nhiên:

Page A: lookup index
Page Q: payload 1
Page M: payload 2
Page Z: payload 3

TLB khó giữ tất cả bản dịch khi working set quá lớn
và truy cập phân tán qua nhiều page.
~~~

Vì vậy, ngoài cache line, hãy quan tâm:

- Mỗi lần tra cứu chạm bao nhiêu **trang nhớ**?
- Cấu trúc cấp phát nhiều object nhỏ có trải trên nhiều trang không?
- Dữ liệu có thể được đặt liên tục hoặc theo chunk để giảm footprint của page working set không?
- Huge pages có thể giúp ở workload nào và tạo chi phí/giới hạn triển khai nào?

Không có bảo đảm huge pages luôn tăng tốc; chúng có thể làm tăng fragmentation hoặc tạo khó khăn vận hành. Chỉ áp dụng khi profiling chỉ ra TLB/page walk là một nút thắt rõ ràng.

## 14. Chỉ mục phụ phải nhất quán với dữ liệu gốc

Một bảng tra cứu `id -> position` là **derived data**. Nếu dữ liệu gốc được thay đổi, index có thể trở nên lỗi thời:

~~~text
Trước:
  IDs:      [A, B, C]
  x:        [7, 8, 9]
  index:    A->0, B->1, C->2

Xóa B bằng swap-with-last:
  IDs:      [A, C]
  x:        [7, 9]

Index ĐÚNG:
  A->0, C->1

Index SAI nếu quên cập nhật:
  A->0, C->2   # đọc vượt mảng
~~~

Khi thêm/xóa/sắp xếp/compact, cần xác định **điều gì là nguồn sự thật** và cập nhật index như thế nào:

1. Dữ liệu chính là nguồn chuẩn; index có thể được xây lại từ dữ liệu chính.
2. Một thao tác cập nhật phải sửa cả dữ liệu và index, hoặc tạo snapshot mới rồi công bố cùng lúc.
3. Nếu có nhiều reader/writer, cần khóa, transaction, phiên bản hoặc phương pháp publish nguyên tử phù hợp.
4. Nếu một index là cache có thể mất, phải có cách invalidation/rebuild rõ.
5. Khi chia index theo chunk, cần xử lý việc chuyển hàng giữa các chunk và cập nhật mapping toàn cục.

### 14.1. Index snapshot và copy-on-write

Một hệ thống chủ yếu đọc có thể xây `dataVersion=8` và `indexVersion=8` rồi publish chúng thành **một snapshot**. Reader dùng nhất quán một phiên bản; writer tạo version 9 mà không sửa dữ liệu reader đang xem.

Đổi lại, xây lại index có thể tốn thời gian và bộ nhớ phụ. Với workload cập nhật nhiều, incremental maintenance hoặc cấu trúc mutable có đồng bộ rõ ràng có thể hợp lý hơn.

### 14.2. Index không chữa lỗi dữ liệu đầu vào

Nếu có hai hàng cùng `learnerId` nhưng hợp đồng yêu cầu duy nhất, dùng `Map` và ghi đè phần tử cũ chỉ **che giấu lỗi trùng**. Validator phải phát hiện vi phạm uniqueness hoặc định nghĩa chính sách gộp. Trong database, unique constraint vẫn cần thiết nếu nhiều writer cạnh tranh.

## 15. Chi phí bộ nhớ của index: tính trước khi tối ưu

Giả sử một cột có **10 triệu hàng**. Nếu dùng mảng position 32 bit:

\[
10{,}000{,}000 \times 4
=40{,}000{,}000\ \text{byte}
\approx40\ \text{MB}
\]

Nếu dùng position 64 bit, riêng mảng position sẽ khoảng **80 MB**. Nếu còn thêm một bảng index thứ hai và validity bitmap 1 bit/hàng, tổng metadata tăng đáng kể.

| Thành phần minh họa | Kích thước cho 10 triệu hàng |
|---|---:|
| Mảng position 32 bit, 1 position/hàng | 40 MB |
| Mảng position 64 bit, 1 position/hàng | 80 MB |
| Bitmap 1 bit/hàng | 1,25 MB |
| Hai mảng position 32 bit độc lập | 80 MB |
| Hash map ID → position | Phụ thuộc implementation, load factor, kiểu key, bucket và allocator |

Các con số theo **đơn vị thập phân**, chưa tính overhead object, alignment hoặc khoảng trống cấp phát. Với map chứa ID chuỗi, chi phí chuỗi/key có thể lớn hơn bản thân position; không thể suy ra footprint map chỉ từ `N × sizeof(position)`.

### 15.1. Nén chỉ mục và giảm độ sâu

Một số cách cân nhắc:

- Dùng position 32 bit nếu miền hàng và định dạng cho phép thay vì 64 bit.
- Chia dataset thành chunk để dùng index **cục bộ** nhỏ hơn, kèm một cấp mapping chunk.
- Đặt metadata thường truy cập cùng nhau ở vùng compact.
- Tách hot lookup metadata khỏi thông tin cold ít khi cần.
- Cân nhắc perfect hashing, flat hash map hoặc sorted vector khi dữ liệu tương đối tĩnh và workload phù hợp.

Mỗi thay đổi có tradeoff: giảm footprint có thể thêm phép tính hoặc một tầng lookup. Không tự suy rằng “ít byte luôn nhanh hơn”; footprint nhỏ giúp cache, nhưng decode/chuyển đổi chỉ số cũng có chi phí.

## 16. Chỉ mục cho quan hệ một-nhiều: CSR và offset thay vì con trỏ

Không phải lookup luôn trả đúng một position. Một khóa học có thể có nhiều bài hoặc một entity có nhiều neighbor trong đồ thị. Khi nhiều danh sách có độ dài khác nhau, lưu mỗi danh sách thành vector riêng tạo nhiều object và allocation.

Một lựa chọn theo dữ liệu là **Compressed Sparse Row (CSR)** hoặc mô hình `offsets + adjacency`:

~~~text
Courses:
  course 0 -> [A, B]
  course 1 -> []
  course 2 -> [C, D, E]

offsets:   [0, 2, 2, 5]
adjacency: [A, B, C, D, E]

course 2:
  adjacency[offsets[2] : offsets[3]]
  => [C, D, E]
~~~

Đây cũng là một dạng truy cập gián tiếp, nhưng các neighbor của một course nằm liên tục trong buffer. Nó có thể tốt cho quét tất cả neighbor theo lô hoặc duyệt đồ thị khi adjacency có tính cục bộ.

### 16.1. Ưu và nhược điểm

| Ưu điểm | Nhược điểm |
|---|---|
| Hai offset xác định đoạn neighbor | Thêm/xóa cạnh ở giữa có thể dời suffix và sửa offsets |
| Neighbor nằm liên tục trong cùng một row | Nếu thuật toán theo cạnh nhảy sang dữ liệu node ở vị trí xa, vẫn có random gather |
| Metadata gọn hơn nhiều vector riêng trong một số workload | ID node và dữ liệu node có thể cần một tầng mapping khác |
| Phù hợp quét/batch/đọc nhiều | Cập nhật thường xuyên có thể cần overlay hoặc rebuild |

Đối với đồ thị, **gần nhau trong danh sách cạnh không bảo đảm gần nhau trong dữ liệu của node đích**. Nếu thuật toán lấy `neighborId` rồi truy cập `nodeData[neighborId]`, có thể vẫn trả chi phí random access và TLB.

## 17. SIMD, vector hóa và giới hạn của gather

SIMD thực hiện cùng một phép toán trên nhiều phần tử. Khi data nằm liên tục, CPU có thể tải các vector từ các địa chỉ kế cận. Khi chỉ mục tạo danh sách địa chỉ rải rác, kernel có thể cần **vector gather** hoặc nhiều lần tải scalar.

~~~text
Contiguous:
  load x[0..7] -> vector -> compute

Indexed gather:
  positions = [9, 2, 800, 4, ...]
  load x[9], x[2], x[800], x[4], ...
  -> nhiều địa chỉ, locality khác nhau
~~~

Một số ISA hỗ trợ gather/scatter vector, nhưng throughput và latency của chúng phụ thuộc kiến trúc và tính cục bộ dữ liệu. Có lệnh gather **không có nghĩa** mọi truy cập gián tiếp nhanh như tải liên tục.

### Cách giảm chi phí trong một kernel lớn

1. **Tránh lookup lại khi đã có position:** tính mapping một lần cho batch và tái dùng nếu dữ liệu không đổi.
2. **Lọc trước khi gather payload lớn:** nếu có thể quyết định bằng metadata nhỏ, đừng kéo tất cả dữ liệu.
3. **Sắp/gom các position gần nhau** nếu chi phí reorder được bù bởi locality.
4. **Chuyển dữ liệu thành bố trí xử lý** (materialize) khi cùng tập position sẽ được quét nhiều lần.
5. **Đo auto-vectorization và cache miss** thay vì giả định compiler sẽ biến mọi vòng lặp thành SIMD hiệu quả.

Đôi khi copy dữ liệu được chọn vào một scratch buffer liên tục, rồi xử lý nhiều phép toán trên buffer đó, có lợi hơn gather lặp lại. Nhưng copy thêm là chi phí thật; nếu chỉ xử lý một lần hoặc tập nhỏ, nó có thể làm chương trình chậm đi.

## 18. Benchmark lookup và indirection cho đúng

Một benchmark đo mỗi lần `Map.get()` riêng lẻ không phản ánh mọi workload. Hãy tách các câu hỏi:

| Thử nghiệm | Mục đích |
|---|---|
| Quét một mảng liên tục | Đường cơ sở về locality và bandwidth |
| Tra cứu ID ngẫu nhiên bằng direct table | Chi phí lookup dense-index |
| Tra cứu ID ngẫu nhiên bằng hash map | Chi phí hashing/bucket/probing |
| Tìm bằng binary search trên sorted keys | Tradeoff số bước so sánh và cache locality |
| Gather dữ liệu theo position ngẫu nhiên | Chi phí tải payload sau lookup |
| Gather các position đã sắp tăng | Lợi ích có thể có từ locality |
| Tra cứu 1 ID/lần so với batch 1.000 ID | Khả năng tận dụng MLP và amortize overhead |
| Xóa/compact 1% hàng rồi truy vấn lại | Chi phí duy trì index và tính đúng của mapping |
| Thay đổi độ dày miền ID và load factor | Tradeoff direct table với hash/sparse set |

### 18.1. Thiết kế dữ liệu benchmark

Chuẩn bị ít nhất hai phân bố:

- **Dữ liệu gần tuần tự:** ID và position gần nhau, working set nhỏ hoặc vừa cache.
- **Dữ liệu ngẫu nhiên/thưa:** ID và position không tương quan, working set vượt LLC.

Tách thêm các tình huống hit/miss: tất cả ID có tồn tại, tỷ lệ không tồn tại 10%, 50%, và truy cập lặp các ID “hot” so với truy cập đều toàn bộ tập.

Đừng gọi một kết quả là “chi phí của hash map” nếu bạn đang đo cả giải mã chuỗi, truy vấn database, cấp phát output và tạo key. Tách chi phí build index, lookup, gather và cập nhật.

### 18.2. Giữ benchmark không bị compiler/JIT đánh lừa

- **Sử dụng kết quả** để tránh dead-code elimination.
- Warm-up khi runtime có JIT; chạy đủ lâu và lặp nhiều lần.
- Giữ cùng dữ liệu, cùng phân bố ID và cùng tỷ lệ hit/miss giữa các phương án.
- Báo latency median/p95 nếu quan tâm request, và throughput nếu quan tâm batch.
- Đo footprint bộ nhớ, allocation, cache miss/TLB nếu công cụ hỗ trợ.
- Kiểm tra CPU frequency, affinity, NUMA placement và background load.
- Luôn xác minh kết quả tra cứu chính xác trước khi so hiệu năng.

Không có tốc độ x lần cố định cho mọi loại index. Một hash map có thể nhanh hơn binary search ở lookup ngẫu nhiên, nhưng chậm hơn quét mảng trên tập dữ liệu nhỏ và có thể làm footprint tăng đáng kể.

## 19. Những lỗi thiết kế thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Đồng nhất ID nghiệp vụ với index vật lý | Compact/sort làm ID trỏ sai | Dùng ánh xạ ID → position hoặc handle |
| Chỉ xem Big-O, bỏ qua các lần dereference | Đoán sai latency của lookup | Đo cache/TLB/MLP và workload |
| Dùng direct table cho miền ID cực thưa | Lãng phí RAM lớn | Cân nhắc hash map, sorted index hoặc chunking |
| Dùng `Set<object>` khi muốn unique theo ID | Hai object cùng ID vẫn tồn tại | Dùng key được xác thực |
| Quên sentinel cho hàng không tồn tại | Nhầm vị trí 0 với “không tìm thấy” | Dùng `-1` hoặc validity riêng |
| Xóa bằng swap-with-last nhưng không sửa index | ID trỏ nhầm dữ liệu hoặc vượt mảng | Cập nhật dense, sparse và component columns cùng lúc |
| Giữ position qua nhiều phiên bản | Tham chiếu stale sau reorder | Dùng stable handle/version/generation |
| Có generation nhưng bỏ qua wrap/ABA | Handle cũ có thể trở nên hợp lệ lại | Thiết kế giới hạn và vòng đời slot |
| Chỉ xây secondary index một lần rồi quên cập nhật | Index sai sau thay key hoặc compact | Invalidate/rebuild hoặc cập nhật nguyên tử |
| Trộn nhiều comparator cho sort và search | Binary search trả kết quả sai | Dùng cùng quy tắc so sánh |
| Quên xử lý duplicate positions khi scatter | Lost update/race hoặc kết quả khó đoán | Từ chối hoặc reduction/atomic theo contract |
| Cố SIMD mọi gather ngẫu nhiên | Không cải thiện, thậm chí tăng overhead | Batch, lọc trước, đo locality |
| Chỉ đo lookup mà không đo build và update | Chọn index tốn chi phí duy trì quá lớn | Benchmark toàn bộ vòng đời |
| Sắp position cho batch rất nhỏ | Tốn sort nhiều hơn tiết kiệm cache | So sánh bản không sắp và bản có sắp |
| Tin index là ranh giới phân quyền | Có thể truy cập dữ liệu không được phép | Kiểm tra auth/tenant ở API và nơi đọc |

## 20. Quy trình thiết kế một đường tra cứu theo hướng dữ liệu

**Bước 1 — Xác định khóa logic.** ID có ổn định không? Phạm vi là toàn cục, tenant hay shard? Có thể tái sử dụng ID không?

**Bước 2 — Mô tả workload.** Tỷ lệ lookup ngẫu nhiên, quét tuần tự, range query, hit/miss, đọc theo batch và tần suất cập nhật.

**Bước 3 — Chọn nguồn dữ liệu chuẩn.** Dữ liệu gốc ở mảng, cột, database hay snapshot? Index là nguồn chuẩn hay chỉ là derived data?

**Bước 4 — Chọn cấu trúc lookup.** Dense direct table, hash map, sorted index, sparse set, CSR hoặc kết hợp, tùy miền khóa và mẫu truy cập.

**Bước 5 — Viết bất biến.** Sentinel, giới hạn index, key duy nhất, generation, thứ tự, đồng bộ position với component data và vòng đời snapshot.

**Bước 6 — Thiết kế cập nhật.** Thêm/xóa/compact/sort có cập nhật index thế nào? Có cần transaction, copy-on-write hoặc rebuild theo version?

**Bước 7 — Tối ưu cho batch.** Có thể lọc bằng metadata trước, giảm tầng indirection, sắp position hoặc materialize dữ liệu được chọn không?

**Bước 8 — Đo và đối chiếu.** Đo build/lookup/gather/update trên dữ liệu đại diện; kiểm tra cả latency, throughput, cache/TLB, footprint và độ đúng.

## 21. Bài tập thực hành

### Bài tập A — Tính chi phí indirection

Cho một bảng `id -> position` và mảng data, giả sử mỗi lần tra cứu cần đọc một cache line của index rồi một cache line của data. Giải thích trong trường hợp nào cả hai line có thể đã nằm trong cache, và vì sao không thể suy ra thời gian chỉ từ tổng 128 byte.

**Tiêu chí đạt:** nhắc đến latency, dependent load, cache hierarchy, MLP và working set; không biến con số 64 byte thành một hằng số bắt buộc cho mọi CPU.

### Bài tập B — ID dày và thưa

Thiết kế lookup cho 100.000 ID từ 0 đến 120.000, rồi cho 100.000 ID phân bố tới 1 tỷ. Tính sơ bộ footprint của direct table `Int32Array` và đề xuất phương án khác cho miền thưa.

**Tiêu chí đạt:** phân biệt `N` và `U`, so sánh footprint với hashing/metadata, nêu giới hạn và sentinel.

### Bài tập C — Sparse set và xóa phần tử

Khởi tạo dense `[5, 12, 3]`, sparse tương ứng và ba giá trị component `[A, B, C]`. Xóa ID 12 bằng swap-with-last rồi viết lại dense, sparse và component. Thử `has(3)` và `has(12)` sau xóa.

**Tiêu chí đạt:** ID 3 chuyển tới vị trí 1, data C đi cùng ID 3, index cũ của 12 không còn hợp lệ.

### Bài tập D — Gather và khôi phục thứ tự

Cho `positions = [9, 2, 7, 1]` và một mảng 10 phần tử. Sắp truy cập tăng dần để cải thiện locality, nhưng trả kết quả đúng thứ tự query gốc. Đo thêm chi phí sort và buffer tạm.

**Tiêu chí đạt:** giữ cặp `(queryIndex, position)`, khôi phục đúng output và không kết luận “sort luôn nhanh hơn”.

### Bài tập E — Snapshot index và cập nhật song song

Hai worker cùng đọc data version 7. Worker A compact hàng rồi publish version 8; worker B muốn ghi kết quả dựa trên position của version 7. Đề xuất chính sách ngăn ghi nhầm, so sánh version check, stable handle và snapshot copy-on-write.

**Tiêu chí đạt:** không dùng position từ snapshot cũ để ghi vào dữ liệu mới khi chưa xác thực; nêu nơi cần đồng bộ hoặc giao thức publish.

### Bài tập F — Chọn index theo workload

Một hệ thống có 5 triệu bản ghi: 90% truy vấn là lọc theo khoảng thời gian và trả 5% hàng, 10% truy vấn là lookup trực tiếp theo ID. Hãy so sánh hash map ID → position, sorted index theo thời gian, quét cột và phương án kết hợp. Nêu kế hoạch benchmark.

**Tiêu chí đạt:** chọn cấu trúc dựa trên selectivity, footprint, chi phí build/maintenance và latency tổng, không chỉ theo Big-O.

## 22. Checklist tự đánh giá

- [ ] Phân biệt ID logic, index vật lý, lookup table, handle và pointer.
- [ ] Hiểu vì sao đọc index rồi đọc data có thể là hai dependent loads.
- [ ] Không dùng Big-O như phép đo thời gian chờ bộ nhớ.
- [ ] Xem xét cache line, TLB, locality và khả năng MLP.
- [ ] Phân biệt miền ID dày/thưa trước khi chọn direct-address table.
- [ ] Biết khi nào hash map, sorted index hoặc sparse set phù hợp.
- [ ] Có sentinel/validity và kiểm tra giới hạn trước khi dereference.
- [ ] Khi swap-with-last, cập nhật cả mapping và các cột component.
- [ ] Position không bị coi là danh tính ổn định khi dữ liệu có thể compact.
- [ ] Handle generation có chính sách tái sử dụng và xử lý wrap phù hợp.
- [ ] Secondary index được rebuild/maintain theo version dữ liệu gốc.
- [ ] Gather/scatter xử lý đúng thứ tự kết quả và duplicate positions.
- [ ] Batch và SIMD chỉ được chọn khi đo chứng minh lợi ích.
- [ ] Benchmark tính cả build, lookup, gather, update và footprint.
- [ ] Phân quyền/tenant không bị thay thế bằng một phép tra cứu ID đơn thuần.

## Kết luận

**Bảng tra cứu và chỉ mục gián tiếp** cho phép tách **danh tính logic** khỏi **vị trí vật lý**: dữ liệu chính có thể được lưu liên tục để quét theo lô, trong khi API vẫn truy vấn nhanh theo ID hoặc theo thứ tự khác. Đổi lại, mỗi tầng mapping tiêu tốn bộ nhớ, công sức duy trì và có thể thêm cache miss, TLB miss hoặc một chuỗi đọc phụ thuộc.

Trong tư duy lập trình lấy dữ liệu làm trung tâm, hãy xác định khóa, bất biến, ownership và vòng đời index trước khi tối ưu. Chọn direct table, hash map, sorted index, sparse set hoặc CSR theo **miền khóa và workload**; bảo vệ việc compact/sort/xóa bằng cập nhật mapping nhất quán; dùng batch, locality và SIMD khi có bằng chứng hiệu năng. Một index tốt là index **giúp giảm tổng chi phí của công việc thực tế**, chứ không chỉ có độ phức tạp thuật toán đẹp trên giấy.
