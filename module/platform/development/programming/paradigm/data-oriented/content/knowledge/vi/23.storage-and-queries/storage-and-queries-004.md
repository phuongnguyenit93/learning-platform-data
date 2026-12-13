# Chỉ mục và chi phí duy trì khi cập nhật

Trong một nền tảng học tập, dữ liệu tiến độ có thể chứa hàng triệu bản ghi. Trang hồ sơ cần lấy nhanh các bài của một học viên; dashboard cần tìm bài đã hoàn thành theo khóa học; hệ thống phân tích lại cần quét toàn bộ dữ liệu để tạo báo cáo. Nếu mỗi truy vấn đều duyệt tất cả bản ghi, thời gian phản hồi có thể tăng theo quy mô lưu trữ. **Chỉ mục** (*index*) giúp tìm nhanh những bản ghi phù hợp mà không phải lúc nào cũng quét toàn bộ tập dữ liệu.

Nhưng chỉ mục không phải một phép tăng tốc miễn phí. Mỗi khi thêm, xóa hoặc đổi một giá trị được lập chỉ mục, hệ thống phải **cập nhật cấu trúc chỉ mục** cho khớp với dữ liệu gốc. Nhiều chỉ mục có thể làm tăng bộ nhớ/đĩa, lưu lượng ghi, phân bổ, thao tác khóa và thời gian bảo trì. Với một workload đọc nhiều nhưng ghi ít, đó có thể là đánh đổi rất tốt; với hàng triệu cập nhật mỗi giây hoặc truy vấn chủ yếu đọc phần lớn bản ghi, một chỉ mục dư thừa có thể gây hại nhiều hơn lợi.

Bài thuộc chương **Lưu trữ và truy vấn** của **Data Oriented Programming (DOP)**. Ta sẽ phân tích chỉ mục dưới góc nhìn **hợp đồng dữ liệu, quyền sở hữu trạng thái, cách bố trí bộ nhớ và chi phí đọc–ghi**; đồng thời liên hệ đến SoA, AoSoA, ECS, batch và SIMD. Ví dụ dùng dữ liệu tiến độ học tập, cấu trúc chỉ mục phụ trong TypeScript và SQL. Mục tiêu không phải chọn một loại index cho mọi ứng dụng, mà là **thiết kế các đường truy cập phù hợp và duy trì tính đúng khi dữ liệu thay đổi**.

> **Nguyên tắc:** Chỉ mục là một **biểu diễn dẫn xuất** từ dữ liệu có thẩm quyền. Một truy vấn nhanh nhờ chỉ mục chỉ đúng nếu chỉ mục vẫn phản ánh trạng thái dữ liệu mà truy vấn được phép quan sát. Vì vậy, tối ưu truy vấn phải đi cùng chi phí xây dựng, cập nhật, khôi phục và đồng bộ chỉ mục.

## 1. Dữ liệu gốc và chỉ mục là hai vai trò khác nhau

Giả sử mỗi bản ghi mô tả trạng thái hiện tại của một bài học đối với một học viên:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";

type ProgressRow = Readonly<{
  id: number;          // Khóa nội bộ ổn định, duy nhất
  learnerId: string;   // Học viên
  courseId: string;    // Khóa học
  status: ProgressStatus;
  secondsSpent: number; // Giây, số nguyên không âm
}>;

const rows: readonly ProgressRow[] = [
  { id: 101, learnerId: "L-01", courseId: "DOP",
    status: "completed", secondsSpent: 300 },
  { id: 102, learnerId: "L-01", courseId: "SQL",
    status: "in_progress", secondsSpent: 120 },
  { id: 103, learnerId: "L-02", courseId: "DOP",
    status: "completed", secondsSpent: 240 },
  { id: 104, learnerId: "L-03", courseId: "DOP",
    status: "not_started", secondsSpent: 0 }
];
```

Nếu ứng dụng hỏi “những bản ghi nào thuộc học viên `L-01`?”, cách đơn giản là quét các dòng:

```ts
function scanByLearner(
  source: readonly ProgressRow[], learnerId: string
): readonly ProgressRow[] {
  return source.filter(row => row.learnerId === learnerId);
}

console.log(scanByLearner(rows, "L-01").map(row => row.id));
// [101, 102]
```

Một chỉ mục phụ có thể lưu **ánh xạ từ khóa tra cứu đến tập ID bản ghi**:

```text
Dữ liệu chính: id -> ProgressRow

101 -> { learnerId: L-01, courseId: DOP, ... }
102 -> { learnerId: L-01, courseId: SQL, ... }
103 -> { learnerId: L-02, courseId: DOP, ... }
104 -> { learnerId: L-03, courseId: DOP, ... }

Chỉ mục theo learnerId:
L-01 -> {101, 102}
L-02 -> {103}
L-03 -> {104}

Truy vấn L-01: tìm nhóm ID -> lấy dòng 101 và 102
```

**Dữ liệu gốc** quyết định các trường thực sự của bản ghi. **Chỉ mục** quyết định đường tìm đến những bản ghi đó. Một bảng `Map` theo ID và một `Map` khác theo `learnerId` là minh họa logic; các cơ sở dữ liệu có thể lưu B-tree, trang chỉ mục, row identifier, primary key hoặc bản sao một số cột theo những cách khác nhau.

Với trường `learnerId` không duy nhất, một chỉ mục phải chỉ tới **nhiều bản ghi**. Không thể dùng `Map<learnerId, singleRow>` nếu một học viên có nhiều bài/khóa học; làm vậy có thể âm thầm ghi đè kết quả. **Hình dạng của index phải tuân thủ lực lượng khóa** (*cardinality*) và hợp đồng truy vấn.

## 2. Từ quét toàn bộ đến tra cứu: chi phí lý thuyết

Gọi n là số bản ghi, k là số bản ghi khớp truy vấn, g là số khóa khác nhau trong chỉ mục. Các ước lượng sau chủ yếu nói về **thời gian thao tác thuật toán**; truy cập cache, I/O, phân trang và hệ quản trị cụ thể có thể làm hằng số rất khác nhau.

| Cách truy cập | Chi phí đọc thường gặp | Chi phí xây/dung lượng | Đặc tính chính |
|---|---|---|---|
| **Quét tuần tự** | O(n) cho một lần lọc | Không cần chỉ mục phụ | Tốt khi đọc phần lớn bảng hoặc dữ liệu nằm liên tiếp. |
| **Hash index** | O(1 + k) trung bình khi tra khóa chính xác | O(n) hoặc theo số entry, tùy thiết kế | Hợp với equality lookup; không hỗ trợ thứ tự/range một cách tự nhiên. |
| **B-tree/B+tree** | Thường O(log n + k) trong mô hình cân bằng | O(n) dung lượng theo số entry | Hỗ trợ equality, range và một số kiểu ORDER BY. |
| **Mảng đã sắp xếp** | O(log n + k) với binary search rồi quét vùng khớp | Cần duy trì thứ tự | Đọc nhanh; chèn vào giữa mảng phẳng có thể phải dời O(n) phần tử. |
| **Bitmap index** | Phụ thuộc bitmap/bitwise operation và tính chọn lọc | Chi phí theo số nhóm, bản đồ bit, nén | Hữu ích cho lọc/tổ hợp trên dữ liệu thích hợp; cập nhật có thể đắt. |
| **Không lập chỉ mục nhưng phân vùng** | Chỉ quét những phân vùng liên quan nếu pruning hợp lệ | Metadata/chi phí phân vùng | Phù hợp khi truy vấn thường giới hạn theo ngày, khóa hoặc shard. |

`O(1)` của hash là **kỳ vọng/trung bình**, không bảo đảm trường hợp xấu hoặc thời gian I/O cố định. Còn B-tree có thể cần nhiều lần đọc trang, phân nhánh và quản lý khóa; `O(log n)` không nói rằng nó sẽ luôn nhanh hơn một lượt quét mảng n nhỏ.

Quan trọng hơn, **tìm đúng ID không phải toàn bộ chi phí truy vấn**. Nếu index chỉ trả k ID, hệ thống còn phải lấy k bản ghi, kiểm tra quyền, lọc điều kiện khác, sắp xếp hoặc tổng hợp. Với các ID phân tán trên đĩa hoặc RAM, k lần truy cập ngẫu nhiên có thể đắt hơn quét tuần tự một vùng liên tiếp.

## 3. Tính chọn lọc quyết định khi nào chỉ mục có ích

**Selectivity** là tỷ lệ bản ghi đáp ứng một điều kiện. Ví dụ bảng có 1.000.000 bản ghi và điều kiện `learnerId='L-01'` chỉ khớp 50 bản ghi thì tỷ lệ khớp là `50 / 1.000.000 = 0,005%`: chỉ mục theo học viên có thể giúp tránh đọc gần như cả bảng.

Ngược lại, điều kiện `status='completed'` khớp 850.000 bản ghi (85%) có thể không được lợi nhiều từ việc lấy ID rồi truy cập từng dòng. Một lượt quét toàn bộ, đặc biệt nếu dữ liệu được tổ chức liên tiếp hoặc theo cột, có thể hiệu quả hơn. **Chi phí thực tế còn phụ thuộc độ rộng bản ghi, nơi lưu dữ liệu, cache, clustering, truy vấn trả những cột nào và kế hoạch thực thi.**

Hãy phân biệt:

- **Cardinality của khóa:** số giá trị khác nhau, ví dụ số học viên, số khóa học hoặc chỉ ba giá trị trạng thái.
- **Selectivity của điều kiện:** tỷ lệ hàng được chọn trong một truy vấn cụ thể.
- **Độ lệch phân bố (skew):** một học viên hoặc một khóa học có thể có nhiều bản ghi bất thường; lấy trung bình không đại diện mọi truy vấn.
- **Tương quan giữa trường:** `courseId` và `status` có thể có phân bố kết hợp khác hẳn khi thống kê từng trường riêng.

Không nên kết luận “cột có ít giá trị phân biệt thì không bao giờ cần index”. Một **partial index** cho một nhóm hiếm, một **bitmap index** trong kho phân tích hoặc tổ hợp nhiều điều kiện có thể vẫn hữu ích. Ngược lại, cột có cardinality cao cũng không mặc định đáng lập index nếu không có truy vấn sử dụng.

## 4. Chỉ mục một trường, chỉ mục kết hợp và thứ tự khóa

Trong SQL, một chỉ mục B-tree kết hợp có thể chứa nhiều trường theo thứ tự, chẳng hạn `(learner_id, course_id)`. Với những truy vấn thường giới hạn theo học viên rồi khóa học, lựa chọn này có thể hỗ trợ rất tốt:

```sql
-- Ví dụ theo cú pháp PostgreSQL.
CREATE TABLE lesson_progress (
    id BIGINT PRIMARY KEY,
    learner_id TEXT NOT NULL,
    course_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('not_started', 'in_progress', 'completed')
    ),
    seconds_spent BIGINT NOT NULL CHECK (seconds_spent >= 0)
);

CREATE INDEX idx_progress_learner_course
    ON lesson_progress (learner_id, course_id);

SELECT id, status, seconds_spent
FROM lesson_progress
WHERE learner_id = 'L-01' AND course_id = 'DOP';
```

Trong B-tree nhiều cột, **thứ tự cột quan trọng**: tiền tố trái thường có vai trò lớn trong cách ràng buộc vùng tìm kiếm. Index `(learner_id, course_id)` thường hữu ích khi có điều kiện theo `learner_id`, nhưng không mặc nhiên là index hiệu quả nhất cho truy vấn chỉ có `course_id`. Khả năng dùng từng điều kiện, skip-scan và kiểu tối ưu cụ thể còn phụ thuộc cơ sở dữ liệu/phiên bản, nên cần xem kế hoạch thực thi thay vì áp một quy tắc tuyệt đối.

Nếu truy vấn thường cần `WHERE course_id = ... AND status = ...`, một index `(course_id, status)` có thể phù hợp hơn. Tuy nhiên, thêm nó đồng nghĩa **các lần ghi có thể phải bảo trì thêm một cấu trúc**. Nên thu thập các truy vấn thực tế trước khi tạo nhiều tổ hợp chỉ mục gần giống nhau.

### Covering index và partial index cũng có giá ghi

Một số engine cho phép **covering index** chứa thêm cột chỉ để đáp ứng kết quả truy vấn mà không cần lấy toàn bộ bản ghi chính. Trong PostgreSQL, ví dụ:

```sql
CREATE INDEX idx_progress_course_status_cover
    ON lesson_progress (course_id, status)
    INCLUDE (seconds_spent);

CREATE INDEX idx_progress_completed_by_course
    ON lesson_progress (course_id)
    WHERE status = 'completed';
```

Index đầu thêm dữ liệu `seconds_spent` vào entry, nên thường tốn thêm dung lượng và khi trường đó đổi có thể phát sinh công việc duy trì index. Nó **không bảo đảm** mọi truy vấn sẽ là index-only scan; trong PostgreSQL, điều kiện về khả năng nhìn thấy phiên bản hàng cũng ảnh hưởng việc có cần quay lại heap hay không.

Index thứ hai chỉ chứa những hàng `completed`: có thể nhỏ hơn index toàn bảng nếu trạng thái này hiếm và truy vấn phù hợp predicate. Nhưng khi một bản ghi chuyển từ `in_progress` sang `completed`, nó phải **được thêm vào partial index**; khi chuyển ngược hoặc bị xóa, entry phải được loại theo cơ chế của engine. Kích thước nhỏ không có nghĩa miễn phí cập nhật.

## 5. Chi phí ghi: một thay đổi phải cập nhật nhiều đường truy cập

Giả sử dữ liệu có **hai chỉ mục phụ**: theo `learnerId` và theo `courseId`. Ta cần xem ba thao tác cơ bản:

| Thao tác | Dữ liệu gốc | Chỉ mục theo learner | Chỉ mục theo course |
|---|---|---|---|
| **INSERT** dòng 105 cho L-01/DOP | Thêm dòng 105 | Thêm ID 105 vào nhóm L-01 | Thêm ID 105 vào nhóm DOP |
| **UPDATE** 105 từ L-01 sang L-02 | Thay trường `learnerId` trong dòng | Bỏ ID 105 khỏi L-01, thêm vào L-02 | Không đổi nếu `courseId` giữ nguyên |
| **UPDATE** 105 chỉ đổi `secondsSpent` | Thay thời gian trong dòng | Không cần đổi membership | Không cần đổi membership |
| **DELETE** dòng 105 | Xóa dòng 105 | Bỏ ID 105 khỏi nhóm học viên hiện tại | Bỏ ID 105 khỏi nhóm khóa hiện tại |

Một thay đổi chỉ ảnh hưởng index **nếu cột thuộc index, predicate của partial index hoặc dữ liệu được bao gồm trong index thay đổi theo cách engine cần bảo trì**. Vì vậy, không thể nói mọi `UPDATE` luôn ghi lại mọi index với chi phí giống nhau. Trong hệ quản trị quan hệ, các cơ chế như MVCC, index tuple, page layout và cách cập nhật hàng quyết định số thao tác vật lý cụ thể.

Với B-tree, thêm/xóa entry có thể đòi hỏi tìm đến trang đích, sửa trang, tách/trộn/thu hồi trang theo thuật toán, cập nhật metadata và ghi log phục hồi. Với **LSM-tree**, đường ghi có thể tối ưu theo append/batch nhưng sau đó phải hợp nhất các mức dữ liệu (*compaction*), xử lý bản ghi xóa (*tombstone*) và phát sinh **write amplification** ở các pha khác. Tất cả đều là phần giá phải trả để truy vấn trong tương lai có đường truy cập nhanh.

### Mô hình chi phí theo workload

Giả sử trong một khoảng thời gian có Q lần đọc theo khóa và U lần cập nhật. Tổng chi phí có thể ước lượng theo mô hình:

\[
C_{\text{scan}} \approx Q\,c_{\text{scan}}(n)
+ U\,c_{\text{base-write}}.
\]

\[
C_{\text{indexed}} \approx Q\,c_{\text{index-read}}(n,k)
+ U\,[c_{\text{base-write}} + c_{\text{index-maint}}]
+ c_{\text{build}} + c_{\text{storage}}.
\]

Trong đó `c_build` là chi phí xây chỉ mục (tính phân bổ theo vòng đời quan sát), `c_storage` bao gồm lưu trữ/duy trì tương ứng. Một index đáng dùng khi **mức tiết kiệm truy vấn đủ bù chi phí ghi và lưu trữ** theo mục tiêu của hệ thống, không chỉ khi phép lookup có Big-O đẹp hơn.

**Không điền số thời gian giả định:** truy vấn O(log n) có thể chậm vì I/O phân tán, còn quét O(n) có thể chạy nhanh trên cột đã nén và dữ liệu nằm trong cache. Mô hình trên giúp đặt câu hỏi cần đo, không thay thế benchmark.

## 6. Ví dụ TypeScript: dữ liệu gốc và hai chỉ mục phụ

Để thấy rõ trách nhiệm bảo trì, ta tạo một **kho dữ liệu trong bộ nhớ** có khóa chính `id` và hai index phụ `learnerId`, `courseId`. Mỗi index phụ dùng `Map<string, Set<number>>`, vì một học viên hoặc khóa học có thể khớp nhiều dòng. Ví dụ cố ý không dùng framework ECS hay cơ sở dữ liệu, nhằm làm rõ cơ chế cơ bản.

```ts
type Status = "not_started" | "in_progress" | "completed";

type Row = Readonly<{
  id: number;
  learnerId: string;
  courseId: string;
  status: Status;
  secondsSpent: number;
}>;

function validateRow(row: Row): void {
  if (!Number.isSafeInteger(row.id) || row.id < 0 ||
      typeof row.learnerId !== "string" || !row.learnerId.trim() ||
      typeof row.courseId !== "string" || !row.courseId.trim() ||
      !["not_started", "in_progress", "completed"].includes(row.status) ||
      !Number.isSafeInteger(row.secondsSpent) || row.secondsSpent < 0) {
    throw new Error("Bản ghi tiến độ không hợp lệ");
  }
}

class ProgressStore {
  private readonly rows = new Map<number, Row>();
  private readonly byLearner = new Map<string, Set<number>>();
  private readonly byCourse = new Map<string, Set<number>>();

  private static add(
    index: Map<string, Set<number>>, key: string, id: number
  ): void {
    let ids = index.get(key);
    if (ids === undefined) {
      ids = new Set<number>();
      index.set(key, ids);
    }
    ids.add(id);
  }

  private static remove(
    index: Map<string, Set<number>>, key: string, id: number
  ): void {
    const ids = index.get(key);
    if (ids === undefined || !ids.delete(id)) {
      throw new Error("Chỉ mục không nhất quán với dữ liệu chính");
    }
    if (ids.size === 0) index.delete(key);
  }

  put(input: Row): void {
    validateRow(input);  // Từ chối dữ liệu sai trước khi sửa kho.
    const next: Row = Object.freeze({ ...input });
    const old = this.rows.get(next.id);

    // Chỉ cập nhật membership khi giá trị khóa thay đổi.
    if (old?.learnerId !== next.learnerId) {
      if (old !== undefined) {
        ProgressStore.remove(this.byLearner, old.learnerId, old.id);
      }
      ProgressStore.add(this.byLearner, next.learnerId, next.id);
    }
    if (old?.courseId !== next.courseId) {
      if (old !== undefined) {
        ProgressStore.remove(this.byCourse, old.courseId, old.id);
      }
      ProgressStore.add(this.byCourse, next.courseId, next.id);
    }

    this.rows.set(next.id, next);
  }

  delete(id: number): boolean {
    const old = this.rows.get(id);
    if (old === undefined) return false;
    ProgressStore.remove(this.byLearner, old.learnerId, id);
    ProgressStore.remove(this.byCourse, old.courseId, id);
    this.rows.delete(id);
    return true;
  }

  find(id: number): Row | undefined {
    return this.rows.get(id);
  }

  findByLearner(learnerId: string): readonly Row[] {
    const result: Row[] = [];
    for (const id of this.byLearner.get(learnerId) ?? []) {
      const row = this.rows.get(id);
      if (row === undefined) throw new Error("Chỉ mục có ID mồ côi");
      result.push(row);
    }
    return result;
  }

  countByCourse(courseId: string): number {
    return this.byCourse.get(courseId)?.size ?? 0;
  }

  // Kiểm tra hai chiều: dữ liệu chính -> index và index -> dữ liệu chính.
  verifyInvariants(): void {
    for (const [id, row] of this.rows) {
      if (!this.byLearner.get(row.learnerId)?.has(id) ||
          !this.byCourse.get(row.courseId)?.has(id)) {
        throw new Error(`Thiếu entry index cho id=${id}`);
      }
    }
    for (const [key, ids] of this.byLearner) {
      for (const id of ids) {
        if (this.rows.get(id)?.learnerId !== key) {
          throw new Error(`Entry learner index sai: ${id}`);
        }
      }
    }
    for (const [key, ids] of this.byCourse) {
      for (const id of ids) {
        if (this.rows.get(id)?.courseId !== key) {
          throw new Error(`Entry course index sai: ${id}`);
        }
      }
    }
  }
}
```

**Thiết kế có chủ đích:** `Row` chỉ chứa dữ liệu nguyên thủy và chuỗi, còn lớp `ProgressStore` chịu trách nhiệm index và thay đổi trạng thái. Đối tượng `Row` được `Object.freeze` trước khi lưu, để bên ngoài không dễ sửa `learnerId` qua tham chiếu và làm chỉ mục lỗi thời. Đây chỉ là **đóng băng nông**; ví dụ an toàn theo mức này vì `Row` không có các object con có thể thay đổi. Không nên suy ra `Readonly` TypeScript hoặc `Object.freeze` nông sẽ bảo vệ mọi mô hình dữ liệu lồng nhau.

### Kiểm tra thêm, đổi khóa và xóa

```ts
const store = new ProgressStore();

store.put({ id: 101, learnerId: "L-01", courseId: "DOP",
  status: "in_progress", secondsSpent: 120 });
store.put({ id: 102, learnerId: "L-01", courseId: "SQL",
  status: "completed", secondsSpent: 300 });
store.put({ id: 103, learnerId: "L-02", courseId: "DOP",
  status: "completed", secondsSpent: 240 });

console.log(store.findByLearner("L-01").map(r => r.id));
// [101, 102]

// Đổi học viên sở hữu bản ghi 101: phải đổi membership của index.
store.put({ id: 101, learnerId: "L-03", courseId: "DOP",
  status: "completed", secondsSpent: 180 });

console.log(store.findByLearner("L-01").map(r => r.id)); // [102]
console.log(store.findByLearner("L-03").map(r => r.id)); // [101]
console.log(store.countByCourse("DOP"));                 // 2

store.delete(103);
console.log(store.countByCourse("DOP")); // 1
store.verifyInvariants();               // Không ném lỗi.
```

Khi `status` hoặc `secondsSpent` thay đổi nhưng `learnerId` và `courseId` giữ nguyên, hai membership index này không phải sửa. Nếu sau đó bổ sung index theo `status`, update trạng thái **phải** cập nhật index mới; không thể chỉ thêm code cho đường đọc mà quên code ở `put()` và `delete()`.

**Giới hạn quan trọng:** ví dụ chạy đồng bộ trên **một luồng/agent**, không có truy vấn chen ngang giữa các bước sửa. Nó không bảo đảm tính nguyên tử trước mọi ngoại lệ bất ngờ (ví dụ hết bộ nhớ khi tạo `Set`) và **không phải hệ thống giao dịch**. Trong triển khai đa luồng, cần khóa, snapshot/COW hoặc giao thức đồng bộ để reader không thấy các chỉ mục đã đổi trong khi dữ liệu chính chưa đổi. Với dữ liệu bền vững, cần giao dịch/phục hồi phù hợp, không chỉ một lớp `Map`.

## 7. Bất biến hai chiều và nguy cơ stale index

Một chỉ mục phụ đúng cần thỏa **hai phía**:

1. Với mọi bản ghi `row` trong dữ liệu chính, ID của nó **phải nằm** trong mọi index tương ứng với giá trị khóa hiện tại.
2. Với mọi entry `(key, id)` trong index, bản ghi `id` **phải còn tồn tại** và trường được lập chỉ mục phải đúng bằng `key`.

```text
Tình huống sai:
  Dữ liệu gốc 101: learnerId = L-03
  byLearner[L-01] = {101, 102}
  byLearner[L-03] = {}

Kết quả:
  Truy vấn L-01 trả nhầm 101.
  Truy vấn L-03 bỏ sót 101.

Sửa đúng:
  remove(byLearner[L-01], 101)
  add(byLearner[L-03], 101)
  update row[101].learnerId
  (tất cả được áp dụng như một thay đổi logic nhất quán)
```

Nếu chỉ kiểm tra chiều “row nào cũng có index entry”, một entry mồ côi ở index cũ vẫn có thể tồn tại. Nếu chỉ kiểm tra chiều index → row, một bản ghi bị thiếu khỏi index mới vẫn không bị phát hiện. Hàm `verifyInvariants()` trong ví dụ quét cả hai chiều và hữu ích cho kiểm thử, khôi phục hay debug; chạy nó sau từng lần cập nhật trong đường nóng lại tốn O(n) theo số bản ghi/index entries.

**Tính đúng trước tối ưu:** một truy vấn quét chậm nhưng đúng còn tốt hơn index nhanh nhưng trả thiếu dữ liệu. Một số hệ thống dùng index bất đồng bộ hoặc search index ngoài, khi đó phải mô tả rõ **độ trễ đồng bộ**, khả năng stale result và chiến lược xác minh lại dữ liệu chính khi cần.

## 8. Cơ sở dữ liệu giao dịch tự duy trì index, ứng dụng vẫn chịu chi phí

Trong hệ quản trị quan hệ, chỉ mục được quản lý theo cơ chế của database engine; ứng dụng không trực tiếp gọi `index.add()` sau mỗi câu SQL. Ví dụ:

```sql
BEGIN;

UPDATE lesson_progress
SET learner_id = 'L-03', seconds_spent = 180
WHERE id = 101;

COMMIT;
```

Database chịu trách nhiệm cập nhật chỉ mục liên quan và ghi nhận thay đổi theo cơ chế giao dịch của nó. Nhưng **chi phí maintenance vẫn xuất hiện** trong độ trễ/throughput của `UPDATE`, ghi log, chi phí storage và cạnh tranh tài nguyên. Thêm index có thể khiến write latency tăng dù câu `UPDATE` của ứng dụng không đổi một ký tự.

Ngoài ra, **không phải chỉ mục nào cũng ở cùng transaction với dữ liệu chính**. Nếu ứng dụng ghi hàng vào CSDL rồi phát sự kiện để cập nhật một search index ở dịch vụ khác, có thể xuất hiện khoảng thời gian search index chưa thấy thay đổi. Với yêu cầu nhất quán cao, cần transaction/outbox, CDC, idempotency, checkpoint, retry và khả năng xử lý sự kiện đến sai thứ tự theo hợp đồng. Không được giả định một câu `COMMIT` ở database tự khiến mọi cache hay hệ tìm kiếm ngoài nhất quán ngay lập tức.

### Index và MVCC

Nhiều hệ quản trị hỗ trợ **Multi-Version Concurrency Control (MVCC)**, giữ nhiều phiên bản dữ liệu để các giao dịch đọc snapshot phù hợp. Khi hàng được cập nhật, chi phí index có thể liên quan đến việc chỉ đường tới phiên bản hàng mới, dọn phiên bản cũ và bảo đảm visibility. Trong PostgreSQL, có những trường hợp cập nhật không thay đổi các cột liên quan index có thể tận dụng **HOT update** khi điều kiện lưu trữ thích hợp; không nên mặc định mọi `UPDATE` luôn sửa tất cả index theo cùng cách.

Ngược lại, index-only scan cũng có thể cần kiểm tra visibility, tùy engine và trạng thái trang. Việc tạo covering index chỉ tăng khả năng có đường đọc thuận lợi, **không đảm bảo** truy vấn luôn tránh truy cập bảng gốc.

## 9. Tính đúng khi có nhiều writer và nhiều reader

Ở kho trong bộ nhớ, một luồng có thể đổi `rows`, `byLearner` và `byCourse` theo ba thao tác liên tiếp. Nếu luồng khác truy vấn giữa chừng mà không có đồng bộ, nó có thể thấy **một phần thay đổi**. Cần định nghĩa giao thức nhất quán:

| Chiến lược | Ý tưởng | Đánh đổi |
|---|---|---|
| **Mutex hoặc read/write lock** | Bảo vệ thay đổi dữ liệu và các index như một miền nhất quán | Reader/writer tranh khóa; độ trễ phụ thuộc thời gian giữ khóa. |
| **Ảnh chụp bất biến** | Writer tạo trạng thái và index mới rồi công bố một root snapshot | Copy/COW, vòng đời phiên bản và chi phí công bố. |
| **Single writer + hàng đợi lệnh** | Một thành phần chịu trách nhiệm áp dụng mọi cập nhật | Dễ giữ thứ tự; writer có thể thành điểm nghẽn. |
| **Index ngoài đồng bộ bất đồng bộ** | Dữ liệu gốc cập nhật trước, index được rebuild/apply event sau | Phải chấp nhận eventual consistency, có version/watermark rõ. |

Nếu chọn snapshot bất biến, hãy **công bố cùng một root chứa dữ liệu chính và toàn bộ index**. Công bố từng con trỏ index độc lập có thể khiến reader thấy `rows` của phiên bản mới nhưng `byLearner` của phiên bản cũ. Snapshot cũ phải tiếp tục sống khi reader giữ nó; buffer không được tái sử dụng trước khi hết quyền đọc.

Nếu hệ thống cần **linearizable lookup** hoặc read-your-writes, một chỉ mục cập nhật bất đồng bộ có thể không đáp ứng. Nếu chỉ là bảng gợi ý/tìm kiếm chấp nhận trễ vài giây, eventual consistency với kiểm tra nguồn gốc có thể phù hợp. **Độ mới và cách xử lý sai khác phải là hợp đồng**, không để người dùng tự đoán.

## 10. Batch update: cập nhật từng phần tử hay xây lại index?

Giả sử cần nhập một triệu bản ghi mới. Có ít nhất hai hướng:

1. **Incremental maintenance:** chèn từng dòng và ngay lập tức cập nhật mọi chỉ mục liên quan.
2. **Bulk load/rebuild:** nạp dữ liệu theo lô, sắp xếp hoặc xây lại một số chỉ mục theo thuật toán phù hợp, rồi công bố phiên bản hoàn chỉnh.

Incremental thích hợp khi cần phục vụ truy vấn liên tục và phần thay đổi nhỏ. Bulk load có thể tận dụng duyệt tuần tự, sắp xếp/nhóm khóa và giảm những thao tác ngẫu nhiên; nhưng cần bộ nhớ/đĩa tạm, lịch đồng bộ và chiến lược tránh bỏ lỡ những cập nhật phát sinh trong lúc rebuild.

```text
Incremental:
  row 1 -> base + index A + index B
  row 2 -> base + index A + index B
  ...

Bulk rebuild:
  đọc nguồn theo batch -> chuẩn hóa/kiểm tra
    -> nhóm hoặc sắp khóa -> xây index mới
    -> kiểm tra bất biến -> đổi snapshot/index tại điểm công bố
```

Khi lượng thay đổi lớn so với dữ liệu hiện tại, **rebuild** có thể hiệu quả hơn hàng triệu lần cập nhật rời rạc. Nhưng không có ngưỡng chung: engine, kích thước index, số khóa khác nhau, tần suất ghi và khả năng tạm ngừng đọc đều ảnh hưởng lựa chọn. Một số database có cơ chế xây index đồng thời để giảm thời gian chặn writer, nhưng điều kiện và chi phí khác với tạo index thông thường.

Trong DOP, ta có thể tách **bước tính index mới** khỏi **bước công bố**: xây từ snapshot/các lô đã kiểm tra, xác minh quan hệ ID → nhóm, rồi đổi trạng thái dùng chung ở ranh giới nhất quán. Đây cũng là mô hình hữu ích khi di chuyển dữ liệu giữa AoS/SoA hoặc rebuild search index sau thay đổi schema.

## 11. Bố trí dữ liệu và chỉ mục là hai trục tối ưu khác nhau

Chỉ mục trả lời câu hỏi **“tìm những bản ghi nào?”**; bố trí dữ liệu trả lời câu hỏi **“đọc các trường của chúng tốn bao nhiêu?”**. Hai trục này cần được tối ưu chung nhưng không được đánh đồng.

| Bố trí | Đặc điểm khi truy vấn | Chi phí cập nhật cần quan tâm |
|---|---|---|
| **AoS**: mảng object/bản ghi | Dễ dùng khi truy vấn đọc nhiều trường của cùng một hàng | Mỗi record có thể cấp phát riêng; index trỏ tới object/ID cần quản lý vòng đời. |
| **SoA**: mảng theo cột | Quét vài cột số liên tiếp, thuận lợi cho lọc/batch/SIMD | Các cột phải đồng bộ chỉ số; chèn/xóa ở giữa có thể tốn di chuyển dữ liệu. |
| **AoSoA/chunk** | Xử lý các nhóm nhỏ theo trường; locality tốt cho kernel thích hợp | Di chuyển entity giữa chunk có thể đổi vị trí; index mapping phải cập nhật. |
| **Columnar/bitmap** | Tốt cho tập truy vấn phân tích và lọc theo cột trong điều kiện phù hợp | Chỉnh sửa ngẫu nhiên hoặc nhiều cập nhật nhỏ có thể làm tăng write amplification. |

Trong **ECS**, entity ID thường là danh tính logic, trong khi component được lưu trong dense array hoặc chunk. Nếu xóa bằng **swap-and-pop**, phần tử cuối được chuyển vào slot vừa bỏ trống: chỉ mục trỏ tới **offset vật lý cũ** có thể sai ngay. Một hệ thống an toàn có thể lưu `entity ID → vị trí hiện tại`, hoặc dùng handle kèm generation để phát hiện slot đã tái sử dụng, và cập nhật mapping khi di chuyển.

```text
Trước xóa entity 102:
slot:     0    1    2
entity: 101  102  103

Sau swap-and-pop:
slot:     0    1
entity: 101  103

Mapping entity 103 -> slot 2 phải đổi thành slot 1.
```

**Tối ưu locality không miễn chi phí metadata.** Mảng liên tục giúp quét nhanh hơn nhưng có thể tăng giá chèn/xóa và quản lý ánh xạ; index B-tree hoặc hash nhanh cho tìm ID nhưng truy cập ngẫu nhiên vẫn có thể gây cache miss. Thiết kế nên dựa trên số lần truy vấn theo khóa so với số lượt quét batch và tần suất thay đổi entity.

## 12. Khi nào một lượt quét có thể tốt hơn chỉ mục?

Có những trường hợp **không nên vội tạo chỉ mục**:

- Truy vấn cần gần như **mọi bản ghi**, chẳng hạn tính tổng thời gian của toàn bộ tập mỗi đêm.
- Tập dữ liệu nhỏ hoặc luôn nằm trong cache; overhead lookup, nhảy con trỏ và cấp phát kết quả có thể lớn hơn chi phí quét.
- Dữ liệu được lưu liên tiếp theo cột và có thể xử lý qua **SIMD**, vectorized execution hoặc batch scan rất hiệu quả.
- Workload thay đổi từng bản ghi liên tục nhưng rất ít truy vấn theo khóa của index đề xuất.
- Có **phân vùng hoặc sắp xếp tự nhiên** đủ để loại phần lớn dữ liệu mà không cần index phụ mới.
- Kết quả phải đọc nhiều cột/row mà index không che phủ; hàng loạt truy cập bảng gốc có thể đắt.

Một công cụ phân tích có thể giữ `status[]` dưới dạng mã số nhỏ và dùng phép quét bitset để đếm phần tử `completed`; đây có thể là đường nhanh hơn lookup từng ID. Ngược lại, một API cần một học viên cụ thể thường được lợi rõ từ index hoặc một cách phân vùng theo học viên.

**Gộp vòng lặp** để vừa đếm, vừa tính tổng, vừa lọc trên cùng một lượt duyệt có thể tận dụng dữ liệu đã nằm trong cache. **Index** và **loop fusion** giải quyết các bài toán khác nhau: một cái thu hẹp tập phải duyệt, một cái tái sử dụng dữ liệu trong một lượt xử lý. Không phải lúc nào cần cả hai.

## 13. Bộ lập kế hoạch truy vấn và phép đo thực tế

Trong cơ sở dữ liệu SQL, việc có index **không bảo đảm** planner sẽ dùng nó. Planner thường ước lượng số hàng khớp, phân bố giá trị, chi phí I/O, CPU, sort và các phép join. Thông tin thống kê cũ hoặc lệch phân bố có thể làm kế hoạch kém phù hợp.

Với PostgreSQL, có thể quan sát một truy vấn bằng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status, seconds_spent
FROM lesson_progress
WHERE learner_id = 'L-01' AND course_id = 'DOP';
```

`EXPLAIN ANALYZE` **thực thi truy vấn** để thu thập số liệu. Với câu `SELECT` chỉ đọc như ví dụ, đó là công cụ thường dùng; với DML, không nên chạy tùy tiện trên dữ liệu sản xuất chỉ để xem kế hoạch. Các chỉ số có thể xem gồm thời gian thực tế, số hàng ước lượng so với thực tế, loại scan, số lần đọc trang và lượng buffer đã dùng. Cú pháp này là **PostgreSQL-specific**, không mặc định áp dụng nguyên xi cho mọi hệ CSDL.

Một bảng scorecard khi thử nhiều index:

| Kịch bản | Không có index phụ | Một index phù hợp | Nhiều index |
|---|---|---|---|
| Lookup theo học viên, p95 | Đo | Đo | Đo |
| Quét toàn bộ theo batch | Đo | Đo | Đo |
| INSERT/UPDATE/DELETE, p95 | Đo | Đo | Đo |
| Kích thước index + dữ liệu | Đo | Đo | Đo |
| WAL/log ghi và I/O | Đo | Đo | Đo |
| Lock/contestion hoặc compaction | Đo | Đo | Đo |
| Kết quả truy vấn có đúng và nhất quán? | Kiểm tra | Kiểm tra | Kiểm tra |

Không điền số benchmark suy đoán. Nên dùng dữ liệu có **phân bố khóa thực tế**, bao gồm khóa nóng, khóa hiếm, trạng thái có độ chọn lọc khác nhau và số bản ghi tăng dần. Đo cả **độ trễ phần trăm cao (p95/p99)**, throughput cập nhật, cache/memory, thời gian xây index, chi phí snapshot hoặc GC với chỉ mục in-memory và khả năng phục hồi khi khởi động lại.

## 14. Những lỗi thường gặp trong thiết kế chỉ mục

| Nhầm lẫn | Hệ quả | Cách xử lý |
|---|---|---|
| “Mọi cột dùng trong WHERE đều cần index.” | Dư index, tăng dung lượng và ghi. | Ưu tiên đường truy vấn chủ đạo, độ chọn lọc và đo planner. |
| “Index O(1) nên lúc nào cũng nhanh hơn scan O(n).” | Bỏ qua cache, random I/O, k kết quả và hằng số chi phí. | Đo trên số lượng/phân bố dữ liệu thật. |
| “UPDATE không đổi số hàng nên index không cần bảo trì.” | Đổi khóa hoặc predicate mà index chưa cập nhật. | Duy trì remove-old/add-new; dùng transaction. |
| “Đổi `secondsSpent` luôn phải sửa index theo học viên.” | Làm việc thừa nếu index chỉ chứa khóa học viên và ID. | Phân biệt trường nào thật sự nằm trong index hoặc ảnh hưởng predicate. |
| “Chỉ cần xác minh ID có trong index.” | Có thể còn entry mồ côi hoặc thiếu entry cho khóa mới. | Kiểm tra bất biến hai chiều. |
| “Có index thì planner luôn chọn index.” | Chi phí truy vấn hoặc thống kê có thể khiến seq scan tốt hơn. | Đọc EXPLAIN, cập nhật thống kê theo công cụ quản trị. |
| “Index in-memory có thể trỏ mãi tới slot mảng.” | Swap-and-pop hoặc tái bố trí làm slot thay đổi. | ID/handle ổn định và cập nhật ánh xạ. |
| “Dữ liệu và search index luôn nhất quán khi COMMIT.” | Index ngoài có thể cập nhật trễ hoặc mất sự kiện. | Outbox/CDC, retry, version, idempotency. |
| “Thêm covering index chỉ cải thiện đọc.” | Entry lớn hơn, chi phí ghi/visibility tăng. | Đo toàn workload và chỉ giữ index cần thiết. |
| “Càng nhiều index càng ít phải quét.” | Index cạnh tranh RAM/cache và duy trì lâu hơn. | Đánh giá từng index theo giá trị ròng. |

## 15. Quy trình thiết kế chỉ mục theo tư duy DOP

1. **Chốt mô hình dữ liệu:** khóa chính là gì, trường có thể đổi không, có cho phép bản ghi trùng, thời gian/số liệu có đơn vị nào?
2. **Liệt kê các truy vấn thật:** equality, range, join, order, group, lookup theo ID hay quét theo batch; mỗi loại xảy ra bao nhiêu lần?
3. **Đo baseline không index phụ:** thời gian đọc/ghi, kích thước tập dữ liệu, phân bố khóa, nguồn chi phí CPU/I/O/cache.
4. **Đề xuất index tối thiểu:** chọn khóa, thứ tự composite, predicate/covering khi có lợi; tính cả trường nào thường được cập nhật.
5. **Ước lượng maintenance:** một INSERT/UPDATE/DELETE ảnh hưởng bao nhiêu index và metadata? Có write amplification, compaction hay GC?
6. **Xác định ranh giới nhất quán:** dữ liệu gốc và index phải cùng snapshot/transaction hay chấp nhận eventual consistency có version?
7. **Xác minh bất biến:** không thiếu/không thừa ID; truy vấn qua index và quét toàn bộ phải cho cùng tập kết quả theo cùng snapshot.
8. **Thử theo batch và khi rebuild:** khi nhập dữ liệu lớn, đánh giá incremental vs bulk load, thời gian khóa, bộ nhớ đỉnh và tính liên tục của truy vấn.
9. **Đo cả phía đọc lẫn ghi:** query p95/p99, update throughput/latency, kích thước index, WAL, CPU, cache/GC và độ trễ đồng bộ.
10. **Giữ quyền sở hữu rõ:** entity ID khác slot vật lý; việc chuyển AoS→SoA/AoSoA hoặc thêm system ECS không được phá index và hợp đồng dữ liệu.

## 16. Bài tập vận dụng

Một nền tảng học tập quản lý **5 triệu bản ghi tiến độ**. API cần lấy mọi bài của một học viên; dashboard thường lọc `courseId` và `status`; hệ thống nền nhập khoảng 50.000 sự kiện cập nhật mỗi phút, đồng thời chạy báo cáo tổng hợp toàn bộ dữ liệu vào ban đêm.

1. **Chọn index:** hãy đề xuất một tập index tối thiểu cho ba loại truy vấn và giải thích vì sao không lập index trên mọi cột. Với `(learnerId, courseId)` và `(courseId, status)`, thứ tự cột phục vụ đường truy vấn nào?
2. **Phân tích chi phí:** nếu một `UPDATE` đổi `learnerId` nhưng giữ `courseId`, những index nào phải đổi membership? Nếu chỉ đổi `secondsSpent`, điều gì thay đổi khi cột này nằm trong covering index?
3. **Đọc đúng kết quả:** viết một phiên bản dùng `Map<learnerId, Set<rowId>>`. Sau khi đổi bản ghi 101 từ L-01 sang L-03, hãy trình bày bất biến của index trước và sau cập nhật.
4. **Tương thích với xóa nhanh:** một ECS lưu tiến độ theo dense array và dùng swap-and-pop. Xóa phần tử ở slot 2 khiến phần tử cuối chuyển về slot 2. Cần cập nhật những ánh xạ nào để chỉ mục không trả nhầm entity?
5. **Độ chọn lọc:** nếu `status=completed` khớp 90% bảng, tại sao seq scan có thể thắng index lookup? Trường hợp nào partial index hoặc bitmap có thể hữu ích hơn?
6. **Tái xây theo batch:** mô tả cách nạp một triệu bản ghi mới và rebuild index mà vẫn cho reader cũ thấy một phiên bản tự nhất quán. Khi nào chỉ nên cập nhật tăng dần?
7. **Nhiều luồng:** trong lúc writer đổi `byLearner` và dữ liệu chính, reader có thể thấy lỗi gì? Hãy so sánh mutex, immutable snapshot và search index eventual-consistent.
8. **Thiết kế benchmark:** đề xuất phép thử đo lookup p95, cập nhật p95, bộ nhớ/đĩa, số trang đọc, write amplification và chi phí GC của index Map; so sánh quét SoA theo batch với index khi truy vấn trả 1%, 50% và 90% bản ghi.

**Ghi nhớ:** **Chỉ mục đổi chi phí ghi và lưu trữ để lấy đường đọc nhanh hơn**. Một index hữu ích phải khớp các truy vấn có giá trị thực, có tính chọn lọc phù hợp và được duy trì nhất quán qua thêm/sửa/xóa. Trong DOP, hãy giữ dữ liệu chính là nguồn sự thật, quản lý index như biểu diễn dẫn xuất có quyền sở hữu và vòng đời rõ, tách ID logic khỏi vị trí vật lý, rồi đo cả truy vấn, cập nhật, bộ nhớ, batch và bố trí AoS/SoA/AoSoA trước khi quyết định tạo hay loại bỏ chỉ mục.
