# Phân tách vòng lặp để tránh đọc trường không cần thiết

Trong chương **Tính cục bộ** của **Data-Oriented Programming (DOP)**, ta không chỉ hỏi dữ liệu có nằm gần nhau trong bộ nhớ hay không mà còn phải hỏi: **mỗi bước xử lý thật sự cần đọc và ghi những trường nào?** Một vòng lặp lớn cố xử lý vị trí, vận tốc, máu, trạng thái giao diện và nhật ký của mọi thực thể có thể liên tục chạm vào những vùng dữ liệu không liên quan tới tác vụ đang chạy. Khi đó, việc **phân tách vòng lặp** (*loop fission* hoặc *loop distribution*) thành các giai đoạn có tập trường rõ ràng là một lựa chọn đáng cân nhắc.

Ví dụ, hệ mô phỏng cần cập nhật vị trí trong **mỗi frame**, nhưng chỉ xử lý sát thương khi có sự kiện. Nếu vẫn đọc `health`, `damage` và metadata trong mỗi lượt cập nhật vị trí, ta có thể lãng phí băng thông bộ nhớ, tăng working set và gây áp lực cache. Tách thành **vòng lặp chuyển động** và **vòng lặp sát thương** cho phép không chạy giai đoạn sát thương ở những frame không cần thiết.

Tuy nhiên, **tách vòng lặp không tự động giảm số byte phải đọc**. Nếu cả hai vòng lặp đều luôn chạy, chương trình có thể phải quét cùng tập thực thể hai lần, tăng overhead và giảm khả năng tái sử dụng dữ liệu. Hơn nữa, với một mảng object (AoS), không truy cập một property trong mã nguồn cũng **không chứng minh** những byte nằm gần property đó sẽ không được đưa vào cache. Lợi ích phụ thuộc cả **lịch xử lý, layout thực tế, ngữ nghĩa dữ liệu và phép đo**.

Bài này tập trung vào cách quyết định **khi nào phân tách**, **phân tách theo những trường nào**, **làm sao giữ kết quả đúng** và **đo đạc ra sao**. Nội dung liên hệ với mục tiêu DOP: hợp đồng dữ liệu tường minh, giảm mutation ngoài ý muốn, tách dữ liệu khỏi xử lý; đồng thời chỉ ra đánh đổi của DOD trong AoS/SoA, ECS, batch và SIMD.

## 1. Vòng lặp “ôm đồm” làm gì với dữ liệu?

Giả sử mỗi thực thể trong trò chơi có các trường:

| Nhóm dữ liệu | Trường minh họa | Tác vụ cần dùng |
|---|---|---|
| Chuyển động | `x`, `y`, `vx`, `vy` | Tính vị trí mới |
| Chiến đấu | `health`, `pendingDamage` | Giải quyết sát thương |
| Giao diện | `displayName`, `avatarUrl` | Hiển thị bảng thông tin |
| Vật phẩm | `inventory`, `equipment` | Mở túi đồ, tính thuộc tính |
| Lịch sử | `lastChangedAt`, `auditInfo` | Ghi log hoặc đối soát |

Nếu chỉ cập nhật vị trí, bộ xử lý **không cần đọc** tên hiển thị, danh sách đồ hay lịch sử. Ngay cả `health` cũng không liên quan tới phép tính chuyển động trong mô hình giả định này.

Một thiết kế dễ gặp là gom mọi thao tác vào một vòng lặp:

```ts
type Entity = {
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  health: number;
  pendingDamage: number;
  displayName: string;
};

// Thiết kế minh họa: nhiều trách nhiệm cùng ở một vòng lặp.
function updateEverything(
  entities: Entity[],
  dt: number,
  damagePhase: boolean
): void {
  for (const entity of entities) {
    entity.x += entity.vx * dt;
    entity.y += entity.vy * dt;

    if (damagePhase) {
      entity.health = Math.max(
        0, entity.health - entity.pendingDamage
      );
    }

    // Các tác vụ UI, log... rất dễ được thêm tiếp ở đây.
  }
}
```

Hàm trên đã **tránh đọc `health` và `pendingDamage` trong nhánh JavaScript khi `damagePhase` là false**; không nên khẳng định nó luôn đọc mọi trường chỉ vì object chứa những trường ấy. Điểm đáng bàn là các trách nhiệm bị ghép vào cùng một hành trình, khiến khó:

- chạy phần chuyển động và sát thương theo tần suất khác nhau;
- sử dụng cấu trúc lưu trữ hoặc batch size khác nhau cho từng nhóm trường;
- song song hóa những pha có quyền đọc/ghi khác nhau;
- benchmark riêng chi phí từng system;
- tránh các nhánh điều kiện và công việc ngoài nhiệm vụ chính.

Khi chuyển sang **cấu trúc theo cột**, mỗi vòng lặp có thể chỉ đi qua những cột cần dùng. Khi có lịch chạy theo tác vụ, **một pha không cần thiết có thể được bỏ qua hoàn toàn**.

## 2. Định nghĩa chính xác: loop fission và loop fusion

**Loop fission** (*phân tách vòng lặp*) biến một vòng lặp chứa nhiều công việc thành hai hoặc nhiều vòng lặp, mỗi vòng thực hiện một phần công việc. Ví dụ khái niệm:

```text
TRƯỚC:
for mỗi phần tử i:
    A(i)
    B(i)

SAU:
for mỗi phần tử i:
    A(i)
for mỗi phần tử i:
    B(i)
```

**Loop fusion** (*hợp nhất vòng lặp*) làm điều ngược lại: đưa các phép xử lý tương thích vào một lượt duyệt để giảm số pass và có thể tăng tái sử dụng dữ liệu.

| Tiêu chí | Phân tách (fission) | Hợp nhất (fusion) |
|---|---|---|
| Tập trường mỗi vòng | Có thể nhỏ, tập trung theo nhiệm vụ | Có thể bao gồm tổng trường của nhiều nhiệm vụ |
| Số lượt duyệt | Thường tăng nếu mọi pha đều chạy | Thường giảm |
| Bỏ qua pha không cần | Rõ ràng ở cấp scheduler | Cần nhánh hoặc đường thực thi khác |
| Locality | Có thể tốt hơn khi từng pha quét cột riêng | Có thể tốt hơn khi nhiều phép dùng chung dữ liệu vừa nạp |
| Cấp phát/đầu ra trung gian | Có thể cần snapshot hoặc buffer tạm | Có thể xử lý trung gian ngay |
| Phụ thuộc giữa thao tác | Cần xem kỹ trước khi đổi thứ tự | Có thể giữ quan hệ theo từng phần tử |
| Khả năng tối ưu SIMD | Vòng lặp đơn giản, đồng nhất có thể thuận lợi | Vòng lặp ghép nhiều nhánh có thể khó vector hóa |

**Phân tách không phải mục đích tự thân.** Mục đích là **tách các mẫu truy cập có nhu cầu khác nhau** để lựa chọn lịch chạy và layout phù hợp. Nếu các thao tác luôn dùng chung một dữ liệu, fusion có thể là lựa chọn tốt hơn.

## 3. Tách vòng lặp khác với tách dữ liệu

Cần phân biệt hai trục thiết kế:

1. **Tổ chức vòng lặp:** công việc nào chạy chung một lượt duyệt, công việc nào thành pha riêng?
2. **Tổ chức bộ nhớ:** các trường nằm trong object, các dãy theo cột, từng chunk hay cấu trúc khác?

Ví dụ:

```text
AoS (Array of Structures)
  [ {x,y,vx,vy,health,damage,name}, ... ]

SoA (Structure of Arrays)
  x:      [x0, x1, x2, ...]
  y:      [y0, y1, y2, ...]
  vx:     [v0, v1, v2, ...]
  vy:     [v0, v1, v2, ...]
  health: [h0, h1, h2, ...]
  damage: [d0, d1, d2, ...]
  names:  [n0, n1, n2, ...]
```

Với **SoA**, một vòng chỉ duyệt `x/y/vx/vy` có thể bỏ qua hoàn toàn các buffer `health`, `damage` và `names`. Đó là một cơ hội giảm lượng byte đọc từ những cột không cần thiết.

Với **AoS**, vòng chỉ viết `entity.x` và `entity.y` không nhất thiết tải mọi property theo nghĩa logic, nhưng việc lấy object và chạm các trường có thể kéo theo những cache line chứa metadata hoặc dữ liệu khác. Layout thực của object JavaScript do runtime quyết định, nên **không nên coi một object tương đương một khối struct liên tục có kích thước cố định**.

| Tổ chức | Tác dụng của loop fission | Lưu ý |
|---|---|---|
| AoS + tách vòng lặp | Tách trách nhiệm, thay lịch chạy, có thể giảm truy cập property | Có thể quét nhiều lần cùng các object; locality chưa chắc tốt hơn |
| SoA + tách vòng lặp | Mỗi pha quét các cột cần thiết, bỏ cột lạnh khi pha không chạy | Cần giữ cùng chỉ số cho các cột và quản lý thêm/xóa |
| AoSoA / chunk | Xử lý theo nhóm thực thể, phối hợp truy cập nhiều trường nóng | Kích thước chunk và sắp xếp pha phụ thuộc workload |
| ECS / archetype | System yêu cầu đúng nhóm component, scheduler quyết định pha | Cần quản lý quyền đọc/ghi, đồng bộ và chuyển archetype |

Đây là mối liên hệ quan trọng giữa DOP và DOD: **hợp đồng đầu vào của hàm cho biết nó cần trường nào**; layout bộ nhớ và scheduler quyết định việc chỉ đọc những trường ấy có thể tiết kiệm bao nhiêu.

## 4. Phân tích tập đọc/ghi trước khi phân tách

Trước khi sửa một vòng lặp, lập **bảng phụ thuộc dữ liệu** (*read/write set*):

| Pha | Đọc | Ghi | Tần suất giả định |
|---|---|---|---|
| Movement | `x, y, vx, vy` | `nextX, nextY` | Mỗi frame |
| Damage | `health, pendingDamage` | `nextHealth` | Chỉ khi có sự kiện cần xử lý |
| Render | `x, y, spriteId` | Lệnh vẽ | Mỗi frame nhưng chỉ cho entity nhìn thấy |
| UI details | `name, health, inventory` | DTO giao diện | Khi mở cửa sổ chi tiết |
| Audit | `entityId, changeId, timestamp` | Bản ghi log | Khi trạng thái thay đổi |

Đối với hệ thống thật, bảng phải ghi cả **trạng thái được cập nhật tại chỗ** hay **snapshot đầu ra mới**. Nếu pha B cần giá trị **đã cập nhật** từ pha A, việc tách hoặc sắp xếp lại phải bảo toàn thứ tự phụ thuộc đó.

Một số câu hỏi phải trả lời:

- Từng pha có cần xử lý **tất cả** thực thể hay chỉ một tập con?
- Các pha có luôn chạy cùng một tần suất không?
- Một pha có thể nhận dữ liệu đã xác thực và không cần parse lại không?
- Có trường dẫn xuất hoặc trạng thái có thể được tính khi thật sự cần không?
- Nếu tách, có cần lưu kết quả trung gian, và kết quả đó có lớn hơn phần bộ nhớ tiết kiệm?
- Việc chia pha có thay đổi thứ tự ghi, gọi callback, phát event hay side effect không?

## 5. Ví dụ TypeScript: cùng dữ liệu, hai cách tổ chức vòng lặp

Ta dùng mô hình **snapshot theo cột** để so sánh tương đối công bằng. Hai phiên bản sẽ:

- nhận cùng dữ liệu đầu vào và cùng `dt`;
- tính vị trí mới của tất cả entity;
- chỉ tính máu mới nếu có yêu cầu xử lý sát thương;
- không sửa buffer đầu vào khi tính toán;
- trả dữ liệu có cùng **giá trị**, dù khác cách chia vòng lặp.

### 5.1. Hợp đồng dữ liệu và kiểm tra ranh giới

```ts
type FrameColumns = Readonly<{
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
  health: Uint16Array;
  pendingDamage: Uint16Array;
}>;

type NextFrame = Readonly<{
  x: Float64Array;
  y: Float64Array;
  health: Uint16Array;
}>;

function checkFrameColumns(frame: FrameColumns, dt: number): void {
  const n = frame.x.length;
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("dt phải hữu hạn và không âm");
  }
  if (frame.y.length !== n ||
      frame.vx.length !== n ||
      frame.vy.length !== n ||
      frame.health.length !== n ||
      frame.pendingDamage.length !== n) {
    throw new Error("Các cột phải có cùng số thực thể");
  }
}
```

Phần kiểm tra **độ dài và tham số** đặt ở ranh giới của thao tác. Bộ lưu trữ dữ liệu phải bảo đảm mọi cột cùng chỉ số `i` thuộc cùng entity. Ví dụ dùng `Uint16Array` nên giá trị health/damage nằm trong miền số nguyên không âm do kiểu lưu trữ quy định. **Không phải mọi điều kiện miền đều được kiểm tra ở đây**: nếu `x/vx` có `NaN` hoặc Infinity, phép chuyển động có thể sinh kết quả không hữu hạn. Hệ thống thực cần kiểm tra hoặc bảo đảm bất biến ấy tại nơi nhận/cập nhật dữ liệu.

### 5.2. Một vòng lặp có nhánh theo pha

```ts
function tickFused(
  frame: FrameColumns,
  dt: number,
  resolveDamage: boolean
): NextFrame {
  checkFrameColumns(frame, dt);
  const n = frame.x.length;
  const nextX = new Float64Array(n);
  const nextY = new Float64Array(n);
  const nextHealth = resolveDamage
    ? new Uint16Array(n)
    : frame.health;

  for (let i = 0; i < n; i++) {
    nextX[i] = frame.x[i] + frame.vx[i] * dt;
    nextY[i] = frame.y[i] + frame.vy[i] * dt;
    if (resolveDamage) {
      nextHealth[i] = Math.max(
        0, frame.health[i] - frame.pendingDamage[i]
      );
    }
  }

  return { x: nextX, y: nextY, health: nextHealth };
}
```

Đây là baseline **không cố tình làm chậm**. Khi `resolveDamage` bằng false, nhánh xử lý health không chạy; mã không đọc `health[i]` hay `pendingDamage[i]` trong vòng lặp. JIT cũng có thể tối ưu điều kiện không đổi theo lời gọi, nhưng không nên dự đoán chắc nó sẽ làm gì nếu chưa đo.

Điểm của việc phân tách là tạo **hai kernel độc lập**, để scheduler không cần mang nhánh quyết định tác vụ vào mọi lượt lặp, và có thể thay số lần chạy, tập entity hoặc cách bố trí của mỗi kernel mà không sửa một vòng lặp ngày càng lớn.

### 5.3. Phân tách thành vòng chuyển động và vòng sát thương

```ts
type PositionResult = Readonly<{
  x: Float64Array;
  y: Float64Array;
}>;

// Hai kernel nội bộ dưới đây giả định checkFrameColumns
// đã được gọi ở ranh giới tick.
function moveOnly(
  frame: FrameColumns,
  dt: number
): PositionResult {
  const n = frame.x.length;
  const nextX = new Float64Array(n);
  const nextY = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    nextX[i] = frame.x[i] + frame.vx[i] * dt;
    nextY[i] = frame.y[i] + frame.vy[i] * dt;
  }
  return { x: nextX, y: nextY };
}

function damageOnly(frame: FrameColumns): Uint16Array {
  const result = new Uint16Array(frame.health.length);
  for (let i = 0; i < frame.health.length; i++) {
    result[i] = Math.max(
      0, frame.health[i] - frame.pendingDamage[i]
    );
  }
  return result;
}

function tickSplit(
  frame: FrameColumns,
  dt: number,
  resolveDamage: boolean
): NextFrame {
  checkFrameColumns(frame, dt);
  const position = moveOnly(frame, dt);
  const health = resolveDamage
    ? damageOnly(frame)
    : frame.health;
  return { x: position.x, y: position.y, health };
}
```

Ở đây có hai hợp đồng xử lý:

- `moveOnly` chỉ sử dụng các buffer `x/y/vx/vy`; không cần đọc `health` hoặc `pendingDamage`.
- `damageOnly` chỉ sử dụng `health/pendingDamage`; không cần đọc `x/y/vx/vy`.

Nếu không có pha damage, `tickSplit` không gọi `damageOnly`; vòng chuyển động không có nhánh kiểm tra damage theo từng phần tử. Nếu có damage, hệ thống chạy **hai vòng riêng**; lúc ấy tổng byte đọc/ghi có thể **tương tự hoặc lớn hơn** bản fused.

### 5.4. Vấn đề quyền sở hữu khi bỏ qua pha

Khi `resolveDamage` là false, cả hai phiên bản trả lại **chính tham chiếu `frame.health`** để tránh copy toàn bộ cột không đổi. Đây là lựa chọn hợp lệ **chỉ nếu đầu vào được đối xử như snapshot bất biến** và consumer không sửa cột đó.

`Readonly` trên property TypeScript **không đóng băng nội dung `Uint16Array` ở runtime**. Với mã có nhiều writer, shared buffer hoặc plugin không đáng tin, có thể cần copy, copy-on-write, versioning hay cơ chế sở hữu cụ thể. Copy để an toàn sẽ có chi phí và có thể làm thay đổi kết quả benchmark. **Hợp đồng aliasing phải giống nhau** giữa các biến thể được so sánh.

## 6. Kiểm chứng hai phép xử lý cho kết quả tương đương

Trước khi đo, kiểm tra **cả khi có lẫn không có damage**, kể cả trường hợp sát thương lớn hơn máu hiện tại.

```ts
const sampleFrame: FrameColumns = {
  x: Float64Array.from([0, 4, -3]),
  y: Float64Array.from([10, 20, 0]),
  vx: Float64Array.from([2, -1, 0]),
  vy: Float64Array.from([0, 3, 1]),
  health: Uint16Array.from([100, 7, 20]),
  pendingDamage: Uint16Array.from([30, 10, 0]),
};

function sameNumbers(
  left: ArrayLike<number>,
  right: ArrayLike<number>
): boolean {
  if (left.length !== right.length) return false;
  for (let i = 0; i < left.length; i++) {
    if (!Object.is(left[i], right[i])) return false;
  }
  return true;
}

for (const resolveDamage of [false, true]) {
  const a = tickFused(sampleFrame, 0.5, resolveDamage);
  const b = tickSplit(sampleFrame, 0.5, resolveDamage);
  if (!sameNumbers(a.x, b.x) ||
      !sameNumbers(a.y, b.y) ||
      !sameNumbers(a.health, b.health)) {
    throw new Error("Phân tách làm thay đổi kết quả");
  }
  if (!resolveDamage &&
      (a.health !== sampleFrame.health ||
       b.health !== sampleFrame.health)) {
    throw new Error("Pha bỏ qua không cần tạo bản sao health");
  }
}

const afterDamage = tickSplit(sampleFrame, 0.5, true);
console.log(Array.from(afterDamage.health)); // [70, 0, 20]
```

Ta có thể so sánh chính xác phần tử ở ví dụ vì cả hai cách dùng **cùng biểu thức theo cùng từng phần tử**, không đổi thứ tự cộng giữa các thực thể. Với phép tổng hợp/reduction khác hoặc SIMD làm thay đổi thứ tự số học, cần định nghĩa dung sai hoặc quy tắc số học phù hợp, không máy móc đòi bit-for-bit.

Ví dụ chỉ kiểm thử kết quả trên tập nhỏ, chưa chứng minh hàm luôn đúng với mọi dữ liệu. Các ca cần bổ sung: mảng rỗng, cột lệch độ dài, `dt` không hợp lệ, dữ liệu rất lớn, NaN ở cột chuyển động và quyền sở hữu buffer sau khi trả về.

## 7. “Không đọc trường không cần” phải được hiểu ở đúng tầng

Có ít nhất **ba tầng tối ưu khác nhau**, không nên đánh đồng:

| Tầng | Thay đổi | Khẳng định có thể đưa ra |
|---|---|---|
| **Ngữ nghĩa phép xử lý** | Pha chuyển động không tham chiếu health | Logic của pha không cần giá trị health |
| **Lịch chạy** | Không gọi pha damage ở frame không có sự kiện | Không thực thi vòng lặp damage của frame đó |
| **Bố trí bộ nhớ / cache** | Health và damage nằm trong buffer độc lập, motion duyệt buffer liên tục | Có cơ hội tránh tải byte thuộc các cột khác khi CPU thực thi pha motion |

Ngược lại, không thể khẳng định “phân tách sẽ giảm cache miss X%” nếu chưa đo. Một số dữ liệu có thể đã ở cache từ tác vụ khác; engine có thể prefetch; bộ xử lý có thể xử lý nhiều miss chồng lấp; việc tăng số pass có thể làm working set lớn hơn dự kiến.

### Mô hình cache line minh họa

Giả sử cache line **64 byte**, mỗi giá trị `Float64` có **8 byte**. Một dãy `Float64Array` liên tục có thể dùng các phần tử liền nhau trong cùng cache line, tùy căn chỉnh. Nếu pha chỉ quét `x` và `vx`, các cột này có thể được đọc tuần tự trong khi cột `health` và `name` không bị đụng tới.

Với AoS, một object chứa nhiều property không có layout bộ nhớ cố định do TypeScript bảo đảm. Bỏ biểu thức `entity.health` khỏi vòng lặp là hợp lý về nghiệp vụ, nhưng chưa đủ để suy ra chính xác byte nào được nạp vào cache. Muốn biết cơ chế đang chi phối, cần profile và benchmark trên **runtime/thiết bị mục tiêu**.

## 8. Vì sao phân tách đôi khi giúp locality?

Có bốn cơ chế thường được xem xét:

**1. Thu hẹp working set của từng pha.** Pha chuyển động xử lý các cột số, không mang theo metadata UI hoặc lịch sử. Pha render đọc những trường khác, có thể cho một tập thực thể khác.

**2. Tránh thực thi pha không cần thiết.** Khi damage chỉ xảy ra theo event, bỏ qua toàn bộ damage pass làm giảm số phép đọc, phép toán và ghi so với thiết kế **luôn xử lý damage**.

**3. Vòng lặp đơn giản hơn.** Mỗi kernel có ít nhánh và tập buffer rõ ràng; compiler/JIT **có thể** tối ưu truy cập, prefetch hoặc vectorization tốt hơn. Đây là giả thuyết cần kiểm tra.

**4. Lịch chạy theo nhóm dữ liệu.** Trong ECS, scheduler có thể chạy system trên các archetype/chunk chứa component cần thiết, không phải duyệt tất cả entity rồi kiểm tra từng entity thiếu component.

```mermaid
flowchart TD
    F["Frame / batch đầu vào"] --> M["Pha chuyển động<br/>x, y, vx, vy"]
    F --> D{"Có sự kiện damage?"}
    D -->|"Không"| N["Giữ snapshot health"]
    D -->|"Có"| H["Pha damage<br/>health, pendingDamage"]
    M --> O["Kết quả chuyển động"]
    H --> R["Kết quả health mới"]
    N --> R
```

Sơ đồ thể hiện **quyết định cấp pha**, không hứa mỗi frame đều có lợi hơn. Nếu việc cập nhật health luôn cần chạy và các cột nhỏ vừa cache, hai vòng có thể kém hơn một vòng.

## 9. Chi phí của phân tách: quét hai lần, cấp phát và tái sử dụng

Loop fission có những đánh đổi phải đo:

- **Hai lượt duyệt:** nếu cả motion và damage luôn cần thiết, hai vòng tạo thêm lệnh điều khiển và có thể đọc lại index hoặc metadata mà fused loop dùng một lần.
- **Bỏ lỡ tái sử dụng dữ liệu:** nếu hai công việc cùng dùng `x`, tách thành hai pass có thể khiến `x` phải được nạp lại sau khi bộ đệm bị thay thế.
- **Chi phí buffer trung gian:** nếu pha B cần kết quả pha A, có thể cần thêm mảng đầu ra, copy và cấp phát.
- **Mất tương đương ngữ nghĩa:** thứ tự cập nhật, callback, exception hoặc side effect có thể bị thay đổi.
- **Độ trễ và tính nhất quán:** consumer có thể nhìn thấy snapshot nửa mới, nửa cũ nếu xuất dữ liệu giữa các pha.
- **Overhead dispatch:** số phần tử ít hoặc pha nhỏ thì nhiều lời gọi hàm/loop setup có thể chi phối.
- **SIMD chưa chắc xuất hiện:** vòng lặp đơn giản là thuận lợi tiềm năng, nhưng SIMD phụ thuộc phép toán, compiler/runtime và dữ liệu.

### Đặc biệt: fusion có thể tốt hơn khi các pha cùng đọc một trường

Ví dụ cả `computeVelocity` và `computeEnergy` đều cần `vx/vy`. Nếu chúng luôn chạy cùng tần suất và không có phụ thuộc gây vấn đề, một vòng lặp kết hợp có thể dùng các giá trị `vx/vy` vừa đọc **cho cả hai phép tính**. Tách thành hai vòng sẽ quét lại các cột đó.

Nguyên tắc thực hành: **tách theo tập trường và lịch chạy khác nhau; cân nhắc hợp nhất khi nhiều phép luôn dùng cùng dữ liệu trong cùng một thời điểm**. Không tối ưu theo khẩu hiệu “một loop” hay “nhiều loop”.

## 10. Một mô hình byte đơn giản để đặt giả thuyết

Giả sử `N = 1.000.000` entity, mỗi entity có:

- bốn cột `Float64Array`: `x, y, vx, vy`, mỗi phần tử 8 byte;
- hai cột `Uint16Array`: `health, pendingDamage`, mỗi phần tử 2 byte;
- đầu ra `nextX, nextY` là hai cột `Float64Array`;
- nếu có damage, thêm đầu ra `nextHealth` là một cột `Uint16Array`.

Kích thước dữ liệu số thô:

| Thành phần | Số byte |
|---|---:|
| Motion input: 4 cột × 8 byte × N | 32.000.000 B |
| Damage input: 2 cột × 2 byte × N | 4.000.000 B |
| Motion output: 2 cột × 8 byte × N | 16.000.000 B |
| Damage output khi chạy: 1 cột × 2 byte × N | 2.000.000 B |

Nếu chỉ chạy motion, tổng **byte logic cần đọc/ghi tối thiểu theo mô hình dữ liệu** là khoảng **48 MB** (32 MB đọc đầu vào và 16 MB ghi đầu ra), chưa tính cache write allocation, metadata hay bộ đệm khác. Nếu chạy cả motion và damage, tổng là khoảng **54 MB**.

Các số này **không phải tổng byte được chuyển giữa RAM và CPU cache**. Một phần dữ liệu có thể đã nằm trong cache; CPU có thể tải theo cache line, và write policy có thể tạo lưu lượng bổ sung. Không dùng bảng này để tuyên bố thời gian chạy.

Quan trọng hơn: **cả bản fused có nhánh điều kiện và bản split ở mục 5 đều có thể tránh đọc damage input khi pha damage không chạy**. Do đó, không được lấy 54 MB trừ 48 MB rồi **quy toàn bộ 6 MB tiết kiệm cho loop fission**. Phần tiết kiệm đến từ việc **không thực hiện một pha**, kết hợp với khả năng đọc riêng từng cột. Phân tách vòng lặp làm quyết định ấy rõ ràng và dễ mở rộng hơn.

## 11. Điều kiện đúng đắn: không phải vòng lặp nào cũng tách được

Muốn phân tách an toàn, cần kiểm tra **phụ thuộc dữ liệu và thứ tự side effect**. Với các phép xử lý độc lập theo từng phần tử, tách thường dễ hơn. Với phép xử lý phụ thuộc vào **kết quả của lượt lặp trước**, đổi thứ tự có thể làm sai thuật toán.

### Ví dụ phản chứng với phụ thuộc mang qua lượt lặp

Xét mảng `position` và `velocity`. Ở mỗi bước, vận tốc của phần tử `i` phụ thuộc vào **vị trí đã cập nhật** của phần tử trước:

```ts
function updateCoupled(
  position: number[],
  velocity: number[]
): void {
  for (let i = 1; i < position.length; i++) {
    velocity[i] += position[i - 1];
    position[i] += velocity[i];
  }
}
```

Nếu phân tách máy móc thành “cập nhật mọi vận tốc” rồi “cập nhật mọi vị trí”:

```ts
function incorrectlySplit(
  position: number[],
  velocity: number[]
): void {
  for (let i = 1; i < position.length; i++) {
    velocity[i] += position[i - 1];
  }
  for (let i = 1; i < position.length; i++) {
    position[i] += velocity[i];
  }
}

const p1 = [1, 2, 3];
const v1 = [0, 0, 0];
const p2 = [...p1];
const v2 = [...v1];

updateCoupled(p1, v1);
incorrectlySplit(p2, v2);

console.log(p1); // [1, 3, 6]
console.log(p2); // [1, 3, 5]
```

**Vì sao khác?** Trong vòng fused, khi xử lý `i = 2`, `position[1]` đã đổi từ 2 thành 3. Trong bản split, vòng cập nhật vận tốc chạy trước mọi cập nhật vị trí, nên `velocity[2]` đọc giá trị cũ là 2.

Trước khi phân tách, cần kiểm tra:

1. **Read-after-write:** B có cần kết quả mới của A ngay trong cùng lượt không?
2. **Write-after-read và write-after-write:** tách có khiến một phép ghi xảy ra trước/ sau phép đọc quan trọng không?
3. **Phụ thuộc giữa các phần tử:** cập nhật ở `i` có ảnh hưởng `i+1` hay một entity khác không?
4. **Side effect:** thứ tự phát event, ghi log, callback hoặc ném exception có thay đổi không?
5. **Aliasing:** hai tham số có thể trỏ cùng buffer hoặc vùng nhớ chồng lấn không?
6. **Đồng thời:** các thread khác có thể thấy trạng thái trung gian hoặc dùng dữ liệu cũ không?

Trong ví dụ `tickFused` và `tickSplit`, motion và damage đọc **những cột đầu vào khác nhau**, ghi **những cột kết quả khác nhau** và không có phụ thuộc giữa các phần tử; vì thế việc tách là tương đương đối với mô hình đã nêu. Nếu quy tắc thực tế quy định damage phụ thuộc vào vị trí mới, hợp đồng và thứ tự pha phải được thiết kế lại.

## 12. Phân tách vòng lặp và lịch xử lý theo ECS

**Entity Component System (ECS)** là nơi lợi ích của phân tách trách nhiệm dễ thấy. Các system công bố tập component đọc/ghi:

```text
MovementSystem
  READ  Position, Velocity
  WRITE NextPosition

DamageSystem
  READ  Health, PendingDamage
  WRITE NextHealth

RenderSystem
  READ  Position, RenderAppearance
  WRITE RenderCommands
```

Một scheduler có thể:

- chạy `MovementSystem` cho thực thể có Position + Velocity;
- chỉ chạy `DamageSystem` khi có damage event hoặc trên tập entity bị ảnh hưởng;
- chạy `RenderSystem` cho entity trong vùng nhìn thấy;
- giữ dữ liệu display name, inventory hoặc lịch sử khỏi vòng lặp motion;
- lập lịch có kiểm soát khi hai system không tranh chấp quyền ghi.

**Chỉ tách system chưa đủ để tự động tăng locality.** Nếu một ECS triển khai bằng nhiều object phân tán và truy cập theo pointer, vẫn có thể bị cache miss. Thiết kế archetype/chunk/SoA có thể tăng spatial locality khi system quét component liên tục, nhưng cần cân nhắc chi phí thay đổi archetype, mapping `entityId → offset`, snapshot và đồng bộ.

### Xử lý event thay vì quét toàn bộ

Nếu trong một frame chỉ có 50 trong số một triệu entity chịu sát thương, một thuật toán tốt hơn **quét cột damage của toàn bộ triệu entity** có thể là **truy cập trực tiếp 50 ID** qua chỉ mục rồi cập nhật những entity liên quan. Đây là **thay đổi thuật toán và tập dữ liệu được xử lý**, không đơn thuần là loop fission. Cần xét việc truy cập ngẫu nhiên, cập nhật đồng thời, trùng event và thứ tự xử lý.

Nếu ngược lại mỗi frame gần như mọi entity đều chịu sát thương, quét tuần tự có thể hiệu quả hơn các lookup rải rác. Quyết định phụ thuộc **mật độ công việc** và mức duy trì chỉ mục.

## 13. Liên hệ với batch processing, SIMD và code dễ kiểm thử

Các pha riêng có thể có cấu trúc phù hợp cho **batch processing**:

```text
Batch Position/Velocity:
  đọc các cột liên tục
  tính nextX, nextY

Batch Health/Damage:
  chỉ chạy khi có yêu cầu
  đọc health, damage
  tính nextHealth
```

Vòng lặp nhỏ, thống nhất kiểu dữ liệu có thể làm compiler/JIT dễ nhận ra cơ hội tối ưu, bao gồm **SIMD** trong một số môi trường. Nhưng **TypedArray không tự bảo đảm SIMD**, và SIMD cũng có thể bị cản trở bởi phụ thuộc, nhánh, truy cập gather hoặc quy tắc dấu phẩy động.

Phần tách còn giúp **kiểm thử**: `moveOnly` có thể được thử với đầu vào Position/Velocity; `damageOnly` được thử bằng Health/Damage. Từng hàm có một trách nhiệm và rõ read/write set. Ở hệ thống thực, có thể tổ chức các bước thành **hàm thuần nhận snapshot, trả kết quả** hoặc kernel ghi vào buffer đầu ra do caller quản lý để giảm cấp phát. Chọn cách nào phải ghi rõ quyền sở hữu, vòng đời và điều kiện không alias.

**Giới hạn trạng thái biến đổi:** vòng lặp tính vào buffer mới giúp giảm rủi ro xung đột ghi trực tiếp. Nhưng tạo nhiều buffer mỗi frame có thể tăng allocation/GC. Khi profile cho thấy đây là hotspot, ta có thể dùng double buffering hoặc bộ đệm tái sử dụng, kèm hợp đồng rõ về **buffer nào được đọc, buffer nào được ghi**, thời điểm swap và ai được phép giữ tham chiếu.

## 14. Benchmark công bằng giữa fused và split

Để biết phân tách có giúp workload thật hay không, hãy đo **hai biến thể cùng layout, cùng dữ liệu, cùng đầu ra**, rồi mới so sánh thêm AoS/SoA hoặc cách lên lịch khác. Nếu đồng thời đổi cả layout, thuật toán và tần suất pha, không thể quy chênh lệch thời gian cho mỗi thay đổi.

### 14.1. Một khung thử trong Node.js/TypeScript

Đoạn dưới dùng các kiểu và hàm từ mục 5. Kết quả **phải chạy thực tế mới biết**, bài học không gán trước bất kỳ số đo nào.

```ts
import { performance } from "node:perf_hooks";

function makeFrame(n: number): FrameColumns {
  if (!Number.isSafeInteger(n) || n < 0) {
    throw new Error("Số thực thể không hợp lệ");
  }
  const frame: FrameColumns = {
    x: new Float64Array(n),
    y: new Float64Array(n),
    vx: new Float64Array(n),
    vy: new Float64Array(n),
    health: new Uint16Array(n),
    pendingDamage: new Uint16Array(n),
  };
  for (let i = 0; i < n; i++) {
    frame.x[i] = i % 1000;
    frame.y[i] = i % 250;
    frame.vx[i] = (i % 13) * 0.25;
    frame.vy[i] = -(i % 7) * 0.125;
    frame.health[i] = 100;
    frame.pendingDamage[i] = i % 9;
  }
  return frame;
}

function medianMs(samples: ReadonlyArray<number>): number {
  if (samples.length === 0) throw new Error("Không có số đo");
  const xs = [...samples].sort((a, b) => a - b);
  const mid = Math.floor(xs.length / 2);
  return xs.length % 2 === 1
    ? xs[mid]
    : (xs[mid - 1] + xs[mid]) / 2;
}

function compareTicks(
  frame: FrameColumns,
  dt: number,
  resolveDamage: boolean
): { fusedMedianMs: number; splitMedianMs: number } {
  const a = () => tickFused(frame, dt, resolveDamage);
  const b = () => tickSplit(frame, dt, resolveDamage);
  const checkA = a();
  const checkB = b();
  if (!sameNumbers(checkA.x, checkB.x) ||
      !sameNumbers(checkA.y, checkB.y) ||
      !sameNumbers(checkA.health, checkB.health)) {
    throw new Error("Hai phiên bản không tương đương");
  }

  // Dùng một số đầu ra để buộc kết quả được tiêu thụ.
  let checksum = 0;
  function run(operation: () => NextFrame): number {
    const start = performance.now();
    const output = operation();
    if (output.x.length > 0) {
      checksum += output.x[0] + output.y[0] + output.health[0];
    }
    return performance.now() - start;
  }

  for (let i = 0; i < 8; i++) {
    run(a);
    run(b);
  }

  const ta: number[] = [];
  const tb: number[] = [];
  for (let i = 0; i < 24; i++) {
    if (i % 2 === 0) {
      ta.push(run(a));
      tb.push(run(b));
    } else {
      tb.push(run(b));
      ta.push(run(a));
    }
  }
  if (!Number.isFinite(checksum)) throw new Error("Checksum lỗi");
  return {
    fusedMedianMs: medianMs(ta),
    splitMedianMs: medianMs(tb),
  };
}

const benchmarkFrame = makeFrame(200_000);
console.log({
  noDamage: compareTicks(benchmarkFrame, 0.016, false),
  withDamage: compareTicks(benchmarkFrame, 0.016, true),
});
```

Khung thử này **bao gồm cả chi phí cấp phát buffer kết quả**. Đó là phép đo hợp lý nếu ứng dụng thực cũng cấp phát mỗi tick. Nếu ứng dụng dùng pool/double buffer, phải so sánh các triển khai với **cùng hợp đồng tái sử dụng buffer**, thay vì chỉ đo một phiên bản có lợi. Một lượt đo đơn có thể ngắn và nhiễu: để có kết luận chặt chẽ, cần warm-up nhiều hơn theo runtime, gom nhiều lượt/đợt, chạy nhiều process độc lập và theo dõi GC, phân bố latency.

### 14.2. Các cấu hình cần đo

| Trục thử nghiệm | Các trường hợp đáng thử | Lý do |
|---|---|---|
| **Kích thước** | N nhỏ, trung bình, rất lớn | Working set và overhead vòng lặp thay đổi |
| **Tần suất damage** | Không có, hiếm, mỗi frame | Lợi ích bỏ pha phụ thuộc lịch xử lý |
| **Mật độ sự kiện** | 10 ID, 1% entity, toàn bộ entity | Có nên quét hay dùng index theo ID? |
| **Layout** | AoS, SoA, chunk | Tách lợi ích loop khỏi lợi ích bố trí |
| **Đầu ra** | Allocate, pool, double buffer | Chi phí cấp phát/GC có thể chi phối |
| **Runtime/thiết bị** | Phiên bản engine, cấu hình CPU | Kết quả không tự chuyển sang mọi nền tảng |
| **Độ chính xác** | Float32/Float64 khi hợp đồng cho phép | Không đổi precision chỉ để lấy con số nhanh |
| **Đồng thời** | Một worker, nhiều worker | False sharing, contention, snapshot |

Không nên chỉ báo “tách loop nhanh hơn X%” mà không nêu rõ có damage hay không, N, layout và cách đo. Một tối ưu **chỉ có ích khi pha damage hiếm** vẫn có thể rất giá trị, nếu đó là đặc tính của sản phẩm. Nhưng nó không chứng minh split nhanh hơn khi tất cả pha đều chạy.

## 15. Chi phí đầu-cuối quan trọng hơn một microbenchmark

Giả sử profiler cho biết vòng lặp chuyển động chỉ chiếm 10% thời gian xử lý một frame; 90% còn lại thuộc render, giao tiếp GPU, I/O hoặc các system khác. Nếu cải thiện riêng vòng lặp này nhanh gấp đôi, theo mô hình Amdahl đơn giản hệ số tăng tốc tổng tối đa cho thay đổi ấy là:

\[
S = \frac{1}{0.9 + \frac{0.1}{2}}
  \approx 1.053
\]

Nghĩa là tổng thời gian chỉ cải thiện khoảng **5,3%** trong điều kiện mô hình, không phải 50%. Nếu việc phân tách còn tăng allocation, đòi thêm đồng bộ hoặc làm các system khác đọc dữ liệu chậm hơn, lợi ích thực tế có thể nhỏ hơn.

**Các chỉ số cần nhìn cùng nhau:** CPU time, thời gian mỗi frame/request, p95/p99, số byte đọc/ghi, bộ nhớ đỉnh, cấp phát, GC, cache miss (nếu profiler hỗ trợ), chi phí index/dispatch và tính đúng đắn. Cần đo trên dữ liệu thực hoặc dữ liệu giả lập có phân bố đại diện, không dùng một mảng nhỏ chứa toàn số 0 để suy ra hiệu năng production.

### Những sai lệch benchmark thường gặp

- **JIT warm-up/deoptimization:** mã chỉ chạy nhanh sau khi engine tối ưu; đổi kiểu dữ liệu có thể làm deopt.
- **GC và cấp phát:** một số lượt rất chậm do gom rác; không nên tùy tiện loại bỏ nếu p99 quan trọng.
- **Order effect:** phiên bản chạy sau có thể hưởng cache nóng từ phiên bản trước; thay thứ tự nhiều lần.
- **Dead-code elimination:** công việc không có kết quả quan sát được có thể bị tối ưu bỏ; cần tiêu thụ đầu ra có kiểm soát.
- **Dữ liệu không đại diện:** chỉ một kích thước N, toàn entity cùng trạng thái, hoặc không có event thực.
- **Khác ngữ nghĩa:** một biến thể xử lý ít thực thể hơn mà sản phẩm vẫn yêu cầu đủ; so sánh như vậy không hợp lệ.
- **Đổi quá nhiều yếu tố:** cùng lúc sửa AoS→SoA, loop fusion→fission và dùng thread mới sẽ không xác định được nguyên nhân.

## 16. Quy trình refactor có kiểm soát

1. **Đo nút thắt thật:** xác định loop/system đang chiếm thời gian, loại công việc nào và mục tiêu độ trễ nào cần cải thiện.
2. **Vẽ read/write sets:** liệt kê các cột, mối quan hệ, dữ liệu nóng/lạnh và tần suất của từng pha.
3. **Xác định bất biến:** thứ tự update, phụ thuộc giữa entity, side effect, mức nhất quán, aliasing và quyền sở hữu.
4. **Đặt giả thuyết cụ thể:** ví dụ “tách damage cho phép bỏ quét health ở 95% frame” thay vì “tách sẽ nhanh”.
5. **Viết test tương đương:** so sánh kết quả fused/split ở cả pha bật/tắt, tập rỗng, biên và dữ liệu bất thường.
6. **Tách hàm theo trách nhiệm:** mỗi kernel nhận đúng dữ liệu cần thiết; giữ parser/validation tại ranh giới, không lặp toàn bộ validation trong mỗi phần tử.
7. **Cân nhắc layout:** nếu chỉ tách vòng lặp mà các trường vẫn trộn trong object lớn, thử đo riêng phương án SoA/chunk.
8. **Chọn scheduler:** pha nào luôn chạy, pha nào theo event, pha nào xử lý subset, pha nào có thể song song.
9. **Đo công bằng:** cùng input, cùng đầu ra, cùng thuật toán, warm-up, nhiều N và nhiều run; ghi rõ chi phí cấp phát.
10. **So sánh toàn hệ thống:** kiểm tra allocation, GC, cache/CPU, p95/p99, thời gian frame/request và chi phí cập nhật dữ liệu.
11. **Giữ phương án đơn giản nhất đáp ứng mục tiêu:** nếu split không mang lại lợi ích đáng kể, không bắt buộc giữ một kiến trúc phức tạp hơn.
12. **Theo dõi sau triển khai:** phân bố event và kích thước dữ liệu có thể thay đổi, khiến lựa chọn tối ưu trước đó không còn phù hợp.

## 17. Những ngộ nhận cần tránh

**“Cứ tách một vòng thành hai là CPU đọc ít byte hơn.”** Sai. Nếu cả hai pha đều chạy và chạm cùng tổng dữ liệu, lượng đọc có thể không giảm, thậm chí tăng do quét lặp.

**“Nếu không viết `entity.health` trong mã, cache chắc chắn không nạp byte liên quan health.”** Không thể suy như vậy với AoS/object layout không được bảo đảm. Cần xét cache line, layout thực tế và profiler.

**“Loop fission và SoA là một.”** Không. Một cái thay đổi **thứ tự tổ chức xử lý**, một cái thay đổi **bố trí dữ liệu**. Chúng có thể phối hợp nhưng cần đánh giá riêng.

**“Một vòng lặp lớn luôn tốt hơn vì chỉ quét một lần.”** Không. Nó có thể làm nhiều pha không cần thiết, thêm nhánh và giảm khả năng chọn subset.

**“Mọi pha đều có thể đổi thứ tự vì chúng đọc trường khác nhau.”** Chưa chắc. Có thể có bất biến liên trường, side effect, aliasing, phụ thuộc vòng lặp hoặc vấn đề snapshot.

**“Readonly khiến typed array không thể bị thay đổi.”** Không. `Readonly` của TypeScript không đóng băng các phần tử typed array ở runtime.

**“Tách thành ECS system là tự động cache-friendly.”** Không. Cần bố trí component, cách query, archetype/chunk, scheduling và dữ liệu tương ứng.

**“Vòng lặp đơn giản sẽ tự động dùng SIMD.”** Không. Vectorization phụ thuộc runtime/compiler, phép toán, phụ thuộc dữ liệu và phần cứng.

**“Microbenchmark nhanh hơn nghĩa là frame/request nhanh hơn tương ứng.”** Không. Cần đo Amdahl, conversion, allocation, GC, I/O và chi phí hệ thống khác.

## 18. Bài tập vận dụng

### Tình huống A — Chuyển động mỗi frame, sát thương hiếm

Một game có 200.000 entity, chuyển động 60 lần/giây nhưng damage chỉ xảy ra ở khoảng 5% frame. Có nên tách vòng cập nhật `Position/Velocity` khỏi vòng `Health/Damage`?

> **Gợi ý:** Có lý do để thử: lịch chạy khác nhau, damage phase thường có thể bỏ qua. Nhưng baseline fused có nhánh điều kiện cũng có thể không đọc health khi tắt, nên đo cả hai, bao gồm allocation và độ trễ frame. Nếu damage chỉ tác động rất ít entity, cân nhắc xử lý theo danh sách ID thay vì quét cả cột.

### Tình huống B — Mọi system luôn cần cùng hai cột

Hai phép xử lý độc lập đều đọc `vx` và `vy`, luôn chạy trong cùng frame, không có side effect. Một lập trình viên muốn tách thành hai pass vì “loop fission tốt cho cache”. Có nên đồng ý?

> **Gợi ý:** Chưa có cơ sở. Fusion có thể dùng lại `vx/vy` trong một lượt quét. Đo trên dữ liệu đại diện; so sánh cả code complexity và khả năng compiler tối ưu.

### Tình huống C — Một triệu object chứa cả metadata

Ứng dụng quản lý một triệu object gồm `x, y, vx, vy, name, inventory, notes`. Tác vụ tính chuyển động không đọc metadata. Chỉ chia một loop thành hai loop có đủ để chắc chắn giảm cache miss?

> **Gợi ý:** Không. Tách giúp rõ trách nhiệm nhưng AoS và layout runtime có thể vẫn làm truy cập phân tán. Cân nhắc dữ liệu chuyển động dạng SoA/chunk và đo, đồng thời tính chi phí duy trì mapping ID/offset.

### Tình huống D — Phụ thuộc giữa các phần tử

Mỗi `position[i]` phụ thuộc vào `position[i-1]` **đã cập nhật**. Một nhóm muốn tách bước tính velocity của mọi phần tử khỏi bước cập nhật position của mọi phần tử. Rủi ro là gì?

> **Gợi ý:** Phụ thuộc mang qua vòng lặp có thể làm thay đổi kết quả; thử phản ví dụ ở mục 11. Phải chứng minh bảo toàn thứ tự hoặc thiết kế một thuật toán khác có cùng hợp đồng.

### Tình huống E — Cấp phát quá nhiều buffer

Phiên bản split nhanh hơn ở microbenchmark CPU nhưng làm p99 tăng vì cấp phát nhiều typed array mới mỗi frame. Phải làm gì?

> **Gợi ý:** Profile GC và allocation. Cân nhắc pool, double buffer hoặc tái sử dụng buffer theo quyền sở hữu; benchmark cả chi phí swap/copy và xác minh không xảy ra aliasing hay race.

### Tình huống F — Truy vấn ECS theo subset

`DamageSystem` chỉ tác động 150 entity trong một triệu entity. Một thiết kế quét toàn bộ `health` và kiểm tra `pendingDamage > 0`. Có thể giảm công việc bằng cách nào?

> **Gợi ý:** Dùng danh sách sự kiện/ID, tra `entityId → offset` và chỉ xử lý tập liên quan, nếu mật độ sự kiện đủ thấp. Nhưng đó là thay đổi thuật toán và chỉ mục, phải cân nhắc truy cập ngẫu nhiên, trùng event và việc duy trì ánh xạ.

### Tình huống G — Benchmark không công bằng

Nhóm A chạy bản fused trên AoS; nhóm B chạy bản split trên SoA và thêm event filtering. B nhanh hơn 30% trên một máy. Có thể kết luận loop fission mang lại 30% không?

> **Gợi ý:** Không. Đã đổi cùng lúc layout, tập công việc và lịch chạy. Cần phép thử phân tầng: cùng layout/cùng semantic trước, rồi đổi riêng SoA, riêng scheduler/event filtering, cuối cùng benchmark tích hợp.

## Kết luận

**Phân tách vòng lặp để tránh đọc trường không cần thiết** là cách tổ chức các bước xử lý theo **những tập trường và tần suất sử dụng khác nhau**. Nó đặc biệt hữu ích khi một pha có thể bỏ qua, khi các consumer chỉ cần những cột riêng biệt, hoặc khi scheduler/ECS có thể chạy các system trên nhóm component phù hợp. Khi đi cùng SoA/chunk, phân tách có thể tạo điều kiện cho spatial locality, giảm working set và tối ưu batch/SIMD; nhưng **không tự động bảo đảm ít cache miss hay nhanh hơn**.

Trong DOP, hãy định nghĩa rõ read/write sets, quyền sở hữu, bất biến và đầu ra của từng phép biến đổi; chỉ đổi thứ tự sau khi đã chứng minh hoặc kiểm thử tính tương đương. Trong DOD, hãy xét cả lợi ích **bỏ công việc không cần** lẫn chi phí **quét thêm, cấp phát, đồng bộ và mất tái sử dụng**. Quyết định cuối cùng phải dựa vào **workload và số đo thực tế**, không chỉ vào tên kỹ thuật “loop fission”.
