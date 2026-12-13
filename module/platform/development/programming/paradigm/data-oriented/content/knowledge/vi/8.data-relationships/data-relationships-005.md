# Xây dựng chỉ mục phục vụ truy cập thường xuyên

> **Chương:** Quan hệ dữ liệu  
> **Module:** DATA_ORIENTED_PROGRAMMING — biểu diễn rõ hợp đồng, giảm trạng thái biến đổi và tách phép xử lý khỏi mô hình dữ liệu. Việc chọn chỉ mục, bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD cần dựa trên mẫu truy cập cùng chi phí đo được.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **chỉ mục dữ liệu** (*data index*) là cấu trúc phụ giúp tìm hoặc nhóm dữ liệu theo một thuộc tính/quan hệ mà không phải quét toàn bộ tập.
2. Phân biệt dữ liệu nguồn, chỉ mục chính, chỉ mục phụ và dữ liệu dẫn xuất; xác định nguồn sự thật và trách nhiệm duy trì tính nhất quán.
3. Chọn khóa chỉ mục theo workload: tra cứu bằng ID, lọc theo thuộc tính, truy vấn nhiều điều kiện, nhóm theo khóa hoặc tìm theo khoảng.
4. Xây dựng các chỉ mục một-một, một-nhiều và nhiều-nhiều bằng Map, Set và cấu trúc phù hợp.
5. Cập nhật chỉ mục đúng khi thêm, sửa, xóa dữ liệu; xử lý khóa trùng, khóa nóng và tham chiếu không còn tồn tại.
6. Đánh giá đánh đổi giữa tốc độ đọc, chi phí ghi, bộ nhớ, độ phức tạp và nguy cơ chỉ mục lỗi thời.
7. Liên hệ chỉ mục với cơ sở dữ liệu, tính cục bộ bộ nhớ, SoA, ECS và xử lý theo lô; biết khi nào nên quét tuần tự thay vì tạo thêm chỉ mục.

## 2. Chỉ mục dữ liệu giải quyết vấn đề gì?

Giả sử một hệ thống có một triệu dòng hàng. Mỗi dòng chứa mã dòng, mã đơn hàng, mã sản phẩm và số lượng:

```ts
type OrderLine = Readonly<{
  lineId: string;
  orderId: string;
  sku: string;
  quantity: number;
}>;
```

Một số câu hỏi thường gặp:

- Tìm dòng hàng có `lineId` cụ thể.
- Lấy tất cả dòng thuộc đơn hàng `orderId`.
- Tìm tất cả dòng có `sku` nhất định.
- Tìm các dòng theo cặp `(orderId, sku)`.
- Tổng hợp số lượng theo SKU.

Nếu chỉ lưu trong một mảng và mỗi truy vấn phải duyệt từ đầu đến cuối, chi phí có thể tăng theo số phần tử:

```ts
function findBySku(
  lines: readonly OrderLine[],
  sku: string
): OrderLine[] {
  return lines.filter((line) => line.sku === sku);
}
```

Với `N` dòng, một lần quét đầy đủ có chi phí thời gian xấp xỉ `O(N)`. Cách này đơn giản và thường hợp lý khi tập nhỏ hoặc truy vấn hiếm. Nhưng nếu hệ thống liên tục hỏi cùng một loại câu hỏi, ta có thể xây một **chỉ mục** để tìm nhóm ứng viên nhanh hơn.

Ví dụ chỉ mục theo SKU:

```ts
const lineIdsBySku = new Map<string, Set<string>>();
```

Nó ánh xạ từ một SKU đến tập mã dòng hàng. Khi cần tìm các dòng có SKU `SP-01`, hệ thống tra khóa `SP-01` trước, sau đó lấy những dòng tương ứng.

**Chỉ mục không thay thế dữ liệu gốc.** Nó là một cấu trúc bổ trợ tổ chức lại thông tin để hỗ trợ mẫu truy cập đã biết.

### 2.1. Chỉ mục không phải bản thân quan hệ nghiệp vụ

Quan hệ nghiệp vụ có thể nói rằng:

- Một đơn hàng chứa nhiều dòng hàng.
- Một sản phẩm xuất hiện trong nhiều dòng hàng.
- Một khách hàng có nhiều đơn hàng.

Chỉ mục là cách tổ chức thông tin để tìm những liên kết đó. Ví dụ `orderId → Set<lineId>` hỗ trợ truy vấn “các dòng của đơn hàng”, nhưng không tự chứng minh các dòng ấy thuộc một đơn hàng hợp lệ hoặc đơn hàng đó được phép xem.

Hãy phân biệt:

| Khái niệm | Vai trò |
| --- | --- |
| **Thực thể / bản ghi nguồn** | Dữ liệu có ý nghĩa nghiệp vụ và được quản lý theo hợp đồng |
| **Quan hệ** | Mối liên kết giữa các thực thể |
| **Chỉ mục** | Cấu trúc hỗ trợ tìm kiếm hoặc nhóm theo khóa/điều kiện |
| **Truy vấn** | Câu hỏi cần trả lời trên dữ liệu |
| **Kết quả dẫn xuất** | Giá trị được tính từ nguồn hoặc từ kết quả truy vấn |

## 3. Bắt đầu từ workload, không bắt đầu từ cấu trúc

Không nên tạo chỉ mục cho mọi trường chỉ vì có thể. Trước hết hãy thống kê các truy vấn quan trọng:

| Truy vấn | Tần suất giả định | Số phần tử cần trả | Mục tiêu |
| --- | ---: | ---: | --- |
| Tìm dòng theo `lineId` | Rất cao | 1 hoặc 0 | Tra cứu chính xác |
| Lấy dòng theo `orderId` | Cao | Vài dòng đến vài trăm | Quan hệ một-nhiều |
| Lấy dòng theo `sku` | Cao | Có thể nhiều | Nhóm theo thuộc tính |
| Lọc theo `status` và khoảng thời gian | Trung bình | Có thể nhiều | Kết hợp điều kiện và khoảng |
| Quét toàn bộ để tính tổng | Mỗi đợt báo cáo | Hầu hết dữ liệu | Tổng hợp tuần tự |

Tần suất và số kết quả quan trọng ngang nhau. Nếu truy vấn trả về 70% dữ liệu, chỉ mục có thể không giúp nhiều so với quét tuần tự. Nếu tra cứu theo ID chỉ trả một bản ghi trong một triệu bản ghi, chỉ mục thường hữu ích hơn.

### 3.1. Mô tả workload đủ cụ thể

Với mỗi truy vấn, ghi:

- Khóa hoặc điều kiện lọc.
- Số lần thực hiện trong một giây/phút/ngày.
- Số phần tử trung bình và cực đại được trả về.
- Có cần sắp xếp, tìm theo khoảng hoặc phân trang không?
- Tỷ lệ thêm, sửa, xóa dữ liệu.
- Dữ liệu có bị cập nhật đồng thời không?
- Mức độ mới nhất cần bảo đảm: tức thời hay chấp nhận trễ?
- Độ trễ mục tiêu và giới hạn bộ nhớ.

Ví dụ, chỉ mục theo `sku` có thể hữu ích khi tra cứu sản phẩm nhiều lần. Nhưng nếu mỗi truy vấn cần quét tất cả dòng để tính tổng doanh thu, một vòng lặp tuần tự qua mảng số có thể phù hợp hơn.

### 3.2. Ước lượng lợi ích đọc và chi phí duy trì

Một chỉ mục có thể giảm số phần tử phải xem khi đọc, nhưng làm tăng công việc khi ghi:

- Thêm bản ghi: thêm vào dữ liệu nguồn và mọi chỉ mục liên quan.
- Sửa khóa: xóa khỏi bucket cũ rồi thêm vào bucket mới.
- Xóa bản ghi: xóa khỏi nguồn và tất cả chỉ mục tham chiếu.
- Xây lại chỉ mục: đọc nguồn, tính lại khóa và cấp phát cấu trúc.

Hãy xem chỉ mục là một **đánh đổi đọc/ghi**. Đừng chỉ benchmark một lần tra cứu mà bỏ qua chi phí cập nhật hàng triệu bản ghi.

## 4. Các loại chỉ mục thường gặp

### 4.1. Chỉ mục duy nhất (*unique index*)

Một khóa chỉ ánh xạ tới một bản ghi:

```ts
const ordersById = new Map<string, Order>();

function addOrder(order: Order): void {
  if (ordersById.has(order.orderId)) {
    throw new Error("orderId đã tồn tại");
  }
  ordersById.set(order.orderId, order);
}
```

Chỉ mục này phù hợp với định danh duy nhất. Điều kiện duy nhất cần được kiểm tra trước khi ghi. Trong hệ thống có nhiều tiến trình hoặc giao dịch đồng thời, kiểm tra trong một Map cục bộ không thay thế ràng buộc duy nhất ở nơi lưu trữ có thẩm quyền.

### 4.2. Chỉ mục một-nhiều (*one-to-many index*)

Một khóa có thể trỏ đến nhiều bản ghi:

```ts
const lineIdsByOrder =
  new Map<string, Set<string>>();

function addToIndex(
  index: Map<string, Set<string>>,
  key: string,
  id: string
): void {
  let bucket = index.get(key);

  if (bucket === undefined) {
    bucket = new Set<string>();
    index.set(key, bucket);
  }

  bucket.add(id);
}
```

Ví dụ `orderId → Set<lineId>`. Dùng Set để không vô tình lưu trùng cùng một ID trong bucket. Nếu thứ tự phần tử có ý nghĩa nghiệp vụ, Set có thể chưa đủ; cần cấu trúc giữ thứ tự hoặc lưu thứ tự riêng.

### 4.3. Chỉ mục đảo (*inverted index*)

Một giá trị có thể xuất hiện trong nhiều tài liệu hoặc bản ghi. Chỉ mục đảo ánh xạ từ giá trị/thuật ngữ về các ID chứa nó.

Ví dụ tìm tài liệu theo tag:

```ts
const documentIdsByTag =
  new Map<string, Set<string>>();

addToIndex(documentIdsByTag, "dop", "DOC-01");
addToIndex(documentIdsByTag, "typescript", "DOC-01");
addToIndex(documentIdsByTag, "dop", "DOC-02");
```

Tra cứu `dop` trả các tài liệu có tag đó. Chỉ mục đảo thường xuất hiện trong tìm kiếm văn bản, hệ thống tag và phân tích dữ liệu.

### 4.4. Chỉ mục theo khoảng (*range index*)

Nếu cần truy vấn như “giá từ 10.000 đến 50.000” hoặc “sự kiện trong khoảng thời gian”, một cấu trúc chỉ hỗ trợ tra cứu bằng khóa chính xác có thể không đủ.

Các lựa chọn thường gặp:

- B-tree hoặc B+ tree trong cơ sở dữ liệu để tìm chính xác và theo khoảng.
- Mảng đã sắp xếp để tìm nhị phân khi dữ liệu ít thay đổi.
- Cấu trúc cây cân bằng hoặc chỉ mục chuyên dụng.
- Phân vùng theo thời gian kết hợp chỉ mục trong từng phân vùng.

Với mảng đã sắp xếp, tìm điểm bắt đầu có thể dùng tìm nhị phân `O(log N)`, nhưng chèn một phần tử vào giữa mảng thường cần dời nhiều phần tử `O(N)`. Vì vậy, cấu trúc phù hợp phụ thuộc tỷ lệ đọc/ghi.

### 4.5. Chỉ mục kết hợp (*composite index*)

Một truy vấn có thể cần nhiều trường:

- `orderId` và `sku`.
- `customerId` và `createdAt`.
- `status` và `updatedAt`.

Chỉ mục kết hợp tổ chức theo nhiều khóa. Ví dụ cấu trúc Map lồng nhau:

```ts
const lineIdsByOrderAndSku =
  new Map<string, Map<string, Set<string>>>();

function addOrderSkuIndex(
  orderId: string,
  sku: string,
  lineId: string
): void {
  let bySku = lineIdsByOrderAndSku.get(orderId);

  if (bySku === undefined) {
    bySku = new Map<string, Set<string>>();
    lineIdsByOrderAndSku.set(orderId, bySku);
  }

  addToIndex(bySku, sku, lineId);
}
```

Cách lồng nhau tránh tạo khóa ghép bằng cách nối chuỗi tùy tiện. Nếu dùng `orderId + ":" + sku`, cần quy tắc escape/encode vì chính khóa có thể chứa dấu phân cách; nếu không, hai cặp khác nhau có thể tạo cùng chuỗi.

Thứ tự trường trong chỉ mục cũng quan trọng. Trong B-tree, chỉ mục ghép theo `(customerId, createdAt)` thường hỗ trợ tốt truy vấn theo `customerId` và khoảng `createdAt` trong nhóm khách hàng đó; nó không nhất thiết hỗ trợ hiệu quả truy vấn chỉ theo `createdAt`. Hãy chọn thứ tự từ điều kiện lọc phổ biến và tính chất truy vấn.

### 4.6. Chỉ mục chuyên biệt

Một số loại dữ liệu có mẫu truy cập đặc thù:

| Loại chỉ mục | Mẫu truy vấn | Ví dụ |
| --- | --- | --- |
| Hash | So khớp khóa chính xác | Tìm theo ID |
| B-tree/B+ tree | So khớp và khoảng có thứ tự | Thời gian, giá, số thứ tự |
| Inverted | Giá trị → tập tài liệu/bản ghi | Tìm theo tag hoặc từ khóa |
| Bitmap | Tập điều kiện có miền giá trị nhỏ | Trạng thái, nhóm phân loại |
| Spatial | Vùng, điểm, giao nhau không gian | Tọa độ, vùng bản đồ |
| Full-text | Từ khóa, token, độ liên quan | Tìm kiếm nội dung |

Tên gọi và chi tiết triển khai phụ thuộc hệ quản trị dữ liệu. Không nên tự triển khai B-tree, bitmap hoặc spatial index nếu một hệ thống lưu trữ đã cung cấp cơ chế phù hợp và được kiểm chứng.

## 5. Chọn khóa chỉ mục: duy nhất, ổn định và chuẩn hóa

Khóa chỉ mục nên có những đặc tính phù hợp với truy vấn:

- **Có ý nghĩa ổn định:** tránh dùng trường thường xuyên thay đổi nếu không cần thiết.
- **Có thể chuẩn hóa nhất quán:** cùng một giá trị phải tạo cùng khóa ở lúc ghi và lúc truy vấn.
- **Phân biệt được đối tượng cần tìm:** nếu truy vấn cần duy nhất nhưng khóa có trùng, cần chỉ mục một-nhiều hoặc khóa ghép.
- **Có giới hạn hợp lý:** khóa quá dài làm tăng bộ nhớ và chi phí so sánh.
- **Không làm lộ thông tin:** khóa nhạy cảm không nên xuất hiện tùy tiện trong log hoặc telemetry.

### 5.1. Chuẩn hóa khóa phải đối xứng

Giả sử SKU không phân biệt chữ hoa/thường. Nếu lúc ghi index dùng `"sp-01"` nhưng lúc truy vấn dùng `"SP-01"`, tra cứu có thể thất bại nếu không chuẩn hóa nhất quán.

```ts
function normalizeSku(value: string): string {
  return value.trim().toUpperCase();
}

function indexSku(
  index: Map<string, Set<string>>,
  sku: string,
  lineId: string
): void {
  addToIndex(index, normalizeSku(sku), lineId);
}

function findSku(
  index: ReadonlyMap<string, Set<string>>,
  sku: string
): ReadonlySet<string> {
  return index.get(normalizeSku(sku)) ?? new Set();
}
```

Chuẩn hóa là quy tắc nghiệp vụ. Không được tự chuyển chữ hoa/thường, bỏ dấu hoặc cắt khoảng trắng nếu hợp đồng không cho phép. Với định danh quốc tế, quy tắc Unicode/case folding cần được chọn rõ.

### 5.2. Khóa ghép không nên nối chuỗi tùy tiện

Ví dụ:

```ts
const key = orderId + ":" + sku;
```

Nếu `orderId` hoặc `sku` có thể chứa dấu `:`, cách nối trên có thể gây va chạm giữa các cặp khác nhau. Có thể:

- Dùng Map lồng nhau như mục 4.5.
- Mã hóa từng thành phần bằng định dạng có escape và phiên bản rõ.
- Dùng tuple/kiểu khóa có so sánh phù hợp trong cấu trúc dữ liệu tự xây.
- Dùng khóa tổng hợp do hệ quản trị dữ liệu hỗ trợ.

Một hash của nhiều trường cũng cần xử lý va chạm: hash không mặc nhiên là định danh duy nhất.

## 6. Ví dụ hoàn chỉnh: xây chỉ mục cho dòng hàng

Ta quản lý một tập dòng hàng với dữ liệu nguồn theo ID và hai chỉ mục phụ:

- `linesById`: `lineId → OrderLine`.
- `lineIdsByOrder`: `orderId → Set<lineId>`.
- `lineIdsBySku`: `sku → Set<lineId>`.

### 6.1. Kiểu dữ liệu và bộ lưu trữ

```ts
type OrderLine = Readonly<{
  lineId: string;
  orderId: string;
  sku: string;
  quantity: number;
}>;

type LineStore = {
  linesById: Map<string, OrderLine>;
  lineIdsByOrder: Map<string, Set<string>>;
  lineIdsBySku: Map<string, Set<string>>;
};

function createLineStore(): LineStore {
  return {
    linesById: new Map(),
    lineIdsByOrder: new Map(),
    lineIdsBySku: new Map()
  };
}
```

Trong ví dụ này, `linesById` là dữ liệu tra cứu chính trong bộ nhớ; hai Map còn lại là chỉ mục phụ. Trong hệ thống thực tế, nguồn sự thật có thể nằm ở cơ sở dữ liệu, còn các Map chỉ là cache/index trong một tiến trình.

### 6.2. Hàm thêm ID vào bucket

```ts
function addId(
  index: Map<string, Set<string>>,
  key: string,
  id: string
): void {
  let ids = index.get(key);

  if (ids === undefined) {
    ids = new Set<string>();
    index.set(key, ids);
  }

  ids.add(id);
}

function removeId(
  index: Map<string, Set<string>>,
  key: string,
  id: string
): void {
  const ids = index.get(key);
  if (ids === undefined) return;

  ids.delete(id);

  if (ids.size === 0) {
    index.delete(key);
  }
}
```

Xóa bucket rỗng giúp không giữ các khóa đã hết phần tử, giảm bộ nhớ và làm trạng thái chỉ mục dễ quan sát hơn.

### 6.3. Thêm một dòng hàng

```ts
function insertLine(
  store: LineStore,
  line: OrderLine
): void {
  if (store.linesById.has(line.lineId)) {
    throw new Error("lineId đã tồn tại");
  }

  // Giả định line đã qua validation:
  // các chuỗi không rỗng và quantity là số nguyên dương.
  store.linesById.set(line.lineId, line);
  addId(store.lineIdsByOrder, line.orderId, line.lineId);
  addId(store.lineIdsBySku, normalizeSku(line.sku), line.lineId);
}
```

Một thao tác thêm phải cập nhật cả nguồn và các chỉ mục liên quan. Nếu chỉ ghi `linesById` mà quên `lineIdsBySku`, truy vấn theo SKU sẽ trả kết quả cũ.

Trong ứng dụng thực tế, hãy đóng gói thao tác này trong một API duy nhất; không để module khác tự sửa từng Map. Nếu cập nhật có thể thất bại giữa chừng hoặc có nhiều writer, cần cơ chế transaction/đồng bộ thích hợp.

### 6.4. Truy vấn qua chỉ mục

```ts
function findLinesBySku(
  store: LineStore,
  sku: string
): OrderLine[] {
  const ids =
    store.lineIdsBySku.get(normalizeSku(sku));

  if (ids === undefined) return [];

  const result: OrderLine[] = [];
  for (const id of ids) {
    const line = store.linesById.get(id);
    if (line !== undefined) {
      result.push(line);
    }
  }
  return result;
}

function findLinesByOrder(
  store: LineStore,
  orderId: string
): OrderLine[] {
  const ids = store.lineIdsByOrder.get(orderId);
  if (ids === undefined) return [];

  const result: OrderLine[] = [];
  for (const id of ids) {
    const line = store.linesById.get(id);
    if (line !== undefined) {
      result.push(line);
    }
  }
  return result;
}
```

Nếu một SKU có `k` dòng hàng, truy vấn cần duyệt khoảng `k` ID trong bucket và tra từng bản ghi. Chi phí kỳ vọng phụ thuộc triển khai Map/Set và số kết quả; về mặt thuật toán, công việc tối thiểu cũng phải tỷ lệ với số kết quả cần trả.

Không nên mô tả truy vấn này đơn giản là `O(1)` vì chỉ thao tác lấy bucket có thể gần hằng số kỳ vọng; việc lấy `k` bản ghi và tạo mảng kết quả vẫn cần công việc theo `k`.

### 6.5. Xóa dòng hàng và duy trì mọi chỉ mục

```ts
function deleteLine(
  store: LineStore,
  lineId: string
): boolean {
  const line = store.linesById.get(lineId);
  if (line === undefined) return false;

  store.linesById.delete(lineId);
  removeId(store.lineIdsByOrder, line.orderId, lineId);
  removeId(
    store.lineIdsBySku,
    normalizeSku(line.sku),
    lineId
  );

  return true;
}
```

Phải đọc bản ghi nguồn trước khi xóa để biết khóa cũ cần gỡ khỏi từng chỉ mục. Nếu xóa nguồn trước rồi không còn biết `orderId` hoặc `sku`, việc dọn chỉ mục sẽ khó hơn.

### 6.6. Cập nhật khi khóa thay đổi

Nếu dòng hàng chuyển từ SKU `SP-01` sang `SP-02`, cần xóa ID khỏi bucket cũ rồi thêm vào bucket mới. Cập nhật `quantity` mà không đổi SKU/orderId thì không cần thay đổi hai chỉ mục này.

```ts
function updateLine(
  store: LineStore,
  next: OrderLine
): void {
  const previous = store.linesById.get(next.lineId);

  if (previous === undefined) {
    throw new Error("Không tìm thấy dòng hàng để cập nhật");
  }

  // Gỡ những khóa cũ chỉ mục đang dùng.
  if (previous.orderId !== next.orderId) {
    removeId(
      store.lineIdsByOrder,
      previous.orderId,
      previous.lineId
    );
  }

  if (normalizeSku(previous.sku) !== normalizeSku(next.sku)) {
    removeId(
      store.lineIdsBySku,
      normalizeSku(previous.sku),
      previous.lineId
    );
  }

  store.linesById.set(next.lineId, next);

  // Thêm khóa mới; Set.add không tạo ID trùng.
  addId(store.lineIdsByOrder, next.orderId, next.lineId);
  addId(
    store.lineIdsBySku,
    normalizeSku(next.sku),
    next.lineId
  );
}
```

Ví dụ giả định cập nhật chạy trong một tiến trình và các thao tác Map/Set đồng bộ. Trong môi trường nhiều tiến trình, nhiều worker hoặc lưu trữ bền vững, cần giao dịch và cơ chế nhất quán tương ứng. Không nên xem ba thao tác Map độc lập là một transaction tự động.

## 7. Bất biến giữa dữ liệu nguồn và chỉ mục

Một chỉ mục đúng phải phản ánh chính xác dữ liệu nguồn theo quy tắc khóa đã định.

Với ví dụ dòng hàng, các bất biến gồm:

1. Mỗi `lineId` xuất hiện tối đa một lần trong `linesById`.
2. Với mọi dòng `line` trong `linesById`, ID của nó phải có trong bucket `normalizeSku(line.sku)`.
3. Với mọi dòng, ID phải có trong bucket `line.orderId`.
4. Không có ID trong bucket SKU/order mà không tồn tại trong `linesById`.
5. Khi bucket rỗng, khóa tương ứng được xóa khỏi Map.
6. Mọi thao tác thay đổi khóa nguồn phải cập nhật đầy đủ các chỉ mục phụ.

### 7.1. Hàm kiểm tra tính nhất quán

```ts
function assertIndexConsistency(store: LineStore): void {
  for (const [lineId, line] of store.linesById) {
    if (
      !store.lineIdsByOrder.get(line.orderId)?.has(lineId)
    ) {
      throw new Error("Thiếu index order cho " + lineId);
    }

    if (
      !store.lineIdsBySku
        .get(normalizeSku(line.sku))
        ?.has(lineId)
    ) {
      throw new Error("Thiếu index SKU cho " + lineId);
    }
  }

  for (const ids of store.lineIdsByOrder.values()) {
    for (const id of ids) {
      if (!store.linesById.has(id)) {
        throw new Error("Index order chứa ID mồ côi: " + id);
      }
    }
  }

  for (const ids of store.lineIdsBySku.values()) {
    for (const id of ids) {
      if (!store.linesById.has(id)) {
        throw new Error("Index SKU chứa ID mồ côi: " + id);
      }
    }
  }
}
```

Đây là phép kiểm tra toàn bộ, có thể tốn thời gian tuyến tính theo tổng số bản ghi và số liên kết trong các chỉ mục. Nó hữu ích trong test, debug, kiểm tra sau migration hoặc đối soát định kỳ; không nhất thiết chạy sau mỗi lần tra cứu ở production.

### 7.2. Xây lại chỉ mục từ nguồn sự thật

Nếu chỉ mục là dữ liệu dẫn xuất, ta có thể xây lại từ dữ liệu nguồn:

```ts
function rebuildIndexes(
  lines: readonly OrderLine[]
): LineStore {
  const store = createLineStore();

  for (const line of lines) {
    insertLine(store, line);
  }

  assertIndexConsistency(store);
  return store;
}
```

Khả năng xây lại là một lợi thế quan trọng: nếu index bị lỗi hoặc cần đổi cách chuẩn hóa, ta có thể tái tạo từ nguồn có thẩm quyền. Nhưng cần tính thời gian, bộ nhớ, tải lên nguồn và cách chuyển từ index cũ sang index mới an toàn.

### 7.3. Không để người gọi sửa Map nội bộ

Nếu trả trực tiếp `store.lineIdsBySku` cho module khác, module đó có thể xóa ID hoặc thêm ID giả. Khi đó, bất biến không còn được bảo vệ.

Có thể đóng gói store trong class/module và chỉ cung cấp các thao tác có kiểm soát:

```ts
class OrderLineIndex {
  private readonly store = createLineStore();

  add(line: OrderLine): void {
    insertLine(this.store, line);
  }

  remove(lineId: string): boolean {
    return deleteLine(this.store, lineId);
  }

  bySku(sku: string): OrderLine[] {
    return findLinesBySku(this.store, sku);
  }

  byOrder(orderId: string): OrderLine[] {
    return findLinesByOrder(this.store, orderId);
  }
}
```

Đây là một cách đóng gói ownership. Tuy nhiên, `private` trong TypeScript chủ yếu là kiểm tra ở mức kiểu (trừ khi dùng cơ chế runtime như `#private`); và `OrderLine` readonly không đóng băng object thật. Cần cân nhắc bản sao/snapshot hoặc cơ chế bất biến phù hợp với yêu cầu chia sẻ.

## 8. Chỉ mục phụ là dữ liệu dẫn xuất

Một chỉ mục phụ thường được tính từ các trường trong dữ liệu nguồn. Ví dụ:

```text
Nguồn:
  lineId → {orderId, sku, quantity}

Chỉ mục:
  orderId → Set<lineId>
  normalizedSku → Set<lineId>
```

Nếu nguồn thay đổi mà chỉ mục không đổi, ta có **chỉ mục lỗi thời** (*stale index*). Nếu chỉ mục trỏ tới ID đã xóa, ta có tham chiếu mồ côi. Nếu thiếu ID trong bucket, truy vấn có thể bỏ sót bản ghi.

### 8.1. Nguồn sự thật phải được xác định

Một hệ thống có thể dùng:

- Cơ sở dữ liệu làm nguồn sự thật, Map trong bộ nhớ là cache.
- Event log làm nguồn sự thật, chỉ mục là projection để truy vấn.
- Một store trong tiến trình làm nguồn sự thật trong phạm vi vòng đời ứng dụng.

Không nên có hai bản ghi có thẩm quyền độc lập cho cùng một thuộc tính mà không có quy tắc giải quyết xung đột.

### 8.2. Tính nhất quán đồng bộ và bất đồng bộ

**Cập nhật đồng bộ:** nguồn và chỉ mục được cập nhật trong cùng thao tác/transaction trước khi kết quả được công bố. Truy vấn sau thao tác thấy trạng thái mới.

**Cập nhật bất đồng bộ:** sự kiện được phát ra rồi consumer cập nhật chỉ mục sau. Có thể có một khoảng thời gian chỉ mục chưa phản ánh dữ liệu mới (*eventual consistency*).

Khi chọn bất đồng bộ, cần định nghĩa:

- Độ trễ chấp nhận được.
- Cách phát hiện và xử lý sự kiện mất/trùng/lệch thứ tự.
- Cơ chế retry và dead-letter.
- Cách xây lại hoặc đối soát chỉ mục.
- Cách trả lời người dùng khi index chưa cập nhật kịp.

### 8.3. Cập nhật nhiều cấu trúc cần tính nguyên tử

Một lần đổi SKU cần cập nhật ít nhất nguồn, index SKU cũ và index SKU mới. Nếu lỗi xảy ra giữa các bước, trạng thái có thể không nhất quán.

Trong cơ sở dữ liệu, transaction có thể bảo đảm các thay đổi cùng commit hoặc rollback. Trong bộ nhớ, có thể chuẩn bị trạng thái mới rồi thay snapshot, hoặc đóng gói thao tác đồng bộ và có bước phục hồi. Với hệ thống phân tán, thường cần mô hình sự kiện, outbox/inbox, idempotency và đối soát thay vì giả định một transaction xuyên mọi dịch vụ.

## 9. Chỉ mục ghép và truy vấn nhiều điều kiện

Giả sử truy vấn thường gặp là: “lấy các dòng của đơn `C-102` có SKU `SP-01`”. Có thể:

1. Dùng chỉ mục `orderId → Set<lineId>` rồi lọc từng dòng theo SKU.
2. Dùng chỉ mục ghép `(orderId, sku) → Set<lineId>`.
3. Nếu danh sách mỗi đơn rất nhỏ, quét trong nhóm đơn có thể đơn giản và đủ nhanh.

Chọn theo phân bố dữ liệu và tần suất truy vấn. Nếu mỗi đơn chỉ có 3 dòng, index ghép có thể không đáng chi phí duy trì. Nếu mỗi đơn có hàng chục nghìn dòng và truy vấn theo cặp xuất hiện liên tục, index ghép có thể hữu ích.

### 9.1. Tối ưu thứ tự điều kiện

Nếu có hai chỉ mục độc lập, hệ thống có thể lấy hai tập ID rồi giao chúng:

```ts
function intersectIds(
  left: ReadonlySet<string>,
  right: ReadonlySet<string>
): Set<string> {
  const result = new Set<string>();
  const [smaller, larger] =
    left.size <= right.size ? [left, right] : [right, left];

  for (const id of smaller) {
    if (larger.has(id)) result.add(id);
  }

  return result;
}
```

Duyệt tập nhỏ hơn giúp giảm số lần kiểm tra. Tuy nhiên, nếu tập giao được dùng thường xuyên, index ghép có thể tiết kiệm việc tính giao lặp lại; đổi lại nó tăng chi phí cập nhật và bộ nhớ.

### 9.2. Chỉ mục ghép trong cơ sở dữ liệu có thứ tự

Với B-tree ghép theo `(status, createdAt)`, truy vấn lọc `status` rồi khoảng `createdAt` thường phù hợp. Truy vấn chỉ theo `createdAt` có thể không dùng hiệu quả chỉ mục này vì trường đầu tiên không được cố định.

Quy tắc “leftmost prefix” là một khái niệm quan trọng với nhiều chỉ mục B-tree ghép: thứ tự cột quyết định các prefix truy vấn được hỗ trợ. Chi tiết chính xác phụ thuộc hệ quản trị và kế hoạch truy vấn; hãy kiểm tra bằng công cụ explain/query plan thay vì suy đoán.

## 10. Cardinality, selectivity và khóa nóng

Không phải mọi khóa đều có cùng số bản ghi.

- `sku=SP-01` có thể xuất hiện trong 40% dòng hàng.
- `sku=SP-99` có thể chỉ xuất hiện một lần.
- `status=pending` có thể chiếm 90% đơn hàng.
- `customerId` có thể phân bố rất lệch.

**Cardinality** là số giá trị phân biệt của khóa/thuộc tính. **Selectivity** mô tả mức độ lọc hẹp của điều kiện truy vấn (tỷ lệ bản ghi được chọn hoặc tính chọn lọc tùy cách định nghĩa). Trong thực tế, một khóa chọn lọc thấp thường trả về nhiều bản ghi; cần dùng thuật ngữ nhất quán trong báo cáo.

### 10.1. Phân bố lệch làm thay đổi lợi ích chỉ mục

Một chỉ mục có thể hoạt động tốt với khóa hiếm nhưng trả gần như toàn bộ dữ liệu với khóa phổ biến. Nếu truy vấn `status=pending` trả 90% bảng, quét tuần tự có thể nhanh hơn việc đi qua index rồi quay lại đọc gần như mọi bản ghi.

Đừng đánh giá index bằng một khóa thuận tiện. Hãy benchmark:

- Khóa hiếm.
- Khóa trung bình.
- Khóa phổ biến.
- Phân bố lệch theo khách hàng/thiết bị/tenant.
- Trường hợp khóa nóng bị nhiều yêu cầu đồng thời.

### 10.2. Khóa nóng và tranh chấp cập nhật

Trong hệ thống song song, một bucket lớn hoặc một khóa thường xuyên được cập nhật có thể trở thành điểm nóng. Các worker có thể tranh chấp khóa, cache line hoặc hàng đợi cập nhật.

Giải pháp tùy workload:

- Phân vùng dữ liệu theo tenant hoặc khóa.
- Dùng bộ đếm cục bộ rồi gộp theo lô.
- Shard bucket khi một khóa quá nóng.
- Chuyển sang xử lý append-only rồi tổng hợp.
- Chấp nhận một số cập nhật bất đồng bộ nếu hợp đồng cho phép.

Không chia shard tùy tiện nếu việc gộp kết quả hoặc duy trì thứ tự trở nên phức tạp hơn lợi ích đạt được.

## 11. Chỉ mục trong cơ sở dữ liệu và chỉ mục trong bộ nhớ

Khái niệm index giống nhau ở mức mục tiêu, nhưng cách vận hành khác.

| Khía cạnh | Index trong bộ nhớ ứng dụng | Index trong cơ sở dữ liệu |
| --- | --- | --- |
| Phạm vi | Thường một tiến trình hoặc một worker | Được quản lý bởi hệ lưu trữ |
| Vòng đời | Có thể mất khi tiến trình khởi động lại | Thường bền vững theo database |
| Nhất quán | Ứng dụng phải tự duy trì với dữ liệu nguồn | Database có cơ chế transaction/index maintenance |
| Chi phí bộ nhớ | Dùng heap/RAM của ứng dụng | Dùng bộ nhớ/cache và dung lượng lưu trữ database |
| Truy vấn | Mã ứng dụng quyết định cách kết hợp | Optimizer chọn kế hoạch truy vấn |
| Phân tán | Cần tự đồng bộ giữa tiến trình | Có thể có replication/partitioning tùy hệ |
| Thích hợp | Cache, tra cứu nóng, dữ liệu nhỏ/vừa, projection | Dữ liệu bền vững, truy vấn đa dạng, ràng buộc toàn vẹn |

Tạo một Map trong mỗi worker không tự tạo ra một index dùng chung toàn hệ thống. Nếu các worker nhận dữ liệu ở thời điểm khác nhau, chúng có thể trả kết quả khác nhau. Cần cơ chế cập nhật/đồng bộ hoặc nguồn truy vấn có thẩm quyền.

### 11.1. Không phải index nào cũng nên tạo ở ứng dụng

Nếu database đã hỗ trợ index B-tree, unique constraint, full-text hoặc spatial index, thường nên xem xét cơ chế gốc trước khi xây lại trong RAM. Index ứng dụng có thể hợp lý để phục vụ cache nóng hoặc projection chuyên biệt, nhưng phải có quy trình invalidation, rebuild và quan sát.

## 12. Chi phí của chỉ mục

Một index không miễn phí. Các khoản chi phí chính:

1. **Bộ nhớ:** khóa, bucket, ID, node và metadata.
2. **Ghi thêm:** một thay đổi dữ liệu có thể phải cập nhật nhiều index.
3. **Cấp phát:** tạo Set/Map/bucket mới và giải phóng bucket rỗng.
4. **Độ phức tạp:** cần giữ nhiều cấu trúc đồng bộ.
5. **Khởi tạo:** đọc dữ liệu nguồn và xây lại index.
6. **Độ trễ:** nếu index bất đồng bộ, truy vấn có thể cũ.
7. **Vận hành:** giám sát kích thước, độ lệch, rebuild và đối soát.

### 12.1. Ước lượng bộ nhớ thô

Một chỉ mục một-nhiều có thể lưu một khóa cho mỗi bucket và một ID cho mỗi quan hệ. Nếu có 1 triệu dòng, mỗi dòng xuất hiện trong một index SKU và một index order, số liên kết có thể xấp xỉ 2 triệu, cộng thêm overhead Map/Set, string và object của runtime.

Không thể tính chính xác bộ nhớ JavaScript chỉ bằng số byte ký tự của khóa; engine có metadata và cách biểu diễn riêng. Hãy đo heap/RSS trong môi trường thực và tính cả lúc nguồn lẫn index cùng tồn tại.

### 12.2. Khi nào scan tốt hơn index?

Quét tuần tự thường có lợi khi:

- Tập dữ liệu nhỏ.
- Cần xử lý phần lớn hoặc toàn bộ bản ghi.
- Truy vấn chỉ chạy hiếm.
- Dữ liệu thay đổi rất thường xuyên khiến index khó duy trì.
- Bộ nhớ bổ sung bị giới hạn.
- Dữ liệu đã bố trí liên tục và phép tính có thể vector hóa.

Ví dụ, tính tổng số lượng của tất cả dòng trong một batch thường phù hợp với một vòng lặp tuyến tính hơn là xây index rồi truy vấn từng dòng.

**Index tối ưu cho một mẫu truy cập, không tối ưu cho mọi mẫu truy cập.**

## 13. Kết hợp chỉ mục với bố trí dữ liệu theo hướng DOP

Một hệ thống có thể dùng Map để tìm ID và mảng liên tục để xử lý hàng loạt. Hai cách tổ chức không loại trừ nhau.

### 13.1. Map ID → vị trí trong mảng

Ví dụ kho dữ liệu có mảng dòng hàng và Map tra vị trí:

```ts
type CompactLine = Readonly<{
  lineId: string;
  skuId: number;
  quantity: number;
}>;

const lines: CompactLine[] = [
  { lineId: "L-01", skuId: 10, quantity: 2 },
  { lineId: "L-02", skuId: 20, quantity: 1 }
];

const positionById = new Map<string, number>();

for (let i = 0; i < lines.length; i++) {
  positionById.set(lines[i].lineId, i);
}

function findLine(
  id: string
): CompactLine | undefined {
  const position = positionById.get(id);
  return position === undefined ? undefined : lines[position];
}
```

Cách này tách định danh khỏi vị trí. Nhưng nếu xóa phần tử bằng cách dồn mảng, vị trí các phần tử sau có thể thay đổi và index phải được cập nhật. Có thể dùng tombstone, swap-remove kèm sửa index, hoặc cấu trúc lưu trữ khác tùy yêu cầu thứ tự.

### 13.2. Swap-remove và cập nhật index

Nếu thứ tự không quan trọng, xóa phần tử bằng cách đưa phần tử cuối vào vị trí bị xóa có thể tránh dời toàn bộ phần tử:

```ts
function removeById(
  values: CompactLine[],
  indexById: Map<string, number>,
  id: string
): boolean {
  const position = indexById.get(id);
  if (position === undefined) return false;

  const lastIndex = values.length - 1;
  const last = values[lastIndex];

  values.pop();
  indexById.delete(id);

  if (position !== lastIndex) {
    values[position] = last;
    indexById.set(last.lineId, position);
  }

  return true;
}
```

Độ phức tạp xóa có thể gần hằng số kỳ vọng khi tra Map, nhưng thứ tự bị thay đổi. Nếu thứ tự nghiệp vụ quan trọng, không dùng cách này nếu không có trường thứ tự riêng hoặc quy tắc khôi phục thứ tự.

### 13.3. SoA cho quét, Map cho tra cứu

Với workload vừa tra cứu theo ID vừa quét số lượng:

- Map có thể ánh xạ ID → chỉ số.
- Typed arrays chứa các trường số liên tục.
- Mảng chuỗi hoặc bảng định danh quản lý ID.
- Một thao tác xóa/sắp xếp phải cập nhật tất cả biểu diễn liên quan.

Đây là mô hình kết hợp index và SoA. Nó có thể hữu ích khi có nhiều lượt tính toán trên tập lớn, nhưng làm tăng số bất biến cần duy trì. Phải có API đóng gói thay đổi và test đối soát giữa Map với các cột.

## 14. Chỉ mục và ECS

Trong Entity–Component–System:

- Entity là định danh.
- Component chứa dữ liệu có kiểu như Position, Velocity, Health.
- System truy vấn các entity có một tập component phù hợp.

Một số ECS duy trì index hoặc archetype table để tìm nhanh nhóm entity theo tập component. Ví dụ một system cần entity có cả Position và Velocity; cấu trúc lưu trữ có thể tổ chức các entity cùng archetype cạnh nhau để duyệt hiệu quả.

Chỉ mục component giúp truy vấn, nhưng cũng phải cập nhật khi entity thêm/bớt component hoặc chuyển archetype. Một truy vấn thường xuyên có thể đáng để tổ chức chuyên biệt; một truy vấn hiếm có thể chấp nhận quét hoặc lọc đơn giản.

Hãy đo riêng:

- Chi phí tìm nhóm entity phù hợp.
- Chi phí duyệt và cập nhật component.
- Chi phí thêm/bớt component.
- Chi phí di chuyển entity giữa archetype.
- Bộ nhớ và độ trễ khi số lượng entity biến động.

Không phải mọi ứng dụng có quan hệ dữ liệu đều cần ECS. ECS phù hợp với workload có nhiều entity và system xử lý theo nhóm component; một hệ thống CRUD nghiệp vụ thông thường có thể dùng mô hình quan hệ/đối tượng đơn giản hơn.

## 15. Xử lý theo lô và cập nhật chỉ mục

Khi nhận hàng nghìn bản ghi mới, có thể cập nhật index từng phần tử hoặc gom thao tác:

- Kiểm tra tất cả bản ghi và khóa trùng.
- Gom các cặp khóa–ID theo bucket.
- Cập nhật dữ liệu nguồn và index trong một giao dịch hoặc một bước commit có kiểm soát.
- Đối soát số lượng và bất biến sau khi hoàn thành.
- Công bố trạng thái mới cho truy vấn.

Xử lý theo lô có thể giảm overhead điều phối và cho phép sắp xếp/nhóm các cập nhật trước khi áp dụng. Nhưng nếu batch quá lớn, bộ nhớ tạm và độ trễ tăng; nếu chấp nhận một phần, phải giữ chỉ số, lỗi và idempotency.

### 15.1. Ví dụ nhóm ID theo khóa trước khi ghi index

```ts
type PendingLine = Readonly<{
  lineId: string;
  sku: string;
}>;

function groupLineIdsBySku(
  lines: readonly PendingLine[]
): Map<string, Set<string>> {
  const grouped = new Map<string, Set<string>>();

  for (const line of lines) {
    addId(grouped, normalizeSku(line.sku), line.lineId);
  }

  return grouped;
}
```

Đây là index tạm được xây từ batch. Trước khi hợp nhất vào store chính, cần kiểm tra:

- ID có trùng với dữ liệu hiện tại không?
- Khóa có được chuẩn hóa giống index đang dùng không?
- Batch có chứa ID lặp ở hai bucket không?
- Các quan hệ tham chiếu có hợp lệ không?
- Nếu commit thất bại, index tạm được bỏ hay có thể thử lại an toàn?

## 16. Chọn cấu trúc theo mẫu truy vấn

| Mẫu truy cập | Cấu trúc có thể cân nhắc | Lưu ý |
| --- | --- | --- |
| Tìm một thực thể theo ID duy nhất | Map/hash index | Kiểm tra uniqueness và missing |
| Tìm nhiều bản ghi theo một khóa | Map → Set/List of IDs | Chi phí phụ thuộc kích thước bucket |
| Tìm theo nhiều khóa chính xác | Map lồng nhau hoặc composite index | Tránh ghép chuỗi không an toàn |
| Tìm theo khoảng thời gian/giá | B-tree, sorted array, time partition | Thứ tự và tần suất ghi quan trọng |
| Tìm tài liệu theo từ khóa/tag | Inverted index | Cần xử lý token, chuẩn hóa và cập nhật |
| Kiểm tra thành viên của tập | Set/bitmap | Bitmap hiệu quả khi miền ID đủ nhỏ/đặc |
| Truy vấn theo vị trí không gian | Spatial index | Cần mô hình tọa độ và hệ quy chiếu rõ |
| Quét phần lớn dữ liệu để tổng hợp | Array/SoA + vòng lặp | Index có thể không giúp |
| Truy vấn entity theo component | ECS/archetype/query cache | Chi phí thêm/bớt component |
| Dữ liệu thay đổi liên tục, truy vấn ít | Scan hoặc index tối thiểu | Tránh write amplification |

Bảng chỉ gợi ý điểm bắt đầu, không phải công thức chọn tự động. Đo workload đại diện trước khi thêm cấu trúc.

## 17. Kiểm thử và đối soát chỉ mục

Một index có thể trả kết quả đúng trong test nhỏ nhưng sai sau nhiều lần cập nhật. Vì vậy, kiểm thử cần bao gồm **chuỗi thao tác**, không chỉ xây một lần rồi truy vấn.

### 17.1. Các ca cần kiểm tra

| Ca | Thao tác | Bất biến cần xác nhận |
| --- | --- | --- |
| Thêm mới | Thêm ID chưa có | Có trong nguồn và tất cả bucket |
| Trùng ID | Thêm ID đã tồn tại | Từ chối, không ghi đè âm thầm |
| Tra cứu khóa có kết quả | Query SKU/order | Trả đúng tập ID |
| Tra cứu khóa không có | Query khóa lạ | Trả danh sách rỗng |
| Sửa trường không là khóa | Đổi quantity | Index không đổi, nguồn được cập nhật |
| Sửa khóa | Đổi SKU/orderId | Gỡ bucket cũ và thêm bucket mới |
| Xóa ID tồn tại | Delete | Không còn trong nguồn hoặc bất kỳ bucket nào |
| Xóa ID không tồn tại | Delete | Trả false, trạng thái giữ nguyên |
| Xóa phần tử cuối bucket | Delete | Bucket rỗng được loại bỏ |
| Chuẩn hóa khóa | Ghi/query SKU khác hoa thường | Kết quả theo quy tắc chuẩn hóa |
| Batch trùng | Nhiều bản ghi có cùng ID | Xử lý theo chính sách uniqueness |
| Khởi tạo lại | Rebuild từ nguồn | Kết quả truy vấn tương đương index cũ |
| Lỗi giữa cập nhật | Giả lập lỗi commit | Không để trạng thái nửa cũ nửa mới |
| Khóa nóng | Nhiều writer/query cùng khóa | Không sai dữ liệu; đo tranh chấp và độ trễ |

### 17.2. So sánh với scan làm oracle

Trong test, có thể dùng hàm quét đơn giản làm kết quả tham chiếu:

```ts
function scanBySku(
  lines: readonly OrderLine[],
  sku: string
): OrderLine[] {
  const key = normalizeSku(sku);
  return lines.filter(
    (line) => normalizeSku(line.sku) === key
  );
}
```

Với nhiều tập dữ liệu và chuỗi thao tác sinh tự động:

1. Thực hiện thêm/sửa/xóa trên store và trên mô hình tham chiếu.
2. Truy vấn bằng index.
3. Truy vấn bằng scan.
4. So sánh tập ID (không phụ thuộc thứ tự nếu Set là cấu trúc).
5. Chạy hàm kiểm tra consistency sau các bước.

Cách này giúp phát hiện lỗi cập nhật index khó thấy hơn việc chỉ kiểm tra một ví dụ cố định.

### 17.3. Test rebuild và migration

Khi thay đổi quy tắc chuẩn hóa SKU hoặc cấu trúc index, cần:

- Xây index mới từ snapshot nguồn.
- So sánh kết quả truy vấn cũ/mới trên workload đại diện.
- Kiểm tra khóa có va chạm do chuẩn hóa mới không.
- Có kế hoạch chuyển truy vấn sang index mới.
- Giữ khả năng quay lại hoặc rebuild nếu phát hiện lỗi.
- Đo thời gian rebuild và áp lực tài nguyên.

Không nên đổi hàm chuẩn hóa rồi tiếp tục dùng index cũ; các khóa trong index có thể đã được tạo theo quy tắc trước đó.

## 18. Benchmark: chỉ mục có thực sự đáng giá?

Một thí nghiệm công bằng phải so sánh **cùng dữ liệu và cùng ngữ nghĩa**:

- Scan toàn bộ dữ liệu theo SKU.
- Tra cứu bucket từ index SKU.
- Thêm/sửa/xóa với index được duy trì.
- Xây index từ đầu.
- Truy vấn theo khóa phổ biến và hiếm.
- Truy vấn trả ít và nhiều kết quả.
- Chi phí bộ nhớ khi nguồn và index cùng tồn tại.

### 18.1. Chỉ số nên ghi

| Chỉ số | Mục đích |
| --- | --- |
| Lookup latency p50/p95/p99 | Độ trễ truy vấn |
| Throughput | Truy vấn hoặc bản ghi/giây |
| Write latency | Chi phí thêm/sửa/xóa index |
| Rebuild time | Thời gian xây lại |
| Peak memory / heap | Chi phí bộ nhớ |
| Allocation / GC | Cấp phát và gom rác |
| Index hit/miss | Mức độ truy vấn dùng index hiệu quả |
| Bucket size distribution | Phân bố kích thước nhóm và khóa nóng |
| Staleness | Độ trễ cập nhật nếu index bất đồng bộ |
| End-to-end latency | Từ cập nhật nguồn tới kết quả người dùng |

### 18.2. Bộ dữ liệu benchmark phải có phân bố thực tế

Không chỉ tạo dữ liệu có số lượng lớn. Cần có:

- Cardinality thấp và cao.
- Phân bố đều và lệch.
- Bucket rỗng, bucket nhỏ, bucket rất lớn.
- Tỷ lệ đọc/ghi khác nhau.
- Thêm, sửa khóa và xóa.
- Truy vấn trả về 1 phần tử, một nhóm nhỏ hoặc phần lớn tập.
- Nhiều tenant/partition và trường hợp khóa nóng.
- Kịch bản rebuild khi dữ liệu đang tăng.

Nếu mọi SKU xuất hiện đúng một lần, index một-nhiều có thể trông rất hiệu quả nhưng không phản ánh workload SKU phổ biến.

### 18.3. Không suy luận hiệu năng chỉ từ độ phức tạp

Map thường có tra cứu kỳ vọng gần hằng số trong nhiều runtime, nhưng chi phí hash, so sánh khóa, cấp phát bucket và cache miss vẫn tồn tại. Scan là `O(N)` nhưng có truy cập tuần tự, có thể tận dụng cache và vector hóa. Với tập nhỏ, scan đôi khi nhanh và đơn giản hơn.

Đo trên runtime, dữ liệu và phần cứng mục tiêu; tính cả chi phí index update và bộ nhớ.

## 19. Bảng quyết định: có nên tạo chỉ mục?

Trước khi thêm một index mới, hãy trả lời:

| Câu hỏi | Nếu có | Nếu không |
| --- | --- | --- |
| Truy vấn có thường xuyên và có mục tiêu rõ không? | Tiếp tục đánh giá index | Scan có thể đủ |
| Truy vấn có loại bỏ phần lớn dữ liệu không? | Index có thể hữu ích | Scan có thể cạnh tranh |
| Khóa có ổn định và chuẩn hóa được không? | Dễ duy trì | Cần thiết kế lại khóa |
| Tỷ lệ ghi có thấp hơn đọc đủ nhiều không? | Chi phí duy trì có thể chấp nhận | Cần cân nhắc write amplification |
| Có thể bảo đảm cập nhật nhất quán không? | Có thể triển khai | Rủi ro stale index |
| Bộ nhớ có ngân sách cho index không? | Tiếp tục benchmark | Scan hoặc index nhỏ hơn |
| Có thể rebuild và đối soát không? | Dễ phục hồi | Rủi ro vận hành cao |
| Đã đo lợi ích đầu cuối chưa? | Có cơ sở quyết định | Chưa nên thêm chỉ mục chỉ theo cảm tính |

Một chỉ mục chỉ đáng duy trì khi lợi ích truy vấn bù được chi phí bộ nhớ, cập nhật và vận hành trong vòng đời dữ liệu.

## 20. Bài tập thực hành

### Bài 1 — Chọn khóa và loại chỉ mục

Một hệ thống có 5 triệu đơn hàng, thường xuyên truy vấn theo `customerId`, `status` và khoảng `createdAt`. Đề xuất hai chỉ mục có thể dùng và giải thích thứ tự khóa. Nêu truy vấn nào không được hỗ trợ tốt nếu chọn thứ tự sai.

### Bài 2 — Chỉ mục một-nhiều

Viết cấu trúc TypeScript ánh xạ `categoryId` tới tập `productId`. Cần xử lý trường hợp category chưa có, thêm trùng productId và xóa phần tử cuối bucket như thế nào?

### Bài 3 — Tính nhất quán khi sửa khóa

Một dòng hàng chuyển từ `sku=A` sang `sku=B`. Liệt kê các cấu trúc cần cập nhật và bất biến phải đúng sau thao tác. Điều gì xảy ra nếu chỉ cập nhật dữ liệu nguồn?

### Bài 4 — Scan hay index?

Có 20.000 bản ghi và mỗi phút chỉ chạy một truy vấn quét 80% dữ liệu. Có nên xây index cho trường lọc không? Nêu các số đo cần thu thập trước khi quyết định.

### Bài 5 — Composite key

Vì sao `orderId + ":" + sku` có thể gây va chạm? Viết cách biểu diễn bằng Map lồng nhau hoặc quy tắc encode có thể giải mã không mơ hồ.

### Bài 6 — Đối soát index

Thiết kế một test sinh ngẫu nhiên chuỗi thao tác add/update/delete rồi so sánh kết quả index với hàm scan. Nêu seed, bất biến và dữ liệu cần lưu khi test thất bại.

### Bài 7 — Index bất đồng bộ

Một service phát event để consumer cập nhật index sau 2 giây. Giao diện truy vấn ngay sau khi ghi cần xử lý độ trễ này thế nào? Nêu lựa chọn consistency và cách quan sát.

### Bài 8 — Index trong ECS

Một system thường truy vấn entity có Position và Velocity; entity có thể thêm/bớt component trong mỗi khung hình. Đề xuất các chỉ số benchmark để so sánh archetype query với cách quét/lọc đơn giản.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Có thể thử index ghép `(customerId, createdAt)` nếu truy vấn theo khách hàng trong khoảng thời gian là phổ biến; index riêng hoặc ghép `(status, createdAt)` nếu báo cáo theo trạng thái và khoảng thời gian thường xuyên. Phải dựa trên phân bố, độ chọn lọc và query plan; index bắt đầu bằng `customerId` không nhất thiết phục vụ tốt truy vấn chỉ theo `createdAt`.

**Bài 2.** Dùng `Map<string, Set<string>>`. Khi thêm, tạo Set nếu chưa có rồi gọi `add`; khi xóa, gọi `delete` và xóa Map entry nếu Set rỗng. Nếu product đã có, Set không thêm trùng.

**Bài 3.** Gỡ lineId khỏi bucket SKU A, thêm vào bucket SKU B và cập nhật bản ghi nguồn. Sau thao tác, ID chỉ có ở bucket B và vẫn tồn tại trong index order. Nếu chỉ cập nhật nguồn, truy vấn A có thể trả dòng đã đổi và truy vấn B bỏ sót nó.

**Bài 4.** Chưa thể kết luận. Truy vấn trả 80% dữ liệu có thể hưởng lợi ít từ index; cần đo latency scan/index, write cost, memory, selectivity, tần suất và chi phí đọc bản ghi sau khi lấy ID.

**Bài 5.** Thành phần chứa dấu phân cách có thể tạo cùng chuỗi cho hai cặp khác nhau. Dùng Map lồng nhau hoặc encode mỗi thành phần với length prefix/escaping đã định nghĩa.

**Bài 6.** Sinh seed cố định các lệnh add/update/delete, duy trì mảng tham chiếu đơn giản, sau mỗi truy vấn so tập ID từ index với scan và chạy kiểm tra consistency. Khi lỗi, lưu seed, thao tác tối thiểu tái hiện, snapshot nguồn và kết quả mong đợi/thực tế.

**Bài 7.** Có thể đọc từ nguồn chính cho read-after-write, trả trạng thái “đang cập nhật”, chờ xác nhận projection hoặc chấp nhận eventual consistency nếu nghiệp vụ cho phép. Theo dõi lag, offset, lỗi consumer và số lần retry.

**Bài 8.** Đo thời gian truy vấn component, thời gian duyệt system, chi phí thêm/bớt component, di chuyển archetype, memory, allocations/GC, số entity và tỷ lệ biến động component. Dùng workload có thành phần phân bố khác nhau, không chỉ tập entity đồng nhất.

</details>

## 21. Thuật ngữ cần nhớ

- **Index / chỉ mục:** cấu trúc bổ trợ giúp tìm hoặc nhóm dữ liệu theo khóa/điều kiện.
- **Primary/unique index:** chỉ mục cho khóa định danh duy nhất theo hợp đồng.
- **Secondary index:** chỉ mục phụ được xây từ thuộc tính hoặc quan hệ khác.
- **One-to-many index:** ánh xạ một khóa tới nhiều ID.
- **Inverted index:** ánh xạ giá trị/thuật ngữ tới các bản ghi chứa giá trị đó.
- **Composite index:** chỉ mục trên nhiều trường theo một thứ tự xác định.
- **Range query:** truy vấn các giá trị nằm trong một khoảng.
- **Cardinality:** số giá trị phân biệt của khóa/thuộc tính.
- **Selectivity:** mức độ một điều kiện lọc thu hẹp tập dữ liệu; cần nêu quy ước đo.
- **Hot key:** khóa được truy cập hoặc cập nhật nhiều hơn đáng kể các khóa khác.
- **Stale index:** chỉ mục chưa phản ánh dữ liệu nguồn mới nhất.
- **Write amplification:** một thay đổi dữ liệu kéo theo nhiều thao tác ghi phụ.
- **Rebuild:** xây lại chỉ mục từ nguồn sự thật.
- **Source of truth:** nguồn dữ liệu có thẩm quyền.
- **Locality:** tính gần nhau của dữ liệu được truy cập, ảnh hưởng đến cache.
- **SoA / AoS:** bố trí theo cột / theo bản ghi.
- **ECS:** mô hình Entity–Component–System với dữ liệu component và system truy vấn.
- **Backpressure:** điều tiết tốc độ nhận dữ liệu khi consumer không theo kịp.

**Kết luận:** Chỉ mục là một biểu diễn bổ trợ phục vụ các mẫu truy cập thường xuyên. Để xây dựng đúng, cần bắt đầu từ workload, chọn khóa ổn định và chuẩn hóa nhất quán, xác định nguồn sự thật, rồi duy trì các bất biến khi thêm/sửa/xóa. Chỉ mục có thể giảm công việc đọc nhưng luôn thêm chi phí bộ nhớ, ghi và vận hành. Trong Data Oriented Programming, lựa chọn tốt là cấu trúc đáp ứng truy vấn quan trọng mà vẫn giữ hợp đồng rõ, trạng thái có chủ sở hữu và hiệu năng được kiểm chứng trên dữ liệu đại diện.
