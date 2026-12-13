# Gom nhóm, phân vùng và tổng hợp dữ liệu

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn theo hợp đồng tường minh, còn xử lý được tổ chức thành các phép biến đổi có đầu vào và đầu ra rõ ràng. **Gom nhóm (grouping)**, **phân vùng (partitioning)** và **tổng hợp (aggregation)** là ba phép biến đổi thường xuất hiện cùng nhau, nhưng giải quyết ba câu hỏi khác nhau:

- **Gom nhóm:** Những bản ghi nào có cùng một khóa?
- **Phân vùng:** Bản ghi sẽ được đặt hoặc xử lý ở phần nào?
- **Tổng hợp:** Từ nhiều bản ghi, ta tính ra thông tin đại diện nào?

Bài học thuộc chương **Biến đổi dữ liệu** trong module **DATA_ORIENTED_PROGRAMMING**. Ta sẽ đi từ bảng giao dịch dễ kiểm chứng đến mã TypeScript, truy vấn SQL, pipeline song song và xử lý theo lô; đồng thời phân tích tác động đến bộ nhớ, tính cục bộ, ECS và khả năng tối ưu SIMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thao tác gom nhóm, phân vùng và tổng hợp theo **hợp đồng đầu vào/đầu ra**.
2. Chọn khóa nhóm, khóa phân vùng và định nghĩa tổng hợp phù hợp với câu hỏi cần trả lời.
3. Viết phép biến đổi từ danh sách bản ghi sang cấu trúc nhóm hoặc bảng tóm tắt mà không thay đổi dữ liệu đầu vào.
4. Giải thích khi nào phép tổng hợp có thể **gộp các kết quả trung gian** để xử lý song song.
5. Xử lý các tình huống dễ sai: khóa thiếu, khóa nhiều trường, bản ghi trùng, dữ liệu đến muộn, giá trị số lớn, nhóm rỗng và mất cân bằng phân vùng.
6. Đánh giá cách bố trí bộ nhớ và chi phí tính toán trước khi tối ưu bằng xử lý theo lô, cột dữ liệu hoặc SIMD.

## 2. Một bộ dữ liệu, ba phép biến đổi

Giả sử cửa hàng ghi năm sự kiện bán hàng đã hoàn tất. Mỗi sự kiện có một mã riêng, khu vực, nhóm sản phẩm, số đơn vị đã bán và **doanh thu của sự kiện** theo VND:

| Sự kiện | Khu vực | Loại hàng | Số đơn vị | Doanh thu VND |
| --- | --- | --- | ---: | ---: |
| E1 | HN | book | 2 | 100.000 |
| E2 | HCM | book | 1 | 60.000 |
| E3 | HN | book | 1 | 30.000 |
| E4 | HN | pen | 4 | 20.000 |
| E5 | HCM | book | 1 | 80.000 |

Nếu **gom theo khu vực**, ta có hai tập bản ghi:

~~~text
HN  -> [E1, E3, E4]
HCM -> [E2, E5]
~~~

Nếu **tổng hợp theo khu vực**, ta có bảng ít dòng hơn:

| Khu vực | Số sự kiện | Tổng đơn vị | Tổng doanh thu VND |
| --- | ---: | ---: | ---: |
| HN | 3 | 7 | 150.000 |
| HCM | 2 | 2 | 140.000 |
| **Tổng** | **5** | **9** | **290.000** |

Nếu **phân vùng theo khu vực**, hệ thống có thể quyết định chuyển toàn bộ bản ghi HN đến một worker và toàn bộ bản ghi HCM đến worker khác. Phân vùng không bắt buộc tính tổng, cũng không nhất thiết tạo ra bảng nhóm để người dùng xem: đó có thể chỉ là cách chia công việc và nơi lưu.

Ba kết quả có quan hệ nhưng không đồng nhất. Một phép biến đổi thực tế thường là **phân vùng → gom theo khóa → tổng hợp cục bộ → gộp kết quả**.

## 3. Khóa nhóm và ý nghĩa dữ liệu

**Khóa nhóm (group key)** là thuộc tính hoặc tổ hợp thuộc tính được dùng để xác định hai bản ghi thuộc cùng nhóm. Ví dụ:

- Theo khu vực: `region`.
- Theo loại hàng: `category`.
- Theo cặp khu vực và loại hàng: `(region, category)`.
- Theo ngày UTC: ngày được tính từ thời điểm sự kiện sau khi đã chuẩn hóa múi giờ.

Khi nhóm theo **(khu vực, loại hàng)**, ví dụ trên tạo ra:

| Khóa nhóm | Sự kiện | Tổng đơn vị | Doanh thu VND |
| --- | --- | ---: | ---: |
| (HN, book) | E1, E3 | 3 | 130.000 |
| (HN, pen) | E4 | 4 | 20.000 |
| (HCM, book) | E2, E5 | 2 | 140.000 |

Định nghĩa khóa là một phần của **hợp đồng dữ liệu**:

- `"HN"` và `"hn"` có cùng khu vực hay không? Phải quyết định chuẩn hóa.
- Giá trị khu vực chưa biết có được gom thành một nhóm `UNKNOWN` không, hay phải bị từ chối?
- Khóa dựa trên ngày là ngày theo UTC, Việt Nam (UTC+7) hay múi giờ của khách?
- Có được nhóm theo mã khách hàng trong hệ thống phân quyền hay chỉ theo khóa đã ẩn danh?

Nếu không thống nhất các quy tắc này, những phép nhóm tưởng như giống nhau có thể trả kết quả khác nhau.

### Khóa ghép không nên ghép chuỗi tùy tiện

Với hai thành phần, mã như `region + "|" + category` có thể tạo va chạm: `("A|B", "C")` và `("A", "B|C")` đều cho `"A|B|C"`. Có thể dùng cấu trúc khóa ghép hoặc mã hóa có quy tắc, ví dụ `JSON.stringify([region, category])` sau khi xác thực cả hai là chuỗi đã chuẩn hóa. Với `Map` trong JavaScript, hai array được tạo riêng có danh tính tham chiếu khác nhau; dùng array mới làm khóa mỗi lần sẽ **không** tự gom các phần tử bằng giá trị.

## 4. Thiết kế hợp đồng đầu vào trước khi tính

Định nghĩa một sự kiện bán hàng tường minh:

~~~typescript
type Sale = Readonly<{
  id: string;          // định danh duy nhất cho mỗi sự kiện
  region: string;      // ví dụ "HN", "HCM", đã chuẩn hóa
  category: string;    // ví dụ "book", "pen"
  units: number;       // số nguyên dương
  revenueVnd: number;  // doanh thu sự kiện, số nguyên không âm
  occurredAt: string;  // ISO 8601 UTC đã kiểm tra, kết thúc bằng Z
}>;

const sales: readonly Sale[] = [
  { id: "E1", region: "HN", category: "book", units: 2,
    revenueVnd: 100_000, occurredAt: "2026-12-10T09:00:00Z" },
  { id: "E2", region: "HCM", category: "book", units: 1,
    revenueVnd: 60_000, occurredAt: "2026-12-10T09:05:00Z" },
  { id: "E3", region: "HN", category: "book", units: 1,
    revenueVnd: 30_000, occurredAt: "2026-12-10T09:10:00Z" },
  { id: "E4", region: "HN", category: "pen", units: 4,
    revenueVnd: 20_000, occurredAt: "2026-12-10T10:00:00Z" },
  { id: "E5", region: "HCM", category: "book", units: 1,
    revenueVnd: 80_000, occurredAt: "2026-12-10T10:30:00Z" }
];
~~~

Ở ví dụ này, `revenueVnd` **đã là doanh thu cả sự kiện**. Nếu dữ liệu là `unitPriceVnd`, phải nhân với số đơn vị theo quy tắc giá/giảm giá trước khi tổng hợp; không được tự đồng nhất hai trường. Giả định tất cả doanh thu cùng một đơn vị VND; cộng lẫn VND với USD không tạo ra tổng có nghĩa.

`Readonly` cho biết ý định không sửa trường trong TypeScript, nhưng **không xác thực JSON ở runtime** và không tự đóng băng đối tượng. Trước khi biến đổi, ranh giới nhập dữ liệu phải kiểm tra:

1. `id` không rỗng và đủ điều kiện định danh duy nhất; xử lý sự kiện phát lại hoặc trùng theo chính sách.
2. `region`, `category` hợp lệ, có cách viết chuẩn và có chính sách xử lý giá trị thiếu.
3. `units` là số nguyên dương an toàn; `revenueVnd` là số nguyên không âm an toàn.
4. `occurredAt` là thời điểm hợp lệ có offset xác định và được chuyển về UTC chuẩn.
5. Trạng thái sự kiện phù hợp với báo cáo (ví dụ chỉ lấy giao dịch đã hoàn tất, tính hoàn tiền theo quy tắc riêng).

Trong bài, các điều kiện này được xem là đã thỏa để ta tập trung vào phép biến đổi. Không dùng mã nhóm để ngầm sửa dữ liệu sai.

## 5. Gom nhóm: từ danh sách phẳng sang nhiều tập

Một cách viết tổng quát trong TypeScript:

~~~typescript
function groupByKey<T>(
  values: readonly T[],
  keyOf: (value: T) => string
): ReadonlyMap<string, readonly T[]> {
  const result = new Map<string, T[]>();

  for (const value of values) {
    const key = keyOf(value);
    const bucket = result.get(key);
    if (bucket === undefined) {
      result.set(key, [value]);
    } else {
      bucket.push(value);
    }
  }

  return result;
}

const byRegion = groupByKey(sales, sale => sale.region);
console.log(byRegion.get("HN")?.map(sale => sale.id));
// ["E1", "E3", "E4"]

const byRegionAndCategory = groupByKey(
  sales,
  sale => JSON.stringify([sale.region, sale.category])
);
console.log(byRegionAndCategory.get(JSON.stringify(["HN", "book"]))?.length);
// 2
~~~

Hàm không sửa các đối tượng `Sale` và tạo cấu trúc nhóm riêng. Nó có biến đổi cục bộ bên trong `Map` và mảng để giảm việc tạo bản sao ở mỗi vòng lặp. Kiểu `ReadonlyMap` và `readonly T[]` công bố ý định chỉ đọc cho bên gọi TypeScript, **không phải bảo đảm bất biến ở runtime**; nếu cần an toàn trước mã không tin cậy, phải tạo bản sao hoặc đóng băng cấu trúc với chính sách phù hợp.

Với bảng băm và khóa phân bố hợp lý, nhóm n bản ghi thường tốn **O(n)** thời gian kỳ vọng, kèm bộ nhớ cho n tham chiếu bản ghi và các nhóm. Tùy cách hiện thực, chi phí và thứ tự duyệt có thể khác.

**Khi nào nên gom thành mảng?** Khi bước kế tiếp cần xem tất cả phần tử của từng nhóm (ví dụ chọn ba đơn đắt nhất ở mỗi khu vực, so sánh các sự kiện trong nhóm). Nếu chỉ cần số lượng hoặc tổng, giữ toàn bộ mảng làm tăng bộ nhớ không cần thiết; hãy **tổng hợp trực tiếp**.

## 6. Tổng hợp: nhiều bản ghi thành một trạng thái tóm tắt

Tổng hợp định nghĩa một **trạng thái tóm tắt** và quy tắc cập nhật trạng thái đó khi nhận bản ghi mới. Trong ví dụ, mỗi khu vực cần ba đại lượng:

~~~typescript
type Totals = Readonly<{
  saleCount: number;
  units: number;
  revenueVnd: number;
}>;

function emptyTotals(): Totals {
  return { saleCount: 0, units: 0, revenueVnd: 0 };
}

function checkedAdd(a: number, b: number): number {
  const total = a + b;
  if (!Number.isSafeInteger(total)) {
    throw new Error("Tổng vượt miền số nguyên an toàn");
  }
  return total;
}

function totalsOf(sale: Sale): Totals {
  return {
    saleCount: 1,
    units: sale.units,
    revenueVnd: sale.revenueVnd
  };
}

function combineTotals(a: Totals, b: Totals): Totals {
  return {
    saleCount: checkedAdd(a.saleCount, b.saleCount),
    units: checkedAdd(a.units, b.units),
    revenueVnd: checkedAdd(a.revenueVnd, b.revenueVnd)
  };
}

function summarizeByRegion(
  values: readonly Sale[]
): ReadonlyMap<string, Totals> {
  const result = new Map<string, Totals>();
  for (const sale of values) {
    const previous = result.get(sale.region) ?? emptyTotals();
    result.set(
      sale.region,
      combineTotals(previous, totalsOf(sale))
    );
  }
  return result;
}

const summary = summarizeByRegion(sales);
console.log(summary.get("HN"));
// { saleCount: 3, units: 7, revenueVnd: 150000 }
console.log(summary.get("HCM"));
// { saleCount: 2, units: 2, revenueVnd: 140000 }
~~~

Ở đây, vòng lặp chỉ giữ một `Totals` cho mỗi khu vực, thay vì giữ danh sách tất cả sự kiện cho từng nhóm. Với n bản ghi và k khóa phân biệt, thời gian kỳ vọng là **O(n)**, bộ nhớ phụ cho trạng thái tổng hợp thường **O(k)**. Tất nhiên nếu k gần bằng n (mỗi bản ghi có khóa riêng) thì lợi ích bộ nhớ nhỏ đi.

### Không phải phép tổng hợp nào cũng là tổng số

| Mục tiêu | Trạng thái nên lưu | Kết quả cuối |
| --- | --- | --- |
| Đếm | `count` | Số bản ghi. |
| Tổng | `sum` | Tổng các giá trị hợp lệ. |
| Trung bình | `sum` và `count` | `sum / count` nếu `count > 0`. |
| Nhỏ nhất / lớn nhất | `min` hoặc `max`, kèm trạng thái rỗng | Cực trị hoặc không có kết quả. |
| Tỉ lệ chuyển đổi | Số chuyển đổi và số đủ điều kiện | `conversions / eligible` nếu mẫu số dương. |
| Số lượng phần tử phân biệt chính xác | Tập khóa đã thấy | Kích thước tập, chi phí tăng theo số khóa. |

**Trung bình không thể gộp bằng cách lấy trung bình của hai trung bình** khi kích thước các nhóm con khác nhau. Ví dụ nhóm A có một giá trị 10, nhóm B có chín giá trị 0: trung bình thật là 1, nhưng trung bình của 10 và 0 bằng 5. Phải gộp tổng và số lượng trước, rồi mới chia:

~~~text
sumA = 10, countA = 1
sumB =  0, countB = 9

mean = (sumA + sumB) / (countA + countB) = 1
~~~

Với tập không có bản ghi, không được chia cho 0; hãy biểu diễn “không có kết quả” rõ ràng. Nếu dữ liệu có giá trị `null`, phải công bố chúng có bị bỏ qua hay được xử lý thành một nhóm đặc biệt; không âm thầm thay `null` bằng số 0.

## 7. Phân vùng: chia dữ liệu để lưu và chạy

**Phân vùng (partition)** là tách một tập dữ liệu thành những tập con theo một quy tắc. Có nhiều mục đích:

- **Theo khóa (hash partition):** phân các bản ghi có cùng khóa vào một nơi, phù hợp để tổng hợp cục bộ theo khóa.
- **Theo dải (range partition):** chia theo thời gian, khoảng giá trị hoặc mã định danh để quét theo phạm vi.
- **Theo thời gian (time partition):** ví dụ tệp dữ liệu mỗi ngày theo UTC, giúp truy vấn hoặc lưu trữ theo thời hạn.
- **Theo điều kiện (predicate split):** tách bản ghi hợp lệ và bản ghi lỗi trong một pipeline.
- **Theo kích thước lô:** chia mỗi n bản ghi để song song hóa, nhưng cùng một khóa có thể xuất hiện trong nhiều lô.

Phân vùng theo khóa không đồng nghĩa gom nhóm để hiển thị. Một partition chứa **nhiều khóa**; mục tiêu là quy định nơi xử lý, không phải hiển thị mỗi khóa thành một nhóm.

### Ví dụ phân vùng xác định theo khóa

Hàm băm dưới đây chỉ để minh họa cách gán một khu vực vào một bucket. Nó không phải thuật toán bảo mật hay chiến lược cân bằng tải chuẩn cho production.

~~~typescript
function hashKey(key: string): number {
  let hash = 2166136261;
  for (const char of key) {
    hash ^= char.codePointAt(0)!;
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function partitionByRegion(
  values: readonly Sale[],
  partitionCount: number
): readonly (readonly Sale[])[] {
  if (!Number.isSafeInteger(partitionCount) || partitionCount <= 0) {
    throw new Error("partitionCount phải là số nguyên dương");
  }

  const partitions: Sale[][] = Array.from(
    { length: partitionCount },
    () => []
  );

  for (const sale of values) {
    const bucket = hashKey(sale.region) % partitionCount;
    partitions[bucket].push(sale);
  }
  return partitions;
}

const partitions = partitionByRegion(sales, 3);
// Mọi sự kiện cùng region vào cùng một bucket.
// Một bucket vẫn có thể chứa nhiều region khác nhau.
~~~

Để phân vùng hợp lệ, mỗi bản ghi đầu vào cần xuất hiện **đúng một lần** trong tập các partition đầu ra, trừ khi hợp đồng cố ý cho phép nhân bản hoặc lọc. Bên cạnh đó, quy tắc băm và chuẩn hóa khóa phải thống nhất giữa các worker. Thay `partitionCount` có thể chuyển rất nhiều khóa sang bucket khác; hệ thống thật thường cần kế hoạch tái phân vùng, versioning hoặc nhất quán phân phối khóa.

### Theo ngày có thể tạo kết quả khác nhau

Sự kiện `2026-12-10T23:30:00Z` thuộc ngày **10/12 theo UTC**, nhưng đã sang ngày **11/12 tại Việt Nam (UTC+7)**. Phân vùng theo ngày UTC và phân vùng theo ngày địa phương cho hai phân bố khác nhau. Hợp đồng phải ghi rõ múi giờ, quy tắc đổi ngày và cách xử lý thời điểm không có offset.

Nếu `occurredAt` đã được chuẩn hóa và kiểm tra là chuỗi ISO UTC theo định dạng cố định, `sale.occurredAt.slice(0, 10)` trả về khóa ngày UTC. Không nên áp dụng cách cắt chuỗi này cho timestamp chưa kiểm tra hoặc có offset tùy ý.

## 8. Tổng hợp theo phần và gộp kết quả

Để tận dụng nhiều luồng, worker hoặc máy, ta có thể tổng hợp mỗi partition trước:

~~~mermaid
flowchart LR
    A[Sales: dữ liệu đã xác thực] --> P[Partition / Batch]
    P --> W1[Worker 1: tổng hợp cục bộ]
    P --> W2[Worker 2: tổng hợp cục bộ]
    P --> W3[Worker 3: tổng hợp cục bộ]
    W1 --> M[Gộp trạng thái theo khóa]
    W2 --> M
    W3 --> M
    M --> O[Kết quả cuối cùng]
~~~

Tổng hợp dạng `Totals` có **phần tử đơn vị** là `(0, 0, 0)` và phép `combineTotals`. Trên các số nguyên chính xác trong miền an toàn, phép gộp này có tính **kết hợp**:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c).
\]

Do đó, hệ thống có thể gộp nhiều kết quả trung gian theo các thứ tự nhóm khác nhau mà giữ nguyên kết quả. Ví dụ:

~~~typescript
function mergeRegionSummaries(
  parts: readonly ReadonlyMap<string, Totals>[]
): ReadonlyMap<string, Totals> {
  const merged = new Map<string, Totals>();
  for (const part of parts) {
    for (const [region, totals] of part) {
      const previous = merged.get(region) ?? emptyTotals();
      merged.set(region, combineTotals(previous, totals));
    }
  }
  return merged;
}

const partialSummaries = partitions.map(summarizeByRegion);
const mergedSummary = mergeRegionSummaries(partialSummaries);
console.log(mergedSummary.get("HN")?.revenueVnd); // 150000
~~~

**Phân biệt hai cách chia:** Nếu đã phân vùng theo chính khóa nhóm `region`, tất cả bản ghi của một khu vực nằm cùng partition; kết quả theo khu vực vốn không cần ghép từ nhiều partition. Nhưng khi chia theo **lô nhập, ngày hoặc shard khác khóa**, một khu vực có thể xuất hiện tại nhiều partition, khi đó phép gộp kết quả là bắt buộc.

Các đặc tính cần kiểm tra trước khi song song hóa:

1. **Kết hợp được:** Có thể gộp trạng thái trung gian mà không phụ thuộc cách chia lô?
2. **Có đơn vị:** Trạng thái rỗng là gì, có thay đổi kết quả khi gộp không?
3. **Độ chính xác:** Tổng số nguyên phải không tràn; tổng số thực dấu phẩy động có thể khác đôi chút khi đổi thứ tự cộng vì sai số làm tròn.
4. **Sự kiện trùng:** Nếu cùng một sự kiện bị xử lý ở hai partition, cộng kết quả vẫn đếm trùng. Tính kết hợp không thay thế việc khử trùng theo định danh.
5. **Bất biến đầu vào:** Mỗi worker cần có snapshot/partition rõ ràng, tránh thay đổi chồng chéo vào cùng dữ liệu.

Một số thống kê như median chính xác hoặc phân vị chính xác thường cần giữ nhiều thông tin hơn so với tổng và đếm; không thể giả định chúng gộp được chỉ bằng một giá trị số duy nhất. Có thể dùng thuật toán xấp xỉ có sai số định nghĩa rõ khi cần tối ưu bộ nhớ.

## 9. Viết cùng ý tưởng bằng SQL

SQL có cách thể hiện riêng cho các phép biến đổi này. Với bảng `sales` chứa cột `id`, `region`, `category`, `units`, `revenue_vnd`, `occurred_at`:

~~~sql
SELECT
    region,
    category,
    COUNT(*) AS sale_count,
    SUM(units) AS total_units,
    SUM(revenue_vnd) AS total_revenue_vnd
FROM sales
GROUP BY region, category
ORDER BY region, category;
~~~

`GROUP BY` xác định các nhóm, các hàm `COUNT`, `SUM` thực hiện tổng hợp. `ORDER BY` quyết định thứ tự trình bày kết quả, vì SQL không bảo đảm thứ tự trả về nếu thiếu sắp xếp rõ ràng.

**Lưu ý về NULL:** Trong SQL, các dòng có khóa nhóm `NULL` thường được tập hợp vào cùng một nhóm cho `GROUP BY`; `COUNT(*)` đếm các dòng, còn `COUNT(column)` và `SUM(column)` bỏ qua `NULL` ở cột tương ứng. Điều đó không có nghĩa ứng dụng nên coi thiếu khu vực là khu vực thật. Cần quyết định có loại, phân nhóm `unknown` hay báo lỗi ở ranh giới nhập dữ liệu.

### GROUP BY khác với PARTITION BY trong window function

Một phép tổng hợp `GROUP BY` làm **giảm số dòng** về một dòng cho mỗi nhóm. Còn `PARTITION BY` bên trong **window function** cho phép tính toán trên các nhóm dòng nhưng thường **giữ lại từng dòng gốc**:

~~~sql
SELECT
    id,
    region,
    revenue_vnd,
    SUM(revenue_vnd) OVER (
        PARTITION BY region
        ORDER BY occurred_at, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_revenue_vnd
FROM sales
ORDER BY region, occurred_at, id;
~~~

Truy vấn trên tạo doanh thu lũy kế trong từng khu vực theo thứ tự sự kiện. `PARTITION BY` ở đây là **phân vùng logic của phép tính cửa sổ**. Nó không nhất thiết trùng với cách cơ sở dữ liệu lưu bảng thành **physical partition** trên đĩa.

## 10. Tổng hợp dữ liệu liên tục và theo cửa sổ thời gian

Trong luồng sự kiện, dữ liệu có thể đến từng phần, không có mốc “đã đủ toàn bộ bản ghi”. Ta phải xác định **cửa sổ (window)** và thời điểm chốt kết quả:

- **Tumbling window:** mỗi sự kiện thuộc một khoảng cố định, không chồng lấp (ví dụ từng giờ UTC).
- **Sliding/hopping window:** các khoảng chồng lấp theo bước dịch; một sự kiện có thể tham gia nhiều cửa sổ.
- **Session window:** gom các sự kiện có khoảng cách thời gian đủ gần, theo quy tắc im lặng/timeout.

Ví dụ tổng hợp doanh thu theo khu vực và giờ UTC:

~~~text
key = (region, hourBucketUtc(occurredAt))
state[key] = combineTotals(state[key], totalsOf(sale))
~~~

**Thời gian sự kiện (event time)** là thời điểm nghiệp vụ xảy ra; **thời gian xử lý (processing time)** là lúc hệ thống nhận/xử lý. Một sự kiện có thời gian 09:59 có thể đến lúc 10:05. Nếu dùng event time, hệ thống phải xác định cách nhận bản ghi đến muộn, chẳng hạn:

1. Cho phép cập nhật cửa sổ cũ trong một khoảng thời gian trễ nhất định.
2. Gửi bản sửa kết quả (update/retraction) cho downstream.
3. Đưa sự kiện quá muộn vào hàng riêng để xử lý theo chính sách.

**Watermark** là cách hệ thống stream ước lượng tiến độ event time để quyết định khi nào một cửa sổ đủ điều kiện đóng; watermark không bảo đảm không bao giờ còn sự kiện cũ. Phải công bố rõ **allowed lateness** và cách sửa kết quả. Nếu thông điệp được gửi lại sau lỗi mạng, cần idempotency/khử trùng hoặc bảo đảm xử lý phù hợp để tránh tổng bị cộng hai lần.

## 11. Phân vùng đúng nhưng mất cân bằng vẫn có thể chậm

Giả sử 90% dữ liệu thuộc `region = "HN"`. Khi hash partition theo `region`, tất cả dữ liệu HN dồn về một worker, trong khi những worker khác xử lý ít hơn. Đây là **data skew / hot key**.

Một số hướng xử lý:

| Vấn đề | Cách tiếp cận | Đánh đổi |
| --- | --- | --- |
| Một khóa quá lớn, tổng hợp có thể gộp | Chia khóa lớn thành nhiều phần phụ (salting), tổng hợp từng phần, rồi gộp theo khóa gốc. | Thêm một lượt merge và quy tắc ánh xạ. |
| Truy vấn chủ yếu theo thời gian | Phân vùng theo khoảng thời gian, có thể thêm khóa phụ. | Một khóa logic nằm trong nhiều partition. |
| Số khóa nhóm gần bằng số bản ghi | Hạn chế materialize từng nhóm, xem xét sắp xếp hoặc xử lý theo luồng. | Có thể tăng chi phí CPU hoặc I/O. |
| Khóa thay đổi hoặc số worker thay đổi | Thiết kế cơ chế tái phân vùng và di chuyển trạng thái. | Chi phí vận hành và nhất quán dữ liệu. |
| Mỗi worker hết bộ nhớ khi group | Tổng hợp sớm, spill ra đĩa hoặc xử lý theo batch. | Tăng I/O và độ trễ. |

Không có chiến lược phân vùng tối ưu cho mọi truy vấn. Khóa phù hợp để lưu trữ có thể khác khóa cần để tính báo cáo. Chi phí di chuyển dữ liệu (*shuffle*) giữa các worker đôi khi lớn hơn chính phép cộng.

## 12. DOP: xử lý theo lô, tính cục bộ và SIMD

Với vài nghìn bản ghi, một `Map` và các hàm tường minh thường dễ hiểu và đủ nhanh. Với hàng triệu bản ghi, cấu trúc dữ liệu có thể ảnh hưởng đáng kể đến hiệu năng.

**Array of Structures (AoS)** đặt các thuộc tính cùng bản ghi cạnh nhau:

~~~text
[{region, units, revenue}, {region, units, revenue}, ...]
~~~

**Structure of Arrays (SoA)** đặt các giá trị cùng cột cạnh nhau:

~~~text
regionCode: [0, 1, 0, 0, 1, ...]
units:      [2, 1, 1, 4, 1, ...]
revenue:    [100000, 60000, 30000, 20000, 80000, ...]
~~~

Khi phép tính chỉ dùng `units` và `revenue`, các mảng liên tiếp có thể cải thiện tính cục bộ truy cập và giảm overhead của object. Khi khóa nhóm là chuỗi, có thể mã hóa thành số nguyên sau bước xác thực để tiết kiệm chi phí so sánh/băm, kèm bảng ánh xạ được quản lý rõ ràng.

Ví dụ tính tổng một cột theo điều kiện mã khu vực:

~~~typescript
function sumRegionRevenue(
  regionCode: Uint16Array,
  revenueVnd: Float64Array,
  target: number
): number {
  if (regionCode.length !== revenueVnd.length) {
    throw new Error("Hai cột có độ dài khác nhau");
  }

  let sum = 0;
  for (let i = 0; i < regionCode.length; i++) {
    if (regionCode[i] === target) {
      sum = checkedAdd(sum, revenueVnd[i]);
    }
  }
  return sum;
}
~~~

Mã trên minh họa **truy cập theo cột**. `Float64Array` không bảo đảm số nguyên an toàn, nên các giá trị và tổng phải được kiểm tra theo hợp đồng ở bước nhập. Nếu doanh thu có thể vượt miền số nguyên an toàn, cần kiểu lưu trữ khác, chẳng hạn số nguyên lớn/decimal theo yêu cầu, và phép tổng phù hợp.

**SIMD** phù hợp nhất với các phép số học giống nhau trên nhiều phần tử liên tiếp. Với `GROUP BY` có băm khóa, nhánh điều kiện và cập nhật nhiều bucket, hiệu quả vector hóa khó dự đoán hơn. Không thể khẳng định cứ dùng TypedArray là trình biên dịch/JIT sẽ tự SIMD hoặc nhanh hơn. Hãy đo throughput, bộ nhớ cấp phát, cache misses và chi phí shuffle trên dữ liệu thật trước khi đổi cấu trúc.

### Liên hệ với ECS

Trong **Entity Component System**, một hệ thống có thể tổng hợp tổng sát thương nhận được theo nhóm thực thể, hoặc chia thực thể thành các partition để xử lý song song. Các nguyên tắc tương tự vẫn áp dụng:

- Mỗi entity phải thuộc đúng partition mà lịch chạy quy định; không ghi đồng thời lên cùng component nếu chưa đồng bộ.
- Nếu chỉ tính tổng, hệ thống chỉ cần accumulator, không phải mảng tất cả entity của từng nhóm.
- Khi hai worker cùng tạo partial summary, việc gộp phải giữ đúng quy tắc số học và định danh thực thể.
- Kết quả render/analytics đọc snapshot đã hoàn tất, không đọc trạng thái đang được nhiều hệ thống ghi chưa có trật tự.

## 13. Các bất biến cần kiểm tra

Khi thiết kế một pipeline, nên viết các thuộc tính sau thành điều kiện có thể kiểm thử:

| Thuộc tính | Phép kiểm tra minh họa |
| --- | --- |
| **Bao phủ partition** | Tổng số bản ghi các partition bằng số bản ghi đầu vào nếu không lọc/nhân bản. |
| **Không trùng partition** | Mỗi định danh sự kiện xuất hiện đúng một partition. |
| **Đúng khóa nhóm** | Mỗi phần tử trong nhóm có khóa bằng khóa nhóm được công bố. |
| **Bảo toàn tổng** | Tổng doanh thu của các nhóm bằng tổng doanh thu toàn bộ đầu vào hợp lệ. |
| **Gộp đúng** | Tổng hợp từng lô rồi merge bằng kết quả tổng hợp một lượt. |
| **Dữ liệu đầu vào không đổi** | Những hàm biến đổi không làm sửa bản ghi đầu vào. |
| **Quy tắc dữ liệu thiếu** | Khóa/value null hoặc thiếu được xử lý đúng như hợp đồng. |
| **Không tràn số** | Tổng và số đếm nằm trong miền biểu diễn hỗ trợ. |

Một số phép kiểm thử đơn giản có thể viết bằng mã:

~~~typescript
const countInPartitions = partitions.reduce(
  (sum, partition) => sum + partition.length, 0
);
console.assert(countInPartitions === sales.length);

const serial = summarizeByRegion(sales);
const distributed = mergeRegionSummaries(
  partitions.map(summarizeByRegion)
);

for (const [key, value] of serial) {
  const other = distributed.get(key);
  console.assert(other?.saleCount === value.saleCount);
  console.assert(other?.units === value.units);
  console.assert(other?.revenueVnd === value.revenueVnd);
}
~~~

Các kiểm tra trên là minh họa, chưa thay thế kiểm thử đầy đủ cho dữ liệu sai, dữ liệu trùng, sự kiện muộn, partition rỗng và giá trị cận biên. Đặc biệt, nếu một khóa có phân phối rất lệch, cần kiểm thử cả tải và bộ nhớ.

## 14. Những lỗi thiết kế dễ gặp

| Cách làm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng một khóa nhóm tùy hứng | Gộp nhầm khu vực/loại hàng, kết quả không nhất quán | Định nghĩa chuẩn hóa và mã hóa khóa từ hợp đồng. |
| Giữ mọi bản ghi trong từng nhóm chỉ để tính tổng | Tốn bộ nhớ theo số bản ghi | Tích lũy trạng thái tóm tắt theo từng khóa. |
| Gộp trung bình từng lô bằng trung bình không trọng số | Sai khi lô có kích thước khác nhau | Gộp `sum + count` rồi mới chia. |
| Cộng doanh thu khác đơn vị tiền tệ | Số tổng không có ý nghĩa | Nhóm theo tiền tệ hoặc quy đổi theo quy tắc và tỷ giá đã ghi. |
| Tin rằng mỗi message chỉ đến một lần | Đếm trùng khi retry | Khử trùng theo ID và chính sách idempotency. |
| Dùng giờ địa phương mà không nói múi giờ | Sai bucket ngày/giờ quanh ranh giới | Chuẩn hóa timestamp; nêu rõ event time và timezone. |
| Chia hash nhưng bỏ qua khóa nóng | Một worker thành nút nghẽn | Đo skew; chia phụ khóa có thể merge hoặc thay chiến lược. |
| Cộng số thực tùy thứ tự rồi đòi bitwise identical | Kết quả khác nhẹ vì làm tròn | Dùng biểu diễn số phù hợp; công bố sai số hoặc thứ tự gộp. |
| Đánh đồng SQL `PARTITION BY` với physical partition | Hiểu sai tính năng và chi phí truy vấn | Phân biệt cửa sổ logic với bố trí lưu trữ. |
| Tối ưu SIMD trước khi đo | Phức tạp hơn mà không chắc nhanh hơn | Profile bottleneck, tối ưu cấu trúc cần thiết trước. |

## 15. Bài tập áp dụng

**Bài tập 1 — Gom nhiều khóa.** Từ bộ dữ liệu đầu bài, hãy tính doanh thu theo `(region, category)`. Tự kiểm tra rằng HN-book là 130.000 VND, HN-pen là 20.000 VND và HCM-book là 140.000 VND. Nếu thứ tự hiển thị cần ổn định, hãy sắp xếp theo khóa trước khi xuất kết quả.

**Bài tập 2 — Trung bình đúng.** Một worker xử lý 2 bản ghi có doanh thu 20.000 và 40.000; worker khác xử lý 8 bản ghi, mỗi bản ghi 10.000. Trung bình thật là bao nhiêu?

*Gợi ý:* Tổng là 140.000 VND trên 10 bản ghi, nên trung bình là **14.000 VND**. Trung bình của hai trung bình 30.000 và 10.000 bằng 20.000, không đúng.

**Bài tập 3 — Chia theo lô.** Có 1.000.000 sự kiện, chia thành 100 lô, mỗi lô 10.000 sự kiện để tổng hợp doanh thu theo khu vực. Một khu vực xuất hiện ở nhiều lô. Cần lưu kết quả trung gian nào để merge chính xác?

*Gợi ý:* Mỗi lô trả bản đồ `region -> (saleCount, units, revenueVnd)`. Gộp các phần tương ứng theo khóa; không cần chuyển toàn bộ sự kiện về một worker trung tâm.

**Bài tập 4 — Sự kiện muộn.** Báo cáo theo ngày UTC đã công bố doanh thu ngày 10/12. Ngày 12/12 xuất hiện giao dịch hợp lệ có `occurredAt` thuộc ngày 10/12. Hãy chọn một chính sách: cập nhật báo cáo cũ, từ chối hoặc giữ bản điều chỉnh riêng. Nêu rõ thông báo/khả năng truy vết cần có; không tự ý cộng sự kiện vào ngày xử lý.

**Bài tập 5 — Phân vùng lệch.** 95% bản ghi dùng một mã vùng. Vì sao hash theo mã vùng không tận dụng tốt tám worker, dù hàm hash rất nhanh? Trong trường hợp chỉ tính tổng và đếm, hãy giải thích cách chia khóa nóng thành các phần phụ rồi merge.

## 16. Ghi nhớ

- **Gom nhóm** tập hợp các bản ghi theo khóa; **phân vùng** quyết định chia dữ liệu hoặc công việc; **tổng hợp** rút gọn nhiều bản ghi thành trạng thái tóm tắt.
- **Đầu tiên hãy xác định hợp đồng:** ý nghĩa khóa, đơn vị, dấu thời gian, bản ghi trùng, giá trị thiếu và phạm vi số.
- Nếu chỉ cần tính tổng/đếm, **tổng hợp trực tiếp theo khóa** thường sử dụng ít bộ nhớ hơn xây mảng cho mọi nhóm.
- Với phép tổng hợp có **trạng thái gộp được**, có thể tính trên từng batch/partition rồi merge; trung bình cần `sum` và `count`, không chỉ một giá trị mean.
- **Phân vùng không tự bảo đảm cân bằng tải hay tính đúng.** Cần xét dữ liệu lệch, sự kiện đến muộn, số lượng worker và tính nguyên tử khi cập nhật trạng thái.
- **DOP gắn thiết kế dễ hiểu với hiệu năng:** hợp đồng xử lý rõ ràng trước, sau đó cân nhắc SoA, batching, locality và SIMD khi đo được nhu cầu thực tế.

**Câu hỏi chốt:** Khi một pipeline nói “nhóm theo khóa rồi tính tổng”, bạn có chỉ ra được **đầu vào hợp lệ là gì, khóa được chuẩn hóa thế nào, mỗi bản ghi đi vào partition nào, trạng thái trung gian được gộp ra sao và kết quả sẽ được sửa thế nào nếu dữ liệu đến muộn** hay không?
