# Sao chép bảo vệ ở đầu vào và đầu ra

Trong **DATA_ORIENTED_PROGRAMMING**, dữ liệu đi qua ranh giới giữa các mô-đun thường được giả định là một giá trị có ý nghĩa rõ ràng: với cùng đầu vào, phép biến đổi cần tạo ra cùng kết quả. Giả định này dễ bị phá vỡ khi hai nơi cùng nắm tham chiếu tới một mảng hay đối tượng có thể sửa. **Sao chép bảo vệ** (*defensive copying*) là một cách thiết lập quyền sở hữu dữ liệu: mô-đun tạo bản sao thích hợp khi nhận dữ liệu vào và khi đưa dữ liệu ra, nhờ đó người gọi không thể vô tình thay đổi trạng thái mà mô-đun đang giữ.

Bài học thuộc chương **Bất biến**. Ta sẽ phân biệt sao chép ở đầu vào (*copy-in*) và đầu ra (*copy-out*), sao chép nông và sâu, dữ liệu bất biến, chi phí bộ nhớ và những lựa chọn thay thế như chia sẻ an toàn hoặc chuyển quyền sở hữu. Đây là một kỹ thuật hỗ trợ mục tiêu rộng hơn của lập trình lấy dữ liệu làm trung tâm: làm rõ hợp đồng, giảm trạng thái biến đổi và tách xử lý khỏi biểu diễn dữ liệu. Nó không đồng nghĩa với việc mọi hàm đều phải nhân đôi toàn bộ dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát hiện lỗi do **aliasing**: nhiều tham chiếu cùng trỏ tới dữ liệu có thể thay đổi.
- Xác định lúc nào phải sao chép **khi nhận** và **khi trả** dữ liệu để duy trì bất biến của mô-đun.
- Chọn giữa bản sao nông, bản sao sâu có kiểm soát, đối tượng bất biến, cấu trúc chia sẻ và chuyển quyền sở hữu.
- Viết và kiểm thử một ranh giới dữ liệu an toàn bằng TypeScript; đối chiếu với `List.copyOf` và *unmodifiable view* trong Java.
- Cân nhắc số lần cấp phát, băng thông bộ nhớ, GC, tính cục bộ, xử lý theo lô, ECS và SIMD trước khi sao chép dữ liệu khối lượng lớn.

## 2. Vấn đề gốc: cùng một dữ liệu có nhiều chủ sở hữu ngầm

Giả sử mô-đun tính hóa đơn nhận danh sách dòng hàng. Một phiên bản dễ mắc lỗi là:

```ts
type Line = { sku: string; quantity: number };

class UnsafeOrder {
  private readonly lines: Line[];

  constructor(lines: Line[]) {
    this.lines = lines; // giữ nguyên tham chiếu tới mảng của caller
  }

  getLines(): Line[] {
    return this.lines; // trả luôn tham chiếu nội bộ
  }

  totalQuantity(): number {
    return this.lines.reduce((sum, line) => sum + line.quantity, 0);
  }
}

const source: Line[] = [{ sku: "A", quantity: 2 }];
const order = new UnsafeOrder(source);

source[0].quantity = 20; // sửa qua tham chiếu đầu vào
console.log(order.totalQuantity()); // 20, dù order không có lệnh cập nhật

const exposed = order.getLines();
exposed.push({ sku: "B", quantity: 3 }); // sửa qua tham chiếu đầu ra
console.log(order.totalQuantity()); // 23
```

Từ khóa `private readonly` của TypeScript không giải quyết vấn đề này: `readonly` ngăn mã trong lớp gán lại biến `lines`, nhưng không cấm sửa các phần tử trong mảng. `private` là kiểm soát truy cập ở mức TypeScript; ở đây tham chiếu đã bị rò rỉ qua `getLines` nên bên ngoài vẫn sửa được.

Sơ đồ sau cho thấy cả hai phía dùng chung một đối tượng:

```mermaid
flowchart LR
    A["Biến source<br/>ở bên ngoài"] --> C["Mảng Line[]<br/>có thể sửa"]
    B["UnsafeOrder.lines"] --> C
    D["getLines() trả về"] --> C
```

Khi đó, việc gọi `totalQuantity()` hai lần với cùng `order` có thể trả hai kết quả khác nhau mà không có lời gọi cập nhật rõ ràng trên `order`. Trong chương trình có nhiều bước xử lý bất đồng bộ, tình huống này còn khó tìm hơn: một bước giữ tham chiếu tới dữ liệu mà bước khác thay đổi sau đó.

**Alias không phải lúc nào cũng sai.** Nếu giá trị thực sự bất biến hoặc có hợp đồng chuyển quyền sở hữu rõ ràng, chia sẻ tham chiếu có thể rất an toàn và tiết kiệm. Vấn đề xuất hiện khi người sử dụng không biết ai được phép sửa dữ liệu, khi nào và thông qua đường nào.

## 3. Hai hướng sao chép bảo vệ và hợp đồng sở hữu

| Điểm tiếp giáp | Rủi ro | Biện pháp bảo vệ | Cam kết cần công bố |
| --- | --- | --- | --- |
| **Đầu vào**: caller → mô-đun | Caller sửa dữ liệu sau khi đưa cho mô-đun | Sao chép những phần có thể sửa trước khi lưu giữ | Thay đổi sau đó ở caller không làm thay đổi snapshot của mô-đun |
| **Đầu ra**: mô-đun → caller | Caller sửa đối tượng trả về rồi tác động ngược trạng thái nội bộ | Trả bản sao hoặc một cấu trúc đã thật sự bất biến | Caller không thể sửa trạng thái mô-đun thông qua kết quả |
| **Giữa các bước nội bộ** | Hai bước cùng sửa bộ đệm mà không có quy ước | Chủ sở hữu duy nhất, giao diện chỉ đọc hoặc snapshot | Bước nào có quyền ghi, vòng đời dữ liệu đến đâu |

Ví dụ: báo cáo tồn kho cần phản ánh trạng thái tại một thời điểm. Khi tạo báo cáo, có thể sao chép danh sách sản phẩm và số lượng thành một snapshot, rồi các phép biến đổi tính tổng, sắp xếp, lọc trên dữ liệu đó. Nếu snapshot chỉ chứa giá trị bất biến, nhiều phép biến đổi có thể chia sẻ nó mà không phải sao chép ở mọi hàm.

Một cách ghi hợp đồng rõ ràng:

> Hàm tạo `OrderSnapshot` nhận danh sách dòng hàng đã hợp lệ, sao chép dữ liệu cần thiết tại thời điểm gọi và không giữ tham chiếu tới phần tử có thể thay đổi của caller. Mỗi lần gọi `getLines()` trả bản sao độc lập. Không có phương thức nào làm thay đổi snapshot sau khi tạo.

Hợp đồng này mô tả **hành vi quan sát được**. Nó không bắt buộc phải dùng kiểu dữ liệu hay thư viện đặc biệt. Bên trong mô-đun vẫn có thể dùng biến cục bộ trong lúc xây dựng dữ liệu, miễn không để lộ trạng thái chia sẻ ngoài ý muốn.

## 4. Ví dụ TypeScript: sao chép đầu vào và đầu ra đúng cách

Ví dụ dưới đây sử dụng các dòng hàng chỉ gồm hai giá trị nguyên thủy: `sku` là chuỗi và `quantity` là số. Vì `string` và `number` không chứa đối tượng lồng nhau cần sao chép, ta có thể sao chép **mảng và từng phần tử** mà không phải triển khai một bộ sao chép đệ quy tổng quát.

### 4.1. Tạo snapshot không giữ tham chiếu của caller

```ts
type Line = {
  sku: string;
  quantity: number;
};

class OrderSnapshot {
  #lines: Line[];

  constructor(input: readonly Readonly<Line>[]) {
    if (input.length === 0 || input.length > 100) {
      throw new RangeError("Đơn hàng phải có từ 1 đến 100 dòng");
    }

    this.#lines = input.map((line) => {
      const sku = line.sku.trim();

      if (sku.length === 0 || sku.length > 32) {
        throw new RangeError("SKU phải dài 1 đến 32 ký tự");
      }
      if (
        !Number.isSafeInteger(line.quantity) ||
        line.quantity < 1 ||
        line.quantity > 1000
      ) {
        throw new RangeError("quantity phải là số nguyên từ 1 đến 1000");
      }

      // Tạo phần tử mới, không giữ alias đến line ban đầu.
      return { sku, quantity: line.quantity };
    });
  }

  getLines(): Line[] {
    // Sao chép cả mảng và từng đối tượng phần tử.
    return this.#lines.map((line) => ({ ...line }));
  }

  totalQuantity(): number {
    return this.#lines.reduce(
      (sum, line) => sum + line.quantity,
      0
    );
  }
}
```

`#lines` là trường riêng tư của JavaScript và không thể bị truy cập trực tiếp bằng thuộc tính thông thường từ bên ngoài lớp. Constructor **kiểm tra và tạo dữ liệu mới** trong cùng quá trình nhận đầu vào, thay vì giữ lại mảng gốc. Phương thức `getLines()` tạo đối tượng mới cho từng dòng; chỉ sao chép mảng (`return [...this.#lines]`) vẫn để caller sửa `quantity` của phần tử chung.

Các giới hạn 100 dòng, 32 ký tự và 1–1000 đơn vị là quy tắc minh họa. Trong ứng dụng thực, phải xuất phát từ hợp đồng nghiệp vụ. Ví dụ này dùng kiểu đầu vào đã được kiểm tra ở mức TypeScript; khi nhận JSON, CSV hay message chưa tin cậy, cần **giải mã từ `unknown` và kiểm tra hình dạng ở biên trước khi gọi constructor**. TypeScript không thực hiện việc xác thực runtime đó.

### 4.2. Kiểm tra hai hướng rò rỉ tham chiếu

```ts
const callerLines: Line[] = [{ sku: " A ", quantity: 2 }];
const snapshot = new OrderSnapshot(callerLines);

callerLines[0].quantity = 999;
callerLines.push({ sku: "B", quantity: 4 });

console.log(snapshot.getLines());
// [{ sku: "A", quantity: 2 }]

const returned = snapshot.getLines();
returned[0].quantity = 5;
returned.push({ sku: "C", quantity: 7 });

console.log(snapshot.totalQuantity()); // 2
console.log(snapshot.getLines());
// [{ sku: "A", quantity: 2 }]
```

Ở đầu vào, caller được phép thay đổi mảng cũ mà snapshot không bị ảnh hưởng. Ở đầu ra, caller được phép sửa bản sao nhận được nhưng không sửa dữ liệu bên trong snapshot. Việc trả bản sao **không bảo đảm caller không tự làm hỏng bản sao của chính họ**; nó chỉ bảo vệ trạng thái do mô-đun sở hữu.

Lưu ý: trạng thái nội bộ `#lines` vẫn là một mảng có thể sửa **bởi mã bên trong lớp**. Lớp đang cung cấp tính bất biến về mặt quan sát từ bên ngoài nhờ không công khai phương thức sửa và không rò rỉ tham chiếu. Nếu lập trình viên thêm một phương thức thay đổi `#lines`, cần cập nhật hợp đồng snapshot hoặc thay đổi cách cài đặt.

## 5. Sao chép nông khác sao chép sâu thế nào?

Một bản sao **nông** (*shallow copy*) tạo container mới nhưng giữ nguyên tham chiếu tới các đối tượng lồng bên trong. Một bản sao **sâu** (*deep copy*) tạo ra các đối tượng độc lập cho toàn bộ phần đồ thị dữ liệu cần bảo vệ. Tuy nhiên, không phải lúc nào cũng cần sao chép toàn bộ: mức sao chép cần thiết phụ thuộc cấu trúc và quyền sở hữu.

```ts
const original = {
  sku: "A",
  metadata: {
    tags: ["fragile"],
  },
};

const shallow = { ...original };
shallow.metadata.tags.push("priority");

console.log(original.metadata.tags);
// ["fragile", "priority"] — vẫn có chung metadata và tags
```

Đối với cấu trúc này, nếu mô-đun cần giữ snapshot độc lập, có thể sao chép có chủ đích:

```ts
type PackageRecord = {
  sku: string;
  metadata: {
    tags: string[];
    expiresAt: Date;
  };
};

function copyPackage(source: PackageRecord): PackageRecord {
  return {
    sku: source.sku,
    metadata: {
      tags: [...source.metadata.tags],
      expiresAt: new Date(source.metadata.expiresAt.getTime()),
    },
  };
}
```

Hàm này sao chép tất cả những phần **có thể sửa** trong cấu trúc hiện tại: đối tượng `metadata`, mảng `tags` và `Date`. Nếu sau này thêm `metadata.extra: { ... }`, hợp đồng sao chép phải được xem lại; sao chép có chủ đích không tự động theo kịp mọi thay đổi schema.

| Kỹ thuật | Tạo bản sao của gì? | Giới hạn tiêu biểu |
| --- | --- | --- |
| `[...array]`, `array.slice()` | Mảng ngoài cùng | Các phần tử là object vẫn chia sẻ tham chiếu |
| `{ ...object }` | Đối tượng ngoài cùng, trường ở mức đầu tiên | Object, Map, Set, Date, mảng lồng nhau có thể vẫn chung |
| `new Map(oldMap)`, `new Set(oldSet)` | Container Map/Set mới | Object trong key/value hoặc phần tử vẫn dùng chung |
| Sao chép từng nhánh theo schema | Những trường có thể sửa mà mô-đun cần sở hữu | Phải duy trì khi schema thay đổi |
| `structuredClone(value)` | Nhiều dạng dữ liệu có thể *structured clone*, gồm mảng, object, Map, Set, Date | Không phải mọi giá trị đều clone được; hành vi với prototype/class đặc biệt cần xem xét |
| Bất biến sâu hoặc chuyển quyền sở hữu | Có thể không cần bản sao cho mỗi lần đọc | Phải thực sự bảo đảm không còn đường ghi khác |

**Không xem `JSON.parse(JSON.stringify(value))` là hàm sao chép sâu tổng quát.** Nó có thể làm mất `undefined`, thay đổi cách biểu diễn `Date`, biến các giá trị số đặc biệt thành `null`, loại dữ liệu không biểu diễn được bằng JSON và thất bại khi có tham chiếu vòng. `structuredClone` phù hợp với nhiều kiểu dữ liệu hơn nhưng vẫn không thay thế quyết định về miền dữ liệu, kiểu lớp và quyền sở hữu.

Đối tượng `Date` cho thấy rủi ro khác: `Object.freeze(new Date(...))` không biến các thao tác nội bộ như `setTime()` thành bất biến. Muốn bảo vệ một thời điểm, có thể lưu **timestamp nguyên thủy** hoặc sao chép `Date` khi nhận/trả.

## 6. Khi đã bất biến thật sự, không nhất thiết phải copy-out

Một chiến lược khác là **sao chép khi nhận** rồi đóng băng toàn bộ phần đồ thị mà caller có thể truy cập. Với các bản ghi chỉ chứa giá trị nguyên thủy, có thể làm điều này một cách rõ ràng:

```ts
type ImmutableLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type FrozenOrder = Readonly<{
  id: string;
  lines: readonly ImmutableLine[];
}>;

function makeFrozenOrder(
  id: string,
  source: readonly ImmutableLine[]
): FrozenOrder {
  // Giả định id và các dòng đã qua bước kiểm tra hợp đồng.
  const lines = Object.freeze(
    source.map((line) =>
      Object.freeze({ sku: line.sku, quantity: line.quantity })
    )
  );
  return Object.freeze({ id, lines });
}

const source = [{ sku: "A", quantity: 2 }];
const frozen = makeFrozenOrder("O-1", source);
source[0].quantity = 99;

console.log(frozen.lines[0].quantity); // 2
```

`frozen` có đối tượng gốc, mảng `lines` và từng dòng đều được `Object.freeze`. Do lá chỉ là `string`/`number`, ta có thể trả tham chiếu tới `frozen.lines` mà không cần tạo bản sao mới mỗi lần đọc. **Đây là bất biến sâu đối với đúng cấu trúc được minh họa**, không phải bảo đảm tổng quát cho mọi loại object. Nếu thêm `metadata.tags` là mảng có thể sửa, phải bảo vệ tầng đó nữa.

Điều đáng nhớ:

- `readonly` trong TypeScript chủ yếu giúp phát hiện thao tác gán sai ở **thời điểm kiểm tra kiểu**; không chặn mã JavaScript hoặc giá trị bị ép kiểu tại runtime.
- `Object.freeze` mặc định chỉ đóng băng **bề mặt một object**; không đệ quy, không tự biến một Map/Set hoặc Date thành cấu trúc bất biến ở mức hoạt động nội bộ của chúng.
- Một cấu trúc bất biến được chia sẻ an toàn có thể **rẻ hơn nhiều** so với sao chép đầu ra ở mọi lần gọi, nhất là khi kết quả lớn và được nhiều phép biến đổi đọc.

Hai chiến lược đều đúng tùy hợp đồng: **copy-out** thuận tiện khi API muốn trao cho caller bản ghi có thể sửa; **trả tham chiếu bất biến** thuận tiện khi nhiều caller chỉ cần đọc một snapshot ổn định.

## 7. Ví dụ Java: bản sao không giống unmodifiable view

Trong Java, sự khác biệt giữa **view không cho sửa** và **bản sao độc lập** là một nguồn lỗi thường gặp:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

public class DefensiveCopyDemo {
    record Line(String sku, int quantity) {}

    public static void main(String[] args) {
        List<Line> input = new ArrayList<>();
        input.add(new Line("A", 2));

        List<Line> view = Collections.unmodifiableList(input);
        List<Line> snapshot = List.copyOf(input);

        input.add(new Line("B", 3));

        System.out.println(view.size());     // 2: view thấy thay đổi
        System.out.println(snapshot.size()); // 1: container độc lập
    }
}
```

`Collections.unmodifiableList(input)` ngăn sửa thông qua **view**, nhưng nếu nơi khác còn giữ `input` thì dữ liệu đằng sau view vẫn đổi. `List.copyOf(input)` trả một danh sách không thể sửa và có nội dung phần tử tại thời điểm gọi; một hiện thực có thể tái sử dụng danh sách đầu vào đã bất biến mà không cần cấp phát lại, nhưng vẫn giữ ngữ nghĩa snapshot của container.

Trong ví dụ trên, `Line` là `record` chứa `String` và `int`, nên phần tử có giá trị ổn định. Nếu phần tử có trường là `List`, `Date` hoặc một object có setter, **`List.copyOf` không sao chép sâu từng phần tử**. Phải tạo bản ghi bất biến đúng nghĩa hoặc sao chép các phần lồng bên trong theo hợp đồng.

Đây cũng là lý do một API Java trả `List.copyOf` có thể không cần copy-out thêm lần nữa nếu toàn bộ phần tử an toàn để chia sẻ; trong khi một API trả `List<MutableObject>` cần cân nhắc bảo vệ cả chính các phần tử đó.

## 8. Thiết kế ranh giới với dữ liệu chưa tin cậy và I/O

Sao chép không đồng nghĩa với **xác thực**. Nếu client gửi `quantity: "abc"`, sao chép object chỉ tạo một object khác vẫn có giá trị sai. Ở biên, nên có bước giải mã và kiểm tra trước hoặc trong quá trình tạo snapshot, rồi chỉ chuyển giá trị đã đạt hợp đồng cho các phép biến đổi miền.

```mermaid
flowchart LR
    A["Payload ngoài hệ thống<br/>unknown"] --> B["Giải mã + kiểm tra"]
    B -->|Hợp lệ| C["Tạo snapshot / copy-in"]
    B -->|Không hợp lệ| X["Lỗi có cấu trúc"]
    C --> D["Phép biến đổi thuần"]
    D --> E["Kết quả bất biến<br/>hoặc copy-out"]
    E --> F["Điều phối I/O"]
```

Thứ tự thực tế có thể tích hợp kiểm tra và sao chép thành một lần duyệt như constructor ở mục 4. Khi có rủi ro dữ liệu đầu vào bị thay đổi **trong lúc** xác thực và sao chép (ví dụ buffer dùng chung giữa các luồng), cần bảo đảm một snapshot nhất quán bằng khóa, kiểm soát phiên bản, giao dịch hoặc cơ chế chuyển quyền sở hữu. Việc chỉ gọi một hàm copy không tự tạo ra một giao dịch nhất quán đối với nguồn bị ghi đồng thời.

Ngoài ra, **copy-out bảo vệ trạng thái trong bộ nhớ**, không tự bảo vệ trạng thái được lưu. Nếu hai yêu cầu cùng thay đổi một đơn hàng trong cơ sở dữ liệu, ứng dụng vẫn cần kiểm soát tranh chấp và quy tắc giao dịch. Ranh giới sở hữu dữ liệu và ranh giới giao dịch là hai vấn đề liên quan nhưng khác nhau.

## 9. Kiểm thử hợp đồng sao chép bảo vệ

Kiểm thử chỉ gọi phương thức đọc một lần thường bỏ sót lỗi aliasing. Cần cố ý **sửa dữ liệu tại những nơi có thể rò rỉ tham chiếu**, rồi kiểm tra snapshot vẫn ổn định.

| Tình huống | Kiểm tra cần có |
| --- | --- |
| Sửa phần tử ở mảng đầu vào sau constructor | Dữ liệu nội bộ vẫn giữ giá trị lúc tạo |
| `push` hoặc `splice` mảng đầu vào | Số dòng trong snapshot không đổi |
| Sửa một dòng trong kết quả `getLines()` | Lần gọi tiếp theo trả dữ liệu cũ, không thay đổi |
| `push` vào kết quả `getLines()` | Số phần tử của snapshot không đổi |
| Đầu vào có mảng/object/Date lồng nhau | Phép sao chép bảo vệ đầy đủ nhánh có thể sửa theo hợp đồng |
| Dùng `Collections.unmodifiableList` trên danh sách gốc còn có thể sửa | Test xác nhận view phản ánh thay đổi của danh sách gốc |
| Dùng dữ liệu đã thật sự bất biến để chia sẻ | Không có đường cập nhật hợp lệ nào làm thay đổi kết quả cho các consumer |
| Dữ liệu sai trước khi sao chép | Bị từ chối hoặc chuẩn hóa theo đúng chính sách đã công bố |

Một phép thử ngắn cho ví dụ TypeScript:

```ts
const outside: Line[] = [{ sku: "A", quantity: 2 }];
const order = new OrderSnapshot(outside);

outside[0].quantity = 9;
outside.push({ sku: "B", quantity: 1 });

const received = order.getLines();
received[0].quantity = 8;
received.push({ sku: "C", quantity: 1 });

console.assert(order.totalQuantity() === 2);
console.assert(order.getLines().length === 1);
console.assert(order.getLines()[0].quantity === 2);
```

Với cấu trúc lồng nhau, nên kiểm thử riêng từng tầng; một test chỉ so sánh `source !== copy` là **chưa đủ** vì các object con vẫn có thể chung tham chiếu. Kiểm thử thêm tính chất: sau khi tạo snapshot thành công, mọi phép sửa hợp lệ ở dữ liệu caller sở hữu đều không làm thay đổi kết quả đọc từ snapshot.

## 10. Hiệu năng: sao chép có chi phí, chia sẻ cần hợp đồng

Sao chép bảo vệ đổi chi phí CPU và bộ nhớ lấy khả năng kiểm soát trạng thái. Với một mảng có `n` phần tử, sao chép toàn bộ thường có chi phí **O(n)** theo số phần tử được sao chép và cần thêm vùng nhớ tương ứng. Sao chép nhiều tầng có thể tốn hơn tùy số object và cạnh trong đồ thị dữ liệu. Nếu `getLines()` luôn copy-out một mảng lớn rồi caller chỉ đọc một trường, rất nhiều cấp phát là không cần thiết.

| Chiến lược | Lợi ích | Điều kiện, đánh đổi |
| --- | --- | --- |
| Copy-in một lần, copy-out theo nhu cầu | Dễ bảo vệ trạng thái nội bộ khi caller cần dữ liệu có thể sửa | Mỗi lần trả về dữ liệu lớn đều tốn thời gian/cấp phát |
| Copy-in rồi chia sẻ snapshot bất biến | Đọc nhiều lần gần như không cần sao chép | Phải bảo đảm **mọi** nhánh có thể truy cập đều bất biến |
| Copy-on-write / cấu trúc dữ liệu bền vững | Chia sẻ phần không đổi giữa nhiều phiên bản | Tăng độ phức tạp và có overhead theo cấu trúc |
| Chuyển quyền sở hữu (*ownership transfer*) | Có thể tránh sao chép buffer lớn | Nơi gửi phải mất quyền ghi/sử dụng theo hợp đồng của cơ chế chuyển |
| Trả một view chỉ đọc với vòng đời giới hạn | Tránh copy cho đường đọc nóng | Nguồn không được sửa khi view đang được dùng, hoặc cần cơ chế đồng bộ |

**Ví dụ quan trọng với TypedArray:** `subarray` trả view dùng chung bộ đệm, còn `slice` tạo bản sao các phần tử:

```ts
const quantities = new Int32Array([2, 3, 4]);
const sharedView = quantities.subarray(0, 2);
sharedView[0] = 99;
console.log(quantities[0]); // 99: cùng buffer

const independent = quantities.slice(0, 2);
independent[0] = 7;
console.log(quantities[0]); // vẫn là 99
```

Đối với bộ đệm gửi giữa các worker hoặc tiến trình, một số API cho phép **transfer** `ArrayBuffer` thay vì copy; sau transfer, buffer nguồn bị tách (*detached*) theo ngữ nghĩa của API đó. Trường hợp dùng `SharedArrayBuffer` lại là **chia sẻ bộ nhớ thật sự** và đòi hỏi đồng bộ phù hợp. Không thể xem cả hai cơ chế là bảo đảm bất biến như nhau.

Trong xử lý dữ liệu lớn, cách bố trí bộ nhớ và tính cục bộ có thể quan trọng hơn bản sao ở cấp đối tượng:

- **AoS/SoA:** một mảng đối tượng `[{sku, quantity}, ...]` thuận tiện cho logic miền; mảng số lượng liên tiếp có thể thuận lợi khi quét và tính theo lô. Chuyển từ AoS sang SoA chính nó cũng có chi phí sao chép/chuyển dạng.
- **ECS:** các thành phần thường được lưu theo nhóm để hệ thống duyệt nhanh; nếu mỗi hệ thống tạo bản sao toàn bộ component ở mọi bước, lợi ích về tính cục bộ có thể bị mất. Cần xác định hệ nào sở hữu quyền ghi và khi nào dữ liệu ổn định để đọc.
- **SIMD:** các phép toán cùng loại trên dữ liệu số liên tiếp có khả năng vector hóa; clone nhiều object trước mỗi phép toán không tự cải thiện SIMD.
- **Đo đạc:** đo độ trễ p95/p99, throughput, số byte cấp phát, GC, dung lượng bộ đệm và thời gian copy dưới tải đại diện trước khi thay đổi hợp đồng.

Mục tiêu không phải `copy everywhere` mà là **sao chép tại ranh giới cần thiết**, rồi cho phép chia sẻ an toàn hoặc xử lý tại chỗ trong một vùng quyền sở hữu được kiểm soát. Nếu thuật toán dùng trạng thái biến đổi cục bộ trong một batch, điều đó vẫn phù hợp với tư duy hướng dữ liệu khi quyền sở hữu và bất biến đầu vào/đầu ra được xác định rõ.

## 11. Sai lầm thường gặp

1. **Copy mảng nhưng không copy phần tử:** `[...lines]` chỉ bảo vệ thao tác thêm/xóa mảng; caller vẫn sửa được `lines[0].quantity` nếu phần tử chung.
2. **Nghĩ `readonly` hoặc `private` là bản sao:** chúng không tự tạo dữ liệu mới. Khi object được chia sẻ, thay đổi qua một alias có thể nhìn thấy từ alias khác.
3. **Đóng băng object gốc nhưng quên nhánh lồng:** `Object.freeze(order)` không làm mảng `order.lines` hay Map/Date bên trong trở nên bất biến theo nghĩa mong muốn.
4. **Dùng view không sửa được như snapshot:** một view có thể phản ánh việc nguồn bị sửa từ đường khác. Cần phân biệt quyền ghi qua view và độc lập về dữ liệu.
5. **Deep clone vô điều kiện:** có thể tăng chi phí GC và băng thông bộ nhớ, đồng thời phá các quan hệ tham chiếu hoặc ngữ nghĩa đặc thù của kiểu. Chỉ clone những phần cần thiết theo hợp đồng.
6. **Sao chép dữ liệu không hợp lệ rồi coi là an toàn:** copy bảo vệ quyền sở hữu; kiểm tra hình dạng, miền giá trị và quy tắc nghiệp vụ vẫn là các trách nhiệm riêng.
7. **Bỏ qua thời điểm tạo snapshot:** nếu nguồn có thể thay đổi trong lúc sao chép, kết quả không nhất thiết phản ánh một thời điểm nhất quán.
8. **Sao chép lại ở mỗi bước xử lý:** khi một snapshot đã bất biến, nhiều phép biến đổi đọc có thể cùng sử dụng nó; không cần thêm bản sao chỉ để thể hiện ý định thuần hàm.

## 12. Bài tập vận dụng

Một dịch vụ phân tích cảm biến nhận mảng điểm đo `{ timestampMs, temperatureC, tags }`. Bộ nhận dữ liệu có thể tiếp tục cập nhật hoặc tái sử dụng mảng sau khi gọi hàm. Dịch vụ cần giữ một snapshot cho báo cáo và cung cấp kết quả cho giao diện người dùng.

**Yêu cầu:**

1. Mô tả hợp đồng sở hữu ở **đầu vào** và **đầu ra**. Người gọi được phép sửa những gì sau khi trả dữ liệu cho dịch vụ?
2. Viết `createSensorSnapshot(input)` sao chép mảng và các phần tử cần thiết. Chú ý `tags: string[]` là cấu trúc lồng nhau có thể sửa; nêu quy tắc kiểm tra `timestampMs` và `temperatureC`.
3. Viết hai API đọc: một API trả bản sao có thể sửa để UI dùng tạm và một API trả cấu trúc bất biến. So sánh hợp đồng và chi phí của chúng.
4. Tạo test sửa `input[0].tags`, sửa giá trị trong kết quả trả về và xác minh snapshot giữ nguyên.
5. Với 500.000 điểm đo mỗi đợt, đề xuất cách đo số byte cấp phát và thời gian xử lý trước khi chuyển dữ liệu số thành mảng cột để tận dụng cache, batch hoặc SIMD.

**Tự kiểm tra:** một snapshot được bảo vệ khi **không còn đường ghi ngoài ý muốn nào** có thể làm thay đổi dữ liệu mà nó sở hữu. Bản sao nông chỉ đủ nếu các phần bên trong đã bất biến hoặc không còn alias nguy hiểm. Bản sao sâu không nhất thiết phải là chiến lược mặc định khi có cách thiết lập quyền sở hữu hoặc chia sẻ bất biến rõ ràng.

**Ghi nhớ:** sao chép bảo vệ là công cụ thiết kế **ranh giới sở hữu dữ liệu**. Copy-in ngăn caller thay đổi dữ liệu đã nhận; copy-out ngăn caller thay đổi trạng thái nội bộ thông qua kết quả. Hãy xác định mức sao chép từ hợp đồng và cấu trúc dữ liệu thực tế, giữ phép biến đổi dễ kiểm thử, rồi đo hiệu năng trước khi tối ưu cách bố trí bộ nhớ và số lần cấp phát.
