# Tương thích đọc dữ liệu cũ và dữ liệu từ phiên bản mới

Một hệ thống dữ liệu hiếm khi đứng yên. Hôm nay bản ghi tiến độ học tập có các trường `learnerId`, `lessonId`, `completed` và `secondsSpent`; ngày mai sản phẩm muốn thêm thời điểm hoạt động cuối, phân biệt trạng thái chưa bắt đầu với đang học, hoặc đổi cách biểu diễn định danh. Trong lúc đó, **cơ sở dữ liệu vẫn chứa bản ghi cũ**, một số tiến trình đã nâng cấp còn một số tiến trình chưa, và những thông điệp trong hàng đợi có thể được xử lý lại sau nhiều ngày.

Vấn đề cốt lõi của **tiến hóa lược đồ** (*schema evolution*) không chỉ là đổi cấu trúc object hay thêm một cột. Nó là duy trì **khả năng đọc và hiểu đúng dữ liệu qua nhiều phiên bản**, bao gồm dữ liệu lịch sử, dữ liệu từ writer mới và các reader ở những thời điểm nâng cấp khác nhau. Một tệp có thể giải mã được về mặt cú pháp nhưng vẫn **sai ngữ nghĩa** nếu đơn vị, giá trị mặc định, quyền truy cập hoặc cách diễn giải enum đã thay đổi.

Trong **Data Oriented Programming (DOP)**, dữ liệu có hợp đồng tường minh, xử lý được tách khỏi biểu diễn vật lý và trạng thái biến đổi được giới hạn. Điều này đặc biệt hữu ích khi nâng cấp lược đồ: ta có thể đọc nhiều phiên bản bên ngoài rồi chuyển chúng thành **một mô hình chuẩn hóa nội bộ** cho các hàm biến đổi. Bố trí AoS, SoA, AoSoA, ECS hay tối ưu cache/SIMD có thể tiếp tục thay đổi mà không ép mọi người tiêu thụ phải hiểu cấu trúc lưu trữ mới.

> **Nguyên tắc:** Tương thích là quan hệ **có hướng** giữa *dữ liệu do ai ghi* và *bộ đọc phiên bản nào*. Phải nói rõ chiều tương thích, các trường hợp mất thông tin và quy tắc xử lý phiên bản chưa biết; không thể chỉ gắn nhãn “backward compatible” rồi mặc định mọi bản ghi cũ và mới đều an toàn.

## 1. Vì sao hệ thống phải đọc nhiều phiên bản cùng lúc?

Xét một dịch vụ tổng hợp tiến độ học tập, gồm API ghi tiến độ, kho lưu bản ghi hiện tại, hàng đợi sự kiện và dashboard đọc dữ liệu.

```text
Thời điểm T0:
  Writer V1  ------> Storage chứa V1 ------> Reader V1

Thời điểm T1 (nâng cấp cuốn chiếu):
  Writer V1  --+                       +--> Reader V1
              +--> Storage V1 + V2 --+
  Writer V2  --+                       +--> Reader V2

Thời điểm T2:
  Writer V2  ------> Storage V1 + V2 --> Reader V2
                     (bản ghi cũ vẫn tồn tại)
```

Ngay cả khi tất cả writer đã chuyển sang V2, **storage không tự đổi nội dung lịch sử**. Nếu có cơ chế replay từ log, backup, file xuất cũ hoặc thiết bị ngoại tuyến, reader mới vẫn có thể gặp V1 sau rất lâu. Ngược lại, trong giai đoạn T1, **reader V1 vẫn có thể gặp dữ liệu do writer mới ghi**, tùy cách định tuyến và giao thức.

Vì vậy cần xác định ít nhất bốn câu hỏi: writer hiện tại tạo định dạng nào, reader hỗ trợ định dạng nào, dữ liệu cũ được giữ bao lâu, và ai quyết định thời điểm được phép bắt đầu ghi định dạng mới.

## 2. Hai chiều tương thích và bảng khả năng đọc

Trong tài liệu về schema, tên gọi có thể được diễn giải theo góc nhìn của reader hoặc writer. Để tránh mơ hồ, bài này dùng **chiều dữ liệu cụ thể**:

| Quan hệ cần bảo đảm | Tên thường gặp | Ví dụ |
|---|---|---|
| **Reader mới đọc dữ liệu do writer cũ tạo** | Tương thích ngược (*backward-reading compatibility*) | Reader V2 đọc được bản ghi lưu từ V1. |
| **Reader cũ đọc dữ liệu do writer mới tạo** | Tương thích xuôi (*forward-reading compatibility*) | Reader V1 vẫn đọc đúng bản ghi do writer V1.1 tạo. |
| **Cả hai chiều** | Tương thích hai chiều hoặc toàn phần (*full compatibility*) | V1 và V1.1 đọc dữ liệu của nhau theo hợp đồng. |
| **Không bảo đảm một chiều nào** | Thay đổi phá vỡ hợp đồng (*breaking change*) | Reader V1 không hiểu V2, Reader V2 chưa có bộ giải mã V1. |

**Không nhầm với chạy được mà mất nghĩa.** Nếu reader cũ bỏ qua một trường mới dùng để hạn chế quyền truy cập, nó có thể parse dữ liệu thành công nhưng áp dụng chính sách truy cập sai. Khả năng parse là điều kiện kỹ thuật; **tương thích ngữ nghĩa** đòi hỏi kết quả nghiệp vụ vẫn hợp lệ.

Một ma trận minh họa để kiểm tra rõ hướng:

| Reader \ Dữ liệu | V1 cơ bản | V1.1 thêm trường tùy chọn | V2 đổi mô hình trạng thái |
|---|---|---|---|
| **Reader V1 chấp nhận trường chưa biết** | Đọc đúng | Có thể đọc đúng phần V1, nếu trường mới không làm đổi nghĩa trường cũ | **Không được giả định**; ví dụ của bài từ chối major version 2. |
| **Reader V1 kiểm tra field chính xác** | Đọc đúng | Có thể từ chối do field dư | Thường từ chối. |
| **Reader V2 hỗ trợ adapter V1 và V2** | Đọc và chuẩn hóa | Đọc và chuẩn hóa | Đọc và chuẩn hóa. |

Ma trận là **một ví dụ về hợp đồng**, không phải quy tắc mặc định của JSON, Avro, Protobuf hay mọi thư viện. Những hệ thống khác nhau có chính sách field chưa biết, giá trị mặc định và cách thương lượng schema khác nhau.

## 3. Phân biệt phiên bản lược đồ với phiên bản triển khai

Ta thường có nhiều loại version đồng thời:

- **Phiên bản ứng dụng:** bản phát hành của dịch vụ đang chạy, ví dụ `2026.12.0`; không nhất thiết trùng định dạng bản ghi.
- **Phiên bản hợp đồng dữ liệu:** cấu trúc và ý nghĩa bản ghi, được nhận diện bằng `schemaVersion`, schema ID hoặc quy ước khác.
- **Phiên bản nội bộ:** layout trong RAM, cách tổ chức bảng, index, cache, cấu trúc ECS hoặc lựa chọn SoA/AoSoA.
- **Phiên bản dữ liệu cụ thể:** revision của một bản ghi để kiểm soát cập nhật đồng thời; không phải phiên bản của định dạng.

**Đừng dùng một số nguyên duy nhất cho cả bốn ý nghĩa.** Một API V2 có thể chạy trên ứng dụng bản 10, ghi wire V1 trong thời kỳ tương thích, trong khi bản ghi cụ thể đang ở revision 43. Chỉ cần đổi layout thành mảng cột để tối ưu cache không nhất thiết phải tăng `schemaVersion` nếu dữ liệu trao đổi quan sát được không đổi.

Phiên bản có thể nằm trong mỗi bản ghi, trong envelope sự kiện, header tệp hoặc metadata của hệ thống lưu trữ. Điều quan trọng là reader **có đủ thông tin đáng tin cậy để chọn decoder**, thay vì đoán chỉ từ sự có mặt của một trường rất dễ trùng tên.

## 4. Ví dụ V1: hợp đồng tiến độ học tập ban đầu

Giả sử phiên bản đầu tiên lưu tiến độ mỗi cặp `(learnerId, lessonId)` như sau:

```json
{
  "schemaVersion": 1,
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "completed": false,
  "secondsSpent": 120
}
```

Đặc tả V1:

| Trường | Kiểu JSON | Bắt buộc? | Ý nghĩa |
|---|---|---|---|
| `schemaVersion` | Số nguyên | Có | Giá trị `1` cho họ định dạng V1. |
| `learnerId` | Chuỗi khác rỗng | Có | Danh tính học viên. |
| `lessonId` | Chuỗi khác rỗng | Có | Danh tính bài học. |
| `completed` | Boolean | Có | Bài đã hoàn thành hay chưa. |
| `secondsSpent` | Số nguyên không âm, chính xác trong miền JS safe integer | Có | Tổng thời gian học tính bằng **giây**. |

Trong ví dụ, `completed: false` chỉ có nghĩa là **chưa xác nhận hoàn thành**, không cho biết học viên *chưa bắt đầu* hay *đang học*. Đây là điểm quan trọng khi nâng cấp sang mô hình trạng thái nhiều mức: không thể suy ra một chi tiết mà V1 chưa từng lưu.

Ngoài kiểu trường, cần quy định bản ghi là **trạng thái hiện tại** hay **một sự kiện lịch sử**. Nếu dùng trạng thái hiện tại, cùng `(learnerId, lessonId)` chỉ nên có một bản ghi logic tại một phiên bản của kho dữ liệu. Nếu dùng sự kiện, một bài có thể tạo nhiều bản ghi; phép đếm `completed` khi ấy có nghĩa khác. Thay schema không được âm thầm đổi đơn vị thống kê.

## 5. Bổ sung trường tùy chọn: V1.1 giữ nguyên hợp đồng nền

Đội sản phẩm muốn bổ sung thời điểm hoạt động gần nhất. Một đường mở rộng mềm là **giữ `schemaVersion: 1`** và thêm trường tùy chọn `lastActivityEpochMs` với quy tắc:

- Giá trị có thể **vắng mặt** nếu bản ghi được tạo trước khi bổ sung trường.
- Nếu có, giá trị là số nguyên không âm, đơn vị **mili giây từ Unix epoch UTC**.
- Với dữ liệu V1 cũ, reader mới biểu diễn giá trị này là **chưa biết**, không tự gán `0` hay thời gian hiện tại.
- Ý nghĩa các trường V1 cũ **không thay đổi**.
- Reader V1 chỉ đọc các trường nó biết **nếu hợp đồng cho phép bỏ qua trường không biết**.

Một bản ghi V1.1:

```json
{
  "schemaVersion": 1,
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "completed": false,
  "secondsSpent": 120,
  "lastActivityEpochMs": 1760000000000
}
```

Đây là ví dụ **tương thích trong cùng họ schema**, không phải tự động một định dạng major V2. Nếu reader V1 sử dụng validator đặt `additionalProperties: false`, việc thêm `lastActivityEpochMs` có thể khiến V1.1 bị từ chối. Vì vậy, chính sách unknown fields phải được kiểm tra từ **mã reader thực tế**, không suy đoán từ việc JSON là định dạng linh hoạt.

### “Vắng mặt”, `null`, `0` và mặc định không đồng nhất

Trường `lastActivityEpochMs` *vắng mặt* có thể có nghĩa là không biết thời điểm; `null` có thể được hợp đồng quy định cũng là không biết; còn `0` là thời điểm Unix epoch, **không phải mặc định vô hại**. Nếu nghiệp vụ phân biệt *chưa ghi nhận* với *người dùng cố ý xóa thông tin*, cần giữ hai trạng thái khác nhau trong mô hình chuẩn hóa thay vì gộp chúng thành `null`.

Một thay đổi tưởng nhỏ như tự coi `completed` vắng mặt là `false` cũng cần thận trọng: trong dữ liệu cũ, vắng mặt có thể là bản ghi lỗi hoặc trạng thái chưa xác minh. **Mặc định phải có nghĩa nghiệp vụ rõ**, không chỉ giúp parser không ném lỗi.

## 6. Khi cần V2: thay đổi có thể mất thông tin

Sau đó sản phẩm muốn phân biệt rõ ba trạng thái:

```ts
type ProgressStatus = "not_started" | "in_progress" | "completed";
```

Một bản ghi V2 dùng `status` thay `completed`:

```json
{
  "schemaVersion": 2,
  "learnerId": "L-01",
  "lessonId": "DOP-01",
  "status": "in_progress",
  "secondsSpent": 120,
  "lastActivityEpochMs": 1760000000000
}
```

Không thể chuyển `completed: false` ở V1 thành chính xác `not_started` hay `in_progress` vì **thông tin đó không có trong V1**. Một phép chuyển sai có thể làm dashboard hiển thị số người đang học không đúng. Tương tự, reader V1 không thể suy ra `completed` từ V2 nếu nó không có adapter hoặc không biết trường `status`.

Ta chọn **major version 2** cho thay đổi phá vỡ này và chấp nhận rằng reader V1 thuần túy sẽ **không đọc được V2**. Để nâng cấp an toàn, cần đưa reader có khả năng hiểu cả V1 và V2 vào hoạt động **trước khi writer bắt đầu phát V2**, hoặc duy trì một dạng giao tiếp V1 riêng cho các consumer chưa nâng cấp.

Nếu một phiên bản cũ vẫn phải tiếp tục hoạt động, một phương án khác là giữ nguyên `completed` trong giai đoạn chuyển tiếp và thêm `status` như trường tùy chọn nhưng **yêu cầu chúng nhất quán** (`completed === (status === "completed")`). Reader cũ hiểu `completed`; reader mới hiểu trạng thái chi tiết. Đây chỉ là một chiến lược tương thích khi thông tin cũ vẫn đúng và quy tắc ưu tiên giữa hai trường được công bố; nó làm tăng chi phí duy trì hai biểu diễn trong giai đoạn chuyển tiếp.

## 7. Mô hình chuẩn hóa giúp logic DOP không phụ thuộc wire version

Thay vì buộc mỗi hàm nghiệp vụ kiểm tra `schemaVersion` và tên trường, có thể xây một **bộ thích nghi ở ranh giới** (*upcaster/adapter*) chuyển mọi phiên bản đã hỗ trợ thành cùng một mô hình nội bộ:

```ts
type ActivityStatus =
  | "not_started"
  | "in_progress"
  | "completed"
  | "unknown_non_completed";

type CanonicalProgress = Readonly<{
  learnerId: string;
  lessonId: string;
  completed: boolean;
  activityStatus: ActivityStatus;
  secondsSpent: number;
  lastActivityEpochMs: number | null;
}>;
```

`unknown_non_completed` là giá trị **có chủ đích**, nghĩa là V1 chỉ xác nhận chưa hoàn thành nhưng **không đủ thông tin** để phân biệt hai trạng thái mới. Nó không được tự cộng vào thống kê `in_progress` hay `not_started`. Nhờ vậy, quá trình chuẩn hóa không tạo dữ liệu giả.

Luồng xử lý khái niệm:

```mermaid
flowchart LR
    A[Dữ liệu V1 lịch sử] --> D[Decoder và adapter V1]
    B[Dữ liệu V1.1] --> D
    C[Dữ liệu V2] --> E[Decoder và adapter V2]
    D --> F[Mô hình CanonicalProgress]
    E --> F
    F --> G[Hàm tính toán, API, batch, analytics]
```

Cần nhớ: **mô hình chuẩn hóa không tự làm dữ liệu thiếu trở nên đầy đủ**. Nếu một thuật toán cần trạng thái ba mức chính xác, nó phải từ chối, xử lý riêng hoặc yêu cầu bổ sung thông tin cho các bản ghi `unknown_non_completed` từ V1. Một mô hình dùng chung chỉ đem lại sự rõ ràng về giới hạn thông tin.

## 8. TypeScript: một decoder đọc V1, V1.1 và V2

Ví dụ sau dùng TypeScript và không phụ thuộc thư viện ngoài. Nó giả định đầu vào đã được JSON parser chuyển thành giá trị JavaScript; **không tin kiểu dữ liệu chỉ vì nó đã parse được**. Các hàm đọc trường kiểm tra kiểu, miền giá trị và version trước khi tạo dữ liệu nội bộ.

```ts
function asRecord(value: unknown): Record<string, unknown> {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new Error("Payload phải là JSON object");
  }
  return value as Record<string, unknown>;
}

function requireId(row: Record<string, unknown>, key: string): string {
  const value = row[key];
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(`${key} phải là chuỗi khác rỗng`);
  }
  return value;
}

function requireSeconds(row: Record<string, unknown>): number {
  const value = row.secondsSpent;
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new Error("secondsSpent phải là số nguyên không âm an toàn");
  }
  return value;
}

function optionalEpochMs(value: unknown): number | null {
  // Hợp đồng bài này coi cả vắng mặt lẫn null là 'chưa biết'.
  if (value === undefined || value === null) return null;
  if (typeof value !== "number" ||
      !Number.isSafeInteger(value) || value < 0) {
    throw new Error("lastActivityEpochMs không hợp lệ");
  }
  return value;
}

const V2_STATUSES = ["not_started", "in_progress", "completed"] as const;

function decodeProgress(input: unknown): CanonicalProgress {
  const row = asRecord(input);
  const learnerId = requireId(row, "learnerId");
  const lessonId = requireId(row, "lessonId");
  const secondsSpent = requireSeconds(row);

  switch (row.schemaVersion) {
    case 1: {
      if (typeof row.completed !== "boolean") {
        throw new Error("V1 yêu cầu completed dạng boolean");
      }
      return {
        learnerId,
        lessonId,
        completed: row.completed,
        activityStatus: row.completed
          ? "completed" : "unknown_non_completed",
        secondsSpent,
        lastActivityEpochMs: optionalEpochMs(row.lastActivityEpochMs)
      };
    }

    case 2: {
      const status = row.status;
      if (typeof status !== "string" ||
          !V2_STATUSES.some(s => s === status)) {
        throw new Error("V2 có status không được hỗ trợ");
      }
      if (!("lastActivityEpochMs" in row)) {
        throw new Error("V2 yêu cầu trường lastActivityEpochMs");
      }

      return {
        learnerId,
        lessonId,
        completed: status === "completed",
        activityStatus: status as typeof V2_STATUSES[number],
        secondsSpent,
        lastActivityEpochMs: optionalEpochMs(row.lastActivityEpochMs)
      };
    }

    default:
      throw new Error(`Không hỗ trợ schemaVersion ${String(row.schemaVersion)}`);
  }
}
```

**Hành vi đã chọn của decoder:** V1 và V1.1 có cùng `schemaVersion: 1`; `lastActivityEpochMs` tùy chọn, null được chấp nhận như chưa biết; V2 yêu cầu trường này **có mặt**, nhưng chấp nhận null theo hợp đồng. Các **trường không biết** khác được bỏ qua trong đoạn minh họa. Chính sách bỏ qua chỉ nên được dùng cho các trường mở rộng không làm thay đổi nghĩa của trường hiện có; dữ liệu untrusted hoặc hợp đồng nghiêm ngặt có thể cần validator hạn chế field, nhật ký unknown field hoặc kho lưu phần mở rộng riêng.

### Kiểm tra ví dụ ba phiên bản

```ts
const oldV1 = {
  schemaVersion: 1, learnerId: "L-01", lessonId: "DOP-01",
  completed: false, secondsSpent: 120
};

const newV11 = {
  schemaVersion: 1, learnerId: "L-01", lessonId: "DOP-01",
  completed: false, secondsSpent: 120,
  lastActivityEpochMs: 1760000000000
};

const majorV2 = {
  schemaVersion: 2, learnerId: "L-01", lessonId: "DOP-01",
  status: "in_progress", secondsSpent: 120,
  lastActivityEpochMs: 1760000000000
};

console.log(decodeProgress(oldV1).activityStatus);
// unknown_non_completed: không đoán V1 false là đang học.

console.log(decodeProgress(newV11).lastActivityEpochMs);
// 1760000000000

console.log(decodeProgress(majorV2).activityStatus);
// in_progress
```

Đoạn mã kiểm tra trường cần thiết cho mô hình minh họa, nhưng chưa phải parser sản xuất hoàn chỉnh: hệ thống thực tế còn phải giới hạn kích thước JSON, xác thực danh tính/độ dài khóa, xác minh quyền người gọi, phân biệt nguồn dữ liệu và xử lý lỗi theo loại. `schemaVersion` hay `learnerId` đến từ payload **không phải bằng chứng xác thực** rằng writer đáng tin cậy.

## 9. Giữ chiều tương thích xuôi: thử đọc bằng reader cũ thật sự

Giả sử reader V1 chỉ lấy các trường cốt lõi và **có chủ đích bỏ qua field chưa biết**:

```ts
function oldReaderV1(input: unknown): {
  learnerId: string;
  completed: boolean;
  secondsSpent: number;
} {
  const row = asRecord(input);
  if (row.schemaVersion !== 1 || typeof row.completed !== "boolean") {
    throw new Error("Không phải dữ liệu V1 được hỗ trợ");
  }
  return {
    learnerId: requireId(row, "learnerId"),
    completed: row.completed,
    secondsSpent: requireSeconds(row)
  };
}

console.log(oldReaderV1(newV11).completed); // false

// oldReaderV1(majorV2) sẽ ném lỗi vì schemaVersion = 2.
```

Việc reader cũ đọc được `newV11` **chỉ đúng với reader có hành vi như trên**. Nếu bản V1 trong môi trường thật yêu cầu một tập field chính xác hoặc không hỗ trợ `lastActivityEpochMs`, kết quả có thể khác. Cần lấy **artifact thực sự của consumer V1** chạy trong bộ kiểm thử tương thích, không tự viết một parser mới rồi khẳng định nó đại diện cho consumer đang triển khai.

Điểm bảo mật cần cân nhắc: một reader cũ bỏ qua trường mới như `visibility: "private"` có thể xuất bản dữ liệu mà writer mới yêu cầu giữ kín. Vì thế, **không phải mọi trường tùy chọn đều được phép thêm mà vẫn coi là tương thích ngữ nghĩa**. Những trường liên quan đến phân quyền, thanh toán, tính an toàn, chính sách dữ liệu hoặc lựa chọn thuật toán có thể yêu cầu tăng major version, chặn writer cũ hoặc thay đổi thứ tự triển khai.

## 10. Những thay đổi thường tương thích và những thay đổi dễ phá vỡ

| Thay đổi | Khả năng tương thích | Lý do / điều kiện |
|---|---|---|
| Thêm trường **tùy chọn**, có ý nghĩa độc lập | Thường dễ hỗ trợ reader mới đọc dữ liệu cũ | Reader mới có quy tắc cho dữ liệu vắng mặt. |
| Thêm trường tùy chọn cho reader cũ | **Có điều kiện** | Reader cũ phải cho phép unknown fields; field mới không được đổi nghĩa bản ghi cũ. |
| Thêm trường **bắt buộc** | Dễ phá chiều đọc dữ liệu cũ | Bản ghi V1 không có trường đó; không thể tạo giá trị thật từ hư không. |
| Đổi tên `completed` thành `status` và bỏ trường cũ | Thường breaking | Reader cũ tìm `completed` sẽ lỗi; reader mới cần adapter. |
| Đổi `secondsSpent` từ giây sang mili giây | Breaking về **ngữ nghĩa** | Parser vẫn thấy number, nhưng kết quả sai gấp 1.000 lần. |
| Đổi `u32` thành `u64` trong binary fixed layout | Breaking về **offset/độ rộng** | Reader cũ có thể đọc nhầm các byte sau trường. |
| Thêm một giá trị enum | Có điều kiện, thường nguy hiểm | Reader cũ có thể không xử lý trường hợp mới hoặc tự áp sai default. |
| Nới phạm vi/độ dài trường | Có điều kiện | Reader cũ có thể có giới hạn nhỏ hơn hoặc kiểu không biểu diễn được. |
| Đổi ID từ số sang chuỗi | Thường breaking | Khác kiểu wire và có thể khác quy tắc so sánh, leading zeros. |
| Thay đổi thứ tự các field JSON | Thường không ảnh hưởng nếu reader đọc theo tên | Không áp dụng cho binary positional hoặc parser phụ thuộc thứ tự bất thường. |
| Thêm index, đổi AoS thành SoA trong RAM | Không nhất thiết đổi wire schema | Chỉ là thay đổi cách bố trí nội bộ nếu đầu ra giữ nguyên. |

**Lưu ý về lược đồ có định dạng cụ thể:** khả năng tương thích phụ thuộc quy tắc serializer. Protobuf dùng field number và wire type, Avro có cơ chế writer schema/reader schema resolution, còn JSON Schema có thể chặn hoặc cho phép additional properties. Không nên áp dụng máy móc một bảng “luôn tương thích” cho tất cả công nghệ.

## 11. Unknown fields và unknown enum: chấp nhận hay từ chối?

Một reader thường có ba chiến lược khi gặp trường chưa biết:

1. **Từ chối:** phù hợp khi yêu cầu hợp đồng nghiêm ngặt hoặc field mới có thể ảnh hưởng an toàn. Đổi lại, nâng cấp cuốn chiếu cần phối hợp chặt hơn.
2. **Bỏ qua có chủ đích:** có thể hỗ trợ mở rộng tùy chọn khi field mới không làm đổi nghĩa phần cũ. Cần quan sát số lượng trường chưa biết để phát hiện schema drift.
3. **Giữ nguyên phần mở rộng:** phù hợp nếu dịch vụ đóng vai trò trung gian **đọc rồi ghi lại** mà không được làm mất dữ liệu mới. Cần giới hạn kích thước, kiểm soát trường được phép và tránh tự phát tán dữ liệu nhạy cảm.

**Bỏ qua khi đọc khác với bỏ qua khi ghi lại.** Một dịch vụ trung gian V1 có thể đọc V1.1, sửa `secondsSpent`, rồi serialize lại chỉ các field V1. Lúc đó `lastActivityEpochMs` biến mất: reader V1 không báo lỗi nhưng dữ liệu mới đã bị mất qua vòng **read–modify–write**. Nếu cần round-trip giữ unknown fields, phải có cơ chế bảo toàn dữ liệu mở rộng hoặc cấm reader cũ viết lại bản ghi mới.

Với enum, một trường hợp chưa biết không phải lúc nào có thể chuyển thành `"other"` mà vẫn đúng nghĩa. Nếu trạng thái mới là `"blocked"` hoặc `"revoked"`, tự coi là `"in_progress"` có thể sai nghiêm trọng. Có thể dùng `Unknown(rawValue)` ở mô hình nội bộ, từ chối tác vụ không thể xử lý hoặc yêu cầu nâng cấp consumer trước khi writer phát enum mới. **Không bao giờ tự coi unknown enum là trạng thái an toàn nhất nếu hợp đồng chưa chỉ rõ.**

## 12. Dữ liệu thiếu: upcast không phải luôn khôi phục được lịch sử

Nâng V1 boolean lên V2 ba trạng thái cho thấy giới hạn của upcasting:

```text
V1 completed = true  ------> V2 status = completed

V1 completed = false ------> ?
                           ├── not_started  (không thể suy ra)
                           └── in_progress  (không thể suy ra)

Mô hình chuẩn: unknown_non_completed
```

Nếu có một nguồn lịch sử khác ghi thời điểm bắt đầu học, có thể **enrich** V1 bằng dữ liệu ấy, nhưng đó là một quy trình **di trú dữ liệu** có nguồn chứng cứ, kiểm thử và quy tắc xử lý xung đột. Nó không phải tác dụng tự động của việc đổi kiểu từ boolean sang enum.

Ba lựa chọn điển hình khi thiếu thông tin là:

- **Giữ “unknown” tường minh:** phù hợp khi cần trung thực với dữ liệu nguồn; dashboard có thể hiện một nhóm “không đủ thông tin”.
- **Suy diễn có chính sách:** chỉ dùng khi nghiệp vụ chấp nhận quy tắc, ví dụ từ thông tin đã xác minh; phải ghi lại provenance và hạn chế ảnh hưởng phân tích.
- **Không thực hiện tác vụ cần độ chi tiết mới:** một báo cáo chỉ tính tổng hoàn thành có thể vẫn chạy, nhưng mô hình dự đoán cần biết chưa bắt đầu hay đang học phải yêu cầu dữ liệu đầy đủ.

Một thay đổi lược đồ thành công **không đồng nghĩa mọi bản ghi lịch sử được làm giàu thành công**. Việc giữ các trường `null`, `unknown` hoặc thông tin nguồn đôi khi là yêu cầu chất lượng dữ liệu, không phải điểm yếu của parser.

## 13. Nâng cấp cuốn chiếu: mở rộng → di trú → thu hẹp

Một chiến lược phổ biến là **expand–migrate–contract**, giúp hệ thống đọc/ghi nhiều phiên bản mà không dừng toàn bộ dịch vụ cùng lúc.

```mermaid
flowchart LR
    A[1. Expand: readers hỗ trợ V1 và V2] --> B[2. Migrate: backfill dữ liệu cũ]
    B --> C[3. Switch: writers bắt đầu phát V2]
    C --> D[4. Observe: theo dõi lỗi và consumer cũ]
    D --> E[5. Contract: bỏ đường V1 khi thật sự an toàn]
```

Với thay đổi phá vỡ từ `completed` sang `status`, một kế hoạch cụ thể:

1. **Chốt schema và kiểm thử:** công bố hợp đồng V2, adapter đọc V1, quy tắc `unknown_non_completed` và các trường hợp không thể suy diễn.
2. **Nâng cấp reader trước:** deploy decoder hỗ trợ cả V1 và V2 đến API, worker, batch job, dashboard, pipeline xuất dữ liệu và công cụ hỗ trợ vận hành có liên quan.
3. **Mở rộng lưu trữ nếu cần:** thêm cột `status` ở trạng thái cho phép thiếu hoặc tạo nơi lưu V2, chưa xóa ngay cột `completed`.
4. **Backfill có kiểm soát:** di trú dữ liệu lịch sử theo chính sách đã thống nhất; đánh dấu trường hợp không đủ thông tin, tránh gán bừa trạng thái.
5. **Chuyển writer sang V2:** khi tất cả consumer được kiểm soát đã chứng minh đọc được V2 hoặc được cách ly khỏi V2, mới phát payload mới. Có thể bật dần theo phân vùng/nhóm người dùng.
6. **Theo dõi thực tế:** đếm dữ liệu theo `schemaVersion`, decoder error, unknown fields, consumer lag, retry, dead-letter queue và sự khác biệt giữa hai đường xử lý.
7. **Thu hẹp:** chỉ bỏ decoder V1/cột cũ sau khi đã xử lý dữ liệu lịch sử, backup, message tồn đọng, thiết bị ngoại tuyến và khả năng rollback theo chính sách lưu trữ.

**Thứ tự là quan trọng:** nếu writer phát V2 trước khi reader cũ được nâng cấp, reader cũ có thể không xử lý được và tạo hàng đợi lỗi. Nếu xóa hỗ trợ V1 trước khi dữ liệu cũ hết vòng đời, hệ thống sẽ mất khả năng replay/backfill. Một triển khai “đã đổi tất cả service đang chạy” chưa chắc đã an toàn với **dữ liệu đang nằm trên đĩa và log**.

### Dual-write và dual-read không tự động an toàn

Trong giai đoạn chuyển tiếp, hệ thống có thể ghi cả `completed` lẫn `status`. Tuy nhiên, hai giá trị có thể bất nhất nếu một code path chỉ cập nhật một trường, hoặc hai luồng ghi dữ liệu khác nhau vào hai nơi lưu. Nếu dùng dual-write, cần một nguồn sự thật, kiểm tra bất biến và cơ chế cập nhật có tính nguyên tử/đồng bộ phù hợp.

Tương tự, **shadow read** (đọc theo cả đường cũ và mới rồi so kết quả) có thể giúp phát hiện sai khác trước khi cắt chuyển, nhưng không nên làm hai đường ghi ra trạng thái dùng chung nếu chưa quy định tác dụng phụ. DOP gợi ý giữ phép chuyển đổi thuần và so sánh trên snapshot ổn định trước khi thực hiện bước công bố.

## 14. Dữ liệu sự kiện, snapshot và replay có yêu cầu riêng

Với **event sourcing** hoặc log theo lô, mỗi sự kiện có thể được lưu rất lâu. Khi replay, một reader mới phải biết decode những sự kiện đã được ghi bằng schema cũ, hoặc phải có quá trình migration có thể lặp lại để chuyển chúng sang format mới.

Ví dụ một event V1 `LessonCompleted` chỉ chứa `(learnerId, lessonId)`, còn event V2 bổ sung `completedAtEpochMs`. Nếu V1 chưa ghi thời điểm hoàn thành, **không nên dùng thời gian replay** như `completedAt` mà không chỉ rõ đó là dữ liệu suy diễn. Độ trễ giữa thời điểm xảy ra sự kiện và thời điểm replay có thể rất lớn.

Cũng phải tách:

- **Event schema version:** nội dung và ngữ nghĩa của sự kiện.
- **Aggregate state version:** phiên bản logic của trạng thái sau khi áp dụng sự kiện.
- **Snapshot storage version:** cách materialize trạng thái để khôi phục nhanh.
- **Consumer checkpoint:** vị trí đã đọc trong log, để retry không làm đếm hai lần.

Một event đã parse đúng vẫn có thể bị áp dụng lặp khi retry; việc triển khai cần **idempotency**, trình tự sự kiện và cách giải quyết xung đột. Schema evolution **không tự bảo đảm exactly-once processing**. Nếu đưa một pipeline qua nhiều phiên bản, nên kiểm thử replay từ checkpoint cũ đến trạng thái mới và so sánh bất biến nghiệp vụ, không chỉ kiểm tra parser không ném exception.

## 15. Hợp đồng nhị phân và columnar: thay đổi layout phải có quy tắc

Ví dụ trên dùng JSON, nơi field có tên và nhiều reader có thể bỏ qua field dư. Với định dạng **nhị phân theo vị trí**, thay đổi độ rộng một trường có thể dịch toàn bộ offset trường sau. Nếu V1 có `u32 secondsSpent` và writer V2 đổi sang `u64` ở cùng vị trí, reader V1 có thể đọc nhầm bốn byte đầu của trường mới rồi hiểu sai trường kế tiếp.

Với giao thức nhị phân, cần xác định **endianness, width, signedness, length/framing, version và quy tắc unknown fields**. Định dạng tagged/length-delimited có thể giúp một số kiểu mở rộng; định dạng fixed-size 28 byte không tự nhiên chấp nhận bản ghi 36 byte nếu old reader yêu cầu chính xác 28 byte. **Tên kiểu dữ liệu trong mã nguồn không phải hợp đồng byte trên wire.**

Ở tầng lưu trữ nội bộ, ta có thể chuyển:

```text
AoS: [{ learnerId, lessonId, secondsSpent, ... }, ...]

SoA: learnerId[] | lessonId[] | secondsSpent[] | ...

AoSoA: block 0 { learnerId[B], secondsSpent[B], ... }
       block 1 { learnerId[B], secondsSpent[B], ... }
```

Nếu decoder/encoder giữ được hợp đồng logic, sự thay đổi AoS→SoA có thể **không thay đổi schema trao đổi**. Nhưng khi duyệt cột để tạo payload, phải bảo toàn ánh xạ `index/lane → cùng entity`, độ dài hợp lệ và quy tắc null/missing. Lỗi ghép sai cột có thể tạo payload hoàn toàn hợp lệ về JSON hay binary nhưng chứa dữ liệu của hai học viên khác nhau.

## 16. Các dạng tương thích khác ngoài cấu trúc trường

Schema evolution không chỉ là danh sách field. Những yếu tố sau cũng là hợp đồng:

| Yếu tố | Ví dụ thay đổi âm thầm | Hậu quả |
|---|---|---|
| **Đơn vị** | `secondsSpent` từ giây sang mili giây | Số lượng lớn sai hệ số 1.000 dù kiểu vẫn là number. |
| **Miền số** | Cho phép `secondsSpent` vượt JS safe integer | Có thể mất độ chính xác khi đi qua JSON/JavaScript. |
| **Ý nghĩa null** | `null` từ “chưa biết” thành “đã xóa” | Reader cũ áp dụng luật nghiệp vụ sai. |
| **Giá trị enum** | Thêm `suspended` cho trường trạng thái | Consumer cũ có thể coi thành trạng thái mặc định không an toàn. |
| **Định danh** | Đổi từ ID cục bộ sang ID toàn cục | Join/index và kiểm tra quyền có thể sai. |
| **Quyền truy cập** | Thêm trường quyết định dữ liệu có riêng tư hay không | Reader cũ bỏ qua field và vô tình công bố dữ liệu. |
| **Thứ tự bản ghi** | API từng trả bản ghi theo thời gian, giờ trả tùy ý | Consumer lấy “bản ghi mới nhất” từ phần tử đầu sẽ sai. |
| **Tính nhất quán** | Snapshot trước đây cùng thời điểm, nay ghép từ nhiều nguồn | Các tổng và field có thể không đại diện một trạng thái logic. |
| **Giá trị mặc định** | `completed` thiếu được hiểu là `false` | Che giấu dữ liệu lỗi hoặc đánh mất trạng thái “không biết”. |
| **Quy tắc làm tròn** | Số thực được lưu từ f64 xuống f32 | Mất độ chính xác, ảnh hưởng kiểm tra bằng nhau/aggregation. |

Trong DOP, hợp đồng này nên được diễn đạt **càng tường minh càng tốt** trước khi xây các phép biến đổi. Nếu một thay đổi làm khác ý nghĩa của dữ liệu, không thể gọi nó là tương thích chỉ vì chương trình vẫn deserialize thành công.

## 17. Kiểm thử ma trận tương thích và khả năng rollback

Chỉ thử `decode(encode(value))` bằng cùng phiên bản là chưa đủ: writer và reader có thể cùng mắc một lỗi quy tắc mà round-trip vẫn thành công. Cần các **golden fixtures** từ từng phiên bản và một ma trận kiểm thử có hướng.

| Fixture hoặc tình huống | Reader V1 (cũ) | Reader V2 (mới) | Điều bắt buộc xác nhận |
|---|---|---|---|
| V1 cơ bản `completed=false` | Đọc đúng | Đọc, `activityStatus=unknown_non_completed` | Không suy diễn `in_progress`. |
| V1.1 có `lastActivityEpochMs` | Đọc nếu old reader cho phép unknown field | Đọc, giữ timestamp | Dữ liệu thêm không đổi nghĩa field V1. |
| V2 `status=in_progress` | Từ chối theo hợp đồng minh họa | Đọc đúng | Không cho reader cũ âm thầm hiểu nhầm. |
| V2 `status=completed` | Từ chối | Đọc, `completed=true` | Hai biểu diễn chuẩn nhất quán. |
| V2 có `status` chưa biết | Từ chối | Từ chối hoặc xử lý riêng theo hợp đồng | Không biến unknown thành hoàn thành. |
| V1 thiếu `completed` | Từ chối | Từ chối | Không tự đặt mặc định giả. |
| V2 thiếu `lastActivityEpochMs` | Từ chối | Từ chối theo hợp đồng V2 của bài | Phân biệt missing với null được cho phép. |
| `secondsSpent=-1`, `NaN` hoặc chuỗi số | Từ chối | Từ chối | Không ép kiểu âm thầm. |
| `schemaVersion=99` | Từ chối | Từ chối và có quan sát lỗi | Không cố parse một format chưa biết. |
| Bản ghi V1 tồn tại từ trước | Đọc đúng | Đọc đúng sau khi nâng cấp writer | Reader mới không bỏ hỗ trợ dữ liệu lịch sử quá sớm. |

Phải kiểm thử bằng **reader V1 thật** hoặc một bản build được đóng gói từ phiên bản cũ. Mỗi thay đổi lược đồ quan trọng nên có golden vectors/fixtures cố định, kiểm thử writer mới ↔ reader cũ khi có yêu cầu, reader mới ↔ writer cũ và kiểm thử tích hợp dữ liệu lưu trữ đang tồn tại.

### Rollback không chỉ là hạ phiên bản ứng dụng

Nếu writer V2 đã ghi dữ liệu không đọc được bởi reader V1, việc quay lại binary ứng dụng V1 có thể làm toàn bộ dữ liệu mới trở nên không truy cập được. Một kế hoạch rollback phải nói rõ: có cần dừng ghi V2 không, có đường chuyển V2 thành V1 không, dữ liệu mới nào không thể biểu diễn trong V1, và consumer cũ sẽ đọc kho đang chứa hỗn hợp phiên bản bằng cách nào.

Để rollback an toàn, nhiều hệ thống duy trì **giai đoạn dual-format hoặc compatibility window**, cho phép phần mềm cũ chạy mà không đọc V2 hoặc đảm bảo một reader chung luôn sẵn sàng. Nếu V2 chứa thông tin mà V1 không có chỗ lưu, quá trình downgrade có thể **mất dữ liệu**; phải đánh giá và công bố trước, không che giấu bằng một phép cast.

## 18. Quan sát vận hành, bảo mật và giới hạn bộ nhớ

Khi reader phải phục vụ nhiều schema, ngoài tính đúng còn có chi phí vận hành và an ninh:

- **Theo dõi tỷ lệ bản ghi theo phiên bản:** bao nhiêu V1, V1.1, V2 trong storage, hàng đợi và API theo từng nguồn; đừng đoán từ phiên bản service đang chạy.
- **Theo dõi decoder errors:** version chưa biết, enum lạ, thiếu field, sai kiểu, schema drift và lỗi phân quyền; phân nhóm lỗi thay vì gộp thành “JSON error”.
- **Giới hạn kích thước payload và nesting:** đầu vào không đáng tin có thể gây cấp phát lớn hoặc xử lý đệ quy sâu; một decoder hỗ trợ nhiều version không có nghĩa phải nhận mọi object tùy ý.
- **Kiểm soát extension fields:** giữ unknown fields có thể giữ cả dữ liệu nhạy cảm hoặc làm tăng bộ nhớ; cần quota, danh sách cho phép hoặc lưu trữ có kiểm soát.
- **Giới hạn phiên bản hỗ trợ:** mỗi adapter cũ có chi phí bảo trì, kiểm thử và bảo mật; kế hoạch ngừng hỗ trợ phải đi kèm kiểm kê dữ liệu tồn lưu và consumer.
- **Duy trì nguồn sự thật:** khi dual-write hai field, quan sát sự bất đồng và tự động ngăn công bố khi bất biến bị phá vỡ.

Ở đường nóng xử lý batch, chuyển mỗi bản ghi V1 thành nhiều object tạm rồi mới tổng hợp có thể tạo áp lực GC. Một hướng tối ưu là **decode theo block**, kiểm tra hợp đồng ở ranh giới, rồi ghi vào bộ đệm cột SoA hoặc accumulator cục bộ trước khi xuất kết quả. Tuy nhiên, **đừng tối ưu bằng cách bỏ xác thực schema**. Chi phí của phép kiểm tra cần được đo cùng lưu lượng I/O, cấp phát, cache miss và kết quả nghiệp vụ.

Với số liệu về tương thích, phải chú ý **mẫu thống kê**: reader V2 có thể xử lý V1 nhiều hơn V2 do dữ liệu lịch sử; tỷ lệ lỗi thấp trên dữ liệu mới chưa chứng minh có thể xóa decoder V1. Nên thử replay/khôi phục từ snapshot cũ trên dữ liệu đại diện trước khi thu hẹp hợp đồng.

## 19. Checklist thiết kế và triển khai một thay đổi schema

1. **Xác định dữ liệu logic và đơn vị:** phiên bản cũ đang biểu diễn trạng thái/sự kiện gì, kiểu, null, miền, enum, quyền truy cập và mốc thời gian ra sao?
2. **Liệt kê writer và reader:** service, job, consumer, client offline, backup, replay và công cụ tích hợp nào đang đọc dữ liệu?
3. **Phân loại thay đổi:** thêm field tùy chọn, đổi kiểu, đổi tên, đổi đơn vị, mở enum, đổi chính sách security hay thay wire layout?
4. **Viết ma trận có hướng:** reader cũ đọc writer mới được không, reader mới đọc dữ liệu cũ được không, điều kiện cụ thể là gì?
5. **Định nghĩa missing/null/unknown:** dữ liệu lịch sử không có field mới sẽ được biểu diễn thế nào, có nguy cơ suy diễn sai không?
6. **Tạo adapter chuẩn hóa:** hỗ trợ đúng những version được công bố, từ chối version không biết và giữ thông tin thiếu bằng trạng thái tường minh.
7. **Định nghĩa quy tắc unknown fields:** bỏ qua, từ chối hay bảo toàn; có ảnh hưởng bảo mật hoặc mất dữ liệu khi đọc–ghi lại không?
8. **Nâng reader trước writer khi breaking:** xây kế hoạch triển khai cuốn chiếu, chuyển tiếp và tiêu chí cho phép writer phát version mới.
9. **Chuẩn bị dữ liệu lịch sử:** migration, backfill, replay, chính sách retry/idempotency, retention và kiểm kê snapshot/backup.
10. **Kiểm thử nhiều phiên bản:** golden fixtures, old reader thật, edge cases, dữ liệu sai, giao thức nhị phân và hành vi rollback.
11. **Theo dõi và thu hẹp:** dùng metrics về dữ liệu và consumer cũ, không chỉ dựa vào tỷ lệ service đã nâng cấp; chỉ xóa đường V1 khi an toàn.
12. **Đo hiệu năng đúng tầng:** phân biệt overhead decoder, chuyển layout, cấp phát/GC, cache/SIMD và thời gian truy xuất/storage đầu cuối.

## 20. Bài tập vận dụng

Một nền tảng học tập lưu hàng triệu bản ghi tiến độ V1 và đang phát triển dashboard V2. V1 có `completed: boolean`; V2 muốn `status: not_started | in_progress | completed`, thêm `lastActivityEpochMs` và cung cấp thống kê theo trạng thái.

1. **Vẽ ma trận tương thích:** Reader V1 và V2 có thể đọc dữ liệu V1, V1.1, V2 ở điều kiện nào? Điều gì thay đổi nếu reader V1 từ chối mọi unknown field?
2. **Chọn chính sách với V1:** khi `completed=false`, bạn có thể kết luận người học đang học không? Hãy đề xuất mô hình chuẩn hóa không tạo thông tin giả và một dashboard hiển thị số liệu minh bạch.
3. **Kiểm tra dữ liệu mới:** writer V2 gửi `status=blocked`, `secondsSpent="120"`, `lastActivityEpochMs` không có trong payload. Decoder của bài phải làm gì với từng trường hợp? Khi nào nên nâng schema để cho phép giá trị mới?
4. **Thiết kế quá trình nâng cấp:** đề xuất thứ tự triển khai reader, cập nhật DB, backfill, writer V2, giám sát, thu hồi schema V1. Nêu rõ điều kiện cho phép bước sau bắt đầu.
5. **Chống mất thông tin:** một service V1 đọc payload V1.1 có field `lastActivityEpochMs`, sửa `secondsSpent` rồi ghi lại. Làm sao tránh trường thời gian biến mất khi serializer V1 chỉ biết các field cũ?
6. **Kiểm thử rollback:** writer V2 đã ghi vào kho chung, nhưng phải quay lại reader V1. Nêu những phương án còn an toàn và những thông tin có thể không chuyển ngược về V1 được.
7. **Hợp đồng nhị phân:** nếu file V1 lưu `u32 secondsSpent` ở offset cố định, V2 nâng thành `u64`, vì sao không thể chỉ đổi kiểu ở code và coi như tương thích? Cần version, framing và golden vectors thế nào?
8. **Tối ưu DOP:** nếu adapter V1/V2 chuẩn hóa hàng triệu bản ghi rồi tính tổng theo khóa học, hãy so sánh chuyển toàn bộ sang object AoS với giải mã trực tiếp thành các cột SoA hoặc accumulator theo batch. Những phép đo cache, GC và tính đúng nào quan trọng?

**Ghi nhớ:** **Tương thích ngược** là reader mới hiểu dữ liệu cũ; **tương thích xuôi** là reader cũ hiểu dữ liệu mới, và điều này chỉ đúng theo hợp đồng được kiểm tra cụ thể. Khi tiến hóa lược đồ trong DOP, hãy tách reader/adapters khỏi logic nghiệp vụ, giữ dữ liệu thiếu hoặc unknown một cách trung thực, bảo vệ ngữ nghĩa và phân quyền, nâng cấp reader trước khi phát breaking schema, rồi kiểm thử cả lịch sử, rollback và tác vụ xử lý theo lô. Tối ưu bố trí AoS/SoA/AoSoA, ECS hay SIMD có thể thực hiện độc lập nếu hợp đồng dữ liệu trao đổi không đổi.
