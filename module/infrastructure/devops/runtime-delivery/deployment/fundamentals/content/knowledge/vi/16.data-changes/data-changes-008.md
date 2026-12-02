# Kiểm tra tính đúng và tiến độ trước khi bỏ cấu trúc cũ

Một migration dữ liệu có thể chạy hết các batch nhưng vẫn để lại bản ghi thiếu, giá trị sai hoặc thay đổi phát sinh trong lúc sao chép chưa được chuyển sang cấu trúc mới. Nếu xóa cột, bảng, index hoặc đường ghi cũ ngay khi job backfill báo hoàn tất, hệ thống có thể mất khả năng phục hồi hoặc làm sai dữ liệu nghiệp vụ.

Trong **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, thay đổi dữ liệu cần được triển khai theo từng giai đoạn và có bằng chứng trước khi loại bỏ cấu trúc cũ. Nhóm cần biết dữ liệu nào đã được chuyển, dữ liệu nào còn thiếu, các thay đổi đồng thời đã được đồng bộ đến đâu, kết quả có đúng theo quy tắc nghiệp vụ không và còn thành phần nào đang đọc hoặc ghi cấu trúc cũ hay không.

Bài này tập trung vào giai đoạn xác minh trong mô hình **Expand–Migrate–Contract**. Backfill hoàn tất chỉ là một tín hiệu tiến độ; quyết định contract cần dựa trên đối chiếu dữ liệu, kiểm tra hành vi, quan sát consumer, thời gian ổn định và khả năng rollback đã được đánh giá.

## 1. Vì sao cần xác minh trước khi bỏ cấu trúc cũ?

Một thay đổi schema thường diễn ra trong khi ứng dụng vẫn phục vụ request. Ví dụ, nhóm muốn chuyển dữ liệu từ cột legacy_code sang cột canonical_code. Trong lúc backfill đang chạy:

- Request mới có thể tạo hoặc sửa bản ghi.
- Một phiên bản ứng dụng vẫn chỉ ghi cột cũ.
- Phiên bản mới ghi cả hai cột nhưng một lần ghi có thể thất bại.
- Batch backfill có thể ghi giá trị cũ đè lên cập nhật mới hơn.
- Job nền hoặc báo cáo có thể vẫn đọc cấu trúc cũ.
- Queue hoặc retry job có thể chứa payload theo schema trước.
- Replica đọc từ database có thể chưa áp dụng thay đổi mới nhất.

Nếu chỉ đếm số bản ghi đã xử lý, nhóm có thể bỏ sót các vấn đề về tính đúng, thứ tự cập nhật hoặc consumer còn phụ thuộc vào cấu trúc cũ.

### Những câu hỏi cần trả lời

Trước khi xóa cấu trúc cũ, cần có bằng chứng cho các câu hỏi:

1. Phạm vi dữ liệu cần chuyển đã được xác định đầy đủ chưa?
2. Có bao nhiêu bản ghi cần chuyển, bao nhiêu đã hoàn tất và bao nhiêu đang lỗi?
3. Dữ liệu mới có tương đương dữ liệu cũ theo quy tắc nghiệp vụ không?
4. Các cập nhật phát sinh trong khi backfill có được chuyển đầy đủ không?
5. Không còn writer nào chỉ cập nhật cấu trúc cũ?
6. Không còn reader, report, job hoặc consumer nào phụ thuộc cấu trúc cũ?
7. Các replica và hệ thống phụ thuộc đã quan sát cùng một trạng thái dữ liệu chưa?
8. Rollback còn khả thi hay cần forward recovery?
9. Có backup, snapshot hoặc bằng chứng phục hồi đáp ứng yêu cầu không?
10. Ai có quyền xác nhận và thực hiện bước contract?

## 2. Phân biệt tiến độ migration và tính đúng của dữ liệu

Hai khái niệm này liên quan nhưng không thay thế nhau.

**Tiến độ (progress)** cho biết migration đã đi đến đâu: số bản ghi đã quét, số batch đã xử lý, watermark đã đi đến vị trí nào, tốc độ xử lý và thời gian dự kiến còn lại.

**Tính đúng (correctness)** cho biết dữ liệu sau chuyển đổi có đáp ứng hợp đồng mới và giữ nguyên ý nghĩa nghiệp vụ hay không: không thiếu bản ghi, không sai giá trị, không vi phạm quan hệ, không bỏ sót cập nhật đồng thời và không tạo tác dụng phụ trùng.

Một migration có thể đạt 100% số bản ghi đã quét nhưng vẫn sai vì:

- Một batch lỗi đã bị đánh dấu hoàn tất.
- Các bản ghi mới tạo sau snapshot chưa được xử lý.
- Dữ liệu nguồn có giá trị null hoặc format không dự kiến.
- Backfill ghi đè cập nhật mới hơn.
- Một phép chuyển đổi đơn vị hoặc timezone sai.
- Dữ liệu target có đủ số hàng nhưng khóa bị ánh xạ nhầm.
- Một số consumer vẫn đọc nguồn cũ nên hành vi hệ thống chưa thực sự chuyển đổi.

Vì vậy, dashboard cần tách progress metrics khỏi correctness metrics và release gate phải đánh giá cả hai.

## 3. Mô hình Expand–Migrate–Contract

Mẫu Expand–Migrate–Contract chia thay đổi phá vỡ tương thích thành các giai đoạn có thể kiểm soát.

### Expand: thêm cấu trúc mới

- Thêm cột, bảng, index hoặc trường mới.
- Giữ cấu trúc cũ để phiên bản ứng dụng hiện tại tiếp tục hoạt động.
- Đặt constraint và default phù hợp với dữ liệu hiện có.
- Kiểm tra migration schema không gây khóa hoặc downtime ngoài dự kiến.
- Triển khai code có thể đọc/ghi theo chiến lược chuyển tiếp.

### Migrate: chuyển dữ liệu và hành vi

- Xác định tập dữ liệu cần chuyển và mốc snapshot.
- Backfill theo batch có giới hạn.
- Theo dõi thay đổi phát sinh sau snapshot bằng dual-write, outbox hoặc CDC.
- Đối chiếu dữ liệu cũ và mới.
- Chuyển reader sang cấu trúc mới theo từng nhóm.
- Theo dõi lỗi, lag, sai lệch và hành vi nghiệp vụ.
- Giữ đường tương thích cũ trong rollback window.

### Contract: loại bỏ cấu trúc cũ

Chỉ thực hiện sau khi có bằng chứng rằng:

- Backfill và đồng bộ thay đổi đã hoàn tất.
- Dữ liệu mới đã qua các phép kiểm tra được yêu cầu.
- Không còn reader/writer cần cấu trúc cũ.
- Job, queue, retry, report và consumer bên ngoài đã được xử lý.
- Rollback window kết thúc hoặc có phương án phục hồi thay thế được chấp nhận.
- Backup/restore và kế hoạch phục hồi đã được xác minh.
- Owner dữ liệu và owner dịch vụ đã phê duyệt.

~~~mermaid
flowchart TD
    A[Expand: thêm cấu trúc mới] --> B[Đóng băng phạm vi và chụp baseline]
    B --> C[Backfill theo batch]
    C --> D[Đồng bộ thay đổi phát sinh]
    D --> E[Đối chiếu và kiểm tra nghiệp vụ]
    E --> F{Dữ liệu đúng và tiến độ bắt kịp?}
    F -->|Không| G[Điều tra, sửa và chạy lại an toàn]
    G --> C
    F -->|Đạt| H[Chuyển reader sang cấu trúc mới]
    H --> I[Quan sát và xác nhận không còn phụ thuộc cũ]
    I --> J{Đủ điều kiện contract?}
    J -->|Không| I
    J -->|Đạt| K[Backup/approval và bỏ cấu trúc cũ]
~~~

Các giai đoạn có thể kéo dài qua nhiều release. Không cần gộp expand, backfill, cutover và contract vào một lần deploy.

## 4. Xác định phạm vi và baseline trước khi migrate

Muốn đo tiến độ và tính đúng, trước hết phải xác định chính xác tập dữ liệu cần chuyển.

### Định nghĩa phạm vi

Ghi rõ:

- Bảng, collection, partition hoặc object prefix liên quan.
- Điều kiện chọn bản ghi, ví dụ tenant, trạng thái hoặc khoảng thời gian.
- Khóa định danh và cách xử lý khóa bị thiếu/trùng.
- Quan hệ với bảng hoặc collection khác.
- Bản ghi đã xóa, soft-delete và dữ liệu lưu trữ lạnh.
- Dữ liệu đang ở trạng thái pending hoặc transaction chưa commit.
- Quy tắc loại trừ và lý do loại trừ.

Nếu phạm vi dựa trên thời gian, cần thống nhất timezone, kiểu timestamp và ranh giới inclusive/exclusive. Nếu phạm vi dựa trên tenant, cần xác định tenant được tạo trong khi migration đang chạy có được đưa vào cùng migration hay đi theo luồng mới.

### Chụp baseline

Baseline là ảnh chụp trạng thái nguồn tại một mốc có thể xác định. Baseline có thể gồm:

- Tổng số bản ghi trong phạm vi.
- Số bản ghi theo trạng thái hoặc partition.
- Min/max khóa hoặc timestamp.
- Tổng hợp các trường quan trọng.
- Checksum theo partition hoặc nhóm khóa.
- Mốc transaction, log sequence number hoặc CDC offset nếu nền tảng hỗ trợ.

Baseline phải gắn với snapshot hoặc watermark rõ ràng. Nếu chỉ chạy COUNT ở hai thời điểm khác nhau trong khi dữ liệu đang thay đổi, chênh lệch có thể phản ánh request mới chứ không phải migration sai.

### Tách dữ liệu nguồn và dữ liệu phát sinh mới

Một cách phổ biến là chụp snapshot tại thời điểm T0, backfill dữ liệu tồn tại ở T0, rồi đồng bộ mọi thay đổi sau T0 bằng change log, outbox hoặc CDC. Nhờ vậy, nhóm có thể xác định chính xác phần dữ liệu nào thuộc backfill và phần nào thuộc luồng thay đổi liên tục.

Nếu không có snapshot hoặc change capture, cần thiết kế cách khóa phạm vi, tạm dừng ghi hoặc lặp lại các lần quét để không bỏ sót bản ghi mới. Cách làm phải phù hợp với mức tải và yêu cầu availability.

## 5. Thiết kế backfill có checkpoint và idempotency

Backfill thường xử lý lượng dữ liệu lớn, vì vậy cần chia thành batch có giới hạn. Không nên dùng một transaction kéo dài hàng giờ nếu có thể tránh.

### Chia batch

Có thể chia theo:

- Khoảng khóa tăng dần.
- Partition hoặc tenant.
- Khoảng thời gian.
- Shard.
- Trang dữ liệu theo keyset pagination.

Ưu tiên phân trang theo khóa ổn định thay vì offset lớn nếu database hỗ trợ tốt hơn. Offset pagination có thể chậm dần và dễ bỏ qua/đọc lặp khi tập dữ liệu thay đổi.

### Checkpoint

Sau mỗi batch thành công, lưu checkpoint để biết lần tiếp theo phải bắt đầu từ đâu. Checkpoint nên ghi:

- Migration ID và version của logic chuyển đổi.
- Phạm vi hoặc partition.
- Khóa cuối cùng đã xử lý.
- Snapshot/CDC watermark liên quan.
- Số bản ghi đọc, ghi, bỏ qua và lỗi.
- Thời điểm cập nhật.
- Trạng thái batch và checksum nếu cần.

Checkpoint phải được cập nhật sau khi kết quả batch đã được ghi bền vững. Nếu ghi checkpoint trước dữ liệu, process crash có thể làm migration bỏ qua phần chưa được ghi. Nếu ghi dữ liệu xong nhưng chưa ghi checkpoint, batch có thể chạy lại; vì vậy thao tác cần idempotent.

### Idempotency

Chạy lại cùng một batch phải không làm dữ liệu sai hoặc nhân đôi. Có thể dùng:

- Upsert theo khóa duy nhất.
- Unique constraint.
- Migration ID và source version.
- Điều kiện cập nhật chỉ khi target chưa có version mới hơn.
- Transaction cho dữ liệu và checkpoint khi cùng nằm trong một database.
- Deduplication record cho tác vụ không thể nằm trong cùng transaction.

Không dựa vào giả định “batch chỉ chạy một lần”. Retry, restart, worker replacement và pipeline resume đều có thể chạy lại.

### Ví dụ logic upsert có kiểm tra version

~~~sql
INSERT INTO customer_profile_new (
    customer_id,
    display_name,
    source_version
)
SELECT
    customer_id,
    normalize_name(legacy_name),
    row_version
FROM customer_legacy
WHERE customer_id > :last_key
  AND customer_id <= :batch_end
ON CONFLICT (customer_id) DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    source_version = EXCLUDED.source_version
WHERE customer_profile_new.source_version
      <= EXCLUDED.source_version;
~~~

Đây là SQL minh họa. Cú pháp và cách biểu diễn version phụ thuộc database. Điều kiện version giúp tránh một bản backfill cũ ghi đè target đã được cập nhật bởi luồng ghi mới hơn.

## 6. Xử lý thay đổi phát sinh trong lúc backfill

Nguồn dữ liệu thường vẫn có request ghi trong lúc migration chạy. Nếu chỉ copy snapshot một lần, các thay đổi sau snapshot có thể không xuất hiện ở target.

Có ba chiến lược phổ biến:

### Tạm dừng ghi (write pause)

Tạm thời chặn hoặc xếp hàng các thao tác ghi trong một cửa sổ ngắn, chạy lần đồng bộ cuối và chuyển sang cấu trúc mới.

Ưu điểm là dễ hiểu và giảm race condition. Hạn chế là tạo downtime hoặc giảm khả năng ghi, nên chỉ phù hợp khi cửa sổ gián đoạn được chấp nhận.

### Dual-write

Ứng dụng ghi vào cả cấu trúc cũ và mới trong giai đoạn chuyển tiếp. Cách này giúp target nhận thay đổi mới trong khi backfill xử lý dữ liệu lịch sử.

Rủi ro là một lần ghi có thể thành công ở nguồn cũ nhưng thất bại ở target, hoặc ngược lại. Nếu hai nơi không cùng transaction, cần outbox, retry, reconciliation và cách xử lý partial failure. Không nên chỉ ghi hai câu lệnh độc lập rồi giả định chúng luôn cùng thành công.

### Change Data Capture (CDC)

CDC đọc transaction log hoặc change stream của nguồn và áp dụng thay đổi sang target. Nó có thể giúp giữ target bắt kịp mà không cần request path ghi trực tiếp vào hai cấu trúc.

Cần theo dõi:

- Vị trí log/offset đã đọc.
- Vị trí đã áp dụng thành công.
- Replication lag.
- Thứ tự thay đổi theo khóa hoặc partition.
- Xử lý transaction nhiều bản ghi.
- Delete, tombstone và schema change.
- Khả năng replay sau lỗi.

CDC không tự bảo đảm logic chuyển đổi đúng. Nếu mapping sai hoặc consumer áp dụng event không đúng thứ tự, target vẫn có thể sai dù lag bằng 0.

### Kết hợp snapshot và CDC

Một mẫu thường dùng:

1. Ghi nhận snapshot tại T0 và vị trí log tương ứng.
2. Bắt đầu capture thay đổi từ vị trí đó.
3. Backfill snapshot theo batch.
4. Áp dụng các thay đổi sau T0 theo thứ tự.
5. Theo dõi lag cho đến khi target bắt kịp.
6. Thực hiện đối chiếu cuối cùng và cutover.

Cần bảo đảm không có khoảng trống giữa snapshot và change stream. Cơ chế cụ thể phụ thuộc database và công cụ CDC.

## 7. Kiểm tra số lượng bản ghi

COUNT là phép kiểm tra đơn giản và hữu ích, nhưng không đủ để chứng minh dữ liệu đúng.

Có thể so sánh:

- Tổng số bản ghi trong phạm vi.
- Số bản ghi theo partition/tenant/ngày.
- Số bản ghi theo trạng thái.
- Số khóa duy nhất.
- Số bản ghi null ở các trường bắt buộc.
- Số bản ghi bị loại trừ theo quy tắc.

Ví dụ:

~~~sql
SELECT status, COUNT(*)
FROM customer_legacy
GROUP BY status
ORDER BY status;

SELECT status, COUNT(*)
FROM customer_profile_new
GROUP BY status
ORDER BY status;
~~~

Hai kết quả có thể không giống trực tiếp nếu schema hoặc cách phân loại trạng thái đã thay đổi. Khi đó cần ánh xạ trạng thái cũ sang trạng thái mới rồi so sánh theo cùng một định nghĩa nghiệp vụ.

### Kiểm tra theo partition

Tổng số lượng bằng nhau có thể che giấu lỗi phân phối. Ví dụ, partition A thiếu 100 bản ghi nhưng partition B dư 100 bản ghi thì tổng vẫn bằng nhau. Vì vậy, nên đối chiếu theo các nhóm độc lập như tenant, ngày, region hoặc hash bucket.

## 8. Kiểm tra khóa, quan hệ và tính toàn vẹn

Ngoài số lượng, cần xác minh cấu trúc quan hệ:

- Mỗi khóa nguồn có target tương ứng.
- Không có khóa target trùng ngoài quy tắc cho phép.
- Foreign key hoặc quan hệ tham chiếu không bị mồ côi.
- Quan hệ một-nhiều và nhiều-nhiều được giữ đúng.
- Soft-delete và trạng thái archive được ánh xạ đúng.
- Unique constraint và business key được bảo toàn.
- Thứ tự hoặc sequence number không bị thay đổi sai.

Ví dụ kiểm tra bản ghi nguồn chưa có target:

~~~sql
SELECT s.customer_id
FROM customer_legacy s
LEFT JOIN customer_profile_new t
  ON t.customer_id = s.customer_id
WHERE t.customer_id IS NULL;
~~~

Truy vấn trên cần dùng cùng snapshot hoặc watermark nếu nguồn vẫn đang thay đổi. Nếu không, một bản ghi vừa được tạo sau snapshot có thể xuất hiện ở source nhưng chưa đến target và bị tính nhầm là thiếu.

### Referential integrity

Có thể kiểm tra các quan hệ như order.customer_id phải tồn tại trong customer_profile_new. Nếu migration thay đổi khóa, cần đối chiếu bảng ánh xạ source ID sang target ID và xác minh mọi quan hệ tham chiếu đều dùng đúng khóa mới.

## 9. Kiểm tra giá trị bằng checksum và tổng hợp

COUNT chỉ kiểm tra số lượng. Checksum hoặc hash giúp phát hiện khác biệt nội dung.

### Hash theo bản ghi

Có thể chuẩn hóa các trường cần so sánh, chuyển về biểu diễn ổn định rồi tính hash cho mỗi khóa. So sánh hash source và target để tìm bản ghi khác nhau.

Cần chuẩn hóa:

- Null và chuỗi rỗng.
- Unicode normalization.
- Định dạng ngày giờ và timezone.
- Decimal scale và rounding.
- Thứ tự trường và biểu diễn JSON.
- Giá trị mặc định và trường không còn dùng.

Nếu không chuẩn hóa, hai giá trị tương đương về nghiệp vụ có thể tạo hash khác nhau; ngược lại, bỏ qua một trường quan trọng có thể làm hash bỏ sót lỗi.

### Hash theo partition

Thay vì so sánh từng bản ghi trên toàn bộ dữ liệu, có thể tạo checksum theo nhóm khóa, partition hoặc khoảng thời gian. Khi một nhóm lệch, thu hẹp xuống các batch hoặc key cụ thể.

Checksum tổng thể không cho biết bản ghi nào sai. Cần giữ khả năng drill down để điều tra.

### Tổng hợp nghiệp vụ

Một số phép kiểm tra hữu ích hơn hash thuần:

- Tổng số dư hoặc tổng giá trị đơn hàng.
- Tổng số lượng theo trạng thái.
- Min/max timestamp.
- Số bản ghi theo loại tiền tệ hoặc vùng.
- Tổng số item trong mỗi order.
- Số giao dịch đã hoàn tất, hủy hoặc hoàn tiền.

Tổng hợp nghiệp vụ có thể phát hiện lỗi chuyển đổi đơn vị, rounding hoặc ánh xạ trạng thái mà row count không phát hiện.

## 10. Kiểm tra quy tắc chuyển đổi nghiệp vụ

Một migration có thể giữ đủ số bản ghi nhưng thay đổi ý nghĩa dữ liệu sai.

Ví dụ:

- Chuyển thời gian local sang UTC nhưng áp dụng sai timezone.
- Chuyển đơn vị tiền tệ hoặc độ chính xác decimal không đúng.
- Chuẩn hóa tên nhưng loại bỏ ký tự hợp lệ.
- Gộp nhiều trạng thái cũ vào một trạng thái mới không đúng điều kiện.
- Thay đổi khóa nhưng ánh xạ nhầm tenant.
- Chuyển null thành chuỗi rỗng dù hai giá trị có ý nghĩa khác nhau.
- Tính lại giá trị dẫn xuất từ dữ liệu nguồn đã thay đổi.

Cần mô tả mapping như một hợp đồng có version. Mỗi rule cần ví dụ đầu vào/đầu ra, trường hợp biên, null handling, rounding, timezone và cách xử lý giá trị không hợp lệ.

### Kiểm thử mapping

Nên kết hợp:

- Unit test cho hàm chuyển đổi.
- Golden test với tập input/output đã được review.
- Property-based test cho miền giá trị rộng.
- Boundary test cho null, số âm, cực đại, Unicode và timestamp.
- Integration test trên bản sao dữ liệu đại diện.
- Business reconciliation với owner nghiệp vụ.

Không nên để migration script tự định nghĩa quy tắc nghiệp vụ mà không có owner xác nhận.

## 11. Shadow read và so sánh kết quả

Shadow read là cách đọc cấu trúc mới song song với đường đọc chính để so sánh kết quả mà không dùng target làm câu trả lời cho người dùng trong giai đoạn đầu.

Một luồng điển hình:

1. Request thật được xử lý bằng reader cũ.
2. Ứng dụng hoặc tác vụ nền thực hiện truy vấn tương đương trên cấu trúc mới.
3. Kết quả mới được so sánh với kết quả cũ.
4. Chênh lệch được ghi metric/log có kiểm soát.
5. Không trả kết quả shadow cho client cho đến khi gate cho phép.

Shadow read giúp phát hiện khác biệt trong query, join, mapping, sorting và filter. Cần giới hạn tỷ lệ và tải để tránh làm database quá tải. Không log toàn bộ dữ liệu nhạy cảm; chỉ ghi khóa tham chiếu và loại sai lệch cần thiết.

Nếu hai cấu trúc có semantics khác nhau, cần xây dựng phép so sánh theo nghiệp vụ thay vì so sánh JSON byte-for-byte.

## 12. Reconciliation: tìm và sửa sai lệch

Reconciliation là quá trình so sánh hai trạng thái dữ liệu và xác định cách xử lý chênh lệch.

Một quy trình reconciliation:

1. Xác định snapshot/watermark dùng để so sánh.
2. Chia dữ liệu theo partition hoặc key range.
3. So sánh count, key set, checksum và aggregate.
4. Phân loại sai lệch: thiếu, thừa, khác giá trị, sai quan hệ hoặc khác trạng thái.
5. Xác định nguồn chuẩn cho từng loại sai lệch.
6. Tạo correction batch có idempotency.
7. Chạy lại kiểm tra sau correction.
8. Lưu kết quả và người phê duyệt.

Không nên tự động ghi đè mọi target bằng source mà chưa xác định nguồn chuẩn. Trong lúc migration, target có thể đã nhận cập nhật mới hơn source snapshot. Correction cần dựa trên version, timestamp hoặc transaction ordering để tránh đưa dữ liệu lùi về trạng thái cũ.

### Phân loại sai lệch

| Loại sai lệch | Ví dụ | Hướng xử lý |
|---|---|---|
| Missing | Source có key nhưng target không có | Xác định snapshot/CDC gap rồi backfill lại |
| Extra | Target có key không thuộc phạm vi | Kiểm tra dữ liệu mới, duplicate hoặc scope sai |
| Value mismatch | Cùng key nhưng giá trị khác | Kiểm tra mapping, version và cập nhật đồng thời |
| Duplicate | Một business key có nhiều target | Xác định quy tắc dedup và giữ bản chuẩn |
| Orphan reference | Quan hệ trỏ đến key không tồn tại | Sửa thứ tự migrate hoặc bảng ánh xạ |
| State mismatch | Trạng thái nghiệp vụ khác | Review rule mapping với owner nghiệp vụ |

## 13. Đo tiến độ và độ trễ đồng bộ

Một dashboard migration cần cho biết cả công việc đã làm và phần thay đổi còn chưa áp dụng.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| migration_rows_scanned_total | Số bản ghi đã quét |
| migration_rows_written_total | Số bản ghi đã ghi vào target |
| migration_rows_skipped_total | Số bản ghi bỏ qua theo rule |
| migration_rows_failed_total | Số bản ghi/batch lỗi |
| migration_batches_completed | Số batch hoàn tất |
| migration_checkpoint_key | Vị trí backfill đã xác nhận |
| migration_backfill_lag | Khoảng cách giữa source range và checkpoint |
| cdc_source_position | Vị trí log change source |
| cdc_applied_position | Vị trí thay đổi đã áp dụng vào target |
| cdc_lag_seconds | Độ trễ áp dụng thay đổi |
| migration_mismatch_total | Số sai lệch được phát hiện |
| migration_reconciliation_pending | Số sai lệch chưa xử lý |
| migration_last_success_timestamp | Thời điểm batch/đợt đồng bộ thành công gần nhất |

Không nên chỉ dùng phần trăm hoàn thành. Một migration báo 99% có thể bị kẹt ở 1% bản ghi khó xử lý hoặc đang lỗi liên tục. Cần xem tốc độ tiến triển, tuổi của checkpoint, số lỗi, lag và thời gian dự kiến còn lại.

### Tốc độ và ETA

ETA có thể ước lượng từ số bản ghi còn lại chia cho throughput gần đây, nhưng chỉ đáng tin khi tốc độ ổn định. Cần xem riêng các batch nặng, lock contention, throttling, retry và giờ cao điểm.

Nếu tốc độ xử lý giảm, cần tìm nguyên nhân trước khi tăng worker. Tăng concurrency có thể làm database quá tải, khiến cả workload production và migration chậm hơn.

### Watermark

Watermark là mốc tiến độ cho biết dữ liệu đến đâu đã được xử lý. Có thể dùng khóa cuối cùng, timestamp, log sequence number hoặc CDC offset.

Watermark phải biểu diễn phần dữ liệu đã hoàn tất an toàn, không chỉ phần đã đọc. Với xử lý song song, không được đẩy watermark vượt qua batch trước còn chưa commit. Nếu các batch hoàn tất không theo thứ tự, cần lưu trạng thái từng partition/range và tính watermark liên tục an toàn.

## 14. Kiểm soát consistency khi cutover

Trước cutover, target cần bắt kịp source đến một mốc xác định. Một quy trình có thể:

1. Giảm hoặc chặn ghi vào đường cũ trong một khoảng ngắn nếu cần.
2. Chờ các transaction đang chạy hoàn tất.
3. Ghi nhận final source watermark.
4. Chờ CDC/outbox áp dụng đến watermark đó.
5. Chạy reconciliation cuối cùng cho phạm vi cần thiết.
6. Xác nhận target đạt điều kiện correctness.
7. Chuyển reader/writer sang cấu trúc mới.
8. Theo dõi lỗi và chênh lệch sau cutover.

Nếu không thể dừng ghi, cần một protocol chuyển đổi không có khoảng trống: dual-write hoặc CDC phải tiếp tục hoạt động xuyên suốt và có cách xác định điểm chuyển đổi. Không nên chuyển reader dựa trên một phép đo lag gần 0 mà không xác định mốc cuối cùng.

### Replica lag và read consistency

Nếu dữ liệu được đọc từ replica, cần kiểm tra replica đã áp dụng đến watermark cần thiết. Một query chạy trên primary có thể thấy dữ liệu mới trong khi read replica vẫn còn chậm. Điều này có thể làm kiểm tra migration báo sai hoặc khiến người dùng thấy dữ liệu cũ sau cutover.

## 15. Tiêu chí cho phép bỏ cấu trúc cũ

Bỏ cấu trúc cũ là bước không dễ đảo ngược. Cần có gate rõ ràng, có thể kiểm tra và được owner phê duyệt.

### Gate dữ liệu

- Backfill đã hoàn tất trên toàn bộ phạm vi.
- Mọi batch lỗi đã được xử lý hoặc có ngoại lệ được phê duyệt.
- Count và key coverage đạt theo snapshot/watermark.
- Checksum/aggregate và business invariant đạt ngưỡng.
- Không còn sai lệch chưa giải quyết vượt mức chấp nhận.
- CDC/outbox lag bằng hoặc dưới ngưỡng đã định tại final watermark.
- Dữ liệu mới đã được đọc và sử dụng thành công trong thời gian quan sát.

### Gate hành vi

- Reader chính đã chuyển sang cấu trúc mới.
- Không còn writer chỉ cập nhật cấu trúc cũ.
- Shadow-read mismatch ở mức chấp nhận được hoặc đã kết thúc theo kế hoạch.
- Report, scheduler, worker, retry và DLQ đã chuyển đổi.
- Không còn consumer bên ngoài cần cấu trúc cũ.
- Không có lỗi nghiệp vụ tăng bất thường sau cutover.

### Gate vận hành và phục hồi

- Dashboard và alert có thể phát hiện sai lệch.
- Có backup/snapshot và đã kiểm tra khả năng restore theo yêu cầu.
- Rollback window đã kết thúc hoặc có phương án forward recovery được chấp thuận.
- Owner dữ liệu, owner dịch vụ và người phê duyệt đã xác nhận.
- Kế hoạch drop có thời điểm, phạm vi và bước xác minh sau thực hiện.
- Có kế hoạch xử lý nếu DDL drop thất bại hoặc bị gián đoạn.

Không nên dùng một ngưỡng chung như “count bằng nhau” hoặc “CDC lag bằng 0” làm điều kiện duy nhất. Gate cần dựa trên snapshot, semantics của dữ liệu và yêu cầu nghiệp vụ.

## 16. Thực hiện contract an toàn

Trước khi xóa cột/bảng/index cũ:

1. Xác minh không còn truy vấn đọc hoặc ghi cấu trúc cũ.
2. Kiểm tra query log, telemetry, dependency map và code search trong phạm vi phù hợp.
3. Tắt hoặc loại đường tương thích cũ trong một release riêng nếu có thể.
4. Theo dõi một khoảng thời gian để phát hiện consumer chưa biết.
5. Chụp backup/snapshot theo chính sách.
6. Review tác động DDL: lock, rewrite, thời gian thực thi và replication.
7. Thực hiện drop trong cửa sổ vận hành phù hợp.
8. Xác minh ứng dụng, report, worker và migration monitor vẫn hoạt động.
9. Lưu audit và kết quả sau contract.

### Drop có thể ảnh hưởng production như thế nào?

Một lệnh ALTER TABLE DROP COLUMN có thể cần lock hoặc gây tác động lớn tùy database, kích thước bảng và phiên bản. Drop index có thể làm query chậm nếu query plan phụ thuộc index đó. Xóa bảng có thể ảnh hưởng view, trigger, stored procedure, report hoặc consumer chưa được inventory.

Cần đọc kế hoạch thực thi và tài liệu database đang dùng. Có thể cần tách bước bỏ constraint, index, view và column thành các migration riêng để giảm thời gian lock và dễ quan sát.

### Thu hồi code cũ trước hay schema cũ trước?

Một cách thường an toàn là deploy code không còn đọc/ghi schema cũ trước, quan sát xác nhận, rồi mới drop schema. Nếu drop schema trước, một instance cũ còn chạy trong rolling update hoặc rollback có thể lỗi ngay.

## 17. Rollback và phục hồi trong giai đoạn migration

Trong Expand và Migrate, rollback thường khả thi hơn vì cấu trúc cũ vẫn còn. Tuy nhiên, dữ liệu đã được ghi vào target hoặc thay đổi theo format mới có thể làm rollback phức tạp.

Cần phân biệt:

- **Rollback ứng dụng:** đưa code về phiên bản trước.
- **Rollback cấu hình:** khôi phục mapping hoặc feature flag.
- **Data compensation:** sửa hoặc bù các thay đổi nghiệp vụ đã phát sinh.
- **Restore:** phục hồi từ backup/snapshot khi dữ liệu bị hỏng.
- **Forward fix:** sửa tiếp theo hướng tiến lên khi không thể đảo ngược an toàn.

Không phải migration nào cũng có thể chạy down migration. Nếu dữ liệu mới đã hợp nhất hoặc làm mất thông tin, quay lại schema cũ có thể không khôi phục được dữ liệu gốc.

### Recovery plan

Trước khi chạy migration, xác định:

- Điểm dừng an toàn.
- Cách resume từ checkpoint.
- Cách chạy lại batch idempotent.
- Cách phát hiện và sửa sai lệch.
- Backup/snapshot cần thiết.
- Thời gian phục hồi mục tiêu.
- Người chịu trách nhiệm quyết định rollback hoặc forward fix.

Không nên drop cấu trúc cũ trước khi nhóm xác nhận recovery plan đã được thử nghiệm ở mức phù hợp.

## 18. Ví dụ: chuyển legacy_code sang canonical_code

Giả sử bảng customer có cột legacy_code. Phiên bản mới muốn dùng canonical_code với quy tắc chuẩn hóa khác.

### Giai đoạn Expand

- Thêm canonical_code và index cần thiết.
- Giữ legacy_code.
- Deploy code có thể đọc canonical_code nếu có, nếu không thì fallback legacy_code.
- Ghi nhận source version cho mỗi bản ghi để kiểm soát cập nhật.

### Giai đoạn Backfill

- Chụp baseline và snapshot T0.
- Chia customer theo khoảng customer_id.
- Chuyển legacy_code sang canonical_code bằng hàm normalize đã được kiểm thử.
- Lưu checkpoint sau mỗi batch commit.
- Bắt các thay đổi mới qua outbox/CDC hoặc dual-write.
- Giới hạn batch size và concurrency để không làm database quá tải.

### Giai đoạn Verify

- So sánh count theo tenant và partition.
- Kiểm tra mọi customer có canonical_code theo quy tắc bắt buộc.
- Tính checksum theo customer_id sau khi chuẩn hóa.
- Kiểm tra duplicate canonical_code nếu business key phải duy nhất.
- So sánh số lượng null, invalid và collision.
- Shadow-read truy vấn theo legacy_code và canonical_code.
- Đối chiếu báo cáo và luồng nghiệp vụ với owner dữ liệu.
- Xác nhận CDC đã áp dụng đến final watermark.

### Giai đoạn Cutover

- Chuyển reader sang canonical_code.
- Theo dõi fallback về legacy_code; mục tiêu là không còn fallback trong cửa sổ quan sát.
- Chuyển writer sang canonical_code và xác minh không còn cập nhật chỉ legacy_code.
- Giữ legacy_code trong rollback window.

### Giai đoạn Contract

Sau khi các gate đạt:

- Xác nhận không còn code, job hoặc report dùng legacy_code.
- Kiểm tra backup và restore plan.
- Drop index/cột cũ theo kế hoạch database.
- Chạy smoke test và business reconciliation sau drop.
- Lưu kết quả migration, phê duyệt và thời điểm hoàn tất.

Nếu phát hiện một report cũ vẫn đọc legacy_code, dừng contract, cập nhật report rồi tiếp tục quan sát. Không bỏ qua consumer chỉ vì request path chính đã chuyển đổi.

## 19. Những lỗi thường gặp

- **Xem 100% backfill là dữ liệu đúng:** tiến độ không chứng minh nội dung và quan hệ chính xác.
- **So sánh count ở hai thời điểm không cùng snapshot:** request mới tạo chênh lệch giả.
- **Chỉ kiểm tra tổng count:** sai lệch giữa partition có thể triệt tiêu nhau.
- **Không theo dõi thay đổi đồng thời:** bản ghi mới hoặc update sau snapshot bị bỏ sót.
- **Backfill ghi đè dữ liệu mới hơn:** không có version hoặc điều kiện cập nhật.
- **Checkpoint trước khi commit dữ liệu:** restart khiến một đoạn bị bỏ qua.
- **Không có idempotency:** retry tạo bản ghi trùng hoặc tác dụng phụ lặp.
- **Dual-write không reconciliation:** một phía lỗi nhưng hệ thống không phát hiện.
- **CDC lag thấp nhưng có gap:** vị trí bắt đầu capture hoặc transaction ordering sai.
- **Không kiểm tra business invariant:** dữ liệu đủ số lượng nhưng sai ý nghĩa.
- **Chỉ test dữ liệu mẫu:** không phát hiện edge case trong dữ liệu lịch sử.
- **Bỏ qua queue, retry và DLQ:** payload cũ vẫn có thể quay lại sau contract.
- **Drop schema trước khi ngừng reader/writer cũ:** instance hoặc job còn chạy bị lỗi.
- **Không thử restore:** backup tồn tại nhưng không chắc phục hồi được.
- **Không có owner phê duyệt:** quyết định phá hủy cấu trúc dựa trên tín hiệu kỹ thuật chưa đủ.

## 20. Checklist xác minh trước khi bỏ cấu trúc cũ

### Phạm vi và tiến độ

- [ ] Phạm vi dữ liệu và điều kiện loại trừ được tài liệu hóa.
- [ ] Baseline gắn với snapshot/watermark rõ ràng.
- [ ] Batch và checkpoint có thể resume.
- [ ] Tổng số đọc, ghi, bỏ qua và lỗi được theo dõi.
- [ ] CDC/outbox lag và vị trí áp dụng được theo dõi.
- [ ] Không còn batch lỗi hoặc batch chưa xác định trạng thái.

### Tính đúng

- [ ] Row count và key coverage được đối chiếu theo partition.
- [ ] Không có duplicate hoặc orphan ngoài quy tắc cho phép.
- [ ] Checksum/aggregate đạt theo chuẩn hóa đã định.
- [ ] Business invariant và quy tắc mapping được owner xác nhận.
- [ ] Shadow read mismatch được xử lý.
- [ ] Reconciliation cuối cùng dùng cùng snapshot/watermark.
- [ ] Cập nhật đồng thời không bị bỏ sót hoặc ghi đè.

### Consumer và hành vi

- [ ] Reader đã chuyển sang cấu trúc mới.
- [ ] Writer không còn chỉ ghi cấu trúc cũ.
- [ ] Job, scheduler, report, queue, retry và DLQ đã được xử lý.
- [ ] Consumer ngoài tổ chức đã được xác nhận hoặc hết thời hạn hỗ trợ.
- [ ] Không còn fallback ngoài ngưỡng được chấp nhận.

### Contract và phục hồi

- [ ] Rollback window đã kết thúc hoặc có phương án forward recovery.
- [ ] Backup/snapshot và restore đã được xác minh.
- [ ] DDL impact, lock và replication đã được đánh giá.
- [ ] Kế hoạch drop có người thực hiện và người phê duyệt.
- [ ] Smoke test và reconciliation sau drop đã được chuẩn bị.
- [ ] Kết quả, exception và quyết định được lưu audit.

## Kết luận

Trước khi bỏ cấu trúc cũ, cần chứng minh cả tiến độ lẫn tính đúng của migration. Tiến độ cho biết phạm vi đã được xử lý đến đâu; đối chiếu count, key, checksum, quan hệ và business invariant cho biết dữ liệu có đúng hay không; CDC watermark và reconciliation cho biết các thay đổi phát sinh đã được đồng bộ; telemetry reader/writer cho biết còn thành phần nào phụ thuộc đường cũ.

Chỉ contract khi dữ liệu mới đã được xác minh trên cùng snapshot hoặc watermark, các consumer đã chuyển đổi, sai lệch được xử lý, rollback/recovery được đánh giá và owner phê duyệt. Việc tách expand, migrate và contract thành các bước có gate giúp giảm rủi ro mất dữ liệu, giữ khả năng phục hồi và làm cho thay đổi schema có thể quan sát, kiểm tra và lặp lại.

