# Tách thời gian nghiệp vụ, thời gian tải và thời gian điều phối

Một sự kiện xảy ra hôm qua có thể chỉ được tải hôm nay. Một lần chạy mang nhãn khoảng dữ liệu hôm qua có thể bắt đầu muộn, thử lại vào ngày khác hoặc đọc một change log chứa dữ liệu thuộc nhiều ngày nghiệp vụ. Nếu dùng cùng một cột thời gian cho các vai trò đó, pipeline có thể bỏ dữ liệu, ghi sai partition hoặc báo độ mới không đúng.

Thiết kế tải tăng dần cần tách ít nhất ba miền: thời gian mà dữ liệu có ý nghĩa trong nghiệp vụ, thời gian dữ liệu đi qua các ranh giới tải và thời gian của công việc điều phối. Các miền có thể liên quan, nhưng không tự thay thế nhau.

Bài học sử dụng một log có vị trí ổn định và các lần chạy hữu hạn để làm rõ mối quan hệ này. Bảng thời gian và SQL là ví dụ học tập, không phải các số đo được thu từ một môi trường thật.

## 1. Đặt câu hỏi trước khi đặt tên timestamp

Một cột mang tên `date` hoặc `timestamp` không đủ để người dùng biết nên dùng nó cho bộ lọc, phân nhóm hay đo latency. Hợp đồng của trường thời gian cần trả lời:

```text
Sự kiện nào làm timestamp được ghi?
Thành phần nào ghi, dựa vào đồng hồ nào?
Timezone, đơn vị và độ chính xác là gì?
Giá trị có giữ nguyên khi retry/replay không?
Nếu dữ liệu được sửa, timestamp nào thay đổi?
Trường này được dùng cho quyết định nào?
```

Một timestamp cũng có thể thiếu hoặc sai do nguồn. Không tự thay bằng thời gian chạy job rồi coi hai giá trị có cùng ngữ nghĩa.

### 1.1. Ba miền và các ranh giới bên trong

| Miền | Ví dụ trường | Ý nghĩa |
|---|---|---|
| Nghiệp vụ | `occurred_at`, `effective_from` | Khi sự kiện xảy ra hoặc trạng thái bắt đầu có hiệu lực theo hợp đồng nguồn |
| Tải và công bố | `first_landed_at`, `sink_committed_at`, `published_at` | Khi dữ liệu được lưu ở các ranh giới của nền tảng |
| Điều phối | `scheduled_for`, `run_started_at`, `run_finished_at`, logical interval | Khi công việc được định danh, dự kiến và thực thi |

Trong miền tải, “đã lấy từ nguồn”, “đã ghi raw”, “đã commit fact” và “đã công bố mart” là các mốc khác nhau. Không gộp chúng thành một `loaded_at` rồi dùng cho mọi SLA.

Bài còn có `source_committed_at` và vị trí change log. Chúng mô tả nguồn đã ghi và cung cấp thay đổi ở đâu, không tự bằng thời điểm nghiệp vụ hoặc thời điểm nền tảng phân tích tải được dữ liệu.

### 1.2. Ngày nghiệp vụ có thể khác ngày chạy

Một thanh toán xảy ra 2026-05-01 nhưng được công bố ngày 2026-05-02 vẫn có thể phải nằm ở nhóm nghiệp vụ ngày 01-05. Ngày tải giúp tìm bản ghi mới nhận, còn ngày nghiệp vụ giúp trả lời câu hỏi khi nào hoạt động xảy ra.

Nếu metric muốn hỏi “nền tảng nhận bao nhiêu sự kiện hôm nay”, nó có thể nhóm theo ngày tải. Đó là một metric khác, cần tên và định nghĩa khác với “có bao nhiêu sự kiện xảy ra hôm nay”.

### 1.3. Nhãn công việc không sửa được timestamp dữ liệu

Một run có logical interval từ 21:00 tới 00:00 không có nghĩa mọi sự kiện nó đọc đều xảy ra trong khoảng đó. Điều này phụ thuộc cách trích xuất được thiết kế.

Có pipeline chủ đích đọc nguồn theo chính interval nghiệp vụ. Pipeline khác chỉ dùng interval để điều phối nhịp chạy, còn dữ liệu được chọn theo change cursor. Cả hai có thể dùng được, nhưng phải ghi rõ hợp đồng và cách xử lý dữ liệu muộn.

Không lấy nhãn ngày của scheduler gán vào `occurred_at` hoặc partition nghiệp vụ cho mọi hàng mà chưa có quy tắc nguồn cho phép.

## 2. Thời gian nghiệp vụ: sự kiện xảy ra và trạng thái có hiệu lực

### 2.1. Thời điểm xảy ra

`occurred_at` có thể là thời điểm một hành động nghiệp vụ xảy ra theo ứng dụng có thẩm quyền. Nó không nhất thiết là lúc hàng được commit vào database nếu ứng dụng gửi chậm, nhập dữ liệu sau hoặc nhận sự kiện từ thiết bị.

Timestamp nguồn phải có ngữ nghĩa cụ thể. Tên `created_at` có thể chỉ lúc tạo bản ghi kỹ thuật chứ không phải thời điểm nghiệp vụ phát sinh. Cần xác nhận thay vì suy từ tên cột.

### 2.2. Thời điểm có hiệu lực

Một trạng thái có thể được quyết định hôm nay nhưng có hiệu lực từ tháng trước hoặc tháng sau. `effective_from` phục vụ câu hỏi trạng thái nào áp dụng tại một mốc, không tự là cursor để tìm những bản sửa mới nhận.

Lọc tăng dần chỉ theo effective time lớn nhất đã xử lý có thể bỏ bản sửa hồi tố giữ cùng mốc hiệu lực cũ. Nếu cần lịch sử, phải có mô hình version và khoảng hiệu lực phù hợp.

Bộ dữ liệu chính của bài chỉ có sự kiện có `occurred_at`, không có bản sửa hiệu lực. Không tự thêm `effective_from` rồi dùng nó như một giá trị đo được của fixture.

### 2.3. Múi giờ nghiệp vụ là một phần định nghĩa metric

Ngày UTC và ngày địa phương có thể khác nhau cho cùng một thời điểm. Nếu báo cáo theo ngày của cửa hàng, phải xác định timezone và lịch cửa hàng; nếu theo UTC, ghi rõ UTC.

Khi lịch địa phương có thay đổi độ lệch giờ, một ngày không nhất thiết có đúng 24 giờ đồng hồ. Nên tính ranh giới theo timezone/lịch được công bố thay vì mặc định mọi khoảng ngày là cộng 24 giờ vào timestamp UTC.

Bài dùng toàn bộ timestamp UTC để tập trung vào việc phân vai. Không dùng timezone mặc định của máy chạy hoặc ngày hiện tại của người đọc để diễn giải các bảng.

## 3. Thời gian tải cần gắn với nơi quan sát

### 3.1. Lần đầu dữ liệu được giữ bền vững

`first_landed_at` trong bài là lúc nền tảng ghi lần đầu một sự kiện vào vùng raw bền vững. Nó không tự bằng thời điểm client bắt đầu request hoặc lúc một hàng vào buffer RAM.

Nếu cần lịch sử tiếp nhận, giữ mốc lần đầu và log từng lần giao riêng. Retry/replay có thể có `attempt_received_at` mới, nhưng không nên ghi đè mốc tiếp nhận gốc mà báo cáo đang dựa vào.

Nếu raw lịch sử không có mốc gốc, ghi rõ không biết. Không gán thời điểm replay thành lần nhận đầu rồi dùng nó để suy độ trễ vận hành trước đây.

### 3.2. Commit đích và công bố cho người dùng

`sink_committed_at` ghi lúc kết quả ở một đích xác định đã bền vững theo hợp đồng. Bảng mart có thể còn chờ kiểm tra và công bố bằng snapshot/view sau đó.

`published_at` là lúc một bản kết quả cụ thể được cho phép dùng qua giao diện phục vụ của bài. Cần định nghĩa ranh giới quan sát thực tế; việc job báo thành công không tự chứng minh một cache/dashboard bên ngoài đã refresh.

Timestamp ghi trước commit trong một transaction chưa chắc là thời điểm commit thật. Khi hiện thực, phải xác định cách thu mốc và độ chính xác; không đặt tên một thời gian “dự kiến commit” thành “đã commit” nếu chưa có bằng chứng.

### 3.3. Thời gian tải không tự là thứ tự nguồn an toàn

Hai hàng có thể cùng timestamp tải; một giao dịch có thể nhìn thấy muộn; clock giữa worker có thể lệch. Chọn `MAX(first_landed_at)` làm watermark nguồn đòi hỏi các bảo đảm riêng, không tự an toàn vì do hệ thống nội bộ ghi.

Một log có cursor/sequence và mốc prefix ổn định có thể làm nguồn tiến độ, còn các timestamp phục vụ đo độ trễ và tìm phạm vi nghiệp vụ bị ảnh hưởng. Không bắt buộc mọi quyết định phải dùng một timestamp.

## 4. Thời gian điều phối: kế hoạch khác thực tế

### 4.1. Logical interval và thời điểm thực thi

Một scheduler có thể gắn run với một logical interval, chẳng hạn `[21:00,00:00)`. Đây là danh tính/phạm vi logic theo cách cấu hình workflow, không nhất thiết là thời gian máy đã chạy.

Cần tách:

```text
interval_start, interval_end
scheduled_for
run_started_at
run_finished_at
attempt_started_at, attempt_finished_at nếu cần
```

Tên trường trong mỗi orchestrator có thể khác. Khi hiện thực phải đọc đúng ngữ nghĩa của công cụ đang dùng, không suy từ một tên như execution date rằng đó là ngày dữ liệu nghiệp vụ.

### 4.2. Retry, rerun và backfill

Retry có thể giữ cùng ý định công việc/logical interval nhưng bắt đầu lúc khác. Rerun để sửa logic có thể có cùng khoảng ngày nhưng khác input hoặc reference version. Backfill có thể được thực thi hôm nay cho một khoảng nghiệp vụ nhiều tháng trước.

Mỗi trường hợp cần run/attempt identity và manifest để biết dữ liệu nào thật sự được xử lý. Không dùng `current_date` để thay khoảng nghiệp vụ cần backfill chỉ vì mã đang chạy hôm nay.

Nếu lặp cùng công việc, giữ biên và phụ thuộc đã chốt. Nếu chủ đích tính lại theo dữ liệu mới nhất, ghi rõ đó là một phép tính mới và có giao thức thay kết quả phù hợp.

## 5. Bộ dữ liệu thực hành

Nguồn `checkout` có một change log bất biến với vị trí `source_seq`. Bài cho bảo đảm nguồn xác nhận prefix hoàn tất khi chốt end position; không có seq thấp hơn end xuất hiện muộn sau đó. Bảo đảm này không được suy ra cho mọi cột tự tăng trong một database thật.

Có ba sự kiện logic E1, E2, E3, không trùng ID và không có điều chỉnh/xóa trong fixture. Amount cùng một đơn vị học tập, không chỉ định loại tiền. Tất cả thời gian sau là **UTC năm 2026**.

### 5.1. Thời điểm của dữ liệu

| Event | Amount | Occurred at | Source seq | Source committed at | First landed at | Fact sink committed at |
|---|---:|---|---:|---|---|---|
| E1 | 100 | 05-01 23:50 | 500 | 05-02 00:12 | 05-02 00:22 | 05-02 00:26 |
| E2 | 60 | 05-02 00:05 | 501 | 05-02 00:15 | 05-02 00:23 | 05-02 00:27 |
| E3 | 40 | 05-01 22:00 | 502 | 05-02 03:15 | 05-02 03:21 | 05-02 03:26 |

Định dạng ngắn `05-01` nghĩa là 2026-05-01, `05-02` là 2026-05-02. Khi lưu/nạp, dùng định dạng đầy đủ không nhập nhằng và timezone rõ.

E3 xảy ra trước E1 nhưng được nguồn commit sau E2. Source sequence xác định thứ tự log của fixture, không thay thứ tự occurred time.

### 5.2. Hai lần chạy được điều phối

Workflow chạy theo nhịp ba giờ. Trong thiết kế bài, logical interval chỉ mô tả lịch chạy; trích xuất dùng source cursor, không lọc occurred time theo interval.

| Run | Logical interval UTC | Scheduled for | Started at | Finished at | Biên đọc chốt | Mart published at |
|---|---|---|---|---|---|---|
| R1 | [05-01 21:00, 05-02 00:00) | 05-02 00:10 | 05-02 00:20 | 05-02 00:30 | [500,502) | 05-02 00:30 |
| R2 | [05-02 00:00, 05-02 03:00) | 05-02 03:10 | 05-02 03:20 | 05-02 03:30 | [502,503) | 05-02 03:30 |

R1 bắt đầu với committed next seq 500, chốt end 502 lúc bắt đầu và đọc E1/E2. R2 bắt đầu từ mốc 502 đã được R1 xác nhận, chốt end 503 và đọc E3.

Bài giả định mart được công bố đúng lúc run kết thúc theo bảng, sau khi kiểm tra và ghi đích thành công. Đây là dữ kiện của fixture, không phải quy tắc mọi workflow đều có `published_at = run_finished_at`.

### 5.3. Đề thực hành

Trước khi xem đối chiếu, hãy xác định:

1. Ngày nghiệp vụ và ngày tải đầu của từng sự kiện.
2. Vì sao E2 thuộc R1 dù nằm ngoài logical interval của R1 theo occurred time.
3. Vì sao E3 thuộc R2 nhưng làm thay đổi nhóm ngày nghiệp vụ của R1.
4. Metric count/amount theo ngày xảy ra và theo ngày tải đầu.
5. Độ trễ từng đoạn và độ trễ tới mart đã công bố.

Sau đó thiết kế cách lưu timestamp/run metadata để retry hoặc backfill không làm đổi ngày nghiệp vụ và không xóa lịch sử tiếp nhận gốc.
## 6. Dùng từng miền thời gian vào đúng quyết định

| Quyết định | Dữ kiện chủ yếu trong fixture | Không nên tự thay bằng |
|---|---|---|
| Thay đổi nguồn nào cần đọc tiếp? | Source sequence và prefix/end đã chốt | Ngày xảy ra sự kiện hoặc giờ scheduler chạy |
| Fact thuộc ngày nghiệp vụ nào? | Occurred time, quy tắc ngày UTC | Ngày tải đầu hoặc logical interval của run |
| Những fact nào mới được nhận? | First landed time và danh tính sự kiện | Ngày nghiệp vụ lớn nhất đã có |
| Run nào đã đọc/ghi dữ liệu? | Run ID, attempt ID, manifest | Chỉ một timestamp nằm trong payload |
| Đầu ra nào người dùng đã được thấy? | Published snapshot và published time | Thời điểm fetch hoặc giờ bắt đầu run |
| Vì sao kết quả chậm? | Các mốc theo từng ranh giới | Một số chênh lệch gộp không có định nghĩa |

Một timestamp có thể hữu ích cho nhiều phép đo, nhưng chỉ khi ngữ nghĩa từng phép được giữ đúng. Không cần ép bảng có đúng một trường `business_date` và một trường `load_date` rồi bỏ mọi mốc cần để giải thích quá trình.

### 6.1. Trích xuất R1 và R2 bằng cursor nguồn

SQL minh họa cho log đã có bảo đảm của fixture:

```sql
SELECT
    source_seq,
    event_id,
    occurred_at,
    source_committed_at,
    amount
FROM source_change_log
WHERE source_seq >= :committed_next_seq
  AND source_seq < :fixed_end_next_seq
ORDER BY source_seq;
```

R1 dùng 500 và 502; R2 dùng 502 và 503. Biên dưới bao gồm, biên trên loại trừ.

Không thêm điều kiện occurred time nằm trong logical interval của run vào truy vấn này. Điều kiện đó không thuộc hợp đồng trích xuất và sẽ loại những sự kiện phải được nhận.

Nếu nguồn thực chỉ có updated timestamp, cần một thiết kế riêng cho tie, commit muộn, snapshot nhất quán, xóa và phạm vi lookback. Không đổi query sang `updated_at > run_finished_at_cũ` rồi coi như cùng bảo đảm của source sequence.

### 6.2. E2 không cần bị chuyển sang R2 cho khớp nhãn lịch

R1 bắt đầu lúc 00:20 và nguồn đã có E2 ở seq 501. Với end chốt 502, E2 thuộc phạm vi đọc R1, dù occurred time 00:05 lớn hơn interval end 00:00 của run.

Điều này hợp lệ vì thiết kế dùng interval để điều phối nhịp, không để giới hạn thời gian nghiệp vụ của payload. Giữ E2 và gán ngày nghiệp vụ 2026-05-02, thay vì ép nó về ngày 01-05 để khớp run.

Nếu một workflow khác cam kết output đúng một khoảng event time, nó có thể chủ đích lọc hoặc phân phối dữ liệu theo khoảng đó. Nhưng vẫn cần nơi giữ E2 và cơ chế bảo vệ dữ liệu không thuộc khoảng hiện tại; không được loại mất rồi tiến cursor qua nó mà không chuyển trách nhiệm theo hợp đồng.

### 6.3. E3 làm thay đổi một nhóm quá khứ

E3 mới xuất hiện trong log sau R1, nhưng occurred time là 22:00 ngày 01-05. R2 cần tiếp nhận E3 và làm mới nhóm nghiệp vụ ngày 01-05.

Nếu R2 chỉ ghi lại ngày 02-05 theo ngày run hoặc chỉ làm mới interval `[00:00,03:00)`, phần 40 của E3 có thể không đi vào nhóm đúng.

Ngày nghiệp vụ lớn nhất hiện có sau R1 là 02-05. Đọc incremental theo điều kiện `occurred_at > max(occurred_at đã có)` cũng bỏ E3 vì event time của nó nhỏ hơn cả E1/E2. Dữ liệu mới nhận và thời điểm nghiệp vụ mới nhất là hai khái niệm khác nhau.

## 7. Thiết kế cột dữ liệu và bảng điều khiển

### 7.1. Fact chuẩn giữ ngữ nghĩa dữ liệu

Một fact có thể lưu:

```text
source, event_id
occurred_at
occurred_day_utc
amount, amount_unit
source_seq và source_committed_at
first_landed_at
raw_record_reference
```

`occurred_day_utc` được suy từ occurred_at theo quy tắc UTC tường minh. Khi đổi thành ngày địa phương, dùng tên và timezone tương ứng, không giữ hậu tố UTC cho một phép tính khác.

Chỉ một Event ID trong namespace của fixture được tính một lần. Nếu nhận lại, ghi delivery/attempt lineage riêng thay vì thêm một fact nghiệp vụ mới hoặc thay event time.

Source sequence là metadata nguồn, không phải ngày nghiệp vụ. Nếu nguồn phân vùng, cần thêm partition vào địa chỉ và lưu tiến độ theo từng partition; không dùng max offset giữa các miền thứ tự.

### 7.2. Lịch sử attempt và công bố ở các bảng liên kết

Có thể dùng những bảng logic riêng:

```text
run_manifest:
    work/run identity, logical interval, fixed source boundaries
    input/reference/logic versions

run_attempt:
    attempt identity, scheduled/start/finish, kết quả/lỗi

delivery_or_load_audit:
    event identity, raw/source reference
    attempt received/committed markers theo ranh giới cụ thể

publication:
    snapshot identity, input coverage, quality status, published_at
```

Không bắt buộc mọi trường xuất hiện trên từng hàng mart. Một tham chiếu lineage bền vững có thể cung cấp chi tiết mà không làm bảng phục vụ đầy metadata kỹ thuật.

Một publication có thể liên quan nhiều run hoặc một run tạo nhiều bảng công bố. Quan hệ cần được ghi rõ; không mặc định mỗi event luôn chỉ có một run ID vĩnh viễn.

### 7.3. Giữ mốc lần đầu trong retry và replay

Nếu E1 được replay ngày 2026-05-03, occurred_at vẫn 2026-05-01 23:50 UTC. First landed time gốc vẫn là 2026-05-02 00:22 UTC nếu mục đích là giữ lịch sử nhận đầu của nền tảng.

Lần replay có attempt timestamps mới và có thể ghi vào staging mới. Nếu công bố lại kết quả, publication mới có published_at của lần mới. Không ghi đè mọi mốc thành thời gian replay rồi báo rằng E1 xảy ra hoặc lần đầu được nhận ngày 03-05.

Nếu một hệ đích cần `last_materialized_at` cho lần ghi gần nhất, giữ trường đó với tên rõ. Nó không thay `first_landed_at` và không tự làm tất cả dữ kiện nguồn của hàng trở nên mới tại thời điểm đó.

### 7.4. Mốc thời gian không thay danh tính và version

Một bản gửi lại có timestamp nhận mới nhưng vẫn cùng sự kiện. Một bản sửa hồi tố có time hiệu lực cũ nhưng version mới. Cần key/version có thẩm quyền để phân biệt, không chỉ so các timestamp của pipeline.

Nếu nhiều writer cùng cập nhật một state, dùng điều kiện version/quyền ghi và giao thức nhất quán phù hợp. “Có loaded_at lớn hơn” không tự cho phép một bản cũ ghi đè bản mới.

## 8. Tự đối chiếu ngày nghiệp vụ và ngày tải

### 8.1. Phân loại từng sự kiện

| Event | Ngày xảy ra UTC | Ngày first landed UTC | Run tiếp nhận | Logical interval của run chứa occurred time không? |
|---|---|---|---|---|
| E1 | 2026-05-01 | 2026-05-02 | R1 | Có |
| E2 | 2026-05-02 | 2026-05-02 | R1 | Không, xảy ra sau interval end |
| E3 | 2026-05-01 | 2026-05-02 | R2 | Không, xảy ra trước interval start |

Không khớp interval không có nghĩa dữ liệu sai. Nó phản ánh thiết kế cursor trích xuất và độ trễ từ nghiệp vụ tới log.

### 8.2. Metric theo ngày xảy ra sau R1

Sau khi mart R1 được công bố lúc 2026-05-02 00:30 UTC:

| Ngày nghiệp vụ UTC | Sự kiện đã có | Count | Amount sum |
|---|---|---:|---:|
| 2026-05-01 | E1 | 1 | 100 |
| 2026-05-02 | E2 | 1 | 60 |

Kết quả ngày 01-05 chưa bao gồm E3 vì nguồn chưa cung cấp nó trong prefix R1. Không dùng việc R1 hoàn tất để cam kết ngày 01-05 tuyệt đối không còn được bổ sung.

Nếu sản phẩm muốn đánh dấu hoàn tất theo một chính sách thời gian hoặc nguồn, cần chính sách riêng cùng đường xử lý sau hạn. Logical interval đóng không tự là dấu hoàn tất dữ liệu nghiệp vụ.

### 8.3. Metric sau R2

R2 thêm E3, cập nhật ngày 01-05 và công bố lúc 03:30 UTC:

| Ngày nghiệp vụ UTC | Sự kiện | Count | Amount sum |
|---|---|---:|---:|
| 2026-05-01 | E1, E3 | 2 | 140 |
| 2026-05-02 | E2 | 1 | 60 |

Ngày tải đầu 02-05 có cả E1/E2/E3, nên metric theo ngày tải có count 3 và sum 200. Không có fact nào có first landed date 01-05 trong dữ kiện này.

Hai cách nhóm đều tính cùng tập sự kiện sau R2 và có tổng toàn tập 200, nhưng phân bổ theo ngày khác nhau. Một tổng toàn kỳ bằng nhau không chứng minh partition/ngày nghiệp vụ được gán đúng.

### 8.4. SQL nhóm với trường ngày đã chuẩn hóa

```sql
SELECT
    occurred_day_utc,
    COUNT(*) AS event_count,
    SUM(amount) AS amount_sum
FROM canonical_events
GROUP BY occurred_day_utc;
```

```sql
SELECT
    first_landed_day_utc,
    COUNT(*) AS first_received_event_count,
    SUM(amount) AS first_received_amount
FROM canonical_events
GROUP BY first_landed_day_utc;
```

Các cột ngày được tính tường minh từ timestamp UTC trong bước chuẩn hóa. Không dùng một phép CAST phụ thuộc session timezone mà chưa xác định cách engine diễn giải timestamp.

Tên metric giữ rõ “xảy ra” và “được nhận lần đầu”. Nếu muốn đếm tất cả lần giao/attempt, phải dùng bảng delivery audit với grain và mẫu số khác, không lấy nó thay bảng sự kiện logic.

## 9. Partition lưu trữ và phạm vi cập nhật

Raw có thể được tổ chức theo ngày tiếp nhận để thuận tiện quản lý ingestion. Bảng fact/mart có thể tổ chức theo ngày nghiệp vụ để phục vụ truy vấn. Hai cách bố trí không bắt buộc giống nhau.

Với R2, raw mới nằm trong ngày tải 02-05, còn mart cần sửa ngày nghiệp vụ 01-05. Dùng partition raw vừa tới làm danh sách partition mart phải ghi mà không xét payload sẽ gây sai.

Một quy trình có thể:

1. Đọc đúng biên source cursor vào raw/staging.
2. Chuẩn hóa timestamp và danh tính, xác định ngày nghiệp vụ bị ảnh hưởng từ các fact mới/sửa.
3. Cập nhật tập sự kiện/state chuẩn theo hợp đồng.
4. Tính lại hoặc điều chỉnh đúng nhóm nghiệp vụ, đọc đủ đóng góp cũ cần giữ.
5. Kiểm chứng candidate rồi công bố cùng mốc đầu vào và publication time.

Nếu sửa một fact làm đổi ngày nghiệp vụ từ D1 sang D2, phạm vi phải gồm cả ngày cũ và mới. Nếu xóa fact, cần biết ngày cũ để loại đóng góp; một timestamp tải mới không cung cấp thay dữ kiện đó.

Candidate thay ngày 01-05 sau R2 phải có E1 và E3. Chỉ aggregate batch R2 thành 40 rồi ghi đè cả ngày sẽ làm mất 100 của E1. Ngược lại, cộng toàn bộ candidate đã có vào tổng cũ sẽ tính chồng. Chọn giao thức snapshot thay thế đầy đủ hoặc delta có định danh và bảo vệ retry tương ứng.
## 10. Đo độ trễ theo ranh giới cụ thể

### 10.1. Phân rã tới fact sink

Bài giả định các timestamp trong fixture có thể so sánh trên cùng thang UTC. Đơn vị bảng dưới là phút:

```text
Trước source commit = source_committed_at - occurred_at
Tới raw = first_landed_at - source_committed_at
Raw tới fact = sink_committed_at - first_landed_at
Tổng tới fact = sink_committed_at - occurred_at
```

| Event | Nghiệp vụ tới source commit | Source commit tới raw | Raw tới fact commit | Tổng tới fact commit |
|---|---:|---:|---:|---:|
| E1 | 22 | 10 | 4 | 36 |
| E2 | 10 | 8 | 4 | 22 |
| E3 | 315 | 6 | 5 | 326 |

E3 có chênh lệch 5 giờ 15 phút trước source commit. Chỉ nhìn số này chưa chứng minh do thành phần nào gây ra: có thể nghiệp vụ được ghi nhận sau, ứng dụng giữ lại hoặc timestamp có ngữ nghĩa cần kiểm tra. Dữ kiện cho khoảng chênh lệch, không cung cấp toàn bộ bằng chứng nguyên nhân.

Độ trễ raw tới fact cũng không tự bằng thời gian CPU thực thi. Nó có thể gồm chờ queue, lookup, batch, network và commit sink. Muốn tách các phần đó, cần thêm mốc quan sát đúng chỗ.

### 10.2. Độ trễ tới lần công bố đầu của sự kiện

Trong fixture, E1/E2 lần đầu được thấy qua mart R1 lúc 00:30, E3 qua mart R2 lúc 03:30. Đây là ranh giới công bố đã định nghĩa của bài, chưa bao gồm cache/dashboard bên ngoài.

| Event | Fact commit tới lần công bố đầu | Occurred tới lần công bố đầu |
|---|---:|---:|
| E1 | 4 phút | 40 phút |
| E2 | 3 phút | 25 phút |
| E3 | 4 phút | 330 phút, tức 5 giờ 30 phút |

Một run hoàn tất trong 10 phút vẫn có thể công bố một sự kiện đã xảy ra 5 giờ 30 phút trước. Runtime của job và end-to-end latency của dữ liệu có mẫu số/ràng buộc khác nhau.

Sau R2, bản metric ngày 01-05 có publication time mới. Điều đó không làm E1 lần đầu xuất hiện lúc 03:30; E1 đã được công bố trong R1. Cần phân biệt `result_published_at` của một phiên bản metric với `first_event_visible_at` nếu hệ thống muốn theo dõi lần đầu sự kiện đi vào phục vụ.

### 10.3. Không lấy trị tuyệt đối của độ trễ âm

Trong môi trường thật, chênh lệch âm có thể do clock lệch, timezone sai, nhầm giây/mili giây hoặc chọn trường không cùng ngữ nghĩa. Không dùng ABS hoặc clamp về 0 rồi bỏ mất tín hiệu bất thường.

Cần kiểm tra timezone/đơn vị, nguồn cấp timestamp và ranh giới quan sát. Timestamp dự kiến có hiệu lực trong tương lai cũng không nên được dùng như occurred time để tính một metric latency rồi kết luận đó là đồng hồ sai.

Nếu hai mốc do hai đồng hồ khác nhau cấp, mức tin cậy của phép đo phụ thuộc đồng bộ và độ chính xác của chúng. Không báo nhiều chữ số thập phân như thể độ chính xác đo tốt hơn dữ kiện thực tế.

## 11. Đo thời gian điều phối riêng với độ trễ dữ liệu

### 11.1. Chờ lịch và runtime trong fixture

Với R1:

```text
Chờ sau lịch dự kiến:
    00:20 - 00:10 = 10 phút

Thời gian thực thi của run:
    00:30 - 00:20 = 10 phút

Từ logical interval end tới lúc bắt đầu:
    00:20 - 00:00 = 20 phút
```

R2 có các khoảng tương ứng cũng là 10, 10 và 20 phút. Đây là các phép đo khác nhau, không nên cùng đặt tên `delay`.

Hai mươi phút từ interval end gồm cả độ lệch lịch dự kiến 10 phút và 10 phút bắt đầu muộn. Nếu cảnh báo cần biết scheduler đang chậm hơn kế hoạch bao lâu, dùng `run_started_at - scheduled_for`, không tự lấy logical interval end.

### 11.2. Một run có thể có nhiều attempt

Một attempt bị lỗi rồi attempt sau thành công có thể làm run kéo dài. Cần định nghĩa runtime là thời gian của attempt thành công, tổng thời gian các attempt hay thời gian từ attempt đầu tới hoàn tất run.

Các metric đó giúp điều tra các vấn đề khác nhau. Thời gian chờ retry không phải CPU runtime; thời gian run không tự phản ánh tuổi dữ liệu trong input.

Nếu cùng R1 được thử lại ngày 03-05 với cùng manifest, interval logic vẫn như trước và attempt start mới thuộc ngày 03-05. Không đổi interval thành ngày attempt chỉ để chúng khớp nhau trong log.

### 11.3. Hoàn thành run không tự đồng nghĩa ngày nghiệp vụ đầy đủ

R1 đã hoàn tất phạm vi source `[500,502)` đúng kế hoạch. E3 được nguồn commit sau đó nên chưa nằm trong phạm vi R1. Không có mâu thuẫn giữa “R1 hoàn thành” và “ngày 01-05 còn được bổ sung”.

Nếu sản phẩm cần chốt ngày sau một hạn, cần một chính sách riêng: độ trễ nguồn được chấp nhận, dấu hoàn tất theo nguồn, đường đối soát sau hạn và cách công bố bản sửa. Scheduler chỉ tạo run theo lịch không cung cấp bằng chứng nghiệp vụ đã hết thay đổi.

## 12. Chọn và đặt tên watermark đúng trách nhiệm

### 12.1. Các mốc có thể cùng tồn tại

Một pipeline có thể có:

```text
source_next_seq:
    phần nguồn đã chuyển trách nhiệm theo hợp đồng extract

raw_persisted_boundary:
    phần đầu vào đã được lưu raw bền vững

state_applied_boundary:
    phần input đã áp dụng vào state chuẩn

published_input_coverage:
    phần đầu vào của snapshot phục vụ đã được công bố

operator_event_time_watermark:
    tiến độ event time tại một operator, nếu có
```

Tên cụ thể tùy hệ thống. Điều cần tránh là một biến `last_time` được hiểu lần lượt là giờ chạy, timestamp dữ liệu mới nhất và mốc hoàn tất toàn tuyến.

Fixture dùng source cursor 500/502/503 để chọn phạm vi. Nó không cung cấp watermark event time của một engine streaming, nên không suy ra cửa sổ nào đã được dọn hoặc dữ liệu muộn phải bị loại.

### 12.2. Max timestamp không luôn là mốc hoàn tất

Sau R1, max occurred time là 2026-05-02 00:05. E3 có occurred time nhỏ hơn mốc đó nhưng vẫn mới với pipeline. Do vậy, `MAX(occurred_at)` không chứng minh mọi sự kiện trước nó đã được nhận.

Tương tự, max first landed time chỉ mô tả mốc đã thấy của dữ liệu raw theo định nghĩa. Nếu các writer chưa hoàn tất một phần trước đó, max không tự là frontier liên tiếp đã bền vững.

Một mốc an toàn cần hợp đồng nguồn và giao thức xác nhận, không chỉ một phép MAX trên dữ liệu đang có. Nếu dùng cursor timestamp, cần thiết kế cách xử lý bằng nhau, commit muộn, thay đổi nguồn và xóa.

### 12.3. Nguồn partition cần vector và phạm vi nhất quán

Fixture chỉ có một sequence. Nếu nguồn có nhiều partition, lưu start/end/progress riêng cho từng partition. Offset chỉ so trong cùng miền thứ tự; không lấy max offset toàn bộ để thay vector tiến độ.

Mỗi run cần mốc chốt phù hợp và bằng chứng các đầu ra đại diện cho phạm vi nào. Các end position được chụp gần nhau chưa tự tạo một snapshot giao dịch nhất quán giữa mọi nguồn độc lập.

## 13. Retry, backfill và tái lập lịch sử

### 13.1. Retry cùng input giữ biên dữ liệu

Nếu R1 lỗi rồi retry với cùng manifest `[500,502)`, nó tiếp tục cùng công việc trên E1/E2. Không tự dùng `now()` để kéo end tới đầu log mới rồi vẫn gọi là cùng input đã chốt.

Có thể chủ đích mở rộng phạm vi trong một run mới, nhưng cần ghi manifest mới và điều phối kết quả. Danh tính sự kiện và event time phải giữ nguyên qua việc gửi lại, để không tạo thêm fact.

Khi sink đã commit nhưng tiến độ chưa lưu, retry có thể đọc lại. Đích cần unique key, version hoặc giao thức idempotent theo loại đầu ra; timestamp tải mới không phải cơ chế khử trùng.

### 13.2. Backfill theo nghiệp vụ khác đọc theo ngày tải

Nếu muốn dựng lại toàn bộ ngày nghiệp vụ 01-05 sau khi đã có E3, chỉ đọc raw partition ngày 01-05 sẽ không tìm thấy ba mốc tải của fixture, vì dữ liệu được nhận ngày 02-05.

Cần một cách xác định đủ đầu vào cho phạm vi nghiệp vụ: quét các raw partition có thể liên quan theo hợp đồng lưu, dùng index/catalog theo event time hoặc đọc tập sự kiện chuẩn đã giữ đầy đủ. Một lookback hữu hạn chỉ bảo vệ trong độ dài đã chọn, không tự đảm bảo mọi bản đến rất muộn.

Chốt input coverage của backfill và dependencies như dimension/reference. Cùng ngày nghiệp vụ nhưng khác mốc dữ liệu hoặc logic có thể tạo một phiên bản báo cáo mới, không phải một lần tái lập hoàn toàn giống trước.

### 13.3. Tái hiện báo cáo ở một thời điểm cần publication history

Câu hỏi “ngày 01-05 hiện được biết là bao nhiêu” cho 140 sau R2. Câu hỏi “bản mart được công bố lúc 00:30 đã hiển thị bao nhiêu cho ngày đó” cho 100 theo fixture.

Để trả lời câu thứ hai, cần snapshot/lịch sử công bố hoặc metadata đủ tái tạo, không chỉ lọc bảng hiện tại theo occurred time. Lọc first landed time cũng chưa tự bằng công bố: raw có thể đã có trong khi mart chưa phát hành.

Một mô hình hai chiều thời gian có thể cần cả hiệu lực nghiệp vụ và khoảng hệ thống chấp nhận/công bố phiên bản. Chỉ thêm cột `loaded_at` chưa tự tạo đầy đủ mô hình đó.

### 13.4. Quyền ghi và bản cũ công bố muộn

Nếu một attempt R1 cũ hoàn tất sau khi R2 đã công bố ngày 01-05 bằng 140, nó không được thay nhóm đó bằng candidate 100 đã cũ.

Cần mốc đầu vào và phiên bản/quyền công bố được điều phối, chẳng hạn conditional publication hoặc snapshot có thẩm quyền. Thời điểm job hoàn thành muộn hơn không có nghĩa nó chứa dữ liệu mới hơn.

Đối với aggregate thay thế, candidate phải đầy đủ cho phạm vi được thay. Đối với delta, phần điều chỉnh cần danh tính và áp dụng lặp an toàn. Việc tách các miền thời gian giúp biết candidate cũ ở đâu, nhưng vẫn cần cơ chế sink cưỡng chế quy tắc.

## 14. Chất lượng timestamp và quan sát vận hành

Các kiểm tra có thể gồm trường bắt buộc, timezone/đơn vị, miền thời gian hợp lệ, mốc tương lai bất thường và chênh lệch âm theo hợp đồng. Không mặc định mọi occurred time cũ đều sai: E3 là dữ kiện hợp lệ của bài và backfill lịch sử chủ đích có event time cũ.

Một bảng điều khiển có thể tách:

| Nhóm | Ví dụ chỉ số |
|---|---|
| Nguồn tới nền tảng | Source commit tới raw, tuổi dữ liệu chưa nhận, phạm vi cursor |
| Xử lý nội bộ | Raw tới fact commit, checkpoint/commit, backlog theo stage |
| Công bố | Fact tới published snapshot, độ cũ bản đang phục vụ |
| Lịch chạy | Scheduled tới started, runtime từng attempt, retry wait |
| Dữ liệu muộn | Sự kiện mới nhận thuộc ngày nghiệp vụ cũ, ngày bị mở lại |
| Chất lượng | Timestamp lỗi, null, sai đơn vị, clock skew cần điều tra |

Tỷ lệ dữ liệu đến muộn cần một định nghĩa mốc và mẫu số. “Khác ngày tải” là một tiêu chí quan sát có thể dùng, nhưng không đồng nghĩa đã quá hạn nghiệp vụ hay bị engine loại.

Khi một báo cáo cũ thay đổi do E3, lineage nên chỉ ra event ID, occurred day, source boundary và publication sửa. Khi một run chậm, cần biết nó chờ scheduler, chờ phụ thuộc, ghi sink hay chưa được phép công bố; không đẩy mọi nguyên nhân vào cùng một độ trễ chung.

Các bước SQL/Spark hoặc mô hình dbt phía sau cần dùng cùng timezone, trường ngày và mốc input với pipeline tăng dần. Một workflow DataOps nên điều phối cả chất lượng/công bố, không chỉ ghi rằng job ingestion đã xong.
## 15. Kiểm chứng các miền thời gian trong môi trường phát triển

Một bộ kiểm chứng có ý nghĩa nên có những tình huống sau:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Sự kiện xảy ra ngày cũ, tải ngày mới | Gán đúng ngày nghiệp vụ, vẫn được phát hiện theo nguồn |
| Sự kiện ngoài logical interval nhưng trong cursor scope | Được nhận đúng hợp đồng trích xuất, không bị ép ngày |
| Sự kiện đúng ranh giới nửa mở | Chỉ nằm trong nhóm/cửa sổ phù hợp, không tính hai lần |
| Retry vào ngày khác với cùng manifest | Giữ business time và metadata lần đầu, tách attempt mới |
| Backfill lịch sử | Không dùng current date thay phạm vi cần tính |
| Timestamp null, sai đơn vị hoặc offset timezone | Có lỗi rõ ràng, không tự đổi thành now/0 để tiếp tục |
| Raw đã có nhưng mart chưa công bố | Độ mới phục vụ không bị báo bằng giờ raw mới nhất |
| Attempt cũ công bố sau bản mới | Không làm lùi kết quả đã có thẩm quyền |

Bằng chứng cần gồm sự kiện/state đích, phạm vi nguồn và publication tương ứng. Các tình huống là đề xuất kiểm chứng, chưa được chạy trong bài.

Với fixture, các giá trị expected quan trọng là ngày 01-05 count 2/sum 140, ngày 02-05 count 1/sum 60 sau R2; ngày first landed 02-05 count 3/sum 200; và source coverage cuối tới next seq 503 theo giao thức đã xác nhận.

Một phép kiểm tra chỉ nhìn tổng toàn bộ 200 sẽ không phát hiện việc E1 hoặc E3 bị gán nhầm sang ngày 02-05. Một phép kiểm tra chỉ nhìn run thành công sẽ không phát hiện bản công bố đã cũ hoặc dữ liệu thiếu ngày lịch sử.

## 16. Bài tập củng cố

Dùng đúng E1/E2/E3 và R1/R2 trong mục 5. Các tình huống bổ sung là độc lập, không tự thêm sự kiện vào các tổng của fixture.

### Bài 1: Phân vai timestamp

Phân loại occurred_at, first_landed_at, sink_committed_at, published_at, scheduled_for, logical interval và run_started_at. Với câu hỏi “sự kiện thuộc ngày nào trong báo cáo hoạt động”, timestamp nào được dùng theo metric của bài?

### Bài 2: Vì sao E2 thuộc R1?

E2 xảy ra lúc 00:05, ngoài logical interval R1 đã kết thúc 00:00. Vì sao R1 vẫn phải đọc E2 theo manifest? Nếu thêm điều kiện occurred time thuộc interval vào truy vấn cursor mà vẫn tiến nguồn qua 501, rủi ro gì xảy ra?

### Bài 3: E3 mới nhận nhưng cũ về nghiệp vụ

Sau R1, max occurred_at là thời điểm nào? Vì sao dùng nó làm bộ lọc “chỉ lấy sự kiện xảy ra sau mốc đã có” sẽ bỏ E3? R2 phải làm mới ngày nghiệp vụ nào?

### Bài 4: So hai loại nhóm ngày

Tính count/sum theo occurred day sau R1 và sau R2. Sau đủ hai run, nhóm theo first landed day có kết quả gì? Việc tổng toàn kỳ cùng bằng 200 có đủ chứng minh gán ngày đúng không?

### Bài 5: Độ trễ của từng ranh giới

Tính các đoạn từ occurred tới source commit, từ source commit tới raw và raw tới fact cho E1, E2, E3. Tính tổng tới fact và tổng tới lần công bố đầu. Khoảng raw tới fact có tự là CPU runtime không?

### Bài 6: Scheduler chậm bao lâu?

Với R1, tính chênh lệch scheduled_for tới started_at, logical interval end tới started_at và started_at tới finished_at. Vì sao không đặt cả ba vào cùng một chỉ số không có định nghĩa tên `delay`?

### Bài 7: Retry và lịch sử nhận đầu

Tình huống độc lập: E1 được replay vào ngày 2026-05-03. Những mốc nào của dữ liệu gốc cần giữ theo hợp đồng bài, những mốc nào có thể là metadata attempt/công bố mới? Nếu ghi đè first_landed_at bằng ngày replay, câu hỏi lịch sử nào bị ảnh hưởng?

### Bài 8: Tính lại nhóm cũ

Batch R2 chỉ chứa amount 40 của E3. Nếu ghi đè toàn nhóm ngày 01-05 bằng tổng batch, kết quả sai là gì? Candidate thay thế đúng cần thêm đóng góp nào? Nếu dùng delta, cần bảo vệ điều gì khi retry?

### Bài 9: Xem lại báo cáo cũ

Câu hỏi “ngày 01-05 hiện có tổng bao nhiêu sau R2” và “mart công bố lúc 00:30 đã cho tổng bao nhiêu” trả lời thế nào? Chỉ lọc bảng fact hiện tại theo occurred day có đủ tái hiện câu thứ hai không?

### Bài 10: Timestamp bất thường và mốc hoàn tất

Một chênh lệch latency âm có nên đổi bằng ABS không? Và việc R1 hoàn tất logical interval có chứng minh ngày 01-05 không bao giờ còn được bổ sung không? Nêu những điều phải kiểm tra thay cho hai suy luận đó.

## 17. Tự đối chiếu

**Bài 1.** Occurred_at thuộc thời gian nghiệp vụ; first landed, fact commit và published là các ranh giới tải/công bố khác nhau; scheduled, logical interval và actual start thuộc điều phối. Metric hoạt động của bài dùng ngày UTC của occurred_at, không dùng ngày scheduler hoặc ngày nhận.

**Bài 2.** R1 đọc `[500,502)`, có E2 ở seq 501 theo prefix đã chốt. Logical interval chỉ phục vụ lịch trong hợp đồng này. Lọc thêm theo occurred time có thể loại E2 rồi vẫn commit qua nó, khiến lần sau không đọc lại và mất dữ liệu nếu không có một nhánh chuyển trách nhiệm khác được bảo vệ.

**Bài 3.** Max occurred time sau R1 là 2026-05-02 00:05 UTC của E2. E3 xảy ra 2026-05-01 22:00 nên không vượt mốc đó dù source seq 502 mới với pipeline. R2 cần thêm vào ngày 01-05 và tính lại/công bố đúng nhóm đó, không chỉ ngày hoặc interval của run R2.

**Bài 4.** Sau R1: ngày 01-05 count 1/sum 100, ngày 02-05 count 1/sum 60. Sau R2: ngày 01-05 count 2/sum 140, ngày 02-05 count 1/sum 60. Theo first landed day, cả ba ở 02-05, count 3/sum 200. Tổng toàn tập không kiểm tra được phân bổ ngày; cần so theo event/group và time semantics.

**Bài 5.** Theo phút: E1 có các đoạn 22, 10, 4, tổng tới fact 36 và tới publication đầu 40. E2 là 10, 8, 4, tổng 22 và 25. E3 là 315, 6, 5, tổng 326 và 330. Raw tới fact có thể gồm chờ, I/O và commit, không tự là thời gian CPU. Chênh lệch từng đoạn chưa tự cung cấp toàn bộ nguyên nhân.

**Bài 6.** Chờ sau lịch dự kiến 10 phút; từ interval end tới start 20 phút; actual runtime 10 phút. Chúng trả lời lịch bị muộn bao lâu, độ lệch so khoảng logic và thời gian thực thi. Một tên chung dễ dẫn đến cảnh báo hoặc so SLA sai mẫu số/ngữ nghĩa.

**Bài 7.** Giữ occurred_at 01-05 23:50, source metadata gốc và first landed 02-05 00:22 nếu tái hiện lịch sử tiếp nhận gốc. Attempt mới có start/received/commit tương ứng lần replay, publication mới có mốc riêng nếu phát hành. Ghi đè first landed làm thay kết quả “ngày nào nền tảng nhận lần đầu” và mất bằng chứng latency gốc.

**Bài 8.** Ghi tổng 40 làm mất 100 của E1. Candidate thay cả ngày cần tập đóng góp đầy đủ E1/E3 cho 140. Delta +40 phải có danh tính và cơ chế áp dụng lặp an toàn; không để retry cộng lại cùng phần bổ sung nhiều lần.

**Bài 9.** Hiện tại sau R2 là 140; phiên bản mart lúc 00:30 có 100. Cần snapshot/lịch sử publication hoặc dữ liệu và metadata đủ để tái tạo đúng bản đã công bố. Bảng fact hiện tại chỉ lọc occurred day sẽ gồm E3 nên không tự tái hiện lịch sử phục vụ cũ.

**Bài 10.** Không lấy ABS để che latency âm; kiểm tra đồng hồ, đơn vị, timezone, loại timestamp và ranh giới quan sát. R1 chỉ hoàn tất nguồn tới end đã chốt, không chốt tuyệt đối ngày nghiệp vụ. E3 là phản ví dụ. Muốn đánh dấu hoàn tất ngày cần chính sách/source signal riêng và đường sửa/đối soát sau hạn.

## 18. Hợp đồng thời gian có thể review

Một bản thiết kế nên nêu rõ:

```text
Business time:
    trường do nguồn nào xác định, ý nghĩa xảy ra/hiệu lực
    timezone/lịch và quy tắc suy ngày, hành vi khi dữ liệu được sửa

Source progress:
    cursor, miền thứ tự, start/end và bảo đảm prefix/snapshot
    không lấy logical interval hoặc max event time thay tùy ý

Load boundaries:
    first raw durability, fact commit, serving publication
    mốc nào đo được thật, mốc nào chỉ là thời điểm yêu cầu

Orchestration:
    logical interval, scheduled/start/finish và từng attempt
    vai trò interval trong query, cách chốt manifest khi retry/backfill

Output:
    partition/group theo trường thời gian nào
    ngày cũ bị tác động, công bố phiên bản và chống writer cũ

Observability:
    định nghĩa latency từng đoạn, độ mới phục vụ và lịch sử cần giữ
```

Trong fixture, source cursor đưa E2 vào R1 và E3 vào R2; occurred time đưa E1/E3 về ngày nghiệp vụ 01-05; thời gian tải giải thích lúc dữ liệu xuất hiện; còn lịch điều phối giải thích lúc công việc được dự kiến và thực hiện. Không có một timestamp đơn lẻ thay được tất cả các quan hệ đó.

Giữ rõ các miền thời gian giúp pipeline tải tăng dần nhận đúng thay đổi, cập nhật đúng lịch sử và báo đúng độ mới. Khi retry hoặc backfill, các mốc dữ liệu giữ ý nghĩa gốc, còn lịch sử thực thi và công bố ghi nhận những lần xử lý mới một cách có thể truy vết.