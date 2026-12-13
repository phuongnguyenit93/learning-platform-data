# Thứ tự, tập hợp và tính duy nhất trong quan hệ

## 1. Mục tiêu của bài học

Trong **Data Oriented Programming (DOP)**, quan hệ giữa các thực thể cần được mô tả bằng dữ liệu và hợp đồng rõ ràng, thay vì chỉ dựa vào các tham chiếu đối tượng hoặc cách cơ sở dữ liệu tình cờ trả kết quả. Khi nói “khóa học có nhiều bài học” hay “học viên tham gia khóa học”, còn ba câu hỏi quan trọng:

- **Thứ tự:** đổi vị trí các phần tử có thay đổi ý nghĩa nghiệp vụ không?
- **Tập hợp:** chỉ cần biết phần tử có mặt, hay cần lưu cả số lần xuất hiện?
- **Tính duy nhất:** hai liên kết được coi là trùng theo khóa nào và trong phạm vi nào?

Ba quyết định này ảnh hưởng đến hợp đồng API, phép biến đổi dữ liệu, chính sách cập nhật, truy vấn và cách kiểm soát đồng thời. Bài học giúp bạn chọn cấu trúc phù hợp, viết logic kiểm tra và cập nhật tường minh, đồng thời hiểu cách bảo vệ bất biến khi lưu trữ.

Trong các ví dụ, khóa học có bài học theo thứ tự do người biên soạn chọn, trong khi tập học viên đang tham gia thường không có thứ tự nghiệp vụ. Cùng một nền tảng có thể dùng nhiều kiểu quan hệ tùy yêu cầu.

## 2. Sequence, set, multiset và ordered set

| Cấu trúc logic | Có thứ tự nghiệp vụ | Cho phép trùng | Ví dụ |
|---|---|---|---|
| **Sequence (dãy)** | Có | Có | Nhật ký các thao tác, từng lần thử gửi thông điệp |
| **Set (tập hợp)** | Không | Không | Tập quyền của một vai trò, tag đã chuẩn hóa |
| **Multiset (đa tập)** | Không | Có; số lần xuất hiện có ý nghĩa | Tần suất mã lỗi, số lượng từng mặt hàng |
| **Ordered set (tập có thứ tự)** | Có | Không | Danh sách bài học độc nhất theo thứ tự biên soạn |

~~~text
Sequence:    [A, B, A, C]       # A xuất hiện hai lần
Set:          {A, B, C}        # Chỉ quan tâm thành viên
Multiset:    {A: 2, B: 1, C: 1} # Quan tâm số lần xuất hiện
Ordered set: [A, B, C]        # Cả thứ tự và duy nhất đều quan trọng
~~~

Đây là **phân loại theo ý nghĩa**, không bắt buộc phải dùng bốn kiểu lưu trữ khác nhau. Một mảng JSON có thể biểu diễn cả dãy, tập hợp hoặc ordered set, nhưng mảng tự nó không bảo đảm phần tử duy nhất. Ngược lại, việc dùng một container có tên `Set` không đủ để định nghĩa quy tắc so sánh, giới hạn phạm vi hoặc thứ tự nghiệp vụ.

Hai trục cần được đánh giá độc lập: **có/không có thứ tự** và **cho phép/không cho phép lặp**. Đừng gán mặc định rằng “có nhiều phần tử” nghĩa là một mảng được phép chứa trùng.

## 3. Khi nào thứ tự mang ý nghĩa?

Trước khi thêm trường `position` hoặc gọi `sort()`, hãy phân biệt những kiểu thứ tự:

1. **Thứ tự nghiệp vụ được chọn:** bài nhập môn phải nằm trước bài nâng cao; người biên soạn có quyền đổi vị trí. Đổi vị trí là một cập nhật nghiệp vụ.
2. **Thứ tự hiển thị:** cùng tập học viên nhưng giao diện sắp theo tên, tiến độ hay ngày tham gia. Đổi tiêu chí sắp xếp không thay đổi quan hệ thành viên.
3. **Thứ tự thời gian:** nhật ký cần phân biệt thời điểm sự kiện xảy ra, được nhận, hoặc được ghi vào hệ thống. Các giá trị này có thể khác nhau.
4. **Thứ tự ưu tiên:** phần tử ưu tiên cao xếp trước, còn phần tử cùng mức cần quy tắc tie-break nếu kết quả phải ổn định.
5. **Thứ tự phụ thuộc:** A và B đều phải hoàn thành trước C nhưng không bắt buộc A trước B hay ngược lại.

### Total order và partial order

Một **thứ tự toàn phần (total order)** xác định được quan hệ trước/sau giữa mọi cặp phần tử. Một **thứ tự bộ phận (partial order)** chỉ đặt ràng buộc với một số cặp.

~~~text
 A ----\
        >---- C ---- D
 B ----/

A và B đều phải xong trước C; A và B độc lập.
~~~

Cả `[A, B, C, D]` và `[B, A, C, D]` đều là thứ tự topo hợp lệ của đồ thị này. Nếu nghiệp vụ chỉ yêu cầu các phụ thuộc, lưu một dãy duy nhất như “sự thật” có thể che mất tính độc lập của A và B. Nếu giao diện cần một thứ tự mặc định, hãy lưu thêm lựa chọn đó hoặc sinh theo một quy tắc tie-break tường minh.

**Thời gian không phải lúc nào cũng tạo được thứ tự toàn phần đáng tin cậy.** Hai sự kiện có thể có cùng timestamp hoặc đồng hồ các tiến trình lệch nhau. Nếu thứ tự xử lý quyết định kết quả, cân nhắc sequence number, khóa phiên bản hoặc cơ chế sắp thứ tự được xác định theo phạm vi.

## 4. Quan hệ tập hợp: thành viên khác vị trí

Ví dụ về học viên đang tham gia một khóa:

~~~json
{
  "courseId": "course-42",
  "learnerIds": ["L1", "L2", "L3"]
}
~~~

Nếu yêu cầu chỉ là “ai đang tham gia?”, các payload `["L1", "L2", "L3"]` và `["L3", "L1", "L2"]` biểu thị cùng một **tập**. Thứ tự mảng có trong cú pháp JSON nhưng không phải một phần của hợp đồng nghiệp vụ. Hệ thống có thể sắp học viên theo tên khi hiển thị, và phải nói rõ cách sắp đó.

Với bài học:

~~~json
{
  "courseId": "course-42",
  "lessonIds": ["intro", "contracts", "batch"]
}
~~~

Đổi thành `["intro", "batch", "contracts"]` có thể là thay đổi thực sự nếu thứ tự học được quy định. Quan hệ này thường là **ordered set**: mỗi bài xuất hiện tối đa một lần và vị trí của nó có ý nghĩa.

Một câu hỏi kiểm tra hữu ích: **nếu hoán đổi hai phần tử nhưng giữ nguyên thành viên, nghiệp vụ có thay đổi không?** Nếu không, có thể bạn đang mô hình hóa một tập hợp mà giao diện tự sắp xếp; nếu có, thứ tự phải được lưu, kiểm thử và bảo vệ như dữ liệu.

## 5. Tính duy nhất: phải định nghĩa khóa và phạm vi

“Không trùng” chỉ có nghĩa khi định nghĩa được phần nào của dữ liệu tạo nên danh tính quan hệ.

| Quan hệ | Khóa duy nhất gợi ý | Phạm vi và ý nghĩa |
|---|---|---|
| Bài thuộc khóa | `(courseId, lessonId)` | Một bài chỉ đặt một lần trong một khóa |
| Học viên đang tham gia | `(courseId, learnerId)` | Một quan hệ thành viên tại thời điểm xét |
| Tag của bài | `(lessonId, normalizedTag)` | Một tag chuẩn hóa không lặp trong bài |
| Quyền thuộc vai trò | `(roleId, permissionId)` | Một quyền chỉ gán một lần trong vai trò |
| Slug khóa học | `(tenantId, slug)` | Slug duy nhất trong tenant, không nhất thiết toàn hệ thống |
| Sự kiện nhận ngoài | `(sourceId, eventId)` | Cần xác định nguồn phát ID để chống gửi lặp |

Nếu ID chỉ duy nhất trong từng tenant, không được dùng `lessonId` làm khóa toàn cục và vô tình gộp bài của các tenant khác nhau.

### Quy tắc so sánh và chuẩn hóa

Các chuỗi `"Data"`, `"data"`, `" DATA "` có phải một tag hay ba tag? Phải do hợp đồng quy định trước:

- Với tag không phân biệt hoa/thường, có thể chuẩn hóa khoảng trắng và cách viết trước khi kiểm tra.
- Với ID do hệ thống cấp, tự ý chuyển chữ thường hoặc trim có thể tạo va chạm không mong muốn.
- Với tên người và văn bản Unicode, so sánh đúng có thể cần quy tắc ngôn ngữ, chuẩn hóa Unicode và collation phù hợp.

Đừng âm thầm loại trùng bằng một thao tác kỹ thuật nếu dữ liệu trùng phải được báo lỗi. Và đừng dùng một phép chuẩn hóa chung cho mọi loại khóa.

### Duy nhất theo trạng thái và thời gian

“Một học viên chỉ có **một lượt đăng ký đang hoạt động** cho một khóa” khác với “một học viên chỉ được đăng ký khóa đó **một lần trong đời**”.

Quy tắc thứ nhất có thể cho phép lưu nhiều lượt lịch sử như `cancelled` và `expired`. Quy tắc thứ hai cấm cả việc đăng ký lại. Khi lưu lịch sử, bản ghi thường cần `enrollmentId` riêng, còn ràng buộc “duy nhất đang hoạt động” phải xét trạng thái. Thiết kế unique constraint quá rộng có thể từ chối những thao tác hợp lệ.

## 6. Một hợp đồng dữ liệu cho danh sách bài học

Trong ví dụ khóa học, ta đặt các bất biến:

1. `courseId` định danh khóa học; `lessonIds` lưu thứ tự các bài.
2. Mọi ID là chuỗi hợp lệ và tham chiếu bài học có tồn tại.
3. Không có hai vị trí chứa cùng một `lessonId`.
4. Vị trí là thuộc tính của **quan hệ bài thuộc khóa**, không phải danh tính bền vững của bài.
5. Thứ tự chỉ thay đổi qua những phép cập nhật đã được xác định.
6. Hai người biên soạn cùng sửa phải được phát hiện xung đột hoặc được hòa giải theo một quy tắc rõ.

Một hàm xử lý dữ liệu có thể kiểm tra (2)–(3) trong bộ nhớ, nhưng kiểm tra sự tồn tại và quyền có thể cần truy vấn, còn (6) cần cơ chế cập nhật nguyên tử ở nơi lưu trữ.

## 7. Kiểm tra kiểu, thứ tự và tính duy nhất bằng TypeScript

Đầu vào từ API phải được xem là `unknown` trước khi xác thực. Validator dưới đây giữ thứ tự ban đầu nhưng từ chối bài trùng.

~~~typescript
type CourseOutline = Readonly<{
  courseId: string;
  version: number;
  lessonIds: readonly string[];
}>;

type Issue = Readonly<{
  path: string;
  code: string;
  message: string;
}>;

type ValidationResult<T> =
  | Readonly<{ ok: true; data: T }>
  | Readonly<{ ok: false; issues: readonly Issue[] }>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function validateOutline(
  input: unknown,
  knownLessonIds: ReadonlySet<string>
): ValidationResult<CourseOutline> {
  if (!isRecord(input)) {
    return {
      ok: false,
      issues: [{ path: "$", code: "INVALID_OBJECT",
        message: "Cần một object" }]
    };
  }

  const issues: Issue[] = [];
  if (typeof input.courseId !== "string" ||
      input.courseId.trim() === "") {
    issues.push({
      path: "courseId", code: "INVALID_COURSE",
      message: "Mã khóa học không hợp lệ"
    });
  }
  if (typeof input.version !== "number" ||
      !Number.isSafeInteger(input.version) || input.version < 0) {
    issues.push({
      path: "version", code: "INVALID_VERSION",
      message: "Phiên bản phải là số nguyên không âm"
    });
  }

  if (!Array.isArray(input.lessonIds)) {
    issues.push({
      path: "lessonIds", code: "INVALID_ARRAY",
      message: "Danh sách bài phải là mảng"
    });
  } else {
    const seen = new Set<string>();
    for (let i = 0; i < input.lessonIds.length; i++) {
      const id: unknown = input.lessonIds[i];
      const path = "lessonIds[" + i + "]";

      if (typeof id !== "string" ||
          id.trim() === "" || id.trim() !== id) {
        issues.push({
          path, code: "INVALID_ID",
          message: "Mã bài không hợp lệ"
        });
        continue;
      }
      if (seen.has(id)) {
        issues.push({
          path, code: "DUPLICATE_LESSON",
          message: "Bài học đã có trong khóa"
        });
      }
      seen.add(id);

      if (!knownLessonIds.has(id)) {
        issues.push({
          path, code: "UNKNOWN_LESSON",
          message: "Bài học không thuộc tập ID đã biết"
        });
      }
    }
  }

  if (issues.length > 0) return { ok: false, issues };

  return {
    ok: true,
    data: {
      courseId: input.courseId as string,
      version: input.version as number,
      lessonIds: [...(input.lessonIds as string[])]
    }
  };
}
~~~

Thử validator:

~~~typescript
const knownLessons = new Set(["intro", "contracts", "batch"]);

const valid = validateOutline({
  courseId: "course-42",
  version: 3,
  lessonIds: ["intro", "contracts", "batch"]
}, knownLessons);

const invalid = validateOutline({
  courseId: "course-42",
  version: 3,
  lessonIds: ["intro", "batch", "intro"]
}, knownLessons);

// valid.ok === true
// invalid.ok === false, có DUPLICATE_LESSON tại lessonIds[2]
~~~

**Giới hạn quan trọng:** tập `knownLessonIds` chỉ là ảnh chụp ID ở lúc kiểm tra; nó chưa chứng minh bài vẫn tồn tại và người dùng còn quyền liên kết lúc ghi. Hệ thống cần bảo vệ sự tồn tại/quyền ở ranh giới tương ứng. Trước khi duyệt dữ liệu người dùng gửi, cũng cần giới hạn kích thước payload và số bài tối đa theo hợp đồng.

`readonly string[]` chỉ hỗ trợ kiểm tra lúc biên dịch. Validator tạo một mảng mới để tách khỏi mảng đầu vào, nhưng chưa đóng băng runtime; nếu nhiều thành phần dùng chung, cần thiết kế quyền sở hữu hoặc cơ chế bất biến phù hợp.

## 8. Chuyển vị trí mà không thay đổi tập thành viên

Khi đổi thứ tự, ta muốn thay **vị trí**, còn tập bài học phải giữ nguyên. Hàm sau tạo giá trị mới và giữ nguyên đầu vào:

~~~typescript
type MoveResult =
  | Readonly<{ ok: true; data: CourseOutline }>
  | Readonly<{
      ok: false;
      reason: "LESSON_NOT_FOUND" | "INVALID_INDEX" | "VERSION_OVERFLOW";
    }>;

function moveLesson(
  outline: CourseOutline,
  lessonId: string,
  targetIndex: number
): MoveResult {
  const size = outline.lessonIds.length;
  if (!Number.isSafeInteger(targetIndex) ||
      targetIndex < 0 || targetIndex >= size) {
    return { ok: false, reason: "INVALID_INDEX" };
  }
  const fromIndex = outline.lessonIds.indexOf(lessonId);
  if (fromIndex < 0) {
    return { ok: false, reason: "LESSON_NOT_FOUND" };
  }
  if (fromIndex === targetIndex) {
    return { ok: true, data: outline };
  }
  if (!Number.isSafeInteger(outline.version + 1)) {
    return { ok: false, reason: "VERSION_OVERFLOW" };
  }

  const nextIds = [...outline.lessonIds];
  const [moved] = nextIds.splice(fromIndex, 1);
  nextIds.splice(targetIndex, 0, moved);
  return {
    ok: true,
    data: {
      ...outline,
      version: outline.version + 1,
      lessonIds: nextIds
    }
  };
}
~~~

~~~typescript
const outline: CourseOutline = {
  courseId: "course-42",
  version: 7,
  lessonIds: ["intro", "contracts", "batch"]
};
const result = moveLesson(outline, "batch", 1);

// Khi thành công, thứ tự mới là ["intro", "batch", "contracts"].
// outline.lessonIds vẫn giữ thứ tự ban đầu.
~~~

**Tiền điều kiện:** `outline` đã được xác thực là không chứa ID trùng. Nếu một ID xuất hiện hai lần, việc di chuyển lần xuất hiện đầu sẽ có nghĩa không rõ ràng. Hàm này cũng định nghĩa `targetIndex` là chỉ số **sau khi chuyển**, tính từ 0.

Với mảng, sao chép và dời phần tử có thể tốn `O(n)`. Với vài chục bài học, cách này rõ ràng, dễ kiểm thử. Với cấu trúc rất lớn và nhiều thao tác chèn/xóa, cần đo rồi cân nhắc cơ chế khác. `version` mới chỉ là dữ liệu: để ngăn mất cập nhật, tầng lưu trữ phải **so khớp phiên bản và ghi nguyên tử**.

## 9. Các phép toán tập hợp trong xử lý dữ liệu

Với quan hệ thành viên không có thứ tự nghiệp vụ, phép thêm, xóa, giao, hợp và hiệu thường phù hợp hơn thao tác theo chỉ số.

~~~typescript
function addMember(
  members: ReadonlySet<string>,
  learnerId: string
): ReadonlySet<string> {
  if (members.has(learnerId)) return members;
  const next = new Set(members);
  next.add(learnerId);
  return next;
}

function intersect(
  a: ReadonlySet<string>,
  b: ReadonlySet<string>
): ReadonlySet<string> {
  return new Set([...a].filter(id => b.has(id)));
}

const active = new Set(["L1", "L2", "L3"]);
const completed = new Set(["L2", "L4"]);
const both = intersect(active, completed); // Chỉ chứa L2
~~~

Trong JavaScript, `Set<string>` kiểm tra tính duy nhất theo giá trị chuỗi. Nhưng `Set<object>` so sánh các object theo **identity tham chiếu**:

~~~typescript
const learners = new Set([
  { learnerId: "L1" },
  { learnerId: "L1" }
]);
console.log(learners.size); // 2
~~~

Nếu hợp đồng yêu cầu duy nhất theo `learnerId`, hãy dùng `Set<string>` hoặc `Map<string, Learner>` với khóa được xác thực; không chỉ dựa vào `Set` chứa object. Nếu trùng là lỗi nghiệp vụ, đừng âm thầm gọi `new Set(ids)` để bỏ bản trùng: cần báo rõ lỗi hoặc có chính sách gộp có chủ đích.

## 10. Multiset: đếm số lần xuất hiện

Không phải mọi phần tử lặp đều sai. Nếu ba lần timeout xảy ra trong một khoảng thời gian, chúng là ba sự kiện cần đếm. Dùng set sẽ làm mất thông tin.

~~~typescript
const failures = ["TIMEOUT", "TIMEOUT", "VALIDATION", "TIMEOUT"];

function frequencies(values: readonly string[]): Map<string, number> {
  const result = new Map<string, number>();
  for (const value of values) {
    result.set(value, (result.get(value) ?? 0) + 1);
  }
  return result;
}

const counts = frequencies(failures);
// TIMEOUT -> 3; VALIDATION -> 1
~~~

**Multiset** dùng khóa đại diện loại phần tử, còn giá trị đếm đại diện số lần xuất hiện. Tuy nhiên, nếu ba thông điệp `TIMEOUT` là ba lần gửi lại của **cùng một sự kiện** từ hệ thống ngoài, có thể cần idempotency để tránh đếm lặp. Phải xác định sự khác biệt giữa nhiều sự kiện hợp lệ và nhiều lần giao cùng sự kiện.

## 11. SQL: duy nhất của thành viên và duy nhất của vị trí

Với quan hệ bài thuộc khóa, hai ràng buộc khác nhau:

- Một bài không được xuất hiện nhiều lần trong cùng khóa: duy nhất theo `(course_id, lesson_id)`.
- Hai bài không được chiếm cùng vị trí trong cùng khóa: duy nhất theo `(course_id, position)`.

~~~sql
CREATE TABLE course_lesson (
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  lesson_id VARCHAR(100) NOT NULL REFERENCES lesson(lesson_id),
  position INTEGER NOT NULL CHECK (position >= 0),
  PRIMARY KEY (course_id, lesson_id),
  CONSTRAINT unique_course_position
    UNIQUE (course_id, position)
);
~~~

Ví dụ giả định bảng `course` và `lesson` đã tồn tại; cú pháp chi tiết có thể khác giữa các hệ quản trị. Hai unique constraint bảo vệ các ràng buộc tương ứng nhưng **không bảo đảm vị trí liên tiếp**: các giá trị `0, 2, 10` không bị cấm bởi schema này. Nếu nghiệp vụ đòi vị trí `0, 1, 2, ...`, việc cập nhật cả tập phải duy trì thêm điều kiện đó.

Để đọc theo thứ tự đã lưu:

~~~sql
SELECT lesson_id, position
FROM course_lesson
WHERE course_id = :course_id
ORDER BY position ASC, lesson_id ASC;
~~~

**Không có `ORDER BY`, SQL không cam kết thứ tự hàng.** Dù truy vấn trước đó có vẻ luôn trả theo khóa chính, điều đó không phải hợp đồng thứ tự. Đối với tập học viên chỉ cần sắp theo tên khi hiển thị, dùng `ORDER BY display_name, learner_id` trong truy vấn thích hợp thay vì tự gán vị trí nghiệp vụ cho quan hệ.

### Sắp xếp lại nhiều hàng

Đổi chỗ hai bài có thể tạm gây trùng `position` nếu mỗi hàng được cập nhật riêng trong lúc unique constraint đang được kiểm tra. Có thể cân nhắc transaction, giá trị vị trí trung gian, thuật toán đánh lại vị trí hoặc unique constraint trì hoãn kiểm tra nếu hệ quản trị hỗ trợ.

Các cơ chế này **không tương đương trên mọi database**. Cần kiểm thử tình huống hai người chỉnh sửa cùng lúc, rollback giữa chừng, và xung đột thứ tự. Một cách phổ biến là so sánh `expectedVersion` của toàn bộ outline và chỉ ghi nếu phiên bản khớp, rồi tăng phiên bản nguyên tử.

### Chỉ số liên tục và thứ tự thưa

| Cách lưu thứ tự | Ví dụ | Ưu điểm | Đánh đổi |
|---|---|---|---|
| Chỉ số liên tục | `0, 1, 2, 3` | Dễ hiểu và kiểm tra | Chèn vào giữa có thể cập nhật nhiều hàng |
| Hạng thưa | `100, 200, 300` | Chèn `150` không cần đánh lại toàn bộ | Khoảng trống hết dần, cần tái cân bằng |
| Khóa xếp hạng dạng chuỗi | Chuỗi có quy tắc so sánh riêng | Phù hợp một số hệ thống cộng tác | Cần thuật toán, xử lý xung đột và giới hạn độ dài |

Đừng tự dùng số thực để liên tục chèn “giữa hai vị trí” mà bỏ qua giới hạn độ chính xác. Chọn cách lưu trữ theo khối lượng chỉnh sửa, kích thước danh sách và yêu cầu cạnh tranh đã đo.

## 12. Đồng thời và tính duy nhất ở nơi lưu trữ

Kiểm tra trùng ở ứng dụng chỉ đúng tại một thời điểm. Hai request có thể cùng đọc “chưa có” rồi cùng ghi:

~~~text
Request A: đọc -> chưa có (course-42, L1)
Request B: đọc -> chưa có (course-42, L1)
Request A: ghi (course-42, L1)
Request B: ghi (course-42, L1)
~~~

Nếu một cặp học viên–khóa học chỉ được có một hàng thành viên, ràng buộc ở database có thể bảo vệ tính duy nhất:

~~~sql
CREATE TABLE course_member (
  course_id VARCHAR(100) NOT NULL REFERENCES course(course_id),
  learner_id VARCHAR(100) NOT NULL REFERENCES learner(learner_id),
  PRIMARY KEY (course_id, learner_id)
);
~~~

Đây là mô hình **trạng thái thành viên hiện tại**, chưa đủ để giữ nhiều lượt đăng ký lịch sử. Nếu cần lịch sử và chỉ cấm hai lượt `active` cùng tồn tại, phải có `enrollment_id` riêng và quy tắc duy nhất có điều kiện; cách thực hiện tùy tính năng của database.

**Idempotency khác uniqueness:** idempotency tránh thực hiện lại tác dụng phụ khi **cùng request** được gửi lại; uniqueness cấm hai **quan hệ tương đương**, kể cả do hai request khác nhau tạo ra. Một hệ thống cần cả hai khi xử lý retry, phản hồi mạng thất lạc và cập nhật đồng thời.

Thứ tự cũng có nguy cơ **lost update**: người A chuyển bài A lên đầu, người B chuyển bài C lên đầu trên cùng phiên bản; lần ghi cuối có thể xóa thay đổi của người trước. Kiểm tra phiên bản nguyên tử hoặc cơ chế hợp nhất có quy tắc giúp phát hiện và xử lý xung đột này.

## 13. Đồ thị quan hệ và tính duy nhất của cạnh

Quan hệ “bài học cần bài khác trước” là tập cạnh của đồ thị:

~~~json
{
  "prerequisites": [
    { "lessonId": "C", "requiresLessonId": "A" },
    { "lessonId": "C", "requiresLessonId": "B" },
    { "lessonId": "D", "requiresLessonId": "C" }
  ]
}
~~~

Thứ tự các cạnh trong mảng không có ý nghĩa nghiệp vụ. Khóa duy nhất cho một cạnh thường là `(lessonId, requiresLessonId)`. Tuy nhiên, **không trùng cạnh chưa đủ** để tạo đồ thị hợp lệ: nếu không cho phép phụ thuộc vòng, cần kiểm tra chu trình; ví dụ A yêu cầu B và B yêu cầu A là không thể hoàn thành theo thứ tự học.

Hãy phân biệt:

- `lessonId`: danh tính của bài.
- `(courseId, lessonId)`: danh tính quan hệ bài thuộc khóa nếu mỗi bài chỉ có một vị trí.
- `position`: thuộc tính vị trí của quan hệ, có thể thay đổi.
- `(lessonId, requiresLessonId)`: danh tính cạnh phụ thuộc.

Nếu nghiệp vụ cho phép một bài xuất hiện nhiều lần trong cùng khóa, nên tạo `placementId` cho **mỗi lần đặt**, thay vì ép `lessonId` phải duy nhất. Khi ấy `lessonId` vẫn tham chiếu nội dung dùng chung, còn `placementId` xác định từng vị trí.

## 14. Hiệu năng và lựa chọn cấu trúc vật lý

Tư duy hướng dữ liệu luôn phân biệt **ngữ nghĩa quan hệ** với **biểu diễn runtime**. Một ordered set có thể dùng mảng ID có validator, một mảng cùng bảng tra cứu, hay bảng SQL với cột vị trí.

| Nhu cầu | Cách thường phù hợp | Điều cần đo |
|---|---|---|
| Duyệt lần lượt theo thứ tự | Mảng/sequence | Thông lượng duyệt, chi phí đọc bộ nhớ |
| Kiểm tra ID là thành viên | Set hoặc Map với khóa đã chuẩn hóa | Bộ nhớ và độ trễ tra cứu |
| Duy trì thứ tự và duy nhất | Mảng + kiểm tra ID, hoặc cấu trúc kết hợp | Chi phí chèn/xóa, cập nhật vị trí |
| Lưu lịch sử nhiều lần xuất hiện | Sự kiện có ID riêng, multiset hoặc bản ghi lượt | Kích thước lưu trữ, truy vấn lịch sử |
| Truy vấn quan hệ ở quy mô lớn | Bảng liên kết, chỉ mục, phân trang hoặc batch | Số truy vấn, latency và chi phí giao dịch |

Trong JavaScript, `Set` có thứ tự lặp theo thứ tự thêm, nhưng nếu hợp đồng chỉ nói “tập thành viên”, người sử dụng không nên phụ thuộc vào thứ tự đó. Với `Set<object>`, tính duy nhất lại dựa trên tham chiếu chứ không dựa vào ID nghiệp vụ.

Ở workload rất lớn, dữ liệu có thể được bố trí thành mảng liên tục, SoA, cấu trúc index hoặc ECS để tăng tính cục bộ truy cập và xử lý theo lô. **Không có cấu trúc nào luôn nhanh hơn** trên mọi tình huống. Đo trên dữ liệu đại diện, tính cả chi phí cấp phát, GC, CPU cache, cập nhật đồng thời, I/O và khả năng bảo trì.

## 15. Các lỗi thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng mảng mà không nói có được lặp không | Nơi này cho trùng, nơi khác tự khử trùng | Ghi hợp đồng sequence/set/multiset/ordered set |
| Dùng `new Set` để lặng lẽ bỏ bản trùng | Che giấu lỗi hoặc làm mất thông tin | Trả lỗi hoặc công bố quy tắc gộp |
| Dùng index làm ID lâu dài | Sắp xếp khiến liên kết trỏ sai | Dùng ID ổn định, index chỉ là vị trí |
| Tin thứ tự mặc định từ SQL | Đầu ra phụ thuộc kế hoạch truy vấn | Luôn `ORDER BY` khi thứ tự quan trọng |
| Chỉ kiểm tra trùng ở ứng dụng | Hai request đồng thời vẫn ghi trùng | Ràng buộc duy nhất/giao thức ghi nguyên tử |
| Quên phạm vi tenant | Gộp nhầm thực thể của các tổ chức | Khóa ghép gồm phạm vi |
| Cấm trùng vĩnh viễn khi nghiệp vụ cho đăng ký lại | Mất khả năng giữ lịch sử đúng | Phân biệt lượt lịch sử và quan hệ đang hiệu lực |
| Lưu cả hai chiều quan hệ mà không có nguồn chuẩn | Quan hệ có thể lệch sau sửa | Đặt nguồn có thẩm quyền hoặc cơ chế đồng bộ |
| Chỉ bảo vệ vị trí duy nhất mà cần vị trí liên tiếp | Tồn tại `0, 3, 10` không mong muốn | Bảo vệ tính liên tục trong transaction |
| Tự sắp theo tên và ghi đè thứ tự người dùng chọn | Mất thứ tự nghiệp vụ | Tách hiển thị khỏi dữ liệu thứ tự |
| Dùng timestamp làm thứ tự tuyệt đối | Trùng timestamp hoặc lệch đồng hồ | Định nghĩa sequence number/tie-break phù hợp |

## 16. Quy trình phân tích một quan hệ mới

**Bước 1 — Mô tả ý nghĩa.** Quan hệ là “thuộc”, “tham gia”, “đứng trước”, “phụ thuộc” hay “xuất hiện trong nhật ký”?

**Bước 2 — Chọn ngữ nghĩa.** Có thứ tự nghiệp vụ không? Cho phép cùng phần tử xuất hiện nhiều lần không? Có cần đếm số lần không?

**Bước 3 — Định nghĩa khóa và phạm vi.** Tính duy nhất theo ID, khóa ghép, tenant, thời gian hay trạng thái có hiệu lực?

**Bước 4 — Viết bất biến.** Ví dụ thành viên hợp lệ, không trùng, vị trí không xung đột, đồ thị không chu trình hoặc không vượt số lượng.

**Bước 5 — Chọn biểu diễn logic.** Mảng, set, map, quan hệ có ID, bản ghi lượt xuất hiện, cạnh đồ thị hay một tổ hợp.

**Bước 6 — Thiết kế phép biến đổi.** Thêm, xóa, đổi vị trí, đếm và tra cứu cần có đầu vào/đầu ra tường minh, kiểm tra lỗi và bảo toàn bất biến.

**Bước 7 — Bảo vệ khi lưu.** Dùng khóa duy nhất, transaction, version check, idempotency và cơ chế hòa giải khi phù hợp.

**Bước 8 — Kiểm thử và đo.** Chạy trường hợp trùng, thiếu, đồng thời, phân trang, tập lớn; đo chi phí truy vấn và cập nhật thật.

## 17. Bài tập thực hành

### Bài tập A — Phân loại quan hệ

Phân loại danh sách bài học của khóa, tag của bài, lịch sử đăng nhập và thống kê mã lỗi vào sequence, set, multiset hoặc ordered set. Với mỗi trường hợp, giải thích hoán đổi vị trí hoặc thêm phần tử trùng có thay đổi nghĩa không.

**Tiêu chí đạt:** phân biệt được ngữ nghĩa dù cả bốn đều có thể đi qua API dưới dạng JSON.

### Bài tập B — Xác thực tính duy nhất

Viết validator nhận danh sách `learnerIds`. Từ chối ID rỗng, ID trùng và ID ngoài phạm vi tenant được phép. Kiểm thử hai chuỗi có khác biệt chữ hoa và khoảng trắng; quyết định trước có chuẩn hóa hay không.

**Tiêu chí đạt:** lỗi chỉ ra vị trí trùng, khóa duy nhất và phạm vi rõ ràng; không âm thầm loại phần tử.

### Bài tập C — Di chuyển bài học

Cho `[A, B, C, D]`, di chuyển D đến chỉ số 1, rồi A đến chỉ số 3 bằng hàm không sửa đầu vào. Thử chỉ số âm, ngoài khoảng, ID không tồn tại và hai request sửa từ cùng một phiên bản.

**Tiêu chí đạt:** tập thành viên không đổi, thứ tự thay đổi đúng yêu cầu và xung đột cập nhật được phát hiện.

### Bài tập D — Lịch sử đăng ký

Học viên có thể hủy rồi đăng ký lại khóa học, nhưng chỉ được có một lượt `active`. Thiết kế khóa riêng cho lượt lịch sử và cơ chế duy nhất dành cho trạng thái hiệu lực. Giải thích cách chống hai request `active` cùng lúc.

**Tiêu chí đạt:** không mất lịch sử; phân biệt unique constraint với idempotency.

### Bài tập E — Thứ tự phụ thuộc

Với C cần A và B, D cần C, hãy đưa ra hai thứ tự topo hợp lệ. Thêm ràng buộc A cần D và giải thích vì sao đồ thị có chu trình. Nêu cách phát hiện chu trình trước khi công bố khóa học.

**Tiêu chí đạt:** hiểu rằng thứ tự hiển thị toàn phần là một lựa chọn, còn quan hệ phụ thuộc có thể chỉ là thứ tự bộ phận.

## 18. Checklist tự đánh giá

- [ ] Đã chọn rõ sequence, set, multiset hoặc ordered set cho từng quan hệ.
- [ ] Đã phân biệt thứ tự nghiệp vụ với sắp xếp để hiển thị.
- [ ] Đã định nghĩa khóa duy nhất, quy tắc so sánh và phạm vi.
- [ ] Đã phân biệt ID ổn định với vị trí/index và lượt xuất hiện.
- [ ] Đã biết khi nào trùng là lỗi và khi nào số lần xuất hiện có ý nghĩa.
- [ ] Validator từ chối dữ liệu sai trước khi thực hiện phép biến đổi.
- [ ] Thêm, xóa và đổi thứ tự bảo toàn bất biến.
- [ ] Các ràng buộc cần dữ liệu bên ngoài được bảo đảm tại ranh giới phù hợp.
- [ ] Truy vấn đòi thứ tự có `ORDER BY` rõ ràng.
- [ ] Ghi đồng thời có cơ chế tránh trùng và lost update.
- [ ] Việc tối ưu cấu trúc bộ nhớ/lưu trữ có số đo làm căn cứ.

## Kết luận

Khi mô hình hóa một quan hệ, hãy xác định **thứ tự có ý nghĩa hay không, phần tử có được lặp lại hay không, và “trùng” được quyết định bởi khóa nào trong phạm vi nào**. Bốn mô hình sequence, set, multiset và ordered set giúp biểu đạt những quy tắc rất khác nhau dù bên ngoài có thể cùng là một mảng hoặc bảng dữ liệu.

Trong lập trình lấy dữ liệu làm trung tâm, các quy tắc này phải xuất hiện trong hợp đồng, phép biến đổi và kiểm thử. Khi nhiều thành phần cùng ghi, database hoặc giao thức transaction phải tiếp tục bảo vệ bất biến; sau đó mới tối ưu bố trí bộ nhớ, tính cục bộ, xử lý theo lô hoặc SIMD trên workload thực tế.
