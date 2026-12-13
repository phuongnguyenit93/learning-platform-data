# Tách trường thường dùng và trường ít dùng

## Mục tiêu bài học

Trong chương **Bố trí bộ nhớ** của **Data Oriented Programming**, chúng ta không chỉ hỏi một thực thể có những thuộc tính nào, mà còn hỏi: **khi chương trình thực thi một tác vụ cụ thể, những trường nào được đọc/ghi liên tục và những trường nào hầu như không cần đến?**

Một cấu trúc gom mọi thuộc tính của một thực thể vào cùng object thường dễ viết và tiện hiển thị. Nhưng nếu một vòng lặp chạy hàng triệu lần chỉ cần bốn số và không bao giờ cần tên, ghi chú hoặc metadata, cách bố trí ấy có thể đưa nhiều dữ liệu không liên quan vào đường xử lý nóng. **Tách trường thường dùng (hot fields) khỏi trường ít dùng (cold fields)** giúp thiết kế biểu diễn phù hợp hơn với mẫu truy cập, nhưng cũng đem lại chi phí chuyển đổi, mapping và đồng bộ.

Mục tiêu của bài:

1. Nhận diện hot/cold **theo workload**, không gắn nhãn cố định cho kiểu dữ liệu.
2. Giải thích liên hệ giữa bố trí trường, working set, cache line và tính cục bộ bộ nhớ.
3. Chuyển một tập bản ghi đầy đủ thành **nhóm hot** và **nhóm cold**, đồng thời giữ đúng ID và quan hệ.
4. Viết vòng lặp xử lý hot bằng TypeScript và `TypedArray`, với chính sách quyền ghi rõ ràng.
5. Chọn giữa AoS, SoA, ECS, chia batch hoặc giữ object ban đầu dựa trên kết quả đo.
6. Nhận diện những lỗi như lệch cột, stale index, dữ liệu lạnh trở thành nóng, hoặc chia sẻ bộ đệm ngoài ý muốn.

> **Phạm vi ví dụ:** mô phỏng chuyển động của các thực thể trong 2D. Các giả định về cache line và dung lượng bộ nhớ được ghi rõ là minh họa, không phải cam kết hiệu năng cho mọi CPU hoặc JavaScript engine.

## 1. Hot/cold là một quan hệ với công việc, không phải nhãn của trường

Giả sử một hệ thống mô phỏng mỗi khung hình cập nhật `x`, `y` dựa vào `vx`, `vy`. Mỗi thực thể còn có tên hiển thị, ghi chú và mã sprite. Giao diện chỉ hiển thị tên/ghi chú khi người dùng chọn thực thể.

| Trường | MovementSystem mỗi khung hình | Bảng chi tiết khi người dùng chọn | Phân loại theo công việc |
| --- | --- | --- | --- |
| `x`, `y` | Đọc và ghi | Đọc | Hot với hệ thống chuyển động |
| `vx`, `vy` | Đọc | Có thể đọc | Hot với hệ thống chuyển động |
| `id` | Có thể không cần trong phép tính | Tra cứu thực thể | Hot/cold tùy thao tác |
| `label` | Không đọc | Đọc | Cold với chuyển động |
| `debugNote` | Không đọc | Đọc | Cold với chuyển động |
| `spriteKey` | Không đọc | Renderer có thể đọc thường xuyên | Cold với chuyển động, có thể hot với renderer |

Đặc biệt, **một trường có thể là hot đối với System A nhưng cold đối với System B**. Nếu renderer phải đọc `spriteKey` của mọi thực thể mỗi khung hình, trường ấy có thể cần một biểu diễn riêng tối ưu cho renderer.

Câu hỏi phân tích trước khi tách:

- Hàm nào đọc những trường nào? Đọc cùng nhau hay tách nhau?
- Tần suất là một lần mỗi request, mỗi khung hình hay trong một batch hàng triệu phần tử?
- Một lượt đọc cần **một thực thể đầy đủ** hay **một trường của rất nhiều thực thể**?
- Trường nào thường xuyên được thay đổi, trường nào chỉ phục vụ debug hoặc thông tin bổ sung?
- Khi cập nhật một trường, những dữ liệu dẫn xuất nào phải cập nhật theo?
- Có chấp nhận chi phí truy vấn cold lớn hơn để đổi lấy đường hot nhanh hơn không?

Đây là quyết định về **hợp đồng sử dụng dữ liệu**. Không nên coi tên trường, kích thước kiểu hay vị trí trong một class là đủ để kết luận hot/cold.

## 2. Bộ nhớ và lý do tách có thể giúp vòng lặp nóng

CPU thường truy cập dữ liệu qua nhiều cấp cache trước khi cần đến DRAM. Trên nhiều CPU phổ biến, một **cache line** có kích thước **64 byte**; con số thực tế tùy kiến trúc. Khi chương trình đọc một giá trị, phần cứng có thể đưa cả line chứa giá trị ấy vào cache. Nếu các byte bên cạnh sớm được dùng thì có lợi; nếu đó chỉ là trường hiếm khi truy cập, khả năng tận dụng cache có thể kém.

Một ví dụ vật lý **giả định**, không phải layout của object JavaScript:

~~~text
Giả định mỗi bản ghi dài 128 byte:
[ x,y,vx,vy: 32 B | metadata khác: 96 B ]

AoS:
record 0 [HOT 32 B | COLD 96 B]
record 1 [HOT 32 B | COLD 96 B]
record 2 [HOT 32 B | COLD 96 B]

Tách:
HOT:  [x,y,vx,vy của 0] [x,y,vx,vy của 1] [x,y,vx,vy của 2]
COLD: [metadata của 0]  [metadata của 1]  [metadata của 2]
~~~

Nếu chỉ quét các trường tọa độ và vận tốc, phần dữ liệu cold không cần đi qua vòng lặp. Tách trường có thể làm giảm **working set**: lượng dữ liệu thực sự được thao tác trong một giai đoạn xử lý.

Khi các giá trị số được đặt liên tiếp, chương trình còn có thể hưởng lợi từ:

- **Spatial locality:** địa chỉ kế tiếp gần địa chỉ vừa đọc.
- **Prefetch:** phần cứng có thể dự đoán mẫu truy cập tuần tự.
- **Ít truy cập gián tiếp:** không cần đi qua nhiều tham chiếu object để lấy các số.
- **Khả năng vector hóa:** các giá trị đồng nhất có thể thuận tiện cho compiler/runtime thực hiện nhiều phép tính trên một nhóm phần tử.

Tuy nhiên, tách trường **không đảm bảo nhanh hơn**. Nếu tất cả dữ liệu đã vừa cache hoặc một tác vụ cần đọc đầy đủ mọi trường, việc phải tra nhiều vùng hot/cold có thể tạo thêm chi phí. Các yếu tố như cache line, TLB, cách engine cấp phát object, số lượt quét và áp lực garbage collector đều ảnh hưởng.

**Điểm cần phân biệt:** một `Particle[]` trong TypeScript là AoS **ở cấp logic** nhưng JavaScript engine không bắt buộc phải xếp các object thành một mảng struct vật lý liên tiếp như C. `Float64Array` mới bảo đảm vùng phần tử số có kích thước cố định và liên tiếp theo hợp đồng của TypedArray.

## 3. Biểu diễn ban đầu: mọi trường trong một object

Ta bắt đầu từ dữ liệu dễ hiểu:

~~~ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  label: string;
  debugNote: string;
  spriteKey: string;
}>;

const particles: readonly Particle[] = [
  {
    id: 101, x: 1, y: 2, vx: 2, vy: -1,
    label: "Tàu A", debugNote: "Thử nghiệm",
    spriteKey: "ship-blue",
  },
  {
    id: 102, x: 5, y: 6, vx: -1, vy: 3,
    label: "Tàu B", debugNote: "Bình thường",
    spriteKey: "ship-red",
  },
  {
    id: 103, x: 0, y: 0, vx: 0, vy: 0,
    label: "Trạm", debugNote: "Đối tượng tĩnh",
    spriteKey: "station",
  },
];

function stepObjects(
  source: readonly Particle[],
  dt: number
): readonly Particle[] {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt phải là số hữu hạn không âm");
  }

  return source.map((p) => ({
    ...p,
    x: p.x + p.vx * dt,
    y: p.y + p.vy * dt,
  }));
}

const nextObjects = stepObjects(particles, 0.5);
console.log(nextObjects.map((p) => [p.id, p.x, p.y]));
// [[101, 2, 1.5], [102, 4.5, 7.5], [103, 0, 0]]
console.log(particles[0]?.x); // 1: không sửa input
~~~

Hàm thuần `stepObjects` dễ kiểm thử và không làm thay đổi input. Tuy nhiên, mỗi `map` tạo một object mới cho **mọi** particle, dù `label`, `debugNote`, `spriteKey` và `id` đều không cần tính lại.

Đây là lý do để **thử** một biểu diễn khác. Nhưng chưa đủ cơ sở để khẳng định dạng mới sẽ nhanh hơn; phải tách hiệu ứng của **layout** khỏi hiệu ứng của **thay đổi chính sách cấp phát** khi benchmark.

## 4. Thiết kế biểu diễn hot/cold với ID ổn định

Ta chọn ba vùng thông tin:

1. **Hot:** bốn cột `x`, `y`, `vx`, `vy` liên tiếp, cùng một mảng ID.
2. **Cold:** bảng tra `id → { label, debugNote, spriteKey }`.
3. **Index:** bảng `id → slot` để tìm vị trí trong các cột hot khi cần xem một thực thể cụ thể.

~~~mermaid
flowchart LR
    A["Particle[] nguồn"] --> B["buildWorld"]
    B --> H["Hot: x[], y[], vx[], vy[]"]
    B --> I["Index: id → slot"]
    B --> C["Cold: id → metadata"]
    H --> M["MovementSystem quét theo slot"]
    I --> Q["Query chi tiết theo ID"]
    C --> Q
    H --> Q
~~~

Kiểu dữ liệu:

~~~ts
type HotBuffers = {
  ids: Uint32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
};

type ColdInfo = Readonly<{
  label: string;
  debugNote: string;
  spriteKey: string;
}>;

type World = Readonly<{
  hot: HotBuffers;
  coldById: ReadonlyMap<number, ColdInfo>;
  slotById: ReadonlyMap<number, number>;
}>;
~~~

Lựa chọn `Uint32Array` cho ID đòi hỏi ID là số nguyên từ `0` đến `2^32 − 1`. Nếu ID là UUID hoặc số lớn hơn, cần chọn kiểu biểu diễn khác. Tọa độ dùng `Float64Array` để minh họa phép tính số thực 64 bit; `Float32Array` có thể tiết kiệm bộ nhớ nhưng phải đánh giá sai số cho phép.

### Hàm tạo biểu diễn từ các object

Đoạn mã dưới đây dùng kiểu `Particle` và `particles` đã khai báo ở mục 3.

~~~ts
function buildWorld(source: readonly Particle[]): World {
  const n = source.length;
  const hot: HotBuffers = {
    ids: new Uint32Array(n),
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
  };
  const coldById = new Map<number, ColdInfo>();
  const slotById = new Map<number, number>();

  for (let i = 0; i < n; i++) {
    const p = source[i]!;

    if (!Number.isSafeInteger(p.id) ||
        p.id < 0 || p.id > 0xFFFF_FFFF) {
      throw new Error("ID không nằm trong phạm vi Uint32");
    }
    if (slotById.has(p.id)) {
      throw new Error("ID bị trùng: " + p.id);
    }
    if (![p.x, p.y, p.vx, p.vy].every(Number.isFinite)) {
      throw new Error("Tọa độ/vận tốc phải là số hữu hạn");
    }

    hot.ids[i] = p.id;
    hot.x[i] = p.x;
    hot.y[i] = p.y;
    hot.vx[i] = p.vx;
    hot.vy[i] = p.vy;

    coldById.set(p.id, {
      label: p.label,
      debugNote: p.debugNote,
      spriteKey: p.spriteKey,
    });
    slotById.set(p.id, i);
  }

  return { hot, coldById, slotById };
}

const worldV1 = buildWorld(particles);
console.log(worldV1.hot.x.length);           // 3
console.log(worldV1.coldById.get(101)?.label); // "Tàu A"
~~~

Hàm chuyển đổi có thời gian **O(n)** và cần thêm bộ nhớ cho các cột, index và cold map. `worldV1.hot` có các cột số liên tiếp **trong từng TypedArray**, nhưng không bảo đảm năm cột được đặt sát nhau trong cùng một buffer. Đây là một dạng **Structure of Arrays (SoA)** cho những trường hot.

Nếu hệ thống phải dựng `World` từ `Particle[]` trước mỗi lần tính duy nhất, tổng thời gian có thể **tăng**. Tách thường đáng cân nhắc khi biểu diễn hot được giữ lại cho nhiều bước xử lý hoặc được tạo trực tiếp từ nguồn.

## 5. Vòng lặp nóng không cần metadata lạnh

Khi đã có `HotBuffers`, hệ thống chuyển động chỉ cần bốn cột số. Không phải tra `Map` lấy `label` trong vòng lặp.

~~~ts
function stepOwnedHotInPlace(
  hot: HotBuffers,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt không hợp lệ");
  }

  const n = hot.x.length;
  if (
    hot.ids.length !== n ||
    hot.y.length !== n ||
    hot.vx.length !== n ||
    hot.vy.length !== n
  ) {
    throw new Error("Các cột có độ dài không thống nhất");
  }

  for (let i = 0; i < n; i++) {
    const nextX = hot.x[i]! + hot.vx[i]! * dt;
    const nextY = hot.y[i]! + hot.vy[i]! * dt;

    if (!Number.isFinite(nextX) || !Number.isFinite(nextY)) {
      throw new Error("Vị trí mới vượt giới hạn số hữu hạn");
    }

    hot.x[i] = nextX;
    hot.y[i] = nextY;
  }
}
~~~

Hàm **cố tình sửa buffer đầu vào**. Nó phù hợp nếu tác vụ đang **sở hữu độc quyền quyền ghi** và không có reader nào cần phiên bản cũ. Nếu lỗi xảy ra sau khi cập nhật một số phần tử, buffer có thể đã ở trạng thái cập nhật dở. Khi cần bảo đảm *toàn bộ tick được công bố cùng lúc*, phải tính trên buffer đầu ra riêng, kiểm tra xong rồi mới đưa phiên bản đó tới reader.

### Copy-on-write khi cần giữ snapshot cũ

~~~ts
function stepHotCopy(previous: HotBuffers, dt: number): HotBuffers {
  const next: HotBuffers = {
    ids: previous.ids,
    x: previous.x.slice(),
    y: previous.y.slice(),
    vx: previous.vx,
    vy: previous.vy,
  };

  stepOwnedHotInPlace(next, dt);
  return next;
}

const hotV2 = stepHotCopy(worldV1.hot, 0.5);
const worldV2: World = { ...worldV1, hot: hotV2 };

console.log(worldV1.hot.x[0]); // 1
console.log(worldV2.hot.x[0]); // 2
console.log(worldV2.hot.y[0]); // 1.5
~~~

Chỉ hai cột bị thay đổi `x`, `y` được sao chép; `ids`, `vx`, `vy` được **chia sẻ theo tham chiếu**. Điều này an toàn nếu các cột được chia sẻ không bị writer khác sửa. Nếu có writer thay vận tốc hoặc sắp xếp ID, phải tạo phiên bản thích hợp hoặc sao chép các cột liên quan.

`Readonly<World>` không làm cho `Float64Array` bất biến ở runtime. `TypedArray.subarray()` trả một view cùng buffer, trong khi `TypedArray.slice()` sao chép dữ liệu phần tử. Các reader không thể xem việc có hai tên biến là bằng chứng có hai bản sao bộ nhớ.

## 6. Cold data chỉ được tra khi tác vụ cần

Khi người dùng chọn một thực thể, ta có thể ghép thông tin từ hai vùng qua **ID ổn định**:

~~~ts
type ParticleDetail = Readonly<{
  id: number;
  x: number;
  y: number;
  label: string;
  debugNote: string;
  spriteKey: string;
}>;

function getParticleDetail(world: World, id: number): ParticleDetail {
  const slot = world.slotById.get(id);
  const cold = world.coldById.get(id);

  if (slot === undefined || cold === undefined) {
    throw new Error("Không tìm thấy thực thể");
  }

  return {
    id,
    x: world.hot.x[slot]!,
    y: world.hot.y[slot]!,
    label: cold.label,
    debugNote: cold.debugNote,
    spriteKey: cold.spriteKey,
  };
}

console.log(getParticleDetail(worldV2, 102).x);     // 4.5
console.log(getParticleDetail(worldV2, 102).label); // "Tàu B"
~~~

So với truy cập một object đầy đủ, truy vấn này thêm hai lần tra `Map` và truy cập các cột hot. Đó là **chi phí phải tính** khi quyết định tách. Nếu chỉ 1% thực thể được hiển thị chi tiết mỗi khung hình, tổng lợi ích ở đường hot có thể đáng giá. Nhưng nếu renderer liên tục cần `spriteKey` của **mọi** thực thể, metadata đó không còn cold đối với renderer; có thể cần projection riêng cho tác vụ hiển thị.

Không phải mọi truy vấn cold đều cần `slotById`; nếu chỉ tìm tên hoặc ghi chú, `coldById.get(id)` là đủ. Việc chọn đúng biểu diễn theo từng API đọc giúp tránh các phép ghép không cần thiết.

## 7. Ước lượng bộ nhớ: số học không phải benchmark

Giả sử có **1.000.000 thực thể** và bốn cột `Float64Array` cho vị trí/vận tốc, mỗi phần tử chiếm 8 byte. Payload của các cột số:

\[
1{,}000{,}000 \times 4 \times 8
= 32{,}000{,}000\ \text{byte}
\approx 30{,}52\ \text{MiB}.
\]

Thêm một `Uint32Array` cho ID, mỗi phần tử 4 byte:

\[
1{,}000{,}000 \times 4 = 4{,}000{,}000\ \text{byte}.
\]

Tổng payload của **năm cột** là **36.000.000 byte**, xấp xỉ **34,33 MiB**. Chưa tính header của các buffer, `Map`, chuỗi, object, alignment hoặc bộ nhớ của JavaScript engine.

Vòng cập nhật vị trí ở mục 5 **không cần đọc cột `ids`**, càng không cần truy vấn label. Lượng dữ liệu thực tế đi qua cache/DRAM không thể tính trực tiếp bằng `36 MB` mỗi frame: một số giá trị có thể nằm trong cache; store có hành vi riêng; prefetch, quyền ghi và nhiều luồng có thể làm tổng lưu lượng khác.

Để ước lượng cải thiện của hot/cold cần xét:

- **Kích thước working set** thực của tác vụ đang đo.
- **Số lần quét** và mức tái sử dụng dữ liệu.
- **Chi phí dựng/chuyển đổi** từ dữ liệu gốc.
- **Số truy cập cold** phải thực hiện sau khi tách.
- **Chi phí cập nhật index, bản sao và GC**.
- **Nút thắt thực** là băng thông bộ nhớ, độ trễ, CPU tính toán hay nhánh.

Không có cơ sở để tuyên bố “hot/cold nhanh gấp bốn” chỉ vì 32 byte hot nằm trong một record giả định 128 byte.

## 8. ID, slot và quan hệ nhất quán giữa các cột

Thách thức lớn nhất của cách tách là **duy trì đúng danh tính**. `slot` là vị trí trong mảng; `id` mới là danh tính ổn định của thực thể.

Ví dụ:

~~~text
slot 0 -> id 101 -> "Tàu A"
slot 1 -> id 102 -> "Tàu B"
slot 2 -> id 103 -> "Trạm"
~~~

Nếu xóa ID 102 bằng phương pháp **swap-remove**, ta đưa phần tử cuối (ID 103) vào slot 1 và rút ngắn tất cả các cột:

~~~text
slot 0 -> id 101 -> "Tàu A"
slot 1 -> id 103 -> "Trạm"
~~~

Khi đó phải cập nhật `slotById.get(103)` thành `1`, xóa mapping ID 102, đồng thời làm đúng thao tác trên **mọi cột**. Nếu chỉ chuyển `x` nhưng quên `vx`, chương trình sẽ tính chuyển động của thực thể này bằng vận tốc của thực thể khác.

Bảng bất biến cần kiểm tra:

| Bất biến | Khi nào dễ bị phá |
| --- | --- |
| Mọi cột hot có cùng độ dài | Thêm/xóa phần tử ở một cột nhưng quên cột khác |
| Các trường ở cùng slot thuộc cùng thực thể | Sắp xếp hoặc lọc một cột riêng lẻ |
| `slotById.get(id) = i` thì `ids[i] = id` | Swap-remove hoặc nén mảng chưa cập nhật index |
| Mỗi ID còn hoạt động chỉ xuất hiện một lần | Nhập dữ liệu trùng hoặc tái dùng ID sai |
| Cold metadata ứng với ID đang hoạt động | Quên xóa metadata hoặc làm mới khi thực thể rời world |
| Reader nhìn thấy một phiên bản nhất quán | Công bố thay đổi index trước khi cập nhật tất cả cột |

Nếu các hệ thống bên ngoài giữ slot lâu dài, việc tái sử dụng slot có thể tạo **stale handle**: một handle cũ vô tình trỏ tới thực thể mới. Một số ECS dùng `(slot, generation)` và tăng generation khi tái dùng vị trí. Một thiết kế đơn giản hơn có thể chỉ công bố ID và luôn tra slot mới nhất.

### Vòng đời dữ liệu và khả năng đồng bộ

Khi các vùng hot/cold được cập nhật độc lập, cần nói rõ ai là **nguồn có thẩm quyền**, ai được phép viết và thời điểm cập nhật có hiệu lực. Nếu một hệ thống vừa đọc label từ bản cũ vừa đọc vị trí từ bản mới, kết quả có thể hợp lệ với giao diện nhất quán cuối cùng nhưng không phù hợp với chức năng yêu cầu snapshot cố định.

Nếu cần mọi trường thuộc cùng một thời điểm, nên công bố một `World` mới sau khi cập nhật hoàn tất hoặc dùng phiên bản/watermark tương ứng. Chỉ cập nhật số phiên bản mà không cập nhật dữ liệu dẫn xuất sẽ làm che giấu trạng thái cũ, không giải quyết được nhất quán.

## 9. Liên hệ AoS, SoA, ECS, batch và SIMD

Tách hot/cold và cách lưu AoS/SoA là **hai chiều quyết định**:

| Biểu diễn | Ý tưởng | Khi nào nên cân nhắc |
| --- | --- | --- |
| `Particle[]` đầy đủ | AoS logic, mỗi object chứa mọi trường | Giao diện đọc đầy đủ một thực thể |
| `{ hot, cold }` trong từng object | Tách trách nhiệm logic nhưng vẫn nhiều object | Muốn API rõ, quy mô chưa lớn |
| `HotParticle[]` + `Map<id, ColdInfo>` | Các object hot nhỏ, cold riêng | Cần giữ cấu trúc dễ hiểu, tối ưu vừa phải |
| Cột `TypedArray` + cold map | SoA số liên tiếp theo trường | Quét nhiều phần tử, ít trường, nhiều lần |
| ECS lưu component theo nhóm | System đọc/ghi các component phù hợp | Game, mô phỏng nhiều thực thể và system |

**ECS (Entity–Component–System)** thường phân biệt dữ liệu `Position`, `Velocity`, `Label` theo system cần xử lý. Một MovementSystem chỉ quét `Position` và `Velocity`; DebugSystem chỉ lấy `Label` của thực thể cần quan sát. Nhưng ECS không tự mang lại tính cục bộ: cần xét cách các component thực sự được lưu, chẳng hạn theo archetype/chunk hoặc cột.

**Batch processing** có thể chia dải chỉ số thành các đoạn không chồng lấn, mỗi tác vụ cập nhật một đoạn. Ví dụ:

~~~ts
function stepRange(
  hot: HotBuffers,
  dt: number,
  start: number,
  end: number
): void {
  if (
    !Number.isFinite(dt) || dt < 0 ||
    !Number.isSafeInteger(start) ||
    !Number.isSafeInteger(end) ||
    start < 0 || start > end || end > hot.x.length ||
    hot.y.length !== hot.x.length ||
    hot.vx.length !== hot.x.length ||
    hot.vy.length !== hot.x.length
  ) {
    throw new Error("Khoảng xử lý hoặc dữ liệu không hợp lệ");
  }

  for (let i = start; i < end; i++) {
    hot.x[i] = hot.x[i]! + hot.vx[i]! * dt;
    hot.y[i] = hot.y[i]! + hot.vy[i]! * dt;
  }
}
~~~

Các đoạn `[0, 500)` và `[500, 1000)` không ghi chồng chỉ số. Nhưng khi thật sự chạy nhiều worker trên bộ nhớ dùng chung, còn phải tuân thủ quy tắc chia sẻ và đồng bộ của môi trường; việc chỉ chia index không tự giải quyết mọi vấn đề concurrency. Cần tránh reader quan sát nửa kết quả của một batch nếu hợp đồng yêu cầu tính nguyên vẹn theo frame.

**SIMD (Single Instruction, Multiple Data)** có thể thực hiện một phép tính trên nhiều phần tử số bằng các lane vector. Mảng số liên tiếp thuận lợi cho một số kiểu vector hóa. Tuy nhiên, **việc dùng `TypedArray` không bảo đảm JavaScript engine tạo lệnh SIMD**. Các ràng buộc số học, nhánh, độ căn chỉnh, phụ thuộc và runtime đều ảnh hưởng; benchmark mới giúp kết luận.

## 10. Tách hot/cold không đồng nghĩa với mọi tối ưu khác

Ba khái niệm cần phân biệt:

1. **Hot/cold field splitting:** quyết định trường nào có mặt trên đường xử lý nào và cách đặt chúng theo mẫu truy cập.
2. **Phi chuẩn hóa dữ liệu:** chủ động lưu các giá trị dẫn xuất/bản sao để tối ưu truy vấn, cần bảo vệ tính nhất quán với nguồn có thẩm quyền.
3. **Bất biến và quyền sở hữu:** quyết định ai được sửa một vùng dữ liệu, reader nào cần snapshot và khi nào được công bố phiên bản mới.

Các quyết định có thể kết hợp nhưng không thay thế cho nhau. Ví dụ, ta có thể giữ một đối tượng bất biến làm nguồn nghiệp vụ, chiếu nó sang các mảng hot mutable **do một tác vụ sở hữu độc quyền**, rồi xuất ra snapshot chỉ đọc khi xử lý hoàn tất.

Tính bất biến **không buộc** mỗi phép cộng phải cấp phát một object mới. Một vòng lặp cập nhật buffer riêng có thể vừa đúng vừa nhanh. Ngược lại, chỉ có các mảng số liên tiếp không làm việc chia sẻ bộ nhớ tự động an toàn: `subarray()` có thể giữ bí danh đến cùng buffer, và `Readonly<T>` chỉ được TypeScript kiểm tra tại compile time.

## 11. Khi nào không nên tách?

Một số trường hợp giữ biểu diễn ban đầu đơn giản hơn và hiệu quả hơn:

- Một trang hồ sơ mở **một** người rồi đọc gần như mọi thuộc tính.
- Số thực thể ít, toàn bộ working set nằm gọn trong cache.
- Dữ liệu đến từ JSON, xử lý một lần rồi bỏ; chuyển sang SoA không được tái sử dụng.
- Tác vụ liên tục phải ghép hot và cold cho từng thực thể, làm phát sinh tra cứu `Map` nhiều hơn.
- Tập dữ liệu thường xuyên thêm/xóa/sắp xếp, khiến duy trì các cột và index quá tốn.
- Lợi ích benchmark không ổn định hoặc không đáng so với độ phức tạp thiết kế.

Một `spriteKey` lạnh đối với MovementSystem có thể trở nên nóng khi thay đổi yêu cầu render. Vì vậy, bản đồ truy cập nên được cập nhật khi tính năng hoặc tỷ lệ thao tác thay đổi, không đóng cứng từ ngày đầu triển khai.

**Nguyên tắc:** chọn biểu diễn có chi phí **tổng thể** tốt hơn cho hệ thống, không phải chỉ vòng lặp được chọn làm demo.

## 12. Quy trình đo và kiểm chứng

Giả thuyết: “Tách `x/y/vx/vy` khỏi metadata giúp mô phỏng một triệu thực thể nhanh hơn.” Hãy kiểm chứng theo thứ tự:

1. **Giữ kết quả đúng:** cùng input, cùng `dt`, cùng tính toán, so sánh `x/y` sau mỗi lượt; nếu dùng `Float32` thay `Float64`, xác định sai số cho phép.
2. **So sánh cùng chính sách cấp phát:** `stepObjects` tạo dữ liệu mới phải so với `stepHotCopy`; không lấy kết quả tại chỗ so với object copy rồi kết luận khác biệt chỉ do layout.
3. **Đo chi phí dựng biểu diễn:** nếu nguồn là `Particle[]`, tính cả `buildWorld`, index và cold map. Nếu dữ liệu được tạo trực tiếp dạng cột, ghi rõ giả định.
4. **Đo nhiều số lượt:** một tick so với hàng nghìn tick; chi phí chuyển đổi có thể được hoàn vốn khi tái sử dụng.
5. **Đo hai loại workload:** quét hot; đọc chi tiết số ít và số nhiều; thêm/xóa/sắp xếp thực thể.
6. **Dùng dữ liệu đại diện:** quy mô vượt cache, phân bố vận tốc, loại metadata và tỷ lệ truy vấn cold giống sản phẩm.
7. **Làm nóng JIT và chạy lặp:** không dựa vào một lần; ghi median/phân vị và độ biến thiên.
8. **Quan sát bộ nhớ:** tổng bộ nhớ, cấp phát, GC, cache miss hoặc băng thông khi có công cụ hỗ trợ.
9. **Đo toàn bộ pipeline:** chuyển đổi + truy cập hot + truy vấn cold + đồng bộ/cập nhật index.
10. **Chỉ tối ưu khi đáng giá:** lợi ích phải vượt chi phí bảo trì, rủi ro dữ liệu lệch và giới hạn kỹ thuật.

Bảng cần thu thập:

| Phép đo | AoS object | Hot/cold với TypedArray | Điều muốn biết |
| --- | --- | --- | --- |
| Dựng dữ liệu ban đầu | Thời gian/bộ nhớ | Thời gian/bộ nhớ | Phí chuyển đổi |
| 1 tick cùng chính sách cấp phát | Đo | Đo | Chi phí vòng lặp |
| 1.000 tick | Đo | Đo | Lợi ích tích lũy và GC |
| 1.000 lần xem chi tiết | Đo | Đo | Phí tra metadata |
| Xóa/thêm 10.000 thực thể | Đo | Đo | Phí mapping và compaction |
| Kiểm tra đúng giá trị/ID | Pass/Fail | Pass/Fail | Không đánh đổi tính đúng |

Không có số đo trên môi trường thật thì **không thể khẳng định cấu trúc mới sẽ nhanh hơn theo một tỷ lệ cố định**.

## 13. Lỗi thường gặp

- **Chỉ vì là chuỗi nên cho là cold:** renderer có thể cần `spriteKey` mỗi frame.
- **Chỉ tách object con rồi kỳ vọng số cache miss giảm:** runtime chưa chắc đặt dữ liệu theo layout mong muốn.
- **Quên mapping ID → slot:** xóa/nén mảng có thể ghép tên vật thể này với vị trí vật thể khác.
- **Sắp xếp một cột nhưng quên cột khác:** cùng chỉ số không còn thuộc một thực thể.
- **Đọc `ReadonlyMap` như bằng chứng bất biến runtime:** một alias mutable vẫn có thể thay `Map`.
- **Dùng `subarray()` như thể đó là bản sao:** các view có thể ghi lên cùng buffer.
- **Đo copy với in-place:** sai khác cấp phát làm sai kết luận layout.
- **Bỏ qua đường cold và cập nhật cấu trúc:** tổng hệ thống có thể chậm dù vòng hot nhanh.
- **Không xử lý dữ liệu lỗi giữa batch:** buffer đang cập nhật dở có thể bị công bố.
- **Bỏ qua đối chiếu tính đúng:** dữ liệu lệch cột có thể cho kết quả số học hợp lệ nhưng sai thực thể.

## 14. Bài tập vận dụng

**Bài 1 – Phân loại theo tác vụ.** Một đơn hàng có `id`, `status`, `totalVnd`, `customerName`, `shippingAddress`, `internalNote`. Dashboard quét tổng các đơn đã thanh toán; trang chi tiết mở khi người dùng nhấp một đơn. Trường nào hot/cold với từng chức năng? Trường nào cần làm mới nếu trạng thái thay đổi?

**Bài 2 – Dung lượng phần tử.** Một triệu thực thể có bốn cột `Float64Array` và một cột `Uint32Array`. Tính payload byte và MiB. Đáp án kiểm tra: **36.000.000 byte**, khoảng **34,33 MiB**, chưa tính metadata và overhead.

**Bài 3 – Đổi slot.** `ids = [101, 102, 103]`. Xóa 102 bằng swap-remove: phần tử cuối chuyển vào vị trí 1. Nêu tất cả cột/index cần thay; `slotById.get(103)` phải có kết quả nào?

**Bài 4 – So sánh kết quả.** Với ba particle ở mục 3 và `dt = 0.5`, hãy kiểm tra cả `stepObjects` và `stepHotCopy` cho ID 101: `(2, 1.5)`, ID 102: `(4.5, 7.5)`, ID 103: `(0, 0)`. Xác minh dữ liệu trước cập nhật vẫn nguyên.

**Bài 5 – Double buffering.** Renderer đang đọc frame N, MovementSystem tính frame N+1. Hãy đề xuất hai buffer, thời điểm hoán đổi, quyền ghi/đọc, và cách tránh renderer quan sát dữ liệu chưa hoàn tất.

**Bài 6 – Cold trở thành hot.** Khi renderer bắt đầu đọc `spriteKey` của mọi thực thể mỗi frame, bạn điều chỉnh cách lưu như thế nào? Nêu benchmark cần chạy để xác định việc giữ `spriteKey` riêng có còn đáng giá.

**Bài 7 – Đặt giả thuyết và đo.** Thiết kế phép đo cho AoS và hot/cold trên 100, 10.000 và 1.000.000 thực thể. Phải đo cả dựng world, tick, truy vấn chi tiết, thêm/xóa và bộ nhớ. Nêu một kết quả có thể khiến bạn **không** chọn biểu diễn tách trường.

## Ghi nhớ

**Tách trường thường dùng và trường ít dùng là quyết định theo mẫu truy cập.** Với một vòng lặp xử lý nhiều phần tử trên vài trường số, bố trí các giá trị cần dùng thành những vùng liên tiếp có thể cải thiện locality và hỗ trợ xử lý theo lô; metadata ít dùng có thể nằm ngoài đường nóng. Nhưng lợi ích ấy chỉ có ý nghĩa khi **giữ đúng ngữ nghĩa, ID/slot, phiên bản, quyền sở hữu và độ mới của dữ liệu**.

Dữ liệu đặt gần nhau không tự động làm chương trình nhanh; dữ liệu bị tách ra không tự động bất biến. Hãy bắt đầu từ hợp đồng sử dụng, chọn AoS/SoA hoặc ECS phù hợp, tách xử lý khỏi mô hình, kiểm tra đầu ra và đo toàn bộ pipeline — gồm cả chi phí chuyển đổi và truy vấn cold — trước khi quyết định tối ưu.
