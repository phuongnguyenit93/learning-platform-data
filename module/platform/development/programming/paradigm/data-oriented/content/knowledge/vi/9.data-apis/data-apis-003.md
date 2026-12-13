# Trả về giá trị mới so với sửa dữ liệu do bên gọi sở hữu

Trong **DATA_ORIENTED_PROGRAMMING**, API là ranh giới mà qua đó dữ liệu đi vào và kết quả đi ra khỏi một phép xử lý. Hai chữ ký hàm có thể thực hiện cùng phép tính nhưng mang hợp đồng sở hữu rất khác nhau: **trả về một giá trị mới** hoặc **sửa trực tiếp dữ liệu do bên gọi sở hữu**. Lựa chọn này ảnh hưởng đến tính dễ hiểu của chương trình, nguy cơ thay đổi trạng thái ngoài ý muốn, khả năng kiểm thử, tính cục bộ bộ nhớ và chi phí cấp phát.

Bài này thuộc chương **API dữ liệu**. Ta sẽ tập trung vào việc mô tả hợp đồng rõ ràng: ai giữ tham chiếu, ai được quyền ghi, giá trị cũ có còn nguyên, điều gì xảy ra khi có lỗi và khi nào việc sửa tại chỗ là lựa chọn hợp lý. Tư duy lấy dữ liệu làm trung tâm không bắt buộc mọi thao tác phải tạo bản sao; nó đòi hỏi **quyền sở hữu và tác dụng của mỗi phép biến đổi phải được nhìn thấy ở giao diện**. Từ đó mới cân nhắc hiệu năng của xử lý theo lô, dữ liệu liên tiếp, ECS và SIMD.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt API **trả kết quả mới** (*return-new-value*) với API **sửa tại chỗ** (*in-place mutation*) bằng hành vi quan sát được.
- Giải thích lỗi do *aliasing* khi có nhiều tham chiếu tới cùng đối tượng hoặc vùng nhớ có thể ghi.
- Viết hợp đồng đầu vào, đầu ra, quyền sở hữu, tiền điều kiện và trạng thái sau lỗi cho cả hai loại API.
- Cài đặt hai phiên bản của cùng phép biến đổi trên `Float64Array` trong TypeScript; kiểm tra rằng phiên bản tạo mới không làm đổi đầu vào và phiên bản sửa tại chỗ chỉ ghi khi dữ liệu hợp lệ.
- Đánh giá lợi ích và giới hạn của chia sẻ cấu trúc, copy-on-write, chuyển quyền sở hữu và dữ liệu bất biến.
- Chọn cách thiết kế theo mẫu truy cập thực tế, số lượng phần tử và phép đo hiệu năng.

## 2. Một phép tính, hai loại cam kết

Giả sử có dãy số đo cảm biến `[10, 20, 30]` và cần nhân mỗi giá trị với hệ số `2`.

**API tạo kết quả mới**:

```text
input  = [10, 20, 30]
output = scaledCopy(input, 2)  -> [20, 40, 60]

input vẫn là [10, 20, 30]
output là một vùng dữ liệu độc lập
```

**API sửa tại chỗ**:

```text
input = [10, 20, 30]
scaleInPlace(input, 2)

input trở thành [20, 40, 60]
không tạo dãy kết quả độc lập
```

Hai API đều có thể tính đúng phép nhân. Khác biệt là **tác dụng lên dữ liệu người gọi đang sở hữu**. Nếu một bước khác còn cần giá trị `[10, 20, 30]`, việc gọi `scaleInPlace` có thể phá hỏng giả định của bước đó. Nếu chỉ cần kết quả mới và đang xử lý nhiều triệu số đo, `scaledCopy` có thể cấp phát bộ đệm lớn không cần thiết.

Vì vậy, khi thiết kế API, cần trả lời hai câu hỏi tách biệt:

1. **Giá trị trả về hoặc trạng thái sau khi gọi phải đúng thế nào?** Đây là hợp đồng tính toán.
2. **Những giá trị nào được phép thay đổi do lời gọi này?** Đây là hợp đồng quyền sở hữu và tác dụng phụ.

Không thể suy ra câu thứ hai chỉ từ tên kiểu `number[]`. Cần ghi rõ trong tài liệu, chữ ký, tên hàm và kiểm thử.

## 3. Aliasing: nguồn gốc của sự thay đổi ngầm

Trong JavaScript và nhiều ngôn ngữ khác, biến chứa tham chiếu tới object, mảng hoặc buffer. Hai biến có thể trỏ đến **cùng một dữ liệu**:

```ts
const measurements = [10, 20, 30];
const cached = measurements; // Không tạo bản sao

measurements[0] = 99;
console.log(cached[0]); // 99
```

`cached` không phải một snapshot. Nếu một API giữ tham chiếu tới mảng rồi caller sửa mảng, API sẽ thấy dữ liệu thay đổi mà không có lệnh cập nhật qua giao diện của nó. Ngược lại, nếu API trả chính mảng nội bộ, caller có thể sửa trạng thái của mô-đun mà không qua quy tắc kiểm tra.

```mermaid
flowchart LR
    A["Biến phía caller"] --> B["Mảng / bộ đệm<br/>có thể ghi"]
    C["Biến trong mô-đun"] --> B
    D["Một consumer khác"] --> B
```

Aliasing **không mặc nhiên là lỗi**. Chia sẻ tham chiếu là bình thường khi dữ liệu thật sự bất biến, khi chỉ có một chủ sở hữu được ghi hoặc khi có cơ chế đồng bộ phù hợp. Lỗi xuất hiện khi **quyền ghi không được xác định rõ**, dẫn đến cập nhật ngoài dự kiến.

| Hợp đồng sở hữu | Ai được ghi? | Điều kiện an toàn |
| --- | --- | --- |
| **Giá trị mới độc lập** | Caller có thể sửa kết quả, không làm thay đổi đầu vào hoặc trạng thái cũ | API không trả alias có thể ghi tới dữ liệu gốc |
| **Đầu vào chỉ đọc** | Không ai được sửa đầu vào trong lúc xử lý; hàm chỉ đọc | Những bên khác cũng tuân thủ hợp đồng hoặc có snapshot bất biến |
| **Đầu vào thuộc quyền ghi độc quyền của caller** | API được caller cho phép sửa đúng vùng dữ liệu đã chỉ định | Không có consumer khác cần nhìn giá trị cũ trong lúc/ sau khi sửa |
| **Chuyển quyền sở hữu** | Bên nhận tiếp quản quyền sử dụng theo cơ chế chuyển giao | Bên gửi không tiếp tục truy cập/ghi khi giao thức cấm |
| **Dữ liệu chia sẻ có đồng bộ** | Nhiều bên có thể ghi theo quy tắc phối hợp | Cần bảo vệ nhất quán và giải quyết tranh chấp; chỉ có API rõ ràng là chưa đủ |

Trong TypeScript, `readonly` và `ReadonlyArray` giúp diễn đạt ý định chỉ đọc **ở thời điểm kiểm tra kiểu**, nhưng không biến mảng JavaScript thành bất biến tại runtime. Với typed array như `Float64Array`, chữ ký tham số cũng không tự bảo đảm các bên khác không sửa cùng vùng nhớ.

## 4. API cho dữ liệu nghiệp vụ: giá trị mới và sửa một đối tượng

Ví dụ một tác vụ có ID, tiêu đề và mức ưu tiên. Để đổi tiêu đề, ta có thể xây API theo hai cách.

```ts
type Task = Readonly<{
  id: string;
  title: string;
  priority: number;
}>;

function withTitle(task: Task, rawTitle: string): Task {
  const title = rawTitle.trim();
  if (title.length === 0) {
    throw new RangeError("Tiêu đề không được rỗng");
  }
  return { ...task, title }; // tạo bản ghi mới
}

type MutableTask = {
  id: string;
  title: string;
  priority: number;
};

function setTitleInPlace(task: MutableTask, rawTitle: string): void {
  const title = rawTitle.trim();
  if (title.length === 0) {
    throw new RangeError("Tiêu đề không được rỗng");
  }
  task.title = title; // sửa đúng object do caller truyền vào
}

const oldTask: Task = { id: "T-1", title: "Cũ", priority: 2 };
const newTask = withTitle(oldTask, "Mới");
console.log(oldTask.title); // "Cũ"
console.log(newTask.title); // "Mới"

const ownedTask: MutableTask = { id: "T-2", title: "Cũ", priority: 2 };
const alias = ownedTask;
setTitleInPlace(ownedTask, "Mới");
console.log(alias.title); // "Mới": alias nhìn thấy thay đổi
```

`withTitle` có thể được dùng trong một chuỗi biến đổi và để lại bản ghi trước đó cho undo/redo hoặc so sánh. `setTitleInPlace` phù hợp khi caller nắm quyền cập nhật đối tượng này, muốn giữ nguyên danh tính tham chiếu và biết rằng các alias sẽ nhìn thấy kết quả sửa.

Ví dụ chỉ có các trường nguyên thủy. Với một `Task` chứa `labels: string[]` hoặc `metadata: { ... }`, toán tử `{ ...task }` chỉ **sao chép nông**: bản ghi mới có thể tiếp tục chia sẻ các nhánh có thể sửa. Nếu hợp đồng yêu cầu hai giá trị độc lập hoàn toàn, phải sao chép bảo vệ hoặc dùng cấu trúc con bất biến; nếu thay đổi một nhánh lồng thì tạo bản sao tại **từng tầng trên đường thay đổi**. Việc trả object mới ở mức gốc **không tự bảo đảm** mọi dữ liệu lồng bên trong đã độc lập.

## 5. Ví dụ đầy đủ: hai API cho `Float64Array`

Với dữ liệu số liên tiếp, sự khác biệt về chi phí đặc biệt rõ. Ta viết hai hàm cùng thực hiện phép biến đổi `x → x × factor`:

- `scaledCopy(input, factor)` trả về **buffer mới**, không thay đổi dữ liệu đầu vào.
- `scaleInPlace(input, factor)` sửa **chính buffer đầu vào**, không trả một bản sao.

Hợp đồng minh họa: hệ số và các phần tử phải là số hữu hạn; **mọi kết quả phép nhân** cũng phải hữu hạn trong miền `number` của JavaScript. Nếu có lỗi, cả hai API trả lỗi có cấu trúc. Với `scaleInPlace`, hàm kiểm tra **tất cả** phần tử trước khi ghi, để lỗi dữ liệu dự kiến không để lại kết quả biến đổi dở dang.

### 5.1. Định nghĩa kết quả và bước kiểm tra chung

```ts
type ScaleError = Readonly<{
  code: "INVALID_FACTOR" | "INVALID_READING" | "NON_FINITE_RESULT";
  index?: number;
}>;

type ScaleCopyResult =
  | Readonly<{ ok: true; value: Float64Array }>
  | Readonly<{ ok: false; error: ScaleError }>;

type ScaleMutationResult =
  | Readonly<{ ok: true }>
  | Readonly<{ ok: false; error: ScaleError }>;

function validateScale(
  input: Float64Array,
  factor: number
): ScaleError | null {
  if (!Number.isFinite(factor)) {
    return { code: "INVALID_FACTOR" };
  }

  for (let i = 0; i < input.length; i++) {
    const value = input[i];
    if (!Number.isFinite(value)) {
      return { code: "INVALID_READING", index: i };
    }
    if (!Number.isFinite(value * factor)) {
      return { code: "NON_FINITE_RESULT", index: i };
    }
  }
  return null;
}
```

Trong ví dụ này, `Float64Array` đã được tạo và có đúng hình dạng typed array mà hàm yêu cầu. Nếu nhận JSON/CSV ngoài hệ thống, bước giải mã từ `unknown` và kiểm tra cấu trúc phải diễn ra ở biên trước khi tạo typed array. Việc xây `Float64Array` từ những giá trị không hợp lệ đôi khi có thể **chuyển kiểu hoặc mất thông tin**; API bên ngoài cần quyết định rõ chính sách đó.

### 5.2. Trả về bộ đệm mới

```ts
function scaledCopy(
  input: Float64Array,
  factor: number
): ScaleCopyResult {
  const error = validateScale(input, factor);
  if (error !== null) return { ok: false, error };

  const value = new Float64Array(input.length);
  for (let i = 0; i < input.length; i++) {
    value[i] = input[i] * factor;
  }

  return { ok: true, value };
}
```

`scaledCopy` thực hiện phép tính trên từng phần tử và tạo một buffer riêng. Caller giữ quyền sở hữu đầu vào; bên nhận kết quả có thể sửa buffer đầu ra mà không làm thay đổi input. Hàm có thể được xem là một phép biến đổi thuần **theo giá trị quan sát được** khi dữ liệu đầu vào không bị nơi khác sửa đồng thời, mặc dù bản thân hàm vẫn dùng biến cục bộ và bộ đệm mutable để tạo kết quả.

### 5.3. Sửa bộ đệm đã được caller cấp

```ts
function scaleInPlace(
  input: Float64Array,
  factor: number
): ScaleMutationResult {
  // Pha kiểm tra: chưa ghi bất kỳ phần tử nào.
  const error = validateScale(input, factor);
  if (error !== null) return { ok: false, error };

  // Pha cập nhật: caller đã cấp quyền sửa trực tiếp buffer này.
  for (let i = 0; i < input.length; i++) {
    input[i] *= factor;
  }
  return { ok: true };
}
```

Hàm không cấp phát buffer kết quả, nhưng có **tác dụng phụ được công bố**: mọi nơi đang giữ cùng vùng dữ liệu có thể nhìn thấy các giá trị mới. Vì vậy, tiền điều kiện của API là caller **kiểm soát quyền ghi** và không cho consumer khác cần snapshot cũ đọc/ghi buffer trong lúc thực hiện. Nếu view hoặc worker khác có thể sửa vùng nhớ giữa hai pha, việc kiểm tra trước chưa đủ để bảo đảm kết quả nhất quán. Với chia sẻ đồng thời phải dùng giao thức đồng bộ hoặc snapshot riêng.

### 5.4. Thử hai hợp đồng trên cùng dữ liệu

```ts
const source = new Float64Array([1, 2, 3]);
const copied = scaledCopy(source, 2);

if (copied.ok) {
  console.log([...copied.value]); // [2, 4, 6]
  console.log([...source]);       // [1, 2, 3]
  copied.value[0] = 99;
  console.log(source[0]);        // 1: output không alias input
}

const owned = new Float64Array([1, 2, 3]);
const borrowedView = owned.subarray(0, 2);
console.log(scaleInPlace(owned, 2)); // { ok: true }
console.log([...owned]);            // [2, 4, 6]
console.log([...borrowedView]);     // [2, 4]: view thấy thay đổi

const risky = new Float64Array([1, Number.MAX_VALUE]);
const before = [...risky];
const failed = scaleInPlace(risky, 2);
console.log(failed);
// { ok: false, error: { code: "NON_FINITE_RESULT", index: 1 } }
console.log([...risky]); // bằng before: không cập nhật một phần
```

Việc kiểm tra toàn bộ dãy trước khi ghi là một lựa chọn có chủ đích để bảo đảm **không sửa dữ liệu khi gặp lỗi kiểm tra dự kiến**, với giả định không có tác nhân khác thay đổi buffer trong lúc gọi. Nếu yêu cầu tốc độ tối đa và đầu vào đã được kiểm tra từ trước, có thể thiết kế một API chuyên biệt không lặp bước kiểm tra; điều kiện sử dụng và trách nhiệm bảo đảm tính hợp lệ khi đó phải được biểu diễn công khai.

## 6. Thiết kế chữ ký hàm sao cho người gọi khó hiểu nhầm

| Thuộc tính | API trả giá trị mới | API sửa tại chỗ |
| --- | --- | --- |
| Chữ ký điển hình | `transform(input): Result<Output>` | `transformInPlace(buffer): Result<void>` |
| Tác động tới input | Cam kết không sửa input | Được phép sửa những trường/buffer đã nêu |
| Danh tính đầu ra | Giá trị hoặc buffer mới; có thể chia sẻ nhánh **bất biến** theo hợp đồng | Vẫn là object/buffer ban đầu |
| Ai sở hữu kết quả? | Caller của hàm sở hữu kết quả được trả | Caller tiếp tục sở hữu vùng dữ liệu đã sửa |
| Hành vi với alias | Không làm thay đổi giá trị cũ do các alias nhìn thấy, nếu không rò rỉ nhánh mutable | Mọi alias cùng bộ nhớ có thể quan sát thay đổi |
| Lỗi trong quá trình xử lý | Không công bố một kết quả nửa hoàn chỉnh | Phải công bố rõ **có thể sửa một phần** hay cam kết không sửa khi lỗi |
| Bộ nhớ tạm | Thường tốn thêm dung lượng cho đầu ra | Có thể tiết kiệm cấp phát khi sửa đúng vùng nhớ |
| Cách kiểm thử | So sánh đầu ra và xác nhận input giữ nguyên | So sánh nội dung buffer trước/sau và kiểm tra phạm vi sửa |

Một số nguyên tắc đặt tên và tài liệu:

- Dùng tên gợi ý rõ tác dụng, ví dụ `sortedTasks`/`sortTasksInPlace`, `withTitle`/`setTitleInPlace`. Quy ước tên khác nhau giữa ngôn ngữ và dự án; điều quan trọng là **nhất quán và được ghi trong hợp đồng**.
- Với API sửa tại chỗ, nêu vùng dữ liệu có thể thay đổi: chỉ giá trị phần tử, cả thứ tự, hay cả kích thước danh sách. Ví dụ `sort` thay đổi **thứ tự phần tử** nhưng không nhất thiết thay đổi các object được tham chiếu.
- Phân biệt kết quả **trả dữ liệu** với kết quả **trả trạng thái thành công/lỗi**. Một hàm `void` trong TypeScript có thể vẫn sửa dữ liệu; thiếu giá trị trả về không có nghĩa là hàm thuần.
- Ghi giới hạn áp dụng của `readonly` hoặc `const`: đó không tự động là bất biến sâu và không chứng minh quyền sở hữu độc quyền.

## 7. Các biến thể trung gian: view, copy-on-write và chuyển quyền sở hữu

Không phải mọi API đều nằm ở đúng hai cực “sao chép toàn bộ” và “sửa trên object đang chia sẻ”.

### 7.1. View dùng chung bộ nhớ khác bản sao độc lập

```ts
const all = new Float64Array([10, 20, 30, 40]);

const view = all.subarray(1, 3);
view[0] = 99;
console.log(all[1]); // 99 — cùng buffer

const copy = all.slice(1, 3);
copy[0] = 7;
console.log(all[1]); // 99 — copy có buffer riêng
```

Một hàm trả `subarray` có thể rất nhanh vì chỉ tạo **view**. Nhưng nếu API quảng bá đó là một “snapshot độc lập”, hợp đồng là sai. Với typed array có phần tử, `Object.freeze` thường không phải cơ chế thích hợp để biến chính vùng nhớ thành bất biến; phải dùng quyền sở hữu, trả bản sao hoặc API chỉ đọc có kiểm soát.

### 7.2. Chia sẻ phần bất biến và copy-on-write

Một cấu trúc dữ liệu *persistent* có thể trả gốc mới và chia sẻ các nhánh thật sự bất biến với phiên bản cũ. Đây vẫn là **API trả giá trị mới**, dù không sao chép toàn bộ đồ thị đối tượng. *Copy-on-write* trì hoãn tạo bản sao cho tới lúc cần sửa một phần đang được chia sẻ. Hai cách đều đòi hỏi cơ chế bảo đảm không sửa vào nhánh mà phiên bản cũ còn dùng.

Đối với cây chứa object lồng mutable, chỉ sao chép gốc bằng toán tử spread không bảo đảm an toàn. Cần tạo lại các nút trên đường cập nhật và không để các phần tử lồng bị sửa qua alias khác.

### 7.3. Chuyển quyền sở hữu

Một số môi trường hỗ trợ **chuyển quyền sở hữu buffer** cho worker hoặc thành phần khác mà không cần sao chép toàn bộ. Ví dụ, truyền `ArrayBuffer` trong danh sách chuyển giao của `postMessage` có thể làm buffer nguồn bị tách khỏi phía gửi theo ngữ nghĩa API; phía gửi phải ngừng dùng buffer đó. Đây không phải “chia sẻ rồi cùng sửa”: quyền sở hữu được **chuyển**.

Ngược lại, `SharedArrayBuffer` dùng cho chia sẻ bộ nhớ thực sự giữa các worker và yêu cầu phối hợp truy cập phù hợp. Không nên coi việc đặt tên một tham số là `readonly` như bằng chứng tránh được tranh chấp trên vùng nhớ chia sẻ.

## 8. Lỗi và tính nguyên tử của phép sửa

Khi API trả giá trị mới, nếu phát hiện lỗi trước khi trả kết quả thì thường dễ giữ giá trị cũ nguyên vẹn. Với API sửa tại chỗ, nếu lỗi xuất hiện sau vài bước cập nhật, caller có thể nhận dữ liệu **nửa cũ nửa mới**. Đây là khác biệt lớn về hợp đồng.

Xét một hàm tính chuẩn hóa trên mảng: sau khi sửa 999 phần tử, phần tử thứ 1.000 có giá trị không hợp lệ. Nếu hàm đã ghi 999 phần tử và sau đó ném ngoại lệ, caller cần biết có thể sử dụng mảng đó hay không.

Các lựa chọn thiết kế:

1. **Kiểm tra trước, ghi sau:** như `scaleInPlace` trong ví dụ, phù hợp khi kiểm tra có chi phí hợp lý và đầu vào được sở hữu độc quyền trong lúc gọi.
2. **Tính kết quả vào buffer tạm, rồi công bố/chuyển đổi:** tăng chi phí bộ nhớ, có thể đơn giản hóa hành vi lỗi; bước công bố vẫn phải được thiết kế nhất quán với môi trường có đọc đồng thời.
3. **Cho phép sửa một phần:** hữu ích trong tác vụ streaming/batch dài, nhưng API phải trả rõ số phần tử đã xử lý, vị trí lỗi và chính sách thử lại.
4. **Giao dịch hoặc cơ chế hoàn tác:** khi cập nhật nhiều cấu trúc liên quan, chỉ kiểm tra dữ liệu không đủ; cần giao thức đảm bảo tính nhất quán của tất cả thay đổi.

“Kiểm tra rồi ghi” **không tự mang tính nguyên tử đa luồng**. Nếu có tác nhân khác đồng thời sửa bộ nhớ hoặc quan sát các phần tử giữa lúc hàm đang cập nhật, reader vẫn có thể thấy trạng thái trung gian. Tính nguyên tử theo quan sát của hệ thống cần được định nghĩa riêng bằng khóa, phiên bản, công bố snapshot hoặc cơ chế đồng bộ tương ứng.

## 9. Tách API biến đổi khỏi I/O và luồng điều phối

Một dịch vụ thu thập số liệu có thể nhận payload ngoài, giải mã, thực hiện phép biến đổi và ghi kết quả. Nếu phần đọc tệp, chuyển kiểu, nhân số đo và ghi database đều nằm trong một hàm `processAll()`, rất khó biết dữ liệu nào có thể bị sửa.

```mermaid
flowchart LR
    A["HTTP / CSV<br/>unknown"] --> B["Giải mã và kiểm tra"]
    B --> C["Snapshot số đo"]
    C --> D{"Quyền sở hữu"}
    D -->|"Cần giữ giá trị gốc"| E["scaledCopy<br/>buffer mới"]
    D -->|"Độc quyền và không cần bản cũ"| F["scaleInPlace<br/>sửa buffer"]
    E --> G["Điều phối lưu / xuất"]
    F --> G
```

Lựa chọn `scaledCopy` hay `scaleInPlace` phụ thuộc vào **hợp đồng sở hữu của snapshot**, không phụ thuộc tên công nghệ đọc/ghi. Khi I/O được tách ra, phép biến đổi có thể dùng lại trong HTTP, xử lý file, job theo lô hoặc kiểm thử mà không cần mở kết nối.

Nếu kết quả phải được lưu, ranh giới giao dịch của database vẫn cần được thiết kế riêng. Việc tạo một mảng mới trong RAM không bảo đảm dữ liệu đã ghi được nhất quán khi có hai yêu cầu cùng cập nhật một thực thể.

## 10. Hiệu năng và cách bố trí dữ liệu

Với `n` phần tử số, cả hai cách nhân hệ số đều cần duyệt dữ liệu và thực hiện khoảng `n` phép nhân. Khác biệt chính là cách cấp phát và lưu trữ:

| Cách | Thời gian theo mô hình | Bộ nhớ thêm cho đầu ra | Hệ quả thực tế |
| --- | --- | --- | --- |
| `scaledCopy` | Thường `O(n)` | `O(n)` phần tử | Đọc nguồn và ghi buffer khác; dễ giữ bản gốc |
| `scaleInPlace` | Thường `O(n)` | `O(1)` cho chính phép nhân | Đọc và ghi cùng buffer; cần quyền ghi phù hợp |
| Dùng `subarray` | Thường `O(1)` để tạo view | `O(1)` metadata | Không sao chép số liệu; alias vẫn dùng chung vùng nhớ |
| Persistent structure | Tùy cấu trúc và phép cập nhật | Chỉ các phần thay đổi, nhưng có overhead nút | Giữ phiên bản cũ mà không nhất thiết copy toàn bộ |

Trong hai hàm minh họa, **bước kiểm tra đầy đủ** còn duyệt dữ liệu một lần trước phép nhân. Do đó, số lần duyệt thực tế là hai, chứ không phải một. Với workload đã được xác thực và có bảo đảm quyền sở hữu, có thể cân nhắc API chuyên dụng bỏ bước kiểm tra lặp nếu thay đổi hợp đồng được công bố rõ.

Các yếu tố liên quan đến lập trình lấy dữ liệu làm trung tâm:

- **Tính cục bộ:** `Float64Array` đặt các giá trị số liên tiếp trong bộ đệm, thuận lợi cho CPU duyệt tuần tự. Một cây object nhiều con trỏ có thể gây cache miss dù không cần copy toàn bộ khi cập nhật.
- **AoS và SoA:** nếu xử lý nhiều bản ghi `{ id, temperature, humidity }` nhưng chỉ đổi `temperature`, lưu cột nhiệt độ thành mảng số (*structure of arrays*) có thể giúp tránh đọc các trường không liên quan. Việc chuyển từ AoS sang SoA cũng có chi phí và cần hợp đồng nhất quán chỉ số.
- **Batch processing:** một lô có quyền sở hữu riêng có thể được sửa tại chỗ rồi công bố thành snapshot. Nếu từng hàm trong pipeline đều copy toàn bộ lô, chi phí cấp phát có thể vượt chi phí tính toán.
- **SIMD:** phép nhân cùng hệ số trên mảng số liên tiếp có thể phù hợp với vector hóa, tùy runtime và công cụ biên dịch. Dùng API in-place hoặc trả mới không **tự động** quyết định SIMD; bố trí dữ liệu và cách thực thi cũng quan trọng.
- **ECS:** trong Entity Component System, những hệ thống cập nhật các cột component cần quy ước hệ nào có quyền ghi, thứ tự cập nhật và lúc nào hệ khác có thể đọc. Snapshot bất biến thuận tiện cho ranh giới giữa các pha; sửa tại chỗ có thể phù hợp trong một pha sở hữu độc quyền dữ liệu.

Để lựa chọn dựa trên bằng chứng, đo thời gian mỗi lượt, throughput, số byte được cấp phát, áp lực GC, cache miss và độ trễ p95/p99 trên số phần tử đại diện. Đừng chỉ benchmark một hàm nhân: hãy đo cả chi phí chuẩn hóa đầu vào, tạo bản sao, luân chuyển qua worker và xử lý tiếp theo.

## 11. Kiểm thử cả kết quả lẫn quyền sở hữu

Các test cần xác minh **đầu ra toán học** và **tác động quan sát được tới input**. Một hàm tính đúng `[2,4,6]` nhưng tự sửa mảng của caller khi hợp đồng nói “trả mới” vẫn là API sai.

| Tình huống | `scaledCopy` | `scaleInPlace` |
| --- | --- | --- |
| Dãy `[1, 2, 3]`, hệ số `2` | Trả mảng mới `[2, 4, 6]`; input không đổi | Input trở thành `[2, 4, 6]` |
| Caller sửa phần tử đầu ra | Không ảnh hưởng input | Không có buffer đầu ra độc lập |
| Caller tạo `subarray` trước khi gọi | View vẫn thấy giá trị cũ | View nhìn thấy giá trị mới |
| Hệ số `NaN` hoặc `Infinity` | Trả `INVALID_FACTOR`, không tạo kết quả thành công | Trả `INVALID_FACTOR`, input không đổi |
| Có phần tử `NaN` hoặc `Infinity` | Trả `INVALID_READING` | Trả `INVALID_READING`, input không đổi |
| Phép nhân gây `Infinity` | Trả `NON_FINITE_RESULT` | Trả `NON_FINITE_RESULT`, không ghi dở dang |
| Dãy rỗng | Thành công với buffer rỗng độc lập | Thành công, buffer đầu vào rỗng |
| Caller giữ alias và sửa đồng thời | Không có bảo đảm snapshot nguyên tử nếu nguồn bị sửa trong lúc tính | Vi phạm điều kiện sở hữu độc quyền hoặc cần đồng bộ |

Ví dụ một số kiểm thử đơn giản, dùng các hàm ở mục 5:

```ts
function assert(ok: boolean, message: string): void {
  if (!ok) throw new Error(message);
}

const original = new Float64Array([3, 4]);
const copyResult = scaledCopy(original, 2);
assert(copyResult.ok, "Copy phải thành công");
if (copyResult.ok) {
  assert(copyResult.value !== original, "Phải có buffer mới");
  assert(copyResult.value[0] === 6, "Kết quả tính sai");
  assert(original[0] === 3, "Đầu vào bị thay đổi");
  copyResult.value[0] = 100;
  assert(original[0] === 3, "Đầu ra không được alias đầu vào");
}

const target = new Float64Array([3, 4]);
const view = target.subarray(0, 1);
const mutateResult = scaleInPlace(target, 2);
assert(mutateResult.ok, "In-place phải thành công");
assert(target[0] === 6 && target[1] === 8, "Chưa sửa đúng");
assert(view[0] === 6, "View phải thấy cùng buffer");

const invalid = new Float64Array([3, Number.MAX_VALUE]);
const before = [...invalid];
const failed = scaleInPlace(invalid, 2);
assert(!failed.ok, "Phải phát hiện tràn số");
assert(
  [...invalid].every((value, i) => value === before[i]),
  "Lỗi không được để lại cập nhật một phần"
);
```

Đối với object lồng hoặc Map, thêm test sửa **object con** để phát hiện aliasing do sao chép nông. Đối với API xử lý hàng loạt có chủ đích cho phép cập nhật một phần, kiểm thử rằng trạng thái `processedCount` hoặc `failedIndex` được trả chính xác để caller biết cách thử lại.

## 12. Những lỗi thiết kế thường gặp

1. **Tên hàm ngụ ý trả mới nhưng thực tế sửa input:** ví dụ `sorted(items)` gọi thẳng `items.sort()`; phải dùng bản sao hoặc đổi tên/hợp đồng thành `sortInPlace`.
2. **Coi tham chiếu mới tới object gốc là giá trị mới:** `const result = input` không có tác dụng tách sở hữu. Chỉ thay tên biến không tạo snapshot.
3. **Tạo bản sao nông rồi tuyên bố bất biến sâu:** một nhánh `metadata.tags` còn chung có thể làm giá trị cũ thay đổi sau khi trả.
4. **Cho phép in-place nhưng không nói vùng được sửa:** caller không biết hàm sẽ thay trường, sắp xếp thứ tự, thêm/xóa phần tử hay đổi bộ đệm.
5. **Sửa dở dang rồi trả lỗi chung:** phải chọn chính sách lỗi rõ ràng và kiểm thử hành vi sau thất bại.
6. **Nhầm `readonly` với quyền sở hữu runtime:** kiểu tĩnh không chặn mọi alias, đặc biệt khi dữ liệu đến từ JavaScript thuần, ép kiểu hoặc shared memory.
7. **Trả view dùng chung nhưng mô tả là copy:** `subarray` và `slice` có ngữ nghĩa khác nhau với typed array.
8. **Sao chép quá mức:** nếu dữ liệu đã bất biến và được chia sẻ an toàn, copy tại mọi ranh giới có thể tạo áp lực bộ nhớ không cần thiết.
9. **Tối ưu in-place trước khi thiết kế luồng đọc:** tiết kiệm bộ nhớ có thể đánh đổi khả năng undo, truy vết và cô lập các bước xử lý.
10. **Tưởng in-place tự động nhanh hơn:** lợi ích phụ thuộc băng thông bộ nhớ, độ lớn dữ liệu, cache, GC, tối ưu runtime và chi phí của pipeline hoàn chỉnh.

## 13. Bài tập vận dụng

Một hệ thống phân tích đơn hàng nhận mảng `pricesVnd: Int32Array` gồm giá tiền theo đơn vị đồng và cần áp dụng mức tăng giá theo tỷ lệ phần trăm. Mỗi đợt có thể có hàng triệu phần tử. Kết quả cần dùng trong báo cáo; đôi khi người dùng phải xem lại giá trước khi chỉnh sửa.

1. Đề xuất **hai chữ ký API**: một hàm tạo giá mới để giữ bản cũ và một hàm thay đổi bộ đệm do caller sở hữu. Nêu chính sách làm tròn và miền số an toàn, đặc biệt khi ép kết quả về `Int32Array`.
2. Chỉ ra điều kiện nào phải kiểm tra **trước khi viết** nếu muốn phiên bản in-place không để lại cập nhật dở dang khi gặp lỗi.
3. Viết các test phát hiện aliasing khi caller tạo view bằng `subarray` và khi nhận bản sao bằng `slice`.
4. Thiết kế đường xử lý gồm nhận JSON, xác thực dữ liệu, chuyển sang kiểu số phù hợp, tăng giá, tính tổng và lưu kết quả. Đặt các tác vụ I/O ngoài phép tính thuần.
5. So sánh bộ nhớ tạm, số lần duyệt và khả năng dùng SIMD giữa cách tạo bản sao và sửa tại chỗ trên 5 triệu giá trị. Đề xuất phép đo cụ thể, không suy ra kết luận chỉ từ ký hiệu `O(n)`.
6. Nếu báo cáo cần giữ nguyên dữ liệu của ba phiên bản gần nhất, bạn sẽ dùng snapshot độc lập, persistent structure, copy-on-write hay chuyển quyền sở hữu ở ranh giới nào? Giải thích đánh đổi.

**Tự kiểm tra:** một API được thiết kế đúng khi người gọi biết **những giá trị nào vẫn nguyên**, **những vùng nhớ nào có thể bị sửa**, **ai sở hữu kết quả** và **trạng thái còn lại sau lỗi**. Dùng typed array hay cấu trúc tối ưu không thay thế được hợp đồng đó.

**Ghi nhớ:** trả giá trị mới giúp cô lập đầu vào, dễ ghép phép biến đổi và giữ phiên bản cũ; sửa dữ liệu caller sở hữu có thể giảm cấp phát và phù hợp vòng lặp xử lý nóng. Hãy chọn dựa trên quyền sở hữu, khả năng chia sẻ, chính sách lỗi và mẫu truy cập thực tế, rồi đo trước khi tối ưu batch, tính cục bộ, ECS hoặc SIMD.
