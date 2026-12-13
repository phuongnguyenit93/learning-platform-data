# Lựa chọn cấu trúc theo chi phí đọc, ghi và duy trì chỉ mục

Trong chương **Cấu trúc lưu trữ** của **Data-Oriented Programming (DOP)**, một quyết định quan trọng không phải chỉ là “dùng mảng hay dùng bảng băm?”, mà là **dữ liệu sẽ được đọc, ghi, cập nhật và tìm kiếm theo mẫu nào, với chi phí nào?** Cùng một triệu bản ghi có thể thích hợp với mảng liên tục nếu tác vụ chủ yếu quét và tính toán, nhưng lại cần chỉ mục theo ID nếu người dùng thường tra cứu từng bản ghi. Khi thêm chỉ mục để tăng tốc đọc, mỗi lần ghi thường phải duy trì thêm một hoặc nhiều cấu trúc phụ.

Tư duy DOP giúp biểu diễn **hợp đồng dữ liệu, quyền sở hữu và phép xử lý** rõ ràng. Data-Oriented Design (DOD) bổ sung việc xét **bố trí bộ nhớ, tính cục bộ, số lần truy cập, xử lý theo lô và khả năng tận dụng SIMD**. Mục tiêu không phải chọn một cấu trúc “nhanh nhất” cho mọi tình huống, mà là chọn cấu trúc **đúng với workload** và đo được những đánh đổi.

**Sau bài học**, người đọc có thể phân tích mẫu truy cập; so sánh mảng, bảng băm, cấu trúc có thứ tự, B+ tree, LSM tree và lưu trữ theo cột; tính đến chi phí ghi và duy trì chỉ mục; thiết kế chỉ mục phụ nhất quán; và xây một phép thử thực tế trước khi tối ưu.

## 1. Ba nhóm chi phí phải xét cùng nhau

Một cấu trúc lưu trữ thường phải phục vụ cả ba nhóm công việc:

1. **Đọc:** lấy một bản ghi theo khóa, quét tuần tự, lọc theo điều kiện, tìm trong một khoảng, sắp xếp hoặc tổng hợp.
2. **Ghi:** thêm, sửa, xóa, thay đổi vị trí, phân bổ lại vùng nhớ, ghi log và chốt giao dịch.
3. **Duy trì chỉ mục:** thêm/xóa khóa trong các cấu trúc phụ, cập nhật đường dẫn tìm kiếm, làm mới kết quả dẫn xuất, tái tổ chức hoặc compact dữ liệu.

Thêm một chỉ mục có thể làm truy vấn nhanh hơn nhưng làm một lần cập nhật phải ghi nhiều nơi. Đặc biệt, **thay đổi một trường đang được đánh chỉ mục** có thể tốn hơn thay đổi một trường chỉ nằm trong bản ghi nguồn.

| Câu hỏi | Ví dụ | Chi phí cần xem |
|---|---|---|
| Tra cứu theo ID bao nhiêu lần? | Lấy sản phẩm theo SKU | Hash lookup, B-tree lookup, cache miss |
| Có quét tất cả bản ghi không? | Tính tổng số lượng tồn kho | Băng thông bộ nhớ, locality, số byte phải đọc |
| Có tìm khoảng theo thứ tự không? | Đơn trong một khoảng thời gian | Độ sâu cây, số trang đọc, sort |
| Thêm/sửa/xóa bao nhiêu lần? | Nhận cập nhật tồn kho liên tục | Di chuyển phần tử, write amplification |
| Trường nào thay đổi thường xuyên? | Giá và số lượng tồn thay đổi khác tần suất | Chi phí cập nhật các chỉ mục tương ứng |
| Chỉ mục sống trong RAM hay trên đĩa? | Cache bộ nhớ hay cơ sở dữ liệu | Dung lượng, I/O, độ bền và phục hồi |
| Có nhiều tác vụ cùng truy cập? | API đọc khi worker ghi | Đồng bộ, transaction, snapshot, lock |

Tối ưu **đọc trung bình** không đủ nếu ứng dụng còn yêu cầu độ trễ ghi ở phân vị 99 (p99), dữ liệu không được mất và kết quả đọc phải nhất quán.

## 2. Bắt đầu từ workload, không từ tên cấu trúc

Hãy mô tả workload bằng **thao tác, tần suất, kích thước và điều kiện**. Ví dụ một hệ thống quản lý kho:

| Tác vụ | Tần suất minh họa | Dữ liệu truy cập | Kiểu truy cập |
|---|---:|---|---|
| Tra SKU để hiển thị chi tiết | 6.000 lần/giây | Một sản phẩm | Point lookup |
| Lọc sản phẩm theo danh mục | 1.000 lần/giây | Một nhóm sản phẩm | Secondary index + scan |
| Xem sản phẩm theo khoảng giá | 200 lần/giây | Kết quả có thứ tự | Range query |
| Cập nhật số lượng tồn | 1.500 lần/giây | Một bản ghi theo ID | Point update |
| Đổi danh mục sản phẩm | 20 lần/giây | Bản ghi và chỉ mục danh mục | Indexed-field update |
| Kiểm kê toàn bộ | Mỗi giờ | Phần lớn bản ghi | Sequential scan / aggregation |

Các con số chỉ là **giả định để luyện phân tích**, không phải benchmark. Với cùng một triệu bản ghi, quyết định khác nhau tùy:

- số lượng bản ghi trả về một truy vấn (selectivity);
- phân bố khóa truy cập, ví dụ 5% SKU nóng nhận phần lớn yêu cầu;
- tần suất và loại cập nhật, nhất là cập nhật cột có chỉ mục;
- khả năng giữ dữ liệu/chỉ mục trong cache hoặc RAM;
- giới hạn bộ nhớ, I/O, latency và yêu cầu durability;
- quan hệ giữa các trường thường được đọc cùng nhau.

### Dấu hiệu cần phân biệt

**Point lookup** cần tìm một phần tử theo khóa; **range query** cần tìm các phần tử trong khoảng có thứ tự; **scan** cần duyệt nhiều phần tử; **aggregation** cần tính tổng/đếm/cực trị; **write-heavy** cần nhận thay đổi liên tục. Chúng có mẫu truy cập khác nhau, nên không có lý do bắt buộc dùng cùng một layout cho mọi tác vụ.

## 3. Bảng so sánh các cấu trúc phổ biến

Các độ phức tạp dưới đây là **mô hình khái quát**, không phải dự báo độ trễ thực tế. Đặc biệt, giá trị `O(1)` của bảng băm là trường hợp kỳ vọng với hàm băm và mức tải phù hợp; B+ tree, LSM tree và hệ quản trị dữ liệu còn phụ thuộc block/page, cache, compaction và triển khai.

| Cấu trúc / bố trí | Tìm theo khóa | Duyệt có thứ tự / khoảng | Thêm / cập nhật | Đánh đổi chính |
|---|---|---|---|---|
| **Mảng không sắp xếp** | Thường `O(n)` | Quét `O(n)`; phải sort nếu cần thứ tự | Append cuối thường `O(1)` khấu hao; xóa giữa có thể cần dời phần tử | Quét liên tục tốt, tra cứu theo khóa yếu |
| **Mảng sắp xếp theo khóa** | Binary search `O(log n)` | Tốt sau khi xác định điểm bắt đầu | Chèn/xóa thường `O(n)` do di chuyển | Dữ liệu đọc nhiều, cập nhật ít |
| **Hash map / hash table** | Kỳ vọng `O(1)` | Không hỗ trợ range có thứ tự trực tiếp | Kỳ vọng `O(1)`; có lúc rehash tốn kém | Tra khóa nhanh, tốn metadata và truy cập bộ nhớ phân tán |
| **Balanced tree trong RAM** | `O(log n)` | Tốt khi duyệt theo thứ tự | `O(log n)` | Cần node/con trỏ/cân bằng; locality phụ thuộc triển khai |
| **B+ tree trên trang** | Tìm theo chiều cao cây, thường ít lần đọc trang | Tốt cho range và duyệt lá có thứ tự | Cập nhật trang, có thể split/merge | Phù hợp index của nhiều database; chịu chi phí ghi trang |
| **LSM tree** | Tra qua memtable và các level/file có hỗ trợ index/filter | Range scan có thể phải merge nhiều nguồn | Ghi tuần tự/buffer tốt; compaction nền | Write amplification, read amplification và chi phí compaction |
| **Columnar / SoA** | Thường cần thêm mapping ID → vị trí | Tốt cho quét một số cột | Cập nhật điểm/di chuyển dòng có thể phức tạp | Giảm byte đọc cho phân tích; giữ các cột đồng bộ |

**Đừng so sánh số mũ Big-O một cách máy móc.** Mảng đã sắp xếp có thể thực tế nhanh cho vài nghìn phần tử vì liên tục trong cache, dù một cây có độ phức tạp chèn tốt hơn. Ngược lại, với dữ liệu lớn trên đĩa, số trang I/O, khả năng cache và ghi đồng bộ có thể chi phối toàn bộ thời gian.

## 4. Mảng liên tục: quét tốt nhưng tìm khóa không miễn phí

Mảng và typed array thường phù hợp khi xử lý **toàn bộ hoặc một đoạn liên tiếp** của dữ liệu. Các giá trị gần nhau có thể nằm gần nhau trong bộ nhớ, giảm truy cập ngẫu nhiên. Đây là cơ sở của tính cục bộ dữ liệu (*data locality*).

Ví dụ bộ đệm số lượng tồn kho:

```ts
const quantities = Int32Array.from([8, 0, 12, 4, 6]);

function totalStock(values: Int32Array): number {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    sum += values[i];
  }
  return sum;
}

console.log(totalStock(quantities)); // 30
```

Hàm này có hợp đồng rõ: nhận một dãy số, trả tổng, không đọc biến toàn cục và không sửa đầu vào. Các phần tử trong `Int32Array` được bố trí liền nhau; vòng lặp thuận lợi cho việc quét.

**Nhưng** nếu ứng dụng cần lấy số tồn của SKU `"BOOK-42"`, mảng số không tự biết vị trí của SKU đó. Ta phải:

- tìm tuyến tính trên một mảng ID song song;
- giữ mảng đã sắp xếp theo ID và tìm nhị phân;
- hoặc tạo **chỉ mục ID → vị trí**, ví dụ `Map<string, number>`.

Mỗi phương án tạo thêm chi phí. Với ID → vị trí, thao tác xóa bằng cách đổi chỗ phần tử cuối (**swap-and-remove**) có thể giữ mảng dày đặc nhưng buộc cập nhật vị trí của ID vừa được chuyển. Nếu không, index sẽ trỏ nhầm dữ liệu.

### Ví dụ về chi phí di chuyển khi chèn có thứ tự

Giả sử mảng sắp xếp chứa một triệu phần tử có kích thước cố định. Một lần chèn gần giữa có thể cần dời khoảng **500.000 phần tử**. Binary search tìm vị trí chỉ mất cỡ vài chục phép so sánh, nhưng **việc chèn** phải dời phần lớn đuôi mảng. Đây là lý do không thể suy từ “tìm nhanh” thành “ghi cũng nhanh”.

## 5. Hash map: thêm chỉ mục đổi lấy chi phí duy trì

Nếu thao tác chính là tra cứu theo khóa chính, một `Map` hoặc bảng băm có thể phù hợp trong RAM. Có thể lưu:

```ts
type InventoryItem = Readonly<{
  sku: string;
  category: string;
  priceMinor: number;
  stock: number;
}>;

const bySku = new Map<string, InventoryItem>();

bySku.set("BOOK-42", {
  sku: "BOOK-42",
  category: "books",
  priceMinor: 120_000,
  stock: 8,
});

const book = bySku.get("BOOK-42"); // Một lần tra khóa.
console.log(book?.stock);         // 8
```

Lợi ích chính là không phải quét mọi phần tử để tìm SKU. Nhưng bảng băm cũng có đánh đổi:

- cần bộ nhớ cho buckets, metadata, khóa và các đối tượng liên quan;
- có thể gây truy cập ngẫu nhiên và cache misses;
- rehash khi tăng dung lượng có thể tạo ra các đợt chi phí lớn;
- việc duyệt `Map` không tạo thứ tự sắp xếp theo khóa hoặc giá;
- các tác vụ lọc theo danh mục vẫn cần quét nếu không có **secondary index**.

Một chỉ mục theo SKU tối ưu cho `WHERE sku = ?` không tự tối ưu cho `WHERE category = ? ORDER BY price`. Cần dựa vào nhu cầu truy vấn thực tế để quyết định có thêm chỉ mục phụ không.

## 6. Secondary index: tăng tốc đọc, làm đắt đường ghi

**Primary index** thường giúp định vị dữ liệu theo khóa chính; **secondary index** hỗ trợ tìm theo trường khác. Ví dụ:

- `bySku: sku → InventoryItem` để tra một sản phẩm;
- `skusByCategory: category → Set<sku>` để lọc theo danh mục;
- có thể thêm một cấu trúc sắp xếp theo `(category, priceMinor, sku)` nếu truy vấn khoảng giá phổ biến.

```mermaid
flowchart TD
    Q1["Truy vấn SKU"] --> P["Primary index: sku → item"]
    Q2["Truy vấn danh mục"] --> S["Secondary index: category → các SKU"]
    S --> P
    W["Cập nhật item"] --> P
    W --> M["Bảo trì các index bị ảnh hưởng"]
    M --> S
```

Lần đầu xây secondary index cần duyệt dữ liệu. Sau đó, mỗi thao tác thay đổi **trường khóa của index** phải xử lý các entry liên quan:

| Thay đổi | Primary index | Secondary index theo category |
|---|---|---|
| Thêm sản phẩm | Thêm `sku → item` | Thêm SKU vào nhóm category |
| Sửa `stock` | Thay record theo SKU | Thường không cần đổi nhóm |
| Sửa `category` | Cập nhật record | Xóa SKU khỏi nhóm cũ, thêm vào nhóm mới |
| Xóa sản phẩm | Xóa record | Xóa SKU khỏi nhóm tương ứng |
| Đổi giá | Cập nhật record | Không đổi index category; **cần đổi** nếu có index theo giá |

**Chi phí duy trì không chỉ xảy ra khi thêm dữ liệu.** Đổi khóa được đánh chỉ mục, xóa dữ liệu, compact/rebuild và khôi phục sau lỗi cũng có thể phải cập nhật nhiều cấu trúc.

## 7. Ví dụ TypeScript: giữ index chính và index phụ nhất quán

Đoạn mã sau minh họa một kho dữ liệu **trong bộ nhớ, một tiến trình**. Nó không phải database có giao dịch hay độ bền sau khi mất điện. Mục tiêu là làm lộ rõ **đường đọc và đường ghi**, đặc biệt khi SKU đổi danh mục.

```ts
type InventoryItem = Readonly<{
  sku: string;
  category: string;
  priceMinor: number;
  stock: number;
}>;

class InventoryIndex {
  private readonly bySku = new Map<string, InventoryItem>();
  private readonly skusByCategory = new Map<string, Set<string>>();

  constructor(items: ReadonlyArray<InventoryItem> = []) {
    for (const item of items) {
      if (this.bySku.has(item.sku)) {
        throw new Error("SKU trùng: " + item.sku);
      }
      this.upsert(item);
    }
  }

  private validate(item: InventoryItem): void {
    if (!item.sku.trim() || !item.category.trim()) {
      throw new Error("SKU và category không được rỗng");
    }
    if (!Number.isSafeInteger(item.priceMinor) ||
        item.priceMinor < 0 ||
        !Number.isSafeInteger(item.stock) ||
        item.stock < 0) {
      throw new Error("Giá và tồn kho phải là số nguyên an toàn không âm");
    }
  }

  private removeFromCategory(category: string, sku: string): void {
    const group = this.skusByCategory.get(category);
    if (group === undefined) return;
    group.delete(sku);
    if (group.size === 0) this.skusByCategory.delete(category);
  }

  upsert(item: InventoryItem): void {
    this.validate(item); // Kiểm tra tại ranh giới ghi của kho.

    const previous = this.bySku.get(item.sku);
    const copy = Object.freeze({
      sku: item.sku,
      category: item.category,
      priceMinor: item.priceMinor,
      stock: item.stock,
    });

    if (previous !== undefined &&
        previous.category !== copy.category) {
      this.removeFromCategory(previous.category, item.sku);
    }
    if (previous === undefined ||
        previous.category !== copy.category) {
      let group = this.skusByCategory.get(copy.category);
      if (group === undefined) {
        group = new Set<string>();
        this.skusByCategory.set(copy.category, group);
      }
      group.add(item.sku);
    }
    this.bySku.set(copy.sku, copy);
  }

  getBySku(sku: string): InventoryItem | undefined {
    return this.bySku.get(sku);
  }

  getByCategory(category: string): InventoryItem[] {
    const ids = this.skusByCategory.get(category);
    if (ids === undefined) return [];

    const result: InventoryItem[] = [];
    for (const sku of ids) {
      const item = this.bySku.get(sku);
      if (item === undefined) {
        throw new Error("Secondary index không nhất quán");
      }
      result.push(item);
    }
    return result;
  }

  delete(sku: string): boolean {
    const previous = this.bySku.get(sku);
    if (previous === undefined) return false;
    this.removeFromCategory(previous.category, sku);
    this.bySku.delete(sku);
    return true;
  }

  // Kiểm tra bất biến để dùng trong test hoặc chẩn đoán,
  // không gọi lại sau mọi lần lookup trên đường nóng.
  audit(): boolean {
    for (const [sku, item] of this.bySku) {
      if (!this.skusByCategory.get(item.category)?.has(sku)) {
        return false;
      }
    }
    for (const [category, ids] of this.skusByCategory) {
      for (const sku of ids) {
        if (this.bySku.get(sku)?.category !== category) {
          return false;
        }
      }
    }
    return true;
  }
}

const inventory = new InventoryIndex([
  { sku: "A", category: "books", priceMinor: 50_000, stock: 3 },
  { sku: "B", category: "books", priceMinor: 80_000, stock: 8 },
  { sku: "C", category: "office", priceMinor: 40_000, stock: 2 },
]);

console.log(inventory.getBySku("B")?.stock);      // 8
console.log(inventory.getByCategory("books").length); // 2

inventory.upsert({
  sku: "B", category: "office", priceMinor: 80_000, stock: 8
});
console.log(inventory.getByCategory("books").length); // 1
console.log(inventory.getByCategory("office").length); // 2

inventory.delete("A");
console.log(inventory.audit()); // true
```

### Phân tích chi phí của ví dụ

- `getBySku`: một lần lookup trên hash map; trung bình kỳ vọng gần `O(1)`.
- `getByCategory`: tìm nhóm, rồi duyệt `k` SKU của nhóm; chi phí gần `O(k)`, ngoài các lookup map và chi phí tạo array kết quả.
- `upsert`: cập nhật bản ghi chính; nếu danh mục đổi, xóa khóa khỏi nhóm cũ và thêm vào nhóm mới; trung bình kỳ vọng gần hằng số cho các thao tác hash, **không bao gồm** chi phí quản lý bộ nhớ và rehash.
- `delete`: cần sửa cả index chính và phụ.
- `audit`: duyệt các phần tử của cả hai cấu trúc, xấp xỉ tuyến tính theo tổng số entry; không nên chạy trên mọi lần đọc.

**Ranh giới của cách làm này:** phương thức ghi là đồng bộ và không có `await` ở giữa, nên trong luồng JavaScript thông thường sẽ không nhường quyền thực thi cho code khác giữa các bước. Điều đó **không** tạo tính nguyên tử bền vững trong nhiều tiến trình, khi mất nguồn, hoặc khi dùng vùng nhớ chia sẻ giữa các worker. Với database thực tế, cần transaction/cơ chế đồng bộ bảo đảm dữ liệu nguồn và chỉ mục cùng phản ánh một cập nhật.

Thứ tự trong `Set` không phải thứ tự giá; nếu cần `ORDER BY priceMinor`, cách triển khai trên vẫn phải sắp xếp kết quả hoặc duy trì thêm index có thứ tự. `Object.freeze` giúp bảo vệ object chứa các giá trị nguyên thủy trong ví dụ này; không đồng nghĩa đóng băng sâu mọi object lồng nhau hoặc index.

## 8. Tìm khoảng: vì sao cấu trúc có thứ tự khác bảng băm

Một hash map rất hợp với `sku = "A"` nhưng không thể trực tiếp “đi đến khóa đầu tiên có giá ≥ 100.000 rồi đọc tiếp theo thứ tự giá”. Khi có nhiều truy vấn:

```sql
SELECT sku, price_minor
FROM products
WHERE category = 'books'
  AND price_minor BETWEEN 100000 AND 200000
ORDER BY price_minor, sku
LIMIT 50;
```

ta có thể cân nhắc chỉ mục có thứ tự theo `(category, price_minor, sku)`. Trường đầu giúp tìm một category, trường tiếp theo phục vụ điều kiện khoảng và thứ tự trong category.

```sql
CREATE INDEX idx_products_category_price_sku
ON products (category, price_minor, sku);
```

Đây là ví dụ SQL khái niệm; mức độ sử dụng index, khả năng index-only scan, kế hoạch thực thi, cách xử lý `NULL` và thứ tự khóa phụ thuộc hệ quản trị, thống kê và truy vấn thật. Một index tổng hợp `(category, price_minor)` thường hữu ích cho **tiền tố bắt đầu bằng category**; không nên mặc định nó tối ưu mọi truy vấn chỉ lọc theo giá.

**Thứ tự cột quan trọng.** Nếu phần lớn truy vấn tìm theo `sku` duy nhất, vẫn cần khóa chính/chỉ mục theo SKU. Nếu phần lớn yêu cầu lọc giá mà không giới hạn category, nên đánh giá một index khác. Thêm cả hai không miễn phí: mỗi lần đổi category/price có thể phải duy trì những index bị ảnh hưởng.

### B+ tree và LSM tree không chỉ là ký hiệu độ phức tạp

- **B+ tree:** sắp xếp khóa trong các trang; tìm theo nhánh cây và có thể duyệt lá theo thứ tự, rất hữu ích cho range scan. Insert/delete có thể gây tách/hợp trang và ghi nhiều trang.
- **LSM tree:** gom ghi trong vùng nhớ rồi ghi các file có thứ tự, sau đó compact/merge ở nền. Cách này có thể cải thiện throughput ghi trong một số workload, đổi lại thêm công việc read/compaction và mức sử dụng đĩa tạm.

Việc một database dùng B+ tree hay LSM tree **không tự cho biết database nào sẽ nhanh hơn**: cấu hình cache, tầng storage, WAL, MVCC, nén, compaction, loại query và phần cứng đều quan trọng.

## 9. Write amplification, read amplification và space amplification

Ba loại “khuếch đại” giúp đặt câu hỏi đúng khi dữ liệu không chỉ nằm trong RAM:

**Write amplification:** để ghi một lượng dữ liệu logic, hệ thống phải thực hiện thêm các thao tác ghi vật lý: WAL, trang chỉ mục, bản sao, compaction hoặc cập nhật materialized view. Một thay đổi nhỏ trong ứng dụng có thể tạo nhiều byte ghi.

**Read amplification:** để đọc một lượng dữ liệu cần thiết, hệ thống phải duyệt hoặc tải nhiều dữ liệu phụ: các tầng của LSM, trang index, bản ghi không dùng, hoặc đọc lại nhiều lần vì thiếu chỉ mục phù hợp.

**Space amplification:** phải giữ nhiều byte hơn dữ liệu logic do index, phiên bản cũ, vùng trống, log, dữ liệu trung gian của compaction hoặc cache.

Ví dụ thực tế về một sản phẩm đổi danh mục:

```text
Thao tác logic: Update product B: category = "office"

Công việc có thể phát sinh:
1. Ghi record sản phẩm phiên bản mới
2. Gỡ B khỏi index category="books"
3. Thêm B vào index category="office"
4. Ghi log/transaction metadata để phục hồi
5. Vô hiệu cache hoặc làm mới read model liên quan
```

Năm bước trên là mô hình minh họa, không phải số thao tác I/O cố định của mọi database. **Mỗi index phụ tạo một chi phí write-path tiềm năng**, đặc biệt nếu cột nằm trong khóa index thay đổi. Không phải mọi lần update đều phải sửa mọi index: ví dụ thay đổi `stock` không nhất thiết ảnh hưởng index theo `category`.

### Đừng bỏ qua latency tail

LSM compaction, hash map rehash, B+ tree page split và garbage collection có thể tạo các đợt công việc không đều. Một hệ thống có latency đọc trung bình tốt vẫn có p99 kém nếu thường xuyên bị compaction hoặc tranh chấp I/O. Benchmark nên bao gồm cả **thông lượng và phân bố độ trễ**, không chỉ trung bình.

## 10. Row-oriented, column-oriented, AoS và SoA

**Cách nhóm trường trong bộ nhớ và trên đĩa** quyết định một truy vấn phải đọc bao nhiêu dữ liệu không liên quan:

| Bố trí | Mẫu truy cập thường phù hợp | Đánh đổi |
|---|---|---|
| **Row-oriented / AoS** | Lấy và cập nhật nhiều trường của một bản ghi | Quét một cột trên nhiều dòng có thể phải đi qua dữ liệu không cần |
| **Column-oriented / SoA** | Tổng hợp, lọc vài trường trên nhiều bản ghi | Cập nhật một bản ghi nhiều trường, truy vấn cả row, xóa hoặc giữ thứ tự đồng bộ có thể tốn công hơn |
| **Hybrid / AoSoA / chunk** | Quét nhóm phần tử đồng thời vẫn cần các trường đi cùng | Phải chọn kích thước chunk, quản lý offset và dữ liệu dư |

Ví dụ đọc một triệu sản phẩm, chỉ cần `stock` và `priceMinor` để tính giá trị tồn kho. Trong SoA, hai cột có thể được duyệt liên tục:

```ts
type InventoryColumns = Readonly<{
  priceMinor: Float64Array;
  stock: Int32Array;
}>;

function inventoryValue(columns: InventoryColumns): number {
  if (columns.priceMinor.length !== columns.stock.length) {
    throw new Error("Số dòng giữa các cột không khớp");
  }
  let value = 0;
  for (let i = 0; i < columns.stock.length; i++) {
    value += columns.priceMinor[i] * columns.stock[i];
  }
  return value;
}

const columns: InventoryColumns = {
  priceMinor: Float64Array.from([100, 250, 50]),
  stock: Int32Array.from([2, 4, 10]),
};
console.log(inventoryValue(columns)); // 1700
```

Ở đây dữ liệu được tính trên bộ đệm theo cột mà không tạo một object trung gian cho từng bản ghi. Nhưng cần để ý:

1. **Liên kết vị trí:** `priceMinor[i]` và `stock[i]` phải thuộc cùng một sản phẩm.
2. **Tra ID:** nếu cần point lookup theo SKU, phải có một mapping ID → offset và bảo trì mapping khi thêm/xóa/di chuyển.
3. **Độ chính xác:** `Float64Array` lưu số dạng IEEE 754; ví dụ này dùng giá trị nhỏ minh họa. Hệ thống tiền tệ chính xác cần đảm bảo số nguyên an toàn, overflow, quy tắc decimal hoặc kiểu số phù hợp.
4. **Dữ liệu thiếu và xóa:** nếu có tombstone hoặc vùng trống, vòng lặp phải xử lý đúng.
5. **Đồng thời:** đọc hai cột ở các phiên bản khác nhau có thể tạo kết quả sai; cần snapshot hoặc quyền sở hữu.

Với một triệu dòng và bốn cột `Float32Array`, chỉ phần dữ liệu số thô chiếm khoảng **16.000.000 byte (~15,3 MiB)**. Đó **không phải tổng bộ nhớ của ứng dụng**: ID, index, metadata, buffer dư, runtime và bản sao đều tiêu thụ thêm.

### Liên hệ ECS, batch và SIMD

Trong **Entity Component System (ECS)**, system chuyển động thường cần Position + Velocity, còn system hiển thị có thể đọc Position + RenderAppearance. Một layout theo component/chunk giúp quét các trường có mẫu truy cập chung. Chỉ mục entity → component hoặc entity → offset phải được cập nhật nếu component di chuyển giữa các chunk/archetype.

Dữ liệu liên tục và vòng lặp đồng nhất có thể tạo điều kiện cho xử lý theo lô và **SIMD**, nhưng typed array hay SoA **không bảo đảm runtime tự động phát sinh SIMD**. Bên cạnh số chu kỳ tính toán, phải đo chi phí tổ chức lại bộ nhớ, cấp phát, đồng bộ và cập nhật chỉ mục.

## 11. Khi nào chọn index phụ, index tổng hợp hoặc materialized view?

**Không đánh chỉ mục mọi trường.** Mỗi cấu trúc phụ nên có một tập truy vấn cụ thể mà nó giúp cải thiện.

| Nhu cầu | Có thể cân nhắc | Rủi ro |
|---|---|---|
| `WHERE id = ?` | Primary key hoặc hash index | Bộ nhớ cho khóa/index |
| `WHERE category = ?` | Index theo category; nhóm ID trong RAM | Chi phí đổi category; kết quả rất lớn nếu độ chọn lọc thấp |
| `WHERE category = ? ORDER BY price` | Composite ordered index `(category, price)` | Ghi/đổi giá phải bảo trì thứ tự |
| `WHERE status = 'PENDING'` nhưng chỉ ít dòng đang pending | Partial/filtered index (nếu hệ quản trị hỗ trợ) | Predicate phải khớp, cập nhật trạng thái gây thêm write |
| Nhiều bộ lọc cờ hoặc giá trị ít loại | Bitmap index trong workload phù hợp | Cập nhật bitmap và tính tương thích với engine |
| Tìm kiếm từ trong mô tả | Full-text/inverted index | Dung lượng, cập nhật token, ngữ nghĩa tìm kiếm |
| Dashboard tổng theo ngày thường xuyên | Materialized aggregate/read model | Đồng bộ, stale data, phục hồi và rebuild |
| Quét một vài cột số trên lượng lớn | Columnar/SoA | Point update và tái tạo row có thể đắt |

Một trường có **độ chọn lọc thấp** (ví dụ cờ có hai giá trị nhưng 95% bản ghi thuộc một nhánh) không nhất thiết hưởng lợi từ chỉ mục B-tree thông thường cho mọi truy vấn. Trình tối ưu có thể chọn quét vì phải trả về quá nhiều bản ghi. Partial index hoặc cách bố trí theo lô đôi khi phù hợp hơn.

**Covering index** lưu đủ trường cho một số truy vấn để hạn chế đọc thêm row nguồn. Nhưng việc bổ sung cột vào index làm tăng dung lượng và chi phí ghi; ở mỗi database, khả năng trả kết quả chỉ từ index còn phụ thuộc visibility/MVCC và kế hoạch thực thi.

## 12. Mô hình chi phí để ra quyết định

Để so sánh các phương án, hãy lập bảng thao tác trên **cùng workload đại diện**. Một mô hình định hướng:

\[
C_{\mathrm{time}} \approx \sum_{q \in Q} f_q \cdot t_q
\;+\; \sum_{u \in U} f_u \cdot (t_{u,\mathrm{data}} + t_{u,\mathrm{index}})
\]

Trong đó:

- `Q` là các kiểu truy vấn; `f_q` là tần suất, `t_q` là thời gian trung bình thực hiện kiểu truy vấn đó;
- `U` là các kiểu cập nhật; `f_u` là tần suất; `t_{u,data}` và `t_{u,index}` lần lượt đại diện cho phần xử lý dữ liệu và bảo trì chỉ mục.

Nếu `f` đo bằng lần/giây và `t` là giây/lần, tổng gần đúng phản ánh **lượng thời gian xử lý công việc mỗi giây** trên một mô hình đơn giản; nó không tự chuyển thành latency thực tế khi có song song, queueing hoặc tranh chấp tài nguyên. Dùng mô hình để tìm thành phần chiếm ưu thế, **không dùng nó như lời tiên đoán p99**.

Ngoài thời gian, cần các ràng buộc độc lập:

- `M_{\mathrm{data}} + M_{\mathrm{index}} + M_{\mathrm{temp}} <= M_{\mathrm{budget}}`: dung lượng dữ liệu, chỉ mục, vùng tạm nằm trong ngân sách bộ nhớ.
- Dung lượng ghi/IOPS, băng thông và độ bền của thiết bị.
- Latency p95/p99 cho truy vấn/ghi quan trọng.
- Tính đúng đắn, transaction, mức cô lập và thời gian phục hồi.
- Chi phí xây dựng lại chỉ mục hoặc materialized view khi dữ liệu tăng.

### Ví dụ định lượng mang tính minh họa

Giả sử 1 triệu sản phẩm, có 6.000 lookup SKU/giây và 1.500 lần cập nhật stock/giây:

- **Mảng không có chỉ mục SKU:** một lookup không tìm thấy có thể phải so sánh tới một triệu ID; với hàng nghìn lookup mỗi giây, lượng công việc rất lớn.
- **Hash index theo SKU:** tra cứu trung bình chỉ cần ít lần truy cập bảng băm, đổi lại thêm bộ nhớ index.
- **Index phụ theo category:** cải thiện truy vấn danh mục; vì phần lớn update chỉ đổi `stock`, index category **không nhất thiết phải sửa** trong mỗi lần cập nhật tồn.
- **Index theo `(category, price)`:** phù hợp nếu lọc khoảng giá và sắp xếp phổ biến; nhưng nếu giá đổi thường xuyên, chi phí duy trì tăng.

Không thể kết luận phương án tối ưu chỉ từ bảng tần suất; cần biết kích thước bản ghi, cache hit, độ chọn lọc, số SKU/category, số dòng trả về, tốc độ tăng dữ liệu và phần cứng. Nên đánh giá thử **phương án tối thiểu** trước rồi thêm chỉ mục khi có bằng chứng.

## 13. Duy trì nhất quán giữa dữ liệu và chỉ mục

Một index phụ có thể nhanh nhưng **nguy hiểm nếu bị lệch** khỏi nguồn. Ví dụ, sản phẩm B được chuyển từ `books` sang `office` nhưng index cũ vẫn chứa B trong nhóm `books`. Khi đó:

- kết quả truy vấn category sai;
- dữ liệu có thể bị đếm hai lần hoặc mất khỏi báo cáo;
- cache/read model có thể tiếp tục phát thông tin cũ;
- một lần đổi tiếp theo có thể làm lỗi lan rộng.

Các biện pháp thường dùng:

1. **Quyền ghi tập trung:** không cho mọi consumer tự sửa `bySku` và `skusByCategory` riêng lẻ.
2. **Transaction/cơ chế nguyên tử:** dữ liệu nguồn và index phải phản ánh cùng một cập nhật; chọn cơ chế phù hợp với database hoặc runtime.
3. **Version/snapshot:** truy vấn cần nhất quán phải đọc dữ liệu và index ở phiên bản tương thích.
4. **Rebuild:** có quy trình tái tạo index từ nguồn sự thật khi schema đổi hoặc phát hiện lệch.
5. **Audit định kỳ:** kiểm tra ngược ID → index và index → nguồn; không chạy kiểm tra toàn bộ trong mỗi lookup nóng.
6. **Idempotency:** cập nhật phát lại từ queue không được cộng dồn/ghi trùng ngoài ý muốn.

Nếu secondary index hoặc read model được cập nhật **bất đồng bộ**, chúng có thể tạm thời trễ nguồn. Hợp đồng truy vấn phải nêu rõ mức độ mới chấp nhận được và có cách giám sát lag. Không được gán nhãn “transactional consistency” cho một index chỉ được cập nhật cuối cùng theo sự kiện.

**Ghi chú về bảo mật và đa tenant:** index theo SKU toàn hệ thống có thể làm lộ dữ liệu giữa các tenant nếu truy vấn không ràng buộc tenant ID. Một composite key `(tenantId, sku)` và kiểm tra quyền thích hợp có thể cần thiết. Index là công cụ tìm kiếm, **không tự thay thế phân quyền**.

## 14. Benchmark phải đo cả công việc cập nhật chỉ mục

Một benchmark chỉ gọi `getBySku` một triệu lần có thể kết luận hash map nhanh, nhưng bỏ qua chi phí tải dữ liệu, xây index, cập nhật, xóa và bộ nhớ. Để thử công bằng:

| Bước | Cách thực hiện |
|---|---|
| **Chọn workload** | Lấy hoặc tạo phân bố thao tác gần thực tế: điểm, range, scan, insert, update, delete |
| **Định nghĩa mức dữ liệu** | 10 nghìn, 1 triệu, nhiều triệu bản ghi; số trường và kích thước giống sản phẩm |
| **Phân bố khóa** | Random, hot keys, category lệch, tỷ lệ tìm thấy/không tìm thấy |
| **Warm-up và cache** | Phân biệt cold read và warm read, ghi rõ điều kiện |
| **Đo cả vòng đời** | Thời gian xây/rebuild index, read latency, write latency, allocation, RAM, I/O |
| **Đo phân vị** | p50, p95, p99 và throughput; quan sát rehash/compaction/background work |
| **Kiểm chứng** | Kết quả của các cấu trúc phải giống nhau; index không lệch sau sửa/xóa |
| **Lặp phép thử** | Nhiều lần trên cùng cấu hình, tránh kết luận từ một lần chạy |

Thử **nhiều tỷ lệ đọc/ghi**: ví dụ 95% đọc/5% ghi, 50%/50%, hoặc chủ yếu ghi, vì một chỉ mục chỉ phù hợp với trường hợp đầu có thể tạo gánh nặng ở trường hợp sau.

Khi benchmark JavaScript, cần xét JIT warm-up, garbage collector, object shape, cấp phát và giới hạn số học; benchmark database cần xem cache, transaction, số kết nối, đĩa, kích thước batch và kế hoạch truy vấn. Quan trọng nhất là **kết quả đúng**, không chỉ chạy nhanh.

## 15. Những sai lầm thường gặp

**“Hash map O(1) nên luôn tốt hơn mảng.”** Không. Hash map tốt cho lookup theo khóa; mảng liên tục có thể tốt hơn cho quét và tính toán trên nhiều phần tử nhờ locality và ít metadata.

**“Có index thì truy vấn nào cũng nhanh.”** Không. Index giúp những mẫu truy vấn phù hợp, còn kết quả trả về quá nhiều, sort không đúng thứ tự index hoặc query có bộ lọc khác có thể vẫn cần quét.

**“Thêm nhiều index chỉ tốn bộ nhớ.”** Không. Index còn có chi phí duy trì trên write-path, transaction, log, rebuild và compaction.

**“Thay đổi một trường không có trong index chắc chắn không ảnh hưởng index.”** Không hoàn toàn. Có thể nó nằm trong covering index, partial-index predicate hoặc materialized view; phải xét thiết kế thực tế.

**“B+ tree và LSM tree có thể chọn chỉ bằng O(log n).”** Không. Read/write amplification, page I/O, compaction, latency tail và phần cứng là yếu tố thực tế quan trọng.

**“SoA lúc nào cũng nhanh hơn AoS.”** Không. Nếu mỗi tác vụ luôn dùng nhiều trường của một bản ghi, AoS có thể hợp lý; SoA cần giữ các cột đồng bộ và đôi khi phải ánh xạ ID.

**“Secondary index có thể cập nhật sau cho nhanh mà không ảnh hưởng gì.”** Chỉ khi hệ thống chấp nhận eventual consistency và công bố độ trễ. Với yêu cầu transactional, phải cập nhật nhất quán.

**“Có typed array là tự động dùng SIMD.”** Không. SIMD phụ thuộc compiler/runtime, dạng phép toán và dữ liệu; cần đo trên môi trường mục tiêu.

## 16. Bài tập ứng dụng

### Tình huống A — Dữ liệu đọc nhiều, chèn ít

Một tập 100.000 mã vùng được nạp khi khởi động, sau đó chỉ tra theo mã và thỉnh thoảng cần liệt kê theo thứ tự. Chỉ vài lần cập nhật mỗi tháng. Chọn mảng sắp xếp hay hash map?

> **Gợi ý:** Cả hai đều là ứng viên. Mảng sắp xếp có binary search và range scan thuận lợi, chi phí chèn O(n) có thể chấp nhận vì cập nhật hiếm. Hash map tốt cho lookup theo mã nhưng cần sort nếu muốn thứ tự. Đo trên kích thước thật và ngân sách RAM; không chọn chỉ từ Big-O.

### Tình huống B — Tồn kho ghi liên tục

Hệ thống có hàng triệu SKU, tra SKU thường xuyên, cập nhật số lượng tồn liên tục, còn danh mục đổi rất hiếm. Bạn có tạo index theo `stock` và `category` không?

> **Gợi ý:** Primary index theo SKU thường có giá trị. Category index hợp lý nếu có truy vấn theo category thường xuyên và số kết quả đủ chọn lọc. Index theo stock chỉ đáng cân nhắc khi có query tương ứng thật sự cần nhanh; nếu stock thay đổi liên tục, nó gây chi phí duy trì lớn.

### Tình huống C — Báo cáo phân tích

Mỗi đêm ứng dụng quét 50 triệu giao dịch chỉ để tính tổng doanh thu theo ngày, trong khi ban ngày API đọc từng giao dịch theo ID. Một cấu trúc duy nhất có cần phục vụ cả hai?

> **Gợi ý:** Không nhất thiết. Có thể dùng lưu trữ row/index cho giao dịch trực tuyến và read model/columnar aggregate cho báo cáo. Phải xác định nguồn sự thật, thời điểm làm mới, trạng thái hủy/hoàn tiền, idempotency và chi phí tạo bản dẫn xuất.

### Tình huống D — Index lệch sau thay đổi danh mục

Sản phẩm B đổi từ `books` sang `office`. API lọc `books` vẫn trả B, nhưng tìm theo SKU báo category `office`. Chỗ nào có lỗi?

> **Gợi ý:** Secondary index không nhất quán với primary index. Đảm bảo một thao tác cập nhật sửa cả hai cấu trúc theo transaction/quyền ghi tập trung; bổ sung audit và test cập nhật category, xóa, tạo lại index.

### Tình huống E — Bộ đệm SoA trong ECS

Một hệ mô phỏng lưu vị trí theo các cột số và `entityId → offset`. Khi xóa một entity bằng swap-and-remove, system hiển thị bắt đầu đọc nhầm vị trí của entity khác. Cần sửa điều gì?

> **Gợi ý:** Nếu phần tử cuối được chuyển sang vị trí bị xóa, phải cập nhật `entityId → offset` của phần tử được chuyển và xóa entry của entity cũ. Kiểm tra tính tương ứng chỉ số của mọi cột, quy tắc snapshot và quyền ghi khi các system chạy đồng thời.

## Kết luận

**Lựa chọn cấu trúc theo chi phí đọc, ghi và duy trì chỉ mục** bắt đầu từ **mẫu truy cập**, không phải từ một nhãn công nghệ. Mảng và SoA thuận lợi cho quét; hash map hỗ trợ tra theo khóa; cấu trúc có thứ tự/B+ tree giúp tìm khoảng; LSM tree cân bằng việc ghi tuần tự với compaction; secondary index và materialized view có thể tăng tốc truy vấn nhưng phải được duy trì đúng và tính cả chi phí ghi, bộ nhớ, phục hồi, đồng bộ. DOP giúp biểu diễn rõ dữ liệu nguồn, hợp đồng, phép biến đổi và quyền sở hữu, trong khi DOD giúp xét locality, batch, ECS và SIMD. **Chọn phương án tối thiểu đáp ứng yêu cầu, đo bằng workload đại diện, rồi thêm cấu trúc phụ khi lợi ích đọc lớn hơn chi phí ghi và duy trì của nó.**
