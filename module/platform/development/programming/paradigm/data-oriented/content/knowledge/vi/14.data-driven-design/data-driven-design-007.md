# Cô lập phần cần tối ưu để giữ phần còn lại dễ bảo trì

Trong chương **Thiết kế theo dữ liệu** của **Data-Oriented Programming (DOP)**, một lựa chọn thiết kế quan trọng là **không biến toàn bộ ứng dụng thành mã tối ưu vi mô chỉ vì một số vòng lặp đang chậm**. Phần lớn mã của hệ thống cần được đọc hiểu, kiểm tra, thay đổi quy tắc nghiệp vụ và tích hợp với API. Chỉ một số đường xử lý thực sự cần tối đa hóa thông lượng, giảm độ trễ hay giảm số lần truy cập bộ nhớ.

Chẳng hạn, một game có hàng trăm nghìn thực thể cần cập nhật vị trí mỗi khung hình, nhưng hệ thống quản lý người chơi, phân quyền, lưu lịch sử và cấu hình lại ít khi là nút thắt CPU. Nếu ép cả ứng dụng lưu mọi thứ bằng mảng song song, chỉ số số nguyên và các phép toán trên buffer để phục vụ bước cập nhật vị trí, **chi phí bảo trì và nguy cơ sai lệch dữ liệu có thể lớn hơn lợi ích hiệu năng**.

Một hướng tiếp cận tốt là **khoanh vùng phần nóng (*hot path*), đặt hợp đồng rõ ở ranh giới, cho phép phần nóng dùng biểu diễn tối ưu, còn phần lớn ứng dụng giữ mô hình dễ hiểu**. Cách làm này kết hợp hai mối quan tâm:

- **DOP:** dữ liệu có hợp đồng tường minh, hàm xử lý nhận đầu vào/đầu ra rõ, kiểm soát trạng thái biến đổi và không để những phụ thuộc ẩn lan khắp ứng dụng.
- **Data-Oriented Design (DOD):** chọn bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô hoặc SIMD dựa trên mẫu truy cập thật, nhất là khi đã đo được nút thắt.

**Mục tiêu bài học:** biết tìm phần đáng tối ưu; thiết kế một lớp ranh giới giữa mã nghiệp vụ và kernel hiệu năng cao; chứng minh tính tương đương; đo cả chi phí chuyển đổi dữ liệu; và xác định khi nào nên giữ một thuật toán đơn giản thay vì dùng một tối ưu phức tạp.

## 1. Tối ưu một đoạn mã khác với tối ưu toàn hệ thống

Mục tiêu của một hệ thống thường là đáp ứng **yêu cầu có thể quan sát**, chẳng hạn:

| Yêu cầu | Ví dụ | Chỉ số nên quan sát |
|---|---|---|
| Phản hồi người dùng | Tra cứu hồ sơ hoặc danh sách đơn hàng | Latency p95/p99 của request |
| Tốc độ mô phỏng | Cập nhật vị trí của các thực thể | Thời gian mỗi tick, ticks/giây |
| Xử lý dữ liệu nền | Tổng hợp một triệu bản ghi | Bản ghi/giây, thời gian hoàn thành batch |
| Bộ nhớ | Chạy trên máy có RAM giới hạn | Working set, bộ nhớ đỉnh, lượng cấp phát |
| Chi phí vận hành | Hệ thống cloud nhiều request | CPU/giây, I/O, số máy cần dùng |
| Tính đúng đắn | Không ghi nhầm đơn, không bỏ sót sự kiện | Invariant, tỷ lệ lỗi, tính nhất quán |

Một kernel có thể nhanh hơn nhưng endpoint không nhanh hơn, vì phần lớn thời gian vẫn chờ database hoặc mạng. Một cách tổ chức buffer có thể giảm CPU nhưng tăng đáng kể chi phí tạo snapshot và garbage collection. Một tối ưu làm sai thứ tự sự kiện hoặc tạo data race **không phải là tối ưu hợp lệ**.

Vì vậy cần phân biệt:

1. **Đường nóng của kernel:** đoạn vòng lặp hoặc thuật toán chiếm nhiều thời gian CPU.
2. **Đường nóng của tác vụ:** toàn bộ quy trình thực hiện một công việc, gồm truy vấn, ánh xạ, xử lý và xuất kết quả.
3. **Đường nóng của sản phẩm:** công việc có tác động tới mục tiêu người dùng và SLO thực tế.

Chỉ tối ưu (1) khi nó có cơ hội cải thiện (2) và (3), hoặc khi mục tiêu khác như giảm năng lượng/bộ nhớ đã được xác định.

## 2. Tìm vùng cần tối ưu bằng bằng chứng

Trước khi đổi cấu trúc dữ liệu, hãy thu thập:

- **Trace end-to-end:** request hoặc batch dành bao nhiêu thời gian cho I/O, chờ hàng đợi, xử lý CPU, serialize?
- **CPU profile:** hàm/vòng lặp nào thực sự chiếm thời gian khi workload đại diện?
- **Allocation/GC profile:** có cấp phát quá nhiều object hoặc buffer không? Các đợt GC có làm tăng p99 không?
- **Mẫu truy cập:** đọc mấy trường, theo ID hay quét tuần tự, cập nhật một bản ghi hay cả mảng?
- **Kích thước và phân bố:** N nhỏ hay lớn, dữ liệu nóng/lạnh, tỷ lệ đọc/ghi, số luồng hoặc worker?
- **Điều kiện đúng đắn:** thứ tự, độ chính xác số, phiên bản, phụ thuộc giữa phần tử, quyền ghi và khả năng phục hồi.

Một mô hình định hướng là **định luật Amdahl**. Nếu phần chiếm tỷ lệ `p` thời gian của tác vụ được làm nhanh lên `s` lần, hệ số tăng tốc tổng lý tưởng là:

\[
S_{\mathrm{total}} = \frac{1}{(1-p)+p/s}
\]

Ví dụ kernel chuyển động chiếm **25%** thời gian frame. Nếu kernel nhanh hơn **2 lần**, tăng tốc tổng theo mô hình chỉ là:

\[
S_{\mathrm{total}}=\frac{1}{0.75+0.25/2}\approx1.143
\]

Tức toàn bộ frame nhanh hơn khoảng **14,3%**, không phải 100%. Đây là mô hình đơn giản; `p` phải được đo và kết quả thực còn phụ thuộc contention, GC, đồng bộ và những phần khác bị thay đổi.

**Nguyên tắc:** profile để tìm **vùng đáng tối ưu**, sau đó dùng mô hình phần cứng để tạo giả thuyết; không chọn AoS, SoA hay SIMD theo cảm giác.

## 3. Chia hệ thống thành vùng ổn định và vùng được phép tối ưu

Thiết kế thường có thể chia thành:

| Vùng | Ưu tiên | Cách biểu diễn phù hợp |
|---|---|---|
| **API, UI, quy tắc nghiệp vụ** | Dễ hiểu, rõ quyền, dễ tiến hóa | Kiểu miền, object rõ tên, kết quả có kiểu |
| **Điều phối tác vụ** | Đúng thứ tự, xử lý lỗi, rõ transaction | Command, snapshot, các hàm tường minh |
| **Adapter ranh giới** | Kiểm tra và chuyển biểu diễn, không mất ngữ nghĩa | Parser, projection, chỉ mục ID → vị trí |
| **Hot kernel** | Truy cập bộ nhớ và vòng lặp hiệu quả | Typed array, SoA, chunk, thuật toán chuyên biệt |
| **Adapter đầu ra** | Trả hợp đồng ổn định, không rò layout nội bộ | DTO, snapshot, kết quả xử lý |

```mermaid
flowchart LR
    U["API / nghiệp vụ<br/>mô hình dễ hiểu"] --> V["Validate / chọn snapshot"]
    V --> A["Adapter đầu vào<br/>cột, ID, index"]
    A --> K["Hot kernel<br/>SoA / batch / SIMD nếu phù hợp"]
    K --> O["Adapter đầu ra<br/>kết quả có hợp đồng"]
    O --> U
    T["Profile + benchmark"] -.-> K
    T -.-> A
    T -.-> O
```

**Ranh giới là nơi cách lưu dữ liệu được phép thay đổi.** Kernel có thể từ một vòng lặp TypeScript chuyển sang thư viện native, WebAssembly hoặc một implementation khác mà API/nghiệp vụ vẫn không cần biết offset, alignment và cache line, nếu contract được giữ nguyên.

Không phải ứng dụng nào cũng cần năm class hoặc nhiều tầng kiến trúc. Với bài toán nhỏ, một **hàm adapter** và một **hàm xử lý** có thể là đủ. Mục tiêu là hạn chế sự lan truyền của chi tiết tối ưu, không tạo thêm trừu tượng vô ích.

## 4. Viết hợp đồng ở ranh giới trước khi thay layout

Khi hai phần dùng biểu diễn khác nhau, cần một bản cam kết rõ về:

| Nội dung hợp đồng | Câu hỏi phải trả lời |
|---|---|
| **ID và thứ tự** | ID nào tương ứng với offset nào? Thứ tự có ổn định sau thêm/xóa không? |
| **Dữ liệu đầu vào** | Kiểu, giới hạn, đơn vị, dữ liệu nào đã validate? |
| **Ngữ nghĩa phép tính** | Tính trên snapshot hiện tại hay trạng thái đã cập nhật? |
| **Độ chính xác** | Float32 có đủ không, kết quả có cần giống bit-for-bit không? |
| **Ownership** | Ai được sửa buffer, ai được giữ tham chiếu và đến khi nào? |
| **Thời điểm cập nhật** | Khi nào kernel được tạo lại hoặc đồng bộ với nguồn dữ liệu? |
| **Lỗi** | Xử lý dữ liệu thiếu, NaN, overflow, bản ghi trùng và version lệch thế nào? |
| **Đầu ra** | Chỉ trả kết quả cần thiết hay toàn bộ trạng thái? Có giới hạn số phần tử không? |
| **Khả năng phục hồi** | Nếu kernel lỗi giữa tick, có làm hỏng trạng thái nguồn không? |

Đặc biệt, **dữ liệu trong kernel không được âm thầm trở thành nguồn sự thật thứ hai**. Nếu phần nghiệp vụ sửa vận tốc, máu hoặc trạng thái active, lớp tối ưu phải có cơ chế đồng bộ, tái tạo snapshot hoặc event cập nhật được kiểm soát. Nếu không, hai lớp có thể phản ánh hai phiên bản khác nhau của cùng một thực thể.

Một hợp đồng phù hợp sẽ cho biết **ai có quyền thay đổi giá trị nào**, thời điểm snapshot có hiệu lực và trường hợp dữ liệu được phép trễ.

## 5. Tình huống xuyên suốt: cập nhật chuyển động của thực thể

Giả sử hệ mô phỏng có mô hình miền dễ đọc:

```ts
type Actor = Readonly<{
  id: string;
  displayName: string;
  health: number;
  active: boolean;
  position: Readonly<{ x: number; y: number }>;
  velocity: Readonly<{ x: number; y: number }>;
}>;

type PositionUpdate = Readonly<{
  id: string;
  x: number;
  y: number;
}>;
```

Trong lớp giao diện và nghiệp vụ, `displayName` và `health` có ý nghĩa. Nhưng **mỗi tick chuyển động** chỉ cần:

- ID để trả vị trí theo đúng thực thể;
- `active` để chọn thực thể cần xử lý;
- `position.x/y` và `velocity.x/y` để tính vị trí mới;
- `dt` là thời gian của một bước mô phỏng, dùng cùng đơn vị với vận tốc.

Không có lý do buộc kernel đọc `displayName` hoặc `health` trong mỗi tick. Tuy nhiên, để giữ mô hình API rõ ràng, ta **không cần xóa các trường ấy khỏi `Actor`**; chỉ ánh xạ sang cấu trúc gọn tại ranh giới.

### 5.1. Hợp đồng và xác thực dữ liệu trước khi xử lý

```ts
function validateMotionInput(
  actors: ReadonlyArray<Actor>,
  dt: number
): void {
  if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
    throw new Error("dt phải hữu hạn trong khoảng [0, 1]");
  }
  if (actors.length > 1_000_000) {
    throw new Error("Quá giới hạn số thực thể của ví dụ");
  }

  const ids = new Set<string>();
  for (const actor of actors) {
    if (actor.id.length === 0 || ids.has(actor.id)) {
      throw new Error("ID rỗng hoặc trùng");
    }
    ids.add(actor.id);

    const numbers = [
      actor.position.x, actor.position.y,
      actor.velocity.x, actor.velocity.y,
    ];
    if (!numbers.every(Number.isFinite)) {
      throw new Error("Tọa độ và vận tốc phải hữu hạn");
    }
  }
}
```

Trong ví dụ, các giá trị được giả định thuộc cùng hệ đơn vị; một hệ thống vật lý có thể cần hợp đồng về m/s, giây, pixel hoặc một hệ tọa độ cụ thể. `Number.isFinite` chưa giới hạn trị tuyệt đối, nên **kết quả phép nhân và cộng vẫn có thể overflow** với đầu vào quá lớn. Kernel phía sau có kiểm tra đầu ra hữu hạn trước khi chốt bước tính.

Việc kiểm tra chi tiết miền như `health` có hợp lệ không nên đặt ở **ranh giới tạo/sửa `Actor`**, không bắt kernel chuyển động xác thực lại những trường không dùng. Không để `unknown` từ HTTP hay queue đi thẳng vào kernel và tin rằng TypeScript đã bảo đảm runtime.

## 6. Phiên bản tham chiếu: ưu tiên rõ ràng, dễ kiểm tra

Trước khi tối ưu, giữ một phiên bản dễ hiểu làm **baseline về ngữ nghĩa**:

```ts
function stepReference(
  actors: ReadonlyArray<Actor>,
  dt: number
): PositionUpdate[] {
  validateMotionInput(actors, dt);

  const updates: PositionUpdate[] = [];
  for (const actor of actors) {
    if (!actor.active) continue;

    const x = actor.position.x + actor.velocity.x * dt;
    const y = actor.position.y + actor.velocity.y * dt;
    if (!Number.isFinite(x) || !Number.isFinite(y)) {
      throw new Error("Kết quả chuyển động không hữu hạn");
    }
    updates.push({ id: actor.id, x, y });
  }
  return updates;
}
```

Các ưu điểm của baseline:

- Dễ đọc: phép toán bám sát ý nghĩa nghiệp vụ.
- Không chỉnh sửa `actors` hoặc các object con.
- Đầu ra mới và rõ ID tương ứng.
- Xác định thứ tự kết quả: **giữ thứ tự những actor active trong đầu vào**.
- Dễ tạo test nhỏ, kể cả actor inactive và tọa độ âm.

Baseline không nhất thiết là lựa chọn tốt nhất về tốc độ khi chạy hàng nghìn tick, vì nó duyệt object và tạo object đầu ra mỗi lượt. Nhưng **chính sự rõ ràng** khiến nó có giá trị làm **mẫu chuẩn để so sánh đúng đắn**, kể cả khi production cuối cùng dùng kernel tối ưu.

## 7. Kernel chuyên biệt: SoA và trạng thái được cô lập

Bây giờ giả sử profiler cho thấy phần cập nhật chuyển động thực sự là hotspot với rất nhiều thực thể. Ta có thể dùng **Structure of Arrays (SoA)**:

```text
id:       [id0, id1, id2, ...]
active:   [  1,   0,   1, ...]
x:        [ x0,  x1,  x2, ...]
y:        [ y0,  y1,  y2, ...]
vx:       [vx0, vx1, vx2, ...]
vy:       [vy0, vy1, vy2, ...]
```

Mỗi chỉ số `i` đại diện cho **cùng một actor** ở mọi cột. Các cột số liên tục là ứng viên tốt cho việc quét tuần tự. `displayName` và `health` **không nằm trong kernel**, vì chúng không tham gia phép tính chuyển động.

Để bảo vệ trạng thái khi một bước bị lỗi, ví dụ dùng **hai bộ đệm vị trí**: đọc từ `x/y` hiện tại, ghi sang `nextX/nextY`, chỉ đổi vai trò sau khi toàn bộ bước hoàn thành hợp lệ. Đây là quyết định thiên về **bất biến và khả năng phục hồi**; với bài toán khác, cập nhật in-place có thể nhanh hơn và tiết kiệm bộ nhớ nếu không có phụ thuộc/rollback cần bảo đảm.

```ts
class MotionKernel {
  private readonly ids: string[];
  private readonly active: Uint8Array;
  private readonly vx: Float64Array;
  private readonly vy: Float64Array;
  private x: Float64Array;
  private y: Float64Array;
  private nextX: Float64Array;
  private nextY: Float64Array;

  // Chỉ nhận snapshot đã được validate tại ranh giới.
  constructor(actors: ReadonlyArray<Actor>) {
    const n = actors.length;
    this.ids = new Array<string>(n);
    this.active = new Uint8Array(n);
    this.x = new Float64Array(n);
    this.y = new Float64Array(n);
    this.vx = new Float64Array(n);
    this.vy = new Float64Array(n);
    this.nextX = new Float64Array(n);
    this.nextY = new Float64Array(n);

    for (let i = 0; i < n; i++) {
      const actor = actors[i];
      this.ids[i] = actor.id;
      this.active[i] = actor.active ? 1 : 0;
      this.x[i] = actor.position.x;
      this.y[i] = actor.position.y;
      this.vx[i] = actor.velocity.x;
      this.vy[i] = actor.velocity.y;
    }
  }

  advance(dt: number): void {
    if (!Number.isFinite(dt) || dt < 0 || dt > 1) {
      throw new Error("dt không hợp lệ");
    }
    for (let i = 0; i < this.ids.length; i++) {
      const x = this.active[i] === 1
        ? this.x[i] + this.vx[i] * dt
        : this.x[i];
      const y = this.active[i] === 1
        ? this.y[i] + this.vy[i] * dt
        : this.y[i];
      if (!Number.isFinite(x) || !Number.isFinite(y)) {
        // Chưa swap: snapshot hiện tại vẫn nguyên vẹn.
        throw new Error("Bước chuyển động không hợp lệ");
      }
      this.nextX[i] = x;
      this.nextY[i] = y;
    }

    const oldX = this.x;
    const oldY = this.y;
    this.x = this.nextX;
    this.y = this.nextY;
    this.nextX = oldX;
    this.nextY = oldY;
  }

  exportPositions(): PositionUpdate[] {
    const updates: PositionUpdate[] = [];
    for (let i = 0; i < this.ids.length; i++) {
      if (this.active[i] !== 1) continue;
      updates.push({
        id: this.ids[i],
        x: this.x[i],
        y: this.y[i],
      });
    }
    return updates;
  }
}
```

**Đọc đúng phạm vi:** trong `advance`, hot loop chỉ chạm các cột `active`, `x`, `y`, `vx`, `vy` và hai buffer đầu ra. Mã không đụng tới tên hay máu. Vòng lặp có nhánh, hai lần ghi và kiểm tra `Number.isFinite`; không nên khẳng định đã tối ưu tuyệt đối hoặc chắc chắn tự vector hóa. Đây là một **biến thể để benchmark**, không phải kết luận về hiệu năng.

**Biên giới quyền sở hữu:** buffer bên trong được giữ kín qua API lớp, không trả trực tiếp cho consumer. `exportPositions` tạo object mới, không cấp quyền sửa `x/y`. Từ khóa `private` của TypeScript không phải ranh giới bảo mật chống mã JavaScript không đáng tin; chỉ nên coi đây là tổ chức quyền sở hữu **giữa các module tin cậy**. Khi cần an toàn hơn, tổ chức module hoặc vùng thực thi cô lập theo yêu cầu sản phẩm.

## 8. Adapter là điểm đổi biểu diễn, không phải nơi thay đổi nghiệp vụ

Khi sử dụng kernel, lớp điều phối có thể:

1. Nhận một snapshot `Actor` hợp lệ.
2. Chuyển snapshot thành các cột **một lần**.
3. Chạy nhiều bước bằng `advance` mà không chuyển qua lại thành object mỗi tick.
4. Chỉ xuất kết quả khi consumer cần.
5. Ghép kết quả về dữ liệu miền hoặc một response DTO theo ID.

```mermaid
flowchart TD
    A["Snapshot Actor có hợp đồng"] --> B["validateMotionInput"]
    B --> C["Tạo MotionKernel một lần"]
    C --> D["advance(dt) nhiều tick"]
    D --> E{"Có cần xuất kết quả?"}
    E -->|"Chưa"| D
    E -->|"Có"| F["exportPositions"]
    F --> G["Đối chiếu ID / cập nhật read model"]
    G --> H["API, UI, lưu trạng thái"]
```

Phần nghiệp vụ không cần biết vị trí `i` trong `Float64Array`. Nó nhận các `PositionUpdate` có ID, x, y như trước. Nếu layout nội bộ thay đổi, consumer vẫn dùng hợp đồng ổn định.

### 8.1. Ghép kết quả trở lại mô hình miền

```ts
function applyPositionUpdates(
  actors: ReadonlyArray<Actor>,
  updates: ReadonlyArray<PositionUpdate>
): Actor[] {
  const byId = new Map<string, PositionUpdate>();
  for (const update of updates) {
    if (byId.has(update.id) ||
        !Number.isFinite(update.x) ||
        !Number.isFinite(update.y)) {
      throw new Error("Bản cập nhật trùng ID hoặc tọa độ sai");
    }
    byId.set(update.id, update);
  }

  const remaining = new Set(byId.keys());
  const result = actors.map((actor) => {
    const update = byId.get(actor.id);
    if (update === undefined) return actor;
    if (!actor.active) {
      throw new Error("Không được đổi vị trí actor inactive");
    }
    remaining.delete(actor.id);
    return {
      ...actor,
      position: { x: update.x, y: update.y },
    };
  });
  if (remaining.size > 0) {
    throw new Error("Có cập nhật cho ID không tồn tại");
  }
  return result;
}
```

Adapter **không tự cho phép** ghi vào nguồn sự thật trong môi trường đa người dùng hoặc nhiều thread. Nếu dữ liệu gốc đã thay đổi từ lúc tạo kernel, cần kiểm tra version/snapshot trước khi chốt; nếu không, `applyPositionUpdates` có thể ghi đè vị trí mới hơn.

Ví dụ này cũng **không cho phép cập nhật active hoặc velocity trong một session đang chạy**: nếu giá trị đó thay đổi, hệ thống phải khởi tạo lại kernel hoặc bổ sung một API cập nhật có kiểm chứng và chỉ mục theo ID. Không nên cho consumer sửa trực tiếp các cột rồi hy vọng mọi view giữ đúng.

### 8.2. Khi nào cần ánh xạ ID → offset?

Kernel hiện quét tất cả actor theo thứ tự cố định, không cần tra ID để tính mỗi tick. Nếu muốn xử lý lệnh `SetVelocity(actorId, ...)`, có thể duy trì thêm `Map<string, number>` từ ID sang offset. Nhưng chỉ mục này có **chi phí bộ nhớ và duy trì khi thêm/xóa/di chuyển**, nên đừng thêm khi chưa có nhu cầu point update. Việc xuất kết quả trong ví dụ dùng mảng `ids` theo cùng chỉ số, không cần map ngược mỗi phần tử.

## 9. Kiểm thử tính tương đương trước khi đo tốc độ

Điều kiện đầu tiên của một tối ưu là **kết quả vẫn đúng theo hợp đồng**.

```ts
const sampleActors: Actor[] = [
  {
    id: "a",
    displayName: "Nhân vật A",
    health: 100,
    active: true,
    position: { x: 10, y: 20 },
    velocity: { x: 2, y: -4 },
  },
  {
    id: "b",
    displayName: "Nhân vật B",
    health: 80,
    active: false,
    position: { x: -5, y: 3 },
    velocity: { x: 100, y: 100 },
  },
  {
    id: "c",
    displayName: "Nhân vật C",
    health: 60,
    active: true,
    position: { x: -1, y: 0 },
    velocity: { x: 0, y: 3 },
  },
];

const dt = 0.5;
const expected = stepReference(sampleActors, dt);

validateMotionInput(sampleActors, dt);
const kernel = new MotionKernel(sampleActors);
kernel.advance(dt);
const actual = kernel.exportPositions();

if (expected.length !== actual.length) {
  throw new Error("Số thực thể trả về không khớp");
}
for (let i = 0; i < expected.length; i++) {
  if (expected[i].id !== actual[i].id ||
      !Object.is(expected[i].x, actual[i].x) ||
      !Object.is(expected[i].y, actual[i].y)) {
    throw new Error("Kernel khác kết quả tham chiếu");
  }
}
console.log(actual);
// a -> { x: 11, y: 18 }
// c -> { x: -1, y: 1.5 }
```

Đoạn kiểm thử thể hiện:

- Actor **inactive** không được xuất thành cập nhật.
- Các actor active được giữ thứ tự theo snapshot.
- Với biểu thức giống nhau trên `Float64` và dữ liệu nhỏ, có thể kiểm tra giá trị chính xác.
- Không cần đem `displayName` hoặc `health` vào kernel để duy trì những trường ấy trong mô hình miền.

**Bài kiểm thử bổ sung cần có:** mảng rỗng, ID trùng, thiếu/không hợp lệ dữ liệu số, `dt` âm hoặc lớn hơn 1, nhiều bước liên tiếp, kết quả vượt miền số hữu hạn, actor đổi trạng thái sau snapshot, và lỗi xuất kết quả giữa các giai đoạn. Nếu một biến thể đổi sang `Float32`, phép so sánh số học phải sử dụng hợp đồng sai số phù hợp; không coi giảm độ chính xác là tối ưu tương đương mặc định.

## 10. Chi phí chuyển đổi: tối ưu kernel chưa chắc tối ưu tác vụ

Giả sử có `K` tick giữa hai lần phải tạo lại snapshot và xuất kết quả. Một mô hình chi phí đơn giản là:

\[
C_{\mathrm{kernel\,path}} =
C_{\mathrm{import}} + K\,C_{\mathrm{tick\,hot}} + C_{\mathrm{export}}
\]

Trong khi một triển khai tham chiếu có chi phí đại diện:

\[
C_{\mathrm{reference\,path}} = K\,C_{\mathrm{tick\,reference}}
\]

Ở đây:

- `C_import`: thời gian kiểm tra/chuyển dữ liệu sang các cột.
- `C_tick_hot`: chi phí mỗi lần `advance`, gồm các thao tác đọc/ghi buffer.
- `C_export`: thời gian tạo kết quả có ID ở ranh giới ngoài.
- `C_tick_reference`: chi phí của một bước triển khai tham chiếu **theo đúng hợp đồng tác vụ được đo**, có thể bao gồm áp dụng cập nhật vào trạng thái giữa các tick.

**Đây không phải hai công thức benchmark tương đương theo mặc định:** cần bảo đảm cả hai đường thực sự tiến trạng thái qua `K` tick và tạo cùng kết quả cuối. Nếu một phía chỉ tạo list update mà không áp dụng vào state, còn phía kia tiếp tục mô phỏng, phép so sánh không hợp lệ.

### Ví dụ số học giả định

Giả sử khi thử trên một workload:

| Thành phần | Chi phí giả định |
|---|---:|
| Import SoA một lần | 4 ms |
| Hot tick | 0,4 ms |
| Export kết quả | 3 ms |
| Reference tick có cập nhật trạng thái | 1 ms |

Với **một tick**, đường kernel tốn khoảng `4 + 0,4 + 3 = 7,4 ms`, trong khi đường tham chiếu chỉ khoảng `1 ms`. Với **100 tick**, đường kernel tốn `4 + 100 × 0,4 + 3 = 47 ms`, so với `100 ms` của đường tham chiếu. Các số chỉ **minh họa sự khấu hao chi phí**, không phải kết quả đo trên một nền tảng thật.

Khi phải import/export **mỗi tick**, lợi ích sẽ khác. Khi số actor nhỏ, các buffer phụ và chuyển đổi có thể còn đắt hơn bản object. **Một hot path hợp lý phải có vòng đời dữ liệu phù hợp**, chứ không chỉ có vòng lặp trông gọn.

## 11. Ownership, mutation và snapshot phải được thiết kế cùng tối ưu

Giữ kernel ở trạng thái mutable để không cấp phát trên mỗi tick có thể hợp lý trong vùng nhỏ được kiểm soát. Nhưng rủi ro lớn nhất là **một phần khác của hệ thống sửa dữ liệu giữa chừng** hoặc consumer giữ tham chiếu tới buffer đã được tái sử dụng.

| Quy tắc | Lý do |
|---|---|
| Kernel sở hữu buffer và không trả tham chiếu mutable | Tránh caller sửa hoặc ghi đè trạng thái đang dùng |
| Adapter chịu trách nhiệm chuyển bản ghi và đối chiếu ID | Không để offset và layout rò ra API |
| Chỉ commit kết quả khi bước xử lý hợp lệ | Tránh xuất trạng thái dở dang khi lỗi |
| Có version hoặc snapshot boundary trước khi ghi ngược | Không ghi đè thay đổi mới từ nguồn |
| Thay đổi topology/active/velocity qua API được kiểm soát | Tránh cột và chỉ mục lệch nhau |
| Khi đa luồng, công bố quyền đọc/ghi của từng system | Tránh data race và kết quả không nhất quán |

**Double buffering** trong ví dụ bảo đảm một bước thất bại trước khi swap không thay đổi các mảng vị trí hiện tại. Nó không tự bảo vệ mọi tình huống: có thể phát sinh lỗi sau khi kernel chốt nhưng trước khi dữ liệu được ghi vào kho; transaction giữa nhiều thành phần vẫn cần cơ chế riêng.

Ngược lại, nếu mỗi tick độc lập theo từng phần tử, không cần rollback và chỉ có một owner, cập nhật **in-place** có thể là phương án đáng benchmark. Khi tối ưu này được thực hiện, phải ghi rõ lý do bỏ double buffer và bổ sung test tương ứng.

## 12. Một vùng tối ưu nên có bao nhiêu quyền?

Nguyên tắc **ít quyền nhất** không chỉ áp dụng cho bảo mật mà còn hữu ích trong thiết kế:

1. Kernel chuyển động **không cần database, network hoặc logger** trong vòng lặp.
2. Nó không cần biết user đang đăng nhập hoặc tên hiển thị.
3. Nó chỉ cần một bộ dữ liệu số hợp lệ, `active` và `dt`.
4. Nó chỉ ghi buffer vị trí do chính nó sở hữu.
5. Nó trả kết quả theo hợp đồng hoặc phát sinh lỗi có thể xử lý tại lớp điều phối.

Nhờ vậy, việc thay một thuật toán, thêm SIMD hoặc chạy kernel dưới dạng worker sẽ không bắt logic nghiệp vụ thay đổi. **Ít phụ thuộc giúp cô lập rủi ro**: dễ so sánh với baseline, dễ thử các phiên bản, dễ rollback.

Không nhất thiết phải biến mọi hàm thành pure function tuyệt đối. Một kernel có mutable buffer được giới hạn quyền sở hữu vẫn tương thích với tư duy DOP nếu **ranh giới trạng thái rõ, bất biến được giữ và đầu vào/đầu ra có hợp đồng tường minh**.

## 13. Chọn tối ưu đúng mức: thuật toán, layout hay đa luồng?

Không phải mọi nút thắt đều cần SoA hoặc SIMD. Trình tự chọn lựa thường là:

| Vấn đề đo được | Thử giải pháp trước | Khi nào cần tối ưu sâu hơn? |
|---|---|---|
| Tra ID bằng quét toàn bộ mảng | Chỉ mục theo ID / thuật toán phù hợp | Khi lookup đã đúng thuật toán nhưng cache/metadata còn chi phối |
| Truy vấn lặp N+1 tới database | Batch query, join có chọn lọc, index | Khi CPU xử lý kết quả vẫn là hotspot |
| Quét một trường số trong nhiều record | Chọn cột cần dùng, SoA / columnar | Khi kernel đủ lớn và chi phí chuyển đổi được khấu hao |
| Mỗi tick tạo nhiều object trung gian | Buffer tái sử dụng hoặc snapshot có kiểm soát | Khi allocation/GC thực sự là nút thắt |
| Nhiều pha xử lý cùng component | Chọn fusion/fission theo read/write sets | Khi locality hoặc vectorization còn là giới hạn |
| CPU xử lý một phép toán đều đặn trên mảng | Batch, vectorization/SIMD nếu nền tảng hỗ trợ | Sau khi đo phiên bản scalar và kiểm tra độ chính xác |
| Một core không đủ throughput | Phân vùng công việc độc lập, nhiều worker | Khi đã xét contention, memory bandwidth và chi phí điều phối |

**Tối ưu thuật toán thường đứng trước tối ưu hằng số.** Ví dụ một triệu lần tra theo ID bằng `O(n)` có thể cần đổi sang index, thay vì cố tăng tốc vòng quét tuyến tính bằng SIMD.

Đặc biệt với CPU hiện đại, **AoS không luôn chậm hơn SoA** và **typed array không tự bảo đảm SIMD**. Cache line, prefetcher, compiler/JIT, GC, layout vật lý, kích thước dữ liệu và phân bố truy cập đều ảnh hưởng kết quả. Những mô hình phần cứng hữu ích để đặt giả thuyết, không để dự đoán chắc thắng.

## 14. Cô lập system theo ECS nhưng giữ phần nghiệp vụ độc lập

Trong **Entity Component System (ECS)**, một ví dụ về read/write sets:

```text
MovementSystem:
  READ: Position, Velocity
  WRITE: NextPosition

DamageSystem:
  READ: Health, IncomingDamage
  WRITE: NextHealth

InventorySystem:
  READ: Inventory, ItemDefinition
  WRITE: InventoryCommands
```

Nếu `MovementSystem` là hotspot, chỉ system này có thể chuyển sang layout SoA/chunk tối ưu. Phần Inventory hoặc hội thoại vẫn giữ mô hình thuận tiện cho nghiệp vụ. Scheduler có thể chạy những system phù hợp theo tập component, trong khi adapter xuất dữ liệu về API/gameplay.

**Cảnh báo:**

- Nếu `Position` nằm trong hai hệ thống, cần xác định khi nào system render đọc vị trí mới.
- Thêm/xóa entity hoặc đổi archetype có thể làm **offset của component thay đổi**; chỉ mục entity → offset phải được cập nhật.
- Hai system có ghi cùng component không được mặc định chạy song song an toàn.
- Nếu chỉ một tỷ lệ rất nhỏ entity có damage, dùng **danh sách sự kiện theo ID** có thể phù hợp hơn quét toàn bộ component; đó là thay đổi **thuật toán**, không chỉ layout.
- Một system được tối ưu cho dữ liệu liên tục vẫn có thể bị giới hạn bởi đồng bộ, GPU, I/O hoặc các system khác.

ECS giúp diễn đạt **nhóm dữ liệu mà system thực sự cần**, nhưng không phải mọi ứng dụng phải chuyển toàn bộ kiến trúc sang ECS để cô lập một hot path.

## 15. Kiểm thử nhiều lớp cho vùng tối ưu

Chỉ benchmark tốc độ không đủ. Hãy có những lớp kiểm tra khác nhau:

| Mức kiểm tra | Điều cần chứng minh |
|---|---|
| **Unit test hợp đồng** | Đầu vào hợp lệ, ID đúng, actor inactive, dt và kết quả có kiểu đúng |
| **Differential test** | Reference và kernel trả kết quả tương đương trên cùng snapshot |
| **Property-based test** | Với nhiều dữ liệu hợp lệ tự sinh, các bất biến luôn đúng |
| **Boundary test** | Rỗng, trùng ID, NaN/Infinity, giới hạn kích thước, overflow |
| **Lifecycle test** | Nhiều tick, rebuild kernel, thay đổi active/velocity, snapshot/version |
| **Concurrency test** | Không data race, không đọc snapshot dở dang, không ghi đè phiên bản |
| **API/contract test** | Cấu trúc nội bộ thay đổi nhưng DTO/command bên ngoài vẫn đúng |
| **Performance regression** | So sánh baseline trên workload đại diện, có phân bố và ngân sách |

### Test hai tick và áp dụng kết quả ngược về miền

```ts
function updateActorsFromStep(
  actors: ReadonlyArray<Actor>,
  dt: number
): Actor[] {
  return applyPositionUpdates(
    actors,
    stepReference(actors, dt)
  );
}

let referenceActors: Actor[] = sampleActors;
const multiKernel = new MotionKernel(sampleActors);
for (let tick = 0; tick < 3; tick++) {
  referenceActors = updateActorsFromStep(referenceActors, 0.25);
  multiKernel.advance(0.25);
}

const expectedAfterThree = referenceActors
  .filter((actor) => actor.active)
  .map((actor) => ({
    id: actor.id,
    x: actor.position.x,
    y: actor.position.y,
  }));
const actualAfterThree = multiKernel.exportPositions();

if (expectedAfterThree.length !== actualAfterThree.length) {
  throw new Error("Số cập nhật sau nhiều tick không khớp");
}
for (let i = 0; i < expectedAfterThree.length; i++) {
  if (expectedAfterThree[i].id !== actualAfterThree[i].id ||
      !Object.is(expectedAfterThree[i].x, actualAfterThree[i].x) ||
      !Object.is(expectedAfterThree[i].y, actualAfterThree[i].y)) {
    throw new Error("Trạng thái sau nhiều tick không tương đương");
  }
}
```

Ở đây baseline **thực sự cập nhật trạng thái giữa các tick** bằng cách tạo actor mới và ghép vị trí theo ID. Đây là điểm quan trọng: không được so sánh kernel chạy nhiều bước với hàm reference chỉ liên tục tính từ snapshot ban đầu rồi kết luận “kernel đúng và nhanh”.

Nếu đổi thuật toán tính số hoặc chạy song song, kết quả số thực có thể khác ở vài bit do thứ tự tính; cần quy định **mức sai số cho phép** theo ngữ nghĩa sản phẩm. Đừng nới dung sai đến mức che giấu sai lệch nghiệp vụ.

## 16. Benchmark: đo kernel và đo toàn hệ thống riêng rẽ

Một chiến lược đo có hai tầng:

**Tầng 1 — Microbenchmark kernel:** khởi tạo dữ liệu ngoài phần đo, chạy nhiều tick, tiêu thụ đầu ra, ghi lại thời gian cho `advance`; đo riêng chi phí buffer/GC. Tầng này kiểm tra giả thuyết về locality và vòng lặp.

**Tầng 2 — Benchmark cùng hợp đồng tác vụ:** tính cả validate, tạo kernel, đồng bộ nguồn, chạy K tick, export/apply, serialize hoặc ghi dữ liệu. Chỉ tầng này trả lời câu hỏi thay đổi kiến trúc có làm **tác vụ thật** tốt hơn không.

### Khung thử minh họa cho đường kernel

```ts
import { performance } from "node:perf_hooks";

function timeHotTicks(
  actors: ReadonlyArray<Actor>,
  dt: number,
  count: number
): Readonly<{ ticksMs: number; exportMs: number; checksum: number }> {
  if (!Number.isSafeInteger(count) || count <= 0) {
    throw new Error("count phải là số nguyên dương");
  }
  validateMotionInput(actors, dt);

  // Không đưa import vào phần thời gian đo kernel.
  const kernel = new MotionKernel(actors);
  const start = performance.now();
  for (let i = 0; i < count; i++) {
    kernel.advance(dt);
  }
  const ticksMs = performance.now() - start;

  const exportStart = performance.now();
  const positions = kernel.exportPositions();
  const exportMs = performance.now() - exportStart;
  const checksum = positions.reduce(
    (sum, p) => sum + p.x + p.y, 0
  );
  return { ticksMs, exportMs, checksum };
}
```

Hàm trên chỉ đo riêng `ticksMs` và `exportMs`; thời gian import chưa được báo, và **không có kết quả đo nào được cung cấp trong bài**. Nó chưa phải bộ benchmark sản xuất: cần warm-up, nhiều run độc lập, đổi thứ tự so sánh, theo dõi GC và bảo đảm mỗi run bắt đầu từ cùng snapshot. `checksum` giúp kết quả được sử dụng, nhưng không thay xác minh kết quả đầy đủ.

Đặc biệt, benchmark không được để một phiên bản có đầu vào đã được validate/chuyển đổi từ trước còn phiên bản khác phải làm tất cả bước chuẩn bị bên trong vùng đo nếu mục tiêu là so sánh **end-to-end**. Khi chọn microbenchmark, cần nói rõ **chi phí nào bị loại khỏi phép đo**.

### Các trục thử nghiệm quan trọng

| Biến | Trường hợp nên thử | Câu hỏi |
|---|---|---|
| Số thực thể | 100, 10.000, 1.000.000 | Khi nào conversion đáng giá? |
| Số tick giữa hai lần export | 1, 10, 100, 1.000 | Import/export có được khấu hao? |
| Tỷ lệ active | 1%, 50%, 100% | Có nên quét mọi phần tử hay index active subset? |
| Layout | Object, SoA, chunk | Lợi ích từ layout hay từ thuật toán? |
| Buffer | In-place, double buffer | Đúng đắn, rollback, byte ghi và memory |
| Độ chính xác | Float64 hoặc Float32 khi hợp đồng cho phép | Đổi precision có tác động thế nào? |
| Runtime | JIT/engine/CPU đích | Kết quả có giữ khi chuyển môi trường không? |
| Cập nhật dữ liệu nguồn | Hiếm hay thường xuyên | Chi phí rebuild/index/sync bao nhiêu? |

**Median không kể toàn bộ câu chuyện.** Nếu SLO nhắm tới p99, đo cả độ trễ đuôi, GC, biến thiên do OS và sức ép bộ nhớ. Một hot kernel nhanh hơn nhưng gây những đợt đồng bộ dài có thể làm trải nghiệm xấu đi.

## 17. Tối ưu có thể làm chi phí bảo trì tăng ở đâu?

| Thay đổi | Lợi ích tiềm năng | Chi phí và rủi ro |
|---|---|---|
| Dùng các cột `Float64Array` | Quét tuyến tính, bớt trường không liên quan | Khó thêm/xóa, phải giữ cùng offset giữa cột |
| Dùng buffer tái sử dụng | Giảm cấp phát/GC | Cần hợp đồng ownership và thời điểm buffer còn hiệu lực |
| Dùng chỉ mục `id → offset` | Point update theo ID nhanh | Bảo trì khi xóa/swap/chuyển archetype |
| Dùng SIMD/native/WASM | Thông lượng số học có thể tốt hơn | Build, test đa nền tảng, chi phí chuyển dữ liệu, sai số |
| Dùng multithreading | Tận dụng nhiều core cho workload độc lập | Race, false sharing, contention, scheduling |
| Caching/read model | Giảm truy vấn lặp hoặc chuyển đổi | Version, invalidation, stale data, tăng RAM |
| Dùng code generation | Giảm boilerplate ở nhiều kernel cùng quy tắc | Khó debug, rủi ro mismatch schema và bảo trì generator |

Đánh đổi hợp lý khi **lợi ích đo được vượt chi phí toàn vòng đời**: phát triển, lỗi production, kiểm thử, onboarding, khả năng refactor và thời gian xử lý sự cố.

**Chỉ tối ưu ở nơi đã khoanh vùng** giúp phần còn lại của hệ thống không phải hiểu tất cả những đánh đổi này. Đổi một layout nội bộ không bắt cả API, model miền và hệ thống lưu trữ thay đổi đồng loạt.

## 18. Dấu hiệu đang tối ưu quá rộng hoặc quá sớm

Những dấu hiệu đáng cảnh giác:

1. Một thay đổi để tăng tốc vòng cập nhật vị trí buộc hàng chục module khác chuyển từ ID sang offset.
2. Mọi entity đều phải lưu bằng mảng số dù phần lớn nghiệp vụ truy cập bản ghi theo ID và ít khi quét.
3. Các hàm API nhận trực tiếp `Float64Array`, offset và chunk ID dù consumer chỉ cần vị trí.
4. Người phát triển không thể giải thích khi nào buffer bị đổi hoặc ai đang sở hữu nó.
5. Không còn phiên bản tham chiếu đơn giản để so sánh đúng đắn.
6. “Nhanh hơn” được khẳng định từ một benchmark micro nhưng không có số đo cho latency tổng.
7. Hai nguồn trạng thái song song cần được đồng bộ bằng những lệnh cập nhật phân tán, không rõ bên nào quyết định.
8. Tối ưu yêu cầu đổi kiểu số và làm mất chính xác nhưng không được coi là thay đổi hợp đồng.
9. Không thể rollback tối ưu mà không phá vỡ dữ liệu của các module khác.
10. Chi phí tạo/chuyển đổi/cấp phát lớn hơn lợi ích kernel, nhất là với dữ liệu nhỏ hoặc chỉ xử lý một lần.

Nếu gặp các dấu hiệu này, giải pháp không nhất thiết là từ bỏ hiệu năng. Hãy **đưa tối ưu về sau một ranh giới nhỏ hơn**, đo lại, hoặc chọn phương án ít xâm lấn hơn.

## 19. Quy trình tối ưu mà vẫn dễ bảo trì

Một quy trình thực tế:

1. **Định nghĩa mục tiêu:** SLO, throughput, RAM, CPU và điều kiện đúng đắn.
2. **Đo baseline:** trace end-to-end, profile hotspot, đo phân bố thời gian và số lượng dữ liệu.
3. **Chọn phạm vi nhỏ nhất:** một vòng lặp, một system, một batch hoặc một thuật toán cụ thể.
4. **Ghi hợp đồng:** input/output, ID, đơn vị, quyền ghi, trạng thái, version, trường hợp lỗi.
5. **Giữ implementation tham chiếu:** ưu tiên dễ hiểu và test được với dữ liệu nhỏ.
6. **Thiết kế adapter:** chỉ đổi biểu diễn ở ranh giới, không đưa offset/buffer ra API công khai.
7. **Tạo kernel tối ưu:** chọn thuật toán và layout từ read/write sets; tránh I/O hoặc logic nghiệp vụ không cần thiết.
8. **Kiểm tra tương đương:** unit, differential, property-based và boundary tests; xác minh nhiều tick.
9. **Đo đủ vòng đời:** import, K lần xử lý, export, allocation, GC và end-to-end; thử nhiều kích thước.
10. **Đánh giá bảo trì:** ai sở hữu index, ai cập nhật source, có thể debug và rollback không?
11. **Chỉ triển khai khi đáng giá:** tối ưu phải giải quyết nút thắt thực mà không phá hợp đồng.
12. **Giám sát và xem xét lại:** workload, phiên bản runtime và phần cứng có thể thay đổi, khiến lựa chọn cũ không còn phù hợp.

## 20. Những nhầm lẫn thường gặp

**“Data-Oriented Design nghĩa là mọi module phải dùng SoA.”** Không. DOD là cách ra quyết định theo mẫu truy cập. Module nghiệp vụ ít chịu áp lực hiệu năng có thể tiếp tục dùng object/record rõ ràng.

**“Phần chậm nhất luôn đáng tối ưu.”** Chưa chắc. Phải xét phần đó chiếm bao nhiêu thời gian tổng và có quan trọng với SLO không.

**“Cô lập hot path nghĩa là sao chép dữ liệu mỗi lần gọi.”** Không. Có thể nhập một snapshot một lần, xử lý nhiều tick và xuất khi cần; vòng đời là phần của thiết kế.

**“Có adapter thì không còn sai lệch dữ liệu.”** Không. Adapter vẫn cần kiểm tra version, ID, ownership và thời điểm đồng bộ.

**“Không nên có mutable state trong DOP.”** DOP ưu tiên biểu diễn rõ và kiểm soát mutation; mutable buffer có owner giới hạn trong kernel vẫn có thể hợp lý.

**“Typed array sẽ luôn nhanh hơn object.”** Không. Lợi ích phụ thuộc runtime, số lượng, mẫu truy cập, dữ liệu nằm trong cache và chi phí chuyển đổi.

**“Dùng SoA là tự động SIMD.”** Không. Compiler/JIT, kiểu dữ liệu, phụ thuộc và kiến trúc quyết định có vector hóa được không.

**“Khởi tạo kernel từ snapshot là đủ để đồng bộ vĩnh viễn.”** Không. Thay đổi active, velocity, topology hoặc version phải được chuyển vào kernel đúng cách.

**“Có benchmark kernel nhanh hơn là đã tối ưu thành công.”** Không. Cần test đúng đắn và đo end-to-end, gồm import/export và rủi ro vận hành.

**“Tối ưu càng rộng càng mang lại nhiều lợi ích.”** Không. Tối ưu rộng có thể tạo coupling và chi phí bảo trì cao; cô lập nơi cần thiết thường an toàn hơn.

## 21. Bài tập áp dụng

### Tình huống A — API đơn hàng chậm vì database

Endpoint trả danh sách đơn hàng có latency p95 khoảng 800 ms; trace cho thấy 700 ms là truy vấn database, 20 ms là phép map object thành DTO. Một đề xuất muốn đổi toàn bộ DTO sang typed array. Bạn sẽ ưu tiên gì?

> **Gợi ý:** Đo query plan, chỉ mục, phân trang, N+1 và byte dữ liệu trước. Tối ưu DTO có giới hạn lợi ích theo Amdahl nếu phần map chỉ chiếm 20 ms. Giữ API dễ bảo trì, khoanh vùng xử lý DB đang chiếm thời gian.

### Tình huống B — Kernel chạy nhiều tick, export hiếm

Ứng dụng mô phỏng 500.000 thực thể, mỗi lần nhận snapshot chạy 200 tick rồi mới xuất kết quả. Phiên bản object tạo rất nhiều object trung gian và GC tăng. SoA có đáng thử không?

> **Gợi ý:** Có. Import một lần, giữ buffer theo cột qua nhiều tick, export khi cần. Kiểm tra trạng thái qua nhiều tick, chi phí import/export, memory footprint và hiệu quả thực tế so với baseline.

### Tình huống C — Cập nhật vận tốc giữa session

Game nhận lệnh `SetVelocity("a", 10, 0)` khi `MotionKernel` đã chạy nhiều tick. Lớp nghiệp vụ cập nhật object `Actor` nhưng kernel vẫn giữ vận tốc cũ. Đây là lỗi gì?

> **Gợi ý:** Hai biểu diễn không còn đồng bộ. Cần chỉ định nguồn sự thật và cơ chế áp dụng command theo version vào kernel, hoặc rebuild snapshot tại ranh giới phù hợp. Không để consumer sửa trực tiếp buffer không được kiểm soát.

### Tình huống D — Thêm/xóa entity với mapping

Kernel dùng `entityId → offset` và xóa bằng cách chuyển phần tử cuối vào vị trí trống (*swap-and-remove*). Sau xóa, API nhận vị trí sai của một entity. Điều gì bị vi phạm?

> **Gợi ý:** Mapping phải cập nhật offset của entity vừa di chuyển, xóa ID cũ và chuyển **mọi cột liên quan** nhất quán. Test add/remove/replace và đảm bảo không xuất snapshot giữa thao tác chưa hoàn tất.

### Tình huống E — Tối ưu thay đổi độ chính xác

Một nhóm dùng `Float32Array` thay `Float64Array`, đo nhanh hơn nhưng sau hàng chục nghìn tick vị trí sai lệch vượt ngưỡng nghiệp vụ. Có thể coi đây là tối ưu thành công?

> **Gợi ý:** Không. Kết quả không còn đạt hợp đồng tính toán. Chỉ đổi precision khi đã định nghĩa dung sai chấp nhận được và kiểm chứng cả trường hợp tích lũy sai số.

### Tình huống F — Một phần nóng cần native code

Ứng dụng muốn chuyển một vòng xử lý số sang WebAssembly, còn API/nghiệp vụ vẫn viết TypeScript. Nên đặt ranh giới ở đâu?

> **Gợi ý:** Giữ contract độc lập với layout native. Adapter chuyển buffer và kiểm soát ownership/lifetime, đo cả chi phí gọi/chuyển dữ liệu, test kết quả trên cùng snapshot. Không để consumer biết con trỏ hoặc offset nội bộ.

### Tình huống G — Benchmark chưa công bằng

Nhóm A benchmark hàm tham chiếu một tick bao gồm validation; nhóm B benchmark kernel đã chuyển đổi dữ liệu và chạy 100 tick, bỏ qua import/export. B chạy nhanh hơn nhiều. Có đủ căn cứ thay kiến trúc?

> **Gợi ý:** Chưa. Đo cùng tác vụ, cùng đầu ra và cùng số tick; tách riêng chi phí nhập, xử lý và xuất. Kiểm tra kết quả nhiều tick, sau đó đo end-to-end với dữ liệu và runtime đại diện.

## Kết luận

**Cô lập phần cần tối ưu để giữ phần còn lại dễ bảo trì** là một quyết định về **ranh giới và quyền sở hữu dữ liệu**, không chỉ là kỹ thuật tăng tốc. Bắt đầu bằng việc đo nút thắt; giữ model và API miền đủ rõ để thay đổi; đặt adapter kiểm chứng hợp đồng; rồi cho phép một kernel nhỏ dùng SoA, ECS, batching, SIMD hoặc một thuật toán chuyên biệt nếu workload thật cần. Một implementation tham chiếu và các phép kiểm thử tương đương giúp bảo vệ tính đúng đắn khi đổi layout.

Quan trọng nhất, phải đo **toàn bộ chi phí nhập dữ liệu, chạy nhiều bước, xuất kết quả, cấp phát, đồng bộ và bảo trì**, không chỉ thời gian của vòng lặp nóng. DOP giúp giữ hợp đồng và trạng thái biến đổi tường minh; DOD giúp tối ưu đường xử lý đã được xác định bằng dữ liệu. **Thiết kế thành công là nơi phần cần nhanh được nhanh lên, còn phần lớn hệ thống vẫn dễ đọc, dễ sửa và không phải gánh chi tiết tối ưu của nó.**
