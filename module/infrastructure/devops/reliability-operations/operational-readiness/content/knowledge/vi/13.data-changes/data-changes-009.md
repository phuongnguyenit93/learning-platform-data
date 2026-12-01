# Xác minh kết quả migration trước khi kết thúc giai đoạn theo dõi

Một migration có thể chạy hết các bước và trả về trạng thái thành công nhưng dữ liệu sau chuyển đổi vẫn sai. Có thể một nhóm bản ghi bị bỏ sót, quan hệ khóa ngoại không còn đúng, giá trị được ánh xạ sai, luồng ghi mới vẫn tạo dữ liệu ở schema cũ hoặc tác vụ backfill chưa xử lý hết các bản ghi đến muộn. Nếu kết thúc giai đoạn theo dõi ngay khi job báo hoàn tất, những lỗi này có thể chỉ xuất hiện khi người dùng thực hiện một hành trình hiếm gặp hoặc khi hệ thống chạy báo cáo, đối soát và tác vụ nền.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Xác minh kết quả migration trước khi kết thúc giai đoạn theo dõi giúp chứng minh dữ liệu đã chuyển đổi đúng, ứng dụng đang sử dụng dữ liệu mới ổn định và các rủi ro còn lại đã được xử lý hoặc chấp nhận có chủ đích.

Bài học này trình bày cách xác định tiêu chí hoàn tất migration, kiểm tra tính toàn vẹn kỹ thuật và nghiệp vụ, đối soát nguồn với đích, theo dõi backfill/CDC/dual-write, đánh giá hành vi sau cutover, xác định thời gian theo dõi và quyết định kết thúc dựa trên bằng chứng. Mục tiêu là tạo ra một quyết định có thể kiểm tra lại: tiếp tục theo dõi, mở rộng cutover, sửa lỗi, rollback hoặc kết thúc giai đoạn theo dõi.

## 1. Vì sao trạng thái job thành công chưa đủ?

Migration thường gồm nhiều công đoạn: chuẩn bị schema, chuyển dữ liệu, backfill, đồng bộ thay đổi phát sinh trong lúc chuyển, đổi luồng đọc/ghi và dọn cấu trúc cũ. Một công cụ migration có thể xác nhận các câu lệnh đã chạy mà không xác nhận toàn bộ ý nghĩa nghiệp vụ của dữ liệu.

Ví dụ:

- Job báo đã chuyển 1 triệu bản ghi nhưng nguồn có 1.002.000 bản ghi thuộc phạm vi migration.
- Tổng số bản ghi nguồn và đích bằng nhau nhưng hai bản ghi bị thiếu đã được thay bằng hai bản ghi trùng.
- Cột tiền tệ được chuyển đúng kiểu dữ liệu nhưng giá trị được hiểu sai đơn vị, ví dụ đồng thay vì nghìn đồng.
- Backfill hoàn tất tại thời điểm T1 nhưng các cập nhật phát sinh từ T1 tới cutover chưa được áp dụng đầy đủ.
- Bản ghi cha đã chuyển nhưng tham chiếu tới object hoặc bản ghi con chưa có ở hệ thống đích.
- Ứng dụng mới đọc schema mới nhưng worker cũ vẫn ghi schema cũ.
- Dữ liệu được chuyển chính xác nhưng truy vấn sau cutover chậm hơn nhiều, làm SLO bị vi phạm.
- Dashboard không có lỗi vì chỉ theo dõi API chính, trong khi báo cáo cuối ngày hoặc tác vụ đối soát bị lỗi.

Do đó, cần phân biệt:

- **Migration execution:** các bước chuyển đổi đã chạy theo kế hoạch.
- **Data validation:** dữ liệu đích đáp ứng quy tắc cấu trúc, tính toàn vẹn và nghiệp vụ.
- **Application validation:** các chức năng đọc/ghi dữ liệu mới hoạt động đúng.
- **Operational validation:** hiệu năng, cảnh báo, tác vụ nền, backup và quy trình vận hành ổn định.
- **Migration exit:** các điều kiện đã được đáp ứng, có người chịu trách nhiệm ký xác nhận và quyết định kết thúc theo dõi.

Chỉ kết thúc giai đoạn theo dõi khi các lớp xác minh phù hợp với phạm vi migration đều có bằng chứng.

## 2. Xác định phạm vi và tiêu chí thành công trước migration

Không thể đánh giá kết quả một cách khách quan nếu tiêu chí chỉ được đặt ra sau khi thấy dữ liệu đích. Trước khi chạy migration, hãy ghi nhận phạm vi, quy tắc chuyển đổi, baseline và ngưỡng chấp nhận.

### Xác định phạm vi dữ liệu

Ghi rõ:

- Hệ thống nguồn, hệ thống đích, database/schema/table hoặc object collection liên quan.
- Tenant, region, partition, loại bản ghi và khoảng thời gian nằm trong phạm vi.
- Bộ lọc loại trừ, trạng thái bản ghi và quy tắc xử lý dữ liệu đã xóa.
- Quan hệ giữa bảng, event, file, metadata và dữ liệu tham chiếu.
- Phiên bản schema nguồn/đích và phiên bản ứng dụng tương thích.
- Thời điểm chụp baseline và cách xử lý dữ liệu tiếp tục thay đổi trong migration.
- Owner của dữ liệu, owner ứng dụng và người phê duyệt kết quả.

Phải xác định rõ phạm vi bằng điều kiện có thể lặp lại. Nếu nguồn có dữ liệu thay đổi liên tục, cần ghi mốc snapshot, watermark, log position hoặc cơ chế xác định tập bản ghi thuộc migration.

### Viết tiêu chí thành công có thể đo

Tiêu chí nên bao gồm nhiều lớp:

| Nhóm | Ví dụ tiêu chí |
|---|---|
| Phạm vi | Tất cả partition/tenant/bảng nằm trong scope đã được xử lý |
| Độ đầy đủ | Không còn bản ghi đủ điều kiện bị thiếu ở đích |
| Tính duy nhất | Không phát sinh duplicate theo khóa nghiệp vụ |
| Tính toàn vẹn | Quan hệ, constraint và tham chiếu hợp lệ |
| Quy tắc chuyển đổi | Giá trị sau mapping đúng với quy tắc đã duyệt |
| Đồng bộ thay đổi | CDC/replication lag về ngưỡng mục tiêu và không còn khoảng trống |
| Ứng dụng | Luồng đọc/ghi quan trọng đạt kiểm tra nghiệp vụ |
| Hiệu năng | Latency, throughput, error rate và saturation đáp ứng SLO |
| Tác vụ nền | Scheduler, worker, report và reconciliation hoàn tất đúng |
| Khả năng phục hồi | Backup, restore và phương án rollback/forward-fix còn khả thi |
| Vận hành | Dashboard, alert, runbook, owner và escalation đã sẵn sàng |

Mỗi tiêu chí cần có cách đo, ngưỡng, nguồn bằng chứng, người xác minh và hành động khi không đạt. Tránh tiêu chí mơ hồ như “dữ liệu có vẻ đúng” hoặc “hệ thống chạy ổn”.

### Phân biệt zero tolerance và sai lệch được chấp nhận

Một số loại dữ liệu không được phép sai lệch, chẳng hạn payment ledger, số dư, quyền truy cập hoặc định danh chính. Một số dữ liệu dẫn xuất có thể chấp nhận độ trễ hoặc sai lệch tạm thời nếu đã được phê duyệt.

Với mọi ngoại lệ, ghi:

- Loại dữ liệu và số lượng/giá trị sai lệch.
- Nguyên nhân đã biết hoặc giả thuyết đang điều tra.
- Tác động tới người dùng, báo cáo và nghĩa vụ nghiệp vụ.
- Biện pháp khắc phục hoặc đối soát.
- Người chấp nhận rủi ro và thời hạn xử lý.

Không tự đặt ngưỡng sai lệch sau khi migration đã chạy để làm cho kết quả có vẻ đạt. Ngưỡng phải được thống nhất bởi data owner và service owner trước khi dùng làm tiêu chí exit.

## 3. Lập baseline và chuẩn bị phương pháp đối soát

Baseline là dữ liệu và chỉ số tham chiếu trước khi chuyển đổi. Baseline đủ tốt giúp phân biệt sai lệch do migration với thay đổi hợp lệ của nghiệp vụ trong lúc hệ thống tiếp tục hoạt động.

### Baseline dữ liệu

Thu thập theo cùng phạm vi và cùng mốc thời gian:

- Số lượng bản ghi theo bảng, tenant, partition và trạng thái.
- Tổng số hoặc tổng giá trị của các trường nghiệp vụ quan trọng.
- Phân bố theo loại, trạng thái, ngày tạo và khoảng thời gian.
- Số lượng khóa duy nhất, bản ghi trùng và bản ghi không hợp lệ.
- Số lượng bản ghi không có quan hệ cha/con hợp lệ.
- Tổng số object/file và metadata tham chiếu.
- Checkpoint, sequence, log position hoặc watermark.
- Các bản ghi đã xóa, bị ẩn hoặc nằm ngoài phạm vi.

Đối với dữ liệu tài chính, số lượng bản ghi không đủ. Cần đối chiếu tổng tiền theo loại tiền, trạng thái, tài khoản hoặc khoảng thời gian, đồng thời kiểm tra ledger cân bằng theo quy tắc nghiệp vụ.

### Baseline vận hành

Ghi nhận trạng thái trước migration:

- Request rate, throughput và latency p50/p95/p99.
- Error rate theo endpoint và loại lỗi.
- CPU, memory, disk I/O, connection pool và network.
- Query latency, lock wait, replication lag và cache hit rate.
- Queue depth, tuổi message cũ nhất, retry và dead-letter count.
- Tỷ lệ thành công của job định kỳ, report và reconciliation.
- SLI/SLO và error budget đang sử dụng.

Baseline vận hành giúp nhận biết migration làm tăng tải, thay đổi query plan hoặc gây lỗi ở một chức năng ít được sử dụng.

### Chọn phương pháp đối soát

Có thể kết hợp:

- **Count comparison:** so sánh số lượng theo phạm vi và phân nhóm.
- **Aggregate comparison:** so sánh tổng tiền, tổng số lượng, min/max hoặc thống kê nghiệp vụ.
- **Key reconciliation:** so sánh tập khóa nguồn và đích để tìm missing/extra.
- **Field-level validation:** so sánh giá trị sau mapping theo quy tắc chuyển đổi.
- **Checksum/hash:** phát hiện khác biệt nội dung trên các tập dữ liệu đã chuẩn hóa.
- **Referential integrity:** kiểm tra quan hệ và tham chiếu giữa các tập dữ liệu.
- **Sampling:** kiểm tra mẫu có phân tầng theo loại, tenant, trạng thái và thời gian.
- **Business scenario testing:** thực hiện hành trình người dùng trên dữ liệu đã chuyển.

Sampling hữu ích để phát hiện lỗi nhưng không chứng minh toàn bộ dữ liệu không có sai lệch. Với dữ liệu critical, cần kiểm tra đầy đủ hoặc dùng đối soát có thể chứng minh phạm vi đã bao phủ.

## 4. Xác minh tính đầy đủ và tính duy nhất

### So sánh số lượng theo nhóm

So sánh tổng số bản ghi có thể che giấu sai lệch giữa các nhóm. Ví dụ, thiếu 100 đơn hàng ở một tenant nhưng thừa 100 đơn ở tenant khác vẫn tạo ra tổng số bằng nhau.

Hãy phân nhóm theo các chiều có ý nghĩa:

- Tenant/customer/account.
- Region hoặc partition.
- Ngày tạo, tháng, kỳ kế toán.
- Trạng thái nghiệp vụ.
- Loại giao dịch hoặc loại tài sản.
- Nguồn phát sinh hoặc phiên bản schema.

Ví dụ SQL minh họa:

~~~sql
SELECT tenant_id, status, COUNT(*) AS row_count
FROM source_orders
GROUP BY tenant_id, status;
~~~

Chạy phép đối chiếu tương ứng ở đích với cùng snapshot hoặc watermark. Khi dữ liệu vẫn thay đổi, cần loại trừ hoặc tính riêng các bản ghi được tạo/cập nhật sau mốc baseline.

### Tìm bản ghi thiếu và thừa

So sánh tập khóa nghiệp vụ giúp tìm bản ghi có ở nguồn nhưng thiếu ở đích, hoặc có ở đích mà không thuộc nguồn migration.

~~~sql
SELECT s.order_id
FROM source_orders s
LEFT JOIN target_orders t ON t.order_id = s.order_id
WHERE t.order_id IS NULL;
~~~

Truy vấn ngược từ đích về nguồn để phát hiện bản ghi thừa. Với dữ liệu lớn, dùng phân vùng, key range, hash bucket hoặc công cụ reconciliation có checkpoint để tránh tạo tải quá mức.

### Kiểm tra duplicate

Định nghĩa khóa duy nhất theo nghiệp vụ, không chỉ dựa trên primary key kỹ thuật. Một giao dịch có thể có ID khác nhau nhưng cùng external reference hoặc cùng operation ID.

~~~sql
SELECT external_reference, COUNT(*) AS occurrences
FROM target_payments
GROUP BY external_reference
HAVING COUNT(*) > 1;
~~~

Kiểm tra duplicate theo tenant/scope khi cùng một giá trị có thể hợp lệ ở hai phạm vi khác nhau. Xác minh unique constraint đã được bật ở đích và không bị vô hiệu hóa trong quá trình load.

## 5. Xác minh quy tắc chuyển đổi và tính toàn vẹn nghiệp vụ

Count và checksum không đủ để phát hiện lỗi mapping. Cần kiểm tra các quy tắc chuyển đổi đã được phê duyệt, nhất là khi thay đổi kiểu dữ liệu, đơn vị đo, timezone, mã trạng thái hoặc cấu trúc quan hệ.

### Kiểm tra mapping

Với mỗi trường quan trọng, ghi:

- Tên và kiểu dữ liệu nguồn.
- Tên và kiểu dữ liệu đích.
- Quy tắc biến đổi, chuẩn hóa hoặc default.
- Cách xử lý null, giá trị không hợp lệ và giá trị ngoài miền.
- Rounding, precision, timezone, encoding và locale.
- Ví dụ đầu vào/đầu ra đã được data owner xác nhận.
- Quy tắc tương thích ngược nếu ứng dụng cũ còn đọc dữ liệu.

Những lỗi thường gặp:

- Chuyển decimal sang floating point làm thay đổi giá trị tiền.
- Cắt bớt độ chính xác hoặc độ dài chuỗi.
- Diễn giải timestamp theo timezone khác.
- Mapping trạng thái cũ sang trạng thái mới không đầy đủ.
- Thay null bằng giá trị mặc định khiến dữ liệu thiếu bị hiểu thành dữ liệu hợp lệ.
- Chuẩn hóa chữ hoa/thường hoặc Unicode làm thay đổi khóa tìm kiếm.
- Chuyển đơn vị hoặc currency sai.

### Kiểm tra quan hệ dữ liệu

Kiểm tra:

- Foreign key hoặc quan hệ logic giữa bản ghi cha và con.
- Tham chiếu từ database tới object/file.
- Quan hệ giữa order, payment, refund, inventory và ledger.
- Quan hệ giữa user, role, permission và tenant.
- Quan hệ event ID, outbox, inbox và trạng thái xử lý.
- Constraint, index, sequence và default value.

Không chỉ bật constraint rồi coi như xong. Cần chạy validation trên dữ liệu hiện có và xác nhận constraint không bị bỏ qua hoặc chỉ được tạo ở trạng thái chưa hợp lệ.

### Đối soát nghiệp vụ

Data owner cần xác nhận các bất biến nghiệp vụ (business invariants), ví dụ:

- Tổng debit và credit cân bằng theo quy tắc ledger.
- Số dư đầu kỳ, phát sinh và cuối kỳ khớp.
- Tổng đơn theo trạng thái khớp với báo cáo chuẩn.
- Một payment operation không liên kết với nhiều giao dịch thu tiền ngoài ý muốn.
- Mỗi hóa đơn thuộc đúng đơn hàng và khách hàng.
- Không có quyền truy cập tăng ngoài chính sách.
- Các bản ghi đã xóa hoặc ẩn được xử lý theo quy tắc lưu trữ.

Đối soát nên do người hiểu nghiệp vụ review, không chỉ do người viết script migration xác nhận.

## 6. Kiểm tra checksum và hash đúng cách

Checksum/hash có thể phát hiện khác biệt giữa dữ liệu nguồn và đích, nhưng chỉ có ý nghĩa nếu cùng một tập dữ liệu được chuẩn hóa và cùng thuật toán được dùng.

### Quy trình hash theo partition

1. Chọn phạm vi bản ghi và watermark cố định.
2. Sắp xếp theo khóa ổn định.
3. Chuẩn hóa kiểu dữ liệu, null, encoding, timezone và định dạng số.
4. Tạo biểu diễn canonical cho từng bản ghi hoặc nhóm.
5. Tính hash theo batch/partition.
6. So sánh hash nguồn và đích.
7. Nếu khác, chia nhỏ partition và tìm bản ghi gây khác biệt.

Hash tổng của toàn bảng có thể cho biết có khác biệt nhưng không chỉ ra vị trí. Hash theo partition hoặc Merkle tree giúp khoanh vùng hiệu quả hơn.

### Những giới hạn cần hiểu

- Hash chỉ kiểm tra nội dung được đưa vào phép tính; trường bị bỏ qua sẽ không được kiểm chứng.
- Nếu thứ tự hoặc chuẩn hóa không nhất quán, hai tập dữ liệu giống nhau có thể tạo hash khác.
- Hash khớp không chứng minh quy tắc nghiệp vụ đúng nếu cả nguồn và phép biến đổi đều dùng cùng giả định sai.
- Hash không xác minh quan hệ ngoài phạm vi tập dữ liệu.
- Với dữ liệu đang thay đổi, hash hai thời điểm khác nhau có thể tạo sai lệch giả.

Vì vậy, hash nên kết hợp count, aggregate, field-level và business invariant.

## 7. Theo dõi backfill, CDC và dual-write

Migration online thường diễn ra trong lúc ứng dụng tiếp tục nhận traffic. Dữ liệu mới hoặc thay đổi trong quá trình backfill phải được đồng bộ để hệ thống đích không bị tụt lại.

### Backfill

Backfill chuyển dữ liệu lịch sử theo batch hoặc partition. Cần theo dõi:

- Phạm vi đã xử lý và checkpoint cuối.
- Số bản ghi thành công, bị bỏ qua và thất bại.
- Retry và số lần thử lại.
- Tốc độ xử lý, thời gian dự kiến hoàn tất và ảnh hưởng tới workload chính.
- Bản ghi không hợp lệ hoặc cần xử lý thủ công.
- Tính idempotent khi chạy lại batch.

Một batch được đánh dấu hoàn tất phải có checkpoint bền vững và quy tắc xử lý khi process dừng giữa batch. Không đánh dấu xong trước khi dữ liệu của batch đã commit.

### Change Data Capture (CDC)

CDC đồng bộ các thay đổi phát sinh sau hoặc trong khi snapshot/backfill. Theo dõi:

- Source log position hoặc offset.
- Consumer lag và tuổi thay đổi cũ nhất chưa áp dụng.
- Số event đọc, áp dụng, retry, bỏ qua và lỗi.
- Schema version và thứ tự event.
- Duplicate, out-of-order event và transaction boundary.
- Gap trong log hoặc checkpoint không liên tục.

CDC lag bằng 0 tại một thời điểm không đủ nếu sau đó vẫn có writer cũ hoặc event đang nằm trong hàng đợi. Cần xác định điều kiện dừng ghi nguồn, watermark cuối và xác nhận mọi thay đổi tới watermark đã được áp dụng.

### Dual-write

Dual-write ghi dữ liệu vào hai hệ thống trong cùng một hành trình. Nó có thể giúp chuyển đổi dần nhưng tạo nguy cơ một bên thành công còn bên kia thất bại.

Nếu dùng dual-write, cần:

- Ghi rõ hệ thống nào là source of truth trong từng giai đoạn.
- Có operation ID/correlation ID để đối chiếu hai bên.
- Theo dõi write success/failure riêng cho từng đích.
- Có retry, outbox hoặc reconciliation để xử lý ghi lệch.
- Không đổi source of truth trước khi chứng minh dữ liệu hai bên đồng bộ.
- Có quy tắc xử lý xung đột và thứ tự cập nhật.

### Điều kiện chốt cutover

Trước khi chuyển toàn bộ traffic, xác nhận:

- Backfill đã xử lý hết phạm vi.
- CDC đã bắt kịp watermark chốt theo kế hoạch.
- Không còn lỗi hoặc dead-letter chưa được xử lý trong phạm vi critical.
- Writer cũ đã dừng hoặc có cơ chế đồng bộ được kiểm chứng.
- Các kiểm tra đối soát và business invariant đạt.
- Ứng dụng mới đọc/ghi đích thành công qua canary.

## 8. Kiểm chứng hành vi ứng dụng sau cutover

Ngay cả khi dữ liệu đúng tại thời điểm cutover, ứng dụng vẫn có thể ghi sai dữ liệu mới hoặc đọc dữ liệu theo semantics khác. Cần kiểm tra cả luồng đọc, ghi, cập nhật và tác vụ nền.

### Kiểm thử theo hành trình nghiệp vụ

Chọn các hành trình quan trọng và kiểm tra:

- Tạo mới, đọc, cập nhật và xóa theo đúng chính sách.
- Tìm kiếm, lọc, phân trang và sắp xếp.
- Giao dịch có nhiều bước và cập nhật liên quan.
- Phân quyền theo user, tenant và role.
- Tác vụ bất đồng bộ, event consumer và scheduled job.
- Báo cáo, export và reconciliation.
- Tích hợp với dịch vụ bên ngoài.
- Luồng phục hồi, replay và xử lý lỗi.

Kiểm thử không chỉ bằng một tài khoản hoặc một loại dữ liệu. Cần có các trường hợp biên như null, dữ liệu cũ, timezone, tenant lớn, bản ghi lịch sử và trạng thái hiếm.

### Kiểm tra tương thích phiên bản

Trong giai đoạn expand-and-contract, phiên bản ứng dụng cũ và mới có thể cùng tồn tại. Xác minh:

- Schema mới vẫn tương thích với phiên bản cũ trong thời gian rollout nếu thiết kế yêu cầu.
- Consumer cũ có thể đọc dữ liệu được ghi theo schema mới.
- Field được thêm, đổi tên hoặc xóa có default/compatibility phù hợp.
- Event contract và schema registry không làm consumer cũ lỗi.
- Rollback ứng dụng không làm mất dữ liệu được ghi bởi phiên bản mới.

Không xóa cột, index hoặc cấu trúc cũ trước khi xác nhận không còn consumer phụ thuộc và điều kiện contract đã đạt.

## 9. Theo dõi hiệu năng và độ ổn định sau migration

Migration có thể giữ nguyên tính đúng đắn dữ liệu nhưng thay đổi hiệu năng. Ví dụ, index bị thiếu, query plan thay đổi, phân bố dữ liệu lệch hoặc lock contention tăng sau cutover.

### Chỉ số cần theo dõi

- Request throughput và latency p50/p95/p99.
- Error rate theo endpoint, operation và tenant.
- Database query latency, slow query, lock wait và deadlock.
- CPU, memory, I/O, storage, connection pool và replication lag.
- Cache hit rate, eviction và hot key.
- Queue depth, consumer lag, retry và dead-letter count.
- Tỷ lệ lỗi của job, report, batch và reconciliation.
- Tỷ lệ hoàn tất hành trình nghiệp vụ.
- SLI/SLO và error budget burn rate.

So sánh với baseline trước migration và mục tiêu đã duyệt. Cần phân biệt biến động bình thường theo chu kỳ tải với suy giảm liên quan migration.

### Theo dõi theo phân nhóm

Một lỗi có thể chỉ ảnh hưởng một tenant, partition, region, loại dữ liệu hoặc phiên bản client. Dashboard tổng hợp có thể che giấu lỗi cục bộ.

Nên phân tích theo:

- Phiên bản ứng dụng và schema.
- Region/zone/cluster.
- Tenant hoặc nhóm khách hàng phù hợp chính sách.
- Loại nghiệp vụ và trạng thái dữ liệu.
- Đường đọc/ghi cũ và mới trong giai đoạn chuyển tiếp.
- Partition, shard hoặc data range.

Giới hạn cardinality và bảo vệ dữ liệu khi tạo label; không dùng thông tin định danh nhạy cảm làm metric label không kiểm soát.

### Alert trong cửa sổ theo dõi

Alert cần bao phủ:

- Reconciliation mismatch hoặc duplicate vượt ngưỡng.
- Backfill/CDC lag tăng hoặc checkpoint dừng.
- Lỗi đọc/ghi schema mới.
- Tăng 4xx/5xx, timeout hoặc latency sau cutover.
- Query chậm, lock hoặc connection pool saturation.
- Queue backlog và scheduled job thất bại.
- Lỗi báo cáo hoặc đối soát định kỳ.
- Backup thất bại hoặc chưa có điểm khôi phục sau migration.

Mỗi alert phải có owner và runbook. Cảnh báo chỉ hữu ích khi đội trực biết cách xác định ảnh hưởng, dừng mở rộng cutover và phục hồi.

## 10. Xác định thời gian và điều kiện kết thúc giai đoạn theo dõi

Giai đoạn theo dõi (observation/monitoring window) là khoảng thời gian sau cutover mà đội ngũ chủ động kiểm tra dữ liệu, ứng dụng và vận hành trước khi đóng migration change hoặc kết thúc hỗ trợ tăng cường.

Không nên chọn thời gian theo dõi chỉ vì một mốc lịch cố định. Cửa sổ cần đủ dài để bao phủ các chu kỳ hoạt động có thể phát hiện lỗi, chẳng hạn:

- Một hoặc nhiều chu kỳ tải cao/thấp.
- Job định kỳ theo giờ, ngày hoặc kỳ nghiệp vụ.
- Báo cáo cuối ngày, đối soát hoặc settlement.
- Luồng dữ liệu đến muộn và event replay.
- Hết TTL/cache hoặc session cũ.
- Các tác vụ ít chạy như hoàn tiền, điều chỉnh hoặc xử lý ngoại lệ.

### Exit criteria

Trước khi bắt đầu theo dõi, xác định điều kiện kết thúc:

1. Tất cả scope dữ liệu đã được xử lý và có checkpoint cuối.
2. Count, key reconciliation, aggregate và business invariant đạt ngưỡng.
3. Không còn mismatch critical chưa giải thích hoặc có owner xử lý được phê duyệt.
4. CDC/replication lag và backfill backlog đạt ngưỡng ổn định.
5. Các luồng đọc/ghi quan trọng và tác vụ nền hoạt động đúng.
6. SLI/SLO, latency, error rate và saturation nằm trong ngưỡng trong toàn cửa sổ.
7. Không còn alert nghiêm trọng hoặc incident liên quan migration chưa xử lý.
8. Backup/restore point và phương án recovery sau cutover đã được xác minh.
9. Dashboard, alert, runbook, ownership và escalation đã bàn giao.
10. Data owner, application owner và service owner ký xác nhận theo trách nhiệm.

### Cách quyết định khi chưa đạt

- **Tiếp tục theo dõi:** khi chưa đủ chu kỳ nghiệp vụ hoặc còn tín hiệu cần quan sát thêm.
- **Dừng mở rộng cutover:** khi mismatch hoặc lỗi có thể lan rộng nếu chuyển thêm traffic.
- **Sửa và xác minh lại:** khi nguyên nhân rõ, phạm vi ảnh hưởng được kiểm soát và có phương án khắc phục.
- **Rollback:** khi rủi ro dữ liệu/dịch vụ vượt ngưỡng và đường quay lại còn khả thi.
- **Forward-fix:** khi rollback không an toàn hoặc dữ liệu mới đã được ghi theo schema mới; cần kế hoạch sửa có kiểm soát.
- **Kết thúc có ngoại lệ:** chỉ khi rủi ro còn lại được mô tả, có owner, thời hạn và người có thẩm quyền chấp nhận.

Không đóng giai đoạn theo dõi chỉ vì hết lịch nếu exit criteria chưa đạt. Cũng không kéo dài vô hạn mà không có quyết định; mỗi gap cần owner và mốc đánh giá lại.

## 11. Rollback, forward-fix và bảo toàn dữ liệu sau cutover

Khả năng rollback phụ thuộc loại migration và việc hệ thống đã ghi dữ liệu mới vào schema đích hay chưa.

### Trước khi có ghi mới đáng kể

Nếu hệ thống đích chưa nhận dữ liệu mới hoặc mọi thay đổi vẫn được đồng bộ ngược an toàn, có thể chuyển traffic về nguồn theo kế hoạch. Cần xác minh:

- Nguồn còn đầy đủ và không bị bỏ lỡ thay đổi.
- Writer đã được dừng hoặc đồng bộ tới watermark cuối.
- Schema cũ vẫn tương thích.
- Các thao tác đã thực hiện ở đích không tạo side effect ngoài hệ thống.
- Cutback route và cấu hình đã được thử nghiệm.

### Sau khi hệ thống đích đã nhận ghi

Rollback ứng dụng không đồng nghĩa rollback dữ liệu. Nếu dữ liệu mới chỉ tồn tại ở schema đích, chuyển về nguồn có thể làm mất cập nhật. Cần:

- Xác định các thay đổi phát sinh kể từ cutover.
- Đồng bộ ngược nếu có cơ chế và đã kiểm chứng.
- Đối soát dữ liệu trước khi chuyển writer.
- Hoặc giữ đích làm source of truth và thực hiện forward-fix.
- Có phương án khôi phục backup/PITR nếu dữ liệu bị hỏng.

### Expand-and-contract

Chiến lược expand-and-contract giúp giảm rủi ro tương thích:

1. Expand: thêm schema/cột/index mới mà phiên bản cũ vẫn hoạt động.
2. Deploy: triển khai ứng dụng hỗ trợ schema mới.
3. Backfill: chuyển dữ liệu lịch sử và đồng bộ thay đổi.
4. Switch: chuyển đọc/ghi sang cấu trúc mới.
5. Observe: xác minh dữ liệu và hành vi.
6. Contract: chỉ xóa cấu trúc cũ sau khi xác nhận không còn consumer và điều kiện exit đạt.

Contract là thay đổi khó đảo ngược hơn. Cần tách khỏi cutover chính nếu có thể và yêu cầu bằng chứng riêng.

## 12. Lập báo cáo đối soát và hồ sơ migration

Một báo cáo tốt cho phép người review hiểu phạm vi, kết quả, sai lệch và quyết định mà không phải chạy lại toàn bộ migration.

### Nội dung báo cáo

- Migration ID, change record, service và phiên bản.
- Nguồn, đích, schema version và phạm vi.
- Baseline, snapshot/watermark và thời điểm cutover.
- Quy tắc mapping và ngoại lệ đã duyệt.
- Count, aggregate, missing/extra/duplicate và kết quả integrity.
- CDC/backfill checkpoint, lag và lỗi còn lại.
- Kết quả kiểm thử ứng dụng và business invariant.
- SLI/SLO, latency, error rate và saturation trước/sau.
- Alert, incident và hành động trong cửa sổ theo dõi.
- RPO/RTO, backup point và trạng thái recovery.
- Exit criteria từng mục, PASS/FAIL/EXCEPTION.
- Người xác minh, người phê duyệt và thời điểm ký.

### Mẫu migration verification record

~~~yaml
migration:
  id: "<change-or-migration-id>"
  service: "<service-name>"
  source_version: "<source-schema-or-release>"
  target_version: "<target-schema-or-release>"
  cutover_at: "<timestamp>"
scope:
  datasets:
    - "<table-or-collection>"
  tenants_or_partitions: "<scope-reference>"
  watermark: "<snapshot-or-log-position>"
validation:
  row_counts: "<result-reference>"
  missing_extra_keys: "<result-reference>"
  duplicate_check: "<result-reference>"
  aggregates: "<result-reference>"
  business_invariants: "<result-reference>"
  checksum: "<result-reference-or-not-applicable>"
  cdc_lag: "<measured-value>"
observation:
  started_at: "<timestamp>"
  ended_at: "<timestamp-or-pending>"
  slo_status: "<pass-fail-reference>"
  incidents: "<incident-reference-or-none>"
exit:
  criteria_status: "<pass-fail-exception>"
  open_gaps:
    - owner: "<team>"
      action: "<remediation>"
      due_date: "<date>"
  data_owner_approval: "<reference>"
  service_owner_approval: "<reference>"
~~~

Các placeholder cần được thay bằng kết quả và reference thực tế. Không ghi secret, dữ liệu cá nhân hoặc payload nhạy cảm vào báo cáo; dùng ID và đường dẫn có kiểm soát truy cập.

## 13. Vai trò và trách nhiệm xác nhận

Kết thúc migration là quyết định phối hợp. Người thực hiện script không nên tự xác nhận tất cả khía cạnh nếu họ không sở hữu dữ liệu hoặc chức năng nghiệp vụ.

| Vai trò | Trách nhiệm |
|---|---|
| Migration lead | Điều phối kế hoạch, checkpoint, cutover, issue và báo cáo |
| Data owner | Xác nhận phạm vi, mapping, tính toàn vẹn và business invariant |
| DBA/data platform | Xác minh schema, constraint, log, replication và hiệu năng database |
| Application owner | Xác nhận hành trình đọc/ghi, tương thích phiên bản và tác vụ nền |
| Service owner | Đánh giá SLI/SLO, tác động người dùng và quyết định readiness |
| Operations/on-call | Theo dõi dashboard/alert, thực hiện runbook và ghi incident |
| Security | Xác nhận quyền, audit, dữ liệu nhạy cảm và kiểm soát truy cập |
| Change authority | Phê duyệt cutover, rollback/forward-fix và kết thúc giai đoạn theo dõi |

Nếu có ngoại lệ, người có thẩm quyền chấp nhận rủi ro cần được nêu tên theo vai trò, cùng phạm vi và thời hạn. Không coi việc không có phản hồi là đồng ý kết thúc migration.

## 14. Ví dụ: xác minh migration đơn hàng sau cutover

Giả sử dịch vụ đặt hàng chuyển dữ liệu từ database cũ sang database mới. Backfill đã hoàn tất, CDC đồng bộ thay đổi và traffic đọc được chuyển sang đích. Trong ngày đầu, API tạo đơn hoạt động bình thường nhưng báo cáo cuối ngày cho thấy tổng giá trị đơn theo một số tenant thấp hơn baseline.

Nhóm xử lý:

1. Giữ nguyên trạng thái cutover hiện tại và không xóa schema nguồn.
2. Phân nhóm đối soát theo tenant, ngày tạo và trạng thái đơn.
3. So sánh tập order ID nguồn/đích tại watermark đã chốt.
4. Tìm thấy các đơn có currency code hợp lệ nhưng giá trị amount bị scale sai do quy tắc decimal conversion.
5. Xác định số đơn và khoảng thời gian bị ảnh hưởng, kiểm tra payment ledger và hóa đơn liên quan.
6. Data owner phê duyệt quy tắc sửa; migration lead tạo bản sửa idempotent và ghi audit.
7. Chạy thử trên bản sao, đối soát tổng tiền và các invariant.
8. Áp dụng sửa theo batch, kiểm tra lại toàn bộ phạm vi bị ảnh hưởng.
9. Theo dõi thêm một chu kỳ báo cáo và xác nhận SLI/SLO cùng tác vụ nền.
10. Chỉ kết thúc theo dõi khi các tiêu chí exit đạt và các owner ký xác nhận.

Nếu nhóm chỉ so sánh tổng số đơn, migration có thể được đánh dấu thành công dù giá trị tiền sai. Đối soát nghiệp vụ theo currency, tenant và kỳ báo cáo đã phát hiện lỗi trước khi kết thúc giai đoạn theo dõi.

## 15. Sử dụng kết quả trong Operational Readiness Review

ORR cần xác nhận migration không chỉ hoàn thành về kỹ thuật mà còn để lại một trạng thái có thể vận hành và phục hồi.

### Câu hỏi về dữ liệu

- Phạm vi, watermark và baseline có thể lặp lại không?
- Count, missing/extra, duplicate và aggregate đã được kiểm tra theo nhóm chưa?
- Mapping, precision, timezone, null và trạng thái nghiệp vụ đã được xác nhận chưa?
- Referential integrity, ledger và business invariant có đạt không?
- CDC/backfill đã bắt kịp và không còn gap chưa?

### Câu hỏi về ứng dụng và vận hành

- Luồng đọc/ghi quan trọng và tác vụ nền đã chạy trên dữ liệu đích chưa?
- Phiên bản ứng dụng cũ/mới có tương thích trong giai đoạn rollout không?
- SLI/SLO, latency, error rate và saturation có ổn định so với baseline không?
- Alert, dashboard, runbook và ownership đã sẵn sàng chưa?
- Backup/restore và phương án rollback/forward-fix có còn khả thi không?

### Câu hỏi về quyết định exit

- Cửa sổ theo dõi đã bao phủ các chu kỳ nghiệp vụ cần thiết chưa?
- Tất cả exit criteria đã PASS hoặc có exception được phê duyệt chưa?
- Các mismatch, incident và gap còn lại có owner và deadline không?
- Data owner, application owner và service owner đã ký xác nhận chưa?
- Có kế hoạch đóng cấu trúc cũ và xóa tài nguyên migration sau khi đủ điều kiện không?

Nếu còn sai lệch critical, CDC chưa chốt, tác vụ định kỳ chưa chạy hoặc chưa có bằng chứng phục hồi, cần tiếp tục theo dõi hoặc điều chỉnh kế hoạch thay vì kết thúc chỉ dựa trên lịch.

## 16. Checklist trước khi kết thúc giai đoạn theo dõi

Trước khi đóng migration change:

- [ ] Phạm vi, nguồn, đích, schema version và watermark được ghi rõ.
- [ ] Baseline dữ liệu và vận hành trước migration có thể đối chiếu.
- [ ] Count được so sánh theo tenant/partition/trạng thái/khoảng thời gian.
- [ ] Missing, extra và duplicate key đã được kiểm tra.
- [ ] Mapping, precision, timezone, null và default value đã được xác minh.
- [ ] Referential integrity và business invariant đạt tiêu chí đã duyệt.
- [ ] Checksum/hash được dùng đúng phạm vi và có chuẩn hóa nhất quán.
- [ ] Backfill checkpoint và CDC lag đã đạt điều kiện chốt.
- [ ] Dual-write mismatch và writer cũ đã được xử lý.
- [ ] Luồng đọc/ghi, job, report và reconciliation hoạt động đúng.
- [ ] SLI/SLO, latency, error rate và saturation ổn định trong cửa sổ theo dõi.
- [ ] Không còn incident hoặc alert critical chưa xử lý.
- [ ] Backup/restore point và phương án rollback/forward-fix đã được xác minh.
- [ ] Báo cáo migration có PASS/FAIL/EXCEPTION và bằng chứng cho từng tiêu chí.
- [ ] Data owner, application owner và service owner đã xác nhận.
- [ ] Cấu trúc cũ chỉ được contract/remove sau khi đủ điều kiện và có change riêng.

## Kết luận

Kết thúc migration là quyết định dựa trên bằng chứng về dữ liệu, ứng dụng và khả năng vận hành. Count và trạng thái job chỉ là một phần; cần đối soát missing/extra/duplicate, mapping, quan hệ dữ liệu, business invariant, đồng bộ thay đổi, hành vi đọc/ghi và SLI/SLO sau cutover.

Giai đoạn theo dõi phải bao phủ các chu kỳ có thể bộc lộ lỗi và có exit criteria được thống nhất trước. Khi mọi tiêu chí critical đạt, sai lệch còn lại được phê duyệt rõ ràng, backup/recovery và runbook sẵn sàng, các owner có thể ký xác nhận và kết thúc migration có kiểm soát. Nếu bằng chứng chưa đủ, tiếp tục theo dõi, sửa hoặc chọn rollback/forward-fix theo trạng thái dữ liệu thực tế.
