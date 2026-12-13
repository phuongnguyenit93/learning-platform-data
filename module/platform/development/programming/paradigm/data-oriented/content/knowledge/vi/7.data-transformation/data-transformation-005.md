# Sắp xếp, loại trùng và xác định thứ tự kết quả

Trong **DATA_ORIENTED_PROGRAMMING**, một phép biến đổi dữ liệu cần có hợp đồng rõ ràng về đầu vào và đầu ra. Với tập bản ghi, câu hỏi không chỉ là **sắp xếp theo trường nào** mà còn là **hai bản ghi khi nào được xem là trùng**, **bản ghi nào được giữ lại** và **thứ tự cuối cùng có ổn định khi chạy lại hay không**. Nếu bỏ ngỏ những quy tắc này, cùng một tập dữ liệu có thể dẫn tới kết quả khác nhau tùy thứ tự truy vấn, thứ tự nhận sự kiện hoặc chi tiết của thuật toán.

Bài học thuộc chương **Biến đổi dữ liệu**. Ta sẽ thiết kế các bước sắp xếp và loại trùng thành phép biến đổi có đầu vào, đầu ra và chính sách rõ ràng; tránh sửa trạng thái của người gọi; kiểm thử tính quyết định của kết quả. Cuối bài, ta liên hệ cách tổ chức này với xử lý theo lô, bố trí bộ nhớ, tính cục bộ, ECS và SIMD để cân bằng tính dễ hiểu với hiệu năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Tách bạch ba hợp đồng: **khóa nhận diện bản ghi trùng**, **quy tắc chọn bản ghi đại diện** và **quy tắc sắp xếp kết quả**.
- Phân biệt **stable sort** (giữ thứ tự tương đối của phần tử bằng nhau theo comparator) với **kết quả độc lập thứ tự đầu vào**.
- Giải thích vì sao đảo thứ tự các phép **sort**, **distinct** và **filter** có thể đổi ý nghĩa nghiệp vụ.
- Cài đặt một pipeline TypeScript thuần, không làm thay đổi mảng đầu vào, xử lý xung đột rõ ràng và trả thứ tự kết quả có thể dự đoán.
- Thiết kế kiểm thử và cân nhắc chi phí CPU, bộ nhớ khi áp dụng cho dữ liệu lớn.

## 2. Ba câu hỏi phải trả lời trước khi viết thuật toán

Giả sử dịch vụ vận chuyển nhận nhiều bản cập nhật cho cùng một đơn. Yêu cầu màn hình là hiển thị **bản cập nhật có phiên bản lớn nhất cho mỗi đơn**, ưu tiên đơn có phiên bản cao hơn và dùng mã đơn để phân định những trường hợp bằng nhau.

| Hợp đồng | Câu hỏi thiết kế | Ví dụ |
| --- | --- | --- |
| **Nhận diện trùng** | Những bản ghi nào thuộc cùng một thực thể? | Cùng `shipmentId` là các bản cập nhật của cùng một đơn |
| **Chọn đại diện** | Trong các bản ghi cùng khóa, giữ bản nào? Xử lý hòa/xung đột ra sao? | Chọn `revision` lớn nhất; cùng mã và cùng phiên bản nhưng khác trạng thái là lỗi dữ liệu |
| **Xác định thứ tự** | Kết quả đứng trước/sau nhau theo trường nào, cách xử lý hòa? | `revision` giảm dần, rồi `shipmentId` tăng dần |

Ba hợp đồng đều cần thiết. Ví dụ chỉ viết `distinctBy(shipmentId)` vẫn chưa trả lời **giữ phiên bản đầu tiên hay cuối cùng**. Chỉ viết `sortBy(revision)` không cho biết hai đơn có cùng revision sẽ đứng theo thứ tự nào.

**Chuẩn hóa khóa** cũng thuộc hợp đồng. Hai mã `"A-01"` và `"a-01"` có phải cùng đơn không? Có bỏ khoảng trắng, chuẩn hóa Unicode hay không? Ở ví dụ bên dưới, mã đơn bắt buộc dùng chữ cái Latin **viết hoa**, chữ số và dấu gạch nối, nên khóa được so sánh **chính xác**; bộ xử lý không tự chuyển chữ thường hoặc cắt khoảng trắng. Nếu hệ thống chọn chuẩn hóa, hãy làm rõ việc đó ở biên dữ liệu trước khi dùng làm khóa.

## 3. Thứ tự toàn phần, comparator và stable sort

Một **comparator** là hàm so sánh hai giá trị, thường trả số âm khi `a` đứng trước `b`, số dương khi `a` đứng sau `b` và `0` khi hai giá trị **bằng nhau theo các tiêu chí so sánh**. Comparator đúng phải có hành vi nhất quán, chẳng hạn `compare(a, a) = 0`, quan hệ thứ tự không mâu thuẫn và không đọc trạng thái thay đổi liên tục.

Ví dụ sắp xếp theo mức ưu tiên giảm dần:

```ts
type Task = Readonly<{
  id: string;
  priority: number;
}>;

const tasks: readonly Task[] = [
  { id: "T-02", priority: 5 },
  { id: "T-01", priority: 5 },
  { id: "T-03", priority: 2 },
];

// Có tạo mảng mới trước khi gọi sort vì sort() sửa mảng nhận vào.
const result = [...tasks].sort((a, b) => {
  if (a.priority !== b.priority) {
    return a.priority > b.priority ? -1 : 1;
  }
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
});

console.log(result.map((task) => task.id));
// ["T-01", "T-02", "T-03"]
```

Comparator trên có **khóa phụ `id`**. Nếu các mã `id` khác nhau và `priority` là số nguyên hợp lệ, mọi cặp bản ghi còn phân biệt được theo một quy tắc xác định. Không cần dựa vào thứ tự phần tử đã đến trước trong mảng.

Ngược lại, nếu comparator **chỉ** so sánh `priority`, hai task có cùng mức ưu tiên nhận kết quả `0`:

- **Stable sort:** giữ nguyên thứ tự tương đối giữa các phần tử được comparator xem là bằng nhau. `Array.prototype.sort` của JavaScript được quy định ổn định từ ECMAScript 2019.
- **Kết quả quyết định:** với cùng **dãy đầu vào** và comparator thuần, kết quả được lặp lại. Tuy nhiên, stable sort không khiến các phần tử bằng nhau tự có thứ tự cố định **khi thay đổi thứ tự đầu vào**.
- **Độc lập hoán vị:** nếu yêu cầu cùng một tập bản ghi dù nhập theo thứ tự nào cũng sinh cùng một danh sách, phải có quy tắc chọn đại diện độc lập hoán vị và comparator đủ tiêu chí phân biệt các bản ghi khác nhau.

Không nên viết comparator trả `true`/`false`, trả số ngẫu nhiên hoặc dựa vào thời điểm hiện tại. Cũng không nên để `NaN` hay giá trị sai miền lọt vào các phép so sánh số: `NaN` phá vỡ trực giác về quan hệ thứ tự. Với dữ liệu từ JSON, CSV hay database, cần xác thực hình dạng và miền giá trị trước khi sắp xếp.

**Thứ tự chuỗi:** toán tử `<` trong JavaScript dùng so sánh theo đơn vị mã UTF-16, có tính xác định với cùng chuỗi. Nó phù hợp trong bài này vì mã đơn chỉ chứa ASCII. Với **tên người, văn bản tiếng Việt hoặc giao diện đa ngôn ngữ**, nên định nghĩa locale, độ nhạy dấu/hoa-thường và quy tắc nối hòa; `Intl.Collator` hỗ trợ so sánh theo ngôn ngữ nhưng cần xác định môi trường/locale nếu yêu cầu kết quả ổn định giữa các hệ thống khác nhau.

## 4. Thứ tự áp dụng phép biến đổi có thể thay đổi kết quả

**Loại trùng trước rồi sắp xếp** không tương đương với **sắp xếp trước rồi loại trùng**, khi quy tắc loại trùng là “giữ phần tử xuất hiện đầu tiên”.

```ts
const rows = [
  { id: "A", score: 5 },
  { id: "A", score: 9 },
];

function firstById<T extends { id: string }>(values: readonly T[]): T[] {
  const seen = new Set<string>();
  return values.filter((value) => {
    if (seen.has(value.id)) return false;
    seen.add(value.id);
    return true;
  });
}

const dedupThenSort = firstById(rows).sort(
  (a, b) => b.score - a.score
);
const sortThenDedup = firstById(
  [...rows].sort((a, b) => b.score - a.score)
);

console.log(dedupThenSort[0].score); // 5
console.log(sortThenDedup[0].score); // 9
```

Hai kết quả đều nhất quán với mã, nhưng chúng diễn đạt **hai chính sách nghiệp vụ khác nhau**. Nếu muốn giữ điểm cao nhất cho mỗi ID, hãy mô tả việc chọn bằng `max(score)` hoặc quy tắc so sánh tương ứng, không phụ thuộc vô tình vào một bước `sort` bên cạnh.

Với `filter` cũng vậy. Nếu loại những bản cập nhật cũ **trước** khi chọn bản đại diện mới nhất, có thể làm mất thực thể vốn phải xuất hiện ở kết quả. Nếu lọc sau khi chọn phiên bản mới nhất, một thực thể có phiên bản mới nhất không thỏa điều kiện sẽ biến mất hoàn toàn. Cần quyết định bộ lọc áp dụng lên **bản ghi gốc** hay lên **kết quả đại diện**.

Một pipeline dễ hiểu có dạng:

```mermaid
flowchart LR
    A["Dữ liệu đã được giải mã"] --> B["Xác định khóa trùng"]
    B --> C["Kiểm tra xung đột<br/>chọn bản đại diện"]
    C --> D["Sắp xếp theo<br/>bộ khóa rõ ràng"]
    D --> E["Kết quả có thứ tự"]
```

Lưu ý: `Map` trong JavaScript duy trì thứ tự chèn, nhưng **thứ tự chèn không được xem là quy tắc thứ tự nghiệp vụ** trừ khi hợp đồng thực sự yêu cầu như vậy.

## 5. Ví dụ TypeScript: chọn phiên bản mới nhất và sắp xếp quyết định

Ta nhận các bản cập nhật theo kiểu `ShipmentUpdate`. Mỗi lần cập nhật mang mã đơn, phiên bản nguyên dương và một trạng thái trong tập hữu hạn. Kết quả cần thỏa:

1. Mỗi `shipmentId` xuất hiện **đúng một lần** nếu có ít nhất một bản cập nhật hợp lệ.
2. Chọn bản có `revision` lớn nhất cho mã đơn đó.
3. Hai bản cùng `shipmentId`, cùng `revision`, cùng `status` là bản lặp hợp lệ và chỉ tính một lần.
4. Hai bản cùng `shipmentId`, cùng `revision` nhưng khác `status` là **xung đột dữ liệu**; trả lỗi thay vì chọn tùy tiện một bản.
5. Sắp kết quả theo `revision` giảm dần, nếu bằng nhau thì `shipmentId` tăng dần theo thứ tự ASCII.

### 5.1. Hợp đồng đầu vào và kết quả

```ts
type ShipmentStatus = "created" | "in_transit" | "delivered";

type ShipmentUpdate = Readonly<{
  shipmentId: string;
  revision: number;
  status: ShipmentStatus;
}>;

type TransformError = Readonly<{
  code: "INVALID_ID" | "INVALID_REVISION" | "CONFLICTING_REVISION";
  inputIndex: number;
  shipmentId?: string;
  revision?: number;
}>;

type TransformResult =
  | Readonly<{ ok: true; value: readonly ShipmentUpdate[] }>
  | Readonly<{ ok: false; error: TransformError }>;
```

Ta giả định một adapter đã **giải mã từ `unknown`**, kiểm tra trường `status` thuộc đúng ba giá trị và chuyển dữ liệu thành `ShipmentUpdate[]`. Ở đây, phép biến đổi vẫn tự kiểm tra mã đơn và phiên bản để bảo vệ tiền điều kiện miền:

- `shipmentId`: từ 1 đến 32 ký tự, chỉ gồm `A–Z`, `0–9` và `-`.
- `revision`: số nguyên an toàn lớn hơn hoặc bằng `1`.
- Mỗi cặp `(shipmentId, revision)` chỉ có **một trạng thái đúng**.

Không đọc cơ sở dữ liệu, thời gian hệ thống hay biến toàn cục để chọn bản đại diện. Nếu nghiệp vụ cần thông tin bổ sung như thời điểm cập nhật, nó phải xuất hiện trong hợp đồng và trong bộ quy tắc giải quyết hòa.

### 5.2. Cài đặt tách chọn đại diện khỏi sắp xếp

```ts
function compareShipmentId(a: string, b: string): number {
  return a < b ? -1 : a > b ? 1 : 0;
}

function compareUpdates(a: ShipmentUpdate, b: ShipmentUpdate): number {
  if (a.revision !== b.revision) {
    return a.revision > b.revision ? -1 : 1; // lớn hơn đứng trước
  }
  return compareShipmentId(a.shipmentId, b.shipmentId);
}

function latestShipmentUpdates(
  input: readonly ShipmentUpdate[]
): TransformResult {
  // Map theo mã đơn, rồi theo phiên bản.
  // Giữ lịch sử phiên bản để phát hiện xung đột, kể cả ở phiên bản cũ.
  const byShipment = new Map<string, Map<number, ShipmentUpdate>>();
  const idPattern = /^[A-Z0-9-]{1,32}$/;

  for (const [inputIndex, raw] of input.entries()) {
    if (
      typeof raw.shipmentId !== "string" ||
      !idPattern.test(raw.shipmentId)
    ) {
      return { ok: false, error: { code: "INVALID_ID", inputIndex } };
    }

    if (!Number.isSafeInteger(raw.revision) || raw.revision < 1) {
      return {
        ok: false,
        error: {
          code: "INVALID_REVISION",
          inputIndex,
          shipmentId: raw.shipmentId,
        },
      };
    }

    // Dữ liệu sau adapter chỉ còn các trường nguyên thủy đã hợp lệ.
    // Sao chép một đối tượng riêng để không giữ alias đến object đầu vào.
    const update: ShipmentUpdate = Object.freeze({
      shipmentId: raw.shipmentId,
      revision: raw.revision,
      status: raw.status,
    });

    let versions = byShipment.get(update.shipmentId);
    if (versions === undefined) {
      versions = new Map<number, ShipmentUpdate>();
      byShipment.set(update.shipmentId, versions);
    }

    const previous = versions.get(update.revision);
    if (previous !== undefined && previous.status !== update.status) {
      return {
        ok: false,
        error: {
          code: "CONFLICTING_REVISION",
          inputIndex,
          shipmentId: update.shipmentId,
          revision: update.revision,
        },
      };
    }

    // Nếu cùng shipmentId + revision + status thì chỉ giữ một bản.
    if (previous === undefined) versions.set(update.revision, update);
  }

  const selected: ShipmentUpdate[] = [];
  for (const versions of byShipment.values()) {
    let latest: ShipmentUpdate | undefined;
    for (const update of versions.values()) {
      if (latest === undefined || update.revision > latest.revision) {
        latest = update;
      }
    }
    if (latest !== undefined) selected.push(latest);
  }

  // sort() chỉ sửa mảng selected do chính hàm tạo, không sửa input.
  selected.sort(compareUpdates);
  return { ok: true, value: Object.freeze(selected) };
}
```

Vì `ShipmentUpdate` chỉ chứa các giá trị nguyên thủy (`string`, `number`), việc sao chép từng đối tượng rồi `Object.freeze` cùng với đóng băng mảng kết quả tạo ra một snapshot không thể sửa qua giao diện JavaScript thông thường. Với bản ghi lồng `metadata: { ... }`, cần xem lại quyền sở hữu và mức sao chép; `Readonly` TypeScript hay `Object.freeze` nông không tự bảo vệ toàn bộ đồ thị dữ liệu.

Tại sao cần **hai tầng Map**? Nếu chỉ giữ revision mới nhất cho mỗi đơn, một bản ghi cũ có cùng revision nhưng trạng thái mâu thuẫn với một bản ghi cũ khác có thể bị bỏ qua. Cấu trúc `shipmentId → revision → update` phát hiện **mọi xung đột cùng khóa và phiên bản**, dù đó không phải bản mới nhất. Nếu hợp đồng cho phép bỏ qua mâu thuẫn ở lịch sử cũ, có thể chọn cấu trúc gọn hơn, nhưng đây là **đổi chính sách kiểm tra**, không chỉ là tối ưu kỹ thuật.

### 5.3. Quan sát kết quả

```ts
const updates: readonly ShipmentUpdate[] = [
  { shipmentId: "S-02", revision: 1, status: "created" },
  { shipmentId: "S-01", revision: 3, status: "delivered" },
  { shipmentId: "S-02", revision: 2, status: "in_transit" },
  { shipmentId: "S-01", revision: 1, status: "created" },
  { shipmentId: "S-02", revision: 2, status: "in_transit" },
];

const result = latestShipmentUpdates(updates);
if (result.ok) {
  console.log(result.value);
  // [
  //   { shipmentId: "S-01", revision: 3, status: "delivered" },
  //   { shipmentId: "S-02", revision: 2, status: "in_transit" }
  // ]
}

const conflicting: readonly ShipmentUpdate[] = [
  { shipmentId: "S-02", revision: 2, status: "in_transit" },
  { shipmentId: "S-02", revision: 2, status: "delivered" },
];
console.log(latestShipmentUpdates(conflicting));
// { ok: false, error: {
//   code: "CONFLICTING_REVISION",
//   inputIndex: 1, shipmentId: "S-02", revision: 2
// } }
```

Khi đổi **thứ tự các dòng nhập**, trường hợp thành công vẫn chọn cùng một bản mới nhất và xuất cùng **thứ tự giá trị**, nhờ xung đột bị từ chối và comparator có khóa cuối `shipmentId` duy nhất sau khi loại trùng. Riêng `inputIndex` trong thông báo lỗi phản ánh vị trí dòng lỗi trong **thứ tự đầu vào cụ thể**, nên nó có thể khác khi hoán vị các dòng. Đây là sự phân biệt giữa **kết quả nghiệp vụ quyết định** và **vị trí báo lỗi**.

Ví dụ không kiểm tra quy tắc chuyển trạng thái như `created → in_transit → delivered`. Nếu nghiệp vụ cấm chuyển ngược, phải có phép kiểm tra riêng cho lịch sử trạng thái. Chọn revision lớn nhất chỉ giải quyết chính sách **chọn đại diện**.

## 6. Các lựa chọn loại trùng khác nhau

Không có một thuật toán distinct phù hợp cho mọi nghiệp vụ. Hãy đặt tên rõ chính sách thay vì dùng từ “loại trùng” chung chung:

| Chính sách | Cách chọn | Ứng dụng thường gặp | Điểm cần chú ý |
| --- | --- | --- | --- |
| Giữ bản đầu tiên | Lần xuất hiện đầu theo thứ tự nguồn | Dữ liệu log đã có thứ tự đáng tin cậy | Kết quả phụ thuộc thứ tự đầu vào |
| Giữ bản cuối cùng | Lần xuất hiện cuối theo thứ tự nguồn | Nguồn là luồng ghi đè theo thứ tự | Cần bảo đảm thứ tự nguồn được định nghĩa |
| Chọn phiên bản lớn nhất | `max(revision)` trong mỗi nhóm | CDC, đồng bộ trạng thái, snapshot | Cần quy tắc xử lý cùng revision và xung đột |
| Chọn thời điểm mới nhất | `max(timestamp)` | Cập nhật có timestamp đáng tin cậy | Cần xác định độ tin cậy đồng hồ, timezone và quy tắc hòa |
| Gộp nhiều bản thành một | `sum`, `max`, union tập hợp... | Tổng hợp số liệu hoặc tính tồn kho | Phải quy định có tính lặp có chủ đích hay không |
| Chỉ bỏ bản sao **giống hệt** | So sánh toàn bộ trường có ý nghĩa | Làm sạch dữ liệu đầu vào | Khác trường dù cùng ID vẫn được giữ |

Điều kiện độc lập hoán vị cần xem xét theo từng chính sách. Ví dụ `sum` về mặt toán học giao hoán, nhưng tổng **số thực dấu phẩy động** có thể sai khác do thứ tự phép cộng và làm tròn. Nếu cần kết quả số học tái lập từng bit, phải ấn định trình tự hoặc chọn biểu diễn/thuật toán tổng hợp thích hợp. Với dữ liệu tiền tệ, thường nên dùng đơn vị nhỏ nhất dạng số nguyên có kiểm soát tràn.

Một số công cụ cung cấp `distinct` theo **giá trị bằng nhau**, không phải theo khóa nghiệp vụ. Trong JavaScript, `new Set([{ id: "A" }, { id: "A" }])` vẫn có hai object vì hai tham chiếu khác nhau. Muốn loại trùng theo `id` phải dùng khóa rõ ràng, chẳng hạn `Set<string>` hoặc `Map<string, ...>`.

## 7. Xác định thứ tự kết quả qua ranh giới hệ thống

Một pipeline có thể được gọi từ API, job nền, database hoặc máy khác. Không nên suy ra thứ tự từ nguồn nếu nguồn **không cam kết** điều đó.

- **SQL:** một truy vấn không có `ORDER BY` ở kết quả cuối không bảo đảm thứ tự dòng. Nếu chọn một bản đại diện trong từng nhóm, có thể dùng hàm cửa sổ như `ROW_NUMBER() OVER (PARTITION BY shipment_id ORDER BY revision DESC, ...)`; phải quy định khóa hòa đủ rõ. `ORDER BY` trong hàm cửa sổ để chọn bản ghi không tự bảo đảm thứ tự danh sách trả ra ngoài: kết quả cuối cũng cần `ORDER BY`.
- **Phân trang:** nếu sắp theo `priority` nhưng nhiều bản ghi cùng priority, vị trí trang có thể thay đổi giữa các lần truy vấn. Thêm khóa phụ duy nhất, và xác định chính sách khi dữ liệu được thêm/sửa giữa các trang; khóa phụ không tự giải quyết dữ liệu thay đổi đồng thời.
- **Luồng bất đồng bộ:** thứ tự nhận thông điệp khác thứ tự sự kiện nghiệp vụ. Nếu chỉ dùng “last seen wins”, phải xác nhận nguồn có thứ tự đáng tin cậy hoặc truyền sequence/version/timestamp để giải quyết.
- **Hệ thống phân tán:** hai worker có thể nhận dữ liệu theo thứ tự khác nhau. Một quy tắc chọn đại diện dựa vào giá trị và xử lý hòa rõ ràng giúp kết quả hội tụ tốt hơn; việc xử lý xung đột dữ liệu và đồng bộ trạng thái vẫn cần cơ chế riêng.

Đối với văn bản hiển thị, cần định nghĩa locale và quy tắc sắp xếp khi chữ có dấu, chữ hoa và chữ thường. Đối với ID kỹ thuật, thứ tự byte hoặc thứ tự ký tự có thể phù hợp hơn. Không nên dùng một comparator phụ thuộc cài đặt môi trường cho dữ liệu cần kết quả giống hệt ở mọi vùng máy chủ mà không có kiểm thử tương thích.

## 8. Thiết kế kiểm thử theo hợp đồng

Các kiểm thử nên xuất phát từ **bất biến của kết quả** và cách xử lý dữ liệu trùng, không chỉ kiểm tra hàm đã gọi `sort`.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Mảng rỗng | `ok: true`, danh sách rỗng |
| Mỗi `shipmentId` chỉ có một bản | Giữ toàn bộ, sắp theo revision giảm rồi ID tăng |
| Một mã có revision `1`, `3`, `2` | Chỉ giữ revision `3` |
| Một cặp mã và revision xuất hiện nhiều lần với cùng status | Chỉ giữ một bản |
| Một cặp mã và revision có status mâu thuẫn | `CONFLICTING_REVISION` |
| Xung đột chỉ ở revision cũ, trong khi revision mới hơn đã có | Vẫn phát hiện xung đột |
| Mã rỗng, chứa chữ thường hoặc dấu cách | `INVALID_ID` |
| Revision `0`, âm, số lẻ, `NaN` hoặc vượt số nguyên an toàn | `INVALID_REVISION` |
| Hai mã khác nhau cùng revision | ID ASCII nhỏ hơn đứng trước |
| Hoán vị các dòng của dữ liệu hợp lệ không xung đột | Cùng danh sách kết quả theo giá trị |
| Caller giữ tham chiếu và sửa bản ghi sau khi biến đổi | Snapshot kết quả không thay đổi |

Ví dụ kiểm tra tính chất bằng TypeScript, dùng lại `updates` và `latestShipmentUpdates` ở mục 5:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const a = latestShipmentUpdates(updates);
const b = latestShipmentUpdates([...updates].reverse());
assert(a.ok && b.ok, "Dữ liệu phải hợp lệ");

if (a.ok && b.ok) {
  assert(
    JSON.stringify(a.value) === JSON.stringify(b.value),
    "Hoán vị đầu vào không đổi kết quả nghiệp vụ"
  );
  assert(
    new Set(a.value.map((x) => x.shipmentId)).size === a.value.length,
    "Mỗi mã chỉ xuất hiện một lần"
  );

  for (let i = 1; i < a.value.length; i++) {
    assert(
      compareUpdates(a.value[i - 1], a.value[i]) <= 0,
      "Danh sách phải được sắp đúng comparator"
    );
  }
}
```

Ngoài kiểm thử ví dụ, có thể kiểm tra **idempotency theo giá trị**: áp dụng `latestShipmentUpdates` lần nữa lên danh sách đã rút gọn sẽ cho cùng danh sách giá trị. Với quy tắc gộp, kiểm tra tính kết hợp/giao hoán **chỉ khi** nghiệp vụ và kiểu số thực sự bảo đảm những tính chất đó. Kiểm thử tích hợp cần xác nhận thứ tự khi đọc từ database, phân trang và nhận sự kiện ngoài hệ thống.

## 9. Chi phí và chiến lược cho dữ liệu lớn

Với `n` bản ghi đầu vào, `u` mã đơn khác nhau và tối đa `v` cặp mã/phiên bản khác nhau:

- Pipeline hai tầng `Map` ở ví dụ thường duyệt đầu vào trong **O(n)** thời gian kỳ vọng với thao tác hash thông thường và giữ **O(v)** dữ liệu bản ghi/khóa. Trường hợp xấu thực tế phụ thuộc implementation và phân bố khóa.
- Chọn bản mới nhất trong các nhóm cần **O(v)** bước. Sắp `u` kết quả cần **O(u log u)** phép so sánh trong mô hình thuật toán so sánh. Tổng thể xấp xỉ **O(n + u log u)** nếu `v ≤ n`.
- Nếu chỉ muốn giữ **phiên bản mới nhất** mà không cần phát hiện xung đột ở mọi revision cũ, có thể dùng một `Map<shipmentId, latest>` với bộ nhớ khoảng **O(u)**. Đó là thay đổi yêu cầu kiểm tra, không phải tối ưu hoàn toàn tương đương.

Một số lựa chọn khi `n` rất lớn:

| Cách xử lý | Hữu ích khi | Hạn chế |
| --- | --- | --- |
| Hash map để chọn đại diện, rồi sort nhóm đã chọn | Nhiều bản trùng, chỉ cần một đại diện cho mỗi khóa | Cần bộ nhớ theo số nhóm/phiên bản phải giữ |
| Sort toàn bộ theo khóa và quy tắc ưu tiên, rồi quét loại trùng | Dữ liệu có thể sắp theo lô hoặc external sort | Có thể sắp nhiều bản ghi sẽ bị loại; cần xử lý hòa/xung đột đầy đủ |
| Streaming với trạng thái theo khóa | Sự kiện đến liên tục, phải cập nhật kết quả từng bước | Bộ nhớ theo số khóa; chính sách dữ liệu đến muộn/xung đột rất quan trọng |
| External sort hoặc thao tác ở database | Dữ liệu lớn hơn RAM | I/O, index, partition và chiến lược merge ảnh hưởng đáng kể đến thời gian |

Sự khác biệt giữa **array of structures (AoS)** và **structure of arrays (SoA)** cũng có thể ảnh hưởng hiệu năng: một thuật toán chỉ đọc các cột `revision` và ID có thể hưởng lợi từ dữ liệu liên tiếp hoặc biểu diễn cột, nhưng so sánh chuỗi và thao tác hash thường khác đáng kể phép toán số thuần. **SIMD** thường thích hợp khi áp dụng cùng phép toán số lên nhiều phần tử; nó không tự làm cho việc nhóm theo chuỗi và phát hiện xung đột nhanh hơn. Trong **ECS**, các hệ thống có thể duyệt dữ liệu component theo nhóm, nhưng quy tắc chọn cập nhật mới nhất và thứ tự kết quả vẫn cần được định nghĩa độc lập với bố trí trong bộ nhớ.

Khi triển khai batch, hãy tránh cấp phát bản sao toàn bộ ở mỗi giai đoạn nếu không cần thiết: có thể dùng mảng và Map mutable **cục bộ, thuộc quyền sở hữu riêng của một lượt xử lý**, rồi công bố kết quả bất biến sau khi hoàn tất. Đo throughput, thời gian sort, số nhóm, số byte cấp phát, áp lực GC, cache miss và độ trễ p95/p99 trên dữ liệu đại diện trước khi tối ưu. Không vì tối ưu mà âm thầm chuyển từ “chọn revision lớn nhất” sang “giữ bản xuất hiện cuối” nếu thứ tự nguồn không chắc chắn.

## 10. Những sai lầm thường gặp

1. **Chỉ nói “loại trùng” mà không nói theo khóa nào:** khác giữa so sánh toàn bộ object và so sánh `shipmentId`; phải định nghĩa identity.
2. **Để lựa chọn bản ghi phụ thuộc thứ tự ngẫu nhiên:** giữ bản đầu tiên/ cuối cùng chỉ đúng nếu thứ tự nguồn là một phần của hợp đồng.
3. **Tin stable sort bảo đảm kết quả độc lập thứ tự đầu vào:** stable chỉ giữ thứ tự tương đối của các phần tử comparator xem là bằng nhau.
4. **Sắp xếp bằng cách sửa mảng của caller:** `input.sort(...)` biến đổi đầu vào; tạo mảng cục bộ hoặc dùng `toSorted` nếu runtime hỗ trợ.
5. **Comparator trả số không nhất quán:** so sánh `NaN`, trộn số/chuỗi hoặc dùng bộ đếm thay đổi khiến kết quả khó dự đoán; kiểm tra dữ liệu trước khi sort.
6. **Không quyết định chính sách hòa:** hai bản có cùng khóa và cùng revision nhưng nội dung khác nhau phải được giải quyết hoặc báo lỗi rõ ràng.
7. **Ngầm dựa vào thứ tự `Map` hoặc database:** thứ tự lưu trữ, thứ tự nhận sự kiện và thứ tự nghiệp vụ là ba khái niệm khác nhau.
8. **Chỉ sắp theo trường không duy nhất khi phân trang:** thêm khóa phụ để giảm kết quả mơ hồ và xác định cách ứng xử khi dữ liệu thay đổi giữa các trang.
9. **Loại trùng trước/sau filter mà không phân tích ngữ nghĩa:** đổi thứ tự phép biến đổi có thể làm thay đổi đại diện được giữ lại.
10. **Tối ưu hóa bỏ qua tính đúng:** dedup theo hash nhanh không có ích nếu chuẩn hóa khóa sai, xử lý xung đột không đầy đủ hoặc phân loại kết quả không ổn định.

## 11. Bài tập vận dụng

Một nền tảng học tập nhận kết quả làm quiz theo các bản ghi `{ studentId, quizId, attemptNo, score, submittedAtMs }`. Hệ thống cần tạo bảng xếp hạng gồm **một kết quả cho mỗi cặp sinh viên/quiz**, sắp theo điểm giảm dần.

1. Đề xuất **khóa loại trùng** và quyết định chọn **lần làm gần nhất**, **điểm cao nhất** hay một quy tắc khác. Nếu hai bản cùng `attemptNo` nhưng `score` khác nhau thì xử lý thế nào?
2. Viết hợp đồng cho `rankResults(input)` gồm kiểu dữ liệu, bất biến (miền điểm, số lần làm, timestamp), quy tắc chọn đại diện và bộ khóa sắp xếp đầy đủ. Quyết định cách xử lý khi nhiều sinh viên cùng điểm.
3. Viết phép biến đổi thuần không sửa `input`; thử đảo thứ tự các dòng đầu vào và so sánh kết quả.
4. Giải thích vì sao `sort by score → keep first studentId` có thể khác `keep latest attempt → sort by score`. Chỉ ra trường hợp cụ thể.
5. Nếu xử lý 10 triệu dòng mỗi ngày, hãy so sánh hash map + sort nhóm với external sort hoặc truy vấn database. Nêu các số đo trước khi thay biểu diễn dữ liệu hay tối ưu theo lô/SIMD.

**Tự kiểm tra:** bảng xếp hạng phải có một đại diện hợp lệ theo khóa đã chọn, có thứ tự rõ ràng khi bằng điểm, không thay đổi dữ liệu nguồn và có chính sách lỗi cho dữ liệu mâu thuẫn. Độ nhanh của một phép sắp xếp không thay thế được hợp đồng về ý nghĩa của kết quả.

**Ghi nhớ:** để thiết kế bước sắp xếp và loại trùng đáng tin cậy, hãy xác định **bản ghi nào được xem là cùng một thực thể, đại diện nào được giữ và thứ tự cuối được quyết định bởi những tiêu chí nào**. Tách ba quyết định này thành hợp đồng và phép biến đổi rõ ràng giúp dữ liệu dễ kiểm thử, có kết quả tái lập và có thể được tối ưu theo nhu cầu thực tế.
