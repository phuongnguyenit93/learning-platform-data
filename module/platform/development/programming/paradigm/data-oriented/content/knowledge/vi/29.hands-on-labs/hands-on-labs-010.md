# Lab: Di trú lược đồ dữ liệu qua hai phiên bản và kiểm tra tương thích

Một ứng dụng quản lý khóa học đang lưu các bản ghi `Course` theo lược đồ **V1**. Một phiên bản mới cần hỗ trợ tên trường rõ hơn, trạng thái nhiều giá trị và ngôn ngữ nội dung. Nếu chỉ đổi tên `name` thành `title` trong dữ liệu rồi triển khai mã V2, các instance V1 chưa được cập nhật có thể không đọc được bản ghi. Nếu phiên bản cũ vẫn ghi vào storage trong lúc job backfill chạy, nó còn có thể **xóa những trường mới** khi ghi đè toàn bộ row. Và nếu V2 giới thiệu trạng thái `ARCHIVED`, giá trị ấy không thể được dịch ngược một cách đầy đủ sang boolean `active` của V1.

Đây là bài thực hành thuộc chương **Bài thực hành** trong module **DATA_ORIENTED_PROGRAMMING**. Tư duy lập trình lấy dữ liệu làm trung tâm giúp biểu diễn **hợp đồng rõ ràng**, giảm mutation khó kiểm soát và tách mô hình dữ liệu khỏi xử lý; các kỹ thuật lưu trữ, locality, ECS, batch hay SIMD chỉ có ý nghĩa khi **dữ liệu đúng và các phiên bản ứng dụng giao tiếp được với nhau**. Trong lab này, ta giữ **ID logic ổn định** và chủ động thiết kế khả năng tương thích của **reader, writer, persistence và phép chuyển đổi**, thay vì tin rằng việc thêm trường là tự động an toàn.

Bạn sẽ xây một chương trình **Java 17, không cần thư viện ngoài** để mô phỏng:

1. **Schema V1** có `courseId`, `name`, `active`.
2. **Schema V2** có `courseId`, `title`, `status`, `locale` và `schemaVersion`.
3. Reader V1 đọc legacy fields và bỏ qua trường mở rộng, **theo hợp đồng đã định nghĩa trước**.
4. Reader V2 đọc cả dữ liệu V1 lẫn V2, kiểm tra alias xung đột, giữ trường mở rộng.
5. Writer V2 có **chế độ tương thích** ghi song song legacy aliases và trường V2, nhưng **chặn trạng thái không biểu diễn được ở V1**.
6. Một writer V2-only có thể sử dụng trạng thái mới, nhưng **không tương thích với reader V1**.
7. Một backfill theo bản ghi dùng **compare-and-set (CAS)** và revision để tránh ghi đè cập nhật concurrent, có thể chạy lại mà không sinh bản ghi trùng.
8. Bộ kiểm thử bao phủ round-trip, backward/forward compatibility, duplicate keys, missing fields, trạng thái không biết, enum expansion, mixed aliases, idempotency, conflict và rollback.

Các ví dụ **không thực hiện một triển khai production thật**. Mục đích là hiểu cấu trúc vấn đề, thao tác trong một mô hình nhỏ có kiểm chứng, rồi biết cần bổ sung transaction, CDC, idempotency và quan sát hệ thống như thế nào khi triển khai trên database thực.

---

## 1. Kết quả học tập cần đạt

Sau bài này, người học có thể:

1. Mô tả schema V1/V2 cùng **ý nghĩa dữ liệu**, không chỉ tên trường.
2. Phân biệt **schema version**, **entity ID** và **revision/commit version**.
3. Giải thích **backward compatibility**, **forward compatibility**, **full compatibility**, và tính tương thích của **writer**.
4. Lập một **ma trận writer × reader** cho giai đoạn rolling deployment.
5. Xác định phép chuyển đổi nào là **lossless**, phép nào có thể **lossy** hoặc không thực hiện được.
6. Thiết kế **expand → backfill → dual-read/dual-write có kiểm soát → cutover → contract**.
7. Tránh sử dụng `null`, giá trị mặc định hoặc trạng thái boolean để **ngầm thay đổi ngữ nghĩa**.
8. Cài đặt một decoder V2 chấp nhận V1 nhưng **không nuốt schema sai**.
9. Cài đặt codec dữ liệu có thể tái lập, kiểm tra key trùng và unknown fields.
10. Cài đặt writer tương thích V1/V2 với quy tắc chặn `ARCHIVED` khi reader V1 còn tồn tại.
11. Chạy backfill từng bản ghi với **revision CAS** và kiểm tra idempotency.
12. Tạo các trường hợp kiểm thử dữ liệu lỗi, conflict và concurrent migration.
13. Xác định cách đối chiếu source/target theo ID, version, digest và invariant.
14. Đưa ra acceptance criteria và rollback gate trước khi xóa legacy fields.
15. Áp dụng kiến thức cho record sets, SoA, ECS, serialization và batch pipelines theo đúng ranh giới.

## 2. Bài toán và phạm vi lab

Giả sử mỗi khóa học là một entity bền vững:

```text
Course ID = 42
V1: name="Data Oriented Programming", active=true

V2: title="Data Oriented Programming"
    status=ACTIVE
    locale="vi-VN"
```

### 2.1. Ba yêu cầu nghiệp vụ

**R1 — Định danh:** `courseId=42` trước và sau migration vẫn là **cùng khóa học**. Đổi tên trường hoặc cập nhật tiêu đề không tạo ID mới.

**R2 — Ý nghĩa trạng thái:**

```text
V1 active=true  <=> V2 status=ACTIVE
V1 active=false <=> V2 status=PAUSED
V2 status=ARCHIVED: không có phép biểu diễn đầy đủ
                    trong V1 active boolean
```

Trong domain của lab, `PAUSED` khác `ARCHIVED`: khóa học tạm dừng có thể mở lại; khóa học lưu trữ có chính sách vòng đời khác. Vì thế không tự biến `ARCHIVED` thành `active=false` rồi xem là tương đương ngữ nghĩa.

**R3 — Ngôn ngữ:** V1 không có `locale`; khi đọc dữ liệu V1 ở V2, dùng **giá trị mặc định có chủ đích** `"vi-VN"` theo giả định sản phẩm này. Đây là **giả định của lab**, không áp dụng tự động cho một hệ nhiều ngôn ngữ thật.

### 2.2. Điều không làm trong lab

- Không mở trực tiếp một database sản xuất.
- Không cập nhật nhiều bảng qua distributed transaction.
- Không dùng external JSON/Avro/Protobuf libraries.
- Không mô phỏng đầy đủ mạng, CDC, leader election hoặc replica lag.
- Không xây một schema registry sản xuất.
- Không tuyên bố mã chưa biên dịch ở đây là mã đã qua QA; phần thực hành gồm cách chạy và tự kiểm chứng.

Mã dùng `Map<String,String>` làm **mô hình dữ liệu wire đã được parse** và một serializer dòng `key=value` đơn giản để minh họa duplicate keys, canonical ordering và raw round-trip. Trong sản phẩm thật cần chọn định dạng có escaping, kích thước giới hạn, kiểm tra cấu trúc và hợp đồng encoding rõ ràng.

## 3. Schema V1 và V2

### 3.1. V1: ba trường

Dữ liệu V1 minh họa:

```text
courseId=42
name=Data Oriented Programming
active=true
```

Hợp đồng:

| Trường | Kiểu logic | Bắt buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `courseId` | Số nguyên dương 64 bit | Có | ID bền vững |
| `name` | String không trắng | Có | Tên khóa học |
| `active` | `true`/`false` chuẩn | Có | Mở hoặc tạm dừng |

Định dạng dòng của lab không gán `schemaVersion` cho V1; **thiếu marker** được reader V2 coi là V1. Chỉ làm vậy khi hệ thật đã định nghĩa rằng legacy payloads **không có marker**; không nên tự suy “thiếu version = V1” ở hệ mà điều đó mơ hồ.

### 3.2. V2: thêm trường, mở rộng state

Dữ liệu V2-only minh họa:

```text
schemaVersion=2
courseId=42
title=Data Oriented Programming
status=ACTIVE
locale=vi-VN
```

Hợp đồng:

| Trường | Kiểu logic | Bắt buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `schemaVersion` | Literal `"2"` | Có ở payload V2 | Phiên bản wire schema |
| `courseId` | Số nguyên dương 64 bit | Có | Cùng ID logic |
| `title` | String không trắng | Có | Tên mới của `name` |
| `status` | `ACTIVE` / `PAUSED` / `ARCHIVED` | Có | Trạng thái chi tiết |
| `locale` | Locale hợp lệ theo policy lab | Có | Ngôn ngữ nội dung |
| Unknown extension keys | `x.*` trong ví dụ | Không | Metadata được giữ khi chuyển tiếp |

**Thay tên `name` thành `title` không phải tự động compatible.** Reader V1 cần `name` sẽ fail nếu dữ liệu chỉ chứa `title`.

**Đổi `active` boolean thành enum** là một thay đổi hợp đồng, không chỉ serialization shape. Không thể khôi phục chính xác `ARCHIVED` từ một boolean.

### 3.3. V2 dual-format trong giai đoạn chuyển tiếp

Khi vẫn còn reader V1:

```text
schemaVersion=2
courseId=42
name=Data Oriented Programming
active=true
title=Data Oriented Programming
status=ACTIVE
locale=vi-VN
```

Đây là một payload **V2 có legacy aliases**:

- Reader V1 dùng `courseId`, `name`, `active`, bỏ qua các trường V2 vì **reader V1 của lab được lập trình như vậy**.
- Reader V2 dùng các trường mới, kiểm tra aliases nếu có.
- Writer phải giữ `name == title`.
- Writer phải giữ `active == (status == ACTIVE)` cho `ACTIVE`/`PAUSED`.
- Writer phải **từ chối** dual-format nếu `status=ARCHIVED`.

Nếu reader V1 ngoài thực tế từ chối unknown fields hoặc từ chối marker `schemaVersion=2`, dual-format này **không tương thích** với nó. Phải kiểm tra trên binary/version reader thật trước rollout.

### 3.4. Vì sao không tự đặt `schemaVersion=1` cho mọi V1 row?

Một writer V1 đã phát hành có thể không biết trường ấy. Nếu reader cũ strict về field set, việc thêm marker cũng phá tương thích.

Trong lab, V1 **không có marker**; chỉ codec V2 biết logic nhận diện:

```text
missing schemaVersion -> V1
schemaVersion=2       -> V2
schemaVersion khác    -> reject
```

Một hệ dùng envelope schema ID nên ưu tiên quy tắc schema registry/envelope chính thức, không đoán từ tên field.

## 4. Ba loại version tuyệt đối không nhập nhằng

| Khái niệm | Ví dụ | Dùng cho |
| --- | --- | --- |
| Logical identity | `courseId=42` | Xác định entity |
| Schema version | `schemaVersion=2` | Giải mã payload |
| Record revision | `revision=17` | Phát hiện cập nhật cạnh tranh và thứ tự phiên bản dữ liệu |

`schemaVersion=2` **không** nghĩa là khóa học đã được cập nhật hai lần. `revision=17` **không** có nghĩa là schema có 17 phiên bản.

Một entity có thể có:

```text
courseId = 42
schemaVersion = 1
revision = 17
```

rồi sau backfill:

```text
courseId = 42
schemaVersion = 2
revision = 18
```

Identity không đổi. Schema tiến lên. Revision tăng do storage mutation.

**Trong mô hình Java**, `revision` nằm ở `Stored` — metadata của store — không phải nằm trong cùng wire payload. Việc này nhấn mạnh rằng **record-level CAS** và **schema decoding** là hai trách nhiệm riêng.

## 5. Những định nghĩa compatibility cần dùng đúng

Từ “compatible” phải đi kèm **hướng**.

### 5.1. Backward compatibility

Theo cách dùng thường thấy với schema evolution, một **reader mới** có thể đọc dữ liệu được viết bằng **writer cũ**:

```text
V1 writer -> V2 reader
```

V2 có thể thêm default `locale="vi-VN"` và dịch:

```text
active=true  -> ACTIVE
active=false -> PAUSED
```

Khi không có đủ dữ liệu để áp default trung thực, cần reject/quarantine hoặc có explicit repair policy. Không giả vờ mọi default đều chính xác.

### 5.2. Forward compatibility

Một **reader cũ** có thể đọc dữ liệu được viết bởi **writer mới**:

```text
V2 writer -> V1 reader
```

Chỉ đúng với **subset payload** mà V1 hiểu. Với `name/active` aliases còn tồn tại và reader V1 bỏ qua unknown fields, V2 dual-format ở lab có thể đáp ứng cho `ACTIVE/PAUSED`.

Nếu V2 writer bỏ aliases hoặc bắt đầu ghi `ARCHIVED`, V1 không còn hiểu đúng.

### 5.3. Full compatibility

Cả hai hướng đọc hoạt động trên **miền dữ liệu đã tuyên bố**. Không được mở rộng ngầm từ:

```text
V1 <-> V2 dual-compatible subset
```

thành:

```text
Mọi dữ liệu có thể có trong V2 <-> V1
```

vì `ARCHIVED` là phản ví dụ. Nhiều hệ thống có khả năng tương thích **theo từng bước triển khai và theo miền trạng thái**, không phải toàn cục.

### 5.4. Writer compatibility cũng phải kiểm tra

Reader V1 có thể đọc payload dual-format; nhưng **writer V1 có thể ghi đè toàn row**, chỉ giữ ba trường legacy:

```text
courseId
name
active
```

Nếu thế, `title/status/locale` của V2 có thể bị mất. Do đó:

> **Đọc tương thích không bảo đảm ghi đồng thời an toàn.**

Phải biết semantics của **partial update**, **full replace**, optimistic concurrency, merge unknown fields, transaction và owner of writes trên mỗi version.

## 6. Ma trận writer × reader

Ký hiệu:

- ✅: đọc được, giữ đúng ngữ nghĩa trong phạm vi đã nêu.
- ❌: không đọc được hoặc không bảo toàn ngữ nghĩa.
- ⚠️: có điều kiện/không đủ để kết luận về khả năng ghi ngược.

| Writer / Payload | Reader V1 | Reader V2 |
| --- | --- | --- |
| V1 legacy (`name`, `active`) | ✅ | ✅ Dịch trạng thái và thêm locale default |
| V2 dual-format, `ACTIVE`/`PAUSED` | ✅ **nếu** V1 bỏ qua unknown keys | ✅, có kiểm tra alias |
| V2-only, `ACTIVE`/`PAUSED` | ❌ Thiếu `name`,`active` | ✅ |
| V2-only, `ARCHIVED` | ❌ Không có legacy representation | ✅ |
| V2 dual-format với alias mâu thuẫn | ⚠️ V1 có thể đọc nhưng sai khác semantics | ❌ V2 reject |
| Payload `schemaVersion=3` chưa biết | ⚠️ V1 có thể bỏ marker và đọc alias, nhưng không có bảo đảm semantic | ❌ V2 reject unknown version |

**Cột Reader V1 chỉ đúng với implementation V1 trong lab**. Một schema validator V1 strict có thể reject tất cả trường bổ sung. Cần kiểm tra từng phiên bản binary thực tế chứ không suy từ bảng chung.

### 6.1. Có thể forward-compatible tại wire nhưng sai nghiệp vụ

Một payload:

```text
status=ARCHIVED
active=false
```

có thể khiến reader V1 nghĩ là `PAUSED`, mặc dù V2 muốn archived. Nếu hai trạng thái khác nhau về quyền sửa/xóa/truy cập, đây là **semantic incompatibility** dù parser vẫn thành công.

Bởi vậy writer V2 dual-format **không được tự phát** payload ấy.

### 6.2. Tính tương thích khác “không ném exception”

Một reader có thể parse được payload nhưng:

- Hiểu sai `locale`.
- Lờ đi việc khóa học archived.
- Bỏ mất audit metadata.
- Chọn phiên bản name cũ khi title mới khác.
- Dùng default thay vì dữ liệu thật.
- Đọc một bản ghi vừa cập nhật nhưng bị ghi đè từ writer cũ.

Test phải kiểm tra **output nghiệp vụ**, không chỉ `decode()` không lỗi.

## 7. Xác định rõ những thay đổi có và không có chiều ngược

| Thay đổi V1→V2 | Chuyển tiếp | Quay về V1 | Rủi ro |
| --- | --- | --- | --- |
| `name` → `title` | Có thể lossless | Có nếu giữ tên | Alias drift |
| `active` → `ACTIVE/PAUSED` | Có thể lossless cho miền V1 | Có cho hai trạng thái | Enum mở rộng |
| Thêm `locale` default | Chỉ đúng nếu default có cơ sở | Có thể mất `locale` khác default | Lossy downgrade |
| Thêm `ARCHIVED` | V2 hiểu | Không có biểu diễn đầy đủ | Semantic incompatibility |
| Đổi khóa chính | Tránh; cần mapping | Khó, phá references | Identity drift |
| Đổi kiểu số `long`→`int` | Chỉ nếu nằm trong miền int | Overflow/truncation | Data loss |
| Xóa trường cũ ngay | V2-only đọc được | V1 không đọc được | Rolling deployment failure |
| Đổi đơn vị đo | Cần explicit conversion | Có thể không đảo được chính xác | Semantic drift |

**Không dùng phép chuyển đổi một chiều có mất mát rồi gọi là reversible migration** chỉ vì có thể tạo một object V1 hình thức.

### 7.1. Một default không tự giải quyết sự thiếu dữ liệu

Nếu V1 không có `locale`, V2 muốn `locale` của từng course chính xác, gán toàn bộ `"vi-VN"` có thể sai với vài course tiếng Anh.

Giải pháp thực tế:

- Dựa trên invariant nghiệp vụ rằng mọi V1 course là tiếng Việt.
- Hoặc enrichment từ nguồn đáng tin.
- Hoặc state `UNKNOWN` và quy trình sửa dữ liệu.
- Hoặc cho phép field optional với semantics rõ.

Trong lab, ta **giả định** default hợp lệ cho dataset thực hành.

## 8. Quy ước của bộ lab

**Luật 1 — ID bền:** Không tạo `courseId` mới trong conversion.

**Luật 2 — Rõ trạng thái:** Không dịch `ARCHIVED` xuống `PAUSED` âm thầm.

**Luật 3 — Không nuốt alias mâu thuẫn:** `name != title` hoặc `active` không khớp `status` là lỗi.

**Luật 4 — Không bỏ unknown extensions khi không cần thiết:** Các key ngoài core được giữ qua codec V2 trong ví dụ; collision với core fields bị reject.

**Luật 5 — Không overwrite revision concurrent:** Job backfill dùng CAS trên `Stored(revision, payload)`.

**Luật 6 — Không nhân đôi công việc khi retry:** Backfill cùng input nhiều lần phải idempotent.

**Luật 7 — Codec V1 cố tình đơn giản:** Chỉ yêu cầu các trường V1 và bỏ qua unknown keys; **không đại diện mọi legacy reader**.

**Luật 8 — Parser bài tập hạn chế:** Wire format `key=value` của lab không phải JSON, không hỗ trợ newline trong value, không tự phòng mọi payload độc hại; cần dùng thư viện/định dạng chuẩn nếu triển khai sản phẩm.

**Luật 9 — One authoritative writer:** Trong cutover production phải xác định owner của update và version/transaction boundary.

**Luật 10 — Validate trước performance:** Không chấp nhận một phép encode/decode nhanh nhưng làm đổi identity hoặc enum semantics.

## 9. Các mốc hoàn thành trong thực hành

| Mốc | Nội dung cần tạo/chứng minh | Điều kiện PASS |
| --- | --- | --- |
| A | Mô tả và ma trận tương thích V1/V2 | Nêu rõ subset compatible và `ARCHIVED` |
| B | V1 decoder + encoder | V1 round-trip và lỗi input |
| C | V2 decoder đọc V1 + V2 | Default, alias validation, unknown versions |
| D | Dual-format writer và V2-only writer | V1 đọc dual; V1 từ chối V2-only |
| E | Canonical wire serializer/parser | Deterministic order, reject duplicate keys |
| F | CAS backfill | Idempotent + không ghi đè revision |
| G | Negative/fault tests | Reject semantic conflict; không âm thầm downgrade |
| H | Rollout/rollback plan | Có checkpoint, metrics, gate, owner |
| I | Reconciliation & memory/performance | Cùng IDs/outputs; báo scope và tradeoff |

Phần mã bên dưới làm mẫu cho các mốc B–G. Các phần sau mã hướng dẫn tự mở rộng để hoàn thành mốc H–I.

## 10. Bài toán dữ liệu và các ranh giới hợp đồng

Có ba ranh giới riêng:

```text
Domain object:
  CourseV1 / CourseV2
          |
          v
Wire format:
  Map<String, String>
          |
          v
Storage:
  Stored(revision, wire fields)
```

**Domain object** chứa dữ liệu đã được validate theo phiên bản.

**Wire format** chứa tên trường/serialization contract. Unknown extensions có thể xuất hiện ở đây.

**Storage record** giữ revision phục vụ CAS, không phải một trường business.

Nếu gom cả ba vào một `Map<String,Object>` dùng khắp ứng dụng, mọi tầng có thể sửa các key bất ngờ, khó xác định ai chịu trách nhiệm validation và versioning.

### 10.1. Vì sao dùng Java `record`?

`record` ở Java 17 phù hợp để biểu diễn immutable value data carriers, với constructor kiểm tra invariant.

Nhưng `record` chỉ bất biến **nông**: nếu chứa `Map` hoặc `List` mutable, phải defensive copy. Trong ví dụ, V2 chứa extension map và constructor sẽ dùng `Map.copyOf`, kiểm tra reserved-key collisions.

### 10.2. Vì sao không cần một cây kế thừa class cho V1/V2?

Hai schema được mô tả bằng **hai value types** với decoder/writer riêng. Chúng ta không đưa `if (version)` vào mọi method nghiệp vụ. Thay vào đó:

```text
wire -> version adapter -> canonical V2 domain
```

Mục đích là gom logic tương thích tại **boundary**, để thuật toán phía trong làm việc trên một contract nhất quán.

### 10.3. Ranh giới không được quên

Khi bài toán mở rộng thành nhiều entity, không chỉ đổi `CourseRow`: các foreign keys, edge tables, index, event payloads và query projections cũng cần nằm trong version/transaction boundary tương thích. Với source gốc là object graph, cần giữ stable IDs trước khi chuyển sang ID-keyed records.

## 11. Chuẩn bị môi trường thực hành

Yêu cầu:

```text
JDK 17 trở lên
Trình soạn thảo Java hoặc text editor
Terminal
Không cần Maven, Gradle hoặc external libraries
```

Lưu mã thành **`TwoVersionSchemaMigrationLab.java`**, sau đó chạy:

```bash
javac TwoVersionSchemaMigrationLab.java
java TwoVersionSchemaMigrationLab
```

Mã dùng `record`, `enum`, `Map.copyOf` và `ConcurrentHashMap.replace` để minh họa ba ranh giới:

```text
CourseV1 / CourseV2        Domain contract
       |
       v
Map<String,String>         Wire schema
       |
       v
Stored(revision,wire)      Storage and CAS
```

**Chú ý:** định dạng `key=value` là mô hình dạy học, không phải parser sản xuất. Nó không hỗ trợ multiline values, binary payload, escaping đầy đủ hay cấu trúc nested. Với production, phải sử dụng serialization protocol và schema registry/validation có giới hạn tài nguyên phù hợp.

## 12. Java 17: chương trình hoàn chỉnh

Mỗi ca kiểm thử sẽ ném `AssertionError` nếu kết quả khác kỳ vọng. Trình chạy thực hành chỉ dùng các API thuộc JDK 17.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class TwoVersionSchemaMigrationLab {
    private TwoVersionSchemaMigrationLab() {}

    private static final String DEFAULT_LOCALE = "vi-VN";
    private static final int MAX_WIRE_LENGTH = 100_000;

    private static final Set<String> CORE = Set.of(
            "courseId", "name", "active", "title",
            "status", "locale", "schemaVersion"
    );

    private enum Status {
        ACTIVE, PAUSED, ARCHIVED
    }

    private static void require(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new IllegalArgumentException(message);
        }
    }

    private static void check(
            boolean condition, String message
    ) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static String requiredText(
            String text, String field
    ) {
        require(
                text != null && !text.isBlank(),
                field + " không được trống"
        );
        return text;
    }

    private static Map<String, String> extensions(
            Map<String, String> source
    ) {
        Objects.requireNonNull(source);
        Map<String, String> copy = new HashMap<>();

        for (Map.Entry<String, String> e
                : source.entrySet()) {
            String key = e.getKey();
            String value = e.getValue();

            require(
                    key != null
                            && key.matches(
                                    "x\\.[A-Za-z0-9._-]+"
                            ),
                    "Extensions phải dùng key x.*"
            );

            require(
                    !CORE.contains(key),
                    "Extensions không được đè core"
            );

            require(
                    value != null,
                    "Extension value null"
            );

            copy.put(key, value);
        }

        return Map.copyOf(copy);
    }

    private record CourseV1(
            long courseId,
            String name,
            boolean active
    ) {
        CourseV1 {
            require(
                    courseId > 0,
                    "ID phải dương"
            );
            name = requiredText(name, "name");
        }
    }

    private record CourseV2(
            long courseId,
            String title,
            Status status,
            String locale,
            Map<String, String> extra
    ) {
        CourseV2 {
            require(
                    courseId > 0,
                    "ID phải dương"
            );

            title = requiredText(title, "title");
            Objects.requireNonNull(status, "status");

            locale = requiredText(locale, "locale");

            // Contract đơn giản chỉ cho lab.
            require(
                    locale.matches("[a-z]{2}-[A-Z]{2}"),
                    "Locale phải có dạng xx-YY"
            );

            extra = extensions(extra);
        }
    }

    private record Stored(
            long revision,
            Map<String, String> wire
    ) {
        Stored {
            require(
                    revision >= 0,
                    "revision phải không âm"
            );
            wire = Map.copyOf(
                    Objects.requireNonNull(wire)
            );
        }
    }

    private static String field(
            Map<String, String> map,
            String key
    ) {
        Objects.requireNonNull(map);
        String value = map.get(key);

        require(
                value != null,
                "Thiếu field " + key
        );

        return value;
    }

    private static long courseId(
            Map<String, String> wire
    ) {
        String value = field(wire, "courseId");
        try {
            long id = Long.parseLong(value);
            require(id > 0, "ID phải dương");
            return id;
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException(
                    "ID không phải long", e
            );
        }
    }

    private static boolean active(
            String value
    ) {
        if ("true".equals(value)) {
            return true;
        }
        if ("false".equals(value)) {
            return false;
        }
        throw new IllegalArgumentException(
                "active phải đúng true/false"
        );
    }

    private static Status status(String value) {
        try {
            return Status.valueOf(value);
        } catch (IllegalArgumentException e) {
            throw new IllegalArgumentException(
                    "Unknown status " + value, e
            );
        }
    }

    private static Map<String, String> readExtras(
            Map<String, String> wire
    ) {
        Map<String, String> result = new HashMap<>();

        for (Map.Entry<String, String> e
                : wire.entrySet()) {
            if (!CORE.contains(e.getKey())) {
                result.put(e.getKey(), e.getValue());
            }
        }

        // Unknown fields không dùng prefix x.*:
        // reject, không bỏ qua âm thầm.
        return extensions(result);
    }

    // Writer V1 chỉ biết ba field legacy.
    private static Map<String, String> encodeV1(
            CourseV1 row
    ) {
        Objects.requireNonNull(row);

        return Map.of(
                "courseId", Long.toString(row.courseId()),
                "name", row.name(),
                "active", Boolean.toString(row.active())
        );
    }

    // Reader V1 đã được định nghĩa để bỏ qua
    // unknown fields. Không phải mọi V1 reader đều vậy.
    private static CourseV1 decodeV1(
            Map<String, String> wire
    ) {
        return new CourseV1(
                courseId(wire),
                field(wire, "name"),
                active(field(wire, "active"))
        );
    }

    // Canonical reader V2 hiểu cả V1/V2 payload.
    private static CourseV2 decodeAny(
            Map<String, String> wire
    ) {
        Objects.requireNonNull(wire);

        String schema = wire.getOrDefault(
                "schemaVersion", "1"
        );

        if ("1".equals(schema)) {
            CourseV1 old = decodeV1(wire);

            return new CourseV2(
                    old.courseId(),
                    old.name(),
                    old.active()
                            ? Status.ACTIVE
                            : Status.PAUSED,
                    DEFAULT_LOCALE,
                    readExtras(wire)
            );
        }

        require(
                "2".equals(schema),
                "Schema version không hỗ trợ: " + schema
        );

        CourseV2 newer = new CourseV2(
                courseId(wire),
                field(wire, "title"),
                status(field(wire, "status")),
                field(wire, "locale"),
                readExtras(wire)
        );

        boolean hasName = wire.containsKey("name");
        boolean hasActive = wire.containsKey("active");

        require(
                hasName == hasActive,
                "Legacy aliases phải có đủ cặp"
        );

        if (hasName) {
            CourseV1 alias = decodeV1(wire);

            require(
                    newer.status() != Status.ARCHIVED,
                    "ARCHIVED không biểu diễn được ở V1"
            );

            require(
                    newer.title().equals(alias.name()),
                    "name/title không khớp"
            );

            require(
                    (newer.status() == Status.ACTIVE)
                            == alias.active(),
                    "status/active không khớp"
            );
        }

        return newer;
    }

    // V2 writer tương thích V1 reader đối với
    // domain subset ACTIVE/PAUSED.
    private static Map<String, String> encodeDual(
            CourseV2 row
    ) {
        Objects.requireNonNull(row);
        require(
                row.status() != Status.ARCHIVED,
                "Không thể dual-write ARCHIVED"
        );

        Map<String, String> fields =
                new HashMap<>(row.extra());

        fields.put("schemaVersion", "2");
        fields.put(
                "courseId",
                Long.toString(row.courseId())
        );

        fields.put("title", row.title());
        fields.put("status", row.status().name());
        fields.put("locale", row.locale());

        fields.put("name", row.title());
        fields.put(
                "active",
                Boolean.toString(
                        row.status() == Status.ACTIVE
                )
        );

        return Map.copyOf(fields);
    }

    // V2-only: chỉ cho phép sau cutover.
    private static Map<String, String> encodeV2Only(
            CourseV2 row
    ) {
        Objects.requireNonNull(row);

        Map<String, String> fields =
                new HashMap<>(row.extra());

        fields.put("schemaVersion", "2");
        fields.put(
                "courseId",
                Long.toString(row.courseId())
        );
        fields.put("title", row.title());
        fields.put("status", row.status().name());
        fields.put("locale", row.locale());

        return Map.copyOf(fields);
    }

    private static void checkWireEntry(
            String key, String value
    ) {
        require(
                key != null
                        && key.matches(
                                "[A-Za-z][A-Za-z0-9._-]*"
                        ),
                "Key không hợp lệ"
        );

        require(
                value != null
                        && value.indexOf('\n') < 0
                        && value.indexOf('\r') < 0,
                "Value không hợp lệ"
        );
    }

    // Canonical order để so fixtures/replay.
    private static String encodeLines(
            Map<String, String> wire
    ) {
        Objects.requireNonNull(wire);
        StringBuilder out = new StringBuilder();

        for (Map.Entry<String, String> e
                : new TreeMap<>(wire).entrySet()) {
            checkWireEntry(
                    e.getKey(), e.getValue()
            );
            out.append(e.getKey())
                    .append('=')
                    .append(e.getValue())
                    .append('\n');
        }

        require(
                out.length() > 0
                        && out.length() <= MAX_WIRE_LENGTH,
                "Payload không hợp lệ"
        );

        return out.toString();
    }

    // Parser chỉ hỗ trợ một key=value mỗi dòng.
    private static Map<String, String> decodeLines(
            String text
    ) {
        require(
                text != null && !text.isEmpty()
                        && text.length() <= MAX_WIRE_LENGTH,
                "Payload rỗng/quá quota"
        );
        require(
                text.endsWith("\n"),
                "Payload phải kết thúc bằng newline"
        );

        Map<String, String> result = new HashMap<>();
        String[] lines = text.split("\n", -1);

        for (int i = 0; i < lines.length - 1; i++) {
            String line = lines[i];

            int separator = line.indexOf('=');
            require(
                    separator > 0,
                    "Dòng không có key=value"
            );

            String key = line.substring(
                    0, separator
            );
            String value = line.substring(
                    separator + 1
            );

            checkWireEntry(key, value);

            require(
                    !result.containsKey(key),
                    "Trùng key: " + key
            );

            result.put(key, value);
        }

        return Map.copyOf(result);
    }

    // Một record-level CAS có retry giới hạn.
    private static boolean backfillOne(
            ConcurrentHashMap<Long, Stored> store,
            long id
    ) {
        require(id > 0, "ID phải dương");

        for (int attempt = 0; attempt < 100; attempt++) {
            Stored before = store.get(id);
            require(
                    before != null,
                    "Missing course"
            );

            String schema = before.wire()
                    .getOrDefault(
                            "schemaVersion", "1"
                    );

            // Ngăn job cũ thêm lại legacy aliases
            // sau V2-only contract.
            require(
                    !"2".equals(schema)
                            || before.wire()
                                    .containsKey("name"),
                    "Backfill chạy sau V2-only cutover"
            );

            CourseV2 converted = decodeAny(
                    before.wire()
            );

            require(
                    converted.courseId() == id,
                    "Storage key khác entity ID"
            );

            Map<String, String> target =
                    encodeDual(converted);

            if (before.wire().equals(target)) {
                // Idempotent, không tăng revision.
                return false;
            }

            Stored after = new Stored(
                    Math.addExact(
                            before.revision(), 1L
                    ),
                    target
            );

            if (store.replace(id, before, after)) {
                return true;
            }

            // CAS thất bại: tính lại trên state mới.
        }

        throw new IllegalStateException(
                "Quá nhiều xung đột CAS"
        );
    }

    private static void expectInvalid(
            Runnable run, String scenario
    ) {
        boolean rejected = false;

        try {
            run.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        check(
                rejected,
                "Phải reject: " + scenario
        );
    }

    public static void main(String[] args)
            throws Exception {
        CourseV1 old = new CourseV1(
                42L,
                "Data Oriented Programming",
                true
        );

        Map<String, String> mutable =
                new HashMap<>(encodeV1(old));
        mutable.put(
                "x.importTag", "legacy-batch-01"
        );
        Map<String, String> legacy =
                Map.copyOf(mutable);

        // A: Reader V1 đọc bản cũ.
        check(
                decodeV1(legacy).equals(old),
                "V1 round-trip"
        );

        // B: Reader V2 nâng V1 lên canonical data.
        CourseV2 canonical = decodeAny(legacy);

        check(
                canonical.courseId() == 42L,
                "Đổi identity"
        );
        check(
                canonical.title().equals(old.name()),
                "Đổi title"
        );
        check(
                canonical.status() == Status.ACTIVE,
                "active mapping"
        );
        check(
                canonical.locale().equals("vi-VN"),
                "Default locale"
        );
        check(
                "legacy-batch-01".equals(
                        canonical.extra()
                                .get("x.importTag")
                ),
                "Mất extension"
        );

        // C: V2 dual-format đọc đúng ở hai readers.
        Map<String, String> dual =
                encodeDual(canonical);

        check(
                decodeV1(dual).equals(old),
                "V1 đọc dual"
        );
        check(
                decodeAny(dual).equals(canonical),
                "V2 đọc dual"
        );

        // D: Round-trip wire deterministic.
        String encoded = encodeLines(dual);

        check(
                decodeLines(encoded).equals(dual),
                "parse wire"
        );
        check(
                encodeLines(
                        decodeLines(encoded)
                ).equals(encoded),
                "canonical encoding"
        );

        // E: V2-only không được V1 đọc.
        Map<String, String> onlyV2 =
                encodeV2Only(canonical);

        check(
                decodeAny(onlyV2).equals(canonical),
                "V2-only round-trip"
        );
        expectInvalid(
                () -> decodeV1(onlyV2),
                "V1 reader gặp V2-only"
        );

        // F: ARCHIVED chỉ hợp lệ ở V2-only.
        CourseV2 archived = new CourseV2(
                42L,
                "Data Oriented Programming",
                Status.ARCHIVED,
                "vi-VN",
                Map.of()
        );

        check(
                decodeAny(
                        encodeV2Only(archived)
                ).equals(archived),
                "ARCHIVED V2-only"
        );
        expectInvalid(
                () -> encodeDual(archived),
                "Dual-format ARCHIVED"
        );

        // G: Reject missing/invalid version/fields.
        expectInvalid(
                () -> decodeV1(Map.of(
                        "courseId", "42",
                        "name", "DOP"
                )),
                "missing active"
        );

        expectInvalid(
                () -> decodeV1(Map.of(
                        "courseId", "42",
                        "name", "DOP",
                        "active", "yes"
                )),
                "invalid boolean"
        );

        expectInvalid(
                () -> decodeAny(Map.of(
                        "schemaVersion", "3",
                        "courseId", "42"
                )),
                "unknown schema"
        );

        Map<String, String> aliasConflict =
                new HashMap<>(dual);

        aliasConflict.put("name", "Other title");

        expectInvalid(
                () -> decodeAny(aliasConflict),
                "name/title conflict"
        );

        Map<String, String> missingAlias =
                new HashMap<>(dual);

        missingAlias.remove("active");

        expectInvalid(
                () -> decodeAny(missingAlias),
                "partial alias"
        );

        Map<String, String> wrongStatus =
                new HashMap<>(dual);

        wrongStatus.put("status", "DELETED");

        expectInvalid(
                () -> decodeAny(wrongStatus),
                "unknown status"
        );

        expectInvalid(
                () -> decodeLines(
                        "courseId=42\n"
                                + "courseId=43\n"
                ),
                "duplicate wire key"
        );

        expectInvalid(
                () -> decodeAny(Map.of(
                        "courseId", "42",
                        "name", "DOP",
                        "active", "true",
                        "unknownField", "value"
                )),
                "unnamespaced unknown field"
        );

        expectInvalid(
                () -> new CourseV2(
                        42L, "DOP",
                        Status.ACTIVE, "vi-VN",
                        Map.of("status", "PAUSED")
                ),
                "core field in extras"
        );

        // H: CAS backfill, retry không đổi revision.
        ConcurrentHashMap<Long, Stored> store =
                new ConcurrentHashMap<>();

        store.put(
                42L, new Stored(10L, legacy)
        );

        check(
                backfillOne(store, 42L),
                "Initial migration"
        );

        Stored upgraded = store.get(42L);

        check(
                upgraded.revision() == 11L,
                "revision không tăng"
        );

        check(
                decodeAny(upgraded.wire())
                        .equals(canonical),
                "Backfill payload sai"
        );

        check(
                !backfillOne(store, 42L),
                "Retry phải no-op"
        );

        check(
                store.get(42L).revision() == 11L,
                "Retry tăng revision"
        );

        // I: Hai worker đua cùng một ID.
        store.put(
                99L,
                new Stored(
                        3L,
                        encodeV1(new CourseV1(
                                99L, "Concurrency",
                                false
                        ))
                )
        );

        ExecutorService workers =
                Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> first = workers.submit(
                    () -> backfillOne(store, 99L)
            );

            Future<Boolean> second = workers.submit(
                    () -> backfillOne(store, 99L)
            );

            boolean a = first.get();
            boolean b = second.get();

            check(
                    a != b,
                    "Chỉ một migration được commit"
            );

            check(
                    store.get(99L).revision() == 4L,
                    "CAS tăng revision nhiều lần"
            );

            check(
                    decodeAny(
                            store.get(99L).wire()
                    ).status() == Status.PAUSED,
                    "active=false phải là PAUSED"
            );
        } finally {
            workers.shutdownNow();
        }

        // J: Mô phỏng nguy cơ writer V1 full replace.
        Map<String, String> oldOverwrite =
                encodeV1(old);

        check(
                !oldOverwrite.containsKey("title")
                        && !oldOverwrite
                                .containsKey("locale"),
                "V1 full replace không được có V2 fields"
        );

        System.out.println(
                "PASS: V1/V2 compatibility matrix"
        );
        System.out.println(
                "PASS: dual-format semantic constraints"
        );
        System.out.println(
                "PASS: V2-only and ARCHIVED safety"
        );
        System.out.println(
                "PASS: wire canonicalization and rejects"
        );
        System.out.println(
                "PASS: CAS idempotent backfill"
        );
        System.out.println(
                "PASS: concurrent migration verification"
        );
        System.out.println(
                "WARNING: V1 full replace can lose V2 fields"
        );
        System.out.println(
                "ALL LAB ASSERTIONS PASSED"
        );
    }
}
```

### 12.1. Dạng output dự kiến

```text
PASS: V1/V2 compatibility matrix
PASS: dual-format semantic constraints
PASS: V2-only and ARCHIVED safety
PASS: wire canonicalization and rejects
PASS: CAS idempotent backfill
PASS: concurrent migration verification
WARNING: V1 full replace can lose V2 fields
ALL LAB ASSERTIONS PASSED
```

Đây là **kết quả dự kiến khi chương trình được chạy thành công**, không phải bản chụp một lần thực thi đã xác minh. Nếu một assertion thất bại, cần kiểm tra nguyên nhân thay vì xóa assertion.

### 12.2. Lý do dùng hai row types

`CourseV1` và `CourseV2` biểu diễn **hai hợp đồng nghiệp vụ** khác nhau. Code chuyển đổi nằm ở boundary `decodeAny()`; thuật toán mới chỉ cần hiểu `CourseV2`, không mang `if (schemaVersion)` tới từng phép xử lý.

### 12.3. Lý do để `revision` ngoài wire

`schemaVersion` chọn cách giải mã. `revision` bảo vệ một cập nhật chống lost update. Một record có thể được chỉnh tiêu đề hàng chục lần nhưng không đổi schema; vì thế không nên dùng cùng một số cho cả hai việc.

### 12.4. Lý do có `extra`

Reader V2 chỉ công nhận phần mở rộng trong namespace `x.*`; chúng đi qua decode/encode mà không bị xóa. Các key lạ ngoài namespace bị từ chối, thay vì âm thầm làm mất dữ liệu trong một update.

**Reader bỏ qua unknown fields và writer giữ unknown fields là hai đặc tính khác nhau.** Reader V1 của lab cố tình bỏ qua unknowns nhưng writer V1 tạo map mới từ ba fields, nên không bảo toàn chúng khi full replace.

### 12.5. Lý do không tự downgrade `ARCHIVED`

V1 chỉ có `active=true/false`; `ARCHIVED` mang nghĩa khác `PAUSED`. Nếu dual writer đặt `active=false` cho cả hai, V1 có thể cho phép thao tác với course mà V2 đã lưu trữ. Đây là **sai semantics** dù parser vẫn hoạt động.

### 12.6. Lý do kiểm tra alias khi đọc

Trong dual-format, `name` và `title` phải giống nhau; `active` phải phù hợp `status`. Kiểm tra này biến **drift giữa phiên bản** thành lỗi nhìn thấy được, thay vì cho reader V1 và V2 thấy hai sự thật khác nhau.

### 12.7. Lý do parser reject duplicate keys

Một payload:

```text
courseId=42
courseId=77
```

không được phép để một thư viện chọn ngẫu nhiên first-wins hay last-wins. Parser của lab từ chối trước khi tạo map, giúp ID, version và permission-related fields có **một nghĩa duy nhất**.

### 12.8. Lý do serialize với `TreeMap`

`Map.copyOf` không bảo đảm iteration order. Sắp xếp khóa trước khi tạo wire text giúp canonical fixtures dễ so và tái tạo. Cách này **không tự tạo chữ ký, chống sửa dữ liệu hay định dạng JSON chuẩn**.

### 12.9. Lý do backfill dùng CAS

Một migration worker đọc revision 10 nhưng writer khác đã thay thành revision 11. Thay vì ghi đè dữ liệu cũ, `replace(key, expected, replacement)` thất bại và migrator đọc lại.

Nếu target payload đã đúng, backfill trả `false`, **không tăng revision**. Điều này giúp retry không tạo update dư khi client không nhận ACK.

### 12.10. Các giới hạn của chương trình

- CAS chỉ bảo vệ **một entry trong một JVM**; không phải SQL/distributed transaction.
- `Map<String,String>` là wire abstraction học tập; không có escaping/nested schema chuẩn.
- Default locale là **quy tắc miền ví dụ**, không tự phù hợp mọi course.
- V1 reader được giả định bỏ unknown keys; một binary khác có thể strict.
- Không giải quyết hết nguy cơ writer V1 full replace làm mất trường mới.
- Không có network fault, CDC, outbox, WAL, backup/restore.
- Không thực hiện cycle/foreign-key validation của một graph nhiều bảng.
- Concurrency test chỉ kiểm tra một lịch cạnh tranh nhỏ, không chứng minh mọi interleaving.
- `x.*` extension không được kiểm tra business meaning; phần mở rộng nhạy cảm có thể cần quota/permission.
- Mã Java 17 là **mẫu thực hành**, không thay kiểm thử biên dịch/QA chuyên môn và thử nghiệm theo hạ tầng thật.

## 13. Các phép chuyển đổi cần giải thích được

### 13.1. Mapping từ V1

```text
V1:
  courseId=42
  name=DOP
  active=false

Canonical V2:
  courseId=42
  title=DOP
  status=PAUSED
  locale=vi-VN
```

Nếu source V1 có course tiếng Anh, default `vi-VN` có thể sai. Trong lab ta chấp nhận vì giả định dataset gốc được xác nhận là tiếng Việt. Một migration thực cần xác định nguồn của default.

### 13.2. Dual-format chỉ trong miền tương thích

```text
schemaVersion=2
courseId=42
name=DOP
active=false
title=DOP
status=PAUSED
locale=vi-VN
```

Reader V1 lấy ba legacy fields; reader V2 lấy fields mới và kiểm tra cả aliases. Nhưng `ARCHIVED` bị chặn: không có ánh xạ V1 **không mất nghĩa**.

### 13.3. V2-only là một schema contract mới

```text
schemaVersion=2
courseId=42
title=DOP
status=ARCHIVED
locale=vi-VN
```

Reader V1 trong ví dụ cần `name/active`, nên lỗi. Chỉ bắt đầu ghi dạng này khi mọi readers V1 liên quan đã được nâng cấp, kể cả background jobs, offline clients và delayed queue consumers.

### 13.4. Alias conflict

```text
name=Old title
title=New title
active=true
status=ACTIVE
```

Không được chỉ lấy `title` và bỏ `name` mà không báo lỗi: V1 và V2 sẽ đọc **tên khác nhau**. Reader V2 reject, để hệ có thể quarantine/repair theo chính sách có audit.

### 13.5. Unknown schema version

Nếu thấy `schemaVersion=3`, decoder V2 **reject** vì chưa biết semantics của V3. Reader V1 có thể bỏ qua marker nhưng đó **không bảo đảm** nó hiểu những kiểu dữ liệu mới; khả năng parse khác khả năng hiểu đúng business logic.

## 14. Backfill idempotent khác migration dữ liệu nhiều bảng

Trong lab:

```text
Stored(revision=10, V1)
    |
    | read + decode + encodeDual
    v
Stored(revision=11, V2 dual)
```

Retry:

```text
Stored(revision=11, V2 dual)
    |
    | target == current
    v
không đổi
```

Nếu nhiều worker cùng xử lý ID, chỉ một CAS update thành công. Worker thua đọc lại và không cập nhật trùng.

Nhưng khi source có:

```text
courses
lessons
enrollments
prerequisite edges
analytics projections
```

CAS một row không tự bảo vệ các quan hệ xuyên bảng. Cần transaction/consistent snapshot và kiểm thử foreign keys/invariants.

### 14.1. Tình huống writer V1 full replace

Sau dual-write, một writer V1 có thể tiếp tục:

```text
UPDATE whole record:
  courseId=42
  name=DOP updated
  active=true
```

Nó xóa `title`, `status`, `locale`, extensions nếu storage áp **full replacement**. Reader V2 có thể rơi về V1 default, làm mất `en-US` và metadata.

Hướng giải quyết:

- Chuyển quyền ghi về một **authoritative writer**.
- Cho old clients gửi commands qua adapter mới.
- Nếu dùng patch, chỉ thay fields hợp lệ trong transaction, giữ unknown fields.
- Yêu cầu expected revision trong điều kiện ghi, reject stale updates.
- Khóa các feature V2-only cho tới khi đã loại old writers.
- Theo dõi tỷ lệ record quay từ V2 về V1.

### 14.2. Vì sao không tự cho `ON CONFLICT DO NOTHING`?

Nếu cùng ID có payload khác, bỏ qua conflict sẽ giữ dữ liệu cũ mà không báo. Phải phân biệt:

```text
same identity + same payload    -> idempotent repeat
same identity + new revision    -> valid update with checks
same identity + conflicting data -> reject/reconcile
```

Không biến conflict thành im lặng để migration báo 100% thành công.

## 15. Chiến lược triển khai: expand → migrate → contract

Một triển khai schema an toàn thường **không chuyển mọi thành phần trong cùng một thời điểm**. Trong thời gian rolling deployment, có thể có đồng thời:

```text
V1 API nodes
V2 API nodes
V1 background jobs
V2 migration workers
V1 events đang nằm trong queue
V2 consumers
Offline clients chưa cập nhật
```

Vì vậy cần một chuỗi trạng thái có **điều kiện chuyển tiếp**:

```mermaid
flowchart TD
    A[Khảo sát V1 contracts] --> B[EXPAND: thêm schema V2 fields]
    B --> C[Deploy V2 readers đọc cả V1 và V2]
    C --> D[Chuyển writer về dual-format bridge]
    D --> E[MIGRATE: backfill và đối chiếu]
    E --> F{Đã loại old readers/writers?}
    F -->|Chưa| E
    F -->|Rồi| G[Enable V2-only và trạng thái mới]
    G --> H[Quan sát và kiểm chứng]
    H --> I[CONTRACT: bỏ aliases V1]
```

Sơ đồ thể hiện **một kế hoạch tham khảo**, không phải cam kết rằng mọi loại storage cần đúng thứ tự deploy. Đặt ranh giới reader/writer thực tế vào kế hoạch và kiểm tra các tương tác trước khi cutover.

### 15.1. EXPAND: bổ sung schema nhưng chưa xóa cái cũ

Đầu tiên, mở rộng schema storage để chứa cả:

```text
name, active          legacy columns
title, status, locale new columns
```

Mọi old writer còn hoạt động phải được ngăn **full replace làm mất trường mới**. Điều đó có thể cần service adapter, patch semantics hoặc database trigger có version/semantic validation; không chỉ thêm cột.

**Không nên drop `name/active` ở bước này.**

### 15.2. Deploy reader đọc được hai phiên bản

Các new readers có thể hiểu:

```text
V1 row -> defaults + mapping -> CourseV2
V2 dual -> validate aliases -> CourseV2
```

Ở thời điểm này, new readers hoạt động được trên dữ liệu chưa backfill. Đây là **khả năng đọc ngược**; không có nghĩa new writers đã có thể ghi bất kỳ trạng thái nào.

### 15.3. Chuyển writer qua một bridge có thẩm quyền

Trước khi bật new fields có nghĩa vụ giữ bền, cần quyết định ai là **authoritative writer**.

Một phương án:

```text
V1 client ----> command adapter ----\
                                      \
                                       V2 owner -> durable commit
                                      /
V2 client --------------------------/
```

Owner đọc revision hiện tại, validate command, cập nhật canonical V2, sinh legacy aliases khi còn V1 readers và commit với optimistic concurrency/transaction.

Không để client V1 full replace bản ghi mới mà không giữ unknown fields.

### 15.4. MIGRATE: backfill theo lô có checkpoint

Chuyển những bản ghi V1 cũ thành V2 dual-format, theo ID hoặc partition/batch có khả năng retry.

```text
Read stable source at revision R
  -> decode V1
  -> encode dual
  -> validate V1 + V2 reads
  -> CAS/transactional write if revision R unchanged
  -> checkpoint after durable commit
```

Nếu CAS thất bại, đọc lại source mới; không ghi target từ snapshot đã cũ. Nếu bản ghi đã được migrate, công việc lặp lại phải là no-op.

**Không coi “đã duyệt tới ID 5000” là đã commit toàn bộ IDs trước đó** nếu có lỗi từng phần, partition hoặc retry chưa hoàn tất.

### 15.5. Shadow read và đối chiếu dữ liệu

Trước khi chuyển production reads sang V2, có thể chạy song song:

```text
request -> V1 view -> response cho client
       \-> V2 view -> canonical diff
```

Không để shadow path tạo side effect; giới hạn tài nguyên để tránh nhân đôi tải vô hạn. So dữ liệu trong **cùng snapshot/version**, nếu không, khác biệt do cập nhật diễn ra giữa hai read có thể bị nhận nhầm là lỗi migration.

### 15.6. Cutover và bật tính năng mới

Chỉ chuyển sang V2-only writer và `ARCHIVED` khi:

- Không còn V1 readers cần đọc các bản ghi V2-only.
- Không còn V1 writers có thể làm mất V2 fields.
- V1 event consumers/queue backlog đã được giải quyết theo policy.
- Backfill đã hoàn tất và được đối chiếu.
- Error/mismatch/retry metrics trong ngưỡng được chấp nhận.
- Rollback strategy vẫn hiểu dữ liệu mới hoặc chính thức chấp nhận migration một chiều.

**Bật enum mới là một thay đổi business capability**, khác với chỉ thêm column.

### 15.7. CONTRACT: bỏ schema cũ

Sau thời gian quan sát, xóa các aliases `name/active` hoặc các đường đọc/ghi V1 nếu không còn cần.

**Không contract khi còn job cũ chạy theo lịch hằng tuần** hoặc ứng dụng mobile offline có thể gửi payload V1. Cần inventory consumer đầy đủ, không chỉ nhìn những pod đang chạy.

## 16. Ví dụ schema SQL và tính nguyên tử

Giả sử PostgreSQL có bảng V1:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    name TEXT NOT NULL,
    active BOOLEAN NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0
);
```

Ở giai đoạn expand:

```sql
ALTER TABLE courses
    ADD COLUMN title TEXT,
    ADD COLUMN status TEXT,
    ADD COLUMN locale TEXT;
```

Ở đây **các cột mới tạm nullable** để dữ liệu V1 chưa migrate tiếp tục tồn tại. Tùy hệ và phiên bản database, online DDL, khóa bảng, index build và replication lag cần được kiểm tra riêng.

### 16.1. Đọc canonical trong giai đoạn chuyển tiếp

Một query minh họa:

```sql
SELECT
    course_id,
    COALESCE(title, name) AS canonical_title,
    COALESCE(
        status,
        CASE WHEN active
             THEN 'ACTIVE'
             ELSE 'PAUSED'
        END
    ) AS canonical_status,
    COALESCE(locale, 'vi-VN') AS canonical_locale,
    revision
FROM courses
WHERE course_id = :id;
```

**Điểm yếu:** `COALESCE` che được sự thiếu field nhưng **không phát hiện alias drift**. Nếu `title <> name`, query chọn `title` mà không báo. Ở domain layer hoặc validator, vẫn cần kiểm tra consistency.

### 16.2. Backfill một row với revision guard

Ví dụ có thể dùng statement tương đương:

```sql
UPDATE courses
SET
    title = name,
    status = CASE WHEN active
                  THEN 'ACTIVE'
                  ELSE 'PAUSED'
             END,
    locale = COALESCE(locale, 'vi-VN'),
    revision = revision + 1
WHERE course_id = :id
  AND revision = :expected_revision
  AND title IS NULL
  AND status IS NULL;
```

Trước khi dùng production, hãy kiểm tra:

- Hợp đồng update `revision` của **tất cả** writers.
- Có row đang ở trạng thái backfill từng phần không?
- `title` đã có nhưng `status` còn null có cần quarantine không?
- Old writer còn ghi name/active sau backfill không?
- Đủ constraint, transaction, retry/backoff chưa?
- Row count `0` do missing, đã migrated hay conflict? Không xem tất cả là success.

Nếu dữ liệu đang được cập nhật, cần đảm bảo **transaction snapshot + CAS** phù hợp. SQL này chỉ minh họa một bước, không phải một quy trình production hoàn chỉnh.

### 16.3. Dual writer SQL phải cập nhật cùng một transaction

Ví dụ cập nhật title/status trong giai đoạn chỉ cho `ACTIVE` và `PAUSED`. Trường boolean `active` được tính từ `:new_status` bằng biểu thức `CASE` tường minh, tránh sự mơ hồ giữa phép gán và so sánh:

```sql
UPDATE courses
SET
    name = :new_title,
    title = :new_title,
    active = CASE WHEN :new_status = 'ACTIVE'
                  THEN TRUE ELSE FALSE END,
    status = :new_status,
    locale = :new_locale,
    revision = revision + 1
WHERE course_id = :id
  AND revision = :expected_revision
  AND :new_status IN ('ACTIVE', 'PAUSED');
```

Đây là **mẫu SQL minh họa**, không phải một câu lệnh đã được thực thi trên database thật. Nó còn phụ thuộc DB driver, cách bind named parameters và validation tầng ứng dụng. Một update count bằng 0 cần xử lý missing/conflict/invalid status, không coi là đã ghi.

### 16.4. Constraint chỉ siết sau khi dữ liệu đã đúng

Khi không còn bản ghi V1 chưa backfill:

```sql
ALTER TABLE courses
    ADD CONSTRAINT valid_status
    CHECK (status IN (
        'ACTIVE', 'PAUSED', 'ARCHIVED'
    ));
```

Sau đối chiếu, có thể đặt `NOT NULL` cho các cột V2 và bỏ cột V1 trong giai đoạn contract. Thời điểm phải tính đến old readers/writers và chiến lược deployment, không chỉ kiểm `COUNT(*) WHERE status IS NULL = 0`.

### 16.5. Transaction và dữ liệu ngoài DB

Một SQL transaction cập nhật row và một message gửi lên queue **không tự atomic với nhau**. Nếu cần cập nhật read projection/search index, có thể dùng transactional outbox:

```text
transaction:
  UPDATE authoritative course row
  INSERT outbox event with eventId + revision
commit

relay:
  publish outbox event

consumer:
  deduplicate eventId
  apply monotonic revision rule
  update projection
```

Consumer phải chịu duplicate delivery, reorder/gaps và tombstones theo protocol. Đây là thiết kế mở rộng, không được cung cấp bởi CAS map trong Java.

## 17. Di trú theo batch: checkpoint và retry

Ví dụ một triệu courses, mỗi batch gồm tối đa 500 IDs:

```text
batch 1: IDs 1..500
batch 2: IDs 501..1000
...
```

Nếu IDs rời rạc hoặc nhiều tenants, chia theo partition và **stable cursor** thay vì giả định ID liên tục.

Một mẫu workflow:

```text
for each partition:
    load next batch from stable checkpoint
    for each course:
        read current revision
        convert with version-aware codec
        compare expected contract
        CAS update or classify conflict
    persist per-item outcomes
    only advance contiguous completed checkpoint
```

### 17.1. Kết quả theo từng item

Nên có các trạng thái:

| Trạng thái | Ý nghĩa | Bước tiếp |
| --- | --- | --- |
| `MIGRATED` | Ghi thành công vào schema mới | Checkpoint |
| `ALREADY_CURRENT` | Bản ghi đã đúng, retry no-op | Checkpoint |
| `CONFLICT_RETRYABLE` | Revision đổi trong lúc ghi | Đọc lại có backoff |
| `INVALID_DATA` | Sai enum/ID/alias | Quarantine/repair |
| `UNKNOWN_COMMIT` | Client không nhận được ACK | Re-read; không phát lại side effect mù |
| `PERMANENT_FAILURE` | Hợp đồng không cho chuyển | Escalate, không bỏ qua |

Chỉ checkpoint “đã hoàn tất” khi tình trạng item được xử lý theo policy. Nếu một ID lỗi không thể repair, có thể cách ly và ghi một **exception list có owner**, nhưng không được báo 100% migrated nếu thiếu ID.

### 17.2. Vì sao cần quota?

Backfill tăng tải lên DB và network; có thể ảnh hưởng user traffic. Giới hạn:

```text
maxRowsPerBatch
maxBytesPerBatch
maxInFlightBatches
maxOutstandingTransactions
maxRetries
maxRetryAge
targetDBCpu / replicationLag / errorBudget
```

Không dùng một batch lớn vô hạn để tìm throughput tối đa rồi làm production timeout.

### 17.3. Idempotency khi mất ACK

Một batch đã commit nhưng mất ACK có thể được retry. `UPSERT` theo ID chưa đủ nếu payload khác:

```text
same ID + same revision/operation -> idempotent
same ID + conflicting payload    -> conflict
```

Kết quả phải có thể xác minh theo revision, commit receipt hoặc row contents. Tránh `ON CONFLICT DO NOTHING` mà không kiểm semantic equality.

## 18. CDC và vấn đề backfill khi source đang thay đổi

Trong service đang chạy, một lần copy không đảm bảo bắt kịp source nếu có updates sau snapshot.

Một kế hoạch:

```text
S0: lấy source snapshot tại checkpoint C0
B1: backfill toàn bộ rows as-of C0
B2: consume changes sau C0 theo commit order
B3: apply idempotent changes đến checkpoint C1
B4: validate target/current source có cùng logical state
B5: switch readers hoặc authoritative writers
```

**Không dùng “đã nhìn thấy event mới nhất” thay cho “đã xử lý liên tục tới checkpoint đó”** nếu các event có thể đến lệch thứ tự.

### 18.1. Schema version khác commit order

Một event có `schemaVersion=2` không chắc mới hơn event `schemaVersion=1`: V1 writer có thể còn chạy và phát dữ liệu cũ sau một V2 event.

Version of schema chọn decoder; order của logical events cần revision, sequence hoặc transaction log offset có nghĩa phù hợp.

### 18.2. Duplicate, reorder và gap

Ví dụ:

```text
eventId=A, revision=10, schemaVersion=1
eventId=C, revision=12, schemaVersion=2
eventId=B, revision=11, schemaVersion=2
eventId=C, revision=12, duplicate
```

Nếu semantics yêu cầu xử lý tuần tự từng revision, projector không thể coi `12` là complete khi chưa thấy `11`; phải buffer/replay/rebuild theo policy.

Nếu trạng thái hỗ trợ **latest complete snapshot** và version thắng theo total order, có thể dùng quy tắc khác, nhưng vẫn phải xử lý conflicts khi cùng version có payload khác.

### 18.3. Delete/tombstone

Nếu source xóa course 42 sau snapshot C0 nhưng trước khi cutover, target phải thấy delete/tombstone. Nếu chỉ backfill rows và update events, course 42 có thể bị **hồi sinh**.

Khi soft-delete, cần cùng semantics cho retention, authorization, foreign keys và projections.

## 19. Shadow read và canonical comparison

Hai phiên bản có shape khác:

```text
V1: courseId, name, active
V2: courseId, title, status, locale
```

Không so raw maps bằng equality rồi báo mismatch, vì nhiều field mới là **thay đổi đã biết**.

### 19.1. Canonical view

Định nghĩa một view cho phép so:

```text
courseId
canonicalTitle
canonicalActiveState (ACTIVE/PAUSED)
locale/default policy
revision/checkpoint
```

Mọi reader được đưa về cùng semantic view theo mapping đã thỏa thuận.

Nếu V2 đã có `ARCHIVED`, **không có canonical legacy state lossless**, nên so theo policy chuyên biệt hoặc exclude các records ấy khỏi giai đoạn còn V1 readers và ghi lý do.

### 19.2. So một snapshot

Một request có thể đọc V1 ở revision 42, V2 ở revision 43. Diff là do source thay đổi trong thời gian giữa hai lần đọc, không nhất thiết do converter sai.

Tốt hơn:

```text
Read source and target as-of same checkpoint C
Compare canonical values for the same entity IDs
```

Nếu hệ eventual consistency, phải ghi allowable lag và chọn cách so theo watermark/checkpoint, không báo lỗi cho mọi mismatch trong cửa sổ đã cho phép.

### 19.3. Những bất biến cần đối chiếu

- Tập course IDs không mất/không trùng.
- `name/title` đúng theo policy.
- `active/status` đúng miền biểu diễn.
- Locale default có provenance.
- Extensions cần bảo toàn còn nguyên.
- Revision không giảm/không bị overwrite.
- Unknown schema không bị silently coerced.
- Phân quyền/tenant scope không đổi.
- Cross-record relations/foreign keys không mất.
- Delete/tombstone đã được áp đúng.

Có thể tạo canonical bytes/hash theo thứ tự ID để so nhanh, nhưng cần cơ chế **drill-down per row** khi hash khác; hash riêng lẻ không giải thích nguyên nhân.

## 20. Rollback: quay code về V1 không luôn khả thi

Giả sử đã bật:

```text
Course 42:
  status=ARCHIVED
  locale=en-US
  name/active aliases đã bị xóa
```

Lúc này binary V1 không còn đủ thông tin để đọc hoặc viết đúng. “Rollback” bằng cách deploy lại V1 **không khôi phục được schema và business semantics**.

### 20.1. Các cấp rollback

**Giai đoạn expand:** thường có thể quay lại old reader nếu vẫn còn legacy fields và writer safety được giữ.

**Giai đoạn dual-format:** có thể quay reader về V1 cho subset `ACTIVE/PAUSED`, nhưng phải đảm bảo old writers không xóa trường V2 mới đã có ý nghĩa.

**Sau V2-only và `ARCHIVED`:** có thể cần **forward fix**, restore có kiểm soát, hoặc downgrade có quy tắc nghiệp vụ được phê duyệt; không mặc định reversibility.

**Sau contract/drop columns:** rollback schema thường khó hơn rollback code, có thể đòi backfill ngược hoặc restoration.

### 20.2. Gate chuyển sang phase không quay ngược dễ dàng

Trước khi bật V2-only:

```text
all V1 readers retired?
all V1 full replace writers retired?
unknown V1 consumers inventoried?
all migrations reconciled?
audit & backup verified?
rollback method explicit?
latency/error budget okay?
```

Nếu chưa có câu trả lời, giữ feature flag ở trạng thái tương thích thay vì bỏ legacy fields quá sớm.

### 20.3. Backups phải được kiểm thử khôi phục

Backup tồn tại không chứng minh có thể restore đúng version và constraints trong thời gian chấp nhận. Bài tập production cần thử restore trong môi trường tách biệt và đo RPO/RTO theo yêu cầu hệ.

## 21. Ma trận kiểm thử tương thích nhiều phiên bản

Dùng ma trận này làm **test plan** trước khi triển khai:

| Test ID | Writer/source | Reader/consumer | Expected |
| --- | --- | --- | --- |
| C01 | V1 legacy | V1 | PASS |
| C02 | V1 legacy | V2 | PASS + default locale |
| C03 | V2 dual ACTIVE | V1 | PASS + cùng title/active |
| C04 | V2 dual PAUSED | V1 | PASS |
| C05 | V2 dual ACTIVE/PAUSED | V2 | PASS + alias validation |
| C06 | V2-only ACTIVE | V1 | REJECT |
| C07 | V2-only ARCHIVED | V2 | PASS |
| C08 | V2 dual ARCHIVED | Writer | REJECT |
| C09 | name != title | V2 | REJECT |
| C10 | active không khớp status | V2 | REJECT |
| C11 | thiếu một alias | V2 | REJECT |
| C12 | status không biết | V2 | REJECT |
| C13 | schemaVersion không biết | V2 | REJECT |
| C14 | thiếu courseId/title/status | V2 | REJECT |
| C15 | courseId <= 0 | Both | REJECT |
| C16 | legacy active=YES | Both | REJECT |
| C17 | `x.*` extension | V2 | PRESERVE |
| C18 | unknown unnamespaced key | V2 | REJECT theo policy lab |
| C19 | duplicate key trong raw text | Parser | REJECT |
| C20 | encode → decode → encode | Codec | CANONICAL |
| C21 | backfill lần 1 rồi retry | Migrator | Revision tăng đúng một lần |
| C22 | 2 workers backfill cùng ID | Migrator | Một commit, một no-op |
| C23 | old full replace sau V2 | Integration | DETECT/REJECT theo policy |
| C24 | source update cạnh tranh | Database CAS | Không lost update |
| C25 | delete trong backfill | CDC | Không hồi sinh record |
| C26 | source v1 + v2 backlog | Consumer | Decode đúng theo schema |
| C27 | reader cùng checkpoint | Shadow diff | Semantic equality |
| C28 | cutover feature `ARCHIVED` | V1 clients | Không còn V1 clients |

### 21.1. Tại sao cần chạy binary cũ thật?

Code `decodeV1()` trong lab bỏ unknown fields theo thiết kế. Nhưng một binary V1 đã phát hành có thể:

- Dùng một JSON schema strict.
- Từ chối marker schemaVersion mới.
- Không chấp nhận enum/field range mới.
- Serialize lại bằng một thư viện loại bỏ unknown fields.
- Có validation khác với code mới.
- Dùng enum ordinal thay vì symbolic names.

Vì vậy các bài kiểm thử compatibility quan trọng phải sử dụng **producer/consumer binaries hoặc fixtures đúng phiên bản đang vận hành**, không chỉ unit test hai functions được viết trong cùng một PR.

## 22. Bổ sung fault injection

Bộ Java test đã bao gồm invalid payloads và hai workers tranh CAS. Khi chuyển sang hạ tầng thật, cần kiểm thử tại nhiều điểm:

```text
F1: Read source snapshot
F2: Generate stable mapping
F3: Write V2 dual target
F4: Commit transaction
F5: Receive ACK
F6: Update checkpoint
F7: Publish CDC/outbox event
F8: Consume event
F9: Update read projection
F10: Switch feature flag
F11: Drop legacy column
```

### 22.1. Failure matrix

| Lỗi | Nguy cơ | Cách quan sát và phục hồi |
| --- | --- | --- |
| Crash trước commit | Một phần staging chưa bền | Rollback transaction/restart |
| Crash sau commit trước ACK | Retry ghi trùng | Idempotent receipt/re-read |
| Crash sau commit trước checkpoint | Replay batch | Stable IDs + CAS/upsert checks |
| CAS conflict | Lost update nếu overwrite mù | Đọc lại revision và retry |
| Duplicate CDC | Double apply counter | Dedup event ID/version |
| Out-of-order CDC | State đi lùi | Sequence gap/version policy |
| Missing delete event | Hồi sinh dữ liệu | Tombstone/reconciliation |
| Old writer full replace | Mất fields V2 | Write gate/patch/monitor |
| Shadow compare khác version | False mismatch | Same checkpoint/watermark |
| V1 reader gặp V2-only | Parse failure | Cutover gate hoặc rollback trước contract |
| V2 `ARCHIVED` gửi V1 | Semantic mismatch | Feature gate và reject |
| Rollback sau drop | Không còn V1 columns | Forward fix/restore có kế hoạch |

### 22.2. Test trường hợp unknown commit

Giả sử client gọi update rồi timeout. Không biết DB đã commit hay chưa.

Sai:

```text
Retry với ID mới
hoặc
gửi lại side effect không có idempotency
```

Đúng hơn:

- Dùng stable entity/operation ID.
- Query commit receipt hoặc revision hiện tại.
- Chỉ retry khi có cơ chế idempotent/reconciliation.
- Không gửi lại email/payment/analytics increment mù.

### 22.3. Stop/resume

Job backfill phải cho phép dừng, khởi động lại từ checkpoint, không bị phụ thuộc vào một Java object identity trong process. Nếu source thiếu stable IDs, phải có bảng mapping bền qua restart; không dùng traversal index làm key.

## 23. Bảo vệ đúng hợp đồng DOP khi thay data layout

Schema migration không chỉ ảnh hưởng JSON/SQL. Nếu dữ liệu khóa học được tối ưu thành **SoA**:

```text
courseIds[]       long
activeFlags[]     boolean
titles[]          String
locales[]         String
```

sang V2:

```text
courseIds[]       long
statusCodes[]     byte/enum
titles[]          String
localeCodes[]     ...
```

cần version mapping của **mọi cột cùng hàng**.

### 23.1. Stable ID khác slot index

`courseId=42` có thể nằm ở `slot=17` trước compact/sort và `slot=9` sau đó. Entity ID phải bền qua migration; slot index có thể đổi.

Một cached `idToSlot` mapping cũ cần invalidation/versioning khi đổi layout. Không dùng `slot` làm persistent foreign key.

### 23.2. Không đổi order lén

Nếu V1 trả course list theo `position`, V2 chuyển sang map theo ID rồi để `HashMap` iteration quyết định output, client có thể thấy thứ tự đổi. Hợp đồng order phải được preserve bằng position/sort keys hoặc tuyên bố một thay đổi API có version riêng.

### 23.3. Đổi enum ordinal là nguy hiểm

Nếu dùng số thứ tự enum:

```text
V1 statusCode=0/1
V2 statusCode=0/1/2
```

một người thêm enum member ở giữa có thể làm `1` đổi nghĩa. Giao thức nên dùng **stable numeric codes hoặc symbolic identifiers**, không tự serialize `enum.ordinal()` khi cần compatibility bền.

### 23.4. SIMD và trường hợp dữ liệu thiếu

Nếu V1 không có `locale`, V2 columnar representation phải có default/validity bitmap theo policy; không bỏ qua rows thiếu locale để kernel chạy nhanh hơn.

Nếu SIMD xử lý batch size không chia hết vector width, tail/remainder paths phải giữ đúng số records; compatibility tests phải so kết quả theo stable ID.

### 23.5. EPC/ECS và component migration

Một ECS có thể dùng `CourseState` như một component; khi V2 thêm trạng thái mới và đổi layout chunk, cần đảm bảo ID-to-slot mapping, archetype migration và snapshot tick đồng nhất.

Một bài đo ECS chỉ quét dữ liệu đã migrate thành công không chứng minh **migrator** đã bảo toàn các quan hệ trong lúc move entity.

## 24. Đo hiệu năng migration: không bỏ correctness

Một job backfill có thể đạt 200.000 rows/s nhưng nếu lỗi 2% IDs bị bỏ qua, đó không phải thành công.

Báo đồng thời:

```text
scanned rows
migrated rows
already-current rows
conflict/retry rows
quarantined rows
unresolved rows
checkpoint/lag
source-target mismatches
throughput rows/s và bytes/s
CPU/GC/RSS
transaction P95/P99
write amplification
```

### 24.1. Số liệu minh họa và giới hạn

Ví dụ **giả định**:

```text
rows read:          1.000.000
migrated:             950.000
already current:       48.000
quarantined:            2.000
```

Một báo cáo chỉ ghi “998.000 rows processed” có thể che **2.000 rows chưa đạt**. Phải ghi cụ thể ID ranges/owners/reasons và quyết định xử lý.

### 24.2. Bố trí batch và memory

Nếu V2 dual-format giữ cả `name` và `title`, payload có thể lớn hơn V1. Trong giai đoạn rolling deployment, còn có:

- Staging tables.
- Secondary indexes.
- Outbox/CDC backlog.
- In-memory V1/V2 caches.
- Double-serialized messages.
- Snapshots/backups.

Peak memory và storage có thể **tăng tạm thời**. Đừng chỉ đo steady-state sau khi drop old fields.

### 24.3. Benchmark nhiều quy mô

Test:

```text
N=100
N=10000
N=1000000
```

với dữ liệu có extension fields, null/missing legacy cases, hot IDs và update contention đại diện. Nếu production phải convert mỗi request, phải tính conversion. Nếu converter chỉ chạy một lần, đánh giá cả tổng thời gian migration và áp lực lên service.

### 24.4. Quan sát tail và backpressure

Một job chạy nhanh có thể đẩy database vào tình trạng query P99 xấu hoặc replication lag cao. Giới hạn concurrent batches theo service error budget, có khả năng pause/resume khi chạm ngưỡng.

**Mục tiêu là migrate chính xác trong ngân sách vận hành**, không phải tối đa hóa raw rows/s bằng mọi giá.

## 25. Bài tập theo checkpoint: tự thực hành từ dễ đến khó

Phần này không yêu cầu sửa trực tiếp source Java trong một lần lớn. Hãy thực hiện từng thay đổi nhỏ, chạy lại bộ assertions và ghi rõ input/output kỳ vọng. Mục tiêu là biết **khi nào một thay đổi schema được chấp nhận và khi nào phải chặn**.

### 25.1. Task A — Ghi lại contract V1

Tạo bảng gồm:

```text
courseId: positive long, stable
name: nonblank string
active: boolean exactly true/false
```

Kiểm thử:

```text
Course ID 42, name="DOP", active=true  -> PASS
Course ID 42, name="", active=true     -> REJECT
Course ID -1, name="DOP", active=true  -> REJECT
active="yes"                            -> REJECT
```

**Điểm cần giải thích:** `Boolean.parseBoolean("yes")` trong Java trả `false`, không ném exception. Nếu dùng nó mà không kiểm tra input literal, dữ liệu không hợp lệ có thể bị biến thành một trạng thái hợp lệ sai nghĩa. Trong lab, `parseActive` chỉ nhận `"true"` hoặc `"false"`.

### 25.2. Task B — Nâng V1 thành V2

Chạy `decodeAny(encodeV1(...))` với:

```text
active=true  -> status=ACTIVE
active=false -> status=PAUSED
```

Xác minh:

- ID không đổi.
- Title bằng name.
- Locale là default theo policy.
- Không có enum value không xác định.
- Mọi extension hợp lệ được giữ.

**PASS:** cả hai trạng thái có mapping dự đoán được, output đúng semantic contract.

### 25.3. Task C — Kiểm thử tương thích ngược

Tạo V2 dual-format `ACTIVE` và `PAUSED`; cho `decodeV1` đọc.

Expected:

```text
V2 dual ACTIVE -> V1 active=true
V2 dual PAUSED -> V1 active=false
```

Thêm `x.importTag`; kiểm tra reader V1 không bị ảnh hưởng theo **hợp đồng tolerant reader của lab**.

**PASS:** không cần thay decoder V1, nhưng phải ghi rõ một reader V1 strict ngoài đời có thể không đạt.

### 25.4. Task D — Kiểm thử điều không thể downgrade

Tạo V2 `ARCHIVED` rồi gọi:

```java
encodeDual(archived);
```

Expected: `IllegalArgumentException`.

Sau đó:

```java
Map<String, String> v2Only =
        encodeV2Only(archived);
```

Expected: `decodeAny` hiểu `ARCHIVED`, còn `decodeV1` reject vì thiếu legacy fields.

**Không sửa bài bằng cách viết `active=false`**; điều đó làm mất sự khác biệt `PAUSED`/`ARCHIVED`.

### 25.5. Task E — Xung đột alias

Tạo V2 dual-format hợp lệ rồi thay:

```text
name="A"
title="B"
```

Tiếp theo thay:

```text
active=false
status=ACTIVE
```

**PASS:** cả hai đều bị từ chối. Giải thích vì sao chọn ưu tiên một field âm thầm sẽ khiến hai phiên bản reader thấy kết quả khác nhau.

### 25.6. Task F — Kiểm thử raw format

Tạo payload:

```text
courseId=42
courseId=43
name=DOP
active=true
```

Expected: parser reject duplicate key.

Tạo một map hợp lệ với keys ở thứ tự tạo khác nhau; `encodeLines` phải tạo cùng canonical text theo **thứ tự sort**, không phụ thuộc iteration order.

**Lưu ý:** serializer dạy học không hỗ trợ giá trị có newline; nếu muốn nâng cấp, phải định nghĩa escaping hợp lệ và test round-trip chuỗi chứa `=`/newline/Unicode.

### 25.7. Task G — Idempotency của backfill

Đưa vào store:

```text
courseId=42
revision=10
wire=V1
```

Gọi backfill hai lần.

Expected:

```text
lần 1: migrated=true, revision=11
lần 2: migrated=false, revision=11
```

Giải thích vì sao retry phải nhận biết trạng thái đã được áp, không được cứ tăng revision hoặc gửi lại side effect.

### 25.8. Task H — Hai worker cùng migrate

Dùng executor hai tasks trên cùng key. Kết quả phải có **một** worker báo migrated, một worker báo already-current; revision chỉ tăng một lần.

Mở rộng:

- Thêm 10 tasks cùng ID.
- Thêm 10 IDs độc lập.
- Thử nhiều lần để quan sát interleavings.
- Kiểm tra record data còn đúng và không mất extension.

**Giới hạn:** test thread race trên một `ConcurrentHashMap` chưa chứng minh transaction database chịu được cross-node race.

### 25.9. Task I — Mô phỏng writer cũ

Tạo V2 dual payload có:

```text
locale=en-US
status=ACTIVE
```

Dùng writer V1 full replace với cùng ID, name/active.

Quan sát `locale` bị mất. Khi V2 reader đọc lại, policy default có thể đặt `vi-VN`; dữ liệu business đã đổi.

Đề xuất hai phương án sửa:

1. Old writer chuyển sang **patch command** tại V2 owner.
2. Old writer bị **chặn full replace**, chỉ được cập nhật qua endpoint version-aware.

Mô tả transaction/version check cần có.

### 25.10. Task J — Mô phỏng cutover sai

Giả sử V1 background job còn đọc một queue cũ nhưng V2 writer đã bỏ `name/active`. Test:

```text
V2-only payload -> V1 decoder -> REJECT
```

Xây checklist trước cutover:

- Liệt kê tất cả consumers theo version.
- Kiểm tra queue backlog + dead-letter/retry streams.
- Có time window cho offline clients.
- Shadow reads/contract tests pass.
- Có rollback path phù hợp.
- Đã chặn old full-replace writes.

### 25.11. Task K — Bắt invalid locale

Thử:

```text
locale=""
locale="invalid"
locale="vi-VN"
locale="en-US"
```

Trong policy đơn giản của lab, hai giá trị cuối hợp lệ; hai giá trị đầu reject. Giải thích vì sao regex `xx-YY` **không đủ để triển khai chuẩn BCP 47 đầy đủ**; khi làm thực cần một parser/validator theo domain và i18n policy.

### 25.12. Task L — Trường mở rộng và dữ liệu không biết

Thêm:

```text
x.auditTag=import-2026
```

Kiểm tra V1→V2 dual→V2-only vẫn giữ extension này.

Thêm:

```text
newCoreField=abc
```

Kỳ vọng V2 reject vì key ngoài namespace `x.*`.

Giải thích lựa chọn **preserve vs reject vs ignore**, và vì sao không nên silently drop một field mà người viết có thể coi là quan trọng.

## 26. Bài tập bổ sung: thay đổi mô hình

### 26.1. Thêm `description` optional

Một yêu cầu muốn V2 có `description`. Hãy thiết kế:

- Field absent khác empty string ra sao?
- Khi V1 không có description, default nào phù hợp?
- Có cần đưa `description` vào dual-format khi reader V1 bỏ unknown?
- Old full-replace writer có làm mất description không?
- Schema version có phải tăng thêm hay không, theo registry policy đang chọn?

Không sửa chương trình trước khi viết compatibility matrix cho field mới.

### 26.2. Đổi ID từ `long` sang `String`

Giả sử V2 muốn `courseId` là UUID string. Hãy xác định:

- Có cần một stable mapping table?
- Những foreign keys/events/indexes nào bị ảnh hưởng?
- Có giữ `legacyCourseId` trong giai đoạn chuyển tiếp không?
- Cách rollback nếu đã tạo UUID-only records?
- Làm sao tránh duplicate logical entities khi backfill retry?

Đây là một thay đổi lớn hơn đổi tên field; không được gọi là widening đơn giản.

### 26.3. Chuyển trạng thái thành code số

Một protocol lưu:

```text
ACTIVE = 10
PAUSED = 20
ARCHIVED = 30
```

Hãy viết codec không dùng `enum.ordinal()`.

Kiểm tra:

- Code chưa biết bị reject hoặc giữ như `UNKNOWN` có hợp đồng.
- Thêm state mới không làm đổi code cũ.
- Old readers không biến `ARCHIVED` thành `PAUSED`.
- Serialization bytes cố định khi order enum trong source đổi.

### 26.4. Chuyển từ record rows sang SoA

Tạo các arrays:

```text
courseIds[]
titleIds[]
statusCodes[]
localeCodes[]
```

Thiết kế `idToSlot` và test:

- Cùng slot là cùng course.
- Sort/swap-remove phải permute đồng bộ.
- Stable ID không đổi khi slot đổi.
- Missing `locale` được xử lý theo schema policy.
- Quét tất cả status có cùng kết quả với canonical Map-ID model.

Không benchmark throughput trước khi các invariants pass.

### 26.5. Bài tập về batch retry

Thêm một `BatchResult`:

```text
MIGRATED
ALREADY_CURRENT
CONFLICT_RETRYABLE
INVALID_DATA
UNKNOWN_COMMIT
```

Giả lập 100 IDs có 2 invalid, 3 revision conflicts và 1 unknown commit. Chỉ advance checkpoint qua những IDs đã được xử lý theo policy; giữ exception ledger để sau này reconcile.

### 26.6. Bài tập CDC

Tạo stream:

```text
revision=7, ACTIVE
revision=9, PAUSED
revision=8, ACTIVE
revision=9, duplicate
revision=10, DELETE
```

Đề xuất policy:

- Có đòi contiguous revisions không?
- Khi gap 8 xuất hiện sau 9, xử lý thế nào?
- Với duplicate revision 9, có cần so payload hash?
- Tombstone version 10 bảo vệ khỏi backfill cũ hồi sinh record ra sao?
- Schema version nào cần để giải mã từng event?

### 26.7. Bài tập rollback không lossless

Một course V2-only đã có `status=ARCHIVED`, `locale=en-US`. Hãy trình bày:

- V1 hiểu được phần nào?
- Vì sao `active=false` không bảo toàn nghiệp vụ?
- Có thể dùng một compatibility adapter read-only không?
- Nếu buộc quay DB về V1, dữ liệu nào phải backup/transform?
- Khi nào **forward fix** an toàn hơn rollback?

## 27. Property-based và metamorphic tests

Ngoài các golden cases, có thể sinh nhiều payloads hợp lệ bằng seed cố định, sau đó kiểm tra những tính chất tổng quát.

### 27.1. Round-trip trên miền V1

Với mỗi `CourseV1` hợp lệ:

\[
\mathrm{decodeV1}(\mathrm{encodeV1}(v))=v
\]

Và:

\[
\mathrm{decodeAny}(\mathrm{encodeV1}(v))
\]

phải tạo một V2 canonical theo mapping `name→title`, `active→ACTIVE/PAUSED`, `locale→vi-VN`.

### 27.2. Round-trip trên miền V2

Với mỗi V2 hợp lệ:

\[
\mathrm{decodeAny}(\mathrm{encodeV2Only}(v))=v
\]

Với `status` trong `{ACTIVE,PAUSED}`:

\[
\mathrm{decodeAny}(\mathrm{encodeDual}(v))=v
\]

Với `ARCHIVED`, `encodeDual(v)` phải **reject**.

### 27.3. Preservation của extensions

Sinh các `x.*` keys hợp lệ và values một dòng. Kiểm tra:

```text
V2 -> encodeDual -> decodeAny
   -> encodeV2Only -> decodeAny
```

giữ nguyên extension map. Nếu bạn quyết định chỉ preserve một subset, hãy viết policy mới và test khác, không âm thầm xóa.

### 27.4. Permutation invariance

Tạo hai maps chứa cùng cặp key/value nhưng ở insertion order khác:

```text
Map A: courseId, title, status, locale
Map B: locale, status, courseId, title
```

`encodeLines(A)` và `encodeLines(B)` phải giống nhau vì serializer sort keys. Đây là kiểm tra tính **deterministic canonical representation** trong phạm vi định dạng bài tập.

### 27.5. Mutation test

Cố tình thay `decodeAny()` thành:

```java
Status wrong = Status.PAUSED; // bất kể active
```

Các test V1 `active=true` phải thất bại.

Cố tình bỏ kiểm tra `name == title`: các test alias-conflict phải thất bại.

Cố tình bỏ CAS và dùng `store.put(...)`: concurrent conflict tests có thể không phát hiện mọi interleaving; cần thêm test có **barrier/latch ép lịch thực thi**, và test database transaction tại hệ thật.

**Một test mạnh nên thất bại khi ta cố tình đưa bug đúng loại mà nó phải bắt.**

## 28. Bảo mật và kiểm soát nguồn dữ liệu

Schema migration thường chạy với quyền đọc/ghi hàng loạt. Một lỗi parser hoặc authorization có thể gây hậu quả lớn hơn một request thông thường.

### 28.1. Tenant key không được biến mất

Nếu course ID chỉ unique trong tenant:

```text
CourseKey(tenantId, courseId)
```

thì cả V1/V2, backfill và CDC phải giữ `tenantId`. Không dùng `courseId=42` toàn cục chỉ vì model lab đang làm một tenant.

### 28.2. Kiểm soát kích thước payload

Một payload chứa hàng triệu unknown keys có thể gây memory exhaustion nếu parser tạo map không giới hạn. `MAX_WIRE_LENGTH` trong lab là một chốt đơn giản; trong production cần giới hạn bytes, số fields, depth, số phần tử và thời gian xử lý.

### 28.3. Trường lạ không được vượt quyền

Một `x.admin=true` chỉ là string extension, **không tự tạo quyền admin**. Nếu một field có quyền truy cập hoặc ý nghĩa nghiệp vụ, nó phải có schema/authorization contract và validation riêng.

### 28.4. Không log raw personal data

Các bài kiểm thử có thể dùng synthetic course titles. Khi chạy migration thật, chỉ ghi entity IDs/tenant scope, schema version, revision, loại lỗi và correlation ID theo policy; dữ liệu nhạy cảm cần masking, retention và quyền truy cập phù hợp.

### 28.5. Dữ liệu đã xóa

Backfill có thể giữ bản sao của course đã bị xóa trong staging, queue hoặc snapshot. Tombstone/reconciliation và retention policy phải áp vào tất cả nơi lưu dữ liệu; đổi schema không tự đáp ứng nghĩa vụ xóa.

## 29. Tự đánh giá: chấm chất lượng lab

Sử dụng thang điểm **100** như một rubric tham khảo.

| Tiêu chí | Điểm tối đa | Điều kiện đạt |
| --- | ---: | --- |
| Schema contract V1/V2, defaults, ID | 15 | Tên/ý nghĩa/constraints rõ |
| Ma trận reader-writer | 15 | Nêu hướng và `ARCHIVED` gap |
| Codecs + canonical parser | 15 | Round-trip, unknown/duplicate policy |
| Negative tests | 15 | Alias, enum, missing, ID, unnamespaced |
| CAS backfill/idempotency | 15 | Retry no-op, conflict không lost update |
| Rollout/rollback | 10 | Expand/migrate/contract, cutover gates |
| CDC/reconciliation | 5 | Revision, tombstone, checkpoint |
| DOP representation integrity | 5 | Stable IDs, mapping, invariants |
| Báo cáo giới hạn/hiệu năng | 5 | Không claim vượt scope |

### 29.1. Điều kiện không được nghiệm thu

Dù tổng điểm cao, **không pass** nếu:

- `ARCHIVED` bị âm thầm đổi thành `PAUSED`.
- V1 và V2 đọc hai tiêu đề khác nhau mà không phát hiện.
- Backfill tạo ID mới cho cùng course.
- Writer V1 còn được full replace dữ liệu mới không kiểm soát.
- Mất record hoặc mất update bị coi là thành công.
- Các bài test chỉ kiểm tra decode không ném exception, không kiểm tra semantic equality.

### 29.2. Checklist bàn giao

Người học nên có:

- File Java 17 và output tự chạy.
- Bảng V1/V2 schema.
- Ma trận reader/writer với phiên bản binary cụ thể trong môi trường thực.
- Golden positive/negative cases.
- Mô tả codec limits.
- Kế hoạch backfill theo revision/checkpoint.
- Mẫu kết quả reconciliation.
- Danh sách blockers trước cutover.
- Rollback/forward-fix policy.
- Kết luận có giới hạn và owner.

## 30. Mẫu báo cáo thực hành

Một báo cáo ngắn có thể dùng:

```text
LAB: SCHEMA MIGRATION V1 -> V2

Logical entity:
  Course, stable courseId

Schema:
  V1: courseId, name, active
  V2: courseId, title, status, locale

Compatibility:
  V1 writer -> V2 reader: PASS with default
  V2 dual ACTIVE/PAUSED -> V1 reader: conditional PASS
  V2-only -> V1 reader: FAIL
  ARCHIVED -> V1 semantics: UNSUPPORTED

Correctness:
  stable ID checked
  alias consistency checked
  locale default policy explained
  unknown field policy explained
  duplicate keys rejected

Backfill:
  storage revision CAS
  retry idempotent
  concurrent key ownership tested
  checkpoints/CDC plan specified

Deployment:
  phase: EXPAND / MIGRATE / CUTOVER / CONTRACT
  old readers: inventory complete or pending
  old writers: gated or pending
  rollback boundary: documented

Evidence:
  Java build/run output: attach actual result
  raw migration/reconciliation logs: attach actual result
  environment: JDK/DB/driver build
  unresolved violations: list IDs/categories

Decision:
  READY / INCONCLUSIVE / BLOCKED

Limits:
  what the lab does not prove
```

Đừng điền `PASS` khi chưa chạy assertions hoặc chưa có bằng chứng của môi trường triển khai thật. **Không đồng nhất “mã mẫu đã được viết” với “migration production đã được nghiệm thu”.**

## 31. Những sai lầm thường gặp

**1 — Xóa `name` ngay khi thêm `title`.** Reader V1 sẽ thiếu field.

**2 — Đổi `active` thành enum mà không định nghĩa semantics.** Không biết `ARCHIVED` là gì với V1.

**3 — Dùng `active=false` cho cả `PAUSED` và `ARCHIVED` rồi gọi lossless.** Mất thông tin nghiệp vụ.

**4 — Cho rằng tất cả V1 readers bỏ unknown fields.** Có thể strict.

**5 — Cho rằng đọc được nghĩa là writer cũ ghi an toàn.** Full replace xóa V2 fields.

**6 — Dùng `schemaVersion` làm revision.** Không chống lost update.

**7 — Coi record revision là schema version.** Dùng sai decoder.

**8 — Gán ID mới cho row đã có ID ổn định.** Mất foreign keys/references.

**9 — Dùng traversal order làm ID khi backfill retry.** Tạo duplicate logical entity.

**10 — Bỏ qua payload `schemaVersion=3` với assumption V2.** Có thể hiểu sai semantics.

**11 — Dùng `Boolean.parseBoolean` mà không kiểm literal.** Giá trị `"yes"` trở thành false.

**12 — Không kiểm tra `name/title`.** Two-reader drift.

**13 — Không kiểm tra `active/status`.** Business-state drift.

**14 — Chọn first-wins/last-wins cho duplicate keys.** ID/status ambiguity.

**15 — Mặc định locale vô căn cứ.** Data quality bị thay đổi âm thầm.

**16 — Không giữ unknown fields khi writer phải preserve chúng.** Mất metadata.

**17 — Tin `Map.copyOf` deep-copy mutable payloads.** Alias vẫn mutate state.

**18 — Chỉ test một happy path ACTIVE.** Bỏ PAUSED/ARCHIVED/invalid states.

**19 — Rollout new writer trước khi readers hỗ trợ.** Phá rolling deployment.

**20 — Bật feature ARCHIVED khi còn V1 consumers.** Semantic incompatibility.

**21 — Xóa legacy aliases khi queue còn V1 events/jobs.** Delayed consumer failure.

**22 — Backfill không có revision predicate.** Lost update.

**23 — Retry batch tự tạo key mới.** Non-idempotent duplication.

**24 — `ON CONFLICT DO NOTHING` mà không kiểm payload.** Nuốt corruption.

**25 — Coi checkpoint đã quét là đã commit.** Bỏ unresolved rows.

**26 — Bỏ delete/tombstone khi replay.** Hồi sinh dữ liệu.

**27 — Gộp event schema version và commit order.** Xử lý sai chronology.

**28 — So V1/V2 của hai checkpoints khác nhau.** False mismatch.

**29 — So raw maps thay vì canonical semantic view.** False mismatches do fields bổ sung.

**30 — Chỉ đếm số rows, bỏ identity/fields/edge validation.** Không bắt sai dữ liệu.

**31 — Dùng một rollback flag sau khi data chỉ còn V2.** Old reader có thể không chạy.

**32 — Tăng throughput bằng cách bỏ validation.** Nhanh nhưng sai.

**33 — Đo migration chỉ với 100 rows.** Không thấy peak storage/memory/lock pressure.

**34 — Quên ngân sách query P99 trong lúc backfill.** Có thể ảnh hưởng người dùng.

**35 — Tối ưu SoA nhưng không giữ các cột đồng bộ.** Slot/ID mismatch.

**36 — Dùng `enum.ordinal()` làm mã bền.** Reorder enum làm đổi nghĩa.

**37 — Dùng một parser toy cho dữ liệu untrusted production.** Thiếu quota/escaping/authentication.

**38 — Log toàn payload chứa PII.** Lộ dữ liệu.

**39 — Không kiểm thử binary reader/writer cũ thật.** Ma trận chỉ là giả định.

**40 — Tuyên bố “compatible” mà không ghi hướng và miền giá trị.** Kết luận không kiểm chứng được.

## 32. Câu hỏi tự kiểm tra

1. Schema V1 và V2 trong lab có những trường nào?
2. Vì sao `courseId` phải giữ ổn định?
3. Schema version khác entity revision như thế nào?
4. Backward compatibility là hướng writer–reader nào?
5. Forward compatibility là hướng nào?
6. Vì sao `V1 writer → V2 reader` tương đối dễ hỗ trợ trong lab?
7. Điều kiện gì khiến `V2 dual → V1 reader` hoạt động?
8. Nếu reader V1 strict với unknown keys, kết quả đổi ra sao?
9. Vì sao V2-only không thể được reader V1 giải mã?
10. `ACTIVE` và `PAUSED` có mapping V1 như thế nào?
11. Vì sao `ARCHIVED` không thể downgrade lossless?
12. Nếu old reader parse `active=false`, có biết course là `PAUSED` hay `ARCHIVED` không?
13. Vì sao không được bật `ARCHIVED` trước khi loại V1 consumers?
14. Vì sao thêm default locale có thể làm đổi dữ liệu?
15. Alias `name/title` phải có invariant gì?
16. Alias `active/status` phải có invariant gì?
17. Reader V1 bỏ unknown fields có bảo đảm writer V1 giữ chúng không?
18. Vì sao `decodeAny` reject unknown schema version?
19. `Map.copyOf` có đảm bảo thứ tự iteration không?
20. Vì sao serializer sort keys?
21. Duplicate keys trong raw payload có nguy hiểm gì?
22. Parser `key=value` của lab còn những giới hạn nào?
23. Vì sao nên dùng serialization library chuẩn ở production?
24. Extension keys `x.*` được giữ trong những bước nào?
25. Vì sao một field ngoài namespace bị reject?
26. Khi nào missing field khác default hợp lệ?
27. Backfill dùng CAS để tránh lỗi gì?
28. Khi CAS thất bại, migrator nên làm gì?
29. Vì sao retry lần hai không tăng revision?
30. Hai workers migrate cùng ID nên cho bao nhiêu commits?
31. CAS một map entry có bảo vệ nhiều bảng không?
32. Vì sao `ON CONFLICT DO NOTHING` chưa đủ cho data integrity?
33. Chuyển từ EXPAND sang MIGRATE cần chuẩn bị gì?
34. Vì sao CONTRACT phải xảy ra sau khi old consumers biến mất?
35. Một writer V1 full replace có thể làm mất field gì?
36. Làm sao ngăn old writer xóa dữ liệu mới?
37. Shadow read nên so theo snapshot/checkpoint như thế nào?
38. Có thể kiểm tra migration chỉ bằng row counts không?
39. CDC duplicate và out-of-order được xử lý thế nào?
40. Vì sao delete/tombstone quan trọng trong backfill?
41. Schema version có cho biết event nào được commit trước không?
42. Khi nào rollback code không thể rollback data?
43. Tại sao các phép chuyển đổi V1→V2 và V2→V1 có thể không đối xứng?
44. ECS/SoA migration cần giữ invariant theo ID/slot gì?
45. Vì sao không dùng `enum.ordinal()` làm wire code bền?
46. Những metric nào cần theo dõi khi backfill quy mô lớn?
47. Tại sao benchmark migration phải báo P95/P99 service và GC/memory?
48. Cần kiểm tra binary V1 thật vì sao?
49. Khi nào một bài lab được đánh giá là INCONCLUSIVE thay vì PASS?
50. Một kết luận về compatibility nên ghi hướng, miền dữ liệu và giới hạn nào?

## 33. Tổng kết

**Di trú lược đồ dữ liệu qua hai phiên bản và kiểm tra tương thích** không chỉ là viết một hàm đổi tên trường. Nó là việc duy trì **ý nghĩa, định danh, quan hệ và khả năng đọc/ghi dữ liệu** khi nhiều phiên bản ứng dụng cùng hoạt động. Trong lab, `name → title` có thể bảo toàn dữ liệu; `active → ACTIVE/PAUSED` có mapping xác định; nhưng `ARCHIVED` cho thấy có thay đổi **không thể dịch ngược lossless**.

Cách làm đáng tin là **định nghĩa contract trước**, xây ma trận writer–reader theo từng phiên bản và miền dữ liệu, viết decoder version-aware và writer dual-format có giới hạn, rồi kiểm thử **round-trip, unknown fields, alias conflicts, duplicate keys, missing fields, enum expansion**. Khi backfill, cần stable IDs, revision/CAS, idempotency, checkpoint và bảo vệ cập nhật concurrent; khi triển khai thật, còn cần một authoritative writer, CDC/outbox, reconciliation, cutover gates và rollback/forward-fix policy.

Theo tư duy **DATA_ORIENTED_PROGRAMMING**, record sets, immutable snapshots, SoA/ECS hay xử lý theo lô đều hưởng lợi từ một hợp đồng dữ liệu tường minh và các bước chuyển đổi có thể kiểm chứng. Tối ưu locality hoặc serialization không có giá trị nếu làm mất state, đổi identity hay khiến old clients hiểu sai dữ liệu. **Migration thành công khi mỗi phiên bản được phép hoạt động đều đọc/ghi đúng trong phạm vi đã cam kết, dữ liệu không bị mất, các phép đo/kiểm thử tái lập được và quá trình loại bỏ schema cũ diễn ra có kiểm soát.**
