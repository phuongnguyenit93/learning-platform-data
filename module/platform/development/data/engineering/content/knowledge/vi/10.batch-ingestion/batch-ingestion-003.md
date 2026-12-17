# Thiết kế watermark hoặc con trỏ tiến độ thu thập

Một pipeline theo lô cần biết lần chạy tiếp theo nên đọc từ đâu. Con trỏ có thể là vị trí log, số phiên bản, mốc timestamp, manifest đã xử lý hoặc một kết hợp khác. Watermark thường biểu diễn tiến độ theo một trục thời gian hoặc phạm vi dữ liệu; nó không tự là bằng chứng mọi bản ghi trước mốc đã đến và được áp dụng.

Thiết kế con trỏ tiến độ phải gắn với nguồn, thứ tự, phạm vi, checkpoint, cách chạy lại và hành vi khi dữ liệu đến muộn. Một giá trị được cập nhật quá sớm có thể làm mất dữ liệu; cập nhật quá muộn có thể đọc lại và tạo trùng nếu đích không xử lý lặp an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt watermark theo thời gian, offset/vị trí nguồn, manifest và con trỏ phiên bản.
- Xác định điều kiện để một con trỏ an toàn khi chạy tăng dần.
- Thiết kế checkpoint với ranh giới đọc, ghi, kiểm tra và công bố rõ.
- Xử lý tie timestamp, dữ liệu đến muộn, retry, lỗi giữa chừng và chạy song song.
- Phân biệt tiến độ đọc nguồn, tiến độ chuẩn hóa và độ mới đầu ra.
- Theo dõi watermark/offset trong Spark, dbt, bộ điều phối và quy trình DataOps mà không dùng chúng để che phần dữ liệu thiếu.

## 2. Các khái niệm tiến độ cần tách

### 2.1. Con trỏ nguồn

Con trỏ nguồn xác định vị trí hoặc phạm vi mà extractor đã đọc/được nguồn xác nhận, ví dụ:

- Vị trí byte/sequence trong log.
- Offset partition và số thứ tự trong hệ thống sự kiện.
- ID hoặc version nguồn theo hợp đồng.
- Cursor token của API.
- Manifest/batch ID đã được nguồn công bố.

Con trỏ có ý nghĩa chỉ trong nguồn và giao thức tương ứng. Offset `1234` của partition A không thể dùng như offset của partition B. ID tăng của bảng không tự cùng semantics với vị trí log commit.

### 2.2. Checkpoint pipeline

Checkpoint lưu trạng thái tiến độ mà pipeline sẽ dùng để tiếp tục. Nó có thể có một record cho mỗi nguồn/partition/batch, cùng thông tin run, thời gian và trạng thái.

Checkpoint cần mô tả nó đại diện cho:

```text
Đã đọc tới đâu
Đã ghi raw tới đâu
Đã áp dụng mô hình tới đâu
Đã kiểm tra/công bố tới đâu
```

Một trường `last_processed_at` duy nhất thường không đủ nếu các bước có thể hoàn tất ở những thời điểm khác nhau. Có thể cần các mốc hoặc trạng thái theo ranh giới để phục hồi rõ.

### 2.3. Watermark

Watermark thường là một ranh giới thời gian mà hệ thống cho rằng dữ liệu trước hoặc đến mốc nào đó đã được xử lý/quan sát theo quy tắc. Trong xử lý lô, nó có thể dùng để giới hạn cửa sổ hoặc phát hiện trễ. Trong xử lý luồng, semantics phụ thuộc engine, cấu hình và trạng thái.

Watermark không tự là:

- Một danh sách mọi event đã đọc.
- Bằng chứng nguồn đã công bố đầy đủ.
- Một timestamp của tất cả bản ghi.
- Một phép xóa sự kiện đến sau mốc.

Cần ghi giả định, độ trễ cho phép và cách xử lý sự kiện ngoài watermark. Nếu dữ liệu đến sau ngưỡng, chúng cần được đối soát/backfill hoặc có chính sách khác.

### 2.4. Độ mới đầu ra

Độ mới thường đo từ mốc nguồn/sự kiện đến khi đầu ra đủ điều kiện. Con trỏ đọc nguồn chỉ là một phần:

```text
đầu ra mới đến đâu
= nguồn đã công bố/đọc đến đâu
+ thời gian biến đổi
+ kiểm tra và công bố
- những phần bị thiếu/chờ/lỗi cần phản ánh
```

Một watermark cao nhưng pipeline chưa công bố bảng phục vụ vẫn không chứng minh người dùng có dữ liệu mới. Một đầu ra có timestamp mới cũng không chứng minh nguồn đã gửi đủ.

## 3. Phân loại con trỏ theo bảo đảm

| Loại | Ví dụ | Điểm mạnh | Giới hạn |
|---|---|---|---|
| Monotonic ID | ID tăng của bản ghi append-only | Đơn giản, dễ lưu | Không tự bắt update/delete, commit muộn hoặc ID cấp trước |
| Timestamp | `updated_at`, `event_time`, `source_commit_time` | Phù hợp lọc theo thời gian | Tie, precision, đồng hồ, commit muộn và thay đổi không sửa timestamp |
| Tuple cursor | `(updated_at, primary_key)` | Xử lý tie theo thứ tự tổng | Vẫn phụ thuộc semantics timestamp/khóa, không tự bắt xóa |
| Log offset | Partition + sequence | Theo tiến độ commit/log rõ hơn | Cần retention, snapshot nền, nhiều partition và replay |
| Version/sequence thực thể | Version tăng cho một payment/order | Xác định hiện hành theo thực thể | Cần nguồn bảo đảm, không tự là vị trí toàn nguồn |
| Manifest/batch | ID lô đã công bố và đầy đủ | Phạm vi vật lý rõ, dễ đối soát | Nguồn phải tạo manifest; lô có thể chứa dữ liệu nhiều kỳ |
| Snapshot ID | Ảnh trạng thái nguồn/bảng | Tái lập tập đầu vào | Không tự thể hiện mọi diễn biến giữa snapshot |

Không có loại nào luôn tốt hơn. Chọn theo câu hỏi cần trả lời và bằng chứng nguồn cung cấp.

## 4. Thiết kế tuple cursor với timestamp và khóa

Giả sử nguồn có bảng:

```text
payments(payment_id, updated_at, status, amount_vnd)
```

Một mốc:

```text
last_updated_at = 2026-05-01 10:00:00 UTC
last_payment_id = P100
```

Có thể lấy phần sau bằng điều kiện logic:

```sql
WHERE updated_at >  TIMESTAMP '2026-05-01 10:00:00'
   OR (
       updated_at = TIMESTAMP '2026-05-01 10:00:00'
       AND payment_id > 'P100'
   )
ORDER BY updated_at, payment_id;
```

Điều kiện này cần một thứ tự tổng mà nguồn và pipeline đều hiểu. Nếu payment_id là chuỗi, thứ tự từ điển phải là thứ tự được hợp đồng chấp nhận; không mặc định số được nhúng trong chuỗi được so như số.

### 4.1. Cách cập nhật con trỏ

Không cập nhật con trỏ thành phần tử cuối ngay khi đọc trang nếu các trang còn lại chưa được ghi và kiểm tra. Có thể lưu một cursor dự kiến trong phạm vi run, rồi chỉ commit nó khi toàn bộ phạm vi liên quan đạt điều kiện đã nêu.

Nếu nguồn có dữ liệu bị sửa với timestamp quay ngược, tuple cursor vẫn có thể bỏ qua. Cần source version/log/đối soát hoặc cửa sổ nhìn lại phù hợp.

### 4.2. Phân trang và thứ tự ổn định

API có thể trả nhiều trang theo cursor của riêng nó. Nếu dữ liệu thay đổi trong lúc phân trang, cursor API có thể giữ snapshot hoặc chỉ vị trí tạm. Cần đọc hợp đồng, không kết hợp một cursor API với `updated_at` tự đoán.

Nếu nguồn không bảo đảm thứ tự và ảnh nhất quán, một điều kiện tuple trên bảng đã thay đổi có thể bỏ/lặp dòng. Có thể cần xuất snapshot/manifest, khóa đọc hoặc cơ chế nguồn khác để tạo phạm vi ổn định.

### 4.3. Cửa sổ nhìn lại

Một cách giảm rủi ro timestamp trễ là đọc lại một khoảng:

```text
read_start = last_watermark - lookback
read_end   = current_cutoff
```

Sau đó dùng khóa/phiên bản và ghi lặp an toàn để không tạo trùng. Lookback chỉ có ý nghĩa nếu độ trễ có giới hạn hoặc được đối soát; nó không bắt thay đổi trễ vô hạn.

Độ dài lookback là một tham số của hợp đồng/tải, cần đo phân phối trễ, chi phí đọc lại và số bản ghi bị lặp. Không chọn tùy ý một ngày vì dễ nhớ.

## 5. Watermark theo thời gian sự kiện và thời gian nguồn

Một nguồn có thể cung cấp:

- `event_time`: nghiệp vụ xảy ra khi nào.
- `source_commit_time`: nguồn cam kết thay đổi khi nào.
- `received_at`: nền tảng nhận khi nào.
- `processed_at`: tác vụ xử lý khi nào.
- `published_at`: đầu ra công bố khi nào.

Watermark theo event_time hữu ích cho cửa sổ nghiệp vụ nhưng dễ gặp dữ liệu đến muộn. Watermark theo source_commit_time mô tả tiến độ nguồn công bố nhưng không tự là thời điểm nghiệp vụ. `received_at` thể hiện pipeline thấy dữ liệu khi nào, không thể thay event_time để phân ngày.

### 5.1. Hai mốc có thể không cùng thứ tự

```text
e1: event_time 09:00, source_commit_time 09:10
 e2: event_time 09:05, source_commit_time 09:06
```

Nguồn có thể công bố e2 trước e1. Một con trỏ theo source commit xử lý e2 trước; một báo cáo theo ngày sự kiện vẫn cần xếp e1/e2 theo event_time khi tổng hợp. Không lấy thứ tự đọc làm thứ tự nghiệp vụ nếu hợp đồng không nói vậy.

### 5.2. Watermark và dữ liệu ngoài ngưỡng

Nếu watermark tiến tới 10:00 và một event_time 09:30 đến sau đó, chính sách có thể:

- Cho phép cập nhật và tính lại phạm vi bị ảnh hưởng.
- Ghi vào vùng late data và xử lý theo lô.
- Đóng cửa sổ, chỉ điều chỉnh trong kỳ kế tiếp.
- Cách ly nếu ngoài phạm vi/hạn chót.

Mỗi cách ảnh hưởng kết quả, chi phí và cách người dùng diễn giải. Không để engine tự quyết định tác động nghiệp vụ chỉ vì có tham số watermark.

### 5.3. Dùng mốc chốt theo lịch không chứng minh nguồn đủ

Báo cáo ngày có thể chốt lúc 08:00, nhưng nguồn chưa xác nhận đủ event trước đó. Watermark đến 08:00 chỉ nói tiến độ theo cách chọn, không chứng minh toàn bộ tập kỳ vọng đã đến.

Cần manifest/đối soát hoặc chỉ số đầy đủ phù hợp. Nếu công bố tạm, hiển thị phần thiếu và trạng thái; không đổi mẫu số để watermark trông hoàn tất.

## 6. Tình huống xuyên suốt: tiến độ payment theo ID, timestamp và log

Đây là dữ liệu học tập giả định. Nguồn SHOP_A có payment_id, `updated_at`, `source_position` và `status`. `source_position` tăng theo log commit trong phạm vi nguồn và được giữ đủ cho bài. Tiền là VND nguyên.

### 6.1. Các thay đổi nguồn

| Position | Payment | updated_at UTC | Status | Amount |
|---:|---|---|---|---:|
| 101 | P1 | 2026-05-01 10:00 | PENDING | 100000 |
| 102 | P2 | 2026-05-01 10:00 | SUCCEEDED | 200000 |
| 103 | P1 | 2026-05-01 10:05 | SUCCEEDED | 100000 |
| 104 | P3 | 2026-05-01 10:06 | SUCCEEDED | 50000 |
| 105 | P2 | 2026-05-01 10:07 | SUCCEEDED | 250000 |

Tại position 105, trạng thái hiện hành đúng là P1 100000, P2 250000, P3 50000; tổng thành công **400000**.

### 6.2. Chạy bằng `updated_at > last_updated_at`

Giả sử checkpoint sau lần đầu là `updated_at = 10:00` và pipeline dùng điều kiện lớn hơn. Nó bỏ cả P1 v1 và P2 v1 theo ý định đã áp dụng, nhưng có thể nhận P1 v2/P3/P2 v2 nếu các dòng đã commit và query ổn định.

Nếu lần đầu chưa áp dụng được P2 v1 vì lỗi nhưng vẫn tiến checkpoint lên 10:00, lần sau sẽ bỏ P2 v1. Một timestamp chung không nói từng dòng đã được áp dụng thành công.

Nếu có thay đổi khác với `updated_at = 10:00` sau lúc đọc đầu tiên nhưng bị bỏ qua do tie và không có khóa phụ, tuple cursor cần xử lý các dòng bằng timestamp đó theo thứ tự ổn định.

### 6.3. Chạy bằng source_position

Đặt checkpoint position 100 rồi đọc `(101..105)`. Nếu nguồn giữ log và connector cung cấp vị trí commit đáng tin, pipeline có thể nhận đủ các thay đổi theo thứ tự log.

Đích hiện hành cần áp dụng theo payment/version/position để P1 v2 thay P1 v1 và P2 v2 thay P2 v1. Nếu chạy lại 101..105, không được cộng mọi dòng thành năm payment thành công; phải giữ lịch sử hoặc trạng thái hiện hành theo grain đã chọn.

### 6.4. Lỗi sau position 103

Giả sử pipeline ghi P1 v1, P2 v1, P1 v2 rồi lỗi trước P3/P2 v2. Nếu checkpoint đã lưu 105, dữ liệu sau position 103 sẽ bị bỏ qua. Nếu checkpoint giữ 103, retry sẽ đọc 104/105, nhưng phải chống nhân các position đã ghi.

Cách an toàn cần gắn checkpoint với phạm vi đã ghi/kiểm tra và khả năng đọc lại raw. Không lưu vị trí cao nhất nhìn thấy trước khi bảo đảm phần trước đã được xử lý theo hợp đồng.

### 6.5. Lịch sử và hiện hành

Nếu bảng `payment_versions` giữ năm thay đổi, tổng số dòng là 5; nếu `payment_current` giữ trạng thái hiện hành, số dòng là 3/tổng 400000. Không dùng cùng con trỏ để nói rằng một bảng đã giữ cả hai nghĩa.

Bộ kiểm tra cần xác nhận position tăng, phiên bản không quay ngược và không có cùng payment/version khác nội dung. Một cursor cao có thể đi cùng một bảng hiện hành sai nếu merge hoặc checkpoint không đúng.

## 7. Manifest và con trỏ theo lô

Một nguồn có thể công bố:

```text
batch_id=B001
source_scope=2026-05-01
source_position_range=101-105
file_count=2
record_count=5
manifest_version=7
```

Consumer chỉ tiến batch khi manifest đủ và được nguồn chốt. Đây là một con trỏ phạm vi lô, khác với watermark timestamp của từng dòng.

### 7.1. Điều kiện công bố manifest

Nguồn cần xác nhận:

- Tập tệp/partition thuộc batch.
- Tổng dòng hoặc khóa theo khả năng đo.
- Vị trí đầu/cuối và thay đổi ngoài phạm vi.
- Schema version/đơn vị/nguồn.
- Trạng thái chốt hoặc khả năng sửa manifest.

Một manifest có count nhưng không có tính ổn định phạm vi vẫn có thể bị sửa sau. Consumer cần version/commit hoặc cơ chế phát hiện manifest đổi.

### 7.2. Tái chạy batch

Nếu cùng `batch_id` được nhận lại, raw có thể giữ hai lần nhận nhưng bảng hiện hành phải không nhân dữ liệu. Dùng batch ID + khóa sự kiện/phiên bản, hoặc một cơ chế ghi phạm vi/idempotency phù hợp.

Nếu manifest version mới sửa record trong batch, đó là một thay đổi cần xử lý theo hợp đồng, không coi là gửi lại vô hại. Lưu quan hệ phiên bản giúp truy dấu.

## 8. Con trỏ nhiều nguồn và tiến độ sản phẩm

Một báo cáo cần ba nguồn A/B/C. Mỗi nguồn có con trỏ riêng; đầu ra có thể cần trạng thái tiến độ chung:

```text
source_A cursor=...
source_B cursor=...
source_C cursor=...
product_scope_cutoff=...
product_status=READY/PARTIAL/BLOCKED
```

Không lấy con trỏ cao nhất của một nguồn làm tiến độ sản phẩm. Cũng không dùng `min`/`max` máy móc nếu các nguồn có phạm vi và mốc thời gian khác nhau.

### 8.1. Chờ nguồn chậm

Nếu A đã tới cutoff nhưng B chưa đủ, sản phẩm có thể giữ phiên bản trước, công bố tạm hoặc chờ theo hợp đồng. Cần biết phần dữ liệu người dùng đang thấy và phần còn thiếu.

Một pipeline có thể tiếp nhận A tiếp tục trong raw trong khi product publication chờ B/C. Tách tiến độ tiếp nhận và công bố giúp không mất dữ liệu, nhưng cần metadata/run scope để khi B/C tới, xây đúng kỳ bị ảnh hưởng.

### 8.2. Watermark sản phẩm không phải trung bình các nguồn

Một số sản phẩm có thể định nghĩa watermark chung là mốc mà tất cả nguồn bắt buộc đã đạt. Nếu một nguồn không có cùng trục thời gian, phải dùng một điều kiện tương thích khác, chẳng hạn manifest kỳ dữ liệu.

Không lấy trung bình timestamps hoặc chọn nguồn nhanh nhất để tạo một số “watermark chung” trông đẹp. Giá trị đó không tự đại diện độ mới của sản phẩm.

## 9. Kiểm tra và theo dõi con trỏ

| Kiểm tra | Rủi ro phát hiện |
|---|---|
| Cursor không giảm bất thường | Reprocess hoặc reset không được ghi nhận |
| Cursor tăng nhưng output count/khóa không đổi | Checkpoint tiến quá sớm hoặc dữ liệu bị bỏ |
| Khoảng vị trí không chồng/lỗ sai | Gap hoặc duplicate giữa các lần chạy |
| Timestamp tie được xử lý theo khóa | Bỏ dòng cùng timestamp |
| Nguồn change log hết hạn | Không còn khả năng catch up từ checkpoint |
| Current state khớp lịch sử versions | Merge/ordering sai, bản cũ ghi đè |
| Manifest count/khóa khớp nội dung | Tệp thiếu, lặp hoặc manifest sửa không phát hiện |
| Late data theo cửa sổ | Dữ liệu ngoài watermark bị bỏ hoặc cập nhật sai kỳ |
| Progress từng nguồn và product | Nguồn chậm bị che bởi nguồn nhanh |
| Retry cùng scope | Không nhân effect hoặc làm cursor nhảy sai |

Cần xem cả số dòng, distinct key, phiên bản, số lỗi/cách ly và tổng chỉ tiêu. Cursor chỉ là một tín hiệu, không phải bằng chứng toàn vẹn đầu ra.

### 9.1. Cảnh báo tiến độ bất thường

Một số dấu hiệu:

- Cursor nhảy lớn hơn phạm vi/manifest dự kiến.
- Cursor tăng trong khi không có source ack hoặc dữ liệu raw tương ứng.
- Cursor đứng lâu nhưng nguồn có backlog.
- Cursor lùi mà không có run reset được phê duyệt.
- Hàng chờ/cách ly tăng nhưng sản phẩm vẫn báo READY.

Cảnh báo cần owner và runbook. Không tự chỉnh cursor để loại cảnh báo hoặc đặt lại về 0 mà không ghi phạm vi replay.

## 10. Phục hồi và thay đổi con trỏ

### 10.1. Khi checkpoint mất

Nếu raw/manifest đã giữ đủ, có thể dựng lại cursor từ metadata và đối soát, nhưng cần biết đường định danh/phiên bản. Không suy cursor từ `MAX(updated_at)` của bảng phục vụ đã lọc nếu bảng có lỗi hoặc thiếu trạng thái.

Một phương án là reset có kiểm soát về mốc an toàn, đọc lại với ghi lặp an toàn và so khóa/giá trị sau đó. Mốc an toàn cần chủ sở hữu phê duyệt nếu tác động lớn.

### 10.2. Khi checkpoint đi trước output

Đây là lỗi nghiêm trọng: dữ liệu chưa áp dụng có thể bị bỏ. Cần tìm raw/nguồn trong khoảng đã checkpoint, xác định phần đã ghi/commit và xử lý lại bằng key/version, rồi mới tiến cursor.

Không chỉ đọc từ vị trí hiện tại vì phần mất nằm trước nó. Nếu nguồn đã hết retention, ghi rõ không thể chứng minh đủ và xử lý theo chính sách rủi ro.

### 10.3. Khi output đi trước checkpoint

Retry có thể đọc lại phần đã áp dụng. Bảng hiện hành hoặc fact cần idempotency/dedup đúng. Gắn `run_id`/source_position trong provenance giúp đối soát, nhưng không tự loại trùng nếu logic ghi không dùng chúng.

### 10.4. Khi đổi strategy

Chuyển từ timestamp sang log position, hoặc từ full load sang incremental, cần một kế hoạch bootstrap/cutover:

```text
Ảnh nền/snapshot nào làm điểm chung?
Log/position nào bao phủ khoảng sau ảnh?
Consumer cũ/new đọc phiên bản nào?
Kiểm tra tương đương và thời hạn chạy song song?
Cách kết thúc strategy cũ và phục hồi nếu cutover lỗi?
```

Không đổi con trỏ/strategy giữa một run rồi kỳ vọng consumer tự hiểu mốc mới. Lưu version của strategy và trạng thái chuyển đổi.

## 11. Phối hợp Spark, dbt và DataOps

### 11.1. Spark: checkpoint của engine và cursor nguồn

Spark Structured Streaming có checkpoint/state theo khả năng chế độ chạy, nhưng batch ingestion nguồn ngoài có thể cần cursor/manifest riêng. Hai loại trạng thái không tự cùng semantics.

Khi chạy Spark batch, ghi raw/target và cập nhật cursor cần ranh giới/đối soát thích hợp. Không lưu cursor trong một nơi mà task có thể ghi thành công trước dữ liệu mục tiêu.

### 11.2. dbt incremental: cursor trích xuất và phạm vi mô hình

dbt có thể chạy mô hình incremental sau khi nguồn đã được nhận. Điều kiện chọn các dòng mới trong mô hình không thay thế cursor nguồn; cũng không tự biết các bản ghi đã nhận nhưng bị cách ly.

Mô hình cần xác định khóa, phạm vi bị ảnh hưởng, late data/backfill và cơ chế update/delete trên engine. Một cursor tiến độ đúng nhưng mô hình incremental lọc sai vẫn tạo bảng sai.

### 11.3. Điều phối: truyền scope và điều kiện

Bộ điều phối nên truyền run_id, source scope, cursor/manifest version và kỳ nghiệp vụ qua các bước. Job sau chỉ bắt đầu khi điều kiện dữ liệu trước đạt, không chỉ vì task trước trả mã 0.

Nếu product chờ nhiều nguồn, quản lý trạng thái từng nguồn và điều kiện công bố chung. Retry cần biết commit/cursor của các bước trước để không nhảy mốc hoặc nhân dữ liệu.

### 11.4. DataOps: phiên bản hóa con trỏ và runbook

Lưu schema/strategy version, checkpoint, thao tác reset, nguyên nhân và kết quả. Một con trỏ được sửa thủ công phải có owner, phạm vi replay và cách đối soát sau đó.

Theo dõi tuổi watermark, backlog nguồn, phần late/cách ly, gap/overlap position và độ mới đầu ra. Lineage liên kết output với run/cursor/manifest giúp điều tra khi số liệu không khớp.

## 12. Những nhầm lẫn thường gặp

### “Watermark cao nghĩa dữ liệu đã đủ”

Nó chỉ biểu diễn tiến độ theo semantics được chọn; nguồn có thể thiếu, dữ liệu có thể bị cách ly hoặc output chưa công bố.

### “ID tăng là con trỏ hoàn hảo”

ID có thể cấp trước commit, không bắt update/delete và có thể thay đổi phạm vi. Cần hợp đồng nguồn và đối soát.

### “updated_at > mốc là incremental an toàn”

Tie, precision, commit muộn, timestamp không cập nhật và xóa làm điều kiện này có thể bỏ dữ liệu.

### “Snapshot mỗi ngày lưu mọi lịch sử”

Nó chỉ lưu trạng thái tại mốc chụp. Các thay đổi giữa mốc và trạng thái quay lại có thể không thấy.

### “Chỉ cần giảm cursor khi có lỗi”

Reset cần phạm vi replay, ghi lặp an toàn, quyền và đối soát; giảm cursor tùy ý có thể nhân dữ liệu hoặc đọc lại quá lớn.

### “Checkpoint của công cụ bao phủ mọi nguồn”

Checkpoint engine và cursor API/log/manifest có semantics riêng. Cần phối hợp các ranh giới.

## 13. Bài tập tự kiểm tra

### Bài 1: Chọn loại con trỏ

Nguồn payment có ID tăng, updated_at có tie và một changelog ghi position commit. Nguồn cũng cho ảnh snapshot định kỳ.

Hãy chọn ưu tiên cho bảng hiện hành, bảng lịch sử và đối soát. Nêu giới hạn của từng lựa chọn.

### Bài 2: ID mới không bắt cập nhật

Dùng các position 101–105 của bài. Giả sử đích đã áp dụng position 101/102, rồi chỉ nhận payment ID mới P3 và bỏ qua các cập nhật của P1/P2. Hãy tính số payment, tổng giá trị mọi trạng thái và tổng thành công ở đích. So với trạng thái đúng tại position 105; chỉ ra những thay đổi bị bỏ.

### Bài 3: Checkpoint đi trước

Extractor đã ghi checkpoint position 105, nhưng chỉ apply tới 103. Lần sau đọc từ 106.

Vấn đề là gì? Hãy nêu tập dữ liệu/raw cần tìm, cách điều chỉnh cursor và kiểm tra chống trùng.

### Bài 4: Snapshot và trạng thái giữa mốc

Một khách A → B → A giữa hai snapshot, cả hai snapshot đều A. Người dùng muốn cảnh báo nếu từng ở B.

Snapshot có trả lời được không? Cần nguồn/lịch sử nào và watermark theo event_time có giúp tự động không?

### Bài 5: Nhiều nguồn chờ sản phẩm

Nguồn A đạt cutoff, B chưa có manifest, C đã nhận nhưng còn 2% bản ghi cách ly. Dashboard cần trạng thái dữ liệu của cả ba.

Nên đặt trạng thái product thế nào? Vì sao không lấy cursor cao nhất của A làm watermark chung?

### Bài 6: Đổi strategy

Một pipeline chuyển từ `updated_at` sang source_position. Nó muốn bắt đầu đọc position mới nhất mà không tải nền.

Cần làm rõ những mốc và phép kiểm tra nào trước cutover? Điều gì xảy ra nếu khoảng position cũ đã hết retention?

## 14. Gợi ý tự đối chiếu

**Bài 1:** Changelog position phù hợp cho áp thay đổi nếu retention/ordering/replay đáng tin; updated_at tuple có thể hỗ trợ khi nguồn không có log nhưng cần lookback/delete/đối soát; ID tăng phù hợp append-only hạn chế; snapshot hỗ trợ ảnh đầy đủ/đối soát nhưng không mọi diễn biến. Bảng hiện hành cần version/ordering, lịch sử cần change/version, đối soát cần snapshot/manifest hoặc bằng chứng đủ.

**Bài 2:** Đích có ba payment: P1 PENDING 100000, P2 SUCCEEDED 200000, P3 SUCCEEDED 50000. Tổng mọi trạng thái là 350000, tổng thành công là 250000. Tại position 105, đúng là ba payment đều SUCCEEDED, tổng 400000. Pipeline bỏ thay đổi trạng thái P1 và phần tăng tiền P2 là 50000. Số khóa không đổi nên chỉ đếm payment chưa phát hiện được hai lỗi này.

**Bài 3:** Cursor đi trước output tạo gap dữ liệu. Cần raw/manifest/positions 104–105 và phần trạng thái đã ghi tới 103; lùi/điều chỉnh cursor về mốc an toàn hoặc replay phạm vi theo cơ chế được phê duyệt. Ghi bằng khóa/position/version lặp an toàn, đối soát current/history và tổng sau chạy; không chỉ đọc 106.

**Bài 4:** Không. Snapshot không thấy diễn biến B giữa mốc. Cần change log/event history hoặc nguồn chụp đủ dày và đáng tin. Watermark event_time chỉ giới hạn/cảnh báo tiến độ; nó không tạo ra những sự kiện nguồn chưa được lưu.

**Bài 5:** Product nên PARTIAL/BLOCKED theo hợp đồng, vì B chưa có manifest và C còn lỗi ảnh hưởng độ đầy đủ. A đạt riêng không tạo watermark chung. Cần giữ cursor từng nguồn, trạng thái phần cách ly và điều kiện công bố, rồi xử lý/reconcile B/C trước READY.

**Bài 6:** Cần snapshot/position chung, quan hệ giữa ảnh nền và log, phạm vi thay đổi sau ảnh, schema/strategy version, consumer/cutover và đối soát song song. Nếu khoảng position đã hết retention, không thể tự chứng minh bắt kịp; cần full snapshot mới, nguồn xuất khác hoặc chấp nhận khoảng không theo quyết định có owner.

## 15. Ghi nhớ

Watermark và con trỏ là các biểu diễn tiến độ theo một nguồn và semantics cụ thể. Chúng cần gắn với phạm vi, checkpoint, commit, retry và bằng chứng đầu ra; không tự chứng minh dữ liệu đầy đủ hay báo cáo mới nhất.

Thiết kế riêng tiến độ tiếp nhận, áp dụng và công bố; bảo vệ ranh giới timestamp/offset, khoảng dữ liệu muộn và đường replay. Ghi phiên bản con trỏ/strategy, đối soát theo khóa và giá trị, rồi phối hợp Spark, dbt, điều phối cùng DataOps để pipeline tiến lên mà không bỏ hay nhân dữ liệu.