# Đối chiếu số lượng, checksum và bất biến nghiệp vụ

Sau khi replication, failover hoặc restore, hai hệ thống có thể cùng báo healthy nhưng dữ liệu vẫn chưa khớp. Một bảng có thể thiếu bản ghi, một partition có thể chưa áp dụng hết log, một sự kiện có thể được xử lý hai lần hoặc một giao dịch có thể tồn tại nhưng làm sai số dư nghiệp vụ. Để xác minh tính toàn vẹn, cần kết hợp ba góc nhìn: **số lượng** cho biết phạm vi dữ liệu có chênh lệch hay không; **checksum** giúp phát hiện nội dung khác nhau; **bất biến nghiệp vụ** xác nhận dữ liệu có còn đúng theo quy tắc của sản phẩm hay không.

Bài học thuộc chương **Database và toàn vẹn**, trong module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. Module tập trung vào kiểm thử độ tin cậy qua SLI/SLO, chạy dài hạn, fault injection, failover và khả năng khôi phục sau sự cố; người học cần xây dựng kịch bản đo lỗi phụ thuộc, quá tải, tính nhất quán dữ liệu và xác minh bằng chứng phục hồi theo RTO/RPO. Nội dung này hướng dẫn lập phạm vi đối chiếu, chọn snapshot nhất quán, so sánh số lượng và checksum theo partition, kiểm tra bất biến nghiệp vụ, phân loại sai lệch và lưu bằng chứng sau khôi phục.

Sau bài học, người học có thể:

- Giải thích vai trò và giới hạn của count reconciliation, checksum và business invariant.
- Chọn cùng một recovery point hoặc snapshot nhất quán để so sánh hai nguồn dữ liệu.
- Đối chiếu tổng số, số lượng theo nhóm, định danh và nội dung bản ghi.
- Chuẩn hóa dữ liệu trước khi tính checksum để tránh sai khác giả.
- Thiết kế bất biến nghiệp vụ cho tiền, tồn kho, đơn hàng, sự kiện và quan hệ dữ liệu.
- Xây dựng fault injection, SLI/SLO và bằng chứng phục hồi theo RTO/RPO.

## 1. Ba lớp kiểm tra bổ sung cho nhau

Không có một phép kiểm tra đơn lẻ nào đủ để chứng minh dữ liệu đã phục hồi đúng.

| Lớp kiểm tra | Câu hỏi chính | Có thể phát hiện | Không tự chứng minh |
| --- | --- | --- | --- |
| Số lượng (count) | Hai phía có cùng số bản ghi trong cùng phạm vi không? | Thiếu, thừa hoặc chênh lệch số lượng | Các bản ghi có cùng ID và nội dung |
| Checksum | Nội dung đã chuẩn hóa có giống nhau không? | Sai khác giá trị, bản ghi hoặc nhóm dữ liệu | Dữ liệu có đúng quy tắc nghiệp vụ |
| Bất biến nghiệp vụ | Dữ liệu có thỏa quy tắc của domain không? | Sai số dư, tồn kho âm, trạng thái không hợp lệ, quan hệ bị đứt | Mọi bản ghi có giống hệt nguồn hay không |

Ví dụ, hai bảng có cùng 10.000 dòng nhưng một đơn hàng bị thiếu và một đơn hàng khác bị nhân đôi. Count tổng vẫn bằng nhau. Nếu checksum tổng được tính từ một phép tổng hợp không bao gồm ID hoặc không có thứ tự ổn định, sai khác cũng có thể bị che khuất. Một bất biến như “mỗi payment intent chỉ có tối đa một giao dịch thu tiền thành công” có thể phát hiện lỗi nghiệp vụ mà count tổng bỏ sót.

Ngược lại, checksum của toàn bộ bảng khác nhau chỉ báo rằng có sai khác; nó không cho biết bản ghi nào sai hay cách sửa nào đúng. Quy trình đáng tin cậy cần đi từ kiểm tra phạm vi, count, ID, checksum đến bất biến và nguồn dữ liệu có thẩm quyền.

## 2. Chốt phạm vi và điểm nhất quán trước khi so sánh

Đối chiếu chỉ có ý nghĩa khi hai phía được so sánh trên cùng phạm vi logic. Nếu nguồn tiếp tục nhận ghi trong lúc đích đang được đọc, kết quả có thể khác chỉ vì thời điểm chụp dữ liệu khác nhau.

Trước khi chạy, cần xác định:

- **Nguồn và đích:** database, schema, bảng, partition, tenant hoặc stream cần đối chiếu.
- **Recovery point:** snapshot ID, log sequence number (LSN), transaction position hoặc watermark tương ứng.
- **Phạm vi thời gian:** khoảng nghiệp vụ cần kiểm tra, có xét độ lệch đồng hồ và sự kiện đến muộn.
- **Trạng thái ghi:** dữ liệu có được đóng băng, chặn ghi, hoặc đọc từ snapshot nhất quán hay không.
- **Phạm vi lọc:** điều kiện WHERE, trạng thái bị loại trừ và quy tắc soft delete.
- **Schema/version:** phiên bản schema, kiểu dữ liệu, collation và quy tắc chuẩn hóa ở hai phía.
- **Nguồn có thẩm quyền:** hệ thống nào quyết định giá trị đúng khi phát hiện xung đột.

### Snapshot nhất quán

Ưu tiên snapshot có ngữ nghĩa nhất quán ở cả nguồn và đích. Với database hỗ trợ snapshot isolation hoặc consistent snapshot, hãy ghi nhận transaction/snapshot identifier. Với hệ thống log, ghi lại LSN, offset hoặc sequence number. Nếu hai hệ thống không thể dừng ghi, cần xác định watermark chung và quy tắc xử lý các thay đổi phát sinh sau watermark.

Không nên chỉ lọc theo timestamp khi đồng hồ giữa các nút có thể lệch hoặc khi sự kiện được ghi bất đồng bộ. Timestamp có thể hữu ích để giới hạn phạm vi, nhưng nên kết hợp transaction ID, sequence number hoặc commit position để xác định thứ tự đáng tin cậy.

### Đối chiếu theo partition hoặc nhóm

Với dữ liệu lớn, chia phạm vi thành partition, tenant, ngày nghiệp vụ hoặc dải khóa. Cách này giúp:

- Giảm chi phí tính checksum toàn bảng.
- Khoanh vùng chính xác khu vực sai lệch.
- Chạy đối chiếu song song có giới hạn.
- Tiếp tục từ partition lỗi mà không phải chạy lại toàn bộ.
- Theo dõi tiến độ và lưu bằng chứng riêng cho từng phần.

Mỗi partition cần có định danh ổn định, phạm vi khóa rõ ràng và watermark riêng nếu dữ liệu được cập nhật độc lập.

## 3. Đối chiếu số lượng bản ghi

Count là bước sàng lọc nhanh để phát hiện sai khác về quy mô dữ liệu. Bắt đầu bằng tổng số bản ghi trong cùng snapshot và cùng điều kiện lọc:

    SELECT COUNT(*) AS row_count
    FROM orders
    WHERE created_at >= :window_start
      AND created_at < :window_end;

Chạy truy vấn tương đương ở nguồn và đích, lưu câu truy vấn, tham số, snapshot và kết quả. Không so sánh hai count được lấy ở các thời điểm khác nhau nếu dữ liệu vẫn đang thay đổi.

### Đếm theo nhóm

Nếu tổng số khác nhau, hoặc tổng số bằng nhau nhưng vẫn nghi ngờ sai lệch, phân nhóm theo thuộc tính có ý nghĩa:

    SELECT status, COUNT(*) AS row_count
    FROM orders
    WHERE created_at >= :window_start
      AND created_at < :window_end
    GROUP BY status
    ORDER BY status;

Có thể nhóm theo tenant, ngày nghiệp vụ, loại giao dịch, partition, currency hoặc trạng thái. Phân nhóm giúp xác định chênh lệch tập trung ở một loại dữ liệu hay lan rộng.

### So sánh định danh

Count bằng nhau không bảo đảm hai tập ID giống nhau. Dùng anti-join hoặc phép so sánh tập hợp để tìm:

- ID chỉ có ở nguồn.
- ID chỉ có ở đích.
- ID xuất hiện nhiều hơn một lần.
- ID tồn tại ở cả hai nơi nhưng version khác nhau.

Ví dụ SQL minh họa:

    SELECT s.order_id
    FROM source_orders s
    LEFT JOIN target_orders t ON t.order_id = s.order_id
    WHERE t.order_id IS NULL;

Truy vấn trên tìm đơn hàng có ở nguồn nhưng không có ở đích. Cần chạy chiều ngược lại để tìm bản ghi chỉ có ở đích. Tên bảng và cú pháp cần điều chỉnh theo hệ quản trị.

### Kiểm tra duplicate và NULL

Một count tổng không phát hiện được khóa bị lặp nếu một bản ghi khác bị thiếu. Hãy kiểm tra unique key:

    SELECT order_id, COUNT(*) AS occurrences
    FROM orders
    GROUP BY order_id
    HAVING COUNT(*) > 1;

Đồng thời kiểm tra các trường bắt buộc không NULL, khóa ngoại bị thiếu và những nhóm dữ liệu có tổng số bằng nhau nhưng phân bố khác nhau.

### Lưu ý khi dùng count

- Dùng cùng điều kiện lọc và cùng định nghĩa bản ghi hợp lệ.
- Phân biệt bản ghi soft delete, archive và bản ghi hết hạn.
- Xác định count theo row hay theo thực thể nghiệp vụ.
- Xử lý dữ liệu đến muộn và transaction chưa commit.
- Không coi count bằng nhau là bằng chứng đầy đủ về tính toàn vẹn.

## 4. Tính checksum có thể so sánh

Checksum tóm tắt nội dung dữ liệu thành một giá trị để so sánh. Nếu dữ liệu đầu vào khác nhau, checksum có xác suất rất cao khác nhau khi dùng hàm băm phù hợp. Nhưng checksum chỉ đáng tin khi hai phía dùng cùng phạm vi, thứ tự và cách biểu diễn dữ liệu.

### Chuẩn hóa dữ liệu trước khi hash

Hai bản ghi có cùng ý nghĩa nghiệp vụ có thể có biểu diễn khác nhau:

- JSON có thứ tự thuộc tính khác nhau.
- Decimal được lưu hoặc hiển thị với số chữ số thập phân khác nhau.
- Timestamp có timezone hoặc độ chính xác khác nhau.
- NULL, chuỗi rỗng và trường không tồn tại có thể bị nhầm lẫn.
- Unicode có thể có nhiều dạng biểu diễn tương đương.
- Giá trị chuỗi có thể khác collation hoặc quy tắc hoa/thường.

Vì vậy, cần định nghĩa canonical representation trước khi hash:

1. Chọn các cột nghiệp vụ cần bảo vệ và ghi rõ thứ tự cột.
2. Chuẩn hóa kiểu dữ liệu, encoding và Unicode.
3. Chuẩn hóa decimal theo precision/scale nghiệp vụ.
4. Chuẩn hóa timestamp theo UTC và độ chính xác thống nhất.
5. Phân biệt NULL, chuỗi rỗng và giá trị mặc định.
6. Escape delimiter hoặc dùng encoding có độ dài trường để tránh nhập nhằng khi nối giá trị.
7. Sắp xếp bản ghi theo khóa ổn định trước khi tính checksum nhóm.

Không nên nối chuỗi tùy ý mà không có delimiter an toàn hoặc độ dài trường. Ví dụ, hai cặp giá trị ("ab", "c") và ("a", "bc") có thể tạo cùng chuỗi "abc" nếu không mã hóa ranh giới trường.

### Checksum từng bản ghi

Một row checksum có thể được tính từ primary key, version và các trường nghiệp vụ đã chuẩn hóa:

    canonical_row =
        encode(order_id, version, status, amount, currency, updated_at)

    row_hash = SHA256(canonical_row)

Việc đưa primary key vào dữ liệu hash giúp phát hiện trường hợp nội dung giống nhau nhưng thuộc thực thể khác. Version giúp phát hiện bản ghi chưa được cập nhật đến phiên bản mong đợi.

SHA-256 là ví dụ phổ biến cho checksum dựa trên hash mật mã. Lựa chọn thuật toán cần thống nhất giữa các bên và ghi trong báo cáo. Hash không thay thế mã hóa dữ liệu, chữ ký số hay kiểm soát truy cập.

### Checksum theo partition

Với bảng lớn, tính row hash cho từng bản ghi rồi tổng hợp theo partition:

    partition_hash = SHA256(
        concat_in_stable_key_order(row_hashes)
    )

Hai phía cần dùng cùng tập khóa, cùng thứ tự và cùng thuật toán. Nếu checksum partition khác nhau, chia partition thành các dải nhỏ hơn để khoanh vùng. Không nên hash toàn bộ bảng trong một truy vấn nặng nếu việc đó ảnh hưởng workload production.

### Merkle tree

Với tập dữ liệu rất lớn hoặc cần đồng bộ tăng dần, có thể dùng Merkle tree:

1. Tính hash cho từng bản ghi đã chuẩn hóa.
2. Ghép các hash theo thứ tự xác định để tạo hash của node cha.
3. Tiếp tục đến khi có root hash.
4. So sánh root hash giữa hai phía.
5. Nếu root khác, đi xuống các nhánh khác nhau để tìm vùng dữ liệu sai lệch.

Merkle tree giúp khoanh vùng mà không cần truyền toàn bộ dữ liệu giữa hai hệ thống. Cần thống nhất cách phân nhóm, thứ tự khóa, hash algorithm và cách xử lý partition rỗng.

### Giới hạn của checksum

- Hash bằng nhau chỉ chứng minh dữ liệu đã chuẩn hóa giống nhau với xác suất rất cao, trong phạm vi thuật toán và dữ liệu đầu vào đã chọn.
- Nếu bỏ sót một cột quan trọng, checksum không phát hiện sai khác ở cột đó.
- Nếu hai phía dùng cùng một quy tắc chuẩn hóa sai, checksum vẫn có thể bằng nhau.
- Checksum không chứng minh quy tắc nghiệp vụ đúng.
- Hash tổng hợp có thể che khuất vị trí sai lệch; cần row hash hoặc partition hash để điều tra.
- Tính checksum trên dữ liệu đang thay đổi có thể tạo kết quả không thể so sánh.

## 5. Bất biến nghiệp vụ xác nhận tính đúng đắn

Bất biến nghiệp vụ là điều kiện phải luôn đúng đối với trạng thái hợp lệ của domain. Đây là lớp kiểm tra quan trọng vì dữ liệu có thể giống nhau giữa nguồn và đích nhưng cả hai cùng chứa lỗi đã tồn tại trước khi khôi phục.

### Tiền và sổ cái

- Tổng debit và credit phải cân bằng theo quy tắc kế toán.
- Số dư phải khớp với tổng bút toán đã ghi nhận.
- Một payment intent chỉ có số giao dịch thu tiền thành công tối đa theo hợp đồng.
- Refund không vượt quá số tiền có thể hoàn.
- Currency và precision phải được xử lý nhất quán.

Ví dụ:

    SELECT account_id,
           SUM(credit_amount) - SUM(debit_amount) AS calculated_balance
    FROM ledger_entries
    GROUP BY account_id;

So sánh số dư tính lại với balance snapshot hoặc bảng số dư được duy trì. Cần xác định rõ cách xử lý giao dịch pending, reversal và bút toán điều chỉnh.

### Đơn hàng và tồn kho

- Tổng số lượng đã giữ, đã bán và còn khả dụng phải phù hợp với số lượng tồn.
- Một dòng đơn hàng không được trừ tồn kho hai lần cho cùng một operation.
- Đơn hàng đã hủy phải có trạng thái giải phóng giữ chỗ tương ứng.
- Mọi trạng thái chuyển đổi phải tuân thủ state machine của đơn hàng.

### Quan hệ và tham chiếu

- Mọi foreign key bắt buộc phải trỏ đến bản ghi tồn tại.
- Bản ghi con không được còn mồ côi sau khi bản ghi cha bị xóa theo quy tắc cascade hoặc archive.
- Mỗi event phải liên kết với aggregate hoặc operation hợp lệ.
- Unique business key không được trùng trong phạm vi tenant.

### Sự kiện và quy trình bất đồng bộ

- Event được xác nhận đã áp dụng phải có trạng thái consumer tương ứng.
- Cùng event ID không tạo nhiều side effect.
- Sequence của aggregate không bị bỏ qua ngoài quy tắc cho phép.
- Trạng thái quy trình phải khớp với các bước đã hoàn tất và hành động bù trừ.
- Không có operation quan trọng bị bỏ lại ở trạng thái unknown quá thời hạn mà không có người sở hữu.

### Chọn bất biến phù hợp

Mỗi bất biến cần nêu:

- Phạm vi áp dụng: bảng, tenant, loại giao dịch hoặc aggregate.
- Điều kiện hợp lệ và ngoại lệ được phép.
- Nguồn dữ liệu được dùng để tính.
- Cửa sổ thời gian hoặc recovery point.
- Ngưỡng chấp nhận nếu bất biến là thống kê thay vì tuyệt đối.
- Hành động khi vi phạm: cảnh báo, quarantine, đối soát hoặc sửa có kiểm soát.

Không nên biến một giả định thành bất biến tuyệt đối nếu domain cho phép trạng thái trung gian. Ví dụ, tồn kho âm có thể được phép trong mô hình backorder; cần dùng đúng quy tắc nghiệp vụ thay vì áp đặt một kiểm tra sai.

## 6. Quy trình đối chiếu end-to-end

Một quy trình có thể chia thành các bước:

1. **Chốt phạm vi:** xác định source, target, bảng, partition, tenant, thời gian và recovery point.
2. **Chọn snapshot:** bảo đảm hai phía có thể so sánh trên cùng một mốc logic.
3. **Kiểm tra schema:** xác nhận kiểu dữ liệu, collation, precision, nullability và phiên bản schema tương thích.
4. **So sánh count:** tổng số và số lượng theo nhóm để phát hiện vùng nghi ngờ.
5. **So sánh ID:** tìm missing, extra và duplicate.
6. **Tính checksum:** row hash hoặc partition hash trên dữ liệu canonical.
7. **Kiểm tra bất biến:** chạy các quy tắc nghiệp vụ trên source và target.
8. **Phân loại sai lệch:** missing, extra, duplicate, content mismatch, invariant violation hoặc chưa xác định.
9. **Xác định nguồn chuẩn:** dùng transaction log, version, ownership và quy tắc domain để quyết định.
10. **Sửa hoặc replay:** thực hiện trong phạm vi nhỏ, có idempotency và audit trail.
11. **Chạy lại đối chiếu:** xác minh count, checksum và invariant sau sửa.
12. **Lưu bằng chứng:** truy vấn, snapshot, thuật toán, kết quả, ngoại lệ và thời điểm.

### Ma trận kết quả

| Count | Checksum | Invariant | Diễn giải ban đầu |
| --- | --- | --- | --- |
| Khớp | Khớp | Đạt | Có bằng chứng tốt trong phạm vi đã kiểm tra; vẫn cần bảo đảm snapshot và schema đúng |
| Khớp | Khác | Đạt hoặc chưa chạy | Có thể ID khác nhau bù trừ số lượng hoặc nội dung khác; khoanh vùng bằng ID và row hash |
| Khác | Khác | Vi phạm | Có sai lệch rõ; phân loại missing/extra và kiểm tra nghiệp vụ |
| Khớp | Khớp | Vi phạm | Hai phía có thể cùng chứa dữ liệu sai hoặc bất biến được định nghĩa chưa đúng |
| Khác | Khớp ở một số partition | Đạt ở một số nhóm | Sai lệch có thể giới hạn theo partition hoặc phạm vi lọc |
| Chưa xác định | Chưa xác định | Chưa xác định | Snapshot hoặc telemetry không đủ; chưa được kết luận |

Kết quả PASS chỉ có ý nghĩa trong phạm vi dữ liệu, cột, snapshot và bất biến đã được xác định. Báo cáo phải nêu rõ phần nào chưa kiểm tra.

## 7. Phân loại và xử lý sai lệch

Không sửa dữ liệu ngay khi checksum khác. Trước hết, phân loại nguyên nhân và xác định nguồn có thẩm quyền.

| Loại sai lệch | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Missing record | ID có ở source nhưng không có ở target | Kiểm tra recovery point, replication lag, log và filter |
| Extra record | ID có ở target nhưng không có ở source | Kiểm tra ghi sau cutover, duplicate hoặc dữ liệu ngoài phạm vi |
| Duplicate | Một khóa xuất hiện nhiều lần | Kiểm tra unique constraint, retry, replay và idempotency |
| Content mismatch | Cùng ID nhưng row hash khác | So sánh từng cột, version và transaction history |
| Schema/normalization mismatch | Hash khác nhưng dữ liệu có thể tương đương | Kiểm tra decimal, timestamp, collation, encoding và NULL |
| Invariant violation | Count/hash có thể khớp nhưng quy tắc domain sai | Kiểm tra transaction, event và quy tắc nghiệp vụ |
| Unknown | Thiếu bằng chứng để xác định trạng thái | Giữ trạng thái pending và tra cứu nguồn có thẩm quyền |

### Nguyên tắc sửa dữ liệu

- Không chọn bản ghi “mới nhất” chỉ dựa vào timestamp nếu đồng hồ hoặc thứ tự ghi không đáng tin.
- Không overwrite target bằng source trước khi xác định source có phải nguồn chuẩn hay không.
- Không replay toàn bộ log khi chưa xác định watermark bắt đầu và khả năng deduplicate.
- Dùng transaction, batch nhỏ và checkpoint để có thể tiếp tục hoặc rollback.
- Mọi thao tác sửa cần có audit trail, số lượng trước/sau và người/quy trình phê duyệt.
- Sau sửa, chạy lại cùng count, checksum và invariant; không chỉ xác minh câu lệnh UPDATE đã thành công.

Với thao tác nghiệp vụ có side effect, replay cần operation ID, event ID hoặc idempotency key ổn định. Nếu trạng thái gốc chưa rõ, phải tra cứu trước khi phát lại.

## 8. Kiểm thử fault injection cho toàn vẹn dữ liệu

Fault injection cần tạo ra các tình huống mà dữ liệu có thể bị thiếu, trùng hoặc lệch giữa các thành phần. Mỗi thử nghiệm phải có tập dữ liệu đã biết, định danh ổn định, snapshot ban đầu và bất biến cần giữ.

### Quy trình kiểm thử

1. Tạo dataset đại diện gồm bản ghi thường, biên, duplicate attempt và các trạng thái nghiệp vụ khác nhau.
2. Chụp baseline: count, row/partition checksum, invariant result, LSN/offset và snapshot ID.
3. Phát sinh ghi, update, delete, event và giao dịch chạy dài.
4. Tiêm lỗi tại một ranh giới xác định: ngắt replication, kill consumer, mất ACK, failover hoặc restore về recovery point cũ.
5. Chụp dữ liệu ở source và target tại mốc đã định.
6. Chạy count, ID comparison, checksum và invariant.
7. Phân loại sai lệch, xác định nguồn có thẩm quyền và phạm vi cần sửa.
8. Replay hoặc bù trừ theo batch có giới hạn và cơ chế chống lặp.
9. Chạy lại toàn bộ phép đối chiếu trong phạm vi bị ảnh hưởng.
10. Lưu timeline, kết quả, ngoại lệ và bằng chứng RTO/RPO.

### Ma trận fault injection

| Kịch bản | Sai lệch có thể xuất hiện | Điều cần xác minh |
| --- | --- | --- |
| Replica bị trễ khi chụp snapshot | Target thiếu các bản ghi mới | Watermark chỉ ra phần chưa áp dụng; count/ID xác định phạm vi thiếu |
| Mất replication log cuối | Một số transaction đã commit ở nguồn nhưng chưa có ở đích | Recovery point và log position xác định ranh giới mất dữ liệu |
| Replay cùng batch hai lần | Duplicate record hoặc side effect | Unique key/idempotency ngăn áp dụng lặp |
| Consumer commit nhưng ACK bị mất | Event redelivery | Inbox/event ID ngăn duplicate effect |
| Restore snapshot cũ | Bản ghi hoặc cập nhật sau snapshot bị thiếu | Count, checksum và transaction log xác định phần cần khôi phục |
| Ghi đồng thời ở hai vùng | Cùng ID có version hoặc nội dung xung đột | Fencing, epoch và quy tắc nguồn chuẩn phân xử |
| Thay đổi schema giữa hai phía | Checksum khác do biểu diễn hoặc cột | Schema version và canonicalization được kiểm tra |
| Timestamp lệch | Phạm vi lọc theo thời gian bị thiếu hoặc thừa | Dùng sequence/LSN/offset và kiểm tra nguồn đồng hồ |
| Xóa hoặc archive nhầm | Count giảm và quan hệ bị đứt | Soft delete, retention và foreign key invariant được xác minh |
| Quá tải trong lúc đối chiếu | Query nặng ảnh hưởng workload production | Giới hạn concurrency, batch và resource budget |
| Dữ liệu đến muộn | Count thay đổi sau lần đối chiếu đầu | Watermark và reconciliation window xử lý late arrival |
| Checksum algorithm/canonicalization khác nhau | False mismatch trên dữ liệu tương đương | Version thuật toán, encoding và chuẩn hóa thống nhất |

Một lượt kiểm thử không hợp lệ nếu fault injection không tạo được tình huống dự kiến hoặc snapshot không đủ điều kiện so sánh. Không được ghi PASS khi nguồn và đích được chụp ở hai mốc không tương thích.

## 9. SLI/SLO cho đối chiếu và tính toàn vẹn

Đối chiếu không chỉ là một tác vụ chạy một lần sau sự cố. Có thể theo dõi các chỉ số để biết dữ liệu có đang hội tụ và sai lệch có được giải quyết đúng hạn hay không.

| SLI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Count mismatch rate | Số partition có count khác / tổng partition được kiểm tra | Đo phạm vi chênh lệch số lượng |
| Checksum mismatch rate | Số partition/row group có hash khác / tổng nhóm đã so sánh | Đo phạm vi sai khác nội dung |
| Invariant violation count | Số lần vi phạm từng quy tắc domain | Đo tính đúng đắn nghiệp vụ |
| Reconciliation coverage | Số partition hoặc record đã đối chiếu / phạm vi mục tiêu | Đo mức hoàn tất |
| Reconciliation duration | Thời gian từ bắt đầu đến kết quả cuối | Đo tốc độ xác minh |
| Unresolved mismatch backlog | Số sai lệch chưa có kết luận theo tuổi | Đo rủi ro còn tồn đọng |
| Repair/replay success rate | Số batch sửa/replay được xác minh thành công | Đo hiệu quả khôi phục |
| Replication/replay lag | Chênh lệch LSN, offset hoặc watermark | Đo độ trễ hội tụ |
| Duplicate effect rate | Số side effect trùng được phát hiện | Đo khả năng chống lặp |

SLO cần nêu rõ phạm vi dữ liệu, snapshot, cửa sổ đo, loại bất biến và ngoại lệ được chấp nhận. Ví dụ, mọi partition quan trọng phải được đối chiếu trong thời hạn đã định; các bất biến tài chính bắt buộc không được vi phạm; mọi mismatch quan trọng phải có kết luận hoặc chủ sở hữu trong ngưỡng tuổi. Ngưỡng cụ thể cần dựa trên yêu cầu nghiệp vụ và năng lực hệ thống.

### Tiêu chí chấp nhận

- Source và target được so sánh trên snapshot/recovery point tương thích.
- Count và phân nhóm nằm trong phạm vi mong đợi.
- ID thiếu, thừa và duplicate đã được giải thích hoặc xử lý.
- Checksum dùng cùng schema, canonicalization và thuật toán.
- Các bất biến quan trọng đạt trên dữ liệu sau khôi phục.
- Không còn mismatch quan trọng chưa có chủ sở hữu.
- Việc sửa/replay có audit trail và có thể chạy lại an toàn.
- Đối chiếu không gây quá tải làm vi phạm SLO của dịch vụ đang phục vụ.

## 10. Xác minh RTO, RPO và bằng chứng phục hồi

RTO đo thời gian đưa dịch vụ trở lại mức hoạt động chấp nhận được. RPO xác định mức dữ liệu có thể mất theo mục tiêu khôi phục. Count, checksum và invariant giúp chứng minh trạng thái dữ liệu sau recovery thay vì chỉ dựa vào việc database đã khởi động.

### Xác minh RPO

1. Ghi recovery point được chọn: snapshot ID, LSN, offset hoặc watermark.
2. Xác định transaction/event cuối cùng được xác nhận bền vững trước sự cố.
3. So sánh phạm vi dữ liệu đã commit với dữ liệu sau restore/failover.
4. Dùng ID và sequence để tìm bản ghi thiếu, thừa hoặc trùng.
5. Dùng checksum để xác minh nội dung của bản ghi và partition.
6. Chạy bất biến nghiệp vụ để xác minh kết quả cuối có đúng domain.
7. Báo cáo phần dữ liệu ngoài RPO, phần đã replay và phần chưa thể kết luận.

Timestamp đơn thuần có thể không đủ nếu sự cố liên quan đến đồng hồ. Ưu tiên transaction ID, LSN, event ID, sequence number và commit position.

### Xác minh RTO

Không nên dừng RTO ở thời điểm endpoint hoặc database trả health check thành công. Cần thống nhất liệu dịch vụ chỉ được coi là phục hồi khi:

- Có thể nhận và hoàn tất luồng nghiệp vụ quan trọng.
- Replication/replay lag nằm trong ngưỡng.
- Count, checksum và invariant quan trọng đã được xác minh.
- Các mismatch nghiêm trọng đã được sửa hoặc có quy trình xử lý được chấp nhận.
- SLI/SLO của luồng chính trở lại mục tiêu.

Với hệ thống lớn, có thể ghi hai mốc: service recovery time và data reconciliation completion time. Cách tách này cho thấy dịch vụ đã phục vụ lại từ lúc nào và dữ liệu được xác minh đầy đủ từ lúc nào.

### Hồ sơ bằng chứng

| Bằng chứng | Nội dung cần lưu |
| --- | --- |
| Scope | Database, schema, table, partition, tenant và filter |
| Snapshot/recovery point | Snapshot ID, LSN, offset, watermark và thời điểm |
| Schema/canonicalization | Schema version, kiểu dữ liệu, encoding, chuẩn hóa và hash algorithm |
| Count result | Tổng số, count theo nhóm, missing/extra/duplicate |
| Checksum result | Row/partition hash, root hash và các nhóm mismatch |
| Invariant result | Quy tắc, phạm vi, kết quả và ngoại lệ |
| Repair/replay | Batch ID, số bản ghi, thao tác, người/quy trình sở hữu |
| Timeline | Phát hiện, failover/restore, service recovery và reconciliation completion |
| SLI/SLO | Coverage, mismatch rate, unresolved backlog và duration |
| RTO/RPO | Recovery point thực tế, thời gian phục hồi và dữ liệu thiếu được xác nhận |

Bằng chứng phải cho phép người khác tái chạy truy vấn hoặc hiểu rõ cách kết quả được tạo. Lưu cả câu truy vấn, tham số, phiên bản script, snapshot và timestamp thu thập. Không đưa dữ liệu bí mật hoặc thông tin cá nhân vào báo cáo; dùng ID đã che hoặc dữ liệu thử nghiệm khi phù hợp.

## 11. Những lỗi thường gặp

- **Chỉ so sánh tổng count:** bản ghi thiếu và trùng có thể bù số lượng cho nhau. Hãy so sánh ID và duplicate.
- **Hash dữ liệu không có thứ tự:** kết quả thay đổi theo thứ tự đọc. Hãy sắp xếp theo khóa ổn định.
- **Bỏ qua canonicalization:** decimal, timestamp hoặc NULL khác cách biểu diễn tạo false mismatch. Hãy chuẩn hóa trước khi hash.
- **Chỉ hash một số cột:** sai khác ở cột bị bỏ qua không được phát hiện. Hãy xác định trường bảo vệ theo domain.
- **Coi checksum bằng nhau là dữ liệu đúng:** hai phía có thể cùng chứa lỗi nghiệp vụ. Hãy chạy invariant độc lập.
- **So sánh hai snapshot khác thời điểm:** ghi mới làm count/hash khác dù replication đúng. Hãy chốt watermark hoặc snapshot nhất quán.
- **Dùng timestamp làm thứ tự duy nhất:** đồng hồ lệch và late arrival làm phạm vi sai. Hãy dùng LSN, offset hoặc sequence.
- **Sửa dữ liệu theo phía có timestamp mới nhất:** có thể chọn nhầm nguồn không có thẩm quyền. Hãy dựa vào commit log và ownership.
- **Replay không có checkpoint:** có thể áp dụng lặp hoặc bỏ sót. Hãy ghi watermark và dùng idempotency.
- **Đối chiếu toàn bảng cùng lúc:** query nặng có thể làm hệ thống quá tải. Hãy chia partition và giới hạn concurrency.
- **Không chạy lại kiểm tra sau sửa:** câu lệnh sửa thành công không chứng minh dữ liệu đã đúng. Hãy chạy lại count, checksum và invariant.
- **Bỏ qua mismatch chưa rõ:** rủi ro còn tồn tại sau khi đóng sự cố. Hãy giữ backlog có chủ sở hữu và thời hạn.

## 12. Bài tập vận dụng

Một hệ thống bán hàng được failover từ vùng A sang vùng B sau sự cố mạng. Sau khi mở lại traffic, tổng số đơn hàng ở hai vùng bằng nhau nhưng checksum partition tháng hiện tại khác nhau. Báo cáo tồn kho ở vùng B cho thấy một số SKU có số lượng khả dụng âm; broker cũng có một số event được giao lại.

Hãy thiết kế kế hoạch đối chiếu và trả lời:

1. Cần chốt snapshot, recovery point và watermark nào trước khi so sánh lại hai vùng?
2. Vì sao tổng count bằng nhau chưa chứng minh hai tập đơn hàng giống nhau?
3. Làm thế nào tìm ID thiếu, ID thừa và bản ghi trùng ở từng partition?
4. Những trường nào cần đưa vào canonical row checksum? Cần chuẩn hóa decimal, timestamp và NULL ra sao?
5. Bất biến nào giúp xác định nguyên nhân tồn kho âm và phát hiện event được áp dụng hai lần?
6. Làm thế nào phân biệt sai khác do schema/canonicalization với sai khác dữ liệu thật?
7. Trước khi replay event hoặc sửa tồn kho, cần xác định nguồn có thẩm quyền và bằng chứng nào?
8. Cần ghi những mốc và metric nào để chứng minh RTO/RPO cùng SLI/SLO đạt yêu cầu?

Một kế hoạch tốt phải kết hợp count theo nhóm, so sánh ID, checksum có chuẩn hóa và bất biến nghiệp vụ. Mọi sửa đổi hoặc replay cần có checkpoint, idempotency và audit trail; sau xử lý phải chạy lại các phép đối chiếu trong cùng phạm vi.

## Kết luận

Đối chiếu số lượng, checksum và bất biến nghiệp vụ là ba lớp bằng chứng bổ sung cho nhau. Count giúp phát hiện chênh lệch quy mô; checksum xác định sai khác nội dung khi dữ liệu được chuẩn hóa và so sánh trên cùng snapshot; bất biến xác nhận trạng thái có đúng theo quy tắc domain hay không. Quy trình cần chốt recovery point, chia phạm vi theo partition, tìm ID thiếu/trùng, phân loại mismatch, sửa hoặc replay có kiểm soát rồi chạy lại toàn bộ kiểm tra. Khi kết hợp SLI/SLO, timeline và bằng chứng RTO/RPO, nhóm có thể chứng minh dữ liệu sau failover hoặc restore đã hội tụ trong phạm vi được cam kết.
