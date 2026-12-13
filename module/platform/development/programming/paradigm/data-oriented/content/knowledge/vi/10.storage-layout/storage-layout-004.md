# BitSet, cờ trạng thái và biểu diễn tập giá trị nhỏ

Trong **DATA_ORIENTED_PROGRAMMING**, cấu trúc lưu trữ nên phản ánh rõ **dữ liệu có miền giá trị nào**, **phép toán nào được thực hiện thường xuyên** và **ai được phép thay đổi dữ liệu**. Với một tập có các phần tử thuộc miền hữu hạn, chẳng hạn những bước học đã hoàn thành hoặc các quyền đang được bật, ta không nhất thiết cần một đối tượng hoặc một chuỗi cho mỗi phần tử. Có thể dùng **mỗi bit để biểu diễn một giá trị đúng/sai**, gom nhiều giá trị vào một từ máy hoặc mảng từ máy.

**BitSet** (tập bit/bitmap) và **bitmask** (mặt nạ bit) là hai biểu diễn quan trọng của cách tiếp cận này. Chúng có thể giảm dung lượng dữ liệu và cho phép phép toán tập hợp bằng thao tác bit. Tuy nhiên, hiệu quả và tính dễ hiểu phụ thuộc vào kích thước miền, mật độ phần tử, cách ánh xạ ID, quy tắc cập nhật, yêu cầu tuần tự hóa và các mẫu truy cập. Bài học thuộc chương **Cấu trúc lưu trữ**, kết nối những quyết định ấy với hợp đồng rõ ràng, trạng thái biến đổi được giới hạn, xử lý theo lô, tính cục bộ, ECS và SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **cờ độc lập**, **trạng thái loại trừ nhau** và **tập các phần tử thuộc một miền hữu hạn**.
- Giải thích cách ánh xạ một chỉ số thành vị trí **từ máy và bit**, cách tính dung lượng, và ý nghĩa của các phép `AND`, `OR`, `XOR`, `NOT`.
- Viết BitSet bằng `Uint32Array` trong TypeScript, có kiểm tra miền chỉ số, thêm/xóa/kiểm tra phần tử, hợp và giao hai tập.
- Nhận diện các bẫy của toán tử bit JavaScript (32 bit có dấu, dịch trái 31 vị trí, số lần dịch, `BigInt`).
- So sánh bitset với `Set`, mảng boolean, danh sách chỉ số và cấu trúc tập thưa theo mật độ và cách truy cập.
- Xác định khi nào cần bitmap theo hàng/theo cột, hợp đồng phiên bản ánh xạ ID và chiến lược đọc/ghi an toàn.

## 2. Bắt đầu từ hợp đồng: ta đang biểu diễn cái gì?

Ba bài toán bên dưới đều có thể nhắc tới “trạng thái”, nhưng **không có cùng mô hình**:

| Bài toán | Ngữ nghĩa | Biểu diễn có thể chọn |
| --- | --- | --- |
| Một đơn hàng **hoặc** đang chờ, **hoặc** đã giao, **hoặc** đã hủy | Chỉ một trong những biến thể loại trừ nhau tại một thời điểm | `enum`, sealed type/discriminated union; có thể có payload riêng |
| Người dùng có quyền `READ`, `WRITE`, `EXPORT` độc lập | Nhiều lựa chọn có thể đồng thời bật | Các cờ bit trong một bitmask |
| Sinh viên đã hoàn thành những mục tiêu nào trong 128 mục tiêu được đánh số | Một **tập con** của miền chỉ số `0..127` | BitSet gồm 128 bit |

Nếu dùng ba cờ `isPending`, `isDelivered`, `isCancelled` cho đơn hàng, ta có thể vô tình tạo ra trạng thái vừa giao vừa hủy. **Bitmask không tự ngăn các tổ hợp bất hợp lệ**. Với trường hợp chỉ được có đúng một trạng thái, hãy biểu diễn bằng một mã trạng thái hoặc kiểu tổng có kiểm soát chuyển trạng thái. Dùng bitmask khi các thuộc tính thực sự **có thể kết hợp**, hoặc khi hợp đồng định nghĩa rõ tập tổ hợp hợp lệ.

Với BitSet, phải xác định một ánh xạ ổn định:

- Miền có `N` vị trí, chỉ số hợp lệ là số nguyên từ `0` đến `N - 1`.
- Bit `i` bằng `1` khi phần tử ở vị trí `i` **có mặt** trong tập; bằng `0` khi **vắng mặt**.
- Hai bitset chỉ có thể lấy hợp/giao trực tiếp nếu chúng dùng **cùng miền và cùng quy tắc ánh xạ chỉ số**.
- Nếu chỉ số `7` hôm nay là “Đọc tài liệu” nhưng ngày mai đổi thành “Làm quiz”, một bitmap cũ sẽ bị diễn giải sai nếu không có phiên bản schema hoặc quy tắc di chuyển dữ liệu.

BitSet biểu diễn một tập **không có thứ tự và không chứa trùng lặp**. Nếu phải ghi lại thứ tự hoàn thành, số lần thực hiện hoặc thời gian hoàn thành, cần dữ liệu bổ sung; một bit duy nhất không lưu được những thông tin đó.

## 3. Cơ chế đóng gói bit: vị trí, mặt nạ và dung lượng

Giả sử có 10 mục tiêu được đánh số `0..9`. Dãy bit sau biểu thị các mục tiêu `0`, `3`, `8` đã hoàn thành:

```text
Chỉ số:      9 8 7 6 5 4 3 2 1 0
Giá trị:     0 1 0 0 0 0 1 0 0 1
                                   ^
                        bit 0 là bit thấp nhất
```

Ta quy ước **bit thấp nhất là bit 0** của từ máy. Với một từ 32 bit:

```text
wordIndex = floor(i / 32)
bitOffset = i mod 32
mask      = 1 << bitOffset
```

Ví dụ:

| Chỉ số `i` | `wordIndex` | `bitOffset` | Mặt nạ tương ứng |
| ---: | ---: | ---: | --- |
| 0 | 0 | 0 | bit 0 trong từ 0 |
| 7 | 0 | 7 | bit 7 trong từ 0 |
| 31 | 0 | 31 | bit cao nhất trong từ 0 |
| 32 | 1 | 0 | bit thấp nhất trong từ 1 |
| 63 | 1 | 31 | bit cao nhất trong từ 1 |
| 64 | 2 | 0 | bit thấp nhất trong từ 2 |

Với `N` phần tử, cần `W = ceil(N / 32)` từ `Uint32`. Dung lượng phần **giá trị bit được đóng gói** là `4 × ceil(N / 32)` byte, không tính thông tin quản lý mảng, allocator hay đối tượng bao ngoài. Nếu dùng đúng `N = 128`, cần bốn từ, tương đương **16 byte** dữ liệu bit. Với `N = 130`, cần năm từ (**20 byte**); 30 bit cao của từ cuối không có ý nghĩa và phải được giữ bằng 0 hoặc được che khi thực hiện phép `NOT`.

So sánh với `boolean[]` hoặc `Set<number>` trong JavaScript phải dựa trên đo đạc thực tế: mỗi phần tử của mảng hoặc entry của Set **không có kích thước cố định bằng 1 byte**, do biểu diễn nội bộ phụ thuộc runtime. Công thức trên mô tả rõ **dung lượng payload của Uint32Array**, không phải tổng resident memory của toàn bộ chương trình.

### Những phép toán bit cần nhớ

| Phép toán | Ý nghĩa trên cờ/tập bit | Ví dụ |
| --- | --- | --- |
| `x & mask` | Kiểm tra bit; bằng 0 nghĩa là bit chưa bật | Kiểm tra quyền `READ` |
| `x | mask` | Bật những bit trong mask, giữ các bit khác | Thêm mục tiêu đã hoàn thành |
| `x & ~mask` | Xóa những bit trong mask | Gỡ quyền `EXPORT` |
| `x ^ mask` | **Đảo** những bit trong mask | Toggle cờ khi thực sự muốn đảo |
| `A | B` | Hợp hai tập trên cùng miền | Hoàn thành ở đợt A **hoặc** B |
| `A & B` | Giao hai tập | Hoàn thành ở **cả** hai đợt |
| `A & ~B` | Hiệu tập `A \ B` | Có trong A nhưng không có trong B |

Khi xử lý tập lớn, các phép này được áp dụng **từng từ** chứ không chỉ lên một số 32 bit. Phép OR cho hợp có thể xử lý 32 phần tử logic trong một thao tác bit của từ 32 bit. Điều này là **song song mức bit trong từ máy**, không đồng nghĩa trình biên dịch đã sử dụng chỉ thị vector SIMD.

## 4. Bitmask cho một số ít cờ độc lập

Với ba quyền `READ`, `WRITE`, `EXPORT`, có thể định nghĩa mỗi quyền bằng một bit riêng:

```ts
const Permission = {
  READ: 1 << 0,
  WRITE: 1 << 1,
  EXPORT: 1 << 2,
} as const;

let permissions = (Permission.READ | Permission.EXPORT) >>> 0;
const canRead = (permissions & Permission.READ) !== 0;  // true
const canWrite = (permissions & Permission.WRITE) !== 0; // false

permissions = (permissions | Permission.WRITE) >>> 0;   // Bật WRITE
permissions = (permissions & ~Permission.EXPORT) >>> 0; // Tắt EXPORT
```

Để kiểm tra **tất cả** các quyền trong một mặt nạ `required`, dùng `(permissions & required) === required`. Để kiểm tra **ít nhất một** quyền trong mặt nạ, dùng `(permissions & required) !== 0`. Hai biểu thức mang nghĩa khác nhau và dễ bị nhầm khi viết logic phân quyền.

Đừng chỉ coi kiểu `number` là bằng chứng quyền hợp lệ. Phải kiểm tra đầu vào chưa tin cậy, đặc biệt khi nhận mask qua API:

```ts
const knownPermissions =
  (Permission.READ | Permission.WRITE | Permission.EXPORT) >>> 0;

function decodePermissions(raw: unknown): number | null {
  if (
    typeof raw !== "number" ||
    !Number.isSafeInteger(raw) ||
    raw < 0 ||
    raw > 0xFFFF_FFFF
  ) {
    return null;
  }
  const mask = raw >>> 0;
  return (mask & ~knownPermissions) === 0 ? mask : null;
}

console.log(decodePermissions(5));  // 5 = READ | EXPORT
console.log(decodePermissions(8));  // null: bit không được định nghĩa
```

Một mask chỉ nói những bit được bật, **không quyết định một người có thực sự được phép thực hiện hành động hay không** trong mọi ngữ cảnh. Quy tắc nghiệp vụ có thể cần thêm vai trò, tài nguyên, thời điểm, tenant, hoặc chính sách ưu tiên từ chối. Không gộp các phụ thuộc I/O đó vào hàm thao tác bit nếu muốn phép biến đổi dễ kiểm thử.

### Giới hạn của các toán tử bit JavaScript

JavaScript xử lý `&`, `|`, `^`, `~`, `<<` và `>>` trên toán hạng kiểu `number` bằng **số nguyên có dấu 32 bit** (sau chuyển kiểu); `>>>` là dịch phải không dấu và cho kết quả kiểu `number` không âm trong miền 32 bit. Các hậu quả:

- `1 << 31` là số âm ở biểu diễn 32 bit có dấu; muốn biểu diễn mặt nạ 32 bit **không dấu** dưới dạng số dương, dùng `(1 << 31) >>> 0`.
- `1 << 32` **không tạo ra bit thứ 33**: số lần dịch được lấy theo modulo 32, kết quả bằng `1 << 0`. Không dùng một `number` với toán tử bit thông thường để đại diện trực tiếp cho 40 hoặc 64 cờ.
- Phép `~` đảo toàn bộ **32 bit**, kể cả bit không nằm trong miền hợp lệ. Với bitset ngắn hơn 32 hoặc từ cuối không đầy đủ, cần giới hạn lại miền trước khi công bố kết quả phủ định.
- Một `number` JavaScript biểu diễn chính xác số nguyên tới `Number.MAX_SAFE_INTEGER`, nhưng toán tử bit với `number` vẫn chỉ làm việc trên **32 bit**.

Với một tập có tối đa vài chục cờ, có thể dùng mask 32 bit với chính sách bit có dấu được xử lý cẩn thận. Với cờ nhiều hơn, có thể dùng `BigInt` (`1n << BigInt(index)`) hoặc một `Uint32Array`. **Không được trộn `BigInt` và `number` trong cùng phép toán bit**. `JSON.stringify` không tuần tự hóa `BigInt` trực tiếp; cần quy ước chuyển thành chuỗi hay cấu trúc khác ở biên.

## 5. BitSet trên `Uint32Array`: ví dụ TypeScript có hợp đồng

Ta xây dựng một BitSet có **miền chỉ số cố định**. Ví dụ phục vụ 128 mục tiêu học tập hoặc một danh sách chỉ số dày đặc; nó không trực tiếp nhận ID chuỗi. Quy tắc:

1. `capacity` là số nguyên trong khoảng `0..1_000_000` theo giới hạn minh họa của ứng dụng; các chỉ số phải thuộc `[0, capacity)`.
2. `add` và `remove` là các thao tác **thay đổi chính instance**, vì vậy caller phải sở hữu quyền ghi.
3. `has` và `count` chỉ đọc; `union` và `intersection` **trả BitSet mới**, không sửa hai toán hạng.
4. Hai tập chỉ có thể hợp/giao nếu `capacity` bằng nhau **và** được ứng dụng bảo đảm cùng cách ánh xạ ID → chỉ số. Kiểm tra bằng nhau về capacity chưa chứng minh ánh xạ giống nhau.
5. Chỉ những bit trong miền mới được bật; các bit dư ở từ cuối luôn bằng 0 trong những thao tác được cung cấp.

### 5.1. Cài đặt

```ts
class FixedBitSet {
  readonly #capacity: number;
  readonly #words: Uint32Array;

  constructor(capacity: number) {
    if (
      !Number.isSafeInteger(capacity) ||
      capacity < 0 ||
      capacity > 1_000_000
    ) {
      throw new RangeError("capacity phải trong khoảng 0..1_000_000");
    }
    this.#capacity = capacity;
    this.#words = new Uint32Array(Math.ceil(capacity / 32));
  }

  get capacity(): number {
    return this.#capacity;
  }

  private checkIndex(index: number): void {
    if (
      !Number.isSafeInteger(index) ||
      index < 0 ||
      index >= this.#capacity
    ) {
      throw new RangeError("index nằm ngoài miền BitSet");
    }
  }

  private checkCompatible(other: FixedBitSet): void {
    if (this.#capacity !== other.#capacity) {
      throw new RangeError("BitSet có capacity khác nhau");
    }
    // Caller cũng phải bảo đảm hai tập dùng cùng schema ánh xạ ID.
  }

  has(index: number): boolean {
    this.checkIndex(index);
    const word = Math.floor(index / 32);
    const bit = index % 32;
    return (this.#words[word] & (1 << bit)) !== 0;
  }

  add(index: number): void {
    this.checkIndex(index);
    const word = Math.floor(index / 32);
    const bit = index % 32;
    this.#words[word] |= 1 << bit;
  }

  remove(index: number): void {
    this.checkIndex(index);
    const word = Math.floor(index / 32);
    const bit = index % 32;
    this.#words[word] &= ~(1 << bit);
  }

  union(other: FixedBitSet): FixedBitSet {
    this.checkCompatible(other);
    const output = new FixedBitSet(this.#capacity);
    for (let w = 0; w < this.#words.length; w++) {
      output.#words[w] = this.#words[w] | other.#words[w];
    }
    return output;
  }

  intersection(other: FixedBitSet): FixedBitSet {
    this.checkCompatible(other);
    const output = new FixedBitSet(this.#capacity);
    for (let w = 0; w < this.#words.length; w++) {
      output.#words[w] = this.#words[w] & other.#words[w];
    }
    return output;
  }

  count(): number {
    let total = 0;
    for (const word of this.#words) {
      let bits = word;
      while (bits !== 0) {
        bits = (bits & (bits - 1)) >>> 0; // Xóa bit 1 thấp nhất
        total++;
      }
    }
    return total;
  }

  toIndices(): number[] {
    const result: number[] = [];
    for (let i = 0; i < this.#capacity; i++) {
      if (this.has(i)) result.push(i);
    }
    return result; // Đã có thứ tự chỉ số tăng dần
  }
}
```

`add/remove` tác động trên `Uint32Array` do instance sở hữu. Ở vị trí bit 31, `1 << 31` có thể là số âm trong phép toán trung gian, nhưng phép OR/AND vẫn thao tác đúng 32 bit; khi ghi về `Uint32Array`, kết quả được lưu dưới dạng không dấu. `has` chỉ so sánh kết quả với `0`, không dựa vào dấu của mask. Vòng `count` dùng `>>> 0` để chuẩn hóa lại kết quả từng bước về số không dấu.

Ví dụ đã **giới hạn `capacity ≤ 1_000_000`**; nếu bỏ giới hạn này, việc tính chỉ số bằng toán tử dịch bit có thể chịu hiệu ứng ép chỉ số về 32 bit, và yêu cầu cấp phát quá lớn còn có thể gây lỗi tài nguyên. Giới hạn phải xuất phát từ yêu cầu ứng dụng và nên được kiểm tra ở biên dữ liệu.

### 5.2. Sử dụng tại ranh giới 31/32 bit

```ts
const completed = new FixedBitSet(130);
completed.add(0);
completed.add(31);
completed.add(32);
completed.add(129);

console.log(completed.has(31));   // true
console.log(completed.has(33));   // false
console.log(completed.count());   // 4
console.log(completed.toIndices()); // [0, 31, 32, 129]

completed.remove(31);
console.log(completed.toIndices()); // [0, 32, 129]

const second = new FixedBitSet(130);
second.add(32);
second.add(64);

const both = completed.intersection(second);
const either = completed.union(second);

console.log(both.toIndices());   // [32]
console.log(either.toIndices()); // [0, 32, 64, 129]
console.log(completed.has(64));  // false: union không sửa completed
```

Với `capacity = 130`, có năm từ 32 bit; index `129` nằm ở từ thứ năm, bit thứ hai. Khi dùng miền **rỗng** (`capacity = 0`), `count()` và `toIndices()` trả `0`/`[]`, còn `add(0)` phải báo lỗi vì không có chỉ số hợp lệ.

**Tại sao `toIndices()` duyệt toàn bộ miền?** Đây là cách minh họa đơn giản, chi phí **O(N)** ngay cả khi chỉ một bit bật. Trong triển khai cần liệt kê các bit bật của miền thưa, có thể duyệt theo từ khác 0 và dùng phép tìm bit thấp nhất để bỏ qua nhiều vị trí trống; đó là một quyết định tối ưu riêng, không đổi hợp đồng.

### 5.3. Biên bất biến và phiên bản hóa

Hàm `union`/`intersection` tạo giá trị mới, nhưng `add`/`remove` sửa dữ liệu trong instance. Khi nhiều phần của chương trình cùng giữ **cùng một instance**, chúng sẽ cùng thấy thay đổi. Hãy quyết định:

- **Quyền ghi độc quyền:** chỉ bước xử lý hiện tại có tham chiếu cho phép sửa.
- **Snapshot trả mới:** dùng hàm tạo bản sao có kiểm soát hoặc các phép trả kết quả mới, không chia sẻ bộ đệm có thể sửa.
- **Công bố dữ liệu chỉ đọc:** cung cấp API không có thao tác ghi và không để lộ `Uint32Array` nội bộ có thể sửa; TypeScript `readonly` không tự bảo vệ runtime.

Ví dụ trên dùng trường riêng `#words` để ngăn caller truy cập trực tiếp bộ đệm qua thuộc tính công khai; các phương thức ghi vẫn được cung cấp có chủ đích. Nếu cần API **bất biến hoàn toàn**, hãy tách kiểu chỉ đọc và kiểu builder mutable hoặc trả bản sao từ mọi phép cập nhật.

## 6. Chọn biểu diễn theo kích thước và mật độ

Đừng chọn BitSet chỉ vì nó có dung lượng bit lý thuyết nhỏ. Cần biết **miền lớn tới đâu**, **bao nhiêu phần tử thực sự có mặt** và **phép toán nào thường xảy ra**.

| Biểu diễn | Thích hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| Một `boolean`/thuộc tính có tên | Có rất ít cờ độc lập, đọc mã cần dễ hiểu | Tăng số trường và metadata khi số cờ lớn |
| `enum`/sealed type | Một trong vài trạng thái loại trừ nhau | Không thay thế tập nhiều giá trị đồng thời bật |
| Một số nguyên bitmask | Tập cờ nhỏ, miền cố định | Phải xử lý đúng độ rộng, bit31 và phiên bản hóa |
| `Uint32Array` BitSet dày đặc | Miền vừa/nhỏ hoặc nhiều bit có mặt; nhiều phép hợp/giao/quét | Dùng bộ nhớ theo **kích thước miền**, kể cả khi chỉ có vài bit 1 |
| `Set<number>` hoặc `Set<string>` | Miền ID thay đổi hoặc rất thưa, cần add/delete theo khóa | Hash table có overhead; thứ tự duyệt không phải thứ tự nghiệp vụ |
| Danh sách chỉ số đã sắp xếp | Ít phần tử có mặt, đọc/tuần tự hóa là chính | Tìm nhanh có thể dùng binary search; sửa/chèn có chi phí dịch phần tử |
| Bitmap nén (ví dụ kỹ thuật theo run/container) | Miền rộng, phân bố dữ liệu cho phép nén | Thuật toán, bộ nhớ và độ phức tạp cài đặt cao hơn bitset thẳng |

Ví dụ, miền **1.000.000 mục tiêu** cần `ceil(1_000_000/32) = 31.250` từ = **125.000 byte** dữ liệu bit cho mỗi BitSet, dù chỉ một mục tiêu đã hoàn thành. Nếu chỉ lưu 3 chỉ số nhỏ, danh sách các chỉ số hoặc một Set có thể phù hợp hơn. Ngược lại, với 128 mục tiêu cố định và đa số đã được đánh dấu, BitSet 16 byte payload có thể rất hiệu quả.

**Độ phức tạp xấp xỉ** với `N` bit và `W = ceil(N/32)` từ:

| Phép toán | BitSet thẳng như ví dụ | Ghi chú |
| --- | --- | --- |
| `has/add/remove` theo chỉ số | `O(1)` | Không tính kiểm tra hợp đồng và cache miss |
| Hợp/giao tạo tập mới | `O(W)` thời gian và `O(W)` không gian đầu ra | Duyệt toàn bộ từ, kể cả từ toàn 0 |
| `count()` với thuật toán minh họa | `O(W + K)` | `K` là số bit bật; có cách popcount nhanh hơn tùy nền tảng |
| `toIndices()` minh họa | `O(N)` | Bản cài đặt đơn giản quét từng bit |
| Khởi tạo BitSet | `O(W)` vùng nhớ cần đặt về 0 | Khởi tạo mảng mới có thể là chi phí đáng kể |

So sánh với Set phụ thuộc số phần tử thực sự có mặt `K`. Set có thể thuận tiện cho một số tập rất thưa, nhưng các phép hợp/giao thường phải duyệt và tra cứu khóa; không nên khẳng định BitSet hay Set luôn nhanh hơn nếu chưa đo với phân bố dữ liệu thực tế.

## 7. Cùng một dữ liệu: bitmap theo hàng hay theo cột?

Giả sử có 20.000 học viên và 128 mục tiêu. Có hai dạng lưu hợp lệ:

1. **Theo học viên (hàng):** mỗi học viên có một BitSet 128 bit. Hữu ích khi màn hình thường hỏi “Học viên A đã hoàn thành những mục tiêu nào?” hoặc khi tính tỷ lệ của từng học viên.
2. **Theo mục tiêu (cột):** mỗi mục tiêu có một BitSet 20.000 bit, trong đó bit `i` cho biết học viên `i` đã hoàn thành mục tiêu ấy chưa. Hữu ích khi hỏi “Ai đã hoàn thành mục tiêu 17?” hoặc cần giao các tập học viên đã hoàn thành nhiều mục tiêu.

Về số bit logic, cả hai hình thức đều chứa `20.000 × 128` giá trị đúng/sai. Nhưng **thứ tự truy cập bộ nhớ** và chi phí lấy một lát dữ liệu khác nhau; nếu dùng các đối tượng BitSet riêng lẻ, còn có chi phí metadata, phân mảnh và padding ở ranh giới 32 bit.

```text
Theo hàng:                          Theo cột:
student0 -> [128 bit mục tiêu]      objective0 -> [20.000 bit học viên]
student1 -> [128 bit mục tiêu]      objective1 -> [20.000 bit học viên]
...
```

Đây là một dạng lựa chọn **bố trí dữ liệu theo mẫu truy cập**, liên quan đến *array of structures* (AoS) và *structure of arrays* (SoA), nhưng không hoàn toàn đồng nghĩa với hai thuật ngữ đó. Một hệ thống có thể giữ cả hai index để tăng tốc truy vấn hai chiều, đổi lại chi phí đồng bộ cập nhật. Nếu có cache bitmap theo cột được sinh từ bitmap theo hàng, cần quy định **snapshot/version** để không ghép nhầm hai phiên bản dữ liệu.

Quan trọng: ánh xạ học viên từ `studentId` sang số nguyên `0..19999` phải **ổn định trong từng snapshot**. Nếu xóa học viên rồi tái sử dụng chỉ số cũ mà chưa xử lý các bitmap liên quan, một bit có thể vô tình đại diện cho người khác. Có thể dùng bảng ánh xạ ID–index có phiên bản, không tái sử dụng index tùy tiện, hoặc tái tạo toàn bộ bitmap theo một ánh xạ mới.

## 8. Hợp đồng tuần tự hóa và thay đổi schema

BitSet rất gọn, nhưng những bit rời rạc **không tự diễn giải được**. Khi lưu xuống đĩa, cache hoặc gửi qua mạng, cần ít nhất:

- `schemaVersion` hay định danh phiên bản ánh xạ: mỗi chỉ số tương ứng với giá trị nghiệp vụ nào.
- `capacity`: có bao nhiêu chỉ số hợp lệ; kiểm tra tương thích trước khi hợp/giao.
- **Quy ước thứ tự bit** trong một từ: ví dụ index thấp tương ứng với bit thấp.
- **Quy ước byte order (endianness)** nếu truyền dữ liệu dạng byte: `Uint32Array` trong bộ nhớ không phải bản hợp đồng byte độc lập nền tảng. Có thể chuẩn hóa qua `DataView` với lựa chọn little-endian/big-endian cụ thể.
- Chính sách cho **bit không biết** hoặc bit dư ở từ cuối: từ chối, bỏ qua có kiểm soát, hay chuyển schema; không ngầm chấp nhận nếu bit đại diện cho quyền truy cập.

Một bản ghi JSON mang tính minh họa:

```json
{
  "schemaVersion": 3,
  "capacity": 64,
  "words": [2147483649, 1]
}
```

Theo quy ước bit thấp là bit 0, từ đầu tiên `2147483649` bật bit 0 và 31; từ thứ hai `1` bật index 32. Từ JSON này chỉ có ý nghĩa khi cả hai phía thống nhất schema và kiểm tra rằng `words.length === ceil(capacity/32)`, mọi phần tử là số nguyên không dấu 32 bit, cũng như các bit dư của từ cuối bằng 0. **Không** lấy dữ liệu `words` từ ngoài rồi tin rằng nó đã có đúng kiểu hoặc được giải mã an toàn.

Nếu chỉ có 32 cờ trong bản phát hành đầu và thêm một cờ mới ở bản sau, phải quyết định cách client cũ xử lý bit mới. Riêng với **quyền hạn**, “bỏ qua bit không biết” có thể nguy hiểm nếu nó làm thay đổi ý nghĩa kiểm tra quyền; chính sách từ chối hoặc kiểm tra theo phiên bản là một lựa chọn an toàn hơn khi chưa có thỏa thuận tương thích.

## 9. BitSet trong vòng lặp nóng, ECS và SIMD

Tập bit vừa là cấu trúc dữ liệu vừa là một lựa chọn **bố trí bộ nhớ**. Nếu nhiều thao tác cần tìm phần giao/hợp, chạy OR/AND trên các từ liên tiếp có thể tận dụng tính cục bộ. Nếu thuật toán cần tìm phần tử bằng ID ngẫu nhiên từ một miền rất lớn nhưng cực thưa, truy cập ngẫu nhiên và khởi tạo toàn bộ từ có thể kém hiệu quả hơn cấu trúc thưa.

Một số trường hợp ứng dụng:

**ECS (Entity Component System).** Mỗi thực thể hoặc nhóm thực thể có thể mang mask cho biết những loại component nào tồn tại. Một hệ thống cần `Position` và `Velocity` có thể kiểm tra tập component cần thiết bằng `(entityMask & requiredMask) === requiredMask` khi số loại component nằm trong miền mask. Với nhiều loại component hơn 32 hoặc nhiều cấu hình archetype, thiết kế mask/index phải thay đổi tương ứng; bitmask **không tự thay thế** việc bố trí các component liên tiếp để CPU xử lý hiệu quả.

**Batch processing.** Có thể nhận một lô trạng thái học tập, giải mã/chọn ánh xạ chỉ số, xây bitmap trong một **builder mutable có chủ sở hữu duy nhất**, rồi công bố snapshot cho nhiều phép đọc. Khi union/intersection nhiều bitmap, có thể duyệt theo từ để tránh kiểm tra từng phần tử logic; tuy nhiên dữ liệu phải cùng phiên bản schema và được phép kết hợp.

**SIMD.** Các từ 32/64 bit có thể được xử lý theo từng lô bằng chỉ thị vector trên nền tảng phù hợp. Nhưng phép `&` trong TypeScript **không bảo đảm** trình thực thi sẽ sinh chỉ thị SIMD. Để nói về tăng tốc SIMD cần đo trên runtime, dữ liệu và cách cài đặt cụ thể; bố trí bitmap liên tiếp là điều kiện thuận lợi chứ không phải bảo đảm.

**Song song và chia sẻ bộ nhớ.** Hai worker cùng đọc một bitmap bất biến có thể tránh tranh chấp ghi. Nếu chia sẻ bộ nhớ và có worker sửa bit, thao tác đọc–sửa–ghi thông thường không tự nguyên tử; với `SharedArrayBuffer` cần dùng cơ chế `Atomics` phù hợp và giao thức nhất quán. Một thao tác cập nhật nguyên tử trên **một từ** không tự bảo đảm tính nguyên tử của **cả bitmap nhiều từ** hoặc của trạng thái nghiệp vụ liên quan.

### Đo đạc trước khi tối ưu

Đặt ít nhất hai workload đại diện:

1. **Dày:** 128 mục tiêu, nhiều mục tiêu đã hoàn thành; thường union/intersection hoặc đếm mục tiêu.
2. **Thưa:** 1.000.000 chỉ số có thể có, mỗi bản ghi chỉ chứa vài chỉ số; thường thêm/xóa/tra cứu theo khóa.

Đo thời gian mỗi thao tác, throughput, số byte cấp phát, lượng bộ nhớ giữ sau GC, chi phí tạo bitmap, cache miss nếu có công cụ và độ trễ khi dữ liệu vượt mức cache. Một benchmark chỉ kiểm tra `has(0)` không đủ để lựa chọn biểu diễn cho cả hệ thống.

## 10. Kiểm thử: giá trị, biên và quyền sở hữu

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| `capacity = 0` | Tạo được tập rỗng; `count() = 0`, thêm index 0 báo lỗi |
| `capacity = -1`, số lẻ, `NaN`, quá giới hạn | Constructor báo `RangeError` |
| Thêm index 0, 31, 32, 63, 64, 129 trong tập 130 bit | Mỗi bit đúng từ/offset, không chạm bit khác |
| Thêm cùng một index hai lần | Phần tử chỉ được tính một lần |
| Xóa một bit đã bật, xóa lại lần nữa | Bit trở về 0 và vẫn bằng 0 |
| Chỉ số `-1`, `capacity`, số lẻ hoặc không an toàn | `has/add/remove` báo lỗi |
| Hợp/giao hai tập cùng miền và ánh xạ | Đúng phép toán tập hợp; không sửa hai tập ban đầu |
| Hợp/giao hai tập có `capacity` khác nhau | Báo `RangeError` |
| Hai tập có cùng capacity nhưng **khác mapping ID** | Không được phép kết hợp theo hợp đồng nghiệp vụ; cần kiểm tra schema ở tầng cao hơn |
| Payload từ ngoài có từ sai độ dài hoặc bit dư không hợp lệ | Decoder tại biên phải từ chối hoặc xử lý theo chính sách phiên bản |

Ví dụ kiểm tra nhanh cho lớp `FixedBitSet` ở mục 5:

```ts
function assert(ok: boolean, message: string): void {
  if (!ok) throw new Error(message);
}

const a = new FixedBitSet(130);
for (const bit of [0, 31, 32, 63, 64, 129]) a.add(bit);
a.add(31); // thêm trùng không tăng count
assert(a.count() === 6, "Sai số lượng bit");
assert(a.has(129) && !a.has(128), "Sai biên từ cuối");

const b = new FixedBitSet(130);
b.add(31);
b.add(100);
const u = a.union(b);
const i = a.intersection(b);

assert(u.count() === 7, "Hợp phải có 7 phần tử");
assert(i.count() === 1 && i.has(31), "Giao chỉ có bit 31");
assert(!a.has(100), "union không được sửa a");
assert(!b.has(0), "union không được sửa b");

const empty = new FixedBitSet(0);
assert(empty.count() === 0, "Tập rỗng phải có count 0");
```

Với kiểm thử theo tính chất (*property-based testing*), có thể dùng `Set<number>` làm **mô hình tham chiếu** cho miền nhỏ và so sánh `toIndices()` của BitSet với danh sách chỉ số đã sắp của Set sau nhiều thao tác thêm/xóa ngẫu nhiên. Cũng nên kiểm tra các đẳng thức tập hợp: `A ∪ B = B ∪ A`, `A ∩ B = B ∩ A`, `A ∪ A = A` về **giá trị**. Đối với kiểu mutable, đừng nhầm bằng nhau về tập với bằng nhau về tham chiếu đối tượng.

## 11. Những sai lầm thường gặp

1. **Dùng bitmask cho trạng thái loại trừ nhau:** tạo ra tổ hợp bất hợp lệ; nên dùng `enum` hoặc kiểu nhiều biến thể khi chỉ có một trạng thái.
2. **Không định nghĩa mapping ID → index:** bit `5` không tự cho biết ý nghĩa. Phải phiên bản hóa mapping khi lưu hoặc truyền bitmap.
3. **Tưởng JavaScript có toán tử bit `number` 64 bit:** toán tử bit thông thường chuyển về 32 bit; dịch `1 << 32` quay về bit 0.
4. **Quên bit 31 có dấu:** `1 << 31` âm trong biểu thức trung gian, nhưng bit có thể được lưu đúng vào `Uint32Array`; dùng `>>> 0` khi cần số không dấu.
5. **Dùng `~mask` mà không giới hạn miền:** có thể bật bit dư ở từ cuối hoặc bit chưa được định nghĩa.
6. **Đếm phần tử bằng cách đếm từ khác 0:** một từ có thể chứa 1–32 bit bật; cần popcount hoặc duyệt bit thực sự.
7. **Tưởng bitset lưu thứ tự hoặc số lần xuất hiện:** nó chỉ biểu diễn có/không; các thuộc tính khác phải lưu riêng.
8. **Dùng bitset dày cho miền cực thưa:** tiêu thụ bộ nhớ theo kích thước miền, không theo số phần tử bật.
9. **Trả bộ đệm mutable ra ngoài rồi gọi là bất biến:** caller có thể sửa dữ liệu; cần có hợp đồng quyền sở hữu hoặc bản sao/snapshot.
10. **Coi bitwise word-level là bảo đảm SIMD/không cần khóa:** SIMD cần kiểm chứng thực thi, còn chia sẻ bộ nhớ ghi đồng thời cần giao thức đồng bộ.
11. **Hợp/giao bitmap khác schema chỉ vì chúng cùng số bit:** kết quả có thể vô nghĩa dù thao tác bit tính toán hoàn toàn hợp lệ.

## 12. Bài tập vận dụng

Một hệ thống đào tạo có **512 kỹ năng** được đánh số ổn định trong mỗi phiên bản chương trình. Học viên có thể sở hữu nhiều kỹ năng; báo cáo cần tìm số kỹ năng đã đạt, kỹ năng chung giữa hai học viên và kỹ năng còn thiếu so với yêu cầu của một vị trí việc làm.

1. Định nghĩa hợp đồng `SkillBitSet`: miền chỉ số, ánh xạ `skillId → index`, phiên bản ánh xạ, quyền ghi và chính sách xử lý chỉ số không hợp lệ.
2. Tính dung lượng payload của một bitmap cho 512 kỹ năng; 100.000 học viên cần bao nhiêu byte dữ liệu bit tối thiểu, **chưa tính metadata và index**?
3. Viết phép `missingSkills(required, achieved)` theo từng từ bằng `required & ~achieved`, trả bitmap mới và giữ nguyên hai đầu vào. Bảo đảm các bit dư của từ cuối luôn bị che nếu miền không chia hết cho 32.
4. Thiết kế decoder cho dữ liệu bitmap qua API với `schemaVersion`, `capacity` và `words`. Mô tả hành vi khi nhận phiên bản ánh xạ chưa được hỗ trợ hoặc có từ chứa bit không hợp lệ.
5. Nếu 99,9% học viên chỉ có 1–3 kỹ năng trong miền 1.000.000 kỹ năng, hãy so sánh BitSet dày với danh sách chỉ số đã sắp hoặc `Set<number>`.
6. Khi báo cáo thường hỏi “Những học viên nào sở hữu kỹ năng X?”, nên ưu tiên bitmap theo học viên, theo kỹ năng hay duy trì cả hai? Hãy nêu lợi ích, chi phí cập nhật và cách xác định snapshot nhất quán.
7. Đề xuất benchmark cho union, intersection, count và liệt kê bit trên các tập **dày** và **thưa**. Giải thích vì sao giảm số byte không đồng nghĩa tối ưu tất cả thao tác.

**Gợi ý tự kiểm tra:** với 512 bit, `512 / 8 = 64` byte payload cho một học viên; 100.000 học viên cần `6.400.000` byte payload, chưa tính overhead. Nếu dùng một BitSet 32 bit cho một miền 35 phần tử, phải cấp thêm từ thứ hai và **không được** dùng `1 << 34` để bật index 34.

**Ghi nhớ:** BitSet/bitmask khai thác miền giá trị nhỏ hoặc có chỉ số hữu hạn để biểu diễn các cờ và tập giá trị bằng bit. Lợi ích lớn nhất đến từ **hợp đồng ánh xạ rõ ràng**, phép toán tập hợp thuận tiện và bố trí dữ liệu phù hợp với cách truy cập. Chỉ tối ưu theo số bit là chưa đủ: hãy xác thực dữ liệu ngoài, quản lý quyền ghi/phiên bản, cân nhắc mật độ phần tử và đo hiệu năng trước khi áp dụng vào pipeline batch, ECS hay SIMD.
