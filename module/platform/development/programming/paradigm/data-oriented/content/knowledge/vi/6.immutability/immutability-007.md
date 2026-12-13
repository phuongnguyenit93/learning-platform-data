# Chia sẻ cấu trúc và cấu trúc dữ liệu giữ phiên bản cũ (persistent data structure)

Trong **DATA_ORIENTED_PROGRAMMING**, dữ liệu thường được truyền giữa các phép biến đổi với hợp đồng rõ ràng: phép xử lý nhận một giá trị, tạo giá trị mới và không làm thay đổi giá trị cũ. Một cách thực hiện đơn giản là sao chép toàn bộ cấu trúc ở mỗi lần cập nhật. Tuy nhiên, nếu dữ liệu lớn, sao chép toàn bộ có thể tốn đáng kể CPU, bộ nhớ và băng thông. **Chia sẻ cấu trúc** (*structural sharing*) cho phép nhiều phiên bản cùng dùng những phần **không đổi** của dữ liệu; chỉ các phần cần thay đổi mới được tạo lại.

Đây là nền tảng của nhiều **cấu trúc dữ liệu giữ phiên bản cũ** (*persistent data structures*). Chúng hỗ trợ tính bất biến, truy vết thay đổi và xử lý dữ liệu có nhiều phiên bản, đồng thời tạo ra những đánh đổi riêng về tính cục bộ bộ nhớ, cấp phát, thu gom rác và hiệu năng. Bài này thuộc chương **Bất biến**: trọng tâm là hiểu đúng ngữ nghĩa sở hữu dữ liệu và chi phí cập nhật, không mặc định mọi ứng dụng phải dùng một thư viện cấu trúc bất biến.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích tại sao chia sẻ tham chiếu tới đối tượng **có thể sửa** gây rò rỉ trạng thái, còn chia sẻ dữ liệu **thật sự bất biến** có thể an toàn.
- Phân biệt bản sao toàn bộ, **path copying**, *copy-on-write* và cấu trúc dữ liệu persistent.
- Đọc và viết phép cập nhật giữ nguyên phiên bản trước, chỉ tạo các nút trên đường đi cần thay đổi.
- Ước lượng thời gian và dung lượng cấp phát theo chiều cao cây; hiểu khi nào chi phí lưu nhiều phiên bản vẫn tăng đáng kể.
- Đánh giá cách áp dụng cho undo/redo, snapshot, luồng sự kiện, xử lý theo lô; cân nhắc các yếu tố bộ nhớ, cache, ECS và SIMD khi tối ưu.

## 2. Từ sao chép toàn bộ đến chia sẻ phần không đổi

Giả sử một trình soạn thảo giữ danh sách 100.000 phần tử. Người dùng sửa phần tử thứ 73. Nếu tạo phiên bản mới bằng cách sao chép toàn bộ mảng, chi phí mỗi lần sửa tỷ lệ với số phần tử `n`, dù chỉ một phần tử khác đi. Với nhiều bước undo/redo, nếu giữ toàn bộ các bản sao độc lập, phần lớn dữ liệu được lưu lặp lại.

Nếu dữ liệu được tổ chức thành một cây có các nhánh bất biến, thay đổi tại một lá chỉ cần tạo **các nút trên đường từ gốc tới lá đó**. Những nhánh không chứa lá bị sửa vẫn được cả phiên bản cũ và mới tham chiếu tới:

```mermaid
flowchart TB
    O["Gốc phiên bản v1<br/>key = 4"] --> L["Nhánh trái bất biến<br/>key = 2"]
    O --> R1["Nhánh phải cũ<br/>key = 6, value = C"]
    N["Gốc phiên bản v2<br/>key = 4 (nút mới)"] --> L
    N --> R2["Nhánh phải mới<br/>key = 6, value = C-mới"]
    style L fill:#e8f1ff,stroke:#4d76ad
```

Hai gốc `v1` và `v2` là **hai giá trị logic độc lập**: đọc từ `v1` vẫn thấy `C`, đọc từ `v2` thấy `C-mới`. Chúng cùng giữ tham chiếu tới nhánh trái bất biến. Việc tạo `v2` không đi sửa các nút thuộc `v1`. Khi không có nơi nào còn tham chiếu `v1`, các nút chỉ thuộc `v1` có thể được thu gom theo cơ chế quản lý bộ nhớ của runtime.

**Điều kiện sống còn:** các nút được chia sẻ không được bị một bên sửa sau khi chia sẻ. Nếu phần tử của cây lại chứa một `Map`, mảng hoặc object có thể sửa mà hai phiên bản cùng trỏ tới, việc tạo nút gốc mới chưa đủ để bảo đảm phiên bản cũ không đổi.

## 3. Persistent có nghĩa là gì?

Trong lý thuyết cấu trúc dữ liệu, *persistent* nghĩa là **phiên bản cũ vẫn có thể truy cập sau một phép cập nhật tạo phiên bản mới**. Nó **không** có nghĩa là tự ghi dữ liệu xuống ổ đĩa hoặc sống sót khi tiến trình kết thúc. Để lưu bền vững qua lần khởi động, vẫn cần database, tệp, snapshot được tuần tự hóa hoặc cơ chế lưu trữ riêng.

Ví dụ một API bất biến:

```text
v0 = emptyMap()
v1 = v0.set("A", 10)
v2 = v1.set("B", 20)
v3 = v1.set("A", 15)

v1: { A: 10 }
v2: { A: 10, B: 20 }
v3: { A: 15 }
```

`v2` và `v3` **phân nhánh từ cùng v1**; chúng không phải hai lần sửa nối tiếp trên một đối tượng duy nhất. Không nhất thiết phải giữ mọi phiên bản: chỉ những gốc phiên bản còn được tham chiếu mới cần tiếp tục tồn tại.

Có thể gặp ba mức độ:

| Thuật ngữ | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| **Ephemeral** | Cập nhật tại chỗ; phiên bản cũ không còn được bảo đảm | Thường tiện và tiết kiệm cấp phát khi chỉ cần trạng thái hiện tại |
| **Partially persistent** | Đọc được các phiên bản cũ nhưng chỉ cập nhật phiên bản mới nhất | Hợp với lịch sử tuyến tính |
| **Fully persistent** | Được phép tạo nhánh cập nhật từ một phiên bản cũ bất kỳ | Hợp với undo/redo có phân nhánh và thử nghiệm kịch bản |

Không phải API bất biến nào cũng là một cấu trúc persistent được tối ưu. Ví dụ `const next = [...previous]` giữ được `previous` và `next` như hai mảng độc lập về **container**, nhưng mỗi lần cập nhật vẫn sao chép toàn bộ mảng, và các object bên trong có thể vẫn được chia sẻ theo cách không an toàn.

## 4. Cơ chế path copying

Xét cây tìm kiếm nhị phân có các nút chứa `key`, `value`, `left`, `right`. Giả sử cần đổi giá trị của khóa `6` trong cây có gốc `4`:

1. Đọc gốc cũ `4`; biết khóa `6` thuộc nhánh phải.
2. Tạo **nút mới** cho khóa `6` với giá trị cập nhật; không sửa nút `6` cũ.
3. Tạo **nút gốc mới** `4`: trỏ tới nút `6` mới và **dùng lại nhánh trái** `2`.
4. Trả về tham chiếu gốc mới; người gọi giữ được cả gốc cũ và gốc mới nếu muốn.

Trong cây có chiều cao `h`, một lần thêm/sửa đi theo một đường tìm kiếm thường cần tạo tối đa **O(h)** nút mới, còn các nhánh ngoài đường đi được tái sử dụng. Với **cây cân bằng**, `h = O(log n)`; với cây tìm kiếm nhị phân **không cân bằng**, `h` có thể lên tới `O(n)`. Chia sẻ cấu trúc tự nó không làm cây cân bằng.

**Phân biệt:** *path copying* là một cách cài đặt persistent; *copy-on-write* là nguyên tắc trì hoãn việc sao chép đến lúc có thao tác ghi. Một bộ đệm copy-on-write có thể chỉ giữ được một số snapshot theo ranh giới sở hữu cụ thể; nó không mặc nhiên cung cấp API cập nhật phân nhánh từ mọi phiên bản cũ như một cấu trúc fully persistent.

## 5. Ví dụ TypeScript: cây tìm kiếm bất biến

Ta viết một ví dụ có thể chạy độc lập để thấy rõ **nút nào mới, nút nào được chia sẻ**. Mục tiêu là cơ chế phiên bản và quyền sở hữu, không phải xây dựng cây tìm kiếm cân bằng dùng trong sản phẩm. Mỗi nút chứa khóa nguyên an toàn, chuỗi giá trị và tham chiếu tới các nút con.

### 5.1. Kiểu dữ liệu và hàm tạo nút

```ts
type Tree = Readonly<{
  key: number;
  value: string;
  left: Tree;
  right: Tree;
}> | null;

function node(
  key: number,
  value: string,
  left: Tree,
  right: Tree
): Exclude<Tree, null> {
  return Object.freeze({ key, value, left, right });
}

function find(tree: Tree, key: number): string | undefined {
  if (!Number.isSafeInteger(key)) {
    throw new RangeError("key phải là số nguyên an toàn");
  }

  let current = tree;
  while (current !== null) {
    if (key === current.key) return current.value;
    current = key < current.key ? current.left : current.right;
  }
  return undefined;
}
```

Đây là cây chuyên biệt: `key` là số nguyên, `value` là chuỗi. Hai loại này không chứa cấu trúc con có thể sửa, và mọi nút được tạo bởi `node()` đều bị `Object.freeze`. Do đó, **nếu mọi nút đều được tạo qua hàm này và không có nguồn sửa ngoài**, các nhánh có thể được chia sẻ an toàn. `Readonly` của TypeScript chỉ giúp kiểm tra kiểu lúc biên dịch; không tự đóng băng giá trị nhận từ JavaScript hoặc qua ép kiểu.

### 5.2. Phép cập nhật tạo phiên bản mới

```ts
function put(tree: Tree, key: number, value: string): Tree {
  if (!Number.isSafeInteger(key)) {
    throw new RangeError("key phải là số nguyên an toàn");
  }

  function insert(current: Tree): Tree {
    if (current === null) {
      return node(key, value, null, null);
    }

    if (key === current.key) {
      return current.value === value
        ? current // Không đổi thì dùng lại cả nút
        : node(current.key, value, current.left, current.right);
    }

    if (key < current.key) {
      const newLeft = insert(current.left);
      return newLeft === current.left
        ? current
        : node(current.key, current.value, newLeft, current.right);
    }

    const newRight = insert(current.right);
    return newRight === current.right
      ? current
      : node(current.key, current.value, current.left, newRight);
  }

  return insert(tree);
}
```

Hàm `put` không gán lại bất kỳ trường nào của cây đầu vào. Nó đi theo một nhánh, tạo các nút từ dưới lên và trả gốc mới. Hai nhánh `newLeft === current.left` hoặc `newRight === current.right` tránh tạo nút không cần thiết nếu phép cập nhật không làm đổi giá trị.

### 5.3. Quan sát phiên bản cũ và tham chiếu được chia sẻ

```ts
const v0: Tree = null;
const v1 = put(
  put(put(v0, 4, "A"), 2, "B"),
  6,
  "C"
);
const v2 = put(v1, 6, "C-mới");
const v3 = put(v1, 6, "C-khác"); // Rẽ nhánh từ v1

console.log(find(v1, 6)); // "C" — phiên bản cũ còn nguyên
console.log(find(v2, 6)); // "C-mới"
console.log(find(v3, 6)); // "C-khác"

if (v1 !== null && v2 !== null) {
  console.log(v1 === v2);           // false: gốc được tạo mới
  console.log(v1.left === v2.left); // true: nhánh trái được chia sẻ
  console.log(v1.right === v2.right); // false: nhánh sửa được tạo mới
}

const unchanged = put(v1, 6, "C");
console.log(unchanged === v1); // true: không cấp phát phiên bản khác
```

Trong ví dụ trên, `v1`, `v2` và `v3` cùng truy cập cây bất biến theo những gốc khác nhau. `v2` và `v3` không làm mất `v1`. Phép so sánh `===` chỉ quan sát **đồng nhất tham chiếu**, hữu ích để hiểu chia sẻ cấu trúc; trong API nghiệp vụ, việc bằng nhau về nội dung cần được quy định riêng.

Một hạn chế quan trọng: cây này **không tự cân bằng**. Nếu liên tục chèn khóa tăng dần, chiều cao có thể thành `n`, việc cập nhật trở nên tuyến tính và đệ quy sâu có thể tràn ngăn xếp. Trong ứng dụng thực tế, dùng cây cân bằng, persistent vector, HAMT hoặc thư viện được kiểm chứng tùy mô hình truy cập.

## 6. Những cấu trúc persistent thường gặp

Khái niệm chia sẻ cấu trúc không giới hạn ở cây nhị phân. Nhiều cấu trúc có nhánh lớn được thiết kế để thao tác với phiên bản cũ mà vẫn truy cập tương đối nhanh:

| Cấu trúc | Ý tưởng chính | Đường thao tác phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| Danh sách liên kết bất biến | Tạo nút đầu mới rồi chia sẻ **đuôi** cũ | Thêm đầu `O(1)`, duyệt tuần tự | Truy cập vị trí thứ `i` thường cần `O(i)` |
| Cây tìm kiếm cân bằng persistent | Copy các nút trên đường tìm kiếm, tái cân bằng theo thuật toán | Tra cứu và sửa khóa `O(log n)` | Nhiều nút con trỏ; locality có thể kém hơn mảng |
| Persistent vector theo cây phân nhánh | Các nhánh lưu block nhiều phần tử; cập nhật một phần đường đi | Truy cập/cập nhật theo chỉ số thường `O(log_B n)` | Cần quản lý nút nhánh và phần đuôi; chi tiết phụ thuộc implementation |
| HAMT (*Hash Array Mapped Trie*) | Chia khóa băm theo từng nhóm bit để phân nhánh và chia sẻ nút | Map/Set bất biến, tra cứu/cập nhật hiệu quả trong tình huống thông thường | Hash, va chạm và cấp phát làm chi phí thực tế thay đổi |
| Cây rope/concatenation tree | Gộp các đoạn text và chia sẻ những đoạn không đổi | Chỉnh sửa, cắt ghép văn bản lớn | Cần cân bằng cây và chuyển đổi khi kết xuất liên tục |

Ở đây `B` là hệ số phân nhánh; cây có nhiều nhánh thường nông hơn cây nhị phân. Tuy vậy, **độ phức tạp lý thuyết không đủ để chọn cấu trúc**: số lần cấp phát, overhead con trỏ, dự đoán nhánh CPU, cache miss, đặc điểm GC và sự phân bố khóa cũng quyết định hiệu năng.

Ví dụ danh sách liên kết bất biến có thể được minh họa bằng:

```text
old = [B] -> [C] -> [D] -> null
new = [A] ----> old

new: A, B, C, D
old: B, C, D
```

Nút `A` mới trỏ tới đầu danh sách cũ; **không** cần sao chép `B`, `C`, `D`. Nhưng thêm ở cuối một danh sách liên kết đơn chỉ có tham chiếu tới đầu thường không đạt chi phí như thêm ở đầu; đặc điểm từng cấu trúc quan trọng hơn nhãn `persistent`.

## 7. Chia sẻ cấu trúc khác sao chép nông thế nào?

Chỉ tạo một object ngoài mới trong JavaScript không bảo đảm dữ liệu cũ bất biến:

```ts
const oldState = {
  userId: "U1",
  preferences: { theme: "light" },
};

const nextState = { ...oldState };
nextState.preferences.theme = "dark";

console.log(oldState.preferences.theme); // "dark" — lỗi aliasing
```

Nếu `preferences` **có thể sửa**, người dùng phải sao chép nó trước khi cập nhật:

```ts
const safeNext = {
  ...oldState,
  preferences: {
    ...oldState.preferences,
    theme: "dark",
  },
};
```

Ở phiên bản đầu tiên, `oldState` đã bị sửa; mã `safeNext` chỉ cho thấy cách cập nhật đúng **từ một nguồn hiện đang có**, không khôi phục giá trị `oldState` trước lỗi. Trong thực hành, hãy dùng cách cập nhật thứ hai ngay từ đầu hoặc giữ các nút dùng chung ở dạng bất biến.

**Sao chép nông có chủ đích ở từng tầng thay đổi** cũng là một dạng path copying đối với cây object nhỏ. Sự khác biệt với cấu trúc persistent tổng quát nằm ở **hợp đồng và cách triển khai quy mô lớn**: một thư viện persistent kiểm soát việc tạo nút, các phép truy cập và chia sẻ các nhánh để duy trì bất biến qua nhiều phiên bản; chuỗi toán tử spread viết thủ công dễ bỏ sót một nhánh lồng nhau nếu không có kỷ luật sở hữu và kiểm thử.

Ngay cả khi cây bên ngoài bất biến, giá trị lưu trong lá vẫn có thể chứa `Date`, `Map`, `Set`, `Uint8Array` hoặc object do caller tiếp tục sửa. Muốn bảo đảm phiên bản cũ không đổi, cần một trong những cách: sao chép bảo vệ giá trị lúc nhận, lưu dữ liệu thực sự bất biến, hoặc chuyển quyền sở hữu một cách có kiểm soát. `Object.freeze` thông thường chỉ khóa các trường ngoài cùng; với các kiểu có trạng thái nội bộ như `Date` hoặc `Map`, phải xem xét ngữ nghĩa riêng.

## 8. Khi nào persistent data structure hữu ích?

**Undo/redo và editor.** Mỗi thao tác tạo một gốc mới; một stack/history chỉ cần giữ tham chiếu các gốc cần thiết. Nếu người dùng quay về phiên bản cũ và tiếp tục chỉnh sửa, cấu trúc fully persistent hỗ trợ phân nhánh tự nhiên. Cần có chính sách giới hạn lịch sử hoặc loại bỏ các gốc quá cũ.

**Snapshot phục vụ nhiều bước đọc.** Một báo cáo, bộ lọc và bộ phân tích có thể đọc cùng một phiên bản bất biến mà không làm thay đổi nhau. Điều này giúp mô hình hóa các phép biến đổi dưới dạng `newView = transform(oldView)`; trạng thái kết quả rõ ràng hơn nhiều tác vụ cùng sửa một Map dùng chung.

**Xử lý song song và bất đồng bộ.** Hai worker có thể đọc an toàn các nút bất biến, miễn không còn đường ghi tới dữ liệu chia sẻ. Nhưng việc *công bố phiên bản hiện hành*, giải quyết cập nhật đồng thời và ghi dữ liệu bền vững vẫn cần cơ chế đồng bộ/giao dịch; persistent không tự giải quyết lost update.

**Kiểm thử và truy vết.** Có thể giữ lại `before` và `after` để so sánh đầu ra và mô phỏng thay đổi. Việc so sánh tham chiếu giúp nhận ra nhánh được dùng lại, nhưng không chứng minh hai cây khác gốc có nội dung khác nhau. Cần kiểm tra bất biến theo giá trị nghiệp vụ.

**Dữ liệu cần audit.** Việc giữ nhiều phiên bản trong RAM không thay thế audit log an toàn hay hệ thống ghi bền vững. Nếu pháp lý hoặc nghiệp vụ yêu cầu lưu lịch sử qua nhiều lần khởi động, phải thiết kế lưu trữ, định danh phiên bản, schema và chính sách bảo toàn riêng.

## 9. Bộ nhớ và thời gian: tiết kiệm không có nghĩa là miễn phí

Với cấu trúc có `n` phần tử và `k` lần cập nhật, có thể so sánh sơ bộ:

| Chiến lược | Công việc cho một thay đổi nhỏ | Bộ nhớ giữ lịch sử | Đặc điểm truy cập |
| --- | --- | --- | --- |
| Mảng copy toàn bộ ở mỗi lần sửa | Thường `O(n)` phần tử được sao chép | Nếu giữ toàn bộ phiên bản: xấp xỉ `O(k·n)` tham chiếu/giá trị, tùy phần tử | Mảng liên tiếp, đọc tuần tự thường tốt cho cache |
| Cây persistent cân bằng với path copying | Thường `O(log n)` nút mới | Cây gốc `O(n)`, cộng `O(k log n)` nút nếu giữ `k` bản cập nhật đơn lẻ | Tra cứu theo cây, nhiều indirection |
| Cập nhật tại chỗ một cấu trúc mutable | Có thể `O(1)` cho mảng chỉ số, hoặc tùy cấu trúc | Không giữ lịch sử nếu không tự snapshot | Ít cấp phát hơn khi chỉ cần trạng thái hiện tại |

Các biểu thức chỉ là **ước lượng mô hình**: giả định mỗi phiên bản thay đổi ít phần tử, cây được cân bằng và không có thao tác làm thay đổi toàn bộ dữ liệu. Nếu cập nhật hàng loạt nút, nhiều phiên bản vẫn giữ lượng dữ liệu lớn. `k` bản cập nhật không đồng nghĩa số phiên bản được giữ lại là `k`: nếu gốc cũ bị bỏ, runtime có thể thu hồi phần dữ liệu không còn được tham chiếu.

Có hai rủi ro thường gặp:

1. **Giữ gốc quá lâu:** một biến `history` lưu tất cả phiên bản có thể khiến nhiều nhánh cũ không được GC thu hồi. Một snapshot có gốc nhỏ về kích thước tham chiếu vẫn có thể giữ sống cả đồ thị nút lớn phía sau.
2. **Độ rời rạc trong bộ nhớ:** nhiều object nhỏ và con trỏ có thể làm cache miss, tăng áp lực GC, kém hiệu quả so với mảng số liên tiếp khi quét hàng triệu phần tử. Cắt giảm số lượng phần tử sao chép không bảo đảm giảm thời gian chạy.

Vì vậy, cần đo `allocations/update`, bộ nhớ sau GC, thời gian cập nhật, tra cứu, quét tuần tự, độ trễ p95/p99 và số phiên bản đang giữ bằng tải đại diện. So sánh với cách dùng mảng/Map mutable và snapshot có giới hạn; không mặc định persistent thắng mọi phép đo.

## 10. Liên hệ xử lý theo lô, ECS và SIMD

Cấu trúc persistent phù hợp khi **nhiều phiên bản cần tồn tại** hoặc khi hợp đồng bất biến giúp tránh lỗi chia sẻ trạng thái. Tuy nhiên, đường xử lý nóng của một hệ thống mô phỏng, bảng số liệu hay ECS có thể yêu cầu cập nhật hàng triệu giá trị trong một lượt. Nếu mỗi phần tử tạo một đường path copying riêng, chi phí cấp phát và truy cập nút có thể quá lớn.

Một cách tổ chức thực tế là giữ **hợp đồng bất biến ở biên** nhưng dùng bộ đệm mutable với quyền sở hữu độc quyền trong phạm vi xử lý:

1. Nhận snapshot hoặc phiên bản gốc, kiểm tra hợp đồng dữ liệu.
2. Gom các thay đổi của một lô và thực hiện trong vùng dữ liệu do bước đó **sở hữu duy nhất**; hoặc dùng cơ chế *transient/builder* của thư viện persistent nếu thư viện hỗ trợ.
3. Công bố kết quả dưới dạng phiên bản bất biến mới, không tiếp tục sửa vùng nhớ được chia sẻ với người đọc.

Một số thư viện cấu trúc persistent có chế độ **transient** cho phép gom nhiều sửa đổi rồi tạo phiên bản bất biến, tránh phải dựng lại đường đi riêng cho từng phần tử. Đây là **tính năng theo thư viện**, không phải thuộc tính tự động của mọi persistent structure. Cần đảm bảo builder không bị chia sẻ và không còn được dùng để ghi sau khi kết quả đã được công bố.

Với **ECS**, nhiều hệ thống quét các cột component có định dạng đồng nhất; dạng **structure of arrays (SoA)** có thể cải thiện tính cục bộ. Với **SIMD**, dữ liệu số liên tiếp thuận lợi cho vector hóa hơn cây nhiều con trỏ. Có thể dùng persistent structure để lưu cấu hình, danh sách thực thể hoặc snapshot ở ranh giới, nhưng tính toán số lớn trong batch có thể dùng mảng liên tiếp. **Biểu diễn dữ liệu nghiệp vụ** và **bố trí vật lý trong bước tính toán** có thể khác nhau nếu phép chuyển đổi được đo và bảo toàn hợp đồng.

## 11. Kiểm thử bất biến và chia sẻ cấu trúc

Các kiểm thử quan trọng nhất xuất phát từ hợp đồng **cập nhật tạo phiên bản mới**:

| Trường hợp | Điều cần khẳng định |
| --- | --- |
| Thêm khóa vào cây rỗng | Gốc mới chứa khóa; gốc `null` không thay đổi |
| Sửa giá trị một khóa có sẵn | Phiên bản mới thấy giá trị mới; phiên bản cũ giữ giá trị cũ |
| Cập nhật một nhánh | Các nhánh không liên quan được chia sẻ theo tham chiếu |
| Gọi `put` với giá trị bằng giá trị cũ | Trả chính tham chiếu gốc cũ, không cấp phát nút mới |
| Tạo `v2` và `v3` cùng từ `v1` | Hai nhánh độc lập; `v1` không thay đổi |
| Giá trị lá chứa object mutable | Hợp đồng từ chối/chặn aliasing hoặc copy/freeze ở biên |
| Nhập khóa không phải số nguyên an toàn | Nhận lỗi tiền điều kiện thay vì tạo cây sai |
| Chèn nhiều khóa theo thứ tự tăng dần vào BST không cân bằng | Nhận diện trường hợp xấu về chiều cao và giới hạn đệ quy |

Ví dụ thêm một số assert sau phần mã TypeScript:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

assert(find(v1, 6) === "C", "v1 phải giữ giá trị cũ");
assert(find(v2, 6) === "C-mới", "v2 phải có giá trị mới");
assert(find(v3, 6) === "C-khác", "v3 phải độc lập với v2");
assert(find(v1, 2) === "B", "nhánh không sửa giữ nguyên");
assert(put(v1, 6, "C") === v1, "noop nên dùng lại gốc");

if (v1 !== null && v2 !== null) {
  assert(v1.left === v2.left, "nhánh trái phải được chia sẻ");
}
```

Với cấu trúc tổng quát, nên thêm kiểm thử theo tính chất: sau chuỗi cập nhật, mọi phiên bản vẫn trả giá trị chính xác theo phép toán đã thực hiện; bỏ một gốc không làm thay đổi các gốc khác. Kiểm thử hiệu năng phải tách riêng, chạy với phân bố dữ liệu đại diện và đo cả cấp phát lẫn độ trễ.

## 12. Các nhầm lẫn thường gặp

- **Hiểu persistent là lưu trên đĩa:** tính persistent ở đây chỉ là **giữ quyền truy cập phiên bản cũ trong bộ nhớ**; lưu bền vững là một trách nhiệm khác.
- **Giữ phiên bản cũ nhưng chia sẻ object con có thể sửa:** old root và new root không có giá trị nếu cùng trỏ vào object nội bộ bị thay đổi. Phải bảo vệ toàn bộ phần được chia sẻ.
- **Chỉ dùng spread và mặc nhiên gọi đó là immutable:** spread ở một tầng không sao chép các nhánh lồng nhau.
- **Tưởng mọi thao tác đều `O(log n)`:** cây không cân bằng có thể `O(n)`; nhiều cấu trúc có đặc tính khác nhau cho tra cứu, thêm, xóa và duyệt.
- **Giữ mọi lịch sử mãi mãi:** root của từng phiên bản giữ sống những nút reachable; phải có chính sách cắt lịch sử, giới hạn cache và điều kiện thu hồi.
- **Tin rằng chia sẻ cấu trúc tự giải quyết đồng thời:** đọc bất biến thường an toàn, nhưng công bố phiên bản, xử lý xung đột và cập nhật cơ sở dữ liệu vẫn cần phối hợp.
- **Tối ưu theo số nút được tạo mà bỏ qua cache/GC:** mảng có thể quét nhanh hơn cây nhiều con trỏ; benchmark phải phản ánh đường xử lý thật.
- **Đưa cấu trúc persistent vào mọi vòng lặp nóng:** trong các tính toán batch/SIMD, dữ liệu liên tiếp và mutable có quyền sở hữu độc quyền đôi khi phù hợp hơn.

## 13. Bài tập vận dụng

Một ứng dụng quản lý bảng công việc có 50.000 nhiệm vụ. Mỗi thao tác có thể đổi trạng thái một nhiệm vụ, thêm nhiệm vụ mới hoặc hoàn tác nhiều bước. Hệ thống còn tạo báo cáo hàng giờ và đôi khi xử lý hàng nghìn cập nhật trong một đợt.

1. Thiết kế API `createBoard()`, `updateTask(board, id, patch)` và `getTask(board, id)` sao cho cập nhật tạo board mới, board cũ vẫn đọc được. Nêu rõ `patch` chứa những dữ liệu nào cần kiểm tra hoặc sao chép bảo vệ.
2. Đề xuất cách lưu history cho undo/redo và chính sách giới hạn số phiên bản. Giải thích trường hợp một người sửa từ phiên bản cũ tạo ra nhánh lịch sử mới.
3. So sánh sao chép toàn bộ mảng nhiệm vụ với một cấu trúc persistent Map hoặc cây cân bằng: số phần tử phải sao chép, số phiên bản giữ lại, chi phí đọc từng phần tử và duyệt toàn bộ.
4. Nếu `Task` chứa `labels: string[]`, hãy xác định nguy cơ aliasing và cách loại bỏ. Chứng minh bằng kiểm thử: sửa một nhiệm vụ trong phiên bản mới không làm thay đổi nhiệm vụ trong phiên bản cũ.
5. Với một lô 10.000 thay đổi, hãy mô tả phương án gom cập nhật bằng builder/transient có quyền sở hữu duy nhất hoặc cấu trúc mutable tạm. Đề xuất số đo về thời gian, cấp phát và cache/GC cần kiểm tra trước khi chọn phương án.

**Tự kiểm tra:** phép cập nhật đúng phải tạo **kết quả mới** mà **không viết lên dữ liệu phiên bản cũ**. Nhánh không thay đổi được phép chia sẻ **nếu bất biến thật sự**. Chi phí thực tế phụ thuộc cấu trúc, phân bố thao tác, số phiên bản còn tham chiếu và cách bộ nhớ được tổ chức.

**Ghi nhớ:** structural sharing là cách dùng chung **những phần dữ liệu không đổi** giữa nhiều phiên bản; persistent data structure duy trì khả năng đọc phiên bản cũ sau khi cập nhật. Kết hợp hợp đồng sở hữu rõ ràng với phép biến đổi tạo kết quả mới giúp thiết kế dễ hiểu và kiểm thử hơn. Hãy đánh giá thời gian truy cập, cấp phát, tính cục bộ, bộ nhớ giữ lịch sử và nhu cầu batch/SIMD trước khi áp dụng vào đường xử lý hiệu năng cao.
