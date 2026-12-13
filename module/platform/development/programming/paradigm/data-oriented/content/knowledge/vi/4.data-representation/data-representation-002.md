# Dữ liệu có kiểu tĩnh và cấu trúc dữ liệu tổng quát

Trong **Data Oriented Programming (DOP)**, ta bắt đầu bằng câu hỏi: dữ liệu có hình dạng gì, những thao tác nào được phép, và chương trình thực sự đọc/ghi những trường nào? Kiểu tĩnh giúp mô tả hợp đồng dữ liệu để phát hiện nhiều lỗi trước khi chạy. Cấu trúc dữ liệu tổng quát giúp tổ chức và xử lý tập dữ liệu mà không buộc logic phải gắn với một lớp đối tượng cụ thể. Khi xét thêm cách bố trí bộ nhớ, hai công cụ này còn giúp lựa chọn biểu diễn phù hợp với khối lượng công việc.

Bài này thuộc chương **Biểu diễn dữ liệu**. Trọng tâm là phân biệt *hợp đồng kiểu* với *bố trí dữ liệu thực tế*, sử dụng cấu trúc dữ liệu tổng quát và generic, rồi chọn cách biểu diễn khi cần xử lý theo lô, cải thiện tính cục bộ bộ nhớ hoặc hướng tới SIMD/ECS.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích kiểu tĩnh kiểm tra những gì và vì sao vẫn cần xác thực dữ liệu lúc chạy.
- Chọn giữa record/struct, kiểu hợp (union), mảng, danh sách, tập hợp và bảng tra cứu theo cách dữ liệu được truy cập.
- Viết hàm generic xử lý dữ liệu đầu vào có cấu trúc rõ ràng, tách thuật toán khỏi mô hình miền.
- Phân biệt **Array of Structures (AoS)** với **Structure of Arrays (SoA)** và nhận diện tình huống mỗi cách có lợi.
- Thiết kế một luồng xử lý mà bất biến dữ liệu, ranh giới đột biến và chi phí chuyển đổi đều được thể hiện rõ.

## 2. Kiểu tĩnh mô tả hợp đồng, không tự quyết định bố trí bộ nhớ

**Kiểu tĩnh (static typing)** là cơ chế kiểm tra sự phù hợp của kiểu dựa trên thông tin có sẵn trước khi chương trình chạy. Tùy ngôn ngữ, kiểu có thể được khai báo hoặc suy luận. Ví dụ, khi một hàm yêu cầu số nguyên nhưng phía gọi truyền chuỗi, bộ kiểm tra kiểu có thể phát hiện lỗi sớm.

Ví dụ TypeScript cho sự kiện học tập:

~~~typescript
type LearningEvent = Readonly<{
  learnerId: string;
  courseId: string;
  secondsSpent: number;
  outcome: "started" | "completed";
}>;

const event: LearningEvent = {
  learnerId: "L01",
  courseId: "C02",
  secondsSpent: 180,
  outcome: "completed",
};

// Lỗi kiểu khi kiểm tra TypeScript:
// const wrong: LearningEvent = { ...event, outcome: "unknown" };
~~~

Hợp đồng trên giúp trình biên dịch kiểm tra sự hiện diện và loại của các trường. Giá trị `outcome` chỉ chấp nhận hai nhãn đã khai báo, khiến các nhánh xử lý dễ bao quát hơn. `Readonly` giúp hạn chế thay đổi các thuộc tính *qua tham chiếu được kiểm tra kiểu*.

Tuy nhiên, có ba giới hạn cần phân biệt:

1. **Kiểu tĩnh không tự xác thực dữ liệu ngoài chương trình.** JSON từ API, tệp, cơ sở dữ liệu hoặc đầu vào người dùng vẫn cần kiểm tra khi chạy. Khai báo `LearningEvent` không biến dữ liệu JSON bất kỳ thành sự kiện hợp lệ.
2. **Kiểu tĩnh không luôn biểu diễn được mọi quy tắc nghiệp vụ.** `secondsSpent: number` không tự chứng minh giá trị là số hữu hạn, không âm hoặc nằm trong giới hạn mong đợi.
3. **Kiểu tĩnh không đồng nghĩa với dữ liệu nằm liên tục trong RAM.** TypeScript xóa thông tin kiểu khi chuyển thành JavaScript; cách máy JavaScript lưu các đối tượng phụ thuộc vào runtime. Những ngôn ngữ khác như Rust, Go, Java hay C# có quy tắc bố trí và thực thi khác nhau.

Vì vậy, cần đặt hai câu hỏi riêng: **“Dữ liệu nào hợp lệ?”** và **“Dữ liệu nằm ở đâu, được truy cập theo thứ tự nào?”**. Câu hỏi thứ nhất liên quan tới kiểu và xác thực; câu hỏi thứ hai liên quan tới cấu trúc dữ liệu và hiệu năng.

### 2.1. Dùng kiểu hợp để biểu diễn những trạng thái hợp lệ

Khi một kết quả có thể thành công hoặc thất bại, mô hình dưới đây biểu diễn hai khả năng rõ ràng:

~~~typescript
type Result<T, E> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: E };

function parseCourseId(raw: string): Result<string, string> {
  const normalized = raw.trim();
  if (normalized.length === 0) {
    return { ok: false, error: "Mã khóa học không được rỗng" };
  }
  return { ok: true, value: normalized };
}

const result = parseCourseId(" C02 ");
if (result.ok) {
  console.log(result.value); // "C02"
} else {
  console.error(result.error);
}
~~~

Trường phân biệt `ok` cho phép TypeScript thu hẹp kiểu trong từng nhánh. So với một record có cả `value?` và `error?`, kiểu hợp hạn chế việc vô tình tạo trạng thái “vừa có kết quả, vừa có lỗi”. Đây là cách dùng kiểu để biểu diễn *các khả năng có nghĩa* của dữ liệu.

## 3. “Cấu trúc dữ liệu tổng quát” có hai tầng nghĩa

Khái niệm này thường được dùng theo hai nghĩa bổ trợ nhau:

- **Cấu trúc có thể tái sử dụng:** mảng, danh sách, stack, queue, set, map, cây, bảng băm… Mỗi cấu trúc tổ chức việc lưu trữ và truy cập theo một cách.
- **Cấu trúc được tham số hóa theo kiểu (generics):** `Array<T>`, `Set<T>`, `Map<K, V>` hoặc `Result<T, E>`. Một thuật toán/cấu trúc hoạt động với nhiều loại phần tử mà vẫn giữ kiểm tra kiểu.

| Cấu trúc | Tình huống phù hợp | Điểm cần cân nhắc |
| --- | --- | --- |
| Record / struct | Một bản ghi có các trường xác định, chẳng hạn một lượt học | Đọc cả bản ghi thuận tiện; nếu chỉ quét một trường trên rất nhiều bản ghi, bố trí theo cột có thể tốt hơn |
| Array / slice / list tuần tự | Duyệt theo thứ tự, xử lý hàng loạt, truy cập theo chỉ số | Chèn/xóa giữa dãy thường tốn công; biểu diễn bộ nhớ phụ thuộc ngôn ngữ và loại phần tử |
| `Map<K, V>` / bảng băm | Tra số liệu theo khóa như `courseId` | Phát sinh chi phí khóa/bộ nhớ; thứ tự và độ phức tạp cụ thể tùy cấu trúc, triển khai |
| `Set<T>` | Kiểm tra thành viên hoặc loại trùng ID | Không tự lưu số lần xuất hiện; cần bảo đảm ý nghĩa bằng nhau của khóa |
| Queue / stack | Xử lý theo hàng đợi hoặc LIFO | Hợp thao tác thêm/lấy ở đầu thích hợp; kém phù hợp nếu cần tìm tùy ý |
| Kiểu hợp (tagged union) | Nhiều biến thể cùng đi qua một luồng xử lý | Mỗi nhánh cần được xử lý đúng, nhất là khi thêm biến thể mới |
| Mảng số có kiểu, ví dụ `Float32Array` | Quét hoặc tính toán trên dãy số dày đặc | Cần chú ý độ chính xác số, kích thước và cách đồng bộ chỉ số |

Không có cấu trúc nào “tốt nhất” cho mọi tác vụ. Ví dụ, danh sách record dễ hiển thị từng sự kiện, còn map theo `courseId` giúp truy vấn tổng hợp sau khi đã tính toán. Cấu trúc đầu vào, cấu trúc trung gian và cấu trúc đầu ra không nhất thiết phải giống nhau.

## 4. Generic giữ thuật toán độc lập với dữ liệu miền

Thay vì viết một hàm đếm riêng cho sự kiện học tập và một hàm đếm khác cho giao dịch, có thể truyền vào quy tắc lấy khóa:

~~~typescript
function countBy<T, K>(
  rows: readonly T[],
  keyOf: (row: T) => K,
  include: (row: T) => boolean = () => true
): ReadonlyMap<K, number> {
  const counts = new Map<K, number>();

  for (const row of rows) {
    if (!include(row)) continue;
    const key = keyOf(row);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  return counts;
}

const events: readonly LearningEvent[] = [
  { learnerId: "L01", courseId: "C02", secondsSpent: 180, outcome: "completed" },
  { learnerId: "L02", courseId: "C02", secondsSpent: 240, outcome: "started" },
  { learnerId: "L03", courseId: "C03", secondsSpent: 300, outcome: "completed" },
];

const completions = countBy(
  events,
  (event) => event.courseId,
  (event) => event.outcome === "completed"
);

console.log(completions.get("C02")); // 1
console.log(completions.get("C03")); // 1
~~~

Ở đây:

- `T` đại diện cho kiểu bản ghi, `K` đại diện cho kiểu khóa. TypeScript suy luận các kiểu này từ đối số.
- `keyOf` và `include` cung cấp chính sách của bài toán; `countBy` chỉ thực hiện thuật toán duyệt và đếm.
- Một `Map` có thể được cập nhật *cục bộ bên trong hàm*. Phía gọi nhận kiểu `ReadonlyMap`, nhờ đó giao diện không yêu cầu người dùng sửa kết quả. Đây là ranh giới đột biến rõ ràng, dù `ReadonlyMap` chỉ được kiểm tra tại thời điểm biên dịch TypeScript.
- Vòng lặp tính trực tiếp, không tạo mảng trung gian như cách `filter(...).map(...)`. Ưu điểm này đáng quan tâm khi dữ liệu lớn; với dữ liệu nhỏ, chọn cách diễn đạt dễ đọc nhất.

Generic không bảo đảm thuật toán đúng hay nhanh hơn. Nó giúp **diễn đạt quy tắc chung một lần** và giữ kiểu của đầu vào/đầu ra nhất quán. Nếu một hàm generic cần hàng loạt ràng buộc phức tạp hoặc kiểm tra kiểu động liên tục, hãy cân nhắc API chuyên biệt dễ hiểu hơn.

## 5. Bảo vệ ranh giới: từ dữ liệu không rõ kiểu đến dữ liệu hợp lệ

Dữ liệu từ mạng thường có kiểu `unknown` cho đến khi được xác thực:

~~~typescript
function isLearningEvent(input: unknown): input is LearningEvent {
  if (typeof input !== "object" || input === null) return false;

  const row = input as Record<string, unknown>;
  return (
    typeof row.learnerId === "string" &&
    row.learnerId.length > 0 &&
    typeof row.courseId === "string" &&
    row.courseId.length > 0 &&
    typeof row.secondsSpent === "number" &&
    Number.isFinite(row.secondsSpent) &&
    row.secondsSpent >= 0 &&
    (row.outcome === "started" || row.outcome === "completed")
  );
}

const incoming: unknown = JSON.parse(
  '{"learnerId":"L01","courseId":"C02","secondsSpent":180,"outcome":"completed"}'
);

if (!isLearningEvent(incoming)) {
  throw new Error("Dữ liệu sự kiện không hợp lệ");
}

// Sau kiểm tra, incoming được thu hẹp thành LearningEvent.
const counts = countBy([incoming], (event) => event.courseId);
~~~

Hàm trên là ví dụ kiểm tra các trường được bài toán sử dụng, chưa phải bộ kiểm định đầy đủ: nó chưa xác thực độ dài tối đa, định dạng ID, tính nguyên của giây học hoặc cấm trường lạ. Trong hệ thống thực tế, hãy bổ sung quy tắc theo hợp đồng API và nhu cầu nghiệp vụ.

Một quy trình biểu diễn dữ liệu rõ ràng là:

~~~text
Nguồn ngoài (unknown)
        |
        v
  Kiểm tra + chuẩn hóa
        |
        v
 Bản ghi có hợp đồng rõ ràng
        |
        v
 Biến đổi / lọc / tổng hợp
        |
        v
 Dữ liệu đầu ra đúng mục đích
~~~

Nếu quy tắc quan trọng như “không âm”, “ID duy nhất” hoặc “giá trị thuộc danh mục cho phép” chưa được bảo đảm bằng kiểu, hãy kiểm tra chúng ở ranh giới thích hợp. Kiểu tĩnh và xác thực khi chạy **bổ sung cho nhau**.

## 6. Bố trí theo hàng (AoS) và theo cột (SoA)

Hai cách biểu diễn sau có cùng ý nghĩa logic: mỗi phần tử có vị trí `x, y` và vận tốc `vx, vy`. Khác biệt nằm ở cách nhóm trường khi lưu và duyệt.

### 6.1. Array of Structures: các bản ghi đứng cạnh nhau

~~~typescript
type Particle = {
  x: number;
  y: number;
  vx: number;
  vy: number;
};

const particles: Particle[] = [
  { x: 0, y: 4, vx: 1, vy: 0 },
  { x: 2, y: 8, vx: 3, vy: -1 },
];
~~~

Sơ đồ *khái niệm*:

~~~text
[AoS]
  phần tử 0: [ x0 | y0 | vx0 | vy0 ]
  phần tử 1: [ x1 | y1 | vx1 | vy1 ]
  phần tử 2: [ x2 | y2 | vx2 | vy2 ]
~~~

AoS hợp khi chương trình cần đọc nhiều thuộc tính **của cùng một bản ghi**: vẽ chi tiết một vật thể, serialize một sự kiện hoặc kiểm tra quy tắc giữa các trường. Cú pháp record cũng gần với ngôn ngữ miền. Tuy nhiên, đối với mảng object JavaScript, sơ đồ trên **không bảo đảm** các trường nằm liền kề như một struct có bố trí cố định trong bộ nhớ.

### 6.2. Structure of Arrays: cùng trường đứng cạnh nhau

~~~typescript
type ParticleColumns = Readonly<{
  x: Float32Array;
  y: Float32Array;
  vx: Float32Array;
  vy: Float32Array;
}>;

const columns: ParticleColumns = {
  x: new Float32Array([0, 2]),
  y: new Float32Array([4, 8]),
  vx: new Float32Array([1, 3]),
  vy: new Float32Array([0, -1]),
};
~~~

Sơ đồ:

~~~text
[SoA]
  x : [ x0 | x1 | x2 | ... ]
  y : [ y0 | y1 | y2 | ... ]
  vx: [ vx0| vx1| vx2| ... ]
  vy: [ vy0| vy1| vy2| ... ]
        ^     ^     ^
       chỉ số phần tử tương ứng
~~~

`Float32Array` lưu mỗi phần tử dạng số dấu phẩy động 32 bit trong vùng dữ liệu số liên tục; mỗi phần tử chiếm 4 byte. Nhờ đó, khi một thuật toán liên tục đọc `x` và `vx` của nhiều phần tử, nó có thể quét các cột cần thiết mà không phải truy cập mọi trường khác. Việc xử lý theo lô có thể tận dụng tính cục bộ bộ nhớ tốt hơn, tùy chương trình và runtime.

Mặt trái: các cột phải **cùng số phần tử**, chỉ số `i` ở mọi cột phải chỉ đúng cùng một thực thể, và thao tác thêm/xóa một thực thể phải cập nhật các cột liên quan đồng bộ.

### 6.3. Một hệ thống xử lý theo cột

~~~typescript
function advance(p: ParticleColumns, dt: number): void {
  const n = p.x.length;

  if (p.y.length !== n || p.vx.length !== n || p.vy.length !== n) {
    throw new Error("Các cột phải có cùng độ dài");
  }
  if (!Number.isFinite(dt) || dt < 0) {
    throw new Error("Bước thời gian không hợp lệ");
  }

  for (let i = 0; i < n; i++) {
    p.x[i] += p.vx[i] * dt;
    p.y[i] += p.vy[i] * dt;
  }
}

advance(columns, 0.5);
console.log(columns.x[0]); // 0.5
console.log(columns.y[1]); // 7.5
~~~

Hàm `advance` tách xử lý khỏi khai báo dữ liệu. Sự thay đổi được giới hạn trong các cột truyền vào; không cần một đối tượng “Particle” có phương thức cập nhật riêng cho từng phần tử. Đây là ví dụ về **tư duy lấy dữ liệu làm trung tâm**, không phải quy tắc rằng DOP luôn phải dùng dữ liệu mutable.

Lưu ý: `Float32Array` có giới hạn độ chính xác; các phép cộng liên tiếp có thể xuất hiện sai số. Không nên mặc nhiên dùng kiểu này cho tiền tệ hoặc các phép tính đòi hỏi độ chính xác khác. Tùy nhu cầu có thể chọn `Float64Array`, số nguyên có kiểm soát miền giá trị hoặc biểu diễn chuyên dụng.

## 7. So sánh theo kiểu truy cập thực tế

| Nhu cầu chính | Biểu diễn thường nên thử trước | Vì sao |
| --- | --- | --- |
| Xem/sửa toàn bộ một sự kiện học | Record và mảng record (AoS về mặt logic) | Giữ các trường liên quan cùng một đơn vị dễ hiểu |
| Đếm sự kiện theo `courseId` | Mảng sự kiện đầu vào; `Map<courseId, count>` làm kết quả | Duyệt một lần, tổng hợp theo khóa |
| Kiểm tra học viên đã thấy một bài chưa | `Set<lessonId>` | Diễn đạt rõ mục tiêu kiểm tra thành viên |
| Cập nhật cùng phép tính cho rất nhiều giá trị số | Mảng số theo cột; `Float32Array`/`Float64Array` nếu thích hợp | Quét tuần tự dữ liệu cần thiết, giảm truy cập trường dư thừa |
| Cần bảo đảm chỉ có hai trạng thái kết quả | Tagged union, như `Result<T, E>` | Tách rõ các biến thể hợp lệ |
| Xử lý tập dữ liệu ít bản ghi, thay đổi linh hoạt | Record/mảng thông thường | Ưu tiên đơn giản trước khi tối ưu cấu trúc |

**SoA không mặc nhiên nhanh hơn AoS.** Khi một thao tác đọc gần như tất cả trường của từng bản ghi, AoS có thể phù hợp hơn. SoA có thêm chi phí tạo cột, cập nhật đồng bộ, khôi phục bản ghi và chuyển đổi sang định dạng API. Chi phí này có thể vượt phần tăng tốc khi dữ liệu nhỏ hoặc ít được duyệt.

### Chi phí thuật toán và chi phí bộ nhớ là hai trục khác nhau

Một bảng băm có thể cung cấp tra cứu trung bình hiệu quả, nhưng mỗi phần tử thường phải đi qua cấu trúc quản lý khóa và ô chứa. Một mảng có thể phải tìm tuyến tính `O(n)`, nhưng quét tuần tự thường thân thiện với bộ nhớ đệm CPU. Với `n` nhỏ, quét mảng đôi khi nhanh hơn tra map; với `n` lớn và nhiều lần tra cứu, map thường đáng cân nhắc.

Tương tự, hai thuật toán đều có độ phức tạp `O(n)` vẫn có thời gian chạy khác nhau do số lần cấp phát, nhánh điều kiện, kích thước bản ghi, locality hoặc cách runtime tối ưu. Ký hiệu Big-O không thể thay thế phép đo trên tải thực.

## 8. Liên hệ với ECS, xử lý theo lô và SIMD

**Entity–Component–System (ECS)** là một cách tổ chức thường gặp trong mô phỏng hoặc game:

- **Entity** là định danh của thực thể.
- **Component** là dữ liệu như `Position`, `Velocity`, `Health`.
- **System** là phép xử lý chạy trên những thực thể có các component cần thiết.

Chẳng hạn, `MovementSystem` đọc `Position` và `Velocity` để cập nhật vị trí. Một triển khai ECS có thể gom component theo cột hoặc nhóm các thực thể có cùng tập component để truy cập dày đặc. **ECS không bắt buộc mọi hệ thống phải dùng SoA**, và chỉ nên đưa vào khi việc phân tách dữ liệu/hệ xử lý giải quyết được bài toán thực.

**Xử lý theo lô (batch processing)** là áp dụng cùng thao tác cho nhiều phần tử trong một lượt. Ví dụ vòng lặp `advance` cập nhật các phần tử liên tiếp. Lợi ích có thể đến từ giảm overhead gọi hàm, ít cấp phát và truy cập dữ liệu tuần tự.

**SIMD** (Single Instruction, Multiple Data) là khả năng phần cứng hoặc runtime xử lý nhiều giá trị bằng một lệnh phù hợp. Mảng số đồng dạng và bố trí liên tục giúp tạo điều kiện cho vectorization, nhưng không bảo đảm trình biên dịch hay JavaScript engine sẽ tự dùng SIMD. Kiểu dữ liệu, nhánh điều kiện, phụ thuộc giữa các vòng lặp và môi trường thực thi đều ảnh hưởng. Hãy đo trên nền tảng triển khai thật trước khi khẳng định hiệu năng.

Trong DOP, ECS, batch và SIMD là **những lựa chọn theo nhu cầu**, không phải mục tiêu bắt buộc của mọi ứng dụng dữ liệu.

## 9. Thiết kế luồng dữ liệu dễ hiểu trước khi tối ưu

Ví dụ dịch vụ thống kê tiến độ học có thể được thiết kế theo những bước rõ ràng:

1. **Nhận dữ liệu:** đọc sự kiện từ API/tệp với kiểu `unknown`.
2. **Kiểm tra và chuẩn hóa:** xác thực ID, kết quả học, thời lượng; loại hoặc báo lỗi bản ghi không hợp lệ theo chính sách đã công bố.
3. **Chọn biểu diễn xử lý:** với báo cáo nhỏ có thể dùng mảng `LearningEvent`; với phân tích số lượng rất lớn có thể tách các cột cần quét.
4. **Tính toán:** dùng các hàm nhận dữ liệu và trả kết quả, ví dụ `countBy`; giữ trạng thái đột biến trong phạm vi hẹp.
5. **Xuất hợp đồng đầu ra:** bảng đếm theo khóa, record tổng hợp hoặc JSON cho bên sử dụng.

Một tiêu chí quan trọng là **tách biểu diễn miền khỏi biểu diễn tối ưu cho thao tác**. `LearningEvent` diễn đạt ý nghĩa của dữ liệu; `Map<string, number>` diễn đạt cách lưu số đếm; `Float32Array` diễn đạt cách lưu dãy số. Không cần ép cả ba vai trò vào cùng một loại đối tượng.

Khi đổi từ AoS sang SoA, nên theo dõi các bất biến:

- Các cột có cùng số hàng và ánh xạ chỉ số nhất quán.
- Không âm thầm đánh mất ID hoặc mối quan hệ giữa các bản ghi.
- Có quy tắc rõ ràng cho thiếu dữ liệu (`null`, mã trạng thái, bitmap…) thay vì suy đoán từ giá trị `0`.
- Biết ai sở hữu vùng dữ liệu và hàm nào được phép sửa.
- Đo cả chi phí chuyển đổi, cấp phát và xuất dữ liệu, không chỉ vòng lặp tính toán.

## 10. Những ngộ nhận và lỗi thường gặp

**Ngộ nhận 1: “Có kiểu tĩnh là dữ liệu luôn hợp lệ.”** Không đúng. Bộ kiểm tra kiểu không tự bảo đảm dữ liệu JSON hay quy tắc như thời lượng không âm. Cần xác thực tại ranh giới.

**Ngộ nhận 2: “Generic đồng nghĩa với dữ liệu được lưu tối ưu.”** Không đúng. `Array<T>` hay `Map<K, V>` thể hiện kiểu của phần tử và API sử dụng; cách lưu trữ, định vị hoặc cấp phát là quyết định riêng của cấu trúc và runtime.

**Ngộ nhận 3: “Bất biến nghĩa là không được có biến cục bộ.”** Không đúng. Có thể giữ giao diện đầu vào/đầu ra không sửa đổi mà dùng bộ đếm hoặc map mutable trong phạm vi hàm. Điều cần kiểm soát là tác động phụ có thể quan sát và dữ liệu chia sẻ.

**Ngộ nhận 4: “`readonly` trong TypeScript đóng băng object khi chạy.”** Không đúng. Đây là ràng buộc tĩnh, thông thường chỉ nông (shallow). Để ngăn sửa đổi ở runtime cần cơ chế phù hợp như sao chép, đóng gói hoặc `Object.freeze` (cũng chỉ nông nếu không xử lý đệ quy).

**Ngộ nhận 5: “Dùng SoA/SIMD luôn nhanh hơn.”** Không đúng. Nếu dữ liệu ít, cần đọc toàn bộ record hoặc chuyển đổi qua lại nhiều lần, biểu diễn đơn giản có thể tốt hơn. SIMD cũng không tự động xuất hiện chỉ vì dùng typed array.

## 11. Bài tập áp dụng

**Bối cảnh:** hệ thống học tập lưu một triệu sự kiện gồm `learnerId`, `courseId`, `outcome`, `secondsSpent`. Hệ thống cần (a) hiển thị chi tiết từng sự kiện, (b) đếm sự kiện `completed` theo khóa học, và (c) tính tổng thời lượng nhiều lần mỗi ngày.

Hãy quyết định:

1. Nên nhận và xác thực sự kiện theo cấu trúc nào?
2. Có thể dùng cấu trúc tổng quát nào cho báo cáo (b)?
3. Khi nào đáng thử tách `secondsSpent` thành mảng số?
4. Cần đo những chỉ số nào trước khi đổi biểu diễn?

**Gợi ý lời giải:**

- Nhận dữ liệu ở ranh giới như `unknown`, xác thực rồi ánh xạ thành `LearningEvent` có kiểu rõ ràng. Dùng record phục vụ (a) vì người đọc cần các trường của cùng một sự kiện.
- Dùng một lượt duyệt cộng dồn vào `Map<string, number>` cho (b). Có thể tái sử dụng hàm generic `countBy` với điều kiện `outcome === "completed"`.
- Với (c), nếu thống kê lặp lại và chỉ đọc các trường số, có thể thử cột số riêng (cùng ánh xạ hàng hoặc cùng nhóm/ID). Phải tính cả chi phí chuyển từ record sang cột và bảo toàn dữ liệu. Việc có một triệu sự kiện **chưa đủ** để kết luận SoA tối ưu.
- Đo thời gian tổng thể, độ trễ theo phân vị nếu liên quan, số lần cấp phát, bộ nhớ tối đa và chi phí chuyển đổi trên dữ liệu có phân bố thực tế. Kiểm tra cả kết quả số học, đặc biệt nếu chọn `Float32Array`.

## 12. Tự kiểm tra

1. Vì sao `type User = { age: number }` chưa bảo đảm `age >= 0` khi đọc JSON?
2. `Map<K, V>` và `Array<T>` khác nhau về mẫu truy cập điển hình như thế nào?
3. Generic giải quyết vấn đề tái sử dụng thuật toán ra sao, và tại sao không tự quyết định layout?
4. Với thuật toán chỉ duyệt `x` và `vx` của nhiều thực thể, khi nào SoA có thể có lợi?
5. Đột biến cục bộ trong hàm tổng hợp khác gì với trạng thái chia sẻ được sửa ở nhiều nơi?
6. Vì sao cần benchmark cả toàn bộ luồng dữ liệu thay vì chỉ một vòng lặp?

**Ý chính cần nhớ:** Kiểu tĩnh diễn đạt hợp đồng và loại bỏ một lớp lỗi sớm; cấu trúc dữ liệu tổng quát/generic giúp tái sử dụng thao tác và chọn cách truy cập phù hợp. DOP kết nối chúng bằng tư duy **xác thực ở ranh giới, chọn biểu diễn theo thao tác thực tế, tách xử lý khỏi dữ liệu và giữ đột biến có kiểm soát**. Chỉ tối ưu bố trí bộ nhớ, ECS, batch hay SIMD khi tải công việc và phép đo cho thấy lợi ích.
