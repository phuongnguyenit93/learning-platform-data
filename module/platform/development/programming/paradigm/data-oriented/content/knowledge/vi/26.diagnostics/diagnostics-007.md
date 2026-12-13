# Nhận diện chi phí do đóng hộp, sao chép và chuyển đổi biểu diễn

Trong một ứng dụng xử lý dữ liệu, một hàm cộng các phần tử của mảng có thể chỉ tốn vài mili giây, nhưng pipeline chứa hàm đó lại tiêu thụ nhiều CPU, cấp phát hàng trăm MB dữ liệu tạm hoặc chịu các đợt thu gom rác. Nguồn gốc đôi khi không nằm ở phép cộng, mà ở việc **đóng hộp giá trị nguyên thủy thành đối tượng**, **sao chép dữ liệu nhiều lần** hoặc **chuyển qua lại giữa các biểu diễn** chỉ để đi qua ranh giới thư viện, API hay hệ thống lưu trữ.

Ví dụ, một backend Java có thể đọc hàng triệu số nguyên vào `List<Long>`, sau đó chuyển thành `long[]` để xử lý theo lô, tiếp tục tạo `List<Long>` để giao cho API. Một hệ thống JavaScript có thể nhận `ProgressRow[]` từ JSON, tạo các `TypedArray` theo SoA, chạy một kernel rất nhanh rồi lại xây object để `JSON.stringify()`. Trong cả hai trường hợp, **chi phí của lớp chuyển đổi** có thể lớn hơn phần tính toán được tối ưu.

Trong lộ trình **Data Oriented Programming (DOP)**, dữ liệu có hợp đồng rõ, các phép biến đổi tách khỏi mô hình và trạng thái biến đổi được kiểm soát. Tuy nhiên, giữ mã dễ hiểu và có dữ liệu bất biến không đồng nghĩa phải tạo object mới ở mọi bước. Bài thuộc chương **Chẩn đoán** này hướng dẫn cách **phân biệt ba loại chi phí**, tìm chúng qua profiling/benchmark và quyết định khi nào nên giữ AoS, dùng SoA/AoSoA, chia batch, áp dụng ECS hoặc SIMD.

> **Trọng tâm:** Đếm số lần gọi `new` hoặc số dấu spread không đủ để biết hiệu năng. Cần biết **đối tượng nào được tạo, bao nhiêu byte được sao chép, ai sở hữu dữ liệu, bao nhiêu lần chuyển biểu diễn và tỷ lệ thời gian của từng bước trong toàn pipeline**. Tối ưu chỉ hợp lệ khi dữ liệu đầu ra vẫn đúng hợp đồng.

## 1. Ba loại chi phí: boxing, copying và representation conversion

Ba thao tác có liên quan nhưng **không đồng nghĩa**:

| Loại chi phí | Bản chất | Ví dụ | Dấu hiệu cần điều tra |
|---|---|---|---|
| **Đóng hộp (*boxing*)** | Biểu diễn một giá trị nguyên thủy bằng một object/wrapper hoặc đi qua API đòi kiểu object. | `long` → `Long` trong Java; `int` → `Integer` khi dùng collection generic. | Thêm object/tham chiếu, đọc gián tiếp, allocation và GC; cũng có thể bị JIT tối ưu mất. |
| **Mở hộp (*unboxing*)** | Đọc giá trị primitive từ object wrapper. | `Long.longValue()` khi cộng số trong `List<Long>`. | Thêm truy cập, null có thể gây lỗi, khó tối ưu dữ liệu liên tục. |
| **Sao chép (*copying*)** | Tạo vùng lưu mới hoặc sao chép entry/byte từ cấu trúc cũ. | `array.slice()`, `new Map(existing)`, `structuredClone()`. | Byte/operation, CPU memcpy, bộ nhớ đỉnh, GC hoặc write bandwidth. |
| **Chuyển biểu diễn (*conversion*)** | Đổi layout/kiểu/schema để đáp ứng một phép xử lý hoặc ranh giới dữ liệu. | `ProgressRow[]` → các `TypedArray`, JSON → object, `List<Long>` → `long[]`. | Cần duyệt dữ liệu, kiểm tra kiểu, ép số, cấp phát và đôi khi sao chép. |

Một thao tác **có thể thuộc nhiều nhóm**: chuyển `List<Long>` thành `long[]` đồng thời **unboxing từng phần tử** và **ghi giá trị vào buffer mới**. Chuyển từ AoS sang SoA vừa cấp phát cột, vừa tải object nguồn, vừa sao chép/biến đổi từng trường. Ngược lại, tạo một **view** trên buffer sẵn có có thể chuyển cách nhìn dữ liệu mà **không sao chép payload**.

Điều cần đo không chỉ là tổng thời gian, mà cả **nguyên nhân phát sinh**: API nào yêu cầu object wrapper, phép xử lý nào cần một bản dữ liệu độc lập và bước nào chuyển đổi rồi chuyển ngược mà không tạo giá trị nghiệp vụ.

## 2. Lập bản đồ đường đi của dữ liệu trước khi tối ưu

Một sơ đồ data flow giúp nhận diện **ranh giới có thể phát sinh allocation hoặc chuyển đổi**:

```mermaid
flowchart LR
    A[JSON / DB rows] --> B[Decode thành object AoS]
    B --> C[Map / filter / copy]
    C --> D[Chuyển sang cột SoA]
    D --> E[Batch / SIMD kernel]
    E --> F[Đóng gói object kết quả]
    F --> G[Serialize / lưu / gửi]
```

Tại mỗi mũi tên, hãy hỏi:

1. **Dữ liệu nguồn ở dạng gì?** Object, mảng primitive, `Map`, row SQL, buffer nhị phân hay chunk ECS?
2. **Dạng đích là gì?** Có đổi kiểu số, độ rộng, byte order, thứ tự hàng hoặc đơn vị không?
3. **Có cấp phát không?** Object header, mảng kết quả, vùng buffer, metadata và danh sách ID?
4. **Có sao chép payload không?** Chỉ sao chép tham chiếu, bản ghi nông hay toàn bộ byte?
5. **Có mất thông tin không?** `float64` → `float32`, `bigint` → `number`, missing → null?
6. **Dữ liệu được tái sử dụng bao nhiêu lần?** Một chuyển đổi phục vụ một kernel hay hàng chục lượt quét?
7. **Ai được phép sửa?** Có alias tới buffer nguồn hoặc snapshot cũ không?

Mỗi bước chuyển tiếp cũng có thể có **chi phí kiểm tra hợp đồng** (ví dụ kiểm tra `secondsSpent` không âm) và **chi phí bảo trì index**. Không được bỏ những bước cần thiết chỉ để benchmark nhanh; hãy đo đúng chúng theo ranh giới nghiệp vụ.

## 3. Java: đóng hộp xảy ra khi nào?

Trong Java, các kiểu primitive như `int`, `long`, `double` khác với lớp wrapper `Integer`, `Long`, `Double`. Generic collection chuẩn như `List<Long>` chứa **tham chiếu tới object wrapper**, không trực tiếp là một mảng `long` nguyên thủy.

```java
long value = 42L;
Long boxed = value;       // Autoboxing: về nghĩa là Long.valueOf(value)
long again = boxed;       // Unboxing: về nghĩa là boxed.longValue()

List<Long> numbers = new ArrayList<>();
numbers.add(42L);        // Thao tác thêm qua API yêu cầu Long
long sum = numbers.get(0); // Lấy Long rồi unbox thành long
```

Đóng hộp **có khả năng** tạo đối tượng, nhưng không được suy luận máy luôn cấp phát một object mới mỗi lần viết autoboxing:

- `Long.valueOf()` và `Integer.valueOf()` có thể dùng object cache cho một số giá trị; phạm vi cụ thể không nên coi là toàn bộ miền giá trị.
- JIT có thể inline, dùng escape analysis hoặc scalar replacement để loại một số object trung gian **nếu chứng minh được an toàn**.
- Khi wrapper được giữ trong collection lâu dài, cần xem **đối tượng còn sống và tham chiếu tới nó**; nhiều trường hợp không thể xóa mọi allocation bằng tối ưu cục bộ.
- Giá trị `null` hợp lệ trong `List<Long>` nhưng không thể chuyển thành `long` mà không có chính sách xử lý.

Ví dụ:

```java
List<Long> values = Arrays.asList(10L, null, 20L);
long total = 0L;
for (Long value : values) {
    total += value; // NullPointerException khi unbox null.
}
```

Đây không chỉ là vấn đề hiệu năng. **Thay `List<Long>` bằng `long[]` làm thay đổi hợp đồng** nếu trước đó `null` biểu diễn “giá trị chưa biết”. Cần một cột validity riêng, một sentinel được định nghĩa rõ hoặc quy tắc từ chối dữ liệu trước khi chuyển đổi.

## 4. Ví dụ Java 17 chạy độc lập: dữ liệu primitive và wrapper

Đoạn sau minh họa **cùng phép tổng hợp** trên hai biểu diễn, đồng thời làm rõ lúc nào dữ liệu được chuyển đổi. Nó là ví dụ tính đúng, **không phải một microbenchmark đáng tin chỉ từ một lần chạy**.

```java
// BoxingDiagnostics.java — Java 17+
import java.util.ArrayList;
import java.util.List;

public final class BoxingDiagnostics {
    private BoxingDiagnostics() {}

    static long sumPrimitive(long[] values) {
        long total = 0L;
        for (long value : values) {
            total += value;
        }
        return total;
    }

    static long sumBoxed(List<Long> values) {
        long total = 0L;
        for (Long value : values) {
            if (value == null) {
                throw new IllegalArgumentException("Không chấp nhận null");
            }
            total += value; // Unboxing từng phần tử về nghĩa Java.
        }
        return total;
    }

    static List<Long> toBoxed(long[] values) {
        List<Long> result = new ArrayList<>(values.length);
        for (long value : values) {
            result.add(value); // Autoboxing khi đưa vào List<Long>.
        }
        return result;
    }

    static long[] toPrimitive(List<Long> values) {
        long[] result = new long[values.size()];
        for (int i = 0; i < result.length; i++) {
            Long value = values.get(i);
            if (value == null) {
                throw new IllegalArgumentException("null tại vị trí " + i);
            }
            result[i] = value; // Unboxing + ghi vào mảng mới.
        }
        return result;
    }

    public static void main(String[] args) {
        long[] primitive = {10, 20, 30, 40};
        List<Long> boxed = toBoxed(primitive);
        long[] converted = toPrimitive(boxed);

        long a = sumPrimitive(primitive);
        long b = sumBoxed(boxed);
        long c = sumPrimitive(converted);

        if (a != 100L || b != a || c != a) {
            throw new AssertionError("Hai biểu diễn cho kết quả khác");
        }
        System.out.println("sum=" + a + ", rows=" + boxed.size());
    }
}
```

Chạy chương trình:

```text
javac BoxingDiagnostics.java
java BoxingDiagnostics
```

Với `long[]`, payload số có độ rộng **8 byte/phần tử**. Một `List<Long>` điển hình cần lưu **tham chiếu** cho mỗi phần tử và có thể giữ các object `Long` riêng, thêm header/alignment và chi phí của collection; kích thước thực phụ thuộc JVM, compressed references, kiểu collection, caching và tối ưu JIT. Vì vậy **không nhân “số phần tử × một kích thước Long cố định” rồi coi đó là số byte heap chắc chắn**.

Ở mức thuật toán, `toBoxed` và `toPrimitive` phải đi qua n phần tử, thường là **O(n)** thời gian. Việc dùng `new ArrayList<>(values.length)` giảm khả năng phải mở rộng backing array nhiều lần trong quá trình thêm, nhưng **không xóa** công việc xử lý từng giá trị.

## 5. Java Streams: pipeline có dùng primitive specialization không?

Trong Java Streams, kiểu stream ảnh hưởng đến việc có phải đưa số qua wrapper hay không:

```java
long[] values = {10, 20, 30};
long a = java.util.Arrays.stream(values).sum(); // LongStream, primitive

List<Long> boxed = List.of(10L, 20L, 30L);
long b = boxed.stream()
              .mapToLong(Long::longValue) // Chuyển về LongStream
              .sum();

long c = boxed.stream()
              .reduce(0L, Long::sum); // Stream<Long>, kết quả dạng Long

System.out.println(a == b && b == c); // true
```

`Stream<Long>` và phép `reduce` qua wrapper **có thể tạo thêm công việc boxing/unboxing** so với `LongStream`, nhưng mức độ tối ưu cụ thể phụ thuộc JIT, hàm, độ nóng, dữ liệu và phiên bản JVM. Ngược lại, `mapToLong` vẫn phải lấy wrapper đầu vào nếu dữ liệu vốn ở `List<Long>`; nó **không làm biến mất những wrapper đã được tạo từ trước**.

Không nên kết luận “Stream luôn chậm hơn `for`” hoặc “vòng `for` luôn không boxing” từ cú pháp. Một vòng `for (Long x : values)` vẫn có unboxing; một pipeline stream trên primitive array có thể tận dụng primitive specialization. **Hãy profile sự kiện cấp phát và CPU tại đúng đường dữ liệu thực tế.**

## 6. JavaScript: `number`, wrapper và mảng trung gian khác Java thế nào?

JavaScript có giá trị primitive `number` và object wrapper `new Number(...)`, nhưng **không nên đánh đồng cách engine tối ưu number với Java `Long`**. `number` trong mã nguồn không bảo đảm có object heap riêng cho từng giá trị; V8 và các engine khác có thể biểu diễn, tối ưu và chuyên biệt hóa giá trị theo nhiều cách.

```js
const primitive = 42;
const wrapped = new Number(42);

console.log(typeof primitive); // "number"
console.log(typeof wrapped);   // "object"
console.log(primitive === wrapped); // false
console.log(primitive === wrapped.valueOf()); // true
```

Với dữ liệu số lớn, một quyết định có tác động rõ thường là **cấu trúc chứa và cách truy cập**:

| Biểu diễn JS | Ý nghĩa | Chi phí đáng kiểm tra |
|---|---|---|
| `number[]` | Mảng JS thông thường, engine quyết định biểu diễn nội bộ | Kiểu phần tử thay đổi, array holes, chuyển kiểu, GC và tối ưu JIT. |
| `Array<object>` | Mỗi hàng là một object với nhiều thuộc tính | Object graph, truy cập field, allocation, dữ liệu cold. |
| `Uint32Array` / `Float32Array` | Dữ liệu số trong vùng byte định kiểu, liên tiếp | Chi phí cấp phát buffer, chuyển dữ liệu, sai khác độ rộng/số học. |
| `Map` / `Set` | Tra cứu theo khóa và tập giá trị | Entry metadata, hashing, truy cập gián tiếp, sao chép cấu trúc. |
| `DataView` | Đọc/ghi theo offset và byte order rõ | Kiểm tra offset, giải mã, chuyển biểu diễn tại ranh giới. |

Các lời gọi `filter()` và `map()` trên mảng JS **thường tạo mảng kết quả mới**; các entry object bên trong có thể chỉ được **sao chép tham chiếu**, không deep clone. Khi một pipeline gọi `filter → map → reduce` trên hàng triệu phần tử, những mảng trung gian có thể tạo traffic đáng kể dù từng phần tử không được boxing thành wrapper như Java.

## 7. Sao chép nông, sao chép sâu và sao chép payload

Ba biểu thức dưới đây không có cùng nghĩa:

```js
const original = {
  learnerId: "L-01",
  progress: { secondsSpent: 120 }
};

const shallow = { ...original };
const deep = structuredClone(original);

console.log(shallow !== original);              // true
console.log(shallow.progress === original.progress); // true
console.log(deep.progress === original.progress);    // false
```

**Spread** tạo object mới ở lớp ngoài và dùng lại tham chiếu tới object con. `structuredClone` tạo một đồ thị bản sao theo những kiểu giá trị được hỗ trợ, có chi phí duyệt/cấp phát theo cấu trúc và có những kiểu không clone được. Với `Map`:

```js
const first = new Map([
  ["L-01", { secondsSpent: 120 }],
  ["L-02", { secondsSpent: 60 }]
]);

const second = new Map(first);
console.log(second !== first); // true
console.log(second.get("L-01") === first.get("L-01")); // true
```

`new Map(first)` tạo bảng Map mới và sao chép các entry **tham chiếu**, không clone sâu giá trị. Nếu Map có n entry, việc tạo bản sao điển hình phải duyệt **O(n)** entry. Một thiết kế immutable state sao chép toàn bộ Map khổng lồ sau mỗi cập nhật một khóa có thể gây allocation rate cao, dù lợi ích về cô lập phiên bản là thật.

Với DOP, cách cân bằng có thể là **sao chép chọn lọc theo đường đi**, dùng persistent collection, gom nhiều thay đổi thành batch hoặc biến đổi trên vùng làm việc **do hàm sở hữu**, rồi xuất kết quả mới tại ranh giới. Không được tự ý dùng mutation vào một object còn đang được reader khác xem là immutable.

## 8. View không sao chép payload: `subarray` và `slice`

Một tối ưu phổ biến là tránh copy khi chỉ cần xem một phần dữ liệu. Nhưng **view chia sẻ cùng vùng nhớ** nên tạo hợp đồng quyền sở hữu khác một bản sao độc lập.

```js
const source = Uint32Array.from([10, 20, 30, 40]);
const view = source.subarray(1, 3);
const copy = source.slice(1, 3);

console.log([...view]); // [20, 30]
console.log([...copy]); // [20, 30]

source[1] = 999;
console.log(view[0]);   // 999: dùng chung buffer
console.log(copy[0]);   // 20: độc lập
```

`TypedArray.prototype.subarray` tạo một **view mới** có metadata riêng nhưng không copy payload. `TypedArray.prototype.slice` tạo vùng dữ liệu mới và sao chép các phần tử. `Array.prototype.slice` trên mảng JS thông thường cũng tạo mảng mới, nhưng thường chỉ shallow-copy các phần tử tham chiếu.

Trong Node.js, các API `Buffer.subarray()` cũng tạo view lên vùng lưu chung. Khi cần giải mã byte, `DataView` và `TypedArray` phải xử lý đúng `byteOffset`/`byteLength`; một subarray không nhất thiết bắt đầu ở byte 0 của `ArrayBuffer` gốc.

**Zero-copy không đồng nghĩa zero-cost.** Vẫn có thể tốn phí tạo view, kiểm tra offset, chuyển kiểu, pin/lifetime của buffer, đồng bộ giữa luồng, copy ngầm ở thư viện và chi phí truy cập phân tán. Nếu buffer được tái sử dụng khi reader chưa đọc xong, zero-copy có thể làm sai dữ liệu dù benchmark rất nhanh.

## 9. Bảng chi phí của một pipeline học tập

Giả sử mỗi request đọc `ProgressRow[]` từ một nguồn JSON, rồi tính tổng thời gian học theo khóa học. Một đường đi có thể là:

```text
JSON bytes
  -> JSON.parse (object AoS + string)
  -> rows.filter(...) (mảng kết quả mới)
  -> toColumns(...) (ba TypedArray mới)
  -> sumColumns(...) (kernel nhanh)
  -> {matched, totalSeconds} (object kết quả)
  -> JSON.stringify(...) (chuỗi kết quả)
```

Để điều tra, hãy gắn từng chặng với loại chi phí:

| Chặng | Có thể cấp phát | Có thể sao chép/chuyển | Câu hỏi chẩn đoán |
|---|---|---|---|
| `JSON.parse` | Object/array/string mới | Byte JSON → object | Có thể lọc từ SQL trước khi chuyển payload không? |
| `filter` | Mảng mới | Sao chép tham chiếu phần tử được chọn | Có cần mảng trung gian hay chỉ cần đếm? |
| `toColumns` | Buffer cho từng cột | AoS → typed numerical columns | Cột có được tái sử dụng qua nhiều phép tính? |
| `sumColumns` | Thường ít dữ liệu tạm nếu viết đơn giản | Quét cột số | Bị giới hạn CPU, cache hay DRAM? |
| `JSON.stringify` | Chuỗi/byte đầu ra | Object → JSON | Có cần chuyển về object riêng trước khi encode? |
| Retry/queue/cache | Snapshot, log, entry | Có thể copy thêm qua ranh giới | Có dữ liệu bị giữ lâu hoặc xử lý lặp không? |

**Không được cộng đơn giản lượng cấp phát của mọi bước để suy ra live set.** Object và buffer có thể chết ở những thời điểm khác nhau; một số dữ liệu có thể được dùng chung. Ngoài ra, những bước có thể bị compiler tối ưu hoặc đẩy sang native implementation. Cần **profile allocation thực** để xác nhận nơi tốn bộ nhớ.

## 10. Ví dụ Node.js 20+: so kernel với pipeline chuyển biểu diễn

Đoạn chương trình tự chứa sau dùng cùng dữ liệu logic và cùng kết quả. Nó so sánh:

1. **Kernel AoS:** tổng hợp trực tiếp trên mảng object đã có.
2. **Kernel SoA:** tổng hợp trên các cột đã được chuyển từ trước.
3. **Pipeline AoS:** tổng hợp trên object rồi serialize kết quả.
4. **Pipeline SoA:** mỗi lần **tạo ba TypedArray mới**, tổng hợp và serialize.

```js
// diagnose.mjs — Node.js 20+, không cần thư viện ngoài.
import assert from "node:assert/strict";
import { performance } from "node:perf_hooks";

const n = Number(process.argv[2] ?? 200_000);
if (!Number.isSafeInteger(n) || n < 1000 || n > 2_000_000) {
  throw new Error("Cách dùng: node diagnose.mjs <count 1000..2000000>");
}

function makeRows(count) {
  const rows = new Array(count);
  for (let i = 0; i < count; i++) {
    rows[i] = {
      courseCode: i % 12,
      completed: i % 4 === 0,
      secondsSpent: i % 2000
    };
  }
  return rows;
}

function toSoA(rows) {
  const courseCode = new Uint16Array(rows.length);  // 2 byte/row
  const completed = new Uint8Array(rows.length);    // 1 byte/row
  const secondsSpent = new Uint32Array(rows.length); // 4 byte/row
  for (let i = 0; i < rows.length; i++) {
    courseCode[i] = rows[i].courseCode;
    completed[i] = rows[i].completed ? 1 : 0;
    secondsSpent[i] = rows[i].secondsSpent;
  }
  return { courseCode, completed, secondsSpent };
}

function sumAoS(rows) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;
  for (const row of rows) {
    if (row.courseCode !== 3) continue;
    matched++;
    if (row.completed) completed++;
    totalSeconds += row.secondsSpent;
  }
  return { matched, completed, totalSeconds };
}

function sumSoA(cols) {
  let matched = 0;
  let completed = 0;
  let totalSeconds = 0;
  for (let i = 0; i < cols.courseCode.length; i++) {
    if (cols.courseCode[i] !== 3) continue;
    matched++;
    if (cols.completed[i] !== 0) completed++;
    totalSeconds += cols.secondsSpent[i];
  }
  return { matched, completed, totalSeconds };
}

function pipelineAoS(rows) {
  return JSON.stringify({ version: 1, summary: sumAoS(rows) });
}

function pipelineSoA(rows) {
  const cols = toSoA(rows); // Chi phí chuyển đổi NẰM TRONG phép đo.
  return JSON.stringify({ version: 1, summary: sumSoA(cols) });
}

function percentile(sorted, q) {
  return sorted[Math.max(0, Math.ceil(q * sorted.length) - 1)];
}

function describe(values) {
  const s = [...values].sort((a, b) => a - b);
  return {
    samples: s.length,
    medianMs: Number(percentile(s, 0.5).toFixed(3)),
    p95Ms: Number(percentile(s, 0.95).toFixed(3)),
    minMs: Number(s[0].toFixed(3)),
    maxMs: Number(s[s.length - 1].toFixed(3))
  };
}

const rows = makeRows(n);
const cols = toSoA(rows); // Chuẩn bị dữ liệu ngoài microbenchmark.
const expected = sumAoS(rows);
assert.deepStrictEqual(sumSoA(cols), expected);
assert.equal(pipelineAoS(rows), pipelineSoA(rows));

const cases = [
  { name: "kernel_AoS", run: () => sumAoS(rows) },
  { name: "kernel_SoA", run: () => sumSoA(cols) },
  { name: "pipeline_AoS", run: () => pipelineAoS(rows) },
  { name: "pipeline_SoA", run: () => pipelineSoA(rows) }
];

for (let i = 0; i < 12; i++) {
  for (const testCase of cases) testCase.run(); // Warm-up.
}

const times = Object.fromEntries(cases.map(c => [c.name, []]));
let sink = 0;
for (let round = 0; round < 36; round++) {
  const order = round % 2 === 0 ? cases : [...cases].reverse();
  for (const testCase of order) {
    const start = performance.now();
    const result = testCase.run();
    times[testCase.name].push(performance.now() - start);
    sink += typeof result === "string"
      ? result.length
      : result.totalSeconds + result.completed;
  }
}

const summary = Object.fromEntries(
  cases.map(c => [c.name, describe(times[c.name])])
);
console.log(JSON.stringify({
  n, expected, payloadBytesInSoA: n * 7, summary, sink
}, null, 2));
```

Chạy từ thư mục chứa tệp minh họa:

```text
node --version
node diagnose.mjs 1000
node diagnose.mjs 200000
node diagnose.mjs 1000000
```

Trong mô hình SoA trên, payload của ba cột là **2 + 1 + 4 = 7 byte mỗi dòng**, chưa tính object `TypedArray`, `ArrayBuffer`, alignment, dữ liệu object nguồn và overhead engine. Một triệu dòng tương ứng **7.000.000 byte payload** của các cột, khoảng **6,68 MiB**. Con số này là **tính toán theo kiểu dữ liệu**, không phải một con số `heapUsed` được quan sát.

**Đọc kết quả đúng cách:** `kernel_SoA` được đo với cột đã tồn tại; `pipeline_SoA` phải trả giá tạo buffer và chuyển từng dòng. Nếu kernel SoA nhanh hơn mà pipeline SoA không nhanh hơn, đó là **bằng chứng chi phí chuyển đổi quan trọng trong workload mô phỏng**, không phải lý do phủ nhận ưu điểm locality của SoA khi dữ liệu đã ở dạng cột.

Ví dụ đã dùng cùng các giá trị số nguyên nhỏ, kết quả đầu ra được kiểm tra giống nhau và được tiêu thụ ở cuối mỗi lượt. Tuy vậy, **36 lượt trong một process chưa đủ cho khẳng định thống kê mạnh**, đặc biệt về p95/p99. Cần lặp nhiều process độc lập, phân tích nhiễu CPU/GC/JIT và đo ứng dụng thật nếu muốn quyết định triển khai.

## 11. Không đánh tráo: tốc độ kernel và chi phí toàn pipeline

Hãy lập bảng với ranh giới đo rõ ràng:

| Thí nghiệm | Có tính chuyển layout? | Có tính encode? | Câu hỏi đúng |
|---|---|---|---|
| `kernel_AoS` | Không | Không | Phép tổng hợp khi đã có object nhanh thế nào? |
| `kernel_SoA` | Không | Không | Phép tổng hợp khi đã có cột nhanh thế nào? |
| `pipeline_AoS` | Không | Có | Phần tính + encode của đường AoS mất bao nhiêu? |
| `pipeline_SoA` | **Có, mỗi lần** | Có | Đường chuyển cột rồi tính có lợi khi dùng một lần không? |
| API thật | Có thể còn decode, DB, auth, cache, queue | Có + network | Người dùng nhận phản hồi nhanh hơn không? |

Không nên lấy thời gian `kernel_SoA` so trực tiếp với `pipeline_AoS` rồi tuyên bố thay kiến trúc sẽ giảm latency theo tỷ lệ ấy. Cũng không nên đưa bước xây dữ liệu vào vùng đo của chỉ **một** phương án nếu hai đường trong sản phẩm thực có cùng trách nhiệm dựng dữ liệu.

Một kỹ thuật chẩn đoán là đặt **timing span** riêng cho `decode`, `convert`, `kernel`, `encode`, `commit`; sau đó đo **cả operation**. Tổng thời gian của một request tuần tự gần bằng tổng các pha đã định nghĩa, nhưng với các pha async chồng lấp phải tránh đếm trùng. **p95 của nhiều pha không cộng được thành p95 của request**; phải thu thập latency đầu cuối trực tiếp.

## 12. Khi nào chuyển đổi đáng giá? Mô hình khấu hao

Giả sử một lần chuyển AoS sang SoA tốn `C` thời gian, kernel AoS tốn `T_A` mỗi lượt và kernel SoA tốn `T_S` mỗi lượt. Nếu cùng dữ liệu SoA được dùng **m lần**:

```text
Tổng AoS:                m × T_A
Tổng SoA có chuyển đổi:  C + m × T_S

SoA thắng nếu:
    C + m × T_S < m × T_A

Với T_A > T_S:
    m > C / (T_A - T_S)
```

Ví dụ **số giả định**, không phải benchmark: `C = 20 ms`, `T_A = 6 ms`, `T_S = 2 ms`. Khi ấy m phải **lớn hơn 5**, tức ít nhất **6 lượt** (với m nguyên), thì đường SoA mới có tổng thời gian thấp hơn trong mô hình giản lược.

Trên ứng dụng thật còn phải tính **bộ nhớ giữ buffer, rủi ro cache miss, chi phí chuyển kết quả ngược, mutation giữa các lượt, concurrent readers và GC**. Nếu cột được duy trì sẵn trong storage, `C` trên đường request có thể nhỏ; đổi lại chi phí duy trì SoA ở mỗi write hoặc thay đổi entity tăng lên. Vì vậy, mô hình khấu hao phải gắn với **vòng đời và tần suất đọc/ghi**, không chỉ một lần gọi kernel.

## 13. GC và allocation: cần phân biệt byte mới với byte còn sống

Các khái niệm sau dễ bị dùng lẫn nhau:

| Đại lượng | Ý nghĩa | Ví dụ gây tăng |
|---|---|---|
| **Allocated bytes / operation** | Lượng bộ nhớ được cấp phát trong một thao tác | `new Map(old)`, object wrapper, mảng kết quả, buffer SoA. |
| **Allocation rate** | Số byte cấp phát mỗi giây | Nhiều request cùng tạo object tạm. |
| **Live set** | Bộ nhớ còn được các tham chiếu sống giữ lại | Snapshot cũ, cache, queue, reader giữ `subarray`. |
| **Peak memory** | Dung lượng cực đại trong khoảng quan sát | AoS và SoA cùng sống trong lúc chuyển đổi. |
| **GC pause / GC CPU** | Chi phí thu gom theo runtime | Tần suất cấp phát và tính chất đối tượng đang sống. |

Ví dụ, một pipeline có thể tạo `7 MiB` buffer SoA rồi giải phóng tham chiếu sau khi trả kết quả. **Bộ nhớ đỉnh** vẫn có thể tăng trong khi cả AoS và SoA cùng tồn tại; **live set dài hạn** không nhất thiết tăng tương ứng. Một pipeline khác giữ mọi snapshot để phục vụ undo có thể có live set lớn dù allocation rate thấp.

GC hiện đại không phải lúc nào cũng dừng toàn ứng dụng để quét toàn heap. Cơ chế theo thế hệ, concurrent marking, vùng cấp phát và tối ưu runtime thay đổi chi phí. **Không thể kết luận “cứ giảm số object là p99 tự giảm”**: nếu cách thay thế tạo thêm CPU work, truy cập bộ nhớ phân tán hoặc contention, tail latency vẫn có thể xấu đi.

## 14. Java: dùng JFR và JMH để tìm allocation/boxing thực tế

Để xác định **wrapper nào thật sự được tạo trong JVM**, nên kết hợp:

1. **Java Flight Recorder (JFR):** thu mẫu/sự kiện cấp phát, CPU và GC trên runtime phù hợp. Các sự kiện allocation theo TLAB/ngoài TLAB không nhất thiết là thống kê đầy đủ từng object; cần hiểu cấu hình và sampling.
2. **GC logging:** theo dõi tần suất, pause, heap trước/sau GC. Trên nhiều bản HotSpot/JDK 9+, tùy chọn `-Xlog:gc*` hỗ trợ log GC.
3. **Allocation/CPU profiler:** xác định call path gây tạo wrapper, mảng, collection hoặc chuyển đổi.
4. **JMH:** thử kernel đã cô lập với warm-up, measurement, fork và tiêu thụ kết quả; nên đo cả phương án **có chi phí tạo dữ liệu** nếu đó là câu hỏi thực.

Ví dụ lệnh JDK 17+ để chạy một chương trình đã được biên dịch và ghi dữ liệu profiling:

```text
java -Xlog:gc -XX:StartFlightRecording=filename=diagnostics.jfr,settings=profile BoxingDiagnostics
```

Đây là lệnh **minh họa để người học tự thực hiện**, không phải phép đo được cung cấp sẵn trong bài. Cấu hình JFR, tên event, mức sampling và công cụ phân tích cần phù hợp bản JDK thực tế. `JMH` là một thư viện/harness bổ sung, **không tự có trong JDK chuẩn**; không dùng `System.nanoTime()` một lần rồi khẳng định JVM đã tối ưu ổn định.

Khi so `List<Long>` và `long[]`, cần phân biệt **thời gian duyệt**, **thời gian chuyển đổi từ nguồn**, **vòng đời của wrapper** và **chi phí xây lại DTO**. Việc JIT loại một số object ở microbenchmark không bảo đảm tương tự xảy ra khi object được giữ trong Map, callback hoặc collection của ứng dụng thật.

## 15. JavaScript: profiler, memory counters và giới hạn của phép đo

Với Node.js, có thể dùng CPU profile, heap snapshot hoặc công cụ allocation timeline để tìm **danh sách object và TypedArray được tạo**. `process.memoryUsage()` cung cấp số liệu tại thời điểm đo, nhưng:

- `heapUsed` không bao phủ mọi vùng bộ nhớ của `ArrayBuffer`/TypedArray theo cùng cách trên mọi phiên bản; cần xem các trường như `arrayBuffers`, `external` và RSS theo phạm vi đã công bố.
- Chênh lệch `heapUsed_after - heapUsed_before` **không phải** số byte đã cấp phát trong lúc chạy: GC có thể diễn ra giữa hai lần đo, và bộ nhớ được cấp phát rồi giải phóng vẫn có thể biến mất khỏi phép trừ.
- Gọi GC thủ công giữa những lượt benchmark thay đổi chế độ vận hành, có thể làm đẹp một chỉ số nhưng không đại diện tải thật.
- Heap snapshot có thể tạo overhead và ngắt hoạt động; nên chọn lúc thu thập thích hợp, đặc biệt với dịch vụ đang phục vụ.

Một bảng quan sát hữu ích:

| Nơi quan sát | Câu hỏi | Loại bằng chứng |
|---|---|---|
| CPU profile | Thời gian nằm ở `toSoA`, `JSON.parse` hay `sumSoA`? | Stack mẫu và tỷ trọng CPU. |
| Allocation profile | Những object/buffer nào được tạo nhiều? | Sample hoặc thống kê cấp phát có giới hạn đo. |
| Memory timeline | Cột mới có bị giữ lại qua nhiều request? | Đường heap, buffer, RSS, snapshot. |
| GC logs/traces | Pause có trùng những request chậm không? | Sự kiện GC và phân bố latency. |
| End-to-end tracing | Chuyển layout chiếm bao nhiêu thời gian của API? | Span conversion, kernel, encode, DB. |

**Tìm quan hệ nhân quả bằng thí nghiệm có kiểm soát:** nếu giả thuyết là `toSoA` tạo buffer quá nhiều, thử tái sử dụng buffer với quyền sở hữu an toàn hoặc duy trì cột lâu hơn, sau đó so cả allocation và p95. Chỉ thấy `ArrayBuffer` trong heap chưa chứng minh nó là điểm nghẽn.

## 16. Chẩn đoán copy thừa ở ranh giới bất biến

DOP khuyến khích **dữ liệu không bị sửa ngoài kiểm soát**, nhưng có nhiều mức thực thi:

| Chiến lược | Ưu điểm | Chi phí cần đo |
|---|---|---|
| Clone sâu toàn trạng thái mỗi command | Cô lập nhiều nhánh dữ liệu | O(n) bản sao, bộ nhớ đỉnh, GC, dữ liệu lớn. |
| Clone nông đường đi thay đổi | Giữ phiên bản cũ ở ranh giới | Mỗi Map/mảng thường vẫn cần copy các entry ở tầng tương ứng. |
| Persistent structure / structural sharing | Dùng lại những nhánh không đổi | Nút trung gian, con trỏ, locality và giữ phiên bản cũ. |
| Mutable accumulator cục bộ | Không cấp phát object mới cho mọi phép cộng | Cần bảo đảm không lộ alias khi công bố. |
| Copy-on-write theo chunk | Chỉ copy chunk bị ghi | Chi phí clone chunk, metadata và vòng đời snapshot. |
| Double buffer | Writer có buffer riêng, reader đọc buffer đã công bố | Hai vùng dữ liệu, sync và quy tắc tái sử dụng. |

Một tối ưu quan trọng là **tránh copy lặp trong vòng lặp nóng**: thay vì mỗi sự kiện tạo một bản `new Map(old)`, có thể gom các sự kiện cùng batch, áp dụng trên một vùng làm việc được sở hữu riêng rồi xây một snapshot mới tại điểm commit. Tuy nhiên, nó làm thay đổi **thời điểm công bố**. Nếu hệ thống yêu cầu mỗi command phải tạo revision hoặc phát event riêng, không được gộp tùy tiện chỉ vì nhanh hơn.

Nếu dùng shallow copy với object con còn mutable, hai snapshot có thể bị sửa đồng thời qua alias. **Bỏ một bản copy chỉ an toàn khi đã chứng minh quyền sở hữu, tính bất biến hoặc cơ chế đồng bộ**, không phải khi test nhỏ tình cờ chưa phát hiện lỗi.

## 17. AoS, SoA, AoSoA và chi phí truy cập thực

Trong một mô phỏng hoặc kho phân tích, cách bố trí quyết định bao nhiêu dữ liệu cần tải:

| Bố trí | Lợi thế tiềm năng | Chi phí không nên bỏ sót |
|---|---|---|
| **AoS** (`Particle[]`) | Dễ đọc nhiều trường của cùng entity; API object tự nhiên. | Object/header/tham chiếu có thể tăng RAM và cache miss. |
| **SoA** (các mảng `x[]`, `vx[]`) | Quét cột số liên tục, dễ batch và có thể vectorize. | Xây/chuyển cột, đồng bộ độ dài, mapping entity ID. |
| **AoSoA** (cột trong các chunk nhỏ) | Tối ưu working set, theo block, phù hợp system cố định. | Metadata chunk, xử lý tail lane, di chuyển entity. |
| **ECS archetype/chunk** | Chỉ quét component system cần, tận dụng locality. | Query, structural changes, cập nhật mapping và scheduling. |

Nếu một Movement System chỉ đọc `Position` và `Velocity`, SoA/AoSoA có thể giảm dữ liệu cold phải tải. Nhưng nếu mỗi frame nhận object JSON, chuyển thành cột, tính một lần rồi lại build object, **chi phí conversion có thể lấn át kernel**.

Khi ECS xóa entity bằng **swap-and-pop**, phần tử cuối đổi slot vật lý. Mọi bảng ánh xạ `entity ID → slot` phải cập nhật; index ngoài có thể cần version/generation để tránh stale handle. Một phép đo chỉ tính `x[i] += vx[i] * dt` không đại diện chi phí **cả tick** gồm tạo/xóa entity, query, đồng bộ và snapshot/render.

## 18. SIMD và thay đổi độ rộng số: nhanh hơn có giữ cùng nghĩa?

Khi chuyển `number[]` hoặc `double[]` thành `Float32Array`/`float[]`, có thể giảm byte payload và tạo cơ hội SIMD. Nhưng đây **không chỉ là thay layout**: kiểu `float32` có ít bit chính xác hơn `float64`, nên dữ liệu có thể bị làm tròn ngay lúc ghi vào cột.

```js
const precise = 16_777_217;
const narrow = Float32Array.of(precise);

console.log(narrow[0]); // 16777216 (float32 không giữ đúng số này)
console.log(narrow[0] === precise); // false
```

Nếu hợp đồng yêu cầu đếm ID, tiền, byte offset hoặc thời gian chính xác, không được đổi sang float32 để giảm traffic mà không đánh giá miền số. Với tọa độ mô phỏng cho phép sai số, float32 có thể phù hợp; kiểm thử cần có **dung sai** hoặc yêu cầu tương đương bit tường minh.

SIMD cũng không đồng nghĩa mọi vòng lặp sẽ được vector hóa: phụ thuộc giữa iteration, aliasing, gather/scatter, branch, phần đuôi block và phép reduction có thể cản trở. Một vector có nhiều lane không tự làm DRAM truyền dữ liệu nhanh tương ứng. Hãy dùng profiler/compile diagnostics và đo cả throughput lẫn bộ nhớ, không suy luận từ tên kiểu.

## 19. Cẩn thận với zero-copy ở ranh giới I/O và tuần tự hóa

Với dữ liệu nhị phân, việc dùng view lên buffer tránh sao chép có thể có ích trong đường nóng. Nhưng vẫn cần **hợp đồng wire**: byte order, độ rộng trường, signedness, version, offset, alignment và số byte còn lại.

```js
const bytes = new Uint8Array(16);
const tail = bytes.subarray(4, 12);

// Đọc đúng vùng tail thay vì vô tình bắt đầu từ đầu buffer gốc.
const view = new DataView(
  tail.buffer,
  tail.byteOffset,
  tail.byteLength
);
view.setUint32(0, 0x12345678, false); // Big-endian theo hợp đồng.
console.log([...tail.slice(0, 4)]); // [18, 52, 86, 120]
```

`DataView` không nhất thiết sao chép payload, nhưng `tail.slice(0, 4)` trong ví dụ tạo bản sao để hiển thị. Một `Buffer` được dùng qua network API cũng không được tự kết luận là “zero-copy end-to-end”; thư viện, kernel hệ điều hành, TLS, nén hoặc protocol có thể tạo thêm copy ở các tầng khác.

Nguy cơ thường gặp: reader giữ view qua một buffer pool trong khi writer tái sử dụng chính buffer ấy. Kết quả là **dữ liệu biến đổi ngoài ý muốn**. Nếu muốn giảm copy, phải thiết kế **lifetime, ownership và publish/synchronize** tương ứng; không được giảm chi phí bằng cách làm mất khả năng đọc dữ liệu đúng.

## 20. Từng bước điều tra trên một dịch vụ thật

Một quy trình chẩn đoán lặp lại được:

1. **Đặt vấn đề và metric:** CPU cao, p95 API chậm, GC pause, bộ nhớ đỉnh hay throughput batch thấp? Chọn một metric chính và guardrails về đúng dữ liệu, p99, lỗi.
2. **Khoanh vùng đường dữ liệu:** ghi rõ input dạng gì, từng bước decode → transform → convert → encode, vị trí copy, cấp phát và các hệ thống ngoài.
3. **Đo baseline đầu cuối:** thời gian request/job, lưu lượng, n bản ghi, tỷ lệ lọc, mức đồng thời, runtime, heap, tải nền và kích thước batch.
4. **Dùng profile để tìm hotspot:** CPU, allocation, GC, I/O và tracing; xác nhận phần conversion/boxing có chiếm tỷ lệ đáng kể không.
5. **Tạo microbenchmark có hợp đồng đúng:** hai cách thực hiện cùng input/output, warm-up, nhiều process, tiêu thụ kết quả, không bỏ validation cần thiết.
6. **Đo conversion riêng và toàn pipeline:** phân biệt kernel trên dữ liệu đã có sẵn với việc tạo dữ liệu mới mỗi request.
7. **Thử can thiệp nhỏ:** primitive specialization, gộp vòng lặp, batch, structural sharing, buffer ownership hoặc lưu SoA lâu dài.
8. **Kiểm thử tương đương:** số học, null/missing, thứ tự, ID, entity mapping, tail lane, serialization và rollback/snapshot.
9. **Đo lại end-to-end dưới tải:** phân bố latency, throughput, allocation, GC, bộ nhớ đỉnh và sai khác giữa median/p95/p99.
10. **Quyết định dựa trên giá trị ròng:** nếu lợi ích nằm trong nhiễu hoặc chi phí bảo trì quá cao, giữ giải pháp rõ và đơn giản.

Sơ đồ vòng lặp điều tra:

```mermaid
flowchart TD
    A[Quan sát triệu chứng] --> B[Profile và truy vết đường dữ liệu]
    B --> C[Khoanh vùng boxing/copy/conversion]
    C --> D[Giả thuyết có thể bác bỏ]
    D --> E[Microbenchmark và kiểm thử tính đúng]
    E --> F[Đo component / end-to-end]
    F --> G{Có cải thiện đủ và giữ guardrails?}
    G -->|Có| H[Chấp nhận + giám sát regression]
    G -->|Không| B
```

## 21. Dấu hiệu chẩn đoán và phương án can thiệp

| Dấu hiệu quan sát | Giả thuyết cần kiểm tra | Can thiệp đáng thử | Guardrail |
|---|---|---|---|
| Nhiều `Long`/`Integer` xuất hiện trong allocation profile | Boxing qua collection generic hoặc stream | `long[]`, `LongStream`, primitive collection có hợp đồng phù hợp | Null semantics, overflow, thứ tự. |
| `Array.filter/map` gây nhiều array tạm | Pipeline nhiều lượt quét | Loop fusion / iterator / accumulator cục bộ | Kết quả, xử lý dữ liệu thiếu, side effect. |
| `new Map(existing)` lặp sau mỗi command | Clone toàn bảng vì immutable state | Batch, persistent map, chia vùng state | Snapshot cũ, revision/event semantics. |
| TypedArray được tạo liên tục mỗi request | AoS → SoA rồi dùng một lần | Duy trì cột lâu hơn hoặc giữ AoS | Đồng bộ cập nhật, memory peak, ID alignment. |
| Kernel SoA nhanh nhưng API không cải thiện | Conversion, DB, encode hoặc queue chiếm phần lớn | Profile/tối ưu hotspot thực | p95/p99 toàn request. |
| Byte copy tăng trên đường network | Buffer bị clone ở nhiều lớp | View, streaming, reuse có kiểm soát | Ownership, byte order, integrity. |
| GC pause tăng khi traffic lớn | Allocation rate và live set tăng | Giảm object tạm, giới hạn snapshot/cache | RSS, tail latency, tính đúng. |
| SIMD không đem lại speedup | Bị memory bandwidth/dependency giới hạn | Thay access pattern, block size, giảm traffic | Sai số, tail lane, overflow. |

**Đừng chỉ nhìn tên hàm xuất hiện trong profile.** Một thư viện clone có thể tốn CPU nhưng cũng là nơi duy nhất bảo vệ ownership khi giao dữ liệu giữa các luồng. Trước khi xóa nó, hãy chứng minh cơ chế thay thế bảo vệ được tính nhất quán và vòng đời dữ liệu.

## 22. Những sai lầm thường gặp

| Nhầm lẫn | Điều cần hiểu đúng |
|---|---|
| “Một `number` trong JavaScript luôn là object boxed trên heap.” | Primitive number và representation nội bộ của engine không tương đương object `new Number()`. |
| “Mỗi autoboxing Java chắc chắn có một allocation mới.” | Wrapper cache và JIT optimization có thể thay đổi số object thực. |
| “`List<Long>` chỉ khác `long[]` ở cú pháp.” | Collection lưu tham chiếu/wrapper và có hợp đồng null, identity, API khác. |
| “Spread tạo deep copy.” | Spread tạo bản sao nông ở tầng ngoài. |
| “`subarray` copy byte nên an toàn hơn view.” | `subarray` tạo view chia sẻ buffer; `slice` của TypedArray mới copy. |
| “Zero-copy là không có bất kỳ overhead nào.” | Còn view metadata, lifetime, sync, byte order và copy ẩn ở các tầng khác. |
| “Dùng SoA/SIMD thì không cần đo conversion.” | Conversion có thể vượt lợi ích kernel, nhất là dùng một lần. |
| “Ít allocation hơn chắc chắn có p99 thấp hơn.” | GC, CPU, cache, contention, I/O và live set cùng ảnh hưởng. |
| “`Float32Array` chỉ thay bố trí, không đổi dữ liệu.” | Độ rộng float có thể làm tròn/mất chính xác. |
| “Microbenchmark nhanh chứng minh API nhanh.” | Phải đo tỷ trọng kernel và đường đầu cuối. |
| “Không có profiler thì dùng chênh `heapUsed` là đủ.” | Chênh heap không phải lượng allocation và có thể bỏ qua bộ nhớ buffer. |
| “Bỏ clone vì test đơn luồng vẫn đúng.” | Aliasing và vòng đời đồng thời có thể gây lỗi khi tải thực. |

## 23. Checklist trước khi quyết định tối ưu

1. **Đầu vào có dạng nào?** Primitive array, wrapper collection, object AoS, JSON, columnar hay ECS chunk?
2. **Hợp đồng dữ liệu ra sao?** Null/missing, dấu, độ rộng, đơn vị, ID, thứ tự và khả năng cập nhật?
3. **Ai sở hữu buffer và object?** Có alias mutable hoặc reader giữ snapshot không?
4. **Chi phí boxing có thực sự được quan sát?** Có bằng chứng allocation/CPU thay vì chỉ suy từ cú pháp?
5. **Sao chép ở đâu?** Shallow/deep, `slice`/`subarray`, `new Map`, serialize, truyền qua API?
6. **Chuyển đổi bao nhiêu lần?** Một lần khi nạp, một lần mỗi request hay một lần cho mỗi batch?
7. **Có tái sử dụng dữ liệu đã chuyển không?** Bao nhiêu kernel/reader dùng chung trước khi dữ liệu thay đổi?
8. **Kernel chiếm bao nhiêu tổng thời gian?** Đã dùng tracing/profile để xác nhận chưa?
9. **Lợi ích chịu ảnh hưởng bởi cache và SIMD không?** Đã thử dữ liệu nhỏ/lớn, ngẫu nhiên và phần đuôi?
10. **Có đo đầy đủ CPU, GC, allocation, RSS và p95/p99 không?** Có phù hợp với tải thật không?
11. **Có giữ tính đúng sau tối ưu?** Kiểm thử số học, đồng bộ, entity mapping và serialization?
12. **Có đường rollback/giám sát không?** Nếu bản mới xấu hơn trong sản xuất, có thể quay về an toàn không?

## 24. Bài tập vận dụng

Một nền tảng học tập có một API phân tích 2 triệu bản ghi tiến độ. Dữ liệu được nạp thành object JavaScript, chuyển sang ba `TypedArray` để tổng hợp, sau đó serialize JSON. Một dịch vụ Java độc lập dùng `List<Long>` để tính tổng thời gian và chuyển thành `long[]` trước khi xuất báo cáo.

1. **Vẽ data flow:** xác định từng ranh giới có thể phát sinh boxing/unboxing, copy hoặc conversion trong hai dịch vụ. Nêu ít nhất một trường hợp chỉ tạo view mà không copy payload.
2. **Đối chiếu Java:** phân tích sự khác nhau giữa `List<Long>` và `long[]` về null, số byte và truy cập cache. Vì sao không thể khẳng định cứ một phần tử `Long` là một allocation mới?
3. **Chạy chương trình Java:** kiểm tra `sumBoxed` và `sumPrimitive` cho cùng kết quả với dữ liệu hợp lệ. Điều gì xảy ra nếu một phần tử của `List<Long>` bằng `null`?
4. **Đo hai tầng:** chạy `diagnose.mjs` với 1.000, 200.000, 1.000.000 dòng. So `kernel_AoS`/`kernel_SoA` rồi so `pipeline_AoS`/`pipeline_SoA`. Vì sao không được so chéo hai ranh giới?
5. **Tính payload:** với `Uint16Array courseCode`, `Uint8Array completed`, `Uint32Array secondsSpent`, tính byte payload tối thiểu của 2 triệu dòng. Kể thêm các vùng bộ nhớ không nằm trong phép nhân ấy.
6. **Khấu hao conversion:** giả sử chuyển đổi tốn 20 ms, AoS kernel 6 ms, SoA kernel 2 ms mỗi lượt. Cần tái sử dụng cùng cột ít nhất bao nhiêu lượt thì SoA có tổng thời gian thấp hơn theo mô hình đơn giản?
7. **Chỉ ra semantic risk:** nếu chuyển `number` chứa 16.777.217 thành `Float32Array`, giá trị nào được lưu? Điều đó ảnh hưởng ra sao khi trường đại diện ID hoặc số tiền?
8. **Zero-copy:** viết test chứng minh `subarray` nhìn thấy thay đổi từ mảng gốc còn `slice` không. Đề xuất cơ chế ownership khi buffer dùng cho một worker bất đồng bộ.
9. **Đọc profiler:** trong một thử nghiệm, CPU giảm ở kernel nhưng GC pause tăng và API p99 xấu đi. Hãy đề xuất ba phép đo bổ sung để xác định có phải conversion/cấp phát là nguyên nhân.
10. **ECS/SIMD:** một Movement System quét `Position` nhanh hơn trong SoA nhưng liên tục thêm/xóa entity. Những chi phí structural changes, mapping, sync và tail lane nào cần đưa vào benchmark toàn tick?
11. **Đưa ra quyết định:** nêu trường hợp nên giữ AoS, trường hợp nên duy trì SoA lâu dài và trường hợp nên dùng buffer pool. Với mỗi lựa chọn, viết một guardrail tính đúng.

**Ghi nhớ:** **Đóng hộp, sao chép và chuyển đổi biểu diễn là những chi phí riêng, có thể cộng dồn hoặc bị che bởi benchmark hẹp.** Trong DOP, hãy truy vết đường dữ liệu từ đầu vào tới đầu ra, đo allocation/GC cùng CPU, phân biệt copy và view, xác định quyền sở hữu và khả năng tái sử dụng trước khi chuyển AoS sang SoA/AoSoA, dùng ECS, batch hay SIMD. Tốc độ của một kernel chỉ là một phần bằng chứng; một tối ưu đáng giữ phải bảo toàn hợp đồng và cải thiện chỉ số ứng dụng thực trên workload đại diện.
