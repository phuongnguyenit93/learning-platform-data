# Sao chép khi ghi và cập nhật theo lô

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **sao chép khi ghi** (*copy-on-write*, COW), cách nó giữ nguyên phiên bản dữ liệu đang được đọc và mối liên hệ với **tính bất biến** (*immutability*).
2. Phân biệt **sao chép nông**, **sao chép sâu**, **chia sẻ cấu trúc** (*structural sharing*) và **cấu trúc dữ liệu bền vững** (*persistent data structure*).
3. Nhận biết chi phí của việc tạo bản sao sau **mỗi thao tác nhỏ**, rồi tổ chức **cập nhật theo lô** (*batch update*) để chỉ tạo phiên bản công khai khi hoàn tất một nhóm thay đổi.
4. Viết TypeScript biểu diễn trạng thái, thao tác và lỗi bằng dữ liệu; thực hiện lô thay đổi có thứ tự, trả **kết quả mới hoặc lỗi**, không sửa snapshot đầu vào.
5. Phân biệt tính nguyên tử của phép tính trong bộ nhớ với **giao dịch lưu trữ, kiểm soát đồng thời và idempotency**.
6. Cân nhắc đánh đổi giữa khả năng đọc hiểu và chi phí cấp phát/copy, đồng thời biết khi nào mutation có kiểm soát, bố trí bộ nhớ theo cột, xử lý theo lô hoặc SIMD phù hợp.

## 1. Vấn đề: làm sao cập nhật dữ liệu mà vẫn tin được phiên bản cũ?

Giả sử giao diện quản lý đơn hàng đang hiển thị giỏ hàng. Cùng một lúc, các thành phần khác muốn đọc tổng tiền, xem lịch sử chỉnh sửa hoặc tạo bản ghi để kiểm thử. Nếu một hàm cập nhật số lượng bằng cách sửa trực tiếp bản ghi dùng chung, những thành phần giữ tham chiếu tới giỏ cũng có thể nhìn thấy giá trị mới **mà không biết ai đã sửa**.

```typescript
type MutableLine = { sku: string; quantity: number };

const cart = {
  lines: [{ sku: "BOOK", quantity: 1 }]
};

const snapshotForUi = cart; // Cùng tham chiếu, chưa có snapshot độc lập.

cart.lines[0].quantity = 5;

console.log(snapshotForUi.lines[0].quantity); // 5
```

Biến `snapshotForUi` có tên là “snapshot” nhưng thực chất vẫn trỏ tới đúng đối tượng `cart`. Nếu nhiều nơi chia sẻ tham chiếu, lỗi phụ thuộc thứ tự cập nhật rất khó tìm.

Một lựa chọn là **tạo trạng thái mới khi có thay đổi**, đồng thời giữ nguyên trạng thái cũ:

```typescript
const original = {
  lines: [{ sku: "BOOK", quantity: 1 }]
};

const updated = {
  ...original,
  lines: original.lines.map(line =>
    line.sku === "BOOK"
      ? { ...line, quantity: 5 }
      : line
  )
};

console.log(original.lines[0].quantity); // 1
console.log(updated.lines[0].quantity);  // 5
```

Trong ví dụ thứ hai, ta thay thế đối tượng dòng hàng thay đổi bằng một đối tượng mới; các dòng không thay đổi có thể chia sẻ tham chiếu **nếu không bị ai khác sửa trực tiếp**. Trạng thái cũ vẫn có thể dùng để so sánh, hoàn tác hoặc tính lại kết quả.

Đây là hướng tiếp cận thường gặp trong **Data-Oriented Programming (DOP)**: dữ liệu được biểu diễn bằng hợp đồng rõ ràng, phép xử lý nhận dữ liệu đầu vào và trả dữ liệu đầu ra, còn trạng thái biến đổi được giới hạn tại những nơi dễ quan sát.

> Mục tiêu không phải “cấm mọi phép gán”. Mục tiêu là **trạng thái được công bố cho người đọc không bị thay đổi ngoài ý muốn**, trong khi hệ thống vẫn có thể dùng những phép cập nhật có kiểm soát để tiết kiệm chi phí.

## 2. Sao chép khi ghi (copy-on-write) hoạt động như thế nào?

**Copy-on-write (COW)** là kỹ thuật **trì hoãn việc tạo bản sao cho đến khi có thao tác ghi có khả năng làm thay đổi dữ liệu đang chia sẻ**. Nhiều người đọc có thể dùng cùng dữ liệu gốc; khi một nhánh muốn sửa, nó tạo vùng dữ liệu hoặc cấu trúc cần thiết cho bản mới rồi ghi vào đó.

Một mô hình logic:

```mermaid
flowchart TD
    O["Snapshot S0<br/>các bản ghi đã xuất bản"] --> R1["Reader A"]
    O --> R2["Reader B"]
    O --> W["Yêu cầu ghi"]
    W --> C["Tạo bản sao phần cần thay đổi"]
    C --> M["Sửa trên bản sao / draft"]
    M --> N["Xuất bản snapshot S1"]
    O -.-> K["S0 vẫn dùng được"]
    N --> R3["Reader C"]
```

Về bản chất:

- **Đọc:** không đòi hỏi tạo một bản sao độc lập cho từng lần đọc.
- **Ghi:** tạo bản mới cho phần bị thay đổi, bảo đảm người đang dùng phiên bản cũ không nhìn thấy thay đổi ngoài ý muốn.
- **Công bố:** chỉ đưa bản mới tới nơi chia sẻ khi phép cập nhật đã đạt hợp đồng.
- **Vòng đời:** vùng dữ liệu cũ có thể được giữ nếu vẫn có người đọc tham chiếu tới nó; khi không còn tham chiếu, bộ quản lý bộ nhớ có thể giải phóng tùy runtime.

Một thao tác có thể bắt đầu bằng một đối tượng mới ngay khi ghi, hoặc một cấu trúc dữ liệu/pipeline có thể tự trì hoãn việc copy. **COW là một họ kỹ thuật**, không nhất thiết là tên của một API trong ngôn ngữ.

### 2.1. Những thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa | Khác biệt cần nhớ |
|---|---|---|
| **Immutability** | Giá trị đã công bố không thay đổi theo hợp đồng | Là đặc tính/hướng thiết kế; không chỉ định cách cài đặt |
| **Copy-on-write** | Chia sẻ dữ liệu khi đọc; copy khi một nhánh cần ghi | Là chiến lược thực thi giúp giữ phiên bản cũ |
| **Shallow copy** | Sao chép container ngoài cùng, giữ tham chiếu đến phần tử lồng bên trong | Phần lồng nhau vẫn có thể bị sửa qua alias |
| **Deep copy** | Tạo bản sao cho toàn bộ vùng dữ liệu lồng nhau cần độc lập | Có thể tốn thời gian/bộ nhớ; không phải lúc nào đúng với tài nguyên đặc biệt |
| **Structural sharing** | Snapshot mới tái sử dụng các phần không đổi của snapshot cũ | Có thể giảm lượng dữ liệu cần copy |
| **Persistent data structure** | Cấu trúc vẫn cho truy cập phiên bản cũ sau khi cập nhật | Thường dùng structural sharing; “persistent” ở đây không có nghĩa phải lưu xuống đĩa |
| **Batch update** | Gom nhiều thao tác thành một đợt xử lý theo hợp đồng | Có thể dùng cùng COW nhưng không đồng nghĩa với COW |

Trong hệ điều hành, COW cũng được dùng khi nhiều tiến trình chia sẻ trang bộ nhớ rồi chỉ sao chép trang bị ghi. Trong ứng dụng, COW có thể được áp dụng ở cấp đối tượng, mảng, nút cây hoặc buffer. Cùng ý tưởng nhưng **đơn vị sao chép và cơ chế đảm bảo khác nhau**.

### 2.2. COW không tự động làm dữ liệu “bất biến sâu”

Nếu snapshot mới tái sử dụng đối tượng con từ snapshot cũ, mọi nơi giữ tham chiếu tới đối tượng con vẫn phải tuân thủ hợp đồng không sửa nó. COW chỉ an toàn khi việc ghi đi qua con đường tạo bản sao hoặc cơ chế bảo vệ tương đương.

Ví dụ, một thư viện dùng proxy/draft có thể phát hiện cập nhật lồng nhau để copy đúng đường đi; còn với JavaScript thuần, toán tử spread `...` **không tự theo dõi việc sửa đối tượng con**.

## 3. Sao chép nông, sao chép sâu và chia sẻ cấu trúc

### 3.1. Lỗi thường gặp với shallow copy

```typescript
const before = {
  user: { name: "An", preferences: { theme: "light" } },
  tags: ["new"]
};

const after = { ...before };
after.user.preferences.theme = "dark";
after.tags.push("featured");

console.log(before.user.preferences.theme); // "dark"
console.log(before.tags); // ["new", "featured"]
```

`after` là object mới, nhưng `after.user === before.user` và `after.tags === before.tags`. Các phép sửa vào phần lồng nhau đã tác động đến cả hai biến.

**Khắc phục:** copy mọi container trên **đường dẫn tới phần dữ liệu được sửa**, giữ nguyên các nhánh khác.

```typescript
type UserProfile = Readonly<{
  name: string;
  preferences: Readonly<{
    theme: "light" | "dark";
    locale: string;
  }>;
  tags: ReadonlyArray<string>;
}>;

const profile: UserProfile = {
  name: "An",
  preferences: { theme: "light", locale: "vi-VN" },
  tags: ["new"]
};

const darkProfile: UserProfile = {
  ...profile,
  preferences: {
    ...profile.preferences,
    theme: "dark"
  }
};

console.log(profile.preferences.theme);     // "light"
console.log(darkProfile.preferences.theme); // "dark"
console.log(profile.tags === darkProfile.tags); // true: nhánh không đổi được chia sẻ
```

Nếu tiếp tục sửa một phần tử của `tags` qua một alias mutable, cả hai phiên bản có thể chịu tác động. Vì vậy **structural sharing cần đi cùng quy tắc không mutate dữ liệu đã công bố**.

### 3.2. Có cần deep clone toàn bộ không?

Không phải lúc nào cũng cần. Giả sử một trạng thái có 100.000 đơn hàng, ta chỉ đổi trạng thái của một đơn. Tạo deep clone toàn bộ lịch sử có thể tiêu tốn thời gian và bộ nhớ không cần thiết. Nếu các bản ghi cũ được giữ bất biến, bản mới có thể:

- Tạo một container mới cho tập đơn hàng.
- Tạo bản ghi mới chỉ cho đơn bị sửa.
- Tái sử dụng tham chiếu của 99.999 đơn không đổi.

Đó là **chia sẻ cấu trúc**. Với mảng phẳng, phần container thường vẫn phải sao chép toàn bộ danh sách tham chiếu. Với cấu trúc cây bền vững (*persistent tree/vector*), một cập nhật có thể chỉ cần tạo bản sao các nút trên đường dẫn từ gốc tới phần tử bị sửa; chi phí phụ thuộc cấu trúc và mức phân nhánh.

Không nên suy ra “structural sharing luôn O(1)”: nếu dùng `Array.map` trên \(N\) phần tử, bản mảng mới vẫn cần \(O(N)\) công việc ngay cả khi đa số phần tử giữ nguyên tham chiếu.

### 3.3. TypeScript Readonly và Object.freeze bảo vệ đến đâu?

- `Readonly<T>` và `ReadonlyArray<T>` là ràng buộc **ở mức kiểu khi biên dịch**, không tự bảo vệ dữ liệu ở runtime.
- `Object.freeze(obj)` thường chỉ đóng băng object được gọi **một cấp**; các object con vẫn cần được bảo vệ riêng nếu muốn deep freeze.
- Một tham chiếu mutable đã tồn tại trước đó hoặc dữ liệu đến từ mã JavaScript không có kiểm tra kiểu vẫn có thể phá vỡ kỳ vọng.
- Các kiểu có hành vi đặc biệt như `Map`, `Set` và typed array cần xem xét riêng: đóng băng một object wrapper không tự động làm mọi nội dung hay dữ liệu nền của nó bất biến.

Một hệ thống thực có thể kết hợp kiểu chỉ đọc, factory/validator ở biên, module sở hữu trạng thái và kiểm tra runtime nếu cần. **Tính bất biến là hợp đồng xuyên suốt toàn bộ đường ghi**.

## 4. Vì sao cập nhật liên tiếp có thể rất tốn kém?

Xét mảng chứa \(N\) dòng hàng. Mỗi thao tác đổi số lượng dùng `map` để tạo mảng mới:

```typescript
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

function setQuantity(
  lines: ReadonlyArray<Line>,
  sku: string,
  quantity: number
): ReadonlyArray<Line> {
  return lines.map(line =>
    line.sku === sku ? { ...line, quantity } : line
  );
}

const initialLines: ReadonlyArray<Line> = [
  { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 },
  { sku: "PEN", quantity: 2, unitPriceVnd: 5_000 }
];

const first = setQuantity(initialLines, "BOOK", 3);
const second = setQuantity(first, "PEN", 4);
```

Hai lời gọi tạo **hai mảng mới**. Nếu thực hiện \(K\) thao tác trên mảng \(N\) phần tử, cách này có thể duyệt và tạo container nhiều lần:

\[
T_{\text{repeated-copy}} = O(KN)
\]

Số lượng mảng tạm cũng có thể tăng theo số thao tác; bộ gom rác phải xử lý những cấu trúc không còn cần thiết. Giữ đủ \(K\) snapshot để hỗ trợ lịch sử cũng tiêu thụ thêm bộ nhớ. Nếu chỉ cần kết quả cuối, tạo \(K\) mảng trung gian thường là công việc dư.

**Ví dụ định lượng:** một mảng 50.000 dòng được cập nhật 100 lần bằng `map` phải xét khoảng \(50.000 \times 100 = 5.000.000\) vị trí trong các lượt quét, chưa kể công việc tạo object cho dòng đổi và overhead runtime. Đây là số lần duyệt lý thuyết theo mã, **không phải một benchmark tốc độ thực tế**.

### 4.1. Một cập nhật đơn lẻ và nhiều cập nhật khác nhau

Với một cập nhật, `map` một lần thường dễ đọc và đủ nhanh. Với hàng trăm cập nhật nhỏ, ta nên hỏi:

- Người dùng cần nhìn thấy **từng trạng thái trung gian** hay chỉ cần trạng thái cuối?
- Các thao tác có thể được áp dụng **trong cùng một ranh giới giao dịch** không?
- Có thể dùng một **draft được sở hữu cục bộ** rồi xuất bản một lần không?
- Nếu tác động không hợp lệ ở giữa lô, cần **hủy cả lô** hay xử lý từng thao tác?
- Có cần giữ **thứ tự** thay đổi, nhất là “xóa rồi thêm lại” và “thêm rồi sửa” không?

Trả lời các câu hỏi này quyết định batching có đúng về mặt nghiệp vụ, chứ không chỉ nhanh hơn về mặt kỹ thuật.

## 5. Cập nhật theo lô: xử lý nhiều lệnh, công bố một snapshot

**Batch update** nhận một danh sách thao tác và xử lý chúng theo một hợp đồng xác định. Một thiết kế phổ biến:

```text
Snapshot cũ + [command 1, command 2, ..., command K]
                      |
                      v
        Kiểm tra và xử lý trên draft cục bộ
                      |
            +---------+---------+
            |                   |
         Có lỗi              Thành công
            |                   |
     Trả lỗi, bỏ draft    Tạo snapshot mới
            |                   |
  Snapshot cũ còn nguyên   Công bố một lần
```

Một công thức biểu diễn:

\[
\operatorname{applyBatch}(S,[c_1,\ldots,c_K])
  \rightarrow \operatorname{Result}(S',E)
\]

Một lô có thể chứa nhiều thay đổi nhưng **chỉ tạo một phiên bản trạng thái công khai**, nếu đó là hợp đồng nghiệp vụ được chọn.

### 5.1. Lợi ích có thể có

- **Giảm sao chép container:** tạo bản sao làm việc một lần thay vì một lần cho từng command.
- **Giảm cấp phát trung gian:** không cần tạo nhiều snapshot nếu không có bên tiêu thụ chúng.
- **Làm rõ tính nguyên tử về mặt kết quả hàm:** trả trạng thái cuối nếu mọi thao tác hợp lệ; nếu lỗi thì không trả trạng thái từng phần.
- **Dễ kiểm tra:** cùng snapshot và cùng dãy command cho cùng kết quả nếu không đọc trạng thái bên ngoài trong phép biến đổi.
- **Tối ưu truy cập:** có thể xây dựng index dùng chung, duyệt dữ liệu theo lô hoặc sắp xếp công việc khi thứ tự không ảnh hưởng ngữ nghĩa.

### 5.2. Những điều batching không tự bảo đảm

- Không tự tạo **giao dịch database**; bước lưu phải có cơ chế riêng.
- Không tự giải quyết các service ngoài như thanh toán, gửi email, đặt giữ kho.
- Không bảo đảm tốc độ tốt hơn nếu lô rất nhỏ hoặc index/cache cục bộ tạo thêm chi phí.
- Không tự cho phép đổi thứ tự command; nhiều thao tác có phụ thuộc thứ tự.
- Không nên chờ gom lô vô hạn với API cần phản hồi nhanh: thời gian chờ gom lô cũng là latency.

**Một batch trong bộ nhớ** và **một batch ghi xuống database** có thể là hai lớp khác nhau. Cần xác định ranh giới rõ ràng trước khi kết luận “all-or-nothing”.

## 6. Ví dụ TypeScript hoàn chỉnh: copy-on-write cho lô thay đổi giỏ hàng

Ta xây dựng một giỏ hàng chứa các dòng sản phẩm. Lô thao tác hỗ trợ **thêm**, **đặt lại số lượng**, **xóa**. Các thao tác được áp dụng **theo thứ tự đầu vào**; lỗi ở bất kỳ bước nào khiến hàm trả lỗi và không công bố trạng thái mới.

### 6.1. Hợp đồng dữ liệu và kết quả

```typescript
type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Cart = Readonly<{
  id: string;
  version: number;
  lines: ReadonlyArray<CartLine>;
}>;

type CartCommand =
  | Readonly<{
      type: "add_item";
      line: CartLine;
    }>
  | Readonly<{
      type: "set_quantity";
      sku: string;
      quantity: number;
    }>
  | Readonly<{
      type: "remove_item";
      sku: string;
    }>;

type BatchErrorCode =
  | "INVALID_CART"
  | "INVALID_COMMAND"
  | "DUPLICATE_SKU"
  | "ITEM_NOT_FOUND";

type BatchError = Readonly<{
  code: BatchErrorCode;
  commandIndex: number | null;
  message: string;
}>;

type Result<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: BatchError }>;

function fail(
  code: BatchErrorCode,
  commandIndex: number | null,
  message: string
): Result<never> {
  return {
    ok: false,
    error: { code, commandIndex, message }
  };
}

function isValidSku(sku: unknown): sku is string {
  return typeof sku === "string" && sku.trim().length > 0;
}

function isPositiveInteger(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) && value > 0;
}

function isValidLine(line: CartLine): boolean {
  return isValidSku(line.sku) &&
    isPositiveInteger(line.quantity) &&
    Number.isSafeInteger(line.unitPriceVnd) &&
    line.unitPriceVnd >= 0;
}

function assertNever(value: never): never {
  throw new Error("Loại command chưa được xử lý");
}
```

Trong ví dụ, đơn giá là **số nguyên theo đơn vị VND** và được lấy từ nguồn tin cậy ở tầng ứng dụng. Hàm xử lý lô **không gọi catalog để xác minh giá**, nên API thực phải kiểm tra quyền và giá trước khi tạo `CartCommand`. Kiểu TypeScript không bảo vệ dữ liệu JSON ở runtime; payload bên ngoài vẫn cần parser/validator.

### 6.2. Tạo bản sao làm việc khi có thay đổi đầu tiên

```typescript
function applyCartBatch(
  cart: Cart,
  commands: ReadonlyArray<CartCommand>
): Result<Cart> {
  // Kiểm tra điều kiện đầu vào đã khôi phục từ kho dữ liệu.
  if (!isValidSku(cart.id) ||
      !Number.isSafeInteger(cart.version) ||
      cart.version < 0 ||
      cart.version >= Number.MAX_SAFE_INTEGER ||
      !Array.isArray(cart.lines)) {
    return fail("INVALID_CART", null, "Giỏ có cấu trúc không hợp lệ");
  }

  const base = new Map<string, CartLine>();
  for (const line of cart.lines) {
    if (!isValidLine(line) || base.has(line.sku)) {
      return fail(
        "INVALID_CART",
        null,
        "Dòng hàng không hợp lệ hoặc trùng SKU"
      );
    }
    base.set(line.sku, line);
  }

  // Draft chưa tồn tại: các lệnh chỉ đọc có thể dùng base.
  // Việc tạo draft chỉ diễn ra ở lần thay đổi có hiệu lực đầu tiên.
  const state: { draft?: Map<string, CartLine> } = {};

  const view = (): ReadonlyMap<string, CartLine> =>
    state.draft ?? base;

  const writable = (): Map<string, CartLine> => {
    if (state.draft === undefined) {
      state.draft = new Map(base);
    }
    return state.draft;
  };

  for (let i = 0; i < commands.length; i++) {
    const command = commands[i];

    switch (command.type) {
      case "add_item": {
        if (!isValidLine(command.line)) {
          return fail(
            "INVALID_COMMAND", i, "Dòng thêm vào không hợp lệ"
          );
        }
        if (view().has(command.line.sku)) {
          return fail(
            "DUPLICATE_SKU", i, "Sản phẩm đã có trong giỏ"
          );
        }
        writable().set(command.line.sku, { ...command.line });
        break;
      }

      case "set_quantity": {
        if (!isValidSku(command.sku) ||
            !isPositiveInteger(command.quantity)) {
          return fail(
            "INVALID_COMMAND", i, "SKU hoặc số lượng không hợp lệ"
          );
        }

        const current = view().get(command.sku);
        if (current === undefined) {
          return fail(
            "ITEM_NOT_FOUND", i, "Không có SKU để cập nhật"
          );
        }

        if (current.quantity !== command.quantity) {
          writable().set(command.sku, {
            ...current,
            quantity: command.quantity
          });
        }
        break;
      }

      case "remove_item": {
        if (!isValidSku(command.sku)) {
          return fail(
            "INVALID_COMMAND", i, "SKU không hợp lệ"
          );
        }
        if (!view().has(command.sku)) {
          return fail(
            "ITEM_NOT_FOUND", i, "Không có SKU để xóa"
          );
        }
        writable().delete(command.sku);
        break;
      }

      default:
        return assertNever(command);
    }
  }

  // Lô rỗng hoặc chỉ đặt lại đúng số lượng hiện có.
  if (state.draft === undefined) {
    return { ok: true, value: cart };
  }

  return {
    ok: true,
    value: {
      ...cart,
      version: cart.version + 1,
      lines: Array.from(state.draft.values())
    }
  };
}
```

**Những điểm mấu chốt trong cách triển khai:**

1. **Snapshot đầu vào không bị sửa.** `base` là index cục bộ; chỉ `draft` mới nhận các thao tác `set` hoặc `delete`.
2. **Copy khi ghi:** `new Map(base)` chỉ chạy ở **lần thay đổi thực sự đầu tiên**. Nhiều lệnh tiếp theo chỉnh cùng draft.
3. **Chia sẻ các dòng không đổi:** bản ghi `CartLine` cũ được giữ tham chiếu; chỉ dòng thay đổi số lượng hoặc dòng mới cần object mới.
4. **Một phiên bản mới cho cả lô:** nếu có thay đổi hợp lệ, `version` tăng 1, không tăng theo số command.
5. **Lỗi không làm hỏng snapshot cũ:** nếu command thứ 5 thất bại, draft đang xây dựng bị bỏ; hàm không trả trạng thái từng phần. Bất kỳ I/O nào phải nằm **ngoài** phép xử lý này.
6. **Không thay đổi nếu không có thao tác có hiệu lực:** hàm trả lại chính `cart` khi không cần tạo snapshot mới; điều đó có thể giúp các nơi dùng so sánh tham chiếu.
7. **Thứ tự lệnh có nghĩa:** `Map` giữ thứ tự chèn. Xóa rồi thêm lại SKU sẽ đưa SKU đó về cuối; đặt lại số lượng không đổi thứ tự.

Để bài học tập trung vào batching, ta quy ước các command đã có hình dạng hợp lệ và được xác thực ở ranh giới API. Trong JavaScript thuần, giá trị `null` hoặc kiểu command lạ có thể gây exception nếu lọt qua bước kiểm tra; ứng dụng thực cần parser nhận `unknown` trước khi gọi hàm. `Map` và `state.draft` ở đây hoàn toàn cục bộ, không bị công bố ra bên ngoài.

### 6.3. Chạy thử một lô nhiều thao tác

```typescript
const original: Cart = {
  id: "CART-21",
  version: 7,
  lines: [
    { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 },
    { sku: "PEN", quantity: 3, unitPriceVnd: 5_000 },
    { sku: "ERASER", quantity: 1, unitPriceVnd: 2_000 }
  ]
};

const commands: ReadonlyArray<CartCommand> = [
  { type: "set_quantity", sku: "BOOK", quantity: 2 },
  { type: "remove_item", sku: "PEN" },
  {
    type: "add_item",
    line: { sku: "BAG", quantity: 1, unitPriceVnd: 90_000 }
  }
];

const result = applyCartBatch(original, commands);

if (result.ok) {
  console.log(result.value.version); // 8
  console.log(result.value.lines.map(line => line.sku));
  // ["BOOK", "ERASER", "BAG"]

  console.log(original.version); // 7
  console.log(original.lines.length); // 3
  console.log(original.lines[0].quantity); // 1

  // ERASER không bị sửa: cùng tham chiếu giữa hai phiên bản.
  console.log(result.value.lines[1] === original.lines[2]); // true
}
```

Sử dụng nhiều lệnh chỉ tạo ra **một giỏ công khai mới**. Bản ghi không thay đổi có thể được dùng chung an toàn nếu tất cả thành phần tuân thủ quy tắc không sửa snapshot đã công bố.

### 6.4. Gặp lỗi ở cuối lô có nghĩa gì?

```typescript
const invalidBatch: ReadonlyArray<CartCommand> = [
  { type: "set_quantity", sku: "BOOK", quantity: 4 },
  { type: "remove_item", sku: "NOT-EXIST" }
];

const failed = applyCartBatch(original, invalidBatch);

if (!failed.ok) {
  console.log(failed.error.code);         // "ITEM_NOT_FOUND"
  console.log(failed.error.commandIndex); // 1
}

console.log(original.lines[0].quantity); // 1
console.log(original.version);           // 7
```

Mặc dù command đầu tiên đã thay đổi **draft tạm**, hàm không trả snapshot giữa chừng. Hệ thống lưu trữ cũng **không được ghi draft trước khi kiểm tra toàn bộ lô** nếu đã hứa giao dịch all-or-nothing.

**Giới hạn cần biết:** hàm trên tăng phiên bản một lần nếu **đã có lệnh làm thay đổi draft**, kể cả một chuỗi như “đổi số lượng sang 4 rồi đổi lại 1” khiến kết quả giá trị cuối giống ban đầu. Nếu muốn nhận diện **no-op theo trạng thái cuối** để tránh tăng version, cần so sánh kết quả cuối với snapshot gốc hoặc dùng cơ chế nhận diện thay đổi phù hợp và cân nhắc chi phí của nó.

## 7. Phân tích độ phức tạp và chi phí bộ nhớ

Giả sử \(N\) là số dòng hàng ban đầu, \(K\) là số command.

| Cách làm | Công việc điển hình | Bộ nhớ tạm | Ý nghĩa |
|---|---|---|---|
| Gọi `map` để copy mảng sau mỗi lệnh | \(O(NK)\) nếu mỗi lệnh quét toàn bộ mảng | Nhiều mảng kích thước \(N\), tùy thời gian sống | Dễ viết, phù hợp vài thao tác |
| Dùng `Map` cục bộ cho một batch | Kỳ vọng \(O(N+K)\) với tra cứu băm trung bình \(O(1)\) | `base`, `draft` và mảng kết quả kích thước \(O(N)\) | Phù hợp nhiều lệnh trên một snapshot |
| Persistent tree/vector | Tùy cấu trúc, thường cập nhật theo độ sâu, ví dụ \(O(\log N)\) | Copy những nút trên đường dẫn | Giữ nhiều phiên bản với structural sharing |
| Sửa tại chỗ một mảng được sở hữu riêng | Có thể tránh copy container | Ít bản sao, cần bảo vệ sở hữu và vòng đời | Phù hợp vùng xử lý nội bộ được cô lập |

Bảng là phân tích tổng quát. Ví dụ `applyCartBatch` còn kiểm tra \(N\) dòng khi xây index, copy `Map` ở lần ghi đầu tiên và tạo mảng kết quả khi kết thúc. Do đó nó **không tránh hoàn toàn chi phí \(O(N)\)**; nó giảm việc lặp lại chi phí đó cho mỗi command.

Với \(N = 50.000\), \(K = 100\):

- Cách `map` lặp có thể duyệt khoảng 5.000.000 vị trí.
- Cách lập index rồi tạo bản mới theo batch có vài lượt công việc tuyến tính trên 50.000 phần tử, cộng khoảng 100 thao tác tra cứu/sửa `Map` (chi phí tra cứu trung bình, không phải cam kết tuyệt đối).
- Bộ nhớ của `Map` có overhead do bảng băm và entry; kết quả thực còn phụ thuộc kích thước bản ghi, engine, cấp phát và GC.

Không thể suy ra thời gian chạy từ Big-O một cách chính xác. Với \(K=1\), một `map` đơn giản đôi khi còn nhanh hơn xây `Map`. Hãy benchmark các kích thước và mẫu thao tác thật.

### 7.1. Chi phí do giữ snapshot cũ

Nếu chương trình giữ 10.000 phiên bản chỉ để hỗ trợ undo, các container và các object đã thay đổi vẫn sống chừng nào còn tham chiếu. Structural sharing giảm sao chép các nhánh không đổi nhưng **không biến chi phí lưu lịch sử thành 0**.

Một thiết kế lịch sử có thể:

- Chỉ giữ \(M\) phiên bản gần nhất.
- Ghi **command log** hoặc bản chênh lệch khi phù hợp và có cơ chế tái tạo.
- Chụp snapshot định kỳ và replay từ checkpoint.
- Giới hạn số entry undo theo dung lượng hoặc thời gian.

Mỗi cách đánh đổi CPU khôi phục, bộ nhớ, yêu cầu tính xác định và độ phức tạp kiểm toán.

### 7.2. Vấn đề aliasing và lỗi trạng thái ngầm

Trong ví dụ, `CartLine` bất biến theo hợp đồng. Nhưng nếu code khác giữ một tham chiếu mutable tới dòng hàng gốc rồi sửa:

```typescript
const unsafeLine = { sku: "BOOK", quantity: 1, unitPriceVnd: 50_000 };
const cart1: Cart = {
  id: "C-1",
  version: 0,
  lines: [unsafeLine]
};

unsafeLine.quantity = 999; // Thay đổi dữ liệu đã công bố!
```

Đây là **lỗi quyền sở hữu dữ liệu**. Có thể giảm rủi ro bằng cách:

- Chỉ tạo bản ghi qua hàm/factory được kiểm tra.
- Không cho caller giữ tham chiếu mutable tới dữ liệu nội bộ.
- Dùng kiểu chỉ đọc và ranh giới module rõ.
- Deep freeze trong môi trường kiểm thử khi hữu ích, hoặc dùng thư viện quản lý bất biến.
- Sao chép dữ liệu bên ngoài ở ranh giới tin cậy trước khi đưa vào snapshot.

COW không thể tự bảo vệ nếu có một con đường ghi bí mật bỏ qua mọi quy tắc chia sẻ.

## 8. Batch có thứ tự, điều kiện và tính nguyên tử

“Cập nhật theo lô” có nhiều ngữ nghĩa khác nhau:

| Hợp đồng | Điều gì xảy ra nếu lệnh thứ 4 lỗi? | Ví dụ sử dụng |
|---|---|---|
| **Atomic all-or-nothing** | Không công bố kết quả nào của lô | Thay nhiều trường của một aggregate nghiệp vụ |
| **Partial success** | Các lệnh hợp lệ có thể thành công; cần báo chi tiết từng lệnh | Import nhiều bản ghi độc lập |
| **Best effort** | Tiếp tục cố xử lý và ghi lỗi cho những lệnh không thành công | Tác vụ quản trị có yêu cầu rõ về chịu lỗi |
| **Ordered transactional** | Tất cả hoặc không, nhưng kết quả phụ thuộc thứ tự lệnh | Cập nhật tuần tự trên cùng một giỏ |
| **Unordered/commutative aggregation** | Có thể nhóm hoặc đổi thứ tự các phép tính độc lập | Tổng số lượng thống kê theo khóa |

Ví dụ `applyCartBatch` dùng **ordered + all-or-nothing ở mức giá trị trả về**. Điều này giúp hiểu “thêm SKU rồi sửa số lượng” khác “sửa SKU chưa tồn tại rồi thêm”, và “xóa rồi thêm lại” có kết quả thứ tự riêng.

**Không được tự sắp xếp command theo SKU để tăng locality** nếu thứ tự đó làm thay đổi kết quả. Chỉ gom/đổi thứ tự những phép toán được chứng minh độc lập hoặc giao hoán dưới hợp đồng nghiệp vụ.

### 8.1. Giao hoán và gộp thao tác

Hai lệnh tăng bộ đếm độc lập có thể gộp được nếu phép cộng không tràn và quy tắc trạng thái cho phép. Ngược lại:

- `set_quantity("BOOK", 2)` rồi `set_quantity("BOOK", 5)` cho kết quả 5.
- Đảo thứ tự hai lệnh cho kết quả 2.
- `remove_item("BOOK")` rồi `set_quantity("BOOK", 5)` thất bại vì SKU không tồn tại.

Một batch optimizer không thể tùy ý thay đổi thứ tự. Với hệ thống đa luồng, nếu muốn cập nhật song song phải xem xét xung đột tài nguyên, tính kết hợp/giao hoán và tính xác định của phép tổng hợp.

### 8.2. Lỗi dự kiến và dữ liệu lỗi

Khi batch thất bại, phản hồi nên có:

- **Mã lỗi** ổn định, ví dụ `ITEM_NOT_FOUND`.
- **Vị trí command** lỗi, ví dụ `commandIndex: 1`, xác định index bắt đầu từ 0.
- **Thông điệp** cho người dùng hoặc nhà phát triển.
- Nếu cần, **đường dẫn trường** hoặc snapshot version đã kiểm tra.

Không gửi dữ liệu nhạy cảm hay stack trace nội bộ qua API công khai. Lỗi thiếu quyền có thể phải được che bớt để tránh lộ sự tồn tại của tài nguyên.

## 9. Từ phép chuyển trạng thái thuần đến lưu trữ an toàn

Một hàm trả snapshot mới **chưa đồng nghĩa** snapshot đó đã được lưu. Trong ứng dụng thực tế, use case cần đọc phiên bản hiện tại, áp dụng batch rồi ghi theo điều kiện.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Application use case
    participant R as Repository
    participant F as applyCartBatch
    C->>A: Commands + actor + cartId
    A->>A: Kiểm tra payload và quyền
    A->>R: Đọc giỏ hiện tại
    R-->>A: Cart(version = 7)
    A->>F: applyCartBatch(cart, commands)
    F-->>A: Result<Cart(version = 8)>
    A->>R: saveIfVersionMatches(next, expected=7)
    R-->>A: Thành công hoặc xung đột
    A-->>C: Receipt hoặc lỗi
```

Một giao diện repository có thể viết:

```typescript
interface CartRepository {
  findById(id: string): Promise<Cart | null>;

  // Adapter phải thực hiện phép kiểm tra và ghi nguyên tử.
  saveIfVersionMatches(
    nextCart: Cart,
    expectedVersion: number
  ): Promise<boolean>;
}
```

Nếu hai request đồng thời cùng đọc version 7 rồi tạo version 8, chỉ một request được ghi thành công khi `saveIfVersionMatches` có **kiểm tra và cập nhật nguyên tử**. Request còn lại nhận xung đột phiên bản, có thể đọc lại rồi quyết định có nên áp dụng lại lô.

**Lưu ý về no-op:** nếu `applyCartBatch` trả lại đúng snapshot đầu vào vì lô không làm thay đổi dữ liệu, tầng ứng dụng có thể bỏ qua ghi theo quy tắc nghiệp vụ. Nhưng với một thao tác “xác nhận đã kiểm tra phiên bản”, có thể vẫn cần giao thức kiểm tra riêng để tránh kết luận trạng thái còn mới mà không thực hiện kiểm tra.

### 9.1. Tính nguyên tử trong bộ nhớ khác gì giao dịch database?

- **Trong bộ nhớ:** nếu một hàm không gây tác động phụ và không công bố draft, lỗi có thể làm bỏ draft mà snapshot cũ còn nguyên.
- **Trong database:** nhiều dòng/bảng cần được cập nhật theo giao dịch hoặc cơ chế CAS phù hợp để các bên đọc không thấy trạng thái nửa chừng.
- **Qua nhiều dịch vụ:** database, kho hàng, cổng thanh toán và email không tự nằm trong cùng một giao dịch. Cần thiết kế outbox, saga/compensation hoặc idempotency khi yêu cầu.
- **Khi retry:** lặp lại một batch `add_item` có thể tạo lỗi trùng hoặc cộng số lượng lần nữa nếu đó là lệnh cộng; phải xác định ý định và khóa idempotency.

Một API không nên hứa “all-or-nothing trong toàn hệ thống” chỉ vì hàm domain đã có tính nguyên tử ở mức kết quả.

### 9.2. Cập nhật theo lô không tự giải quyết lost update

COW giúp giữ snapshot cũ để người đọc an toàn. Nhưng hai người dùng có thể cùng tạo hai nhánh hợp lệ từ **cùng phiên bản**. Nếu ghi đè vô điều kiện, nhánh ghi sau sẽ làm mất thay đổi nhánh ghi trước.

Giải pháp tùy hệ thống:

- **Optimistic concurrency:** kiểm tra version/ETag khi ghi.
- **Pessimistic locking:** khóa phạm vi tài nguyên khi cần.
- **Serialize theo một owner:** một luồng/actor quản lý thay đổi của một aggregate.
- **Thiết kế phép biến đổi giao hoán:** với một số loại bộ đếm hoặc tổng hợp có thể dùng cơ chế phối hợp đặc thù.

Không có cơ chế nào phù hợp mọi miền. Tiền tệ, tồn kho và quyền truy cập cần hợp đồng nhất quán nghiêm ngặt hơn nhiều phép tổng hợp thống kê.

## 10. Tối ưu batch: index, thứ tự và giới hạn bộ nhớ

Việc dùng `Map` trong ví dụ tránh tìm kiếm tuyến tính cho mỗi command, nhưng cũng tiêu thụ thêm bộ nhớ. Với tập dữ liệu nhỏ, một lần `map` có thể dễ hiểu và nhanh. Cần phân biệt ít nhất ba chi phí:

1. **Cấp phát:** tạo object, array, Map và các cấu trúc tạm.
2. **Truy cập bộ nhớ:** copy container, lần theo tham chiếu, locality/cache.
3. **Thời gian chờ batch:** nếu cần gom đủ \(K\) command, người gửi command đầu tiên có thể chờ lâu.

### 10.1. Kích thước lô tác động gì?

| Batch size | Lợi ích có thể có | Chi phí có thể phát sinh |
|---|---|---|
| Nhỏ | Phản hồi sớm, ít dữ liệu tạm, phạm vi lỗi hẹp | Overhead per-command cao |
| Vừa | Giảm số lần copy/ghi, dễ cân bằng latency | Phải có ngưỡng gom lô phù hợp |
| Lớn | Amortize overhead tốt trên tác vụ nặng | Peak RAM, thời gian chờ, phạm vi rollback/retry tăng |

Trong streaming hoặc hệ thống nhận nhiều request, một chính sách thường flush khi **đủ số phần tử hoặc hết thời gian chờ**. Nhờ đó lô ít dữ liệu cũng được xử lý. Cần tránh queue không giới hạn, vì payload chờ cũng tiêu thụ RAM và gây tail latency.

### 10.2. Đừng bỏ qua dữ liệu không được dùng

Nếu batch tính tổng doanh thu chỉ cần `sku` và `amount`, việc tải toàn bộ 50 trường của bản ghi có thể gây nhiều I/O và cấp phát không cần. **Projection** (chỉ lấy cột cần dùng) có thể đem lại lợi ích trước khi chuyển thuật toán sang COW hay SIMD.

Một số hệ thống có thể lưu dữ liệu theo cột (Structure of Arrays — SoA) để duyệt nhiều phần tử theo trường, tận dụng **data locality**. Nhưng thao tác cập nhật một đối tượng nghiệp vụ riêng lẻ có thể thuận tiện hơn với bản ghi thông thường (Array of Structures — AoS). Lựa chọn bố cục phụ thuộc **mẫu truy cập thật**.

### 10.3. Profiling và benchmark cần đo những gì?

Đối với update batch:

- \(N\): kích thước tập dữ liệu.
- \(K\): số lệnh trong lô, tỷ lệ đọc/sửa/thêm/xóa.
- Thời gian thực thi hàm và p50/p95/p99 end-to-end nếu có queue.
- Số byte cấp phát, allocation rate, GC pause và peak RSS/heap.
- Số bản ghi mới, số tham chiếu được chia sẻ và số snapshot được giữ.
- Số round-trip database và thời gian ghi.
- Tỷ lệ lô bị lỗi, số command được retry.
- Tính đúng, trạng thái cuối và thứ tự kết quả.

Chỉ so sánh các phương án dưới cùng workload và môi trường. Với JavaScript/TypeScript, nên warm-up runtime và kiểm soát tác động JIT/GC khi benchmark. Một microbenchmark nhanh hơn chưa chắc giảm latency API nếu database chiếm phần lớn thời gian.

## 11. Khi nào không nên copy-on-write toàn bộ dữ liệu?

COW có lợi khi cần nhiều người đọc snapshot, lịch sử trạng thái, giao diện dựa trên so sánh tham chiếu và phép biến đổi có thể kiểm tra độc lập. Tuy nhiên không nên cố copy toàn bộ cấu trúc trên mọi đường xử lý hiệu năng cao.

### 11.1. Vòng lặp số lớn: mutation trong vùng sở hữu rõ ràng

Ví dụ mô phỏng một triệu hạt có vị trí và vận tốc. Mỗi khung hình chỉ cần cập nhật vài cột số:

```typescript
type Particles = Readonly<{
  x: Float32Array;
  vx: Float32Array;
}>;

function advanceInPlace(p: Particles, dt: number): void {
  if (p.x.length !== p.vx.length || !Number.isFinite(dt)) {
    throw new Error("Đầu vào không hợp lệ");
  }

  for (let i = 0; i < p.x.length; i++) {
    p.x[i] += p.vx[i] * dt;
  }
}
```

Đây là **mutation tại chỗ**, mặc dù kiểu wrapper được ghi là `Readonly`. `Readonly` không bảo vệ các phần tử trong `Float32Array`; mục đích của ví dụ là nhấn mạnh **quyền sở hữu và phạm vi cập nhật**. Nếu không có người đọc nào cần snapshot vị trí cũ, việc tạo bản sao một triệu số mỗi frame có thể tốn chi phí không cần thiết.

Nếu cần cả dữ liệu trước và sau frame, có thể dùng **double buffering**: tính vào vùng buffer đích rồi hoán đổi buffer hiện tại sau khi hoàn tất. Tuy nhiên buffer cũ **không được tái sử dụng để ghi** khi người đọc vẫn giữ snapshot và kỳ vọng nó bất biến. Cần giao thức vòng đời, quyền sở hữu, epoch hoặc cơ chế giữ phiên bản riêng.

### 11.2. COW và typed array có thể copy dữ liệu nền rất lớn

Với một typed array, `slice` tạo vùng dữ liệu mới và sao chép các phần tử; đây là công việc tuyến tính theo kích thước vùng sao chép. Copy một mảng lớn mỗi lần sửa một vị trí có thể là lựa chọn tệ.

Cấu trúc phân khúc, chunked array hoặc persistent vector có thể giới hạn vùng phải copy, đổi lại phức tạp truy cập/metadata. Một số bài toán tính toán số chấp nhận mutation nội bộ để giảm cấp phát và đảm bảo locality.

**ECS (Entity–Component–System)** thường xử lý dữ liệu component theo system và nhóm thực thể; **SIMD** có thể tăng throughput với phép toán số thích hợp. Các kỹ thuật này liên hệ với mẫu truy cập nhưng **không tự đảm bảo tính bất biến**. Cần chọn nơi snapshot có giá trị nghiệp vụ và nơi mutation cục bộ hợp lý.

### 11.3. Thư viện hỗ trợ immutable update

Một số thư viện tạo **draft** để mã có thể viết thao tác dạng “gán”, rồi chỉ xuất bản phiên bản mới có structural sharing. Ưu điểm là giảm code copy lồng nhau; chi phí có thể gồm proxy, kiểm tra thay đổi, đối tượng trung gian và quy tắc tương thích với Map/Set hoặc class đặc biệt.

Khi dùng thư viện, nên kiểm tra:

- Cấu trúc dữ liệu nào được hỗ trợ.
- Có đảm bảo snapshot cũ không đổi trong runtime không.
- No-op có trả lại cùng tham chiếu không.
- Có tạo patch/inverse patch để hỗ trợ undo không.
- Chi phí với dữ liệu lớn và batch nhiều thao tác.
- Cách xử lý typed array và tài nguyên ngoài vùng được quản lý.

Thư viện giúp giảm mã lặp nhưng **không thay thế hợp đồng nghiệp vụ, quyền truy cập và kiểm soát đồng thời**.

## 12. Các mẫu thiết kế cập nhật theo lô

### 12.1. Reducer áp dụng command theo thứ tự

Một `reducer` thường có chữ ký:

\[
\operatorname{reduce}(S,C)\rightarrow\operatorname{Result}(S',E)
\]

Cách đơn giản là gọi reducer nhiều lần, nhưng có thể tạo nhiều snapshot trung gian. Nếu lượng cập nhật đủ lớn, có thể thêm một phiên bản batch dùng draft nội bộ nhưng giữ **cùng quy tắc chuyển trạng thái**. Tránh viết hai bộ quy tắc độc lập khiến lệnh đơn và lô khác ngữ nghĩa.

### 12.2. Unit of Work

Trong ứng dụng nghiệp vụ, **Unit of Work** theo dõi thay đổi của nhiều thực thể trong một phạm vi công việc rồi lưu vào cuối giao dịch. Nó có thể sử dụng COW hoặc change tracking, nhưng trọng tâm là **phối hợp persist và transaction**.

Không nên đồng nhất:

- Draft COW: vùng làm việc trong bộ nhớ, phục vụ tạo phiên bản mới.
- Unit of Work: đơn vị tổ chức thay đổi cần lưu.
- Database transaction: cơ chế hạ tầng đảm bảo thuộc tính giao dịch theo engine và mức cô lập.

Ba thành phần có thể phối hợp nhưng không thay thế nhau.

### 12.3. Event log và snapshot

Thay vì giữ mọi bản sao đầy đủ, hệ thống có thể lưu chuỗi sự kiện hoặc command với quy tắc version:

```text
Snapshot S0
  + event1
  + event2
  + event3
      => Snapshot S3
```

Tuy nhiên event **mô tả điều đã xảy ra** khác command **yêu cầu điều nên xảy ra**. Event sourcing có yêu cầu về thứ tự, phiên bản schema, khả năng replay, side effect và xử lý migration. Không nên chọn event sourcing chỉ để tránh copy vài mảng.

### 12.4. Trạng thái ngắn hạn và trạng thái lâu dài

Trong một hàm batch, `draft` có thể là một `Map` mutable được sở hữu duy nhất, an toàn nếu không lộ tham chiếu. Trong bộ nhớ dùng chung giữa nhiều luồng, để công bố snapshot mới cần cơ chế đồng bộ phù hợp với ngôn ngữ/runtime. Một phép gán object trong JavaScript không đồng nghĩa với giao thức thread-safe cho shared memory; với worker, shared buffer hay native code cần xét mô hình bộ nhớ cụ thể.

## 13. Những lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng spread ngoài cùng rồi sửa object con | Snapshot cũ cũng bị thay đổi qua alias | Copy đường dẫn tới dữ liệu sửa; bảo vệ quyền ghi |
| Deep clone mọi lần đổi một trường | CPU và bộ nhớ tăng mạnh | Structural sharing hoặc cập nhật theo lô |
| Tạo một snapshot sau mỗi command trong lô rất lớn | Nhiều container và GC overhead | Dùng draft cục bộ và công bố cuối lô |
| Công bố draft trước khi mọi kiểm tra thành công | Người đọc thấy trạng thái trung gian | Giữ draft riêng, trả `Result` khi kết thúc |
| Xem COW như transaction database | Lost update hoặc partial write | CAS/version, transaction hoặc cơ chế lưu phù hợp |
| Tự ý đổi thứ tự command để tăng tốc | Sai ngữ nghĩa, lỗi ở thứ tự không mong đợi | Giữ thứ tự hoặc chứng minh phép toán giao hoán |
| Chỉ dùng `Readonly` rồi tin rằng runtime an toàn | Dữ liệu vẫn có thể bị mutate từ alias | Validation, đóng gói, bảo vệ runtime khi cần |
| Giữ toàn bộ lịch sử snapshot không giới hạn | Tăng retained memory | Giới hạn lịch sử, checkpoint hoặc change log |
| Tăng batch size không xét p99 | Queue wait và latency đầu cuối tăng | Đo latency, memory, timeout và backpressure |
| Copy typed array lớn cho từng phần tử | Băng thông bộ nhớ và allocation tăng | Cập nhật có sở hữu, chunking hoặc double buffering |
| Dùng SIMD/ECS cho CRUD đơn giản | Độ phức tạp tăng mà không giải quyết bottleneck | Ưu tiên tính đúng và đo profiler trước |

## 14. Bài tập thực hành

### Bài 1 — tìm lỗi aliasing

Xét:

```typescript
const source = {
  settings: { language: "vi", theme: "light" },
  labels: ["new"]
};
const copy = { ...source };
copy.settings.theme = "dark";
```

**Câu hỏi:** `source.settings.theme` là gì sau thao tác? Viết một phép cập nhật không sửa nguồn. Cần copy những nhánh nào và nhánh nào có thể chia sẻ?

**Gợi ý:** `source.settings.theme` trở thành `"dark"` vì `settings` vẫn là cùng object. Cần copy object ngoài và `settings`; `labels` có thể chia sẻ khi không bị sửa.

### Bài 2 — so sánh số lượt duyệt

Một danh sách có \(N = 80.000\) phần tử, cần cập nhật \(K = 250\) phần tử độc lập.

**Câu hỏi:** Nếu mỗi thao tác đều gọi `map` qua toàn danh sách, xấp xỉ bao nhiêu vị trí bị duyệt? Nếu dùng một index tạm và tạo bản kết quả một lần, độ phức tạp kỳ vọng có thể như thế nào?

**Gợi ý:** \(80.000\times250=20.000.000\) vị trí. Với Map tra cứu trung bình \(O(1)\), thiết kế batch có thể tiến gần \(O(N+K)\), đổi lại phải trả chi phí xây index và copy container.

### Bài 3 — áp dụng batch có lỗi

Một giỏ chứa `BOOK`, `PEN`. Lô gồm: (1) đặt `BOOK` thành 4, (2) xóa `PEN`, (3) xóa `NOT-EXIST`.

**Câu hỏi:** Với hợp đồng all-or-nothing, phiên bản giỏ mới có được công bố không? `commandIndex` của lỗi là bao nhiêu? Trạng thái giỏ ban đầu có thay đổi không?

**Gợi ý:** Hàm trả `ITEM_NOT_FOUND` với `commandIndex = 2`. Không công bố snapshot mới; giỏ cũ không đổi.

### Bài 4 — phân biệt batch và transaction

Hai request đọc version 12, mỗi request xử lý batch trên cùng một giỏ rồi định lưu version 13.

**Câu hỏi:** COW đã đủ ngăn lost update chưa? Repository cần bảo đảm điều gì? Nếu request thất bại sau khi gửi mạng, cần làm gì khi retry?

**Gợi ý:** COW không bảo vệ ghi đè giữa hai nhánh. Cần CAS/version nguyên tử; idempotency phải gắn với ý định và kết quả đã xử lý để tránh chạy lại tác động ghi.

### Bài 5 — chọn giải pháp cho game

Một hệ thống mô phỏng cập nhật vị trí 500.000 thực thể mỗi khung hình. Hiện tại nó copy toàn bộ mảng vị trí trước khi sửa 1% thực thể, và nhiều hệ thống cần đọc vị trí của khung hình trước.

**Câu hỏi:** Nên đo những gì? Có thể dùng double buffering/chunking ra sao? Vì sao không được ghi đè buffer mà reader cũ vẫn đang giữ?

**Gợi ý:** Đo thời gian frame, copy bandwidth, allocation/GC, cache miss và peak memory. Dùng vùng đọc/ghi tách biệt hoặc chunked snapshot; tái sử dụng buffer chỉ khi reader đã kết thúc quyền truy cập phiên bản cũ.

### Bài 6 — thiết kế kiểm thử cho no-op

Gọi `applyCartBatch(cart, [])` và `applyCartBatch(cart, [{ type: "set_quantity", sku: "BOOK", quantity: 1 }])` khi `BOOK` đang có quantity 1.

**Câu hỏi:** Với hợp đồng ví dụ, kết quả có cùng tham chiếu với `cart` không? `version` có tăng không? Sau đó thử hai lệnh “đổi sang 2 rồi đổi lại 1” và phân biệt **no-op từng thao tác** với **no-op cuối lô**.

**Gợi ý:** Hai lô đầu trả cùng `cart` và giữ version; lô thứ ba vẫn đã tạo draft và tăng version theo hợp đồng hiện tại, dù giá trị cuối có thể giống ban đầu.

## 15. Checklist áp dụng vào dự án

Trước khi chọn copy-on-write hoặc batching, hãy kiểm tra:

1. **Đầu vào có hợp đồng rõ không?** Mô hình trạng thái, command, lỗi và thứ tự cập nhật được định nghĩa chưa?
2. **Ai sở hữu quyền ghi?** Có alias mutable hoặc cách ghi đi vòng qua hàm chuyển trạng thái không?
3. **Có cần giữ snapshot cũ không?** Để so sánh, undo, concurrency, kiểm thử hay chỉ vì thói quen?
4. **Một lô có ý nghĩa nghiệp vụ không?** All-or-nothing, partial success hay best effort?
5. **Phép xử lý có I/O ẩn không?** Cần tách phần tính toán khỏi ghi database/gửi mạng.
6. **Điều kiện đồng thời là gì?** Cần version, ETag, CAS, lock hoặc serialize theo owner?
7. **Kích thước dữ liệu và lô ra sao?** Đo \(N\), \(K\), tốc độ cập nhật, thời gian giữ snapshot.
8. **Điểm nóng nằm ở đâu?** CPU tính toán, copy, memory bandwidth, GC, queue hay database?
9. **Bộ nhớ đỉnh có đủ không?** Tính cả draft, index, mảng kết quả và snapshot còn giữ.
10. **Có đo lại tính đúng và hiệu năng sau thay đổi không?** Benchmark cùng workload, kiểm tra p95/p99, memory và trạng thái cuối.

## 16. Ghi nhớ

- **COW** tạo bản sao khi có nhu cầu ghi, giúp phiên bản đang được đọc không thay đổi ngoài ý muốn.
- **Shallow copy không đủ cho cấu trúc lồng nhau** nếu các phần con còn bị sửa qua alias.
- **Structural sharing** cho phép snapshot mới tái sử dụng phần không thay đổi; chi phí phụ thuộc cấu trúc dữ liệu.
- **Batch update** gom nhiều phép biến đổi, thường giảm số bản sao container trung gian và tạo một kết quả công khai.
- **Bất biến bên ngoài, mutation cục bộ bên trong** có thể là một kết hợp hợp lý khi quyền sở hữu trạng thái rõ ràng.
- **All-or-nothing trong hàm không phải transaction toàn hệ thống**; database cần cơ chế lưu nguyên tử, concurrent request cần kiểm soát phiên bản.
- **Hiệu năng cần được đo:** batch size, locality, copy overhead, memory, ECS và SIMD chỉ có ích trong những workload phù hợp.

Khi áp dụng Data-Oriented Programming, hãy nhìn mỗi thay đổi như một **phép biến đổi có hợp đồng**: nhận snapshot và danh sách ý định, kiểm tra các bất biến, tính kết quả trong vùng sở hữu riêng, rồi công bố phiên bản mới tại ranh giới được xác định. Đó là cách duy trì **tính dễ hiểu và khả năng kiểm thử** mà vẫn có cơ sở tối ưu chi phí copy, cấp phát và truy cập bộ nhớ.
