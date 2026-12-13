# Kiểm thử phép biến đổi bằng đầu vào và đầu ra tường minh

Một trong những lợi ích quan trọng của **Data Oriented Programming (DOP)** là có thể mô tả hành vi nghiệp vụ dưới dạng **phép biến đổi dữ liệu**: nhận một giá trị đầu vào, áp dụng quy tắc đã công bố và trả về một giá trị đầu ra. Khi phụ thuộc được đưa vào tham số thay vì giấu trong biến toàn cục, đồng hồ hệ thống, cơ sở dữ liệu hoặc trạng thái UI, kiểm thử thường trở nên đơn giản hơn: chuẩn bị đầu vào, gọi hàm, đối chiếu kết quả và xác nhận đầu vào không bị sửa ngoài ý muốn.

Trong chương **Kiểm thử**, bài này tập trung vào **kiểm thử phép biến đổi bằng đầu vào và đầu ra tường minh**. Ta sẽ xây một phép cập nhật tiến độ học tập, viết các kiểm thử có thể chạy bằng Node.js, sau đó mở rộng đến bất biến dữ liệu, thuộc tính (*property-based tests*), quan hệ biến hình (*metamorphic tests*), thao tác theo lô, ranh giới I/O, và việc so kết quả giữa hai bố trí bộ nhớ. Những kỹ thuật này giúp giữ hợp đồng rõ và giảm trạng thái biến đổi, đồng thời vẫn cho phép chọn SoA, AoSoA, ECS, SIMD hoặc pipeline xử lý theo lô khi cần hiệu năng.

> **Nguyên tắc:** Một bài kiểm thử tốt phải nói rõ **đầu vào nào được cung cấp, kết quả nào được mong đợi và điều kiện nào phải giữ nguyên**. “Hàm chạy không lỗi” chưa chứng minh kết quả đúng; “không sửa biến toàn cục” chưa chứng minh hàm thuần; và việc kiểm thử một hàm thuần không thay thế kiểm thử ranh giới dữ liệu, lưu trữ hay đồng thời.

## 1. Từ thao tác ngầm sang hợp đồng biến đổi tường minh

Hãy xét một hàm cập nhật tiến độ có nhiều phụ thuộc ẩn:

```ts
// Ví dụ CỐ Ý KHÓ KIỂM THỬ, không phải thiết kế khuyến nghị.
async function completeLesson(lessonId: string): Promise<void> {
  const learnerId = currentSession.userId; // Trạng thái toàn cục
  const now = Date.now();                  // Đồng hồ thực
  const row = await database.find(learnerId, lessonId);
  row.completed = true;                   // Sửa trực tiếp đối tượng được chia sẻ
  row.completedAtMs = now;
  await database.save(row);                // I/O bên trong logic
}
```

Kiểm thử hàm này phải chuẩn bị session, đồng hồ, cơ sở dữ liệu, quyền truy cập và trạng thái ban đầu; khó tái hiện lỗi nếu có thay đổi ngoài dự kiến. Thay vào đó, ta chia quy trình thành các trách nhiệm:

```text
Lớp I/O: nạp trạng thái, xác thực danh tính, lấy thời gian
                           |
                           v
Phép biến đổi: decide(current, command, policy, nowMs)
                           |
                           v
Kết quả: Success(nextState) hoặc Failure(errorCode)
                           |
                           v
Lớp điều phối: lưu, công bố, ghi sự kiện hoặc trả lỗi API
```

Hàm biến đổi không cần biết dữ liệu đến từ SQL, tệp JSON, một component ECS hay một bản sao bộ nhớ. Đối với kiểm thử đơn vị, ta có thể tạo các giá trị đầu vào trực tiếp trong mã và kiểm tra đầu ra mà **không cần gọi dịch vụ thật**.

**Đầu vào tường minh** không nhất thiết là một tham số duy nhất: trạng thái, lệnh, cấu hình, thời gian, tỷ giá hoặc seed ngẫu nhiên đều có thể là tham số riêng. **Đầu ra tường minh** có thể là giá trị mới, mã lỗi, danh sách thay đổi (*patch*) hoặc kế hoạch sự kiện; điều quan trọng là không che quyết định nghiệp vụ trong tác dụng phụ khó quan sát.

## 2. Thiết kế phép biến đổi và hợp đồng trước khi viết test

Ta chọn một bài toán nhỏ: cập nhật thời gian học và trạng thái hoàn thành cho một bài học. Để phép thử có tiêu chuẩn độc lập, ta công bố quy tắc trước khi hiện thực.

| Thành phần | Kiểu/miền hợp lệ | Quy tắc |
|---|---|---|
| `current.lessonId` | Chuỗi không rỗng | Danh tính bài học, không bị đổi bởi phép cập nhật. |
| `current.secondsSpent` | Số nguyên an toàn, không âm | Thời gian học tích lũy, đơn vị giây. |
| `current.status` | `not_started`, `in_progress`, `completed` | Trạng thái không tự lùi về mức trước. |
| `command.addedSeconds` | Số nguyên an toàn, không âm | Cộng thêm thời gian; không trừ ngầm. |
| `command.finishLesson` | Boolean | Khi `true`, trạng thái sau là `completed`. |
| `policy.maxSeconds` | Số nguyên an toàn, không âm | Giới hạn tối đa cho tổng thời gian. |
| Kết quả thành công | `ok`, `value`, `changed` | `value` là trạng thái mới; không sửa `current`. |
| Kết quả thất bại | `ok: false`, `error` | Không công bố thay đổi nào; lỗi được biểu diễn rõ. |

Các bất biến được thống nhất:

1. `not_started` phải đi kèm `secondsSpent === 0`; thêm thời gian dương làm trạng thái chuyển sang `in_progress` nếu chưa hoàn thành.
2. `completed` không tự quay về `in_progress` hoặc `not_started`. Trong ví dụ, học viên vẫn có thể tích lũy thêm thời gian sau khi hoàn thành, chẳng hạn khi xem lại bài.
3. Nếu `finishLesson === true`, trạng thái đầu ra là `completed`, kể cả khi thời gian thêm bằng 0.
4. Tổng thời gian phải là số nguyên an toàn và không vượt `policy.maxSeconds`; nếu vượt, trả `LIMIT_EXCEEDED`.
5. Lệnh không làm thay đổi giá trị trả về `changed: false` và có thể dùng lại chính đối tượng đầu vào theo **hợp đồng đầu vào bất biến**.

Không có một quy tắc nghiệp vụ duy nhất cho mọi nền tảng. Ví dụ khác có thể cấm cộng thời gian sau khi hoàn thành, hoặc bắt buộc tăng revision dù lệnh không làm thay đổi trường nào. **Test phải bắt nguồn từ hợp đồng được chọn**, không phải từ một giả định ngầm về nghiệp vụ.

## 3. Mô hình đầu vào và đầu ra cho TypeScript

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type LessonProgress = Readonly<{
  lessonId: string;
  status: ProgressStatus;
  secondsSpent: number;
}>;

type StudyCommand = Readonly<{
  addedSeconds: number;
  finishLesson: boolean;
}>;

type StudyPolicy = Readonly<{
  maxSeconds: number;
}>;

type UpdateResult =
  | Readonly<{ ok: true; value: LessonProgress; changed: boolean }>
  | Readonly<{
      ok: false;
      error: "INVALID_INPUT" | "LIMIT_EXCEEDED";
    }>;

// Hợp đồng khái niệm:
// transitionProgress(current, command, policy) -> UpdateResult
```

`Readonly<T>` giúp TypeScript phát hiện nhiều phép gán không mong muốn khi kiểm tra kiểu, nhưng **không đóng băng object ở runtime** và không tự bảo vệ dữ liệu lồng nhau. Với dữ liệu đến từ JSON hoặc nguồn ngoài, vẫn phải xác thực kiểu và miền giá trị ở thời gian chạy. Hàm biến đổi cũng cần bảo đảm không sửa input qua một tham chiếu khác.

Đối với một đầu vào hợp lệ, phép biến đổi không cần hệ thống đồng hồ hoặc cơ sở dữ liệu. Nếu sau này phải ghi `completedAtMs`, lớp điều phối có thể truyền `nowMs` vào như tham số và kiểm tra nó là thời điểm hợp lệ. **Gọi `Date.now()` bên trong hàm** sẽ khiến hai lần gọi cùng trạng thái và lệnh có thể trả khác nhau dù test không điều khiển được nguyên nhân.

## 4. Ví dụ thực thi: `progress.mjs` chỉ nhận dữ liệu và trả kết quả

Để người học chạy ví dụ mà không phải cài framework ngoài, ta dùng **JavaScript ES module trên Node.js 20+**. Hình dạng object tương ứng các kiểu TypeScript ở trên; phép kiểm tra đầu vào vẫn chạy ở runtime.

```js
// progress.mjs
const STATUSES = new Set(["not_started", "in_progress", "completed"]);

function isNonnegativeSafeInteger(value) {
  return Number.isSafeInteger(value) && value >= 0;
}

/**
 * @returns {{ok:true,value:object,changed:boolean} |
 *           {ok:false,error:"INVALID_INPUT"|"LIMIT_EXCEEDED"}}
 */
export function transitionProgress(current, command, policy) {
  if (current === null || typeof current !== "object" ||
      command === null || typeof command !== "object" ||
      policy === null || typeof policy !== "object" ||
      typeof current.lessonId !== "string" ||
      !current.lessonId.trim() ||
      !STATUSES.has(current.status) ||
      !isNonnegativeSafeInteger(current.secondsSpent) ||
      !isNonnegativeSafeInteger(command.addedSeconds) ||
      typeof command.finishLesson !== "boolean" ||
      !isNonnegativeSafeInteger(policy.maxSeconds) ||
      current.secondsSpent > policy.maxSeconds ||
      (current.status === "not_started" && current.secondsSpent !== 0)) {
    return { ok: false, error: "INVALID_INPUT" };
  }

  const nextSeconds = current.secondsSpent + command.addedSeconds;
  if (!Number.isSafeInteger(nextSeconds) ||
      nextSeconds > policy.maxSeconds) {
    return { ok: false, error: "LIMIT_EXCEEDED" };
  }

  let nextStatus = current.status;
  if (command.finishLesson) {
    nextStatus = "completed";
  } else if (current.status === "not_started" &&
             command.addedSeconds > 0) {
    nextStatus = "in_progress";
  }

  if (nextSeconds === current.secondsSpent &&
      nextStatus === current.status) {
    return { ok: true, value: current, changed: false };
  }

  const next = Object.freeze({
    lessonId: current.lessonId,
    status: nextStatus,
    secondsSpent: nextSeconds
  });
  return { ok: true, value: next, changed: true };
}
```

**Phép biến đổi không truy cập trạng thái bên ngoài:** cùng `current`, `command` và `policy` có cùng kết quả theo quy tắc số học đã công bố. Với đầu vào được giữ bất biến, việc trả lại cùng tham chiếu trong trường hợp *no-op* là có chủ đích; các bài kiểm thử cần xác nhận giá trị đầu vào **không bị biến đổi**.

`Object.freeze(next)` trong ví dụ tạo thêm một hàng rào runtime cho object kết quả chỉ có trường nguyên thủy. Nó là **shallow freeze**, không phải giải pháp bất biến sâu cho mọi đồ thị object. Hàm cũng không âm thầm ép chuỗi `"30"` thành số 30: đầu vào sai kiểu trả lỗi cụ thể để lớp API quyết định phản hồi thế nào.

## 5. Tạo bảng ca kiểm thử từ hợp đồng thay vì từ code

Ta có thể thiết kế test **trước khi viết hàm** bằng bảng quyết định (*decision table*):

| Trạng thái đầu | Lệnh | Giới hạn | Kết quả mong đợi |
|---|---|---:|---|
| `not_started`, 0 giây | `+30`, không finish | 3600 | `in_progress`, 30 giây, `changed=true` |
| `in_progress`, 120 giây | `+60`, không finish | 3600 | `in_progress`, 180 giây |
| `in_progress`, 120 giây | `+0`, finish | 3600 | `completed`, 120 giây |
| `completed`, 120 giây | `+10`, không finish | 3600 | `completed`, 130 giây |
| `in_progress`, 120 giây | `+0`, không finish | 3600 | Không đổi; `changed=false` |
| `not_started`, 10 giây | Bất kỳ lệnh | 3600 | `INVALID_INPUT` theo bất biến trạng thái ban đầu |
| `in_progress`, 3599 giây | `+2`, không finish | 3600 | `LIMIT_EXCEEDED`, không trả trạng thái cập nhật |
| `in_progress`, 120 giây | `-1` hoặc `NaN` | 3600 | `INVALID_INPUT` |
| Bất kỳ hợp lệ | Lệnh `finishLesson: "yes"` | 3600 | `INVALID_INPUT`, không ép kiểu |

Điều quan trọng là **expected output được xác định độc lập với cách viết hàm**. Nếu viết `expected = transitionProgress(input, command, policy)` trong test rồi đem nó so với một lần gọi khác, test chỉ chứng minh tính lặp lại, không kiểm chứng quy tắc nghiệp vụ.

Một test có thể so toàn bộ object thay vì chỉ `secondsSpent`. Nếu chỉ so một trường, lỗi thay nhầm `lessonId`, đổi `status` hoặc trả `changed` sai có thể lọt qua. Đồng thời, với những phép biến đổi có nhiều trường không liên quan, test nên xác nhận **những trường phải được giữ nguyên**.

## 6. Viết unit test có thể chạy bằng `node:test`

Tạo file `progress.test.mjs` đặt cạnh `progress.mjs`. Đoạn mã dưới đây dùng `node:test` và `node:assert/strict` có sẵn trong Node.js 20+, không yêu cầu framework bên thứ ba.

```js
// progress.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { transitionProgress } from "./progress.mjs";

const policy = Object.freeze({ maxSeconds: 3600 });

test("đầu vào tường minh -> đầu ra chính xác", () => {
  const current = Object.freeze({
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 120
  });
  const command = Object.freeze({ addedSeconds: 60, finishLesson: false });

  const result = transitionProgress(current, command, policy);
  assert.deepStrictEqual(result, {
    ok: true,
    value: {
      lessonId: "DOP-01", status: "in_progress", secondsSpent: 180
    },
    changed: true
  });

  // Input và command không bị sửa bởi hàm.
  assert.deepStrictEqual(current, {
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 120
  });
  assert.deepStrictEqual(command, {
    addedSeconds: 60, finishLesson: false
  });
});

test("bắt đầu học chuyển not_started -> in_progress", () => {
  const current = {
    lessonId: "DOP-01", status: "not_started", secondsSpent: 0
  };
  assert.deepStrictEqual(
    transitionProgress(current, { addedSeconds: 30, finishLesson: false }, policy),
    {
      ok: true,
      value: { lessonId: "DOP-01", status: "in_progress", secondsSpent: 30 },
      changed: true
    }
  );
});

test("hoàn thành bài không cần cộng thêm giây", () => {
  const current = {
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 120
  };
  const result = transitionProgress(
    current, { addedSeconds: 0, finishLesson: true }, policy
  );
  assert.equal(result.ok, true);
  assert.equal(result.value.status, "completed");
  assert.equal(result.value.secondsSpent, 120);
});

test("lệnh no-op có thể dùng lại đối tượng ban đầu", () => {
  const current = Object.freeze({
    lessonId: "DOP-01", status: "completed", secondsSpent: 120
  });
  const result = transitionProgress(
    current, { addedSeconds: 0, finishLesson: false }, policy
  );
  assert.equal(result.ok, true);
  assert.equal(result.changed, false);
  assert.strictEqual(result.value, current); // Cùng tham chiếu theo hợp đồng.
});

test("từ chối giá trị không hợp lệ và giới hạn vượt quá", () => {
  const current = {
    lessonId: "DOP-01", status: "in_progress", secondsSpent: 3599
  };
  for (const bad of [-1, NaN, Infinity, 0.5, "2"]) {
    assert.deepStrictEqual(
      transitionProgress(current, { addedSeconds: bad, finishLesson: false }, policy),
      { ok: false, error: "INVALID_INPUT" }
    );
  }
  assert.deepStrictEqual(
    transitionProgress(current, { addedSeconds: 2, finishLesson: false }, policy),
    { ok: false, error: "LIMIT_EXCEEDED" }
  );
  assert.equal(current.secondsSpent, 3599); // Không sửa nửa chừng.
});

test("cùng dữ liệu đầu vào cho kết quả tương đương", () => {
  const current = {
    lessonId: "DOP-01", status: "not_started", secondsSpent: 0
  };
  const command = { addedSeconds: 10, finishLesson: false };
  assert.deepStrictEqual(
    transitionProgress(current, command, policy),
    transitionProgress(current, command, policy)
  );
});
```

Chạy ở thư mục chứa hai file:

```text
node --test progress.test.mjs
```

Trong test lỗi, chúng ta kiểm tra **mã lỗi**, không chỉ chờ một exception bất kỳ. Điều đó giúp phân biệt lệnh sai định dạng với lệnh hợp lệ nhưng vượt giới hạn nghiệp vụ. Các lỗi cơ sở dữ liệu, permission, timeout hoặc serialization nằm ở **lớp điều phối/I/O**, không tự xuất hiện từ hàm `transitionProgress()` trong ví dụ.

**Giới hạn của unit test:** những trường hợp ở trên kiểm tra một tập ví dụ hữu hạn. Chúng không tự chứng minh mọi miền số hoặc mọi chuỗi lệnh đều đúng. Vì vậy, ngoài các case điển hình, cần kiểm tra giá trị biên và các thuộc tính tổng quát.

## 7. Kiểm thử bất biến và việc không sửa đầu vào

Phép biến đổi mới thường được dùng để thay thế thiết kế sửa object tại chỗ. Một lỗi dễ gặp là hàm **trả object mới nhưng đã vô tình sửa một phần object cũ**:

```ts
// Lỗi: thay đổi input dù hàm trả một object mới.
function wrongUpdate(current: { secondsSpent: number }, add: number) {
  current.secondsSpent += add;
  return { ...current };
}
```

Test chỉ kiểm tra object trả về có `secondsSpent` đúng sẽ bỏ qua sai sót này. Muốn phát hiện, hãy giữ **snapshot độc lập của input trước khi gọi** và kiểm tra không đổi; với dữ liệu nhỏ, có thể dùng `structuredClone()` trong test khi cấu trúc hỗ trợ. `Object.freeze()` hỗ trợ phát hiện một số phép ghi vào object dưới chế độ strict, nhưng nó chỉ đóng băng nông nếu không đóng băng các object con.

```js
const input = Object.freeze({
  lessonId: "DOP-01", status: "in_progress", secondsSpent: 10
});
const before = structuredClone(input);
transitionProgress(input, { addedSeconds: 5, finishLesson: false },
                   { maxSeconds: 100 });
assert.deepStrictEqual(input, before);
```

Đây là đoạn bổ sung minh họa, giả sử `assert` đã được import như ở file test. Với object lồng nhau hoặc `Map`, cần chọn cách chụp/so sánh phù hợp; `Readonly<T>` hoặc freeze nông có thể không phát hiện phép sửa thông qua **alias** ở tầng sâu.

Trong DOP, **bất biến của đầu vào** là một phần giao kèo. Tuy nhiên, một số kernel hiệu năng cao được phép **ghi vào output buffer do người gọi cung cấp**. Khi ấy hợp đồng không phải “không có mutation”, mà là “chỉ ghi vùng đích đã được cấp quyền, không sửa vùng nguồn và không truy cập vượt biên”. Test phải kiểm tra đúng loại hợp đồng đó, thay vì bắt mọi API đều trả object mới.

## 8. Kiểm thử giá trị biên và phân lớp dữ liệu

Một chiến lược thường dùng là **phân vùng tương đương** (*equivalence partitioning*): nhóm các đầu vào được kỳ vọng có cùng hành vi, rồi chọn đại diện và biên của mỗi nhóm.

| Miền kiểm thử | Trường hợp đáng thử | Lý do |
|---|---|---|
| Thời gian thêm | `0`, `1`, `maxSeconds - current.secondsSpent`, vượt 1 giây | Bắt lỗi ở ranh giới phép cộng và giới hạn. |
| Dạng số | `-1`, `NaN`, `Infinity`, số lẻ, chuỗi `"5"` | Tránh ép kiểu hoặc làm tròn không có hợp đồng. |
| Tràn số | Gần `Number.MAX_SAFE_INTEGER` rồi cộng vượt | Bắt mất chính xác của JavaScript `number`. |
| Trạng thái | Ba trạng thái hợp lệ và chuỗi lạ | Bảo toàn state machine. |
| Bất biến đầu vào | `not_started` nhưng thời gian dương | Phát hiện trạng thái nguồn không nhất quán. |
| Cờ hoàn thành | `true`, `false`, `undefined`, `"yes"` | Chỉ nhận boolean hợp lệ. |
| Danh tính | Chuỗi rỗng, chuỗi chỉ có khoảng trắng, ID thông thường | Giữ khóa nghiệp vụ có thể tra cứu. |
| Command no-op | `addedSeconds=0`, `finishLesson=false` | Tránh tạo trạng thái khác chỉ vì gọi hàm. |

Nếu chính sách cho phép tối đa 3.600 giây, hãy thử **3.600 là hợp lệ và 3.601 là không hợp lệ** từ cùng một trạng thái nguồn. Nếu chỉ kiểm tra “giá trị rất lớn”, rất dễ bỏ sót lỗi `>=` thay vì `>` hoặc nhầm cận bao gồm/không bao gồm.

Với số thực (`float`/`double`) hoặc phép tổng hợp SIMD, cần thêm các trường hợp sai số làm tròn, `-0`, `NaN`, `Infinity`, phép cộng mất chính xác và độ nhạy thứ tự. Dữ liệu tiền tệ hoặc bộ đếm quan trọng có thể cần số nguyên/decimal thay vì đối chiếu gần đúng tùy tiện.

## 9. Property-based testing: kiểm tra quy luật trên nhiều đầu vào

**Property-based testing** không chỉ liệt kê một vài ví dụ cố định mà mô tả những điều **luôn phải đúng** trên một miền dữ liệu được sinh ra. Các thuộc tính phù hợp với phép cập nhật tiến độ gồm:

1. **Không giảm thời gian:** với lệnh hợp lệ thành công, `next.secondsSpent >= current.secondsSpent`.
2. **Không lùi trạng thái:** `not_started → in_progress → completed`; không có đường tự quay lại trạng thái trước.
3. **Giữ danh tính:** `next.lessonId === current.lessonId`.
4. **Không sửa input:** object trạng thái ban đầu giữ nguyên giá trị.
5. **Tất định:** cùng ba đầu vào bất biến cho kết quả có cùng giá trị.
6. **Tôn trọng giới hạn:** `next.secondsSpent <= policy.maxSeconds`.

Ví dụ vòng kiểm tra có nhiều tổ hợp **deterministic**, không cần thêm thư viện:

```js
// Có thể thêm khối này vào progress.test.mjs.
test("thuộc tính thời gian và trạng thái không lùi", () => {
  const rank = { not_started: 0, in_progress: 1, completed: 2 };
  const statuses = ["not_started", "in_progress", "completed"];

  for (const status of statuses) {
    for (const start of [0, 1, 100, 250]) {
      if (status === "not_started" && start !== 0) continue;
      const initial = { lessonId: "DOP-01", status, secondsSpent: start };
      for (const add of [0, 1, 5, 100]) {
        for (const finishLesson of [false, true]) {
          const result = transitionProgress(
            initial, { addedSeconds: add, finishLesson },
            { maxSeconds: 1000 }
          );
          assert.equal(result.ok, true);
          assert.equal(result.value.lessonId, initial.lessonId);
          assert.ok(result.value.secondsSpent >= initial.secondsSpent);
          assert.ok(result.value.secondsSpent <= 1000);
          assert.ok(rank[result.value.status] >= rank[initial.status]);
        }
      }
    }
  }
});
```

Ví dụ trên chỉ quét **một tập tổ hợp hữu hạn**, không phải một bộ sinh ngẫu nhiên đầy đủ. Các thư viện property-based có thể tạo giá trị theo phân bố đa dạng, **shrink** ca lỗi về đầu vào nhỏ nhất và lưu seed để tái hiện. Nếu dùng sinh ngẫu nhiên, cần kiểm soát **seed**, số lần chạy, miền dữ liệu và cách ghi nhận trường hợp lỗi; không để test khó tái hiện vì `Math.random()` thay đổi liên tục mà không log nguồn sinh.

**Cảnh báo:** một property quá yếu có thể cho nhiều implementation sai vượt qua. Ví dụ “tổng thời gian không giảm” vẫn đúng khi hàm luôn cộng gấp đôi! Phải kết hợp property với các **ví dụ có expected output cụ thể** và các quy tắc độc lập.

## 10. Metamorphic testing: so quan hệ giữa nhiều lần biến đổi

Đôi khi khó biết kết quả chính xác cho một đầu vào rất lớn, nhưng có thể biết **quan hệ phải giữ** giữa những cách thực hiện khác nhau. Đó là *metamorphic testing*.

Với ví dụ tiến độ, nếu chỉ **cộng giây** (`finishLesson=false`) và tổng không vượt giới hạn, việc cộng `a + b` trong một lệnh phải cho cùng trạng thái cuối như cộng `a` rồi cộng `b`. Điều này chỉ đúng vì hợp đồng hiện tại không tạo sự kiện phụ thuộc số lần gọi, không dùng đồng hồ và không có quy tắc phát sinh tại mỗi bước.

```js
test("chia thời gian thành hai lệnh không đổi trạng thái cuối", () => {
  const maxSeconds = 1000;
  const policy = { maxSeconds };

  for (const status of ["not_started", "in_progress", "completed"]) {
    const secondsSpent = status === "not_started" ? 0 : 10;
    const initial = { lessonId: "DOP-01", status, secondsSpent };

    for (const a of [0, 1, 7, 100]) {
      for (const b of [0, 2, 5, 80]) {
        const once = transitionProgress(
          initial, { addedSeconds: a + b, finishLesson: false }, policy
        );
        const first = transitionProgress(
          initial, { addedSeconds: a, finishLesson: false }, policy
        );
        assert.equal(first.ok, true);
        const twice = transitionProgress(
          first.value, { addedSeconds: b, finishLesson: false }, policy
        );
        assert.equal(once.ok, true);
        assert.equal(twice.ok, true);
        assert.deepStrictEqual(twice.value, once.value);
      }
    }
  }
});
```

**Đừng áp dụng quan hệ biến hình sai hợp đồng.** Nếu `finishLesson=true` phát một sự kiện duy nhất, hoặc phí giao dịch được tính cho mỗi lệnh, chia `a+b` thành hai lệnh có thể khác một lệnh. Nếu phép toán trên số thực thay đổi thứ tự cộng, kết quả cũng có thể khác ở những bit thấp; khi đó phải dùng quy tắc sai số phù hợp hoặc một phép tích lũy được định nghĩa rõ.

Những quan hệ khác đáng thử là: **lọc rồi sắp xếp không được làm mất phần tử**, **tổng của các batch bằng tổng cả tập** (khi không có trùng lặp và miền số hợp lệ), và **kết quả của layout SoA phải tương đương kết quả từ AoS** trên cùng dữ liệu logic.

## 11. Kiểm thử nhiều bản ghi và tính nguyên tử của batch

Một ứng dụng thường áp dụng hàng loạt thay đổi thay vì một bài. Ta có thể tách **phép biến đổi của từng bản ghi** khỏi **chính sách áp dụng batch**. Với mô hình thành công toàn bộ hoặc thất bại toàn bộ, một chiến lược là tạo bản sao Map làm việc, áp dụng từng lệnh vào bản sao rồi chỉ trả bản mới nếu mọi lệnh thành công.

```js
// Đặt thêm vào progress.mjs.
export function applyBatch(currentByLesson, commands, policy) {
  if (!(currentByLesson instanceof Map) || !Array.isArray(commands)) {
    return { ok: false, error: "INVALID_INPUT" };
  }

  const draft = new Map(currentByLesson); // Bản sao cấu trúc ngoài.
  for (const command of commands) {
    const previous = draft.get(command?.lessonId);
    if (previous === undefined) {
      return { ok: false, error: "NOT_FOUND" };
    }
    const result = transitionProgress(previous, command, policy);
    if (!result.ok) {
      return { ok: false, error: result.error };
    }
    draft.set(command.lessonId, result.value);
  }

  return { ok: true, value: draft };
}
```

Ở đây `transitionProgress` chỉ đọc `addedSeconds` và `finishLesson`; trường `lessonId` của lệnh batch dùng để xác định bản ghi cần cập nhật. Một command được phép xuất hiện nhiều lần cho cùng lesson: các lệnh sẽ được áp dụng **theo thứ tự** trong Map làm việc. Lựa chọn này cần được viết trong hợp đồng nếu hệ thống thật có cơ chế gom nhóm hoặc song song hóa.

```js
// Thêm vào progress.test.mjs:
// import { transitionProgress, applyBatch } from "./progress.mjs";
test("batch thất bại không làm thay đổi kho nguồn", () => {
  const original = new Map([
    ["A", Object.freeze({ lessonId: "A", status: "in_progress",
                          secondsSpent: 10 })],
    ["B", Object.freeze({ lessonId: "B", status: "not_started",
                          secondsSpent: 0 })]
  ]);

  const result = applyBatch(original, [
    { lessonId: "A", addedSeconds: 20, finishLesson: false },
    { lessonId: "B", addedSeconds: 999, finishLesson: false }
  ], { maxSeconds: 100 });

  assert.deepStrictEqual(result, { ok: false, error: "LIMIT_EXCEEDED" });
  assert.equal(original.get("A").secondsSpent, 10);
  assert.equal(original.get("B").secondsSpent, 0);
});
```

**Lưu ý về ví dụ:** `new Map()` sao chép bảng ánh xạ ngoài, nhưng **dùng chung các object giá trị**; an toàn ở đây vì `transitionProgress` không sửa object nguồn. Trả về `Map` mới vẫn có nghĩa là người gọi có thể sửa nó sau khi nhận; lớp lưu trữ phải quy định quyền sở hữu/công bố trước khi nhiều nơi dùng chung.

Đây là **atomicity ở mức kết quả biến đổi thuần**, không phải giao dịch CSDL hay tính nguyên tử đa luồng. Nếu lớp điều phối đã ghi hai lệnh ra database trước khi lệnh thứ ba lỗi, việc trả mã lỗi không tự rollback I/O trước đó. Với trạng thái bền vững, cần transaction, optimistic concurrency, revision hoặc một giao thức commit tương ứng.

## 12. Đầu vào/đầu ra tường minh giúp kiểm thử lỗi có kiểm soát

Một phép biến đổi không chỉ trả giá trị thành công. Nó cũng có thể trả dữ liệu lỗi **như một phần hợp đồng**:

```text
transitionProgress(current, command, policy)
    |
    +--> { ok: true, value, changed }
    |
    +--> { ok: false, error: INVALID_INPUT }
    |
    +--> { ok: false, error: LIMIT_EXCEEDED }
```

Với kiểu kết quả phân biệt theo `ok`, TypeScript có thể dùng **discriminated union** để buộc caller kiểm tra nhánh trước khi truy cập `value`. Điều này giúp lỗi nghiệp vụ không bị lẫn với lỗi cơ sở dữ liệu, mạng hoặc lỗi lập trình. Unit test nên kiểm tra **mã lỗi và dữ liệu không bị thay đổi**, không chỉ gọi `assert.throws()` cho mọi trường hợp.

Một API có thể chọn ném exception cho đầu vào sai kiểu và trả `Result` cho lỗi nghiệp vụ — cả hai đều có thể hợp lý. Quan trọng là chính sách nhất quán và được kiểm thử. Không nên viết test chấp nhận cả throw, `null`, `{ok:false}` hoặc im lặng bỏ qua rồi gọi đó là khả năng chịu lỗi.

Khi biến đổi có nhiều bước, nên quyết định rõ có **thành công một phần** hay không. Ví dụ `applyBatch()` trả lỗi toàn batch và không công bố `draft`; một pipeline streaming có thể cần ghi nhận từng bản ghi lỗi để tiếp tục các bản ghi hợp lệ. Đó là hai hợp đồng khác nhau và cần hai nhóm kiểm thử khác nhau.

## 13. Tách ranh giới thời gian, ngẫu nhiên và I/O để kiểm thử ổn định

Những đầu vào ẩn thường làm kiểm thử không ổn định (*flaky*): thời gian thực, random không kiểm soát, cấu hình toàn cục, thứ tự mạng, trạng thái file và database. Chúng có thể được **đưa thành đầu vào dữ liệu** ở lớp biến đổi:

```ts
type ExpiryInput = Readonly<{
  expiresAtMs: number;
  nowMs: number;
}>;

function isExpired(input: ExpiryInput): boolean {
  if (!Number.isSafeInteger(input.expiresAtMs) ||
      !Number.isSafeInteger(input.nowMs)) {
    throw new Error("Mốc thời gian không hợp lệ");
  }
  return input.nowMs >= input.expiresAtMs;
}

// Kiểm thử biên tuyệt đối, không cần chờ đồng hồ chạy:
console.assert(isExpired({ expiresAtMs: 1000, nowMs: 999 }) === false);
console.assert(isExpired({ expiresAtMs: 1000, nowMs: 1000 }) === true);
```

Tương tự, một phép lấy mẫu có thể nhận **seed** hoặc chính danh sách giá trị ngẫu nhiên đã sinh; phép quyết định theo quyền có thể nhận `actor` và `permissions` đã xác thực; phép quy đổi tiền tệ nhận `exchangeRate` tường minh thay vì gọi mạng trong chính phép tính.

**Không nên biến tất cả tác vụ I/O thành giả lập trong unit test.** Cần kiểm thử riêng adapter nạp/ghi thật và cách serialize/deserialize, migration schema, transaction, retry, authorization. Điều ta muốn là **kiểm thử nhanh cho phần quyết định** và **kiểm thử tích hợp cho các ranh giới có side effect**, không phải chỉ mock mọi thứ rồi cho rằng hệ thống hoàn chỉnh.

## 14. Golden tests, oracle độc lập và kiểm thử hồi quy

Một **test oracle** là nguồn xác định kết quả mong đợi. Với phép biến đổi đơn giản, oracle có thể là bảng quy tắc và phép tính bằng tay; với pipeline lớn, có thể là implementation tham chiếu, đặc tả dạng JSON fixture hoặc hệ thống được tin cậy.

```json
{
  "name": "finish_without_extra_time",
  "input": {
    "current": { "lessonId": "DOP-01", "status": "in_progress", "secondsSpent": 120 },
    "command": { "addedSeconds": 0, "finishLesson": true },
    "policy": { "maxSeconds": 3600 }
  },
  "expected": {
    "ok": true,
    "value": { "lessonId": "DOP-01", "status": "completed", "secondsSpent": 120 },
    "changed": true
  }
}
```

**Golden fixture** đặc biệt hữu ích khi đổi cấu trúc dữ liệu từ object sang SoA, thay ngôn ngữ triển khai hoặc tối ưu SIMD: cả phiên bản cũ và mới phải đạt các fixture đã được nghiệp vụ xác nhận. Nhưng snapshot test quá lớn cũng có rủi ro: người phát triển có thể cập nhật toàn bộ expected output tự động mà không xem thay đổi ngữ nghĩa.

Để oracle thực sự độc lập, không nên tính `expected` bằng chính hàm đang được test hoặc copy nguyên thuật toán lỗi sang một hàm “tham chiếu” giống hệt. Với dữ liệu nhỏ, một phiên bản chậm nhưng rõ ràng hoặc bảng giá trị kiểm tra bằng tay thường hữu ích hơn cho mục đích đối chiếu.

Trong tuần tự hóa, `decode(encode(x)) === x` **chưa đủ** để bảo đảm đúng định dạng: encoder và decoder có thể cùng sử dụng sai byte order. Cần golden byte vectors độc lập và thử tương tác giữa nhiều ngôn ngữ. Nguyên tắc tương tự áp dụng cho mọi phép biến đổi dữ liệu có hợp đồng ở ranh giới.

## 15. Kiểm thử tương đương khi đổi AoS, SoA, AoSoA và ECS

Đối với DOP, việc tối ưu layout không được làm thay đổi ý nghĩa dữ liệu. Một mô phỏng có thể triển khai phép cập nhật vị trí theo AoS và SoA:

```ts
type Particle = Readonly<{
  id: number;
  x: number;
  vx: number;
}>;

function moveAoS(source: readonly Particle[], dt: number): Particle[] {
  return source.map(p => ({ ...p, x: p.x + p.vx * dt }));
}

function moveSoA(
  x: Float32Array, vx: Float32Array, dt: number
): Float32Array {
  if (x.length !== vx.length) throw new Error("Các cột lệch chiều dài");
  const result = new Float32Array(x.length);
  for (let i = 0; i < x.length; i++) {
    result[i] = x[i] + vx[i] * dt;
  }
  return result;
}
```

Một phép thử so sánh hai layout cần dựng **cùng các entity logic ở cùng thứ tự hoặc một ánh xạ ID rõ ràng**. Ví dụ:

```ts
const source: readonly Particle[] = [
  { id: 11, x: 1, vx: 2 },
  { id: 12, x: 4, vx: -1 }
];

const aos = moveAoS(source, 0.5);
const soa = moveSoA(
  Float32Array.from(source.map(p => p.x)),
  Float32Array.from(source.map(p => p.vx)),
  0.5
);

console.log(aos.map(p => p.x)); // [2, 3.5]
console.log([...soa]);          // [2, 3.5]
```

**Không lấy trường hợp này để khẳng định mọi kết quả float đều bằng tuyệt đối.** Phép cộng/nhân với `Float32Array` lưu kết quả ở độ chính xác `float32`, còn `number` JavaScript thường tính bằng binary64. Với giá trị khác, hai layout có thể khác chút ít do làm tròn. Nếu hợp đồng chấp nhận sai số, hãy kiểm tra bằng dung sai tuyệt đối/tương đối được công bố; nếu cần bằng nhau từng bit, phải chọn cùng biểu diễn và thứ tự tính tương ứng.

Khi dùng **AoSoA**, phải thử chiều dài không chia hết kích thước block để phát hiện đọc/ghi **lane chưa hợp lệ**. Với **ECS**, một entity có thể thiếu `Velocity` và không thuộc query của Movement System; cần đối chiếu theo **entity ID**, không chỉ theo slot mảng. Nếu xóa entity bằng swap-and-pop, test phải kiểm tra ánh xạ entity → vị trí được cập nhật, tránh gán tọa độ của một entity cho entity khác.

Nếu kernel được vector hóa bằng **SIMD**, kiểm thử cần bao phủ phụ thuộc giữa iteration, aliasing, tail lane, mask, scatter trùng chỉ số và sai số reduction. SIMD hợp lệ chỉ khi các phép tính được tổ chức lại **tương đương theo hợp đồng**, không phải vì chỉ số vòng lặp trông đơn giản.

## 16. Differential testing giữa phiên bản đơn giản và phiên bản tối ưu

Khi một pipeline đã có phiên bản đúng nhưng chậm, có thể giữ một **reference implementation** đơn giản làm oracle tạm thời để so với phiên bản tối ưu:

```text
Input đã được xác thực
          |
          +--> Transform tham chiếu (dễ hiểu, có thể chậm)
          |
          +--> Transform tối ưu (batch/SoA/SIMD)
                          |
                          v
           So kết quả theo cùng schema/ID/đơn vị
                          |
                          v
           Báo lỗi nếu khác ngoài dung sai
```

Đây là **differential testing**. Có thể chạy cả hai trên các tập dữ liệu nhỏ đa dạng trong CI, hoặc dùng shadow calculation theo tỷ lệ nhỏ của tải sản xuất nếu đảm bảo không phát tác dụng phụ hai lần. Một pipeline tham chiếu vẫn có thể sai; vì vậy cần các golden fixtures độc lập và các bất biến chung, không dựa duy nhất vào việc hai implementation giống nhau.

Để tránh phép so sánh sai do biểu diễn, hãy chuẩn hóa trước: sắp xếp theo ID nếu thứ tự không phải một phần hợp đồng; so đơn vị thời gian nhất quán; phân biệt missing với `null`; kiểm tra số phần tử và khóa trùng; và không âm thầm bỏ các phần tử mà phiên bản tối ưu chưa xử lý.

Tại các phép tính theo lô, kiểm tra rằng **chia dữ liệu thành nhiều batch rồi ghép kết quả** không thay đổi thống kê với điều kiện partition chính xác, không trùng lặp và phép gộp phù hợp. Với `COUNT DISTINCT`, không được chỉ cộng số distinct từ từng batch; cần hợp nhất tập ID hoặc một thuật toán distinct được thiết kế đúng.

## 17. Hiệu năng được kiểm thử riêng với tính đúng

Một phép biến đổi thuần giúp tạo dữ liệu benchmark lặp lại, nhưng **test chức năng và benchmark có mục tiêu khác nhau**:

| Loại kiểm tra | Câu hỏi chính | Cách đo/đối chiếu |
|---|---|---|
| Unit test | Kết quả có đúng cho một đầu vào xác định? | `assert` với expected output và mã lỗi. |
| Property/metamorphic | Các bất biến/quan hệ có giữ qua nhiều dữ liệu? | Sinh dữ liệu, seed cố định, kiểm chứng thuộc tính. |
| Integration test | Parser/DB/API/queue có nối đúng với phép biến đổi? | Tác vụ thật hoặc môi trường tích hợp kiểm soát. |
| Concurrency test | Nhiều reader/writer có thấy snapshot nhất quán, không mất cập nhật? | Lịch chạy, phiên bản, công cụ phát hiện race phù hợp. |
| Benchmark | Thực thi tốn bao nhiêu thời gian, bộ nhớ và I/O? | Warm-up, nhiều lượt, phân bố độ trễ, profiling. |

**Đừng dùng một unit test rất nhanh để kết luận code nhanh.** Vòng `map/filter/reduce` và một vòng `for` có thể cho kết quả như nhau, nhưng khác số lượt duyệt và cấp phát; ngược lại, một phiên bản ít cấp phát hơn chưa chắc nhanh hơn nếu làm tăng cache miss hoặc cản vector hóa.

Khi đánh giá AoS/SoA, ECS, SIMD hoặc xử lý theo lô, nên đo **cả chi phí chuyển đổi layout, phân bổ buffer, truy vấn, serialize kết quả và GC**, không chỉ một kernel cộng trừ ở giữa pipeline. Trên JVM hoặc Node.js, hãy xét warm-up/JIT, dữ liệu đại diện, nhiều lần chạy và sự khác biệt giữa median với p95/p99.

Tính đúng là **điều kiện tiên quyết** cho benchmark: không được nhận một kết quả nhanh hơn bằng cách bỏ kiểm tra nghiệp vụ, bỏ phần tử cuối không đủ lane hoặc tính sai phép tổng. Một test chức năng có thể chạy ở mỗi commit; benchmark tốn kém hơn thường chạy có kiểm soát trong CI chuyên biệt hoặc khi thay đổi đường nóng.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu đúng |
|---|---|
| “Hàm có tham số là đã thuần.” | Vẫn có thể đọc biến toàn cục, gọi `Date.now()` hoặc sửa object đầu vào. |
| “Chỉ cần assert kết quả trả về.” | Cần kiểm tra đầu vào không bị sửa và các trường/bất biến phải giữ nguyên. |
| “Unit test qua một vài happy path là đủ.” | Giá trị biên, input lỗi, state machine và no-op thường chứa lỗi. |
| “Test thất bại nào cũng chỉ cần throw.” | Nên kiểm tra đúng loại/mã lỗi theo hợp đồng; lỗi nghiệp vụ và lỗi hạ tầng khác nhau. |
| “Property-based test tự chứng minh đúng.” | Property có thể quá yếu; generator có thể bỏ sót miền quan trọng. |
| “Cùng input cho cùng output chứng minh thuật toán đúng.” | Một hàm luôn trả số 0 cũng tất định nhưng có thể sai nghiệp vụ. |
| “Trả object mới luôn là bất biến.” | Hàm có thể đã sửa input hoặc chia sẻ object con mutable. |
| “Batch trả lỗi thì DB đã tự rollback.” | Rollback của giá trị cục bộ khác giao dịch I/O bên ngoài. |
| “Hai layout phải có mảng bằng nhau ở từng slot.” | Với ECS, phải so theo entity ID; có thể khác thứ tự vật lý. |
| “Float32 và number có thể so bitwise mọi lúc.” | Độ chính xác và thứ tự tính có thể khác; chọn dung sai phù hợp hợp đồng. |
| “Benchmark đúng tốc độ là đủ.” | Nếu kết quả sai, phép đo tốc độ không có ý nghĩa; phải xác minh trước. |

## 19. Checklist kiểm thử một phép biến đổi DOP

1. **Viết rõ đầu vào:** trạng thái, lệnh, cấu hình, thời gian, quyền và dữ liệu nào có vai trò trong quyết định?
2. **Viết rõ đầu ra:** giá trị mới, thay đổi, mã lỗi hoặc quyết định nào được trả? Có side effect được phép hay không?
3. **Định nghĩa miền hợp lệ:** kiểu, đơn vị, ràng buộc số, khóa định danh, trạng thái thiếu/null, phiên bản schema.
4. **Liệt kê bất biến:** những trường không đổi, tính đơn điệu, đồng nhất giữa các cột và quan hệ giữa các giá trị.
5. **Dựng bảng ca kiểm thử:** happy path, không đổi, cận dưới/trên, dữ liệu sai và lỗi theo từng nhánh.
6. **Kiểm tra không sửa input:** freeze/snapshot sâu ở mức thích hợp và xác minh các tham chiếu được chia sẻ.
7. **Thêm property/metamorphic:** sử dụng seed/miền sinh hợp lý và có ca kiểm thử độc lập làm oracle.
8. **Kiểm tra batch:** thứ tự lệnh, dữ liệu trùng, rollback cục bộ, phân vùng và hợp nhất kết quả.
9. **Tách kiểm thử I/O:** lưu trữ, serialization, permission, đồng hồ, retry và transaction cần integration tests riêng.
10. **Đối chiếu layout tối ưu:** AoS, SoA, AoSoA, ECS, SIMD theo cùng dữ liệu logic, đúng ID/tail/mask và số học.
11. **Đo sau khi đúng:** benchmark allocation, throughput, p95/p99, cache và độ trễ đầu cuối, không suy đoán từ mã nguồn.
12. **Giữ test dễ đọc:** tên ca nói lên hợp đồng; khi thất bại cho biết input, expected, actual và cách tái hiện.

## 20. Bài tập vận dụng

Một nền tảng học tập chuẩn bị thay cách lưu tiến độ từ mảng object trong API sang các cột SoA cho bộ xử lý theo lô. Nghiệp vụ gồm thêm giây học, chuyển trạng thái, đánh dấu hoàn thành và tổng hợp số bài hoàn thành theo học viên.

1. **Thiết kế hàm thuần:** viết hợp đồng `transitionProgress(current, command, policy)` cho phép cập nhật một bài. Nêu đầy đủ miền dữ liệu, giá trị đầu ra và mã lỗi; giải thích tại sao không gọi DB và đồng hồ ngay trong phép tính.
2. **Lập bảng kiểm thử:** tạo ít nhất 10 ca gồm giá trị thường, no-op, `not_started` có giây dương, vượt giới hạn, chuỗi thay vì số và chuyển `completed` không hợp lệ nếu nghiệp vụ cấm.
3. **Kiểm tra mutation:** thử viết một phiên bản cố ý sửa trực tiếp `current`; tạo test nhận ra rằng dù output có giá trị đúng thì input đã bị thay đổi.
4. **Property testing:** thiết kế generator trạng thái hợp lệ; kiểm tra giây không giảm, trạng thái không lùi, ID giữ nguyên và kết quả không vượt giới hạn. Cần ghi seed và lưu ca lỗi được thu nhỏ thế nào?
5. **Metamorphic testing:** so một lệnh `+a+b` với hai lệnh `+a`, `+b`. Liệt kê điều kiện để quan hệ này đúng và trường hợp có phí, sự kiện hoặc số thực khiến nó không đúng.
6. **Batch:** thiết kế `applyBatch()` sao cho khi một lệnh sai, không có bản cập nhật nào được công bố; phân biệt khả năng rollback của phép biến đổi với transaction của CSDL.
7. **SoA/AoSoA:** tạo hai implementation cùng phép cập nhật và so kết quả theo entity ID. Cần kiểm tra gì ở block cuối, khi xóa bằng swap-and-pop và khi các cột bị lệch chiều dài?
8. **Kiểm thử hệ thống:** ngoài unit test cho phép biến đổi, hãy đề xuất integration tests cho việc đọc/ghi JSON, phiên bản schema, retry event, xử lý trùng và quyền truy cập dữ liệu học viên.
9. **Tối ưu hiệu năng:** sau khi tất cả test chức năng đạt, lên kế hoạch benchmark hai phiên bản object và SoA theo kích thước 1.000, 100.000 và 1.000.000 bản ghi, gồm chi phí cấp phát, GC và độ trễ đầu cuối.

**Ghi nhớ:** **Phép biến đổi có đầu vào và đầu ra tường minh là một đơn vị kiểm thử mạnh của DOP.** Hãy bắt đầu từ hợp đồng dữ liệu, xác định kết quả và bất biến độc lập với code, thử cả trường hợp đúng lẫn sai, kiểm tra không sửa đầu vào và dùng property/metamorphic tests để bao phủ những quy luật tổng quát. Khi thay bố trí AoS/SoA/AoSoA, áp dụng ECS, batch hoặc SIMD, hãy so kết quả theo dữ liệu logic trước; tối ưu chỉ có ý nghĩa khi hợp đồng vẫn đúng và hiệu năng đã được đo.
