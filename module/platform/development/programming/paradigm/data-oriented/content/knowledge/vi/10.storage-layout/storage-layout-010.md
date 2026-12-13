# Độ phức tạp thuật toán và chi phí bộ nhớ của biểu diễn thực tế

Khi chọn một cấu trúc lưu trữ, câu hỏi không chỉ là **thuật toán chạy bao nhiêu bước** mà còn là **mỗi bước truy cập bao nhiêu bộ nhớ, dữ liệu nằm ở đâu và chi phí tạo/duy trì biểu diễn ấy là bao nhiêu**. Hai phương án đều có độ phức tạp thời gian O(n) có thể chênh nhau đáng kể về thời gian thực thi, bộ nhớ cấp phát và áp lực lên bộ nhớ đệm CPU.

Trong **Data Oriented Programming (DOP)**, ta mô tả hợp đồng và ý nghĩa dữ liệu rõ ràng, tách xử lý khỏi mô hình và chỉ tối ưu cách bố trí vật lý khi đường truy cập thực tế cho thấy cần thiết. Đó là trọng tâm của chương **Cấu trúc lưu trữ**: cân nhắc giữa thiết kế dễ hiểu, ít trạng thái biến đổi và hiệu năng qua AoS, SoA, tính cục bộ bộ nhớ, xử lý theo lô, ECS và SIMD.

> **Luận điểm chính:** Big-O mô tả tốc độ tăng của chi phí khi quy mô đầu vào tăng, không nói chính xác một bản ghi chiếm bao nhiêu byte, bao nhiêu lần tải cache, có bao nhiêu đối tượng gây áp lực lên GC hay mất bao nhiêu thời gian để chuyển đổi biểu diễn. Quyết định tốt cần cả **phân tích tiệm cận**, **ước lượng bộ nhớ** và **đo đạc trên tải đại diện**.

## 1. Hai mô hình chi phí phải xét cùng nhau

**Độ phức tạp thuật toán** thường được biểu diễn theo số phần tử n, số truy vấn q, số nhóm g hoặc kích thước kết quả k. Ví dụ:

- Quét mảng một lần để đếm trạng thái: O(n) thời gian.
- Tìm một phần tử bằng cách quét tuần tự: O(n) trong trường hợp xấu nhất.
- Xây chỉ mục băm một lần rồi tìm nhiều lần: thường O(n) để xây và O(1) *trung bình* cho mỗi lần tìm khóa, chưa tính việc trả k bản ghi.
- Sắp xếp mảng n phần tử bằng thuật toán so sánh thông dụng: thường O(n log n).

**Chi phí biểu diễn thực tế** bao gồm ít nhất:

1. **Payload:** giá trị số, trạng thái, mã định danh và những byte thực sự chứa dữ liệu.
2. **Metadata và overhead:** header đối tượng/mảng, tham chiếu, thông tin kiểu, căn chỉnh, cấu trúc hash table, dung lượng dự phòng.
3. **Dữ liệu phụ trợ:** chỉ mục, từ điển mã hóa, bitmap, bản sao, cache và cấu trúc để giữ thứ tự.
4. **Chi phí truy cập:** cache miss, truy cập phân tán trong bộ nhớ, phép tính địa chỉ, nhánh điều kiện, giải mã dữ liệu.
5. **Chi phí vòng đời:** cấp phát, sao chép, garbage collection (GC), chuyển đổi định dạng, cập nhật và đồng bộ nhiều cấu trúc.

Không nên lấy Big-O làm số đo trực tiếp của độ trễ. O(n) chỉ nói chi phí tăng tuyến tính trong một mô hình nhất định; một lượt quét tuần tự trên mảng số thường có hành vi bộ nhớ khác hẳn một lượt duyệt hàng triệu đối tượng chứa tham chiếu rải rác.

## 2. Ví dụ xuyên suốt: truy vấn tiến độ học tập

Giả sử một nền tảng lưu trạng thái bài học của nhiều học viên. Mỗi bản ghi là **trạng thái hiện tại** của một cặp học viên–khóa học–bài học; hệ thống cần hiển thị tiến độ của một học viên và tổng hợp số bài hoàn thành.

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;
}>;

const rows: readonly ProgressRow[] = [
  { learnerId: "L-01", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 300 },
  { learnerId: "L-01", courseId: "DOP", lessonId: "B",
    status: "in_progress", secondsSpent: 120 },
  { learnerId: "L-02", courseId: "DOP", lessonId: "A",
    status: "completed", secondsSpent: 180 },
  { learnerId: "L-01", courseId: "SQL", lessonId: "A",
    status: "completed", secondsSpent: 60 }
];
```

Hợp đồng quan trọng của tập dữ liệu gồm: định danh hợp lệ; trạng thái thuộc đúng ba giá trị; `secondsSpent` là số nguyên không âm theo đơn vị giây; không có hai bản ghi trạng thái hiện tại trùng bộ khóa `(learnerId, courseId, lessonId)`. Những bất biến này cần được kiểm tra ở ranh giới thích hợp. Kiểu TypeScript chỉ hỗ trợ kiểm tra tĩnh, không tự xác thực dữ liệu JSON hoặc số tại thời gian chạy.

### Cách đơn giản: quét mảng

```ts
function progressForLearner(
  source: readonly ProgressRow[],
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  return source.filter(row =>
    row.learnerId === learnerId && row.courseId === courseId
  );
}

console.log(progressForLearner(rows, "L-01", "DOP").length); // 2
```

Với n bản ghi, mỗi lần truy vấn dùng O(n) phép kiểm tra và tạo mảng kết quả chứa k tham chiếu, cần thêm O(k) bộ nhớ cho mảng này. Hàm giữ nguyên thứ tự tương đối của những bản ghi được chọn, không sửa mảng đầu vào; nó **không sao chép sâu** các đối tượng được giữ.

Quét mảng rất dễ viết, đặc biệt hữu ích khi n nhỏ hoặc chỉ có vài truy vấn. Nhưng nếu có q yêu cầu độc lập đều quét toàn bộ tập n phần tử, tổng lượng công việc gần O(qn). Đối với n lớn và q lớn, chi phí ấy có thể trở thành điểm nghẽn.

## 3. Độ phức tạp của các thao tác thường gặp

Giả sử n là số bản ghi đầu vào, k là số bản ghi được trả về, g là số nhóm khác nhau. Bảng dưới cho **ước lượng điển hình**, không phải bảo đảm thời gian chính xác của mọi thư viện và mọi dữ liệu:

| Thao tác và biểu diễn | Thời gian thường gặp | Bộ nhớ phụ thường gặp | Điều cần nhớ |
|---|---|---|---|
| Quét mảng để đếm | O(n) | O(1) | Có thể không tạo kết quả trung gian. |
| `filter()` trên mảng | O(n) | O(k) | Mảng kết quả mới; đối tượng phần tử có thể được dùng lại. |
| `map()` tạo bản ghi mới | O(n) | O(n) | Có thể cấp phát n đối tượng kết quả. |
| Tìm một khóa bằng quét tuyến tính | O(n) | O(1) hoặc O(k) | Tùy trả một bản ghi hay danh sách. |
| Sắp xếp bằng phép so sánh | Thường O(n log n) | Phụ thuộc thuật toán | `sort()` có thể sửa mảng; sao chép nếu cần giữ đầu vào. |
| Tìm kiếm nhị phân trên khóa đã sắp | O(log n) | O(1) | Chưa tính chi phí sắp xếp và truy xuất mọi bản ghi cùng khóa. |
| Xây chỉ mục `Map` | Trung bình O(n) | O(n) | Bảng băm, khóa và danh sách vị trí đều tốn chỗ. |
| Tra cứu khóa qua `Map` | Trung bình O(1) + O(k) để trả k dòng | O(k) nếu tạo kết quả | Chi phí băm khóa và trường hợp xấu không miễn phí. |
| Gom nhóm vào `Map` | Trung bình O(n) | O(g) hoặc O(n) | Tùy chỉ lưu số tổng hợp hay lưu toàn bộ các phần tử. |
| Chuyển AoS thành SoA | O(n) cho các cột được chuyển | O(n) | Có cả chi phí tạo và giữ dữ liệu mới. |

Với khóa chuỗi có độ dài thay đổi, tính toán hàm băm hay so sánh khóa còn có chi phí theo **độ dài khóa**; O(1) trung bình của bảng băm là mô hình trừu tượng, không có nghĩa mọi lần truy cập thực tế đều tốn đúng một thao tác CPU. Cũng cần phân biệt xây chỉ mục một lần với cập nhật liên tục: dữ liệu thay đổi thì chỉ mục phải được duy trì hoặc tái xây.

## 4. Đổi thời gian lấy bộ nhớ: lập chỉ mục truy vấn

Giả sử một triệu dòng tiến độ được đọc đi đọc lại để trả hàng nghìn truy vấn theo `(learnerId, courseId)`. Quét toàn bộ mảng cho mỗi truy vấn có thể thực hiện rất nhiều phép so sánh thừa. Một lựa chọn là xây chỉ mục từ khóa đến **vị trí phần tử** trong mảng:

```ts
type ProgressIndex = ReadonlyMap<
  string,
  ReadonlyMap<string, readonly number[]>
>;

function buildProgressIndex(
  source: readonly ProgressRow[]
): ProgressIndex {
  const byLearner = new Map<string, Map<string, number[]>>();

  source.forEach((row, position) => {
    let byCourse = byLearner.get(row.learnerId);
    if (byCourse === undefined) {
      byCourse = new Map<string, number[]>();
      byLearner.set(row.learnerId, byCourse);
    }

    let positions = byCourse.get(row.courseId);
    if (positions === undefined) {
      positions = [];
      byCourse.set(row.courseId, positions);
    }
    positions.push(position);
  });

  return byLearner;
}

function queryWithIndex(
  source: readonly ProgressRow[],
  index: ProgressIndex,
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  const positions = index.get(learnerId)?.get(courseId) ?? [];
  return positions.map(position => source[position]);
}

const index = buildProgressIndex(rows);
console.log(queryWithIndex(rows, index, "L-01", "DOP").length); // 2
```

Hai `Map` lồng nhau tránh việc ghép khóa chuỗi thủ công, vốn có thể gây nhập nhằng nếu định danh chứa dấu phân cách. Việc xây chỉ mục phải duyệt n dòng; mỗi truy vấn sau đó thường tìm khóa nhanh và chỉ đọc k dòng kết quả. Nếu có nhiều truy vấn, chi phí khởi tạo O(n) có thể được bù lại so với O(qn) của quét lặp.

Đổi lại, chỉ mục cần bộ nhớ cho bảng băm, các khóa, mảng vị trí và phần dung lượng dự phòng. Mỗi vị trí lưu dưới dạng `number` trong mảng JavaScript cũng **không đồng nghĩa** chỉ chiếm bốn byte như `Uint32Array`; cách biểu diễn phụ thuộc JavaScript engine. Ngoài ra, `ReadonlyMap` và `readonly number[]` chỉ hạn chế thay đổi ở mức kiểm tra kiểu, không làm bất biến dữ liệu ở runtime.

**Ràng buộc đồng bộ:** nếu `source` bị xóa, chèn hoặc sắp xếp lại, các vị trí cũ có thể trỏ nhầm dòng. Cần duy trì chỉ mục cùng lúc cập nhật dữ liệu, dùng snapshot bất biến, hoặc xây lại chỉ mục. Nếu truy vấn được phục vụ từ cơ sở dữ liệu, nhiều trường hợp nên dùng **chỉ mục của cơ sở dữ liệu** thay vì tự nạp toàn bộ bảng vào bộ nhớ ứng dụng.

### Khi nào không nên lập chỉ mục?

- Chỉ quét dữ liệu một lần để xuất báo cáo; chi phí tạo chỉ mục có thể lớn hơn lợi ích.
- Tập dữ liệu nhỏ, việc quét đơn giản đã đáp ứng độ trễ yêu cầu.
- Dữ liệu thay đổi liên tục nhưng các truy vấn theo khóa hiếm, khiến chi phí bảo trì chỉ mục cao.
- Cần thống kê toàn bộ cột (`status`, `secondsSpent`) hơn là tìm theo từng khóa; quét tuần tự có thể phù hợp hơn.

**Quy tắc chọn:** so sánh chi phí tổng thể `xây dựng + truy vấn + cập nhật + bộ nhớ`, không chỉ thời gian truy vấn sau khi chỉ mục đã có sẵn.

## 5. AoS và SoA: cùng Big-O, khác hành vi bộ nhớ

**Array of Structures (AoS)** lưu các trường liên quan theo từng bản ghi. **Structure of Arrays (SoA)** lưu mỗi trường vào một dãy riêng, ghép các trường thông qua chỉ số. Đây là lựa chọn bố trí **vật lý**, không nhất thiết thay đổi hợp đồng logic.

```text
AoS (theo bản ghi):
  [ { status: 2, seconds: 300, learnerCode: 10 },
    { status: 1, seconds: 120, learnerCode: 10 },
    { status: 2, seconds: 180, learnerCode: 11 } ]

SoA (theo cột):
  statusCodes:    [  2,   1,   2 ]
  secondsSpent:  [300, 120, 180 ]
  learnerCodes:  [ 10,  10,  11 ]
```

Trong một vòng lặp chỉ **đếm số bản ghi hoàn thành**, cả hai cách đều phải xét n trạng thái: O(n). Nhưng SoA có thể đọc một vùng nhớ chứa `statusCodes` liên tục, thay vì đi qua cấu trúc bản ghi có thêm nhiều trường không cần cho phép đếm. Trên phần cứng phù hợp, cách này có thể tận dụng cache và băng thông bộ nhớ tốt hơn.

Ngược lại, khi cần dựng một phản hồi API đầy đủ cho vài bản ghi, AoS thuận tiện vì các thuộc tính của bản ghi được truy cập cùng nhau. SoA có thể phải đọc nhiều cột và tái tạo đối tượng đích. Cần phân tích **đường truy cập chủ đạo**, không kết luận SoA luôn nhanh hơn AoS.

**Cẩn trọng với ngôn ngữ:** một mảng đối tượng JavaScript không tương đương hoàn toàn với mảng `struct` C/C++ được đặt liên tục trong một vùng byte. Mảng JS có thể chứa các tham chiếu đến đối tượng được cấp phát ở những vị trí khác nhau; đặc điểm cụ thể phụ thuộc engine. Muốn kiểm soát bố trí số liệu chặt hơn trong JS/TS, có thể dùng `TypedArray` hoặc bộ đệm nhị phân, với chi phí đổi định dạng và quản lý hợp đồng tương ứng.

## 6. Ước lượng byte: payload và overhead không giống nhau

Ví dụ cần lưu một triệu phần tử với các trường số đã được mã hóa:

- `learnerCode`: mã số nguyên không âm, tối đa 32 bit → `Uint32Array`, **4 byte/phần tử**.
- `statusCode`: một trong `0`, `1`, `2` → `Uint8Array`, **1 byte/phần tử**.
- `secondsSpent`: số giây nguyên không âm trong phạm vi 32 bit → `Uint32Array`, **4 byte/phần tử**.

Với **n = 1.000.000**, phần dữ liệu thô của ba typed array là:

\[
M_{\text{payload}} = n(4 + 1 + 4) = 9.000.000\ \text{byte} \approx 8{,}58\ \text{MiB}.
\]

Một `MiB = 2^{20}` byte. Con số 9 triệu byte **chỉ tính ba vùng chứa phần tử**, chưa gồm header và đối tượng typed array, bộ đệm, bộ nhớ ứng dụng, bảng ánh xạ `learnerId` chuỗi sang số, các trường `courseId`/`lessonId`, thời điểm, bản sao, chỉ mục hay bộ nhớ đỉnh trong lúc chuyển đổi. Không thể dùng nó làm kết luận “một triệu bản ghi đầy đủ chỉ tốn 8,58 MiB”.

Để lập cấu trúc đúng miền dữ liệu, ta phải kiểm tra số **trước khi** đưa vào typed array. Ví dụ `Uint32Array` chỉ biểu diễn số nguyên từ `0` tới `2^32 - 1`; giá trị ngoài miền có thể bị chuyển đổi mất thông tin. Một mảng `Uint8Array` cũng có thể chứa `255`, nhưng hợp đồng `statusCode` chỉ cho phép `0`, `1`, `2`.

```ts
function encodeSeconds(seconds: readonly number[]): Uint32Array {
  for (const value of seconds) {
    if (!Number.isSafeInteger(value) ||
        value < 0 || value > 0xffffffff) {
      throw new Error("Số giây không thể biểu diễn bằng Uint32");
    }
  }
  return Uint32Array.from(seconds);
}

const encoded = encodeSeconds([300, 120, 180]);
console.log(encoded.length); // 3
console.log(encoded.byteLength); // 12 byte dữ liệu phần tử
```

Với một **mảng đối tượng JavaScript**, không nên ước lượng bằng cách cộng số byte của các trường C và bỏ qua mọi thứ khác. Đối tượng có header, vùng lưu thuộc tính, tham chiếu, chuỗi và overhead phụ thuộc phiên bản engine; một số chuỗi hoặc số có thể được tối ưu theo cách không hiển thị ở mã nguồn. Kích thước chính xác cần đo trong môi trường mục tiêu.

### Căn chỉnh và padding trong ngôn ngữ có bố trí struct tường minh

Ngay cả trong C/C++, “1 + 4 + 8 = 13 byte” chưa chắc là kích thước một `struct`:

```c
#include <stdint.h>

typedef struct {
    uint8_t status;    // 1 byte payload
    uint32_t seconds;  // 4 byte payload
    uint64_t epoch_ms; // 8 byte payload
} ProgressPhysicalRow;
```

Trên **nhiều ABI thông dụng**, `ProgressPhysicalRow` có thể chiếm **16 byte** vì vùng đệm để căn chỉnh các trường. Ba dãy dữ liệu tách rời theo SoA chỉ có tổng payload `1 + 4 + 8 = 13` byte cho mỗi bản ghi, trước overhead riêng của các dãy. Đó là ví dụ cho **khác biệt hằng số** khi cả hai cách đều dùng O(n) bộ nhớ. Không được mặc định `sizeof(struct) == 16` trên mọi kiến trúc hay chế độ đóng gói; muốn biết phải đo `sizeof`/`alignof` trên nền tảng chạy thật.

Điều kiện căn chỉnh, dung lượng dự trữ, `std::vector`/hash table và khả năng phát triển bộ đệm cũng ảnh hưởng bộ nhớ. Nếu tối ưu chỉ để bớt vài byte nhưng tạo thêm nhiều lần giải mã hoặc cập nhật, kết quả tổng thể có thể kém hơn.

## 7. Tính cục bộ bộ nhớ và cache làm thay đổi hằng số

CPU có nhiều tầng bộ nhớ đệm; đọc dữ liệu liên tiếp có thể cho phép phần cứng nạp trước và tái sử dụng các cache line tốt hơn. Khi một phép xử lý chỉ cần một cột, các byte nằm giữa hai giá trị hữu ích trong AoS có thể trở thành băng thông đọc không tạo giá trị cho phép xử lý.

Một ví dụ tính tổng số giây của các bài đã hoàn thành từ hai cột liên kết theo vị trí:

```ts
function sumCompletedSeconds(
  statusCodes: Uint8Array,
  secondsSpent: Uint32Array
): number {
  if (statusCodes.length !== secondsSpent.length) {
    throw new Error("Các cột có số phần tử khác nhau");
  }
  let total = 0;
  for (let i = 0; i < statusCodes.length; i++) {
    const code = statusCodes[i];
    if (code > 2) {
      throw new Error("Mã trạng thái không hợp lệ");
    }
    if (code === 2) {
      total += secondsSpent[i];
      if (!Number.isSafeInteger(total)) {
        throw new Error("Tổng vượt phạm vi số nguyên an toàn");
      }
    }
  }
  return total;
}

console.log(sumCompletedSeconds(
  Uint8Array.from([2, 1, 2]),
  Uint32Array.from([300, 120, 180])
)); // 480
```

Hai mảng đều được quét bằng chỉ số i, nhờ đó mỗi trạng thái tương ứng với đúng số giây. **Cùng chiều dài chưa đủ để bảo đảm đúng:** nếu một cột bị sắp xếp riêng, dữ liệu sẽ lệch bản ghi dù tất cả phần tử vẫn có kiểu hợp lệ. Cần giữ bất biến của từng cột trong mọi thao tác chèn, xóa, sắp xếp và chuyển đổi.

Hiệu quả thực tế còn phụ thuộc tỷ lệ `completed`, hành vi nhánh, kích thước tập làm việc so với cache, cách tối ưu mã của runtime và chi phí truy cập các cột khác. **SIMD** có thể hữu ích cho phép tính đồng dạng trên dữ liệu số liên tục, nhưng vòng lặp trên không tự cam kết đã được vector hóa. Để kết luận, cần công cụ biên dịch/đo lường và dữ liệu phù hợp.

## 8. Tập dữ liệu thưa, mã hóa và ECS

Không phải mọi thực thể đều có mọi thuộc tính. Trong một ứng dụng mô phỏng hoặc trò chơi, chỉ một số entity có vận tốc hoặc trạng thái va chạm. Nếu lưu một bản ghi cực rộng với nhiều trường không dùng cho phần lớn entity, bộ nhớ có thể bị tiêu hao bởi ô trống, giá trị mặc định hoặc cấu trúc tùy chọn.

Có nhiều lựa chọn bố trí:

| Biểu diễn | Lợi thế | Chi phí cần xét |
|---|---|---|
| Mảng đặc (`dense array`) theo chỉ số | Quét liên tục, dễ tận dụng cache | Chèn/xóa giữa mảng có thể tốn O(n); cần quản lý thứ tự. |
| Bảng băm (`Map`) theo entity ID | Tra cứu khóa linh hoạt, trung bình nhanh | Overhead của bảng, truy cập phân tán, duy trì khi thay đổi. |
| Mảng thưa theo ID | Tra cứu trực tiếp O(1) theo chỉ số hợp lệ | Lãng phí nếu ID rất lớn nhưng ít phần tử. |
| Dense + sparse index | Tập phần tử hiện có liên tục, tìm vị trí theo ID nhanh | Thêm bảng ánh xạ, phải cập nhật khi xóa/swap. |
| Bitmap/bitset | Cờ nhị phân rất gọn, dễ xử lý hàng loạt | Truy cập/ghi cần thao tác bit; nhiều trạng thái cần nhiều bit. |
| SoA/component arrays | Chỉ quét những thuộc tính mà system cần | Cần giữ các cột cùng hàng và xử lý thay đổi thành phần. |

Với một triệu cờ `true/false`, bitset có payload lý thuyết **1.000.000 / 8 = 125.000 byte**, so với 1.000.000 byte nếu lưu bằng `Uint8Array`. Nhưng truy cập bit yêu cầu dịch và mặt nạ; khi cần trạng thái `0/1/2`, một bit không đủ, ít nhất cần hai bit cho mỗi trạng thái. Ngoài payload, bitmap vẫn cần metadata và thường phải xử lý kích thước không chia hết cho 8.

**ECS (Entity Component System)** triển khai một biến thể tư duy này: component chứa dữ liệu, system xử lý tập component phù hợp. Chẳng hạn system di chuyển chỉ cần vị trí và vận tốc, không cần toàn bộ thông tin render hoặc âm thanh. Có thể duyệt các mảng theo lô để cải thiện tính cục bộ, nhưng cần giữ quan hệ entity–component và cập nhật đúng khi entity được thêm/xóa. Một kỹ thuật xóa `swap-and-pop` có thể O(1) cho mảng đặc nếu chấp nhận đổi thứ tự và cập nhật ánh xạ của entity bị di chuyển; nó không phù hợp nếu hợp đồng phụ thuộc vị trí ổn định của phần tử.

## 9. Chi phí chuyển đổi, cấp phát và vòng đời dữ liệu

Chuyển AoS sang SoA không miễn phí. Giả sử các bản ghi nguồn là đối tượng; việc tạo ba typed array có thể cần duyệt n phần tử, kiểm tra từng giá trị và mã hóa định danh. Nếu vẫn giữ cả AoS để phục vụ API và SoA để phân tích, chương trình tạm thời hoặc lâu dài có **hai biểu diễn cùng dữ liệu**.

Các khoản chi phí cần cân nhắc:

- **Đỉnh bộ nhớ:** lúc chuyển đổi có thể giữ nguồn, đích và bộ đệm tạm cùng lúc. Bộ nhớ sử dụng tối đa có thể quan trọng hơn kích thước cuối cùng.
- **GC và cấp phát:** nhiều đối tượng nhỏ tạo áp lực cho bộ thu gom rác; typed array lớn có thể giảm số đối tượng nhưng vẫn chiếm bộ nhớ và cần quản lý vòng đời.
- **Độ mới của dữ liệu:** một cache theo cột có thể lỗi thời sau khi bản ghi gốc được cập nhật. Cần chính sách đồng bộ hoặc tạo snapshot rõ ràng.
- **Chi phí cập nhật:** thay một thuộc tính của một bản ghi có thể dễ ở AoS, nhưng thay đổi số bản ghi và tái sắp các cột SoA đòi hỏi duy trì nhiều mảng đồng nhất.
- **Chi phí tuần tự hóa:** một JSON API thường cần đối tượng/chuỗi theo hợp đồng; biểu diễn SoA nội bộ có thể phải được giải mã lại trước khi trả JSON.

Thay vì sao chép toàn bộ mỗi lần đọc, có thể chọn xây cấu trúc tối ưu **một lần cho nhiều lượt xử lý**, hoặc chuyển trực tiếp từ nguồn dữ liệu sang bộ đệm cần dùng. Trong chương trình đa luồng, còn phải quản lý quyền sở hữu bộ nhớ và đồng bộ khi các luồng đọc/ghi. Bố trí nhanh nhưng tạo trạng thái không nhất quán không phải là tối ưu hợp lệ.

## 10. Độ phức tạp và chi phí của việc ghép dữ liệu

Một ví dụ khác cho thấy **thuật toán** và **biểu diễn** cần được chọn cùng nhau: ghép n bản ghi tiến độ với m bài học để lấy tên bài.

Phương án ngây thơ tìm tên bài bằng cách quét danh sách m bài cho từng bản ghi n:

```ts
type Lesson = Readonly<{ lessonId: string; title: string }>;

function joinByScanning(
  progress: readonly ProgressRow[],
  lessons: readonly Lesson[]
): ReadonlyArray<Readonly<{ lessonId: string; title: string }>> {
  return progress.map(row => {
    const lesson = lessons.find(item => item.lessonId === row.lessonId);
    return { lessonId: row.lessonId, title: lesson?.title ?? "(không rõ)" };
  });
}
```

Trong trường hợp xấu, việc quét m bài cho mỗi dòng tiến độ có thể tốn O(nm). Dùng `Map` để lập chỉ mục tên bài giảm chi phí còn **trung bình O(m + n)** cho việc xây bảng và ghép n bản ghi, đánh đổi O(m) bộ nhớ phụ:

```ts
function joinWithLookup(
  progress: readonly ProgressRow[],
  lessons: readonly Lesson[]
): ReadonlyArray<Readonly<{ lessonId: string; title: string }>> {
  const titleById = new Map(
    lessons.map(lesson => [lesson.lessonId, lesson.title] as const)
  );
  return progress.map(row => ({
    lessonId: row.lessonId,
    title: titleById.get(row.lessonId) ?? "(không rõ)"
  }));
}
```

Ví dụ giả định `lessonId` duy nhất trong danh sách bài học; nếu có dòng trùng ID, `Map` sẽ giữ giá trị được thêm sau và có thể che giấu dữ liệu sai. Cần xác thực tính duy nhất trước khi lập chỉ mục khi hợp đồng yêu cầu. Đối với dữ liệu đã nằm trong SQL, một `JOIN` cùng chỉ mục phù hợp ở cơ sở dữ liệu có thể tốt hơn việc tải cả hai tập vào ứng dụng. **DOP không có nghĩa bắt buộc đưa mọi phép biến đổi về bộ nhớ ứng dụng**.

## 11. Đo đạc để phân biệt giả thuyết với kết luận

Trước khi chọn bố trí, hãy viết rõ **tác vụ nóng**. “Đọc một triệu bản ghi” là mô tả mơ hồ; “đếm trạng thái hoàn thành từ một triệu dòng mỗi giây” hoặc “trả tiến độ cho một học viên ở p95 dưới mục tiêu độ trễ” mới tạo ra bài toán đo được.

Một phép so sánh có ý nghĩa nên kiểm tra:

1. **Tính đúng trước tiên:** AoS, SoA và cách có chỉ mục phải trả cùng kết quả theo hợp đồng; kiểm thử cả dữ liệu rỗng, trùng khóa, giá trị cực biên và bản ghi bị thiếu.
2. **Tập dữ liệu đại diện:** số dòng n, số ID duy nhất, phân bố nhóm, tỷ lệ trạng thái, độ dài chuỗi, mật độ cập nhật và tỷ lệ truy vấn đọc/ghi gần với thực tế.
3. **Khởi động và điều kiện chạy:** phân biệt khởi động lạnh với trạng thái đã được runtime tối ưu; chạy nhiều lần, kiểm soát tải nền và ghi nhận môi trường phần cứng/phần mềm.
4. **Đo chi phí toàn vòng đời:** tính cả thời gian xây chỉ mục, chuyển AoS→SoA, cấp phát, giải mã cho API và chi phí duy trì khi ghi; không chỉ đo vòng lặp quét đã chuẩn bị sẵn dữ liệu.
5. **Đo bộ nhớ đúng thành phần:** kích thước payload, bộ nhớ đỉnh, heap, vùng `ArrayBuffer`, bản sao và GC. Các chỉ số như RSS, heap used hoặc `arrayBuffers` phản ánh những khía cạnh khác nhau; không cộng tùy ý các số liệu có thể chồng lấn.
6. **Đo độ trễ và thông lượng:** so sánh thời gian trung vị, p95/p99 của API, số bản ghi/giây cho xử lý lô và mức sử dụng CPU/băng thông nếu công cụ đo hỗ trợ.

Ví dụ một bảng quyết định sau đo thực tế có thể ghi theo mẫu sau, **không điền số tưởng tượng**:

| Phương án | Xây dựng/chuyển đổi | Truy vấn theo học viên | Quét tổng hợp | Bộ nhớ đỉnh | Độ phức tạp bảo trì |
|---|---|---|---|---|---|
| AoS + quét | Không cần | Đo p95 | Đo dòng/giây | Đo | Thấp |
| AoS + chỉ mục | Đo thời gian tạo | Đo p95 | Đo dòng/giây | Đo | Trung bình |
| SoA + bộ giải mã DTO | Đo thời gian chuyển | Đo p95 | Đo dòng/giây | Đo | Cao hơn |
| CSDL có chỉ mục phù hợp | Đo chi phí tạo/bảo trì index | Đo p95 đầu cuối | Đo truy vấn tổng hợp | Đo ứng dụng + CSDL | Phụ thuộc hạ tầng |

Một tối ưu chỉ hợp lý khi cải thiện **mục tiêu quan trọng** mà không vi phạm bộ nhớ giới hạn, độ trễ, khả năng mở rộng và tính đúng đắn. Cách bố trí dùng ít byte nhất chưa chắc có thông lượng cao nhất; cách quét nhanh nhất chưa chắc phục vụ truy vấn API theo khóa hiệu quả nhất.

## 12. Hướng dẫn chọn cấu trúc phù hợp

Có thể ra quyết định theo trình tự thực dụng:

1. **Xác định dữ liệu logic và các bất biến.** Cấu trúc chứa gì, khóa nào duy nhất, giá trị nào hợp lệ, các cột liên hệ với nhau thế nào?
2. **Liệt kê đường truy cập.** Đọc một bản ghi đầy đủ, quét một thuộc tính, tìm theo khóa, ghép dữ liệu, tổng hợp theo nhóm hay cập nhật thường xuyên?
3. **Ước lượng Big-O tổng thể.** Với nhiều truy vấn, tính cả xây và bảo trì chỉ mục; với ghép dữ liệu, tránh quét lồng nhau không cần thiết.
4. **Ước lượng bộ nhớ thực tế.** Tách payload khỏi header, tham chiếu, chỉ mục, dữ liệu dự phòng và đỉnh bộ nhớ khi chuyển đổi.
5. **Chọn biểu diễn đơn giản nhất đạt yêu cầu.** Mảng bản ghi thường là điểm bắt đầu rõ nghĩa; thêm chỉ mục hoặc SoA nếu có bằng chứng tác vụ cần nó.
6. **Giữ ranh giới biến đổi.** Dùng adapter chuyển nội bộ sang mô hình dữ liệu/API ổn định, không để mã trạng thái hoặc vị trí bộ nhớ rò rỉ vào hợp đồng công khai.
7. **Đo, so sánh và lặp lại.** Thử trên tải thật, ghi nhận trade-off và loại bỏ tối ưu không chứng minh được lợi ích.

### Bài tập vận dụng

Một dịch vụ lưu **2 triệu** bản ghi tiến độ. Mỗi phút hệ thống trả **10.000 truy vấn** theo học viên, đồng thời có một tác vụ nền tính tổng số bài hoàn thành cho mọi học viên. Nhóm muốn chuyển toàn bộ mảng bản ghi sang SoA để “giảm Big-O”.

1. Khi quét tất cả n dòng để đếm trạng thái, độ phức tạp thời gian có thay đổi từ AoS sang SoA không? Chi phí nào *có thể* giảm?
2. Với truy vấn theo học viên, vì sao chỉ đổi sang SoA nhưng vẫn quét n dòng mỗi lần có thể không giải quyết được điểm nghẽn? Những loại chỉ mục nào đáng thử?
3. Với 2 triệu phần tử `statusCode` dạng `Uint8Array` và `secondsSpent` dạng `Uint32Array`, **payload của riêng hai cột** là bao nhiêu byte và MiB? Những loại bộ nhớ nào còn bị bỏ sót?
4. Nếu dùng `Map` lưu vị trí từng dòng, cần bảo đảm điều gì khi nguồn xóa hoặc sắp xếp bản ghi?
5. Nếu `secondsSpent` vượt `2^32 - 1`, việc chuyển sang `Uint32Array` có rủi ro gì? Nên xác thực hoặc chọn biểu diễn khác ra sao?
6. Hãy đề xuất phép đo để so sánh: AoS + quét; AoS + chỉ mục; SoA cho tổng hợp + chỉ mục cho truy vấn; và giải pháp truy vấn từ CSDL. Khi nào chi phí chuyển đổi SoA đáng trả?

**Ghi nhớ:** Độ phức tạp thuật toán cho biết **chi phí tăng theo quy mô**; bố trí lưu trữ quyết định **hằng số chi phí, lượng bộ nhớ thực tế và kiểu truy cập phần cứng**. Trong DOP, hãy bắt đầu từ hợp đồng đúng, chọn thuật toán phù hợp với truy vấn, cân nhắc AoS/SoA, chỉ mục, ECS, xử lý theo lô và SIMD theo đường truy cập cụ thể, rồi đo hiệu năng và bộ nhớ trước khi thay đổi thiết kế.
