# Thiết kế chạy lại, tiếp tục và đối soát tác vụ chuyển đổi

Tác vụ chuyển đổi dữ liệu thường kéo dài qua nhiều batch, đọc từ nhiều nguồn và ghi sang một hệ thống đích có thể đang phục vụ production. Một lần chạy có thể bị dừng do process crash, mất kết nối, hết quota, lỗi dữ liệu, deploy mới hoặc sự cố ở database. Khi khởi động lại, đội vận hành cần biết phần nào đã hoàn tất, phần nào chưa được ghi, phần nào có thể đã ghi nhưng chưa nhận được xác nhận và cách chứng minh dữ liệu đích đúng với nguồn.

Ba khả năng cần được thiết kế riêng là **chạy lại (rerun)**, **tiếp tục (resume)** và **đối soát (reconciliation)**. Rerun thực hiện lại một phạm vi tác vụ đã xác định; resume tiếp tục từ trạng thái tiến độ đã lưu; reconciliation so sánh kết quả giữa nguồn, đích và các quy tắc nghiệp vụ để phát hiện sai lệch. Chúng hỗ trợ lẫn nhau nhưng không thay thế nhau. Một tác vụ resume thành công vẫn có thể bỏ sót dữ liệu; một lần reconciliation phát hiện sai lệch không tự sửa được nguyên nhân; và rerun không an toàn nếu thao tác ghi không idempotent.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, khả năng chạy lại, tiếp tục và đối soát là một phần của readiness cho migration, backfill, import, reprocessing và các tác vụ dữ liệu vận hành. Đội ngũ cần xác định semantics của mỗi bước, checkpoint có thể tin cậy, cách xử lý bản ghi lỗi, giới hạn tải, tiêu chí hoàn tất và bằng chứng kiểm tra. Khi xảy ra sự cố, người trực phải có thể dừng, tiếp tục hoặc khởi chạy lại mà không tạo dữ liệu trùng, bỏ sót bản ghi hay làm sai lệch hệ thống đang phục vụ.

## 1. Phân biệt rerun, resume và reconciliation

### 1.1. Rerun – chạy lại một phạm vi đã xác định

Rerun là thực hiện lại một tác vụ hoặc một phần phạm vi đã chạy trước đó. Phạm vi có thể là toàn bộ migration, một partition, một khoảng khóa, một batch hoặc tập bản ghi lỗi.

Rerun hữu ích khi:

- Một bước có thể chạy lại an toàn sau khi lỗi tạm thời.
- Cần xử lý lại các bản ghi bị đưa vào quarantine sau khi sửa dữ liệu.
- Logic chuyển đổi được sửa và cần áp dụng lại cho một phạm vi xác định.
- Cần tái tạo dữ liệu dẫn xuất có thể rebuild từ nguồn chuẩn.

Rerun chỉ an toàn khi xác định được thao tác ghi có thể lặp lại hay không, dữ liệu đích hiện ở trạng thái nào và side effect nào có thể phát sinh lần nữa. Nếu mỗi lần chạy đều tạo một bản ghi mới hoặc gửi một event mới, rerun có thể tạo duplicate.

### 1.2. Resume – tiếp tục từ checkpoint

Resume tiếp tục tác vụ từ một checkpoint hoặc trạng thái tiến độ đã lưu. Checkpoint có thể là khóa cuối cùng đã xử lý, offset, watermark, số batch đã commit, partition state hoặc một bản ghi điều phối.

Resume giảm công việc phải lặp lại, nhưng checkpoint chỉ đáng tin nếu nó phản ánh đúng những thay đổi đã commit ở đích. Nếu checkpoint được lưu trước khi dữ liệu đích commit, lần tiếp tục có thể bỏ qua bản ghi chưa được ghi. Nếu dữ liệu đích đã commit nhưng checkpoint chưa cập nhật, lần tiếp tục có thể xử lý lại bản ghi. Trường hợp thứ hai cần idempotency hoặc deduplication để an toàn.

### 1.3. Reconciliation – đối soát kết quả

Reconciliation xác minh rằng dữ liệu hoặc trạng thái đích phù hợp với nguồn và các invariant đã định nghĩa. Đối soát có thể so sánh:

- Số lượng bản ghi theo phạm vi, trạng thái hoặc partition.
- Khóa định danh và tập bản ghi bị thiếu/thừa.
- Tổng tiền, số lượng, min/max, checksum hoặc hash theo nhóm.
- Giá trị sau transform và quy tắc nghiệp vụ.
- Quan hệ khóa ngoại, trạng thái tham chiếu và tính toàn vẹn.
- Event đã phát, event đã tiêu thụ và side effect downstream.

Đối soát có thể phát hiện sai lệch dù tác vụ báo thành công. Nó cũng giúp quyết định có cần rerun, resume, sửa riêng hay rollback/compensation. Kết quả đối soát cần lưu được phạm vi, thời điểm, phương pháp, ngưỡng chấp nhận và owner xác nhận.

### 1.4. So sánh ba cơ chế

| Cơ chế | Câu hỏi chính | Đầu vào | Kết quả mong đợi |
|---|---|---|---|
| Rerun | Có thể thực hiện lại phạm vi này an toàn không? | Phạm vi, version logic, trạng thái hiện tại | Tác vụ được thực hiện lại có kiểm soát |
| Resume | Có thể tiếp tục từ đâu mà không bỏ sót hoặc lặp sai? | Checkpoint, cursor, trạng thái batch | Tiến độ tiếp tục từ điểm đã xác minh |
| Reconciliation | Kết quả cuối có đúng với nguồn và nghiệp vụ không? | Source, target, mapping và invariant | Báo cáo khớp/sai lệch và hành động tiếp theo |

Một quy trình migration trưởng thành thường dùng cả ba: resume để tiếp tục công việc, rerun để xử lý lại phạm vi an toàn và reconciliation để xác nhận kết quả.

## 2. Thiết kế semantics của tác vụ trước khi chạy

### 2.1. Xác định loại tác vụ

Trước khi thiết kế retry hoặc checkpoint, xác định tác vụ là:

- **Copy:** sao chép dữ liệu từ nguồn sang đích.
- **Transform:** biến đổi schema, kiểu dữ liệu hoặc quy tắc nghiệp vụ.
- **Backfill:** bổ sung dữ liệu lịch sử hoặc trường mới cho bản ghi cũ.
- **Import:** nạp dữ liệu từ file hoặc hệ thống ngoài.
- **Reprocess/replay:** xử lý lại event, message hoặc bản ghi đã có.
- **Cutover:** chuyển quyền đọc/ghi hoặc chuyển hệ thống sang nguồn dữ liệu mới.
- **Cleanup:** xóa dữ liệu cũ hoặc tài nguyên chuyển đổi sau khi xác minh.

Một pipeline có thể gồm nhiều loại tác vụ. Mỗi bước cần định nghĩa riêng khả năng lặp, checkpoint, side effect và điều kiện hoàn tất. Không nên coi cả pipeline là một lệnh duy nhất nếu các bước có semantics khác nhau.

### 2.2. Xác định nguồn chuẩn và đích

Ghi rõ hệ thống nào là nguồn có thẩm quyền trong từng giai đoạn, hệ thống nào là đích, và khi nào quyền ghi hoặc đọc được chuyển đổi. Trong quá trình migration, có thể tồn tại giai đoạn dual-read, dual-write hoặc đồng bộ một chiều. Mỗi giai đoạn cần quy tắc xử lý xung đột và xác định bản ghi nào được xem là mới nhất.

Không mặc định source luôn là nguồn chuẩn sau cutover. Khi hệ thống mới đã nhận ghi hợp lệ, dữ liệu mới ở target có thể trở thành nguồn chuẩn. Rerun từ snapshot cũ sau thời điểm này có nguy cơ ghi đè dữ liệu mới nếu không có quy tắc version hoặc watermark.

### 2.3. Định nghĩa phạm vi ổn định

Phạm vi tác vụ nên được mô tả bằng khóa hoặc partition ổn định, ví dụ:

- Dải khóa tăng dần `[start_id, end_id)`.
- Khoảng thời gian theo timestamp và timezone đã thống nhất.
- Partition hoặc shard cụ thể.
- Tập ID được đóng băng từ một manifest.
- Offset hoặc sequence trong event stream.

Tránh dùng offset pagination trên một tập dữ liệu đang thay đổi nếu insert/delete có thể làm dịch chuyển vị trí và gây bỏ sót hoặc lặp bản ghi. Keyset pagination theo khóa duy nhất, watermark có quy tắc rõ hoặc snapshot nhất quán thường dễ kiểm soát hơn.

### 2.4. Định danh một lần chạy

Mỗi lần thực hiện nên có `migration_id`, `run_id`, `operation_id` hoặc định danh tương đương. Lưu version code, version mapping, source snapshot hoặc watermark, target, môi trường, người khởi chạy và thời điểm.

Một migration logic có thể có nhiều run: run đầu, resume sau lỗi, rerun một batch hoặc reconciliation fix. Giữ quan hệ giữa chúng giúp truy vết toàn bộ lịch sử thay vì ghi đè trạng thái cũ.

## 3. Idempotency – nền tảng của rerun an toàn

### 3.1. Idempotency là gì?

Một thao tác idempotent cho cùng trạng thái cuối khi được thực hiện nhiều lần với cùng đầu vào và cùng điều kiện, thay vì tạo thêm tác động mỗi lần. Ví dụ, ghi một bản ghi đích theo khóa nguồn duy nhất và cập nhật giá trị đã tính có thể idempotent; chèn bản ghi mới không có khóa duy nhất thường không idempotent.

Idempotency không có nghĩa mọi thao tác lặp đều vô hại. Nếu transform phụ thuộc thời gian hiện tại, random value, trạng thái đích hoặc dữ liệu nguồn thay đổi, cùng một đầu vào có thể tạo kết quả khác nhau. Cần cố định input snapshot hoặc version logic để xác định hành vi.

### 3.2. Dùng khóa nguồn ổn định

Đích nên lưu định danh nguồn hoặc khóa migration để xác định một thực thể đã được nạp hay chưa. Ví dụ:

```sql
CREATE TABLE migrated_customer (
    source_system   TEXT NOT NULL,
    source_customer_id TEXT NOT NULL,
    target_customer_id BIGINT NOT NULL,
    transform_version TEXT NOT NULL,
    migrated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_system, source_customer_id)
);
```

Khóa duy nhất giúp ngăn tạo nhiều mapping cho cùng một bản ghi nguồn. Khi rerun, tác vụ có thể tra mapping hiện tại và quyết định skip, update hoặc đưa vào conflict queue theo chính sách.

### 3.3. Upsert và điều kiện cập nhật

Upsert có thể hỗ trợ rerun nếu khóa conflict đúng và quy tắc update rõ. Không nên dùng `ON CONFLICT DO UPDATE` để ghi đè mọi trường mà không xét version, timestamp hoặc quyền sở hữu dữ liệu. Một rerun từ snapshot cũ có thể ghi đè thay đổi mới ở target.

Có thể dùng điều kiện version hoặc source timestamp:

```sql
INSERT INTO customer_target (
    source_id, name, email, source_version, transform_version
)
VALUES (
    :source_id, :name, :email, :source_version, :transform_version
)
ON CONFLICT (source_id) DO UPDATE
SET name = EXCLUDED.name,
    email = EXCLUDED.email,
    source_version = EXCLUDED.source_version,
    transform_version = EXCLUDED.transform_version
WHERE customer_target.source_version < EXCLUDED.source_version;
```

Đây là ví dụ minh họa cho database hỗ trợ cú pháp tương ứng. Trong thực tế cần xác định semantics của `source_version`, xử lý trường hợp version bằng nhau nhưng transform version khác, và bảo vệ các trường do target sở hữu.

### 3.4. Side effect phải có idempotency riêng

Ghi database idempotent không bảo đảm event, email, thanh toán hoặc API ngoài cũng idempotent. Nếu mỗi lần rerun đều phát một event mới, consumer có thể thực hiện side effect lặp.

Các biện pháp thường dùng:

- Event ID ổn định theo thực thể và loại thay đổi.
- Consumer lưu processed-event ID hoặc idempotency key.
- Transactional outbox để gắn commit dữ liệu với ý định phát event.
- Unique constraint cho thao tác nghiệp vụ chỉ được thực hiện một lần.
- Reconciliation với nhà cung cấp cho side effect ngoài transaction nội bộ.

Phải xác định ranh giới idempotency ở từng hệ thống. Không dựa vào giả định “message chỉ gửi một lần” nếu broker hoặc client có thể redeliver.

### 3.5. Deterministic transformation

Transform nên cho kết quả xác định từ cùng input và cùng version logic. Tránh dùng giá trị thời gian hiện tại, random, locale hoặc timezone mặc định mà không ghi nhận. Nếu cần sinh ID, có thể dùng mapping bền vững hoặc khóa xác định theo nguồn và quy tắc đã phê duyệt.

Khi logic transform thay đổi, tăng `transform_version`. Quyết định rerun dữ liệu cũ bằng version mới phải được quản lý như một thay đổi riêng, vì kết quả target có thể thay đổi dù source không đổi.

## 4. Checkpoint và resume đáng tin cậy

### 4.1. Checkpoint biểu diễn điều gì?

Checkpoint ghi nhận tiến độ đã hoàn tất theo một đơn vị có thể xác minh. Ví dụ:

- Batch ID và khoảng khóa đã commit.
- Offset đã xử lý trong stream.
- Watermark thời gian hoặc source sequence.
- Partition state và số bản ghi thành công/thất bại.
- Version transform và snapshot nguồn được dùng.

Checkpoint cần có định nghĩa chính xác. “Đã đọc tới ID 5000” không đồng nghĩa “đã ghi thành công mọi bản ghi tới ID 5000”. Cursor đọc và watermark commit là hai khái niệm khác nhau.

### 4.2. Ghi dữ liệu và checkpoint theo thứ tự an toàn

Nếu target write và checkpoint nằm trong cùng database transaction, có thể commit chúng cùng nhau để bảo đảm tiến độ và dữ liệu đồng nhất. Nếu nằm ở hai hệ thống khác nhau, cần thiết kế theo hướng at-least-once và idempotent, hoặc dùng một cơ chế điều phối/outbox phù hợp.

Nguyên tắc an toàn thường là: chỉ đánh dấu một batch hoàn tất sau khi mọi thay đổi của batch đã được commit và xác minh theo tiêu chí. Nếu checkpoint cập nhật trước target commit, lỗi giữa hai bước có thể làm resume bỏ qua dữ liệu chưa ghi. Nếu target commit trước checkpoint, lỗi có thể khiến batch được chạy lại; idempotency phải xử lý trường hợp đó.

### 4.3. Ví dụ bảng checkpoint

```sql
CREATE TABLE migration_checkpoint (
    migration_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    last_committed_key BIGINT,
    source_watermark TEXT,
    transform_version TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (migration_id, partition_id)
);
```

Các trường cần điều chỉnh theo nguồn dữ liệu. Nếu khóa không phải số nguyên, dùng kiểu phù hợp hoặc lưu cursor có cấu trúc. Không dùng một checkpoint toàn cục nếu các partition có thể tiến độ độc lập.

### 4.4. Resume theo keyset và watermark

Với bảng có khóa tăng dần, tác vụ có thể đọc các bản ghi có khóa lớn hơn `last_committed_key`, theo thứ tự ổn định và giới hạn batch. Tuy nhiên, nếu source cho phép cập nhật bản ghi cũ sau khi cursor đã đi qua, keyset đơn thuần có thể bỏ sót thay đổi. Khi đó cần snapshot nhất quán, updated_at watermark có overlap window, CDC hoặc một lượt reconciliation sau copy.

Với stream, offset hoặc sequence cần được commit theo partition. Không lấy offset cao nhất toàn topic để đại diện cho mọi partition. Consumer group, rebalance và retention có thể ảnh hưởng đến khả năng resume; cần lưu và giám sát trạng thái theo từng partition.

### 4.5. Lease và ngăn nhiều worker cùng tiếp tục

Nếu có nhiều worker hoặc operator, cần ngăn hai tiến trình cùng xử lý một partition không an toàn. Dùng lease có thời hạn, lock, compare-and-swap hoặc cơ chế scheduler. Lease cần có fencing token hoặc version tăng dần để worker cũ không thể tiếp tục ghi sau khi lease đã được cấp cho worker mới.

Không giữ lock lâu hơn cần thiết hoặc dựa vào lock trong bộ nhớ của một process. Khi process chết, lock phải được giải phóng hoặc hết hạn theo cơ chế đã định. Cần xử lý trường hợp worker cũ sống lại sau network partition.

### 4.6. Khôi phục checkpoint bị hỏng hoặc thiếu

Nếu checkpoint không hợp lệ, không tự đặt cursor về đầu hoặc về cuối. Đầu tiên đối chiếu target, operation log, batch manifest và source watermark để xác định phần đã commit. Có thể tạo checkpoint mới sau reconciliation có kiểm soát. Ghi lại lý do, người phê duyệt và bằng chứng của việc tái dựng tiến độ.

## 5. Batch, thứ tự và tính toàn vẹn quan hệ

### 5.1. Chọn kích thước batch

Batch nhỏ giảm thời gian transaction và blast radius, nhưng tăng overhead và số checkpoint. Batch lớn tăng throughput nhưng có thể giữ lock lâu, tạo WAL lớn, tăng replication lag hoặc gây timeout. Kích thước nên được thử trên dữ liệu và hạ tầng đại diện.

Theo dõi sau mỗi batch:

- Thời gian đọc, transform và ghi.
- Số bản ghi đọc, ghi, skip, lỗi và quarantine.
- CPU, memory, I/O, connection pool và lock wait.
- Replication lag, queue lag và latency của dịch vụ production.
- Kích thước transaction/log và thời gian commit.

Có thể tự động giảm tốc hoặc tạm dừng khi vượt ngưỡng, thay vì đợi hệ thống downstream quá tải.

### 5.2. Thứ tự parent-child và constraint

Với dữ liệu quan hệ, thường cần nạp parent trước child hoặc dùng cơ chế defer constraint có kiểm soát. Ví dụ, customer phải tồn tại trước order tham chiếu customer đó. Nếu xử lý song song, cần mapping ID nguồn-đích ổn định và cách xử lý bản ghi tham chiếu chưa có.

Không tắt constraint trong production chỉ để migration chạy nhanh nếu chưa đánh giá khả năng tạo dữ liệu mồ côi. Nếu constraint được hoãn hoặc tắt trong cửa sổ migration, phải có bước xác minh và bật lại trước khi hoàn tất.

### 5.3. Phân vùng và xử lý song song

Có thể chia tác vụ theo tenant, shard, partition hoặc dải khóa. Các partition nên độc lập về checkpoint và có cách xác định tổng tiến độ. Chọn khóa phân vùng tránh skew; nếu một tenant lớn chiếm phần lớn dữ liệu, chia đều theo số partition không đảm bảo tải đều.

Concurrency phải giới hạn theo capacity của source, target và downstream. Tăng worker có thể tăng contention, deadlock hoặc rate limit. Cần kiểm thử cả tải tổng và partition nóng.

### 5.4. Xử lý dữ liệu lỗi

Không để một bản ghi lỗi làm mất khả năng tiếp tục toàn bộ tác vụ nếu có thể cô lập an toàn. Đưa bản ghi lỗi vào quarantine/dead-letter store với source key, error category, transform version và tham chiếu evidence. Bảo vệ dữ liệu nhạy cảm và tránh ghi toàn bộ payload vào log.

Phân biệt lỗi tạm thời như timeout với lỗi dữ liệu xác định như giá trị không hợp lệ. Lỗi tạm thời có thể retry có giới hạn; lỗi dữ liệu cần sửa mapping hoặc dữ liệu, sau đó rerun đúng phạm vi. Không retry vô hạn bản ghi poison vì nó có thể chặn partition hoặc tạo tải không cần thiết.

## 6. Retry và xử lý lỗi giữa chừng

### 6.1. Phân loại lỗi trước khi retry

| Nhóm lỗi | Ví dụ | Hành động phù hợp |
|---|---|---|
| Transient | Timeout, connection reset, throttling tạm thời | Retry có backoff và jitter, giới hạn số lần |
| Capacity | Quota, connection pool hoặc disk gần giới hạn | Giảm tốc/tạm dừng, mở rộng có kiểm soát hoặc chờ capacity |
| Data validation | Thiếu trường bắt buộc, giá trị ngoài miền | Quarantine, sửa nguồn/mapping và rerun phạm vi cụ thể |
| Conflict | Target đã thay đổi hoặc version không khớp | Đọc lại trạng thái, áp dụng conflict policy hoặc chuyển owner quyết định |
| Permission | Credential hết hạn hoặc quyền thiếu | Dừng, xác minh identity và quyền; không retry mù quáng |
| Logic/bug | Transform sai, schema không tương thích | Dừng phiên bản lỗi, sửa code, tăng transform version và đánh giá rerun |
| Unknown | Kết quả commit không rõ sau mất kết nối | Đối chiếu target/operation log trước khi chạy lại |

### 6.2. Backoff và retry budget

Retry nên có giới hạn số lần, tổng thời gian và exponential backoff với jitter. Retry budget giúp tránh một tác vụ lỗi liên tục tiêu thụ toàn bộ tài nguyên. Với hệ thống phụ thuộc có rate limit, tuân thủ `Retry-After` hoặc cơ chế tương đương nếu có.

Không retry mọi mã lỗi giống nhau. Lỗi xác thực, schema hoặc constraint thường không tự hết khi gửi lại ngay. Retry quá nhiều có thể khuếch đại sự cố và làm giảm capacity cho giao dịch production.

### 6.3. Kết quả không rõ sau timeout

Một trường hợp khó là client gửi lệnh ghi, target commit thành công nhưng phản hồi bị mất. Client chỉ thấy timeout và không biết commit đã xảy ra chưa. Không thể kết luận thao tác thất bại chỉ từ việc không nhận được response.

Trước khi retry, tra operation ID, source key hoặc target record để xác định kết quả. Nếu không thể xác định, thiết kế idempotency key hoặc unique constraint để lần gửi lại không tạo side effect mới.

### 6.4. Poison record và quarantine

Quarantine cần lưu đủ thông tin để xử lý nhưng không biến thành kho dữ liệu nhạy cảm không kiểm soát. Ghi lý do, mã lỗi, source identifier, thời điểm, run ID, transform version và trạng thái xử lý. Payload đầy đủ chỉ lưu nếu cần thiết, được mã hóa và có retention.

Khi sửa lỗi, không xóa dấu vết lần thất bại. Tạo một attempt mới liên kết với record cũ để có thể chứng minh bản ghi đã được sửa và xử lý lại như thế nào.

## 7. Đối soát dữ liệu nguồn và đích

### 7.1. Đối soát số lượng

So sánh số lượng theo cùng phạm vi và cùng snapshot/watermark. Phân biệt:

- Tổng số bản ghi nguồn đủ điều kiện.
- Số bản ghi đã đọc.
- Số bản ghi transform thành công.
- Số bản ghi ghi mới hoặc cập nhật ở đích.
- Số bản ghi skip theo quy tắc.
- Số bản ghi lỗi hoặc quarantine.
- Số bản ghi đích ngoài phạm vi migration.

Không yêu cầu source count luôn bằng target count nếu có filter, loại bỏ hợp lệ, gộp hoặc tách bản ghi. Cần có quy tắc mapping giải thích được chênh lệch.

### 7.2. Đối soát theo khóa

Dùng khóa ổn định để tìm bản ghi thiếu, thừa hoặc trùng. Có thể tạo manifest ID nguồn theo partition và so sánh với mapping ID đích. Với tập dữ liệu lớn, dùng phân vùng, hash theo nhóm hoặc phép đối chiếu incremental để tránh truy vấn gây tải cao.

Đối soát theo count tổng thể có thể bỏ sót hai lỗi bù trừ: một bản ghi bị thiếu và một bản ghi bị thừa vẫn cho cùng tổng số. Vì vậy, kết hợp count với key-level reconciliation hoặc checksum theo bucket.

### 7.3. Checksum và aggregate

Checksum hoặc hash giúp so sánh tập dữ liệu mà không cần đọc lại toàn bộ nội dung trong báo cáo. Cần chuẩn hóa cách serialize, thứ tự trường, null, encoding, timezone và kiểu số trước khi hash. Nếu source và target có transform, hash byte-for-byte thường không phù hợp; phải tính hash trên representation chuẩn hóa hoặc so sánh giá trị sau transform.

Aggregate như tổng tiền, số lượng theo trạng thái, min/max timestamp hoặc tổng số item có thể phát hiện sai lệch. Tuy nhiên aggregate không chứng minh mọi bản ghi đúng. Dùng nhiều phép kiểm tra độc lập và sample có chủ đích.

### 7.4. Đối soát invariant nghiệp vụ

Kiểm tra các điều kiện có ý nghĩa nghiệp vụ, ví dụ:

- Tổng các dòng chi tiết bằng tổng header theo quy tắc làm tròn.
- Mỗi order tham chiếu tới customer hợp lệ.
- Không có hai giao dịch có cùng business key trong phạm vi phải duy nhất.
- Trạng thái thanh toán và trạng thái đơn hàng phù hợp với state machine.
- Số dư đầu kỳ cộng phát sinh bằng số dư cuối kỳ.
- Mỗi event cần thiết có trạng thái publish/consume được đối soát.

Invariant phải được xác nhận bởi data owner hoặc chủ nghiệp vụ. Một phép so sánh kỹ thuật có thể cho kết quả khớp nhưng không đảm bảo quy tắc nghiệp vụ đã được bảo toàn.

### 7.5. Đối soát incremental khi source còn thay đổi

Nếu source tiếp tục nhận ghi trong lúc migration, một snapshot count tại thời điểm bắt đầu sẽ không khớp với target tại thời điểm kết thúc. Cần định nghĩa snapshot, watermark hoặc CDC boundary. Có thể thực hiện initial copy tới watermark, đồng bộ thay đổi phát sinh sau đó, rồi đối soát phần delta trước cutover.

Nếu dùng updated_at watermark, xử lý timestamp trùng và cập nhật đến muộn. Một overlap window có thể đọc lại một khoảng thời gian để giảm bỏ sót, nhưng cần idempotency ở target. Không dựa vào đồng hồ của nhiều hệ thống nếu chúng không đồng bộ hoặc timestamp không phản ánh thứ tự commit.

## 8. Cutover và quản lý tính nhất quán

### 8.1. Các giai đoạn migration

Một migration có thể chia thành:

1. **Prepare:** tạo schema/target, mapping, quyền và giám sát.
2. **Initial load:** copy dữ liệu nền theo snapshot hoặc watermark.
3. **Catch-up:** áp dụng thay đổi phát sinh sau initial load.
4. **Reconciliation:** so sánh dữ liệu và invariant.
5. **Cutover:** chuyển luồng đọc/ghi theo kế hoạch.
6. **Stabilization:** theo dõi lỗi, độ trễ, sai lệch và khả năng rollback.
7. **Decommission:** ngừng nguồn cũ sau thời gian lưu giữ và phê duyệt.

Mỗi giai đoạn cần tiêu chí vào/ra. Không cutover chỉ vì initial load hoàn tất nếu delta chưa được xử lý hoặc đối soát chưa đạt.

### 8.2. Dual-write và dual-read

Dual-write có thể ghi vào cả source và target trong giai đoạn chuyển đổi, nhưng tạo rủi ro một bên thành công còn bên kia thất bại. Nếu không có distributed transaction, cần outbox, retry, idempotency và reconciliation để phát hiện lệch.

Dual-read có thể so sánh kết quả source và target trong shadow mode trước khi trả kết quả cho người dùng. Cần giới hạn tải phát sinh và tránh để dữ liệu nhạy cảm đi qua log so sánh. Nếu kết quả khác nhau, xác định hệ thống nào đang là nguồn chuẩn và cách phân loại mismatch.

### 8.3. Cutover có cửa sổ đóng ghi

Một cách đơn giản hơn là dừng hoặc hạn chế ghi trong một cửa sổ, đồng bộ delta cuối, đối soát rồi chuyển traffic. Phương án này dễ xác định điểm nhất quán hơn nhưng cần downtime hoặc chế độ chỉ đọc. Cần được chủ nghiệp vụ phê duyệt và truyền thông.

### 8.4. Rollback sau cutover

Rollback sau khi target đã nhận ghi mới phức tạp hơn rollback trước cutover. Dữ liệu mới có thể chưa tồn tại ở source cũ. Chuyển traffic trở lại mà không đồng bộ ngược sẽ làm mất hoặc phân nhánh dữ liệu.

Trước cutover, xác định điều kiện rollback, khoảng thời gian được phép, hướng đồng bộ ngược, nguồn chuẩn tại từng thời điểm và người có quyền quyết định. Nếu không thể đồng bộ ngược an toàn, có thể cần forward-fix trên target thay vì quay lại source.

## 9. Vận hành tác vụ dài hạn và khả năng quan sát

### 9.1. Trạng thái tác vụ

Nên có state machine rõ, ví dụ:

```text
PENDING -> RUNNING -> PAUSED -> RUNNING -> VERIFYING -> COMPLETED
                 \-> FAILED -> RETRYABLE / QUARANTINED
                 \-> CANCELLED
```

Mỗi trạng thái cần quy định ai hoặc thành phần nào có thể chuyển, điều kiện hợp lệ và hành động tiếp theo. `COMPLETED` chỉ được đặt sau reconciliation đạt tiêu chí, không chỉ sau khi worker xử lý hết input.

### 9.2. Metrics và dashboard

Theo dõi:

- Records discovered, read, transformed, inserted, updated, skipped và failed.
- Batch duration, throughput và checkpoint age.
- Retry count, retry delay, quarantine count và lỗi theo nhóm.
- Source lag, target write latency, replication lag và queue backlog.
- Time remaining theo tốc độ hiện tại và deadline nghiệp vụ.
- Reconciliation mismatch theo partition, entity và loại invariant.
- Tài nguyên dùng bởi job và ảnh hưởng tới workload production.

Dashboard cần thể hiện tiến độ và độ tin cậy của tiến độ. Một thanh progress 99% không hữu ích nếu 1% cuối là partition lớn nhất hoặc chứa phần lớn bản ghi lỗi.

### 9.3. Logging và audit

Log cần có migration ID, run ID, batch ID, partition, source key hoặc ID đã được bảo vệ, transform version và error category. Tránh ghi payload nhạy cảm đầy đủ. Audit trail cần ghi ai khởi chạy, tạm dừng, resume, rerun, thay đổi tham số hoặc phê duyệt cutover.

### 9.4. Pause, cancel và resume

Pause nên ngừng nhận batch mới và cho batch đang chạy hoàn tất hoặc dừng tại ranh giới an toàn. Cancel cần xác định có cleanup hay chỉ đánh dấu dừng. Resume phải kiểm tra version code, cấu hình, checkpoint, quyền và trạng thái target trước khi tiếp tục.

Nếu transform version thay đổi giữa các run, không tự động resume checkpoint cũ với logic mới. Cần xác định có tương thích hay phải tạo migration run mới, hoặc rerun phạm vi đã xử lý theo kế hoạch được phê duyệt.

## 10. Ví dụ: chuyển dữ liệu khách hàng sang hệ thống mới

Giả sử tổ chức chuyển 5 triệu hồ sơ khách hàng từ hệ thống cũ sang Customer Platform mới. Mỗi hồ sơ được chuẩn hóa email, ánh xạ mã vùng và gắn một `target_customer_id`. Source vẫn nhận cập nhật trong giai đoạn initial load.

### 10.1. Thiết kế phạm vi và mapping

Nhóm tạo `migration_id` cố định, version transform và snapshot/watermark ban đầu. Dữ liệu được chia theo dải `source_customer_id`. Bảng mapping lưu source system, source ID, target ID và transform version với unique key để rerun không tạo mapping trùng.

### 10.2. Initial load và checkpoint

Worker đọc theo keyset pagination, xử lý batch 5.000 bản ghi và ghi target cùng checkpoint trong transaction nếu cùng database. Nếu target và checkpoint nằm ở hệ thống khác nhau, thiết kế theo at-least-once với upsert idempotent và operation log. Mỗi partition có checkpoint riêng.

### 10.3. Xử lý lỗi giữa batch

Một batch gặp timeout sau khi gửi write. Worker không biết target đã commit hay chưa. Nó tra operation ID và mapping theo source key. Nếu bản ghi đã tồn tại với cùng source version và transform version, ghi nhận đã xử lý; nếu không, tiếp tục upsert. Bản ghi có email không hợp lệ được đưa vào quarantine thay vì retry liên tục.

### 10.4. Resume sau khi worker crash

Worker mới lấy lease partition, đọc checkpoint cuối cùng đã commit và kiểm tra version transform. Nó tiếp tục từ khóa kế tiếp. Nếu batch cuối có thể đã commit nhưng checkpoint chưa cập nhật, upsert và unique key bảo đảm xử lý lại không tạo bản ghi trùng.

### 10.5. Catch-up và reconciliation

Sau initial load, CDC áp dụng thay đổi mới hơn watermark. Nhóm đối soát count theo partition, ID thiếu/thừa, checksum trên representation chuẩn hóa và phân bố trạng thái. Một số bản ghi không khớp do cập nhật source đến muộn được xử lý trong delta catch-up.

### 10.6. Cutover

Khi delta lag về gần 0 và invariant đạt, nhóm mở cửa sổ hạn chế ghi, áp dụng delta cuối, chạy reconciliation cuối và chuyển luồng đọc/ghi sang target. Source được giữ ở chế độ bảo toàn theo thời hạn đã phê duyệt. Nếu target gặp lỗi sau khi nhận ghi mới, rollback phải xét dữ liệu mới phát sinh; không chuyển lại source một cách mù quáng.

Ví dụ này minh họa rằng checkpoint chỉ quản lý tiến độ, idempotency cho phép chạy lại an toàn và reconciliation xác nhận dữ liệu cuối. Không cơ chế nào thay thế được hai cơ chế còn lại.

## 11. Quy trình xử lý khi tác vụ thất bại

### Bước 1: Dừng hoặc giới hạn tác vụ

Nếu lỗi có thể ảnh hưởng dữ liệu hoặc production, pause tại ranh giới batch an toàn. Không tiếp tục tăng concurrency hoặc chạy lại toàn bộ trước khi xác định trạng thái commit.

### Bước 2: Xác định run và checkpoint

Thu thập migration ID, run ID, transform version, partition, batch cuối, checkpoint, operation log và lỗi gần nhất. Xác minh worker nào đang giữ lease và không có run khác cùng ghi phạm vi.

### Bước 3: Xác định trạng thái target

Tra các source key hoặc operation ID trong target. Xác định batch nào đã commit, bản ghi nào chưa ghi, bản ghi nào có kết quả không rõ và side effect nào đã phát. Không suy ra trạng thái chỉ từ log phía client.

### Bước 4: Phân loại lỗi

Phân biệt transient, capacity, data validation, conflict, permission, logic bug và unknown commit outcome. Chọn retry, quarantine, sửa code, điều chỉnh quota hoặc điều tra sâu theo nhóm.

### Bước 5: Chọn resume hay rerun

Resume nếu checkpoint đáng tin và logic hiện tại tương thích. Rerun phạm vi nếu thao tác idempotent hoặc có thể kiểm soát duplicate. Nếu không xác định được trạng thái, chạy reconciliation trước để dựng lại phạm vi đã commit.

### Bước 6: Đối soát sau xử lý

Kiểm tra count, key set, aggregate, checksum và invariant. Xác nhận các event/downstream side effect đã được xử lý hoặc có kế hoạch bù.

### Bước 7: Cập nhật trạng thái và báo cáo

Ghi nguyên nhân, phạm vi, số bản ghi ảnh hưởng, hành động, kết quả, quyết định và owner. Nếu có sai lệch chưa giải quyết, giữ trạng thái không hoàn tất và chuyển cấp theo runbook.

## 12. Bằng chứng cho Operational Readiness Review

| Hạng mục | Bằng chứng cần có | Cách xác minh |
|---|---|---|
| Task semantics | Định nghĩa rerun, resume, cancel, pause và completion | Kiểm tra state machine và quy trình vận hành |
| Idempotency | Source key, unique constraint, operation ID, consumer dedup | Chạy lại một batch thử và xác minh không duplicate |
| Checkpoint | Schema, commit order, partition cursor và lease | Dừng worker ở các điểm lỗi khác nhau rồi resume |
| Transform | Version, mapping, deterministic rule và schema compatibility | Chạy cùng input nhiều lần và so sánh kết quả |
| Retry | Error classification, backoff, retry budget và quarantine | Mô phỏng timeout, throttling và poison record |
| Reconciliation | Count, key-level, aggregate, checksum và invariant | Đối chiếu source/target trên cùng snapshot/watermark |
| Side effect | Outbox, event ID, consumer idempotency và downstream state | Replay có kiểm soát và kiểm tra không phát sinh tác động trùng |
| Cutover | Watermark, delta lag, freeze window và rollback decision | Diễn tập cutover/catch-up và kiểm tra điều kiện quay lui |
| Observability | Progress, checkpoint age, mismatch, alert và runbook | Xác minh người trực nhận cảnh báo và biết cách xử lý |
| Audit | Run history, approval, actor, script version và evidence | Tái dựng một run từ lúc bắt đầu tới khi hoàn tất |

### 12.1. Tiêu chí hoàn tất

Không đánh dấu migration hoàn tất chỉ vì worker đã đọc hết source. Cần tối thiểu:

- Mọi partition nằm trong phạm vi đã kết thúc hoặc có ngoại lệ được phê duyệt.
- Không còn run/worker khác ghi cùng phạm vi ngoài kế hoạch.
- Checkpoint và operation log phản ánh đúng dữ liệu đã commit.
- Bản ghi lỗi được xử lý hoặc quarantine với owner và quyết định rõ.
- Reconciliation đạt ngưỡng và invariant nghiệp vụ đã xác nhận.
- Delta/CDC lag đạt điều kiện cutover nếu source còn thay đổi.
- Side effect và hệ thống downstream đã được đối soát.
- Bằng chứng, runbook, owner và quyết định cutover được lưu.

Nếu một điều kiện chưa đạt, trạng thái nên là `VERIFYING`, `PARTIAL` hoặc `BLOCKED` theo state model thay vì `COMPLETED`.

## 13. Checklist thiết kế và vận hành

### Trước khi chạy

- [ ] Xác định source of truth, target và giai đoạn chuyển quyền đọc/ghi.
- [ ] Có migration ID, run ID, transform version và phạm vi ổn định.
- [ ] Xác định semantics rerun, resume, pause, cancel và completion.
- [ ] Transform deterministic hoặc có quy tắc version hóa rõ.
- [ ] Target có unique key/idempotency cho dữ liệu và side effect cần thiết.
- [ ] Checkpoint phản ánh batch đã commit; partition có trạng thái riêng.
- [ ] Có lease/fencing nếu nhiều worker có thể chạy đồng thời.
- [ ] Batch size, concurrency và rate limit đã được kiểm thử.
- [ ] Có quarantine, error classification và retry budget.
- [ ] Có kế hoạch reconciliation, cutover và rollback/forward-fix.

### Khi tác vụ đang chạy

- [ ] Theo dõi read/write/skip/fail count, throughput và checkpoint age.
- [ ] Theo dõi resource usage, target latency, replication lag và downstream backlog.
- [ ] Không chạy hai worker cùng partition ngoài cơ chế đã kiểm soát.
- [ ] Lưu run history, batch ID, operation ID và transform version.
- [ ] Pause khi vượt ngưỡng hoặc phát hiện mismatch bất thường.
- [ ] Xác định trạng thái commit trước khi retry sau timeout.

### Khi resume hoặc rerun

- [ ] Xác minh checkpoint và trạng thái target.
- [ ] Kiểm tra transform version và schema tương thích.
- [ ] Xác định chính xác partition/batch/phạm vi sẽ xử lý lại.
- [ ] Xác minh idempotency và side effect downstream.
- [ ] Không bỏ qua quarantine hoặc conflict chưa có quyết định.
- [ ] Ghi liên kết giữa run mới và run trước.

### Trước khi hoàn tất/cutover

- [ ] Đối soát count, key set, aggregate/checksum và invariant.
- [ ] Xử lý bản ghi thiếu, thừa, trùng và quarantine.
- [ ] Delta/CDC lag đạt ngưỡng đã định.
- [ ] Side effect và hệ thống phụ thuộc đã đồng bộ.
- [ ] Có quyết định cutover và rollback được phê duyệt.
- [ ] Bằng chứng và xác nhận của data owner được lưu.

## 14. Những sai lầm thường gặp

**Coi timeout là bằng chứng write thất bại.** Target có thể đã commit nhưng response bị mất. Tra operation ID hoặc trạng thái đích trước khi retry.

**Cập nhật checkpoint trước khi ghi dữ liệu.** Lỗi giữa hai bước có thể làm resume bỏ qua bản ghi. Commit checkpoint cùng dữ liệu khi có thể; nếu không, dùng at-least-once và idempotency.

**Dùng offset pagination trên dữ liệu đang thay đổi.** Insert/delete có thể làm dịch chuyển offset. Dùng snapshot, keyset, watermark hoặc CDC phù hợp.

**Rerun với transform version mới mà không đánh giá.** Kết quả có thể khác và ghi đè dữ liệu đích. Version hóa transform và xác định phạm vi reprocessing.

**Dựa vào count tổng thể.** Bản ghi thiếu và thừa có thể bù nhau. Kết hợp key-level, aggregate, checksum và invariant.

**Giả định exactly-once ở mọi tầng.** Broker, database và API ngoài có semantics riêng. Thiết kế idempotency tại từng ranh giới và reconciliation cho side effect.

**Retry poison record vô hạn.** Một bản ghi lỗi có thể chặn partition và tạo tải. Quarantine lỗi xác định, retry có giới hạn cho lỗi tạm thời.

**Cho nhiều worker cùng ghi một partition.** Có thể tạo race và checkpoint sai. Dùng lease, fencing hoặc cơ chế điều phối có thể kiểm chứng.

**Cutover khi chỉ initial load hoàn tất.** Delta phát sinh sau snapshot có thể chưa được áp dụng. Catch-up và reconciliation trước cutover.

**Rollback về source sau khi target đã nhận ghi mới.** Dữ liệu mới có thể bị mất. Xác định nguồn chuẩn, đồng bộ ngược hoặc forward-fix trước khi quyết định.

**Log payload để dễ debug.** Có thể làm lộ dữ liệu nhạy cảm. Dùng ID, error category, checksum và evidence được bảo vệ.

## 15. Duy trì năng lực chuyển đổi dữ liệu

Thiết kế rerun, resume và reconciliation cần được xem là một phần của vận hành dịch vụ, không chỉ là chi tiết của script migration. Mỗi tác vụ quan trọng nên có owner, runbook, trạng thái rõ, version logic, giới hạn tải và lịch sử thực thi có thể truy xuất.

Sau mỗi lần chuyển đổi hoặc backfill, xem lại thời gian thực tế, tỷ lệ lỗi, checkpoint recovery, mismatch, số lần rerun và ảnh hưởng tới production. Cập nhật batch size, retry policy, alert và quy trình xử lý ngoại lệ dựa trên bằng chứng. Khi schema, nguồn dữ liệu hoặc logic transform thay đổi, đánh giá lại tính tương thích của checkpoint và khả năng rerun.

Service owner cần xác nhận nguồn dữ liệu chuẩn và điều kiện cutover; data owner xác nhận mapping và invariant; đội kỹ thuật chịu trách nhiệm idempotency, checkpoint và giới hạn; đội vận hành cần runbook để pause/resume, điều tra và chuyển cấp. Bằng chứng ORR phải cho thấy một tác vụ có thể thất bại giữa chừng, được tiếp tục hoặc chạy lại có kiểm soát, rồi được đối soát trước khi coi là hoàn tất.

Khi rerun, resume và reconciliation được thiết kế cùng nhau, tác vụ chuyển đổi có thể phục hồi sau lỗi mà không đánh đổi tính toàn vẹn dữ liệu. Đội vận hành biết chính xác điều gì đã commit, điều gì cần xử lý lại, sai lệch nào còn tồn tại và ai có quyền quyết định bước tiếp theo.
