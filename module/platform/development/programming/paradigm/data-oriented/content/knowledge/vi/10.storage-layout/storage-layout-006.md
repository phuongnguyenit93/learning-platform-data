# Chèn, xóa, sắp xếp và tác động đến tính ổn định của vị trí

Trong **Data Oriented Programming (DOP)**, cấu trúc lưu trữ không chỉ quyết định tốc độ duyệt dữ liệu: nó còn quyết định **điều gì xảy ra với vị trí của một bản ghi** khi tập dữ liệu thay đổi. Chèn một phần tử vào đầu mảng có thể dịch chuyển hàng loạt phần tử phía sau; xóa nhanh bằng cách lấy phần tử cuối bù vào vị trí trống có thể làm đổi thứ tự; sắp xếp tại chỗ làm thay đổi ý nghĩa của mọi chỉ mục lưu từ trước. Nếu hệ thống nhầm **vị trí vật lý** với **định danh logic**, một phép tối ưu tưởng như vô hại có thể tạo ra lỗi tham chiếu rất khó tìm.

Bài thuộc chương **Cấu trúc lưu trữ** của module **DATA_ORIENTED_PROGRAMMING**: tư duy lấy dữ liệu làm trung tâm, làm rõ hợp đồng, giảm trạng thái biến đổi khó kiểm soát và tách xử lý khỏi mô hình dữ liệu; đồng thời cân nhắc bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD. Trọng tâm ở đây là **chèn, xóa, sắp xếp và tác động đến tính ổn định của vị trí**, không phải lựa chọn một cấu trúc luôn nhanh nhất.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **ID của thực thể**, **chỉ mục mảng**, **địa chỉ bộ nhớ** và **handle**; nói rõ loại nào có thể ổn định qua một phép thay đổi.
2. Giải thích tác động của `insert`, `erase`, `swap-remove` và `sort` lên thứ tự, vị trí, tham chiếu và độ phức tạp.
3. Chọn chiến lược xóa theo nhu cầu: giữ thứ tự, xóa nhanh, giữ slot cố định hoặc giữ handle có khả năng phát hiện tham chiếu cũ.
4. Duy trì ánh xạ **ID → vị trí hiện tại** đúng sau mỗi phép thay đổi, hoặc thiết kế hệ thống không phụ thuộc chỉ mục lâu dài.
5. Hiểu vì sao bố trí AoS/SoA phải di chuyển các cột đồng bộ và vì sao các container có tính chất vô hiệu hóa tham chiếu khác nhau.
6. Viết phép biến đổi dễ kiểm thử và đánh giá đánh đổi giữa tính đúng đắn, locality, bộ nhớ, xử lý theo lô, ECS và SIMD.

## 2. Bốn khái niệm thường bị nhầm

Giả sử một thực thể có tên logic `E-B` đang nằm ở vị trí `1` trong một mảng:

~~~text
Chỉ mục:  0      1      2      3
Giá trị: [E-A,   E-B,   E-C,   E-D]
                 ^
               index 1
~~~

| Khái niệm | Ý nghĩa | Có thể thay đổi khi chèn/xóa/sắp xếp? |
| --- | --- | --- |
| **Định danh logic (ID)** | Trả lời “đây là thực thể nào?”; ví dụ `E-B`. | Nên giữ nguyên trong vòng đời thực thể, theo hợp đồng ID. |
| **Chỉ mục (index)** | Vị trí hiện tại trong cấu trúc có thứ tự; ví dụ `1`. | Có. Bản ghi có thể chuyển sang vị trí khác. |
| **Địa chỉ / tham chiếu bộ nhớ** | Cách một ngôn ngữ/runtime tiếp cận vùng nhớ hoặc object. | Tùy loại container, phép cấp phát lại và mô hình ngôn ngữ. |
| **Handle** | Một giá trị dùng để tìm thực thể; có thể chỉ là index hoặc bộ `(slot, generation)`. | Có thể giữ ý nghĩa ổn định nếu quản lý vòng đời và xác thực đúng. |

**Vị trí không phải danh tính.** Dãy số `0, 1, 2, 3` mô tả trật tự lưu hiện tại, không phải hợp đồng nhận dạng lâu dài. Khi thứ tự thay đổi, một index cũ có thể vẫn nằm trong phạm vi hợp lệ nhưng trỏ đến **một thực thể khác** — trường hợp nguy hiểm hơn chỉ số vượt biên vì chương trình vẫn chạy.

### Ổn định có nhiều nghĩa

Một thiết kế có thể bảo đảm một số tính chất nhưng không bảo đảm tính chất khác:

- **Ổn định thứ tự:** các phần tử còn lại giữ nguyên thứ tự tương đối sau khi xóa.
- **Ổn định vị trí/index:** cùng một thực thể vẫn ở cùng slot hoặc chỉ mục.
- **Ổn định địa chỉ:** con trỏ hoặc tham chiếu tới vùng nhớ không bị vô hiệu hóa.
- **Ổn định danh tính:** ID vẫn chỉ đúng thực thể logic, kể cả khi vị trí đổi.

Đừng chỉ viết “cấu trúc này ổn định”; hãy nói cụ thể **ổn định về điều gì, qua những thao tác nào và trong bao lâu**.

## 3. Chèn vào mảng liên tiếp: các phần tử có thể dịch chuyển

Một mảng động lưu các phần tử theo dãy có thứ tự. Chèn trước một phần tử thường phải tạo khoảng trống bằng cách dịch chuyển các phần tử về phía sau:

~~~text
Trước:  index 0    1    2    3
              [A,  B,   C,   D]

Chèn X vào index 1:
Sau:    index 0    1    2    3    4
              [A,  X,   B,   C,   D]

Vị trí B: 1 -> 2
Vị trí C: 2 -> 3
Vị trí D: 3 -> 4
~~~

Ví dụ TypeScript:

~~~typescript
type RecordItem = Readonly<{
  id: string;
  score: number;
}>;

const records: RecordItem[] = [
  { id: "A", score: 10 },
  { id: "B", score: 30 },
  { id: "C", score: 20 }
];

const savedIndex = 1;
console.log(records[savedIndex].id); // "B"

records.splice(0, 0, { id: "X", score: 5 });
console.log(records[savedIndex].id); // "A": index cũ đã sai
console.log(records.find(item => item.id === "B")?.id); // "B"
~~~

`splice` thay đổi mảng JavaScript tại chỗ. Sau khi chèn ở đầu, cùng một đối tượng `B` vẫn tồn tại nhưng đã chuyển sang chỉ mục khác. Nếu một phần khác của chương trình chỉ giữ `savedIndex=1` thì không thể suy ra nó vẫn trỏ `B`.

### Chèn và cấp phát lại không phải cùng một vấn đề

Trong container liên tiếp có dung lượng mở rộng được, như `std::vector` của C++:

1. **Dịch chuyển phần tử** có thể làm thay đổi vị trí logic của những phần tử phía sau điểm chèn.
2. **Cấp phát lại (reallocation)** khi vượt sức chứa có thể chuyển cả vùng dữ liệu sang nơi khác, làm vô hiệu hóa các iterator, pointer và reference vào các phần tử trước đó.

Ngay cả khi **không** cấp phát lại, chèn giữa một `std::vector` vẫn vô hiệu hóa iterator/reference tại hoặc sau vị trí chèn theo quy tắc của container. Quy tắc cụ thể thay đổi tùy cấu trúc và ngôn ngữ; không nên suy từ JavaScript sang C++ hoặc ngược lại.

**Lưu ý về JavaScript:** biến giữ **tham chiếu trực tiếp tới object** được đưa vào mảng có thể vẫn tham chiếu tới chính object ấy sau `splice` hoặc `sort`, vì đây là ngữ nghĩa tham chiếu object của JavaScript. Nhưng **index** đã lưu, cũng như những cấu trúc ngoài mảng ghi nhớ quan hệ theo index, vẫn có nguy cơ sai.

## 4. Xóa mà giữ thứ tự: phần tử phía sau dịch lên

Khi thứ tự tương đối là một phần của yêu cầu (danh sách phát, dòng chứng từ, hàng đợi hiển thị...), ta thường xóa và dịch các phần tử phía sau về trước:

~~~text
Trước: [A, B, C, D]
Xóa B:
Sau:   [A, C, D]

C: index 2 -> 1
D: index 3 -> 2
Thứ tự A < C < D được giữ.
~~~

~~~typescript
const names = ["A", "B", "C", "D"];
const savedIndexOfC = 2;

names.splice(1, 1);

console.log(names);               // ["A", "C", "D"]
console.log(names[savedIndexOfC]); // "D", không còn là "C"
~~~

Thao tác này thường có **O(n)** chi phí dịch chuyển trong trường hợp xóa ở đầu hoặc giữa mảng liên tiếp. Xóa cuối mảng thường **O(1)**. Ở các cấu trúc dạng danh sách liên kết, xóa một node khi đã có liên kết tới node ấy có thể **O(1)**, nhưng việc tìm node theo chỉ số thường **O(n)**, và locality khi duyệt có thể kém hơn mảng.

**Giữ thứ tự không đồng nghĩa giữ chỉ mục.** Đây là hai bảo đảm khác nhau.

## 5. Swap-remove: xóa nhanh, chấp nhận đổi thứ tự

Nếu thứ tự phần tử **không có ý nghĩa**, có thể xóa phần tử ở vị trí `i` bằng cách:

1. Lấy phần tử cuối cùng đưa vào vị trí `i`.
2. Bỏ phần tử cuối khỏi mảng.

~~~text
Trước: index 0    1    2    3
             [A,   B,   C,   D]

Xóa B tại index 1, đưa D về thế chỗ:
Sau:  index 0    1    2
             [A,   D,   C]

B biến mất; D: 3 -> 1; thứ tự đã đổi.
~~~

Với index đã biết, thao tác chuyển phần tử và giảm kích thước có thể **O(1)**, không phải dịch toàn bộ đuôi. Đây là kỹ thuật thường dùng trong **packed arrays**, sparse sets và ECS khi chỉ cần duyệt tập thực thể.

### Xóa bằng swap và duy trì ánh xạ ID → index

~~~typescript
type Entity = Readonly<{ id: string; hp: number }>;

function indexEntities(
  rows: readonly Entity[]
): Map<string, number> {
  const byId = new Map<string, number>();
  for (let i = 0; i < rows.length; i++) {
    if (byId.has(rows[i].id)) {
      throw new Error("ID bị trùng: " + rows[i].id);
    }
    byId.set(rows[i].id, i);
  }
  return byId;
}

function swapRemove(
  rows: Entity[],
  byId: Map<string, number>,
  id: string
): boolean {
  const index = byId.get(id);
  if (index === undefined) return false;

  const lastIndex = rows.length - 1;
  const moved = rows[lastIndex];

  if (index !== lastIndex) {
    rows[index] = moved;
    byId.set(moved.id, index);
  }
  rows.pop();
  byId.delete(id);
  return true;
}

const living: Entity[] = [
  { id: "A", hp: 10 }, { id: "B", hp: 20 },
  { id: "C", hp: 30 }, { id: "D", hp: 40 }
];
const byId = indexEntities(living);

swapRemove(living, byId, "B");
console.log(living.map(row => row.id)); // ["A", "D", "C"]
console.log(byId.get("D"));            // 1, không còn là 3
console.log(byId.has("B"));            // false
~~~

**Bất biến:** với mọi ID còn sống `id`, ta phải có `rows[byId.get(id)!].id === id`; bản ghi đã xóa không còn trong bảng ánh xạ. Mỗi phép thay đổi vị trí phải cập nhật ánh xạ cùng lúc; không thể chỉ sửa mảng rồi hy vọng `Map` tự cập nhật.

Ở đây hàm chủ động biến đổi mảng và `Map` thuộc quyền sở hữu của cùng bước xử lý. **DOP không đòi cấm mọi mutation**: điều quan trọng là mutation có phạm vi rõ, được đóng gói và bảo vệ bất biến. Với dữ liệu chia sẻ cho nhiều luồng, cần thêm cơ chế đồng bộ hoặc chuyển quyền sở hữu buffer.

### Khi nào không nên swap-remove?

- Thứ tự trên màn hình hoặc thứ tự thời gian có ý nghĩa.
- Dữ liệu được ghép với một mảng khác theo vị trí nhưng chưa di chuyển mảng còn lại.
- Consumer bên ngoài giữ `index` thay vì ID/handle có thể xác thực.
- Hệ thống yêu cầu vị trí ổn định hoặc lưu chỉ mục để tham chiếu lâu dài.

Nếu giữ thứ tự là hợp đồng bắt buộc, chọn xóa ổn định và chấp nhận chi phí, hoặc dùng cấu trúc khác.

## 6. Sắp xếp: thứ tự mới không phải định danh mới

Sắp xếp thay đổi ánh xạ giữa vị trí và bản ghi, ngay cả khi tập phần tử vẫn giữ nguyên:

~~~text
Trước:  0:A(10)   1:B(30)   2:C(20)
Sau:    0:A(10)   1:C(20)   2:B(30)
~~~

~~~typescript
type Scored = Readonly<{ id: string; score: number }>;

const ranked: Scored[] = [
  { id: "A", score: 10 },
  { id: "B", score: 30 },
  { id: "C", score: 20 }
];
const indexOfB = 1;

ranked.sort((a, b) => a.score - b.score);
console.log(ranked[indexOfB].id); // "C", index B đã thay đổi
~~~

Trong JavaScript, `Array.prototype.sort` **sửa mảng ban đầu**. Nếu cần giữ dữ liệu nguồn, hãy tạo bản sao trước:

~~~typescript
function sortedByScore(
  input: readonly Scored[]
): Scored[] {
  return [...input].sort(
    (a, b) => a.score - b.score || a.id.localeCompare(b.id)
  );
}
~~~

Hàm trên biến đổi bản sao cục bộ và trả về kết quả mới. Tiêu chí phụ `id` giúp tạo thứ tự xác định khi hai `score` bằng nhau, miễn ID là chuỗi đã chuẩn hóa và duy nhất. Nếu thứ tự có ý nghĩa nghiệp vụ, hãy công bố chính xác quy tắc sắp xếp.

### “Stable sort” không có nghĩa “stable index”

Một thuật toán **sắp xếp ổn định (stable sort)** giữ thứ tự tương đối của những phần tử có **khóa so sánh bằng nhau**. Nó **không** bảo đảm phần tử vẫn ở chỉ mục ban đầu.

~~~text
Trước: [A(score=1), B(score=2), C(score=1)]
Stable sort theo score:
Sau:   [A(score=1), C(score=1), B(score=2)]

A vẫn trước C trong nhóm score=1,
nhưng B đã đổi index từ 1 sang 2.
~~~

`Array.prototype.sort` của JavaScript có yêu cầu ổn định theo chuẩn ECMAScript hiện đại; dù vậy, những bản ghi có khóa khác nhau vẫn di chuyển. **Ổn định thứ tự bằng nhau** khác **ổn định vị trí** và khác **ổn định ID**.

## 7. Độ phức tạp và đánh đổi thường gặp

Các chi phí dưới đây là mô hình định hướng cho **mảng động liên tiếp** với `n` phần tử; thời gian thực tế còn phụ thuộc runtime, kích thước bản ghi, số lần cấp phát và locality.

| Thao tác | Chi phí thường gặp | Tác động đến vị trí |
| --- | --- | --- |
| Đọc theo index | `O(1)` | Không dịch chuyển. |
| Thêm cuối khi còn capacity | `O(1)` | Các index cũ không đổi, nhưng bảo đảm địa chỉ phụ thuộc container. |
| Thêm cuối và phải tăng capacity | `O(n)` cho lần tăng; trung bình phân bổ có thể gần `O(1)` | Có thể cấp phát lại toàn bộ vùng nhớ. |
| Chèn ở đầu/giữa | `O(n)` | Các phần tử phía sau đổi index. |
| Xóa giữ thứ tự ở giữa | `O(n)` | Các phần tử phía sau đổi index. |
| Swap-remove khi biết index | `O(1)` | Phần tử cuối có thể chuyển sang vị trí bị xóa; thứ tự đổi. |
| Sắp xếp so sánh thông thường | Thường `O(n log n)` | Nhiều phần tử đổi index. |
| Xây lại ánh xạ ID → index | `O(n)` kỳ vọng với bảng băm | Khôi phục khả năng tra theo ID sau khi di chuyển. |

**Không nên chỉ tối ưu chi phí một thao tác.** Một hệ thống xóa nhanh `O(1)` nhưng phải xây lại chỉ mục toàn bộ `O(n)` sau mỗi lần xóa có thể chậm hơn cách cập nhật ánh xạ tại chỗ. Ngược lại, nếu chỉ xóa hiếm hoi và rất cần giữ thứ tự, một phép `splice` rõ nghĩa có thể là lựa chọn tốt.

### Hai lựa chọn khác để cân nhắc

**Danh sách liên kết:** khi đã có iterator hoặc liên kết đến node, việc chèn/xóa có thể không phải dịch toàn bộ phần tử. Nhưng truy cập theo index không còn nhanh và việc duyệt có thể tốn cache misses vì node nằm rời rạc trong bộ nhớ.

**Cấu trúc cây/ordered index:** có thể duy trì thứ tự khóa và hỗ trợ tìm/chèn/xóa hiệu quả hơn cho các truy vấn cần sắp xếp động. Đổi lại là bộ nhớ và độ phức tạp quản lý lớn hơn. Chọn cấu trúc theo **kiểu truy vấn và tần suất cập nhật**, không chỉ một thao tác nhanh nhất.

## 8. Stable slot và free list: giữ vị trí, chấp nhận lỗ trống

Nếu hệ thống muốn các phần tử còn sống không đổi slot khi một phần tử khác bị xóa, có thể dùng **slot array** với đánh dấu trống và **free list**:

~~~text
Ban đầu:  slot 0:A   slot 1:B   slot 2:C   slot 3:D
Xóa B:    slot 0:A   slot 1:--  slot 2:C   slot 3:D
Chèn E:   slot 0:A   slot 1:E   slot 2:C   slot 3:D
~~~

Trong mô hình này, xóa `B` không dịch `C` hay `D`. Tuy nhiên slot `1` đã được **tái sử dụng** cho `E`. Một client giữ index `1` từ thời `B` có thể thấy `E` và tưởng đó vẫn là `B`. **Giữ vị trí các phần tử còn sống không đủ bảo vệ tham chiếu tới phần tử đã chết.**

Hai vấn đề của slot array:

1. **Lỗ trống:** phải bỏ qua slot không hoạt động khi duyệt; nếu lỗ trống nhiều, locality và throughput có thể kém.
2. **Tái sử dụng slot:** tham chiếu cũ có thể trỏ sang thực thể mới (**lỗi ABA** theo nghĩa nhận nhầm trạng thái cũ với trạng thái mới khi cùng một slot được sử dụng lại).

Một giải pháp thường gặp trong ECS là **handle có generation**.

## 9. Generational handle: phát hiện tham chiếu đã hết hiệu lực

Handle chứa **chỉ mục slot** và **thế hệ (generation)** của slot. Khi xóa, generation tăng; nếu slot được dùng lại, handle cũ có generation không khớp và bị từ chối.

~~~text
Tạo A:    Handle(slot=5, generation=7)
Xóa A:    slot 5 trống, generation tăng lên 8
Tạo B:    Handle(slot=5, generation=8)

Handle (5, 7) -> KHÔNG còn hợp lệ, dù slot 5 đang có dữ liệu.
Handle (5, 8) -> hợp lệ khi B còn sống.
~~~

Ví dụ TypeScript tự chứa với pool lưu các entity đơn giản:

~~~typescript
type Handle = Readonly<{ slot: number; generation: number }>;
type Unit = Readonly<{ id: string; hp: number }>;

class UnitPool {
  private values: (Unit | undefined)[] = [];
  private generations: number[] = [];
  private freeSlots: number[] = [];

  create(unit: Unit): Handle {
    const reused = this.freeSlots.pop();
    if (reused !== undefined) {
      this.values[reused] = unit;
      return { slot: reused, generation: this.generations[reused] };
    }

    const slot = this.values.length;
    this.values.push(unit);
    this.generations.push(0);
    return { slot, generation: 0 };
  }

  get(handle: Handle): Unit | undefined {
    const { slot, generation } = handle;
    if (!Number.isSafeInteger(slot) || slot < 0 ||
        !Number.isSafeInteger(generation) || generation < 0 ||
        slot >= this.values.length ||
        this.generations[slot] !== generation) {
      return undefined;
    }
    return this.values[slot];
  }

  remove(handle: Handle): boolean {
    if (this.get(handle) === undefined) return false;
    const nextGeneration = this.generations[handle.slot] + 1;
    if (!Number.isSafeInteger(nextGeneration)) {
      throw new Error("Generation vượt miền an toàn");
    }
    this.values[handle.slot] = undefined;
    this.generations[handle.slot] = nextGeneration;
    this.freeSlots.push(handle.slot);
    return true;
  }
}

const pool = new UnitPool();
const oldHandle = pool.create({ id: "E-A", hp: 10 });
pool.remove(oldHandle);
const newHandle = pool.create({ id: "E-B", hp: 20 });

console.log(oldHandle.slot === newHandle.slot); // true
console.log(pool.get(oldHandle));               // undefined
console.log(pool.get(newHandle)?.id);           // "E-B"
~~~

Ví dụ bảo vệ các truy cập thông qua API của `UnitPool`. Để dùng trong sản phẩm thực tế cần thêm quản lý tràn generation, giới hạn capacity, quyền truy cập, đồng thời và khả năng thao tác với nhiều loại component. Nếu generation được chứa trong số nguyên bit cố định, **wrap-around** có thể khiến handle rất cũ trùng lại thế hệ sau nhiều lần tái sử dụng; đó là một phần hợp đồng phải đánh giá.

**Runtime handle không mặc nhiên là persistent ID.** Khi lưu trò chơi hoặc truyền entity giữa hai máy, slot và generation có thể chỉ có ý nghĩa trong một lần chạy. Cần phân biệt ID bền vững với handle nội bộ và ánh xạ giữa chúng khi cần.

## 10. Dense storage + sparse lookup: hai lớp vị trí trong ECS

Một cách tổ chức thường gặp trong ECS là **lưu component liên tiếp để duyệt nhanh** nhưng có bảng tra cứu theo entity:

~~~text
Entity ID:          E10     E20     E30
Tra cứu ID -> row:  E10->0  E20->1  E30->2

Dense entityIds:    [E10, E20, E30]
Dense positionsX:   [1.0, 2.0, 3.0]
Dense velocitiesX:  [0.4, 0.0, 1.2]
~~~

Khi xóa `E20` theo swap-remove, có thể đưa `E30` từ row 2 về row 1. **Phải di chuyển đồng bộ**:

~~~text
Sau xóa E20:
entityIds:           [E10, E30]
positionsX:          [1.0, 3.0]
velocitiesX:         [0.4, 1.2]
ID -> row:           E10->0, E30->1
~~~

Nếu chỉ sửa `entityIds` nhưng không di chuyển `positionsX`, row 1 sẽ gán vị trí cũ của E20 cho E30. Tính đúng đắn của phép biến đổi **quan trọng hơn** lợi ích locality.

### AoS và SoA

**Array of Structures (AoS)** đặt các thuộc tính của mỗi phần tử cạnh nhau:

~~~text
[{id:E10, x:1, vx:0.4},
 {id:E20, x:2, vx:0.0},
 {id:E30, x:3, vx:1.2}]
~~~

**Structure of Arrays (SoA)** đặt cùng một thuộc tính thành một cột:

~~~text
id: [E10, E20, E30]
x:  [  1,   2,   3]
vx: [0.4, 0.0, 1.2]
~~~

SoA có thể cải thiện **tính cục bộ** khi hệ thống chỉ đọc `x` và `vx` của hàng triệu entity. AoS thường thuận tiện hơn nếu mỗi bước xử lý cần nhiều trường của cùng một thực thể. Cả hai đều có thể đúng; việc xóa/sắp xếp SoA phải duy trì **cùng phép hoán vị** trên tất cả cột liên quan.

## 11. Sắp xếp SoA bằng một phép hoán vị chung

Thay vì sắp xếp `ids`, `x` và `vx` độc lập, ta tạo **mảng chỉ mục hoán vị** và áp dụng cùng một thứ tự cho mọi cột:

~~~typescript
type EntityColumns = Readonly<{
  ids: readonly string[];
  x: Float32Array;
  vx: Float32Array;
}>;

function sortColumnsByX(input: EntityColumns): EntityColumns {
  const { ids, x, vx } = input;
  if (ids.length !== x.length || x.length !== vx.length) {
    throw new Error("Độ dài các cột không khớp");
  }

  // Hợp đồng đầu vào giả định x chỉ chứa số hữu hạn và ID duy nhất.
  const permutation = Array.from(
    { length: ids.length }, (_, i) => i
  );
  permutation.sort(
    (a, b) => x[a] - x[b] || ids[a].localeCompare(ids[b])
  );

  return {
    ids: permutation.map(i => ids[i]),
    x: Float32Array.from(permutation, i => x[i]),
    vx: Float32Array.from(permutation, i => vx[i])
  };
}

const original: EntityColumns = {
  ids: ["E10", "E20", "E30"],
  x: new Float32Array([3, 1, 2]),
  vx: new Float32Array([0.3, 0.1, 0.2])
};

const sorted = sortColumnsByX(original);
console.log(sorted.ids);          // ["E20", "E30", "E10"]
console.log(Array.from(sorted.vx)); // ~[0.1, 0.2, 0.3]
~~~

Kết quả dùng `Float32Array` nên các số như `0.1` có thể được làm tròn thành giá trị nhị phân gần nhất; so sánh hoặc kiểm thử số thực cần dùng sai số cho phép. Ví dụ tạo **bản sao cột** để tránh sửa dữ liệu nguồn; nếu hiệu năng yêu cầu sắp xếp tại chỗ, cần hàm hoán vị nhất quán và bảo đảm không ai đọc bộ dữ liệu ở trạng thái nửa chừng.

### Chỉ mục phải được xây lại hoặc cập nhật

Sau khi sắp xếp, `ID -> row` cũ không còn đúng. Có thể xây lại từ dãy `sorted.ids`:

~~~typescript
function positionsOf(ids: readonly string[]): ReadonlyMap<string, number> {
  const index = new Map<string, number>();
  ids.forEach((id, position) => {
    if (index.has(id)) throw new Error("ID trùng");
    index.set(id, position);
  });
  return index;
}

const sortedPositions = positionsOf(sorted.ids);
console.log(sortedPositions.get("E10")); // 2
~~~

Xây lại tốn `O(n)`, nên không nhất thiết sắp xếp lại sau **mỗi** lần cập nhật. Có thể hoãn, gom nhiều cập nhật rồi sắp xếp một lần nếu hợp đồng cho phép kết quả truy vấn trong giai đoạn đó chưa được sắp xếp.

## 12. TypedArray: dung lượng và các giới hạn thao tác

`Float32Array`, `Uint32Array` và những typed array khác phù hợp với xử lý số liệu liên tiếp. Tuy nhiên chúng không có API `splice` như mảng JavaScript và không tự động dời tất cả cột khi chèn/xóa. Với buffer có kích thước cố định, typed array view có chiều dài cố định; muốn tăng số phần tử thường phải **cấp phát vùng mới và sao chép**, hoặc quản lý một buffer có capacity lớn hơn và biến đếm độ dài logic.

Ví dụ mô hình **capacity khác length**:

~~~text
capacity = 8 slot
length   = 5 phần tử đang dùng

buffer: [A, B, C, D, E, _, _, _]
          \_____length_____/
~~~

Khi thêm cuối và còn chỗ, chỉ cần ghi vào slot `length` rồi tăng `length`. Khi hết chỗ, tùy triển khai, phải cấp phát hoặc mở rộng buffer và bảo đảm các view/tham chiếu được cập nhật. Những API dựa trên **Resizable ArrayBuffer** có thể thay đổi hành vi mở rộng ở môi trường hỗ trợ, nhưng không xóa bỏ yêu cầu quản lý các tham chiếu và các cột liên quan.

Các vấn đề cần kiểm tra:

- `length` không bao giờ vượt `capacity`.
- Các cột SoA cùng số hàng logic.
- Khi sắp xếp/xóa, mọi cột của cùng entity di chuyển cùng nhau.
- Những slot ngoài `length` không bị đọc như bản ghi hợp lệ.
- Khi tái sử dụng vùng nhớ, tham chiếu cũ phải được xác thực hoặc vô hiệu hóa.

## 13. Đánh đổi giữa ổn định vị trí và cache locality

Một bố trí cố định slot có thể khiến tham chiếu nội bộ dễ quản lý, nhưng tạo lỗ trống. Một bố trí **packed/dense** giảm lỗ trống và thuận lợi cho duyệt liên tiếp, nhưng xóa/sắp xếp khiến vị trí thay đổi.

| Mục tiêu chính | Chiến lược thường cân nhắc | Giá phải trả |
| --- | --- | --- |
| Giữ thứ tự dòng hiển thị | Xóa giữ thứ tự, sắp xếp trên bản sao hoặc index riêng | Có dịch chuyển hoặc tốn thêm bộ nhớ. |
| Xóa nhanh, thứ tự không quan trọng | Swap-remove trên mảng dense | Phần tử cuối đổi vị trí; phải cập nhật mọi ánh xạ. |
| Không dịch slot của các thực thể còn sống | Slot array + free list | Lỗ trống, cần kiểm tra active và stale handle. |
| Phát hiện slot đã bị tái sử dụng | Handle `(slot, generation)` | Thêm metadata và quy tắc vòng đời. |
| Duyệt cột số cực nhanh | SoA/TypedArray với dữ liệu liên tiếp | Phải đồng bộ di chuyển nhiều cột, không tự có ID bền vững. |
| Truy cập theo ID ổn định | ID logic + bảng `ID -> index` hiện tại | Thêm bộ nhớ và chi phí duy trì chỉ mục. |
| Nhiều snapshot đọc song song | Bản sao bất biến hoặc versioned snapshot | Tăng chi phí tạo/sở hữu bộ nhớ. |

**Không có bố trí nào tối ưu cho mọi nhu cầu.** Với ứng dụng CRUD ít dữ liệu, dùng `Map` theo ID và mảng danh sách có thể đơn giản hơn cấu trúc packed ECS. Với mô phỏng phải cập nhật hàng triệu component mỗi khung hình, layout liên tiếp và xóa không giữ thứ tự có thể đáng giá, miễn handle và ánh xạ an toàn.

## 14. SIMD, batching và thứ tự truy cập

**SIMD** xử lý nhiều giá trị số tương tự nhau trong một lệnh hoặc một nhóm lệnh. Bộ đệm liên tiếp có thể giúp CPU đọc dữ liệu hiệu quả, nhưng **chèn/xóa/sắp xếp thường là thao tác quản lý cấu trúc**, không phải tự thân là phép số học thích hợp để vector hóa.

Ví dụ trong mô phỏng chuyển động:

~~~typescript
function integrate(
  x: Float32Array,
  vx: Float32Array,
  dt: number
): void {
  if (x.length !== vx.length || !Number.isFinite(dt)) {
    throw new Error("Dữ liệu cập nhật không hợp lệ");
  }
  for (let i = 0; i < x.length; i++) {
    x[i] += vx[i] * dt;
  }
}
~~~

Vòng lặp có mô hình truy cập tuần tự phù hợp để **cân nhắc** vector hóa. Tuy nhiên `TypedArray` không bảo đảm JavaScript engine sẽ tự tạo SIMD, và `Float32` có sai số làm tròn. Nếu trong lúc `integrate` chạy mà một luồng khác swap-remove một phần tử hoặc sắp xếp các cột, dữ liệu `x` và `vx` có thể **lệch hàng**.

Một lịch xử lý theo lô an toàn hơn có thể là:

~~~mermaid
flowchart TD
    A["Nhận lệnh tạo / xóa / đổi nhóm"] --> B["Ghi hàng đợi thay đổi"]
    B --> C["Điểm đồng bộ: áp dụng thay đổi cấu trúc"]
    C --> D["Cập nhật ID -> vị trí và các cột"]
    D --> E["Đóng snapshot hoặc chuyển quyền buffer"]
    E --> F["Các system duyệt dữ liệu theo lô"]
    F --> G["Xuất kết quả và lập lô thay đổi kế tiếp"]
~~~

Trong các kiến trúc có nhiều luồng, điểm đồng bộ hoặc quyền sở hữu buffer là **thiết kế bắt buộc để giữ tính đúng đắn**, không chỉ là tối ưu hiệu năng. Việc gom nhiều thay đổi cấu trúc vào một giai đoạn cũng có thể làm giảm số lần dịch chuyển và sắp xếp.

## 15. Khi dữ liệu được lưu lâu dài: ID và thứ tự truy vấn

Khái niệm “vị trí hiện tại” không chỉ xuất hiện trong mảng. Với database quan hệ:

- **Khóa chính** định danh bản ghi theo một hợp đồng riêng.
- Thứ tự vật lý của các hàng có thể thay đổi do cập nhật, tối ưu hóa hoặc phương pháp lưu trữ.
- **Truy vấn SQL không bảo đảm thứ tự** nếu không có `ORDER BY` phù hợp.
- Số thứ tự một hàng trong kết quả truy vấn không phải ID bền vững.

Ví dụ:

~~~sql
SELECT id, score
FROM players
ORDER BY score DESC, id ASC;
~~~

Khi `score` thay đổi, vị trí hiển thị có thể đổi nhưng `id` vẫn định danh cùng người chơi. Đối với phân trang theo thứ tự này, dùng `OFFSET` trên tập dữ liệu biến đổi liên tục có thể gây lặp hoặc bỏ sót bản ghi giữa các lần truy vấn; **keyset/cursor pagination** theo bộ khóa sắp xếp và chính sách snapshot có thể phù hợp hơn.

Tương tự, nếu một API trả mảng sản phẩm đã sắp theo giá, client không nên lưu “sản phẩm yêu thích ở index 3”. Hãy lưu **productId**; index chỉ dùng để điều hướng giao diện ở một phiên hiển thị cụ thể.

## 16. Thiết kế phép biến đổi không làm lộ mutation

Một cách tránh tham chiếu sai là giữ **dữ liệu nguồn bất biến đối với bên gọi**, biến đổi trong phạm vi cục bộ và trả một kết quả mới:

~~~typescript
type Item = Readonly<{ id: string; priority: number }>;

function withoutIdPreserveOrder(
  values: readonly Item[],
  id: string
): readonly Item[] {
  return values.filter(item => item.id !== id);
}

function insertAt(
  values: readonly Item[],
  index: number,
  item: Item
): readonly Item[] {
  if (!Number.isSafeInteger(index) ||
      index < 0 || index > values.length) {
    throw new Error("Vị trí chèn không hợp lệ");
  }
  if (values.some(existing => existing.id === item.id)) {
    throw new Error("ID trùng");
  }
  return [
    ...values.slice(0, index),
    item,
    ...values.slice(index)
  ];
}

const source: readonly Item[] = [
  { id: "A", priority: 3 },
  { id: "B", priority: 1 }
];
const updated = insertAt(source, 1, { id: "C", priority: 2 });
console.log(source.map(x => x.id));  // ["A", "B"]
console.log(updated.map(x => x.id)); // ["A", "C", "B"]
~~~

Các hàm này dễ dự đoán và kiểm thử, nhưng tạo bản sao mảng — thường có chi phí **O(n)** về thời gian và bộ nhớ phụ. Với dữ liệu lớn, DOP không buộc dùng cách này cho mọi thao tác. Có thể chọn mutation có kiểm soát, **độc quyền sở hữu buffer**, hoặc snapshot được xuất bản theo phiên bản để người đọc không nhìn thấy trạng thái trung gian.

**Bài học cốt lõi:** tách **hợp đồng logic** khỏi **chi tiết di chuyển vật lý**. Bên ngoài chỉ nhận ID hoặc dữ liệu đã được công bố; mã quản lý storage quyết định khi nào chèn, dịch, hoán vị, tái phân bổ và cập nhật ánh xạ.

## 17. Các bất biến và ca kiểm thử thiết yếu

Trước khi tối ưu, hãy viết rõ những bất biến bắt buộc:

| Bất biến | Cách kiểm tra |
| --- | --- |
| ID còn sống là duy nhất | Không có hai hàng cùng ID; import trùng phải báo lỗi. |
| Ánh xạ đúng | Với mọi `id` còn sống, `rows[index[id]].id === id`. |
| Xóa loại đúng đối tượng | ID bị xóa không còn trong dữ liệu và chỉ mục; các ID khác vẫn giữ danh tính. |
| Thứ tự được giữ khi yêu cầu | Xóa ổn định không đảo thứ tự các phần tử còn lại. |
| Swap-remove cập nhật phần tử di chuyển | Phần tử cuối được cập nhật chỉ mục mới, kể cả xóa giữa. |
| Không tái sử dụng handle cũ | Handle cũ không truy cập được slot sau khi slot bị cấp lại. |
| Các cột SoA đồng bộ | Với cùng row, mọi cột đều thuộc cùng entity; độ dài logic khớp. |
| Sort không làm mất dữ liệu | Tập ID trước/sau bằng nhau; mỗi ID xuất hiện đúng một lần. |
| Không đọc khi đang mutation bất hợp lệ | Snapshot hoặc đồng bộ bảo vệ người đọc. |
| Số học không phá hợp đồng | Kiểm tra số hữu hạn, phạm vi, đơn vị và sai số khi cần. |

### Một bài kiểm tra trực tiếp cho swap-remove

~~~typescript
function assertIndexConsistent(
  rows: readonly Entity[],
  byId: ReadonlyMap<string, number>
): void {
  if (rows.length !== byId.size) {
    throw new Error("Số lượng ID và số hàng không khớp");
  }
  rows.forEach((row, i) => {
    if (byId.get(row.id) !== i) {
      throw new Error("Chỉ mục sai với ID " + row.id);
    }
  });
}

const testRows: Entity[] = [
  { id: "A", hp: 10 },
  { id: "B", hp: 20 },
  { id: "C", hp: 30 }
];
const testIndex = indexEntities(testRows);

assertIndexConsistent(testRows, testIndex);
swapRemove(testRows, testIndex, "B");
assertIndexConsistent(testRows, testIndex);
swapRemove(testRows, testIndex, "A");
assertIndexConsistent(testRows, testIndex);
~~~

Ngoài ca thông thường, cần kiểm tra: mảng rỗng, xóa phần tử cuối, xóa ID không tồn tại, xóa lặp, chèn ở vị trí 0/`length`, sắp xếp có khóa bằng nhau, ID trùng, slot tái sử dụng và thay đổi đồng thời. Với dữ liệu ở quy mô lớn, bổ sung benchmark riêng cho chèn/xóa, quét mảng, số lần cấp phát và cache locality.

## 18. Bài tập tình huống

**Bài tập 1 — Chèn ở đầu.** Mảng `[A, B, C, D]` có tham chiếu ghi nhớ `index=2` để tìm C. Chèn X vào vị trí 1. C hiện ở đâu? `index=2` hiện trỏ gì?

*Đáp án:* Kết quả `[A, X, B, C, D]`. C chuyển sang index 3; index 2 trỏ B. Muốn tìm C một cách ổn định, dùng ID và tra cứu lại.

**Bài tập 2 — Hai kiểu xóa.** Từ `[A, B, C, D]`, hãy xóa B bằng hai cách: giữ thứ tự và swap-remove. Dòng cuối cùng nằm ở đâu?

*Đáp án:* Xóa giữ thứ tự → `[A, C, D]`, D ở index 2. Swap-remove → `[A, D, C]`, D ở index 1. Cả hai đều loại đúng B nhưng có hợp đồng thứ tự khác nhau.

**Bài tập 3 — Stable sort.** Cho `[A(2), B(1), C(2), D(1)]`. Nếu stable sort tăng dần theo giá trị, kết quả là gì? Có phần tử nào đảm bảo ở index cũ không?

*Đáp án:* `[B(1), D(1), A(2), C(2)]`. Trong nhóm cùng giá trị, B vẫn trước D và A vẫn trước C. Không có bảo đảm chung rằng một phần tử giữ nguyên index.

**Bài tập 4 — Lỗi SoA.** Ba cột `id`, `x`, `vx` có cùng 100 hàng. Một hàm xóa entity thứ 20 bằng swap-remove nhưng chỉ sửa cột `id` và `x`. Điều gì có thể xảy ra?

*Gợi ý:* Entity tại hàng 20 có `vx` của một thực thể khác. Hệ thống mô phỏng tiếp tục chạy nhưng dùng vận tốc sai. Cần chuyển **tất cả các cột liên quan** cùng một phép hoán vị.

**Bài tập 5 — Handle cũ.** Slot 9 thuộc E-A generation 4; E-A bị xóa, sau đó slot 9 thuộc E-B generation 5. Vì sao `(9,4)` phải bị từ chối, dù `9` là một chỉ mục còn tồn tại?

*Gợi ý:* Slot đã được dùng lại. Chỉ kiểm tra chỉ mục trong phạm vi là không đủ để xác định đúng danh tính và vòng đời.

**Bài tập 6 — Chọn cấu trúc.** Một game cập nhật vị trí của 500.000 entity mỗi khung hình, xóa/thêm một số entity sau mỗi frame, và không yêu cầu giữ thứ tự entity. Bạn chọn ưu tiên nào? Điều gì cần đo trước khi đổi từ AoS sang SoA?

*Gợi ý:* Cân nhắc mảng dense + swap-remove, ID/handle có kiểm tra và giai đoạn áp dụng thay đổi cấu trúc rõ ràng. Đo throughput duyệt, cache misses, chi phí chèn/xóa, bộ nhớ, số lần truy vấn ngẫu nhiên và đặc điểm CPU. Đừng dự đoán SIMD chỉ từ kiểu mảng.

## 19. Ghi nhớ

- **Chèn, xóa và sắp xếp có thể làm thay đổi vị trí phần tử** dù danh tính logic không thay đổi. Không dùng index làm ID lâu dài nếu không có hợp đồng bảo đảm rõ ràng.
- **Xóa giữ thứ tự** thường dịch các phần tử phía sau; **swap-remove** xóa nhanh bằng cách đưa phần tử cuối về vị trí trống, nhưng làm đổi thứ tự.
- **Stable sort** chỉ bảo toàn thứ tự tương đối giữa các phần tử có khóa bằng nhau, không bảo toàn index hay địa chỉ.
- **Slot cố định** giảm dịch chuyển nhưng tạo lỗ trống; **handle có generation** giúp phát hiện nhiều tham chiếu cũ khi slot bị tái sử dụng.
- **AoS/SoA, ECS và xử lý theo lô** cần di chuyển mọi cột nhất quán và tách thời điểm thay đổi cấu trúc khỏi thời điểm đọc/duyệt khi dữ liệu được chia sẻ.
- **ID ổn định + ánh xạ ID → vị trí hiện tại** thường là cách tách quan hệ logic khỏi bố trí vật lý. Tối ưu bộ nhớ, locality và SIMD chỉ sau khi đã xác minh tính đúng và đo workload thực tế.

**Câu hỏi chốt:** Khi bạn chèn, xóa hoặc sắp xếp một tập dữ liệu, những nơi nào đang giữ **chỉ mục, địa chỉ, handle hoặc thứ tự** của nó — và bằng cơ chế nào bạn bảo đảm chúng không âm thầm trỏ sang bản ghi khác?
