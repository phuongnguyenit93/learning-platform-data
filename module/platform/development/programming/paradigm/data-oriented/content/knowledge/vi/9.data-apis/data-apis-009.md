# Giữ hợp đồng ổn định khi thay đổi cách bố trí bên trong

Một hệ thống theo tư duy **Data Oriented Programming (DOP)** có thể bắt đầu với dữ liệu biểu diễn bằng những bản ghi dễ đọc, sau đó đổi thành mảng theo cột, cấu trúc có chỉ mục, bộ đệm tuần tự hoặc các tập component để đáp ứng khối lượng xử lý lớn. Những thay đổi đó phục vụ **cách chương trình lưu và truy cập dữ liệu**. Chúng không nhất thiết phải làm thay đổi **hợp đồng của API** mà ứng dụng di động, giao diện web hoặc dịch vụ khác đang sử dụng.

Trong chương **API dữ liệu**, bài học này giải thích cách giữ ổn định ý nghĩa và định dạng dữ liệu ở ranh giới bên ngoài khi tối ưu cách bố trí dữ liệu bên trong. Trọng tâm là tách **mô hình dữ liệu công khai** khỏi **biểu diễn vật lý**, sử dụng lớp chuyển đổi rõ ràng, duy trì các bất biến và kiểm tra tính tương thích trước khi thay đường xử lý.

> **Ý chính:** API cam kết *bên nhận có thể dựa vào điều gì*; bố trí bên trong quyết định *hệ thống thực hiện cam kết đó như thế nào*. Thay đổi từ AoS sang SoA, thêm chỉ mục hoặc tối ưu theo lô là chi tiết triển khai. Đổi đơn vị, ý nghĩa trường, quy tắc sắp xếp hoặc cách xử lý dữ liệu thiếu lại có thể làm thay đổi hợp đồng, dù JSON vẫn có cùng hình dạng.

## 1. Hai ranh giới: hợp đồng bên ngoài và bố trí bên trong

Giả sử một nền tảng học tập cần trả tiến độ của một học viên. Người tiêu thụ quan tâm tới bài học nào đã hoàn thành, thời lượng học và thời điểm cập nhật. Họ không cần biết hệ thống đang lưu tiến độ bằng đối tượng JavaScript, bảng SQL, mảng số liên tục hay cache.

Một hợp đồng API có thể bao gồm:

- **Tài nguyên và cách gọi:** phương thức HTTP, đường dẫn, tham số và điều kiện xác thực/quyền truy cập.
- **Cấu trúc:** tên trường, kiểu, trường bắt buộc, trường tùy chọn, cách biểu diễn mảng và đối tượng.
- **Ngữ nghĩa:** `secondsSpent` là giây, `status` chỉ nhận những giá trị đã công bố, `updatedAtIso` biểu diễn thời điểm theo UTC.
- **Quy tắc kết quả:** lọc theo học viên/khóa, thứ tự phần tử, dữ liệu không có kết quả, phân trang và khả năng trùng bản ghi.
- **Lỗi và tương thích:** mã trạng thái HTTP, cấu trúc lỗi, cách xử lý trường lạ, quy tắc phiên bản.

Trong khi đó, bố trí dữ liệu bên trong gồm cách xếp các bản ghi trong bộ nhớ, chọn mảng đối tượng (Array of Structures, **AoS**) hoặc mảng theo thuộc tính (Structure of Arrays, **SoA**), mã hóa trạng thái thành số, lập chỉ mục theo học viên, chia lô, cache và tổ chức lưu trữ vật lý.

| Quyết định | Thuộc hợp đồng công khai? | Giải thích |
|---|---|---|
| Trường JSON `secondsSpent` tính bằng giây | **Có** | Client có thể tính toán dựa trên đơn vị này. |
| Trạng thái trả về là `completed` hoặc `in_progress` | **Có** | Giá trị enum là một phần ngữ nghĩa API. |
| Các dòng được trả theo thứ tự tăng của `lessonId` | **Có, nếu đã cam kết** | Thay thứ tự có thể ảnh hưởng hiển thị, đối chiếu và phân trang. |
| Sử dụng `Uint8Array` để lưu mã trạng thái | Không | Đây là biểu diễn nội bộ, có thể đổi khi cần. |
| Dùng `Map`, chỉ mục SQL hoặc bộ lọc quét mảng | Không | Các lựa chọn thực thi khác nhau có thể tạo kết quả tương đương. |
| Quy tắc trả `[]` khi chưa có bài học | **Có** | Không nên tự đổi từ mảng rỗng thành `null`. |

**Ổn định hợp đồng không đòi hỏi mọi byte của phản hồi JSON giống nhau**: thứ tự khóa trong đối tượng JSON thường không phải cam kết. Tuy nhiên, những đặc tính client được phép dựa vào phải được giữ nguyên theo hợp đồng đã công bố.

## 2. Ví dụ: một API tiến độ học tập ổn định

Giả sử endpoint công khai là:

```http
GET /v1/learners/L-01/progress?courseId=COURSE-DOP
Accept: application/json
```

Với một học viên được phép truy cập, phản hồi thành công có dạng:

```json
{
  "learnerId": "L-01",
  "courseId": "COURSE-DOP",
  "lessons": [
    {
      "lessonId": "LESSON-01",
      "status": "completed",
      "secondsSpent": 300,
      "updatedAtIso": "2026-12-01T09:00:00Z"
    },
    {
      "lessonId": "LESSON-02",
      "status": "in_progress",
      "secondsSpent": 120,
      "updatedAtIso": "2026-12-02T10:00:00Z"
    }
  ]
}
```

Hợp đồng minh họa quy định các bài được sắp xếp tăng dần theo `lessonId`, một cặp `(learnerId, courseId, lessonId)` có tối đa một bản ghi **trạng thái hiện tại**, `secondsSpent` là số nguyên không âm tính bằng **giây**, và `updatedAtIso` là thời điểm UTC theo định dạng đã thống nhất. Nếu khóa chưa có bài học thì `lessons: []`. Cần phân biệt tập trạng thái hiện tại này với **dòng sự kiện lịch sử**, nơi một bài có thể xuất hiện nhiều lần.

Ở đây, `learnerId` lấy từ đường dẫn phải được **xác thực và kiểm tra quyền** với danh tính người gọi. Một bộ lọc theo tham số do client gửi không thay thế được kiểm soát truy cập. Ví dụ chỉ tập trung vào biểu diễn và chuyển đổi dữ liệu sau khi yêu cầu đã được cho phép.

Định nghĩa kiểu cho phần công khai:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type LessonProgressDto = Readonly<{
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number; // Giây, số nguyên không âm
  updatedAtIso: string;  // UTC ISO 8601
}>;

type ProgressResponse = Readonly<{
  learnerId: string;
  courseId: string;
  lessons: readonly LessonProgressDto[];
}>;
```

Kiểu tĩnh giúp phát hiện lỗi trong mã nguồn TypeScript, nhưng **không tự xác thực JSON ở thời gian chạy**. Bộ tiếp nhận dữ liệu vẫn phải kiểm tra ràng buộc trên giá trị, tính duy nhất và quyền truy cập tại ranh giới phù hợp.

## 3. Cách bố trí thứ nhất: danh sách bản ghi (AoS)

Biểu diễn dễ hiểu ban đầu là một mảng các bản ghi, mỗi bản ghi chứa toàn bộ trường của một tiến độ:

```ts
type ProgressRow = Readonly<{
  learnerId: string;
  courseId: string;
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;
  updatedAtIso: string;
  internalSource: string; // Chỉ sử dụng nội bộ
}>;

const rows: readonly ProgressRow[] = [
  {
    learnerId: "L-01", courseId: "COURSE-DOP",
    lessonId: "LESSON-01", status: "completed",
    secondsSpent: 300, updatedAtIso: "2026-12-01T09:00:00Z",
    internalSource: "sync-worker"
  },
  {
    learnerId: "L-01", courseId: "COURSE-DOP",
    lessonId: "LESSON-02", status: "in_progress",
    secondsSpent: 120, updatedAtIso: "2026-12-02T10:00:00Z",
    internalSource: "web"
  }
];

function findFromRows(
  source: readonly ProgressRow[],
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  return source.filter(row =>
    row.learnerId === learnerId && row.courseId === courseId
  );
}
```

API không nên trả trực tiếp `rows` bởi chúng có `internalSource`, một trường không thuộc hợp đồng công khai. Thay vào đó, **lớp trình bày/ánh xạ (presenter/mapper)** tạo đối tượng đầu ra theo danh sách trường cho phép:

```ts
function toResponse(
  learnerId: string,
  courseId: string,
  selected: readonly ProgressRow[]
): ProgressResponse {
  const lessons: LessonProgressDto[] = selected.map(row => ({
    lessonId: row.lessonId,
    status: row.status,
    secondsSpent: row.secondsSpent,
    updatedAtIso: row.updatedAtIso
  }));

  lessons.sort((a, b) =>
    a.lessonId < b.lessonId ? -1 : a.lessonId > b.lessonId ? 1 : 0
  );

  return { learnerId, courseId, lessons };
}

const responseA = toResponse(
  "L-01", "COURSE-DOP",
  findFromRows(rows, "L-01", "COURSE-DOP")
);
console.log(responseA.lessons.length); // 2
```

`findFromRows()` chỉ tìm dữ liệu; `toResponse()` định dạng dữ liệu và cố định quy tắc sắp xếp cho hợp đồng API. Nếu sau này lưu trữ thay đổi, phần `toResponse()` có thể giữ nguyên miễn là lớp truy xuất trả các bản ghi theo đúng hợp đồng nội bộ.

**Lưu ý:** Trong ví dụ, `ProgressRow` được xem là dữ liệu đã qua kiểm tra. Cần bảo đảm các định danh không rỗng, trạng thái thuộc enum, thời gian hợp lệ, số giây nguyên không âm và không có hai trạng thái hiện tại trùng khóa. Nếu dữ liệu được đọc trực tiếp từ JSON hoặc driver SQL, bước xác thực/chuẩn hóa phải diễn ra trước khi sử dụng kiểu này như một cam kết tin cậy.

## 4. Cách bố trí thứ hai: mảng theo cột (SoA)

Khi xử lý hàng triệu bản ghi để tính thống kê, hệ thống có thể thường chỉ đọc `status` và `secondsSpent`. Mảng AoS cung cấp cách truy cập tự nhiên theo từng bản ghi, nhưng có thể tạo thêm áp lực cấp phát và đọc những trường không cần thiết trong một số tác vụ. Ta có thể chuyển sang SoA, trong đó mỗi thuộc tính được lưu thành một cột riêng và **phần tử cùng vị trí thuộc cùng bản ghi logic**.

```text
AoS:
  [ {lessonId: L1, status: completed, secondsSpent: 300},
    {lessonId: L2, status: in_progress, secondsSpent: 120} ]

SoA:
  lessonIds:      [L1, L2]
  statusCodes:    [ 2,  1]   // 0 = not_started, 1 = in_progress, 2 = completed
  secondsSpent:   [300,120]
```

Để minh họa, giữ kiểu `ProgressRow` ở ranh giới nội bộ và đổi **cấu trúc lưu trữ** bên dưới thành các mảng:

```ts
type ProgressColumns = Readonly<{
  learnerIds: readonly string[];
  courseIds: readonly string[];
  lessonIds: readonly string[];
  statusCodes: Uint8Array;
  secondsSpent: Uint32Array;
  updatedAtIso: readonly string[];
  internalSources: readonly string[];
}>;

function encodeStatus(status: ProgressStatus): number {
  switch (status) {
    case "not_started": return 0;
    case "in_progress": return 1;
    case "completed": return 2;
  }
}

function decodeStatus(code: number): ProgressStatus {
  switch (code) {
    case 0: return "not_started";
    case 1: return "in_progress";
    case 2: return "completed";
    default: throw new Error(`Mã trạng thái không hợp lệ: ${code}`);
  }
}

function toColumns(source: readonly ProgressRow[]): ProgressColumns {
  for (const row of source) {
    if (!Number.isSafeInteger(row.secondsSpent) ||
        row.secondsSpent < 0 || row.secondsSpent > 0xffffffff) {
      throw new Error("secondsSpent vượt miền của Uint32Array");
    }
    // Các trường khác đã được xác thực ở ranh giới nạp dữ liệu.
  }

  return {
    learnerIds: source.map(row => row.learnerId),
    courseIds: source.map(row => row.courseId),
    lessonIds: source.map(row => row.lessonId),
    statusCodes: Uint8Array.from(source.map(row => encodeStatus(row.status))),
    secondsSpent: Uint32Array.from(source.map(row => row.secondsSpent)),
    updatedAtIso: source.map(row => row.updatedAtIso),
    internalSources: source.map(row => row.internalSource)
  };
}

function findFromColumns(
  columns: ProgressColumns,
  learnerId: string,
  courseId: string
): readonly ProgressRow[] {
  const result: ProgressRow[] = [];
  for (let i = 0; i < columns.learnerIds.length; i++) {
    if (columns.learnerIds[i] !== learnerId ||
        columns.courseIds[i] !== courseId) {
      continue;
    }
    result.push({
      learnerId: columns.learnerIds[i],
      courseId: columns.courseIds[i],
      lessonId: columns.lessonIds[i],
      status: decodeStatus(columns.statusCodes[i]),
      secondsSpent: columns.secondsSpent[i],
      updatedAtIso: columns.updatedAtIso[i],
      internalSource: columns.internalSources[i]
    });
  }
  return result;
}

const columns = toColumns(rows);
const responseB = toResponse(
  "L-01", "COURSE-DOP",
  findFromColumns(columns, "L-01", "COURSE-DOP")
);

console.log(JSON.stringify(responseA) === JSON.stringify(responseB)); // true
```

**Cùng một hợp đồng JSON**, hai chiến lược lưu trữ khác nhau. Bộ chuyển `findFromColumns()` phục hồi các trường cần thiết và giải mã trạng thái từ số thành chuỗi công khai. Mã `2` là chi tiết tối ưu nội bộ; nếu xuất `"status": 2` thay cho `"completed"`, hệ thống đã phá hợp đồng API.

### Những bất biến bắt buộc khi sử dụng SoA

Các cột phải có cùng số phần tử, cùng thứ tự bản ghi và cùng quan hệ định danh. Nếu `statusCodes[1]` của bài `LESSON-02` bị ghép với `secondsSpent[0]` của bài `LESSON-01`, kết quả có thể **đúng kiểu nhưng sai dữ liệu**. Cần kiểm tra sự thẳng hàng của các cột khi tạo/nạp dữ liệu; không được sắp xếp riêng một cột.

Mã ví dụ sử dụng `Uint32Array` cho số giây và chủ động kiểm tra phạm vi trước khi chuyển. Nếu số vượt `2^32 - 1`, chuyển trực tiếp sang `Uint32Array` sẽ làm mất thông tin; thay đổi biểu diễn cần có quy tắc miền giá trị và chuyển đổi tương ứng. Tương tự, mã trạng thái hợp lệ trong API phải được ánh xạ đúng khi đọc/ghi và cần từ chối mã nội bộ không nhận biết được.

`Readonly<ProgressColumns>` không khiến nội dung `Uint8Array` hay `Uint32Array` bất biến tại runtime. Trong triển khai đồng thời, tránh để các thành phần tùy ý sửa cột khi có tiến trình đang đọc; có thể dùng quyền sở hữu rõ ràng, snapshot, bộ đệm riêng hoặc đồng bộ thích hợp để đảm bảo một phản hồi không chứa dữ liệu từ nhiều phiên bản trạng thái khác nhau.

Đoạn mã trên là minh họa chuyển đổi, không phải lời khẳng định SoA sẽ luôn nhanh hơn. Nếu mỗi yêu cầu đều phải chuyển toàn bộ dữ liệu thành cột rồi khôi phục bản ghi, chi phí chuyển đổi có thể làm hệ thống chậm hơn. SoA phù hợp hơn khi dữ liệu được nạp một lần và nhiều tác vụ tiếp tục quét các cột cần thiết.

## 5. Đặt bộ chuyển đổi ở đúng ranh giới

Để đổi bố trí bên trong mà ít ảnh hưởng đến phần còn lại, có thể giữ một **giao diện truy xuất dữ liệu logic** ổn định giữa lớp API và lớp lưu trữ:

```ts
interface ProgressReader {
  findByLearnerAndCourse(
    learnerId: string,
    courseId: string
  ): Promise<readonly ProgressRow[]>;
}

async function getProgressResponse(
  reader: ProgressReader,
  learnerId: string,
  courseId: string
): Promise<ProgressResponse> {
  const selected = await reader.findByLearnerAndCourse(
    learnerId, courseId
  );
  return toResponse(learnerId, courseId, selected);
}
```

Một adapter có thể truy vấn SQL và ánh xạ hàng sang `ProgressRow`; adapter khác có thể đọc SoA, ECS hoặc cache. Phần dựng phản hồi dùng cùng một hợp đồng. Trong thực tế, bước xác thực quyền truy cập nằm ở lớp điều phối/trước khi truy xuất và bước xác thực dữ liệu ngoài nằm tại adapter tương ứng.

```mermaid
flowchart TD
    C[Web / Mobile / Dịch vụ khác] --> API[HTTP API: hợp đồng công khai]
    API --> AUTH[Xác thực và kiểm tra quyền]
    AUTH --> APP[Logic ứng dụng dùng ProgressReader]
    APP --> P[Presenter tạo ProgressResponse]
    P --> API
    APP --> R{Adapter truy xuất}
    R --> A[AoS: danh sách bản ghi]
    R --> S[SoA: cột + mã trạng thái]
    R --> D[CSDL / chỉ mục / cache]
    A --> V[Chuẩn hóa thành ProgressRow]
    S --> V
    D --> V
    V --> APP
```

Đây là các **lựa chọn adapter**; một yêu cầu không nhất thiết đi qua tất cả. `ProgressReader` là một *cổng nội bộ* (port): nó biểu diễn khả năng đọc dữ liệu theo ý nghĩa nghiệp vụ, không quy định dữ liệu đang được lưu ở đâu. API DTO là một hợp đồng khác, dành cho người tiêu thụ bên ngoài. Hai hợp đồng có thể tiến hóa độc lập nếu lớp ánh xạ bảo đảm ý nghĩa được giữ nguyên.

Đừng để các chi tiết như `columnIndex`, `statusCode` hoặc tên khóa cache xuất hiện trong DTO công khai chỉ vì lớp lưu trữ mới dùng chúng. Một quyết định nội bộ trở thành ràng buộc công khai sẽ khiến các tối ưu về sau khó thực hiện hơn.

## 6. Những gì phải giữ nguyên ngoài tên trường

Một phản hồi có thể giữ nguyên cấu trúc JSON nhưng vẫn phá tương thích vì **thay đổi ngữ nghĩa**. Khi thay bố trí dữ liệu, cần kiểm tra ít nhất các khía cạnh sau:

| Cam kết | Ví dụ thay đổi gây lỗi | Cách giữ ổn định |
|---|---|---|
| **Tên và kiểu trường** | `status` từ chuỗi thành số | Giải mã mã nội bộ sang chuỗi enum trước khi xuất. |
| **Đơn vị và độ chính xác** | `secondsSpent` từ giây thành mili giây; số lớn bị tràn | Quy định đơn vị; kiểm tra phạm vi trước khi mã hóa. |
| **Ý nghĩa trường** | `updatedAtIso` từ thời điểm cập nhật thành thời điểm tải cache | Duy trì nguồn thời gian đúng nghĩa; nếu đổi phải công bố hợp đồng mới. |
| **Thứ tự và tính duy nhất** | Mảng trả theo thứ tự của các cột; một bài bị lặp | Sắp xếp và bảo vệ khóa logic trước khi trả API. |
| **Giá trị thiếu, `null`, mảng rỗng** | Không có dữ liệu được trả `null` thay cho `[]` | Quy định tường minh tình huống không có kết quả. |
| **Quyền và phạm vi dữ liệu** | Bộ lọc mới quên giới hạn theo học viên | Kiểm tra quyền và các điều kiện chọn dữ liệu ở ranh giới phù hợp. |
| **Tính nhất quán ảnh chụp** | Một số cột thuộc phiên bản trước, số khác thuộc phiên bản sau | Dùng snapshot hoặc cơ chế đồng bộ khi cập nhật/đọc. |
| **Lỗi/đường dẫn** | Dữ liệu không có quyền bị coi là không tìm thấy theo cách khác trước | Giữ nguyên chính sách lỗi đã công bố hoặc quản lý thay đổi phiên bản. |

Ví dụ, nếu chuyển sang lưu mã trạng thái bằng bit để tiết kiệm bộ nhớ, thay đổi đó chỉ an toàn khi giải mã vẫn trả đúng tên `completed`, `in_progress` và `not_started`. Nếu muốn thêm trạng thái `paused`, đó là **thay đổi miền giá trị của hợp đồng**, có thể ảnh hưởng client dùng `switch` bao phủ các giá trị cũ. Không nên xem đây là thay đổi vật lý thuần túy.

Tương tự, chuyển sang lưu thời điểm bằng số nguyên epoch có thể có lợi cho sắp xếp hoặc tính toán. Nhưng nếu API cam kết `updatedAtIso` là chuỗi UTC ISO 8601, lớp chuyển đổi phải trả lại đúng định dạng, tránh làm mất độ chính xác đã cam kết. Lược đồ vật lý có thể khác lược đồ công khai miễn là phép ánh xạ giữ ý nghĩa.

## 7. Tách thay đổi nội bộ khỏi tiến hóa API

Không phải mọi thay đổi đều có thể che giấu trong adapter. Nếu yêu cầu nghiệp vụ thay đổi, ví dụ API bắt đầu trả nhiều trạng thái lịch sử thay vì một trạng thái hiện tại, hợp đồng cần được xem xét và có thể phải đưa ra phiên bản mới.

Phân biệt hai trường hợp:

1. **Thay đổi triển khai tương thích:** đổi AoS sang SoA, thêm chỉ mục, chia vùng dữ liệu, cache, chuyển truy vấn từ vòng lặp sang SQL, dùng xử lý theo lô, miễn là các kết quả và cam kết quan sát được không đổi.
2. **Thay đổi hợp đồng:** đổi kiểu, tên, đơn vị, ý nghĩa, trường bắt buộc, giá trị enum, cách phân trang hay hành vi lỗi mà client phụ thuộc. Cần đánh giá khả năng tương thích, thông báo và triển khai có kiểm soát; đôi khi dùng phiên bản API mới.

Ví dụ, `GET /v1/...` có thể tiếp tục chạy trên cả hai cách bố trí, nhưng việc trả `completedAtMs` thay `updatedAtIso` không nên được đưa vào V1 như một “tối ưu hiển thị”. Nó là thay đổi mà client phải xử lý.

Các lớp schema cũng có mục tiêu khác nhau: schema SQL bảo vệ tính duy nhất và toàn vẹn khi lưu; mô hình nội bộ tối ưu truy cập; schema HTTP mô tả giao tiếp với bên nhận. Chúng có thể được đồng bộ bằng quy tắc ánh xạ và kiểm thử, nhưng không cần ép chúng có cùng tên cột hay cùng kiểu vật lý.

## 8. Kiểm thử hợp đồng khi thay đổi cách bố trí

Thay vì chỉ kiểm tra một hàm mã hóa cột, hãy kiểm tra kết quả mà người tiêu thụ nhận được. Với dữ liệu đầu vào có hợp đồng rõ, hai cách thực thi phải tạo **kết quả tương đương về mặt ngữ nghĩa**.

```ts
function publicResultsEqual(
  a: ProgressResponse,
  b: ProgressResponse
): boolean {
  // Phù hợp ví dụ vì toResponse đã chuẩn hóa thứ tự,
  // các trường DTO được tạo theo cùng danh sách cho phép.
  return JSON.stringify(a) === JSON.stringify(b);
}

const oldResult = toResponse(
  "L-01", "COURSE-DOP",
  findFromRows(rows, "L-01", "COURSE-DOP")
);
const newResult = toResponse(
  "L-01", "COURSE-DOP",
  findFromColumns(toColumns(rows), "L-01", "COURSE-DOP")
);

console.log(publicResultsEqual(oldResult, newResult)); // true
```

Ở đây, so sánh JSON là cách minh họa đơn giản vì cả hai kết quả dùng chung presenter. Trong kiểm thử thực tế, có thể so sánh cấu trúc đã parse theo hợp đồng, bỏ qua những chi tiết không cam kết như thứ tự khóa của đối tượng JSON. **Đừng chỉ so kích thước mảng hoặc số byte phản hồi**: một cột bị lệch chỉ số vẫn có thể tạo JSON đúng cấu trúc nhưng dữ liệu sai.

Các nhóm kiểm thử cần có:

| Tình huống | Điều cần xác nhận |
|---|---|
| Hai bài học hợp lệ | Cả AoS và SoA trả cùng ID, trạng thái, số giây và thời điểm. |
| Không có kết quả | Trả `lessons: []`, không trả `null` hoặc lỗi ngoài hợp đồng. |
| Bản ghi không theo thứ tự | Presenter vẫn trả thứ tự đã công bố. |
| Bản ghi có số giây `0` | Được giữ đúng `0`, không bị bỏ qua vì kiểm tra truthy. |
| Giá trị `secondsSpent` vượt miền `Uint32Array` | Bị phát hiện trước khi ép sang kiểu lưu trữ mất dữ liệu. |
| Mã trạng thái không hợp lệ trong cột | Bị phát hiện, không xuất bừa mã số sang API. |
| Hai bản ghi trùng khóa logic | Bị phát hiện ở nơi nạp/lưu hoặc xử lý theo hợp đồng, không âm thầm trả hai trạng thái. |
| Trường nội bộ mới được bổ sung | Không tự xuất hiện trong DTO công khai. |
| Người gọi không có quyền | Bị từ chối theo chính sách quyền, bất kể adapter đang dùng. |

Kiểm thử theo **thuộc tính** (*property-based testing*) có thể tạo nhiều bộ dữ liệu hợp lệ và kiểm tra rằng `toResponse(findFromRows(...))` và `toResponse(findFromColumns(toColumns(...)))` tương đương. Ngoài ví dụ mẫu, cần thử cả tập rỗng, số lượng bản ghi lớn, dữ liệu phân bố không đều và các khóa gần giống nhau. Các trường hợp lỗi từ đầu vào chưa tin cậy cần được kiểm tra riêng ở biên xác thực.

## 9. Hiệu năng: tối ưu đường nóng nhưng bảo toàn hợp đồng

Chuyển đổi cách bố trí là một **giả thuyết hiệu năng** cần đo, không tự động là cải tiến. Cách bố trí phù hợp phụ thuộc đường truy cập:

- **AoS** thuận tiện khi một thao tác cần đọc nhiều trường của cùng một bản ghi, ví dụ dựng phản hồi chi tiết một bài học.
- **SoA** có thể thuận tiện khi nhiều phép tính lặp đi lặp lại trên cùng một trường của nhiều bản ghi, ví dụ quét trạng thái của hàng triệu bài học.
- **Chỉ mục theo khóa** có thể tránh quét toàn bộ dữ liệu khi truy vấn một học viên; trong ví dụ, `findFromColumns()` vẫn quét tuần tự nên chưa chứng minh SoA cải thiện độ trễ của endpoint `GET`.
- **Xử lý theo lô** giảm chi phí điều phối từng bản ghi; các mảng số liên tiếp có thể tạo điều kiện tận dụng **tính cục bộ bộ nhớ** và **SIMD** khi phép tính và môi trường thực thi phù hợp.
- **ECS (Entity Component System)** trong trò chơi và mô phỏng tách các component dữ liệu khỏi system xử lý; với API đọc thực thể, vẫn cần lớp tạo DTO ổn định từ component cần thiết. ECS không tự định nghĩa hợp đồng HTTP.

Một tối ưu thực tế thường kết hợp nhiều yếu tố: tạo chỉ mục `learnerId + courseId` để xác định các dòng cần đọc; lưu thông tin số theo cột để tính thống kê; tạo DTO ở ranh giới API. Nhưng mỗi lớp có chi phí bộ nhớ và duy trì đồng bộ. Dùng cache hoặc bản sao đọc có thể dẫn đến **dữ liệu cũ**; nếu hợp đồng có cam kết độ mới hoặc tính nhất quán, chúng cũng phải được kiểm chứng.

Khi đánh giá trước/sau, nên đo trên cùng dữ liệu và cùng tải: độ trễ đầu cuối của API (đặc biệt p95/p99), thông lượng, mức cấp phát, bộ nhớ đỉnh, thời gian chuyển đổi giữa các biểu diễn và chi phí cập nhật chỉ mục. Với tác vụ quét theo lô, đo riêng tốc độ xử lý để tránh kết luận sai từ thời gian phản hồi của một endpoint truy vấn theo khóa.

**Đổi nội bộ an toàn** đòi hỏi cả hai kết quả: hợp đồng vẫn đúng và hiệu năng thực sự phù hợp với mục tiêu đo được. Một cấu trúc mới nhanh hơn khi quét cột nhưng làm endpoint chính chậm hơn có thể không phải lựa chọn tốt cho tải hiện tại.

## 10. Triển khai chuyển đổi có kiểm soát

Trong hệ thống đang chạy, không nên thay toàn bộ đường dữ liệu chỉ dựa trên một ví dụ thành công. Có thể tiến hành theo từng bước:

1. **Chốt hợp đồng hiện hành:** ghi rõ tên trường, kiểu, đơn vị, điều kiện lọc, thứ tự, trạng thái rỗng, quyền truy cập và hành vi lỗi; bổ sung kiểm thử phản hồi có thể quan sát được.
2. **Xác định giả thuyết hiệu năng:** tác vụ nào quá chậm, trường nào thường được quét, chi phí cấp phát hay truy cập nào là điểm nghẽn.
3. **Xây adapter mới:** chuyển sang SoA/chỉ mục/cấu trúc khác ở tầng nội bộ; giữ cổng truy xuất và presenter ổn định. Xác thực các bất biến khi tạo và cập nhật biểu diễn mới.
4. **So sánh song song:** chạy hai cách xử lý trên cùng snapshot hoặc dữ liệu thử nghiệm, so sánh kết quả đã chuẩn hóa và đo tốc độ. Với hệ thống sản xuất, cần tính đến chi phí và quyền riêng tư của dữ liệu dùng để so sánh.
5. **Chuyển dần lưu lượng:** dùng cơ chế lựa chọn adapter/feature flag ở phía máy chủ, giám sát tỷ lệ lỗi hợp đồng, độ trễ và mức tiêu thụ tài nguyên; có đường quay lại rõ ràng.
6. **Đánh giá tính nhất quán khi ghi:** nếu có hai biểu diễn đọc/ghi cùng tồn tại, xác định nguồn sự thật, thứ tự đồng bộ, điểm chuyển đổi và cách xử lý thay đổi đồng thời.
7. **Hoàn tất chuyển đổi:** khi kết quả và phép đo đạt yêu cầu, loại bỏ đường cũ theo kế hoạch; tài liệu API và các client không cần biết cấu trúc vật lý đã đổi.

Các phép đọc có thể dễ chuyển đổi hơn phép ghi. Nếu dữ liệu vừa được cập nhật theo bản ghi vừa đồng bộ sang cột, hệ thống có nguy cơ làm lệch các cột, mất cập nhật hoặc phục vụ ảnh chụp không đồng nhất. Tách rõ trách nhiệm ghi, giao dịch, phiên bản dữ liệu và quy tắc cập nhật là điều kiện quan trọng để giữ hợp đồng thật sự ổn định.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu đúng |
|---|---|
| “Giữ nguyên JSON là giữ nguyên API.” | Cần giữ cả ý nghĩa trường, đơn vị, thứ tự, quyền và hành vi lỗi đã cam kết. |
| “Đổi AoS sang SoA phải đổi response thành mảng cột.” | Cột là chi tiết nội bộ; presenter có thể dựng lại DTO công khai như cũ. |
| “Typed array tự làm dữ liệu hợp lệ.” | Typed array có quy tắc chuyển số; vẫn phải kiểm tra phạm vi và bảo toàn liên kết các cột. |
| “Chỉ cần đổi tên trường trong mapper là đủ.” | Cần kiểm tra nghĩa, độ chính xác, giá trị thiếu, bản ghi trùng và trạng thái đồng thời. |
| “Tối ưu bộ nhớ chắc chắn làm endpoint nhanh hơn.” | Truy vấn theo khóa có thể cần chỉ mục; chuyển đổi và tạo DTO có chi phí. |
| “Cứ trả toàn bộ bản ghi nội bộ để bớt mã.” | Dễ rò rỉ trường nội bộ và làm client phụ thuộc vào chi tiết triển khai. |
| “So sánh hai JSON mẫu thành công là đã đủ.” | Cần kiểm thử tập rỗng, dữ liệu biên, bất biến cột, quyền, đồng thời và đo trên tải thực. |

## 12. Bài tập vận dụng

Một nhóm phát triển chuyển bộ lưu trữ tiến độ học tập từ `ProgressRow[]` sang các cột `learnerIds`, `lessonIds`, `statusCodes`, `secondsSpent`. Client hiện đang dùng `GET /v1/learners/{id}/progress` để hiển thị bài học và thời lượng học.

1. Hãy liệt kê ít nhất năm cam kết của hợp đồng mà nhóm phải giữ, ngoài tên trường JSON.
2. Nếu `statusCodes` dùng `0/1/2`, lớp nào nên thực hiện chuyển mã thành `not_started/in_progress/completed`? Vì sao không trả mã số thẳng cho client?
3. Khi một cột bị sắp xếp mà các cột khác không đổi, loại lỗi gì xuất hiện? Vì sao TypeScript vẫn có thể xem các mảng này là hợp lệ về kiểu?
4. Nếu tổng thời gian học vượt phạm vi `Uint32Array`, có những lựa chọn biểu diễn hoặc hợp đồng nào? Lựa chọn nào giữ nguyên API tốt nhất?
5. Hai cách xử lý trả đúng nội dung nhưng thứ tự bài học khác nhau. Nếu API đã cam kết thứ tự tăng theo `lessonId`, đây có phải thay đổi tương thích không?
6. Viết kế hoạch kiểm thử và đo hiệu năng để chứng minh adapter mới vừa giữ hợp đồng, vừa cải thiện tác vụ quét hàng triệu tiến độ mà không làm tăng độ trễ endpoint thường dùng.

**Ghi nhớ:** Hợp đồng API bảo vệ sự ổn định mà bên tiêu thụ có thể dựa vào; bố trí dữ liệu bên trong là công cụ để đáp ứng nhu cầu xử lý và hiệu năng. Trong DOP, hãy giữ dữ liệu và các quy tắc ở ranh giới công khai thật rõ ràng, dùng adapter/presenter để đổi biểu diễn, bảo toàn bất biến và kiểm thử kết quả quan sát được trước khi chuyển từ AoS sang SoA, thêm chỉ mục, xử lý theo lô hoặc áp dụng kỹ thuật tối ưu khác.
