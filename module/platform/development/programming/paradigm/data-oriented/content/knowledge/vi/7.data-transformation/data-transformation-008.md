# Hợp nhất dữ liệu và giải quyết xung đột cập nhật

Trong chương **Biến đổi dữ liệu** của **Data-Oriented Programming (DOP)**, chúng ta không chỉ biến một tập dữ liệu thành kết quả mới mà còn phải trả lời câu hỏi: **nếu có nhiều phiên bản của cùng một dữ liệu, phiên bản cuối cùng được tạo ra theo quy tắc nào?** Một người sửa tài liệu khi người khác cũng đang sửa; hai dịch vụ cùng cập nhật trạng thái đơn hàng; ứng dụng ngoại tuyến gửi thay đổi sau khi kết nối trở lại. Chọn nhầm quy tắc hợp nhất có thể làm mất dữ liệu, phá vỡ bất biến nghiệp vụ hoặc khiến người dùng không biết thay đổi của mình đã bị ghi đè.

Tư duy DOP giúp giải quyết vấn đề này bằng **hợp đồng dữ liệu rõ ràng, phép biến đổi nhận các phiên bản làm đầu vào và trả về kết quả hoặc xung đột một cách tường minh**. Phần điều phối thực hiện đọc/ghi, phân quyền và kiểm soát phiên bản; hàm hợp nhất tập trung vào quy tắc. Khi dữ liệu lớn, có thể kết hợp thêm phân vùng, xử lý theo lô và bố trí bộ nhớ hợp lý, nhưng **tối ưu tốc độ không thay thế được việc xác định đúng ngữ nghĩa xung đột**.

## 1. Phân biệt hợp nhất, cập nhật và xung đột

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Update (cập nhật)** | Áp dụng một thay đổi lên một trạng thái xác định | Đổi tiêu đề bài viết |
| **Patch (bản vá)** | Chỉ mô tả các trường hoặc thao tác cần thay đổi | `{ title: "Tiêu đề mới" }` |
| **Merge (hợp nhất)** | Kết hợp các thay đổi từ nhiều nguồn hoặc nhiều phiên bản | Nhận sửa tiêu đề từ A và sửa mô tả từ B |
| **Conflict (xung đột)** | Các thay đổi không thể kết hợp an toàn theo quy tắc hiện tại | Cả A và B sửa cùng tiêu đề thành hai giá trị khác nhau |
| **Reconciliation (đối soát/giải quyết)** | Xác định cách xử lý xung đột hoặc sai khác | Yêu cầu chọn một bản, hoặc áp dụng quy tắc nghiệp vụ |

**Hai cập nhật cùng xảy ra chưa chắc xung đột.** Nếu một người đổi `title` và một người đổi `summary`, hai thay đổi có thể tương thích. Ngược lại, hai thao tác trên các trường khác nhau vẫn có thể xung đột về **bất biến liên trường**: thay đổi `startAt` và `endAt` độc lập có thể làm thời điểm kết thúc sớm hơn thời điểm bắt đầu.

Cũng cần phân biệt:

- **Hợp nhất cấu trúc:** kết hợp trường, mảng, bản ghi theo kiểu biểu diễn.
- **Hợp nhất ngữ nghĩa:** kết hợp theo ý nghĩa nghiệp vụ, quyền sở hữu và bất biến; ví dụ số dư tài khoản không thể giải quyết bằng cách tùy ý chọn số lớn hơn.
- **Phát hiện xung đột:** biết hai nhánh đã thay đổi cùng một phần dữ liệu.
- **Giải quyết xung đột:** chọn hoặc tạo kết quả được phép theo hợp đồng.

Một thuật toán có thể hợp nhất cấu trúc mà không báo lỗi nhưng vẫn đưa ra dữ liệu **sai nghiệp vụ**. Vì vậy, việc có được phép tự động hợp nhất hay không là một phần của hợp đồng.

## 2. Mô hình ba phiên bản: base, local và remote

Trường hợp điển hình của cộng tác và đồng bộ là **three-way merge**:

- **Base:** phiên bản gốc chung mà hai phía bắt đầu chỉnh sửa.
- **Local:** phiên bản mà người dùng hoặc nhánh hiện tại đã chỉnh sửa từ base.
- **Remote:** phiên bản đã được lưu hoặc một nhánh khác đã chỉnh sửa từ cùng base.

```mermaid
flowchart TD
    B["Base (phiên bản chung)"] --> L["Local: thay đổi của A"]
    B --> R["Remote: thay đổi của B"]
    L --> M["Three-way merge"]
    R --> M
    B -. "so sánh thay đổi" .-> M
    M --> D{"Các thay đổi tương thích?"}
    D -->|"Có"| O["Tạo trạng thái hợp nhất"]
    D -->|"Không"| C["Trả xung đột để xử lý"]
```

**Vì sao cần base?** Chỉ nhìn local và remote không biết trường nào vốn có giá trị đó từ trước, trường nào được một phía thay đổi. Base cho phép phân biệt **không thay đổi** với **thay đổi có chủ đích**.

Ví dụ:

| Trường | Base | Local | Remote |
|---|---|---|---|
| `title` | “Giới thiệu” | “Giới thiệu DOP” | “Giới thiệu” |
| `summary` | “Tổng quan” | “Tổng quan” | “Tổng quan mở rộng” |
| `status` | `draft` | `draft` | `review` |

Các thay đổi không va chạm: local sửa `title`, remote sửa `summary` và `status`. Khi mọi bất biến của tài liệu vẫn đúng, bản hợp nhất có thể nhận **ba giá trị mới**.

Nếu cả local và remote cùng sửa `title` từ “Giới thiệu” thành hai chuỗi khác nhau, không nên tự động chọn một phía nếu chưa có chính sách quy định.

## 3. Bảng quyết định cho một trường

Xét giá trị của cùng một trường ở ba phiên bản:

| Quan hệ | Giải thích | Quyết định mặc định |
|---|---|---|
| `local == remote` | Hai phía có cùng giá trị cuối | Nhận giá trị đó |
| `local == base` | Local không thay đổi trường này | Nhận remote |
| `remote == base` | Remote không thay đổi trường này | Nhận local |
| Cả hai khác base **và khác nhau** | Hai phía đã tạo hai giá trị không tương thích | Trả xung đột |

So sánh bằng `==` trong bảng là ký hiệu **bằng nhau theo ngữ nghĩa đã định nghĩa**, không nhất thiết là toán tử JavaScript `==`. Với số, chuỗi hoặc enum có thể dùng một phép so sánh đơn giản; với danh sách, tập hợp, cây hoặc object cần định nghĩa bình đẳng theo mục đích. Ví dụ hai danh sách tag có cùng phần tử nhưng khác thứ tự có được coi là giống nhau không? Điều này phải được quyết định **trước khi** viết bộ giải xung đột.

Điều quan trọng là **không dùng sự tồn tại của trường làm dấu hiệu thay đổi**. Trong bản vá, “không có trường” có thể nghĩa là “giữ nguyên”; còn giá trị `null` hoặc thao tác `remove` có thể mang ý nghĩa xóa thật sự.

## 4. Ví dụ TypeScript: hàm three-way merge tách khỏi I/O

Giả sử ứng dụng quản lý nội dung cần hợp nhất ba bản nháp bài học. Để bài học tập trung vào thuật toán, mô hình dưới đây chỉ có trường văn bản, trạng thái và danh sách tag. **Tag được so sánh theo thứ tự phần tử** trong ví dụ; nếu nghiệp vụ coi tag là tập hợp không thứ tự, cần chuẩn hóa trước.

```ts
type Article = Readonly<{
  title: string;
  summary: string;
  status: "draft" | "review" | "published";
  tags: ReadonlyArray<string>;
}>;

type ArticleField = keyof Article;

type MergeConflict = Readonly<{
  field: ArticleField;
  base: unknown;
  local: unknown;
  remote: unknown;
}>;

type Choice<T> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; conflict: MergeConflict }>;

type MergeResult =
  | Readonly<{ ok: true; value: Article }>
  | Readonly<{ ok: false; conflicts: ReadonlyArray<MergeConflict> }>;

function chooseField<T>(
  field: ArticleField,
  base: T,
  local: T,
  remote: T,
  equal: (left: T, right: T) => boolean = Object.is
): Choice<T> {
  if (equal(local, remote)) return { ok: true, value: local };
  if (equal(local, base)) return { ok: true, value: remote };
  if (equal(remote, base)) return { ok: true, value: local };
  return {
    ok: false,
    conflict: { field, base, local, remote },
  };
}

function sameTags(
  left: ReadonlyArray<string>,
  right: ReadonlyArray<string>
): boolean {
  return left.length === right.length &&
    left.every((tag, index) => tag === right[index]);
}

function mergeArticle(
  base: Article,
  local: Article,
  remote: Article
): MergeResult {
  const title = chooseField(
    "title", base.title, local.title, remote.title
  );
  const summary = chooseField(
    "summary", base.summary, local.summary, remote.summary
  );
  const status = chooseField(
    "status", base.status, local.status, remote.status
  );
  const tags = chooseField(
    "tags", base.tags, local.tags, remote.tags, sameTags
  );

  const conflicts: MergeConflict[] = [];
  if (!title.ok) conflicts.push(title.conflict);
  if (!summary.ok) conflicts.push(summary.conflict);
  if (!status.ok) conflicts.push(status.conflict);
  if (!tags.ok) conflicts.push(tags.conflict);
  if (conflicts.length > 0) return { ok: false, conflicts };

  // Các lựa chọn đã được kiểm chứng thành công ở phía trên.
  if (!title.ok || !summary.ok || !status.ok || !tags.ok) {
    throw new Error("Trạng thái hợp nhất không nhất quán");
  }

  const result: Article = {
    title: title.value,
    summary: summary.value,
    status: status.value,
    tags: [...tags.value],
  };
  return { ok: true, value: result };
}

const base: Article = {
  title: "Giới thiệu",
  summary: "Tổng quan",
  status: "draft",
  tags: ["data", "programming"],
};
const local: Article = {
  ...base,
  title: "Giới thiệu DOP",
};
const remote: Article = {
  ...base,
  summary: "Tổng quan mở rộng",
  status: "review",
};

const merged = mergeArticle(base, local, remote);
if (merged.ok) {
  console.log(merged.value);
  // title: "Giới thiệu DOP"
  // summary: "Tổng quan mở rộng"
  // status: "review"
  // tags: ["data", "programming"]
}

const conflictingRemote: Article = {
  ...remote,
  title: "Nhập môn thiết kế dữ liệu",
};
const rejected = mergeArticle(base, local, conflictingRemote);
if (!rejected.ok) {
  console.log(rejected.conflicts.map((item) => item.field));
  // ["title"]
}
```

Đây là ví dụ **hàm biến đổi thuần theo giá trị đầu vào**: không truy cập database, không lấy đồng hồ hiện tại, không ghi vào base/local/remote và trả xung đột dưới dạng dữ liệu. Nó dễ kiểm thử cho các trường hợp **không thay đổi**, **chỉ một phía đổi**, **hai phía đổi giống nhau**, **hai phía đổi khác nhau**.

Tuy vậy, ví dụ có giới hạn cần hiểu rõ:

- Tất cả đầu vào phải được xác thực theo hợp đồng `Article` trước khi hợp nhất. TypeScript không tự xác thực JSON tại runtime.
- `ReadonlyArray` không bảo đảm đối tượng bất biến tại runtime; cần quyền sở hữu hoặc snapshot ổn định.
- Mọi trường được hợp nhất độc lập. Nếu các trường có bất biến liên quan, kết quả hợp nhất còn cần một bước **validate miền nghiệp vụ**.
- `tags` được xử lý như một giá trị nguyên khối: hai phía cùng sửa danh sách khác nhau sẽ bị báo xung đột, kể cả khi mỗi phía thêm một tag khác nhau.
- Hàm chỉ quyết định **giá trị hợp nhất**, chưa ghi vào cơ sở dữ liệu và chưa chống được một cập nhật khác xảy ra trong lúc ghi.

## 5. Phát hiện xung đột và ghi an toàn là hai công đoạn

Giả sử người dùng tải tài liệu có `version = 12`. Trong lúc họ chỉnh sửa, người khác đã lưu phiên bản 13. Nếu người dùng cũ gửi toàn bộ tài liệu và server ghi đè, thay đổi ở phiên bản 13 có thể bị mất (**lost update**).

Một quy trình thường dùng là **optimistic concurrency control (OCC)**:

1. Khi đọc, trả nội dung và số phiên bản hiện tại.
2. Khi cập nhật, gửi thay đổi kèm phiên bản đã đọc.
3. Chỉ ghi nếu phiên bản trong kho vẫn bằng phiên bản người gửi dự kiến.
4. Nếu phiên bản không khớp, đọc lại dữ liệu mới; dùng base/local/remote để hợp nhất hoặc báo xung đột.
5. Kiểm tra kết quả hợp nhất và **ghi với điều kiện phiên bản mới nhất vẫn chưa thay đổi**. Nếu điều kiện thất bại lần nữa, thực hiện chính sách thử lại có giới hạn hoặc báo người dùng.

Ví dụ giao thức minh họa:

```text
GET /articles/42
  -> { version: 12, value: { ... } }

PUT /articles/42
  If-Match: "12"
  Body: { ...localValue }

  -> Thành công nếu bản hiện tại vẫn là version 12
  -> 412 Precondition Failed nếu ETag/version đã đổi
```

`If-Match` là cơ chế điều kiện HTTP với ETag; ví dụ giả định ETag được hệ thống gắn với phiên bản bản ghi. Hệ thống khác có thể dùng body `expectedVersion` hoặc một cơ chế tương đương. **Không được coi việc đọc version rồi kiểm tra bằng một lệnh đọc riêng là đủ**: phần kiểm tra và ghi phải nguyên tử trong phạm vi lưu trữ.

### Ví dụ cập nhật có điều kiện tại database

```sql
UPDATE articles
SET payload = :validated_payload,
    version = version + 1
WHERE id = :article_id
  AND version = :expected_version;
```

Nếu số dòng cập nhật bằng 0, có thể bản ghi đã bị xóa hoặc phiên bản đã thay đổi; cần xác định trường hợp phù hợp rồi trả kết quả. Câu lệnh trên là **mẫu khái niệm**, cú pháp placeholder và cách lấy số dòng bị ảnh hưởng phụ thuộc thư viện/database.

**Lưu ý:** bản merge thành công từ phiên bản 13 không được ghi vô điều kiện nếu kho đã lên phiên bản 14. Đây là khoảng thời gian dễ phát sinh lỗi *time-of-check/time-of-use*. Hợp nhất phải gắn với lần ghi có điều kiện hoặc transaction có mức cô lập phù hợp.

```mermaid
flowchart TD
    A["Đọc base và version"] --> B["Người dùng tạo local"]
    B --> C["Ghi có điều kiện version"]
    C --> D{"Thành công?"}
    D -->|"Có"| E["Hoàn tất"]
    D -->|"Không"| F["Lấy remote + version mới"]
    F --> G["Three-way merge"]
    G --> H{"Có xung đột?"}
    H -->|"Có"| I["Yêu cầu giải quyết / báo lỗi"]
    H -->|"Không"| J["Validate kết quả"]
    J --> K["Ghi có điều kiện với version mới"]
    K --> D
```

Sơ đồ biểu diễn logic; trong thực tế phải **giới hạn số lần thử lại**, vì dữ liệu có thể thay đổi liên tục.

## 6. Chọn chính sách giải quyết theo ý nghĩa dữ liệu

Không có một chiến lược đúng cho mọi trường. Cần thiết kế **chính sách per field hoặc per operation** và ghi thành hợp đồng.

| Chiến lược | Ví dụ phù hợp | Rủi ro hoặc điều kiện |
|---|---|---|
| **Từ chối khi version lệch** | Dữ liệu cần chính xác và không được tự đoán | Người dùng phải tải lại hoặc giải quyết thủ công |
| **Three-way merge theo trường** | Chỉnh sửa các trường tương đối độc lập | Chưa kiểm tra được bất biến liên trường nếu chỉ so sánh trường |
| **Server wins** | Một trường chỉ server được phép quản lý | Có thể bỏ thay đổi của client nếu dùng sai nơi |
| **Client wins** | Client được chỉ định là nguồn sở hữu trường | Có thể ghi đè dữ liệu mới ngoài ý muốn |
| **Last-write-wins (LWW)** | Dữ liệu mềm có thể chấp nhận mất một cập nhật | Đồng hồ lệch, ghi mất dữ liệu, không phù hợp số dư/kiểm toán |
| **Hợp nhất theo phép toán** | Cộng dồn lượt xem bằng thao tác increment | Cần chống trùng thao tác và xử lý thứ tự |
| **Hợp nhất tập hợp** | Thêm các nhãn độc lập | Cần định nghĩa xóa, trùng, thứ tự và quyền sở hữu |
| **Giải quyết thủ công** | Hai người sửa cùng nội dung có ý nghĩa | Tốn công nhưng tránh tự suy đoán |

**LWW** thường dựa trên dấu thời gian hoặc thứ tự được hệ thống định nghĩa. Không nên tin mốc thời gian từ thiết bị của người dùng như một chứng cứ tuyệt đối về thứ tự nhân quả; đồng hồ có thể lệch hoặc được chỉnh. Một số hệ dùng đồng hồ logic, phiên bản tuần tự hoặc metadata nhân quả để quyết định thứ tự. Dù cách xác định thứ tự đúng về kỹ thuật, LWW vẫn có thể **loại bỏ ý định của một phía**.

### Cập nhật giá trị khác với cập nhật bằng phép toán

Giả sử bộ đếm bắt đầu từ 10, A đọc 10 rồi tăng lên 11; B cũng đọc 10 rồi tăng lên 11. Nếu chỉ hợp nhất hai giá trị cuối bằng quy tắc “giống nhau thì nhận”, kết quả là 11, nhưng **hai sự kiện tăng độc lập** có thể yêu cầu kết quả 12.

Giải pháp không phải là cộng hai số 11. Khi phép toán nghiệp vụ là “tăng một đơn vị”, hãy lưu/áp dụng **thao tác tăng** cùng thông tin chống thực thi trùng:

```ts
type IncrementEvent = Readonly<{
  eventId: string;
  counterId: string;
  delta: number;
}>;

type CounterState = Readonly<{
  counterId: string;
  value: number;
  appliedIds: ReadonlySet<string>;
}>;

function applyIncrement(
  state: CounterState,
  event: IncrementEvent
): CounterState {
  if (event.counterId !== state.counterId || !event.eventId.trim()) {
    throw new Error("Sự kiện không thuộc bộ đếm hoặc thiếu eventId");
  }
  if (!Number.isSafeInteger(event.delta)) {
    throw new Error("delta phải là số nguyên an toàn");
  }
  if (state.appliedIds.has(event.eventId)) return state;

  const next = state.value + event.delta;
  if (!Number.isSafeInteger(next)) {
    throw new Error("Giá trị vượt giới hạn an toàn");
  }
  return {
    counterId: state.counterId,
    value: next,
    appliedIds: new Set([...state.appliedIds, event.eventId]),
  };
}

let counter: CounterState = {
  counterId: "views",
  value: 10,
  appliedIds: new Set<string>(),
};
counter = applyIncrement(counter, {
  eventId: "event-a",
  counterId: "views",
  delta: 1,
});
counter = applyIncrement(counter, {
  eventId: "event-b",
  counterId: "views",
  delta: 1,
});
counter = applyIncrement(counter, {
  eventId: "event-b",
  counterId: "views",
  delta: 1,
});
console.log(counter.value); // 12
```

Ví dụ thể hiện tác dụng của `eventId` và nguyên tắc idempotency khi **xử lý một chuỗi event trên một trạng thái**. Nó **chưa bảo đảm an toàn nếu nhiều tiến trình cùng ghi**; tập ID đã áp dụng và giá trị bộ đếm phải được cập nhật nguyên tử trong kho lưu trữ. Ở tải lớn, giữ tất cả `eventId` trong RAM mãi mãi là không phù hợp; cần chiến lược lưu trữ, thời hạn giữ hoặc khóa duy nhất ở database, tùy chính sách phát lại.

## 7. Xung đột của mảng, bản ghi lồng nhau và dữ liệu bị xóa

### 7.1. Mảng có thể là danh sách hoặc tập hợp

Hai phía thêm hai tag khác nhau vào cùng một tập tag. Nếu tag là **tập hợp** không thứ tự, có thể áp dụng phép hợp nhất dựa trên phần tử, nhưng phải định nghĩa **xóa tag** và xử lý thêm/xóa đồng thời. Ngược lại, với danh sách ưu tiên mà **vị trí quan trọng**, phép union có thể làm sai ý nghĩa. Không dùng một hàm “merge array” chung cho cả hai.

### 7.2. Bản ghi lồng nhau và độ sâu hợp nhất

Giả sử:

```json
{
  "profile": {
    "displayName": "Linh",
    "contact": { "email": "a@example.org", "phone": "0123" }
  }
}
```

Nếu A sửa `displayName` còn B sửa `contact.phone`, merge nông trên trường `profile` sẽ coi cả hai cùng thay đổi một object và có thể báo xung đột. Merge sâu có thể kết hợp được, **nhưng chỉ nếu từng trường con có ngữ nghĩa độc lập**. Một cặp trường như `currency` và `amount` đôi khi phải được xử lý cùng nhau; merge sâu tùy tiện có thể tạo một trạng thái chưa từng được bên nào chấp nhận.

### 7.3. Xóa không giống giá trị rỗng

Trong patch, thiếu trường có thể có nghĩa “không thay đổi”, `null` có thể là một giá trị hợp lệ, còn thao tác `delete` là yêu cầu xóa. Khi đồng bộ phân tán, việc xóa bản ghi cần được biểu diễn rõ ràng, đôi khi bằng **tombstone** (dấu đã xóa), nếu không một bản sao đến muộn có thể vô tình “hồi sinh” dữ liệu cũ. Chính sách xóa còn cần xét thời hạn giữ tombstone và những replica còn chưa đồng bộ.

### 7.4. Bất biến giữa các trường

Một hệ thống lịch có `startAt` và `endAt`. A dời thời gian bắt đầu, B dời thời gian kết thúc. Dù hai trường không trùng, merge có thể tạo `endAt <= startAt`. Vì vậy, quá trình hợp nhất phải có **bước xác thực lại kết quả ở cấp miền nghiệp vụ**, không chỉ so sánh từng trường.

## 8. Phiên bản, thứ tự nhân quả và hệ thống phân tán

Trong hệ thống đơn giản, một số nguyên `version` tăng sau mỗi lần ghi là đủ để **phát hiện đã có cập nhật khác** trên cùng bản ghi. Nhưng trong hệ thống nhiều replica có thể ghi khi mất kết nối, không phải lúc nào cũng có một thứ tự toàn cục ngay lập tức.

Một số khái niệm hữu ích:

- **Sequence/version:** thứ tự do một nguồn sở hữu dữ liệu cấp. Phù hợp với kho ghi tập trung.
- **ETag/If-Match:** ràng buộc cập nhật điều kiện ở giao diện HTTP.
- **Lamport clock:** hỗ trợ sắp xếp tương đối giữa các sự kiện, nhưng thứ tự tổng được chọn không tự cho biết hai thay đổi có độc lập về nhân quả hay không.
- **Vector clock hoặc version vector:** có thể phát hiện những trạng thái đồng thời chưa có quan hệ nhân quả (với metadata và giao thức phù hợp).
- **CRDT (Conflict-free Replicated Data Type):** một số cấu trúc như counter hoặc set được thiết kế để hợp nhất các cập nhật độc lập với tính chất hội tụ; cần hiểu rõ ngữ nghĩa riêng của loại CRDT và chi phí metadata.

CRDT không phải “bộ hợp nhất vạn năng”. Một bộ đếm tăng có thể phù hợp với CRDT, nhưng số dư ngân hàng có ràng buộc không âm, đặt chỗ với sức chứa giới hạn hoặc chuyển trạng thái có điều kiện vẫn cần cơ chế kiểm soát bổ sung. Hệ thống cũng phải quyết định **mức nhất quán** cần đạt: tuyến tính hóa ở thời điểm ghi, nhất quán theo phiên, hay chấp nhận hội tụ cuối cùng.

## 9. Tổ chức luồng xử lý theo DOP

Thiết kế tách dữ liệu khỏi xử lý giúp nhìn rõ từng trách nhiệm:

```mermaid
flowchart LR
    A["Request / Event"] --> B["Parse + validate<br/>hợp đồng"]
    B --> C["Đọc base, remote,<br/>version"]
    C --> D["merge(base, local, remote)<br/>hàm xử lý"]
    D --> E["Kiểm tra bất biến<br/>và phân quyền"]
    E --> F["Conditional write<br/>CAS / transaction"]
    F --> G["Kết quả: saved / conflict"]
```

Ở bước xử lý thuần, ta có thể kiểm thử nhiều tình huống chỉ bằng ba giá trị và kết quả mong đợi. Ở phần điều phối, cần kiểm tra:

1. **Ai được phép sửa trường nào?** Không cho client “hợp nhất” một trường chỉ server được quản lý.
2. **Base có đáng tin không?** Không tin một snapshot do client tự cung cấp làm bằng chứng lịch sử; server cần cơ chế version/history hoặc token được bảo vệ theo giao thức.
3. **Phiên bản ghi có được kiểm tra nguyên tử không?** Merge đúng nhưng ghi không điều kiện vẫn có thể làm mất cập nhật.
4. **Bất biến cuối cùng có còn đúng không?** Thực hiện kiểm tra sau merge, trước khi ghi.
5. **Hệ thống xử lý lỗi thế nào?** Phân biệt xung đột dự kiến với lỗi mạng, timeout, lỗi lập trình và vi phạm quyền.
6. **Có thể phát lại thao tác không?** Các lệnh ghi phát sinh sự kiện, thanh toán hoặc email cần idempotency riêng, không chỉ kiểm tra version của bản ghi.

### Phân biệt xung đột nghiệp vụ với lỗi hạ tầng

Một API có thể trả về kết quả tường minh:

```ts
type SaveOutcome<T> =
  | Readonly<{ kind: "saved"; version: number; value: T }>
  | Readonly<{ kind: "conflict"; currentVersion: number }>
  | Readonly<{ kind: "invalid"; issues: ReadonlyArray<string> }>
  | Readonly<{ kind: "forbidden" }>;
```

Tình trạng mất kết nối, không truy cập được database hoặc timeout cũng cần một hợp đồng xử lý rõ ràng ở lớp I/O. Không nên bắt mọi lỗi thành `kind: "conflict"` vì caller sẽ thử merge lại trong khi nguyên nhân thật là hệ thống đang gặp sự cố.

## 10. Xử lý nhiều thay đổi theo lô và cân nhắc hiệu năng

Merge có thể được áp dụng cho một tài liệu hoặc hàng triệu bản ghi. Khi khối lượng lớn, cách tổ chức dữ liệu và vòng lặp ảnh hưởng đáng kể đến chi phí:

| Mẫu công việc | Phương án có thể thử | Điều phải giữ đúng |
|---|---|---|
| Hợp nhất nhiều bản ghi độc lập | Phân vùng theo ID, xử lý theo lô | Không làm lẫn trạng thái/version giữa các ID |
| Chỉ một vài trường được cập nhật | Patch có schema, phép chiếu trường liên quan | Xác thực bất biến và quyền sửa, kể cả trường không có trong patch |
| Cần biết thay đổi từ phiên bản gốc | Lưu version/diff/change log có kiểm soát | Giữ lịch sử đủ để xác định base |
| Cập nhật số lượng lớn từ event | Deduplicate event ID, dùng accumulator theo khóa | Idempotency và thứ tự phải theo hợp đồng |
| Cùng một phép tính trên mảng số | SoA, chunk, xử lý theo lô | Không nhầm thứ tự phần tử hoặc bỏ qua phần tử lỗi |
| Nhiều tác vụ đọc và ghi component ECS | Phân giai đoạn system theo quyền đọc/ghi | Không tạo data race hoặc ghi đè component ngoài ý muốn |

Ở đây **Data-Oriented Design** giúp xét *locality* và số lần truy cập bộ nhớ. Ví dụ, các trường version, ID và cờ cập nhật có thể được xử lý tuần tự theo batch. Một số phép toán số đều đặn có khả năng vector hóa/**SIMD**. Tuy nhiên, giải quyết conflict trên object lồng nhau hoặc nhiều nhánh logic thường khó vector hóa; đặt dữ liệu vào SoA **không tự động tạo SIMD**. Cần profile và so sánh cả chi phí chuyển đổi, đồng bộ, lưu lịch sử và bộ nhớ tạm.

**Tối ưu sớm nguy hiểm ở bài toán này:** tiết kiệm một lượt duyệt nhưng làm rơi một cập nhật quan trọng sẽ có chi phí lớn hơn nhiều. Trước tiên xác định tính đúng đắn, sau đó đo độ trễ, thông lượng, số lần retry, tỷ lệ conflict và mức dùng bộ nhớ.

## 11. Bộ kiểm thử cần có

Các ca kiểm thử dưới đây trực tiếp phản ánh hợp đồng merge và quy trình ghi:

| Ca kiểm thử | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Không bên nào đổi | Local và remote bằng base | Giữ base |
| Chỉ local đổi | Remote bằng base | Nhận local |
| Chỉ remote đổi | Local bằng base | Nhận remote |
| Hai bên đổi giống nhau | Local bằng remote, khác base | Nhận giá trị chung |
| Hai bên đổi khác nhau | Local và remote khác base và khác nhau | Trả conflict |
| Đổi các trường độc lập | Local sửa title, remote sửa summary | Tự hợp nhất nếu bất biến hợp lệ |
| Bất biến liên trường bị phá | Merge tạo khoảng thời gian không hợp lệ | Từ chối sau validation |
| Xóa và sửa cùng phần tử | Một phía delete, phía kia update | Theo chính sách đã định, không tự hồi sinh |
| Dữ liệu đến trùng | Cùng event ID được xử lý hai lần | Không áp dụng hai lần khi yêu cầu idempotency |
| Ghi cạnh tranh | Version đổi sau khi đọc | CAS thất bại; retry hoặc trả conflict |
| Thứ tự khác nhau | Hai event độc lập đến đảo thứ tự | Kết quả theo hợp đồng, đặc biệt với phép toán giao hoán |

Với hàm thuần, test chỉ cần dựng base/local/remote và so sánh `MergeResult`. Với lớp ghi, cần test tích hợp **hai lời ghi cạnh tranh trên cùng bản ghi** để chắc chắn không có lost update. Hãy thêm test các trường hợp cần giữ thứ tự, dấu xóa, schema khác phiên bản, dữ liệu không hợp lệ và quyền sở hữu trường.

### Ví dụ test tối thiểu cho three-way merge

```ts
const unchanged = mergeArticle(base, base, base);
if (!unchanged.ok || unchanged.value.title !== base.title) {
  throw new Error("Merge không giữ trạng thái nguyên vẹn");
}

const disjoint = mergeArticle(base, local, remote);
if (!disjoint.ok ||
    disjoint.value.title !== "Giới thiệu DOP" ||
    disjoint.value.status !== "review") {
  throw new Error("Merge sai các trường độc lập");
}

const conflict = mergeArticle(base, local, conflictingRemote);
if (conflict.ok ||
    !conflict.conflicts.some((item) => item.field === "title")) {
  throw new Error("Phải báo xung đột title");
}
```

## 12. Quy trình triển khai có thể áp dụng

1. **Viết hợp đồng dữ liệu:** xác định ID, phiên bản, trường có quyền ghi, trường dẫn xuất và bất biến.
2. **Phân loại thao tác:** replace, patch, increment, append, delete; làm rõ ý nghĩa của trường thiếu và `null`.
3. **Chọn nguồn sự thật và cơ chế version:** biết chính xác base đến từ đâu, ai cấp version và kho nào được quyền chốt trạng thái.
4. **Chọn chính sách merge cho từng nhóm trường:** tự động hợp nhất được hay phải trả conflict để người dùng quyết định?
5. **Cài đặt phép biến đổi thuần:** nhận base/local/remote hoặc trạng thái và phép toán; trả giá trị hoặc conflict có cấu trúc.
6. **Kiểm tra lại bất biến, quyền hạn và khả năng tương thích schema:** ngay cả khi merge theo trường không báo conflict.
7. **Ghi bằng thao tác có điều kiện:** CAS, transaction hoặc cơ chế đồng bộ tương đương; xử lý version mismatch đúng cách.
8. **Quan sát vận hành:** đo tỷ lệ conflict, retry, số cập nhật bị từ chối, thời gian merge và các lỗi đồng bộ.
9. **Tối ưu khi có dữ liệu đo:** batching, phân vùng, bố trí bộ nhớ, giảm sao chép; luôn kiểm chứng lại kết quả.

## 13. Bài tập tự kiểm tra

**Tình huống A — Hai người sửa tài liệu.** Base có `title = "A"`, `summary = "B"`. Local sửa title thành "C"; remote sửa summary thành "D". Có nên tạo bản hợp nhất tự động?

> **Gợi ý:** Có thể hợp nhất theo trường thành title = "C" và summary = "D" nếu hai trường độc lập và các bất biến vẫn đúng. Lưu bằng version mới với thao tác ghi có điều kiện.

**Tình huống B — Hai người sửa cùng giá bán.** Base có `price = 100`; local đặt 90, remote đặt 110. Có nên chọn giá cao nhất hoặc LWW?

> **Gợi ý:** Không có quyết định an toàn nếu chưa biết quy tắc giá và nguồn sở hữu. Trả conflict hoặc áp dụng chính sách nghiệp vụ có thẩm quyền. Giá có thể cần phê duyệt và thời điểm hiệu lực.

**Tình huống C — Hai lượt tăng bộ đếm.** Base là 10; hai người cùng bấm “tăng 1” khi ngoại tuyến và đồng bộ trở lại. Nếu thấy hai bản ghi đều là 11, có thể dùng three-way merge trên số để ra 12 không?

> **Gợi ý:** Không. Three-way merge trên giá trị có thể coi hai nhánh bằng nhau và ra 11. Cần biểu diễn hai thao tác tăng riêng biệt, dùng event ID/idempotency và quy tắc tổng hợp phù hợp, hoặc một counter CRDT nếu hệ phân tán yêu cầu.

**Tình huống D — Xóa trong lúc sửa.** A xóa bản ghi, B sửa mô tả từ base cũ và gửi sau. Nếu dùng union theo trường, điều gì có thể xảy ra?

> **Gợi ý:** Bản ghi đã xóa có thể bị hồi sinh ngoài ý muốn. Cần quy tắc xóa, tombstone/version và chính sách delete-vs-update rõ ràng.

## Kết luận

**Hợp nhất dữ liệu và giải quyết xung đột cập nhật** không chỉ là thao tác nối hai object. Đó là quá trình **nhận biết thay đổi từ phiên bản gốc, xác định thay đổi nào tương thích, công bố những xung đột không thể tự xử lý và ghi kết quả bằng cơ chế chống mất cập nhật**. DOP giúp biểu diễn base/local/remote, chính sách và kết quả thành các hợp đồng tường minh; hàm merge có thể thuần, dễ kiểm thử và tách khỏi I/O. DOD hỗ trợ tối ưu đường xử lý theo lô và mẫu truy cập khi cần, nhưng mọi tối ưu phải giữ được ý nghĩa nghiệp vụ, bất biến, quyền ghi và thứ tự cập nhật. Trước khi chọn “bản mới nhất thắng”, hãy xác định **mới nhất theo cơ chế nào, ai có thẩm quyền và thay đổi nào có thể bị mất**.
