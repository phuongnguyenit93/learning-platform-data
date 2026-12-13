# Quyền sở hữu dữ liệu và nơi chịu trách nhiệm cập nhật

Trong **Data Oriented Programming (DOP)**, dữ liệu được biểu diễn bằng cấu trúc rõ ràng, còn các phép xử lý được tổ chức thành những bước có đầu vào, đầu ra và hợp đồng cụ thể. Khi nhiều phần của hệ thống cùng đọc một dữ liệu, câu hỏi quan trọng không chỉ là “dữ liệu được đặt ở đâu?”, mà còn là **“ai có quyền quyết định một thay đổi là hợp lệ và nơi nào thực hiện thay đổi đó?”**.

Bài học thuộc chủ đề **Tách dữ liệu và xử lý**. Ta sẽ phân biệt quyền đọc, quyền đề xuất thay đổi và quyền ghi chính thức; thiết kế một nơi chịu trách nhiệm cập nhật dữ liệu; và xem cách áp dụng nguyên tắc này trong nghiệp vụ, xử lý đồng thời cũng như các hệ thống chú trọng hiệu năng như ECS và xử lý theo lô.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định **nguồn dữ liệu chuẩn** (*source of truth*) và **chủ sở hữu cập nhật** (*write owner*) cho một tập dữ liệu.
- Phân biệt quyền sở hữu cập nhật với quyền tham chiếu dữ liệu, quyền sở hữu bộ nhớ và nơi lưu trữ vật lý.
- Thiết kế luồng **yêu cầu thay đổi → kiểm tra bất biến → cập nhật → công bố kết quả**, trong đó xử lý nghiệp vụ có thể kiểm thử độc lập.
- Giải thích vì sao chỉ định một nơi ghi chưa đủ nếu thiếu giao dịch nguyên tử, kiểm tra phiên bản hoặc phối hợp xử lý đồng thời.
- Vận dụng cùng một tư duy cho dữ liệu bất biến ở cấp nghiệp vụ và bộ đệm được cập nhật tại chỗ trong xử lý hiệu năng cao.

## 2. “Sở hữu dữ liệu” thực sự nghĩa là gì?

Giả sử giỏ hàng, kho và hệ thống giao hàng đều cần biết số lượng hàng còn lại. Cả ba có thể **đọc** số lượng, nhưng không nhất thiết cả ba được **ghi** trực tiếp vào số lượng đó.

Trong bài này, **chủ sở hữu cập nhật** là thành phần chịu trách nhiệm cho các quy tắc quyết định dữ liệu có được đổi hay không, đổi như thế nào và lúc nào thay đổi trở thành chính thức. Chủ sở hữu có thể là một module, một dịch vụ, một hệ thống xử lý trong game hoặc một giai đoạn trong pipeline; không bắt buộc là một đối tượng có phương thức tự thay đổi chính nó.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Nguồn dữ liệu chuẩn** | Khi hai bản sao khác nhau, bản nào có thẩm quyền? | Bản ghi tồn kho do dịch vụ Inventory quản lý. |
| **Chủ sở hữu cập nhật** | Ai kiểm tra bất biến và chấp thuận thay đổi? | Luồng xử lý lệnh của Inventory. |
| **Bên đọc dữ liệu** | Ai được xem ảnh chụp hoặc phép chiếu dữ liệu? | Trang sản phẩm, báo cáo, giỏ hàng. |
| **Bên yêu cầu thay đổi** | Ai gửi ý định thay đổi nhưng không tự ghi? | Order yêu cầu giữ hàng cho đơn mua. |
| **Nơi lưu trữ** | Dữ liệu được cất vật lý ở đâu? | Bảng SQL, tệp, bộ nhớ, vùng đệm ECS. |

Cần tránh đồng nhất các nghĩa khác nhau của từ *ownership*:

- Trong thiết kế ứng dụng, **write ownership** nói về thẩm quyền bảo vệ quy tắc cập nhật.
- Trong ngôn ngữ như Rust, **memory ownership/borrowing** còn nói về vòng đời giá trị, tham chiếu và quyền truy cập bộ nhớ; đó là cơ chế có thể hỗ trợ, nhưng không tự chọn đúng chủ sở hữu nghiệp vụ.
- Trong hệ phân tán, “một chủ sở hữu” là **một đường quyết định ghi có thẩm quyền** tại một thời điểm hoặc trên một phân vùng dữ liệu, không có nghĩa luôn chỉ có một tiến trình đang chạy.

**Nguyên tắc thực hành:** Nhiều nơi được đọc và gửi đề nghị; mỗi bất biến quan trọng cần có một ranh giới chịu trách nhiệm quyết định việc ghi.

## 3. Vì sao cập nhật từ nhiều nơi dễ gây lỗi?

Xét mặt hàng có 10 sản phẩm thực tế, 4 sản phẩm đang giữ cho các đơn chưa giao. Số lượng có thể bán thêm là:

~~~text
available = onHand - reserved = 10 - 4 = 6
~~~

Giả sử Order trực tiếp tăng biến **reserved**, Warehouse trực tiếp giảm **onHand**, còn một trang quản trị sửa cả hai trường. Từng đoạn mã có thể hợp lý khi chạy riêng, nhưng không có chỗ chung kiểm tra các bất biến:

~~~text
onHand >= 0
reserved >= 0
reserved <= onHand
một đơn hàng chỉ được giữ hoặc giải phóng số lượng đã ghi nhận của chính nó
~~~

Hai yêu cầu đồng thời đều đọc **available = 6** rồi cùng giữ 4 sản phẩm. Nếu chỉ kiểm tra trước khi ghi, cả hai có thể được chấp thuận, để lại tổng lượng giữ là 12 trên 10 sản phẩm. Một lỗi khác là xử lý hủy đơn hai lần, làm số lượng giữ bị trừ lặp.

Các lỗi này có những nguyên nhân riêng cần phân biệt:

1. **Không rõ thẩm quyền:** các thành phần tự áp dụng quy tắc khác nhau.
2. **Không rõ ranh giới dữ liệu:** thay đổi một trường mà bỏ sót những trường liên quan.
3. **Không rõ thứ tự hoặc tính nguyên tử:** nhiều thao tác cùng hợp lệ trên ảnh chụp cũ nhưng kết hợp lại không hợp lệ.
4. **Không rõ danh tính yêu cầu:** thử lại hoặc gửi trùng làm cùng một hành động được thực hiện nhiều lần.

Chỉ đổi sang cấu trúc dữ liệu bất biến không tự giải quyết cả bốn vấn đề. Bất biến giúp tránh sửa nhầm giá trị đã chia sẻ, còn **quyền sở hữu cập nhật và cơ chế ghi nguyên tử** quyết định hệ thống có duy trì được tính đúng đắn hay không.

## 4. Thiết kế ranh giới cập nhật

Với ví dụ kho hàng, ta chọn một **Inventory owner** chịu trách nhiệm cho số hàng thực có, lượng đã giữ theo từng đơn và các phép thay đổi tồn kho. Các thành phần khác gửi **lệnh** (*command*), chẳng hạn Reserve, Release, Receive hay Ship.

~~~mermaid
flowchart LR
    O[Order: đề nghị giữ hàng] -->|Reserve| I[Inventory owner]
    W[Warehouse: nhập và xuất kho] -->|Receive / Ship| I
    I -->|Đọc, kiểm tra, ghi nguyên tử| S[(Nguồn dữ liệu chuẩn)]
    I -->|Sự kiện sau khi ghi thành công| P[Read model / Báo cáo]
    P -->|Dữ liệu để hiển thị| U[Giao diện]
~~~

Một thay đổi đi qua các bước sau:

1. **Đầu vào:** bên gọi gửi ý định cùng định danh liên quan, ví dụ “giữ 4 sản phẩm SKU-A cho đơn ORD-9”.
2. **Đọc trạng thái có thẩm quyền:** lấy số tồn và các lượt giữ hiện tại.
3. **Quyết định:** hàm xử lý kiểm tra số lượng hợp lệ, đơn có bị giữ trùng hay không và còn đủ hàng hay không.
4. **Ghi có điều kiện:** lưu toàn bộ trạng thái liên quan dưới ranh giới nguyên tử phù hợp; từ chối nếu dữ liệu đã thay đổi trong lúc xử lý.
5. **Công bố:** sau khi ghi thành công, các thành phần đọc có thể cập nhật bản sao hay dữ liệu suy diễn của mình.

Điểm mấu chốt là **tách quyết định khỏi tác dụng phụ**: một hàm nhận trạng thái và lệnh, trả về kết quả mới hoặc lỗi; một lớp điều phối chịu trách nhiệm đọc, ghi, xử lý xung đột và phát sự kiện.

### Ai sở hữu từng loại dữ liệu?

| Dữ liệu | Chủ sở hữu ghi | Nơi khác được làm gì? |
| --- | --- | --- |
| Số lượng hàng có thật, số lượng đã giữ theo đơn | Inventory | Gửi lệnh giữ, nhả, nhập hoặc xuất; đọc bản chiếu. |
| Trạng thái thanh toán | Payment | Nhận yêu cầu thanh toán; phát kết quả. Inventory không tự sửa thanh toán. |
| Trạng thái đơn hàng | Order | Lắng nghe kết quả từ Payment, Inventory và chuyển trạng thái đơn theo quy tắc của Order. |
| Số lượng “còn bán” hiển thị | Projection / truy vấn suy diễn | Tính từ dữ liệu đã được chấp thuận; không quyết định việc giữ hàng. |

**Nguồn dữ liệu chuẩn** không đồng nghĩa “mọi hệ thống chỉ có một cơ sở dữ liệu”. Mỗi lĩnh vực có thể sở hữu phần dữ liệu và bất biến của mình. Khi một quy trình đi qua nhiều lĩnh vực, cần phối hợp bằng kết quả lệnh, sự kiện hoặc quy trình bù trừ, thay vì cho một dịch vụ tự sửa bảng của dịch vụ khác.

## 5. Ví dụ TypeScript: dữ liệu tường minh, quyết định thuần

Để dễ kiểm chứng, mỗi trạng thái Inventory dưới đây đại diện cho **một SKU**. Lượng hàng đã giữ được lưu theo **mã đơn**, giúp biết chính xác lượt giữ nào được giải phóng hoặc xuất kho.

Hợp đồng dữ liệu:

~~~typescript
type Inventory = Readonly<{
  sku: string;
  onHand: number;
  reservations: Readonly<Record<string, number>>; // orderId -> số đã giữ
  version: number;
}>;

type Command =
  | { type: "Receive"; qty: number }
  | { type: "Reserve"; orderId: string; qty: number }
  | { type: "Release"; orderId: string }
  | { type: "Ship"; orderId: string };

type Result =
  | { ok: true; next: Inventory }
  | { ok: false; reason: string };

function applyInventoryCommand(
  current: Inventory,
  command: Command
): Result {
  const reserved = Object.values(current.reservations)
    .reduce((sum, qty) => sum + qty, 0);

  if (command.type === "Receive") {
    if (!Number.isSafeInteger(command.qty) || command.qty <= 0) {
      return { ok: false, reason: "Số lượng nhập phải là số nguyên dương" };
    }
    const onHand = current.onHand + command.qty;
    if (!Number.isSafeInteger(onHand)) {
      return { ok: false, reason: "Số lượng vượt miền số nguyên an toàn" };
    }
    return {
      ok: true,
      next: { ...current, onHand, version: current.version + 1 }
    };
  }

  if (command.orderId.trim() === "") {
    return { ok: false, reason: "Thiếu mã đơn hàng" };
  }

  if (command.type === "Reserve") {
    if (!Number.isSafeInteger(command.qty) || command.qty <= 0) {
      return { ok: false, reason: "Số lượng giữ phải là số nguyên dương" };
    }
    if (Object.prototype.hasOwnProperty.call(
      current.reservations, command.orderId
    )) {
      return { ok: false, reason: "Đơn này đã có lượt giữ hàng" };
    }
    if (current.onHand - reserved < command.qty) {
      return { ok: false, reason: "Không đủ hàng để giữ" };
    }
    return {
      ok: true,
      next: {
        ...current,
        reservations: {
          ...current.reservations,
          [command.orderId]: command.qty
        },
        version: current.version + 1
      }
    };
  }

  if (!Object.prototype.hasOwnProperty.call(
    current.reservations, command.orderId
  )) {
    return { ok: false, reason: "Không tìm thấy lượt giữ của đơn" };
  }

  const held = current.reservations[command.orderId];
  const reservations = { ...current.reservations };
  delete reservations[command.orderId];

  if (command.type === "Release") {
    return {
      ok: true,
      next: { ...current, reservations, version: current.version + 1 }
    };
  }

  // Ship: chỉ xuất lượng đã được giữ cho chính đơn này.
  return {
    ok: true,
    next: {
      ...current,
      onHand: current.onHand - held,
      reservations,
      version: current.version + 1
    }
  };
}
~~~

Với trạng thái đầu vào hợp lệ, hàm bảo toàn các bất biến: lượng tồn không âm, tổng lượng giữ không vượt tồn thực tế và một đơn không tạo hai lượt giữ cho cùng SKU. Trạng thái cũ không bị thay đổi; chỉ khi lệnh hợp lệ mới có trạng thái mới. Kiểu **Readonly** ở đây diễn đạt hợp đồng và hỗ trợ kiểm tra tĩnh của TypeScript, nhưng không tự đóng băng dữ liệu ở runtime; bên gọi vẫn phải tránh chia sẻ tham chiếu cho mã có thể đột biến và phải xác thực dữ liệu đọc từ nguồn ngoài.

Ví dụ sử dụng:

~~~typescript
const before: Inventory = {
  sku: "SKU-A",
  onHand: 10,
  reservations: { "ORD-1": 4 },
  version: 7
};

const result = applyInventoryCommand(before, {
  type: "Reserve",
  orderId: "ORD-9",
  qty: 5
});

if (result.ok) {
  // Bản ghi mới: onHand = 10, tổng đã giữ = 9, còn bán = 1.
  console.log(result.next.version); // 8
}
console.log(before.version); // Vẫn là 7
~~~

Nếu yêu cầu ORD-9 giữ 7 thay vì 5, hàm trả lỗi vì chỉ còn 6 sản phẩm chưa được giữ. Nếu ORD-1 gửi Release hai lần, lần đầu xóa đúng lượt giữ, lần thứ hai bị từ chối thay vì âm thầm trừ lặp. Tùy hợp đồng API, hệ thống thực tế cũng có thể coi một yêu cầu Release trùng là thành công **idempotent**; điều quan trọng là định nghĩa nhất quán và không cập nhật sai dữ liệu.

**Giới hạn có chủ đích của ví dụ:** hàm giả định bản ghi đầu vào đã được kiểm tra hợp lệ, số phiên bản còn trong miền hỗ trợ và chỉ xử lý một SKU trong một lần. Ứng dụng thật cần xác thực trạng thái lưu trữ, xử lý hủy/đổi số lượng giữ, các đơn có nhiều SKU và quy tắc hết hạn giữ hàng. Không nên lấy đoạn mã này làm một dịch vụ kho hoàn chỉnh.

## 6. Hàm thuần chưa bảo đảm an toàn đồng thời

Giả sử hai request cùng đọc bản ghi phiên bản 7 và cả hai đều tạo trạng thái hợp lệ riêng. Nếu hai kết quả ghi đè nhau, có thể mất một cập nhật (*lost update*). Vì vậy quyền sở hữu logic phải đi cùng **ranh giới lưu trữ nguyên tử**.

Một cách phổ biến là ghi có điều kiện theo phiên bản (*optimistic concurrency control*):

~~~typescript
interface InventoryStore {
  load(sku: string): Promise<Inventory>;
  compareAndSet(
    sku: string,
    expectedVersion: number,
    next: Inventory
  ): Promise<boolean>;
}

async function handleCommand(
  store: InventoryStore,
  sku: string,
  command: Command
): Promise<Result> {
  const before = await store.load(sku);
  const decision = applyInventoryCommand(before, command);
  if (!decision.ok) return decision;

  // compareAndSet phải là một thao tác có điều kiện, nguyên tử ở storage.
  const saved = await store.compareAndSet(
    sku, before.version, decision.next
  );
  if (!saved) {
    return { ok: false, reason: "VERSION_CONFLICT" };
  }
  return decision;
}
~~~

Ví dụ: request A lưu trước từ phiên bản 7 lên 8; request B cố lưu với điều kiện phiên bản vẫn bằng 7 nên bị từ chối. B phải nạp trạng thái mới, chạy lại quyết định theo dữ liệu mới và có thể nhận kết quả “không đủ hàng”. **Không thể chỉ chạy lại thao tác ghi của trạng thái cũ.**

Ở môi trường thực tế cần chú ý thêm:

- **Giao dịch và đơn vị bất biến:** nếu một bất biến trải qua nhiều bản ghi, thao tác nguyên tử phải bao phủ đủ các bản ghi liên quan hoặc quy trình phải được thiết kế lại. Với đơn nhiều SKU, chỉ ghi từng SKU độc lập chưa bảo đảm giữ được cả đơn hoặc không giữ gì.
- **Yêu cầu trùng:** dùng định danh lệnh/khóa idempotency và ghi nhận kết quả xử lý để tránh thực hiện lại Receive, Ship hay thanh toán khi client thử lại sau khi mất kết nối.
- **Sự kiện sau ghi:** chỉ phát sự kiện về cập nhật đã được commit. Khi cần bảo đảm lưu dữ liệu và gửi sự kiện cùng nhau, có thể dùng mẫu *transactional outbox*.
- **Bản đọc trễ:** một projection hoặc cache có thể chưa theo kịp nguồn dữ liệu chuẩn. Không dựa vào con số hiển thị ở đó để chấp thuận lệnh giữ hàng.
- **Phân vùng:** có thể cho nhiều worker xử lý các SKU độc lập, nhưng các lệnh ảnh hưởng cùng một SKU vẫn phải được phối hợp theo cùng cơ chế nhất quán.

Vì thế, “một nơi chịu trách nhiệm cập nhật” là quy tắc về **quyền quyết định**. Lock, transaction, phiên bản, hàng đợi hay lịch chạy là các cơ chế thực thi quy tắc ấy trong từng môi trường.

## 7. Quyền sở hữu trong xử lý dữ liệu hiệu năng cao

DOP còn quan tâm đến **cách bố trí dữ liệu trong bộ nhớ**, **tính cục bộ truy cập**, **xử lý theo lô** và khả năng tận dụng **SIMD**. Ở đây, tạo bản sao bất biến cho hàng triệu phần tử ở mỗi khung hình có thể tốn kém. Chủ sở hữu cập nhật vẫn hữu ích, nhưng ranh giới có thể là **một pha xử lý** hoặc **một hệ thống ECS**, thay vì một service nghiệp vụ.

Ví dụ trong game có mảng vị trí và vận tốc của các thực thể:

~~~typescript
function integratePosition(
  posX: Float32Array,
  posY: Float32Array,
  velX: Float32Array,
  velY: Float32Array,
  dt: number
): void {
  const size = posX.length;
  if (!Number.isFinite(dt) ||
      posY.length !== size ||
      velX.length !== size ||
      velY.length !== size) {
    throw new Error("Bộ đệm hoặc bước thời gian không hợp lệ");
  }

  // Trong pha này, MovementSystem có quyền ghi độc quyền posX/posY.
  for (let i = 0; i < size; i++) {
    posX[i] += velX[i] * dt;
    posY[i] += velY[i] * dt;
  }
}
~~~

Ví dụ dùng kiểu bố trí **Structure of Arrays (SoA)**: các giá trị cùng thuộc tính nằm trong các mảng liên tiếp. Khi duyệt nhiều thực thể để cập nhật vị trí, cách bố trí này *có thể* thuận lợi cho tính cục bộ bộ nhớ, vector hóa hoặc xử lý theo lô so với việc lần lượt chạm đến nhiều đối tượng phân tán. Mức cải thiện thực tế phụ thuộc tác vụ, kích thước dữ liệu, nền tảng và trình biên dịch/JIT; **không thể kết luận cứ dùng Float32Array là tự động có SIMD hoặc luôn nhanh hơn**.

Trong một pha cập nhật:

- **MovementSystem** là bên ghi chính thức vào các bộ đệm vị trí; các hệ thống khác chỉ đọc hoặc gửi yêu cầu thay đổi.
- **PhysicsSystem** có thể là bên ghi vị trí ở một pha khác, nếu lịch chạy chỉ rõ thứ tự và quan hệ phụ thuộc; không có hai bên ghi đồng thời mà thiếu đồng bộ.
- **RenderSystem** đọc vị trí sau khi pha cập nhật hoàn tất, hoặc đọc một bộ đệm ảnh chụp riêng (*double buffering*) khi cần chạy song song.

Nếu hai hệ thống cần sửa cùng một cột dữ liệu, ta phải quy định thứ tự, phân vùng ghi không giao nhau, hoặc gom lệnh thay đổi vào một bước xử lý. Việc phân công quyền ghi **theo trường dữ liệu, phân vùng và giai đoạn** giúp vừa bảo vệ tính đúng đắn, vừa giữ được ưu điểm của cập nhật tại chỗ.

| Bối cảnh | Ranh giới chủ sở hữu hợp lý | Cách cập nhật thường dùng |
| --- | --- | --- |
| Ứng dụng nghiệp vụ | Module/service bảo vệ bất biến | Hàm quyết định thuần + ghi trong transaction. |
| Pipeline dữ liệu | Bước chuyển đổi sở hữu đầu ra của bước đó | Đầu vào chỉ đọc; tạo đầu ra mới hoặc chuyển giao vùng đệm. |
| ECS/game loop | System và pha xử lý sở hữu những cột được phép ghi | Cập nhật tại chỗ theo lô, scheduler ngăn truy cập xung đột. |
| Xử lý song song | Worker sở hữu một phân vùng độc lập | Ghi phân vùng riêng rồi hợp nhất có quy tắc. |

**Tách dữ liệu và xử lý không có nghĩa mọi dữ liệu luôn bất biến.** Điều cần giữ là **quyền đột biến có phạm vi rõ ràng**, trình tự xử lý xác định và hợp đồng dữ liệu dễ kiểm tra.

## 8. Xác định chủ sở hữu phù hợp khi thiết kế

Một cách thực dụng là đi từ **bất biến** thay vì đi từ tên lớp hoặc vị trí của bảng dữ liệu:

1. **Liệt kê dữ liệu và bất biến.** Ví dụ: lượng đã giữ không vượt lượng thực có; đơn hàng không được giao trước khi thanh toán.
2. **Tìm nơi có đủ thông tin để quyết định.** Nơi nào kiểm tra được bất biến mà không phụ thuộc bản sao dễ trễ?
3. **Khoanh đơn vị cập nhật nguyên tử.** Các trường nào buộc phải thay đổi cùng nhau? Có thể phân vùng theo SKU, tài khoản hay thực thể không?
4. **Đặt API ở dạng ý định.** Ưu tiên Reserve(orderId, qty) thay vì setReserved(value), vì lệnh diễn đạt việc cần làm và để owner kiểm tra quy tắc.
5. **Định nghĩa hợp đồng đọc.** Bản nào là nguồn chuẩn, bản nào chỉ để hiển thị, mức độ trễ nào được chấp nhận?
6. **Chọn cơ chế đồng thời theo thực tế.** Transaction/compare-and-set cho dữ liệu lưu trữ; scheduler/khóa/phân vùng cho bộ đệm chia sẻ.
7. **Đo trước khi tối ưu.** Nếu chi phí sao chép hoặc truy cập rời rạc gây nghẽn, cân nhắc batching, SoA hay ghi tại chỗ trong ranh giới an toàn.

### Các dấu hiệu thiết kế cần xem lại

| Dấu hiệu | Hệ quả có thể gặp | Cách điều chỉnh |
| --- | --- | --- |
| Hai module cùng cập nhật một trường nghiệp vụ | Quy tắc phân tán, khó phát hiện lỗi | Chuyển sang lệnh gửi về một owner có thẩm quyền. |
| Hàm “đọc” trả về đối tượng lồng nhau có thể sửa | Thay đổi ngầm, khó lần theo nguồn gốc | Trả snapshot, dữ liệu chỉ đọc hoặc bản sao an toàn. |
| Owner chỉ là lớp chứa hàm set giá trị | Vẫn cho phép trạng thái bất hợp lệ | Đặt kiểm tra bất biến trong thao tác mang ý nghĩa nghiệp vụ. |
| Owner trở thành “siêu module” xử lý mọi thứ | Ghép nối cao, tranh chấp tài nguyên | Chia theo bất biến, lĩnh vực, phân vùng hoặc giai đoạn. |
| UI/cache quyết định có đủ tài nguyên để ghi | Chấp thuận theo dữ liệu trễ | Kiểm tra lại tại nguồn chuẩn khi commit. |
| Hàng đợi có một consumer nhưng thao tác không nguyên tử | Mất cập nhật khi crash/retry/chuyển leader | Bổ sung transaction, idempotency và cơ chế phục hồi. |
| Nhiều system ECS ghi cùng buffer không có lịch rõ ràng | Data race hoặc kết quả phụ thuộc thứ tự | Khai báo quyền đọc/ghi, sắp pha hoặc chia phân vùng. |

## 9. Tình huống tự kiểm tra

**Tình huống A — hạn mức tài khoản.** Giao diện hiển thị người dùng còn hạn mức 500. Hai yêu cầu chi 400 được gửi gần như đồng thời. Ai có quyền duyệt? **Gợi ý:** giao diện chỉ hiển thị; bộ phận sở hữu số dư/hạn mức phải kiểm tra và cập nhật trong ranh giới nguyên tử. Hai request dùng cùng bản đọc cũ không được cùng vượt qua kiểm tra rồi ghi.

**Tình huống B — bảng xếp hạng.** Dịch vụ Game ghi kết quả trận đấu, bảng xếp hạng dựng từ các sự kiện kết quả. Nếu bảng xếp hạng chậm 2 giây, có nên cho nó sửa kết quả trận đấu để khớp số điểm hiển thị? **Không.** Bảng xếp hạng là dữ liệu suy diễn, cần đồng bộ lại từ nguồn kết quả có thẩm quyền; quyền quyết định sửa kết quả nằm ở bên sở hữu luật ghi kết quả.

**Tình huống C — ECS.** MovementSystem và CollisionSystem đều sửa vị trí của cùng thực thể. Có nhất thiết cấm một trong hai không? **Không.** Có thể cho MovementSystem tích phân vị trí trước, rồi CollisionSystem hiệu chỉnh vị trí sau, với lịch thực thi rõ ràng. Điều cần tránh là ghi chồng không được điều phối vào cùng vùng dữ liệu trong cùng pha.

## 10. Ghi nhớ

- **Sở hữu cập nhật là trách nhiệm bảo vệ bất biến**, không đơn thuần là nơi đặt dữ liệu hoặc ai giữ tham chiếu tới bộ nhớ.
- **Đọc có thể chia sẻ rộng; ghi cần có đường quyết định rõ.** Bên khác gửi lệnh hoặc sự kiện, chủ sở hữu kiểm tra và chấp thuận.
- **Hàm xử lý thuần giúp diễn đạt quy tắc**, nhưng transaction, phiên bản và idempotency mới giúp áp dụng quy tắc an toàn trước đồng thời và thử lại.
- **DOP cho phép nhiều chiến lược cập nhật:** trạng thái bất biến trong nghiệp vụ hoặc cập nhật tại chỗ theo lô trong ECS, miễn quyền ghi, dữ liệu đầu vào/đầu ra và thứ tự xử lý đều tường minh.

**Câu hỏi chốt:** Với mỗi trường dữ liệu có thể thay đổi, bạn có chỉ ra được *nguồn chuẩn, người có quyền quyết định, bất biến cần bảo vệ và cách ghi nguyên tử* hay không? Nếu chưa, ranh giới sở hữu dữ liệu của hệ thống vẫn còn mơ hồ.
