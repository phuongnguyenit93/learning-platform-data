# Tổng hợp kết quả và xác định trạng thái hoàn thành toàn công việc

> **Chương:** Xử lý theo lô  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Tập hợp kết quả từ nhiều phần việc độc lập, xác nhận đã xử lý đúng phạm vi đầu vào, đối soát số liệu và chỉ đánh dấu toàn bộ batch job thành công sau khi đầu ra đã được công bố an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hoàn thành một task/partition**, **đã xử lý hết đầu vào**, **đã hợp nhất kết quả**, **đã công bố đầu ra** và **hoàn thành toàn công việc**.
2. Thiết kế **job manifest** mô tả snapshot, danh sách phần việc dự kiến, ranh giới đầu vào, phiên bản quy tắc và tiêu chí chấp nhận.
3. Sử dụng **fan-in/barrier** để chờ đúng tập kết quả, không nhầm số message thành công với số partition đã hoàn tất.
4. Gộp chính xác các partial aggregate theo khóa với **`count`/`sum`/`min`/`max`**, phân biệt phép gộp hợp lệ với việc cộng trùng hoặc gộp nhầm dữ liệu.
5. Xây dựng **máy trạng thái job** có `RUNNING`, `VERIFYING`, `PUBLISHING`, `SUCCEEDED`, `FAILED` và các trạng thái chờ/chưa đầy đủ.
6. Dùng **Java 17, Collections và Stream API** để mô phỏng nhiều task, retry, duplicate report, kiểm tra thiếu partition, đối soát và ghi kết quả idempotent.
7. Giải thích những điều kiện cần cho **batch, micro-batch, streaming và hệ thống phân tán**: state, window, backpressure, retry, checkpoint, atomic commit và khả năng khôi phục.

## 1. “Đã chạy xong” không đồng nghĩa “công việc đã thành công”

Giả sử một batch xử lý giao dịch bán hàng được chia cho **ba partition** `P0`, `P1`, `P2`:

~~~text
P0: hoàn tất, doanh thu 45.000 VND
P1: đang retry do worker bị lỗi
P2: hoàn tất, doanh thu 80.000 VND
~~~

Nếu một coordinator nhìn thấy **hai báo cáo thành công** rồi tạo dashboard với tổng 125.000 VND, kết quả bị thiếu dữ liệu của `P1`. Nguy hiểm hơn, nếu `P0` được gửi báo cáo thành công hai lần sau timeout, coordinator có thể **nhầm hai message** ấy là hai phần việc khác nhau.

Vì vậy, batch job cần trả lời **nhiều câu hỏi độc lập**:

- **Tập đầu vào phải xử lý là gì?** Snapshot nào, những tệp/range/partition nào?
- **Mỗi phần việc đã kết thúc thật chưa?** Có báo lỗi, retry, dữ liệu chờ hoặc bị huỷ không?
- **Kết quả task thuộc đúng snapshot và rule version không?**
- **Kết quả từ các task có chồng lấn không?** Có double counting do replay không?
- **Đã đối soát mọi nhánh chưa?** Accepted, invalid, duplicate, filtered, pending?
- **Việc merge có bảo toàn số liệu và đơn vị không?**
- **Kết quả cuối đã được ghi bền vững và nhìn thấy nhất quán ở sink chưa?**
- **Trạng thái thành công có được ghi sau bước xác nhận sink không?**

### 1.1. Phạm vi của bài học

Trong module **DATA_PROCESSING**, batch job thường gồm nhiều bước:

~~~mermaid
flowchart LR
    A["Chốt input snapshot / manifest"] --> B["Chia partition"]
    B --> C1["Task P0"]
    B --> C2["Task P1"]
    B --> C3["Task P2"]
    C1 --> D["Fan-in + barrier"]
    C2 --> D
    C3 --> D
    D --> E["Đối soát & kiểm tra chất lượng"]
    E --> F["Staging / atomic publish"]
    F --> G["Job SUCCEEDED"]
    E -->|Không đạt| H["FAILED / INCOMPLETE"]
~~~

Mỗi task có thể làm các bước **chuẩn hóa, lọc, biến đổi, khử trùng lặp, gom nhóm và tổng hợp** bằng Java Collections/Stream API. Coordinator không nhất thiết giữ tất cả bản ghi gốc: nó có thể nhận **partial aggregate + metadata + bằng chứng về phạm vi đầu vào** rồi hợp nhất.

**Kết luận quan trọng:** Thành công toàn job là **một cam kết về phạm vi, tính đúng và công bố kết quả**, không phải chỉ là `allThreadsFinished == true`.

## 2. Phân biệt các cấp hoàn thành

| Cấp | Điều kiện điển hình | Chưa chứng minh được điều gì? |
| --- | --- | --- |
| **Bản ghi** | Decode, validate và phân loại xong | Các bản ghi khác cùng batch đã xử lý |
| **Task attempt** | Một lần thử đã kết thúc | Các attempt khác của cùng task không làm trùng output |
| **Task/partition** | Một kết quả của partition được coordinator chấp nhận | Những partition còn lại đã hoàn tất |
| **Stage** | Đủ các task bắt buộc của stage | Stage downstream hoặc sink đã commit |
| **Job computation** | Đủ partial, merge và đối soát hợp lệ | Đầu ra đã publish bền vững |
| **Job end-to-end** | Output được commit/đối chiếu và trạng thái terminal đã lưu | Downstream đã đọc, sử dụng hoặc đạt SLA kinh doanh |

### 2.1. Task attempt khác task identity

Một task logic `P1` có thể được chạy nhiều lần:

~~~text
P1 attempt-1 → FAILED
P1 attempt-2 → SUCCEEDED
P1 attempt-3 → chạy lại do coordinator chưa nhận được ack
~~~

**Task identity** là `P1`; **attempt identity** là một lần thử. Job cần đúng **một kết quả logic có hiệu lực cho P1**, không được tính số lần thử là số partition.

Nếu một attempt báo thành công nhưng coordinator hoặc sink mất kết nối, task có thể gửi lại. Đây là hành vi bình thường ở nhiều hệ thống **at-least-once**; coordinator phải chống tác động trùng theo khóa công việc.

### 2.2. “Không còn chạy” khác “đã được chấp nhận”

Một task đã ngừng có thể là:

- `SUCCEEDED`: có kết quả hợp lệ và đã được nhận/commit ở phạm vi task.
- `FAILED`: hết retry hoặc gặp lỗi không thể tiếp tục.
- `CANCELLED`: bị huỷ theo yêu cầu hoặc do job bị hủy.
- `TIMED_OUT`: không có heartbeat/tiến độ đúng hạn, cần xác định retry.
- `UNKNOWN`: mất liên lạc, chưa có bằng chứng kết quả.

Không nên đưa tất cả các trạng thái này vào cùng cột `finished=true` rồi coi là thành công.

## 3. Job manifest: câu trả lời cho “đủ” là gì?

Một coordinator **không thể chứng minh đã nhận đủ kết quả** nếu trước đó không biết chính xác những kết quả nào được mong đợi.

Ví dụ manifest:

~~~yaml
jobId: sales-2026-11-01-v1
inputSnapshot: snapshot-sales-2026-11-01T00:00:00Z
rulesVersion: sale-normalization-v3
currency: VND
partitioning:
  strategy: frozen-input-ranges
  expectedPartitions:
    - id: P0
      expectedRows: 4
    - id: P1
      expectedRows: 3
    - id: P2
      expectedRows: 4
qualityPolicy:
  maxInvalidRows: 2
  maxConflicts: 0
publish:
  mode: replace-versioned-snapshot
~~~

Đây là **mẫu hợp đồng minh họa**, không phải cấu hình bắt buộc của một batch framework cụ thể.

### 3.1. Trường nào cần có trong thực tế?

| Trường | Vai trò |
| --- | --- |
| `jobId`/`runId` | Định danh một lần chạy, giúp retry và ghi sink idempotent |
| `inputSnapshot` hoặc watermark đóng băng | Tránh nguồn thay đổi trong khi các task đọc |
| `sourceId` và danh sách file/range/partition | Xác định chính xác phần dữ liệu phải bao phủ |
| `expectedPartitions` | Cho phép kiểm tra đủ **tập ID**, không chỉ đủ số lượng |
| `expectedRows`/size/checksum (nếu biết) | Phát hiện đọc thiếu, sai phân vùng hoặc input đổi |
| `rulesVersion`, `schemaVersion` | Bảo đảm mọi task dùng cùng cách chuẩn hóa/lọc |
| `dedupScope` và `partitionStrategy` | Xác định key có thể xuất hiện ở nhiều partition không |
| `currency`, `numericUnit`, `timezone` | Ngăn merge số liệu khác đơn vị hoặc window |
| `qualityPolicy` | Điều kiện chấp nhận lỗi dữ liệu, quarantine và xung đột |
| `outputNamespace` và publish policy | Chỉ nơi/cách ghi một bản cuối nhất quán |

**Manifest phải được chốt trước khi quyết định completion.** Nếu task tự phát sinh thêm partition trong lúc chạy, coordinator cần mở rộng manifest bằng **giao thức có kiểm soát và version**; không được vô tình tuyên bố hoàn tất theo một danh sách cũ.

### 3.2. Đủ số lượng chưa chắc đủ định danh

Giả sử `expectedPartitions={P0,P1,P2}`. Coordinator nhận:

~~~text
P0 success
P0 success (replay)
P2 success
~~~

Ba message **không phải ba partition**. Kiểm tra phải là:

\[
\operatorname{keys}(\text{acceptedTaskResults})
=\operatorname{expectedPartitions}
\]

và mỗi giá trị của map đã qua kiểm tra. Nếu chỉ kiểm tra:

~~~java
if (messages.size() == expectedPartitions.size()) {
    publish();
}
~~~

thì có thể **bỏ sót P1 và tính P0 hai lần**.

### 3.3. Độ đầy đủ của dữ liệu không chỉ là số dòng

Hai partition cùng đọc **4 dòng** vẫn có thể đọc hai tập khác nhau. `expectedRows=4` giúp phát hiện thiếu ở mức thô nhưng **không chứng minh đầy đủ**.

Với pipeline nghiêm ngặt, nên kết hợp:

1. Snapshot/range nguồn bất biến hoặc version được chốt.
2. Phân vùng **không chồng lấn và bao phủ toàn bộ phạm vi**.
3. Fingerprint/checksum đối với input hoặc định danh file và ETag/độ dài.
4. Kiểm soát offset, transaction boundary và số lượng bản ghi theo nguồn.
5. Đối soát với snapshot/counter độc lập tại cùng mốc nếu có.

**Không coi checksum là phép bảo đảm tính đúng tuyệt đối** nếu không biết thuật toán và phạm vi được hash. Hash giúp phát hiện thay đổi với mức bảo đảm xác định bởi thuật toán, không thay thế hợp đồng nghiệp vụ.

## 4. Fan-out, fan-in và completion barrier

**Fan-out** chia một công việc lớn thành nhiều phần. **Fan-in** gom kết quả các phần về một hoặc nhiều tầng tổng hợp. **Barrier** là điểm không cho bước kế tiếp công bố thành công cho đến khi các điều kiện tiên quyết được đáp ứng.

~~~mermaid
flowchart TD
    A["Manifest: P0, P1, P2"] --> B["Fan-out"]
    B --> P0["P0: SUCCEEDED"]
    B --> P1["P1: attempt 1 FAILED → retry"]
    B --> P2["P2: SUCCEEDED"]
    P0 --> R["Registry keyed by partitionId"]
    P1 --> R
    P2 --> R
    R --> C{"Đúng tập P0,P1,P2?"}
    C -->|Chưa| W["WAITING / RETRY"]
    C -->|Đủ| V["MERGE + VERIFY"]
    V --> D{"Count, quality, số liệu OK?"}
    D -->|Không| F["FAILED / NEEDS_RECONCILIATION"]
    D -->|Có| S["PUBLISH → VERIFY → SUCCEEDED"]
~~~

### 4.1. Bốn yêu cầu của một barrier đúng

1. **Completeness:** Đủ mọi `partitionId` mong đợi.
2. **Validity:** Mỗi partition có kết quả hợp lệ cho đúng `jobId`, snapshot, schema và rule version.
3. **Uniqueness:** Một partition không được đóng góp nhiều lần vì retry/duplicate report.
4. **Durability:** Kết quả được chấp nhận phải lưu được qua lỗi ở coordinator hoặc có thể khôi phục/replay chính xác.

Nếu một phần việc còn `PENDING`, barrier **chưa vượt qua**. Nếu có một task lỗi không thể retry và hợp đồng yêu cầu toàn bộ input, job phải `FAILED` hoặc `INCOMPLETE`, không công bố `SUCCEEDED`.

### 4.2. Có lúc nào được công bố partial?

Có, nếu đầu ra **được gắn nhãn rõ**:

- `PROVISIONAL`: kết quả tạm, có thể thay đổi.
- `PARTIAL`: chỉ bao phủ một tập partition được chỉ ra.
- `FINAL`: đủ phạm vi và tiêu chí chốt theo hợp đồng.

Ví dụ dashboard phục vụ quan sát trong lúc job chạy có thể hiển thị `P0+P2=125.000 VND`, **nhưng phải ghi rõ `P1 missing`** và tuyệt đối không dùng nó thay cho báo cáo doanh thu cuối.

## 5. Gộp partial aggregate mà không tính trùng

Giả sử mỗi task đã hoàn tất chuẩn hóa, validation, dedup theo phạm vi được thiết kế và gửi một partial:

~~~text
Partition P0:
  PEN  events=2, units=5, revenue=25.000 VND
  BOOK events=1, units=1, revenue=20.000 VND

Partition P1:
  PEN  events=1, units=1, revenue=5.000 VND
  BOOK events=1, units=2, revenue=40.000 VND

Partition P2:
  BOOK events=1, units=1, revenue=20.000 VND
  USB  events=1, units=2, revenue=60.000 VND
~~~

Fan-in đúng:

| SKU | Số sự kiện | Tổng sản phẩm | Doanh thu |
| --- | ---: | ---: | ---: |
| BOOK | 3 | 4 | **80.000 VND** |
| PEN | 3 | 6 | **30.000 VND** |
| USB | 1 | 2 | **60.000 VND** |
| **Tổng** | **7** | **12** | **170.000 VND** |

### 5.1. Phép gộp phù hợp với `count` và `sum`

Trạng thái cho mỗi SKU:

\[
S=(events,units,revenueVnd)
\]

Hai partial \(A\) và \(B\) được gộp:

\[
A\oplus B
=(A.events+B.events,\;
  A.units+B.units,\;
  A.revenue+B.revenue)
\]

Sử dụng `Math.addExact` để phát hiện overflow:

~~~java
record Metric(long events, long units, long revenueVnd) {
    Metric plus(Metric other) {
        return new Metric(
            Math.addExact(events, other.events),
            Math.addExact(units, other.units),
            Math.addExact(revenueVnd, other.revenueVnd)
        );
    }
}
~~~

Khi `events`, `units`, `revenue` là các đóng góp không âm và tất cả đều cùng đơn vị, phép cộng toán học có tính kết hợp/giao hoán và phù hợp để fan-in. **Kiểm tra overflow cũng phải xảy ra khi gộp các partial**, không chỉ trong từng task.

### 5.2. Điều kiện tiên quyết: các phần dữ liệu không chồng lấn

Tính kết hợp của phép cộng **không ngăn cộng trùng**. Hai worker cùng xử lý `E-01` rồi đều cộng 10.000 VND sẽ làm tổng tăng 20.000 VND dù cả hai partial nhìn có vẻ hợp lệ.

Cần ít nhất một trong những điều kiện:

- Source ranges đã được thiết kế không chồng lấn, bảo đảm một event logic chỉ xuất hiện một lần.
- **Partition theo dedup key**, khiến mọi replay cùng `eventId` đi vào một vùng xử lý có trạng thái nhất quán.
- Dedup toàn cục trước fan-in, hoặc một cơ chế idempotency tương đương bảo đảm đúng phạm vi.

**Không được kết luận** việc dùng `Set<eventId>` riêng trong mỗi task tự động cung cấp dedup **xuyên partition**.

### 5.3. Những aggregate không được gộp theo cách ngây thơ

| Chỉ số | Phép gộp đúng | Sai lầm cần tránh |
| --- | --- | --- |
| `count` | Cộng count | Đếm report retry hai lần |
| `sum` | Cộng sum cùng đơn vị với overflow check | Cộng dữ liệu chồng lấn |
| `min/max` | Gộp `min`/`max`, xử lý nhóm rỗng | Coi 0 là min của nhóm rỗng |
| `average` | Gộp `(sum,count)` rồi chia | Lấy trung bình của hai trung bình không trọng số |
| `p95/p99` | Merge dữ liệu hoặc histogram/sketch tương thích | Lấy trung bình các giá trị p95 của task |
| Distinct count | Hợp tập khóa hoặc cấu trúc sketch hợp lệ | Cộng các số distinct của partition khi key có thể trùng |
| Top-k | Merge ứng viên theo thuật toán đúng | Gộp danh sách top-k rồi tin luôn đã đủ khi có tie/restriction |
| State có `SET/ADD` | Xử lý theo thứ tự/version nghiệp vụ | Xem như phép cộng không phụ thuộc thứ tự |

## 6. Đối soát trước khi công bố kết quả

Đừng chỉ kiểm tra `sumBySku` cuối cùng. Cần kiểm chứng **số lượng bản ghi** và **nhánh phân loại**.

### 6.1. Bất biến phân loại trong một partition

Với mỗi input row được phân loại đúng một nhánh:

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}+
N_{\mathrm{filtered}}+
N_{\mathrm{pending}}
\]

Những nhánh không sử dụng có giá trị 0. Bài thực hành dưới đây dùng `ACCEPTED`, `DUPLICATE`, `INVALID`, `CONFLICT` và **không có** `FILTERED` hay `PENDING`.

### 6.2. Bất biến cho toàn job

Khi partition là những phạm vi không chồng lấn:

\[
N_{\mathrm{job-input}}=\sum_{p\in P}N_{\mathrm{input}}(p)
\]

\[
N_{\mathrm{job-accepted}}=\sum_{p\in P}N_{\mathrm{accepted}}(p)
\]

\[
Revenue_{\mathrm{job}}=
\sum_{sku}\sum_{p\in P}Revenue_{p,sku}
\]

**Các đẳng thức này phải được tính trên cùng manifest/snapshot.** Nếu `P1` còn thiếu, tổng đang thấy chỉ là **partial**, kể cả khi các phép cộng đều đúng.

### 6.3. Ví dụ đối soát 11 lần nhận

| Partition | Input | Accepted | Duplicate | Invalid | Conflict | Doanh thu |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 4 | 3 | 1 | 0 | 0 | 45.000 VND |
| P1 | 3 | 2 | 0 | 1 | 0 | 45.000 VND |
| P2 | 4 | 2 | 1 | 1 | 0 | 80.000 VND |
| **Toàn job** | **11** | **7** | **2** | **2** | **0** | **170.000 VND** |

Đối soát:

\[
11=7_{\mathrm{accepted}}+
2_{\mathrm{duplicate}}+
2_{\mathrm{invalid}}+
0_{\mathrm{conflict}}
\]

Nhưng **11 = 7 + 2 + 2** vẫn chưa chứng minh đủ dữ liệu **nguồn** nếu manifest sai, một range bị bỏ qua hoặc hai range đọc trùng. Cần kết hợp **coverage** và **reconciliation độc lập**.

### 6.4. Chính sách chất lượng: lỗi nào được chấp nhận?

Ví dụ hợp đồng minh họa chấp nhận:

- `invalid <= 2` với điều kiện **mỗi dòng invalid được lưu/ghi nhận ở nhánh quarantine theo quy trình thực tế**.
- `conflict == 0`.
- **Không có pending task, không có partition bị thiếu**.
- Tổng hợp không overflow.
- Đầu ra đã commit và được xác nhận.

Đây là một **quyết định nghiệp vụ**, không phải quy tắc chung rằng mọi batch có tối đa hai dòng lỗi đều thành công. Với báo cáo kế toán đòi đầy đủ tuyệt đối, có thể phải đặt `maxInvalid=0` hoặc trạng thái **COMPLETED_WITH_REJECTIONS** riêng; không dùng nhãn `SUCCEEDED` mà giấu dữ liệu bị bỏ.

## 7. Máy trạng thái toàn job

Máy trạng thái giúp loại bỏ sự mơ hồ của một cờ `done`.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> RUNNING: Đã chốt manifest
    RUNNING --> WAITING_RETRY: Một task lỗi tạm thời
    WAITING_RETRY --> RUNNING: Đã lập lịch thử lại
    RUNNING --> VERIFYING: Đủ task results
    VERIFYING --> PUBLISHING: Merge và đối soát đạt
    VERIFYING --> FAILED: Sai manifest / conflict / policy
    PUBLISHING --> SUCCEEDED: Commit và xác minh sink
    PUBLISHING --> RECOVERING: Chưa rõ publish đã commit hay chưa
    RECOVERING --> PUBLISHING: Đã đối soát trạng thái ghi
    RUNNING --> FAILED: Lỗi không thể xử lý
    WAITING_RETRY --> FAILED: Hết retry budget
    RUNNING --> CANCELLED: Huỷ có chủ đích
    FAILED --> [*]
    CANCELLED --> [*]
    SUCCEEDED --> [*]
~~~

### 7.1. Ý nghĩa của từng trạng thái

| Trạng thái | Điều kiện | Có được báo job thành công? |
| --- | --- | --- |
| `CREATED` | Đã tạo job/manifest | Không |
| `RUNNING` | Có task đang thực hiện hoặc chờ nhận báo cáo | Không |
| `WAITING_RETRY` | Có lỗi tạm thời, chưa hết retry policy | Không |
| `VERIFYING` | Đủ báo cáo logic, đang merge và đối soát | Không |
| `PUBLISHING` | Chuẩn bị/ghi đầu ra | Không |
| `RECOVERING` | Không rõ kết quả commit hoặc khôi phục sau crash | Không |
| `SUCCEEDED` | Đủ coverage, quality pass, sink commit/readback theo hợp đồng | **Có** |
| `FAILED` | Vi phạm điều kiện bắt buộc hoặc hết khả năng khôi phục | Không |
| `CANCELLED` | Hủy theo yêu cầu; có thể cần cleanup staging | Không |

**Không đặt `SUCCEEDED` khi `lastTaskFinished=true` rồi mới ghi sink.** Nếu sink lỗi sau đó, trạng thái job đã công bố sẽ sai.

### 7.2. Trạng thái terminal phải tồn tại bền vững

Khi ứng dụng coordinator bị restart, nó cần biết:

- Manifest/runId nào đang chạy.
- Kết quả task nào đã được chấp nhận.
- Những attempt nào đã lỗi, còn retry bao nhiêu.
- Partial aggregate nào đã được lưu ở staging.
- Publish có thể đã commit chưa, và kết quả sink hiện tại là gì.
- Job đã ở terminal state hay chưa.

Chỉ giữ mọi thông tin trong `HashMap` của một tiến trình **không đủ** cho sản xuất. Trong bài Java ở dưới, bộ nhớ RAM chỉ dùng để minh họa **quy tắc quyết định**.

## 8. Retry, duplicate report và speculative execution

### 8.1. Retry có thể tạo nhiều kết quả từ cùng task

Một task có thể thành công nhưng acknowledgment bị mất:

~~~mermaid
sequenceDiagram
    participant W as Worker P0
    participant C as Coordinator
    participant S as Staging/Sink
    W->>C: Result P0, attempt 1
    C->>C: Chấp nhận key P0
    C-->>W: ACK bị thất lạc
    W->>C: Gửi lại Result P0
    C->>C: Đã có P0, so nội dung
    C-->>W: REPLAY_IGNORED
    Note over C: P0 đóng góp đúng một lần
~~~

Coordinators thường lưu `Map<partitionId, acceptedResult>` thay vì `List<allReports>`.

### 8.2. Hai attempt thành công nhưng dữ liệu khác nhau

Giả sử `P0 attempt 1` ghi doanh thu **45.000 VND**, còn `P0 attempt 2` báo **46.000 VND**. Nếu cả hai được cho là chạy trên cùng snapshot, schema và rules:

- Không được âm thầm **cộng** thành 91.000 VND.
- Không nên tùy ý chọn attempt mới hơn và bỏ qua khác biệt.
- Cần đánh dấu **CONFLICTING_RESULT**, ngừng công bố hoặc thực hiện đối soát/recompute theo hợp đồng.

Đôi khi sự khác nhau xuất phát từ input không được snapshot, thuật toán ngẫu nhiên không seed, sử dụng clock hiện tại, phụ thuộc thứ tự, dữ liệu cấu hình đổi hoặc bug. Đây là tín hiệu **không tái lập được**, không phải chỉ một vấn đề scheduling.

### 8.3. Speculative execution

Hệ thống có thể cố ý chạy nhiều attempt của cùng một task để giảm ảnh hưởng của worker chậm. Vì vậy:

- Mỗi attempt nên ghi output riêng trong **staging namespace**.
- Coordinator chọn/commit **một kết quả logic** cho mỗi task.
- Nên kiểm tra tính tương đương của kết quả khi cần bảo đảm tái lập.
- Không cho nhiều attempt append trực tiếp vào cùng aggregate cuối nếu không có transaction/idempotency.

Lấy **attempt ID** làm khóa duy nhất của aggregate cuối là sai phạm vi: nhiều attempt hợp lệ của cùng task vẫn đại diện **một đơn vị công việc**.

## 9. Công bố đầu ra: staging, atomic commit và idempotency

### 9.1. Vì sao merge xong vẫn chưa hoàn thành?

Kết quả trong RAM của coordinator có thể chính xác, nhưng:

- Sink chưa nhận được dữ liệu.
- Sink mới nhận **một phần** các SKU.
- Sink nhận đủ nhưng ACK thất lạc.
- Job restart và chạy lại bước publish.
- Downstream nhìn thấy file/bảng ở trạng thái viết dở.

**Hoàn thành end-to-end** cần một giao thức ghi kết quả có phạm vi được xác định.

### 9.2. Mẫu staging rồi commit

~~~mermaid
flowchart TD
    A["Đủ partition + VERIFY PASS"] --> B["Ghi artifact tạm theo runId"]
    B --> C["Kiểm tra count/checksum/schema"]
    C --> D{"Publish atomic hoặc có marker commit?"}
    D -->|Chưa| E["RETRY/RECOVER, không SUCCEEDED"]
    D -->|Đã commit| F["Đọc lại trạng thái publish / metadata"]
    F --> G["Lưu terminal SUCCEEDED"]
~~~

Tùy hệ lưu trữ:

- Trong DB, có thể dùng **transaction**, bảng staging, upsert theo khóa `(jobId,version)` và commit.
- Trong object storage, có thể ghi artifact bất biến rồi **công bố manifest/commit marker** hoặc con trỏ phiên bản; không tự giả định nhiều file được rename nguyên tử cùng lúc.
- Với message queue, có thể phát **snapshot có jobId/version** để downstream upsert, không cộng các bản snapshot như delta.
- Với một hệ batch có cơ chế **output committer**, cần tuân thủ bảo đảm thật của committer khi task retry/speculate.

**Một file `.done` chỉ đáng tin nếu có giao thức bảo đảm:** nó phải được tạo sau khi mọi artifact bắt buộc đã commit và có khả năng xác minh; viết file `.done` sớm không biến output còn thiếu thành đúng.

### 9.3. Sink idempotent

Nếu cùng `jobId` được publish lại do ACK thất lạc, sink nên:

1. Phát hiện đã có phiên bản tương đương và **không tạo tác động trùng**.
2. Báo **conflict** nếu cùng khóa job/version nhưng nội dung khác.
3. Chỉ công bố trạng thái thành công khi có thể xác nhận bản ghi/artifact hiện hữu đúng.

Một ví dụ về snapshot overwrite:

~~~text
key = (jobId, reportVersion)
value = {BOOK=80.000, PEN=30.000, USB=60.000}
~~~

Khác với:

~~~text
APPEND revenueDelta=170.000 (mỗi lần retry lại cộng 170.000)
~~~

**Snapshot và delta không thể thay thế lẫn nhau** nếu downstream không biết giao thức.

### 9.4. Crash sau commit nhưng trước khi lưu SUCCEEDED

Nếu sink đã commit kết quả nhưng coordinator crash trước khi ghi terminal state:

- Không được **đoán publish thất bại** và append thêm toàn bộ tổng.
- Cũng không được đoán publish thành công nếu không có bằng chứng.
- Coordinator cần đọc lại `jobId/reportVersion` ở sink hoặc tra transaction/commit marker.
- Sau khi xác minh output đúng, mới ghi `SUCCEEDED`; nếu vẫn không biết, tiếp tục trạng thái `RECOVERING`.

## 10. Thực hành: job doanh thu chia làm ba partition

**Giả định của ví dụ:** đầu vào đã decode thành các record Java; một snapshot cố định chia thành ba partition được chỉ định rõ trong manifest. Mọi lần nhận của **cùng `eventId`** trong tập này nằm cùng một partition, nên dedup cục bộ theo ID đủ cho **bộ dữ liệu minh họa**. Với dữ liệu phân tán thật, bắt buộc xác minh chiến lược phân vùng hoặc có dedup toàn cục.

### 10.1. Dữ liệu nguồn

| Partition | Row | Event ID | SKU | Quantity | Unit price VND | Phân loại |
| --- | --- | --- | --- | ---: | ---: | --- |
| P0 | R-01 | E-01 | ` pen ` | 2 | 5.000 | ACCEPTED |
| P0 | R-02 | E-02 | BOOK | 1 | 20.000 | ACCEPTED |
| P0 | R-03 | E-03 | PEN | 3 | 5.000 | ACCEPTED |
| P0 | R-04 | E-02 | BOOK | 1 | 20.000 | DUPLICATE |
| P1 | R-05 | E-04 | BOOK | 2 | 20.000 | ACCEPTED |
| P1 | R-06 | E-05 | PEN | 1 | 5.000 | ACCEPTED |
| P1 | R-07 | E-06 | PEN | **−1** | 5.000 | INVALID |
| P2 | R-08 | E-07 | BOOK | 1 | 20.000 | ACCEPTED |
| P2 | R-09 | E-08 | USB | 2 | 30.000 | ACCEPTED |
| P2 | R-10 | E-09 | BOOK | **0** | 20.000 | INVALID |
| P2 | R-11 | E-08 | USB | 2 | 30.000 | DUPLICATE |

`sku` được cắt khoảng trắng và viết hoa với `Locale.ROOT`; `quantity` và `unitPriceVnd` phải dương. `eventId` được cắt khoảng trắng và phân biệt hoa/thường. Các số tiền là **VND nguyên**.

### 10.2. Diễn biến task

~~~text
P0 attempt 1 → SUCCEEDED, gửi result
P2 attempt 1 → SUCCEEDED, gửi result
P1 attempt 1 → FAILED, chưa có result được chấp nhận
Coordinator → WAITING (thiếu P1)
P1 attempt 2 → SUCCEEDED, gửi result
P0 attempt 2 → gửi lại nội dung tương đương (retry report)
Coordinator → bỏ qua P0 retry, vẫn chỉ có 3 partition
Coordinator → MERGE → VERIFY → PUBLISH → SUCCEEDED
~~~

### 10.3. Kết quả kỳ vọng

~~~text
input=11 accepted=7 duplicate=2 invalid=2 conflict=0
BOOK=80000 VND
PEN=30000 VND
USB=60000 VND
grandTotal=170000 VND
~~~

Trong mô hình học, chúng ta **chấp nhận 2 dòng invalid có kiểm đếm**. Một hệ thống sản xuất phải có cơ chế quarantine bền vững/kiểm toán nếu chính sách cho phép hoàn thành với dữ liệu loại bỏ.

## 11. Java 17: coordinator chờ đủ task, merge, verify và publish

Chương trình dùng:

- `record Row`, `Payload`, `Metric`, `PartitionResult`, `JobManifest`, `FinalReport`.
- Worker giả lập xử lý từng danh sách bằng `Collections` và kiểm tra số học `Math.*Exact`.
- `Coordinator` giữ **một báo cáo trên mỗi partition ID**.
- Giao thức `sameContent(...)` bỏ qua **attempt number**, nhưng đòi nội dung báo cáo tương đương trên cùng snapshot.
- `prepare()` yêu cầu **đúng tập partition** và quality gate.
- `InMemorySink` minh họa ghi theo `jobId` có idempotency và kiểm tra đọc lại.
- `Collectors` và `Stream API` dùng để tính đầu ra đối chiếu.

**Giới hạn quan trọng:** Đây là **mô phỏng trong RAM**. `InMemorySink` không phải sink bền vững, `JobManifest` trong code chỉ kiểm tra `snapshotId` và `expectedRows`, không kiểm chứng byte-level checksum của nguồn. Bài này dạy **điều kiện quyết định completion**, không khẳng định cung cấp transactional exactly-once của một framework.

### 11.1. Mã nguồn hoàn chỉnh

Lưu thành **BatchJobCompletionDemo.java**, dùng **Java 17 trở lên**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class BatchJobCompletionDemo {
    record Row(
        String rowId, String eventId, String sku,
        long quantity, long unitPriceVnd
    ) {}

    record Payload(String sku, long quantity, long unitPriceVnd) {}

    record Metric(long events, long units, long revenueVnd) {
        Metric plus(Metric other) {
            return new Metric(
                Math.addExact(events, other.events),
                Math.addExact(units, other.units),
                Math.addExact(revenueVnd, other.revenueVnd)
            );
        }
    }

    record PartitionResult(
        String partitionId, String snapshotId, int attempt,
        long inputRows, long accepted, long duplicates,
        long invalid, long conflicts,
        Map<String, Metric> bySku
    ) {
        PartitionResult {
            bySku = Map.copyOf(bySku);
        }

        long classifiedRows() {
            return Math.addExact(
                Math.addExact(accepted, duplicates),
                Math.addExact(invalid, conflicts)
            );
        }

        // Hai attempt cung partition va snapshot phai cho cung payload.
        boolean sameContent(PartitionResult other) {
            return other != null
                && partitionId.equals(other.partitionId())
                && snapshotId.equals(other.snapshotId())
                && inputRows == other.inputRows
                && accepted == other.accepted
                && duplicates == other.duplicates
                && invalid == other.invalid
                && conflicts == other.conflicts
                && bySku.equals(other.bySku);
        }
    }

    record JobManifest(
        String jobId, String snapshotId,
        Map<String, Integer> expectedRows
    ) {
        JobManifest {
            expectedRows = Map.copyOf(expectedRows);
        }
    }

    record FinalReport(
        String jobId, String snapshotId,
        long inputRows, long accepted, long duplicates,
        long invalid, long conflicts,
        Map<String, Metric> bySku,
        long grandTotalVnd
    ) {
        FinalReport {
            bySku = Map.copyOf(bySku);
        }
    }

    enum Receipt { RECORDED, REPLAY_IGNORED }
    enum JobStatus { RUNNING, READY_TO_PUBLISH, SUCCEEDED }

    static String canonicalSku(String raw) {
        return raw == null ? null :
            raw.trim().toUpperCase(Locale.ROOT);
    }

    // Mot worker xu ly du lieu thuoc DUNG partition duoc giao.
    static PartitionResult processPartition(
        String partitionId, String snapshotId, int attempt,
        List<Row> rows
    ) {
        Map<String, Payload> firstById = new HashMap<>();
        Map<String, Metric> metrics = new TreeMap<>();
        long accepted = 0L;
        long duplicates = 0L;
        long invalid = 0L;
        long conflicts = 0L;

        for (Row row : rows) {
            if (row == null || row.eventId() == null
                || row.eventId().isBlank()) {
                invalid++;
                continue;
            }
            String eventId = row.eventId().trim();
            String sku = canonicalSku(row.sku());
            if (sku == null
                || !Set.of("PEN", "BOOK", "USB").contains(sku)
                || row.quantity() <= 0L
                || row.unitPriceVnd() <= 0L) {
                invalid++;
                continue;
            }

            long amount;
            try {
                amount = Math.multiplyExact(
                    row.quantity(), row.unitPriceVnd());
            } catch (ArithmeticException ex) {
                invalid++;
                continue;
            }

            Payload payload = new Payload(
                sku, row.quantity(), row.unitPriceVnd());
            Payload first = firstById.putIfAbsent(eventId, payload);
            if (first != null) {
                if (first.equals(payload)) duplicates++;
                else conflicts++;
                continue;
            }

            Metric contribution = new Metric(
                1L, row.quantity(), amount);
            metrics.merge(sku, contribution, Metric::plus);
            accepted = Math.addExact(accepted, 1L);
        }

        return new PartitionResult(
            partitionId, snapshotId, attempt,
            rows.size(), accepted, duplicates,
            invalid, conflicts, metrics);
    }

    static final class Coordinator {
        private final JobManifest manifest;
        private final Map<String, PartitionResult> accepted =
            new HashMap<>();
        private JobStatus status = JobStatus.RUNNING;

        Coordinator(JobManifest manifest) {
            this.manifest = manifest;
        }

        Receipt receive(PartitionResult report) {
            if (status != JobStatus.RUNNING) {
                throw new IllegalStateException(
                    "JOB_NOT_ACCEPTING_REPORTS");
            }
            Integer expected = manifest.expectedRows()
                .get(report.partitionId());
            if (expected == null) {
                throw new IllegalArgumentException(
                    "UNEXPECTED_PARTITION");
            }
            if (!manifest.snapshotId().equals(report.snapshotId())) {
                throw new IllegalArgumentException(
                    "SNAPSHOT_MISMATCH");
            }
            if (report.inputRows() != expected.longValue()
                || report.classifiedRows() != report.inputRows()) {
                throw new IllegalArgumentException(
                    "PARTITION_RECONCILIATION_FAILED");
            }

            PartitionResult previous =
                accepted.get(report.partitionId());
            if (previous != null) {
                if (!previous.sameContent(report)) {
                    throw new IllegalStateException(
                        "CONFLICTING_PARTITION_RESULT");
                }
                return Receipt.REPLAY_IGNORED;
            }
            accepted.put(report.partitionId(), report);
            return Receipt.RECORDED;
        }

        Set<String> missingPartitions() {
            Set<String> missing = new TreeSet<>(
                manifest.expectedRows().keySet());
            missing.removeAll(accepted.keySet());
            return missing;
        }

        boolean hasAllPartitions() {
            return accepted.keySet().equals(
                manifest.expectedRows().keySet());
        }

        FinalReport prepare() {
            if (status != JobStatus.RUNNING
                || !hasAllPartitions()) {
                throw new IllegalStateException(
                    "JOB_INCOMPLETE");
            }

            long input = 0L;
            long acceptedRows = 0L;
            long duplicates = 0L;
            long invalid = 0L;
            long conflicts = 0L;
            Map<String, Metric> merged = new TreeMap<>();

            // Co dinh thu tu de log/merge de tai lap khi can.
            for (String partitionId :
                    new TreeSet<>(accepted.keySet())) {
                PartitionResult r = accepted.get(partitionId);
                input = Math.addExact(input, r.inputRows());
                acceptedRows = Math.addExact(
                    acceptedRows, r.accepted());
                duplicates = Math.addExact(
                    duplicates, r.duplicates());
                invalid = Math.addExact(invalid, r.invalid());
                conflicts = Math.addExact(
                    conflicts, r.conflicts());

                r.bySku().forEach((sku, metric) ->
                    merged.merge(sku, metric, Metric::plus));
            }

            long classified = Math.addExact(
                Math.addExact(acceptedRows, duplicates),
                Math.addExact(invalid, conflicts)
            );
            if (classified != input) {
                throw new IllegalStateException(
                    "JOB_COUNT_MISMATCH");
            }

            // Minh hoa policy: co toi da 2 invalid, khong conflict.
            // Production can luu quarantine ben vung.
            if (invalid > 2L || conflicts > 0L) {
                throw new IllegalStateException(
                    "QUALITY_GATE_FAILED");
            }

            long metricEvents = merged.values().stream()
                .map(Metric::events)
                .reduce(0L, Math::addExact);
            if (metricEvents != acceptedRows) {
                throw new IllegalStateException(
                    "ACCEPTED_METRIC_MISMATCH");
            }

            long grandTotal = merged.values().stream()
                .map(Metric::revenueVnd)
                .reduce(0L, Math::addExact);

            FinalReport result = new FinalReport(
                manifest.jobId(), manifest.snapshotId(),
                input, acceptedRows, duplicates,
                invalid, conflicts, merged, grandTotal);
            status = JobStatus.READY_TO_PUBLISH;
            return result;
        }

        void publish(
            FinalReport report, InMemorySink sink
        ) {
            if (status != JobStatus.READY_TO_PUBLISH) {
                throw new IllegalStateException(
                    "JOB_NOT_READY_TO_PUBLISH");
            }
            sink.publishIdempotently(report);
            if (!report.equals(sink.read(report.jobId()))) {
                throw new IllegalStateException(
                    "PUBLISH_READBACK_MISMATCH");
            }
            status = JobStatus.SUCCEEDED;
        }

        JobStatus status() { return status; }
    }

    // GIA LAP sink RAM, KHONG co durability/transaction that.
    static final class InMemorySink {
        private final Map<String, FinalReport> reports =
            new HashMap<>();

        void publishIdempotently(FinalReport report) {
            FinalReport previous = reports.putIfAbsent(
                report.jobId(), report);
            if (previous != null && !previous.equals(report)) {
                throw new IllegalStateException(
                    "PUBLISH_CONFLICT");
            }
        }

        FinalReport read(String jobId) {
            return reports.get(jobId);
        }
    }

    static Row e(
        String rowId, String eventId, String sku,
        long quantity, long price
    ) {
        return new Row(rowId, eventId, sku, quantity, price);
    }

    public static void main(String[] args) {
        List<Row> p0 = List.of(
            e("R-01", "E-01", " pen ", 2, 5_000),
            e("R-02", "E-02", "BOOK", 1, 20_000),
            e("R-03", "E-03", "PEN", 3, 5_000),
            e("R-04", "E-02", "BOOK", 1, 20_000)
        );
        List<Row> p1 = List.of(
            e("R-05", "E-04", "BOOK", 2, 20_000),
            e("R-06", "E-05", "PEN", 1, 5_000),
            e("R-07", "E-06", "PEN", -1, 5_000)
        );
        List<Row> p2 = List.of(
            e("R-08", "E-07", "BOOK", 1, 20_000),
            e("R-09", "E-08", "USB", 2, 30_000),
            e("R-10", "E-09", "BOOK", 0, 20_000),
            e("R-11", "E-08", "USB", 2, 30_000)
        );

        JobManifest manifest = new JobManifest(
            "sales-2026-11-01-v1", "snapshot-v1",
            Map.of("P0", 4, "P1", 3, "P2", 4)
        );
        Coordinator coordinator = new Coordinator(manifest);

        System.out.println("P0=" + coordinator.receive(
            processPartition("P0", manifest.snapshotId(), 1, p0)));
        System.out.println("P2=" + coordinator.receive(
            processPartition("P2", manifest.snapshotId(), 1, p2)));

        // Mot worker P1 gap loi truoc khi co result duoc chap nhan.
        System.out.println("P1 attempt1=FAILED_SIMULATED");
        System.out.println(
            "missingBeforeRetry=" + coordinator.missingPartitions());

        boolean incompleteRejected = false;
        try {
            coordinator.prepare();
        } catch (IllegalStateException ex) {
            incompleteRejected =
                "JOB_INCOMPLETE".equals(ex.getMessage());
        }
        if (!incompleteRejected) {
            throw new IllegalStateException(
                "EARLY_COMPLETION_NOT_BLOCKED");
        }

        System.out.println("P1 attempt2=" + coordinator.receive(
            processPartition("P1", manifest.snapshotId(), 2, p1)));
        System.out.println("P0 retry=" + coordinator.receive(
            processPartition("P0", manifest.snapshotId(), 2, p0)));

        FinalReport result = coordinator.prepare();
        InMemorySink sink = new InMemorySink();
        coordinator.publish(result, sink);
        sink.publishIdempotently(result); // Thu replay publish.

        Map<String, Metric> expected = Map.of(
            "BOOK", new Metric(3, 4, 80_000),
            "PEN", new Metric(3, 6, 30_000),
            "USB", new Metric(1, 2, 60_000)
        );
        if (coordinator.status() != JobStatus.SUCCEEDED
            || result.inputRows() != 11
            || result.accepted() != 7
            || result.duplicates() != 2
            || result.invalid() != 2
            || result.conflicts() != 0
            || !result.bySku().equals(expected)
            || result.grandTotalVnd() != 170_000
            || !coordinator.missingPartitions().isEmpty()) {
            throw new IllegalStateException(
                "FINAL_RECONCILIATION_FAILED");
        }

        System.out.printf(
            Locale.ROOT,
            "input=%d accepted=%d duplicate=%d"
                + " invalid=%d conflict=%d%n",
            result.inputRows(), result.accepted(),
            result.duplicates(), result.invalid(),
            result.conflicts());
        result.bySku().entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .forEach(entry -> System.out.printf(
                Locale.ROOT, "%s=%d VND%n",
                entry.getKey(), entry.getValue().revenueVnd()));
        System.out.printf(
            Locale.ROOT, "grandTotal=%d VND%n",
            result.grandTotalVnd());
        System.out.println("jobStatus=" + coordinator.status());
        System.out.println("sinkReadback=PASS");
    }
}
~~~

Chạy:

~~~bash
javac BatchJobCompletionDemo.java
java BatchJobCompletionDemo
~~~

Đầu ra kỳ vọng:

~~~text
P0=RECORDED
P2=RECORDED
P1 attempt1=FAILED_SIMULATED
missingBeforeRetry=[P1]
P1 attempt2=RECORDED
P0 retry=REPLAY_IGNORED
input=11 accepted=7 duplicate=2 invalid=2 conflict=0
BOOK=80000 VND
PEN=30000 VND
USB=60000 VND
grandTotal=170000 VND
jobStatus=SUCCEEDED
sinkReadback=PASS
~~~

### 11.2. Vì sao điều kiện completion trong ví dụ đúng phạm vi?

| Thành phần | Quy tắc | Nếu bỏ qua thì sao? |
| --- | --- | --- |
| `JobManifest` | Cố định `P0/P1/P2`, snapshot và số dòng | Không biết đủ input hay chưa |
| `receive` | Chỉ nhận partition thuộc manifest và snapshot đúng | Có thể trộn kết quả hai run |
| `sameContent` | Retry cùng task phải cho kết quả tương đương | Có thể cộng lại hoặc chọn kết quả sai |
| `missingPartitions` | Tính hiệu tập expected − accepted | Nhầm số report với số task |
| `classifiedRows` | Mọi input trong task thuộc đúng một nhánh | Mất dòng trong lúc lọc/parse |
| `prepare` | Chỉ chạy khi đủ task, merge và quality pass | Xuất partial thành báo cáo cuối |
| `Math.addExact` | Kiểm tra các phép cộng tổng | Tràn số làm sai báo cáo |
| `publishIdempotently` | Cùng `jobId` không gây append trùng | Retry có thể nhân đôi doanh thu |
| `readback` | Chỉ gắn `SUCCEEDED` sau xác minh sink | Báo success khi chưa ghi đủ |

**Hai điểm chưa được mô phỏng trong code** nhưng bắt buộc cân nhắc thực tế:

1. `expectedRows` và `snapshotId` không chứng minh input thực sự bất biến hoặc không chồng lấn. Cần coverage/range/file fingerprint và chính sách dedup xuyên partition.
2. Chưa có **transaction, durable checkpoint và phục hồi sau crash**. `publishIdempotently()` ở đây chỉ chống duplicate trong một `HashMap` RAM; không bảo đảm kết quả tồn tại sau khi tiến trình dừng.

### 11.3. Vì sao không sửa mã để “bỏ qua P1”?

Nếu bỏ P1 mà vẫn gắn `SUCCEEDED`, tổng còn:

\[
45000+80000=125000\ \text{VND}
\]

so với tổng đúng **170.000 VND**, thiếu **45.000 VND**. Hệ thống chỉ có thể công bố số 125.000 VND dưới dạng **partial** có ghi rõ `missingPartitions=["P1"]`, không được giả vờ nó là final.

## 12. Những trạng thái kết thúc đặc biệt

### 12.1. `SUCCEEDED_WITH_REJECTIONS` có cần thiết không?

Có thể cần nếu doanh nghiệp muốn phân biệt:

- Batch hoàn tất kỹ thuật và có **quarantine được chấp nhận**.
- Batch hoàn tất và **mọi bản ghi đều được xử lý như kỳ vọng**.
- Batch **hoàn thành một phần** nhưng thiếu partition bắt buộc.

Ví dụ của bài chấp nhận `invalid=2` theo quality policy. Nếu hệ thống không có cơ chế ghi/kiểm toán quarantine, không được tuyên bố chất lượng đầy đủ chỉ vì hai dòng lỗi đã được đếm trong RAM.

Một thiết kế có thể dùng `SUCCEEDED_WITH_REJECTIONS` hoặc giữ `SUCCEEDED` với `qualityStatus=ACCEPTED_REJECTIONS` và chi tiết count. Quy tắc được chọn phải **thống nhất giữa scheduler, dashboard và người nhận**.

### 12.2. Job thất bại sau khi ghi partial output

Nếu mỗi worker đã ghi một phần output trước khi job thất bại, cần:

- Dọn staging theo `runId`, hoặc lưu lại để điều tra có kiểm soát.
- Không cho downstream đọc staging như bản final.
- Ghi trạng thái thất bại có reason, task ID, attempt ID và source range.
- Khi rerun, dùng `runId`/version phù hợp để không trộn kết quả mới với output cũ.
- Nếu sản phẩm cho phép **resume**, xác minh partial có đúng cùng snapshot/rule version và còn toàn vẹn.

Không xóa tuỳ tiện dữ liệu cần cho forensic/đối soát nếu hệ thống có yêu cầu kiểm toán.

### 12.3. Timeout không đồng nghĩa task thất bại chắc chắn

Một worker có thể chậm, mất heartbeat hoặc mạng bị ngắt nhưng vẫn đang xử lý. Coordinator cần quy tắc **lease, attempt fencing hoặc token** để tránh hai attempt cùng publish kết quả cuối. Các attempt cũ không còn quyền commit sau khi bị thay thế phải bị từ chối ở ranh giới ghi quan trọng.

## 13. Phân biệt batch job với micro-batch và streaming

### 13.1. Batch hữu hạn

Batch có một **tập đầu vào đóng** nên khái niệm hoàn tất rõ hơn:

1. Manifest cố định phạm vi nguồn.
2. Mọi task bắt buộc kết thúc.
3. Fan-in/merge và đối soát hoàn tất.
4. Output commit.
5. Ghi terminal status.

Nếu nguồn không bất biến, trước hết phải tạo **snapshot hoặc mốc truy vấn nhất quán**; nếu không, hai task chạy ở hai thời điểm khác nhau có thể đọc hai phiên bản dữ liệu.

### 13.2. Micro-batch

Micro-batch xử lý liên tiếp nhiều khoảng offset hoặc event-time windows:

~~~text
micro-batch #41 → hoàn tất → committed offset 1200
micro-batch #42 → retry     → chưa được coi là committed
micro-batch #43 → không được tự ghi đè kết quả #42
~~~

Mỗi micro-batch có thể dùng cùng giao thức manifest/barrier/publish như một batch nhỏ. Nhưng cần:

- Xác định mốc offset hoặc phạm vi window của từng micro-batch.
- Phối hợp **state/checkpoint + sink** để retry không nhân đôi đóng góp.
- Đảm bảo mốc commit không vượt quá dữ liệu chưa được bảo toàn.
- Nếu xử lý out-of-order micro-batch, quy tắc update/version phải rõ.

### 13.3. Streaming vô hạn

Một luồng **không kết thúc** không thể chờ “mọi bản ghi của luồng” để gắn job completed như batch. Thay vào đó, có thể công bố hoàn tất **theo window, checkpoint hoặc một mốc nguồn**.

| Khía cạnh | Batch | Streaming |
| --- | --- | --- |
| Tập dữ liệu | Đóng ở snapshot/range đã định | Liên tục có sự kiện mới |
| Barrier | Đủ task/partition của job | Barrier theo epoch/checkpoint/window |
| Final output | Sau khi xử lý toàn phạm vi | Theo watermark/allowed lateness hoặc snapshot phiên bản |
| State | Thường hữu hạn trong batch | Cần TTL/retention và state backend |
| Retry | Rerun task/job | Replay từ checkpoint/offset |
| Completion | Terminal job | Không có terminal toàn luồng trừ khi ngừng nguồn có chủ đích |

**Watermark không chứng minh tuyệt đối dữ liệu cũ không còn đến.** Nếu nghiệp vụ cho phép late events, một window đã báo `FINAL` có thể cần quy tắc correction/backfill; mức “final” phải gắn hợp đồng rõ ràng.

### 13.4. Distributed batch

Ở cluster có nhiều node, coordinator cần:

- Nhận diện task logic dù attempt được chuyển sang node khác.
- Chỉ chấp nhận result có **epoch/fencing token** hợp lệ khi cần.
- Ghi state coordinator/manifest bền vững để leader failover không quên task đã hoàn tất.
- Gộp partial theo khóa và rule version, tránh state double-count.
- Đặt giới hạn **số task chạy đồng thời**, kích thước staging và bộ đệm fan-in.
- Theo dõi worker mất liên lạc, stragglers, skew/hot partitions và độ trễ commit.

**Không lấy `parallelStream()` trong một JVM làm hệ thống phân tán đầy đủ.** Java Stream API hỗ trợ xử lý collection, nhưng **không tự cung cấp task scheduler, distributed checkpoint, retry, object storage committer hoặc leader election**.

## 14. Bộ nhớ, backpressure và hiệu năng khi hợp nhất kết quả

### 14.1. Fan-in có thể là nút nghẽn

Giả sử 500 worker cùng phát partial aggregate chứa hàng triệu SKU. Nếu coordinator đọc hết và giữ tất cả partial dạng `List<Event>`, bộ nhớ có thể bùng nổ.

Chọn mức biểu diễn phù hợp:

- Chỉ chuyển **partial state cần thiết** (`count`, `units`, `revenue`) thay vì mọi raw row nếu hợp đồng cho phép.
- Ghi partial lớn vào staging/store rồi coordinator đọc theo chunk.
- Có thể merge từng task vào accumulator **chỉ sau khi result được chấp nhận duy nhất**, không merge mọi retry.
- Dùng **hierarchical fan-in** nhiều tầng với manifest của từng tầng nếu số worker lớn.
- Ghi metadata như count, schema, checksums, min/max và nguồn gốc để kiểm chứng.

**Không gộp dần vào final result có thể được công bố** nếu job còn khả năng thất bại và không có cách rollback/version chính xác.

### 14.2. Ước lượng bộ nhớ merge

Nếu có \(K\) nhóm và mỗi nhóm cần \(B\) byte cho key/accumulator/index, bộ nhớ state merge xấp xỉ:

\[
M_{\mathrm{merge}}\approx K\times B + M_{\mathrm{overhead}}
\]

Đây chỉ là **ước lượng**: với `HashMap`, `TreeMap`, `String`, object headers, GC và buffer, số byte thực khác nhau theo JVM và workload.

Trong trường hợp một SKU cực nóng, vấn đề có thể là **thông lượng cập nhật một key**, không phải tổng số nhóm K. Hãy đo branch contention, lock, I/O và kích thước phần việc thay vì chỉ tăng heap.

### 14.3. Backpressure và giới hạn retry

Khi sink hoặc coordinator không xử lý kịp:

- Giới hạn số kết quả task đang chờ merge.
- Dùng queue bền vững hoặc staging có quota nếu cần.
- Điều tiết số task/attempt đồng thời, thay vì tạo retry không giới hạn.
- Sử dụng backoff và deadline có chủ đích.
- Không bỏ báo cáo task đã hoàn tất để giảm tải mà vẫn gắn job thành công.
- Theo dõi log/source retention nếu phải tạm dừng đọc.

**Lỗi tính toán không thể sửa chỉ bằng retry**, ví dụ một aggregate đã overflow hoặc source schema sai; phải sửa dữ liệu/quy tắc/kiểu số theo thẩm quyền.

## 15. Kiểm thử completion và các trường hợp lỗi

### 15.1. Bộ kiểm thử tối thiểu

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Không có task trong manifest | Chính sách riêng cho **empty job**, không tự suy luôn thành công |
| Chưa nhận report nào | `RUNNING`, missing toàn bộ |
| Đã nhận P0 và P2 nhưng thiếu P1 | Chưa được `prepare/publish` final |
| P0 được gửi cùng nội dung hai lần | `REPLAY_IGNORED`, không tăng count/revenue |
| P0 gửi lại với doanh thu khác | `CONFLICTING_PARTITION_RESULT`, không tự chọn |
| Report từ P9 không nằm trong manifest | `UNEXPECTED_PARTITION` |
| Report có snapshot khác | `SNAPSHOT_MISMATCH` |
| Input count trong report không đúng manifest | Không chấp nhận |
| `accepted+duplicate+invalid+conflict != input` | Báo lỗi đối soát task |
| Conflict vượt quality policy | Không công bố `SUCCEEDED` |
| Các partial cộng lại gây overflow | Không công bố số bị wraparound |
| Có cùng eventId ở hai partition | Dedup toàn cục hoặc xem lại partition strategy |
| Worker crash giữa chừng | Retry đúng task; không tự tính partial cũ hai lần |
| Sink ghi một phần rồi lỗi | Không `SUCCEEDED`; khôi phục/atomic publish |
| Sink đã commit nhưng mất ACK | Đọc lại theo jobId/version, retry idempotent |
| Coordinator crash trước khi lưu status | Phục hồi manifest/results/commit marker |
| Attempt cũ gửi output sau khi mất lease | Fencing/token ngăn ghi đè |
| Backfill cùng kỳ với rule version mới | Publish version mới, không trộn trạng thái |
| Partial aggregate từ hai đơn vị tiền | Từ chối merge nếu chưa có quy tắc chuyển đổi |
| Cùng một partition đọc nguồn đổi trong lúc retry | Phát hiện fingerprint/rule mismatch |

### 15.2. Các bất biến cần tự động kiểm tra

**Đầy đủ partition:**

\[
P_{\mathrm{accepted}}=P_{\mathrm{expected}}
\]

**Đầy đủ phân loại:**

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}+
N_{\mathrm{conflict}}
\]

**Tổng hợp nhất quán:**

\[
\sum_{p}\sum_{sku}Revenue_{p,sku}
=\sum_{sku}Revenue_{\mathrm{final},sku}
\]

**Công bố:**

~~~text
jobStatus == SUCCEEDED
⇒ full manifest coverage
⇒ all mandatory quality gates passed
⇒ final output version committed and verified
~~~

Chiều ngược lại không tự đúng: nhìn thấy một artifact ở sink chưa chắc job đủ coverage hoặc đã được đánh dấu thành công. Cần kiểm tra cả **commit metadata và job status**.

### 15.3. Kiểm thử property/differential

Với batch nhỏ có thể tạo một **oracle**:

1. Ghép toàn bộ input từ manifest thành một tập nguồn tham chiếu.
2. Dùng một đường xử lý tuần tự độc lập (validate/dedup/aggregate) theo đúng phạm vi khóa.
3. So kết quả với fan-in từ nhiều partition.
4. Đảo thứ tự report, gửi trùng report, giả lập retry; kết quả final **không đổi** nếu dữ liệu và hợp đồng không đổi.
5. Thử thiếu partition, conflicts, overflow, invalid và sink timeout; đảm bảo không có `SUCCEEDED` sai.

Lưu ý: **oracle cũng cần đúng chính sách dedup xuyên partition**; nếu bản thân phép gộp có khóa không đúng, hai cách cùng sai vẫn có thể khớp nhau.

## 16. Quan sát vận hành và báo cáo trạng thái

Một dashboard job nên tách rõ **tiến độ**, **chất lượng**, **đầu ra** và **trạng thái cuối**.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `expected_partition_count` | Số task logic phải hoàn tất |
| `accepted_partition_count` | Số task logic đã có result được chấp nhận |
| `missing_partition_count` | Số task chưa qua barrier |
| `task_attempts_total`, `task_retries_total` | Áp lực retry/worker failure |
| `duplicate_task_report_count` | Report lặp vì mạng/ACK/retry |
| `conflicting_result_count` | Cùng partition cho hai kết quả khác nhau |
| `input_rows`, `accepted_rows`, `invalid_rows` | Phạm vi và chất lượng dữ liệu |
| `reconciliation_mismatch_count` | Phép đối soát không đạt |
| `merge_duration_p95`, `fan_in_queue_depth` | Chi phí điều phối/gộp |
| `staging_bytes`, `staging_age` | Tài nguyên và artifact chưa commit |
| `publish_attempts`, `publish_conflicts` | Trạng thái ghi output |
| `job_status`, `job_terminal_reason` | Kết quả công việc với nguyên nhân |
| `job_elapsed_time`, `critical_path_task` | Thời gian, straggler và tối ưu lịch |
| `checkpoint_age`, `recovery_duration` | Khả năng khôi phục và độ mới state |

### 16.1. Một bản manifest kết quả cuối

Ví dụ metadata có thể công bố sau khi commit:

~~~json
{
  "jobId": "sales-2026-11-01-v1",
  "inputSnapshot": "snapshot-sales-2026-11-01T00:00:00Z",
  "rulesVersion": "sale-normalization-v3",
  "expectedPartitions": ["P0", "P1", "P2"],
  "completedPartitions": ["P0", "P1", "P2"],
  "inputRows": 11,
  "acceptedRows": 7,
  "duplicateRows": 2,
  "invalidRows": 2,
  "conflictRows": 0,
  "grandTotalVnd": 170000,
  "qualityStatus": "ACCEPTED_REJECTIONS",
  "outputVersion": "v1",
  "outputCommitted": true,
  "status": "SUCCEEDED"
}
~~~

Đây là **ví dụ định dạng**, không phải hợp đồng mặc định của thư viện hay engine nào. Trên hệ thống thật, mỗi trường nên có provenance rõ và dữ liệu nhạy cảm phải được kiểm soát quyền truy cập.

### 16.2. Báo cáo cho người vận hành

Thay vì ghi:

> Job finished, all tasks done.

Nên ghi thông tin có thể kiểm chứng:

> Job `sales-2026-11-01-v1`: đã xác nhận **3/3 partition** của snapshot đã chốt; **11** lần nhận được phân loại thành **7 accepted, 2 duplicate, 2 invalid**; tổng doanh thu accepted **170.000 VND**; quality policy cho phép 2 invalid; kết quả đầu ra phiên bản v1 đã commit và xác minh; trạng thái **SUCCEEDED**.

Nếu chỉ mới nhận P0 và P2, phải báo **`RUNNING / missing P1`** kèm tổng tạm, không trá hình thành final.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Tất cả thread đã kết thúc tức job thành công.” | Thread có thể fail/cancel; output còn phải verify và commit. |
| “Nhận đủ 3 message success nghĩa là đủ 3 task.” | Report có thể lặp; phải so đúng tập partition ID. |
| “Attempt 2 là một task mới.” | Là lần thử khác của cùng task logic. |
| “Cứ cộng mọi partial từ task retry sẽ có tổng đầy đủ hơn.” | Có thể cộng trùng đóng góp. |
| “P0 và P2 đã xong nên có thể báo SUCCEEDED khi P1 đang retry.” | Chỉ có partial, phải ghi rõ thiếu P1. |
| “Đối soát count bằng nhau chứng minh đã đọc đúng tập input.” | Hai tập khác nhau có thể cùng số dòng; cần snapshot/coverage/fingerprint. |
| “Mỗi task dedup local thì toàn job không thể trùng.” | Key có thể xuất hiện ở nhiều partition nếu route sai. |
| “Gộp average bằng trung bình các average.” | Cần `(sum,count)` hoặc trọng số tương ứng. |
| “Gộp p95 bằng trung bình các p95 task.” | Cần dữ liệu gốc hoặc state histogram/sketch có merge hợp lệ. |
| “Mỗi partial vừa `long` nên tổng job không overflow.” | Fan-in có thể vượt miền số. |
| “Khi merge xong là ghi SUCCEEDED được.” | Còn phải publish output an toàn và xác minh. |
| “Ghi file `.done` bất kỳ lúc nào cũng đủ.” | Marker phải tuân thủ giao thức commit và tính đầy đủ artifact. |
| “Sink mất ACK thì cứ append lại toàn bộ tổng.” | Có thể nhân đôi; cần idempotent snapshot/upsert và readback. |
| “Checkpoint state tự đảm bảo exactly-once ở mọi sink.” | Cần phối hợp state, offset, transaction/idempotency của sink. |
| “Streaming vô hạn có một thời điểm tất cả dữ liệu đã xong.” | Chỉ completion theo window/epoch hoặc dừng nguồn có chủ đích. |
| “Tăng retry sẽ giải quyết mọi vấn đề.” | Overflow, schema sai hoặc kết quả không xác định cần điều tra/sửa. |

## 18. Tự kiểm tra

### Câu hỏi

1. Phân biệt `task attempt`, `partition result`, `stage completion` và `job SUCCEEDED`.
2. Với manifest `{P0,P1,P2}`, nếu coordinator nhận ba message thành công `P0,P0,P2`, job đã đủ chưa? Vì sao?
3. Nếu `P1` thất bại ở attempt đầu rồi thành công ở attempt thứ hai, số partition đã hoàn tất tăng bao nhiêu?
4. Tại sao coordinator phải lưu `snapshotId` và `rulesVersion` cùng partial result?
5. Nếu P0 có 4 dòng nhưng đọc nhầm 4 dòng khác, kiểm tra `expectedRows=4` có phát hiện được không? Cần thêm gì?
6. Khi hai attempt của P0 cùng thành công nhưng doanh thu khác nhau, có được chọn attempt mới nhất không?
7. Với ba partial `P0=45.000`, `P1=45.000`, `P2=80.000` VND, tổng toàn job là bao nhiêu?
8. Trong bảng thực hành, có 11 input, 7 accepted, 2 duplicate và 2 invalid. Bất biến đối soát là gì?
9. Nếu job chỉ nhận P0 và P2, có thể báo tổng bao nhiêu và ở trạng thái nào?
10. Vì sao dùng `Math.addExact` khi gộp partial là cần thiết ngay cả khi từng task đã kiểm tra phép nhân?
11. Hai task đã tính p95 riêng. Có thể lấy trung bình hai p95 để có p95 toàn job không?
12. Nếu sink commit thành công nhưng ACK thất lạc, bước tiếp theo an toàn là gì?
13. Tại sao `SUCCEEDED` nên được ghi **sau** commit/readback đầu ra thay vì ngay sau merge?
14. Với hai partition có cùng `eventId`, điều kiện nào ngăn một sự kiện bị tính hai lần?
15. Streaming vô hạn thường dùng ranh giới completion nào thay cho “hết toàn bộ input”?
16. Khi có hai dòng invalid được chấp nhận theo quality policy, cần thêm điều kiện gì ở production để công bố `SUCCEEDED` trung thực?
17. Nếu coordinator crash trong lúc `PUBLISHING`, trạng thái hồi phục nên dùng cơ chế nào để không append trùng?
18. Nêu ít nhất năm chỉ số vận hành giúp biết job đang kẹt do task, merge hay sink.

### Đáp án gợi ý

1. **Attempt** là một lần thử; **partition result** là đầu ra logic của task; **stage completion** cần đủ task của stage; **job SUCCEEDED** còn cần các stage, đối soát và publish theo hợp đồng.
2. **Chưa.** Tập ID nhận được là `{P0,P2}`; còn thiếu `P1`.
3. Tăng **1 partition**, không phải 2: cả hai attempt đều thuộc một task logic.
4. Để không trộn dữ liệu của hai snapshot hoặc hai quy tắc chuẩn hóa/lọc khác nhau; cùng partition ID chưa đủ xác định đầu vào.
5. **Không.** Cần snapshot/range bất biến, checksum/fingerprint và đối soát coverage, hoặc bằng chứng tương đương.
6. **Không tự động.** Đây là `CONFLICTING_PARTITION_RESULT`; phải điều tra và tái tính/quyết định theo chính sách.
7. **170.000 VND**.
8. **11 = 7 + 2 + 2**, với điều kiện mỗi lần nhận được phân loại đúng một nhánh.
9. Có thể hiển thị **125.000 VND** dưới dạng **PARTIAL/PROVISIONAL**, kèm `missing P1`; không báo SUCCEEDED.
10. Vì fan-in của nhiều tổng hợp lệ có thể vượt miền `long`; phép cộng thường không tự ném overflow.
11. **Không.** Cần merge dữ liệu hoặc histogram/sketch đúng phép gộp.
12. **Đọc lại trạng thái sink/commit marker theo jobId/version**, rồi retry theo giao thức idempotent nếu cần.
13. Vì một kết quả merge đúng trong RAM vẫn có thể chưa được ghi hoặc được ghi dở ở sink.
14. Partition routing theo dedup key, dedup toàn cục hoặc cơ chế đảm bảo duy nhất khác trên phạm vi toàn job.
15. Theo **checkpoint epoch, micro-batch hoặc event-time window** với lateness policy phù hợp.
16. Quarantine bền vững, giới hạn lỗi được phê duyệt, báo cáo quality status/count minh bạch và không giấu dữ liệu loại bỏ.
17. Dùng **RECOVERING**, truy vấn sink theo khóa idempotency/commit marker, khôi phục coordinator state rồi xác nhận trước khi ghi terminal status.
18. Ví dụ: `missing_partition_count`, `task_retries_total`, `fan_in_queue_depth`, `merge_duration_p95`, `staging_bytes`, `publish_attempts`, `checkpoint_age`, `reconciliation_mismatch_count`.

## Ghi nhớ

- **Completion không chỉ là hết task:** job chỉ được công bố thành công khi đã có **đủ phạm vi đầu vào, đủ task logic, dữ liệu hợp lệ theo quality policy, merge đúng và output commit**.
- **Manifest là nền tảng của completeness.** Đếm message không thay được so sánh tập partition ID; số dòng không thay được bằng chứng coverage nguồn.
- **Retry và speculative execution có thể tạo nhiều report của cùng task.** Chỉ một result logic được đóng góp; result không tương đương phải được xử lý như conflict.
- **Partial aggregate phải merge đúng ngữ nghĩa**, không đếm trùng; `count/sum` có thể cộng theo khóa với overflow check, còn average/p95/distinct có quy tắc khác.
- **Kết quả tạm và kết quả cuối phải có trạng thái riêng.** Không công bố partial như final hoặc đánh dấu `SUCCEEDED` trước khi sink đã commit và được xác minh.
- **Batch, micro-batch, streaming và phân tán** đều cần cơ chế checkpoint/recovery, idempotency, backpressure và giám sát, nhưng ranh giới “hoàn tất” khác nhau.

Trong **DATA_PROCESSING**, việc tổng hợp kết quả một batch không hoàn thành chỉ vì tất cả phép `map/filter/groupingBy/reduce` đã trả về. Bảo đảm quan trọng nhất là **mọi phần dữ liệu dự kiến đều đã được xử lý theo cùng hợp đồng, các partial không trùng và kết quả cuối có thể được kiểm chứng, khôi phục và công bố một cách nhất quán**.
