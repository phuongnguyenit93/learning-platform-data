# Thiết kế cửa sổ đọc lại để xử lý dữ liệu đến muộn

Một lần nạp tăng dần có thể đã đi qua mốc 10:00, nhưng lúc 10:20 một record mang timestamp 09:45 mới xuất hiện trong nguồn đọc. Nếu lần sau chỉ lấy timestamp từ 10:00 trở đi, record đó bị bỏ mãi dù các job đều thành công.

Cửa sổ đọc lại, hay lookback window, mở rộng phạm vi đọc về trước mốc đã xử lý để tìm những thay đổi xuất hiện muộn. Nó giảm chi phí so với đọc toàn bộ lịch sử, nhưng chỉ bao phủ được phần dữ liệu nằm trong cửa sổ đã chọn. Thiết kế cần ghép ba điều kiện: **chọn đúng trục thời gian, đọc đủ phạm vi và ghi lại an toàn**.

Sau bài học, bạn có thể:

- Phân biệt event time, timestamp dùng để nạp và thời điểm record thực sự đọc được.
- Tính biên đọc lại từ mốc thành công trước đó thay vì một đồng hồ tùy ý.
- Chọn độ rộng từ phân bố độ muộn và yêu cầu đầy đủ.
- Xử lý bản lặp, revision, delete và retry tại đích.
- Phát hiện dữ liệu ngoài cửa sổ bằng đối soát và đưa vào backfill.
- Kiểm tra tính đúng của source filter, target pruning và kết quả downstream.

## 1. Cửa sổ đọc lại giải quyết vấn đề gì?

Một bộ lọc đơn giản:

```sql
WHERE source_updated_at > :last_seen_timestamp
```

giả định mọi record có timestamp cũ hơn mốc đã thấy đều đã được quan sát. Giả định này có thể sai khi:

- Nguồn ghi hàng ngoại tuyến rồi đồng bộ sau.
- Loader nạp dữ liệu không theo thứ tự timestamp.
- Replica hoặc file landing xuất hiện chậm.
- Giao dịch có timestamp được gán trước khi commit.
- Timestamp nguồn bị backdate hoặc đồng hồ lùi.
- Source_updated_at không được cập nhật khi nguồn sửa một trường.
- Cột được dùng thực ra là event time, giữ nguyên qua correction.

Cửa sổ đọc lại cho phép lần sau đọc lại một đoạn cũ thay vì tin rằng đoạn đó đã hoàn toàn ổn định.

dbt mô tả lookback như cách giảm việc bỏ sót late-arriving facts, đồng thời chỉ ra record muộn hơn cửa sổ vẫn có thể bị thiếu. Nó là một đánh đổi giữa chi phí và độ bao phủ, không phải lời hứa tự động đầy đủ. Xem [dbt: incremental models và late-arriving facts](https://docs.getdbt.com/best-practices/materializations/4-incremental-models).

### 1.1 Đọc lại không đồng nghĩa cộng lại

Nếu cùng record xuất hiện trong hai lần đọc, đích cần nhận ra nó là cùng một sự kiện/phiên bản.

```text
read overlap + append vô điều kiện
→ nguy cơ tạo bản sao

read overlap + phép cộng delta vô điều kiện
→ nguy cơ cộng lặp

read overlap + merge/idempotency đúng hợp đồng
→ có thể cập nhật mà không nhân tác động
```

Một câu WHERE tốt chưa đủ nếu cách ghi vẫn coi mọi hàng đọc được là một nghiệp vụ mới.

### 1.2 Cửa sổ không thay thế mọi nguồn thay đổi

Nếu nguồn xóa vật lý một hàng và không phát dấu xóa, timestamp query không thấy hàng đã mất. Tăng lookback không tự tạo ra delete event.

Nếu nguồn giữ log/changelog có thứ tự commit tin cậy, cursor theo log có thể là cách phát hiện thay đổi phù hợp hơn việc quét timestamp. Khi đó vẫn có thể cần đọc lại hoặc replay do lỗi, nhưng cơ chế đầy đủ khác với lookback trên một bảng mutable.

Hãy chọn từ ngữ đúng: cửa sổ timestamp là một chiến lược thu thập có giả định, không phải thuộc tính bắt buộc của mọi pipeline incremental.

## 2. Ba mốc thời gian cần tách

| Mốc | Ý nghĩa | Vai trò |
| --- | --- | --- |
| event_at | Khi sự kiện nghiệp vụ xảy ra | Phân tích theo ngày/cửa sổ phát sinh |
| cursor_at | Timestamp được chọn làm điều kiện đọc tăng dần | Xác định scope đọc lại |
| available_at | Khi record thực sự nhìn thấy được từ đường đọc của job | Đo độ muộn về khả năng quan sát |

Trong ví dụ, cursor_at là source_updated_at đã chuẩn hóa UTC. Nó không được mặc định là commit order tuyệt đối.

Một correction của sự kiện ngày hôm qua có thể có event_at cũ nhưng cursor_at mới. Một record backdated có thể có cả event_at và cursor_at cũ dù available_at mới.

### 2.1 Chọn trục đọc theo thay đổi, phân ngày theo nghiệp vụ

Một pipeline thường cần:

```text
Phát hiện thay đổi:
  cursor_at hoặc vị trí CDC có hợp đồng

Gắn kết quả vào ngày/cửa sổ:
  event_at + business calendar
```

Nếu lọc event_at chỉ trong 30 phút gần nhất, một correction của sự kiện ngày hôm qua vẫn bị bỏ dù source_updated_at vừa đổi.

Nếu nguồn không có timestamp cập nhật đáng tin cậy, cần nói rõ lookback theo event time chỉ hỗ trợ phạm vi muộn đã cam kết, hoặc dùng CDC/đối soát khác. Không đổi tên event_at thành updated_at để tạo cảm giác an toàn.

### 2.2 Available_at không phải lúc nào cũng có sẵn

Một hệ thống raw có thể ghi ingested_at/first_seen_at tại ranh giới tin cậy. Cột này giúp đo khi dữ liệu bắt đầu sẵn sàng cho tầng downstream.

Nếu job trực tiếp đọc một database mutable, thời điểm một hàng commit hoặc trở nên nhìn thấy trên replica có thể không được lưu như một cột. Cần telemetry, log hoặc một thử nghiệm để ước lượng. Đừng tự điền available_at bằng now() rồi khẳng định đó là thời điểm nguồn thật sự có dữ liệu.

Một mốc first_seen_at chỉ có ý nghĩa khi chưa bỏ sót record trước khi ghi mốc đó. Nếu tầng raw đã mất dữ liệu, downstream lookback không tự khôi phục phần không được thu thập.

### 2.3 Timestamp không tự tạo thứ tự commit

Trong PostgreSQL, một SELECT ở Read Committed thấy snapshot tại lúc câu lệnh bắt đầu; giao dịch commit sau đó có thể chỉ xuất hiện ở lần đọc khác. Hai SELECT liên tiếp còn có thể thấy snapshot khác nhau. Xem [PostgreSQL: transaction isolation](https://www.postgresql.org/docs/current/transaction-iso.html).

Nếu updated_at được gán lúc giao dịch bắt đầu nhưng giao dịch commit lâu sau, giá trị timestamp có thể đã nằm trước lower bound của lần nạp tới.

Tie-breaker primary key giúp paging trong một snapshot ổn định, nhưng không làm giao dịch chưa hiển thị trở thành đã nhìn thấy. Cửa sổ và giao thức snapshot/CDC cần xét đúng vấn đề visibility.

## 3. Định nghĩa biên đọc bằng mốc thành công

Ký hiệu:

- C: biên trên độc quyền đã xác nhận thành công của lần nạp trước.
- U: biên trên độc quyền được chốt cho lần nạp này.
- L: độ rộng lookback.
- B: biên bắt đầu có dữ liệu/khởi tạo theo manifest.

Phạm vi đọc:

```text
lower = max(B, C - L)
read_scope = [lower, U)

WHERE cursor_at >= lower
  AND cursor_at < U
```

Khoảng chồng lấn có chủ ý giúp record xuất hiện muộn được đọc lại. Biên dưới đóng nhận record đúng mốc C-L; biên trên mở đẩy record đúng U sang lần sau.

### 3.1 C không nhất thiết là max timestamp trong đích

Nếu một lần đọc rỗng thành công, C vẫn có thể tiến tới U theo giao thức, dù max(cursor_at) ở target không đổi. Ngược lại, một giá trị timestamp tương lai lỗi ở target có thể đẩy max quá xa.

Một bảng run/control có thể lưu:

```text
model/source scope
last_successful_upper_exclusive
lookback_policy_version
run_id
input_snapshot/manifest
status và commit/publication reference
```

Một số model dùng max timestamp ở target làm cursor thực dụng. Nếu chọn cách đó, phải hiểu hành vi khi target rỗng, lọc mất hàng mới nhất, xóa, timestamp lỗi và lịch chạy gián đoạn. Không xem nó là metadata tiến độ đầy đủ trong mọi kiến trúc.

### 3.2 Chốt U một lần cho run

Có thể lấy U từ một frontier nguồn đáng tin cậy hoặc từ một lịch/cutoff đã chọn. Một safety delay S có thể cho:

```text
U = scheduled_cutoff - S
```

S cho nguồn thêm thời gian ổn định trước khi phạm vi được xử lý. Nó tạo độ trễ có chủ ý, không bảo đảm tự khắc phục mọi giao dịch/loader chậm.

Không gọi current_timestamp nhiều lần ở các bước rồi để U thay đổi giữa đọc, đối soát và lưu C. Truyền U cố định qua run, ghi timezone và precision.

Trong một bảng nguồn mutable, chốt U chưa đóng băng snapshot. Cần lưu hoặc xác định snapshot thật nếu muốn tái hiện chính tập dữ liệu đã nhìn thấy.

### 3.3 Lưu C sau điều kiện thành công

Quy trình:

```text
load C
→ chốt lower/U và snapshot
→ đọc/stage
→ kiểm tra và hợp nhất
→ ghi/công bố kết quả bền vững
→ xác nhận phạm vi theo chính sách lỗi
→ cập nhật C thành U
```

Không lưu C=U ngay khi job bắt đầu. Nếu job chết sau đó, lần sau có thể cho rằng một phạm vi chưa ghi đã hoàn tất.

Nếu đích đã commit nhưng C chưa đổi, run có thể đọc lại phần đó. Đích cần an toàn khi replay, hoặc dữ liệu và C cần một giao thức commit nguyên tử phù hợp.

### 3.4 Khoảng đọc khi bị gián đoạn

C lấy từ lần thành công trước, nên sau một thời gian job không chạy, scope có thể dài hơn L:

```text
C cũ ---- đoạn overlap ---- dữ liệu chưa xử lý kéo dài ---- U mới
```

L chỉ là phần đọc lùi trước C, không phải giới hạn tổng độ dài query. Nếu thay lower bằng now()-L, một đợt dừng dài hơn L có thể làm bỏ hẳn đoạn chưa xử lý.

Downtime có thể làm tăng backlog, thời gian chạy và rủi ro mất nguồn do retention. Nhưng không cộng downtime vào L một cách máy móc nếu giao thức C giữ đúng phần chưa xử lý; hãy tính tổng phạm vi phải đọc và khả năng nguồn còn giữ nó.

## 4. Chọn L từ điều kiện bao phủ

### 4.1 Một điều kiện có thể kiểm tra

Với một record lần đầu có thể nhìn thấy trong run n, giả sử cursor_at=t và biên thành công trước đó là C_prev. Record được chọn khi:

```text
t >= C_prev - L
và
t < U_n
```

Nếu t < U_n nhưng t < C_prev-L, nó đã nằm ngoài cửa sổ. Các run sau có C tiến lên thường càng không đọc lại được nó, trừ khi có backfill hoặc phạm vi đặc biệt.

Có thể tính replay_distance cho record muộn:

```text
replay_distance = max(0, C_prev - cursor_at)
```

L phải bao phủ khoảng này trong những điều kiện hệ thống muốn cam kết. Khoảng đó khác với available_at-event_at hoặc available_at-cursor_at.

### 4.2 Đo phân bố và phần đuôi

Thu thập theo source/tenant/type:

- Cursor đến lúc dữ liệu thật sự quan sát được.
- Mức clock skew hoặc backdating.
- Độ trễ loader/replica và giao dịch dài.
- Khoảng cách lịch chạy, safety delay và thời điểm snapshot.
- Correction so với observation mới.
- Giá trị ảnh hưởng, không chỉ số record.
- Những giai đoạn sự cố, không chỉ ngày bình thường.

Một bound có hợp đồng và một percentile quan sát là hai loại bằng chứng. “99.9% vào trong L” không chứng minh 100% đầy đủ.

Nếu các thành phần được cộng để chọn L, phải định nghĩa chúng không chồng lấn và cùng trục thời gian. Đừng cộng network delay hai lần trong cả visibility delay lẫn loader delay.

### 4.3 Chọn tuyến xử lý phần ngoài L

Có thể kết hợp:

- Lookback ngắn chạy thường xuyên.
- Cửa sổ sâu hơn chạy định kỳ.
- Đối soát đầy đủ theo scope/time partition.
- Backfill theo danh sách key bị ảnh hưởng.
- Full rebuild khi chi phí và nguồn cho phép.
- CDC hoặc ingestion frontier đáng tin cậy để cải thiện phát hiện thay đổi.

Một cửa sổ rộng hơn vẫn là một cửa sổ hữu hạn. Nếu nguồn cho backdate tùy ý, không có L hữu hạn nào tự bảo đảm thấy mọi thay đổi.

Cần báo rõ “đã đủ theo phạm vi và lateness contract nào” thay vì nói incremental luôn đồng bộ tuyệt đối.

## 5. Fixture: ba lần nạp và một record nằm ngoài cửa sổ

Đây là dữ liệu học tập độc lập. Mọi timestamp ở ngày **2026-11-12, UTC**; bảng chỉ viết giờ/phút để dễ đọc.

Nguồn thực hành là một tập lịch sử revision append-only; mỗi dòng chỉ nhìn thấy từ available_at trở đi và còn được giữ trong suốt bài. Trong triển khai thật, có thể cần raw changelog hoặc snapshot nguồn để có tính chất này. Không giả định một bảng current chỉ giữ một hàng có thể cung cấp mọi revision lịch sử.

### 5.1 Hợp đồng nguồn và đích

- Khóa là record_id trong scope nguồn đã xác định.
- Revision tăng riêng theo khóa.
- Upsert là amount thay thế, không phải delta để cộng thêm.
- Delete chứa revision và không có amount.
- Cùng khóa/revision cùng nội dung là duplicate.
- Cùng khóa/revision khác nội dung là conflict.
- Revision thấp hơn đích bị bỏ qua.
- Marker delete được giữ để chống dữ liệu cũ.
- event_at giữ nguyên qua các revision của cùng khóa trong fixture.
- cursor_at là thời gian nguồn ghi revision theo hợp đồng bài.
- Amount có cùng một đơn vị giá trị trừu tượng; đề không gán đơn vị tiền.

Trước 09:00, đã có một lần đọc thành công tới C0=09:00 trên nguồn khi chưa có các dòng fixture. Đích rỗng. Biên khởi tạo B=08:00. Chọn L=30 phút.

### 5.2 Dữ liệu

| Dòng | Key/revision | Operation | Amount | event_at | cursor_at | available_at |
| --- | --- | --- | --- | --- | --- | --- |
| D1 | K1/v1 | upsert | 100 | 08:40 | 09:10 | 09:11 |
| D2 | K2/v1 | upsert | 60 | 09:00 | 09:50 | 09:51 |
| D3 | K3/v1 | upsert | 40 | 09:30 | 09:45 | 10:20 |
| D4 | K1/v2 | upsert | 120 | 08:40 | 10:15 | 10:16 |
| D5 | K4/v1 | upsert | 25 | 09:20 | 09:20 | 10:40 |
| D6 | K2/v2 | delete | Trống | 09:00 | 10:50 | 11:10 |
| D7 | K5/v1 | upsert | 10 | 10:00 | 11:20 | 11:21 |

Đọc và merge theo version, không phụ thuộc thứ tự dòng query. Mỗi run dùng một snapshot tại thời điểm ghi trong lịch sau.

### 5.3 Lịch chạy

| Run | Snapshot nguồn | C trước run | U chốt | Lower=C-L |
| --- | --- | --- | --- | --- |
| R1 | 10:00 | 09:00 | 10:00 | 08:30 |
| R2 | 11:00 | 10:00 | 11:00 | 09:30 |
| R3 | 12:00 | 11:00 | 12:00 | 10:30 |

Mỗi run thành công mới lưu C=U. Timestamp phải thỏa cửa sổ và dòng phải nhìn thấy trong snapshot; một record không thể được query chỉ vì cursor_at của nó đã nằm trong khoảng.

### 5.4 R1: scope [08:30,10:00)

Tại snapshot 10:00:

- D1/D2 đã nhìn thấy và cursor nằm trong scope.
- D3 có cursor 09:45 nhưng chưa nhìn thấy tới 10:20.
- D5 có cursor 09:20 nhưng chưa nhìn thấy tới 10:40.
- Các revision khác chưa thỏa phạm vi/visibility.

Kết quả:

```text
K1=v1/100
K2=v1/60
Tổng active=160
C sau thành công=10:00
```

R1 không thể biết D3/D5 chỉ từ snapshot này. Thành công về kỹ thuật không có nghĩa mọi timestamp trước U đã vĩnh viễn ổn định.

### 5.5 R2: scope [09:30,11:00)

Tại snapshot 11:00, các dòng được chọn là:

| Dòng | Lý do | Quyết định merge |
| --- | --- | --- |
| D2 K2/v1 | Overlap, cursor 09:50 | Duplicate, giữ 60 |
| D3 K3/v1 | Giờ đã nhìn thấy, cursor 09:45 trong scope | Thêm K3=40 |
| D4 K1/v2 | Cursor 10:15 trong scope | Thay K1 từ 100 sang 120 |

D5 có cursor 09:20, nằm trước lower 09:30 nên bị bỏ dù đã nhìn thấy từ 10:40. D6 có cursor 10:50 nhưng chưa thấy tới 11:10.

Kết quả sau R2:

```text
K1=v2/120
K2=v1/60
K3=v1/40
Tổng active=220
C=11:00
```

Theo nguồn đầy đủ nhìn thấy lúc 11:00, còn có K4/v1=25 nên tổng đúng của trạng thái nguồn tại đó là 245. Lookback 30 phút đã bắt D3 nhưng không bắt D5.

### 5.6 R3: scope [10:30,12:00)

Các dòng chọn được:

| Dòng | Lý do | Quyết định |
| --- | --- | --- |
| D6 K2/v2 delete | Cursor 10:50, đã nhìn thấy | Ghi marker v2/deleted, gỡ K2 khỏi active |
| D7 K5/v1 | Cursor 11:20, đã nhìn thấy | Thêm K5=10 |

D5 vẫn ở ngoài. C càng tiến về sau thì một cửa sổ L cố định thông thường không tự quay lại bắt D5.

Đích sau R3:

```text
K1=v2/120
K2=v2/deleted
K3=v1/40
K5=v1/10

Active total=120+40+10=170
C=12:00
K4 chưa có ở đích
```

Trạng thái đúng từ toàn bộ bảy dòng đã nhìn thấy lúc 12:00 là:

```text
K1=v2/120
K2=v2/deleted
K3=v1/40
K4=v1/25
K5=v1/10

Active total=195
```

Chênh lệch 25 là K4 bị bỏ ngoài cửa sổ. Không báo đã đồng bộ đầy đủ chỉ vì R3 hoàn tất.

### 5.7 Cần L bao nhiêu trong lịch này?

Đối với D3 ở R2:

```text
C_prev - cursor_at = 10:00 - 09:45 = 15 phút
```

L=30 bắt được.

Đối với D5 ở R2:

```text
C_prev - cursor_at = 10:00 - 09:20 = 40 phút
```

L=40 phút với lower đóng tại 09:20 sẽ bắt D5 trong lịch cụ thể này. Nếu muốn dư địa, chọn lớn hơn theo yêu cầu và phép đo.

Visibility delay của D5 là 10:40−09:20=80 phút, khác replay_distance=40 phút ở lịch này. Không lấy hai số làm cùng một khái niệm. Một bound cho mọi lịch/snapshot cần phân tích điều kiện tổng thể, không suy từ một fixture rằng L=40 luôn đủ cho dữ liệu trễ 80 phút.

## 6. Tầng ghi: overlap phải hội tụ về một trạng thái đúng

### 6.1 Stage và kiểm tra trước merge

Một run nên tạo stage có định danh:

```text
run_id
input_snapshot_id
lower_inclusive
upper_exclusive
source_system
record_id
revision
operation
event_at
cursor_at
amount
quality_status
```

Trước merge:

1. Kiểm tra key/revision bắt buộc.
2. Kiểm tra payload theo op.
3. Phát hiện cùng key/revision khác nội dung.
4. Gộp bản lặp cùng nội dung.
5. Chọn thay đổi phù hợp ở grain đích.
6. Bảo đảm source batch có tối đa một candidate cuối mỗi key nếu merge current-state theo cách đó.

Nếu cần lịch sử revision, lưu chúng ở fact lịch sử riêng trước khi rút gọn về current-state. Không dùng current target để chứng minh mọi thay đổi trung gian đã đủ.

### 6.2 Merge current state theo revision

Mã giả:

```text
apply(candidate):
    atomically for key:
        current = read current state

        if current absent:
            store candidate, including a delete marker
        else if candidate.revision > current.revision:
            replace current
        else if candidate.revision < current.revision:
            ignore as stale
        else if same logical content:
            ignore as duplicate
        else:
            record conflict and follow failure policy
```

Thao tác compare-and-write phải được sink thực thi nguyên tử theo giao thức phù hợp. Không chỉ so trong bộ nhớ rồi ghi vô điều kiện.

MERGE là một công cụ điều kiện insert/update/delete, không tự giải quyết source batch trùng key. PostgreSQL yêu cầu tránh nhiều candidate cùng sửa một target row; có thể phát sinh lỗi cardinality hoặc uniqueness. Xem [PostgreSQL: MERGE](https://www.postgresql.org/docs/current/sql-merge.html).

Đừng giải quyết lỗi merge bằng cách chọn một candidate ngẫu nhiên. Chọn theo revision và conflict policy đã xác nhận.

### 6.3 Xóa không xuất hiện trong cửa sổ không phải delete

Một query chỉ trả các thay đổi gần đây. Việc K1 không có trong R3 không có nghĩa phải xóa K1 khỏi target.

Vì vậy không dùng:

```text
WHEN NOT MATCHED BY SOURCE THEN DELETE
```

trên toàn target khi source chỉ là một cửa sổ thay đổi. Nó có thể xóa mọi hàng không được đọc lại trong run.

Chỉ áp dụng xóa do thiếu source khi source thật sự là một ảnh đầy đủ của scope được đối soát và giao thức đã định nghĩa hành vi đó.

### 6.4 Delete cần được nguồn biểu đạt

D6 được fixture cung cấp rõ, nên R3 ghi K2/v2/deleted. Một bảng current xóa vật lý K2 mà không ghi change record không cung cấp cùng thông tin.

Các lựa chọn gồm:

- CDC/changelog có delete.
- Soft delete cập nhật cursor/version.
- Đối soát snapshot đầy đủ trong scope.
- Một bảng/tập dấu xóa có retention phù hợp.

Marker tại sink cần tồn tại đủ để stale replay không làm K2 sống lại. Cửa sổ lookback không tự quyết định TTL marker.

### 6.5 Retry khi target đã ghi nhưng C chưa tiến

Nếu R2 ghi đủ K1/K2/K3 rồi crash trước lưu C=11:00, C vẫn 10:00. Retry lại scope [09:30,11:00) với cùng manifest nếu có thể; các version đã ghi được nhận là duplicate.

Nếu source snapshot mới có thêm record đủ scope, run có thể đọc một tập khác. Điều đó có thể được thiết kế hợp lệ, nhưng phải ghi manifest/attempt thực tế và không nói đó là tái hiện byte-for-byte run trước.

Để tái lập và đối soát, chốt staging snapshot/manifest trước ghi đích là cách dễ kiểm soát. Nếu C và target khác hệ thống, cần giao thức recovery khi commit một bên không biết kết quả; không báo thành công trước khi điều kiện bền vững đạt.

## 7. SQL cho phạm vi đọc và dbt incremental

### 7.1 Filter có biên cố định

SQL minh họa PostgreSQL cho R2:

```sql
WITH run_parameters AS (
    SELECT
        TIMESTAMPTZ '2026-11-12 09:30:00+00' AS lower_at,
        TIMESTAMPTZ '2026-11-12 11:00:00+00' AS upper_at
)
SELECT s.*
FROM source_revision_snapshot s
CROSS JOIN run_parameters p
WHERE s.cursor_at >= p.lower_at
  AND s.cursor_at < p.upper_at;
```

source_revision_snapshot phải là ảnh đã chốt/được nhận diện. Trong fixture, nó chỉ có các dòng available_at tới thời điểm snapshot của run. Không query một cột available_at giả định rằng production source luôn có cột đó.

Có thể tính lower từ control table và policy. Cần kiểm tra timestamp typed, UTC/zone thống nhất và precision của biên.

### 7.2 Mẫu model dbt có tham số truyền vào

Mẫu sau giả định adapter hỗ trợ merge và cú pháp literal timestamptz kiểu PostgreSQL:

```sql
{{
  config(
    materialized='incremental',
    incremental_strategy='merge',
    unique_key=['source_system', 'record_id']
  )
}}

select
    source_system,
    record_id,
    revision,
    operation,
    event_at,
    cursor_at,
    amount
from {{ ref('stg_revision_candidates') }}

{% if is_incremental() %}
where cursor_at >=
      timestamptz '{{ var("read_lower_inclusive") }}'
  and cursor_at <
      timestamptz '{{ var("read_upper_exclusive") }}'
{% endif %}
```

Các biến phải do bộ điều phối truyền với timestamp đã kiểm tra và chốt trong manifest. Model SQL trên chỉ minh họa **phạm vi đầu vào và grain key**, chưa triển khai đầy đủ version guard, conflict, delete marker và control-table commit.

dbt dùng unique_key cho cách khớp/cập nhật trong các strategy phù hợp; hành vi phụ thuộc adapter/strategy. Key thiếu/null hoặc nhiều source row cùng key có thể gây lỗi hay bản trùng. Xem [dbt: cấu hình incremental và unique key](https://docs.getdbt.com/docs/build/incremental-models).

Không mặc định generated MERGE của mọi adapter có điều kiện “revision mới hơn”. Nếu replay có thể chứa state cũ, cần model nguồn current hóa phù hợp hoặc giao thức merge/strategy tùy biến đã kiểm chứng. Với một full rebuild, nhánh không incremental cũng phải tạo đúng current-state từ lịch sử, không append mọi revision vào bảng grain key.

### 7.3 unique_key không phải test chất lượng tự động

Khai báo key mô tả cách nhận diện hàng; nó không tự chứng minh dữ liệu key duy nhất. Kiểm tra key source/target và nội dung conflict riêng. Xem [dbt: unique_key](https://docs.getdbt.com/reference/resource-configs/unique_key).

Một model có key vẫn có thể ghi lùi giá trị nếu source chọn revision cũ. Một model không key thường dễ append lại phần overlap. Kiểm tra cả grain và giá trị, không chỉ cấu hình.

### 7.4 Khi nguồn có bảng ingest bất biến

Nếu raw landing có ingest_sequence hoặc ingested_at đáng tin cậy gắn với mọi change, có thể đọc thay đổi theo trục đó rồi cập nhật event date cũ. Phải giữ event time và source version để xử lý nội dung.

Điều này có thể giảm phụ thuộc vào backdated source_updated_at ở tầng downstream. Nhưng nếu loader trước raw đã bỏ D5, raw downstream cũng không tự biết D5 tồn tại.

Đánh giá đầy đủ từng ranh giới: nguồn nghiệp vụ → landing → normalized → serving.

## 8. Cửa sổ nguồn và phạm vi ghi đích phải tương thích

Đọc đúng D4 từ cursor_at mới chưa đủ nếu lúc ghi, query chỉ tìm target trong các event partition gần đây.

### 8.1 Source filter khác target match

D4 là K1/v2, event_at 08:40, cursor_at 10:15. Nó được R2 đọc qua cursor. Nếu target đã có K1/v1 ở partition event ngày cũ và MERGE chỉ match target trong “một giờ event mới nhất”, hàng cũ có thể bị loại khỏi điều kiện ON.

Hệ quả tùy sink:

- Insert thêm một K1 vì tưởng không match.
- Vi phạm ràng buộc unique.
- Giữ đồng thời bản cũ và mới ở hai partition.
- Không cập nhật đúng hàng cần sửa.

Một predicate tối ưu scan đã thay đổi quan hệ match, nên phải chứng minh nó bao phủ mọi key có thể được đọc lại/sửa.

dbt incremental_predicates có thể được đưa vào điều kiện khớp với target, không chỉ filter source. Cần kiểm tra SQL đã biên dịch và strategy/adapter thực tế. Xem [dbt: incremental predicates](https://docs.getdbt.com/docs/build/incremental-models).

Không đặt cửa sổ source theo updated_at rồi target theo event_at với cùng số phút mà mặc định chúng tương đương.

### 8.2 Các cách hạn chế target an toàn hơn

Tùy hệ lưu trữ:

- Tra match theo đầy đủ key với index/clustering thích hợp.
- Xác định danh sách key/partition bị ảnh hưởng, kể cả vị trí cũ.
- Dùng mapping key→partition có kiểm soát.
- Mở phạm vi target đủ theo lateness/correction contract đã chứng minh.
- Chọn bảng current-state riêng để merge, rồi tạo aggregate/partition phục vụ.

Nếu một bản sửa được phép đổi event_at, cần xử lý cả partition cũ và mới. Chỉ ghi hàng mới vào ngày mới có thể để bản cũ và tổng cũ tồn tại.

### 8.3 Partition overwrite cần toàn bộ scope thay thế

Một batch lookback có thể chỉ chứa các record thay đổi, không phải toàn bộ event của một ngày. Nếu overwrite cả partition ngày bằng batch đó, các record không đổi trong ngày có thể bị xóa.

Quy trình đúng cho partition replacement thường là:

```text
phát hiện key/ngày bị ảnh hưởng
→ đọc lại đầy đủ dữ liệu có thẩm quyền cho scope thay thế
→ tính lại
→ kiểm tra
→ công bố/replace đúng scope
```

Không đồng nhất “đọc lại 30 phút cursor” với “đã có đủ mọi fact của ngày event liên quan”.

### 8.4 Downstream aggregate cần sửa theo scope thật

Trong fixture, K1/v2 vẫn thuộc event_at 08:40; cập nhật amount phải đi vào cửa sổ/ngày cũ của K1. D6 xóa K2 làm tổng của scope cũ giảm, dù revision được nhận lúc 11:10.

Một aggregate được tính từ các candidate mới rồi cộng vào tổng cũ có thể nhân các bản overlap hoặc không gỡ giá trị revision cũ. Có thể:

- Duy trì đóng góp theo key/version một cách nguyên tử.
- Hoặc tái tính aggregate cho các scope bị ảnh hưởng từ current fact đầy đủ.

Tập affected scopes cần lấy từ trạng thái trước và sau nếu các trường phân nhóm có thể đổi. Cửa sổ đọc chỉ xác định thay đổi cần xét, không tự xác định mọi hàng output cần thay.

## 9. Phát hiện phần nằm ngoài lookback

### 9.1 Không đo độ đầy đủ chỉ trên dữ liệu đã lọt cửa sổ

Nếu telemetry lấy từ chính query [C-L,U), nó không thấy D5 và có thể báo “0 record vượt lookback”. Đó là mẫu quan sát bị giới hạn bởi bộ lọc.

Cần một nguồn bằng chứng khác, chẳng hạn:

- Manifest các file/batch vừa nạp với min/max source timestamp.
- Changelog/ingestion index theo thời điểm tiếp nhận.
- Mẫu snapshot đối soát độc lập.
- Query sâu định kỳ theo scope.
- Control totals/keys từ nguồn thẩm quyền.

Nếu không có nguồn quan sát độc lập, hãy nêu giới hạn của ước lượng lateness. Không gọi “không phát hiện” là “không tồn tại”.

### 9.2 Đối soát fixture tại 12:00

Dùng snapshot đầy đủ các revision đã nhìn thấy tới 12:00. Chọn current theo key/version đúng hợp đồng rồi so với target.

Kỳ vọng:

```text
Source current active keys: K1,K3,K4,K5
Target active keys:         K1,K3,K5
Missing at target:          K4/v1/25

Source active total: 195
Target active total: 170
Difference: 25
```

Cả source và target đều giữ K2/v2/deleted trong state kiểm soát nếu mô hình dùng marker. Kiểm tra marker riêng, không chỉ active rows.

Một full outer comparison theo key và nội dung phát hiện:
- Khóa thiếu.
- Khóa thừa.
- Revision/operation/amount khác.
- Marker xóa bị mất hoặc hàng đã xóa còn hoạt động.

Tổng đúng không thay so sánh từng key, vì các sai lệch có thể bù nhau.

### 9.3 Backfill K4 mà không phá cursor thường lệ

Tại C=12:00, đổi policy L từ 30 lên 40 phút sẽ có lower=11:20. Nó **không** tự đọc lại D5 cursor 09:20 đã mất trước đó.

Có thể tạo một run backfill riêng:

```text
source snapshot: nguồn đủ phạm vi tại 12:00
scope: key K4, hoặc khoảng cursor đủ để chứa D5
transform/version: cùng hợp đồng đã kiểm chứng
target: merge theo version
normal C: vẫn quản lý theo run thường lệ
backfill manifest: ghi riêng
```

Sau khi K4/v1 được chấp nhận, total active thành 195. Replay lại backfill không tạo thêm K4 hoặc cộng thêm 25.

Nếu chọn chạy lại một khoảng sâu rộng hơn, cần chốt lower/U/snapshot và đối soát các key trong toàn scope. Không lùi C thường lệ một cách tùy tiện khiến nhiều writer cạnh tranh mà không có quyền công bố rõ.

### 9.4 Full refresh cũng có điều kiện

Đọc lại toàn nguồn có thể sửa drift nếu nguồn còn đầy đủ và phép biến đổi đúng. Nó không khôi phục dữ liệu đã mất khỏi nguồn/archive, cũng không tự hiểu delete nếu nguồn không cung cấp.

Trước rebuild:

- Chọn snapshot/manifest đủ.
- Xác định trạng thái khởi đầu và marker.
- Ghim schema/reference/code.
- Tạo đích/staging phù hợp.
- Đối soát trước thay kết quả phục vụ.
- Kiểm soát writer incremental cũ sau bàn giao.

Không xóa target phục vụ trước rồi mới phát hiện nguồn không còn dựng lại được.

## 10. Chọn chi phí và lịch chạy phù hợp

### 10.1 Chi phí đọc lặp

Nếu lịch đều có khoảng Δ giữa hai biên U, nguồn có mật độ cursor gần đều và chưa xét pruning/index:

```text
Độ dài scope mỗi run ≈ Δ + L
Hệ số byte/row quét sơ bộ so với phần mới ≈ (Δ + L) / Δ
```

Với run mỗi 60 phút và L=30 phút:

```text
Scope ≈ 90 phút
Hệ số quét ≈ 1.5
```

Nếu tăng L=120 phút, scope khoảng 180 phút và hệ số khoảng 3. Đây chỉ là mô hình đều; chi phí thật phụ thuộc phân bố, index, partition, cache và cách nguồn phục vụ query.

Đừng nhầm L=30 với query luôn chỉ đọc 30 phút. Run sau downtime có thể đọc nhiều giờ hoặc nhiều ngày chưa xử lý.

### 10.2 Cửa sổ rộng nhưng job không theo kịp

Nếu thời gian run dài hơn lịch liên tục, backlog có thể tăng. Cần xem:

- Tốc độ đọc và biến đổi thực tế.
- Chi phí merge trên target.
- Phân bố key và lock.
- Công suất nguồn và tác động tới giao dịch.
- Lịch overlap giữa các run.
- Thời gian còn lại trước retention/archive hết khả dụng.

Một lookback đảm bảo trên giấy có thể không khả thi nếu job không bao giờ hoàn tất phạm vi. Chọn giải pháp như giảm dữ liệu cần đọc, dùng index/change feed, mở rộng tài nguyên hoặc chia scope có điều phối.

### 10.3 Không thu nhỏ cửa sổ khi nguồn đang lỗi chỉ để job xanh

Nếu loader chậm hơn bình thường, giảm L để chạy nhanh có thể làm phần muộn bị bỏ nhiều hơn. Một thay đổi policy cần ghi:

```text
Phạm vi bị ảnh hưởng
L cũ/mới và thời điểm áp dụng
Mức bao phủ chấp nhận
Backfill/đối soát cho phần giảm
Chỉ số và người xử lý
```

Có thể giảm tần suất hoặc xử lý ưu tiên trong sự cố nếu hợp đồng cho phép, nhưng cần công bố mức độ đầy đủ/độ tươi phù hợp.

### 10.4 Nhiều nguồn có L khác nhau

Không cần một lookback duy nhất cho mọi source. Một feed gần realtime và một feed thiết bị ngoại tuyến có phân bố khác nhau.

Có thể cấu hình L theo source/tenant/type, nhưng phải quản lý:
- Đúng profile và timezone.
- C riêng theo scope.
- Phiên bản policy.
- Dữ liệu được chuyển scope hoặc key.
- Phép tổng hợp nhiều nguồn với các frontier khác nhau.

Một tổng hợp hợp nhất chỉ được coi đủ theo bộ frontier của các nguồn tham gia, không chỉ theo nguồn nhanh nhất.

## 11. Bền vững tiến độ và kiểm thử lỗi

### 11.1 State machine của run

Một mô hình khái niệm:

```text
PLANNED
→ INPUT_STAGED
→ VALIDATED
→ TARGET_COMMITTED
→ SCOPE_VERIFIED
→ CURSOR_COMMITTED
```

Các bước có thể nằm trong cùng transaction nếu nền tảng hỗ trợ, hoặc có ledger/giao thức recovery nếu khác miền. Cần biết trạng thái nào đã bền vững khi lỗi xảy ra.

Một audit “job succeeded” không thay reference tới target commit và C thực tế.

### 11.2 Các điểm lỗi cần thử

| Điểm dừng/lỗi | Kỳ vọng |
| --- | --- |
| Trước đọc source | C không đổi |
| Stage xong, trước target | Retry dùng lại manifest hoặc ghi attempt mới rõ |
| Target ghi một phần | Không công bố scope đầy đủ; replay hoàn tất an toàn |
| Target commit, mất phản hồi | Retry không nhân tác động |
| Target xong, trước C | Đọc lại overlap an toàn |
| C đã tiến nhưng target thiếu | Phải bị phát hiện; đây là lỗi giao thức cần sửa |
| Hai run cùng đọc C cũ | Có quyền ghi/commit ngăn run cũ ghi lùi |
| Backfill và incremental đồng thời | Version/fencing và scope giúp không làm mất bản mới |

Nếu kiểm thử chỉ dừng sạch, nó có thể tự lưu C và không chạm cửa sổ lỗi cần học. Dùng failpoint có bằng chứng quanh ranh giới commit.

### 11.3 Idempotency không chỉ là đếm hàng

Một bảng current có đúng một hàng K1 vẫn có thể sai amount nếu version cũ ghi đè version mới. Kiểm tra:
- Key uniqueness.
- Revision/state đúng.
- Same revision conflict.
- Marker delete.
- Các tổng downstream.
- Frontier và run manifest.

Upsert theo key không có version guard có thể làm lùi trạng thái khi replay source cũ. Giao thức sink cần phù hợp cả nguồn đọc chồng lấn lẫn backfill độc lập.

### 11.4 Bộ kiểm tra biên

Các record có cursor:
- Đúng C-L.
- Ngay trước C-L.
- Đúng U.
- Ngay trước U.
- Cùng timestamp ở nhiều key.
- Timestamp tương lai hoặc null.

Kỳ vọng ở biên:
- Đúng lower được nhận nếu nhìn thấy.
- Nhỏ hơn lower bị loại khỏi run thường.
- Đúng upper để run sau xét.
- Precision được giữ nhất quán qua parse/filter/store.

Nếu cursor null, không để record biến mất vì điều kiện SQL trả unknown mà không audit. Có thể cách ly hoặc một đường riêng; không cập nhật C rồi khẳng định mọi input hợp lệ đã có kết quả.

### 11.5 Kiểm tra incremental so với phép tính đầy đủ

Với một snapshot nguồn hữu hạn đã chốt:
1. Chạy lịch incremental có visibility/timing fixture.
2. Tính reference current-state từ toàn bộ dữ liệu nhìn thấy.
3. So từng key/revision/operation/amount.
4. Giải thích phần khác do ngoài L.
5. Chạy backfill rồi so lại.
6. Replay cùng run/backfill để kiểm tra không đổi nghiệp vụ.

Oracle không dùng chính target incremental để suy ra expected. Fixture này cho expected 195 tại snapshot 12:00, không phải 170 vì đó là con số target đang có.

## 12. Quan sát độ đầy đủ và quản lý policy

### 12.1 Các chỉ số cần có

| Chỉ số | Ý nghĩa |
| --- | --- |
| Last successful C và U của run hiện tại | Tiến độ đã xác nhận và mục tiêu |
| Lower/L/policy version | Scope đọc lại thực tế |
| Read/staged/valid/conflict counts | Phần dữ liệu đã qua từng bước |
| Duplicate/stale/applied counts | Chi phí overlap và hành vi merge |
| Visibility/replay-distance distribution | Căn cứ chọn L |
| Outside-window detections | Phần bị bỏ bởi đường thường lệ |
| Key/value reconciliation differences | Drift nghiệp vụ |
| Backfill backlog và tuổi scope cũ nhất | Khả năng sửa drift trước khi mất nguồn |
| Byte/time/cost theo run | Khả năng vận hành |
| Input snapshot và target commit reference | Khả năng giải thích/tái hiện |

Đừng đặt tỷ lệ “outside-window=0” nếu hệ thống chưa có cơ chế quan sát ngoài cửa sổ. Trạng thái đúng có thể là “chưa đo được”.

### 12.2 Cảnh báo có đường xử lý

Ví dụ:

- C quá cũ: kiểm tra run thất bại và retention còn đủ không.
- Dữ liệu mới có cursor trước lower: tạo backfill scope, đánh giá L.
- Conflict cùng revision: xử lý nguồn, không retry vô hạn như lỗi mạng.
- Target key trùng sau merge: kiểm tra predicate match và unique key.
- Aggregate lệch dù current fact đúng: kiểm tra partition bị ảnh hưởng và cách trừ/thay đóng góp.
- Source snapshot không ổn định: chốt lại input hoặc dùng cơ chế thu thay đổi phù hợp.

Một policy có chủ sở hữu phải nói ai chấp nhận phần thiếu, ai bổ sung nguồn và ai công bố kết quả sửa. Không để dữ liệu ngoài L nằm trong một bảng audit không có người xử lý.

### 12.3 Mẫu manifest

```yaml
run:
  id: incremental-example-R2
  policy_version: lookback-v1
  source_scope: example-source
  cursor_field: source_updated_at
  previous_upper_exclusive: 2026-11-12T10:00:00Z
  lower_inclusive: 2026-11-12T09:30:00Z
  upper_exclusive: 2026-11-12T11:00:00Z
  lookback: PT30M
input:
  snapshot_id: source-snapshot-11h00
  schema_version: revisions-v1
target:
  grain: one-row-per-record-key
  merge_rule: greatest-business-revision
  delete_policy: retain-version-marker
verification:
  expected_selected_rows: [D2, D3, D4]
  known_outside_window: [D5]
publication:
  target_commit: "<tham chiếu commit thật sau khi ghi>"
  cursor_commit: "<tham chiếu lưu C sau khi đạt điều kiện>"
```

Manifest thật cần artifact và bằng chứng có thể truy cập. Danh sách D5 ở đây là đáp án biết trước của fixture; production không được tự tuyên bố đã biết mọi phần ngoài L nếu chưa có đối soát độc lập.

## 13. Bài tập

Làm trước khi xem hướng dẫn đáp án.

### Bài 1 — Biên đọc

C trước run là 10:00, L=30 phút, U=11:00, B=08:00.

a. Lower và phạm vi là gì?

b. Record cursor đúng 09:30 được xét không nếu đã nhìn thấy?

c. Record cursor đúng 11:00 được xét không?

d. Vì sao không dùng now()-L làm lower khi job đã dừng nhiều giờ?

### Bài 2 — Trace ba run

Dùng fixture D1–D7.

a. R1/R2/R3 chọn những dòng nào?

b. State và tổng active sau mỗi run là gì?

c. Dòng nào bị thiếu do ngoài L?

d. Source current-state đầy đủ ở 12:00 có tổng bao nhiêu?

### Bài 3 — Chọn L và backfill

a. Replay_distance của D3 và D5 tại R2 là bao nhiêu?

b. L nhỏ nhất bắt D5 trong lịch cụ thể với lower đóng là bao nhiêu?

c. Sau R3, tăng L từ 30 lên 40 có tự bắt lại D5 không?

d. Đề xuất scope backfill để sửa.

### Bài 4 — Event time và source update

a. Vì sao D4 được R2 đọc dù event_at 08:40?

b. Nếu query lọc event_at trong cửa sổ 30 phút mới nhất, chuyện gì có thể xảy ra?

c. Vì sao updated_at không tự là commit order?

d. Tie-breaker primary key giải quyết được phần nào và không giải quyết phần nào?

### Bài 5 — Merge và delete

a. D2 được đọc lại ở R2 có được cộng thêm 60 không?

b. D6 phải được ghi thế nào để stale upsert K2/v1 không làm khóa sống lại?

c. Vì sao không dùng NOT MATCHED BY SOURCE THEN DELETE trên toàn target với batch cửa sổ?

d. Nếu nguồn xóa vật lý không có dấu, lookback rộng hơn có đủ không?

### Bài 6 — Source scope và target pruning

Một candidate có updated_at hôm nay nhưng event_at tháng trước. Target MERGE chỉ match các hàng có event_at trong bảy ngày gần nhất.

a. Candidate có thể đã được đọc đúng mà vẫn ghi sai không?

b. Hệ quả có thể là gì?

c. Nếu muốn overwrite partition ngày của candidate, batch thay đổi có đủ dữ liệu không?

d. Nêu một cách giới hạn scope an toàn hơn.

### Bài 7 — Thẩm định thiết kế

Nhóm đề xuất:

```text
- Đầu run lưu C=now() để đánh dấu đã chạy.
- Lower luôn là now()-30 phút.
- Append toàn bộ phần đọc lại.
- Chỉ xem số row mới trong query để đo phần ngoài lookback.
- Mỗi ngày giữ target tối đa bảy event partitions khi merge.
- Nếu run xanh thì tuyên bố dữ liệu đồng bộ đầy đủ.
```

Chỉ ra vấn đề và viết một quy trình thay thế có thể đối soát, retry và backfill.

## 14. Hướng dẫn đáp án

### Bài 1

a. Lower=09:30; scope [09:30,11:00).

b. Có, lower đóng.

c. Không; upper mở, run sau xét theo điều kiện/visibility.

d. Nó có thể bỏ đoạn chưa xử lý dài hơn L. Dùng C của run thành công trước để bao phủ phần chưa xử lý cộng overlap.

### Bài 2

a. R1: D1,D2. R2: D2,D3,D4. R3: D6,D7.

b. R1 K1=100,K2=60, tổng160. R2 K1=120,K2=60,K3=40, tổng220. R3 K1=120,K3=40,K5=10 active, K2 marker deleted v2, tổng170.

c. D5 K4/v1=25.

d. 195: K1=120,K3=40,K4=25,K5=10; K2 đã xóa.

### Bài 3

a. D3: 15 phút; D5: 40 phút.

b. 40 phút trong lịch và dữ kiện cụ thể. Không suy ra một bảo đảm tổng quát cho mọi lịch/visibility từ kết quả này.

c. Không. Tại C=12:00, lower của L40 là 11:20, vẫn sau cursor09:20 của D5.

d. Dùng snapshot đủ tại 12:00 để backfill K4 hoặc khoảng cursor bao phủ D5, merge versioned/idempotent rồi đối soát. Ghi manifest riêng và không phá C thường lệ tùy ý.

### Bài 4

a. Trục đọc là cursor10:15, nằm trong R2; event time dùng cho phân tích chứ không phải filter này.

b. Có thể bỏ correction của sự kiện cũ; lookback event time không bao phủ mọi thay đổi mới.

c. Timestamp có thể được gán trước commit, backdate, trùng hoặc clock skew. Visibility cần được xét riêng.

d. Timestamp+key có thể hỗ trợ paging không bỏ các tie trong một snapshot ổn định. Nó không làm giao dịch chưa hiển thị có timestamp cũ trở thành đã được đọc.

### Bài 5

a. Không. Cùng key/revision/content là duplicate. Upsert amount là thay thế, không phải cộng thêm.

b. Giữ K2 revision2/deleted ở state kiểm soát; active view loại nó. Không dọn marker khi còn đường phát lại v1 mà chưa có bảo vệ tương đương.

c. Source batch không phải ảnh đầy đủ mọi target key. Không có trong cửa sổ không có nghĩa đã bị xóa ở nguồn.

d. Không. Cần CDC/soft delete/dấu xóa hoặc đối soát ảnh đầy đủ phù hợp.

### Bài 6

a. Có.

b. Target cũ bị loại khỏi điều kiện match khiến candidate bị insert trùng, lỗi unique, hoặc tồn tại hai bản/partition.

c. Không mặc định. Batch chỉ có thay đổi; overwrite cả ngày có thể xóa những fact không đổi chưa được đọc trong batch.

d. Tra theo key với phạm vi/index phù hợp, xác định affected keys/partitions cả trước/sau, hoặc đọc lại scope đầy đủ trước replace partition. Mọi predicate tối ưu phải được chứng minh không loại target cần match.

### Bài 7

Các vấn đề:

- Lưu C đầu run có thể bỏ dữ liệu khi ghi đích thất bại.
- now()-L có thể làm mất khoảng chưa xử lý sau downtime.
- Append overlap tạo bản trùng/tác động trùng.
- Query đã lọc không nhìn thấy phần nó loại; số liệu outside-window bị thiếu căn cứ.
- Target pruning theo event date không tự khớp correction theo updated_at.
- Job xanh không chứng minh nguồn đầy đủ hay merge đúng.

Quy trình thay thế chốt C/L/U/snapshot, stage và kiểm tra key/revision/conflict, merge idempotent, đối soát rồi lưu C. Bổ sung telemetry/đối soát độc lập để phát hiện phần ngoài L, backfill có manifest và công bố mức độ đầy đủ theo lateness contract. Kiểm tra cả grain, nội dung, marker và frontier.
