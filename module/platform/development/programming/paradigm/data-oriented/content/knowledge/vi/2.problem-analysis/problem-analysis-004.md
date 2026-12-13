# Xác định trường dữ liệu thường dùng cùng nhau

Trong giai đoạn **Phân tích bài toán** của **Data-Oriented Programming (DOP)**, câu hỏi không chỉ là “dữ liệu gồm những trường nào?”, mà còn là **“những trường nào thường được đọc hoặc ghi cùng nhau trong một công việc cụ thể?”**. Trả lời được câu hỏi này giúp thiết kế hợp đồng dữ liệu rõ ràng, tách xử lý khỏi mô hình dữ liệu và giảm trạng thái biến đổi khó kiểm soát. Đồng thời, đây là một đầu vào quan trọng cho **Data-Oriented Design (DOD)**: bố trí các trường và tổ chức vòng lặp để cải thiện tính cục bộ bộ nhớ, hiệu quả cache, khả năng xử lý theo lô và, khi phù hợp, SIMD.

Ví dụ, một thực thể trong trò chơi có thể chứa tọa độ, vận tốc, màu hiển thị, tên, mô tả và lịch sử nhiệm vụ. Chúng **cùng thuộc một thực thể về mặt nghiệp vụ**, nhưng không nhất thiết **được truy cập cùng lúc trong chương trình**. Hệ thống mô phỏng có thể chỉ cần tọa độ và vận tốc ở mỗi khung hình, trong khi tên và mô tả chỉ được đọc khi người chơi mở màn hình chi tiết.

Mục tiêu của bài học là nhận diện được **nhóm trường cùng được truy cập** (*co-accessed fields*), phân biệt nhóm dữ liệu **nóng/lạnh**, và dùng bằng chứng về khối lượng công việc để cân nhắc **AoS, SoA, cách bố trí kết hợp, ECS** hay các phép chiếu dữ liệu phục vụ một tác vụ.

## 1. “Dùng cùng nhau” nghĩa là gì?

Hai trường được coi là **cùng được truy cập trong một thao tác** khi một đoạn xử lý thường cần cả hai để hoàn tất cùng một đơn vị công việc. Tuy nhiên, cần phân biệt những khía cạnh sau:

| Khía cạnh | Câu hỏi | Ví dụ |
|---|---|---|
| **Đọc cùng nhau** | Một thao tác có thường phải đọc cả hai trường không? | Đọc ``x`` và ``y`` để tính vị trí trên bản đồ. |
| **Đọc–ghi cùng nhau** | Một thao tác vừa đọc trường này vừa ghi trường khác không? | Đọc ``velocityX`` rồi cập nhật ``positionX``. |
| **Ghi cùng nhau** | Các trường có cần cập nhật như một thay đổi nhất quán không? | Cập nhật đồng thời ``balance`` và ``version`` khi ghi sổ. |
| **Cùng thời điểm/giai đoạn** | Các trường được dùng ở cùng pha xử lý không? | Pha mô phỏng đọc vận tốc; pha dựng hình đọc màu. |
| **Cùng mức độ hạt** | Truy cập một bản ghi hay hàng nghìn bản ghi liên tiếp? | Mở hồ sơ một người so với xử lý 100.000 thực thể. |

Điểm quan trọng: **quan hệ nghiệp vụ không đồng nghĩa với quan hệ truy cập**. Ví dụ, ``userId`` và ``avatarUrl`` có quan hệ trong hồ sơ người dùng; nhưng tác vụ xác thực chỉ cần ``userId`` cùng dữ liệu quyền hạn, không cần ảnh đại diện. Gộp toàn bộ trường vào một cấu trúc lớn có thể làm hệ thống đọc hoặc tải dữ liệu không cần thiết.

Ngược lại, nếu một thao tác thực sự dùng mọi trường của một bản ghi, lưu chúng gần nhau có thể là lựa chọn rất tốt. **Đừng mặc định tách tất cả dữ liệu thành từng cột.**

## 2. Bắt đầu từ tác vụ, không bắt đầu từ sơ đồ đối tượng

Giả sử một hệ thống mô phỏng có những trường sau:

| Trường | Ý nghĩa | Kiểu dữ liệu ví dụ |
|---|---|---|
| ``id`` | Định danh thực thể | ``string`` hoặc số nguyên |
| ``x``, ``y`` | Vị trí hiện tại | ``number`` |
| ``vx``, ``vy`` | Vận tốc trên từng trục | ``number`` |
| ``color`` | Màu khi vẽ | Số nguyên mã hóa màu |
| ``name``, ``description`` | Thông tin hiển thị ở trang chi tiết | Chuỗi |
| ``health`` | Trạng thái sinh tồn | ``number`` |

Thay vì khẳng định mọi trường “thuộc về Entity nên phải đi cùng nhau”, hãy liệt kê các **tác vụ có thật**:

| Tác vụ | Trường truy cập mỗi thực thể | Kiểu truy cập | Quy mô minh họa |
|---|---|---|---|
| Cập nhật chuyển động | Đọc ``x``, ``y``, ``vx``, ``vy``; ghi ``x``, ``y`` | Quét và cập nhật hàng loạt | 60 lần/giây × 100.000 thực thể |
| Dựng hình | Đọc ``x``, ``y``, ``color`` | Quét và đọc hàng loạt | 60 lần/giây × 100.000 thực thể |
| Áp dụng sát thương | Đọc và ghi ``health`` | Tra cứu và cập nhật điểm | 1.000 lần/giây × 1 thực thể |
| Mở bảng thông tin | Đọc ``id``, ``name``, ``description``, ``health`` | Tra cứu và đọc điểm | 3 lần/giây × 1 thực thể |

**Tất cả con số trên đều là giả định để minh họa phương pháp.** Một game thực tế còn có loại thực thể không hoạt động, cơ chế culling, khác biệt giữa frame logic và frame render, và nhiều dạng tải khác.

Từ bảng có thể rút ra những quan sát đầu tiên:

- ``x`` và ``y`` xuất hiện cùng nhau trong **cả cập nhật chuyển động lẫn dựng hình**.
- ``vx`` và ``vy`` cùng được dùng trong **mô phỏng**, nhưng không cần trong tác vụ dựng hình như bảng trên.
- ``color`` được dùng thường xuyên khi dựng hình, nhưng không được dùng trong mô phỏng chuyển động.
- ``name`` và ``description`` có quan hệ truy cập rất mạnh trong **bảng thông tin**, dù chúng được đọc rất ít lần nếu tính trên toàn hệ thống.
- ``health`` có thể cần tra cứu/cập nhật riêng lẻ với tần suất khá cao, nên không thể đánh đồng với một trường “lạnh” chỉ vì không thuộc vòng lặp chuyển động.

Như vậy, “nóng” và “lạnh” luôn phải được hiểu **theo từng tác vụ và khối lượng công việc**. ``color`` là dữ liệu nóng cho dựng hình nhưng không nóng cho mô phỏng chuyển động.

## 3. Thu thập bằng chứng về nhóm trường cùng được truy cập

Có ba nguồn thường kết hợp:

1. **Phân tích mã và hợp đồng dữ liệu:** xác định hàm, query hoặc system nào đọc/ghi trường nào. Cách này giúp thấy đường truy cập dự kiến nhưng chưa chứng minh nó chạy thường xuyên.
2. **Đo khối lượng công việc:** thu thập số lần gọi, số phần tử mỗi lần, mẫu quét, thời gian và lượng dữ liệu đọc/ghi. Cách này cho biết đường truy cập nào thực sự quan trọng.
3. **Quan sát theo ngữ cảnh:** tách xử lý nền, đường đi tương tác của người dùng, tải cao điểm, batch import và xử lý lỗi. Một truy vấn ít chạy nhưng rất nặng vẫn có thể quyết định độ trễ p99.

Khi ghi nhận, nên lưu ít nhất các yếu tố sau:

| Thuộc tính | Ví dụ | Câu hỏi thiết kế liên quan |
|---|---|---|
| Tác vụ và giai đoạn | ``simulate``, ``render``, ``showDetails`` | Các trường có được dùng trong cùng pha xử lý không? |
| Tập trường đọc/ghi | ``read: x,y,vx,vy; write: x,y`` | Trường nào đi cùng nhau, trường nào chỉ đọc? |
| Số lần thực thi | 60 lần/giây | Chi phí có lặp lại thường xuyên không? |
| Số phần tử mỗi lần | 100.000 thực thể | Đọc điểm hay quét theo lô? |
| Tỷ lệ thực thể thỏa điều kiện | 10% đang hoạt động | Có quét nhiều phần tử không cần xử lý không? |
| Thứ tự truy cập | Tuần tự theo chỉ số, theo ID ngẫu nhiên | Có cơ hội khai thác tính cục bộ không? |
| Tính đồng thời | Một luồng cập nhật, nhiều luồng đọc | Có cần snapshot, khóa hay quyền sở hữu không? |
| Ràng buộc đúng đắn | Hai tọa độ phải thuộc cùng trạng thái cập nhật | Có được tách hoặc thay đổi dữ liệu tại chỗ không? |

Đối với code dùng cơ sở dữ liệu, hãy kiểm tra cả **cột được truy vấn** và **cách hệ quản trị thực thi truy vấn**. Câu lệnh chọn hai cột không có nghĩa máy chỉ đọc hai cột nếu định dạng lưu trữ hoặc kế hoạch truy vấn buộc đọc nhiều dữ liệu hơn. Trong mã chạy trên CPU cũng tương tự: tên trường xuất hiện trong hàm chưa nói hết số byte được nạp vào cache.

## 4. Lập ma trận cùng truy cập (*co-access matrix*)

Một công cụ phân tích hữu ích là **ma trận đối xứng**: mỗi hàng và cột là một trường; ô giao nhau biểu thị mức độ hai trường xuất hiện trong cùng một tác vụ xử lý bản ghi.

Ta có thể định nghĩa một **điểm trọng số minh họa**, không phải chuẩn đo hiệu năng phần cứng:

\[
C_{ij} = \sum_{k \in K} f_k \times n_k \times I(i \in F_k \land j \in F_k)
\]

Trong đó:

- ``K`` là tập các tác vụ khảo sát.
- ``f_k`` là số lần thực thi tác vụ ``k`` trong một giây.
- ``n_k`` là số phần tử trung bình được tác vụ ``k`` xử lý mỗi lần.
- ``F_k`` là tập trường được dùng **trên mỗi phần tử** trong tác vụ ``k``.
- ``I(...)`` bằng 1 nếu cả hai trường cùng có mặt, ngược lại bằng 0.

Điểm ``C_ij`` có đơn vị gần như **số lần hai trường cùng được dùng trên một phần tử trong một giây**. Nó giúp sắp xếp ưu tiên phân tích, **không phải số lần truy cập cache hay số byte bộ nhớ**. Mô hình chỉ phù hợp khi từng trường trong ``F_k`` thực sự được dùng cho mỗi phần tử; nếu có trường chỉ đọc một lần cho cả lô, phải mô tả riêng.

### Ví dụ tính điểm

Với các tác vụ giả định tại mục 2:

| Cặp trường | Điểm cùng truy cập/giây | Vì sao |
|---|---:|---|
| ``x``, ``y`` | 12.000.000 | Mô phỏng 6 triệu + dựng hình 6 triệu phần tử/giây |
| ``x``, ``vx`` | 6.000.000 | Chỉ có mô phỏng chuyển động |
| ``x``, ``color`` | 6.000.000 | Chỉ có dựng hình |
| ``vx``, ``color`` | 0 | Hai trường thuộc hai tác vụ khác nhau trong bảng |
| ``name``, ``description`` | 3 | Cùng xuất hiện khi mở bảng thông tin |

Nhận xét: cặp ``name``–``description`` có điểm thấp do ít lượt, nhưng vẫn có thể nên lưu gần nhau nếu chúng **hầu như luôn được dùng cùng nhau mỗi khi cần** và tập dữ liệu không làm phát sinh chi phí đáng kể. Vì vậy, ngoài điểm tuyệt đối cần xem **tỷ lệ đồng xuất hiện có điều kiện**: trong những lần đọc ``name``, có bao nhiêu phần trăm lần cũng đọc ``description``?

Ma trận còn có thể tách thành **ma trận chỉ đọc**, **ma trận đọc–ghi** và **ma trận cùng ghi**, thay vì gộp hết vào một điểm. Việc tách rất hữu ích vì hai trường cùng được đọc không nhất thiết phải được cập nhật bằng cùng một cơ chế đồng bộ.

### Tính điểm từ bảng tác vụ bằng TypeScript

```ts
type Field = "x" | "y" | "vx" | "vy" | "color"
  | "id" | "name" | "description" | "health";

type Workload = Readonly<{
  name: string;
  callsPerSecond: number;
  entitiesPerCall: number;
  accessedFields: ReadonlyArray<Field>;
}>;

const workloads: ReadonlyArray<Workload> = [
  {
    name: "simulate",
    callsPerSecond: 60,
    entitiesPerCall: 100_000,
    accessedFields: ["x", "y", "vx", "vy"],
  },
  {
    name: "render",
    callsPerSecond: 60,
    entitiesPerCall: 100_000,
    accessedFields: ["x", "y", "color"],
  },
  {
    name: "damage",
    callsPerSecond: 1_000,
    entitiesPerCall: 1,
    accessedFields: ["health"],
  },
  {
    name: "showDetails",
    callsPerSecond: 3,
    entitiesPerCall: 1,
    accessedFields: ["id", "name", "description", "health"],
  },
];

function coAccessScore(
  rows: ReadonlyArray<Workload>,
  first: Field,
  second: Field,
): number {
  return rows.reduce((score, row) => {
    const usedTogether =
      row.accessedFields.includes(first) &&
      row.accessedFields.includes(second);
    return score + (usedTogether
      ? row.callsPerSecond * row.entitiesPerCall
      : 0);
  }, 0);
}

console.log(coAccessScore(workloads, "x", "y")); // 12_000_000
console.log(coAccessScore(workloads, "x", "vx")); // 6_000_000
console.log(coAccessScore(workloads, "vx", "color")); // 0
console.log(coAccessScore(workloads, "name", "description")); // 3
```

**Giới hạn của công cụ:** các trường trong một hàng được giả định dùng trên mỗi phần tử; cách tính chưa phân biệt đọc và ghi, kích thước trường, cache line, tần suất phát sinh cache miss, chi phí điều kiện nhánh hoặc thời gian thực thi mỗi tác vụ. Điểm cao gợi ý nơi cần xem xét, **không phải bằng chứng nên đóng gói các trường đó cùng một vùng nhớ**.

## 5. Từ nhóm trường đến cách bố trí dữ liệu

Cùng một tập trường có thể được lưu theo nhiều cách. Hãy chọn dựa trên việc **tác vụ nào chiếm phần lớn chi phí** và **tác vụ đó đọc/ghi trường nào theo trình tự nào**.

### 5.1. AoS: các trường của một bản ghi nằm cùng nhau

**Array of Structures (AoS)** đặt dữ liệu theo bản ghi:

```text
entities:
  [ x0, y0, vx0, vy0, color0 ]
  [ x1, y1, vx1, vy1, color1 ]
  [ x2, y2, vx2, vy2, color2 ]
  ...
```

AoS có thể thuận lợi khi ta liên tục lấy **đầy đủ một bản ghi** hoặc nhiều trường của cùng thực thể trong một lần xử lý. Nó cũng phù hợp với tư duy record, hợp đồng và phép biến đổi rõ ràng của DOP. Tuy nhiên, nếu vòng lặp chỉ cần tọa độ và vận tốc, việc xen lẫn trường ít dùng như ``color`` hoặc các chuỗi mô tả có thể làm dữ liệu truy cập kém cô đọng. Trong JavaScript, một mảng object còn có bố trí thực tế phụ thuộc engine; sơ đồ AoS ở đây chỉ minh họa **cách nhóm logic**, không cam kết các object ở liền nhau trong RAM.

### 5.2. SoA: mỗi trường có một dãy riêng

**Structure of Arrays (SoA)** lưu thành các cột:

```text
x:     [ x0,  x1,  x2, ... ]
y:     [ y0,  y1,  y2, ... ]
vx:    [vx0, vx1, vx2, ... ]
vy:    [vy0, vy1, vy2, ... ]
color: [ c0,  c1,  c2, ... ]
```

Lúc này vòng lặp chuyển động có thể quét liên tục ``x``, ``y``, ``vx``, ``vy``, trong khi vòng dựng hình quét ``x``, ``y`` và ``color``. Trường ``color`` không xuất hiện trong bộ đệm truy cập của bước cập nhật chuyển động chỉ vì nó cùng thực thể. **Cùng chỉ số** phải luôn mang ý nghĩa **cùng thực thể** ở mọi mảng liên quan; đó là một bất biến cần kiểm tra ở điểm tạo và thay đổi dữ liệu.

### 5.3. Tách hot/cold và bố trí kết hợp

Không cần chọn hoàn toàn AoS hoặc SoA cho cả hệ thống. Có thể tách:

- **Dữ liệu xử lý thường xuyên:** các mảng vị trí, vận tốc; truy cập theo lô.
- **Dữ liệu theo pha dựng hình:** màu, chỉ số hình ảnh, thuộc tính hiển thị; chỉ đọc trong hệ dựng hình.
- **Dữ liệu chi tiết ít truy cập:** tên, mô tả, lịch sử; lưu theo bản ghi hoặc ánh xạ khóa để tra cứu khi cần.

Một biến thể khác là **AoSoA (Array of Structures of Arrays)**: chia dữ liệu thành các khối nhỏ; trong mỗi khối, các trường được lưu theo mảng. Cách này có thể cân bằng khả năng xử lý theo lô, quản lý dữ liệu theo chunk và giới hạn vùng làm việc. Kích thước chunk, cách căn chỉnh và cấu trúc trường cần được chọn qua benchmark, không theo một con số cố định.

### 5.4. Liên hệ ECS

Trong **Entity Component System (ECS)**, một hệ ``MovementSystem`` thường truy cập ``Position`` và ``Velocity``, trong khi ``RenderSystem`` truy cập ``Position`` và ``RenderAppearance``. Quan sát nhóm component xuất hiện cùng một truy vấn giúp lựa chọn cách lưu trữ component và nhóm thực thể.

Một ECS dạng archetype/chunk có thể đặt component của các thực thể cùng nhóm trong các khối lưu trữ phù hợp với truy vấn. Một ECS dạng sparse set có ưu, nhược điểm khác. **Chỉ có tên “ECS” không tự tạo tính cục bộ**; phải xem layout, chi phí chuyển archetype, đường truy vấn và khối lượng công việc thực tế.

## 6. Ví dụ tổ chức dữ liệu: hai đường xử lý có nhu cầu khác nhau

Ta có thể giữ **hợp đồng dữ liệu rõ ràng** ở phía giao tiếp, rồi chuyển sang **bộ đệm theo trường** cho vòng xử lý nóng.

```ts
type EntityInput = Readonly<{
  id: string;
  x: number;
  y: number;
  vx: number;
  vy: number;
  color: number;
  name: string;
  description: string;
}>;

type EntityMetadata = Readonly<{
  name: string;
  description: string;
}>;

type WorldBuffers = {
  ids: string[];
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
  color: Uint32Array;
  detailsById: Map<string, EntityMetadata>;
};

function buildWorld(entities: ReadonlyArray<EntityInput>): WorldBuffers {
  const count = entities.length;
  const world: WorldBuffers = {
    ids: new Array<string>(count),
    x: new Float32Array(count),
    y: new Float32Array(count),
    vx: new Float32Array(count),
    vy: new Float32Array(count),
    color: new Uint32Array(count),
    detailsById: new Map(),
  };

  for (let i = 0; i < count; i++) {
    const entity = entities[i];
    if (!entity.id || world.detailsById.has(entity.id)) {
      throw new Error("ID thực thể thiếu hoặc bị trùng");
    }
    if (![entity.x, entity.y, entity.vx, entity.vy].every(Number.isFinite)) {
      throw new Error("Vị trí và vận tốc phải là số hữu hạn");
    }
    if (!Number.isInteger(entity.color) ||
        entity.color < 0 || entity.color > 0xffffffff) {
      throw new Error("Màu phải là số nguyên không dấu 32 bit");
    }

    world.ids[i] = entity.id;
    world.x[i] = entity.x;
    world.y[i] = entity.y;
    world.vx[i] = entity.vx;
    world.vy[i] = entity.vy;
    world.color[i] = entity.color;
    world.detailsById.set(entity.id, {
      name: entity.name,
      description: entity.description,
    });
  }
  return world;
}

// Đường xử lý nóng: chỉ dùng các trường của chuyển động.
function advance(world: WorldBuffers, deltaSeconds: number): void {
  if (!Number.isFinite(deltaSeconds) || deltaSeconds < 0) {
    throw new Error("deltaSeconds không hợp lệ");
  }

  const { x, y, vx, vy } = world;
  for (let i = 0; i < x.length; i++) {
    x[i] += vx[i] * deltaSeconds;
    y[i] += vy[i] * deltaSeconds;
  }
}

// Đường đọc dữ liệu chi tiết: dựng một kết quả rõ hợp đồng
// tại ranh giới cần hiển thị, không đọc description ở mỗi frame.
function describe(world: WorldBuffers, index: number) {
  if (!Number.isInteger(index) || index < 0 || index >= world.ids.length) {
    return null;
  }

  const id = world.ids[index];
  const details = world.detailsById.get(id);
  return {
    id,
    x: world.x[index],
    y: world.y[index],
    name: details?.name ?? "(chưa có tên)",
    description: details?.description ?? "",
  };
}

const world = buildWorld([
  {
    id: "entity-1", x: 10, y: 20, vx: 2, vy: -1,
    color: 0xff00ff00, name: "Đối tượng A", description: "Đang di chuyển",
  },
]);
advance(world, 0.5);
console.log(describe(world, 0));
// { id: "entity-1", x: 11, y: 19.5, name: "Đối tượng A",
//   description: "Đang di chuyển" }
```

Với ví dụ này:

1. **Hợp đồng đầu vào** được biểu diễn bằng ``EntityInput``; ranh giới xây dựng dữ liệu kiểm tra ID, tọa độ, vận tốc và màu.
2. **Trường xử lý cùng nhau** trong vòng mô phỏng được đưa thành các mảng số, không phải dựng lại đối tượng mới cho mỗi thực thể ở mỗi frame.
3. **Trường chi tiết** được đọc theo nhu cầu trong hàm ``describe``; việc chuyển về bản ghi giúp giao diện dễ sử dụng.
4. **Giảm trạng thái biến đổi chia sẻ** không có nghĩa “cấm cập nhật tại chỗ”. Hàm ``advance`` chủ động thay đổi bộ đệm thuộc quyền quản lý của phần mô phỏng; cần giới hạn ai được phép gọi hàm đó và khi nào.

**Giới hạn của ví dụ:** phần mã chỉ có một nhóm thực thể cố định và một đường cập nhật tuần tự. Nếu thêm/xóa/đổi thứ tự thực thể, mọi mảng cùng chỉ số phải được cập nhật nhất quán; ``detailsById`` cũng cần đồng bộ. Nếu nhiều luồng/worker cùng đọc ghi, phải xác định snapshot hoặc cơ chế phối hợp. ``Float32Array`` có sai số biểu diễn số thực và phép toán có thể làm tròn; không áp dụng nguyên xi cho tính toán đòi hỏi độ chính xác tuyệt đối. Ví dụ này **không khẳng định JavaScript sẽ tự động dùng SIMD** hay cấu trúc trên luôn nhanh hơn mảng object; cần đo trên workload thực tế.

## 7. Những yếu tố khiến “truy cập cùng nhau” chưa đủ để quyết định

### 7.1. Trường có kích thước và chi phí rất khác nhau

Hai trường cùng đọc nhưng một trường là số 4 byte, trường kia trỏ tới chuỗi hoặc danh sách lớn. Đưa chúng vào cùng bản ghi có thể tăng kích thước vùng dữ liệu phải đi qua. Cần xét **byte thực sự đọc**, không chỉ số trường.

### 7.2. Tần suất thay đổi và quyền sở hữu khác nhau

Hai trường thường cùng được đọc nhưng có thể có vòng đời khác nhau. Ví dụ, thông tin hồ sơ hiếm đổi trong khi bộ đếm hoạt động cập nhật mỗi giây. Tách vùng thay đổi thường xuyên giúp tránh phải sao chép/ghi lại toàn bộ bản ghi hoặc gây tranh chấp. Cần ghi rõ **ai là chủ sở hữu ghi**, giới hạn mutation và trạng thái nào được công bố cho người đọc.

### 7.3. Tính nhất quán quan trọng hơn một cách tối ưu nhỏ

Nếu ``currency`` và ``amount`` phải được cập nhật như một đơn vị nghiệp vụ, tách lưu trữ để tiết kiệm cache không được làm người đọc nhìn thấy **đơn vị tiền mới với số tiền cũ**. Cơ chế giao dịch, khóa, phiên bản hoặc snapshot có thể cần thiết. **Nhóm trường cùng cập nhật về nghiệp vụ** chưa chắc trùng với nhóm trường thường đọc trong vòng lặp hiệu năng cao.

### 7.4. Cache line, false sharing và truy cập song song

Đặt dữ liệu gần nhau thường giúp **tính cục bộ không gian** khi một luồng đọc liên tiếp. Tuy nhiên, nếu hai luồng liên tục ghi vào hai biến khác nhau nhưng nằm chung một **cache line**, có thể xảy ra *false sharing*: các lõi CPU phải chuyển quyền sở hữu cache line dù không sửa cùng biến logic. Cách bố trí tốt cho đọc tuần tự trên một luồng chưa chắc tốt cho cập nhật song song.

### 7.5. Vòng lặp cùng truy cập trường nhưng theo thứ tự khác nhau

Một tác vụ xử lý từng thực thể và đọc cả ``x, y, vx, vy``; tác vụ khác có thể tính tổng riêng từng cột. Thứ tự truy cập khác nhau khiến AoS, SoA hay cách bố trí theo chunk có kết quả khác nhau. Co-access matrix là dấu hiệu ban đầu; **phải bổ sung thứ tự truy cập và kích thước lô** trước khi thay layout.

### 7.6. Tạo nhiều biểu diễn có chi phí đồng bộ

Giữ một bản ghi cho API và một bộ đệm SoA cho tính toán là hợp lý nếu ranh giới chuyển đổi rõ ràng. Nhưng duy trì đồng thời hai **bản sao có thể ghi** của cùng dữ liệu dễ gây lỗi không nhất quán. Hãy xác định **nguồn sự thật (source of truth)**, chiều đồng bộ, thời điểm tái tạo dữ liệu dẫn xuất và cách xử lý các lần cập nhật thất bại.

## 8. Quy trình thực hành để chọn nhóm trường

**Bước 1 — Liệt kê hợp đồng dữ liệu.** Ghi danh sách trường, kiểu, ý nghĩa, quy tắc hợp lệ, khả năng thiếu giá trị và quyền sửa. Đây là nền tảng DOP: dữ liệu và phép xử lý phải có ranh giới rõ ràng.

**Bước 2 — Liệt kê các tác vụ thực tế.** Với mỗi tác vụ, đánh dấu trường đọc, trường ghi, điều kiện lọc, số phần tử xử lý, thứ tự và tần suất; không chỉ dựa vào sơ đồ class hoặc entity.

**Bước 3 — Tìm nhóm cùng truy cập.** Dùng bảng thao tác hoặc ma trận đồng truy cập. Tách ít nhất nhóm **thường được đọc cùng nhau**, **thường được ghi cùng nhau**, **chỉ đọc ở một pha** và **truy cập hiếm**.

**Bước 4 — Xác định đường xử lý nóng.** Kết hợp tần suất với số phần tử, byte truy cập và profile thực tế để biết nhóm nào tạo phần lớn chi phí. Một tác vụ ít lượt nhưng quét hàng triệu phần tử có thể quan trọng hơn tác vụ tra cứu chạy nhiều lần.

**Bước 5 — Đề xuất một vài bố trí có thể kiểm chứng.** Ví dụ, thử record gọn kiểu AoS cho truy cập từng thực thể, SoA cho quét vài trường, tách hot/cold hoặc chunk AoSoA. Với ECS, kiểm tra truy vấn của system và chi phí chuyển đổi thành phần.

**Bước 6 — Xác nhận đúng đắn trước và sau khi đổi layout.** Kiểm tra bất biến chỉ số, thứ tự, quyền sở hữu, kết quả số học, cập nhật đồng thời và khả năng biểu diễn lại dữ liệu qua API. Có thể dùng cùng bộ dữ liệu và các phép biến đổi tham chiếu để đối chiếu kết quả.

**Bước 7 — Benchmark với khối lượng công việc đại diện.** Đo thời gian xử lý, độ trễ p95/p99, thông lượng, cấp phát, lượng dữ liệu sao chép và các chỉ số cache nếu công cụ cho phép. Tính cả chi phí chuyển đổi và đồng bộ giữa các dạng lưu trữ. Chỉ giữ thay đổi khi lợi ích thực tế xứng đáng với độ phức tạp tăng thêm.

## 9. Nhầm lẫn thường gặp

**“Hai trường nằm cùng class nên chúng được dùng cùng nhau.”** Không đúng. Quan hệ trong miền nghiệp vụ không cho biết tần suất, trình tự và loại truy cập. Hãy lập danh sách tác vụ.

**“Hai trường thường được đọc cùng nhau thì nhất thiết phải đặt sát nhau.”** Chưa đủ. Cần biết đó là đọc điểm hay quét theo lô, kích thước trường, tỷ lệ dùng thực tế, cách cập nhật và khả năng cache.

**“Trường ít được đọc luôn có thể xóa khỏi mô hình nóng.”** Không nhất thiết. Nó có thể ít dùng nhưng cần đáp ứng độ trễ thấp; hoặc việc tách khiến phải tra cứu gián tiếp quá nhiều trong một yêu cầu.

**“SoA hoặc ECS tự động tận dụng SIMD.”** Không đúng. SoA và một số layout ECS có thể tạo điều kiện cho việc xử lý dữ liệu đồng nhất theo lô. SIMD thực tế còn phụ thuộc trình biên dịch/runtime, phép toán, phân nhánh và phần cứng.

**“DOP bắt buộc bất biến toàn bộ, nên không thể có bộ đệm hiệu năng cao được cập nhật.”** Không đúng. Có thể giữ hợp đồng bất biến ở ranh giới, xử lý bằng các hàm dễ suy luận, đồng thời cho phép mutation **cục bộ, có sở hữu rõ ràng** ở lõi tính toán.

## 10. Bài tập tự kiểm tra

### Tình huống A: danh sách sản phẩm thương mại điện tử

Trang danh mục hiển thị ``id``, ``name``, ``price`` và ``thumbnailUrl`` của 30 sản phẩm; trang chi tiết mới dùng ``description``, ``technicalSpecs`` và lịch sử đánh giá. Nên nhóm trường thế nào?

> **Gợi ý:** Xác định phép chiếu cho danh sách và dữ liệu chi tiết riêng; tải những trường phục vụ tác vụ đang diễn ra. Đo số lần vào trang chi tiết và chi phí của các truy vấn. Không nhất thiết thay đổi mô hình lưu trữ gốc nếu truy vấn/DTO đã cung cấp phép chiếu hiệu quả.

### Tình huống B: mô phỏng hạt

Hàng trăm nghìn hạt được cập nhật mỗi frame với ``x, y, vx, vy``; cứ vài giây mới đọc nhãn hiển thị, và mỗi frame phải tính tổng năng lượng từ vận tốc. Phân tích nhóm truy cập.

> **Gợi ý:** Các trường vận động là nhóm nóng của mô phỏng; nhãn là dữ liệu lạnh của pha hiển thị. Phép tổng hợp năng lượng chủ yếu cần ``vx``, ``vy``, có thể đọc liên tiếp từ bộ đệm. Thử SoA hoặc chunk và benchmark so với AoS; xác định rõ có cần snapshot giữa cập nhật và tổng hợp hay không.

### Tình huống C: thống kê trạng thái tài khoản

Một thao tác cập nhật cả ``balance`` và ``version`` để bảo đảm đọc nhất quán; báo cáo lại thường chỉ quét ``balance`` của hàng triệu tài khoản. Có nên tách hai trường?

> **Gợi ý:** Cần phân biệt **nhóm cần cập nhật nhất quán** với **nhóm trường dùng trong báo cáo**. Có thể dùng bản ghi giao dịch làm nguồn sự thật và phép chiếu đọc phục vụ báo cáo, nhưng phải thiết kế đồng bộ/phiên bản rõ ràng. Tối ưu quét không được làm sai hợp đồng nhất quán.

## Kết luận

**Xác định trường dữ liệu thường dùng cùng nhau** là bước chuyển từ việc biết một thực thể *có những trường gì* sang việc hiểu chương trình *đọc và ghi những trường nào cùng nhau trong từng tác vụ*. Hãy mô tả đầy đủ các đường đọc/ghi, tần suất, kích thước lô, thứ tự truy cập và quyền sở hữu; sau đó lập nhóm trường dựa trên bằng chứng. Cách tiếp cận này giữ được mục tiêu **dữ liệu rõ hợp đồng, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi biểu diễn dữ liệu** của DOP, đồng thời cung cấp cơ sở để chọn **AoS, SoA, ECS, xử lý theo lô hoặc SIMD** khi hiệu năng thực sự cần tối ưu. Quyết định cuối cùng phải được kiểm chứng bằng **tính đúng đắn và phép đo trên workload đại diện**.
