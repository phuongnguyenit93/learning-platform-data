# Kiểm kê mô hình hiện có và các phép xử lý thường chạy

Trong **DATA_ORIENTED_PROGRAMMING**, thay đổi thiết kế không bắt đầu bằng việc chuyển mọi class thành mảng, viết ECS hoặc thêm SIMD. Điểm xuất phát là hiểu **dữ liệu đang được biểu diễn như thế nào, ai sở hữu nó, những thao tác nào thật sự diễn ra và thao tác nào chi phối chi phí hệ thống**. Một mô hình hướng đối tượng có thể rất phù hợp cho màn hình quản trị, nhưng một truy vấn chạy hàng triệu lần mỗi giờ có thể chỉ cần hai trong số hàng chục trường của mỗi object. Ngược lại, một phép xử lý có vẻ nóng trên CPU có thể chỉ chiếm phần nhỏ tổng độ trễ vì chờ database hoặc mạng.

**Kiểm kê mô hình hiện có và các phép xử lý thường chạy** là giai đoạn tạo **bản đồ hiện trạng có bằng chứng** trước khi chuyển sang thiết kế lấy dữ liệu làm trung tâm. Bản đồ đó ghi rõ: loại bản ghi, hợp đồng dữ liệu, quan hệ, khóa định danh, đường đọc/ghi, vòng đời tham chiếu, tần suất truy vấn, mẫu truy cập bộ nhớ, giới hạn tài nguyên, các bất biến và khả năng kiểm thử. Mục tiêu không phải chê mô hình cũ, mà là tránh chuyển đổi theo cảm tính, thay sai ranh giới trách nhiệm hoặc tối ưu thứ không đáng kể.

Bài thuộc chương **Chuyển đổi thiết kế** của module **DATA_ORIENTED_PROGRAMMING**. Ta sẽ khảo sát một pipeline sự kiện học tập, dùng bảng kiểm kê và ma trận tác vụ để tìm ứng viên chuyển đổi; xây ví dụ Java 17 giữ cùng kết quả nghiệp vụ giữa mô hình object và một projection dữ liệu theo cột; cuối cùng thiết kế lộ trình triển khai an toàn, có đối chứng về tính đúng, bộ nhớ, locality, xử lý theo lô, ECS và SIMD.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Lập danh mục **nguồn dữ liệu, kiểu bản ghi, khóa, quan hệ và phiên bản schema** của một phạm vi nghiệp vụ cụ thể.
- Ghi rõ **quyền sở hữu, tính mutable, aliasing, thời gian sống và thời điểm công bố** cho mỗi cấu trúc được chia sẻ.
- Kiểm kê các phép đọc, ghi, lọc, join, group, cập nhật và serialize theo **tần suất, kích thước, trường sử dụng và điều kiện tải**.
- Phân biệt **đường chạy thường xuyên (hot path)** với thao tác hiếm nhưng có yêu cầu độ trễ hoặc tính đúng đặc biệt.
- Xây **ma trận tác vụ × trường dữ liệu**, tìm field nóng/lạnh, quét tuần tự, lookup ngẫu nhiên, pointer chasing và điểm cần materialize.
- Đọc bằng chứng từ metrics, tracing, JFR/JMC và benchmark mà không coi một số liệu riêng lẻ là nguyên nhân.
- Xác định phép tính có thể chuyển sang **projection theo cột hoặc xử lý batch**, và những thao tác vẫn cần mô hình nghiệp vụ đầy đủ.
- Viết baseline Java 17 và biến thể projection cho **cùng input logic, cùng kết quả**, đồng thời tách chi phí xây projection khỏi kernel.
- Lập kế hoạch chuyển đổi **từng bước**, có shadow comparison, rollback, schema version và các tiêu chí kết thúc có thể kiểm chứng.
- Tránh sửa mô hình rộng trước khi biết lợi ích, rủi ro dữ liệu và các tác động đến ECS/SIMD/concurrency.

## 2. Phân biệt ba câu hỏi trước khi thay thiết kế

Một nhóm thường nói: “Lớp `LearningEvent` có nhiều trường; chuyển hết sang SoA sẽ nhanh hơn.” Phát biểu này bỏ qua ba câu hỏi khác nhau:

1. **Bài toán đúng là gì?** Mỗi sự kiện có danh tính, thời điểm, khóa học, thời lượng và metadata nào? Sự kiện trùng, sai hoặc đến muộn phải xử lý ra sao?
2. **Workload thực sự làm gì?** Hệ thống thường tính tổng theo khóa học, lọc theo thời gian, dựng trang chi tiết, cập nhật trạng thái hay truy vấn lịch sử? Mỗi việc dùng những trường nào?
3. **Chi phí nằm ở đâu?** Truy cập DRAM, cấp phát object, parse JSON, lookup map, lock, GC, I/O, network hay tạo kết quả cho client?

Một chuyển đổi thiết kế đúng phải trả lời đủ cả ba. Chỉ khi phép toán, dữ liệu và nút thắt đã rõ, ta mới cân nhắc liệu thay cấu trúc dữ liệu có thể tạo cải thiện đáng kể **mà vẫn giữ hợp đồng nghiệp vụ**.

### Ví dụ cùng dữ liệu, nhiều yêu cầu

Giả sử một sự kiện học tập chứa:

```text
LearningEvent
├── eventId            : ID sự kiện
├── studentId          : ID người học
├── courseId           : ID khóa học
├── occurredAt         : instant UTC
├── durationMs         : thời lượng theo mili giây
└── attributes         : các thuộc tính phụ (clientType, source...)
```

**Báo cáo tổng thời lượng theo khóa học** chỉ cần `courseId` và `durationMs`. **Tra cứu lịch sử của một người học** cần `studentId`, `occurredAt`, `eventId` và có thể cần cả `attributes`. **Audit** cần bản ghi gốc, nguồn gửi, schema version và dấu vết việc cập nhật. Không có một layout nào mặc nhiên tối ưu mọi tác vụ.

## 3. Phạm vi kiểm kê và sản phẩm cần tạo

Nên giới hạn một lượt kiểm kê trong **một luồng nghiệp vụ rõ ràng**, ví dụ “từ lúc nhận sự kiện tới lúc công bố summary”, thay vì cố kiểm kê cả công ty trong một bảng khổng lồ.

Các sản phẩm tối thiểu:

| Sản phẩm | Nội dung cần có | Dùng để quyết định |
| --- | --- | --- |
| **Danh mục thực thể/bản ghi** | Tên loại, ý nghĩa, schema, kiểu và field | Những gì có thể đổi/không được đổi |
| **Sơ đồ nguồn–đích** | API, broker, database, cache, file, dashboard | Ranh giới nào giữ version/ownership |
| **Ma trận tác vụ** | Người gọi, tần suất, dữ liệu đọc/ghi, chi phí | Tác vụ nào là ứng viên ưu tiên |
| **Ma trận trường nóng/lạnh** | Trường nào được truy cập cùng nhau | Nên xây projection hoặc phân cột gì |
| **Bảng quyền sở hữu** | Ai tạo, ai sửa, ai giữ, ai release | Ngăn aliasing và retention |
| **Baseline correctness** | Golden inputs/outputs, bất biến, lỗi biên | Chứng minh sau chuyển đổi vẫn đúng |
| **Baseline hiệu năng** | Throughput, p95/p99, CPU, allocation, memory, I/O | Có nút thắt liên quan tới dữ liệu không |
| **Sổ giả thuyết/rủi ro** | Thay đổi nào có thể giúp, điều kiện bác bỏ | Tránh viết lại trước khi đo |

Lập **danh mục thiết kế** khác với chỉ liệt kê tên class từ IDE. Một lớp `Batch` có thể chứa chỉ một `List<Event>`, nhưng nếu `Batch` nằm trong queue không giới hạn thì **vòng đời và số lượng instance** quan trọng hơn số field của nó.

## 4. Bước 1 — Vẽ đường đi của dữ liệu trước khi đọc code nóng

Xét pipeline:

```mermaid
flowchart LR
    A["HTTP / message broker"] --> B["Decoder + schema validation"]
    B --> C["LearningEvent objects"]
    C --> D["Queue / batch buffer"]
    D --> E["Aggregator"]
    E --> F["Summary store / cache"]
    C --> G["Audit / raw event storage"]
    F --> H["Dashboard / API"]
```

Với mỗi mũi tên, hãy hỏi:

- **Dữ liệu có đổi hình dạng không?** JSON → object, object → mảng số, row → summary.
- **Có tạo bản sao không?** Deep copy, shallow copy, view dùng chung buffer hay chuyển quyền sở hữu?
- **Schema được kiểm tra ở đâu?** Số nguyên lớn, thời gian, `null`, ID và đơn vị đo có được chuẩn hóa?
- **Có hàng đợi không?** Cần biết số item/batch đang chờ, retry và backpressure.
- **Có ghi ra ngoài không?** Database/file/broker có transaction, checkpoint, durability và idempotency như thế nào?
- **Dữ liệu sống tới khi nào?** Bản ghi gốc có cần giữ sau khi summary đã commit?

Không cần mở toàn bộ repository để trả lời ngay. Hãy khảo sát **phạm vi tác vụ đã chọn**, phối hợp tài liệu hợp đồng hiện hành với quan sát hệ thống, sau đó mở rộng khi có quan hệ phụ thuộc thực sự.

## 5. Bước 2 — Kiểm kê hình dạng và hợp đồng bản ghi

Một bảng mẫu:

| Trường | Loại logic | Biểu diễn hiện tại | Bất biến cần giữ | Tần suất dùng dự kiến |
| --- | --- | --- | --- | --- |
| `eventId` | ID, không dùng để tính toán | `String` | Không rỗng, định danh ổn định | Audit, dedup |
| `studentId` | ID người học | `String` | Không tự bỏ số 0 đầu, bảo vệ riêng tư | Tra cứu cá nhân |
| `courseId` | Khóa nhóm/join | `String` | Canonical ID, cùng miền so sánh | **Rất cao** khi group |
| `occurredAt` | Instant UTC | `Instant` | Không nhầm event time và receive time | Lọc khoảng/ngày |
| `durationMs` | Số nguyên không âm | `long` | Đơn vị ms, overflow policy | **Rất cao** khi sum |
| `attributes` | Metadata có khóa | `Map<String,String>` | Có thể thiếu; không tự đoán clientType | Audit, phân tích phụ |

Nội dung “rất cao” trong bảng là **giả thuyết theo kịch bản**, chưa phải số liệu production. Khi điều tra một hệ thống thật, thay bằng tần suất và đường xử lý đã đo.

### Cần ghi cả những thứ không có trong type

Một định nghĩa `long durationMs` chưa cho biết:

- Giá trị âm bị từ chối hay là một điều chỉnh hợp lệ?
- Tổng hàng tỷ sự kiện được cộng trong `long` với `Math.addExact`, `BigInteger`, hay chấp nhận wraparound?
- Timestamp được tính nhóm theo ngày **UTC** hay theo múi giờ người học?
- Sự kiện giống `eventId` nhưng được giao hai lần có được tính hai lần không?
- `attributes` có chứa thông tin nhạy cảm cần tránh đưa vào cache/profile/log không?

**Các bất biến ẩn trong code cũ là một phần của mô hình cần kiểm kê.** Nếu chuyển sang bảng nguyên thủy mà bỏ bước validation hoặc dedup, ta đã đổi hành vi nghiệp vụ chứ không chỉ đổi layout.

## 6. Bước 3 — Kiểm kê quan hệ và khóa định danh

Mô hình dữ liệu có thể biểu diễn theo những quan hệ:

```text
Student 1 ── N LearningEvent N ── 1 Course
                       │
                       └── N thuộc tính metadata
```

Những câu hỏi liên quan:

1. Một `studentId` có thể đổi hoặc được tái sử dụng không?
2. Một `courseId` bị xóa thì sự kiện lịch sử có còn tham chiếu hợp lệ?
3. Có cần join với bảng `Course` ở mọi phép tính hay chỉ lúc hiển thị?
4. Cần snapshot tên khóa học **tại thời điểm sự kiện** hay tên khóa học hiện hành?
5. `attributes` là map có schema hay dữ liệu tự do? Có khóa nào thường được lọc?
6. Khi normalized thành nhiều bảng, join key có được index và định nghĩa equality giống nhau không?

Ví dụ, “tên khóa học” là thuộc tính thường thay đổi; nếu đưa tên vào từng sự kiện để tránh join, phải cân nhắc **dữ liệu lịch sử theo thời điểm** và chính sách cập nhật. Việc phi chuẩn hóa không chỉ là một tối ưu tốc độ: nó thay đổi trách nhiệm đồng bộ và vòng đời của dữ liệu.

### Phân biệt khóa logic và vị trí vật lý

Trong mảng, `i = 15` chỉ là **vị trí của hàng hiện tại**, không phải ID bền vững của bản ghi. Khi sort, compact, swap-remove hoặc chuyển archetype, vị trí có thể thay đổi. Hãy giữ ánh xạ `eventId → row` hoặc handle được kiểm chứng nếu các thành phần khác cần định vị bản ghi. Đừng thay một ID có hợp đồng thành một chỉ số nguyên chỉ vì index được truy cập nhanh hơn.

## 7. Bước 4 — Kiểm kê trạng thái mutable và các alias

Một pipeline có thể có nhiều reference tới cùng dữ liệu:

```text
Decoder → List<Event> → BatchQueue → Aggregator
                   └→ DebugRegistry
                   └→ Listener callback
```

Nếu `Event` chứa `byte[]`, `Map` mutable hoặc một view `ByteBuffer`, phải xác định ai được phép ghi ở từng giai đoạn:

| Cấu trúc | Tạo ở đâu? | Owner ghi | Ai còn tham chiếu? | Thời điểm bỏ/đóng |
| --- | --- | --- | --- | --- |
| Buffer nhận byte | I/O decoder | Decoder | Parser, đôi khi view | Sau khi parse/copy hoặc handoff |
| Event đã validate | Decoder | Không ai, nếu immutable | Queue, aggregator, audit | Sau commit/retention policy |
| Batch buffer | Batch builder | Worker đang sở hữu | Queue, consumer | Sau ACK và release lease |
| Partial summary map | Worker | Chỉ worker đó | Reducer sau khi công bố | Sau merge |
| Cache summary | Query service | Cache owner | Dashboard/API | TTL, max bytes, invalidation |
| ECS chunk | World/allocator | System có quyền ghi | Readers theo phase/version | Khi không còn lease/snapshot |

Một data-oriented design thường cho phép **mutation ở khu vực có chủ sở hữu duy nhất** để có hiệu năng tốt, nhưng yêu cầu **giá trị bất biến hoặc handoff được đồng bộ** tại ranh giới giữa các pha.

Không xem `record`, `final` hay `readonly` là bằng chứng deep immutability nếu chúng chứa object, mảng hoặc buffer mutable. Khi kiểm kê, vẽ **đường tham chiếu thực tế** và thử sửa dữ liệu từ cả caller lẫn consumer.

## 8. Bước 5 — Kiểm kê tất cả phép xử lý đọc và ghi

Nên liệt kê **mỗi tác vụ theo lời hứa đầu ra**, không chỉ theo tên method. Một service có thể gọi `process()` cho nhiều tác vụ khác nhau.

| Tác vụ | Input/output | Cách truy cập | Field cần | Tác động ghi |
| --- | --- | --- | --- | --- |
| Validate sự kiện | Event thô → Event hợp lệ/lỗi | Một lần theo luồng | Hầu hết field bắt buộc | Tạo bản ghi đã chuẩn hóa |
| Tổng thời lượng theo khóa học | N event → U group | Quét + hash group | `courseId`, `durationMs` | Cập nhật partial summary |
| Lọc theo khoảng ngày | Event → subset | Quét hoặc range index | `occurredAt` | Không ghi input |
| Tra cứu chi tiết event | ID → event | Lookup index | `eventId`, metadata | Không ghi input |
| Audit và replay | Snapshot/log → bản ghi | Đọc tuần tự, có thứ tự | ID, timestamp, toàn bộ dữ liệu cần tái dựng | Ghi audit/projection |
| Ghi summary vào DB | U group → bản ghi lưu | Batch upsert | Khóa nhóm, count, sum, version | Có transaction/idempotency |
| Hiển thị dashboard | Summary → response | Lookup + serialize | Một số cột kết quả | Không sửa cache snapshot |
| Xử lý lỗi/retry | Job → job mới/rollback | Queue và metadata | Offset, ID, trạng thái | Thay trạng thái job |

**Đừng quên thao tác ghi và bảo trì:** invalidation cache, schema migration, compaction, xóa dữ liệu theo retention, sửa kết quả từ late events, reindex và rollback có thể hiếm nhưng quyết định tính đúng.

### Ba câu hỏi cho mỗi tác vụ

- Tần suất thực tế **bao nhiêu lần/giây** và mỗi lần **bao nhiêu hàng**?
- Thao tác **đọc theo thứ tự**, truy cập ngẫu nhiên, join theo khóa, hay duyệt graph tham chiếu?
- Kết quả phải đúng theo invariant nào, và ai có quyền quan sát/ghi trong khi tác vụ chạy?

Không có câu trả lời cho ba câu này, việc thay `List<Event>` bằng `long[]` chỉ là đổi cú pháp lưu trữ.

## 9. Bước 6 — Đo độ nóng bằng tần suất, chi phí và tác động

“Thường chạy” không đồng nghĩa “tốn CPU nhất”, và “tốn CPU nhất” không đồng nghĩa “quan trọng nhất”.

| Tác vụ giả định | Tần suất | Chi phí mỗi lần | Tác động |
| --- | --- | --- | --- |
| Tổng duration trong batch | Rất cao | Trung bình | Có thể chiếm tổng CPU/GC đáng kể |
| Lookup một event theo ID | Cao | Thấp nếu index phù hợp | Quan trọng với latency API |
| Tạo báo cáo tháng | Thấp | Rất cao | Có thể vượt memory/I/O budget |
| Audit sự kiện lỗi | Thấp | Vừa | Rất quan trọng về tính đúng/bảo mật |
| Schema migration | Hiếm | Lớn | Rủi ro mất dữ liệu và rollback |

Một phép ước lượng thô:

```text
CPU_work_per_second ≈ calls_per_second × CPU_time_per_call
```

Nhưng **wall time** của call có thể bao gồm chờ database, queue, GC hoặc I/O. Muốn tìm CPU hotspot, dùng CPU profile/CPU time; muốn tìm nguyên nhân latency, đối chiếu tracing, queue time và I/O. Không nhân p95 của mỗi call với tần suất rồi xem đó là CPU sử dụng.

### Không bỏ qua tail latency và độ lớn batch

Một thao tác chỉ chạy vài lần/phút nhưng giữ lock 2 giây có thể làm hỏng p99 của nhiều request. Một batch job hiếm nhưng quét hàng tỷ dòng có thể là ứng viên quan trọng hơn một vòng lặp chạy thường xuyên nhưng chỉ mất micro giây.

Khi xếp ưu tiên, cân nhắc: **tần suất × chi phí**, tỷ lệ ảnh hưởng tới SLO, bộ nhớ đỉnh, tính đúng, chi phí vận hành và **khả năng cô lập một thay đổi an toàn**.

## 10. Bước 7 — Lập ma trận tác vụ × trường

Ma trận sau dựa trên ví dụ, dấu **●** nghĩa là thường cần, dấu **○** nghĩa là đôi khi cần:

| Tác vụ | `eventId` | `studentId` | `courseId` | `occurredAt` | `durationMs` | `attributes` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Validate đầu vào | ● | ● | ● | ● | ● | ○ |
| Tổng theo khóa học |  |  | ● |  | ● |  |
| Tổng theo ngày/khóa học |  |  | ● | ● | ● |  |
| Tra lịch sử người học | ● | ● | ○ | ● | ○ | ○ |
| Audit chi tiết | ● | ● | ● | ● | ● | ● |
| Dashboard summary |  |  | ● | ○ | ● |  |

Ma trận cho thấy **một nhóm trường nóng nhỏ** phục vụ các vòng quét thường chạy. Một thiết kế dựa trên projection có thể tách:

```text
Raw/Canonical Event Store (toàn bộ dữ liệu có hợp đồng)
             │
             ├── CourseDurationColumns(courseId, durationMs)
             │         └── GROUP BY courseId
             │
             └── StudentHistoryIndex(studentId, occurredAt, eventId...)
                       └── Truy vấn lịch sử
```

Lợi ích: mỗi tác vụ chỉ xử lý dữ liệu cần dùng. Rủi ro: projection có **chi phí tạo, dung lượng lưu, revision, invalidation và kiểm thử đối soát**. Nếu tạo projection mới trong mỗi lần tính rồi dùng đúng một lượt, tổng chi phí có thể tệ hơn việc duyệt object sẵn có.

**Không lập một projection cho từng hàm** theo thói quen. Hãy gộp các tác vụ có mẫu truy cập tương đồng và đo số lần tái sử dụng dữ liệu trước khi tạo thêm bản sao.

## 11. Bước 8 — Phân loại mẫu truy cập và chi phí bộ nhớ

Các mẫu truy cập tiêu biểu:

| Mẫu | Ví dụ | Cấu trúc đáng thử | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Quét một cột theo thứ tự | Cộng `durationMs` | `long[]`, `LongBuffer`, cột liên tục | Miền số, locality, cost convert |
| Quét vài cột cùng hàng | `x[i] += vx[i] * dt` | SoA hoặc ECS archetype/chunk | Mọi cột cùng entity/row |
| Tra một bản ghi theo ID | Event detail | Map/index khóa → row | ID ổn định, cardinality |
| Lọc khoảng thời gian | Event theo ngày/tháng | Range/time index hoặc partition | Timezone, late events, prune |
| Join theo quan hệ | Event → Course/Student | Hash join/index hoặc normalized records | Tính nhất quán và snapshot |
| Group by khóa | Tổng theo khóa học | Local hash aggregate, partial merge | Bộ nhớ theo số group, skew |
| Truy cập graph sâu | Đối tượng có nhiều reference | Projection/phẳng hóa các trường cần đọc | Null, aliasing, tính đúng |
| Cập nhật cấu trúc thường xuyên | Thêm/xóa component | Sparse set hoặc archetype tùy workload | Swap-remove, migration, handle |

Mảng nguyên thủy thường có payload phần tử liền nhau, giúp locality khi quét. Trong Java, `Event[]` hoặc `List<Event>` có thể chứa **tham chiếu tới nhiều object**; nó không bảo đảm các object cùng nằm liên tiếp như một struct array trong C. Tuy nhiên, điều này **không tự chứng minh** một mảng số luôn nhanh hơn: vòng xử lý có thể bị chi phối bởi hash lookup, branching, I/O hoặc số nhóm phân biệt.

**Tính cục bộ** là một giả thuyết liên quan cách truy cập bộ nhớ. Khi data layout thay đổi, cần kiểm tra kết quả, băng thông, cache miss và chi phí materialization, không chỉ nhìn độ dài source code.

## 12. Bước 9 — Kiểm kê đường ghi và tính nhất quán

Một lộ trình chuyển đổi thất bại thường bắt đầu bằng việc chỉ hỏi “truy vấn đọc nhanh hơn không?” rồi quên cách **cập nhật dữ liệu nguồn**.

Ví dụ một bảng summary theo khóa học được tính từ event:

```text
Event được xác thực
  → áp dụng quy tắc dedup
  → thêm vào tổng theo course
  → ghi vào kho summary
  → phát tín hiệu cập nhật dashboard
```

Cần ghi:

- **Nguồn chân lý:** raw event log, bảng giao dịch hay snapshot đã được chứng thực?
- **Thứ tự ghi:** có thể nhận event đến muộn hoặc các sự kiện liên quan sai thứ tự không?
- **Khả năng chạy lại:** retry có làm cộng đôi summary hay không?
- **Cơ chế xác nhận:** ghi summary và ghi checkpoint có cùng transaction hoặc idempotency token không?
- **Độ mới của projection:** dashboard chấp nhận chậm bao lâu so với nguồn?
- **Phương án khi mất đồng bộ:** rebuild từ source snapshot/log nào?
- **Quyền ghi:** một owner của accumulator, hay nhiều worker cần lock/atomic/merge?

Nếu chuyển từ object model sang bảng theo cột mà không định nghĩa **cách cập nhật projection**, hệ thống có thể nhanh trong benchmark nhưng trả số liệu cũ sau khi có sự kiện mới.

## 13. Bước 10 — Xác định dữ liệu nào có thể bỏ và dữ liệu nào phải giữ

Giảm số trường được xử lý trong hot path **không có nghĩa xóa trường khỏi toàn bộ hệ thống**. Hãy chia:

1. **Trường nóng:** cần trong mỗi lượt quét; có thể được materialize trong cột nhỏ.
2. **Trường lạnh:** dùng cho audit, debug, hiển thị chi tiết; có thể giữ ở nguồn hoặc một projection khác.
3. **Trường dẫn xuất:** có thể tính lại từ nguồn, nhưng cần xem chi phí tính và version công thức.
4. **Trường chỉ phục vụ migration:** cần tạm thời để đối soát, rollback hoặc đọc dữ liệu cũ.
5. **Dữ liệu nhạy cảm:** có thể không cần xuất hiện trong batch tính toán nếu không có yêu cầu sử dụng.

Ví dụ `courseId` có thể được dictionary hóa từ `String` thành `int courseIndex` để giảm so sánh chuỗi trong vòng nóng. Nhưng nếu các batch sử dụng **dictionary khác nhau**, chỉ số `7` không mặc nhiên là cùng khóa học. Cần `dictionaryVersion`, mapping và kế hoạch join/merge.

Lưu **chỉ số** thay ID có thể giảm bộ nhớ trong một projection, nhưng hệ thống vẫn cần ID logic để liên kết, audit và rebuild. **Thay đổi biểu diễn không nên làm mất danh tính.**

## 14. Java 17: mô hình hiện tại và một phép xử lý nóng

Để minh họa kỹ thuật kiểm kê, chúng ta dùng một mô hình record Java 17. Nó có đủ dữ liệu cho nhiều tác vụ, nhưng phép tổng hợp theo khóa học chỉ đọc `courseId` và `durationMs`.

Mục tiêu của ví dụ:

- Sinh **một tập sự kiện có thứ tự và giá trị xác định**, dùng lại cho hai biến thể.
- Xác thực ID, thời gian, thời lượng và sao chép thuộc tính ở ranh giới tạo sự kiện.
- Giữ một thuật toán `Map.merge` tương đương cho phép tổng theo khóa học.
- Tạo một **projection theo cột** chỉ giữ hai trường nóng và tính lại kết quả.
- So kết quả theo **giá trị logic**; không đưa ra số liệu tốc độ vì chưa chạy benchmark.
- Thể hiện rằng **audit** vẫn cần mô hình đầy đủ, nên không mặc định bỏ nguồn sau khi tạo projection.

### Chương trình Java 17 độc lập

Lưu vào `ModelInventoryDemo.java`:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ModelInventoryDemo {
    // Mô hình hiện tại: một bản ghi có nhiều trường.
    record StudyEvent(
        String eventId,
        String studentId,
        String courseId,
        Instant occurredAt,
        long durationMs,
        Map<String, String> attributes
    ) {
        StudyEvent {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(studentId, "studentId");
            Objects.requireNonNull(courseId, "courseId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(attributes, "attributes");
            if (eventId.isBlank() || studentId.isBlank() ||
                courseId.isBlank() || durationMs < 0) {
                throw new IllegalArgumentException("Event không hợp lệ");
            }
            // Copy cấu trúc Map; String key/value đều bất biến.
            attributes = Map.copyOf(attributes);
        }
    }

    record Summary(long count, long totalDurationMs) {}

    // Projection private cho phép tính nóng; arrays có một owner.
    static final class CourseDurationColumns {
        private final String[] courseIds;
        private final long[] durationsMs;

        private CourseDurationColumns(
            String[] courseIds, long[] durationsMs
        ) {
            if (courseIds.length != durationsMs.length) {
                throw new IllegalArgumentException("Lệch số hàng");
            }
            this.courseIds = courseIds;
            this.durationsMs = durationsMs;
        }
    }

    static Summary add(Summary a, Summary b) {
        return new Summary(
            Math.addExact(a.count(), b.count()),
            Math.addExact(a.totalDurationMs(), b.totalDurationMs())
        );
    }

    // Baseline: duyệt object, chỉ đọc courseId và durationMs.
    static Map<String, Summary> aggregateObjects(
        List<StudyEvent> events
    ) {
        Map<String, Summary> result = new HashMap<>();
        for (StudyEvent event : events) {
            result.merge(
                event.courseId(),
                new Summary(1L, event.durationMs()),
                ModelInventoryDemo::add
            );
        }
        return Map.copyOf(result);
    }

    // Chuyển đổi biểu diễn: không đo chi phí này như kernel.
    static CourseDurationColumns projectHotFields(
        List<StudyEvent> events
    ) {
        String[] courseIds = new String[events.size()];
        long[] durationsMs = new long[events.size()];
        for (int i = 0; i < events.size(); i++) {
            StudyEvent event = events.get(i);
            courseIds[i] = event.courseId();
            durationsMs[i] = event.durationMs();
        }
        return new CourseDurationColumns(courseIds, durationsMs);
    }

    // Phép tổng logic giống baseline, đọc hai cột thay vì Event.
    static Map<String, Summary> aggregateColumns(
        CourseDurationColumns columns
    ) {
        Map<String, Summary> result = new HashMap<>();
        for (int i = 0; i < columns.durationsMs.length; i++) {
            result.merge(
                columns.courseIds[i],
                new Summary(1L, columns.durationsMs[i]),
                ModelInventoryDemo::add
            );
        }
        return Map.copyOf(result);
    }

    // Tác vụ "lạnh": vẫn cần attributes của từng bản ghi.
    static long countWebEvents(List<StudyEvent> events) {
        long count = 0L;
        for (StudyEvent event : events) {
            if ("web".equals(event.attributes().get("clientType"))) {
                count = Math.addExact(count, 1L);
            }
        }
        return count;
    }

    public static void main(String[] args) {
        List<StudyEvent> builder = new ArrayList<>();
        Instant start = Instant.parse("2025-06-15T10:20:30Z");
        for (int i = 0; i < 12_000; i++) {
            builder.add(new StudyEvent(
                "EV-" + i,
                "ST-" + (i % 321),
                "CO-" + (i % 47),
                start.plusSeconds(i % 3600),
                (i * 17L) % 5000L,
                Map.of("clientType", i % 3 == 0 ? "web" : "mobile")
            ));
        }
        List<StudyEvent> events = List.copyOf(builder);

        Map<String, Summary> baseline = aggregateObjects(events);
        CourseDurationColumns columns = projectHotFields(events);
        Map<String, Summary> projected = aggregateColumns(columns);

        if (!baseline.equals(projected)) {
            throw new AssertionError("Projection sai GROUP BY / SUM");
        }
        if (baseline.values().stream()
                .mapToLong(Summary::count).sum() != events.size()) {
            throw new AssertionError("Thiếu hoặc đếm trùng hàng");
        }
        long webCount = countWebEvents(events);
        System.out.printf(
            "events=%d groups=%d webEvents=%d equivalent=%b%n",
            events.size(), baseline.size(), webCount,
            baseline.equals(projected)
        );
    }
}
```

Có thể tự chạy trên JDK 17:

```text
javac ModelInventoryDemo.java
java ModelInventoryDemo
```

Đây là **ví dụ mã nguồn để thực hành**, không phải một thí nghiệm đã chạy trong quá trình soạn bài. Việc hai map bằng nhau chứng minh một số invariant trên **dataset minh họa**; cần thêm property tests và trường hợp biên trước khi dùng thay đổi trong sản phẩm.

## 15. Đọc ví dụ: bài toán gì đã thay đổi, bài toán gì chưa?

Đường baseline có hình dạng:

```text
List<StudyEvent>
  → event reference
  → courseId + durationMs
  → Map<courseId, Summary>
```

Đường projection:

```text
List<StudyEvent>
  → copy chọn lọc hai trường thành cột
  → courseIds[i] + durationsMs[i]
  → Map<courseId, Summary>
```

**Những điều giữ nguyên:** một lượt quét toàn bộ sự kiện trong pha aggregate, cùng điều kiện nhận mọi hàng, cùng khóa `courseId`, cùng phép cộng có kiểm tra tràn, cùng output `Map<String,Summary>`.

**Những điều đã khác:** thêm pha **`projectHotFields`**, thêm hai mảng, và đường kernel đọc hai cột thay vì dereference object. Vì vậy đây là một **ứng viên chuyển biểu diễn**, không phải bằng chứng rằng chỉ một thay đổi nhỏ trong vòng lặp sẽ mang lại tốc độ cụ thể.

**Điều cần chú ý:**

1. `String[] courseIds` vẫn giữ tham chiếu đến String; ví dụ **không chuyển tất cả dữ liệu thành số nguyên liên tiếp**. Để tối ưu hơn có thể thử dictionary `int[] courseCode`, nhưng đó là một thí nghiệm khác.
2. `long[] durationsMs` là dữ liệu nguyên thủy liên tiếp; phép tính trên một cột thuần có thể tận dụng locality. Tuy nhiên `Map.merge` và tạo `Summary` mỗi lần vẫn có thể chiếm chi phí đáng kể.
3. Các mảng bên trong `CourseDurationColumns` **mutable**. Ví dụ giữ chúng trong phạm vi private một owner và không công bố raw arrays qua API. Nếu nhiều consumer được phép giữ snapshot, cần defensive copy hoặc hợp đồng handoff/lease riêng.
4. `Map.copyOf` của `attributes` giữ giá trị String bất biến trong ví dụ; không suy ra `Map.copyOf` deep-copy mọi object tùy ý.
5. Hàm `countWebEvents` vẫn đọc metadata; nếu chuyển hoàn toàn sang hai cột, chức năng audit này sẽ mất dữ liệu. **Projection là bổ sung cho workload**, chưa nhất thiết thay thế nguồn chân lý.

### Cùng kết quả chưa đủ chứng minh cùng chi phí

Nếu `projectHotFields` tốn chi phí đáng kể mỗi batch mà `aggregateColumns` chỉ dùng một lần, tổng thời gian có thể **tăng**. Nếu một projection được tạo một lần rồi quét lại qua hàng chục system/query, chi phí chuẩn bị có thể được hoàn vốn. Cần đo ba pha: **chuyển đổi**, **kernel** và **end-to-end**.

## 16. Viết bộ kiểm thử bất biến trước khi so thời gian

Trong ví dụ, `baseline.equals(projected)` là một phép kiểm tra hữu ích vì `Summary` là record chứa các giá trị primitive và `Map.equals` so các cặp khóa/giá trị, không phụ thuộc thứ tự duyệt map. Tuy nhiên cần thêm các trường hợp:

| Trường hợp | Kỳ vọng |
| --- | --- |
| 0 sự kiện | Hai kết quả đều rỗng |
| 1 sự kiện duration 0 | Count 1, tổng 0 |
| Nhiều sự kiện cùng khóa | Count và tổng chính xác |
| Nhiều khóa xen kẽ | Không trộn khóa |
| Dữ liệu có thứ tự khác | Kết quả map cùng giá trị |
| `durationMs = Long.MAX_VALUE` cộng thêm 1 | Hai đường cùng báo lỗi overflow theo hợp đồng |
| `courseId` khác chữ hoa/thường | Không bị tự nhập chung nếu schema phân biệt |
| Event có ID trùng | Hợp đồng dedup quyết định chấp nhận/từ chối trước aggregate |
| Timestamp sát nửa đêm UTC | Nếu nhóm theo ngày, cả hai dùng cùng quy tắc ngày |
| `attributes` thay đổi sau khi tạo Event | Bản sao dữ liệu đã công bố không bị thay đổi |
| Input có số hàng rất lớn | Không đổi số hàng giữa projection và output |
| Projection dùng lại khi nguồn đã thay revision | Không nhận nhầm kết quả cũ là dữ liệu mới |

### Một property quan trọng

```text
For all valid input datasets D:
  aggregateObjects(D)
    ==
  aggregateColumns(projectHotFields(D))
```

Mỗi dataset phải được **validate theo cùng schema** trước cả hai đường. Nếu có logic dedup/filter/timezone, hai phương án phải cùng xử lý nó hoặc nhận dữ liệu đã được chuẩn hóa **bởi cùng một bước tiền xử lý**. Không được để một bên tính đầy đủ validation còn bên kia bỏ qua chỉ vì mục đích tối ưu.

### Hai loại test khác nhau

- **Golden/contract test:** xác nhận số liệu đúng theo quy tắc nghiệp vụ, không chỉ hai thuật toán cùng trả một kết quả sai.
- **Differential test:** cùng input hợp lệ, so baseline với candidate trên nhiều bộ dữ liệu, kích thước và thứ tự khác nhau.

Nếu chỉ làm differential test, cả hai triển khai có thể cùng mắc một lỗi làm tròn hoặc đếm trùng. Nên có oracle đơn giản độc lập cho dữ liệu nhỏ, test nguồn trùng/không hợp lệ, rồi mới so đường nhanh.

## 17. Bước 11 — Đo baseline trước khi suy nút thắt

Mọi đánh giá chuyển đổi cần có **số liệu trước thay đổi**, đặc biệt khi tác vụ thường chạy:

| Chỉ số | Đo gì? | Tại sao liên quan |
| --- | --- | --- |
| `calls/s`, `rows/s` | Số lời gọi và bản ghi hoàn tất | Cho biết tần suất và quy mô |
| Mean/p95/p99 latency | Thời gian phản hồi/commit | Thao tác chậm/đợi có ảnh hưởng SLO |
| CPU time / samples | Đường code được thực thi nhiều | Gợi ý hotspot để kiểm tra |
| Allocation bytes/op | Object/buffer tạo ra trên một tác vụ | Áp lực GC và bandwidth |
| Live heap / peak RSS | Bộ nhớ đang dùng/đỉnh | Ngân sách và khả năng retention |
| GC pause/time | Tác động GC trong cùng cửa sổ | Phân biệt cấp phát và vấn đề khác |
| I/O và network | Byte đọc/ghi, round trips, thời gian chờ | Đôi khi áp đảo kernel |
| Cardinality và skew | Số khóa phân biệt/hot keys | Quyết định chi phí map/group |
| Queue depth / in-flight | Backpressure, concurrency | Dữ liệu chờ có thể giữ RAM |
| Lỗi và độ đúng | Rejected/duplicate/late events | Tối ưu không được bỏ việc cần làm |

**Java Flight Recorder (JFR)**, JDK Mission Control, tracing, metric ứng dụng và benchmark có vai trò khác nhau:

- JFR **allocation samples** giúp tìm đường tạo object, không chứng minh trực tiếp leak.
- JFR **execution samples** gợi ý CPU hotspot, không phải phần trăm wall time chính xác của request.
- GC events và heap trends giúp quan sát pause/live set trong cửa sổ tương ứng.
- Distributed tracing và I/O metrics giúp xác định thời gian chờ queue, database, network.
- **JMH** thích hợp hơn tự viết một vòng `System.nanoTime()` đơn lẻ nếu muốn đo kernel Java lặp lại trong điều kiện kiểm soát.

Không cần bật tất cả profiler nặng cùng lúc: chọn công cụ trả lời giả thuyết và lưu cấu hình để hiểu overhead/sampling. Tệp recording/heap dump của production có thể chứa dữ liệu nhạy cảm, nên cần tuân thủ quy định vận hành.

## 18. Bước 12 — Phân loại vấn đề: CPU, bộ nhớ hay I/O?

Trước khi sửa layout, đặt một phép kiểm:

```mermaid
flowchart TD
    A["Có triệu chứng đã đo"] --> B{"Thời gian đang nằm ở đâu?"}
    B -->|"CPU + memory access"| C["Xem mẫu truy cập, layout, branching, SIMD"]
    B -->|"Allocation/GC"| D["Xem object trung gian, scope, retention, pooling"]
    B -->|"I/O/network"| E["Xem index, partition, batch, request count"]
    B -->|"Lock/queue"| F["Xem ownership, backpressure, contention"]
    C --> G["Chọn thí nghiệm một yếu tố"]
    D --> G
    E --> G
    F --> G
    G --> H["Kiểm thử đúng + đo đối chứng"]
```

Nếu truy vấn `SELECT ... WHERE course_id = ?` phải quét toàn bộ bảng vì thiếu index, chuyển `Event` thành SoA trong tầng service có thể **không** giảm được lượng I/O database. Nếu một `ArrayList<Event>` đang quét dữ liệu đã nằm trong RAM hàng nghìn lần, projection cột có thể đáng thử.

**Lựa chọn tối ưu phụ thuộc nơi đang thực hiện công việc**, không phụ thuộc tên công nghệ đang thịnh hành.

## 19. Chi phí chuyển đổi và điểm hòa vốn

Giả sử nguồn đã có dạng A (`List<StudyEvent>`) và cần dùng cùng dữ liệu `K` lần. Đặt:

- `C_A`: thời gian một lượt tính trên A.
- `C_B`: thời gian một lượt tính trên projection B.
- `P`: chi phí dựng projection từ A.
- `K`: số lượt sử dụng projection trước khi dữ liệu hết vòng đời.

Khi không có chi phí khác:

```text
T_A(K) = K × C_A
T_B(K) = P + K × C_B
```

B có lợi về thời gian nếu:

```text
P + K × C_B < K × C_A
K > P / (C_A - C_B), với C_B < C_A
```

**Ví dụ số chỉ để minh họa phép tính, không phải kết quả benchmark:** nếu projection tốn `P = 20 ms`, mỗi lượt tính trên A mất `5 ms`, B mất `2 ms`, thì số lượt cần để B **thật sự nhanh hơn** là `K > 20 / (5 - 2) ≈ 6,67`, tức ít nhất 7 lượt trong mô hình đơn giản.

Trong thực tế, chi phí `P`, `C_A`, `C_B` còn phụ thuộc kích thước tập dữ liệu, JIT, GC, cache, tải nền và phần bộ nhớ phải giữ. Nếu B làm peak RSS vượt giới hạn, lợi ích thời gian trên giấy không đủ để lựa chọn. Hãy đo cả **conversion, kernel, end-to-end, peak memory và vòng đời dữ liệu**.

## 20. Bước 13 — Chọn thay đổi nhỏ nhất có thể kiểm chứng

Sau kiểm kê, có nhiều mức chuyển đổi:

| Mức | Hành động | Thường hữu ích khi | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **0. Chưa chuyển** | Giữ mô hình, thêm metric/test | Chưa có nút thắt đáng kể | Ít rủi ro nhất |
| **1. Tách hàm tính** | Biến đổi pure function, không giữ state ẩn | Khó test hoặc side effect trộn vào vòng tính | Thay hợp đồng gọi hàm |
| **2. Bỏ materialization dư** | Stream/iterator hoặc kết quả rút gọn | Object trung gian chỉ dùng một lần | Quản lý lifetime, lazy error |
| **3. Projection trường nóng** | `courseId[]`, `durationMs[]` | Nhiều phép quét dùng ít field | Chi phí copy, version, memory |
| **4. Dictionary/typed columns** | `int[]` khóa mã hóa, `long[]` số | Hash/chuỗi là chi phí đáng kể | Dictionary mapping, null mask |
| **5. Layout ECS/chunk** | Nhóm theo component, system chạy theo batch | Nhiều entity cùng pattern cập nhật | Structural changes, scheduling |
| **6. Thay cách phân phối** | Partition/partial aggregation, song song | Shuffle/skew/queue là nút thắt | Idempotency, data race, recovery |
| **7. SIMD/vectorization** | Kernel vector nếu hợp đồng cho phép | Phép toán số đồng nhất đủ nóng | Tail/mask, overflow, portability |

Không phải dự án nào cũng cần đi tới mức 7. Một phép tách side effect, thêm index hoặc chuyển từ cache không giới hạn sang cache có ngân sách đôi khi mang lại kết quả lớn hơn việc thay toàn bộ object graph.

**Ưu tiên phép thay đổi có chi phí quay lại thấp**, bằng chứng rõ và có thể đối chiếu với baseline.

## 21. Chuyển theo pha: song song hai đường nhưng chỉ một nguồn chân lý

Một lộ trình an toàn cho projection:

```text
Pha 0: Chốt hợp đồng và baseline
Pha 1: Tạo projection từ dữ liệu đang dùng
Pha 2: Shadow computation — chạy đường mới, so với đường cũ
Pha 3: Bật đọc từ projection theo phạm vi nhỏ / feature flag
Pha 4: Quan sát hiệu năng, độ đúng và lỗi rollback
Pha 5: Mở rộng hoặc quay về đường cũ
Pha 6: Dọn đường cũ chỉ khi không còn phụ thuộc
```

Sơ đồ:

```mermaid
flowchart LR
    A["Validated source snapshot"] --> B["Baseline result"]
    A --> C["Build projection"]
    C --> D["Candidate result"]
    B --> E["Differential comparator"]
    D --> E
    E --> F{"Cùng hợp đồng và có lợi?"}
    F -->|"Chưa"| G["Giữ baseline / điều tra"]
    F -->|"Có"| H["Controlled rollout"]
```

**Shadow mode** phải được thiết kế để **không tạo side effect kép**. Nếu hai nhánh cùng cộng vào bảng summary hoặc gửi thông báo thanh toán, hệ thống có thể gây trùng nghiệp vụ. Trong giai đoạn shadow, nhánh thử chỉ tính ở bộ nhớ hoặc ghi vào **kho đối chứng tách biệt**; chỉ một nhánh được phép commit kết quả chính thức.

Nếu nguồn thay đổi trong khi hai nhánh chạy, cần dùng **cùng snapshot/revision**. Nếu baseline đọc trước khi có sự kiện mới còn candidate đọc sau sự kiện đó, chênh lệch không phải lỗi thuật toán.

## 22. Snapshot, dữ liệu đến muộn và schema khi migrate

Trong hệ thống thật, việc thay layout thường diễn ra cùng dữ liệu động. Cần định nghĩa:

| Vấn đề | Cách kiểm kê | Điều kiện chuyển đổi an toàn |
| --- | --- | --- |
| **Schema version** | Có những phiên bản `LearningEvent` nào đang lưu? | Mỗi version có bộ decode/upcast đúng |
| **Dataset revision** | Bản snapshot nào đang được xử lý? | Baseline/candidate dùng cùng revision |
| **Event offset** | Đã xử lý đến message nào? | Có checkpoint và quy tắc retry |
| **Rule version** | Tổng hợp, dedup, timezone theo công thức nào? | Hai nhánh dùng cùng phiên bản quy tắc |
| **Late events** | Sự kiện đến sau khi báo cáo công bố? | Có chính sách correction/rebuild |
| **Ownership** | Ai đang giữ raw buffer/chunk? | Không reuse khi consumer còn tham chiếu |
| **Rollback** | Mã cũ có còn đọc được dữ liệu mới? | Giữ schema tương thích hoặc đường fallback |

Đừng nhầm **schemaVersion** với **app release** hoặc **snapshot revision**: ứng dụng có thể đọc nhiều schema cũ trong cùng một bản phát hành, và một dataset có thể thay đổi hàng ngày mà không đổi schema. Khi dựng projection, lưu metadata đủ để tái tạo nó từ nguồn: `schemaId`, `sourceRevision`, `projectionVersion`, `ruleVersion` nếu liên quan.

Khi migrate hàng tỷ bản ghi, chọn pipeline theo lô với checkpoint và đối soát; đừng đòi một bảng `Map`/mảng duy nhất chứa toàn bộ dữ liệu trong RAM. Nếu số khóa tổng hợp lớn, cần external sort, spill hoặc phân vùng phù hợp; **batch size nhỏ không tự giới hạn bộ nhớ của bảng nhóm**.

## 23. Song song hóa: kiểm kê quyền đọc/ghi trước khi chia worker

Nếu nhiều worker được giao những batch khác nhau, cần trả lời:

1. Mỗi worker **chỉ đọc** những cột chung hay còn ghi vào cùng buffer?
2. Mỗi worker có **partial accumulator riêng** hay cùng chia một `Map`?
3. Những key group giống nhau được merge ở đâu, với phép toán kết hợp nào?
4. Có trường hợp hai worker cập nhật cùng một entity/component không?
5. Chỗ nào là **barrier/commit** cho phép reader nhìn thấy snapshot mới?
6. Nếu task bị hủy, buffer/lease được trả về pool lúc nào?
7. Retry có cộng đôi partial hoặc ghi đè bản mới hơn không?

Một mẫu ownership rõ:

```text
Worker A: đọc batch A → partial summary A (chỉ A ghi)
Worker B: đọc batch B → partial summary B (chỉ B ghi)
                    ↓
Reducer  : merge partial theo khóa, kiểm tra idempotency
                    ↓
Publish  : snapshot kết quả mới, bất biến cho readers
```

Đây thường là hướng an toàn hơn việc để nhiều worker sửa một `HashMap` thông thường mà không có cơ chế đồng bộ. Với số nguyên, phép cộng dùng `Math.addExact` sẽ kiểm tra tràn; với float, thứ tự merge có thể thay đổi sai số làm tròn, phải có chính sách độ chính xác trước khi parallelize.

**Đừng gọi tốc độ tăng khi thêm worker là bằng chứng layout tốt hơn:** cùng lúc đã thay concurrency, scheduling, memory bandwidth và có thể cả thuật toán phân phối.

## 24. ECS, SoA và SIMD: ứng viên phụ thuộc ma trận tác vụ

Nếu kiểm kê thấy các hệ thống thường chạy dạng:

```text
for each entity having Position and Velocity:
    position[i] += velocity[i] * dt
```

thì việc tách cột `posX[]`, `posY[]`, `velX[]`, `velY[]` theo cùng tập entity có thể giảm pointer chasing và thuận lợi cho quét tuần tự. Đây là trường hợp một **archetype/chunk** hoặc SoA có thể phục vụ nhiều system. Nhưng cần kiểm kê thêm:

- System nào **đọc** và system nào **ghi** từng component?
- Có structural change thêm/xóa component mỗi frame không?
- Những entity nào thường được xử lý **cùng nhau**, và tỉ lệ query match là bao nhiêu?
- Chỉ số `i` có còn hợp lệ sau swap-remove/chunk migration không?
- Cần giữ bản cũ cho render, replay hay rollback không?
- Một frame có quá nhiều batch in-flight làm tăng peak memory không?

**ECS không phải đích bắt buộc** của mọi ứng dụng hướng dữ liệu. Với tác vụ SQL aggregation hoặc server xử lý JSON, một projection mảng đơn giản có thể đủ. Archetype storage phù hợp khi phải kết hợp nhiều tập component theo các system có pattern rõ; chi phí structural change, query và tính nhất quán cũng phải được đo.

**SIMD** càng cần một kernel có phép toán số đồng nhất, dữ liệu đủ lớn, mask/tail chính xác và loại số phù hợp. Chỉ chuyển sang `float[]` để vector hóa có thể làm mất tính đúng của số nguyên 64 bit lớn; cần kiểm tra độ chính xác/overflow. Phần mềm chạy nhanh nhưng trả sai kết quả không phải tối ưu thành công.

## 25. Báo cáo quyết định: ưu tiên dựa trên bằng chứng và rủi ro

Sau kiểm kê, lập một **decision record** ngắn cho mỗi thay đổi đề xuất:

| Mục | Câu hỏi cần trả lời |
| --- | --- |
| **Tác vụ mục tiêu** | Phép xử lý nào, được gọi bao nhiêu lần, với kích thước/phân bố nào? |
| **Hợp đồng dữ liệu** | Khóa, đơn vị, null, độ chính xác, thứ tự và lỗi biên? |
| **Hiện trạng** | Layout/ownership/relations hiện có, đường xử lý nào? |
| **Nút thắt đã quan sát** | CPU, allocation, GC, I/O, lock, memory, tail latency? |
| **Giả thuyết** | Thay đổi một yếu tố nào và dự đoán quan sát gì? |
| **Candidate nhỏ nhất** | Projection, index, batch, cache hoặc ECS, vì sao? |
| **Correctness oracle** | Golden test, differential test, replay, invariants? |
| **Kế hoạch đo** | N, seed, concurrency, JDK, phạm vi kernel/end-to-end? |
| **Rủi ro dữ liệu** | Version, consistency, ownership, rollback, retention? |
| **Tiêu chí quyết định** | SLO, peak memory, CPU, chi phí vận hành, độ phức tạp? |

Ví dụ một kết luận **hợp lệ khi chưa đo**:

> “Ma trận tác vụ cho thấy 80% lượt quét chỉ dùng `courseId` và `durationMs` (cần xác minh bằng telemetry). Đề xuất thử projection hai cột, giữ baseline làm oracle và đo riêng chi phí tạo projection, kernel và end-to-end. Chưa kết luận projection nhanh hơn trước benchmark.”

Con số 80% ở đây là **giả thuyết minh họa của một đề xuất**, không phải thống kê có thật về bất kỳ hệ thống nào.

## 26. Bộ kiểm thử và tiêu chí chấp nhận chuyển đổi

Một candidate chỉ nên được đưa vào sử dụng khi đáp ứng **cả tính đúng lẫn yêu cầu phi chức năng** đã xác định:

| Nhóm | Bài kiểm thử | Kỳ vọng |
| --- | --- | --- |
| Schema/đơn vị | ms vs s; timestamp UTC; ID số 0 đầu | Không đổi ý nghĩa dữ liệu |
| Kiểu/miền | 0, số lớn, overflow, `null`, lỗi kiểu | Cùng chính sách lỗi |
| Group/key | Nhiều khóa, xen kẽ, Unicode ID theo schema | Không trộn khóa, tổng đúng |
| Input order | Shuffle cùng sự kiện | Kết quả theo nhóm tương đương |
| Duplicate/retry | Cùng `eventId` nhiều lần | Dedup theo hợp đồng, không double count |
| Concurrency | Nhiều worker, cancel, retry | Không data race hoặc giữ buffer sai |
| Snapshot | Source đổi revision trong lúc xử lý | Có version/watermark, không trộn hai revision |
| Ownership | Caller/consumer sửa buffer hoặc view | Không làm đổi snapshot đã công bố |
| ECS indexing | Swap-remove/chunk move/handle reuse | Không đọc nhầm entity |
| Batch boundaries | N=0,1,B-1,B,B+1 | Không mất/đếm trùng phần tử |
| End-to-end | Từ input tới commit/response | Cùng số liệu, durability và latency |
| Vận hành | Bật/tắt feature flag, rollback | Quay lại baseline không mất dữ liệu |

**Tiêu chí nghiệm thu không chỉ là “Candidate nhanh hơn 20% ở microbenchmark”.** Nó có thể bao gồm:

- Cùng output trên golden tests và dữ liệu shadow (theo tolerance được phê duyệt).
- Không vượt ngân sách peak memory/GC và không tăng p99 vượt SLO.
- Có quan sát và cảnh báo khi projection stale hoặc bản ghi lỗi.
- Bật/tắt/cutover được theo kế hoạch, giữ khả năng đọc dữ liệu cũ.
- Tổng chi phí vận hành và độ phức tạp triển khai được chấp nhận.

Nếu candidate không đạt các điều kiện đó, **giữ baseline** là một quyết định kỹ thuật hợp lý.

## 27. Những sai lầm thường gặp

1. **Viết lại toàn bộ mô hình trước khi biết workload:** nhiều trường ít dùng bị tối ưu mà đường nóng vẫn không cải thiện.
2. **Chỉ liệt kê class/field, bỏ qua đọc/ghi và vòng đời:** danh mục không trả lời được đâu là chi phí.
3. **Gọi một thao tác “hot” chỉ vì code trông phức tạp:** cần tần suất, CPU, latency và dữ liệu đo.
4. **Đồng nhất wall time với CPU time:** chờ I/O/lock không được xử lý bằng việc đổi layout mảng.
5. **So hai thuật toán trên các dataset khác nhau:** kết luận không quy được nguyên nhân.
6. **Lấy object model hiện tại làm hợp đồng nghiệp vụ tuyệt đối:** một số field là di sản kỹ thuật; cần phân biệt ý nghĩa logic với cách cài đặt.
7. **Đổi đơn vị/kiểu số khi tạo cột mà không validate:** có thể mất chính xác hoặc tràn.
8. **Dùng index vật lý thay ID logic:** sort/compaction/ECS swap-remove có thể đổi vị trí.
9. **Chỉ kiểm kết quả trên một dataset nhỏ:** các trường hợp biên, null, trùng và concurrency chưa được bao phủ.
10. **Cho rằng projection không có chi phí:** build, copy, memory, rebuild và invalidation có thể áp đảo lợi ích kernel.
11. **Xóa dữ liệu lạnh khỏi nguồn vì hot path không dùng:** audit/replay/chi tiết có thể mất thông tin.
12. **Để hai đường shadow cùng ghi đầu ra thật:** gây double count và side effect không mong muốn.
13. **Đối chiếu hai kết quả đọc từ hai revision khác nhau:** chênh lệch không chứng minh bug.
14. **Đổi schema mà không giữ reader tương thích:** rollback/replay dữ liệu lịch sử có thể thất bại.
15. **Tạo cache/projection không có giới hạn hoặc thời gian sống:** tăng retention sau mỗi job.
16. **Gán một hot key tới một reducer rồi cho rằng chia đều:** skew vẫn làm một shard nghẽn.
17. **Đọc `Event[]` như mảng struct inline trong Java:** mảng tham chiếu không bảo đảm object liền nhau.
18. **Giả định SoA luôn nhanh hơn mọi tác vụ:** những phép đọc đầy đủ object/join/update có pattern khác.
19. **Đo kernel mới nhưng quên chi phí materialization trên đường thật:** lợi ích end-to-end có thể bằng không.
20. **Dùng SIMD hoặc song song trước khi làm rõ ownership:** kết quả có thể sai do alias/data race.
21. **Đổ mọi chênh lệch cho cache locality:** có thể do JIT, GC, CPU throttling, hash hoặc số công việc khác.
22. **Tăng số worker đồng thời với đổi layout rồi gọi đó là so layout:** nhiều biến độc lập đã thay đổi.
23. **Không có tiêu chí rollback:** lỗi chỉ được phát hiện sau khi dữ liệu mới đã thay nguồn cũ.
24. **Quên tác vụ hiếm nhưng quan trọng:** audit, retention, migration và tính đúng vẫn cần mô hình đầy đủ.
25. **Chọn thiết kế đẹp hơn thay vì thiết kế phù hợp workload:** mục đích của chuyển đổi là kết quả đo được và hợp đồng rõ ràng.

## 28. Bài tập vận dụng

Một nền tảng giáo dục có **80 triệu sự kiện học tập/ngày**. Hệ thống hiện dùng object `LearningEvent` với hơn 30 trường và một số `Map` metadata. Dữ liệu được nhận qua API, ghi vào log, xử lý theo batch và trả báo cáo. Nhóm muốn chuyển sang dữ liệu theo cột và cân nhắc ECS để giảm cấp phát. Các phép xử lý gồm:

- Tổng thời lượng theo `(courseId, dayUTC)`.
- Tra lịch sử một người học.
- Dựng dashboard và audit sự kiện có lỗi.
- Cập nhật kết quả khi có late events.
- Replay log để tái tạo summary.

Hãy thực hiện:

1. **Giới hạn phạm vi kiểm kê** từ điểm nhận dữ liệu đến khi commit summary. Liệt kê ít nhất sáu thành phần/đường truyền dữ liệu và cơ chế ghi của chúng.
2. Lập **schema inventory** cho `eventId`, `studentId`, `courseId`, `occurredAt`, `durationMs`, `attributes`; ghi miền, đơn vị, null, tính duy nhất, schema version và trạng thái ownership.
3. Vẽ quan hệ Student–Event–Course và chỉ ra trường nào nên tra qua index, trường nào cần giữ ở bản ghi lịch sử.
4. Lập bảng **sở hữu tham chiếu** cho input buffer, Event, batch, partial map, cache summary và output snapshot. Đặt thời điểm release.
5. Lập **ma trận tác vụ × field** cho năm tác vụ. Tìm một tập cột nóng được nhiều tác vụ quét chung; xác định các trường lạnh không được xóa khỏi nguồn.
6. Đặt giả thuyết về CPU, allocation, GC, I/O và queue. Chọn chỉ số từ metrics, tracing, JFR/JMC và JMH để xác minh từng giả thuyết.
7. Với bảng 80 triệu dòng/ngày, mô tả vì sao `GROUP BY` có thể cần memory theo **số nhóm phân biệt**, không phải chỉ số dòng của batch. Đề xuất partial aggregation hoặc spill phù hợp.
8. Viết baseline tính `sum(durationMs)` theo khóa học và projection gồm các cột nóng. Chứng minh cả hai dùng cùng input logic, cùng kiểu/đơn vị và cùng quy tắc overflow.
9. Thiết kế phép đo **projection build**, **kernel** và **end-to-end**. Dự đoán điều kiện số lần tái sử dụng khiến projection có thể hòa vốn.
10. Nếu thêm dictionary `int[] courseIndex`, hãy đề xuất cơ chế version mapping, null mask và kiểm tra ID sau khi merge các batch.
11. Thiết kế shadow mode trên một `sourceRevision` cố định; bảo đảm chỉ một nhánh được phép ghi summary thật và dữ liệu late/retry không làm đối chiếu sai.
12. Lập chiến lược `expand → compare → cutover → rollback` khi hai schema v1/v2 đang tồn tại, có consumer chỉ chạy hàng tháng.
13. Với một system ECS xử lý `Position`/`Velocity`, lập ma trận quyền đọc/ghi và các bất biến của row index/handle generation khi entity được di chuyển.
14. Nêu điều kiện để một kernel SoA đủ hấp dẫn cho SIMD, các bài test mask/tail và rủi ro chuyển số nguyên lớn sang float.
15. Viết một **decision record** có mục tiêu, baseline, phép thay đổi nhỏ nhất, test oracle, metric, ngưỡng nghiệm thu, phương án rollback. Nếu chưa có số đo, ghi **chưa có bằng chứng**, không bịa cải thiện.

### Phiếu kiểm kê ngắn có thể dùng lại

```text
Chương trình/tác vụ: ___________________________________
Nguồn chân lý & schema version: _________________________
Input/Output & đơn vị số học: ___________________________
Field nóng theo từng phép xử lý: _______________________
Field lạnh nhưng phải giữ: _____________________________
Quan hệ, ID, index, dictionary: ________________________
Owner ghi / consumer đọc / thời điểm release: __________
Tần suất, N/batch, số khóa U, concurrency: _____________
Đường nóng đã đo: CPU / alloc / GC / I/O / lock / queue
Baseline correctness: PASS / FAIL / chưa kiểm
Baseline performance: [chưa đo]
Candidate nhỏ nhất & giả thuyết: _______________________
Chi phí chuyển đổi / số lần dùng lại: __________________
So kết quả theo cùng revision: PASS / FAIL / chưa kiểm
Điều kiện cutover / rollback: __________________________
```

**Tự kiểm tra:** nếu một truy vấn chỉ dùng hai trường của một object 30 trường, điều đó cho ta **một giả thuyết về projection**, chưa phải bằng chứng cần xóa 28 trường còn lại. Nếu projection chỉ được dùng một lần, phải tính cả chi phí tạo nó. Nếu một báo cáo chậm vì I/O database, hãy kiểm tra index/partition trước khi kết luận do object layout. Và nếu một candidate nhanh nhưng thay đổi timestamp, ID, tính duy nhất, quyền sở hữu buffer hoặc trạng thái retry, đó **không phải** một phép chuyển đổi tương đương.

**Ghi nhớ:** bước đầu của **chuyển đổi thiết kế** là kiểm kê **mô hình hiện có, bất biến, quan hệ, quyền sở hữu và những phép xử lý thường chạy** dựa trên bằng chứng. Lập ma trận tác vụ–trường để biết dữ liệu nào cần xuất hiện cùng nhau; đo tần suất, CPU, I/O, allocation, bộ nhớ và độ trễ trước khi chọn phương án. Có thể giữ nguồn chân lý đầy đủ nhưng tạo projection nhỏ cho hot path, hoặc dùng batch/SoA/ECS/SIMD khi mô hình truy cập thực sự phù hợp. **Giữ nguyên hợp đồng dữ liệu, so với baseline, đo cả chuyển đổi lẫn end-to-end, và triển khai từng bước có rollback** mới là cách chuyển sang data-oriented programming có kiểm soát.
