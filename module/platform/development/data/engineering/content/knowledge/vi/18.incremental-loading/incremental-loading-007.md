# Phát hiện khoảng trống tiến độ và dữ liệu bị bỏ sót

Một pipeline nạp tăng dần có thể báo đã đọc tới cuối nguồn trong khi một đoạn trước đó chưa được ghi. Nó cũng có thể có dữ liệu mới nhất ở đích nhưng thiếu một khóa cũ, hoặc đã lưu record vào vùng lỗi mà chưa áp dụng vào kết quả nghiệp vụ.

Để phát hiện những tình huống này, cần đo **phạm vi đã được chứng minh hoàn tất**, không chỉ lấy timestamp hoặc offset lớn nhất. Đồng thời phải đối soát dữ liệu theo hợp đồng nguồn–đích: một cửa sổ tiến độ liên tục chưa tự chứng minh phép biến đổi đúng, còn một tổng đúng chưa tự chứng minh không có record thiếu.

Bài học xây dựng cách phát hiện theo hai lớp: bằng chứng phạm vi xử lý và bằng chứng nội dung. Ví dụ dùng hai partition có một số vị trí không chứa record ứng dụng, một phạm vi chưa nạp vào raw và một record chưa được áp dụng ở sink.

Sau bài học, bạn có thể:

- Phân biệt freshness, backlog, khoảng trống phạm vi và thiếu dữ liệu nghiệp vụ.
- Thiết kế sổ tiến độ theo từng ranh giới và từng partition.
- Tính frontier liên tục từ các khoảng đã xác minh, kể cả khoảng chồng nhau.
- Đối soát key, version, delete, số lượng và số đo với nguồn kỳ vọng độc lập.
- Khoanh vùng lỗi nguồn → raw, raw → fact và fact → kết quả phục vụ.
- Sửa khoảng thiếu bằng replay/backfill có phạm vi, bằng chứng và idempotency.

## 1. “Đã tới mới nhất” khác “đã đủ mọi phần trước đó”

Giả sử pipeline có các phạm vi sau:

```text
[100,104) đã hoàn tất
[104,106) chưa hoàn tất
[106,108) đã hoàn tất
```

Giá trị lớn nhất của end là 108. Nhưng frontier liên tục bắt đầu từ 100 chỉ tới 104. Phần [106,108) hoàn tất không tự lấp [104,106).

Tương tự, một bảng đích có updated_at hôm nay có thể vẫn thiếu một đơn từ hôm qua. Độ mới cho biết pipeline còn hoạt động ở một phần dữ liệu; nó không chứng minh toàn bộ phạm vi đã được thu nhận và áp dụng.

### 1.1 Bốn loại tín hiệu

| Tín hiệu | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Freshness | Gần đây có dữ liệu mới không? | Một record mới có thể che nhiều record thiếu |
| Backlog/lag | Còn cách frontier mục tiêu bao xa? | Phụ thuộc mốc nào được dùng; không tự kiểm tra nội dung |
| Coverage | Những phạm vi nào đã được xác minh? | Có thể vẫn có lỗi biến đổi bên trong nếu bằng chứng yếu |
| Reconciliation | Nội dung nguồn/đích có khớp hợp đồng không? | Cần đúng scope, snapshot và ngữ nghĩa |

Thiết kế đáng tin cậy thường dùng cả bốn. Không chọn một chỉ số rồi gọi nó là “độ đầy đủ”.

### 1.2 Khoảng trống số không luôn là dữ liệu mất

Không phải mọi ID hoặc offset đều phải liên tiếp.

- Sequence của database có thể có gap do giao dịch không hoàn tất, cache hoặc cách cấp số.
- Kafka offset có thể không liên tiếp trong dữ liệu consumer nhìn thấy do compaction hoặc giao dịch.
- Một feed có thể dành các sequence cho record điều khiển.
- Lịch job có thể không có batch vào một ngày nguồn không hoạt động.

PostgreSQL nêu rõ sequence không bảo đảm một dãy số không có khoảng trống; không nên dùng nó như bằng chứng mọi số đều là một hàng đã commit. Xem [PostgreSQL: sequence functions](https://www.postgresql.org/docs/current/functions-sequence.html).

Kafka cũng phân biệt vị trí trong partition với record thực sự còn/được đọc, và vị trí poll với vị trí đã commit. Xem [KafkaConsumer: offsets và consumer position](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html).

Vì vậy, kiểm tra “offset sau trừ offset trước lớn hơn 1” chỉ là một tín hiệu cần giải thích. Muốn kết luận thiếu, cần hợp đồng hoặc manifest kỳ vọng rằng record đó phải tồn tại và thuộc phạm vi được xử lý.

### 1.3 Sequence nghiệp vụ liên tiếp là một hợp đồng riêng

Nếu nguồn cam kết mỗi thiết bị phát sequence 1,2,3… và mọi sequence đều đại diện cho một record bắt buộc, gap có thể báo thiếu. Nhưng cần biết:

- Sequence có reset khi thiết bị thay hoặc khởi động lại không?
- Phạm vi là từng thiết bị, tenant hay toàn nguồn?
- Có sequence bị hủy được giải thích không?
- Có epoch/generation để phân biệt vòng đời không?
- Có record tới muộn chứ chưa thực sự mất không?

Không suy hợp đồng này chỉ từ việc vài ngày đầu dữ liệu trông liên tiếp.

## 2. Theo dõi tiến độ tại từng ranh giới

Một pipeline đi qua nhiều trạng thái:

```mermaid
flowchart LR
    P[Phạm vi được lập kế hoạch] --> R[Đã đọc từ nguồn]
    R --> S[Raw hoặc stage đã commit]
    S --> V[Đã kiểm tra và phân loại]
    V --> A[Đã áp dụng vào fact/state]
    A --> U[Đã công bố kết quả]
    V --> Q[Vùng cách ly có trách nhiệm xử lý]
    M[Manifest và bằng chứng nguồn] --> C[Đối soát coverage và nội dung]
    S --> C
    A --> C
    U --> C
    Q --> C
```

Một request đọc thành công không có nghĩa file raw đã commit. Một file raw có record không có nghĩa sink đã cập nhật. Một sink đã ghi không có nghĩa view hoặc phiên bản báo cáo đã được công bố.

### 2.1 Các mốc nên phân biệt

| Mốc khái niệm | Điều được chứng minh |
| --- | --- |
| planned_upper | Run có ý định xử lý tới đâu |
| read_position | Reader đã lấy/duyệt tới đâu theo API |
| staged_coverage | Phạm vi đã được ghi bền vững kèm manifest raw |
| decided_coverage | Mọi record trong phạm vi đã có quyết định bền vững |
| applied_coverage | Những thay đổi cần áp dụng đã có tác động ở đích |
| published_coverage | Kết quả được người dùng truy cập đã phản ánh phạm vi |
| saved_restart_position | Điểm reader/engine sẽ tiếp tục sau restart |

Các tên này là mô hình thiết kế, không phải một bộ metric sẵn có giống nhau trong mọi công cụ. Cần ánh xạ vào checkpoint, metadata source, transaction và table commit của dự án thật.

Một position đã save quá xa có thể làm reader bỏ qua khoảng thiếu sau restart. Ngược lại, position còn cũ khi sink đã ghi có thể chỉ tạo replay an toàn nếu sink idempotent. Phải biết quan hệ giữa các mốc, không chỉ so chúng có bằng nhau tại mọi thời điểm hay không.

### 2.2 Phạm vi luôn có danh tính nguồn

Khóa của một dòng tiến độ không chỉ là partition:

```text
source_identity
source_generation
partition_or_shard
consumer/model scope
stage
contract_version
range_start_inclusive
range_end_exclusive
```

Một topic bị xóa rồi tạo lại có thể dùng lại tên và offset. Một file được ghi đè dưới cùng path có thể khác nội dung. Nếu thiếu source generation hoặc artifact version, hai phạm vi có cùng số có thể không phải cùng dữ liệu.

Với database cursor, cần lưu kiểu và ý nghĩa cursor. Một LSN, timestamp và số thứ tự batch không được trộn như cùng một trục.

### 2.3 Partition cần vector frontier

Hai partition p0 và p1 có các dãy vị trí độc lập. Tiến độ có thể là:

```text
p0: verified_next=104, target_next=108
p1: verified_next=205, target_next=206
```

Không lấy max=206 làm frontier chung. Cũng không lấy min=104 để so trực tiếp với offset 200 của partition khác.

Nếu cần một báo cáo hoàn tất theo thời gian, phải có cách liên hệ vector frontier với phạm vi thời gian/report scope. Offset tự nó không cho biết hai partition đã cùng tới một event-time boundary.

### 2.4 Vùng cách ly tạo loại “đã xử lý” nào?

Một record được lưu bền vững vào quarantine có thể đã có quyết định vận hành, cho phép reader tiếp tục theo chính sách. Nhưng nó chưa được áp dụng vào fact nghiệp vụ.

Nên báo riêng:

```text
transport/accounting completeness
business application completeness
open exception scope
```

Không ghi cursor “business_complete” chỉ vì mọi lỗi đã được chuyển vào một thư mục. Cần người sở hữu, trạng thái xử lý và ảnh hưởng tới báo cáo.

## 3. Sổ phạm vi hoàn tất và frontier liên tục

### 3.1 Dùng khoảng nửa mở

```text
[start_inclusive, end_exclusive)
```

Ví dụ [100,104) bao phủ các vị trí từ 100 tới trước 104. Nó không khẳng định có đúng bốn record ứng dụng. Nó biểu đạt reader đã hoàn tất phạm vi vị trí theo hợp đồng nguồn và isolation tương ứng.

Hai khoảng [100,104) và [104,106) tiếp giáp, không có gap. Nếu chỉ có [100,104) và [106,108), gap là [104,106).

Đối với thời gian, quy tắc tương tự giúp tránh trùng biên. Nhưng coverage các cửa sổ timestamp còn chịu snapshot/visibility; một run đã query [09:00,10:00) không chứng minh mọi hàng backdate sẽ không xuất hiện sau.

### 3.2 Một dòng “SUCCESS” chưa đủ bằng chứng

Ledger có thể lưu:

```text
run_id và attempt_id
source/partition/stage
start/end
input_snapshot_or_manifest
expected_visible_record_count nếu có
observed_record_count
decision_counts
raw_commit/fact_commit/publication_reference
status
verification_method
verified_at
known_exceptions
```

Chỉ các khoảng đạt đúng điều kiện của stage mới tham gia tính coverage stage đó. Một run STARTED, stage file tạm hoặc batch ghi một phần chưa được coi là hoàn tất.

Ngay cả COMPLETE trong ledger cũng có thể sai nếu được ghi trước commit hoặc do code báo thành công khi bỏ qua lỗi. Cần đối soát ledger với artifact/transaction thật.

### 3.3 Frontier liên tục là cuối của prefix đã phủ

Cho phạm vi kỳ vọng bắt đầu tại B. Hợp các khoảng đã xác minh:

1. Cắt mỗi khoảng vào scope cần đối soát.
2. Loại khoảng rỗng/sai.
3. Sắp theo start, sau đó end.
4. Gộp các khoảng chồng hoặc tiếp giáp.
5. Frontier là cuối của đoạn gộp bắt đầu từ B, nếu có.
6. Các đoạn sau gap giữ nguyên là bằng chứng đã làm, không kéo frontier vượt gap.

Ví dụ:

```text
[100,104), [102,103), [106,108)
→ union [100,104), [106,108)
→ frontier từ 100 là 104
```

Dùng MAX(end) sẽ báo 108 sai. Dùng LAG(end) của một hàng trước có thể báo gap giả khi các khoảng lồng nhau. Cần so với end xa nhất của toàn prefix trước đó.

### 3.4 Coverage nguồn và coverage từng tầng không được tách rời

Giả sử raw chỉ có phần [100,104) và [106,108). Sink áp dụng đầy đủ mọi record mà raw có.

Có thể nói raw→sink đã xử lý đủ **tập raw hiện có**. Không thể nói source→sink đã đủ [100,108), vì raw còn thiếu khoảng ở upstream.

Độ đầy đủ đầu cuối phải mang theo bằng chứng phụ thuộc. Một tầng downstream xanh không tự chữa gap trước đó.

## 4. Kỳ vọng độc lập là nền tảng phát hiện thiếu

### 4.1 Không dùng chính target làm toàn bộ oracle

Nếu query chỉ đọc các record đã vào target, record bị bỏ trước đó không xuất hiện trong thống kê. “Không thấy lỗi” có thể chỉ là không có bằng chứng về phần chưa thu được.

Nguồn kỳ vọng có thể là:

- Manifest do producer/landing công bố.
- Snapshot nhất quán từ nguồn thẩm quyền.
- Changelog/archive đủ phạm vi.
- Control totals có định nghĩa rõ.
- Lịch batch/file được nguồn xác nhận.
- Danh sách key/version hoặc sequence có hợp đồng.
- Bộ fixture có đáp án được tính độc lập.

Mỗi loại có giới hạn. Một source count không xác định snapshot/cutoff có thể lệch chỉ vì nguồn còn thay đổi.

### 4.2 Chốt cùng scope và mức nhìn dữ liệu

Đối chiếu cần thống nhất:

```text
source generation
partition/range hoặc snapshot/cutoff
isolation và record kinds được đọc
schema/mapping/transform version
filter nghiệp vụ
revision/delete policy
grain đầu ra
timezone nếu chia scope theo ngày
```

Một nguồn hiện có 120 hàng lúc 11:00 không thể so trực tiếp với target của snapshot 10:00 rồi kết luận mất 20 hàng.

Trong PostgreSQL, hai SELECT ở Read Committed có thể thấy dữ liệu khác nhau nếu có commit giữa chúng. Chọn snapshot/cơ chế thu phù hợp trước khi dùng count làm bằng chứng. Xem [PostgreSQL: transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

### 4.3 Thay đổi cấu trúc cần phương trình đối soát riêng

Pipeline có thể lọc, dedup, explode, aggregate hoặc merge current-state. Vì vậy số row input không mặc định bằng output.

Ví dụ:

```text
Input visible records
= quyết định cho upsert
+ quyết định cho delete
+ bản lặp/stale đã được nhận diện
+ record điều khiển được phân loại
+ lỗi/cách ly còn trách nhiệm xử lý
```

Các nhóm phải không chồng nếu dùng để cộng số record. Một record có ba reason code không được tính là ba input.

Đối với current-state, cần dựng expected state theo version rồi so target. Không đếm mỗi revision thành một hàng hiện hành bắt buộc.

## 5. Fixture: hai partition và hai vị trí mất dữ liệu khác nhau

Đây là tình huống học tập độc lập. Mục tiêu là dựng bảng trạng thái hiện hành theo key K1…K7 và giữ lịch sử quyết định theo vị trí nguồn.

### 5.1 Hợp đồng

- Nguồn được đóng băng tại manifest M1, cùng một source generation.
- Hai partition có phạm vi p0 [100,108) và p1 [200,206).
- Manifest độc lập liệt kê đúng các record ứng dụng nhìn thấy theo chế độ đọc đã chọn.
- Một số vị trí trong khoảng không có record ứng dụng hiển thị; không tự tạo record cho chúng.
- Upsert chứa amount thay thế, không phải delta.
- Version tăng riêng theo key.
- Delete có version và được giữ thành marker.
- Cùng key/version cùng nội dung là duplicate; khác nội dung là conflict.
- Trong fixture chính, mọi record nghiệp vụ đều hợp lệ và không có conflict.
- State đầu rỗng.
- Amount dùng cùng đơn vị giá trị trừu tượng; không gán đơn vị tiền.

Đây là hợp đồng của bộ dữ liệu. Nó không có nghĩa mọi topic production đều có manifest hoàn hảo hoặc mọi offset trống đều có cùng nguyên nhân.

### 5.2 Manifest record kỳ vọng M1

| Partition/offset | Event | Key | Version | Op | Amount |
| --- | --- | --- | --- | --- | --- |
| p0/100 | E1 | K1 | 1 | upsert | 100 |
| p0/101 | E2 | K2 | 1 | upsert | 60 |
| p0/103 | E3 | K1 | 2 | upsert | 120 |
| p0/104 | E4 | K3 | 1 | upsert | 40 |
| p0/106 | E5 | K2 | 2 | delete | Trống |
| p0/107 | E6 | K4 | 1 | upsert | 25 |
| p1/200 | E7 | K5 | 1 | upsert | 80 |
| p1/201 | E8 | K6 | 1 | upsert | 30 |
| p1/202 | E9 | K5 | 2 | upsert | 90 |
| p1/204 | E10 | K7 | 1 | upsert | 15 |
| p1/205 | E11 | K6 | 2 | upsert | 35 |

Manifest xác nhận p0/102, p0/105 và p1/203 không chứa record ứng dụng thuộc tập kỳ vọng ở phạm vi/isolation này.

Vì vậy:

```text
Độ dài khoảng vị trí:
p0: 108-100 = 8
p1: 206-200 = 6
Tổng độ dài vị trí = 14

Record ứng dụng kỳ vọng:
p0: 6
p1: 5
Tổng = 11
```

Không kết luận thiếu ba record chỉ vì 14−11=3. Ngược lại, record E4 tại p0/104 thật sự được manifest yêu cầu, nên nó không thể được giải thích bằng “offset có gap là bình thường”.

### 5.3 Các sự cố được cho trước

Sự cố A, nguồn → raw:

```text
p0 [100,104) đã ghi raw và xác minh.
p0 [104,106) chưa ghi thành công.
p0 [106,108) đã ghi raw và xác minh.
```

E4 không có trong raw. p0/105 không có record kỳ vọng, nhưng phạm vi [104,106) vẫn cần được đọc/xác minh đúng giao thức để đóng gap.

Sự cố B, raw → sink:

```text
p1 [200,206) đã có đủ 5 record raw.
E11 tại p1/205 chưa được áp dụng vào state đích.
Các record p1/200,201,202,204 đã áp dụng thành công.
```

Do code tiến độ sai, saved restart position vẫn được lưu p0=108, p1=206. Không có open exception hợp lệ giải thích hai record thiếu. Giả sử các tác động khác đã commit đúng và có ledger để xác nhận.

### 5.4 Trạng thái quan sát được

Raw có 10 record: thiếu E4.

Đích có quyết định áp dụng cho 9 record nguồn: thiếu E4 và E11. Đây là số record lịch sử đã được áp dụng, không phải số hàng current-state.

State đích:

| Key | State thực tế |
| --- | --- |
| K1 | v2, live, amount 120 |
| K2 | v2, deleted, amount null |
| K3 | Chưa có |
| K4 | v1, live, amount 25 |
| K5 | v2, live, amount 90 |
| K6 | v1, live, amount 30 |
| K7 | v1, live, amount 15 |

Active count=5; tổng=120+25+90+30+15=280.

### 5.5 Oracle từ toàn manifest

Dựng state từ 11 record kỳ vọng:

| Key | State đúng |
| --- | --- |
| K1 | v2, live, amount 120 |
| K2 | v2, deleted, amount null |
| K3 | v1, live, amount 40 |
| K4 | v1, live, amount 25 |
| K5 | v2, live, amount 90 |
| K6 | v2, live, amount 35 |
| K7 | v1, live, amount 15 |

Active count=6; tổng=325.

Sai lệch:

```text
K3 thiếu hoàn toàn: +40 cần bổ sung.
K6 bị cũ một version: +5 chênh amount.
Tổng thiếu: 45.
325 - 280 = 45.
```

Nếu chỉ anti-join key, có thể tìm K3 nhưng không tìm K6 vì K6 đã tồn tại. Cần so cả version và nội dung.

### 5.6 Frontier xác minh và lag được báo

Từ bằng chứng:

| Partition | Saved restart next | Raw verified prefix từ đầu scope | End-to-end applied prefix | Target next của manifest |
| --- | --- | --- | --- | --- |
| p0 | 108 | 104 | 104 | 108 |
| p1 | 206 | 206 | 205 | 206 |

p0 có những record sau 104 đã áp dụng, nhưng prefix đầu cuối vẫn dừng ở 104. p1 thiếu tác động của record bắt đầu ở offset 205 nên prefix applied dừng ở 205.

Nếu chỉ lấy saved next làm consumer lag, cả hai có thể báo 0 so với target next. Bằng chứng đầu cuối vẫn chưa đủ.

Chênh vị trí cần xử lý là p0 4 vị trí và p1 1 vị trí theo bảng, nhưng số record thiếu thực là 1 ở mỗi partition. Không biến chênh offset thành số row mất.

## 6. Kiểm tra phạm vi bằng SQL

Các query sau dùng cú pháp SQL kiểu PostgreSQL và bảng kiểm soát minh họa. Chúng diễn đạt phép kiểm tra, không phải một hệ thống thật đã chạy.

### 6.1 Cấu trúc dữ liệu kiểm soát

```text
expected_scopes:
  source_generation, partition_id, scope_start, scope_end

verified_coverage:
  source_generation, partition_id, stage,
  range_start, range_end, status,
  evidence_reference
```

Trong fixture, scope p0=100..108 và p1=200..206. Range phải có start<end. Key, source_generation, stage và evidence phải được kiểm tra trước khi gộp.

Không tạo verified_coverage bằng cách lấy MIN/MAX offset của vài raw row. Hai row đầu/cuối không chứng minh phần giữa đã đọc đủ.

### 6.2 Tìm gap bằng running maximum

```sql
WITH clipped AS (
    SELECT
        s.source_generation,
        s.partition_id,
        s.scope_start,
        s.scope_end,
        GREATEST(c.range_start, s.scope_start) AS lo,
        LEAST(c.range_end, s.scope_end) AS hi
    FROM expected_scopes s
    JOIN verified_coverage c
      ON s.source_generation = c.source_generation
     AND s.partition_id = c.partition_id
    WHERE c.stage = 'RAW'
      AND c.status = 'VERIFIED'
      AND c.range_end > s.scope_start
      AND c.range_start < s.scope_end
),
ordered AS (
    SELECT *,
        MAX(hi) OVER (
            PARTITION BY source_generation, partition_id
            ORDER BY lo, hi
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS covered_until_before
    FROM clipped
    WHERE lo < hi
),
internal_gaps AS (
    SELECT
        source_generation,
        partition_id,
        COALESCE(covered_until_before, scope_start) AS gap_start,
        lo AS gap_end
    FROM ordered
    WHERE lo > COALESCE(covered_until_before, scope_start)
),
trailing_gaps AS (
    SELECT
        s.source_generation,
        s.partition_id,
        COALESCE(MAX(c.hi), s.scope_start) AS gap_start,
        s.scope_end AS gap_end
    FROM expected_scopes s
    LEFT JOIN clipped c
      ON s.source_generation = c.source_generation
     AND s.partition_id = c.partition_id
    GROUP BY
        s.source_generation, s.partition_id,
        s.scope_start, s.scope_end
    HAVING COALESCE(MAX(c.hi), s.scope_start) < s.scope_end
)
SELECT * FROM internal_gaps
UNION ALL
SELECT * FROM trailing_gaps
ORDER BY source_generation, partition_id, gap_start;
```

Giả định mỗi partition có một scope cần đối soát trong expected_scopes. Nếu có nhiều scope, thêm scope_id vào key partition/window của query để không trộn các phạm vi độc lập.

Kết quả RAW của fixture: p0 [104,106). p1 không có raw gap.

Nếu áp dụng cùng cách cho coverage đầu cuối đã được xác minh, thêm p1 [205,206) và vẫn giữ p0 [104,106) là một gap; phần p0 [106,108) đã có không bị phủ nhận.

### 6.3 Vì sao running MAX tốt hơn LAG(end)?

Ví dụ:

```text
[100,110)
[101,102)
[105,106)
```

LAG(end) trước dòng thứ ba là 102, có thể báo sai gap [102,105). Nhưng khoảng đầu đã bao phủ tới 110.

Running MAX của mọi hi trước đó là 110, nên không có gap. Với query thực tế, phải kiểm tra duplicate range, null và source scope trước; thuật toán gộp không cứu metadata sai.

### 6.4 Tính frontier từ gap đầu

Nếu scope bắt đầu B:
- Không có gap: verified frontier bằng scope_end.
- Có gap: verified frontier bằng gap_start nhỏ nhất.
- Không có coverage: gap là toàn scope và frontier=B.

Frontier là một tóm tắt hữu ích cho vận hành. Vẫn lưu toàn bộ interval set để biết phần nào sau gap đã hoàn tất, tránh replay quá rộng khi không cần.

Không sửa một hàng max_end trong control table thành “đã đủ” trước khi đã lấp và xác minh gap.

## 7. Đối soát record: nguồn → raw → quyết định → state

### 7.1 Khóa vận chuyển và khóa nghiệp vụ dùng cho hai việc

Để tìm record nguồn thiếu trong raw, dùng:

```text
source_generation + partition_id + source_offset
```

Để so current-state, dùng business key và version/operation/content. Cùng một sự kiện được xuất lại ở offset khác có thể là duplicate về nghiệp vụ nhưng là một lần giao nhận khác.

Raw audit có thể giữ mọi lần giao nhận. Bảng current không cần một hàng cho mỗi transport record. Không dùng row count của current-state để đối chiếu 11 input record trực tiếp.

### 7.2 Anti-join tìm E4 chưa vào raw

Giả sử expected_records được tạo từ manifest M1, raw_receipts chứa record đã commit:

```sql
SELECT e.*
FROM expected_records e
WHERE NOT EXISTS (
    SELECT 1
    FROM raw_receipts r
    WHERE r.source_generation = e.source_generation
      AND r.partition_id = e.partition_id
      AND r.source_offset = e.source_offset
);
```

Kỳ vọng E4 p0/104. Kiểm tra raw_receipts có key vận chuyển duy nhất hoặc gộp các attempt khi đối soát; nhiều retry audit không được hiểu là nhiều source record khác nhau.

Ngược lại, kiểm tra raw có record ngoài manifest scope giúp phát hiện đọc nhầm generation, scope hoặc file.

### 7.3 Tìm record đã raw nhưng chưa có quyết định

```sql
SELECT r.*
FROM raw_receipts r
WHERE r.manifest_id = 'M1'
  AND NOT EXISTS (
      SELECT 1
      FROM durable_decisions d
      WHERE d.source_generation = r.source_generation
        AND d.partition_id = r.partition_id
        AND d.source_offset = r.source_offset
        AND d.transform_contract = 'current-state-v1'
  );
```

Kỳ vọng E11 p1/205 trong fixture, nếu decision ledger chính xác phản ánh tác động bền vững.

Một dòng decision chỉ ghi “đã gửi request” chưa đủ để gọi đã applied. Có thể cần trạng thái APPLIED, DUPLICATE, STALE, QUARANTINED… cùng commit reference tương ứng. Điều kiện allowed terminal outcome phải do hợp đồng quyết định.

Không chỉ tìm absence. Một record có decision FAILED hoặc PENDING cũng chưa hoàn tất. Một record QUARANTINED có thể đã accounted nhưng vẫn mở business exception.

### 7.4 So nội dung cùng vị trí

Anti-join chỉ phát hiện missing identity. Nếu raw có cùng offset nhưng payload bị cắt/sai mapping, identity vẫn match.

Cần so canonical source fields hoặc fingerprint có quy tắc:
- Schema/encoding.
- Key.
- Operation.
- Version.
- Payload theo kiểu.
- Null.
- Checksum thuật toán/version nếu dùng.

Hash của toàn raw byte hữu ích cho sao chép byte-for-byte. Hash nghiệp vụ sau chuẩn hóa có mục tiêu khác. Đừng so chúng như cùng một loại bằng chứng.

### 7.5 So expected current-state với target

Sau khi dựng expected_state từ manifest bằng version contract:

```sql
SELECT
    COALESCE(e.record_key, a.record_key) AS record_key,
    e.version AS expected_version,
    a.version AS actual_version,
    e.is_deleted AS expected_deleted,
    a.is_deleted AS actual_deleted,
    e.amount AS expected_amount,
    a.amount AS actual_amount
FROM expected_state e
FULL OUTER JOIN actual_state a
  ON e.record_key = a.record_key
WHERE e.record_key IS NULL
   OR a.record_key IS NULL
   OR e.version IS DISTINCT FROM a.version
   OR e.is_deleted IS DISTINCT FROM a.is_deleted
   OR e.amount IS DISTINCT FROM a.amount;
```

Cú pháp IS DISTINCT FROM ở đây để so cả null. Kiểm tra trước key không null, đúng grain và đầy đủ source/tenant scope; fixture chỉ có một scope.

Kết quả phải gồm:
- K3: expected v1/40, actual missing.
- K6: expected v2/35, actual v1/30.

K2 marker delete v2 cần có ở cả hai phía. Active row absence của K2 không thay bằng chứng marker còn được giữ để chống stale replay.

### 7.6 Quan hệ nhiều bước cần đối chiếu từng cạnh

Nếu source→raw đủ nhưng raw→state thiếu, sửa reader nguồn chưa chắc giải quyết lỗi sink. Nếu state đúng mà mart sai, cần kiểm tra aggregate/publication.

Một bảng chẩn đoán:

| Kết quả đối soát | Vùng cần điều tra trước |
| --- | --- |
| Expected source thiếu trong raw | Filter/cursor/landing/retention nguồn |
| Raw có, decision không có hoặc pending | Transform, lỗi bị nuốt, transaction sink |
| Decision applied nhưng state lệch | Atomicity, version guard, writer cạnh tranh, ledger sai |
| State đúng, mart lệch | Grain, aggregate, affected partition, cache/publication |
| Mart đúng, API cũ | Serving snapshot/cache/replication hoặc con trỏ phiên bản |

Đó là hướng khoanh vùng, không phải một kết luận nguyên nhân tự động. Mỗi bước cần bằng chứng commit và hợp đồng.

## 8. Count, tổng, checksum và fingerprint: dùng theo tầng

### 8.1 Count đúng vẫn có thể thiếu

Một target có 11 dòng nhưng một record lặp và một record thiếu vẫn khớp count nguồn. Một current-state có đủ bảy key nhưng một key ở version cũ cũng có thể sai.

Nên kiểm tra đồng thời:

```text
record count theo grain đúng
distinct identity count
missing/extra identity set
version/content differences
operation counts
known exceptions
```

Trong fixture:
- Expected transport records=11.
- Raw receipts distinct=10.
- Source records có tác động đã được xác nhận=9.
- Expected current-state rows=7, gồm một marker.
- Expected active rows=6.

Những con số không phải mâu thuẫn: chúng đếm các grain khác nhau.

### 8.2 Tổng chỉ là control total có định nghĩa

Tổng active expected=325, actual=280 giúp đo tác động. Nó không chỉ ra đầy đủ record thiếu nào.

Nếu K3 thiếu 40 nhưng K6 bị ghi dư 40, tổng có thể bằng nhau. Nếu missing record có amount 0, tổng không đổi. Delete có thể làm thiếu cả key và tổng theo hướng khác.

Cần tổng theo các chiều có ý nghĩa như partition, ngày nghiệp vụ, tenant, nhóm và operation. Không so tổng amount của mọi revision với tổng current-state: các revision cũ không còn cùng grain.

Với tiền/decimal dùng so chính xác theo hợp đồng. Với đại lượng gần đúng, định nghĩa tolerance từ trước và vẫn kiểm tra key/unit. Tolerance không sửa lỗi duplicate hoặc sai đơn vị.

### 8.3 Min/max giúp khoanh vùng, không chứng minh coverage

MAX(offset), MAX(updated_at), MIN/MAX(event_at) có thể giúp xác định biên hiện có. Chúng không bảo đảm mọi phần ở giữa đã được xử lý.

Trong fixture, p0/107 đã có ở raw và sink. MAX p0 offset trông rất mới dù E4/p0/104 còn thiếu.

Một record có timestamp tương lai còn có thể làm freshness trông tốt hoặc cursor đi quá xa. Kiểm tra miền thời gian, clock và đơn vị epoch trước khi dùng mốc đó cho tiến độ.

### 8.4 Hash cần encoding và grain ổn định

Hash có thể giảm chi phí đối soát tập lớn, nhưng cần:
- Chốt field, type, unit và schema version.
- Phân biệt null với chuỗi rỗng.
- Chuẩn hóa biểu diễn timestamp/decimal.
- Không đưa run_id/processed_at thay đổi mỗi retry vào fingerprint logic.
- Quy định thứ tự row nếu hash trên một chuỗi.
- Xử lý duplicate như multiset nếu chúng có ý nghĩa.

Một hash matching là bằng chứng theo thuật toán và giả định collision, không phải phép chứng minh tuyệt đối mọi nội dung bằng nhau. Khi lệch cần drill-down để tìm key khác.

Không tự chế XOR-only checksum rồi coi duplicate không thể bị che: một số phép gom checksum có thể triệt tiêu các phần lặp. Kết hợp count, key coverage và hash có thiết kế phù hợp.

### 8.5 Chia bucket để điều tra tập lớn

Có thể chia theo:
- Source partition/range.
- Ngày/giờ nghiệp vụ đã cố định timezone.
- Tenant hoặc nhóm key.
- Hash bucket của identity với thuật toán ổn định.

So count/fingerprint từng bucket, rồi chỉ full-outer/anti-join ở bucket lệch. Luôn giữ key/payload reference để đi tới record cụ thể.

Một bucket đẹp ở hiện tại không chứng minh lịch sử từng revision đủ. Đầu vào và grain cần khớp mục tiêu đối soát.

## 9. Gap tiến độ không giống gap nội dung

### 9.1 Những khả năng cần phân biệt

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Không có interval run trong lịch | Batch bị thiếu hay nguồn không có dữ liệu theo lịch? |
| Interval đã query nhưng record đến sau | Visibility/backdate/lookback có bao phủ không? |
| Offset không có record đọc được | Hợp lệ theo nguồn/isolation hay bị mất do retention/compaction? |
| Raw đầy đủ, current thiếu key | Merge/filter/error có bỏ record không? |
| Current đúng, history thiếu revision | Bản cũ đã bị mất nhưng bị current revision che |
| Exception được lưu nhưng chưa áp dụng | Accounted hoàn tất khác business-complete |
| Scope vẫn đang chạy | Pending/backlog khác lost |
| Nguồn kỳ vọng cũng không đầy đủ | Chưa thể kết luận completeness đầu cuối |

Một record chưa xuất hiện ở đích tại thời điểm kiểm tra có thể chỉ đang chờ. Cần dùng frontier và SLA để phân biệt “đang xử lý” với “đã bị vượt qua mà không hoàn tất”.

### 9.2 Timestamp coverage không khóa được dữ liệu backdate

Các interval [09:00,10:00), [10:00,11:00) được query thành công có thể phủ toàn ngày theo **phạm vi truy vấn**. Nhưng nếu 11:30 mới có row updated_at=09:45, query trước đó không thể đã thấy nó.

Vì vậy một ledger time-window cần ghi:
- Snapshot/isolation của mỗi lần đọc.
- Có lateness/lookback contract nào.
- Có đối soát sâu hoặc ingestion index độc lập không.
- Mức đầy đủ được công bố là đã query hay đã xác minh settled source.

Không đổi nhãn query coverage thành source completeness mà thiếu bằng chứng.

### 9.3 Cơ chế không phát hiện được thì phải công bố “chưa biết”

Nếu không có source manifest, snapshot đầy đủ hoặc sequence contract, hệ thống có thể chỉ biết những gì đã nhận. Nó không thể chứng minh không có record chưa từng được gửi/thu.

Có thể xây thêm control totals ở producer, periodic reconciliation hoặc lịch kiểm tra nguồn. Trước khi có, trạng thái nên là giới hạn xác minh, không tự báo missing=0.

Một dashboard không nên biến “chưa có detector” thành “không có vấn đề”.

### 9.4 Delete và dữ liệu loại theo hợp đồng

Nếu target cố ý chỉ chứa active keys, một delete đúng làm giảm row count. Nó không phải missing lỗi.

Ngược lại, nếu delete bị bỏ, một hàng cũ vẫn có thể tồn tại. Khi so source snapshot current với target, đó là extra key hoặc state mismatch. Cần định nghĩa source deletion, marker và retention phù hợp.

Một bảng lịch sử không được xóa record cũ chỉ để có count giống current source. Chọn expected set theo sản phẩm dữ liệu cần phục vụ.

## 10. Sửa khoảng thiếu mà không tạo lỗi mới

### 10.1 Quy trình chẩn đoán trước sửa

1. Chốt target frontier/snapshot cần kiểm tra.
2. Giữ bằng chứng raw, control ledger và commit references.
3. Phân loại gap ở ranh giới nào.
4. Xác định expected records/content trong phạm vi.
5. Kiểm tra nguồn hoặc archive còn đủ.
6. Kiểm tra key/version, idempotency và writer quyền ghi.
7. Lập repair manifest và oracle.
8. Chạy sửa, xác minh rồi mới cập nhật trạng thái coverage.

Không sửa progress bằng cách kéo con số về/ra trước mà không biết tác động đã commit. Cursor là điều khiển đọc, không phải thao tác tự phục hồi dữ liệu.

### 10.2 Sửa fixture theo hai đường

**Repair A: p0 source→raw [104,106).**

- Đọc nguồn/archive đúng generation và range.
- Manifest xác nhận chỉ có E4 là record ứng dụng cần nhận trong range này.
- Ghi E4 vào raw bền vững cùng evidence của phạm vi.
- Áp dụng E4 K3/v1=40 theo merge contract.
- Kiểm tra K3 và quyết định/commit.
- Đánh dấu coverage đã xác minh cho phạm vi.

**Repair B: p1 raw→sink cho E11/p1/205.**

- Raw đã có E11, không cần giả định nguồn phải phát lại mới sửa được.
- Kiểm tra nội dung E11 theo manifest.
- Áp dụng K6/v2=35, thay K6/v1=30.
- Ghi decision/commit bền vững.
- Xác minh coverage [205,206) ở tầng áp dụng.

Hai repair có thể được điều phối riêng với scope và quyền ghi rõ. Không để một lỗi ở repair B làm metadata repair A trông như chưa có, hoặc ngược lại.

### 10.3 Kết quả sau sửa

```text
K3 bổ sung: total 280 → 320.
K6 nâng v1/30 lên v2/35: total 320 → 325.

Raw expected transport set: đủ 11 record.
Application decisions: đủ 11 record theo fixture.
Current-state: 7 key, gồm K2 deleted.
Active: 6 key, tổng 325.
End-to-end verified next: p0=108, p1=206.
```

Thứ tự hai repair có thể đổi tổng trung gian. Kết quả cuối và bằng chứng phải khớp oracle.

Sau repair, replay cùng scope lần nữa không tạo K3 trùng hoặc cộng thêm amount của K6. K3 cùng version/nội dung là duplicate; K6 v2 giống state là duplicate.

### 10.4 Có nên lùi saved restart position?

Có thể dùng replay từ mốc cũ nếu:
- Consumer/engine hỗ trợ theo giao thức đúng.
- Scope được cô lập hoặc quyền ghi được điều phối.
- Sink chịu được bản lặp và revision cũ.
- Không mất khả năng bắt kịp nguồn.
- Đã biết những thay đổi mới hơn không bị ghi lùi.

Nhưng không phải mọi repair cần lùi con trỏ production. Một repair job đọc archive/raw theo manifest riêng có thể an toàn và dễ giới hạn hơn.

Giữ saved position=108/206 không tự là bằng chứng đã sửa. Sau repair, cần ledger coverage và nội dung mới chứng minh. Nếu phát hiện metadata cũ sai, ghi correction/audit để không mất lịch sử sự cố.

### 10.5 Khi nguồn cần đọc đã mất

Nếu p0/104 không còn ở nguồn, không có raw/archive/snapshot tương ứng và không có nguồn thẩm quyền khác, không được bịa E4.

Cần:
- Đánh dấu phạm vi không thể xác minh hoặc dữ liệu thiếu.
- Nêu tác động đã biết và phần chưa biết.
- Tìm nguồn thay thế có căn cứ.
- Chọn partial publication hoặc dừng công bố theo hợp đồng.
- Lưu quyết định và người chịu trách nhiệm.

“Đặt cursor về earliest hiện còn” có thể giúp tiếp tục, nhưng không phục hồi phần đã mất. Đừng báo fully recovered chỉ vì job chạy tiếp.

### 10.6 Sửa downstream và publication

Nếu active state đã đúng nhưng một mart từng tính total=280, mart cần được sửa/công bố lại. Repair ở fact không tự cập nhật mọi cache/report.

Xác định affected scopes:
- Key.
- Ngày/partition nghiệp vụ.
- Aggregate hoặc join downstream.
- Publication generation.
- Consumer/export đã dùng bản cũ nếu cần thông báo trong quy trình tổ chức.

Bài không yêu cầu gửi thông báo tự động; điều cần thiết kế là cơ chế lineage để biết dữ liệu nào bị ảnh hưởng.

## 11. Ngăn gap tái diễn bằng commit và quyền sở hữu

### 11.1 Không tiến qua phần chưa hoàn tất

Một worker xử lý các phạm vi song song có thể hoàn tất [106,108) trước [104,106). Chỉ coordinator tính union coverage mới được công bố prefix đúng từ đầu.

Mã giả:

```text
on_verified_range(range):
    durably append evidence for this range
    merge verified intervals for this source/partition/stage
    recompute contiguous frontier from the required baseline
    publish the frontier only through a protected metadata update
```

Không dùng một biến global max(end) làm vị trí đã áp dụng đủ. Một worker chậm chưa xong không được “thắng” bằng con số lớn của worker khác.

### 11.2 Ghi dữ liệu và bằng chứng phải ghép được

Có thể dùng:
- Cùng transaction cho dữ liệu và metadata phù hợp.
- Artifact immutable + manifest commit.
- Ledger ứng dụng idempotent cùng dữ liệu.
- Giao thức commit của engine/connector.
- Bộ đối soát độc lập để phát hiện sai lệch giữa ledger và dữ liệu.

Mỗi phương án cần kiểm tra failure boundary. Nếu ghi ledger VERIFIED trước file raw commit, nó có thể che file thiếu. Nếu dữ liệu ghi xong nhưng ledger chưa đổi, replay có thể hợp lệ nếu idempotency đúng.

Một logger ghi “processed 11 rows” trước khi transaction commit chưa là bằng chứng bền vững.

### 11.3 Writer cũ và run chồng lấn

Khi retry/backfill và incremental cùng chạy:
- Version guard bảo vệ trạng thái không lùi.
- Quyền công bố/fencing bảo vệ generation mới khỏi writer cũ.
- Metadata cursor update cần compare-and-set hoặc cơ chế điều phối phù hợp.
- Scope và attempt phải có identity riêng.

Một run cũ hoàn tất muộn không được ghi C thấp hơn hoặc ghi đè kết quả mới. Một run mới cũng không được bỏ qua gap cũ chỉ vì upper lớn hơn.

### 11.4 Lỗi bị nuốt tạo gap nội dung khó thấy

Một vòng lặp nguy hiểm:

```text
for record in batch:
    try:
        write(record)
    catch:
        log(error)
commit batch upper
```

Nếu log không bền vững/không có trách nhiệm tiếp tục, record có thể mất. Trong fixture, E11 mô phỏng hậu quả này.

Có thể cho phép tiếp tục sau lỗi record theo hợp đồng, nhưng phải giữ decision và quarantine bền vững, công bố open exception, rồi có quy trình repair. Không để catch mọi exception biến lỗi sink toàn hệ thống thành hàng nghìn record “bỏ qua hợp lệ”.

## 12. Đặt các kiểm tra vào DataOps

### 12.1 Phân lớp kiểm tra theo cadence

| Lớp | Tần suất điển hình theo nhu cầu | Mục tiêu |
| --- | --- | --- |
| Mỗi run | Trước/sau commit | Biên scope, manifest, key, row accounting |
| Gần realtime | Theo chu kỳ giám sát | Cursor vượt verified prefix, pending quá hạn |
| Định kỳ theo scope | Phù hợp chi phí/retention | Source–target key/version/value reconciliation |
| Sau thay đổi lớn | Trước/sau chuyển phục vụ | Replay fixture, snapshot, filter và sink protocol |
| Sau sự cố | Theo repair plan | Xác minh phạm vi thiếu và kết quả phục hồi |

Không đặt lịch cứng cho mọi hệ thống. Cần đủ sớm để sửa trước khi mất nguồn và đáp ứng yêu cầu độ tươi/đầy đủ.

### 12.2 dbt tests và nguồn metadata

dbt có data tests để diễn đạt assertion về cột, bảng hoặc view; các kiểm tra uniqueness/not-null có thể bổ sung với truy vấn coverage/reconciliation riêng. Xem [dbt: data tests](https://docs.getdbt.com/reference/resource-properties/data-tests).

Các assertion hữu ích:
- Range start<end, source scope không null.
- Key vận chuyển/raw duy nhất theo định nghĩa receipt logic.
- Không có expected record thiếu raw.
- Không có raw record thiếu terminal decision được phép.
- Không có current-state mismatch theo expected snapshot.
- Không có marker xóa bắt buộc bị mất.
- Không có open exception vượt thời hạn.
- Frontier lưu không vượt frontier đã xác minh theo stage contract.

Freshness có thể được đo riêng ở nguồn. Một kết quả freshness tốt không thay các assertion trên.

### 12.3 Cảnh báo phải nêu scope và bằng chứng

Một cảnh báo hữu ích:

```text
Source generation: example-g1
Stage: SOURCE_TO_RAW
Partition: p0
Target scope: [100,108)
Missing verified coverage: [104,106)
Expected visible record missing: E4 at offset104
Saved next: 108
Verified prefix: 104
Available repair source: archive M1
Owner/runbook: <tham chiếu được quản lý>
```

Cảnh báo “data pipeline failed” không nói khoảng nào có nguy cơ mất. Cảnh báo “lag=0” không nên xóa một exception coverage đang mở.

Các nhãn metric cần giới hạn cardinality. Có thể lưu chi tiết key/offset trong bảng sự cố và chỉ đưa tổng/trạng thái vào hệ thống metric; không biến hàng triệu business key thành label.

### 12.4 Ưu tiên theo thời gian còn sửa được

Theo dõi:
- Gap cũ nhất.
- Tuổi pending decision.
- Retention/archive còn đọc được tới đâu.
- Thời gian dự kiến replay.
- Khối lượng nghiệp vụ ảnh hưởng.
- Đầu ra đã công bố và phạm vi người dùng.

Một gap nhỏ sắp mất nguồn có thể cần sửa trước một gap lớn còn archive dài hạn. Chọn ưu tiên dựa trên tác động và khả năng phục hồi, không chỉ số row.

### 12.5 Biên bản sự cố và đóng gap

```text
Incident/run id:
Source identity/generation:
Expected scope and snapshot:
Gap type: coverage / missing identity / stale state / content mismatch
Stage where evidence first diverges:
Verified prefix vs saved position:
Expected/missing/extra records:
Business impact and open uncertainty:
Repair source and manifest:
Target commit and decision evidence:
Downstream scopes recomputed:
Post-repair reconciliation result:
Remaining exceptions:
Cause and prevention change:
```

Đóng gap chỉ sau khi cả phạm vi và nội dung đạt điều kiện. Nếu một record còn nằm trong quarantine, có thể đóng một transport incident nhưng business exception vẫn mở; trạng thái cần nói đúng điều đó.

## 13. Kiểm thử detector bằng phản ví dụ

Một detector cần được thử với lỗi có đáp án, không chỉ chạy trên dữ liệu đang tốt.

| Ca thử | Detector phải phân biệt |
| --- | --- |
| Bỏ toàn khoảng [104,106) | Coverage gap và missing E4 |
| Đọc đủ raw, bỏ áp dụng E11 | Không báo source→raw mất; báo raw→sink thiếu |
| Offset102/105/203 không có record kỳ vọng | Không bịa ba record mất |
| Ghi lặp E6 | Distinct identity/duplicate audit không che thiếu |
| Giữ K6 key nhưng ở v1 | Key-only check chưa đủ; state compare phải bắt |
| Ghi sai amount nhưng giữ count | Content/measure check phải bắt |
| Thay một missing bằng một extra | Count có thể bằng, set comparison phải bắt |
| Record nằm trong quarantine | Accounted khác business-applied |
| Source generation mới dùng lại offset | Không gộp với coverage generation cũ |
| Ledger VERIFIED nhưng raw file mất | Evidence/artifact validation phải bắt |
| Source snapshot đổi giữa hai count | Không kết luận từ scope không tương đương |
| Khoảng lồng nhau | Running MAX không báo gap giả |

Với fixture chính, test pass khi phát hiện đúng E4/E11 và không gán thiếu cho các offset đã được manifest giải thích. Sau repair, test phải chứng minh expected set/state khớp và replay lại không làm đổi nghiệp vụ.

Các đoạn SQL và quy trình ở bài là tài liệu thực hành. Bài không khẳng định đã chạy một Kafka cluster, database hay dbt project thật.

## 14. Bài tập

Làm trước khi xem phần hướng dẫn đáp án.

### Bài 1 — Frontier và max

Có các khoảng đã xác minh [100,104), [102,103), [106,108), baseline100.

a. MAX(end) bằng bao nhiêu?

b. Frontier liên tục từ baseline là bao nhiêu?

c. Gap là gì?

d. Vì sao đoạn [106,108) đã xong không cho phép báo toàn scope đủ?

### Bài 2 — Gap số có phải mất dữ liệu?

Manifest fixture có 11 record trong tổng độ dài khoảng vị trí14.

a. Có thể kết luận thiếu ba record không?

b. Offset nào không có record ứng dụng kỳ vọng?

c. Vì sao E4/p0/104 vẫn là missing thật?

d. Primary-key sequence của database bị nhảy có tự chứng minh có hàng đã commit bị mất không?

### Bài 3 — Chẩn đoán fixture

a. Record nào thiếu ở nguồn→raw?

b. Record nào có raw nhưng chưa áp dụng?

c. State nào thiếu key, state nào bị cũ version?

d. Tổng target/source đúng và chênh lệch bao nhiêu?

e. Source current-state có bao nhiêu key tổng cộng và bao nhiêu active key?

### Bài 4 — Các chỉ số đánh lừa

Một hệ thống chỉ kiểm tra saved next=(108,206), freshness gần hiện tại và active_count=5.

a. Vì sao lag theo saved position có thể bằng0 mà dữ liệu vẫn thiếu?

b. Max timestamp/offset ở p0 có thể che E4 thế nào?

c. Nếu count khớp thì đã đủ chưa?

d. Key anti-join có tìm được K6 version cũ không?

### Bài 5 — Sửa đúng phạm vi

a. Repair E4 nên bắt đầu từ nguồn nào và range nào?

b. Repair E11 có bắt buộc đọc lại source không?

c. Tổng thay đổi thế nào sau hai repair?

d. Replay cùng repair lần nữa có được tăng tổng không?

e. Khi source/archive cần thiết đã mất, kết luận nào phù hợp?

### Bài 6 — Coverage có quarantine

Một batch đọc đủ, ghi raw đủ và lưu một record lỗi vào quarantine bền vững. Cursor tiếp tục theo chính sách, nhưng record chưa có tác động nghiệp vụ.

a. Có thể gọi transport/accounting complete không?

b. Có thể gọi business-applied complete không?

c. Dashboard cần thêm trạng thái gì?

d. Khi nào được đóng business exception?

### Bài 7 — Thẩm định detector

Nhóm đề xuất:

```text
- Frontier = MAX(end) của mọi run SUCCESS.
- Missing record count = end_offset - start_offset - row_count.
- Chỉ so COUNT(*) và SUM(amount).
- Oracle lấy từ bảng target đang có.
- Catch lỗi sink, ghi log rồi commit upper.
- Nếu thiếu thì tăng saved offset tới cuối để job chạy tiếp.
```

Nêu các vấn đề và thiết kế thay thế có thể phát hiện, sửa và đối soát gap.

## 15. Hướng dẫn đáp án

### Bài 1

a.108.

b.104.

c.[104,106).

d.Coverage có gap nên chỉ chứng minh một prefix tới104, dù có đoạn sau đã xong. Giữ interval set để sửa đúng phần thiếu, không dùng max làm bằng chứng liên tục.

### Bài 2

a.Không.

b.p0/102, p0/105, p1/203 theo manifest đã cho.

c.Manifest độc lập yêu cầu E4 tại104, và scope raw chưa được xác minh bao phủ record đó. Nó không phải một số trống được phép.

d.Không. Sequence có thể có gap hợp lệ; cần hợp đồng hoặc bằng chứng record đã tồn tại/thuộc scope.

### Bài 3

a.E4 p0/104.

b.E11 p1/205.

c.K3 thiếu; K6 còn v1/30 thay vì v2/35.

d.Target280, expected325, chênh45=40 của K3 +5 do K6 cũ.

e.Bảy key current-state, gồm K2 deleted; sáu key active.

### Bài 4

a.Saved position có thể đã bị ghi vượt phần chưa hoàn tất. Nó là metadata khởi động lại, không tự là bằng chứng sink đủ.

b.p0/107 đã có nên max trông tới cuối, nhưng p0/104 ở giữa vẫn thiếu.

c.Chưa; missing+extra/duplicate có thể bù số lượng và tổng có thể bù giá trị.

d.Không. K6 đã có key; cần so revision/operation/content.

### Bài 5

a.Nguồn/archive đúng generation/manifest cho [104,106), xác minh record ứng dụng kỳ vọng là E4 và offset105 không có record thuộc tập đó. Ghi raw rồi áp dụng và kiểm chứng.

b.Không. Raw đã có E11, có thể sửa từ raw với bằng chứng nội dung/manifest và giao thức sink đúng.

c.280→320 khi bổ sung K3; rồi320→325 khi K6 tăng từ30 lên35. Nếu thứ tự sửa đổi, tổng trung gian khác nhưng cuối vẫn325.

d.Không. Cùng key/version/nội dung là duplicate; tác động nghiệp vụ giữ nguyên.

e.Ghi phạm vi thiếu/chưa thể xác minh, tìm nguồn thay thế và công bố trạng thái phù hợp. Không tự báo khôi phục đầy đủ khi chỉ tiếp tục từ dữ liệu còn lại.

### Bài 6

a.Có thể, nếu hợp đồng cho phép và quyết định/quarantine có bằng chứng bền vững đầy đủ.

b.Không, vì record chưa được áp dụng hoặc có quyết định nghiệp vụ cuối cùng phù hợp.

c.Open exception, scope/key/range ảnh hưởng, owner, tuổi lỗi và trạng thái xử lý; tách nó khỏi cursor/freshness.

d.Sau khi nguyên nhân được giải quyết và có bằng chứng áp dụng/correction/loại theo quyết định được phép, cùng đối soát kết quả. “Đã lưu vào quarantine” chưa đủ.

### Bài 7

- MAX(end) bỏ qua gap; dùng union interval và frontier prefix theo source/partition/stage.
- Chênh offset không bằng count record kỳ vọng; dùng manifest/isolation/source contract.
- Count/sum không phát hiện mọi set/content/version/delete mismatch.
- Target không chứa phần đã bị bỏ trước đó; cần oracle nguồn/snapshot/manifest độc lập.
- Log lỗi không tự là decision bền vững và business completeness; kiểm soát commit, quarantine và recovery.
- Tăng offset không tạo dữ liệu đã thiếu; repair/replay có phạm vi và idempotency rồi xác minh.

Thiết kế thay thế lưu bằng chứng từng ranh giới, chốt snapshot/range, kiểm tra expected→raw→decision→state→publication, giữ exception rõ và sửa đúng stage. Chỉ cập nhật verified coverage sau khi artifact/commit và nội dung đạt điều kiện, đồng thời giữ audit của metadata tiến độ từng bị sai.
